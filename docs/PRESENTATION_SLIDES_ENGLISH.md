# ENGLISH PRESENTATION SLIDE DECK (16 SLIDES – 3 MEMBERS)

> **Usage:** Copy each slide directly into PowerPoint, Google Slides, or Canva.  
> **Division:** Member 1 (Slides 1–5) · Member 2 (Slides 6–10) · Member 3 (Slides 11–16).

---

## SLIDE 1 – Title Slide *(Member 1)*
**Title:** Deploy & Configure Docker Container Platform for QuickShow (MERN Movie Ticket Booking)  
**Subtitle:** Containerization, Security Hardening, Horizontal Scaling, Automated Packaging & AIOps on Ubuntu Linux  
**Course:** Linux & Open Source Software  
**Team Members:** Member 1 · Member 2 · Member 3  
**Environment:** Ubuntu Desktop (Oracle VirtualBox) · Docker Engine & Docker Compose v2

---

## SLIDE 2 – Project Overview & Objectives *(Member 1)*
- **Target Application:** QuickShow – Full-stack MERN Movie Ticket Booking platform (React/Vite, Express, MongoDB, Clerk, Stripe, TMDB, Inngest, Brevo SMTP).
- **Goal:** Transform the app into a **production-ready, secure, scalable, and AI-monitored Docker platform** on Ubuntu Linux.
- **Key Upgrades Achieved:**
  - Dedicated `worker` container for third-party & background tasks.
  - Stateless `api` horizontal scaling (`--scale api=2`) behind Nginx Load Balancer.
  - Automated scheduled MongoDB backup & one-command release packaging.
  - Real-time Prometheus/Grafana monitoring + Source-code security scanning.
  - Gemini-powered **AI Ops Agent** protected by **5 Layers of AI Security**.

---

## SLIDE 3 – System Architecture (12 Containers, 3 Networks, 5 Volumes) *(Member 1)*
- **Visual:** Insert Mermaid/Architecture Diagram (`web` → `api-1`/`api-2` & `worker` → `mongo:8.0` + `backup-scheduler` + `inngest` + Monitoring & AIOps stack).
- **Network Segmentation:**
  - `frontend_net`: `web` ↔ `api` & `worker` (only port `8080` published).
  - `backend_net` (`internal: true`): isolates `mongo:8.0` from Internet & `web`.
  - `ops_net`: Prometheus (`:9090`), Grafana (`:3001`), cAdvisor, `ai-ops-agent` (`:8090`), `docker-socket-proxy`.
- **Modular Profiles:** `--profile monitoring`, `--profile aiops`, `--profile tunnel`.

---

## SLIDE 4 – Container Hardening & Source-Code Security Monitoring *(Member 1)*
- **Container Hardening (`compose.yaml`):**
  - Non-root users across all custom images (`node`, `nginx`, `mongodb`, `agent`).
  - `cap_drop: [ALL]` + `security_opt: [no-new-privileges:true]`.
  - Strict `mem_limit`, `cpus`, `pids_limit`, and `json-file` log rotation.
- **Automated Source & Supply-Chain Security (`scripts/security-scan.sh` + GitHub Actions):**
  - **Gitleaks:** Scans Git commits for leaked secrets (`.env` excluded via `.gitignore`).
  - **Hadolint:** Lints all 5 Dockerfiles (0 errors).
  - **Trivy & `npm audit`:** Scans dependencies, IaC configs, and built images for CVEs.
- **Visual:** Insert screenshot of Trivy & Hadolint terminal report.

---

## SLIDE 5 – Automated Release Packaging Pipeline *(Member 1)*
- **Problem:** Moving a 12-container platform to another Ubuntu machine manually is error-prone and slow.
- **Solution (`scripts/pack-release.sh` & `unpack-deploy.sh`):**
  1. Build & version-tag all 5 custom images (`v2.0.0`).
  2. Scan images with Trivy (`CRITICAL` check).
  3. Export images via `docker save | gzip` → `images.tar.gz`.
  4. Bundle `compose.yaml`, `monitoring/`, `.env.example`, deploy scripts + **`SHA256SUMS`**.
  5. Target machine runs `./scripts/unpack-deploy.sh` → verifies SHA-256 → `docker load` → `docker compose up -d --no-build`.
