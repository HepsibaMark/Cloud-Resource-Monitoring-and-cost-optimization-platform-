# Cloud Resource Monitoring and Cost Optimization Platform (CloudPulse) — Project Report

---

## 1. Team Members (Name & Roll Number)

| S.No | Team Member Name | Roll Number |
|---|---|---|
| 1 | Hepsiba Selvi M | 2024510021 |
| 2 | Sowmiya A | 2024510031 |
| 3 | Niranjana R | 2024510047 |
| 4 | Mahalakshmi S | 2024510012 |
| 5 | Raychel jaisha D | 2024510056 |

---

## 2. Submitting Member Details

- **Team:** Team 11
- **Institution:** Madras Institute of Technology, Anna University
- **Name:** Hepsiba Selvi M
- **Roll Number:** 2024510021
- **Downloadable Word Report:** [CloudPulse_Project_Report.docx](./docs/CloudPulse_Project_Report.docx)

---

## 3. GitHub Link for the Project

- **Repository URL:** https://github.com/HepsibaMark/Cloud-Resource-Monitoring-and-cost-optimization-platform-

---

## 4. Aim

To design and develop **CloudPulse**, an interactive multi-cloud resource monitoring and FinOps cost optimization platform that aggregates compute, database, and storage telemetry across cloud environments (AWS, Azure, GCP) alongside live local host metrics, automatically identifies underutilized and idle resources, detects billing anomalies using statistical scoring, forecasts monthly cloud expenditure, and enables interactive what-if cost simulation.

---

## 5. Tools & Technologies Used

| Category | Tools / Libraries | Purpose |
|---|---|---|
| **Programming Language** | Python 3.14 | Core backend logic, telemetry simulation, and FinOps engine |
| **Web Dashboard** | Streamlit (`>=1.38.0`) | Interactive multi-tab FinOps web UI and sidebar controls |
| **Data Visualization** | Plotly (`>=5.22.0`) | Interactive donut charts, time-series line plots, forecast bands, and scatter plots |
| **Data Processing** | Pandas (`>=2.2.0`), NumPy (`>=2.0.0`) | Time-series aggregation, percentile analysis, MAD/Z-score math, and regression |
| **Database** | SQLite (`sqlite3`) | Persistent storage for resource inventory, metrics, recommendations, and budgets |
| **Live Host Monitoring** | `psutil` (`>=6.0.0`) | Real-time local CPU, per-core load, memory, disk, network I/O, and process telemetry |
| **Testing & CI/CD** | Pytest (`>=8.3.0`), GitHub Actions | Automated unit & UI integration testing on every push/PR |
| **Version Control** | Git & GitHub | Source code management and collaborative repository hosting |

---

## 6. Modules

The platform is organized into five cohesive modules:

1. **Data Persistence & Schema Module (`src/models.py`)**
   - Defines typed data models (`CloudResource`, `MetricPoint`, `OptimizationRecommendation`, `CostAnomaly`).
   - Implements `DatabaseManager` over SQLite (`data/cloudpulse.db`) to store cloud inventory, 7,200+ time-series telemetry records, optimization status toggles, and budget settings.

2. **Multi-Cloud Telemetry Simulator & Live Host Collector (`src/simulator.py`)**
   - `generate_cloud_dataset()` generates a 20-resource multi-cloud fleet spanning **AWS** (EC2, RDS, EKS, EBS, S3, ElastiCache), **Azure** (Virtual Machines, Azure SQL, AKS, Managed Disks, Blob Storage), and **GCP** (Compute Engine, GKE, Cloud SQL, BigQuery, Cloud Load Balancing, Cloud Storage) across `prod`, `staging`, and `dev` environments with diurnal patterns and realistic billing spikes.
   - `collect_local_host_snapshot()` uses `psutil` to capture live CPU, per-core load, RAM, disk, network RX/TX, and top running processes from the host machine.

3. **FinOps Cost Optimization, Anomaly & Forecast Engine (`src/optimizer.py`)**
   - **Optimization Advisor (`generate_recommendations`)**: Evaluates P95 CPU/memory and status to flag **Idle/Unattached Resources**, **Over-Provisioned Compute/DB Rightsizing**, **1-Year Savings Plans / Reserved Instances**, and **Object Storage Lifecycle Tiering**.
   - **Anomaly Detector (`detect_cost_anomalies`)**: Uses robust Median / MAD Z-score analysis on daily service costs to flag `Critical` and `Warning` spend spikes.
   - **Spend Forecaster (`forecast_monthly_spend`)**: Projects 30-day cloud spend with 90% confidence intervals against a daily budget target.
   - **Efficiency & What-If Engine (`compute_finops_score`, `simulate_what_if`)**: Calculates a 0–100 FinOps Efficiency Score and models annual savings under traffic growth, dev/staging off-hours scheduling, Savings Plans, and Spot adoption.

