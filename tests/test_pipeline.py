import pandas as pd
import pytest

import pipeline

N = 10_000


@pytest.fixture(scope="module")
def layers():
    bronze = pipeline.generate_bronze(N, seed=1)
    silver, quarantine = pipeline.apply_quality_rules(bronze)
    return bronze, silver, quarantine


def test_no_row_is_lost(layers):
    bronze, silver, quarantine = layers
    assert len(silver) + len(quarantine) == len(bronze)


def test_every_defect_type_is_caught(layers):
    _, _, quarantine = layers
    expected = {"null_required_field", "non_positive_price",
                "non_positive_quantity", "duplicate_transaction_id"}
    assert expected <= set(quarantine["failed_rule"])


def test_silver_passes_all_rules(layers):
    _, silver, _ = layers
    req = ["transaction_id", "category", "product_price", "quantity"]
    assert silver[req].notnull().all().all()
    assert (silver["product_price"] > 0).all()
    assert (silver["quantity"] > 0).all()
    assert silver["transaction_id"].is_unique


def test_clean_input_quarantines_nothing():
    bronze = pipeline.generate_bronze(1_000, seed=1, defects={})
    _, quarantine = pipeline.apply_quality_rules(bronze)
    assert len(quarantine) == 0


def test_same_seed_same_output():
    a = pipeline.generate_bronze(1_000, seed=7)
    b = pipeline.generate_bronze(1_000, seed=7)
    pd.testing.assert_frame_equal(a, b)


def test_gold_counts_match_silver(layers):
    _, silver, _ = layers
    gold = pipeline.build_gold(silver)
    assert gold["total_transactions"].sum() == len(silver)


def test_report_turns_unhealthy_above_threshold():
    heavy = {"null_category": 0.10}
    bronze = pipeline.generate_bronze(1_000, seed=1, defects=heavy)
    silver, quarantine = pipeline.apply_quality_rules(bronze)
    report = pipeline.quality_report(bronze, silver, quarantine)
    assert report["quarantine_pct"] > pipeline.QUARANTINE_ALERT_PCT
    assert report["healthy"] is False
