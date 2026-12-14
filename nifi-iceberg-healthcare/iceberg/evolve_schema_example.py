"""Example: add optional column to patient_vitals for schema evolution demo."""
import os

from pyiceberg.catalog import load_catalog
from pyiceberg.types import StringType

CATALOG_URI = os.environ.get("ICEBERG_REST_URI", "http://localhost:8181")
WAREHOUSE = os.environ.get("CATALOG_WAREHOUSE", "s3://healthcare-warehouse/")


def main():
    catalog = load_catalog(
        "healthcare",
        **{
            "uri": CATALOG_URI,
            "warehouse": WAREHOUSE,
            "s3.endpoint": os.environ.get("S3_ENDPOINT", "http://localhost:9000"),
            "s3.path-style-access": "true",
            "s3.access-key-id": os.environ.get("AWS_ACCESS_KEY_ID", "minioadmin"),
            "s3.secret-access-key": os.environ.get("AWS_SECRET_ACCESS_KEY", "minioadmin"),
        },
    )
    table = catalog.load_table("healthcare.patient_vitals")
    with table.update_schema() as update:
        update.add_column("waveform_quality", StringType(), doc="Schema evolution demo column")
    print("Added column: waveform_quality")


if __name__ == "__main__":
    main()
