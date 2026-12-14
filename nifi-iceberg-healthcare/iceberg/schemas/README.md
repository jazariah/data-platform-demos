# Iceberg Table Schemas

Tables are created programmatically via `init_catalog.py` using PyIceberg.

| Table | Purpose |
|-------|---------|
| `healthcare.patient_encounters` | HL7 ADT admit/transfer/discharge events |
| `healthcare.patient_vitals` | Bedside telemetry and vital signs |
| `healthcare.medication_orders` | Medication order and administration events |
| `healthcare.clinical_alerts` | Clinical alerting and escalation |
| `healthcare.patient_summary` | Denormalized patient operational view |

## Schema Evolution

To add a column (demo):

```python
from pyiceberg.schema import Schema
# Use catalog.load_table(...).update_schema().add_column(...)
```

See `iceberg/evolve_schema_example.py` for a reference script.

## Time Travel

Query historical snapshots via the FastAPI `/api/iceberg/time-travel` endpoint or the Streamlit **Iceberg Time Travel Viewer** page.
