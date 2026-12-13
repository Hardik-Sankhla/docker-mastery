# Module 12: Ecosystem Tools — BuildKit, Dive, Hadolint, Trivy & More

> **Goal**: Master the essential tooling that makes Docker development, security, and operations professional-grade.

---

## 12.1 Tool Categories

```
┌─────────────────────────────────────────────────────────────────┐
│                    DOCKER ECOSYSTEM TOOLS                       │
│                                                                 │
│  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐           │
│  │   BUILD      │ │  ANALYZE     │ │  SECURITY    │           │
│  ├──────────────┤ ├──────────────┤ ├──────────────┤           │
│  │ BuildKit     │ │ Dive         │ │ Trivy        │           │
│  │ Buildx       │ │ Docker Slim  │ │ Grype        │           │
│  │ Earthly      │ │ Syft         │ │ Cosign       │           │
│  │ Dagger       │ │ Hadolint     │ │ SBOM tools   │           │
│  │ Nix          │ │ ctop         │ │ Notary       │           │
│  └──────────────┘ └──────────────┘ └──────────────┘           │
│                                                                 │
│  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐           │
│  │  REGISTRY    │ │  ORCHESTRATION│ │  DEBUG       │           │
│  ├──────────────┤ ├──────────────┤ ├──────────────┤           │
│  │ Harbor       │ │ Kompose      │ │ docker debug │           │
│  │ Crane        │ │ Kind         │ │ nsenter      │           │
│  │ Skopeo       │ │ K3d          │ │ ctop         │           │
│  │ Regctl       │ │ K9s          │ │ lazydocker   │           │
│  └──────────────┘ └──────────────┘ └──────────────┘           │
└─────────────────────────────────────────────────────────────────┘
```

---

## 12.2 Build Tools

### BuildKit / Buildx (Essential)

```bash
# Enable BuildKit (permanent)
echo '{"features": {"buildkit": true}}' | sudo tee /etc/docker/daemon.json
sudo systemctl restart docker

# Or per-command
export DOCKER_BUILDKIT=1
docker build .

# Buildx: Multi-platform, advanced features
docker buildx create --name mybuilder --driver docker-container --use --bootstrap
docker buildx build --platform linux/amd64,linux/arm64 -t myimage:tag --push .
```

**BuildKit Features**:
- `--mount=type=cache` — Persistent package caches
- `--mount=type=secret` — Build-time secrets (no layer leakage)
- `--mount=type=ssh` — SSH agent forwarding for private repos
- `--mount=type=bind` — Additional build contexts
- Parallel stage execution
- Multiple output formats (OCI, Docker, local, tar)

### Earthly (CI/CD Friendly Build)

```bash
# Install
curl -L https://github.com/earthly/earthly/releases/latest/download/earthly-linux-amd64 -o earthly
chmod +x earthly && sudo mv earthly /usr/local/bin/

# Earthfile (like Dockerfile + Makefile)
# Earthfile
VERSION 0.7

deps:
  FROM node:20-alpine
  WORKDIR /app
  COPY package*.json ./
  RUN --mount=type=cache,target=/root/.npm npm ci
  SAVE ARTIFACT node_modules /node_modules

build:
  FROM +deps
  COPY . .
  RUN npm run build
  SAVE ARTIFACT dist /dist

test:
  FROM +build
  RUN npm test

docker:
  FROM node:20-alpine
  COPY +build/dist /app/dist
  COPY +deps/node_modules /app/node_modules
  ENTRYPOINT ["node", "/app/dist/main.js"]
  SAVE IMAGE myimage:latest
```

```bash
# Run targets
earthly +deps
earthly +build
earthly +test
earthly +docker

# CI: Earthly runs identically locally and in CI
```

### Dagger (Programmable CI/CD)

