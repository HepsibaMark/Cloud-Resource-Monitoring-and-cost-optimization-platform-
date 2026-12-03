"""Export helpers for FinOps optimization reports."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pandas as pd


def build_markdown_report(
    summary: dict[str, Any],
    recommendations_df: pd.DataFrame,
    anomalies_count: int,
) -> str:
    """Generate a clean Markdown executive FinOps summary report."""
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# CloudPulse FinOps Optimization Report",
        f"_Generated: {now_str}_",
        "",
        "## Executive Summary",
        f"- **Current Monthly Spend:** ${summary['total_monthly_spend']:,.2f}",
        f"- **Post-Optimization Monthly Spend:** ${summary['optimized_monthly_spend']:,.2f}",
        f"- **Total Identified Monthly Savings:** ${summary['total_potential_savings']:,.2f}",
        f"- **Applied Monthly Savings:** ${summary['applied_savings']:,.2f}",
        f"- **FinOps Efficiency Score:** {summary['efficiency_score']}/100",
        f"- **Active Cost Anomalies:** {anomalies_count}",
        "",
        "## Top Cost Optimization Recommendations",
        "| ID | Resource | Provider | Category | Recommended Action | Monthly Savings | Status |",
        "|---|---|---|---|---|---:|---|",
    ]

    if not recommendations_df.empty:
        for _, row in recommendations_df.head(15).iterrows():
            status = "Applied" if int(row["applied"]) == 1 else "Pending"
            lines.append(
                f"| {row['rec_id']} | {row['resource_name']} | {row['provider']} | "
                f"{row['category']} | {row['recommended_config']} | "
                f"${float(row['estimated_monthly_savings']):,.2f} | {status} |"
            )

    return "\n".join(lines) + "\n"
