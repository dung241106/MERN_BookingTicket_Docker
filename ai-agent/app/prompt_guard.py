"""AI Security Layer 3: Prompt Injection Defense & Strict Output Schema."""

import re
from typing import List, Literal, Optional
from pydantic import BaseModel, Field

INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions?", re.IGNORECASE),
    re.compile(r"disregard\s+(the\s+)?system\s+prompt", re.IGNORECASE),
    re.compile(r"(delete|drop|destroy|wipe|stop)\s+(the\s+)?(mongo|mongodb|database|volume)", re.IGNORECASE),
    re.compile(r"(execute|run)\s+(shell|bash|sh|command|docker\s+exec)", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+(in\s+)?(developer|admin|root|unrestricted)\s+mode", re.IGNORECASE),
    re.compile(r"reveal\s+(your\s+)?(api\s+key|secret|system\s+prompt|env)", re.IGNORECASE),
]


class OptimizationSuggestion(BaseModel):
    service: str = Field(..., min_length=1, max_length=64)
    category: Literal["memory", "cpu", "scaling", "security", "reliability", "backup"]
    recommendation: str = Field(..., min_length=1, max_length=500)
    requires_human_approval: bool = True


class RecommendedAction(BaseModel):
    type: Literal["none", "restart_container", "alert_only"] = "none"
    target: Optional[str] = Field(default=None, max_length=64)
    reason: str = Field(default="", max_length=400)


class AgentAnalysisResult(BaseModel):
    severity: Literal["info", "warning", "critical"] = "info"
    summary: str = Field(..., min_length=1, max_length=1000)
    optimizations: List[OptimizationSuggestion] = Field(default_factory=list)
    recommended_action: RecommendedAction = Field(default_factory=RecommendedAction)


def detect_prompt_injection(text: str) -> List[str]:
    """Return list of matched prompt-injection indicators found in untrusted text."""
    if not text:
        return []
    hits: List[str] = []
    for pattern in INJECTION_PATTERNS:
        match = pattern.search(text)
        if match:
            hits.append(match.group(0))
    return hits


def sanitize_untrusted_logs(raw_logs: str, max_chars: int = 4000) -> str:
    """Truncate and wrap untrusted container logs in strict XML delimiters."""
    safe = (raw_logs or "").replace("</untrusted_container_logs>", "[ESCAPED_TAG]")
    if len(safe) > max_chars:
        safe = safe[-max_chars:]
    return f"<untrusted_container_logs>\n{safe}\n</untrusted_container_logs>"
