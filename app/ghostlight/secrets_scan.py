"""Passwords, codes and keys never reach an AI.

Plain code looks through every new file before anything else does. A match is set aside
for a person to move to the safe. The match itself is never written down anywhere.
"""
import re

_VALUE = r"(?=[^\s]*[A-Za-z0-9])[^\s,;]{4,}"
RULES = (
    ("a password", re.compile(rf"\b(?:pass\s?word|pass\s?code|pass\s?phrase|passwd|pwd)\b(?:\s+is)?\s*[:=\-–]\s*{_VALUE}", re.I)),
    ("a password", re.compile(rf"\bpass\s?word\s+is\s+(?!required|incorrect|wrong|not|needed|invalid|expired|protected|case|the|your|a\b|set|too){_VALUE}", re.I)),
    ("a PIN", re.compile(r"\b(?:PIN|pin code|security code|access code|door code|gate code|alarm code)\b(?:\s+is|\s+number)?\s*[:=#\-–]?\s*\d{4,8}\b", re.I)),
    ("a private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY")),
    ("an access key", re.compile(r"\b(?:AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|sk-[A-Za-z0-9_\-]{24,}|xox[baprs]-[A-Za-z0-9\-]{10,}|AIza[0-9A-Za-z_\-]{30,}|eyJ[A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-]{20,}\.)")),
    ("an access key", re.compile(r"\b(?:api[_ -]?key|secret[_ -]?key|client[_ -]?secret|access[_ -]?token|auth[_ -]?token)\b\s*[:=]\s*[\"']?[A-Za-z0-9_\-/+=]{16,}", re.I)),
)
_CODES_NEAR = re.compile(r"\b(?:recovery|backup|one[- ]time|2fa|two[- ]factor|emergency|scratch)\s+codes?\b", re.I)
_CODE = re.compile(r"\b(?:[A-Za-z0-9]{4,6}[- ][A-Za-z0-9]{4,6}(?:[- ][A-Za-z0-9]{4,6})?|\d{8}|[a-z0-9]{8,12})\b")
_SEED_NEAR = re.compile(r"\b(?:seed|recovery|secret|mnemonic)\s+(?:phrase|words)\b", re.I)
_CARD = re.compile(r"\b(?:\d[ -]?){13,19}\b")
_CARD_NEAR = re.compile(r"\b(?:cvv|cvc|security code|exp(?:iry|ires|iration)?\b)", re.I)
NAMES = re.compile(r"(?:^|[ _\-.])(?:passwords?|passcodes?|recovery[ _\-]?codes?|backup[ _\-]?codes?|id_rsa|id_ed25519|id_ecdsa|seed[ _\-]?phrase|private[ _\-]?key)(?:[ _\-.]|$)|\.(?:kdbx?|keyx?|pem|p12|pfx|ppk|ovpn|jks|keystore)$|^\.env|^credentials(?:\.json|\.csv)?$", re.I)


def _luhn(digits):
    total = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d)
        if i % 2:
            n = n * 2 - 9 if n > 4 else n * 2
        total += n
    return total % 10 == 0


def look(text, name=""):
    """What a file seems to hold, in plain words. Never the secret itself."""
    found = []
    if name and NAMES.search(name):
        found.append("a name that sounds like keys or passwords")
    for what, rule in RULES:
        if rule.search(text):
            found.append(what)
    near = _CODES_NEAR.search(text)
    if near:
        around = text[near.start():near.start() + 900]
        codes = [c for c in _CODE.findall(around) if re.search(r"\d", c)]
        if len(codes) >= 4:
            found.append("a set of recovery codes")
    near = _SEED_NEAR.search(text)
    if near:
        words = re.findall(r"\b[a-z]{3,8}\b", text[near.end():near.end() + 500])
        if len(words) >= 12 and not re.search(r"[.!?] [A-Z]", text[near.end():near.end() + 120]):
            found.append("a recovery phrase")
    if _CARD_NEAR.search(text):
        for hit in _CARD.findall(text):
            digits = re.sub(r"\D", "", hit)
            if 13 <= len(digits) <= 19 and len(set(digits)) > 3 and _luhn(digits):
                found.append("a full card number")
                break
    return list(dict.fromkeys(found))
