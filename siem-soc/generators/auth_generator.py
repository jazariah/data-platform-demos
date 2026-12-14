#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["kafka-python>=2.0"]
# ///
"""
Auth event generator for the siem-soc demo.

Emits Windows Security 4624/4625/4672 and Linux sshd-shaped authentication
events to Kafka topic `soc.auth`. Mostly successful logons from internal IPs.
A handful of failures per minute for realism. No successful external-source
privileged logons in the background — that's what inject_attack.py adds.

Payload shape:
  {
    "event_id":   "au-0000789",
    "ingest_ts":  "2026-08-14T10:22:31.123Z",
    "event_type": "logon_success" | "logon_failed" | "priv_use",
    "user":       "svc_backup",
    "host":       "srv-web-01",
    "source_ip":  "203.0.113.42",
    "logon_type": 10,                      # windows: 2 interactive, 3 network,
                                           #          10 remote_interactive
    "is_privileged": true,
    "os_family":  "linux" | "windows"
  }
"""

from __future__ import annotations

import argparse
import json
import random
import signal
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _entities import (   # noqa: E402
    INTERNAL_ASSETS,
    IDENTITIES,
    USER_IDS,
    EXTERNAL_CLEAN_IPS,
)

from kafka import KafkaProducer   # noqa: E402

SEED = 20260816
DEFAULT_BOOTSTRAP = "localhost:9092"
TOPIC = "soc.auth"

# Precompute lookups
HOST_TO_OS = {h: os_ for h, _ip, _crit, os_, _team in INTERNAL_ASSETS}
USER_TO_PRIV = {u: priv for u, _dep, priv, _stat in IDENTITIES}

# Internal client IPs (workstations) — most auths come from these
INTERNAL_CLIENT_IPS = [ip for h, ip, _c, _os, _t in INTERNAL_ASSETS if h.startswith("wks-")]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def make_event(rng: random.Random, event_num: int) -> dict:
    # Weight the event mix: mostly successful, ~8% failures, ~5% priv_use.
    r = rng.random()
    if r < 0.87:
        event_type = "logon_success"
    elif r < 0.95:
        event_type = "logon_failed"
    else:
        event_type = "priv_use"

    user = rng.choice(USER_IDS)
    host = rng.choice([h for h, *_ in INTERNAL_ASSETS])
    os_family = HOST_TO_OS[host]
    priv_level = USER_TO_PRIV[user]
    is_privileged = priv_level in ("admin", "elevated", "service")

    # Source IP:
    # - 90% internal client (workstation IP)
    # - 8% VPN-shaped clean external
    # - 2% localhost (services)
    if event_type == "logon_failed":
        # Failed logons: mostly internal (typos, expired passwords) with occasional external
        if rng.random() < 0.15:
            src_ip = rng.choice(EXTERNAL_CLEAN_IPS)[0]
        else:
            src_ip = rng.choice(INTERNAL_CLIENT_IPS)
    else:
        r2 = rng.random()
        if r2 < 0.90:
            src_ip = rng.choice(INTERNAL_CLIENT_IPS)
        elif r2 < 0.98:
            src_ip = rng.choice(EXTERNAL_CLEAN_IPS)[0]
        else:
            src_ip = "127.0.0.1"

    if os_family == "windows":
        # Windows logon types: 2 (interactive), 3 (network), 10 (remote interactive/RDP)
        logon_type = rng.choices([2, 3, 10], weights=[0.4, 0.5, 0.1])[0]
    else:
        logon_type = 3  # linux ssh is treated as "network" style

    return {
        "event_id":     f"au-{event_num:07d}",
        "ingest_ts":    now_iso(),
        "event_type":   event_type,
        "user":         user,
        "host":         host,
        "source_ip":    src_ip,
        "logon_type":   logon_type,
        "is_privileged": is_privileged,
        "os_family":    os_family,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Auth synthetic event producer")
    ap.add_argument("--bootstrap", default=DEFAULT_BOOTSTRAP,
                    help=f"Kafka bootstrap servers (default: {DEFAULT_BOOTSTRAP})")
    ap.add_argument("--rate", type=float, default=5.0,
                    help="events per second (default 5.0)")
    ap.add_argument("--count", type=int, default=0, help="events; 0 = forever")
    ap.add_argument("--seed", type=int, default=SEED, help="RNG seed")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    rng = random.Random(args.seed)
    producer = KafkaProducer(
        bootstrap_servers=args.bootstrap,
        value_serializer=lambda v: json.dumps(v).encode("utf-8"),
        key_serializer=lambda k: (k or "").encode("utf-8"),
        acks="all",
        linger_ms=50,
    )

    interval = 1.0 / max(args.rate, 0.01)
    stop = {"flag": False}

    def _sig(_signum, _frame):
        stop["flag"] = True
        print("\n[au] stopping…", file=sys.stderr)

    signal.signal(signal.SIGINT, _sig)
    signal.signal(signal.SIGTERM, _sig)

    print(f"[au] bootstrap={args.bootstrap} topic={TOPIC} rate={args.rate}/s",
          file=sys.stderr)

    emitted = 0
    while not stop["flag"] and (args.count == 0 or emitted < args.count):
        evt = make_event(rng, emitted)
        producer.send(TOPIC, key=f"{evt['user']}:{evt['host']}", value=evt)
        emitted += 1

        if not args.quiet and emitted % 25 == 0:
            priv_flag = " 🔑" if evt["is_privileged"] else ""
            print(f"  [{emitted:>6}] {evt['user']}@{evt['host']} "
                  f"from {evt['source_ip']} {evt['event_type']}{priv_flag}")

        time.sleep(interval)

    producer.flush(timeout=5)
    producer.close(timeout=5)
    print(f"[au] done. emitted={emitted}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
