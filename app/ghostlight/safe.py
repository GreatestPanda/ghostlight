"""The safe and the private room's lock.

Ghostlight never reads the safe and never sees a passphrase. It only starts the program that asks for one:
KeePassXC for the passwords, VeraCrypt for the private room. Both ask in their own window.
"""
import os
import subprocess
import sys
from pathlib import Path

from .readers import find_program, quiet_window

ROOM_MARK = "ghostlight-room.txt"


class Safe:
    def __init__(self, house):
        self.house, self.life = house, house.life
        self.room_process, self.pretend_open = None, False

    # ---------------------------------------------------------------- passwords
    def keepassxc(self):
        return find_program(self.life.get("safe", "keepassxc"), ("keepassxc", "KeePassXC"), (r"%ProgramFiles%\KeePassXC\KeePassXC.exe", r"%LOCALAPPDATA%\Programs\KeePassXC\KeePassXC.exe"))

    def password_file(self):
        return next(iter(sorted(self.life.safe.glob("*.kdbx"))), None)

    def open_safe(self):
        """Hands the locked file to KeePassXC. The passphrase and key file go into its own window."""
        exe, file = self.keepassxc(), self.password_file()
        if not exe:
            return "KeePassXC isn’t installed yet."
        subprocess.Popen([exe] + ([str(file)] if file else []), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
        return "KeePassXC is open on the computer." if file else "KeePassXC is open. Make a new file there and save it in life, safe, under a dull name."

    # ---------------------------------------------------------------- the private room's lock
    def veracrypt(self):
        return find_program(self.life.get("safe", "veracrypt"), ("veracrypt", "VeraCrypt"), (r"%ProgramFiles%\VeraCrypt\VeraCrypt.exe",))

    def volume(self):
        said = self.life.get("safe", "room_volume")
        return Path(said) if said else self.life.room / "room.hc"

    def pretend_room(self):
        """The made-up life gets an unlocked stand-in, so the room can be tried without VeraCrypt."""
        return self.life.room / "made-up room" if self.life.is_demo() else None

    def room_is_set_up(self):
        return self.volume().exists() or bool(self.pretend_room())

    def room_place(self):
        """Where the opened room shows up."""
        if self.pretend_room():
            return self.pretend_room()
        letter = (self.life.get("safe", "room_letter") or "R").strip(": \\")[:1].upper()
        return Path(f"{letter}:\\") if os.name == "nt" else Path("/media") / f"ghostlight-{letter.lower()}"

    def room_is_open(self):
        if self.pretend_room():
            return self.pretend_open
        try:
            return self.room_place().exists() and (os.name == "nt" or os.path.ismount(self.room_place()))
        except OSError:
            return False

    def open_room(self):
        """VeraCrypt asks for the passphrase in its own window. No history, no remembered passphrase."""
        if self.pretend_room():
            self.pretend_room().mkdir(parents=True, exist_ok=True)
            self.pretend_open = True
            return ""
        exe, vol, place = self.veracrypt(), self.volume(), self.room_place()
        if not exe:
            return "VeraCrypt isn’t installed yet."
        if not vol.exists():
            return "The room’s locked file doesn’t exist yet."
        if self.room_is_open():
            return ""
        if os.name == "nt":
            args = [exe, "/v", str(vol), "/l", place.drive[:1], "/h", "n", "/c", "n", "/q"]
        else:
            args = [exe, str(vol), str(place)]
        subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
        return ""

    def close_room(self):
        """Stop the room's own program first, then lock the volume."""
        self.stop_room_program()
        self.pretend_open = False
        if self.pretend_room() or not self.room_is_open():
            return
        exe, letter = self.veracrypt(), self.room_place().drive[:1]
        if exe and os.name == "nt":
            for switch in ("/u", "/d"):                          # /d is the older name for the same thing
                subprocess.run([exe, switch, letter, "/w", "/q", "/s"], timeout=60, **quiet_window())
                if not self.room_is_open():
                    return
        elif exe:
            subprocess.run([exe, "-d", str(self.room_place())], timeout=60)

    def new_volume(self):
        """VeraCrypt's own maker, for the first time."""
        exe = self.veracrypt()
        maker = Path(exe).with_name("VeraCrypt Format.exe") if exe else None
        if not maker or not maker.exists():
            return "VeraCrypt isn’t installed yet."
        subprocess.Popen([str(maker)], close_fds=True)
        return f"Save the locked file as {self.volume()}"

    # ---------------------------------------------------------------- the room's own program
    def start_room_program(self):
        """The private room runs apart from everything else. It's told where the inbox is, and nothing more."""
        if self.room_process and self.room_process.poll() is None:
            return True
        if not self.room_is_open():
            return False
        door = self.life.room / "left at the door"
        door.mkdir(parents=True, exist_ok=True)
        args = [sys.executable, "-m", "ghostlight.room", "--place", str(self.room_place()), "--inbox", str(self.life.inbox / "from the private room"), "--door", str(door), "--settings", str(self.life.settings_file), "--port", str(self.life.get("website", "room_port")), "--main", str(self.life.get("website", "port"))]
        if self.pretend_room():
            args.append("--made-up")
        env = {**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1])}
        self.room_process = subprocess.Popen(args, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=str(Path(__file__).resolve().parents[1]), **quiet_window())
        return True

    def stop_room_program(self):
        if self.room_process and self.room_process.poll() is None:
            self.room_process.terminate()
            try:
                self.room_process.wait(8)
            except subprocess.TimeoutExpired:
                self.room_process.kill()
        self.room_process = None
