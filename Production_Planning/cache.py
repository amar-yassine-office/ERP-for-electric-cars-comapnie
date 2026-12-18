"""Redis cache helpers for Production Planning."""

from decimal import Decimal
from typing import Any, Optional
from django.core.cache import cache

from .models import (
    ManufacturingBOM,
    MasterProductionSchedule,
    MRPRequirement,
    ProductionOrder,
    WorkCenter,
)

PLANNING_OVERVIEW_KEY = "production_planning:overview:v1"
MBOM_SUMMARY_KEY_PREFIX = "production_planning:mbom_summary:v1"
PO_SUMMARY_KEY_PREFIX = "production_planning:po_summary:v1"

DEFAULT_TTL_SECONDS = 60 * 15  # 15 minutes


def _mbom_summary_key(mbom_id: int) -> str:
    return f"{MBOM_SUMMARY_KEY_PREFIX}:{mbom_id}"


def _po_summary_key(production_order_id: int) -> str:
    return f"{PO_SUMMARY_KEY_PREFIX}:{production_order_id}"


def get_planning_overview_cache() -> dict[str, Any]:
    """Return cached counts for active work centers, MPS entries, MRP shortages, and production orders."""
    cached = cache.get(PLANNING_OVERVIEW_KEY)
    if cached is not None:
        return cached

    work_centers = list(
        WorkCenter.objects.filter(is_active=True).values(
            "id",
            "code",
            "name",
            "center_type",
            "warehouse_id",
            "daily_available_hours",
            "efficiency_pct",
        )
    )
    mps_qs = MasterProductionSchedule.objects.all()
    mrp_unreleased = MRPRequirement.objects.filter(
        is_released=False,
        net_requirement__gt=Decimal("0.0000"),
    )
    pos = ProductionOrder.objects.all()

    overview = {
        "active_work_centers_count": len(work_centers),
        "work_centers": work_centers,
        "mps": {
            "total": mps_qs.count(),
            "approved": mps_qs.filter(status=MasterProductionSchedule.Status.APPROVED).count(),
            "locked": mps_qs.filter(status=MasterProductionSchedule.Status.LOCKED).count(),
        },
        "mrp_open_shortages": {
            "total": mrp_unreleased.count(),
            "make_actions": mrp_unreleased.filter(
                suggested_action=MRPRequirement.ActionType.MAKE_WORK_ORDER
            ).count(),
            "buy_actions": mrp_unreleased.filter(
                suggested_action=MRPRequirement.ActionType.BUY_REQUISITION
            ).count(),
        },
        "production_orders": {
            "total": pos.count(),
            "planned": pos.filter(status=ProductionOrder.Status.PLANNED).count(),
            "released": pos.filter(status=ProductionOrder.Status.RELEASED).count(),
            "in_progress": pos.filter(status=ProductionOrder.Status.IN_PROGRESS).count(),
            "on_hold": pos.filter(status=ProductionOrder.Status.ON_HOLD).count(),
            "completed": pos.filter(status=ProductionOrder.Status.COMPLETED).count(),
        },
    }
    cache.set(PLANNING_OVERVIEW_KEY, overview, timeout=DEFAULT_TTL_SECONDS)
    return overview


def invalidate_planning_overview_cache() -> None:
    """Delete cached production planning overview."""
    cache.delete(PLANNING_OVERVIEW_KEY)


