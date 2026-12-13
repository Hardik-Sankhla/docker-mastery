# Module 06: Security Hardening & Best Practices

> **Goal**: Build containers that withstand attack. Cover: least privilege, supply chain, runtime security, compliance.

---

## 6.1 Security Mental Model

```
┌─────────────────────────────────────────────────────────────────┐
│                    DEFENSE IN DEPTH                             │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  HOST                                                    │   │
│  │  ├─ Kernel hardening (grsecurity, SELinux, AppArmor)   │   │
│  │  ├─ Docker daemon config (TLS, authz, userns)          │   │
│  │  └─ Runtime security (Falco, Tetragon, tracee)         │   │
│  └─────────────────────────────────────────────────────────┘   │
│                              │                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  IMAGE                                                   │   │
│  │  ├─ Base image (distroless, minimal, signed)           │   │
│  │  ├─ Build pipeline (SBOM, signing, scanning)           │   │
│  │  └─ Dependencies (pinned, verified, minimal)           │   │
│  └─────────────────────────────────────────────────────────┘   │
│                              │                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  RUNTIME                                                 │   │
│  │  ├─ Non-root user (UID > 0)                            │   │
│  │  ├─ Dropped capabilities (CAP_DROP ALL)                │   │
│  │  ├─ Read-only root filesystem                          │   │
│  │  ├─ No new privileges                                  │   │
│  │  ├─ Seccomp / AppArmor profiles                        │   │
│  │  └─ Resource limits (CPU, memory, pids)                │   │
│  └─────────────────────────────────────────────────────────┘   │
│                              │                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  NETWORK                                                 │   │
│  │  ├─ Network segmentation                               │   │
│  │  ├─ mTLS between services                              │   │
│  │  ├─ Ingress/egress policies                            │   │
│  │  └─ Zero trust                                         │   │
│  └─────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

---

## 6.2 Image Security: Supply Chain

### Base Image Selection

```dockerfile
# ❌ BAD: Large, unmaintained, many CVEs
FROM ubuntu:latest

# ⚠️ BETTER: Slim but still has package manager
FROM node:20-slim

# ✅ GOOD: Alpine (small, musl libc)
FROM node:20-alpine

# ✅ BEST: Distroless (no shell, no package manager, minimal)
FROM gcr.io/distroless/nodejs20-debian12

# ✅ BEST: Scratch (static binary only)
FROM scratch
COPY ./server /
```

### Pin Digests (Immutable)

```dockerfile
# ❌ Mutable tag
FROM node:20-alpine

# ✅ Immutable digest
FROM node@sha256:a1b2c3d4e5f6...
```

### Scan Every Build

```bash
# Trivy (comprehensive: OS + language packages)
trivy image --severity HIGH,CRITICAL myimage:tag

# Grype (Syft-based, fast)
grype myimage:tag

# Docker Scout (built-in)
docker scout cves myimage:tag
docker scout recommendations myimage:tag

# In CI: fail on critical
trivy image --exit-code 1 --severity CRITICAL myimage:tag
```

### Sign & Verify Images

```bash
# Sign with cosign (keyless/OIDC)
cosign sign --yes myregistry.com/myimage:v1.0.0

# Verify
cosign verify myregistry.com/myimage:v1.0.0 \
  --certificate-identity-regexp ".*" \
  --certificate-oidc-issuer-regexp ".*"

# Attach SBOM
cosign attach sbom --sbom $(syft myimage:tag -o spdx-json= sbom.spdx.json) myimage:tag
```

### Generate SBOM (Software Bill of Materials)

```bash
# Syft (best CLI)
syft myimage:tag -o spdx-json=sbom.spdx.json
syft myimage:tag -o cyclonedx-json=sbom.cdx.json
syft myimage:tag -o table

# In Dockerfile (BuildKit)
# syntax = docker/dockerfile:1.7
FROM node:20-alpine
RUN --mount=type=cache,target=/root/.npm npm ci
# SBOM generated automatically with `docker buildx build --sbom=true`
```

---

## 6.3 Runtime Hardening: The Production Checklist

### Dockerfile Hardening

```dockerfile
# syntax = docker/dockerfile:1.7

# 1. Non-root user (MANDATORY)
FROM gcr.io/distroless/nodejs20-debian12:nonroot
# OR create user:
RUN groupadd -r app && useradd -r -g app -u 1000 app
USER app

