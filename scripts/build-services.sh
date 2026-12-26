#!/usr/bin/env bash
# Build only the application services. No model weights or GPU are needed.
set -euo pipefail
labels=()
if [[ -n "${GITHUB_REPOSITORY:-}" ]]; then
  labels+=(--set "ci-*.labels.org.opencontainers.image.source=$GITHUB_SERVER_URL/$GITHUB_REPOSITORY")
  labels+=(--set "ci-*.labels.org.opencontainers.image.revision=$(git rev-parse HEAD)")
fi
exec docker buildx bake -f docker-bake.hcl --load "${labels[@]}" ci "$@"
