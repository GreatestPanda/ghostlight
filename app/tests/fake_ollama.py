"""A stand-in for Ollama, so everything can be tested without a model.

It speaks the same language over the same kind of connection. It also makes the mistakes a small model
makes, on purpose: a wrong amount, a person who isn't on the page, a sentence that was never written.
"""
import json
import re
import threading
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from ghostlight.demo import forms
from ghostlight.home_ai import Refused

MISTAKES = {"water bill.pdf", "windshield receipt.txt"}          # wrong the first time, right the second
STUBBORN = {"phone bill.txt"}                                    # wrong both times


class Brain:
    def __init__(self):
        self.forms, self.tries, self.asked, self.down = forms(), {}, [], False

    def chat(self, body):
        system, user = body["messages"][0]["content"], body["messages"][1]["content"]
        keys = set((body.get("format") or {}).get("properties", {}))
        self.asked.append((system[:60], user))
        if "one_line" in keys and "who" in keys:
            return json.dumps(self.form(user))
        if keys == {"checks"}:
            n = len(re.findall(r"(?m)^\d+\. ", user.split("Sentences:")[-1]))
            bad = 2 if "The rent would go from" in user else 0
            return json.dumps({"checks": [{"n": i, "shown": i != bad, "why": "" if i != bad else "The letter only asks."} for i in range(1, n + 1)]})
        if keys == {"context"}:
            return json.dumps({"context": "It follows the older one. It came with 99 roses from Zelda."})
        if keys == {"keep"}:
            lines = re.findall(r"(?m)^(\d+)\. (.+)$", user)
            want = "water bill" if "water bill" in user.split("Papers:")[0].lower() else ""
            return json.dumps({"keep": [int(n) for n, l in lines if want in l.lower()]})
        if "searches" in keys:
            q = user.rsplit("Question: ", 1)[-1]
            return json.dumps({"searches": [re.sub(r"[^\w\s]", "", q)[:60], "receipt"], "names": [], "from": "", "to": "", "kind": "sum" if "how much" in q.lower() and "all" in q.lower() else "help" if "could" in q.lower() else "look"})
        if "used" in keys:
            return json.dumps(self.librarian(user))
        if "Write the summary for" in user:
            first = next(l for l in user.split("\n") if l.startswith("["))
            return first.split(": ", 1)[1].split(". ")[0] + ". It was signed by King Arthur."
        if "You are the mentor" in system:
            m = re.search(r"Frogs done: (\d+) of (\d+)", user)
            return (f"{m[1]} of {m[2]} frogs are done, and that counts. " if m else "") + "You ran 4,000 miles this week. Pick the next job tonight and do it first thing tomorrow. Keep the small ones small."
        if "someone read today" in system:
            return "What would you change in the shop after reading that?"
        if "first pages of a file" in system:
            return "A plan for getting from walking to running three miles."
        if "confidante" in system.lower():
            return self.confidante(user, keys)
        if "Type out the words" in user:
            return "Dear Casey,\nThe blue chair arrived and it is lovely.\nLove, Aunt Ruth"
        return "Fine."

    def form(self, user):
        name = re.search(r"File name: (.+)", user)[1]
        if name not in self.forms:
            return {"what": "note", "sure": "no", "area": "unclear", "when": "", "who": [], "where": [], "things": [], "projects": [], "matter": {"name": "", "standing": "", "quote": ""}, "amounts": [], "dates": [], "summary": [], "one_line": "", "serious": "no", "unsure": []}
        f = json.loads(json.dumps(self.forms[name]))
        self.tries[name] = self.tries.get(name, 0) + 1
        if (name in MISTAKES and self.tries[name] == 1) or name in STUBBORN:
            f["amounts"].append({"label": "Service charge", "amount": 777.77, "quote": "Service charge: $777.77"})
            f["who"].append({"name": "Bartholomew Quimby", "part": "manager", "quote": "Bartholomew Quimby"})
            f["summary"].append({"sentence": "The bill was paid in Paris.", "quote": "paid in Paris"})
            f["dates"].append({"label": "Shut-off", "date": "2031-02-03", "due": True, "quote": "February 3, 2031"})
        return f

    def librarian(self, user):
        q = user.rsplit("Question: ", 1)[-1].lower()
        pieces = {int(n): (k, t) for n, k, t in re.findall(r"(?ms)^\[(\d+)\] \((\w+)\) (.*?)(?=^\[\d+\] \(|\Z)", user.split("Evidence:\n")[1].rsplit("\n\nQuestion:", 1)[0])}
        for n, (kind, text) in pieces.items():
            if kind == "sum":
                total = re.search(r"\$[\d,.]+\d", text)[0]
                return {"answer": f"{total} in all, added up from the ledger.", "used": [n], "quotes": [], "sure": "yes", "missing": ""}
        if "plumber" in q:
            n = next(n for n, (k, t) in pieces.items() if "285.00" in t)
            when = re.search(r"Date: (\w+ \d+, \d{4})", pieces[n][1])[1]
            return {"answer": f"{when}, and it cost $285.00, from Tidewater Plumbing's receipt. The plumber also won $5,000,000.00 in Las Vegas.", "used": [n], "quotes": [{"n": n, "text": "Total paid: $285.00"}], "sure": "yes", "missing": ""}
        if "water" in q and "out" in q:
            n = next(n for n, (k, t) in pieces.items() if k == "tie" and "boat" in t)
            return {"answer": "Lee Brandt has a boat, but whether he would share it is a guess.", "used": [n], "quotes": [{"n": n, "text": "a boat: has one"}], "sure": "partly", "missing": ""}
        return {"answer": "", "used": [], "quotes": [], "sure": "no", "missing": "Nothing in the evidence is about that."}

    def confidante(self, user, keys):
        if "dig" in keys:
            return json.dumps({"dig": "What did you put off today, and what was it protecting you from?", "follow": ["What would have made it easier to start?"], "callback": "You said the shop felt too quiet. Is that still so?", "about": "the quiet shop"})
        if "lines" in keys:
            return json.dumps({"lines": [{"line": "Loves reading old sea stories", "topic": "books", "fits": "goes through"}, {"line": "Felt bad about snapping at Lee", "topic": "guilt", "fits": "stays"}, {"line": "Lee offered his ladder", "topic": "offers of help", "fits": "goes through"}]})
        return "What else could be true?"

    @staticmethod
    def meaning(text):
        v = [0.0] * 64
        for w in re.findall(r"[a-z]{3,}", text.lower()):
            v[zlib.crc32(w[:5].encode()) % 64] += 1.0
        return v if any(v) else [1.0] + [0.0] * 63


