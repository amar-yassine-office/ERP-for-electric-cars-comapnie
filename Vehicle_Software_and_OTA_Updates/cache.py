"""Redis cache helpers for Vehicle Software and OTA Updates."""

from decimal import Decimal
from typing import Any, Optional
from django.core.cache import cache

from .models import (
    ECUModule,
    FirmwareRelease,
    OTACampaign,
    VehicleOTAInstallation,
)

ECU_CATALOG_KEY = "vehicle_ota:ecu_firmware_catalog:v1"
OTA_OVERVIEW_KEY = "vehicle_ota:overview:v1"
CAMPAIGN_SUMMARY_KEY_PREFIX = "vehicle_ota:campaign_summary:v1"

DEFAULT_TTL_SECONDS = 60 * 15  # 15 minutes
LONG_TTL_SECONDS = 60 * 60    # 1 hour


def _campaign_summary_key(campaign_id: int) -> str:
    return f"{CAMPAIGN_SUMMARY_KEY_PREFIX}:{campaign_id}"


def get_ecu_catalog_cache() -> dict[str, Any]:
    """Return cached active ECU modules and available firmware releases."""
    cached = cache.get(ECU_CATALOG_KEY)
    if cached is not None:
        return cached

    ecus = list(
        ECUModule.objects.filter(is_active=True).values(
            "id",
            "code",
            "name",
            "domain",
            "program_id",
            "hardware_version",
            "supports_ab_rollback",
            "is_safety_critical",
        )
    )
    releases = list(
        FirmwareRelease.objects.exclude(
            stage=FirmwareRelease.ReleaseStage.DEPRECATED
        ).values(
            "id",
            "ecu_module_id",
            "version",
            "build_number",
            "stage",
            "sha256_checksum",
            "requires_vehicle_parked",
            "min_battery_soc_pct",
            "estimated_install_minutes",
        )
    )

    catalog = {
        "ecus_count": len(ecus),
        "ecus": ecus,
        "active_releases_count": len(releases),
        "releases": releases,
    }
    cache.set(ECU_CATALOG_KEY, catalog, timeout=LONG_TTL_SECONDS)
    return catalog


def invalidate_ecu_catalog_cache() -> None:
    """Delete cached ECU and firmware release catalog."""
    cache.delete(ECU_CATALOG_KEY)


def get_ota_overview_cache() -> dict[str, Any]:
    """Return cached high-level summary of ECUs, firmware releases, campaigns, and installs."""
    cached = cache.get(OTA_OVERVIEW_KEY)
    if cached is not None:
        return cached

    ecus = ECUModule.objects.all()
    releases = FirmwareRelease.objects.all()
    campaigns = OTACampaign.objects.all()
    installations = VehicleOTAInstallation.objects.all()

    overview = {
        "ecus": {
            "total": ecus.count(),
            "active": ecus.filter(is_active=True).count(),
            "safety_critical": ecus.filter(is_safety_critical=True).count(),
        },
        "firmware_releases": {
            "total": releases.count(),
            "production": releases.filter(stage=FirmwareRelease.ReleaseStage.PRODUCTION).count(),
            "release_candidate": releases.filter(
                stage=FirmwareRelease.ReleaseStage.RELEASE_CANDIDATE
            ).count(),
        },
        "campaigns": {
            "total": campaigns.count(),
            "active": campaigns.filter(status=OTACampaign.Status.ACTIVE).count(),
            "paused": campaigns.filter(status=OTACampaign.Status.PAUSED).count(),
            "completed": campaigns.filter(status=OTACampaign.Status.COMPLETED).count(),
        },
        "installations": {
            "total": installations.count(),
            "queued": installations.filter(
                status=VehicleOTAInstallation.InstallStatus.QUEUED
            ).count(),
            "in_progress": installations.filter(
                status__in=[
                    VehicleOTAInstallation.InstallStatus.DOWNLOADING,
                    VehicleOTAInstallation.InstallStatus.INSTALLING,
                ]
            ).count(),
            "installed": installations.filter(
                status=VehicleOTAInstallation.InstallStatus.INSTALLED
            ).count(),
            "failed": installations.filter(
                status=VehicleOTAInstallation.InstallStatus.FAILED
            ).count(),
            "rolled_back": installations.filter(
                status=VehicleOTAInstallation.InstallStatus.ROLLED_BACK
            ).count(),
        },
    }
    cache.set(OTA_OVERVIEW_KEY, overview, timeout=DEFAULT_TTL_SECONDS)
    return overview


def invalidate_ota_overview_cache() -> None:
    """Delete cached OTA overview."""
    cache.delete(OTA_OVERVIEW_KEY)


def get_ota_campaign_summary_cache(campaign_id: int) -> Optional[dict[str, Any]]:
    """Return cached rollout progress and failure/rollback metrics for an OTACampaign."""
    key = _campaign_summary_key(campaign_id)
    cached = cache.get(key)
    if cached is not None:
        return cached

    campaign = (
        OTACampaign.objects.prefetch_related("installations")
        .filter(pk=campaign_id)
        .first()
    )
    if not campaign:
        return None

    installations = list(campaign.installations.all())
    total = len(installations)
    failed = sum(
        1 for i in installations if i.status == VehicleOTAInstallation.InstallStatus.FAILED
    )
    rolled_back = sum(
        1 for i in installations if i.status == VehicleOTAInstallation.InstallStatus.ROLLED_BACK
    )
    unhealthy = failed + rolled_back
    failure_rate_pct = (
        round(float((Decimal(unhealthy) / Decimal(total)) * Decimal("100.00")), 2)
        if total > 0
        else 0.0
    )

    summary = {
        "campaign_id": campaign.pk,
        "campaign_code": campaign.campaign_code,
        "rollout_ring": campaign.rollout_ring,
        "status": campaign.status,
        "mandatory_update": campaign.mandatory_update,
        "total_installations": total,
        "queued_count": sum(
            1 for i in installations if i.status == VehicleOTAInstallation.InstallStatus.QUEUED
        ),
        "in_progress_count": sum(
            1
            for i in installations
            if i.status
            in (
                VehicleOTAInstallation.InstallStatus.DOWNLOADING,
                VehicleOTAInstallation.InstallStatus.INSTALLING,
            )
        ),
        "installed_count": sum(
            1 for i in installations if i.status == VehicleOTAInstallation.InstallStatus.INSTALLED
        ),
        "failed_count": failed,
        "rolled_back_count": rolled_back,
        "failure_and_rollback_rate_pct": failure_rate_pct,
    }
    cache.set(key, summary, timeout=DEFAULT_TTL_SECONDS)
    return summary


def set_ota_campaign_summary_cache(campaign_id: int, summary: dict[str, Any]) -> None:
    """Store computed OTACampaign summary in Redis cache."""
    cache.set(_campaign_summary_key(campaign_id), summary, timeout=DEFAULT_TTL_SECONDS)


def invalidate_ota_campaign_cache(campaign_id: int) -> None:
    """Delete cached OTACampaign summary."""
    cache.delete(_campaign_summary_key(campaign_id))