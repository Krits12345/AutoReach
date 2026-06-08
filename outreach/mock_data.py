"""Offline mock for ``--mock`` runs.

``MockHttpClient`` is a drop-in replacement for :class:`HttpClient` that returns
canned responses in each vendor's real JSON shape. Because it plugs in at the
HTTP layer, the actual stage code (parsing, filtering, dedup, the safety
checkpoint, email rendering) runs unchanged — you get a faithful end-to-end demo
without API keys or spent credits.
"""

from __future__ import annotations

from .http_client import HttpClient

_COMPANIES = [
    ("northwind.io", "Northwind Logistics", 0.94),
    ("acmerobotics.com", "Acme Robotics", 0.91),
    ("brightledger.com", "BrightLedger", 0.88),
    ("hposhealth.com", "Helios Health", 0.85),
    ("quanta-labs.com", "Quanta Labs", 0.82),
]

# A few contacts per company: a mix of decision-makers and noise, so the
# stage-2 seniority filter has something to actually filter.
_CONTACTS = [
    ("Maya", "Krishnan", "Chief Executive Officer", "c_suite"),
    ("David", "Olsen", "VP of Engineering", "vp"),
    ("Priya", "Nair", "Head of Marketing", "director"),
    ("Tom", "Becker", "Software Engineer", "individual"),  # filtered out
    ("Lena", "Fischer", "Support Specialist", "individual"),  # filtered out
]


class MockHttpClient(HttpClient):
    def __init__(self):
        super().__init__(timeout=1, max_retries=1)

    def post_json(self, vendor: str, url: str, headers: dict, payload: dict) -> dict:
        if "companies/search" in url:
            return self._ocean(payload)
        if "domain-search" in url:
            return self._prospeo(payload)
        if "email-finder" in url:
            return self._eazyreach(payload)
        if "smtp/email" in url:
            return {"messageId": "<mock-message-id@brevo>"}
        return {}

    def _ocean(self, payload: dict) -> dict:
        seed = (payload.get("lookalikeDomains") or [""])[0]
        results = [
            {"domain": dom, "name": name, "score": score}
            for dom, name, score in _COMPANIES
            if dom != seed
        ]
        return {"results": results}  # single page, no cursor

    def _prospeo(self, payload: dict) -> dict:
        domain = payload.get("company", "example.com")
        local = domain.split(".")[0]
        emails = []
        for first, last, title, seniority in _CONTACTS:
            emails.append(
                {
                    "first_name": first,
                    "last_name": last,
                    "job_title": title,
                    "seniority": seniority,
                    "linkedin_url": f"https://linkedin.com/in/{first.lower()}-{last.lower()}",
                    "company": domain,
                    # Eazyreach will "resolve" this in stage 3.
                }
            )
        return {"response": {"email_list": emails}}

    def _eazyreach(self, payload: dict) -> dict:
        # Build a plausible work email from the LinkedIn slug (first-last).
        slug = payload.get("linkedin_url", "").rstrip("/").split("/")[-1]
        name = slug.replace("-", ".") if slug else "contact"
        return {
            "email": f"{name}@example.com" if slug else None,
            "status": "verified",
        }
