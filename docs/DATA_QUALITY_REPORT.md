# Zippto Night Owl — Phase 2 Data Quality Report

> Generated strictly from actual execution of `python -m src.clean` against immutable files in `data/raw/`. Every metric matches `data/processed/phase2_audit_summary.json` and the `data_quality_audit` table inside `data/processed/zippto_night_owl.duckdb`.

---

## 1. Before-and-After Summary Table

| Metric / Issue | Before (Raw) | After (Cleaned) | Affected / Removed | Cleaning Rule & Fix Applied | Validation Result |
|---|---:|---:|---:|---|---|
| **Raw order rows** | 340,249 | 340,249 (`raw_orders_audit`) | 0 | Loaded unmodified with `raw_row_id` snapshot | PASS |
| **Exact duplicates** | 1,133 redundant rows | 0 | 1,133 removed | Dropped exact duplicate rows across all 15 original columns (`keep="first"`) | PASS |
| **Cross-system duplicates** | 2,569 redundant rows | 0 | 2,569 removed | After IST + city normalization, verified 0 business-col diffs, deduplicated on `order_id` preferring `app` | PASS |
| **Total duplicate rows removed** | 3,702 | 0 | 3,702 removed | Exact (`1,133`) + cross-system (`2,569`); `340,249 → 336,547` canonical rows | PASS |
| **Test orders** | 917 raw rows (`900` unique) | 0 in analytical tables | 900 quarantined | Quarantined `is_test == True` / `customer_id == 'C_TEST_QA'` into `quarantine_test_orders` | PASS |
| **Delivered orders** | 321,328 raw | 316,981 (`delivered_orders`) | 4,347 removed (`3,477` dups + `870` test) | Deduped, non-test `status == 'DELIVERED'` only | PASS |
| **Refund rows** | 10,128 raw | 10,005 (`refunds_clean`) | 123 dup rows removed | Extracted `-R` refund rows, linked 1:1 to original delivered order | PASS |
| **Cancelled orders** | 8,793 raw | 8,661 (`cancelled_orders`) | 132 removed (`102` dups + `30` test) | Separated into `cancelled_orders` staging/audit table | PASS |
| **UTC-stamped timestamps** | 102,224 raw (`legacy_pos`) | 0 un-converted | 102,224 converted | Parsed `legacy_pos` ISO-8601 `...Z` as UTC, converted to `Asia/Kolkata` (IST) | PASS |
| **IST timestamps** | 238,025 raw naive (`app`) | 336,547 canonical IST | 100% standardized | Parsed `app` as naive IST; stored `order_timestamp_ist` + `order_timestamp_ist_iso` (`+05:30`) | PASS |
| **City spelling variations** | 13 raw distinct values | 4 canonical cities | 102,281 rows normalized (post-exact-dedup) | Mapped trimmed lowercase spellings to `{Bengaluru, Mumbai, Gurugram, Hyderabad}` | PASS |
| **Unmapped city values** | 0 | 0 | 0 | Strict lookup against `config.CITY_MAPPING` + dimension checks | PASS |
| **Orphan refunds** | 0 | 0 | 0 | All 10,005 `-R` IDs match exactly one `delivered_orders.order_id` | PASS |
| **Duplicate refund IDs** | 123 (pre-dedup) | 0 | 123 dup rows removed | Unique PK verified on `refunds_clean.refund_order_id` | PASS |
| **Missing critical fields** | 0 (excl. `delivered_minutes` on non-delivered) | 0 in `delivered_orders` | 0 | Checked 14 critical columns; `promo_code` is intentionally nullable (`259,991` nulls) | PASS |

---

## 2. Duplicate Reconciliation

| Step | Rows In | Rows Removed | Rows Out | Breakdown |
|---|---:|---:|---:|---|
| Raw `orders.csv` | 340,249 | — | 340,249 | `DELIVERED`: 321,328; `REFUNDED`: 10,128; `CANCELLED`: 8,793 |
| Exact dedup (all 15 raw cols) | 340,249 | 1,133 | 339,116 | `DELIVERED`: 1,053; `REFUNDED`: 42; `CANCELLED`: 38 (`is_test`: 6) |
| Cross-system `order_id` dedup | 339,116 | 2,569 | 336,547 | `DELIVERED`: 2,424; `REFUNDED`: 81; `CANCELLED`: 64 (`is_test`: 11) |
| **Total duplicates removed** | — | **3,702** | **336,547** | `legacy_pos` dropped: 1,677; `app` dropped: 892 |

