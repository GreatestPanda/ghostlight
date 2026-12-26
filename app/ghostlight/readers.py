"""Plain code that turns files into text. No AI in here.

Printed pages go through Tesseract. What it can't read well is marked, and the home AI gets those later.
"""
import csv
import datetime as dt
import email
import email.policy
import email.utils
import html.parser
import io
import os
import re
import shutil
import subprocess
import threading
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree

TEXT = {".txt", ".md", ".log", ".csv", ".tsv", ".json", ".xml", ".ics", ".vcf", ".srt", ".yaml", ".yml", ".ini", ".toml"}
PAGES = {".html", ".htm", ".mhtml"}
PICTURES = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".bmp", ".gif", ".heic", ".heif"}
SOUND = {".m4a", ".mp3", ".wav", ".ogg", ".opus", ".aac", ".flac", ".amr", ".wma"}
VIDEO = {".mp4", ".mov", ".m4v", ".mkv", ".avi", ".webm", ".3gp"}


@dataclass
class Read:
    text: str = ""
    by: str = ""                       # what read it, for the stamp
    quality: float = 1.0               # 0 to 1: how sure the reader was
    pages: int = 0
    made_on: str = ""                  # a date from inside the file, when it has one
    sender: str = ""
    subject: str = ""
    parts: list = field(default_factory=list)   # attachments: (name, bytes)
    note: str = ""


def kind_of(path):
    e = Path(path).suffix.lower()
    if e in PICTURES:
        return "picture"
    if e in SOUND:
        return "sound"
    if e in VIDEO:
        return "video"
    if e == ".pdf":
        return "pdf"
    if e in (".eml", ".msg"):
        return "email"
    if e in TEXT or e in PAGES or e in (".docx", ".odt", ".rtf", ".xlsx", ".ods", ".pptx", ".odp", ".epub"):
        return "document"
    return "file"


# ---------------------------------------------------------------- plain text and web pages
def decode(raw):
    for enc in ("utf-8-sig", "utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig",):
        try:
            return raw.decode(enc)
        except UnicodeError:
            continue
    return raw.decode("cp1252", errors="replace")


class _Words(html.parser.HTMLParser):
    BLOCK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "table", "section", "article", "blockquote", "hr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "head", "noscript"):
            self.skip += 1
        elif tag in self.BLOCK:
            self.out.append("\n")
        elif tag in ("td", "th"):
            self.out.append("  ")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "head", "noscript"):
            self.skip = max(0, self.skip - 1)
        elif tag in self.BLOCK:
            self.out.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(re.sub(r"\s+", " ", data))


def words_of_html(markup):
    p = _Words()
    p.feed(markup)
    p.close()
    return tidy("".join(p.out))


