#!/usr/bin/env python3
"""
Synthetic Data Generator
------------------------
Creates realistic insurance_claims and security_logs tables in DuckDB.

Run: python scripts/generate_data.py
Or:  docker compose run --rm data-init

Educational note: Synthetic data lets you demo fraud/security analytics
without real PII. Adjust row counts and distributions for your demos.
"""

import os
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

import duckdb

# Allow running from project root or scripts/
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DB_PATH = os.getenv("DATABASE_PATH", str(ROOT / "data" / "analytics.duckdb"))

# --- Realistic dimension values ---
US_STATES = [
    "TX", "CA", "FL", "NY", "IL", "PA", "OH", "GA", "NC", "MI",
    "NJ", "VA", "WA", "AZ", "MA", "TN", "IN", "MO", "MD", "WI",
]

PROVIDERS = [
    "Aetna Health", "BlueCross Shield", "Cigna Corp", "UnitedHealth",
    "Humana Inc", "Kaiser Permanente", "Anthem Inc", "Molina Healthcare",
    "Centene Corp", "WellCare Health",
]

CLAIM_TYPES = ["auto", "property", "health", "life", "disability"]

FIRST_NAMES = [
    "James", "Maria", "Robert", "Linda", "Michael", "Patricia",
    "David", "Jennifer", "William", "Elizabeth", "Richard", "Susan",
]

LAST_NAMES = [
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia",
    "Miller", "Davis", "Rodriguez", "Martinez", "Hernandez", "Lopez",
]

COUNTRIES = [
    "US", "CN", "RU", "BR", "IN", "DE", "GB", "FR", "NL", "UA",
    "KR", "JP", "AU", "CA", "MX", "VN", "IR", "PK", "NG", "RO",
]

EVENT_TYPES = [
    "failed_login", "successful_login", "malware_alert",
    "port_scan", "brute_force", "data_exfiltration", "privilege_escalation",
]

SEVERITIES = ["low", "medium", "high", "critical"]

USERNAMES = [
    "admin", "jsmith", "mjones", "svc_backup", "api_service",
    "dbadmin", "contractor_01", "guest", "devops", "analyst_kim",
]


def random_ip() -> str:
    return f"{random.randint(1,223)}.{random.randint(0,255)}.{random.randint(0,255)}.{random.randint(1,254)}"


def random_name() -> str:
    return f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}"


def generate_insurance_claims(n: int = 5000):
    """Insurance claims with skewed fraud scores for demo queries."""
    print(f"  Generating {n} insurance_claims rows...")
    base_date = datetime.now().date() - timedelta(days=365)

    rows = []
    for i in range(1, n + 1):
        state = random.choice(US_STATES)
        provider = random.choice(PROVIDERS)
        claim_type = random.choice(CLAIM_TYPES)

        # Skew: TX and high amounts → higher fraud scores (for demo queries)
        amount = round(random.lognormvariate(9.5, 1.2), 2)
        amount = min(amount, 500_000)

        fraud_base = random.gauss(35, 20)
        if state == "TX" and amount > 25000:
            fraud_base += 25
        if claim_type == "auto":
            fraud_base += 5
        fraud_score = max(0, min(100, round(fraud_base)))

        rows.append(
            (
                f"CLM-{i:06d}",
                f"POL-{random.randint(10000, 99999)}",
                random_name(),
                state,
                amount,
                fraud_score,
                provider,
                base_date + timedelta(days=random.randint(0, 365)),
                claim_type,
            )
        )

    return rows


def generate_security_logs(n: int = 10000) -> None:
    """Security events with temporal spikes for time-series demos."""
    print(f"  Generating {n} security_logs rows...")
    now = datetime.now()
    rows = []

    for i in range(n):
        # 15% of events in last 24h (for "last 24 hours" queries)
        if random.random() < 0.15:
            ts = now - timedelta(hours=random.uniform(0, 24))
        else:
            ts = now - timedelta(days=random.uniform(1, 90))

        event_type = random.choices(
            EVENT_TYPES,
            weights=[30, 40, 10, 8, 7, 3, 2],
        )[0]

        severity = random.choices(
            SEVERITIES,
            weights=[40, 30, 20, 10],
        )[0]

        threat = random.gauss(30, 25)
        if event_type in ("malware_alert", "brute_force", "data_exfiltration"):
            threat += 30
        if severity == "critical":
            threat += 20
        threat_score = max(0, min(100, round(threat)))

        country = random.choices(
            COUNTRIES,
            weights=[25] + [5] * (len(COUNTRIES) - 1),  # US-heavy
        )[0]

        rows.append(
            (
                ts,
                random_ip(),
                random.choice(USERNAMES),
                event_type,
                severity,
                threat_score,
                country,
            )
        )

    return rows


def main():
    db_path = Path(DB_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    print(f"Creating database: {db_path}")
    conn = duckdb.connect(str(db_path))

    # Recreate tables idempotently
    conn.execute("DROP TABLE IF EXISTS insurance_claims")
    conn.execute("DROP TABLE IF EXISTS security_logs")

    conn.execute(
        """
        CREATE TABLE insurance_claims (
            claim_id        VARCHAR PRIMARY KEY,
            policy_id       VARCHAR,
            claimant_name   VARCHAR,
            state           VARCHAR,
            claim_amount    DOUBLE,
            fraud_score     INTEGER,
            provider_name   VARCHAR,
            claim_date      DATE,
            claim_type      VARCHAR
        )
        """
    )

    conn.execute(
        """
        CREATE TABLE security_logs (
            timestamp       TIMESTAMP,
            source_ip       VARCHAR,
            username        VARCHAR,
            event_type      VARCHAR,
            severity        VARCHAR,
            threat_score    INTEGER,
            country         VARCHAR
        )
        """
    )

    claims = generate_insurance_claims(5000)
    conn.executemany(
        """
        INSERT INTO insurance_claims VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        claims,
    )

    logs = generate_security_logs(10000)
    conn.executemany(
        """
        INSERT INTO security_logs VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        logs,
    )

    # Verify
    c1 = conn.execute("SELECT COUNT(*) FROM insurance_claims").fetchone()[0]
    c2 = conn.execute("SELECT COUNT(*) FROM security_logs").fetchone()[0]
    print(f"Done! insurance_claims: {c1} rows, security_logs: {c2} rows")

    conn.close()
    print("Database ready.")


if __name__ == "__main__":
    main()
