"""Ghostlight from the command line. Every job here also runs by itself or has a button on the website.

  python -m ghostlight                start it and open the website
  python -m ghostlight tonight        file what's in the inbox now
  python -m ghostlight find WORDS     search everything on file
  python -m ghostlight today          the day's jobs and what's due
  python -m ghostlight backup home    back up to the drive at home (or: far)
  python -m ghostlight bring-back home   put damaged or lost originals back from that drive
  python -m ghostlight check          check every original for damage
  python -m ghostlight rebuild        build the search index again from what's on file
  python -m ghostlight redo           have the newest model write every card again, except checked ones
  python -m ghostlight try            open the made-up life
  python -m ghostlight stop           stop it
"""
import argparse
import os
import signal
import sys
import threading
import time
import webbrowser
from pathlib import Path

from . import __version__, guard
from .life import Life, default_root


def ghost():
    file = Path(__file__).with_name("web") / "static" / "ghost.txt"
    return file.read_text(encoding="utf-8").rstrip("\n") if file.exists() else "Ghostlight"


def already_running(port):
    import http.client
    try:
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
        c.request("GET", "/now", headers={"Host": f"127.0.0.1:{port}"})
        return b'"version"' in c.getresponse().read()
    except (OSError, http.client.HTTPException):
        return False


def at_desk():
    """Whether this can open windows. On Windows, a program started before anyone signs in can't."""
    if os.name != "nt":
        return True
    import ctypes
    n = ctypes.c_ulong()
    ctypes.windll.kernel32.ProcessIdToSessionId(os.getpid(), ctypes.byref(n))
    return n.value != 0


def tell(port, what="stop"):
    """Asks the Ghostlight that's running to stop. Returns what it said, or nothing."""
    import http.client
    import json
    try:
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        if what == "stop":
            c.request("POST", "/do/stop", "{}", {"Host": f"127.0.0.1:{port}", "Content-Type": "application/json", "X-Ghostlight": "1"})
        else:
            c.request("GET", "/now", headers={"Host": f"127.0.0.1:{port}"})
        return json.loads(c.getresponse().read())
    except (OSError, ValueError, http.client.HTTPException):
        return {}


def wait_until_gone(port):
    for _ in range(60):
        if not already_running(port):
            return True
        time.sleep(0.5)
    return False


def start(root, open_browser=True, port=None):
    """The whole thing: the website, the clock and the home AI's work, until it's told to stop."""
    guard.shut()
    life = Life(root)
    if port:
        life.settings["website"]["port"] = port
        life.settings["website"]["room_port"] = port + 1
    port = life.get("website", "port")
    if at_desk() and tell(port, "now").get("desk") is False:          # the one that started before sign-in hands over to this one
        tell(port)
        wait_until_gone(port)
    if already_running(port):
        print(f"Ghostlight is already on, at http://localhost:{port}")
        if open_browser:
            webbrowser.open(f"http://localhost:{port}")
        return
    from .house import House
    from .scheduler import Scheduler
    from .web.rooms import Rooms
    house = House(life)
    clock = Scheduler(house, outside=not life.is_demo())
    rooms, done = Rooms(house, clock), threading.Event()
    site = rooms.site()
    site.open()
    tunnel = life.get("website", "tunnel_address")
    keys = life.root.parent / "runtime" / "tunnel"
    if tunnel and (keys / "site.pem").exists():
        try:
            site.open(tunnel, (str(keys / "site.pem"), str(keys / "site.key")))
        except OSError as e:
            house.log(f"the phone's tunnel isn't up: {e}")
            clock.later_open = lambda: site.open(tunnel, (str(keys / "site.pem"), str(keys / "site.key")))
    rooms.stop = done.set
    clock.rooms = rooms
    for s in (signal.SIGINT, signal.SIGTERM):
        signal.signal(s, lambda *_: done.set())
    clock.start()
    if sys.stdout and sys.stdout.isatty() or os.environ.get("GHOSTLIGHT_SAY"):
        print(ghost())
        print(f"\n  The light is on. http://localhost:{port}\n  {'This is the made-up life. ' if life.is_demo() else ''}To stop: close this window, or use Stop in Settings.\n", flush=True)
    if open_browser:
        webbrowser.open(f"http://localhost:{port}")
    try:
        while not done.wait(1):
            pass
    finally:
        house.safe.close_room()
        clock.stop()
        site.close()
        house.close()


