# Docker Optimization Checklist

> **Image size, build speed, and runtime performance — verify every item.**

---

## 🔴 Critical (Biggest Impact)

### Image Size
- [ ] **Minimal base image** — Alpine (~7MB) or distroless (~3MB) vs Ubuntu (~78MB)
- [ ] **Multi-stage build** — Build tools in builder, only runtime in final
- [ ] **No dev dependencies in final** — `npm ci --only=production`, `pip install --no-deps`
- [ ] **Cache mounts for package managers** — `--mount=type=cache,target=/root/.npm`
- [ ] **Cleanup in same RUN layer** — `apt-get clean && rm -rf /var/lib/apt/lists/*`
- [ ] **Distroless/scratch for compiled** — Go, Rust, static binaries
- [ ] **.dockerignore excludes** — node_modules, .git, dist, build, *.log, .env

### Build Speed
- [ ] **BuildKit enabled** — `DOCKER_BUILDKIT=1` or daemon config
- [ ] **Cache mounts used** — npm, pip, go, cargo, apt caches persisted
- [ ] **Layer ordering optimal** — Least changing first (base → deps → source)
- [ ] **Parallel stages** — Independent stages run concurrently
- [ ] **Remote cache** -- `--cache-from type=registry,ref=myimage:cache`

---

## 🟠 High (Significant Impact)

### Image Size
- [ ] **Single RUN for installs** — Combine apt-get update + install + clean
- [ ] **No COPY . . early** — Copy package files first, source last
- [ ] **COPY --chown instead of RUN chown** — Avoids extra layer
- [ ] **No unnecessary files** — .dockerignore excludes tests, docs, .github
- [ ] **Combine RUN commands** — `&&` chains instead of multiple RUN
- [ ] **Use --no-install-recommends** — `apt-get install -y --no-install-recommends`

### Build Speed
- [ ] **BuildKit cache export** — `--cache-to type=registry,ref=myimage:cache,mode=max`
- [ ] **GitHub Actions cache** — `--cache-from type=gha` / `--cache-to type=gha`
- [ ] **Shallow clone** — `git clone --depth 1` if only need latest
- [ ] **Parallel builds** — Multiple independent services build simultaneously

### Runtime Performance
- [ ] **Resource limits set** — CPU, memory prevent noisy neighbor
- [ ] **Health checks configured** — Liveness/readiness for orchestrator
- [ ] **Non-root user** — Security + slight performance (no root overhead)
- [ ] **Read-only rootfs** — Prevents writes, enables optimizations

---

## 🟡 Medium (Measurable Impact)

### Image Size
- [ ] **Remove package manager** — Distroless/scratch have no apt/apk
- [ ] **Strip binaries** — `go build -ldflags="-s -w"`, `strip` for C/C++
- [ ] **UPX compression** — For large static binaries (tradeoff: startup time)
- [ ] **Single layer for runtime deps** — Combine COPY + RUN for deps
- [ ] **Use .dockerignore for build context** — Smaller context = faster upload

### Build Speed
- [ ] **Dedicated build nodes** — CI runners with fast disk/CPU
- [ ] **Registry cache warm** — Pre-populate cache before builds
- [ ] **Multi-arch parallel** — Buildx builds platforms concurrently
- [ ] **Incremental builds** — Only rebuild changed services (monorepo)

### Runtime Performance
- [ ] **JVM/Node tuning** — Heap size, GC config, worker threads
- [ ] **Connection pooling** — DB/Redis connections reused
- [ ] **Static file serving** — Nginx/Caddy for static assets, not app
- [ ] **Compression enabled** — gzip/brotli at reverse proxy
- [ ] **Caching headers** — Static assets cached by browser/CDN

---

## 🟢 Low (Fine Tuning)

### Image Size
- [ ] **Docker Slim** — `docker-slim build` for automatic minification
- [ ] **Layer squashing** — `--squash` (experimental) or multi-stage
- [ ] **Remove docs/man pages** — `rm -rf /usr/share/doc /usr/share/man`
- [ ] **Remove locales** — Keep only en_US.UTF-8
- [ ] **Remove tzdata** — If not needed, or use minimal

### Build Speed
- [ ] **BuildKit workers** -- `docker buildx create --driver-opt network=host`
- [ ] **RAM disk for build** — TMPDIR on tmpfs for faster I/O
- [ ] **Pre-built base images** — Custom base with common deps
- [ ] **BuildKit entropy** — `--build-arg BUILDKIT_INLINE_CACHE=1`

### Runtime Performance
- [ ] **CPU pinning** — `cpuset` for latency-sensitive workloads
- [ ] **Huge pages** — For databases, JVM
- [ ] **NUMA awareness** — Memory allocation on local node
- [ ] **Kernel tuning** — net.core.somaxconn, vm.max_map_count

---

## 📊 Measurement Commands

```bash
# Image size
docker image ls --format "table {{.Repository}}\t{{.Tag}}\t{{.Size}}"

# Layer sizes
docker image history myimage:tag --no-trunc --format "table {{.Size}}\t{{.CreatedBy}}"

# Dive analysis (interactive)
docker run --rm -it -v /var/run/docker.sock:/var/run/docker.sock wagoodman/dive myimage:tag

# Docker Slim
docker-slim build --http-probe myimage:tag

# Build time
time docker build -t myimage:tag .
time docker buildx build --platform linux/amd64,linux/arm64 -t myimage:tag --push .

# BuildKit cache stats
docker builder du
docker builder prune -a

# Runtime resources
docker stats container --no-stream --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.NetIO}}\t{{.BlockIO}}"

# cAdvisor (Prometheus metrics)
docker run -d -p 8080:8080 -v /:/rootfs:ro -v /var/run:/var/run:ro -v /sys:/sys:ro -v /var/lib/docker/:/var/lib/docker:ro gcr.io/cadvisor/cadvisor
```

