#!/usr/bin/env bash
set -euo pipefail
[[ "$TAG" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || exit 1
test "$(git rev-parse HEAD)" = "$(git rev-parse "$TAG^{commit}")"
grep -Fxq "version = \"${TAG#v}\"" .cz.toml
for service in rag-api ingest; do
  grep -Fxq "version=\"${TAG#v}\"" "apps/$service/pyproject.toml"
done

mkdir -p dist
name="local-rag-$TAG"
git archive --format=tar.gz --prefix="$name/" --output="dist/$name.tar.gz" HEAD
(cd dist && sha256sum "$name.tar.gz" > SHA256SUMS)
awk -v tag="$TAG" '
  /^## / { if (found) exit; found = ($2 == tag); next }
  found { print }
' CHANGELOG.md > dist/release-notes.md
test -s dist/release-notes.md
printf '\n### Container images\n\n' >> dist/release-notes.md
