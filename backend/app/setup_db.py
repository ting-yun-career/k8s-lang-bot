"""Create tables and load knowledge. Runs before the backend starts."""

import time

import psycopg
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.rows import dict_row

from app.llm import require
from app.rag import ingest

LOCK = 727001


def connect() -> psycopg.Connection:
    """On a new cluster Postgres needs a while to start: wait for it."""
    deadline = time.monotonic() + 300
    while True:
        try:
            return psycopg.connect(
                require("DATABASE_URL"),
                autocommit=True,
                prepare_threshold=0,
                row_factory=dict_row,
            )
        except psycopg.OperationalError:
            if time.monotonic() > deadline:
                raise
            time.sleep(3)


def main() -> None:
    with connect() as conn:
        # Two replicas start together: only one may migrate at a time.
        # Poll, do not block: a blocked query deadlocks CREATE INDEX CONCURRENTLY.
        while not conn.execute("SELECT pg_try_advisory_lock(%s) AS ok", (LOCK,)).fetchone()["ok"]:
            time.sleep(1)
        PostgresSaver(conn).setup()
        print(f"loaded {ingest(conn)} documents")


if __name__ == "__main__":
    main()
