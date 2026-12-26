#!/usr/bin/env bash
# Verify the image names and build inputs used by task up without pulling images.
set -euo pipefail
compose=$(scripts/compose config --format json)
scripts/compose bake --print | jq -e --argjson compose "$compose" '
  .target as $plan |
  $compose.services as $services |
  $plan.runtime.tags == [$services.storage.image] and
  all($services | to_entries[] | select(.value.build != null);
    $plan[.key] as $target |
    $target.tags == [.value.image] and
    $target.dockerfile == .value.build.dockerfile and
    ($target.args // {}) == (.value.build.args // {}) and
    $target.contexts[$services.storage.image] == "target:runtime"
  )
' > /dev/null
