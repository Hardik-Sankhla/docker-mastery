# Module 03: Docker Compose Mastery — Multi-Container Orchestration

> **Goal**: Master Docker Compose v2 for local development, CI, and production deployments. Every key: services, networks, volumes, configs, secrets, healthchecks, profiles, includes.

---

## 3.1 Compose File Structure (v2 Schema)

```yaml
# docker-compose.yml — No top-level `version:` needed in v2+
# Schema: https://github.com/compose-spec/compose-spec

services:      # Container definitions (REQUIRED)
networks:      # Custom networks
volumes:       # Named volumes
configs:       # Configuration files (non-sensitive)
secrets:       # Sensitive data (passwords, keys, certs)
```

---

## 3.2 Services: Complete Configuration Reference

### Build vs Image

```yaml
services:
  # Build from local Dockerfile
  api:
    build:
      context: ./backend
      dockerfile: Dockerfile.prod
      target: runner          # Multi-stage target
      args:                   # Build args (NOT secrets!)
        BUILD_VERSION: "1.0.0"
      cache_from:             # External cache sources
        - myregistry/api:cache
      tags:                   # Multiple tags
        - myapp/api:latest
        - myapp/api:v1.0.0
      secrets:                # Build-time secrets (BuildKit)
        - npmrc
      ssh:
        - default             # SSH agent forwarding

  # Pull from registry
  db:
    image: postgres:16-alpine
    platform: linux/amd64     # Force platform (multi-arch)
```

### Ports & Networking

```yaml
services:
  web:
    ports:
      # HOST:CONTAINER (host port published)
      - "80:80"
      - "443:443"
      # Host IP binding
      - "127.0.0.1:8080:80"
      # UDP
      - "53:53/udp"
      # Range
      - "3000-3010:3000-3010"

    # Internal only (no host binding) — service-to-service
    expose:
      - "3000"
      - "8080"

    # Network mode
    network_mode: bridge      # Default: project network
    # network_mode: host      # Host networking (Linux only)
    # network_mode: "service:db"  # Share network namespace
```

### Environment & Secrets

```yaml
services:
  api:
    # Inline (visible in `docker compose config`)
    environment:
      NODE_ENV: production
      LOG_LEVEL: info

    # From .env file (auto-loaded if in same dir)
    env_file:
      - .env
      - .env.prod

    # From configs (non-sensitive files)
    configs:
      - source: nginx_conf
        target: /etc/nginx/nginx.conf
        mode: 0444

    # From secrets (sensitive, mounted in /run/secrets/)
    secrets:
      - source: db_password
        target: /run/secrets/db_password
        mode: 0400
      - source: api_key
        target: /run/secrets/api_key
```

### Volumes: Bind Mounts vs Named Volumes

```yaml
services:
  api:
    volumes:
      # BIND MOUNT — Host path → Container (dev: live reload)
      - ./src:/app/src:ro              # Read-only
      - ./config:/app/config:rw        # Read-write (default)
      - type: bind
        source: ./data
        target: /data
        read_only: false
        bind:
          propagation: rshared         # rprivate | rshared | rslave

      # NAMED VOLUME — Docker-managed (prod: persistence)
      - postgres_data:/var/lib/postgresql/data
      - type: volume
        source: redis_data
        target: /data
        volume:
          nocopy: true                # Don't copy image data to volume

      # TMPFS — In-memory (ephemeral, fast)
      - type: tmpfs
        target: /tmp
        tmpfs:
          size: 100m
          mode: 1777

      # CACHE MOUNT (BuildKit only, build-time)
      # Not valid in compose runtime — use in Dockerfile RUN --mount=type=cache
```

### Healthchecks: The Foundation of Reliability

```yaml
services:
  db:
    image: postgres:16-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER} -d ${POSTGRES_DB}"]
      interval: 10s          # Check every 10s
      timeout: 5s            # Fail if no response in 5s
      retries: 5             # 5 failures = unhealthy
      start_period: 30s      # Grace period before counting failures
      start_interval: 5s     # Check interval during start_period
      disable: false         # Explicitly enable (default)

  api:
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:3000/health"]
      interval: 30s
      timeout: 10s
      retries: 3

  redis:
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
```

### Dependencies & Startup Order

```yaml
services:
  api:
    depends_on:
      db:
        condition: service_healthy      # Wait for healthcheck pass
      redis:
        condition: service_started      # Wait for container running
      worker:
        condition: service_completed_successfully  # Wait for exit 0
    # Old syntax (deprecated but works):
    # depends_on:
    #   - db
    #   - redis
```

