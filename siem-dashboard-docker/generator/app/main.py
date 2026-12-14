"""
Bootstrap index template and continuously bulk-index synthetic security logs.
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from opensearchpy import OpenSearch
from opensearchpy.helpers import bulk

from .simulator import generate_batch

# Tunables via environment (set in docker-compose)
OPENSEARCH_URL = os.environ.get("OPENSEARCH_URL", "http://localhost:9200").rstrip("/")
INDEX_PREFIX = os.environ.get("INDEX_PREFIX", "security-logs")
BATCH_SIZE = int(os.environ.get("BATCH_SIZE", "100"))
FLUSH_INTERVAL_SEC = float(os.environ.get("FLUSH_INTERVAL_SEC", "2.0"))

def resolve_template_path() -> Path:
    env = os.environ.get("INDEX_TEMPLATE_PATH")
    if env:
        return Path(env)
    here = Path(__file__).resolve()
    candidates = [
        Path("/app/config/index-template.json"),
        here.parents[2] / "config" / "index-template.json",
    ]
    for p in candidates:
        if p.is_file():
            return p
    return candidates[0]


TEMPLATE_PATH = resolve_template_path()


def _client() -> OpenSearch:
    host = OPENSEARCH_URL.replace("http://", "").replace("https://", "")
    if ":" in host:
        hostname, port_s = host.rsplit(":", 1)
        port = int(port_s)
    else:
        hostname, port = host, 9200
    return OpenSearch(
        hosts=[{"host": hostname, "port": port, "scheme": "http"}],
        http_compress=True,
        use_ssl=False,
        verify_certs=False,
        ssl_show_warn=False,
        timeout=60,
        max_retries=3,
        retry_on_timeout=True,
    )


def wait_for_cluster(client: OpenSearch, timeout_sec: float = 180.0) -> None:
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        try:
            health = client.cluster.health(wait_for_status="yellow", request_timeout=10)
            status = health.get("status")
            if status in ("green", "yellow"):
                print(f"OpenSearch cluster status: {status}", flush=True)
                return
        except Exception as e:  # noqa: BLE001 — demo startup polling
            print(f"Waiting for OpenSearch… ({e})", flush=True)
            time.sleep(3)
    print("ERROR: OpenSearch did not become ready in time.", flush=True)
    sys.exit(1)


def ensure_index_template(client: OpenSearch) -> None:
    if not TEMPLATE_PATH.is_file():
        print(f"WARNING: template file missing at {TEMPLATE_PATH}, skipping template install.", flush=True)
        return
    body = json.loads(TEMPLATE_PATH.read_text())
    client.indices.put_index_template(name="security-logs-template", body=body)
    print("Installed index template: security-logs-template", flush=True)


def daily_index_name() -> str:
    day = datetime.now(timezone.utc).strftime("%Y.%m.%d")
    return f"{INDEX_PREFIX}-{day}"


def bulk_actions(docs: list[dict[str, Any]], index_name: str) -> Iterator[dict[str, Any]]:
    for doc in docs:
        yield {"_index": index_name, "_source": doc}


def run() -> None:
    print(f"Connecting to {OPENSEARCH_URL} …", flush=True)
    client = _client()
    wait_for_cluster(client)
    ensure_index_template(client)

    while True:
        index_name = daily_index_name()
        docs = generate_batch(BATCH_SIZE)
        try:
            success, errors = bulk(
                client,
                bulk_actions(docs, index_name),
                raise_on_error=False,
                refresh=False,
            )
            if errors:
                print(f"Bulk indexing reported errors: {errors[:3]}…", flush=True)
            print(f"Indexed {success} docs → {index_name}", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"Bulk failure: {e}", flush=True)
            time.sleep(5)
            continue
        time.sleep(FLUSH_INTERVAL_SEC)


if __name__ == "__main__":
    run()
