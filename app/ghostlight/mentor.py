"""The mentor: goals, contracts and one review a week.

Plain code works out what happened. The home AI only puts it into words, and every number and name in
those words has to be in the facts. With the AI off, the review still comes, as facts alone.
"""
import datetime as dt
import json
import re

from . import history
from .check import Page
from .home_ai import Off, Refused
from .life import clock_time, taking_turns
from .lift import instructions, long_date
from .notes import safe_name

DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
GOAL_ORDER = ("kind", "area", "goal", "why", "by", "measure", "start", "target", "unit", "main", "state", "next", "part", "opened")
CONTRACT = (("goal", "What is this for?"), ("why", "Why does it matter? One line from an answer you gave when you had time to think."), ("rule", "If this happens, then that is done."),
            ("system_may", "What Ghostlight may do about it."), ("after_three_misses", "What happens after three misses."), ("witness", "Someone who agreed to hear about misses, or nobody."),
            ("system_may_never", "What it may never do."), ("pause_if", "When it pauses on its own."), ("ends", "The day it ends."))
NEVER = "Touch sleep, food, medical care or safety. Send messages. Move money."
CARDS = "jobs/Low battery.md"
STATES = ("in tune", "getting there", "out of tune")


def number(x):
    return f"{x:,.0f}" if abs(x - round(x)) < 0.005 else f"{x:,.1f}" if abs(x * 10 - round(x * 10)) < 0.05 else f"{x:,.2f}"


