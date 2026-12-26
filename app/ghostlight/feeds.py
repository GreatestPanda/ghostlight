"""Live feeds: numbers and dates that go straight to the ledger, without passing through the inbox.

Each kind has its own folder under life/feeds. Whatever lands there is read once, and again when it changes.
  calendar  .ics files        runs     .gpx, .kml, .kmz or .tcx      numbers  .csv from a bank or a workout app
  reading   KOReader's log    phone    where the phone's files land
"""
import csv
import datetime as dt
import io
import json
import math
import re
import shutil
import sqlite3
import zipfile
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

from . import readers
from .check import _year
from .notes import safe_name

THREE = 4828.032                                       # three miles, in meters
WEEK = ("MO", "TU", "WE", "TH", "FR", "SA", "SU")
OUTLOOK = {"Pacific Standard Time": "America/Los_Angeles", "Mountain Standard Time": "America/Denver", "US Mountain Standard Time": "America/Phoenix", "Central Standard Time": "America/Chicago", "Eastern Standard Time": "America/New_York", "GMT Standard Time": "Europe/London", "W. Europe Standard Time": "Europe/Berlin"}
LIFTS = {"bench": "Bench press", "bench press": "Bench press", "squat": "Squat", "deadlift": "Deadlift", "press": "Overhead press", "ohp": "Overhead press", "row": "Row", "pullup": "Pull-up", "pullups": "Pull-up", "pull-ups": "Pull-up", "curl": "Curl"}


# ---------------------------------------------------------------- calendars
def _when(params, value):
    """An ICS date or time as it's written: (datetime, all day, its zone). No zone means this computer's own time."""
    v = value.strip()
    if re.fullmatch(r"\d{8}", v):
        return dt.datetime.strptime(v, "%Y%m%d"), True, None
    m = re.fullmatch(r"(\d{8}T\d{6})(Z?)", v)
    if not m:
        return None, False, None
    t, zone, named = dt.datetime.strptime(m[1], "%Y%m%dT%H%M%S"), None, re.search(r"TZID=\"?([^\";:]+)", params)
    if m[2]:
        zone = dt.timezone.utc
    elif named:
        try:
            zone = ZoneInfo(OUTLOOK.get(named[1], named[1]))
        except (KeyError, ValueError, OSError):          # an unknown zone name: the clock time as written
            pass
    return t, False, zone


def _home(t, zone):
    """The same moment in this computer's own time."""
    return t.replace(tzinfo=zone).astimezone().replace(tzinfo=None) if t and zone else t


def _repeat(start, rule, until_day, zone=None):
    """The days a repeating event falls on, in its own zone, the first included, up to until_day."""
    r = dict(p.split("=", 1) for p in rule.upper().split(";") if "=" in p)
    step, count = max(1, int(r.get("INTERVAL", 1))), int(r["COUNT"]) if r.get("COUNT", "").isdigit() else None
    end = dt.datetime.combine(until_day + dt.timedelta(days=1), dt.time(23, 59))
    if r.get("UNTIL"):
        u, all_day, its = _when("", r["UNTIL"])
        if u and its:
            u = u.replace(tzinfo=its).astimezone(zone).replace(tzinfo=None)
        if u:
            end = min(end, u + (dt.timedelta(hours=23, minutes=59) if all_day else dt.timedelta()))
    freq, days, n = r.get("FREQ", ""), [d for d in r.get("BYDAY", "").split(",") if d], 0
    monthdays = [int(d) for d in r.get("BYMONTHDAY", "").split(",") if re.fullmatch(r"-?\d+", d)]

    def spots():
        if freq == "DAILY":
            d = start
            while True:
                if not days or WEEK[d.weekday()] in days:
                    yield d
                d += dt.timedelta(days=step)
        elif freq == "WEEKLY":
            week = start - dt.timedelta(days=start.weekday())
            want = sorted(WEEK.index(d[-2:]) for d in days if d[-2:] in WEEK) or [start.weekday()]
            while True:
                for w in want:
                    d = week + dt.timedelta(days=w)
                    if d >= start:
                        yield d
                week += dt.timedelta(weeks=step)
        elif freq in ("MONTHLY", "YEARLY"):
            y, m = start.year, start.month
            while y < 2200:
                first = start.replace(year=y, month=m, day=1)
                last = ((first + dt.timedelta(days=32)).replace(day=1) - dt.timedelta(days=1)).day
                found = []
                if days:
                    for d in days:
                        k = re.fullmatch(r"([+-]?\d+)?([A-Z]{2})", d)
                        if not k or k[2] not in WEEK:
                            continue
                        hits = [i for i in range(1, last + 1) if first.replace(day=i).weekday() == WEEK.index(k[2])]
                        if k[1]:
                            i = int(k[1])
                            hits = [hits[i - 1 if i > 0 else i]] if abs(i) <= len(hits) else []
                        found += hits
                elif monthdays:
                    found = [d if d > 0 else last + 1 + d for d in monthdays if 0 < abs(d) <= last]
                elif start.day <= last:
                    found = [start.day]
                for i in sorted(set(found)):
                    d = first.replace(day=i)
                    if d >= start:
                        yield d
                if freq == "YEARLY":
                    y += step
                else:
                    y, m = y + (m - 1 + step) // 12, (m - 1 + step) % 12 + 1
        else:
            yield start
            return
    for d in spots():
        if d > end or (count is not None and n >= count) or n > 3000:
            return
        n += 1
        yield d


