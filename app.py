"""CloudPulse — Cloud Resource Monitoring & Cost Optimization Platform."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.exporter import build_markdown_report
from src.models import DatabaseManager
from src.optimizer import (
    compute_finops_score,
    detect_cost_anomalies,
    forecast_monthly_spend,
    generate_recommendations,
    simulate_what_if,
)
from src.simulator import collect_local_host_snapshot, generate_cloud_dataset

st.set_page_config(
    page_title="CloudPulse | Cloud Monitoring & FinOps",
    page_icon="☁️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Subtle styling for KPI cards and section spacing
st.markdown(
    """
    <style>
    div[data-testid="stMetric"] {
        background-color: #111827;
        border: 1px solid #1F2937;
        border-radius: 10px;
        padding: 14px 16px;
    }
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

PROVIDER_COLORS = {
    "AWS": "#F59E0B",
    "Azure": "#38BDF8",
    "GCP": "#34D399",
}


@st.cache_resource
def get_db() -> DatabaseManager:
    db = DatabaseManager("data/cloudpulse.db")
    if not db.has_data():
        seed_database(db, days=30, seed=42)
    return db


def seed_database(db: DatabaseManager, days: int = 30, seed: int = 42) -> None:
    resources, metrics = generate_cloud_dataset(days=days, interval_hours=2, seed=seed)
    db.clear_all()
    db.save_resources(resources)
    db.save_metrics(metrics)
    res_df = db.get_resources_df()
    met_df = db.get_metrics_df()
    recs = generate_recommendations(res_df, met_df)
    db.save_recommendations(recs)


