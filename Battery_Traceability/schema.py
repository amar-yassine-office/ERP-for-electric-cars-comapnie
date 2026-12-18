from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from ninja import Schema


# --- BatteryChemistrySpec ---
class BatteryChemistrySpecIn(Schema):
    code: str
    name: str
    chemistry_type: str = "LFP"
    nominal_cell_voltage_v: Decimal
    nominal_capacity_ah: Decimal
    pack_nominal_voltage_v: Decimal
    pack_energy_kwh: Decimal
    recycled_cobalt_pct: Decimal = Decimal("0.00")
    recycled_lithium_pct: Decimal = Decimal("0.00")
    carbon_footprint_kg_co2e_per_kwh: Optional[Decimal] = None
    program_id: Optional[int] = None
    is_active: bool = True


class BatteryChemistrySpecPatch(Schema):
    name: Optional[str] = None
    chemistry_type: Optional[str] = None
    nominal_cell_voltage_v: Optional[Decimal] = None
    nominal_capacity_ah: Optional[Decimal] = None
    pack_nominal_voltage_v: Optional[Decimal] = None
    pack_energy_kwh: Optional[Decimal] = None
    recycled_cobalt_pct: Optional[Decimal] = None
    recycled_lithium_pct: Optional[Decimal] = None
    carbon_footprint_kg_co2e_per_kwh: Optional[Decimal] = None
    program_id: Optional[int] = None
    is_active: Optional[bool] = None


class BatteryChemistrySpecOut(Schema):
    id: int
    code: str
    name: str
    chemistry_type: str
    nominal_cell_voltage_v: Decimal
    nominal_capacity_ah: Decimal
    pack_nominal_voltage_v: Decimal
    pack_energy_kwh: Decimal
    recycled_cobalt_pct: Decimal
    recycled_lithium_pct: Decimal
    carbon_footprint_kg_co2e_per_kwh: Optional[Decimal] = None
    program_id: Optional[int] = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


# --- BatteryAssetUnit ---
class BatteryAssetUnitIn(Schema):
    battery_passport_id: str
    unit_level: str = "PACK"
    chemistry_spec_id: int
    part_id: int
    serialized_item_id: Optional[int] = None
    lot_id: Optional[int] = None
    cell_supplier_id: Optional[int] = None
    parent_unit_id: Optional[int] = None
    production_order_id: Optional[int] = None
    unit_build_id: Optional[int] = None
    delivered_vehicle_id: Optional[int] = None
    manufacture_date: Optional[date] = None
    current_soh_pct: Decimal = Decimal("100.00")
    current_soc_pct: Optional[Decimal] = None
    charge_cycles_count: int = 0
    internal_resistance_mohm: Optional[Decimal] = None
    lifecycle_state: str = "IQC_TEST"
    bms_serial_number: str = ""
    notes: str = ""


class BatteryAssetUnitPatch(Schema):
    parent_unit_id: Optional[int] = None
    delivered_vehicle_id: Optional[int] = None
    current_soh_pct: Optional[Decimal] = None
    current_soc_pct: Optional[Decimal] = None
    charge_cycles_count: Optional[int] = None
    internal_resistance_mohm: Optional[Decimal] = None
    lifecycle_state: Optional[str] = None
    bms_serial_number: Optional[str] = None
    notes: Optional[str] = None


class BatteryAssetUnitOut(Schema):
    id: int
    battery_passport_id: str
    unit_level: str
    chemistry_spec_id: int
    part_id: int
    serialized_item_id: Optional[int] = None
    lot_id: Optional[int] = None
    cell_supplier_id: Optional[int] = None
    parent_unit_id: Optional[int] = None
    production_order_id: Optional[int] = None
    unit_build_id: Optional[int] = None
    delivered_vehicle_id: Optional[int] = None
    manufacture_date: Optional[date] = None
    current_soh_pct: Decimal
    current_soc_pct: Optional[Decimal] = None
    charge_cycles_count: int
    internal_resistance_mohm: Optional[Decimal] = None
    lifecycle_state: str
    bms_serial_number: str
    notes: str
    created_at: datetime
    updated_at: datetime


# --- BatteryTelemetryReading ---
class BatteryTelemetryReadingIn(Schema):
    battery_unit_id: int
    reading_source: str = "EOL"
    recorded_at: Optional[datetime] = None
    pack_voltage_v: Optional[Decimal] = None
    min_cell_voltage_v: Optional[Decimal] = None
    max_cell_voltage_v: Optional[Decimal] = None
    min_temp_c: Optional[Decimal] = None
    max_temp_c: Optional[Decimal] = None
    insulation_resistance_mohm: Optional[Decimal] = None
    state_of_health_pct: Decimal
    state_of_charge_pct: Optional[Decimal] = None
    fault_codes: str = ""
    passed_check: bool = True
    recorded_by_id: Optional[int] = None


class BatteryTelemetryReadingOut(Schema):
    id: int
    battery_unit_id: int
    reading_source: str
    recorded_at: datetime
    pack_voltage_v: Optional[Decimal] = None
    min_cell_voltage_v: Optional[Decimal] = None
    max_cell_voltage_v: Optional[Decimal] = None
    min_temp_c: Optional[Decimal] = None
    max_temp_c: Optional[Decimal] = None
    insulation_resistance_mohm: Optional[Decimal] = None
    state_of_health_pct: Decimal
    state_of_charge_pct: Optional[Decimal] = None
    fault_codes: str
    passed_check: bool
    recorded_by_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime


# --- BatteryEventLog ---
class BatteryEventLogIn(Schema):
    battery_unit_id: int
    event_type: str
    event_timestamp: Optional[datetime] = None
    vin_reference: str = ""
    repair_order_id: Optional[int] = None
    linked_ncr_id: Optional[int] = None
    details: str = ""
    actor_id: Optional[int] = None


class BatteryEventLogOut(Schema):
    id: int
    battery_unit_id: int
    event_type: str
    event_timestamp: datetime
    vin_reference: str
    repair_order_id: Optional[int] = None
    linked_ncr_id: Optional[int] = None
    details: str
    actor_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime