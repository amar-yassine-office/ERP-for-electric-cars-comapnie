"""Celery tasks for Shop Floor execution, genealogy, process logs, and downtime."""

from decimal import Decimal
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from celery import shared_task

from Production_Planning.models import ProductionOrder
from .cache import (
    invalidate_production_order_shop_floor_cache,
    invalidate_shop_floor_overview_cache,
    invalidate_unit_build_cache,
)
from .models import (
    DowntimeEvent,
    MaterialConsumption,
    OperationExecution,
    ProcessParameterLog,
    UnitBuildRecord,
)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def sync_production_order_shop_floor_task(self, production_order_id: int) -> None:
    """Sync completed and scrapped quantities on ProductionOrder from OperationExecution/UnitBuildRecord."""
    with transaction.atomic():
        po = (
            ProductionOrder.objects.select_for_update()
            .filter(pk=production_order_id)
            .first()
        )
        if not po:
            return

        passed_units = UnitBuildRecord.objects.filter(
            production_order=po,
            status=UnitBuildRecord.BuildStatus.PASSED,
        ).count()
        scrapped_units = UnitBuildRecord.objects.filter(
            production_order=po,
            status=UnitBuildRecord.BuildStatus.SCRAPPED,
        ).count()

        updates = {}
        if passed_units > 0:
            updates["completed_quantity"] = Decimal(passed_units).quantize(Decimal("0.0001"))
        else:
            exec_agg = OperationExecution.objects.filter(
                production_order=po,
                status=OperationExecution.Status.COMPLETED,
            ).aggregate(good=Sum("good_quantity"))
            good_qty = exec_agg["good"]
            if good_qty is not None and good_qty > po.completed_quantity:
                updates["completed_quantity"] = good_qty.quantize(Decimal("0.0001"))

        if scrapped_units > 0:
            updates["scrapped_quantity"] = Decimal(scrapped_units).quantize(Decimal("0.0001"))
        else:
            scrap_agg = MaterialConsumption.objects.filter(
                production_order=po,
                is_scrap=True,
            ).aggregate(scrapped=Sum("quantity_consumed"))
            scrap_qty = scrap_agg["scrapped"]
            if scrap_qty is not None and scrap_qty > po.scrapped_quantity:
                updates["scrapped_quantity"] = scrap_qty.quantize(Decimal("0.0001"))

        if updates:
            ProductionOrder.objects.filter(pk=po.pk).update(**updates)

    invalidate_production_order_shop_floor_cache(po.pk)
    invalidate_shop_floor_overview_cache()


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def evaluate_process_parameter_spec_task(self, parameter_log_id: int) -> None:
    """Verify lower/upper limits on a ProcessParameterLog and flag out-of-spec builds."""
    with transaction.atomic():
        log = (
            ProcessParameterLog.objects.select_for_update()
            .select_related("unit_build", "operation_execution")
            .filter(pk=parameter_log_id)
            .first()
        )
        if not log:
            return

        in_spec = True
        if log.lower_limit is not None and log.measured_value < log.lower_limit:
            in_spec = False
        if log.upper_limit is not None and log.measured_value > log.upper_limit:
            in_spec = False

        if log.is_within_spec != in_spec:
            ProcessParameterLog.objects.filter(pk=log.pk).update(is_within_spec=in_spec)

        if not in_spec and log.unit_build_id:
            UnitBuildRecord.objects.filter(pk=log.unit_build_id).update(
                status=UnitBuildRecord.BuildStatus.HOLD
            )

    if log.unit_build_id:
        invalidate_unit_build_cache(log.unit_build_id)
    if log.operation_execution_id:
        po_id = log.operation_execution.production_order_id
        invalidate_production_order_shop_floor_cache(po_id)
    invalidate_shop_floor_overview_cache()


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def calculate_downtime_duration_task(self, downtime_id: int) -> None:
    """Compute duration_minutes when ended_at is set and refresh shop-floor caches."""
    with transaction.atomic():
        event = (
            DowntimeEvent.objects.select_for_update()
            .filter(pk=downtime_id)
            .first()
        )
        if not event:
            return

        updates = {}
        if event.ended_at and event.ended_at >= event.started_at:
            elapsed_minutes = Decimal(
                (event.ended_at - event.started_at).total_seconds()
            ) / Decimal("60.00")
            computed_duration = elapsed_minutes.quantize(Decimal("0.01"))
            if event.duration_minutes != computed_duration:
                updates["duration_minutes"] = computed_duration
            if not event.is_resolved:
                updates["is_resolved"] = True

        if updates:
            DowntimeEvent.objects.filter(pk=event.pk).update(**updates)

        po_id = event.production_order_id

    if po_id:
        invalidate_production_order_shop_floor_cache(po_id)
    invalidate_shop_floor_overview_cache()


@shared_task
def refresh_shop_floor_cache_task() -> None:
    """Refresh cached shop-floor overview counters."""
    invalidate_shop_floor_overview_cache()