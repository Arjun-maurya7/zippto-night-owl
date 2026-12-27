# Zippto Night Owl

**India AI Open — Round 2, Data Analyst (Build)**

An end-to-end, reproducible data analytics project evaluating Zippto's late-night delivery launch (`00:00`–`03:59` IST) and its randomized free-delivery A/B experiment across **4 cities** (Bengaluru, Mumbai, Gurugram, Hyderabad), **28 dark stores** (`16` night-enabled), and **42,000 customers** over **16 weeks** (`3 August – 22 November 2026 IST`).

### Quick Links

| Deliverable | Link |
|---|---|
| **Public GitHub Repository** | https://github.com/Arjun-maurya7/zippto-night-owl |
| **Live Streamlit Dashboard** | https://zippto-night-owl-fgjhfgeufhu9uikqectxtv.streamlit.app/ |
| **Final PDF Report (6 pages)** | [reports/Zippto_Night_Owl_Final_Report.pdf](reports/Zippto_Night_Owl_Final_Report.pdf) |
| **1-Page CFO Memo (M6)** | [docs/CFO_MEMO.md](docs/CFO_MEMO.md) |
| **12 Business Questions + SQL (M3)** | [docs/BUSINESS_ANSWERS.md](docs/BUSINESS_ANSWERS.md) · [reports/business_answers.csv](reports/business_answers.csv) |
| **Full Executive Report (M1–M7)** | [docs/REPORT.md](docs/REPORT.md) |

---

## Business Problem & Objective

In Week 9 (`28 September 2026 IST`), Zippto launched late-night grocery delivery (`00:00`–`03:59` IST) across 16 dark stores and simultaneously ran a randomized controlled trial waiving the `₹25` night delivery fee for half of its customer base. This project answers three executive questions on audited, reconciled data:

1. **Are late-night orders commercially profitable** once hourly rider costs, packaging, refunds, and fixed store-night overhead are accounted for?
2. **Did blanket free night delivery create sustainable value**, or did it trade away margin for a temporary novelty bump?
3. **What should the CFO do next?**

---

## Executive Summary & Key Findings

- **Decision (M6):** **STOP the blanket free night delivery subsidy**, restore the `₹25` night delivery fee, and block stacking `NIGHT15` promotions on waived delivery fees. Do not shut down night delivery wholesale—pilot store consolidation in low-density cities instead.
- **Core Unit Economics Finding (M2):** Night delivery generates **positive variable contribution (+₹45.87/order)** before fixed store overhead (`+₹1,345,906.95` across `29,343` night orders), proving baseline demand covers rider and packaging costs. However, allocating `₹2,060,800` in fixed night store costs (`896 store-nights × ₹2,300`, or `₹70.23/order` on average) flips night delivery to **−₹24.36/order fully loaded (−₹714,893.05 total over 8 weeks)**, compared to **+₹94.88/order** during the day.
- **City Density Gap:** Every city pays `₹515,200` in fixed night store overhead (`4 stores × 56 nights`). **Bengaluru** (`45.0` orders/store-night) is nearly breakeven at **−₹4.69/order**, whereas **Hyderabad** (`22.6`, **−₹54.67/order**) and **Gurugram** (`23.4`, **−₹53.49/order**) drive **77.9% (−₹556,922.32)** of all night losses.
- **Experiment Verdict (M4):** Clean randomization (SRM `χ² = 0.9147`, `p = 0.3389`). Blanket free delivery produced a **temporary frequency increase** (`+14.85%` cumulative, `p = 1.66e-10`) that **decayed completely from +36.57% in Week 9 to −0.03% in Week 16** (interaction `p = 5.37e-14`). It produced **no statistically significant conversion improvement** (`+0.35 pp`, `p = 0.3773`), no AOV lift (`+₹0.99`, `p = 0.7097`), no daytime halo (`p = 0.2752`), and **reduced variable contribution margin per assigned user by −₹12.73 (−33.13%, `p = 7.31e-54`)**.

---

## Dashboard Screenshots

Live interactive dashboard: https://zippto-night-owl-fgjhfgeufhu9uikqectxtv.streamlit.app/

### Executive Overview
![Executive Overview](docs/screenshots/01_executive_overview.png)

