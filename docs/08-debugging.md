# Module 08: Debugging, Profiling & Troubleshooting

> **Goal**: Master the tools and techniques to diagnose any container issue — from build failures to runtime performance problems.

---

## 8.1 Debugging Mental Model

```
┌─────────────────────────────────────────────────────────────────┐
│                    DEBUGGING LAYERS                             │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  BUILD TIME                                             │   │
│  │  ├─ Dockerfile syntax / logic                          │   │
│  │  ├─ Layer cache invalidation                           │   │
│  │  ├─ Network / package download failures                │   │
│  │  ├─ Multi-stage COPY --from issues                     │   │
│  │  └─ BuildKit feature failures (cache, secret, SSH)     │   │
│  └─────────────────────────────────────────────────────────┘   │
│                              │                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  STARTUP                                                │   │
│  │  ├─ Image pull / manifest errors                       │   │
│  │  ├─ Entrypoint / CMD failures                          │   │
│  │  ├─ Health check failures                              │   │
│  │  ├─ Mount / volume permission issues                   │   │
│  │  ├─ Network / DNS resolution                           │   │
│  │  └─ Resource limits (OOM, CPU throttle)                │   │
│  └─────────────────────────────────────────────────────────┘   │
│                              │                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  RUNTIME                                                │   │
│  │  ├─ Application crashes / exceptions                   │   │
│  │  ├─ Performance (latency, throughput, memory leaks)    │   │
│  │  ├─ Inter-container communication                      │   │
│  │  ├─ File system issues (permissions, space, inodes)    │   │
│  │  └─ Security policy violations (seccomp, AppArmor)     │   │
│  └─────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

---

## 8.2 Build-Time Debugging

### Verbose Build Output

```bash
# Legacy builder
docker build --progress=plain -t myapp .

# BuildKit (detailed)
docker buildx build --progress=plain -t myapp .

# JSON output for parsing
docker buildx build --progress=json -t myapp . | jq -r 'select(.stream) | .stream'
```

### Inspect Intermediate Stages

```dockerfile
# syntax = docker/dockerfile:1.7

FROM node:20-alpine AS builder
WORKDIR /app
COPY package*.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY . .
RUN npm run build

FROM node:20-alpine AS runner
WORKDIR /app
COPY --from=builder /app/node_modules ./node_modules
COPY --from=builder /app/dist ./dist
USER node
CMD ["node", "dist/main.js"]
```

```bash
# Build only up to builder stage
docker buildx build --target builder -t myapp:builder .

# Debug builder stage
docker run --rm -it myapp:builder sh
# Now inspect: ls -la, cat package.json, node --version, etc.
```

### Build with Debug Container

```bash
# BuildKit: run command in build container
docker buildx build --target builder \
  --output type=local,dest=./output \
  .

# Or use debug flag (Docker 24+)
docker buildx build --target builder --debug .
# Opens interactive shell on failure
```

### Common Build Failures

| Error | Cause | Fix |
|-------|-------|-----|
| `COPY failed: file not found` | Path wrong or `.dockerignore` | Check context, `.dockerignore` |
| `no space left on device` | Disk full / build cache | `docker system prune -a` |
| `pull access denied` | Private registry auth | `docker login` / `--secret` |
| `COPY --from=builder` fails | Stage name mismatch | Check `AS builder` spelling |
| `cache mount` fails | BuildKit not enabled | `DOCKER_BUILDKIT=1` |
| `secret mount` fails | Secret not passed | `--secret id=name,src=file` |
| `ssh mount` fails | SSH agent not forwarded | `--ssh default` |

---

## 8.3 Startup Debugging

### Container Won't Start

```bash
# 1. Check logs
docker logs container_name

# 2. Check exit code
docker inspect container_name --format '{{.State.ExitCode}}'
# 125 = docker daemon error
# 126 = command not executable
# 127 = command not found
# 137 = SIGKILL (OOM or docker kill)
# 139 = SIGSEGV (segfault)

# 3. Override entrypoint to debug
docker run --rm -it --entrypoint sh myimage:tag

# 4. Run with sleep to inspect
docker run --rm -it --entrypoint sleep myimage:tag infinity
# Then: docker exec -it <container> sh
```

### Health Check Debugging

```bash
# Manual health check
docker exec container_name /bin/sh -c "curl -f http://localhost:3000/health || exit 1"

# Check health status
docker inspect container_name --format '{{.State.Health.Status}}'
docker inspect container_name --format '{{json .State.Health.Log}}' | jq

# Disable health check temporarily
docker run --health-cmd="" myimage:tag
```

### Permission Issues

```bash
# Check file permissions in container
docker exec container_name ls -la /app

# Check user
docker exec container_name id
docker exec container_name whoami

# Fix in Dockerfile:
# RUN chown -R app:app /app
# USER app

