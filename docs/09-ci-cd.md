# Module 09: CI/CD Integration & Registry Management

> **Goal**: Build production-grade pipelines — automated builds, multi-arch, security scanning, signing, promotion, and registry management.

---

## 9.1 CI/CD Mental Model

```
┌─────────────────────────────────────────────────────────────────┐
│                    CI/CD PIPELINE                                │
│                                                                 │
│  ┌─────────┐   ┌─────────┐   ┌─────────┐   ┌─────────┐         │
│  │  SOURCE │──▶│  BUILD  │──▶│  TEST   │──▶│ SECURITY│         │
│  │  COMMIT │   │ (BuildKit)│  │ (Unit,  │   │ (Scan,  │         │
│  │         │   │ Multi-arch)│  │  Integ) │   │  Sign)  │         │
│  └─────────┘   └─────────┘   └─────────┘   └─────────┘         │
│       │            │            │            │                    │
│       ▼            ▼            ▼            ▼                    │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │                    REGISTRY                              │   │
│  │  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐     │   │
│  │  │  DEV    │  │ STAGING │  │  PROD   │  │ ARCHIVE │     │   │
│  │  │ :dev    │  │ :staging│  │ :v1.2.3 │  │ :old    │     │   │
│  │  │ :pr-123 │  │ :rc-1   │  │ :latest │  │         │     │   │
│  │  └─────────┘  └─────────┘  └─────────┘  └─────────┘     │   │
│  └─────────────────────────────────────────────────────────┘   │
│                              │                                  │
│                              ▼                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │                    DEPLOY                                 │   │
│  │  Compose → Swarm → Kubernetes → Serverless               │   │
│  └─────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

---

## 9.2 GitHub Actions: Complete Pipeline

### Workflow Structure

```yaml
# .github/workflows/docker.yml
name: Docker CI/CD

on:
  push:
    branches: [main, develop]
    tags: ['v*']
  pull_request:
    branches: [main]
  schedule:
    - cron: '0 2 * * 0'  # Weekly base image update check

env:
  REGISTRY: ghcr.io
  IMAGE_NAME: ${{ github.repository }}

