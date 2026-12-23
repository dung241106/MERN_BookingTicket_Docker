# GIẢI THÍCH CHI TIẾT TỪNG PHẦN FILE `compose.yaml`

> **Mục đích:** Giúp cả 3 thành viên nắm chắc từng khối cấu hình trong `compose.yaml` (kèm số dòng chính xác) để trả lời nhanh gọn khi giảng viên hỏi trực tiếp lúc bảo vệ.

---

## 1. Tên dự án (`Dòng 1`)
- **`name: quickshow-docker`**: Đặt tên prefix chung cho toàn bộ container, network và volume (ví dụ `quickshow-docker-api-1`, `quickshow-docker_backend_net`).

---

## 2. Nhóm 6 Service Lõi *(chạy mặc định, không cần `--profile`)*

### 2.1. `mongo` (`Dòng 5–29`) – Cơ sở dữ liệu
- Dùng image **`mongo:8.0`**, nhận tài khoản admin từ `.env`, gắn named volume `mongo_data:/data/db` để không mất dữ liệu khi tắt/bật lại container.
- Chỉ gắn duy nhất mạng **`backend_net`** và **không có `ports:`** → hoàn toàn không truy cập được từ ngoài Internet hay từ container `web`.
- **`healthcheck`**: chạy lệnh `mongosh ... db.adminCommand({ping:1}).ok` mỗi 15 giây để các service khác biết DB đã sẵn sàng.
- **Giới hạn & bảo mật:** `mem_limit: 700m`, `cpus: "1.0"`, `no-new-privileges:true`, xoay vòng log `json-file` (`10m × 3` file).

### 2.2. `api` (`Dòng 32–72`) – Web API chính (Stateless & dễ Scale)
- Build từ `./server/Dockerfile`, truyền **`SERVICE_ROLE: api`** (chỉ phục vụ các route đặt vé/phim/admin/user, tách bỏ Inngest & Stripe).
- **Không đặt `container_name` cố định và không publish `ports:`** (chỉ `expose: "3000"` nội bộ) → cho phép nhân bản ngang bằng `--scale api=2` (hoặc `3`) mà không bị trùng cổng.
- **`depends_on: mongo (condition: service_healthy)`**: chỉ khởi chạy sau khi MongoDB đã khỏe.
- **Hardening:** `cap_drop: [ALL]`, `no-new-privileges:true`, `pids_limit: 128`, `mem_limit: 400m`, `cpus: "0.75"`, `healthcheck` gọi `GET /health`.

### 2.3. `worker` (`Dòng 75–115`) – Container tác vụ bên thứ 3 riêng biệt
- Build từ `./server/Dockerfile.worker`, truyền **`SERVICE_ROLE: worker`** và `WORKER_PORT: "3001"`.
- Tách riêng hoàn toàn khỏi `api` để chạy webhook Stripe (`/api/stripe`) và 8 hàm nền Inngest + Brevo SMTP + đồng bộ Clerk, tránh chạy trùng cron khi scale `api`.
- **Hardening:** `cap_drop: [ALL]`, `no-new-privileges:true`, `pids_limit: 128`, `mem_limit: 350m`, `cpus: "0.5"`, `healthcheck` gọi `:3001/health`.

### 2.4. `web` (`Dòng 118–153`) – Frontend React + Nginx Reverse Proxy
- Build từ `./client` kèm 4 biến build-time `args:` (`VITE_CLERK_PUBLISHABLE_KEY`, `VITE_BASE_URL=/`, `VITE_CURRENCY`, `VITE_TMDB_IMAGE_BASE_URL`).
- Là container **duy nhất** mở cổng công khai **`8080:8080`** (do `nginx-unprivileged` chạy non-root cổng 8080 bên trong).
- Chỉ gắn mạng **`frontend_net`** → không thể chạm trực tiếp vào `mongo`.
- **`depends_on`**: đợi cả `api` và `worker` đều `service_healthy` mới khởi chạy; giới hạn `128m` RAM, `pids_limit: 64`, `healthcheck: /healthz`.

### 2.5. `inngest` (`Dòng 156–171`) – Inngest Dev Server chạy local
- Chạy lệnh `inngest dev -u http://worker:3001/api/inngest` để tự động đồng bộ 8 hàm nền từ container `worker`.
- Mở giao diện quản trị chỉ cho máy nội bộ (`127.0.0.1:8288:8288`), gắn `backend_net` (để gọi `worker`) và `ops_net` (để mở UI ra `127.0.0.1:8288`).

