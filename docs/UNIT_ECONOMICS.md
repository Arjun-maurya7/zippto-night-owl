# Zippto Night Owl — Unit Economics Analysis (M2)

> Generated from `sql/03_unit_economics.sql` via `python -m src.economics` on post-launch delivered orders (`>= 2026-09-28 00:00:00 IST`).
>
> **Formula (Primary — Refund-Adjusted):**
> `Net Revenue = 0.22 × (GMV + refund_gmv − discount) + delivery_fee` *(note: `refund_gmv <= 0`)*
> `Contribution Margin = Net Revenue − Rider Cost − Packaging Cost (₹7) − Allocated Night Store Cost (₹2,300/store-night)`

---

## 1. Night vs. Day Economics (Post-Launch, 56 Days)

| Segment | Orders | Gross GMV (₹) | Discounts (₹) | Refund-Adj GMV (₹) | Delivery Fees (₹) | Net Rev (Refund-Adj, ₹) | Rider Cost (₹) | Packaging (₹) | Store Cost (₹) | Total CM (₹) | CM/Order (Adj, ₹) | CM/Order (Unadj, ₹) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Night (00–03)** | 29,343 | 13,940,154.26 | 318,078.94 | 13,561,155.98 | 339,725.00 | 3,253,201.95 | 1,701,894.00 | 205,401.00 | 2,060,800.00 | **-714,893.05** | **-24.36** | **-21.52** |
| **Day (06–23)** | 144,383 | 83,063,651.18 | 1,693,106.82 | 81,559,868.43 | 2,165,745.00 | 19,736,432.55 | 5,026,270.00 | 1,010,681.00 | 0.00 | **+13,699,481.55** | **+94.88** | **+97.17** |

**Key Structural Insight — Variable vs. Fully Loaded Night Margin:**
- **Before fixed store cost**, night orders **are variable-margin positive**: `+₹1,345,906.95` total (`+₹45.87`/order).
- **Fixed store cost** (`896 × ₹2,300 = ₹2,060,800.00`) equals **`₹70.23`/order** on average — wiping out the entire variable margin and turning night orders **`-₹24.36`/order negative**.

---

## 2. Night Economics by City (Worst to Best)

| Rank | City | Night Orders | Orders / Store-Night | Net Rev (Adj, ₹) | Rider + Pkg (₹) | Store Cost (₹) | Fixed Cost / Order (₹) | Total CM (₹) | CM/Order (Adj, ₹) | CM/Order (Unadj, ₹) |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | **Hyderabad** | 5,061 | 22.6 | 567,464.58 | 328,965.00 | 515,200.00 | 101.80 | **-276,700.42** | **-54.67** | -52.14 |
| 2 | **Gurugram** | 5,239 | 23.4 | 575,513.10 | 340,535.00 | 515,200.00 | 98.34 | **-280,221.90** | **-53.49** | -50.65 |
| 3 | **Mumbai** | 8,973 | 40.1 | 987,727.13 | 583,245.00 | 515,200.00 | 57.42 | **-110,717.87** | **-12.34** | -9.41 |
| 4 | **Bengaluru** | 10,070 | 45.0 | 1,122,497.14 | 654,550.00 | 515,200.00 | 51.16 | **-47,252.86** | **-4.69** | -1.77 |

*Every city runs `4` night-enabled stores × `56` nights = `224` store-nights (`₹515,200` fixed cost per city).*

---

## 3. City × Hour-Band Matrix

| City | Hour Band | Orders | Gross GMV (₹) | Refund-Adj GMV (₹) | Net Rev (Adj, ₹) | Rider Cost (₹) | Packaging (₹) | Store Cost (₹) | Total CM (₹) | CM/Order (Adj, ₹) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Bengaluru | Day (06–21) | 43,722 | 25,134,627.09 | 24,676,710.02 | 5,972,515.34 | 1,486,548.00 | 306,054.00 | 0.00 | +4,179,913.34 | +95.60 |
| Bengaluru | Late Evening (22–23) | 4,957 | 2,827,675.36 | 2,774,240.63 | 671,577.62 | 208,194.00 | 34,699.00 | 0.00 | +428,684.62 | +86.48 |
| Bengaluru | Night (00–03) | 10,070 | 4,806,626.25 | 4,672,821.09 | 1,122,497.14 | 584,060.00 | 70,490.00 | 515,200.00 | **-47,252.86** | **-4.69** |
| Gurugram | Day (06–21) | 23,159 | 13,378,362.54 | 13,135,537.58 | 3,176,223.40 | 787,406.00 | 162,113.00 | 0.00 | +2,226,704.40 | +96.15 |
| Gurugram | Late Evening (22–23) | 2,611 | 1,503,685.82 | 1,479,679.93 | 358,333.94 | 109,662.00 | 18,277.00 | 0.00 | +230,394.94 | +88.24 |
| Gurugram | Night (00–03) | 5,239 | 2,469,618.56 | 2,402,155.15 | 575,513.10 | 303,862.00 | 36,673.00 | 515,200.00 | **-280,221.90** | **-53.49** |
| Hyderabad | Day (06–21) | 23,025 | 13,226,254.22 | 12,992,870.40 | 3,143,989.95 | 782,850.00 | 161,175.00 | 0.00 | +2,199,964.95 | +95.55 |
| Hyderabad | Late Evening (22–23) | 2,556 | 1,486,536.80 | 1,460,954.42 | 353,155.49 | 107,352.00 | 17,892.00 | 0.00 | +227,911.49 | +89.17 |
| Hyderabad | Night (00–03) | 5,061 | 2,420,228.80 | 2,362,027.70 | 567,464.58 | 293,538.00 | 35,427.00 | 515,200.00 | **-276,700.42** | **-54.67** |
| Mumbai | Day (06–21) | 39,821 | 22,890,185.01 | 22,476,303.17 | 5,440,457.87 | 1,353,914.00 | 278,747.00 | 0.00 | +3,807,796.87 | +95.62 |
| Mumbai | Late Evening (22–23) | 4,532 | 2,616,324.34 | 2,563,572.28 | 620,178.94 | 190,344.00 | 31,724.00 | 0.00 | +398,110.94 | +87.84 |
| Mumbai | Night (00–03) | 8,973 | 4,243,680.65 | 4,124,152.04 | 987,727.13 | 520,434.00 | 62,811.00 | 515,200.00 | **-110,717.87** | **-12.34** |

