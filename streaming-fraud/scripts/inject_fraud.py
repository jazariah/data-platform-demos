#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["kafka-python>=2.0"]
# ///
"""
Force the fraud pattern for the demo on demand.

Emits N (default 3) FNOL events for the SAME worker at 3 DIFFERENT employers,
one second apart. The Flink alert query will fire within a few seconds of
the last one being emitted.

Run this from a third terminal after the producer is already running.

Examples:
  uv run scripts/inject_fraud.py                       # WKR-042 across 3 employers
  uv run scripts/inject_fraud.py --worker WKR-100 --employers 4
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
import time
from datetime import datetime, timezone

from kafka import KafkaProducer

DEFAULT_BOOTSTRAP = "localhost:9092"
TOPIC = "fnol.raw"

INJURIES = ["sprain", "strain", "laceration", "back_injury"]
BODY_PARTS = ["lower_back", "shoulder_right", "wrist_left", "knee_right", "ankle_left"]
ADJUSTERS = [f"ADJ-{i:02d}" for i in range(1, 21)]


def ssn_hash(worker_id: str) -> str:
    return hashlib.sha256(f"ssn-{worker_id}".encode()).hexdigest()[:16]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bootstrap", default=DEFAULT_BOOTSTRAP)
    ap.add_argument("--worker", default="WKR-042",
                    help="worker id to file duplicate claims for")
    ap.add_argument("--employers", type=int, default=3,
                    help="how many distinct employers to file with")
    ap.add_argument("--gap", type=float, default=1.0,
                    help="seconds between injected events")
    args = ap.parse_args()

    rng = random.Random(hash(args.worker) & 0xFFFFFFFF)
    ssn = ssn_hash(args.worker)

    # Pick N distinct employer ids
    employers = rng.sample(range(100), args.employers)

    producer = KafkaProducer(
        bootstrap_servers=args.bootstrap,
        value_serializer=lambda v: json.dumps(v).encode("utf-8"),
        key_serializer=lambda k: (k or "").encode("utf-8"),
        acks="all",
    )

    print(f"[inject] worker={args.worker}  ssn_hash={ssn}")
    print(f"[inject] filing at {args.employers} employers, "
          f"{args.gap}s apart:")

    for i, eid in enumerate(employers):
        evt = {
            "event_id":        f"inject-{args.worker}-{i}-{int(time.time())}",
            "worker_ssn_hash": ssn,
            "worker_id":       args.worker,
            "worker_name":     f"Injected {args.worker[-3:]}",
            "employer_id":     f"EMP-{eid:03d}",
            "employer_name":   f"Fraud Demo Employer #{eid}",
            "injury_type":     rng.choice(INJURIES),
            "body_part":       rng.choice(BODY_PARTS),
            "reported_at":     datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "adjuster_id":     rng.choice(ADJUSTERS),
            "is_fraud_seed":   True,
        }
        producer.send(TOPIC, key=ssn, value=evt)
        print(f"  → EMP-{eid:03d}  ({evt['injury_type']}/{evt['body_part']})")
        producer.flush(timeout=5)
        if i < len(employers) - 1:
            time.sleep(args.gap)

    producer.close(timeout=5)
    print("[inject] done. Watch consume_alerts.sh — alert should fire within seconds.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
