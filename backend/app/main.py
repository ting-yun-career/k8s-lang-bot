"""HTTP API."""

import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from prometheus_fastapi_instrumentator import Instrumentator
from pydantic import BaseModel, Field

from app.db import create_pool
from app.graph import build_graph
from app.llm import ConfigError, settings
from app.tracing import setup_tracing

logger = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_tracing()
    async with create_pool() as pool:
        app.state.pool = pool
        app.state.graph = build_graph(pool, AsyncPostgresSaver(pool))
        yield


app = FastAPI(title="Chatbot", lifespan=lifespan)
Instrumentator(excluded_handlers=["/metrics", "/healthz", "/readyz"]).instrument(app).expose(app)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    thread_id: uuid.UUID | None = None
    # Sent again on retry, so the message is stored once.
    message_id: uuid.UUID | None = None


class ChatResponse(BaseModel):
    reply: str
    thread_id: uuid.UUID
    provider: str
    model: str


class Message(BaseModel):
    role: str
    content: str


class History(BaseModel):
    thread_id: uuid.UUID
    messages: list[Message]


def config(thread_id: uuid.UUID) -> dict:
    return {"configurable": {"thread_id": str(thread_id)}}


@app.get("/healthz")
@app.get("/api/healthz")
def healthz() -> dict:
    return {"status": "ok"}


@app.get("/readyz")
async def readyz(request: Request) -> dict:
    async with request.app.state.pool.connection(timeout=3) as conn:
        await conn.execute("SELECT 1")
    return {"status": "ready"}


@app.post("/api/chat")
async def chat(body: ChatRequest, request: Request) -> ChatResponse:
    thread_id = body.thread_id or uuid.uuid4()
    message = HumanMessage(body.message, id=str(body.message_id or uuid.uuid4()))
    provider = "?"
    try:
        provider, model = settings()
        state = await request.app.state.graph.ainvoke({"messages": [message]}, config(thread_id))
    except ConfigError as exc:
        logger.error("Config error: %s", exc)
        raise HTTPException(500, str(exc)) from None
    except Exception as exc:
        # Exception text can hold URLs, account IDs or keys: expose the type only.
        status = getattr(exc, "status_code", None)
        reason = type(exc).__name__ + (f", status {status}" if status else "")
        logger.error("Chat failed (%s): %s", provider, reason)
        raise HTTPException(502, f"Chat request failed ({reason})") from None

    return ChatResponse(
        reply=state["messages"][-1].text, thread_id=thread_id, provider=provider, model=model
    )


@app.get("/api/chat/{thread_id}")
async def history(thread_id: uuid.UUID, request: Request) -> History:
    state = await request.app.state.graph.aget_state(config(thread_id))
    roles = {"human": "user", "ai": "assistant"}
    return History(
        thread_id=thread_id,
        messages=[
            Message(role=roles[m.type], content=m.text)
            for m in state.values.get("messages", [])
            if m.type in roles
        ],
    )
