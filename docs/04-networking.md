# Module 04: Docker Networking Deep Dive

> **Goal**: Master Docker networking — from single-host bridge to multi-host overlay, DNS, service discovery, and troubleshooting.

---

## 4.1 Networking Mental Model

```
┌────────────────────────────────────────────────────────────────────┐
│                      DOCKER NETWORK STACK                          │
│                                                                    │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐        │
│  │  Container   │    │  Container   │    │  Container   │        │
│  │   (PID NS)   │    │   (PID NS)   │    │   (PID NS)   │        │
│  │              │    │              │    │              │        │
│  │  eth0@if5    │    │  eth0@if7    │    │  eth0@if9    │        │
│  │  172.17.0.2  │    │  172.17.0.3  │    │  172.17.0.4  │        │
│  └──────┬───────┘    └──────┬───────┘    └──────┬───────┘        │
│         │                   │                   │                 │
│         └───────────────────┼───────────────────┘                 │
│                             ▼                                     │
│                    ┌────────────────┐                             │
│                    │  docker0 bridge │                             │
│                    │  172.17.0.1/16  │                             │
│                    └────────┬───────┘                             │
│                             │                                     │
│                             ▼                                     │
│                    ┌────────────────┐                             │
│                    │   Host NIC      │                             │
│                    │   (eth0)        │                             │
│                    └────────────────┘                             │
└────────────────────────────────────────────────────────────────────┘
```

---

## 4.2 Network Drivers: Complete Comparison

| Driver | Scope | Isolation | Use Case |
|--------|-------|-----------|----------|
| **bridge** | Local | Network namespace | Default, single-host apps |
| **host** | Local | None (shares host netns) | High perf, legacy apps |
| **overlay** | Swarm | Network namespace + VXLAN | Multi-host, Swarm services |
| **macvlan** | Local | Physical interface | Containers as physical devices |
| **ipvlan** | Local | L2/L3 virtual interfaces | Similar to macvlan, no MAC |
| **none** | Local | Complete isolation | Security, custom networking |

---

## 4.3 Bridge Networks (Single Host)

### Default Bridge (`docker0`)
```bash
# Created automatically
docker network ls
# NETWORK ID     NAME      DRIVER    SCOPE
# xxxxxx         bridge    bridge    local

# All containers attach here by default
docker run -d --name web nginx
# web gets 172.17.0.2, gateway 172.17.0.1
```

**Limitations**:
- No automatic DNS (must use `--link` or IP)
- No network isolation (all containers see each other)
- Manual port mapping required

### User-Defined Bridge (Recommended)

```bash
# Create isolated network
docker network create --driver bridge myapp_net

# Attach containers
docker run -d --name web --network myapp_net nginx
docker run -d --name api --network myapp_net myapi

# DNS works automatically!
# api can reach web at: http://web:80
```

### Bridge Network Options

```bash
docker network create \
  --driver bridge \
  --subnet 172.20.0.0/16 \
  --gateway 172.20.0.1 \
  --ip-range 172.20.10.0/24 \
  --opt com.docker.network.bridge.name=br-myapp \
  --opt com.docker.network.bridge.enable_icc=true \
  --opt com.docker.network.bridge.enable_ip_masquerade=true \
  --opt com.docker.network.driver.mtu=1500 \
  myapp_net
```

| Option | Description |
|--------|-------------|
| `com.docker.network.bridge.enable_icc` | Inter-container communication (default: true) |
| `com.docker.network.bridge.enable_ip_masquerade` | NAT for outbound (default: true) |
| `com.docker.network.bridge.host_binding_ipv4` | Default host IP for port binding |
| `com.docker.network.driver.mtu` | MTU size |

---

## 4.4 Container-to-Container Communication

### DNS Resolution

```
Inside container on user-defined bridge:
  • Service name → A record (container IP)
  • service.project.network → FQDN
  • task.<service> → Individual task (Swarm)
```

```bash
# Test DNS
docker exec api nslookup web
docker exec api getent hosts web
docker exec api curl http://web:80
```

