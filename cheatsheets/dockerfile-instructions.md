# Dockerfile Instructions Complete Reference

> **Every Dockerfile instruction with syntax, examples, and gotchas.**

---

## 📋 Instruction Quick Reference

| Instruction | Build-time | Runtime | Persists | Cacheable | Key Purpose |
|-------------|------------|---------|----------|-----------|-------------|
| `FROM` | ✅ | ✅ | ✅ | ✅ | Base image |
| `ARG` | ✅ | ❌ | ❌ | ✅ | Build-time variables |
| `ENV` | ✅ | ✅ | ✅ | ✅ | Environment variables |
| `WORKDIR` | ✅ | ✅ | ✅ | ✅ | Working directory |
| `COPY` | ✅ | ❌ | ✅ | ✅ | Copy from context |
| `ADD` | ✅ | ❌ | ✅ | ✅ | Copy + extract + fetch |
| `RUN` | ✅ | ❌ | ✅ | ✅ | Execute command |
| `CMD` | ❌ | ✅ | ✅ | ❌ | Default command |
| `ENTRYPOINT` | ❌ | ✅ | ✅ | ❌ | Main executable |
| `EXPOSE` | ❌ | ✅ | ✅ | ❌ | Document port |
| `VOLUME` | ❌ | ✅ | ✅ | ❌ | Mount point |
| `USER` | ✅ | ✅ | ✅ | ✅ | Switch user |
| `LABEL` | ✅ | ✅ | ✅ | ✅ | Metadata |
| `HEALTHCHECK` | ❌ | ✅ | ✅ | ❌ | Health probe |
| `ONBUILD` | ✅ (child) | ❌ | ✅ | ✅ | Trigger in child |
| `STOPSIGNAL` | ❌ | ✅ | ✅ | ❌ | Stop signal |
| `SHELL` | ✅ | ❌ | ✅ | ✅ | Default shell |

---

## 📝 Instruction Details

### FROM
```dockerfile
# Syntax
FROM [--platform=<platform>] <image>[:<tag>|@<digest>] [AS <name>]

# Examples
FROM node:20-alpine
FROM node:20-alpine AS builder
FROM --platform=linux/amd64 node:20-alpine
FROM scratch
FROM gcr.io/distroless/nodejs20-debian12:nonroot

# Gotchas
# - Must be first non-comment instruction
# - Use digests for reproducibility: node@sha256:...
# - AS name enables multi-stage COPY --from=name
```

### ARG
```dockerfile
# Syntax
ARG <name>[=<default_value>]

# Examples
ARG VERSION=1.0.0
ARG BUILD_DATE
ARG VCS_REF

# Usage
FROM node:${VERSION}-alpine
LABEL version=${VERSION}

# Pass at build
# docker build --build-arg VERSION=2.0.0 .

# Gotchas
# - Only available at build time (not in container)
# - Can appear before FROM (for FROM variable)
# - Override with --build-arg
# - Not secret-safe (visible in history) — use secret mounts instead
```

### ENV
```dockerfile
# Syntax
ENV <key>=<value> ...
ENV <key> <value>

# Examples
ENV NODE_ENV=production
ENV PORT=3000 APP_NAME=myapp
ENV PATH="/app/node_modules/.bin:${PATH}"

# Gotchas
# - Persists in image AND container
# - Override at runtime: docker run -e NODE_ENV=development
# - Shell expansion happens at runtime (not build time)
# - Use for configuration, not secrets
```

### WORKDIR
```dockerfile
# Syntax
WORKDIR /path/to/dir

# Examples
WORKDIR /app
WORKDIR /usr/src/app

# Gotchas
# - Creates directory if missing
# - Persists across layers (unlike RUN cd)
# - Relative paths resolve from WORKDIR
# - Can use multiple times (each changes cwd)
```

### COPY
```dockerfile
# Syntax
COPY [--chown=<user>:<group>] [--chmod=<perms>] <src>... <dest>
COPY [--from=<stage>] <src>... <dest>

# Examples
COPY package*.json ./
COPY --chown=node:node src/ ./src/
COPY --chmod=0755 scripts/ ./scripts/
COPY --from=builder /app/dist ./dist
COPY --from=builder /app/node_modules ./node_modules

# Gotchas
# - Respects .dockerignore
# - Creates dest directory if missing
# - COPY src/ dest/ copies CONTENTS of src
# - COPY src dest/ copies src directory itself
# - --from=stage for multi-stage
# - Preferred over ADD for local files
```