def main() -> None:
    db = get_db()

    # ---------------- Sidebar ----------------
    with st.sidebar:
        st.title("☁️ CloudPulse FinOps")
        st.caption("Multi-Cloud Telemetry & Cost Optimization")

        st.divider()
        st.subheader("Filters")
        all_resources = db.get_resources_df()
        all_metrics = db.get_metrics_df()
        all_recs = db.get_recommendations_df()

        providers = sorted(all_resources["provider"].unique().tolist())
        selected_providers = st.multiselect(
            "Cloud Providers", providers, default=providers
        )

        envs = sorted(all_resources["environment"].unique().tolist())
        selected_envs = st.multiselect("Environments", envs, default=envs)

        pricing_models = sorted(all_resources["pricing_model"].unique().tolist())
        selected_pricing = st.multiselect(
            "Pricing Models", pricing_models, default=pricing_models
        )

        st.divider()
        st.subheader("Budget & Sensitivity")
        saved_budget = float(db.get_setting("monthly_budget", "6000"))
        monthly_budget = st.number_input(
            "Monthly Budget Cap ($)",
            min_value=500.0,
            max_value=50000.0,
            value=saved_budget,
            step=250.0,
        )
        if monthly_budget != saved_budget:
            db.set_setting("monthly_budget", str(monthly_budget))

        z_threshold = st.slider(
            "Anomaly Sensitivity (Z-Score)",
            min_value=1.5,
            max_value=3.5,
            value=2.0,
            step=0.25,
        )

        st.divider()
        st.subheader("Telemetry Dataset")
        days_window = st.selectbox("History Window", [14, 30], index=1)
        seed_val = st.number_input("Simulation Seed", min_value=1, max_value=999, value=42)
        if st.button("Regenerate Cloud Data", use_container_width=True):
            seed_database(db, days=int(days_window), seed=int(seed_val))
            st.rerun()

    # Apply global filters
    mask = (
        all_resources["provider"].isin(selected_providers)
        & all_resources["environment"].isin(selected_envs)
        & all_resources["pricing_model"].isin(selected_pricing)
    )
    filtered_res = all_resources[mask].copy()

    if filtered_res.empty:
        st.warning("No cloud resources match the current sidebar filters.")
        return

    res_ids = set(filtered_res["resource_id"].tolist())
    filtered_metrics = all_metrics[all_metrics["resource_id"].isin(res_ids)].copy()
    filtered_recs = all_recs[all_recs["resource_id"].isin(res_ids)].copy()

    summary = compute_finops_score(filtered_res, filtered_recs)
    anomalies = detect_cost_anomalies(
        filtered_metrics, filtered_res, z_threshold=float(z_threshold)
    )

    # Sidebar export after computing filtered summary
    with st.sidebar:
        st.divider()
        report_md = build_markdown_report(summary, filtered_recs, len(anomalies))
        st.download_button(
            "Export FinOps Report (.md)",
            data=report_md,
            file_name="cloudpulse_finops_report.md",
            mime="text/markdown",
            use_container_width=True,
        )
        docx_path = Path(__file__).resolve().parent / "docs" / "CloudPulse_Project_Report.docx"
        if docx_path.exists():
            st.download_button(
                "Download Full Project Report (.docx)",
                data=docx_path.read_bytes(),
                file_name="CloudPulse_Project_Report.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                use_container_width=True,
            )

    # ---------------- Header & KPIs ----------------
    st.title("Cloud Resource Monitoring & Cost Optimization Platform")
    st.caption(
        f"Monitoring **{len(filtered_res)}** resources across "
        f"**{', '.join(selected_providers)}** · Real-time FinOps & Anomaly Intelligence"
    )

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric(
        "Current Monthly Spend",
        f"${summary['total_monthly_spend']:,.2f}",
        delta=f"-${summary['applied_savings']:,.2f} applied"
        if summary["applied_savings"] > 0
        else None,
        delta_color="normal",
    )
    k2.metric(
        "Post-Optimization Spend",
        f"${summary['optimized_monthly_spend']:,.2f}",
        delta=f"{(summary['optimized_monthly_spend'] / max(monthly_budget, 1) * 100):.0f}% of budget",
        delta_color="off",
    )
    k3.metric(
        "Remaining Savings",
        f"${summary['remaining_savings']:,.2f}/mo",
        delta=f"${summary['total_potential_savings'] * 12:,.0f}/yr total potential",
        delta_color="off",
    )
    k4.metric(
        "FinOps Efficiency Score",
        f"{summary['efficiency_score']}/100",
        delta=f"{summary['commitment_coverage_pct']}% RI/Spot coverage",
        delta_color="off",
    )
    k5.metric(
        "Active Cost Anomalies",
        str(len(anomalies)),
        delta="Critical detected"
        if any(a.severity == "Critical" for a in anomalies)
        else "Within normal bounds",
        delta_color="inverse"
        if any(a.severity == "Critical" for a in anomalies)
        else "off",
    )

    # Budget utilization progress bar
    budget_ratio = summary["optimized_monthly_spend"] / max(monthly_budget, 1.0)
    st.progress(
        min(budget_ratio, 1.0),
        text=(
            f"Monthly Budget Utilization: ${summary['optimized_monthly_spend']:,.2f} / "
            f"${monthly_budget:,.2f} ({budget_ratio * 100:.1f}%)"
        ),
    )

    # ---------------- Tabs ----------------
    tab_overview, tab_telemetry, tab_optimizer, tab_anomalies, tab_whatif = st.tabs(
        [
            "📊 Executive Overview",
            "🖥️ Resource Telemetry & Live Host",
            "💡 Cost Optimization Advisor",
            "🚨 Anomaly & Budget Alerts",
            "🎛️ What-If FinOps Simulator",
        ]
    )

    # ==================== TAB 1: OVERVIEW ====================
    with tab_overview:
        c_left, c_right = st.columns([1.1, 1.4])

        with c_left:
            prov_spend = (
                filtered_res.groupby("provider", as_index=False)["monthly_cost"]
                .sum()
                .sort_values("monthly_cost", ascending=False)
            )
            fig_donut = px.pie(
                prov_spend,
                names="provider",
                values="monthly_cost",
                hole=0.55,
                color="provider",
                color_discrete_map=PROVIDER_COLORS,
                title="Monthly Spend by Cloud Provider",
            )
            fig_donut.update_layout(
                margin=dict(t=45, b=15, l=15, r=15),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(fig_donut, use_container_width=True)

        with c_right:
            env_srv = (
                filtered_res.groupby(["environment", "provider"], as_index=False)[
                    "monthly_cost"
                ]
                .sum()
            )
            fig_env = px.bar(
                env_srv,
                x="environment",
                y="monthly_cost",
                color="provider",
                barmode="group",
                color_discrete_map=PROVIDER_COLORS,
                title="Spend by Environment & Provider ($/mo)",
                labels={"monthly_cost": "Monthly Cost ($)", "environment": "Environment"},
            )
            fig_env.update_layout(
                margin=dict(t=45, b=15, l=15, r=15),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(fig_env, use_container_width=True)

        # Spend Trend + 30-Day Forecast
        forecast_df = forecast_monthly_spend(filtered_metrics, horizon_days=30)
        if not forecast_df.empty:
            fig_fc = go.Figure()
            hist = forecast_df.dropna(subset=["actual_cost"])
            fut = forecast_df.dropna(subset=["forecast_cost"])

            fig_fc.add_trace(
                go.Scatter(
                    x=hist["date"],
                    y=hist["actual_cost"],
                    mode="lines+markers",
                    name="Actual Daily Spend",
                    line=dict(color="#38BDF8", width=2.5),
                )
            )
            if not fut.empty:
                fig_fc.add_trace(
                    go.Scatter(
                        x=pd.concat([fut["date"], fut["date"][::-1]]),
                        y=pd.concat([fut["upper_bound"], fut["lower_bound"][::-1]]),
                        fill="toself",
                        fillcolor="rgba(52, 211, 153, 0.15)",
                        line=dict(color="rgba(255,255,255,0)"),
                        hoverinfo="skip",
                        name="90% Forecast Band",
                    )
                )
                fig_fc.add_trace(
                    go.Scatter(
                        x=fut["date"],
                        y=fut["forecast_cost"],
                        mode="lines",
                        name="30-Day Projected Spend",
                        line=dict(color="#34D399", width=2.5, dash="dash"),
                    )
                )

            daily_budget_cap = monthly_budget / 30.0
            fig_fc.add_hline(
                y=daily_budget_cap,
                line_dash="dot",
                line_color="#F87171",
                annotation_text=f"Daily Budget Target (${daily_budget_cap:,.2f}/day)",
            )
            fig_fc.update_layout(
                title="Daily Cloud Spend History & 30-Day Forecast",
                xaxis_title="Date",
                yaxis_title="Daily Spend ($)",
                margin=dict(t=45, b=20, l=20, r=20),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                legend=dict(orientation="h", y=1.08),
            )
            st.plotly_chart(fig_fc, use_container_width=True)

    # ==================== TAB 2: TELEMETRY & LIVE HOST ====================
    with tab_telemetry:
        st.subheader("Cloud Resource Fleet Inventory")
        util_stats = (
            filtered_metrics.groupby("resource_id", as_index=False)
            .agg(
                avg_cpu=("cpu_pct", "mean"),
                p95_cpu=("cpu_pct", lambda s: float(pd.Series(s).quantile(0.95))),
                avg_mem=("memory_pct", "mean"),
            )
        )
        inv_df = filtered_res.merge(util_stats, on="resource_id", how="left").fillna(0.0)
        inv_display = inv_df[
            [
                "name",
                "provider",
                "service",
                "environment",
                "instance_type",
                "pricing_model",
                "status",
                "avg_cpu",
                "p95_cpu",
                "avg_mem",
                "monthly_cost",
            ]
        ].sort_values("monthly_cost", ascending=False)

        st.dataframe(
            inv_display.style.format(
                {
                    "avg_cpu": "{:.1f}%",
                    "p95_cpu": "{:.1f}%",
                    "avg_mem": "{:.1f}%",
                    "monthly_cost": "${:,.2f}",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )

        st.divider()
        st.subheader("Resource Deep-Dive Telemetry")
        res_options = {
            f"{row['name']} ({row['provider']} · {row['service']} · ${row['monthly_cost']:.0f}/mo)": row[
                "resource_id"
            ]
            for _, row in inv_df.sort_values("monthly_cost", ascending=False).iterrows()
        }
        chosen_label = st.selectbox("Select Resource to Inspect", list(res_options.keys()))
        chosen_id = res_options[chosen_label]
        res_ts = filtered_metrics[filtered_metrics["resource_id"] == chosen_id].copy()
        res_ts["timestamp"] = pd.to_datetime(res_ts["timestamp"])

        m1, m2 = st.columns(2)
        with m1:
            fig_cpu = px.line(
                res_ts,
                x="timestamp",
                y=["cpu_pct", "memory_pct"],
                title="CPU & Memory Utilization (%)",
                labels={"value": "Utilization (%)", "timestamp": "Timestamp", "variable": "Metric"},
            )
            fig_cpu.update_layout(
                margin=dict(t=45, b=20, l=20, r=20),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(fig_cpu, use_container_width=True)

        with m2:
            fig_io = px.line(
                res_ts,
                x="timestamp",
                y=["network_mbps", "disk_iops"],
                title="Network Throughput (Mbps) & Disk IOPS",
                labels={"value": "Rate", "timestamp": "Timestamp", "variable": "Metric"},
            )
            fig_io.update_layout(
                margin=dict(t=45, b=20, l=20, r=20),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(fig_io, use_container_width=True)

        st.divider()
        col_hdr, col_btn = st.columns([3, 1])
        with col_hdr:
            st.subheader("Live Local Host Agent Monitor (psutil)")
        with col_btn:
            st.button("Refresh Host Snapshot")

        host = collect_local_host_snapshot()
        if host.get("available"):
            h1, h2, h3, h4 = st.columns(4)
            h1.metric("Host CPU Usage", f"{host['cpu_pct']}%", f"{host['cpu_cores']} logical cores")
            h2.metric(
                "Host Memory",
                f"{host['memory_pct']}%",
                f"{host['memory_used_gb']} / {host['memory_total_gb']} GB",
            )
            h3.metric(
                "Root Disk Usage",
                f"{host['disk_pct']}%",
                f"{host['disk_used_gb']} / {host['disk_total_gb']} GB",
            )
            h4.metric(
                "Network I/O",
                f"{host['net_recv_mb']:,.1f} MB RX",
                f"{host['net_sent_mb']:,.1f} MB TX",
            )

            hc1, hc2 = st.columns([1, 1.3])
            with hc1:
                cores_df = pd.DataFrame(
                    {
                        "Core": [f"Core {i}" for i in range(len(host["cpu_per_core"]))],
                        "Usage (%)": host["cpu_per_core"],
                    }
                )
                fig_cores = px.bar(
                    cores_df,
                    x="Core",
                    y="Usage (%)",
                    title=f"Per-Core CPU Load ({host['timestamp']})",
                    color="Usage (%)",
                    color_continuous_scale="Tealgrn",
                )
                fig_cores.update_layout(
                    margin=dict(t=45, b=15, l=15, r=15),
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                )
                st.plotly_chart(fig_cores, use_container_width=True)

            with hc2:
                st.markdown("**Top Local Processes by Memory / CPU**")
                st.dataframe(
                    pd.DataFrame(host["top_processes"]),
                    use_container_width=True,
                    hide_index=True,
                )
        else:
            st.info(f"Live host telemetry unavailable: {host.get('error')}")

    # ==================== TAB 3: COST OPTIMIZER ====================
    with tab_optimizer:
        st.subheader("Actionable FinOps Recommendations")
        if filtered_recs.empty:
            st.success("No optimization opportunities pending for the current selection.")
        else:
            oc1, oc2 = st.columns([1, 1.6])
            with oc1:
                cat_summary = (
                    filtered_recs.groupby("category", as_index=False)[
                        "estimated_monthly_savings"
                    ]
                    .sum()
                    .sort_values("estimated_monthly_savings", ascending=True)
                )
                fig_cat = px.bar(
                    cat_summary,
                    x="estimated_monthly_savings",
                    y="category",
                    orientation="h",
                    title="Monthly Savings Potential by Category ($)",
                    color="category",
                    labels={
                        "estimated_monthly_savings": "Monthly Savings ($)",
                        "category": "Category",
                    },
                )
                fig_cat.update_layout(
                    showlegend=False,
                    margin=dict(t=45, b=15, l=15, r=15),
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                )
                st.plotly_chart(fig_cat, use_container_width=True)

            with oc2:
                cat_options = ["All"] + sorted(
                    filtered_recs["category"].unique().tolist()
                )
                selected_cat = st.selectbox("Filter by Optimization Category", cat_options)
                recs_view = (
                    filtered_recs
                    if selected_cat == "All"
                    else filtered_recs[filtered_recs["category"] == selected_cat]
                )

                st.markdown(
                    "Toggle **Apply** on recommendations below to simulate implementing them "
                    "and recalculate your live FinOps score & monthly spend:"
                )
                for _, rec in recs_view.iterrows():
                    rec_id = str(rec["rec_id"])
                    is_applied = bool(int(rec["applied"]))
                    with st.container(border=True):
                        r1, r2, r3 = st.columns([2.6, 1.2, 0.8])
                        with r1:
                            badge = "🔴" if rec["priority"] == "High" else "🟡"
                            st.markdown(
                                f"**{badge} {rec['rec_id']} · {rec['resource_name']}** "
                                f"`{rec['provider']}` `{rec['category']}`"
                            )
                            st.caption(
                                f"**{rec['current_config']}** → **{rec['recommended_config']}**  \n"
                                f"{rec['rationale']}"
                            )
                        with r2:
                            st.metric(
                                "Monthly Savings",
                                f"${float(rec['estimated_monthly_savings']):,.2f}",
                                f"{int(rec['confidence_pct'])}% confidence",
                            )
                        with r3:
                            toggled = st.checkbox(
                                "Apply",
                                value=is_applied,
                                key=f"apply_{rec_id}",
                            )
                            if toggled != is_applied:
                                db.set_recommendation_applied(rec_id, toggled)
                                st.rerun()

                csv_bytes = recs_view.to_csv(index=False).encode("utf-8")
                st.download_button(
                    "Download Action Plan (CSV)",
                    data=csv_bytes,
                    file_name="cloudpulse_optimization_plan.csv",
                    mime="text/csv",
                )

    # ==================== TAB 4: ANOMALIES & ALERTS ====================
    with tab_anomalies:
        st.subheader("Daily Spend Anomaly Detection (Median / MAD Z-Score)")
        if not anomalies:
            st.success(
                f"No billing anomalies detected at Z-score >= {z_threshold:.2f}."
            )
        else:
            anom_df = pd.DataFrame([vars(a) for a in anomalies])
            fig_anom = px.scatter(
                anom_df,
                x="date",
                y="actual_cost",
                size="deviation_pct",
                color="severity",
                hover_data=["provider", "service", "expected_cost", "z_score"],
                color_discrete_map={"Critical": "#EF4444", "Warning": "#F59E0B"},
                title="Detected Cost Spikes Over Time",
                labels={"actual_cost": "Actual Daily Cost ($)", "date": "Date"},
            )
            fig_anom.update_layout(
                margin=dict(t=45, b=20, l=20, r=20),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(fig_anom, use_container_width=True)

            st.dataframe(
                anom_df[
                    [
                        "date",
                        "severity",
                        "provider",
                        "service",
                        "expected_cost",
                        "actual_cost",
                        "deviation_pct",
                        "z_score",
                        "description",
                    ]
                ].style.format(
                    {
                        "expected_cost": "${:,.2f}",
                        "actual_cost": "${:,.2f}",
                        "deviation_pct": "+{:.1f}%",
                        "z_score": "{:.2f}",
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )

    # ==================== TAB 5: WHAT-IF SIMULATOR ====================
    with tab_whatif:
        st.subheader("Interactive FinOps What-If Cost Modeler")
        st.caption(
            "Model how organic traffic growth and FinOps automation levers impact your "
            "annual cloud run-rate."
        )

        dev_share = (
            float(
                filtered_res.loc[
                    filtered_res["environment"].isin(["dev", "staging"]), "monthly_cost"
                ].sum()
            )
            / max(summary["total_monthly_spend"], 1.0)
            * 100.0
        )

        s1, s2 = st.columns(2)
        with s1:
            growth_pct = st.slider("Projected Traffic Growth (%)", -10, 60, 15, step=5)
            dev_offhours_pct = st.slider(
                "Dev/Staging Off-Hours Auto-Shutdown Coverage (%)", 0, 100, 75, step=5
            )
        with s2:
            ri_shift_pct = st.slider(
                "Prod Compute Shifted to 1-Yr Savings Plans (%)", 0, 90, 50, step=5
            )
            spot_shift_pct = st.slider(
                "Batch/Stateless Workloads Shifted to Spot (%)", 0, 50, 20, step=5
            )

        sim = simulate_what_if(
            current_monthly_spend=summary["total_monthly_spend"],
            dev_share_pct=dev_share,
            dev_offhours_pct=float(dev_offhours_pct),
            reserved_shift_pct=float(ri_shift_pct),
            spot_shift_pct=float(spot_shift_pct),
            traffic_growth_pct=float(growth_pct),
        )

        w1, w2, w3, w4 = st.columns(4)
        w1.metric("Unoptimized Run-Rate", f"${sim['baseline_grown_monthly']:,.2f}/mo")
        w2.metric("Optimized Run-Rate", f"${sim['projected_monthly']:,.2f}/mo")
        w3.metric("Monthly Savings", f"${sim['monthly_savings']:,.2f}/mo")
        w4.metric("Annualized Savings", f"${sim['annual_savings']:,.2f}/yr")

        lever_df = pd.DataFrame(
            {
                "FinOps Lever": [
                    "Dev/Staging Off-Hours Scheduling",
                    "Savings Plans / Reserved Instances",
                    "Spot / Preemptible Adoption",
                ],
                "Monthly Savings ($)": [
                    sim["dev_scheduling_savings"],
                    sim["reserved_savings"],
                    sim["spot_savings"],
                ],
            }
        )
        fig_whatif = px.bar(
            lever_df,
            x="FinOps Lever",
            y="Monthly Savings ($)",
            color="FinOps Lever",
            title="Monthly Cost Reduction by FinOps Lever",
        )
        fig_whatif.update_layout(
            showlegend=False,
            margin=dict(t=45, b=20, l=20, r=20),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
        )
        st.plotly_chart(fig_whatif, use_container_width=True)


if __name__ == "__main__":
    main()
