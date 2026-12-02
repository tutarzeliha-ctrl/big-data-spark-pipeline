"""Medallion pipeline (Bronze -> Silver/Quarantine -> Gold) on synthetic data.

Single source of truth for generation, quality rules and aggregation.
Used by the CLI entry points and by the Streamlit app.
"""
import json
import os

import numpy as np
import pandas as pd

BRONZE_PATH = "output_bronze"
SILVER_PATH = "output_silver"
GOLD_PATH = "output_gold"
QUARANTINE_PATH = "output_quarantine"
REPORT_PATH = os.path.join(GOLD_PATH, "quality_report.json")

CATEGORIES = ["Electronics", "Clothing", "Home", "Books", "Sports"]
COUNTRIES = ["USA", "DE", "TR", "UK", "FR"]

# Share of rows deliberately broken by the generator, so the quality
# rules have something real to catch.
DEFAULT_DEFECTS = {
    "null_category": 0.02,
    "non_positive_price": 0.01,
    "non_positive_quantity": 0.005,
    "duplicate_transaction_id": 0.01,
}

# Quarantine share above which the dashboard reports the run as unhealthy.
QUARANTINE_ALERT_PCT = 5.0


def generate_bronze(num_rows=100_000, seed=42, defects=None):
    """Return raw transactions with a known, seeded share of defects."""
    defects = DEFAULT_DEFECTS if defects is None else defects
    rng = np.random.default_rng(seed)

    df = pd.DataFrame({
        "transaction_id": [f"TXN-{100000 + i}" for i in range(num_rows)],
        "category": rng.choice(CATEGORIES, num_rows).astype(object),
        "country": rng.choice(COUNTRIES, num_rows),
        "product_price": rng.uniform(10.0, 1000.0, num_rows).round(2),
        "quantity": rng.integers(1, 6, num_rows),
        "timestamp": pd.Timestamp("2026-01-01")
        + pd.to_timedelta(rng.integers(0, 30 * 24 * 60, num_rows), unit="min"),
    })

    def pick(share):
        return rng.choice(num_rows, int(num_rows * share), replace=False)

    df.loc[pick(defects.get("null_category", 0)), "category"] = None
    df.loc[pick(defects.get("non_positive_price", 0)), "product_price"] = -1.0
    df.loc[pick(defects.get("non_positive_quantity", 0)), "quantity"] = 0

    dup_rows = pick(defects.get("duplicate_transaction_id", 0))
    if len(dup_rows):
        dups = df.loc[dup_rows].copy()
        df = pd.concat([df, dups], ignore_index=True)

    df["total_amount"] = (df["product_price"] * df["quantity"]).round(2)
    return df


def apply_quality_rules(bronze):
    """Split Bronze into valid rows (Silver) and failed rows (Quarantine).

    Each quarantined row keeps the name of the first rule it failed.
    """
    df = bronze.copy()
    df["failed_rule"] = None

    required = ["transaction_id", "category", "product_price", "quantity"]
    rules = [
        ("null_required_field", df[required].isnull().any(axis=1)),
        ("non_positive_price", df["product_price"] <= 0),
        ("non_positive_quantity", df["quantity"] <= 0),
        # keep the first occurrence, quarantine later copies
        ("duplicate_transaction_id", df["transaction_id"].duplicated(keep="first")),
    ]
    for name, failed in rules:
        df.loc[failed & df["failed_rule"].isnull(), "failed_rule"] = name

    bad = df["failed_rule"].notnull()
    silver = df[~bad].drop(columns="failed_rule").reset_index(drop=True)
    quarantine = df[bad].reset_index(drop=True)
    return silver, quarantine


def build_gold(silver):
    return (
        silver.groupby(["category", "country"])
        .agg(
            total_revenue=("total_amount", "sum"),
            total_transactions=("transaction_id", "count"),
            avg_product_price=("product_price", "mean"),
        )
        .round(2)
        .reset_index()
    )


def quality_report(bronze, silver, quarantine):
    total = len(bronze)
    pct = round(100 * len(quarantine) / total, 2) if total else 0.0
    return {
        "total_records": total,
        "silver_records": len(silver),
        "quarantined_records": len(quarantine),
        "quarantine_pct": pct,
        "by_rule": quarantine["failed_rule"].value_counts().to_dict(),
        "alert_threshold_pct": QUARANTINE_ALERT_PCT,
        "healthy": pct <= QUARANTINE_ALERT_PCT,
    }


def run(num_rows=100_000, seed=42, defects=None):
    """Run all layers, write Parquet outputs and the quality report."""
    for path in (BRONZE_PATH, SILVER_PATH, GOLD_PATH, QUARANTINE_PATH):
        os.makedirs(path, exist_ok=True)

    bronze = generate_bronze(num_rows, seed, defects)
    silver, quarantine = apply_quality_rules(bronze)
    gold = build_gold(silver)
    report = quality_report(bronze, silver, quarantine)

    bronze.to_parquet(os.path.join(BRONZE_PATH, "raw_transactions.parquet"), index=False)
    silver.to_parquet(os.path.join(SILVER_PATH, "cleaned_transactions.parquet"), index=False)
    quarantine.to_parquet(os.path.join(QUARANTINE_PATH, "quarantine_records.parquet"), index=False)
    gold.to_parquet(os.path.join(GOLD_PATH, "analytics_summary.parquet"), index=False)
    with open(REPORT_PATH, "w") as f:
        json.dump(report, f, indent=2)
    return report


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
