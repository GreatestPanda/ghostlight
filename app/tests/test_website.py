"""The website's door, its buttons, and the private room as its own program."""
import datetime as dt
import http.client
import json
import os
import subprocess
import sys
import time
import unittest
import urllib.parse
from pathlib import Path

from test_records import Case

from ghostlight.scheduler import Scheduler
from ghostlight.web.rooms import Rooms

HERE = Path(__file__).resolve().parent


class Web(Case):
    def setUp(self):
        super().setUp()
        self.house.life.settings["website"]["port"] = 0
        self.rooms = Rooms(self.house, Scheduler(self.house, outside=False))
        self.site = self.rooms.site()
        self.port = self.site.open()

    def tearDown(self):
        self.site.close()
        super().tearDown()

    def ask(self, method, path, body=None, **headers):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        head = {"Host": f"localhost:{self.port}", **headers}
        if isinstance(body, dict):
            body, head["Content-Type"] = json.dumps(body), "application/json"
        c.request(method, path, body, head)
        r = c.getresponse()
        raw = r.read()
        c.close()
        return r.status, (json.loads(raw) if "json" in (r.getheader("Content-Type") or "") else raw), r

    def do(self, button, _ok=200, /, **data):
        code, got, _ = self.ask("POST", f"/do/{button}", data, **{"X-Ghostlight": "1"})
        self.assertEqual(code, _ok, got)
        return got

    def read(self, name):
        code, got, _ = self.ask("GET", f"/{name}")
        self.assertEqual(code, 200, got)
        return got


class Door(Web):
    def test_who_gets_in(self):
        self.assertEqual(self.ask("GET", "/now")[0], 200)
        self.assertEqual(self.ask("GET", "/now", Host="evil.example")[0], 421)                       # another site's name pointed at this computer
        self.assertEqual(self.ask("GET", "/now", Origin="https://evil.example")[0], 403)
        self.assertEqual(self.ask("GET", "/now", **{"Sec-Fetch-Site": "cross-site"})[0], 403)
        self.assertEqual(self.ask("GET", "/", **{"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate"})[0], 200)   # a plain link to the front page is fine
        self.assertEqual(self.ask("POST", "/do/low-day", {"yes": True})[0], 403)                     # a change without Ghostlight's own header
        self.assertEqual(self.ask("POST", "/do/low-day", {"yes": True}, **{"X-Ghostlight": "1", "Origin": "https://evil.example"})[0], 403)
        self.assertEqual(self.ask("POST", "/do/low-day", {"yes": True}, **{"X-Ghostlight": "1"})[0], 200)

    def test_nothing_outside_the_pages_folder(self):
        for path in ("/static/../rooms.py", "/static/%2e%2e/rooms.py", "/static/..%2f..%2fledger.py", "/../../etc/passwd", "/original/999", "/paper/999", "/do/tick"):
            self.assertIn(self.ask("GET", path)[0], (400, 404), path)

    @unittest.skipIf(sys.platform != "linux", "needs a second address on this computer")
    def test_some_rooms_never_go_down_the_tunnel(self):
        (self.root / "emergency-vault/what goes in/where the will is.txt").write_text("In the desk.")
        port = self.site.open("127.0.0.2")

        def ask(method, path):
            c = http.client.HTTPConnection("127.0.0.2", port, timeout=20)
            c.request(method, path, "{}" if method == "POST" else None, {"Host": f"127.0.0.2:{port}", "Content-Type": "application/json", "X-Ghostlight": "1"})
            r = c.getresponse()
            got = r.status, json.loads(r.read())
            c.close()
            return got

        self.assertEqual(ask("GET", "/emergency"), (200, {"away": True}))
        for button in ("vault-open", "vault-maker", "key-given"):
            self.assertEqual(ask("POST", f"/do/{button}"), (403, {"no": "That only works on the computer."}))
        self.assertEqual(ask("GET", "/now")[0], 200)
        self.assertIn("where the will is.txt", self.read("emergency")["inside"])

    def test_a_paper_that_is_a_web_page_never_runs(self):
        self.drop_text("page.html", "<script>alert(1)</script><p>Hello there, this is a saved page about boats.</p>")
        self.file()
        code, raw, r = self.ask("GET", f"/original/{self.doc('page.html')['id']}")
        self.assertEqual((code, r.getheader("Content-Type")), (200, "application/octet-stream"))
        self.assertTrue(r.getheader("Content-Disposition").startswith("attachment"))

    def test_part_of_a_file(self):
        self.drop_text("long.txt", "0123456789" * 50)
        self.file()
        code, raw, r = self.ask("GET", f"/original/{self.doc('long.txt')['id']}", Range="bytes=10-14")
        self.assertEqual((code, raw, r.getheader("Content-Range")), (206, b"01234", "bytes 10-14/500"))


