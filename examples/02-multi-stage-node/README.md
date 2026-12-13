# Multi-Stage Node.js Example

Production-grade Node.js/TypeScript application with multi-stage build.

## Files

```
02-multi-stage-node/
├── Dockerfile
├── .dockerignore
├── package.json
├── tsconfig.json
├── src/
│   └── index.ts
└── README.md
```

## Dockerfile

```dockerfile
# syntax = docker/dockerfile:1.7

# ============================================
# STAGE 1: Builder — Compile & Test
# ============================================
FROM node:20-alpine AS builder

# Install build dependencies
RUN apk add --no-cache python3 make g++ git

WORKDIR /app

# 1. Copy ONLY dependency manifests → cache layer
COPY package*.json ./
COPY tsconfig*.json ./

# 2. Install ALL deps (dev + prod) with cache mount
RUN --mount=type=cache,target=/root/.npm \
    npm ci --prefer-offline --no-audit

# 3. Copy source & build
COPY . .
RUN npm run build

# 4. Run tests in builder (fail fast)
RUN npm test

# 5. Prune dev dependencies for runner stage
RUN npm prune --production


# ============================================
# STAGE 2: Runner — Minimal Runtime
# ============================================
FROM node:20-alpine AS runner

# Security: non-root user (node user exists in node:alpine)
USER node

WORKDIR /app

# Copy only production artifacts
COPY --from=builder --chown=node:node /app/node_modules ./node_modules
COPY --from=builder --chown=node:node /app/dist ./dist
COPY --from=builder --chown=node:node /app/package.json ./

# Runtime config
ENV NODE_ENV=production
ENV PORT=3000

EXPOSE 3000

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD node -e "require('http').get('http://localhost:3000/health', (r) => { if (r.statusCode !== 200) process.exit(1) })"

CMD ["node", "dist/index.js"]
```

## package.json

```json
{
  "name": "multi-stage-node",
  "version": "1.0.0",
  "description": "Multi-stage Node.js example",
  "main": "dist/index.js",
  "scripts": {
    "build": "tsc",
    "start": "node dist/index.js",
    "dev": "ts-node src/index.ts",
    "test": "jest --passWithNoTests",
    "lint": "eslint src/**/*.ts"
  },
  "dependencies": {
    "express": "^4.18.2",
    "helmet": "^7.1.0",
    "compression": "^1.7.4"
  },
  "devDependencies": {
    "@types/express": "^4.17.21",
    "@types/node": "^20.10.0",
    "@types/jest": "^29.5.11",
    "typescript": "^5.3.2",
    "ts-node": "^10.9.2",
    "jest": "^29.7.0",
    "eslint": "^8.55.0",
    "@typescript-eslint/eslint-plugin": "^6.13.0",
    "@typescript-eslint/parser": "^6.13.0"
  },
  "engines": {
    "node": ">=20.0.0"
  }
}
```

## tsconfig.json

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "module": "commonjs",
    "lib": ["ES2022"],
    "outDir": "./dist",
    "rootDir": "./src",
    "strict": true,
    "esModuleInterop": true,
    "skipLibCheck": true,
    "forceConsistentCasingInFileNames": true,
    "resolveJsonModule": true,
    "declaration": true,
    "declarationMap": true,
    "sourceMap": true,
    "moduleResolution": "node"
  },
  "include": ["src/**/*"],
  "exclude": ["node_modules", "dist", "**/*.test.ts"]
}
```

## src/index.ts

```typescript
import express, { Request, Response, NextFunction } from 'express';
import helmet from 'helmet';
import compression from 'compression';

const app = express();
const PORT = process.env.PORT || 3000;

// Security middleware
app.use(helmet());
app.use(compression());
app.use(express.json());

// Health check endpoint
app.get('/health', (_req: Request, res: Response) => {
  res.json({ status: 'healthy', timestamp: new Date().toISOString() });
});

// Ready endpoint
app.get('/ready', (_req: Request, res: Response) => {
  res.json({ status: 'ready', timestamp: new Date().toISOString() });
});

// Example API
app.get('/api/hello', (_req: Request, res: Response) => {
  res.json({ 
    message: 'Hello from multi-stage Node.js! 🐳',
    nodeVersion: process.version,
    environment: process.env.NODE_ENV
  });
});

// Error handling
app.use((_req: Request, res: Response, _next: NextFunction) => {
  res.status(404).json({ error: 'Not found' });
});

app.use((err: Error, _req: Request, res: Response, _next: NextFunction) => {
  console.error(err);
  res.status(500).json({ error: 'Internal server error' });
});

// Start server
app.listen(PORT, () => {
  console.log(`Server running on port ${PORT} in ${process.env.NODE_ENV} mode`);
});

export default app;
```

## .dockerignore

```
node_modules
dist
.git
.gitignore
.env
.env.*
*.log
npm-debug.log*
.nyc_output
coverage
.vscode
.idea
*.swp
*.swo
Dockerfile
.dockerignore
README.md
```

## Build & Run

```bash
# Build
docker build -t multi-stage-node .

# Run
docker run -d -p 3000:3000 --name node-app multi-stage-node

# Test
curl http://localhost:3000/health
curl http://localhost:3000/api/hello

# Inspect image size
docker image ls multi-stage-node

# Multi-arch build
docker buildx build --platform linux/amd64,linux/arm64 -t multi-stage-node:latest --push .
```

## Key Concepts Demonstrated

1. **Multi-stage build** — Builder (with dev deps) → Runner (production only)
2. **Cache mounts** — `npm ci` uses persistent cache
3. **Layer ordering** — Package files copied before source
4. **Non-root user** — `USER node` (UID 1000)
5. **Health check** — HTTP endpoint for orchestration
6. **Production deps only** — `npm prune --production`
7. **Security headers** — Helmet.js in application
8. **Distroless-ready** — Can swap runner to `gcr.io/distroless/nodejs20-debian12`