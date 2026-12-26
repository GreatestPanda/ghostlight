"""The daily mix: one big step, called the frog, and two small ones, each from a different part of life.

Jobs are checkboxes in one plain note, cabinet/notes/jobs/Jobs.md. The small ones are picked by a plain
sort, so this works with every AI off. A missed day leaves nothing behind: the picks are fresh each day.
"""
import datetime as dt
import re

from . import history
from .life import taking_turns

FILE = "jobs/Jobs.md"
SMALL = 15
PARTS = (
    ("Home", "Clean enough for a surprise visit, and nothing broken"),
    ("Paperwork", "Nothing late and nothing unopened"),
    ("Health", "Moving most days, and no checkup put off"),
    ("People", "Nobody waiting for an answer"),
    ("Money", "Every bill and subscription known"),
    ("Work", "No client or boss left waiting"),
    ("Learning", "Something always being read or practiced"),
)
HEAD = """# Jobs

One line is one job, under the part of life it belongs to. In brackets: how long it takes, and how often it comes back.
A letter in front says what skipping it costs: A is serious, B is mild, C is nothing, D goes to someone else, E gets dropped.
Tick a box here or on the stat page. Both count.
"""
LINE = re.compile(r"^\s*[-*] \[( |x|X)\] (?:([A-Ea-e])[:.)] )?(.+?)\s*$")
STAMP = re.compile(r"\s*✓ (\d{4}-\d{2}-\d{2})$")
BRACKET = re.compile(r"\s*\(([^()]*)\)$")
SPAN = {"day": 1, "week": 7, "month": 30, "year": 365}


def read_line(line, part):
    m = LINE.match(line)
    if not m:
        return None
    text, job = m[3], {"part": part, "letter": (m[2] or "").upper(), "ticked": m[1] != " ", "minutes": SMALL, "every": 0, "by": "", "last": "", "stamp": ""}
    s = STAMP.search(text)
    if s:
        job["stamp"], text = s[1], text[:s.start()]
    b = BRACKET.search(text)
    if b:
        said, known = {}, True
        for token in (t.strip().lower() for t in b[1].split(",")):
            if n := re.fullmatch(r"(?:about )?(\d+) ?(?:min|mins|minutes|m)", token):
                said["minutes"] = int(n[1])
            elif n := re.fullmatch(r"(\d+(?:\.\d)?) ?(?:h|hour|hours)", token):
                said["minutes"] = round(float(n[1]) * 60)
            elif n := re.fullmatch(r"every (?:(\d+) )?(day|week|month|year)s?", token):
                said["every"] = int(n[1] or 1) * SPAN[n[2]]
            elif n := re.fullmatch(r"(by|last) (\d{4}-\d{2}-\d{2})", token):
                said[n[1]] = n[2]
            else:
                known = False
        if known and said:
            job.update(said)
            text = text[:b.start()]
    job["text"] = text.strip()
    job["key"] = f"{part}|{job['text'].lower()}"
    return job


def write_line(job):
    inside = [f"{job['minutes']} min"]
    if job["every"]:
        inside.append(f"every {job['every']} days" if job["every"] > 1 else "every day")
    if job["by"]:
        inside.append(f"by {job['by']}")
    if job["last"]:
        inside.append(f"last {job['last']}")
    return f"- [{'x' if job['ticked'] else ' '}] {job['letter'] + ': ' if job['letter'] else ''}{job['text']} ({', '.join(inside)})" + (f" ✓ {job['stamp']}" if job["stamp"] else "")


