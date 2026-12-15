#!/usr/bin/env bash
# Smoke tests, one per dependency. All: scripts/test.sh   Some: scripts/test.sh rag grafana
source "$(dirname "$0")/env.sh"
set +e

SITE=http://chatbot.localhost
failed=0
json() { python3 -I -c "import json,sys; d=json.load(sys.stdin); sys.exit(0 if ($1) else 1)"; }
get() { curl -fsS -m 30 "$@"; }
chat() { # message thread_id
  curl -fsS -m 180 "$SITE/api/chat" -H 'content-type: application/json' \
    -d "{\"message\":\"$1\",\"thread_id\":\"$2\"}"
}
uuid() { cat /proc/sys/kernel/random/uuid; }
proxy() { kc get --raw "/api/v1/namespaces/chatbot/services/$1/proxy$2"; }
inpod() { kc exec deploy/backend -c backend -- python -c "$1"; }
skip() { echo "  $1"; return 2; }

t_tools() {
  docker info >/dev/null && kind version && kubectl version --client && k9s version --short &&
    node -v && python3 --version && ollama --version
}
t_ollama_models() {
  local list; list=$(ollama list)
  grep -q '^qwen3:4b-instruct' <<<"$list" && grep -q '^nomic-embed-text' <<<"$list" &&
    get http://127.0.0.1:11434/api/embed -d '{"model":"nomic-embed-text","input":"hi"}' |
    json 'len(d["embeddings"][0]) == 768'
}
t_cluster() {
  [ "$(kc get nodes --no-headers | grep -cw Ready)" = 3 ] &&
    kc wait pod --all --for=condition=Ready --timeout=60s &&
    [ "$(kc get pods -l app=backend -o jsonpath='{.items[*].spec.nodeName}' | tr ' ' '\n' | sort -u | wc -l)" -ge 2 ]
}
t_ollama_from_pods() {
  local pod
  for pod in $(kc get pods -l app=backend -o name); do
    kc exec "$pod" -c backend -- python -c \
      "import urllib.request as u; u.urlopen('http://host.docker.internal:11434/api/version', timeout=10)" || return 1
  done
}
t_gateway() {
  local host
  for host in chatbot grafana.chatbot phoenix.chatbot; do
    curl -fsSL -m 30 -o /dev/null "http://$host.localhost/" || { echo "  no answer: $host"; return 1; }
  done
  get "$SITE/api/healthz" && ! curl -s -m 3 localhost:8080 >/dev/null
}
t_postgres() {
  local sql="SELECT (SELECT count(*) FROM pg_extension WHERE extname='vector'), to_regclass('checkpoints'), (SELECT count(*) FROM documents) > 0"
  [ "$(kc exec postgres-0 -- psql -U postgres -d chatbot -tAc "$sql")" = "1|checkpoints|t" ]
}
t_backend_libraries() {
  inpod "
import fastapi, uvicorn, langgraph.graph, langchain_core, psycopg, psycopg_pool
import langchain_anthropic, langchain_openai, langchain_ollama, anthropic, openai, ollama
import langgraph.checkpoint.postgres.aio, opentelemetry.sdk, openinference.instrumentation.langchain
import opentelemetry.exporter.otlp.proto.http.trace_exporter, prometheus_fastapi_instrumentator"
}
t_history() {
  local id; id=$(uuid)
  chat 'My name is Sam.' "$id" >/dev/null && chat 'What is my name?' "$id" >/dev/null &&
    get "$SITE/api/chat/$id" | json '[m["role"] for m in d["messages"]] == ["user","assistant"]*2'
}
t_rag() {
  inpod "
import asyncio
from app.db import create_pool
from app.rag import retrieve
async def main():
    async with create_pool() as pool:
        rows = await retrieve(pool, 'Where are my conversations stored?', 1)
        assert rows[0]['title'] == 'Privacy', rows
asyncio.run(main())"
}
t_phoenix() {
  chat 'Hi' "$(uuid)" >/dev/null || return 1
  sleep 8
  local key
  key=$(sed -n 's/^PHOENIX_ADMIN_SECRET=//p' "$DB_ENV")
  # The key goes through stdin, so it does not show in the process list.
  get -H @- "http://phoenix.chatbot.localhost/v1/projects/default/spans?limit=1" \
    <<<"authorization: Bearer $key" | json 'len(d["data"]) > 0'
}
# Prometheus scrapes every 15s, so right after a rollout it lags: retry for a minute.
t_prometheus() {
  local i
  for i in $(seq 12); do prometheus_ok && return; sleep 5; done
  return 1
}
prometheus_ok() {
  proxy prometheus:9090 '/api/v1/query?query=count(count+by+(pod)(up%7Bjob%3D%22backend%22%7D%3D%3D1))' |
    json 'd["data"]["result"][0]["value"][1] == "2"' &&
    proxy prometheus:9090 '/api/v1/query?query=count(container_memory_working_set_bytes%7Bnamespace%3D%22chatbot%22%7D)' |
    json 'len(d["data"]["result"]) == 1'
}
# A new metrics-server needs about 30s before it has numbers.
t_metrics_server() {
  local i
  for i in $(seq 12); do
    [ "$(kubectl --context "kind-$CLUSTER" top nodes --no-headers | grep -c %)" = 3 ] && return
    sleep 5
  done
  return 1
}
# Tempo takes some seconds to make a new trace searchable: retry for a minute.
t_tempo() {
  local i
  chat 'Hi' "$(uuid)" >/dev/null || return 1
  for i in $(seq 12); do tempo_ok && return; sleep 5; done
  return 1
}
tempo_ok() {
  # The second query is the kind Grafana's Traces page draws its charts with.
  proxy tempo:3200 '/api/search?q=%7Bresource.service.name%3D%22backend%22%7D&limit=1' |
    json 'len(d["traces"]) > 0' &&
    proxy tempo:3200 '/api/metrics/query_range?q=%7B%7D%7Crate()&since=5m&step=30s' |
    json 'any(p.get("value") for s in d["series"] for p in s["samples"])'
}
t_grafana() {
  local g=http://grafana.chatbot.localhost
  get "$g/api/health" | json 'd["database"] == "ok"' &&
    get "$g/api/datasources/uid/prometheus/health" | json 'd["status"] == "OK"' &&
    get "$g/api/datasources/uid/loki/health" | json 'd["status"] == "OK"' &&
    get "$g/api/datasources/uid/tempo/health" | json 'd["status"] == "OK"' &&
    get "$g/api/dashboards/uid/chatbot" >/dev/null
}
t_loki_alloy() {
  [ "$(kc get daemonset alloy -o jsonpath='{.status.numberReady}')" = 3 ] &&
    proxy loki:3100 '/loki/api/v1/query_range?query=%7Bapp%3D%22backend%22%7D&since=5m&limit=1' |
    json 'len(d["data"]["result"]) > 0'
}
t_frontend_build() {
  [ -d frontend/node_modules ] || npm --prefix frontend ci
  npm --prefix frontend run lint && npm --prefix frontend run build
}
t_browser_chat() {
  command -v google-chrome >/dev/null || { skip "Google Chrome not installed"; return 2; }
  [ -d scripts/e2e/node_modules ] || npm --prefix scripts/e2e ci
  node scripts/e2e/chat.mjs
}
t_cloud_llm() {
  local key found=0
  for key in ANTHROPIC_API_KEY OPENAI_API_KEY CLOUDFLARE_API_TOKEN; do
    grep -q "^$key=." backend/.env && found=1
  done
  [ $found = 0 ] && { skip "no cloud keys in backend/.env"; return 2; }
  skip "keys found: switch with scripts/use-llm.sh and send a chat (costs money)"
}
t_rollout() {
  local models=(qwen3:1.7b qwen3:4b-instruct-2507-q4_K_M) saved log stop pid bad
  grep -q '^LLM_PROVIDER=ollama$' k8s/overlays/local/llm.env || { skip "provider is not ollama"; return 2; }
  ollama list | grep -q '^qwen3:1.7b ' || { skip "needs model qwen3:1.7b"; return 2; }
  saved=$(cat k8s/overlays/local/llm.env); log=$(mktemp); stop=$(mktemp -u)
  ( while [ ! -e "$stop" ]; do
      curl -s -m 180 -o /dev/null -w '%{http_code}\n' "$SITE/api/chat" \
        -H 'content-type: application/json' -d '{"message":"Hi"}' >>"$log"
    done ) & pid=$!
  ./scripts/use-llm.sh ollama "${models[0]}" >/dev/null
  printf '%s\n' "$saved" > k8s/overlays/local/llm.env
  kc apply -k k8s/overlays/local >/dev/null && kc rollout status deployment/backend --timeout=600s >/dev/null
  touch "$stop"; wait $pid
  bad=$(grep -vc '^200$' "$log")
  echo "  $(wc -l <"$log") requests during two rollouts, $bad failed"
  rm -f "$log" "$stop"
  [ "$bad" = 0 ]
}

all="tools ollama_models cluster ollama_from_pods gateway postgres backend_libraries history rag
     phoenix tempo prometheus metrics_server grafana loki_alloy frontend_build browser_chat cloud_llm rollout"
for name in ${@:-$all}; do
  out=$("t_$name" 2>&1); code=$?
  case $code in
    0) echo "PASS $name"; grep '^  ' <<<"$out" ;;
    2) echo "SKIP $name"; grep '^  ' <<<"$out" ;;
    *) echo "FAIL $name"; tail -8 <<<"$out" | sed 's/^/  /'; failed=1 ;;
  esac
done
exit $failed
