"""Redis cache helpers for Reports and Dashboards."""

from typing import Any, Optional
from django.core.cache import cache

from .models import (
    DashboardBoard,
    KPIMetricDefinition,
    KPISnapshot,
    ReportDefinition,
)

REPORTS_CATALOG_KEY = "reports_dashboards:catalog:v1"
DASHBOARD_KPIS_KEY_PREFIX = "reports_dashboards:dashboard_kpis:v1"

DEFAULT_TTL_SECONDS = 60 * 15  # 15 minutes
LONG_TTL_SECONDS = 60 * 60    # 1 hour


def _dashboard_kpis_key(dashboard_id: int) -> str:
    return f"{DASHBOARD_KPIS_KEY_PREFIX}:{dashboard_id}"


def get_reports_catalog_cache() -> dict[str, Any]:
    """Return cached active report definitions and dashboard boards."""
    cached = cache.get(REPORTS_CATALOG_KEY)
    if cached is not None:
        return cached

    reports = list(
        ReportDefinition.objects.filter(is_active=True).values(
            "id",
            "code",
            "name",
            "domain",
            "default_format",
            "query_key",
        )
    )
    dashboards = list(
        DashboardBoard.objects.filter(is_active=True).values(
            "id",
            "code",
            "title",
            "audience",
            "department_id",
            "is_default",
        )
    )

    catalog = {
        "reports_count": len(reports),
        "reports": reports,
        "dashboards_count": len(dashboards),
        "dashboards": dashboards,
    }
    cache.set(REPORTS_CATALOG_KEY, catalog, timeout=LONG_TTL_SECONDS)
    return catalog


def invalidate_reports_catalog_cache() -> None:
    """Delete cached reports and dashboards catalog."""
    cache.delete(REPORTS_CATALOG_KEY)


def get_dashboard_kpis_cache(dashboard_id: int) -> Optional[dict[str, Any]]:
    """Return cached KPI metrics and their latest snapshot values for a DashboardBoard."""
    key = _dashboard_kpis_key(dashboard_id)
    cached = cache.get(key)
    if cached is not None:
        return cached

    board = DashboardBoard.objects.filter(pk=dashboard_id).first()
    if not board:
        return None

    metrics = list(
        KPIMetricDefinition.objects.filter(dashboard=board, is_active=True).order_by("code")
    )
    kpi_items = []
    breached_count = 0

    for metric in metrics:
        latest_snap = (
            KPISnapshot.objects.filter(metric=metric)
            .order_by("-snapshot_date", "-id")
            .first()
        )
        is_breached = bool(latest_snap.is_breached) if latest_snap else False
        if is_breached:
            breached_count += 1

        kpi_items.append(
            {
                "metric_id": metric.pk,
                "code": metric.code,
                "name": metric.name,
                "unit_label": metric.unit_label,
                "target_direction": metric.target_direction,
                "target_value": str(metric.target_value) if metric.target_value is not None else None,
                "warning_threshold": (
                    str(metric.warning_threshold) if metric.warning_threshold is not None else None
                ),
                "critical_threshold": (
                    str(metric.critical_threshold) if metric.critical_threshold is not None else None
                ),
                "latest_snapshot": (
                    {
                        "id": latest_snap.pk,
                        "snapshot_date": latest_snap.snapshot_date.isoformat(),
                        "actual_value": str(latest_snap.actual_value),
                        "is_breached": latest_snap.is_breached,
                        "fiscal_period_id": latest_snap.fiscal_period_id,
                        "cost_center_id": latest_snap.cost_center_id,
                    }
                    if latest_snap
                    else None
                ),
            }
        )

    payload = {
        "dashboard_id": board.pk,
        "code": board.code,
        "title": board.title,
        "audience": board.audience,
        "metrics_count": len(kpi_items),
        "breached_metrics_count": breached_count,
        "kpis": kpi_items,
    }
    cache.set(key, payload, timeout=DEFAULT_TTL_SECONDS)
    return payload


def invalidate_dashboard_kpis_cache(dashboard_id: int) -> None:
    """Delete cached KPIs for a specific dashboard."""
    cache.delete(_dashboard_kpis_key(dashboard_id))