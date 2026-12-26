"""An AI never vouches for its own work.

Plain code compares what the AI wrote with the document itself. A name, a date, an amount or a quote
that isn't on the page doesn't go on the card.
"""
import datetime as dt
import difflib
import re

MONTHS = {m: i for i, names in enumerate((("january", "jan"), ("february", "feb"), ("march", "mar"), ("april", "apr"), ("may",), ("june", "jun"),
          ("july", "jul"), ("august", "aug"), ("september", "sept", "sep"), ("october", "oct"), ("november", "nov"), ("december", "dec")), 1) for m in names}
_M = "|".join(sorted(MONTHS, key=len, reverse=True))
SMALL = {"the", "of", "and", "a", "an", "inc", "llc", "ltd", "co", "corp", "company", "mr", "mrs", "ms", "dr", "at", "for", "to", "in", "on"}
DAYS = {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"}


def even(text):
    """The same text without the things that don't matter: case, curly quotes, line breaks, dashes."""
    text = text.replace("\u00ad", "")
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    text = text.lower().replace("’", "'").replace("‘", "'")
    text = re.sub(r"'s\b", " s", text)
    return re.sub(r"[^a-z0-9$€£.@à-öø-ÿ]+", " ", re.sub(r"(?<!\d)\.|\.(?!\d)", " ", text)).strip()


def _year(y):
    y = int(y)
    return y if y > 99 else (2000 + y if y < 70 else 1900 + y)


def dates_in(text):
    """Every date on the page: (year or None, month, day)."""
    out = set()

    def add(y, m, d):
        try:
            dt.date(y or 2000, m, d)
            out.add((y, m, d))
        except ValueError:
            pass
    for m in re.finditer(r"\b(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\b", text):
        add(int(m[1]), int(m[2]), int(m[3]))
    slashed = re.findall(r"\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})\b", text)
    day_first = any(int(a) > 12 for a, _, _ in slashed)         # month first, unless the page itself shows otherwise
    for a, b, y in slashed:
        add(_year(y), int(b if day_first else a), int(a if day_first else b))
    for m in re.finditer(rf"\b({_M})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?\b(?:\s*,?\s*((?:19|20)\d{{2}}))?", text, re.I):
        add(int(m[3]) if m[3] else None, MONTHS[m[1].lower()], int(m[2]))
    for m in re.finditer(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({_M})\.?\b(?:\s*,?\s*((?:19|20)\d{{2}}))?", text, re.I):
        add(int(m[3]) if m[3] else None, MONTHS[m[2].lower()], int(m[1]))
    for m in re.finditer(r"\b(20\d{2})(\d{2})(\d{2})\b", text):
        add(int(m[1]), int(m[2]), int(m[3]))
    return out


def numbers_in(text):
    out = set()
    for m in re.finditer(r"\d[\d,]*(?:\.\d+)?|\.\d+", text):
        t = m[0].replace(",", "").rstrip(".")
        try:
            out.add(round(float(t), 2))
        except ValueError:
            pass
    return out


class Page:
    """One document, ready to be checked against."""

    def __init__(self, text, extra="", loose=False):
        whole = f"{text}\n{extra}"
        self.loose = loose                                   # a poor scan: one wrong letter in a word is forgiven
        self.even = even(whole)
        self.words = self.even.split()
        self.set = set(self.words)
        self.spots = {}
        for i, w in enumerate(self.words):
            self.spots.setdefault(w, []).append(i)
        self.dates = dates_in(whole)
        self.numbers = numbers_in(whole)

    def has_quote(self, quote, close=0.86):
        q = even(quote or "")
        if len(q) < 2:
            return False
        if f" {q} " in f" {self.even} " or (len(q) > 12 and q in self.even):
            return True
        words = q.split()
        if len(words) < 3:
            return False
        figures = {w for w in words if re.search(r"\d", w)}
        tried = 0
        for w in sorted(set(words), key=lambda w: len(self.spots.get(w, ())) or 9999)[:4]:       # start from its rarest words
            for spot in self.spots.get(w, ())[:60]:
                start = max(0, spot - words.index(w))
                window = self.words[start:start + len(words)]
                tried += 1
                if figures <= set(window) and difflib.SequenceMatcher(None, " ".join(window), q, autojunk=False).ratio() >= close:
                    return True
                if tried > 240:
                    return False
        return False

    def _word(self, w):
        if w in self.set:
            return w
        if self.loose and len(w) >= 5:
            near = difflib.get_close_matches(w, [x for x in self.set if abs(len(x) - len(w)) <= 1 and x[0] == w[0]], 1, 0.84)
            return near[0] if near else None
        return None

    def has_name(self, name):
        words = [w for w in even(name).split() if w not in SMALL] or even(name).split()
        if not words:
            return False
        found = [self._word(w) for w in words]
        if not all(found):
            return False
        if len(found) == 1:
            return True
        for spot in self.spots[found[0]][:400]:
            around = set(self.words[max(0, spot - 7):spot + 8 + len(found)])
            if all(w in around for w in found):
                return True
        return False

    def has_date(self, iso, about=None):
        try:
            d = dt.date.fromisoformat(iso)
        except (TypeError, ValueError):
            return False
        if (d.year, d.month, d.day) in self.dates:
            return True
        if (None, d.month, d.day) in self.dates:             # the page leaves the year out
            years = {y for y, _, _ in self.dates if y} | ({about.year, about.year + 1, about.year - 1} if about else set())
            return not years or d.year in years
        return False

    def has_amount(self, value):
        try:
            return round(abs(float(value)), 2) in self.numbers
        except (TypeError, ValueError):
            return False

    def not_here(self, sentence, allow=()):
        """Numbers and names in a sentence that the document doesn't have."""
        missing = []
        said = re.sub(rf"\b({_M})\.?\s+\d{{1,2}}(?:st|nd|rd|th)?(?:\s*,?\s*\d{{4}})?|\b\d{{4}}-\d{{2}}-\d{{2}}\b|\b\d{{1,2}}/\d{{1,2}}/\d{{2,4}}\b", " ", sentence, flags=re.I)
        for y, m, d in dates_in(sentence):
            if not any(m == m2 and d == d2 and (y is None or y2 is None or y == y2) for y2, m2, d2 in self.dates):
                missing.append(f"{y or ''}-{m:02d}-{d:02d}".lstrip("-"))
        for n in numbers_in(said):
            if n not in self.numbers and n not in (1, 2) and not (1900 < n < 2100 and any(y == int(n) for y, _, _ in self.dates)):
                missing.append(f"{n:g}")
        words = re.findall(r"[^\s]+", said)
        fine = {w for a in allow for w in even(a).split()}
        for i, w in enumerate(words):
            bare = w.strip(".,;:!?()[]\"“”'’")
            if i == 0 or not bare[:1].isupper() or words[i - 1][-1:] in ".!?:":
                continue
            for part in even(bare).split():
                if len(part) > 1 and part not in SMALL and part not in MONTHS and part not in DAYS and part not in fine and not self._word(part):
                    missing.append(bare)
                    break
        return missing


def supported(sentence, evidence):
    """For the librarian: what a sentence says that none of the evidence does."""
    return Page("\n".join(evidence)).not_here(sentence)
