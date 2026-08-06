#!/usr/bin/env bash
# Quick Azure connectivity + /ask smoke test. Run in Terminal (not sandboxed).
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

if [[ -x .venv_azure/bin/python ]]; then
  PY=.venv_azure/bin/python
elif [[ -x .venv/bin/python ]]; then
  PY=.venv/bin/python
else
  echo "No venv found. Create one first."
  exit 1
fi

unset HTTP_PROXY HTTPS_PROXY http_proxy https_proxy ALL_PROXY all_proxy || true
export NO_PROXY="*"
export PYTHONPATH="${ROOT_DIR}/backend"

echo "== Azure direct test =="
"$PY" - <<'PY'
import os
from pathlib import Path
from dotenv import load_dotenv
from openai import AzureOpenAI

load_dotenv(Path('.env'))
endpoint = os.environ['AZURE_OPENAI_ENDPOINT'].rstrip('/')
client = AzureOpenAI(
    api_key=os.environ['AZURE_OPENAI_API_KEY'],
    api_version=os.getenv('AZURE_OPENAI_API_VERSION', '2024-12-01-preview'),
    azure_endpoint=endpoint,
)
emb = client.embeddings.create(
    model=os.environ['AZURE_OPENAI_EMBEDDING_DEPLOYMENT'],
    input='hypertension lifestyle measures',
    dimensions=int(os.getenv('AZURE_OPENAI_EMBEDDING_DIMENSIONS', '1536')),
)
print('EMBED_OK dims=', len(emb.data[0].embedding))
kwargs = dict(
    model=os.environ['AZURE_OPENAI_CHAT_DEPLOYMENT'],
    messages=[{'role': 'user', 'content': 'Reply with exactly: OK'}],
    max_completion_tokens=1024,
)
try:
    chat = client.chat.completions.create(**kwargs, reasoning_effort='minimal')
except Exception:
    chat = client.chat.completions.create(**kwargs)
text = (chat.choices[0].message.content or '').strip()
print('CHAT_OK' if text else 'CHAT_EMPTY', repr(text), 'finish=', chat.choices[0].finish_reason)
PY

echo
echo "== If API is running on :8000, testing /health and /ask =="
if curl -fsS http://127.0.0.1:8000/health >/dev/null 2>&1; then
  curl -fsS http://127.0.0.1:8000/health | "$PY" -m json.tool
  curl -fsS http://127.0.0.1:8000/ask \
    -H 'Content-Type: application/json' \
    -d '{"question":"What are first-line lifestyle measures for adult hypertension?","mode":"clinical_staff","summarize":true}' \
    | "$PY" -m json.tool | head -n 80
else
  echo "API not running yet. Start with: bash scripts/start.sh"
fi
