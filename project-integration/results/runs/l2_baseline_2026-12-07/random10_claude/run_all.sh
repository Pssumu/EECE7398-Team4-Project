#!/bin/bash
# Claude-mode L1+L2 delivery on the same 10 circuits as claude_l1l2_random10_2026-12-06, current code.
set -u
RUN="$(cd "$(dirname "$0")" && pwd)"
PROJ="$(cd "$RUN/../../../.." && pwd)"
PY="${PY:-$PROJ/../.venv/bin/python}"
one() {
  id="$1"; s=$(date +%s)
  (cd "$PROJ" && PYTHONHASHSEED=0 "$PY" scripts/delivery/deliver_schematic.py "$RUN/inputs/$id.sp" --out "$RUN/cases/$id" \
      --model --model-timeout 120 > "$RUN/logs/$id.log" 2>&1)
  echo "$id exit=$? seconds=$(( $(date +%s) - s ))" >> "$RUN/logs/_timing.txt"
}
export -f one; export RUN PROJ PY
date '+%Y-%m-%dT%H:%M:%S%z start' > "$RUN/logs/_timing.txt"
for f in "$RUN"/inputs/*.sp; do basename "$f" .sp; done | xargs -P 3 -I{} bash -c 'one "$@"' _ {}
date '+%Y-%m-%dT%H:%M:%S%z end' >> "$RUN/logs/_timing.txt"
