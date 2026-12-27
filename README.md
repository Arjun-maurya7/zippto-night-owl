# Zippto Night Owl

**India AI Open — Round 2, Data Analyst (Build)**

An end-to-end, reproducible analytics project evaluating Zippto's late-night delivery launch (`00:00`–`03:59` IST) and its free-delivery A/B experiment across **4 cities** (Bengaluru, Mumbai, Gurugram, Hyderabad), **28 stores** (`16` night-enabled), and **42,000 customers** over **16 weeks** (`3 August – 22 November 2026 IST`).

## Key Findings

- **Data Quality (M1):** Removed **3,702 duplicates** (`1,133` exact + `2,569` cross-system), converted **102,224 UTC-stamped rows** (`legacy_pos`) to IST, mapped **13 city spellings → 4 canonical cities**, quarantined **900 unique test orders**, and linked **10,005 `-R` refund rows** 1:1 to their original delivered orders (**316,981** clean delivered orders).
- **Unit Economics (M2):** Night orders are **variable-margin positive (+₹45.87/order)** before store overhead, but **margin-negative (−₹24.36/order, −₹714,893 total over 8 weeks)** once `₹2,060,800` in fixed night store costs (`896 × ₹2,300`) are allocated. **Hyderabad (−₹54.67)** and **Gurugram (−₹53.49)** drive **77.9%** of total losses.
- **Experiment (M4):** Clean randomization (SRM `p = 0.3389`). Blanket free delivery generated **+14.85%** cumulative night orders/user (`p = 1.66e-10`), **but weekly lift decayed from +36.57% (W9) to −0.03% (W16)** (interaction `p = 5.37e-14`), while **variable CM/user fell −₹12.73 (−33.13%, `p = 7.31e-54`)**.
- **CFO Decision (M6):** **STOP the blanket free night delivery subsidy**, restore the `₹25` night fee, block `NIGHT15` stacking, and pilot store consolidation in low-density cities.

## Technology Stack

- **Storage & SQL:** DuckDB (`2.0.1`), Parquet (`pyarrow`)
- **Analytics & Stats:** Python (`3.13`), Pandas, NumPy, SciPy, Statsmodels
- **Visualization & Dashboard:** Streamlit, Plotly, Matplotlib
- **Reporting & Testing:** ReportLab PDF generation, Pytest (**42/42 passing**)

## Repository Structure

```text
AccioJob/
├── app/
│   ├── dashboard.py              # Interactive Streamlit dashboard (M5)
│   └── components/
│       ├── data_loader.py        # Cached read-only DuckDB loaders & KPIs
│       └── ask_data.py           # Safe read-only SQL query interface (Bonus)
├── data/
│   ├── raw/                      # Read-only source files (excluded from Git)
│   └── processed/                # DuckDB warehouse & Parquet (excluded from Git)
├── docs/
│   ├── DATA_AUDIT.md             # Phase 0 dataset investigation
│   ├── DATA_QUALITY_REPORT.md    # M1 before/after data quality audit
│   ├── UNIT_ECONOMICS.md         # M2 unit economics & sensitivity
│   ├── BUSINESS_ANSWERS.md       # M3 complete Q1–Q12 answer table
│   ├── EXPERIMENT_ANALYSIS.md    # M4 A/B readout, CIs & novelty effect
│   ├── DASHBOARD_GUIDE.md        # M5 dashboard guide
│   ├── FORECAST_ANALYSIS.md      # Bonus halo & 4-week forecast
│   ├── CFO_MEMO.md               # M6 standalone 1-page CFO memo
│   ├── REPORT.md                 # Full executive report (M1–M7)
│   ├── FINAL_QA_REPORT.md        # Final QA & reconciliation checklist
│   ├── ARCHITECTURE.md           # Technical architecture
│   ├── PROJECT_MEMORY.md         # Approved decisions & phase log
│   └── CODE_REVIEW.md            # Logged issues, fixes & AI judgment evidence
├── reports/
│   ├── Zippto_Night_Owl_Final_Report.pdf  # Final 6-page PDF report
│   ├── business_answers.csv      # Q1–Q12 export with verbatim SQL
│   ├── experiment_summary.csv    # A/B test summary (PII-free)
│   ├── experiment_weekly.csv     # Weekly novelty table (PII-free)
│   ├── night_demand_forecast.csv # Weeks 17–20 forecast (PII-free)
│   ├── halo_analysis.csv         # Observational daytime halo table (PII-free)
│   └── *.html                    # Interactive Plotly exports
├── sql/
│   ├── 02_business_questions.sql # Executable SQL for Q1–Q12
│   └── 03_unit_economics.sql     # Executable SQL for M2 unit economics
├── src/
│   ├── config.py                 # Centralized configuration
│   ├── clean.py                  # Phase 2 ETL & DuckDB loader
│   ├── economics.py              # Phase 3 SQL runner
│   ├── experiment.py             # Phase 4 statistical A/B engine
│   ├── forecast.py               # Phase 5 bonus halo & forecast
│   └── build_pdf.py              # Phase 6 ReportLab PDF builder
├── tests/                        # 42 automated pytest checks
├── pytest.ini
├── requirements.txt
└── README.md
```

## Local Setup & Reproduction

```bash
pip install -r requirements.txt

# Run pipeline in order
python -m src.clean
python -m src.economics
python -m src.experiment
python -m src.forecast
python -m src.build_pdf

# Run all 42 verification tests
pytest -v

# Launch interactive dashboard locally (http://localhost:8501)
streamlit run app/dashboard.py
```

## Reports & Deliverables

- **Final PDF Report:** [reports/Zippto_Night_Owl_Final_Report.pdf](reports/Zippto_Night_Owl_Final_Report.pdf)
- **Full Markdown Report:** [docs/REPORT.md](docs/REPORT.md)
- **1-Page CFO Memo:** [docs/CFO_MEMO.md](docs/CFO_MEMO.md)
- **12 Business Questions:** [docs/BUSINESS_ANSWERS.md](docs/BUSINESS_ANSWERS.md) | [reports/business_answers.csv](reports/business_answers.csv)
- **Live Dashboard:** Verified locally at `http://localhost:8501` *(not yet publicly deployed)*

## Data Protection

Raw customer-level datasets (`data/raw/*`) and local DuckDB/Parquet files (`data/processed/*`) are strictly excluded via `.gitignore` and must never be committed to a public repository. Zero customer PII appears in any report, PDF, CSV export, or dashboard drill-down.
