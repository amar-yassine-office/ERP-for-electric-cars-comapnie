from decimal import Decimal
from typing import Any, Optional
from django.core.cache import cache

from .models import (
    BatteryHealthAssessment,
    BatteryReconditioningOrder,
    BatteryRecyclingBatch,
    BatteryRecyclingItem,
)

BATTERY_LIFECYCLE_KEY_PREFIX = "battery_lifecycle:unit:v1"
RECYCLING_BATCH_KEY_PREFIX = "battery_lifecycle:recycling_batch:v1"

DEFAULT_TTL_SECONDS = 60 * 15  # 15 minutes


def _battery_lifecycle_key(battery_unit_id: int) -> str:
    return f"{BATTERY_LIFECYCLE_KEY_PREFIX}:{battery_unit_id}"


def _recycling_batch_key(batch_id: int) -> str:
    return f"{RECYCLING_BATCH_KEY_PREFIX}:{batch_id}"


def get_battery_lifecycle_cache(battery_unit_id: int) -> Optional[dict[str, Any]]:
    key = _battery_lifecycle_key(battery_unit_id)
    cached = cache.get(key)
    if cached is not None:
        return cached

    latest_assessment = (
        BatteryHealthAssessment.objects.filter(battery_unit_id=battery_unit_id)
        .order_by("-assessed_at", "-assessment_number")
        .first()
    )
    active_orders = list(
        BatteryReconditioningOrder.objects.filter(battery_unit_id=battery_unit_id)
        .exclude(
            status__in=[
                BatteryReconditioningOrder.Status.COMPLETED,
                BatteryReconditioningOrder.Status.CANCELLED,
            ]
        )
        .values("id", "order_number", "purpose", "status")
    )

    data = {
        "battery_unit_id": battery_unit_id,
        "latest_assessment": (
            {
                "id": latest_assessment.pk,
                "assessment_number": latest_assessment.assessment_number,
                "measured_soh_pct": str(latest_assessment.measured_soh_pct),
                "cell_imbalance_mv": latest_assessment.cell_imbalance_mv,
                "thermal_runaway_risk_flag": latest_assessment.thermal_runaway_risk_flag,
                "recommended_path": latest_assessment.recommended_path,
                "assessed_at": latest_assessment.assessed_at.isoformat(),
            }
            if latest_assessment
            else None
        ),
        "active_reconditioning_orders": active_orders,
    }
    cache.set(key, data, timeout=DEFAULT_TTL_SECONDS)
    return data


def invalidate_battery_lifecycle_cache(battery_unit_id: int) -> None:
    cache.delete(_battery_lifecycle_key(battery_unit_id))


def get_recycling_batch_summary_cache(batch_id: int) -> Optional[dict[str, Any]]:
    key = _recycling_batch_key(batch_id)
    cached = cache.get(key)
    if cached is not None:
        return cached

    batch = BatteryRecyclingBatch.objects.filter(pk=batch_id).first()
    if not batch:
        return None

    items_qs = BatteryRecyclingItem.objects.filter(recycling_batch=batch)
    agg = items_qs.aggregate(
        total_weight=Sum("unit_weight_kg"),
        total_lithium=Sum("recovered_lithium_kg"),
        total_cobalt=Sum("recovered_cobalt_kg"),
        total_nickel=Sum("recovered_nickel_kg"),
    )

    summary = {
        "batch_id": batch.pk,
        "batch_number": batch.batch_number,
        "status": batch.status,
        "items_count": items_qs.count(),
        "processed_items_count": items_qs.filter(is_processed=True).count(),
        "total_gross_weight_kg": str((agg["total_weight"] or Decimal("0.00")).quantize(Decimal("0.01"))),
        "recovered_lithium_kg": str((agg["total_lithium"] or Decimal("0.000")).quantize(Decimal("0.001"))),
        "recovered_cobalt_kg": str((agg["total_cobalt"] or Decimal("0.000")).quantize(Decimal("0.001"))),
        "recovered_nickel_kg": str((agg["total_nickel"] or Decimal("0.000")).quantize(Decimal("0.001"))),
    }
    cache.set(key, summary, timeout=DEFAULT_TTL_SECONDS)
    return summary


def set_recycling_batch_summary_cache(batch_id: int, summary: dict[str, Any]) -> None:
    cache.set(_recycling_batch_key(batch_id), summary, timeout=DEFAULT_TTL_SECONDS)


def invalidate_recycling_batch_cache(batch_id: int) -> None:
    cache.delete(_recycling_batch_key(batch_id))