# Module 05: Storage, Volumes & Data Persistence

> **Goal**: Master Docker storage — volumes, bind mounts, tmpfs, storage drivers, backup/restore, and performance tuning.

---

## 5.1 Storage Mental Model

```
┌─────────────────────────────────────────────────────────────────┐
│                    DOCKER STORAGE STACK                         │
│                                                                 │
│  CONTAINER                                                      │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  Read-Write Layer (Container-specific)                  │   │
│  │  └─ Copy-on-Write: writes copy file from lower layer   │   │
│  └─────────────────────────────────────────────────────────┘   │
│                              │                                  │
│                              ▼                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  IMAGE LAYERS (Read-Only, Shared)                       │   │
│  │  Layer N: RUN apt-get install                           │   │
│  │  Layer N-1: COPY package.json                           │   │
│  │  ...                                                    │   │
│  │  Base Layer: FROM ubuntu:22.04                          │   │
│  └─────────────────────────────────────────────────────────┘   │
│                              │                                  │
│              ┌───────────────┼───────────────┐                  │
│              ▼               ▼               ▼                  │
│        ┌──────────┐   ┌────────────┐   ┌──────────┐            │
│        │  BIND    │   │  NAMED     │   │  TMPFS   │            │
│        │  MOUNT   │   │  VOLUME    │   │  (RAM)   │            │
│        │ Host FS  │   │ Docker FS  │   │  Memory  │            │
│        └──────────┘   └────────────┘   └──────────┘            │
└─────────────────────────────────────────────────────────────────┘
```

---

## 5.2 Three Mount Types: When to Use Each

| Type | Managed By | Persistence | Performance | Use Case |
|------|------------|-------------|-------------|----------|
| **Bind Mount** | User | Host-dependent | Near-native | Dev: live reload, config files |
| **Named Volume** | Docker | **Yes** (survives `rm`) | Good (driver-dep) | **Prod: databases, persistent data** |
| **tmpfs** | Docker | **No** (memory only) | **Fastest** | Secrets, cache, temp files |

---

## 5.3 Bind Mounts: Development Workflow

### Syntax
```bash
# CLI
docker run -v /host/path:/container/path:ro nginx
docker run --mount type=bind,source=/host/path,target=/container/path,readonly nginx

# Compose
volumes:
  - ./src:/app/src:ro
  - type: bind
    source: ./config
    target: /app/config
    read_only: true
    bind:
      propagation: rprivate
```

### Propagation Modes

| Mode | Behavior |
|------|----------|
| `rprivate` (default) | Mount events don't propagate |
| `rshared` | Mount events propagate both ways |
| `rslave` | Host → container only |
| `runbindable` | Cannot be bind mounted further |

### Dev vs Prod

```yaml
# docker-compose.dev.yml
services:
  api:
    volumes:
      - ./src:/app/src          # Live reload
      - ./tests:/app/tests      # Test files
    command: npm run dev

# docker-compose.prod.yml
services:
  api:
    # NO bind mounts — code baked into image
    # Config via env/secrets
```

---

## 5.4 Named Volumes: Production Persistence

### Creation & Management

```bash
# Create
docker volume create postgres_data
docker volume create --driver local \
  --opt type=none \
  --opt o=bind \
  --opt device=/mnt/data/postgres \
  postgres_data

# List
docker volume ls

# Inspect
docker volume inspect postgres_data
# Mountpoint: /var/lib/docker/volumes/postgres_data/_data

# Remove (DATA LOSS!)
docker volume rm postgres_data

# Prune unused
docker volume prune
```

### Compose Declaration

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
      device: /mnt/data/postgres
    labels:
      com.example.backup: "daily"
    # External volume (pre-created)
    # external: true
    # name: my-existing-volume
```

### Volume Drivers

| Driver | Description |
|--------|-------------|
| `local` (default) | Host filesystem (bind, tmpfs, nfs) |
| `local-nfs` | NFS mount |
| `rexray` | Cloud block storage (EBS, GCE PD) |
| `convoy` | Various backends |
| `portworx` | Kubernetes-native |

**Local driver options**:
```yaml
driver_opts:
  type: nfs
  o: addr=192.168.1.100,rw,nfsvers=4
  device: ":/exports/postgres"
```

---

## 5.5 tmpfs: In-Memory Filesystems

```bash
# CLI
docker run --tmpfs /run --tmpfs /tmp:size=100m,mode=1777 nginx

# Compose
services:
  api:
    tmpfs:
      - /run:size=50m,mode=755
      - /tmp:size=100m,mode=1777
      - /var/cache/nginx:size=200m
```

**Use Cases**:
- `/run` — PID files, sockets
- `/tmp` — Temporary files
- Secrets (but prefer Docker secrets)
- Cache directories

**Limits**: Host RAM, container memory limit

---

## 5.6 Storage Drivers: Deep Dive

### Overlay2 (Default, Recommended)

```
┌────────────────────────────────────────────────────────────┐
│                    OVERLAY2 ARCHITECTURE                    │
│                                                             │
│  Lowerdir (read-only layers)                               │
│  /var/lib/docker/overlay2/<layer-id>/diff                  │
│                                                             │
│  Upperdir (read-write layer)                               │
│  /var/lib/docker/overlay2/<container-id>/diff              │
│                                                             │
│  Workdir (internal)                                        │
│  /var/lib/docker/overlay2/<container-id>/work              │
│                                                             │
│  Merged view (what container sees)                         │
│  /var/lib/docker/overlay2/<container-id>/merged            │
└────────────────────────────────────────────────────────────┘
```

**Key Features**:
- Native diff (fast `docker diff`)
- Page cache sharing
- Supports SELinux labels
- Max 128 layers (kernel limit)

### Checking & Changing Driver

```bash
# Current driver
docker info | grep "Storage Driver"