### Port Access

```yaml
# docker-compose.yml
services:
  web:
    ports:
      - "80:80"              # Host port 80 → container port 80
    expose:
      - "8080"               # Internal only (no host binding)

  api:
    # api reaches web at: http://web:80  (container port)
    # api reaches web at: http://web:8080 (expose port)
    # Host reaches web at: http://localhost:80
```

**Critical Rule**: **Never use `localhost` or `127.0.0.1`** to connect between containers. Each container has its own loopback.

---

## 4.5 Host Networking

```bash
# Container shares host's network namespace
docker run --network host nginx

# Inside container:
# - localhost = host localhost
# - All host interfaces visible
# - No port mapping needed (container port = host port)
# - No network isolation
```

**Use Cases**: High-performance workloads, legacy apps requiring host ports, monitoring agents.

**Security**: Container has full host network access — avoid in multi-tenant.

---

## 4.6 Overlay Networks (Multi-Host / Swarm)

### Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    OVERLAY NETWORK                            │
│                                                             │
│  Host A (Manager)          Host B (Worker)                 │
│  ┌─────────────────┐       ┌─────────────────┐             │
│  │  Container A1   │       │  Container B1   │             │
│  │  10.0.0.2       │       │  10.0.0.3       │             │
│  │  eth0           │       │  eth0           │             │
│  └────────┬────────┘       └────────┬────────┘             │
│           │                         │                       │
│           ▼                         ▼                       │
│  ┌─────────────────────────────────────────────────┐        │
│  │          VXLAN Tunnel (UDP 4789)                │        │
│  │  Encapsulates L2 frames in UDP packets          │        │
│  └─────────────────────────────────────────────────┘        │
│           │                         │                       │
│           ▼                         ▼                       │
│  ┌─────────────────┐       ┌─────────────────┐             │
│  │  docker_gwbridge│       │  docker_gwbridge│             │
│  │  (ingress/egress)│       │  (ingress/egress)│            │
│  └─────────────────┘       └─────────────────┘             │
└─────────────────────────────────────────────────────────────┘
```

### Creating Overlay Networks

```bash
# On Swarm manager
docker network create \
  --driver overlay \
  --attachable \           # Allow standalone containers to join
  --subnet 10.0.0.0/16 \
  --gateway 10.0.0.1 \
  myapp_overlay

# In docker-compose.yml (Swarm deploy)
networks:
  app_net:
    driver: overlay
    attachable: true
```

### Overlay Network Ports (Firewall!)

| Port | Protocol | Purpose |
|------|----------|---------|
| 2377 | TCP | Swarm management (manager only) |
| 7946 | TCP/UDP | Gossip (cluster state) |
| 4789 | UDP | VXLAN data plane |

---

## 4.7 Macvlan / Ipvlan: Physical Network Integration

### Macvlan (Container = Physical Device)

```bash
# Create macvlan network on host interface eth0
docker network create \
  -d macvlan \
  --subnet=192.168.1.0/24 \
  --gateway=192.168.1.1 \
  -o parent=eth0 \
  macvlan_net

# Container gets own MAC, IP on physical LAN
docker run --network macvlan_net --ip 192.168.1.100 nginx
```

**Modes**:
- `bridge` (default) — containers talk via parent interface
- `private` — containers isolated, no talk even via parent
- `vepa` — requires VEPA switch
- `passthru` — single container per parent

### Ipvlan (Lighter Weight)

```bash
# L2 mode (same broadcast domain)
docker network create -d ipvlan --subnet=192.168.1.0/24 -o parent=eth0 -o ipvlan_mode=l2 ipvlan_net

# L3 mode (routed, different subnets)
docker network create -d ipvlan --subnet=10.0.0.0/16 -o parent=eth0 -o ipvlan_mode=l3 ipvlan_l3
```

---

## 4.8 Service Discovery Patterns

### 1. Docker DNS (Built-in)
```yaml
# Compose: automatic
services:
  api:
    environment:
      DB_HOST: db              # Resolves to db container IP
