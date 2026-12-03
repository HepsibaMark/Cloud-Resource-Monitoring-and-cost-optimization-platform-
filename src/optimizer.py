"""FinOps cost optimization, anomaly detection, forecasting, and what-if engine."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import numpy as np
import pandas as pd

from src.models import CostAnomaly, OptimizationRecommendation

# Mapping from over-provisioned instance types to recommended right-sized tiers.
_DOWNSIZE_MAP: dict[str, tuple[str, float]] = {
    "m5.4xlarge": ("m5.xlarge", 0.52),
    "m5.2xlarge": ("m5.large", 0.50),
    "g5.2xlarge": ("g5.xlarge (or auto-stop)", 0.55),
    "Standard_D8s_v5": ("Standard_D2s_v5", 0.68),
    "n2-standard-16": ("n2-standard-4", 0.65),
    "n2-standard-8": ("n2-standard-4", 0.48),
    "db.r6g.2xlarge": ("db.r6g.large", 0.50),
    "GP_Gen5_8": ("GP_Gen5_4", 0.48),
}


def generate_recommendations(
    resources_df: pd.DataFrame, metrics_df: pd.DataFrame
) -> list[OptimizationRecommendation]:
    """Analyze inventory and utilization metrics to produce FinOps recommendations."""
    if resources_df.empty:
        return []

    if metrics_df.empty:
        stats = pd.DataFrame(
            columns=["resource_id", "avg_cpu", "p95_cpu", "avg_mem", "p95_mem"]
        )
    else:
        stats = (
            metrics_df.groupby("resource_id", as_index=False)
            .agg(
                avg_cpu=("cpu_pct", "mean"),
                p95_cpu=("cpu_pct", lambda s: float(np.percentile(s, 95))),
                avg_mem=("memory_pct", "mean"),
                p95_mem=("memory_pct", lambda s: float(np.percentile(s, 95))),
            )
        )

    merged = resources_df.merge(stats, on="resource_id", how="left").fillna(0.0)
    recommendations: list[OptimizationRecommendation] = []
    counter = 1

    for _, row in merged.iterrows():
        rid = str(row["resource_id"])
        name = str(row["name"])
        provider = str(row["provider"])
        env = str(row["environment"])
        service = str(row["service"])
        inst = str(row["instance_type"])
        vcpu = int(row["vcpu"])
        storage_gb = int(row["storage_gb"])
        cost = float(row["monthly_cost"])
        pricing = str(row["pricing_model"])
        status = str(row["status"])
        avg_cpu = float(row["avg_cpu"])
        p95_cpu = float(row["p95_cpu"])
        p95_mem = float(row["p95_mem"])

        # 1. Unattached / Idle Zombie Resources
        if status in {"unattached", "idle"} or (
            vcpu > 0 and avg_cpu < 5.0 and p95_cpu < 15.0 and env != "prod"
        ):
            savings = round(cost if status in {"unattached", "idle"} else cost * 0.85, 2)
            action = (
                "Snapshot & Delete Resource"
                if status == "unattached"
                else "Decommission or Enable Auto-Shutdown"
            )
            reason = (
                f"Resource status is '{status}' with {avg_cpu:.1f}% average CPU "
                f"(P95: {p95_cpu:.1f}%) over the observation window."
            )
            recommendations.append(
                OptimizationRecommendation(
                    rec_id=f"REC-{counter:03d}",
                    resource_id=rid,
                    resource_name=name,
                    provider=provider,
                    environment=env,
                    category="Idle Resource",
                    priority="High" if savings >= 100 else "Medium",
                    current_config=f"{inst} ({status})",
                    recommended_config=action,
                    current_monthly_cost=cost,
                    estimated_monthly_savings=savings,
                    confidence_pct=96,
                    rationale=reason,
                )
            )
            counter += 1
            continue

        # 2. Over-provisioned Compute / Database Rightsizing
        if vcpu >= 4 and status == "running" and p95_cpu < 35.0 and p95_mem < 45.0:
            target_inst, reduction_ratio = _DOWNSIZE_MAP.get(
                inst, (f"{vcpu // 2} vCPU tier", 0.45)
            )
            savings = round(cost * reduction_ratio, 2)
            recommendations.append(
                OptimizationRecommendation(
                    rec_id=f"REC-{counter:03d}",
                    resource_id=rid,
                    resource_name=name,
                    provider=provider,
                    environment=env,
                    category="Rightsizing",
                    priority="High" if savings >= 150 else "Medium",
                    current_config=f"{inst} ({vcpu} vCPU)",
                    recommended_config=target_inst,
                    current_monthly_cost=cost,
                    estimated_monthly_savings=savings,
                    confidence_pct=91,
                    rationale=(
                        f"P95 CPU is {p95_cpu:.1f}% and P95 Memory is {p95_mem:.1f}%, "
                        "leaving >55% headroom unused."
                    ),
                )
            )
            counter += 1

        # 3. Commitment / Savings Plan Advisor for steady-state prod workloads
        if (
            pricing == "on-demand"
            and env == "prod"
            and status == "running"
            and vcpu >= 2
            and p95_cpu >= 35.0
        ):
            discount = 0.28 if service in {"RDS", "Azure SQL", "Cloud SQL"} else 0.32
            savings = round(cost * discount, 2)
            recommendations.append(
                OptimizationRecommendation(
                    rec_id=f"REC-{counter:03d}",
                    resource_id=rid,
                    resource_name=name,
                    provider=provider,
                    environment=env,
                    category="Commitment",
                    priority="High" if savings >= 120 else "Medium",
                    current_config=f"{inst} (On-Demand)",
                    recommended_config="1-Yr Compute Savings Plan / RI",
                    current_monthly_cost=cost,
                    estimated_monthly_savings=savings,
                    confidence_pct=88,
                    rationale=(
                        f"Steady 24/7 production workload (avg CPU {avg_cpu:.1f}%) "
                        f"running on On-Demand pricing."
                    ),
                )
            )
            counter += 1

        # 4. Object Storage Lifecycle Tiering
        if service in {"S3", "Blob Storage", "Cloud Storage"} and storage_gb >= 5000:
            savings = round(cost * 0.38, 2)
            recommendations.append(
                OptimizationRecommendation(
                    rec_id=f"REC-{counter:03d}",
                    resource_id=rid,
                    resource_name=name,
                    provider=provider,
                    environment=env,
                    category="Storage Tiering",
                    priority="Medium" if savings >= 100 else "Low",
                    current_config=f"{inst} ({storage_gb:,} GB)",
                    recommended_config="Intelligent-Tiering / Cold Archive (30d+)",
                    current_monthly_cost=cost,
                    estimated_monthly_savings=savings,
                    confidence_pct=84,
                    rationale=(
                        f"{storage_gb / 1024:.1f} TB stored in hot/standard tier; "
                        "lifecycle rules to Infrequent/Cold cut storage spend ~38%."
                    ),
                )
            )
            counter += 1

    recommendations.sort(key=lambda r: r.estimated_monthly_savings, reverse=True)
    return recommendations


def detect_cost_anomalies(
    metrics_df: pd.DataFrame, resources_df: pd.DataFrame, z_threshold: float = 2.0
) -> list[CostAnomaly]:
    """Detect daily service-level cost anomalies using robust median/MAD scoring."""
    if metrics_df.empty or resources_df.empty:
        return []

    df = metrics_df.merge(
        resources_df[["resource_id", "provider", "service"]],
        on="resource_id",
        how="left",
    )
    df["date"] = pd.to_datetime(df["timestamp"]).dt.strftime("%Y-%m-%d")

    daily = (
        df.groupby(["date", "provider", "service"], as_index=False)["hourly_cost"]
        .sum()
        .rename(columns={"hourly_cost": "actual_cost"})
    )

    anomalies: list[CostAnomaly] = []
    for (provider, service), group in daily.groupby(["provider", "service"]):
        if len(group) < 5:
            continue
        costs = group["actual_cost"].to_numpy(dtype=float)
        median = float(np.median(costs))
        mad = float(np.median(np.abs(costs - median)))
        # Fall back to std if MAD is near zero (flat baseline with a few spikes)
        scale = 1.4826 * mad if mad > 1e-6 else float(np.std(costs))
        if scale < 0.25:
            scale = max(median * 0.08, 0.25)

        for _, row in group.iterrows():
            actual = float(row["actual_cost"])
            z_score = (actual - median) / scale
            if z_score >= z_threshold and actual > median * 1.25:
                deviation_pct = ((actual - median) / max(median, 0.01)) * 100.0
                severity = (
                    "Critical"
                    if (z_score >= 3.5 or deviation_pct >= 100.0)
                    else "Warning"
                )
                anomalies.append(
                    CostAnomaly(
                        date=str(row["date"]),
                        provider=str(provider),
                        service=str(service),
                        actual_cost=round(actual, 2),
                        expected_cost=round(median, 2),
                        deviation_pct=round(deviation_pct, 1),
                        z_score=round(float(z_score), 2),
                        severity=severity,
                        description=(
                            f"{provider} {service} spend reached ${actual:.2f}/day vs "
                            f"${median:.2f} baseline (+{deviation_pct:.0f}%)."
                        ),
                    )
                )

    anomalies.sort(key=lambda a: (a.date, a.z_score), reverse=True)
    return anomalies


def forecast_monthly_spend(
    metrics_df: pd.DataFrame, horizon_days: int = 30
) -> pd.DataFrame:
    """Aggregate daily spend and forecast future spend with 90% confidence band."""
    if metrics_df.empty:
        return pd.DataFrame(
            columns=["date", "actual_cost", "forecast_cost", "lower_bound", "upper_bound"]
        )

    df = metrics_df.copy()
    df["date"] = pd.to_datetime(df["timestamp"]).dt.normalize()
    daily = (
        df.groupby("date", as_index=False)["hourly_cost"]
        .sum()
        .rename(columns={"hourly_cost": "actual_cost"})
        .sort_values("date")
    )

    n = len(daily)
    x = np.arange(n, dtype=float)
    y = daily["actual_cost"].to_numpy(dtype=float)

    if n >= 3:
        # Robust baseline slope damped to avoid runaway extrapolation from single spikes
        slope, intercept = np.polyfit(x, np.clip(y, 0, np.percentile(y, 92)), 1)
        residuals = y - (slope * x + intercept)
        sigma = float(np.std(residuals))
    else:
        slope, intercept, sigma = 0.0, float(np.mean(y)), 0.0

    daily["forecast_cost"] = np.nan
    daily["lower_bound"] = np.nan
    daily["upper_bound"] = np.nan

    last_date = daily["date"].iloc[-1]
    future_rows: list[dict[str, Any]] = []
    for step in range(1, horizon_days + 1):
        fut_date = last_date + timedelta(days=step)
        pred = max(0.0, slope * (n - 1 + step) + intercept)
        margin = 1.645 * sigma * np.sqrt(1.0 + step / max(n, 1))
        future_rows.append(
            {
                "date": fut_date,
                "actual_cost": np.nan,
                "forecast_cost": round(pred, 2),
                "lower_bound": round(max(0.0, pred - margin), 2),
                "upper_bound": round(pred + margin, 2),
            }
        )

    return pd.concat([daily, pd.DataFrame(future_rows)], ignore_index=True)


def compute_finops_score(
    resources_df: pd.DataFrame, recommendations_df: pd.DataFrame
) -> dict[str, Any]:
    """Compute overall FinOps efficiency metrics and savings summary."""
    total_spend = float(resources_df["monthly_cost"].sum()) if not resources_df.empty else 0.0

    if recommendations_df.empty:
        total_potential = 0.0
        applied_savings = 0.0
        remaining_savings = 0.0
    else:
        total_potential = float(recommendations_df["estimated_monthly_savings"].sum())
        applied_mask = recommendations_df["applied"] == 1
        applied_savings = float(
            recommendations_df.loc[applied_mask, "estimated_monthly_savings"].sum()
        )
        remaining_savings = max(0.0, total_potential - applied_savings)

    optimized_spend = max(0.0, total_spend - applied_savings)

    if total_spend > 0:
        waste_ratio = remaining_savings / total_spend
        committed_spend = float(
            resources_df.loc[
                resources_df["pricing_model"].isin(["reserved", "spot"]),
                "monthly_cost",
            ].sum()
        )
        commitment_ratio = committed_spend / total_spend
    else:
        waste_ratio = 0.0
        commitment_ratio = 0.0

    # Score penalizes unaddressed waste and rewards reserved/spot coverage
    raw_score = 100.0 - (waste_ratio * 85.0) + (commitment_ratio * 15.0)
    efficiency_score = int(round(float(np.clip(raw_score, 10.0, 99.0))))

    return {
        "total_monthly_spend": round(total_spend, 2),
        "optimized_monthly_spend": round(optimized_spend, 2),
        "total_potential_savings": round(total_potential, 2),
        "applied_savings": round(applied_savings, 2),
        "remaining_savings": round(remaining_savings, 2),
        "commitment_coverage_pct": round(commitment_ratio * 100.0, 1),
        "efficiency_score": efficiency_score,
    }


def simulate_what_if(
    current_monthly_spend: float,
    dev_share_pct: float,
    dev_offhours_pct: float,
    reserved_shift_pct: float,
    spot_shift_pct: float,
    traffic_growth_pct: float,
) -> dict[str, float]:
    """Model future monthly and annual spend under FinOps optimization levers."""
    grown_spend = current_monthly_spend * (1.0 + traffic_growth_pct / 100.0)
    dev_spend = grown_spend * (dev_share_pct / 100.0)
    non_dev_spend = grown_spend - dev_spend

    # Off-hours scheduling applies to dev/staging share
    dev_saved = dev_spend * (dev_offhours_pct / 100.0) * 0.65
    # Reserved Savings Plan gives ~32% discount on shifted non-dev spend
    reserved_saved = non_dev_spend * (reserved_shift_pct / 100.0) * 0.32
    # Spot/preemptible gives ~60% discount on eligible flexible workloads
    spot_saved = grown_spend * (spot_shift_pct / 100.0) * 0.60

    projected_monthly = max(0.0, grown_spend - dev_saved - reserved_saved - spot_saved)
    monthly_savings = max(0.0, grown_spend - projected_monthly)

    return {
        "baseline_grown_monthly": round(grown_spend, 2),
        "projected_monthly": round(projected_monthly, 2),
        "monthly_savings": round(monthly_savings, 2),
        "annual_savings": round(monthly_savings * 12.0, 2),
        "dev_scheduling_savings": round(dev_saved, 2),
        "reserved_savings": round(reserved_saved, 2),
        "spot_savings": round(spot_saved, 2),
    }
