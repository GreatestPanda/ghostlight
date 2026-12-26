"""A made-up life to try everything on. Nobody in it is real, and neither is the town.

Dates are worked out from today, so it always looks lived in. The cards are made ahead by hand and go
through the same checks as the home AI's, so nothing here needs a model.
"""
import datetime as dt
import io
import json
import os
import random
import re
import shutil
import textwrap
from email.message import EmailMessage

from .home_ai import Refused
from .lift import money

ME = "Casey"
SIGN = "MADE-UP LIFE.txt"


def d(days):
    return dt.date.today() + dt.timedelta(days=days)


def saturday():
    """Days until the next one."""
    return (5 - dt.date.today().weekday()) % 7 or 7


def say(day):
    return f"{day:%B} {day.day}, {day.year}"


# ---------------------------------------------------------------- the papers
# file name: (days ago, kind of file, the words on it)
def papers():
    t = lambda n: say(d(n))
    return {
        "water bill old.pdf": (38, "pdf", f"PORT ALDER WATER\nUtility statement\n\nStatement date: {t(-38)}\nAccount holder: Casey Marlowe\nService address: 14 Harbor Street\n\nWater and sewer, one month\nAmount due: $61.02\nDue by: {t(-20)}\n\nThank you for paying on time."),
        "water bill.pdf": (8, "pdf", f"PORT ALDER WATER\nUtility statement\n\nStatement date: {t(-8)}\nAccount holder: Casey Marlowe\nService address: 14 Harbor Street\n\nPrevious balance: $0.00\nWater and sewer, one month\nAmount due: $64.18\nDue by: {t(9)}\n\nA late fee of $5.00 is added after that date."),
        "plumber receipt.png": (41, "scan", f"TIDEWATER PLUMBING\nReceipt 2207\n\nDate: {t(-41)}\nCustomer: Casey Marlowe\n\nReplaced thermostat on water heater\nParts: $85.00\nLabor: $200.00\nTotal paid: $285.00\n\nParts and labor are covered\nfor one year. Ask for Marta."),
        "lease letter.pdf": (12, "pdf", f"HARBOR STREET RENTALS\n{t(-12)}\n\nDear Casey Marlowe,\n\nYour lease for 14 Harbor Street ends on {t(49)}. We would like to renew it for one more year. The new rent would be $1,150.00 a month, up from $1,095.00.\n\nPlease sign and return the enclosed renewal by {t(16)}. If we don't hear from you by then, the lease ends on its date.\n\nJoan Whitlock\nHarbor Street Rentals"),
        "dentist card.txt": (26, "txt", f"BAYVIEW DENTAL\nAppointment card\n\nFor: Casey Marlowe\nCleaning with Dr. Raman\n{t(24)}, 9:30 AM\n\nPlease call two days ahead if you need to change it."),
        "Saturday.eml": (3, "eml", ("Sam Okafor <sam@okafor.example>", "Saturday", f"Hey Casey,\n\nThe trailer is yours for Saturday, {t(saturday())}. I'll leave it unlocked at my place after 8. Just bring it back empty and with the lights plugged in, last time the left one was out.\n\nAnd thanks again for helping me move the piano.\n\nSam")),
        "invoice 1042.pdf": (20, "pdf", f"MARLOWE WOODWORKS\nInvoice 1042\n\nDate: {t(-20)}\nTo: Elena Ortega\nJob: kitchen table, white oak, seats eight\n\nDeposit received: $600.00\nBalance: $1,800.00\nPayment is due on delivery, planned for {t(25)}."),
        "lumber receipt.png": (18, "scan", f"CEDAR & SONS LUMBER\nPort Alder\n\n{t(-18)}\nSold to: Marlowe Woodworks\n\nWhite oak, 42 board feet\nWood glue, 2 bottles\nTotal: $412.60\nPaid by card"),
        "windshield claim.pdf": (12, "pdf", f"NORTHLINE MUTUAL\nClaims\n\n{t(-12)}\n\nCasey Marlowe\nClaim: van windshield, glass coverage\n\nWe opened a claim for the cracked windshield on your van. Your deductible is $100.00.\n\nWe still need two photos of the damage. Please send them by {t(6)}, or the claim will close.\n\nNorthline Mutual Claims"),
        "windshield receipt.txt": (10, "txt", f"CLEARVIEW GLASS\nReceipt\n\n{t(-10)}\nCustomer: Casey Marlowe\nVehicle: van\nNew windshield, fitted\nTotal paid: $389.00"),
        "van insurance.pdf": (15, "pdf", f"NORTHLINE MUTUAL\nPolicy renewal\n\n{t(-15)}\n\nCasey Marlowe\nVehicle: van\n\nYour policy renews on {t(30)}.\nSix-month premium: $612.40\n\nYou don't need to do anything if nothing has changed."),
        "phone bill.txt": (6, "txt", f"SKYLARK MOBILE\nMonthly bill\n\n{t(-6)}\nCasey Marlowe\nPlan: unlimited talk, 10 GB\nCharged to your card on {t(-6)}: $38.00\nNothing more is due."),
        "welding class.eml": (9, "eml", ("Port Alder College <classes@portalder.example>", "Your place in Evening Welding", f"Hello Casey Marlowe,\n\nYou have a place in Evening Welding. It starts on {t(20)} at 6:00 PM in the metal shop and runs for eight weeks.\n\nThe fee is $145.00. Please pay it by {t(11)} to keep your place.\n\nPort Alder College")),
        "letter from Ruth.png": (30, "scan", f"{t(-30)}\n\nDear Casey,\n\nThe blue chair arrived and it is\nlovely. It sits by the window now.\nYour grandfather would have liked\nthe joints. Come up in the spring\nwhen the road is clear.\n\nLove,\nAunt Ruth"),
        "business license.pdf": (5, "pdf", f"CITY OF PORT ALDER\nBusiness license renewal\n\n{t(-5)}\n\nBusiness: Marlowe Woodworks\nOwner: Casey Marlowe\n\nYour license runs out on {t(40)}. The renewal fee is $50.00.\nSend the attached form back before that date."),
        "van notes.txt": (22, "txt", f"Van, {t(-22)}\n\nOil changed at 141,300 miles. Used the 5W-30 from the shelf.\nThe back left tire is down to 4/32, so new ones by summer.\nThe side door sticks when it rains. Lee thinks it is the lower roller."),
        "table drawing notes.txt": (14, "txt", f"Ortega kitchen table, {t(-14)}\n\nElena picked the round-over edge and the matte finish.\nTop is glued up, 42 by 84 inches.\nLegs are cut. Mortises next, then a dry fit.\nShe wants it before her mother visits on {t(27)}."),
    }


