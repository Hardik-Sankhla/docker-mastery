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