# siem-soc demo

Multi-source Security Operations Center on a laptop: three synthetic event
streams (firewall / endpoint / auth) → Kafka → Flink SQL correlation → Flink
Agent triage (LLM + HBase entity lookup) → Iceberg audit + Kafka alerts →
live SOC console dashboard.

Same architecture as the CDP production shape (CFM + SMM + SSB + CSA-K +
CDP OpDB + Iceberg on CDW + CAII + Cloudera Data Viz), running under Docker
Compose on a Mac.

## Quick start

```bash
./scripts/up.sh                                    # bring up + seed HBase + submit SQL jobs
uv run generators/firewall_generator.py &          # start three event streams
uv run generators/endpoint_generator.py &
uv run generators/auth_generator.py &
open http://localhost:8501                         # SOC console dashboard
uv run scripts/inject_attack.py --scenario lateral-movement
```

Critical alert with agent narrative appears in the dashboard within ~15 sec.

## Docs

- **[plan/v1-plan.md](plan/v1-plan.md)** — what this demo is and why
- **[plan/how-to-run.md](plan/how-to-run.md)** — the morning-of runbook
- **[nifi/README.md](nifi/README.md)** — decorative NiFi canvas for the "in production, CFM does this" beat

## Component map — laptop vs CDP

| Local | CDP |
|---|---|
| Apache NiFi 2.0 (Docker) | CFM (Cloudera Flow Management) |
| Apache Kafka 3.7 (Docker) | SMM (Streams Messaging Manager) |
| Apache Flink 1.19 SQL Gateway | SSB (SQL Stream Builder) |
| Apache Flink Agent (Python) | CSA-K (Streaming Analytics on Kubernetes) |
| HBase 2.5 standalone | CDP Operational Database |
| Iceberg Hadoop catalog (file://) | Iceberg on CDW, HMS catalog, S3 warehouse |
| Ollama (Llama 3.1 8B) — default | Cloudera AI Inference (CAII) — env-var swap |
| Streamlit + Folium/Leaflet | Cloudera Data Visualization |

## Ports at a glance

| Port | Service |
|---|---|
| 9092 | Kafka bootstrap (external) |
| 8081 | Flink JobManager UI + REST |
| 8083 | Flink SQL Gateway (REST) |
| 8443 | NiFi UI (HTTPS, self-signed) |
| 16010 | HBase Master UI |
| 8501 | SOC console dashboard |
| 11434 | Ollama API |

---

**Author:** John Azariah ([@jazariah](https://github.com/jazariah))
