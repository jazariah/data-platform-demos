from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    iceberg_rest_uri: str = "http://iceberg-rest:8181"
    catalog_name: str = "healthcare"
    catalog_warehouse: str = "s3://healthcare-warehouse/"
    namespace: str = "healthcare"
    s3_endpoint: str = "http://minio:9000"
    aws_access_key_id: str = "minioadmin"
    aws_secret_access_key: str = "minioadmin"
    aws_region: str = "us-east-1"
    generator_url: str = "http://generator:8090"
    ingest_enabled: bool = False
    ingest_poll_interval: float = 2.0
    ingest_batch_size: int = 50

    class Config:
        env_file = ".env"


settings = Settings()
