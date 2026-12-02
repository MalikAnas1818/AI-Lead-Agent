"""
DEMO_MODE=true  ->  lets you see the dashboard working WITHOUT any credentials.

Everything here is fake: an in-memory "sheet" with fictional businesses, simulated delays and
canned research/email text. No network calls, no LLM, no emails. Real runs never import this.
"""
import time
from types import SimpleNamespace

from tools import sheet_manager as sm

_LEADS = [
    dict(business_name="Demo Dental Studio", website="https://demo-dental.example", email="hello@demo-dental.example",
         category="Dental clinic", phone="", address="12 High Street", google_maps_url="", rating="", reviews=""),
    dict(business_name="Demo Bean & Bakery", website="", email="cafe@demo-bean.example",
         category="Cafe", phone="+44 20 0000 0001", address="4 Market Lane", google_maps_url="", rating="4.6", reviews="212"),
    dict(business_name="Demo Fitness Hub", website="https://demo-fitness.example", email="team@demo-fitness.example",
         category="Gym", phone="", address="", google_maps_url="", rating="", reviews=""),
    dict(business_name="Demo Law Partners", website="https://demo-law.example", email="",
         category="Law firm", phone="", address="", google_maps_url="", rating="", reviews=""),   # no email -> fails
    dict(business_name="Demo Garden Centre", website="", email="info@demo-garden.example",
         category="Garden centre", phone="", address="", google_maps_url="", rating="4.2", reviews="58"),
    dict(business_name="Demo Auto Repairs", website="https://demo-auto.example", email="service@demo-auto.example",
         category="Car repair", phone="", address="", google_maps_url="", rating="", reviews=""),
    dict(business_name="Demo Yoga Loft", website="https://demo-yoga.example", email="om@demo-yoga.example",
         category="Yoga studio", phone="", address="", google_maps_url="", rating="", reviews=""),
]

_RESEARCH = """Business Summary
{name} is a fictional {cat} used for the dashboard demo.

Main Services
Not enough information.

Strengths
- Has a clear web/listing presence.

Missing Features
- No online booking widget detected.

AI/Automation Opportunities
- An AI assistant that answers common questions and books appointments outside opening hours.

Evidence
- Demo data only.
"""


class FakeSheet:
    def __init__(self):
        self.rows = [dict(l, row=i + 2, status="", completed_at="") for i, l in enumerate(_LEADS)]

    def prepare_queue(self):
        for r in self.rows:
            if not r["status"]:
                r["status"] = sm.STATUS_PENDING
        return self.counts()

    def next_pending(self):
        return next((dict(r) for r in self.rows if r["status"].lower() in ("", "pending")), None)

    def counts(self):
        out = {s: 0 for s in sm.ALL_STATUSES}
        for r in self.rows:
            if r["status"] in out:
                out[r["status"]] += 1
        return out

    def count_completed_today(self):
        return 0

    def update(self, row, **fields):
        r = next(x for x in self.rows if x["row"] == row)
        if "Status" in fields:
            r["status"] = fields["Status"]
        if "Completed At" in fields:
            r["completed_at"] = fields["Completed At"]

    def set_status(self, row, status, error=""):
        self.update(row, Status=status, Error=error)


def _nap(seconds):
    time.sleep(seconds)


def demo_deps():
    sheet = FakeSheet()

    def scrape(url):
        _nap(2.2)
        name = url.split("//")[-1].split(".")[0].replace("-", " ").title()
        profile = {"business_name": name, "business_type": "Demo", "description": "Demo website", "services": "",
                   "website": url, "email": "", "phone": "", "whatsapp": None, "address": "", "instagram": None,
                   "linkedin": None, "tech_stack": "WordPress", "pages_scraped": 4}
        return profile, {"status": "success", "pages_scraped": ["a", "b", "c", "d"], "emails": []}

    def maps(lead):
        _nap(1.8)
        return ({"business_name": lead["business_name"], "business_type": lead["category"], "website": "",
                 "email": lead["email"], "pages_scraped": 0}, "demo data")

    def research(profile):
        _nap(3.5)
        return _RESEARCH.format(name=profile["business_name"], cat=profile.get("business_type", "business"))

    def outreach(profile, research_text):
        _nap(2.8)
        name = profile["business_name"]
        return (f"A quick idea for {name}",
                f"Hi {name} team,\n\nThis is a DEMO email - nothing real was researched or sent.\n\n"
                "Would you be open to a short chat?\n\nBest,\nDemo Agent")

    def send(to, subject, body):
        _nap(1.5)
        return {"message_id": "demo", "dry_run": False}

    return SimpleNamespace(sheet=lambda: sheet, scrape=scrape, maps=maps, research=research,
                           outreach=outreach, send=send)