**Canonical selection rule:**
1. Prefer `source_system == 'app'` over `'legacy_pos'` (`1,547` cross-system pairs resolved this way).
2. Prefer canonical city spelling over non-canonical spelling.
3. Tie-break by earliest original row index.
4. Business-equivalence assertion passed with **0 differences** across all 13 business columns (`customer_id`, `store_id`, `rider_id`, `city_clean`, `order_timestamp_ist`, `status`, `gmv`, `discount`, `delivery_fee`, `promo_code`, `promised_minutes`, `delivered_minutes`, `is_test`).

---

## 3. Timezone & Boundary Validation

| Check | Result |
|---|---:|
| Raw `legacy_pos` rows (UTC `...Z`) | 102,224 |
| Raw `app` rows (naive IST) | 238,025 |
| `legacy_pos` rows missing `Z` suffix | 0 |
| `app` rows unexpectedly containing `Z` | 0 |
| Malformed / null timestamps | 0 |
| Post-exact-dedup UTC rows shifted day → night | 10,184 |
| Post-exact-dedup UTC rows shifted night → day | 7,493 |
| Post-exact-dedup UTC rows shifted pre-launch → post-launch | 201 |

Raw `created_at` values are preserved in `raw_created_at`; normalized IST values are stored in `order_timestamp_ist` and `order_timestamp_ist_iso`. Night (`00:00`–`04:00` IST) and launch (`>= 2026-09-28 00:00:00` IST) flags are derived strictly from `order_timestamp_ist`.

---

## 4. City Normalization & Cross-Table Validation

- Distinct raw spellings: `13` → canonical cities: `4` (`Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`).
- Unmapped values: `0`.
- Cross-table mismatches on non-test canonical orders:
  - vs. `stores_clean.city`: **0**
  - vs. `customers_clean.city`: **0**
  - vs. `riders_clean.city`: **0**

---

## 5. Test-Order Reconciliation

- Raw test rows (`is_test == True` or `customer_id == 'C_TEST_QA'`): **917**
  - Removed during exact dedup: **6**
  - Removed during cross-system dedup: **11**
  - Quarantined in `quarantine_test_orders`: **900** (`DELIVERED`: `870`, `CANCELLED`: `30`, `REFUNDED`: `0`)
- Overlap check: `900 / 900` carry both `is_test == True` and `customer_id == 'C_TEST_QA'` (`0` flag-only, `0` ID-only).

---

## 6. Refund Reconciliation

- Total clean refund rows (`refunds_clean`): **10,005**
- All `10,005` refund IDs end in `-R` and map **1:1** to a unique `delivered_orders.order_id`.
- Orphan refunds: **0** | Linked to cancelled: **0** | Linked to test: **0** | Duplicate refund IDs: **0** | Non-negative `refund_gmv`: **0**.
- Full refunds: **66** | Partial refunds: **9,939**.
- Refund lag (`refund_timestamp_ist - original_order_timestamp_ist`): min **`6.0h`**, max **`6.0h`**.
- Refunds crossing the launch boundary (original order pre-launch, refund timestamp post-launch): **33** (correctly attributed to original pre-launch order date in `refunds_clean`).
- Total refunded GMV (all 16 weeks, negative): **`-₹3,374,553.45`**.

---

## 7. Delivered Order Row Reconciliation

```text
canonical_orders (336,547)
  = delivered_orders       (316,981)   [Pre-launch: 143,255 | Post-launch Day: 144,383 | Post-launch Night: 29,343]
  + refunds_clean          ( 10,005)
  + cancelled_orders       (  8,661)
  + quarantine_test_orders (    900)
```

Store-night coverage (`store_nights_spine`): **`896`** rows (`16` night-enabled stores × `56` post-launch nights), with **`0`** zero-order store-nights.

---

## 8. Remaining Data-Quality Notes

- `delivered_orders.promo_code` contains `259,991` nulls (expected: orders placed without a promo code).
- `customers_clean` contains `1,598` customers with zero orders across all 16 weeks (intentionally retained for experiment denominators in Phase 4).
- **No unresolved critical data-quality issues remain.** All 17 automated pytest checks pass, and SHA-256 checksums confirm all raw files in `data/raw/` remain byte-for-byte identical to Phase 0.
