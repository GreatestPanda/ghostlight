#!/usr/bin/env python3
"""Stands in for Kopia, so the backup's own steps can be tested. It copies plainly and locks nothing."""
import json
import os
import shutil
import sys
from pathlib import Path

args = [a for a in sys.argv[1:] if not a.startswith("--config-file")]
conf = Path(next(a for a in sys.argv if a.startswith("--config-file")).split("=", 1)[1])
flag = lambda n: next((a.split("=", 1)[1] for a in args if a.startswith(f"--{n}=")), None)
words = [a for a in args if not a.startswith("--")]
with open(conf.with_name("calls.txt"), "a") as f:
    f.write(" ".join(args) + "\n")
if words[:2] == ["repository", "create"]:
    (Path(flag("path")) / "kopia.repository.f").write_text("made")
    conf.write_text(flag("path"))
elif words[:2] == ["repository", "connect"]:
    if os.environ.get("WRONG_PASSWORD"):
        sys.exit(1)
    conf.write_text(flag("path"))
elif words[:2] == ["repository", "disconnect"]:
    conf.unlink(missing_ok=True)
elif words[:2] == ["snapshot", "create"]:
    to = Path(conf.read_text()) / "kroot"
    if to.exists():
        shutil.rmtree(to, onexc=lambda f, p, e: (os.chmod(p, 0o700), f(p)))         # originals are read-only
    skip = {l.strip().strip("/") for l in (Path(words[2]) / ".kopiaignore").read_text().split("\n") if l.startswith("/")}
    shutil.copytree(words[2], to, ignore=lambda d, names: [n for n in names if (Path(d) / n).relative_to(words[2]).as_posix() in skip or n == ".git"])
    old = to.parent / "old"
    n = len(list(old.glob("*"))) + 1
    shutil.copytree(to, old / f"k{n}")
    files = sum(p.is_file() for p in to.rglob("*"))
    (to.parent / f"shot {n}.json").write_text(json.dumps({"id": f"s{n}", "startTime": f"2026-12-{n:02d}T20:00:00Z", "rootEntry": {"obj": f"old/k{n}", "summ": {"files": files, "size": 1234}}}))
    print(json.dumps({"id": "s1", "rootEntry": {"obj": "kroot", "summ": {"files": files, "size": 1234}}}))
elif words[:2] == ["snapshot", "list"]:
    print(json.dumps([json.loads(p.read_text()) for p in sorted(Path(conf.read_text()).glob("shot *.json"))]))
elif words[:2] == ["snapshot", "verify"]:
    sys.exit(1 if os.environ.get("BAD_DRIVE") else 0)
elif words[0] == "restore":
    what = Path(conf.read_text()) / words[1]
    if not what.exists():
        sys.exit(1)
    if what.is_dir():
        shutil.copytree(what, words[2], dirs_exist_ok=True)
        sys.exit(0)
    shutil.copy(what, words[2])
    if os.environ.get("BAD_RESTORE"):
        os.chmod(words[2], 0o644)
        Path(words[2]).write_text("rotten")
