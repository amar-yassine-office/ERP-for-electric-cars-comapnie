from typing import Optional
from django.db import transaction
from django.utils import timezone

from .cache import (
    get_cycle_count_summary_cache,
    get_quarantine_summary_cache,
    get_warehouse_zones_summary_cache,
    invalidate_cycle_count_cache,
    invalidate_quarantine_summary_cache,
    invalidate_warehouse_zones_cache,
)
from .models import (
    CycleCountEntry,
    EnvironmentalReading,
    QuarantineOrder,
    StorageZone,
    WarehouseTask,
)
from .tasks import (
    evaluate_environmental_reading_task,
    finalize_warehouse_task_completion_task,
    recalculate_cycle_count_summary_task,
    refresh_quarantine_summary_cache_task,
)


def get_warehouse_zones_summary(warehouse_id: int) -> dict:
    return get_warehouse_zones_summary_cache(warehouse_id)


def get_cycle_count_summary(plan_id: int) -> Optional[dict]:
    return get_cycle_count_summary_cache(plan_id)


def get_quarantine_summary() -> dict:
    return get_quarantine_summary_cache()


def save_storage_zone_service(zone: StorageZone) -> StorageZone:
    zone.save()
    invalidate_warehouse_zones_cache(zone.warehouse_id)
    return zone


def record_environmental_reading_service(
    reading: EnvironmentalReading,
) -> EnvironmentalReading:
    with transaction.atomic():
        reading.save()
        invalidate_warehouse_zones_cache(reading.zone.warehouse_id)
        transaction.on_commit(
            lambda: evaluate_environmental_reading_task.delay(reading.pk)
        )
    return reading


def complete_warehouse_task_service(task: WarehouseTask) -> WarehouseTask:
    with transaction.atomic():
        task.status = WarehouseTask.Status.COMPLETED
        if not task.completed_at:
            task.completed_at = timezone.now()
        task.save(update_fields=["status", "completed_at", "updated_at"])

        invalidate_warehouse_zones_cache(task.warehouse_id)
        transaction.on_commit(
            lambda: finalize_warehouse_task_completion_task.delay(task.pk)
        )
    return task


def upsert_cycle_count_entry_service(entry: CycleCountEntry) -> CycleCountEntry:
    with transaction.atomic():
        entry.save()
        invalidate_cycle_count_cache(entry.plan_id)
        transaction.on_commit(
            lambda: recalculate_cycle_count_summary_task.delay(entry.plan_id)
        )
    return entry


def resolve_quarantine_order_service(
    order: QuarantineOrder,
    disposition: str,
    resolved_by=None,
) -> QuarantineOrder:
    with transaction.atomic():
        order.disposition = disposition
        order.status = QuarantineOrder.Status.CLOSED
        if resolved_by is not None:
            order.resolved_by = resolved_by
        if not order.resolved_at:
            order.resolved_at = timezone.now()
        order.save(
            update_fields=["disposition", "status", "resolved_by", "resolved_at", "updated_at"]
        )

        invalidate_quarantine_summary_cache()
        transaction.on_commit(lambda: refresh_quarantine_summary_cache_task.delay())
    return order