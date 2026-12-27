# Zippto Night Owl — Code Review & Quality Log

Tracks phase gates, verification checks, issues caught, and resolutions throughout the project.

## Phase 0 — Dataset Investigation

- **Status:** Approved
- **Key traps caught before modeling:**
  1. Cross-system duplicate `order_id` pairs (`2,569`) that survive `drop_duplicates()`.
  2. Refund `order_id`s ending in `-R` (`10,005`) rather than matching `order_id` directly.
  3. Exact `+6.0h` lag on refund timestamps causing `33` pre-launch orders to spill into post-launch dates if filtered naively.
  4. `102,224` UTC rows (`legacy_pos`) causing massive day/night and launch-boundary misclassification if parsed as IST.
  5. `1,598` zero-order customers present in `experiment_assignment.csv` who must remain in the experiment denominator.
- **Unresolved items:** None (all 7 decisions formally approved entering Phase 1).

## Phase 1 — Project Foundation & Architecture

- **Status:** Complete (awaiting Phase 2 approval)
- **Checklist:**
  - [x] Directory structure created (`data/raw`, `data/processed`, `src`, `sql`, `app/components`, `docs`, `reports`, `tests`)
  - [x] Raw data files in `data/raw/` verified untouched
  - [x] `requirements.txt` pinned with core stack (`pandas`, `numpy`, `duckdb`, `pyarrow`, `scipy`, `statsmodels`, `plotly`, `streamlit`, `pytest`)
  - [x] `.gitignore` excludes raw datasets, DuckDB/Parquet files, secrets, caches
  - [x] Centralized config implemented in `src/config.py`
  - [x] Documentation created (`README.md`, `docs/ARCHITECTURE.md`, `docs/PROJECT_MEMORY.md`, `docs/CODE_REVIEW.md`)
  - [x] Initial `pytest` suite (`tests/test_config.py`) verifies config, boundaries, city mapping, costs, and DuckDB connectivity
- **Restrictions honored:** No data cleaning, KPI calculations, dashboard, experiment analysis, PDF generation, or GitHub push executed.

## Phase 2 — Data Cleaning Pipeline & DuckDB Warehouse

- **Status:** Complete (awaiting Phase 3 approval)
- **Implementation:** `src/clean.py` + `tests/test_clean.py` + `docs/DATA_QUALITY_REPORT.md`
- **DuckDB 2.0.1 fix caught during execution:** `conn.execute(...).fetchone()` leaves open result cursors that raise `ResourceInUseException` on subsequent commands; switched warehouse loader calls to `.fetchall()`.
- **Verification:**
  - [x] `340,249` raw → `336,547` canonical (`1,133` exact + `2,569` cross-system = `3,702` duplicates removed)
  - [x] `0` business-column differences in cross-system duplicate pairs
  - [x] `102,224` raw UTC (`legacy_pos`) rows converted to IST; `0` malformed timestamps
  - [x] `13` raw city spellings mapped to `4` canonical cities; `0` unmapped; `0` cross-table mismatches
  - [x] `900` unique test orders quarantined (`917` raw minus `17` duplicate test rows)
  - [x] `10,005` `-R` refund rows linked 1:1 to `delivered_orders`; `0` orphans; `0` duplicate refund IDs
  - [x] `896` `store_nights_spine` rows built (`0` zero-order store-nights)
  - [x] Raw file SHA-256 hashes unchanged
  - [x] `pytest -v`: **17 passed in 3.58s**
- **Restrictions honored:** No Q1–Q12 answers, contribution margins, experiment analysis, dashboard, PDF, or GitHub push executed.

## Phase 3 — The 12 Business Questions & Unit Economics (M2)

- **Status:** Complete (awaiting Phase 4 approval)
- **Implementation:** `sql/02_business_questions.sql`, `sql/03_unit_economics.sql`, `src/economics.py`, `reports/business_answers.csv`, `docs/BUSINESS_ANSWERS.md`, `docs/UNIT_ECONOMICS.md`, `tests/test_analytics.py`
- **Issues caught & fixed during execution:**
  1. Q11 initially referenced `raw_created_at` instead of `raw_orders_audit.created_at` → fixed in SQL.
  2. `UE_BY_CITY_HOUR_BAND` checked `d.hour_ist` outside `GROUP BY` → switched to `hour_band_4 = 'Night (00-03)'`.
