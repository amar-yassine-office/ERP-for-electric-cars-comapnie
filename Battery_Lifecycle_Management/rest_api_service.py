from typing import List, Optional
from django.shortcuts import get_object_or_404
from django.utils import timezone

from .models import (
    BatteryHealthAssessment,
    BatteryReconditioningOrder,
    BatteryRecyclingBatch,
    BatteryRecyclingItem,
)
from .schema import (
    BatteryHealthAssessmentIn,
    BatteryHealthAssessmentPatch,
    BatteryReconditioningOrderIn,
    BatteryReconditioningOrderPatch,
    BatteryRecyclingBatchIn,
    BatteryRecyclingBatchPatch,
    BatteryRecyclingItemIn,
    BatteryRecyclingItemPatch,
)


class BatteryLifecycleAPIService:
    """Service layer handling CRUD and battery health/reconditioning/recycling workflows."""

    # --- Battery Health Assessments ---
    @staticmethod
    def list_assessments(
        battery_unit_id: Optional[int] = None,
        recommended_path: Optional[str] = None,
        thermal_runaway_risk_flag: Optional[bool] = None,
    ) -> List[BatteryHealthAssessment]:
        qs = BatteryHealthAssessment.objects.select_related("battery_unit", "repair_order", "assessed_by")
        if battery_unit_id is not None:
            qs = qs.filter(battery_unit_id=battery_unit_id)
        if recommended_path:
            qs = qs.filter(recommended_path=recommended_path)
        if thermal_runaway_risk_flag is not None:
            qs = qs.filter(thermal_runaway_risk_flag=thermal_runaway_risk_flag)
        return list(qs)

    @staticmethod
    def get_assessment(assessment_id: int) -> BatteryHealthAssessment:
        return get_object_or_404(BatteryHealthAssessment, id=assessment_id)

    @staticmethod
    def create_assessment(payload: BatteryHealthAssessmentIn) -> BatteryHealthAssessment:
        data = payload.dict()
        if not data.get("assessed_at"):
            data["assessed_at"] = timezone.now()
        return BatteryHealthAssessment.objects.create(**data)

    @staticmethod
    def patch_assessment(assessment_id: int, payload: BatteryHealthAssessmentPatch) -> BatteryHealthAssessment:
        obj = get_object_or_404(BatteryHealthAssessment, id=assessment_id)
        for attr, value in payload.dict(exclude_unset=True).items():
            setattr(obj, attr, value)
        obj.save()
        return obj

    # --- Battery Reconditioning Orders ---
    @staticmethod
    def list_reconditioning_orders(
        battery_unit_id: Optional[int] = None,
        status: Optional[str] = None,
        purpose: Optional[str] = None,
    ) -> List[BatteryReconditioningOrder]:
        qs = BatteryReconditioningOrder.objects.select_related("battery_unit", "assessment", "assigned_engineer")
        if battery_unit_id is not None:
            qs = qs.filter(battery_unit_id=battery_unit_id)
        if status:
            qs = qs.filter(status=status)
        if purpose:
            qs = qs.filter(purpose=purpose)
        return list(qs)

    @staticmethod
    def get_reconditioning_order(order_id: int) -> BatteryReconditioningOrder:
        return get_object_or_404(BatteryReconditioningOrder, id=order_id)

    @staticmethod
    def create_reconditioning_order(payload: BatteryReconditioningOrderIn) -> BatteryReconditioningOrder:
        data = payload.dict()
        if data.get("status") == "COMPLETED" and not data.get("completed_at"):
            data["completed_at"] = timezone.now()
        return BatteryReconditioningOrder.objects.create(**data)

    @staticmethod
    def patch_reconditioning_order(order_id: int, payload: BatteryReconditioningOrderPatch) -> BatteryReconditioningOrder:
        obj = get_object_or_404(BatteryReconditioningOrder, id=order_id)
        data = payload.dict(exclude_unset=True)
        for attr, value in data.items():
            setattr(obj, attr, value)
        if obj.status == "COMPLETED" and not obj.completed_at:
            obj.completed_at = timezone.now()
        obj.save()
        return obj

    # --- Battery Recycling Batches ---
    @staticmethod
    def list_recycling_batches(status: Optional[str] = None) -> List[BatteryRecyclingBatch]:
        qs = BatteryRecyclingBatch.objects.select_related("recycler_supplier", "source_warehouse", "journal_entry")
        if status:
            qs = qs.filter(status=status)
        return list(qs)

    @staticmethod
    def get_recycling_batch(batch_id: int) -> BatteryRecyclingBatch:
        return get_object_or_404(BatteryRecyclingBatch, id=batch_id)

    @staticmethod
    def create_recycling_batch(payload: BatteryRecyclingBatchIn) -> BatteryRecyclingBatch:
        data = payload.dict()
        if data.get("status") == "DISPATCHED" and not data.get("dispatch_date"):
            data["dispatch_date"] = timezone.now().date()
        return BatteryRecyclingBatch.objects.create(**data)

    @staticmethod
    def patch_recycling_batch(batch_id: int, payload: BatteryRecyclingBatchPatch) -> BatteryRecyclingBatch:
        obj = get_object_or_404(BatteryRecyclingBatch, id=batch_id)
        data = payload.dict(exclude_unset=True)
        for attr, value in data.items():
            setattr(obj, attr, value)
        if obj.status == "DISPATCHED" and not obj.dispatch_date:
            obj.dispatch_date = timezone.now().date()
        obj.save()
        return obj

    # --- Battery Recycling Items ---
    @staticmethod
    def list_recycling_items(
        recycling_batch_id: Optional[int] = None,
        is_processed: Optional[bool] = None,
    ) -> List[BatteryRecyclingItem]:
        qs = BatteryRecyclingItem.objects.select_related(
            "recycling_batch", "battery_unit", "assessment", "linked_ncr"
        )
        if recycling_batch_id is not None:
            qs = qs.filter(recycling_batch_id=recycling_batch_id)
        if is_processed is not None:
            qs = qs.filter(is_processed=is_processed)
        return list(qs)

    @staticmethod
    def get_recycling_item(item_id: int) -> BatteryRecyclingItem:
        return get_object_or_404(BatteryRecyclingItem, id=item_id)

    @staticmethod
    def create_recycling_item(payload: BatteryRecyclingItemIn) -> BatteryRecyclingItem:
        return BatteryRecyclingItem.objects.create(**payload.dict())

    @staticmethod
    def patch_recycling_item(item_id: int, payload: BatteryRecyclingItemPatch) -> BatteryRecyclingItem:
        obj = get_object_or_404(BatteryRecyclingItem, id=item_id)
        for attr, value in payload.dict(exclude_unset=True).items():
            setattr(obj, attr, value)
        obj.save()
        return obj