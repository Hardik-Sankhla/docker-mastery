# Module 02: Dockerfile Mastery — Writing, Optimizing, Debugging

> **Goal**: Write production-grade Dockerfiles that are small, fast, secure, and maintainable. Master every instruction, caching strategy, and BuildKit feature.

---

## 2.1 Instruction Reference: Complete Syntax & Semantics

| Instruction | Build-time | Runtime | Persists | Cacheable | Key Behavior |
|-------------|------------|---------|----------|-----------|--------------|
| `FROM` | ✅ | ✅ | ✅ | ✅ | Sets base; must be first (except ARG) |
| `ARG` | ✅ | ❌ | ❌ | ✅ | Build-time vars; `--build-arg` |
| `ENV` | ✅ | ✅ | ✅ | ✅ | Persists in image & container |
| `WORKDIR` | ✅ | ✅ | ✅ | ✅ | Creates dir; persists across layers |
| `COPY` | ✅ | ❌ | ✅ | ✅ | Copies from context; respects .dockerignore |
| `ADD` | ✅ | ❌ | ✅ | ✅ | COPY + auto-extract tar + fetch URLs |
| `RUN` | ✅ | ❌ | ✅ | ✅ | Executes in shell; commits layer |
| `CMD` | ❌ | ✅ | ✅ | ❌ | Default args to ENTRYPOINT |
| `ENTRYPOINT` | ❌ | ✅ | ✅ | ❌ | Main executable; PID 1 |
| `EXPOSE` | ❌ | ✅ | ✅ | ❌ | Documentation only; no port binding |
| `VOLUME` | ❌ | ✅ | ✅ | ❌ | Creates anonymous volume mount point |
| `USER` | ✅ | ✅ | ✅ | ✅ | Switches UID/GID; affects subsequent layers |
| `LABEL` | ✅ | ✅ | ✅ | ✅ | Metadata (OCI annotations) |
| `HEALTHCHECK` | ❌ | ✅ | ✅ | ❌ | Container health probe |
| `ONBUILD` | ✅ (child) | ❌ | ✅ | ✅ | Triggers in child builds |
| `STOPSIGNAL` | ❌ | ✅ | ✅ | ❌ | Signal for `docker stop` (default SIGTERM) |
| `SHELL` | ✅ | ❌ | ✅ | ✅ | Overrides default shell (`/bin/sh -c`) |

---

## 2.2 The Two Forms: Shell vs Exec — CRITICAL

### ❌ Shell Form (AVOID)
```dockerfile
RUN apt-get update && apt-get install -y curl
CMD python3 app.py --port 8080
ENTRYPOINT python3 app.py
```

**Problems**:
- Runs via `/bin/sh -c` → **PID 1 is shell**, not your app
- Signals (SIGTERM) don't reach your app → graceful shutdown fails
- Variable expansion happens in shell (unpredictable)
- No proper signal handling

### ✅ Exec Form (ALWAYS USE)
```dockerfile
RUN ["apt-get", "update", "&&", "apt-get", "install", "-y", "curl"]
CMD ["python3", "app.py", "--port", "8080"]
ENTRYPOINT ["python3", "app.py"]
```

**Benefits**:
- **Your app = PID 1** → receives SIGTERM directly
- No shell parsing → predictable, secure
- Direct exec → faster startup

> **Exception**: `RUN` with complex shell logic (pipes, &&, ||) — use shell form but wrap in `["sh", "-c", "..."]` for explicitness.

---

## 2.3 Multi-Stage Builds: The Production Pattern

### Why Multi-Stage?

```
SINGLE STAGE (❌)                    MULTI-STAGE (✅)
┌─────────────────────────┐          ┌─────────────────────────┐
│ FROM node:20            │          │ # BUILDER STAGE         │
│ WORKDIR /app            │          │ FROM node:20 AS builder │
│ COPY package*.json ./   │          │ WORKDIR /app            │
│ RUN npm install         │◀──dev───▶│ COPY package*.json ./   │
│ COPY . .                │  deps    │ RUN npm ci              │
│ RUN npm run build       │          │ COPY . .                │
│ CMD ["node", "dist/"]   │          │ RUN npm run build       │
│                         │          │                         │
│ Image: ~1.2 GB          │          │ # RUNNER STAGE          │
│ Contains:               │          │ FROM node:20-alpine     │
│ - node_modules (dev)    │          │ WORKDIR /app            │
│ - TypeScript source     │          │ COPY --from=builder     │
│ - Build tools           │          │   /app/dist ./dist      │
│ - Test files            │          │ COPY --from=builder     │
│ - Git history           │          │   /app/node_modules     │
└─────────────────────────┘          │   ./node_modules        │
                                     │ USER node               │
                                     │ CMD ["node", "dist/"]   │
                                     │                         │
                                     │ Image: ~95 MB           │
                                     │ Contains:               │
                                     │ - Compiled JS only      │
                                     │ - Production deps only  │
                                     │ - Non-root user         │
                                     └─────────────────────────┘
```

