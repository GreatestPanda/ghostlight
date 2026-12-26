"""A small web server with a short temper. It answers this computer, and the phone through the tunnel. Nobody else.

Every request has to be addressed to one of its own names, which stops other websites from reaching in
through the browser. Every change also needs a header that only Ghostlight's own pages send.
"""
import json
import os
import re
import socket
import ssl
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RULES = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; media-src 'self' blob:; font-src 'self'; connect-src 'self'; frame-src 'self'; manifest-src 'self'; worker-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'self'",
    "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "Cross-Origin-Resource-Policy": "same-origin", "Cross-Origin-Opener-Policy": "same-origin", "X-Frame-Options": "SAMEORIGIN",
}
SHOWN = {".pdf": "application/pdf", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".gif": "image/gif", ".webp": "image/webp", ".bmp": "image/bmp", ".txt": "text/plain; charset=utf-8", ".md": "text/plain; charset=utf-8", ".csv": "text/plain; charset=utf-8", ".log": "text/plain; charset=utf-8",
         ".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".wav": "audio/wav", ".ogg": "audio/ogg", ".opus": "audio/ogg", ".flac": "audio/flac", ".webm": "video/webm", ".mp4": "video/mp4", ".mov": "video/quicktime"}
MOST = 2_000_000_000
AT_HOME = {"emergency", "vault-maker", "key-given", "vault-open"}                     # these never go down the tunnel to the phone
OWN = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png", ".ico": "image/x-icon", ".woff2": "font/woff2", ".webmanifest": "application/manifest+json", ".txt": "text/plain; charset=utf-8"}


class No(Exception):
    """A request that's turned down, with the reason in plain words."""

    def __init__(self, why, code=400):
        super().__init__(why)
        self.code = code


class SendFile:
    """A file to show or to save. Anything that could run as a page is only ever offered as a download."""

    def __init__(self, path, name=None, save=False):
        self.path, self.name, self.save = Path(path), name or Path(path).name, save


class SendBytes:
    def __init__(self, data, kind):
        self.data, self.kind = data, kind


class Site:
    def __init__(self, port, static, pages, reads, does, after=lambda: None, log=lambda t: None):
        """pages: path -> file in static. reads: name -> f(rest, query). does: name -> f(data)."""
        self.port, self.static, self.pages, self.reads, self.does, self.after, self.log = port, Path(static), pages, reads, does, after, log
        self.names, self.servers = {f"localhost:{port}", f"127.0.0.1:{port}", f"[::1]:{port}"}, []

    def open(self, address="127.0.0.1", certificate=None):
        """Listen on one address. The tunnel's address comes with a certificate, so the phone gets a secure page."""
        site = self
        handler = type("Handler", (_Handler,), {"site": site})
        server = _Quiet((address, self.port), handler)
        if certificate:
            c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            c.minimum_version = ssl.TLSVersion.TLSv1_2
            c.load_cert_chain(*certificate)
            server.socket = c.wrap_socket(server.socket, server_side=True, do_handshake_on_connect=False)
        self.port = server.server_address[1]
        self.names |= {f"{address}:{self.port}", f"localhost:{self.port}", f"127.0.0.1:{self.port}"}
        self.servers.append(server)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        return self.port

    def close(self):
        for s in self.servers:
            s.shutdown()
            s.server_close()


class _Quiet(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"                    # on Windows that switch would let a second program share the door

    def server_bind(self):
        if os.name == "nt":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def handle_error(self, request, client_address):
        """A phone that hangs up partway, or a stranger without the certificate. Nothing to tell anyone."""


class _Handler(BaseHTTPRequestHandler):
    site = None
    protocol_version = "HTTP/1.1"
    server_version, sys_version = "Ghostlight", ""
    timeout = 90

    def log_message(self, *a):
        pass

    # ---------------------------------------------------------------- the door
    def _let_in(self, change):
        """Whether this request came from Ghostlight's own pages."""
        if self.headers.get("Host", "").lower() not in self.site.names:
            raise No("Not one of Ghostlight's addresses.", 421)
        origin, how = self.headers.get("Origin"), self.headers.get("Sec-Fetch-Site", "")
        if origin and urllib.parse.urlsplit(origin).netloc.lower() not in self.site.names:
            raise No("That page isn't part of Ghostlight.", 403)
        page = urllib.parse.urlsplit(self.path).path in self.site.pages and self.headers.get("Sec-Fetch-Mode") in (None, "navigate")
        if how not in ("", "same-origin", "none") and not page:
            raise No("That page isn't part of Ghostlight.", 403)
        if change and self.headers.get("X-Ghostlight") != "1":
            raise No("That change didn't come from Ghostlight's own page.", 403)

    def _away(self):
        return self.server.server_address[0] not in ("127.0.0.1", "::1")

    def do_GET(self):
        self._answer(self._read)

    do_HEAD = do_GET

    def do_POST(self):
        self._answer(self._do)

    def _answer(self, job):
        try:
            try:
                self._send(job())
            except No as e:
                self.close_connection = True
                self._send({"no": str(e)}, e.code)
            except (KeyError, ValueError, TypeError, IndexError) as e:
                self.close_connection = True
                self.site.log(f"website {self.path.split('?')[0]}: {type(e).__name__}: {e}")
                self._send({"no": "That didn’t work. The log has the details."}, 400)
            except (BrokenPipeError, ConnectionError, TimeoutError):
                raise
            except Exception as e:
                self.close_connection = True
                self.site.log(f"website {self.path.split('?')[0]}: {type(e).__name__}: {e}")
                self._send({"no": "That didn’t work. The log has the details."}, 500)
        except (BrokenPipeError, ConnectionError, TimeoutError, ssl.SSLError):
            self.close_connection = True
        finally:
            self.site.after()

    # ---------------------------------------------------------------- reading
    def _read(self):
        self._let_in(False)
        u = urllib.parse.urlsplit(self.path)
        path, query = urllib.parse.unquote(u.path), {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        if path in self.site.pages:
            return SendFile(self.site.static / self.site.pages[path])
        if path.startswith("/static/"):
            file = (self.site.static / path[8:]).resolve()
            if self.site.static.resolve() not in file.parents or not file.is_file():
                raise No("There’s nothing there.", 404)
            return SendFile(file)
        name, _, rest = path.strip("/").partition("/")
        if name in AT_HOME and self._away():
            return {"away": True}
        if name in self.site.reads:
            return self.site.reads[name](rest, query)
        raise No("There’s nothing there.", 404)

    # ---------------------------------------------------------------- changing
    def _do(self):
        self._let_in(True)
        u = urllib.parse.urlsplit(self.path)
        parts = u.path.strip("/").split("/")
        if len(parts) != 2 or parts[0] != "do" or parts[1] not in self.site.does:
            raise No("There’s nothing there.", 404)
        if parts[1] in AT_HOME and self._away():
            raise No("That only works on the computer.", 403)
        size = int(self.headers.get("Content-Length") or 0)
        if size > MOST:
            raise No("That’s too big to send this way. Copy it into the inbox folder.", 413)
        job = self.site.does[parts[1]]
        if self.headers.get("Content-Type", "").startswith("application/json"):
            data = json.loads(self.rfile.read(size) or b"{}")
            if not isinstance(data, dict):
                raise No("That wasn’t understood.")
            out = job(data)
        else:
            query = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
            out = job({"name": urllib.parse.unquote(self.headers.get("X-Name", "")), "size": size, "read": self._pieces(size), **query})
        return {"ok": True} if out is None else out if isinstance(out, dict) else {"ok": True, "said": str(out)}

    def _pieces(self, left):
        while left > 0:
            piece = self.rfile.read(min(left, 1 << 20))
            if not piece:
                raise ConnectionError("It stopped partway.")
            left -= len(piece)
            yield piece

    # ---------------------------------------------------------------- sending
    def _send(self, what, code=200):
        if isinstance(what, SendFile):
            return self._send_file(what)
        if isinstance(what, SendBytes):
            raw, kind = what.data, what.kind
        else:
            raw, kind = json.dumps(what, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8"
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self._rules()
        if self.command != "HEAD":
            self.wfile.write(raw)

    def _rules(self, more=None):
        for k, v in {**RULES, **(more or {})}.items():
            self.send_header(k, v)
        self.end_headers()

    def _send_file(self, f):
        own = self.site.static.resolve() in f.path.resolve().parents
        ending = f.path.suffix.lower()
        kind = (OWN if own else SHOWN).get(ending, "application/octet-stream")
        size, first, last, code = f.path.stat().st_size, 0, None, 200
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        if m and size and (m[1] or m[2]):
            first = int(m[1]) if m[1] else max(0, size - int(m[2]))
            last = min(size - 1, int(m[2])) if m[1] and m[2] else size - 1
            if first <= last:
                code = 206
            else:
                first, last = 0, None
        last = size - 1 if last is None else last
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(max(0, last - first + 1)))
        self.send_header("Accept-Ranges", "bytes")
        if code == 206:
            self.send_header("Content-Range", f"bytes {first}-{last}/{size}")
        self.send_header("Cache-Control", "no-cache" if own else "no-store")
        if not own:
            how = "attachment" if f.save or ending not in SHOWN else "inline"
            self.send_header("Content-Disposition", f"{how}; filename*=UTF-8''{urllib.parse.quote(f.name)}")
        self._rules(None if own else {"Content-Security-Policy": "default-src 'none'; img-src 'self'; media-src 'self'; style-src 'unsafe-inline'; object-src 'self'; frame-ancestors 'self'"})
        if self.command == "HEAD":
            return
        with open(f.path, "rb") as src:
            src.seek(first)
            left = last - first + 1
            while left > 0:
                piece = src.read(min(left, 1 << 18))
                if not piece:
                    break
                self.wfile.write(piece)
                left -= len(piece)
