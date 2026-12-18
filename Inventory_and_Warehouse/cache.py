from decimal import Decimal
from typing import Any, Optional
from django.core.cache import cache

from .models import (
    CycleCountEntry,
    CycleCountPlan,
    EnvironmentalReading,
    QuarantineOrder,
    StorageZone,
    WarehouseTask,
)

WAREHOUSE_ZONES_KEY_PREFIX = "warehouse_ops:zones_summary:v1"
CYCLE_COUNT_KEY_PREFIX = "warehouse_ops:cycle_count:v1"
QUARANTINE_SUMMARY_KEY = "warehouse_ops:quarantine_summary:v1"

DEFAULT_TTL_SECONDS = 60 * 15  # 15 minutes


def _warehouse_zones_key(warehouse_id: int) -> str:
    return f"{WAREHOUSE_ZONES_KEY_PREFIX}:{warehouse_id}"


def _cycle_count_key(plan_id: int) -> str:
    return f"{CYCLE_COUNT_KEY_PREFIX}:{plan_id}"


def get_warehouse_zones_summary_cache(warehouse_id: int) -> dict[str, Any]:
    key = _warehouse_zones_key(warehouse_id)
    cached = cache.get(key)
    if cached is not None:
        return cached

    zones = list(
        StorageZone.objects.filter(warehouse_id=warehouse_id, is_active=True).values(
            "id",
            "code",
            "name",
            "zone_type",
            "requires_temperature_monitoring",
            "min_temp_c",
            "max_temp_c",
            "max_humidity_pct",
        )
    )
    out_of_range_readings_count = EnvironmentalReading.objects.filter(
        zone__warehouse_id=warehouse_id,
        is_out_of_range=True,
    ).count()
    open_tasks_count = WarehouseTask.objects.filter(
        warehouse_id=warehouse_id,
        status__in=[WarehouseTask.Status.OPEN, WarehouseTask.Status.IN_PROGRESS],
    ).count()

    summary = {
        "warehouse_id": warehouse_id,
        "active_zones_count": len(zones),
        "zones": zones,
        "out_of_range_readings_count": out_of_range_readings_count,
        "open_tasks_count": open_tasks_count,
    }
    cache.set(key, summary, timeout=DEFAULT_TTL_SECONDS)
    return summary


def invalidate_warehouse_zones_cache(warehouse_id: int) -> None:
    cache.delete(_warehouse_zones_key(warehouse_id))


def get_cycle_count_summary_cache(plan_id: int) -> Optional[dict[str, Any]]:
    key = _cycle_count_key(plan_id)
    cached = cache.get(key)
    if cached is not None:
        return cached

    plan = CycleCountPlan.objects.filter(pk=plan_id).first()
    if not plan:
        return None

    entries = list(CycleCountEntry.objects.filter(plan=plan))
    counted_entries = [e for e in entries if e.effective_counted_quantity is not None]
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
        "total_entries": len(entries),
        "counted_count": len(counted_entries),
        "reconciled_count": sum(1 for e in entries if e.is_reconciled),
        "variance_lines_count": len(variance_entries),
        "total_abs_variance_qty": str(total_abs_variance),
    }
    cache.set(key, summary, timeout=DEFAULT_TTL_SECONDS)
    return summary


def set_cycle_count_summary_cache(plan_id: int, summary: dict[str, Any]) -> None:
    cache.set(_cycle_count_key(plan_id), summary, timeout=DEFAULT_TTL_SECONDS)


def invalidate_cycle_count_cache(plan_id: int) -> None:
    cache.delete(_cycle_count_key(plan_id))


def get_quarantine_summary_cache() -> dict[str, Any]:
    cached = cache.get(QUARANTINE_SUMMARY_KEY)
    if cached is not None:
        return cached

    orders = QuarantineOrder.objects.all()
    summary = {
        "total_orders": orders.count(),
        "open_orders": orders.filter(status=QuarantineOrder.Status.OPEN).count(),
        "disposition_approved": orders.filter(status=QuarantineOrder.Status.DISPOSITION_APPROVED).count(),
        "closed_orders": orders.filter(status=QuarantineOrder.Status.CLOSED).count(),
        "pending_disposition": orders.filter(disposition=QuarantineOrder.Disposition.PENDING).count(),
    }
    cache.set(QUARANTINE_SUMMARY_KEY, summary, timeout=DEFAULT_TTL_SECONDS)
    return summary


def invalidate_quarantine_summary_cache() -> None:
    cache.delete(QUARANTINE_SUMMARY_KEY)