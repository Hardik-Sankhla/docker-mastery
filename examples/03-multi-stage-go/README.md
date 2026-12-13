# Multi-Stage Go Example

Ultra-minimal Go application using distroless base image.

## Files

```
03-multi-stage-go/
├── Dockerfile
├── .dockerignore
├── go.mod
├── go.sum
├── main.go
└── README.md
```

## Dockerfile

```dockerfile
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
```

## go.mod

```go
module github.com/example/multi-stage-go

go 1.22

require (
    github.com/gin-gonic/gin v1.9.1
    github.com/prometheus/client_golang v1.17.0
)
```

## main.go (cmd/server/main.go)

```go
package main

import (
	"net/http"
	"os"
	"time"

	"github.com/gin-gonic/gin"
	"github.com/prometheus/client_golang/prometheus"
	"github.com/prometheus/client_golang/prometheus/promauto"
	"github.com/prometheus/client_golang/prometheus/promhttp"
)

var (
	httpRequestsTotal = promauto.NewCounterVec(
		prometheus.CounterOpts{
			Name: "http_requests_total",
			Help: "Total number of HTTP requests",
		},
		[]string{"method", "endpoint", "status"},
	)
	httpRequestDuration = promauto.NewHistogramVec(
		prometheus.HistogramOpts{
			Name:    "http_request_duration_seconds",
			Help:    "HTTP request latency in seconds",
			Buckets: prometheus.DefBuckets,
		},
		[]string{"method", "endpoint"},
	)
)

func main() {
	// Disable debug mode in production
	gin.SetMode(gin.ReleaseMode)
	
	r := gin.New()
	r.Use(gin.Recovery())
	r.Use(metricsMiddleware())
	
	// Health check
	r.GET("/health", func(c *gin.Context) {
		c.JSON(http.StatusOK, gin.H{
			"status":    "healthy",
			"timestamp": time.Now().UTC().Format(time.RFC3339),
		})
	})
	
	// Ready check
	r.GET("/ready", func(c *gin.Context) {
		c.JSON(http.StatusOK, gin.H{
			"status":    "ready",
			"timestamp": time.Now().UTC().Format(time.RFC3339),
		})
	})
	
	// Metrics endpoint
	r.GET("/metrics", gin.WrapH(promhttp.Handler()))
	
	// Example API
	r.GET("/api/hello", func(c *gin.Context) {
		c.JSON(http.StatusOK, gin.H{
			"message":     "Hello from multi-stage Go! 🐳",
			"goVersion":   "1.22",
			"environment": os.Getenv("ENV"),
		})
	})
	
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	
	r.Run(":" + port)
}

func metricsMiddleware() gin.HandlerFunc {
	return func(c *gin.Context) {
		start := time.Now()
		c.Next()
		duration := time.Since(start).Seconds()
		
		httpRequestsTotal.WithLabelValues(
			c.Request.Method,
			c.FullPath(),
			string(rune(c.Writer.Status())),
		).Inc()
		
		httpRequestDuration.WithLabelValues(
			c.Request.Method,
			c.FullPath(),
		).Observe(duration)
	}
}
```

## .dockerignore

```
vendor
bin
*.exe
*.test
*.out
.git
.gitignore
.env
Dockerfile
.dockerignore
README.md
```

## Build & Run

```bash
# Build
docker build -t multi-stage-go .

# Run
docker run -d -p 8080:8080 --name go-app multi-stage-go

# Test
curl http://localhost:8080/health
curl http://localhost:8080/api/hello
curl http://localhost:8080/metrics

# Inspect image size (should be ~15-20MB)
docker image ls multi-stage-go

# Multi-arch build
docker buildx build --platform linux/amd64,linux/arm64 -t multi-stage-go:latest --push .
```

## Key Concepts Demonstrated

1. **Static binary** — `CGO_ENABLED=0` for fully static compilation
2. **Distroless base** — No shell, no package manager, minimal attack surface
3. **Non-root user** — UID 65532 (distroless nonroot)
4. **Cache mounts** — Go module and build cache persisted
5. **Optimized binary** — `-ldflags="-s -w"` strips debug info
6. **Prometheus metrics** — Built-in observability
7. **CA certs included** — For HTTPS client calls
8. **Multi-arch ready** — Buildx supports linux/amd64, linux/arm64

## Image Size Comparison

| Stage | Base Image | Size |
|-------|------------|------|
| Builder | golang:1.22-alpine | ~300 MB |
| Runner | gcr.io/distroless/static-debian12:nonroot | ~3 MB |
| **Final** | **distroless + binary** | **~15 MB** |

vs single-stage: ~300 MB