class Jobs:
    def __init__(self, house):
        self.house, self.life, self.ledger, self.notes = house, house.life, house.ledger, house.notes

    def first_time(self):
        if not self.ledger.value("SELECT count(*) FROM parts"):
            for i, (name, tune) in enumerate(PARTS):
                self.ledger.insert("parts", name=name, in_tune=tune, place=i)
        if not (self.life.notes / FILE).exists():
            self._write([(p, []) for p in self.parts()])

    def parts(self):
        return [r["name"] for r in self.ledger.all("SELECT name FROM parts WHERE active=1 ORDER BY place, name")]

    @taking_turns
    def set_parts(self, rows):
        """[(name, what in tune looks like)] in order. A part that's left out keeps its history."""
        self.ledger.run("UPDATE parts SET active=0")
        for i, (name, tune) in enumerate(rows):
            self.ledger.run("INSERT INTO parts(name, in_tune, place, active) VALUES(?,?,?,1) ON CONFLICT(name) DO UPDATE SET in_tune=excluded.in_tune, place=excluded.place, active=1", name.strip(), tune.strip(), i)
        have = dict(self._sections())
        self._write([(p, have.get(p, [])) for p in self.parts()] + [(p, l) for p, l in have.items() if p not in self.parts() and l])

    # ---------------------------------------------------------------- the note
    def _sections(self):
        """[(part, [lines])] as they stand in the note. Lines that aren't jobs are kept."""
        path = self.life.notes / FILE
        out, now = [], None
        for line in (path.read_text(encoding="utf-8").split("\n") if path.exists() else []):
            if line.startswith("## "):
                now = (line[3:].strip(), [])
                out.append(now)
            elif now is not None and line.strip():
                now[1].append(line)
        return out

    def _write(self, sections):
        parts = [HEAD.strip()]
        for part, lines in sections:
            parts.append(f"## {part}\n\n" + "\n".join(lines) if lines else f"## {part}")
        self.notes.touched.discard(FILE)
        if self.notes.write_text(FILE, "\n\n".join(parts) + "\n"):
            history.save(self.life.notes, [FILE], "Jobs")

    def all(self):
        return [j for part, lines in self._sections() for l in lines if (j := read_line(l, part))]

    def get(self, key):
        return next((j for j in self.all() if j["key"] == key), None)

    @taking_turns
    def change(self, key, new):
        """Swap one job's line. new=None takes it out."""
        out = []
        for part, lines in self._sections():
            kept = []
            for l in lines:
                j = read_line(l, part)
                if j and j["key"] == key:
                    if new is not None and new["part"] == part:
                        kept.append(write_line(new))
                else:
                    kept.append(l)
            out.append((part, kept))
        if new is not None and new["part"] != key.split("|")[0]:
            for part, kept in out:
                if part == new["part"]:
                    kept.append(write_line(new))
        self._write(out)

    @taking_turns
    def add(self, part, text, minutes=SMALL, every=0, letter="", by="", last=""):
        text = re.sub(r"\s+", " ", text).strip()
        if not text:
            return None
        job = {"part": part, "text": text, "minutes": int(minutes or SMALL), "every": int(every or 0), "letter": letter.upper()[:1], "by": by or "", "last": last, "ticked": False, "stamp": "", "key": f"{part}|{text.lower()}"}
        if self.get(job["key"]):
            return job["key"]
        sections = self._sections()
        if part not in [p for p, _ in sections]:
            sections.append((part, []))
        for p, lines in sections:
            if p == part:
                lines.append(write_line(job))
        self._write(sections)
        return job["key"]

    @taking_turns
    def finish(self, key, day=None, kind="job"):
        """Done. A job that comes back counts from today, not from a calendar."""
        job, day = self.get(key), day or self.life.today()
        if not job:
            return
        self.did(job["part"], job["text"], kind, key, day)
        if job["every"]:
            self.change(key, {**job, "last": day.isoformat(), "ticked": False, "stamp": ""})
        else:
            self.change(key, {**job, "ticked": True, "stamp": day.isoformat()})
        self.ledger.run("DELETE FROM skips WHERE job=?", key)

    def did(self, part, what, kind="job", key=None, day=None, area="personal"):
        day = day or self.life.today()
        if key and self.ledger.value("SELECT count(*) FROM done WHERE day=? AND job=?", day.isoformat(), key):
            return
        self.ledger.insert("done", day=day.isoformat(), at=self.life.now().isoformat(), part=part, what=what, kind=kind, job=key, area=area)

    @taking_turns
    def take_in(self):
        """Boxes ticked by hand in the note count too. Old finished lines leave the note; the ledger keeps them."""
        old = (self.life.today() - dt.timedelta(days=14)).isoformat()
        for j in self.all():
            if j["ticked"] and not j["stamp"]:
                self.finish(j["key"])
            elif j["ticked"] and j["stamp"] < old:
                self.change(j["key"], None)

    # ---------------------------------------------------------------- picking the day's jobs
    def ready(self, job, day):
        if job["ticked"] or job["letter"] in ("D", "E"):
            return False
        if job["every"] and job["last"]:
            return dt.date.fromisoformat(job["last"]) + dt.timedelta(days=job["every"]) <= day
        return True

    def waits(self, day):
        """How many days since each part of life got something. Never counts as the longest wait."""
        last = {r["part"]: r["d"] for r in self.ledger.all("SELECT part, max(day) AS d FROM done WHERE day<=? GROUP BY part", day.isoformat())}
        out = []
        for i, p in enumerate(self.parts()):
            days = (day - dt.date.fromisoformat(last[p])).days if last.get(p) else None
            out.append({"part": p, "days": days, "sort": (-(days if days is not None else 9999), i)})
        return sorted(out, key=lambda r: r["sort"])

    def next_small(self, part, day, but=()):
        rows = [j for j in self.all() if j["part"] == part and j["minutes"] <= SMALL and self.ready(j, day) and j["key"] not in but]
        return min(rows, key=lambda j: (j["by"] or "9999", j["letter"] or "B", self._last_skip(j["key"]), 0), default=None)

    def _last_skip(self, key):
        return self.ledger.value("SELECT max(day) FROM skips WHERE job=?", key) or ""

    @taking_turns
    def mix(self, day=None):
        """The day's jobs. Asking again gives the same ones back, and only an empty spot gets filled."""
        day = day or self.life.today()
        d = day.isoformat()
        low = self.is_low(d)
        rows = {r["slot"]: r for r in self.ledger.all("SELECT * FROM mix WHERE day=?", d)}
        want = ("small 1",) if low else ("frog", "small 1", "small 2")
        if not all(s in rows for s in want):
            self._pick(day, rows, low)
            rows = {r["slot"]: r for r in self.ledger.all("SELECT * FROM mix WHERE day=?", d)}
        return [rows[s] for s in want if s in rows]

    def _put(self, day, slot, part, what, minutes, job=None, due=None, why="", note=""):
        self.ledger.put("mix", day=day.isoformat(), slot=slot, part=part, what=what, minutes=minutes, job=job, due=due, why=why, state="open", note=note)

    def _pick(self, day, rows, low):
        here = [r for s, r in rows.items() if not (low and s == "frog")]
        used_parts, used_jobs, used_due = {r["part"] for r in here}, {r["job"] for r in here}, {r["due"] for r in here}
        if "frog" not in rows and not low:
            f = next((o for o in self.offers(day) if not o["quick"]), None)
            if f:
                self._put(day, "frog", f["part"], f["what"], f["minutes"], f["job"], f["due"], f["why"])
                used_parts.add(f["part"]), used_jobs.add(f["job"]), used_due.add(f["due"])
        begun = dt.date.fromisoformat((self.ledger.meta("lit since") or day.isoformat())[:10])
        waits = [w["part"] for w in self.waits(day)]
        long = {w["part"] for w in self.waits(day) if (w["days"] if w["days"] is not None else (day - begun).days) >= 6}
        for part in waits if "small 1" not in rows else ():                   # the longest wait always goes first
            if part in used_parts and part not in long:                       # a week's wait beats the one-part-one-job rule
                continue
            j = self.next_small(part, day, used_jobs)
            if j:
                self._put(day, "small 1", part, j["text"], j["minutes"], j["key"], why="The longest wait")
                used_parts.add(part), used_jobs.add(j["key"])
                break
        if low or "small 2" in rows:
            return
        quick = [q for q in self.ledger.all("SELECT * FROM due WHERE state='open' AND on_date<=? AND minutes<=? ORDER BY on_date", (day + dt.timedelta(days=14)).isoformat(), SMALL) if q["id"] not in used_due]
        for q in quick:                                                       # something quick with a date, unless its part already has a job
            if q["part"] in used_parts and dt.date.fromisoformat(q["on_date"]) > day + dt.timedelta(days=2):
                continue
            self._put(day, "small 2", q["part"], q["what"], q["minutes"], due=q["id"], why=self.when(q["on_date"], day))
            return
        for part in waits:
            if part in used_parts:
                continue
            j = self.next_small(part, day, used_jobs)
            if j:
                self._put(day, "small 2", part, j["text"], j["minutes"], j["key"], why="The next longest wait")
                return

    @staticmethod
    def when(iso, day):
        d = dt.date.fromisoformat(iso)
        n = (d - day).days
        return f"Was due {d:%B} {d.day}" if n < 0 else "Due today" if n == 0 else "Due tomorrow" if n == 1 else f"Due {d:%B} {d.day}"

    def offers(self, day, limit=6):
        """What could be the frog: the closest dates, then what costs most to skip, then the bigger jobs."""
        out, turn = [], {w["part"]: i for i, w in enumerate(self.waits(day))}
        for q in self.ledger.all("SELECT * FROM due WHERE state='open' AND on_date<=? ORDER BY on_date", (day + dt.timedelta(days=14)).isoformat()):
            quick = q["minutes"] <= SMALL and q["on_date"] > (day + dt.timedelta(days=1)).isoformat()             # small enough for a small job
            out.append({"part": q["part"], "what": q["what"], "minutes": q["minutes"], "job": None, "due": q["id"], "why": self.when(q["on_date"], day), "quick": quick, "sort": (4 if quick else 0, q["on_date"], 0)})
        for j in self.all():
            if self.ready(j, day) and (j["letter"] == "A" or j["minutes"] > SMALL or j["by"]):
                soon = j["by"] and j["by"] <= (day + dt.timedelta(days=14)).isoformat()
                out.append({"part": j["part"], "what": j["text"], "minutes": j["minutes"], "job": j["key"], "due": None, "why": self.when(j["by"], day) if j["by"] else {"A": "Skipping it is serious"}.get(j["letter"], "A bigger one"), "quick": False,
                            "sort": (0 if soon else 1 if j["letter"] == "A" else 3, j["by"] or "9999", turn.get(j["part"], 99))})
        out.sort(key=lambda o: o["sort"])
        return [{k: v for k, v in o.items() if k != "sort"} for o in out[:limit]]

    def pick_frog(self, day, what, part="Work", minutes=30, job=None, due=None, why="Picked the night before", note=""):
        """Tomorrow's most important thing, picked the night before."""
        self._put(day, "frog", part, what, int(minutes or 30), job, due, why, note)

    @taking_turns
    def tick(self, day, slot, state):
        """done or not today."""
        r = self.ledger.one("SELECT * FROM mix WHERE day=? AND slot=?", day, slot)
        if not r or r["state"] == state:
            return r
        self.ledger.run("UPDATE mix SET state=? WHERE day=? AND slot=?", state, day, slot)
        on = dt.date.fromisoformat(day)
        if state == "done":
            if r["job"]:
                self.finish(r["job"], on, "frog" if slot == "frog" else "job")
            elif r["due"]:
                self.pay_due(r["due"], on)
            else:
                self.did(r["part"], r["what"], "frog" if slot == "frog" else "job", f"mix {day} {slot}", on)
        elif state == "not today" and r["job"]:
            self.ledger.put("skips", job=r["job"], day=day)
        return self.ledger.one("SELECT * FROM mix WHERE day=? AND slot=?", day, slot)

    def often_skipped(self):
        """Three skips change the job: make it smaller, hand it over, or drop it."""
        out = []
        for r in self.ledger.all("SELECT job, count(*) AS n FROM skips GROUP BY job HAVING n>=3"):
            j = self.get(r["job"])
            if j and not j["ticked"]:
                out.append({**j, "skips": r["n"]})
        return out

    # ---------------------------------------------------------------- dates
    def add_due(self, on_date, what, amount=None, part="Paperwork", minutes=SMALL, area="personal", doc=None):
        return self.ledger.insert("due", on_date=on_date, what=what, amount=amount, part=part, minutes=int(minutes or SMALL), area=area, doc=doc, confirmed=1, by="a person")

    def pay_due(self, id_, day=None):
        q, day = self.ledger.one("SELECT * FROM due WHERE id=?", id_), day or self.life.today()
        if q and q["state"] == "open":
            self.ledger.update("due", id_, state="done", done_on=day.isoformat())
            self.did(q["part"], q["what"], "due", f"due {id_}", day, q["area"])

    def drop_due(self, id_):
        self.ledger.update("due", id_, state="dropped", done_on=self.life.today().isoformat())

    def coming_up(self, limit=8):
        return self.ledger.all("SELECT u.*, d.card FROM due u LEFT JOIN documents d ON d.id=u.doc WHERE u.state='open' ORDER BY u.on_date, u.id LIMIT ?", limit)

    # ---------------------------------------------------------------- low days
    def is_low(self, d):
        if self.ledger.meta(f"level {d}"):                               # said to be a level day, whatever ran low
            return False
        if self.ledger.value("SELECT low FROM days WHERE day=?", d):
            return True
        return bool(self.ledger.value("SELECT count(*) FROM basics WHERE day=? AND level=0", d))

    def low_day(self, day, yes=True):
        """One small job and no frog. The big one stays on its list for another day."""
        d = day.isoformat()
        self.ledger.run("INSERT INTO days(day, low) VALUES(?,?) ON CONFLICT(day) DO UPDATE SET low=excluded.low", d, int(yes))
        self.ledger.set_meta(f"level {d}", not yes)
        self.pick_again(d)

    def pick_again(self, d):
        """The small jobs change with the kind of day, as long as nothing is done yet."""
        if not self.ledger.value("SELECT count(*) FROM mix WHERE day=? AND state='done'", d):
            self.ledger.run("DELETE FROM mix WHERE day=? AND slot<>'frog'", d)

    def dots(self, part, day):
        """Which days this month a part of life got something."""
        first = day.replace(day=1).isoformat()
        got = {r["day"] for r in self.ledger.all("SELECT DISTINCT day FROM done WHERE part=? AND day>=? AND day<=?", part, first, day.isoformat())}
        return [int((day.replace(day=1) + dt.timedelta(days=i)).isoformat() in got) for i in range(day.day)]
