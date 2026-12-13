# Docker Security Checklist

> **Production hardening checklist — verify every item before deploying.**

---

## 🔴 Critical (Must Fix)

### Image Security
- [ ] **Base image pinned to digest** — `FROM node@sha256:...` not `node:20-alpine`
- [ ] **Minimal base image** — Alpine, distroless, or scratch; no Ubuntu/Debian full
- [ ] **No secrets in image** — No passwords, keys, tokens in ENV, ARG, or layers
- [ ] **Vulnerability scan passes** — `trivy image --exit-code 1 --severity CRITICAL,HIGH myimage`
- [ ] **Image signed** — `cosign sign --yes myimage` with keyless or key-based signing
- [ ] **SBOM generated** — `syft myimage -o spdx-json=sbom.spdx.json`
- [ ] **Multi-stage build used** — Build tools not in final image

### Runtime Security
- [ ] **Non-root user** — `USER 1000` or `USER 65532` (distroless nonroot)
- [ ] **Read-only root filesystem** — `read_only: true` + tmpfs for writable dirs
- [ ] **All capabilities dropped** — `cap_drop: [ALL]`
- [ ] **Minimal capabilities added** — Only `NET_BIND_SERVICE` if binding < 1024
- [ ] **No new privileges** — `security_opt: [no-new-privileges:true]`
- [ ] **Resource limits set** — CPU, memory, pids_limit
- [ ] **Health check configured** — Liveness probe for orchestrator

---

## 🟠 High (Should Fix)

### Image Hardening
- [ ] **Distroless/scratch for compiled languages** — Go, Rust, static binaries
- [ ] **Package manager cache cleaned** — Same RUN layer: `apt-get clean && rm -rf /var/lib/apt/lists/*`
- [ ] **No development dependencies** — `npm ci --only=production`, `pip install --no-deps`
- [ ] **Shell removed from final image** — Distroless/scratch have no shell
- [ ] **File permissions correct** — `COPY --chown=user:group`, not `RUN chown`
- [ ] **No SUID/SGID binaries** — `find / -perm /6000 -type f` returns nothing

### Runtime Hardening
- [ ] **Custom seccomp profile** — `security_opt: [seccomp:./seccomp.json]`
- [ ] **AppArmor/SELinux profile** — `security_opt: [apparmor:docker-myprofile]`
- [ ] **PID limit set** — `pids_limit: 100` (prevent fork bombs)
- [ ] **Tmpfs for sensitive dirs** — `/run`, `/tmp`, `/var/cache` in memory
- [ ] **Network isolation** — Internal networks, no unnecessary exposure
- [ ] **Secrets via Docker secrets** — Not env vars, mounted at `/run/secrets/`

### Supply Chain
- [ ] **Build reproducibility** — Fixed base digests, SOURCE_DATE_EPOCH
- [ ] **Provenance generated** — SLSA provenance via Buildx `--provenance=true`
- [ ] **Dependency pinning** — Lock files committed (package-lock.json, go.sum)
- [ ] **Private registry auth** — BuildKit secret mounts for npmrc, SSH keys
- [ ] **Base image updates monitored** — Renovate/Dependabot for base images

---

## 🟡 Medium (Recommended)

### Monitoring & Detection
- [ ] **Runtime security agent** — Falco, Tetragon, or Tracee deployed
- [ ] **Audit logging** — Docker daemon audit, container exec/fork tracking
- [ ] **Image scan in CI** — Block merge on CRITICAL/HIGH vulnerabilities
- [ ] **Admission control** — Kyverno/OPA policies for K8s (no privileged, no root)
- [ ] **Drift detection** — Monitor for config changes in running containers

### Network Security
- [ ] **Service mesh mTLS** — Istio, Linkerd, or Consul Connect
- [ ] **Ingress TLS termination** — Valid certs, modern TLS config
- [ ] **Egress controls** — Firewall rules, allowlist external destinations
- [ ] **Network policies** — K8s NetworkPolicy or Cilium for pod-to-pod

### Secrets Management
- [ ] **External secret store** — Vault, AWS Secrets Manager, Azure Key Vault
- [ ] **Secret rotation** — Automated rotation with < 90 day TTL
- [ ] **No secrets in Git** — SOPS/age for encrypted secrets in repo
- [ ] **Least privilege IAM** — Service accounts with minimal permissions

