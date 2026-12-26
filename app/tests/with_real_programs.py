"""Ghostlight with the real programs beside it, on made-up papers. The usual tests use stand-ins for them.

This is only for a computer that gets thrown away afterwards, such as the ones GitHub lends out. It adds two
scheduled tasks, a firewall rule, a tunnel and a drive letter, and it uses the usual life folder. So it won't
start until GHOSTLIGHT_THROWAWAY=yes says that's fine.

  python app/tests/with_real_programs.py                  every part
  python app/tests/with_real_programs.py backups ears     only these
"""
import datetime as dt
import http.client
import json
import os
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.request
from pathlib import Path
from unittest import mock

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP))
WIN = os.name == "nt"
WORDS = "five made up random words"
MODEL = os.environ.get("GHOSTLIGHT_MODEL", "gemma4:e2b")


def say(*what):
    print("  ", *what, flush=True)


def until(what, seconds=60, every=1.0):
    end = time.time() + seconds
    while time.time() < end:
        got = what()
        if got:
            return got
        time.sleep(every)
    return None


def ask(port, method="GET", path="/now", body=None, host="127.0.0.1", secure=None):
    """The way the website's own pages ask. Returns nothing when nobody answers."""
    try:
        c = http.client.HTTPSConnection(host, port, timeout=20, context=secure) if secure else http.client.HTTPConnection(host, port, timeout=20)
        c.request(method, path, json.dumps(body or {}) if method == "POST" else None, {"Host": f"{host}:{port}", "Content-Type": "application/json", "X-Ghostlight": "1"})
        r = c.getresponse()
        raw = r.read()
        c.close()
        return json.loads(raw or b"{}") if r.status == 200 else {"status": r.status, "said": raw[:200].decode("utf-8", "replace")}
    except (OSError, ValueError, http.client.HTTPException):
        return None


def powershell(script):
    r = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    return (r.stdout + r.stderr).strip()


def new_life(tmp, made_up=False):
    from ghostlight import demo
    from ghostlight.house import House
    from ghostlight.life import Life
    root = tmp / "life"
    if made_up:
        demo.make(root)
        (root / demo.SIGN).unlink()                             # so the real room and the real AI get used
        life = Life(root)
        life.settings["home_ai"]["filing_model"] = "auto"
        life.save_settings()
    return House(Life(root).make_folders())


# ---------------------------------------------------------------- the parts
def programs(tmp):
    """Every program is found where its maker's installer puts it."""
    from ghostlight import readers
    house = new_life(tmp)
    found = {"Tesseract": readers.tesseract_path(house.life), "Kopia": house.backups.kopia(), "KeePassXC": house.safe.keepassxc(), "VeraCrypt": house.safe.veracrypt()}
    if WIN:
        found["WireGuard"] = readers.find_program("", ("wireguard",), (r"%ProgramFiles%\WireGuard\wireguard.exe",))
    for name, where in found.items():
        said = ""
        if where and name in ("Tesseract", "Kopia"):
            said = subprocess.run([where, "--version"], capture_output=True, text=True).stdout.split("\n")[0]
        elif where and WIN:
            said = powershell(f"(Get-Item '{where}').VersionInfo.ProductVersion")
        say(f"{name}: {where or 'not found'} {said}")
    house.close()
    assert all(found.values()), "Something wasn't found."


