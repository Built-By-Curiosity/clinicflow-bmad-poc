from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from clinicflow_api.core.config import get_settings


def to_sqlalchemy_url(url: str) -> str:
    """Accept plain postgresql:// URLs and use the psycopg 3 driver."""
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url.removeprefix("postgresql://")
    return url


@lru_cache
def get_engine() -> Engine:
    return create_engine(
        to_sqlalchemy_url(get_settings().database_url),
        pool_pre_ping=True,
        # Keeps SQLAlchemy from adding the values to its errors. PostgreSQL's own DETAIL line can
        # still hold a whole row, so never log the text of a database error (INV-7).
        hide_parameters=True,
        connect_args={"options": "-c timezone=UTC"},  # times are read back as UTC (AD-5)
    )


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one session per request."""
    session = sessionmaker(bind=get_engine(), expire_on_commit=False)()
    try:
        yield session
    finally:
        session.close()