# Change (requires daemon restart, DATA LOSS!)
# /etc/docker/daemon.json
{
  "storage-driver": "overlay2",
  "storage-opts": [
    "overlay2.override_kernel_check=true"
  ]
}
```

---

## 5.7 Database Storage Patterns

### PostgreSQL

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./init-scripts:/docker-entrypoint-initdb.d:ro
    environment:
      POSTGRES_INITDB_ARGS: "--data-checksums"
    command: >
      postgres
      -c max_connections=200
      -c shared_buffers=256MB
      -c effective_cache_size=1GB
      -c maintenance_work_mem=128MB
      -c checkpoint_completion_target=0.9
      -c wal_buffers=16MB
      -c default_statistics_target=100
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER} -d ${POSTGRES_DB}"]
      interval: 10s
      timeout: 5s
      retries: 5

volumes:
  postgres_data:
```

### Redis

```yaml
services:
  redis:
    image: redis:7-alpine
    volumes:
      - redis_data:/data
    command: >
      redis-server
      --appendonly yes
      --maxmemory 256mb
      --maxmemory-policy allkeys-lru
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  redis_data:
```

### MongoDB

```yaml
services:
  mongo:
    image: mongo:7
    volumes:
      - mongo_data:/data/db
      - mongo_config:/data/configdb
    command: >
      mongod
      --wiredTigerCacheSizeGB=1
      --maxConns=200
    healthcheck:
      test: ["CMD", "mongosh", "--eval", "db.adminCommand('ping')"]
      interval: 10s
      timeout: 5s
      retries: 5

volumes:
  mongo_data:
  mongo_config:
```

---

## 5.8 Backup & Restore Strategies

### 1. Volume Backup (Generic)

```bash
# Backup
docker run --rm \
  -v postgres_data:/data:ro \
  -v $(pwd)/backups:/backup \
  alpine tar czf /backup/postgres_$(date +%F).tar.gz -C /data .

# Restore
docker run --rm \
  -v postgres_data:/data \
  -v $(pwd)/backups:/backup \
  alpine tar xzf /backup/postgres_2024-01-15.tar.gz -C /data
```

### 2. Database-Native Backup (Consistent)

```bash
# PostgreSQL
docker exec pg_db pg_dump -U postgres mydb | gzip > backup.sql.gz
docker exec -i pg_db pg_restore -U postgres -d mydb < backup.sql.gz

# MySQL
docker exec mysql_db mysqldump -u root -p mydb | gzip > backup.sql.gz

# MongoDB
docker exec mongo_db mongodump --archive --gzip > backup.archive
```

### 3. Automated Backup (Sidecar)

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./backups:/backups

  backup:
    image: postgres:16-alpine
    volumes:
      - postgres_data:/var/lib/postgresql/data:ro
      - ./backups:/backups
    environment:
      POSTGRES_USER: ${POSTGRES_USER}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
    entrypoint: >
      /bin/sh -c "
        while true; do
          pg_dump -U $$POSTGRES_USER -h db -d $$POSTGRES_DB | gzip > /backups/db_$$(date +%F_%H-%M).sql.gz
          find /backups -name 'db_*.sql.gz' -mtime +7 -delete
          sleep 86400
        done
      "
    depends_on:
      - db
```

---

## 5.9 Performance Tuning

### Filesystem Choice

| FS | Pros | Cons |
|----|------|------|
| **ext4** | Stable, default | No snapshots |
| **xfs** | High performance, scalability | No shrink |
| **btrfs** | Snapshots, compression | Complexity |
| **zfs** | Enterprise features, dedup | RAM hungry |

### Mount Options

```yaml
# For database volumes on ext4/xfs
volumes:
  postgres_data:
    driver: local
    driver_opts:
      o: "noatime,nodiratime"  # Reduce metadata writes
```

### I/O Scheduler (Host)

```bash
# For SSD/NVMe: none or mq-deadline
echo none > /sys/block/nvme0n1/queue/scheduler

# For HDD: bfq or mq-deadline
echo bfq > /sys/block/sda/queue/scheduler
```

---

## 5.10 Data Migration Between Volumes

```bash
# Direct copy
docker run --rm \
  -v old_volume:/from \
  -v new_volume:/to \
  alpine cp -a /from/. /to/

# With rsync (preserves perms, handles large)
docker run --rm \
  -v old_volume:/from \
  -v new_volume:/to \
  alpine rsync -aHAX /from/ /to/
```

---

## 5.11 Troubleshooting Storage

```bash
# Disk usage
docker system df
docker system df -v

# Volume usage
docker volume inspect postgres_data | jq '.[0].Mountpoint' | xargs du -sh

# Container disk usage
docker exec container df -h
docker exec container du -sh /var/lib/postgresql/data

# Permission issues
docker exec -u root container ls -la /data
# Fix in Dockerfile: RUN chown -R user:group /data
# Or in compose: init container with chown

# Stuck volumes (container removed but volume busy)
lsof +D /var/lib/docker/volumes/postgres_data/_data
```

---

## 📚 Further Reading

- [Docker Storage Drivers](https://docs.docker.com/storage/storagedriver/)
- [Volumes vs Bind Mounts](https://docs.docker.com/storage/volumes/)
- [tmpfs Mounts](https://docs.docker.com/storage/tmpfs/)
- [PostgreSQL on Docker](https://hub.docker.com/_/postgres)

---

**Next**: [Module 06: Security Hardening & Best Practices →](./06-security.md)