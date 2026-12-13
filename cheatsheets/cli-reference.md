# Docker CLI Complete Reference

> **Quick reference for every docker/docker-compose command with flags and examples.**

---

## 📦 Image Commands

### Build
```bash
# Basic build
docker build -t myimage:tag .

# Build with BuildKit
DOCKER_BUILDKIT=1 docker build -t myimage:tag .

# Buildx multi-platform
docker buildx build --platform linux/amd64,linux/arm64 -t myimage:tag --push .

# No cache
docker build --no-cache -t myimage:tag .

# Build args
docker build --build-arg VERSION=1.0.0 -t myimage:tag .

# Target specific stage
docker build --target builder -t myimage:builder .

# Secret mount (BuildKit)
docker build --secret id=npmrc,src=.npmrc -t myimage:tag .

# SSH mount (BuildKit)
docker build --ssh default -t myimage:tag .

# Additional context (BuildKit)
docker build --build-context config=../shared-config -t myimage:tag .

# Output to local directory
docker buildx build --output type=local,dest=./output .
```

### Pull/Push
```bash
# Pull
docker pull myimage:tag
docker pull --platform linux/arm64 myimage:tag

# Push
docker push myimage:tag

# Login
docker login registry.example.com
docker login -u user -p token registry.example.com
```

### Inspect/Manage
```bash
# List images
docker images
docker images --format "table {{.Repository}}\t{{.Tag}}\t{{.Size}}\t{{.CreatedAt}}"

# Inspect
docker image inspect myimage:tag
docker image inspect myimage:tag --format '{{.Config.Cmd}}'

# History (layers)
docker image history myimage:tag
docker image history myimage:tag --no-trunc

# Remove
docker rmi myimage:tag
docker rmi $(docker images -q)  # Remove all

# Prune
docker image prune
docker image prune -a  # All unused

# Save/Load
docker save myimage:tag | gzip > myimage.tar.gz
docker load < myimage.tar.gz

# Tag
docker tag myimage:tag registry.example.com/myimage:v1.0.0

# Import/Export (container FS)
docker export container > container.tar
docker import container.tar myimage:tag
```

---

## 🏃 Container Commands

### Run/Create
```bash
# Run detached
docker run -d --name mycontainer myimage:tag

# Run interactive
docker run -it --rm myimage:tag sh

# Port mapping
docker run -d -p 8080:80 myimage:tag
docker run -d -p 127.0.0.1:8080:80 myimage:tag

# Environment
docker run -d -e VAR=value --env-file .env myimage:tag

# Volumes
docker run -d -v /host/path:/container/path myimage:tag
docker run -d -v named_volume:/container/path myimage:tag
docker run -d --mount type=bind,source=/host/path,target=/container/path,readonly myimage:tag

# Network
docker run -d --network mynet myimage:tag
docker run -d --network host myimage:tag

# Resources
docker run -d --cpus=0.5 --memory=512m myimage:tag
docker run -d --pids-limit=100 myimage:tag

# Security
docker run -d --user 1000:1000 myimage:tag
docker run -d --read-only --tmpfs /tmp --tmpfs /run myimage:tag
docker run -d --cap-drop=ALL --cap-add=NET_BIND_SERVICE myimage:tag
docker run -d --security-opt no-new-privileges:true myimage:tag
docker run -d --security-opt seccomp=profile.json myimage:tag

# Restart
docker run -d --restart unless-stopped myimage:tag
docker run -d --restart on-failure:5 myimage:tag

# Health check
docker run -d --health-cmd="curl -f http://localhost/health || exit 1" \
  --health-interval=30s --health-timeout=10s --health-retries=3 myimage:tag

# GPU
docker run -d --gpus all myimage:tag
```

### Lifecycle
```bash
# Start/Stop/Restart
docker start container
docker stop container
docker restart container
docker stop -t 30 container  # 30s timeout

# Pause/Unpause (cgroups freezer)
docker pause container
docker unpause container

# Kill (SIGKILL)
docker kill container
docker kill -s SIGTERM container

# Remove
docker rm container
docker rm -f container  # Force remove running
docker rm -v container  # Remove volumes too

# Create without start
docker create --name container myimage:tag
```

### Execute/Inspect
```bash
# Exec
docker exec -it container sh
docker exec -u root -it container bash
docker exec container ls -la /app

# Logs
docker logs container
docker logs -f container
docker logs --tail 100 container
docker logs --since 1h container
docker logs -t container  # Timestamps

# Inspect
docker inspect container
docker inspect container --format '{{.State.ExitCode}}'
docker inspect container --format '{{.NetworkSettings.IPAddress}}'

# Stats
docker stats container
docker stats --no-stream container

# Top (processes)
docker top container

# Port mappings
docker port container

# Diff (filesystem changes)
docker diff container

# Copy files
docker cp container:/app/file.txt ./file.txt
docker cp ./file.txt container:/app/file.txt

# Commit (container → image)
docker commit container myimage:newtag
docker commit -m "message" -a "author" container myimage:tag
```

---

## 🌐 Network Commands

```bash
# List
docker network ls

# Create
docker network create mynet
docker network create --driver bridge --subnet 172.20.0.0/16 mynet
docker network create --driver overlay --attachable myoverlay

# Inspect
docker network inspect mynet

# Connect/Disconnect
docker network connect mynet container
docker network disconnect mynet container

# Remove
docker network rm mynet
docker network prune
```