---

## 🎯 Optimization Targets

| Metric | Good | Excellent | World-Class |
|--------|------|-----------|-------------|
| **Base image size** | < 50 MB | < 20 MB | < 5 MB (distroless/scratch) |
| **Final image size** | < 200 MB | < 100 MB | < 20 MB |
| **Layer count** | < 20 | < 10 | < 5 |
| **Build time (clean)** | < 5 min | < 2 min | < 30 sec |
| **Build time (cached)** | < 30 sec | < 10 sec | < 5 sec |
| **Pull time** | < 30 sec | < 10 sec | < 5 sec |
| **Startup time** | < 10 sec | < 5 sec | < 2 sec |
| **Memory (idle)** | < 100 MB | < 50 MB | < 20 MB |
| **CPU (idle)** | < 1% | < 0.5% | < 0.1% |

---

## 🐳 Language-Specific Optimization

### Node.js
```dockerfile
# Builder
FROM node:20-alpine AS builder
WORKDIR /app
COPY package*.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY . .
RUN npm run build

# Runner
FROM node:20-alpine AS runner
WORKDIR /app
ENV NODE_ENV=production
COPY --from=builder --chown=node:node /app/node_modules ./node_modules
COPY --from=builder --chown=node:node /app/dist ./dist
COPY --from=builder --chown=node:node /app/package.json ./
USER node
CMD ["node", "dist/main.js"]
```

### Python
```dockerfile
# Builder
FROM python:3.12-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv
WORKDIR /app
RUN --mount=type=cache,target=/root/.cache/uv uv pip install --system -r requirements.txt
COPY . .

# Runner
FROM python:3.12-slim AS runner
RUN groupadd -r app && useradd -r -g app -u 1000 app
USER app
WORKDIR /app
COPY --from=builder --chown=app:app /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder --chown=app:app /app .
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Go
```dockerfile
# Builder
FROM golang:1.22-alpine AS builder
WORKDIR /src
RUN --mount=type=cache,target=/go/pkg/mod go mod download
COPY . .
RUN --mount=type=cache,target=/root/.cache/go-build CGO_ENABLED=0 go build -ldflags="-s -w" -o /app/server .

# Runner (distroless)
FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=builder /app/server /server
USER 65532:65532
ENTRYPOINT ["/server"]
```

### Java
```dockerfile
# Builder
FROM maven:3.9-eclipse-temurin-21-alpine AS builder
WORKDIR /app
COPY pom.xml .
RUN --mount=type=cache,target=/root/.m2 mvn dependency:go-offline
COPY src ./src
RUN mvn package -DskipTests

# Runner
FROM eclipse-temurin:21-jre-alpine
RUN addgroup -g 1000 app && adduser -u 1000 -G app -D app
USER app
WORKDIR /app
COPY --from=builder --chown=app:app /app/target/app.jar ./app.jar
ENV JAVA_OPTS="-XX:MaxRAMPercentage=75 -XX:+UseContainerSupport"
ENTRYPOINT ["sh", "-c", "java $JAVA_OPTS -jar app.jar"]
```

### Rust
```dockerfile
# Builder
FROM rust:1.78-alpine AS builder
WORKDIR /app
RUN --mount=type=cache,target=/usr/local/cargo/registry \
    --mount=type=cache,target=/app/target \
    cargo build --release

# Runner (distroless)
FROM gcr.io/distroless/cc-debian12:nonroot
COPY --from=builder /app/target/release/app /app
USER 65532:65532
ENTRYPOINT ["/app"]
```

---

## 🔍 Analysis Tools Comparison

| Tool | Purpose | Best For |
|------|---------|----------|
| `docker history` | Layer sizes | Quick check |
| `dive` | Layer analysis, wasted space | Deep dive |
| `docker-slim` | Automatic minification | Maximum reduction |
| `syft` | SBOM generation | Supply chain |
| `trivy` | Vulnerability scan | Security |
| `hadolint` | Dockerfile lint | Best practices |
| `container-structure-test` | Image structure validation | CI gates |

---

## 📋 CI/CD Integration

```yaml
# GitHub Actions optimization checks
- name: Build with cache
  uses: docker/build-push-action@v5
  with:
    cache-from: type=gha
    cache-to: type=gha,mode=max

- name: Analyze with Dive
  run: |
    docker run --rm -v /var/run/docker.sock:/var/run/docker.sock \
      wagoodman/dive:latest myimage:tag --ci

- name: Check size
  run: |
    SIZE=$(docker image inspect myimage:tag --format '{{.Size}}')
    MAX_SIZE=$((200 * 1024 * 1024))  # 200MB
    if [ $SIZE -gt $MAX_SIZE ]; then
      echo "Image too large: $SIZE bytes"
      exit 1
    fi

- name: Vulnerability scan
  run: trivy image --exit-code 1 --severity CRITICAL,HIGH myimage:tag

- name: Lint Dockerfile
  run: hadolint Dockerfile
```

---

**Remember**: Measure first, optimize second. Use `dive` and `docker-slim` to identify actual waste before applying optimizations.