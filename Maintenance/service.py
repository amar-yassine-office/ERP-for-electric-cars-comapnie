from typing import Optional
from django.db import transaction
from django.utils import timezone

from .cache import (
    get_asset_maintenance_cache,
    get_maintenance_overview_cache,
    get_work_order_cost_summary_cache,
    invalidate_asset_maintenance_cache,
    invalidate_maintenance_overview_cache,
    invalidate_work_order_cost_cache,
)
from .models import (
    MaintenancePartUsage,
    MaintenancePlan,
    MaintenanceWorkOrder,
    PlantAsset,
)
from .tasks import (
    dispatch_emergency_maintenance_alert_task,
    finalize_maintenance_work_order_task,
    refresh_maintenance_overview_cache_task,
)


def get_maintenance_overview_summary() -> dict:
    return get_maintenance_overview_cache()


def get_asset_maintenance_summary(asset_id: int) -> Optional[dict]:
    return get_asset_maintenance_cache(asset_id)


def get_work_order_cost_summary(work_order_id: int) -> Optional[dict]:
    return get_work_order_cost_summary_cache(work_order_id)


def save_plant_asset_service(asset: PlantAsset) -> PlantAsset:
    asset.save()
    invalidate_asset_maintenance_cache(asset.pk)
    invalidate_maintenance_overview_cache()
    return asset


def save_maintenance_plan_service(plan: MaintenancePlan) -> MaintenancePlan:
    plan.save()
    invalidate_asset_maintenance_cache(plan.asset.id)
    invalidate_maintenance_overview_cache()
    return plan


def create_maintenance_work_order_service(
    wo: MaintenanceWorkOrder,
) -> MaintenanceWorkOrder:
    with transaction.atomic():
        wo.save()
        invalidate_asset_maintenance_cache(wo.asset.id)
        invalidate_maintenance_overview_cache()

        if (
            wo.priority == MaintenanceWorkOrder.Priority.EMERGENCY
            or wo.maintenance_type == MaintenanceWorkOrder.MaintenanceType.CORRECTIVE
        ):
            transaction.on_commit(
                lambda: dispatch_emergency_maintenance_alert_task.delay(wo.pk)
            )
    return wo


def start_maintenance_work_order_service(
    wo: MaintenanceWorkOrder,
) -> MaintenanceWorkOrder:
    with transaction.atomic():
        wo.status = MaintenanceWorkOrder.Status.IN_PROGRESS
        if not wo.started_at:
            wo.started_at = timezone.now()
        wo.save(update_fields=["status", "started_at", "updated_at"])

        PlantAsset.objects.filter(pk=wo.asset.id).update(
            status=PlantAsset.Status.IN_MAINTENANCE
        )
        invalidate_asset_maintenance_cache(wo.asset.id)
        invalidate_maintenance_overview_cache()
    return wo


def record_maintenance_part_usage_service(
    usage: MaintenancePartUsage,
) -> MaintenancePartUsage:
    with transaction.atomic():
        usage.save()
        invalidate_work_order_cost_cache(usage.work_order.id)
        transaction.on_commit(
            lambda: finalize_maintenance_work_order_task.delay(usage.work_order.id)
        )
    return usage


def complete_maintenance_work_order_service(
    wo: MaintenanceWorkOrder,
    work_performed: str = "",
    root_cause_notes: str = "",
) -> MaintenanceWorkOrder:
    with transaction.atomic():
        wo.status = MaintenanceWorkOrder.Status.COMPLETED
        if not wo.completed_at:
            wo.completed_at = timezone.now()
        if work_performed:
            wo.work_performed = work_performed
        if root_cause_notes:
            wo.root_cause_notes = root_cause_notes
        wo.save(
            update_fields=[
                "status",
                "completed_at",
                "work_performed",
                "root_cause_notes",
                "updated_at",
            ]
        )

        invalidate_asset_maintenance_cache(wo.asset.id)
        invalidate_work_order_cost_cache(wo.pk)
        invalidate_maintenance_overview_cache()
        transaction.on_commit(
            lambda: finalize_maintenance_work_order_task.delay(wo.pk)
        )
    return wo