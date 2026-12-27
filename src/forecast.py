"""Phase 5 Bonus Analyses: Observational Daytime Halo + 4-Week Night Demand Forecast.

Produces:
- reports/halo_analysis.csv (correlational night vs. non-night customer daytime behavior)
- reports/night_demand_forecast.csv (Weeks 17-20 forecast with 95% PIs)
- reports/night_demand_forecast.html (interactive Plotly forecast chart)
- data/processed/phase5_bonus_results.json
"""

from __future__ import annotations

import json
from typing import Any, Dict

import duckdb
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy import stats

from src import config

GROSS_MARGIN = config.GROSS_MARGIN_ON_GOODS
PKG_COST = config.PACKAGING_COST_PER_ORDER_INR


def run_observational_halo_analysis(conn: duckdb.DuckDBPyConnection) -> Dict[str, Any]:
    """Compare daytime activity of night customers vs. non-night customers (post-launch).

    NOTE: This is an OBSERVATIONAL comparison (self-selected night users vs. non-night users).
    It measures correlation, NOT causation. For the causal experiment halo check, see Phase 4.
    """
    df = conn.execute(
        """
        WITH cust_post AS (
            SELECT
                c.customer_id,
                SUM(CASE WHEN d.is_night THEN 1 ELSE 0 END) AS night_orders,
                SUM(CASE WHEN NOT d.is_night THEN 1 ELSE 0 END) AS day_orders,
                SUM(CASE WHEN NOT d.is_night THEN d.gmv ELSE 0.0 END) AS day_gmv,
                SUM(CASE WHEN NOT d.is_night THEN (0.22 * (d.gmv + d.refund_gmv - d.discount) + d.delivery_fee - d.rider_cost_per_order - 7.0) ELSE 0.0 END) AS day_cm
            FROM customers_clean c
            LEFT JOIN delivered_orders d
                ON c.customer_id = d.customer_id
               AND d.is_post_launch = TRUE
            GROUP BY c.customer_id
        )
        SELECT
            customer_id,
            CASE WHEN night_orders >= 1 THEN 'Night Customer' ELSE 'Non-Night Customer' END AS customer_segment,
            COALESCE(night_orders, 0) AS night_orders,
            COALESCE(day_orders, 0) AS day_orders,
            COALESCE(day_gmv, 0.0) AS day_gmv,
            COALESCE(day_cm, 0.0) AS day_cm
        FROM cust_post
        """
    ).fetchdf()

    summary_rows = []
    for seg in ("Night Customer", "Non-Night Customer"):
        sub = df.loc[df["customer_segment"] == seg]
        summary_rows.append(
            {
                "customer_segment": seg,
                "customers": int(len(sub)),
                "avg_day_orders": round(float(sub["day_orders"].mean()), 4),
                "median_day_orders": round(float(sub["day_orders"].median()), 2),
                "avg_day_gmv_inr": round(float(sub["day_gmv"].mean()), 2),
                "avg_day_cm_inr": round(float(sub["day_cm"].mean()), 2),
                "pct_with_day_order": round(float(100.0 * (sub["day_orders"] > 0).mean()), 2),
            }
        )

    night_df = df.loc[df["customer_segment"] == "Night Customer"]
    non_df = df.loc[df["customer_segment"] == "Non-Night Customer"]
    _, p_orders = stats.ttest_ind(night_df["day_orders"], non_df["day_orders"], equal_var=False)
    _, p_gmv = stats.ttest_ind(night_df["day_gmv"], non_df["day_gmv"], equal_var=False)
    _, p_cm = stats.ttest_ind(night_df["day_cm"], non_df["day_cm"], equal_var=False)

    summary_df = pd.DataFrame(summary_rows)
    config.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    summary_df.to_csv(config.REPORTS_DIR / "halo_analysis.csv", index=False)

    return {
        "summary": summary_rows,
        "tests": {
            "day_orders_diff": round(float(night_df["day_orders"].mean() - non_df["day_orders"].mean()), 4),
            "day_orders_p_value": float(p_orders),
            "day_gmv_diff_inr": round(float(night_df["day_gmv"].mean() - non_df["day_gmv"].mean()), 2),
            "day_gmv_p_value": float(p_gmv),
            "day_cm_diff_inr": round(float(night_df["day_cm"].mean() - non_df["day_cm"].mean()), 2),
            "day_cm_p_value": float(p_cm),
        },
        "caveat": (
            "Observational comparison only: night customers self-select as heavier platform users. "
            "Do not interpret this gap as causal evidence that night delivery drives daytime orders. "
            "Phase 4's randomized experiment found no statistically significant causal daytime halo (p=0.275)."
        ),
    }


