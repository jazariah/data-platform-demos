# Fake SIEM / Security Operations Demo Platform

A **self-contained, laptop-friendly** Docker stack that simulates a miniature security analytics pipeline: synthetic logs are generated in Python, indexed in **OpenSearch**, and explored in **OpenSearch Dashboards**. An optional **FastAPI** service exposes simple JSON endpoints for alerts and ad-hoc hunting.

> **Disclaimer:** Security plugins are **disabled** on purpose so beginners can focus on data and dashboards. **Do not expose this stack to the internet** or use it for production data.

## What you get

- Continuous **synthetic** firewall, VPN, authentication, malware, privilege escalation, exfil-style download, impossible travel, and port-scan style sequences.
- **Geo-style enrichment** using stable country centroids (no external GeoIP database required).
- **Threat scores**, **watchlist hits**, **anomaly flags**, and lightweight **detection rule** labels embedded in events.
- Composable **index template** for `security-logs-*` with a `geo_point` field for maps.

## Architecture

```mermaid
flowchart LR
  subgraph ingest["Ingest"]
    G["Python log generator\n(opensearch-py bulk)"]
  end
  subgraph store["Storage & search"]
    OS["OpenSearch\n(single-node)"]
  end
  subgraph analyze["Analysis UI"]
    OD["OpenSearch Dashboards"]
  end
  subgraph optional["Optional API"]
    API["FastAPI\n(read-only queries)"]
  end
  G -->|"HTTP bulk index"| OS
  OD -->|"HTTP query"| OS
  API -->|"HTTP query"| OS
```

### How data flows

1. The **generator** wakes up, waits until the cluster is **yellow/green**, installs an **index template**, then loops forever.
2. Each loop builds a batch of documents (mostly benign “noise”, plus weighted **attack scenarios** such as login storms, credential stuffing, beaconing, large transfers, impossible travel, and port sweeps).
3. Documents land in a **daily index** named `security-logs-YYYY.MM.DD` (easy to reason about for demos; you can evolve to data streams later).
4. **Dashboards** query the `security-logs-*` pattern. The optional **FastAPI** service runs the same style of queries for scripts or curl.

## Requirements

- **Docker Desktop** (or Docker Engine + Compose v2) with ~**4 GB free RAM** minimum (OpenSearch JVM is capped at 512 MB in Compose; increase if you can spare RAM).
- Ports **9200** (OpenSearch), **5601** (Dashboards), and optionally **8000** (API) available.

### Linux note (`vm.max_map_count`)

On some Linux hosts OpenSearch needs a higher virtual memory map limit:

```bash
sudo sysctl -w vm.max_map_count=262144
```

## Quick start

From this directory:

```bash
chmod +x ./startup.sh ./scripts/*.sh   # first time only
./startup.sh
```

Or explicitly:

```bash
docker compose up -d --build
```

If your folder name has spaces, pick a stable project name:

```bash
docker compose -p fake-siem up -d --build
```

### URLs

| Service | URL |
|--------|-----|
| OpenSearch | `http://localhost:9200` |
| OpenSearch Dashboards | `http://localhost:5601` |
| FastAPI (optional profile) | `http://localhost:8000/docs` |

### Optional FastAPI service

```bash
docker compose --profile api up -d --build
```

Endpoints:

- `GET /health` — cluster reachability.
- `GET /alerts?min_score=60&size=20` — recent high-score events.
- `GET /hunt?q=malware AND severity:critical` — `query_string` hunt helper.
- `GET /watchlist/hits` — documents with `watchlist_hit: true`.

## OpenSearch configuration

- **Runtime tuning** is in `docker-compose.yml` (`OPENSEARCH_JAVA_OPTS`, single-node discovery, security plugin disabled).
- **`config/opensearch.yml`** documents equivalent cluster settings for reference (not mounted by default to avoid fighting the official image defaults).
- **`config/index-template.json`** defines mappings for `security-logs-*`, including `location` as **`geo_point`** for maps.

The generator copies the template into its image and calls `PUT _index_template/security-logs-template` on startup. You can also apply it manually:

