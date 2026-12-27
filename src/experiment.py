"""Phase 4: Randomized A/B Experiment Analysis (M4) for Zippto Night Owl.

Evaluates free night delivery (`free_delivery`, n=21,098) vs. paid night delivery
(`control`, n=20,902) on post-launch data (>= 2026-09-28 00:00 IST).

Statistical standards:
- Unit of randomization: customer_id (all 42,000 assigned users in denominators).
- Conversion: two-proportion z-test with unpooled Wald 95% CI.
- User-level frequency & margin per assigned user: 5,000-iter bootstrap (seed=42).
- Order-level conditional metrics (AOV, CM per order): 5,000-iter customer-clustered
  bootstrap (weights by customer order counts, seed=42).
- Novelty effect: weekly cohort table (Weeks 9-16) + OLS treatment x week interaction
  with customer-clustered standard errors.
- NIGHT15 promotion analysis: strictly exploratory (post-assignment behavior).
"""

from __future__ import annotations

import json
from typing import Any, Dict, Tuple

import duckdb
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from scipy import stats
import statsmodels.formula.api as smf

from src import config

BOOTSTRAP_ITERS = 5000
RANDOM_SEED = 42
FIXED_COST_PER_STORE_NIGHT = config.NIGHT_STORE_COST_PER_STORE_NIGHT_INR  # 2300.0
GROSS_MARGIN = config.GROSS_MARGIN_ON_GOODS  # 0.22
PKG_COST = config.PACKAGING_COST_PER_ORDER_INR  # 7.0


def _smd(mean_t: float, std_t: float, mean_c: float, std_c: float) -> float:
    pooled = np.sqrt((std_t**2 + std_c**2) / 2.0)
    return float((mean_t - mean_c) / pooled) if pooled > 0 else 0.0


def two_prop_z_test(k_t: int, n_t: int, k_c: int, n_c: int) -> Dict[str, Any]:
    """Two-sided two-proportion z-test with unpooled 95% Wald CI."""
    p_t = k_t / n_t
    p_c = k_c / n_c
    diff = p_t - p_c
    p_pool = (k_t + k_c) / (n_t + n_c)
    se_pool = np.sqrt(p_pool * (1 - p_pool) * (1 / n_t + 1 / n_c))
    z_stat = diff / se_pool if se_pool > 0 else 0.0
    p_val = float(2 * (1 - stats.norm.cdf(abs(z_stat))))

    se_unpool = np.sqrt(p_t * (1 - p_t) / n_t + p_c * (1 - p_c) / n_c)
    ci_low = diff - 1.96 * se_unpool
    ci_high = diff + 1.96 * se_unpool
    rel_lift = ((p_t / p_c) - 1.0) * 100.0 if p_c > 0 else np.nan
    return {
        "treatment": float(p_t),
        "control": float(p_c),
        "diff": float(diff),
        "rel_lift_pct": float(rel_lift),
        "ci_low": float(ci_low),
        "ci_high": float(ci_high),
        "p_value": p_val,
        "z_stat": float(z_stat),
        "test": "two-proportion z-test (unpooled Wald 95% CI)",
    }


def user_level_bootstrap_diff(
    vals_t: np.ndarray,
    vals_c: np.ndarray,
    n_iters: int = BOOTSTRAP_ITERS,
    seed: int = RANDOM_SEED,
) -> Dict[str, Any]:
    """Customer-level bootstrap for difference in means + 95% percentile CI."""
    rng = np.random.default_rng(seed)
    n_t, n_c = len(vals_t), len(vals_c)
    mean_t = float(vals_t.mean())
    mean_c = float(vals_c.mean())
    diff = mean_t - mean_c

    # Fast vectorized chunked bootstrap (chunks of 500 to keep memory tiny)
    boot_diffs = np.empty(n_iters, dtype=np.float64)
    chunk = 500
    for start in range(0, n_iters, chunk):
        end = min(start + chunk, n_iters)
        b = end - start
        idx_t = rng.integers(0, n_t, size=(b, n_t))
        idx_c = rng.integers(0, n_c, size=(b, n_c))
        boot_diffs[start:end] = vals_t[idx_t].mean(axis=1) - vals_c[idx_c].mean(axis=1)

    ci_low, ci_high = np.percentile(boot_diffs, [2.5, 97.5])
    # Two-sided bootstrap p-value under shift-null via Welch t-test cross-check
    _, p_welch = stats.ttest_ind(vals_t, vals_c, equal_var=False)
    rel_lift = ((mean_t / mean_c) - 1.0) * 100.0 if mean_c != 0 else np.nan
    return {
        "treatment": mean_t,
        "control": mean_c,
        "diff": diff,
        "rel_lift_pct": float(rel_lift),
        "ci_low": float(ci_low),
        "ci_high": float(ci_high),
        "p_value": float(p_welch),
        "boot_se": float(boot_diffs.std(ddof=1)),
        "test": f"user-level bootstrap ({n_iters} iters, seed={seed}); p-value from Welch t-test",
    }


