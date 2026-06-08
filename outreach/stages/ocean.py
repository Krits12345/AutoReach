"""Stage 1 - Ocean.io: expand one seed domain into lookalike companies.

Docs: https://docs.ocean.io/operation/operation-searchcompanies
The lookalike search ranks companies by a similarity score (0-1, default
threshold 0.79) and paginates with a ``searchAfter`` cursor.
"""

from __future__ import annotations

from ..config import Settings
from ..http_client import HttpClient
from ..models import Company, normalize_domain
from ..normalize import first_list, pick

# Path is kept here (not in .env) because it is part of this adapter's contract.
SEARCH_PATH = "/v3/companies/search"


class OceanStage:
    name = "Ocean.io"

    def __init__(self, settings: Settings, http: HttpClient):
        self.settings = settings
        self.http = http

    def find_lookalikes(
        self, seed_domain: str, limit: int = 20, min_score: float = 0.79
    ) -> list[Company]:
        """Return up to ``limit`` companies similar to ``seed_domain``."""
        url = f"{self.settings.ocean_base}{SEARCH_PATH}"
        headers = {
            "Authorization": f"Bearer {self.settings.ocean_api_key}",
            "Content-Type": "application/json",
        }

        companies: dict[str, Company] = {}
        cursor = None

        # Page until we hit the limit or the API stops returning results.
        while len(companies) < limit:
            payload = {
                "lookalikeDomains": [seed_domain],
                "minScore": min_score,
                "limit": min(50, limit - len(companies)),
            }
            if cursor:
                payload["searchAfter"] = cursor

            body = self.http.post_json(self.name, url, headers, payload)
            rows = first_list(body, "results", "companies", "data")
            if not rows:
                break

            for row in rows:
                company = self._parse(row)
                if company and company.domain and company.domain != seed_domain:
                    companies[company.domain] = company  # dict dedups by domain

            cursor = pick(body, "searchAfter", "nextCursor", "next")
            if not cursor:
                break

        return list(companies.values())[:limit]

    @staticmethod
    def _parse(row: dict) -> Company | None:
        domain = pick(row, "domain", "website", "primaryDomain", "url")
        if not domain:
            return None
        return Company(
            domain=normalize_domain(str(domain)),
            name=pick(row, "name", "companyName", "legalName"),
            similarity=pick(row, "score", "similarity", "matchScore"),
        )
