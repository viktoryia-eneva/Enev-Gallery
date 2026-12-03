"""Connection pool to the shared Supabase database.

The app connects as the limited role gallery_app (GALLERY_DATABASE_URL).
Table names are always written with their schema: APP for the gallery's
tables, SRC for the Management System tables, e.g. f"{APP}.albums".
"""
from contextlib import contextmanager

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from config import setting
from schema import check_names

DATABASE_URL = setting("GALLERY_DATABASE_URL")
APP = setting("GALLERY_APP_SCHEMA", "gallery")
SRC = setting("GALLERY_SOURCE_SCHEMA", "public")
# Only for the tests: connect as admin, then act as a NOLOGIN test role
ACT_AS_ROLE = setting("GALLERY_DB_ROLE")

check_names(APP, SRC, *([ACT_AS_ROLE] if ACT_AS_ROLE else []))

_pool: ConnectionPool | None = None


def _configure(connection):
    connection.row_factory = dict_row
    if ACT_AS_ROLE:
        connection.execute(f"SET ROLE {ACT_AS_ROLE}")
    connection.execute("SET TIME ZONE 'Europe/Sofia'")
    connection.commit()


def pool() -> ConnectionPool:
    global _pool
    if _pool is None:
        if not DATABASE_URL:
            raise RuntimeError("GALLERY_DATABASE_URL is not set")
        _pool = ConnectionPool(
            DATABASE_URL,
            min_size=1,
            max_size=5,
            configure=_configure,
            check=ConnectionPool.check_connection,
            open=True,
        )
    return _pool


def close_pool() -> None:
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


@contextmanager
def get_connection():
    """One transaction: committed at the end, rolled back on an error."""
    with pool().connection() as connection:
        yield connection
