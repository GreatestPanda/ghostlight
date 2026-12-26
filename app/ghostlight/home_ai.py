"""The home AI: any open model, run by Ollama on this computer.

Everything here can fail or be switched off, and the rest keeps working. Cloud models are never used.
"""
import base64
import http.client
import json
import os
import re
import subprocess
import time
from pathlib import Path
from urllib.parse import urlsplit

from .readers import find_program, quiet_window

# The plan's picks first. After these, the biggest general model that fits in memory.
PICKS = ("gemma4:26b", "gemma4:31b", "qwen4:35b", "qwen4", "gemma4", "qwen3.6", "qwen3.5", "gpt-oss:20b", "gemma3:27b", "qwen3:30b", "mistral-small", "gemma3", "qwen3", "llama3")
NEVER = re.compile(r"embed|bge|minilm|coder|codellama|starcoder|abliterat|uncensored|heretic|dolphin|guard|rerank|ocr|whisper|math", re.I)
HOME = ("127.0.0.1", "localhost", "::1")


class Off(Exception):
    """The home AI isn't there. Callers carry on without it."""


class Refused(Exception):
    """The home AI answered with an error."""


def memory_gb():
    try:
        if os.name == "nt":
            import ctypes

            class Status(ctypes.Structure):
                _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in "abcdefg"]
            s = Status()
            s.length = ctypes.sizeof(Status)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
            return s.a / 1e9
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1e9
    except (OSError, ValueError, AttributeError):
        return 16.0


def is_cloud(model):
    name = model.get("name", "")
    return bool(model.get("remote_model") or model.get("remote_host") or re.search(r"(:|-)cloud$", name))


