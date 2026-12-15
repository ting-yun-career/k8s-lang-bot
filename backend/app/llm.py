"""LLM provider factory, selected by env vars."""

import os
import re
from functools import lru_cache

from langchain_core.language_models import BaseChatModel

TIMEOUT_SECONDS = 120  # ollama on CPU is slow

DEFAULT_MODELS = {
    "ollama": "gemma4:26b",
    "claude": "claude-opus-5-5",
    "openai": "gpt-6-luna",
    "cloudflare": "@cf/meta/llama-3.3-70b-instruct-fp8-fast",
}


class ConfigError(Exception):
    """Bad provider config. The message is safe to send to clients."""


def env(name: str, default: str = "") -> str:
    """Read an env var. Empty counts as unset."""
    return os.getenv(name, "").strip() or default


def require(name: str) -> str:
    value = env(name)
    if not value:
        raise ConfigError(f"{name} is not set")
    return value


def settings() -> tuple[str, str]:
    """Return (provider, model)."""
    provider = env("LLM_PROVIDER", "ollama")
    if provider not in DEFAULT_MODELS:
        raise ConfigError(
            f"Unknown LLM_PROVIDER '{provider}'. Use one of: {', '.join(DEFAULT_MODELS)}"
        )
    return provider, env("LLM_MODEL", DEFAULT_MODELS[provider])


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
    provider, model = settings()

    if provider == "ollama":
        from langchain_ollama import ChatOllama

        return ChatOllama(
            model=model,
            base_url=ollama_url(),
            client_kwargs={"timeout": TIMEOUT_SECONDS},
        )

    if provider == "claude":
        from langchain_anthropic import ChatAnthropic

        # Older models reject effort: send it to the default model only.
        kwargs = {}
        if model == DEFAULT_MODELS["claude"]:
            kwargs["output_config"] = {"effort": "low"}
        return ChatAnthropic(
            model=model,
            api_key=require("ANTHROPIC_API_KEY"),
            max_tokens=16000,
            timeout=TIMEOUT_SECONDS,
            max_retries=1,
            # Server retries a refused request on a fallback model.
            betas=["server-side-fallback-2026-07-01"],
            model_kwargs={"fallbacks": "default"},
            **kwargs,
        )

    from langchain_openai import ChatOpenAI

    if provider == "openai":
        return ChatOpenAI(
            model=model,
            api_key=require("OPENAI_API_KEY"),
            timeout=TIMEOUT_SECONDS,
            max_retries=1,
        )

    account_id = require("CLOUDFLARE_ACCOUNT_ID")
    return ChatOpenAI(
        model=model,
        api_key=require("CLOUDFLARE_API_TOKEN"),
        base_url=f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1",
        timeout=TIMEOUT_SECONDS,
        max_retries=1,
        # Workers AI defaults to 256 output tokens.
        extra_body={"max_tokens": 1024},
    )
