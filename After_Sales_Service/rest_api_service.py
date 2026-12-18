from typing import List, Optional
from django.shortcuts import get_object_or_404
from django.utils import timezone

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
from .schema import (
    CampaignExecutionIn,
    CampaignExecutionPatch,
    CampaignIn,
    CampaignPatch,
    DeliveredVehicleIn,
    DeliveredVehiclePatch,
    RepairOrderIn,
    RepairOrderPatch,
    ServiceCenterIn,
    ServiceCenterPatch,
    ServicePartUsageIn,
    ServiceTicketIn,
    ServiceTicketPatch,
    WarrantyClaimIn,
    WarrantyClaimPatch,
)


class AfterSalesAPIService:
    """Service layer handling CRUD and EV service workflows for Section 1."""

    # --- Service Centers ---
    @staticmethod
    def list_service_centers(is_active: Optional[bool] = None) -> List[ServiceCenter]:
        qs = ServiceCenter.objects.all()
        if is_active is not None:
            qs = qs.filter(is_active=is_active)
        return list(qs)

    @staticmethod
    def get_service_center(center_id: int) -> ServiceCenter:
        return get_object_or_404(ServiceCenter, id=center_id)

    @staticmethod
    def create_service_center(payload: ServiceCenterIn) -> ServiceCenter:
        return ServiceCenter.objects.create(**payload.dict())

    @staticmethod
    def patch_service_center(center_id: int, payload: ServiceCenterPatch) -> ServiceCenter:
        obj = get_object_or_404(ServiceCenter, id=center_id)
        for attr, value in payload.dict(exclude_unset=True).items():
            setattr(obj, attr, value)
        obj.save()
        return obj

    # --- Delivered Vehicles ---
    @staticmethod
    def list_vehicles(vin: Optional[str] = None, status: Optional[str] = None) -> List[DeliveredVehicleRegistry]:
        qs = DeliveredVehicleRegistry.objects.select_related("program", "owner")
        if vin:
            qs = qs.filter(vin__icontains=vin)
        if status:
            qs = qs.filter(status=status)
        return list(qs)

    @staticmethod
    def get_vehicle(vehicle_id: int) -> DeliveredVehicleRegistry:
        return get_object_or_404(DeliveredVehicleRegistry, id=vehicle_id)

    @staticmethod
    def create_vehicle(payload: DeliveredVehicleIn) -> DeliveredVehicleRegistry:
        return DeliveredVehicleRegistry.objects.create(**payload.dict())

    @staticmethod
    def patch_vehicle(vehicle_id: int, payload: DeliveredVehiclePatch) -> DeliveredVehicleRegistry:
        obj = get_object_or_404(DeliveredVehicleRegistry, id=vehicle_id)
        for attr, value in payload.dict(exclude_unset=True).items():
            setattr(obj, attr, value)
        obj.save()
        return obj

    # --- Service Tickets ---
    @staticmethod
    def list_tickets(status: Optional[str] = None, priority: Optional[str] = None) -> List[ServiceTicket]:
        qs = ServiceTicket.objects.select_related("vehicle", "customer", "preferred_service_center")
        if status:
            qs = qs.filter(status=status)
        if priority:
            qs = qs.filter(priority=priority)
        return list(qs)

    @staticmethod
    def get_ticket(ticket_id: int) -> ServiceTicket:
        return get_object_or_404(ServiceTicket, id=ticket_id)

    @staticmethod
    def create_ticket(payload: ServiceTicketIn) -> ServiceTicket:
        return ServiceTicket.objects.create(**payload.dict())

    @staticmethod
    def patch_ticket(ticket_id: int, payload: ServiceTicketPatch) -> ServiceTicket:
        obj = get_object_or_404(ServiceTicket, id=ticket_id)
        for attr, value in payload.dict(exclude_unset=True).items():
            setattr(obj, attr, value)
        obj.save()
        return obj

    # --- Repair Orders ---
    @staticmethod
    def list_repair_orders(status: Optional[str] = None, repair_type: Optional[str] = None) -> List[RepairOrder]:
        qs = RepairOrder.objects.select_related("service_center", "vehicle", "service_ticket")
        if status:
            qs = qs.filter(status=status)
        if repair_type:
            qs = qs.filter(repair_type=repair_type)
        return list(qs)

    @staticmethod
    def get_repair_order(ro_id: int) -> RepairOrder:
        return get_object_or_404(RepairOrder, id=ro_id)

    @staticmethod
    def create_repair_order(payload: RepairOrderIn) -> RepairOrder:
        data = payload.dict()
        if not data.get("opened_at"):
            data["opened_at"] = timezone.now()
        ro = RepairOrder.objects.create(**data)
        if ro.odometer_in_km > ro.vehicle.current_odometer_km:
            ro.vehicle.current_odometer_km = ro.odometer_in_km
            ro.vehicle.save(update_fields=["current_odometer_km", "updated_at"])
        return ro

    @staticmethod
    def patch_repair_order(ro_id: int, payload: RepairOrderPatch) -> RepairOrder:
        obj = get_object_or_404(RepairOrder, id=ro_id)
        data = payload.dict(exclude_unset=True)
        for attr, value in data.items():
            setattr(obj, attr, value)
        if data.get("status") in ("COMPLETED", "CLOSED") and not obj.closed_at:
            obj.closed_at = timezone.now()
        obj.save()

        if obj.battery_soh_in_pct is not None:
            obj.vehicle.latest_battery_soh_pct = obj.battery_soh_in_pct
            obj.vehicle.save(update_fields=["latest_battery_soh_pct", "updated_at"])
        return obj

    # --- Service Part Usage ---
    @staticmethod
    def list_part_usages(repair_order_id: Optional[int] = None) -> List[ServicePartUsage]:
        qs = ServicePartUsage.objects.select_related("repair_order", "part", "source_location")
        if repair_order_id is not None:
            qs = qs.filter(repair_order_id=repair_order_id)
        return list(qs)

    @staticmethod
    def create_part_usage(payload: ServicePartUsageIn) -> ServicePartUsage:
        return ServicePartUsage.objects.create(**payload.dict())

    # --- Warranty Claims ---
    @staticmethod
    def list_warranty_claims(status: Optional[str] = None) -> List[WarrantyClaim]:
        qs = WarrantyClaim.objects.select_related("repair_order", "causal_part", "responsible_supplier")
        if status:
            qs = qs.filter(status=status)
        return list(qs)

    @staticmethod
    def get_warranty_claim(claim_id: int) -> WarrantyClaim:
        return get_object_or_404(WarrantyClaim, id=claim_id)

    @staticmethod
    def create_warranty_claim(payload: WarrantyClaimIn) -> WarrantyClaim:
        return WarrantyClaim.objects.create(**payload.dict())

    @staticmethod
    def patch_warranty_claim(claim_id: int, payload: WarrantyClaimPatch) -> WarrantyClaim:
        obj = get_object_or_404(WarrantyClaim, id=claim_id)
        for attr, value in payload.dict(exclude_unset=True).items():
            setattr(obj, attr, value)
        obj.save()
        return obj

    # --- Recall & OTA Campaigns ---
    @staticmethod
    def list_campaigns(status: Optional[str] = None, campaign_type: Optional[str] = None) -> List[RecallAndOTACampaign]:
        qs = RecallAndOTACampaign.objects.select_related("program", "related_eco")
        if status:
            qs = qs.filter(status=status)
        if campaign_type:
            qs = qs.filter(campaign_type=campaign_type)
        return list(qs)

    @staticmethod
    def get_campaign(campaign_id: int) -> RecallAndOTACampaign:
        return get_object_or_404(RecallAndOTACampaign, id=campaign_id)

    @staticmethod
    def create_campaign(payload: CampaignIn) -> RecallAndOTACampaign:
        data = payload.dict()
        if not data.get("launch_date"):
            data["launch_date"] = timezone.now().date()
        return RecallAndOTACampaign.objects.create(**data)

    @staticmethod
    def patch_campaign(campaign_id: int, payload: CampaignPatch) -> RecallAndOTACampaign:
        obj = get_object_or_404(RecallAndOTACampaign, id=campaign_id)
        for attr, value in payload.dict(exclude_unset=True).items():
            setattr(obj, attr, value)
        obj.save()
        return obj

    # --- Vehicle Campaign Executions ---
    @staticmethod
    def list_executions(campaign_id: Optional[int] = None, vehicle_id: Optional[int] = None) -> List[VehicleCampaignExecution]:
        qs = VehicleCampaignExecution.objects.select_related("campaign", "vehicle", "repair_order")
        if campaign_id is not None:
            qs = qs.filter(campaign_id=campaign_id)
        if vehicle_id is not None:
            qs = qs.filter(vehicle_id=vehicle_id)
        return list(qs)

    @staticmethod
    def create_execution(payload: CampaignExecutionIn) -> VehicleCampaignExecution:
        data = payload.dict()
        if data.get("status") == "COMPLETED" and not data.get("completed_at"):
            data["completed_at"] = timezone.now()
        execution = VehicleCampaignExecution.objects.create(**data)
        AfterSalesAPIService._sync_firmware_if_completed(execution)
        return execution

    @staticmethod
    def patch_execution(execution_id: int, payload: CampaignExecutionPatch) -> VehicleCampaignExecution:
        obj = get_object_or_404(VehicleCampaignExecution, id=execution_id)
        for attr, value in payload.dict(exclude_unset=True).items():
            setattr(obj, attr, value)
        if obj.status == "COMPLETED" and not obj.completed_at:
            obj.completed_at = timezone.now()
        obj.save()
        AfterSalesAPIService._sync_firmware_if_completed(obj)
        return obj

    @staticmethod
    def _sync_firmware_if_completed(execution: VehicleCampaignExecution) -> None:
        if (
            execution.status == "COMPLETED"
            and execution.campaign.campaign_type == "OTA"
            and execution.campaign.target_firmware_version
        ):
            execution.vehicle.installed_firmware_version = execution.campaign.target_firmware_version
            execution.vehicle.save(update_fields=["installed_firmware_version", "updated_at"])