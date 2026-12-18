from typing import Optional
from django.db import transaction
from django.utils import timezone

from .cache import (
    get_tcu_state_cache,
    get_vehicle_live_telemetry_cache,
    invalidate_tcu_cache,
    invalidate_vehicle_live_telemetry_cache,
)
from .models import (
    ChargingSessionRecord,
    TelematicsControlUnit,
    VehicleDiagnosticAlert,
    VehicleTelemetryStream,
)
from .tasks import (
    handle_diagnostic_alert_task,
    ingest_telemetry_packet_task,
    refresh_vehicle_telemetry_cache_task,
)


def get_vehicle_live_telemetry_summary(vehicle_id: int) -> Optional[dict]:
    return get_vehicle_live_telemetry_cache(vehicle_id)


def get_tcu_state_summary(tcu_id: int) -> Optional[dict]:
    return get_tcu_state_cache(tcu_id)


def ingest_telemetry_packet_service(
    packet: VehicleTelemetryStream,
) -> VehicleTelemetryStream:
    with transaction.atomic():
        packet.save()
        invalidate_vehicle_live_telemetry_cache(packet.vehicle_id)
        if packet.tcu_id:
            invalidate_tcu_cache(packet.tcu_id)
        transaction.on_commit(
            lambda: ingest_telemetry_packet_task.delay(packet.pk)
        )
    return packet


def create_diagnostic_alert_service(
    alert: VehicleDiagnosticAlert,
) -> VehicleDiagnosticAlert:
    with transaction.atomic():
        alert.save()
        invalidate_vehicle_live_telemetry_cache(alert.vehicle_id)
        transaction.on_commit(
            lambda: handle_diagnostic_alert_task.delay(alert.pk)
        )
    return alert


def resolve_diagnostic_alert_service(
    alert: VehicleDiagnosticAlert,
) -> VehicleDiagnosticAlert:
    with transaction.atomic():
        alert.status = VehicleDiagnosticAlert.Status.CLEARED
        if not alert.cleared_at:
            alert.cleared_at = timezone.now()
        alert.save(update_fields=["status", "cleared_at", "updated_at"])
        invalidate_vehicle_live_telemetry_cache(alert.vehicle_id)
        transaction.on_commit(
            lambda: refresh_vehicle_telemetry_cache_task.delay(alert.vehicle_id)
        )
    return alert


def update_charging_session_service(
    session: ChargingSessionRecord,
    new_status: str,
    end_soc_pct=None,
    energy_delivered_kwh=None,
    peak_charging_power_kw=None,
) -> ChargingSessionRecord:
    with transaction.atomic():
        session.status = new_status
        if new_status != ChargingSessionRecord.SessionStatus.ACTIVE and not session.ended_at:
            session.ended_at = timezone.now()
        if end_soc_pct is not None:
            session.end_soc_pct = end_soc_pct
        if energy_delivered_kwh is not None:
            session.energy_delivered_kwh = energy_delivered_kwh
        if peak_charging_power_kw is not None:
            session.peak_charging_power_kw = peak_charging_power_kw
        session.save()

        invalidate_vehicle_live_telemetry_cache(session.vehicle_id)
        transaction.on_commit(
            lambda: refresh_vehicle_telemetry_cache_task.delay(session.vehicle_id)
        )
    return session


def update_tcu_connectivity_service(
    tcu: TelematicsControlUnit,
    new_state: str,
) -> TelematicsControlUnit:
    with transaction.atomic():
        tcu.connectivity_state = new_state
        if new_state == TelematicsControlUnit.ConnectivityState.ONLINE:
            tcu.last_heartbeat_at = timezone.now()
        tcu.save(update_fields=["connectivity_state", "last_heartbeat_at", "updated_at"])
        invalidate_tcu_cache(tcu.pk)
        invalidate_vehicle_live_telemetry_cache(tcu.vehicle_id)
    return tcu