class Buttons(Web):
    def test_every_room_answers(self):
        for name in ("now", "today", "lobby", "archive", "mirror", "library", "office", "workshop", "backups", "vault", "private", "emergency", "settings", "folders"):
            self.read(name)

    def test_from_a_dropped_paper_to_a_checked_card(self):
        from ghostlight import demo
        ago, kind, text = demo.papers()["water bill.pdf"]
        raw = demo._file("water bill.pdf", kind, text, demo.d(-ago))
        code, got, _ = self.ask("POST", "/do/drop?now=1", raw, **{"X-Ghostlight": "1", "X-Name": urllib.parse.quote("water bill.pdf"), "Content-Type": "application/octet-stream"})
        self.assertEqual((code, got["said"]), (200, "Filed."))
        id_ = got["docs"][0]
        self.assertTrue(self.read(f"paper/{id_}")["waiting"])
        self.lift()
        d = self.read(f"paper/{id_}")
        self.assertIn("Water bill", d["title"])
        self.assertFalse(d["checked"])
        self.assertEqual(d["due"][0]["confirmed"], 0)
        self.assertNotIn("20", d["due"][0]["what"])                                                  # the date is beside it, not in it twice
        self.do("checked", id=id_)
        d = self.read(f"paper/{id_}")
        self.assertTrue(d["checked"])
        self.assertEqual(d["due"][0]["confirmed"], 1)
        self.do("correct", id=id_, field="project", value="Van fund")
        self.assertEqual(self.read(f"paper/{id_}")["threads"]["project"][0]["name"], "Van fund")
        self.do("correct", 400, id=id_, field="path", value="x")
        self.do("undo", id=id_)
        self.assertEqual(self.read(f"paper/{id_}")["summary"], "")

    def test_a_password_dropped_in(self):
        code, got, _ = self.ask("POST", "/do/drop?now=1", b"Router\nPassword: maple-otter-41\n", **{"X-Ghostlight": "1", "X-Name": "router.txt", "Content-Type": "application/octet-stream"})
        self.assertIn("held for you", got["said"])
        held = self.read("lobby")["held"][0]
        self.do("held", id=held["id"], choice="moved")
        self.assertEqual(self.read("lobby")["held"], [])

    def test_a_damaged_original_and_a_paper_that_goes(self):
        self.drop("van notes.txt", "phone bill.txt")
        self.file()
        van, phone = self.doc("van notes.txt"), self.doc("phone bill.txt")
        path = self.root / van["path"]
        os.chmod(path, 0o644)
        path.write_text("Two new tires.")
        self.assertIn("1 changed", self.do("check-originals")["said"])
        seen = self.read("archive")
        self.assertEqual([(x["id"], x["how"]) for x in seen["damaged"]], [(van["id"], "changed")])
        self.assertEqual(seen["copies"], [])
        self.do("bring-back", 400, place="home")
        self.do("accept", id=van["id"])
        self.assertEqual((self.read("archive")["damaged"], self.read("now")["dog"]), ([], []))
        self.do("take-out", id=phone["id"])
        self.assertEqual(self.ask("GET", f"/paper/{phone['id']}")[0], 404)
        self.assertEqual(self.read("archive")["count"], 1)

    def test_what_comes_back_every_year(self):
        jobs = lambda: {j["text"]: j for j in self.house.jobs.all()}
        self.do("settings", you={"name": "Casey", "ready": True})
        self.do("settings", you={"ready": True})
        self.assertEqual(jobs()["Plug test, from the guide"]["every"], 365)
        self.assertEqual(len([t for t in jobs() if t.startswith("Plug")]), 1)
        for i, h in enumerate(self.read("emergency")["holders"]):
            self.assertNotIn("Refresh the Shamir keys", jobs())
            self.do("key-given", holder=h["holder"])
        self.assertIn("Refresh the Shamir keys", jobs())
        self.assertNotIn("Plug test, from the guide", [m["what"] for m in self.house.jobs.mix()])
        self.now += dt.timedelta(days=366)
        self.assertIn("Plug test, from the guide", [o["what"] for o in self.house.jobs.offers(self.now.date())])

    def test_the_day(self):
        self.do("job-add", part="Home", text="Clear one shelf", minutes=10)
        self.do("job-add", part="Work", text="Build the bench", minutes=90, letter="A")
        t = self.read("today")
        self.assertEqual([m["what"] for m in t["mix"]], ["Build the bench", "Clear one shelf"])
        self.do("tick", slot="frog", state="done")
        self.assertEqual(self.read("today")["wins"][0]["what"], "Build the bench")
        self.do("basics", name="Sleep", level=0)
        t = self.read("today")
        self.assertTrue(t["low"])
        self.do("basics", name="Sleep", level=2)
        self.assertFalse(self.read("today")["low"])
        self.assertEqual(self.do("log", line="bench 185x5")["said"], "Bench press, 185 × 5.")
        self.do("log", 400, line="what")
        self.do("goal-add", name="Run", goal="I ran 10 miles", target=10, unit="miles", measure="miles run", by=(self.now.date() + dt.timedelta(days=30)).isoformat())
        self.do("log", line="run 4")
        self.assertEqual(self.read("today")["goal"]["now"], 4)

    def test_people_and_the_shelf(self):
        self.do("tie-add", person="Sam Okafor", thing="A Trailer", reach="would hand it over", sure="offered")
        self.do("person-line", person="Sam Okafor", which="matters", line="His daughter’s recitals")
        p = self.read("page/who/" + urllib.parse.quote("Sam Okafor"))
        self.assertEqual((p["ties"][0]["thing"], p["matters"]), ("a trailer", ["His daughter’s recitals"]))
        self.do("shelf-allow", 400, folder="/", kind="project")
        self.do("page-add", kind="matter", name="Lease")
        self.do("matter", name="Lease", status="waiting", next="Call Joan")
        self.assertEqual(self.read("page/matter/Lease")["next"], "Call Joan")

    def test_settings_keep_their_kinds(self):
        self.do("settings", times={"evening": "19:45"}, home_ai={"check_twice": False, "address": "http://evil.example"}, nonsense={"a": 1})
        s = self.read("settings")["sections"]
        self.assertEqual((s["times"]["evening"]["value"], s["home_ai"]["check_twice"]["value"]), ("19:45", False))
        self.assertIn("127.0.0.1", s["home_ai"]["address"]["value"])