### ADD
```dockerfile
# Syntax
ADD [--chown=<user>:<group>] [--chmod=<perms>] <src>... <dest>

# Examples
ADD archive.tar.gz /app/
ADD https://example.com/file.txt /app/file.txt
ADD --chown=node:node src/ ./src/

# Gotchas
# - Auto-extracts local .tar, .tar.gz, .tgz, .bz2, .xz
# - Fetches remote URLs (not recommended — use RUN curl)
# - Unpredictable behavior with URLs
# - Use COPY for local files, RUN curl for remote
```

### RUN
```dockerfile
# Syntax (Shell form)
RUN <command>

# Syntax (Exec form) - PREFERRED
RUN ["executable", "param1", "param2"]

# Examples
RUN apt-get update && apt-get install -y curl && rm -rf /var/lib/apt/lists/*
RUN ["npm", "ci"]
RUN --mount=type=cache,target=/root/.npm npm ci
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc npm ci
RUN --mount=type=ssh git clone git@github.com:org/repo.git

# Gotchas
# - Each RUN = new layer
# - Combine with && to reduce layers
# - Clean up in same RUN (apt cache, npm cache)
# - Use cache mounts for package managers
# - Exec form doesn't invoke shell (no &&, |, >)
# - For complex shell: RUN ["sh", "-c", "cmd1 && cmd2"]
```

### CMD
```dockerfile
# Syntax (Exec form) - PREFERRED
CMD ["executable", "param1", "param2"]

# Syntax (Shell form)
CMD command param1 param2

# Syntax (As ENTRYPOINT args)
CMD ["param1", "param2"]

# Examples
CMD ["node", "dist/main.js"]
CMD ["--port", "3000"]  # Args to ENTRYPOINT

# Gotchas
# - Only ONE CMD allowed (last wins)
# - Overridden by docker run command
# - Exec form: direct exec, no shell
# - Shell form: runs via /bin/sh -c
# - If ENTRYPOINT exists, CMD = default args
```

### ENTRYPOINT
```dockerfile
# Syntax (Exec form) - PREFERRED
ENTRYPOINT ["executable", "param1", "param2"]

# Syntax (Shell form)
ENTRYPOINT command param1 param2

# Examples
ENTRYPOINT ["node", "dist/main.js"]
ENTRYPOINT ["docker-entrypoint.sh"]
ENTRYPOINT ["nginx"]  # CMD provides args: CMD ["-g", "daemon off;"]

# Gotchas
# - Only ONE ENTRYPOINT allowed (last wins)
# - Exec form: PID 1 = your app (receives signals)
# - Shell form: PID 1 = shell (signals lost)
# - Override with --entrypoint
# - Combine with CMD for default args
```

### ENTRYPOINT + CMD Pattern
```dockerfile
# Best practice: ENTRYPOINT = executable, CMD = default args
ENTRYPOINT ["nginx"]
CMD ["-g", "daemon off;"]

# User can override:
# docker run myimage -t          # nginx -t (test config)
# docker run myimage -g "..."    # nginx -g "..." (custom daemon args)
```

### EXPOSE
```dockerfile
# Syntax
EXPOSE <port> [<port>/<protocol>...]

# Examples
EXPOSE 8080
EXPOSE 80/tcp 443/tcp 53/udp

# Gotchas
# - DOCUMENTATION ONLY — does NOT publish ports
# - Publish with docker run -p or compose ports
# - Useful for inter-container communication (compose expose)
```

### VOLUME
```dockerfile
# Syntax
VOLUME ["/path/to/dir", "/another/path"]

# Examples
VOLUME /var/lib/postgresql/data
VOLUME ["/data", "/config"]

# Gotchas
# - Creates anonymous volume at runtime
# - Cannot specify host path (use -v at runtime)
# - Data persists after container removal
# - Hard to backup/manage — prefer named volumes in compose
```

### USER
```dockerfile
# Syntax
USER <user>[:<group>]
USER <uid>[:<gid>]

# Examples
USER node
USER 1000:1000
USER app:app

# Gotchas
# - Affects subsequent RUN, CMD, ENTRYPOINT
# - User must exist in image
# - Create in Dockerfile: RUN useradd -r -u 1000 app
# - Distroless nonroot: USER 65532:65532
# - Switch back to root for install: USER root ... USER app
```

### LABEL
```dockerfile
# Syntax
LABEL <key>=<value> <key>=<value>...

# Examples
LABEL maintainer="user@example.com"
LABEL org.opencontainers.image.title="My App"
LABEL org.opencontainers.image.version="1.0.0"
LABEL org.opencontainers.image.source="https://github.com/user/repo"
LABEL org.opencontainers.image.created="2024-01-15T10:00:00Z"

# Gotchas
# - Use OCI standard labels (org.opencontainers.image.*)
# - Multiple LABELs = multiple layers (combine)
# - View with: docker inspect --format '{{json .Config.Labels}}' image
```

