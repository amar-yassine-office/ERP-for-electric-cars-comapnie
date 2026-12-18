from typing import List, Optional
from django.shortcuts import get_object_or_404
from django.utils import timezone

from .models import (
    BatteryAssetUnit,
    BatteryChemistrySpec,
    BatteryEventLog,
    BatteryTelemetryReading,
)
from .schema import (
    BatteryAssetUnitIn,
    BatteryAssetUnitPatch,
    BatteryChemistrySpecIn,
    BatteryChemistrySpecPatch,
    BatteryEventLogIn,
    BatteryTelemetryReadingIn,
)


class BatteryTraceabilityAPIService:
    """Service layer handling CRUD and traceability workflows for Battery Traceability."""

    # --- Battery Chemistry Specs ---
    @staticmethod
    def list_chemistry_specs(
        chemistry_type: Optional[str] = None,
        is_active: Optional[bool] = None,
    ) -> List[BatteryChemistrySpec]:
        qs = BatteryChemistrySpec.objects.select_related("program")
        if chemistry_type:
            qs = qs.filter(chemistry_type=chemistry_type)
        if is_active is not None:
            qs = qs.filter(is_active=is_active)
        return list(qs)

    @staticmethod
    def get_chemistry_spec(spec_id: int) -> BatteryChemistrySpec:
        return get_object_or_404(BatteryChemistrySpec, id=spec_id)

    @staticmethod
    def create_chemistry_spec(payload: BatteryChemistrySpecIn) -> BatteryChemistrySpec:
        return BatteryChemistrySpec.objects.create(**payload.dict())

    @staticmethod
    def patch_chemistry_spec(spec_id: int, payload: BatteryChemistrySpecPatch) -> BatteryChemistrySpec:
        obj = get_object_or_404(BatteryChemistrySpec, id=spec_id)
        for attr, value in payload.dict(exclude_unset=True).items():
            setattr(obj, attr, value)
        obj.save()
        return obj

    # --- Battery Asset Units ---
    @staticmethod
    def list_battery_units(
        passport_id: Optional[str] = None,
        unit_level: Optional[str] = None,
        lifecycle_state: Optional[str] = None,
    ) -> List[BatteryAssetUnit]:
        qs = BatteryAssetUnit.objects.select_related(
            "chemistry_spec", "part", "parent_unit", "delivered_vehicle"
        )
        if passport_id:
            qs = qs.filter(battery_passport_id__icontains=passport_id)
        if unit_level:
            qs = qs.filter(unit_level=unit_level)
        if lifecycle_state:
            qs = qs.filter(lifecycle_state=lifecycle_state)
        return list(qs)

    @staticmethod
    def get_battery_unit(unit_id: int) -> BatteryAssetUnit:
        return get_object_or_404(BatteryAssetUnit, id=unit_id)

    @staticmethod
    def create_battery_unit(payload: BatteryAssetUnitIn) -> BatteryAssetUnit:
        return BatteryAssetUnit.objects.create(**payload.dict())

    @staticmethod
    def patch_battery_unit(unit_id: int, payload: BatteryAssetUnitPatch) -> BatteryAssetUnit:
        obj = get_object_or_404(BatteryAssetUnit, id=unit_id)
        for attr, value in payload.dict(exclude_unset=True).items():
            setattr(obj, attr, value)
        obj.save()
        return obj

    # --- Battery Telemetry Readings ---
    @staticmethod
    def list_telemetry_readings(
        battery_unit_id: Optional[int] = None,
        reading_source: Optional[str] = None,
        passed_check: Optional[bool] = None,
    ) -> List[BatteryTelemetryReading]:
        qs = BatteryTelemetryReading.objects.select_related("battery_unit", "recorded_by")
        if battery_unit_id is not None:
            qs = qs.filter(battery_unit_id=battery_unit_id)
        if reading_source:
            qs = qs.filter(reading_source=reading_source)
        if passed_check is not None:
            qs = qs.filter(passed_check=passed_check)
        return list(qs)

    @staticmethod
    def create_telemetry_reading(payload: BatteryTelemetryReadingIn) -> BatteryTelemetryReading:
        data = payload.dict()
        if not data.get("recorded_at"):
            data["recorded_at"] = timezone.now()
        reading = BatteryTelemetryReading.objects.create(**data)

        unit = reading.battery_unit
        unit.current_soh_pct = reading.state_of_health_pct
        update_fields = ["current_soh_pct", "updated_at"]
        if reading.state_of_charge_pct is not None:
            unit.current_soc_pct = reading.state_of_charge_pct
            update_fields.append("current_soc_pct")
        unit.save(update_fields=update_fields)
        return reading

    # --- Battery Event Logs ---
    @staticmethod
    def list_event_logs(
        battery_unit_id: Optional[int] = None,
        event_type: Optional[str] = None,
        vin_reference: Optional[str] = None,
    ) -> List[BatteryEventLog]:
        qs = BatteryEventLog.objects.select_related("battery_unit", "repair_order", "linked_ncr", "actor")
        if battery_unit_id is not None:
            qs = qs.filter(battery_unit_id=battery_unit_id)
        if event_type:
            qs = qs.filter(event_type=event_type)
        if vin_reference:
            qs = qs.filter(vin_reference__icontains=vin_reference)
        return list(qs)

    @staticmethod
    def create_event_log(payload: BatteryEventLogIn) -> BatteryEventLog:
        data = payload.dict()
        if not data.get("event_timestamp"):
            data["event_timestamp"] = timezone.now()
        return BatteryEventLog.objects.create(**data)