#!/usr/bin/env bash
# Build only the application services. No model weights or GPU are needed.
set -euo pipefail
docker build -t local-rag-runtime:1 -f apps/runtime.Dockerfile .
labels=()
if [[ -n "${GITHUB_REPOSITORY:-}" ]]; then
  labels+=(--label "org.opencontainers.image.source=$GITHUB_SERVER_URL/$GITHUB_REPOSITORY")
  labels+=(--label "org.opencontainers.image.revision=$(git rev-parse HEAD)")
fi
for service in rag-api ingest; do
  docker build "${labels[@]}" -t "local-rag-$service:ci" -f "apps/$service/Dockerfile" .
done
