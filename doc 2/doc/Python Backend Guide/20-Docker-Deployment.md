# Chapter 20 — Docker and Deployment

## What you'll learn
- A production-quality **Dockerfile** for a Python service (multi-stage, small, non-root)
- `.dockerignore`, layer caching, and dependency installation with pip or uv
- Running Python web apps in production: Uvicorn, Gunicorn, worker counts
- Docker Compose for local development (app + Postgres + Redis + worker)
- Signals, graceful shutdown, and PID 1
- Deploying: Kubernetes basics, probes, resources, migrations, CI/CD
- Python-specific production settings

> Docker and DevOps concepts in general (images vs containers, registries, networking, orchestration theory) are
> language-neutral and covered in the Java guide's *Chapter 19 Docker* documents. This chapter focuses on
> **packaging and running Python** services.

---

## 1. Why containers for Python?

Python apps depend on an exact interpreter version, system libraries (libpq, OpenSSL), and dozens of packages.
A container image packages **all of it**, so "works on my machine" means "works everywhere".

---

## 2. A production Dockerfile

```dockerfile
# syntax=docker/dockerfile:1

############ build stage: install dependencies ############
FROM python:3.13-slim AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# build tools only in this stage (needed if a package compiles C code)
RUN apt-get update && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# copy only dependency files first → this layer is cached until dependencies change
COPY requirements.txt .
RUN pip install -r requirements.txt

############ runtime stage: small final image ############
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

RUN useradd --create-home --uid 10001 app
WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY --chown=app:app src/ ./src/

USER app
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"

CMD ["uvicorn", "orders.main:app", "--app-dir", "src", "--host", "0.0.0.0", "--port", "8000", \
     "--workers", "2", "--proxy-headers", "--timeout-graceful-shutdown", "20"]
```

What each choice does:

| Choice | Why |
|---|---|
| `python:3.13-slim` | Debian-based, small (~50 MB). Avoid `alpine` for Python: musl libc means many wheels must compile from source, making builds slow and sometimes buggy |
| Multi-stage | compilers and caches stay in the builder; the final image is smaller and has less attack surface |
| Copy requirements before code | dependency layer is reused when only code changes → builds in seconds |
| `venv` copied between stages | clean, self-contained dependency folder |
| `PYTHONUNBUFFERED=1` | logs appear immediately (no stdout buffering) |
| `PYTHONDONTWRITEBYTECODE=1` | no `.pyc` files written at runtime |
| Non-root `USER` | a compromised app can't own the container |
| Exec-form `CMD [...]` | the server is PID 1 and receives SIGTERM directly (section 5) |
| `--proxy-headers` | trust `X-Forwarded-For/Proto` from the load balancer (configure `--forwarded-allow-ips`) |

### With uv (faster installs, lock file)

```dockerfile
FROM python:3.13-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev --no-install-project
COPY src/ ./src/
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev

FROM python:3.13-slim
RUN useradd --create-home --uid 10001 app
WORKDIR /app
COPY --from=builder --chown=app:app /app /app
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
USER app
CMD ["uvicorn", "orders.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### `.dockerignore`

```
.venv
__pycache__/
*.pyc
.git
.pytest_cache
.mypy_cache
.ruff_cache
tests/
.env
*.log
```

Without it, `COPY . .` sends your venv, Git history, and `.env` secrets into the image.

```bash
docker build -t orders:1.4.0 .
docker run --rm -p 8000:8000 --env-file .env orders:1.4.0
docker image ls orders          # check the size
```

---

## 3. Running Python web apps in production

| Server | Interface | Notes |
|---|---|---|
| **Uvicorn** | ASGI | standard for FastAPI; `--workers N` runs N processes |
| **Gunicorn** + `uvicorn.workers.UvicornWorker` | ASGI via Gunicorn | mature process manager: restarts dead workers, `--max-requests` |
| **Gunicorn** (sync/gthread workers) | WSGI | Django, Flask |
| Granian, Hypercorn | ASGI/WSGI | alternatives (Granian is Rust-based) |

```bash
gunicorn orders.main:app \
  -k uvicorn.workers.UvicornWorker \
  --workers 4 \
  --bind 0.0.0.0:8000 \
  --timeout 30 --graceful-timeout 20 \
  --max-requests 10000 --max-requests-jitter 1000     # recycle workers: limits slow memory leaks
