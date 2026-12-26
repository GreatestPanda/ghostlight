"""The lift: what the home AI does with every document.

One document at a time, for as long as it takes. The AI reads all of it, gives it context, sums it up and
links it in. Then plain code checks every name, date, amount and quote against the document itself.
What can't be found there is asked about once more, and after that it goes on the questions list.
"""
import datetime as dt
import json
import re
from pathlib import Path

from . import history, notes as notes_file, readers
from .check import Page, even
from .home_ai import Off
from .life import taking_turns
from .notes import link, safe_name, unlink

HERE = Path(__file__).parent / "instructions"
SECTION = 14000                       # letters read at one go; longer documents are read in sections
GENERIC = set("""customer client patient account holder owner tenant you your recipient sender user member person people company office department
team staff support service bank store shop the insured policyholder taxpayer employee employer applicant buyer seller doctor provider none unknown n/a""".split())

_text = {"type": "string"}
_named = lambda *more: {"type": "array", "items": {"type": "object", "properties": {k: _text for k in ("name", *more, "quote")}, "required": ["name", *more, "quote"]}}
FORM = {
    "type": "object",
    "properties": {
        "what": _text, "sure": {"type": "string", "enum": ["yes", "probably", "no"]},
        "area": {"type": "string", "enum": ["personal", "business", "both", "unclear"]},
        "when": _text,
        "who": _named("part"), "where": _named(), "things": _named(), "projects": _named(),
        "matter": {"type": "object", "properties": {"name": _text, "standing": _text, "quote": _text}, "required": ["name", "standing", "quote"]},
        "amounts": {"type": "array", "items": {"type": "object", "properties": {"label": _text, "amount": {"type": "number"}, "quote": _text}, "required": ["label", "amount", "quote"]}},
        "dates": {"type": "array", "items": {"type": "object", "properties": {"label": _text, "date": _text, "due": {"type": "boolean"}, "quote": _text}, "required": ["label", "date", "due", "quote"]}},
        "summary": {"type": "array", "items": {"type": "object", "properties": {"sentence": _text, "quote": _text}, "required": ["sentence", "quote"]}},
        "one_line": _text,
        "serious": {"type": "string", "enum": ["no", "legal", "medical", "money"]},
        "unsure": {"type": "array", "items": _text},
    },
    "required": ["what", "sure", "area", "when", "who", "where", "things", "projects", "matter", "amounts", "dates", "summary", "one_line", "serious", "unsure"],
}
CHECKS = {"type": "object", "properties": {"checks": {"type": "array", "items": {"type": "object", "properties": {"n": {"type": "integer"}, "shown": {"type": "boolean"}, "why": _text}, "required": ["n", "shown", "why"]}}}, "required": ["checks"]}
CONTEXT = {"type": "object", "properties": {"context": _text}, "required": ["context"]}
PHOTO = {"type": "object", "properties": {"what": _text, "things": {"type": "array", "items": _text}, "summary": _text, "one_line": _text}, "required": ["what", "things", "summary", "one_line"]}


def instructions(name):
    return (HERE / f"{name}.txt").read_text(encoding="utf-8")


def long_date(iso):
    d = dt.date.fromisoformat(iso[:10])
    return f"{d:%B} {d.day}, {d.year}"


def money(x):
    return f"${x:,.2f}"


