"""The one helper that goes online. It runs by itself, once a day, and it can open only its own folder.

It fetches the same lists every time, whatever has been asked, so nobody outside can tell what the
question was. What it finds lands in outside/found, with its source and the time. Nothing goes the other way.

  outside/lists.toml   which pages, calendars and news lists to fetch
  outside/found/       what came back
  outside/bank.key     only if a bank connection was set up by hand (see "Connect a bank")
"""
import base64
import datetime as dt
import html.parser
import json
import os
import re
import sys
import time
import tomllib
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree

WHO = "Mozilla/5.0 (compatible; Ghostlight/1.0; a home reader that visits once a day)"
MOST = 6_000_000


def get(link, headers=None, data=None):
    if not link.startswith("https://") and "127.0.0.1" not in link:
        raise ValueError("Only https links are fetched.")
    r = urllib.request.Request(link, data=data, headers={"User-Agent": WHO, "Accept-Language": "en", **(headers or {})})
    with urllib.request.urlopen(r, timeout=45) as f:
        raw = f.read(MOST)
        return raw.decode(f.headers.get_content_charset() or "utf-8", "replace")


# ---------------------------------------------------------------- pages into items
class _Blocks(html.parser.HTMLParser):
    """Headings, list items and table rows, each with the words and the link that go with it."""
    SKIP = {"script", "style", "noscript", "nav", "header", "footer", "form", "svg", "button", "select"}
    HEAD = {"h1", "h2", "h3", "h4"}
    ITEM = HEAD | {"li", "tr", "p", "dt", "dd"}

    def __init__(self, base):
        super().__init__(convert_charrefs=True)
        self.base, self.out, self.skip, self.now, self.data = base, [], 0, None, []
        self.in_data = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "script" and a.get("type") == "application/ld+json":
            self.in_data = True
            self.data.append("")
        if tag in self.SKIP:
            self.skip += 1
        elif not self.skip:
            if tag in self.ITEM:
                self._end()
                self.now = [tag, "", ""]
            elif tag == "a" and self.now and a.get("href") and not self.now[2]:
                self.now[2] = urljoin(self.base, a["href"])
            elif tag in ("br", "td", "th") and self.now:
                self.now[1] += " "

    def handle_endtag(self, tag):
        if tag == "script":
            self.in_data = False
        if tag in self.SKIP:
            self.skip = max(0, self.skip - 1)
        elif tag in self.ITEM:
            self._end()

    def handle_data(self, data):
        if self.in_data:
            self.data[-1] += data
        elif not self.skip and self.now:
            self.now[1] += data

    def _end(self):
        if self.now and self.now[1].strip():
            self.out.append((self.now[0], re.sub(r"\s+", " ", self.now[1]).strip(), self.now[2]))
        self.now = None


def _events(data):
    """Events a page describes in its own data block (schema.org)."""
    out, stack = [], []
    for block in data:
        try:
            stack.append(json.loads(block))
        except ValueError:
            continue
    while stack:
        x = stack.pop()
        if isinstance(x, list):
            stack += x
        elif isinstance(x, dict):
            kind = x.get("@type")
            if "Event" in str(kind) and x.get("name"):
                place = x.get("location") if isinstance(x.get("location"), dict) else {}
                out.append({"title": str(x["name"]), "body": " ".join(str(t) for t in (place.get("name", ""), re.sub(r"<[^>]+>", " ", str(x.get("description", "")))) if t)[:1200], "link": str(x.get("url", "")), "starts": str(x.get("startDate", ""))[:16]})
            stack += [v for v in x.values() if isinstance(v, (dict, list))]
    return out


def _dated(words):
    """'Storytime 05/13/2026 11:00 AM - 11:20 AM' as a title and a start."""
    m = re.search(r"\b(\d{1,2})/(\d{1,2})/(\d{4})(?:\s+(\d{1,2}):(\d{2})\s*([AP]M))?", words, re.I)
    if not m:
        return words, ""
    try:
        start = dt.date(int(m[3]), int(m[1]), int(m[2])).isoformat()
    except ValueError:
        return words, ""
    if m[4]:
        start += f"T{int(m[4]) % 12 + (12 if m[6].upper() == 'PM' else 0):02d}:{m[5]}"
    return words[:m.start()].strip(" -|,") or words, start


def read_page(text, link):
    p = _Blocks(link)
    p.feed(text)
    p.close()
    found = _events(p.data)
    if found:
        return found
    out, head = [], ""
    for tag, words, href in p.out:                       # a heading names what follows it
        if tag in _Blocks.HEAD:
            head = words[:160]
            if href:
                out.append({"title": head, "body": "", "link": href, "starts": ""})
        elif out and out[-1]["title"] == head and tag == "p":
            out[-1]["body"] = f"{out[-1]['body']} {words}".strip()[:1200]
        elif len(words) > 3:
            if tag == "p" and head:
                out.append({"title": head, "body": words[:1200], "link": href, "starts": ""})
            elif tag != "p":
                title, starts = _dated(words)
                out.append({"title": title[:160], "body": head, "link": href, "starts": starts})
    return out