def _form(what, area, when, who=(), where=(), things=(), projects=(), matter=None, amounts=(), dates=(), summary=(), one="", serious="no", sure="yes", unsure=()):
    q = lambda rows, *keys: [dict(zip(keys, r)) for r in rows]
    return {"what": what, "sure": sure, "area": area, "when": d(when).isoformat(), "who": q(who, "name", "part", "quote"), "where": q(where, "name", "quote"), "things": q(things, "name", "quote"), "projects": q(projects, "name", "quote"),
            "matter": dict(zip(("name", "standing", "quote"), matter)) if matter else {"name": "", "standing": "", "quote": ""}, "amounts": q(amounts, "label", "amount", "quote"),
            "dates": [{"label": l, "date": d(n).isoformat(), "due": due, "quote": quote} for l, n, due, quote in dates], "summary": q(summary, "sentence", "quote"), "one_line": one, "serious": serious, "unsure": list(unsure)}


def forms():
    t = lambda n: say(d(n))
    return {
        "water bill old.pdf": _form("water bill", "personal", -38, [("Port Alder Water", "sender", "PORT ALDER WATER")], things=(), amounts=[("Amount due", 61.02, "Amount due: $61.02")], dates=[("Payment due", -20, True, f"Due by: {t(-20)}")], summary=[(f"The water and sewer bill for one month is $61.02.", "Amount due: $61.02")], one="Water bill for $61.02"),
        "water bill.pdf": _form("water bill", "personal", -8, [("Port Alder Water", "sender", "PORT ALDER WATER")], amounts=[("Amount due", 64.18, "Amount due: $64.18"), ("Late fee", 5.00, "A late fee of $5.00 is added")], dates=[("Payment due", 9, True, f"Due by: {t(9)}")],
                                summary=[("The water and sewer bill for one month is $64.18.", "Amount due: $64.18"), (f"It’s due by {t(9)}, and a $5.00 late fee follows.", "A late fee of $5.00 is added after that date")], one=f"Water bill for $64.18, due {t(9)}"),
        "plumber receipt.png": _form("receipt", "personal", -41, [("Tidewater Plumbing", "plumber", "TIDEWATER PLUMBING"), ("Marta", "contact", "Ask for Marta")], things=[("water heater", "Replaced thermostat on water heater")], amounts=[("Total paid", 285, "Total paid: $285.00"), ("Labor", 200, "Labor: $200.00")],
                                     summary=[("The thermostat on the water heater was replaced for $285.00.", "Replaced thermostat on water heater"), ("Parts and labor are covered for one year, and Marta is the one to ask for.", "Parts and labor are covered")], one="Water heater thermostat replaced, $285.00"),
        "lease letter.pdf": _form("letter", "personal", -12, [("Harbor Street Rentals", "landlord", "HARBOR STREET RENTALS"), ("Joan Whitlock", "contact", "Joan Whitlock")], where=[("14 Harbor Street", "Your lease for 14 Harbor Street ends")], matter=("Lease renewal", "The renewal has to be signed and returned.", "Please sign and return the enclosed renewal"),
                                  amounts=[("New rent a month", 1150, "The new rent would be $1,150.00 a month"), ("Old rent a month", 1095, "up from $1,095.00")], dates=[("Sign and return the renewal", 16, True, f"by {t(16)}"), ("Lease ends", 49, False, f"ends on {t(49)}")],
                                  summary=[(f"The lease for 14 Harbor Street ends on {t(49)}, and a renewal for one more year is offered.", "We would like to renew it for one more year"), ("The rent would go from $1,095.00 to $1,150.00 a month.", "The new rent would be $1,150.00 a month"), (f"The renewal has to be signed and returned by {t(16)}.", "Please sign and return the enclosed renewal")], one=f"Lease renewal to sign by {t(16)}", serious="legal"),
        "dentist card.txt": _form("appointment card", "personal", -26, [("Bayview Dental", "dentist", "BAYVIEW DENTAL"), ("Dr. Raman", "dentist", "Cleaning with Dr. Raman")], dates=[("Cleaning", 24, False, f"{t(24)}, 9:30 AM")], summary=[(f"A cleaning with Dr. Raman is booked for {t(24)} at 9:30.", "Cleaning with Dr. Raman")], one=f"Dentist, {t(24)} at 9:30", serious="medical"),
        "Saturday.eml": _form("email", "personal", -3, [("Sam Okafor", "sender", "From: Sam Okafor")], things=[("trailer", "The trailer is yours for Saturday")], dates=[("Trailer is free", saturday(), False, f"for Saturday, {t(saturday())}")], summary=[(f"Sam is lending the trailer on Saturday, {t(saturday())}.", "The trailer is yours for Saturday"), ("It should come back empty, with the lights plugged in.", "Just bring it back empty and with the lights plugged in")], one="Sam is lending the trailer on Saturday"),
        "invoice 1042.pdf": _form("invoice", "business", -20, [("Elena Ortega", "customer", "To: Elena Ortega"), ("Marlowe Woodworks", "sender", "MARLOWE WOODWORKS")], things=[("kitchen table", "Job: kitchen table, white oak")], projects=[("Ortega table", "Job: kitchen table, white oak")], amounts=[("Balance", 1800, "Balance: $1,800.00"), ("Deposit received", 600, "Deposit received: $600.00")], dates=[("Delivery planned", 25, False, f"planned for {t(25)}")],
                                  summary=[("Elena Ortega owes $1,800.00 for the white oak kitchen table, after a $600.00 deposit.", "Balance: $1,800.00"), (f"Delivery is planned for {t(25)}, and the balance is due then.", "Payment is due on delivery")], one="Invoice 1042, $1,800.00 due on delivery"),
        "lumber receipt.png": _form("receipt", "business", -18, [("Cedar & Sons Lumber", "seller", "CEDAR & SONS LUMBER"), ("Marlowe Woodworks", "buyer", "Sold to: Marlowe Woodworks")], things=[("white oak", "White oak, 42 board feet")], projects=[], amounts=[("Total paid", 412.60, "Total: $412.60")], summary=[("White oak and wood glue came to $412.60.", "Total: $412.60")], one="Lumber for $412.60", unsure=["Is this lumber for the Ortega table?"]),
        "windshield claim.pdf": _form("insurance letter", "personal", -12, [("Northline Mutual", "insurer", "NORTHLINE MUTUAL")], things=[("van", "cracked windshield on your van")], matter=("Windshield claim", "Two photos are still needed.", "We still need two photos of the damage"), amounts=[("Deductible", 100, "Your deductible is $100.00")], dates=[("Send two photos", 6, True, f"by {t(6)}")],
                                      summary=[("A claim is open for the cracked windshield on the van, with a $100.00 deductible.", "We opened a claim for the cracked windshield"), (f"Two photos have to be sent by {t(6)}, or the claim closes.", "We still need two photos of the damage")], one=f"Send two photos for the claim by {t(6)}", serious="money"),
        "windshield receipt.txt": _form("receipt", "personal", -10, [("Clearview Glass", "seller", "CLEARVIEW GLASS")], things=[("van", "Vehicle: van")], matter=("Windshield claim", "", "New windshield, fitted"), amounts=[("Total paid", 389, "Total paid: $389.00")], summary=[("A new windshield was fitted on the van for $389.00.", "New windshield, fitted")], one="New windshield, $389.00"),
        "van insurance.pdf": _form("policy renewal", "personal", -15, [("Northline Mutual", "insurer", "NORTHLINE MUTUAL")], things=[("van", "Vehicle: van")], amounts=[("Six-month premium", 612.40, "Six-month premium: $612.40")], dates=[("Policy renews", 30, False, f"renews on {t(30)}")], summary=[(f"The van’s policy renews on {t(30)} for $612.40 every six months.", "Six-month premium: $612.40")], one=f"Van insurance renews {t(30)}, $612.40", serious="money"),
        "phone bill.txt": _form("phone bill", "personal", -6, [("Skylark Mobile", "sender", "SKYLARK MOBILE")], amounts=[("Charged", 38, "$38.00")], summary=[("The phone bill was $38.00, already charged to the card.", "Nothing more is due")], one="Phone bill, $38.00, already paid"),
        "welding class.eml": _form("email", "personal", -9, [("Port Alder College", "sender", "Port Alder College")], where=[("Port Alder College", "Port Alder College")], amounts=[("Fee due", 145, "The fee is $145.00")], dates=[("Class starts", 20, False, f"It starts on {t(20)}"), ("Pay the fee", 11, True, f"Please pay it by {t(11)}")],
                                   summary=[(f"There’s a place in Evening Welding, eight weeks from {t(20)} at 6:00 PM.", "You have a place in Evening Welding"), (f"The $145.00 fee is due by {t(11)}.", "The fee is $145.00")], one=f"Welding class, pay $145.00 by {t(11)}"),
        "letter from Ruth.png": _form("letter", "personal", -30, [("Aunt Ruth", "sender", "Aunt Ruth")], things=[("blue chair", "The blue chair arrived")], summary=[("The blue chair arrived, and Ruth likes it.", "The blue chair arrived and it is"), ("She asks for a visit in the spring, when the road is clear.", "Come up in the spring")], one="A letter from Ruth about the blue chair"),
        "business license.pdf": _form("license renewal", "business", -5, [("City of Port Alder", "sender", "CITY OF PORT ALDER"), ("Marlowe Woodworks", "business", "Business: Marlowe Woodworks")], amounts=[("Renewal fee due", 50, "The renewal fee is $50.00")], dates=[("Send the renewal form", 40, True, f"runs out on {t(40)}")],
                                      summary=[(f"The business license runs out on {t(40)}, and renewing costs $50.00.", "The renewal fee is $50.00")], one=f"Renew the business license by {t(40)}", serious="legal"),
        "van notes.txt": _form("notes", "personal", -22, [("Lee", "friend", "Lee thinks it is the lower roller")], things=[("van", "Van")], summary=[("The van’s oil was changed at 141,300 miles.", "Oil changed at 141,300 miles"), ("The back left tire is down to 4/32, so new ones are needed by summer.", "The back left tire is down to 4/32"), ("The side door sticks in the rain, maybe from the lower roller.", "The side door sticks when it rains")], one="Van notes: oil, tires and the side door"),
        "table drawing notes.txt": _form("notes", "business", -14, [("Elena Ortega", "customer", "Elena picked the round-over edge")], things=[("kitchen table", "Ortega kitchen table")], projects=[("Ortega table", "Ortega kitchen table")], dates=[("Elena’s mother visits", 27, False, f"visits on {t(27)}")],
                                         summary=[("Elena picked the round-over edge and the matte finish.", "Elena picked the round-over edge and the matte finish"), ("The top is glued up and the legs are cut, so the mortises come next.", "Mortises next, then a dry fit"), (f"She wants it before {t(27)}.", "She wants it before her mother visits")], one="Where the Ortega table stands"),
    }