- **Restrictions honored:** No full experiment inference, dashboard, PDF, or GitHub push executed.

## Phase 4 — Randomized Experiment Analysis (M4)

- **Status:** Complete (awaiting Phase 5 approval)
- **Implementation:** `src/experiment.py`, `tests/test_experiment.py`, `docs/EXPERIMENT_ANALYSIS.md`, `reports/experiment_summary.csv`, `reports/experiment_weekly.csv`, Plotly HTML charts
- **Key statistical findings verified:**
  - [x] No SRM (`χ² = 0.9147`, `p = 0.3389`), city balance `p = 0.4925`, all pre-launch SMDs ≤ `0.031`.
  - [x] Cumulative frequency lift `+14.85%` (`p = 1.66e-10`), **but** conversion `+0.35 pp` (`p = 0.377`) and AOV `+₹0.99` (`p = 0.710`) are not significant.
  - [x] Severe novelty decay: `+36.6%` (Week 9) → `-0.03%` (Week 16); interaction `coef = -0.00337`, `p = 5.37e-14`.
  - [x] Variable CM/user drops `-₹12.73` (`-33.13%`, `p = 7.31e-54`).
  - [x] No statistically significant daytime halo (`p > 0.08` across all day metrics).
  - [x] `NIGHT15` adoption identical across arms (`18.01%` vs `18.25%`, `p = 0.592`); stacking yields `-₹47.68/order` loaded CM.
- **Restrictions honored:** No dashboard, PDF, or GitHub push executed; raw data and Phase 2/3 outputs untouched.

## Phase 5 — Streamlit Dashboard (M5) & Bonus Analyses

- **Status:** Complete (awaiting Phase 6 approval)
- **Implementation:** `app/dashboard.py`, `app/components/data_loader.py`, `app/components/ask_data.py`, `src/forecast.py`, `tests/test_phase5.py`, `docs/DASHBOARD_GUIDE.md`, `docs/FORECAST_ANALYSIS.md`
- **Verification:**
  - [x] Dashboard KPIs reconcile to Phase 3 (`173,726` post-launch orders, `16.8904%` night share, `85.7159%` repeat rate, `-₹24.36` night CM/order)
  - [x] All 5 sidebar filters propagate consistently
  - [x] Safe deterministic Ask-the-Data SQL validator blocks all write/DDL commands, multi-statements, unapproved tables, and customer PII
  - [x] `pytest -v`: **42 passed in 10.29s**
- **Live browser bugs caught & fixed:**
  1. `ModuleNotFoundError: No module named 'app.components'` inside Streamlit runtime → resolved by importing directly from `components.ask_data` / `components.data_loader` with `APP_DIR` + `PROJECT_ROOT` on `sys.path`.
  2. `ValueError: cannot insert count, already exists` in Tab 6 (`Customer Retention`) under pandas 2.3 → resolved using `.rename_axis("night_orders_bucket").reset_index(name="customers")`.
  - [x] Re-verified live at `http://localhost:8501` — **0 error banners/tracebacks** across all inspected tabs (Tabs 1, 4, 5, 6, 8).
- **Restrictions honored:** Phase 2/3/4 outputs untouched; no PDF generated; no GitHub push.

## Phase 6 — Final Report, CFO Memo (M6), AI Judgment (M7) & PDF Export

- **Status:** Complete (awaiting Phase 7 approval)
- **Implementation:** `docs/REPORT.md`, `docs/CFO_MEMO.md`, `src/build_pdf.py`, `reports/Zippto_Night_Owl_Final_Report.pdf` (`278,858 bytes`, `6` pages), `docs/FINAL_QA_REPORT.md`, updated `README.md`
- **Verification:**
  - [x] PDF generated dynamically from validated Phase 2–5 artifacts (zero hardcoded numeric overrides)
  - [x] Used `Rs.` / `INR` in ReportLab Helvetica to avoid missing `₹` glyphs
  - [x] Zero customer ID PII hits across all 10 markdown & CSV deliverables
  - [x] Full `pytest -v` re-verified (42/42 pass)
- **Restrictions honored:** No raw data modified, no Phase 2–5 outputs altered, no GitHub push, no public deployment.
