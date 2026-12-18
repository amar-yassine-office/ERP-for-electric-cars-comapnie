from django.db import transaction
from django.utils import timezone
from celery import shared_task

from After_Sales_Service.models import DeliveredVehicleRegistry, ServiceTicket
from Battery_Traceability.models import BatteryAssetUnit
from .cache import (
    invalidate_tcu_cache,
    invalidate_vehicle_live_telemetry_cache,
)
from .models import (
    ChargingSessionRecord,
    TelematicsControlUnit,
    VehicleDiagnosticAlert,
    VehicleTelemetryStream,
)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def ingest_telemetry_packet_task(self, packet_id: int) -> None:
    """Update TCU heartbeat, vehicle odometer/SoH, and battery unit SoC/SoH from telemetry."""
    with transaction.atomic():
        packet = (
            VehicleTelemetryStream.objects.select_for_update()
            .select_related("vehicle", "tcu", "battery_unit")
            .filter(pk=packet_id)
            .first()
        )
        if not packet:
            return

        if packet.tcu_id:
            TelematicsControlUnit.objects.filter(pk=packet.tcu_id).update(
                connectivity_state=TelematicsControlUnit.ConnectivityState.ONLINE,
                last_heartbeat_at=packet.recorded_at,
            )

        vehicle = packet.vehicle
        vehicle_updates = {}
        if packet.odometer_km > vehicle.current_odometer_km:
            vehicle_updates["current_odometer_km"] = packet.odometer_km
        if packet.battery_soh_pct is not None:
            vehicle_updates["latest_battery_soh_pct"] = packet.battery_soh_pct
        if vehicle_updates:
            DeliveredVehicleRegistry.objects.filter(pk=vehicle.pk).update(**vehicle_updates)

        if packet.battery_unit_id:
            battery_updates = {"current_soc_pct": packet.battery_soc_pct}
            if packet.battery_soh_pct is not None:
                battery_updates["current_soh_pct"] = packet.battery_soh_pct
            BatteryAssetUnit.objects.filter(pk=packet.battery_unit_id).update(**battery_updates)

    invalidate_vehicle_live_telemetry_cache(vehicle.pk)
    if packet.tcu_id:
        invalidate_tcu_cache(packet.tcu_id)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def handle_diagnostic_alert_task(self, alert_id: int) -> None:
    """Escalate CRITICAL or HV_EMERGENCY diagnostic alerts and dispatch a ServiceTicket."""
    with transaction.atomic():
        alert = (
            VehicleDiagnosticAlert.objects.select_for_update()
            .select_related("vehicle", "vehicle__owner", "service_ticket")
            .filter(pk=alert_id)
            .first()
        )
        if not alert:
            return

        is_urgent = alert.severity in (
            VehicleDiagnosticAlert.Severity.CRITICAL,
            VehicleDiagnosticAlert.Severity.HV_EMERGENCY,
        )

        if is_urgent and not alert.service_ticket_id:
            ticket_priority = (
                ServiceTicket.Priority.CRITICAL_HV
                if alert.severity == VehicleDiagnosticAlert.Severity.HV_EMERGENCY
                else ServiceTicket.Priority.HIGH
            )
            ticket = ServiceTicket.objects.create(
                ticket_number=f"TKT-{alert.alert_code}",
                vehicle=alert.vehicle,
                customer=alert.vehicle.owner,
                channel=ServiceTicket.Channel.TELEMATICS_ALERT,
                priority=ticket_priority,
                status=ServiceTicket.Status.OPEN,
                dtc_fault_codes=alert.dtc_code,
                symptom_summary=f"[{alert.ecu_source}] DTC {alert.dtc_code}",
                description=(
                    f"Auto-generated from diagnostic alert {alert.alert_code} "
                    f"(severity={alert.severity}, odometer={alert.odometer_at_trigger_km} km). "
                    f"{alert.freeze_frame_summary}"
                ),
            )
            alert.service_ticket = ticket
            alert.status = VehicleDiagnosticAlert.Status.TICKET_CREATED
            alert.save(update_fields=["service_ticket", "status", "updated_at"])

        if is_urgent:
            # Hook urgent telematics / HV safety alert notification here
            pass

    invalidate_vehicle_live_telemetry_cache(alert.vehicle_id)


@shared_task
def refresh_vehicle_telemetry_cache_task(vehicle_id: int) -> None:
    """Refresh cached live telemetry snapshot for a vehicle."""
    invalidate_vehicle_live_telemetry_cache(vehicle_id)