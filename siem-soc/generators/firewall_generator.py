#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["kafka-python>=2.0"]
# ///
"""
Firewall event generator for the siem-soc demo.

Emits pfSense/Palo-shaped JSON records to Kafka topic `soc.firewall` at a
steady rate. Mostly benign traffic (allowed connections to standard services),
with an occasional suspicious rule hit to keep the map interesting.

Payload shape:
  {
    "event_id":  "fw-0000123",
    "ingest_ts": "2026-08-14T10:22:31.123Z",
    "src_ip":    "203.0.113.42",
    "src_geo":   {"country": "RU", "lat": 55.75, "lon": 37.62},
    "dst_ip":    "10.0.1.15",
    "dst_port":  22,
    "protocol":  "tcp",
    "action":    "allow" | "deny",
    "bytes":     4096,
    "rule_id":   "R-fw-external-ssh"
  }

Deterministic — same SEED → same event stream.

Run:
  uv run generators/firewall_generator.py                # 5 eps forever
  uv run generators/firewall_generator.py --rate 10 --count 500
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

# Make _entities importable regardless of CWD
sys.path.insert(0, str(Path(__file__).parent))
from _entities import (   # noqa: E402
    INTERNAL_IPS,
    EXTERNAL_CLEAN_IPS,
    EXTERNAL_IPS,
    COMMON_PORTS,
)

from kafka import KafkaProducer   # noqa: E402

SEED = 20260814                    # different from streaming-fraud's seed
DEFAULT_BOOTSTRAP = "localhost:9092"
TOPIC = "soc.firewall"

FIREWALL_RULES = [
    ("R-fw-web-in",           "allow",  [80, 443, 8080, 8443]),
    ("R-fw-mail-in",          "allow",  [25, 465, 587, 993]),
    ("R-fw-vpn-in",           "allow",  [1194, 500, 4500]),
    ("R-fw-egress-web",       "allow",  [80, 443]),
    ("R-fw-external-ssh",     "allow",  [22]),      # allowed via jumphost only
    ("R-fw-default-deny",     "deny",   []),
]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def make_event(rng: random.Random, event_num: int) -> dict:
    """Build one firewall event.

    ~85% benign egress or ingress on standard ports.
    ~10% inbound to internal from clean external IP (web/mail traffic).
    ~5% denied — external hitting a closed port (the noise floor)."""
    r = rng.random()

    if r < 0.85:
        # Benign: internal → external (egress web/mail), or external clean → internal web
        if rng.random() < 0.5:
            src_ip = rng.choice(INTERNAL_IPS)
            src_country, src_lat, src_lon = "US", 39.0, -95.0   # internal, use approx center
            dst_ext = rng.choice(EXTERNAL_CLEAN_IPS)
            dst_ip = dst_ext[0]
            dst_port = rng.choice([80, 443])
            rule_id = "R-fw-egress-web"
            action = "allow"
        else:
            src_ext = rng.choice(EXTERNAL_CLEAN_IPS)
            src_ip = src_ext[0]
            src_country, src_lat, src_lon = src_ext[1], src_ext[2], src_ext[3]
            dst_ip = rng.choice(INTERNAL_IPS)
            dst_port = rng.choice([80, 443, 25, 993])
            rule_id = "R-fw-web-in" if dst_port in (80, 443, 8080, 8443) else "R-fw-mail-in"
            action = "allow"
        protocol = "tcp"
        # log-normal-ish bytes for realism
        bytes_transferred = int(rng.lognormvariate(7.5, 1.2))
    elif r < 0.95:
        # Suspicious background noise: known-bad external IP hitting closed port
        # (denied — but the map will show a red dot briefly)
        candidates = [row for row in EXTERNAL_IPS if row[4] != "clean"]
        src_ext = rng.choice(candidates)
        src_ip = src_ext[0]
        src_country, src_lat, src_lon = src_ext[1], src_ext[2], src_ext[3]
        dst_ip = rng.choice(INTERNAL_IPS)
        dst_port = rng.choice([23, 445, 3306, 5432, 3389])
        rule_id = "R-fw-default-deny"
        action = "deny"
        protocol = "tcp"
        bytes_transferred = rng.randint(40, 200)
    else:
        # UDP DNS or NTP — always allowed, benign
        src_ip = rng.choice(INTERNAL_IPS)
        src_country, src_lat, src_lon = "US", 39.0, -95.0
        dst_ext = rng.choice(EXTERNAL_CLEAN_IPS)
        dst_ip = dst_ext[0]
        dst_port = rng.choice([53, 123])
        rule_id = "R-fw-egress-web"
        action = "allow"
        protocol = "udp"
        bytes_transferred = rng.randint(60, 400)

    return {
        "event_id":  f"fw-{event_num:07d}",
        "ingest_ts": now_iso(),
        "src_ip":    src_ip,
        "src_geo":   {"country": src_country, "lat": src_lat, "lon": src_lon},
        "dst_ip":    dst_ip,
        "dst_port":  dst_port,
        "protocol":  protocol,
        "action":    action,
        "bytes":     bytes_transferred,
        "rule_id":   rule_id,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Firewall synthetic event producer")
    ap.add_argument("--bootstrap", default=DEFAULT_BOOTSTRAP,
                    help=f"Kafka bootstrap servers (default: {DEFAULT_BOOTSTRAP})")
    ap.add_argument("--rate", type=float, default=5.0,
                    help="events per second (default 5.0)")
    ap.add_argument("--count", type=int, default=0,
                    help="events to emit; 0 = run forever")
    ap.add_argument("--seed", type=int, default=SEED, help="RNG seed")
    ap.add_argument("--quiet", action="store_true", help="suppress per-event stdout")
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
        print("\n[fw] stopping…", file=sys.stderr)

    signal.signal(signal.SIGINT, _sig)
    signal.signal(signal.SIGTERM, _sig)

    print(f"[fw] bootstrap={args.bootstrap} topic={TOPIC} rate={args.rate}/s",
          file=sys.stderr)

    emitted = 0
    while not stop["flag"] and (args.count == 0 or emitted < args.count):
        evt = make_event(rng, emitted)
        # Key by dst_ip so events for one host land on the same partition
        producer.send(TOPIC, key=evt["dst_ip"], value=evt)
        emitted += 1

        if not args.quiet and emitted % 25 == 0:
            print(f"  [{emitted:>6}] {evt['src_ip']} -> {evt['dst_ip']}:{evt['dst_port']} "
                  f"{evt['action']} ({evt['rule_id']})")

        time.sleep(interval)

    producer.flush(timeout=5)
    producer.close(timeout=5)
    print(f"[fw] done. emitted={emitted}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
