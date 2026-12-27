# Zippto Night Owl — Final Business Analytics Report

**India AI Open (Round 2 — Data Analyst, Build)**  
**Project:** Zippto Night Owl (16 Weeks: 3 August – 22 November 2026 IST)  
**Prepared:** 27 December 2026  

---

## 1. Executive Summary

Zippto launched late-night delivery (`00:00`–`03:59` IST) in Week 9 (`28 September 2026`) across 16 night-enabled dark stores in 4 cities (Bengaluru, Mumbai, Gurugram, Hyderabad), paired with a randomized A/B test waiving the `₹25` night delivery fee for half of its `42,000` customers.

This report delivers a fully reconciled, audited analysis across all mandatory requirements (**M1–M7**) and three bonus analyses (**observational daytime halo**, **4-week demand forecast**, and **safe read-only Ask the Data**).

**Key Findings:**
- **Cleaned Data Foundation (M1):** Removed **3,702 duplicate rows** (`1,133` exact + `2,569` cross-system), converted **102,224 UTC-stamped rows** (`legacy_pos`) to IST, canonicalized **13 city spellings → 4 cities**, quarantined **900 unique test orders**, and linked **10,005 `-R` refund rows** 1:1 to their original delivered orders (total cleaned delivered orders: **316,981**).
- **Unit Economics (M2):** Night delivery is **variable-margin positive (+₹45.87/order)** before store overhead, but **margin-negative (-₹24.36/order, -₹714,893.05 total over 8 weeks)** once `₹2,060,800` in fixed night store costs (`896 × ₹2,300`) are allocated. **Hyderabad (-₹54.67/order)** and **Gurugram (-₹53.49/order)** drive **77.9%** of total night losses due to low order density.
- **Experiment Readout (M4):** Randomization passed SRM (`p = 0.3389`). Blanket free delivery generated a **+14.85% cumulative frequency lift** (`p = 1.66e-10`), **but the entire lift decayed to -0.03% by Week 16** (interaction `p = 5.37e-14`), while **variable contribution margin per assigned user fell -₹12.73 (-33.13%, `p = 7.31e-54`)**. There was **no statistically significant** lift in conversion, AOV, or daytime orders.
- **Decision (M6):** **STOP the blanket free night delivery subsidy**, restore the `₹25` night delivery fee, prohibit stacking `NIGHT15` on waived fees, and pilot dark-store consolidation / hour trimming in low-density cities rather than shutting down night delivery wholesale.

---

## 2. Data Quality & Pipeline Reconciliation (M1)