```

### How many workers?

- Each worker is a separate process with its own GIL, memory, and connection pools.
- **Async apps**: roughly **1 worker per CPU core**; each worker handles thousands of concurrent requests.
- **Sync WSGI apps**: classic rule `2 × cores + 1`, or use threads (`--threads 4`).
- **In Kubernetes**: often 1–2 workers per container and scale the number of **pods** instead; it gives the scheduler finer control.
- Remember DB connections: `workers × pool_size × replicas` must fit the database.

---

## 4. Docker Compose for local development

```yaml
# compose.yaml
services:
  api:
    build: .
    ports: ["8000:8000"]
    env_file: .env
    environment:
      ORDERS_DATABASE_URL: postgresql+asyncpg://app:app@db:5432/orders
      ORDERS_REDIS_URL: redis://redis:6379/0
    depends_on:
      db: { condition: service_healthy }
      redis: { condition: service_started }
    command: uvicorn orders.main:app --app-dir src --host 0.0.0.0 --reload
    volumes:
      - ./src:/app/src            # live reload of code during development

  worker:
    build: .
    command: celery -A orders.tasks worker --loglevel=info
    env_file: .env
    depends_on: [redis, db]

  db:
    image: postgres:16
    environment:
      POSTGRES_USER: app
      POSTGRES_PASSWORD: app
      POSTGRES_DB: orders
    volumes: [pgdata:/var/lib/postgresql/data]
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app"]
      interval: 5s
      retries: 10

  redis:
    image: redis:7

volumes:
  pgdata:
```

```bash
docker compose up --build
docker compose exec api alembic upgrade head
docker compose logs -f api
docker compose down -v          # -v also deletes the database volume
```

Services reach each other by service name (`db`, `redis`) on the Compose network.

---

## 5. Signals, graceful shutdown, PID 1

When a container is stopped, Docker/Kubernetes sends **SIGTERM** to PID 1, waits (default 10 s Docker, 30 s
Kubernetes), then sends **SIGKILL**.

- Use **exec form** `CMD ["uvicorn", ...]`. With shell form `CMD uvicorn ...`, `/bin/sh` is PID 1 and may not forward SIGTERM: your app gets killed hard, dropping in-flight requests.
- Uvicorn/Gunicorn handle SIGTERM: stop accepting, finish in-flight requests, run lifespan shutdown.
- For custom workers, handle it yourself:

```python
import asyncio
import signal

async def main():
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)

    worker = asyncio.create_task(consume_jobs(stop))
    await stop.wait()                   # wait for the shutdown signal
    print("shutting down: finishing current job")
    await asyncio.wait_for(worker, timeout=25)

async def consume_jobs(stop: asyncio.Event):
    while not stop.is_set():
        await asyncio.sleep(1)          # fetch and process one job

asyncio.run(main())
```

- If your process spawns children, use `docker run --init` or `tini` as PID 1 to reap zombie processes.

---

## 6. Kubernetes basics for a Python service

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
spec:
  replicas: 3
  selector: { matchLabels: { app: orders } }
  template:
    metadata: { labels: { app: orders } }
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: api
          image: registry.example.com/orders:1.4.0       # immutable tag, never :latest
          ports: [{ containerPort: 8000 }]
          envFrom:
            - configMapRef: { name: orders-config }
            - secretRef: { name: orders-secrets }
          resources:
            requests: { cpu: "500m", memory: "256Mi" }
            limits:   { memory: "512Mi" }
          readinessProbe:
            httpGet: { path: /readyz, port: 8000 }
            periodSeconds: 5
          livenessProbe:
            httpGet: { path: /healthz, port: 8000 }
            periodSeconds: 10
            failureThreshold: 3
          lifecycle:
            preStop:
              exec: { command: ["sleep", "5"] }            # let the load balancer stop routing first
---
apiVersion: v1
kind: Service
metadata: { name: orders }
spec:
  selector: { app: orders }
  ports: [{ port: 80, targetPort: 8000 }]
```

- **Memory limit**: Python processes that exceed it are OOM-killed. Measure actual usage per worker.
- **CPU**: an async worker uses ~1 core at most (GIL); match workers to the CPU request.
- **HorizontalPodAutoscaler** scales replicas on CPU or custom metrics (requests/s, queue depth).
- **Migrations**: run them as a separate Job or init container before the new version rolls out, never from every replica at startup. Keep migrations backward compatible (Chapter 11).

---

## 7. CI/CD pipeline

```
push → lint (ruff, mypy) → tests (pytest + Postgres service) → security scans (pip-audit, bandit, image scan)
     → build image (tag = git SHA) → push to registry → deploy to staging → smoke tests → deploy to prod (rolling / canary)
```

```yaml
# .github/workflows/deploy.yml (excerpt)
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: docker/setup-buildx-action@v3
      - uses: docker/login-action@v3
        with: { registry: ghcr.io, username: "${{ github.actor }}", password: "${{ secrets.GITHUB_TOKEN }}" }
      - uses: docker/build-push-action@v6
        with:
          push: true
          tags: ghcr.io/acme/orders:${{ github.sha }}
          cache-from: type=gha
          cache-to: type=gha,mode=max
```

