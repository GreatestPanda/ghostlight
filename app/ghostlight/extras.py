"""Setting up the parts that need a person. "More setup" opens this as a short menu, one step at a time.

Nothing here runs by itself. These steps go online, because they fetch other people's programs from
where those people publish them. Ghostlight's own work never does.
"""
import base64
import datetime as dt
import ipaddress
import os
import re
import subprocess
import sys
from pathlib import Path

from .life import Life, default_root

HOME, PHONES = "10.77.0.1", "10.77.0."


# ---------------------------------------------------------------- keys, made here and never sent anywhere
def wg_keys():
    from cryptography.hazmat.primitives import serialization as s
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
    raw = bytearray(os.urandom(32))
    raw[0] &= 248
    raw[31] = (raw[31] & 127) | 64
    private = X25519PrivateKey.from_private_bytes(bytes(raw))
    public = private.public_key().public_bytes(s.Encoding.Raw, s.PublicFormat.Raw)
    return base64.b64encode(bytes(raw)).decode(), base64.b64encode(public).decode()


def certificate(folder):
    """An authority of its own, and one certificate for the tunnel's address. Browsers only allow the microphone on a trusted page."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization as s
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID
    name = lambda n: x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, n)])
    now, day = dt.datetime.now(dt.timezone.utc), dt.timedelta(days=1)
    pem = lambda k: k.private_bytes(s.Encoding.PEM, s.PrivateFormat.PKCS8, s.NoEncryption())
    ca_key_file, ca_file = folder / "authority.key", folder / "Ghostlight certificate.crt"
    if ca_key_file.exists() and ca_file.exists():
        ca_key, ca = s.load_pem_private_key(ca_key_file.read_bytes(), None), x509.load_der_x509_certificate(ca_file.read_bytes())
    else:
        ca_key = ec.generate_private_key(ec.SECP256R1())
        key_id = x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key())
        ca = (x509.CertificateBuilder().subject_name(name("Ghostlight at home")).issuer_name(name("Ghostlight at home")).public_key(ca_key.public_key()).serial_number(x509.random_serial_number())
              .not_valid_before(now - day).not_valid_after(now + 3650 * day).add_extension(x509.BasicConstraints(ca=True, path_length=0), True).add_extension(key_id, False)
              .add_extension(x509.KeyUsage(False, False, False, False, False, True, True, False, False), True)
              .add_extension(x509.NameConstraints([x509.IPAddress(ipaddress.ip_network("10.77.0.0/24"))], None), True).sign(ca_key, hashes.SHA256()))     # it can only ever vouch for the tunnel
        ca_key_file.write_bytes(pem(ca_key))
        ca_file.write_bytes(ca.public_bytes(s.Encoding.DER))
    key = ec.generate_private_key(ec.SECP256R1())
    leaf = (x509.CertificateBuilder().subject_name(name("Ghostlight")).issuer_name(ca.subject).public_key(key.public_key()).serial_number(x509.random_serial_number()).not_valid_before(now - day).not_valid_after(now + 820 * day)
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address(HOME))]), False).add_extension(x509.BasicConstraints(ca=False, path_length=None), True).add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), False)
            .add_extension(x509.KeyUsage(True, False, False, False, False, False, False, False, False), True).add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()), False).add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), False)
            .sign(ca_key, hashes.SHA256()))
    (folder / "site.key").write_bytes(pem(key))
    (folder / "site.pem").write_bytes(leaf.public_bytes(s.Encoding.PEM) + ca.public_bytes(s.Encoding.PEM))


# ---------------------------------------------------------------- the tunnel
def read_peers(conf):
    text = conf.read_text(encoding="utf-8") if conf.exists() else ""
    return [dict(re.findall(r"(?m)^(# name|PublicKey|PresharedKey|AllowedIPs) = (.+)$", "# name = " + b)) for b in text.split("# name = ")[1:]]


def write_conf(conf, private, port, peers):
    out = ["[Interface]", f"PrivateKey = {private}", f"ListenPort = {port}", f"Address = {HOME}/24", ""]
    for p in peers:
        out += ["[Peer]", f"# name = {p['# name']}", f"PublicKey = {p['PublicKey']}", f"PresharedKey = {p['PresharedKey']}", f"AllowedIPs = {p['AllowedIPs']}", ""]
    conf.write_text("\n".join(out), encoding="utf-8")


def tunnel_parts(folder):
    conf = folder / "ghostlight.conf"
    text = conf.read_text(encoding="utf-8") if conf.exists() else ""
    get = lambda k, other="": (re.search(rf"(?m)^{k} = (.+)$", text) or [None, other])[1]
    return conf, get("PrivateKey"), int(get("ListenPort", "51820")), read_peers(conf)


def add_phone(folder, name, outside, port=None):
    """Returns the phone's side of the tunnel, as the text WireGuard's app reads from a QR code."""
    folder.mkdir(parents=True, exist_ok=True)
    conf, private, old_port, peers = tunnel_parts(folder)
    port = port or old_port
    if not private:
        private, _ = wg_keys()
    from cryptography.hazmat.primitives import serialization as s
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
    home_public = base64.b64encode(X25519PrivateKey.from_private_bytes(base64.b64decode(private)).public_key().public_bytes(s.Encoding.Raw, s.PublicFormat.Raw)).decode()
    peers = [p for p in peers if p["# name"] != name]
    used = {p["AllowedIPs"].split("/")[0] for p in peers}
    ip = next(f"{PHONES}{n}" for n in range(2, 250) if f"{PHONES}{n}" not in used)
    mine, public = wg_keys()
    shared = base64.b64encode(os.urandom(32)).decode()
    peers.append({"# name": name, "PublicKey": public, "PresharedKey": shared, "AllowedIPs": f"{ip}/32"})
    write_conf(conf, private, port, peers)
    if not (folder / "site.pem").exists():
        certificate(folder)
    where = f"[{outside}]" if ":" in outside and not outside.startswith("[") else outside
    return "\n".join(["[Interface]", f"PrivateKey = {mine}", f"Address = {ip}/32", "", "[Peer]", f"PublicKey = {home_public}", f"PresharedKey = {shared}", f"AllowedIPs = {HOME}/32", f"Endpoint = {where}:{port}", "PersistentKeepalive = 25", ""])


ADMIN = """# Turns the phone's tunnel on, or on again after a change. Windows asks for an administrator, because it adds a network.
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {{
  Start-Process powershell -Verb RunAs -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File',('"' + $MyInvocation.MyCommand.Path + '"')
  exit
}}
$wg = "$env:ProgramFiles\\WireGuard\\wireguard.exe"
if (-not (Test-Path $wg)) {{ Write-Host "WireGuard isn't installed yet. Pick 1 in 'More setup' first."; Read-Host "Press Enter"; exit 1 }}
& $wg /uninstalltunnelservice ghostlight 2>$null
Start-Sleep 2
& $wg /installtunnelservice "$here\\ghostlight.conf"
Get-NetFirewallRule -DisplayName "Ghostlight*" -ErrorAction SilentlyContinue | Remove-NetFirewallRule
# Only the phone's own addresses may reach the website, and only through the tunnel.
New-NetFirewallRule -DisplayName "Ghostlight website, tunnel only" -Direction Inbound -Action Allow -Protocol TCP -LocalAddress {home} -RemoteAddress 10.77.0.0/24 -LocalPort {ports} | Out-Null
New-NetFirewallRule -DisplayName "Ghostlight tunnel" -Direction Inbound -Action Allow -Protocol UDP -LocalPort {port} | Out-Null
Write-Host "The tunnel is on. On the router, send UDP port {port} to this computer."
Read-Host "Press Enter to close"
"""


def phone(life):
    folder = life.root.parent / "runtime" / "tunnel"
    print("\nThe phone reaches this computer through a private tunnel. Only a phone holding a key can use it.\n")
    print("1. What address does your home have on the internet?\n   Look at icanhazip.com on this computer, or type a name if your router has one.")
    outside = input("   Address: ").strip()
    if not outside:
        return
    name = re.sub(r"[^\w \-]", "", input("2. A name for this phone (for example, My phone): ").strip()) or "phone"
    text = add_phone(folder, name, outside)
    _, _, port, _ = tunnel_parts(folder)
    life.set("website", "tunnel_address", HOME)
    (folder / "Turn the tunnel on.ps1").write_text(ADMIN.format(home=HOME, port=port, ports=f"{life.get('website', 'port')},{life.get('website', 'room_port')}"), encoding="utf-8-sig")
    import segno
    print("\n3. On the phone, open WireGuard, tap +, and scan this:\n")
    segno.make(text, error="m").terminal(compact=True)
    input("\n   Press Enter once it's scanned. The code holds the phone's key, so it isn't saved anywhere.")
    os.system("cls" if os.name == "nt" else "clear")
    print(f"""4. Run this next, and say yes when Windows asks:
   {folder / 'Turn the tunnel on.ps1'}
   (right-click it, then Run with PowerShell)

