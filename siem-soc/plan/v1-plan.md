# SIEM Multi-Source SOC Demo — v1 Plan

**Status:** 🚧 In build (started 2026-08-14)
**Build lives in:** this folder — `demos/siem-soc/`

## The story

A multi-source SOC where a Flink Agent correlates events across firewall,
endpoint, and auth log streams, uses HBase for real-time entity lookup,
calls a local LLM (or CAII in CDP) for narrative triage, writes to Iceberg
for history, and surfaces to a dark-themed SOC console.

## Anchor scenario

**Lateral-movement kill chain.** An attacker probes external SSH, breaches
a privileged account, spawns encoded PowerShell, and beacons out. Each
signal alone is noisy. The correlation across all three sources within a
10-minute window is the alert.

## Fits

- **State agency SOC** (state IT, secretary of state, election infra)
- **Higher Ed CISO** (K-12 and Big-10, ransomware precursor detection)
- **County / municipal cyber**
- **Fed civilian** — any agency running an SOC on a mix of tools today

## Architecture (laptop)

```
firewall_generator.py ┐
endpoint_generator.py ├──▶ NiFi (decorative canvas)
auth_generator.py     ┘         │
                                ▼
                    Kafka topics (soc.firewall, soc.endpoint, soc.auth)
                                │
              ┌─────────────────┴─────────────────┐
              ▼                                   ▼
    Flink SQL: normalize+fanout        Flink SQL: correlation rule
              │                                   │
              ├──▶ soc.correlated_events         ├──▶ soc.alerts
              └──▶ Iceberg soc_audit              │
                                                  ▼
                                        Flink Agent (Python)
                                        - HBase entity lookup
                                        - LLM triage (Ollama / CAII)
                                        - emits enriched to soc.alerts
                                                  │
                                                  ▼
                                          Streamlit SOC console
                                          (KPI + map + feed + alerts)
```

## Architecture (CDP)

Same shape. Component swaps:
CFM / SMM / SSB / CSA-K / CDP OpDB / Iceberg on CDW / CAII / CDV.

## The 5-beat demo

1. **Before (2 min)** — SOCs today drown in false positives; analysts pivot manually across 3 UIs.
2. **The pipes (3 min)** — Show three source topics filling in real time. NiFi canvas for the CFM story. Flink UI: correlation job running.
3. **The wow (5 min)** — `inject_attack.py --scenario lateral-movement`. Dashboard: firewall pin on map, endpoint scroll, auth event, then CRITICAL alert with agent narrative.
4. **The so-what (3 min)** — Iceberg audit table: 6 months of every event in one query. HBase entity lookup for full context.
5. **Wrap-up (2 min)** — recap: streaming correlation, agent triage, queryable audit history.


## Artifacts in this demo

- `compose/docker-compose.yml` — 7 services (Kafka, Flink JM/TM/SQL-GW, NiFi, HBase, Ollama, dashboard)
- `generators/{firewall,endpoint,auth}_generator.py` — three synthetic event streams
- `flink/sql/01_sources.sql` — three source table DDLs w/ watermarks
- `flink/sql/02_sinks.sql` — correlated_events, alerts, Iceberg audit
- `flink/sql/03_normalize_fanout.sql` — STATEMENT SET: fanout to Kafka + Iceberg
- `flink/sql/04_correlation_rule.sql` — kill-chain windowed join
- `hbase/seed_hbase.py` + `entity_data.json` — asset / identity / threat_intel entities
- `agent/soc_agent.py` — Flink Agent, LLM triage, HBase lookup
- `agent/tools.py` — HBase lookup wrappers
- `agent/prompts.py` — system prompt + few-shot examples
- `dashboard/app.py` — Streamlit SOC console
- `dashboard/components/*.py` — KPI tiles, event feed, attack map, alert list, histogram
- `scripts/up.sh` / `down.sh` / `reset.sh` — lifecycle
- `scripts/inject_attack.py` — scripted attack chain
- `scripts/query_audit.py` — DuckDB CLI over Iceberg
- `plan/how-to-run.md` — morning-of runbook

## Reusable components

- Kafka KRaft + Flink JM/TM/SQL-Gateway topology lifted from streaming-fraud
- Iceberg Hadoop catalog + `EXECUTE STATEMENT SET` dual-INSERT pattern from streaming-fraud
- OpenAI-compatible client pattern — works for Ollama and CAII with just env vars
- PEP-723 `uv run --script` generators

## Decisions locked

1. **LLM tier:** Ollama default (Llama 3.1 8B), CAII via env vars.
2. **Attack scenarios:** one (`lateral-movement`) for v1. Framework in place for more.
3. **NiFi role:** decorative (canvas visible, generators write directly to Kafka).

## Deferred to v1.1

- `exfil` and `ransomware-precursor` scenarios
- Functional NiFi file-tail ingest path (alternate)
- Cloudera Data Visualization port of the dashboard
- SSL/SASL Kafka, threat-intel feed integration, CSA-K deployment manifests
