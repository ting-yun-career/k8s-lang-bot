# k8s-lang-bot

A minimal LangGraph chatbot. No web server, no frontend, no database: one graph, one terminal loop.

```
src/chat.py ──> src/graph.py: START ──> llm ──> END ──> Ollama
```

| File | Job |
|---|---|
| [graph.py](src/graph.py) | The LangGraph flow. Add nodes here |
| [llm.py](src/llm.py) | Creates the Ollama model from the settings in `.env` |
| [prompts/prompt.md](src/prompts/prompt.md) | System prompt: bot behaviour and facts |
| [chat.py](src/chat.py) | Terminal chat loop. History is kept in memory for the run |
| [tracing.py](src/tracing.py) | Optional: sends traces to Phoenix |

## Run

**Needs:** Python 3.12 and an LLM (Ollama with `gemma4:26b` by default).

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env
.venv/bin/python src/chat.py
```

Type a message and press Enter. Ctrl+D quits.

## Settings (`.env`)

| Setting | Meaning |
|---|---|
| `LLM_MODEL` | Ollama model. Empty = `gemma4:26b` (see `DEFAULT_MODEL` in `src/llm.py`) |
| `OLLAMA_HOST` | Another Ollama server, e.g. `10.0.0.200:11434`. Empty = this computer |
| `PHOENIX_ENDPOINT` | Where to send traces. Empty = no tracing |

## Traces (optional)

Phoenix shows each run as a tree: the LangGraph run, its `llm` node, and the model call with prompt, reply, token counts and timing. It has many libraries, so it gets its own environment:

```bash
python3 -m venv phoenix/.venv && phoenix/.venv/bin/pip install -r phoenix/requirements.txt
PHOENIX_WORKING_DIR=.phoenix-data phoenix/.venv/bin/phoenix serve   # http://localhost:6006
```

Leave it running, set `PHOENIX_ENDPOINT=http://localhost:6006/v1/traces` in `.env`, run `src/chat.py`, then open the `chatbot` project.
If Phoenix is not running, clear `PHOENIX_ENDPOINT`, or the exit shows connection errors.
