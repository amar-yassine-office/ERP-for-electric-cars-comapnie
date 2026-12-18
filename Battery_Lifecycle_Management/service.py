from typing import Optional
from django.db import transaction
from django.utils import timezone

from .cache import (
    get_battery_lifecycle_cache,
    get_recycling_batch_summary_cache,
    invalidate_battery_lifecycle_cache,
)
from .models import (
    BatteryHealthAssessment,
    BatteryReconditioningOrder,
    BatteryRecyclingBatch,
    BatteryRecyclingItem,
)
from .tasks import (
    dispatch_thermal_hazard_alert_task,
    finalize_reconditioning_order_task,
    recalculate_recycling_batch_totals_task,
)


def get_battery_lifecycle_summary(battery_unit_id: int) -> Optional[dict]:
    return get_battery_lifecycle_cache(battery_unit_id)


def get_recycling_batch_summary(batch_id: int) -> Optional[dict]:
    return get_recycling_batch_summary_cache(batch_id)


def record_battery_health_assessment_service(
    assessment: BatteryHealthAssessment,
) -> BatteryHealthAssessment:
    with transaction.atomic():
        assessment.save()
        invalidate_battery_lifecycle_cache(assessment.battery_unit_id)

        if (
            assessment.thermal_runaway_risk_flag
            or assessment.recommended_path == BatteryHealthAssessment.RecommendedPath.QUARANTINE_HAZARD
        ):
            transaction.on_commit(
                lambda: dispatch_thermal_hazard_alert_task.delay(assessment.pk)
            )
    return assessment


def update_reconditioning_order_service(
    order: BatteryReconditioningOrder,
    new_status: str,
    post_soh_pct=None,
) -> BatteryReconditioningOrder:
    with transaction.atomic():
        order.status = new_status
        if post_soh_pct is not None:
            order.post_soh_pct = post_soh_pct
        if new_status == BatteryReconditioningOrder.Status.COMPLETED and not order.completed_at:
            order.completed_at = timezone.now()
        order.save()

        invalidate_battery_lifecycle_cache(order.battery_unit_id)
        if new_status == BatteryReconditioningOrder.Status.COMPLETED:
            transaction.on_commit(
                lambda: finalize_reconditioning_order_task.delay(order.pk)
            )
    return order


def upsert_recycling_item_service(item: BatteryRecyclingItem) -> BatteryRecyclingItem:
    with transaction.atomic():
        item.save()
        invalidate_battery_lifecycle_cache(item.battery_unit_id)
        transaction.on_commit(
            lambda: recalculate_recycling_batch_totals_task.delay(item.recycling_batch_id)
        )
    return item


def update_recycling_batch_status_service(
    batch: BatteryRecyclingBatch,
    new_status: str,
) -> BatteryRecyclingBatch:
    with transaction.atomic():
        batch.status = new_status
        batch.save(update_fields=["status", "updated_at"])
        transaction.on_commit(
            lambda: recalculate_recycling_batch_totals_task.delay(batch.pk)
        )
    return batch