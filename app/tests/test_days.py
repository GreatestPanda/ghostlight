"""The daily mix, the lamp, the mirror, feeds, the mentor, people, the shelf, the watchdog and backups."""
import datetime as dt
import json
import os
import subprocess
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

from test_records import Case

from ghostlight import feeds as feeds_part
from ghostlight import shelf
from ghostlight.house import House
from ghostlight.scheduler import Scheduler

HERE = Path(__file__).resolve().parent


class Days(Case):
    ai = False

    def setUp(self):
        super().setUp()
        self.now = dt.datetime(2026, 12, 7, 8, 0)                     # a Monday
        self.ledger.set_meta("lit since", self.now.isoformat())
        self.jobs = self.house.jobs

    def day(self, n=0):
        return self.now.date() + dt.timedelta(days=n)

    def next(self, days=1, hour=8):
        self.now = dt.datetime.combine(self.now.date() + dt.timedelta(days=days), dt.time(hour))

    # ---- the mix
    def fill(self):
        for part, text, minutes, every in (("Home", "Wipe down the stove", 10, 7), ("Paperwork", "Sort the mail", 10, 7), ("Health", "Stretch", 10, 2), ("People", "Call Ruth", 15, 0), ("Money", "Check the card", 15, 30), ("Learning", "Read ten pages", 15, 1), ("Work", "Build the bench", 90, 0), ("Home", "Paint the fence", 120, 0)):
            self.jobs.add(part, text, minutes, every)

    def test_the_longest_wait_goes_first(self):
        self.fill()
        self.jobs.did("Home", "x", day=self.day(-1))
        for p in ("Paperwork", "Health", "Money", "Learning", "Work"):
            self.jobs.did(p, "x", day=self.day(-2))
        self.jobs.did("People", "x", day=self.day(-6))
        mix = {m["slot"]: m for m in self.jobs.mix()}
        self.assertEqual(mix["frog"]["what"], "Build the bench")
        self.assertEqual(mix["small 1"]["what"], "Call Ruth")
        self.assertEqual(len({m["part"] for m in mix.values()}), 3)
        self.assertEqual([m["what"] for m in self.jobs.mix()], [m["what"] for m in mix.values()])       # asking twice changes nothing

    def test_seven_days_of_one_small_job_reaches_every_part(self):
        self.fill()
        self.jobs.add("Work", "Answer one message", 5, 1)
        seen = set()
        for _ in range(7):
            m = next(x for x in self.jobs.mix() if x["slot"] == "small 1")
            self.jobs.tick(self.day().isoformat(), "small 1", "done")
            seen.add(m["part"])
            self.next()
        self.assertEqual(seen, set(self.jobs.parts()))

    def test_something_quick_with_a_date_comes_second(self):
        self.fill()
        self.jobs.add_due(self.day(5).isoformat(), "Pay the water bill", 64.18, "Money", 5)
        two = next(m for m in self.jobs.mix() if m["slot"] == "small 2")
        self.assertEqual((two["what"], two["why"]), ("Pay the water bill", "Due December 12"))
        self.jobs.tick(self.day().isoformat(), "small 2", "done")
        self.assertEqual(self.ledger.value("SELECT state FROM due"), "done")

    def test_repeating_jobs_count_from_the_last_time(self):
        self.jobs.add("Home", "Wipe down the stove", 10, 7)
        key = self.jobs.all()[0]["key"]
        self.next(3)
        self.jobs.finish(key)
        self.next(6)
        self.assertIsNone(self.jobs.next_small("Home", self.day()))
        self.next(1)
        self.assertEqual(self.jobs.next_small("Home", self.day())["text"], "Wipe down the stove")

    def test_a_low_day_gets_one_small_job_and_no_frog(self):
        self.fill()
        self.assertEqual(len(self.jobs.mix()), 3)
        self.jobs.low_day(self.day())
        self.assertEqual([m["slot"] for m in self.jobs.mix()], ["small 1"])

    def test_a_missed_day_leaves_nothing_behind(self):
        self.fill()
        self.jobs.mix()
        self.next(4)
        self.assertEqual(len(self.jobs.mix()), 3)

    def test_three_skips_come_up_in_the_review(self):
        self.jobs.add("People", "Call Ruth", 15)
        for _ in range(3):
            self.jobs.mix()
            self.jobs.tick(self.day().isoformat(), "small 1", "not today")
            self.next()
        self.assertEqual(self.jobs.often_skipped()[0]["text"], "Call Ruth")

    def test_a_box_ticked_in_the_note_counts(self):
        self.jobs.add("Home", "Clear one shelf", 15)
        note = self.root / "cabinet/notes/jobs/Jobs.md"
        note.write_text(note.read_text(encoding="utf-8").replace("- [ ] Clear", "- [x] Clear") + "\nA line typed by hand.\n", encoding="utf-8")
        self.jobs.take_in()
        self.assertEqual(self.ledger.value("SELECT what FROM done"), "Clear one shelf")
        self.assertIn("A line typed by hand.", note.read_text(encoding="utf-8"))

    def test_the_frog_picked_the_night_before(self):
        self.fill()
        self.jobs.pick_frog(self.day(1), "Write the letter", "Paperwork", 40)
        self.next()
        self.assertEqual(self.jobs.mix()[0]["what"], "Write the letter")

    # ---- the lamp, uptime, mad money
    def test_uptime_stops_only_while_something_is_late(self):
        light = self.house.light
        self.now = dt.datetime(2026, 12, 1, 0, 0)
        self.ledger.set_meta("lit since", self.now.isoformat())
        self.assertEqual(light.uptime(), 100.0)
        due = self.jobs.add_due("2026-12-05", "Library books")
        self.now = dt.datetime(2026, 12, 5, 23, 0)
        light.watch_the_clock()
        self.assertEqual(light.uptime(), 100.0)                       # doing it on the day costs nothing
        self.now = dt.datetime(2026, 12, 6, 12, 0)
        light.watch_the_clock()
        self.now = dt.datetime(2026, 12, 7, 0, 0)
        self.jobs.pay_due(due)
        light.watch_the_clock()
        self.now = dt.datetime(2026, 12, 11, 0, 0)
        light.watch_the_clock()
        self.assertEqual(light.uptime(), 90.0)                        # one dark day out of ten

    def test_mad_money(self):
        self.fill()
        light = self.house.light
        self.assertEqual(light.set_month(120), "now")
        self.assertEqual(light.a_day(), 4.0)
        for slot in ("frog", "small 1", "small 2"):
            self.jobs.mix()
            self.jobs.tick(self.day().isoformat(), slot, "done")
        self.next()
        light.close_days()
        self.assertEqual(light.purse()["left"], 4.0)
        self.jobs.mix()
        self.jobs.tick(self.day().isoformat(), "small 1", "done")
        self.jobs.tick(self.day().isoformat(), "small 2", "done")
        self.next()
        light.close_days()
        self.assertEqual(light.purse()["left"], 6.0)                  # one thing missed: half
        self.jobs.low_day(self.day())
        self.jobs.mix()
        self.jobs.tick(self.day().isoformat(), "small 1", "done")
        self.next()
        light.close_days()
        self.assertEqual(light.purse()["left"], 10.0)                 # a low day pays in full after its one job
        self.assertEqual(light.set_month(500), "at the review")       # raises wait, and ten dollars a day is the most
        self.assertEqual(self.ledger.meta("mad money later"), 300.0)
        self.assertFalse(light.take(11))
        self.assertTrue(light.take(10))

    def test_where_the_lamp_is(self):
        self.assertEqual(self.house.light.now()["room"], "stage")
        self.fill()
        self.assertEqual(self.house.light.now()["room"], "office")
        self.ledger.insert("held", found="x", name="a", path="b", why="c")
        self.assertEqual(self.house.light.now()["room"], "door")

    # ---- the mirror
    def test_the_mirror(self):
        m = self.house.mirror
        m.account("Checking", 1000, "2026-11-01")
        m.account("Savings", 500.5, "2026-11-01")
        m.account("Checking", 1200, "2026-12-01")
        total = next(s for s in m.stats() if s["name"] == "Account balances")
        self.assertEqual((total["now"], total["said"], total["before"], total["better_now"]), (1700.5, "$1,700", 1500.5, True) if total["said"] == "$1,700" else (1700.5, "$1,701", 1500.5, True))
        m.write("3-mile time", 1471)
        run = next(s for s in m.stats() if s["name"] == "3-mile time")
        self.assertEqual(run["said"], "24:31")
        self.assertTrue(m.snapshot())
        self.assertFalse(m.snapshot())
        m.write("3-mile time", 1400, "2026-12-20")
        self.assertIn({"name": "3-mile time", "said": "24:31"}, m.snapshots()[0]["numbers"])               # a snapshot never changes

    # ---- feeds
    def test_a_calendar_with_repeats(self):
        text = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:one