class CannedAI:
    """Stands in for the home AI while the made-up life is set up."""
    last = {}

    def __init__(self):
        self.forms = forms()

    def up(self, fresh=False):
        return True

    def models(self, fresh=False):
        return [{"name": "made by hand"}]

    def pick(self, role):
        return "made by hand"

    def meaning_model(self):
        return ""

    def can(self, model, what):
        return False

    def ask(self, role, system, user, shape=None, **more):
        keys = set((shape or {}).get("properties", {}))
        if "one_line" in keys and "who" in keys:
            name = re.search(r"File name: (.+)", user)
            if name and name[1] in self.forms:
                return json.loads(json.dumps(self.forms[name[1]]))
            raise Refused("No form for this one.")
        if keys == {"checks"}:
            return {"checks": []}
        if keys == {"context"}:
            return {"context": ""}
        if not shape and "Write the summary for" in user:
            lines = [l for l in user.split("\n") if l.startswith("[")]
            return " ".join(re.sub(r"^\[[\d\-]+\] [^:]+: ", "", l).split(". ", 1)[-1].split(". ")[0].rstrip(".") + "." for l in lines[-4:])
        raise Refused("Nothing was made for this.")


# ---------------------------------------------------------------- making the files
def _pdf(text):
    """A one-page PDF, written out by hand."""
    lines = [w for l in text.split("\n") for w in (textwrap.wrap(l, 82) or [""])]
    clean = lambda s: s.encode("cp1252", "replace").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")
    body = b"BT /F1 12 Tf 72 720 Td 18 TL " + b" ".join(b"(" + clean(l) + b") Tj T*" for l in lines) + b" ET"
    parts = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>", b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
             b"<< /Length %d >>\nstream\n" % len(body) + body + b"\nendstream", b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"]
    out, spots = b"%PDF-1.4\n", []
    for i, p in enumerate(parts, 1):
        spots.append(len(out))
        out += b"%d 0 obj\n" % i + p + b"\nendobj\n"
    start = len(out)
    return out + b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % s for s in spots) + b"trailer << /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % start