def read_news(text):
    """RSS and Atom."""
    local, out = (lambda e: e.tag.rsplit("}", 1)[-1]), []
    for e in ElementTree.fromstring(text.encode("utf-8")).iter():
        if local(e) in ("item", "entry"):
            got = {}
            for c in e:
                k = local(c)
                if k == "link":
                    got.setdefault("link", c.get("href") or (c.text or ""))
                elif c.text:
                    got.setdefault(k, c.text)
            when = got.get("start") or got.get("startdate") or got.get("dtstart") or ""
            out.append({"title": re.sub(r"\s+", " ", got.get("title", "")).strip()[:200], "body": re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", got.get("description") or got.get("summary") or got.get("content") or "")).strip()[:1200], "link": got.get("link", "").strip(), "starts": when[:16]})
    return out


# ---------------------------------------------------------------- one round
def fetch(place):
    found = place / "found"
    found.mkdir(exist_ok=True)
    said, now = [], dt.datetime.now().replace(microsecond=0)
    lists = tomllib.loads((place / "lists.toml").read_text(encoding="utf-8")).get("list", [])
    for one in lists:
        if not one.get("on", True):
            continue
        name, link, kind = one["name"], one["link"], one.get("kind", "page")
        file = found / (re.sub(r"[^\w\- ]", "", name).strip()[:60] + (".ics" if kind == "calendar" else ".json"))
        try:
            text = get(link)
            if kind == "calendar":
                if "BEGIN:VCALENDAR" not in text:
                    raise ValueError("That wasn't a calendar.")
                keep = one.get("mine", False)            # the owner's own calendar goes to the feeds, a public one to the nearby lists
                if keep:
                    file.write_text(text, encoding="utf-8")
                else:
                    from .feeds import read_calendar
                    rows = read_calendar(text, now.date(), now.date() + dt.timedelta(days=60))
                    file = file.with_suffix(".json")
                    file.write_text(json.dumps({"source": name, "fetched": now.isoformat(), "items": [{"title": r["title"], "body": r["place"], "link": "", "starts": r["starts"]} for r in rows][:600]}, ensure_ascii=False), encoding="utf-8")
            else:
                items = read_news(text) if kind == "news" else read_page(text, link)
                items = [i for i in items if i["title"]][:600]
                if not items:
                    raise ValueError("Nothing on it could be read.")
                file.write_text(json.dumps({"source": name, "fetched": now.isoformat(), "items": items}, ensure_ascii=False), encoding="utf-8")
            said.append(f"{name}: fetched")
        except (OSError, ValueError, KeyError, ElementTree.ParseError) as e:
            said.append(f"{name}: {type(e).__name__}: {e}")
        time.sleep(1.5)
    if (place / "bank.key").exists():
        try:
            said.append(f"bank: {balances(place)} accounts")
        except (OSError, ValueError, KeyError) as e:
            said.append(f"bank: {type(e).__name__}")               # never the address, because it holds the key
    (place / "last round.txt").write_text(now.isoformat() + "\n" + "\n".join(said) + "\n", encoding="utf-8")
    return said


# ---------------------------------------------------------------- bank balances, read only, off until someone sets it up
def _windows_lock(data, lock):
    """Windows' own lock for small secrets: only this Windows account can open it again."""
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_char))]
    hold = ctypes.create_string_buffer(data, len(data))
    given, got = Blob(len(data), ctypes.cast(hold, ctypes.POINTER(ctypes.c_char))), Blob()
    f = ctypes.windll.crypt32.CryptProtectData if lock else ctypes.windll.crypt32.CryptUnprotectData
    if not f(ctypes.byref(given), None, None, None, None, 1, ctypes.byref(got)):
        raise OSError("Windows couldn't lock or open the key.")
    out = ctypes.string_at(got.data, got.size)
    ctypes.windll.kernel32.LocalFree(got.data)
    return out


def _key(place, new=None):
    file = place / "bank.key"
    if new is not None:
        raw = _windows_lock(new.encode(), True) if os.name == "nt" else new.encode()
        file.write_bytes(raw)
        if os.name != "nt":
            file.chmod(0o600)
        return new
    raw = file.read_bytes()
    return (_windows_lock(raw, False) if os.name == "nt" else raw).decode()


def connect_bank(place, token):
    """Trades SimpleFIN's one-time setup token for a read-only key, and locks the key to this account."""
    claim = base64.b64decode(token.strip()).decode()
    if not claim.startswith("https://"):
        raise ValueError("That isn't a SimpleFIN setup token.")
    return _key(place, get(claim, {"Content-Length": "0"}, b"").strip())


def balances(place):
    u = urlsplit(_key(place))
    sign = base64.b64encode(f"{u.username}:{u.password}".encode()).decode()
    got = json.loads(get(f"https://{u.hostname}{':' + str(u.port) if u.port else ''}{u.path}/accounts?balances-only=1", {"Authorization": f"Basic {sign}"}))
    rows = []
    for a in got.get("accounts", []):
        day = dt.datetime.fromtimestamp(int(a.get("balance-date") or time.time())).date().isoformat()
        rows.append([day, f"{(a.get('org') or {}).get('name', '')} {a.get('name', '')}".strip().replace(",", " "), a["balance"]])
    (place / "found" / "balances.csv").write_text("date,account,balance\n" + "".join(f"{d},{n},{b}\n" for d, n, b in rows), encoding="utf-8")
    return len(rows)


def main():
    place = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    from .guard import stay_in
    stay_in(place)
    if len(sys.argv) > 2 and sys.argv[2] == "connect-bank":
        import getpass
        connect_bank(place, getpass.getpass("Paste the SimpleFIN setup token (it won't show): "))
        print("Connected. Balances come in once a day. To stop, delete bank.key from the outside folder.")
        return
    for line in fetch(place):
        print(line)


if __name__ == "__main__":
    main()