def backups(tmp):
    """A locked backup, damage noticed, the good copy brought back, and a whole life brought back to an empty folder."""
    from ghostlight import backups as b
    from ghostlight.filing import unlock_file
    from ghostlight.life import Life
    drive = tmp / "the drive at home"
    drive.mkdir()
    if WIN:
        subprocess.run(["subst", "H:", str(drive)], check=True)
        drive = Path("H:\\")
    else:
        os.environ["GHOSTLIGHT_DRIVES"] = str(drive)
    os.environ["KOPIA_PASSWORD"] = WORDS                          # typed into Kopia's window by a person, the rest of the time
    house = new_life(tmp / "one", made_up=True)
    try:
        assert str(drive) in [d["drive"] for d in house.backups.blank_drives()], "The new drive wasn't seen."
        assert house.backups.claim(drive, "home") and house.backups.run("home", say)
        doc = house.ledger.one("SELECT * FROM documents ORDER BY id LIMIT 1")
        file = house.life.root / doc["path"]
        unlock_file(file)
        file.write_bytes(file.read_bytes() + b" ")
        assert not house.backups.run("home", say), "Damage went into a backup."
        assert house.backups.bring_back("home", say)
        assert not house.filing.check_originals()["changed"]
        n = house.ledger.value("SELECT count(*) FROM backups WHERE state='good'")
        assert house.backups.open_window("home") == ""
        assert until(lambda: house.ledger.value("SELECT count(*) FROM backups WHERE state='good'") > n, 240), "The backup in its own window never finished."
        say("The backup in its own window finished too.")
        papers = house.ledger.value("SELECT count(*) FROM documents")
        other = Life(tmp / "two" / "life").make_folders()
        assert b.everything_back(other, say, lambda _: "")
        from ghostlight.house import House
        again = House(Life(other.root))
        assert again.ledger.value("SELECT count(*) FROM documents") == papers and again.librarian.search("plumber")
        again.close()
        left = [p for p in (drive / b.PROGRAM).iterdir()]
        say("Beside the backup:", ", ".join(sorted(p.name for p in left)))
        assert (drive / b.PROGRAM / "app" / "setup.bat").exists() and list((drive / b.PROGRAM / "tools").glob("kopia*"))
    finally:
        house.close()
        if WIN:
            powershell("Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match '--wait' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
            subprocess.run(["subst", "H:", "/d"])


def private_room(tmp):
    """The room in a real VeraCrypt lock: opened, talked in, locked again, and nothing said left outside it."""
    from ghostlight import safe as s
    house = new_life(tmp)
    vol, secret = house.safe.volume(), "a very quiet sentence nobody else should see"
    vol.parent.mkdir(parents=True, exist_ok=True)
    exe = house.safe.veracrypt()
    if WIN:
        maker = Path(exe).with_name("VeraCrypt Format.exe")
        subprocess.run([str(maker), "/create", str(vol), "/size", "60M", "/password", WORDS, "/encryption", "AES", "/hash", "sha512", "/filesystem", "NTFS", "/silent"], check=True, timeout=600)
    assert vol.exists(), "VeraCrypt didn't make the locked file."
    say(f"The locked file is {vol.stat().st_size / 1e6:.0f} MB.")
    real = subprocess.Popen
    with mock.patch.object(s.subprocess, "Popen", lambda args, **k: real(args + ["/p", WORDS, "/s"] if "/v" in args else args, **k)):       # a person types it, the rest of the time
        assert house.safe.open_room() == ""
    assert until(house.safe.room_is_open, 90), "The room never opened."
    port = house.life.get("website", "room_port")
    try:
        assert house.safe.start_room_program() and until(lambda: ask(port), 40), "The room's own program didn't start."
        ask(port, "POST", "/do/person", {"name": "Sam", "number": "555-0142"})
        call = ask(port, "POST", "/do/begin")
        part = call["parts"][0]
        assert "status" not in ask(port, "POST", "/do/answer", {"part": part["name"], "ask": part["ask"][0], "text": f"Today was fine. {secret}."})
        ask(port, "POST", "/do/finish", {"frog": "Cut the mortises", "first": "", "part": "Work", "thread": "", "card": "", "send_frog": True, "send_thread": False})
        entry = until(lambda: list((house.safe.room_place() / "entries").glob("*.md")), 20)
        assert entry and secret in entry[0].read_text(encoding="utf-8"), "The entry isn't in the room."
        assert until(lambda: list((house.life.inbox / "from the private room").glob("*.txt")), 10), "The frog never came out."
        until(lambda: not (house.life.room / "left at the door" / "busy.txt").exists(), 30)
    finally:
        house.safe.close_room()
    assert until(lambda: not house.safe.room_is_open(), 30), "The room didn't lock."
    assert not until(lambda: ask(port), 4), "The room's program is still answering."
    for f in house.life.root.rglob("*"):
        if f.is_file():
            assert secret.encode() not in f.read_bytes(), f"What was said is in {f}."
    say("Locked again, and what was said is nowhere outside it.")
    house.close()


def vault(tmp):
    """KeePassXC opens with the password file. Ghostlight never sees more than its name."""
    house = new_life(tmp)
    cli = Path(house.safe.keepassxc()).with_name("keepassxc-cli.exe" if WIN else "keepassxc-cli")
    file = house.life.safe / "garden notes.kdbx"
    r = subprocess.run([str(cli), "db-create", "-p", str(file)], input=f"{WORDS}\n{WORDS}\n", text=True, capture_output=True)
    assert file.exists(), r.stderr
    said = house.safe.open_safe()
    say(said)
    assert said == "KeePassXC is open on the computer."
    if WIN:
        assert until(lambda: "KeePassXC" in powershell("Get-Process KeePassXC -ErrorAction SilentlyContinue | Select-Object -Expand Name"), 20), "KeePassXC isn't running."
        powershell("Stop-Process -Name KeePassXC -Force")
    house.close()


def home_ai(tmp):
    """A real model reads real papers. What it writes is checked the usual way, and printed so a person can look."""
    from ghostlight import demo
    from ghostlight.home_ai import cloud_is_off, switch_cloud_off
    house = new_life(tmp)
    ai = house.ai
    assert ai.start(), "Ollama didn't start."
    exe = shutil.which("ollama") or os.path.expandvars(r"%LOCALAPPDATA%\Programs\Ollama\ollama.exe")
    for name in (MODEL, "bge-m3"):
        subprocess.run([exe, "pull", name], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    say("Ollama", ai._call("GET", "/api/version").get("version"), [f"{m['name']} {m['size'] / 1e9:.1f} GB" for m in ai.models(fresh=True)], "picks", ai.pick("filing"))
    assert (cloud_is_off() or switch_cloud_off()) and cloud_is_off(), "The cloud switch didn't stay off."
    papers = demo.papers()
    for n in ("van notes.txt", "water bill.pdf", "phone bill.txt"):
        ago, kind, text = papers[n]
        (house.life.inbox / n).write_bytes(demo._file(n, kind, text, demo.d(-ago)))
    say("Filed:", house.filing.run(by="test"))
    began = time.time()
    while time.time() - began < 2700 and house.lift.step():
        say(f"{time.time() - began:.0f} s", ai.last)
    for d in house.ledger.all("SELECT id, original_name, state, what, area, when_date, one_line, summary, card FROM documents"):
        say(json.dumps(d, ensure_ascii=False))
        for table in ("threads", "facts"):
            say("  ", table, json.dumps(house.ledger.all(f"SELECT * FROM {table} WHERE doc=?", d["id"]), ensure_ascii=False)[:900])
    say("Questions:", json.dumps([q["text"] for q in house.ledger.all("SELECT text FROM questions WHERE state='open'")], ensure_ascii=False))
    say("Still in line:", house.ledger.all("SELECT doc, job, state, tries, said FROM queue"))
    done = house.ledger.value("SELECT count(*) FROM documents WHERE card<>''")
    assert done, "Not one card was written."
    for q in ("How much was the water bill, and when is it due?", "What is wrong with the van?"):
        n = house.librarian.ask(q)
        began = time.time()
        house.librarian.step()
        a = house.ledger.one("SELECT * FROM asks WHERE id=?", n)
        say(f"{q} -> {a.get('answer')} [{a.get('state')}, {time.time() - began:.0f} s] {a.get('sources') or a.get('used') or ''}")
        assert a["state"] == "answered", a
    house.close()


def other_ai(tmp):
    """The mentor's review, a summary, a page read by eye and a night with the confidante, each by the real model."""
    from ghostlight.room.confidante import Confidante
    house = new_life(tmp, made_up=True)
    assert house.ai.start() and house.ai.pick("mentor"), "The model isn't here yet. The part home_ai fetches it."
    house.ledger.run("DELETE FROM reviews")
    house.mentor.open_review()
    began = time.time()
    words = house.mentor.write_words()
    say(f"The mentor, {time.time() - began:.0f} s:", words)
    assert words
    house.ledger.run("UPDATE pages SET stale=1")
    began, name = time.time(), house.lift.sum_up_one()
    made = [json.loads(r["value"]) for r in house.ledger.all("SELECT value FROM meta WHERE key LIKE ?", f"topic % {name}")]
    say(f"The summary of {name}, {time.time() - began:.0f} s:", made and made[-1].get("text"))
    doc = house.ledger.value("SELECT id FROM documents WHERE original_name='plumber receipt.png'")
    began = time.time()
    said = house.lift.read_again(doc)
    say(f"A page read by eye, {time.time() - began:.0f} s: {said} |", re.sub(r"\s+", " ", house.filing.text_of(doc))[:400])
    for n in ("room", "slot", "door"):
        (tmp / n).mkdir()
    room = Confidante(tmp / "room", tmp / "slot", tmp / "door", house.ai, lambda _: None, log=say)
    call = room.begin()
    told = {"The day": "The shop felt too quiet and I snapped at Lee, which felt bad. Lee offered his ladder for Saturday anyway.", "The dig": "I love reading old sea stories more than I admit. My father read them to me."}
    for part in call["parts"]:
        room.answer(part["name"], part["ask"][0], told.get(part["name"], ""))
    began = time.time()
    room.finish({"frog": "", "first": "", "thread": "", "card": "", "part": "Work"})
    until(lambda: not room.thinking, 1200, 2)
    say(f"The confidante, {time.time() - began:.0f} s. Tomorrow:", json.dumps(room._read("next.json", {}), ensure_ascii=False))
    say("Could go through the slot:", [x["line"] for x in room.waiting_lines()], "| to ask about:", room._read("ask about.json", []))
    assert room._read("next.json", {}).get("dig"), "No question for tomorrow."
    house.close()


def offline(tmp):
    """Windows' own firewall keeps Ollama off the internet, and it still answers this computer."""
    from ghostlight import extras
    house = new_life(tmp)
    exe = os.path.expandvars(r"%LOCALAPPDATA%\Programs\Ollama\ollama.exe")
    say("Firewall on:", powershell("(Get-NetFirewallProfile | Where-Object Enabled -eq 'True').Name -join ', '"))
    powershell("Set-NetFirewallProfile -All -Enabled True")
    assert house.ai.start()
    pull = lambda: subprocess.run([exe, "pull", "all-minilm"], capture_output=True, text=True, timeout=300, encoding="utf-8", errors="replace")
    try:
        with mock.patch.dict(os.environ), mock.patch("subprocess.run", quiet_run(subprocess.run)):
            extras.offline(house.life, "block")
        rules = powershell("(Get-NetFirewallRule -DisplayName 'Home AI stays home*').Count")
        r = pull()
        say("Rules:", rules, "| A pull while blocked:", (r.stderr or r.stdout).strip().split("\n")[-1][-160:])
        assert r.returncode, "It could still fetch a model."
        assert house.ai.up(fresh=True), "It stopped answering this computer."
    finally:
        with mock.patch("subprocess.run", quiet_run(subprocess.run)):
            extras.offline(house.life, "let")
    r = pull()
    assert r.returncode == 0, "It couldn't go online again: " + r.stderr[-300:]
    say("Let online again, and the pull worked.")
    house.close()


def quiet_run(run):
    """The scripts end with 'Press Enter to close'. Nobody is here to press it."""
    return lambda *a, **k: run(*a, **{"stdin": subprocess.DEVNULL, "timeout": 180, **k})


def with_the_computer(_tmp):
    """Starts by itself before anyone signs in, and hands over at sign-in."""
    from ghostlight import extras
    from ghostlight.life import Life, default_root
    life = Life(default_root()).make_folders()
    port = life.get("website", "port")
    names = "'Ghostlight, with the computer', 'Ghostlight, at sign-in'"
    with mock.patch("subprocess.run", quiet_run(subprocess.run)):
        extras.with_computer(life)
    say(powershell(f"Get-ScheduledTask -TaskName {names} | ForEach-Object {{ $_.TaskName + ': ' + $_.State + ', ' + $_.Principal.LogonType }}"))
    try:
        powershell("Start-ScheduledTask -TaskName 'Ghostlight, with the computer'")
        got = until(lambda: ask(port), 90)
        say("Before sign-in:", got and {k: got.get(k) for k in ("version", "desk")})
        assert got and got.get("version"), "It didn't start with the computer: " + powershell("Get-ScheduledTaskInfo -TaskName 'Ghostlight, with the computer' | Format-List | Out-String")
        first = got.get("desk")
        powershell("Start-ScheduledTask -TaskName 'Ghostlight, at sign-in'")
        later = until(lambda: (ask(port) or {}).get("desk"), 60)
        say("After the sign-in one:", later, "| was", first)
        python = str(Path(sys.executable).with_name("python.exe"))
        say(subprocess.run([python, "-m", "ghostlight", "stop"], cwd=APP, capture_output=True, text=True).stdout.strip())
        assert not until(lambda: ask(port), 3), "It's still on."
    finally:
        script = APP / "extras" / "Start with the computer.ps1"
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), "-Off"], stdin=subprocess.DEVNULL, timeout=120)
    assert not powershell(f"Get-ScheduledTask -TaskName {names} -ErrorAction SilentlyContinue"), "A task was left behind."


