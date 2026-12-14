#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["kafka-python>=2.0"]
# ///
"""
Endpoint (EDR/Sysmon-shaped) event generator for the siem-soc demo.

Emits process_create / network_connect / file_write events to Kafka topic
`soc.endpoint` at a steady rate. Overwhelmingly benign background traffic
(cron jobs, nginx workers, chrome). Small chance of a mildly-suspicious
process to keep things interesting — but the real lateral-movement chain is
injected by scripts/inject_attack.py, not here.

Payload shape:
  {
    "event_id":       "ep-0000456",
    "ingest_ts":      "2026-08-14T10:22:31.123Z",
    "host":           "srv-web-01",
    "event_type":     "process_create" | "network_connect" | "file_write",
    "process":        "sshd",
    "parent_process": "systemd",
    "cmdline":        "/usr/sbin/sshd -D",
    "user":           "root",
    "hash_sha256":    "abc123...",     # only for process_create
    "remote_ip":      "10.0.1.15",     # only for network_connect
    "remote_port":    22               # only for network_connect
  }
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
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _entities import (   # noqa: E402
    INTERNAL_HOSTS,
    INTERNAL_IPS,
    USER_IDS,
    BENIGN_PROCESSES,
    SUSPICIOUS_PROCESSES,
)

from kafka import KafkaProducer   # noqa: E402

SEED = 20260815
DEFAULT_BOOTSTRAP = "localhost:9092"
TOPIC = "soc.endpoint"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def fake_hash(seed: str) -> str:
    return hashlib.sha256(seed.encode()).hexdigest()


def make_event(rng: random.Random, event_num: int) -> dict:
    host = rng.choice(INTERNAL_HOSTS)
    event_type = rng.choices(
        ["process_create", "network_connect", "file_write"],
        weights=[0.5, 0.35, 0.15],
    )[0]
    user = rng.choice(USER_IDS)

    base = {
        "event_id":  f"ep-{event_num:07d}",
        "ingest_ts": now_iso(),
        "host":      host,
        "event_type": event_type,
        "user":      user,
    }

    if event_type == "process_create":
        # 3% mildly-suspicious background noise (still not the attack)
        if rng.random() < 0.03:
            proc, cmdline = rng.choice(SUSPICIOUS_PROCESSES)
        else:
            proc = rng.choice(BENIGN_PROCESSES)
            cmdline = f"/usr/bin/{proc}" if not proc.endswith(".exe") else f"C:\\Windows\\System32\\{proc}"
        base.update({
            "process":        proc,
            "parent_process": rng.choice(["systemd", "explorer.exe", "sshd", "svchost.exe", "init"]),
            "cmdline":        cmdline,
            "hash_sha256":    fake_hash(f"{proc}-{host}-{event_num}"),
        })

    elif event_type == "network_connect":
        remote_ip = rng.choice(INTERNAL_IPS + ["8.8.8.8", "1.1.1.1", "52.94.10.15"])
        base.update({
            "process":        rng.choice(BENIGN_PROCESSES),
            "parent_process": "systemd",
            "cmdline":        "",
            "remote_ip":      remote_ip,
            "remote_port":    rng.choice([53, 80, 443, 22, 5432, 3306]),
        })

    else:   # file_write
        base.update({
            "process":        rng.choice(BENIGN_PROCESSES),
            "parent_process": rng.choice(["systemd", "explorer.exe"]),
            "cmdline":        "",
            "file_path":      rng.choice([
                "/var/log/syslog", "/tmp/build.log",
                "C:\\Users\\Public\\report.docx",
                "/etc/motd", "/var/spool/cron/root",
            ]),
            "bytes_written":  rng.randint(64, 65536),
        })

    return base


def main() -> int:
    ap = argparse.ArgumentParser(description="Endpoint synthetic event producer")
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
        print("\n[ep] stopping…", file=sys.stderr)

    signal.signal(signal.SIGINT, _sig)
    signal.signal(signal.SIGTERM, _sig)

    print(f"[ep] bootstrap={args.bootstrap} topic={TOPIC} rate={args.rate}/s",
          file=sys.stderr)

    emitted = 0
    while not stop["flag"] and (args.count == 0 or emitted < args.count):
        evt = make_event(rng, emitted)
        producer.send(TOPIC, key=evt["host"], value=evt)
        emitted += 1

        if not args.quiet and emitted % 25 == 0:
            summary = evt.get("process") or evt.get("file_path", "")
            print(f"  [{emitted:>6}] {evt['host']}/{evt['user']} "
                  f"{evt['event_type']} {summary}")

        time.sleep(interval)

    producer.flush(timeout=5)
    producer.close(timeout=5)
    print(f"[ep] done. emitted={emitted}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
