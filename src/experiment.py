"""Run the graph over a Phoenix dataset as an experiment.

    python src/experiment.py            # dataset "test"
    python src/experiment.py my-set     # another dataset
    python src/experiment.py --dry-run  # first example only, nothing is saved

Needs Phoenix running (see README). Results appear under Datasets -> <name> -> Experiments.
"""

import argparse
import uuid
from urllib.parse import urlparse

from dotenv import load_dotenv

load_dotenv()  # before importing llm: it reads settings from the environment

from langchain_core.messages import HumanMessage  # noqa: E402
from langgraph.checkpoint.memory import MemorySaver  # noqa: E402
from phoenix.client import Client  # noqa: E402
from phoenix.client.experiments import run_experiment  # noqa: E402

from graph import build_graph  # noqa: E402
from llm import DEFAULT_MODEL, env, get_llm  # noqa: E402

TASK_TIMEOUT_SECONDS = 600  # a slow local model needs far more than Phoenix's default 60


def last_text(messages: list[dict], kind: str) -> str:
    """Text of the last "human" or "ai" message in a serialized LangChain message list."""
    for message in reversed(messages):
        if message["type"] == kind:
            return str(message["data"]["content"])
    return ""


def make_task():
    graph = build_graph(MemorySaver())

    def task(input: dict) -> str:
        """Run one example through the graph and return the bot's reply."""
        question = last_text(input["messages"], "human")
        # A new thread per example, so examples never see each other's history.
        config = {"configurable": {"thread_id": str(uuid.uuid4())}}
        state = graph.invoke({"messages": [HumanMessage(question)]}, config)
        return state["messages"][-1].text

    return task


def not_empty(output: str) -> bool:
    """The bot said something."""
    return bool(output.strip())


def same_meaning(input: dict, output: str, expected: dict) -> tuple[float, str]:
    """LLM judge: does the reply say the same thing as the expected reply?"""
    question = last_text(input["messages"], "human")
    reference = last_text(expected["messages"], "ai")
    verdict = get_llm().invoke(
        "You grade a chatbot reply against a reference reply.\n"
        f"Question: {question}\nReference reply: {reference}\nChatbot reply: {output}\n"
        "Does the chatbot reply give the same answer as the reference, even if worded "
        "differently? Start your answer with YES or NO, then one short reason."
    ).text.strip()
    return (1.0 if verdict.upper().startswith("YES") else 0.0), verdict


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("dataset", nargs="?", default="test", help="Phoenix dataset name")
    parser.add_argument("--dry-run", action="store_true", help="one example, nothing saved")
    args = parser.parse_args()

    endpoint = env("PHOENIX_ENDPOINT", "http://localhost:6006/v1/traces")
    base_url = f"{urlparse(endpoint).scheme}://{urlparse(endpoint).netloc}"
    client = Client(base_url=base_url)  # passed on below, or it reads PHOENIX_ENDPOINT as its URL
    dataset = client.datasets.get_dataset(dataset=args.dataset)

    run_experiment(
        dataset=dataset,
        task=make_task(),
        evaluators=[not_empty, same_meaning],
        experiment_name=f"{env('LLM_MODEL', DEFAULT_MODEL)}",
        experiment_metadata={"model": env("LLM_MODEL", DEFAULT_MODEL)},
        timeout=TASK_TIMEOUT_SECONDS,
        dry_run=1 if args.dry_run else False,
        client=client,
    )


if __name__ == "__main__":
    main()
