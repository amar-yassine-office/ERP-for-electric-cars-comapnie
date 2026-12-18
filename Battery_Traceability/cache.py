from typing import Any, Optional
from django.core.cache import cache

from .models import (
    BatteryAssetUnit,
    BatteryChemistrySpec,
    BatteryEventLog,
    BatteryTelemetryReading,
)

ACTIVE_CHEMISTRY_SPECS_KEY = "battery_traceability:active_chemistry_specs:v1"
BATTERY_PASSPORT_KEY_PREFIX = "battery_traceability:passport:v1"

DEFAULT_TTL_SECONDS = 60 * 15  # 15 minutes
LONG_TTL_SECONDS = 60 * 60    # 1 hour


def _battery_passport_key(battery_unit_id: int) -> str:
    return f"{BATTERY_PASSPORT_KEY_PREFIX}:{battery_unit_id}"


def get_active_chemistry_specs() -> list[dict[str, Any]]:
    cached = cache.get(ACTIVE_CHEMISTRY_SPECS_KEY)
    if cached is not None:
        return cached

    specs = list(
        BatteryChemistrySpec.objects.filter(is_active=True).values(
            "id",
            "code",
            "name",
            "chemistry_type",
            "nominal_cell_voltage_v",
            "nominal_capacity_ah",
            "pack_nominal_voltage_v",
            "pack_energy_kwh",
            "recycled_cobalt_pct",
            "recycled_lithium_pct",
            "carbon_footprint_kg_co2e_per_kwh",
            "program_id",
        )
    )
    cache.set(ACTIVE_CHEMISTRY_SPECS_KEY, specs, timeout=LONG_TTL_SECONDS)
    return specs


def invalidate_chemistry_specs_cache() -> None:
    cache.delete(ACTIVE_CHEMISTRY_SPECS_KEY)


def get_battery_passport_cache(battery_unit_id: int) -> Optional[dict[str, Any]]:
    key = _battery_passport_key(battery_unit_id)
    cached = cache.get(key)
    if cached is not None:
        return cached

    unit = (
        BatteryAssetUnit.objects.select_related(
            "chemistry_spec",
            "part",
            "parent_unit",
            "delivered_vehicle",
        )
        .filter(pk=battery_unit_id)
        .first()
    )
    if not unit:
        return None

    latest_reading = (
        BatteryTelemetryReading.objects.filter(battery_unit=unit)
        .order_by("-recorded_at")
        .first()
    )
    recent_events = list(
        BatteryEventLog.objects.filter(battery_unit=unit)
        .order_by("-event_timestamp", "-id")[:10]
        .values("id", "event_type", "event_timestamp", "vin_reference", "details")
    )

    passport = {
        "id": unit.pk,
        "battery_passport_id": unit.battery_passport_id,
        "unit_level": unit.unit_level,
        "lifecycle_state": unit.lifecycle_state,
        "bms_serial_number": unit.bms_serial_number,
        "current_soh_pct": str(unit.current_soh_pct),
        "current_soc_pct": (
            str(unit.current_soc_pct) if unit.current_soc_pct is not None else None
        ),
        "charge_cycles_count": unit.charge_cycles_count,
        "internal_resistance_mohm": (
            str(unit.internal_resistance_mohm)
            if unit.internal_resistance_mohm is not None
            else None
        ),
        "chemistry": {
            "id": unit.chemistry_spec.pk,
            "code": unit.chemistry_spec.code,
            "chemistry_type": unit.chemistry_spec.chemistry_type,
            "pack_energy_kwh": str(unit.chemistry_spec.pack_energy_kwh),
            "carbon_footprint_kg_co2e_per_kwh": (
                str(unit.chemistry_spec.carbon_footprint_kg_co2e_per_kwh)
                if unit.chemistry_spec.carbon_footprint_kg_co2e_per_kwh is not None
                else None
            ),
        },
        "parent_unit_id": unit.parent_unit_id,
        "delivered_vehicle_vin": (
            unit.delivered_vehicle.vin if unit.delivered_vehicle else None
        ),
        "latest_telemetry": (
            {
                "id": latest_reading.pk,
                "reading_source": latest_reading.reading_source,
                "recorded_at": latest_reading.recorded_at.isoformat(),
                "state_of_health_pct": str(latest_reading.state_of_health_pct),
                "passed_check": latest_reading.passed_check,
                "fault_codes": latest_reading.fault_codes,
            }
            if latest_reading
            else None
        ),
        "recent_events": recent_events,
    }
    cache.set(key, passport, timeout=DEFAULT_TTL_SECONDS)
    return passport


def invalidate_battery_passport_cache(battery_unit_id: int) -> None:
    cache.delete(_battery_passport_key(battery_unit_id))