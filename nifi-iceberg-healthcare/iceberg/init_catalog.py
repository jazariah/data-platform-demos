"""Initialize Iceberg namespace and tables for the healthcare demo."""
import os
import time

import pyarrow as pa
from pyiceberg.catalog import load_catalog
from pyiceberg.exceptions import NamespaceAlreadyExistsError, TableAlreadyExistsError
from pyiceberg.schema import Schema
from pyiceberg.types import (
    BooleanType,
    DoubleType,
    IntegerType,
    LongType,
    NestedField,
    StringType,
    TimestampType,
)

CATALOG_URI = os.environ.get("ICEBERG_REST_URI", "http://iceberg-rest:8181")
WAREHOUSE = os.environ.get("CATALOG_WAREHOUSE", "s3://healthcare-warehouse/")
NAMESPACE = "healthcare"
CATALOG_NAME = "healthcare"


def wait_for_rest(max_attempts: int = 30) -> None:
    import requests

    for i in range(max_attempts):
        try:
            r = requests.get(f"{CATALOG_URI}/v1/config", timeout=2)
            if r.status_code < 500:
                print(f"Iceberg REST ready (attempt {i + 1})")
                return
        except Exception as e:
            print(f"Waiting for Iceberg REST... {e}")
        time.sleep(2)
    raise RuntimeError("Iceberg REST catalog did not become ready")


def get_catalog():
    return load_catalog(
        CATALOG_NAME,
        **{
            "uri": CATALOG_URI,
            "warehouse": WAREHOUSE,
            "s3.endpoint": os.environ.get("S3_ENDPOINT", "http://minio:9000"),
            "s3.path-style-access": "true",
            "s3.access-key-id": os.environ.get("AWS_ACCESS_KEY_ID", "minioadmin"),
            "s3.secret-access-key": os.environ.get("AWS_SECRET_ACCESS_KEY", "minioadmin"),
        },
    )


SCHEMAS = {
    "patient_encounters": Schema(
        NestedField(1, "encounter_id", StringType(), required=True),
        NestedField(2, "patient_id", StringType(), required=True),
        NestedField(3, "mrn", StringType(), required=False),
        NestedField(4, "event_id", StringType(), required=False),
        NestedField(5, "event_type", StringType(), required=False),
        NestedField(6, "message_type", StringType(), required=False),
        NestedField(7, "unit_id", StringType(), required=False),
        NestedField(8, "unit_name", StringType(), required=False),
        NestedField(9, "bed", StringType(), required=False),
        NestedField(10, "status", StringType(), required=False),
        NestedField(11, "attending", StringType(), required=False),
        NestedField(12, "acuity", IntegerType(), required=False),
        NestedField(13, "hospital_id", StringType(), required=False),
        NestedField(14, "event_timestamp", TimestampType(), required=True),
        NestedField(15, "ingested_at", TimestampType(), required=False),
    ),
    "patient_vitals": Schema(
        NestedField(1, "event_id", StringType(), required=True),
        NestedField(2, "patient_id", StringType(), required=True),
        NestedField(3, "encounter_id", StringType(), required=False),
        NestedField(4, "heart_rate_bpm", IntegerType(), required=False),
        NestedField(5, "spo2_pct", DoubleType(), required=False),
        NestedField(6, "systolic_bp", IntegerType(), required=False),
        NestedField(7, "diastolic_bp", IntegerType(), required=False),
        NestedField(8, "temperature_f", DoubleType(), required=False),
        NestedField(9, "respiratory_rate", IntegerType(), required=False),
        NestedField(10, "unit_id", StringType(), required=False),
        NestedField(11, "bed", StringType(), required=False),
        NestedField(12, "is_critical", BooleanType(), required=False),
        NestedField(13, "device_id", StringType(), required=False),
        NestedField(14, "event_timestamp", TimestampType(), required=True),
        NestedField(15, "ingested_at", TimestampType(), required=False),
    ),
    "medication_orders": Schema(
        NestedField(1, "order_id", StringType(), required=True),
        NestedField(2, "patient_id", StringType(), required=True),
        NestedField(3, "encounter_id", StringType(), required=False),
        NestedField(4, "event_id", StringType(), required=False),
        NestedField(5, "medication_name", StringType(), required=False),
        NestedField(6, "route", StringType(), required=False),
        NestedField(7, "dose", StringType(), required=False),
        NestedField(8, "action", StringType(), required=False),
        NestedField(9, "ordered_by", StringType(), required=False),
        NestedField(10, "pharmacy_verified", BooleanType(), required=False),
        NestedField(11, "interaction_check_passed", BooleanType(), required=False),
        NestedField(12, "unit_id", StringType(), required=False),
        NestedField(13, "event_timestamp", TimestampType(), required=True),
        NestedField(14, "ingested_at", TimestampType(), required=False),
    ),
    "clinical_alerts": Schema(
        NestedField(1, "alert_id", StringType(), required=True),
        NestedField(2, "patient_id", StringType(), required=True),
        NestedField(3, "encounter_id", StringType(), required=False),
        NestedField(4, "event_id", StringType(), required=False),
        NestedField(5, "alert_type", StringType(), required=False),
        NestedField(6, "severity", StringType(), required=False),
        NestedField(7, "message", StringType(), required=False),
        NestedField(8, "unit_id", StringType(), required=False),
        NestedField(9, "bed", StringType(), required=False),
        NestedField(10, "acknowledged", BooleanType(), required=False),
        NestedField(11, "escalation_level", IntegerType(), required=False),
        NestedField(12, "assigned_to", StringType(), required=False),
        NestedField(13, "event_timestamp", TimestampType(), required=True),
        NestedField(14, "ingested_at", TimestampType(), required=False),
    ),
    "patient_summary": Schema(
        NestedField(1, "patient_id", StringType(), required=True),
        NestedField(2, "mrn", StringType(), required=False),
        NestedField(3, "first_name", StringType(), required=False),
        NestedField(4, "last_name", StringType(), required=False),
        NestedField(5, "unit_id", StringType(), required=False),
        NestedField(6, "unit_name", StringType(), required=False),
        NestedField(7, "bed", StringType(), required=False),
        NestedField(8, "status", StringType(), required=False),
        NestedField(9, "acuity", IntegerType(), required=False),
        NestedField(10, "attending_physician", StringType(), required=False),
        NestedField(11, "admission_time", TimestampType(), required=False),
        NestedField(12, "last_vitals_critical", BooleanType(), required=False),
        NestedField(13, "active_alert_count", LongType(), required=False),
        NestedField(14, "updated_at", TimestampType(), required=True),
    ),
}


