"""Generate data quality audit table, JSON summary, and Phase 2 markdown report."""

import json
from pathlib import Path
from typing import Dict, List
import pandas as pd


def build_audit_dataframe(audit_rows: List[Dict]) -> pd.DataFrame:
    """Convert list of audit step dicts into standardized DataFrame."""
    cols = [
        "issue_name",
        "dataset",
        "original_row_count",
        "affected_row_count",
        "rows_removed",
        "rows_transformed",
        "final_row_count",
        "cleaning_rule",
        "validation_status",
    ]
    return pd.DataFrame(audit_rows, columns=cols)


def write_phase2_reports(
    audit_df: pd.DataFrame,
    summary: Dict,
    audit_csv_path: Path,
    audit_json_path: Path,
    report_md_path: Path,
) -> None:
    """Write data_quality_audit.csv, phase2_audit.json, and phase2_data_quality_report.md."""
    audit_df.to_csv(audit_csv_path, index=False)

    with open(audit_json_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, default=str)

    md_lines = [
        "# Phase 2: Data Quality & ETL Audit Report",
        "",
        "## 1. Pipeline Summary",
        f"- **Raw `orders.csv` rows**: {summary['raw_orders_count']:,}",
        f"- **Duplicate extra rows removed**: {summary['deduplication']['extra_duplicate_rows_removed']:,} "
        f"(from {summary['deduplication']['duplicate_order_ids']:,} duplicate `order_id`s, "
        f"{summary['deduplication']['rows_in_duplicate_groups']:,} rows in duplicate groups)",
        f"- **UTC timestamps converted to IST**: {summary['timestamps']['utc_rows']:,} "
        f"(naive IST localized: {summary['timestamps']['naive_ist_rows']:,})",
        f"- **City values normalized**: {summary['cities']['transformed_rows']:,} rows transformed "
        f"({summary['cities']['raw_distinct_cities']} raw variants -> {summary['cities']['canonical_distinct_cities']} canonical cities)",
        f"- **Test orders excluded**: {summary['test_orders']['test_rows_excluded']:,} unique test orders "
        f"(raw test rows: {summary['raw_test_rows_count']:,})",
        f"- **Refund records processed**: {summary['refunds']['total_refund_rows']:,} unique refund rows "
        f"(0 orphans, {summary['refunds']['total_refunded_gmv_inr']:,.2f} INR refunded GMV)",
        f"- **Cleaned non-test order history (`cleaned_orders`)**: {summary['refunds']['remaining_order_rows']:,} rows "
        f"(DELIVERED + CANCELLED)",
        f"- **Analytical delivered orders (`analytical_orders`)**: {summary['analytics']['analytical_delivered_orders']:,} rows",
        f"- **DuckDB vs Pandas financial reconciliation**: {summary['reconciliation']['status']}",
        "",
        "## 2. Data Quality Audit Table",
        "",
        "| Issue | Dataset | Original Rows | Affected Rows | Removed | Transformed | Final Rows | Cleaning Rule | Status |",
        "| :--- | :--- | ---: | ---: | ---: | ---: | ---: | :--- | :--- |",
    ]

    for _, r in audit_df.iterrows():
        md_lines.append(
            f"| {r['issue_name']} | {r['dataset']} | {int(r['original_row_count']):,} | "
            f"{int(r['affected_row_count']):,} | {int(r['rows_removed']):,} | {int(r['rows_transformed']):,} | "
            f"{int(r['final_row_count']):,} | {r['cleaning_rule']} | {r['validation_status']} |"
        )

    md_lines.extend([
        "",
        "## 3. Financial Reconciliation (Pandas vs DuckDB)",
        "",
        f"- **Pandas `analytical_orders` Gross GMV**: {summary['reconciliation']['pandas_gross_gmv']:,.2f} INR",
        f"- **DuckDB `analytical_orders` Gross GMV**: {summary['reconciliation']['duckdb_gross_gmv']:,.2f} INR",
        f"- **Pandas `analytical_orders` Refunded GMV**: {summary['reconciliation']['pandas_refunded_gmv']:,.2f} INR",
        f"- **DuckDB `analytical_orders` Refunded GMV**: {summary['reconciliation']['duckdb_refunded_gmv']:,.2f} INR",
        f"- **Pandas `analytical_orders` Net GMV**: {summary['reconciliation']['pandas_net_gmv']:,.2f} INR",
        f"- **DuckDB `analytical_orders` Net GMV**: {summary['reconciliation']['duckdb_net_gmv']:,.2f} INR",
        "",
    ])

    report_md_path.write_text("\n".join(md_lines), encoding="utf-8")