### Restart Policies

```yaml
services:
  api:
    restart: unless-stopped    # Best for production
    # restart: no              # Default: don't restart
    # restart: always          # Even after docker stop
    # restart: on-failure      # Only on non-zero exit
    # restart: on-failure:5    # Max 5 retries
```

### Resource Limits (Production Critical)

```yaml
services:
  api:
    deploy:
      resources:
        limits:
          cpus: "0.5"          # 0.5 CPU cores
          memory: 512M         # 512 MB RAM
        reservations:
          cpus: "0.25"
          memory: 256M
```

### Profiles: Conditional Services

```yaml
services:
  frontend:
    profiles: ["dev", "full"]  # Only starts with --profile dev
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

## 3.3 Networks: Isolation & Communication

### Default Network
```yaml
# Automatic: all services on `project_default` network
# Service names = DNS hostnames
# api connects to db via: postgres://db:5432/mydb
```

### Custom Networks (Isolation)

```yaml
services:
  web:
    networks: [frontend]

  api:
    networks: [frontend, backend]

  db:
    networks: [backend]

  cache:
    networks: [backend]

networks:
  frontend:
    driver: bridge
    # Internal: no outbound internet
    internal: false
    # Enable IPv6
    enable_ipv6: true
    # Custom subnet
    ipam:
      config:
        - subnet: 172.20.0.0/16

  backend:
    driver: bridge
    internal: true       # COMPLETELY ISOLATED — no internet, no host access
```

### Network Drivers

| Driver | Use Case |
|--------|----------|
| `bridge` | Default, single-host isolation |
| `host` | No network isolation (Linux only) |
| `overlay` | Multi-host (Swarm) |
| `macvlan` | Containers get MAC, appear as physical devices |
| `none` | No networking |

---

## 3.4 Volumes: Data Persistence Deep Dive

### Named Volumes (Production)

```yaml
services:
  db:
    volumes:
      - postgres_data:/var/lib/postgresql/data

volumes:
  postgres_data:
    driver: local
    driver_opts:
      type: none
      o: bind
      device: /mnt/data/postgres  # Host path (bind-like but managed)
    labels:
      com.example.description: "PostgreSQL data"
    # External volume (created outside compose)
    # external: true
    # name: my-existing-volume
```

### Volume Lifecycle

```bash
# Create
docker volume create postgres_data

# Inspect
docker volume inspect postgres_data

# List
docker volume ls

# Remove (DANGER: data loss!)
docker volume rm postgres_data

# Prune unused
docker volume prune
```

### Backup & Restore

```bash
# Backup
docker run --rm \
  -v postgres_data:/data \
  -v $(pwd):/backup \
  alpine tar czf /backup/postgres_backup.tar.gz -C /data .

# Restore
docker run --rm \
  -v postgres_data:/data \
  -v $(pwd):/backup \
  alpine tar xzf /backup/postgres_backup.tar.gz -C /data
```

---

## 3.5 Configs & Secrets: Configuration Management

### Configs (Non-Sensitive Files)

```yaml
configs:
  nginx_conf:
    file: ./nginx/nginx.conf
  app_config:
    content: |        # Inline content
      debug: false
      log_level: info

services:
  web:
    configs:
      - source: nginx_conf
        target: /etc/nginx/nginx.conf
        mode: 0444
      - source: app_config
        target: /app/config.yaml
```

### Secrets (Sensitive Data)

```yaml
secrets:
  db_password:
    file: ./secrets/db_password.txt
  api_key:
    environment: API_KEY   # From env var at deploy time
  tls_cert:
    external: true         # Created outside (docker secret create)

services:
  api:
    secrets:
      - source: db_password
        target: /run/secrets/db_password
        mode: 0400
      - source: api_key
        target: /run/secrets/api_key
```

**In container**: Read from `/run/secrets/<secret_name>`

```python
# Python example
with open('/run/secrets/db_password') as f:
    password = f.read().strip()
```

---

## 3.6 Advanced Features

### Includes: Modular Compose Files

```yaml
# docker-compose.yml
include:
  - path: docker-compose.db.yml
  - path: docker-compose.monitoring.yml
    project_directory: ../monitoring
  - path: docker-compose.cache.yml
    env_file: .env.cache
