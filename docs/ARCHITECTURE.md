# Zippto Night Owl — Architecture

## 1. System Overview

Zippto Night Owl uses a lightweight, reproducible local lakehouse architecture centered on **DuckDB** (`data/processed/zippto_night_owl.duckdb`), **Python** ETL/statistical modules (`src/`), standalone **SQL** scripts (`sql/`), and a **Streamlit + Plotly** interactive dashboard (`app/`).

```mermaid
flowchart LR
    RAW["data/raw/\n(immutable CSV & JSON)"] --> ETL["src/clean.py\n+ sql/01_clean_pipeline.sql"]
    ETL --> DB["data/processed/\nzippto_night_owl.duckdb"]
    DB --> BQ["sql/02_business_qs.sql\n(Q1–Q12 & M1)"]
    DB --> UE["src/economics.py\n(M2 Unit Economics)"]
    DB --> EXP["src/experiment.py\n(M4 A/B Analysis)"]
    DB --> FC["src/forecast.py\n(Bonus Analyses)"]
    DB --> APP["app/dashboard.py\n+ app/components/ (M5)"]
    BQ --> RPT["reports/ & docs/\n(M3, M6, M7)"]
    UE --> RPT
    EXP --> RPT
    FC --> RPT
```

## 2. Layer Responsibilities

| Layer | Path | Responsibility |
|---|---|---|
| Raw Data | `data/raw/` | Read-only source files (`orders.csv`, `customers.csv`, `experiment_assignment.csv`, `riders.csv`, `stores.csv`, `cost_sheet.json`, `cost_rider_by_hour.csv`). Never mutated or committed to Git. |
| Configuration | `src/config.py` | Single source of truth for paths, timezone rules, launch/night boundaries, city mappings, cost parameters, and quality constants. |
| Cleaning & Audit | `src/clean.py`, `sql/01_clean_pipeline.sql` | Standardize UTC/IST timestamps, normalize city names, deduplicate on `order_id`, quarantine test orders, link `-R` refunds to original orders, build the `896`-row `store_nights` spine, and emit M1 before/after counts. |
| Analytical Warehouse | `data/processed/zippto_night_owl.duckdb` | Stores cleaned analytical tables (`clean_orders`, `refunds_linked`, `store_nights`, `excluded_test_orders`, `cancelled_orders`, `data_quality_log`, dimensions). |
| Business Questions | `sql/02_business_qs.sql` | Exact, auditable DuckDB SQL queries producing Q1–Q12 answers. |
| Unit Economics | `src/economics.py` | Refund-adjusted primary margin build-up (plus unadjusted sensitivity check) by hour band, city, and week, allocating ₹2,300/store-night across all `896` store-nights. |
| Experiment Readout | `src/experiment.py` | SRM check, A/A balance check, conversion/frequency/AOV/margin lift with 95% CIs and p-values, `NIGHT15` promo uptake check, and weekly novelty-effect analysis using all `42,000` assigned users. |
| Dashboard | `app/` + `app/components/` | Streamlit + Plotly UI with filters (city, hour band, week, experiment group) and drill-downs (aggregated; zero customer PII). |
| Verification | `tests/` | `pytest` suite covering config, data-cleaning invariants, unit economics reconciliation, and experiment denominators. |
| Documentation | `docs/`, `reports/` | Audit log, architecture, memory, code review log, CFO memo (M6), AI judgment log (M7), and final report artifacts. |

## 3. Planned DuckDB Schema (Phase 2)

- `dim_customers` — 42,000 customers (`customer_id`, `city`, `signup_date`)
- `dim_stores` — 28 stores (`store_id`, `city`, `night_enabled`)
- `dim_riders` — 240 riders (`rider_id`, `city`)
- `dim_experiment` — 42,000 assignments (`customer_id`, `experiment_group`, `assigned_at`)
- `dim_cost_rider_by_hour` — 24 rows (`hour`, `rider_cost_per_order`)
- `fact_store_nights` — Complete spine of `16 × 56 = 896` night-enabled store-nights since launch (`store_id`, `city`, `night_date_ist`, `delivered_order_count`, `store_night_cost`)
- `fact_orders_clean` — `316,981` non-test `DELIVERED` orders enriched with `created_at_ist`, `hour_ist`, `is_night`, `post_launch`, `week_num`, `city_clean`, `refund_gmv`, `net_gmv`, `rider_cost`, `packaging_cost`, `allocated_store_night_cost`, `experiment_group`, `night_enabled`
- `fact_orders_cancelled` — `8,661` non-test `CANCELLED` orders
- `fact_orders_test` — `900` unique quarantined test orders (`is_test = True`)
- `audit_data_quality` — Before/after row counts for every cleaning step (M1)

## 4. Planned Implementation Sequence

1. **Phase 0 (Complete):** Dataset investigation and `docs/DATA_AUDIT.md`.
2. **Phase 1 (Complete):** Directory structure, Python environment, `src/config.py`, architecture docs, and initial tests.
3. **Phase 2:** Data cleaning pipeline (`src/clean.py`, `sql/01_clean_pipeline.sql`), DuckDB build, and data-quality unit tests (M1).
4. **Phase 3:** The 12 business questions (`sql/02_business_qs.sql`) and unit economics engine (`src/economics.py`) with refund-adjusted primary margin and unadjusted sensitivity (M2, M3).
5. **Phase 4:** Experiment readout (`src/experiment.py`) — randomization/SRM, lift, CIs, novelty effect, and `NIGHT15` promo uptake check (M4).
6. **Phase 5:** Bonus analyses (daytime halo effect, 4-week night demand forecast, optional ask-the-data).
7. **Phase 6:** Streamlit dashboard (`app/`) with filters and PII-free drill-downs (M5).
8. **Phase 7:** Final report, 1-page CFO memo (M6), AI judgment log (M7), and PDF export.

## 5. Data Protection & Privacy Principles

- Raw data in `data/raw/` is strictly read-only.
- Customer-level CSVs, raw zips, and local DuckDB/Parquet files are excluded from Git via `.gitignore`.
- No customer PII is ever displayed in reports, PDFs, or dashboard drill-downs (aggregations only; `customer_id` never rendered in UI tables).
