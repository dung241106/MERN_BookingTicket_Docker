"""AI Security Layer 2: PII & Secret Redaction before any data leaves to an LLM."""

import re
from typing import Tuple

REDACTION_PATTERNS = [
    # Stripe / Clerk / Webhook / Google / OpenAI keys
    (re.compile(r"\b(?:sk|pk|rk)_(?:test|live)_[A-Za-z0-9_\-]{10,}\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\bwhsec_[A-Za-z0-9_\-]{10,}\b"), "[REDACTED_WEBHOOK_SECRET]"),
    (re.compile(r"\bAIza[0-9A-Za-z\-_]{20,}\b"), "[REDACTED_GOOGLE_KEY]"),
    (re.compile(r"\bAQ\.[0-9A-Za-z\-_]{20,}\b"), "[REDACTED_VERTEX_KEY]"),
    (re.compile(r"\bsk-[A-Za-z0-9_\-]{20,}\b"), "[REDACTED_LLM_KEY]"),
    # MongoDB connection strings with credentials
    (re.compile(r"mongodb(?:\+srv)?://[^\s\"'<>]+", re.IGNORECASE), "[REDACTED_MONGO_URI]"),
    # Bearer tokens & JWTs
    (re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE), "Bearer [REDACTED_TOKEN]"),
    (re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\b"), "[REDACTED_JWT]"),
    # Generic password / secret key=value assignments
    (re.compile(r"(?i)(password|passwd|secret|smtp_pass|api_key|token)\s*[:=]\s*[^\s,;\"']+"), r"\1=[REDACTED]"),
    # Email addresses (PII)
    (re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"), "[REDACTED_EMAIL]"),
]


def redact_sensitive_text(text: str) -> Tuple[str, int]:
    """Return (redacted_text, total_redactions_count)."""
    if not text:
        return "", 0
    total = 0
    cleaned = text
    for pattern, replacement in REDACTION_PATTERNS:
        cleaned, count = pattern.subn(replacement, cleaned)
        total += count
    return cleaned, total