```

### Extend Services (Inheritance)

```yaml
# docker-compose.base.yml
services:
  base_service:
    image: alpine
    environment:
      LOG_LEVEL: info
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"

# docker-compose.yml
include:
  - path: docker-compose.base.yml

services:
  api:
    extends:
      file: docker-compose.base.yml
      service: base_service
    build: ./api
    environment:
      LOG_LEVEL: debug      # Override
```

### GPU Support

```yaml
services:
  ml-training:
    image: tensorflow/tensorflow:latest-gpu
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
```

---

## 3.7 Compose CLI: Complete Command Reference

### Lifecycle
```bash
docker compose up -d --build          # Build + start (detached)
docker compose up --force-recreate    # Recreate even if config unchanged
docker compose up --no-build          # Start only (use existing images)
docker compose up --scale api=3       # Scale service (non-Swarm)

docker compose down                   # Stop + remove containers, networks
docker compose down -v                # Also remove named volumes
docker compose down --rmi all         # Also remove images
docker compose down --remove-orphans  # Remove containers for removed services

docker compose start                  # Start stopped containers
docker compose stop                   # Stop (SIGTERM)
docker compose restart                # Restart
docker compose pause                  # Pause (cgroups freezer)
docker compose unpause                # Unpause
```

### Inspection
```bash
docker compose ps                     # Service status
docker compose ps -a                  # Include stopped
docker compose ps --format json       # Machine readable
docker compose images                 # Images used
docker compose config                 # Validate & resolve (shows final config)
docker compose config --services      # List service names
docker compose config --volumes       # List volumes
docker compose config --networks      # List networks
```

### Logs & Debug
```bash
docker compose logs -f                # Follow all
docker compose logs -f api            # Follow one service
docker compose logs --tail=100        # Last 100 lines
docker compose logs --since=1h        # Since 1 hour ago
docker compose logs --timestamps      # Show timestamps

docker compose exec api sh            # Shell in running container
docker compose exec -it api bash      # Interactive TTY
docker compose run --rm api sh        # One-off command (new container)
docker compose run --rm -e DEBUG=1 api pytest
```

### Build & Push
```bash
docker compose build                  # Build all
docker compose build --no-cache api   # Force rebuild one
docker compose build --pull           # Pull base images first
docker compose push                   # Push to registry
docker compose pull                   # Pull from registry
```

---

## 3.8 Production Compose Patterns

### Multiple Compose Files

```bash
# Base + Environment overlays
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d

# Merge order: later files override earlier
```

```yaml
# docker-compose.prod.yml
services:
  api:
    build:
      target: runner
    deploy:
      resources:
        limits:
          cpus: "1"
          memory: 1G
      replicas: 3
      restart_policy:
        condition: on-failure
        delay: 5s
        max_attempts: 3
    logging:
      driver: json-file
      options:
        max-size: "50m"
        max-file: "5"
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:3000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
```

### Swarm Deploy (Compose → Stack)

```bash
# Deploy to Swarm
docker stack deploy -c docker-compose.yml -c docker-compose.prod.yml myapp

# List stacks
docker stack ls

# List services in stack
docker stack services myapp

# Scale in Swarm
docker stack scale myapp_api=5

# Remove stack
docker stack rm myapp
```

---

## 3.9 Environment Variable Precedence

```
1. Compose file `environment:` (highest)
2. `env_file:` (in order listed)
3. `.env` file in project directory
4. Shell environment
5. Dockerfile `ENV` (lowest, baked into image)
```

---

## 3.10 Compose Anti-Patterns

| ❌ Anti-Pattern | ✅ Correct |
|-----------------|------------|
| `depends_on` without healthcheck | `condition: service_healthy` |
| Hardcoded passwords in compose | Use `secrets:` or `env_file:` |
| No resource limits | `deploy.resources.limits` |
| `restart: always` | `restart: unless-stopped` |
| Single network for everything | Separate `frontend` / `backend` networks |
| Bind mounts in production | Named volumes for data |
| No logging config | `logging.driver: json-file` with rotation |
| `latest` tag | Explicit version tags |

---

## 📚 Further Reading

- [Compose Spec](https://github.com/compose-spec/compose-spec)
- [Compose v2 Migration](https://docs.docker.com/compose/migrate/)
- [Production Deployment with Compose](https://docs.docker.com/compose/production/)
- [Swarm Mode](https://docs.docker.com/engine/swarm/)

---

**Next**: [Module 04: Docker Networking Deep Dive →](./04-networking.md)