def as_a_browser_records(sound, to):
    import av
    with av.open(str(sound)) as a, av.open(str(to), "w") as b:
        track, even = b.add_stream("libopus", rate=48000), av.AudioResampler(format="s16", layout="mono", rate=48000)
        for f in [g for frame in a.decode(audio=0) for g in even.resample(frame)] + [None]:
            for bit in track.encode(f):
                b.mux(bit)


def ears(tmp):
    """A voice note goes in the inbox as sound, and can be found by what was said."""
    from ghostlight import extras, readers
    house = new_life(tmp)
    extras.ears(house.life)
    note = house.life.inbox / "voice note.wav"
    words = "The plumber came on Tuesday and fixed the kitchen tap. It cost ninety dollars."
    if WIN:
        say(powershell(f"Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.SetOutputToWaveFile('{note}'); $s.Speak('{words}'); $s.Dispose()"))
    else:
        subprocess.run(["espeak-ng", "-w", str(note), words], check=True)
    began = time.time()
    house.filing.run(by="test")
    job = house.lift.step(hearing=True)                                          # the way it goes with Ollama off
    assert job and job["state"] == "done", f"It couldn't be heard: {job}"
    say(f"Heard in {time.time() - began:.0f} s, start included.")
    text = " ".join(p.read_text(encoding="utf-8") for p in (house.life.root / "cabinet" / "text").rglob("*") if p.is_file())
    say("Heard:", re.sub(r"\s+", " ", text)[-200:])
    assert house.librarian.search("plumber kitchen"), "It can't be found by what was said."
    answer = tmp / "answer.webm"                                                 # the check-in's page records in this format
    as_a_browser_records(house.life.abs(house.ledger.value("SELECT path FROM documents")), answer)
    said = readers.listen(answer, house.life)
    say("Heard in the browser's own format:", said and said.text)
    assert said and "plumber" in said.text.lower()
    house.close()


