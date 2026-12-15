"""Postgres connection pool."""

from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from app.llm import require


def create_pool() -> AsyncConnectionPool:
    return AsyncConnectionPool(
        require("DATABASE_URL"),
        # Settings the LangGraph checkpointer needs.
        kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
        check=AsyncConnectionPool.check_connection,
        open=False,
    )
