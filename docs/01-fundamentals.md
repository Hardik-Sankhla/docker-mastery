# Module 01: Docker Fundamentals — Core Concepts & Mental Models

> **Goal**: Build an unshakeable mental model of how Docker works under the hood. Every advanced topic builds on this.

---

## 1.1 The Big Picture: What Docker Actually Is

```
┌─────────────────────────────────────────────────────────────────┐
│                        DOCKER ENGINE                            │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐             │
│  │   Docker    │  │  Containerd │  │   Runc      │             │
│  │   Daemon    │──▶│  (Runtime)  │──▶│  (OCI Spec) │             │
│  │  (API)      │  │  + Shim     │  │  Runtime    │             │
│  └─────────────┘  └─────────────┘  └─────────────┘             │
│         │                │                │                      │
│         ▼                ▼                ▼                      │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │              LINUX KERNEL (Namespaces + Cgroups)        │   │
│  │  PID  NET  MNT  UTS  IPC  USER  CGROUP                  │   │
│  └─────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

**Key Insight**: Docker is **not** a VM. It's a **userspace tool** that configures Linux kernel primitives:
- **Namespaces** → Isolation (what you *see*)
- **Cgroups** → Resource limits (what you *can use*)

---

## 1.2 Core Objects Hierarchy

```
REGISTRY (Docker Hub, GHCR, ECR, Harbor)
       │
       ▼
┌──────────────────┐     docker pull / build
│   IMAGE          │◀──────────────────────────
│  (Layered FS)    │
│  ┌────────────┐  │
│  │ Layer N    │  │  Read-only layers (COPY, RUN, etc.)
│  ├────────────┤  │
│  │ Layer N-1  │  │
│  ├────────────┤  │
│  │ ...        │  │
│  ├────────────┤  │
│  │ Base Layer │  │  (FROM scratch / alpine / ubuntu)
│  └────────────┘  │
└──────────────────┘
       │
       ▼ docker run / create
┌──────────────────┐
│   CONTAINER      │
│  ┌────────────┐  │
│  │ RW Layer   │  │  Thin read-write layer (container-specific)
│  ├────────────┤  │
│  │ Image Layers     │  │  Shared read-only (copy-on-write)
│  └────────────┘  │
└──────────────────┘
```

---

## 1.3 Images: The Layered Filesystem

### How Layers Work

```dockerfile
# Each instruction = ONE layer (mostly)
FROM ubuntu:22.04          # Layer 1: Base OS (~78 MB)
RUN apt-get update         # Layer 2: Package cache (~25 MB)
RUN apt-get install -y curl # Layer 3: curl binary (~3 MB)
COPY app.py /app.py        # Layer 4: Your code (~1 KB)
CMD ["python3", "app.py"]  # Layer 5: Metadata only (0 bytes)
```

**Critical Rules**:
1. **Layers are immutable** — once created, never change
2. **Layers are shared** — 100 containers from same image = 1 copy of layers on disk
3. **Layer order matters** — put rarely-changing things first (caching!)
4. **Each layer = diff** — only stores *changes* from previous layer

### Image Manifest & Config

```bash
# Inspect image structure
docker image inspect nginx:alpine | jq '.[0].RootFS.Layers'
docker image history nginx:alpine --no-trunc
```

**Manifest v2 schema 2** (current standard):
- `manifest.json` — list of layer digests + config digest
- `config.json` — runtime config (ENV, ENTRYPOINT, CMD, WORKDIR, etc.)
- Layer tarballs — gzipped filesystem diffs

---

## 1.4 Containers: Runtime Instances

### Container Lifecycle

```
CREATED ──▶ RUNNING ──▶ PAUSED ──▶ RUNNING
   │           │           │
   │           ▼           │
   │        STOPPED ◀──────┘
   │           │
   ▼           ▼
REMOVED    (exited, can restart)
```

```bash
# Lifecycle commands
docker create  --name myapp nginx      # CREATED (no resources allocated)
docker start   myapp                   # RUNNING
docker pause   myapp                   # PAUSED (cgroups freezer)
docker unpause myapp                   # RUNNING
docker stop    myapp                   # STOPPED (SIGTERM → 10s → SIGKILL)
docker kill    myapp                   # STOPPED (SIGKILL immediate)
docker rm      myapp                   # REMOVED (gone forever)
```

### Container vs Process

```bash
# On host: see container processes
ps aux | grep nginx
# PID 12345 nginx: master process
# PID 12346 nginx: worker process

