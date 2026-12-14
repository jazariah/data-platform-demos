#!/usr/bin/env bash
# Bring the siem-soc demo stack up from cold.
#
# Steps:
#   1. Ensure Flink connector jars are in ../flink/lib/
#      (Kafka, Iceberg-Flink runtime, Hadoop libs)
#   2. docker compose up -d
#   3. Wait for Kafka, Flink JM, HBase, Ollama to be ready
#   4. Pull the Ollama model if not already cached
#   5. Seed HBase with entity data (assets, identities, threat_intel)
#   6. Submit Flink SQL jobs via sql-client.sh in the SQL Gateway container
#   7. Print READY plus follow-on commands
#
# Idempotent: safe to re-run.

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
COMPOSE_FILE="$ROOT/compose/docker-compose.yml"
LIB_DIR="$ROOT/flink/lib"

# -----------------------------------------------------------------------------
# 1. Flink connector jars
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
# 2. Compose up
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
wait_for "kafka"     "docker exec soc-kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9094 --list"
wait_for "flink-jm"  "curl -fsS http://localhost:8081/overview"
wait_for "hbase"     "docker exec soc-hbase bash -lc 'echo status | hbase shell 2>/dev/null | grep -q servers'" 60
wait_for "ollama"    "curl -fsS http://localhost:11434/api/tags"

# -----------------------------------------------------------------------------
# 4. Pull Ollama model if needed
# -----------------------------------------------------------------------------
OLLAMA_MODEL="${OLLAMA_MODEL:-llama3.1:8b}"
echo "==> Ensuring Ollama model present: $OLLAMA_MODEL"
if ! curl -fsS http://localhost:11434/api/tags | grep -q "\"name\":\"$OLLAMA_MODEL\""; then
  echo "    (first pull can take several minutes on a fresh machine — ~5 GB)"
  docker exec soc-ollama ollama pull "$OLLAMA_MODEL"
else
  echo "    · cached"
fi

# -----------------------------------------------------------------------------
# 5. Seed HBase with entity data
# -----------------------------------------------------------------------------
echo "==> Seeding HBase (assets, identities, threat_intel)"
if command -v uv >/dev/null 2>&1; then
  uv run "$ROOT/hbase/seed_hbase.py"
else
  echo "!! uv not installed on host — install with:  brew install uv"
  echo "   Skipping HBase seed. Run '$ROOT/hbase/seed_hbase.py' manually later."
fi

# -----------------------------------------------------------------------------
# 6. Submit Flink SQL jobs
#
# IMPORTANT: sql-client.sh exits after the first EXECUTE STATEMENT SET block
# in a script, so each job that contains one must be submitted separately.
#   Job 1 — normalize+fanout  (03_normalize_fanout.sql)
#   Job 2 — correlation rule  (04_correlation_rule.sql)
# Both use 01_sources.sql + 02_sinks.sql as their DDL preamble.
# -----------------------------------------------------------------------------
submit_sql_job() {
  local label="$1" sql_file="$2"
  echo "==> Submitting Flink SQL job: $label"
  docker exec soc-flink-sql bash -c "
    set -e
    cat /opt/flink/sql/01_sources.sql \
        /opt/flink/sql/02_sinks.sql   \
        /opt/flink/sql/${sql_file}    \
      > /tmp/${sql_file}
    /opt/flink/bin/sql-client.sh \
      -Drest.address=flink-jobmanager \
      -Drest.port=8081 \
      -Dexecution.runtime-mode=streaming \
      -Dexecution.checkpointing.interval=30s \
      -Dexecution.checkpointing.mode=EXACTLY_ONCE \
      -f /tmp/${sql_file}
  "
}

submit_sql_job "normalize+fanout"  "03_normalize_fanout.sql"
submit_sql_job "correlation rule"  "04_correlation_rule.sql"

# -----------------------------------------------------------------------------
# 7. Verify both Flink jobs are RUNNING
# -----------------------------------------------------------------------------
echo "==> Verifying Flink jobs"
sleep 3
JOB_COUNT=$(curl -fsS http://localhost:8081/jobs/overview 2>/dev/null \
  | python3 -c "import sys,json; d=json.load(sys.stdin); print(sum(1 for j in d['jobs'] if j['state']=='RUNNING'))")

if [[ "$JOB_COUNT" -ge 2 ]]; then
  echo "    ✅ $JOB_COUNT jobs RUNNING (normalize+fanout + correlation rule)"
else
  echo "    ⚠️  only $JOB_COUNT job(s) RUNNING — check http://localhost:8081 for errors"
fi

# -----------------------------------------------------------------------------
# 8. Done
# -----------------------------------------------------------------------------
echo ""
echo "==> ✅ READY"
echo ""
echo "  Kafka bootstrap : localhost:9092"
echo "  Flink UI        : http://localhost:8081     (expect 2 RUNNING jobs)"
echo "  SQL Gateway     : http://localhost:8083"
echo "  HBase Master    : http://localhost:16010"
echo "  NiFi UI         : https://localhost:8443/nifi  (admin / siemsoc12345678, accept cert)"
echo "  Ollama API      : http://localhost:11434"
echo "  SOC console     : http://localhost:8501"
echo ""
echo "  Start event streams (run all three):"
echo "    uv run $ROOT/generators/firewall_generator.py &"
echo "    uv run $ROOT/generators/endpoint_generator.py &"
echo "    uv run $ROOT/generators/auth_generator.py &"
echo ""
echo "  Start Flink Agent (REQUIRED for LLM narratives — start BEFORE inject):"
echo "    uv run $ROOT/agent/soc_agent.py &"
echo ""
echo "  Fire the attack (the wow moment):"
echo "    uv run $ROOT/scripts/inject_attack.py --scenario lateral-movement"
echo ""
echo "  Query the audit (the so-what):"
echo "    uv run $ROOT/scripts/query_audit.py --alerts --last 30m"
echo "    uv run $ROOT/scripts/query_audit.py --kill-chain srv-web-01"
echo ""