def tunnel(_tmp):
    """The phone's tunnel: keys, the network it makes, and the website on it with its own certificate."""
    import builtins
    from ghostlight import extras
    from ghostlight.life import Life, default_root
    life = Life(default_root()).make_folders()
    answers = iter(["203.0.113.9", "My phone", ""])
    with mock.patch.object(builtins, "input", lambda *_: next(answers)), mock.patch.object(extras.os, "startfile", lambda *_: None, create=True):
        extras.phone(life)
    folder = life.root.parent / "runtime" / "tunnel"
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(folder / "Turn the tunnel on.ps1")], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=180)
    say((r.stdout + r.stderr).strip()[-400:])
    up = until(lambda: "10.77.0.1" in powershell("(Get-NetIPAddress -AddressFamily IPv4).IPAddress -join ' '"), 40)
    assert up, "The tunnel's address never came up: " + powershell("Get-NetAdapter | Format-Table | Out-String")
    pythonw = str(Path(sys.executable).with_name("pythonw.exe"))
    subprocess.Popen([pythonw, "-m", "ghostlight", "start", "--no-browser"], cwd=APP)
    port = life.get("website", "port")
    try:
        assert until(lambda: ask(port), 60), "Ghostlight didn't start."
        trust = ssl.create_default_context(cadata=ssl.DER_cert_to_PEM_cert((folder / "Ghostlight certificate.crt").read_bytes()))
        got = until(lambda: ask(port, host="10.77.0.1", secure=trust), 60)
        say("Through the tunnel's own address, with its certificate:", got and got.get("version"))
        assert got and got.get("version"), "The website doesn't answer on the tunnel."
        say(powershell("Get-NetFirewallRule -DisplayName 'Ghostlight*' | ForEach-Object { $_.DisplayName + ', ' + $_.Direction + ', ' + $_.Action }"))
    finally:
        ask(port, "POST", "/do/stop")
        wg = os.path.expandvars(r"%ProgramFiles%\WireGuard\wireguard.exe")
        subprocess.run([wg, "/uninstalltunnelservice", "ghostlight"])
        powershell("Get-NetFirewallRule -DisplayName 'Ghostlight*' | Remove-NetFirewallRule")