---

## 💾 Volume Commands

```bash
# List
docker volume ls

# Create
docker volume create myvolume
docker volume create --driver local --opt type=nfs --opt o=addr=192.168.1.1,rw --opt device=:/exports/data myvolume

# Inspect
docker volume inspect myvolume

# Remove
docker volume rm myvolume
docker volume prune
```

---

## 🔧 System Commands

```bash
# Info
docker info
docker version

# Disk usage
docker system df
docker system df -v

# Prune (cleanup)
docker system prune
docker system prune -a  # Include unused images
docker system prune --volumes  # Include volumes

# Events
docker events
docker events --since 1h --until 5m

# Context (multiple Docker hosts)
docker context ls
docker context create myctx --docker host=ssh://user@host
docker context use myctx
```

---

## 📋 Docker Compose Commands

### Lifecycle
```bash
# Up
docker compose up -d
docker compose up -d --build
docker compose up --force-recreate
docker compose up --no-build
docker compose up --scale api=3

# Down
docker compose down
docker compose down -v  # Remove volumes
docker compose down --rmi all  # Remove images
docker compose down --remove-orphans

# Start/Stop/Restart
docker compose start
docker compose stop
docker compose restart

# Pause/Unpause
docker compose pause
docker compose unpause
```

### Inspect
```bash
# Status
docker compose ps
docker compose ps -a
docker compose ps --format json

# Logs
docker compose logs
docker compose logs -f
docker compose logs -f api
docker compose logs --tail 100
docker compose logs --since 1h

# Config (validate & resolve)
docker compose config
docker compose config --services
docker compose config --volumes
docker compose config --networks

# Images
docker compose images
docker compose pull
docker compose push

# Build
docker compose build
docker compose build --no-cache
docker compose build api

# Exec/Run
docker compose exec api sh
docker compose exec -it api bash
docker compose run --rm api sh
docker compose run --rm -e DEBUG=1 api pytest

# Scale
docker compose up -d --scale api=3
```

---

## 🏷️ Common Flags Quick Reference

| Flag | Description |
|------|-------------|
| `-d, --detach` | Run in background |
| `-it` | Interactive + TTY |
| `--rm` | Auto-remove on exit |
| `-p, --publish` | Port mapping (host:container) |
| `-e, --env` | Environment variable |
| `--env-file` | Load env from file |
| `-v, --volume` | Mount volume |
| `--mount` | Explicit mount (more options) |
| `--network` | Network to join |
| `--name` | Container name |
| `--user` | UID:GID |
| `--workdir` | Working directory |
| `--entrypoint` | Override entrypoint |
| `--cpus` | CPU limit |
| `--memory` | Memory limit |
| `--restart` | Restart policy |
| `--health-cmd` | Health check command |
| `--cap-add/--cap-drop` | Capabilities |
| `--security-opt` | Security options |
| `--gpus` | GPU access |
| `--platform` | Target platform |

---

## 🎯 Useful Aliases

```bash
# Add to ~/.bashrc or ~/.zshrc

# Container management
alias dps='docker ps --format "table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}"'
alias dpsa='docker ps -a --format "table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}"'
alias dlog='docker logs -f --tail 100'
alias dex='docker exec -it'
alias drm='docker rm -f'
alias drmi='docker rmi'

# Image management
alias dbuild='docker build -t'
alias dpush='docker push'
alias dpull='docker pull'

# System
alias dprune='docker system prune -a --volumes'
alias ddf='docker system df -v'

# Compose
alias dc='docker compose'
alias dcu='docker compose up -d'
alias dcd='docker compose down'
alias dcl='docker compose logs -f'
alias dce='docker compose exec'
alias dcr='docker compose run --rm'
alias dcb='docker compose build'
alias dcp='docker compose ps'

# BuildKit
alias dbx='docker buildx'
alias dbxb='docker buildx build'

# Cleanup
dclean() {
  docker container prune -f
  docker image prune -a -f
  docker volume prune -f
  docker network prune -f
  docker builder prune -a -f
}
```

---

## 🔍 Inspect Query Examples

```bash
# Container IP
docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' container

# All container IPs
docker inspect -f '{{.Name}} {{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' $(docker ps -q)

# Image digest
docker inspect -f '{{index .RepoDigests 0}}' myimage:tag

# Container mounts
docker inspect -f '{{json .Mounts}}' container | jq

# Container env
docker inspect -f '{{json .Config.Env}}' container | jq

# Container ports
docker inspect -f '{{json .NetworkSettings.Ports}}' container | jq

# Health status
docker inspect -f '{{.State.Health.Status}}' container

# Restart count
docker inspect -f '{{.RestartCount}}' container

# Created time
docker inspect -f '{{.Created}}' container
```

---

## 📝 Format Templates

```bash
# Custom ps output
docker ps --format "table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}\t{{.RunningFor}}"

# JSON output
docker ps --format json | jq

# Custom inspect
docker inspect --format '{{.Name}}: {{.State.Status}} ({{.State.ExitCode}})' $(docker ps -aq)

# Image list with size
docker images --format "table {{.Repository}}\t{{.Tag}}\t{{.Size}}\t{{.CreatedSince}}"
```

---

**Tip**: Use `docker command --help` for full flag list. Most commands support `--format` for custom output.