```go
// dagger/main.go
package main

import (
    "context"
    "dagger.io/dagger"
    "fmt"
)

func main() {
    ctx := context.Background()
    client, _ := dagger.Connect(ctx, dagger.WithLogOutput(os.Stdout))
    defer client.Close()

    // Source
    src := client.Host().Directory(".", dagger.HostDirectoryOpts{
        Exclude: []string{"node_modules", "dist", ".git"},
    })

    // Build
    node := client.Container().
        From("node:20-alpine").
        WithDirectory("/app", src).
        WithWorkdir("/app").
        WithMountedCache("/root/.npm", client.CacheVolume("npm")).
        WithExec([]string{"npm", "ci"}).
        WithExec([]string{"npm", "run", "build"})

    // Test
    test := node.WithExec([]string{"npm", "test"})

    // Publish
    _, err := test.
        WithExec([]string{"npm", "pack"}).
        WithRegistryAuth("ghcr.io", "USER", "TOKEN").
        Publish(ctx, "ghcr.io/owner/myapp:latest")
    
    if err != nil {
        panic(err)
    }
    fmt.Println("Published!")
}
```

---

## 12.3 Analysis Tools

### Dive (Layer Analysis)

```bash
# Install
docker run --rm -it \
  -v /var/run/docker.sock:/var/run/docker.sock \
  wagoodman/dive:latest myimage:tag

# CI Mode (exit code on inefficiency)
docker run --rm \
  -v /var/run/docker.sock:/var/run/docker.sock \
  wagoodman/dive:latest myimage:tag \
  --ci

# Config
# ~/.dive.yaml
# layer:
#   show-aggregate-changes: true
#   show-diff: true
```

### Docker Slim (Automatic Minification)

```bash
# Install
curl -sL https://github.com/docker-slim/docker-slim/releases/latest/download/docker-slim-linux.tar.gz | tar -xz
sudo mv docker-slim /usr/local/bin/

# Analyze
docker-slim build --http-probe myimage:tag

# Creates: myimage.slim (30-50% smaller)
# Preserves functionality via dynamic analysis
```

### Syft (SBOM Generation)

```bash
# Install
curl -sSfL https://raw.githubusercontent.com/anchore/syft/main/install.sh | sh -s -- -b /usr/local/bin

# Generate SBOM
syft myimage:tag -o spdx-json=sbom.spdx.json
syft myimage:tag -o cyclonedx-json=sbom.cdx.json
syft myimage:tag -o table
syft myimage:tag -o json

# Scan directories
syft dir:./myapp -o spdx-json
```

### Hadolint (Dockerfile Linter)

```bash
# Install
curl -sL https://github.com/hadolint/hadolint/releases/latest/download/hadolint-Linux-x86_64 -o hadolint
chmod +x hadolint && sudo mv hadolint /usr/local/bin/

# Run
hadolint Dockerfile

# Config: .hadolint.yaml
ignored:
  - DL3008  # Pin versions in apt-get install
  - DL3018  # Pin versions in apk add
trustedRegistries:
  - docker.io
  - ghcr.io
  - gcr.io
```

```bash
# CI Integration
docker run --rm -i hadolint/hadolint < Dockerfile
```

### ctop (Container Top)

```bash
# Install
curl -sL https://github.com/bcicen/ctop/releases/latest/download/ctop-linux-amd64 -o ctop
chmod +x ctop && sudo mv ctop /usr/local/bin/

# Run
ctop

# Keys:
# a - all containers
# s - sort
# f - filter
# h - help
# q - quit
```

### lazydocker (Full TUI)

```bash
# Install
curl -sL https://github.com/jesseduffield/lazydocker/releases/latest/download/lazydocker_0.24_Linux_x86_64.tar.gz | tar -xz
sudo mv lazydocker /usr/local/bin/

# Run
lazydocker

# Features:
# - Container logs, stats, exec
# - Image management
# - Volume management
# - Network management
# - Docker Compose support
```

---

## 12.4 Security Tools

### Trivy (Comprehensive Scanner)

