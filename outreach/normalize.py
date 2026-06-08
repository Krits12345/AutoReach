"""Tiny helpers for reading vendor responses defensively.

Real-world APIs spell the same concept differently ("linkedin" vs
"linkedin_url", "domain" vs "website") and occasionally wrap lists under
different keys. These helpers let each stage accept whichever shape arrives
instead of crashing on a missing key.
"""

from __future__ import annotations

from typing import Any, Iterable


def pick(data: dict, *keys: str, default: Any = None) -> Any:
    """Return the first present, non-empty value among ``keys``."""
    for key in keys:
        value = data.get(key)
        if value not in (None, "", [], {}):
            return value
    return default


def first_list(data: dict, *keys: str) -> list:
    """Return the first key that holds a list (else an empty list)."""
    for key in keys:
        value = data.get(key)
        if isinstance(value, list):
            return value
    return []


def coalesce_dict(data: dict, *keys: str) -> dict:
    """Return the first key that holds a dict (else ``data`` itself)."""
    for key in keys:
        value = data.get(key)
        if isinstance(value, dict):
            return value
    return data
