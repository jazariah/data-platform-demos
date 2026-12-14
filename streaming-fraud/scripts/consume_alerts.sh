#!/usr/bin/env bash
# Tail the fnol.alerts Kafka topic — this is the "wow" surface for the demo.
# Alerts print as they arrive, pretty-formatted through jq.
#
# Run in its own terminal alongside up.sh + fnol_producer.py.

set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "==> Tailing fnol.alerts (Ctrl-C to stop)"
echo ""

docker exec -i sf-kafka /opt/kafka/bin/kafka-console-consumer.sh \
  --bootstrap-server localhost:9094 \
  --topic fnol.alerts \
  --from-beginning \
  --property print.key=true \
  --property print.value=true \
  --property key.separator=" | " \
  2>/dev/null | while IFS= read -r line; do
    # split key | value on the FIRST " | " occurrence
    key="${line%% | *}"
    val="${line#* | }"
    ts="$(date '+%H:%M:%S')"
    if command -v jq >/dev/null 2>&1; then
      pretty=$(printf '%s' "$val" | jq -r '
        "worker=\(.worker_id) (\(.worker_name))  " +
        "employers=[\(.employer_ids)]  " +
        "injuries=[\(.injury_types)]  " +
        "reason=\(.alert_reason)"
      ' 2>/dev/null || printf '%s' "$val")
    else
      pretty="$val"
    fi
    printf '\033[1;31m[%s] 🚨 ALERT\033[0m  %s\n' "$ts" "$pretty"
  done
