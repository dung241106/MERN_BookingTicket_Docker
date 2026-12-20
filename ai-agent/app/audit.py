"""AI Security Layer 5: Immutable JSONL Audit Logging & Prometheus Telemetry."""

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from prometheus_client import Counter, Gauge, Histogram

AGENT_RUNS_TOTAL = Counter(
    "ai_agent_runs_total",
    "Total number of AIOps analysis cycles",
    ["mode", "severity"],
)
AGENT_LLM_LATENCY = Histogram(
    "ai_agent_llm_latency_seconds",
    "Latency of AI Agent analysis cycles in seconds",
)
AGENT_TOKENS_USED = Counter(
    "ai_agent_tokens_used_total",
    "Total LLM tokens consumed by the AI Ops Agent",
    ["provider"],
)
AGENT_REDACTIONS_TOTAL = Counter(
    "ai_agent_redactions_total",
    "Total PII/secret redactions performed before sending logs to LLM",
)
AGENT_POLICY_BLOCKS_TOTAL = Counter(
    "ai_agent_policy_blocks_total",
    "Total AI actions or inputs blocked by AI Security policy",
    ["reason"],
)
AGENT_ACTIONS_TOTAL = Counter(
    "ai_agent_actions_total",
    "Total operational actions executed by AI Agent",
    ["action", "target", "status"],
)
AGENT_CONTAINERS_OBSERVED = Gauge(
    "ai_agent_containers_observed",
    "Number of Docker containers currently observed by the AI Agent",
)
QUICKSHOW_API_REPLICAS = Gauge(
    "quickshow_api_replicas",
    "Number of currently running QuickShow API replicas",
)
QUICKSHOW_CONTAINER_MEMORY_MB = Gauge(
    "quickshow_container_memory_mb",
    "Live container memory usage in MB collected via docker-socket-proxy",
    ["service", "container"],
)
QUICKSHOW_CONTAINER_CPU_PERCENT = Gauge(
    "quickshow_container_cpu_percent",
    "Live container CPU usage percentage collected via docker-socket-proxy",
    ["service", "container"],
)


class AuditLogger:
    def __init__(self, log_path: str) -> None:
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def hash_payload(text: str) -> str:
        return hashlib.sha256((text or "").encode("utf-8")).hexdigest()[:16]

    def append(self, event: Dict[str, Any]) -> Dict[str, Any]:
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **event,
        }
        with self.log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        return record

    def read_recent(self, limit: int = 20) -> List[Dict[str, Any]]:
        if not self.log_path.exists():
            return []
        lines = self.log_path.read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines[-limit:] if line.strip()]
