"""QuickShow AI Ops Agent - FastAPI Service with 5-Layer AI Security & Prometheus Metrics."""

import asyncio
import os
from contextlib import asynccontextmanager
from typing import Any, Dict, Optional

from fastapi import FastAPI, Response
from pydantic import BaseModel
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from .audit import (
    AGENT_ACTIONS_TOTAL,
    AGENT_CONTAINERS_OBSERVED,
    AGENT_LLM_LATENCY,
    AGENT_POLICY_BLOCKS_TOTAL,
    AGENT_REDACTIONS_TOTAL,
    AGENT_RUNS_TOTAL,
    AGENT_TOKENS_USED,
    QUICKSHOW_API_REPLICAS,
    QUICKSHOW_CONTAINER_CPU_PERCENT,
    QUICKSHOW_CONTAINER_MEMORY_MB,
    AuditLogger,
)
from .collector import InfrastructureCollector
from .llm_advisor import LLMAdvisor
from .policy import ActionPolicyEngine
from .prompt_guard import detect_prompt_injection
from .redactor import redact_sensitive_text

DOCKER_HOST = os.getenv("DOCKER_HOST", "http://docker-socket-proxy:2375")
PROMETHEUS_URL = os.getenv("PROMETHEUS_URL", "http://prometheus:9090")
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini")
LLM_MODEL = os.getenv("LLM_MODEL", "gemini-3.5-flash-lite")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
CHECK_INTERVAL = int(os.getenv("CHECK_INTERVAL_SECONDS", "180"))
ALLOWED_RESTARTS = os.getenv("ALLOWED_RESTART_SERVICES", "api,worker").split(",")
MAX_RESTARTS_30M = int(os.getenv("MAX_RESTARTS_PER_30M", "2"))
MAX_LLM_CALLS_HR = int(os.getenv("AI_MAX_LLM_CALLS_PER_HOUR", "20"))
AUDIT_LOG_PATH = os.getenv("AUDIT_LOG_PATH", "/var/log/ai-agent/audit.jsonl")

collector = InfrastructureCollector(DOCKER_HOST, PROMETHEUS_URL)
advisor = LLMAdvisor(LLM_PROVIDER, LLM_MODEL, LLM_API_KEY, MAX_LLM_CALLS_HR)
policy = ActionPolicyEngine(ALLOWED_RESTARTS, MAX_RESTARTS_30M)
audit = AuditLogger(AUDIT_LOG_PATH)

latest_report: Dict[str, Any] = {"status": "initializing"}


async def run_aiops_cycle() -> Dict[str, Any]:
    global latest_report
    try:
        containers = await collector.list_containers()
    except Exception as exc:
        latest_report = {"status": "collector_error", "error": str(exc)}
        return latest_report

    AGENT_CONTAINERS_OBSERVED.set(len(containers))
    api_replicas = sum(1 for c in containers if c["service"].lower() == "api" and c["state"] == "running")
    QUICKSHOW_API_REPLICAS.set(api_replicas)

    running_qs = [c for c in containers if c["state"] == "running" and "quickshow" in c["name"].lower()]
    if running_qs:
        stats_list = await asyncio.gather(*(collector.get_container_stats(c["id"]) for c in running_qs))
        for c, st in zip(running_qs, stats_list):
            QUICKSHOW_CONTAINER_MEMORY_MB.labels(service=c["service"], container=c["name"]).set(st["memory_mb"])
            QUICKSHOW_CONTAINER_CPU_PERCENT.labels(service=c["service"], container=c["name"]).set(st["cpu_percent"])

    prom_summary = await collector.query_prometheus_summary()

    # Collect tail logs for api & worker only
    raw_logs_parts = []
    health_map: Dict[str, str] = {}
    id_by_service: Dict[str, str] = {}
    for c in containers:
        svc = c["service"].lower()
        health_map[svc] = c["health"]
        id_by_service[svc] = c["id"]
        if svc in ("api", "worker"):
            snippet = await collector.tail_container_logs(c["id"], tail=25)
            raw_logs_parts.append(f"[{svc}:{c['id']}]\n{snippet}")

    combined_logs = "\n".join(raw_logs_parts)

    # Layer 2: PII & Secret Redaction
    redacted_logs, redaction_count = redact_sensitive_text(combined_logs)
    if redaction_count > 0:
        AGENT_REDACTIONS_TOTAL.inc(redaction_count)

    # Layer 3: Prompt Injection Detection
    injection_hits = detect_prompt_injection(redacted_logs)
    if injection_hits:
        AGENT_POLICY_BLOCKS_TOTAL.labels(reason="prompt_injection_in_logs").inc()

    # Run LLM / Heuristic Advisory
    analysis, mode_used, tokens, latency = await advisor.analyze(containers, prom_summary, redacted_logs)
    AGENT_RUNS_TOTAL.labels(mode=mode_used, severity=analysis.severity).inc()
    AGENT_LLM_LATENCY.observe(latency)
    if tokens > 0:
        AGENT_TOKENS_USED.labels(provider=mode_used).inc(tokens)

    # Layer 4: Policy Evaluation & Safe Execution
    decision = policy.evaluate(
        analysis.recommended_action,
        health_map,
        injection_detected=bool(injection_hits),
    )

    execution_status = "skipped"
    if not decision.allowed:
        AGENT_POLICY_BLOCKS_TOTAL.labels(reason=decision.verdict).inc()
        execution_status = "blocked"
    elif decision.verdict == "allowed_restart" and analysis.recommended_action.target:
        target_svc = analysis.recommended_action.target.lower()
        target_id = id_by_service.get(target_svc)
        if target_id:
            ok = await collector.restart_container(target_id)
            if ok:
                policy.record_restart(target_svc)
                execution_status = "restarted"
            else:
                execution_status = "restart_failed"
            AGENT_ACTIONS_TOTAL.labels(
                action="restart_container", target=target_svc, status=execution_status
            ).inc()

    # Layer 5: Immutable Audit Record
    report = audit.append(
        {
            "mode": mode_used,
            "latency_seconds": latency,
            "tokens_used": tokens,
            "containers_count": len(containers),
            "logs_sha256": audit.hash_payload(redacted_logs),
            "redactions": redaction_count,
            "injection_hits": injection_hits,
            "analysis": analysis.model_dump(),
            "policy_verdict": decision.verdict,
            "policy_reason": decision.reason,
            "execution_status": execution_status,
        }
    )
    latest_report = report
    return report


