# Microservices with Docker Compose

Full-stack microservices example with API, Database, Cache, Reverse Proxy, and Worker.

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                      DOCKER COMPOSE STACK                       │
│                                                                 │
│  ┌──────────────┐                                               │
│  │   NGINX      │  Reverse Proxy / Load Balancer (Port 80/443) │
│  │   (Proxy)    │                                               │
│  └──────┬───────┘                                               │
│         │                                                       │
│  ┌──────┴───────┐                                               │
│  │    API       │  Go/Node.js API Service (Port 3000)          │
│  │  (Backend)   │                                               │
│  └──────┬───────┘                                               │
│         │                    ┌──────────────┐                   │
│         ├──┬─────────────────▶│   POSTGRES   │                   │
│         │  │                  │   (Database) │                   │
│         │  │                  │   Port 5432  │                   │
│         │  │                  └──────────────┘                   │
│         │  │                         │                           │
│         │  │                  ┌──────────────┐                   │
│         │  └─────────────────▶│    REDIS     │                   │
│         │                     │   (Cache)    │                   │
│         │                     │   Port 6379  │                   │
│         │                     └──────────────┘                   │
│         │                                                        │
│         ▼                                                        │
│  ┌──────────────┐                                               │
│  │   WORKER     │  Background Job Processor                     │
│  │  (Background)│                                               │
│  └──────────────┘                                               │
└─────────────────────────────────────────────────────────────────┘
```

## Files

```
05-microservices-compose/
├── docker-compose.yml
├── docker-compose.prod.yml
├── .env.example
├── nginx/
│   ├── nginx.conf
│   └── conf.d/
│       └── default.conf
├── api/
│   ├── Dockerfile
│   ├── package.json
│   └── src/
│       └── index.ts
├── worker/
│   ├── Dockerfile
│   ├── package.json
│   └── src/
│       └── index.ts
└── README.md
```

## docker-compose.yml (Development)

```yaml
services:
  # Reverse Proxy
  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf:ro
      - ./nginx/conf.d:/etc/nginx/conf.d:ro
    depends_on:
      - api
    networks:
      - frontend
    restart: unless-stopped

  # API Service
  api:
    build:
      context: ./api
      dockerfile: Dockerfile.dev
    environment:
      NODE_ENV: development
      DATABASE_URL: postgres://postgres:postgres@db:5432/myapp
      REDIS_URL: redis://redis:6379
      PORT: 3000
    volumes:
      - ./api/src:/app/src
      - ./api/package.json:/app/package.json
    ports:
      - "3000:3000"
    depends_on:
      db:
        condition: service_healthy
      redis:
        condition: service_started
    networks:
      - frontend
      - backend
    restart: unless-stopped
    command: npm run dev

  # Background Worker
  worker:
    build:
      context: ./worker
      dockerfile: Dockerfile.dev
    environment:
      NODE_ENV: development
      DATABASE_URL: postgres://postgres:postgres@db:5432/myapp
      REDIS_URL: redis://redis:6379
    volumes:
      - ./worker/src:/app/src
      - ./worker/package.json:/app/package.json
    depends_on:
      db:
        condition: service_healthy
      redis:
        condition: service_started
    networks:
      - backend
    restart: unless-stopped
    command: npm run dev

  # Database
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: postgres
      POSTGRES_DB: myapp
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./init-scripts:/docker-entrypoint-initdb.d:ro
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres -d myapp"]
      interval: 10s
      timeout: 5s
      retries: 5
      start_period: 30s
    networks:
      - backend
    restart: unless-stopped

  # Cache
  redis:
    image: redis:7-alpine
    command: redis-server --appendonly yes
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - backend
    restart: unless-stopped

volumes:
  postgres_data:
  redis_data:

networks:
  frontend:
    driver: bridge
  backend:
    driver: bridge
    internal: true
```

## docker-compose.prod.yml (Production Overlay)

```yaml
services:
  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf:ro
      - ./nginx/conf.d:/etc/nginx/conf.d:ro
      - ./certs:/etc/nginx/certs:ro
    deploy:
      resources:
        limits:
          cpus: "0.25"
          memory: 128M
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
      target: runner
    environment:
      NODE_ENV: production
    deploy:
      replicas: 3
      resources:
        limits:
          cpus: "1"
          memory: 1G
        reservations:
          cpus: "0.5"
          memory: 512M
      restart_policy:
        condition: on-failure
        delay: 5s
        max_attempts: 3
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:3000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
    logging:
      driver: json-file
      options:
        max-size: "50m"
        max-file: "5"

  worker:
    build:
      context: ./worker
      dockerfile: Dockerfile
      target: runner
    environment:
      NODE_ENV: production
    deploy:
      replicas: 2
      resources:
        limits:
          cpus: "0.5"
          memory: 512M
      restart_policy:
        condition: on-failure
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: ${DB_USER}
      POSTGRES_PASSWORD: ${DB_PASSWORD}
      POSTGRES_DB: ${DB_NAME}
    volumes:
      - postgres_data:/var/lib/postgresql/data
    deploy:
      resources:
        limits:
          memory: 2G
    command: >
      postgres
      -c max_connections=200
      -c shared_buffers=256MB
      -c effective_cache_size=1GB
      -c maintenance_work_mem=128MB
      -c checkpoint_completion_target=0.9
      -c wal_buffers=16MB
      -c default_statistics_target=100
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"

  redis:
    image: redis:7-alpine
    command: redis-server --appendonly yes --maxmemory 256mb --maxmemory-policy allkeys-lru
    volumes:
      - redis_data:/data
    deploy:
      resources:
        limits:
          memory: 512M
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"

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

