from functools import lru_cache

from pyiceberg.catalog import load_catalog

from app.config import settings


@lru_cache
def get_catalog():
    return load_catalog(
        settings.catalog_name,
        **{
            "uri": settings.iceberg_rest_uri,
            "warehouse": settings.catalog_warehouse,
            "s3.endpoint": settings.s3_endpoint,
            "s3.path-style-access": "true",
            "s3.access-key-id": settings.aws_access_key_id,
            "s3.secret-access-key": settings.aws_secret_access_key,
        },
    )


def table_id(name: str) -> str:
    return f"{settings.namespace}.{name}"
