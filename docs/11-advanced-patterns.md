# Module 11: Advanced Patterns & Anti-Patterns

> **Goal**: Master expert-level patterns — sidecars, init containers, operators, multi-stage caching, and avoid costly anti-patterns.

---

## 11.1 Pattern Mental Model

```
┌─────────────────────────────────────────────────────────────────┐
│                    ADVANCED PATTERNS                            │
│                                                                 │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐  │
│  │  SIDECAR        │  │  INIT CONTAINER │  │  AMBASSADOR     │  │
│  │  (Helper)       │  │  (Setup)        │  │  (Proxy)        │  │
│  ├─────────────────┤  ├─────────────────┤  ├─────────────────┤  │
│  │ • Logging       │  │ • DB migration  │  │ • Service mesh  │  │
│  │ • Metrics       │  │ • Config gen    │  │ • TLS termination│  │
│  │ • Sync          │  │ • Permission fix│  │ • Rate limiting │  │
│  └─────────────────┘  └─────────────────┘  └─────────────────┘  │
│                                                                 │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐  │
│  │  ADAPTER        │  │  OPERATOR       │  │  MULTI-STAGE    │  │
│  │  (Transform)    │  │  (Controller)   │  │  CACHE SHARING  │  │
│  ├─────────────────┤  ├─────────────────┤  ├─────────────────┤  │
│  │ • Log format    │  │ • Custom CRD    │  │ • Shared npm    │  │
│  │ • Metric export │  │ • Reconcile     │  │ • Shared go mod │  │
│  │ • Protocol trans│  │ • Lifecycle     │  │ • Shared cargo  │  │
│  └─────────────────┘  └─────────────────┘  └─────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

---

## 11.2 Sidecar Pattern

### Logging Sidecar

```yaml
# docker-compose.yml
services:
  app:
    image: myapp:latest
    volumes:
      - app_logs:/var/log/app
    logging:
      driver: none  # Disable Docker logging

  log-shipper:
    image: fluent/fluent-bit:latest
    volumes:
      - app_logs:/var/log/app:ro
      - ./fluent-bit.conf:/fluent-bit/etc/fluent-bit.conf:ro
    depends_on:
      - app

volumes:
  app_logs:
```

```conf
# fluent-bit.conf
[SERVICE]
    Flush        5
    Log_Level    info
    Daemon       off