- **Visual:** Show `releases/quickshow-release-v2.0.0.tar.gz` and `SHA256SUMS` flow.

---

## SLIDE 6 – Multi-Stage Non-Root Frontend Container *(Member 2)*
- **`client/Dockerfile` (2-Stage Build):**
  - **Stage 1 (`node:22-alpine`):** Runs `npm ci` and `npm run build` with build-time `VITE_BASE_URL=/` (same-origin API calls through Nginx) and Clerk publishable key only (zero secrets in bundle).
  - **Stage 2 (`nginxinc/nginx-unprivileged:1.27-alpine`):** Copies only static `dist/` (~few MB), discards Node.js & `node_modules`, runs as non-root `USER nginx` on port `8080`.
- **Benefit:** Minimal image size, reduced attack surface, seamless React Router SPA fallback (`try_files`).

---

## SLIDE 7 – Nginx Load Balancing, Worker Routing & Edge Security *(Member 2)*
- **Dynamic Load Balancing (`client/nginx.conf`):**
  - Uses Docker embedded DNS (`resolver 127.0.0.11 valid=10s`) to round-robin `/api/*` across `api-1` and `api-2`.
  - Exposes `X-Upstream-Addr` header to prove live traffic distribution.
- **Dedicated Third-Party Routing:**
  - `location ~ ^/api/(inngest|stripe)` routes directly to `http://worker:3001`.
- **Edge Security:**
  - Rate Limiting: `10r/s` (`burst=20`) → returns **`429 Too Many Requests`** on flood.
  - Security Headers: `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`, `server_tokens off`, `client_max_body_size 5m`.

---

## SLIDE 8 – Horizontal Scaling & Security Verification *(Member 2)*
- **Load Balancing Proof (`--scale api=2`):**
  - Request #1 → `172.21.0.3:3000` (`api-1`)
  - Request #2 → `172.21.0.2:3000` (`api-2`)
  - Request #3 → `172.21.0.3:3000` (`api-1`)
  - Request #4 → `172.21.0.2:3000` (`api-2`)
- **Rate Limit Proof:** 40 rapid requests → `200 ... 200 429 429 429 ...`
- **Visual:** Insert screenshot of `verify-release.sh` and HTTP `429` burst test.

---

## SLIDE 9 – Real-Time Observability Stack (Prometheus + Grafana) *(Member 2)*
- **Architecture:**
  - **Prometheus (`:9090`):** Scrapes `ai-ops-agent:8090/metrics` and `cadvisor:8080` every 15s.
  - **Grafana (`:3001`):** Zero-touch provisioning auto-loads Prometheus datasource and **2 custom dashboards**:
    1. *QuickShow – System, Containers & Scaling* (10s real-time CPU %, RAM MB, Active API Replicas).
    2. *QuickShow – AI Ops Agent Telemetry & AI Security* (Runs, Redactions, Policy Blocks, LLM Tokens).
- **Visual:** Insert screenshot of Grafana Dashboard 1 (*System, Containers & Scaling*).

---

## SLIDE 10 – Live Demo Checkpoint (Frontend, Scaling & Grafana) *(Member 2)*
- Open `http://localhost:8080` (QuickShow UI + SPA route refresh).
- Run `sudo ./scripts/verify-release.sh` (show alternating `X-Upstream-Addr` + Security Headers).
- Open Grafana (`http://localhost:3001`, *Last 15 minutes*, *5s* refresh) to show live CPU/RAM curves reacting to user traffic.

---

## SLIDE 11 – Decoupling Third-Party Tasks into `worker` Container *(Member 3)*
- **Why Separate?** Running Inngest crons and webhooks inside `api` causes duplicate job execution when scaling `--scale api=2`.
- **Implementation (`SERVICE_ROLE=api|worker`):**
  - `api` (`server/server.js`, `:3000`): Purely stateless booking/show/user REST API.
  - `worker` (`server/worker.js`, `:3001`): Dedicated container for Stripe webhooks (`/api/stripe`) and 8 Inngest functions (Clerk user sync, 10m seat release, booking recovery cron, Brevo SMTP emails, show reminders).
  - `inngest` (`:8288`): Local Inngest Dev Server synced directly to `http://worker:3001/api/inngest`.
