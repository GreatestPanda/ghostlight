"""The lamp, its uptime and the mad money.

The lamp burns in the room where the next planned thing is, and in the lounge when nothing is waiting.
Uptime is the score. The clock stops only while something sits past its time. Doing a thing when it's due costs nothing.
"""
import datetime as dt

from .life import clock_time

MOST = 10.0
ROOMS = {"stage": "Nothing needs you.", "door": "The light is on in the lobby.", "office": "The light is on in the office.",
         "private": "The light is on in the private room.", "trunks": "The light is on by the backups."}


class Light:
    def __init__(self, house):
        self.house, self.life, self.ledger = house, house.life, house.ledger

    # ---------------------------------------------------------------- where the lamp is
    def now(self):
        h, now = self.house, self.life.now()
        today, t = now.date(), now.time()
        evening, talk = clock_time(self.life.get("times", "evening")), clock_time(self.life.get("times", "check_in"), "21:15")
        jobs = [m for m in h.jobs.mix(today) if m["state"] == "open"]
        papers = len(h.filing.waiting())
        asked = self.ledger.value("SELECT count(*) FROM questions WHERE state='open' AND soon=1") or 0
        held = self.ledger.value("SELECT count(*) FROM held WHERE state='held'") or 0
        room_ready = h.safe.room_is_set_up()
        talked = self.ledger.meta("check-in") == today.isoformat()
        if t >= talk and room_ready and not talked:
            spot, why = "private", "It’s time for the check-in."
        elif held or asked or (papers and t >= evening):
            n = held + asked
            spot, why = "door", (f"{n} thing{'s' if n > 1 else ''} in the lobby need{'' if n > 1 else 's'} you." if n else f"{papers} paper{'s' if papers > 1 else ''} to file.")
        elif jobs:
            spot, why = "office", f"{jobs[0]['what']}. {jobs[0]['part']}, about {jobs[0]['minutes']} minutes."
        elif h.mentor.is_due():
            spot, why = "office", "The weekly review is ready."
        elif h.backups.overdue():
            spot, why = "trunks", h.backups.overdue()[0]["line"]
        else:
            spot, why = "stage", ""
        return {"room": spot, "line": ROOMS[spot], "why": why, "jobs": len(jobs), "papers": papers, "asked": asked, "held": held}

    # ---------------------------------------------------------------- what sits past its time
    def watch_the_clock(self):
        """Start and stop the clock. Called every minute."""
        now, today = self.life.now(), self.life.today().isoformat()
        late = {f"due {q['id']}": (q["what"], dt.datetime.combine(dt.date.fromisoformat(q["on_date"]) + dt.timedelta(days=1), dt.time()))
                for q in self.ledger.all("SELECT * FROM due WHERE state='open' AND confirmed=1 AND on_date<?", today)}
        for b in self.house.backups.overdue(grace=7):
            late[f"backup {b['place']}"] = (b["line"], now)
        running = {r["key"]: r for r in self.ledger.all("SELECT * FROM late WHERE until IS NULL")}
        for key, (what, since) in late.items():
            if key not in running:
                self.ledger.insert("late", key=key, what=what, since=min(since, now).isoformat())
        for key, r in running.items():
            if key not in late:
                self.ledger.update("late", r["id"], until=now.isoformat())

    def uptime(self, first=None, last=None):
        """The share of the month so far with nothing past its time, from 0 to 100."""
        now = self.life.now()
        last = last or now
        first = first or dt.datetime(last.year, last.month, 1)
        begun = self.ledger.meta("lit since")
        if begun is None:
            self.ledger.set_meta("lit since", now.isoformat())
            begun = now.isoformat()
        first = max(first, dt.datetime.fromisoformat(begun))
        total = (last - first).total_seconds()
        if total <= 0:
            return 100.0
        spans = sorted((max(first, dt.datetime.fromisoformat(r["since"])), min(last, dt.datetime.fromisoformat(r["until"])) if r["until"] else last)
                       for r in self.ledger.all("SELECT * FROM late WHERE since<? AND (until IS NULL OR until>?)", last.isoformat(), first.isoformat()))
        dark, end = 0.0, first
        for a, b in spans:                                           # two late things at once still stop the clock only once
            a = max(a, end)
            if b > a:
                dark += (b - a).total_seconds()
                end = b
        return round(100 * (1 - dark / total), 1)

    def late_now(self):
        return self.ledger.all("SELECT * FROM late WHERE until IS NULL ORDER BY since")

    # ---------------------------------------------------------------- mad money
    def a_day(self):
        """A thirtieth of the month's amount, and never more than ten dollars."""
        return round(min(MOST, max(0.0, float(self.life.get("light", "mad_money_a_month"))) / 30), 2)

    def close_days(self):
        """After midnight: what did yesterday come to? Full if nothing slipped, half if one thing did, nothing after that."""
        today = self.life.today()
        open_days = [r["day"] for r in self.ledger.all("SELECT DISTINCT day FROM mix WHERE day<? AND day NOT IN (SELECT day FROM days WHERE closed IS NOT NULL) ORDER BY day", today.isoformat())]
        for d in open_days:
            low = self.house.jobs.is_low(d)
            rows = self.ledger.all("SELECT * FROM mix WHERE day=?" + (" AND slot='small 1'" if low else ""), d)
            slips = sum(1 for r in rows if r["state"] != "done")
            slips += self.ledger.value("SELECT count(*) FROM late WHERE substr(since,1,10)=?", (dt.date.fromisoformat(d) + dt.timedelta(days=1)).isoformat()) or 0
            if self.life.get("light", "check_in_counts") and self.house.safe.room_is_set_up() and not self.ledger.meta(f"check-in {d}"):
                slips += 1
            paid = round(self.a_day() * {0: 1.0, 1: 0.5}.get(slips, 0.0), 2)
            self.ledger.run("INSERT INTO days(day, low, slips, paid, closed) VALUES(?,?,?,?,?) ON CONFLICT(day) DO UPDATE SET slips=excluded.slips, paid=excluded.paid, closed=excluded.closed",
                            d, int(low), slips, paid, self.life.now().isoformat())
            if paid:
                self.ledger.insert("mad_money", day=d, amount=paid, note="A day with nothing late" if slips == 0 else "A day with one thing missed")

    def purse(self):
        """What's been earned and not taken yet. Ghostlight only counts: it never moves money."""
        month = self.life.today().isoformat()[:7]
        return {"left": round(self.ledger.value("SELECT coalesce(sum(amount),0) FROM mad_money"), 2),
                "month": round(self.ledger.value("SELECT coalesce(sum(amount),0) FROM mad_money WHERE amount>0 AND day LIKE ?", month + "%"), 2),
                "a_day": self.a_day(), "a_month": float(self.life.get("light", "mad_money_a_month"))}

    def take(self, amount, note=""):
        amount = round(float(amount), 2)
        if 0 < amount <= self.purse()["left"]:
            self.ledger.insert("mad_money", day=self.life.today().isoformat(), amount=-amount, note=note or "Taken")
            return True
        return False

    def set_month(self, amount):
        """Lower takes effect now. Higher waits for the weekly review, so it can't go up on a whim."""
        amount = round(min(MOST * 30, max(0.0, float(amount))), 2)
        now = float(self.life.get("light", "mad_money_a_month"))
        if amount <= now or now == 0 or self.house.mentor.review_is_open():
            self.life.set("light", "mad_money_a_month", amount)
            self.ledger.run("DELETE FROM meta WHERE key='mad money later'")
            return "now"
        self.ledger.set_meta("mad money later", amount)
        return "at the review"
