# Docker Deployment Guide

## Production-Grade FastAPI Application

This guide covers deploying the FastAPI application using Docker in various environments.

---

## 📋 Table of Contents

1. [Prerequisites](#prerequisites)
2. [Quick Start](#quick-start)
3. [Local Development](#local-development)
4. [Production Deployment](#production-deployment)
5. [Environment Variables](#environment-variables)
6. [Docker Commands Reference](#docker-commands-reference)
7. [Troubleshooting](#troubleshooting)
8. [Security Best Practices](#security-best-practices)

---

## Prerequisites

### Required Software

- **Docker**: Version 24.0 or higher
- **Docker Compose**: Version 2.20 or higher
- **Git**: For cloning the repository

### Check Installation

```bash
# Check Docker version
docker --version

# Check Docker Compose version
docker compose version

# Expected output:
# Docker version 24.0.0, build abc123
# Docker Compose version v2.20.0
```

---

## Quick Start

### 1. Clone the Repository

```bash
git clone <repository-url>
cd Production-Grade-FatAPI
```

### 2. Build and Run

```bash
# Build the Docker image
docker build -f dockerfile/Dockerfile -t fastapi-app:latest .

# Run with Docker Compose (includes PostgreSQL and Redis)
cd dockerfile
docker compose up -d
```

### 3. Verify Deployment

```bash
# Check container status
docker compose ps

# View logs
docker compose logs -f api

# Test the API
curl http://localhost:8000/
```

Expected response:
```json
{"message": "FastAPI Backend Running"}
```

---

## Local Development

### Using Docker Compose

```bash
# Start all services (API, PostgreSQL, Redis)
cd dockerfile
docker compose up -d

# View logs
docker compose logs -f

# Stop all services
docker compose down

# Stop and remove volumes (fresh start)
docker compose down -v
```

### Access Services

| Service | URL | Credentials |
|---------|-----|-------------|
| API | http://localhost:8000 | - |
| API Docs | http://localhost:8000/docs | - |
| PostgreSQL | localhost:5432 | postgres/postgres |
| Redis | localhost:6379 | - |

### Development with Hot Reload

```bash
# Run with volume mount for code changes
docker compose -f docker-compose.dev.yml up -d
```

---

## Production Deployment

### Option 1: Docker Compose (Single Server)

#### 1. Create Production Environment File

```bash
# Create .env.production
cat > .env.production << EOF
DATABASE_URL=postgresql://user:password@db:5432/fastapi_prod_db
SECRET_KEY=your-super-secret-key-min-32-characters
REDIS_URL=redis://redis:6379/0
DEBUG=false
LOG_LEVEL=INFO
EOF
```

#### 2. Deploy

```bash
# Build production image
docker build -f dockerfile/Dockerfile -t fastapi-app:prod .

# Deploy with production profile
docker compose --env-file .env.production --profile production up -d
```

### Option 2: Docker Swarm

#### 1. Initialize Swarm

```bash
docker swarm init
```

#### 2. Create Stack File (docker-stack.yml)

```yaml
version: '3.8'

services:
  api:
    image: fastapi-app:prod
    deploy:
      replicas: 4
      resources:
        limits:
          cpus: '1'
          memory: 512M
      restart_policy:
        condition: on-failure
    environment:
      - DATABASE_URL=postgresql://user:password@db:5432/fastapi_prod_db
      - REDIS_URL=redis://redis:6379/0
    networks:
      - fastapi-network
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/"]
      interval: 30s
      timeout: 10s
      retries: 3

  db:
    image: postgres:15-alpine
    volumes:
      - postgres_data:/var/lib/postgresql/data
    environment:
      - POSTGRES_PASSWORD=password
    networks:
      - fastapi-network

  redis:
    image: redis:7-alpine
    networks:
      - fastapi-network

networks:
  fastapi-network:

volumes:
  postgres_data:
```

#### 3. Deploy Stack

```bash
docker stack deploy -c docker-stack.yml fastapi
```

### Option 3: Kubernetes

#### 1. Create Deployment (k8s/deployment.yaml)

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: fastapi-app
  labels:
    app: fastapi
spec:
  replicas: 4
  selector:
    matchLabels:
      app: fastapi
  template:
    metadata:
      labels:
        app: fastapi
    spec:
      containers:
      - name: api
        image: fastapi-app:prod
        ports:
        - containerPort: 8000
        env:
        - name: DATABASE_URL
          valueFrom:
            secretKeyRef:
              name: fastapi-secrets
              key: database-url
        - name: SECRET_KEY
          valueFrom:
            secretKeyRef:
              name: fastapi-secrets
              key: secret-key
        resources:
          requests:
            memory: "256Mi"
            cpu: "250m"
          limits:
            memory: "512Mi"
            cpu: "500m"
        livenessProbe:
          httpGet:
            path: /
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /
            port: 8000
          initialDelaySeconds: 5
          periodSeconds: 5
```

#### 2. Deploy to Kubernetes

```bash
# Create secrets
kubectl create secret generic fastapi-secrets \
  --from-literal=database-url='postgresql://...' \
  --from-literal=secret-key='your-secret-key'

# Apply deployment
kubectl apply -f k8s/deployment.yaml

# Apply service
kubectl apply -f k8s/service.yaml
```

---

## Environment Variables

### Required Variables

| Variable | Description | Example |
|----------|-------------|---------|
| `DATABASE_URL` | PostgreSQL connection string | `postgresql://user:pass@host:5432/db` |
| `SECRET_KEY` | JWT signing key (min 32 chars) | `your-super-secret-key-min-32-characters` |
| `REDIS_URL` | Redis connection string | `redis://localhost:6379/0` |

### Optional Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DEBUG` | `false` | Enable debug mode |
| `LOG_LEVEL` | `INFO` | Logging level (DEBUG, INFO, WARNING, ERROR) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `15` | Access token lifetime |
| `REFRESH_TOKEN_EXPIRE_MINUTES` | `10080` | Refresh token lifetime (7 days) |
| `CORS_ORIGINS` | `*` | Comma-separated allowed origins |

### Environment File Template

```bash
# .env
DATABASE_URL=postgresql://postgres:password@localhost:5432/fastapi_prod_db
SECRET_KEY=your-super-secret-key-at-least-32-characters-long
REDIS_URL=redis://localhost:6379/0

# Application Settings
DEBUG=false
LOG_LEVEL=INFO

# Token Settings
ACCESS_TOKEN_EXPIRE_MINUTES=15
REFRESH_TOKEN_EXPIRE_MINUTES=10080

# CORS
CORS_ORIGINS=https://your-domain.com
```

---

## Docker Commands Reference

### Building

```bash
# Build image
docker build -f dockerfile/Dockerfile -t fastapi-app:latest .

# Build with no cache (fresh build)
docker build --no-cache -f dockerfile/Dockerfile -t fastapi-app:latest .

# Build for specific platform
docker build --platform linux/amd64 -f dockerfile/Dockerfile -t fastapi-app:latest .
```

### Running

```bash
# Run container
docker run -d -p 8000:8000 --name fastapi fastapi-app:latest

# Run with environment variables
docker run -d -p 8000:8000 \
  -e DATABASE_URL=postgresql://... \
  -e SECRET_KEY=your-secret-key \
  --name fastapi fastapi-app:latest

# Run with .env file
docker run -d -p 8000:8000 --env-file .env --name fastapi fastapi-app:latest
```

### Container Management

```bash
# List containers
docker ps
docker ps -a

# View logs
docker logs fastapi
docker logs -f fastapi  # Follow logs
docker logs --tail 100 fastapi  # Last 100 lines

# Execute commands
docker exec -it fastapi bash
docker exec -it fastapi python -c "print('Hello')"

# Stop/Start/Restart
docker stop fastapi
docker start fastapi
docker restart fastapi

# Remove container
docker rm fastapi
```

### Image Management

```bash
# List images
docker images

# Remove image
docker rmi fastapi-app:latest

# Save image
docker save -o fastapi-app.tar fastapi-app:latest

# Load image
docker load -i fastapi-app.tar

# Push to registry
docker tag fastapi-app:latest registry.example.com/fastapi-app:latest
docker push registry.example.com/fastapi-app:latest
```

### Docker Compose

```bash
# Start services
docker compose up -d

# Stop services
docker compose down

# View logs
docker compose logs -f
docker compose logs -f api

# Scale services
docker compose up -d --scale api=4

# Rebuild and restart
docker compose up -d --build

# View running services
docker compose ps
```

---

## Troubleshooting

### Container Won't Start

```bash
# Check logs
docker logs fastapi

# Check container status
docker inspect fastapi

# Run interactively for debugging
docker run -it --rm fastapi-app:latest bash
```

### Database Connection Issues

```bash
# Test database connection from container
docker exec -it fastapi python -c "
from app.db.session import check_database_connection
print(check_database_connection())
"

# Check if database is accessible
docker exec -it fastapi ping db
```

### Redis Connection Issues

```bash
# Test Redis connection
docker exec -it fastapi redis-cli -h redis ping

# Check Redis logs
docker compose logs redis
```

### Performance Issues

```bash
# Check resource usage
docker stats

# Check container health
docker inspect --format='{{.State.Health.Status}}' fastapi

# View detailed stats
docker stats --no-stream
```

### Migration Issues

```bash
# Run migrations manually
docker exec -it fastapi alembic upgrade head

# Check migration status
docker exec -it fastapi alembic current

# Rollback if needed
docker exec -it fastapi alembic downgrade -1
```

---

## Security Best Practices

### 1. Use Non-Root User

The Dockerfile creates a non-root user (`appuser`) for running the application:

```dockerfile
RUN groupadd --gid 1000 appgroup && \
    useradd --uid 1000 --gid appgroup --shell /bin/bash --create-home appuser

USER appuser
```

### 2. Secrets Management

**Never** commit secrets to version control. Use:

```bash
# Docker secrets (Swarm)
docker secret create db_password db_password.txt

# Kubernetes secrets
kubectl create secret generic db-credentials --from-literal=password=secret

# Environment files (not committed)
echo "SECRET_KEY=your-secret" >> .env
echo ".env" >> .gitignore
```

### 3. Network Security

```yaml
# docker-compose.yml
networks:
  fastapi-network:
    driver: bridge
    ipam:
      config:
        - subnet: 172.28.0.0/16
```

### 4. Image Scanning

```bash
# Scan for vulnerabilities
docker scan fastapi-app:latest

# Use Trivy for detailed scanning
trivy image fastapi-app:latest
```

### 5. Resource Limits

```yaml
# docker-compose.yml
services:
  api:
    deploy:
      resources:
        limits:
          cpus: '1'
          memory: 512M
        reservations:
          cpus: '0.5'
          memory: 256M
```

### 6. HTTPS Configuration

For production, always use HTTPS:

1. Obtain SSL certificate (Let's Encrypt recommended)
2. Configure Nginx with SSL (see `nginx.conf`)
3. Enable HSTS headers
4. Redirect HTTP to HTTPS

---

## CI/CD Integration

### GitHub Actions Example

```yaml
# .github/workflows/deploy.yml
name: Deploy to Production

on:
  push:
    branches: [main]

jobs:
  build-and-deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      
      - name: Build Docker image
        run: docker build -f dockerfile/Dockerfile -t fastapi-app:${{ github.sha }} .
      
      - name: Run tests
        run: docker run fastapi-app:${{ github.sha }} pytest
      
      - name: Push to registry
        run: |
          docker tag fastapi-app:${{ github.sha }} registry.example.com/fastapi-app:latest
          docker push registry.example.com/fastapi-app:latest
      
      - name: Deploy to server
        run: |
          ssh user@server "docker pull registry.example.com/fastapi-app:latest && docker compose up -d"
```

---

## Monitoring

### Health Checks

```bash
# Check API health
curl http://localhost:8000/

# Check database health
curl http://localhost:8000/health/db

# View Prometheus metrics
curl http://localhost:8000/metrics
```

### Logging

```bash
# View application logs
docker compose logs -f api

# Export logs to file
docker compose logs api > app.log

# Structured logging (JSON)
# Configure in .env: LOG_LEVEL=INFO
```

---

## Support

For issues and questions:
- Check logs: `docker compose logs -f`
- Review documentation: http://localhost:8000/docs
- Open an issue on the repository

---

## License

MIT License