### Night vs Day Performance
![Night vs Day](docs/screenshots/02_night_vs_day.png)

### City Performance & Drill-Down
![City Performance](docs/screenshots/03_city_performance.png)

### Unit Economics by Hour & Fixed Store Cost
![Unit Economics](docs/screenshots/04_unit_economics.png)

### Experiment Analysis (95% CIs & Novelty Decay)
![Experiment Analysis](docs/screenshots/05_experiment_analysis.png)

### Bonus: 4-Week Night Demand Forecast & Observational Halo
![Forecast and Halo](docs/screenshots/06_forecast_and_halo.png)

### Bonus: Ask the Data (Safe Read-Only SQL)
![Ask the Data](docs/screenshots/07_ask_the_data.png)

---

## Data-Quality Methodology (M1)

All raw files in `data/raw/` remain byte-for-byte unchanged (verified via SHA-256). Cleaning is reproducible via `src/clean.py` into DuckDB. Full report: [docs/DATA_QUALITY_REPORT.md](docs/DATA_QUALITY_REPORT.md).

| Issue / Step | Before (Raw) | After (Cleaned) | Fix & Validation |
|---|---:|---:|---|
| Raw `orders.csv` rows | 340,249 | 340,249 (`raw_orders_audit`) | Preserved unmodified snapshot |
| Exact duplicate rows | 1,133 | 0 | Removed redundant copies across all 15 raw columns |
| Cross-system duplicate `order_id`s | 2,569 | 0 | Normalized IST + city; verified 0 business-col diffs; preferred `app` |
| **Total duplicates removed** | **3,702** | **0** | `340,249 → 336,547` canonical rows |
| UTC-stamped rows (`legacy_pos`) | 102,224 | 0 un-converted | Converted `...Z` UTC → `Asia/Kolkata` (IST) |
| City spelling variants | 13 raw values | 4 canonical cities | `0` unmapped; `0` dimension mismatches |
| Test orders (`is_test` / `C_TEST_QA`) | 917 raw (`900` unique) | 0 in analytics | Quarantined into `quarantine_test_orders` |
| Refund rows (`-R` suffix, +6.0h lag) | 10,128 raw | 10,005 (`refunds_clean`) | 1:1 linked to original delivered order (`0` orphans, `0` dups) |
| **Clean delivered orders** | 321,328 raw | **316,981** | Pre: `143,255` · Post Day: `144,383` · Post Night: `29,343` |

---

## The 12 Business Questions (M3)

Full table with verbatim executable SQL: [docs/BUSINESS_ANSWERS.md](docs/BUSINESS_ANSWERS.md) | SQL source: [sql/02_business_questions.sql](sql/02_business_questions.sql).

| Q | Business Question | Validated Answer |
|---|---|---|
| **Q1** | Delivered orders after cleaning (all 16 weeks)? | **316,981** delivered orders |
| **Q2** | Net GMV (GMV minus refunds) by city since launch? | **#1 Bengaluru:** ₹32,123,771.74 · **#2 Mumbai:** ₹29,164,027.49 · **#3 Gurugram:** ₹17,017,372.66 · **#4 Hyderabad:** ₹16,815,852.52 |
| **Q3** | Share of orders since launch that are night (%)? | **16.8904%** (`29,343 / 173,726`) |
| **Q4** | Average order value (GMV) for night and day? | **Night:** ₹475.08 · **Day:** ₹575.30 |
| **Q5** | On-time % (delivered within promised minutes)? | **Night:** 80.3122% · **Day:** 66.5840% |
| **Q6** | Contribution margin per order (night & day)? | **Refund-adj (primary):** Night **−₹24.36**, Day **+₹94.88** · *Unadjusted:* Night **−₹21.52**, Day **+₹97.17** |
| **Q7** | City with most negative CM per night order? | **Hyderabad (−₹54.67/order)**; Gurugram (−₹53.49), Mumbai (−₹12.34), Bengaluru (−₹4.69) |
| **Q8** | Night repeat rate (2+ among customers with 1+)? | **85.7159%** (`7,687 / 8,968`) |
| **Q9** | Refund rate (refunded GMV as % of GMV)? | **Night:** 2.7188% · **Day:** 1.8104% |
| **Q10** | Duplicate order rows removed? | **3,702 total** (`1,133` exact + `2,569` cross-system) |
| **Q11** | Raw rows with timestamps stamped in UTC? | **102,224** raw rows |
| **Q12** | Experiment night orders/assigned user & % lift? | **Free delivery:** `0.746706` (`15,754/21,098`) · **Control:** `0.650129` (`13,589/20,902`) · **Lift:** **+14.8550%** |

