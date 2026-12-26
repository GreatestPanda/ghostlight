"""Backups: one drive at home and one at the far house, both locked before anything leaves this computer.

Kopia does the copying and the locking, and it asks for its password in its own window. Every run first
checks the originals for damage. Every run ends by bringing a few files back and comparing them.
"""
import datetime as dt
import json
import os
import random
import re
import shutil
import string
import subprocess
import sys
import tempfile
from pathlib import Path

from .filing import fingerprint, unlock_file
from .readers import find_program

MARK = "GHOSTLIGHT BACKUP.txt"
FOLDER = "Ghostlight backup"
PROGRAM = "Ghostlight program"
STARTERS = ("Start Ghostlight.bat", "Stop Ghostlight.bat", "Try the made-up life.bat", "More setup.bat", "Read me first.txt", "README.md", "LICENSE")
PLACES = {"home": ("the drive at home", "home_every_days"), "far": ("the drive at the far house", "far_every_days")}
LEAVE_OUT = """# What the backup leaves out: things that can be made again, and the ledger while it's in use.
/index/
/music/
/shelf/
/logs/
/feeds/phone/
/ledger/ledger.sqlite
/ledger/ledger.sqlite-wal
/ledger/ledger.sqlite-shm
/private-room/left at the door/
*.new
"""


def drives():
    """Every drive that's plugged in, except the one this computer starts from."""
    said = os.environ.get("GHOSTLIGHT_DRIVES")
    if said:
        return [Path(p) for p in said.split(os.pathsep) if p]
    if os.name == "nt":
        home = os.environ.get("SystemDrive", "C:").upper()
        return [Path(f"{c}:\\") for c in string.ascii_uppercase if f"{c}:" != home and c not in "AB" and os.path.exists(f"{c}:\\")]
    return [p for base in ("/media", "/run/media", "/mnt") for p in [*Path(base).glob("*"), *Path(base).glob("*/*")] if p.is_dir() and os.path.ismount(p)]


def find_drive(place):
    for d in drives():
        try:
            text = (d / MARK).read_text(encoding="utf-8")
        except OSError:
            continue
        if re.search(rf"(?m)^place: {place}\s*$", text):
            return d
    return None


def find_kopia(life):
    return find_program(life.get("backups", "kopia"), ("kopia",), (r"%LOCALAPPDATA%\Microsoft\WinGet\Links\kopia.exe", r"%ProgramFiles%\WinGet\Links\kopia.exe", r"%LOCALAPPDATA%\Programs\KopiaUI\resources\server\kopia.exe"))


def talk_to(exe, life):
    """Kopia, with a settings file of its own, so it never touches another Kopia on this computer."""
    conf = life.root.parent / "runtime" / "kopia" / "repository.config"
    conf.parent.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "KOPIA_CHECK_FOR_UPDATES": "false"}
    return lambda *a, **k: subprocess.run([exe, f"--config-file={conf}", *a], env=env, **k)


def snapshots(kopia):
    """Every backup in the store, newest first: [(when, what to restore from, files)]."""
    r = kopia("snapshot", "list", "--all", "--json", stdout=subprocess.PIPE)
    if r.returncode:
        return []
    rows = json.loads(r.stdout.decode("utf-8", "replace") or "[]") or []
    out = [(s["startTime"], s["rootEntry"]["obj"], (s["rootEntry"].get("summ") or {}).get("files", 0)) for s in rows if s.get("rootEntry")]
    return sorted(out, reverse=True)


