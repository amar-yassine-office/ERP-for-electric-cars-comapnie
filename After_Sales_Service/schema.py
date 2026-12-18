"""Django Ninja schemas for After-Sales Service."""
from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from ninja import Schema


# --- ServiceCenter ---
class ServiceCenterIn(Schema):
    code: str
    name: str
    center_type: str = "HUB"
    country: str = ""
    city: str = ""
    address: str = ""
    phone: str = ""
    email: str = ""
    hv_certified_bays: int = 1
    spare_parts_warehouse_id: Optional[int] = None
    is_active: bool = True


class ServiceCenterPatch(Schema):
    name: Optional[str] = None
    center_type: Optional[str] = None
    country: Optional[str] = None
    city: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    hv_certified_bays: Optional[int] = None
    spare_parts_warehouse_id: Optional[int] = None
    is_active: Optional[bool] = None


class ServiceCenterOut(Schema):
    id: int
    code: str
    name: str
    center_type: str
    country: str
    city: str
    address: str
    phone: str
    email: str
    hv_certified_bays: int
    spare_parts_warehouse_id: Optional[int] = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


# --- DeliveredVehicleRegistry ---
class DeliveredVehicleIn(Schema):
    vin: str
    vehicle_allocation_id: Optional[int] = None
    unit_build_id: Optional[int] = None
    program_id: int
    owner_id: int
    delivery_date: date
    warranty_start_date: date
    basic_warranty_end_date: date
    basic_warranty_max_km: int = 80000
    hv_battery_warranty_end_date: date
    hv_battery_warranty_max_km: int = 160000
    hv_battery_min_soh_pct: Decimal = Decimal("70.00")
    current_odometer_km: int = 0
    latest_battery_soh_pct: Optional[Decimal] = None
    installed_firmware_version: str = ""
    status: str = "ACTIVE"


class DeliveredVehiclePatch(Schema):
    current_odometer_km: Optional[int] = None
    latest_battery_soh_pct: Optional[Decimal] = None
    installed_firmware_version: Optional[str] = None
    status: Optional[str] = None
    owner_id: Optional[int] = None


class DeliveredVehicleOut(Schema):
    id: int
    vin: str
    vehicle_allocation_id: Optional[int] = None
    unit_build_id: Optional[int] = None
    program_id: int
    owner_id: int
    delivery_date: date
    warranty_start_date: date
    basic_warranty_end_date: date
    basic_warranty_max_km: int
    hv_battery_warranty_end_date: date
    hv_battery_warranty_max_km: int
    hv_battery_min_soh_pct: Decimal
    current_odometer_km: int
    latest_battery_soh_pct: Optional[Decimal] = None
    installed_firmware_version: str
    status: str
    created_at: datetime
    updated_at: datetime


# --- ServiceTicket ---
class ServiceTicketIn(Schema):
    ticket_number: str
    vehicle_id: int
    customer_id: int
    preferred_service_center_id: Optional[int] = None
    channel: str = "APP"
    priority: str = "NORMAL"
    status: str = "OPEN"
    dtc_fault_codes: str = ""
    symptom_summary: str
    description: str
    appointment_datetime: Optional[datetime] = None
    assigned_advisor_id: Optional[int] = None


class ServiceTicketPatch(Schema):
    preferred_service_center_id: Optional[int] = None
    priority: Optional[str] = None
    status: Optional[str] = None
    dtc_fault_codes: Optional[str] = None
    symptom_summary: Optional[str] = None
    description: Optional[str] = None
    appointment_datetime: Optional[datetime] = None
    assigned_advisor_id: Optional[int] = None


class ServiceTicketOut(Schema):
    id: int
    ticket_number: str
    vehicle_id: int
    customer_id: int
    preferred_service_center_id: Optional[int] = None
    channel: str
    priority: str
    status: str
    dtc_fault_codes: str
    symptom_summary: str
    description: str
    appointment_datetime: Optional[datetime] = None
    assigned_advisor_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime


# --- RepairOrder ---
class RepairOrderIn(Schema):
    ro_number: str
    service_center_id: int
    vehicle_id: int
    service_ticket_id: Optional[int] = None
    repair_type: str = "WARRANTY"
    status: str = "DRAFT"
    odometer_in_km: int
    battery_soh_in_pct: Optional[Decimal] = None
    hv_deenergized_verified: bool = False
    labor_hours: Decimal = Decimal("0.00")
    labor_rate_per_hour: Decimal = Decimal("0.00")
    currency: str = "USD"
    technician_notes: str = ""
    lead_technician_id: Optional[int] = None
    opened_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None


