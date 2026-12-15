# k8s-lang-bot

A **domain-agnostic** chatbot baseline: one-page site, chat with history and RAG.

A local copy of a production-style setup. All tools are **free**.

## How it fits

```
browser ──> gateway ─┬─> frontend ×2
                     ├─/api─> backend ×2 ──> LangGraph ──> LLM (Ollama by default)
                     │                  └──> Postgres (history, RAG vectors)
                     ├─> Grafana  <── Prometheus (numbers), Loki <── Alloy (logs)
                     └─> Phoenix  <── traces from backend
```

## Run

**Needs:** Docker Desktop, kind, kubectl, Ollama with `qwen3:4b-instruct-2507-q4_K_M` and `nomic-embed-text`.

```bash
./scripts/deploy.sh   # first run, and after a code change
./scripts/test.sh     # check every part
./scripts/test.sh rag grafana   # check some parts
```

| Open | Address |
|---|---|
| Website | http://chatbot.localhost |
| Grafana (dashboard "Chatbot") | http://grafana.chatbot.localhost |
| Phoenix (traces) | http://phoenix.chatbot.localhost |

Open to **this computer only**. Grafana has **no login**.

**Phoenix login:** `admin@localhost` / `1234`. The login form is already filled in. Demo password, set by `deploy.sh`. Do not use it outside this computer.

**Stop:** `docker stop chatbot-control-plane chatbot-worker chatbot-worker2`
**Start:** `systemctl --user start docker-desktop`, then `docker start chatbot-control-plane chatbot-worker chatbot-worker2`
**Delete (erases chat history):** `kind delete cluster --name chatbot`

## Tools

| Tool | Job |
|---|---|
| **kind** | Local k8s cluster: 1 control plane, 2 workers |
| **Envoy Gateway** | Front door, routes by web address |
| **Kustomize** | k8s files: `k8s/base` + `k8s/overlays/local` |
| **Postgres + pgvector** | Chat history and RAG vectors |
| **LangGraph** | Chatbot flow: retrieve → llm |
| **Phoenix + OpenTelemetry** | Steps of each reply |
| **Prometheus + Grafana** | Metrics and dashboard |
| **Loki + Alloy** | Logs from all pods |
| **Tempo** | Traces for Grafana → Drilldown → Traces |
| **k9s** | k8s screen in the terminal: run `k9s` |
| **metrics-server** | CPU and memory numbers: `kubectl top pods`, k9s |

## Switch LLM

1. Put the key in `backend/.env` (not in git).
2. Run:

```bash
./scripts/use-llm.sh ollama
./scripts/use-llm.sh claude
./scripts/use-llm.sh openai
./scripts/use-llm.sh cloudflare
./scripts/use-llm.sh claude claude-sonnet-5-5   # pick a model
```

Cloud providers cost money. RAG always uses Ollama.

## Adapt to a domain

| Change | File |
|---|---|
| Bot behaviour | [backend/app/prompt.md](backend/app/prompt.md) |
| Facts for RAG (**sample data**) | [backend/app/knowledge.md](backend/app/knowledge.md) |
| Page and chat text | [frontend/src/site.ts](frontend/src/site.ts) |
| Tab title and description | [frontend/index.html](frontend/index.html) |
| Colours | top of [frontend/src/index.css](frontend/src/index.css) |

Then run `./scripts/deploy.sh`. If you change `knowledge.md`, update `t_rag` in [scripts/test.sh](scripts/test.sh).

## API

- `POST /api/chat` `{ "message": "Hi", "thread_id": "<uuid, optional>" }` → `{ "reply", "thread_id", "provider", "model" }`
- `GET /api/chat/{thread_id}` → the conversation

## Database

```bash
kubectl exec -it postgres-0 -- psql -U postgres -d chatbot
```

Passwords are generated into `k8s/overlays/local/db.env` (not in git).

## Dev without rebuilding

```bash
kubectl port-forward svc/postgres 5432   # keep open
cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
DATABASE_URL=postgresql://postgres:<password>@localhost:5432/chatbot \
  .venv/bin/uvicorn app.main:app --port 8080

cd frontend && npm install && npm run dev   # http://localhost:5173
```
