"""Finding things: any word, with every AI off, and by meaning when the home AI is on.

This index can always be rebuilt from the archive, so it isn't backed up.
"""
import array
import math
import re
import sqlite3
import threading

SCHEMA = """
CREATE TABLE IF NOT EXISTS passages(id INTEGER PRIMARY KEY, owner TEXT, doc INTEGER, kind TEXT, area TEXT, title TEXT, page INTEGER, body TEXT);
CREATE INDEX IF NOT EXISTS passages_owner ON passages(owner);
CREATE VIRTUAL TABLE IF NOT EXISTS words USING fts5(title, body, content='passages', content_rowid='id', tokenize='porter unicode61 remove_diacritics 2');
CREATE TRIGGER IF NOT EXISTS passages_in AFTER INSERT ON passages BEGIN INSERT INTO words(rowid, title, body) VALUES (new.id, new.title, new.body); END;
CREATE TRIGGER IF NOT EXISTS passages_out AFTER DELETE ON passages BEGIN INSERT INTO words(words, rowid, title, body) VALUES('delete', old.id, old.title, old.body); END;
CREATE TABLE IF NOT EXISTS meanings(passage INTEGER PRIMARY KEY, model TEXT, v BLOB);
"""
STOP = set("""a about above after again all also am an and any are as at be been before being below between both but by can could did do does
doing down each few for from further had has have having he her here hers him his how i if in into is it its just me more most my no nor not
now of off on once only or other our out over own same she should so some such than that the their them then there these they this those
through to too under until up us very was we were what when where which while who whom why will with would you your got get much many last
did went tell show find give say said""".split())


