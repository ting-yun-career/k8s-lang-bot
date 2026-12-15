# Shared by the other scripts.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
export PATH="$HOME/.local/bin:$PATH"
CLUSTER=chatbot
GATEWAY_VERSION=v1.10.1
DB_ENV=k8s/overlays/local/db.env # generated passwords, not in git
kc() { kubectl --context "kind-$CLUSTER" -n chatbot "$@"; }

# Add a generated value to db.env, once.
ensure() { grep -q "^$1=" "$DB_ENV" || echo "$1=$2" >>"$DB_ENV"; }

apply_secrets() {
  (umask 077; touch "$DB_ENV")
  ensure POSTGRES_PASSWORD "$(openssl rand -hex 16)"
  local pw
  pw=$(sed -n 's/^POSTGRES_PASSWORD=//p' "$DB_ENV")
  ensure DATABASE_URL "postgresql://postgres:$pw@postgres:5432/chatbot"
  ensure PHOENIX_SQL_DATABASE_URL "postgresql://postgres:$pw@postgres:5432/phoenix"
  ensure GRAFANA_PASSWORD "$(openssl rand -hex 12)"
  ensure PHOENIX_SECRET "$(openssl rand -hex 32)"
  ensure PHOENIX_ADMIN_SECRET "$(openssl rand -hex 32)"
  [ -f backend/.env ] || cp backend/.env.example backend/.env
  kc create secret generic db-credentials --from-env-file="$DB_ENV" --dry-run=client -o yaml | kc apply -f -
  # Only API keys go in this secret. The provider and model come from llm.env.
  kc create secret generic llm-keys \
    --from-env-file=<(grep -E '^(ANTHROPIC|OPENAI|CLOUDFLARE)_[A-Z_]+=' backend/.env || true) \
    --dry-run=client -o yaml | kc apply -f -
}

wait_rollout() {
  local w
  for w in statefulset/postgres statefulset/loki statefulset/tempo daemonset/alloy deployment/{backend,frontend,phoenix,prometheus,grafana}; do
    kc rollout status "$w" --timeout=600s
  done
}

# Demo login for Phoenix: admin@localhost / 1234. Phoenix has no setting for a
# ready-to-use password, so write its hash to the database.
set_phoenix_password() {
  local salt hash
  read -r salt hash < <(kc exec deploy/phoenix -- python -c '
import secrets
from phoenix.auth import compute_password_hash
from pydantic import SecretStr
salt = secrets.token_bytes(32)
print(salt.hex(), compute_password_hash(password=SecretStr("1234"), salt=salt).hex())')
  kc exec postgres-0 -- psql -U postgres -d phoenix -v ON_ERROR_STOP=1 -qc \
    "UPDATE users SET password_salt = decode('$salt', 'hex'), password_hash = decode('$hash', 'hex'), reset_password = false WHERE email = 'admin@localhost'"
}
