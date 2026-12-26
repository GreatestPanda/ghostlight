"""People, and what each tie opens.

One row for each person and thing: how far it goes, how sure that is, and when it was last checked.
Rows come only from what someone said, offered or did, or from the owner's own guess. Nobody gets
looked up or scored, and this program never contacts anyone.
"""
import datetime as dt
import quopri
import re

from . import history
from .check import even
from .life import taking_turns
from .notes import START

REACH = ("has one", "would share it in person", "would hand it over")
SURE = ("offered", "has happened", "a guess")
THINGS = ("a truck", "a trailer", "a boat", "tools", "a ladder", "a workshop", "a spare room", "a place to camp", "a camera", "car repair", "welding", "plumbing",
          "electrical work", "computer help", "legal know-how", "tax know-how", "medical know-how", "a ride", "a job lead", "a kitchen to cook in")
MATTERS, GIVE = "What matters to them", "Give and take"
_NAME = r"([A-Z][\w'’\-]+(?: [A-Z][\w'’\-]+)?)"
OFFERS = (
    re.compile(rf"\b{_NAME} (?:has )?offered (?:to lend (?:me |us )?|me |us |up )?(?:his|her|their|a|an|the|some)? ?([a-z][\w \-]{{2,40}}?)(?=[.,;!\n]| for | in | on | if | when |$)"),
    re.compile(rf"\b{_NAME} (?:lent|loaned|let me (?:use|borrow)|let us (?:use|borrow)) (?:me |us )?(?:his|her|their|a|an|the|some)? ?([a-z][\w \-]{{2,40}}?)(?=[.,;!\n]| for | in | on | when |$)"),
)