def run(a, root):
    if a.job == "start":
        return start(root, not a.no_browser, a.port)
    from . import demo
    place = a.life or default_root().parent / "made-up life" / "life"
    if not (place / demo.SIGN).exists() or "new" in a.words:
        print("Setting up the made-up life. This takes a few seconds.")
        demo.make(place)
    return start(place, not a.no_browser, a.port or 8420)


def couldnt(e, root):
    """Ghostlight has no window of its own, so a start that fails has to say so out loud."""
    import errno
    import traceback
    text = f"{type(e).__name__}: {e}"
    if isinstance(e, OSError) and (e.errno in (errno.EADDRINUSE, errno.EACCES) or getattr(e, "winerror", 0) in (10013, 10048)) and not e.filename:
        text = "Another program is using Ghostlight's place on this computer. Change port in life\\settings.toml, under [website], then start it again."
    where = Path(root) / "logs" / "it did not start.txt"
    try:
        where.parent.mkdir(parents=True, exist_ok=True)
        where.write_text(f"{time.strftime('%Y-%m-%d %H:%M:%S')}\n\n{text}\n\n{traceback.format_exc()}", encoding="utf-8")
    except OSError:
        pass
    if sys.stderr:
        traceback.print_exc()
    elif os.name == "nt" and at_desk():
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, f"Ghostlight couldn't start.\n\n{text}\n\nThe details are in {where}", "Ghostlight", 0x10)


def main():
    p = argparse.ArgumentParser(prog="ghostlight", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("job", nargs="?", default="start")
    p.add_argument("words", nargs="*")
    p.add_argument("--life", type=Path, default=None, help="the life folder, if it isn't the usual one")
    p.add_argument("--port", type=int, default=None)
    p.add_argument("--no-browser", action="store_true")
    p.add_argument("--wait", action="store_true", help="keep the window open at the end")
    p.add_argument("--version", action="version", version=__version__)
    a = p.parse_args()
    root = a.life or default_root()
    if a.job in ("start", "try"):
        try:
            return run(a, root)
        except Exception as e:
            couldnt(e, root)
            sys.exit(1)
    if a.job == "stop":
        ports = [a.port] if a.port else [Life(root).get("website", "port"), 8420]
        stopped = [p for p in ports if tell(p).get("ok")]
        for p in stopped:
            wait_until_gone(p)
        print("Stopped." if stopped else "It wasn't running.")
        return
    guard.shut()
    from .house import House
    house = House(root)
    code = 0
    try:
        if a.job == "tonight":
            said = house.filing.run(by="by hand")
            print(f"{said['filed']} filed. {said['held']} held. {said['twice']} already here.")
            for name, why in said["trouble"]:
                print(f"  {name}: {why}")
        elif a.job == "find":
            house.catch_up()
            for r in house.librarian.search(" ".join(a.words)):
                print(f"{r['when'] or '          '}  {r['title']}\n            {r['bit'].replace('⟦', '').replace('⟧', '')}")
        elif a.job == "today":
            for m in house.jobs.mix():
                print(f"{'[x]' if m['state'] == 'done' else '[ ]'} {m['what']} ({m['part']}, {m['minutes']} min)")
            for q in house.jobs.coming_up(6):
                print(f"    {q['on_date']}  {q['what']}")
        elif a.job == "backup":
            code = 0 if house.backups.run((a.words or ["home"])[0]) else 1
        elif a.job == "bring-back":
            code = 0 if house.backups.bring_back((a.words or ["home"])[0]) else 1
        elif a.job == "check":
            found = house.filing.check_originals()
            house.watchdog.originals(found)
            print(f"{found['files']} originals. {len(found['changed'])} changed, {len(found['gone'])} missing, {len(found['moved'])} moved and found again.")
        elif a.job == "rebuild":
            print(f"{house.rebuild_index()} things can be searched.")
        elif a.job == "redo":
            print(f"{house.lift.redo_with(sample=int(a.words[0]) if a.words else None)} papers are in line. They're read at night.")
        else:
            p.print_help()
            code = 2
    finally:
        house.close()
    if a.wait:
        input("\nPress Enter to close this window.")
    time.sleep(0)
    sys.exit(code)


if __name__ == "__main__":
    main()
