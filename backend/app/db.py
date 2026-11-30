from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.engine import Connection

from app.config import settings

engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
    future=True,
)


def get_connection() -> Iterator[Connection]:
    with engine.connect() as connection:
        yield connection


@contextmanager
def transaction(connection: Connection):
    if connection.in_transaction():
        connection.rollback()
    with connection.begin():
        yield
