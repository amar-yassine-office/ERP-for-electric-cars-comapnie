from decimal import Decimal
from typing import Any, Optional
from django.core.cache import cache
from django.db.models import F, Sum
from django.utils import timezone

from .models import (
    MaintenancePartUsage,
    MaintenancePlan,
    MaintenanceWorkOrder,
    PlantAsset,
)

MAINTENANCE_OVERVIEW_KEY = "maintenance:overview:v1"
ASSET_PROFILE_KEY_PREFIX = "maintenance:asset_profile:v1"
WO_COST_KEY_PREFIX = "maintenance:wo_cost:v1"

DEFAULT_TTL_SECONDS = 60 * 15  # 15 minutes


def _asset_profile_key(asset_id: int) -> str:
    return f"{ASSET_PROFILE_KEY_PREFIX}:{asset_id}"


def _wo_cost_key(work_order_id: int) -> str:
    return f"{WO_COST_KEY_PREFIX}:{work_order_id}"


def get_maintenance_overview_cache() -> dict[str, Any]:
    cached = cache.get(MAINTENANCE_OVERVIEW_KEY)
    if cached is not None:
        return cached

    today = timezone.now().date()
    assets = PlantAsset.objects.all()
    wos = MaintenanceWorkOrder.objects.exclude(
        status__in=[
            MaintenanceWorkOrder.Status.COMPLETED,
            MaintenanceWorkOrder.Status.CANCELLED,
        ]
    )
    due_plans_count = MaintenancePlan.objects.filter(
        is_active=True,
        next_due_date__isnull=False,
        next_due_date__lte=today,
    ).count()

    overview = {
        "assets": {
            "total": assets.count(),
            "operational": assets.filter(status=PlantAsset.Status.OPERATIONAL).count(),
            "down": assets.filter(status=PlantAsset.Status.DOWN).count(),
            "in_maintenance": assets.filter(status=PlantAsset.Status.IN_MAINTENANCE).count(),
        },
        "open_work_orders": {
            "total": wos.count(),
            "emergency": wos.filter(priority=MaintenanceWorkOrder.Priority.EMERGENCY).count(),
            "waiting_parts": wos.filter(status=MaintenanceWorkOrder.Status.WAITING_PARTS).count(),
        },
        "due_preventive_plans_count": due_plans_count,
    }
    cache.set(MAINTENANCE_OVERVIEW_KEY, overview, timeout=DEFAULT_TTL_SECONDS)
    return overview


def invalidate_maintenance_overview_cache() -> None:
    cache.delete(MAINTENANCE_OVERVIEW_KEY)


def get_asset_maintenance_cache(asset_id: int) -> Optional[dict[str, Any]]:
    key = _asset_profile_key(asset_id)
    cached = cache.get(key)
    if cached is not None:
        return cached

    asset = (
        PlantAsset.objects.select_related("category", "work_center", "storage_zone")
        .filter(pk=asset_id)
        .first()
    )
    if not asset:
        return None

    active_plans = list(
        MaintenancePlan.objects.filter(asset=asset, is_active=True).values(
            "id",
            "code",
            "name",
            "trigger_type",
            "interval_value",
            "last_performed_at",
            "next_due_date",
        )
    )
    open_wos = list(
        MaintenanceWorkOrder.objects.filter(asset=asset)
        .exclude(
            status__in=[
                MaintenanceWorkOrder.Status.COMPLETED,
                MaintenanceWorkOrder.Status.CANCELLED,
            ]
        )
        .values("id", "wo_number", "title", "maintenance_type", "priority", "status")
    )

    profile = {
        "asset_id": asset.pk,
        "asset_code": asset.asset_code,
        "name": asset.name,
        "category_code": asset.category.code,
        "requires_loto_procedure": asset.category.requires_loto_procedure,
        "criticality": asset.criticality,
        "status": asset.status,
        "operating_hours_total": str(asset.operating_hours_total),
        "cycle_count_total": asset.cycle_count_total,
        "active_plans": active_plans,
        "open_work_orders": open_wos,
    }
    cache.set(key, profile, timeout=DEFAULT_TTL_SECONDS)
    return profile


def invalidate_asset_maintenance_cache(asset_id: int) -> None:
    cache.delete(_asset_profile_key(asset_id))


def get_work_order_cost_summary_cache(work_order_id: int) -> Optional[dict[str, Any]]:
    key = _wo_cost_key(work_order_id)
    cached = cache.get(key)
    if cached is not None:
        return cached

    wo = MaintenanceWorkOrder.objects.filter(pk=work_order_id).first()
    if not wo:
        return None

    parts_total = (
        MaintenancePartUsage.objects.filter(work_order=wo).aggregate(
            total=Sum(F("quantity_used") * F("unit_cost"))
        )["total"]
        or Decimal("0.0000")
    ).quantize(Decimal("0.01"))

    summary = {
        "work_order_id": wo.pk,
        "wo_number": wo.wo_number,
        "status": wo.status,
        "labor_hours": str(wo.labor_hours),
        "total_parts_cost": str(parts_total),
    }
    cache.set(key, summary, timeout=DEFAULT_TTL_SECONDS)
    return summary


def set_work_order_cost_summary_cache(work_order_id: int, summary: dict[str, Any]) -> None:
    cache.set(_wo_cost_key(work_order_id), summary, timeout=DEFAULT_TTL_SECONDS)


def invalidate_work_order_cost_cache(work_order_id: int) -> None:
    cache.delete(_wo_cost_key(work_order_id))