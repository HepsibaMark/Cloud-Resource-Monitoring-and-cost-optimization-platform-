# ☁️ CloudPulse — Cloud Resource Monitoring & Cost Optimization Platform

[![CI](https://github.com/HepsibaMark/Cloud-Resource-Monitoring-and-cost-optimization-platform-/actions/workflows/ci.yml/badge.svg)](https://github.com/HepsibaMark/Cloud-Resource-Monitoring-and-cost-optimization-platform-/actions/workflows/ci.yml)

CloudPulse is an interactive **Multi-Cloud FinOps & Resource Monitoring Platform** built with **Python, Streamlit, Plotly, SQLite, and `psutil`**. It combines realistic multi-cloud telemetry simulation (AWS, Azure, GCP) with live local-host monitoring, automated cost-optimization recommendations, statistical spend anomaly detection, 30-day spend forecasting, and an interactive What-If FinOps simulator.

---

## ✨ Key Features

- **📊 Executive FinOps Overview**
  - Real-time KPIs: Current Monthly Spend, Post-Optimization Spend, Remaining Savings, FinOps Efficiency Score (0–100), and Active Anomalies.
  - Cloud provider & environment spend breakdowns (`AWS`, `Azure`, `GCP` across `prod`, `staging`, `dev`).
  - Daily spend trend + **30-day cost forecast** with 90% confidence intervals and budget cap tracking.
- **🖥️ Resource Telemetry & Live Local Host Monitor**
  - Fleet inventory explorer with P95 CPU/Memory utilization and pricing model (`on-demand`, `reserved`, `spot`).
  - Per-resource time-series charts for CPU %, Memory %, Network Mbps, and Disk IOPS.
  - **Live Host Agent (`psutil`)**: Real-time local CPU, per-core utilization, RAM, disk, network I/O, and top running processes.
- **💡 Cost Optimization Advisor**
  - **Idle & Zombie Resource Detection**: Flags unattached disks, idle load balancers, and zero-traffic instances.
  - **Rightsizing Engine**: Identifies over-provisioned compute/DB tiers using P95 CPU & memory headroom.
  - **Commitment / Savings Plan Advisor**: Recommends 1-Year Compute Savings Plans / RIs for steady-state production workloads.
  - **Storage Lifecycle Tiering**: Highlights hot object storage eligible for infrequent/archive policies.
  - Interactive **Apply Optimization** toggles persisted in SQLite that recalculate live spend & efficiency score.
- **🚨 Anomaly & Budget Alerts**
  - Robust **Median / MAD Z-Score** anomaly detector catching unexpected daily service-level cost spikes (`Critical` / `Warning`).
- **🎛️ Interactive What-If FinOps Simulator**
  - Model annual cost impact of traffic growth, dev/staging off-hours auto-shutdown, Savings Plans coverage, and Spot adoption.
- **📄 Executive Export**
  - One-click export of a **Markdown FinOps Report** and **CSV Optimization Action Plan**.

---

## 🏗️ Architecture

```mermaid
flowchart LR
    Sim["Multi-Cloud Telemetry Simulator<br/>(AWS / Azure / GCP)"] --> DB[("SQLite Store<br/>data/cloudpulse.db")]
    Host["Live Host Collector<br/>(psutil)"] --> UI["Streamlit + Plotly<br/>Dashboard (app.py)"]
    DB --> Opt["FinOps Engine<br/>(Rightsizing, Anomalies, Forecast)"]
    Opt --> DB
    Opt --> UI
    UI --> Exp["Report Exporter<br/>(Markdown & CSV)"]
```

---

## 📁 Project Structure

```text
cloud-cost-monitor/
├── .streamlit/
│   └── config.toml          # Dark FinOps dashboard theme
├── src/
│   ├── __init__.py
│   ├── models.py            # Dataclasses & SQLite DatabaseManager
│   ├── simulator.py         # Multi-cloud dataset generator & psutil host collector
│   ├── optimizer.py         # FinOps recommendations, anomaly detection & forecasting
│   └── exporter.py          # Markdown report generator
├── tests/
│   └── test_platform.py     # Unit tests (pytest)
├── app.py                   # Streamlit dashboard application
├── requirements.txt
└── README.md
```

---

## 🚀 Quick Start

### 1. Create & Activate a Virtual Environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 2. Install Dependencies

```powershell
pip install -r requirements.txt
```

### 3. Run the Platform

```powershell
streamlit run app.py
```

The dashboard will open in your browser at `http://localhost:8501`.

### 4. Run Automated Tests

```powershell
pytest -v
```

---

## 👥 Team Members

| Name | Roll Number |
|---|---|
| Hepsiba Selvi M | 2024510021 |
| Sowmiya A | 2024510031 |
| Niranjana R | 2024510047 |
| Mahalakshmi S | 2024510012 |
| Raychel jaisha D | 2024510056 |

See [PROJECT_REPORT.md](./PROJECT_REPORT.md) for the full project report.