```bash
# Install
curl -sL https://github.com/aquasecurity/trivy/releases/latest/download/trivy_0.50.0_Linux-64bit.tar.gz | tar -xz
sudo mv trivy /usr/local/bin/

# Scan image
trivy image myimage:tag

# Scan with severity filter
trivy image --severity HIGH,CRITICAL myimage:tag

# Scan filesystem
trivy fs /path/to/app

# Scan Git repo
trivy repo https://github.com/owner/repo

# Scan Kubernetes
trivy k8s --report all cluster

# Output formats
trivy image -f json -o report.json myimage:tag
trivy image -f sarif -o report.sarif myimage:tag
trivy image -f table -o report.txt myimage:tag

# Exit codes
trivy image --exit-code 1 --severity CRITICAL myimage:tag

# Config: trivy.yaml
# severity:
#   - CRITICAL
#   - HIGH
# ignore-unfixed: true
```

### Grype (Syft-Based Vulnerability Scanner)

```bash
# Install
curl -sSfL https://raw.githubusercontent.com/anchore/grype/main/install.sh | sh -s -- -b /usr/local/bin

# Scan
grype myimage:tag
grype myimage:tag -o json > vulns.json
grype myimage:tag --fail-on high

# Config: .grype.yaml
# db:
#   auto-update: true
# match:
#   require-cpe-for-packages: false
```

### Cosign (Signing & Verification)

```bash
# Install
curl -sL https://github.com/sigstore/cosign/releases/latest/download/cosign-linux-amd64 -o cosign
chmod +x cosign && sudo mv cosign /usr/local/bin/

# Keyless signing (OIDC)
cosign sign --yes ghcr.io/owner/myimage:v1.0.0

# Verify
cosign verify ghcr.io/owner/myimage:v1.0.0 \
  --certificate-identity-regexp ".*" \
  --certificate-oidc-issuer-regexp ".*"

# Sign with key
cosign generate-key-pair
cosign sign --key cosign.key ghcr.io/owner/myimage:v1.0.0

# Attach SBOM
cosign attach sbom --sbom sbom.spdx.json ghcr.io/owner/myimage:v1.0.0

# Verify SBOM
cosign verify-attestation --type spdx ghcr.io/owner/myimage:v1.0.0

# SLSA Provenance
cosign verify-attestation --type slsaprovenance ghcr.io/owner/myimage:v1.0.0
```

### Syft + Grype + Cosign Pipeline

```bash
#!/bin/bash
# scan-and-sign.sh

IMAGE=$1
VERSION=$2

# 1. Generate SBOM
syft $IMAGE -o spdx-json=sbom.spdx.json

# 2. Scan vulnerabilities
grype $IMAGE --fail-on high

# 3. Sign image
cosign sign --yes \
  --annotation "version=$VERSION" \
  --annotation "sbom=attached" \
  $IMAGE

# 4. Attach SBOM
cosign attach sbom --sbom sbom.spdx.json $IMAGE

echo "✅ $IMAGE signed and scanned"
```

---

## 12.5 Registry Tools

### Crane (Go-Based Registry Client)

```bash
# Install
go install github.com/google/go-containerregistry/cmd/crane@latest

# List tags
crane ls myregistry.com/myimage

# Get manifest
crane manifest myregistry.com/myimage:v1.0.0

# Get config
crane config myregistry.com/myimage:v1.0.0

# Copy between registries
crane copy myregistry.com/myimage:v1.0.0 otherregistry.com/myimage:v1.0.0

# Delete tag
crane delete myregistry.com/myimage:v1.0.0

# Export to tarball
crane export myregistry.com/myimage:v1.0.0 myimage.tar

# Flatten (merge layers)
crane flatten myregistry.com/myimage:v1.0.0 myregistry.com/myimage:flat
```

### Skopeo (Multi-Backend Registry Tool)

```bash
# Install
sudo apt-get install skopeo  # or brew, dnf, etc.

# Copy
skopeo copy docker://myregistry.com/myimage:v1.0.0 docker://otherregistry.com/myimage:v1.0.0

# Copy with auth
skopeo copy --src-creds user:pass --dest-creds user:pass \
  docker://src/image docker://dst/image

# Inspect
skopeo inspect docker://myregistry.com/myimage:v1.0.0

# Delete
skopeo delete docker://myregistry.com/myimage:v1.0.0

# Sync (mirror)
skopeo sync --src docker --dest docker src/ dst/
```

