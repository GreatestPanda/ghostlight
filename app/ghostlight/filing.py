"""The base of the filing program. Plain code, no AI.

Every evening it takes what's in the inbox, sets aside anything that looks like a secret, puts the
original in the archive with its own fingerprint, reads its text, and makes it findable by any word.
The home AI's part comes after, one document at a time (see lift.py).
"""
import csv
import datetime as dt
import hashlib
import os
import re
import shutil
import stat
import tempfile
import time
from pathlib import Path

from . import readers, secrets_scan
from .life import taking_turns
from .notes import safe_name

SKIP = re.compile(r"^(~\$|\.|desktop\.ini$|thumbs\.db$)|\.(tmp|part|partial|crdownload|download|new|lnk)$", re.I)
AREAS = ("personal", "business", "both")


def fingerprint(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def lock_file(path):
    """Originals are read-only from the moment they're filed."""
    os.chmod(path, stat.S_IREAD if os.name == "nt" else 0o444)


def unlock_file(path):
    os.chmod(path, stat.S_IREAD | stat.S_IWRITE if os.name == "nt" else 0o644)


def free_name(folder, name):
    """name, or 'name (2)' when it's taken."""
    path, n = folder / name, 2
    while path.exists():
        path = folder / f"{Path(name).stem} ({n}){Path(name).suffix}"
        n += 1
    return path


class Filing:
    def __init__(self, house):
        self.house, self.life, self.ledger, self.index = house, house.life, house.ledger, house.index

    # ---------------------------------------------------------------- the inbox
    def waiting(self):
        """Files in the inbox, oldest first. Held ones and half-copied ones are left out."""
        out = []
        if self.life.inbox.exists():
            for path in self.life.inbox.rglob("*"):
                if path.is_file() and not SKIP.search(path.name) and self.life.held not in path.parents:
                    out.append(path)
        return sorted(out, key=lambda p: (p.stat().st_mtime, p.name))

    def run(self, by="evening", only=None):
        """File everything that's waiting, or only some of it. Returns what happened, in numbers."""
        now, led = self.life.now(), self.ledger
        led.safe_copy(self.life.ledger_dir / "copies", now)
        run = led.start_run("filing", now, by)
        said = {"run": run, "filed": 0, "twice": 0, "held": 0, "trouble": [], "docs": []}
        for path in only if only is not None else self.waiting():
            if time.time() - path.stat().st_mtime < 3 and by != "test":
                time.sleep(1.0)                                    # give a file that's still arriving a moment
                size = path.stat().st_size
                time.sleep(1.0)
                if path.stat().st_size != size:
                    continue
            try:
                with self.house.busy:
                    self._one(path, run, said)
            except Exception as e:                                 # one bad file never stops the rest
                said["trouble"].append((path.name, f"{type(e).__name__}: {e}"))
                self.house.log(f"filing {path.name}: {type(e).__name__}: {e}")
        self._sweep_empty()
        note = f"{said['filed']} filed" + (f", {said['twice']} already here" if said["twice"] else "") + (f", {said['held']} held" if said["held"] else "")
        led.end_run(run, self.life.now(), note)
        if len(said["docs"]) > 40:                                 # a whole box of old papers waits behind the day's new ones
            led.run(f"UPDATE queue SET rank=rank+40 WHERE state='waiting' AND doc IN ({','.join('?' * len(said['docs']))})", *said["docs"])
        if only is None:
            led.set_meta("last_filing", {"at": now.isoformat(), "filed": said["filed"], "twice": said["twice"], "held": said["held"], "trouble": len(said["trouble"])})
        return said

    def _sweep_empty(self):
        keep = {self.life.inbox / "business", self.life.inbox / "personal", self.life.held}
        for folder in sorted((p for p in self.life.inbox.rglob("*") if p.is_dir()), key=lambda p: -len(p.parts)):
            if folder not in keep and self.life.held not in folder.parents and not any(folder.iterdir()):
                folder.rmdir()

    def _one(self, path, run, said, source=None, part_of=None, area=None, trusted=False):
        led = self.ledger
        mark = fingerprint(path)
        twin = led.one("SELECT * FROM documents WHERE fingerprint=?", mark)
        if twin:                                                   # arrived twice: kept once
            kept = self.life.abs(twin["path"])
            if kept.exists() and fingerprint(kept) == mark:
                unlock_file(path)
                path.unlink()
                said["twice"] += 1
                return twin["id"]
        try:
            got = readers.read(path, self.life)
        except Exception as e:
            got = readers.Read("", "couldn't be read", 0.0, 0, note=f"{type(e).__name__}: {e}"[:200])
        why = [] if trusted else secrets_scan.look(got.text, path.name)
        if why:
            self._hold(path, why)
            said["held"] += 1
            return None
        rel = path.relative_to(self.life.inbox).parts if self.life.inbox in path.parents else ()
        if area is None:
            area = rel[0] if len(rel) > 1 and rel[0] in ("business", "personal") else "unsorted"
        area = self._corrected_area(mark, got.sender) or area
        doc = self._keep(path, mark, got, area, run, source or ("/".join(rel[:-1]) if len(rel) > 1 else "inbox"), part_of)
        said["filed"] += 1
        said["docs"].append(doc)
        for name, data in got.parts:                               # attachments are documents of their own
            with tempfile.TemporaryDirectory() as tmp:
                inside = Path(tmp) / safe_name(name, 120)
                inside.write_bytes(data)
                try:
                    self._one(inside, run, said, source=f"came with {path.name}", part_of=doc, area=area)
                except Exception as e:
                    said["trouble"].append((name, f"{type(e).__name__}: {e}"))
        return doc

    # ---------------------------------------------------------------- secrets
    def _hold(self, path, why):
        self.life.held.mkdir(parents=True, exist_ok=True)
        to = free_name(self.life.held, safe_name(path.stem, 100) + path.suffix)
        shutil.move(str(path), to)
        self.ledger.insert("held", found=self.life.now().isoformat(), name=to.name, path=self.life.rel(to), why="; ".join(why))

    @taking_turns
    def settle_held(self, id_, choice):
        """'file' puts it back in line. 'moved' means its secret is in the safe and the file can go."""
        row = self.ledger.one("SELECT * FROM held WHERE id=? AND state='held'", id_)
        if not row:
            return None
        path, now = self.life.abs(row["path"]), self.life.now()
        doc = None
        if choice == "file" and path.exists():
            run = self.ledger.start_run("filing", now, "held file")
            said = {"filed": 0, "twice": 0, "held": 0, "trouble": [], "docs": []}
            doc = self._one(path, run, said, source="held, then filed", trusted=True)
            self.ledger.end_run(run, self.life.now(), "1 filed")
        elif choice == "moved" and path.exists():
            unlock_file(path)
            path.unlink()
        self.ledger.update("held", id_, state="filed" if choice == "file" else "in the safe", settled=now.isoformat())
        return doc

    # ---------------------------------------------------------------- the original and its text
    def _keep(self, path, mark, got, area, run, source, part_of):
        now, led = self.life.now(), self.ledger
        arrived = dt.datetime.fromtimestamp(path.stat().st_mtime).date()
        made = got.made_on if got.made_on and "1900" < got.made_on <= (now + dt.timedelta(days=2)).date().isoformat() else ""
        when = made or min(arrived, now.date()).isoformat()
        stem = re.sub(r"^\d{4}-\d{2}-\d{2}[ _\-]+", "", safe_name(path.stem, 80)) or "file"
        folder = self.life.archive / area / when[:4]
        folder.mkdir(parents=True, exist_ok=True)
        to = free_name(folder, f"{when}_{stem}{path.suffix.lower()}")
        shutil.copy2(path, to)
        if fingerprint(to) != mark:
            unlock_file(to)
            to.unlink()
            raise OSError("The copy didn't match the original, so nothing was moved.")
        lock_file(to)
        doc = led.insert("documents", id=max(led.value("SELECT max(id) FROM documents") or 0, led.meta("highest paper", 0)) + 1, fingerprint=mark, name=to.name, path=self.life.rel(to), original_name=path.name, source=source,
                         sender=got.sender, kind=readers.kind_of(path), bytes=to.stat().st_size, made_on=made, arrived=now.isoformat(),
                         filed=now.isoformat(), area=area, state="filed", when_date=when, pages=got.pages, part_of=part_of, run=run)
        self._note_fingerprint(now.date().isoformat(), mark, self.life.rel(to))
        self.keep_text(doc, got)
        unlock_file(path)
        path.unlink()
        self.line_up(doc, got)
        return doc

    def line_up(self, doc, got):
        """What the home AI still has to do for this document."""
        kind = self.ledger.value("SELECT kind FROM documents WHERE id=?", doc)
        if kind in ("sound", "video"):
            self.queue(doc, "listen", 10)
        elif kind in ("picture", "pdf") and (got.quality < 0.62 or len(got.text.split()) < 6):
            self.queue(doc, "read again", 15)
        if kind != "file" or got.text:
            self.queue(doc, "card", 20)

    def queue(self, doc, job, rank):
        self.ledger.run("""INSERT INTO queue(doc, job, added, rank) VALUES(?,?,?,?)
                           ON CONFLICT(doc, job) DO UPDATE SET state='waiting', tries=0, rank=excluded.rank, added=excluded.added, said=NULL, not_before=NULL""",
                        doc, job, self.life.now().isoformat(), rank)

    def keep_text(self, doc, got):
        """Every version of the text is kept. The newest is used and older ones are marked superseded."""
        if not got.text and not got.note:
            return
        led, now = self.ledger, self.life.now()
        row = led.one("SELECT * FROM documents WHERE id=?", doc)
        folder = self.life.text / f"{doc:06d}"
        folder.mkdir(parents=True, exist_ok=True)
        n = len(list(folder.glob("v*.txt"))) + 1
        for old in folder.glob("v*.txt"):
            said = old.read_text(encoding="utf-8")
            if "\nstatus: current\n" in said:
                old.write_text(said.replace("\nstatus: current\n", "\nstatus: superseded\n", 1), encoding="utf-8", newline="\n")
        file = folder / f"v{n}.txt"
        stamp = f"---\noriginal: {row['path']}\nmade_by: {got.by}\nmade_on: {now.date().isoformat()}\nstatus: current\nsure: {got.quality:.2f}\n---\n"
        file.write_text(stamp + got.text + "\n", encoding="utf-8", newline="\n")
        led.update("documents", doc, text_path=self.life.rel(file), text_by=got.by, text_quality=round(got.quality, 3),
                   **({"made_on": got.made_on} if got.made_on and not row["made_on"] else {}))
        self.put_in_index(doc)

    def text_of(self, doc):
        rel = self.ledger.value("SELECT text_path FROM documents WHERE id=?", doc)
        if not rel:
            return ""
        path = self.life.abs(rel)
        if not path.exists():
            return ""
        said = path.read_text(encoding="utf-8")
        return said.split("\n---\n", 1)[1].strip() if said.startswith("---\n") and "\n---\n" in said else said.strip()

    def put_in_index(self, doc):
        d = self.ledger.one("SELECT * FROM documents WHERE id=?", doc)
        title = " ".join(x for x in (d["what"], d["one_line"], Path(d["original_name"]).stem.replace("_", " "), d["when_date"]) if x)
        body = self.text_of(doc)
        if d["summary"]:
            body = d["summary"] + "\n\n" + body
        self.index.put(f"doc:{doc}", body, title, doc=doc, kind="document", area=d["area"])

    # ---------------------------------------------------------------- business and personal
    def settle_area(self, doc, area):
        """Business has its own folder in the archive, so the whole of it can be lifted out later."""
        if area not in AREAS:
            return
        d = self.ledger.one("SELECT * FROM documents WHERE id=?", doc)
        if d["area"] == area:
            return
        old = self.life.abs(d["path"])
        folder = self.life.archive / area / old.parent.name
        folder.mkdir(parents=True, exist_ok=True)
        to = free_name(folder, old.name)
        if old.exists():
            unlock_file(old)
            old.rename(to)
            lock_file(to)
        self.ledger.update("documents", doc, area=area, path=self.life.rel(to), name=to.name)
        self.ledger.run("UPDATE facts SET area=? WHERE doc=?", area, doc)
        self.ledger.run("UPDATE due SET area=? WHERE doc=?", area, doc)
        self._move_fingerprint(d["fingerprint"], self.life.rel(to))
        if d["text_path"] and self.life.abs(d["text_path"]).exists():                 # the text's own stamp follows the original
            text = self.life.abs(d["text_path"])
            text.write_text(text.read_text(encoding="utf-8").replace(f"\noriginal: {d['path']}\n", f"\noriginal: {self.life.rel(to)}\n", 1), encoding="utf-8", newline="\n")
        self.index.set_area(doc, area)

    # ---------------------------------------------------------------- corrections a person made
    def corrections(self):
        path = self.life.corrections
        if not path.exists():
            return []
        with open(path, newline="", encoding="utf-8-sig") as f:
            return [r for r in csv.DictReader(f)]

    def correct(self, reach, match, field, value, note=""):
        """Every fix goes on its own list, apart from anything an AI writes."""
        new = not self.life.corrections.exists()
        with open(self.life.corrections, "a", newline="", encoding="utf-8-sig" if new else "utf-8") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["added", "reach", "match", "field", "value", "note"])
            w.writerow([self.life.today().isoformat(), reach, match, field, value, note])

    def corrections_for(self, mark, sender):
        """One item, everything from one sender, or everywhere. Later lines win."""
        out = []
        for r in self.corrections():
            if (r["reach"] == "one item" and mark.startswith(r["match"])) or \
               (r["reach"] == "one sender" and sender and r["match"].lower() in sender.lower()) or r["reach"] == "everywhere":
                out.append(r)
        return out

    def _corrected_area(self, mark, sender):
        hits = [r["value"] for r in self.corrections_for(mark, sender) if r["field"] == "area" and r["reach"] != "everywhere" and r["value"] in AREAS]
        return hits[-1] if hits else None

    # ---------------------------------------------------------------- fingerprints
    def _note_fingerprint(self, day, mark, rel):
        new = not self.life.fingerprints.exists()
        with open(self.life.fingerprints, "a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["filed", "sha256", "path"])
            w.writerow([day, mark, rel])

    def _move_fingerprint(self, mark, rel, now=None):
        """The line for this fingerprint gets a new path, a new fingerprint, or goes."""
        if not self.life.fingerprints.exists():
            return
        with open(self.life.fingerprints, newline="", encoding="utf-8") as f:
            rows = list(csv.reader(f))
        for r in rows[1:]:
            if len(r) > 2 and r[1] == mark:
                r[1], r[2] = now or mark, rel
        rows = [r for r in rows if len(r) < 3 or r[2] is not None]
        fresh = self.life.fingerprints.with_suffix(".new")
        with open(fresh, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows(rows)
        fresh.replace(self.life.fingerprints)

    def check_originals(self, step=None):
        """Work every fingerprint out again. Returns the files that changed and the ones that are gone."""
        changed, gone, moved, n = [], [], [], 0
        rows = self.ledger.all("SELECT id, name, path, fingerprint FROM documents")
        lost = []
        for d in rows:
            path = self.life.abs(d["path"])
            if not path.exists():
                lost.append(d)
            elif fingerprint(path) != d["fingerprint"]:
                changed.append(d)
            n += 1
            if step:
                step(n, len(rows))
        if lost:                                                   # a file that was moved or renamed can still be found by its print
            known = {r["path"] for r in rows}
            strays = {}
            for p in self.life.archive.rglob("*"):
                if p.is_file() and self.life.rel(p) not in known:
                    strays[fingerprint(p)] = p
            for d in lost:
                p = strays.get(d["fingerprint"])
                if p:
                    self.ledger.update("documents", d["id"], path=self.life.rel(p), name=p.name)
                    self._move_fingerprint(d["fingerprint"], self.life.rel(p))
                    moved.append(d)
                else:
                    gone.append(d)
        self.ledger.set_meta("damaged", [{"id": d["id"], "name": d["name"], "how": how} for how, rows in (("changed", changed), ("gone", gone)) for d in rows])
        self.ledger.set_meta("last_check", {"at": self.life.now().isoformat(), "files": n, "changed": len(changed), "gone": len(gone)})
        return {"files": n, "changed": changed, "gone": gone, "moved": moved}

    # ---------------------------------------------------------------- when an original isn't as it was filed
    def settled(self, doc):
        """One of the damaged ones has been dealt with."""
        self.ledger.set_meta("damaged", [x for x in self.ledger.meta("damaged", []) if x["id"] != doc])
        self.house.watchdog.originals()

    @taking_turns
    def put_back(self, doc, good):
        """A good copy takes the original's place. A changed one is kept aside, in case the change was wanted."""
        path = self.life.abs(self.ledger.value("SELECT path FROM documents WHERE id=?", doc))
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            aside = self.life.cabinet / "changed originals"
            aside.mkdir(exist_ok=True)
            unlock_file(path)
            shutil.move(path, free_name(aside, path.name))
        shutil.copy2(good, path)
        lock_file(path)
        self.settled(doc)

    @taking_turns
    def accept(self, doc):
        """A person says it's right as it is now. A changed file gets a new fingerprint and is read again. A gone one leaves the list."""
        d = self.ledger.one("SELECT * FROM documents WHERE id=?", doc)
        path = self.life.abs(d["path"])
        mark = fingerprint(path) if path.exists() else ""
        if not mark or self.ledger.value("SELECT count(*) FROM documents WHERE fingerprint=? AND id<>?", mark, doc):
            return self.take_out(doc)
        got = readers.read(path, self.life)
        for r in [r for r in self.corrections() if r["reach"] == "one item" and d["fingerprint"].startswith(r["match"])]:       # a person's fixes follow it
            self.correct("one item", mark[:len(r["match"])], r["field"], r["value"], r["note"])
        self.ledger.update("documents", doc, fingerprint=mark, bytes=path.stat().st_size, pages=got.pages)
        self._move_fingerprint(d["fingerprint"], d["path"], mark)
        lock_file(path)
        self.keep_text(doc, got)
        self.line_up(doc, got)
        self.settled(doc)
        return True

    @taking_turns
    def take_out(self, doc):
        """One paper leaves for good, because a person said so. A line on a plain list says it did, so nothing looks lost."""
        led = self.ledger
        d = led.one("SELECT * FROM documents WHERE id=?", doc)
        if not d:
            return False
        self.house.lift.undo(doc)
        if d["card"]:
            self.house.lift.forget_card(d["card"])
        for table in ("threads", "facts", "questions", "queue"):
            led.run(f"DELETE FROM {table} WHERE doc=?", doc)
        led.run("UPDATE due SET doc=NULL WHERE doc=?", doc)
        led.run("UPDATE documents SET part_of=NULL WHERE part_of=?", doc)
        path = self.life.abs(d["path"])
        if path.exists():
            unlock_file(path)
            path.unlink()
        shutil.rmtree(self.life.text / f"{doc:06d}", ignore_errors=True)
        self.index.take_out(f"doc:{doc}")
        led.set_meta("highest paper", max(led.value("SELECT max(id) FROM documents"), led.meta("highest paper", 0)))
        led.run("DELETE FROM documents WHERE id=?", doc)
        self._move_fingerprint(d["fingerprint"], None)
        file = self.life.cabinet / "taken out.csv"
        new = not file.exists()
        with open(file, "a", newline="", encoding="utf-8-sig" if new else "utf-8") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["taken out", "filed", "name", "sha256"])
            w.writerow([self.life.today().isoformat(), d["filed"][:10], d["name"], d["fingerprint"]])
        self.settled(doc)
        return True

    @taking_turns
    def strays_to_inbox(self):
        """After an older ledger took over: originals it doesn't know go back in line, and what was made from them goes."""
        led = self.ledger
        rows = led.all("SELECT id, path, fingerprint, card FROM documents")
        known, marks, top, n = {r["path"] for r in rows}, {r["fingerprint"]: r for r in rows}, max((r["id"] for r in rows), default=0), 0
        for p in sorted(p for p in self.life.archive.rglob("*") if p.is_file() and self.life.rel(p) not in known):
            r = marks.get(fingerprint(p))
            if r and not self.life.abs(r["path"]).exists():                       # filed before, and moved since
                led.update("documents", r["id"], path=self.life.rel(p), name=p.name)
                continue
            unlock_file(p)
            area = p.relative_to(self.life.archive).parts[0]
            to = self.life.inbox / area if area in ("business", "personal") else self.life.inbox
            shutil.move(p, free_name(to, p.name))
            n += 1
        for folder in self.life.text.glob("[0-9]*"):
            if folder.name.isdigit() and int(folder.name) > top:
                shutil.rmtree(folder, ignore_errors=True)
        cards = {r["card"] for r in rows}
        for card in [c for c in (self.life.notes / "cards").glob("*.md") if f"cards/{c.name}" not in cards]:
            aside = self.life.notes / "set aside"
            aside.mkdir(exist_ok=True)
            card.replace(free_name(aside, card.name))
        return n
