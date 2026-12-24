#!/usr/bin/env bash
set -euo pipefail
export COMPOSE_PROJECT_NAME="rag-verify-$(openssl rand -hex 6)"
export CONTROL_DIR="$COMPOSE_PROJECT_NAME-control" SECRETS_DIR="$COMPOSE_PROJECT_NAME-secrets" PORT="${TEST_PORT:-18081}"
unset RAG_PASSWORD
export PYTHONPATH=scripts
bash scripts/secrets.sh
uv run --locked --project apps/ingest models/manager.py bge-base qwen-0.5b
trap 'scripts/compose down --volumes' EXIT
scripts/compose up --no-build -d
bash scripts/ready.sh
uv run --locked --project apps/ingest tests/integration/live.py
(cd apps/rag-api/frontend && npm test)
uv run --locked --project apps/rag-api tests/integration/recovery.py
