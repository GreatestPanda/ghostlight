"""The linked notes: one Markdown file per card, person, place, thing, project, goal and contract.

They're plain text files. Obsidian opens the folder as it is, and so does any text editor.
Ghostlight only rewrites the part between its own two marks, so anything typed by hand stays.
"""
import re
import threading

START, END = "<!-- ghostlight: everything between these two marks is rewritten -->", "<!-- ghostlight: end -->"
FOLDERS = {"who": "people", "where": "places", "thing": "things", "project": "projects", "matter": "matters"}
TITLES = {"who": "Person", "where": "Place", "thing": "Thing", "project": "Project", "matter": "Open matter"}


# ---------------------------------------------------------------- the lines at the top of a note
def _unquote(v):
    v = v.strip()
    if len(v) > 1 and v[0] == v[-1] == '"':
        return re.sub(r"\\(.)", r"\1", v[1:-1])
    if len(v) > 1 and v[0] == v[-1] == "'":
        return v[1:-1].replace("''", "'")
    return v


def _value(v):
    v = v.strip()
    if v.startswith("[") and v.endswith("]") and not v.startswith("[["):
        inner = v[1:-1].strip()
        return [_unquote(p) for p in re.findall(r'"(?:\\.|[^"\\])*"|\'(?:\'\'|[^\'])*\'|[^,]+', inner) if p.strip()] if inner else []
    v2 = _unquote(v)
    if v2 is v or v2 == v:
        if v in ("true", "false"):
            return v == "true"
    return v2


def split(text):
    """(top lines as a dict, body)."""
    text = text.replace("\r\n", "\n").lstrip("\ufeff")
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---", 4)
    if end < 0:
        return {}, text
    top, key = {}, None
    for line in text[4:end].split("\n"):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        item = re.match(r"\s*-\s+(.*)$", line)
        pair = re.match(r"([A-Za-z_][\w \-]*?):(?:\s+(.*))?$", line)
        if item and key is not None and not pair:
            if not isinstance(top.get(key), list):
                top[key] = []
            top[key].append(_unquote(item[1]))
        elif pair:
            key = pair[1]
            top[key] = _value(pair[2]) if pair[2] and pair[2].strip() else ""
    return top, text[end + 4:].lstrip("\n")


def _write_value(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if v is None:
        return ""
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(_write_value(str(x)) if re.search(r'[\[\],"]', str(x)) or not str(x) else str(x) for x in v) + "]"
    v = str(v).replace("\n", " ")
    if v == "" or re.search(r'^[\s\[\]{}&*!|>%@`"\'#,?:\-]|: |\s#|\s$|^(true|false|null|yes|no)$', v, re.I):
        return '"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return v


def join(top, body):
    lines = ["---"] + [f"{k}: {_write_value(v)}".rstrip() for k, v in top.items()] + ["---", ""]
    return "\n".join(lines) + body.strip("\n") + "\n"


def link(name):
    return f"[[{name}]]"


def unlink(value):
    """'[[Dana Cole]]' or '[[Dana Cole|Dana]]' as a plain name."""
    m = re.match(r"\[\[([^\]|#]+)", str(value).strip())
    return m[1].strip() if m else str(value).strip()


def safe_name(name, limit=90):
    """A name every computer accepts as a file name, and Obsidian as a link."""
    name = re.sub(r'[\\/:*?"<>|#^\[\]\x00-\x1f]', " ", str(name))
    name = re.sub(r"\s+", " ", name).strip(" .")
    if re.fullmatch(r"(?i)(con|prn|aux|nul|com\d|lpt\d)", name):
        name += " note"
    return name[:limit].strip(" .") or "Untitled"


class Notes:
    def __init__(self, life):
        self.life, self.root = life, life.notes
        self._mine = threading.local()

    @property
    def touched(self):
        """The notes this thread has written since it last saved them to the history."""
        if not hasattr(self._mine, "touched"):
            self._mine.touched = set()
        return self._mine.touched

    def read(self, rel):
        path = self.root / rel
        return split(path.read_text(encoding="utf-8")) if path.exists() else ({}, "")

    def write(self, rel, top, body):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        text = join(top, body)
        if path.exists() and path.read_text(encoding="utf-8") == text:
            return False
        fresh = path.with_name(path.name + ".new")
        fresh.write_text(text, encoding="utf-8", newline="\n")
        fresh.replace(path)
        self.touched.add(rel)
        return True

    def write_text(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists() and path.read_text(encoding="utf-8") == text:
            return False
        fresh = path.with_name(path.name + ".new")
        fresh.write_text(text, encoding="utf-8", newline="\n")
        fresh.replace(path)
        self.touched.add(rel)
        return True

    def put_block(self, body, block):
        """Swap in Ghostlight's own part and leave the rest of the note alone."""
        block = f"{START}\n{block.strip()}\n{END}"
        if START in body and END in body:
            before, rest = body.split(START, 1)
            return before + block + rest.split(END, 1)[1]
        return (body.rstrip("\n") + "\n\n" if body.strip() else "") + block + "\n"

    def files(self, folder):
        base = self.root / folder
        return sorted(p.relative_to(self.root).as_posix() for p in base.glob("*.md")) if base.exists() else []
