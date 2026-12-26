"""The ledger: rows and columns, in one SQLite file.

Anything that fits a table lives here: what was filed, dates, amounts, tracking, who lends what.
It's copied the safe way before every run, and saved as plain CSV tables too.
"""
import csv
import datetime as dt
import json
import re
import shutil
import sqlite3
import threading

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS runs(id INTEGER PRIMARY KEY, kind TEXT, started TEXT, finished TEXT, by TEXT, note TEXT, undone TEXT);

CREATE TABLE IF NOT EXISTS documents(
  id INTEGER PRIMARY KEY, fingerprint TEXT UNIQUE, name TEXT, path TEXT, original_name TEXT, source TEXT, sender TEXT,
  kind TEXT, bytes INTEGER, made_on TEXT, arrived TEXT, filed TEXT, area TEXT DEFAULT 'unsorted', state TEXT DEFAULT 'filed',
  text_path TEXT, text_by TEXT, text_quality REAL, pages INTEGER,
  card TEXT, what TEXT, one_line TEXT, summary TEXT, when_date TEXT, serious TEXT DEFAULT '',
  made_by TEXT, card_on TEXT, checked INTEGER DEFAULT 0, checked_on TEXT, paper TEXT DEFAULT '', part_of INTEGER, run INTEGER);
CREATE INDEX IF NOT EXISTS documents_when ON documents(when_date);
CREATE TABLE IF NOT EXISTS threads(id INTEGER PRIMARY KEY, doc INTEGER, kind TEXT, name TEXT, part TEXT, quote TEXT, by TEXT, run INTEGER, UNIQUE(doc, kind, name));
CREATE INDEX IF NOT EXISTS threads_name ON threads(kind, name);
CREATE TABLE IF NOT EXISTS facts(id INTEGER PRIMARY KEY, doc INTEGER, kind TEXT, label TEXT, value TEXT, number REAL, quote TEXT, area TEXT, by TEXT, run INTEGER);
CREATE TABLE IF NOT EXISTS pages(kind TEXT, name TEXT, path TEXT, opened TEXT, area TEXT DEFAULT 'personal', stale INTEGER DEFAULT 1, PRIMARY KEY(kind, name));
CREATE TABLE IF NOT EXISTS names(kind TEXT, other TEXT, name TEXT, PRIMARY KEY(kind, other));
CREATE TABLE IF NOT EXISTS queue(id INTEGER PRIMARY KEY, doc INTEGER, job TEXT, added TEXT, rank INTEGER, tries INTEGER DEFAULT 0, state TEXT DEFAULT 'waiting', said TEXT, not_before TEXT, UNIQUE(doc, job));
CREATE TABLE IF NOT EXISTS questions(id INTEGER PRIMARY KEY, asked TEXT, doc INTEGER, kind TEXT, text TEXT, choices TEXT, about TEXT, soon INTEGER DEFAULT 0, state TEXT DEFAULT 'open', answer TEXT, answered TEXT);
CREATE TABLE IF NOT EXISTS held(id INTEGER PRIMARY KEY, found TEXT, name TEXT, path TEXT, why TEXT, state TEXT DEFAULT 'held', settled TEXT);

