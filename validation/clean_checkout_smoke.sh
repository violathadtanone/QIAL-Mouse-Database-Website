#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

unset \
  VITE_SUPABASE_URL \
  VITE_SUPABASE_PUBLISHABLE_KEY \
  OPENAI_API_KEY \
  OPENAI_MODEL \
  NEO4J_URI \
  NEO4J_USERNAME \
  NEO4J_PASSWORD \
  NEO4J_DATABASE \
  QIAL_REQUIRE_ASSISTANT_ACCESS \
  QIAL_ASSISTANT_ACCESS_TOKEN \
  QIAL_ALLOWED_ORIGINS \
  QIAL_FRONTEND_PORT \
  QIAL_CHAT_REQUESTS_PER_MINUTE \
  QIAL_DAILY_CHAT_REQUEST_LIMIT

if ! command -v docker >/dev/null || ! docker info >/dev/null 2>&1; then
  printf '%s\n' 'FAIL: a working Docker Engine and Compose plugin are required.' >&2
  exit 1
fi
if ! command -v npm >/dev/null || [[ ! -x frontend/node_modules/.bin/playwright ]]; then
  printf '%s\n' 'FAIL: install frontend dependencies with npm ci --prefix frontend first.' >&2
  exit 1
fi

TEMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/qial-clean-checkout-smoke.XXXXXX")"
ENV_FILE="$TEMP_DIR/.env.synthetic"
PROJECT="qial-clean-smoke-$(python3 -c 'import secrets; print(secrets.token_hex(8))')"
FRONTEND_PORT="$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1]); s.close()')"
PAGES_PORT="$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1]); s.close()')"
while [[ "$PAGES_PORT" == "$FRONTEND_PORT" ]]; do
  PAGES_PORT="$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1]); s.close()')"
done
PAGES_SERVER_PID=""
COMPOSE=(
  docker compose
  --project-name "$PROJECT"
  --env-file "$ENV_FILE"
  --file "$ROOT/compose.yaml"
)

synthetic_secret() {
  python3 -c 'import secrets; print(secrets.token_urlsafe(32))'
}

cleanup() {
  local exit_code=$?
  trap - EXIT INT TERM
  if [[ -n "$PAGES_SERVER_PID" ]] && kill -0 "$PAGES_SERVER_PID" 2>/dev/null; then
    if ! kill "$PAGES_SERVER_PID"; then
      printf '%s\n' 'FAIL: could not stop the temporary Pages preview server.' >&2
      exit_code=1
    fi
    wait "$PAGES_SERVER_PID" 2>/dev/null || true
  fi
  if [[ -f "$ENV_FILE" ]] && ! "${COMPOSE[@]}" down --volumes --rmi local --remove-orphans; then
    printf '%s\n' 'FAIL: could not remove the isolated synthetic Compose project.' >&2
    exit_code=1
  fi
  if [[ -d "$TEMP_DIR" ]] && ! rm -rf -- "$TEMP_DIR"; then
    printf '%s\n' 'FAIL: could not remove the isolated smoke-test temporary directory.' >&2
    exit_code=1
  fi
  exit "$exit_code"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

openai_api_key="$(synthetic_secret)"
neo4j_username="$(synthetic_secret)"
neo4j_password="$(synthetic_secret)"

cat > "$ENV_FILE" <<EOF
VITE_SUPABASE_URL=https://ci.invalid
VITE_SUPABASE_PUBLISHABLE_KEY=sb_publishable_ci
OPENAI_API_KEY=${openai_api_key}
OPENAI_MODEL=gpt-5.4-mini
NEO4J_URI=neo4j+s://synthetic.example.invalid
NEO4J_USERNAME=${neo4j_username}
NEO4J_PASSWORD=${neo4j_password}
QIAL_ALLOWED_ORIGINS=http://127.0.0.1:${FRONTEND_PORT}
QIAL_FRONTEND_PORT=${FRONTEND_PORT}
QIAL_CHAT_REQUESTS_PER_MINUTE=5
QIAL_DAILY_CHAT_REQUEST_LIMIT=20
EOF
chmod 600 "$ENV_FILE"

"${COMPOSE[@]}" up --detach --build frontend backend

ready=0
for ((attempt = 0; attempt < 36; attempt += 1)); do
  if curl --silent --fail --max-time 3 \
    "http://127.0.0.1:${FRONTEND_PORT}/healthz" >/dev/null; then
    ready=1
    break
  fi
  sleep 5
done
if [[ "$ready" -ne 1 ]]; then
  printf '%s\n' 'FAIL: isolated synthetic Docker frontend did not become healthy.' >&2
  exit 1
fi

wait_for_healthy_container() {
  local service="$1"
  local container_id health
  container_id="$("${COMPOSE[@]}" ps --quiet "$service")"
  if [[ -z "$container_id" ]]; then
    printf "FAIL: Compose did not create the %s container.\n" "$service" >&2
    exit 1
  fi
  for ((attempt = 0; attempt < 30; attempt += 1)); do
    health="$(docker inspect --format '{{.State.Status}} {{.State.Health.Status}}' "$container_id")"
    if [[ "$health" == "running healthy" ]]; then
      return
    fi
    if [[ "$health" != running* ]]; then
      break
    fi
    sleep 2
  done
  if [[ "$health" != "running healthy" ]]; then
    printf "FAIL: %s container is not running and healthy (%s).\n" "$service" "$health" >&2
    exit 1
  fi
}

wait_for_healthy_container backend
wait_for_healthy_container frontend

"${COMPOSE[@]}" exec --no-TTY backend python -c \
  'import backend.app.main; import qial_pipeline.graph_ingest'
"${COMPOSE[@]}" exec --no-TTY frontend sh -ec \
  'test -s /etc/nginx/conf.d/default.conf && test -s /usr/share/nginx/html/index.html && test -n "$(find /usr/share/nginx/html/assets -type f -print -quit)"'

QIAL_PREVIEW_URL="http://127.0.0.1:${FRONTEND_PORT}" \
  QIAL_TEST_OUTPUT_DIR="$TEMP_DIR/container-playwright" \
  npm --prefix frontend run test:container

health="$(curl --silent --show-error --fail --max-time 5 \
  "http://127.0.0.1:${FRONTEND_PORT}/api/health")"
printf '%s' "$health" | python3 -m validation.health_response

chat_response="$TEMP_DIR/public-chat.json"
chat_status="$(curl --silent --show-error --max-time 5 \
  --output "$chat_response" --write-out '%{http_code}' \
  --request POST "http://127.0.0.1:${FRONTEND_PORT}/api/research/chat" \
  --header 'Content-Type: application/json' \
  --data '{"message":"What is the current exchange rate between USD and EUR?","history":[]}' )"