## .env.example

```bash
# Database
DB_USER=myapp
DB_PASSWORD=changeme
DB_NAME=myapp

# Redis
REDIS_PASSWORD=changeme

# Application
NODE_ENV=production
API_PORT=3000
WORKER_CONCURRENCY=5

# JWT
JWT_SECRET=changeme
JWT_EXPIRY=24h

# External APIs
EXTERNAL_API_KEY=changeme
```

## nginx/nginx.conf

```nginx
user nginx;
worker_processes auto;
error_log /var/log/nginx/error.log warn;
pid /var/run/nginx.pid;

events {
    worker_connections 1024;
    use epoll;
    multi_accept on;
}

http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;

    # Logging
    log_format main '$remote_addr - $remote_user [$time_local] "$request" '
                    '$status $body_bytes_sent "$http_referer" '
                    '"$http_user_agent" "$http_x_forwarded_for"';
    access_log /var/log/nginx/access.log main;

    # Performance
    sendfile on;
    tcp_nopush on;
    tcp_nodelay on;
    keepalive_timeout 65;
    types_hash_max_size 2048;
    client_max_body_size 10M;

    # Gzip
    gzip on;
    gzip_vary on;
    gzip_min_length 1024;
    gzip_proxied any;
    gzip_comp_level 6;
    gzip_types text/plain text/css text/xml text/javascript application/json application/javascript application/xml+rss application/atom+xml;

    # Rate limiting
    limit_req_zone $binary_remote_addr zone=api:10m rate=10r/s;
    limit_req_zone $binary_remote_addr zone=login:10m rate=1r/s;

    # Upstream
    upstream api_backend {
        least_conn;
        server api:3000 max_fails=3 fail_timeout=30s;
        keepalive 32;
    }

    # HTTP -> HTTPS redirect
    server {
        listen 80;
        server_name _;
        return 301 https://$host$request_uri;
    }

    # HTTPS
    server {
        listen 443 ssl http2;
        server_name _;

        ssl_certificate /etc/nginx/certs/tls.crt;
        ssl_certificate_key /etc/nginx/certs/tls.key;
        ssl_protocols TLSv1.2 TLSv1.3;
        ssl_ciphers HIGH:!aNULL:!MD5;

        # Security headers
        add_header X-Frame-Options DENY;
        add_header X-Content-Type-Options nosniff;
        add_header X-XSS-Protection "1; mode=block";
        add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;

        # API routes
        location /api/ {
            limit_req zone=api burst=20 nodelay;
            proxy_pass http://api_backend;
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection "upgrade";
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_cache_bypass $http_upgrade;
        }

        # Health checks (no rate limit)
        location /health {
            proxy_pass http://api_backend;
        }

        # Static files (if any)
        location / {
            proxy_pass http://api_backend;
            proxy_http_version 1.1;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
        }
    }
}
```

## API Dockerfile (api/Dockerfile)

```dockerfile
# syntax = docker/dockerfile:1.7

# ============================================
# STAGE 1: Builder
# ============================================
FROM node:20-alpine AS builder

RUN apk add --no-cache python3 make g++ git

WORKDIR /app

COPY package*.json ./
COPY tsconfig*.json ./

RUN --mount=type=cache,target=/root/.npm \
    npm ci --prefer-offline --no-audit

COPY . .
RUN npm run build
RUN npm test
RUN npm prune --production


# ============================================
# STAGE 2: Development Runner
# ============================================
FROM node:20-alpine AS dev
WORKDIR /app
USER node
ENV NODE_ENV=development
EXPOSE 3000
CMD ["npm", "run", "dev"]


# ============================================
# STAGE 3: Production Runner
# ============================================
FROM node:20-alpine AS runner
WORKDIR /app
USER node
ENV NODE_ENV=production
COPY --from=builder --chown=node:node /app/node_modules ./node_modules
COPY --from=builder --chown=node:node /app/dist ./dist
COPY --from=builder --chown=node:node /app/package.json ./
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD node -e "require('http').get('http://localhost:3000/health', (r) => { if (r.statusCode !== 200) process.exit(1) })"
CMD ["node", "dist/index.js"]
```

## Usage

```bash
# Development
cp .env.example .env
docker compose up -d --build

# View logs
docker compose logs -f api

# Run tests
docker compose exec api npm test

# Production
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build

# Scale API
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --scale api=5

# Stop
docker compose down
docker compose down -v  # Remove volumes (data loss!)
```

## Key Concepts Demonstrated

1. **Multi-service architecture** — API, Worker, DB, Cache, Proxy
2. **Network isolation** — Frontend (public) vs Backend (internal)
3. **Health checks** — Database, Redis, API readiness
4. **Dependency ordering** — `depends_on` with conditions
5. **Development vs Production** — Overlay compose files
5. **Resource limits** — CPU/Memory for each service
6. **Logging config** — JSON file driver with rotation
7. **Secrets via env_file** — `.env` not in Git
8. **Nginx reverse proxy** — Rate limiting, SSL, load balancing
9. **Named volumes** — Persistent data for DB/Redis
10. **Internal network** — Backend services not exposed to host