# Production-Grade FastAPI

A production-ready FastAPI backend application with enterprise-grade authentication, session management, rate limiting, monitoring, and comprehensive security features.

## ✨ Features

### 🔐 Authentication & Authorization

- **JWT-based authentication** with access and refresh tokens
- **Token rotation** - Refresh tokens are rotated on each use for enhanced security
- **HTTP-only cookies** - Refresh tokens stored securely in HTTP-only cookies (XSS protection)
- **Argon2 password hashing** - Industry-leading password hashing algorithm
- **OAuth2 password bearer scheme** - Standard OAuth2 implementation
- **Token blacklist** - Redis-backed token revocation for instant logout

### 🛡️ Session Management

- **Active session tracking** - Track all logged-in devices and browsers
- **Session metadata** - Device type, browser, OS, IP address, geolocation
- **Selective session revocation** - Logout from specific devices
- **Logout from all devices** - Force logout everywhere (password change, security breach)
- **Automatic session cleanup** - Expired sessions removed from database

### 🔒 Security Features

- **Rate limiting** - Per-endpoint rate limiting with SlowAPI
- **CORS protection** - Configurable Cross-Origin Resource Sharing
- **GZip compression** - Response compression for performance
- **Trusted Host middleware** - Host header attack prevention
- **Request logging** - Unique request IDs for traceability
- **CSRF protection** - SameSite cookie attributes

### 📊 Monitoring & Observability

- **Structured logging** - Rotating file handlers with configurable levels
- **Request/response timing** - Performance metrics on every request
- **Custom exception handlers** - Consistent error responses
- **Prometheus metrics** - Built-in metrics via prometheus-fastapi-instrumentator

### 🗄️ Database

- **PostgreSQL** - Production-grade relational database
- **SQLAlchemy ORM** - Type-safe database operations
- **Alembic migrations** - Version-controlled schema management
- **Async session support** - Ready for async operations

### 🧪 Testing

- **Pytest suite** - Comprehensive test coverage
- **In-memory SQLite** - Fast, isolated test execution
- **Mocked Redis** - Reliable testing without external dependencies
- **Test fixtures** - Reusable authentication and session fixtures

## 📁 Project Structure

```
Production-Grade-FatAPI/
├── app/
│   ├── api/              # API dependencies and helpers
│   │   └── deps.py       # Dependency injectors (auth, db)
│   ├── core/             # Core configuration and utilities
│   │   ├── config.py     # Application settings
│   │   ├── security.py   # JWT, passwords, sessions
│   │   ├── limiter.py    # Rate limiting configuration
│   │   ├── logging.py    # Logging setup
│   │   ├── middleware.py # Custom middlewares
│   │   └── redis_client.py # Redis connection
│   ├── db/               # Database configuration
│   │   ├── deps.py       # DB dependency injector
│   │   └── session.py    # Database session factory
│   ├── models/           # SQLAlchemy models
│   │   ├── user.py       # User model
│   │   └── session.py    # Session tracking model
│   ├── schemas/          # Pydantic schemas
│   │   └── user.py       # Request/response schemas
│   ├── services/         # Business logic services
│   │   └── auth_service.py # Authentication logic
│   ├── routes/           # API route handlers
│   │   ├── auth.py       # Authentication endpoints
│   │   └── users.py      # User management endpoints
│   └── main.py           # Application entry point
├── alembic/              # Database migrations
│   └── versions/         # Migration files
├── tests/                # Test suite
│   ├── conftest.py       # Test configuration
│   ├── test_auth.py      # Authentication tests
│   └── test_users.py     # User management tests
├── dockerfile/           # Docker configuration
├── requirements.txt      # Python dependencies
└── README.md            # This file
```

## 🚀 Quick Start

### Prerequisites

- Python 3.11+
- PostgreSQL 14+
- Redis 7+

### 1. Clone the Repository

```bash
git clone <repository-url>
cd Production-Grade-FatAPI
```

### 2. Create Virtual Environment

```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file in the project root:

```env
# Database Configuration
DATABASE_URL=postgresql://postgres:password@localhost:5433/fastapi_prod_db

# Security Configuration
SECRET_KEY=your-super-secret-key-at-least-32-characters-long
ALGORITHM=HS256

# Token Expiration (in minutes)
ACCESS_TOKEN_EXPIRE_MINUTES=15
REFRESH_TOKEN_EXPIRE_MINUTES=10080  # 7 days

