"""
DuckDB-over-Iceberg-parquet reader for the SOC console.

The Flink SQL job writes Iceberg tables into /warehouse/siem/. Rather than
introduce a real Iceberg catalog on the container side, we glob the parquet
files directly. This works because we only need *read* access and DuckDB
handles the parquet schema natively.

If the parquet directory doesn't exist yet (up.sh ran but no events flowed),
these functions return empty DataFrames so the dashboard renders instead of
crashing.
"""

from __future__ import annotations

import json
import os
import threading
import time
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

import duckdb
import pandas as pd
from kafka import KafkaConsumer

WAREHOUSE = Path(os.getenv("WAREHOUSE_PATH", "/warehouse"))
AUDIT_GLOB = WAREHOUSE / "siem" / "soc_audit"       / "data" / "*.parquet"
ALERTS_GLOB = WAREHOUSE / "siem" / "soc_alerts_hist" / "data" / "*.parquet"

KAFKA_BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP", "kafka:9094")
ALERTS_TOPIC = os.getenv("ALERTS_TOPIC", "soc.alerts")

# Iceberg / Flink writes many small files (one per checkpoint per subtask), so
# `data/*.parquet` grows unbounded. Reading all of them every render blocks the
# dashboard once file count crosses a few hundred. Two mitigations:
#   - Only scan the newest N files (covers our 30-min lookback comfortably).
#   - Cache the read for a couple seconds so the 4 downstream functions per
#     render share one scan instead of hammering the disk 4x.
NEWEST_FILES_TO_SCAN = int(os.getenv("DASHBOARD_NEWEST_FILES", "60"))
READ_CACHE_TTL_SEC = float(os.getenv("DASHBOARD_READ_CACHE_TTL", "2.0"))


# --- DuckDB reads (thread-safe, cached, newest-files-only) ------------------
# Streamlit runs each script rerun on its own thread. A single DuckDBPyConnection
# is NOT thread-safe for concurrent .execute() — the C extension will segfault
# (exit 139). We open a fresh in-memory connection per call and rely on the
# TTL cache below to keep the actual read cost low.

_read_cache: dict[str, tuple[float, pd.DataFrame]] = {}
_read_cache_lock = threading.Lock()


def _newest_parquet_files(dir_path: Path, n: int) -> list[str]:
    """Return the N newest .parquet paths (by mtime) as strings for DuckDB."""
    try:
        files = [p for p in dir_path.iterdir() if p.suffix == ".parquet"]
    except FileNotFoundError:
        return []
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return [str(p) for p in files[:n]]


def _read_or_empty(glob_path: Path) -> pd.DataFrame:
    """Read the newest N parquet files under the glob's parent dir.

    Cached for READ_CACHE_TTL_SEC so the 4+ downstream functions per Streamlit
    render share one physical scan instead of re-scanning the directory each
    time. Falls back to an empty DataFrame if the directory doesn't exist yet."""
    parent = glob_path.parent
    key = str(parent)
    now = time.time()

    with _read_cache_lock:
        hit = _read_cache.get(key)
        if hit and (now - hit[0]) < READ_CACHE_TTL_SEC:
            return hit[1]

    if not parent.exists():
        df = pd.DataFrame()
    else:
        files = _newest_parquet_files(parent, NEWEST_FILES_TO_SCAN)
        if not files:
            df = pd.DataFrame()
        else:
            try:
                # DuckDB accepts a list literal for read_parquet — this is much
                # cheaper than a wildcard over hundreds of tiny files.
                with duckdb.connect(":memory:") as con:
                    df = con.execute(
                        "SELECT * FROM read_parquet(?)",
                        [files],
                    ).df()
            except Exception:
                df = pd.DataFrame()

    with _read_cache_lock:
        _read_cache[key] = (now, df)
    return df


# --- Audit reads (Iceberg parquet) ------------------------------------------

def recent_events(seconds: int = 60) -> pd.DataFrame:
    """Return events from the last N seconds, newest first.

    Columns: event_id, ingest_ts, source_topic, signal_category, host, user,
             source_ip, src_country, src_lat, src_lon, dst_port, process, cmdline.
    """
    df = _read_or_empty(AUDIT_GLOB)
    if df.empty:
        return df
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(seconds=seconds)
    # DuckDB parses ingest_ts as tz-aware
    df = df[df["ingest_ts"] >= cutoff]
    return df.sort_values("ingest_ts", ascending=False).reset_index(drop=True)


