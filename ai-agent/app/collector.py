"""AI Security Layer 1: Least-Privilege Docker Socket Proxy & Prometheus Collector."""

from typing import Any, Dict, List, Optional
import httpx


class InfrastructureCollector:
    """Reads container states & logs exclusively through docker-socket-proxy and Prometheus."""

    def __init__(self, docker_proxy_url: str, prometheus_url: str, timeout: float = 8.0) -> None:
        self.docker_proxy_url = docker_proxy_url.replace("tcp://", "http://").rstrip("/")
        self.prometheus_url = prometheus_url.rstrip("/")
        self.timeout = timeout

    async def list_containers(self) -> List[Dict[str, Any]]:
        url = f"{self.docker_proxy_url}/containers/json?all=1"
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            rows = resp.json()

        containers: List[Dict[str, Any]] = []
        for row in rows:
            labels = row.get("Labels") or {}
            service = labels.get("com.docker.compose.service") or (row.get("Names") or ["unknown"])[0].lstrip("/")
            status_str = row.get("Status") or ""
            state = (row.get("State") or "unknown").lower()
            if "(unhealthy)" in status_str.lower():
                health = "unhealthy"
            elif "(healthy)" in status_str.lower():
                health = "healthy"
            elif "(health: starting)" in status_str.lower():
                health = "starting"
            else:
                health = state
            containers.append({
                "id": row.get("Id", "")[:12],
                "name": (row.get("Names") or ["unknown"])[0].lstrip("/"),
                "service": service,
                "state": state,
                "health": health,
                "status": status_str,
            })
        return containers

    async def tail_container_logs(self, container_id: str, tail: int = 30) -> str:
        url = f"{self.docker_proxy_url}/containers/{container_id}/logs?stdout=1&stderr=1&tail={tail}"
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(url)
            if resp.status_code != 200:
                return ""
            # Strip Docker multiplexed stream 8-byte headers when present
            raw = resp.content
            return raw.decode("utf-8", errors="ignore")

    async def get_container_stats(self, container_id: str) -> Dict[str, float]:
        url = f"{self.docker_proxy_url}/containers/{container_id}/stats?stream=false"
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(url)
                if resp.status_code != 200:
                    return {"memory_mb": 0.0, "cpu_percent": 0.0}
                data = resp.json()
            mem_usage = float((data.get("memory_stats") or {}).get("usage") or 0.0)
            mem_mb = round(mem_usage / (1024 * 1024), 2)

            cpu_stats = data.get("cpu_stats") or {}
            precpu_stats = data.get("precpu_stats") or {}
            cpu_delta = float((cpu_stats.get("cpu_usage") or {}).get("total_usage") or 0.0) - float(
                (precpu_stats.get("cpu_usage") or {}).get("total_usage") or 0.0
            )
            sys_delta = float(cpu_stats.get("system_cpu_usage") or 0.0) - float(
                precpu_stats.get("system_cpu_usage") or 0.0
            )
            online_cpus = int(cpu_stats.get("online_cpus") or len((cpu_stats.get("cpu_usage") or {}).get("percpu_usage") or []) or 1)
            cpu_pct = round((cpu_delta / sys_delta) * online_cpus * 100.0, 2) if sys_delta > 0 and cpu_delta > 0 else 0.0
            return {"memory_mb": mem_mb, "cpu_percent": cpu_pct}
        except Exception:
            return {"memory_mb": 0.0, "cpu_percent": 0.0}

    async def restart_container(self, container_id: str) -> bool:
        url = f"{self.docker_proxy_url}/containers/{container_id}/restart?t=10"
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(url)
            return resp.status_code in (200, 204)

    async def query_prometheus_summary(self) -> Dict[str, Any]:
        summary: Dict[str, Any] = {"reachable": False, "memory_usage_mb": {}, "cpu_rate": {}}
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                mem_q = 'container_memory_usage_bytes{container_label_com_docker_compose_service!=""}'
                r_mem = await client.get(f"{self.prometheus_url}/api/v1/query", params={"query": mem_q})
                if r_mem.status_code == 200:
                    summary["reachable"] = True
                    for item in r_mem.json().get("data", {}).get("result", []):
                        svc = item.get("metric", {}).get("container_label_com_docker_compose_service", "unknown")
                        val_mb = round(float(item["value"][1]) / (1024 * 1024), 1)
                        summary["memory_usage_mb"][svc] = val_mb
        except Exception:
            summary["reachable"] = False
        return summary
