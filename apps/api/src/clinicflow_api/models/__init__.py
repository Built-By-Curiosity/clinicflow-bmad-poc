"""The declarative Base. Each module keeps its own models (e.g. auth/models.py)."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
