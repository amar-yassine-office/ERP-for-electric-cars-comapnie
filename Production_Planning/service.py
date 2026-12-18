"""Service layer for Production Planning."""

from typing import Optional
from django.db import transaction

from .cache import (
    get_mbom_summary_cache,
    get_planning_overview_cache,
    get_production_order_summary_cache,
    invalidate_mbom_summary_cache,
    invalidate_planning_overview_cache,
    invalidate_production_order_cache,
)
from .models import (
    ManufacturingBOM,
    ManufacturingBOMLine,
    MasterProductionSchedule,
    MaterialReservation,
    MRPRequirement,
    ProductionOrder,
    RoutingOperation,
    WorkCenter,
)
from .tasks import (
    evaluate_mrp_requirement_task,
    recalculate_mbom_summary_task,
    recalculate_production_order_progress_task,
    refresh_planning_overview_cache_task,
)


def get_planning_overview_summary() -> dict:
    """Return cached production planning overview."""
    return get_planning_overview_cache()


def get_mbom_summary(mbom_id: int) -> Optional[dict]:
    """Return cached mBOM component and routing summary."""
    return get_mbom_summary_cache(mbom_id)


def get_production_order_summary(production_order_id: int) -> Optional[dict]:
    """Return cached ProductionOrder progress and reservation summary."""
    return get_production_order_summary_cache(production_order_id)


def save_work_center_service(work_center: WorkCenter) -> WorkCenter:
    """Save a WorkCenter and refresh planning overview cache."""
    work_center.save()
    invalidate_planning_overview_cache()
    transaction.on_commit(lambda: refresh_planning_overview_cache_task.delay())
    return work_center


def upsert_mbom_line_service(line: ManufacturingBOMLine) -> ManufacturingBOMLine:
    """Save a ManufacturingBOMLine and schedule mBOM summary recalculation."""
    with transaction.atomic():
        line.save()
        invalidate_mbom_summary_cache(line.mbom.id)
        transaction.on_commit(
            lambda: recalculate_mbom_summary_task.delay(line.mbom.id)
        )
    return line


def upsert_routing_operation_service(
    operation: RoutingOperation,
) -> RoutingOperation:
    """Save a RoutingOperation and schedule mBOM summary recalculation."""
    with transaction.atomic():
        operation.save()
        invalidate_mbom_summary_cache(operation.mbom.id)
        transaction.on_commit(
            lambda: recalculate_mbom_summary_task.delay(operation.mbom.id)
        )
    return operation


def save_mps_entry_service(mps_entry: MasterProductionSchedule) -> MasterProductionSchedule:
    """Save a MasterProductionSchedule entry and invalidate planning overview cache."""
    mps_entry.save()
    invalidate_planning_overview_cache()
    return mps_entry


def save_mrp_requirement_service(req: MRPRequirement) -> MRPRequirement:
    """Save an MRPRequirement and schedule net/action evaluation."""
    with transaction.atomic():
        req.save()
        invalidate_planning_overview_cache()
        transaction.on_commit(
            lambda: evaluate_mrp_requirement_task.delay(req.pk)
        )
    return req


def save_production_order_service(po: ProductionOrder) -> ProductionOrder:
    """Save a ProductionOrder and schedule progress recalculation."""
    with transaction.atomic():
        po.save()
        invalidate_production_order_cache(po.pk)
        invalidate_planning_overview_cache()
        transaction.on_commit(
            lambda: recalculate_production_order_progress_task.delay(po.pk)
        )
    return po


def save_material_reservation_service(
    reservation: MaterialReservation,
) -> MaterialReservation:
    """Save a MaterialReservation and recalculate parent ProductionOrder summary."""
    with transaction.atomic():
        reservation.save()
        invalidate_production_order_cache(reservation.production_order.id)
        transaction.on_commit(
            lambda: recalculate_production_order_progress_task.delay(
                reservation.production_order.id
            )
        )
    return reservation