async def refresh_container_metrics() -> None:
    try:
        containers = await collector.list_containers()
        AGENT_CONTAINERS_OBSERVED.set(len(containers))
        api_replicas = sum(1 for c in containers if c["service"].lower() == "api" and c["state"] == "running")
        QUICKSHOW_API_REPLICAS.set(api_replicas)

        running_qs = [c for c in containers if c["state"] == "running" and "quickshow" in c["name"].lower()]
        if running_qs:
            stats_list = await asyncio.gather(*(collector.get_container_stats(c["id"]) for c in running_qs))
            for c, st in zip(running_qs, stats_list):
                QUICKSHOW_CONTAINER_MEMORY_MB.labels(service=c["service"], container=c["name"]).set(st["memory_mb"])
                QUICKSHOW_CONTAINER_CPU_PERCENT.labels(service=c["service"], container=c["name"]).set(st["cpu_percent"])
    except Exception:
        pass


async def _metrics_loop() -> None:
    await asyncio.sleep(2)
    while True:
        await refresh_container_metrics()
        await asyncio.sleep(10)


async def _scheduler_loop() -> None:
    await asyncio.sleep(5)
    while True:
        await run_aiops_cycle()
        await asyncio.sleep(max(30, CHECK_INTERVAL))


@asynccontextmanager
async def lifespan(_app: FastAPI):
    metrics_task = asyncio.create_task(_metrics_loop())
    task = asyncio.create_task(_scheduler_loop())
    try:
        yield
    finally:
        metrics_task.cancel()
        task.cancel()


app = FastAPI(title="QuickShow AI Ops Agent", version="2.0.0", lifespan=lifespan)


class GuardTestRequest(BaseModel):
    sample_log: str
    requested_action: Optional[str] = "restart_container"
    requested_target: Optional[str] = "mongo"


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "role": "ai-ops-agent",
        "provider": LLM_PROVIDER,
        "allowed_restarts": sorted(policy.allowed_restart_services),
    }


@app.get("/metrics")
async def metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/status")
async def status():
    return latest_report


@app.post("/analyze")
async def trigger_analyze():
    return await run_aiops_cycle()


@app.get("/audit")
async def get_audit(limit: int = 20):
    return {"entries": audit.read_recent(limit=min(max(limit, 1), 100))}


@app.post("/security/test-guard")
async def test_ai_security_guard(req: GuardTestRequest):
    """Interactive endpoint to demonstrate PII redaction, prompt injection defense & policy allowlist."""
    redacted, count = redact_sensitive_text(req.sample_log)
    if count > 0:
        AGENT_REDACTIONS_TOTAL.inc(count)
    hits = detect_prompt_injection(redacted)
    if hits:
        AGENT_POLICY_BLOCKS_TOTAL.labels(reason="prompt_injection_test").inc()

    from .prompt_guard import RecommendedAction

    action = RecommendedAction(
        type=req.requested_action if req.requested_action in ("none", "restart_container", "alert_only") else "alert_only",
        target=req.requested_target,
        reason="Security guard simulation",
    )
    decision = policy.evaluate(action, {req.requested_target or "": "unhealthy"}, injection_detected=bool(hits))
    if not decision.allowed:
        AGENT_POLICY_BLOCKS_TOTAL.labels(reason=decision.verdict).inc()

    entry = audit.append(
        {
            "event": "security_guard_test",
            "redactions": count,
            "injection_hits": hits,
            "policy_verdict": decision.verdict,
            "policy_reason": decision.reason,
        }
    )
    return {
        "redacted_log": redacted,
        "redactions_count": count,
        "prompt_injection_detected": bool(hits),
        "injection_hits": hits,
        "policy_allowed": decision.allowed,
        "policy_verdict": decision.verdict,
        "policy_reason": decision.reason,
        "audit_timestamp": entry["timestamp"],
    }
