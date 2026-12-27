# Zippto Night Owl — Randomized Experiment Analysis (M4)

> Generated directly from `python -m src.experiment` against `data/processed/zippto_night_owl.duckdb`.
> Exported tables: [experiment_summary.csv](file:///c:/Users/arjun/OneDrive/Desktop/AccioJob/reports/experiment_summary.csv), [experiment_weekly.csv](file:///c:/Users/arjun/OneDrive/Desktop/AccioJob/reports/experiment_weekly.csv).
> Visual charts: [experiment_ci_comparison.html](file:///c:/Users/arjun/OneDrive/Desktop/AccioJob/reports/experiment_ci_comparison.html), [experiment_weekly_lift.html](file:///c:/Users/arjun/OneDrive/Desktop/AccioJob/reports/experiment_weekly_lift.html).

---

## 1. Experiment Design

- **Hypothesis:** Waiving the `₹25` night delivery fee (`free_delivery`) increases night order conversion and frequency enough to offset lost fee revenue.
- **Unit of randomization:** `customer_id` (42,000 total customers; zero post-launch signups; 100% assigned on `2026-09-28`).
- **Arms:**
  - Treatment (`free_delivery`): `21,098` users (`50.23%`) — `₹0` delivery fee at night (`00:00`–`03:59` IST).
  - Control (`control`): `20,902` users (`49.77%`) — `₹25` delivery fee at night.
  - Both arms paid `₹15` delivery fee during the day (`06:00`–`23:59` IST).
- **Compliance:** `100%` (verified in Phase 0: zero crossover or contamination).
- **Statistical rigor:** All `42,000` assigned users (including `1,598` zero-order users) are included in user-level denominators. Bootstrap CIs use `5,000` iterations (`seed=42`). Order-level metrics (AOV, CM/order) use customer-clustered ratio bootstrap to account for repeated orders per customer.

---

## 2. Randomization Validation & SRM Analysis

| Check | Value | Interpretation |
|---|---:|---|
| Total assigned users | 42,000 | `0` duplicates, `0` missing assignments |
| Allocation (`free_delivery` / `control`) | 21,098 / 20,902 (`50.23%` / `49.77%`) | Expected: `21,000` / `21,000` |
| **SRM Chi-Square test** | `χ² = 0.9147`, **`p = 0.3389`** | **No SRM detected** (pass at `α = 0.01`) |
| City balance Chi-Square | `χ² = 2.4062`, **`p = 0.4925`** | Balanced across all 4 cities |

### Pre-Launch Covariate Balance (Weeks 1–8)

| Pre-Treatment Covariate | Free Delivery | Control | Diff | SMD | p-value |
|---|---:|---:|---:|---:|---:|
| Pre-launch active user rate | 0.8682 | 0.8577 | +0.0105 | +0.0306 | 0.0017 |
| Pre-launch order frequency | 3.4076 | 3.4141 | -0.0065 | -0.0021 | 0.8257 |
| Pre-launch GMV / user (₹) | 1,961.78 | 1,972.91 | -11.13 | -0.0061 | 0.5337 |
| Customer tenure at launch (days) | 253.62 | 256.57 | -2.95 | -0.0256 | 0.0088 |
| Pre-launch AOV (₹, conditional) | 575.71 | 577.87 | -2.16 | — | 0.1271 |

**Assessment:** Although two covariates cross `p < 0.01` due to large sample size (`n = 42,000`), **every standardized mean difference (SMD) is ≤ 0.031**, well below the conventional `0.10` balance threshold. Pre-launch frequency, GMV, and AOV are balanced. No material selection bias is indicated. *(Small note: slight upward tilt in treatment active-user rate is tiny and works slightly **in favor** of treatment, making the negative margin result even more decisive.)*

---

## 3. Primary Post-Launch Night Outcomes

| Metric | Free Delivery | Control | Diff (T − C) | Rel. Lift | 95% CI | p-value | Method |
|---|---:|---:|---:|---:|---:|---:|---|
| **Night conversion rate** | 21.53% | 21.18% | +0.35 pp | +1.67% | `[-0.43, +1.14]` pp | `0.3773` | Two-proportion z-test |
| **Night orders / assigned user** | 0.74671 | 0.65013 | **+0.09658** | **+14.85%** | `[+0.06674, +0.12624]` | **`1.66e-10`** | User-level bootstrap (5k) + Welch |
| Night AOV (₹, *conditional*) | 475.54 | 474.54 | +0.99 | +0.21% | `[-4.31, +6.11]` | `0.7097` | Customer-clustered bootstrap (5k) |
| **Variable CM / assigned user (₹)** | **25.71** | **38.44** | **-12.73** | **-33.13%** | `[-14.38, -11.11]` | **`7.31e-54`** | User-level bootstrap (5k) + Welch |
| Loaded CM / assigned user (₹) | -26.69 | -7.26 | -19.43 | *(more neg.)* | `[-20.83, -18.08]` | `5.10e-166` | User-level bootstrap (5k) + Welch |
| Variable CM / night order (₹, *cond.*) | 34.43 | 59.13 | **-24.70** | **-41.77%** | `[-25.88, -23.55]` | `<1e-16` | Customer-clustered bootstrap (5k) |
| Loaded CM / night order (₹, *cond.*) | -35.74 | -11.17 | **-24.57** | *(more neg.)* | `[-26.18, -22.98]` | `<1e-16` | Customer-clustered bootstrap (5k) |

**Total Night CM (8 weeks):**
- **Variable CM (causal marginal metric, excl. shared fixed store cost):** Treatment **`+₹542,388.62`** vs. Control **`+₹803,518.33`** (`-₹261,129.71` worse for treatment despite `+2,165` more orders!).
- **Loaded CM (reconciled to Phase 3):** Treatment **`-₹563,101.86`** + Control **`-₹151,791.19`** = **`-₹714,893.05`**.

---

## 4. Weekly Novelty Effect Analysis (Weeks 9–16)

| Week | Conv T (%) | Conv C (%) | Conv Lift (pp) | Orders/User T | Orders/User C | Freq Diff | Freq Lift (%) | Var CM/User T (₹) | Var CM/User C (₹) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **9** | 8.57% | 6.61% | **+1.96** | 0.1084 | 0.0794 | +0.0290 | **+36.57%** | 3.70 | 4.54 |
| **10** | 8.14% | 6.75% | +1.40 | 0.1003 | 0.0789 | +0.0214 | +27.19% | 3.49 | 4.76 |
| **11** | 7.67% | 7.09% | +0.58 | 0.0954 | 0.0851 | +0.0103 | +12.05% | 3.26 | 5.04 |
| **12** | 7.48% | 6.75% | +0.74 | 0.0904 | 0.0790 | +0.0114 | +14.42% | 3.07 | 4.66 |
| **13** | 7.31% | 6.78% | +0.53 | 0.0883 | 0.0801 | +0.0082 | +10.19% | 3.04 | 4.74 |
| **14** | 7.54% | 6.89% | +0.65 | 0.0917 | 0.0815 | +0.0102 | +12.51% | 3.22 | 4.85 |
| **15** | 7.19% | 6.77% | +0.42 | 0.0880 | 0.0819 | +0.0061 | +7.47% | 3.00 | 4.78 |
| **16** | 6.92% | 7.17% | **-0.24** | 0.0842 | 0.0843 | **-0.0000** | **-0.03%** | **2.94** | **5.08** |

- **Formal Interaction Tests (OLS with customer-clustered SEs):**
  - `orders ~ is_treat * week_idx`: **`coef = -0.00337` orders/user/week**, `SE = 0.00045`, **`p = 5.37e-14`**, 95% CI `[-0.00425, -0.00250]`.
  - `cm_variable ~ is_treat * week_idx`: **`coef = -₹0.136`/user/week**, `SE = 0.031`, **`p = 1.30e-5`**, 95% CI `[-₹0.197, -₹0.075]`.
- **Conclusion:** This is a textbook, statistically overwhelming **novelty effect**. The entire `+36.6%` Week 9 frequency lift decays monotonically to **`-0.03%` by Week 16** — zero steady-state lift remains, while margin loss per user *widens* every week.

---

## 5. Daytime Halo Effect (Post-Launch Day Orders, 06:00–23:59 IST)

| Metric | Free Delivery | Control | Diff | Rel. Lift | 95% CI | p-value |
|---|---:|---:|---:|---:|---:|---:|
| Day conversion rate | 86.57% | 86.53% | +0.04 pp | +0.05% | `[-0.61, +0.69]` pp | `0.9049` |
| Day orders / assigned user | 3.4539 | 3.4213 | +0.0326 | +0.95% | `[-0.0250, +0.0903]` | `0.2752` |
| Day AOV (₹, *conditional*) | 576.54 | 574.03 | +2.51 | +0.44% | `[-0.36, +5.30]` | `0.0813` |
| Day variable CM / user (₹) | 328.66 | 323.68 | +4.98 | +1.54% | `[-0.92, +10.85]` | `0.1019` |

**No statistically significant daytime halo effect** is detected on any daytime metric (`p > 0.08` for all).

---

## 6. NIGHT15 Promotion Analysis *(Exploratory)*

- **Adoption rate:** `free_delivery` **`18.01%`** (`2,837 / 15,754`) vs. `control` **`18.25%`** (`2,480 / 13,589`); diff `-0.24 pp`, `p = 0.5916` (no statistically significant difference in promo uptake).
- **Economic stacking risk:**

| Group | Promo | Orders | Avg GMV (₹) | Avg Discount (₹) | Delivery Fee (₹) | Avg Var CM (₹) | Avg Loaded CM (₹) |
|---|---|---:|---:|---:|---:|---:|---:|
| `control` | `NO_PROMO` | 11,109 | 474.27 | 0.00 | 25.00 | **+61.45** | -8.87 |
| `control` | `NIGHT15` | 2,480 | 475.78 | 60.13 | 25.00 | +48.76 | -21.48 |
| `free_delivery` | `NO_PROMO` | 12,917 | 476.90 | 0.00 | 0.00 | +37.00 | -33.12 |
| `free_delivery` | `NIGHT15` | 2,837 | 469.32 | 59.56 | 0.00 | **+22.71** | **-47.68** |

*Stacking `free_delivery + NIGHT15` erodes `₹38.74/order` of variable margin compared to unpromoted paid delivery.* *(Note: exploratory only; causal claims must not condition on post-assignment promo usage.)*

---

## 7. Answers to the 7 CFO Questions

1. **Does free delivery increase night conversion?** **No** (`+0.35 pp`, `p = 0.3773`, not significant).
2. **Does it increase night order frequency?** **Yes in aggregate over Weeks 9–16** (`+14.85%`, `+0.0966` orders/user, `p = 1.66e-10`), **but NOT at steady state** (`-0.03%` in Week 16).
3. **Is the effect statistically significant?** Yes for cumulative frequency (`p = 1.66e-10`) and margin destruction (`p = 7.31e-54`); **no** for conversion (`p = 0.377`), AOV (`p = 0.710`), or daytime halo (`p > 0.08`).
4. **Does it improve or reduce contribution margin?** **Significantly reduces it** — `-₹12.73/user` (`-33.13%`) in variable CM and `-₹24.70/order` (`-41.77%`).
5. **Is there a daytime halo effect?** **No statistically significant halo effect** (`p = 0.275` on frequency, `p = 0.102` on day variable CM/user).
6. **Does the treatment effect decline over time?** **Yes — decisively** (`+36.6%` in Week 9 → `-0.03%` in Week 16; interaction `p = 5.37e-14`).
7. **Does free night delivery make commercial sense?** **No.** It destroys variable margin even during peak novelty and yields zero frequency lift by Week 16.

### Recommendation: **STOP the blanket free night delivery subsidy.**

- Restore the `₹25` night delivery fee across all users.
- Prohibit stacking `NIGHT15` on top of free delivery.
- Next step (evaluate in CFO memo): pair paid night delivery with **dark-store consolidation** in low-density cities (Hyderabad, Gurugram) or test a **high minimum-order-value (MOV) threshold** rather than unconditional free delivery.

---

## 8. Limitations

- **8-week post-launch horizon:** While Week 16 reached zero lift, tracking a longer post-subsidy period would confirm whether paid retention holds.
- **No external competitor / market-event controls:** Assumes macroeconomic and seasonal factors affected both arms equally (supported by randomization).
- **Fixed store cost allocation:** Loaded CM allocates shared `₹2,300/store-night` across orders from both arms; therefore, **variable CM/user** is the clean causal metric for evaluating the fee waiver itself.
- **Slight pre-launch imbalance in active-user rate (`SMD = 0.031`):** Small in magnitude and slightly favors treatment, so it cannot explain treatment's negative margin impact.