def rolling_event_rate(minutes: int = 30, bucket_sec: int = 30) -> pd.DataFrame:
    """Return event counts binned by (bucket, source_topic) for the last N min."""
    df = _read_or_empty(AUDIT_GLOB)
    if df.empty:
        return df
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(minutes=minutes)
    df = df[df["ingest_ts"] >= cutoff].copy()
    if df.empty:
        return df
    df["bucket"] = df["ingest_ts"].dt.floor(f"{bucket_sec}s")
    return (df.groupby(["bucket", "source_topic"], observed=True)
              .size()
              .reset_index(name="events"))


def kpi_snapshot(window_seconds: int = 60) -> dict:
    """Return snapshot metrics for the KPI tiles."""
    df = _read_or_empty(AUDIT_GLOB)
    alerts = _read_or_empty(ALERTS_GLOB)
    now = datetime.now(timezone.utc)

    if df.empty:
        events_per_sec = 0.0
    else:
        recent = df[df["ingest_ts"] >= now - timedelta(seconds=window_seconds)]
        events_per_sec = len(recent) / window_seconds

    if alerts.empty:
        alerts_last_5m = 0
        critical_open = 0
        latest_alert_ts = None
    else:
        recent_alerts = alerts[alerts["window_end"] >= now - timedelta(minutes=5)]
        alerts_last_5m = len(recent_alerts)
        critical_open = int((alerts["severity"] == "CRITICAL").sum())
        latest_alert_ts = alerts["window_end"].max()

    return {
        "events_per_sec":   events_per_sec,
        "alerts_last_5m":   alerts_last_5m,
        "critical_open":    critical_open,
        "latest_alert_ts":  latest_alert_ts,
    }


def attack_map_points(seconds: int = 300) -> pd.DataFrame:
    """Return src_country/src_lat/src_lon for firewall events in the last N sec.

    Row per source_ip. severity color chosen by whether the src_ip appears in
    any recent alert."""
    df = _read_or_empty(AUDIT_GLOB)
    if df.empty:
        return df
    now = datetime.now(timezone.utc)
    df = df[
        (df["ingest_ts"] >= now - timedelta(seconds=seconds))
        & (df["source_topic"] == "firewall")
        & df["src_lat"].notna()
        & df["src_lon"].notna()
    ]
    if df.empty:
        return df
    # Aggregate: one row per src_ip w/ event count + worst signal category
    grouped = (df.groupby(["source_ip", "src_country", "src_lat", "src_lon"], observed=True)
                 .agg(events=("event_id", "count"),
                      worst_signal=("signal_category",
                                    lambda s: "external_ingress" if "external_ingress" in s.values
                                    else ("external_deny" if "external_deny" in s.values
                                          else "benign_traffic")))
                 .reset_index())
    return grouped


def recent_alerts(limit: int = 20) -> pd.DataFrame:
    """Return the most recent triaged alerts. Iceberg for history, plus a
    Kafka peek so freshly-fired alerts show up before the next checkpoint."""
    hist = _read_or_empty(ALERTS_GLOB)
    live = _peek_live_alerts()

    frames = [f for f in (hist, live) if not f.empty]
    if not frames:
        return pd.DataFrame()

    df = pd.concat(frames, ignore_index=True)
    # De-dupe on (host, window_end) — the upsert-kafka topic re-emits keys
    if "host" in df.columns and "window_end" in df.columns:
        df = df.sort_values("window_end", ascending=False)
        df = df.drop_duplicates(subset=["host", "window_end"], keep="first")
    return df.head(limit).reset_index(drop=True)


# --- Kafka peek (for near-real-time alerts) ---------------------------------

@lru_cache(maxsize=1)
def _kafka_consumer() -> KafkaConsumer:
    return KafkaConsumer(
        ALERTS_TOPIC,
        bootstrap_servers=KAFKA_BOOTSTRAP,
        auto_offset_reset="earliest",
        enable_auto_commit=False,
        consumer_timeout_ms=100,
        value_deserializer=lambda b: json.loads(b.decode("utf-8")),
    )


def _peek_live_alerts(max_messages: int = 200) -> pd.DataFrame:
    """Drain up to N recent messages from soc.alerts. Non-blocking.

    Iceberg only sees alerts after Flink's next checkpoint (~30s). Kafka has
    them within milliseconds. Reading both gives the dashboard 'immediately-live'
    feel."""
    try:
        c = _kafka_consumer()
        # rewind lightly — poll from earliest each render, take latest N
        rows: list[dict] = []
        for _ in range(max_messages):
            try:
                msg = next(c)
                rows.append(msg.value)
            except StopIteration:
                break
        if not rows:
            return pd.DataFrame()
        df = pd.DataFrame(rows)
        # Normalize window_end/window_start to datetime if strings
        for col in ("window_end", "window_start"):
            if col in df.columns:
                df[col] = pd.to_datetime(df[col], errors="coerce", utc=True)
        return df
    except Exception:
        return pd.DataFrame()
