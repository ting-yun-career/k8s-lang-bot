"""LangGraph: START -> llm -> END. Add new nodes here."""

from pathlib import Path

from langchain_core.messages import AIMessage, SystemMessage
from langgraph.graph import END, START, MessagesState, StateGraph

from app.llm import get_llm

# Messages sent to the model. The database keeps all of them.
HISTORY_LIMIT = 20

# Domain behaviour and facts live in prompt.md.
SYSTEM_PROMPT = Path(__file__).with_name("prompt.md").read_text().strip()


class EmptyReply(Exception):
    pass


def build_graph(checkpointer):
    async def llm_node(state: MessagesState) -> dict:
        history = state["messages"][-HISTORY_LIMIT:]
        while history and history[0].type != "human":
            history = history[1:]
        response = await get_llm().ainvoke([SystemMessage(SYSTEM_PROMPT), *history])
        # .text drops thinking blocks, so a thread works with any provider.
        reply = str(response.text).strip()
        if not reply:
            raise EmptyReply()
        return {"messages": [AIMessage(reply)]}

    builder = StateGraph(MessagesState)
    builder.add_node("llm", llm_node)
    builder.add_edge(START, "llm")
    builder.add_edge("llm", END)
    return builder.compile(checkpointer=checkpointer)