### Complete Multi-Stage Templates

#### Node.js / TypeScript (Production)
```dockerfile
# syntax = docker/dockerfile:1.7
# ^ Enable BuildKit features (cache mounts, secret mounts, etc.)

# ============================================
# STAGE 1: Builder — Compile & Test
# ============================================
FROM node:20-alpine AS builder

# Install build dependencies (native modules, git for npm)
RUN apk add --no-cache python3 make g++ git

WORKDIR /app

# 1. Copy ONLY dependency manifests → cache layer
COPY package*.json ./
COPY tsconfig*.json ./

# 2. Install ALL deps (dev + prod) with cache mount
RUN --mount=type=cache,target=/root/.npm \
    npm ci --prefer-offline --no-audit

# 3. Copy source & build
COPY . .
RUN npm run build

# 4. Run tests in builder (fail fast)
RUN npm test

# 5. Prune dev dependencies for runner stage
RUN npm prune --production


# ============================================
# STAGE 2: Runner — Minimal Runtime
# ============================================
FROM node:20-alpine AS runner

# Security: non-root user (node user exists in node:alpine)
USER node

WORKDIR /app

# Copy only production artifacts
COPY --from=builder --chown=node:node /app/node_modules ./node_modules
COPY --from=builder --chown=node:node /app/dist ./dist
COPY --from=builder --chown=node:node /app/package.json ./

# Runtime config
ENV NODE_ENV=production
ENV PORT=3000

EXPOSE 3000

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD node -e "require('http').get('http://localhost:3000/health', (r) => { if (r.statusCode !== 200) process.exit(1) })"

CMD ["node", "dist/main.js"]
```

#### Go (Ultra-Minimal with Distroless)
```dockerfile
# syntax = docker/dockerfile:1.7

# ============================================
# STAGE 1: Builder — Compile Static Binary
# ============================================
FROM golang:1.22-alpine AS builder

# Build deps
RUN apk add --no-cache git make ca-certificates

WORKDIR /src

# Cache go modules
COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod \
    go mod download

# Build
COPY . .
RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=linux GOARCH=amd64 \
    go build -ldflags="-s -w" -o /app/server ./cmd/server


# ============================================
# STAGE 2: Runner — Distroless (No Shell, No Package Manager)
# ============================================
FROM gcr.io/distroless/static-debian12:nonroot AS runner

# Copy CA certs for HTTPS calls
COPY --from=builder /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/

# Copy binary
COPY --from=builder /app/server /server

# Non-root user (UID 65532 in distroless nonroot)
USER 65532:65532

EXPOSE 8080

ENTRYPOINT ["/server"]
```

#### Python (uv + Multi-Stage)
```dockerfile
# syntax = docker/dockerfile:1.7

# ============================================
# STAGE 1: Builder — Install deps with uv
# ============================================
FROM python:3.12-slim AS builder

# Install uv (fast Python package manager)
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

WORKDIR /app

# Cache pip/uv cache
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=cache,target=/root/.cache/pip \
    uv pip install --system --no-cache-dir --compile-bytecode \
    -r requirements.txt

COPY . .

# ============================================
# STAGE 2: Runner — Minimal Runtime
# ============================================
FROM python:3.12-slim AS runner

# Security: create non-root user
RUN groupadd -r app && useradd -r -g app -u 1000 app
USER app

WORKDIR /app

# Copy only installed packages + app code
COPY --from=builder --chown=app:app /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder --chown=app:app /app .

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

## 2.4 BuildKit Superpowers (docker/dockerfile:1.7+)

### Cache Mounts — Persist Package Caches Across Builds
```dockerfile
# NPM
RUN --mount=type=cache,target=/root/.npm \
    npm ci

# Go modules
RUN --mount=type=cache,target=/go/pkg/mod \
    go mod download

# Python pip
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt

