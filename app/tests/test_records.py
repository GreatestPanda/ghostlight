"""Filing, the lift, the librarian and everything they write. Run with: python -m unittest discover app/tests"""
import datetime as dt
import math
import os
import stat
import struct
import sys
import tempfile
import time
import unittest
import wave
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import fake_ollama
from ghostlight import check, demo, filing, readers, secrets_scan
from ghostlight.house import House
from ghostlight.life import Life
from ghostlight.scheduler import Scheduler


class Case(unittest.TestCase):
    ai = True

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.root = Path(self.tmp.name) / "life"
        self.now = dt.datetime.combine(dt.date.today(), dt.time(20, 30))
        life = Life(self.root, clock=lambda: self.now)
        self.address, self.brain, self.server = fake_ollama.start()
        life.settings["home_ai"]["address"] = self.address if self.ai else "http://127.0.0.1:9"
        self.house = House(life)
        self.ledger = self.house.ledger

    def tearDown(self):
        self.house.close()
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def drop(self, *names, folder=""):
        for n in names:
            ago, kind, text = demo.papers()[n]
            path = self.root / "inbox" / folder / n
            path.write_bytes(demo._file(n, kind, text, demo.d(-ago)))

    def drop_text(self, name, text, folder=""):
        (self.root / "inbox" / folder / name).write_text(text, encoding="utf-8")

    def file(self):
        return self.house.filing.run(by="test")

    def lift(self):
        n = 0
        while self.house.lift.step():
            n += 1
        return n

    def doc(self, name):
        return self.ledger.one("SELECT * FROM documents WHERE original_name=?", name)


class Filing(Case):
    ai = False

    def test_original_is_kept_whole_and_read_only(self):
        self.drop("water bill.pdf", "plumber receipt.png")
        before = filing.fingerprint(self.root / "inbox" / "plumber receipt.png")
        said = self.file()
        self.assertEqual((said["filed"], said["trouble"]), (2, []))
        d = self.doc("plumber receipt.png")
        kept = self.root / d["path"]
        self.assertEqual(filing.fingerprint(kept), before)
        self.assertFalse(os.stat(kept).st_mode & stat.S_IWUSR)
        self.assertTrue(kept.name.startswith("20"))
        self.assertIn("Total paid: $285.00", self.house.filing.text_of(d["id"]))
        self.assertEqual(self.house.filing.waiting(), [])

    def test_twice_is_kept_once(self):
        self.drop("water bill.pdf")
        self.file()
        self.drop("water bill.pdf")
        self.assertEqual(self.file()["twice"], 1)
        self.assertEqual(self.ledger.value("SELECT count(*) FROM documents"), 1)

    def test_secrets_never_get_filed(self):
        self.drop_text("router.txt", "Shop router\nPassword: maple-otter-41\n")
        self.drop_text("codes.txt", "Your recovery codes:\nA1B2-C3D4\nE5F6-G7H8\nJ9K1-L2M3\nN4P5-Q6R7\n")
        self.drop_text("fine.txt", "The password is required at the desk. Ask for the PIN pad.")
        said = self.file()
        self.assertEqual((said["held"], said["filed"]), (2, 1))
        for file in self.root.rglob("*"):
            if file.is_file() and "held for you" not in file.parts:
                self.assertNotIn(b"maple-otter-41", file.read_bytes(), file)
        held = self.ledger.all("SELECT * FROM held")
        self.assertEqual(held[0]["state"], "held")
        self.house.filing.settle_held(held[0]["id"], "moved")
        self.assertFalse((self.root / held[0]["path"]).exists())

    def test_search_works_with_every_ai_off(self):
        self.drop("plumber receipt.png", "letter from Ruth.png", "van notes.txt")
        self.file()
        self.assertEqual(self.house.librarian.search("thermostat")[0]["title"], "plumber receipt")
        self.assertEqual(self.house.librarian.search("grandfather joints")[0]["title"], "letter from Ruth")
        self.assertEqual(self.house.librarian.search("tires")[0]["title"], "van notes")
        self.assertIsNone(self.house.lift.step())                    # the AI is off, so the cards wait
        self.assertEqual(self.house.lift.waiting(), 3)

    def test_damage_is_noticed(self):
        self.drop("van notes.txt", "phone bill.txt")
        self.file()
        d = self.doc("van notes.txt")
        path = self.root / d["path"]
        os.chmod(path, 0o644)
        path.write_text("someone changed me")
        found = self.house.filing.check_originals()
        self.assertEqual([x["id"] for x in found["changed"]], [d["id"]])
        moved = self.root / self.doc("phone bill.txt")["path"]
        moved.rename(moved.with_name("renamed.txt"))
        found = self.house.filing.check_originals()
        self.assertEqual((len(found["moved"]), len(found["gone"])), (1, 0))

    def test_an_email_and_what_came_with_it(self):
        from email.message import EmailMessage
        m = EmailMessage()
        m["From"], m["Subject"], m["Date"] = "Sam <sam@okafor.example>", "Two things", "Mon, 05 Jan 2026 10:00:00 +0000"
        m.set_content("Here is the note.")
        m.add_attachment(b"The ladder is behind the shed.", maintype="text", subtype="plain", filename="ladder.txt")
        (self.root / "inbox" / "mail.eml").write_bytes(bytes(m))
        self.assertEqual(self.file()["filed"], 2)
        part = self.doc("ladder.txt")
        self.assertEqual(part["part_of"], self.doc("mail.eml")["id"])
        self.assertEqual(self.doc("mail.eml")["sender"], "sam@okafor.example")

    def test_business_folder_settles_the_area(self):
        self.drop("business license.pdf", folder="business")
        self.file()
        self.assertIn("raw-archive/business/", self.doc("business license.pdf")["path"])