def pieces(text, size=900, lap=150):
    """Cut text into passages at paragraph and sentence ends. Yields (page, passage)."""
    page = 1
    for block in re.split(r"(?m)^\[page (\d+)\]$", text):
        if block.isdigit():
            page = int(block)
            continue
        block = block.strip()
        while block:
            if len(block) <= size + lap:
                yield page, block
                break
            cut = max(block.rfind("\n\n", 0, size), block.rfind("\n", size // 2, size), block.rfind(". ", size // 2, size) + 1)
            cut = cut if cut > size // 3 else (block.rfind(" ", 0, size) if block.rfind(" ", 0, size) > 0 else size)
            yield page, block[:cut].strip()
            back = block.rfind(" ", 0, max(1, cut - lap))
            block = block[max(back, 1 if cut <= lap else cut - lap):].strip() if cut > lap else block[cut:].strip()


class Index:
    def __init__(self, file):
        self.file = file
        self._local = threading.local()
        self.lock = threading.RLock()
        with self.lock:
            self.db.executescript(SCHEMA)
            self.db.commit()
        self._cache = None

    @property
    def db(self):
        db = getattr(self._local, "db", None)
        if db is None:
            self.file.parent.mkdir(parents=True, exist_ok=True)
            db = sqlite3.connect(self.file, timeout=60)
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("PRAGMA synchronous=NORMAL")
            self._local.db = db
        return db

    def close(self):
        db = getattr(self._local, "db", None)
        if db is not None:
            db.close()
            self._local.db = None

    # ---- putting things in
    def put(self, owner, text, title="", doc=None, kind="document", area="unsorted"):
        """Replace everything this owner had before."""
        with self.lock:
            self.take_out(owner, commit=False)
            for page, body in pieces(text):
                self.db.execute("INSERT INTO passages(owner, doc, kind, area, title, page, body) VALUES(?,?,?,?,?,?,?)",
                                (owner, doc, kind, area, title, page, body))
            if not text.strip() and title:
                self.db.execute("INSERT INTO passages(owner, doc, kind, area, title, page, body) VALUES(?,?,?,?,?,?,?)",
                                (owner, doc, kind, area, title, 0, ""))
            self.db.commit()
            self._cache = None

    def take_out(self, owner, commit=True):
        with self.lock:
            self.db.execute("DELETE FROM meanings WHERE passage IN (SELECT id FROM passages WHERE owner=?)", (owner,))
            self.db.execute("DELETE FROM passages WHERE owner=?", (owner,))
            if commit:
                self.db.commit()
                self._cache = None

    def set_area(self, doc, area):
        with self.lock:
            self.db.execute("UPDATE passages SET area=? WHERE doc=?", (area, doc))
            self.db.commit()

    # ---- by word
    @staticmethod
    def terms(question):
        phrases = re.findall(r'"([^"]+)"', question)
        words = [w for w in re.findall(r"[\w'’\-]+", re.sub(r'"[^"]*"', " ", question)) if w.lower().strip("'’-") not in STOP and len(w.strip("'’-")) > 1]
        return phrases, words

    def by_word(self, question, limit=20, areas=None, kinds=None, every=False):
        phrases, words = self.terms(question)
        if not phrases and not words:
            words = [w for w in re.findall(r"\w+", question)][:8]
        quote = lambda t: '"' + t.replace('"', '""') + '"'
        parts = [quote(p) for p in phrases] + [quote(w) + ("*" if len(w) > 3 else "") for w in words]
        if not parts:
            return []
        where, args = "", []
        if areas:
            where += f" AND p.area IN ({','.join('?' * len(areas))})"
            args += list(areas)
        if kinds:
            where += f" AND p.kind IN ({','.join('?' * len(kinds))})"
            args += list(kinds)
        sql = f"""SELECT p.*, bm25(words, 3.0, 1.0) AS rank, snippet(words, 1, '⟦', '⟧', ' … ', 24) AS bit
                  FROM words JOIN passages p ON p.id = words.rowid WHERE words MATCH ?{where} ORDER BY rank LIMIT ?"""
        for glue in ((" AND ",) if every else (" AND ", " OR ")):
            try:
                rows = [dict(r) for r in self.db.execute(sql, [glue.join(parts)] + args + [limit])]
            except sqlite3.OperationalError:
                rows = []
            if rows and (every or len(rows) >= min(5, limit) or glue == " OR " or len(parts) == 1):
                return rows
        return rows

    # ---- by meaning
    def without_meaning(self, model, limit=32):
        return [dict(r) for r in self.db.execute(
            "SELECT p.id, p.title, p.body FROM passages p LEFT JOIN meanings m ON m.passage=p.id AND m.model=? WHERE m.passage IS NULL AND length(p.body)>20 LIMIT ?", (model, limit))]

    def put_meanings(self, model, pairs):
        with self.lock:
            for pid, v in pairs:
                length = math.sqrt(sum(x * x for x in v)) or 1.0
                self.db.execute("INSERT OR REPLACE INTO meanings(passage, model, v) VALUES(?,?,?)",
                                (pid, model, array.array("f", (x / length for x in v)).tobytes()))
            self.db.commit()
            self._cache = None

    def by_meaning(self, v, model, limit=20, areas=None, kinds=None):
        ids, sheet = self._sheet(model)
        if not ids:
            return []
        length = math.sqrt(sum(x * x for x in v)) or 1.0
        v = [x / length for x in v]
        try:
            import numpy as np
            scores = sheet @ np.asarray(v, dtype="float32")
            order = np.argsort(-scores)[: limit * 6]
            best = [(ids[i], float(scores[i])) for i in order]
        except ImportError:
            dims = len(v)
            best = sorted(((pid, sum(a * b for a, b in zip(v, sheet[i * dims:(i + 1) * dims]))) for i, pid in enumerate(ids)), key=lambda t: -t[1])[: limit * 6]
        out = []
        for pid, score in best:
            r = self.db.execute("SELECT * FROM passages WHERE id=?", (pid,)).fetchone()
            if r and (not areas or r["area"] in areas) and (not kinds or r["kind"] in kinds):
                out.append({**dict(r), "score": score, "bit": r["body"][:220]})
                if len(out) >= limit:
                    break
        return out

    def _sheet(self, model):
        if self._cache and self._cache[0] == model:
            return self._cache[1:]
        rows = self.db.execute("SELECT passage, v FROM meanings WHERE model=? ORDER BY passage", (model,)).fetchall()
        ids = [r["passage"] for r in rows]
        blob = b"".join(r["v"] for r in rows)
        try:
            import numpy as np
            sheet = np.frombuffer(blob, dtype="float32").reshape(len(ids), -1) if ids else None
        except ImportError:
            sheet = array.array("f")
            sheet.frombytes(blob)
        self._cache = (model, ids, sheet)
        return ids, sheet

    # ---- both together
    def find(self, question, limit=12, areas=None, kinds=None, meaning=None, model=""):
        """Word search and meaning search, blended by rank."""
        lists = [self.by_word(question, limit * 2, areas, kinds)]
        if meaning:
            lists.append(self.by_meaning(meaning, model, limit * 2, areas, kinds))
        score, best = {}, {}
        for rows in lists:
            for i, r in enumerate(rows):
                score[r["id"]] = score.get(r["id"], 0) + 1 / (30 + i)
                best.setdefault(r["id"], r)
        return [best[i] for i in sorted(score, key=score.get, reverse=True)[:limit]]

    def count(self):
        return self.db.execute("SELECT count(DISTINCT owner) FROM passages").fetchone()[0]
