#!/usr/bin/env bash
set -euo pipefail
umask 077
dir=".local/${MONITORING_DIR:-monitoring}"
mkdir -p "$dir/prometheus" "$dir/grafana"
scripts/compose exec -T rag-api test -s /run/secrets/metrics || {
  echo "Start the updated app with task setup and task up first." >&2
  exit 1
}
scripts/compose --profile monitoring up -d --wait --wait-timeout 120 prometheus grafana
grafana=http://$(scripts/compose --profile monitoring port grafana 3000)
prometheus=http://$(scripts/compose --profile monitoring port prometheus 9090)
echo "Grafana $grafana (initial admin password in .local/${SECRETS_DIR:-secrets}/grafana)"
echo "Prometheus $prometheus"
for _ in {1..20}; do
  if curl --max-time 3 -fsS "$prometheus/api/v1/targets?state=active" | grep -q '"health":"up"'; then
    echo "Prometheus is collecting Local RAG metrics."
    exit 0
  fi
  sleep 2
done
echo "API scrape failed. Check $prometheus/targets and task monitoring:logs." >&2
exit 1
