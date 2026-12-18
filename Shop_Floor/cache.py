"""Redis cache helpers for Shop Floor."""

from decimal import Decimal
from typing import Any, Optional
from django.core.cache import cache
from django.db.models import Sum

from .models import (
    DowntimeEvent,
    MaterialConsumption,
    OperationExecution,
    ProcessParameterLog,
    Shift,
    UnitBuildRecord,
)

SHOP_FLOOR_OVERVIEW_KEY = "shop_floor:overview:v1"
PO_SHOP_FLOOR_KEY_PREFIX = "shop_floor:po_summary:v1"
UNIT_BUILD_KEY_PREFIX = "shop_floor:unit_build:v1"

DEFAULT_TTL_SECONDS = 60 * 10  # 10 minutes
LONG_TTL_SECONDS = 60 * 60    # 1 hour


def _po_shop_floor_key(production_order_id: int) -> str:
    return f"{PO_SHOP_FLOOR_KEY_PREFIX}:{production_order_id}"


def _unit_build_key(unit_build_id: int) -> str:
    return f"{UNIT_BUILD_KEY_PREFIX}:{unit_build_id}"


def get_shop_floor_overview_cache() -> dict[str, Any]:
    """Return cached active shifts, unit build counts, active operations, and open downtime."""
    cached = cache.get(SHOP_FLOOR_OVERVIEW_KEY)
    if cached is not None:
        return cached

    shifts = list(
        Shift.objects.filter(is_active=True).values(
            "id", "code", "name", "start_time", "end_time"
        )
    )
    units = UnitBuildRecord.objects.all()
    ops = OperationExecution.objects.all()
    open_downtime = DowntimeEvent.objects.filter(is_resolved=False)
    total_downtime_minutes = (
        DowntimeEvent.objects.aggregate(total=Sum("duration_minutes"))["total"]
        or Decimal("0.00")
    ).quantize(Decimal("0.01"))

    overview = {
        "active_shifts": shifts,
        "units": {
            "total": units.count(),
            "in_build": units.filter(status=UnitBuildRecord.BuildStatus.IN_BUILD).count(),
            "hold": units.filter(status=UnitBuildRecord.BuildStatus.HOLD).count(),
            "rework": units.filter(status=UnitBuildRecord.BuildStatus.REWORK).count(),
            "passed": units.filter(status=UnitBuildRecord.BuildStatus.PASSED).count(),
            "scrapped": units.filter(status=UnitBuildRecord.BuildStatus.SCRAPPED).count(),
        },
        "operations": {
            "total": ops.count(),
            "running": ops.filter(status=OperationExecution.Status.RUNNING).count(),
            "paused": ops.filter(status=OperationExecution.Status.PAUSED).count(),
            "completed": ops.filter(status=OperationExecution.Status.COMPLETED).count(),
        },
        "downtime": {
            "unresolved_events_count": open_downtime.count(),
            "total_logged_minutes": str(total_downtime_minutes),
        },
    }
    cache.set(SHOP_FLOOR_OVERVIEW_KEY, overview, timeout=DEFAULT_TTL_SECONDS)
    return overview


def invalidate_shop_floor_overview_cache() -> None:
    """Delete cached shop-floor overview."""
    cache.delete(SHOP_FLOOR_OVERVIEW_KEY)


def get_po_shop_floor_summary_cache(production_order_id: int) -> Optional[dict[str, Any]]:
    """Return cached execution progress, unit states, consumptions, and downtime for a PO."""
    key = _po_shop_floor_key(production_order_id)
    cached = cache.get(key)
    if cached is not None:
        return cached

    ops = list(OperationExecution.objects.filter(production_order_id=production_order_id))
    units = list(UnitBuildRecord.objects.filter(production_order_id=production_order_id))
    consumptions = list(
        MaterialConsumption.objects.filter(production_order_id=production_order_id)
    )
    downtime_qs = DowntimeEvent.objects.filter(production_order_id=production_order_id)

    total_good = sum((op.good_quantity for op in ops), Decimal("0.0000")).quantize(
        Decimal("0.0001")
    )
    total_scrap = sum((op.scrap_quantity for op in ops), Decimal("0.0000")).quantize(
        Decimal("0.0001")
    )
    total_run_minutes = sum(
        (op.actual_run_minutes for op in ops), Decimal("0.00")
    ).quantize(Decimal("0.01"))
    total_consumed = sum(
        (c.quantity_consumed for c in consumptions if not c.is_scrap),
        Decimal("0.0000"),
    ).quantize(Decimal("0.0001"))
    total_material_scrap = sum(
        (c.quantity_consumed for c in consumptions if c.is_scrap),
        Decimal("0.0000"),
    ).quantize(Decimal("0.0001"))
    downtime_mins = (
        downtime_qs.aggregate(total=Sum("duration_minutes"))["total"]
        or Decimal("0.00")
    ).quantize(Decimal("0.01"))

    summary = {
        "production_order_id": production_order_id,
        "operations_count": len(ops),
        "completed_operations_count": sum(
            1 for op in ops if op.status == OperationExecution.Status.COMPLETED
        ),
        "good_quantity": str(total_good),
        "op_scrap_quantity": str(total_scrap),
        "total_run_minutes": str(total_run_minutes),
        "units_count": len(units),
        "passed_units_count": sum(
            1 for u in units if u.status == UnitBuildRecord.BuildStatus.PASSED
        ),
        "hold_units_count": sum(
            1 for u in units if u.status == UnitBuildRecord.BuildStatus.HOLD
        ),
        "material_consumed_qty": str(total_consumed),
        "material_scrap_qty": str(total_material_scrap),
        "downtime_minutes": str(downtime_mins),
    }
    cache.set(key, summary, timeout=DEFAULT_TTL_SECONDS)
    return summary


def invalidate_production_order_shop_floor_cache(production_order_id: int) -> None:
    """Delete cached shop-floor summary for a ProductionOrder."""
    cache.delete(_po_shop_floor_key(production_order_id))


def get_unit_build_trace_cache(unit_build_id: int) -> Optional[dict[str, Any]]:
    """Return cached build state, consumed parts/lots/serials, and out-of-spec logs for a unit."""
    key = _unit_build_key(unit_build_id)
    cached = cache.get(key)
    if cached is not None:
        return cached

    unit = (
        UnitBuildRecord.objects.select_related("production_order", "current_operation")
        .filter(pk=unit_build_id)
        .first()
    )
    if not unit:
        return None

    consumed_items = list(
        MaterialConsumption.objects.filter(unit_build=unit).values(
            "id",
            "part_id",
            "lot_id",
            "serialized_item_id",
            "quantity_consumed",
            "is_scrap",
        )
    )
    out_of_spec_params = list(
        ProcessParameterLog.objects.filter(unit_build=unit, is_within_spec=False).values(
            "id",
            "parameter_name",
            "measured_value",
            "unit_label",
            "lower_limit",
            "upper_limit",
        )
    )

    trace = {
        "unit_build_id": unit.pk,
        "serial_or_vin": unit.serial_or_vin,
        "production_order_id": unit.production_order_id,
        "current_operation_id": unit.current_operation_id,
        "status": unit.status,
        "consumed_items_count": len(consumed_items),
        "consumed_items": consumed_items,
        "out_of_spec_parameters_count": len(out_of_spec_params),
        "out_of_spec_parameters": out_of_spec_params,
    }
    cache.set(key, trace, timeout=DEFAULT_TTL_SECONDS)
    return trace


def invalidate_unit_build_cache(unit_build_id: int) -> None:
    """Delete cached build trace for a UnitBuildRecord."""
    cache.delete(_unit_build_key(unit_build_id))