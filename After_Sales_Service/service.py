from typing import Optional
from django.db import transaction
from django.utils import timezone

from .cache import (
    get_active_service_centers,
    get_campaign_stats_cache,
    get_vehicle_profile_cache,
    invalidate_service_center_cache,
    invalidate_vehicle_profile_cache,
)
from .models import (
    DeliveredVehicleRegistry,
    RepairOrder,
    ServiceCenter,
    ServiceTicket,
    VehicleCampaignExecution,
)
from .tasks import (
    apply_campaign_completion_task,
    dispatch_critical_ticket_alert_task,
    recalculate_campaign_progress_task,
    sync_vehicle_and_claim_on_ro_closed_task,
)


def list_active_service_centers_cached():
    return get_active_service_centers()


def get_vehicle_service_summary(vehicle_id: int) -> Optional[dict]:
    return get_vehicle_profile_cache(vehicle_id)


def get_campaign_progress_summary(campaign_id: int) -> Optional[dict]:
    return get_campaign_stats_cache(campaign_id)


def create_service_ticket_service(ticket: ServiceTicket) -> ServiceTicket:
    with transaction.atomic():
        ticket.save()
        if ticket.priority == ServiceTicket.Priority.CRITICAL_HV or ticket.channel == ServiceTicket.Channel.TELEMATICS_ALERT:
            transaction.on_commit(
                lambda: dispatch_critical_ticket_alert_task.delay(ticket.pk)
            )
    return ticket


def close_repair_order_service(repair_order: RepairOrder) -> RepairOrder:
    with transaction.atomic():
        repair_order.status = RepairOrder.Status.CLOSED
        if not repair_order.closed_at:
            repair_order.closed_at = timezone.now()
        repair_order.save(update_fields=["status", "closed_at", "updated_at"])

        transaction.on_commit(
            lambda: sync_vehicle_and_claim_on_ro_closed_task.delay(repair_order.pk)
        )
    return repair_order


def update_campaign_execution_status_service(
    execution: VehicleCampaignExecution,
    new_status: str,
    notes: str = "",
) -> VehicleCampaignExecution:
    with transaction.atomic():
        execution.status = new_status
        if notes:
            execution.notes = notes
        if new_status == VehicleCampaignExecution.ExecutionStatus.COMPLETED and not execution.completed_at:
            execution.completed_at = timezone.now()
        execution.save()

        invalidate_vehicle_profile_cache(execution.vehicle_id)
        transaction.on_commit(
            lambda: apply_campaign_completion_task.delay(execution.pk)
        )
        transaction.on_commit(
            lambda: recalculate_campaign_progress_task.delay(execution.campaign_id)
        )
    return execution


def save_service_center_service(center: ServiceCenter) -> ServiceCenter:
    center.save()
    invalidate_service_center_cache(center.pk)
    return center

# THIS FOR THE REST  API  BY  DJANGO NINJA