class RepairOrderPatch(Schema):
    status: Optional[str] = None
    battery_soh_in_pct: Optional[Decimal] = None
    hv_deenergized_verified: Optional[bool] = None
    labor_hours: Optional[Decimal] = None
    labor_rate_per_hour: Optional[Decimal] = None
    technician_notes: Optional[str] = None
    lead_technician_id: Optional[int] = None
    closed_at: Optional[datetime] = None


class RepairOrderOut(Schema):
    id: int
    ro_number: str
    service_center_id: int
    vehicle_id: int
    service_ticket_id: Optional[int] = None
    repair_type: str
    status: str
    odometer_in_km: int
    battery_soh_in_pct: Optional[Decimal] = None
    hv_deenergized_verified: bool
    labor_hours: Decimal
    labor_rate_per_hour: Decimal
    total_labor_cost: Decimal
    currency: str
    technician_notes: str
    lead_technician_id: Optional[int] = None
    opened_at: datetime
    closed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


# --- ServicePartUsage ---
class ServicePartUsageIn(Schema):
    repair_order_id: int
    part_id: int
    lot_id: Optional[int] = None
    installed_serialized_item_id: Optional[int] = None
    removed_serial_number: str = ""
    source_location_id: int
    quantity_used: Decimal
    unit_price: Decimal = Decimal("0.0000")
    is_warranty_covered: bool = True
    stock_movement_id: Optional[int] = None


class ServicePartUsageOut(Schema):
    id: int
    repair_order_id: int
    part_id: int
    lot_id: Optional[int] = None
    installed_serialized_item_id: Optional[int] = None
    removed_serial_number: str
    source_location_id: int
    quantity_used: Decimal
    unit_price: Decimal
    line_total: Decimal
    is_warranty_covered: bool
    stock_movement_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime


# --- WarrantyClaim ---
class WarrantyClaimIn(Schema):
    claim_number: str
    repair_order_id: int
    causal_part_id: int
    responsible_supplier_id: Optional[int] = None
    linked_ncr_id: Optional[int] = None
    claimed_parts_amount: Decimal = Decimal("0.00")
    claimed_labor_amount: Decimal = Decimal("0.00")
    approved_amount: Decimal = Decimal("0.00")
    currency: str = "USD"
    status: str = "DRAFT"
    failure_analysis_notes: str = ""
    reviewed_by_id: Optional[int] = None


class WarrantyClaimPatch(Schema):
    responsible_supplier_id: Optional[int] = None
    linked_ncr_id: Optional[int] = None
    claimed_parts_amount: Optional[Decimal] = None
    claimed_labor_amount: Optional[Decimal] = None
    approved_amount: Optional[Decimal] = None
    status: Optional[str] = None
    failure_analysis_notes: Optional[str] = None
    reviewed_by_id: Optional[int] = None


class WarrantyClaimOut(Schema):
    id: int
    claim_number: str
    repair_order_id: int
    causal_part_id: int
    responsible_supplier_id: Optional[int] = None
    linked_ncr_id: Optional[int] = None
    claimed_parts_amount: Decimal
    claimed_labor_amount: Decimal
    approved_amount: Decimal
    currency: str
    status: str
    failure_analysis_notes: str
    reviewed_by_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime


# --- RecallAndOTACampaign ---
class CampaignIn(Schema):
    campaign_code: str
    title: str
    campaign_type: str = "OTA"
    program_id: int
    related_eco_id: Optional[int] = None
    target_firmware_version: str = ""
    regulatory_reference: str = ""
    launch_date: Optional[date] = None
    status: str = "DRAFT"
    description: str
    remedy_instructions: str = ""


class CampaignPatch(Schema):
    title: Optional[str] = None
    target_firmware_version: Optional[str] = None
    regulatory_reference: Optional[str] = None
    status: Optional[str] = None
    description: Optional[str] = None
    remedy_instructions: Optional[str] = None


class CampaignOut(Schema):
    id: int
    campaign_code: str
    title: str
    campaign_type: str
    program_id: int
    related_eco_id: Optional[int] = None
    target_firmware_version: str
    regulatory_reference: str
    launch_date: date
    status: str
    description: str
    remedy_instructions: str
    created_at: datetime
    updated_at: datetime


# --- VehicleCampaignExecution ---
class CampaignExecutionIn(Schema):
    campaign_id: int
    vehicle_id: int
    repair_order_id: Optional[int] = None
    status: str = "PENDING"
    completed_at: Optional[datetime] = None
    notes: str = ""


class CampaignExecutionPatch(Schema):
    repair_order_id: Optional[int] = None
    status: Optional[str] = None
    completed_at: Optional[datetime] = None
    notes: Optional[str] = None


class CampaignExecutionOut(Schema):
    id: int
    campaign_id: int
    vehicle_id: int
    repair_order_id: Optional[int] = None
    status: str
    completed_at: Optional[datetime] = None
    notes: str
    created_at: datetime
    updated_at: datetime