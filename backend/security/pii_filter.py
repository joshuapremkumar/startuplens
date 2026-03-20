"""
StartupLens — PII Detection Filter (RISK-05).

Detects and redacts PII before report finalization.
Covers: email addresses, phone numbers, SSNs, street addresses.
Uses regex-based detection (lightweight; no external dependency for Phase 1).
"""

import re
from dataclasses import dataclass, field


@dataclass
class PIIFilterResult:
    content: str
    pii_detected: bool
    pii_types: list[str] = field(default_factory=list)


# PII regex patterns
_PII_PATTERNS: dict[str, re.Pattern] = {
    "email": re.compile(
        r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Z|a-z]{2,}\b"
    ),
    "phone_us": re.compile(
        r"\b(\+?1[\s\-.]?)?\(?\d{3}\)?[\s\-.]?\d{3}[\s\-.]?\d{4}\b"
    ),
    "ssn": re.compile(
        r"\b(?!000|666|9\d{2})\d{3}[\s\-](?!00)\d{2}[\s\-](?!0000)\d{4}\b"
    ),
    "credit_card": re.compile(
        r"\b(?:4[0-9]{12}(?:[0-9]{3})?|5[1-5][0-9]{14}|3[47][0-9]{13})\b"
    ),
    "street_address": re.compile(
        r"\b\d{1,5}\s+(?:[A-Z][a-z]+\s+){1,3}(?:St|Ave|Blvd|Dr|Rd|Ln|Ct|Pl|Way)\b",
        re.I,
    ),
}

# Replacement tokens per PII type
_REDACTION_TOKENS = {
    "email": "[EMAIL REDACTED]",
    "phone_us": "[PHONE REDACTED]",
    "ssn": "[SSN REDACTED]",
    "credit_card": "[CARD REDACTED]",
    "street_address": "[ADDRESS REDACTED]",
}


def filter_pii(content: str) -> PIIFilterResult:
    """
    Scan content for PII and redact it.

    Returns PIIFilterResult with cleaned content and audit metadata.
    This runs as a mandatory gate before Citation Agent — RISK-05 compliance.
    """
    if not content:
        return PIIFilterResult(content="", pii_detected=False)

    result_content = content
    pii_types_found: list[str] = []

    for pii_type, pattern in _PII_PATTERNS.items():
        if pattern.search(result_content):
            result_content = pattern.sub(_REDACTION_TOKENS[pii_type], result_content)
            pii_types_found.append(pii_type)

    return PIIFilterResult(
        content=result_content,
        pii_detected=bool(pii_types_found),
        pii_types=pii_types_found,
    )