# Or at runtime:
docker run --user 1000:1000 myimage:tag
```

---

## 8.4 Runtime Debugging Tools

### docker exec (The Basics)

```bash
# Shell access
docker exec -it container_name sh
docker exec -it container_name bash  # if available

# Run single command
docker exec container_name ps aux
docker exec container_name netstat -tulpn
docker exec container_name df -h

# With specific user
docker exec -u root -it container_name sh
```

### docker debug (Docker 24+)

```bash
# Debug running container (copies FS, runs debug tools)
docker debug container_name

# Debug image (starts shell with image FS)
docker debug myimage:tag

# With custom debug image
docker debug --image alpine:latest container_name
```

### nsenter (Host-Level Access)

```bash
# Get container PID
PID=$(docker inspect -f '{{.State.Pid}}' container_name)

# Enter namespaces
nsenter -t $PID -n ip addr show        # Network
nsenter -t $PID -m ls -la /app         # Mount
nsenter -t $PID -p ps aux              # Process
nsenter -t $PID -u hostname            # UTS
nsenter -t $PID -i ip link             # IPC
nsenter -t $PID -C cat /proc/1/cgroup  # Cgroup

# All namespaces
nsenter -t $PID -a sh
```

### ctop / ctop-like Tools

```bash
# ctop (top for containers)
docker run --rm -ti \
  --name=ctop \
  -v /var/run/docker.sock:/var/run/docker.sock \
  quay.io/vektorlab/ctop:latest

# lazydocker (TUI)
docker run --rm -it \
  -v /var/run/docker.sock:/var/run/docker.sock \
  -v /home/user/.config/lazydocker:/config/jesseduffield/lazydocker \
  lazyteam/lazydocker

# dozzle (web-based logs)
docker run -d -p 8080:8080 -v /var/run/docker.sock:/var/run/docker.sock amir20/dozzle
```

---

## 8.5 Network Debugging

### Container Network Tools

```bash
# From inside container
docker exec container_name apk add --no-cache curl bind-tools netcat-openbsd iproute2

# DNS
docker exec container_name nslookup google.com
docker exec container_name dig @1.1.1.1 google.com
docker exec container_name getent hosts service_name

# Connectivity
docker exec container_name curl -v http://service_name:port/health
docker exec container_name nc -zv service_name port
docker exec container_name telnet service_name port

# Port listening
docker exec container_name ss -tulpn
docker exec container_name netstat -tulpn

# Network namespace from host
PID=$(docker inspect -f '{{.State.Pid}}' container_name)
nsenter -t $PID -n ss -tulpn
```

### Host-Level Network Inspection

```bash
# Docker networks
docker network ls
docker network inspect network_name

# Bridge interface
ip link show docker0
ip addr show docker0

# iptables rules (Docker manages these)
iptables -t nat -L DOCKER -n -v
iptables -t filter -L DOCKER-USER -n -v

# Container veth pairs
ip link show type veth
# Match with: docker exec container_name cat /sys/class/net/eth0/iflink
```

### DNS Issues

```bash
# Check container resolv.conf
docker exec container_name cat /etc/resolv.conf

# Docker daemon DNS config
cat /etc/docker/daemon.json
# { "dns": ["1.1.1.1", "8.8.8.8"] }

# Test from host using container's DNS
docker run --rm --network container:container_name alpine nslookup service_name
```

---

## 8.6 Performance Profiling

### CPU Profiling

```bash
# perf (host-level, requires --cap-add=SYS_ADMIN)
docker run --rm --cap-add=SYS_ADMIN --pid=host \
  -v /lib/modules:/lib/modules:ro \
  alpine perf record -g -p 1 -- sleep 30

# Or inside container (if perf installed)
docker exec -it container_name perf record -g -p 1 -- sleep 30
docker exec -it container_name perf report
```

### Memory Profiling

```bash
# Go pprof (if app exposes /debug/pprof)
curl http://localhost:6060/debug/pprof/heap > heap.pprof
go tool pprof heap.pprof

# Node.js
docker exec container_name node --inspect=0.0.0.0:9229
# Connect Chrome DevTools: chrome://inspect

# Python
docker exec container_name python -m memory_profiler app.py

# JVM
docker exec container_name jcmd <pid> GC.heap_dump /tmp/heap.hprof
```

### Disk I/O

```bash
# iostat (host)
iostat -x 1

# Inside container
docker exec container_name iostat -x 1

# blktrace (host)
blktrace -d /dev/nvme0n1 -o - | blkparse -i -
```

### Container Resource Usage

```bash
# Real-time stats
docker stats container_name
docker stats --no-stream --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.NetIO}}\t{{.BlockIO}}"

# cAdvisor (Prometheus metrics)
docker run -d -p 8080:8080 \
  -v /:/rootfs:ro -v /var/run:/var/run:ro \
  -v /sys:/sys:ro -v /var/lib/docker/:/var/lib/docker:ro \
  gcr.io/cadvisor/cadvisor:latest