Full audit details: [DATA_AUDIT.md](file:///c:/Users/arjun/OneDrive/Desktop/AccioJob/docs/DATA_AUDIT.md) and [DATA_QUALITY_REPORT.md](file:///c:/Users/arjun/OneDrive/Desktop/AccioJob/docs/DATA_QUALITY_REPORT.md).

All raw files in `data/raw/` remain byte-for-byte unchanged (verified via SHA-256 checksums in `tests/test_clean.py`). Cleaning was executed via `src/clean.py` into DuckDB (`data/processed/zippto_night_owl.duckdb`).

| Metric / Issue | Before (Raw) | After (Cleaned) | Fix & Validation |
|---|---:|---:|---|
| Raw `orders.csv` rows | 340,249 | 340,249 (`raw_orders_audit`) | Preserved unmodified snapshot |
| Exact duplicate rows | 1,133 | 0 | Dropped across all 15 raw columns |
| Cross-system duplicate `order_id`s | 2,569 | 0 | Normalized IST + city; verified 0 business-col diffs; preferred `app` |
| **Total duplicate rows removed** | **3,702** | **0** | `340,249 → 336,547` canonical rows |
| Test orders (`is_test` / `C_TEST_QA`) | 917 raw (`900` unique) | 0 in analytics | Quarantined into `quarantine_test_orders` |
| UTC-stamped rows (`legacy_pos`) | 102,224 | 0 un-converted | Converted ISO-8601 `...Z` UTC → `Asia/Kolkata` (IST) |
| City spelling variants | 13 raw values | 4 canonical cities | 102,281 rows normalized (post-exact-dedup); 0 unmapped; 0 dim mismatches |
| Refunds (`-R` suffix, negative GMV) | 10,128 raw | 10,005 (`refunds_clean`) | 1:1 linked to original delivered order; 0 orphans; 0 dups; +6.0h lag handled |
| Cancelled orders | 8,793 raw | 8,661 (`cancelled_orders`) | Separated from delivered KPIs |
| **Clean delivered orders** | 321,328 raw | **316,981** | Pre-launch: `143,255`; Post-launch Day: `144,383`; Night: `29,343` |

Exact equation: `316,981 + 10,005 + 8,661 + 900 = 336,547 = 340,249 - 3,702`.

**Critical Traps Caught:**
- **Cross-system duplicates (`2,569`):** Survive naive `drop_duplicates()` because `legacy_pos` (UTC) and `app` (IST) differ in timestamp format and city spelling.
- **`-R` refund suffix & +6h lag:** `33` pre-launch orders carry post-launch refund timestamps; linking to `original_order_id` prevents cohort leakage.
- **Timezone shifts:** Ignoring UTC→IST misclassifies `10,184` day→night, `7,493` night→day, and `201` pre→post-launch rows (post-exact-dedup).

---

## 3. Unit Economics (M2)

Full tables & 24-hour breakdown: [UNIT_ECONOMICS.md](file:///c:/Users/arjun/OneDrive/Desktop/AccioJob/docs/UNIT_ECONOMICS.md) (`sql/03_unit_economics.sql`, `src/economics.py`).

**Margin Formula (Primary — Refund-Adjusted):**
`Net Revenue = 0.22 × (GMV + refund_gmv − discount) + delivery_fee`  
`Contribution Margin = Net Revenue − Rider Cost − Packaging (₹7) − Allocated Store Cost (₹2,300/store-night)`

### Night vs. Day Build-Up (Post-Launch, 56 Days)

| Component | Night (`00:00–03:59`) | Day (`06:00–23:59`) |
|---|---:|---:|
| Delivered orders | 29,343 | 144,383 |
| Gross GMV (₹) | 13,940,154.26 | 83,063,651.18 |
| Discounts (₹) | 318,078.94 | 1,693,106.82 |
| Refund-adjusted GMV (₹) | 13,561,155.98 | 81,559,868.43 |
| Delivery fees (₹) | 339,725.00 | 2,165,745.00 |
| Net revenue (refund-adjusted, ₹) | 3,253,201.95 | 19,736,432.55 |
| Rider cost (₹58 night / ₹34–42 day) | 1,701,894.00 | 5,026,270.00 |
| Packaging cost (₹7/order) | 205,401.00 | 1,010,681.00 |
| **Variable CM (before store cost, ₹)** | **+1,345,906.95 (+₹45.87/order)** | **+13,699,481.55 (+₹94.88/order)** |
| Night store fixed cost (`896 × ₹2,300`) | 2,060,800.00 | 0.00 |
| **Total CM (fully loaded, ₹)** | **-714,893.05 (-₹24.36/order)** | **+13,699,481.55 (+₹94.88/order)** |
| *Sensitivity: CM/order (no refund adj.)* | *-₹21.52/order* | *+₹97.17/order* |

### Night Economics by City (Worst to Best)

| Rank | City | Orders | Orders/Store-Night | Store Cost (₹) | Total CM (₹) | CM/Order (Adj, ₹) | CM/Order (Unadj, ₹) |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1 | **Hyderabad** | 5,061 | 22.6 | 515,200.00 | -276,700.42 | **-54.67** | -52.14 |
| 2 | **Gurugram** | 5,239 | 23.4 | 515,200.00 | -280,221.90 | **-53.49** | -50.65 |
| 3 | **Mumbai** | 8,973 | 40.1 | 515,200.00 | -110,717.87 | **-12.34** | -9.41 |
| 4 | **Bengaluru** | 10,070 | 45.0 | 515,200.00 | -47,252.86 | **-4.69** | -1.77 |

*Note:* Hour `03:00–03:59` IST is the weakest hour (`-₹25.10/order`, `2,963` orders). Early morning (`04:00–05:59`) has `0` orders across all cities. Refund adjustments reduce CM by `₹2.84/order` at night and `₹2.29/order` by day—they do not flip the negative conclusion.

---

## 4. The 12 Business Questions (M3)

Verbatim SQL source: [02_business_questions.sql](file:///c:/Users/arjun/OneDrive/Desktop/AccioJob/sql/02_business_questions.sql) | Export: [business_answers.csv](file:///c:/Users/arjun/OneDrive/Desktop/AccioJob/reports/business_answers.csv) | Full table: [BUSINESS_ANSWERS.md](file:///c:/Users/arjun/OneDrive/Desktop/AccioJob/docs/BUSINESS_ANSWERS.md).

| Q | Business Question | Validated Answer | SQL Reference |
|---|---|---|---|
| **Q1** | Delivered orders after cleaning (all 16 wks)? | **316,981** delivered orders | `sql/02_business_questions.sql [Q1]` |
| **Q2** | Net GMV by city since launch (ranked)? | #1 Bengaluru: **₹32,123,771.74**; #2 Mumbai: **₹29,164,027.49**; #3 Gurugram: **₹17,017,372.66**; #4 Hyderabad: **₹16,815,852.52** | `sql/02_business_questions.sql [Q2]` |
| **Q3** | Share of orders since launch that are night (%)? | **16.8904%** (`29,343 / 173,726`) | `sql/02_business_questions.sql [Q3]` |
| **Q4** | AOV (GMV) of night and day orders since launch? | **Night:** ₹475.08 \| **Day:** ₹575.30 | `sql/02_business_questions.sql [Q4]` |
| **Q5** | On-time % (≤ promised min) for night and day? | **Night:** 80.3122% \| **Day:** 66.5840% | `sql/02_business_questions.sql [Q5]` |
| **Q6** | Contribution margin/order (night & day)? | **Primary (refund-adj):** Night **-₹24.36**, Day **+₹94.88** \| *Sens. (unadj):* Night **-₹21.52**, Day **+₹97.17** | `sql/02_business_questions.sql [Q6]` |
| **Q7** | City with most negative CM/night order? | **Hyderabad (-₹54.67/order)**; Gurugram (-₹53.49), Mumbai (-₹12.34), Bengaluru (-₹4.69) | `sql/02_business_questions.sql [Q7]` |
| **Q8** | Night repeat rate (2+ among 1+)? | **85.7159%** (`7,687 / 8,968`) | `sql/02_business_questions.sql [Q8]` |
| **Q9** | Refund rate (refunded GMV / GMV)? | **Night:** 2.7188% \| **Day:** 1.8104% | `sql/02_business_questions.sql [Q9]` |
| **Q10** | Duplicate order rows removed? | **3,702 total** (`1,133` exact + `2,569` cross-system) | `sql/02_business_questions.sql [Q10]` |
| **Q11** | Raw rows with UTC timestamps? | **102,224** raw rows | `sql/02_business_questions.sql [Q11]` |
| **Q12** | Experiment night orders/assigned user & % lift? | **Free delivery:** `0.746706` (`15,754/21,098`) \| **Control:** `0.650129` (`13,589/20,902`) \| **Lift:** **+14.8550%** | `sql/02_business_questions.sql [Q12]` |

---

## 5. Experiment Analysis (M4)

Full analysis: [EXPERIMENT_ANALYSIS.md](file:///c:/Users/arjun/OneDrive/Desktop/AccioJob/docs/EXPERIMENT_ANALYSIS.md) | Exports: [experiment_summary.csv](file:///c:/Users/arjun/OneDrive/Desktop/AccioJob/reports/experiment_summary.csv), [experiment_weekly.csv](file:///c:/Users/arjun/OneDrive/Desktop/AccioJob/reports/experiment_weekly.csv).

- **Randomization & SRM:** `free_delivery = 21,098` (`50.23%`), `control = 20,902` (`49.77%`), `0` missing/duplicate assignments. **SRM `χ² = 0.9147`, `p = 0.3389` (PASS)**. City balance `p = 0.4925`. All pre-launch SMDs `≤ 0.031`. Treatment compliance: `100%`.
- **Statistically significant outcomes:**
  - Cumulative night orders/user: `+0.09658` (**+14.85%**, 95% CI `[+0.06674, +0.12624]`, **`p = 1.66e-10`**).
  - Variable CM/assigned user: **`-₹12.73` (-33.13%**, 95% CI `[-₹14.38, -₹11.11]`, **`p = 7.31e-54`**).
  - Loaded CM/assigned user: **`-₹19.43`** (95% CI `[-₹20.83, -₹18.08]`, **`p = 5.10e-166`**).
  - Variable CM/order: **`-₹24.70` (-41.77%**, 95% CI `[-₹25.88, -₹23.55]`, **`p < 1e-16`**).
  - Novelty decay (`orders ~ is_treat * week_idx`): **`coef = -0.00337`/user/wk, `p = 5.37e-14`** (`+36.57%` in W9 → **`-0.03%` in W16**).
- **NOT statistically significant:**
  - Night conversion rate: `+0.35 pp` (95% CI `[-0.43, +1.14] pp`, `p = 0.3773`).
  - Night AOV (conditional): `+₹0.99` (95% CI `[-₹4.31, +₹6.11]`, `p = 0.7097`).
  - Daytime halo effect: day conversion (`p = 0.9049`), day orders/user (`p = 0.2752`), day AOV (`p = 0.0813`), day variable CM/user (`p = 0.1019`).
  - `NIGHT15` promo uptake *(exploratory)*: `18.01%` vs `18.25%` (`p = 0.5916`), though stacking free delivery + `NIGHT15` drops loaded CM to **`-₹47.68/order`**.

---

## 6. Interactive Dashboard (M5) & Bonus Analyses

- **Dashboard:** `app/dashboard.py` (launch: `streamlit run app/dashboard.py`; guide: [DASHBOARD_GUIDE.md](file:///c:/Users/arjun/OneDrive/Desktop/AccioJob/docs/DASHBOARD_GUIDE.md)).
- **Features:** 10 KPI cards, 5 global sidebar filters (City, Hour band, Week range, Night/Day, Experiment group), 7 core tabs + 2 bonus tabs, aggregated PII-free drill-downs, and live verification confirming **0 errors/tracebacks**.
- **Bonus — Observational Daytime Halo:** Night customers (`3.4391` day orders) vs. non-night customers (`3.4373`, `p = 0.960`) show no difference (`halo_analysis.csv`).
- **Bonus — 4-Week Night Demand Forecast (W17–W20):** 3-Week Moving Average achieved the best holdout WAPE (`0.73%`, MAE `25.83`) vs. Naive (`2.38%`, MAE `84.50`) and OLS Trend (`3.58%`, MAE `127.31`). Full report: [FORECAST_ANALYSIS.md](file:///c:/Users/arjun/OneDrive/Desktop/AccioJob/docs/FORECAST_ANALYSIS.md).
- **Bonus — Ask the Data:** Deterministic, safe, read-only SQL interface with 6-table whitelist, write/DDL blocking, and PII guards.

*(Note: Dashboard is verified locally at `http://localhost:8501`; public deployment to Streamlit Community Cloud is a separate submission step.)*

---

## 7. CFO Recommendation (M6)

See the standalone 1-page executive memo: [CFO_MEMO.md](file:///c:/Users/arjun/OneDrive/Desktop/AccioJob/docs/CFO_MEMO.md).

---

## 8. AI Judgment (M7)

### Where AI Helped
- **Rapid codebase scaffolding & ETL automation:** Generated modular Python pipeline (`src/clean.py`), DuckDB SQL (`sql/02_business_questions.sql`, `sql/03_unit_economics.sql`), and statistical bootstrap engine (`src/experiment.py`).
- **Interactive UI & visualization:** Built the 9-tab Streamlit + Plotly dashboard (`app/dashboard.py`) and safe read-only SQL validator (`app/components/ask_data.py`).
- **Comprehensive automated testing:** Produced 42 pytest assertions spanning immutability, reconciliation, bootstrap reproducibility, and PII safety.

### How AI Outputs Were Checked
- **Independent cross-verification:** Every key SQL metric (Q1–Q12, store cost, repeat rate, margin build-up) was verified against independent pandas calculations in `tests/test_analytics.py` and `tests/test_experiment.py`.
- **SHA-256 raw-data immutability tests:** Confirmed all 7 raw data files remain byte-for-byte identical to Phase 0.
- **Statistical rigor checks:** Verified SRM, customer-level denominators (retaining all `1,598` zero-order users), clustered bootstraps, and reproducible seeds.
- **Live browser verification:** Opened the live Streamlit app in a browser rather than trusting unit tests alone.

### Genuine Places Where AI-Generated Code Was Wrong (Logged in `CODE_REVIEW.md`)
1. **Dashboard runtime failures missed by `pytest` (Phase 5 — primary incident):**
   - *What went wrong:* `app/dashboard.py` imported `from app.components.ask_data import ...` and used `cust_counts.clip(upper=10).value_counts().sort_index().reset_index()`. Both passed static inspection and unit tests (which ran from project root and imported `app.components` directly).
   - *How detected:* Live browser verification on `http://localhost:8501` caught (a) `ModuleNotFoundError: No module named 'app.components'` inside Streamlit's runtime namespace, and (b) pandas 2.3's `ValueError: cannot insert count, already exists` inside Tab 6 (`Customer Retention`).
   - *How corrected:* Switched to direct `components.*` imports with `APP_DIR`/`PROJECT_ROOT` on `sys.path`, and replaced `.reset_index()` with `.rename_axis("night_orders_bucket").reset_index(name="customers")`.
   - *How verified:* Re-loaded `http://localhost:8501` via browser subagent — confirmed **0 `stException` banners** across Tabs 1, 4, 5, 6, and 8.
2. **Additional minor bugs caught by execution:**
   - **DuckDB 2.0.1 cursor error (Phase 2):** `conn.execute(...).fetchone()` left open result cursors raising `ResourceInUseException`; fixed by draining via `.fetchall()`.
   - **SQL column/GROUP BY bugs (Phase 3):** Q11 initially referenced `raw_created_at` instead of `raw_orders_audit.created_at`, and `UE_BY_CITY_HOUR_BAND` referenced `d.hour_ist` outside `GROUP BY`; both caught immediately on execution and fixed.

---

## 9. Limitations & Future Work

- **Short post-launch window (8 weeks):** Sufficient to detect the Week 9→16 novelty decay, but longer post-subsidy tracking is needed to measure paid retention after restoring the `₹25` fee.
- **Forecast horizon & uncertainty:** With only 8 weekly points (6 train / 2 test), low holdout WAPE does not guarantee multi-month accuracy or model seasonality/regime changes.
- **No external competitor or weather data:** Assumes external shocks affected both randomized arms equally.
- **Observational halo caveats:** Self-selected night customers cannot prove causation (only the randomized Phase 4 test does).
- **Fixed-cost allocation assumptions:** Shared ₹2,300/store-night cost is evenly allocated across orders; store consolidation or hour trimming must be piloted before permanent rollout.
