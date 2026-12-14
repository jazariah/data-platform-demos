"""
Lightweight read-only API over OpenSearch for demos and scripts.
"""
from __future__ import annotations

import os
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from opensearchpy import OpenSearch

OPENSEARCH_URL = os.environ.get("OPENSEARCH_URL", "http://localhost:9200").rstrip("/")
INDEX_PATTERN = os.environ.get("INDEX_PATTERN", "security-logs-*")

app = FastAPI(title="Fake SIEM Alerts API", version="1.0.0")


def _client() -> OpenSearch:
    host = OPENSEARCH_URL.replace("http://", "").replace("https://", "")
    if ":" in host:
        hostname, port_s = host.rsplit(":", 1)
        port = int(port_s)
    else:
        hostname, port = host, 9200
    return OpenSearch(
        hosts=[{"host": hostname, "port": port, "scheme": "http"}],
        use_ssl=False,
        verify_certs=False,
        timeout=30,
    )


@app.get("/health")
def health() -> dict[str, str]:
    c = _client()
    c.cluster.health()
    return {"status": "ok", "opensearch": OPENSEARCH_URL}


@app.get("/alerts")
def alerts(
    min_score: int = Query(50, ge=0, le=100),
    size: int = Query(20, ge=1, le=100),
    severity: str | None = None,
) -> dict[str, Any]:
    """Return recent high-signal documents (threat_score threshold)."""
    must: list[dict[str, Any]] = [{"range": {"threat_score": {"gte": min_score}}}]
    if severity:
        must.append({"term": {"severity": severity}})
    body = {
        "size": size,
        "sort": [{"@timestamp": {"order": "desc"}}],
        "query": {"bool": {"must": must}},
    }
    try:
        resp = _client().search(index=INDEX_PATTERN, body=body)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=str(e)) from e
    hits = resp.get("hits", {}).get("hits", [])
    return {
        "total": resp.get("hits", {}).get("total", {}),
        "alerts": [{"_id": h["_id"], "_index": h["_index"], "_source": h["_source"]} for h in hits],
    }


@app.get("/hunt")
def hunt(
    q: str = Query(..., min_length=1, description="Simple query_string over message and usernames"),
    size: int = Query(50, ge=1, le=200),
) -> dict[str, Any]:
    """Ad-hoc hunt wrapper using query_string (demo-friendly)."""
    body = {
        "size": size,
        "sort": [{"@timestamp": {"order": "desc"}}],
        "query": {
            "query_string": {
                "query": q,
                "fields": ["message^2", "username", "hostname", "source_ip", "event_type"],
                "default_operator": "AND",
            }
        },
    }
    try:
        resp = _client().search(index=INDEX_PATTERN, body=body)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=str(e)) from e
    hits = resp.get("hits", {}).get("hits", [])
    return {
        "query": q,
        "hits": [{"_id": h["_id"], "_index": h["_index"], "_source": h["_source"]} for h in hits],
    }


@app.get("/watchlist/hits")
def watchlist_hits(size: int = Query(30, ge=1, le=100)) -> dict[str, Any]:
    body = {
        "size": size,
        "sort": [{"@timestamp": {"order": "desc"}}],
        "query": {"term": {"watchlist_hit": True}},
    }
    try:
        resp = _client().search(index=INDEX_PATTERN, body=body)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=str(e)) from e
    hits = resp.get("hits", {}).get("hits", [])
    return {"hits": [{"_id": h["_id"], "_source": h["_source"]} for h in hits]}