[INPUT]
    Name              tail
    Path              /var/log/app/*.log
    Tag               app.*
    Parser            json
    DB                /var/log/flb_db/app.db
    Mem_Buf_Limit     50MB
    Skip_Long_Lines   On

[OUTPUT]
    Name            stdout
    Match           *
```

### Metrics Sidecar (Prometheus Node Exporter)

```yaml
services:
  app:
    image: myapp:latest
    expose:
      - "9100"

  node-exporter:
    image: prom/node-exporter:latest
    pid: "host"
    network_mode: "host"
    volumes:
      - /:/host:ro,rslave
    command:
      - '--path.rootfs=/host'
```

### File Sync Sidecar (Git Clone)

```yaml
services:
  app:
    image: myapp:latest
    volumes:
      - repo_data:/app/data

  git-sync:
    image: k8s.gcr.io/git-sync:v4.0.0
    volumes:
      - repo_data:/git
    environment:
      GIT_SYNC_REPO: https://github.com/org/config-repo
      GIT_SYNC_BRANCH: main
      GIT_SYNC_ROOT: /git
      GIT_SYNC_DEST: data
      GIT_SYNC_WAIT: 60
    depends_on:
      - app
```

---

## 11.3 Init Container Pattern

```yaml
# docker-compose.yml (using depends_on condition)
services:
  db:
    image: postgres:16-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 5s
      timeout: 5s
      retries: 10

  migrate:
    image: myapp:latest
    command: ["npm", "run", "migrate"]
    depends_on:
      db:
        condition: service_healthy
    environment:
      DATABASE_URL: postgres://postgres:password@db:5432/myapp

  app:
    image: myapp:latest
    depends_on:
      migrate:
        condition: service_completed_successfully
    environment:
      DATABASE_URL: postgres://postgres:password@db:5432/myapp
```

### Kubernetes Init Containers (More Powerful)

```yaml
# deployment.yaml
spec:
  template:
    spec:
      initContainers:
      - name: wait-for-db
        image: busybox:1.36
        command: ['sh', '-c', 'until nc -z db:5432; do sleep 2; done']
      
      - name: run-migrations
        image: myapp:latest
        command: ["npm", "run", "migrate"]
        envFrom:
        - secretRef:
            name: db-secret
      
      - name: fix-permissions
        image: busybox:1.36
        command: ['sh', '-c', 'chown -R 1000:1000 /data']
        volumeMounts:
        - name: data
          mountPath: /data
      
      - name: generate-config
        image: myapp:latest
        command: ["npm", "run", "generate-config"]
        volumeMounts:
        - name: config
          mountPath: /app/config
      
      containers:
      - name: app
        image: myapp:latest
        volumeMounts:
        - name: data
          mountPath: /data
        - name: config
          mountPath: /app/config
```

---

## 11.4 Ambassador / Proxy Pattern

### Service Mesh Sidecar (Envoy)

```yaml
services:
  app:
    image: myapp:latest
    expose:
      - "8080"
    # No ports published - only accessible via ambassador

  envoy:
    image: envoyproxy/envoy:v1.28-latest
    volumes:
      - ./envoy.yaml:/etc/envoy/envoy.yaml:ro
    ports:
      - "80:80"
      - "443:443"
    depends_on:
      - app
```

```yaml
# envoy.yaml
static_resources:
  listeners:
  - name: listener_0
    address:
      socket_address:
        address: 0.0.0.0
        port_value: 80
    filter_chains:
    - filters:
      - name: envoy.filters.network.http_connection_manager
        typed_config:
          "@type": type.googleapis.com/envoy.extensions.filters.network.http_connection_manager.v3.HttpConnectionManager
          stat_prefix: ingress_http
          route_config:
            name: local_route
            virtual_hosts:
            - name: local_service
              domains: ["*"]
              routes:
              - match:
                  prefix: "/"
                route:
                  cluster: app_service
          http_filters:
          - name: envoy.filters.http.router
  clusters:
  - name: app_service
    connect_timeout: 0.25s
    type: LOGICAL_DNS
    lb_policy: ROUND_ROBIN
    load_assignment:
      cluster_name: app_service
      endpoints:
      - lb_endpoints:
        - endpoint:
            address:
              socket_address:
                address: app
                port_value: 8080
```

### TLS Termination Ambassador

```yaml
services:
  app:
    image: myapp:latest
    expose:
      - "8080"
    environment:
      - TLS_ENABLED=false  # App speaks HTTP

  tls-ambassador:
    image: nginx:alpine
    volumes:
      - ./nginx.tls.conf:/etc/nginx/nginx.conf:ro
      - ./certs:/etc/nginx/certs:ro
    ports:
      - "443:443"
    depends_on:
      - app
```

```nginx
# nginx.tls.conf
events {
    worker_connections 1024;
}

http {
    upstream app {
        server app:8080;
    }

    server {
        listen 443 ssl http2;
        server_name myapp.example.com;

        ssl_certificate /etc/nginx/certs/tls.crt;
        ssl_certificate_key /etc/nginx/certs/tls.key;
        ssl_protocols TLSv1.2 TLSv1.3;

        location / {
            proxy_pass http://app;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
        }
    }
}
```

---

## 11.5 Adapter Pattern

### Log Format Adapter

```yaml
services:
  app:
    image: myapp:latest
    # App logs JSON to stdout
    logging:
      driver: none

  log-adapter:
    image: busybox:1.36
    command: >
      sh -c "
        while read line; do
          # Transform JSON to syslog format
          echo \"$line\" | jq -r '\"<\" + (.level | .[0:1] | ascii_upcase) + \">\" + .timestamp + \" \" + .message'
        done
      "
    stdin_open: true
    tty: true
```

### Metrics Adapter (Prometheus → CloudWatch)

```yaml
services:
  app:
    image: myapp:latest
    expose:
      - "9090"

  metrics-adapter:
    image: prometheus/prometheus:v2.47.0
    volumes:
      - ./prometheus.adapter.yml:/etc/prometheus/prometheus.yml:ro
    command:
      - '--config.file=/etc/prometheus/prometheus.yml'
      - '--web.listen-address=:9091'
    depends_on:
      - app
```

```yaml
# prometheus.adapter.yml
global:
  scrape_interval: 15s

scrape_configs:
- job_name: 'app'
  static_configs:
  - targets: ['app:9090']

remote_write:
- url: https://monitoring.us-east-1.amazonaws.com/v1/metrics
  sigv4:
    region: us-east-1
  queue_config:
    max_samples_per_send: 1000
    max_shards: 200
    capacity: 2500
```

---

## 11.6 Operator Pattern (Kubernetes)

### Custom Resource Definition

```yaml
# crd.yaml
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: databases.example.com
spec:
  group: example.com
  versions:
  - name: v1
    served: true
    storage: true
    schema:
      openAPIV3Schema:
        type: object
        properties:
          spec:
            type: object
            properties:
              engine:
                type: string
                enum: [postgres, mysql, mongodb]
              version:
                type: string
              storage:
                type: string
              replicas:
                type: integer
                minimum: 1
                maximum: 5
  scope: Namespaced
  names:
    plural: databases
    singular: database
    kind: Database
    shortNames: [db]
```

### Controller Logic (Go)

```go
// controller.go
func (r *DatabaseReconciler) Reconcile(ctx context.Context, req ctrl.Request) (ctrl.Result, error) {
    var db examplev1.Database
    if err := r.Get(ctx, req.NamespacedName, &db); err != nil {
        return ctrl.Result{}, client.IgnoreNotFound(err)
    }

    // Desired state
    desired := r.buildStatefulSet(&db)
    
    // Current state
    var sts appsv1.StatefulSet
    err := r.Get(ctx, types.NamespacedName{Name: db.Name, Namespace: db.Namespace}, &sts)
    
    if errors.IsNotFound(err) {
        // Create
        return ctrl.Result{}, r.Create(ctx, desired)
    }
    
    if err != nil {
        return ctrl.Result{}, err
    }
    
    // Update if needed
    if !reflect.DeepEqual(sts.Spec, desired.Spec) {
        desired.ResourceVersion = sts.ResourceVersion
        return ctrl.Result{}, r.Update(ctx, desired)
    }
    
    return ctrl.Result{RequeueAfter: 30 * time.Second}, nil
}
```

---

## 11.7 Multi-Stage Cache Sharing (Advanced BuildKit)

### Shared Cache Volume Across Builds

```dockerfile
# syntax = docker/dockerfile:1.7

# ============================================
# STAGE: Base with shared cache volume
# ============================================
FROM node:20-alpine AS base
WORKDIR /app

# Create cache directory (persisted in volume)
RUN mkdir -p /cache/npm /cache/node_modules

# ============================================
# STAGE: Dependencies (uses cache volume)
# ============================================
FROM base AS deps
# Mount shared cache volume
RUN --mount=type=cache,target=/cache/npm \
    --mount=type=cache,target=/cache/node_modules \
    # Symlink cache to where npm expects it
    ln -s /cache/npm /root/.npm && \
    ln -s /cache/node_modules /app/node_modules && \
    # Copy package files
    COPY package*.json ./ && \
    # Install with cache
    npm ci --prefer-offline --no-audit

# ============================================
# STAGE: Builder
# ============================================
FROM deps AS builder
COPY . .
RUN npm run build

# ============================================
# STAGE: Runner
# ============================================
FROM node:20-alpine AS runner
WORKDIR /app
USER node
COPY --from=builder --chown=node:node /app/dist ./dist
COPY --from=builder --chown=node:node /app/node_modules ./node_modules
COPY --from=builder --chown=node:node /app/package.json ./
CMD ["node", "dist/main.js"]
```

### Docker Compose with Cache Volume

```yaml
# docker-compose.build.yml
services:
  builder:
    build:
      context: .
      target: builder
    volumes:
      - npm_cache:/cache/npm
      - node_modules_cache:/cache/node_modules

volumes:
  npm_cache:
  node_modules_cache:
```

```bash
# Build with persistent cache
docker compose -f docker-compose.build.yml build builder
```

---

## 11.8 Anti-Patterns: What to Avoid

| ❌ Anti-Pattern | Why It's Bad | ✅ Solution |
|-----------------|--------------|-------------|
| **Single huge layer** | No cache reuse, huge images | Split RUN, use cache mounts |
| **COPY . . early** | Invalidates cache on any file change | Copy manifests first, source last |
| **RUN apt-get update alone** | Cached forever, stale packages | Combine with install + cleanup |
| **Using `latest` tag** | Unreproducible, surprise breaks | Pin digests or SemVer |
| **Running as root** | Container escape = host root | USER non-root |
| **No health checks** | Orchestrator can't detect failures | HEALTHCHECK in Dockerfile + compose |
| **Bind mounts in prod** | Host dependency, permission issues | Named volumes |
| **Secrets in image/ENV** | Leaked in layers, visible in inspect | Docker secrets / Vault / sealed secrets |
| **No resource limits** | Noisy neighbor, OOM kills | CPU/memory limits + requests |
| **Single replica** | No HA, downtime on deploy | Minimum 2-3 replicas |
| **No graceful shutdown** | Dropped connections on deploy | PID 1 handles SIGTERM, preStop hook |
| **Hardcoded config** | Rebuild for config changes | ConfigMap / env / secrets |
| **No log rotation** | Disk fills up | json-file driver with max-size/max-file |
| **Privileged containers** | Full host access | Drop capabilities, no privileged |
| **Host network mode** | No isolation, port conflicts | Bridge/overlay networks |
| **No multi-arch** | Fails on ARM/Apple Silicon | Buildx multi-platform |
| **No SBOM** | Can't audit supply chain | Syft + cosign attach |
| **No image signing** | Supply chain attacks | Cosign keyless signing |
| **No vulnerability scanning** | Deploy vulnerable images | Trivy/Grype in CI |
| **No build cache** | Slow builds | BuildKit cache mounts + registry cache |

---

## 11.9 Real-World Architecture: Microservices

```
┌─────────────────────────────────────────────────────────────────┐
│                    MICROSERVICES ARCHITECTURE                   │
│                                                                 │
│  ┌──────────────┐                                               │
│  │   INGRESS    │  (nginx / Traefik / Envoy)                   │
│  │  (TLS, Rate  │                                               │
│  │   Limit, Auth)                                               │
│  └──────┬───────┘                                               │
│         │                                                       │
│  ┌──────┴───────┐                                               │
│  │  API GATEWAY │  (Kong / KrakenD / GraphQL Gateway)          │
│  └──────┬───────┘                                               │
│         │                                                       │
│  ┌──────┴──────────────────────────────────────────────┐       │
│  │                    SERVICE MESH                      │       │
│  │  (Istio / Linkerd / Consul Connect)                 │       │
│  │  ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐        │       │
│  │  │  AUTH  │ │  USER  │ │ ORDER  │ │ PAYMENT│        │       │
│  │  │ SERVICE│ │ SERVICE│ │ SERVICE│ │ SERVICE│        │       │
│  │  └────┬───┘ └────┬───┘ └────┬───┘ └────┬───┘        │       │
│  └───────┼───────────┼───────────┼───────────┼───────────┘       │
│          │           │           │           │                   │
│  ┌───────┴───────────┴───────────┴───────────┴───────────┐       │
│  │                      DATA LAYER                         │       │
│  │  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐       │       │
│  │  │PostgreSQL│ │  Redis  │ │MongoDB  │ │ Kafka   │       │       │
│  │  │(Primary) │ │(Cache)  │ │(Documents)│ │(Events) │       │       │
│  │  └─────────┘ └─────────┘ └─────────┘ └─────────┘       │       │
│  └──────────────────────────────────────────────────────────┘       │
└─────────────────────────────────────────────────────────────────┘
```

### Service Template

```yaml
# k8s/service-template.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ .Values.name }}
spec:
  replicas: {{ .Values.replicas | default 3 }}
  selector:
    matchLabels:
      app: {{ .Values.name }}
  template:
    metadata:
      labels:
        app: {{ .Values.name }}
        version: {{ .Chart.AppVersion }}
      annotations:
        prometheus.io/scrape: "true"
        prometheus.io/port: "9090"
        prometheus.io/path: "/metrics"
    spec:
      serviceAccountName: {{ .Values.name }}
      securityContext:
        runAsNonRoot: true
        runAsUser: 1000
        fsGroup: 1000
      containers:
      - name: {{ .Values.name }}
        image: "{{ .Values.image.repository }}:{{ .Values.image.tag }}"
        imagePullPolicy: Always
        ports:
        - containerPort: {{ .Values.port | default 8080 }}
          name: http
        - containerPort: 9090
          name: metrics
        env:
        - name: SERVICE_NAME
          value: {{ .Values.name }}
        - name: LOG_LEVEL
          value: {{ .Values.logLevel | default "info" }}
        resources:
          requests:
            cpu: {{ .Values.resources.requests.cpu | default "100m" }}
            memory: {{ .Values.resources.requests.memory | default "128Mi" }}
          limits:
            cpu: {{ .Values.resources.limits.cpu | default "500m" }}
            memory: {{ .Values.resources.limits.memory | default "512Mi" }}
        livenessProbe:
          httpGet:
            path: /health/live
            port: http
          initialDelaySeconds: 10
          periodSeconds: 30
        readinessProbe:
          httpGet:
            path: /health/ready
            port: http
          initialDelaySeconds: 5
          periodSeconds: 10
        lifecycle:
          preStop:
            exec:
              command: ["/bin/sh", "-c", "sleep 10"]
      # Sidecar: metrics exporter
      {{- if .Values.sidecars.metrics }}
      - name: metrics-exporter
        image: {{ .Values.sidecars.metrics.image }}
        ports:
        - containerPort: 9090
      {{- end }}
      # Sidecar: log shipper
      {{- if .Values.sidecars.logging }}
      - name: log-shipper
        image: {{ .Values.sidecars.logging.image }}
        volumeMounts:
        - name: logs
          mountPath: /var/log
      {{- end }}
      volumes:
      {{- if .Values.sidecars.logging }}
      - name: logs
        emptyDir: {}
      {{- end }}
---
apiVersion: v1
kind: Service
metadata:
  name: {{ .Values.name }}
spec:
  selector:
    app: {{ .Values.name }}
  ports:
  - port: 80
    targetPort: http
    name: http
  - port: 9090
    targetPort: metrics
    name: metrics
```

---

## 📚 Further Reading

- [Kubernetes Patterns](https://kubernetes.io/docs/concepts/workloads/pods/init-containers/)
- [Service Mesh Patterns](https://istio.io/latest/docs/concepts/what-is-istio/)
- [Operator Framework](https://operatorframework.io/)
- [BuildKit Cache](https://docs.docker.com/build/cache/)
- [12-Factor App](https://12factor.net/)

---

**Next**: [Module 12: Ecosystem Tools →](./12-ecosystem.md)