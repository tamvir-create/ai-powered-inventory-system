from collections.abc import Iterator

import psycopg
from psycopg.rows import dict_row

from app.core.config import settings


def conninfo() -> str:
    return psycopg.conninfo.make_conninfo(
        host=settings.postgres_host,
        port=settings.postgres_port,
        dbname=settings.postgres_db,
        user=settings.postgres_user,
        password=settings.postgres_password,
    )


def get_db() -> Iterator[psycopg.Connection]:
    """FastAPI dependency: one connection per request.

    autocommit is on for single statements; multi-step writes use
    `with db.transaction():` so they commit or roll back together.
    """
    conn = psycopg.connect(conninfo(), row_factory=dict_row, autocommit=True)
    try:
        yield conn
    finally:
        conn.close()
