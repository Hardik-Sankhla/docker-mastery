# Docker Mastery — Complete Learning Resource

> **A comprehensive, production-ready Docker knowledge base** — from fundamentals to advanced orchestration, security, and optimization.

---

## 📚 What's Included

### 12 Core Modules

| Module | Topic | Level |
|--------|-------|-------|
| [01](./docs/01-fundamentals.md) | Core Concepts & Mental Models | Foundation |
| [02](./docs/02-dockerfile-mastery.md) | Dockerfile: Writing, Optimizing, Debugging | Intermediate → Advanced |
| [03](./docs/03-docker-compose.md) | Docker Compose: Multi-Container Orchestration | Intermediate → Advanced |
| [04](./docs/04-networking.md) | Docker Networking Deep Dive | Advanced |
| [05](./docs/05-storage-volumes.md) | Storage, Volumes & Data Persistence | Advanced |
| [06](./docs/06-security.md) | Security Hardening & Best Practices | Advanced |
| [07](./docs/07-optimization.md) | Image Optimization & Build Performance | Advanced |
| [08](./docs/08-debugging.md) | Debugging, Profiling & Troubleshooting | Advanced |
| [09](./docs/09-ci-cd.md) | CI/CD Integration & Registry Management | Professional |
| [10](./docs/10-orchestration.md) | Swarm, Kubernetes & Production Deployment | Professional |
| [11](./docs/11-advanced-patterns.md) | Advanced Patterns & Anti-Patterns | Expert |
| [12](./docs/12-ecosystem.md) | Ecosystem Tools: BuildKit, Dive, Hadolint, etc. | Professional |

### 6 Cheatsheets

| File | Description |
|------|-------------|
| [CLI Reference](./cheatsheets/cli-reference.md) | Every docker/docker-compose command with flags |
| [Dockerfile Instructions](./cheatsheets/dockerfile-instructions.md) | All instructions with syntax, examples, gotchas |
| [Compose Spec](./cheatsheets/compose-spec.md) | Full v2/v3 schema reference |
| [Networking Commands](./cheatsheets/networking.md) | Network create, inspect, connect, DNS |
| [Security Checklist](./cheatsheets/security-checklist.md) | Production hardening checklist |
| [Optimization Checklist](./cheatsheets/optimization-checklist.md) | Image size, build speed, runtime perf |

### 5+ Example Projects

```
examples/
├── 01-hello-world/           # Minimal starting point
├── 02-multi-stage-node/      # Production Node.js multi-stage
├── 03-multi-stage-go/        # Production Go multi-stage (distroless)
├── 04-python-data-science/   # ML/DS with uv, CUDA (planned)
├── 05-microservices-compose/ # Full stack: API, DB, Cache, Proxy, Worker
├── 06-mono-repo/             # Multiple apps, shared libs (planned)
├── 07-security-hardened/     # Non-root, read-only, dropped caps (planned)
├── 08-buildkit-advanced/     # Cache mounts, secret mounts, SSH (planned)
├── 09-multi-arch/            # ARM64/AMD64 manifests (planned)
├── 10-kubernetes-ready/      # K8s manifests, Helm, Kustomize (planned)
└── 11-debugging-lab/         # Broken images to practice debugging (planned)
```

---

## 🚀 Quick Start

```bash
# Explore the guide
cd docker-mastery
ls docs/

# Run examples
cd examples/01-hello-world
docker build -t hello-world .
docker run -d -p 8080:8080 hello-world
curl http://localhost:8080

# Try multi-stage Node.js
cd ../02-multi-stage-node
docker build -t multi-stage-node .
docker run -d -p 3000:3000 multi-stage-node

# Try microservices stack
cd ../05-microservices-compose
cp .env.example .env
docker compose up -d --build
```

---

## 📖 Learning Path

### Phase 1: Foundation (Week 1)
- [01 Fundamentals](./docs/01-fundamentals.md) — Images, containers, layers, registry
- [02 Dockerfile Basics](./docs/02-dockerfile-mastery.md#essential-instructions) — FROM, WORKDIR, COPY, RUN, CMD

### Phase 2: Proficiency (Week 2-3)
- [02 Advanced Dockerfile](./docs/02-dockerfile-mastery.md#multi-stage-builds) — Multi-stage, BuildKit, caching strategies
- [03 Docker Compose](./docs/03-docker-compose.md) — Services, networks, volumes, healthchecks
- [04 Networking](./docs/04-networking.md) — Bridge, overlay, host, macvlan, DNS

### Phase 3: Production Ready (Week 4)
- [05 Storage](./docs/05-storage-volumes.md) — Bind mounts, named volumes, tmpfs, storage drivers
- [06 Security](./docs/06-security.md) — Non-root, capabilities, seccomp, AppArmor, signing
- [07 Optimization](./docs/07-optimization.md) — Layer caching, .dockerignore, squashing, distroless

### Phase 4: Expert (Week 5+)
- [08 Debugging](./docs/08-debugging.md) — docker debug, nsenter, ctop, profiling
- [09 CI/CD](./docs/09-ci-cd.md) — GitHub Actions, GitLab CI, multi-arch, SBOM
- [10 Orchestration](./docs/10-orchestration.md) — Swarm mode, Kubernetes basics
- [11 Patterns](./docs/11-advanced-patterns.md) — Sidecars, init containers, operators

---

## 🎯 Key Features

- **Evidence-based** — Every concept includes mental model → syntax → examples → gotchas → production patterns
- **Production-focused** — Security hardening, optimization, debugging, CI/CD integration
- **Complete coverage** — 12 modules, 6 cheatsheets, 5+ working examples
- **Certification aligned** — Maps to Docker Certified Associate (DCA), CNCF KCNA, CKA/CKAD
- **Reference quality** — Cheatsheets for quick lookup, examples for hands-on learning
- **Future-proof** — BuildKit, multi-arch, distroless, SLSA supply chain security

---

## 🔧 Prerequisites

- Docker Engine 24+ (with BuildKit)
- Docker Compose v2+
- Git
- Basic Linux command line knowledge

## 📄 License

MIT License — Use freely for learning, teaching, and commercial projects.

---

## 🤝 Contributing

See [CONTRIBUTING.md](./CONTRIBUTING.md) for guidelines.

---

> **Built for mastery.** Every concept includes: mental model → syntax → examples → gotchas → production patterns → debugging.