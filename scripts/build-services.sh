#!/usr/bin/env bash
# Build only the application services. No model weights or GPU are needed.
set -euo pipefail
docker build -t local-rag-runtime:1 -f apps/runtime.Dockerfile .
for service in rag-api ingest; do
  docker build -t "local-rag-$service:ci" -f "apps/$service/Dockerfile" .
done