class Mentor:
    def __init__(self, house):
        self.house, self.life, self.ledger, self.notes = house, house.life, house.ledger, house.notes

    def _save(self, message):
        history.save(self.life.notes, self.notes.touched, message)
        self.notes.touched.clear()

    # ---------------------------------------------------------------- goals
    def goals(self, state="active"):
        out = []
        for rel in self.notes.files("goals"):
            top, _ = self.notes.read(rel)
            if top.get("kind") == "goal" and (state is None or top.get("state", "active") == state):
                out.append(self._measure({**top, "name": rel[6:-3], "path": rel}))
        return sorted(out, key=lambda g: (not g.get("main") is True, str(g.get("by") or "9999")))

    def goal(self, name):
        return next((g for g in self.goals(None) if g["name"] == name), None)

    @taking_turns
    def add_goal(self, name, goal="", why="", by="", measure="typed in", start=0, target=1, unit="", part="Work", next="", main=False, area="personal"):
        """Written as if it has already happened, with a date and a reason."""
        name = safe_name(name, 70)
        rel = f"goals/{name}.md"
        self.notes.touched.clear()
        if main or not self.goals():
            for g in self.goals(None):
                if g.get("main") is True:
                    self._set(g["path"], main=False)
            main = True
        top = dict(kind="goal", area=area, goal=goal or name, why=why, by=by, measure=measure, start=start, target=target, unit=unit, main=bool(main), state="active", next=next, part=part, opened=self.life.today().isoformat())
        self.notes.write(rel, top, self.notes.read(rel)[1] or f"# {name}\n\n## Why\n\n{why or 'Not written yet.'}\n")
        self._save(f"A goal: {name}")
        return name

    def _set(self, rel, **more):
        top, body = self.notes.read(rel)
        top.update(more)
        self.notes.write(rel, top, body)

    @taking_turns
    def change_goal(self, name, **more):
        """Keep, change, pause or drop. Opting out is always allowed."""
        g = self.goal(name)
        if not g:
            return
        self.notes.touched.clear()
        if more.get("main"):
            for other in self.goals(None):
                if other.get("main") is True and other["name"] != name:
                    self._set(other["path"], main=False)
        self._set(g["path"], **{k: v for k, v in more.items() if k in GOAL_ORDER})
        self._save(f"Changed the goal {name}")
        if more.get("state") == "done":
            self.house.jobs.did(g.get("part") or "Work", str(g.get("goal") or name), "goal", f"goal {name}")

    def log_goal(self, name, value, note="", day=None):
        self.ledger.insert("goal_log", goal=name, day=(day or self.life.today()).isoformat(), value=float(value), note=note)

    def _measure(self, g):
        """Where a goal stands, from the ledger."""
        led, num = self.ledger, lambda v, d=0.0: float(re.sub(r"[^\d.\-]", "", str(v)) or d)
        opened, m = str(g.get("opened") or self.life.today().isoformat())[:10], str(g.get("measure") or "typed in")
        start, target = num(g.get("start")), num(g.get("target"), 1)
        if m == "miles run":
            now = start + (led.value("SELECT coalesce(sum(miles),0) FROM runs_logged WHERE day>=?", opened) or 0)
        elif m == "workouts":
            now = start + (led.value("SELECT count(DISTINCT day) FROM workouts WHERE day>=?", opened) or 0)
        elif m == "pages read":
            now = start + (led.value("SELECT coalesce(sum(pages),0) FROM pages_read WHERE day>=?", opened) or 0)
        elif m.startswith("pages of "):
            now = start + (led.value("SELECT coalesce(sum(pages),0) FROM pages_read WHERE day>=? AND lower(book)=lower(?)", opened, m[9:]) or 0)
        elif m.startswith("stat "):
            now = led.value("SELECT value FROM readings WHERE stat=? ORDER BY day DESC, id DESC LIMIT 1", m[5:])
            now = start if now is None else now
        else:
            now = start + (led.value("SELECT coalesce(sum(value),0) FROM goal_log WHERE goal=?", g["name"]) or 0)
        span = target - start
        share = max(0.0, min(1.0, (now - start) / span)) if span else 0.0
        out = {**g, "now": round(now, 2), "from": start, "to": target, "share": round(share, 3)}
        try:
            by, on = dt.date.fromisoformat(str(g.get("by"))[:10]), dt.date.fromisoformat(opened)
            total, gone, left = (by - on).days, (self.life.today() - on).days, (by - self.life.today()).days
            should = start + span * min(1, max(0, gone / total)) if total > 0 else target
            out.update(days_left=left, should=round(should, 2), behind=round((should - now) * (1 if span >= 0 else -1), 2))
        except ValueError:
            out.update(days_left=None, should=None, behind=0)
        out["course"] = self.course(out)
        return out

    @staticmethod
    def course(g):
        """How far off, and what would close the gap. Never a grade."""
        unit = f" {g.get('unit')}" if g.get("unit") else ""
        left = abs(g["to"] - g["now"])
        if g["share"] >= 1:
            return "Reached."
        if g.get("days_left") is None:
            return f"{number(left)}{unit} to go."
        if g["days_left"] < 0:
            return f"The date has passed with {number(left)}{unit} to go. Pick a new date or a smaller target."
        weeks = max(1, g["days_left"] / 7)
        if g["behind"] <= abs(g["to"] - g["from"]) * 0.02:
            return f"On course. {number(left)}{unit} to go."
        return f"{number(g['behind'])}{unit} behind the date. {number(left / weeks)}{unit} a week gets there."

    # ---------------------------------------------------------------- low-battery cards
    def cards(self):
        """If this, then that. Written on a clear-headed day, for the other kind."""
        text = (self.life.notes / CARDS).read_text(encoding="utf-8") if (self.life.notes / CARDS).exists() else ""
        return [l[2:].strip() for l in text.split("\n") if l.startswith("- ")]

    @taking_turns
    def add_card(self, line):
        line = re.sub(r"\s+", " ", line).strip()
        if not line or line in self.cards():
            return
        text = (self.life.notes / CARDS).read_text(encoding="utf-8") if (self.life.notes / CARDS).exists() else "# Low battery\n\nIf this, then that. Written on a clear-headed day.\n\n"
        self.notes.touched.clear()
        self.notes.write_text(CARDS, text.rstrip("\n") + ("\n\n" if not text.rstrip().split("\n")[-1].startswith("- ") else "\n") + f"- {line}\n")
        self._save("A low-battery card")

    def set_thread(self, text, day=None):
        """What was in progress and what comes next. It comes back on a low day."""
        self.ledger.set_meta("thread", {"text": re.sub(r"\s+", " ", text).strip()[:400], "day": (day or self.life.today()).isoformat()})

    def low_card(self):
        thread = self.ledger.meta("thread")
        return {"cards": self.cards()[:3], "thread": thread["text"] if thread else "", "thread_day": thread["day"] if thread else ""}

    # ---------------------------------------------------------------- contracts
    def contracts(self):
        out = []
        for rel in self.notes.files("contracts"):
            top, _ = self.notes.read(rel)
            if top.get("kind") == "contract":
                name = re.sub(r" v\d+$", "", rel[10:-3])
                misses = self.ledger.value("SELECT count(*) FROM contract_days WHERE contract=? AND kept=0 AND day>=?", name, str(top.get("submitted") or "9999")) or 0
                kept = self.ledger.value("SELECT count(*) FROM contract_days WHERE contract=? AND kept=1 AND day>=?", name, str(top.get("submitted") or "9999")) or 0
                out.append({**top, "name": name, "path": rel, "misses": misses, "kept": kept, "today": self.ledger.value("SELECT kept FROM contract_days WHERE contract=? AND day=?", name, self.life.today().isoformat())})
        return out

    def in_force(self):
        """The signed one, if there is one. A signed contract past its end date has expired."""
        today = self.life.today().isoformat()
        for c in self.contracts():
            if c.get("state") in ("signed", "paused") and str(c.get("ends")) >= today:
                return c
        return None

    @taking_turns
    def draft(self, name, **lines):
        """Only a draft until every line is filled in, signed and submitted."""
        name = safe_name(name, 60)
        have = [c for c in self.contracts() if c["name"] == name]
        open_one = next((c for c in have if c.get("state") == "draft"), None)
        version = int(open_one["version"]) if open_one else max([int(c.get("version") or 1) for c in have], default=0) + 1
        rel = f"contracts/{name} v{version}.md"
        top, body = self.notes.read(rel)
        old = next((c for c in reversed(have) if c.get("state") != "draft"), {})
        base = {"kind": "contract", **{k: old.get(k, "") for k, _ in CONTRACT}, "system_may_never": old.get("system_may_never") or NEVER, "witness": old.get("witness") or "nobody", "version": version, "signed": "", "submitted": "", "state": "draft"}
        self.notes.touched.clear()
        self.notes.write(rel, {**base, **top, **{k: re.sub(r"\s+", " ", str(v)).strip() for k, v in lines.items() if k in dict(CONTRACT)}}, body or f"# {name}\n\nVersion {version}.\n")
        self._save(f"A draft of the contract {name}")
        return name

    def missing(self, name):
        c = next((c for c in self.contracts() if c["name"] == name and c.get("state") == "draft"), None)
        return [ask for key, ask in CONTRACT if not str(c.get(key) or "").strip()] if c else ["There’s no draft by that name."]

    @taking_turns
    def submit(self, name, signature):
        """Signing gives it its powers and starts the clock. The signed copy is never edited. Returns why not, or nothing."""
        c = next((c for c in self.contracts() if c["name"] == name and c.get("state") == "draft"), None)
        today = self.life.today()
        if not c:
            return "There’s no draft by that name."
        if self.missing(name):
            return "Some lines are still empty."
        if not str(signature).strip():
            return "It isn’t signed yet."
        if self.house.jobs.is_low(today.isoformat()):
            return "Today is a low day. Sign it on a level one."
        try:
            if dt.date.fromisoformat(str(c["ends"])[:10]) <= today:
                return "Its end date has passed."
        except ValueError:
            return "The end date has to look like 2027-03-31."
        now = self.in_force()
        if now and now["name"] == name and not self.review_is_open():
            return "A change waits for the weekly review."
        if now and now["name"] != name and (today - dt.date.fromisoformat(str(now["submitted"])[:10])).days < 30:
            return f"One at a time. “{now['name']}” has to hold for a month first."
        self.notes.touched.clear()
        for old in self.contracts():
            if old["name"] == name and old.get("state") in ("signed", "paused"):
                self._set(old["path"], state="replaced")
        self._set(c["path"], signed=str(signature).strip(), submitted=today.isoformat(), state="signed")
        self._save(f"Signed: {name}, version {c['version']}")
        return ""

    @taking_turns
    def pause(self, name, reason, back=False):
        """Pausing works on the spot, with the reason written down. Dropping one waits for the review."""
        c = next((c for c in self.contracts() if c["name"] == name and c.get("state") in ("signed", "paused")), None)
        if c:
            self.notes.touched.clear()
            top, body = self.notes.read(c["path"])
            top["state"] = "signed" if back else "paused"
            self.notes.write(c["path"], top, body.rstrip("\n") + f"\n\n- {self.life.today().isoformat()}: {'back on' if back else 'paused'}{', ' + reason if reason else ''}\n")
            self._save(f"{name} is {'back on' if back else 'paused'}")

    @taking_turns
    def drop_contract(self, name):
        if not self.review_is_open():
            return "Dropping one waits for the weekly review. Pausing works now."
        self.notes.touched.clear()
        for c in self.contracts():
            if c["name"] == name and c.get("state") in ("signed", "paused", "draft"):
                self._set(c["path"], state="dropped")
        self._save(f"Dropped: {name}")
        return ""

    def contract_day(self, name, kept, note=""):
        self.ledger.put("contract_days", contract=name, day=self.life.today().isoformat(), kept=int(bool(kept)), note=note)

    # ---------------------------------------------------------------- the weekly review
    def last_review_time(self, now=None):
        now = now or self.life.now()
        want = self.life.get("times", "review_day").strip().capitalize()
        want = DAYS.index(want) if want in DAYS else 6
        at = dt.datetime.combine(now.date() - dt.timedelta(days=(now.weekday() - want) % 7), clock_time(self.life.get("times", "review_time"), "18:00"))
        return at if at <= now else at - dt.timedelta(days=7)

    def week(self):
        return self.last_review_time().date().isoformat()

    def is_due(self):
        """Ready, and not closed yet. The first one waits until there's a week to look back on."""
        begun = self.ledger.meta("lit since")
        if not begun or self.last_review_time() < dt.datetime.fromisoformat(begun) + dt.timedelta(days=3):
            return False
        r = self.ledger.one("SELECT state FROM reviews WHERE week=?", self.week())
        return not r or r["state"] == "open"

    def review_is_open(self):
        return self.ledger.value("SELECT state FROM reviews WHERE week=?", self.week()) == "open"

    def facts(self):
        """The week as plain code sees it."""
        led, jobs = self.ledger, self.house.jobs
        to = self.life.today()
        since = to - dt.timedelta(days=6)
        a, b = since.isoformat(), to.isoformat()
        mix = led.all("SELECT * FROM mix WHERE day BETWEEN ? AND ? ORDER BY day, slot", a, b)
        frogs, small = [m for m in mix if m["slot"] == "frog"], [m for m in mix if m["slot"] != "frog"]
        missed = [m for m in mix if m["state"] != "done" and m["day"] < b]
        did = {r["part"]: r["n"] for r in led.all("SELECT part, count(*) AS n FROM done WHERE day BETWEEN ? AND ? GROUP BY part", a, b)}
        states = {r["name"]: r for r in led.all("SELECT * FROM parts WHERE active=1")}
        waits = {w["part"]: w["days"] for w in jobs.waits(to)}
        low = [r["day"] for r in led.all("SELECT day FROM days WHERE low=1 AND day BETWEEN ? AND ?", a, b)]
        basics = led.all("SELECT name, count(*) AS n FROM basics WHERE level=0 AND day BETWEEN ? AND ? GROUP BY name ORDER BY n DESC", a, b)
        numbers = []
        for s in self.house.mirror.stats():
            if s["now"] is not None and s["day"] >= a and s["before"] is not None and s["before"] != s["now"]:
                numbers.append({"name": s["name"], "now": s["said"], "before": self.house.mirror.say(s["name"], s["before"]), "better": s["better_now"]})
        c = self.in_force()
        return {"from": a, "to": b, "goals": [{k: g.get(k) for k in ("name", "goal", "now", "to", "unit", "share", "course", "next", "main", "days_left", "behind")} for g in self.goals()],
                "frogs": [sum(m["state"] == "done" for m in frogs), len(frogs)], "small": [sum(m["state"] == "done" for m in small), len(small)],
                "missed": [{"day": m["day"], "what": m["what"]} for m in missed], "common": self.common(missed, mix, since, to), "low": low, "basics": basics,
                "parts": [{"part": p, "did": did.get(p, 0), "days": waits.get(p), "state": states[p]["state"]} for p in jobs.parts()],
                "late": [r["what"] for r in led.all("SELECT DISTINCT what FROM late WHERE since<=? AND (until IS NULL OR until>=?)", b + "T23:59:59", a)], "uptime": self.house.light.uptime(),
                "miles": round(led.value("SELECT coalesce(sum(miles),0) FROM runs_logged WHERE day BETWEEN ? AND ?", a, b), 1), "workouts": led.value("SELECT count(DISTINCT day) FROM workouts WHERE day BETWEEN ? AND ?", a, b),
                "pages": led.value("SELECT coalesce(sum(pages),0) FROM pages_read WHERE day BETWEEN ? AND ?", a, b), "numbers": numbers,
                "wins": [r["what"] for r in led.all("SELECT what FROM done WHERE day BETWEEN ? AND ? AND kind IN ('frog','goal') ORDER BY at DESC LIMIT 6", a, b)],
                "due": [{"what": r["what"], "on": r["on_date"]} for r in jobs.coming_up(5) if r["on_date"] <= (to + dt.timedelta(days=14)).isoformat()],
                "contract": {k: c.get(k) for k in ("name", "rule", "kept", "misses", "ends", "after_three_misses")} if c else None}

    def common(self, missed, mix, since, to):
        """What the misses had in common: a weekday, a basic that ran low, or something on the calendar."""
        days = sorted({m["day"] for m in missed})
        kept = sorted({m["day"] for m in mix} - set(days))
        if len(days) < 2:
            return ""
        tags = {}
        for d in days + kept:
            t = {f"were {DAYS[dt.date.fromisoformat(d).weekday()]}s"} | {f"were days when {r['name'].lower()} ran low" for r in self.ledger.all("SELECT name FROM basics WHERE day=? AND level=0", d)}
            t |= {f"had “{r['title']}” on the calendar" for r in self.ledger.all("SELECT title FROM events WHERE substr(starts,1,10)=?", d)}
            tags[d] = t
        shared = set.intersection(*[tags[d] for d in days])
        shared = [s for s in sorted(shared, key=lambda s: "calendar" not in s) if sum(s in tags[d] for d in kept) <= len(kept) // 3]
        how = "Both" if len(days) == 2 else f"All {len(days)}"
        return f"{how} days with a miss {shared[0]}." if shared else ""

    def say(self, f):
        """The same facts as short lines, for reading and for the home AI."""
        out = [f"The week from {long_date(f['from'])} to {long_date(f['to'])}."]
        for g in f["goals"]:
            unit = f" {g['unit']}" if g["unit"] else ""
            ahead = "reached" if (g["share"] or 0) >= 1 else "not reached yet"          # its own sentence is written as if it's done, and a model takes that at its word
            out.append(f"{'Main goal' if g['main'] else 'Goal'}, {ahead}: {g['name']}. At {number(g['now'])} of {number(g['to'])}{unit}. {g['course']}" + (f" Next: {g['next']}." if g["next"] else ""))
        if f["frogs"][1]:
            out.append(f"Frogs done: {f['frogs'][0]} of {f['frogs'][1]}.")
        if f["small"][1]:
            out.append(f"Small jobs done: {f['small'][0]} of {f['small'][1]}.")
        if f["missed"]:
            out.append("Missed: " + "; ".join(f"{m['what']} on {dt.date.fromisoformat(m['day']):%A}" for m in f["missed"][:6]) + ".")
        if f["common"]:
            out.append(f["common"])
        if f["low"]:
            out.append(f"Low days: {len(f['low'])}.")
        for b in f["basics"]:
            out.append(f"{b['name']} ran low on {b['n']} day{'s' if b['n'] > 1 else ''}.")
        out.append("Parts of life: " + "; ".join(f"{p['part']}, {p['did']} thing{'s' if p['did'] != 1 else ''} done" for p in f["parts"]) + ".")
        quiet = [p["part"] for p in f["parts"] if not p["did"]]
        if quiet and len(quiet) < len(f["parts"]):
            out.append("Nothing this week for: " + ", ".join(quiet) + ".")
        for k, unit in (("miles", "miles run"), ("workouts", "workouts"), ("pages", "pages read")):
            if f[k]:
                out.append(f"{number(f[k])} {unit}.")
        for n in f["numbers"]:
            out.append(f"{n['name']}: {n['now']}, before that {n['before']}.")
        if f["wins"]:
            out.append("Wins: " + "; ".join(f["wins"]) + ".")
        out += [f"Past its time: {x}." for x in f["late"][:4]]
        out.append(f"The light has been on {number(f['uptime'])}% of this month.")
        if f["due"]:
            out.append("Coming up: " + "; ".join(f"{d['what']} on {long_date(d['on'])}" for d in f["due"]) + ".")
        if f["contract"]:
            c = f["contract"]
            out.append(f"Contract “{c['name']}”: kept {c['kept']} time{'s' if c['kept'] != 1 else ''}, missed {c['misses']}." + (f" Three misses, so: {c['after_three_misses']}" if c["misses"] >= 3 else ""))
        return out

    def open_review(self):
        """The facts first. The mentor's words follow when the home AI is there."""
        week = self.week()
        r = self.ledger.one("SELECT * FROM reviews WHERE week=?", week)
        if r and (r["state"] == "closed" or r["words"]):
            return r
        f = self.facts()
        self.ledger.put("reviews", week=week, written=self.life.now().isoformat(), facts=json.dumps(f), words=r["words"] if r else "", model=r["model"] if r else "", state="open")
        return self.ledger.one("SELECT * FROM reviews WHERE week=?", week)

    def write_words(self):
        """The mentor's four to seven sentences. Returns them, or None when they're already there."""
        r = self.ledger.one("SELECT * FROM reviews WHERE state='open' AND (words IS NULL OR words='') ORDER BY week DESC LIMIT 1")
        if not r:
            return None
        model = self.house.ai.pick("mentor")
        if not model:
            raise Off("No model is installed yet.")
        lines = self.say(json.loads(r["facts"]))
        name = self.life.get("you", "name")
        page, note, best = Page("\n".join(lines), name), "", []
        for _ in range(3):
            said = self.house.ai.ask("mentor", instructions("mentor"), (f"The person's name is {name}.\n" if name else "") + "This week's facts:\n" + "\n".join(f"- {l}" for l in lines) + note, model=model, longest=700, warm=0.4)
            keep, wrong = [], []
            for s in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9“\"])", re.sub(r"\s+", " ", re.sub(r"[*#_]+", "", said)).strip()):
                missing = page.not_here(s) if s else []
                (wrong if missing else keep).append(f"\"{s}\" says {', '.join(missing[:3])}, which isn't in the facts." if missing else s)
            if len(keep) > len(best):
                best = keep
            if not wrong and len(keep) >= 3:
                break
            note = "\n\nA first try had these mistakes. Fix each one, or leave it out:\n" + "\n".join(f"- {w}" for w in wrong[:6]) if wrong else "\n\nWrite four to seven short sentences."
        words = " ".join(x for x in best[:8] if x)
        if not words:
            raise Refused("Nothing the mentor wrote matched the facts.")
        self.ledger.run("UPDATE reviews SET words=?, model=? WHERE week=?", words, model, r["week"])
        return words

    @taking_turns
    def close_review(self, parts=None):
        """Parts of life get marked, raises that waited come in, and the week is done."""
        for name, state in (parts or {}).items():
            if state in STATES:
                self.ledger.run("UPDATE parts SET state=?, state_on=? WHERE name=?", state, self.life.today().isoformat(), name)
        later = self.ledger.meta("mad money later")
        if later is not None:
            self.life.set("light", "mad_money_a_month", float(later))
            self.ledger.run("DELETE FROM meta WHERE key='mad money later'")
        for j in self.house.jobs.often_skipped():                # anything still on the list after a decision starts from zero
            self.ledger.run("DELETE FROM skips WHERE job=?", j["key"])
        self.ledger.run("UPDATE reviews SET state='closed', closed=? WHERE week=?", self.life.now().isoformat(), self.week())

    def review(self):
        """Everything the review page shows."""
        r = self.open_review() if self.is_due() else self.ledger.one("SELECT * FROM reviews ORDER BY week DESC LIMIT 1")
        if not r:
            return None
        f = json.loads(r["facts"])
        return {"week": r["week"], "state": r["state"], "words": r["words"] or "", "model": r["model"] or "", "facts": f, "lines": self.say(f), "skipped": self.house.jobs.often_skipped(),
                "ties": self.house.people.ties(state="suggested"), "questions": self.ledger.value("SELECT count(*) FROM questions WHERE state='open'") or 0, "raise": self.ledger.meta("mad money later")}