jobs:
  # ============================================
  # 1. METADATA & VERSIONING
  # ============================================
  metadata:
    runs-on: ubuntu-latest
    outputs:
      tags: ${{ steps.meta.outputs.tags }}
      labels: ${{ steps.meta.outputs.labels }}
      version: ${{ steps.version.outputs.version }}
    steps:
      - name: Checkout
        uses: actions/checkout@v4
        with:
          fetch-depth: 0  # For git tags/history

      - name: Generate version
        id: version
        run: |
          if [[ $GITHUB_REF == refs/tags/v* ]]; then
            VERSION=${GITHUB_REF#refs/tags/v}
            echo "version=$VERSION" >> $GITHUB_OUTPUT
          else
            VERSION=$(git describe --tags --always --dirty)
            echo "version=$VERSION" >> $GITHUB_OUTPUT
          fi

      - name: Docker metadata
        id: meta
        uses: docker/metadata-action@v5
        with:
          images: ${{ env.REGISTRY }}/${{ env.IMAGE_NAME }}
          tags: |
            type=ref,event=branch
            type=ref,event=pr
            type=semver,pattern={{version}}
            type=semver,pattern={{major}}.{{minor}}
            type=sha,prefix=
            type=raw,value=latest,enable={{is_default_branch}}
          labels: |
            org.opencontainers.image.title=${{ github.repository }}
            org.opencontainers.image.description=${{ github.event.repository.description }}
            org.opencontainers.image.url=${{ github.repository_url }}
            org.opencontainers.image.source=${{ github.repository_url }}
            org.opencontainers.image.revision=${{ github.sha }}
            org.opencontainers.image.version=${{ steps.version.outputs.version }}
            org.opencontainers.image.created=${{ steps.date.outputs.date }}
            org.opencontainers.image.licenses=MIT

      - name: Current date
        id: date
        run: echo "date=$(date -u +%Y-%m-%dT%H:%M:%SZ)" >> $GITHUB_OUTPUT

  # ============================================
  # 2. BUILD & TEST (MATRIX)
  # ============================================
  build-test:
    needs: metadata
    runs-on: ubuntu-latest
    strategy:
      matrix:
        platform: [linux/amd64, linux/arm64]
        include:
          - platform: linux/amd64
            runner: ubuntu-latest
          - platform: linux/arm64
            runner: ubuntu-latest  # Use arm64 runner or QEMU
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up QEMU (for cross-platform)
        uses: docker/setup-qemu-action@v3
        with:
          platforms: ${{ matrix.platform }}

      - name: Set up Buildx
        uses: docker/setup-buildx-action@v3
        with:
          driver-opts: |
            network=host

      - name: Cache key
        id: cache
        run: |
          echo "key=${{ runner.os }}-${{ matrix.platform }}-${{ hashFiles('**/Dockerfile', '**/package*.json') }}" >> $GITHUB_OUTPUT

      - name: Build & Test
        uses: docker/build-push-action@v5
        with:
          context: .
          platforms: ${{ matrix.platform }}
          load: true  # Load to runner for testing
          tags: ${{ env.REGISTRY }}/${{ env.IMAGE_NAME }}:test-${{ matrix.platform }}
          cache-from: type=gha,scope=${{ steps.cache.outputs.key }}
          cache-to: type=gha,scope=${{ steps.cache.outputs.key }},mode=max
          build-args: |
            BUILD_VERSION=${{ needs.metadata.outputs.version }}
            BUILD_DATE=${{ needs.metadata.outputs.labels }}
            VCS_REF=${{ github.sha }}

      - name: Run tests
        run: |
          docker run --rm ${{ env.REGISTRY }}/${{ env.IMAGE_NAME }}:test-${{ matrix.platform }} npm test
          # Or: docker compose -f docker-compose.test.yml run --rm test

  # ============================================
  # 3. SECURITY SCANNING
  # ============================================
  security:
    needs: [metadata, build-test]
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up Buildx
        uses: docker/setup-buildx-action@v3

      - name: Build for scanning
        uses: docker/build-push-action@v5
        with:
          context: .
          load: true
          tags: ${{ env.REGISTRY }}/${{ env.IMAGE_NAME }}:security-scan
          cache-from: type=gha
          cache-to: type=gha,mode=max

      - name: Trivy scan
        uses: aquasecurity/trivy-action@master
        with:
          image-ref: ${{ env.REGISTRY }}/${{ env.IMAGE_NAME }}:security-scan
          format: sarif
          output: trivy-results.sarif
          severity: CRITICAL,HIGH
          exit-code: '1'
          ignore-unfixed: true

      - name: Upload SARIF
        uses: github/codeql-action/upload-sarif@v3
        if: always()
        with:
          sarif_file: trivy-results.sarif
          category: trivy

      - name: Grype scan
        uses: anchore/scan-action@v4
        with:
          image: ${{ env.REGISTRY }}/${{ env.IMAGE_NAME }}:security-scan
          fail-build: true
          severity-cutoff: high

      - name: Generate SBOM
        uses: anchore/sbom-action@v0
        with:
          image: ${{ env.REGISTRY }}/${{ env.IMAGE_NAME }}:security-scan
          format: spdx-json
          output-file: sbom.spdx.json

      - name: Upload SBOM
        uses: actions/upload-artifact@v4
        with:
          name: sbom
          path: sbom.spdx.json

  # ============================================
  # 4. SIGN & PUSH (ON TAGS / MAIN)
  # ============================================
  sign-push:
    needs: [metadata, build-test, security]
    if: github.event_name == 'push' && (startsWith(github.ref, 'refs/tags/v') || github.ref == 'refs/heads/main')
    runs-on: ubuntu-latest
    permissions:
      contents: read
      id-token: write  # For keyless signing
      packages: write  # For GHCR push
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up Buildx
        uses: docker/setup-buildx-action@v3

      - name: Login to GHCR
        uses: docker/login-action@v3
        with:
          registry: ${{ env.REGISTRY }}
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Build & Push (Multi-arch)
        id: build
        uses: docker/build-push-action@v5
        with:
          context: .
          platforms: linux/amd64,linux/arm64
          push: true
          tags: ${{ needs.metadata.outputs.tags }}
          labels: ${{ needs.metadata.outputs.labels }}
          cache-from: type=gha
          cache-to: type=gha,mode=max
          build-args: |
            BUILD_VERSION=${{ needs.metadata.outputs.version }}
            VCS_REF=${{ github.sha }}
          provenance: true
          sbom: true

      - name: Sign with Cosign (Keyless)
        uses: sigstore/cosign-installer@v3
        with:
          cosign-release: 'v2.2.0'

      - name: Sign images
        run: |
          cosign sign --yes \
            --annotation "github.sha=${{ github.sha }}" \
            --annotation "github.ref=${{ github.ref }}" \
            ${{ steps.build.outputs.imageid }}

      - name: Attach SBOM
        run: |
          cosign attach sbom --sbom sbom.spdx.json ${{ steps.build.outputs.imageid }}

  # ============================================
  # 5. DEPLOY (EXAMPLE: KUBERNETES)
  # ============================================
  deploy-staging:
    needs: sign-push
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    environment: staging
    steps:
      - name: Deploy to staging
        run: |
          # Update image tag in kustomize/helm
          # kubectl set image deployment/api api=${{ env.REGISTRY }}/${{ env.IMAGE_NAME }}:latest
          echo "Deploy to staging"

  deploy-prod:
    needs: sign-push
    if: startsWith(github.ref, 'refs/tags/v')
    runs-on: ubuntu-latest
    environment: production
    steps:
      - name: Deploy to production
        run: |
          # kubectl set image deployment/api api=${{ env.REGISTRY }}/${{ env.IMAGE_NAME }}:${{ needs.metadata.outputs.version }}
          echo "Deploy to production"
```

---

## 9.3 GitLab CI: Complete Pipeline

```yaml
# .gitlab-ci.yml
stages:
  - metadata
  - build
  - test
  - security
  - release
  - deploy

variables:
  DOCKER_DRIVER: overlay2
  DOCKER_TLS_CERTDIR: "/certs"
  REGISTRY: $CI_REGISTRY
  IMAGE: $CI_REGISTRY_IMAGE

# ============================================
# 1. METADATA
# ============================================
metadata:
  stage: metadata
  image: docker:latest
  services:
    - docker:dind
  script:
    - |
      if [ -n "$CI_COMMIT_TAG" ]; then
        VERSION=${CI_COMMIT_TAG#v}
      else
        VERSION=$(git describe --tags --always --dirty)
      fi
      echo "VERSION=$VERSION" >> build.env
      echo "BUILD_DATE=$(date -u +%Y-%m-%dT%H:%M:%SZ)" >> build.env
      echo "VCS_REF=$CI_COMMIT_SHA" >> build.env
  artifacts:
    reports:
      dotenv: build.env
    expire_in: 1 hour

# ============================================
# 2. BUILD (Multi-arch with Buildx)
# ============================================
build:
  stage: build
  image: docker:latest
  services:
    - docker:dind
  needs: [metadata]
  variables:
    DOCKER_BUILDKIT: 1
  before_script:
    - docker login -u "$CI_REGISTRY_USER" -p "$CI_REGISTRY_PASSWORD" $CI_REGISTRY
    - docker run --rm --privileged tonistiigi/binfmt --install all
    - docker buildx create --name builder --driver docker-container --use
    - docker buildx inspect --bootstrap
  script:
    - source build.env
    - |
      docker buildx build \
        --platform linux/amd64,linux/arm64 \
        --tag $IMAGE:$VERSION \
        --tag $IMAGE:latest \
        --build-arg BUILD_VERSION=$VERSION \
        --build-arg BUILD_DATE=$BUILD_DATE \
        --build-arg VCS_REF=$VCS_REF \
        --cache-from type=registry,ref=$IMAGE:cache \
        --cache-to type=registry,ref=$IMAGE:cache,mode=max \
        --push \
        .
  only:
    - main
    - tags
    - merge_requests

# ============================================
# 3. TEST
# ============================================
test:
  stage: test
  image: docker:latest
  services:
    - docker:dind
  needs: [build]
  script:
    - docker pull $IMAGE:latest
    - docker run --rm $IMAGE:latest npm test

# ============================================
# 4. SECURITY
# ============================================
security:
  stage: security
  image: docker:latest
  services:
    - docker:dind
  needs: [build]
  script:
    - docker pull $IMAGE:latest
    - trivy image --exit-code 1 --severity CRITICAL,HIGH $IMAGE:latest
    - grype $IMAGE:latest --fail-on high
    - syft $IMAGE:latest -o spdx-json=sbom.spdx.json
  artifacts:
    reports:
      sast: trivy-report.json
    paths:
      - sbom.spdx.json
    expire_in: 1 week

# ============================================
# 5. RELEASE (Sign & Promote)
# ============================================
release:
  stage: release
  image: docker:latest
  needs: [test, security]
  only:
    - tags
  script:
    - apk add --no-cache cosign
    - cosign sign --yes $IMAGE:$VERSION
    - cosign attach sbom --sbom sbom.spdx.json $IMAGE:$VERSION
    - echo "Released $IMAGE:$VERSION"

# ============================================
# 6. DEPLOY
# ============================================
deploy_staging:
  stage: deploy
  image: bitnami/kubectl:latest
  needs: [release]
  environment:
    name: staging
    url: https://staging.example.com
  only:
    - main
  script:
    - kubectl set image deployment/api api=$IMAGE:latest -n staging

deploy_prod:
  stage: deploy
  image: bitnami/kubectl:latest
  needs: [release]
  environment:
    name: production
    url: https://example.com
  only:
    - tags
  when: manual
  script:
    - kubectl set image deployment/api api=$IMAGE:$VERSION -n production
```

---

## 9.4 Registry Management

### Registry Options Comparison

| Registry | Hosting | Auth | Scanning | Replication | Cost |
|----------|---------|------|----------|-------------|------|
| **Docker Hub** | Cloud | Docker ID | Basic | No | Free tier limited |
| **GHCR** | Cloud | GitHub | Trivy | No | Free for public |
| **GCR/Artifact Registry** | Cloud | IAM | Container Analysis | Multi-region | Pay per GB |
| **ECR** | Cloud | IAM | Inspector | Cross-region | Pay per GB |
| **Harbor** | Self-hosted | LDAP/OIDC | Trivy built-in | Multi-registry | Self-managed |
| **Quay** | Cloud/Self | OAuth/Robot | Clair | Geo-replication | Paid |
| **Nexus/JFrog** | Self-hosted | LDAP/SAML | Xray | Full HA | Enterprise |

### GHCR: GitHub Container Registry

```bash
# Login
echo $GITHUB_TOKEN | docker login ghcr.io -u USERNAME --password-stdin

# Push
docker tag myimage:latest ghcr.io/owner/myimage:v1.0.0
docker push ghcr.io/owner/myimage:v1.0.0

# Multi-arch
docker buildx build --platform linux/amd64,linux/arm64 \
  --tag ghcr.io/owner/myimage:v1.0.0 --push .

# Permissions: Package settings → Manage Actions access
```

### Harbor: Self-Hosted Enterprise Registry

```yaml
# docker-compose.harbor.yml (simplified)
version: '2.3'
services:
  harbor:
    image: goharbor/harbor-core:v2.9.0
    environment:
      - CORE_SECRET=changeme
      - CORE_DATABASE_PASSWORD=changeme
      - REGISTRY_STORAGE_FILESYSTEM_ROOTDIRECTORY=/storage
    volumes:
      - harbor_data:/storage
    ports:
      - "80:8080"
      - "443:8443"

# Features: RBAC, replication, vulnerability scanning, signing, webhook
```

### Registry API Operations

```bash
# List repositories
curl -u user:pass https://registry.example.com/v2/_catalog

# List tags
curl -u user:pass https://registry.example.com/v2/myimage/tags/list

# Get manifest
curl -H "Accept: application/vnd.docker.distribution.manifest.v2+json" \
  -u user:pass https://registry.example.com/v2/myimage/manifests/v1.0.0

# Delete tag (requires DELETE enabled)
curl -X DELETE -H "Accept: application/vnd.docker.distribution.manifest.v2+json" \
  -u user:pass https://registry.example.com/v2/myimage/manifests/<digest>

# Get digest
curl -I -H "Accept: application/vnd.docker.distribution.manifest.v2+json" \
  -u user:pass https://registry.example.com/v2/myimage/manifests/v1.0.0
# Docker-Content-Digest: sha256:...
```

---

## 9.5 Image Promotion Strategy

### Tagging Convention

```
# Development
myapp:dev                    # Latest main branch
myapp:pr-123                 # PR builds
myapp:sha-abc123             # Specific commit

# Staging
myapp:staging                # Promoted from dev
myapp:rc-1                   # Release candidate

# Production
myapp:v1.2.3                 # Immutable SemVer
myapp:v1.2                   # Minor pointer
myapp:v1                     # Major pointer
myapp:latest                 # Current stable (optional)

# Special
myapp:canary                 # Canary deployment
myapp:hotfix-1.2.4           # Emergency fix
```

### Promotion Pipeline

```bash
#!/bin/bash
# promote.sh - Promote image between environments

set -euo pipefail

SOURCE_REGISTRY="ghcr.io"
SOURCE_IMAGE="owner/myapp"
TARGET_REGISTRY="ghcr.io"
TARGET_IMAGE="owner/myapp"

PROMOTE_FROM="${1:-staging}"
PROMOTE_TO="${2:-production}"

# Get source digest
DIGEST=$(curl -s -H "Accept: application/vnd.docker.distribution.manifest.v2+json" \
  "https://${SOURCE_REGISTRY}/v2/${SOURCE_IMAGE}/manifests/${PROMOTE_FROM}" \
  | jq -r '.config.digest')

# Create target tag pointing to same digest
curl -X PUT \
  -H "Accept: application/vnd.docker.distribution.manifest.v2+json" \
  -H "Content-Type: application/vnd.docker.distribution.manifest.v2+json" \
  "https://${TARGET_REGISTRY}/v2/${TARGET_IMAGE}/manifests/${PROMOTE_TO}" \
  -d "@<(curl -s -H \"Accept: application/vnd.docker.distribution.manifest.v2+json\" \
    \"https://${SOURCE_REGISTRY}/v2/${SOURCE_IMAGE}/manifests/${PROMOTE_FROM}\")"

echo "Promoted ${SOURCE_IMAGE}:${PROMOTE_FROM} (${DIGEST}) → ${TARGET_IMAGE}:${PROMOTE_TO}"
```

---

## 9.6 Registry Cleanup & Retention

### GHCR Retention Policy (GitHub UI)

```
Settings → Packages → Package settings → Retention policies
- Keep last N versions
- Keep versions newer than N days
- Delete untagged versions after N days
```

### Harbor Retention

```bash
# Harbor API
curl -X POST "https://harbor.example.com/api/v2.0/system/gc/schedule" \
  -H "Content-Type: application/json" \
  -d '{
    "schedule": {
      "type": "Weekly",
      "weekly": {"day": "Sun", "time": "02:00"}
    },
    "job_params": {
      "delete_untagged": true,
      "retention_days": 30,
      "retain_count": 10
    }
  }'
```

### Docker Registry Garbage Collection

```bash
# Dry run
docker exec registry bin/registry garbage-collect --dry-run /etc/docker/registry/config.yml

# Actual
docker exec registry bin/registry garbage-collect /etc/docker/registry/config.yml

# Schedule via cron
0 3 * * 0 docker exec registry bin/registry garbage-collect /etc/docker/registry/config.yml
```

---

## 9.7 Supply Chain Security (SLSA)

### SLSA Levels

| Level | Requirements |
|-------|--------------|
| **SLSA 1** | Build scripted, provenance generated |
| **SLSA 2** | Hosted build service, tamper-resistant provenance |
| **SLSA 3** | Hardened build platform, non-falsifiable provenance |
| **SLSA 4** | Hermetic builds, reproducible, two-person review |

### GitHub Actions: SLSA 3 Provenance

```yaml
# In build-push-action
provenance: true
sbom: true

# Generates: .attestations/manifest.json.intoto.jsonl
# Verify: cosign verify-attestation --type slsaprovenance myimage:tag
```

### Sigstore/Cosign Verification

```bash
# Verify image signed by GitHub Actions
cosign verify ghcr.io/owner/myimage:v1.0.0 \
  --certificate-identity-regexp "https://github.com/owner/repo/.github/workflows/.*" \
  --certificate-oidc-issuer "https://token.actions.githubusercontent.com"

# Verify SLSA provenance
cosign verify-attestation --type slsaprovenance ghcr.io/owner/myimage:v1.0.0
```

---

## 9.8 Local Development ↔ CI Parity

### Act (Run GitHub Actions Locally)

```bash
# Install
curl https://raw.githubusercontent.com/nektos/act/master/install.sh | sudo bash

# Run workflow
act -j build-test
act push -j build-test  # Simulate push event
act pull_request -j test  # Simulate PR

# With secrets
act -s GITHUB_TOKEN=ghp_xxx
```

### Dagger (Programmable CI)

```go
// dagger/main.go
package main

import (
    "context"
    "dagger.io/dagger"
)

func main() {
    ctx := context.Background()
    client, _ := dagger.Connect(ctx, dagger.WithLogOutput(os.Stdout))
    
    // Get source
    src := client.Host().Directory(".")
    
    // Build
    img := client.Container(docker.BuildOptions{
        Dockerfile: "Dockerfile",
    }).Build(src)
    
    // Test
    test := client.Container().
        WithImage(img).
        WithExec([]string{"npm", "test"})
    
    // Publish
    _ = test.Sync(ctx)
}
```

---

## 📚 Further Reading

- [GitHub Actions Docker](https://github.com/docker/actions-toolkit)
- [GitLab CI Docker](https://docs.gitlab.com/ee/ci/docker/)
- [Harbor Documentation](https://goharbor.io/docs/)
- [SLSA Framework](https://slsa.dev/)
- [Sigstore Cosign](https://docs.sigstore.dev/cosign/overview/)

---

**Next**: [Module 10: Orchestration — Swarm, Kubernetes & Production →](./10-orchestration.md)