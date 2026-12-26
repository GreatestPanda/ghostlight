"""Every change to the notes can be undone.

The notes folder keeps its own history in the standard Git format, so any Git program can read it.
Nothing is ever sent anywhere.
"""
import datetime as dt
import threading
import time

_lock = threading.Lock()
WHO = b"Ghostlight <ghostlight@localhost>"


def _repo(root):
    from dulwich.repo import Repo
    root.mkdir(parents=True, exist_ok=True)
    if not (root / ".git").exists():
        repo = Repo.init(str(root))
        (root / ".git" / "info").mkdir(exist_ok=True)
        (root / ".git" / "info" / "exclude").write_text(".obsidian/\n*.new\n", encoding="utf-8")
        return repo
    return Repo(str(root))


def _commit(repo, message):
    now = time.time()
    zone = int((dt.datetime.now().astimezone().utcoffset() or dt.timedelta()).total_seconds())
    keep = dict(message=message.encode("utf-8"), committer=WHO, author=WHO,
                commit_timestamp=now, commit_timezone=zone, author_timestamp=now, author_timezone=zone, sign=False)
    if hasattr(repo, "get_worktree"):
        return repo.get_worktree().commit(**keep)
    return repo.do_commit(**keep)


def _stage(repo, paths):
    paths = [p.encode("utf-8") for p in paths]
    if hasattr(repo, "get_worktree"):
        repo.get_worktree().stage(paths)
    else:
        repo.stage(paths)


def save(root, paths, message):
    """Keep these notes as they are now. Returns the change's id, or None when nothing changed."""
    paths = sorted(set(paths))
    if not paths:
        return None
    with _lock:
        repo = _repo(root)
        try:
            _stage(repo, paths)
            try:
                before = repo[repo.head()].tree
            except KeyError:
                before = None
            if before is not None and repo.open_index().commit(repo.object_store) == before:
                return None
            return _commit(repo, message).decode()
        finally:
            repo.close()


def save_hand_edits(root, message="Changed by hand"):
    """Anything typed in Obsidian since last time joins the history before a program touches it."""
    with _lock:
        repo = _repo(root)
        try:
            index = repo.open_index()
            known = {p.decode("utf-8", "surrogateescape"): e for p, e in index.items()}
        finally:
            repo.close()
    changed, here = [], set()
    for path in root.rglob("*.md"):
        rel = path.relative_to(root).as_posix()
        if rel.startswith("."):
            continue
        here.add(rel)
        e = known.get(rel)
        st = path.stat()
        if e is None or e.size != st.st_size or int(e.mtime[0] if isinstance(e.mtime, tuple) else e.mtime) != int(st.st_mtime):
            changed.append(rel)
    changed += [p for p in known if p.endswith(".md") and p not in here]
    return save(root, changed, message) if changed else None


def versions(root, rel, limit=30):
    """Older versions of one note: [(id, when, message)]."""
    with _lock:
        repo = _repo(root)
        try:
            repo.head()
        except KeyError:
            repo.close()
            return []
        try:
            out = []
            for entry in repo.get_walker(paths=[rel.encode("utf-8")], max_entries=limit):
                c = entry.commit
                out.append((c.id.decode(), dt.datetime.fromtimestamp(c.commit_time).isoformat(), c.message.decode("utf-8", "replace").strip()))
            return out
        finally:
            repo.close()


def old_text(root, rel, change):
    from dulwich.object_store import tree_lookup_path
    with _lock:
        repo = _repo(root)
        try:
            tree = repo[change.encode()].tree
            _, sha = tree_lookup_path(repo.object_store.__getitem__, tree, rel.encode("utf-8"))
            return repo[sha].data.decode("utf-8")
        except KeyError:
            return None
        finally:
            repo.close()


def before(root, rel, change):
    """The note as it was just before a change, or None if that change created it."""
    with _lock:
        repo = _repo(root)
        try:
            parents = repo[change.encode()].parents
            parent = parents[0].decode() if parents else None
        finally:
            repo.close()
    return old_text(root, rel, parent) if parent else None
