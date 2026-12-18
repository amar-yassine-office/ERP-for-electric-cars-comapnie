from decimal import Decimal
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from celery import shared_task

from .cache import (
    invalidate_battery_lifecycle_cache,
    invalidate_recycling_batch_cache,
    set_recycling_batch_summary_cache,
)
from .models import (
    BatteryHealthAssessment,
    BatteryReconditioningOrder,
    BatteryRecyclingBatch,
    BatteryRecyclingItem,
)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def dispatch_thermal_hazard_alert_task(self, assessment_id: int) -> None:
    """Send urgent safety alert when thermal runaway risk or hazard hold is flagged."""
    assessment = (
        BatteryHealthAssessment.objects.select_related("battery_unit", "repair_order")
        .filter(pk=assessment_id)
        .first()
    )
    if not assessment:
        return

    is_hazard = (
        assessment.thermal_runaway_risk_flag
        or assessment.recommended_path == BatteryHealthAssessment.RecommendedPath.QUARANTINE_HAZARD
    )
    if is_hazard:
        # Hook thermal safety alert / incident notification here
        pass


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def finalize_reconditioning_order_task(self, order_id: int) -> None:
    """Finalize completion timestamp and refresh cached battery lifecycle state."""
    with transaction.atomic():
        order = (
            BatteryReconditioningOrder.objects.select_for_update()
            .select_related("battery_unit")
            .filter(pk=order_id)
            .first()
        )
        if not order:
            return

        if order.status == BatteryReconditioningOrder.Status.COMPLETED and not order.completed_at:
            order.completed_at = timezone.now()
            order.save(update_fields=["completed_at", "updated_at"])

    invalidate_battery_lifecycle_cache(order.battery_unit_id)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def recalculate_recycling_batch_totals_task(self, batch_id: int) -> dict:
    """Aggregate gross weight and recovered material totals for a recycling batch."""
    with transaction.atomic():
        batch = (
            BatteryRecyclingBatch.objects.select_for_update()
            .filter(pk=batch_id)
            .first()
        )
        if not batch:
            return {}

        aggregates = BatteryRecyclingItem.objects.filter(recycling_batch=batch).aggregate(
            total_weight=Sum("unit_weight_kg"),
            total_lithium=Sum("recovered_lithium_kg"),
            total_cobalt=Sum("recovered_cobalt_kg"),
            total_nickel=Sum("recovered_nickel_kg"),
        )

        total_weight = (aggregates["total_weight"] or Decimal("0.00")).quantize(Decimal("0.01"))
        total_lithium = (aggregates["total_lithium"] or Decimal("0.000")).quantize(Decimal("0.001"))
        total_cobalt = (aggregates["total_cobalt"] or Decimal("0.000")).quantize(Decimal("0.001"))
        total_nickel = (aggregates["total_nickel"] or Decimal("0.000")).quantize(Decimal("0.001"))

        BatteryRecyclingBatch.objects.filter(pk=batch.pk).update(
            total_gross_weight_kg=total_weight
        )

    summary = {
        "batch_id": batch.pk,
        "batch_number": batch.batch_number,
        "status": batch.status,
        "total_gross_weight_kg": str(total_weight),
        "recovered_lithium_kg": str(total_lithium),
        "recovered_cobalt_kg": str(total_cobalt),
        "recovered_nickel_kg": str(total_nickel),
    }
    set_recycling_batch_summary_cache(batch.pk, summary)
    invalidate_recycling_batch_cache(batch.pk)
    return summary