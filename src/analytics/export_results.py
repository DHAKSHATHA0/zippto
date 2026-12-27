"""Export Phase 3 analytical CSVs and markdown reports."""

from pathlib import Path
from typing import Dict, List
import pandas as pd


def export_phase3_outputs(
    answers: List[Dict],
    ue_tables: Dict[str, pd.DataFrame],
    cust_tables: Dict[str, pd.DataFrame],
    exp_tables: Dict[str, pd.DataFrame],
    processed_dir: Path,
    reports_dir: Path,
) -> None:
    """Write Phase 3 CSV exports and Markdown reports."""
    processed_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)

    answers_df = pd.DataFrame(answers)
    answers_df.to_csv(processed_dir / "business_answers.csv", index=False)
    ue_tables["city"].to_csv(processed_dir / "city_profitability.csv", index=False)
    ue_tables["hourly"].to_csv(processed_dir / "hourly_profitability.csv", index=False)
    cust_tables["segments"].to_csv(processed_dir / "customer_segments.csv", index=False)
    exp_tables["summary"].to_csv(processed_dir / "experiment_summary.csv", index=False)
    ue_tables["weekly"].to_csv(processed_dir / "weekly_performance.csv", index=False)

    # 1. phase3_business_analysis.md
    md = [
        "# Phase 3: Business Analysis — All 12 Questions",
        "",
        "All metrics are computed directly via DuckDB SQL on cleaned data and cross-validated against Pandas.",
        "",
        "## Summary Table",
        "",
        "| Q# | Question | Answer | Validation |",
        "| :--- | :--- | :--- | :--- |",
    ]
    for a in answers:
        md.append(f"| {a['question_id']} | {a['question']} | **{a['answer_display']}** | {a['validation_status']} |")

    md.extend(["", "## Detailed Question Breakdown", ""])
    for a in answers:
        md.extend([
            f"### {a['question_id']}: {a['question']}",
            f"- **Business Definition**: {a['definition']}",
            f"- **Result**: `{a['answer_display']}`",
            f"- **Business Interpretation**: {a['interpretation']}",
            f"- **Validation**: {a['validation_status']} (Pandas cross-check: `{a['pandas_check']}`)",
            "",
            "```sql",
            a["sql"].strip(),
            "```",
            "",
        ])

    (reports_dir / "phase3_business_analysis.md").write_text("\n".join(md), encoding="utf-8")

    # 2. phase3_sql_results.md
    nd = ue_tables["night_day"]
    sql_md = [
        "# Phase 3: SQL Analytics & Unit Economics Results",
        "",
        "## 1. Night vs Day Unit Economics (Since Launch)",
        "",
        nd.to_string(index=False),
        "",
        "## 2. City Profitability (Since Launch)",
        "",
        ue_tables["city"].to_string(index=False),
        "",
        "## 3. Customer Segments (Since Launch)",
        "",
        cust_tables["segments"].to_string(index=False),
        "",
        "## 4. A/B Experiment Summary (Since Launch)",
        "",
        exp_tables["summary"].to_string(index=False),
        "",
    ]
    (reports_dir / "phase3_sql_results.md").write_text("\n".join(sql_md), encoding="utf-8")
