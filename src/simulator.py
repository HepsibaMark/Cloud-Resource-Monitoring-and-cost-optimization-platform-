"""Multi-cloud telemetry simulator and live local host collector."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np

from src.models import CloudResource, MetricPoint


@dataclass(frozen=True)
class _WorkloadProfile:
    """Internal telemetry behavior profile for synthetic resource generation."""

    base_cpu: float
    cpu_amp: float
    base_mem: float
    base_net: float
    base_iops: float
    diurnal: bool
    spike_day_offset: int | None = None
    spike_multiplier: float = 1.0


def _build_catalog() -> list[tuple[CloudResource, _WorkloadProfile]]:
    """Return a realistic multi-cloud resource fleet with workload profiles."""
    catalog: list[tuple[CloudResource, _WorkloadProfile]] = [
        # --- AWS ---
        (
            CloudResource(
                resource_id="aws-ec2-prod-api-01",
                name="prod-checkout-api-01",
                provider="AWS",
                service="EC2",
                region="us-east-1",
                environment="prod",
                instance_type="c6i.2xlarge",
                vcpu=8,
                memory_gb=16.0,
                storage_gb=120,
                monthly_cost=248.20,
                pricing_model="on-demand",
                status="running",
                tags="team=payments,tier=critical",
            ),
            _WorkloadProfile(62.0, 14.0, 68.0, 145.0, 820.0, diurnal=True),
        ),
        (
            CloudResource(
                resource_id="aws-ec2-prod-worker-02",
                name="prod-etl-worker-02",
                provider="AWS",
                service="EC2",
                region="us-east-1",
                environment="prod",
                instance_type="m5.4xlarge",
                vcpu=16,
                memory_gb=64.0,
                storage_gb=250,
                monthly_cost=560.64,
                pricing_model="on-demand",
                status="running",
                tags="team=data,tier=core",
            ),
            _WorkloadProfile(16.0, 5.0, 22.0, 38.0, 210.0, diurnal=True),
        ),
        (
            CloudResource(
                resource_id="aws-rds-prod-pg",
                name="prod-orders-postgres",
                provider="AWS",
                service="RDS",
                region="us-east-1",
                environment="prod",
                instance_type="db.r6g.2xlarge",
                vcpu=8,
                memory_gb=64.0,
                storage_gb=1000,
                monthly_cost=712.00,
                pricing_model="on-demand",
                status="running",
                tags="team=payments,engine=postgres",
            ),
            _WorkloadProfile(58.0, 10.0, 74.0, 95.0, 1850.0, diurnal=False),
        ),
        (
            CloudResource(
                resource_id="aws-eks-staging-node",
                name="staging-k8s-pool-a",
                provider="AWS",
                service="EKS",
                region="us-west-2",
                environment="staging",
                instance_type="m5.2xlarge",
                vcpu=8,
                memory_gb=32.0,
                storage_gb=200,
                monthly_cost=280.32,
                pricing_model="on-demand",
                status="running",
                tags="team=platform,cluster=staging",
            ),
            _WorkloadProfile(11.0, 4.0, 19.0, 18.0, 90.0, diurnal=True),
        ),
        (
            CloudResource(
                resource_id="aws-ec2-dev-ml",
                name="dev-sandbox-gpu-01",
                provider="AWS",
                service="EC2",
                region="us-west-2",
                environment="dev",
                instance_type="g5.2xlarge",
                vcpu=8,
                memory_gb=32.0,
                storage_gb=500,
                monthly_cost=884.76,
                pricing_model="on-demand",
                status="running",
                tags="team=ml,owner=research",
            ),
            _WorkloadProfile(
                4.5, 2.0, 9.0, 4.0, 25.0, diurnal=False, spike_day_offset=2, spike_multiplier=3.6
            ),
        ),
        (
            CloudResource(
                resource_id="aws-ebs-orphan-91",
                name="orphan-snapshot-vol-91",
                provider="AWS",
                service="EBS",
                region="us-east-1",
                environment="dev",
                instance_type="gp3-2tb",
                vcpu=0,
                memory_gb=0.0,
                storage_gb=2048,
                monthly_cost=163.84,
                pricing_model="on-demand",
                status="unattached",
                tags="team=legacy,cleanup=candidate",
            ),
            _WorkloadProfile(0.0, 0.0, 0.0, 0.0, 0.0, diurnal=False),
        ),
        (
            CloudResource(
                resource_id="aws-s3-logs-archive",
                name="s3-raw-telemetry-lake",
                provider="AWS",
                service="S3",
                region="us-east-1",
                environment="prod",
                instance_type="Standard-18TB",
                vcpu=0,
                memory_gb=0.0,
                storage_gb=18432,
                monthly_cost=423.94,
                pricing_model="on-demand",
                status="running",
                tags="team=observability,retention=365d",
            ),
            _WorkloadProfile(12.0, 3.0, 15.0, 65.0, 310.0, diurnal=False),
        ),
        (
            CloudResource(
                resource_id="aws-ec2-prod-cache",
                name="prod-redis-cluster-01",
                provider="AWS",
                service="ElastiCache",
                region="us-east-1",
                environment="prod",
                instance_type="cache.r6g.large",
                vcpu=2,
                memory_gb=13.07,
                storage_gb=40,
                monthly_cost=105.12,
                pricing_model="reserved",
                status="running",
                tags="team=payments,tier=critical",
            ),
            _WorkloadProfile(66.0, 8.0, 72.0, 180.0, 420.0, diurnal=True),
        ),
        # --- Azure ---
        (
            CloudResource(
                resource_id="az-vm-prod-auth-01",
                name="prod-identity-gateway",
                provider="Azure",
                service="Virtual Machines",
                region="eastus",
                environment="prod",
                instance_type="Standard_D4s_v5",
                vcpu=4,
                memory_gb=16.0,
                storage_gb=128,
                monthly_cost=140.16,
                pricing_model="on-demand",
                status="running",
                tags="team=security,tier=critical",
            ),
            _WorkloadProfile(61.0, 12.0, 64.0, 88.0, 520.0, diurnal=True),
        ),
        (
            CloudResource(
                resource_id="az-vm-dev-build-04",
                name="dev-ci-runner-heavy",
                provider="Azure",
                service="Virtual Machines",
                region="westeurope",
                environment="dev",
                instance_type="Standard_D8s_v5",
                vcpu=8,
                memory_gb=32.0,
                storage_gb=256,
                monthly_cost=280.32,
                pricing_model="on-demand",
                status="running",
                tags="team=devops,ci=true",
            ),
            _WorkloadProfile(9.5, 4.5, 16.0, 12.0, 75.0, diurnal=True),
        ),
        (
            CloudResource(
                resource_id="az-sql-prod-reporting",
                name="prod-bi-warehouse-sql",
                provider="Azure",
                service="Azure SQL",
                region="eastus",
                environment="prod",
                instance_type="GP_Gen5_8",
                vcpu=8,
                memory_gb=40.0,
                storage_gb=800,
                monthly_cost=645.00,
                pricing_model="on-demand",
                status="running",
                tags="team=analytics,sla=gold",
            ),
            _WorkloadProfile(
                44.0, 15.0, 58.0, 75.0, 940.0, diurnal=True, spike_day_offset=5, spike_multiplier=2.8
            ),
        ),
        (
            CloudResource(
                resource_id="az-aks-staging-pool",
                name="staging-aks-services",
                provider="Azure",
                service="AKS",
                region="eastus2",
                environment="staging",
                instance_type="Standard_E4s_v5",
                vcpu=4,
                memory_gb=32.0,
                storage_gb=160,
                monthly_cost=183.96,
                pricing_model="spot",
                status="running",
                tags="team=platform,spot=true",
            ),
            _WorkloadProfile(52.0, 11.0, 60.0, 55.0, 310.0, diurnal=True),
        ),
        (
            CloudResource(
                resource_id="az-disk-unattached-12",
                name="staging-old-backup-disk",
                provider="Azure",
                service="Managed Disks",
                region="westeurope",
                environment="staging",
                instance_type="Premium_P30",
                vcpu=0,
                memory_gb=0.0,
                storage_gb=1024,
                monthly_cost=135.17,
                pricing_model="on-demand",
                status="unattached",
                tags="team=platform,cleanup=candidate",
            ),
            _WorkloadProfile(0.0, 0.0, 0.0, 0.0, 0.0, diurnal=False),
        ),
        (
            CloudResource(
                resource_id="az-blob-media-hot",
                name="azblob-user-uploads",
                provider="Azure",
                service="Blob Storage",
                region="eastus",
                environment="prod",
                instance_type="Hot-12TB",
                vcpu=0,
                memory_gb=0.0,
                storage_gb=12288,
                monthly_cost=254.00,
                pricing_model="on-demand",
                status="running",
                tags="team=product,tier=hot",
            ),
            _WorkloadProfile(10.0, 2.0, 12.0, 44.0, 190.0, diurnal=False),
        ),
        # --- GCP ---
        (
            CloudResource(
                resource_id="gcp-gce-prod-infer",
                name="prod-recsys-inference",
                provider="GCP",
                service="Compute Engine",
                region="us-central1",
                environment="prod",
                instance_type="n2-standard-8",
                vcpu=8,
                memory_gb=32.0,
                storage_gb=200,
                monthly_cost=282.80,
                pricing_model="on-demand",
                status="running",
                tags="team=ml,tier=critical",
            ),
            _WorkloadProfile(69.0, 9.0, 71.0, 130.0, 640.0, diurnal=True),
        ),
        (
            CloudResource(
                resource_id="gcp-gke-dev-cluster",
                name="dev-feature-gke-pool",
                provider="GCP",
                service="GKE",
                region="us-central1",
                environment="dev",
                instance_type="n2-standard-16",
                vcpu=16,
                memory_gb=64.0,
                storage_gb=300,
                monthly_cost=565.60,
                pricing_model="on-demand",
                status="running",
                tags="team=core,env=dev",
            ),
            _WorkloadProfile(13.0, 5.0, 18.0, 22.0, 110.0, diurnal=True),
        ),
        (
            CloudResource(
                resource_id="gcp-sql-staging-pg",
                name="staging-catalog-db",
                provider="GCP",
                service="Cloud SQL",
                region="europe-west1",
                environment="staging",
                instance_type="db-n1-standard-4",
                vcpu=4,
                memory_gb=15.0,
                storage_gb=400,
                monthly_cost=214.00,
                pricing_model="on-demand",
                status="idle",
                tags="team=catalog,owner=qa",
            ),
            _WorkloadProfile(2.0, 1.0, 14.0, 1.5, 12.0, diurnal=False),
        ),
        (
            CloudResource(
                resource_id="gcp-bq-analytics",
                name="prod-clickstream-warehouse",
                provider="GCP",
                service="BigQuery",
                region="us-central1",
                environment="prod",
                instance_type="Slots-100",
                vcpu=0,
                memory_gb=0.0,
                storage_gb=9500,
                monthly_cost=490.00,
                pricing_model="reserved",
                status="running",
                tags="team=analytics,tier=core",
            ),
            _WorkloadProfile(55.0, 14.0, 60.0, 110.0, 500.0, diurnal=True),
        ),
        (
            CloudResource(
                resource_id="gcp-lb-legacy-02",
                name="dev-unused-ingress-lb",
                provider="GCP",
                service="Cloud Load Balancing",
                region="us-east1",
                environment="dev",
                instance_type="External-HTTP",
                vcpu=0,
                memory_gb=0.0,
                storage_gb=0,
                monthly_cost=48.50,
                pricing_model="on-demand",
                status="idle",
                tags="team=networking,cleanup=candidate",
            ),
            _WorkloadProfile(0.2, 0.1, 0.0, 0.1, 0.0, diurnal=False),
        ),
        (
            CloudResource(
                resource_id="gcp-gcs-backups",
                name="gcs-db-snapshots-std",
                provider="GCP",
                service="Cloud Storage",
                region="us-central1",
                environment="prod",
                instance_type="Standard-10TB",
                vcpu=0,
                memory_gb=0.0,
                storage_gb=10240,
                monthly_cost=204.80,
                pricing_model="on-demand",
                status="running",
                tags="team=platform,backup=daily",
            ),
            _WorkloadProfile(8.0, 2.0, 10.0, 35.0, 140.0, diurnal=False),
        ),
    ]
    return catalog


def generate_cloud_dataset(
    days: int = 30, interval_hours: int = 2, seed: int = 42
) -> tuple[list[CloudResource], list[MetricPoint]]:
    """Generate a coherent multi-cloud resource inventory and time-series metrics."""
    rng = np.random.default_rng(seed)
    catalog = _build_catalog()
    resources = [item[0] for item in catalog]

    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    total_steps = max(1, (days * 24) // interval_hours)
    start_time = now - timedelta(hours=total_steps * interval_hours)

    metrics: list[MetricPoint] = []
    for res, prof in catalog:
        base_hourly_cost = res.monthly_cost / 730.0
        for step in range(total_steps):
            ts = start_time + timedelta(hours=step * interval_hours)
            hour_of_day = ts.hour
            is_weekend = ts.weekday() >= 5
            days_ago = (now - ts).days

            diurnal_factor = 1.0
            if prof.diurnal:
                # Peak around 14:00 UTC, trough at 03:00 UTC
                diurnal_factor = 0.75 + 0.45 * np.sin((hour_of_day - 7) * np.pi / 12.0)
                if is_weekend and res.environment != "prod":
                    diurnal_factor *= 0.45

            spike_factor = 1.0
            if prof.spike_day_offset is not None and days_ago == prof.spike_day_offset:
                spike_factor = prof.spike_multiplier

            if res.status == "unattached":
                cpu = 0.0
                mem = 0.0
                net = 0.0
                iops = 0.0
            else:
                noise = rng.normal(0.0, 2.5)
                cpu = float(
                    np.clip(
                        (prof.base_cpu * diurnal_factor + prof.cpu_amp * 0.25 * rng.normal())
                        * spike_factor
                        + noise,
                        0.1,
                        99.5,
                    )
                )
                mem = float(
                    np.clip(
                        prof.base_mem * (0.9 + 0.1 * diurnal_factor)
                        + rng.normal(0.0, 1.8),
                        0.5,
                        98.0,
                    )
                )
                net = float(
                    max(
                        0.0,
                        prof.base_net * diurnal_factor * spike_factor
                        + rng.normal(0.0, prof.base_net * 0.08 + 0.5),
                    )
                )
                iops = float(
                    max(
                        0.0,
                        prof.base_iops * diurnal_factor * spike_factor
                        + rng.normal(0.0, prof.base_iops * 0.07 + 1.0),
                    )
                )

            # Hourly cost scales on anomaly spikes or autoscaling bursts
            cost_scale = 1.0
            if spike_factor > 1.0:
                cost_scale = spike_factor
            elif prof.diurnal and res.service in {"EKS", "AKS", "GKE", "BigQuery"}:
                cost_scale = 0.85 + 0.25 * diurnal_factor

            hourly_cost = round(base_hourly_cost * cost_scale * interval_hours, 4)

            metrics.append(
                MetricPoint(
                    resource_id=res.resource_id,
                    timestamp=ts.isoformat(),
                    cpu_pct=round(cpu, 2),
                    memory_pct=round(mem, 2),
                    network_mbps=round(net, 2),
                    disk_iops=round(iops, 1),
                    hourly_cost=hourly_cost,
                )
            )

    return resources, metrics


def collect_local_host_snapshot() -> dict[str, Any]:
    """Capture live telemetry from the local machine via psutil."""
    try:
        import psutil

        cpu_pct = psutil.cpu_percent(interval=0.2)
        cpu_per_core = psutil.cpu_percent(interval=0.0, percpu=True)
        mem = psutil.virtual_memory()
        disk = psutil.disk_usage("/")
        net = psutil.net_io_counters()

        processes: list[dict[str, Any]] = []
        for proc in psutil.process_iter(["pid", "name", "cpu_percent", "memory_percent"]):
            try:
                info = proc.info
                processes.append(
                    {
                        "pid": info["pid"],
                        "name": info["name"] or "unknown",
                        "cpu_pct": round(info.get("cpu_percent") or 0.0, 1),
                        "memory_pct": round(info.get("memory_percent") or 0.0, 2),
                    }
                )
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        processes.sort(key=lambda p: (p["memory_pct"], p["cpu_pct"]), reverse=True)

        return {
            "available": True,
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            "cpu_pct": round(cpu_pct, 1),
            "cpu_cores": len(cpu_per_core),
            "cpu_per_core": cpu_per_core,
            "memory_pct": round(mem.percent, 1),
            "memory_used_gb": round(mem.used / (1024**3), 2),
            "memory_total_gb": round(mem.total / (1024**3), 2),
            "disk_pct": round(disk.percent, 1),
            "disk_used_gb": round(disk.used / (1024**3), 1),
            "disk_total_gb": round(disk.total / (1024**3), 1),
            "net_sent_mb": round(net.bytes_sent / (1024**2), 1),
            "net_recv_mb": round(net.bytes_recv / (1024**2), 1),
            "top_processes": processes[:8],
        }
    except Exception as exc:
        return {"available": False, "error": str(exc)}