# Apt (Debian/Ubuntu)
RUN --mount=type=cache,target=/var/cache/apt \
    --mount=type=cache,target=/var/lib/apt \
    apt-get update && apt-get install -y curl
```

### Secret Mounts — Build-Time Secrets (No Layer Leakage!)
```dockerfile
# syntax = docker/dockerfile:1.7

# At build time: docker build --secret id=npmrc,src=.npmrc .
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    npm ci

# For SSH keys (Git private repos)
RUN --mount=type=ssh \
    git clone git@github.com:org/private-repo.git
```

### SSH Mounts — Clone Private Repos During Build
```dockerfile
# Build: docker build --ssh default .
RUN --mount=type=ssh \
    git clone git@github.com:myorg/private-module.git
```

### Additional Contexts — Multiple Build Contexts
```dockerfile
# syntax = docker/dockerfile:1.7
# Build: docker build --build-context config=../shared-config .

FROM alpine
COPY --from=config /settings.yaml ./config.yaml
```

---

## 2.5 .dockerignore: The First Line of Defense

```dockerignore
# ============================================
# MANDATORY — Never send to daemon
# ============================================
.git
.gitignore
.dockerignore
.env
.env.*
*.env.local

# ============================================
# Build artifacts (regenerated in container)
# ============================================
node_modules
dist
build
*.pyc
__pycache__
.pytest_cache
.coverage
*.egg-info
target
bin
obj

# ============================================
# IDE/Editor
# ============================================
.vscode
.idea
*.swp
*.swo
*~

# ============================================
# Logs & Temp
# ============================================
*.log
logs
tmp
temp
*.tmp

# ============================================
# OS
# ============================================
.DS_Store
Thumbs.db

# ============================================
# Docker itself
# ============================================
docker-compose*.yml
Dockerfile*
*.dockerfile
```

**Test your .dockerignore**:
```bash
# See what gets sent to daemon
docker build --no-cache -t test . 2>&1 | grep "transferring context"
# Or use BuildKit's debug:
docker buildx build --no-cache --progress=plain . 2>&1 | grep "context"
```

---

## 2.6 Layer Caching: The Optimization Science

### Cache Invalidation Rules

```
Layer N invalidates → Layer N, N+1, N+2... ALL REBUILD
Layer N cached     → Layer N reused, N+1 checked next
```

### Optimal Ordering (Most Stable → Least Stable)

```dockerfile
# 1. BASE IMAGE (rarely changes)
FROM node:20-alpine

# 2. SYSTEM DEPENDENCIES (rarely changes)
RUN apk add --no-cache curl bash

# 3. PACKAGE MANAGERS CONFIG (rarely changes)
COPY package*.json ./
COPY yarn.lock ./

# 4. INSTALL DEPENDENCIES (changes when deps change)
RUN --mount=type=cache,target=/root/.npm npm ci

# 5. BUILD TOOLS CONFIG (rarely changes)
COPY tsconfig.json ./
COPY webpack.config.js ./

# 6. SOURCE CODE (changes frequently)
COPY src ./src

# 7. BUILD (depends on source)
RUN npm run build

# 8. RUNTIME CONFIG (rarely changes)
ENV NODE_ENV=production

# 9. USER (security, rarely changes)
USER node

# 10. ENTRYPOINT/CMD (rarely changes)
CMD ["node", "dist/main.js"]
```

### Cache Busting Techniques

```dockerfile
# Force rebuild from this point
ARG CACHE_BUST=1
RUN echo "Cache busted: $CACHE_BUST"

# Or use a changing file
COPY version.txt .  # Update version.txt to bust cache
```

---

## 2.7 Image Size Optimization Checklist

| Technique | Savings | Effort |
|-----------|---------|--------|
| Use `alpine` / `slim` / `distroless` base | 50-80% | Low |
| Multi-stage builds | 60-90% | Medium |
| `--mount=type=cache` for package managers | Build speed | Low |
| `npm ci --only=production` / `pip install --no-deps` | 30-50% | Low |
| Remove package manager cache in same RUN | 10-30% | Low |
| Combine RUN commands (&&) | Fewer layers | Low |
| `.dockerignore` node_modules, .git, dist | Context size | Low |
| Use `COPY --chown` instead of `RUN chown` | Layer size | Low |
| Distroless / scratch for static binaries | 90%+ | Medium |
| `docker-slim` / `dive` analysis | 20-40% | Medium |

### Analyze Your Image
```bash
# Install dive
docker run --rm -it -v /var/run/docker.sock:/var/run/docker.sock wagoodman/dive:latest myimage:tag