---

## Unit Economics Summary (M2)

Formula (primary, refund-adjusted): `Net Revenue = 0.22 × (GMV + refund_gmv − discount) + delivery_fee`; `CM = Net Revenue − Rider Cost − Packaging (₹7) − Store Cost (₹2,300/store-night)`. Full breakdown: [docs/UNIT_ECONOMICS.md](docs/UNIT_ECONOMICS.md).

| Segment / City | Orders | Net Rev (Adj, ₹) | Rider + Pkg (₹) | Store Cost (₹) | Total CM (₹) | CM/Order (Adj) | CM/Order (Unadj) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Night (00–03)** | 29,343 | 3,253,201.95 | 1,907,295.00 | 2,060,800.00 | **−714,893.05** | **−₹24.36** | −₹21.52 |
| **Day (06–23)** | 144,383 | 19,736,432.55 | 6,036,951.00 | 0.00 | **+13,699,481.55** | **+₹94.88** | +₹97.17 |
| — Hyderabad (Night) | 5,061 | 567,464.58 | 328,965.00 | 515,200.00 | −276,700.42 | **−₹54.67** | −₹52.14 |
| — Gurugram (Night) | 5,239 | 575,513.10 | 340,535.00 | 515,200.00 | −280,221.90 | **−₹53.49** | −₹50.65 |
| — Mumbai (Night) | 8,973 | 987,727.13 | 583,245.00 | 515,200.00 | −110,717.87 | **−₹12.34** | −₹9.41 |
| — Bengaluru (Night) | 10,070 | 1,122,497.14 | 654,550.00 | 515,200.00 | −47,252.86 | **−₹4.69** | −₹1.77 |

---

## Experiment Results (M4)

Full report: [docs/EXPERIMENT_ANALYSIS.md](docs/EXPERIMENT_ANALYSIS.md) | Exports: [experiment_summary.csv](reports/experiment_summary.csv), [experiment_weekly.csv](reports/experiment_weekly.csv).

- **SRM & Balance:** `21,098` Free Delivery vs. `20,902` Control (`χ² = 0.9147`, `p = 0.3389`). City balance `p = 0.4925`. All pre-launch SMDs `≤ 0.031`. 100% fee compliance.
- **Primary Night Outcomes (all `42,000` assigned users in user-level denominators):**
  - **Conversion:** `21.53%` vs. `21.18%` (`+0.35 pp`, 95% CI `[-0.43, +1.14]`, `p = 0.3773` — *not significant*).
  - **Orders / User:** `0.74671` vs. `0.65013` (**+14.85%**, 95% CI `[+0.0667, +0.1262]`, `p = 1.66e-10`).
  - **AOV (conditional):** `₹475.54` vs. `₹474.54` (`+₹0.99`, `p = 0.7097` — *not significant*).
  - **Variable CM / User:** `₹25.71` vs. `₹38.44` (**−₹12.73 / −33.13%**, 95% CI `[-₹14.38, -₹11.11]`, `p = 7.31e-54`).
  - **Novelty Decay:** Week 9 lift `+36.57%` → Week 16 lift **`−0.03%`** (interaction `p = 5.37e-14`).
- **Daytime Halo:** No statistically significant halo on any daytime metric (`p > 0.08`).
- **`NIGHT15` Exploratory Check:** Equal adoption across arms (`18.01%` vs. `18.25%`, `p = 0.5916`); stacking free delivery + `NIGHT15` produces the worst loaded CM (`−₹47.68/order`).

---

## Bonus Analyses