def clustered_ratio_bootstrap_diff(
    num_t: np.ndarray,
    den_t: np.ndarray,
    num_c: np.ndarray,
    den_c: np.ndarray,
    n_iters: int = BOOTSTRAP_ITERS,
    seed: int = RANDOM_SEED,
) -> Dict[str, Any]:
    """Customer-clustered bootstrap for ratio metrics (AOV, CM per order)."""
    rng = np.random.default_rng(seed)
    n_t, n_c = len(num_t), len(num_c)
    ratio_t = float(num_t.sum() / den_t.sum())
    ratio_c = float(num_c.sum() / den_c.sum())
    diff = ratio_t - ratio_c

    boot_diffs = np.empty(n_iters, dtype=np.float64)
    chunk = 500
    for start in range(0, n_iters, chunk):
        end = min(start + chunk, n_iters)
        b = end - start
        idx_t = rng.integers(0, n_t, size=(b, n_t))
        idx_c = rng.integers(0, n_c, size=(b, n_c))
        r_t = num_t[idx_t].sum(axis=1) / den_t[idx_t].sum(axis=1)
        r_c = num_c[idx_c].sum(axis=1) / den_c[idx_c].sum(axis=1)
        boot_diffs[start:end] = r_t - r_c

    ci_low, ci_high = np.percentile(boot_diffs, [2.5, 97.5])
    se = float(boot_diffs.std(ddof=1))
    z_stat = diff / se if se > 0 else 0.0
    p_val = float(2 * (1 - stats.norm.cdf(abs(z_stat))))
    rel_lift = ((ratio_t / ratio_c) - 1.0) * 100.0 if ratio_c != 0 else np.nan
    return {
        "treatment": ratio_t,
        "control": ratio_c,
        "diff": diff,
        "rel_lift_pct": float(rel_lift),
        "ci_low": float(ci_low),
        "ci_high": float(ci_high),
        "p_value": p_val,
        "boot_se": se,
        "test": f"customer-clustered ratio bootstrap ({n_iters} iters, seed={seed})",
    }


def load_experiment_frames(conn: duckdb.DuckDBPyConnection) -> Dict[str, pd.DataFrame]:
    """Load clean tables needed for experiment analysis."""
    exp = conn.execute(
        """
        SELECT e.customer_id, e.experiment_group, e.assigned_at, c.city, c.signup_date
        FROM experiment_assignment_clean e
        INNER JOIN customers_clean c ON e.customer_id = c.customer_id
        """
    ).fetchdf()

    orders = conn.execute(
        """
        SELECT
            d.order_id,
            d.customer_id,
            d.store_id,
            d.city,
            d.order_date_ist,
            d.hour_ist,
            d.is_night,
            d.is_post_launch,
            d.week_num,
            d.gmv,
            d.discount,
            d.refund_gmv,
            d.delivery_fee,
            d.promo_code,
            d.rider_cost_per_order AS rider_cost,
            d.experiment_group,
            CASE
                WHEN d.is_post_launch AND d.is_night AND sn.delivered_night_orders > 0
                THEN 2300.0 / sn.delivered_night_orders
                ELSE 0.0
            END AS store_cost_alloc
        FROM delivered_orders d
        LEFT JOIN store_nights_spine sn
            ON d.is_post_launch = TRUE
           AND d.is_night = TRUE
           AND d.store_id = sn.store_id
           AND d.order_date_ist = sn.night_date_ist
        """
    ).fetchdf()

    orders["net_revenue_adj"] = (
        GROSS_MARGIN * (orders["gmv"] + orders["refund_gmv"] - orders["discount"])
        + orders["delivery_fee"]
    )
    orders["cm_variable"] = orders["net_revenue_adj"] - orders["rider_cost"] - PKG_COST
    orders["cm_loaded"] = orders["cm_variable"] - orders["store_cost_alloc"]
    orders["has_night15"] = orders["promo_code"] == "NIGHT15"
    return {"exp": exp, "orders": orders}