class Repairing(Case):
    ai = False

    def again(self):
        """The same life, opened by a new start of the program."""
        self.house.close()
        self.house = House(Life(self.root, clock=lambda: self.now))
        self.ledger = self.house.ledger
        return self.house

    def rot(self, name, text="rot"):
        path = self.root / self.doc(name)["path"]
        os.chmod(path, 0o644)
        path.write_text(text, encoding="utf-8")
        return path

    def test_a_missing_ledger_gets_its_copy_back(self):
        self.drop("water bill.pdf", "van notes.txt")
        self.file()
        self.now += dt.timedelta(minutes=5)
        self.ledger.safe_copy(self.root / "ledger/copies", self.now)
        self.drop("phone bill.txt")                                              # filed after the newest copy was made
        self.now += dt.timedelta(minutes=5)
        run = self.ledger.start_run("filing", self.now, "test")
        self.house.filing._one(self.root / "inbox" / "phone bill.txt", run, {"filed": 0, "twice": 0, "held": 0, "trouble": [], "docs": []})
        self.assertEqual(self.doc("phone bill.txt")["id"], 3)
        self.house.close()
        for f in (self.root / "ledger").glob("ledger.sqlite*"):
            f.unlink()
        self.again()
        self.assertEqual(self.ledger.value("SELECT count(*) FROM documents"), 2)
        self.assertEqual(len(self.house.filing.waiting()), 1)
        self.assertFalse((self.root / "cabinet/text/000003").exists())
        said = self.house.watchdog.open()
        self.assertEqual((len(said), said[0]["level"]), (1, "know"))
        self.assertIn("1 paper filed since then is back in the inbox", said[0]["text"])
        self.assertEqual(self.file()["filed"], 1)
        self.assertEqual(self.house.filing.check_originals()["gone"], [])
        self.assertTrue(self.house.librarian.search("phone"))
        self.again()
        self.assertEqual(self.ledger.value("SELECT count(*) FROM documents"), 3)          # nothing to repair the next time

    def test_a_broken_ledger_goes_aside(self):
        self.drop("water bill.pdf", "van notes.txt")
        self.file()
        self.now += dt.timedelta(minutes=5)
        self.ledger.safe_copy(self.root / "ledger/copies", self.now)
        self.house.close()
        file = self.root / "ledger/ledger.sqlite"
        for f in (self.root / "ledger").glob("ledger.sqlite-*"):
            f.unlink()
        whole = file.read_bytes()
        file.write_bytes(whole[:200] + b"x" * 9000 + whole[9200:])
        self.again()
        self.assertEqual(self.ledger.value("SELECT count(*) FROM documents"), 2)
        self.assertTrue(list((self.root / "ledger").glob("broken *")))
        self.assertIn("damaged", self.house.watchdog.open()[0]["text"])

    def test_no_copy_means_it_says_so(self):
        self.drop("van notes.txt")
        self.file()
        self.house.close()
        for f in (self.root / "ledger").rglob("*.sqlite*"):
            f.unlink()
        self.again()
        self.assertIn("The originals are all still here", self.house.watchdog.open()[0]["text"])
        self.assertTrue(list((self.root / "cabinet/raw-archive").rglob("*van notes.txt")))

    def test_an_empty_index_is_made_again(self):
        self.drop("water bill.pdf", "van notes.txt")
        self.file()
        self.house.close()
        for f in (self.root / "index").glob("*"):
            f.unlink()
        self.again()
        self.assertFalse(self.house.librarian.search("water"))
        self.house.catch_up()
        self.assertTrue(self.house.librarian.search("water"))

    def test_a_change_a_person_wanted(self):
        self.drop("van notes.txt")
        self.file()
        doc = self.doc("van notes.txt")["id"]
        self.house.filing.correct("one item", self.doc("van notes.txt")["fingerprint"][:16], "what", "service log")
        self.rot("van notes.txt", "New brake pads went in on the van.")
        self.house.filing.check_originals()
        self.house.watchdog.originals()
        self.assertIn("No backup has a copy yet", self.house.watchdog.open()[0]["text"])
        self.assertTrue(self.house.filing.accept(doc))
        self.assertEqual(self.house.watchdog.open(), [])
        self.assertEqual(self.house.filing.check_originals()["changed"], [])
        self.assertIn("brake pads", self.house.filing.text_of(doc))
        self.assertTrue(self.house.librarian.search("brake pads"))
        self.assertEqual([r["value"] for r in self.house.filing.corrections_for(self.doc("van notes.txt")["fingerprint"], "")], ["service log"])

    def test_a_good_copy_goes_back(self):
        self.drop("van notes.txt")
        self.file()
        d = self.doc("van notes.txt")
        good = Path(self.tmp.name) / "good.txt"
        good.write_bytes((self.root / d["path"]).read_bytes())
        self.rot("van notes.txt")
        self.house.filing.check_originals()
        self.house.filing.put_back(d["id"], good)
        self.assertEqual(filing.fingerprint(self.root / d["path"]), d["fingerprint"])
        self.assertFalse(os.stat(self.root / d["path"]).st_mode & stat.S_IWUSR)
        self.assertEqual([p.read_text() for p in (self.root / "cabinet/changed originals").iterdir()], ["rot"])