class Lift:
    def __init__(self, house):
        self.house, self.life, self.ledger, self.ai = house, house.life, house.ledger, house.ai
        self.filing, self.notes, self.index = house.filing, house.notes, house.index

    # ---------------------------------------------------------------- the line
    def waiting(self):
        """How many papers are in line. Recordings that nothing here can hear yet are counted apart."""
        return (self.ledger.value("SELECT count(DISTINCT doc) FROM queue WHERE state IN ('waiting','working')") or 0) - self.unheard()

    def unheard(self):
        return 0 if readers.ears(self.life) else self.ledger.value("SELECT count(DISTINCT doc) FROM queue WHERE state='waiting' AND job='listen'") or 0

    def next_job(self, older=True, hearing=False):
        """The next job in line. A recording waits by itself until something here can hear it, so it never holds up the papers behind it."""
        want = "q.state='waiting' AND (q.not_before IS NULL OR q.not_before<=?) AND (q.job='listen' OR NOT EXISTS(SELECT 1 FROM queue l WHERE l.doc=q.doc AND l.job='listen' AND l.state='waiting'))"
        want += ("" if older else " AND q.rank<50") + (" AND q.job='listen'" if hearing else "") + ("" if readers.ears(self.life) else " AND q.job<>'listen'")
        return self.ledger.one(f"SELECT q.* FROM queue q WHERE {want} ORDER BY q.rank, q.id LIMIT 1", self.life.now().isoformat())

    def step(self, older=True, hearing=False):
        """Do the next job in line. Returns it, or None when there's nothing to do or nobody to do it."""
        job = self.next_job(older, hearing)
        if not job:
            return None
        led = self.ledger
        led.update("queue", job["id"], state="working", tries=job["tries"] + 1)
        try:
            said = {"listen": self.listen, "read again": self.read_again, "card": self.card}[job["job"]](job["doc"])
            led.update("queue", job["id"], state="done", said=(said or "")[:300])
        except Off as e:                                       # the AI is off: nothing is lost, it waits
            led.update("queue", job["id"], state="waiting", tries=job["tries"], said=str(e)[:200])
            return None
        except Exception as e:
            last = job["tries"] + 1 >= 3
            self.house.log(f"{job['job']} for document {job['doc']}: {type(e).__name__}: {e}")
            led.update("queue", job["id"], state="stuck" if last else "waiting", said=f"{type(e).__name__}: {e}"[:300],
                       not_before=(self.life.now() + dt.timedelta(minutes=20)).isoformat())
            if last:
                self.ask(job["doc"], "stuck", "This one couldn't be read. Have a look?", ["I'll sort it out", "Leave it as it is"], {})
        return led.one("SELECT * FROM queue WHERE id=?", job["id"])

    def wake(self):
        """After a restart, whatever was half done goes back in line."""
        self.ledger.run("UPDATE queue SET state='waiting' WHERE state='working'")

    # ---------------------------------------------------------------- hearing and hard reading
    def listen(self, doc):
        d = self.ledger.one("SELECT * FROM documents WHERE id=?", doc)
        got = readers.listen(self.life.abs(d["path"]), self.life)
        if got is None:
            raise Off("Whisper isn't set up yet, so voice notes wait.")
        self.filing.keep_text(doc, got)
        return got.by

    def read_again(self, doc):
        """Handwriting and poor scans: the home AI looks at the page itself."""
        d = self.ledger.one("SELECT * FROM documents WHERE id=?", doc)
        model = self.ai.pick("filing")
        if not model:
            raise Off("No model is installed yet.")
        if not self.ai.can(model, "vision"):
            return "This model can't look at pictures, so the plain reading stands."
        from . import readers
        pages, out = self._pictures(self.life.abs(d["path"])), []
        for i, image in enumerate(pages):
            text = self.ai.ask("filing", instructions("hard_reading"), "Type out the words on this page.", pictures=[image], model=model)
            text = re.sub(r"^```\w*\n?|```$", "", text.strip()).strip()
            if text:
                out.append(f"[page {i + 1}]\n{text}" if len(pages) > 1 else text)
        text = "\n\n".join(out)
        before = self.filing.text_of(doc)
        unread = text.count("[?]")
        if len(re.findall(r"\w{2,}", text)) > max(5, len(re.findall(r"\w{2,}", before)) * 0.6):
            sure = max(0.4, 0.9 - 0.05 * unread)
            self.filing.keep_text(doc, readers.Read(text, model, sure, len(pages)))
            return "read by the home AI"
        return "the plain reading stands"

    @staticmethod
    def _pictures(path, longest=1600):
        import io
        from . import readers
        images = []
        if path.suffix.lower() == ".pdf":
            import pypdfium2
            pdf = pypdfium2.PdfDocument(str(path))
            try:
                images = [pdf[i].render(scale=200 / 72).to_pil() for i in range(len(pdf))]
            finally:
                pdf.close()
        else:
            images = [readers.open_picture(path)[0]]
        out = []
        for im in images:
            im = im.convert("RGB")
            im.thumbnail((longest, longest))
            b = io.BytesIO()
            im.save(b, "JPEG", quality=88)
            out.append(b.getvalue())
        return out

    # ---------------------------------------------------------------- one card
    def card(self, doc):
        d = self.ledger.one("SELECT * FROM documents WHERE id=?", doc)
        text = self.filing.text_of(doc)
        model = self.ai.pick("filing")
        if not model:
            raise Off("No model is installed yet.")
        if len(re.findall(r"\w{2,}", text)) < 4:
            got, bad = self._photo(d, model), []
            if got is None:
                return "nothing in it to read"
        else:
            about = dt.date.fromisoformat(d["made_on"] or d["when_date"] or d["filed"][:10])
            page = Page(text, f"{d['original_name']}\n{d['sender'] or ''}", loose=(d["text_quality"] or 1) < 0.9)
            got, bad = self._read(d, text, page, about, model)
        self._corrected(d, got)
        threads, before = self._keep(d, got, bad, model)
        context = self._fits(doc, model) if not got.get("seen") else ""
        if context:
            self._add_context(doc, got, threads, f"{before} {context}".strip())
        return got["one_line"]

    def _photo(self, d, model):
        if d["kind"] != "picture" or not self.ai.can(model, "vision"):
            return None
        said = self.ai.ask("filing", instructions("picture"), "Describe this photo.", shape=PHOTO, pictures=self._pictures(self.life.abs(d["path"]), 1024)[:1], model=model)
        tidy = lambda t, n: re.sub(r"\s+", " ", str(t or "")).strip()[:n]
        return {"what": tidy(said.get("what"), 60) or "photo", "sure": "yes", "area": "personal" if d["area"] == "unsorted" else d["area"], "when": d["made_on"] or d["when_date"],
                "who": [], "where": [], "things": [{"name": tidy(t, 60), "quote": ""} for t in said.get("things", [])[:4] if tidy(t, 60)], "projects": [], "matter": None,
                "amounts": [], "dates": [], "summary": [{"sentence": tidy(said.get("summary"), 400), "quote": ""}], "one_line": tidy(said.get("one_line"), 110) or "A photo",
                "serious": "", "unsure": [], "seen": True}

    def _hints(self, d, text):
        """Names already on file that this document seems to mention, and what a person has corrected before."""
        words, lines = set(even(text).split()), []
        for kind, say in (("who", "People and companies"), ("where", "Places"), ("thing", "Things")):
            names = [r["name"] for r in self.ledger.all("SELECT name FROM pages WHERE kind=?", kind) if set(even(r["name"]).split()) <= words]
            if names:
                lines.append(f"{say} already on file, to be written exactly like this: {'; '.join(names[:25])}")
        projects = [r["name"] for r in self.ledger.all("SELECT name FROM pages WHERE kind='project' ORDER BY name")]
        lines.append("Known projects: " + ("; ".join(projects[:40]) if projects else "none yet"))
        fixes = [f"- {r['match'] + ': ' if r['reach'] == 'everywhere' and r['match'] else ''}{r['field'] + ' is ' if r['reach'] != 'everywhere' else ''}{r['value']} {r['note']}".strip()
                 for r in self.filing.corrections_for(d["fingerprint"], d["sender"])]
        if fixes:
            lines.append("The person has corrected these before, so they are right:\n" + "\n".join(fixes[-30:]))
        return "\n".join(lines)

    def _read(self, d, text, page, about, model):
        hints = self._hints(d, text)
        head = f"File name: {d['original_name']}\nArrived: {d['arrived'][:10]}\n" + (f"Sent by: {d['sender']}\n" if d["sender"] else "") + hints
        sections = self._sections(text)
        good, bad = None, []
        for i, part in enumerate(sections, 1):
            which = f"\nThis is section {i} of {len(sections)} of a long document." if len(sections) > 1 else ""
            ask = lambda extra="": self.ai.ask("filing", instructions("filing"), f"{head}{which}{extra}\n\nThe document starts below this line and ends at the last line of dashes.\n-----\n{part}\n-----", shape=FORM, model=model)
            first, wrong = self._sift(ask(), page, about, d)
            if wrong:                                          # one more try, told exactly what didn't match
                again, still = self._sift(ask("\n\nA first try had these mistakes. Fix each one, or leave it out:\n" + "\n".join(f"- {w}" for w in wrong[:14])), page, about, d)
                first, wrong = self._both(again, first), [w for w in still if w in wrong or len(still) < 4]
            good = first if good is None else self._join(good, first)
            bad += wrong
        if len(sections) > 1:
            good["summary"] = self._shorten(good["summary"], model)
        if self.life.get("home_ai", "check_twice") and good["summary"]:
            good["summary"], doubts = self._second_look(sections, good["summary"], model)
            bad += doubts
        if not good["summary"]:
            who = next((w["name"] for w in good["who"]), "")
            good["summary"] = [{"sentence": f"{good['what'][:1].upper()}{good['what'][1:]}{f' from {who}' if who else ''}.", "quote": ""}]
        if not good["one_line"]:
            good["one_line"] = good["summary"][0]["sentence"].rstrip(".")[:110]
        return good, bad

    @staticmethod
    def _sections(text):
        if len(text) <= SECTION * 1.25:
            return [text]
        out = []
        while text:
            if len(text) <= SECTION * 1.25:
                out.append(text)
                break
            cut = max(text.rfind("\n[page ", SECTION // 2, SECTION), text.rfind("\n\n", SECTION // 2, SECTION))
            cut = cut if cut > 0 else max(text.rfind(" ", 0, SECTION), SECTION // 2)
            out.append(text[:cut])
            text = text[cut:].lstrip()
        return out

    # ---------------------------------------------------------------- plain code checks the form
    def _sift(self, form, page, about, d):
        """Keep what the document shows. Returns (what's good, what wasn't found)."""
        line = lambda v, n=200: re.sub(r"\s+", " ", str(v or "")).strip()[:n]
        good = {"what": line(form.get("what"), 60).lower().rstrip(".") or "document", "sure": form.get("sure", "no"), "area": form.get("area", "unclear"),
                "who": [], "where": [], "things": [], "projects": [], "matter": None, "amounts": [], "dates": [], "summary": [],
                "one_line": line(form.get("one_line"), 110).rstrip("."), "serious": {"no": ""}.get(form.get("serious"), form.get("serious") or ""), "unsure": [line(u, 160) for u in (form.get("unsure") or [])[:3] if line(u)]}
        bad = []
        when = line(form.get("when"), 10)
        soon = (self.life.today() + dt.timedelta(days=370)).isoformat()
        if when and page.has_date(when, about) and when <= soon:
            good["when"] = when
        else:
            good["when"] = ""
            if when and when != d["when_date"]:
                bad.append(f"The date {when} isn't in the document.")
        for key in ("who", "where", "things"):
            for item in form.get(key) or []:
                name = line(item.get("name"), 80).strip(" .,;:")
                if not name or all(w in GENERIC for w in even(name).split()):
                    continue
                if page.has_name(name):
                    if name.lower() not in [g["name"].lower() for g in good[key]]:
                        good[key].append({"name": name, "part": line(item.get("part"), 40).lower(), "quote": line(item.get("quote"))})
                else:
                    bad.append(f"\"{name}\" isn't in the document.")
        known = {r["name"].lower(): r["name"] for r in self.ledger.all("SELECT name FROM pages WHERE kind='project'")}
        for item in form.get("projects") or []:
            name = line(item.get("name"), 80)
            if name.lower() in known and (page.has_quote(item.get("quote")) or page.has_name(name)):
                good["projects"].append({"name": known[name.lower()], "quote": line(item.get("quote"))})
        m = form.get("matter") or {}
        if line(m.get("name")) and page.has_quote(m.get("quote")):
            good["matter"] = {"name": line(m["name"], 80), "standing": "" if page.not_here(line(m.get("standing"))) else line(m.get("standing")), "quote": line(m.get("quote"))}
        for item in form.get("amounts") or []:
            if page.has_amount(item.get("amount")):
                a = {"label": line(item.get("label"), 60) or "amount", "amount": round(float(item["amount"]), 2), "quote": line(item.get("quote")) if page.has_quote(item.get("quote")) else ""}
                if a["amount"] and (a["label"].lower(), a["amount"]) not in [(g["label"].lower(), g["amount"]) for g in good["amounts"]]:
                    good["amounts"].append(a)
            elif item.get("amount"):
                bad.append(f"The amount {item.get('amount')} for \"{line(item.get('label'), 40)}\" isn't in the document.")
        for item in form.get("dates") or []:
            date = line(item.get("date"), 10)
            if page.has_date(date, about):
                x = {"label": line(item.get("label"), 60) or "date", "date": date, "due": bool(item.get("due")), "quote": line(item.get("quote")) if page.has_quote(item.get("quote")) else ""}
                if (x["label"].lower(), date) not in [(g["label"].lower(), g["date"]) for g in good["dates"]]:
                    good["dates"].append(x)
            elif date:
                bad.append(f"The date {date} for \"{line(item.get('label'), 40)}\" isn't in the document.")
        for item in form.get("summary") or []:
            said, quote = line(item.get("sentence"), 300), line(item.get("quote"), 200)
            if not said:
                continue
            missing = page.not_here(said, allow=known.values())
            if missing:
                bad.append(f"The sentence \"{said}\" says {', '.join(missing[:4])}, which isn't in the document.")
            elif not page.has_quote(quote):
                bad.append(f"The quote \"{quote[:80]}\" isn't in the document word for word.")
            else:
                good["summary"].append({"sentence": said if said[-1] in ".!?" else said + ".", "quote": quote})
        if good["one_line"] and page.not_here(good["one_line"], allow=known.values()):
            good["one_line"] = ""
        return good, bad

    @staticmethod
    def _both(new, old):
        """Second try first. Anything good from the first try that the second one left out is kept."""
        for key, tell in (("who", lambda x: x["name"].lower()), ("where", lambda x: x["name"].lower()), ("things", lambda x: x["name"].lower()), ("projects", lambda x: x["name"].lower()),
                          ("amounts", lambda x: x["amount"]), ("dates", lambda x: x["date"])):
            have = {tell(x) for x in new[key]}
            new[key] += [x for x in old[key] if tell(x) not in have]
        if len(new["summary"]) < len(old["summary"]):
            new["summary"] = old["summary"]
        for key in ("when", "one_line", "matter"):
            new[key] = new[key] or old[key]
        return new

    @classmethod
    def _join(cls, a, b):
        """Two sections of one long document."""
        said = a["summary"] + b["summary"]
        first = {k: a[k] for k in ("what", "sure", "area", "when", "one_line", "serious", "unsure")}
        out = cls._both(a, b)
        out.update(first)
        out["when"], out["serious"] = a["when"] or b["when"], a["serious"] or b["serious"]
        if a["area"] == "unclear":
            out["area"] = b["area"]
        out["summary"] = said
        return out

    def _shorten(self, summary, model):
        """A long document's sentences, cut down to the ones worth the most. They're picked, not rewritten."""
        if len(summary) <= 6:
            return summary
        shape = {"type": "object", "properties": {"keep": {"type": "array", "items": {"type": "integer"}}}, "required": ["keep"]}
        said = self.ai.ask("filing", "You get numbered sentences about one long document. Pick the five or six that matter most to its owner, in order. Answer with their numbers only.",
                           "\n".join(f"{i}. {s['sentence']}" for i, s in enumerate(summary, 1)), shape=shape, model=model)
        keep = [i for i in said.get("keep", []) if isinstance(i, int) and 1 <= i <= len(summary)][:7]
        return [summary[i - 1] for i in dict.fromkeys(keep)] or summary[:6]

    def _second_look(self, sections, summary, model):
        """A second reading that only looks for mistakes."""
        kept, doubts = [], []
        text = sections[0] if len(sections) == 1 else None
        for batch in ([summary] if text else [[s] for s in summary]):
            part = text or next((t for t in sections if Page(t).has_quote(batch[0]["quote"])), sections[0])
            said = self.ai.ask("filing", instructions("second_look"), f"Document:\n-----\n{part}\n-----\n\nSentences:\n" + "\n".join(f"{i}. {s['sentence']}" for i, s in enumerate(batch, 1)), shape=CHECKS, model=model)
            no = {c.get("n"): c.get("why", "") for c in said.get("checks", []) if c.get("shown") is False}
            for i, s in enumerate(batch, 1):
                if i in no:
                    doubts.append(f"\"{s['sentence']}\" didn't hold up on a second look: {str(no[i])[:140]}")
                else:
                    kept.append(s)
        return kept, doubts

    def _corrected(self, d, got):
        """A person's fixes always win."""
        for r in self.filing.corrections_for(d["fingerprint"], d["sender"]):
            if r["reach"] == "everywhere" or not r["value"]:
                continue
            f, v = r["field"], r["value"]
            if f in ("area", "what", "when"):
                got[f] = v
                got["sure"] = "yes" if f == "what" else got["sure"]
            elif f in ("who", "where", "thing", "project"):
                key = {"thing": "things", "project": "projects"}.get(f, f)
                got[key] = [{"name": n.strip(), "part": "", "quote": "", "by": "a person"} for n in v.split(";") if n.strip()]

    # ---------------------------------------------------------------- writing it down
    @taking_turns
    def _keep(self, d, got, bad, model):
        led, now, doc = self.ledger, self.life.now(), d["id"]
        history.save_hand_edits(self.life.notes)
        led.safe_copy(self.life.ledger_dir / "copies", now) if not led.value("SELECT count(*) FROM runs WHERE kind='card' AND started>=?", now.date().isoformat()) else None
        run = led.start_run("card", now, model)
        self.notes.touched.clear()
        area = got["area"] if got["area"] in ("personal", "business", "both") else (d["area"] if d["area"] != "unsorted" else "")
        if area:
            self.filing.settle_area(doc, area)
        for table in ("threads", "facts"):
            led.run(f"DELETE FROM {table} WHERE doc=?", doc)
        led.run("DELETE FROM due WHERE doc=? AND confirmed=0 AND state='open'", doc)
        led.run("UPDATE questions SET state='gone' WHERE doc=? AND state='open'", doc)
        threads = {}
        for kind, key in (("who", "who"), ("where", "where"), ("thing", "things"), ("project", "projects")):
            for item in got[key]:
                name = self.page_for(kind, item["name"], area or "personal", doc)
                if name not in threads.setdefault(kind, []):
                    threads[kind].append(name)
                    led.run("INSERT OR IGNORE INTO threads(doc, kind, name, part, quote, by, run) VALUES(?,?,?,?,?,?,?)", doc, kind, name, item.get("part", ""), item.get("quote", ""), item.get("by", model), run)
        if got["matter"]:
            name = self.page_for("matter", got["matter"]["name"], area or "personal", doc)
            threads["matter"] = [name]
            led.run("INSERT OR IGNORE INTO threads(doc, kind, name, part, quote, by, run) VALUES(?,?,?,?,?,?,?)", doc, "matter", name, got["matter"]["standing"], got["matter"]["quote"], model, run)
        for a in got["amounts"]:
            led.insert("facts", doc=doc, kind="amount", label=a["label"], value=money(a["amount"]), number=a["amount"], quote=a["quote"], area=area or "personal", by=model, run=run)
        for x in got["dates"]:
            led.insert("facts", doc=doc, kind="date", label=x["label"], value=x["date"], quote=x["quote"], area=area or "personal", by=model, run=run)
        when = got["when"] or d["made_on"] or d["when_date"]
        summary = " ".join(s["sentence"] for s in got["summary"])
        led.update("documents", doc, what=got["what"], one_line=got["one_line"], summary=summary, when_date=when, serious=got["serious"], made_by=model, card_on=now.isoformat(), state="carded", checked=0)
        self._due(doc, got, area or "personal", model, run, d)
        soon = self._soon(doc)
        self._questions(d, got, bad, area, soon)
        before = self._before(doc, got["what"], threads, when)
        self.write_card(doc, got, threads, before)
        for kind, names in threads.items():
            for name in names:
                self.write_page(kind, name)
                led.run("UPDATE pages SET stale=1 WHERE kind=? AND name=?", kind, name)
        self.filing.put_in_index(doc)
        led.end_run(run, self.life.now(), got["one_line"])
        change = history.save(self.life.notes, self.notes.touched, f"{got['one_line']} ({model})")
        if change:
            led.set_meta(f"run {run}", {"change": change, "doc": doc})
        return threads, before

    @taking_turns
    def _add_context(self, doc, got, threads, context):
        """How it fits with the older ones takes another question, so it's added once it's known."""
        self.notes.touched.clear()
        self.write_card(doc, got, threads, context)
        history.save(self.life.notes, self.notes.touched, f"Where it fits: {got['one_line']}")

    def _due(self, doc, got, area, model, run, d):
        """Dates when something is due go on the due list, unconfirmed until a person checks them."""
        floor = (self.life.today() - dt.timedelta(days=45)).isoformat()
        owed = [a for a in got["amounts"] if re.search(r"due|owe|balance|total|pay", a["label"], re.I)] or (got["amounts"] if len(got["amounts"]) == 1 else [])
        for x in got["dates"]:
            if not x["due"] or x["date"] < floor:
                continue
            if self.ledger.value("SELECT count(*) FROM due WHERE doc=? AND on_date=?", doc, x["date"]):
                continue
            pays = owed and re.search(r"pay|due|bill|amount|balance", x["label"], re.I)
            what = got["one_line"] if len([q for q in got["dates"] if q["due"]]) == 1 else f"{x['label'][:1].upper()}{x['label'][1:]}: {got['one_line']}"
            what = re.sub(rf"(?:,|:)?\s*(?:\b(?:is |to be )?(?:due|by|on|before)\b\s*)*{re.escape(long_date(x['date']))}\.?$", "", what).strip() or what     # the date has its own column
            self.ledger.insert("due", on_date=x["date"], what=what, amount=owed[0]["amount"] if pays else None, doc=doc, area=area, part="Money" if pays else "Paperwork", by=model, run=run)

    def _soon(self, doc):
        limit = (self.life.today() + dt.timedelta(days=14)).isoformat()
        return bool(self.ledger.value("SELECT count(*) FROM due WHERE doc=? AND state='open' AND on_date<=?", doc, limit))

    def ask(self, doc, kind, text, choices, about, soon=False):
        if self.ledger.value("SELECT count(*) FROM questions WHERE doc IS ? AND kind=? AND text=? AND state='open'", doc, kind, text):
            return
        self.ledger.insert("questions", asked=self.life.now().isoformat(), doc=doc, kind=kind, text=text, choices=json.dumps(choices), about=json.dumps(about), soon=int(soon))

    def _questions(self, d, got, bad, area, soon):
        doc = d["id"]
        if got["sure"] != "yes":
            a = "an" if got["what"][:1] in "aeiou" else "a"
            self.ask(doc, "what", f"Probably {a} {got['what']}. Right?", ["Yes", "No"], {"what": got["what"]}, soon)
        if not area:
            self.ask(doc, "area", "Is this personal, business or both?", ["Personal", "Business", "Both"], {}, soon)
        if bad:
            self.ask(doc, "doubt", f"{len(bad)} thing{'s' if len(bad) > 1 else ''} on this one couldn't be found in the document, so {'they were' if len(bad) > 1 else 'it was'} left out.", ["Fine, leave out", "Read it again"], {"left out": bad[:12]}, soon and any("date" in b.lower() or "amount" in b.lower() for b in bad))
        for q in got["unsure"]:
            if len(q) > 12:
                self.ask(doc, "open", q if q.endswith("?") else q + "?", [], {}, soon)

    # ---------------------------------------------------------------- where it fits
    def related(self, doc, limit=8):
        """Other documents that share a person, thing, project or matter, closest first."""
        return self.ledger.all("""SELECT d.id, d.what, d.one_line, d.summary, d.when_date, d.card, count(*) AS shared, group_concat(DISTINCT t2.name) AS names
            FROM threads t1 JOIN threads t2 ON t2.kind=t1.kind AND t2.name=t1.name AND t2.doc<>t1.doc JOIN documents d ON d.id=t2.doc
            WHERE t1.doc=? AND t1.kind<>'where' AND d.state='carded' GROUP BY d.id ORDER BY shared DESC, abs(julianday(d.when_date)-julianday((SELECT when_date FROM documents WHERE id=?))) LIMIT ?""", doc, doc, limit)

    def _before(self, doc, what, threads, when):
        """The one before this, worked out by plain code: same sender, same kind of thing."""
        for name in threads.get("who", []):
            last = self.ledger.one("""SELECT d.id, d.when_date FROM documents d JOIN threads t ON t.doc=d.id
                WHERE t.kind='who' AND t.name=? AND d.what=? AND d.id<>? AND d.when_date<? ORDER BY d.when_date DESC LIMIT 1""", name, what, doc, when)
            if last:
                f = self.ledger.one("SELECT value, label FROM facts WHERE doc=? AND kind='amount' ORDER BY (label LIKE '%due%' OR label LIKE '%total%') DESC, number DESC LIMIT 1", last["id"])
                return f"The one before, from {name}, was {long_date(last['when_date'])}{', for ' + f['value'] if f else ''}."
        return ""

    def _fits(self, doc, model):
        near = self.related(doc)
        if not near:
            return ""
        d = self.ledger.one("SELECT * FROM documents WHERE id=?", doc)
        say = lambda r: f"[{r['when_date']}] {r['what']}: {r['one_line']}. {r['summary'] or ''}"
        said = self.ai.ask("filing", instructions("context"), f"New card:\n{say(d)}\n\nOlder and related cards:\n" + "\n".join(say(r) for r in near), shape=CONTEXT, model=model)
        text = re.sub(r"\s+", " ", said.get("context", "")).strip()[:500]
        page = Page("\n".join(say(r) for r in [d] + near) + "\n" + "\n".join(r["names"] for r in near))
        keep = [s for s in re.split(r"(?<=[.!?])\s+", text) if s and not page.not_here(s)]
        return " ".join(keep[:3])

    # ---------------------------------------------------------------- pages for people, places, things, projects and matters
    def page_for(self, kind, name, area, doc=None):
        """The one page for this name. New names get a new page, and near matches get asked about."""
        led = self.ledger
        name = safe_name(unlink(name), 80)
        hit = led.value("SELECT name FROM names WHERE kind=? AND other=?", kind, name.lower()) or led.value("SELECT name FROM pages WHERE kind=? AND lower(name)=lower(?)", kind, name)
        if hit:
            return hit
        flat = {even(r["name"]): r["name"] for r in led.all("SELECT name FROM pages WHERE kind=?", kind)}
        if even(name) in flat:
            return flat[even(name)]
        like = self._like(kind, name, flat)
        path = f"{notes_file.FOLDERS[kind]}/{name}.md"
        if led.value("SELECT count(*) FROM pages WHERE lower(name)=lower(?)", name):        # Obsidian finds pages by name, so each name is used once
            name = f"{name} ({kind if kind != 'who' else 'person'})"
            path = f"{notes_file.FOLDERS[kind]}/{name}.md"
        led.run("INSERT OR IGNORE INTO pages(kind, name, path, opened, area) VALUES(?,?,?,?,?)", kind, name, path, self.life.today().isoformat(), area)
        if like and doc:
            self.ask(doc, "same", f"Is “{name}” the same as “{like}”?", ["Yes, the same", "No, different"], {"kind": kind, "new": name, "old": like})
        return name

    def _like(self, kind, name, flat):
        """A name on file that could be the same one: D. Cole and Dana Cole, City Water and City Water & Sewer."""
        mine = [w for w in even(name).split() if w not in ("the", "of", "and", "inc", "llc", "co")]
        if not mine or kind not in ("who", "thing", "matter"):
            return None
        for theirs, full in flat.items():
            other = [w for w in theirs.split() if w not in ("the", "of", "and", "inc", "llc", "co")]
            if not other or self._told_apart(name, full):
                continue
            short, long = sorted((mine, other), key=len)
            if len(short) == 1 and len(long) == 2 and kind == "who" and short[0] == long[0] and len(short[0]) > 2:
                return full
            if len(short) == len(long) == 2 and short[1] == long[1] and (short[0][0] == long[0][0]) and (len(short[0]) == 1 or len(long[0]) == 1):
                return full
            if len(short) >= 2 and set(short) < set(long):
                return full
        return None

    def _told_apart(self, a, b):
        return any(r["field"] == "different" and {r["match"].lower(), r["value"].lower()} == {a.lower(), b.lower()} for r in self.filing.corrections())

    @taking_turns
    def merge(self, kind, new, old):
        """Two names turned out to be one. The old page keeps everything."""
        led = self.ledger
        led.put("names", kind=kind, other=new.lower(), name=old)
        led.run("UPDATE OR IGNORE threads SET name=? WHERE kind=? AND name=?", old, kind, new)
        led.run("DELETE FROM threads WHERE kind=? AND name=?", kind, new)
        if kind == "who":
            led.run("UPDATE ties SET person=? WHERE person=?", old, new)
        page = led.one("SELECT * FROM pages WHERE kind=? AND name=?", kind, new)
        led.run("DELETE FROM pages WHERE kind=? AND name=?", kind, new)
        history.save_hand_edits(self.life.notes)
        self.notes.touched.clear()
        if page:
            file, to = self.life.notes / page["path"], self.life.notes / "set aside" / Path(page["path"]).name
            if file.exists():
                to.parent.mkdir(parents=True, exist_ok=True)
                file.replace(to)
                self.notes.touched.update({page["path"], f"set aside/{to.name}"})
        self.write_page(kind, old)
        for d in led.all("SELECT doc FROM threads WHERE kind=? AND name=?", kind, old):
            self.relink_card(d["doc"])
        history.save(self.life.notes, self.notes.touched, f"{new} is {old}")

    # ---------------------------------------------------------------- the notes themselves
    def card_name(self, d):
        return safe_name(f"{d['when_date']} {d['what']} {d['id']:04d}", 80)

    def write_card(self, doc, got, threads, context):
        d = self.ledger.one("SELECT * FROM documents WHERE id=?", doc)
        rel = f"cards/{self.card_name(d)}.md"
        if d["card"] and d["card"] != rel and (self.life.notes / d["card"]).exists():
            old = self.life.notes / d["card"]
            aside = self.life.notes / "set aside" / old.name
            aside.parent.mkdir(parents=True, exist_ok=True)
            old.replace(aside)
            self.notes.touched.update({d["card"], f"set aside/{aside.name}"})
        links = lambda kind: [link(n) for n in threads.get(kind, [])]
        one = lambda v: v[0] if len(v) == 1 else (v or "")
        top = {"area": d["area"], "when": d["when_date"], "who": one(links("who")), "where": one(links("where")), "thing": one(links("thing")), "project": one(links("project")),
               "original": d["path"], "made_by": d["made_by"], "made_on": d["card_on"][:10], "status": "current", "checked": bool(d["checked"]), "summary": d["one_line"], "paper": d["paper"]}
        if threads.get("matter"):
            top["matter"] = one(links("matter"))
        out = [f"# {d['one_line']}", "", d["summary"], ""]
        if context:
            out += ["## Where it fits", "", context, ""]
        facts = self.ledger.all("SELECT * FROM facts WHERE doc=? ORDER BY kind, id", doc)
        if facts:
            out += ["## Amounts and dates", ""]
            for f in facts:
                value = f["value"] if f["kind"] == "amount" else long_date(f["value"])
                out.append(f"- {f['label'][:1].upper()}{f['label'][1:]}: {value}" + (f" (“{f['quote']}”)" if f["quote"] else ""))
            out.append("")
        proof = [s for s in got["summary"] if s["quote"]]
        if proof:
            out += ["## Where the summary comes from", ""] + [f"- “{s['quote']}”" for s in proof] + [""]
        near = [r for r in self.related(doc, 6) if r["card"]]
        if near:
            out += ["## Related", ""] + [f"- {link(Path(r['card']).stem)}: {r['one_line']}" for r in near] + [""]
        depth = "../" * 2
        out.append(f"The original: [{d['name']}](<{depth}{d['path'].removeprefix('cabinet/')}>)")
        if got.get("seen"):
            out += ["", "This is a photo with no words on it, so there was nothing to check the description against."]
        body = self.notes.read(rel)[1]
        self.notes.write(rel, top, self.notes.put_block(body, "\n".join(out)))
        self.ledger.update("documents", doc, card=rel)

    def relink_card(self, doc):
        """Rewrite the links at the top of a card after a merge or a correction."""
        d = self.ledger.one("SELECT * FROM documents WHERE id=?", doc)
        if not d or not d["card"] or not (self.life.notes / d["card"]).exists():
            return
        top, body = self.notes.read(d["card"])
        for kind in ("who", "where", "thing", "project"):
            names = [link(r["name"]) for r in self.ledger.all("SELECT name FROM threads WHERE doc=? AND kind=? ORDER BY id", doc, kind)]
            top[kind] = names[0] if len(names) == 1 else (names or "")
        top.update(area=d["area"], when=d["when_date"], original=d["path"], checked=bool(d["checked"]), summary=d["one_line"], paper=d["paper"])
        body = re.sub(r"The original: \[[^\]]*\]\(<[^>]*>\)", lambda _: f"The original: [{d['name']}](<../../{d['path'].removeprefix('cabinet/')}>)", body)
        self.notes.write(d["card"], top, body)

    def write_page(self, kind, name):
        """A page's own part: its summary and every card linked to it, newest first."""
        page = self.ledger.one("SELECT * FROM pages WHERE kind=? AND name=?", kind, name)
        if not page:
            return
        cards = self.ledger.all("""SELECT d.id, d.when_date, d.what, d.one_line, d.card, d.area, t.part FROM threads t JOIN documents d ON d.id=t.doc
                                   WHERE t.kind=? AND t.name=? AND d.card IS NOT NULL ORDER BY d.when_date DESC, d.id DESC""", kind, name)
        top, body = self.notes.read(page["path"])
        others = [r["other"] for r in self.ledger.all("SELECT other FROM names WHERE kind=? AND name=?", kind, name)]
        had = top.get("aliases") if isinstance(top.get("aliases"), list) else [top["aliases"]] if top.get("aliases") else []
        aliases = list(dict.fromkeys([a for a in had if a] + [o for o in others if o not in [str(a).lower() for a in had]]))
        areas = {c["area"] for c in cards if c["area"] in ("personal", "business")}
        new = {"kind": notes_file.TITLES[kind].lower(), "area": areas.pop() if len(areas) == 1 else ("both" if areas else page["area"]), "opened": page["opened"]}
        if aliases:
            new["aliases"] = aliases
        if kind == "matter":
            new = {**new, "status": top.get("status") or "open", "next": top.get("next") or ""}
        top = {**{k: v for k, v in top.items() if k not in new}, **new}
        block = []
        said = self.ledger.meta(f"topic {kind} {name}")
        if said:
            block += [said["text"], "", f"*Summed up {said['on']} by {said['by']} from {said['cards']} cards.*", ""]
        if kind == "who":
            ties = self.ledger.all("SELECT * FROM ties WHERE person=? AND state='now' ORDER BY thing", name)
            if ties:
                block += ["## What this tie opens", "", "| Thing | How far it goes | How sure | Last checked |", "| --- | --- | --- | --- |"]
                block += [f"| {t['thing']} | {t['reach']} | {t['sure']} | {t['checked']} |" for t in ties] + [""]
        block += [f"## Linked here ({len(cards)})", ""]
        block += [f"- {c['when_date']}: {link(Path(c['card']).stem + '|' + (c['one_line'] or c['what']).replace('|', ' ').replace(']', ' '))}" for c in cards[:200]] or ["Nothing yet."]
        if not body.strip():
            body = f"# {name}\n"
        self.notes.write(page["path"], top, self.notes.put_block(body, "\n".join(block)))
        file = self.life.notes / page["path"]
        self.index.put(f"page:{kind}:{name}", file.read_text(encoding="utf-8").split("---", 2)[-1], name, kind="page", area=new["area"])

    # ---------------------------------------------------------------- overnight: summaries from the top down
    def sum_up_one(self):
        """The next page or folder whose cards have changed. Returns its name, or None when all are current."""
        led = self.ledger
        for page in led.all("SELECT * FROM pages WHERE stale=1 ORDER BY kind, name"):
            cards = led.all("SELECT d.* FROM threads t JOIN documents d ON d.id=t.doc WHERE t.kind=? AND t.name=? AND d.state='carded' ORDER BY d.when_date", page["kind"], page["name"])
            if len(cards) < 3:                                     # one or two cards already say it all
                led.run("UPDATE pages SET stale=0 WHERE kind=? AND name=?", page["kind"], page["name"])
                continue
            text, model = self._sum_up(page["name"], cards)
            with self.house.busy:
                if text:
                    led.set_meta(f"topic {page['kind']} {page['name']}", {"text": text, "by": model, "on": self.life.today().isoformat(), "cards": len(cards)})
                led.run("UPDATE pages SET stale=0 WHERE kind=? AND name=?", page["kind"], page["name"])
                history.save_hand_edits(self.life.notes)
                self.notes.touched.clear()
                self.write_page(page["kind"], page["name"])
                history.save(self.life.notes, self.notes.touched, f"Summed up {page['name']}")
            return page["name"]
        return self._sum_up_folder()

    def _sum_up_folder(self):
        led = self.ledger
        for f in led.all("SELECT area, substr(path, 1, length(path)-length(name)-1) AS folder, count(*) AS n, max(card_on) AS last FROM documents WHERE state='carded' GROUP BY folder HAVING n>=3"):
            said = led.meta(f"folder {f['folder']}")
            if said and said["last"] == f["last"]:
                continue
            cards = led.all("SELECT * FROM documents WHERE state='carded' AND path LIKE ? ORDER BY when_date", f["folder"] + "/%")
            label = f["folder"].removeprefix("cabinet/raw-archive/").replace("/", " ")
            text, model = self._sum_up(f"the folder {label}", cards)
            with self.house.busy:
                led.set_meta(f"folder {f['folder']}", {"text": text, "last": f["last"], "by": model})
                self.notes.touched.clear()
                rel = f"folders/{safe_name(label)}.md"
                top = {"kind": "folder", "area": f["area"], "original": f["folder"], "made_by": model, "made_on": self.life.today().isoformat(), "status": "current"}
                self.notes.write(rel, top, self.notes.put_block(self.notes.read(rel)[1] or f"# {label}\n", f"{text}\n\n{len(cards)} papers."))
                self.index.put(f"folder:{label}", text, label, kind="page", area=f["area"])
                history.save(self.life.notes, self.notes.touched, f"Summed up {label}")
            return label
        return None

    def _sum_up(self, name, cards):
        lines = [f"[{c['when_date']}] {c['what']}: {c['one_line']}. {c['summary'] or ''}" for c in cards]
        while sum(map(len, lines)) > 30000:                        # a very long list: keep the newest whole, and only one line for the oldest
            cut = max(1, len(lines) // 4)
            lines = [l[:160] for l in lines[:cut]] + lines[cut:] if any(len(l) > 160 for l in lines[:cut]) else lines[cut // 2 + 1:]
        model = self.ai.pick("filing")
        text = self.ai.ask("filing", instructions("topic"), f"Write the summary for {name}.\n\nCards:\n" + "\n".join(lines), model=model, longest=600)
        page = Page("\n".join(lines) + "\n" + name + "\n" + str(len(cards)))
        keep = [s for s in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", text)) if s and not page.not_here(s)]
        return " ".join(keep[:7]), model

    def give_meaning(self, limit=16):
        """Search by meaning: turn passages into numbers the home AI can compare. Returns how many."""
        done = 0
        for index in (self.index, self.house.shelf.index):
            model = self.ai.meaning_model()
            if not model:
                raise Off("The model for search by meaning isn't installed.")
            rows = index.without_meaning(model, limit)
            if rows:
                got = self.ai.meanings([f"{r['title']}\n{r['body']}" for r in rows], model)
                index.put_meanings(model, list(zip([r["id"] for r in rows], got)))
                done += len(rows)
        return done

    # ---------------------------------------------------------------- answers, corrections and undoing
    @taking_turns
    def answer(self, id_, choice, more=""):
        """A person's answer to one question. It changes the card, and it's remembered as a correction."""
        q = self.ledger.one("SELECT * FROM questions WHERE id=? AND state='open'", id_)
        if not q:
            return None
        about, doc, now = json.loads(q["about"] or "{}"), q["doc"], self.life.now()
        d = self.ledger.one("SELECT * FROM documents WHERE id=?", doc) if doc else None
        low, said = choice.lower(), "Noted."
        self.ledger.update("questions", id_, state="answered", answer=(choice + (": " + more if more else "")), answered=now.isoformat())
        if q["kind"] == "area" and low in ("personal", "business", "both"):
            self.correct(doc, "area", low)
            said = f"Filed as {low}."
        elif q["kind"] == "what":
            if low.startswith("yes"):
                same = self.ledger.value("SELECT count(*) FROM documents WHERE what=? AND id<>?", about["what"], doc)
                said = f"Filed with the other {about['what']}s." if same else f"Filed as {'an' if about['what'][:1] in 'aeiou' else 'a'} {about['what']}."
                self.filing.correct("one item", d["fingerprint"][:16], "what", about["what"])
            elif more:
                self.correct(doc, "what", more.strip().lower())
                said = f"Filed as {more.strip().lower()}."
            else:
                said = "It’s on the questions list."
                self.ledger.update("questions", id_, state="open", answer=None, answered=None, soon=0)
        elif q["kind"] == "same":
            if low.startswith("yes"):
                self.merge(about["kind"], about["new"], about["old"])
                said = f"{about['new']} and {about['old']} are one page now."
            else:
                self.filing.correct("everywhere", about["new"], "different", about["old"], "These two are different")
                said = "Kept apart."
        elif q["kind"] == "doubt" and low.startswith("read"):
            self.filing.queue(doc, "card", 18)
            said = "It’s back in line."
        elif q["kind"] == "shelf" and low.startswith("it"):
            self.house.shelf.read_anyway(about["file"])
            said = "It can be searched now."
        elif q["kind"] == "open" and more:
            self.filing.correct("one item", d["fingerprint"][:16] if d else "", "note", more)
        return said

    @taking_turns
    def correct(self, doc, field, value, reach="one item"):
        """A person's fix. It goes on the corrections list first, then on the card."""
        d = self.ledger.one("SELECT * FROM documents WHERE id=?", doc)
        self.filing.correct(reach, d["sender"] if reach == "one sender" else d["fingerprint"][:16], field, value)
        history.save_hand_edits(self.life.notes)
        self.notes.touched.clear()
        touched = set()
        if field == "area":
            self.filing.settle_area(doc, value)
            self.ledger.run("UPDATE questions SET state='gone' WHERE doc=? AND kind='area' AND state='open'", doc)
        elif field in ("what", "one_line"):
            self.ledger.update("documents", doc, **{field: value})
        elif field == "when":
            self.ledger.update("documents", doc, when_date=value)
        elif field == "paper":
            self.ledger.update("documents", doc, paper=value)
        elif field in ("who", "where", "thing", "project"):
            touched = {(field, r["name"]) for r in self.ledger.all("SELECT name FROM threads WHERE doc=? AND kind=?", doc, field)}
            self.ledger.run("DELETE FROM threads WHERE doc=? AND kind=?", doc, field)
            for n in [x.strip() for x in value.split(";") if x.strip()]:
                name = self.page_for(field, n, d["area"])
                self.ledger.run("INSERT OR IGNORE INTO threads(doc, kind, name, part, quote, by) VALUES(?,?,?,?,?,?)", doc, field, name, "", "", "a person")
                touched.add((field, name))
        self.relink_card(doc)
        touched |= {(r["kind"], r["name"]) for r in self.ledger.all("SELECT kind, name FROM threads WHERE doc=?", doc)}
        for kind, name in touched:
            self.write_page(kind, name)
        self.filing.put_in_index(doc)
        history.save(self.life.notes, self.notes.touched, f"Corrected by hand: {field}")

    @taking_turns
    def mark_checked(self, doc, yes=True):
        """A person compared it with the original."""
        self.ledger.update("documents", doc, checked=int(yes), checked_on=self.life.now().isoformat() if yes else None)
        if yes:
            self.ledger.run("UPDATE due SET confirmed=1 WHERE doc=?", doc)
        self.notes.touched.clear()
        self.relink_card(doc)
        history.save(self.life.notes, self.notes.touched, "Checked by hand" if yes else "Check taken back")

    @taking_turns
    def undo(self, doc):
        """Take back what the AI wrote about one document. The original and its text aren't touched."""
        d = self.ledger.one("SELECT * FROM documents WHERE id=?", doc)
        if not d or not d["card"]:
            return False
        names = self.ledger.all("SELECT kind, name FROM threads WHERE doc=?", doc)
        history.save_hand_edits(self.life.notes)
        self.notes.touched.clear()
        card = self.life.notes / d["card"]
        if card.exists():
            aside = self.life.notes / "set aside" / card.name
            aside.parent.mkdir(parents=True, exist_ok=True)
            card.replace(aside)
            self.notes.touched.update({d["card"], f"set aside/{card.name}"})
        for table in ("threads", "facts"):
            self.ledger.run(f"DELETE FROM {table} WHERE doc=?", doc)
        self.ledger.run("DELETE FROM due WHERE doc=? AND confirmed=0", doc)
        self.ledger.run("UPDATE questions SET state='gone' WHERE doc=? AND state='open'", doc)
        self.ledger.update("documents", doc, card=None, what=None, one_line=None, summary=None, made_by=None, card_on=None, state="filed", checked=0)
        for r in names:
            self.write_page(r["kind"], r["name"])
        self.filing.put_in_index(doc)
        history.save(self.life.notes, self.notes.touched, f"Undone: {d['one_line']}")
        return True

    def forget_card(self, rel):
        """A paper that's taken out takes its card with it. The notes' history still has it."""
        aside = self.life.notes / "set aside" / rel.split("/")[-1]
        if aside.exists():
            aside.unlink()
            history.save(self.life.notes, [f"set aside/{aside.name}"], "Taken out")

    def redo_with(self, model=None, sample=None):
        """When a better model comes along: put everything an older one wrote back in line, except what a person has checked."""
        model = model or self.ai.pick("filing")
        rows = self.ledger.all("SELECT id FROM documents WHERE state='carded' AND checked=0 AND made_by<>? ORDER BY id DESC", model)
        for r in rows[:sample]:
            self.filing.queue(r["id"], "card", 60)
        return len(rows[:sample])
