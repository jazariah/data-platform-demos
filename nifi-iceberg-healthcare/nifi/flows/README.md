# Healthcare NiFi Flow (Auto-Deployed)

On `docker compose up`, the **nifi-flow-deploy** service builds this flow on the NiFi canvas via REST API.

## Pipeline

```
GenerateFlowFile (every 2s)
    → ExecuteScript: Generate Synthetic Event
    → EvaluateJsonPath: extract event_type, is_critical, severity
    → RouteOnAttribute: route by event type
         ├─ vitals → Filter Critical Vitals (critical / normal)
         ├─ hl7_adt, medication, alert → Obfuscate PII
         └─ fhir_patient → LogAttribute (not loaded to Iceberg)
    → Obfuscate PII (hash MRN, mask names, redact HL7 PID)
    → UpdateAttribute: ingested_at
    → RouteOnAttribute: route to table-specific Jolt
    → JoltTransformJSON: type conversion (int/double/boolean)
    → PutIceberg → healthcare.* tables
```

## Processors

| Step | Processor | Purpose |
|------|-----------|---------|
| Generate | `GenerateFlowFile` + `ExecuteScript` | Synthetic HL7/vitals/meds/alerts in NiFi |
| Route | `RouteOnAttribute` | Split by `event_type` |
| Filter | `RouteOnAttribute` | Vitals: critical vs normal paths |
| Obfuscate | `ExecuteScript` | PII hashing/masking |
| Convert | `JoltTransformJSON` | Flatten JSON + cast data types |
| Load | `PutIceberg` | Append to Iceberg via REST catalog |

## Iceberg targets

- `healthcare.patient_encounters` ← hl7_adt
- `healthcare.patient_vitals` ← vitals
- `healthcare.medication_orders` ← medication
- `healthcare.clinical_alerts` ← alert

## Files

| Path | Role |
|------|------|
| `nifi/scripts/generate_synthetic_event.groovy` | Event generator |
| `nifi/scripts/obfuscate_pii.groovy` | PII obfuscation |
| `nifi/jolt/*.json` | Schema conversion specs |
| `nifi/scripts/deploy_flow.py` | REST API deployer |

## Redeploy

```bash
# Delete "Healthcare Ingestion" process group in NiFi UI, then:
docker compose run --rm nifi-flow-deploy
```

## Troubleshooting

- **Empty canvas**: `docker compose logs nifi-flow-deploy`
- **PutIceberg errors**: Verify Iceberg REST + MinIO are up; check controller service config in NiFi UI
- **Duplicate data**: Backend ingest is disabled by default (`INGEST_ENABLED=false`). Set `INGEST_ENABLED=true` only if not using NiFi ingest.