### Regctl (Modern Registry Client)

```bash
# Install
go install github.com/regclient/regclient/cmd/regctl@latest

# List repos
regctl repo ls myregistry.com

# List tags
regctl tag ls myregistry.com/myimage

# Get manifest
regctl manifest get myregistry.com/myimage:v1.0.0

# Get config
regctl config get myregistry.com/myimage:v1.0.0

# Delete
regctl tag delete myregistry.com/myimage:v1.0.0

# Rate limit info
regctl rate-limit myregistry.com
```

---

## 12.6 Local Development Tools

### Kind (Kubernetes in Docker)

```bash
# Install
curl -Lo kind https://kind.sigs.k8s.io/dl/v0.22.0/kind-linux-amd64
chmod +x kind && sudo mv kind /usr/local/bin/

# Create cluster
kind create cluster --name mycluster --config kind-config.yaml

# kind-config.yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
- role: control-plane
  extraPortMappings:
  - containerPort: 80
    hostPort: 80
  - containerPort: 443
    hostPort: 443
- role: worker
- role: worker

# Load local image
kind load docker-image myimage:tag --name mycluster
```

### K3d (Lightweight K3s in Docker)

```bash
# Install
curl -s https://raw.githubusercontent.com/k3d-io/k3d/main/install.sh | bash

# Create cluster
k3d cluster create mycluster \
  --agents 2 \
  -p "80:80@loadbalancer" \
  -p "443:443@loadbalancer" \
  --registry-create myregistry:5000

# Use registry
k3d registry create myregistry.localhost -p 5000

# Import image
k3d image import myimage:tag -c mycluster
```

### Telepresence (Local ↔ Remote Development)

```bash
# Install
curl -fL https://app.getambassador.io/download/tel2/releases/download/v2.16.1/telepresence-linux-amd64 -o telepresence
chmod +x telepresence && sudo mv telepresence /usr/local/bin/

# Connect to cluster
telepresence connect

# Intercept service (local code runs, traffic routed to it)
telepresence intercept myservice --port 3000:3000

# Now localhost:3000 hits your local code, but sees cluster resources
```

### DevSpace (Sync + Port Forward)

```bash
# Install
curl -s -L https://github.com/devspace-cloud/devspace/releases/latest/download/devspace-linux-amd64 -o devspace
chmod +x devspace && sudo mv devspace /usr/local/bin/

# Init
devspace init

# dev.yaml
# images:
#   app:
#     image: myregistry.com/myapp
#     dockerfile: Dockerfile
# deployments:
#   app:
#     helm:
#       chart: ./chart
# dev:
#   ports:
#   - imageName: app
#     forward:
#     - port: 3000
#   sync:
#   - imageName: app
#     path: ./:/app
#     excludePaths: [node_modules, dist]

# Run
devspace dev
```

---

## 12.7 Tool Installation Summary

