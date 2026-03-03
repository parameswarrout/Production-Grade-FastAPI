from functools import lru_cache
from typing import Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker

from app.core.config import settings

# ------------------------------------------
# Database Engine Configuration
# ------------------------------------------

# Connection pool settings for production efficiency
engine = create_engine(
    settings.DATABASE_URL,
    pool_size=10,  # Number of connections to keep in the pool
    max_overflow=20,  # Extra connections allowed beyond pool_size
    pool_timeout=30,  # Seconds to wait for connection from pool
    pool_recycle=1800,  # Recycle connections after 30 minutes
    pool_pre_ping=True,  # Verify connection before using (prevents stale connections)
    echo=settings.DEBUG,  # Log SQL queries in debug mode
)


# ------------------------------------------
# Connection Health Check
# ------------------------------------------

@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    """Set SQLite pragmas for better performance (if using SQLite)."""
    # Only for SQLite, skip for PostgreSQL
    if "sqlite" in settings.DATABASE_URL:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA cache_size=10000")
        cursor.close()


# ------------------------------------------
# Session Factory
# ------------------------------------------

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    expire_on_commit=False,  # Prevent lazy loading after commit
)


# ------------------------------------------
# Base Model
# ------------------------------------------

Base = declarative_base()


# ------------------------------------------
# Database Dependency Injector
# ------------------------------------------

def get_db() -> Generator[Session, None, None]:
    """
    Database session dependency injector.
    
    Yields a database session and ensures it's closed after use.
    Uses try/finally to guarantee cleanup even if exceptions occur.
    
    Usage:
        @router.get("/items")
        def get_items(db: Session = Depends(get_db)):
            ...
    """
    db: Session = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# ------------------------------------------
# Database Health Check
# ------------------------------------------

def check_database_connection() -> bool:
    """
    Check if database connection is healthy.
    
    Returns:
        bool: True if connection is successful, False otherwise
    """
    try:
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        db.close()
        return True
    except Exception:
        return False


@lru_cache(maxsize=1)
def get_engine():
    """Get cached database engine instance."""
    return engine
