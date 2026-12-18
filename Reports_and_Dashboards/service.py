"""Service layer for Reports and Dashboards."""

from typing import Optional
from django.db import transaction

from .cache import (
    get_dashboard_kpis_cache,
    get_reports_catalog_cache,
    invalidate_dashboard_kpis_cache,
    invalidate_reports_catalog_cache,
)
from .models import (
    DashboardBoard,
    GeneratedReportExecution,
    KPIMetricDefinition,
    KPISnapshot,
    ReportDefinition,
)
from .tasks import (
    evaluate_kpi_snapshot_breach_task,
    execute_report_generation_task,
    refresh_reports_and_dashboards_cache_task,
)


def get_reports_catalog_summary() -> dict:
    """Return cached report definitions and dashboard boards."""
    return get_reports_catalog_cache()


def get_dashboard_kpis_summary(dashboard_id: int) -> Optional[dict]:
    """Return cached KPI metrics and latest snapshots for a dashboard."""
    return get_dashboard_kpis_cache(dashboard_id)


def save_report_definition_service(report_def: ReportDefinition) -> ReportDefinition:
    """Save a ReportDefinition and refresh catalog cache."""
    report_def.save()
    invalidate_reports_catalog_cache()
    transaction.on_commit(lambda: refresh_reports_and_dashboards_cache_task.delay())
    return report_def


def save_dashboard_board_service(board: DashboardBoard) -> DashboardBoard:
    """Save a DashboardBoard and refresh catalog and KPI caches."""
    board.save()
    invalidate_reports_catalog_cache()
    invalidate_dashboard_kpis_cache(board.pk)
    transaction.on_commit(
        lambda: refresh_reports_and_dashboards_cache_task.delay(board.pk)
    )
    return board


def save_kpi_metric_definition_service(
    metric: KPIMetricDefinition,
) -> KPIMetricDefinition:
    """Save a KPIMetricDefinition and invalidate its dashboard KPI cache."""
    metric.save()
    invalidate_dashboard_kpis_cache(metric.dashboard.id)
    return metric


def record_kpi_snapshot_service(snapshot: KPISnapshot) -> KPISnapshot:
    """Save a KPISnapshot and schedule threshold breach evaluation."""
    with transaction.atomic():
        snapshot.save()
        invalidate_dashboard_kpis_cache(snapshot.metric.dashboard.id)
        transaction.on_commit(
            lambda: evaluate_kpi_snapshot_breach_task.delay(snapshot.pk)
        )
    return snapshot


def queue_report_execution_service(
    execution: GeneratedReportExecution,
) -> GeneratedReportExecution:
    """Save a GeneratedReportExecution in QUEUED state and dispatch generation task."""
    with transaction.atomic():
        execution.status = GeneratedReportExecution.Status.QUEUED
        execution.save()
        transaction.on_commit(
            lambda: execute_report_generation_task.delay(execution.pk)
        )
    return execution