```bash
export OPENSEARCH_URL=http://localhost:9200
./scripts/put-index-template.sh
```

## Dashboard setup (beginner checklist)

1. Open **OpenSearch Dashboards** (`http://localhost:5601`).
2. Go to **Management → Stack Management → Index Patterns → Create index pattern**.
3. Name: `security-logs-*`, pick **`@timestamp`** as the time field, then create.
4. Open **Discover** and choose the `security-logs-*` pattern. You should see events within a minute.

### Suggested visualizations

Create a **Dashboard** and add panels (Visualize / Dashboards workflow varies slightly by minor version; use **Lens** or **VisBuilder** where available):

| Goal | How to approximate it |
|------|-------------------------|
| **Top attacking IPs** | **Vertical bar**: terms aggregation on `source_ip`, size 10, split by `event_type` sub-aggregation if desired. |
| **Login failures over time** | **Line**: date histogram on `@timestamp`, filter `event_type: auth_failure`. |
| **Geo map** | **Maps** (or region map): use field **`location`** (geo_point). Filter out `0,0` if you dislike ocean pins for synthetic “unknown” coordinates. |
| **Threat score heatmap** | **Heat map** (or Lens heatmap): X = `@timestamp` (histogram), Y = `threat_score` (range or terms), metric = count. |
| **Malware counts** | **Metric** or **Pie**: filter `event_type: malware_alert`, terms on `hostname` or `message`. |
| **Alert timeline** | **Line**: histogram on `@timestamp`, filter `severity: (high OR critical)` or `threat_score > 50`. |
| **Suspicious user activity** | **Data table**: terms on `username`, filter `anomaly_flags:*` OR `detection_rule:*`. |

> Tip: start from **Discover** with a saved search (for example `threat_score > 70`), then **Visualize from saved search** to keep filters consistent.

## Sample Dev Tools queries (Query DSL)

Open **Dev Tools** and run:

**Top source IPs (last 30 minutes)**

```json
GET security-logs-*/_search
{
  "size": 0,
  "query": { "range": { "@timestamp": { "gte": "now-30m" } } },
  "aggs": {
    "top_src": { "terms": { "field": "source_ip", "size": 15 } }
  }
}
```

**Malware beacons / alerts timeline**

```json
GET security-logs-*/_search
{
  "size": 0,
  "query": { "term": { "event_type": "malware_alert" } },
  "aggs": {
    "t": { "date_histogram": { "field": "@timestamp", "fixed_interval": "5m" } }
  }
}
```

**Watchlist hits**

```json
GET security-logs-*/_search
{
  "size": 50,
  "sort": [{ "@timestamp": "desc" }],
  "query": { "term": { "watchlist_hit": true } }
}
```

**Impossible travel flag**

```json
GET security-logs-*/_search
{
  "size": 100,
  "query": { "term": { "anomaly_flags": "impossible_travel" } }
}
```

Helper script (prints two aggregations):

```bash
export OPENSEARCH_URL=http://localhost:9200
./scripts/sample-queries.sh
```

## Sample threat-hunting searches (Discover / query bar)

These are **Lucene-style** examples you can paste into the Discover query bar (syntax can vary; if one fails, use Dev Tools DSL equivalents above).

- **Brute force / storm pattern:**  
  `event_type:auth_failure AND anomaly_flags:failed_login_burst`

- **Credential stuffing:**  
  `event_type:auth_failure AND anomaly_flags:credential_stuffing`

- **High-volume exfil-style downloads:**  
  `event_type:file_download AND bytes_transferred:>500000000`

- **Malware family chatter (message keyword):**  
  `event_type:malware_alert AND message:(Beaconing OR C2)`

- **Port sweep behavior:**  
  `event_type:port_scan`

- **Privilege escalation:**  
  `event_type:privilege_escalation`

- **Watchlisted source addresses:**  
  `watchlist_hit:true`

## Detection logic (built into the generator)

The Python module `generator/app/simulator.py` encodes:

- **Watchlist IPs** (`WATCHLIST_IPS`): bumps `threat_score`, sets `watchlist_hit`, adds an `anomaly_flags` tag.
- **Detection rule labels** (`detection_rule`) for patterns such as brute-force thresholds, malware matches, large transfer heuristics, impossible travel, and port-scan sweeps.

Extend the demo by editing those lists or adding new scenario methods and wiring them into `generate_batch()`.

## Project layout

```
.
├── docker-compose.yml          # OpenSearch, Dashboards, generator (+ optional API profile)
├── startup.sh                  # Convenience wrapper
├── config/
│   ├── index-template.json     # Composable template for security-logs-*
│   └── opensearch.yml          # Reference settings (not auto-mounted)
├── generator/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app/
│       ├── main.py             # Template install + bulk indexing loop
│       ├── simulator.py        # Synthetic events + scenarios
│       └── geo_data.py         # Country centroids for maps
├── api/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── main.py                 # FastAPI read-only endpoints
└── scripts/
    ├── wait-for-opensearch.sh
    ├── put-index-template.sh
    └── sample-queries.sh
```

## Helper scripts

| Script | Purpose |
|--------|---------|
| `startup.sh` | `docker compose up -d --build` from repo root |
| `scripts/wait-for-opensearch.sh` | Poll `/_cluster/health` until yellow/green |
| `scripts/put-index-template.sh` | `curl` the template to OpenSearch |
| `scripts/sample-queries.sh` | Two sample aggregations via `curl` |

## Troubleshooting

**Dashboards never loads**

- Wait up to **2–3 minutes** on first boot (OpenSearch JVM + shard allocation).
- Check `docker compose ps` and `docker compose logs opensearch-dashboards`.

**Generator logs show connection errors**

- Ensure OpenSearch healthcheck passed: `curl -s http://localhost:9200/_cluster/health?pretty`.
- Confirm generator env `OPENSEARCH_URL=http://opensearch:9200` (inside Compose network).

**No documents in Discover**

- Confirm index pattern `security-logs-*` uses `@timestamp`.
- Run `curl http://localhost:9200/_cat/indices?v` — you should see `security-logs-YYYY.MM.DD`.
- Tail generator logs: `docker compose logs -f log-generator`.

**Geo map is empty**

- Ensure you are using field **`location`** (geo_point from the template).
- Some synthetic “unknown” events may pin near `0,0`; add a filter `NOT location:0.0,0.0` if needed.

**Out of memory on a small laptop**

- Lower `OPENSEARCH_JAVA_OPTS` to `-Xms256m -Xmx256m` (slower but lighter).
- Reduce `BATCH_SIZE` or increase `FLUSH_INTERVAL_SEC` for the generator service.

**Reset everything**

```bash
docker compose down -v
docker compose up -d --build
```

## Running the generator locally (without Docker)

```bash
cd generator
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export OPENSEARCH_URL=http://localhost:9200
export INDEX_TEMPLATE_PATH=../config/index-template.json   # optional explicit path
python -m app.main
```

(Ensure OpenSearch is already running and reachable.)

## How this could grow into a “real” SIEM

- **Agents & parsers:** replace the Python generator with **Fluent Bit**, **Vector**, or **Logstash** shipping real syslog / JSON / Windows events, using **Ingest Pipelines** for enrichment.
- **Correlation:** add **OpenSearch Alerting** or an external correlator (e.g., **Elastalert**-style rules, or a small detection engine) reading the same indices.
- **Identity & context:** join authentication logs with **HR/CMDB** data via enrichment indices.
- **Governed data lake path:** archive raw JSON to **S3 / object storage** as **Apache Iceberg** tables, run scheduled **Spark** or **Trino** SQL over Iceberg for historical hunts, and layer **Apache Ranger** (or cloud IAM policies) for **column/row-level access control** and audit. OpenSearch (or Elasticsearch) remains the **interactive search tier**, while Spark + Iceberg becomes the **cold, cheap, governed analytics tier**.

---

Happy hunting. If you want this sample to ship **saved objects** (prebuilt dashboards JSON) for one-click import, say the word and we can add an export under `config/dashboards/` with import instructions.

---

**Author:** John Azariah ([@jazariah](https://github.com/jazariah))