5. On the router, send UDP port {port} to this computer.

6. Restart Ghostlight. On the phone, turn the tunnel on and open https://{HOME}:{life.get('website', 'port')}
   The first time, the phone warns that it doesn't know this page. Go on anyway, open
   https://{HOME}:{life.get('website', 'port')}/certificate, install what it saves, and the warning is gone for good.
   Then add the page to the home screen.
""")
    if os.name == "nt":
        os.startfile(folder)


def lost_phone(life):
    folder = life.root.parent / "runtime" / "tunnel"
    conf, private, port, peers = tunnel_parts(folder)
    if not peers:
        print("No phone has a key.")
        return
    for i, p in enumerate(peers, 1):
        print(f"  {i}. {p['# name']}")
    n = input("Which one is lost? ").strip()
    if n.isdigit() and 1 <= int(n) <= len(peers):
        gone = peers.pop(int(n) - 1)
        write_conf(conf, private, port, peers)
        print(f"{gone['# name']} has no key now. Run “Turn the tunnel on.ps1” in {folder} once more, and the tunnel stops answering it.")


# ---------------------------------------------------------------- the ears
def ears(life, model="small.en"):
    """About half a gigabyte, once. After that, speech becomes words without the internet."""
    to = life.root.parent / "runtime" / "whisper" / model
    if (to / "model.bin").exists():
        print("The ears are already here.")
        return
    from faster_whisper import download_model
    print(f"Fetching Whisper {model} from Hugging Face. About half a gigabyte.")
    download_model(model, output_dir=str(to))
    print("Done. Voice notes and spoken answers turn into words on this computer from now on.")


def fetch_rememory(life):
    import urllib.request
    to = life.root.parent / "runtime" / "rememory"
    to.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen("https://eljojo.github.io/rememory/maker.html", timeout=60) as r:
        page = r.read()
    if b"rememory" not in page.lower():
        raise OSError("That wasn't ReMemory's page.")
    (to / "maker.html").write_bytes(page)
    print(f"ReMemory's page is saved, {len(page) / 1e6:.1f} MB. It works with the internet off.")


# ---------------------------------------------------------------- other people's programs, from where they're published
PROGRAMS = (("KeePassXC", "KeePassXCTeam.KeePassXC", "the vault: passwords and passkeys", "keepassxc.org"), ("VeraCrypt", "IDRIX.VeraCrypt", "the lock on the private room", "veracrypt.io"), ("Kopia", "Kopia.KopiaCLI", "locked backups", "kopia.io"),
            ("Tesseract", "UB-Mannheim.TesseractOCR", "reading scans", "github.com/UB-Mannheim/tesseract/wiki"), ("Ollama", "Ollama.Ollama", "running the home AI", "ollama.com"), ("WireGuard", "WireGuard.WireGuard", "the phone's private tunnel", "wireguard.com"),
            ("Syncthing", "Syncthing.Syncthing", "sending the phone's photos and files home", "syncthing.net"), ("Navidrome", "Navidrome.Navidrome", "music, off Apple Music and Spotify", "navidrome.org"), ("Obsidian", "Obsidian.Obsidian", "a nicer way to read the notes, if wanted", "obsidian.md"))
MODELS = (("gemma4:26b", "reads papers and pictures, answers, runs the private room", "about 18 GB"), ("bge-m3", "search by meaning", "about 1.2 GB"))


def yes(ask):
    return input(f"{ask} [y/n] ").strip().lower().startswith("y")


def programs(life):
    import shutil
    from .home_ai import HomeAI
    winget = shutil.which("winget")
    print("Each one is free and keeps its own license. They come from their makers, through Windows' own installer.\n")
    for name, id_, what, site in PROGRAMS:
        here = winget and subprocess.run([winget, "list", "-e", "--id", id_, "--accept-source-agreements"], capture_output=True).returncode == 0
        if here:
            print(f"  {name}: already here.")
        elif yes(f"  {name}, for {what}?"):
            if winget:
                subprocess.run([winget, "install", "-e", "--id", id_])
            else:
                print(f"    Get it at {site}")
    ai = HomeAI(life)
    if ai.start():
        have = [m["name"] for m in ai.models(fresh=True)]
        for name, what, size in MODELS:
            if any(h == name or h.startswith(name + ":") or h.startswith(name + "-") for h in have):
                print(f"  {name}: already here.")
            elif yes(f"  The {name} model, {size}? It {what if what.startswith('reads') else 'does ' + what}."):
                if subprocess.run([shutil.which("ollama") or os.path.expandvars(r"%LOCALAPPDATA%\Programs\Ollama\ollama.exe"), "pull", name]).returncode:
                    print("    That didn't work. If Ollama is blocked from the internet, pick 10 and let it online first.")
        from .home_ai import cloud_is_off, switch_cloud_off
        if not cloud_is_off() and yes("  Switch Ollama's cloud features off, so nothing it's asked can leave this computer?"):
            print("    Off." if switch_cloud_off() else "    Its settings file couldn't be changed.")
        if os.name == "nt" and yes("  Block Ollama from the internet as well, now that its models are here? It still answers this computer."):
            offline(life, "block")
    else:
        print("  The home AI's models can be fetched once Ollama is installed.")
    if not (life.root.parent / "runtime" / "rememory" / "maker.html").exists() and yes("  ReMemory's page, for the emergency vault's three keys?"):
        fetch_rememory(life)


def nearby(life):
    """The lists the outside helper fetches. It gets the same ones each day, whatever has been asked."""
    file = life.root.parent / "outside" / "lists.toml"
    if not file.exists():
        file.parent.mkdir(exist_ok=True)
        file.write_text((Path(__file__).parent / "lists example.toml").read_text(encoding="utf-8"), encoding="utf-8")
    print(f"The lists are in {file}. Each one has a name, a link and a kind.")
    if os.name == "nt":
        os.startfile(file)


def with_computer(life):
    file = Path(__file__).resolve().parents[1] / "extras" / "Start with the computer.ps1"
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(file), "-Who", f"{os.environ.get('USERDOMAIN', '')}\\{os.environ.get('USERNAME', '')}"])


MENU = (("The other programs, and the home AI's models", programs), ("Start Ghostlight with the computer", with_computer), ("The ears: speech into words, for voice notes and the check-in", lambda l: ears(l)), ("The phone", phone),
        ("A phone was lost", lost_phone), ("What's around here: events and things to borrow", nearby), ("Bank balances, read only, through SimpleFIN", lambda l: bank(l)), ("Check that all of it works on this computer", lambda l: check()),
        ("Bring everything back from a backup drive", lambda l: restore(l)), ("Keep the home AI off the internet", lambda l: offline(l)), ("Before sharing the program: is anything of mine in it?", lambda l: sharing(l)))


def menu(life):
    while True:
        print("\n  More setup. Pick a number, or press Enter to close.\n")
        for i, (what, _) in enumerate(MENU, 1):
            print(f"  {i}. {what}")
        n = input("\n  ").strip()
        if not n:
            return
        if n.isdigit() and 1 <= int(n) <= len(MENU):
            print()
            try:
                MENU[int(n) - 1][1](life)
            except (OSError, ValueError, KeyboardInterrupt, EOFError) as e:
                print(f"\n  That stopped: {e}")


def check():
    """Runs every test on made-up papers, with stand-ins for Ollama and Kopia. A real life is never touched."""
    tests = Path(__file__).resolve().parents[1] / "tests"
    print("This takes about two minutes.\n")
    r = subprocess.run([sys.executable, "-W", "ignore", "-m", "unittest", "discover", "-s", str(tests)], capture_output=True, text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONPATH": str(tests.parent), "PYTHONIOENCODING": "utf-8"})
    out = default_root().parent / "runtime" / "last check.txt"
    out.parent.mkdir(exist_ok=True)
    out.write_text(r.stdout + r.stderr, encoding="utf-8")
    said = re.search(r"Ran (\d+) tests", r.stderr)
    print(f"  {said[1] if said else 'No'} checks ran. " + ("All of them passed." if r.returncode == 0 else f"Some didn't pass. The details are in {out}"))


def offline(life, what=""):
    """A rule in Windows' own firewall. Ghostlight can't go online anyway, and this makes sure of the program it asks."""
    what = what or {"1": "block", "2": "let"}.get(input("1. Block Ollama from the internet\n2. Let it online again, to fetch a model\n\n  ").strip(), "")
    if what:
        file = Path(__file__).resolve().parents[1] / "extras" / "Keep the home AI offline.ps1"
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(file), "-Folder", os.path.expandvars(r"%LOCALAPPDATA%\Programs\Ollama"), *(["-Off"] if what == "let" else [])])


SHARED = ("README.md", "LICENSE", "SECURITY.md", "Read me first.txt", ".gitignore", ".gitattributes", "*.bat", "app/**/*", "docs/**/*", ".github/**/*")


def left_in_the_app(life, here=None):
    """Anything from this life that shows up in what's shared: [(what, file, line)]."""
    from . import secrets_scan
    from .house import House
    house = House(life)
    led, words = house.ledger, {life.get("you", "name"), os.environ.get("USERNAME", ""), os.environ.get("COMPUTERNAME", "")}
    words |= {r["name"] for r in led.all("SELECT name FROM pages WHERE kind<>'thing' UNION SELECT other FROM names WHERE kind<>'thing'")}
    for r in led.all("SELECT name, phone, email FROM contacts"):
        words |= {r["name"], r["phone"], r["email"]}
    house.close()
    mine = life.root / "never share.txt"                                     # more words, one on each line, for anything the ledger doesn't know
    if mine.exists():
        words |= set(mine.read_text(encoding="utf-8").split("\n"))
    words = sorted({w.strip() for w in words if w and len(w.strip()) > 3 and w.strip().lower() not in ("root", "user", "admin", "owner", "administrator", "guest", "localhost")}, key=len, reverse=True)
    find = re.compile(r"(?<!\w)(" + "|".join(re.escape(w) for w in words) + r")(?!\w)", re.I) if words else None
    here, out = here or Path(__file__).resolve().parents[2], []
    files = {p for want in SHARED for p in here.glob(want) if p.is_file() and p.relative_to(here).parts[:2] != ("app", "packages") and "__pycache__" not in p.parts}
    for file in sorted(files):
        rel = file.relative_to(here).as_posix()
        out += [(m[1], rel, 0) for m in (find.finditer(rel) if find else ())]
        if file.suffix not in (".py", ".md", ".txt", ".js", ".css", ".json", ".html", ".svg", ".toml", ".yml", ".bat", ".ps1", ".sh", ".webmanifest", ""):
            continue
        text = file.read_text(encoding="utf-8", errors="replace")
        for n, line in enumerate(text.split("\n"), 1):
            out += [(m[1], rel, n) for m in (find.finditer(line) if find else ())]
        if not rel.startswith("app/tests/") and rel not in ("app/ghostlight/demo.py", "app/ghostlight/secrets_scan.py", "app/GUIDE.md"):
            out += [(why, rel, 0) for why in secrets_scan.look(text)]
    return out