class TakingOut(Case):
    def test_a_paper_leaves_for_good(self):
        self.drop("water bill.pdf", "van notes.txt")
        self.file()
        self.lift()
        doc = self.doc("van notes.txt")
        self.assertTrue(doc["card"] and self.house.librarian.search("side door"))
        highest = self.ledger.value("SELECT max(id) FROM documents")
        self.assertTrue(self.house.filing.take_out(doc["id"]))
        self.assertFalse(self.house.filing.take_out(doc["id"]))
        self.assertFalse((self.root / doc["path"]).exists())
        self.assertFalse((self.root / f"cabinet/text/{doc['id']:06d}").exists())
        self.assertFalse(list((self.root / "cabinet/notes/set aside").glob("*")))
        self.assertFalse([r for r in self.house.librarian.search("side door") if r["doc"] == doc["id"]])
        for table in ("threads", "facts", "questions", "queue"):
            self.assertEqual(self.ledger.value(f"SELECT count(*) FROM {table} WHERE doc=?", doc["id"]), 0, table)
        self.assertNotIn(doc["fingerprint"], (self.root / "cabinet/fingerprints.csv").read_text())
        self.assertIn(doc["fingerprint"], (self.root / "cabinet/taken out.csv").read_text(encoding="utf-8-sig"))
        found = self.house.filing.check_originals()
        self.assertEqual((found["files"], found["gone"]), (1, []))
        self.drop("van notes.txt")                                               # and it can come back, as a new paper
        self.assertEqual(self.file()["filed"], 1)
        self.assertGreater(self.doc("van notes.txt")["id"], highest)


