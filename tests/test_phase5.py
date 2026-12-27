"""Phase 5 automated tests: dashboard KPIs, filters, forecast, and Ask-the-Data safety."""

from __future__ import annotations

import json
import re

import pandas as pd
import pytest

from app.components.ask_data import (
    PRESET_QUERIES,
    execute_safe_sql,
    validate_sql_readonly,
)
from app.components.data_loader import apply_filters, compute_kpis, load_orders_enriched
from src import config


@pytest.fixture(scope="module")
def orders_df():
    return load_orders_enriched()


def test_dashboard_kpis_reconcile_to_phase3(orders_df):
    p3 = json.loads((config.PROCESSED_DATA_DIR / "phase3_results.json").read_text(encoding="utf-8"))
    q3 = p3["questions"]["Q3"][0]
    q8 = p3["questions"]["Q8"][0]
    ue_nd = pd.DataFrame(p3["unit_economics"]["UE_NIGHT_VS_DAY"])

    kpis = compute_kpis(orders_df)
    assert kpis["orders"] == q3["total_post_launch_orders"] == 173_726
    assert abs(kpis["night_share_pct"] - q3["night_order_share_pct"]) < 1e-3
    assert abs(kpis["night_repeat_rate_pct"] - q8["night_repeat_rate_pct"]) < 1e-3
    assert abs(kpis["cm_total"] - ue_nd["total_cm_refund_adj"].sum()) < 0.1


def test_dashboard_filter_consistency(orders_df):
    night_only = apply_filters(
        orders_df,
        cities=sorted(orders_df["city"].unique().tolist()),
        hour_bands=["Night (00-03)"],
        weeks=(9, 16),
        night_day=["Night"],
        exp_groups=["control", "free_delivery"],
    )
    assert len(night_only) == 29_343
    kpis = compute_kpis(night_only)
    assert kpis["night_share_pct"] == 100.0
    assert abs(kpis["cm_per_order"] - (-24.36)) < 0.02


def test_forecast_artifacts_and_reproducibility():
    fc_csv = config.REPORTS_DIR / "night_demand_forecast.csv"
    halo_csv = config.REPORTS_DIR / "halo_analysis.csv"
    p5_json = config.PROCESSED_DATA_DIR / "phase5_bonus_results.json"
    assert fc_csv.exists()
    assert halo_csv.exists()
    assert p5_json.exists()

    fc_df = pd.read_csv(fc_csv)
    assert fc_df["week_num"].tolist() == [17, 18, 19, 20]
    assert (fc_df["ols_ci95_low"] < fc_df["ols_forecast"]).all()
    assert (fc_df["ols_forecast"] < fc_df["ols_ci95_high"]).all()

    p5 = json.loads(p5_json.read_text(encoding="utf-8"))
    assert len(p5["forecast"]["model_evaluation"]) == 3
    for m in p5["forecast"]["model_evaluation"]:
        assert m["mae_orders"] >= 0
        assert m["wape_pct"] >= 0


def test_ask_data_blocks_unsafe_sql():
    bad_queries = [
        "DROP TABLE delivered_orders",
        "DELETE FROM delivered_orders WHERE city = 'Mumbai'",
        "UPDATE delivered_orders SET gmv = 0",
        "INSERT INTO stores_clean VALUES ('X', 'Y', TRUE)",
        "SELECT * FROM delivered_orders",
        "SELECT customer_id FROM delivered_orders LIMIT 5",
        "SELECT * FROM raw_orders_audit LIMIT 5",
        "SELECT COUNT(*) FROM delivered_orders; DROP TABLE stores_clean",
        "COPY delivered_orders TO 'leak.csv'",
    ]
    for q in bad_queries:
        ok, _ = validate_sql_readonly(q)
        if ok:
            df, status = execute_safe_sql(q)
            assert df is None, f"Unsafe query was NOT blocked: {q} ({status})"


def test_ask_data_presets_execute_safely():
    for name, sql in PRESET_QUERIES.items():
        ok, msg = validate_sql_readonly(sql)
        assert ok, f"Preset '{name}' failed validation: {msg}"
        df, status = execute_safe_sql(sql)
        assert df is not None and len(df) >= 1, f"Preset '{name}' failed: {status}"
        assert "customer_id" not in [c.lower() for c in df.columns]


def test_no_pii_in_bonus_csv_exports():
    for fname in ("halo_analysis.csv", "night_demand_forecast.csv"):
        text = (config.REPORTS_DIR / fname).read_text(encoding="utf-8")
        assert re.search(r"\bC\d{6}\b", text) is None, f"PII detected in {fname}"