SUMMARY:Coffee with Sam
DTSTART:20261207T100000
DTEND:20261207T110000
ATTENDEE;CN=Sam Okafor:mailto:sam@okafor.example
END:VEVENT
BEGIN:VEVENT
UID:two
SUMMARY:Late shift
DTSTART;TZID=America/Los_Angeles:20261201T170000
RRULE:FREQ=WEEKLY;BYDAY=TU,TH;COUNT=6
EXDATE;TZID=America/Los_Angeles:20261210T170000
END:VEVENT
BEGIN:VEVENT
UID:three
SUMMARY:Rent
DTSTART;VALUE=DATE:20260101
RRULE:FREQ=MONTHLY;BYMONTHDAY=-1
END:VEVENT
BEGIN:VEVENT
UID:four
SUMMARY:Club night, first
  Friday
DTSTART:20260102T190000
RRULE:FREQ=MONTHLY;BYDAY=1FR
END:VEVENT
END:VCALENDAR
"""
        rows = feeds_part.read_calendar(text, dt.date(2026, 12, 1), dt.date(2027, 1, 31))
        by = {}
        for r in rows:
            by.setdefault(r["title"], []).append(r["starts"][:10])
        west = lambda d: dt.datetime(2026, 12, d, 17, tzinfo=ZoneInfo("America/Los_Angeles")).astimezone().date().isoformat()
        self.assertEqual(by["Late shift"], [west(d) for d in (1, 3, 8, 15, 17)])                     # right wherever this computer is
        self.assertEqual(by["Rent"], ["2026-12-31", "2027-01-31"])
        self.assertEqual(by["Club night, first Friday"], ["2026-12-04", "2027-01-01"])
        (self.root / "feeds/calendar/mine.ics").write_text(text)
        self.house.people.add_person("Sam Okafor")
        self.house.feeds.look()
        self.assertEqual(self.house.people.coming_up()[0]["name"], "Sam Okafor")
        got, trouble = self.house.feeds.look()
        self.assertEqual((got, trouble), ({}, []))                    # nothing new, so nothing is read again

    def test_a_run(self):
        start, lat = dt.datetime(2026, 12, 6, 15, 0, tzinfo=dt.timezone.utc), 44.9
        points, far = [], 0.0
        for i in range(0, 2401, 10):                                  # four miles: an easy first mile, then faster
            far = i * 2.4 if i < 700 else 700 * 2.4 + (i - 700) * 3.2
            points.append(f'<trkpt lat="{lat + far / 111194.93:.7f}" lon="-123.0"><time>{(start + dt.timedelta(seconds=i)).isoformat().replace("+00:00", "Z")}</time></trkpt>')
        (self.root / "feeds/runs/run.gpx").write_text(f'<gpx xmlns="http://www.topografix.com/GPX/1/1"><trk><trkseg>{"".join(points)}</trkseg></trk></gpx>')
        self.house.feeds.look()
        r = self.ledger.one("SELECT * FROM runs_logged")
        self.assertAlmostEqual(r["miles"], (700 * 2.4 + 1700 * 3.2) / 1609.344, delta=0.02)
        self.assertAlmostEqual(r["best_three"], 4828.032 / 3.2, delta=3)
        self.assertEqual(self.house.mirror._at("3-mile time", "2026-12-07")["value"], r["best_three"])

    def test_tables_from_other_programs(self):
        n = self.root / "feeds/numbers"
        (n / "strong.csv").write_text('Date,Workout Name,Exercise Name,Set Order,Weight,Reps\n"2026-12-01 18:00:00",A,"Bench Press (Barbell)",1,185,5\n"2026-12-03 18:00:00",A,"Bench Press (Barbell)",1,195,2\n')
        (n / "bank.csv").write_text("date,account,balance\n12/05/2026,Checking,\"1,820.55\"\n")
        (n / "score.csv").write_text("day,stat,value\n2026-12-01,credit score,742\n")
        (n / "odd.csv").write_text("apples,pears\n1,2\n")
        got, trouble = self.house.feeds.look()
        self.assertEqual([t[0] for t in trouble], ["odd.csv"])
        at = lambda s: self.house.mirror._at(s, "2026-12-07")["value"]
        self.assertEqual((at("Bench max"), at("Account balances"), at("Credit score")), (195, 1820.55, 742))

    def test_one_typed_line(self):
        say = self.house.feeds.log_line
        self.assertEqual(say("bench 185x5"), "Bench press, 185 × 5.")
        self.assertEqual(say("read 12 Dune"), "12 pages of Dune.")
        self.assertEqual(say("run 3 24:31"), "3 miles in 24:31.")
        self.assertEqual(say("credit 742"), "Credit score, 742.")
        self.assertEqual(say("protein 40"), "40 g of protein. 40 g today.")
        self.assertIsNone(say("hello there"))
        self.assertEqual(self.house.mirror._at("3-mile time", "2026-12-07")["value"], 1471)

    def test_koreader(self):
        import sqlite3
        db = sqlite3.connect(self.root / "feeds/reading/statistics.sqlite3")
        db.execute("CREATE TABLE book(id INTEGER PRIMARY KEY, title TEXT)")
        db.execute("CREATE TABLE page_stat_data(id_book INTEGER, page INTEGER, start_time INTEGER, duration INTEGER, total_pages INTEGER)")
        db.execute("INSERT INTO book VALUES(1,'Dune')")
        t = int(dt.datetime(2026, 12, 7, 7, 0).timestamp())
        db.executemany("INSERT INTO page_stat_data VALUES(1,?,?,30,500)", [(p, t + p) for p in (40, 41, 42, 42)])
        db.commit()
        db.close()
        self.house.feeds.look()
        self.assertEqual(self.ledger.one("SELECT book, pages, last_page FROM pages_read"), {"book": "Dune", "pages": 3, "last_page": 42})
        self.assertEqual(self.house.librarian.reading_question(), "You read 3 pages of Dune today. What stayed with you?")

    def test_the_phone_lands_and_nothing_is_deleted(self):
        f = self.root / "feeds/phone/Camera/IMG_1.txt"
        f.parent.mkdir(parents=True)
        f.write_text("A sign that says No Parking.")
        self.assertEqual((self.house.feeds.phone_to_inbox(), self.house.feeds.phone_to_inbox()), (1, 0))
        self.assertTrue(f.exists())
        self.file()
        self.assertEqual(self.house.feeds.phone_to_inbox(), 0)

    # ---- people
    def test_ties_age_and_keep_their_past(self):
        p = self.house.people
        p.add_tie("Sam Okafor", "a boat", "would share it in person", "offered", "2025-06-01")
        self.assertEqual(p.ties()[0]["sure_now"], "a guess")
        p.add_tie("Sam Okafor", "a boat", "would hand it over", "has happened")
        self.assertEqual(len(p.ties()), 1)
        self.assertEqual(self.ledger.value("SELECT count(*) FROM ties"), 2)
        self.assertEqual(p.who_has(["Could I borrow a boat?"])[0]["person"], "Sam Okafor")
        p.suggest_from("Sam offered his trailer. Nobody offered to help.", "from the private room")
        self.assertEqual([(t["person"], t["thing"]) for t in p.ties(state="suggested")], [("Sam Okafor", "trailer")])
        self.assertEqual(p.who_has(["trailer"]), [])                  # a suggestion isn't used until it's confirmed
        p.settle(p.ties(state="suggested")[0]["id"], True)
        self.assertEqual(p.who_has(["trailer"])[0]["thing"], "trailer")

    def test_contacts(self):
        f = self.root / "feeds/phone/c.vcf"
        f.write_bytes(b"BEGIN:VCARD\r\nVERSION:3.0\r\nN:Brandt;Lee;;;\r\nFN:Lee Brandt\r\nTEL;TYPE=CELL:555-0142\r\nEMAIL:lee@brandt.exa\r\n mple\r\nBDAY:1990-04-05\r\nEND:VCARD\r\n")
        self.house.feeds.look()
        self.assertEqual(self.ledger.one("SELECT name, phone, email, birthday FROM contacts"), {"name": "Lee Brandt", "phone": "555-0142", "email": "lee@brandt.example", "birthday": "1990-04-05"})

    # ---- the shelf
    def test_the_shelf_opens_only_what_is_listed(self):
        s, other = self.house.shelf, Path(self.tmp.name) / "projects"
        (other / "mount").mkdir(parents=True)
        (other / "mount" / "notes.txt").write_text("The drone mount needs a thicker base.")
        (other / "mount" / "id_rsa").write_text("-----BEGIN OPENSSH PRIVATE KEY-----")
        (other / "mount" / "conf.py").write_text("api_key = 'abcdefghijklmnop1234567890'")
        self.assertTrue(s.allow("/", "project"))
        self.assertTrue(s.allow(str(self.root), "project"))
        self.assertEqual(self.house.librarian.search("thicker base"), [])
        with mock.patch.object(shelf, "CLOSED", tuple(c for c in shelf.CLOSED if c != "appdata")):       # where Windows keeps its temporary folders
            self.assertEqual(s.allow(str(other), "project"), "")
        s.look_over()
        self.assertEqual(self.house.librarian.search("thicker base")[0]["from"], "project")
        self.assertEqual(sorted(r["name"] for r in self.ledger.all("SELECT name FROM shelf_files WHERE state='left out'")), ["conf.py", "id_rsa"])
        self.assertEqual(self.ledger.value("SELECT count(*) FROM questions WHERE kind='shelf'"), 2)
        self.assertIsNone(s.file(self.ledger.value("SELECT id FROM shelf_files WHERE name='id_rsa'")))
        s.take_off(str(other.resolve()))
        self.assertEqual(self.house.librarian.search("thicker base"), [])
        self.assertTrue((other / "mount" / "notes.txt").exists())

    # ---- the mentor
    def test_a_goal_and_its_course(self):
        m = self.house.mentor
        m.add_goal("Run 100 miles", "I ran 100 miles", by=self.day(100).isoformat(), measure="miles run", target=100, unit="miles", part="Health")
        self.house.feeds.log_run(self.day().isoformat(), 10, 5000, None, "a")
        self.next(50)
        g = m.goals()[0]
        self.assertEqual((g["now"], g["should"], g["behind"], g["main"]), (10, 50, 40, True))
        self.assertEqual(g["course"], "40 miles behind the date. 12.6 miles a week gets there.")

    def test_a_contract(self):
        m = self.house.mentor
        m.draft("Phone", goal="Sleep", why="It costs the next day", rule="If 10:30, then the charger")
        self.assertEqual(m.submit("Phone", "Me"), "Some lines are still empty.")
        m.draft("Phone", system_may="Ask", after_three_misses="Look again", pause_if="Ill", ends=self.day(60).isoformat())
        self.jobs.low_day(self.day())
        self.assertIn("low day", m.submit("Phone", "Me"))
        self.jobs.low_day(self.day(), False)
        self.assertEqual(m.submit("Phone", "Me"), "")
        self.assertEqual(m.in_force()["name"], "Phone")
        m.draft("Other", goal="a", why="b", rule="c", system_may="d", after_three_misses="e", pause_if="f", ends=self.day(60).isoformat())
        self.assertIn("One at a time", m.submit("Other", "Me"))
        m.pause("Phone", "a cold")
        self.assertEqual(m.in_force()["state"], "paused")
        self.assertIn("waits for the weekly review", m.drop_contract("Phone"))
        self.next(61)
        self.assertIsNone(m.in_force())

    def test_the_review_comes_without_an_ai(self):
        self.fill()
        for n in range(9):
            self.jobs.add("Work", f"Bench, part {n}", 60)
            self.jobs.mix()
            if self.now.weekday() != 3:
                self.jobs.tick(self.day().isoformat(), "frog", "done")
            self.jobs.tick(self.day().isoformat(), "small 1", "done")
            self.jobs.tick(self.day().isoformat(), "small 2", "done")
            self.next()
        self.assertTrue(self.house.mentor.is_due())
        r = self.house.mentor.review()
        self.assertTrue(any(l.startswith("Frogs done:") for l in r["lines"]))
        self.house.mentor.close_review({"Home": "in tune"})
        self.assertFalse(self.house.mentor.is_due())
        self.assertEqual(self.ledger.value("SELECT state FROM parts WHERE name='Home'"), "in tune")

    def test_what_the_misses_had_in_common(self):
        missed = [{"day": "2026-12-08"}, {"day": "2026-12-15"}]
        mix = [{"day": f"2026-12-{d:02d}"} for d in range(7, 17)]
        for d in ("2026-12-08", "2026-12-15"):
            self.ledger.put("events", uid=d, starts=d + "T17:00", ends="", all_day=0, title="Late shift", place="", people="", source="t")
        self.assertEqual(self.house.mentor.common(missed, mix, None, None), "Both days with a miss had “Late shift” on the calendar.")

    # ---- the watchdog
    def test_the_dog_stays_asleep_until_it_matters(self):
        w = self.house.watchdog
        w.rounds()
        self.assertEqual(w.open(), [])
        self.assertTrue(w.failed("filing", "disk"))
        w.rounds()
        self.assertEqual(w.open(), [])                                # the first failure is tried again, quietly
        self.assertFalse(w.failed("filing", "disk"))
        w.rounds()
        w.rounds()
        self.assertEqual(len(w.open()), 1)
        w.ok("filing")
        self.assertEqual(w.open(), [])

    def test_a_power_cut_goes_in_the_log(self):
        w = self.house.watchdog
        w.heartbeat()
        w.back_again()
        w.heartbeat()
        self.now += dt.timedelta(hours=3)
        w.back_again()
        self.assertEqual(w.open(), [])
        self.assertIn("stopped without warning", next((self.root / "logs").glob("*.log")).read_text())
        w.heartbeat()
        self.now += dt.timedelta(hours=30)
        w.back_again()
        self.assertIn("Ghostlight was off from December", w.open()[0]["text"])


class BackingUp(Case):
    ai = False

    def stand_in(self):
        """Kopia's stand-in. Windows can't start a Python file by itself, so there it gets a small batch file."""
        if os.name != "nt":
            return str(HERE / "fake_kopia.py")
        bat = Path(self.tmp.name) / "fake_kopia.bat"
        bat.write_text(f'@"{sys.executable}" "{HERE / "fake_kopia.py"}" %*\n')
        return str(bat)

    def setUp(self):
        super().setUp()
        self.drive = Path(self.tmp.name) / "drive"
        self.drive.mkdir()
        os.environ["GHOSTLIGHT_DRIVES"] = str(self.drive)
        self.house.life.settings["backups"]["kopia"] = self.stand_in()
        self.drop("water bill.pdf", "van notes.txt", "phone bill.txt")
        (self.root / "music" / "song.txt").write_text("la")
        self.file()
        self.said = []

    def tearDown(self):
        for k in ("GHOSTLIGHT_DRIVES", "WRONG_PASSWORD", "BAD_DRIVE", "BAD_RESTORE"):
            os.environ.pop(k, None)
        super().tearDown()

    def run_it(self):
        return self.house.backups.run("home", self.said.append)

    def calls(self):
        return (self.root.parent / "runtime/kopia/calls.txt").read_text()

    def test_a_good_one(self):
        b = self.house.backups
        self.assertFalse(self.run_it())
        self.assertIn("isn’t plugged in", self.said[-1])
        self.assertTrue(b.claim(self.drive, "home"))
        self.assertTrue(self.run_it(), self.said)
        got = self.drive / "Ghostlight backup" / "kroot"
        self.assertTrue((got / "ledger/tables/documents.csv").exists())
        self.assertTrue(list((got / "ledger/copies").glob("*.sqlite")))
        self.assertFalse((got / "ledger/ledger.sqlite").exists())
        self.assertFalse((got / "music").exists())
        self.assertEqual(b.last("home")["tried_back"], 3)
        self.assertTrue(self.calls().strip().endswith("repository disconnect"))                   # Kopia forgets the password
        self.assertEqual(b.overdue(), [])
        self.now += dt.timedelta(days=95)
        self.assertEqual(b.overdue()[0]["place"], "home")
        self.assertTrue(self.run_it())
        self.assertIn("repository connect", self.calls())

    def test_damage_stops_it_before_anything_is_copied(self):
        self.house.backups.claim(self.drive, "home")
        path = self.root / self.doc("van notes.txt")["path"]
        os.chmod(path, 0o644)
        path.write_text("rot")
        self.assertFalse(self.run_it())
        self.assertFalse((self.root.parent / "runtime/kopia/calls.txt").exists())
        self.assertIn("changed since it was filed", self.house.watchdog.open()[0]["text"])

    def test_a_good_copy_comes_back_from_an_older_backup(self):
        self.house.backups.claim(self.drive, "home")
        self.assertTrue(self.run_it(), self.said)
        rows = [self.doc("van notes.txt"), self.doc("phone bill.txt")]
        bad, gone = (self.root / r["path"] for r in rows)
        for n in (1, 2):                                                         # the newest backup already holds the damage
            old = self.drive / "Ghostlight backup" / "old"
            if n == 2:
                self.assertTrue(self.run_it(), self.said)
                os.chmod(old / "k2" / rows[0]["path"], 0o644)
                (old / "k2" / rows[0]["path"]).write_text("rot")
        for p in (bad, gone):
            os.chmod(p, 0o644)
        bad.write_text("rot")
        gone.unlink()
        self.house.filing.check_originals()
        self.house.watchdog.originals()
        self.assertIn("A backup has the good copy", self.house.watchdog.open()[0]["text"])
        self.assertTrue(self.house.backups.bring_back("home", self.said.append), self.said)
        self.assertEqual(self.house.filing.check_originals()["changed"] + self.house.filing.check_originals()["gone"], [])
        self.assertEqual(self.house.watchdog.open(), [])
        self.assertTrue(self.calls().strip().endswith("repository disconnect"))
        self.assertTrue(self.house.backups.bring_back("home", self.said.append))
        self.assertIn("nothing to bring back", self.said[-1])

    def test_the_drive_holds_all_it_takes(self):
        """The program and the model go beside the locked store, and a computer with nothing gets everything back."""
        models = Path(self.tmp.name) / "models"
        rel = "manifests-v2/ollama.com/library/gemma4/26b"
        (models / rel).parent.mkdir(parents=True)
        (models / "blobs").mkdir()
        (models / "blobs/sha256-aa").write_text("weights")
        (models / "blobs/sha256-bb").write_text("settings")
        (models / "blobs/sha256-cc").write_text("another model, not in use")
        (models / rel).write_text('{"config": {"digest": "sha256:bb"}, "layers": [{"digest": "sha256:aa"}]}')
        os.environ["OLLAMA_MODELS"] = str(models)
        self.addCleanup(os.environ.pop, "OLLAMA_MODELS", None)
        self.house.ai.pick = lambda role: "gemma4:26b"
        self.house.backups.claim(self.drive, "home")
        self.assertTrue(self.run_it(), self.said)
        beside = self.drive / "Ghostlight program"
        self.assertEqual((beside / "app/ghostlight/backups.py").read_bytes(), (HERE.parent / "ghostlight/backups.py").read_bytes())
        self.assertEqual(sorted(p.name for p in (beside / "home AI/models/blobs").iterdir()), ["sha256-aa", "sha256-bb"])
        self.assertTrue(list((beside / "tools").glob("fake_kopia.*")))
        self.assertFalse([p for p in beside.rglob("*") if p.is_file() and p.read_bytes().count(b"Port Alder Water") and "ghostlight" not in p.parts and "tests" not in p.parts])
        from ghostlight.backups import everything_back
        from ghostlight.life import Life
        new = Life(Path(self.tmp.name) / "new computer" / "life", clock=lambda: self.now).make_folders()
        new.settings["backups"]["kopia"] = self.stand_in()
        House(new).close()                                                       # someone started it there first
        said = []
        self.assertTrue(everything_back(new, said.append, lambda _: ""), said)
        self.assertIn("3 originals, all as they were filed", said[-1])
        house = House(Life(new.root, clock=lambda: self.now))
        self.assertEqual(house.ledger.value("SELECT count(*) FROM documents"), 3)
        self.assertTrue(house.librarian.search("water bill"))
        self.assertEqual(house.watchdog.open(), [])
        house.close()
        self.assertFalse(everything_back(new, said.append, lambda _: ""))
        self.assertIn("already a life here, with 3 papers", said[-1])

    def test_a_drive_that_reads_back_wrong(self):
        self.house.backups.claim(self.drive, "home")
        os.environ["BAD_RESTORE"] = "1"
        self.assertFalse(self.run_it())
        self.assertIsNone(self.house.backups.last("home"))
        self.assertTrue(self.calls().strip().endswith("repository disconnect"))


class ByItself(Case):
    def test_an_evening(self):
        s = Scheduler(self.house, outside=False)
        self.now = dt.datetime.combine(dt.date.today(), dt.time(12))
        self.ledger.set_meta("lit since", self.now.isoformat())
        s.tick()
        self.drop("water bill.pdf", "phone bill.txt")
        s.tick()
        self.assertEqual(self.ledger.value("SELECT count(*) FROM documents"), 0)        # papers wait for the evening
        self.now = self.now.replace(hour=20, minute=31)
        s.tick()
        self.assertEqual(self.ledger.value("SELECT count(*) FROM documents"), 2)
        while s.work_once():
            pass
        self.assertEqual(self.ledger.value("SELECT count(*) FROM documents WHERE state='carded'"), 2)
        self.drop("van notes.txt")
        self.now += dt.timedelta(minutes=30)
        s.tick()
        self.assertEqual(len(self.house.filing.waiting()), 1)                           # once an evening, not again
        self.now += dt.timedelta(days=2)
        s.tick()
        self.assertEqual(len(self.house.filing.waiting()), 0)                           # and it catches up after being off

    def test_the_handoff_slot(self):
        s = Scheduler(self.house, outside=False)
        self.house.jobs.add("Work", "Cut the mortises", 120)
        self.house.people.add_person("Lee Brandt")
        base = self.root / "inbox/from the private room"
        base.mkdir()
        (base / "Handoff.txt").write_text("Tomorrow’s frog: Cut the mortises\nFirst step: Sharpen the chisel\nIn progress: Marking the second pair of legs\n- Loves old sea stories\n- Lee offered his ladder\n", encoding="utf-8")
        self.now = dt.datetime.combine(dt.date.today(), dt.time(21, 40))
        s.tick()
        frog = self.ledger.one("SELECT * FROM mix WHERE slot='frog'")
        self.assertEqual((frog["day"], frog["part"], frog["note"], frog["minutes"]), ((dt.date.today() + dt.timedelta(days=1)).isoformat(), "Work", "Sharpen the chisel", 120))
        self.assertIn("second pair", self.house.mentor.low_card()["thread"])
        self.assertEqual(self.house.people.ties(state="suggested")[0]["person"], "Lee Brandt")
        self.assertEqual(self.house.librarian.search("sea stories")[0]["doc"], self.doc("Handoff.txt")["id"])


class Guarding(unittest.TestCase):
    def run_py(self, code):
        return subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(HERE.parent)}, cwd=HERE.parent)

    def test_nothing_leaves(self):
        r = self.run_py("""
