"""A small, shared HTTP client.

Every external call in the pipeline goes through here so that retries, rate-limit
handling, timeouts and error reporting are written once and behave identically for
all four vendors.
"""

from __future__ import annotations

import time
from typing import Any, Optional

import requests


class ApiError(RuntimeError):
    """Raised when a request fails after exhausting retries."""

    def __init__(self, vendor: str, message: str, status: Optional[int] = None):
        self.vendor = vendor
        self.status = status
        super().__init__(f"[{vendor}] {message}")


class HttpClient:
    """Thin wrapper over requests.Session with backoff on 429 / 5xx."""

    # status codes worth retrying — transient by nature
    RETRYABLE = {429, 500, 502, 503, 504}

    def __init__(self, timeout: int = 30, max_retries: int = 4):
        self.timeout = timeout
        self.max_retries = max_retries
        self.session = requests.Session()

    def post_json(
        self, vendor: str, url: str, headers: dict, payload: dict
    ) -> dict:
        """POST JSON, retrying transient failures with exponential backoff.

        Honours a ``Retry-After`` header when the server sends one (common on 429).
        Returns the decoded JSON body. Raises :class:`ApiError` on give-up.
        """
        last_error = "unknown error"

        for attempt in range(1, self.max_retries + 1):
            try:
                resp = self.session.post(
                    url, json=payload, headers=headers, timeout=self.timeout
                )
            except requests.RequestException as exc:  # network/DNS/timeout
                last_error = str(exc)
            else:
                if resp.status_code < 400:
                    return self._decode(vendor, resp)

                if resp.status_code not in self.RETRYABLE:
                    # client error (bad key, 404, validation) — retrying won't help
                    raise ApiError(
                        vendor,
                        f"HTTP {resp.status_code}: {resp.text[:300]}",
                        resp.status_code,
                    )
                last_error = f"HTTP {resp.status_code}: {resp.text[:200]}"

            if attempt < self.max_retries:
                time.sleep(self._backoff(attempt, locals().get("resp")))

        raise ApiError(vendor, f"gave up after {self.max_retries} tries: {last_error}")

    def _backoff(self, attempt: int, resp) -> float:
        """Seconds to wait before the next attempt."""
        if resp is not None:
            retry_after = resp.headers.get("Retry-After")
            if retry_after and retry_after.isdigit():
                return float(retry_after)
        return min(2 ** attempt, 30)  # 2, 4, 8, 16 ... capped

    @staticmethod
    def _decode(vendor: str, resp: requests.Response) -> dict:
        if not resp.text:
            return {}
        try:
            return resp.json()
        except ValueError as exc:
            raise ApiError(vendor, f"invalid JSON response: {exc}") from exc