def run_randomization_checks(exp: pd.DataFrame, orders: pd.DataFrame) -> Dict[str, Any]:
    """SRM check, uniqueness check, and pre-launch covariate balance."""
    total_users = len(exp)
    unique_users = exp["customer_id"].nunique()
    null_groups = int(exp["experiment_group"].isna().sum())
    counts = exp["experiment_group"].value_counts().to_dict()
    n_t = int(counts.get("free_delivery", 0))
    n_c = int(counts.get("control", 0))

    chi2_srm, p_srm = stats.chisquare([n_t, n_c], f_exp=[total_users / 2, total_users / 2])

    # City distribution independence test
    city_ct = pd.crosstab(exp["city"], exp["experiment_group"])
    chi2_city, p_city, _, _ = stats.chi2_contingency(city_ct)

    # Pre-launch user-level metrics (Weeks 1-8)
    pre = orders.loc[~orders["is_post_launch"]].copy()
    pre_agg = pre.groupby("customer_id", as_index=False).agg(
        pre_orders=("order_id", "count"),
        pre_gmv=("gmv", "sum"),
    )
    base = exp.merge(pre_agg, on="customer_id", how="left")
    base["pre_orders"] = base["pre_orders"].fillna(0).astype(float)
    base["pre_gmv"] = base["pre_gmv"].fillna(0.0)
    base["pre_active"] = (base["pre_orders"] > 0).astype(float)
    base["tenure_days"] = (
        pd.Timestamp("2026-09-28") - pd.to_datetime(base["signup_date"])
    ).dt.days.astype(float)

    t_df = base.loc[base["experiment_group"] == "free_delivery"]
    c_df = base.loc[base["experiment_group"] == "control"]

    balance_rows = []
    for col, label in [
        ("pre_active", "Pre-launch active user rate"),
        ("pre_orders", "Pre-launch order frequency"),
        ("pre_gmv", "Pre-launch GMV per user (INR)"),
        ("tenure_days", "Customer tenure at launch (days)"),
    ]:
        mt, st = float(t_df[col].mean()), float(t_df[col].std(ddof=1))
        mc, sc = float(c_df[col].mean()), float(c_df[col].std(ddof=1))
        _, pval = stats.ttest_ind(t_df[col], c_df[col], equal_var=False)
        balance_rows.append(
            {
                "covariate": label,
                "treatment_mean": mt,
                "control_mean": mc,
                "diff": mt - mc,
                "smd": _smd(mt, st, mc, sc),
                "p_value": float(pval),
            }
        )

    # Pre-launch AOV (conditional on active users; customer-clustered)
    pre_active_t = t_df.loc[t_df["pre_orders"] > 0]
    pre_active_c = c_df.loc[c_df["pre_orders"] > 0]
    aov_t = float(pre_active_t["pre_gmv"].sum() / pre_active_t["pre_orders"].sum())
    aov_c = float(pre_active_c["pre_gmv"].sum() / pre_active_c["pre_orders"].sum())
    pre_aov_res = clustered_ratio_bootstrap_diff(
        pre_active_t["pre_gmv"].to_numpy(),
        pre_active_t["pre_orders"].to_numpy(),
        pre_active_c["pre_gmv"].to_numpy(),
        pre_active_c["pre_orders"].to_numpy(),
        n_iters=2000,
    )
    balance_rows.append(
        {
            "covariate": "Pre-launch AOV (INR, conditional)",
            "treatment_mean": aov_t,
            "control_mean": aov_c,
            "diff": aov_t - aov_c,
            "smd": np.nan,
            "p_value": pre_aov_res["p_value"],
        }
    )

    return {
        "total_assigned_users": total_users,
        "unique_assigned_users": int(unique_users),
        "duplicate_assignments": int(total_users - unique_users),
        "missing_assignments": null_groups,
        "treatment_users": n_t,
        "control_users": n_c,
        "treatment_share": float(n_t / total_users),
        "control_share": float(n_c / total_users),
        "srm_chi2": float(chi2_srm),
        "srm_p_value": float(p_srm),
        "srm_flag": bool(p_srm < 0.01),
        "city_balance_chi2": float(chi2_city),
        "city_balance_p_value": float(p_city),
        "balance_table": balance_rows,
    }


