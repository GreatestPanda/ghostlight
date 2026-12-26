"""Puts the parts together. Each one does one job and can be swapped without touching the others."""
import datetime as dt
import json
import threading

from .filing import Filing
from .home_ai import HomeAI
from .index import Index
from .ledger import Ledger, bring_back
from .life import Life
from .notes import Notes


class House:
    def __init__(self, root, clock=None, ai=None):
        self.life = (root if isinstance(root, Life) else Life(root, clock)).make_folders()
        self.busy = threading.RLock()                    # filing, cards and corrections take turns
        gone = not self.life.ledger_file.exists()
        copy = bring_back(self.life.ledger_file, self.life.ledger_dir / "copies", self.life.now())
        self.ledger = Ledger(self.life.ledger_file)
        self.index = Index(self.life.index_file)
        self.notes = Notes(self.life)
        self.ai = ai or HomeAI(self.life, self.log)
        self.filing = Filing(self)
        from .backups import Backups
        from .feeds import Feeds
        from .jobs import Jobs
        from .librarian import Librarian
        from .lift import Lift
        from .light import Light
        from .mentor import Mentor
        from .mirror import Mirror
        from .people import People
        from .safe import Safe
        from .shelf import Shelf
        from .watchdog import Watchdog
        self.shelf = Shelf(self)
        self.lift = Lift(self)
        self.librarian = Librarian(self)
        self.jobs = Jobs(self)
        self.light = Light(self)
        self.mirror = Mirror(self)
        self.people = People(self)
        self.mentor = Mentor(self)
        self.feeds = Feeds(self)
        self.safe = Safe(self)
        self.backups = Backups(self)
        self.watchdog = Watchdog(self)
        if self.ledger.meta("lit since") is None:
            self.ledger.set_meta("lit since", self.life.now().isoformat())
        self.jobs.first_time()
        self.mirror.first_time()
        self.watchdog.first_time()
        if copy:
            self._older_ledger(copy, "missing" if gone else "damaged")
        elif gone and self.life.fingerprints.exists():
            self.watchdog.speak("no ledger", "The ledger is missing, and so are its copies. The originals are all still here. Stop Ghostlight, plug in a backup drive, and pick 9 in “More setup”.", "act", "backups")

    def _older_ledger(self, copy, why):
        """The newest copy took the ledger's place. Papers filed after it was made go back in the inbox."""
        n = self.filing.strays_to_inbox()
        day = copy.stem.split()[1]
        self.log(f"The ledger was {why}. Its copy {copy.name} took its place, and {n} papers went back to the inbox.")
        self.watchdog.speak("older ledger", f"The ledger was {why}, so its copy from {dt.date.fromisoformat(day):%B} {int(day[8:])} took its place."
                            + (f" {n} paper{'s' if n > 1 else ''} filed since then {'are' if n > 1 else 'is'} back in the inbox." if n else ""), "know", "lounge")

    def catch_up(self):
        """The search index isn't in the backups, because it can be made again. This makes it when it's empty."""
        if self.ledger.value("SELECT count(*) FROM documents") and not self.index.count():
            self.log("The search index was empty, so it's being built again.")
            self.rebuild_index()
        self.shelf.start_over_if_empty()

    def log(self, text):
        now = self.life.now()
        try:
            with open(self.life.logs / f"{now:%Y-%m}.log", "a", encoding="utf-8") as f:
                f.write(f"{now:%Y-%m-%d %H:%M:%S}  {text}\n")
        except OSError:
            pass

    def rebuild_index(self):
        """Search can always be built again from what's on file."""
        for r in self.ledger.all("SELECT id FROM documents"):
            self.filing.put_in_index(r["id"])
        for p in self.ledger.all("SELECT kind, name, path, area FROM pages"):
            file = self.life.notes / p["path"]
            if file.exists():
                self.index.put(f"page:{p['kind']}:{p['name']}", file.read_text(encoding="utf-8").split("---", 2)[-1], p["name"], kind="page", area=p["area"])
        return self.index.count()

    def close(self):
        self.ledger.close()
        self.index.close()
        self.shelf.index.close()


def as_json(value, default=None):
    try:
        return json.loads(value) if value else default
    except ValueError:
        return default