CREATE TABLE IF NOT EXISTS due(id INTEGER PRIMARY KEY, on_date TEXT, what TEXT, amount REAL, doc INTEGER, area TEXT DEFAULT 'personal', part TEXT DEFAULT 'Paperwork', confirmed INTEGER DEFAULT 0, state TEXT DEFAULT 'open', done_on TEXT, minutes INTEGER DEFAULT 15, by TEXT, run INTEGER);
CREATE TABLE IF NOT EXISTS parts(name TEXT PRIMARY KEY, in_tune TEXT, place INTEGER, state TEXT DEFAULT '', state_on TEXT, active INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS done(id INTEGER PRIMARY KEY, day TEXT, at TEXT, part TEXT, what TEXT, kind TEXT, job TEXT, area TEXT DEFAULT 'personal');
CREATE INDEX IF NOT EXISTS done_part ON done(part, day);
CREATE TABLE IF NOT EXISTS mix(day TEXT, slot TEXT, part TEXT, what TEXT, minutes INTEGER, job TEXT, due INTEGER, why TEXT, state TEXT DEFAULT 'open', note TEXT DEFAULT '', PRIMARY KEY(day, slot));
CREATE TABLE IF NOT EXISTS skips(job TEXT, day TEXT, PRIMARY KEY(job, day));
CREATE TABLE IF NOT EXISTS days(day TEXT PRIMARY KEY, low INTEGER DEFAULT 0, slips INTEGER, paid REAL, closed TEXT, note TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS late(id INTEGER PRIMARY KEY, key TEXT, what TEXT, since TEXT, until TEXT);
CREATE TABLE IF NOT EXISTS mad_money(id INTEGER PRIMARY KEY, day TEXT, amount REAL, note TEXT);
CREATE TABLE IF NOT EXISTS basics(day TEXT, name TEXT, level INTEGER, PRIMARY KEY(day, name));

CREATE TABLE IF NOT EXISTS stats(name TEXT PRIMARY KEY, unit TEXT, better TEXT, place INTEGER, active INTEGER DEFAULT 1, source TEXT DEFAULT 'typed in');
CREATE TABLE IF NOT EXISTS readings(id INTEGER PRIMARY KEY, stat TEXT, day TEXT, value REAL, source TEXT, note TEXT DEFAULT '', UNIQUE(stat, day, source));
CREATE TABLE IF NOT EXISTS snapshots(month TEXT, stat TEXT, value REAL, unit TEXT, PRIMARY KEY(month, stat));
CREATE TABLE IF NOT EXISTS snapshot_words(month TEXT PRIMARY KEY, words TEXT);
CREATE TABLE IF NOT EXISTS workouts(id INTEGER PRIMARY KEY, day TEXT, exercise TEXT, weight REAL, reps INTEGER, source TEXT, UNIQUE(day, exercise, weight, reps, source));
CREATE TABLE IF NOT EXISTS food(id INTEGER PRIMARY KEY, day TEXT, what TEXT, protein REAL, calories REAL, source TEXT);
CREATE TABLE IF NOT EXISTS runs_logged(id INTEGER PRIMARY KEY, day TEXT, miles REAL, seconds REAL, best_three REAL, file TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS pages_read(day TEXT, book TEXT, pages INTEGER, last_page INTEGER, source TEXT, PRIMARY KEY(day, book, source));

CREATE TABLE IF NOT EXISTS ties(id INTEGER PRIMARY KEY, person TEXT, thing TEXT, reach TEXT, sure TEXT, checked TEXT, note TEXT DEFAULT '', source TEXT DEFAULT 'typed in', state TEXT DEFAULT 'now', added TEXT);
CREATE TABLE IF NOT EXISTS events(uid TEXT, starts TEXT, ends TEXT, all_day INTEGER, title TEXT, place TEXT, people TEXT, source TEXT, PRIMARY KEY(uid, starts));
CREATE TABLE IF NOT EXISTS nearby(id INTEGER PRIMARY KEY, source TEXT, title TEXT, body TEXT, link TEXT, starts TEXT, fetched TEXT, UNIQUE(source, title, starts));
CREATE TABLE IF NOT EXISTS clips(id INTEGER PRIMARY KEY, day TEXT, name TEXT, place TEXT, what TEXT, project TEXT, area TEXT, where_kept TEXT, sensitive INTEGER DEFAULT 0, UNIQUE(name, day));
CREATE TABLE IF NOT EXISTS seen(source TEXT, item TEXT, day TEXT, PRIMARY KEY(source, item));

CREATE TABLE IF NOT EXISTS asks(id INTEGER PRIMARY KEY, asked TEXT, question TEXT, area TEXT, state TEXT DEFAULT 'waiting', answer TEXT, sources TEXT, sure TEXT, model TEXT, finished TEXT, seconds REAL);
CREATE TABLE IF NOT EXISTS reviews(week TEXT PRIMARY KEY, written TEXT, facts TEXT, words TEXT, model TEXT, state TEXT DEFAULT 'open', closed TEXT);
CREATE TABLE IF NOT EXISTS contract_days(contract TEXT, day TEXT, kept INTEGER, note TEXT DEFAULT '', PRIMARY KEY(contract, day));

CREATE TABLE IF NOT EXISTS signals(job TEXT PRIMARY KEY, label TEXT, every_hours REAL, last_ok TEXT, last_try TEXT, failed INTEGER DEFAULT 0, said TEXT);
CREATE TABLE IF NOT EXISTS alerts(id INTEGER PRIMARY KEY, raised TEXT, key TEXT, level TEXT, text TEXT, room TEXT, button TEXT, cleared TEXT);
CREATE TABLE IF NOT EXISTS backups(id INTEGER PRIMARY KEY, place TEXT, started TEXT, finished TEXT, state TEXT, files INTEGER, bytes INTEGER, tried_back INTEGER, said TEXT);
CREATE TABLE IF NOT EXISTS vault_keys(holder TEXT PRIMARY KEY, given TEXT, note TEXT);

CREATE TABLE IF NOT EXISTS contacts(name TEXT PRIMARY KEY, phone TEXT, email TEXT, birthday TEXT, source TEXT, added TEXT);
CREATE TABLE IF NOT EXISTS shelf_files(id INTEGER PRIMARY KEY, path TEXT UNIQUE, folder TEXT, kind TEXT, name TEXT, bytes INTEGER, changed REAL, state TEXT, why TEXT DEFAULT '', pages INTEGER, card TEXT DEFAULT '', card_by TEXT DEFAULT '', fine INTEGER DEFAULT 0, looked TEXT);
CREATE TABLE IF NOT EXISTS goal_log(id INTEGER PRIMARY KEY, goal TEXT, day TEXT, value REAL, note TEXT DEFAULT '');
"""


def sound(file):
    """Whether SQLite can read it and finds nothing broken."""
    db = None
    try:
        db = sqlite3.connect(file, timeout=30)
        return db.execute("PRAGMA quick_check(1)").fetchone()[0] == "ok"
    except sqlite3.DatabaseError as e:
        return not re.search("malformed|not a database|corrupt", str(e))          # being busy isn't being broken
    finally:
        if db is not None:
            db.close()


def bring_back(file, copies, now):
    """A ledger that's gone or broken gets its newest good copy back. Returns that copy, or None when nothing was wrong."""
    there = file.exists() and file.stat().st_size > 0
    if there and sound(file):
        return None
    good = next((c for c in sorted(copies.glob("ledger *.sqlite"), reverse=True) if sound(c)), None)
    if not good:
        if there:
            raise RuntimeError("The ledger is damaged, and there's no good copy in ledger/copies. Bring one back from a backup drive.")
        return None
    for end in ("", "-wal", "-shm"):                      # what's left of the old one goes aside, or it would spoil the new one
        old = file.with_name(file.name + end)
        if old.exists():
            old.replace(file.with_name(f"broken {now:%Y-%m-%d %H%M%S}{end}"))
    shutil.copy2(good, file)
    return good


class Ledger:
    """One connection per thread, so the website and the background jobs can work side by side."""

    def __init__(self, file):
        self.file = file
        self._local = threading.local()
        self.lock = threading.RLock()
        with self.lock:
            self.db.executescript(SCHEMA)
            self.db.commit()

    @property
    def db(self):
        db = getattr(self._local, "db", None)
        if db is None:
            self.file.parent.mkdir(parents=True, exist_ok=True)
            db = sqlite3.connect(self.file, timeout=60)
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("PRAGMA synchronous=NORMAL")
            self._local.db = db
        return db

    def close(self):
        db = getattr(self._local, "db", None)
        if db is not None:
            db.close()
            self._local.db = None

    # ---- small helpers
    def all(self, sql, *args):
        return [dict(r) for r in self.db.execute(sql, args)]

    def one(self, sql, *args):
        row = self.db.execute(sql, args).fetchone()
        return dict(row) if row else None

    def value(self, sql, *args):
        row = self.db.execute(sql, args).fetchone()
        return row[0] if row else None

    def run(self, sql, *args):
        with self.lock:
            cur = self.db.execute(sql, args)
            self.db.commit()
            return cur

    def insert(self, table, **row):
        keys = list(row)
        marks = ", ".join("?" for _ in keys)
        cur = self.run(f"INSERT INTO {table}({', '.join(keys)}) VALUES({marks})", *row.values())
        return cur.lastrowid

    def put(self, table, **row):
        """Insert, or replace the row with the same key."""
        keys = list(row)
        marks = ", ".join("?" for _ in keys)
        return self.run(f"INSERT OR REPLACE INTO {table}({', '.join(keys)}) VALUES({marks})", *row.values())

    def update(self, table, id_, **row):
        sets = ", ".join(f"{k}=?" for k in row)
        self.run(f"UPDATE {table} SET {sets} WHERE id=?", *row.values(), id_)

    def meta(self, key, default=None):
        value = self.value("SELECT value FROM meta WHERE key=?", key)
        return default if value is None else json.loads(value)

    def set_meta(self, key, value):
        self.put("meta", key=key, value=json.dumps(value))

    # ---- runs: every change an AI or a program makes belongs to one, so it can be undone
    def start_run(self, kind, now, by=""):
        return self.insert("runs", kind=kind, started=now.isoformat(), by=by)

    def end_run(self, run, now, note=""):
        self.update("runs", run, finished=now.isoformat(), note=note)

    # ---- copies
    def safe_copy(self, folder, now, keep=21):
        """SQLite's own backup command. Copying the file while it's in use can leave a broken copy."""
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / f"ledger {now:%Y-%m-%d %H%M%S}.sqlite"
        fresh = target.with_suffix(".new")
        copy = sqlite3.connect(fresh)
        try:
            self.db.backup(copy)
            ok = copy.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        finally:
            copy.close()
        if not ok:
            raise RuntimeError("The ledger's copy didn't pass its check.")
        fresh.replace(target)
        kept, months = 0, set()
        for old in sorted(folder.glob("ledger *.sqlite"), reverse=True):
            month = old.name[7:14]
            if kept < keep or month not in months:      # the newest ones, and one from each month
                kept += 1
                months.add(month)
                continue
            old.unlink(missing_ok=True)
        return target

    def save_tables(self, folder):
        """Every table as a CSV file, so any spreadsheet can open it even if SQLite is gone."""
        folder.mkdir(parents=True, exist_ok=True)
        names = [r["name"] for r in self.all("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
        for name in names:
            cur = self.db.execute(f"SELECT * FROM {name}")
            fresh = folder / f"{name}.new"
            with open(fresh, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f)
                w.writerow([c[0] for c in cur.description])
                w.writerows(cur)
            fresh.replace(folder / f"{name}.csv")
        return len(names)


def day(value):
    """A date from ISO text, or None."""
    try:
        return dt.date.fromisoformat(str(value)[:10])
    except ValueError:
        return None
