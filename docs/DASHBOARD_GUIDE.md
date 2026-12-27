# Zippto Night Owl — Streamlit Dashboard Guide (M5)

## Live Deployment & Local Launch

- **Live Public Dashboard:** https://zippto-night-owl-fgjhfgeufhu9uikqectxtv.streamlit.app/

Run locally:

```bash
streamlit run app/dashboard.py
```

By default, local Streamlit runs at `http://localhost:8501`.

## Architecture

- **`app/dashboard.py`** — Main interactive dashboard with 10 KPI cards, 5 global sidebar filters, 7 core analytical tabs, and 2 bonus tabs.
- **`app/components/data_loader.py`** — Cached (`@st.cache_data`) read-only DuckDB queries, centralized filtering, and KPI computation.
- **`app/components/ask_data.py`** — Deterministic, read-only "Ask the Data" SQL interface with strict table whitelisting, write/DDL keyword blocking, and PII column guards.

## Global Sidebar Filters

Every filter consistently updates all KPI cards, charts, and drill-down tables:
1. **City** (`Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`)
2. **Hour band** (`Night (00-03)`, `Day (06-21)`, `Late Evening (22-23)`)
3. **Week range** (`9`–`16`)
4. **Night / Day** (`Night`, `Day`)
5. **Experiment group** (`control`, `free_delivery`)

## KPI Cards (10)

1. Delivered Orders
2. Gross GMV (₹)
3. Net GMV (₹, GMV − Refunds)
4. AOV (GMV, ₹)
5. Contribution Margin (₹, refund-adjusted & store-cost loaded)
6. CM / Order (₹)
7. Night Order Share (%)
8. Night Repeat Rate (%)
9. On-Time % (`<= promised_minutes`)
10. Refund Rate (% of Gross GMV)

## Dashboard Tabs & Drill-Downs

1. **Executive Overview:** Daily delivered orders and net GMV trends (Night vs. Day).
2. **Night vs Day:** CM/order, on-time %, refund rate comparisons, and summary table.
3. **City Performance:** Net GMV ranking, CM/order by city, and interactive **City → Hour Band drill-down**.
4. **Unit Economics:** Hourly CM/order (`00`–`23` IST), night variable CM vs. store fixed cost, and **Hour-level drill-down**.
5. **Experiment Analysis:** Phase 4 causal SRM & lift cards, 95% CI comparison plots, weekly novelty decay chart, and **Experiment-group drill-down**.
6. **Customer Retention:** Night repeat rate, active/repeat counts, and night order frequency histogram.
7. **Weekly Trends:** Weekly orders trend and **Week-level drill-down** table.
8. **Bonus: Forecast & Halo:** 4-week demand forecast (W17–W20) with 95% PI, model evaluation (MAE/WAPE), and observational daytime halo table.
9. **Bonus: Ask the Data:** Safe read-only SQL query interface displaying generated SQL alongside validated aggregated results.

## Privacy & Security

- Opens DuckDB in strict `read_only=True` mode.
- Never displays customer names, emails, phones, or raw `customer_id`s in tables, charts, or drill-downs.
- "Ask the Data" restricts queries to 6 approved tables (`delivered_orders`, `store_nights_spine`, `stores_clean`, `cost_rider_by_hour`, `experiment_assignment_clean`, `data_quality_audit`) and blocks `SELECT *` on user-level tables plus all write/DDL commands.