def _evaluate_segment(
    exp: pd.DataFrame,
    seg_orders: pd.DataFrame,
    segment_label: str,
) -> Dict[str, Any]:
    """Compute conversion, frequency, AOV, and CM (variable + loaded) for a post-launch slice."""
    agg = seg_orders.groupby("customer_id", as_index=False).agg(
        orders=("order_id", "count"),
        gmv=("gmv", "sum"),
        cm_variable=("cm_variable", "sum"),
        cm_loaded=("cm_loaded", "sum"),
    )
    u = exp[["customer_id", "experiment_group"]].merge(agg, on="customer_id", how="left")
    for c in ("orders", "gmv", "cm_variable", "cm_loaded"):
        u[c] = u[c].fillna(0.0)
    u["converted"] = (u["orders"] > 0).astype(int)

    t = u.loc[u["experiment_group"] == "free_delivery"]
    c = u.loc[u["experiment_group"] == "control"]

    conv = two_prop_z_test(int(t["converted"].sum()), len(t), int(c["converted"].sum()), len(c))
    freq = user_level_bootstrap_diff(t["orders"].to_numpy(), c["orders"].to_numpy())
    cm_var_user = user_level_bootstrap_diff(t["cm_variable"].to_numpy(), c["cm_variable"].to_numpy())
    cm_load_user = user_level_bootstrap_diff(t["cm_loaded"].to_numpy(), c["cm_loaded"].to_numpy())

    # Conditional order-level metrics (only users with >=1 order in this slice)
    t_ord = t.loc[t["orders"] > 0]
    c_ord = c.loc[c["orders"] > 0]
    aov = clustered_ratio_bootstrap_diff(
        t_ord["gmv"].to_numpy(),
        t_ord["orders"].to_numpy(),
        c_ord["gmv"].to_numpy(),
        c_ord["orders"].to_numpy(),
    )
    cm_var_order = clustered_ratio_bootstrap_diff(
        t_ord["cm_variable"].to_numpy(),
        t_ord["orders"].to_numpy(),
        c_ord["cm_variable"].to_numpy(),
        c_ord["orders"].to_numpy(),
    )
    cm_load_order = clustered_ratio_bootstrap_diff(
        t_ord["cm_loaded"].to_numpy(),
        t_ord["orders"].to_numpy(),
        c_ord["cm_loaded"].to_numpy(),
        c_ord["orders"].to_numpy(),
    )

    return {
        "segment": segment_label,
        "treatment_orders": int(t["orders"].sum()),
        "control_orders": int(c["orders"].sum()),
        "treatment_total_cm_variable": float(t["cm_variable"].sum()),
        "control_total_cm_variable": float(c["cm_variable"].sum()),
        "treatment_total_cm_loaded": float(t["cm_loaded"].sum()),
        "control_total_cm_loaded": float(c["cm_loaded"].sum()),
        "conversion_rate": conv,
        "orders_per_assigned_user": freq,
        "aov_conditional": aov,
        "cm_variable_per_user": cm_var_user,
        "cm_loaded_per_user": cm_load_user,
        "cm_variable_per_order": cm_var_order,
        "cm_loaded_per_order": cm_load_order,
    }