def tidy(text):
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    text = re.sub(r"[ \t\u00a0]+", " ", text)
    text = re.sub(r" ?\n ?", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


# ---------------------------------------------------------------- office files, by their own XML
def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _docx(z):
    out = []
    names = ["word/document.xml"] + sorted(n for n in z.namelist() if re.match(r"word/(header|footer|footnotes|endnotes)\d*\.xml", n))
    for n in names:
        if n not in z.namelist():
            continue
        for p in ElementTree.fromstring(z.read(n)).iter():
            if _local(p.tag) != "p":
                continue
            line = []
            for e in p.iter():
                t = _local(e.tag)
                if t == "t":
                    line.append(e.text or "")
                elif t == "tab":
                    line.append("\t")
                elif t == "br":
                    line.append("\n")
            out.append("".join(line))
    return "\n".join(out)


def _odf(z):
    out = []
    for p in ElementTree.fromstring(z.read("content.xml")).iter():
        if _local(p.tag) in ("p", "h"):
            out.append("".join(p.itertext()))
    return "\n".join(out)


def _pptx(z):
    out = []
    slides = sorted((n for n in z.namelist() if re.match(r"ppt/slides/slide\d+\.xml", n)), key=lambda n: int(re.findall(r"\d+", n)[0]))
    for i, n in enumerate(slides, 1):
        out.append(f"Slide {i}")
        for p in ElementTree.fromstring(z.read(n)).iter():
            if _local(p.tag) == "p":
                out.append("".join(e.text or "" for e in p.iter() if _local(e.tag) == "t"))
    return "\n".join(out)


def _xlsx(z):
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ElementTree.fromstring(z.read("xl/sharedStrings.xml")):
            shared.append("".join(e.text or "" for e in si.iter() if _local(e.tag) == "t"))
    out = []
    for n in sorted(n for n in z.namelist() if re.match(r"xl/worksheets/sheet\d+\.xml", n)):
        for row in ElementTree.fromstring(z.read(n)).iter():
            if _local(row.tag) != "row":
                continue
            cells = []
            for c in row:
                v = next((e.text for e in c.iter() if _local(e.tag) in ("v", "t")), None)
                if v is None:
                    continue
                cells.append(shared[int(v)] if c.get("t") == "s" and v.isdigit() and int(v) < len(shared) else v)
            if cells:
                out.append("  ".join(cells))
        out.append("")
    return "\n".join(out)


def _epub(z):
    out = []
    try:
        box = ElementTree.fromstring(z.read("META-INF/container.xml"))
        opf = next(e.get("full-path") for e in box.iter() if _local(e.tag) == "rootfile")
        book = ElementTree.fromstring(z.read(opf))
        files = {e.get("id"): e.get("href") for e in book.iter() if _local(e.tag) == "item"}
        order = [files.get(e.get("idref")) for e in book.iter() if _local(e.tag) == "itemref"]
        base = opf.rsplit("/", 1)[0] + "/" if "/" in opf else ""
        names = [base + h for h in order if h]
    except (KeyError, StopIteration, ElementTree.ParseError):
        names = sorted(n for n in z.namelist() if n.lower().endswith((".xhtml", ".html", ".htm")))
    for n in names:
        n = n.split("#")[0].replace("%20", " ")
        if n in z.namelist():
            out.append(words_of_html(decode(z.read(n))))
    return "\n\n".join(out)


def _rtf(raw):
    t = raw.decode("cp1252", errors="replace")
    t = re.sub(r"\\'([0-9a-fA-F]{2})", lambda m: bytes.fromhex(m[1]).decode("cp1252", "replace"), t)
    t = re.sub(r"\{\\\*?\\(?:fonttbl|colortbl|stylesheet|info|pict|generator)[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", "", t)
    t = re.sub(r"\\(par|line|sect|page)\b ?", "\n", t)
    t = re.sub(r"\\tab\b ?", "\t", t)
    t = re.sub(r"\\u(-?\d+)\??", lambda m: chr(int(m[1]) % 65536), t)
    t = re.sub(r"\\[a-zA-Z]+-?\d* ?", "", t)
    return re.sub(r"[{}]", "", t).replace("\\", "")


# ---------------------------------------------------------------- email
def _email(raw):
    m = email.message_from_bytes(raw, policy=email.policy.default)
    body = m.get_body(preferencelist=("plain", "html"))
    text = ""
    if body is not None:
        try:
            text = body.get_content()
        except (LookupError, UnicodeError):
            text = decode(body.get_payload(decode=True) or b"")
        if body.get_content_type() == "text/html":
            text = words_of_html(text)
    parts = []
    for a in m.iter_attachments():
        data = a.get_payload(decode=True)
        name = a.get_filename()
        if data and name:
            parts.append((os.path.basename(name.replace("\\", "/")), data))
    made = ""
    try:
        when = email.utils.parsedate_to_datetime(str(m["date"]))
        made = when.date().isoformat()
    except (TypeError, ValueError):
        pass
    head = "\n".join(f"{k}: {m[k]}" for k in ("From", "To", "Cc", "Date", "Subject") if m[k])
    return Read(tidy(head + "\n\n" + text), "read as email", 1.0, 1, made,
                email.utils.parseaddr(str(m["from"] or ""))[1].lower(), str(m["subject"] or ""), parts)


# ---------------------------------------------------------------- pictures and scans
def find_program(said, names, places=()):
    """A program's path: what the settings say, then the PATH, then the usual places."""
    if said and Path(said).exists():
        return str(said)
    for n in names:
        hit = shutil.which(n)
        if hit:
            return hit
    for p in places:
        p = os.path.expandvars(p)
        if "%" not in p and Path(p).exists():
            return p
    return ""


def tesseract_path(life):
    return find_program(life.get("readers", "tesseract"), ("tesseract",),
                        (r"%ProgramFiles%\Tesseract-OCR\tesseract.exe", r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"))


def quiet_window():
    """On Windows, keep helper programs from flashing a window."""
    return {"creationflags": 0x08000000} if os.name == "nt" else {}


def _ocr(image, exe, life):
    """One page. Returns the text and how sure Tesseract was, from 0 to 1. The page waits in the index folder, which is never backed up."""
    page = life.index_file.parent / f"page {os.getpid()} {threading.get_ident()}.png"
    try:
        image.convert("L").save(page, "PNG", dpi=(300, 300))
        r = subprocess.run([exe, page.name, "stdout", "-l", life.get("readers", "language"), "--psm", "3", "--dpi", "300", "tsv"],
                           cwd=page.parent, stdin=subprocess.DEVNULL, capture_output=True, timeout=300, **quiet_window())
    finally:
        page.unlink(missing_ok=True)
    if r.returncode:
        raise RuntimeError(r.stderr.decode("utf-8", "replace")[-300:])
    lines, sure, last = [], [], None
    for row in csv.DictReader(io.StringIO(r.stdout.decode("utf-8", "replace")), delimiter="\t", quoting=csv.QUOTE_NONE):
        word = (row.get("text") or "").strip()
        if not word or float(row["conf"]) < 0:
            continue
        spot = (row["block_num"], row["par_num"], row["line_num"])
        if last is None or spot != last:
            if last is not None and spot[:2] != last[:2]:
                lines.append("")
            lines.append(word)
        else:
            lines[-1] += " " + word
        last = spot
        sure.append((float(row["conf"]), len(word)))
    weight = sum(n for _, n in sure)
    return "\n".join(lines), (sum(c * n for c, n in sure) / weight / 100 if weight else 0.0)


def open_picture(path):
    from PIL import Image, ImageOps
    if Path(path).suffix.lower() in (".heic", ".heif"):
        import pillow_heif
        pillow_heif.register_heif_opener()
    image = Image.open(path)
    taken = ""
    try:
        exif = image.getexif()
        said = exif.get_ifd(0x8769).get(0x9003) or exif.get(0x0132)
        if said:
            taken = dt.datetime.strptime(str(said)[:10], "%Y:%m:%d").date().isoformat()
    except (ValueError, AttributeError, KeyError, TypeError):
        pass
    return ImageOps.exif_transpose(image), taken


def _picture(path, life):
    image, taken = open_picture(path)
    exe = tesseract_path(life)
    if not exe:
        return Read("", "not read yet", 0.0, 1, taken, note="Tesseract isn't installed")
    if max(image.size) < 1200:                         # small scans read better when they're bigger
        k = 1800 / max(image.size)
        image = image.convert("RGB").resize((round(image.width * k), round(image.height * k)))
    elif max(image.size) > 5000:
        k = 5000 / max(image.size)
        image = image.convert("RGB").resize((round(image.width * k), round(image.height * k)))
    text, sure = _ocr(image, exe, life)
    return Read(tidy(text), "Tesseract", sure if len(text.split()) >= 4 else min(sure, 0.3), 1, taken)


def _pdf(path, life):
    import pypdf
    book = pypdf.PdfReader(str(path))
    if book.is_encrypted:
        try:
            if not book.decrypt(""):
                return Read("", "locked", 0.0, 0, note="This PDF needs a password")
        except Exception:
            return Read("", "locked", 0.0, 0, note="This PDF needs a password")
    made = ""
    try:
        if book.metadata and book.metadata.creation_date:
            made = book.metadata.creation_date.date().isoformat()
    except Exception:
        pass
    pages, thin = [], []
    for i, page in enumerate(book.pages):
        try:
            text = page.extract_text() or ""
        except Exception:
            text = ""
        pages.append(tidy(text))
        if len(re.sub(r"\W", "", text)) < 25:
            thin.append(i)
    by, quality = "read from the PDF", 1.0
    if thin:
        exe = tesseract_path(life)
        if exe:
            import pypdfium2
            pdf = pypdfium2.PdfDocument(str(path))
            sure = []
            try:
                for i in thin:
                    image = pdf[i].render(scale=300 / 72).to_pil()
                    text, s = _ocr(image, exe, life)
                    if len(text) > len(pages[i]):
                        pages[i] = tidy(text)
                    if text.strip():
                        sure.append(s)
            finally:
                pdf.close()
            by = "Tesseract" if len(thin) == len(pages) else "read from the PDF, and Tesseract"
            quality = sum(sure) / len(sure) if sure else (0.0 if len(thin) == len(pages) else 1.0)
        elif len(thin) == len(pages):
            return Read("", "not read yet", 0.0, len(pages), made, note="Tesseract isn't installed")
    text = "\n\n".join(f"[page {i + 1}]\n{t}" if len(pages) > 1 else t for i, t in enumerate(pages) if t)
    return Read(text, by, quality, len(pages), made)


# ---------------------------------------------------------------- the one door
def read(path, life):
    path = Path(path)
    ext = path.suffix.lower()
    if ext in PICTURES:
        return _picture(path, life)
    if ext == ".pdf":
        return _pdf(path, life)
    if ext in SOUND | VIDEO:
        return Read("", "not heard yet", 0.0, 0, note="Waiting to be listened to")
    if ext in TEXT:
        return Read(tidy(decode(path.read_bytes())), "plain text", 1.0, 1)
    if ext in PAGES:
        return Read(words_of_html(decode(path.read_bytes())), "read as a web page", 1.0, 1)
    if ext == ".eml":
        return _email(path.read_bytes())
    if ext == ".rtf":
        return Read(tidy(_rtf(path.read_bytes())), "read as RTF", 1.0, 1)
    if ext in (".docx", ".odt", ".pptx", ".odp", ".xlsx", ".ods", ".epub"):
        with zipfile.ZipFile(path) as z:
            text = {".docx": _docx, ".pptx": _pptx, ".xlsx": _xlsx, ".epub": _epub}.get(ext, _odf)(z)
            made = ""
            if "docProps/core.xml" in z.namelist():
                for e in ElementTree.fromstring(z.read("docProps/core.xml")).iter():
                    if _local(e.tag) == "created" and e.text:
                        made = e.text[:10]
        return Read(tidy(text), f"read as {ext[1:]}", 1.0, 1, made)
    return Read("", "not a kind it can read", 1.0, 0, note="Filed as it is. Its name can still be found")


def ears(life):
    """The Whisper model this computer hears with, or nothing when it isn't set up."""
    said = life.get("readers", "ears")
    here = life.root.parent / "runtime" / "whisper"
    model = "" if said == "off" else said if said != "auto" else next((str(p) for p in sorted(here.glob("*")) if (p / "model.bin").exists()), "")
    return model if model and Path(model).exists() else ""


def listen(path, life):
    """Voice notes to words, with Whisper on this computer. Returns None when Whisper isn't set up."""
    model = ears(life)
    if not model:
        return None
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        return None
    parts, info = WhisperModel(model, device="cpu", compute_type="int8", local_files_only=True).transcribe(str(path), vad_filter=True)
    lines, sure = [], []
    for p in parts:
        lines.append(p.text.strip())
        sure.append(2.718281828 ** p.avg_logprob)
    return Read(tidy("\n".join(lines)), f"Whisper ({Path(model).name})", sum(sure) / len(sure) if sure else 0.0, 1)