class Handler(BaseHTTPRequestHandler):
    brain = None

    def log_message(self, *a):
        pass

    def _send(self, data, code=200):
        raw = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        self._send({"models": [{"name": "gemma4:26b", "size": 1_000_000_000}, {"name": "bge-m3:latest", "size": 1_200_000_000}, {"name": "bigcloud:cloud", "size": 0, "remote_model": "x"}]} if self.path == "/api/tags" else {}, 200)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/api/show":
            return self._send({"capabilities": ["completion", "vision"]})
        if self.path == "/api/embed":
            return self._send({"embeddings": [self.brain.meaning(t) for t in body["input"]]})
        try:
            text = self.brain.chat(body)
        except (Refused, StopIteration) as e:
            return self._send({"error": str(e) or "no"}, 500)
        self.send_response(200)
        self.end_headers()
        for i in range(0, len(text), 40):
            self.wfile.write(json.dumps({"message": {"content": text[i:i + 40]}, "done": False}).encode() + b"\n")
        self.wfile.write(json.dumps({"message": {"content": ""}, "done": True, "done_reason": "stop", "eval_count": len(text)}).encode() + b"\n")


def start():
    """Returns (address, brain, server)."""
    brain = Brain()
    handler = type("H", (Handler,), {"brain": brain})
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_address[1]}", brain, server