```bash
#!/bin/bash
# install-all-tools.sh

set -euo pipefail

# BuildKit/Buildx - built into Docker

# Dive
curl -sL https://github.com/wagoodman/dive/releases/latest/download/dive_linux_amd64.deb -o dive.deb
sudo dpkg -i dive.deb && rm dive.deb

# Docker Slim
curl -sL https://github.com/docker-slim/docker-slim/releases/latest/download/docker-slim-linux.tar.gz | tar -xz
sudo mv dist_linux/docker-slim /usr/local/bin/ && rm -rf dist_linux

# Syft
curl -sSfL https://raw.githubusercontent.com/anchore/syft/main/install.sh | sh -s -- -b /usr/local/bin

# Grype
curl -sSfL https://raw.githubusercontent.com/anchore/grype/main/install.sh | sh -s -- -b /usr/local/bin

# Hadolint
curl -sL https://github.com/hadolint/hadolint/releases/latest/download/hadolint-Linux-x86_64 -o hadolint
chmod +x hadolint && sudo mv hadolint /usr/local/bin/

# Trivy
curl -sL https://github.com/aquasecurity/trivy/releases/latest/download/trivy_0.50.0_Linux-64bit.tar.gz | tar -xz
sudo mv trivy /usr/local/bin/

# Cosign
curl -sL https://github.com/sigstore/cosign/releases/latest/download/cosign-linux-amd64 -o cosign
chmod +x cosign && sudo mv cosign /usr/local/bin/

# Crane
go install github.com/google/go-containerregistry/cmd/crane@latest

# Skopeo
sudo apt-get update && sudo apt-get install -y skopeo

# Regctl
go install github.com/regclient/regclient/cmd/regctl@latest

# ctop
curl -sL https://github.com/bcicen/ctop/releases/latest/download/ctop-linux-amd64 -o ctop
chmod +x ctop && sudo mv ctop /usr/local/bin/

# Lazydocker
curl -sL https://github.com/jesseduffield/lazydocker/releases/latest/download/lazydocker_0.24_Linux_x86_64.tar.gz | tar -xz
sudo mv lazydocker /usr/local/bin/

# Earthly
curl -sL https://github.com/earthly/earthly/releases/latest/download/earthly-linux-amd64 -o earthly
chmod +x earthly && sudo mv earthly /usr/local/bin/

# Kind
curl -Lo kind https://kind.sigs.k8s.io/dl/v0.22.0/kind-linux-amd64
chmod +x kind && sudo mv kind /usr/local/bin/

# K3d
curl -s https://raw.githubusercontent.com/k3d-io/k3d/main/install.sh | bash

# Telepresence
curl -fL https://app.getambassador.io/download/tel2/releases/download/v2.16.1/telepresence-linux-amd64 -o telepresence
chmod +x telepresence && sudo mv telepresence /usr/local/bin/

echo "✅ All tools installed!"
```

---

## 12.8 Tool Selection Guide

| Task | Recommended Tool | Alternative |
|------|-----------------|-------------|
| **Build multi-arch** | `docker buildx` | Earthly, Dagger |
| **Analyze layers** | `dive` | `docker history` |
| **Minify image** | `docker-slim` | Distroless, manual |
| **Lint Dockerfile** | `hadolint` | `docker build --lint` |
| **Generate SBOM** | `syft` | `docker sbom` (experimental) |
| **Scan vulnerabilities** | `trivy` / `grype` | `docker scout` |
| **Sign images** | `cosign` | Notation, Docker Trust |
| **Registry operations** | `crane` / `skopeo` / `regctl` | `docker` CLI |
| **Local K8s** | `kind` / `k3d` | minikube, Docker Desktop |
| **Debug container** | `docker debug` / `nsenter` | `ctop`, `lazydocker` |
| **Sync local→remote** | `telepresence` / `devspace` | `skaffold`, `tilt` |

---

## 📚 Further Reading

- [BuildKit Documentation](https://docs.docker.com/build/buildkit/)
- [Earthly Documentation](https://earthly.dev/docs/)
- [Dagger Documentation](https://dagger.io/docs/)
- [Trivy Documentation](https://aquasecurity.github.io/trivy/)
- [Cosign Documentation](https://docs.sigstore.dev/cosign/)
- [Kind Documentation](https://kind.sigs.k8s.io/)
- [Telepresence Documentation](https://www.telepresence.io/docs/)

---

**This completes the 12-module Docker Mastery Guide!**

---

## 🎯 Next Steps

1. **Practice**: Work through [`examples/`](../examples/) directory
2. **Reference**: Use [`cheatsheets/`](../cheatsheets/) for quick lookups
3. **Build**: Create your own production images using these patterns
4. **Automate**: Set up CI/CD with the GitHub Actions/GitLab CI templates
5. **Secure**: Implement signing, scanning, and SBOM in your pipeline
6. **Deploy**: Try Swarm, then Kubernetes with Helm/Kustomize
7. **Monitor**: Add Prometheus, Loki, Tempo observability stack

---

**Happy Dockering! 🐳**