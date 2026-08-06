#!/usr/bin/env bash
# Starts FastAPI + Streamlit for local Docker and Render.
# Local: use a filled .env. Render: set AZURE_OPENAI_* in the dashboard.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

# Prefer the Azure-ready venv if present (local only; Docker image has system Python)
if [[ -x "${ROOT_DIR}/.venv_azure/bin/python" ]]; then
  # shellcheck disable=SC1091
  source "${ROOT_DIR}/.venv_azure/bin/activate"
elif [[ -x "${ROOT_DIR}/.venv/bin/python" ]]; then
  # shellcheck disable=SC1091
  source "${ROOT_DIR}/.venv/bin/activate"
fi

# Corporate/local proxies often break Azure OpenAI calls
unset HTTP_PROXY HTTPS_PROXY http_proxy https_proxy ALL_PROXY all_proxy || true
export NO_PROXY="*"
export no_proxy="*"

export PYTHONPATH="${ROOT_DIR}/backend:${PYTHONPATH:-}"
# Same-container API (Docker / Render). Override only if you split services.
export FRONTEND_API_URL="${FRONTEND_API_URL:-http://127.0.0.1:8000}"
export ANONYMIZED_TELEMETRY="${ANONYMIZED_TELEMETRY:-False}"
export DATA_DIR="${DATA_DIR:-${ROOT_DIR}/data}"
export CHROMA_PERSIST_DIR="${CHROMA_PERSIST_DIR:-${ROOT_DIR}/chroma_db}"
export LOGS_DIR="${LOGS_DIR:-${ROOT_DIR}/logs}"
# Keep Render free-tier memory steadier during Chroma indexing
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-1}"
export OPENBLAS_NUM_THREADS="${OPENBLAS_NUM_THREADS:-1}"
export MKL_NUM_THREADS="${MKL_NUM_THREADS:-1}"
export TOKENIZERS_PARALLELISM="${TOKENIZERS_PARALLELISM:-false}"
export STREAMLIT_SERVER_HEADLESS="${STREAMLIT_SERVER_HEADLESS:-true}"
export STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

mkdir -p "${CHROMA_PERSIST_DIR}" "${LOGS_DIR}"
# Streamlit reads config from ~/.streamlit or $STREAMLIT_CONFIG_DIR; also support repo copy
if [[ -f "${ROOT_DIR}/frontend/.streamlit/config.toml" ]]; then
  mkdir -p "${HOME}/.streamlit" "${ROOT_DIR}/.streamlit"
  cp -f "${ROOT_DIR}/frontend/.streamlit/config.toml" "${HOME}/.streamlit/config.toml"
  cp -f "${ROOT_DIR}/frontend/.streamlit/config.toml" "${ROOT_DIR}/.streamlit/config.toml"
fi

API_PORT="${API_PORT:-8000}"
# Render injects PORT for the public web process; locally default Streamlit 8501
UI_PORT="${PORT:-${UI_PORT:-8501}}"

has_azure_env() {
  [[ -n "${AZURE_OPENAI_ENDPOINT:-}" && -n "${AZURE_OPENAI_API_KEY:-}" ]]
}

if [[ -f "${ROOT_DIR}/.env" ]]; then
  if grep -qE 'your_azure_openai_key_here|your_whisper_resource_key_here|PASTE_REGENERATED' "${ROOT_DIR}/.env"; then
    echo "Replace placeholder Azure keys in .env before starting."
    exit 1
  fi
elif ! has_azure_env; then
  echo "Missing Azure config."
  echo "Local: copy .env.example to .env and fill keys."
  echo "Render: set AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_API_KEY (and Whisper vars) in Environment."
  exit 1
fi

# Soft check — placeholders must not be used when vars come from the environment
if [[ "${AZURE_OPENAI_API_KEY:-}" == your_* ]] || [[ "${AZURE_OPENAI_API_KEY:-}" == PASTE_* ]]; then
  echo "AZURE_OPENAI_API_KEY still looks like a placeholder. Use a real Azure key."
  exit 1
fi

echo "Starting MediGuide API on :${API_PORT} (Azure OpenAI)"
uvicorn app.main:app --host 0.0.0.0 --port "${API_PORT}" &
API_PID=$!

cleanup() {
  kill "${API_PID}" 2>/dev/null || true
}
trap cleanup EXIT

# Wait until the API process accepts connections. Indexing continues in the
# background; endpoints return 503 until the knowledge base is ready.
# Starting Streamlit early keeps Render's public health check green.
echo "Waiting for API to accept connections (indexing may continue in background)..."
API_UP=0
for i in $(seq 1 120); do
  if curl -fsS "http://127.0.0.1:${API_PORT}/health" >/dev/null 2>&1; then
    STATUS="$(curl -fsS "http://127.0.0.1:${API_PORT}/health" | python -c 'import sys,json; print(json.load(sys.stdin).get("status",""))' 2>/dev/null || true)"
    echo "API is responding (status=${STATUS:-unknown}). Knowledge base may still be indexing."
    API_UP=1
    break
  fi
  if ! kill -0 "${API_PID}" 2>/dev/null; then
    echo "API process exited early. Check Azure env vars and logs above."
    exit 1
  fi
  sleep 1
done

if [[ "${API_UP}" -ne 1 ]]; then
  echo "API failed to accept connections in time. Check terminal / Render logs."
  exit 1
fi

echo "Starting Streamlit UI on :${UI_PORT}"
echo "Open http://127.0.0.1:${UI_PORT} (on Render, use the public https URL)"
streamlit run frontend/app.py \
  --server.port "${UI_PORT}" \
  --server.address 0.0.0.0 \
  --server.headless true \
  --server.enableCORS false \
  --server.enableXsrfProtection false \
  --browser.gatherUsageStats false
