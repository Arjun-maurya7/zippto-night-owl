# Zippto Night Owl — Project Memory

This file records approved business definitions, analytical decisions, and verified dataset facts that must remain consistent across all phases.

## Approved Decisions (Signed Off After Phase 0)

| # | Topic | Approved Decision |
|---|---|---|
| 1 | Duplicate removal (Q10 & M1) | Remove **3,702** duplicate order rows: **1,133** exact duplicates + **2,569** cross-system duplicates (`order_id` grain after normalizing timestamps and city spellings). |
| 2 | Primary contribution margin (Q6 & M2) | Use **refund-adjusted net revenue** as the primary contribution-margin calculation. |
| 3 | Sensitivity analysis (M2) | Include a secondary sensitivity analysis **without** refund adjustments (literal `cost_sheet.json` formula). |
| 4 | Promo code check (M4) | Explicitly analyze `NIGHT15` promo uptake across `free_delivery` vs. `control` experiment groups. |
| 5 | Night store fixed cost (Q6 & M2) | Include **all 896 store-nights** (`16` night-enabled stores × `56` nights) in night store-cost accounting (`896 × ₹2,300 = ₹2,060,800`). |
| 6 | Experiment denominator (Q12 & M4) | Use **all 42,000 assigned users** (including the `1,598` zero-order users) as denominators for per-user experiment metrics. |
| 7 | Analytical database | Use **DuckDB** (`data/processed/zippto_night_owl.duckdb`). |

## Fixed Business Definitions

- **Night:** Orders placed between `00:00` and `04:00` IST (`hour_ist IN (0, 1, 2, 3)`). Everything else is **day**.
- **Since launch:** Orders placed on or after `2026-09-28 00:00:00` IST (Week 9 onward; 56 nights through `2026-11-22`).
- **Timezones:** `legacy_pos` → UTC (`...Z`), convert to IST (`Asia/Kolkata`, UTC+05:30). `app` → naive IST.
- **City canonicalization:** 13 raw spellings → `{Bengaluru, Mumbai, Gurugram, Hyderabad}`.
- **Refund linkage:** Refund rows (`status = 'REFUNDED'`) carry `-R` suffix on `order_id` and are stamped +6.0 hours after the original order. Always strip `-R` and attribute refunds to the **original order's** timestamp, period, and hour band.
- **Test orders:** Exclude `is_test = True` (100% overlap with `customer_id = 'C_TEST_QA'`).
- **Cost parameters:**
  - Gross margin on goods: `22%` (`0.22`)
  - Packaging cost: `₹7.00` per order
  - Night store cost: `₹2,300.00` per night-enabled store per night
  - Hourly rider cost: `₹58` (`00`–`03`), `₹42` (`04`–`05`, `22`–`23`), `₹34` (`06`–`21`)

## Verified Dataset Baseline (from Phase 0)

- Raw `orders.csv`: `340,249` rows
- Unique `order_id`s: `336,547`
- Non-test rows after `order_id` dedup: `335,647` (`DELIVERED`: `316,981`; `REFUNDED`: `10,005`; `CANCELLED`: `8,661`)
- UTC-stamped raw rows (`legacy_pos`): `102,224`
- Customers / experiment assignments: `42,000` (`free_delivery`: `21,098`; `control`: `20,902`)
- Stores: `28` (`16` night-enabled, `12` day-only)
- Riders: `240` (`60` per city)

## Phase Log

- **Phase 0:** Complete — `docs/DATA_AUDIT.md`
- **Phase 1:** Complete — Foundation, config, docs, initial tests
- **Phase 2:** Complete — `src/clean.py`, DuckDB warehouse (`data/processed/zippto_night_owl.duckdb`), `docs/DATA_QUALITY_REPORT.md`, 17/17 pytest passing
- **Phase 3:** Complete — `sql/02_business_questions.sql`, `sql/03_unit_economics.sql`, `src/economics.py`, `reports/business_answers.csv`, `docs/BUSINESS_ANSWERS.md`, `docs/UNIT_ECONOMICS.md`
- **Phase 4:** Complete — `src/experiment.py`, `docs/EXPERIMENT_ANALYSIS.md`, `reports/experiment_summary.csv`, `reports/experiment_weekly.csv`, Plotly CI & novelty charts
- **Phase 5:** Complete — `app/dashboard.py`, `app/components/`, `src/forecast.py`, `docs/DASHBOARD_GUIDE.md`, `docs/FORECAST_ANALYSIS.md`, 42/42 pytest passing
- **Phase 6:** Complete — `docs/REPORT.md`, `docs/CFO_MEMO.md`, `src/build_pdf.py`, `reports/Zippto_Night_Owl_Final_Report.pdf`, `docs/FINAL_QA_REPORT.md`
- **Phase 7:** Complete — Pushed to https://github.com/Arjun-maurya7/zippto-night-owl and deployed live at https://zippto-night-owl-fgjhfgeufhu9uikqectxtv.streamlit.app/
