# Zippto Night Owl — Final QA & Reconciliation Report

**Date:** 27 December 2026  
**Scope:** End-to-end verification across Phases 0–6 (M1–M7 + Bonus Analyses + Final PDF).

---

## 1. Mandatory Requirements Checklist (M1–M7)

| Req | Requirement | Artifact(s) | Verification | Status |
|---|---|---|---|---|
| **M1** | Data quality (all issues, before/after counts, fixes) | `docs/DATA_AUDIT.md`, `docs/DATA_QUALITY_REPORT.md`, `src/clean.py` | 340,249 raw → 336,547 canonical → 316,981 delivered; 3,702 dups removed; 102,224 UTC→IST; 13→4 cities; 900 test quarantined; 10,005 `-R` refunds linked | **PASS** |
| **M2** | Unit economics (build-up, city, hour band, refund sensitivity) | `docs/UNIT_ECONOMICS.md`, `sql/03_unit_economics.sql`, `src/economics.py` | Night `-₹24.36/order` (unadj `-₹21.52`); Day `+₹94.88`; 896 store-nights = `₹2,060,800` reconciled | **PASS** |
| **M3** | The 12 business questions with queries in answer table | `docs/BUSINESS_ANSWERS.md`, `reports/business_answers.csv`, `sql/02_business_questions.sql` | All 12 SQL queries execute cleanly; independently verified via Pandas in `tests/test_analytics.py` | **PASS** |
| **M4** | Experiment readout (SRM, balance, lift, CIs, novelty, NIGHT15) | `docs/EXPERIMENT_ANALYSIS.md`, `src/experiment.py`, `reports/experiment_summary.csv`, `reports/experiment_weekly.csv` | SRM `p=0.3389`, 5k-iter reproducible bootstraps, novelty `p=5.37e-14`, `NIGHT15` exploratory | **PASS** |
| **M5** | Interactive dashboard with filters & drill-downs | `app/dashboard.py`, `app/components/`, `docs/DASHBOARD_GUIDE.md` | 10 KPI cards, 5 filters, 9 tabs; live deployed & verified on [Streamlit Community Cloud](https://zippto-night-owl-fgjhfgeufhu9uikqectxtv.streamlit.app/) with 0 errors | **PASS** |
| **M6** | 1-page CFO memo (decision, 3 proofs, risks) | `docs/CFO_MEMO.md`, Page 2 of final PDF | Clear decision: STOP blanket free night delivery; restore ₹25 fee; 3 quantified proofs & risks | **PASS** |
| **M7** | AI judgment (where helped, how checked, 1 real mistake) | Section 8 of `docs/REPORT.md`, Section 7 of final PDF, `docs/CODE_REVIEW.md` | Cites real logged bugs (Streamlit `app.components` collision & pandas 2.3 `reset_index` crash + DuckDB/SQL fixes) | **PASS** |
| **Bonus** | Daytime halo + 4-week forecast + Ask the Data | `src/forecast.py`, `docs/FORECAST_ANALYSIS.md`, `app/components/ask_data.py` | Observational halo (`p=0.960`), 3-model holdout forecast (`MA3 WAPE=0.73%`), safe read-only SQL | **PASS** |

---

## 2. Automated Verification Summary

- **Test suite:** `pytest -v` → **42 passed** (`test_config.py`, `test_clean.py`, `test_analytics.py`, `test_experiment.py`, `test_phase5.py`).
- **Raw data immutability:** All 7 raw data files match their Phase 0 SHA-256 checksums byte-for-byte.
- **PDF deliverable:** `reports/Zippto_Night_Owl_Final_Report.pdf` (`278,858 bytes`, `6` pages, dynamically built from validated Phase 2–5 artifacts via `src/build_pdf.py`). Uses `Rs.` / `INR` inside ReportLab Helvetica to avoid missing `₹` glyph boxes.
- **PII scan:** **0 customer ID hits (`C######`)** across all 10 markdown and CSV deliverables.

## 3. Published Submission Links

1. **Public GitHub Repo:** https://github.com/Arjun-maurya7/zippto-night-owl (raw datasets & local DuckDB excluded via `.gitignore`).
2. **Live Streamlit Dashboard:** https://zippto-night-owl-fgjhfgeufhu9uikqectxtv.streamlit.app/
3. **Final PDF Report:** https://github.com/Arjun-maurya7/zippto-night-owl/blob/main/reports/Zippto_Night_Owl_Final_Report.pdf
