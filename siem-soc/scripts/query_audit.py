#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["duckdb>=1.1", "pandas>=2.2"]
# ///
"""
Query the Iceberg audit tables via DuckDB.

The Flink SQL job writes:
  data/warehouse/siem/soc_audit/data/*.parquet         (every event)
  data/warehouse/siem/soc_alerts_hist/data/*.parquet   (every alert)

Rather than register an Iceberg catalog on the Mac, we glob the parquet
directly — enough for demo queries. Same-shape DuckDB queries also run
against Iceberg-on-Impala in the CDP port, just swap read_parquet for
SELECT FROM the Impala catalog.

Examples:
  uv run scripts/query_audit.py --last 5m
  uv run scripts/query_audit.py --top-hosts --last 30m
  uv run scripts/query_audit.py --alerts
  uv run scripts/query_audit.py --kill-chain srv-web-01
"""

from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import duckdb
import pandas as pd


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WAREHOUSE = ROOT / "data" / "warehouse"

AUDIT_GLOB  = f"{WAREHOUSE}/siem/soc_audit/data/*.parquet"
ALERTS_GLOB = f"{WAREHOUSE}/siem/soc_alerts_hist/data/*.parquet"


def parse_duration(s: str) -> timedelta:
    """`5m`, `30m`, `2h`, `1d` → timedelta."""
    m = re.fullmatch(r"(\d+)\s*([smhd])", s)
    if not m:
        raise ValueError(f"bad duration: {s!r}")
    n, unit = int(m.group(1)), m.group(2)
    return {"s": timedelta(seconds=n),
            "m": timedelta(minutes=n),
            "h": timedelta(hours=n),
            "d": timedelta(days=n)}[unit]


def cutoff_ts(dur: timedelta) -> str:
    """ISO timestamp for the SQL WHERE clause."""
    return (datetime.now(timezone.utc) - dur).isoformat()


def query_recent_events(con: duckdb.DuckDBPyConnection, last: str, limit: int) -> pd.DataFrame:
    dur = parse_duration(last)
    return con.execute(f"""
        SELECT
            ingest_ts,
            source_topic,
            signal_category,
            host,
            "user",
            source_ip,
            process,
            substring(cmdline, 1, 60) AS cmdline
        FROM read_parquet('{AUDIT_GLOB}')
        WHERE ingest_ts >= TIMESTAMPTZ '{cutoff_ts(dur)}'
        ORDER BY ingest_ts DESC
        LIMIT ?
    """, [limit]).df()


def query_top_hosts(con: duckdb.DuckDBPyConnection, last: str) -> pd.DataFrame:
    dur = parse_duration(last)
    return con.execute(f"""
        SELECT
            host,
            COUNT(*)                                             AS events,
            COUNT(*) FILTER (WHERE signal_category IN
                ('external_ingress', 'priv_auth_success', 'suspicious_process'))
                                                                 AS attack_signals,
            COUNT(DISTINCT signal_category)                      AS distinct_signal_types
        FROM read_parquet('{AUDIT_GLOB}')
        WHERE ingest_ts >= TIMESTAMPTZ '{cutoff_ts(dur)}'
          AND host IS NOT NULL
        GROUP BY host
        ORDER BY attack_signals DESC, events DESC
        LIMIT 15
    """).df()


def query_alerts(con: duckdb.DuckDBPyConnection, last: str) -> pd.DataFrame:
    dur = parse_duration(last)
    return con.execute(f"""
        SELECT
            window_end,
            host,
            "user",
            source_ip,
            severity,
            signal_count,
            signal_categories,
            substring(alert_reason, 1, 100) AS alert_reason
        FROM read_parquet('{ALERTS_GLOB}')
        WHERE window_end >= TIMESTAMPTZ '{cutoff_ts(dur)}'
        ORDER BY window_end DESC
        LIMIT 50
    """).df()


def query_kill_chain(con: duckdb.DuckDBPyConnection, host: str) -> pd.DataFrame:
    """The auditor's timeline: every event on a given host."""
    return con.execute(f"""
        SELECT
            ingest_ts,
            source_topic,
            signal_category,
            "user",
            source_ip,
            process,
            substring(cmdline, 1, 80) AS cmdline
        FROM read_parquet('{AUDIT_GLOB}')
        WHERE host = ?
        ORDER BY ingest_ts
    """, [host]).df()


def print_df(title: str, df: pd.DataFrame) -> None:
    print(f"\n=== {title} ===")
    if df.empty:
        print("  (no rows)")
        return
    # keep the terminal readable
    with pd.option_context("display.max_columns", None,
                            "display.width", 200,
                            "display.max_colwidth", 80):
        print(df.to_string(index=False))


def main() -> int:
    ap = argparse.ArgumentParser(description="Query the siem-soc Iceberg audit")
    ap.add_argument("--last", default="5m",
                    help="lookback window (e.g. 30s, 5m, 2h, 1d)")
    ap.add_argument("--limit", type=int, default=30, help="row cap for --events")
    ap.add_argument("--events", action="store_true",
                    help="recent events (default action)")
    ap.add_argument("--top-hosts", action="store_true",
                    help="hosts ranked by attack-signal count")
    ap.add_argument("--alerts", action="store_true",
                    help="triaged alerts")
    ap.add_argument("--kill-chain", metavar="HOST",
                    help="full timeline for one host")
    args = ap.parse_args()

    con = duckdb.connect(":memory:")

    # Default action if nothing specific requested
    if not any([args.events, args.top_hosts, args.alerts, args.kill_chain]):
        args.events = True

    try:
        if args.events:
            df = query_recent_events(con, args.last, args.limit)
            print_df(f"Recent events (last {args.last})", df)
        if args.top_hosts:
            df = query_top_hosts(con, args.last)
            print_df(f"Top hosts by attack signals (last {args.last})", df)
        if args.alerts:
            df = query_alerts(con, args.last)
            print_df(f"Alerts (last {args.last})", df)
        if args.kill_chain:
            df = query_kill_chain(con, args.kill_chain)
            print_df(f"Full timeline · host = {args.kill_chain}", df)
    except duckdb.IOException as e:
        print(f"[error] {e}", file=sys.stderr)
        print(f"  Hint: warehouse path is {WAREHOUSE}", file=sys.stderr)
        print( "  If it's empty, Flink hasn't written any Iceberg data yet.",
               file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