# 2. Read-only root filesystem
# Set in runtime (compose/runtime), not Dockerfile

# 3. Drop ALL capabilities, add only needed
# Runtime: --cap-drop=ALL --cap-add=NET_BIND_SERVICE

# 4. No new privileges
# Runtime: --security-opt no-new-privileges:true

# 5. Seccomp profile (custom)
# Runtime: --security-opt seccomp=/path/to/profile.json

# 6. AppArmor profile
# Runtime: --security-opt apparmor=docker-myprofile

# 7. Resource limits
# Runtime: --cpus=0.5 --memory=512m --pids-limit=100

# 8. Health check (liveness)
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD node -e "require('http').get('http://localhost:3000/health', (r) => { if (r.statusCode !== 200) process.exit(1) })"

# 9. Explicit working directory
WORKDIR /app

# 10. No secrets in image (use runtime secrets)
```

### Compose Runtime Security

```yaml
services:
  api:
    image: myapp:latest
    # 1. Non-root
    user: "1000:1000"
    
    # 2. Read-only root FS
    read_only: true
    # Writable dirs via tmpfs
    tmpfs:
      - /run:size=50m
      - /tmp:size=100m
      - /var/cache/nginx:size=50m
    
    # 3. Capabilities
    cap_drop:
      - ALL
    cap_add:
      - NET_BIND_SERVICE  # Only if binding < 1024
    
    # 4. Security options
    security_opt:
      - no-new-privileges:true
      - seccomp:./seccomp-profile.json
      # - apparmor:docker-myprofile
    
    # 5. Resource limits
    deploy:
      resources:
        limits:
          cpus: "0.5"
          memory: 512M
        reservations:
          cpus: "0.25"
          memory: 256M
    
    # 6. Network isolation
    networks:
      - backend_only  # Internal network, no internet
    
    # 7. Secrets (not env vars)
    secrets:
      - db_password
      - api_key
    
    # 8. Logging (no sensitive data)
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"
    
    # 9. PID limit (prevent fork bombs)
    pids_limit: 100

secrets:
  db_password:
    external: true
  api_key:
    external: true

networks:
  backend_only:
    internal: true  # No outbound internet
