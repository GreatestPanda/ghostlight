"""One settings file: life/settings.toml. Plain text, safe to edit by hand."""
import copy
import tomllib

# Each setting: its default, and the line of explanation written above it in the file.
SETTINGS = {
    "you": {
        "name": ("", "What Ghostlight may call you. Leave it empty and it won't use a name."),
        "ready": (False, "Turns true once the first questions have been answered."),
    },
    "times": {
        "evening": ("20:30", "When the day's papers get filed."),
        "check_in": ("21:15", "When the lamp moves to the private room."),
        "review_day": ("Sunday", "The day of the weekly review."),
        "review_time": ("18:00", "The time of the weekly review."),
        "night_starts": ("22:30", "Older papers are read between these two times."),
        "night_ends": ("07:00", ""),
    },
    "home_ai": {
        "address": ("http://127.0.0.1:11434", "Where Ollama listens. Only this computer is allowed."),
        "filing_model": ("auto", "Reads, sums up and links every document. auto picks the best one installed."),
        "librarian_model": ("auto", "Answers questions."),
        "mentor_model": ("auto", "Writes the weekly review."),
        "confidante_model": ("auto", "Runs the private room."),
        "meaning_model": ("bge-m3", "Search by meaning. Changing it means building that index again."),
        "context": (16384, "How much text a model holds at once. Lower it if memory runs short."),
        "check_twice": (True, "A second reading that looks for mistakes. Slower, and more accurate."),
        "older_papers": ("night", "When older papers are read: night, always or off."),
        "start_ollama": (True, "Start Ollama when Ghostlight starts, with its cloud features off."),
    },
    "light": {
        "mad_money_a_month": (0.0, "Dollars. A thirtieth of it can be earned each day, and never more than $10. 0 turns it off."),
        "check_in_counts": (False, "Whether a missed check-in stops the clock."),
    },
    "backups": {
        "home_every_days": (90, "How often the drive at home gets updated."),
        "far_every_days": (120, "How often the drive at the far house gets updated."),
        "kopia": ("", "Where kopia.exe is, if it isn't found by itself."),
    },
    "safe": {
        "keepassxc": ("", "Where KeePassXC.exe is, if it isn't found by itself."),
        "veracrypt": ("", "Where VeraCrypt.exe is, if it isn't found by itself."),
        "room_volume": ("", "The locked VeraCrypt file for the private room. Empty means life/private-room/room.hc."),
        "room_letter": ("R", "The drive letter the private room opens as."),
    },
    "readers": {
        "tesseract": ("", "Where tesseract.exe is, if it isn't found by itself."),
        "language": ("eng", "The language on your papers, in Tesseract's own code."),
        "ears": ("auto", "The Whisper model for voice notes: auto, off, or a model's name or folder."),
    },
    "website": {
        "port": (8410, "Ghostlight opens at http://localhost:8410"),
        "room_port": (8411, "The private room runs apart from the rest, on its own port."),
        "tunnel_address": ("", "Set by the phone setup. Empty keeps the website on this computer only."),
    },
}


def defaults():
    return {s: {k: copy.deepcopy(v[0]) for k, v in d.items()} for s, d in SETTINGS.items()}


def _say(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(_say(v) for v in value) + "]"
    text = str(value).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    return f'"{text}"'


def dump(values):
    lines = ["# Ghostlight's settings. Save the file and restart Ghostlight to use a change.", ""]
    for section, fields in SETTINGS.items():
        lines.append(f"[{section}]")
        for key, (default, why) in fields.items():
            if why:
                lines.append(f"# {why}")
            lines.append(f"{key} = {_say(values.get(section, {}).get(key, default))}")
        lines.append("")
    return "\n".join(lines)


def load(path):
    values = defaults()
    if path.exists():
        found = tomllib.loads(path.read_text(encoding="utf-8-sig"))
        for section, fields in found.items():
            if section in values and isinstance(fields, dict):
                for key, value in fields.items():
                    if key in values[section]:
                        want = type(SETTINGS[section][key][0])
                        if want is float and isinstance(value, int) and not isinstance(value, bool):
                            value = float(value)
                        if isinstance(value, want):
                            values[section][key] = value
    return values


def save(path, values):
    path.parent.mkdir(parents=True, exist_ok=True)
    fresh = path.with_suffix(".new")
    fresh.write_text(dump(values), encoding="utf-8")
    fresh.replace(path)
