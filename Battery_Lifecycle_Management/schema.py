from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from ninja import Schema


# --- BatteryHealthAssessment ---
class BatteryHealthAssessmentIn(Schema):
    assessment_number: str
    battery_unit_id: int
    repair_order_id: Optional[int] = None
    assessed_at: Optional[datetime] = None
    measured_soh_pct: Decimal
    measured_internal_resistance_mohm: Optional[Decimal] = None
    cell_imbalance_mv: int = 0
    thermal_runaway_risk_flag: bool = False
    recommended_path: str = "CONTINUE_EV"
    assessed_by_id: Optional[int] = None
    findings: str = ""


class BatteryHealthAssessmentPatch(Schema):
    measured_soh_pct: Optional[Decimal] = None
    measured_internal_resistance_mohm: Optional[Decimal] = None
    cell_imbalance_mv: Optional[int] = None
    thermal_runaway_risk_flag: Optional[bool] = None
    recommended_path: Optional[str] = None
    assessed_by_id: Optional[int] = None
    findings: Optional[str] = None


class BatteryHealthAssessmentOut(Schema):
    id: int
    assessment_number: str
    battery_unit_id: int
    repair_order_id: Optional[int] = None
    assessed_at: datetime
    measured_soh_pct: Decimal
    measured_internal_resistance_mohm: Optional[Decimal] = None
    cell_imbalance_mv: int
    thermal_runaway_risk_flag: bool
    recommended_path: str
    assessed_by_id: Optional[int] = None
    findings: str
    created_at: datetime
    updated_at: datetime


# --- BatteryReconditioningOrder ---
class BatteryReconditioningOrderIn(Schema):
    order_number: str
    battery_unit_id: int
    assessment_id: Optional[int] = None
    purpose: str = "MODULE_SWAP"
    status: str = "OPEN"
    post_soh_pct: Optional[Decimal] = None
    second_life_application: str = ""
    estimated_cost: Decimal = Decimal("0.00")
    currency_code: str = "USD"
    assigned_engineer_id: Optional[int] = None
    completed_at: Optional[datetime] = None
    notes: str = ""


class BatteryReconditioningOrderPatch(Schema):
    purpose: Optional[str] = None
    status: Optional[str] = None
    post_soh_pct: Optional[Decimal] = None
    second_life_application: Optional[str] = None
    estimated_cost: Optional[Decimal] = None
    currency_code: Optional[str] = None
    assigned_engineer_id: Optional[int] = None
    completed_at: Optional[datetime] = None
    notes: Optional[str] = None


class BatteryReconditioningOrderOut(Schema):
    id: int
    order_number: str
    battery_unit_id: int
    assessment_id: Optional[int] = None
    purpose: str
    status: str
    post_soh_pct: Optional[Decimal] = None
    second_life_application: str
    estimated_cost: Decimal
    currency_code: str
    assigned_engineer_id: Optional[int] = None
    completed_at: Optional[datetime] = None
    notes: str
    created_at: datetime
    updated_at: datetime


# --- BatteryRecyclingBatch ---
class BatteryRecyclingBatchIn(Schema):
    batch_number: str
    recycler_supplier_id: int
    source_warehouse_id: Optional[int] = None
    dispatch_date: Optional[date] = None
    total_gross_weight_kg: Decimal = Decimal("0.00")
    manifest_reference: str = ""
    status: str = "COLLECTING"
    journal_entry_id: Optional[int] = None
    notes: str = ""


class BatteryRecyclingBatchPatch(Schema):
    recycler_supplier_id: Optional[int] = None
    source_warehouse_id: Optional[int] = None
    dispatch_date: Optional[date] = None
    total_gross_weight_kg: Optional[Decimal] = None
    manifest_reference: Optional[str] = None
    status: Optional[str] = None
    journal_entry_id: Optional[int] = None
    notes: Optional[str] = None


class BatteryRecyclingBatchOut(Schema):
    id: int
    batch_number: str
    recycler_supplier_id: int
    source_warehouse_id: Optional[int] = None
    dispatch_date: Optional[date] = None
    total_gross_weight_kg: Decimal
    manifest_reference: str
    status: str
    journal_entry_id: Optional[int] = None
    notes: str
    created_at: datetime
    updated_at: datetime


# --- BatteryRecyclingItem ---
class BatteryRecyclingItemIn(Schema):
    recycling_batch_id: int
    battery_unit_id: int
    assessment_id: Optional[int] = None
    linked_ncr_id: Optional[int] = None
    discharge_state_pct: Decimal = Decimal("0.00")
    unit_weight_kg: Decimal = Decimal("0.00")
    recovered_lithium_kg: Decimal = Decimal("0.000")
    recovered_cobalt_kg: Decimal = Decimal("0.000")
    recovered_nickel_kg: Decimal = Decimal("0.000")
    recovery_efficiency_pct: Optional[Decimal] = None
    is_processed: bool = False


class BatteryRecyclingItemPatch(Schema):
    assessment_id: Optional[int] = None
    linked_ncr_id: Optional[int] = None
    discharge_state_pct: Optional[Decimal] = None
    unit_weight_kg: Optional[Decimal] = None
    recovered_lithium_kg: Optional[Decimal] = None
    recovered_cobalt_kg: Optional[Decimal] = None
    recovered_nickel_kg: Optional[Decimal] = None
    recovery_efficiency_pct: Optional[Decimal] = None
    is_processed: Optional[bool] = None


class BatteryRecyclingItemOut(Schema):
    id: int
    recycling_batch_id: int
    battery_unit_id: int
    assessment_id: Optional[int] = None
    linked_ncr_id: Optional[int] = None
    discharge_state_pct: Decimal
    unit_weight_kg: Decimal
    recovered_lithium_kg: Decimal
    recovered_cobalt_kg: Decimal
    recovered_nickel_kg: Decimal
    recovery_efficiency_pct: Optional[Decimal] = None
    is_processed: bool
    created_at: datetime
    updated_at: datetime