class Lifting(Case):
    def test_mistakes_never_reach_the_card(self):
        self.drop("water bill old.pdf", "water bill.pdf", "phone bill.txt")
        self.file()
        self.assertEqual(self.lift(), 3)
        everything = "\n".join(p.read_text(encoding="utf-8") for p in (self.root / "cabinet/notes").rglob("*.md"))
        for lie in ("777", "Quimby", "Paris", "2031", "Zelda", "roses"):
            self.assertNotIn(lie, everything)
        d = self.doc("water bill.pdf")
        self.assertEqual((d["what"], d["area"], d["state"], d["made_by"]), ("water bill", "personal", "carded", "gemma4:26b"))
        self.assertIn("The one before, from Port Alder Water", (self.root / "cabinet/notes" / d["card"]).read_text(encoding="utf-8"))
        self.assertEqual(self.ledger.value("SELECT amount FROM due WHERE doc=?", d["id"]), 64.18)
        doubt = self.ledger.one("SELECT * FROM questions WHERE kind='doubt'")
        self.assertEqual(doubt["doc"], self.doc("phone bill.txt")["id"])           # only the stubborn one gets asked about

    def test_second_look_drops_a_sentence(self):
        self.drop("lease letter.pdf")
        self.file()
        self.lift()
        d = self.doc("lease letter.pdf")
        self.assertNotIn("The rent would go", d["summary"])
        self.assertIn("ends on", d["summary"])
        self.assertEqual(d["serious"], "legal")
        self.assertTrue((self.root / "cabinet/notes/matters/Lease renewal.md").exists())

    def test_a_persons_fix_survives_a_redo(self):
        self.drop("van notes.txt")
        self.file()
        self.lift()
        d = self.doc("van notes.txt")
        self.house.lift.correct(d["id"], "area", "business")
        self.house.lift.correct(d["id"], "what", "shop notes")
        self.assertIn("raw-archive/business/", self.doc("van notes.txt")["path"])
        self.house.filing.queue(d["id"], "card", 20)
        self.lift()
        again = self.doc("van notes.txt")
        self.assertEqual((again["area"], again["what"]), ("business", "shop notes"))

    def test_undo_takes_back_the_card_and_leaves_the_original(self):
        self.drop("water bill.pdf")
        self.file()
        self.lift()
        d = self.doc("water bill.pdf")
        self.assertTrue(self.house.lift.undo(d["id"]))
        after = self.doc("water bill.pdf")
        self.assertIsNone(after["card"])
        self.assertEqual(self.ledger.value("SELECT count(*) FROM due"), 0)
        self.assertTrue((self.root / after["path"]).exists())
        self.assertNotIn(Path(d["card"]).stem, (self.root / "cabinet/notes/people/Port Alder Water.md").read_text(encoding="utf-8"))

    def test_two_names_become_one(self):
        self.house.people.add_person("Lee Brandt")
        self.drop("van notes.txt")
        self.file()
        self.lift()
        q = self.ledger.one("SELECT * FROM questions WHERE kind='same'")
        self.assertIn("Is “Lee” the same as “Lee Brandt”?", q["text"])
        self.house.lift.answer(q["id"], "Yes, the same")
        self.assertIn("Lee Brandt", [r["name"] for r in self.ledger.all("SELECT name FROM threads WHERE kind='who'")])
        self.assertNotIn("Lee", self.house.people.names())
        self.assertIn("[[Lee Brandt]]", (self.root / "cabinet/notes" / self.doc("van notes.txt")["card"]).read_text(encoding="utf-8"))

    def test_typing_by_hand_is_never_lost(self):
        self.drop("water bill old.pdf")
        self.file()
        self.lift()
        page = self.root / "cabinet/notes/people/Port Alder Water.md"
        page.write_text(page.read_text(encoding="utf-8").replace("# Port Alder Water\n", "# Port Alder Water\n\nCall before ten. Ask for Hugh.\n"), encoding="utf-8")
        self.drop("water bill.pdf")
        self.file()
        self.lift()
        text = page.read_text(encoding="utf-8")
        self.assertIn("Ask for Hugh.", text)
        self.assertIn("Linked here (2)", text)

    def test_sound_can_be_opened(self):
        """Whisper brings its own way of opening sound, and it only works with some versions of av. This needs no model."""
        from faster_whisper.audio import decode_audio
        note = self.root / "a second of sound.wav"
        with wave.open(str(note), "wb") as w:
            w.setparams((1, 2, 22050, 0, "NONE", ""))
            w.writeframes(b"".join(struct.pack("<h", int(12000 * math.sin(i / 8))) for i in range(22050)))
        heard = decode_audio(str(note))
        self.assertAlmostEqual(len(heard) / 16000, 1, places=1)
        self.assertGreater(abs(heard).max(), 0.2)

    def test_a_recording_holds_nobody_up(self):
        (self.root / "inbox" / "voice note.wav").write_bytes(b"RIFF, and then nothing much")
        self.drop("van notes.txt")
        self.file()
        self.assertEqual(self.lift(), 1)                                 # it can't be heard yet, and the paper behind it isn't kept waiting
        self.assertTrue(self.doc("van notes.txt")["card"])
        self.assertEqual((self.house.lift.unheard(), self.house.lift.waiting()), (1, 0))
        self.assertIsNone(self.house.lift.next_job(hearing=True))
        said = readers.Read("Lee offered his ladder for Saturday.", "Whisper", 0.9, 1)
        with mock.patch.object(readers, "ears", return_value="here"), mock.patch.object(readers, "listen", return_value=said):
            self.assertEqual(self.house.lift.waiting(), 1)
            home = self.house.life.settings["home_ai"]
            home["address"] = "http://127.0.0.1:9"                       # hearing it doesn't need Ollama
            self.assertFalse(self.house.ai.up(fresh=True))
            clock = Scheduler(self.house, outside=False)
            clock._tried_ai = time.time()
            self.assertTrue(clock.work_once())
            self.assertFalse(clock.work_once())
            self.assertTrue(self.house.librarian.search("ladder"))
            home["address"] = self.address
            self.assertTrue(self.house.ai.up(fresh=True))
            self.assertEqual(self.lift(), 1)                             # then its card
        self.assertEqual((self.house.lift.unheard(), self.house.lift.waiting()), (0, 0))

    def test_questions_are_remembered(self):
        self.drop_text("odd.txt", "Seven lines about nothing much at all, written on a bus.")
        self.file()
        self.lift()
        kinds = {q["kind"]: q for q in self.ledger.all("SELECT * FROM questions WHERE state='open'")}
        self.assertEqual(set(kinds), {"what", "area"})
        self.house.lift.answer(kinds["area"]["id"], "Personal")
        self.assertEqual(self.doc("odd.txt")["area"], "personal")
        self.house.lift.answer(kinds["what"]["id"], "No", "bus poem")
        self.assertEqual(self.doc("odd.txt")["what"], "bus poem")

    def test_topics_get_summed_up_without_inventions(self):
        self.drop("water bill old.pdf", "water bill.pdf", "van insurance.pdf", "van notes.txt", "windshield receipt.txt", "windshield claim.pdf")
        self.file()
        self.lift()
        while self.house.lift.sum_up_one():
            pass
        self.assertTrue(self.ledger.meta("topic thing van"))
        self.assertNotIn("Arthur", (self.root / "cabinet/notes/things/van.md").read_text(encoding="utf-8"))


