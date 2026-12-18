from django.db import transaction
from celery import shared_task

from After_Sales_Service.models import DeliveredVehicleRegistry
from .cache import (
    invalidate_battery_passport_cache,
    invalidate_chemistry_specs_cache,
)
from .models import (
    BatteryAssetUnit,
    BatteryEventLog,
    BatteryTelemetryReading,
)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def process_telemetry_reading_task(self, reading_id: int) -> None:
    """Update battery SoH/SoC from telemetry and quarantine on check failure or fault codes."""
    with transaction.atomic():
        reading = (
            BatteryTelemetryReading.objects.select_for_update()
            .select_related("battery_unit", "recorded_by")
            .filter(pk=reading_id)
            .first()
        )
        if not reading:
            return

        unit = reading.battery_unit
        unit_updates = {
            "current_soh_pct": reading.state_of_health_pct,
        }
        if reading.state_of_charge_pct is not None:
            unit_updates["current_soc_pct"] = reading.state_of_charge_pct

        has_fault = (not reading.passed_check) or bool(reading.fault_codes.strip())
        if has_fault:
            unit_updates["lifecycle_state"] = BatteryAssetUnit.LifecycleState.QUARANTINED
            BatteryEventLog.objects.create(
                battery_unit=unit,
                event_type=BatteryEventLog.EventType.THERMAL_ALERT,
                event_timestamp=reading.recorded_at,
                vin_reference=(
                    unit.delivered_vehicle.vin if unit.delivered_vehicle_id else ""
                ),
                details=(
                    f"Telemetry check failed ({reading.get_reading_source_display()}). "
                    f"SoH={reading.state_of_health_pct}%, Faults={reading.fault_codes or 'N/A'}"
                ),
                actor=reading.recorded_by,
            )

        BatteryAssetUnit.objects.filter(pk=unit.pk).update(**unit_updates)

    invalidate_battery_passport_cache(unit.pk)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def sync_unit_state_from_event_task(self, event_id: int) -> None:
    """Keep BatteryAssetUnit lifecycle_state and vehicle link aligned with BatteryEventLog."""
    with transaction.atomic():
        event = (
            BatteryEventLog.objects.select_for_update()
            .select_related("battery_unit")
            .filter(pk=event_id)
            .first()
        )
        if not event:
            return

        unit = event.battery_unit
        updates = {}

        if event.event_type == BatteryEventLog.EventType.RECEIVED:
            updates["lifecycle_state"] = BatteryAssetUnit.LifecycleState.INCOMING_TEST
        elif event.event_type == BatteryEventLog.EventType.ASSEMBLED:
            updates["lifecycle_state"] = BatteryAssetUnit.LifecycleState.IN_ASSEMBLY
        elif event.event_type == BatteryEventLog.EventType.EOL_CERTIFIED:
            updates["lifecycle_state"] = BatteryAssetUnit.LifecycleState.EOL_PASSED
        elif event.event_type == BatteryEventLog.EventType.INSTALLED_IN_EV:
            updates["lifecycle_state"] = BatteryAssetUnit.LifecycleState.IN_VEHICLE
            if event.vin_reference:
                vehicle = DeliveredVehicleRegistry.objects.filter(
                    vin=event.vin_reference
                ).first()
                if vehicle:
                    updates["delivered_vehicle_id"] = vehicle.pk
        elif event.event_type == BatteryEventLog.EventType.REMOVED_FROM_EV:
            updates["lifecycle_state"] = BatteryAssetUnit.LifecycleState.IN_SERVICE_REPAIR
            updates["delivered_vehicle_id"] = None
        elif event.event_type in (
            BatteryEventLog.EventType.THERMAL_ALERT,
            BatteryEventLog.EventType.NCR_HOLD,
        ):
            updates["lifecycle_state"] = BatteryAssetUnit.LifecycleState.QUARANTINED
        elif event.event_type == BatteryEventLog.EventType.SECOND_LIFE_TRANSFER:
            updates["lifecycle_state"] = BatteryAssetUnit.LifecycleState.SECOND_LIFE
            updates["delivered_vehicle_id"] = None
        elif event.event_type == BatteryEventLog.EventType.RECYCLED_DISPOSAL:
            updates["lifecycle_state"] = BatteryAssetUnit.LifecycleState.RECYCLED
            updates["delivered_vehicle_id"] = None

        if updates:
            BatteryAssetUnit.objects.filter(pk=unit.pk).update(**updates)

    invalidate_battery_passport_cache(unit.pk)


@shared_task
def refresh_chemistry_specs_cache_task() -> None:
    """Refresh cached active battery chemistry specifications."""
    invalidate_chemistry_specs_cache()