#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [[ -e .env.local ]]; then
  printf '%s\n' 'FAIL: refusing to replace an existing .env.local.' >&2
  exit 1
fi

export COMPOSE_PROJECT_NAME="qial-clean-checkout-smoke-$$"

synthetic_secret() {
  python3 -c 'import secrets; print(secrets.token_urlsafe(32))'
}

openai_api_key="$(synthetic_secret)"
neo4j_host="$(synthetic_secret)"
neo4j_username="$(synthetic_secret)"
neo4j_password="$(synthetic_secret)"
assistant_access_token="$(synthetic_secret)"

cleanup() {
  local exit_code=$?
  trap - EXIT
  if [[ -f .env.local ]]; then
    if ! make down; then
      printf '%s\n' 'FAIL: could not stop the synthetic smoke-test services.' >&2
      exit_code=1
    fi
    if ! docker compose --env-file .env.local -f compose.yaml down --rmi local; then
      printf '%s\n' 'FAIL: could not remove the synthetic smoke-test images.' >&2
      exit_code=1
    fi
    if ! rm -- .env.local; then
      printf '%s\n' 'FAIL: could not remove the temporary synthetic configuration.' >&2
      exit_code=1
    fi
  fi
  exit "$exit_code"
}
trap cleanup EXIT

cat > .env.local <<EOF
VITE_SUPABASE_URL=https://ci.invalid
VITE_SUPABASE_PUBLISHABLE_KEY=sb_publishable_ci
OPENAI_API_KEY=${openai_api_key}
OPENAI_MODEL=gpt-5.4-mini
NEO4J_URI=neo4j+s://${neo4j_host}.invalid
NEO4J_USERNAME=${neo4j_username}
NEO4J_PASSWORD=${neo4j_password}
QIAL_REQUIRE_ASSISTANT_ACCESS=true
QIAL_ASSISTANT_ACCESS_TOKEN=${assistant_access_token}
QIAL_ALLOWED_ORIGINS=http://127.0.0.1:18080
QIAL_FRONTEND_PORT=18080
QIAL_CHAT_REQUESTS_PER_MINUTE=5
QIAL_DAILY_CHAT_REQUEST_LIMIT=20
EOF
chmod 600 .env.local

make require-local-config
make up

ready=0
for ((attempt = 0; attempt < 36; attempt += 1)); do
  if curl --silent --show-error --fail --max-time 3 \
    http://127.0.0.1:18080/healthz >/dev/null; then
    ready=1
    break
  fi
  sleep 5
done
if [[ "$ready" -ne 1 ]]; then
  printf '%s\n' 'FAIL: synthetic Docker frontend did not become healthy.' >&2
  exit 1
fi

health="$(curl --silent --show-error --fail --max-time 5 \
  http://127.0.0.1:18080/api/health)"
python3 -c 'import json,sys; data=json.loads(sys.argv[1]); assert data["status"] == "ok"; assert data["assistant_access_required"] is True; assert data["assistant_access_configured"] is True; assert all(data["providers"].values())' "$health"

chat_status="$(curl --silent --show-error --max-time 5 \
  --output /dev/null --write-out '%{http_code}' \
  --request POST http://127.0.0.1:18080/api/research/chat \
  --header 'Content-Type: application/json' \
  --data '{"message":"CI smoke test; do not answer","history":[]}' )"
if [[ "$chat_status" != "401" ]]; then
  printf 'FAIL: unauthenticated assistant smoke request returned HTTP %s, expected 401.\n' "$chat_status" >&2
  exit 1
fi

make security-check
printf '%s\n' 'Clean-checkout Docker smoke test passed; synthetic chat was denied before provider access.'
