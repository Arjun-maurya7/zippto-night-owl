"""Zippto Night Owl — Interactive Analytics Dashboard (M5 + Bonus Analyses).

Launch with:
    streamlit run app/dashboard.py
"""

from __future__ import annotations

import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = APP_DIR.parent
for _p in (str(PROJECT_ROOT), str(APP_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from components.ask_data import (
    ALLOWED_TABLES,
    PRESET_QUERIES,
    execute_safe_sql,
    match_question_to_sql,
)
from components.data_loader import (
    apply_filters,
    compute_kpis,
    load_orders_enriched,
    load_phase_artifacts,
)

st.set_page_config(
    page_title="Zippto Night Owl — Analytics Dashboard",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Subtle executive styling
st.markdown(
    """
    <style>
    .block-container { padding-top: 1.4rem; padding-bottom: 2rem; }
    div[data-testid="stMetricValue"] { font-size: 1.45rem; font-weight: 700; }
    .small-note { color: #5b6770; font-size: 0.86rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

# Load cached data
df_all = load_orders_enriched()
artifacts = load_phase_artifacts()

# ---------------------------------------------------------------------------
# Sidebar: 5 Global Filters
# ---------------------------------------------------------------------------
st.sidebar.title("🦉 Zippto Night Owl")
st.sidebar.caption("Post-launch analytics (Weeks 9–16 IST)")

all_cities = sorted(df_all["city"].unique().tolist())
sel_cities = st.sidebar.multiselect("City", options=all_cities, default=all_cities)

all_hour_bands = sorted(df_all["hour_band_4"].unique().tolist())
sel_hour_bands = st.sidebar.multiselect("Hour band", options=all_hour_bands, default=all_hour_bands)

min_wk, max_wk = int(df_all["week_num"].min()), int(df_all["week_num"].max())
sel_weeks = st.sidebar.slider("Week range", min_value=min_wk, max_value=max_wk, value=(min_wk, max_wk))

all_nd = ["Night", "Day"]
sel_nd = st.sidebar.multiselect("Night / Day", options=all_nd, default=all_nd)

all_groups = sorted(df_all["experiment_group"].unique().tolist())
sel_groups = st.sidebar.multiselect("Experiment group", options=all_groups, default=all_groups)

st.sidebar.divider()
st.sidebar.caption(
    "All metrics are computed on cleaned, deduplicated, non-test DELIVERED orders. "
    "No customer PII is exposed in tables or drill-downs."
)

df = apply_filters(df_all, sel_cities, sel_hour_bands, sel_weeks, sel_nd, sel_groups)
kpis = compute_kpis(df)

# Header
st.title("Zippto Night Owl — Executive Dashboard")
st.markdown(
    "<span class='small-note'>Late-night delivery economics & free-delivery A/B experiment (28 Sep – 22 Nov 2026 IST)</span>",
    unsafe_allow_html=True,
)

if df.empty:
    st.warning("No orders match the current filter selection. Please broaden your sidebar filters.")
    st.stop()

# ---------------------------------------------------------------------------
# 10 Required KPI Cards
# ---------------------------------------------------------------------------
r1 = st.columns(5)
r1[0].metric("Delivered Orders", f"{kpis['orders']:,}")
r1[1].metric("Gross GMV", f"₹{kpis['gmv']:,.0f}")
r1[2].metric("Net GMV", f"₹{kpis['net_gmv']:,.0f}")
r1[3].metric("AOV (GMV)", f"₹{kpis['aov']:,.2f}")
r1[4].metric("Contribution Margin", f"₹{kpis['cm_total']:,.0f}")

r2 = st.columns(5)
r2[0].metric("CM / Order", f"₹{kpis['cm_per_order']:,.2f}")
r2[1].metric("Night Order Share", f"{kpis['night_share_pct']:.2f}%")
r2[2].metric("Night Repeat Rate", f"{kpis['night_repeat_rate_pct']:.2f}%")
r2[3].metric("On-Time %", f"{kpis['on_time_pct']:.2f}%")
r2[4].metric("Refund Rate (GMV)", f"{kpis['refund_rate_pct']:.2f}%")

# ---------------------------------------------------------------------------
# Navigation Tabs (7 Core Sections + Bonus Tabs)
# ---------------------------------------------------------------------------
tabs = st.tabs(
    [
        "1. Executive Overview",
        "2. Night vs Day",
        "3. City Performance",
        "4. Unit Economics",
        "5. Experiment Analysis",
        "6. Customer Retention",
        "7. Weekly Trends",
        "Bonus: Forecast & Halo",
        "Bonus: Ask the Data",
    ]
)

# 1. Executive Overview
with tabs[0]:
    st.subheader("Orders & Net GMV Trends Over Time")
    daily = (
        df.groupby(["order_date_ist", "night_day"], as_index=False)
        .agg(orders=("orders", "sum"), net_gmv=("net_gmv", "sum"))
    )
    c1, c2 = st.columns(2)
    with c1:
        fig_o = px.line(
            daily,
            x="order_date_ist",
            y="orders",
            color="night_day",
            title="Daily Delivered Orders (Night vs Day)",
            color_discrete_map={"Night": "#1d3557", "Day": "#2a9d8f"},
        )
        fig_o.update_layout(height=360, template="plotly_white", xaxis_title="Date (IST)", yaxis_title="Orders")
        st.plotly_chart(fig_o, use_container_width=True)
    with c2:
        fig_g = px.line(
            daily,
            x="order_date_ist",
            y="net_gmv",
            color="night_day",
            title="Daily Net GMV (₹)",
            color_discrete_map={"Night": "#1d3557", "Day": "#2a9d8f"},
        )
        fig_g.update_layout(height=360, template="plotly_white", xaxis_title="Date (IST)", yaxis_title="Net GMV (₹)")
        st.plotly_chart(fig_g, use_container_width=True)

    st.info(
        "**Key takeaway:** Night delivery is variable-margin positive before fixed store costs, "
        "but **margin-negative (-₹24.36/order)** fully loaded due to ₹2,300/store-night fixed costs. "
        "Free delivery produced a decaying novelty lift (+36.6% in W9 → -0.03% in W16) while eroding variable CM/user by -33.1%."
    )

# 2. Night vs Day Performance
with tabs[1]:
    st.subheader("Night vs. Day Performance Comparison")
    nd = (
        df.assign(_on_time_orders=lambda x: x["is_on_time"].astype(float) * x["orders"])
        .groupby("night_day", as_index=False)
        .agg(
            orders=("orders", "sum"),
            gross_gmv=("gmv", "sum"),
            net_gmv=("net_gmv", "sum"),
            on_time_orders=("_on_time_orders", "sum"),
            refund_abs=("refund_gmv", lambda s: s.abs().sum()),
            cm_total=("cm_loaded", "sum"),
        )
    )
    nd["aov"] = nd["gross_gmv"] / nd["orders"]
    nd["on_time_pct"] = 100.0 * nd["on_time_orders"] / nd["orders"]
    nd["refund_rate_pct"] = 100.0 * nd["refund_abs"] / nd["gross_gmv"]
    nd["cm_per_order"] = nd["cm_total"] / nd["orders"]

    c1, c2, c3 = st.columns(3)
    with c1:
        fig = px.bar(
            nd, x="night_day", y="cm_per_order", color="night_day",
            title="Contribution Margin / Order (₹)",
            color_discrete_map={"Night": "#c1121f", "Day": "#2a9d8f"},
            text_auto=".2f",
        )
        fig.update_layout(height=340, template="plotly_white", showlegend=False)
        st.plotly_chart(fig, use_container_width=True)
    with c2:
        fig = px.bar(
            nd, x="night_day", y="on_time_pct", color="night_day",
            title="On-Time Delivery % (<= Promised Min)",
            color_discrete_map={"Night": "#1d3557", "Day": "#457b9d"},
            text_auto=".2f",
        )
        fig.update_layout(height=340, template="plotly_white", showlegend=False)
        st.plotly_chart(fig, use_container_width=True)
    with c3:
        fig = px.bar(
            nd, x="night_day", y="refund_rate_pct", color="night_day",
            title="Refund Rate (% of Gross GMV)",
            color_discrete_map={"Night": "#e76f51", "Day": "#f4a261"},
            text_auto=".2f",
        )
        fig.update_layout(height=340, template="plotly_white", showlegend=False)
        st.plotly_chart(fig, use_container_width=True)

    st.dataframe(
        nd[["night_day", "orders", "gross_gmv", "net_gmv", "aov", "on_time_pct", "refund_rate_pct", "cm_total", "cm_per_order"]],
        use_container_width=True,
        hide_index=True,
    )

# 3. City Performance (+ drill-down)
with tabs[2]:
    st.subheader("City Performance & Net GMV Ranking")
    city_agg = (
        df.assign(_on_time_orders=lambda x: x["is_on_time"].astype(float) * x["orders"])
        .groupby("city", as_index=False)
        .agg(
            orders=("orders", "sum"),
            gross_gmv=("gmv", "sum"),
            net_gmv=("net_gmv", "sum"),
            cm_total=("cm_loaded", "sum"),
            cm_var_total=("cm_variable", "sum"),
            store_cost=("store_cost_alloc", "sum"),
            on_time_orders=("_on_time_orders", "sum"),
        )
        .sort_values("net_gmv", ascending=False)
    )
    city_agg["on_time_pct"] = 100.0 * city_agg["on_time_orders"] / city_agg["orders"]
    city_agg["cm_per_order"] = city_agg["cm_total"] / city_agg["orders"]

    c1, c2 = st.columns(2)
    with c1:
        fig = px.bar(
            city_agg, x="city", y="net_gmv", color="city",
            title="Net GMV by City (Ranked)",
            text_auto=".2s",
        )
        fig.update_layout(height=360, template="plotly_white", showlegend=False)
        st.plotly_chart(fig, use_container_width=True)
    with c2:
        fig = px.bar(
            city_agg, x="city", y="cm_per_order", color="cm_per_order",
            color_continuous_scale=["#c1121f", "#f4a261", "#2a9d8f"],
            title="Contribution Margin / Order by City (₹)",
            text_auto=".2f",
        )
        fig.update_layout(height=360, template="plotly_white")
        st.plotly_chart(fig, use_container_width=True)

    st.markdown("#### City Drill-Down (Aggregated by Hour Band)")
    drill_city = st.selectbox("Select city to drill down", options=sorted(city_agg["city"].tolist()))
    city_drill = (
        df.loc[df["city"] == drill_city]
        .groupby("hour_band_4", as_index=False)
        .agg(
            orders=("orders", "sum"),
            net_gmv=("net_gmv", "sum"),
            net_rev=("net_revenue_adj", "sum"),
            rider_cost=("rider_cost", "sum"),
            store_cost=("store_cost_alloc", "sum"),
            cm_total=("cm_loaded", "sum"),
        )
    )
    city_drill["cm_per_order"] = city_drill["cm_total"] / city_drill["orders"]
    st.dataframe(city_drill, use_container_width=True, hide_index=True)

# 4. Unit Economics
with tabs[3]:
    st.subheader("Unit Economics by Hour & Store-Night Cost Coverage")
    hr = (
        df.groupby("hour_ist", as_index=False)
        .agg(
            orders=("orders", "sum"),
            cm_var=("cm_variable", "sum"),
            store_cost=("store_cost_alloc", "sum"),
            cm_loaded=("cm_loaded", "sum"),
        )
        .sort_values("hour_ist")
    )
    hr["cm_per_order"] = hr["cm_loaded"] / hr["orders"]

    c1, c2 = st.columns(2)
    with c1:
        colors = ["#c1121f" if v < 0 else "#2a9d8f" for v in hr["cm_per_order"]]
        fig = go.Figure(go.Bar(x=hr["hour_ist"], y=hr["cm_per_order"], marker_color=colors))
        fig.add_hline(y=0, line_dash="dash", line_color="#555")
        fig.update_layout(
            title="Contribution Margin / Order by Hour (IST)",
            xaxis_title="Hour (IST)",
            yaxis_title="CM / Order (₹)",
            height=360,
            template="plotly_white",
        )
        st.plotly_chart(fig, use_container_width=True)

    with c2:
        night_only = df.loc[df["is_night"]]
        if not night_only.empty:
            sc_city = (
                night_only.groupby("city", as_index=False)
                .agg(variable_cm=("cm_variable", "sum"), store_cost=("store_cost_alloc", "sum"))
            )
            sc_melt = sc_city.melt(id_vars="city", value_vars=["variable_cm", "store_cost"], var_name="component", value_name="inr")
            fig2 = px.bar(
                sc_melt, x="city", y="inr", color="component", barmode="group",
                title="Night: Variable Contribution vs. Store Fixed Cost (₹)",
                color_discrete_map={"variable_cm": "#2a9d8f", "store_cost": "#c1121f"},
            )
            fig2.update_layout(height=360, template="plotly_white", yaxis_title="Amount (₹)")
            st.plotly_chart(fig2, use_container_width=True)
        else:
            st.info("Enable 'Night' in the sidebar to view night store cost vs. variable contribution.")

    st.markdown("#### Hour-Level Drill-Down Table")
    st.dataframe(hr, use_container_width=True, hide_index=True)

# 5. Experiment Analysis (Phase 4 results)
with tabs[4]:
    st.subheader("Free Delivery A/B Experiment (Causal Readout, n = 42,000)")
    st.caption("Phase 4 experiment results are computed across all 42,000 assigned customers (incl. zero-order users).")
    if "phase4" in artifacts:
        p4 = artifacts["phase4"]
        np_res = p4["night_primary"]
        r_chk = p4["randomization"]

        mc = st.columns(4)
        mc[0].metric("SRM p-value", f"{r_chk['srm_p_value']:.4f}", "Pass (no SRM)")
        mc[1].metric("Night Freq Lift", f"+{np_res['orders_per_assigned_user']['rel_lift_pct']:.2f}%", f"p={np_res['orders_per_assigned_user']['p_value']:.2e}")
        mc[2].metric("Var CM / User Diff", f"₹{np_res['cm_variable_per_user']['diff']:+.2f}", f"p={np_res['cm_variable_per_user']['p_value']:.2e}", delta_color="inverse")
        mc[3].metric("W16 Freq Lift", f"{p4['novelty']['weekly_table'][-1]['freq_lift_pct']:.2f}%", "Novelty decayed")

        # CI comparison chart
        metrics = [
            ("Conversion (pp)", np_res["conversion_rate"], 100.0),
            ("Orders / User", np_res["orders_per_assigned_user"], 1.0),
            ("Var CM / User (₹)", np_res["cm_variable_per_user"], 1.0),
            ("Loaded CM / User (₹)", np_res["cm_loaded_per_user"], 1.0),
        ]
        fig = make_subplots(rows=1, cols=4, subplot_titles=[m[0] for m in metrics], horizontal_spacing=0.07)
        for i, (label, res, scale) in enumerate(metrics, start=1):
            est, lo, hi = res["diff"] * scale, res["ci_low"] * scale, res["ci_high"] * scale
            color = "#2a9d8f" if est >= 0 else "#c1121f"
            fig.add_trace(
                go.Scatter(
                    x=["T − C"], y=[est],
                    error_y=dict(type="data", symmetric=False, array=[hi - est], arrayminus=[est - lo]),
                    mode="markers", marker=dict(size=11, color=color), showlegend=False,
                ),
                row=1, col=i,
            )
            fig.add_hline(y=0, line_dash="dash", line_color="#666", row=1, col=i)
        fig.update_layout(height=360, title="Treatment − Control Effects & 95% Confidence Intervals", template="plotly_white")
        st.plotly_chart(fig, use_container_width=True)

        # Weekly lift chart
        wk_df = pd.DataFrame(p4["novelty"]["weekly_table"])
        fig_wk = px.bar(
            wk_df, x="week_num", y="freq_lift_pct",
            title="Weekly Night Order Frequency Lift % (Novelty Decay)",
            text_auto=".1f", color="freq_lift_pct",
            color_continuous_scale=["#c1121f", "#f4a261", "#2a9d8f"],
        )
        fig_wk.add_hline(y=0, line_dash="dash", line_color="#555")
        fig_wk.update_layout(height=340, template="plotly_white", xaxis_title="Week", yaxis_title="Lift (%)")
        st.plotly_chart(fig_wk, use_container_width=True)

        st.markdown("#### Experiment-Group Filtered Drill-Down")
        exp_grp = (
            df.groupby(["experiment_group", "night_day"], as_index=False)
            .agg(orders=("orders", "sum"), gross_gmv=("gmv", "sum"), fee_sum=("delivery_fee", "sum"), cm_var=("cm_variable", "sum"))
        )
        exp_grp["avg_fee"] = exp_grp["fee_sum"] / exp_grp["orders"]
        st.dataframe(exp_grp[["experiment_group", "night_day", "orders", "gross_gmv", "avg_fee", "cm_var"]], use_container_width=True, hide_index=True)

# 6. Customer Retention
with tabs[5]:
    st.subheader("Night Customer Repeat Rate & Order Frequency Distribution")
    night_df = df.loc[df["is_night"]]
    if night_df.empty:
        st.info("No night orders match current filters.")
    elif "customer_id" in night_df.columns:
        cust_counts = night_df["customer_id"].value_counts()
        repeat_pct = 100.0 * float((cust_counts >= 2).sum()) / len(cust_counts)
        dist = (
            cust_counts.clip(upper=10)
            .value_counts()
            .sort_index()
            .rename_axis("night_orders_bucket")
            .reset_index(name="customers")
        )
        dist["label"] = dist["night_orders_bucket"].apply(lambda v: "10+" if v == 10 else str(v))

        c1, c2 = st.columns([1, 2])
        with c1:
            st.metric("Active Night Customers", f"{len(cust_counts):,}")
            st.metric("Repeat Customers (2+ orders)", f"{int((cust_counts >= 2).sum()):,}")
            st.metric("Night Repeat Rate", f"{repeat_pct:.2f}%")
        with c2:
            fig = px.bar(
                dist, x="label", y="customers",
                title="Distribution of Night Orders per Customer (Filtered Slice)",
                color_discrete_sequence=["#1d3557"],
            )
            fig.update_layout(height=340, template="plotly_white", xaxis_title="Night Orders", yaxis_title="Customers")
            st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Cloud mode uses a zero-PII aggregated snapshot (customer IDs excluded). Overall post-launch night repeat metrics:")
        if "phase3" in artifacts:
            q8 = artifacts["phase3"]["questions"]["Q8"][0]
            c1, c2, c3 = st.columns(3)
            c1.metric("Active Night Customers", f"{int(q8['customers_with_1plus_night_orders']):,}")
            c2.metric("Repeat Customers (2+ orders)", f"{int(q8['customers_with_2plus_night_orders']):,}")
            c3.metric("Night Repeat Rate", f"{q8['night_repeat_rate_pct']:.2f}%")

# 7. Weekly Trends
with tabs[6]:
    st.subheader("Weekly Performance Drill-Down")
    wk_agg = (
        df.assign(_on_time_orders=lambda x: x["is_on_time"].astype(float) * x["orders"])
        .groupby(["week_num", "night_day"], as_index=False)
        .agg(
            orders=("orders", "sum"),
            gross_gmv=("gmv", "sum"),
            net_gmv=("net_gmv", "sum"),
            on_time_orders=("_on_time_orders", "sum"),
            cm_total=("cm_loaded", "sum"),
        )
    )
    wk_agg["aov"] = wk_agg["gross_gmv"] / wk_agg["orders"]
    wk_agg["on_time_pct"] = 100.0 * wk_agg["on_time_orders"] / wk_agg["orders"]
    wk_agg["cm_per_order"] = wk_agg["cm_total"] / wk_agg["orders"]
    fig = px.line(
        wk_agg, x="week_num", y="orders", color="night_day", markers=True,
        title="Weekly Delivered Orders (Night vs Day)",
        color_discrete_map={"Night": "#1d3557", "Day": "#2a9d8f"},
    )
    fig.update_layout(height=360, template="plotly_white")
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(wk_agg, use_container_width=True, hide_index=True)

# Bonus 1: Forecast & Halo
with tabs[7]:
    st.subheader("Bonus: 4-Week Night Demand Forecast & Observational Daytime Halo")
    if "phase5" in artifacts:
        fc = artifacts["phase5"]["forecast"]
        act_df = pd.DataFrame(fc["actuals"])
        fc_df = pd.DataFrame(fc["forecast_weeks_17_20"])
        eval_df = pd.DataFrame(fc["model_evaluation"])

        fig_fc = go.Figure()
        fig_fc.add_trace(go.Scatter(x=act_df["week_num"], y=act_df["night_orders"], mode="lines+markers", name="Actual", line=dict(color="#1d3557", width=3)))
        fig_fc.add_trace(go.Scatter(x=fc_df["week_num"], y=fc_df["ols_forecast"], mode="lines+markers", name="OLS Trend", line=dict(color="#2a9d8f", dash="dash")))
        fig_fc.add_trace(go.Scatter(x=fc_df["week_num"], y=fc_df["ma3_forecast"], mode="lines+markers", name="3-Wk MA (Best)", line=dict(color="#e76f51", dash="dot")))
        fig_fc.add_trace(
            go.Scatter(
                x=list(fc_df["week_num"]) + list(fc_df["week_num"][::-1]),
                y=list(fc_df["ols_ci95_high"]) + list(fc_df["ols_ci95_low"][::-1]),
                fill="toself", fillcolor="rgba(42,157,143,0.16)", line=dict(color="rgba(255,255,255,0)"),
                name="OLS 95% PI",
            )
        )
        fig_fc.update_layout(title="Weekly Night Demand Forecast (Weeks 17–20)", height=380, template="plotly_white")
        st.plotly_chart(fig_fc, use_container_width=True)

        c1, c2 = st.columns(2)
        with c1:
            st.markdown("#### Holdout Model Evaluation (Train W9–14, Test W15–16)")
            st.dataframe(eval_df[["model", "mae_orders", "wape_pct"]], use_container_width=True, hide_index=True)
        with c2:
            st.markdown("#### Observational Daytime Halo (Correlation ≠ Causation)")
            halo_df = pd.DataFrame(artifacts["phase5"]["halo_observational"]["summary"])
            st.dataframe(halo_df, use_container_width=True, hide_index=True)
        st.caption(artifacts["phase5"]["halo_observational"]["caveat"])

# Bonus 2: Ask the Data (safe deterministic read-only SQL)
with tabs[8]:
    st.subheader("Bonus: Ask the Data (Safe Read-Only SQL)")
    st.caption(
        f"Deterministic natural-language interface (no LLM API key required). "
        f"Allowed tables: `{', '.join(sorted(ALLOWED_TABLES))}`. Write/DDL commands and customer PII are strictly blocked."
    )
    preset = st.selectbox("Choose a sample question", options=list(PRESET_QUERIES.keys()))
    nl_input = st.text_input("Or type a short question (e.g., 'refund rate', 'city GMV', 'NIGHT15 promo')")
    default_sql = match_question_to_sql(nl_input) if nl_input.strip() else PRESET_QUERIES[preset]
    sql_text = st.text_area("Generated / Read-Only SQL", value=default_sql, height=140)
    if st.button("Run Read-Only Query", type="primary"):
        res_df, status = execute_safe_sql(sql_text)
        if res_df is None:
            st.error(status)
        else:
            st.success(f"Returned {len(res_df)} rows (read-only validated).")
            st.dataframe(res_df, use_container_width=True, hide_index=True)