# Debug & Logging
DEBUG=False
LOG_LEVEL=INFO
LOG_TO_FILE=False
LOG_FILE_PATH=app.log

# Redis Configuration
REDIS_URL=redis://localhost:6379/0
```

> ⚠️ **Security Note**: In production, set `SECURE_COOKIE=true` and use HTTPS. For local development, you may need to set `SECURE_COOKIE=false` in the code.

### 5. Setup Database

```bash
# Run Alembic migrations to create tables
alembic upgrade head
```

### 6. Run the Application

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at `http://localhost:8000`.

**Interactive API Docs**: http://localhost:8000/docs

## 📡 API Endpoints

### Authentication (`/auth`)

| Method | Endpoint | Description | Auth | Rate Limit |
|--------|----------|-------------|------|------------|
| POST | `/auth/register` | Register new user | No | 5/min |
| POST | `/auth/login` | Login (returns access token, sets refresh cookie) | No | 10/min |
| POST | `/auth/refresh` | Refresh access token (with rotation) | No | 5/min |
| POST | `/auth/logout` | Logout current session | Yes | 5/min |
| POST | `/auth/logout/all` | Logout from all devices | Yes | 3/min |
| GET | `/auth/sessions` | Get active sessions | Yes | 10/min |
| DELETE | `/auth/sessions/{id}` | Revoke specific session | Yes | 5/min |

### Users (`/users`)

| Method | Endpoint | Description | Auth | Admin |
|--------|----------|-------------|------|-------|
| GET | `/users/me` | Get current user profile | Yes | No |
| PATCH | `/users/me` | Update current user profile | Yes | No |
| POST | `/users/me/change-password` | Change password (revokes all sessions) | Yes | No |
| DELETE | `/users/me` | Delete current account | Yes | No |
| GET | `/users/me/sessions` | Get my active sessions | Yes | No |
| DELETE | `/users/me/sessions/{id}` | Revoke my session | Yes | No |
| DELETE | `/users/me/sessions/all` | Logout all other devices | Yes | No |
| GET | `/users` | List all users | Yes | Yes |
| GET | `/users/{id}` | Get user by ID | Yes | No* |
| DELETE | `/users/{id}` | Delete user | Yes | Yes |

*Regular users can only access their own profile

### Utility Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Health check |
| GET | `/metrics` | Prometheus metrics |
| GET | `/error` | Test error handling (debug only) |

## 💡 Usage Examples

### Register a User

```bash
curl -X POST "http://localhost:8000/auth/register" \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "password": "SecurePass123!"}'
```

### Login (with HTTP-only cookie)

```bash
# Login - refresh token is set as HTTP-only cookie
curl -X POST "http://localhost:8000/auth/login" \
  -H "Content-Type: application/json" \
  -c cookies.txt \
  -d '{"email": "user@example.com", "password": "SecurePass123!"}'
```

Response:
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 900,
  "user": {
    "id": 1,
    "email": "user@example.com",
    "is_superuser": false
  }
}
```

### Access Protected Endpoint

```bash
curl -X GET "http://localhost:8000/users/me" \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
```

### Refresh Access Token

```bash
# Refresh token automatically uses HTTP-only cookie
curl -X POST "http://localhost:8000/auth/refresh" \
  -b cookies.txt
```

### Change Password

```bash
curl -X POST "http://localhost:8000/users/me/change-password?old_password=OldPass123!&new_password=NewPass456!" \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
```

### Get Active Sessions

```bash
curl -X GET "http://localhost:8000/users/me/sessions" \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
```

Response:
```json
[
  {
    "id": 1,
    "device_type": "desktop",
    "browser": "Chrome",
    "os": "macOS",
    "ip_address": "192.168.1.1",
    "created_at": "2026-03-03T10:00:00",
    "last_used_at": "2026-03-03T12:30:00",
    "is_active": true
  }
]
```

### Logout from Specific Device

```bash
curl -X DELETE "http://localhost:8000/users/me/sessions/1" \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
```

### Logout from All Devices

```bash
curl -X POST "http://localhost:8000/auth/logout/all" \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
```

## 🧪 Running Tests

```bash
# Run all tests
pytest

# Run with verbose output
pytest -v

# Run with coverage
pytest --cov=app --cov-report=html

