"""The phone's keys and certificate, the outside helper's bank file, and the command line."""
import base64
import os
import socket
import ssl
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ghostlight import extras, outside
from ghostlight.web.serve import Site

APP = Path(__file__).resolve().parents[1]


class Phone(unittest.TestCase):
    def test_a_key_each_and_one_can_be_taken_away(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp)
            a = extras.add_phone(f, "My phone", "203.0.113.9")
            extras.add_phone(f, "Tablet", "home.example", 51999)
            conf, private, port, peers = extras.tunnel_parts(f)
            self.assertEqual(([p["# name"] for p in peers], port), (["My phone", "Tablet"], 51999))
            self.assertIn("AllowedIPs = 10.77.0.1/32", a)
            self.assertNotIn(private, a)                                # the home key never goes to the phone
            self.assertNotIn(a.split("PrivateKey = ")[1].split("\n")[0], conf.read_text())
            extras.write_conf(conf, private, port, peers[1:])
            self.assertEqual([p["# name"] for p in extras.read_peers(conf)], ["Tablet"])

    def test_the_certificate_vouches_for_the_tunnel_and_nothing_else(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp)
            extras.certificate(f)
            site = Site(0, f, {}, {"there": lambda *_: {"ok": True}}, {})
            port = site.open("127.0.0.1", (str(f / "site.pem"), str(f / "site.key")))
            c = ssl.create_default_context(cadata=(f / "Ghostlight certificate.crt").read_bytes())
            with c.wrap_socket(socket.create_connection(("127.0.0.1", port)), server_hostname="10.77.0.1") as s:
                s.sendall(f"GET /there HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nConnection: close\r\n\r\n".encode())
                self.assertIn(b"200", s.recv(40))
            with self.assertRaises(ssl.SSLError):
                c.wrap_socket(socket.create_connection(("127.0.0.1", port)), server_hostname="192.168.1.5")
            site.close()


class Bank(unittest.TestCase):
    def test_balances_come_in_and_the_key_stays_put(self):
        import json
        import threading
        from http.server import BaseHTTPRequestHandler, HTTPServer
        seen = []

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _say(self, body):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self):
                self._say(f"http://user:secret@127.0.0.1:{self.server.server_address[1]}/simplefin".encode())

            def do_GET(self):
                seen.append((self.path, self.headers["Authorization"]))
                self._say(json.dumps({"accounts": [{"name": "Checking", "balance": "1820.55", "balance-date": 1766700000, "org": {"name": "Alder CU"}}]}).encode())
        server = HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        real = outside.get
        with tempfile.TemporaryDirectory() as tmp:
            place = Path(tmp)
            (place / "found").mkdir()
            outside.get = lambda link, *a, **k: real(link.replace("https://127.0.0.1", "http://127.0.0.1"), *a, **k)
            try:
                outside.connect_bank(place, base64.b64encode(f"https://127.0.0.1:{server.server_address[1]}/claim".encode()).decode())
                self.assertEqual(outside.balances(place), 1)
            finally:
                outside.get = real
                server.shutdown()
            self.assertEqual((place / "found" / "balances.csv").read_text().split("\n")[1].split(",")[1:], ["Alder CU Checking", "1820.55"])
            self.assertEqual(seen[0], ("/simplefin/accounts?balances-only=1", "Basic " + base64.b64encode(b"user:secret").decode()))
            if os.name != "nt":
                self.assertEqual((place / "bank.key").stat().st_mode & 0o777, 0o600)


class Sharing(unittest.TestCase):
    def test_a_name_from_a_life_is_found_in_the_app(self):
        from ghostlight import demo
        from ghostlight.life import Life
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            demo.make(Path(tmp) / "life")
            here = Path(tmp) / "shared"
            app = here / "app"
            app.mkdir(parents=True)
            (app / "page.md").write_text("A guide.\nAsk sam okafor about the trailer.\n", encoding="utf-8")
            (app / "clean.py").write_text("print('hello')\n", encoding="utf-8")
            (Path(tmp) / "life" / "never share.txt").write_text("Seaview Lane\n", encoding="utf-8")
            self.assertEqual(extras.left_in_the_app(Life(Path(tmp) / "life"), here), [("sam okafor", "app/page.md", 2)])
            (app / "clean.py").write_text("at = '12 Seaview Lane'\n", encoding="utf-8")
            self.assertIn(("Seaview Lane", "app/clean.py", 1), extras.left_in_the_app(Life(Path(tmp) / "life"), here))
            (here / "life").mkdir()
            (here / "life" / "note.md").write_text("Sam Okafor", encoding="utf-8")                       # a life isn't shared, so it isn't looked at
            self.assertFalse([f for _, f, _ in extras.left_in_the_app(Life(Path(tmp) / "life"), here) if "note" in f])

    def test_nothing_personal_is_in_the_real_one(self):
        """Run with GHOSTLIGHT_NEVER set to a file of names, one on each line, to check a copy before it's shared."""
        names = os.environ.get("GHOSTLIGHT_NEVER")
        if not names:
            self.skipTest("no list of names was given")
        from ghostlight.life import Life
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            life = Life(Path(tmp) / "life").make_folders()
            (life.root / "never share.txt").write_text(Path(names).read_text(encoding="utf-8"), encoding="utf-8")
            self.assertEqual(extras.left_in_the_app(life), [])


class CommandLine(unittest.TestCase):
    def test_from_an_empty_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            life = Path(tmp) / "life"
            run = lambda *a: subprocess.run([sys.executable, "-m", "ghostlight", *a, "--life", str(life)], capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(APP)}, cwd=tmp)
            self.assertEqual(run("tonight").stdout, "0 filed. 0 held. 0 already here.\n")
            (life / "inbox" / "note.txt").write_text("The spare key is under the third brick, says Marta.")
            self.assertIn("1 filed.", run("tonight").stdout)
            self.assertIn("third brick", run("find", "brick").stdout)
            self.assertIn("1 originals. 0 changed", run("check").stdout)
            self.assertIn("1 things can be searched", run("rebuild").stdout)
            self.assertEqual(run("nonsense").returncode, 2)


if __name__ == "__main__":
    unittest.main()
