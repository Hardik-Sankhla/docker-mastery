# Docker Compose Specification Reference

> **Complete docker-compose.yml schema reference (Compose Spec v2).**

---

## 📋 Top-Level Structure

```yaml
# docker-compose.yml
# No version: key needed in v2+

services:      # REQUIRED: Container definitions
networks:      # Custom networks
volumes:       # Named volumes
configs:       # Configuration files (non-sensitive)
secrets:       # Sensitive data (passwords, keys)
```

---

## 🔧 Service Configuration (Complete)

```yaml
services:
  service_name:
    # Build configuration
    build:
      context: .                    # Build context path
      dockerfile: Dockerfile        # Dockerfile name
      target: runner                # Multi-stage target
      args:                         # Build arguments
        VERSION: "1.0.0"
      cache_from:                   # External cache sources
        - myregistry/app:cache
      tags:                         # Additional tags
        - myapp:latest
        - myapp:v1.0.0
      secrets:                      # Build-time secrets (BuildKit)
        - npmrc
      ssh:
        - default                   # SSH agent forwarding
      labels:                       # Image labels
        org.opencontainers.image.version: "1.0.0"
      extra_hosts:                  # /etc/hosts entries
        host.docker.internal: host-gateway
      network: host                 # Build network mode
      pull: true                    # Always pull base image
      no_cache: false               # Disable cache
      shm_size: 1g                  # Shared memory size

    # Image (alternative to build)
    image: myregistry.com/myapp:v1.0.0
    platform: linux/amd64           # Force platform

    # Container identity
    container_name: mycontainer     # Custom name (no scale)
    hostname: myhost                # Container hostname
    domainname: example.com         # Domain name
    user: "1000:1000"               # UID:GID or user:group
    working_dir: /app               # Working directory
    entrypoint: ["node", "app.js"]  # Override ENTRYPOINT
    command: ["--port", "3000"]     # Override CMD
    environment:                    # Environment variables
      NODE_ENV: production
      DEBUG: "false"
    env_file:                       # Load from file(s)
      - .env
      - .env.prod
    expose:                         # Internal ports (no host mapping)
      - "3000"
      - "8080"
    ports:                          # Host port mapping
      - "80:80"
      - "443:443"
      - "127.0.0.1:8080:80"
      - "3000-3010:3000-3010"
      - "53:53/udp"
    volumes:                        # Mounts
      - ./src:/app/src:ro
      - named_volume:/data
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
        bind:
          propagation: rprivate
      - type: volume
        source: db_data
        target: /var/lib/postgresql/data
        volume:
          nocopy: true
      - type: tmpfs
        target: /tmp
        tmpfs:
          size: 100m
          mode: 1777
    tmpfs:                          # Short syntax for tmpfs
      - /run:size=50m
      - /tmp:size=100m
    configs:                        # Config mounts
      - source: nginx_conf
        target: /etc/nginx/nginx.conf
        mode: 0444
    secrets:                        # Secret mounts
      - source: db_password
        target: /run/secrets/db_password
        mode: 0400
    depends_on:                     # Startup dependencies
      db:
        condition: service_healthy
      redis:
        condition: service_started
      migrate:
        condition: service_completed_successfully
    links:                          # Legacy (use networks)
      - db:database
    external_links:                 # Links to external containers
      - redis_1:redis
    network_mode: bridge            # Network mode
    networks:                       # Attach to networks
      - frontend
      - backend
    dns:                            # Custom DNS servers
      - 1.1.1.1
      - 8.8.8.8
    dns_opt:                        # DNS options
      - ndots:2
    dns_search:                     # DNS search domains
      - example.com
    extra_hosts:                    # /etc/hosts entries
      - "host.docker.internal:host-gateway"
      - "api.local:127.0.0.1"
    cap_add:                        # Add capabilities
      - NET_BIND_SERVICE
    cap_drop:                       # Drop capabilities
      - ALL
    privileged: false               # Privileged mode
    security_opt:                   # Security options
      - no-new-privileges:true
      - seccomp:./seccomp.json
      - apparmor:docker-myprofile
    sysctls:                        # Kernel parameters
      net.core.somaxconn: 1024
    ulimits:                        # Ulimits
      nofile:
        soft: 64000
        hard: 64000
    pids_limit: 100                 # Max processes
    read_only: true                 # Read-only root filesystem
    stdin_open: false               # Keep STDIN open
    tty: false                      # Allocate TTY
    restart: unless-stopped         # Restart policy
    stop_grace_period: 10s          # Stop timeout
    stop_signal: SIGTERM            # Stop signal
    isolation: default              # Isolation technology
    deploy:                         # Deploy configuration (Swarm/K8s)
      replicas: 3
      resources:
        limits:
          cpus: "0.5"
          memory: 512M
        reservations:
          cpus: "0.25"
          memory: 256M
      restart_policy:
        condition: on-failure
        delay: 5s
        max_attempts: 3
        window: 120s
      placement:
        constraints:
          - node.role == worker
        preferences:
          - spread: node.labels.zone
      update_config:
        parallelism: 1
        delay: 10s
        order: start-first
        failure_action: rollback
        monitor: 5s
        max_failure_ratio: 0.3
      rollback_config:
        parallelism: 0
        delay: 0s
        order: stop-first
        failure_action: pause
      labels:
        com.example.version: "1.0.0"
    logging:                        # Logging driver
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"
        labels: "service"
        env: "NODE_ENV"
    healthcheck:                    # Health check
      test: ["CMD", "curl", "-f", "http://localhost:3000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 10s
      start_interval: 5s
      disable: false
    init: true                      # Use init process (tini)
    profiles:                       # Profiles for conditional start
      - dev
      - full
    extends:                        # Extend from another service
      file: docker-compose.base.yml
      service: base_service
    labels:                         # Container labels
      com.example.description: "My service"
    runtime: runc                   # Runtime
    cgroup: host                    # Cgroup namespace
    cgroup_parent: ""               # Parent cgroup
    ipc: shareable                  # IPC namespace
    pid: host                       # PID namespace
    userns_mode: ""                 # User namespace mode
    shm_size: 64m                   # Shared memory size
```

