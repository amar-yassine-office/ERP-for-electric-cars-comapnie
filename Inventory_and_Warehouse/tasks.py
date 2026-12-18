from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from celery import shared_task

from .cache import (
    invalidate_cycle_count_cache,
    invalidate_quarantine_summary_cache,
    invalidate_warehouse_zones_cache,
    set_cycle_count_summary_cache,
)
from .models import (
    CycleCountEntry,
    CycleCountPlan,
    EnvironmentalReading,
    QuarantineOrder,
    WarehouseTask,
)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def evaluate_environmental_reading_task(self, reading_id: int) -> None:
    """Flag out-of-range temperature or humidity for climate-monitored zones and alert."""
    with transaction.atomic():
        reading = (
            EnvironmentalReading.objects.select_for_update()
            .select_related("zone")
            .filter(pk=reading_id)
            .first()
        )
        if not reading:
            return

        zone = reading.zone
        out_of_range = False
        if zone.requires_temperature_monitoring:
            if zone.min_temp_c is not None and reading.temperature_c < zone.min_temp_c:
                out_of_range = True
            if zone.max_temp_c is not None and reading.temperature_c > zone.max_temp_c:
                out_of_range = True
            if (
                zone.max_humidity_pct is not None
                and reading.humidity_pct is not None
                and reading.humidity_pct > zone.max_humidity_pct
            ):
                out_of_range = True

        if out_of_range != reading.is_out_of_range:
            EnvironmentalReading.objects.filter(pk=reading.pk).update(
                is_out_of_range=out_of_range
            )

        if out_of_range:
            # Hook climate alarm / BMS / warehouse alert dispatch here
            pass

    invalidate_warehouse_zones_cache(zone.warehouse_id)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def finalize_warehouse_task_completion_task(self, task_id: int) -> None:
    """Set completed_at when a WarehouseTask reaches COMPLETED and refresh zone cache."""
    with transaction.atomic():
        task = (
            WarehouseTask.objects.select_for_update()
            .filter(pk=task_id)
            .first()
        )
        if not task:
            return

        if task.status == WarehouseTask.Status.COMPLETED and not task.completed_at:
            WarehouseTask.objects.filter(pk=task.pk).update(completed_at=timezone.now())

    invalidate_warehouse_zones_cache(task.warehouse_id)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def recalculate_cycle_count_summary_task(self, plan_id: int) -> dict:
    """Compute counted, variance, and reconciled metrics for a CycleCountPlan."""
    plan = CycleCountPlan.objects.filter(pk=plan_id).first()
    if not plan:
        return {}

    entries = list(CycleCountEntry.objects.filter(plan=plan))
    total_entries = len(entries)
    counted_entries = [e for e in entries if e.effective_counted_quantity is not None]
    reconciled_count = sum(1 for e in entries if e.is_reconciled)
    variance_entries = [
        e for e in counted_entries if e.variance_quantity is not None and e.variance_quantity != Decimal("0.0000")
    ]
    total_abs_variance = sum(
        (abs(e.variance_quantity) for e in variance_entries if e.variance_quantity is not None),
        Decimal("0.0000"),
    ).quantize(Decimal("0.0001"))

    summary = {
        "plan_id": plan.pk,
        "count_code": plan.count_code,
        "status": plan.status,
        "total_entries": total_entries,
        "counted_count": len(counted_entries),
        "reconciled_count": reconciled_count,
        "variance_lines_count": len(variance_entries),
        "total_abs_variance_qty": str(total_abs_variance),
    }
    set_cycle_count_summary_cache(plan.pk, summary)
    return summary


@shared_task
def refresh_quarantine_summary_cache_task() -> None:
    """Refresh cached open quarantine orders overview."""
    invalidate_quarantine_summary_cache()