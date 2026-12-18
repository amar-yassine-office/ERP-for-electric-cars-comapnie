from decimal import Decimal
from django.db import transaction
from django.db.models import F, Sum
from django.utils import timezone
from celery import shared_task

from .models import (
    DeliveredVehicleRegistry,
    RecallAndOTACampaign,
    RepairOrder,
    ServiceCenter,
    ServicePartUsage,
    ServiceTicket,
    VehicleCampaignExecution,
    WarrantyClaim,
)
from .cache import (
    invalidate_campaign_stats_cache,
    invalidate_service_center_cache,
    invalidate_vehicle_profile_cache,
)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def dispatch_critical_ticket_alert_task(self, ticket_id: int) -> None:
    """Send urgent alert for CRITICAL_HV or TELEMATICS tickets."""
    ticket = (
        ServiceTicket.objects.select_related("vehicle", "customer", "preferred_service_center")
        .filter(pk=ticket_id)
        .first()
    )
    if not ticket:
        return

    if ticket.priority == ServiceTicket.Priority.CRITICAL_HV or ticket.channel == ServiceTicket.Channel.TELEMATICS_ALERT:
        # Hook notification / webhook / SMS / email dispatch here
        pass


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def sync_vehicle_and_claim_on_ro_closed_task(self, repair_order_id: int) -> None:
    """Sync vehicle odometer/SoH/status and refresh warranty claim totals when RO closes."""
    with transaction.atomic():
        ro = (
            RepairOrder.objects.select_for_update()
            .select_related("vehicle", "service_center")
            .prefetch_related("part_usages")
            .filter(pk=repair_order_id)
            .first()
        )
        if not ro:
            return

        vehicle = ro.vehicle
        updates = {}
        if ro.odometer_in_km > vehicle.current_odometer_km:
            updates["current_odometer_km"] = ro.odometer_in_km
        if ro.battery_soh_in_pct is not None:
            updates["latest_battery_soh_pct"] = ro.battery_soh_in_pct
        if vehicle.status == DeliveredVehicleRegistry.LifecycleStatus.IN_SERVICE_BAY and ro.status in (
            RepairOrder.Status.COMPLETED,
            RepairOrder.Status.CLOSED,
        ):
            has_open_recall = VehicleCampaignExecution.objects.filter(
                vehicle=vehicle,
                campaign__campaign_type=RecallAndOTACampaign.CampaignType.SAFETY_RECALL,
            ).exclude(status=VehicleCampaignExecution.ExecutionStatus.COMPLETED).exists()
            updates["status"] = (
                DeliveredVehicleRegistry.LifecycleStatus.RECALL_PENDING
                if has_open_recall
                else DeliveredVehicleRegistry.LifecycleStatus.ACTIVE
            )

        if updates:
            DeliveredVehicleRegistry.objects.filter(pk=vehicle.pk).update(**updates)

        if ro.repair_type == RepairOrder.RepairType.WARRANTY:
            warranty_parts_total = (
                ro.part_usages.filter(is_warranty_covered=True).aggregate(
                    total=Sum(F("quantity_used") * F("unit_price"))
                )["total"]
                or Decimal("0.00")
            ).quantize(Decimal("0.01"))

            WarrantyClaim.objects.filter(repair_order=ro).update(
                claimed_parts_amount=warranty_parts_total,
                claimed_labor_amount=ro.total_labor_cost,
            )

    invalidate_vehicle_profile_cache(vehicle.pk)
    invalidate_service_center_cache(ro.service_center_id)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def apply_campaign_completion_task(self, execution_id: int) -> None:
    """Update installed firmware version and vehicle recall status on campaign completion."""
    execution = (
        VehicleCampaignExecution.objects.select_related("campaign", "vehicle")
        .filter(pk=execution_id)
        .first()
    )
    if not execution:
        return

    campaign = execution.campaign
    vehicle = execution.vehicle

    if execution.status == VehicleCampaignExecution.ExecutionStatus.COMPLETED:
        if not execution.completed_at:
            execution.completed_at = timezone.now()
            execution.save(update_fields=["completed_at", "updated_at"])

        if campaign.target_firmware_version:
            DeliveredVehicleRegistry.objects.filter(pk=vehicle.pk).update(
                installed_firmware_version=campaign.target_firmware_version
            )

        still_has_pending_recall = VehicleCampaignExecution.objects.filter(
            vehicle=vehicle,
            campaign__campaign_type=RecallAndOTACampaign.CampaignType.SAFETY_RECALL,
        ).exclude(status=VehicleCampaignExecution.ExecutionStatus.COMPLETED).exists()

        if vehicle.status == DeliveredVehicleRegistry.LifecycleStatus.RECALL_PENDING and not still_has_pending_recall:
            DeliveredVehicleRegistry.objects.filter(pk=vehicle.pk).update(
                status=DeliveredVehicleRegistry.LifecycleStatus.ACTIVE
            )

    invalidate_campaign_stats_cache(campaign.pk)
    invalidate_vehicle_profile_cache(vehicle.pk)


@shared_task
def recalculate_campaign_progress_task(campaign_id: int) -> dict:
    """Compute aggregate completion metrics for a Recall/OTA campaign and cache them."""
    from .cache import set_campaign_stats_cache

    campaign = RecallAndOTACampaign.objects.filter(pk=campaign_id).first()
    if not campaign:
        return {}

    qs = VehicleCampaignExecution.objects.filter(campaign=campaign)
    total = qs.count()
    completed = qs.filter(status=VehicleCampaignExecution.ExecutionStatus.COMPLETED).count()
    downloading = qs.filter(status=VehicleCampaignExecution.ExecutionStatus.DOWNLOADING).count()
    failed = qs.filter(status=VehicleCampaignExecution.ExecutionStatus.FAILED).count()
    pending = qs.filter(status=VehicleCampaignExecution.ExecutionStatus.PENDING).count()

    completion_pct = round((completed / total) * 100, 2) if total else 0.0
    stats = {
        "campaign_id": campaign.pk,
        "campaign_code": campaign.campaign_code,
        "total": total,
        "completed": completed,
        "downloading": downloading,
        "failed": failed,
        "pending": pending,
        "completion_pct": completion_pct,
    }
    set_campaign_stats_cache(campaign.pk, stats)
    return stats