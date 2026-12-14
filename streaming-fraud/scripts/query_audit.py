#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["duckdb>=1.0"]
# ///
"""
Query the Iceberg audit table for the demo's "so-what" beat.

Flink writes to a local Hadoop-catalog Iceberg warehouse at
data/warehouse/claims/fnol_audit/. This script scans the parquet data files
directly with DuckDB — no PyIceberg or Iceberg-Java runtime needed on the
host.

For a demo this is the honest simplification: the audience sees "here's the
data queryable with SQL". In production you'd point Impala / Hive / SSB / a
CDP SQL engine at the Iceberg catalog and get the same table with snapshot
isolation and time-travel; we don't need those to make the point.
"""

from __future__ import annotations

import sys
from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent
DATA_DIR = HERE.parent / "data" / "warehouse" / "claims" / "fnol_audit" / "data"


def main() -> int:
    if not DATA_DIR.exists():
        print(f"audit data directory not found at {DATA_DIR}", file=sys.stderr)
        print("  → is the Flink job running? has it checkpointed yet? (30s intervals)",
              file=sys.stderr)
        return 1

    parquet_glob = str(DATA_DIR / "*.parquet")
    con = duckdb.connect(":memory:")

    total = con.execute(
        f"SELECT COUNT(*) FROM read_parquet('{parquet_glob}')"
    ).fetchone()[0]

    print(f"\n=== fnol_audit ({total:,} events audited) ===\n")

    if total == 0:
        print("(no rows yet — wait ~30 sec after producer starts for the first checkpoint)")
        return 0

    print("─── Top workers by distinct employers (this is the fraud signal) ───")
    print(con.execute(f"""
        SELECT worker_id,
               COUNT(*)                       AS events,
               COUNT(DISTINCT employer_id)    AS distinct_employers
        FROM read_parquet('{parquet_glob}')
        GROUP BY worker_id
        ORDER BY distinct_employers DESC, events DESC
        LIMIT 10
    """).df().to_string(index=False))
    print()

    print("─── Recent events ───")
    print(con.execute(f"""
        SELECT reported_at, worker_id, employer_id, injury_type, body_part
        FROM read_parquet('{parquet_glob}')
        ORDER BY reported_at DESC
        LIMIT 15
    """).df().to_string(index=False))
    print()

    print("─── All ground-truth-seeded fraud events (is_fraud_seed = true) ───")
    print(con.execute(f"""
        SELECT reported_at, worker_id, employer_id, event_id
        FROM read_parquet('{parquet_glob}')
        WHERE is_fraud_seed = true
        ORDER BY reported_at
    """).df().to_string(index=False))
    print()

    return 0


if __name__ == "__main__":
    sys.exit(main())
