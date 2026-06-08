"""Plain data objects passed between stages.

Each stage's output is the next stage's input, so these three classes are the
contract that holds the pipeline together:

    seed domain --> [Company] --> [Prospect] --> [Prospect + email] --> sent
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Optional


def normalize_domain(value: str) -> str:
    """Lowercase a domain and strip scheme / www / paths so dedup works.

    "https://www.Acme.com/about" -> "acme.com"
    """
    value = (value or "").strip().lower()
    for prefix in ("https://", "http://"):
        if value.startswith(prefix):
            value = value[len(prefix):]
    if value.startswith("www."):
        value = value[4:]
    return value.split("/")[0].strip()


@dataclass
class Company:
    """A lookalike company surfaced in stage 1 (Ocean.io)."""

    domain: str
    name: Optional[str] = None
    similarity: Optional[float] = None

    def __post_init__(self) -> None:
        self.domain = normalize_domain(self.domain)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Prospect:
    """A decision-maker. Filled in progressively across stages 2-3.

    Stage 2 (Prospeo) sets the identity + LinkedIn URL.
    Stage 3 (Eazyreach) sets ``email`` / ``email_status``.
    Stage 4 (Brevo) sets ``sent`` / ``message_id``.
    """

    company_domain: str
    first_name: str = ""
    last_name: str = ""
    job_title: str = ""
    seniority: str = ""
    linkedin_url: str = ""
    company_name: Optional[str] = None

    # populated downstream
    email: Optional[str] = None
    email_status: Optional[str] = None
    sent: bool = False
    message_id: Optional[str] = None
    error: Optional[str] = None

    def __post_init__(self) -> None:
        self.company_domain = normalize_domain(self.company_domain)

    @property
    def full_name(self) -> str:
        name = f"{self.first_name} {self.last_name}".strip()
        return name or "there"

    @property
    def dedup_key(self) -> str:
        """Identity for de-duplication: prefer email, fall back to LinkedIn."""
        return (self.email or self.linkedin_url or self.full_name).lower()

    def to_dict(self) -> dict:
        return asdict(self)
