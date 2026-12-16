"""Terminal chat with the graph: python chat.py  (Ctrl+D to quit)."""

import uuid

from dotenv import load_dotenv

load_dotenv()  # before importing llm: it reads settings from the environment

from langchain_core.messages import HumanMessage  # noqa: E402
from langgraph.checkpoint.memory import MemorySaver  # noqa: E402

from graph import build_graph  # noqa: E402
from tracing import setup_tracing  # noqa: E402


def main() -> None:
    setup_tracing()
    graph = build_graph(MemorySaver())  # history lives in memory, for this run only
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    while True:
        try:
            text = input("you> ").strip()
        except EOFError:
            break
        if text:
            state = graph.invoke({"messages": [HumanMessage(text)]}, config)
            print("bot>", state["messages"][-1].text)


if __name__ == "__main__":
    main()