# Or docker-slim
docker-slim build --http-probe myimage:tag
```

---

## 2.8 Security-Hardened Dockerfile Patterns

### 1. Non-Root User (MANDATORY)
```dockerfile
# Option A: Base image has user (node, nginx, postgres)
USER node

# Option B: Create user
RUN groupadd -r app && useradd -r -g app -u 1000 app
USER app

# Option C: Distroless nonroot (UID 65532)
FROM gcr.io/distroless/static-debian12:nonroot
USER 65532:65532
```

### 2. Drop Capabilities (Runtime, but declare intent)
```dockerfile
# In docker-compose.yml or docker run:
# cap_drop: [ALL]
# cap_add: [NET_BIND_SERVICE]  # Only if binding < 1024
```

### 3. Read-Only Root Filesystem
```dockerfile
# In compose: read_only: true
# Writable dirs via tmpfs or volumes:
# tmpfs: /run --tmpfs /tmp --tmpfs /var/cache/nginx
```

### 4. No Shell in Final Image
```dockerfile
# Distroless / scratch have NO shell
# Attacker can't `docker exec -it sh`
```

### 5. Scan for Vulnerabilities
```bash
# Trivy (comprehensive)
trivy image myimage:tag

# Grype (Syft-based)
grype myimage:tag

# Docker Scout (built-in)
docker scout cves myimage:tag
```

---

## 2.9 Debugging Dockerfiles

### 1. Build with Progress Output
```bash
# Detailed layer-by-layer
docker build --progress=plain -t myapp .

# BuildKit debug
docker buildx build --progress=plain -t myapp .
```

### 2. Inspect Intermediate Containers
```bash
# Build fails at step 5? Run up to step 4:
docker build --target builder -t myapp:debug .

# Then explore
docker run --rm -it myapp:debug sh
```

### 3. Use `docker debug` (Docker 24+)
```bash
# Debug a running container
docker debug mycontainer

# Debug an image (starts shell with image FS)
docker debug myimage:tag
```

### 4. Export Layer Tarballs for Inspection
```bash
docker image save myimage:tag | tar -x -C /tmp/image-layers
# Explore /tmp/image-layers/<layer-digest>/
```

---

## 2.10 Anti-Patterns to Avoid

| ❌ Anti-Pattern | ✅ Correct |
|-----------------|------------|
| `FROM ubuntu` (huge) | `FROM alpine` / `FROM debian:slim` |
| `RUN apt-get update && apt-get install -y foo` (no cleanup) | `RUN apt-get update && apt-get install -y foo && rm -rf /var/lib/apt/lists/*` |
| `COPY . .` (ignores .dockerignore) | Explicit `COPY package*.json ./` then `COPY src ./src` |
| `RUN npm install` (no cache mount) | `RUN --mount=type=cache,target=/root/.npm npm ci` |
| `CMD npm start` (shell form) | `CMD ["npm", "start"]` |
| Running as root | `USER node` / `USER 1000` |
| `latest` tag in production | `v1.2.3` / `sha-abc123` |
| Single stage for compiled langs | Multi-stage (builder → distroless) |
| Secrets in image (ARG/ENV) | `--mount=type=secret` at build; env at runtime |
| No healthcheck | `HEALTHCHECK CMD ...` |

---

## 2.11 Complete Dockerfile Linter Rules (Hadolint)

```yaml
# .hadolint.yaml
ignored:
  - DL3008  # Pin versions in apt-get install (we use --no-cache)
  - DL3018  # Pin versions in apk add (we use --no-cache)
trustedRegistries:
  - docker.io
  - ghcr.io
  - gcr.io
```

```bash
# Run hadolint
hadolint Dockerfile

# Or in CI
docker run --rm -i hadolint/hadolint < Dockerfile
```

---

## 📚 Further Reading

- [Dockerfile Reference](https://docs.docker.com/engine/reference/builder/)
- [BuildKit Features](https://docs.docker.com/build/buildkit/)
- [Multi-Stage Builds](https://docs.docker.com/build/building/multi-stage/)
- [Distroless Images](https://github.com/GoogleContainerTools/distroless)
- [Docker Security Best Practices](https://docs.docker.com/engine/security/)

---

**Next**: [Module 03: Docker Compose Mastery →](./03-docker-compose.md)