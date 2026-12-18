from datetime import timedelta
from decimal import Decimal
from django.db import transaction
from django.db.models import F, Sum
from django.utils import timezone
from celery import shared_task

from .cache import (
    invalidate_asset_maintenance_cache,
    invalidate_maintenance_overview_cache,
    set_work_order_cost_summary_cache,
)
from .models import (
    MaintenancePartUsage,
    MaintenancePlan,
    MaintenanceWorkOrder,
    PlantAsset,
)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def dispatch_emergency_maintenance_alert_task(self, work_order_id: int) -> None:
    """Escalate EMERGENCY or safety-critical breakdown work orders and mark asset DOWN."""
    with transaction.atomic():
        wo = (
            MaintenanceWorkOrder.objects.select_for_update()
            .select_related("asset", "asset__category")
            .filter(pk=work_order_id)
            .first()
        )
        if not wo:
            return

        is_urgent = (
            wo.priority == MaintenanceWorkOrder.Priority.EMERGENCY
            or wo.asset.criticality
            in (
                PlantAsset.Criticality.HIGH,
                PlantAsset.Criticality.SAFETY_CRITICAL,
            )
        )
        if wo.maintenance_type == MaintenanceWorkOrder.MaintenanceType.CORRECTIVE and wo.status in (
            MaintenanceWorkOrder.Status.OPEN,
            MaintenanceWorkOrder.Status.ASSIGNED,
            MaintenanceWorkOrder.Status.IN_PROGRESS,
        ):
            PlantAsset.objects.filter(pk=wo.asset_id).update(
                status=PlantAsset.Status.DOWN
            )

        if is_urgent:
            # Hook maintenance / line-stop escalation alert here
            pass

    invalidate_asset_maintenance_cache(wo.asset_id)
    invalidate_maintenance_overview_cache()


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def finalize_maintenance_work_order_task(self, work_order_id: int) -> dict:
    """Restore asset status, advance preventive MaintenancePlan schedule, and cache WO parts cost."""
    with transaction.atomic():
        wo = (
            MaintenanceWorkOrder.objects.select_for_update()
            .select_related("asset", "maintenance_plan")
            .filter(pk=work_order_id)
            .first()
        )
        if not wo:
            return {}

        now = timezone.now()
        if wo.status == MaintenanceWorkOrder.Status.COMPLETED and not wo.completed_at:
            wo.completed_at = now
            wo.save(update_fields=["completed_at", "updated_at"])

        has_other_active_wos = (
            MaintenanceWorkOrder.objects.filter(asset_id=wo.asset_id)
            .exclude(pk=wo.pk)
            .filter(
                status__in=[
                    MaintenanceWorkOrder.Status.OPEN,
                    MaintenanceWorkOrder.Status.ASSIGNED,
                    MaintenanceWorkOrder.Status.IN_PROGRESS,
                    MaintenanceWorkOrder.Status.WAITING_PARTS,
                ]
            )
            .exists()
        )
        if not has_other_active_wos and wo.asset.status in (
            PlantAsset.Status.DOWN,
            PlantAsset.Status.IN_MAINTENANCE,
        ):
            PlantAsset.objects.filter(pk=wo.asset_id).update(
                status=PlantAsset.Status.OPERATIONAL
            )

        if wo.maintenance_plan_id:
            plan = MaintenancePlan.objects.select_for_update().get(pk=wo.maintenance_plan_id)
            plan_updates = {"last_performed_at": wo.completed_at or now}
            if plan.trigger_type == MaintenancePlan.TriggerType.CALENDAR_DAYS:
                days = max(1, int(plan.interval_value))
                plan_updates["next_due_date"] = (wo.completed_at or now).date() + timedelta(days=days)
            MaintenancePlan.objects.filter(pk=plan.pk).update(**plan_updates)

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
    set_work_order_cost_summary_cache(wo.pk, summary)
    invalidate_asset_maintenance_cache(wo.asset_id)
    invalidate_maintenance_overview_cache()
    return summary


@shared_task
def refresh_maintenance_overview_cache_task() -> None:
    """Refresh cached plant maintenance KPIs and asset health summary."""
    invalidate_maintenance_overview_cache()