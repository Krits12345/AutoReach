"""Stage 2 - Prospeo: company domain -> decision-makers + LinkedIn URLs.

Docs: https://prospeo.io/api/domain-search
    POST https://api.prospeo.io/domain-search
    Header: X-KEY: <api_key>
    Body:   {"company": "acme.com", "limit": 10}

We only keep C-suite / VP / director-level contacts — the people worth a cold
email — by checking the seniority field and falling back to job-title keywords.
"""

from __future__ import annotations

from ..config import Settings
from ..http_client import HttpClient
from ..models import Prospect
from ..normalize import coalesce_dict, first_list, pick

# Titles/seniorities that count as decision-makers.
DECISION_MAKER_TERMS = (
    "chief", "ceo", "cto", "cfo", "coo", "cmo", "cro", "founder", "owner",
    "president", "vp", "vice president", "head of", "director", "partner",
)


class ProspeoStage:
    name = "Prospeo"

    def __init__(self, settings: Settings, http: HttpClient):
        self.settings = settings
        self.http = http

    def find_decision_makers(
        self, company_domain: str, limit: int = 5
    ) -> list[Prospect]:
        """Return decision-maker prospects for one company domain."""
        url = f"{self.settings.prospeo_base}/domain-search"
        headers = {
            "X-KEY": self.settings.prospeo_api_key,
            "Content-Type": "application/json",
        }
        # Ask for more than we need, then filter down to decision-makers.
        payload = {"company": company_domain, "limit": max(limit * 3, 10)}

        body = self.http.post_json(self.name, url, headers, payload)
        response = coalesce_dict(body, "response", "data")
        rows = first_list(response, "email_list", "emails", "contacts", "results")

        prospects = [self._parse(row, company_domain) for row in rows]
        decision_makers = [p for p in prospects if p and self._is_decision_maker(p)]
        return decision_makers[:limit]

    @staticmethod
    def _parse(row: dict, company_domain: str) -> Prospect | None:
        if not isinstance(row, dict):
            return None
        return Prospect(
            company_domain=company_domain,
            first_name=pick(row, "first_name", "firstName", default=""),
            last_name=pick(row, "last_name", "lastName", default=""),
            job_title=pick(row, "job_title", "position", "title", default=""),
            seniority=pick(row, "seniority", "seniority_level", default=""),
            linkedin_url=pick(row, "linkedin_url", "linkedin", "linkedinUrl", default=""),
            company_name=pick(row, "company", "company_name", "organization"),
            # Prospeo's domain-search sometimes already returns the email.
            email=pick(row, "email", "work_email"),
        )

    @staticmethod
    def _is_decision_maker(prospect: Prospect) -> bool:
        haystack = f"{prospect.seniority} {prospect.job_title}".lower()
        return any(term in haystack for term in DECISION_MAKER_TERMS)
