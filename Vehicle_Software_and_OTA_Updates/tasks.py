"""Celery tasks for Vehicle Software and OTA Updates (ECU, Firmware, Campaigns, Rollouts)."""

from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from celery import shared_task

from .cache import (
    invalidate_ecu_catalog_cache,
    invalidate_ota_campaign_cache,
    invalidate_ota_overview_cache,
    set_ota_campaign_summary_cache,
)
from .models import (
    FirmwareRelease,
    OTACampaign,
    VehicleOTAInstallation,
)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def recalculate_ota_campaign_summary_task(self, campaign_id: int) -> dict:
    """Aggregate installation counts, failure/rollback rates, and pause campaign if needed."""
    with transaction.atomic():
        campaign = (
            OTACampaign.objects.select_for_update()
            .prefetch_related("installations")
            .filter(pk=campaign_id)
            .first()
        )
        if not campaign:
            return {}

        installations = list(campaign.installations.all())
        total = len(installations)
        queued = sum(
            1 for i in installations if i.status == VehicleOTAInstallation.InstallStatus.QUEUED
        )
        in_progress = sum(
            1
            for i in installations
            if i.status
            in (
                VehicleOTAInstallation.InstallStatus.DOWNLOADING,
                VehicleOTAInstallation.InstallStatus.INSTALLING,
            )
        )
        installed = sum(
            1 for i in installations if i.status == VehicleOTAInstallation.InstallStatus.INSTALLED
        )
        failed = sum(
            1 for i in installations if i.status == VehicleOTAInstallation.InstallStatus.FAILED
        )
        rolled_back = sum(
            1 for i in installations if i.status == VehicleOTAInstallation.InstallStatus.ROLLED_BACK
        )

        unhealthy_count = failed + rolled_back
        failure_rate_pct = (
            round(float((Decimal(unhealthy_count) / Decimal(total)) * Decimal("100.00")), 2)
            if total > 0
            else 0.0
        )

        # Auto-pause active campaign if failure + rollback rate hits >= 15% after at least 5 attempts
        if (
            campaign.status == OTACampaign.Status.ACTIVE
            and total >= 5
            and failure_rate_pct >= 15.0
        ):
            OTACampaign.objects.filter(pk=campaign.pk).update(
                status=OTACampaign.Status.PAUSED
            )
            campaign.status = OTACampaign.Status.PAUSED

    summary = {
        "campaign_id": campaign.pk,
        "campaign_code": campaign.campaign_code,
        "rollout_ring": campaign.rollout_ring,
        "status": campaign.status,
        "mandatory_update": campaign.mandatory_update,
        "total_installations": total,
        "queued_count": queued,
        "in_progress_count": in_progress,
        "installed_count": installed,
        "failed_count": failed,
        "rolled_back_count": rolled_back,
        "failure_and_rollback_rate_pct": failure_rate_pct,
    }
    set_ota_campaign_summary_cache(campaign.pk, summary)
    invalidate_ota_overview_cache()
    return summary


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def handle_ota_installation_state_task(self, installation_id: int) -> None:
    """Normalize progress_pct/completed_at on terminal OTA states and refresh campaign stats."""
    with transaction.atomic():
        inst = (
            VehicleOTAInstallation.objects.select_for_update()
            .select_related("campaign", "firmware_release__ecu_module")
            .filter(pk=installation_id)
            .first()
        )
        if not inst:
            return

        updates = {}
        if inst.status == VehicleOTAInstallation.InstallStatus.INSTALLED:
            if inst.progress_pct != 100:
                updates["progress_pct"] = 100
            if not inst.completed_at:
                updates["completed_at"] = timezone.now()
        elif inst.status in (
            VehicleOTAInstallation.InstallStatus.FAILED,
            VehicleOTAInstallation.InstallStatus.ROLLED_BACK,
        ):
            if not inst.completed_at:
                updates["completed_at"] = timezone.now()
            if inst.firmware_release.ecu_module.is_safety_critical:
                # Hook safety-critical ECU OTA failure/rollback alert here
                pass

        if updates:
            VehicleOTAInstallation.objects.filter(pk=inst.pk).update(**updates)

        campaign_id = inst.campaign_id

    invalidate_ota_campaign_cache(campaign_id)
    invalidate_ota_overview_cache()
    recalculate_ota_campaign_summary_task.delay(campaign_id)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def sync_firmware_release_state_task(self, firmware_release_id: int) -> None:
    """Set released_at when a FirmwareRelease moves to PRODUCTION or RELEASE_CANDIDATE."""
    with transaction.atomic():
        release = (
            FirmwareRelease.objects.select_for_update()
            .filter(pk=firmware_release_id)
            .first()
        )
        if not release:
            return

        if (
            release.stage
            in (
                FirmwareRelease.ReleaseStage.RELEASE_CANDIDATE,
                FirmwareRelease.ReleaseStage.PRODUCTION,
            )
            and not release.released_at
        ):
            FirmwareRelease.objects.filter(pk=release.pk).update(released_at=timezone.now())

    invalidate_ecu_catalog_cache()
    invalidate_ota_overview_cache()


@shared_task
def refresh_ota_caches_task() -> None:
    """Refresh cached ECU/firmware catalog and OTA overview."""
    invalidate_ecu_catalog_cache()
    invalidate_ota_overview_cache()