def quiet(kopia, *a):
    return kopia(*a, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


class Backups:
    def __init__(self, house):
        self.house, self.life, self.ledger = house, house.life, house.ledger

    def kopia(self):
        return find_kopia(self.life)

    # ---------------------------------------------------------------- finding the drives
    def find(self, place):
        return find_drive(place)

    def blank_drives(self):
        """Drives that could become a backup drive. The one Ghostlight itself sits on doesn't count."""
        here, out = Path(self.life.root.anchor), []
        for d in drives():
            try:
                if d != here and not (d / MARK).exists():
                    room = shutil.disk_usage(d)
                    out.append({"drive": str(d), "free": room.free, "size": room.total})
            except OSError:
                continue
        return out

    def claim(self, drive, place):
        """Marks a drive as one of the two. This only adds one small text file."""
        if place not in PLACES or self.find(place):
            return False
        (Path(drive) / MARK).write_text(f"This drive holds a locked Ghostlight backup, in the folder “{FOLDER}”.\nIt opens only with Kopia (kopia.io) and its password.\nplace: {place}\n", encoding="utf-8")
        return True

    # ---------------------------------------------------------------- where things stand
    def last(self, place):
        return self.ledger.one("SELECT * FROM backups WHERE place=? AND state='good' ORDER BY id DESC LIMIT 1", place)

    def state(self):
        out = []
        for place, (label, key) in PLACES.items():
            last = self.last(place)
            every = int(self.life.get("backups", key))
            day = dt.date.fromisoformat(last["finished"][:10]) if last else None
            out.append({"place": place, "label": label, "last": day.isoformat() if day else "", "next": (day + dt.timedelta(days=every)).isoformat() if day else "", "days": (self.life.today() - day).days if day else None,
                        "files": last["files"] if last else None, "bytes": last["bytes"] if last else None, "tried_back": last["tried_back"] if last else None, "plugged in": bool(self.find(place))})
        return out

    def overdue(self, grace=0):
        """Backups past their time. A drive that was never set up doesn't count as late."""
        today, out = self.life.today(), []
        for s in self.state():
            if s["next"] and dt.date.fromisoformat(s["next"]) + dt.timedelta(days=grace) < today:
                out.append({"place": s["place"], "line": f"{s['label'][:1].upper()}{s['label'][1:]} was last updated {s['days']} days ago."})
        return out

    # ---------------------------------------------------------------- running one
    def run(self, place, say=print):
        """Runs in its own window, because Kopia asks for the password there. Returns True when all of it held."""
        led, now = self.ledger, self.life.now()
        row = led.insert("backups", place=place, started=now.isoformat(), state="running")

        def stop(why):
            led.update("backups", row, finished=self.life.now().isoformat(), state="stopped", said=why[:300])
            say(why)
            return False
        drive, exe = self.find(place), self.kopia()
        if not drive:
            return stop("That backup drive isn’t plugged in.")
        if not exe:
            return stop("Kopia isn’t installed yet.")
        say("1 of 6. Checking every original against its fingerprint.")
        found = self.house.filing.check_originals()
        if found["changed"] or found["gone"]:
            self.house.watchdog.originals(found)
            n = len(found["changed"]) + len(found["gone"])
            return stop(f"{n} original{'s' if n > 1 else ''} changed or went missing, so nothing was copied. The Archive page brings the good one{'s' if n > 1 else ''} back.")
        say(f"   {found['files']} originals, all as they were filed.")
        say("2 of 6. Copying the ledger the safe way, and saving it as plain tables.")
        led.safe_copy(self.life.ledger_dir / "copies", self.life.now())
        led.save_tables(self.life.ledger_dir / "tables")
        lists = self.life.root.parent / "outside" / "lists.toml"
        if lists.exists():
            shutil.copy2(lists, self.life.root / "outside lists.toml")
        ignore = self.life.root / ".kopiaignore"
        if not ignore.exists() or ignore.read_text(encoding="utf-8") != LEAVE_OUT:
            ignore.write_text(LEAVE_OUT, encoding="utf-8", newline="\n")
        repo = drive / FOLDER
        new = not (repo / "kopia.repository.f").exists() and not (repo / "kopia.repository").exists()
        kopia = talk_to(exe, self.life)
        try:
            if new:
                repo.mkdir(parents=True, exist_ok=True)
                say("3 of 6. Kopia is making a locked store on the drive. Give it a password no one could guess, and put it in the safe.")
                r = kopia("repository", "create", "filesystem", f"--path={repo}", "--no-check-for-updates")
            else:
                say("3 of 6. Kopia is asking for this backup’s password.")
                r = kopia("repository", "connect", "filesystem", f"--path={repo}", "--no-check-for-updates")
            if r.returncode:
                return stop("Kopia couldn’t open the store. Nothing was copied.")
            if new:
                kopia("policy", "set", "--global", "--compression=zstd")
            say("4 of 6. Copying what’s new.")
            r = kopia("snapshot", "create", str(self.life.root), "--json", stdout=subprocess.PIPE)
            if r.returncode:
                return stop("The copy didn’t finish.")
            shot = json.loads(r.stdout.decode("utf-8", "replace").strip().splitlines()[-1])
            root = shot["rootEntry"]["obj"]
            summary = shot["rootEntry"].get("summ") or {}
            say("5 of 6. Reading some of it back, and comparing a few originals.")
            if kopia("snapshot", "verify", "--verify-files-percent=10", shot["id"]).returncode:
                return stop("The copy is there, but part of it couldn’t be read back. The drive may be failing.")
            tried = self._bring_back(kopia, root)
            if tried is None:
                return stop("A file that was brought back didn’t match its original. The drive may be failing.")
        except (OSError, ValueError, KeyError, IndexError) as e:
            return stop(f"It stopped: {type(e).__name__}: {e}")
        finally:
            quiet(kopia, "repository", "disconnect")                                       # Kopia forgets the password
        say("6 of 6. Leaving Ghostlight itself and the home AI’s model beside it, so it can all be set up again with no internet.")
        try:
            say("   " + self._leave_program(drive, exe))
        except (OSError, ValueError, KeyError) as e:
            say(f"   That part didn’t finish: {e}. The backup itself is fine.")
        led.update("backups", row, finished=self.life.now().isoformat(), state="good", files=summary.get("files"), bytes=summary.get("size"), tried_back=tried, said="")
        self.house.watchdog.clear(f"backup {place}")
        self.house.jobs.did("Paperwork", f"Backed up to {PLACES[place][0]}", "backup", f"backup {row}")
        say(f"Done. {summary.get('files', 0):,} files are on {PLACES[place][0]}, and {tried} came back whole. Unplug the drive now.")
        return True

    # ---------------------------------------------------------------- the program, beside the locked store
    def _leave_program(self, drive, exe):
        """None of this is personal, so it isn't locked. With it, the drive can bring everything back on a computer that has nothing."""
        here, to = Path(__file__).resolve().parents[2], drive / PROGRAM
        want = {here / n: to / n for n in STARTERS if (here / n).exists()}
        want |= {p: to / p.relative_to(here) for p in (here / "app").rglob("*") if p.is_file() and "__pycache__" not in p.parts}
        want[Path(exe)] = to / "tools" / Path(exe).name
        base, files, name = self._model_files()
        want |= {base / f: to / "home AI" / "models" / f for f in files}
        ollama = Path(os.path.expandvars(r"%LOCALAPPDATA%\Programs\Ollama"))
        if os.name == "nt" and files and ollama.is_dir():                                  # without the parts for graphics cards, which are most of its size
            want |= {p: to / "home AI" / "Ollama" / p.relative_to(ollama) for p in ollama.rglob("*") if p.is_file() and not re.search(r"cuda|rocm|vulkan|mlx", p.relative_to(ollama).as_posix(), re.I)}
        new = {a: b for a, b in want.items() if not b.exists() or b.stat().st_size != a.stat().st_size or a.stat().st_mtime - b.stat().st_mtime > 3}
        need = sum(a.stat().st_size for a in new)
        said = ""
        if need > shutil.disk_usage(drive).free - 5e9:
            new = {a: b for a, b in new.items() if "home AI" not in b.parts}
            said = " There isn’t room for the home AI’s model on this drive, so it was left out."
        for a, b in new.items():
            b.parent.mkdir(parents=True, exist_ok=True)
            fresh = b.with_name(b.name + ".new")
            shutil.copy2(a, fresh)
            fresh.replace(b)
        for old in [p for p in (to / "app").rglob("*") if p.is_file() and here / p.relative_to(to) not in want]:       # parts an older version had
            old.unlink()
        return f"{len(new)} files copied." + (f" The model is {name}." if name and not said else "") + said if new else "It’s all there already."

    def _model_files(self):
        """The files of the models in use, the way Ollama keeps them."""
        base, files, ai = Path(os.environ.get("OLLAMA_MODELS") or Path.home() / ".ollama" / "models"), [], self.house.ai
        names = list(dict.fromkeys(n for n in [*(ai.pick(r) for r in ("filing", "librarian", "mentor", "confidante")), ai.meaning_model()] if n))
        for name in names:
            model, _, tag = name.partition(":")
            for page in base.glob(f"manifests*/*/{model if '/' in model else f'library/{model}'}/{tag or 'latest'}"):        # older and newer Ollamas name the folder differently
                m, own = json.loads(page.read_text(encoding="utf-8")), f"sha256-{fingerprint(page)}"
                files += [page.relative_to(base), *(Path("blobs") / d for d in [own, *(x["digest"].replace(":", "-") for x in [m["config"], *m["layers"]])])]
        return base, [f for f in dict.fromkeys(files) if (base / f).exists()], names[0] if files else ""

    # ---------------------------------------------------------------- getting originals back
    def bring_back(self, place, say=print):
        """Puts damaged or lost originals back, from the newest backup that has a good one. Returns True when all of them are right again."""
        drive, exe = self.find(place), self.kopia()
        if not drive or not exe:
            say("That backup drive isn’t plugged in." if not drive else "Kopia isn’t installed yet.")
            return False
        say("Checking every original against its fingerprint.")
        found = self.house.filing.check_originals()
        bad = found["changed"] + found["gone"]
        self.house.watchdog.originals()
        if not bad:
            say("All of them are as they were filed, so there’s nothing to bring back.")
            return True
        say(f"{len(bad)} to bring back. Kopia is asking for this backup’s password.")
        kopia, left = talk_to(exe, self.life), []
        if kopia("repository", "connect", "filesystem", f"--path={drive / FOLDER}", "--no-check-for-updates").returncode:
            say("Kopia couldn’t open the store. Nothing was changed.")
            return False
        try:
            roots = [root for _, root, _ in snapshots(kopia)]
            with tempfile.TemporaryDirectory() as tmp:
                for i, d in enumerate(bad):
                    good = self._good_copy(kopia, roots, d, Path(tmp) / str(i))
                    if good:
                        self.house.filing.put_back(d["id"], good)
                        unlock_file(good)
                        say(f"  Back: {d['name']}")
                    else:
                        left.append(d)
                        say(f"  Not in this backup: {d['name']}")
        finally:
            quiet(kopia, "repository", "disconnect")
        say("Done. " + ("All of them are as they were filed." if not left else f"{len(left)} couldn’t be found here. Try the other drive.") + " Unplug the drive now.")
        return not left

    @staticmethod
    def _good_copy(kopia, roots, d, folder):
        folder.mkdir()
        for root in roots:
            to = folder / Path(d["path"]).name
            if quiet(kopia, "restore", f"{root}/{d['path']}", str(to)) and to.exists():
                if fingerprint(to) == d["fingerprint"]:
                    return to
                unlock_file(to)
                to.unlink()
        return None

    def _bring_back(self, kopia, root, count=3):
        """Restore a few originals somewhere else and compare. Returns how many matched, or None."""
        rows = self.ledger.all("SELECT path, fingerprint FROM documents")
        good = 0
        with tempfile.TemporaryDirectory() as tmp:
            for i, d in enumerate(random.sample(rows, min(count, len(rows)))):
                to = Path(tmp) / f"{i}{Path(d['path']).suffix}"
                if not quiet(kopia, "restore", f"{root}/{d['path']}", str(to)) or not to.exists() or fingerprint(to) != d["fingerprint"]:
                    return None
                unlock_file(to)
                good += 1
        return good

    def open_window(self, place, job="backup"):
        """Starts a backup, or bringing files back, in a window of its own, so Kopia can ask for its password there."""
        if not self.find(place):
            return "That backup drive isn’t plugged in."
        if not self.kopia():
            return "Kopia isn’t installed yet."
        env = {**os.environ, "GHOSTLIGHT_LIFE": str(self.life.root), "PYTHONPATH": str(Path(__file__).resolve().parents[1])}
        args = [sys.executable.replace("pythonw", "python"), "-m", "ghostlight", job, place, "--wait"]
        if os.name == "nt":
            subprocess.Popen(args, env=env, creationflags=subprocess.CREATE_NEW_CONSOLE)
        else:
            subprocess.Popen(args, env=env)
        return ""


def everything_back(life, say=print, ask=input):
    """For a new computer, or after a disaster: a backup becomes the life folder here. Returns True when it's all in place."""
    from .house import House
    if life.ledger_file.exists():
        house = House(life)
        n = house.ledger.value("SELECT count(*) FROM documents")
        house.close()
        if n:
            say(f"There’s already a life here, with {n} papers in it. Rename its folder first, so nothing gets written over.")
            return False
    drive = next((d for d in map(find_drive, PLACES) if d), None)
    if not drive:
        say("Plug in one of the backup drives first.")
        return False
    exe = find_kopia(life) or next((str(p) for p in (drive / PROGRAM / "tools").glob("*kopia*")), "")
    if not exe:
        say("Kopia isn’t here, and it isn’t on the drive. Pick 1 in this menu to get it.")
        return False
    say("Kopia is asking for this backup’s password. It’s in the vault, and in the sealed spare sets.")
    kopia = talk_to(exe, life)
    if kopia("repository", "connect", "filesystem", f"--path={drive / FOLDER}", "--no-check-for-updates").returncode:
        say("Kopia couldn’t open the store.")
        return False
    try:
        shots = snapshots(kopia)[:9]
        if not shots:
            say("There’s no backup in it.")
            return False
        for i, (when, _, files) in enumerate(shots, 1):
            at = dt.datetime.fromisoformat(when.replace("Z", "+00:00")).astimezone()                  # Kopia writes it in UTC
            say(f"  {i}. {at:%B} {at.day}, {at.year}, {at:%H:%M}, {files:,} files")
        n = (ask("Which one? Press Enter for the newest. ") or "1").strip()
        if not n.isdigit() or not 1 <= int(n) <= len(shots):
            say("Nothing was changed.")
            return False
        if any(p.is_file() for p in life.ledger_dir.rglob("*")):                             # an empty life was started here first
            life.ledger_dir.rename(life.root / f"ledger before {dt.datetime.now():%Y-%m-%d %H%M%S}")
        say("Bringing it back. This can take a while.")
        if kopia("restore", shots[int(n) - 1][1], str(life.root)).returncode:
            say("Some of it didn’t come back. Try again, or use the other drive.")
            return False
    finally:
        quiet(kopia, "repository", "disconnect")
    life = type(life)(life.root)
    house = House(life)
    house.watchdog.clear("older ledger")
    say("Building the search index again.")
    house.rebuild_index()
    house.shelf.start_over_if_empty()
    found = house.filing.check_originals()
    house.watchdog.originals()
    lists, there = life.root / "outside lists.toml", life.root.parent / "outside" / "lists.toml"
    if lists.exists():
        there.parent.mkdir(exist_ok=True)
        shutil.copy2(lists, there)
    house.close()
    bad = len(found["changed"]) + len(found["gone"])
    say(f"Done. {found['files']} originals, {'all as they were filed' if not bad else f'and {bad} of them need a look'}. Start Ghostlight now.\nThe home AI, the phone and starting with the computer get set up again in this menu.")
    return True