```

### Custom Seccomp Profile

```json
// seccomp-profile.json
{
  "defaultAction": "SCMP_ACT_ERRNO",
  "architectures": ["SCMP_ARCH_X86_64", "SCMP_ARCH_X86", "SCMP_ARCH_ARM64"],
  "syscalls": [
    { "names": ["read", "write", "open", "close", "stat", "fstat", "lstat", "poll", "epoll_wait", "epoll_ctl", "epoll_create1", "futex", "nanosleep", "clock_gettime", "getpid", "getuid", "getgid", "geteuid", "getegid", "rt_sigaction", "rt_sigprocmask", "rt_sigreturn", "sigaltstack", "ioctl", "pread64", "pwrite64", "readv", "writev", "access", "pipe", "select", "sched_yield", "mmap", "munmap", "mprotect", "madvise", "brk", "rt_sigpending", "rt_sigtimedwait", "socket", "connect", "accept", "sendto", "recvfrom", "sendmsg", "recvmsg", "shutdown", "bind", "listen", "getsockname", "getpeername", "socketpair", "setsockopt", "getsockopt", "clone", "fork", "vfork", "execve", "exit", "wait4", "kill", "uname", "semget", "semop", "semctl", "shmget", "shmat", "shmctl", "msgget", "msgsnd", "msgrcv", "msgctl", "fcntl", "flock", "fsync", "fdatasync", "truncate", "ftruncate", "getdents", "getcwd", "chdir", "fchdir", "rename", "mkdir", "rmdir", "creat", "link", "unlink", "symlink", "readlink", "chmod", "fchmod", "chown", "fchown", "lchown", "umask", "gettimeofday", "getrlimit", "setrlimit", "getrusage", "sysinfo", "times", "ptrace", "getuid", "syslog", "getgid", "setuid", "setgid", "geteuid", "getegid", "setpgid", "getppid", "getpgrp", "setsid", "uname", "sethostname", "setdomainname", "iopl", "ioperm", "create_module", "init_module", "delete_module", "get_kernel_syms", "query_module", "quotactl", "nfsservctl", "getpmsg", "putpmsg", "afs_syscall", "tuxcall", "security", "gettid", "readahead", "setxattr", "lsetxattr", "fsetxattr", "getxattr", "lgetxattr", "fgetxattr", "listxattr", "llistxattr", "flistxattr", "removexattr", "lremovexattr", "fremovexattr", "tkill", "time", "futex", "sched_setaffinity", "sched_getaffinity", "set_thread_area", "io_setup", "io_destroy", "io_getevents", "io_submit", "io_cancel", "get_thread_area", "lookup_dcookie", "epoll_create", "remap_file_pages", "getdents64", "set_tid_address", "restart_syscall", "semtimedop", "fadvise64", "timer_create", "timer_settime", "timer_gettime", "timer_getoverrun", "timer_delete", "clock_settime", "clock_gettime", "clock_getres", "clock_nanosleep", "exit_group", "epoll_wait", "epoll_ctl", "tgkill", "utimes", "vserver", "mbind", "set_mempolicy", "get_mempolicy", "mq_open", "mq_unlink", "mq_timedsend", "mq_timedreceive", "mq_notify", "mq_getsetattr", "kexec_load", "waitid", "add_key", "request_key", "keyctl", "ioprio_set", "ioprio_get", "inotify_init", "inotify_add_watch", "inotify_rm_watch", "migrate_pages", "openat", "mkdirat", "mknodat", "fchownat", "futimesat", "newfstatat", "unlinkat", "renameat", "linkat", "symlinkat", "readlinkat", "fchmodat", "faccessat", "pselect6", "ppoll", "unshare", "set_robust_list", "get_robust_list", "splice", "tee", "sync_file_range", "vmsplice", "move_pages", "utimensat", "epoll_pwait", "signalfd", "timerfd_create", "eventfd", "fallocate", "timerfd_settime", "timerfd_gettime", "accept4", "signalfd4", "eventfd2", "epoll_create1", "dup3", "pipe2", "inotify_init1", "preadv", "pwritev", "rt_tgsigqueueinfo", "perf_event_open", "recvmmsg", "fanotify_init", "fanotify_mark", "prlimit64", "name_to_handle_at", "open_by_handle_at", "clock_adjtime", "syncfs", "sendmmsg", "setns", "getcpu", "process_vm_readv", "process_vm_writev", "kcmp", "finit_module", "sched_setattr", "sched_getattr", "renameat2", "seccomp", "getrandom", "memfd_create", "kexec_file_load", "bpf", "execveat", "userfaultfd", "membarrier", "mlock2", "copy_file_range", "preadv2", "pwritev2", "pkey_mprotect", "pkey_alloc", "pkey_free", "statx", "io_pgetevents", "rseq", "pidfd_send_signal", "io_uring_setup", "io_uring_enter", "io_uring_register", "open_tree", "move_mount", "fsopen", "fsconfig", "fsmount", "fspick", "pidfd_open", "clone3", "close_range", "openat2", "pidfd_getfd", "faccessat2", "process_madvise", "epoll_pwait2", "mount_setattr", "quotactl_fd", "landlock_create_ruleset", "landlock_add_rule", "landlock_restrict_self", "memfd_secret", "process_mrelease", "futex_waitv", "set_mempolicy_home_node", "cachestat", "fchmodat2", "map_shadow_stack", "futex_wake", "futex_wait", "futex_requeue"]}
  ]
}
```

---

## 6.4 Docker Daemon Hardening

### TLS & Authorization

```json
// /etc/docker/daemon.json
{
  "tls": true,
  "tlscacert": "/etc/docker/certs/ca.pem",
  "tlscert": "/etc/docker/certs/server.pem",
  "tlskey": "/etc/docker/certs/server-key.pem",
  "tlsverify": true,
  "authorization-plugins": ["authz-broker"],
  "userns-remap": "default",
  "no-new-privileges": true,
  "seccomp-profile": "/etc/docker/seccomp-default.json",
  "default-ulimits": {
    "nofile": { "Name": "nofile", "Hard": 64000, "Soft": 64000 },
    "nproc": { "Name": "nproc", "Hard": 1024, "Soft": 512 }
  },
  "live-restore": true,
  "userland-proxy": false,
  "experimental": false,
  "metrics-addr": "127.0.0.1:9323",
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  }
}
```

### User Namespace Remapping

```bash
# /etc/subuid and /etc/subgid
dockremap:100000:65536

