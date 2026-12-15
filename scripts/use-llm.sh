#!/usr/bin/env bash
# Switch the LLM: scripts/use-llm.sh ollama|claude|openai|cloudflare [model]
source "$(dirname "$0")/env.sh"

provider="${1:-}"
model="${2:-}"
case "$provider" in
  ollama|claude|openai|cloudflare) ;;
  *) echo "usage: $0 ollama|claude|openai|cloudflare [model]" >&2; exit 1 ;;
esac
[[ "$model" =~ ^[A-Za-z0-9@._:/-]*$ ]] || { echo "invalid model name" >&2; exit 1; }

printf 'LLM_PROVIDER=%s\nLLM_MODEL=%s\n' "$provider" "$model" > k8s/overlays/local/llm.env
apply_secrets
kc apply -k k8s/overlays/local
kc rollout status deployment/backend --timeout=600s