4. **Interactive Dashboard & Report Exporter (`app.py`, `src/exporter.py`)**
   - Provides 5 interactive tabs: **Executive Overview**, **Resource Telemetry & Live Host**, **Cost Optimization Advisor**, **Anomaly & Budget Alerts**, and **What-If FinOps Simulator**.
   - Exports downloadable **Markdown Executive Reports** (`build_markdown_report`) and **CSV Optimization Action Plans**.

5. **Automated Testing & CI Module (`tests/test_platform.py`, `.github/workflows/ci.yml`)**
   - Runs automated tests covering database persistence, recommendation generation, FinOps score recalculation, anomaly detection, 30-day forecasting, what-if simulation, report export, live host collection, and Streamlit `AppTest` rendering.

---

## 7. Output Screenshots & Observed Results

### 7.1 Verified FinOps Engine & Automated Test Output

Running the live engine on the 30-day multi-cloud dataset (20 resources, 7,200 metric observations) and executing `pytest -v` produces:

```text
RESOURCES: 20 | METRICS: 7200
Current Monthly Spend:        $6,823.13
Total Potential Savings:      $3,233.68 / month (17 recommendations)
Baseline Efficiency Score:    61 / 100 (11.4% RI/Spot coverage)

Top 3 Cost Optimization Recommendations:
  1. REC-005 | dev-sandbox-gpu-01    | Idle Resource | $752.05/mo savings
  2. REC-014 | dev-feature-gke-pool  | Rightsizing   | $367.64/mo savings
  3. REC-002 | prod-etl-worker-02    | Rightsizing   | $291.53/mo savings

Critical Cost Anomalies Detected:
  - 2026-11-30 | AWS EC2   | $112.40/day vs $55.68 baseline (Critical)
  - 2026-11-27 | Azure SQL | $49.83/day  vs $21.21 baseline (Critical)

What-If Simulation (15% Growth, 75% Dev Off-Hours, 50% RI, 20% Spot):
  - Unoptimized Run-Rate: $7,846.60/mo
  - Optimized Run-Rate:   $4,611.40/mo ($3,235.20/mo | $38,822.44 annualized savings)
```

```text
$ pytest -v
tests/test_platform.py::test_dataset_generation_and_persistence PASSED   [ 20%]
tests/test_platform.py::test_recommendations_and_finops_score PASSED     [ 40%]
tests/test_platform.py::test_anomaly_detection_and_forecasting PASSED    [ 60%]
tests/test_platform.py::test_what_if_and_exporter_and_host_snapshot PASSED [ 80%]
tests/test_platform.py::test_streamlit_app_renders PASSED                [100%]
============================= 5 passed in 11.41s ==============================
```

### 7.2 Dashboard UI Screenshots (`http://localhost:8501`)

1. **Executive Overview — KPIs & Spend Breakdown**
   ![Executive Overview KPIs](./docs/screenshots/01_executive_overview_kpis.png)

2. **Executive Overview — 30-Day Spend Forecast**
   ![Executive Overview Forecast](./docs/screenshots/02_executive_overview_forecast.png)

3. **Resource Telemetry & Live Host — Fleet Inventory**
   ![Resource Telemetry Fleet Inventory](./docs/screenshots/03_resource_telemetry_inventory.png)

4. **Cost Optimization Advisor**
   ![Cost Optimization Advisor](./docs/screenshots/04_cost_optimization_advisor.png)

5. **Anomaly & Budget Alerts**
   ![Anomaly and Budget Alerts](./docs/screenshots/05_anomaly_budget_alerts.png)

6. **What-If FinOps Simulator**
   ![What-If FinOps Simulator](./docs/screenshots/06_what_if_simulator.png)

---

## 8. Conclusion

CloudPulse successfully demonstrates an end-to-end **Cloud Resource Monitoring and Cost Optimization (FinOps)** solution. By unifying multi-cloud telemetry simulation, live host monitoring via `psutil`, automated rightsizing and idle-resource detection, robust statistical anomaly detection, and 30-day spend forecasting inside a responsive Streamlit dashboard, the platform identifies **`$3,233.68`/month (~47.4%)** in actionable savings on the baseline **`$6,823.13`/month** cloud footprint. All core modules and UI rendering paths are verified through automated `pytest` tests and continuous integration on GitHub.