- **Observational Daytime Halo:** Night customers (`3.4391` day orders) vs. non-night customers (`3.4373`, `p = 0.9602`) behave identically during the day ([reports/halo_analysis.csv](reports/halo_analysis.csv)).
- **4-Week Night Demand Forecast (Weeks 17–20):** Chronological holdout (`W9–W14` train, `W15–W16` test) — **3-Week Moving Average** achieved the lowest WAPE (**`0.73%`**, MAE `25.83`) vs. Naive (`2.38%`, MAE `84.50`) and OLS Trend (`3.58%`, MAE `127.31`). Full report: [docs/FORECAST_ANALYSIS.md](docs/FORECAST_ANALYSIS.md).
- **Ask the Data:** Deterministic, read-only SQL interface inside the dashboard with 6-table whitelisting, write/DDL blocking, and PII column guards (`app/components/ask_data.py`).

---

## Technology Stack & Architecture

- **Data Engine:** Python `3.13`, DuckDB `2.0.1`, Parquet (`pyarrow`)
- **Analytics & Stats:** Pandas, NumPy, SciPy, Statsmodels (5,000-iter user-level & customer-clustered bootstraps)
- **Visualization & App:** Streamlit Community Cloud, Plotly, Matplotlib
- **Reporting & QA:** ReportLab PDF builder, Pytest (**42/42 passing**)

```text
zippto-night-owl/
├── app/
│   ├── dashboard.py              # Interactive 9-tab Streamlit dashboard (M5)
│   └── components/
│       ├── data_loader.py        # Cached DuckDB / zero-PII cloud Parquet loader
│       └── ask_data.py           # Safe read-only SQL interface (Bonus)
├── data/
│   ├── dashboard/                # Zero-PII aggregated cloud snapshot (~620 KB)
│   ├── raw/                      # Read-only source files (excluded from Git)
│   └── processed/                # Local DuckDB & Parquet outputs (excluded from Git)
├── docs/
│   ├── screenshots/              # 7 live dashboard screenshots
│   ├── DATA_AUDIT.md             # Phase 0 investigation
│   ├── DATA_QUALITY_REPORT.md    # M1 before/after counts
│   ├── UNIT_ECONOMICS.md         # M2 margin build-up & sensitivity
│   ├── BUSINESS_ANSWERS.md       # M3 Q1–Q12 with verbatim SQL
│   ├── EXPERIMENT_ANALYSIS.md    # M4 A/B readout, CIs & novelty effect
│   ├── DASHBOARD_GUIDE.md        # M5 dashboard documentation
│   ├── FORECAST_ANALYSIS.md      # Bonus halo & 4-week forecast
│   ├── CFO_MEMO.md               # M6 standalone 1-page CFO memo
│   ├── REPORT.md                 # Full executive report (M1–M7)
│   ├── FINAL_QA_REPORT.md        # Final reconciliation checklist
│   ├── ARCHITECTURE.md           # Technical architecture
│   ├── PROJECT_MEMORY.md         # Approved decisions & phase log
│   └── CODE_REVIEW.md            # Logged issues & AI judgment evidence (M7)
├── reports/
│   ├── Zippto_Night_Owl_Final_Report.pdf
│   ├── business_answers.csv
│   ├── experiment_summary.csv
│   ├── experiment_weekly.csv
│   ├── night_demand_forecast.csv
│   ├── halo_analysis.csv
│   └── *.html
├── sql/
│   ├── 02_business_questions.sql
│   └── 03_unit_economics.sql
├── src/
│   ├── config.py
│   ├── clean.py
│   ├── economics.py
│   ├── experiment.py
│   ├── forecast.py
│   ├── export_cloud_bundle.py
│   └── build_pdf.py
├── tests/                        # 42 automated pytest checks
├── pytest.ini
└── requirements.txt
```

---

## Local Setup, Dashboard & Testing

```bash
# Install dependencies
pip install -r requirements.txt

# (Optional) Rebuild full local warehouse from raw files placed in data/raw/
python -m src.clean
python -m src.economics
python -m src.experiment
python -m src.forecast
python -m src.export_cloud_bundle
python -m src.build_pdf

# Run all 42 verification tests
pytest -v

# Launch dashboard locally (uses DuckDB if present, else zero-PII cloud snapshot)
streamlit run app/dashboard.py
```

---

## Data Protection & Privacy

Raw customer-level datasets (`data/raw/*.csv`, `data/raw/*.json`) and local database files (`data/processed/*`) are strictly excluded via `.gitignore`. Only aggregated, zero-PII summary artifacts are committed to support the live Streamlit Community Cloud dashboard.
