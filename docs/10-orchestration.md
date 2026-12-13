# Module 10: Orchestration — Swarm, Kubernetes & Production Deployment

> **Goal**: Run containers at scale. Master Docker Swarm (native), Kubernetes (industry standard), and production deployment patterns.

---

## 10.1 Orchestration Mental Model

```
┌─────────────────────────────────────────────────────────────────┐
│                    ORCHESTRATION LAYERS                         │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  APPLICATION DEFINITION                                 │   │
│  │  Compose → Stack → Helm / Kustomize / Operators        │   │
│  └─────────────────────────────────────────────────────────┘   │
│                              │                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  SCHEDULER                                              │   │
│  │  Swarm: Built-in     K8s: kube-scheduler (pluggable)   │   │
│  └─────────────────────────────────────────────────────────┘   │
│                              │                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  SERVICE DISCOVERY & LOAD BALANCING                     │   │
│  │  Swarm: DNS + IPVS    K8s: CoreDNS + kube-proxy/Service│   │
│  └─────────────────────────────────────────────────────────┘   │
│                              │                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  STORAGE ORCHESTRATION                                  │   │
│  │  Swarm: Volume plugins   K8s: CSI drivers              │   │
│  └─────────────────────────────────────────────────────────┘   │
│                              │                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  NODE AGENT (Container Runtime)                         │   │
│  │  Swarm: dockerd          K8s: containerd / CRI-O        │   │
│  └─────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

---

## 10.2 Docker Swarm: Native Orchestration

### Initialize Swarm

```bash
# Manager node
docker swarm init --advertise-addr 192.168.1.10
# Output: join tokens for workers/managers

# Worker node
docker swarm join --token SWMTKN-1-xxx 192.168.1.10:2377

# List nodes
docker node ls

# Promote worker to manager
docker node promote worker1
```

### Deploy Stack (Compose → Swarm)

```yaml
# docker-compose.swarm.yml
version: '3.8'

services:
  web:
    image: myregistry.com/myapp:v1.0.0
    ports:
      - target: 80
        published: 80
        mode: host  # host mode for external LB, ingress for mesh
    networks:
      - frontend
    deploy:
      replicas: 3
      restart_policy:
        condition: on-failure
        delay: 5s
        max_attempts: 3
      update_config:
        parallelism: 1
        delay: 10s
        order: start-first
        failure_action: rollback
      rollback_config:
        parallelism: 0
        delay: 0s
        order: stop-first
      placement:
        constraints:
          - node.role == worker
        preferences:
          - spread: node.labels.zone
      resources:
        limits:
          cpus: "0.5"
          memory: 512M
        reservations:
          cpus: "0.25"
          memory: 256M
      labels:
        com.example.version: "1.0.0"

  api:
    image: myregistry.com/myapi:v1.0.0
    networks:
      - frontend
      - backend
    deploy:
      replicas: 2
      restart_policy:
        condition: on-failure
      update_config:
        parallelism: 1
        delay: 10s
      resources:
        limits:
          cpus: "1"
          memory: 1G

  db:
    image: postgres:16-alpine
    networks:
      - backend
    volumes:
      - postgres_data:/var/lib/postgresql/data
    deploy:
      replicas: 1
      placement:
        constraints:
          - node.labels.storage == ssd
      resources:
        limits:
          memory: 2G
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

networks:
  frontend:
    driver: overlay
    attachable: true
  backend:
    driver: overlay
    internal: true

volumes:
  postgres_data:

secrets:
  db_password:
    external: true
```

### Deploy Commands

```bash
# Deploy
docker stack deploy -c docker-compose.swarm.yml myapp

# List stacks
docker stack ls

# List services
docker stack services myapp

# List tasks (containers)
docker stack ps myapp

# Scale
docker service scale myapp_web=5

# Update image
docker service update --image myregistry.com/myapp:v1.1.0 myapp_web

# Rollback
docker service rollback myapp_web

# Remove stack
docker stack rm myapp
```

### Swarm Networking

```bash
# Ingress network (created automatically)
docker network ls | grep ingress

# Service discovery: tasks.service.network
# DNS: tasks.web.myapp_frontend

# Publish modes:
# - ingress (default): mesh routing, any node port → service
# - host: direct port binding, no mesh
# - host with published port: host mode + port mapping
```

### Swarm Secrets & Configs

```bash
# Create secret
echo "mypassword" | docker secret create db_password -

# Create config
docker config create nginx_conf ./nginx.conf

# Use in service
docker service create \
  --secret db_password \
  --config nginx_conf \
  myimage
```

---

## 10.3 Kubernetes: Industry Standard

### Core Concepts Mapping

| Docker/Swarm | Kubernetes | Description |
|--------------|------------|-------------|
| Container | Pod | Smallest deployable unit (1+ containers) |
| Service | Service | Load balancer + DNS |
| Stack | Deployment/StatefulSet | Manage replica sets |
| Compose | Helm/Kustomize | Package management |
| Volume | PersistentVolume/PVC | Storage abstraction |
| Secret | Secret | Base64 encoded (not encrypted by default) |
| Config | ConfigMap | Non-sensitive config |
| Network | CNI (Calico, Cilium, Flannel) | Pod networking |
| Node | Node | Worker machine |

### Basic Resources

```yaml
# deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: myapp
  labels:
    app: myapp
