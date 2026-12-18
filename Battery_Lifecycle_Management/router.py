from typing import List, Optional
from ninja import Router
from ninja_jwt.authentication import JWTAuth

from .rest_api_service import BatteryLifecycleAPIService
from .schema import (
    BatteryHealthAssessmentIn,
    BatteryHealthAssessmentOut,
    BatteryHealthAssessmentPatch,
    BatteryReconditioningOrderIn,
    BatteryReconditioningOrderOut,
    BatteryReconditioningOrderPatch,
    BatteryRecyclingBatchIn,
    BatteryRecyclingBatchOut,
    BatteryRecyclingBatchPatch,
    BatteryRecyclingItemIn,
    BatteryRecyclingItemOut,
    BatteryRecyclingItemPatch,
)

router = Router(tags=["Battery Health & Lifecycle"], auth=JWTAuth())


# --- Battery Health Assessments ---
@router.get("/health-assessments", response=List[BatteryHealthAssessmentOut])
def list_assessments(
    request,
    battery_unit_id: Optional[int] = None,
    recommended_path: Optional[str] = None,
    thermal_runaway_risk_flag: Optional[bool] = None,
):
    return BatteryLifecycleAPIService.list_assessments(
        battery_unit_id=battery_unit_id,
        recommended_path=recommended_path,
        thermal_runaway_risk_flag=thermal_runaway_risk_flag,
    )


@router.get("/health-assessments/{assessment_id}", response=BatteryHealthAssessmentOut)
def get_assessment(request, assessment_id: int):
    return BatteryLifecycleAPIService.get_assessment(assessment_id)


@router.post("/health-assessments", response={201: BatteryHealthAssessmentOut})
def create_assessment(request, payload: BatteryHealthAssessmentIn):
    return 201, BatteryLifecycleAPIService.create_assessment(payload)


@router.patch("/health-assessments/{assessment_id}", response=BatteryHealthAssessmentOut)
def patch_assessment(request, assessment_id: int, payload: BatteryHealthAssessmentPatch):
    return BatteryLifecycleAPIService.patch_assessment(assessment_id, payload)


# --- Battery Reconditioning Orders ---
@router.get("/reconditioning-orders", response=List[BatteryReconditioningOrderOut])
def list_reconditioning_orders(
    request,
    battery_unit_id: Optional[int] = None,
    status: Optional[str] = None,
    purpose: Optional[str] = None,
):
    return BatteryLifecycleAPIService.list_reconditioning_orders(
        battery_unit_id=battery_unit_id,
        status=status,
        purpose=purpose,
    )


@router.get("/reconditioning-orders/{order_id}", response=BatteryReconditioningOrderOut)
def get_reconditioning_order(request, order_id: int):
    return BatteryLifecycleAPIService.get_reconditioning_order(order_id)


@router.post("/reconditioning-orders", response={201: BatteryReconditioningOrderOut})
def create_reconditioning_order(request, payload: BatteryReconditioningOrderIn):
    return 201, BatteryLifecycleAPIService.create_reconditioning_order(payload)


@router.patch("/reconditioning-orders/{order_id}", response=BatteryReconditioningOrderOut)
def patch_reconditioning_order(request, order_id: int, payload: BatteryReconditioningOrderPatch):
    return BatteryLifecycleAPIService.patch_reconditioning_order(order_id, payload)


# --- Battery Recycling Batches ---
@router.get("/recycling-batches", response=List[BatteryRecyclingBatchOut])
def list_recycling_batches(request, status: Optional[str] = None):
    return BatteryLifecycleAPIService.list_recycling_batches(status=status)


@router.get("/recycling-batches/{batch_id}", response=BatteryRecyclingBatchOut)
def get_recycling_batch(request, batch_id: int):
    return BatteryLifecycleAPIService.get_recycling_batch(batch_id)


@router.post("/recycling-batches", response={201: BatteryRecyclingBatchOut})
def create_recycling_batch(request, payload: BatteryRecyclingBatchIn):
    return 201, BatteryLifecycleAPIService.create_recycling_batch(payload)


@router.patch("/recycling-batches/{batch_id}", response=BatteryRecyclingBatchOut)
def patch_recycling_batch(request, batch_id: int, payload: BatteryRecyclingBatchPatch):
    return BatteryLifecycleAPIService.patch_recycling_batch(batch_id, payload)


# --- Battery Recycling Items ---
@router.get("/recycling-items", response=List[BatteryRecyclingItemOut])
def list_recycling_items(
    request,
    recycling_batch_id: Optional[int] = None,
    is_processed: Optional[bool] = None,
):
    return BatteryLifecycleAPIService.list_recycling_items(
        recycling_batch_id=recycling_batch_id,
        is_processed=is_processed,
    )


@router.get("/recycling-items/{item_id}", response=BatteryRecyclingItemOut)
def get_recycling_item(request, item_id: int):
    return BatteryLifecycleAPIService.get_recycling_item(item_id)


@router.post("/recycling-items", response={201: BatteryRecyclingItemOut})
def create_recycling_item(request, payload: BatteryRecyclingItemIn):
    return 201, BatteryLifecycleAPIService.create_recycling_item(payload)


@router.patch("/recycling-items/{item_id}", response=BatteryRecyclingItemOut)
def patch_recycling_item(request, item_id: int, payload: BatteryRecyclingItemPatch):
    return BatteryLifecycleAPIService.patch_recycling_item(item_id, payload)