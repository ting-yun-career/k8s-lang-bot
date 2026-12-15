# k8s-lang-bot

A **domain-agnostic** chatbot: one-page site, chat with history. No Kubernetes, no Docker. One Python process serves the API and the website.

```
browser ──> FastAPI (uvicorn) ─┬─ /api ──> LangGraph ──> LLM (Ollama by default)
                               │                    └──> SQLite file (history)
                               └─ /    ──> built React site (frontend/dist)
```

## Run

**Needs:** Python 3.12, Node 22.12+ (only to build the site once), an LLM (Ollama with `gemma4:26b` by default).

```bash
./run.sh
```

Open http://localhost:8080. The first run creates `backend/.venv`, copies `.env.example` to `.env`, and builds the site. Stop with Ctrl+C.

Chat history is saved in `data/chat.db`. Delete the file to erase all chats.

After changing the frontend, rebuild it: `cd frontend && npm run build`.
For live reload while editing, run `npm run dev` in `frontend/` (http://localhost:5173) next to `./run.sh`; it forwards `/api` to port 8080.

## Switch LLM

Edit `.env`, then restart `./run.sh`:

| Setting | Meaning |
|---|---|
| `LLM_PROVIDER` | `ollama` (default), `claude`, `openai`, `cloudflare` |
| `LLM_MODEL` | Empty = the provider's default (see `DEFAULT_MODELS` in `backend/app/llm.py`) |
| `OLLAMA_HOST` | Another Ollama server, e.g. `10.0.0.200:11434`. Empty = this computer |
| `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `CLOUDFLARE_*` | Keys for the cloud providers |

Cloud providers cost money.

## Adapt to a domain

| Change | File |
|---|---|
| Bot behaviour and facts | [backend/app/prompt.md](backend/app/prompt.md) |
| Page and chat text | [frontend/src/site.ts](frontend/src/site.ts) |
| Tab title and description | [frontend/index.html](frontend/index.html) |
| Chatbot flow | [backend/app/graph.py](backend/app/graph.py) |
