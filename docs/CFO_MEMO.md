# MEMORANDUM

**TO:** Chief Financial Officer, Zippto  
**FROM:** Data Analytics Team  
**DATE:** 27 December 2026  
**SUBJECT:** Zippto Night Owl — Decision on Late-Night Delivery & Free-Delivery Subsidy

---

## Decision

**STOP the blanket free night delivery subsidy immediately, restore the ₹25 night delivery fee, and block stacking `NIGHT15` promotions on waived delivery fees.**

Do **not** shut down night delivery entirely across all markets yet. Late-night demand is **variable-margin positive (+₹45.87 per order)** before fixed store costs, and **Bengaluru is nearly breakeven (-₹4.69 per order)**. After ending the fee waiver, run focused operational tests—rather than permanent changes—to improve fixed-cost absorption in lower-density cities (**Hyderabad** and **Gurugram**).

---

## Three Pieces of Quantitative Evidence

1. **Free delivery destroys margin with zero steady-state volume lift.**  
   In a clean randomized trial of **42,000 customers** (no sample ratio mismatch, *p* = 0.34), waiving the ₹25 fee generated a **+14.85% cumulative increase** in night orders per user—but the gain was **entirely a decaying novelty effect**. Weekly lift dropped from **+36.57% in Week 9** to **−0.03% in Week 16** (interaction *p* = 5.4 × 10⁻¹⁴). Meanwhile, **variable contribution margin per assigned user fell by ₹12.73 (−33.13%, *p* < 10⁻⁵⁰)**, costing **₹261,130** in lost variable margin versus control over 8 weeks—with no statistically significant lift in conversion (+0.35 pp, *p* = 0.38), basket size (+₹0.99, *p* = 0.71), or daytime orders (+0.95%, *p* = 0.28).

2. **Night delivery loses ₹714,893 over 8 weeks because fixed store costs exceed variable profit.**  
   Across **29,343 night orders** (00:00–03:59 IST), Zippto earned **+₹1,345,907 (+₹45.87/order)** before store overhead, but incurred **₹2,060,800** in fixed night store costs (**896 store-nights × ₹2,300**), yielding a fully loaded loss of **−₹24.36 per order** (vs. **+₹94.88** during the day). Night orders also have **17% smaller baskets** (₹475 vs. ₹575) and a **1.5× higher refund rate** (2.72% vs. 1.81%).

3. **Two cities drive 78% of total night losses due to low order density.**  
   Every city pays the same ₹515,200 fixed night store cost (4 stores × 56 nights). **Bengaluru** (45.0 orders/store-night) loses just **−₹4.69/order (−₹47,253 total)** and **Mumbai** (40.1) loses **−₹12.34/order (−₹110,718)**. In contrast, **Hyderabad** (22.6 orders/store-night) loses **−₹54.67/order (−₹276,700)** and **Gurugram** (23.4) loses **−₹53.49/order (−₹280,222)**—a combined **−₹556,922** (**77.9%** of all night losses).

---

## Financial Implications & Key Risks

- **Immediate upside:** Ending the free-delivery waiver and keeping `NIGHT15` unstacked restores **₹24.70/order** in variable margin on treated orders (saving ~₹3.3L+ over an 8-week cycle on comparable volume; exact realized savings depend on post-fee retention).
- **Risk 1 — Post-subsidy demand dip:** Removing free delivery may push night orders below Week 16's 3,538 orders/week, raising fixed store cost per order until order density adjusts. *(Note: **85.7% night repeat rate** suggests meaningful habit formation, but paid retention must be tracked for 4–8 weeks.)*
- **Risk 2 — Service/SLA trade-off:** Consolidating stores or trimming hours (03:00–03:59 is the weakest hour at −₹25.10/order) could lengthen delivery times and erode the current **80.3% on-time rate**.
- **Risk 3 — Untested assumptions:** Store consolidation, shorter hours, and minimum-order-value (MOV) thresholds are **hypotheses—not proven fixes**—and must be tested before permanent rollout.

---

## Recommended Next Steps

1. **Week 1 (Immediate):** Restore the **₹25 night delivery fee** for all users; disable stacking `NIGHT15` with fee waivers.
2. **Weeks 2–5 (Monitor):** Track paid night order volume, repeat rate, and refund rate weekly (especially investigating why night refunds are 1.5× day refunds).
3. **Weeks 6–10 (Test, don't assume):** Run targeted A/B or geo-holdout pilots for (a) **consolidating 4 → 2 night stores** in Hyderabad & Gurugram, (b) **closing the 03:00–03:59 hour**, and/or (c) a **minimum order value** fee waiver threshold.