Deployment strategies: **rolling** (replace pods gradually), **blue/green** (switch all traffic at once, instant
rollback), **canary** (send 5% of traffic to the new version, watch metrics, then continue).

---

## 8. Python production checklist

- [ ] Pinned dependencies (lock file), pinned base image version.
- [ ] `DEBUG=False` / no `--reload` in production.
- [ ] Non-root user, slim image, no secrets in the image (`docker history` shows every layer!).
- [ ] Exec-form CMD; graceful shutdown tested.
- [ ] Workers × pool sizes fit the database connection limit.
- [ ] Timeouts on every outgoing call.
- [ ] Structured logs to stdout, metrics endpoint, tracing.
- [ ] Liveness and readiness probes.
- [ ] Memory limits measured; `--max-requests` worker recycling if you suspect leaks.
- [ ] Migrations run separately and are backward compatible.
- [ ] Image scanned for vulnerabilities (Trivy, Grype).

---

## Common mistakes

- `alpine` images with slow, broken wheel builds.
- `COPY . .` before installing dependencies (no layer caching) or without `.dockerignore`.
- Running as root.
- Shell-form CMD → SIGTERM ignored → dropped requests on every deploy.
- `--reload` or `DEBUG=True` in production.
- `:latest` tags in deployments (you can't tell what's running or roll back reliably).
- Running migrations on startup from every replica simultaneously.

---

## Practice

1. Write a multi-stage Dockerfile for your Todo API; get the image under 200 MB and running as non-root.
2. Create a Compose file with the API, Postgres, Redis, and a worker; run migrations with `docker compose exec`.
3. Prove graceful shutdown: start a request that takes 10 s, run `docker stop`, and confirm it completes.
4. Compare `docker build` times after a code-only change with and without the "copy requirements first" ordering.
5. Write Kubernetes manifests (Deployment, Service, ConfigMap, Secret) and run them on `kind` or `minikube`.

---

## Interview check
- Walk through a production Dockerfile for a Python app. Why multi-stage? Why not Alpine?
- Why copy `requirements.txt` before the source code?
- How many Uvicorn/Gunicorn workers would you run, and why?
- What happens to in-flight requests during a deploy? How do you avoid dropping them?
- Exec form vs shell form `CMD`?
- How do you run database migrations safely during deployment?
- Rolling vs blue/green vs canary?

<details>
<summary>Answers</summary>

**Walk through a production Dockerfile for a Python app. Why multi-stage? Why not Alpine?**
A builder stage installs build tools and dependencies into a venv. The runtime stage starts from `python:3.12-slim`, copies only the venv and the app, runs as a non-root user, sets `PYTHONUNBUFFERED=1`, adds a healthcheck, and uses exec-form `CMD`. Multi-stage keeps compilers and caches out of the final image: smaller, faster to pull, smaller attack surface. Alpine uses musl libc, so many wheels don't apply and packages compile from source (slow builds, subtle bugs). Slim Debian is usually better.

**Why copy `requirements.txt` before the source code?**
Docker caches layers. Dependencies change rarely and code changes often, so copying and installing `requirements.txt` (or the lock file) first lets code-only changes reuse the cached dependency layer — rebuilds take seconds instead of minutes.

**How many Uvicorn/Gunicorn workers would you run, and why?**
For async (Uvicorn) workers, roughly one worker per CPU core, since each worker handles many concurrent requests. For sync workers, the classic `2 × cores + 1`, or threads. In Kubernetes, prefer 1–2 workers per container with a CPU limit and scale with replicas. Measure memory per worker and load-test.

**What happens to in-flight requests during a deploy? How do you avoid dropping them?**
The orchestrator sends SIGTERM. The app must stop accepting connections, finish in-flight requests, and exit within the grace period, while readiness fails and the endpoint is removed from the load balancer first (often with a short preStop sleep). Combined with rolling updates and enough replicas, no requests are dropped.

**Exec form vs shell form `CMD`?**
Exec form `CMD ["uvicorn", "app:app"]` runs the process directly as PID 1, so it receives SIGTERM. Shell form `CMD uvicorn app:app` runs under `/bin/sh -c`, which may not forward signals, so the app gets SIGKILLed after the timeout and in-flight work is lost.

**How do you run database migrations safely during deployment?**
Run them as a separate one-off step before rolling out new code (a CI job, Kubernetes Job, or init container with a lock) — not in every app replica at startup. Keep migrations backward compatible (expand–contract) so old and new code both work during the rollout.

**Rolling vs blue/green vs canary?**
Rolling: replace instances gradually — no extra capacity needed, but two versions run at once. Blue/green: bring up a full new environment and switch traffic at once — instant rollback, but double capacity. Canary: send a small percentage of traffic to the new version, watch metrics, then increase — limits the blast radius.

</details>
