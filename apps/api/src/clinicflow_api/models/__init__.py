"""SQLAlchemy models. Baseline: the declarative Base only; models are added by stories."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