def get_mbom_summary_cache(mbom_id: int) -> Optional[dict[str, Any]]:
    """Return cached component and routing metrics for a ManufacturingBOM."""
    key = _mbom_summary_key(mbom_id)
    cached = cache.get(key)
    if cached is not None:
        return cached

    mbom = (
        ManufacturingBOM.objects.select_related("parent_part", "program")
        .prefetch_related("lines", "operations")
        .filter(pk=mbom_id)
        .first()
    )
    if not mbom:
        return None

    lines = list(mbom.lines.all())
    operations = list(mbom.operations.all())
    total_gross_qty_per_unit = sum(
        (line.gross_quantity_per_unit for line in lines),
        Decimal("0.0000"),
    ).quantize(Decimal("0.0001"))
    total_setup_minutes = sum(
        (op.setup_time_minutes for op in operations),
        Decimal("0.00"),
    ).quantize(Decimal("0.01"))
    total_cycle_minutes = sum(
        (op.cycle_time_minutes for op in operations),
        Decimal("0.00"),
    ).quantize(Decimal("0.01"))

    summary = {
        "mbom_id": mbom.pk,
        "code": mbom.code,
        "parent_part_sku": mbom.parent_part.sku,
        "version": mbom.version,
        "status": mbom.status,
        "lines_count": len(lines),
        "phantom_lines_count": sum(1 for line in lines if line.is_phantom),
        "total_gross_qty_per_unit": str(total_gross_qty_per_unit),
        "operations_count": len(operations),
        "total_setup_minutes": str(total_setup_minutes),
        "total_cycle_minutes": str(total_cycle_minutes),
    }
    cache.set(key, summary, timeout=DEFAULT_TTL_SECONDS)
    return summary


def set_mbom_summary_cache(mbom_id: int, summary: dict[str, Any]) -> None:
    """Store computed mBOM summary in Redis cache."""
    cache.set(_mbom_summary_key(mbom_id), summary, timeout=DEFAULT_TTL_SECONDS)


def invalidate_mbom_summary_cache(mbom_id: int) -> None:
    """Delete cached mBOM summary."""
    cache.delete(_mbom_summary_key(mbom_id))


def get_production_order_summary_cache(production_order_id: int) -> Optional[dict[str, Any]]:
    """Return cached progress and material reservation totals for a ProductionOrder."""
    key = _po_summary_key(production_order_id)
    cached = cache.get(key)
    if cached is not None:
        return cached

    po = (
        ProductionOrder.objects.select_related("mbom__parent_part", "work_center")
        .prefetch_related("material_reservations")
        .filter(pk=production_order_id)
        .first()
    )
    if not po:
        return None

    reservations = list(po.material_reservations.all())
    total_reserved = sum(
        (r.quantity_reserved for r in reservations),
        Decimal("0.0000"),
    ).quantize(Decimal("0.0001"))
    total_issued = sum(
        (r.quantity_issued for r in reservations),
        Decimal("0.0000"),
    ).quantize(Decimal("0.0001"))

    completion_pct = (
        round(float((po.completed_quantity / po.planned_quantity) * Decimal("100.00")), 2)
        if po.planned_quantity > Decimal("0.0000")
        else 0.0
    )

    summary = {
        "production_order_id": po.pk,
        "order_number": po.order_number,
        "parent_part_sku": po.mbom.parent_part.sku,
        "work_center_code": po.work_center.code,
        "status": po.status,
        "planned_quantity": str(po.planned_quantity.quantize(Decimal("0.0001"))),
        "completed_quantity": str(po.completed_quantity.quantize(Decimal("0.0001"))),
        "scrapped_quantity": str(po.scrapped_quantity.quantize(Decimal("0.0001"))),
        "remaining_quantity": str(po.remaining_quantity.quantize(Decimal("0.0001"))),
        "completion_pct": completion_pct,
        "total_reserved": str(total_reserved),
        "total_issued": str(total_issued),
    }
    cache.set(key, summary, timeout=DEFAULT_TTL_SECONDS)
    return summary


def set_production_order_summary_cache(production_order_id: int, summary: dict[str, Any]) -> None:
    """Store computed ProductionOrder summary in Redis cache."""
    cache.set(_po_summary_key(production_order_id), summary, timeout=DEFAULT_TTL_SECONDS)


def invalidate_production_order_cache(production_order_id: int) -> None:
    """Delete cached ProductionOrder summary."""
    cache.delete(_po_summary_key(production_order_id))