# Chapter 20 — Docker and Deployment

## What you'll learn
- What containers and images are, in plain words
- Writing a production Dockerfile for Go (multi-stage, tiny, secure)
- Docker Compose for local development (app + Postgres + Redis)
- Building for other platforms, embedding version info
- A CI/CD pipeline and deployment strategies

---

## 1. Containers in plain words

"It works on my machine" happens because machines differ: OS, library versions, configuration.

- An **image** is a packaged snapshot: your program plus everything it needs to run. Think of a sealed lunchbox.
- A **container** is a running instance of an image, isolated from other containers. You can run many from one image.
- A **registry** (Docker Hub, AWS ECR, GitHub Container Registry) stores images.
- A **Dockerfile** is the recipe for building an image.

Unlike a virtual machine, a container shares the host's OS kernel, so it starts in milliseconds and uses little memory.

Go is perfect for containers: `go build` produces **one static binary**, so the image can contain almost nothing else.

---

## 2. Essential Docker commands

```bash
docker build -t shop-api:1.0 .              # build an image from the Dockerfile in this folder
docker run -p 8080:8080 shop-api:1.0         # run it; map host port 8080 → container port 8080
docker run -d --name api -e DATABASE_URL=... shop-api:1.0   # in the background, with an env var
docker ps                                    # running containers
docker logs -f api                           # follow logs
docker exec -it api sh                       # open a shell inside (if the image has one)
docker stop api && docker rm api
docker images                                # list images
docker push registry.example.com/shop-api:1.0
```

---

## 3. A production Dockerfile for Go ⭐

```dockerfile
# ---------- Stage 1: build ----------
FROM golang:1.24-alpine AS build
WORKDIR /src

# Download dependencies first: this layer is cached until go.mod/go.sum change
COPY go.mod go.sum ./
RUN go mod download

COPY . .
# Static binary: no C libraries needed at runtime; -s -w strips debug info (smaller)
RUN CGO_ENABLED=0 GOOS=linux go build -trimpath -ldflags="-s -w" -o /out/api ./cmd/api

# ---------- Stage 2: run ----------
FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/api /api
USER nonroot:nonroot
EXPOSE 8080
ENTRYPOINT ["/api"]
```

Why each choice:
- **Multi-stage build**: the first stage has the full Go toolchain (~300 MB); the final image only has your binary (~10–20 MB).
- **`CGO_ENABLED=0`**: a fully static binary that runs on minimal images.
- **Distroless** base: no shell, no package manager, which leaves far fewer things to attack. It includes CA
  certificates (needed for HTTPS calls) and timezone data.
- **Non-root user**: if the app is compromised, the attacker isn't root.
- **Layer caching**: copying `go.mod` first means dependencies are re-downloaded only when they change.

Alternatives: `FROM scratch` (completely empty; you must copy CA certificates yourself) or `alpine` (small, but has a shell, which helps debugging).

`.dockerignore` keeps junk out of the build:

```
.git
bin/
*.md
.env
```

---

## 4. Docker Compose: your whole stack locally

```yaml
# compose.yaml
services:
  api:
    build: .
    ports: ["8080:8080"]
    environment:
      DATABASE_URL: postgres://shop:secret@db:5432/shop?sslmode=disable
      REDIS_ADDR: redis:6379
    depends_on:
      db:
        condition: service_healthy
      redis:
        condition: service_started

  db:
    image: postgres:17
    environment:
      POSTGRES_USER: shop
      POSTGRES_PASSWORD: secret
      POSTGRES_DB: shop
    ports: ["5432:5432"]
    volumes: ["pgdata:/var/lib/postgresql/data"]
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U shop"]
      interval: 2s
      retries: 20

  redis:
    image: redis:7
    ports: ["6379:6379"]

volumes:
  pgdata:
```

```bash
docker compose up --build      # start everything
docker compose down            # stop (add -v to delete the database volume)
```

Inside the Compose network, services reach each other by **service name** (`db:5432`, `redis:6379`).

---

## 5. Build details worth knowing

```bash
# Cross-compile from your Mac to Linux servers (no Docker needed)
GOOS=linux GOARCH=amd64 go build -o api-linux ./cmd/api
GOOS=linux GOARCH=arm64 go build -o api-arm ./cmd/api   # AWS Graviton, Apple Silicon servers

# Multi-architecture image
docker buildx build --platform linux/amd64,linux/arm64 -t registry/shop-api:1.0 --push .

# Embed the version at build time
go build -ldflags="-X main.version=$(git describe --tags --always)" ./cmd/api
```

```go
var version = "dev" // overwritten by -ldflags

func main() {
	slog.Info("starting", "version", version)
}
```

Expose the version on a `/version` endpoint so you always know what's deployed.

---

## 6. CI/CD pipeline

**CI** (continuous integration): on every push, automatically test and build.
**CD** (continuous delivery/deployment): automatically ship builds to environments.

```yaml
# .github/workflows/ci.yml
name: ci
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-go@v5
        with: { go-version: "1.24" }
      - run: go vet ./...
      - run: go test -race -cover ./...
      - run: go run golang.org/x/vuln/cmd/govulncheck@latest ./...
  image:
    needs: test
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: docker build -t ghcr.io/acme/shop-api:${{ github.sha }} .
      # login + docker push, then deploy (kubectl / Helm / Argo CD)
```

Tag images with the **git commit SHA** (immutable), never only `latest`.

---

## 7. Deployment strategies

| Strategy | How | Pros / cons |
|---|---|---|
| **Rolling update** | replace pods a few at a time | Kubernetes default; old and new versions run side by side briefly |
| **Blue-green** | run the new version beside the old, then switch all traffic | instant rollback; double the resources during the switch |
| **Canary** | send 5% of traffic to the new version, watch metrics, increase gradually | safest for big changes; needs good metrics |
| **Feature flags** | deploy code switched off; turn it on in config | decouple deploy from release |

Rules that make deployments safe:
- **Graceful shutdown** (Chapters 10 and 19) so in-flight requests finish.
- **Backward-compatible database migrations**: add columns before using them; remove old ones only after no code uses them ("expand, then contract").
- **Readiness probes** so traffic only reaches pods that are ready.
- **Easy rollback**: redeploy the previous image tag.

---

## Common mistakes

| Mistake | Fix |
|---|---|
| Shipping the full Go toolchain image (~1 GB) | multi-stage build |
| Running as root | `USER nonroot` |
| HTTPS calls fail in a `scratch` image | copy CA certificates, or use distroless |
| Secrets baked into the image | pass them at runtime (env vars, secret manager) |
| Only using the `latest` tag | tag with version or commit SHA |
| No `.dockerignore` | slow builds, leaked files |
| Ignoring `SIGTERM` | graceful shutdown |

---

## Practice

1. Write the multi-stage Dockerfile for your books API and check the image size with `docker images`.
2. Create a `compose.yaml` with the API, Postgres and Redis; run migrations at startup or with a separate one-off service.
3. Add a `/version` endpoint filled via `-ldflags`.
4. Set up the GitHub Actions workflow to run tests with `-race` and build the image.
5. Cross-compile your binary for `linux/arm64` and inspect it with the `file` command.

---

## Interview check
- Container vs virtual machine?
- Why are Go images so small? What is a multi-stage build?
- Why run as a non-root user? What is distroless?
- How do containers in Docker Compose find each other?
- Rolling vs blue-green vs canary deployments?
- How do you make a database migration safe during a rolling deploy?