# Run specific test file
pytest tests/test_auth.py

# Run specific test
pytest tests/test_auth.py::TestUserLogin::test_login_success
```

## 🗄️ Database Migrations

```bash
# Create a new migration after model changes
alembic revision --autogenerate -m "Description of changes"

# Apply all pending migrations
alembic upgrade head

# Rollback one migration
alembic downgrade -1

# Rollback to specific revision
alembic downgrade <revision_id>

# View migration history
alembic history

# Show current migration state
alembic current
```

## 🔐 Security Best Practices Implemented

### Token Management

| Feature | Implementation |
|---------|----------------|
| **Short-lived access tokens** | 15 minutes (configurable) |
| **Long-lived refresh tokens** | 7 days (configurable) |
| **Token rotation** | New refresh token issued on each refresh |
| **Token hashing** | Refresh tokens hashed before database storage |
| **HTTP-only cookies** | Refresh tokens not accessible to JavaScript |
| **Secure flag** | Cookies only sent over HTTPS (production) |
| **SameSite** | CSRF protection via SameSite=lax |

### Session Security

| Feature | Implementation |
|---------|----------------|
| **Session tracking** | All active sessions stored in database |
| **Device fingerprinting** | User-Agent parsed for device/browser/OS |
| **IP tracking** | Client IP recorded for each session |
| **Instant revocation** | Redis blacklist for immediate token invalidation |
| **Cascade deletion** | Sessions deleted when user is deleted |

### Password Security

| Feature | Implementation |
|---------|----------------|
| **Argon2 hashing** | Winner of Password Hashing Competition |
| **Salt** | Automatic salt generation per password |
| **Memory-hard** | Resistant to GPU/ASIC attacks |
| **Password change** | All sessions revoked on password change |

## 📊 Monitoring

### Prometheus Metrics

Metrics are exposed at `/metrics`:

- Request count
- Request latency
- Error rate
- In-flight requests

### Logging Configuration

```python
# In .env file
LOG_LEVEL=INFO          # DEBUG, INFO, WARNING, ERROR, CRITICAL
LOG_TO_FILE=False       # Enable file logging
LOG_FILE_PATH=app.log   # Log file location
```

Log format:
```
2026-03-03 12:00:00,000 - app.main - INFO - Initializing FastAPI Application...
2026-03-03 12:00:01,000 - app.core.middleware - INFO - Incoming request abc123: GET /users/me
2026-03-03 12:00:01,050 - app.core.middleware - INFO - Completed request abc123: GET /users/me - Status: 200 - Time: 0.0500s
```

## 🐳 Docker Deployment

Create a `Dockerfile` in the `dockerfile/` directory:

```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY . .

# Run migrations
RUN alembic upgrade head

# Expose port
EXPOSE 8000

# Run application
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

## 🔧 Configuration Reference

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | - | PostgreSQL connection string |
| `SECRET_KEY` | - | JWT signing key (min 32 chars) |
| `ALGORITHM` | `HS256` | JWT algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `15` | Access token lifetime |
| `REFRESH_TOKEN_EXPIRE_MINUTES` | `10080` | Refresh token lifetime (7 days) |
| `DEBUG` | `False` | Debug mode |
| `LOG_LEVEL` | `INFO` | Logging level |
| `LOG_TO_FILE` | `False` | File logging enabled |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection string |

## 🛠️ Development

### Code Quality

Recommended tools for development:

```bash
# Code formatting
pip install black
black app/

# Linting
pip install ruff
ruff check app/

# Type checking
pip install mypy
mypy app/
```

### Adding New Endpoints

1. Create route handler in `app/routes/`
2. Define Pydantic schemas in `app/schemas/`
3. Create/update SQLAlchemy models in `app/models/`
4. Add dependency injectors in `app/api/deps.py`
5. Include router in `app/main.py`
6. Create Alembic migration for schema changes
7. Add tests in `tests/`

## 📝 License

MIT License

## 🤝 Contributing

Contributions are welcome! Please follow these steps:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Make your changes
4. Add/update tests
5. Run tests (`pytest`)
6. Commit your changes (`git commit -m 'Add amazing feature'`)
7. Push to the branch (`git push origin feature/amazing-feature`)
8. Open a Pull Request

## 📧 Support

For issues and questions, please open an issue on the repository.