def create_tables(catalog) -> None:
    try:
        catalog.create_namespace(NAMESPACE)
        print(f"Created namespace: {NAMESPACE}")
    except NamespaceAlreadyExistsError:
        print(f"Namespace exists: {NAMESPACE}")

    for table_name, schema in SCHEMAS.items():
        identifier = f"{NAMESPACE}.{table_name}"
        try:
            catalog.create_table(identifier, schema=schema)
            print(f"Created table: {identifier}")
        except TableAlreadyExistsError:
            print(f"Table exists: {identifier}")


def seed_sample_data(catalog) -> None:
    """Insert minimal seed rows so dashboards have data before NiFi pipeline runs."""
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc)
    pa_ts = pa.timestamp("us", tz="UTC")

    encounters = pa.table(
        {
            "encounter_id": pa.array(["enc-demo-001"], type=pa.string()),
            "patient_id": pa.array(["pat-demo-001"], type=pa.string()),
            "mrn": pa.array(["MRN00000001"], type=pa.string()),
            "event_id": pa.array(["evt-seed-001"], type=pa.string()),
            "event_type": pa.array(["hl7_adt"], type=pa.string()),
            "message_type": pa.array(["ADT^A01"], type=pa.string()),
            "unit_id": pa.array(["ICU"], type=pa.string()),
            "unit_name": pa.array(["Intensive Care Unit"], type=pa.string()),
            "bed": pa.array(["ICU-01"], type=pa.string()),
            "status": pa.array(["admitted"], type=pa.string()),
            "attending": pa.array(["Dr. Smith"], type=pa.string()),
            "acuity": pa.array([4], type=pa.int32()),
            "hospital_id": pa.array(["MGH-001"], type=pa.string()),
            "event_timestamp": pa.array([now], type=pa_ts),
            "ingested_at": pa.array([now], type=pa_ts),
        }
    )

    try:
        tbl = catalog.load_table(f"{NAMESPACE}.patient_encounters")
        tbl.append(encounters)
        print("Seeded patient_encounters")
    except Exception as e:
        print(f"Seed encounters skipped: {e}")


def main():
    wait_for_rest()
    catalog = get_catalog()
    create_tables(catalog)
    seed_sample_data(catalog)
    print("Iceberg catalog initialization complete.")


if __name__ == "__main__":
    main()
