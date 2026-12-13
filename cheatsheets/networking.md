# Docker Networking Commands Reference

> **Complete networking command reference for Docker and Docker Compose.**

---

## 🐳 Docker Network Commands

### Network Management
```bash
# List networks
docker network ls
docker network ls --filter driver=bridge
docker network ls --format "table {{.Name}}\t{{.Driver}}\t{{.Scope}}"

# Create networks
docker network create mynet
docker network create --driver bridge mynet
docker network create --driver overlay --attachable myoverlay
docker network create --driver macvlan \
  --subnet=192.168.1.0/24 \
  --gateway=192.168.1.1 \
  -o parent=eth0 \
  mymacvlan

# Create with options
docker network create \
  --driver bridge \
  --subnet 172.20.0.0/16 \
  --gateway 172.20.0.1 \
  --ip-range 172.20.10.0/24 \
  --opt com.docker.network.bridge.name=br-mynet \
  --opt com.docker.network.bridge.enable_icc=true \
  --opt com.docker.network.bridge.enable_ip_masquerade=true \
  mynet

# Inspect
docker network inspect mynet
docker network inspect mynet --format '{{json .IPAM.Config}}'

# Connect/Disconnect containers
docker network connect mynet container
docker network connect --ip 172.20.0.10 mynet container
docker network disconnect mynet container

# Remove
docker network rm mynet
docker network prune
docker network prune --filter until=24h
```

### Container Network Commands
```bash
# Run with network
docker run -d --network mynet myimage
docker run -d --network host myimage
docker run -d --network none myimage

# Network mode
docker run -d --network container:other_container myimage

# Port publishing
docker run -d -p 8080:80 myimage
docker run -d -p 127.0.0.1:8080:80 myimage
docker run -d -p 8080:80/udp myimage

# DNS
docker run -d --dns 1.1.1.1 --dns 8.8.8.8 myimage
docker run -d --dns-search example.com myimage
docker run -d --hostname myhost --domainname example.com myimage

# Extra hosts
docker run -d --add-host host.docker.internal:host-gateway myimage
docker run -d --add-host api.local:127.0.0.1 myimage

# MAC address
docker run -d --mac-address 02:42:ac:11:00:02 myimage

# Sysctls (network tuning)
docker run -d --sysctl net.core.somaxconn=1024 myimage
```

---

## 🔍 Network Inspection & Debugging

### From Host
```bash
# List container networks
docker inspect container --format '{{json .NetworkSettings.Networks}}' | jq

# Container IP
docker inspect container --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}'

# All container IPs
docker ps --format "{{.Names}}" | xargs -I {} sh -c 'echo -n "{} "; docker inspect {} --format "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}"'

# Network interfaces
docker exec container ip addr show
docker exec container ip link show

# Routing table
docker exec container ip route show
docker exec container ip route get 8.8.8.8

# DNS resolution
docker exec container nslookup google.com
docker exec container dig @1.1.1.1 google.com
docker exec container getent hosts service_name

# Port listening
docker exec container ss -tulpn
docker exec container netstat -tulpn

# Connections
docker exec container ss -tan
docker exec container netstat -an

# Bandwidth
docker exec container iftop -n
docker exec container nethogs

# Traceroute
docker exec container traceroute google.com
docker exec container mtr google.com
```

### From Host Namespace (nsenter)
```bash
# Get container PID
PID=$(docker inspect -f '{{.State.Pid}}' container)

# Network namespace
nsenter -t $PID -n ip addr show
nsenter -t $PID -n ip route show
nsenter -t $PID -n ss -tulpn
nsenter -t $PID -n iptables -L -n -v
nsenter -t $PID -n netstat -tulpn

# All namespaces
nsenter -t $PID -a sh
```

### Bridge Network Details
```bash
# Show docker0 bridge
ip link show docker0
ip addr show docker0
bridge link show dev docker0
bridge fdb show dev docker0

# Veth pairs
ip link show type veth
# Match container: docker exec container cat /sys/class/net/eth0/iflink

# iptables rules
iptables -t nat -L DOCKER -n -v
iptables -t filter -L DOCKER-USER -n -v
iptables -t filter -L FORWARD -n -v | grep docker
```

---

## 🌐 Docker Compose Networking

### Compose Network Syntax
```yaml
services:
  web:
    networks:
      - frontend
      - backend
    ports:
      - "80:80"
    expose:
      - "8080"

  api:
    networks:
      - backend
    expose:
      - "3000"

networks:
  frontend:
    driver: bridge
    enable_ipv6: true
    ipam:
      config:
        - subnet: 172.20.0.0/16

  backend:
    driver: bridge
    internal: true
```

### Compose Network Commands
```bash
# List project networks
docker compose config --networks

# Inspect
docker network inspect project_frontend

# Network name format: project_network
# Service DNS: service_name.project_network
# Container DNS: container_name.project_network
```

---

## 🔧 Network Drivers

