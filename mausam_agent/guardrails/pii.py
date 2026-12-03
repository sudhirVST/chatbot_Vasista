"""PII detection and masking utilities."""

from __future__ import annotations

import re

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?:\+91[\-\s]?)?\b[6-9]\d{9}\b")
_AADHAAR_RE = re.compile(r"\b\d{4}[\s\-]?\d{4}[\s\-]?\d{4}\b")


def mask_pii(text: str) -> tuple[str, list[str]]:
    """Mask emails, Indian phone numbers, and Aadhaar-like 12-digit numbers."""
    found: list[str] = []
    masked = text

    if _EMAIL_RE.search(masked):
        found.append("email")
        masked = _EMAIL_RE.sub("[REDACTED_EMAIL]", masked)

    if _AADHAAR_RE.search(masked):
        found.append("aadhaar_like")
        masked = _AADHAAR_RE.sub("[REDACTED_ID]", masked)

    if _PHONE_RE.search(masked):
        found.append("phone")
        masked = _PHONE_RE.sub("[REDACTED_PHONE]", masked)

    return masked, found
