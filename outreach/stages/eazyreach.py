"""Stage 3 - Eazyreach: LinkedIn profile URL -> verified work email.

Eazyreach has no public API reference, so the request shape below reflects the
common LinkedIn-email-finder contract and is intentionally easy to adjust:
the base URL lives in .env (EAZYREACH_API_BASE) and the path is a single
constant. Confirm both against your account dashboard before the live run.

We mutate the Prospect in place, setting ``email`` and ``email_status`` so a
failed lookup degrades to "no email" rather than crashing the run.
"""

from __future__ import annotations

from ..config import Settings
from ..http_client import ApiError, HttpClient
from ..models import Prospect
from ..normalize import coalesce_dict, pick

FINDER_PATH = "/api/v1/email-finder"


class EazyreachStage:
    name = "Eazyreach"

    def __init__(self, settings: Settings, http: HttpClient):
        self.settings = settings
        self.http = http

    def resolve_email(self, prospect: Prospect) -> Prospect:
        """Resolve and attach a work email. Never raises — records failures."""
        if prospect.email:  # already known from an earlier stage
            prospect.email_status = prospect.email_status or "known"
            return prospect

        if not prospect.linkedin_url:
            prospect.email_status = "no_linkedin_url"
            return prospect

        url = f"{self.settings.eazyreach_base}{FINDER_PATH}"
        headers = {
            "Authorization": f"Bearer {self.settings.eazyreach_api_key}",
            "Content-Type": "application/json",
        }
        payload = {"linkedin_url": prospect.linkedin_url}

        try:
            body = self.http.post_json(self.name, url, headers, payload)
        except ApiError as exc:
            prospect.email_status = "lookup_failed"
            prospect.error = str(exc)
            return prospect

        data = coalesce_dict(body, "response", "data", "result")
        prospect.email = pick(data, "email", "work_email", "emailAddress")
        prospect.email_status = pick(
            data, "status", "verification_status",
            default="found" if prospect.email else "not_found",
        )
        return prospect
