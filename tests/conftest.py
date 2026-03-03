import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.db.session import Base
from app.db.deps import get_db
from app.core.security import hash_password

# Use an in-memory SQLite database for fast, isolated tests
SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="function")
def db_session():
    """Create a fresh database session for each test."""
    # Setup test DB tables
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    yield session
    session.close()
    # Teardown
    Base.metadata.drop_all(bind=engine)


import fakeredis


@pytest.fixture(scope="function", autouse=True)
def mock_redis(monkeypatch):
    """
    Replace the real Redis client with a fake in-memory one
    so our tests don't require or pollute a real Redis instance.
    """
    fake_client = fakeredis.FakeRedis(decode_responses=True)

    # We only need to overwrite the core client instance. The interior imports
    # will naturally fetch this mocked object!
    import app.core.redis_client
    monkeypatch.setattr(app.core.redis_client, "redis_client", fake_client)

    yield fake_client


@pytest.fixture(scope="function")
def client(db_session, mock_redis):
    """Create a test client with database and redis mocks."""
    # Dependency override
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db

    # Disable rate limiting for testing purposes
    app.state.limiter.enabled = False

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def auth_headers(client):
    """Fixture to get authenticated user headers."""
    # Setup - Register and login a normal user to get a token
    client.post(
        "/auth/register",
        json={"email": "normal_user@example.com", "password": "Password123"}
    )
    res = client.post(
        "/auth/login",
        json={"email": "normal_user@example.com", "password": "Password123"}
    )
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def superuser_headers(client, db_session):
    """Fixture to get superuser authenticated headers."""
    from app.models.user import User
    
    email = "admin_user@example.com"
    client.post("/auth/register", json={"email": email, "password": "AdminPass123"})

    admin = db_session.query(User).filter(User.email == email).first()
    admin.is_superuser = True
    db_session.commit()

    res = client.post("/auth/login", json={"email": email, "password": "AdminPass123"})
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
