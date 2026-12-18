from typing import Optional
from django.db import transaction

from .cache import (
    get_active_chemistry_specs,
    get_battery_passport_cache,
    invalidate_battery_passport_cache,
    invalidate_chemistry_specs_cache,
)
from .models import (
    BatteryAssetUnit,
    BatteryChemistrySpec,
    BatteryEventLog,
    BatteryTelemetryReading,
)
from .tasks import (
    process_telemetry_reading_task,
    refresh_chemistry_specs_cache_task,
    sync_unit_state_from_event_task,
)


def list_active_chemistry_specs_cached():
    return get_active_chemistry_specs()


def get_battery_passport_summary(battery_unit_id: int) -> Optional[dict]:
    return get_battery_passport_cache(battery_unit_id)


def save_chemistry_spec_service(spec: BatteryChemistrySpec) -> BatteryChemistrySpec:
    spec.save()
    invalidate_chemistry_specs_cache()
    transaction.on_commit(lambda: refresh_chemistry_specs_cache_task.delay())
    return spec


def record_battery_telemetry_service(
    reading: BatteryTelemetryReading,
) -> BatteryTelemetryReading:
    with transaction.atomic():
        reading.save()
        invalidate_battery_passport_cache(reading.battery_unit_id)
        transaction.on_commit(
            lambda: process_telemetry_reading_task.delay(reading.pk)
        )
    return reading


def log_battery_event_service(event: BatteryEventLog) -> BatteryEventLog:
    with transaction.atomic():
        event.save()
        invalidate_battery_passport_cache(event.battery_unit_id)
        transaction.on_commit(
            lambda: sync_unit_state_from_event_task.delay(event.pk)
        )
    return event


def update_battery_unit_service(unit: BatteryAssetUnit) -> BatteryAssetUnit:
    unit.save()
    invalidate_battery_passport_cache(unit.pk)
    return unit