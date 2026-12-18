"""Celery tasks for Production Planning (mBOM, Routing, MPS, MRP, ProductionOrder, Reservations)."""

from decimal import Decimal
from django.db import transaction
from celery import shared_task

from .cache import (
    invalidate_mbom_summary_cache,
    invalidate_planning_overview_cache,
    invalidate_production_order_cache,
    set_mbom_summary_cache,
    set_production_order_summary_cache,
)
from .models import (
    ManufacturingBOM,
    MRPRequirement,
    ProductionOrder,
    RoutingOperation,
)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def recalculate_mbom_summary_task(self, mbom_id: int) -> dict:
    """Compute component lines, phantom lines, gross qty, and total routing time for an mBOM."""
    mbom = (
        ManufacturingBOM.objects.select_related("parent_part", "program")
        .prefetch_related("lines", "operations")
        .filter(pk=mbom_id)
        .first()
    )
    if not mbom:
        return {}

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
    set_mbom_summary_cache(mbom.pk, summary)
    return summary


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def recalculate_production_order_progress_task(self, production_order_id: int) -> dict:
    """Recalculate remaining quantity, completion %, and material reservation status for a PO."""
    po = (
        ProductionOrder.objects.select_related("mbom__parent_part", "work_center")
        .prefetch_related("material_reservations")
        .filter(pk=production_order_id)
        .first()
    )
    if not po:
        return {}

    remaining = po.remaining_quantity
    completion_pct = (
        round(float((po.completed_quantity / po.planned_quantity) * Decimal("100.00")), 2)
        if po.planned_quantity > Decimal("0.0000")
        else 0.0
    )

    reservations = list(po.material_reservations.all())
    total_reserved = sum(
        (r.quantity_reserved for r in reservations),
        Decimal("0.0000"),
    ).quantize(Decimal("0.0001"))
    total_issued = sum(
        (r.quantity_issued for r in reservations),
        Decimal("0.0000"),
    ).quantize(Decimal("0.0001"))

    summary = {
        "production_order_id": po.pk,
        "order_number": po.order_number,
        "parent_part_sku": po.mbom.parent_part.sku,
        "work_center_code": po.work_center.code,
        "status": po.status,
        "planned_quantity": str(po.planned_quantity.quantize(Decimal("0.0001"))),
        "completed_quantity": str(po.completed_quantity.quantize(Decimal("0.0001"))),
        "scrapped_quantity": str(po.scrapped_quantity.quantize(Decimal("0.0001"))),
        "remaining_quantity": str(remaining.quantize(Decimal("0.0001"))),
        "completion_pct": completion_pct,
        "total_reserved": str(total_reserved),
        "total_issued": str(total_issued),
    }
    set_production_order_summary_cache(po.pk, summary)
    invalidate_planning_overview_cache()
    return summary


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def evaluate_mrp_requirement_task(self, mrp_requirement_id: int) -> None:
    """Ensure net_requirement and suggested_action on an MRPRequirement are consistent."""
    with transaction.atomic():
        req = (
            MRPRequirement.objects.select_for_update()
            .filter(pk=mrp_requirement_id)
            .first()
        )
        if not req:
            return

        computed_net = max(
            req.gross_requirement - req.projected_on_hand,
            Decimal("0.0000"),
        ).quantize(Decimal("0.0001"))

        updates = {}
        if req.net_requirement != computed_net:
            updates["net_requirement"] = computed_net

        if computed_net <= Decimal("0.0000") and req.suggested_action != MRPRequirement.ActionType.NO_ACTION:
            updates["suggested_action"] = MRPRequirement.ActionType.NO_ACTION

        if updates:
            MRPRequirement.objects.filter(pk=req.pk).update(**updates)

    invalidate_planning_overview_cache()


@shared_task
def refresh_planning_overview_cache_task() -> None:
    """Refresh cached production planning overview counters."""
    invalidate_planning_overview_cache()