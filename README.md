# Data Platform Demos

Small, self-contained demos for learning streaming, lakehouse and AI-assisted analytics patterns on a laptop.
Everything runs locally (Docker; some use Python via `uv`), and **all data is synthetic**.

**Author:** John Azariah ([@jazariah](https://github.com/jazariah))

| Demo | What it shows | Stack |
|---|---|---|
| [siem-soc](siem-soc/) | Multi-source security operations on a laptop: firewall/endpoint/auth streams are correlated in real time, triaged by an LLM agent with entity lookup, and archived for audit | Kafka, Flink SQL, HBase, Iceberg, Ollama, Streamlit |
| [streaming-fraud](streaming-fraud/) | Real-time fraud alerting with a sliding window, alerts on a Kafka topic and a queryable Iceberg audit table | Kafka, Flink SQL, Iceberg, optional NiFi |
| [nifi-iceberg-healthcare](nifi-iceberg-healthcare/) | HL7/JSON ingestion with NiFi into an Iceberg lakehouse and a hospital command-center dashboard | NiFi, Iceberg, MinIO, FastAPI |
| [iceberg-playground](iceberg-playground/) | Learn Apache Iceberg with Spark, MinIO and Jupyter notebooks | Spark, Iceberg, MinIO, Jupyter |
| [siem-dashboard-docker](siem-dashboard-docker/) | A fake SIEM: synthetic security logs indexed and visualized | OpenSearch, Python |
| [ai-sql-assistant](ai-sql-assistant/) | Natural-language questions to safe SQL over DuckDB with a local LLM | FastAPI, Streamlit, DuckDB, Ollama |
| [cursor-learning-app](cursor-learning-app/) | A small to-do app used to practice AI-assisted coding | HTML, CSS, JavaScript |

Each folder has its own README with prerequisites and run steps. These are demos for learning, not production systems.
Security features are intentionally disabled in places; do not expose them to the internet.
