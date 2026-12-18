"""Service layer for Vehicle Software and OTA Updates."""

from typing import Optional
from django.db import transaction
from django.utils import timezone

from .cache import (
    get_ecu_catalog_cache,
    get_ota_campaign_summary_cache,
    get_ota_overview_cache,
    invalidate_ecu_catalog_cache,
    invalidate_ota_campaign_cache,
    invalidate_ota_overview_cache,
)
from .models import (
    ECUModule,
    FirmwareRelease,
    OTACampaign,
    VehicleOTAInstallation,
)
from .tasks import (
    handle_ota_installation_state_task,
    recalculate_ota_campaign_summary_task,
    refresh_ota_caches_task,
    sync_firmware_release_state_task,
)


def get_ecu_catalog_summary() -> dict:
    """Return cached active ECU modules and firmware releases."""
    return get_ecu_catalog_cache()


def get_ota_overview_summary() -> dict:
    """Return cached OTA overview counters."""
    return get_ota_overview_cache()


def get_ota_campaign_summary(campaign_id: int) -> Optional[dict]:
    """Return cached rollout summary for an OTACampaign."""
    return get_ota_campaign_summary_cache(campaign_id)


def save_ecu_module_service(ecu: ECUModule) -> ECUModule:
    """Save an ECUModule and refresh ECU catalog and OTA overview caches."""
    ecu.save()
    invalidate_ecu_catalog_cache()
    invalidate_ota_overview_cache()
    transaction.on_commit(lambda: refresh_ota_caches_task.delay())
    return ecu


def save_firmware_release_service(release: FirmwareRelease) -> FirmwareRelease:
    """Save a FirmwareRelease and sync release timestamp/caches asynchronously."""
    with transaction.atomic():
        if (
            release.stage
            in (
                FirmwareRelease.ReleaseStage.RELEASE_CANDIDATE,
                FirmwareRelease.ReleaseStage.PRODUCTION,
            )
            and not release.approved_by
        ):
            pass
        release.save()
        invalidate_ecu_catalog_cache()
        invalidate_ota_overview_cache()
        transaction.on_commit(
            lambda: sync_firmware_release_state_task.delay(release.pk)
        )
    return release


def save_ota_campaign_service(campaign: OTACampaign) -> OTACampaign:
    """Save an OTACampaign and recalculate campaign summary in background."""
    with transaction.atomic():
        if campaign.status == OTACampaign.Status.ACTIVE and not campaign.start_at:
            campaign.start_at = timezone.now()
        if campaign.status == OTACampaign.Status.COMPLETED and not campaign.end_at:
            campaign.end_at = timezone.now()
        campaign.save()

        invalidate_ota_campaign_cache(campaign.pk)
        invalidate_ota_overview_cache()
        transaction.on_commit(
            lambda: recalculate_ota_campaign_summary_task.delay(campaign.pk)
        )
    return campaign


def upsert_vehicle_ota_installation_service(
    installation: VehicleOTAInstallation,
) -> VehicleOTAInstallation:
    """Save a VehicleOTAInstallation and process state transitions/metrics asynchronously."""
    with transaction.atomic():
        if (
            installation.status
            in (
                VehicleOTAInstallation.InstallStatus.DOWNLOADING,
                VehicleOTAInstallation.InstallStatus.INSTALLING,
            )
            and not installation.started_at
        ):
            installation.started_at = timezone.now()
        installation.save()

        invalidate_ota_campaign_cache(installation.campaign.id)
        invalidate_ota_overview_cache()
        transaction.on_commit(
            lambda: handle_ota_installation_state_task.delay(installation.pk)
        )
    return installation

# THIS FOR THE SERVICES FOR THE REST  API  BY  DJANGO  NINJA
from datetime import datetime
from typing import Optional
from django.shortcuts import get_object_or_404

from After_Sales_Service.models import DeliveredVehicleRegistry
from Product_Engineering.models import VehicleProgram
from .cache import invalidate_ota_campaign_cache
from .models import (
    ECUModule,
    FirmwareRelease,
    OTACampaign,
    VehicleOTAInstallation,
)