def run_weekly_novelty_analysis(exp: pd.DataFrame, post_night: pd.DataFrame) -> Dict[str, Any]:
    """Weekly breakdown (Weeks 9-16) and treatment x week interaction regression."""
    weeks = sorted(post_night["week_num"].unique().tolist())
    n_t = int((exp["experiment_group"] == "free_delivery").sum())
    n_c = int((exp["experiment_group"] == "control").sum())

    weekly_rows = []
    panel_parts = []
    for wk in weeks:
        w_ord = post_night.loc[post_night["week_num"] == wk]
        agg = w_ord.groupby("customer_id", as_index=False).agg(
            orders=("order_id", "count"),
            gmv=("gmv", "sum"),
            cm_loaded=("cm_loaded", "sum"),
            cm_variable=("cm_variable", "sum"),
        )
        u = exp[["customer_id", "experiment_group"]].merge(agg, on="customer_id", how="left")
        for col in ("orders", "gmv", "cm_loaded", "cm_variable"):
            u[col] = u[col].fillna(0.0)
        u["week_num"] = wk
        u["week_idx"] = wk - min(weeks)
        u["is_treat"] = (u["experiment_group"] == "free_delivery").astype(int)
        panel_parts.append(u[["customer_id", "week_idx", "is_treat", "orders", "cm_variable", "cm_loaded"]])

        t = u.loc[u["is_treat"] == 1]
        c = u.loc[u["is_treat"] == 0]

        conv_t = float((t["orders"] > 0).mean())
        conv_c = float((c["orders"] > 0).mean())
        freq_t = float(t["orders"].mean())
        freq_c = float(c["orders"].mean())
        aov_t = float(t["gmv"].sum() / t["orders"].sum()) if t["orders"].sum() > 0 else np.nan
        aov_c = float(c["gmv"].sum() / c["orders"].sum()) if c["orders"].sum() > 0 else np.nan
        cm_t = float(t["cm_loaded"].mean())
        cm_c = float(c["cm_loaded"].mean())
        cm_var_t = float(t["cm_variable"].mean())
        cm_var_c = float(c["cm_variable"].mean())

        weekly_rows.append(
            {
                "week_num": int(wk),
                "treatment_users": n_t,
                "control_users": n_c,
                "treatment_conv_pct": round(100.0 * conv_t, 4),
                "control_conv_pct": round(100.0 * conv_c, 4),
                "conv_lift_pp": round(100.0 * (conv_t - conv_c), 4),
                "treatment_orders_per_user": round(freq_t, 6),
                "control_orders_per_user": round(freq_c, 6),
                "freq_diff": round(freq_t - freq_c, 6),
                "freq_lift_pct": round(((freq_t / freq_c) - 1.0) * 100.0, 4) if freq_c > 0 else np.nan,
                "treatment_aov_inr": round(aov_t, 2),
                "control_aov_inr": round(aov_c, 2),
                "treatment_cm_loaded_per_user": round(cm_t, 4),
                "control_cm_loaded_per_user": round(cm_c, 4),
                "treatment_cm_var_per_user": round(cm_var_t, 4),
                "control_cm_var_per_user": round(cm_var_c, 4),
            }
        )

    panel = pd.concat(panel_parts, ignore_index=True)
    # OLS with treatment x week_idx interaction & customer-clustered SEs
    mod_freq = smf.ols("orders ~ is_treat * week_idx", data=panel).fit(
        cov_type="cluster", cov_kwds={"groups": panel["customer_id"]}
    )
    mod_cm = smf.ols("cm_variable ~ is_treat * week_idx", data=panel).fit(
        cov_type="cluster", cov_kwds={"groups": panel["customer_id"]}
    )

    return {
        "weekly_table": weekly_rows,
        "interaction_orders": {
            "coef": float(mod_freq.params["is_treat:week_idx"]),
            "se": float(mod_freq.bse["is_treat:week_idx"]),
            "p_value": float(mod_freq.pvalues["is_treat:week_idx"]),
            "ci_low": float(mod_freq.conf_int().loc["is_treat:week_idx", 0]),
            "ci_high": float(mod_freq.conf_int().loc["is_treat:week_idx", 1]),
        },
        "interaction_cm_variable": {
            "coef": float(mod_cm.params["is_treat:week_idx"]),
            "se": float(mod_cm.bse["is_treat:week_idx"]),
            "p_value": float(mod_cm.pvalues["is_treat:week_idx"]),
            "ci_low": float(mod_cm.conf_int().loc["is_treat:week_idx", 0]),
            "ci_high": float(mod_cm.conf_int().loc["is_treat:week_idx", 1]),
        },
    }


def run_night15_exploratory(post_night: pd.DataFrame) -> Dict[str, Any]:
    """Exploratory analysis of NIGHT15 promo uptake across experiment groups."""
    ct = pd.crosstab(post_night["experiment_group"], post_night["has_night15"])
    k_t = int(ct.loc["free_delivery", True])
    n_t = int(ct.loc["free_delivery"].sum())
    k_c = int(ct.loc["control", True])
    n_c = int(ct.loc["control"].sum())
    adoption_test = two_prop_z_test(k_t, n_t, k_c, n_c)

    breakdown = []
    for (grp, has_promo), sub in post_night.groupby(["experiment_group", "has_night15"]):
        breakdown.append(
            {
                "experiment_group": grp,
                "promo": "NIGHT15" if has_promo else "NO_PROMO",
                "orders": int(len(sub)),
                "avg_gmv": round(float(sub["gmv"].mean()), 2),
                "avg_discount": round(float(sub["discount"].mean()), 2),
                "avg_delivery_fee": round(float(sub["delivery_fee"].mean()), 2),
                "avg_cm_variable": round(float(sub["cm_variable"].mean()), 2),
                "avg_cm_loaded": round(float(sub["cm_loaded"].mean()), 2),
            }
        )
    return {
        "adoption_test": adoption_test,
        "treatment_night15_orders": k_t,
        "treatment_night_orders": n_t,
        "control_night15_orders": k_c,
        "control_night_orders": n_c,
        "breakdown": breakdown,
    }


