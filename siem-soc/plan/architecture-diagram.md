# siem-soc — architecture diagram

Laptop stack (Docker Compose) and its 1:1 CDP production counterpart.

## Data flow

```mermaid
flowchart TD
    subgraph generators["Event Generators (host Python)"]
        FW["firewall_generator.py\nfirewall events · src_ip, dst_port, action"]
        EP["endpoint_generator.py\nprocess start/stop · cmdline, hash"]
        AU["auth_generator.py\nlogon events · user, is_privileged"]
    end

    subgraph ingest["Ingest Layer"]
        NIFI["Apache NiFi 2.0\n:8443\nCFM in production\n(decorative canvas in demo)"]
    end

    subgraph kafka["Kafka 3.7 · KRaft mode · :9092"]
        K_FW["soc.firewall"]
        K_EP["soc.endpoint"]
        K_AU["soc.auth"]
        K_CE["soc.correlated_events"]
        K_AL["soc.alerts"]
    end

    subgraph flink["Flink 1.19 — SQL + Python"]
        SQL1["Flink SQL Job 1\nnormalize + fanout\n— unify schema\n— add signal_category\n— watermark events"]
        SQL2["Flink SQL Job 2\ncorrelation rule\n— HOP window 10min/2min\n— match ≥2 of 3 attack signals\n— emit raw alert"]
        AGENT["Flink Agent (Python)\nsoc_agent.py\n— HBase entity lookup\n— LLM narrative\n— enrich alert"]
    end

    subgraph storage["Storage"]
        HBASE["HBase 2.5\n:16010 / :9090\nCDP OpDB in production\nassets · identities · threat_intel"]
        ICE_A["Iceberg soc_audit\ndata/warehouse/siem/soc_audit/\nevery raw event · forever queryable"]
        ICE_AL["Iceberg soc_alerts_hist\ndata/warehouse/siem/soc_alerts_hist/\nevery alert · for post-hoc analysis"]
    end

    subgraph llm["LLM Runtime"]
        OLLAMA["Ollama :11434\nllama3.1:8b — runs locally on your Mac\nCAII (Cloudera AI Inference) in production\nswap = one env var"]
    end

    subgraph ui["SOC Console"]
        DASH["Streamlit dashboard :8501\nKPI tiles · attack map\nlive feed · alert list · histogram\nCloudera Data Viz in production"]
    end

    %% generators → kafka
    FW --> K_FW
    EP --> K_EP
    AU --> K_AU

    %% generators also route through NiFi conceptually in prod
    FW -.->|"CFM in prod"| NIFI
    NIFI -.->|"CFM in prod"| K_FW

    %% kafka → flink job 1
    K_FW --> SQL1
    K_EP --> SQL1
    K_AU --> SQL1

    %% flink job 1 → kafka + iceberg
    SQL1 --> K_CE
    SQL1 --> ICE_A

    %% kafka correlated → flink job 2
    K_CE --> SQL2

    %% flink job 2 → alerts topic + iceberg
    SQL2 --> K_AL
    SQL2 --> ICE_AL

    %% alerts → agent
    K_AL --> AGENT
    AGENT --> HBASE
    AGENT --> OLLAMA
    AGENT --> K_AL

    %% dashboard reads
    ICE_A --> DASH
    ICE_AL --> DASH
    K_AL --> DASH

    %% styling
    classDef kafka fill:#e8f4f8,stroke:#2196F3,color:#000
    classDef flink fill:#fce4ec,stroke:#e91e63,color:#000
    classDef storage fill:#e8f5e9,stroke:#4caf50,color:#000
    classDef llm fill:#fff3e0,stroke:#ff9800,color:#000
    classDef ui fill:#f3e5f5,stroke:#9c27b0,color:#000
    classDef gen fill:#fafafa,stroke:#607d8b,color:#000

    class K_FW,K_EP,K_AU,K_CE,K_AL kafka
    class SQL1,SQL2,AGENT flink
    class HBASE,ICE_A,ICE_AL storage
    class OLLAMA llm
    class DASH ui
    class FW,EP,AU,NIFI gen
```

## CDP production component map

| Laptop (Docker) | CDP | What changes |
|---|---|---|
| Apache Kafka 3.7 | **SMM** (Streams Messaging Manager) | Broker address + SASL/SSL |
| Apache NiFi 2.0 | **CFM** (Cloudera Flow Management) | Deploy flow to CFM; add Kerberos |
| Flink SQL Jobs | **SSB** (SQL Stream Builder) | Load same SQL files into SSB UI |
| Flink Agent (Python) | **CSA-K** (Streaming Analytics on K8s) | Package as PyFlink, submit to CSA-K |
| HBase 2.5 standalone | **CDP Operational Database** | Point config at CDP OpDB znode |
| Iceberg (Hadoop, `file://`) | **Iceberg on CDW** (`s3a://`, HMS catalog) | Swap catalog type + warehouse path |
| Ollama (llama3.1:8b) | **Cloudera AI Inference (CAII)** | Set `LLM_BASE_URL` + `LLM_API_KEY` — one env var change |
| Streamlit + Folium | **Cloudera Data Visualization** | Rebuild 5 tiles in CDV UI |

## Ports at a glance

| Port | Service |
|---|---|
| 9092 | Kafka (external bootstrap) |
| 8081 | Flink JobManager UI |
| 8083 | Flink SQL Gateway |
| 8443 | NiFi UI (HTTPS, admin / siemsoc12345678) |
| 16010 | HBase Master UI |
| 9090 | HBase Thrift (used by agent + seeder) |
| 11434 | Ollama API |
| 8501 | SOC Console dashboard |