```

### 2. External DNS (Consul, etcd, CoreDNS)
```yaml
# Register service
docker run -d --name consul consul agent -dev -client=0.0.0.0

# Service registers itself (via Registrator or app)
# Other services query: dig @consul api.service.consul
```

### 3. Load Balancing (Ingress)

```yaml
# Swarm ingress (automatic)
services:
  web:
    image: nginx
    ports:
      - "80:80"
    deploy:
      replicas: 3
# Swarm routes mesh: any node port 80 → any web replica
```

---

## 4.9 Network Troubleshooting Toolkit

### Essential Commands

```bash
# List networks
docker network ls

# Inspect network (subnet, containers, options)
docker network inspect myapp_net

# Container network info
docker inspect container_name | jq '.[0].NetworkSettings'

# Test connectivity from container
docker exec api ping web
docker exec api nc -zv web 80
docker exec api curl -v http://web:80/health

# View iptables rules (Docker manages these)
iptables -t nat -L DOCKER -n -v
iptables -t filter -L DOCKER-USER -n -v

# Network namespace inspection
docker exec api ip addr show
docker exec api ip route show
docker exec api ss -tulpn

# Enter container network namespace
nsenter -t $(docker inspect -f '{{.State.Pid}}' api) -n ip addr
```

### Common Issues & Fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `connection refused` | Service not listening on 0.0.0.0 | Bind to `0.0.0.0` not `127.0.0.1` |
| `name resolution failed` | Default bridge (no DNS) | Use user-defined bridge |
| `no route to host` | Overlay network not converged | Check Swarm health, firewall ports |
| `DNS works but curl fails` | Port mismatch | Check `EXPOSE` vs `ports` vs app listen port |
| `host.docker.internal` fails | Docker Desktop only | Use `host.docker.internal` (Mac/Win) or gateway IP (Linux) |

### Host Access from Container (Linux)

```bash
# No host.docker.internal on Linux — use gateway
docker exec api curl http://host.docker.internal:3000  # Mac/Win only

# Linux: use gateway IP (usually 172.17.0.1 for default bridge)
# Or for user-defined networks:
docker network inspect myapp_net -f '{{.IPAM.Config}}'
# Gateway is first IP in subnet

# Better: add host as extra host
docker run --add-host=host.docker.internal:host-gateway nginx
```

---

## 4.10 Network Security

### Network Policies (Conceptual - Swarm/K8s)

```yaml
# Docker doesn't enforce network policies natively
# Use: Swarm (no built-in), Kubernetes (NetworkPolicy), Cilium, Calico
```

### Docker Network Firewall (iptables)

```bash
# DOCKER-USER chain: user rules persist across Docker restarts
# Allow specific source to container port
iptables -I DOCKER-USER -s 192.168.1.0/24 -p tcp --dport 80 -j ACCEPT

# Block all except specific
iptables -I DOCKER-USER -p tcp --dport 80 -j DROP
iptables -I DOCKER-USER -s 10.0.0.0/8 -p tcp --dport 80 -j ACCEPT
```

### TLS for Container Communication

```yaml
# Use mutual TLS (mTLS) via service mesh (Istio, Linkerd, Consul Connect)
# Or terminate at reverse proxy (nginx, Traefik, Caddy)
```

---

## 4.11 Advanced: CNI Plugins

```bash
# Docker supports CNI via --cni-config-dir
# Use: Calico, Weave, Flannel, Cilium for advanced networking
# Enable in /etc/docker/daemon.json:
{
  "cni-config-dir": "/etc/cni/net.d"
}
```

---

## 📚 Further Reading

- [Docker Networking Overview](https://docs.docker.com/network/)
- [Overlay Networking](https://docs.docker.com/network/overlay/)
- [Macvlan Driver](https://docs.docker.com/network/macvlan/)
- [Container Network Interface (CNI)](https://github.com/containernetworking/cni)

---

**Next**: [Module 05: Storage, Volumes & Data Persistence →](./05-storage-volumes.md)