### HEALTHCHECK
```dockerfile
# Syntax
HEALTHCHECK [OPTIONS] CMD command
HEALTHCHECK NONE

# Options
# --interval=30s (default)
# --timeout=30s (default)
# --start-period=0s (default)
# --retries=3 (default)

# Examples
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD curl -f http://localhost:3000/health || exit 1

HEALTHCHECK --interval=10s --timeout=5s --retries=5 \
  CMD pg_isready -U postgres || exit 1

HEALTHCHECK NONE  # Disable inherited healthcheck

# Gotchas
# - Only ONE HEALTHCHECK (last wins)
# - Runs inside container (localhost = container)
# - Exit code: 0=healthy, 1=unhealthy, 2=reserved
# - Status: starting → healthy/unhealthy
# - Docker doesn't restart on unhealthy (use orchestrator)
```

### ONBUILD
```dockerfile
# Syntax
ONBUILD <INSTRUCTION>

# Examples
ONBUILD COPY package*.json ./
ONBUILD RUN npm ci
ONBUILD COPY . .
ONBUILD RUN npm run build

# Gotchas
# - Triggers in CHILD builds (when this image is FROM)
# - Useful for base images (e.g., node:20-onbuild)
# - Not executed in current build
# - Can have multiple ONBUILD
# - Executes in order after child's FROM
```

### STOPSIGNAL
```dockerfile
# Syntax
STOPSIGNAL signal

# Examples
STOPSIGNAL SIGTERM  # Default
STOPSIGNAL SIGKILL
STOPSIGNAL SIGQUIT

# Gotchas
# - Signal sent on docker stop
# - Default: SIGTERM (10s timeout then SIGKILL)
# - App must handle signal for graceful shutdown
```

### SHELL
```dockerfile
# Syntax
SHELL ["executable", "parameters"]

# Examples
SHELL ["/bin/bash", "-c"]
SHELL ["pwsh", "-c"]  # PowerShell

# Gotchas
# - Changes default shell for RUN, CMD, ENTRYPOINT (shell form)
# - Default: ["/bin/sh", "-c"] (Linux) or ["cmd", "/S", "/C"] (Windows)
# - Use exec form instead of changing SHELL
```

---

## 🔧 BuildKit-Specific (docker/dockerfile:1.7+)

```dockerfile
# syntax = docker/dockerfile:1.7

# Cache mount
RUN --mount=type=cache,target=/root/.npm npm ci

# Secret mount
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc npm ci

# SSH mount
RUN --mount=type=ssh git clone git@github.com:org/repo.git

# Additional context
COPY --from=config /settings.yaml ./config.yaml

# Build args with default
ARG VERSION=latest

# Target platform
FROM --platform=$BUILDPLATFORM golang:1.22-alpine
ARG TARGETOS
ARG TARGETARCH
RUN GOOS=$TARGETOS GOARCH=$TARGETARCH go build -o /app/server .
```

---

## ⚡ Best Practices Summary

| Do | Don't |
|----|-------|
| Use exec form for CMD/ENTRYPOINT/RUN | Use shell form |
| Pin base image digests | Use `latest` tag |
| Combine RUN commands with && | Multiple RUN for same logical step |
| Use cache mounts for package managers | Re-download packages every build |
| Copy package files before source | COPY . . early |
| Use multi-stage builds | Single stage with build tools |
| Create non-root user | Run as root |
| Add health checks | Skip health checks |
| Use .dockerignore | Send node_modules, .git to daemon |
| Use secret mounts for secrets | Put secrets in ENV/ARG |
| Label with OCI standard labels | Skip labels |

---

## 🐛 Common Gotchas

| Issue | Cause | Fix |
|-------|-------|-----|
| `COPY failed: no such file` | Path wrong or .dockerignore | Check context and .dockerignore |
| `permission denied` | User doesn't own files | COPY --chown or RUN chown |
| `command not found` | Binary not in PATH | Use full path or install |
| `signal not received` | Shell form ENTRYPOINT | Use exec form |
| `cache not working` | Layer invalidated | Check order, use cache mounts |
| `image huge` | Dev deps, build tools in final | Multi-stage, distroless |
| `health check fails` | Wrong endpoint/port | Test manually in container |
| `build hangs` | Network/download in RUN | Check connectivity, use cache |