def create_charts(night_res: Dict[str, Any], weekly_df: pd.DataFrame) -> None:
    """Create interactive Plotly HTML charts comparing treatment vs control with 95% CIs."""
    config.REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Treatment vs Control Lift & 95% CIs (3 key primary outcomes)
    metrics = [
        ("Night Conversion<br>(pp diff)", night_res["conversion_rate"], 100.0),
        ("Night Orders / User<br>(diff)", night_res["orders_per_assigned_user"], 1.0),
        ("Variable CM / User<br>(INR diff)", night_res["cm_variable_per_user"], 1.0),
        ("Loaded CM / User<br>(INR diff)", night_res["cm_loaded_per_user"], 1.0),
    ]
    fig = make_subplots(
        rows=1,
        cols=4,
        subplot_titles=[m[0] for m in metrics],
        horizontal_spacing=0.07,
    )
    for i, (label, res, scale) in enumerate(metrics, start=1):
        est = res["diff"] * scale
        lo = res["ci_low"] * scale
        hi = res["ci_high"] * scale
        color = "#1f7a8c" if est >= 0 else "#c1121f"
        fig.add_trace(
            go.Scatter(
                x=["Free Delivery − Control"],
                y=[est],
                error_y=dict(type="data", symmetric=False, array=[hi - est], arrayminus=[est - lo]),
                mode="markers",
                marker=dict(size=12, color=color),
                showlegend=False,
            ),
            row=1,
            col=i,
        )
        fig.add_hline(y=0, line_dash="dash", line_color="#666666", row=1, col=i)

    fig.update_layout(
        title="Zippto Night Owl: Free Delivery vs. Control — Primary Effects & 95% CIs",
        height=400,
        width=1150,
        template="plotly_white",
    )
    fig.write_html(str(config.REPORTS_DIR / "experiment_ci_comparison.html"))

    # 2. Weekly Novelty Effect Chart
    fig2 = make_subplots(
        rows=1,
        cols=2,
        subplot_titles=["Night Orders per Assigned User by Week", "Relative Frequency Lift (%) by Week"],
    )
    fig2.add_trace(
        go.Scatter(
            x=weekly_df["week_num"],
            y=weekly_df["treatment_orders_per_user"],
            mode="lines+markers",
            name="Free Delivery",
            line=dict(color="#1f7a8c"),
        ),
        row=1,
        col=1,
    )
    fig2.add_trace(
        go.Scatter(
            x=weekly_df["week_num"],
            y=weekly_df["control_orders_per_user"],
            mode="lines+markers",
            name="Control",
            line=dict(color="#7a8b99"),
        ),
        row=1,
        col=1,
    )
    fig2.add_trace(
        go.Bar(
            x=weekly_df["week_num"],
            y=weekly_df["freq_lift_pct"],
            name="Lift %",
            marker_color="#2a9d8f",
        ),
        row=1,
        col=2,
    )
    fig2.update_layout(
        title="Weekly Novelty Effect Check (Weeks 9–16 IST)",
        height=400,
        width=1050,
        template="plotly_white",
    )
    fig2.write_html(str(config.REPORTS_DIR / "experiment_weekly_lift.html"))