def outside(tmp):
    """The one helper that goes online: a page, a news list, a calendar, and SimpleFIN's made-up bank."""
    from ghostlight import outside as o
    place = tmp / "outside"
    place.mkdir()
    (place / "lists.toml").write_text("""
[[list]]
name = "Events"
kind = "page"
link = "https://www.python.org/events/python-events/"
[[list]]
name = "News"
kind = "news"
link = "https://blog.python.org/feeds/posts/default?alt=rss"
[[list]]
name = "Holidays"
kind = "calendar"
link = "https://calendar.google.com/calendar/ical/en.usa%23holiday%40group.v.calendar.google.com/public/basic.ics"
""", encoding="utf-8")
    page = urllib.request.urlopen(urllib.request.Request("https://beta-bridge.simplefin.org/info/developers", headers={"User-Agent": o.WHO}), timeout=60).read().decode("utf-8", "replace")
    token = re.search(r"aHR0cHM6[A-Za-z0-9+/=]{40,}", page)
    if token:
        o.connect_bank(place, token[0])
        raw = (place / "bank.key").read_bytes()
        assert b"https" not in raw or not WIN, "The bank's key isn't locked."
    r = subprocess.run([sys.executable, "-m", "ghostlight.outside", str(place)], capture_output=True, text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONPATH": str(APP), "PYTHONUTF8": "1"}, timeout=300)
    say(r.stdout.strip() or r.stderr[-600:])
    for f in sorted((place / "found").iterdir()):
        text = f.read_text(encoding="utf-8")
        say(f.name, len(text), text[:220].replace("\n", " | "))
    assert r.stdout.count("fetched") == 3, "Not every list came in."
    assert not token or (place / "found" / "balances.csv").exists(), "The made-up bank's balances didn't come in."


PARTS = [programs, backups, vault, private_room, ears, home_ai, other_ai, offline, with_the_computer, tunnel, outside]


def main():
    if os.environ.get("GHOSTLIGHT_THROWAWAY") != "yes":
        sys.exit(__doc__)
    want = sys.argv[1:] or [p.__name__ for p in PARTS]
    bad = []
    for part in PARTS:
        if part.__name__ not in want:
            continue
        print(f"\n== {part.__name__}: {part.__doc__}", flush=True)
        began = time.time()
        tmp = Path(tempfile.mkdtemp(prefix="ghostlight ")).resolve()
        try:
            part(tmp)
            print(f"== {part.__name__}: ok, {time.time() - began:.0f} s", flush=True)
        except Exception:
            traceback.print_exc(file=sys.stdout)
            print(f"== {part.__name__}: NOT OK, {time.time() - began:.0f} s", flush=True)
            bad.append(part.__name__)
    print(f"\n{dt.date.today()}: " + ("Every part held." if not bad else "These didn't hold: " + ", ".join(bad)))
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