---

## 🌐 Networks Configuration

```yaml
networks:
  frontend:
    driver: bridge                  # bridge, overlay, host, macvlan, none
    driver_opts:
      com.docker.network.bridge.name: br-frontend
      com.docker.network.bridge.enable_icc: "true"
      com.docker.network.bridge.enable_ip_masquerade: "true"
      com.docker.network.driver.mtu: "1500"
    enable_ipv6: false
    internal: false                 # No external access
    attachable: true                # Allow standalone containers
    ipam:
      driver: default
      config:
        - subnet: 172.20.0.0/16
          gateway: 172.20.0.1
          ip_range: 172.20.10.0/24
    labels:
      com.example.description: "Frontend network"
    external: false                 # Use existing network
    name: my-custom-name            # Custom network name

  backend:
    driver: overlay
    internal: true                  # Completely isolated
    attachable: true

  external_net:
    external: true
    name: pre-existing-network
```

---

## 💾 Volumes Configuration

```yaml
volumes:
  postgres_data:
    driver: local                   # local, nfs, rexray, etc.
    driver_opts:
      type: none
      o: bind
      device: /mnt/data/postgres
    labels:
      com.example.backup: "daily"
    external: false
    name: my-postgres-data

  redis_data:
    driver: local

  external_volume:
    external: true
    name: pre-existing-volume
```

---

## 📄 Configs Configuration

```yaml
configs:
  nginx_conf:
    file: ./nginx/nginx.conf        # From file
    name: nginx-conf-v1             # Custom name in Docker
    labels:
      com.example.version: "1.0"

  app_config:
    content: |                      # Inline content
      debug: false
      log_level: info
      features:
        - auth
        - api
    name: app-config

  external_config:
    external: true
    name: pre-existing-config
```

---

## 🔐 Secrets Configuration

```yaml
secrets:
  db_password:
    file: ./secrets/db_password.txt # From file
    name: db-password-v1
    labels:
      com.example.rotation: "90d"

  api_key:
    environment: API_KEY            # From environment variable
    name: api-key

  tls_cert:
    external: true                  # Pre-created secret
    name: tls-cert-prod

  generic_secret:
    content: "inline-secret-value"  # Inline (not recommended for real secrets)
```

---

## 🔄 Variable Substitution

```yaml
# .env file (auto-loaded if in same directory)
# DB_USER=postgres
# DB_PASSWORD=secret
# TAG=v1.0.0

services:
  db:
    image: postgres:${TAG:-16-alpine}  # Default if not set
    environment:
      POSTGRES_USER: ${DB_USER}
      POSTGRES_PASSWORD: ${DB_PASSWORD}
    # ${VAR:-default}  - default if unset/empty
    # ${VAR:-}         - empty string if unset
    # ${VAR?error}     - error if unset
```

### Precedence Order (Highest to Lowest)
1. Compose file `environment:`
2. `env_file:` (in order listed)
3. `.env` file in project directory
4. Shell environment
5. Dockerfile `ENV`

---

## 🏷️ Profiles

