#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["happybase>=1.2.0"]
# ///
"""
Seed HBase with the entity data the Flink Agent looks up during triage.

Three tables (all with rowkey = the entity identifier):

  assets       cf:info      hostname, criticality, os_family, owner, internal_ip

  identities   cf:info      user_id, department, privilege_level, employment_status

  threat_intel cf:info      ioc_type, source, confidence, first_seen

Idempotent: DROPs and recreates each table on every run. Safe to call from
scripts/up.sh — each run gets a clean seed with the exact entity set the
generators reference.

Talks to HBase over the Thrift API on port 9090 (published by the compose
stack). happybase is a thin Thrift wrapper — same client works against
CDP OpDB Thrift endpoint in production.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

# Make the shared _entities module importable
sys.path.insert(0, str(Path(__file__).parent.parent / "generators"))
from _entities import INTERNAL_ASSETS, IDENTITIES, THREAT_INTEL   # noqa: E402

import happybase   # noqa: E402


DEFAULT_HOST = "localhost"
DEFAULT_PORT = 9090
CONNECT_RETRIES = 30


def wait_for_thrift(host: str, port: int) -> happybase.Connection:
    """Retry the Thrift connection — HBase can take 20-40 sec to warm up
    even after the container reports healthy."""
    last_err: Exception | None = None
    for i in range(CONNECT_RETRIES):
        try:
            conn = happybase.Connection(host=host, port=port, timeout=5000)
            conn.tables()   # forces round-trip
            return conn
        except Exception as e:
            last_err = e
            if i == 0:
                print(f"[seed] waiting for HBase Thrift at {host}:{port} ", end="", flush=True)
            print(".", end="", flush=True)
            time.sleep(2)
    print()
    raise RuntimeError(f"HBase Thrift not reachable at {host}:{port} after "
                       f"{CONNECT_RETRIES} attempts: {last_err}")


def recreate_table(conn: happybase.Connection, name: str, families: dict) -> None:
    if name.encode() in conn.tables():
        conn.disable_table(name)
        conn.delete_table(name)
    conn.create_table(name, families)


def seed_assets(conn: happybase.Connection) -> int:
    recreate_table(conn, "assets", {"info": dict()})
    t = conn.table("assets")
    with t.batch() as b:
        for hostname, ip, criticality, os_family, owner in INTERNAL_ASSETS:
            b.put(hostname.encode(), {
                b"info:hostname":    hostname.encode(),
                b"info:internal_ip": ip.encode(),
                b"info:criticality": criticality.encode(),
                b"info:os_family":   os_family.encode(),
                b"info:owner":       owner.encode(),
            })
    return len(INTERNAL_ASSETS)


def seed_identities(conn: happybase.Connection) -> int:
    recreate_table(conn, "identities", {"info": dict()})
    t = conn.table("identities")
    with t.batch() as b:
        for user_id, department, privilege_level, employment_status in IDENTITIES:
            b.put(user_id.encode(), {
                b"info:user_id":           user_id.encode(),
                b"info:department":        department.encode(),
                b"info:privilege_level":   privilege_level.encode(),
                b"info:employment_status": employment_status.encode(),
            })
    return len(IDENTITIES)


def seed_threat_intel(conn: happybase.Connection) -> int:
    recreate_table(conn, "threat_intel", {"info": dict()})
    t = conn.table("threat_intel")
    with t.batch() as b:
        for ioc, ioc_type, source, confidence in THREAT_INTEL:
            b.put(ioc.encode(), {
                b"info:ioc_type":   ioc_type.encode(),
                b"info:source":     source.encode(),
                b"info:confidence": confidence.encode(),
            })
    return len(THREAT_INTEL)


def main() -> int:
    ap = argparse.ArgumentParser(description="Seed HBase for siem-soc demo")
    ap.add_argument("--host", default=os.getenv("HBASE_HOST", DEFAULT_HOST))
    ap.add_argument("--port", type=int, default=int(os.getenv("HBASE_THRIFT_PORT", DEFAULT_PORT)))
    args = ap.parse_args()

    conn = wait_for_thrift(args.host, args.port)
    print(f"[seed] connected to HBase Thrift at {args.host}:{args.port}")

    n_assets = seed_assets(conn)
    print(f"[seed] assets:       {n_assets}")
    n_ids = seed_identities(conn)
    print(f"[seed] identities:   {n_ids}")
    n_iocs = seed_threat_intel(conn)
    print(f"[seed] threat_intel: {n_iocs}")

    conn.close()
    print("[seed] done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
