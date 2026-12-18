"""Redis cache helpers for Quality Management."""

from typing import Any
from django.core.cache import cache

from .models import (
    CalibrationEquipment,
    CAPA8DReport,
    InspectionControlPlan,
    NonConformanceReport,
    QualityInspection,
)

QUALITY_OVERVIEW_KEY = "quality_management:overview:v1"
NCR_CAPA_SUMMARY_KEY = "quality_management:ncr_capa_summary:v1"
CALIBRATION_SUMMARY_KEY = "quality_management:calibration_summary:v1"

DEFAULT_TTL_SECONDS = 60 * 15  # 15 minutes


def get_quality_overview_cache() -> dict[str, Any]:
    """Return cached counts for active control plans, inspections, NCRs, and calibration."""
    cached = cache.get(QUALITY_OVERVIEW_KEY)
    if cached is not None:
        return cached

    plans_count = InspectionControlPlan.objects.filter(is_active=True).count()
    inspections = QualityInspection.objects.all()
    ncrs = NonConformanceReport.objects.all()
    capas = CAPA8DReport.objects.all()
    equipment = CalibrationEquipment.objects.all()

    overview = {
        "active_control_plans_count": plans_count,
        "inspections": {
            "total": inspections.count(),
            "pending": inspections.filter(result=QualityInspection.Result.PENDING).count(),
            "passed": inspections.filter(result=QualityInspection.Result.PASSED).count(),
            "conditional": inspections.filter(result=QualityInspection.Result.CONDITIONAL).count(),
            "failed": inspections.filter(result=QualityInspection.Result.FAILED).count(),
        },
        "ncrs": {
            "total": ncr_count := ncrs.count(),
            "open": ncrs.exclude(status=NonConformanceReport.Status.CLOSED).count(),
            "critical_safety": ncrs.filter(
                severity=NonConformanceReport.Severity.CRITICAL_SAFETY
            )
            .exclude(status=NonConformanceReport.Status.CLOSED)
            .count(),
        },
        "capas": {
            "total": capas.count(),
            "open": capas.exclude(status=CAPA8DReport.Status.D8_CLOSED).count(),
            "scar_count": capas.filter(is_supplier_scar=True).count(),
        },
        "calibration_equipment": {
            "total": equipment.count(),
            "calibrated": equipment.filter(status=CalibrationEquipment.Status.CALIBRATED).count(),
            "due_soon": equipment.filter(status=CalibrationEquipment.Status.DUE_SOON).count(),
            "out_of_calibration": equipment.filter(
                status=CalibrationEquipment.Status.OUT_OF_CALIBRATION
            ).count(),
        },
    }
    cache.set(QUALITY_OVERVIEW_KEY, overview, timeout=DEFAULT_TTL_SECONDS)
    return overview


def invalidate_quality_overview_cache() -> None:
    """Delete cached quality management overview."""
    cache.delete(QUALITY_OVERVIEW_KEY)


def get_ncr_capa_summary_cache() -> dict[str, Any]:
    """Return cached breakdown of NCRs and 8D-CAPA reports."""
    cached = cache.get(NCR_CAPA_SUMMARY_KEY)
    if cached is not None:
        return cached

    ncrs = NonConformanceReport.objects.all()
    capas = CAPA8DReport.objects.all()

    summary = {
        "ncr_by_source": {
            "supplier": ncrs.filter(source=NonConformanceReport.Source.SUPPLIER_IQC).count(),
            "in_process": ncrs.filter(source=NonConformanceReport.Source.IN_PROCESS).count(),
            "eol": ncrs.filter(source=NonConformanceReport.Source.EOL_TEST).count(),
            "customer": ncrs.filter(source=NonConformanceReport.Source.CUSTOMER_FIELD).count(),
            "audit": ncrs.filter(source=NonConformanceReport.Source.INTERNAL_AUDIT).count(),
        },
        "ncr_open_total": ncrs.exclude(status=NonConformanceReport.Status.CLOSED).count(),
        "capa_open_total": capas.exclude(status=CAPA8DReport.Status.D8_CLOSED).count(),
        "capa_closed_total": capas.filter(status=CAPA8DReport.Status.D8_CLOSED).count(),
    }
    cache.set(NCR_CAPA_SUMMARY_KEY, summary, timeout=DEFAULT_TTL_SECONDS)
    return summary


def invalidate_ncr_capa_cache() -> None:
    """Delete cached NCR/CAPA summary."""
    cache.delete(NCR_CAPA_SUMMARY_KEY)


def get_calibration_summary_cache() -> dict[str, Any]:
    """Return cached calibration equipment status list and counters."""
    cached = cache.get(CALIBRATION_SUMMARY_KEY)
    if cached is not None:
        return cached

    items = list(
        CalibrationEquipment.objects.values(
            "id",
            "asset_tag",
            "name",
            "serial_number",
            "work_center_id",
            "next_calibration_due",
            "status",
        )
    )
    summary = {
        "total_equipment": len(items),
        "locked_or_expired_count": sum(
            1
            for item in items
            if item["status"] == CalibrationEquipment.Status.OUT_OF_CALIBRATION
        ),
        "equipment": items,
    }
    cache.set(CALIBRATION_SUMMARY_KEY, summary, timeout=DEFAULT_TTL_SECONDS)
    return summary


def invalidate_calibration_cache() -> None:
    """Delete cached calibration equipment summary."""
    cache.delete(CALIBRATION_SUMMARY_KEY)