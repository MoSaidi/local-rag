#!/usr/bin/env bash
set -euo pipefail
scripts/compose --profile monitoring config --quiet
image=$(scripts/compose --profile monitoring config --images prometheus)
promtool() {
  docker run --rm -i --entrypoint /bin/promtool "$image" "$@"
}
promtool check config --syntax-only /dev/stdin < monitoring/prometheus/prometheus.yml

# Validate each dashboard query as a recording rule after resolving Grafana variables.
jq -e '{
  groups: [{name: "dashboard", rules: [
    .panels[].targets[]?.expr
    | gsub("[$](model|embedding)"; ".*")
    | gsub("[$]__rate_interval"; "1m")
  ] | to_entries | map({record: ("panel_" + (.key | tostring)), expr: .value})}]
}' monitoring/grafana/dashboards/local-rag.json | promtool check rules /dev/stdin
