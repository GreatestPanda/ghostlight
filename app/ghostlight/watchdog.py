"""The watchdog. It speaks only when something didn't go to plan and a person has to act, or should know.

Every job sends a short "done" signal. Silence is the alarm. A job that fails is tried once more first,
and good news is never mentioned.
"""
import datetime as dt
import json
import os
import shutil
import subprocess

from .readers import quiet_window

JOBS = (("filing", "The evening filing", 26), ("ledger copy", "The ledger's copy", 26), ("feeds", "The live feeds", 26), ("originals", "The check for damaged files", 24 * 33))


class Watchdog:
    def __init__(self, house):
        self.house, self.life, self.ledger = house, house.life, house.ledger
        self.started = self.life.now()

    def first_time(self):
        for job, label, hours in JOBS:
            self.ledger.run("INSERT OR IGNORE INTO signals(job, label, every_hours, last_ok) VALUES(?,?,?,?)", job, label, hours, self.life.now().isoformat())

    # ---------------------------------------------------------------- signals
    def ok(self, job):
        self.ledger.run("UPDATE signals SET last_ok=?, last_try=?, failed=0, said='' WHERE job=?", self.life.now().isoformat(), self.life.now().isoformat(), job)
        self.clear(f"job {job}")

    def failed(self, job, why):
        """Returns True when it's worth one more try right away."""
        self.ledger.run("UPDATE signals SET last_try=?, failed=failed+1, said=? WHERE job=?", self.life.now().isoformat(), str(why)[:300], job)
        self.house.log(f"{job} failed: {why}")
        return (self.ledger.value("SELECT failed FROM signals WHERE job=?", job) or 0) < 2

    # ---------------------------------------------------------------- speaking up
    def speak(self, key, text, level="act", room="", button=""):
        """One alert for each trouble. 'act' needs a person. 'know' only has to be read."""
        row = self.ledger.one("SELECT * FROM alerts WHERE key=? AND cleared IS NULL", key)
        if row:
            if row["text"] != text:
                self.ledger.update("alerts", row["id"], text=text)
            return
        self.ledger.insert("alerts", raised=self.life.now().isoformat(), key=key, level=level, text=text, room=room, button=button)

    def clear(self, key):
        self.ledger.run("UPDATE alerts SET cleared=? WHERE key=? AND cleared IS NULL", self.life.now().isoformat(), key)

    def seen(self, id_):
        """A 'know' goes away once it's read. An 'act' stays until the trouble is gone."""
        self.ledger.run("UPDATE alerts SET cleared=? WHERE id=? AND level='know' AND cleared IS NULL", self.life.now().isoformat(), id_)

    def open(self):
        return self.ledger.all("SELECT * FROM alerts WHERE cleared IS NULL ORDER BY level, id")

    # ---------------------------------------------------------------- the rounds
    def rounds(self):
        now, up = self.life.now(), (self.life.now() - self.started).total_seconds() / 3600
        for s in self.ledger.all("SELECT * FROM signals"):
            hours = (now - dt.datetime.fromisoformat(s["last_ok"])).total_seconds() / 3600
            if s["failed"] >= 2 or (hours > s["every_hours"] * 2 and up > 2):
                self.speak(f"job {s['job']}", f"{s['label']} hasn’t worked since {dt.datetime.fromisoformat(s['last_ok']):%B} {dt.datetime.fromisoformat(s['last_ok']).day}." + (f" {s['said']}" if s["said"] else ""), "act", "backups" if s["job"] == "ledger copy" else "lobby")
        self._stuck_papers()
        self._waiting_for_ai()
        for b in self.house.backups.overdue():
            self.speak(f"backup {b['place']}", b["line"], "act", "backups", "Back up now")
        if (now - dt.datetime.fromisoformat(self.ledger.meta("drives looked at", "2000-01-01"))).total_seconds() > 20 * 3600:
            self.ledger.set_meta("drives looked at", now.isoformat())
            self.drives()

    def _stuck_papers(self):
        """Papers that sat through two evenings are stuck."""
        old = [p for p in self.house.filing.waiting() if (self.life.now().timestamp() - p.stat().st_mtime) > 50 * 3600]
        if old and self.ledger.value("SELECT count(*) FROM runs WHERE kind='filing' AND started>?", (self.life.now() - dt.timedelta(hours=30)).isoformat()):
            self.speak("stuck", f"{len(old)} file{'s' if len(old) > 1 else ''} in the inbox couldn’t be filed. The first is “{old[0].name}”.", "act", "lobby")
        else:
            self.clear("stuck")

    def _waiting_for_ai(self):
        """Being behind is normal. Being stopped for two days isn't."""
        old = self.ledger.value("SELECT count(DISTINCT doc) FROM queue WHERE state='waiting' AND rank<50 AND added<? AND doc NOT IN (SELECT doc FROM queue WHERE job='listen' AND state='waiting')", (self.life.now() - dt.timedelta(days=2)).isoformat()) or 0
        if old and not self.house.ai.up():
            self.speak("home ai", f"{old} paper{'s have' if old > 1 else ' has'} waited two days to be read, because Ollama isn’t running.", "know", "lobby")
        elif old and not self.house.ai.pick("filing"):
            self.speak("home ai", f"{old} paper{'s have' if old > 1 else ' has'} waited two days to be read, because no model is installed.", "act", "lobby")
        else:
            self.clear("home ai")

    def originals(self, _found=None):
        """After a check for damage, and each time one of them is settled."""
        bad = self.ledger.meta("damaged", [])
        if bad:
            what = "changed since it was filed" if bad[0]["how"] == "changed" else "is gone from the archive"
            has = self.ledger.value("SELECT count(*) FROM backups b, documents d WHERE b.state='good' AND d.id=? AND b.started>=d.filed", bad[0]["id"])
            self.speak("originals", f"“{bad[0]['name']}” {what}." + (f" {len(bad) - 1} more need a look too." if len(bad) > 2 else " One more needs a look too." if len(bad) > 1 else "") + (" A backup has the good copy." if has else " No backup has a copy yet."), "act", "archive")
        else:
            self.clear("originals")

    def drives(self):
        """Room left, and each drive's own health report."""
        try:
            room = shutil.disk_usage(self.life.root)
            if room.free < max(10e9, room.total * 0.03):
                self.speak("room", f"Only {room.free / 1e9:.0f} GB is left on the drive Ghostlight uses.", "act", "backups")
            else:
                self.clear("room")
        except OSError:
            pass
        if os.name != "nt":
            return
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", "Get-PhysicalDisk | Select-Object FriendlyName, @{n='Health';e={[string]$_.HealthStatus}} | ConvertTo-Json -Compress"], capture_output=True, timeout=90, **quiet_window())
            rows = json.loads(r.stdout.decode("utf-8", "replace") or "[]")
            bad = [d for d in (rows if isinstance(rows, list) else [rows]) if d.get("Health") not in ("Healthy", "", None, "Unknown")]
            if bad:
                self.speak("drive health", f"{bad[0]['FriendlyName']} says its health is “{bad[0]['Health']}”. Back up, then replace it.", "act", "backups")
            else:
                self.clear("drive health")
        except (OSError, ValueError, subprocess.SubprocessError) as e:
            self.house.log(f"drive health: {e}")

    # ---------------------------------------------------------------- power cuts
    def heartbeat(self):
        self.ledger.set_meta("heartbeat", self.life.now().isoformat())

    def back_again(self):
        """After a start: was the last stop a clean one? It goes in the log. It's only told when a day was lost."""
        last, clean = self.ledger.meta("heartbeat"), self.ledger.meta("stopped cleanly", True)
        self.ledger.set_meta("stopped cleanly", False)
        if last and not clean:
            off = dt.datetime.fromisoformat(last)
            hours = (self.life.now() - off).total_seconds() / 3600
            if hours > 0.2:
                self.house.log(f"The computer or Ghostlight stopped without warning around {off:%Y-%m-%d %H:%M}, {hours:.1f} hours ago.")
            if hours > 24:
                self.speak("was off", f"Ghostlight was off from {off:%B} {off.day} until today. What was missed is being caught up.", "know", "lounge")

    def going(self):
        self.ledger.set_meta("stopped cleanly", True)