class Answering(Case):
    def setUp(self):
        super().setUp()
        self.drop("water bill old.pdf", "water bill.pdf", "plumber receipt.png", "invoice 1042.pdf", "lumber receipt.png")
        self.file()
        self.lift()
        while self.house.lift.give_meaning():
            pass

    def ask(self, q, area=""):
        id_ = self.house.librarian.ask(q, area)
        self.assertEqual(self.house.librarian.step(), id_)
        return next(r for r in self.house.librarian.past() if r["id"] == id_)

    def test_an_answer_with_its_source(self):
        a = self.ask("When did the plumber come, and what did it cost?")
        self.assertIn("$285.00", a["answer"])
        self.assertNotIn("Vegas", a["answer"])
        self.assertEqual(a["sources"][0]["doc"], self.doc("plumber receipt.png")["id"])
        self.assertEqual(a["sources"][0]["quote"], "Total paid: $285.00")
        self.assertEqual(a["sure"], "partly")

    def test_sums_are_added_by_code(self):
        a = self.ask("How much were all the water bills?")
        self.assertIn("$125.20", a["answer"])
        self.assertEqual(sorted(a["sources"][0]["docs"]), sorted([self.doc("water bill old.pdf")["id"], self.doc("water bill.pdf")["id"]]))

    def test_business_stays_on_its_side(self):
        for r in self.house.librarian.search("What did the business pay for lumber?"):
            self.assertIn(r["area"], ("business", "both"))

    def test_nothing_on_file_says_so(self):
        a = self.ask("What is my blood type?")
        self.assertEqual((a["answer"], a["sure"]), ("", "no"))

    def test_who_could_help(self):
        self.house.people.add_tie("Lee Brandt", "a boat", "has one", "offered", (self.now.date() - dt.timedelta(days=500)).isoformat())
        a = self.ask("Who could take me out on the water in a boat?")
        self.assertIn("a guess", a["answer"])                        # offered long ago counts as a guess again

    def test_a_question_waits_while_the_ai_is_off(self):
        self.house.life.settings["home_ai"]["address"] = "http://127.0.0.1:9"
        self.house.ai._asked = 0
        self.house.librarian.ask("Anything?")
        self.assertIsNone(self.house.librarian.step())
        self.assertEqual(self.house.librarian.waiting(), 1)