def run_phase4() -> Dict[str, Any]:
    """Execute complete Phase 4 experiment analysis and export artifacts."""
    conn = duckdb.connect(str(config.DUCKDB_PATH), read_only=True)
    try:
        frames = load_experiment_frames(conn)
    finally:
        conn.close()

    exp = frames["exp"]
    orders = frames["orders"]
    post_night = orders.loc[orders["is_post_launch"] & orders["is_night"]].copy()
    post_day = orders.loc[orders["is_post_launch"] & ~orders["is_night"]].copy()

    rand_checks = run_randomization_checks(exp, orders)
    night_res = _evaluate_segment(exp, post_night, "post_launch_night")
    day_res = _evaluate_segment(exp, post_day, "post_launch_day_halo")
    novelty = run_weekly_novelty_analysis(exp, post_night)
    night15 = run_night15_exploratory(post_night)

    # Export aggregated summary CSV (NO customer PII)
    summary_rows = []
    for seg_res in (night_res, day_res):
        seg = seg_res["segment"]
        for metric_key in (
            "conversion_rate",
            "orders_per_assigned_user",
            "aov_conditional",
            "cm_variable_per_user",
            "cm_loaded_per_user",
            "cm_variable_per_order",
            "cm_loaded_per_order",
        ):
            m = seg_res[metric_key]
            summary_rows.append(
                {
                    "segment": seg,
                    "metric": metric_key,
                    "treatment": round(m["treatment"], 6),
                    "control": round(m["control"], 6),
                    "diff": round(m["diff"], 6),
                    "rel_lift_pct": round(m["rel_lift_pct"], 4),
                    "ci_low": round(m["ci_low"], 6),
                    "ci_high": round(m["ci_high"], 6),
                    "p_value": m["p_value"],
                    "test": m["test"],
                }
            )
    summary_df = pd.DataFrame(summary_rows)
    weekly_df = pd.DataFrame(novelty["weekly_table"])

    config.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    summary_df.to_csv(config.REPORTS_DIR / "experiment_summary.csv", index=False)
    weekly_df.to_csv(config.REPORTS_DIR / "experiment_weekly.csv", index=False)
    create_charts(night_res, weekly_df)

    payload = {
        "randomization": rand_checks,
        "night_primary": night_res,
        "day_halo": day_res,
        "novelty": novelty,
        "night15_exploratory": night15,
        "bootstrap_iters": BOOTSTRAP_ITERS,
        "random_seed": RANDOM_SEED,
    }
    json_out = config.PROCESSED_DATA_DIR / "phase4_experiment_results.json"
    json_out.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    return payload


if __name__ == "__main__":
    out = run_phase4()
    print("=== RANDOMIZATION & SRM ===")
    r = out["randomization"]
    print(f"Total={r['total_assigned_users']} (T={r['treatment_users']}, C={r['control_users']}), "
          f"SRM chi2={r['srm_chi2']:.4f}, p={r['srm_p_value']:.4f}, flag={r['srm_flag']}")
    print(f"City balance chi2={r['city_balance_chi2']:.4f}, p={r['city_balance_p_value']:.4f}")
    print(pd.DataFrame(r["balance_table"]).to_string(index=False))

    print("\n=== PRIMARY NIGHT OUTCOMES ===")
    for k in ("conversion_rate", "orders_per_assigned_user", "aov_conditional",
              "cm_variable_per_user", "cm_loaded_per_user", "cm_variable_per_order", "cm_loaded_per_order"):
        m = out["night_primary"][k]
        print(f"{k:26s} | T={m['treatment']:10.5f} | C={m['control']:10.5f} | diff={m['diff']:+10.5f} | "
              f"lift={m['rel_lift_pct']:+7.2f}% | 95%CI=[{m['ci_low']:+.5f}, {m['ci_high']:+.5f}] | p={m['p_value']:.4g}")

    print("\n=== DAYTIME HALO EFFECT ===")
    for k in ("conversion_rate", "orders_per_assigned_user", "aov_conditional", "cm_variable_per_user"):
        m = out["day_halo"][k]
        print(f"{k:26s} | T={m['treatment']:10.5f} | C={m['control']:10.5f} | diff={m['diff']:+10.5f} | "
              f"lift={m['rel_lift_pct']:+7.2f}% | 95%CI=[{m['ci_low']:+.5f}, {m['ci_high']:+.5f}] | p={m['p_value']:.4g}")

    print("\n=== WEEKLY NOVELTY TABLE ===")
    print(pd.DataFrame(out["novelty"]["weekly_table"]).to_string(index=False))
    print("Interaction (orders ~ treat * week_idx):", out["novelty"]["interaction_orders"])
    print("Interaction (cm_var ~ treat * week_idx):", out["novelty"]["interaction_cm_variable"])

    print("\n=== NIGHT15 EXPLORATORY ===")
    print("Adoption test:", out["night15_exploratory"]["adoption_test"])
    print(pd.DataFrame(out["night15_exploratory"]["breakdown"]).to_string(index=False))