def create_ecu_module_service(data: dict) -> ECUModule:
    program = None
    if data.get("program_id") is not None:
        program = get_object_or_404(VehicleProgram, pk=data["program_id"])

    ecu = ECUModule(
        code=data["code"],
        name=data["name"],
        domain=data.get("domain", ECUModule.Domain.POWERTRAIN_BMS),
        program=program,
        hardware_version=data.get("hardware_version", ""),
        supports_ab_rollback=data.get("supports_ab_rollback", True),
        is_safety_critical=data.get("is_safety_critical", False),
        is_active=data.get("is_active", True),
    )
    return save_ecu_module_service(ecu)


def create_firmware_release_service(data: dict, user=None) -> FirmwareRelease:
    ecu = get_object_or_404(ECUModule, pk=data["ecu_module_id"])
    stage = data.get("stage", FirmwareRelease.ReleaseStage.DEV)
    approved_by = (
        user
        if (
            user is not None
            and getattr(user, "is_authenticated", False)
            and stage
            in (
                FirmwareRelease.ReleaseStage.RELEASE_CANDIDATE,
                FirmwareRelease.ReleaseStage.PRODUCTION,
            )
        )
        else None
    )
    release = FirmwareRelease(
        ecu_module=ecu,
        version=data["version"],
        build_number=data.get("build_number", ""),
        stage=stage,
        artifact_uri=data.get("artifact_uri", ""),
        sha256_checksum=data.get("sha256_checksum", ""),
        requires_vehicle_parked=data.get("requires_vehicle_parked", True),
        min_battery_soc_pct=data.get("min_battery_soc_pct", 30),
        estimated_install_minutes=data.get("estimated_install_minutes", 15),
        release_notes=data.get("release_notes", ""),
        approved_by=approved_by,
    )
    return save_firmware_release_service(release)


def create_ota_campaign_service(data: dict, user=None) -> OTACampaign:
    program = get_object_or_404(VehicleProgram, pk=data["program_id"])
    release_ids = data.get("firmware_release_ids") or []
    releases = list(FirmwareRelease.objects.filter(pk__in=release_ids))

    created_by = user if (user is not None and getattr(user, "is_authenticated", False)) else None
    campaign = OTACampaign(
        campaign_code=data["campaign_code"],
        name=data["name"],
        program=program,
        rollout_ring=data.get("rollout_ring", OTACampaign.RolloutRing.CANARY),
        status=data.get("status", OTACampaign.Status.DRAFT),
        mandatory_update=data.get("mandatory_update", False),
        start_at=data.get("start_at"),
        end_at=data.get("end_at"),
        release_summary=data.get("release_summary", ""),
        created_by=created_by,
    )
    saved = save_ota_campaign_service(campaign)
    if releases:
        saved.firmware_releases.set(releases)
        invalidate_ota_campaign_cache(saved.pk)
    return saved


def create_vehicle_ota_installation_service(data: dict) -> VehicleOTAInstallation:
    campaign = get_object_or_404(OTACampaign, pk=data["campaign_id"])
    vehicle = get_object_or_404(DeliveredVehicleRegistry, pk=data["vehicle_id"])
    release = get_object_or_404(FirmwareRelease, pk=data["firmware_release_id"])

    installation = VehicleOTAInstallation(
        campaign=campaign,
        vehicle=vehicle,
        firmware_release=release,
        previous_firmware_version=data.get("previous_firmware_version", ""),
        status=data.get("status", VehicleOTAInstallation.InstallStatus.QUEUED),
        progress_pct=data.get("progress_pct", 0),
        error_code=data.get("error_code", ""),
        diagnostic_log=data.get("diagnostic_log", ""),
    )
    return upsert_vehicle_ota_installation_service(installation)


def update_vehicle_ota_installation_progress_service(
    installation_id: int,
    status: str,
    progress_pct: int,
    error_code: str = "",
    diagnostic_log: str = "",
    completed_at: Optional[datetime] = None,
) -> VehicleOTAInstallation:
    installation = get_object_or_404(VehicleOTAInstallation, pk=installation_id)
    installation.status = status
    installation.progress_pct = progress_pct
    if error_code:
        installation.error_code = error_code
    if diagnostic_log:
        installation.diagnostic_log = diagnostic_log
    if completed_at is not None:
        installation.completed_at = completed_at
    return upsert_vehicle_ota_installation_service(installation)