class Checking(unittest.TestCase):
    page = check.Page("Northline Mutual, March 4, 2026. Total paid: $1,285.40 to Dana Cole for the van. Due 01/08/2027.")

    def test_what_is_there(self):
        self.assertTrue(self.page.has_quote("total paid: $1,285.40"))
        self.assertTrue(self.page.has_name("Dana Cole"))
        self.assertTrue(self.page.has_date("2026-03-04"))
        self.assertTrue(self.page.has_date("2027-01-08"))
        self.assertTrue(self.page.has_amount(1285.4))

    def test_what_is_not(self):
        self.assertFalse(self.page.has_quote("total paid: $1,285.41"))
        self.assertFalse(self.page.has_name("Dana Colt"))
        self.assertFalse(self.page.has_date("2026-03-05"))
        self.assertFalse(self.page.has_amount(1285))
        self.assertEqual(self.page.not_here("Dana paid Hector $9.00 in Rome."), ["9", "Hector", "Rome"])

    def test_secrets(self):
        self.assertTrue(secrets_scan.look("PIN: 4471"))
        self.assertTrue(secrets_scan.look("", "passwords.xlsx"))
        self.assertTrue(secrets_scan.look("-----BEGIN OPENSSH PRIVATE KEY-----"))
        self.assertFalse(secrets_scan.look("Order 4471 shipped. Password reset instructions follow."))


if __name__ == "__main__":
    unittest.main()