- **Visual:** Insert screenshot of `docker compose ps` & Inngest Server UI (`:8288`).

---

## SLIDE 12 – Scheduled Automated Backup & Recovery *(Member 3)*
- **Container:** `backup-scheduler` (`mongo:8.0` + `supercronic`, running non-root `USER mongodb`).
- **Automated Pipeline (`backup/backup.sh`):**
  - Runs on startup and on cron schedule (`0 2 * * *` production / `*/5 * * * *` demo).
  - Executes `mongodump --archive --gzip` into named volume `mongo_backups`.
  - Computes `.sha256` checksum for integrity verification before restore.
  - Enforces **7-backup retention policy** to prevent disk exhaustion.
- **One-Command Recovery:** `backup/restore.sh` validates SHA-256 and runs `mongorestore --drop`.
- **Visual:** Insert screenshot of `/backups` listing with `.archive.gz`, `.sha256`, and `last_backup_status.json`.

---

## SLIDE 13 – AI Ops Agent: Intelligent Service Operations *(Member 3)*
- **Container:** `ai-ops-agent` (Python 3.12 + FastAPI + Pydantic + `prometheus-client`, non-root `USER agent`).
- **How It Works:**
  1. Collects live container states, CPU/RAM stats, and tail logs (`api`, `worker`).
  2. Sends redacted context to **Gemini API (`gemini-3.5-flash-lite`)** (with automatic **Heuristic Fallback** if offline/quota exceeded).
  3. Produces structured JSON diagnostics, resource/scaling optimizations (**Human-in-the-Loop**), and safe self-healing actions.
- **Verified Live Result:** `"mode": "gemini"`, `"latency_seconds": 1.844`, `"tokens_used": 2897`.
- **Visual:** Insert screenshot of `POST /analyze` JSON output.

---

## SLIDE 14 – 5-Layer AI Security Architecture *(Member 3)*
1. **Least Privilege:** No direct `/var/run/docker.sock` mount → uses `docker-socket-proxy` (`EXEC=0`, `VOLUMES=0`, `SECRETS=0`).
2. **PII & Secret Redaction:** Scrubs `sk_test_*`, `whsec_*`, `AQ.*`, Mongo URIs, JWTs, and emails → `[REDACTED_*]`.
3. **Prompt Injection Defense:** Detects malicious log instructions, wraps logs in `<untrusted_container_logs>`, enforces strict Pydantic JSON Schema.
4. **Allowlist, Circuit Breaker & Human-in-the-Loop:** `mongo` is hard-forbidden; auto-restart allowed only for unhealthy `api`/`worker` (max 2 times / 30 min).
5. **Immutable Audit & Telemetry:** Appends every decision to `audit.jsonl` and exports security counters to Grafana.
- **Visual:** Insert screenshot of `POST /security/test-guard` & Grafana Dashboard 2.

---

## SLIDE 15 – Verification Summary & Key Results *(Member 3)*
- **12/12 Containers Healthy** on Ubuntu VirtualBox (6 GB RAM, 4 vCPU).
- **Verified Live:**
  - Stateless `api` scaling (`--scale api=2`) with round-robin Nginx Load Balancing.
  - Rate Limiting (`429`), Security Headers, and `backend_net` internal DB isolation.
  - Automated cron backups + SHA-256 checksums + restore verification.
  - Live Gemini AIOps analysis (`2,897 tokens`, `1.84s`) + Prompt Injection & Secret Redaction blocked.
  - Source-code scanning (Gitleaks, Hadolint, Trivy) & offline release `.tar.gz` packaging.

---

## SLIDE 16 – Conclusion, Future Work & Q&A *(All 3 Members)*
- **Conclusion:** Delivered a secure, scalable, observable, and AI-assisted Docker platform on Ubuntu Linux covering all enterprise DevSecOps practices.
- **Future Work:** Automated HTTPS (Let's Encrypt), Kubernetes/Swarm multi-node autoscaling, Redis distributed caching, and off-site cloud backup replication.
- **Thank You! Questions & Live Q&A.**
