from typing import List, Optional
from ninja import Router
from ninja_jwt.authentication import JWTAuth

from .rest_api_service import BatteryTraceabilityAPIService
from .schema import (
    BatteryAssetUnitIn,
    BatteryAssetUnitOut,
    BatteryAssetUnitPatch,
    BatteryChemistrySpecIn,
    BatteryChemistrySpecOut,
    BatteryChemistrySpecPatch,
    BatteryEventLogIn,
    BatteryEventLogOut,
    BatteryTelemetryReadingIn,
    BatteryTelemetryReadingOut,
)

router = Router(tags=["Battery Traceability"], auth=JWTAuth())


# --- Battery Chemistry Specs ---
@router.get("/chemistry-specs", response=List[BatteryChemistrySpecOut])
def list_chemistry_specs(request, chemistry_type: Optional[str] = None, is_active: Optional[bool] = None):
    return BatteryTraceabilityAPIService.list_chemistry_specs(
        chemistry_type=chemistry_type,
        is_active=is_active,
    )


@router.get("/chemistry-specs/{spec_id}", response=BatteryChemistrySpecOut)
def get_chemistry_spec(request, spec_id: int):
    return BatteryTraceabilityAPIService.get_chemistry_spec(spec_id)


@router.post("/chemistry-specs", response={201: BatteryChemistrySpecOut})
def create_chemistry_spec(request, payload: BatteryChemistrySpecIn):
    return 201, BatteryTraceabilityAPIService.create_chemistry_spec(payload)


@router.patch("/chemistry-specs/{spec_id}", response=BatteryChemistrySpecOut)
def patch_chemistry_spec(request, spec_id: int, payload: BatteryChemistrySpecPatch):
    return BatteryTraceabilityAPIService.patch_chemistry_spec(spec_id, payload)


# --- Battery Asset Units ---
@router.get("/units", response=List[BatteryAssetUnitOut])
def list_battery_units(
    request,
    passport_id: Optional[str] = None,
    unit_level: Optional[str] = None,
    lifecycle_state: Optional[str] = None,
):
    return BatteryTraceabilityAPIService.list_battery_units(
        passport_id=passport_id,
        unit_level=unit_level,
        lifecycle_state=lifecycle_state,
    )


@router.get("/units/{unit_id}", response=BatteryAssetUnitOut)
def get_battery_unit(request, unit_id: int):
    return BatteryTraceabilityAPIService.get_battery_unit(unit_id)


@router.post("/units", response={201: BatteryAssetUnitOut})
def create_battery_unit(request, payload: BatteryAssetUnitIn):
    return 201, BatteryTraceabilityAPIService.create_battery_unit(payload)


@router.patch("/units/{unit_id}", response=BatteryAssetUnitOut)
def patch_battery_unit(request, unit_id: int, payload: BatteryAssetUnitPatch):
    return BatteryTraceabilityAPIService.patch_battery_unit(unit_id, payload)


# --- Battery Telemetry Readings ---
@router.get("/telemetry", response=List[BatteryTelemetryReadingOut])
def list_telemetry_readings(
    request,
    battery_unit_id: Optional[int] = None,
    reading_source: Optional[str] = None,
    passed_check: Optional[bool] = None,
):
    return BatteryTraceabilityAPIService.list_telemetry_readings(
        battery_unit_id=battery_unit_id,
        reading_source=reading_source,
        passed_check=passed_check,
    )


@router.post("/telemetry", response={201: BatteryTelemetryReadingOut})
def create_telemetry_reading(request, payload: BatteryTelemetryReadingIn):
    return 201, BatteryTraceabilityAPIService.create_telemetry_reading(payload)


# --- Battery Event Logs ---
@router.get("/events", response=List[BatteryEventLogOut])
def list_event_logs(
    request,
    battery_unit_id: Optional[int] = None,
    event_type: Optional[str] = None,
    vin_reference: Optional[str] = None,
):
    return BatteryTraceabilityAPIService.list_event_logs(
        battery_unit_id=battery_unit_id,
        event_type=event_type,
        vin_reference=vin_reference,
    )


@router.post("/events", response={201: BatteryEventLogOut})
def create_event_log(request, payload: BatteryEventLogIn):
    return 201, BatteryTraceabilityAPIService.create_event_log(payload)