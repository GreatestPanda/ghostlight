"""Where everything lives, and what time it is.

A Life is one folder. Everything personal sits under it, in formats other programs can open:
plain folders, Markdown notes, CSV lists and one SQLite file.
"""
import datetime as dt
import functools
import os
from pathlib import Path

from . import settings as settings_file

FOLDERS = (
    "inbox", "inbox/business", "inbox/personal", "inbox/held for you",
    "cabinet/raw-archive", "cabinet/text", "cabinet/notes",
    "ledger/copies", "ledger/tables", "index", "logs",
    "feeds/calendar", "feeds/runs", "feeds/numbers", "feeds/reading", "feeds/phone",
    "safe", "private-room", "emergency-vault/what goes in", "music", "shelf",
)


class Life:
    def __init__(self, root, clock=None):
        self.root = Path(root).resolve()
        r = self.root
        self.inbox, self.held = r / "inbox", r / "inbox" / "held for you"
        self.cabinet = r / "cabinet"
        self.archive, self.text, self.notes = (self.cabinet / n for n in ("raw-archive", "text", "notes"))
        self.corrections, self.fingerprints = self.cabinet / "corrections.csv", self.cabinet / "fingerprints.csv"
        self.ledger_dir = r / "ledger"
        self.ledger_file = self.ledger_dir / "ledger.sqlite"
        self.index_file, self.shelf_index_file = r / "index" / "index.sqlite", r / "index" / "shelf.sqlite"
        self.allowed = r / "allowed-folders.csv"
        self.feeds, self.logs = r / "feeds", r / "logs"
        self.safe, self.room = r / "safe", r / "private-room"
        self.emergency, self.music, self.shelf = r / "emergency-vault", r / "music", r / "shelf"
        self.settings_file = r / "settings.toml"
        self.clock = clock
        self.settings = settings_file.load(self.settings_file)

    # ---- time
    def now(self):
        if self.clock:
            return self.clock()
        return dt.datetime.now().replace(microsecond=0)

    def today(self):
        return self.now().date()

    # ---- setting it up
    def make_folders(self):
        for name in FOLDERS:
            (self.root / name).mkdir(parents=True, exist_ok=True)
        if not self.settings_file.exists():
            settings_file.save(self.settings_file, self.settings)
        return self

    def save_settings(self):
        settings_file.save(self.settings_file, self.settings)

    def get(self, section, key):
        return self.settings[section][key]

    def set(self, section, key, value):
        self.settings[section][key] = value
        self.save_settings()

    # ---- paths as the ledger keeps them: relative, with forward slashes, so the folder can move
    def rel(self, path):
        return Path(path).resolve().relative_to(self.root).as_posix()

    def abs(self, rel):
        path = (self.root / rel).resolve()
        if self.root not in path.parents and path != self.root:
            raise ValueError("That path is outside this life's folder.")
        return path

    def is_demo(self):
        return (self.root / "MADE-UP LIFE.txt").exists()


def taking_turns(f):
    """Whatever writes to the notes or the ledger's records does it one at a time."""
    @functools.wraps(f)
    def turn(self, *a, **k):
        with self.house.busy:
            return f(self, *a, **k)
    return turn


def clock_time(text, fallback="20:30"):
    """'20:30' as a time. Bad text falls back instead of stopping anything."""
    for t in (text, fallback):
        try:
            h, m = str(t).split(":")
            return dt.time(int(h), int(m))
        except (ValueError, AttributeError):
            continue
    return dt.time(20, 30)


def default_root():
    """life/ beside app/, unless GHOSTLIGHT_LIFE says otherwise."""
    said = os.environ.get("GHOSTLIGHT_LIFE")
    return Path(said) if said else Path(__file__).resolve().parents[2] / "life"
