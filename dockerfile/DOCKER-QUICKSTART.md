# Quick Docker Reference

## 🚀 Quick Start Commands

### First Time Setup

```bash
# 1. Build the production image
docker build -f dockerfile/Dockerfile -t fastapi-app:latest .

# 2. Start all services (API + PostgreSQL + Redis)
cd dockerfile
docker compose up -d

# 3. Check if everything is running
docker compose ps

# 4. Test the API
curl http://localhost:8000/
```

### Daily Development

```bash
# Start development environment with hot reload
cd dockerfile
docker compose -f docker-compose.dev.yml up -d

# View logs
docker compose -f docker-compose.dev.yml logs -f api

# Stop everything
docker compose -f docker-compose.dev.yml down
```

---

## 📝 Common Commands Cheat Sheet

### Build
```bash
# Build image
docker build -f dockerfile/Dockerfile -t fastapi-app:latest .

# Rebuild without cache
docker build --no-cache -f dockerfile/Dockerfile -t fastapi-app:latest .
```

### Run
```bash
# Production (with PostgreSQL + Redis)
cd dockerfile && docker compose up -d

# Development (with hot reload)
cd dockerfile && docker compose -f docker-compose.dev.yml up -d

# Production with Nginx
cd dockerfile && docker compose --profile production up -d
```

### Logs
```bash
# Follow logs
docker compose logs -f

# Specific service
docker compose logs -f api

# Last 100 lines
docker compose logs --tail=100 api
```

### Stop/Clean
```bash
# Stop services
docker compose down

# Stop and remove volumes (fresh database)
docker compose down -v

# Remove all Docker resources
docker compose down -v --rmi all
```

### Database
```bash
# Run migrations
docker compose exec api alembic upgrade head

# Check migration status
docker compose exec api alembic current

# Access PostgreSQL
docker compose exec db psql -U postgres -d fastapi_prod_db

# Backup database
docker compose exec db pg_dump -U postgres fastapi_prod_db > backup.sql

# Restore database
docker compose exec -T db psql -U postgres fastapi_prod_db < backup.sql
```

### Redis
```bash
# Access Redis CLI
docker compose exec redis redis-cli

# Check Redis info
docker compose exec redis redis-cli info
```

### Testing
```bash
# Run tests in container
docker compose exec api pytest

# Run tests with coverage
docker compose exec api pytest --cov=app --cov-report=html
```

### Shell Access
```bash
# Bash shell
docker compose exec api bash

# Python shell
docker compose exec api python

# Run one-off command
docker compose run --rm api python -c "print('Hello')"
```

---

## 🔧 Troubleshooting Quick Fixes

### Container won't start
```bash
# Check logs
docker compose logs api

# Inspect container
docker inspect fastapi-app
```

### Database connection failed
```bash
# Restart database
docker compose restart db

# Check if database is ready
docker compose exec db pg_isready
```

### Port already in use
```bash
# Find process using port 8000
lsof -i :8000

# Kill process
kill -9 <PID>

# Or use different port
docker compose up -d --port 8001:8000
```

### Reset everything
```bash
# Stop and remove everything
docker compose down -v --rmi all

# Rebuild and start
docker compose up -d --build
```

---

## 📊 URLs Reference

| Service | URL | Credentials |
|---------|-----|-------------|
| API | http://localhost:8000 | - |
| API Docs | http://localhost:8000/docs | - |
| ReDoc | http://localhost:8000/redoc | - |
| PostgreSQL | localhost:5432 | postgres/postgres |
| Redis | localhost:6379 | - |
| pgAdmin | http://localhost:5050 | admin@example.com/admin |

---

## 🎯 Production Checklist

- [ ] Set strong `SECRET_KEY` (min 32 characters)
- [ ] Configure `DATABASE_URL` for production database
- [ ] Set `DEBUG=false`
- [ ] Configure `CORS_ORIGINS` for your domain
- [ ] Enable HTTPS (configure SSL in nginx.conf)
- [ ] Set up proper logging (`LOG_LEVEL=INFO`)
- [ ] Configure resource limits in docker-compose.yml
- [ ] Set up health checks
- [ ] Configure backup strategy for database
- [ ] Set up monitoring (Prometheus/Grafana)

---

## 📖 Full Documentation

For detailed deployment guide, see: [DEPLOYMENT.md](DEPLOYMENT.md)
