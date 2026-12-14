#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["kafka-python>=2.0"]
# ///
"""
FNOL synthetic-event producer for the streaming-fraud demo.

Emits First-Notice-of-Loss events to Kafka topic `fnol.raw` at a steady rate.
Ground-truth fraud pattern (~2% of events): the SAME worker files claims at
multiple employers within a short window — the pattern Flink SQL will detect.

Payload shape:
  {
    "event_id":         "evt-000123",
    "worker_ssn_hash":  "abc123def456",
    "worker_name":      "Alicia S.",
    "employer_id":      "EMP-042",
    "employer_name":    "SoCal Roofing LLC",
    "injury_type":      "sprain",
    "body_part":        "lower_back",
    "reported_at":      "2026-08-13T14:22:31Z",
    "adjuster_id":      "ADJ-07",
    "is_fraud_seed":    false           # ground truth (never shown in demo)
  }

Deterministic: same SEED → same event stream. Rate defaults to 5 events/sec
which is fast enough that the sliding-window alert lands within a beat but
slow enough to talk over.

Run:
  uv run generator/fnol_producer.py                     # default 5 eps forever
  uv run generator/fnol_producer.py --rate 10 --count 500
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import signal
import sys
import time
from datetime import datetime, timezone

from kafka import KafkaProducer

# --- constants -------------------------------------------------------------

SEED = 20260813
DEFAULT_BOOTSTRAP = "localhost:9092"
TOPIC = "fnol.raw"

# 100 employers — same shape as the Iceberg demo. Story coherence matters.
EMPLOYER_NAMES = [
    "SoCal Roofing LLC", "Bay Area Painters Inc", "Central Valley Trucking",
    "Golden Gate Excavation", "Sierra Carpentry Co", "Pacific Logistics",
    "Orange County HVAC", "SD Waste Services", "Napa Vineyard Ops",
    "Fresno Metal Works", "LA Restaurant Group", "SF Retail Partners",
    "Sacramento Cleaning Co", "Long Beach Marine Services", "Mojave Solar Install",
]
EMPLOYERS = [
    (f"EMP-{i:03d}", EMPLOYER_NAMES[i % len(EMPLOYER_NAMES)] + f" #{i//len(EMPLOYER_NAMES)+1}")
    for i in range(100)
]

# Worker pool. Small enough that repeats naturally happen; large enough that
# non-fraudulent overlap in a 5-min window is rare.
WORKER_FIRST = ["Alicia", "Marcus", "Priya", "Diego", "Sofia", "Jamal", "Chen",
                "Fatima", "Henrik", "Isabela", "Kwame", "Luca", "Mika", "Noor",
                "Oscar", "Rosa", "Sam", "Tomas", "Uma", "Valentina", "Wren",
                "Xochitl", "Yara", "Zane"]
WORKERS = [f"WKR-{i:03d}" for i in range(200)]

INJURY_TYPES = ["sprain", "strain", "laceration", "contusion", "fracture",
                "burn", "concussion", "back_injury"]
BODY_PARTS = ["lower_back", "shoulder_right", "shoulder_left", "wrist_right",
              "wrist_left", "knee_right", "knee_left", "ankle_right",
              "ankle_left", "head", "neck", "hand_right", "hand_left"]
ADJUSTERS = [f"ADJ-{i:02d}" for i in range(1, 21)]


def ssn_hash(worker_id: str) -> str:
    # Not real hashing — just a stable-looking token for demo aesthetics
    return hashlib.sha256(f"ssn-{worker_id}".encode()).hexdigest()[:16]


def make_event(rng: random.Random, event_num: int, fraud_seed: bool,
               fraud_worker: str | None = None) -> dict:
    """Build one FNOL event. If fraud_seed=True, use fraud_worker so the same
    worker shows up at multiple employers across sequential calls."""
    if fraud_seed and fraud_worker is not None:
        worker_id = fraud_worker
    else:
        worker_id = rng.choice(WORKERS)

    employer_id, employer_name = rng.choice(EMPLOYERS)
    first = WORKER_FIRST[hash(worker_id) % len(WORKER_FIRST)]
    return {
        "event_id":        f"evt-{event_num:07d}",
        "worker_ssn_hash": ssn_hash(worker_id),
        "worker_id":       worker_id,        # convenience for demo; not PII
        "worker_name":     f"{first} {worker_id[-3:]}",
        "employer_id":     employer_id,
        "employer_name":   employer_name,
        "injury_type":     rng.choice(INJURY_TYPES),
        "body_part":       rng.choice(BODY_PARTS),
        "reported_at":     datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "adjuster_id":     rng.choice(ADJUSTERS),
        "is_fraud_seed":   fraud_seed,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="FNOL synthetic event producer")
    ap.add_argument("--bootstrap", default=DEFAULT_BOOTSTRAP,
                    help=f"Kafka bootstrap servers (default: {DEFAULT_BOOTSTRAP})")
    ap.add_argument("--rate", type=float, default=5.0,
                    help="events per second (default 5.0)")
    ap.add_argument("--count", type=int, default=0,
                    help="number of events to emit; 0 = run forever")
    ap.add_argument("--fraud-rate", type=float, default=0.02,
                    help="fraction of events seeded as fraud (default 0.02)")
    ap.add_argument("--seed", type=int, default=SEED,
                    help="RNG seed for reproducibility")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress per-event stdout")
    args = ap.parse_args()

    rng = random.Random(args.seed)
    producer = KafkaProducer(
        bootstrap_servers=args.bootstrap,
        value_serializer=lambda v: json.dumps(v).encode("utf-8"),
        key_serializer=lambda k: (k or "").encode("utf-8"),
        acks="all",
        linger_ms=50,
    )

    # Fraud-seed state: when we decide to seed fraud, we emit the SAME worker
    # for the next N events (2 or 3) so they land in a window across
    # different employers. This is what the Flink query will catch.
    fraud_worker: str | None = None
    fraud_remaining = 0

    interval = 1.0 / max(args.rate, 0.01)
    stop = {"flag": False}

    def _sig(_signum, _frame):
        stop["flag"] = True
        print("\n[producer] stopping…", file=sys.stderr)

    signal.signal(signal.SIGINT, _sig)
    signal.signal(signal.SIGTERM, _sig)

    print(f"[producer] bootstrap={args.bootstrap} topic={TOPIC} "
          f"rate={args.rate}/s fraud_rate={args.fraud_rate}", file=sys.stderr)

    emitted = 0
    while not stop["flag"] and (args.count == 0 or emitted < args.count):
        # Decide fraud seeding
        if fraud_remaining == 0 and rng.random() < args.fraud_rate:
            fraud_worker = rng.choice(WORKERS)
            fraud_remaining = rng.choice([2, 3])   # emit 2-3 events for same worker

        seed_now = fraud_remaining > 0
        evt = make_event(rng, emitted, seed_now, fraud_worker)
        if seed_now:
            fraud_remaining -= 1
            if fraud_remaining == 0:
                fraud_worker = None

        producer.send(TOPIC, key=evt["worker_ssn_hash"], value=evt)
        emitted += 1

        if not args.quiet and (emitted % 25 == 0 or seed_now):
            tag = "  🚩 seeded" if seed_now else ""
            print(f"  [{emitted:>6}] {evt['worker_id']} → {evt['employer_id']} "
                  f"({evt['injury_type']}/{evt['body_part']}){tag}")

        time.sleep(interval)

    producer.flush(timeout=5)
    producer.close(timeout=5)
    print(f"[producer] done. emitted={emitted}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
