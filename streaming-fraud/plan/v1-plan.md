# Streaming Fraud Alerting — Kafka + Flink/SSB

**Status:** ✅ Built (laptop, 2026-08-13)
**Build lives in:** this folder — `demos/streaming-fraud/`

## The story

Real-time fraud alerting via a producer (Python or NiFi) → Kafka → Flink SQL
(equivalent to Cloudera SSB) → Kafka alerts + Iceberg audit trail. Same
fraud narrative as the Iceberg demo, but the value angle is *catching it
in the sliding window* instead of after-the-fact batch analysis.

## Anchor pattern

**Same worker filing FNOLs at multiple employers within 5 minutes.** A real
California workers-comp fraud typology (also common in unemployment
insurance fraud, and applies to student financial-aid duplicate applications
in higher ed).

## Fits

- **State workers' comp funds**
- **State unemployment insurance** (duplicate-claim detection)
- **Public safety** — CAD event correlation (reuses pipeline for
  other public-safety streams)
- **Higher Ed financial aid** — same-student-multiple-institutions
  detection

## Architecture (laptop)

```
fnol_producer.py  ─┐
                    ├──▶ Kafka topic fnol.raw
NiFi flow        ─┘             │
                                ▼
                         Flink SQL (windowed detector)
                                │
                     ┌──────────┴──────────┐
                     ▼                     ▼
              Kafka fnol.alerts     Iceberg claims.fnol_audit
              (real-time consumer)  (queryable history)
```

## Architecture (CDP)

Same shape. CFM NiFi, SMM Kafka, SSB for Flink SQL, CDW Iceberg. 

## The 4-beat demo

1. Setup: today = batch fraud detection weeks late
2. Start the stream: producer generating, Kafka filling
3. Alert fires: fraud pattern surfaces in <10 sec, alert on Kafka topic
4. So-what: audit table is fully queryable — real-time detect AND long-term
   history in one pipeline


## Artifacts in this demo

- `compose/docker-compose.yml` — Kafka + Flink JM/TM/SQL-Gateway + NiFi
- `generator/fnol_producer.py` — deterministic FNOL event producer
- `flink/sql/{01_sources,02_sinks,03_alert_query}.sql` — the SQL job
- `nifi/README.md` — 3-processor NiFi flow recipe (alternate producer)
- `scripts/up.sh` / `down.sh` / `reset.sh` — lifecycle
- `scripts/consume_alerts.sh` — tail the alerts topic (the wow surface)
- `scripts/inject_fraud.py` — force the pattern on demand
- `scripts/query_audit.py` — read the Iceberg audit table via PyIceberg
- `plan/how-to-run.md` — morning-of runbook

## Reusable components

- Iceberg warehouse pattern using a Hadoop catalog on the local filesystem
- `uv run --script` PEP-723 pattern for zero-install execution