class HomeAI:
    def __init__(self, life, log=print):
        self.life, self.log = life, log
        self._models, self._asked, self._can = [], 0.0, {}
        self.last = {}

    # ---------------------------------------------------------------- talking to Ollama
    def _where(self):
        u = urlsplit(self.life.get("home_ai", "address"))
        if u.hostname not in HOME:
            raise Off("The home AI has to be on this computer.")
        return u.hostname, u.port or 11434

    def _call(self, method, path, body=None, timeout=10):
        host, port = self._where()
        c = http.client.HTTPConnection(host, port, timeout=timeout)
        try:
            c.request(method, path, json.dumps(body) if body is not None else None, {"Content-Type": "application/json"})
            r = c.getresponse()
            data = r.read()
        except (OSError, http.client.HTTPException) as e:
            raise Off(str(e)) from None
        finally:
            c.close()
        if r.status >= 400:
            raise Refused(self._why(data))
        return json.loads(data or b"{}")

    @staticmethod
    def _why(data):
        try:
            return json.loads(data).get("error", "")[:300]
        except (ValueError, AttributeError):
            return data[:300].decode("utf-8", "replace")

    # ---------------------------------------------------------------- what's installed
    def models(self, fresh=False):
        """Models on this computer. Cloud ones are left out."""
        if fresh or time.time() - self._asked > 30:
            try:
                self._models = [m for m in self._call("GET", "/api/tags", timeout=4).get("models", []) if not is_cloud(m)]
                self._up = True
            except (Off, Refused):
                self._models, self._up = [], False
            self._asked = time.time()
        return self._models

    def up(self, fresh=False):
        self.models(fresh)
        return getattr(self, "_up", False)

    def pick(self, role):
        """The model for a job: the one in the settings, or the best one installed."""
        said = self.life.get("home_ai", f"{role}_model")
        here = {m["name"]: m for m in self.models()}
        if said != "auto":
            return next((n for n in here if n == said or n.split(":")[0] == said or n == f"{said}:latest"), "")
        room = memory_gb() * 0.8
        fits = {n: m for n, m in here.items() if not NEVER.search(n) and m.get("size", 0) / 1e9 < room}
        for want in PICKS:
            hits = [n for n in fits if n == want or n.startswith(want + "-") or (":" not in want and n.split(":")[0] == want)]
            if hits:
                return max(hits, key=lambda n: fits[n].get("size", 0))
        return max(fits, key=lambda n: fits[n].get("size", 0)) if fits else ""

    def meaning_model(self):
        said = self.life.get("home_ai", "meaning_model")
        return next((m["name"] for m in self.models() if said and (m["name"] == said or m["name"].split(":")[0] == said)), "")

    def can(self, model, what):
        """Whether a model can do something, such as vision."""
        if model not in self._can:
            try:
                self._can[model] = self._call("POST", "/api/show", {"model": model}, 20).get("capabilities", [])
            except (Off, Refused):
                return False
        return what in self._can[model]

    # ---------------------------------------------------------------- asking
    def ask(self, role, system, user, shape=None, pictures=None, warm=0.0, longest=3000, model=None, patience=7200, think=False):
        """One question, one answer. With a shape, the answer comes back as data in that shape."""
        model = model or self.pick(role)
        if not model:
            raise Off("No model is installed yet.")
        message = {"role": "user", "content": user}
        if pictures:
            message["images"] = [base64.b64encode(p).decode() for p in pictures]
        body = {"model": model, "stream": True, "think": think, "keep_alive": "15m",
                "messages": [{"role": "system", "content": system}, message],
                "options": {"temperature": warm, "num_ctx": self.life.get("home_ai", "context"), "num_predict": longest, "seed": 7}}
        if shape:
            body["format"] = shape
        host, port = self._where()
        c = http.client.HTTPConnection(host, port, timeout=patience)
        started, out, end = time.time(), [], {}
        try:
            c.request("POST", "/api/chat", json.dumps(body), {"Content-Type": "application/json"})
            r = c.getresponse()
            if r.status >= 400:
                raise Refused(self._why(r.read()))
            for line in r:
                if not line.strip():
                    continue
                bit = json.loads(line)
                if bit.get("error"):
                    raise Refused(bit["error"])
                out.append(bit.get("message", {}).get("content", ""))
                if bit.get("done"):
                    end = bit
                    break
        except (OSError, http.client.HTTPException) as e:
            raise Off(str(e)) from None
        finally:
            c.close()
        text = re.sub(r"<think>.*?</think>", "", "".join(out), flags=re.S).strip()
        self.last = {"model": model, "seconds": round(time.time() - started, 1), "words_in": end.get("prompt_eval_count"), "words_out": end.get("eval_count"), "cut": end.get("done_reason") == "length"}
        if not shape:
            return text
        return self._as_data(text)

    @staticmethod
    def _as_data(text):
        for t in (text, text[text.find("{"):text.rfind("}") + 1]):
            try:
                got = json.loads(t)
                if isinstance(got, dict):
                    return got
            except ValueError:
                continue
        raise Refused("The answer didn't come back in the right shape.")

    def meanings(self, texts, model=None):
        model = model or self.meaning_model()
        if not model:
            raise Off("The model for search by meaning isn't installed.")
        got = self._call("POST", "/api/embed", {"model": model, "input": [t[:6000] for t in texts], "truncate": True, "keep_alive": "15m"}, 1800)
        return got["embeddings"]

    # ---------------------------------------------------------------- starting it
    def start(self):
        """Start Ollama with its cloud features off. Does nothing when it's already running."""
        if self.up(fresh=True):
            return True
        exe = find_program("", ("ollama",), (r"%LOCALAPPDATA%\Programs\Ollama\ollama.exe", r"%ProgramFiles%\Ollama\ollama.exe"))
        if not exe:
            return False
        env = {**os.environ, "OLLAMA_NO_CLOUD": "1", "OLLAMA_HOST": "127.0.0.1:%d" % self._where()[1]}
        try:
            self.life.logs.mkdir(parents=True, exist_ok=True)
            with open(self.life.logs / "ollama.log", "ab") as log:
                subprocess.Popen([exe, "serve"], env=env, stdout=log, stderr=log, stdin=subprocess.DEVNULL, **quiet_window())
        except OSError as e:
            self.log(f"Ollama didn't start: {e}")
            return False
        for _ in range(40):
            time.sleep(0.5)
            if self.up(fresh=True):
                return True
        return False


def cloud_is_off():
    """Whether Ollama's own settings file switches its cloud features off."""
    file = Path.home() / ".ollama" / "server.json"
    try:
        return bool(json.loads(file.read_text(encoding="utf-8")).get("disable_ollama_cloud"))
    except (OSError, ValueError, AttributeError):
        return False


def switch_cloud_off():
    """Add the one line Ollama's documentation gives for local-only use. Anything else in the file stays."""
    file = Path.home() / ".ollama" / "server.json"
    try:
        said = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    except ValueError:
        return False
    said["disable_ollama_cloud"] = True
    file.parent.mkdir(exist_ok=True)
    file.write_text(json.dumps(said, indent=2) + "\n", encoding="utf-8")
    return True
