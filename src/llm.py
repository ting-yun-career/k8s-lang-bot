"""The LLM: Ollama, set by env vars."""

import os
import re
from functools import lru_cache

from langchain_core.language_models import BaseChatModel

TIMEOUT_SECONDS = 120  # ollama on CPU is slow
DEFAULT_MODEL = "gemma4:26b"


def env(name: str, default: str = "") -> str:
    """Read an env var. Empty counts as unset."""
    return os.getenv(name, "").strip() or default


def ollama_url() -> str:
    """OLLAMA_HOST: host, host:port or full URL. Empty means this computer."""
    host = env("OLLAMA_HOST", "")
    if not host:
        return "http://localhost:11434"
    if "://" not in host:
        host = "http://" + host
    if not re.search(r":\d+$", host):
        host += ":11434"
    return host


@lru_cache
def get_llm() -> BaseChatModel:
    from langchain_ollama import ChatOllama

    return ChatOllama(
        model=env("LLM_MODEL", DEFAULT_MODEL),
        base_url=ollama_url(),
        client_kwargs={"timeout": TIMEOUT_SECONDS},
    )
