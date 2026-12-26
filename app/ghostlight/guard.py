"""Nothing phones home.

Once shut() has run, this process can only reach programs on this same computer. Python itself checks
every connection before it's made, and the check can't be taken off again.
The one helper that goes online (outside.py) runs as its own process, and stay_in() keeps it out of
every folder but its own.
"""
import ipaddress
import os
import sys
from pathlib import Path

_shut, _rooms, _doing = False, None, False


class Blocked(OSError):
    pass


def _is_home(host):
    host = str(host).split("%")[0]
    if host in ("localhost", ""):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def _watch(event, args):
    if _shut and event in ("socket.connect", "socket.sendto", "socket.sendmsg"):
        address = args[1] if len(args) > 1 else None
        if isinstance(address, tuple) and not _is_home(address[0]):
            raise Blocked(f"Ghostlight doesn't go online. Blocked: {address[0]}")
    elif _shut and event == "socket.getaddrinfo" and args and args[0] is not None:
        host = args[0].decode("ascii", "replace") if isinstance(args[0], bytes) else args[0]
        if not _is_home(host) and not _own_address(host):
            raise Blocked(f"Ghostlight doesn't go online. Blocked: {host}")
    elif _rooms is not None and event in ("open", "os.listdir", "os.scandir", "os.remove", "os.rename", "os.mkdir", "shutil.copyfile", "sqlite3.connect"):
        _stay(args)


def _own_address(host):
    """A plain number is only being looked up so this program can listen on it. Nothing gets sent."""
    try:
        ipaddress.ip_address(host.split("%")[0])
        return True
    except ValueError:
        return False


def _stay(args):
    global _doing
    if _doing or not args or not isinstance(args[0], (str, bytes, os.PathLike)):
        return
    _doing = True
    try:
        where = os.path.normcase(os.path.realpath(os.fsdecode(args[0])))
        if not any(where.rstrip(os.sep) == r or where.startswith(r + os.sep) for r in _rooms):
            raise Blocked("That folder isn't open to this program.")
    finally:
        _doing = False


_on = False


def _start():
    global _on
    if not _on:
        sys.addaudithook(_watch)
        _on = True


def shut():
    """From here on, only this computer can be reached."""
    global _shut
    for name in ("http_proxy", "https_proxy", "all_proxy"):          # a proxy on this computer would be a way around
        os.environ.pop(name, None), os.environ.pop(name.upper(), None)
    _shut = True
    _start()


def stay_in(*folders):
    """From here on, only these folders can be opened, besides Python's own."""
    global _rooms
    own = [sys.prefix, sys.base_prefix, sys.exec_prefix, os.path.dirname(os.__file__), str(Path(__file__).resolve().parents[1]), os.devnull]
    own += [p for p in sys.path if p and os.path.isdir(p)] + [p for p in ("/etc/ssl", "/etc/ca-certificates", "/usr/share/zoneinfo", "/usr/share/ca-certificates", "/etc/hosts", "/etc/resolv.conf", "/etc/nsswitch.conf", "/etc/localtime") if os.path.exists(p)]
    _rooms = tuple(dict.fromkeys(os.path.normcase(os.path.realpath(p)).rstrip(os.sep) for p in [*own, *map(str, folders)]))     # R:\\ counts as R:
    _start()


def is_shut():
    return _shut
