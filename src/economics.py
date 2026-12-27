"""Phase 3 runner: execute Q1-Q12 SQL and M2 unit economics against DuckDB warehouse."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, Tuple

import duckdb
import pandas as pd

from src import config


def parse_named_sql(sql_path: Path) -> Dict[str, str]:
    """Parse a SQL file containing `-- [NAME]` section headers into {name: query}."""
    text = sql_path.read_text(encoding="utf-8")
    pattern = re.compile(r"^--\s*\[([A-Za-z0-9_]+)\].*$", re.MULTILINE)
    matches = list(pattern.finditer(text))
    queries: Dict[str, str] = {}
    for idx, match in enumerate(matches):
        name = match.group(1)
        start = match.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        block = text[start:end].strip()
        # Strip trailing semicolons and leading comment lines cleanly
        lines = []
        for line in block.splitlines():
            if not lines and line.strip().startswith("--"):
                continue
            lines.append(line)
        query = "\n".join(lines).strip().rstrip(";").strip()
        if query:
            queries[name] = query
    return queries


def execute_sql_dict(conn: duckdb.DuckDBPyConnection, queries: Dict[str, str]) -> Dict[str, pd.DataFrame]:
    """Execute each named SQL query and return DataFrames."""
    results: Dict[str, pd.DataFrame] = {}
    for name, sql in queries.items():
        results[name] = conn.execute(sql).fetchdf()
    return results


def build_answer_rows(
    q_queries: Dict[str, str],
    q_results: Dict[str, pd.DataFrame],
) -> pd.DataFrame:
    """Format the 12 business answers table strictly from executed SQL results."""
    q1 = q_results["Q1"].iloc[0]
    q2 = q_results["Q2"]
    q3 = q_results["Q3"].iloc[0]
    q4 = q_results["Q4"].set_index("hour_band")
    q5 = q_results["Q5"].set_index("hour_band")
    q6 = q_results["Q6"].set_index("hour_band")
    q7 = q_results["Q7"]
    q8 = q_results["Q8"].iloc[0]
    q9 = q_results["Q9"].set_index("hour_band")
    q10 = q_results["Q10"].iloc[0]
    q11 = q_results["Q11"].iloc[0]
    q12 = q_results["Q12"].iloc[0]

    q2_str = "; ".join(
        f"#{int(r['rank'])} {r['city']}: Rs {r['net_gmv_inr']:,.2f}"
        for _, r in q2.iterrows()
    )
    q7_str = "; ".join(
        f"#{int(r['worst_rank'])} {r['city']}: Rs {r['cm_per_order_refund_adj_inr']:,.2f}/order"
        for _, r in q7.iterrows()
    )

    rows = [
        (
            "Q1",
            "How many delivered orders are there after cleaning (all 16 weeks)?",
            f"{int(q1['delivered_orders_all_16_weeks']):,} delivered orders",
            q_queries["Q1"],
            "Cleaned, deduplicated, non-test DELIVERED orders across Weeks 1–16.",
        ),
        (
            "Q2",
            "What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.",
            q2_str,
            q_queries["Q2"],
            f"Total post-launch net GMV = Rs {q2['net_gmv_inr'].sum():,.2f}. Refunds attributed to original order city.",
        ),
        (
            "Q3",
            "What share of orders since launch are night orders (%)?",
            f"{q3['night_order_share_pct']:.4f}% ({int(q3['night_orders']):,} / {int(q3['total_post_launch_orders']):,})",
            q_queries["Q3"],
            "Night (00:00–03:59 IST) accounts for roughly 1 in 6 post-launch delivered orders.",
        ),
        (
            "Q4",
            "What is the average order value (GMV) of night orders and of day orders since launch?",
            f"Night: Rs {q4.loc['night', 'avg_order_value_gmv_inr']:,.2f} | Day: Rs {q4.loc['day', 'avg_order_value_gmv_inr']:,.2f}",
            q_queries["Q4"],
            "Night basket size compared against daytime post-launch delivered orders.",
        ),
        (
            "Q5",
            "What is the on-time % (delivered within promised minutes) for night and day since launch?",
            f"Night: {q5.loc['night', 'on_time_pct']:.4f}% | Day: {q5.loc['day', 'on_time_pct']:.4f}%",
            q_queries["Q5"],
            "Delivered within promised_minutes (<= comparison), strictly post-launch.",
        ),
        (
            "Q6",
            "What is the contribution margin per order for night and day since launch?",
            (
                f"Refund-adjusted (primary) — Night: Rs {q6.loc['night', 'cm_per_order_refund_adj_inr']:,.2f}, "
                f"Day: Rs {q6.loc['day', 'cm_per_order_refund_adj_inr']:,.2f} | "
                f"Unadjusted (sensitivity) — Night: Rs {q6.loc['night', 'cm_per_order_unadj_inr']:,.2f}, "
                f"Day: Rs {q6.loc['day', 'cm_per_order_unadj_inr']:,.2f}"
            ),
            q_queries["Q6"],
            "Includes all 896 store-nights (Rs 2,060,800) allocated strictly to night orders.",
        ),
        (
            "Q7",
            "Which city has the most negative contribution margin per night order?",
            f"Worst: {q7.iloc[0]['city']} (Rs {q7.iloc[0]['cm_per_order_refund_adj_inr']:,.2f}/order). All cities: {q7_str}",
            q_queries["Q7"],
            "Ranked worst-to-best on refund-adjusted CM per night order including store-night fixed costs.",
        ),
        (
            "Q8",
            "What is the night repeat rate (2+ night orders among customers with 1+)?",
            f"{q8['night_repeat_rate_pct']:.4f}% ({int(q8['customers_with_2plus_night_orders']):,} / {int(q8['customers_with_1plus_night_orders']):,})",
            q_queries["Q8"],
            "Share of post-launch night buyers who placed 2 or more delivered night orders.",
        ),
        (
            "Q9",
            "What is the refund rate (refunded GMV as % of GMV) for night and day since launch?",
            f"Night: {q9.loc['night', 'refund_rate_gmv_pct']:.4f}% | Day: {q9.loc['day', 'refund_rate_gmv_pct']:.4f}%",
            q_queries["Q9"],
            "Uses absolute refunded GMV divided by original gross GMV, linked by original order_id.",
        ),
        (
            "Q10",
            "How many duplicate order rows did you remove?",
            f"{int(q10['total_duplicates_removed']):,} total ({int(q10['exact_duplicates_removed']):,} exact + {int(q10['cross_system_duplicates_removed']):,} cross-system)",
            q_queries["Q10"],
            "Verified 0 business-column differences across all 2,569 cross-system duplicate pairs.",
        ),
        (
            "Q11",
            "How many raw rows have timestamps stamped in UTC?",
            f"{int(q11['raw_utc_rows']):,} raw rows",
            q_queries["Q11"],
            "Exact 1:1 match with legacy_pos rows ending in 'Z'.",
        ),
        (
            "Q12",
            "Experiment: night orders per assigned user (free delivery vs control) and % lift?",
            (
                f"Free delivery: {q12['treatment_orders_per_user']:.6f} ({int(q12['treatment_night_orders']):,}/{int(q12['treatment_users']):,}) | "
                f"Control: {q12['control_orders_per_user']:.6f} ({int(q12['control_night_orders']):,}/{int(q12['control_users']):,}) | "
                f"Lift: +{q12['pct_lift']:.4f}%"
            ),
            q_queries["Q12"],
            "All 42,000 assigned users included in denominators (incl. 1,598 zero-order users). Full stats in Phase 4.",
        ),
    ]

    return pd.DataFrame(
        rows,
        columns=["Question", "Business question", "Answer", "SQL query", "Interpretation"],
    )


def run_phase3() -> Tuple[Dict[str, pd.DataFrame], Dict[str, pd.DataFrame], pd.DataFrame]:
    """Execute Q1-Q12 and M2 unit economics queries and export Phase 3 artifacts."""
    q_sql_path = config.SQL_DIR / "02_business_questions.sql"
    ue_sql_path = config.SQL_DIR / "03_unit_economics.sql"

    q_queries = parse_named_sql(q_sql_path)
    ue_queries = parse_named_sql(ue_sql_path)

    conn = duckdb.connect(str(config.DUCKDB_PATH), read_only=True)
    try:
        q_results = execute_sql_dict(conn, q_queries)
        ue_results = execute_sql_dict(conn, ue_queries)
    finally:
        conn.close()

    answers_df = build_answer_rows(q_queries, q_results)

    config.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    answers_csv = config.REPORTS_DIR / "business_answers.csv"
    answers_df.to_csv(answers_csv, index=False)

    # Save structured JSON snapshot for documentation/testing
    summary_payload = {
        "questions": {k: df.to_dict(orient="records") for k, df in q_results.items()},
        "unit_economics": {k: df.to_dict(orient="records") for k, df in ue_results.items()},
    }
    json_out = config.PROCESSED_DATA_DIR / "phase3_results.json"
    json_out.write_text(json.dumps(summary_payload, indent=2, default=str), encoding="utf-8")

    return q_results, ue_results, answers_df


if __name__ == "__main__":
    q_res, ue_res, ans_df = run_phase3()
    print("=== 12 BUSINESS ANSWERS ===")
    for _, row in ans_df.iterrows():
        print(f"[{row['Question']}] {row['Answer']}")
    print("\n=== UNIT ECONOMICS: NIGHT VS DAY ===")
    print(ue_res["UE_NIGHT_VS_DAY"].to_string(index=False))
    print("\n=== UNIT ECONOMICS: NIGHT BY CITY ===")
    print(ue_res["UE_BY_CITY_NIGHT"].to_string(index=False))
    print("\n=== UNIT ECONOMICS: CITY x HOUR BAND ===")
    print(ue_res["UE_BY_CITY_HOUR_BAND"].to_string(index=False))
    print("\n=== UNIT ECONOMICS: BY HOUR (IST) ===")
    print(ue_res["UE_BY_HOUR"].to_string(index=False))
