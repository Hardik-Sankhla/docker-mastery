# Module 07: Image Optimization & Build Performance

> **Goal**: Build images that are tiny, fast to build, and fast to pull. Master BuildKit, caching, multi-arch, and analysis tools.

---

## 7.1 Optimization Mental Model

```
┌─────────────────────────────────────────────────────────────────┐
│                    OPTIMIZATION PILLARS                         │
│                                                                 │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐             │
│  │    SIZE     │  │    SPEED    │  │  CORRECTNESS│             │
│  ├─────────────┤  ├─────────────┤  ├─────────────┤             │
│  │ • Base img  │  │ • Cache     │  │ • Reproduc- │             │
│  │ • Layers    │  │ • Parallel  │  │   ibility   │             │
│  │ • Deps      │  │ • Context   │  │ • Security  │             │
│  │ • Artifacts │  │ • Mounts    │  │ • Metadata  │             │
│  └─────────────┘  └─────────────┘  └─────────────┘             │
│         │               │               │                        │
│         └───────────────┼───────────────┘                        │
│                         ▼                                        │
│              ┌─────────────────┐                                 │
│              │   BUILDKIT      │                                 │
│              │  (The Engine)   │                                 │
│              └─────────────────┘                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## 7.2 Base Image Selection: Size Comparison

| Base Image | Size | Package Manager | Shell | Glibc/Musl | Use Case |
|------------|------|-----------------|-------|------------|----------|
| `ubuntu:22.04` | ~78 MB | apt | bash | glibc | General, legacy |
| `debian:12-slim` | ~40 MB | apt | bash | glibc | Smaller Debian |
| `alpine:3.19` | ~7 MB | apk | ash | **musl** | **Default choice** |
| `node:20-alpine` | ~45 MB | apk + npm | ash | musl | Node apps |
| `python:3.12-alpine` | ~50 MB | apk + pip | ash | musl | Python apps |
| `golang:1.22-alpine` | ~130 MB | apk + go | ash | musl | Go build |
| `gcr.io/distroless/static-debian12` | ~3 MB | **none** | **none** | glibc | **Static binaries** |
| `gcr.io/distroless/nodejs20-debian12` | ~25 MB | **none** | **none** | glibc | Node runtime |
| `gcr.io/distroless/python3-debian12` | ~20 MB | **none** | **none** | glibc | Python runtime |
| `scratch` | **0 bytes** | **none** | **none** | N/A | **Static only** |

**Alpine Gotchas** (musl libc):
- Some npm packages need glibc → use `node:20-slim` or `node:20`
- Python wheels may not exist → compile from source (slow)
- DNS resolver differences → `RUN echo "hosts: files dns" > /etc/nsswitch.conf`

---

## 7.3 Layer Optimization: The Science

### Combine RUN Commands

```dockerfile
# ❌ BAD: 4 layers, apt cache in layer 2
RUN apt-get update
RUN apt-get install -y curl
RUN apt-get install -y git
RUN rm -rf /var/lib/apt/lists/*

# ✅ GOOD: 1 layer, cleaned up
RUN apt-get update && apt-get install -y curl git && rm -rf /var/lib/apt/lists/*

# ✅ BEST: Cache mount, no cleanup needed
RUN --mount=type=cache,target=/var/cache/apt \
    --mount=type=cache,target=/var/lib/apt \
    apt-get update && apt-get install -y curl git
```

### Order by Change Frequency

```dockerfile
# 1. Base (never changes)
FROM node:20-alpine

# 2. System deps (rarely)
RUN apk add --no-cache curl bash

# 3. Package manager config (rarely)
COPY package*.json ./

# 4. Install deps (changes with deps)
RUN --mount=type=cache,target=/root/.npm npm ci

# 5. Build config (rarely)
COPY tsconfig.json ./

# 6. Source code (frequently)
COPY src ./src

# 7. Build (depends on source)
RUN npm run build

# 8. Runtime config (rarely)
ENV NODE_ENV=production

# 9. User (rarely)
USER node

# 10. Entrypoint (rarely)
CMD ["node", "dist/main.js"]
```

### .dockerignore: Reduce Build Context

```dockerignore
# Critical - never send to daemon
.git
.gitignore
.dockerignore
.env
.env.*

# Build artifacts (regenerated in container)
node_modules
dist
build
*.pyc
__pycache__
.pytest_cache
.coverage
*.egg-info
target

# IDE
.vscode
.idea
*.swp

# Logs
*.log
logs

# OS
.DS_Store
Thumbs.db

# Test/coverage
coverage
.nyc_output

# Docker
docker-compose*.yml
Dockerfile*
*.dockerfile
```

**Test context size**:
```bash
docker build --no-cache -t test . 2>&1 | grep "transferring context"
# Or BuildKit:
docker buildx build --no-cache --progress=plain . 2>&1 | grep "context"
```

---

## 7.4 BuildKit Cache Mounts: The Game Changer

### Package Manager Caches

```dockerfile
# syntax = docker/dockerfile:1.7

# NPM
RUN --mount=type=cache,target=/root/.npm \
    npm ci

# Yarn
RUN --mount=type=cache,target=/root/.yarn \
    yarn install --frozen-lockfile

# pnpm
RUN --mount=type=cache,target=/root/.pnpm-store \
    pnpm install --frozen-lockfile

# Go modules
RUN --mount=type=cache,target=/go/pkg/mod \
    go mod download

# Python pip
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt

# uv (fast Python)
RUN --mount=type=cache,target=/root/.cache/uv \
    uv pip install --system -r requirements.txt

# Apt (Debian/Ubuntu)
RUN --mount=type=cache,target=/var/cache/apt \
    --mount=type=cache,target=/var/lib/apt \
    apt-get update && apt-get install -y curl git

# Apk (Alpine)
RUN --mount=type=cache,target=/var/cache/apk \
    apk add --no-cache curl git

# Cargo (Rust)
RUN --mount=type=cache,target=/usr/local/cargo/registry \
    --mount=type=cache,target=/app/target \
    cargo build --release
```

### Build Cache (Compilation Artifacts)

```dockerfile
# Go
RUN --mount=type=cache,target=/root/.cache/go-build \
    --mount=type=cache,target=/go/pkg/mod \
    CGO_ENABLED=0 go build -o /app/server .

# Rust
RUN --mount=type=cache,target=/app/target \
    cargo build --release

# Node (TypeScript)
RUN --mount=type=cache,target=/root/.cache/typescript \
    npx tsc
```

---

## 7.5 Multi-Architecture Builds

### Buildx Setup

```bash
# Create builder
docker buildx create --name multiarch --driver docker-container --use --bootstrap

# Verify
docker buildx ls
docker buildx inspect --bootstrap
```

### Multi-Arch Build & Push

```bash
# Build and push multi-arch manifest
docker buildx build \
  --platform linux/amd64,linux/arm64,linux/arm/v7 \
  --tag myregistry.com/myapp:v1.0.0 \
  --push \
  .

# Build locally (load to daemon - single arch only)
docker buildx build \
  --platform linux/amd64 \
  --tag myapp:local \
  --load \
  .
```

### Platform-Specific Logic

```dockerfile
# syntax = docker/dockerfile:1.7

# Platform-specific base
FROM --platform=$BUILDPLATFORM golang:1.22-alpine AS builder

# Build for target platform
ARG TARGETOS
ARG TARGETARCH
ARG TARGETVARIANT

RUN --mount=type=cache,target=/go/pkg/mod \
    --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -o /app/server .

# Runner: use platform-specific distroless
FROM --platform=$TARGETPLATFORM gcr.io/distroless/static-debian12
COPY --from=builder /app/server /server
ENTRYPOINT ["/server"]
```

### QEMU for Cross-Compilation

```bash
# Install QEMU (for non-native builds)
docker run --rm --privileged multiarch/qemu-user-static --reset -p yes

# Or use tonistiigi/binfmt
docker run --rm --privileged tonistiigi/binfmt --install all
```

---

## 7.6 Image Analysis Tools

### Dive (Layer Analysis)

```bash
# Interactive TUI
docker run --rm -it \
  -v /var/run/docker.sock:/var/run/docker.sock \
  wagoodman/dive:latest myimage:tag

# CI mode
docker run --rm \
  -v /var/run/docker.sock:/var/run/docker.sock \
  wagoodman/dive:latest myimage:tag \
  --ci
```

### Docker Slim (Automatic Minification)

```bash
# Analyze & minify
docker-slim build --http-probe myimage:tag

# Creates myimage.slim - typically 30-50% smaller
# Preserves functionality via dynamic analysis
```

### Syft + Grype (SBOM + Vulnerabilities)

```bash
# SBOM
syft myimage:tag -o spdx-json=sbom.spdx.json
syft myimage:tag -o cyclonedx-json=sbom.cdx.json

# Vulnerabilities
grype myimage:tag
grype myimage:tag -o json > vulns.json
```

### Container Structure Test

```yaml
# test.yaml
schemaVersion: "2.0.0"
fileExistenceTests:
  - name: "Binary exists"
    path: "/server"
    shouldExist: true
    permissions: "-rwxr-xr-x"
    uid: 65532
    gid: 65532
fileContentTests:
  - name: "Config has correct port"
    path: "/etc/app/config.yaml"
    expectedContents: ["port: 8080"]
commandTests:
  - name: "Binary runs"
    command: "/server"
    args: ["--version"]
    expectedOutput: ["v1.0.0"]
    expectedExitCode: 0
```

```bash
container-structure-test test --image myimage:tag --config test.yaml
```

---

## 7.7 Build Performance Optimization

### Parallel Stages (BuildKit Auto)

```dockerfile
# syntax = docker/dockerfile:1.7

# These run IN PARALLEL (independent stages)
FROM node:20-alpine AS frontend-builder
WORKDIR /app
COPY frontend/package*.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY frontend/ ./
RUN npm run build

FROM golang:1.22-alpine AS backend-builder
WORKDIR /src
COPY backend/go.mod backend/go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod go mod download
COPY backend/ ./
RUN CGO_ENABLED=0 go build -o /app/server .

# Final stage combines both
FROM gcr.io/distroless/static-debian12
COPY --from=frontend-builder /app/dist /static
COPY --from=backend-builder /app/server /server
ENTRYPOINT ["/server"]
```

### Cache From Remote Registry

```bash
# Use remote cache
docker buildx build \
  --cache-from type=registry,ref=myregistry.com/myapp:cache \
  --cache-to type=registry,ref=myregistry.com/myapp:cache,mode=max \
  --push \
  -t myregistry.com/myapp:v1.0.0 \
  .

# GitHub Actions cache
docker buildx build \
  --cache-from type=gha \
  --cache-to type=gha,mode=max \
  .
```

### Build Context Optimization

```bash
# Use .dockerignore (see above)

# For monorepos: build from subdirectory
docker build -f apps/api/Dockerfile apps/api/

# Or use additional contexts (BuildKit)
# syntax = docker/dockerfile:1.7
# docker build --build-context shared=../shared .
COPY --from=shared /config.yaml ./config.yaml
```

---

## 7.8 Reproducible Builds

### Fixed Base Digests

```dockerfile
# Pin to digest (immutable)
FROM node@sha256:a1b2c3d4e5f67890...

# Or use Renovate/Dependabot to update
```

### Deterministic Timestamps

```dockerfile
# SOURCE_DATE_EPOCH for reproducible layers
ARG SOURCE_DATE_EPOCH
ENV SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH:-0}

# In RUN commands:
RUN --mount=type=cache,target=/root/.npm \
    SOURCE_DATE_EPOCH=$SOURCE_DATE_EPOCH npm ci
```

### Build Args for Versioning

```dockerfile
ARG VERSION=dev
ARG BUILD_DATE
ARG VCS_REF

LABEL org.opencontainers.image.version=$VERSION \
      org.opencontainers.image.created=$BUILD_DATE \
      org.opencontainers.image.revision=$VCS_REF \
      org.opencontainers.image.source="https://github.com/user/repo"
```

```bash
docker build \
  --build-arg VERSION=$(git describe --tags) \
  --build-arg BUILD_DATE=$(date -u +%Y-%m-%dT%H:%M:%SZ) \
  --build-arg VCS_REF=$(git rev-parse HEAD) \
  -t myapp:latest .
```

---

## 7.9 Production Optimization Checklist

| Check | Tool/Method | Target |
|-------|-------------|--------|
| Base image minimal | `docker image ls` | < 50 MB base |
| No dev dependencies | `dive` / `docker-slim` | 0 dev deps |
| Single RUN for installs | Dockerfile review | 1 layer |
| Cache mounts used | Dockerfile review | All pkg managers |
| Multi-stage used | Dockerfile review | Builder → runner |
| Non-root user | `docker inspect` | UID > 0 |
| Read-only rootfs | Compose/runtime | `read_only: true` |
| Dropped capabilities | Compose/runtime | `cap_drop: [ALL]` |
| Resource limits | Compose/runtime | CPU + RAM |
| Health check | Dockerfile/Compose | HTTP/TCP check |
| SBOM generated | `syft` | SPDX/CycloneDX |
| Signed image | `cosign` | Keyless/OIDC |
| Multi-arch manifest | `docker buildx` | amd64 + arm64 |
| Vulnerability scan | `trivy` / `grype` | 0 CRITICAL |

---

## 📚 Further Reading

- [BuildKit Features](https://docs.docker.com/build/buildkit/)
- [Multi-Arch Builds](https://docs.docker.com/build/building/multi-platform/)
- [Dive](https://github.com/wagoodman/dive)
- [Docker Slim](https://github.com/docker-slim/docker-slim)
- [Reproducible Builds](https://reproducible-builds.org/docs/container-images/)

---

**Next**: [Module 08: Debugging, Profiling & Troubleshooting →](./08-debugging.md)