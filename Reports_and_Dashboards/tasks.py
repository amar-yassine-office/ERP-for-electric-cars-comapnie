"""Celery tasks for Reports and Dashboards (KPI breach checks, report execution, cache refresh)."""

from django.db import transaction
from django.utils import timezone
from celery import shared_task

from .cache import (
    invalidate_dashboard_kpis_cache,
    invalidate_reports_catalog_cache,
)
from .models import (
    GeneratedReportExecution,
    KPIMetricDefinition,
    KPISnapshot,
)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def evaluate_kpi_snapshot_breach_task(self, snapshot_id: int) -> None:
    """Evaluate warning/critical thresholds for a KPISnapshot and update is_breached."""
    with transaction.atomic():
        snapshot = (
            KPISnapshot.objects.select_for_update()
            .select_related("metric", "metric__dashboard")
            .filter(pk=snapshot_id)
            .first()
        )
        if not snapshot:
            return

        metric = snapshot.metric
        val = snapshot.actual_value
        breached = False

        if metric.target_direction == KPIMetricDefinition.Direction.HIGHER_BETTER:
            if metric.critical_threshold is not None and val <= metric.critical_threshold:
                breached = True
            elif metric.warning_threshold is not None and val <= metric.warning_threshold:
                breached = True
        elif metric.target_direction == KPIMetricDefinition.Direction.LOWER_BETTER:
            if metric.critical_threshold is not None and val >= metric.critical_threshold:
                breached = True
            elif metric.warning_threshold is not None and val >= metric.warning_threshold:
                breached = True
        else:
            if metric.target_value is not None and val != metric.target_value:
                if metric.critical_threshold is not None and abs(val - metric.target_value) >= metric.critical_threshold:
                    breached = True
                elif metric.warning_threshold is not None and abs(val - metric.target_value) >= metric.warning_threshold:
                    breached = True

        if snapshot.is_breached != breached:
            KPISnapshot.objects.filter(pk=snapshot.pk).update(is_breached=breached)

        if breached:
            # Hook KPI threshold alert notification here
            pass

    invalidate_dashboard_kpis_cache(metric.dashboard_id)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def execute_report_generation_task(self, execution_id: int) -> None:
    """Run report generation and update GeneratedReportExecution status and metadata."""
    with transaction.atomic():
        execution = (
            GeneratedReportExecution.objects.select_for_update()
            .select_related("report_definition", "fiscal_period")
            .filter(pk=execution_id)
            .first()
        )
        if not execution:
            return

        GeneratedReportExecution.objects.filter(pk=execution.pk).update(
            status=GeneratedReportExecution.Status.RUNNING
        )

    try:
        # Hook actual query builder / CSV / XLSX / PDF export logic using execution.report_definition.query_key
        generated_file_path = execution.file_path or f"reports/{execution.report_definition.code}_{execution.pk}.{execution.output_format.lower()}"
        row_count = execution.row_count

        with transaction.atomic():
            GeneratedReportExecution.objects.filter(pk=execution.pk).update(
                status=GeneratedReportExecution.Status.COMPLETED,
                file_path=generated_file_path,
                row_count=row_count,
                error_message="",
                completed_at=timezone.now(),
            )
    except Exception as exc:
        with transaction.atomic():
            GeneratedReportExecution.objects.filter(pk=execution.pk).update(
                status=GeneratedReportExecution.Status.FAILED,
                error_message=str(exc),
                completed_at=timezone.now(),
            )
        raise


@shared_task
def refresh_reports_and_dashboards_cache_task(dashboard_id: int | None = None) -> None:
    """Refresh cached report definitions and dashboard KPI snapshots."""
    invalidate_reports_catalog_cache()
    if dashboard_id is not None:
        invalidate_dashboard_kpis_cache(dashboard_id)