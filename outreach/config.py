"""Loads all configuration from environment variables (and a local .env file).

API keys never live in code. Endpoint base URLs are configurable too, so if a
vendor changes a path you can fix it in .env without touching Python.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

try:  # optional: load a local .env if python-dotenv is installed
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover
    pass


def _get(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


@dataclass
class Settings:
    # --- API keys --------------------------------------------------------
    ocean_api_key: str = ""
    prospeo_api_key: str = ""
    eazyreach_api_key: str = ""
    brevo_api_key: str = ""

    # --- API base URLs (override here if a vendor path changes) ----------
    ocean_base: str = "https://api.ocean.io"
    prospeo_base: str = "https://api.prospeo.io"
    eazyreach_base: str = "https://api.eazyreach.app"
    brevo_base: str = "https://api.brevo.com/v3"

    # --- Sender identity for the outreach email --------------------------
    sender_name: str = "Kriti Saraf"
    sender_email: str = ""
    reply_to: str = ""

    # --- HTTP behaviour --------------------------------------------------
    timeout: int = 30
    max_retries: int = 4

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            ocean_api_key=_get("OCEAN_API_KEY"),
            prospeo_api_key=_get("PROSPEO_API_KEY"),
            eazyreach_api_key=_get("EAZYREACH_API_KEY"),
            brevo_api_key=_get("BREVO_API_KEY"),
            ocean_base=_get("OCEAN_API_BASE", cls.ocean_base),
            prospeo_base=_get("PROSPEO_API_BASE", cls.prospeo_base),
            eazyreach_base=_get("EAZYREACH_API_BASE", cls.eazyreach_base),
            brevo_base=_get("BREVO_API_BASE", cls.brevo_base),
            sender_name=_get("SENDER_NAME", cls.sender_name),
            sender_email=_get("SENDER_EMAIL"),
            reply_to=_get("REPLY_TO"),
            timeout=int(_get("HTTP_TIMEOUT", "30") or 30),
            max_retries=int(_get("HTTP_MAX_RETRIES", "4") or 4),
        )

    def missing_keys(self, mock: bool) -> list[str]:
        """Return required settings that are absent. Empty in mock mode."""
        if mock:
            return []
        required = {
            "OCEAN_API_KEY": self.ocean_api_key,
            "PROSPEO_API_KEY": self.prospeo_api_key,
            "EAZYREACH_API_KEY": self.eazyreach_api_key,
            "BREVO_API_KEY": self.brevo_api_key,
            "SENDER_EMAIL": self.sender_email,
        }
        return [name for name, value in required.items() if not value]
