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