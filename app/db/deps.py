from typing import Generator

from sqlalchemy.orm import Session

from app.db.session import SessionLocal


def get_db() -> Generator[Session, None, None]:
    """
    Database session dependency injector.
    
    Imports from the centralized session module.
    This wrapper exists for backwards compatibility and easier imports.
    """
    from app.db.session import get_db as _get_db
    yield from _get_db()