def _scan(text):
    """A picture of a page, a little crooked, the way a scan comes out."""
    from PIL import Image, ImageDraw, ImageFont
    page = Image.new("L", (1240, 1600), 250)
    pen, y = ImageDraw.Draw(page), 170
    font = ImageFont.load_default(38)
    for line in text.split("\n"):
        pen.text((150, y), line, fill=30, font=font)
        y += 62
    out = io.BytesIO()
    page.rotate(0.5, fillcolor=250, resample=Image.Resampling.BICUBIC).save(out, "PNG")
    return out.getvalue()


def _eml(sender, subject, body, day):
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = sender, "Casey Marlowe <casey@marlowe.example>", subject
    m["Date"] = dt.datetime.combine(day, dt.time(9, 12)).strftime("%a, %d %b %Y %H:%M:%S +0000")
    m.set_content(body)
    return bytes(m)


def _file(name, kind, text, day):
    return {"pdf": lambda: _pdf(text), "scan": lambda: _scan(text), "txt": lambda: text.encode(), "eml": lambda: _eml(*text, day)}[kind]()


# ---------------------------------------------------------------- the rest of the life
JOBS = (
    ("Home", "Wipe down the stove", 10, 7, "", -9), ("Home", "Clear one shelf in the hall", 15, 0, "", None), ("Home", "Change the furnace filter", 10, 90, "", -70), ("Home", "Fix the dripping kitchen tap", 45, 0, "B", None),
    ("Paperwork", "Sort the mail pile", 10, 7, "", -4), ("Paperwork", "Photograph the windshield for the claim", 10, 0, "A", None),
    ("Health", "Stretch for ten minutes", 10, 2, "", -2), ("Health", "Book an eye exam", 10, 0, "B", None),
    ("People", "Call Aunt Ruth back", 15, 0, "", None), ("People", "Send Sam a photo of the piano", 5, 0, "C", None),
    ("Money", "Cancel the old gym membership", 10, 0, "", None), ("Money", "Check last month’s card charges", 15, 30, "", -31),
    ("Work", "Cut the mortises for the Ortega table", 120, 0, "A", None), ("Work", "Reply to the shelf inquiry", 10, 0, "", None), ("Learning", "Read ten pages", 15, 1, "", -1),
)
TIES = (("Sam Okafor", "a trailer", "would hand it over", "has happened", -3, "Bring it back empty."), ("Sam Okafor", "a truck", "would share it in person", "offered", -60, ""), ("Lee Brandt", "a boat", "has one", "a guess", -120, ""),
        ("Lee Brandt", "car repair", "would share it in person", "has happened", -22, "Knows vans."), ("Marta Reyes", "plumbing", "would share it in person", "has happened", -41, "Paid work."), ("Aunt Ruth", "a spare room", "would hand it over", "offered", -400, "In the spring, when the road is clear."))


