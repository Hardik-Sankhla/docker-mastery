# syntax = docker/dockerfile:1.7

# ============================================
# STAGE 1: Builder — Compile Static Binary
# ============================================
FROM golang:1.22-alpine AS builder

# Build dependencies
RUN apk add --no-cache git make ca-certificates

WORKDIR /src

# Cache go modules
COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod \
    go mod download

# Build static binary
COPY . .
RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=linux GOARCH=amd64 \
    go build -ldflags="-s -w" -o /app/server ./cmd/server


# ============================================
# STAGE 2: Runner — Distroless (No Shell, No Package Manager)
# ============================================
FROM gcr.io/distroless/static-debian12:nonroot AS runner

# Copy CA certs for HTTPS calls
COPY --from=builder /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/

# Copy binary
COPY --from=builder /app/server /server

# Non-root user (UID 65532 in distroless nonroot)
USER 65532:65532

EXPOSE 8080

ENTRYPOINT ["/server"]