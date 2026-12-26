"""What happens by itself, and when. No other program has to be set up for any of it.

One thread keeps the time: the evening filing, feeds, the lamp, the watchdog's rounds.
The other works through whatever needs the home AI, one thing at a time, for as long as each one takes.
"""
import datetime as dt
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

from .home_ai import Off, Refused
from .life import clock_time
from .readers import quiet_window


class Scheduler:
    def __init__(self, house, outside=True):
        self.house, self.life, self.ledger = house, house.life, house.ledger
        self.stop_now = threading.Event()
        self.outside = outside
        self.doing = ""                                          # what the home AI is on right now, for the lobby
        self.threads = []
        self._tried_ai = 0.0
        self.rooms, self.later_open = None, None                 # set by the website: locking up, and the phone's tunnel

    def start(self):
        self.house.watchdog.back_again()
        self.house.lift.wake()
        for job in (self._keep_time, self._work):
            t = threading.Thread(target=job, daemon=True)
            t.start()
            self.threads.append(t)

    def stop(self):
        self.stop_now.set()
        for t in self.threads:
            t.join(3)
        self.house.watchdog.going()

    # ---------------------------------------------------------------- the clock
    def _keep_time(self):
        while not self.stop_now.is_set():
            self.tick()
            self.stop_now.wait(20)
        self.ledger.close()
        self.house.index.close()

    def _every(self, key, minutes):
        """True when it's been this long since the last time."""
        now, last = self.life.now(), self.ledger.meta(f"last {key}")
        if last and 0 <= (now - dt.datetime.fromisoformat(last)).total_seconds() < minutes * 60:
            return False
        self.ledger.set_meta(f"last {key}", now.isoformat())
        return True

    def _try(self, name, job, watched=False):
        """A job that fails is tried once more, then left to the watchdog."""
        for _ in range(2):
            try:
                out = job()
                if watched:
                    self.house.watchdog.ok(name)
                return out
            except Exception as e:
                self.house.log(f"{name}: {type(e).__name__}: {e}")
                if watched and not self.house.watchdog.failed(name, f"{type(e).__name__}: {e}"):
                    return None
        return None

    def tick(self):
        h, now = self.house, self.life.now()
        h.watchdog.heartbeat()
        self._try("handoff", self.take_handoff)
        if self.rooms:
            self._try("locking up", self.rooms.finish_locking)
        if self.later_open and self._every("tunnel", 1):         # the tunnel can come up after Ghostlight does
            try:
                self.later_open()
                self.later_open = None
            except OSError:
                pass
        self._try("lamp", h.light.watch_the_clock)
        if self.ledger.meta("day") != now.date().isoformat():
            self._try("a new day", self.new_day)
            self.ledger.set_meta("day", now.date().isoformat())
        if self._every("jobs note", 2):
            self._try("jobs note", h.jobs.take_in)
        if self._every("feeds", 30):
            self._try("feeds", lambda: h.feeds.look(), watched=True)
        if self.evening_is_due():
            self._try("filing", self.evening, watched=True)
        if h.mentor.is_due():
            self._try("review", h.mentor.open_review)
        if self._every("rounds", 15):
            self._try("rounds", h.watchdog.rounds)
        if self.outside and self._every("outside", 60 * 22):
            self._try("outside", self.send_outside)

    def new_day(self):
        """Just after midnight, or at the first start of the day."""
        h = self.house
        h.light.close_days()
        h.mirror.snapshot()
        h.feeds.freshen_calendars()
        self._try("ledger copy", lambda: (self.ledger.safe_copy(self.life.ledger_dir / "copies", self.life.now()), self.ledger.save_tables(self.life.ledger_dir / "tables")), watched=True)
        last = self.ledger.meta("last_check")
        if not last or (self.life.now() - dt.datetime.fromisoformat(last["at"])).days >= 30:
            self._try("originals", lambda: h.watchdog.originals(h.filing.check_originals()), watched=True)

    def last_evening(self):
        now, at = self.life.now(), clock_time(self.life.get("times", "evening"))
        today = dt.datetime.combine(now.date(), at)
        return today if today <= now else today - dt.timedelta(days=1)

    def evening_is_due(self):
        """The filing runs once an evening. If the computer was off then, it runs at the next start."""
        last = self.ledger.meta("last_filing")
        since = dt.datetime.fromisoformat(last["at"]) if last else None
        begun = self.ledger.meta("lit since")
        if since is None:
            since = dt.datetime.fromisoformat(begun) if begun else self.life.now()
        return since < self.last_evening()

    def evening(self, by="evening"):
        """The day's papers go in together: the phone's first, then everything in the inbox."""
        self.house.feeds.phone_to_inbox()
        said = self.house.filing.run(by=by)
        if said["trouble"] and len(said["trouble"]) == len(self.house.filing.waiting()) and not said["filed"]:
            raise OSError(f"{said['trouble'][0][0]}: {said['trouble'][0][1]}")
        self._try("the book", self.house.librarian.reading_question)
        return said

    # ---------------------------------------------------------------- the handoff slot, from this side
    def take_handoff(self):
        """Lines approved in the private room. They're filed right away, and nothing says what stayed in."""
        base = self.life.inbox / "from the private room"
        for path in sorted(base.glob("*.txt")) if base.exists() else []:
            text = path.read_text(encoding="utf-8")
            self.read_handoff(text)
            self.house.filing.run(by="handoff", only=[path])
        door = self.life.room / "left at the door" / "last call.txt"
        if door.exists():
            day = door.read_text(encoding="utf-8").strip()[:10]
            if day != self.ledger.meta("check-in"):
                self.ledger.set_meta("check-in", day)
                self.ledger.set_meta(f"check-in {day}", True)

    def read_handoff(self, text):
        h, tomorrow, plain = self.house, self.life.today() + dt.timedelta(days=1), []
        got = {}
        for line in text.split("\n"):
            key, _, value = line.partition(": ")
            if key in ("Tomorrow’s frog", "First step", "Part of life", "In progress", "Low-battery card") and value.strip():
                got[key] = value.strip()
            elif line.strip():
                plain.append(line.strip().removeprefix("- "))
        if got.get("Tomorrow’s frog"):
            day = tomorrow if self.life.now().hour >= 12 else self.life.today()          # a call after midnight is still about the coming day
            what = got["Tomorrow’s frog"]
            job = next((j for j in h.jobs.all() if j["text"].lower() == what.lower() and not j["ticked"]), None)
            h.jobs.pick_frog(day, what, got.get("Part of life") or (job["part"] if job else "Work"), job["minutes"] if job else 30, job["key"] if job else None, note=got.get("First step", ""))
        if got.get("In progress"):
            h.mentor.set_thread(got["In progress"])
        if got.get("Low-battery card"):
            h.mentor.add_card(got["Low-battery card"])
        if plain:
            h.people.suggest_from("\n".join(plain), "from the private room")

    # ---------------------------------------------------------------- the helper that goes online
    def send_outside(self):
        """Starts the outside helper. It's told its own folder and nothing else."""
        place = self.life.root.parent / "outside"
        if not (place / "lists.toml").exists():
            return
        app = str(Path(__file__).resolve().parents[1])
        keep = ("SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "PATH", "TEMP", "TMP", "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY", "SSL_CERT_FILE", "LANG", "USERPROFILE", "HOME", "LOCALAPPDATA", "APPDATA", "USERNAME")
        env = {k: v for k, v in os.environ.items() if k.upper() in keep} | {"PYTHONPATH": app}
        subprocess.Popen([sys.executable, "-m", "ghostlight.outside", str(place)], env=env, cwd=str(place), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **quiet_window())

    # ---------------------------------------------------------------- the home AI's work
    def is_night(self):
        t, a, b = self.life.now().time(), clock_time(self.life.get("times", "night_starts"), "22:30"), clock_time(self.life.get("times", "night_ends"), "07:00")
        return a <= t or t < b if a > b else a <= t < b

    def _work(self):
        self._try("the index", self.house.catch_up)
        while not self.stop_now.is_set():
            try:
                did = self.work_once()
            except (Off, Refused) as e:
                did = False
                self.house.log(f"home AI: {e}")
            except Exception as e:
                did = False
                self.house.log(f"home AI work: {type(e).__name__}: {e}")
            self.doing = ""
            if not did:
                self.stop_now.wait(20)
        self.ledger.close()
        self.house.index.close()

    def work_once(self):
        """One piece of work. Questions come first, then new papers, then whatever can wait for the night."""
        h, ai = self.house, self.house.ai

        def do(what, job):
            self.doing = what
            return job()
        if not ai.up():
            if h.lift.next_job(hearing=True) and do("a recording", lambda: h.lift.step(hearing=True)):       # Whisper doesn't need Ollama
                return True
            if h.life.get("home_ai", "start_ollama") and time.time() - self._tried_ai > 600 and (h.lift.waiting() or h.librarian.waiting()):
                self._tried_ai = time.time()
                ai.start()
            if self.is_night() and self._every("shelf", 60 * 12):
                return bool(h.shelf.look_over())
            return False
        night = self.is_night()
        older = {"always": True, "night": night}.get(h.life.get("home_ai", "older_papers"), False)
        if h.librarian.waiting() and do("a question", h.librarian.step):
            return True
        if h.mentor.review_is_open() and do("the weekly review", h.mentor.write_words):
            return True
        job = h.lift.next_job(older)
        if job:
            name = self.ledger.value("SELECT original_name FROM documents WHERE id=?", job["doc"]) or "a paper"
            if do(name, lambda: h.lift.step(older)):
                return True
        if h.ai.meaning_model() and do("search by meaning", lambda: h.lift.give_meaning(8)):
            return True
        if night or h.life.get("home_ai", "older_papers") == "always":
            if do("summaries", h.lift.sum_up_one):
                return True
            if self._every("shelf", 60 * 12) and do("the shelf", h.shelf.look_over):
                return True
            if do("the shelf", h.shelf.card_one):
                return True
        return False