*(Early Morning `04:00`–`05:59` IST has **0 orders** across all cities.)*

---

## 4. Hourly Profile Highlights (`00`–`23` IST)

- **Night (`00`–`03`, rider cost ₹58/order):** Every single night hour is margin-negative:
  - `00`: `12,281` orders → **-₹24.17/order** (unadj: -₹21.24)
  - `01`: `8,796` orders → **-₹24.41/order** (unadj: -₹21.84)
  - `02`: `5,303` orders → **-₹24.32/order** (unadj: -₹21.55)
  - `03`: `2,963` orders → **-₹25.10/order** (unadj: -₹21.68) — **most negative hour**
- **Day (`06`–`21`, rider cost ₹34/order):** Every hour is strongly profitable (**+₹94.44 to +₹97.01/order**).
- **Late Evening (`22`–`23`, rider cost ₹42/order):** Strongly profitable (**+₹87.26 to +₹88.33/order**).

*(Complete 24-hour output is stored in `data/processed/phase3_results.json`.)*

---

## 5. Store-Night Cost Reconciliation

- Night-enabled stores: **`16`** (`4` per city)
- Post-launch nights: **`56`** (`2026-09-28` to `2026-11-22` IST)
- Total store-nights in `store_nights_spine`: **`896`** (`0` zero-order store-nights)
- Reconciled fixed store cost: **`896 × ₹2,300 = ₹2,060,800.00`**
  - Matches `UE_NIGHT_VS_DAY` (`night`: `₹2,060,800.00`, `day`: `₹0.00`)
  - Matches `UE_BY_CITY_NIGHT` sum (`4 × ₹515,200.00 = ₹2,060,800.00`)
  - Matches `UE_BY_HOUR` sum (`₹2,060,799.99`, rounding delta `₹0.01`)

---

## 6. Refund Sensitivity Analysis

| Segment | CM/Order (Refund-Adj, ₹) | CM/Order (Unadjusted, ₹) | Refund Impact / Order (₹) | Total Refund Impact on Net Rev (₹) |
|---|---:|---:|---:|---:|
| **Night** | -24.36 | -21.52 | **-2.84** | -83,379.62 |
| **Day** | +94.88 | +97.17 | **-2.29** | -330,832.21 |

Refunds reduce contribution margin in **both** definitions but do not flip the sign: night delivery is unprofitable even **without** refund deductions (`-₹21.52`/order).

---

## 7. Business Conclusions

1. **Are night orders margin-positive?** **No.** Night delivery loses **-₹24.36/order** (`-₹714,893.05` total over 8 weeks) on a fully loaded basis, though it is **variable-margin positive** (`+₹45.87/order` before store fixed costs).
2. **Which city performs worst?** **Hyderabad** (`-₹54.67/order`), followed closely by **Gurugram** (`-₹53.49/order`, largest total rupee loss at `-₹280,221.90`). Both suffer from ~half the order density per store-night of Bengaluru (`22.6`–`23.4` vs. `45.0`).
3. **Which hours are most expensive?** Hour **03:00–03:59 IST** (`-₹25.10/order`, lowest volume: `2,963` orders). All four night hours (`00`–`03`) lose roughly `₹24`–`₹25`/order because rider cost is `₹58` (`+71%` vs. day `₹34`) and fixed store cost is `₹70.23`/order on average.
4. **Is night delivery commercially sustainable today?** **Not in its current 4-city, 16-store, flat-cost configuration.** However, Bengaluru (`-₹4.69/order`) and Mumbai (`-₹12.34/order`) are close to breakeven — meaning **consolidating night dark stores** (fewer stores per city), **trimming low-density cities/hours**, or **raising AOV / restoring delivery fees** can realistically push Tier-1 night markets into profitability (to be evaluated alongside the Phase 4 experiment readout).
