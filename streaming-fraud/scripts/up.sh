#!/usr/bin/env bash
# Bring the streaming-fraud demo stack up from cold.
#
# Steps:
#   1. Ensure Flink connector jars are downloaded to ../flink/lib/
#      (Kafka connector + Iceberg-Flink runtime + Hadoop libs)
#   2. docker compose up -d
#   3. Wait for Kafka + Flink JM + SQL Gateway to be ready
#   4. Submit the Flink SQL job by running the *.sql files through
#      sql-client.sh inside the SQL Gateway container (handles STATEMENT SET
#      and multi-statement scripts natively — no REST-payload splitting).
#   5. Print "READY" plus the follow-on commands.
#
# Idempotent: safe to re-run.

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
COMPOSE_FILE="$ROOT/compose/docker-compose.yml"
LIB_DIR="$ROOT/flink/lib"

# -----------------------------------------------------------------------------
# 1. Connector jars — downloaded once, cached in ../flink/lib/
# -----------------------------------------------------------------------------
mkdir -p "$LIB_DIR"

KAFKA_JAR="flink-sql-connector-kafka-3.2.0-1.19.jar"
KAFKA_URL="https://repo1.maven.org/maven2/org/apache/flink/flink-sql-connector-kafka/3.2.0-1.19/${KAFKA_JAR}"

ICEBERG_JAR="iceberg-flink-runtime-1.19-1.6.1.jar"
ICEBERG_URL="https://repo1.maven.org/maven2/org/apache/iceberg/iceberg-flink-runtime-1.19/1.6.1/${ICEBERG_JAR}"

HADOOP_JAR="flink-shaded-hadoop-2-uber-2.8.3-10.0.jar"
HADOOP_URL="https://repo1.maven.org/maven2/org/apache/flink/flink-shaded-hadoop-2-uber/2.8.3-10.0/${HADOOP_JAR}"

download_if_missing() {
  local url="$1" dest="$2"
  if [[ -f "$dest" ]]; then
    echo "  · cached: $(basename "$dest")"
    return
  fi
  echo "  ↓ $(basename "$dest")"
  curl -fsSL "$url" -o "$dest.part"
  mv "$dest.part" "$dest"
}

echo "==> Ensuring Flink connector jars are present in flink/lib/"
download_if_missing "$KAFKA_URL"   "$LIB_DIR/$KAFKA_JAR"
download_if_missing "$ICEBERG_URL" "$LIB_DIR/$ICEBERG_JAR"
download_if_missing "$HADOOP_URL"  "$LIB_DIR/$HADOOP_JAR"

# -----------------------------------------------------------------------------
# 2. Bring up the stack
# -----------------------------------------------------------------------------
echo "==> docker compose up -d"
docker compose -f "$COMPOSE_FILE" up -d

# -----------------------------------------------------------------------------
# 3. Wait for readiness
# -----------------------------------------------------------------------------
wait_for() {
  local name="$1" cmd="$2" tries="${3:-40}"
  echo -n "    waiting for $name "
  for _ in $(seq 1 "$tries"); do
    if eval "$cmd" >/dev/null 2>&1; then
      echo "OK"
      return 0
    fi
    echo -n "."
    sleep 2
  done
  echo " TIMEOUT"
  return 1
}

echo "==> Waiting for services"
wait_for "kafka"        "docker exec sf-kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9094 --list"
wait_for "flink-jm"     "curl -fsS http://localhost:8081/overview"

# -----------------------------------------------------------------------------
# 4. Submit the Flink SQL job via sql-client.sh inside the SQL Gateway container
#    Concatenate the three .sql files into one so STATEMENT SETs stay atomic.
# -----------------------------------------------------------------------------
echo "==> Submitting Flink SQL job (via sql-client.sh in sf-flink-sql)"

# The SQL Gateway container has all SQL files bind-mounted at /opt/flink/sql/.
# Concatenate them into a single script inside the container and execute.
docker exec sf-flink-sql bash -c '
  set -e
  cat /opt/flink/sql/01_sources.sql \
      /opt/flink/sql/02_sinks.sql   \
      /opt/flink/sql/03_alert_query.sql \
    > /tmp/streaming-fraud.sql
  /opt/flink/bin/sql-client.sh \
    -Drest.address=flink-jobmanager \
    -Drest.port=8081 \
    -Dexecution.runtime-mode=streaming \
    -Dexecution.checkpointing.interval=30s \
    -Dexecution.checkpointing.mode=EXACTLY_ONCE \
    -f /tmp/streaming-fraud.sql
'

echo ""
echo "==> READY"
echo ""
echo "  Kafka bootstrap : localhost:9092"
echo "  Flink UI        : http://localhost:8081"
echo "  SQL Gateway     : http://localhost:8083"
echo "  NiFi UI         : https://localhost:8443/nifi   (admin / streamingfraud1234, accept self-signed cert)"
echo ""
echo "  Next:"
echo "    Terminal A:   $ROOT/scripts/consume_alerts.sh"
echo "    Terminal B:   uv run $ROOT/generator/fnol_producer.py"
echo "    Terminal C:   uv run $ROOT/scripts/inject_fraud.py --worker WKR-042"
echo ""
