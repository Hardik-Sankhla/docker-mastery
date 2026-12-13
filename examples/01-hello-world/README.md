# Hello World Example

Minimal Docker example demonstrating basic concepts.

## Files

```
01-hello-world/
├── Dockerfile
├── .dockerignore
├── app.py
└── README.md
```

## Dockerfile

```dockerfile
# syntax = docker/dockerfile:1.7

# Use minimal Python base
FROM python:3.12-alpine

# Create non-root user
RUN addgroup -g 1000 app && adduser -u 1000 -G app -D app

# Set working directory
WORKDIR /app

# Copy application
COPY --chown=app:app app.py .

# Switch to non-root
USER app

# Expose port
EXPOSE 8080

# Run
CMD ["python", "app.py"]
```

## Application (app.py)

```python
#!/usr/bin/env python3
"""Simple HTTP server for demonstration."""

import os
from http.server import HTTPServer, BaseHTTPRequestHandler

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-type', 'text/html')
        self.end_headers()
        hostname = os.uname().nodename
        message = f"""
        <html>
        <body>
            <h1>Hello from Docker! 🐳</h1>
            <p>Hostname: {hostname}</p>
            <p>Python: {os.sys.version}</p>
        </body>
        </html>
        """
        self.wfile.write(message.encode())

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 8080))
    server = HTTPServer(('0.0.0.0', port), Handler)
    print(f"Starting server on port {port}...")
    server.serve_forever()
```

## .dockerignore

```
__pycache__
*.pyc
.pytest_cache
.env
.git
.gitignore
Dockerfile
.dockerignore
README.md
```

## Build & Run

```bash
# Build
docker build -t hello-world .

# Run
docker run -d -p 8080:8080 --name hello hello-world

# Test
curl http://localhost:8080

# Logs
docker logs hello

# Cleanup
docker stop hello && docker rm hello
```

## Key Concepts Demonstrated

1. **Minimal base image** — python:3.12-alpine (~50MB)
2. **Non-root user** — UID 1000
3. **COPY --chown** — Sets ownership in single layer
4. **EXPOSE** — Documents port 8080
5. **Exec form CMD** — Proper signal handling
6. **.dockerignore** — Excludes unnecessary files