class People:
    def __init__(self, house):
        self.house, self.life, self.ledger, self.notes = house, house.life, house.ledger, house.notes

    def names(self):
        return [r["name"] for r in self.ledger.all("SELECT name FROM pages WHERE kind='who' ORDER BY name")]

    @taking_turns
    def add_person(self, name, area="personal"):
        self.notes.touched.clear()
        name = self.house.lift.page_for("who", name, area)
        self.house.lift.write_page("who", name)
        history.save(self.life.notes, self.notes.touched, f"A page for {name}")
        return name

    # ---------------------------------------------------------------- ties
    @taking_turns
    def add_tie(self, person, thing, reach="has one", sure="a guess", checked=None, note="", source="typed in", state="now"):
        """A change adds a new row and keeps the old one."""
        person, thing = self.add_person(person), re.sub(r"\s+", " ", thing).strip().lower()
        if not thing or reach not in REACH or sure not in SURE:
            return None
        if state == "now":
            self.ledger.run("UPDATE ties SET state='old' WHERE person=? AND thing=? AND state='now'", person, thing)
        elif self.ledger.value("SELECT count(*) FROM ties WHERE person=? AND thing=? AND state IN ('now','suggested')", person, thing):
            return None
        id_ = self.ledger.insert("ties", person=person, thing=thing, reach=reach, sure=sure, checked=checked or self.life.today().isoformat(), note=note, source=source, state=state, added=self.life.now().isoformat())
        self._redraw(person)
        return id_

    @taking_turns
    def settle(self, id_, yes, reach=None, sure=None):
        """A suggested row becomes real only when a person says so."""
        t = self.ledger.one("SELECT * FROM ties WHERE id=? AND state='suggested'", id_)
        if not t:
            return
        if yes:
            self.ledger.run("UPDATE ties SET state='old' WHERE person=? AND thing=? AND state='now'", t["person"], t["thing"])
            self.ledger.update("ties", id_, state="now", reach=reach or t["reach"], sure=sure or t["sure"])
        else:
            self.ledger.update("ties", id_, state="no")
        self._redraw(t["person"])

    @taking_turns
    def end_tie(self, id_):
        t = self.ledger.one("SELECT * FROM ties WHERE id=?", id_)
        if t:
            self.ledger.update("ties", id_, state="old")
            self._redraw(t["person"])

    def _redraw(self, person):
        self.notes.touched.clear()
        self.house.lift.write_page("who", person)
        history.save(self.life.notes, self.notes.touched, f"What {person} would help with")

    def _now(self, t):
        """After a year without news, a row counts as a guess again."""
        old = (self.life.today() - dt.date.fromisoformat(t["checked"][:10])).days > 365
        return {**t, "sure_now": "a guess" if old else t["sure"], "old_news": old}

    def ties(self, person=None, state="now"):
        rows = self.ledger.all("SELECT * FROM ties WHERE state=?" + (" AND person=?" if person else "") + " ORDER BY person, thing", *([state, person] if person else [state]))
        return [self._now(t) for t in rows]

    def who_has(self, words, limit=8):
        """Ties whose thing fits any of these words, the surest and closest first."""
        stems = {w[:5] for w in (even(x) for x in words) if len(w) > 2 for w in w.split() if len(w) > 2}
        hits = [t for t in self.ties() if any(w[:5] in stems or any(w.startswith(s) or s.startswith(w[:4]) for s in stems if len(s) > 3 and len(w) > 3) for w in even(t["thing"]).split())]
        return sorted(hits, key=lambda t: (-REACH.index(t["reach"]) if t["reach"] in REACH else 0, SURE.index(t["sure_now"]) if t["sure_now"] in SURE else 3))[:limit]

    def suggest_from(self, text, source, day=None):
        """An approved line such as 'Sam offered his trailer' becomes a suggested row. The weekly review confirms it."""
        found = []
        for i, rule in enumerate(OFFERS):
            for name, thing in rule.findall(text):
                if name.split()[0].lower() in ("i", "he", "she", "they", "we", "nobody", "someone", "today", "yesterday", "everyone"):
                    continue
                thing = re.sub(r"^(?:to |his |her |their )", "", thing.strip())
                full = next((n for n in self.names() if n.lower().split()[0] == name.lower() and len([x for x in self.names() if x.lower().split()[0] == name.lower()]) == 1), name)
                id_ = self.add_tie(full, thing, "would hand it over" if i else "would share it in person", "has happened" if i else "offered", (day or self.life.today()).isoformat(), source=source, state="suggested")
                if id_:
                    found.append(id_)
        return found

    # ---------------------------------------------------------------- it goes both ways
    def _section(self, body, title):
        m = re.search(rf"(?ms)^## {re.escape(title)}\s*\n(.*?)(?=^## |^<!-- ghostlight|\Z)", body)
        return [l[2:].strip() for l in m[1].split("\n") if l.startswith("- ")] if m else []

    @taking_turns
    def remember(self, person, title, line):
        """A line typed by hand on someone's page: what matters to them, or what went each way."""
        rel = self.ledger.value("SELECT path FROM pages WHERE kind='who' AND name=?", person)
        line = re.sub(r"\s+", " ", line).strip()
        if not rel or not line or title not in (MATTERS, GIVE):
            return False
        history.save_hand_edits(self.life.notes)
        top, body = self.notes.read(rel)
        mine, rest = (body.split(START, 1) + [""])[:2] if START in body else (body, "")
        if re.search(rf"(?m)^## {re.escape(title)}\s*$", mine):
            mine = re.sub(rf"(?ms)(^## {re.escape(title)}\s*\n(?:.*?))(?=\n+## |\s*\Z)", lambda m: m[1].rstrip("\n") + f"\n- {line}", mine, count=1)
        else:
            mine = mine.rstrip("\n") + f"\n\n## {title}\n\n- {line}\n"
        self.notes.touched.clear()
        self.notes.write(rel, top, mine.rstrip("\n") + "\n\n" + (START + rest if rest else ""))
        history.save(self.life.notes, self.notes.touched, f"{title}: {person}")
        return True

    @taking_turns
    def talked(self, person, day=None):
        rel = self.ledger.value("SELECT path FROM pages WHERE kind='who' AND name=?", person)
        if rel:
            top, body = self.notes.read(rel)
            top["last_talked"] = (day or self.life.today()).isoformat()
            self.notes.touched.clear()
            self.notes.write(rel, top, body)
            history.save(self.life.notes, self.notes.touched, f"Talked with {person}")

    def page(self, person):
        p = self.ledger.one("SELECT * FROM pages WHERE kind='who' AND name=?", person)
        if not p:
            return None
        top, body = self.notes.read(p["path"])
        mine = body.split(START, 1)[0]
        cards = self.ledger.all("SELECT d.id, d.when_date, d.what, d.one_line, t.part FROM threads t JOIN documents d ON d.id=t.doc WHERE t.kind='who' AND t.name=? ORDER BY d.when_date DESC LIMIT 30", person)
        said = self.ledger.meta(f"topic who {person}")
        c = self.ledger.one("SELECT phone, email, birthday FROM contacts WHERE name=?", person)
        return {"name": person, "area": p["area"], "opened": p["opened"], "last_talked": top.get("last_talked", ""), "summary": said["text"] if said else "", "matters": self._section(mine, MATTERS), "give": self._section(mine, GIVE),
                "ties": self.ties(person), "suggested": self.ties(person, "suggested"), "cards": cards, "contact": c or {}, "open": self.left_open(person), "path": p["path"]}

    # ---------------------------------------------------------------- who is coming up
    def left_open(self, person):
        out = [f"{r['what']}, {r['on_date']}" for r in self.ledger.all("SELECT DISTINCT u.what, u.on_date FROM due u JOIN threads t ON t.doc=u.doc WHERE t.kind='who' AND t.name=? AND u.state='open' ORDER BY u.on_date LIMIT 3", person)]
        for r in self.ledger.all("""SELECT DISTINCT p.name, p.path FROM threads a JOIN threads b ON b.doc=a.doc AND b.kind='matter' JOIN pages p ON p.kind='matter' AND p.name=b.name
                                    WHERE a.kind='who' AND a.name=?""", person):
            top = self.notes.read(r["path"])[0]
            if top.get("status", "open") == "open":
                out.append(r["name"] + (f": {top['next']}" if top.get("next") else ""))
        return out[:4]

    def coming_up(self, day=None):
        """The people on the calendar that day, what's open with them, and which papers to bring."""
        day = day or self.life.today()
        rows = self.ledger.all("SELECT * FROM events WHERE substr(starts,1,10)=? ORDER BY all_day DESC, starts", day.isoformat())
        known = self.names()
        firsts = {}
        for n in known + [r["name"] for r in self.ledger.all("SELECT name FROM contacts")]:
            firsts.setdefault(n.split()[0].lower(), set()).add(n)
        mails = {r["email"].lower(): r["name"] for r in self.ledger.all("SELECT name, email FROM contacts WHERE email<>''")}
        out = []
        for e in rows:
            said, who = f"{e['title']} {e['people'] or ''}", []
            for n in known:
                if f" {even(n)} " in f" {even(said)} ":
                    who.append(n)
            for m in re.findall(r"[\w.+\-]+@[\w.\-]+", e["people"] or ""):
                if mails.get(m.lower()) and mails[m.lower()] not in who:
                    who.append(mails[m.lower()])
            for w in re.findall(r"\b[A-Z][a-z]+\b", e["title"] or ""):
                match = firsts.get(w.lower(), set())
                if len(match) == 1 and not any(w.lower() in x.lower().split() for x in who):
                    who.append(next(iter(match)))
            at = "" if e["all_day"] else e["starts"][11:16]
            for n in who or [""]:
                papers = self.ledger.all("""SELECT DISTINCT d.id, d.one_line, d.what, d.when_date FROM threads t JOIN documents d ON d.id=t.doc LEFT JOIN due u ON u.doc=d.id AND u.state='open'
                    WHERE t.kind='who' AND t.name=? AND (u.id IS NOT NULL OR d.when_date>=?) ORDER BY (u.id IS NOT NULL) DESC, d.when_date DESC LIMIT 3""", n, (day - dt.timedelta(days=60)).isoformat()) if n else []
                page = self.notes.read(self.ledger.value("SELECT path FROM pages WHERE kind='who' AND name=?", n) or "none")[1] if n in known else ""
                out.append({"name": n, "event": e["title"], "at": at, "place": e["place"] or "", "open": self.left_open(n) if n else [], "papers": papers, "give": self._section(page.split(START, 1)[0], GIVE)[-2:]})
        return out

    # ---------------------------------------------------------------- the phone's contacts
    def take_contacts(self, path):
        """Read a contacts file (.vcf). It gives names to pick from. It doesn't open a page for each."""
        raw = path.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
        raw = re.sub(r"\n[ \t]", "", raw)
        n = 0
        for card in re.findall(r"BEGIN:VCARD(.*?)END:VCARD", raw, re.S | re.I):
            got = {}
            for line in card.replace("=\n", "").split("\n"):
                m = re.match(r"(?:item\d+\.)?([A-Za-z\-]+)((?:;[^:]*)?):(.*)$", line.strip())
                if m:
                    value = quopri.decodestring(m[3].encode()).decode("utf-8", "replace") if "QUOTED-PRINTABLE" in m[2].upper() else m[3]
                    got.setdefault(m[1].upper(), re.sub(r"\\([,;\\])", r"\1", value).strip())
            name = got.get("FN") or " ".join(x for x in reversed(got.get("N", "").split(";")[:2]) if x)
            if name:
                b = re.sub(r"\D", "", got.get("BDAY", ""))
                self.ledger.put("contacts", name=re.sub(r"\s+", " ", name), phone=got.get("TEL", "").replace("tel:", ""), email=got.get("EMAIL", ""), birthday=f"{b[:4]}-{b[4:6]}-{b[6:8]}" if len(b) == 8 else "", source=path.name, added=self.life.now().isoformat())
                n += 1
        return n