from ghostlight import guard
import socket, urllib.request
guard.shut()
for f in (lambda: socket.create_connection(('93.184.216.34', 80), 2), lambda: urllib.request.urlopen('https://example.com', timeout=2), lambda: socket.socket(socket.AF_INET, socket.SOCK_DGRAM).sendto(b'x', ('8.8.8.8', 53))):
    try:
        f(); print('LEAKED')
    except OSError as e:
        print("Blocked" if "go online" in str(e) else f"other: {e}")
s = socket.socket(); s.bind(('127.0.0.1', 0)); s.listen(); socket.create_connection(s.getsockname(), 2); print('home is fine')
""")
        self.assertEqual(r.stdout.split("\n")[:4], ["Blocked", "Blocked", "Blocked", "home is fine"], r.stderr)

    def test_the_outside_helper_stays_in_its_folder(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "life").mkdir()
            (Path(tmp) / "life" / "secret.txt").write_text("x")
            (Path(tmp) / "outside").mkdir()
            r = self.run_py(f"""
from ghostlight import guard
import os
guard.stay_in({str(Path(tmp) / 'outside')!r})
for p in ({str(Path(tmp) / 'life' / 'secret.txt')!r}, {str(Path(tmp) / 'outside' / '..' / 'life' / 'secret.txt')!r}):
    try:
        open(p); print('OPENED')
    except OSError as e:
        print(e)