def read_calendar(text, first, last):
    """Every event between two days, repeating ones included."""
    text = re.sub(r"\r?\n[ \t]", "", text)
    plain = lambda s: re.sub(r"\\([,;\\])", r"\1", s.replace("\\n", " ").replace("\\N", " ")).strip()
    events, moved = [], set()
    for block in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", text, re.S):
        block = re.sub(r"BEGIN:VALARM.*?END:VALARM", "", block, flags=re.S)
        e = {"uid": "", "title": "", "place": "", "people": [], "rule": "", "skip": set(), "start": None, "end": None, "zone": None, "all_day": False, "instead": None, "off": False}
        for line in block.split("\n"):
            m = re.match(r"([A-Z\-]+)((?:;[^:]*)*):(.*)$", line.strip().replace("mailto:", "mailto="), re.I)
            if not m:
                continue
            k, p, v = m[1].upper(), m[2], m[3]
            if k == "UID":
                e["uid"] = v
            elif k == "SUMMARY":
                e["title"] = plain(v)
            elif k == "LOCATION":
                e["place"] = plain(v)
            elif k == "DTSTART":
                e["start"], e["all_day"], e["zone"] = _when(p, v)
            elif k == "DTEND":
                e["end"] = _home(*_when(p, v)[::2])
            elif k == "RRULE":
                e["rule"] = v
            elif k == "EXDATE":
                e["skip"] |= {t for x in v.split(",") if (t := _home(*_when(p, x)[::2]))}
            elif k == "RECURRENCE-ID":
                e["instead"] = _home(*_when(p, v)[::2])
            elif k == "STATUS":
                e["off"] = v.upper() == "CANCELLED"
            elif k in ("ATTENDEE", "ORGANIZER"):
                name = re.search(r"CN=\"?([^\";:]+)", p)
                e["people"].append((name[1] + " " if name else "") + v.replace("mailto=", ""))
        if e["start"]:
            events.append(e)
            if e["instead"]:
                moved.add((e["uid"], e["instead"]))
    out = []
    for e in events:
        if e["off"]:
            continue
        long = (e["end"] - _home(e["start"], e["zone"])) if e["end"] else dt.timedelta()
        for s in _repeat(e["start"], e["rule"], last, e["zone"]) if e["rule"] and not e["instead"] else [e["start"]]:
            s = _home(s, e["zone"])
            if s in e["skip"] or (not e["instead"] and (e["uid"], s) in moved) or not first <= s.date() <= last:
                continue
            out.append({"uid": e["uid"] or f"{e['title']}{e['start']}", "starts": s.isoformat(timespec="minutes"), "ends": (s + long).isoformat(timespec="minutes"), "all_day": int(e["all_day"]), "title": e["title"], "place": e["place"], "people": ", ".join(e["people"])})
    return out


