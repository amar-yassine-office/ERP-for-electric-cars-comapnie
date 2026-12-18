"""Django Ninja router for After-Sales Service protected by JWTAuth."""
from typing import List, Optional
from ninja import Router
from ninja_jwt.authentication import JWTAuth

from .rest_api_service import AfterSalesAPIService
from .schema import (
    CampaignExecutionIn,
    CampaignExecutionOut,
    CampaignExecutionPatch,
    CampaignIn,
    CampaignOut,
    CampaignPatch,
    DeliveredVehicleIn,
    DeliveredVehicleOut,
    DeliveredVehiclePatch,
    RepairOrderIn,
    RepairOrderOut,
    RepairOrderPatch,
    ServiceCenterIn,
    ServiceCenterOut,
    ServiceCenterPatch,
    ServicePartUsageIn,
    ServicePartUsageOut,
    ServiceTicketIn,
    ServiceTicketOut,
    ServiceTicketPatch,
    WarrantyClaimIn,
    WarrantyClaimOut,
    WarrantyClaimPatch,
)

router = Router(tags=["After-Sales & Service"], auth=JWTAuth())


# --- Service Centers ---
@router.get("/service-centers", response=List[ServiceCenterOut])
def list_service_centers(request, is_active: Optional[bool] = None):
    return AfterSalesAPIService.list_service_centers(is_active=is_active)


@router.get("/service-centers/{center_id}", response=ServiceCenterOut)
def get_service_center(request, center_id: int):
    return AfterSalesAPIService.get_service_center(center_id)


@router.post("/service-centers", response={201: ServiceCenterOut})
def create_service_center(request, payload: ServiceCenterIn):
    return 201, AfterSalesAPIService.create_service_center(payload)


@router.patch("/service-centers/{center_id}", response=ServiceCenterOut)
def patch_service_center(request, center_id: int, payload: ServiceCenterPatch):
    return AfterSalesAPIService.patch_service_center(center_id, payload)


# --- Delivered Vehicles ---
@router.get("/vehicles", response=List[DeliveredVehicleOut])
def list_vehicles(request, vin: Optional[str] = None, status: Optional[str] = None):
    return AfterSalesAPIService.list_vehicles(vin=vin, status=status)


@router.get("/vehicles/{vehicle_id}", response=DeliveredVehicleOut)
def get_vehicle(request, vehicle_id: int):
    return AfterSalesAPIService.get_vehicle(vehicle_id)


@router.post("/vehicles", response={201: DeliveredVehicleOut})
def create_vehicle(request, payload: DeliveredVehicleIn):
    return 201, AfterSalesAPIService.create_vehicle(payload)


@router.patch("/vehicles/{vehicle_id}", response=DeliveredVehicleOut)
def patch_vehicle(request, vehicle_id: int, payload: DeliveredVehiclePatch):
    return AfterSalesAPIService.patch_vehicle(vehicle_id, payload)


# --- Service Tickets ---
@router.get("/tickets", response=List[ServiceTicketOut])
def list_tickets(request, status: Optional[str] = None, priority: Optional[str] = None):
    return AfterSalesAPIService.list_tickets(status=status, priority=priority)


@router.get("/tickets/{ticket_id}", response=ServiceTicketOut)
def get_ticket(request, ticket_id: int):
    return AfterSalesAPIService.get_ticket(ticket_id)


@router.post("/tickets", response={201: ServiceTicketOut})
def create_ticket(request, payload: ServiceTicketIn):
    return 201, AfterSalesAPIService.create_ticket(payload)


@router.patch("/tickets/{ticket_id}", response=ServiceTicketOut)
def patch_ticket(request, ticket_id: int, payload: ServiceTicketPatch):
    return AfterSalesAPIService.patch_ticket(ticket_id, payload)


# --- Repair Orders ---
@router.get("/repair-orders", response=List[RepairOrderOut])
def list_repair_orders(request, status: Optional[str] = None, repair_type: Optional[str] = None):
    return AfterSalesAPIService.list_repair_orders(status=status, repair_type=repair_type)


@router.get("/repair-orders/{ro_id}", response=RepairOrderOut)
def get_repair_order(request, ro_id: int):
    return AfterSalesAPIService.get_repair_order(ro_id)


@router.post("/repair-orders", response={201: RepairOrderOut})
def create_repair_order(request, payload: RepairOrderIn):
    return 201, AfterSalesAPIService.create_repair_order(payload)


@router.patch("/repair-orders/{ro_id}", response=RepairOrderOut)
def patch_repair_order(request, ro_id: int, payload: RepairOrderPatch):
    return AfterSalesAPIService.patch_repair_order(ro_id, payload)


# --- Service Part Usage ---
@router.get("/part-usages", response=List[ServicePartUsageOut])
def list_part_usages(request, repair_order_id: Optional[int] = None):
    return AfterSalesAPIService.list_part_usages(repair_order_id=repair_order_id)


@router.post("/part-usages", response={201: ServicePartUsageOut})
def create_part_usage(request, payload: ServicePartUsageIn):
    return 201, AfterSalesAPIService.create_part_usage(payload)


# --- Warranty Claims ---
@router.get("/warranty-claims", response=List[WarrantyClaimOut])
def list_warranty_claims(request, status: Optional[str] = None):
    return AfterSalesAPIService.list_warranty_claims(status=status)


@router.get("/warranty-claims/{claim_id}", response=WarrantyClaimOut)
def get_warranty_claim(request, claim_id: int):
    return AfterSalesAPIService.get_warranty_claim(claim_id)


@router.post("/warranty-claims", response={201: WarrantyClaimOut})
def create_warranty_claim(request, payload: WarrantyClaimIn):
    return 201, AfterSalesAPIService.create_warranty_claim(payload)


@router.patch("/warranty-claims/{claim_id}", response=WarrantyClaimOut)
def patch_warranty_claim(request, claim_id: int, payload: WarrantyClaimPatch):
    return AfterSalesAPIService.patch_warranty_claim(claim_id, payload)


# --- Recall & OTA Campaigns ---
@router.get("/campaigns", response=List[CampaignOut])
def list_campaigns(request, status: Optional[str] = None, campaign_type: Optional[str] = None):
    return AfterSalesAPIService.list_campaigns(status=status, campaign_type=campaign_type)


@router.get("/campaigns/{campaign_id}", response=CampaignOut)
def get_campaign(request, campaign_id: int):
    return AfterSalesAPIService.get_campaign(campaign_id)


@router.post("/campaigns", response={201: CampaignOut})
def create_campaign(request, payload: CampaignIn):
    return 201, AfterSalesAPIService.create_campaign(payload)


@router.patch("/campaigns/{campaign_id}", response=CampaignOut)
def patch_campaign(request, campaign_id: int, payload: CampaignPatch):
    return AfterSalesAPIService.patch_campaign(campaign_id, payload)


# --- Vehicle Campaign Executions ---
@router.get("/campaign-executions", response=List[CampaignExecutionOut])
def list_executions(request, campaign_id: Optional[int] = None, vehicle_id: Optional[int] = None):
    return AfterSalesAPIService.list_executions(campaign_id=campaign_id, vehicle_id=vehicle_id)


@router.post("/campaign-executions", response={201: CampaignExecutionOut})
def create_execution(request, payload: CampaignExecutionIn):
    return 201, AfterSalesAPIService.create_execution(payload)


@router.patch("/campaign-executions/{execution_id}", response=CampaignExecutionOut)
def patch_execution(request, execution_id: int, payload: CampaignExecutionPatch):
    return AfterSalesAPIService.patch_execution(execution_id, payload)