# Daemon: "userns-remap": "default"
# Container root (UID 0) → Host UID 100000
# Prevents container root = host root
```

---

## 6.5 Runtime Security Monitoring

### Falco (Syscall Monitoring)

```bash
# Install
helm install falco falcosecurity/falco

# Rules: detect shell in container, file writes to /etc, network connections
# Output: stdout, syslog, HTTP, gRPC
```

### Tetragon (eBPF-based)

```bash
# Kubernetes DaemonSet
kubectl apply -f https://raw.githubusercontent.com/cilium/tetragon/main/install/kubernetes/tetragon.yaml

# Observes: execve, open, connect, DNS, capability checks
```

### Docker Bench Security

```bash
# CIS Docker Benchmark
docker run --rm --net host --pid host --userns host --cap-add audit_control \
  -e DOCKER_CONTENT_TRUST=$DOCKER_CONTENT_TRUST \
  -v /etc:/etc:ro \
  -v /usr/bin/docker-containerd:/usr/bin/docker-containerd:ro \
  -v /usr/bin/docker-runc:/usr/bin/docker-runc:ro \
  -v /var/lib:/var/lib:ro \
  -v /var/run/docker.sock:/var/run/docker.sock:ro \
  --label docker_bench_security \
  docker/docker-bench-security
```

---

## 6.6 Secrets Management

### Docker Secrets (Swarm)

```bash
# Create
echo "mypassword" | docker secret create db_password -

# Use in service
docker service create --secret db_password myimage
# Available at /run/secrets/db_password
```

### External Secret Stores

| Tool | Integration |
|------|-------------|
| **HashiCorp Vault** | Vault Agent Injector, CSI driver |
| **AWS Secrets Manager** | Secrets Store CSI Driver |
| **Azure Key Vault** | CSI driver |
| **GCP Secret Manager** | CSI driver |
| **1Password** | Connect operator |
| **SOPS** | Encrypt secrets in Git, decrypt at deploy |

### SOPS + Age (GitOps Friendly)

```bash
# Encrypt
sops --age age1... --encrypt secrets.yaml > secrets.enc.yaml

# Decrypt at deploy (ArgoCD, Flux, Helm)
sops --decrypt secrets.enc.yaml
```

---

## 6.7 Compliance & Auditing

### CIS Docker Benchmark

```bash
# Automated audit
docker run --rm -it \
  -v /var/run/docker.sock:/var/run/docker.sock \
  -v /etc:/etc:ro \
  aquasec/kube-bench:latest run --targets node
```

### Image Signing Policy

```json
// /etc/containers/policy.json
{
  "default": [
    {
      "type": "reject"
    }
  ],
  "transports": {
    "docker": {
      "myregistry.com": [
        {
          "type": "signedBy",
          "keyType": "GPGKeys",
          "keyPath": "/etc/containers/keys/myregistry.gpg"
        }
      ],
      "docker.io": [
        {
          "type": "signedBy",
          "keyType": "GPGKeys",
          "keyPath": "/etc/containers/keys/docker.gpg"
        }
      ]
    }
  }
}
```

---

## 6.8 Incident Response

### Forensic Container Analysis

```bash
# Snapshot container filesystem
docker commit suspicious_container forensics/snapshot:$(date +%s)

# Export for analysis
docker save forensics/snapshot:timestamp | gzip > snapshot.tar.gz

# Analyze with tools
docker run --rm -v $(pwd):/data aquasec/trivy rootfs /data/snapshot.tar.gz
```

### Compromise Indicators

| Indicator | Check |
|-----------|-------|
| Unexpected processes | `docker top container` |
| Modified binaries | `docker diff container` |
| Network connections | `docker exec container ss -tulpn` |
| File writes | `docker exec container find / -mtime -1 -type f 2>/dev/null` |
| Suspicious logs | `docker logs container` |

---

## 📚 Further Reading

- [Docker Security](https://docs.docker.com/engine/security/)
- [CIS Docker Benchmark](https://www.cisecurity.org/benchmark/docker)
- [NIST Container Security](https://csrc.nist.gov/publications/detail/sp/800-190/final)
- [Falco Rules](https://falco.org/docs/rules/)
- [Distroless](https://github.com/GoogleContainerTools/distroless)

---

**Next**: [Module 07: Image Optimization & Build Performance →](./07-optimization.md)