# ---------------------------------------------------------------- runs
def _track(path):
    """[(seconds, latitude, longitude)] from a GPX, TCX, KML or KMZ file."""
    raw = path.read_bytes()
    if path.suffix.lower() == ".kmz":
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            raw = z.read(next(n for n in z.namelist() if n.lower().endswith(".kml")))
    local, out, whens, spots = (lambda e: e.tag.rsplit("}", 1)[-1]), [], [], []
    clock = lambda t: dt.datetime.fromisoformat(t.strip().replace("Z", "+00:00")).timestamp()
    for e in ElementTree.fromstring(raw).iter():
        t = local(e)
        if t == "trkpt":
            when = next((c.text for c in e if local(c) == "time" and c.text), None)
            if when:
                out.append((clock(when), float(e.get("lat")), float(e.get("lon"))))
        elif t == "Trackpoint":
            got = {local(c): c.text for c in e.iter()}
            if got.get("Time") and got.get("LatitudeDegrees"):
                out.append((clock(got["Time"]), float(got["LatitudeDegrees"]), float(got["LongitudeDegrees"])))
        elif t == "when" and e.text:
            whens.append(clock(e.text))
        elif t == "coord":
            spots.append([float(x) for x in e.text.split()[:2]] if e.text and len(e.text.split()) > 1 else None)
    out += [(w, s[1], s[0]) for w, s in zip(whens, spots) if s]
    return sorted(out)


def _meters(a, b):
    p1, p2 = math.radians(a[1]), math.radians(b[1])
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(b[2] - a[2]) / 2) ** 2
    return 2 * 6371008.8 * math.asin(min(1, math.sqrt(h)))


def read_run(path):
    """Miles, seconds, the fastest three miles in it, and its day."""
    track = _track(path)
    if len(track) < 2:
        return None
    far, best, j = [0.0], None, 0
    for a, b in zip(track, track[1:]):
        step = _meters(a, b)
        far.append(far[-1] + (step if b[0] > a[0] and step / (b[0] - a[0]) < 12 else 0))   # a jump faster than anyone runs is a bad fix
    for i in range(1, len(track)):                                          # for each finish, the latest start that leaves three miles
        while j + 1 < i and far[i] - far[j + 1] >= THREE:
            j += 1
        if far[i] - far[j] >= THREE:
            seg = far[j + 1] - far[j]
            part = (far[i] - THREE - far[j]) / seg if seg else 0
            took = track[i][0] - (track[j][0] + part * (track[j + 1][0] - track[j][0]))
            best = took if best is None or took < best else best
    return {"day": dt.datetime.fromtimestamp(track[0][0]).date().isoformat(), "miles": round(far[-1] / 1609.344, 2), "seconds": round(track[-1][0] - track[0][0]), "best_three": round(best) if best else None}


