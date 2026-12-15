"""RAG: knowledge stored as vectors in Postgres (pgvector)."""

from pathlib import Path

from langchain_ollama import OllamaEmbeddings

from app.llm import env

KNOWLEDGE = Path(__file__).with_name("knowledge.md")
EMBED_MODEL = "nomic-embed-text"

CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS documents (
    id serial PRIMARY KEY,
    title text NOT NULL,
    content text NOT NULL,
    embedding vector(768) NOT NULL
)
"""


def embedder() -> OllamaEmbeddings:
    return OllamaEmbeddings(
        model=EMBED_MODEL,
        base_url=env("OLLAMA_BASE_URL", "http://localhost:11434"),
        client_kwargs={"timeout": 60},
    )


def vector(values: list[float]) -> str:
    """pgvector's text format."""
    return "[" + ",".join(map(str, values)) + "]"


def chunks() -> list[tuple[str, str]]:
    """One chunk per '## ' section."""
    sections = KNOWLEDGE.read_text().split("\n## ")[1:]
    return [(s.split("\n", 1)[0].strip(), s.strip()) for s in sections]


def ingest(conn) -> int:
    """Replace the stored documents with knowledge.md."""
    items = chunks()
    # nomic-embed-text expects a task prefix.
    vectors = embedder().embed_documents([f"search_document: {c}" for _, c in items])
    conn.execute(CREATE_TABLE)
    with conn.transaction():
        conn.execute("DELETE FROM documents")
        for (title, content), values in zip(items, vectors):
            conn.execute(
                "INSERT INTO documents (title, content, embedding) VALUES (%s, %s, %s::vector)",
                (title, content, vector(values)),
            )
    return len(items)


async def retrieve(pool, question: str, limit: int = 3) -> list[dict]:
    values = await embedder().aembed_query(f"search_query: {question}")
    async with pool.connection() as conn:
        cursor = await conn.execute(
            "SELECT title, content FROM documents ORDER BY embedding <=> %s::vector LIMIT %s",
            (vector(values), limit),
        )
        return await cursor.fetchall()
