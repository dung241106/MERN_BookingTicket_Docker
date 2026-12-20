"""AI Security Layer 4: Allowlist, Circuit Breaker & Human-in-the-Loop Policy Engine."""

import time
from collections import deque
from dataclasses import dataclass
from typing import Deque, Dict, Iterable, Set

from .prompt_guard import RecommendedAction


@dataclass
class PolicyDecision:
    allowed: bool
    verdict: str
    reason: str


class ActionPolicyEngine:
    """Enforces strict operational boundaries on AI-recommended actions."""

    FORBIDDEN_SERVICES: Set[str] = {
        "mongo",
        "backup-scheduler",
        "docker-socket-proxy",
        "ai-ops-agent",
        "prometheus",
        "grafana",
        "cadvisor",
    }

    def __init__(
        self,
        allowed_restart_services: Iterable[str],
        max_restarts_per_30m: int = 2,
    ) -> None:
        self.allowed_restart_services: Set[str] = {
            s.strip().lower() for s in allowed_restart_services if s.strip()
        } - self.FORBIDDEN_SERVICES
        self.max_restarts_per_30m = max(1, int(max_restarts_per_30m))
        self._restart_history: Dict[str, Deque[float]] = {}

    def _prune_window(self, service: str, now: float) -> Deque[float]:
        history = self._restart_history.setdefault(service, deque())
        cutoff = now - 1800.0
        while history and history[0] < cutoff:
            history.popleft()
        return history

    def evaluate(
        self,
        action: RecommendedAction,
        container_health_map: Dict[str, str],
        injection_detected: bool = False,
    ) -> PolicyDecision:
        if action.type in ("none", "alert_only"):
            return PolicyDecision(allowed=True, verdict="noop", reason="Advisory only; no mutation requested.")

        if injection_detected:
            return PolicyDecision(
                allowed=False,
                verdict="blocked_prompt_injection",
                reason="Blocked automated action because prompt injection indicators were detected in logs.",
            )

        if action.type != "restart_container":
            return PolicyDecision(
                allowed=False,
                verdict="blocked_unsupported_action",
                reason=f"Action type '{action.type}' requires Human-in-the-Loop approval.",
            )

        target = (action.target or "").strip().lower()
        if not target or target in self.FORBIDDEN_SERVICES:
            return PolicyDecision(
                allowed=False,
                verdict="blocked_forbidden_target",
                reason=f"Target '{target}' is protected and cannot be modified by AI Agent.",
            )

        if target not in self.allowed_restart_services:
            return PolicyDecision(
                allowed=False,
                verdict="blocked_not_in_allowlist",
                reason=f"Target '{target}' is not in ALLOWED_RESTART_SERVICES ({sorted(self.allowed_restart_services)}).",
            )

        health = (container_health_map.get(target) or "unknown").lower()
        if health not in ("unhealthy", "exited", "dead"):
            return PolicyDecision(
                allowed=False,
                verdict="blocked_container_healthy",
                reason=f"Refusing to restart '{target}' because current status is '{health}'.",
            )

        now = time.time()
        history = self._prune_window(target, now)
        if len(history) >= self.max_restarts_per_30m:
            return PolicyDecision(
                allowed=False,
                verdict="blocked_circuit_breaker",
                reason=f"Circuit breaker tripped for '{target}' ({len(history)}/{self.max_restarts_per_30m} restarts in 30m).",
            )

        return PolicyDecision(
            allowed=True,
            verdict="allowed_restart",
            reason=f"Allowed safe auto-restart for unhealthy allowlisted service '{target}'.",
        )

    def record_restart(self, service: str) -> None:
        now = time.time()
        history = self._prune_window(service.strip().lower(), now)
        history.append(now)