def _mae(actual: np.ndarray, pred: np.ndarray) -> float:
    return float(np.mean(np.abs(actual - pred)))


def _wape(actual: np.ndarray, pred: np.ndarray) -> float:
    denom = np.sum(np.abs(actual))
    return float(100.0 * np.sum(np.abs(actual - pred)) / denom) if denom > 0 else np.nan


def run_night_demand_forecast(conn: duckdb.DuckDBPyConnection) -> Dict[str, Any]:
    """Evaluate 3 forecasting methods chronologically and forecast Weeks 17-20."""
    weekly = conn.execute(
        """
        SELECT
            week_num,
            COUNT(*) AS night_orders,
            ROUND(SUM(gmv), 2) AS gross_gmv
        FROM delivered_orders
        WHERE is_post_launch = TRUE AND is_night = TRUE
        GROUP BY week_num
        ORDER BY week_num ASC
        """
    ).fetchdf()

    y = weekly["night_orders"].to_numpy(dtype=float)
    x = np.arange(len(y), dtype=float)

    # Chronological split: Train = Weeks 9-14 (6 wks), Test = Weeks 15-16 (2 wks)
    train_n = 6
    x_train, y_train = x[:train_n], y[:train_n]
    x_test, y_test = x[train_n:], y[train_n:]

    # Model 1: Naive Last Value baseline
    pred_naive = np.repeat(y_train[-1], len(y_test))

    # Model 2: 3-Week Moving Average
    pred_ma3 = np.repeat(np.mean(y_train[-3:]), len(y_test))

    # Model 3: Linear Trend (OLS on time index)
    slope_tr, intercept_tr = np.polyfit(x_train, y_train, 1)
    pred_ols = intercept_tr + slope_tr * x_test

    metrics = [
        {
            "model": "Naive Last Value (baseline)",
            "train_weeks": "9-14",
            "test_weeks": "15-16",
            "mae_orders": round(_mae(y_test, pred_naive), 2),
            "wape_pct": round(_wape(y_test, pred_naive), 2),
            "test_preds": [round(float(v), 1) for v in pred_naive],
        },
        {
            "model": "3-Week Moving Average",
            "train_weeks": "9-14",
            "test_weeks": "15-16",
            "mae_orders": round(_mae(y_test, pred_ma3), 2),
            "wape_pct": round(_wape(y_test, pred_ma3), 2),
            "test_preds": [round(float(v), 1) for v in pred_ma3],
        },
        {
            "model": "Linear Trend (OLS)",
            "train_weeks": "9-14",
            "test_weeks": "15-16",
            "mae_orders": round(_mae(y_test, pred_ols), 2),
            "wape_pct": round(_wape(y_test, pred_ols), 2),
            "test_preds": [round(float(v), 1) for v in pred_ols],
        },
    ]

    best_model = min(metrics, key=lambda m: m["wape_pct"])

    # Refit Linear Trend and Naive on all 8 weeks to forecast Weeks 17-20
    future_weeks = np.array([17, 18, 19, 20], dtype=int)
    x_future = np.arange(len(y), len(y) + 4, dtype=float)

    slope_all, intercept_all = np.polyfit(x, y, 1)
    fitted_all = intercept_all + slope_all * x
    residuals = y - fitted_all
    n = len(y)
    s_err = np.sqrt(np.sum(residuals**2) / max(n - 2, 1))
    x_mean = np.mean(x)
    sxx = np.sum((x - x_mean) ** 2)
    t_crit_95 = stats.t.ppf(0.975, df=max(n - 2, 1))
    t_crit_80 = stats.t.ppf(0.90, df=max(n - 2, 1))

    fc_ols = intercept_all + slope_all * x_future
    se_fc = s_err * np.sqrt(1 + 1 / n + (x_future - x_mean) ** 2 / sxx)
    ols_lo95 = fc_ols - t_crit_95 * se_fc
    ols_hi95 = fc_ols + t_crit_95 * se_fc
    ols_lo80 = fc_ols - t_crit_80 * se_fc
    ols_hi80 = fc_ols + t_crit_80 * se_fc

    # Also compute Naive baseline forecast with residual SD interval
    fc_naive = np.repeat(y[-1], 4)
    ma3_fc = np.repeat(np.mean(y[-3:]), 4)

    fc_rows = []
    for i, wk in enumerate(future_weeks):
        fc_rows.append(
            {
                "week_num": int(wk),
                "ols_forecast": round(float(fc_ols[i]), 1),
                "ols_ci80_low": round(float(ols_lo80[i]), 1),
                "ols_ci80_high": round(float(ols_hi80[i]), 1),
                "ols_ci95_low": round(float(ols_lo95[i]), 1),
                "ols_ci95_high": round(float(ols_hi95[i]), 1),
                "ma3_forecast": round(float(ma3_fc[i]), 1),
                "naive_forecast": round(float(fc_naive[i]), 1),
            }
        )
    fc_df = pd.DataFrame(fc_rows)

    config.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    fc_df.to_csv(config.REPORTS_DIR / "night_demand_forecast.csv", index=False)

    # Interactive Plotly forecast chart
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=weekly["week_num"],
            y=weekly["night_orders"],
            mode="lines+markers",
            name="Actual Night Orders",
            line=dict(color="#1d3557", width=3),
            marker=dict(size=8),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=fc_df["week_num"],
            y=fc_df["ols_forecast"],
            mode="lines+markers",
            name="Linear Trend Forecast (OLS)",
            line=dict(color="#2a9d8f", dash="dash", width=2.5),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=fc_df["week_num"],
            y=fc_df["ma3_forecast"],
            mode="lines+markers",
            name="3-Week MA Forecast",
            line=dict(color="#e76f51", dash="dot", width=2),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=list(fc_df["week_num"]) + list(fc_df["week_num"][::-1]),
            y=list(fc_df["ols_ci95_high"]) + list(fc_df["ols_ci95_low"][::-1]),
            fill="toself",
            fillcolor="rgba(42, 157, 143, 0.16)",
            line=dict(color="rgba(255,255,255,0)"),
            name="OLS 95% Prediction Interval",
        )
    )
    fig.update_layout(
        title="Weekly Night Order Demand: Actuals (W9–W16) & 4-Week Forecast (W17–W20)",
        xaxis_title="Week Number",
        yaxis_title="Delivered Night Orders",
        template="plotly_white",
        height=440,
    )
    fig.write_html(str(config.REPORTS_DIR / "night_demand_forecast.html"))

    return {
        "actuals": weekly.to_dict(orient="records"),
        "model_evaluation": metrics,
        "best_model_on_holdout": best_model["model"],
        "ols_slope_per_week": round(float(slope_all), 2),
        "ols_intercept": round(float(intercept_all), 2),
        "residual_std_error": round(float(s_err), 2),
        "forecast_weeks_17_20": fc_rows,
        "limitations": [
            "Only 8 post-launch weeks (6 train, 2 holdout test) are available.",
            "Cannot model monthly/annual seasonality or holiday spikes.",
            "Free-delivery novelty effect in Weeks 9-10 pulls the OLS trend downward.",
            "If the free-delivery subsidy is stopped, paid demand could step down below naive/MA3 forecasts.",
        ],
    }


def run_phase5_bonuses() -> Dict[str, Any]:
    conn = duckdb.connect(str(config.DUCKDB_PATH), read_only=True)
    try:
        halo = run_observational_halo_analysis(conn)
        forecast = run_night_demand_forecast(conn)
    finally:
        conn.close()

    payload = {"halo_observational": halo, "forecast": forecast}
    out_path = config.PROCESSED_DATA_DIR / "phase5_bonus_results.json"
    out_path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    return payload


if __name__ == "__main__":
    res = run_phase5_bonuses()
    print("=== OBSERVATIONAL HALO ANALYSIS ===")
    print(pd.DataFrame(res["halo_observational"]["summary"]).to_string(index=False))
    print("Tests:", res["halo_observational"]["tests"])
    print("\n=== FORECAST MODEL EVALUATION (Holdout Weeks 15-16) ===")
    print(pd.DataFrame(res["forecast"]["model_evaluation"]).to_string(index=False))
    print("Best model:", res["forecast"]["best_model_on_holdout"])
    print("\n=== 4-WEEK FORECAST (Weeks 17-20) ===")
    print(pd.DataFrame(res["forecast"]["forecast_weeks_17_20"]).to_string(index=False))