```

---

## 8.7 Application-Level Debugging

### Language-Specific

#### Node.js
```bash
# Inspector
docker exec -it container_name node --inspect=0.0.0.0:9229 dist/main.js
# Chrome: chrome://inspect

# Heap snapshot
docker exec container_name node --heapsnapshot-signal=SIGUSR2 dist/main.js
# kill -USR2 <pid>
```

#### Python
```bash
# Debugpy
docker exec -it container_name python -m debugpy --listen 0.0.0.0:5678 --wait-for-client app.py

# Py-spy (sampling profiler)
docker exec -it container_name pip install py-spy
docker exec -it container_name py-spy record -o profile.svg --pid 1
```

#### Go
```bash
# Delve
docker exec -it container_name dlv attach 1

# pprof (runtime/pprof in code)
# http://localhost:6060/debug/pprof/
```

#### Java
```bash
# JMX
docker run -e JAVA_OPTS="-Dcom.sun.management.jmxremote.port=9010 -Dcom.sun.management.jmxremote.authenticate=false -Dcom.sun.management.jmxremote.ssl=false" myimage

# jcmd / jstack / jmap
docker exec container_name jcmd <pid> help
```

---

## 8.8 Log Analysis

### Structured Logging

```bash
# JSON logs (Docker default)
docker logs container_name | jq '.'

# Follow with timestamps
docker logs -f -t container_name

# Since timestamp
docker logs --since "2024-01-15T10:00:00" container_name

# Tail
docker logs --tail 100 container_name
```

### Log Drivers

```yaml
# docker-compose.yml
services:
  api:
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"
        labels: "service"
        env: "NODE_ENV"
    # Or syslog
    # driver: syslog
    # options:
    #   syslog-address: "tcp://logs.example.com:514"
    #   tag: "{{.Name}}/{{.ID}}"
    # Or fluentd
    # driver: fluentd
    # options:
    #   fluentd-address: "localhost:24224"
```

### Centralized Logging (ELK/EFK)

```bash
# Filebeat as sidecar
services:
  api:
    # ...
  
  filebeat:
    image: docker.elastic.co/beats/filebeat:8.11.0
    volumes:
      - /var/lib/docker/containers:/var/lib/docker/containers:ro
      - ./filebeat.yml:/usr/share/filebeat/filebeat.yml:ro
    depends_on:
      - api
```

---

## 8.9 Common Issues Quick Reference

| Symptom | Likely Cause | Quick Check |
|---------|--------------|-------------|
| Container exits immediately | PID 1 dies, no process | `docker logs`, check ENTRYPOINT |
| OOM Killed | Memory limit too low | `docker inspect --format '{{.State.OOMKilled}}'` |
| Connection refused | App binds to 127.0.0.1 | `ss -tulpn` inside container |
| DNS fails | Default bridge network | Use user-defined bridge |
| Permission denied | Volume ownership mismatch | `ls -la` on host mount point |
| Slow startup | Large image, no cache | `docker history`, check layers |
| Port conflict | Host port in use | `ss -tulpn \| grep :port` |
| Image pull fails | Auth / rate limit / digest | `docker login`, check registry |
| Build hangs | Network / package download | `--progress=plain`, check RUN |
| Container restart loop | Health check failing | `docker inspect Health` |

---

## 8.10 Debugging Checklist

### Build Issues
- [ ] `docker build --progress=plain` for full output
- [ ] Check `.dockerignore` not excluding needed files
- [ ] Verify `COPY --from=` stage names match
- [ ] Enable BuildKit: `DOCKER_BUILDKIT=1`
- [ ] Test intermediate stages with `--target`

### Startup Issues
- [ ] Check exit code: `docker inspect --format '{{.State.ExitCode}}'`
- [ ] Override entrypoint: `--entrypoint sh`
- [ ] Check health check manually
- [ ] Verify user/permissions
- [ ] Check resource limits (OOM)

### Runtime Issues
- [ ] `docker exec -it` for shell access
- [ ] `docker debug` (Docker 24+)
- [ ] `nsenter` for host-level namespace access
- [ ] `docker stats` for resource usage
- [ ] Application-specific profilers

### Network Issues
- [ ] Use service names, not localhost
- [ ] Check `docker network inspect`
- [ ] Test DNS: `nslookup service_name`
- [ ] Verify ports: `ss -tulpn` in container
- [ ] Check firewall/iptables

---

## 📚 Further Reading

- [Docker Debug](https://docs.docker.com/engine/debug/)
- [nsenter](https://man7.org/linux/man-pages/man1/nsenter.1.html)
- [ctop](https://github.com/bcicen/ctop)
- [lazydocker](https://github.com/jesseduffield/lazydocker)
- [bpftrace](https://github.com/bpftrace/bpftrace)

---

**Next**: [Module 09: CI/CD Integration & Registry Management →](./09-ci-cd.md)