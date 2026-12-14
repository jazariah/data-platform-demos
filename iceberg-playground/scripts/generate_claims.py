#!/usr/bin/env python3
"""
Generate synthetic insurance claims CSV for the Iceberg playground.

Run on the host (with Python + faker + pandas) or inside the Jupyter container:
  docker compose exec jupyter python /home/jovyan/work/scripts/generate_claims.py
"""

from __future__ import annotations

import argparse
import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
from faker import Faker

fake = Faker()
Faker.seed(42)
random.seed(42)

CLAIM_TYPES = ["collision", "comprehensive", "liability", "theft", "medical", "property"]
STATES = ["CA", "TX", "FL", "NY", "PA", "IL", "OH", "GA", "NC", "MI"]


def random_claim_date() -> date:
    end = date.today()
    start = end - timedelta(days=730)
    return fake.date_between(start_date=start, end_date=end)


def synthesize_row() -> dict:
    claim_amount = round(random.lognormvariate(8.5, 0.55), 2)  # skewed toward realistic amounts
    fraud_score = round(min(0.99, max(0.01, random.betavariate(2, 5) + random.random() * 0.25)), 3)
    return {
        "claim_id": fake.uuid4(),
        "policy_id": f"POL-{fake.random_number(digits=8, fix_len=True)}",
        "claimant_name": fake.name(),
        "claim_amount": claim_amount,
        "claim_type": random.choice(CLAIM_TYPES),
        "state": random.choice(STATES),
        "provider_name": fake.company(),
        "fraud_score": fraud_score,
        "claim_date": random_claim_date().isoformat(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic insurance claims CSV.")
    parser.add_argument("--rows", type=int, default=5000, help="Number of claim rows.")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "data" / "claims.csv",
        help="Output CSV path.",
    )
    args = parser.parse_args()

    args.output.parent.mkdir(parents=True, exist_ok=True)
    rows = [synthesize_row() for _ in range(args.rows)]
    pd.DataFrame(rows).to_csv(args.output, index=False)
    print(f"Wrote {args.rows} rows to {args.output}")


if __name__ == "__main__":
    main()