spec:
  replicas: 3
  selector:
    matchLabels:
      app: myapp
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: myapp
    spec:
      containers:
      - name: myapp
        image: myregistry.com/myapp:v1.0.0
        imagePullPolicy: Always
        ports:
        - containerPort: 3000
        env:
        - name: NODE_ENV
          value: "production"
        - name: DB_PASSWORD
          valueFrom:
            secretKeyRef:
              name: db-secret
              key: password
        resources:
          requests:
            cpu: "250m"
            memory: "256Mi"
          limits:
            cpu: "500m"
            memory: "512Mi"
        livenessProbe:
          httpGet:
            path: /health
            port: 3000
          initialDelaySeconds: 10
          periodSeconds: 30
        readinessProbe:
          httpGet:
            path: /ready
            port: 3000
          initialDelaySeconds: 5
          periodSeconds: 10
        securityContext:
          runAsNonRoot: true
          runAsUser: 1000
          allowPrivilegeEscalation: false
          readOnlyRootFilesystem: true
          capabilities:
            drop: ["ALL"]
      securityContext:
        fsGroup: 1000
      volumes:
      - name: tmp
        emptyDir:
          medium: Memory
          sizeLimit: 100Mi
```

```yaml
# service.yaml
apiVersion: v1
kind: Service
metadata:
  name: myapp
spec:
  selector:
    app: myapp
  ports:
  - port: 80
    targetPort: 3000
  type: ClusterIP  # ClusterIP, NodePort, LoadBalancer
```

```yaml
# ingress.yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: myapp
  annotations:
    nginx.ingress.kubernetes.io/rewrite-target: /
    cert-manager.io/cluster-issuer: letsencrypt-prod
spec:
  tls:
  - hosts:
    - myapp.example.com
    secretName: myapp-tls
  rules:
  - host: myapp.example.com
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: myapp
            port:
              number: 80
```

### Apply & Manage

```bash
# Apply
kubectl apply -f deployment.yaml
kubectl apply -f service.yaml
kubectl apply -f ingress.yaml

# Check status
kubectl get pods -l app=myapp
kubectl get deployments
kubectl get services

# Logs
kubectl logs -l app=myapp -f
kubectl logs -l app=myapp --previous  # Previous container

# Exec
kubectl exec -it <pod> -- sh

# Port forward
kubectl port-forward svc/myapp 3000:80

# Scale
kubectl scale deployment myapp --replicas=5

# Rollout
kubectl rollout status deployment/myapp
kubectl rollout history deployment/myapp
kubectl rollout undo deployment/myapp
kubectl rollout undo deployment/myapp --to-revision=2
```

### Helm: Package Manager

```bash
# Install chart
helm repo add bitnami https://charts.bitnami.com/bitnami
helm install mydb bitnami/postgresql

# Create own chart
helm create myapp
# Edit Chart.yaml, values.yaml, templates/

# Install with values
helm install myapp ./myapp -f values-prod.yaml

# Upgrade
helm upgrade myapp ./myapp -f values-prod.yaml

# Rollback
helm rollback myapp 2
```

### Kustomize: Native Customization

```yaml
# kustomization.yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization

resources:
  - deployment.yaml
  - service.yaml
  - ingress.yaml

commonLabels:
  app: myapp
  environment: production

images:
  - name: myapp
    newTag: v1.0.0

patchesStrategicMerge:
  - replicas-patch.yaml

configMapGenerator:
  - name: app-config
    literals:
      - LOG_LEVEL=info
      - FEATURE_FLAG=true

secretGenerator:
  - name: app-secrets
    envs:
      - .env.prod
```

```bash
# Apply
kubectl apply -k .

# Preview
kubectl kustomize .
```

---

## 10.4 Compose → Kubernetes Migration

### Kompose (Automatic Conversion)

```bash
# Install
curl -L https://github.com/kubernetes/kompose/releases/download/v1.31.0/kompose-linux-amd64 -o kompose
chmod +x kompose && sudo mv kompose /usr/local/bin/

# Convert
kompose convert -f docker-compose.yml -o k8s/

# Convert with specific options
kompose convert \
  -f docker-compose.yml \
  -f docker-compose.prod.yml \
  -o k8s/ \
  --chart \
  --build local \
  --replicas 3
