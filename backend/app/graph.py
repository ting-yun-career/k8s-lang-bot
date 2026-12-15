"""LangGraph: START -> retrieve -> llm -> END. Add new nodes here."""

import logging
from pathlib import Path

from langchain_core.messages import AIMessage, SystemMessage
from langgraph.graph import END, START, MessagesState, StateGraph

from app.llm import get_llm
from app.rag import retrieve

logger = logging.getLogger("uvicorn.error")

# Messages sent to the model. The database keeps all of them.
HISTORY_LIMIT = 20

# Domain behaviour lives in prompt.md, domain facts in knowledge.md.
SYSTEM_PROMPT = Path(__file__).with_name("prompt.md").read_text().strip()


class State(MessagesState):
    context: str


class EmptyReply(Exception):
    pass


def build_graph(pool, checkpointer):
    async def retrieve_node(state: State) -> dict:
        try:
            rows = await retrieve(pool, state["messages"][-1].text)
        except Exception as exc:
            logger.warning("Retrieval failed: %s", type(exc).__name__)
            rows = []
        return {"context": "\n\n".join(row["content"] for row in rows)}

    async def llm_node(state: State) -> dict:
        history = state["messages"][-HISTORY_LIMIT:]
        while history and history[0].type != "human":
            history = history[1:]
        system = f"{SYSTEM_PROMPT}\n\nInformation:\n{state['context']}"
        response = await get_llm().ainvoke([SystemMessage(system), *history])
        # .text drops thinking blocks, so a thread works with any provider.
        reply = str(response.text).strip()
        if not reply:
            raise EmptyReply()
        return {"messages": [AIMessage(reply)]}

    builder = StateGraph(State)
    builder.add_node("retrieve", retrieve_node)
    builder.add_node("llm", llm_node)
    builder.add_edge(START, "retrieve")
    builder.add_edge("retrieve", "llm")
    builder.add_edge("llm", END)
    return builder.compile(checkpointer=checkpointer)
