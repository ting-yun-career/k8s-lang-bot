"""HTTP API. Also serves the built frontend, so one process runs everything."""

import logging
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from pydantic import BaseModel, Field

from app.graph import build_graph
from app.llm import ConfigError, env, settings

logger = logging.getLogger("uvicorn.error")

ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIST = ROOT / "frontend" / "dist"
# Chat history lives in one SQLite file. Delete it to erase all chats.
DB_PATH = Path(env("CHAT_DB", str(ROOT / "data" / "chat.db")))


@asynccontextmanager
async def lifespan(app: FastAPI):
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    async with AsyncSqliteSaver.from_conn_string(str(DB_PATH)) as saver:
        app.state.graph = build_graph(saver)
        yield


app = FastAPI(title="Chatbot", lifespan=lifespan)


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


@app.get("/api/healthz")
def healthz() -> dict:
    return {"status": "ok"}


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


# Last, so it never hides an /api route. Skipped until the frontend is built.
if FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