```

### Manual Migration Checklist

| Compose | Kubernetes |
|---------|------------|
| `services` | `Deployment` + `Service` |
| `volumes` | `PersistentVolumeClaim` |
| `networks` | `NetworkPolicy` + `Service` |
| `secrets` | `Secret` |
| `configs` | `ConfigMap` |
| `deploy.resources` | `resources.requests/limits` |
| `deploy.replicas` | `spec.replicas` |
| `healthcheck` | `livenessProbe` + `readinessProbe` |
| `depends_on` | `initContainers` or ordering |
| `restart` | `restartPolicy: Always` |

---

## 10.5 Production Deployment Patterns

### Blue-Green Deployment

```yaml
# k8s: Two services, switch traffic
apiVersion: v1
kind: Service
metadata:
  name: myapp-blue
spec:
  selector:
    app: myapp
    version: blue
---
apiVersion: v1
kind: Service
metadata:
  name: myapp-green
spec:
  selector:
    app: myapp
    version: green
---
# Ingress points to active service
# Switch by updating Ingress backend
```

### Canary Deployment

```yaml
# Argo Rollouts / Flagger
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: myapp
spec:
  replicas: 10
  strategy:
    canary:
      steps:
      - setWeight: 10
      - pause: {duration: 5m}
      - setWeight: 30
      - pause: {duration: 10m}
      - setWeight: 50
      - pause: {duration: 10m}
      - setWeight: 100
      canaryMetadata:
        labels:
          role: canary
      stableMetadata:
        labels:
          role: stable
  selector:
    matchLabels:
      app: myapp
  template:
    metadata:
      labels:
        app: myapp
    spec:
      containers:
      - name: myapp
        image: myapp:v1.1.0
```

### Rolling Update (Default)

```yaml
# Deployment strategy
spec:
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 25%      # Extra pods above replica count
      maxUnavailable: 0  # Zero downtime
```

---

## 10.6 GitOps: ArgoCD / Flux

### ArgoCD Application

```yaml
# application.yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: myapp
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://github.com/owner/infra.git
    targetRevision: main
    path: k8s/overlays/production
  destination:
    server: https://kubernetes.default.svc
    namespace: production
  syncPolicy:
    automated:
      prune: true
      selfHeal: true
    syncOptions:
    - CreateNamespace=true
    retry:
      limit: 5
      backoff:
        duration: 5s
        factor: 2
        maxDuration: 3m
```

### Flux Kustomization

```yaml
# flux-kustomization.yaml
apiVersion: kustomize.toolkit.fluxcd.io/v1
kind: Kustomization
metadata:
  name: myapp
  namespace: flux-system
spec:
  interval: 10m
  path: ./k8s/overlays/production
  prune: true
  sourceRef:
    kind: GitRepository
    name: infra
  healthChecks:
  - apiVersion: apps/v1
    kind: Deployment
    name: myapp
    namespace: production
```

---

## 10.7 Observability in Production

### Metrics (Prometheus)

```yaml
# ServiceMonitor for Prometheus Operator
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: myapp
spec:
  selector:
    matchLabels:
      app: myapp
  endpoints:
  - port: metrics
    path: /metrics
    interval: 30s
```

### Logging (Loki)

```yaml
# Promtail config
clients:
  - url: http://loki:3100/loki/api/v1/push

positions:
  filename: /tmp/positions.yaml

scrape_configs:
- job_name: kubernetes-pods
  kubernetes_sd_configs:
  - role: pod
  relabel_configs:
  - source_labels: [__meta_kubernetes_pod_label_app]
    action: keep
    regex: myapp
```

### Tracing (Jaeger/Tempo)

```yaml
# OpenTelemetry Collector
receivers:
  otlp:
    protocols:
      grpc:
      http:

exporters:
  jaeger:
    endpoint: jaeger:14250
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [jaeger]
```

---

## 10.8 Disaster Recovery

### Backup Strategy

```bash
# Velero (Kubernetes backup)
velero install \
  --provider aws \
  --plugins velero/velero-plugin-for-aws:v1.8.0 \
  --bucket my-velero-backups \
  --backup-location-config region=us-east-1 \
  --snapshot-location-config region=us-east-1

# Schedule
velero schedule create daily-backup --schedule "0 2 * * *" --include-namespaces production

# Restore
velero restore create --from-backup daily-backup-20240115
```

### Etcd Backup (Kubernetes Control Plane)

```bash
# On control plane node
ETCDCTL_API=3 etcdctl snapshot save /backup/etcd-snapshot.db \
  --endpoints=https://127.0.0.1:2379 \
  --cacert=/etc/kubernetes/pki/etcd/ca.crt \
  --cert=/etc/kubernetes/pki/etcd/server.crt \
  --key=/etc/kubernetes/pki/etcd/server.key
```

---

## 📚 Further Reading

- [Docker Swarm Documentation](https://docs.docker.com/engine/swarm/)
- [Kubernetes Documentation](https://kubernetes.io/docs/home/)
- [Helm](https://helm.sh/docs/)
- [Kustomize](https://kubectl.docs.kubernetes.io/references/kustomize/)
- [ArgoCD](https://argo-cd.readthedocs.io/)
- [Flux](https://fluxcd.io/)
- [Velero](https://velero.io/)

---

**Next**: [Module 11: Advanced Patterns & Anti-Patterns →](./11-advanced-patterns.md)