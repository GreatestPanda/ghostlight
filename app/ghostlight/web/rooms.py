"""What each room shows, and what each button does. Everything here comes from the ledger and the notes."""
import datetime as dt
import io
import json
import os
import re
import time
from pathlib import Path

from .. import __version__, history
from ..filing import SKIP, free_name
from ..lift import money
from ..mentor import CONTRACT, STATES
from ..notes import safe_name
from ..people import GIVE, MATTERS, REACH, SURE, THINGS
from ..secrets_scan import look
from .serve import No, SendBytes, SendFile, Site

HERE = Path(__file__).parent
BASICS = ("Sleep", "Food", "Health", "Money", "Time with people")
HOLDERS = ("First key holder", "Second key holder", "Third key holder")
PAGES = {"/": "index.html", "/index.html": "index.html", "/sw.js": "sw.js", "/app.webmanifest": "app.webmanifest"}


def need(data, *keys):
    for k in keys:
        if data.get(k) in (None, ""):
            raise No("Something is still empty.")
    return [data[k] for k in keys] if len(keys) > 1 else data[keys[0]]


class Rooms:
    def __init__(self, house, scheduler=None):
        self.house, self.life, self.ledger, self.scheduler = house, house.life, house.ledger, scheduler
        self.stop = lambda: None
        self.lock_later = False

    def site(self):
        reads = {n[5:].replace("_", "-"): getattr(self, n) for n in dir(self) if n.startswith("read_")}
        does = {n[3:].replace("_", "-"): getattr(self, n) for n in dir(self) if n.startswith("do_")}
        return Site(self.life.get("website", "port"), HERE / "static", PAGES, reads, does, self._after, self.house.log)

    def _after(self):
        self.ledger.close(), self.house.index.close(), self.house.shelf.index.close()

    # ================================================================ at a glance
    def read_now(self, *_):
        h = self.house
        doing = self.scheduler.doing if self.scheduler else ""
        up = h.ai.up()
        from ..__main__ import at_desk
        return {"version": __version__, "desk": at_desk(), "demo": self.life.is_demo(), "name": self.life.get("you", "name"), "ready": self.life.get("you", "ready") or self.life.is_demo(), "at": self.life.now().isoformat(), "today": self.life.today().isoformat(),
                "lamp": h.light.now(), "dog": h.watchdog.open(), "uptime": h.light.uptime(), "purse": h.light.purse(), "asks": h.librarian.waiting(),
                "lift": {"waiting": h.lift.waiting(), "unheard": h.lift.unheard(), "doing": doing, "ai": (h.ai.pick("filing") or "none") if up else "off"},
                "room": {"ready": h.safe.room_is_set_up(), "open": h.safe.room_is_open(), "port": self.life.get("website", "room_port")}, "review": h.mentor.is_due()}

    # ================================================================ the lounge: the stat page
    def read_today(self, *_):
        h, led = self.house, self.ledger
        day = self.life.today()
        d = day.isoformat()
        mix, goals = h.jobs.mix(day), h.mentor.goals()
        levels = {r["name"]: r["level"] for r in led.all("SELECT * FROM basics WHERE day=?", d)}
        waits = {w["part"]: w["days"] for w in h.jobs.waits(day)}
        used = {m["job"] for m in mix}
        parts = []
        for p in led.all("SELECT * FROM parts WHERE active=1 ORDER BY place"):
            last = led.one("SELECT day, what FROM done WHERE part=? ORDER BY at DESC LIMIT 1", p["name"])
            nxt = h.jobs.next_small(p["name"], day, used)
            parts.append({"name": p["name"], "in_tune": p["in_tune"], "state": p["state"], "days": waits.get(p["name"]), "last": last, "next": nxt["text"] if nxt else "", "dots": h.jobs.dots(p["name"], day)})
        letters = {}
        for j in h.jobs.all():
            if h.jobs.ready(j, day) or j["letter"] in ("D", "E"):
                if not j["ticked"] and j["key"] not in used:
                    letters.setdefault(j["letter"] or "·", []).append({k: j[k] for k in ("key", "text", "part", "minutes", "every", "by", "letter")})
        contract = h.mentor.in_force()
        tomorrow = (day + dt.timedelta(days=1)).isoformat()
        return {"day": f"{day:%A}, {day:%B} {day.day}", "date": d, "basics": [{"name": b, "level": levels.get(b)} for b in BASICS], "low": h.jobs.is_low(d), "low_card": h.mentor.low_card(), "mix": mix, "goal": next((g for g in goals if g.get("main") is True), None), "goals": [g for g in goals if g.get("main") is not True],
                "people": h.people.coming_up(day), "tomorrow": h.people.coming_up(day + dt.timedelta(days=1)), "music": self._music(), "parts": parts, "due": [self._due(q) for q in h.jobs.coming_up(8)], "tasks": letters,
                "wins": led.all("SELECT day, what, part FROM done WHERE kind IN ('frog','goal','backup') OR job LIKE 'mix % frog' ORDER BY at DESC LIMIT 5"),
                "contract": {k: contract.get(k) for k in ("name", "rule", "ends", "state", "kept", "misses", "today")} if contract else None, "filed": led.meta("last_filing"),
                "next_frog": led.one("SELECT * FROM mix WHERE day=? AND slot='frog'", tomorrow), "offers": h.jobs.offers(day + dt.timedelta(days=1)), "backups": h.backups.overdue(), "log": led.all("SELECT what, part, at FROM done WHERE day=? ORDER BY at DESC LIMIT 12", d)}

    def _music(self):
        """Whether Navidrome is playing on this computer, looked at once a minute."""
        import socket
        if time.time() - getattr(self, "_listened", 0) > 60:
            self._listened = time.time()
            with socket.socket() as s:
                s.settimeout(0.3)
                self._plays = s.connect_ex(("127.0.0.1", 4533)) == 0
        return {"on": self._plays, "any": any(self.life.music.iterdir())}

    def _due(self, q):
        return {**{k: q[k] for k in ("id", "on_date", "what", "doc", "area", "part", "confirmed")}, "amount": money(q["amount"]) if q["amount"] else "", "when": self.house.jobs.when(q["on_date"], self.life.today())}

    def do_tick(self, x):
        slot, state = need(x, "slot", "state")
        self.house.jobs.tick(x.get("day") or self.life.today().isoformat(), slot, state if state in ("done", "not today", "open") else "open")

    def do_basics(self, x):
        name, level = need(x, "name", "level")
        if name in BASICS and level in (0, 1, 2):
            d = self.life.today().isoformat()
            was = self.house.jobs.is_low(d)
            self.ledger.put("basics", day=d, name=name, level=level)
            if self.house.jobs.is_low(d) != was:                     # a low basic turns the day into a low day, and back
                self.house.jobs.pick_again(d)

    def do_low_day(self, x):
        self.house.jobs.low_day(self.life.today(), bool(x.get("yes", True)))

    def do_frog(self, x):
        what = need(x, "what")
        j = self.house.jobs.get(x["job"]) if x.get("job") else None
        day = self.life.today() + dt.timedelta(days=0 if x.get("today") else 1)
        self.house.jobs.pick_frog(day, what, x.get("part") or (j["part"] if j else "Work"), x.get("minutes") or 30, x.get("job"), x.get("due"), note=x.get("note", ""))

    def do_job_add(self, x):
        part, text = need(x, "part", "text")
        self.house.jobs.add(part, text, x.get("minutes") or 15, x.get("every") or 0, x.get("letter") or "", x.get("by") or "")

    def do_job_done(self, x):
        self.house.jobs.finish(need(x, "key"))

    def do_job_change(self, x):
        j = self.house.jobs.get(need(x, "key"))
        if not j:
            raise No("That job isn’t in the note any more.")
        if x.get("drop"):
            self.house.jobs.change(j["key"], None)
            return
        new = {**j, **{k: x[k] for k in ("text", "minutes", "every", "letter", "by", "part") if k in x}}
        new["minutes"], new["every"] = int(new["minutes"] or 15), int(new["every"] or 0)
        self.house.jobs.change(j["key"], new)
        self.ledger.run("DELETE FROM skips WHERE job=?", j["key"])

    def do_due_add(self, x):
        on, what = need(x, "on", "what")
        dt.date.fromisoformat(on)
        self.house.jobs.add_due(on, what, float(re.sub(r"[^\d.]", "", str(x["amount"]))) if x.get("amount") else None, x.get("part") or "Paperwork", x.get("minutes") or 15, x.get("area") or "personal")

    def do_due_paid(self, x):
        self.house.jobs.pay_due(need(x, "id"))

    def do_due_drop(self, x):
        self.house.jobs.drop_due(need(x, "id"))

    def do_log(self, x):
        said = self.house.feeds.log_line(need(x, "line"))
        if not said:
            raise No("That line isn’t one it knows. For example: bench 185x5, read 12, run 3 24:31, credit 742.")
        return said

    def do_take_money(self, x):
        if not self.house.light.take(need(x, "amount"), x.get("note", "")):
            raise No("There isn’t that much in it.")

    def do_mad_money(self, x):
        when = self.house.light.set_month(x.get("a_month") or 0)
        return "Set." if when == "now" else "Raises wait for the weekly review."

    def do_dog_seen(self, x):
        self.house.watchdog.seen(need(x, "id"))

    # ================================================================ the lobby: what came in
    def read_lobby(self, *_):
        h, led = self.house, self.ledger
        files = [{"name": p.name, "where": "/".join(p.relative_to(self.life.inbox).parts[:-1]), "size": p.stat().st_size} for p in h.filing.waiting()]
        return {"waiting": files[:60], "count": len(files), "phone": len(h.feeds.from_phone()), "held": led.all("SELECT id, name, why, found FROM held WHERE state='held'"), "last": led.meta("last_filing"), "evening": self.life.get("times", "evening"),
                "questions": self._questions(), "recent": [self._card(d) for d in led.all("SELECT * FROM documents ORDER BY id DESC LIMIT 14")], "stuck": led.all("SELECT q.doc, d.original_name AS name, q.said FROM queue q JOIN documents d ON d.id=q.doc WHERE q.state='stuck'")}

    def _questions(self):
        out = []
        for q in self.ledger.all("SELECT * FROM questions WHERE state='open' ORDER BY soon DESC, id LIMIT 60"):
            d = self.ledger.one("SELECT one_line, original_name, when_date FROM documents WHERE id=?", q["doc"]) if q["doc"] else None
            about = json.loads(q["about"] or "{}")
            out.append({"id": q["id"], "kind": q["kind"], "text": q["text"], "choices": json.loads(q["choices"] or "[]"), "doc": q["doc"], "soon": q["soon"], "title": (d["one_line"] or d["original_name"]) if d else "", "left_out": about.get("left out", [])})
        return out

    @staticmethod
    def _card(d):
        return {"id": d["id"], "title": d["one_line"] or Path(d["original_name"]).stem.replace("_", " "), "what": d["what"] or "", "when": d["when_date"], "area": d["area"], "state": d["state"], "serious": d["serious"] or "", "checked": bool(d["checked"]), "kind": d["kind"]}

    def do_drop(self, x):
        """A file from this computer or the phone. It waits for the evening, unless it's needed now."""
        name = safe_name(Path(x.get("name") or "note.txt").stem, 100) + Path(x.get("name") or "note.txt").suffix[:12]
        if SKIP.search(name):
            name = "file " + name.lstrip("~$.")
        folder = self.life.inbox / (x.get("area") if x.get("area") in ("business", "personal") else "")
        to = free_name(folder, name)
        fresh = to.with_name(to.name + ".part")
        try:
            with open(fresh, "wb") as f:
                for piece in x["read"]:
                    f.write(piece)
            fresh.replace(to)
        finally:
            fresh.unlink(missing_ok=True)
        if x.get("now"):
            said = self.house.filing.run(by="right away", only=[to])
            if said["held"]:
                return {"said": "It looks like it holds a password or a code, so it’s held for you in the lobby."}
            return {"said": "Filed.", "docs": said["docs"]}
        return {"said": "It’s in the inbox. It gets filed this evening."}

    def do_note(self, x):
        """A few typed words, kept like any other paper."""
        text = need(x, "text")
        now = self.life.now()
        folder = self.life.inbox / (x.get("area") if x.get("area") in ("business", "personal") else "")
        free_name(folder, f"note {now:%Y-%m-%d %H%M}.txt").write_text(text.strip() + "\n", encoding="utf-8")
        return "It’s in the inbox."

    def do_file_now(self, x):
        said = self.scheduler.evening(by="right away") if self.scheduler else self.house.filing.run(by="right away")
        n = said["filed"]
        need_him = self.ledger.value("SELECT count(*) FROM held WHERE state='held'") or 0
        return f"{n} filed." + (f" {need_him} need{'s' if need_him == 1 else ''} you." if need_him else "") + (f" {len(said['trouble'])} couldn’t be filed." if said["trouble"] else "")

    def do_answer(self, x):
        return self.house.lift.answer(need(x, "id"), need(x, "choice"), x.get("more", ""))

    def do_held(self, x):
        id_, choice = need(x, "id", "choice")
        if choice not in ("file", "moved"):
            raise No("Pick one of the two.")
        self.house.filing.settle_held(id_, choice)
        return "Filed." if choice == "file" else "The file is gone from here."

    # ================================================================ one paper
    def read_paper(self, rest, _q):
        led = self.ledger
        d = led.one("SELECT * FROM documents WHERE id=?", int(rest))
        if not d:
            raise No("That paper isn’t here.", 404)
        threads = {}
        for t in led.all("SELECT kind, name, part, by FROM threads WHERE doc=? ORDER BY id", d["id"]):
            threads.setdefault(t["kind"], []).append(t)
        context = ""
        if d["card"]:
            m = re.search(r"## Where it fits\n\n(.+?)\n\n", self.house.notes.read(d["card"])[1], re.S)
            context = m[1] if m else ""
        path = self.life.abs(d["path"])
        text = self.house.filing.text_of(d["id"])
        return {**self._card(d), "summary": d["summary"] or "", "context": context, "facts": led.all("SELECT kind, label, value, quote FROM facts WHERE doc=? ORDER BY kind, id", d["id"]), "threads": threads, "related": [self._card({**r, "area": "", "state": "carded", "original_name": r["one_line"], "serious": "", "checked": 0, "kind": ""}) for r in self.house.lift.related(d["id"], 6)],
                "due": [self._due(q) for q in led.all("SELECT * FROM due WHERE doc=? AND state='open'", d["id"])], "questions": [q for q in self._questions() if q["doc"] == d["id"]], "text": text[:60000], "read_by": d["text_by"], "sure": d["text_quality"], "made_by": d["made_by"], "card_on": (d["card_on"] or "")[:10], "filed": d["filed"][:10], "sender": d["sender"], "source": d["source"],
                "file": path.name, "ending": path.suffix.lower(), "here": path.exists(), "pages": d["pages"], "bytes": d["bytes"], "paper": d["paper"], "waiting": bool(led.value("SELECT count(*) FROM queue WHERE doc=? AND state IN ('waiting','working')", d["id"])),
                "parts": [self._card(r) for r in led.all("SELECT * FROM documents WHERE part_of=?", d["id"])], "note": d["card"]}

    def read_original(self, rest, q):
        d = self.ledger.one("SELECT path, original_name FROM documents WHERE id=?", int(rest))
        path = self.life.abs(d["path"]) if d else None
        if not path or not path.exists():
            raise No("That file isn’t here.", 404)
        if q.get("look") and path.suffix.lower() in (".heic", ".heif", ".tif", ".tiff"):       # pictures a browser can't show
            from ..readers import open_picture
            image = open_picture(path)[0].convert("RGB")
            image.thumbnail((2000, 2000))
            out = io.BytesIO()
            image.save(out, "JPEG", quality=88)
            return SendBytes(out.getvalue(), "image/jpeg")
        return SendFile(path, save="save" in q)

    def do_correct(self, x):
        id_, field = need(x, "id", "field")
        if field not in ("area", "what", "one_line", "when", "who", "where", "thing", "project", "paper"):
            raise No("That line can’t be changed here.")
        if field == "when":
            dt.date.fromisoformat(x.get("value") or "")
        self.house.lift.correct(id_, field, (x.get("value") or "").strip(), x.get("reach") if x.get("reach") == "one sender" else "one item")

    def do_checked(self, x):
        self.house.lift.mark_checked(need(x, "id"), bool(x.get("yes", True)))

    def do_undo(self, x):
        if not self.house.lift.undo(need(x, "id")):
            raise No("There’s no card to take back.")
        return "Taken back. The original and its text are as they were."

    def do_read_again(self, x):
        self.house.filing.queue(need(x, "id"), "card", 18)
        return "It’s back in line."

    # ================================================================ the archive
    def read_archive(self, _rest, q):
        led, where, args = self.ledger, [], []
        for key, sql in (("area", "area=?"), ("year", "substr(when_date,1,4)=?"), ("what", "what=?")):
            if q.get(key):
                where.append(sql)
                args.append(q[key])
        cut = " WHERE " + " AND ".join(where) if where else ""
        rows = led.all(f"SELECT * FROM documents{cut} ORDER BY when_date DESC, id DESC LIMIT 200", *args)
        folders = led.all("SELECT area, substr(when_date,1,4) AS year, count(*) AS n FROM documents GROUP BY area, year ORDER BY area, year DESC")
        for f in folders:
            said = led.meta(f"folder cabinet/raw-archive/{f['area']}/{f['year']}")
            f["summary"] = said["text"] if said else ""
        return {"folders": folders, "kinds": led.all(f"SELECT what, count(*) AS n FROM documents{cut}{' AND' if cut else ' WHERE'} what IS NOT NULL GROUP BY what ORDER BY n DESC LIMIT 14", *args), "papers": [self._card(d) for d in rows], "count": led.value("SELECT count(*) FROM documents"), "bytes": led.value("SELECT sum(bytes) FROM documents") or 0, "check": led.meta("last_check"),
                "damaged": [{**self._card(d), "how": x["how"]} for x in led.meta("damaged", [])[:12] if (d := led.one("SELECT * FROM documents WHERE id=?", x["id"]))], "copies": [{"place": s["place"], "label": s["label"]} for s in self.house.backups.state() if s["last"]]}

    # ================================================================ the mirror
    def read_mirror(self, *_):
        m = self.house.mirror
        return {"stats": m.stats(), "snapshots": m.snapshots(), "accounts": [{"name": s["name"][9:], "said": m.say(s["name"], (m._at(s["name"], self.life.today().isoformat()) or {"value": 0})["value"], "$")} for s in self.ledger.all("SELECT name FROM stats WHERE place>=100 AND active=1 ORDER BY name")], "month": self.life.today().isoformat()[:7]}

    def do_mirror_write(self, x):
        from ..mirror import read_value
        name, text = need(x, "name", "value")
        v = read_value(text, self.house.mirror.unit(name))
        if v is None:
            raise No("That isn’t a number it can read.")
        if x.get("account"):
            self.house.mirror.account(name, v, source="typed in")
        else:
            self.house.mirror.write(name, v)

    def do_mirror_add(self, x):
        self.house.mirror.add(need(x, "name"), x.get("unit", ""), x.get("better", "up"))

    def do_mirror_hide(self, x):
        self.house.mirror.hide(need(x, "name"))

    def do_mirror_words(self, x):
        self.house.mirror.words(need(x, "month"), x.get("words", ""))

    # ================================================================ the library: the librarian, people, the shelf
    def read_library(self, *_):
        led = self.ledger
        return {"asks": self.house.librarian.past(12), "people": self._people(), "pages": led.all("SELECT p.kind, p.name, p.area, count(t.doc) AS n FROM pages p LEFT JOIN threads t ON t.kind=p.kind AND t.name=p.name WHERE p.kind<>'who' GROUP BY p.kind, p.name ORDER BY p.kind, n DESC, p.name LIMIT 300"),
                "shelf": self.house.shelf.files("shelf", 200), "folders": [f for f in self.house.shelf.folders() if f["kind"] == "shelf"], "things": THINGS, "reach": REACH, "sure": SURE, "contacts": [r["name"] for r in led.all("SELECT name FROM contacts ORDER BY name LIMIT 2000")], "nearby": led.all("SELECT source, title, body, link, starts, fetched FROM nearby ORDER BY (starts=''), starts, title LIMIT 120")}

    def _people(self):
        led = self.ledger
        ties = {}
        for t in self.house.people.ties():
            ties.setdefault(t["person"], []).append(t["thing"])
        return [{**p, "ties": ties.get(p["name"], [])} for p in led.all("SELECT p.name, p.area, count(t.doc) AS n FROM pages p LEFT JOIN threads t ON t.kind='who' AND t.name=p.name WHERE p.kind='who' GROUP BY p.name ORDER BY p.name")]

    def read_find(self, _rest, q):
        text = (q.get("q") or "").strip()
        return {"found": self.house.librarian.search(text, q.get("area", "")) if text else []}

    def do_ask(self, x):
        id_ = self.house.librarian.ask(need(x, "question"), x.get("area", ""))
        up = self.house.ai.up() and self.house.ai.pick("librarian")
        return {"id": id_, "said": "" if up else "The home AI isn’t on, so the question waits. What search found is below."}

    def do_ask_drop(self, x):
        self.ledger.run("DELETE FROM asks WHERE id=?", need(x, "id"))

    def read_page(self, rest, _q):
        kind, _, name = rest.partition("/")
        if kind == "who":
            p = self.house.people.page(name)
            if not p:
                raise No("That page isn’t here.", 404)
            return {"kind": kind, **p}
        p = self.ledger.one("SELECT * FROM pages WHERE kind=? AND name=?", kind, name)
        if not p:
            raise No("That page isn’t here.", 404)
        said = self.ledger.meta(f"topic {kind} {name}")
        top, body = self.house.notes.read(p["path"])
        cards = self.ledger.all("SELECT d.* FROM threads t JOIN documents d ON d.id=t.doc WHERE t.kind=? AND t.name=? ORDER BY d.when_date DESC LIMIT 60", kind, name)
        return {"kind": kind, "name": name, "area": p["area"], "opened": p["opened"], "summary": said["text"] if said else "", "cards": [self._card(d) for d in cards], "status": top.get("status", ""), "next": top.get("next", ""), "note": p["path"], "body": re.sub(r"<!--.*?-->", "", body.split("<!-- ghostlight", 1)[0]).strip()}

    def do_page_add(self, x):
        kind, name = need(x, "kind", "name")
        if kind not in ("who", "project", "matter", "thing", "where"):
            raise No("There’s no such kind of page.")
        with self.house.busy:
            self.house.notes.touched.clear()
            name = self.house.lift.page_for(kind, name, x.get("area") or "personal")
            self.house.lift.write_page(kind, name)
            history.save(self.life.notes, self.house.notes.touched, f"A page for {name}")
        return {"name": name}

    def do_matter(self, x):
        name = need(x, "name")
        rel = self.ledger.value("SELECT path FROM pages WHERE kind='matter' AND name=?", name)
        if not rel:
            raise No("That page isn’t here.", 404)
        with self.house.busy:
            top, body = self.house.notes.read(rel)
            top.update({k: x[k] for k in ("status", "next") if k in x})
            self.house.notes.touched.clear()
            self.house.notes.write(rel, top, body)
            history.save(self.life.notes, self.house.notes.touched, f"{name}: {top.get('status')}")

    def do_tie_add(self, x):
        person, thing = need(x, "person", "thing")
        if not self.house.people.add_tie(person, thing, x.get("reach") or REACH[0], x.get("sure") or SURE[2], x.get("checked"), x.get("note", "")):
            raise No("Pick how far it goes and how sure it is.")

    def do_tie_settle(self, x):
        self.house.people.settle(need(x, "id"), bool(x.get("yes")), x.get("reach"), x.get("sure"))

    def do_tie_end(self, x):
        self.house.people.end_tie(need(x, "id"))

    def do_person_line(self, x):
        person, which, line = need(x, "person", "which", "line")
        self.house.people.remember(person, {"matters": MATTERS, "give": GIVE}[which], line)

    def do_talked(self, x):
        self.house.people.talked(need(x, "person"))

    # ---- the shelf and the project folders
    def read_shelf_file(self, rest, q):
        path = self.house.shelf.file(int(rest))
        if not path:
            raise No("That folder isn’t open.", 404)
        return SendFile(path, save="save" in q)

    def read_folders(self, _rest, q):
        """Folder names on this computer, for picking one. Never what's in them."""
        here = q.get("in", "")
        if not here:
            if os.name == "nt":
                roots = [f"{c}:\\" for c in "CDEFGHIJKLMNOPQRSTUVWXYZ" if os.path.exists(f"{c}:\\")]
            else:
                roots = [str(Path.home()), "/"]
            return {"in": "", "up": None, "folders": [{"name": r, "path": r} for r in roots]}
        up = str(Path(here).parent)
        return {"in": here, "up": "" if up == here else up, "folders": [{"name": n, "path": str(Path(here) / n)} for n in self.house.shelf.look_inside(here)], "why": self.house.shelf.may_open(here)}

    def do_shelf_allow(self, x):
        why = self.house.shelf.allow(need(x, "folder"), need(x, "kind"))
        if why:
            raise No(why)
        import threading
        threading.Thread(target=self._look_over, daemon=True).start()
        return "It’s on the list. It’s being read now."

    def _look_over(self):
        try:
            self.house.shelf.look_over()
        finally:
            self._after()

    def do_shelf_remove(self, x):
        self.house.shelf.take_off(need(x, "folder"))
        return "It’s off the list, and out of every search."

    def do_shelf_plan(self, x):
        return f"It’s a goal now: {self.house.shelf.plan(need(x, 'id'), int(x.get('pages') or 10))}."

    # ================================================================ the office: goals, contracts, the review
    def read_office(self, *_):
        m = self.house.mentor
        return {"mix": self.house.jobs.mix(), "goals": m.goals(), "resting": [g for g in m.goals(None) if g.get("state") in ("paused", "done", "dropped")], "review": m.review(), "due": m.is_due(), "contracts": m.contracts(), "asks": CONTRACT, "cards": m.cards(), "thread": self.ledger.meta("thread"), "parts": self.house.jobs.parts(), "states": STATES, "stats": [s["name"] for s in self.house.mirror.stats()],
                "reviews": self.ledger.all("SELECT week, words, state FROM reviews ORDER BY week DESC LIMIT 12"), "questions": self._questions(), "purse": self.house.light.purse(), "tunes": self.ledger.all("SELECT name, in_tune, state FROM parts WHERE active=1 ORDER BY place")}

    def do_goal_add(self, x):
        name = need(x, "name")
        if x.get("by"):
            dt.date.fromisoformat(x["by"])
        self.house.mentor.add_goal(name, x.get("goal") or name, x.get("why", ""), x.get("by", ""), x.get("measure") or "typed in", x.get("start") or 0, x.get("target") or 1, x.get("unit", ""), x.get("part") or "Work", x.get("next", ""), bool(x.get("main")), x.get("area") or "personal")

    def do_goal_change(self, x):
        name = need(x, "name")
        self.house.mentor.change_goal(name, **{k: v for k, v in x.items() if k != "name"})

    def do_goal_log(self, x):
        self.house.mentor.log_goal(need(x, "name"), float(need(x, "value")), x.get("note", ""))

    def do_card_add(self, x):
        self.house.mentor.add_card(need(x, "line"))

    def do_contract_draft(self, x):
        self.house.mentor.draft(need(x, "name"), **{k: v for k, v in x.items() if k in dict(CONTRACT)})

    def do_contract_submit(self, x):
        why = self.house.mentor.submit(need(x, "name"), x.get("signature", ""))
        if why:
            raise No(why)
        return "Signed and in force."

    def do_contract_pause(self, x):
        self.house.mentor.pause(need(x, "name"), x.get("reason", ""), bool(x.get("back")))

    def do_contract_drop(self, x):
        why = self.house.mentor.drop_contract(need(x, "name"))
        if why:
            raise No(why)

    def do_contract_day(self, x):
        self.house.mentor.contract_day(need(x, "name"), bool(x.get("kept")))

    def do_review_close(self, x):
        self.house.mentor.close_review(x.get("parts") or {})
        return "The week is closed."

    def do_parts(self, x):
        rows = [(r["name"], r.get("in_tune", "")) for r in need(x, "parts") if str(r.get("name") or "").strip()]
        if not rows:
            raise No("Keep at least one part.")
        self.house.jobs.set_parts(rows)

    # ================================================================ the workshop
    def read_workshop(self, *_):
        s = self.house.shelf
        files = s.files("project", 400)
        latest = self.ledger.all("SELECT id, name, path, changed, folder FROM shelf_files WHERE kind='project' ORDER BY changed DESC LIMIT 8")
        for f in latest:
            f["changed"] = dt.datetime.fromtimestamp(f["changed"]).isoformat(timespec="minutes")
        return {"folders": [f for f in s.folders() if f["kind"] == "project"], "files": files, "latest": latest, "clips": self.ledger.all("SELECT * FROM clips ORDER BY day DESC LIMIT 60"), "projects": [r["name"] for r in self.ledger.all("SELECT name FROM pages WHERE kind='project' ORDER BY name")]}

    def do_clip_add(self, x):
        name, what = need(x, "name", "what")
        self.ledger.run("INSERT OR REPLACE INTO clips(day, name, place, what, project, area, where_kept, sensitive) VALUES(?,?,?,?,?,?,?,?)", x.get("day") or self.life.today().isoformat(), name, x.get("place", ""), what, x.get("project", ""), x.get("area") or "business", x.get("where_kept") or "the cloud", int(bool(x.get("sensitive"))))

    def do_clip_drop(self, x):
        self.ledger.run("DELETE FROM clips WHERE id=?", need(x, "id"))

    # ================================================================ backups, the vault, the private room, the emergency vault
    def read_backups(self, *_):
        b = self.house.backups
        return {"places": b.state(), "kopia": bool(b.kopia()), "blank": b.blank_drives(), "past": self.ledger.all("SELECT place, finished, state, files, said FROM backups ORDER BY id DESC LIMIT 8"), "check": self.ledger.meta("last_check")}

    def do_backup(self, x):
        why = self.house.backups.open_window(need(x, "place"))
        if why:
            raise No(why)
        return "A window opened on the computer. Type the backup’s password there."

    def do_backup_claim(self, x):
        if not self.house.backups.claim(need(x, "drive"), need(x, "place")):
            raise No("There’s already a drive for that place, and it’s plugged in.")
        return "That drive is ready. The first backup makes the locked store on it."

    def do_bring_back(self, x):
        why = self.house.backups.open_window(need(x, "place"), "bring-back")
        if why:
            raise No(why)
        return "A window opened on the computer. Type the backup’s password there."

    def do_accept(self, x):
        self.house.filing.accept(need(x, "id"))
        return "Settled."

    def do_take_out(self, x):
        if not self.house.filing.take_out(need(x, "id")):
            raise No("That paper isn’t here.", 404)
        return "It’s gone."

    def do_check_originals(self, x):
        found = self.house.filing.check_originals()
        self.house.watchdog.originals(found)
        self.house.watchdog.ok("originals")
        n = len(found["changed"]) + len(found["gone"])
        return f"{found['files']} originals checked. {'All as they were filed.' if not n else f'{n} changed or went missing.'}"

    def read_vault(self, *_):
        s = self.house.safe
        return {"program": bool(s.keepassxc()), "file": bool(s.password_file())}

    def do_vault_open(self, x):
        return self.house.safe.open_safe()

    def read_certificate(self, *_):
        """The certificate the phone needs, so it trusts this page. It holds nothing secret."""
        file = self.life.root.parent / "runtime" / "tunnel" / "Ghostlight certificate.crt"
        if not file.exists():
            raise No("The phone isn’t set up yet.", 404)
        return SendFile(file, save=True)

    def read_private(self, *_):
        s = self.house.safe
        return {"set_up": s.room_is_set_up(), "open": s.room_is_open(), "program": bool(s.veracrypt()) or bool(s.pretend_room()), "pretend": bool(s.pretend_room()), "port": self.life.get("website", "room_port"), "at": self.life.get("times", "check_in"), "volume": str(s.volume())}

    def do_room_open(self, x):
        """Opens the lock, waits for it, then starts the room's own program."""
        s = self.house.safe
        self.lock_later = False
        why = s.open_room()
        if why:
            raise No(why)
        for _ in range(240):
            if s.room_is_open():
                break
            time.sleep(0.5)
        else:
            raise No("It’s still locked.")
        s.start_room_program()
        import http.client
        for _ in range(60):
            try:
                c = http.client.HTTPConnection("127.0.0.1", self.life.get("website", "room_port"), timeout=1)
                c.request("GET", "/there", headers={"Host": f"127.0.0.1:{self.life.get('website', 'room_port')}"})
                if c.getresponse().status == 200:
                    return {"port": self.life.get("website", "room_port")}
            except OSError:
                time.sleep(0.25)
        raise No("The room opened, but its page didn’t start. The log has the details.")

    def do_room_close(self, x):
        """Locks up, once the confidante has finished writing."""
        if self._still_writing() and not x.get("now"):
            self.lock_later = True
            return "It locks as soon as the confidante has written the next questions."
        self.house.safe.close_room()
        return "Locked."

    def _still_writing(self):
        p = self.house.safe.room_process
        return bool(p and p.poll() is None and (self.life.room / "left at the door" / "busy.txt").exists())

    def finish_locking(self):
        """Called every so often: the room locks itself once its own program says it's done."""
        if self.lock_later and not self._still_writing():
            self.lock_later = False
            self.house.safe.close_room()

    def do_room_maker(self, x):
        return self.house.safe.new_volume()

    def read_emergency(self, *_):
        have = {r["holder"]: r for r in self.ledger.all("SELECT * FROM vault_keys")}
        inside = [p.name for p in sorted((self.life.emergency / "what goes in").iterdir()) if not p.name.startswith(".")]
        out = []
        for h in HOLDERS:
            r = have.get(h, {})
            given = r.get("given") or ""
            old = given and (self.life.today() - dt.date.fromisoformat(given)).days > 365
            out.append({"holder": h, "given": given, "old": bool(old)})
        return {"holders": out, "inside": inside, "folder": str(self.life.emergency / "what goes in")}

    def do_vault_maker(self, x):
        """ReMemory's own page, kept on this computer, so it works with the internet off."""
        page = self.life.root.parent / "runtime" / "rememory" / "maker.html"
        if not page.exists():
            raise No("ReMemory’s page isn’t here yet. “More setup”, 1, in the Ghostlight folder, gets it.")
        import webbrowser
        webbrowser.open(page.as_uri())
        return "It’s open on the computer."

    def do_key_given(self, x):
        holder = need(x, "holder")
        if holder in HOLDERS:
            self.ledger.put("vault_keys", holder=holder, given=x.get("day") or self.life.today().isoformat(), note="")
        if self.ledger.value("SELECT count(*) FROM vault_keys WHERE given>?", (self.life.today() - dt.timedelta(days=60)).isoformat()) == len(HOLDERS):
            self.house.jobs.add("Paperwork", "Refresh the Shamir keys", 60, every=365, last=self.life.today().isoformat())

    # ================================================================ settings and the first questions
    def read_settings(self, *_):
        from ..settings import SETTINGS
        return {"sections": {s: {k: {"value": self.life.settings[s][k], "why": v[1]} for k, v in f.items()} for s, f in SETTINGS.items()}, "models": [{"name": m["name"], "gb": round(m.get("size", 0) / 1e9, 1)} for m in self.house.ai.models()], "picked": {r: self.house.ai.pick(r) for r in ("filing", "librarian", "mentor", "confidante")}, "meaning": self.house.ai.meaning_model(),
                "older": self.ledger.value("SELECT count(*) FROM documents WHERE state='carded' AND checked=0 AND made_by<>?", self.house.ai.pick("filing") or "") if self.house.ai.pick("filing") else 0,
                "file": str(self.life.settings_file), "root": str(self.life.root), "programs": self._programs()}

    def _programs(self):
        from ..readers import tesseract_path
        h = self.house
        ears = self.life.root.parent / "runtime" / "whisper"
        return [{"name": "Tesseract", "for": "reading scans", "here": bool(tesseract_path(self.life))}, {"name": "Ollama", "for": "the home AI", "here": h.ai.up() or bool(self._which("ollama", r"%LOCALAPPDATA%\Programs\Ollama\ollama.exe"))}, {"name": "KeePassXC", "for": "the vault", "here": bool(h.safe.keepassxc())}, {"name": "VeraCrypt", "for": "the private room", "here": bool(h.safe.veracrypt())},
                {"name": "Kopia", "for": "backups", "here": bool(h.backups.kopia())}, {"name": "Whisper model", "for": "voice notes", "here": ears.exists() and any((p / "model.bin").exists() for p in ears.glob("*"))}, {"name": "Obsidian", "for": "reading the notes, if wanted", "here": bool(self._which("obsidian", r"%LOCALAPPDATA%\Obsidian\Obsidian.exe", r"%LOCALAPPDATA%\Programs\Obsidian\Obsidian.exe", r"%ProgramFiles%\Obsidian\Obsidian.exe"))}]

    @staticmethod
    def _which(name, *places):
        from ..readers import find_program
        return find_program("", (name,), places)

    def do_settings(self, x):
        from ..settings import SETTINGS
        first = not self.life.get("you", "ready")
        for s, fields in x.items():
            for k, v in (fields or {}).items() if s in SETTINGS and isinstance(fields, dict) else ():
                if k not in SETTINGS[s] or (s, k) in (("light", "mad_money_a_month"), ("home_ai", "address")):
                    continue
                want = type(SETTINGS[s][k][0])
                self.life.settings[s][k] = bool(v) if want is bool else want(v)
        self.life.save_settings()
        if first and self.life.get("you", "ready"):
            self.house.jobs.add("Paperwork", "Plug test, from the guide", 30, every=365, last=self.life.today().isoformat())
        return "Saved."

    def do_redo(self, x):
        """A better model writes the cards again, from the originals. Checked ones are left alone."""
        n = self.house.lift.redo_with(sample=int(x["some"]) if x.get("some") else None)
        return f"{n} papers are in line. They’re read at night."

    def do_open_folder(self, x):
        """Opens one of Ghostlight's own folders on the computer."""
        places = {"inbox": self.life.inbox, "notes": self.life.notes, "archive": self.life.archive, "shelf": self.life.shelf, "music": self.life.music, "emergency": self.life.emergency / "what goes in", "life": self.life.root, "feeds": self.life.feeds}
        place = places.get(x.get("which"))
        if not place:
            raise No("That folder isn’t one of Ghostlight’s.")
        if os.name == "nt":
            os.startfile(place)
            return "It’s open on the computer."
        return str(place)

    def do_stop(self, x):
        self.stop()
        return "Ghostlight is stopping."

    def do_secret_look(self, x):
        """Whether a few typed words look like a password, before they're kept anywhere."""
        return {"why": look(str(x.get("text", "")))}