```yaml
services:
  frontend:
    profiles: ["dev", "full"]
    build: ./frontend

  api:
    profiles: ["dev", "full", "api-only"]
    build: ./api

  db:
    profiles: ["dev", "full", "api-only"]
    image: postgres:16-alpine

# Usage:
# docker compose --profile dev up
# docker compose --profile api-only up
# docker compose --profile full up
```

---

## 📦 Deploy (Swarm) Configuration

```yaml
deploy:
  replicas: 3
  mode: replicated                # replicated, global
  resources:
    limits:
      cpus: "0.5"
      memory: 512M
    reservations:
      cpus: "0.25"
      memory: 256M
  restart_policy:
    condition: on-failure         # none, on-failure, any
    delay: 5s
    max_attempts: 3
    window: 120s
  placement:
    constraints:
      - node.role == worker
      - node.labels.disk == ssd
    preferences:
      - spread: node.labels.zone
    max_replicas_per_node: 1
  update_config:
    parallelism: 1
    delay: 10s
    order: start-first            # start-first, stop-first
    failure_action: rollback      # continue, rollback, pause
    monitor: 5s
    max_failure_ratio: 0.3
  rollback_config:
    parallelism: 0
    delay: 0s
    order: stop-first
    failure_action: pause
  labels:
    com.example.version: "1.0.0"
  endpoint_mode: vip              # vip, dnsrr
  healthcheck:                    # Same as service healthcheck
  init: true
```

---

## 🔗 Includes (Modular Compose)

```yaml
# docker-compose.yml
include:
  - path: docker-compose.db.yml
  - path: docker-compose.cache.yml
    env_file: .env.cache
  - path: docker-compose.monitoring.yml
    project_directory: ../monitoring
```

---

## ✅ Validation Commands

```bash
# Validate syntax
docker compose config

# Validate and show resolved config
docker compose config --services
docker compose config --volumes
docker compose config --networks

# Dry run
docker compose up --dry-run
```

---

## 📝 Complete Example

```yaml
# docker-compose.yml
services:
  web:
    build:
      context: ./frontend
      dockerfile: Dockerfile
      target: runner
      args:
        VITE_API_URL: https://api.example.com
    ports:
      - "80:80"
      - "443:443"
    depends_on:
      api:
        condition: service_healthy
    networks:
      - frontend
    deploy:
      replicas: 2
      resources:
        limits:
          memory: 256M
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost/health"]
      interval: 30s
      timeout: 10s
      retries: 3
    restart: unless-stopped
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"

  api:
    build:
      context: ./backend
      target: runner
    env_file:
      - .env
    environment:
      DATABASE_URL: postgres://${DB_USER}:${DB_PASSWORD}@db:5432/${DB_NAME}
      REDIS_URL: redis://cache:6379
    depends_on:
      db:
        condition: service_healthy
      cache:
        condition: service_started
    networks:
      - frontend
      - backend
    deploy:
      replicas: 3
      resources:
        limits:
          cpus: "1"
          memory: 1G
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:3000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
    restart: unless-stopped
    logging:
      driver: json-file
      options:
        max-size: "50m"
        max-file: "5"

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: ${DB_USER}
      POSTGRES_PASSWORD: ${DB_PASSWORD}
      POSTGRES_DB: ${DB_NAME}
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./init-scripts:/docker-entrypoint-initdb.d:ro
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${DB_USER} -d ${DB_NAME}"]
      interval: 10s
      timeout: 5s
      retries: 5
      start_period: 30s
    networks:
      - backend
    deploy:
      resources:
        limits:
          memory: 2G
    restart: unless-stopped

  cache:
    image: redis:7-alpine
    command: redis-server --appendonly yes --maxmemory 256mb --maxmemory-policy allkeys-lru
    volumes:
      - redis_data:/data
    networks:
      - backend
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
    deploy:
      resources:
        limits:
          memory: 512M
    restart: unless-stopped

volumes:
  postgres_data:
    driver: local
  redis_data:
    driver: local

networks:
  frontend:
    driver: bridge
  backend:
    driver: bridge
    internal: true
```

---

## 🎯 Key Differences: v1 vs v2 vs v3

| Feature | v1 (legacy) | v2 | v3 (Swarm) |
|---------|-------------|-----|------------|
| `version:` key | Required | Optional | Optional |
| `deploy:` | No | No | Yes |
| `healthcheck` | No | Yes | Yes |
| `depends_on` conditions | No | Yes | Yes |
| `profiles` | No | Yes | Yes |
| `configs`/`secrets` | No | No | Yes |
| `extends` | Yes | Yes | Yes |
| `include` | No | Yes | Yes |

**Use v2+ syntax (no version key) for maximum compatibility.**