class PrivateRoom(Case):
    """The room as it really runs: its own process, told four places and nothing else."""

    def setUp(self):
        super().setUp()
        self.house.life.save_settings()
        self.place, self.inbox, self.door = self.root / "private-room" / "opened", self.root / "inbox" / "from the private room", self.root / "private-room" / "left at the door"
        for p in (self.place, self.door):
            p.mkdir(parents=True)
        import socket
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        env = {**os.environ, "PYTHONPATH": str(HERE.parent)}
        self.p = subprocess.Popen([sys.executable, "-m", "ghostlight.room", "--place", str(self.place), "--inbox", str(self.inbox), "--door", str(self.door), "--settings", str(self.house.life.settings_file), "--port", str(self.port)], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        for _ in range(100):
            try:
                if self.ask("GET", "/there")[0] == 200:
                    break
            except OSError:
                time.sleep(0.1)

    def tearDown(self):
        self.p.terminate()
        self.said = self.p.communicate(timeout=10)[0].decode()
        super().tearDown()

    def ask(self, method, path, body=None, **headers):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        head = {"Host": f"localhost:{self.port}", "X-Ghostlight": "1", **headers}
        if isinstance(body, dict):
            body, head["Content-Type"] = json.dumps(body), "application/json"
        c.request(method, path, body, head)
        r = c.getresponse()
        raw = r.read()
        c.close()
        return r.status, json.loads(raw or b"{}")

    def quiet(self):
        for _ in range(100):
            if not (self.door / "busy.txt").exists():
                return
            time.sleep(0.1)

    def test_a_night(self):
        self.assertEqual(self.ask("POST", "/do/person", {"name": "Sam", "number": ""})[0], 400)
        self.ask("POST", "/do/person", {"name": "Sam", "number": "555-0142"})
        self.assertEqual(self.ask("GET", "/now")[1]["person"], {"name": "Sam", "number": "555-0142"})
        call = self.ask("POST", "/do/begin", {})[1]
        self.assertEqual([p["name"] for p in call["parts"]], ["The day", "The thread", "The dig", "The rehearsal"])
        say = {"The day": "The shop felt too quiet and I snapped at Lee, which felt bad. Lee offered his ladder anyway.", "The thread": "Marking the second pair of legs.", "The dig": "I love reading old sea stories more than I admit."}
        for part in call["parts"]:
            self.ask("POST", "/do/answer", {"part": part["name"], "ask": part["ask"][0], "text": say.get(part["name"], "")})
        self.ask("POST", "/do/finish", {"frog": "Cut the mortises", "first": "Sharpen the chisel", "part": "Work", "thread": "The second pair of legs", "card": "", "send_frog": True, "send_thread": False})
        self.quiet()
        out = [f.read_text(encoding="utf-8") for f in self.inbox.glob("*.txt")]
        self.assertEqual(out, ["Tomorrow’s frog: Cut the mortises\nFirst step: Sharpen the chisel\nPart of life: Work\n"])     # the thread had no yes
        self.assertEqual((self.door / "last call.txt").read_text().strip(), call["day"])
        now = self.ask("GET", "/now")[1]
        lines = {l["line"]: l for l in now["lines"]}
        self.assertEqual(set(lines), {"Lee offered his ladder", "Loves reading old sea stories"})     # guilt stays in
        self.assertTrue((self.place / "next.json").exists())
        self.assertNotIn("callback", json.loads((self.place / "next.json").read_text(encoding="utf-8")))   # it quoted something nobody said
        self.ask("POST", "/do/line", {"day": call["day"], "id": lines["Lee offered his ladder"]["id"], "go": True})
        self.assertIn("- Lee offered his ladder\n", [f.read_text(encoding="utf-8") for f in self.inbox.glob("*.txt")])
        # nothing that was said shows up anywhere outside the room
        for f in self.root.rglob("*"):
            if f.is_file() and self.place not in f.parents:
                raw = f.read_bytes()
                for words in (b"snapped", b"too quiet", b"sea stories"):
                    self.assertNotIn(words, raw, f)
        self.assertIn("snapped at Lee", (self.place / "entries" / f"{call['day']}.md").read_text(encoding="utf-8"))

    def test_too_heavy_stops_the_questions(self):
        call = self.ask("POST", "/do/begin", {})[1]
        self.assertTrue(self.ask("POST", "/do/answer", {"part": "The day", "ask": call["parts"][0]["ask"][0], "text": "Some nights I don’t want to be here."})[1]["heavy"])
        self.assertFalse(self.ask("POST", "/do/answer", {"part": "The day", "ask": call["parts"][0]["ask"][1], "text": "I ate a sandwich."})[1]["heavy"])

    def test_a_spoken_answer_is_kept_as_sound(self):
        call = self.ask("POST", "/do/begin", {})[1]
        q = call["parts"][0]["ask"][0]
        r = self.ask("POST", "/do/sound?" + urllib.parse.urlencode({"part": "The day", "ask": q, "kind": "audio/webm;codecs=opus"}), b"x" * 5000, **{"Content-Type": "application/octet-stream"})
        self.assertEqual(r[0], 200, r)
        self.quiet()
        self.assertEqual(len(list((self.place / "sound").rglob("*.webm"))), 1)

    @unittest.skipIf(os.name == "nt", "Windows won't remove a folder that's in use")
    def test_when_the_lock_closes_it_stops(self):
        import shutil
        shutil.rmtree(self.place)
        self.assertIsNotNone(self.p.wait(8))


if __name__ == "__main__":
    unittest.main()