### Bridge (Default)
```bash
# Default bridge: docker0 (172.17.0.0/16)
# No DNS between containers
# Use --link or user-defined bridge

# User-defined bridge
docker network create -d bridge mynet
# DNS works: container name = hostname
```

### Host
```bash
# No network isolation
docker run --network host myimage
# Container shares host network stack
# Port mapping not needed
# No DNS isolation
```

### Overlay (Swarm)
```bash
# Create on manager
docker network create -d overlay --attachable myoverlay

# Ports required:
# 2377/tcp - Swarm management
# 7946/tcp/udp - Gossip
# 4789/udp - VXLAN

# In compose (Swarm deploy)
networks:
  app_net:
    driver: overlay
    attachable: true
```

### Macvlan
```bash
# Bridge mode (default)
docker network create -d macvlan \
  --subnet=192.168.1.0/24 \
  --gateway=192.168.1.1 \
  -o parent=eth0 \
  mymacvlan

# Private mode (isolated)
docker network create -d macvlan \
  -o parent=eth0 \
  -o macvlan_mode=private \
  mymacvlan_private

# Container gets own MAC/IP on physical LAN
docker run --network mymacvlan --ip 192.168.1.100 myimage
```

### Ipvlan
```bash
# L2 mode
docker network create -d ipvlan \
  --subnet=192.168.1.0/24 \
  -o parent=eth0 \
  -o ipvlan_mode=l2 \
  myipvlan_l2

# L3 mode (routed)
docker network create -d ipvlan \
  --subnet=10.0.0.0/16 \
  -o parent=eth0 \
  -o ipvlan_mode=l3 \
  myipvlan_l3
```

### None
```bash
# No networking
docker run --network none myimage
# Only loopback interface
```

---

## 🔒 Network Security

### DOCKER-USER Chain (Persistent Rules)
```bash
# Allow specific subnet to port 80
iptables -I DOCKER-USER -s 192.168.1.0/24 -p tcp --dport 80 -j ACCEPT

# Block all except specific
iptables -I DOCKER-USER -p tcp --dport 80 -j DROP
iptables -I DOCKER-USER -s 10.0.0.0/8 -p tcp --dport 80 -j ACCEPT

# Save rules
iptables-save > /etc/iptables/rules.v4
```

### Network Policies (Conceptual - Use K8s/Cilium)
```yaml
# Kubernetes NetworkPolicy example
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-policy
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
      - podSelector:
          matchLabels:
            app: web
      ports:
      - protocol: TCP
        port: 3000
  egress:
    - to:
      - podSelector:
          matchLabels:
            app: db
      ports:
      - protocol: TCP
        port: 5432
```

---

## 🐛 Troubleshooting Commands

### Connectivity Tests
```bash
# Ping
docker exec container ping -c 3 other_container
docker exec container ping -c 3 8.8.8.8

# TCP connection
docker exec container nc -zv other_container 80
docker exec container nc -zv 8.8.8.8 53

# HTTP test
docker exec container curl -v http://other_container:80/health
docker exec container wget -qO- http://other_container:80/health

# DNS test
docker exec container nslookup other_container
docker exec container dig other_container

# Port scan
docker exec container nmap -p 80,443 other_container
```

### Common Issues
```bash
# "Connection refused" - service not listening on 0.0.0.0
docker exec container ss -tulpn | grep :80
# Fix: bind to 0.0.0.0 not 127.0.0.1

# "Name resolution failed" - using default bridge
docker network ls
# Fix: use user-defined bridge network

# "No route to host" - overlay network issues
docker node ls
docker network inspect ingress

# "Host port already in use"
ss -tulpn | grep :80
# Fix: change host port or stop conflicting service

# DNS works but connection fails - wrong port
docker exec container curl -v http://service:8080
# Check EXPOSE vs ports vs app listen port
```

### Performance
```bash
# Network throughput
docker run --rm --network host networkstatic/iperf3 -s  # Server
docker run --rm --network host networkstatic/iperf3 -c SERVER_IP  # Client

# Latency
docker exec container ping -c 10 other_container

# MTU issues
docker exec container ip link show eth0
# Check MTU matches host
```

---

## 📋 Quick Reference Card

| Task | Command |
|------|---------|
| Create bridge network | `docker network create -d bridge mynet` |
| Create overlay network | `docker network create -d overlay --attachable mynet` |
| Connect container | `docker network connect mynet container` |
| Disconnect container | `docker network disconnect mynet container` |
| List networks | `docker network ls` |
| Inspect network | `docker network inspect mynet` |
| Remove network | `docker network rm mynet` |
| Prune unused | `docker network prune` |
| Container IP | `docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' container` |
| Test DNS | `docker exec container nslookup service` |
| Test TCP | `docker exec container nc -zv service 80` |
| View iptables | `iptables -t nat -L DOCKER -n -v` |
| Enter netns | `nsenter -t $(docker inspect -f '{{.State.Pid}}' container) -n` |