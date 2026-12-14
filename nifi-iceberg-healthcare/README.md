# Healthcare Interoperability & Patient Monitoring Demo

A laptop-friendly demo platform showcasing **Apache NiFi** ingestion, **Apache Iceberg** lakehouse storage, and a hospital **command-center** dashboard — all powered by **synthetic data only** (no PHI).

```
┌─────────────────┐     ┌──────────────┐     ┌─────────────────┐     ┌──────────────┐
│ Synthetic       │────►│ Apache NiFi  │────►│ Apache Iceberg  │────►│ FastAPI      │
│ Event Generator │     │ HL7 / JSON   │     │ (MinIO + REST)  │     │ Backend API  │
└─────────────────┘     └──────────────┘     └─────────────────┘     └──────┬───────┘
        │                      ▲                        ▲                      │
        │                      │                        │                      ▼
        └──────────────────────┴────────────────────────┘              ┌──────────────┐
              (direct ingest path for demo reliability)                │ Streamlit    │
                                                                       │ Dashboard    │
                                                                       └──────────────┘
```

## Features

| Component | Capability |
|-----------|------------|
| **Generator** | HL7 ADT, FHIR Patient, vitals, medications, alerts — 100–500 concurrent synthetic patients |
| **NiFi** | Routing, HL7 parsing, JSON transforms, PutIceberg (sample template included) |
| **Iceberg** | 5 tables, REST catalog, schema evolution, time travel |
| **Backend** | Modular FastAPI APIs, background ingest to Iceberg |
| **Dashboard** | 6 command-center pages with real-time charts |

## Iceberg Tables

| Table | Description |
|-------|-------------|
| `healthcare.patient_encounters` | ADT admit/transfer/discharge |
| `healthcare.patient_vitals` | Bedside telemetry |
| `healthcare.medication_orders` | Orders and administrations |
| `healthcare.clinical_alerts` | Alerting and escalation |
| `healthcare.patient_summary` | Operational patient view |

## Quick Start

### Prerequisites

- Docker Desktop (or Docker Engine + Compose v2)
- 8 GB+ RAM recommended
- Ports: `8000`, `8090`, `8181`, `8501`, `9000`, `9001`, `8080`, `8443`

### Run

```bash
cp .env.example .env
make up
# or: ./scripts/setup.sh
```

Wait ~2–3 minutes for Iceberg init and services to stabilize.

### URLs

| Service | URL |
|---------|-----|
| **Dashboard** | http://localhost:8501 |
| **API (Swagger)** | http://localhost:8000/docs |
| **Generator** | http://localhost:8090/docs |
| **NiFi** | https://localhost:8443/nifi |
| **MinIO Console** | http://localhost:9001 |
| **Iceberg REST** | http://localhost:8181/v1/config |

Default NiFi credentials are in `.env.example`.

## Dashboard Pages

1. **Hospital Operations Overview** — census, throughput, acuity
2. **Real-Time Patient Monitoring** — vitals grid, trends, playback
3. **Active Clinical Alerts** — severity-ranked alerts
4. **Bed Occupancy Analytics** — capacity vs census
5. **Patient Timeline Explorer** — per-patient event history
6. **Iceberg Time Travel Viewer** — snapshot queries

## Configuration

Edit `config/generator.yaml`:

```yaml
patients:
  count: 250        # 100–500 supported
streaming:
  interval_ms: 500
  event_weights:
    vitals: 0.40
    medication: 0.20
```

## Project Structure

```
├── config/                 # Generator YAML config
├── generators/             # Synthetic event streaming service
├── iceberg/                # Catalog init + schema evolution
├── nifi/flows/             # Sample NiFi template + docs
├── backend/                # FastAPI application
├── dashboard/              # Streamlit command center
├── docker-compose.yml
├── Makefile
└── scripts/setup.sh
```

## Data Flow

1. **Generator** maintains a pool of 100–500 synthetic patients and emits events every 500ms.
2. **Backend ingest worker** polls batches and appends to Iceberg (demo path ensuring dashboard data without full NiFi wiring).
3. **NiFi** (optional production path) polls the same generator, routes by `event_type`, transforms JSON, writes via **PutIceberg**.
4. **Dashboard** queries FastAPI, which reads Iceberg snapshots and live generator state.

## NiFi Setup

See [`nifi/flows/README.md`](nifi/flows/README.md) for processor chain details.

1. Open NiFi UI and import `nifi/flows/healthcare-ingestion-template.json`
2. Configure **IcebergRestCatalog** controller service pointing to `http://iceberg-rest:8181`
3. Configure S3 credentials for MinIO (`minioadmin` / `minioadmin` by default)
4. Start the flow processors

## Schema Evolution Demo

```bash
# From host (with stack running):
ICEBERG_REST_URI=http://localhost:8181 \
S3_ENDPOINT=http://localhost:9000 \
python iceberg/evolve_schema_example.py
```

Adds `waveform_quality` column to `patient_vitals`.

## Time Travel Demo

1. Open dashboard → **Iceberg Time Travel Viewer**
2. Select a table with multiple snapshots (after several minutes of ingest)
3. Pick a snapshot ID and run the query

Or via API:

```bash
curl "http://localhost:8000/api/iceberg/tables/patient_vitals/snapshots"
curl "http://localhost:8000/api/iceberg/time-travel?table_name=patient_vitals&snapshot_id=SNAPSHOT_ID"
```

## API Highlights

| Endpoint | Purpose |
|----------|---------|
| `GET /api/operations/overview` | Operations KPIs |
| `GET /api/monitoring/vitals/recent` | Recent vitals |
| `GET /api/alerts/active` | Active alerts |
| `GET /api/operations/bed-occupancy` | Bed analytics |
| `GET /api/patients/{id}/timeline` | Patient timeline |
| `GET /api/iceberg/time-travel` | Snapshot reads |

## Local Development (without Docker)

```bash
# Terminal 1 — generator
cd generators && pip install -r requirements.txt
GENERATOR_CONFIG=../config/generator.yaml uvicorn main:app --port 8090

# Terminal 2 — backend (requires Iceberg REST + MinIO running)
cd backend && pip install -r requirements.txt
uvicorn app.main:app --port 8000

# Terminal 3 — dashboard
cd dashboard && pip install -r requirements.txt
BACKEND_URL=http://localhost:8000 streamlit run app.py
```

## Troubleshooting

| Issue | Fix |
|-------|-----|
| Empty dashboard | Wait 30s for ingest; run `make seed` |
| Iceberg init failed | `docker compose logs iceberg-init` |
| NiFi HTTPS cert warning | Accept self-signed cert in browser |
| Port conflicts | Edit `docker-compose.yml` port mappings |

## Architecture Notes

- **Synthetic only** — Faker-generated names/MRNs; no real patient data
- **Demo ingest path** — Backend writes to Iceberg so the dashboard works out-of-the-box; NiFi is the showcased production-style path
- **MinIO** — S3-compatible warehouse for Iceberg files
- **REST Catalog** — Tabular Iceberg REST for simple laptop deployment

## License

MIT — Demo software for educational and architecture showcase purposes.

---

**Author:** John Azariah ([@jazariah](https://github.com/jazariah))