def make(root):
    """Build the made-up life in an empty folder. Returns its folder."""
    from .house import House
    from .life import Life
    root = root.resolve()
    if root.exists() and any(root.iterdir()):
        if not (root / SIGN).exists():
            raise ValueError("That folder isn’t empty, and it isn’t a made-up life.")
        shutil.rmtree(root, onexc=lambda f, p, e: (os.chmod(p, 0o700), f(p)))
    root.mkdir(parents=True, exist_ok=True)
    (root / SIGN).write_text("Everyone and everything in this folder is invented. It’s here to try Ghostlight on.\nDelete the folder whenever you like.\n", encoding="utf-8")
    rng, today = random.Random(4), dt.date.today()
    life = Life(root)
    life.make_folders()
    life.settings["you"].update(name=ME, ready=True)
    life.settings["light"].update(mad_money_a_month=60.0)
    life.save_settings()
    house = House(life, ai=CannedAI())
    led = house.ledger

    # papers, filed on the evening they came in
    clock = {"now": None}
    life.clock = lambda: clock["now"]
    clock["now"] = dt.datetime.combine(d(-60), dt.time(12))
    house.lift.page_for("project", "Ortega table", "business")
    for person in ("Sam Okafor", "Lee Brandt", "Aunt Ruth", "Marta Reyes"):
        house.lift.page_for("who", person, "personal")
    led.put("names", kind="who", other="lee", name="Lee Brandt")
    led.put("names", kind="who", other="marta", name="Marta Reyes")
    rows = sorted(papers().items(), key=lambda r: -r[1][0])
    for name, (ago, kind, text) in rows:
        path = life.inbox / name
        path.write_bytes(_file(name, kind, text, d(-ago)))
        when = dt.datetime.combine(d(-ago), dt.time(20, 30))
        os.utime(path, (when.timestamp(), when.timestamp()))
        clock["now"] = when
        house.filing.run(by="test")
        while house.lift.step():
            pass
    clock["now"] = dt.datetime.combine(d(-1), dt.time(23, 40))
    while house.lift.sum_up_one():
        pass
    for id_ in [r["id"] for r in led.all("SELECT id FROM documents WHERE what IN ('water bill','phone bill') OR one_line LIKE 'Water heater%'")]:
        house.lift.mark_checked(id_)
    first = led.one("SELECT u.id FROM due u JOIN documents d ON d.id=u.doc WHERE d.when_date=? AND d.what='water bill'", d(-38).isoformat())
    if first:
        led.update("due", first["id"], state="done", done_on=d(-25).isoformat())

    # jobs, goals, a contract and low-battery cards
    clock["now"] = dt.datetime.combine(d(-32), dt.time(9))
    from . import jobs as jobs_part
    sections = {p: [] for p in house.jobs.parts()}
    for part, text, minutes, every, letter, last in JOBS:
        sections[part].append(jobs_part.write_line({"text": text, "minutes": minutes, "every": every, "letter": letter, "by": "", "last": d(last).isoformat() if last else "", "ticked": False, "stamp": ""}))
    house.jobs._write(list(sections.items()))
    for p, tune in house.jobs.parts() and [(p, {"Home": "getting there", "Paperwork": "getting there", "Health": "in tune", "People": "out of tune", "Money": "in tune", "Work": "getting there", "Learning": "in tune"}[p]) for p in house.jobs.parts()]:
        led.run("UPDATE parts SET state=?, state_on=? WHERE name=?", tune, d(-6).isoformat(), p)
    house.mentor.add_goal("Finish the Ortega table", "I delivered the Ortega table, and Elena’s family eats at it", "It’s the first piece that pays for the next one.", d(25).isoformat(), "typed in", 0, 10, "steps", "Work", "Cut the mortises", True, "business")
    for n, note in ((-30, "drawing"), (-26, "wood bought"), (-22, "boards cut"), (-19, "edges planed"), (-15, "top glued up"), (-8, "legs cut")):
        house.mentor.log_goal("Finish the Ortega table", 1, note, d(n))
    house.mentor.add_goal("Run 100 miles", "I ran 100 miles before spring", "I sleep better in the weeks I run.", d(80).isoformat(), "miles run", 0, 100, "miles", "Health", "An easy four on Saturday")
    house.mentor.add_goal("Bench 205", "I benched 205 pounds", "", d(120).isoformat(), "stat Bench max", 165, 205, "lb", "Health", "Three sets of five")
    house.mentor.draft("Phone sleeps in the kitchen", goal="Sleep that starts before midnight", why="The days after a bad night cost me more than the hour was worth.", rule="If it’s 10:30, then the phone goes on the kitchen charger.", system_may="Ask on the stat page whether it was kept.", after_three_misses="The review looks at what changed after dinner.", pause_if="Someone in the family is ill.", ends=d(70).isoformat())
    clock["now"] = dt.datetime.combine(d(-20), dt.time(9))
    house.mentor.submit("Phone sleeps in the kitchen", "Casey Marlowe")
    for n in range(-20, 0):
        led.put("contract_days", contract="Phone sleeps in the kitchen", day=d(n).isoformat(), kept=int(n not in (-13, -5)), note="")
    house.mentor.add_card("If the day was long, then sweep the shop for ten minutes and stop.")
    house.mentor.add_card("If nothing makes sense, then eat, then sort the mail pile.")
    house.mentor.set_thread("Marking out the mortises on the second pair of legs. Next: the sharp chisel is in the top drawer.", d(-1))

    # the last month of days
    led.set_meta("lit since", dt.datetime.combine(d(-32), dt.time(8)).isoformat())
    frogs = ("Plan the week’s cuts", "Glue up the table top", "Write to the insurer", "Plane the edges", "Price the shelf job", "Cut the legs", "Finish the drawing")
    small = [(p, t) for p, t, m, *_ in JOBS if m <= 15]
    for n in range(-31, 0):
        day = d(n).isoformat()
        low = n in (-17, -6)
        if low:
            led.put("days", day=day, low=1)
        picks = ([] if low else [("frog", "Work", rng.choice(frogs), 60)]) + [(f"small {i + 1}", p, t, 10) for i, (p, t) in enumerate(rng.sample(small, 1 if low else 2))]
        for slot, part, what, minutes in picks:
            done = rng.random() < (0.8 if slot == "frog" else 0.88) or n == -1
            led.put("mix", day=day, slot=slot, part=part, what=what, minutes=minutes, job=None, due=None, why="", state="done" if done else "open", note="")
            if done:
                led.insert("done", day=day, at=f"{day}T{rng.randint(8, 19):02d}:{rng.randint(0, 59):02d}:00", part=part, what=what, kind="frog" if slot == "frog" else "job", job=f"mix {day} {slot}", area="business" if part == "Work" else "personal")
        for i, name in enumerate(("Sleep", "Food", "Health", "Money", "Time with people")):
            led.put("basics", day=day, name=name, level=0 if low and name == "Sleep" else (1 if rng.random() < 0.3 else 2))
    led.insert("late", key="demo", what="Library books", since=dt.datetime.combine(d(-11), dt.time(0)).isoformat(), until=dt.datetime.combine(d(-10), dt.time(18, 20)).isoformat())

    clock["now"] = dt.datetime.now().replace(microsecond=0)
    house.light.close_days()
    house.light.take(20, "Lunch by the water")

    # numbers for the mirror, a year of them
    for m in range(12, -1, -1):
        on = d(-31 * m - 1)
        house.mirror.account("Checking", round(1450 + (12 - m) * 38 + rng.randint(-180, 180), 2), on.isoformat())
        house.mirror.account("Savings", 2600 + (12 - m) * 210, on.isoformat())
        house.mirror.write("Credit score", 688 + (12 - m) * 4 + rng.randint(-3, 3), on)
        led.run("INSERT OR IGNORE INTO workouts(day, exercise, weight, reps, source) VALUES(?,?,?,?,?)", on.isoformat(), "Bench press", 155 + ((12 - m) // 2) * 5, 3, "made up")
        house.mirror.write("Bench max", 155 + ((12 - m) // 2) * 5, on, "workouts")
        three = 1810 - (12 - m) * 21 + rng.randint(-12, 12)
        house.mirror.write("3-mile time", three, on, "runs")
        if m:
            month = on.isoformat()[:7]
            for s in ("Account balances", "Credit score", "Bench max", "3-mile time"):
                led.put("snapshots", month=month, stat=s, value=house.mirror._at(s, on.isoformat())["value"], unit=house.mirror.unit(s))
    for k, words in ((12, "Tired, but the shop is warm."), (6, "Slept in the van twice. Worth it."), (1, "The table might actually be good.")):
        house.mirror.words(d(-31 * k - 1).isoformat()[:7], words)
    for n in range(-30, 0, 3):
        miles = round(rng.uniform(2.6, 5.2), 1)
        led.insert("runs_logged", day=d(n).isoformat(), miles=miles, seconds=miles * 545, best_three=None, file=f"made up {n}")
    for n in range(-9, 0):
        house.jobs.did("Learning", "Read Shop notes on joinery", "logged", f"read {d(n).isoformat()} notes", d(n))
        led.put("pages_read", day=d(n).isoformat(), book="Shop notes on joinery", pages=rng.randint(6, 14), last_page=20 + (n + 10) * 10, source="typed in")

    # people, the calendar, what's nearby
    for person, thing, reach, sure, n, note in TIES:
        house.people.add_tie(person, thing, reach, sure, d(n).isoformat(), note)
    house.people.add_tie("Lee Brandt", "a ladder", "would share it in person", "offered", d(-4).isoformat(), "", "from the private room", "suggested")
    house.people.remember("Sam Okafor", "What matters to them", "His daughter’s recitals. Ask how the last one went.")
    house.people.remember("Sam Okafor", "Give and take", f"Helped him move the piano in {d(-50):%B}")
    house.people.remember("Sam Okafor", "Give and take", "He lent the trailer twice this year")
    house.people.talked("Sam Okafor", d(-3))
    led.put("contacts", name="Lee Brandt", phone="555-0142", email="lee@brandt.example", birthday="", source="made up", added=clock["now"].isoformat())
    at = lambda n, h, m=0: dt.datetime.combine(d(n), dt.time(h, m)).isoformat(timespec="minutes")
    for uid, start, end, title, place, who in (("a", at(0, 18), at(0, 19), "Supper with Lee", "The Net Loft", ""), ("b", at(1, 10), at(1, 11), "Call with Elena Ortega", "", ""), ("c", at(saturday(), 8, 30), at(saturday(), 10), "Pick up Sam’s trailer", "Sam’s place", "")):
        led.put("events", uid=uid, starts=start, ends=end, all_day=0, title=title, place=place, people=who, source="made up")
    for title, body, starts in (("Pipe clamps, set of six", "Free for a week with a tool library card.", ""), ("Moisture meter", "Free for a week with a tool library card.", ""), ("Repair café", "Bring one broken thing. Volunteers help fix it.", at(5, 13)), ("Open night at the boat shed", "Row a skiff with someone who knows how. No charge.", at(12, 17))):
        led.run("INSERT OR IGNORE INTO nearby(source, title, body, link, starts, fetched) VALUES(?,?,?,?,?,?)", "Port Alder Tool Library" if not starts else "Port Alder events", title, body, "", starts, clock["now"].isoformat())

    # the shelf and a project folder
    (life.shelf / "Eight weeks to three miles.txt").write_text("EIGHT WEEKS TO THREE MILES\n\nWeek one: walk two minutes, jog one minute, ten times. Three days a week.\nWeek four: jog eight minutes, walk two, three times.\nWeek eight: jog three miles without stopping.\n\nRest a day between runs. If a shin hurts for more than two days, take a week off.\n", encoding="utf-8")
    (life.shelf / "Shop notes on joinery.txt").write_text("SHOP NOTES ON JOINERY\n\nMortise and tenon. The tenon is about a third of the thickness of the leg. Cut the mortise first, then fit the tenon to it.\n\nDry fit everything before the glue comes out. White oak has tannins that stain where steel clamps touch wet glue, so put wax paper under them.\n\nDrawboring pulls a joint tight without clamps.\n", encoding="utf-8")
    side = root.parent / f"{root.name} projects" / "Ortega table"
    side.mkdir(parents=True, exist_ok=True)
    (side / "cut list.csv").write_text("part,count,length,width,thickness\ntop board,6,86,7.25,1.75\nleg,4,28.5,3.5,3.5\nlong apron,2,68,4.5,1\nshort apron,2,30,4.5,1\n", encoding="utf-8")
    (side / "finish schedule.txt").write_text("Matte oil, three coats, a day apart. Sand with 320 between coats.\n", encoding="utf-8")
    house.shelf.allow(str(side.parent), "project")
    house.shelf.look_over()
    for r in led.all("SELECT id, name FROM shelf_files WHERE kind='shelf'"):
        led.update("shelf_files", r["id"], card={"E": "An eight-week plan for getting from a one-minute jog to three miles.", "S": "Short notes on cutting and gluing wood joints."}[r["name"][0]], card_by="made by hand")

    # music, drone clips, backups, questions already answered
    for n, name, what in ((-40, "harbor at dawn.mp4", "Two minutes over the boats, before the wind"), (-12, "shop roof.mp4", "The new roof, for the insurance file")):
        led.insert("clips", day=d(n).isoformat(), name=name, place="Port Alder", what=what, project="", area="personal", where_kept="the cloud", sensitive=0)
    for place, n in (("home", -34), ("far", -96)):
        led.insert("backups", place=place, started=at(n, 11), finished=at(n, 11, 24), state="good", files=211, bytes=48_300_000, tried_back=3, said="")
    plumber = led.one("SELECT id, when_date, one_line FROM documents WHERE one_line LIKE 'Water heater%'")
    if plumber:
        led.insert("asks", asked=at(-2, 16), question="When did the plumber come, and what did it cost?", area="", state="answered", answer=f"{say(d(-41))}, and it cost {money(285)}, from Tidewater Plumbing’s receipt. Parts and labor are covered for one year.", sure="yes", model="made by hand", finished=at(-2, 16, 6), seconds=361,
                   sources=json.dumps([{"kind": "record", "label": f"receipt of {plumber['when_date']}, {plumber['one_line']}", "doc": plumber["id"], "quote": "Total paid: $285.00"}]))
    led.insert("asks", asked=at(-1, 19), question="Who could help me get out on the water?", area="", state="answered", answer="Lee Brandt has a boat, but whether he would share it is a guess. The boat shed has an open night where anyone can row a skiff.", sure="partly", model="made by hand", finished=at(-1, 19, 9), seconds=540,
               sources=json.dumps([{"kind": "tie", "label": "tie, Lee Brandt", "page": "Lee Brandt", "page_kind": "who", "quote": "a boat: has one"}, {"kind": "nearby", "label": f"nearby, Port Alder events, checked {today.isoformat()}", "quote": "Row a skiff with someone who knows how"}]))

    # this week's review, with the mentor's words
    r = house.mentor.open_review() if house.mentor.is_due() else None
    if r:
        f = json.loads(r["facts"])
        table = next(g for g in f["goals"] if g["name"] == "Finish the Ortega table")
        led.run("UPDATE reviews SET words=?, model='made by hand' WHERE week=?", f"The legs are cut and the top is glued up, Casey. That’s {table['now']:g} of {table['to']:g} steps, and it’s real wood standing in the shop. You did {f['frogs'][0]} of {f['frogs'][1]} frogs this week. The mortises are next, so put them first on the next clear morning. The claim photos take ten minutes, and the date won’t move for you. Get those out of the way and the week is yours.", r["week"])

    # what's in the inbox right now, and one thing the scan held back
    now = clock["now"]
    for name, kind, text in (("scan0031.png", "scan", f"PORT ALDER HARDWARE\n{say(today)}\nChisel, half inch\nTotal: $31.50"), ("note to self.txt", "txt", "Ask Elena whether the bench should match the table.")):
        (life.inbox / name).write_bytes(_file(name, kind, text, today))
    (life.inbox / "router sticker.txt").write_text("Shop router\nPassword: maple-otter-41\n", encoding="utf-8")
    from . import secrets_scan
    house.filing._hold(life.inbox / "router sticker.txt", secrets_scan.look("Password: maple-otter-41", "router sticker.txt"))
    room = life.room / "made-up room"
    room.mkdir(exist_ok=True)
    house.jobs.pick_frog(today, "Cut the mortises for the Ortega table", "Work", 120, "Work|cut the mortises for the ortega table", None, "Picked the night before", "The sharp chisel is in the top drawer.")
    led.set_meta("last_filing", {"at": at(-1, 20, 30), "filed": 2, "twice": 0, "held": 1, "trouble": 0})
    led.set_meta("heartbeat", now.isoformat())
    led.run("UPDATE signals SET last_ok=?", now.isoformat())
    from . import history
    history.save_hand_edits(life.notes, "The made-up life")
    house.close()
    life.clock = None
    return root
