"""Unit tests for CloudPulse simulator, database persistence, and FinOps optimizer."""

from __future__ import annotations

from pathlib import Path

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


def test_dataset_generation_and_persistence(tmp_path: Path) -> None:
    db_file = tmp_path / "test_cloudpulse.db"
    db = DatabaseManager(db_file)

    assert not db.has_data()
    resources, metrics = generate_cloud_dataset(days=10, interval_hours=4, seed=7)
    assert len(resources) >= 15
    assert len(metrics) == len(resources) * ((10 * 24) // 4)

    db.save_resources(resources)
    db.save_metrics(metrics)
    assert db.has_data()

    res_df = db.get_resources_df()
    met_df = db.get_metrics_df()
    assert len(res_df) == len(resources)
    assert len(met_df) == len(metrics)


def test_recommendations_and_finops_score(tmp_path: Path) -> None:
    db = DatabaseManager(tmp_path / "opt.db")
    resources, metrics = generate_cloud_dataset(days=14, interval_hours=4, seed=42)
    db.save_resources(resources)
    db.save_metrics(metrics)

    res_df = db.get_resources_df()
    met_df = db.get_metrics_df()
    recs = generate_recommendations(res_df, met_df)
    assert len(recs) >= 6
    categories = {r.category for r in recs}
    assert {"Idle Resource", "Rightsizing", "Commitment", "Storage Tiering"}.issubset(
        categories
    )

    db.save_recommendations(recs)
    recs_df = db.get_recommendations_df()

    before = compute_finops_score(res_df, recs_df)
    assert before["total_potential_savings"] > 0
    assert before["applied_savings"] == 0.0
    assert 10 <= before["efficiency_score"] <= 99

    top_rec_id = str(recs_df.iloc[0]["rec_id"])
    db.set_recommendation_applied(top_rec_id, True)
    recs_after_df = db.get_recommendations_df()
    after = compute_finops_score(res_df, recs_after_df)

    assert after["applied_savings"] > 0.0
    assert after["optimized_monthly_spend"] < before["optimized_monthly_spend"]
    assert after["efficiency_score"] >= before["efficiency_score"]


def test_anomaly_detection_and_forecasting(tmp_path: Path) -> None:
    db = DatabaseManager(tmp_path / "anom.db")
    resources, metrics = generate_cloud_dataset(days=20, interval_hours=2, seed=42)
    db.save_resources(resources)
    db.save_metrics(metrics)

    res_df = db.get_resources_df()
    met_df = db.get_metrics_df()

    anomalies = detect_cost_anomalies(met_df, res_df, z_threshold=2.0)
    assert len(anomalies) >= 1
    assert any(a.severity == "Critical" for a in anomalies)

    forecast_df = forecast_monthly_spend(met_df, horizon_days=15)
    assert len(forecast_df) >= 20 + 15
    future_rows = forecast_df.dropna(subset=["forecast_cost"])
    assert len(future_rows) == 15
    assert (future_rows["upper_bound"] >= future_rows["forecast_cost"]).all()


def test_what_if_and_exporter_and_host_snapshot(tmp_path: Path) -> None:
    sim = simulate_what_if(
        current_monthly_spend=5000.0,
        dev_share_pct=30.0,
        dev_offhours_pct=80.0,
        reserved_shift_pct=50.0,
        spot_shift_pct=20.0,
        traffic_growth_pct=10.0,
    )
    assert sim["baseline_grown_monthly"] == 5500.0
    assert sim["projected_monthly"] < sim["baseline_grown_monthly"]
    assert sim["annual_savings"] == round(sim["monthly_savings"] * 12.0, 2)

    db = DatabaseManager(tmp_path / "exp.db")
    resources, metrics = generate_cloud_dataset(days=7, interval_hours=4, seed=1)
    db.save_resources(resources)
    db.save_metrics(metrics)
    res_df = db.get_resources_df()
    recs = generate_recommendations(res_df, db.get_metrics_df())
    db.save_recommendations(recs)
    recs_df = db.get_recommendations_df()
    summary = compute_finops_score(res_df, recs_df)

    md = build_markdown_report(summary, recs_df, anomalies_count=2)
    assert "# CloudPulse FinOps Optimization Report" in md
    assert "Top Cost Optimization Recommendations" in md

    host = collect_local_host_snapshot()
    assert host["available"] is True
    assert host["cpu_cores"] >= 1


def test_streamlit_app_renders(tmp_path: Path, monkeypatch) -> None:
    from streamlit.testing.v1 import AppTest

    monkeypatch.chdir(tmp_path)
    app_path = Path(__file__).resolve().parent.parent / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=20)
    at.run()

    assert not at.exception
    assert len(at.metric) >= 5
    assert "Cloud Resource Monitoring" in at.title[0].value

