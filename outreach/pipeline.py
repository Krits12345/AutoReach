"""Orchestrates the four stages into one hands-off run.

The run is split into two phases on purpose:

    gather()  -> stages 1-3, read-only (find companies, people, emails)
    send()    -> stage 4, the only step that touches the outside world

The CLI inserts the mandatory safety checkpoint between them, so we always know
exactly who will be emailed before a single message fires.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from .config import Settings
from .http_client import ApiError, HttpClient
from .models import Company, Prospect
from . import email_copy
from .stages.brevo import BrevoStage
from .stages.eazyreach import EazyreachStage
from .stages.ocean import OceanStage
from .stages.prospeo import ProspeoStage

Reporter = Callable[[str], None]


@dataclass
class GatherResult:
    companies: list[Company] = field(default_factory=list)
    prospects: list[Prospect] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def emailable(self) -> list[Prospect]:
        return [p for p in self.prospects if p.email]


class OutreachPipeline:
    def __init__(self, settings: Settings, http: HttpClient, reporter: Reporter = print):
        self.settings = settings
        self.report = reporter
        self.ocean = OceanStage(settings, http)
        self.prospeo = ProspeoStage(settings, http)
        self.eazyreach = EazyreachStage(settings, http)
        self.brevo = BrevoStage(settings, http)

    # ------------------------------------------------------------------ #
    # Phase 1: gather (read-only)                                        #
    # ------------------------------------------------------------------ #
    def gather(
        self, seed_domain: str, max_companies: int = 10, per_company: int = 3
    ) -> GatherResult:
        result = GatherResult()

        # Stage 1 — lookalike companies
        self.report(f"[1/4] Ocean.io — finding companies like {seed_domain}")
        try:
            result.companies = self.ocean.find_lookalikes(seed_domain, max_companies)
        except ApiError as exc:
            result.errors.append(str(exc))
            self.report(f"      ! {exc}")
            return result
        self.report(f"      found {len(result.companies)} lookalike companies")

        # Stage 2 — decision-makers per company (one failure ≠ dead run)
        self.report(f"[2/4] Prospeo — finding decision-makers")
        seen: set[str] = set()
        for company in result.companies:
            try:
                people = self.prospeo.find_decision_makers(company.domain, per_company)
            except ApiError as exc:
                result.errors.append(f"{company.domain}: {exc}")
                continue
            for person in people:
                person.company_name = person.company_name or company.name
                if person.dedup_key not in seen:  # de-duplicate across companies
                    seen.add(person.dedup_key)
                    result.prospects.append(person)
        self.report(f"      found {len(result.prospects)} unique decision-makers")

        # Stage 3 — resolve verified work emails
        self.report(f"[3/4] Eazyreach — resolving work emails")
        for person in result.prospects:
            self.eazyreach.resolve_email(person)  # never raises; records status
        self.report(f"      resolved {len(result.emailable)} verified emails")

        return result

    # ------------------------------------------------------------------ #
    # Phase 2: send (the only outward-facing step)                        #
    # ------------------------------------------------------------------ #
    def send(
        self, prospects: list[Prospect], seed_domain: str, sandbox: bool = False
    ) -> list[Prospect]:
        self.report(f"[4/4] Brevo — sending {len(prospects)} emails"
                    + (" (sandbox)" if sandbox else ""))
        for person in prospects:
            subject, html, text = email_copy.render(
                person, seed_domain, self.settings.sender_name
            )
            self.brevo.send(person, subject, html, text, sandbox=sandbox)
        sent = sum(1 for p in prospects if p.sent)
        self.report(f"      sent {sent}/{len(prospects)} emails")
        return prospects
