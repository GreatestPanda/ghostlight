"""The mirror: a few numbers worth looking at, and what they were before."""
import datetime as dt

DEFAULTS = (("Account balances", "$", "up"), ("Credit score", "", "up"), ("Bench max", "lb", "up"), ("3-mile time", "time", "down"))
ACCOUNT = "Account: "


def as_time(seconds):
    s = int(round(seconds))
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def read_value(text, unit):
    """'24:31' for a time, '$1,820.55' for money, '185' for the rest. None when it isn't a number."""
    text = str(text).strip().replace(",", "").replace("$", "").replace("−", "-")
    try:
        if unit == "time":
            parts = [float(p) for p in text.split(":")]
            if len(parts) == 1:
                return parts[0] * 60
            total = 0.0
            for p in parts:
                total = total * 60 + p
            return total
        return float(text.split()[0])
    except (ValueError, IndexError):
        return None


class Mirror:
    def __init__(self, house):
        self.house, self.life, self.ledger = house, house.life, house.ledger

    def first_time(self):
        if not self.ledger.value("SELECT count(*) FROM stats"):
            for i, (name, unit, better) in enumerate(DEFAULTS):
                self.add(name, unit, better, i)

    def add(self, name, unit="", better="up", place=None):
        place = place if place is not None else (self.ledger.value("SELECT coalesce(max(place),0)+1 FROM stats WHERE place<100") or 0)
        self.ledger.run("INSERT INTO stats(name, unit, better, place) VALUES(?,?,?,?) ON CONFLICT(name) DO UPDATE SET unit=excluded.unit, better=excluded.better, active=1", name.strip()[:60], unit.strip()[:12], "down" if better == "down" else "up", place)

    def hide(self, name):
        self.ledger.run("UPDATE stats SET active=0 WHERE name=?", name)

    def unit(self, name):
        return self.ledger.value("SELECT unit FROM stats WHERE name=?", name) or ""

    def say(self, name, value, unit=None):
        if value is None:
            return ""
        unit = self.unit(name) if unit is None else unit
        if unit == "$":
            return f"{'-' if value < 0 else ''}${abs(value):,.0f}" if abs(value) >= 1000 or value == int(value) else f"{'-' if value < 0 else ''}${abs(value):,.2f}"
        if unit == "time":
            return as_time(value)
        n = f"{value:,.0f}" if abs(value - round(value)) < 0.05 else f"{value:,.1f}"
        return f"{n} {unit}".strip()

    def write(self, name, value, day=None, source="typed in", note=""):
        """One reading. A second one from the same place on the same day replaces the first."""
        day = (day or self.life.today()).isoformat() if not isinstance(day, str) else day
        self.ledger.run("INSERT INTO readings(stat, day, value, source, note) VALUES(?,?,?,?,?) ON CONFLICT(stat, day, source) DO UPDATE SET value=excluded.value, note=excluded.note", name, day, float(value), source, note)

    def account(self, name, balance, day=None, source="bank file"):
        """Each account keeps its own line. The mirror shows them added up."""
        day = day or self.life.today().isoformat()
        self.ledger.run("INSERT OR IGNORE INTO stats(name, unit, better, place, source) VALUES(?,?,?,?,?)", ACCOUNT + name, "$", "up", 100, source)
        self.write(ACCOUNT + name, balance, day, source)
        total = sum(r["value"] for r in self.ledger.all("""SELECT r.value FROM readings r JOIN (SELECT stat, max(day) AS d FROM readings WHERE stat LIKE ? AND day<=? GROUP BY stat) m ON m.stat=r.stat AND m.d=r.day GROUP BY r.stat""", ACCOUNT + "%", day))
        self.write("Account balances", round(total, 2), day, "added up")

    def _at(self, name, day):
        return self.ledger.one("SELECT day, value, source FROM readings WHERE stat=? AND day<=? ORDER BY day DESC, id DESC LIMIT 1", name, day)

    def stats(self):
        today, out = self.life.today(), []
        for s in self.ledger.all("SELECT * FROM stats WHERE active=1 AND place<100 ORDER BY place, name"):
            now = self._at(s["name"], today.isoformat())
            past = {}
            for key, days in (("month", 30), ("year", 365)):
                r = self._at(s["name"], (today - dt.timedelta(days=days)).isoformat())
                past[key] = {"value": r["value"], "said": self.say(s["name"], r["value"]), "day": r["day"]} if r else None
            before = self.ledger.value("SELECT value FROM readings WHERE stat=? AND day<? ORDER BY day DESC, id DESC LIMIT 1", s["name"], now["day"]) if now else None
            line = [[r["day"], r["value"]] for r in self.ledger.all("SELECT day, value FROM readings WHERE stat=? AND day>=? ORDER BY day", s["name"], (today - dt.timedelta(days=730)).isoformat())]
            up = s["better"] != "down"
            out.append({"name": s["name"], "unit": s["unit"], "better": s["better"], "now": now["value"] if now else None, "said": self.say(s["name"], now["value"]) if now else "", "day": now["day"] if now else "", "from": now["source"] if now else "",
                        "before": before, "better_now": None if before is None or before == now["value"] else (now["value"] > before) == up, "month": past["month"], "year": past["year"], "line": line[-120:]})
        return out

    # ---------------------------------------------------------------- one snapshot a month
    def snapshot(self, day=None):
        """On the first, or as soon as the computer is on after it."""
        day = day or self.life.today()
        month = day.isoformat()[:7]
        if self.ledger.value("SELECT count(*) FROM snapshots WHERE month=?", month):
            return False
        took = False
        for s in self.stats():
            if s["now"] is not None:
                self.ledger.put("snapshots", month=month, stat=s["name"], value=s["now"], unit=s["unit"])
                took = True
        return took

    def words(self, month, text):
        """One line in the owner's own words, beside that month's numbers."""
        self.ledger.put("snapshot_words", month=month, words=" ".join(text.split())[:300])

    def snapshots(self, limit=36):
        said = {r["month"]: r["words"] for r in self.ledger.all("SELECT * FROM snapshot_words")}
        out = {}
        for r in self.ledger.all("SELECT * FROM snapshots ORDER BY month DESC"):
            out.setdefault(r["month"], []).append({"name": r["stat"], "said": self.say(r["stat"], r["value"], r["unit"])})
        return [{"month": m, "numbers": n, "words": said.get(m, "")} for m, n in list(out.items())[:limit]]