# Inside container: PID 1 is the ENTRYPOINT
docker exec -it myapp ps aux
# PID 1 nginx: master process
# PID 7 nginx: worker process
```

**Key**: Container PID 1 = your `ENTRYPOINT` process. It receives signals (SIGTERM on `docker stop`).

---

## 1.5 Storage Drivers: How Layers Stack

| Driver | Best For | Notes |
|--------|----------|-------|
| **overlay2** | **Default (Linux)** | Fast, stable, supports native diff |
| **btrfs** | Snapshots | Requires btrfs filesystem |
| **zfs** | Enterprise | Requires ZFS, heavy but powerful |
| **vfs** | Testing only | No copy-on-write, very slow |
| **windowsfilter** | Windows | Only on Windows containers |

```bash
# Check your driver
docker info | grep "Storage Driver"
```

---

## 1.6 Registry & Distribution

### Image Naming & Tags

```
[REGISTRY_HOST[:PORT]/]REPOSITORY[:TAG]

docker.io/library/ubuntu:22.04    # Official image (implicit docker.io/library)
ghcr.io/user/myapp:v1.2.3         # GitHub Container Registry
registry.example.com:5000/app:dev # Private registry with port
myapp:latest                      # Local only (no registry host)
```

**Tag Best Practices**:
- `latest` = **mutable pointer**, never use in production
- SemVer: `v1.2.3`, `v1.2`, `v1` (immutable, traceable)
- Git SHA: `sha-abc1234` (exact reproducibility)
- Date: `2024-01-15` (time-based)

### Manifest Lists (Multi-Arch)

```bash
# Single tag → multiple architectures
docker pull nginx:alpine  # Auto-selects arm64/amd64 based on host

# Inspect manifest list
docker manifest inspect nginx:alpine
```

---

## 1.7 The Build Process: BuildKit vs Legacy

```
┌────────────────────────────────────────────────────────────┐
│                    DOCKER BUILD                             │
│                                                             │
│  Dockerfile + Context (.dockerignore)                       │
│           │                                                 │
│           ▼                                                 │
│  ┌─────────────────────┐    ┌─────────────────────┐        │
│  │  LEGACY BUILDER     │    │     BUILDKIT        │        │
│  │  (docker build)     │    │  (DOCKER_BUILDKIT=1)│        │
│  ├─────────────────────┤    ├─────────────────────┤        │
│  │ • Sequential        │    │ • Parallel stages   │        │
│  │ • No cache mounts   │    │ • Cache mounts      │        │
│  │ • No secret mounts  │    │ • Secret mounts     │        │
│  │ • No SSH mounts     │    │ • SSH mounts        │        │
│  │ • Single platform   │    │ • Multi-platform    │        │
│  │ • No export control │    │ • Multiple outputs  │        │
│  └─────────────────────┘    └─────────────────────┘        │
│           │                                                 │
│           ▼                                                 │
│  Image Layers → Registry / Local Daemon                     │
└────────────────────────────────────────────────────────────┘
```

**Always use BuildKit**:
```bash
export DOCKER_BUILDKIT=1
docker build --no-cache -t myapp:latest .
# Or permanently in /etc/docker/daemon.json:
# { "features": { "buildkit": true } }
```

---

## 1.8 Essential Mental Models Checklist

- [ ] **Image ≠ Container** — Image is a template; container is a running instance
- [ ] **Layers are read-only** — Container adds a thin RW layer on top
- [ ] **Copy-on-write** — Writing to a layer file copies it to RW layer first
- [ ] **PID 1 matters** — Your ENTRYPOINT must handle signals properly
- [ ] **Build context** — Only files in context (minus .dockerignore) sent to daemon
- [ ] **Cache = layer reuse** — Change a line → that layer + all after rebuild
- [ ] **Multi-stage = throwaway build tools** — Final image only has runtime deps
- [ ] **Namespaces isolate, cgroups limit** — Two different kernel features

---

## 1.9 Hands-On Lab: Explore Internals

```bash
# 1. Pull and inspect
docker pull alpine:latest
docker image inspect alpine:latest | jq '.[0].RootFS'

# 2. Create container, don't start
docker create --name test alpine sleep infinity

# 3. Inspect container filesystem (merged view)
docker container inspect test | jq '.[0].GraphDriver.Data'

# 4. See the RW layer on host
ls -la /var/lib/docker/overlay2/$(docker inspect test --format '{{.GraphDriver.Data.WorkDir}}' | cut -d'/' -f4)/diff

# 5. Compare: image layers vs container RW layer
docker image history alpine:latest
docker diff test  # Shows changes in RW layer

# 6. Clean up
docker rm test
```

---

## 📚 Further Reading

- [Docker Engine Architecture](https://docs.docker.com/engine/architecture/)
- [OCI Image Spec](https://github.com/opencontainers/image-spec)
- [Linux Namespaces (man7.org)](https://man7.org/linux/man-pages/man7/namespaces.7.html)
- [Cgroups v2](https://docs.kernel.org/admin-guide/cgroup-v2.html)

---

**Next**: [Module 02: Dockerfile Mastery →](./02-dockerfile-mastery.md)