# ---------------------------------------------------------------- the folders
class Feeds:
    def __init__(self, house):
        self.house, self.life, self.ledger = house, house.life, house.ledger

    def _fresh(self, folder, endings):
        """Files in a feed folder that are new, or changed since they were read."""
        base = self.life.root.parent / "outside" / "found" if folder == "outside" else self.life.feeds / folder
        for path in sorted(base.rglob("*")) if base.exists() else []:
            if path.is_file() and path.suffix.lower() in endings and not path.name.startswith((".", "~")):
                st = path.stat()
                mark = f"{folder}/{path.relative_to(base).as_posix()}|{st.st_size}|{int(st.st_mtime)}"
                if not self.ledger.value("SELECT count(*) FROM seen WHERE source='feed' AND item=?", mark):
                    yield path, mark

    def look(self):
        """Read whatever is new. Returns what came in, and what couldn't be read."""
        got, trouble = {}, []
        for folder, endings, read in (("calendar", {".ics"}, self.calendar), ("outside", {".ics"}, self.calendar), ("runs", {".gpx", ".kml", ".kmz", ".tcx"}, self.run), ("numbers", {".csv", ".tsv"}, self.numbers),
                                      ("outside", {".csv"}, self.numbers), ("reading", {".sqlite3", ".sqlite", ".db"}, self.koreader), ("phone", {".vcf"}, self.house.people.take_contacts), ("phone", {".ics"}, self.calendar), ("phone", {".gpx", ".kml", ".kmz", ".tcx"}, self.run)):
            for path, mark in self._fresh(folder, endings):
                try:
                    n = read(path) or 0
                    got[folder] = got.get(folder, 0) + n
                    self.ledger.put("seen", source="feed", item=mark, day=self.life.today().isoformat())
                except Exception as e:
                    trouble.append((path.name, f"{type(e).__name__}: {e}"[:200]))
                    self.house.log(f"feed {folder}/{path.name}: {type(e).__name__}: {e}")
        self.nearby()
        return got, trouble

    def calendar(self, path):
        today = self.life.today()
        source = f"{path.parent.name}/{path.name}"
        rows = read_calendar(readers.decode(path.read_bytes()), today - dt.timedelta(days=60), today + dt.timedelta(days=200))
        self.ledger.run("DELETE FROM events WHERE source=?", source)
        for e in rows:
            self.ledger.put("events", **e, source=source)
        return len(rows)

    def freshen_calendars(self):
        """Repeating events are worked out 200 days ahead, so each calendar is read again once a week."""
        self.ledger.run("DELETE FROM seen WHERE source='feed' AND item LIKE '%.ics|%' AND day<?", (self.life.today() - dt.timedelta(days=7)).isoformat())

    # ---- running
    def run(self, path):
        r = read_run(path)
        if not r or r["miles"] < 0.3:
            return 0
        self.log_run(r["day"], r["miles"], r["seconds"], r["best_three"], path.name)
        return 1

    def log_run(self, day, miles, seconds, best_three, file):
        self.ledger.run("INSERT INTO runs_logged(day, miles, seconds, best_three, file) VALUES(?,?,?,?,?) ON CONFLICT(file) DO UPDATE SET day=excluded.day, miles=excluded.miles, seconds=excluded.seconds, best_three=excluded.best_three", day, miles, seconds, best_three, file)
        self.house.jobs.did("Health", f"Ran {miles:g} miles", "logged", f"run {day} {file}", dt.date.fromisoformat(day))
        if best_three:
            self._best("3-mile time", day, "SELECT min(best_three) FROM runs_logged WHERE best_three IS NOT NULL AND day BETWEEN ? AND ?", "runs")

    def _best(self, stat, day, sql, source, *args):
        """The best in the ninety days up to a day, written on that day."""
        d = dt.date.fromisoformat(day)
        best = self.ledger.value(sql, *args, (d - dt.timedelta(days=90)).isoformat(), day)
        if best is not None and self.ledger.value("SELECT count(*) FROM stats WHERE name=?", stat):
            self.house.mirror.write(stat, best, day, source)

    # ---- lifting
    def lift(self, day, exercise, weight, reps, source="typed in"):
        name = LIFTS.get(exercise.strip().lower(), exercise.strip()[:1].upper() + exercise.strip()[1:])
        self.ledger.run("INSERT OR IGNORE INTO workouts(day, exercise, weight, reps, source) VALUES(?,?,?,?,?)", day, name, float(weight), int(reps), source)
        self.house.jobs.did("Health", "Worked out", "logged", f"workout {day}", dt.date.fromisoformat(day))
        if "bench" in name.lower() and not re.search(r"incline|decline|dumbbell|\bdb\b|close", name, re.I):
            self._best("Bench max", day, "SELECT max(weight) FROM workouts WHERE lower(exercise) LIKE '%bench%' AND lower(exercise) NOT LIKE '%incline%' AND lower(exercise) NOT LIKE '%decline%' AND lower(exercise) NOT LIKE '%dumbbell%' AND lower(exercise) NOT LIKE '%close%' AND reps>=1 AND day BETWEEN ? AND ?", "workouts")
        return name

    # ---- tables from other programs
    def numbers(self, path):
        """Works out what a table holds from its headings: balances, lifts, food or the mirror's own numbers."""
        text = readers.decode(path.read_bytes())
        rows = list(csv.reader(io.StringIO(text), csv.Sniffer().sniff(text[:4000], ",;\t") if text.strip() else "excel"))
        if len(rows) < 2:
            return 0
        head = [h.strip().lower() for h in rows[0]]
        col = lambda *names: next((i for n in names for i, h in enumerate(head) if h == n or h.startswith(n + " (") or h.startswith(n + "_")), None)
        day_, value_ = col("date", "day", "start_time", "start time", "posted"), col("balance", "value", "amount")
        num = lambda s: float(re.sub(r"[^\d.\-]", "", s.replace("(", "-")) or "nan")
        n, today = 0, self.life.today().isoformat()

        def day_of(r):
            if day_ is None or not r[day_].strip():
                return today
            s = r[day_].strip()
            for f in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%d %b %Y", "%b %d, %Y"):
                try:
                    return dt.datetime.strptime(s[:10] if f == "%Y-%m-%d" else re.sub(r",? \d{1,2}:\d{2}.*$", "", s), f).date().isoformat()
                except ValueError:
                    continue
            m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{2,4})", s)
            return dt.date(_year(m[3]), int(m[1]), int(m[2])).isoformat() if m else today
        lift_, weight_, reps_ = col("exercise name", "exercise", "exercise_title"), col("weight", "weight_lbs", "weight_kg"), col("reps")
        account_, stat_, protein_ = col("account", "account name", "name"), col("stat", "measure"), col("protein")
        if lift_ is not None and weight_ is not None and reps_ is not None:
            kilos = "kg" in head[weight_]
            for r in rows[1:]:
                if len(r) > max(lift_, weight_, reps_) and r[weight_].strip() and r[reps_].strip():
                    w, k = num(r[weight_]), num(r[reps_])
                    if w == w and k == k and k >= 1:
                        self.lift(day_of(r), r[lift_], round(w * 2.20462, 1) if kilos else w, k, path.name)
                        n += 1
        elif protein_ is not None:
            cal_ = col("energy", "calories")
            for r in rows[1:]:
                if len(r) > protein_ and r[protein_].strip():
                    self.ledger.run("DELETE FROM food WHERE day=? AND source=?", day_of(r), path.name)
                    self.ledger.insert("food", day=day_of(r), what="the day's total", protein=num(r[protein_]), calories=num(r[cal_]) if cal_ is not None and r[cal_].strip() else None, source=path.name)
                    n += 1
        elif stat_ is not None and value_ is not None:
            for r in rows[1:]:
                if len(r) > max(stat_, value_) and r[stat_].strip():
                    from .mirror import read_value
                    name = next((s["name"] for s in self.ledger.all("SELECT name FROM stats") if s["name"].lower() == r[stat_].strip().lower()), r[stat_].strip())
                    v = read_value(r[value_], self.house.mirror.unit(name))
                    if v is not None:
                        self.ledger.run("INSERT OR IGNORE INTO stats(name, unit, better, place) VALUES(?,'','up',50)", name)
                        self.house.mirror.write(name, v, day_of(r), path.name)
                        n += 1
        elif account_ is not None and value_ is not None and "balance" in head[value_]:
            for r in sorted(rows[1:], key=lambda r: day_of(r) if len(r) > max(account_, value_) else ""):
                if len(r) > max(account_, value_) and r[account_].strip() and num(r[value_]) == num(r[value_]):
                    self.house.mirror.account(r[account_].strip(), num(r[value_]), day_of(r), path.name)
                    n += 1
        else:
            raise ValueError("Its headings aren't ones this knows. It needs account and balance, or stat and value, or exercise, weight and reps.")
        return n

    # ---- reading
    def koreader(self, path):
        """KOReader's own log of pages turned, in its statistics file."""
        copy = self.life.root / "index" / "reading.copy"
        shutil.copy2(path, copy)
        db = sqlite3.connect(copy)
        try:
            rows = db.execute("SELECT b.title, p.page, p.start_time, p.total_pages FROM page_stat_data p JOIN book b ON b.id=p.id_book ORDER BY p.start_time").fetchall()
        finally:
            db.close()
            copy.unlink(missing_ok=True)
        days = {}
        for title, page, start, _ in rows:
            day = dt.datetime.fromtimestamp(start).date().isoformat()
            seen = days.setdefault((day, title), set())
            seen.add(page)
        for (day, title), pages in days.items():
            self.ledger.put("pages_read", day=day, book=title, pages=len(pages), last_page=max(pages), source="KOReader")
            self.house.jobs.did("Learning", f"Read {len(pages)} pages of {title}", "logged", f"read {day} {title}", dt.date.fromisoformat(day))
        return len(days)

    # ---- the phone's landing spot
    def from_phone(self):
        """What the phone has sent that isn't in the inbox yet: [(path, its mark)]."""
        base, out = self.life.feeds / "phone", []
        for path in sorted(p for p in base.rglob("*") if p.is_file()):
            rel = path.relative_to(base)
            if path.suffix.lower() in (".vcf", ".ics", ".gpx", ".kml", ".kmz", ".tcx") or any(p.startswith((".", "~")) for p in rel.parts) or path.suffix.lower() in (".tmp", ".part"):
                continue
            st = path.stat()
            mark = f"{rel.as_posix()}|{st.st_size}|{int(st.st_mtime)}"
            if not self.ledger.value("SELECT count(*) FROM seen WHERE source='phone' AND item=?", mark):
                out.append((path, mark))
        return out

    def phone_to_inbox(self):
        """Copies whatever is new to the inbox. What's in the landing spot is left alone, so nothing gets deleted on the phone."""
        n = 0
        for path, mark in self.from_phone():
            to = self.life.inbox / "from the phone" / safe_name(path.stem, 100)
            to.parent.mkdir(parents=True, exist_ok=True)
            to = to.with_name(to.name + path.suffix)
            k = 2
            while to.exists():
                to = to.with_name(f"{safe_name(path.stem, 100)} ({k}){path.suffix}")
                k += 1
            shutil.copy2(path, to)
            self.ledger.put("seen", source="phone", item=mark, day=self.life.today().isoformat())
            n += 1
        return n

    # ---- what the outside helper found
    def nearby(self):
        """Read the helper's one folder. Past events drop off."""
        base, now = self.life.root.parent / "outside" / "found", self.life.now().isoformat()
        for path in sorted(base.glob("*.json")) if base.exists() else []:
            try:
                got = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            source, fetched = str(got.get("source", path.stem))[:80], str(got.get("fetched", now))[:19]
            if self.ledger.value("SELECT max(fetched) FROM nearby WHERE source=?", source) == fetched:
                continue
            self.ledger.run("DELETE FROM nearby WHERE source=?", source)
            for i in (got.get("items") or [])[:800]:
                self.ledger.run("INSERT OR IGNORE INTO nearby(source, title, body, link, starts, fetched) VALUES(?,?,?,?,?,?)", source, str(i.get("title", ""))[:200], str(i.get("body", ""))[:1500], str(i.get("link", ""))[:500], str(i.get("starts", ""))[:16], fetched)
        self.ledger.run("DELETE FROM nearby WHERE starts<>'' AND substr(starts,1,10)<?", self.life.today().isoformat())

    # ---------------------------------------------------------------- one line, typed
    def log_line(self, text, day=None):
        """'bench 185x5', 'read 12 Dune', 'run 3 24:31', 'protein 40', 'credit 742'. Returns what was logged, or None."""
        from .mirror import read_value
        text, day = re.sub(r"\s+", " ", text).strip(), (day or self.life.today()).isoformat()
        if m := re.fullmatch(r"([A-Za-z][A-Za-z \-]*?) (\d+(?:\.\d+)?) ?(?:lb|lbs)? ?[x×*] ?(\d+)", text):
            name = self.lift(day, m[1], m[2], m[3])
            return f"{name}, {float(m[2]):g} × {m[3]}."
        if m := re.fullmatch(r"read (\d+)(?: pages?)?(?: of)?(?: (.+))?", text, re.I):
            book = m[2] or self.ledger.value("SELECT book FROM pages_read ORDER BY day DESC LIMIT 1") or "a book"
            last = self.ledger.value("SELECT max(last_page) FROM pages_read WHERE lower(book)=lower(?)", book) or 0
            have = self.ledger.value("SELECT pages FROM pages_read WHERE day=? AND book=? AND source='typed in'", day, book) or 0
            self.ledger.put("pages_read", day=day, book=book, pages=have + int(m[1]), last_page=last + int(m[1]), source="typed in")
            self.house.jobs.did("Learning", f"Read {book}", "logged", f"read {day} {book}", dt.date.fromisoformat(day))
            return f"{m[1]} pages of {book}."
        if m := re.fullmatch(r"(?:ran|run) (\d+(?:\.\d+)?)(?: ?mi(?:les?)?)?(?: (?:in )?(\d+(?::\d+){1,2}))?", text, re.I):
            miles, secs = float(m[1]), read_value(m[2], "time") if m[2] else None
            self.log_run(day, miles, secs, secs if secs and abs(miles - 3) < 0.06 else None, f"typed {day} {miles:g} {m[2] or ''}".strip())
            return f"{miles:g} miles{' in ' + m[2] if m[2] else ''}."
        if m := re.fullmatch(r"protein (\d+(?:\.\d+)?) ?g?", text, re.I):
            self.ledger.insert("food", day=day, what="", protein=float(m[1]), calories=None, source="typed in")
            total = self.ledger.value("SELECT sum(protein) FROM food WHERE day=?", day)
            return f"{float(m[1]):g} g of protein. {total:g} g today."
        if m := re.fullmatch(r"(.+?):? (\$?-?[\d,]+(?:\.\d+)?|\d+(?::\d\d){1,2})", text):
            want = m[1].lower()
            hits = [s for s in self.ledger.all("SELECT name, unit FROM stats WHERE place<100") if want == s["name"].lower() or s["name"].lower().startswith(want) or want in s["name"].lower().split()]
            if len(hits) == 1:
                v = read_value(m[2], hits[0]["unit"])
                if v is not None:
                    self.house.mirror.write(hits[0]["name"], v, day)
                    return f"{hits[0]['name']}, {self.house.mirror.say(hits[0]['name'], v)}."
        return None
