"""Service layer for Quality Management."""

from django.db import transaction
from django.utils import timezone

from .cache import (
    get_calibration_summary_cache,
    get_ncr_capa_summary_cache,
    get_quality_overview_cache,
    invalidate_calibration_cache,
    invalidate_ncr_capa_cache,
    invalidate_quality_overview_cache,
)
from .models import (
    CalibrationEquipment,
    CAPA8DReport,
    InspectionControlPlan,
    InspectionMeasurement,
    NonConformanceReport,
    QualityInspection,
)
from .tasks import (
    evaluate_calibration_due_status_task,
    evaluate_inspection_measurements_task,
    handle_ncr_escalation_task,
    refresh_quality_caches_task,
    sync_capa_closure_task,
)


def get_quality_overview_summary() -> dict:
    """Return cached Quality Management overview."""
    return get_quality_overview_cache()


def get_ncr_capa_summary() -> dict:
    """Return cached NCR and 8D-CAPA summary."""
    return get_ncr_capa_summary_cache()


def get_calibration_summary() -> dict:
    """Return cached calibration equipment summary."""
    return get_calibration_summary_cache()


def save_control_plan_service(plan: InspectionControlPlan) -> InspectionControlPlan:
    """Save an InspectionControlPlan and invalidate quality overview cache."""
    plan.save()
    invalidate_quality_overview_cache()
    return plan


def save_calibration_equipment_service(
    equipment: CalibrationEquipment,
) -> CalibrationEquipment:
    """Save CalibrationEquipment and refresh calibration cache."""
    with transaction.atomic():
        equipment.save()
        invalidate_calibration_cache()
        invalidate_quality_overview_cache()
        transaction.on_commit(
            lambda: evaluate_calibration_due_status_task.delay()
        )
    return equipment


def record_inspection_measurement_service(
    measurement: InspectionMeasurement,
) -> InspectionMeasurement:
    """Save an InspectionMeasurement and evaluate inspection spec compliance asynchronously."""
    with transaction.atomic():
        measurement.save()
        invalidate_quality_overview_cache()
        transaction.on_commit(
            lambda: evaluate_inspection_measurements_task.delay(measurement.inspection.id)
        )
    return measurement


def finalize_quality_inspection_service(
    inspection: QualityInspection,
    result: str,
) -> QualityInspection:
    """Finalize a QualityInspection result and refresh quality overview cache."""
    with transaction.atomic():
        inspection.result = result
        if not inspection.inspected_at:
            inspection.inspected_at = timezone.now()
        inspection.save(update_fields=["result", "inspected_at", "updated_at"])
        invalidate_quality_overview_cache()
        transaction.on_commit(lambda: refresh_quality_caches_task.delay())
    return inspection


def create_ncr_service(ncr: NonConformanceReport) -> NonConformanceReport:
    """Create a NonConformanceReport and trigger escalation/cache sync."""
    with transaction.atomic():
        ncr.save()
        invalidate_ncr_capa_cache()
        invalidate_quality_overview_cache()
        transaction.on_commit(lambda: handle_ncr_escalation_task.delay(ncr.pk))
    return ncr


def close_ncr_service(ncr: NonConformanceReport) -> NonConformanceReport:
    """Close a NonConformanceReport and invalidate NCR/overview caches."""
    with transaction.atomic():
        ncr.status = NonConformanceReport.Status.CLOSED
        if not ncr.closed_at:
            ncr.closed_at = timezone.now()
        ncr.save(update_fields=["status", "closed_at", "updated_at"])
        invalidate_ncr_capa_cache()
        invalidate_quality_overview_cache()
    return ncr


def save_capa_8d_service(capa: CAPA8DReport) -> CAPA8DReport:
    """Save an 8D-CAPA report and sync closure/cache state."""
    with transaction.atomic():
        capa.save()
        invalidate_ncr_capa_cache()
        invalidate_quality_overview_cache()
        transaction.on_commit(lambda: sync_capa_closure_task.delay(capa.pk))
    return capa