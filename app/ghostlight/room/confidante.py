"""What happens inside the private room: the call, the journal, the sharing list and the handoff slot.

Everything stays in the locked place this was started with. The only way out is hand_over(), and it only
takes lines that got a yes.
"""
import csv
import datetime as dt
import json
import re
import threading

from ..check import Page
from ..home_ai import Off, Refused
from ..lift import instructions
from .questions import DAY, DIGS, REHEARSE, SHARE, THREAD

_t = {"type": "string"}
NEXT = {"type": "object", "properties": {"dig": _t, "follow": {"type": "array", "items": _t}, "callback": _t, "about": _t}, "required": ["dig", "follow", "callback", "about"]}
HEAVY = re.compile(r"\b(suicid\w*|kill(?:ing)? myself|end(?:ing)? (?:my life|it all)|want(?:ed)? to die|better off dead|don.?t want to (?:be here|live|wake up)|hurt(?:ing)? myself|harm(?:ing)? myself|cut(?:ting)? myself|no reason to (?:live|go on))\b", re.I)


class Confidante:
    def __init__(self, place, inbox, door, ai, listen, now=dt.datetime.now, log=lambda t: None):
        self.place, self.inbox, self.door, self.ai, self.listen, self.now, self.log = place, inbox, door, ai, listen, now, log
        for n in ("calls", "entries", "journal", "sound", "self-authoring"):
            (place / n).mkdir(parents=True, exist_ok=True)
        mark = place / "ghostlight-room.txt"
        if not mark.exists():
            mark.write_text("This is the private room. Ghostlight’s other programs never look in here.\n", encoding="utf-8")
        if not self._file("sharing list.csv").exists():
            self._save_list([{"topic": t, "goes": g} for t, g in SHARE])
        self.lock, self.thinking = threading.RLock(), 0
        self._busy(0)

    def _file(self, name):
        return self.place / name

    def _read(self, name, other):
        try:
            return json.loads(self._file(name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return other

    def _write(self, name, data):
        f = self._file(name)
        fresh = f.with_name(f.name + ".new")
        fresh.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        fresh.replace(f)

    def today(self):
        """A call after midnight still belongs to the evening before."""
        n = self.now()
        return (n - dt.timedelta(hours=4)).date().isoformat()

    # ---------------------------------------------------------------- the one person, always on the page
    def person(self):
        return self._read("person.json", {})

    def set_person(self, name, number):
        self._write("person.json", {"name": name.strip()[:60], "number": number.strip()[:40]})

    # ---------------------------------------------------------------- tonight's call
    def call(self, day=None):
        return self._read(f"calls/{day or self.today()}.json", None)

    def _keep(self, call):
        self._write(f"calls/{call['day']}.json", call)

    def begin(self):
        with self.lock:
            call = self.call()
            if not call:
                call = {"day": self.today(), "started": self.now().isoformat(timespec="minutes"), "parts": self._parts(), "answers": [], "finished": "", "lines": []}
                self._keep(call)
            return call

    def _parts(self):
        ready = self._read("next.json", {})
        dig = [ready["dig"], *ready.get("follow", [])] if ready.get("dig") else self._own_dig()
        callback = ready.get("callback") or self._own_callback()
        parts = [{"name": "The day", "minutes": 3, "ask": list(DAY)}, {"name": "The thread", "minutes": 2, "ask": [THREAD]}, {"name": "The dig", "minutes": 5, "ask": dig[:3]}]
        if callback:
            parts.append({"name": "The callback", "minutes": 2, "ask": [callback]})
        try:
            book = json.loads((self.door / "the book.json").read_text(encoding="utf-8"))
            if book.get("day") == self.today() and book.get("question"):
                parts.append({"name": "The book", "minutes": 2, "ask": [str(book["question"])[:300]]})
        except (OSError, ValueError):
            pass
        return parts + [{"name": "The rehearsal", "minutes": 1, "ask": [REHEARSE]}]

    def _own_dig(self):
        """The one asked longest ago."""
        asked = self._read("asked.json", {})
        n = min(range(len(DIGS)), key=lambda i: (asked.get(str(i), ""), i))
        asked[str(n)] = self.today()
        self._write("asked.json", asked)
        return list(DIGS[n])

    def _own_callback(self):
        """Something said at least five days ago, in the words it was said in."""
        used = set(self._read("called back.json", []))
        limit = (dt.date.fromisoformat(self.today()) - dt.timedelta(days=5)).isoformat()
        for f in sorted((self.place / "calls").glob("*.json"), reverse=True):
            if f.stem > limit or f.stem in used:
                continue
            for a in (self.call(f.stem) or {}).get("answers", []):
                first = re.split(r"(?<=[.!?])\s", a.get("text", "").strip())[0]
                if a.get("part") in ("The day", "The dig") and 6 <= len(first.split()) <= 30 and not HEAVY.search(a["text"]):
                    self._write("called back.json", sorted(used | {f.stem}))
                    d = dt.date.fromisoformat(f.stem)
                    return f"On {d:%B} {d.day} you said: “{first}” Is that still so?"
        return ""

    def answer(self, part, ask, text):
        """Words typed, or heard. Returns whether it sounds like too much for a program."""
        with self.lock:
            call = self.call() or self.begin()
            row = next((a for a in call["answers"] if a["part"] == part and a["ask"] == ask), None)
            if row is None:
                row = {"part": part, "ask": ask, "text": "", "typed": "", "heard": "", "sound": []}
                call["answers"].append(row)
            if text is not None:                                                # typing again replaces what was typed before
                row["typed"] = text.strip()
                row["text"] = "\n".join(x for x in (row["typed"], row["heard"]) if x)
            self._keep(call)
            if call["finished"]:
                self._entry(call)
        return bool(HEAVY.search(text or ""))

    def sound(self, part, ask, pieces, ending):
        """A spoken answer. The sound stays in the room, and gets turned into words here when it can be."""
        folder = self.place / "sound" / self.today()
        folder.mkdir(parents=True, exist_ok=True)
        file = folder / f"{len(list(folder.iterdir())) + 1:02d} {part}{ending}"
        with open(file, "wb") as f:
            for p in pieces:
                f.write(p)
        self.answer(part, ask, None)
        with self.lock:
            call = self.call()
            next(a for a in call["answers"] if a["part"] == part and a["ask"] == ask)["sound"].append(file.relative_to(self.place).as_posix())
            self._keep(call)
        self._later(lambda: self._hear(call["day"], part, ask, file))

    def _hear(self, day, part, ask, file):
        got = self.listen(file)
        if got and got.text:
            with self.lock:
                call = self.call(day)
                row = next(a for a in call["answers"] if a["part"] == part and a["ask"] == ask)
                row["heard"] = (row["heard"] + "\n" + got.text).strip()
                row["text"] = "\n".join(x for x in (row["typed"], row["heard"]) if x)
                self._keep(call)
                if HEAVY.search(got.text):
                    call["heavy"] = True
                    self._keep(call)
                if call["finished"]:
                    self._entry(call)

    def finish(self, more):
        """The end of the call. The frog, the thread and the card go out only if each one got a yes."""
        with self.lock:
            call = self.call() or self.begin()
            call["finished"] = self.now().isoformat(timespec="minutes")
            for key in ("frog", "first", "thread", "card"):
                call[key] = str(more.get(key) or "").strip()[:400]
            self._keep(call)
            self._entry(call)
        out = []
        if more.get("send_frog") and call["frog"]:
            out.append(f"Tomorrow’s frog: {call['frog']}")
            if call["first"]:
                out.append(f"First step: {call['first']}")
            if more.get("part"):
                out.append(f"Part of life: {more['part']}")
        if more.get("send_thread") and call["thread"]:
            out.append(f"In progress: {call['thread']}")
        if more.get("send_card") and call["card"]:
            out.append(f"Low-battery card: {call['card']}")
        self.hand_over(out)
        (self.door / "last call.txt").write_text(call["day"] + "\n", encoding="utf-8")       # that a call happened, and nothing about it
        self._later(lambda: self.think(call["day"]))
        return call

    def _entry(self, call):
        """The call as a plain note, readable with any editor while the room is open."""
        d = dt.date.fromisoformat(call["day"])
        out, part = [f"# {d:%A}, {d:%B} {d.day}, {d.year}", ""], None
        for a in call["answers"]:
            if a["part"] != part:
                part = a["part"]
                out += [f"## {part}", ""]
            out += [f"**{a['ask']}**", "", a["text"] or ("(only the sound was kept)" if a["sound"] else "(skipped)"), ""]
        for key, title in (("frog", "Tomorrow’s frog"), ("first", "First step"), ("thread", "In progress")):
            if call.get(key):
                out += [f"**{title}:** {call[key]}", ""]
        self._file(f"entries/{call['day']}.md").write_text("\n".join(out), encoding="utf-8")

    # ---------------------------------------------------------------- after the call
    def _later(self, job):
        self._busy(1)                                                           # before it starts, so the room can't be locked in between

        def run():
            try:
                job()
            except (Off, Refused) as e:
                self.log(f"home AI: {type(e).__name__}")
            except Exception as e:
                self.log(f"after a call: {type(e).__name__}: {e}")
            finally:
                self._busy(-1)
        threading.Thread(target=run, daemon=True).start()

    def _busy(self, n):
        """While the confidante is still writing, a note at the door keeps the room from being locked under it."""
        with self.lock:
            self.thinking = max(0, self.thinking + n) if n else 0
            note = self.door / "busy.txt"
            if self.thinking:
                note.write_text("busy\n", encoding="utf-8")
            else:
                note.unlink(missing_ok=True)

    def think(self, day):
        """Reads the new entry with the earlier ones, writes the next questions and sorts what could go out."""
        for _ in range(600):                                                    # spoken answers get heard first
            with self.lock:
                if self.thinking <= 1:
                    break
            threading.Event().wait(1)
        call = self.call(day)
        said = "\n\n".join(f"{a['ask']}\n{a['text']}" for a in call["answers"] if a["text"])
        if not said:
            return
        self._file("next.json").unlink(missing_ok=True)
        heavy = call.get("heavy") or HEAVY.search(said)
        earlier = [f.read_text(encoding="utf-8")[:2500] for f in sorted((self.place / "entries").glob("*.md"), reverse=True) if f.stem < day][:5]
        model = self.ai.pick("confidante")
        if not model:
            raise Off("No model is installed yet.")
        if not heavy:
            got = self.ai.ask("confidante", instructions("confidante"), "Tonight:\n-----\n" + said[:9000] + "\n-----\n" + ("\nEarlier nights:\n-----\n" + "\n\n".join(earlier) + "\n-----\n" if earlier else "") +
                              "\nWrite the questions for tomorrow night. \"dig\" is one open question that goes deeper into something said tonight. \"follow\" is one or two short questions that could come after it. \"callback\" returns to something from an earlier night, or is empty if there is none. \"about\" is a few words copied exactly from that earlier night.", shape=NEXT, model=model, warm=0.5, longest=700)
            tidy = lambda s: re.sub(r"\s+", " ", str(s or "")).strip()[:260]
            dig, follow = tidy(got.get("dig")), [tidy(f) for f in got.get("follow") or [] if tidy(f).endswith("?")][:2]
            ready = {"dig": dig, "follow": follow} if dig.endswith("?") and len(dig) > 12 else {}
            back = tidy(got.get("callback"))
            if back.endswith("?") and earlier and Page("\n".join(earlier)).has_quote(str(got.get("about") or "")):
                ready["callback"] = back
            if ready:
                self._write("next.json", ready)
        self._sort(day, said, model)

    # ---------------------------------------------------------------- the handoff slot
    def list(self):
        with open(self._file("sharing list.csv"), newline="", encoding="utf-8-sig") as f:
            return [r for r in csv.DictReader(f) if r.get("topic")]

    def _save_list(self, rows):
        with open(self._file("sharing list.csv"), "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, ["topic", "goes"])
            w.writeheader()
            w.writerows({"topic": r["topic"], "goes": r["goes"]} for r in rows)

    def set_topic(self, topic, goes):
        topic = re.sub(r"\s+", " ", topic).strip().lower()[:60]
        rows = [r for r in self.list() if r["topic"].lower() != topic]
        if topic and goes in ("yes", "never"):
            rows.append({"topic": topic, "goes": goes})
        if topic:
            self._save_list(rows)
            self._write("ask about.json", [a for a in self._read("ask about.json", []) if a["topic"] != topic])

    def _sort(self, day, said, model):
        """Which lines could go to the librarian. Anything not on the list stays in, and gets asked about later."""
        rows = self.list()
        ok, never = [r["topic"] for r in rows if r["goes"] == "yes"], [r["topic"] for r in rows if r["goes"] != "yes"]
        shape = {"type": "object", "properties": {"lines": {"type": "array", "items": {"type": "object", "properties": {"line": _t, "topic": _t, "fits": {"type": "string", "enum": ["goes through", "stays", "not on the list"]}}, "required": ["line", "topic", "fits"]}}}, "required": ["lines"]}
        got = self.ai.ask("confidante", instructions("confidante"), "Tonight:\n-----\n" + said[:9000] + "\n-----\n\nSome plain facts from tonight could be useful to the person's own records: what they like, what they plan, who offered help. Write each one as a short line without \"I\", using only what was said. Give its topic, and whether it fits the list.\n"
                          f"Topics that go through: {'; '.join(ok)}\nTopics that never do: {'; '.join(never)}\nWhen in doubt, it stays.", shape=shape, model=model, longest=900)
        page, lines, ask = Page(said), [], self._read("ask about.json", [])
        known = {t.lower(): True for t in ok} | {t.lower(): False for t in never}
        for x in (got.get("lines") or [])[:12]:
            line, topic = re.sub(r"\s+", " ", str(x.get("line") or "")).strip()[:160], re.sub(r"\s+", " ", str(x.get("topic") or "")).strip().lower()[:60]
            if not line or HEAVY.search(line) or page.not_here(line):
                continue
            goes = known.get(topic, next((v for k, v in known.items() if topic and (topic in k.split(" and ") or k in topic or topic in k)), None))
            if goes and x.get("fits") == "goes through":
                lines.append({"id": len(lines) + 1, "line": line, "topic": topic, "state": "waiting"})
            elif goes is None and topic and x.get("fits") == "not on the list" and topic not in [a["topic"] for a in ask] and len(ask) < 6:
                ask.append({"topic": topic})
        with self.lock:
            call = self.call(day)
            call["lines"] = lines
            self._keep(call)
            self._write("ask about.json", ask)

    def waiting_lines(self):
        out = []
        for f in sorted((self.place / "calls").glob("*.json"), reverse=True)[:14]:
            call = self.call(f.stem) or {}
            out += [{**l, "day": f.stem} for l in call.get("lines", []) if l["state"] == "waiting"]
        return out

    def decide(self, day, id_, go, text=None):
        """A yes sends one line out. A no keeps it here, and nothing outside ever hears there was one."""
        with self.lock:
            call = self.call(day)
            line = next((l for l in (call or {}).get("lines", []) if l["id"] == id_ and l["state"] == "waiting"), None)
            if not line:
                return
            line["state"] = "sent" if go else "kept"
            if go and text:
                line["line"] = re.sub(r"\s+", " ", text).strip()[:200]
            self._keep(call)
        if go:
            self.hand_over([f"- {line['line']}"])

    def hand_over(self, lines):
        """The slot itself. One small text file lands in the inbox."""
        lines = [l for l in lines if l.strip()]
        if not lines:
            return
        self.inbox.mkdir(parents=True, exist_ok=True)
        n = self.now()
        name, k = f"Handoff {n:%Y-%m-%d %H%M}", 2
        while (self.inbox / f"{name}.txt").exists():
            name, k = f"Handoff {n:%Y-%m-%d %H%M} ({k})", k + 1
        fresh = self.inbox / f"{name}.part"
        fresh.write_text("\n".join(lines) + "\n", encoding="utf-8")
        fresh.replace(self.inbox / f"{name}.txt")

    # ---------------------------------------------------------------- the journal, and reading back
    def write(self, text):
        n = self.now()
        self._file(f"journal/{n:%Y-%m-%d %H%M%S}.md").write_text(text.strip() + "\n", encoding="utf-8")
        return bool(HEAVY.search(text))

    def pages(self):
        rows = [{"kind": "call", "name": f.stem, "day": f.stem} for f in (self.place / "entries").glob("*.md")] + [{"kind": "journal", "name": f.stem, "day": f.stem[:10]} for f in (self.place / "journal").glob("*.md")]
        rows += [{"kind": "self-authoring", "name": f.stem, "day": dt.datetime.fromtimestamp(f.stat().st_mtime).date().isoformat()} for f in (self.place / "self-authoring").glob("*.*") if f.suffix.lower() in (".md", ".txt")]
        return sorted(rows, key=lambda r: (r["day"], r["name"]), reverse=True)

    def page(self, kind, name):
        folder = {"call": "entries", "journal": "journal", "self-authoring": "self-authoring"}.get(kind)
        for f in (self.place / folder).iterdir() if folder else ():
            if f.stem == name and f.suffix.lower() in (".md", ".txt"):
                return f.read_text(encoding="utf-8", errors="replace")
        return None