---

## 🟢 Low (Best Practice)

### Compliance
- [ ] **CIS Docker Benchmark** — Run `docker-bench-security` regularly
- [ ] **NIST 800-190** — Container security guide compliance
- [ ] **PCI/DSS/HIPAA** — If applicable, document controls
- [ ] **Image signing policy** — Enforce signed images in registry

### Operational
- [ ] **Incident response plan** — Container forensics procedure documented
- [ ] **Backup/restore tested** — Volume backup and restore verified
- [ ] **Disaster recovery** — Multi-region registry, cluster recovery tested
- [ ] **Security training** — Team trained on container security

---

## 🛠 Quick Verification Commands

```bash
# 1. Check user
docker inspect image --format '{{.Config.User}}'

# 2. Check capabilities
docker run --rm myimage capsh --print

# 3. Check read-only
docker inspect container --format '{{.HostConfig.ReadonlyRootfs}}'

# 4. Check security opts
docker inspect container --format '{{.HostConfig.SecurityOpt}}'

# 5. Check resources
docker inspect container --format '{{.HostConfig.Resources}}'

# 6. Vulnerability scan
trivy image --severity CRITICAL,HIGH myimage:tag

# 7. Check for secrets
docker image history myimage:tag --no-trunc | grep -i password
docker run --rm myimage find / -type f -name "*.pem" -o -name "*.key" -o -name "*.crt" 2>/dev/null

# 8. Verify signature
cosign verify myimage:tag --certificate-identity-regexp ".*" --certificate-oidc-issuer-regexp ".*"

# 9. Check SBOM
syft myimage:tag -o table

# 10. Benchmark
docker run --rm --net host --pid host --userns host --cap-add audit_control \
  -v /etc:/etc:ro -v /var/lib:/var/lib:ro -v /var/run/docker.sock:/var/run/docker.sock:ro \
  docker/docker-bench-security
```

---

## 📋 Per-Environment Checklist

### Development
- [ ] Non-root user
- [ ] Read-only rootfs (with tmpfs for dev)
- [ ] Resource limits
- [ ] No secrets in compose/env files
- [ ] .dockerignore excludes .env, .git, node_modules

### Staging
- [ ] All Development items
- [ ] Vulnerability scan in CI
- [ ] Image signed
- [ ] SBOM generated
- [ ] Health checks configured
- [ ] Secrets via Docker secrets

### Production
- [ ] All Staging items
- [ ] Distroless/scratch base
- [ ] Custom seccomp profile
- [ ] Runtime security monitoring (Falco/Tetragon)
- [ ] Network policies enforced
- [ ] External secret store (Vault)
- [ ] Admission control (Kyverno/OPA)
- [ ] CIS Benchmark passing
- [ ] Incident response tested
- [ ] Backup/restore verified

---

## 🚫 Common Security Anti-Patterns

| Anti-Pattern | Risk | Fix |
|--------------|------|-----|
| `USER root` | Container escape = host root | `USER 1000` |
| `--privileged` | Full host access | Drop caps, use specific capabilities |
| `--cap-add=ALL` | All kernel capabilities | `cap_drop: [ALL]`, add only needed |
| `network_mode: host` | No network isolation | User-defined bridge/overlay |
| `volumes: /:/host` | Full host filesystem access | Named volumes, specific bind mounts |
| `ENV PASSWORD=secret` | Visible in inspect/history | Docker secrets, Vault |
| `latest` tag | Unreproducible, supply chain risk | Digest or SemVer tag |
| No healthcheck | Orchestrator can't detect failure | HEALTHCHECK in Dockerfile + compose |
| No resource limits | Noisy neighbor, DoS | CPU/memory/pids limits |
| `--security-opt seccomp=unconfined` | No syscall filtering | Default or custom seccomp profile |

---

## 📚 References

- [CIS Docker Benchmark](https://www.cisecurity.org/benchmark/docker)
- [NIST SP 800-190](https://csrc.nist.gov/publications/detail/sp/800-190/final)
- [Docker Security](https://docs.docker.com/engine/security/)
- [Falco Rules](https://falco.org/docs/rules/)
- [SLSA Framework](https://slsa.dev/)
- [Cosign](https://docs.sigstore.dev/cosign/)