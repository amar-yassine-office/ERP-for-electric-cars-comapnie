"""Service layer for Shop Floor execution."""

from typing import Optional
from django.db import transaction
from django.utils import timezone

from .cache import (
    get_po_shop_floor_summary_cache,
    get_shop_floor_overview_cache,
    get_unit_build_trace_cache,
    invalidate_production_order_shop_floor_cache,
    invalidate_shop_floor_overview_cache,
    invalidate_unit_build_cache,
)
from .models import (
    DowntimeEvent,
    MaterialConsumption,
    OperationExecution,
    ProcessParameterLog,
    Shift,
    UnitBuildRecord,
)
from .tasks import (
    calculate_downtime_duration_task,
    evaluate_process_parameter_spec_task,
    refresh_shop_floor_cache_task,
    sync_production_order_shop_floor_task,
)


def get_shop_floor_overview_summary() -> dict:
    """Return cached shop-floor overview."""
    return get_shop_floor_overview_cache()


def get_po_shop_floor_summary(production_order_id: int) -> Optional[dict]:
    """Return cached shop-floor execution summary for a ProductionOrder."""
    return get_po_shop_floor_summary_cache(production_order_id)


def get_unit_build_trace_summary(unit_build_id: int) -> Optional[dict]:
    """Return cached build genealogy and out-of-spec parameter summary for a unit."""
    return get_unit_build_trace_cache(unit_build_id)


def save_shift_service(shift: Shift) -> Shift:
    """Save a Shift and refresh shop-floor overview cache."""
    shift.save()
    invalidate_shop_floor_overview_cache()
    transaction.on_commit(lambda: refresh_shop_floor_cache_task.delay())
    return shift


def upsert_operation_execution_service(
    execution: OperationExecution,
) -> OperationExecution:
    """Save an OperationExecution and sync ProductionOrder shop-floor progress."""
    with transaction.atomic():
        if execution.status == OperationExecution.Status.RUNNING and not execution.started_at:
            execution.started_at = timezone.now()
        if execution.status == OperationExecution.Status.COMPLETED and not execution.completed_at:
            execution.completed_at = timezone.now()
        execution.save()

        po_id = execution.production_order.id
        invalidate_production_order_shop_floor_cache(po_id)
        invalidate_shop_floor_overview_cache()
        transaction.on_commit(
            lambda: sync_production_order_shop_floor_task.delay(po_id)
        )
    return execution


def save_unit_build_service(unit_build: UnitBuildRecord) -> UnitBuildRecord:
    """Save a UnitBuildRecord and refresh unit and PO shop-floor caches."""
    with transaction.atomic():
        if unit_build.status == UnitBuildRecord.BuildStatus.PASSED and not unit_build.completed_at:
            unit_build.completed_at = timezone.now()
        unit_build.save()

        invalidate_unit_build_cache(unit_build.pk)
        invalidate_production_order_shop_floor_cache(unit_build.production_order.id)
        invalidate_shop_floor_overview_cache()
        transaction.on_commit(
            lambda: sync_production_order_shop_floor_task.delay(
                unit_build.production_order.id
            )
        )
    return unit_build


def record_material_consumption_service(
    consumption: MaterialConsumption,
) -> MaterialConsumption:
    """Save a MaterialConsumption entry and invalidate related unit/PO/overview caches."""
    with transaction.atomic():
        consumption.save()
        if consumption.unit_build_id:
            invalidate_unit_build_cache(consumption.unit_build.id)
        invalidate_production_order_shop_floor_cache(consumption.production_order.id)
        invalidate_shop_floor_overview_cache()
        transaction.on_commit(
            lambda: sync_production_order_shop_floor_task.delay(
                consumption.production_order.id
            )
        )
    return consumption


def record_process_parameter_service(
    parameter_log: ProcessParameterLog,
) -> ProcessParameterLog:
    """Save a ProcessParameterLog and evaluate spec compliance in background."""
    with transaction.atomic():
        parameter_log.save()
        if parameter_log.unit_build_id:
            invalidate_unit_build_cache(parameter_log.unit_build.id)
        invalidate_production_order_shop_floor_cache(
            parameter_log.operation_execution.production_order.id
        )
        invalidate_shop_floor_overview_cache()
        transaction.on_commit(
            lambda: evaluate_process_parameter_spec_task.delay(parameter_log.pk)
        )
    return parameter_log


def record_downtime_event_service(event: DowntimeEvent) -> DowntimeEvent:
    """Save a DowntimeEvent and compute/sync duration asynchronously."""
    with transaction.atomic():
        event.save()
        if event.production_order_id:
            invalidate_production_order_shop_floor_cache(event.production_order.id)
        invalidate_shop_floor_overview_cache()
        transaction.on_commit(
            lambda: calculate_downtime_duration_task.delay(event.pk)
        )
    return event