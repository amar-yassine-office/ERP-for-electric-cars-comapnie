from typing import Any, Optional
from django.core.cache import cache

from .models import (
    DeliveredVehicleRegistry,
    RecallAndOTACampaign,
    ServiceCenter,
    VehicleCampaignExecution,
)

ACTIVE_SERVICE_CENTERS_KEY = "after_sales:active_service_centers:v1"
VEHICLE_PROFILE_KEY_PREFIX = "after_sales:vehicle_profile:v1"
CAMPAIGN_STATS_KEY_PREFIX = "after_sales:campaign_stats:v1"

DEFAULT_TTL_SECONDS = 60 * 15  # 15 minutes
LONG_TTL_SECONDS = 60 * 60    # 1 hour


def _vehicle_profile_key(vehicle_id: int) -> str:
    return f"{VEHICLE_PROFILE_KEY_PREFIX}:{vehicle_id}"


def _campaign_stats_key(campaign_id: int) -> str:
    return f"{CAMPAIGN_STATS_KEY_PREFIX}:{campaign_id}"


def get_active_service_centers() -> list[dict[str, Any]]:
    cached = cache.get(ACTIVE_SERVICE_CENTERS_KEY)
    if cached is not None:
        return cached

    centers = list(
        ServiceCenter.objects.filter(is_active=True).values(
            "id",
            "code",
            "name",
            "center_type",
            "country",
            "city",
            "hv_certified_bays",
            "spare_parts_warehouse_id",
        )
    )
    cache.set(ACTIVE_SERVICE_CENTERS_KEY, centers, timeout=LONG_TTL_SECONDS)
    return centers


def invalidate_service_center_cache(service_center_id: Optional[int] = None) -> None:
    cache.delete(ACTIVE_SERVICE_CENTERS_KEY)


def get_vehicle_profile_cache(vehicle_id: int) -> Optional[dict[str, Any]]:
    key = _vehicle_profile_key(vehicle_id)
    cached = cache.get(key)
    if cached is not None:
        return cached

    vehicle = (
        DeliveredVehicleRegistry.objects.select_related("program", "owner")
        .filter(pk=vehicle_id)
        .first()
    )
    if not vehicle:
        return None

    open_campaigns = list(
        VehicleCampaignExecution.objects.filter(vehicle=vehicle)
        .exclude(status=VehicleCampaignExecution.ExecutionStatus.COMPLETED)
        .values_list("campaign__campaign_code", flat=True)
    )

    profile = {
        "id": vehicle.pk,
        "vin": vehicle.vin,
        "status": vehicle.status,
        "current_odometer_km": vehicle.current_odometer_km,
        "latest_battery_soh_pct": (
            str(vehicle.latest_battery_soh_pct) if vehicle.latest_battery_soh_pct is not None else None
        ),
        "hv_battery_min_soh_pct": str(vehicle.hv_battery_min_soh_pct),
        "installed_firmware_version": vehicle.installed_firmware_version,
        "basic_warranty_end_date": vehicle.basic_warranty_end_date.isoformat(),
        "basic_warranty_max_km": vehicle.basic_warranty_max_km,
        "hv_battery_warranty_end_date": vehicle.hv_battery_warranty_end_date.isoformat(),
        "hv_battery_warranty_max_km": vehicle.hv_battery_warranty_max_km,
        "open_campaigns": open_campaigns,
    }
    cache.set(key, profile, timeout=DEFAULT_TTL_SECONDS)
    return profile


def invalidate_vehicle_profile_cache(vehicle_id: int) -> None:
    cache.delete(_vehicle_profile_key(vehicle_id))


def get_campaign_stats_cache(campaign_id: int) -> Optional[dict[str, Any]]:
    cached = cache.get(_campaign_stats_key(campaign_id))
    if cached is not None:
        return cached

    campaign = RecallAndOTACampaign.objects.filter(pk=campaign_id).first()
    if not campaign:
        return None

    qs = VehicleCampaignExecution.objects.filter(campaign=campaign)
    total = qs.count()
    completed = qs.filter(status=VehicleCampaignExecution.ExecutionStatus.COMPLETED).count()
    stats = {
        "campaign_id": campaign.pk,
        "campaign_code": campaign.campaign_code,
        "total": total,
        "completed": completed,
        "completion_pct": round((completed / total) * 100, 2) if total else 0.0,
    }
    cache.set(_campaign_stats_key(campaign_id), stats, timeout=DEFAULT_TTL_SECONDS)
    return stats


def set_campaign_stats_cache(campaign_id: int, stats: dict[str, Any]) -> None:
    cache.set(_campaign_stats_key(campaign_id), stats, timeout=DEFAULT_TTL_SECONDS)


def invalidate_campaign_stats_cache(campaign_id: int) -> None:
    cache.delete(_campaign_stats_key(campaign_id))