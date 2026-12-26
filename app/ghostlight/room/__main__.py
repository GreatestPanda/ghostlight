"""Starts the private room's own small website. It's told four places and can open nothing else."""
import argparse
import os
import signal
import threading
from pathlib import Path

from .. import guard
from ..home_ai import HomeAI
from ..web.serve import No, SendFile, Site

HERE = Path(__file__).resolve().parents[1] / "web" / "static"


class Bare:
    """The few settings the room needs, without the rest of the life."""

    def __init__(self, settings_file, logs):
        from .. import settings
        self.settings, self.logs, self.root = settings.load(settings_file), logs, settings_file.parent

    def get(self, section, key):
        return self.settings[section][key]


def main():
    p = argparse.ArgumentParser()
    for n in ("place", "inbox", "door", "settings"):
        p.add_argument(f"--{n}", type=Path, required=True)
    p.add_argument("--port", type=int)
    p.add_argument("--main", type=int)
    p.add_argument("--made-up", action="store_true")
    a = p.parse_args()
    bare = Bare(a.settings, a.place)
    runtime = a.settings.resolve().parent.parent / "runtime"
    guard.shut()
    a.inbox.mkdir(parents=True, exist_ok=True)
    guard.stay_in(a.place, a.inbox, a.door, runtime / "whisper", runtime / "tunnel")
    from ..readers import listen
    from .confidante import Confidante
    log = lambda t: None                                         # nothing about the room is ever logged outside it
    ai = HomeAI(bare, log)
    room = Confidante(a.place, a.inbox, a.door, ai, lambda f: listen(f, bare), log=log)
    ears = runtime / "whisper"

    def now(*_):
        call = room.call()
        return {"today": room.today(), "made_up": a.made_up, "person": room.person(), "call": call, "lines": room.waiting_lines(), "ask_about": room._read("ask about.json", []), "list": room.list(), "pages": room.pages()[:200], "thinking": bool(room.thinking), "heavy": bool(call and call.get("heavy")),
                "ai": bool(ai.up() and ai.pick("confidante")), "ears": ears.exists() and any((p / "model.bin").exists() for p in ears.glob("*")), "main": a.main or bare.get("website", "port"), "parts": ["Home", "Paperwork", "Health", "People", "Money", "Work", "Learning"]}

    def page(rest, _q):
        kind, _, name = rest.partition("/")
        text = room.page(kind, name)
        if text is None:
            raise No("That page isn’t here.", 404)
        return {"text": text}

    def sound(rest, _q):
        file = (a.place / "sound" / rest).resolve()
        if (a.place / "sound").resolve() not in file.parents or not file.is_file():
            raise No("That isn’t here.", 404)
        return SendFile(file)

    def person(x):
        if not str(x.get("name") or "").strip() or not str(x.get("number") or "").strip():
            raise No("Both a name and a number, please.")
        room.set_person(x["name"], x["number"])

    def heard(x):
        ending = {"audio/mp4": ".m4a", "audio/ogg": ".ogg", "audio/wav": ".wav"}.get(x.get("kind", "").split(";")[0], ".webm")
        room.sound(str(x["part"])[:40], str(x["ask"])[:400], x["read"], ending)

    does = {
        "person": person, "begin": lambda x: room.begin(), "answer": lambda x: {"heavy": room.answer(str(x["part"])[:40], str(x["ask"])[:400], str(x.get("text") or "")[:20000])}, "sound": heard, "finish": lambda x: room.finish(x) and None,
        "line": lambda x: room.decide(x["day"], x["id"], bool(x.get("go")), x.get("text")), "topic": lambda x: room.set_topic(str(x.get("topic") or ""), x.get("goes") or ""), "own-line": lambda x: room.hand_over([f"- {str(x.get('text') or '').strip()[:200]}"] if str(x.get("text") or "").strip() else []),
        "write": lambda x: {"heavy": room.write(str(x.get("text") or ""))}, "think": lambda x: room._later(lambda: room.think(x.get("day") or room.today())),
    }
    site = Site(a.port or bare.get("website", "room_port"), HERE, {"/": "room.html"}, {"now": now, "page": page, "sound": sound, "there": lambda *_: {"ok": True}}, does)
    site.open()
    tunnel, keys = bare.get("website", "tunnel_address"), runtime / "tunnel"
    if tunnel and (keys / "site.pem").exists():
        try:
            site.open(tunnel, (str(keys / "site.pem"), str(keys / "site.key")))
        except OSError:
            pass
    done = threading.Event()
    for s in (signal.SIGINT, signal.SIGTERM):
        signal.signal(s, lambda *_: done.set())
    while not done.wait(1):
        if not a.place.exists():                                 # the lock closed: stop at once, and keep nothing
            break
    site.close()
    os._exit(0)


if __name__ == "__main__":
    main()