### 2.6. `backup-scheduler` (`Dòng 174–200`) – Lập lịch tự động Backup MongoDB
- Build từ `./backup`, chạy `supercronic` (non-root) theo lịch `BACKUP_CRON` (`0 2 * * *` mặc định / `*/5 * * * *` lúc demo), tự giữ `7` bản mới nhất (`BACKUP_RETENTION_COUNT: 7`), múi giờ `Asia/Ho_Chi_Minh`.
- Lưu file `.archive.gz` + `.sha256` vào named volume `mongo_backups:/backups`, chạy trong mạng nội bộ `backend_net`.

---

## 3. Nhóm Giám sát (`profiles: ["monitoring"]` – `Dòng 203–255`)
- **`cadvisor` (`Dòng 203–217`):** Thu thập thông số container ở tầng Linux cgroup trên mạng `ops_net` (`192m` RAM).
- **`prometheus` (`Dòng 219–233`):** Mount file `./monitoring/prometheus.yml:ro` (chỉ đọc), lưu lịch sử số liệu vào volume `prometheus_data`, mở `127.0.0.1:9090` (`300m` RAM).
- **`grafana` (`Dòng 235–255`):** Mount tự động thư mục `provisioning/` và `dashboards/` (chỉ đọc) để tự nạp sẵn nguồn Prometheus và 2 Dashboard QuickShow, mở `127.0.0.1:3001` (`256m` RAM).

---

## 4. Nhóm AI Ops & Bảo mật AI (`profiles: ["aiops"]` – `Dòng 258–315`)
- **`docker-socket-proxy` (`Dòng 258–277`):** Mount `/var/run/docker.sock:ro` và làm tường lửa lọc quyền Docker API: chỉ bật `CONTAINERS=1`, `INFO=1`, `POST=1`; **khóa cứng `EXEC=0`, `VOLUMES=0`, `BUILD=0`, `SWARM=0`, `SECRETS=0`, `NETWORKS=0`** (`64m` RAM).
- **`ai-ops-agent` (`Dòng 279–315`):** Build từ `./ai-agent`, kết nối qua `DOCKER_HOST: http://docker-socket-proxy:2375` (tuyệt đối không mount trực tiếp Docker socket), gọi `gemini-3.5-flash-lite` bằng `LLM_API_KEY`, cấu hình cứng `ALLOWED_RESTART_SERVICES: api,worker` và `MAX_RESTARTS_PER_30M: 2`, ghi nhật ký kiểm toán vào volume `ai_agent_logs`, mở `127.0.0.1:8090`, giới hạn `256m` RAM + `pids_limit: 64` + `cap_drop: ALL`.

---

## 5. Nhóm Tunnel tùy chọn (`profiles: ["tunnel"]` – `Dòng 318–333`)
- **`stripe-cli`:** Tùy chọn bật thêm khi cần forward webhook thanh toán test của Stripe vào `http://web:8080/api/stripe`.

---

## 6. Networks & Volumes ở cuối file (`Dòng 335–349`)

### 3 Networks
- **`frontend_net` (`bridge`):** Cho `web`, `api`, `worker` giao tiếp.
- **`backend_net` (`bridge`, `internal: true`):** Cô lập hoàn toàn `mongo` khỏi Internet và `web`.
- **`ops_net` (`bridge`):** Tách riêng luồng giám sát & AI Ops.

### 5 Named Volumes
- **`mongo_data`:** Dữ liệu MongoDB 8.0 bền vững.
- **`mongo_backups`:** Các bản backup nén `.archive.gz` + `.sha256`.
- **`prometheus_data`:** Dữ liệu chuỗi thời gian (metrics) của Prometheus.
- **`grafana_data`:** Cấu hình & trạng thái Grafana.
- **`ai_agent_logs`:** File nhật ký kiểm toán bất biến `audit.jsonl` của AI Agent.

---

> **Ghi nhớ nhanh 3 từ khóa lặp lại nhiều nhất nếu thầy hỏi:**
> - `cap_drop: ALL` → Tước toàn bộ quyền thừa của Linux trong container.
> - `no-new-privileges: true` → Cấm tiến trình bên trong tự nâng quyền `root`.
> - `condition: service_healthy` → Đợi service phụ thuộc khỏe hẳn (`healthy`) mới khởi chạy service tiếp theo.