try:
    os.listdir({str(Path(tmp) / 'life')!r}); print('LISTED')
except OSError as e:
    print(e)
open({str(Path(tmp) / 'outside' / 'fine.txt')!r}, 'w').write('ok'); print('own folder is fine')
""")
            self.assertEqual(r.stdout.strip().split("\n"), ["That folder isn't open to this program."] * 3 + ["own folder is fine"], r.stderr)

    def test_a_round_outside(self):
        import tempfile
        pages = {"/page": ("text/html", "<html><nav>Menu</nav><h2>Pipe clamps</h2><p>Free for a week.</p><h3><a href='/kiln'>Kiln night</a></h3><p>Bring a pot.</p></html>"),
                 "/news": ("application/xml", "<rss><channel><item><title>Repair café</title><link>https://x.example</link><description>&lt;b&gt;Bring one&lt;/b&gt; thing</description></item></channel></rss>"),
                 "/cal": ("text/calendar", f"BEGIN:VCALENDAR\nBEGIN:VEVENT\nUID:1\nSUMMARY:Open boats\nDTSTART:{(dt.date.today() + dt.timedelta(days=3)):%Y%m%d}T170000\nEND:VEVENT\nEND:VCALENDAR"),
                 "/data": ("text/html", '<script type="application/ld+json">[{"@type":"Event","name":"Barn dance","startDate":"2030-01-02T19:00","location":{"name":"The barn"}}]</script>')}

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                kind, body = pages.get(self.path, ("text/plain", ""))
                self.send_response(200 if self.path in pages else 404)
                self.send_header("Content-Type", kind + "; charset=utf-8")
                self.end_headers()
                self.wfile.write(body.encode())
        server = HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        at = f"http://127.0.0.1:{server.server_address[1]}"
        with tempfile.TemporaryDirectory() as tmp:
            place = Path(tmp) / "outside"
            place.mkdir()
            (place / "lists.toml").write_text("".join(f'[[list]]\nname = "{n}"\nkind = "{k}"\nlink = "{at}{p}"\n' for n, k, p in (("Tools", "page", "/page"), ("News", "news", "/news"), ("Boats", "calendar", "/cal"), ("Dances", "page", "/data"), ("Gone", "page", "/gone"))))
            r = subprocess.run([sys.executable, "-m", "ghostlight.outside", str(place)], capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(HERE.parent)})
            server.shutdown()
            got = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in (place / "found").glob("*.json")}
            self.assertEqual(sorted(got), ["Boats", "Dances", "News", "Tools"], r.stdout + r.stderr)
            self.assertEqual(got["Tools"]["items"][0], {"title": "Pipe clamps", "body": "Free for a week.", "link": "", "starts": ""})
            self.assertEqual(got["News"]["items"][0]["body"], "Bring one thing")
            self.assertEqual(got["Boats"]["items"][0]["title"], "Open boats")
            self.assertEqual(got["Dances"]["items"][0]["starts"], "2030-01-02T19:00")
            self.assertIn("Gone: HTTPError", r.stdout)
            from ghostlight.house import House
            h = House(Path(tmp) / "life")
            h.feeds.look()
            self.assertEqual(h.ledger.value("SELECT count(*) FROM nearby"), 5 if len(got["Tools"]["items"]) == 2 else 3 + len(got["Tools"]["items"]))
            h.close()


if __name__ == "__main__":
    unittest.main()