def sharing(life):
    found = left_in_the_app(life)
    if not found:
        print("Nothing from this life shows up in what's shared.\nThe folders life, runtime, outside and the made-up life are never shared. The file .gitignore keeps them out.")
        return
    print("Look at each of these before it goes anywhere public:\n")
    spots = {}
    for what, file, line in found:
        spots.setdefault(what.lower(), []).append((what, file + (f", line {line}" if line else "")))
    for hits in list(spots.values())[:60]:
        print(f"  {hits[0][0]}: {'; '.join(where for _, where in hits[:3])}" + (f"; and {len(hits) - 3} more" if len(hits) > 3 else ""))


def restore(life):
    from .backups import everything_back
    from .__main__ import already_running
    if already_running(life.get("website", "port")):
        print("Ghostlight is on. Stop it first.")
        return
    everything_back(life)


def bank(life):
    print("SimpleFIN reads balances and can't move money. It costs a little each year, and it sees your balances.\nMake a setup token at bridge.simplefin.org, then paste it here.\n")
    place = life.root.parent / "outside"
    place.mkdir(exist_ok=True)
    subprocess.run([sys.executable, "-m", "ghostlight.outside", str(place), "connect-bank"], env={**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1])})


def main():
    life = Life(default_root()).make_folders()
    job = sys.argv[1] if len(sys.argv) > 1 else ""
    if job == "phone":
        phone(life)
    elif job == "ears":
        ears(life, *(sys.argv[2:3]))
    else:
        menu(life)


if __name__ == "__main__":
    main()
