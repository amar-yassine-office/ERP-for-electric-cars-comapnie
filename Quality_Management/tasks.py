"""Celery tasks for Quality Management (Control Plans, Calibration, Inspections, NCR, 8D-CAPA)."""

from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from celery import shared_task

from .cache import (
    invalidate_calibration_cache,
    invalidate_ncr_capa_cache,
    invalidate_quality_overview_cache,
)
from .models import (
    CalibrationEquipment,
    CAPA8DReport,
    InspectionMeasurement,
    NonConformanceReport,
    QualityInspection,
)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def evaluate_inspection_measurements_task(self, inspection_id: int) -> None:
    """Validate numeric spec limits and attribute checks on an inspection and update result."""
    with transaction.atomic():
        inspection = (
            QualityInspection.objects.select_for_update()
            .prefetch_related("measurements__characteristic")
            .filter(pk=inspection_id)
            .first()
        )
        if not inspection:
            return

        measurements = list(inspection.measurements.all())
        if not measurements:
            return

        any_out_of_spec = False
        for m in measurements:
            char = m.characteristic
            in_spec = bool(m.attribute_passed)

            if not char.is_attribute_check and m.measured_value is not None:
                if char.lower_spec_limit is not None and m.measured_value < char.lower_spec_limit:
                    in_spec = False
                if char.upper_spec_limit is not None and m.measured_value > char.upper_spec_limit:
                    in_spec = False

            if m.is_within_spec != in_spec:
                InspectionMeasurement.objects.filter(pk=m.pk).update(is_within_spec=in_spec)

            if not in_spec:
                any_out_of_spec = True

        new_result = (
            QualityInspection.Result.FAILED
            if any_out_of_spec
            else QualityInspection.Result.PASSED
        )
        if inspection.result == QualityInspection.Result.PENDING:
            QualityInspection.objects.filter(pk=inspection.pk).update(result=new_result)

    invalidate_quality_overview_cache()


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def handle_ncr_escalation_task(self, ncr_id: int) -> None:
    """Escalate CRITICAL_SAFETY or supplier NCRs and refresh NCR/CAPA cache."""
    ncr = (
        NonConformanceReport.objects.select_related("part", "supplier")
        .filter(pk=ncr_id)
        .first()
    )
    if not ncr:
        return

    if ncr.severity == NonConformanceReport.Severity.CRITICAL_SAFETY:
        # Hook safety / quality escalation notification here
        pass

    invalidate_ncr_capa_cache()
    invalidate_quality_overview_cache()


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def sync_capa_closure_task(self, capa_id: int) -> None:
    """Set closed_at when an 8D-CAPA reaches D8_CLOSED and refresh caches."""
    with transaction.atomic():
        capa = (
            CAPA8DReport.objects.select_for_update()
            .filter(pk=capa_id)
            .first()
        )
        if not capa:
            return

        if capa.status == CAPA8DReport.Status.D8_CLOSED and not capa.closed_at:
            CAPA8DReport.objects.filter(pk=capa.pk).update(closed_at=timezone.now())

    invalidate_ncr_capa_cache()
    invalidate_quality_overview_cache()


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def evaluate_calibration_due_status_task(self, warning_days: int = 14) -> int:
    """Update CalibrationEquipment status to DUE_SOON or OUT_OF_CALIBRATION based on due date."""
    today = timezone.now().date()
    warning_cutoff = today + timedelta(days=warning_days)
    updated = 0

    with transaction.atomic():
        equip_qs = CalibrationEquipment.objects.exclude(
            status=CalibrationEquipment.Status.MAINTENANCE
        ).select_for_update()

        for eq in equip_qs:
            new_status = eq.status
            if eq.next_calibration_due < today:
                new_status = CalibrationEquipment.Status.OUT_OF_CALIBRATION
            elif (
                eq.next_calibration_due <= warning_cutoff
                and eq.status == CalibrationEquipment.Status.CALIBRATED
            ):
                new_status = CalibrationEquipment.Status.DUE_SOON

            if new_status != eq.status:
                eq.status = new_status
                eq.save(update_fields=["status", "updated_at"])
                updated += 1

    invalidate_calibration_cache()
    invalidate_quality_overview_cache()
    return updated


@shared_task
def refresh_quality_caches_task() -> None:
    """Refresh all Quality Management cached summaries."""
    invalidate_quality_overview_cache()
    invalidate_ncr_capa_cache()
    invalidate_calibration_cache()