if [[ "$chat_status" != "200" ]]; then
  printf 'FAIL: public synthetic assistant request returned HTTP %s, expected 200.\n' "$chat_status" >&2
  exit 1
fi
python3 - "$chat_response" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as response_file:
    payload = json.load(response_file)
expected = (
    "I am the QIAL AI Research Assistant. I can help you explore QIAL research data, "
    "biomedical imaging, and associated scientific records."
)
if payload.get("answer") != expected:
    raise SystemExit("FAIL: public Assistant returned an unexpected scope response.")
PY

make security-check
"${COMPOSE[@]}" down --volumes --rmi local --remove-orphans
rm "$ENV_FILE"

PAGES_SOURCE="$TEMP_DIR/pages-source"
PAGES_BUILD="$TEMP_DIR/pages-build"
PAGES_WEBROOT="$TEMP_DIR/pages-webroot"
mkdir -p "$PAGES_SOURCE" "$PAGES_BUILD" "$PAGES_WEBROOT"
python3 -c '
import shutil, sys
shutil.copytree(
    sys.argv[1],
    sys.argv[2],
    ignore=shutil.ignore_patterns(
        "node_modules", "dist", "coverage", "test-results",
        "playwright-report", ".env", ".env.*", ".DS_Store",
    ),
)
' "$ROOT/frontend" "$PAGES_SOURCE/frontend"
ln -s "$ROOT/frontend/node_modules" "$PAGES_SOURCE/frontend/node_modules"

QIAL_GITHUB_PAGES=true \
  VITE_API_BASE_URL= \
  VITE_SUPABASE_URL=https://ci.invalid \
  VITE_SUPABASE_PUBLISHABLE_KEY=sb_publishable_ci \
  npm --prefix "$PAGES_SOURCE/frontend" run build -- --outDir "$PAGES_BUILD" --emptyOutDir
if ! grep -q '/QIAL-Mouse-Database-Website/' "$PAGES_BUILD/index.html"; then
  printf '%s\n' 'FAIL: frontend-only build is missing the GitHub Pages repository base path.' >&2
  exit 1
fi
if grep -R -E 'OPENAI_API_KEY|NEO4J_PASSWORD|QIAL_ASSISTANT_ACCESS_TOKEN' "$PAGES_BUILD"; then
  printf '%s\n' 'FAIL: private provider configuration appeared in the Pages asset build.' >&2
  exit 1
fi

PAGES_APP="$PAGES_WEBROOT/QIAL-Mouse-Database-Website"
mkdir -p "$PAGES_APP"
cp -R "$PAGES_BUILD/." "$PAGES_APP/"
python3 -m http.server "$PAGES_PORT" \
  --bind 127.0.0.1 \
  --directory "$PAGES_WEBROOT" \
  >"$TEMP_DIR/pages-preview.log" 2>&1 &
PAGES_SERVER_PID=$!

pages_url="http://127.0.0.1:${PAGES_PORT}/QIAL-Mouse-Database-Website/"
pages_ready=0
for ((attempt = 0; attempt < 20; attempt += 1)); do
  if curl --silent --fail --max-time 2 "$pages_url" >/dev/null; then
    pages_ready=1
    break
  fi
  sleep 1
done
if [[ "$pages_ready" -ne 1 ]]; then
  printf '%s\n' 'FAIL: isolated GitHub Pages preview did not become healthy.' >&2
  exit 1
fi

QIAL_PAGES_PREVIEW_URL="$pages_url" \
  QIAL_TEST_OUTPUT_DIR="$TEMP_DIR/pages-playwright" \
  npm --prefix frontend run test:pages

printf '%s\n' 'Isolated clean-checkout smoke passed: Docker services and proxies are healthy, synthetic chat is denied, and frontend-only Pages assets load without backend requests.'
