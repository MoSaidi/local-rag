#!/usr/bin/env bash
set -eu
url=http://127.0.0.1:${PORT:-8080}
for _ in {1..120}; do
 if curl --max-time 4 -fs "$url/readyz" >/dev/null; then echo "Ready at $url"; exit 0; fi
 sleep 2
done
scripts/compose ps -a
echo "Readiness timed out. Inspect task logs." >&2
exit 1
