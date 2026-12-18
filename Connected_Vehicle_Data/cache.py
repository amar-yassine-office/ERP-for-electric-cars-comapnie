from typing import Any, Optional
from django.core.cache import cache

from .models import (
    ChargingSessionRecord,
    TelematicsControlUnit,
    VehicleDiagnosticAlert,
    VehicleTelemetryStream,
)

VEHICLE_LIVE_KEY_PREFIX = "connected_vehicle:live_snapshot:v1"
TCU_STATE_KEY_PREFIX = "connected_vehicle:tcu_state:v1"

LIVE_TTL_SECONDS = 60 * 3       # 3 minutes for live telematics
DEFAULT_TTL_SECONDS = 60 * 10   # 10 minutes for TCU state


def _vehicle_live_key(vehicle_id: int) -> str:
    return f"{VEHICLE_LIVE_KEY_PREFIX}:{vehicle_id}"


def _tcu_state_key(tcu_id: int) -> str:
    return f"{TCU_STATE_KEY_PREFIX}:{tcu_id}"


def get_vehicle_live_telemetry_cache(vehicle_id: int) -> Optional[dict[str, Any]]:
    key = _vehicle_live_key(vehicle_id)
    cached = cache.get(key)
    if cached is not None:
        return cached

    latest_packet = (
        VehicleTelemetryStream.objects.filter(vehicle_id=vehicle_id)
        .order_by("-recorded_at", "-id")
        .first()
    )
    active_alerts = list(
        VehicleDiagnosticAlert.objects.filter(
            vehicle_id=vehicle_id,
            status=VehicleDiagnosticAlert.Status.ACTIVE,
        )
        .order_by("-triggered_at")
        .values("id", "alert_code", "ecu_source", "dtc_code", "severity", "triggered_at")
    )
    latest_session = (
        ChargingSessionRecord.objects.filter(vehicle_id=vehicle_id)
        .order_by("-started_at", "-id")
        .first()
    )

    if not latest_packet and not active_alerts and not latest_session:
        return None

    snapshot = {
        "vehicle_id": vehicle_id,
        "latest_packet": (
            {
                "id": latest_packet.pk,
                "recorded_at": latest_packet.recorded_at.isoformat(),
                "vehicle_mode": latest_packet.vehicle_mode,
                "latitude": str(latest_packet.latitude) if latest_packet.latitude is not None else None,
                "longitude": str(latest_packet.longitude) if latest_packet.longitude is not None else None,
                "speed_kmh": str(latest_packet.speed_kmh),
                "odometer_km": latest_packet.odometer_km,
                "battery_soc_pct": str(latest_packet.battery_soc_pct),
                "battery_soh_pct": (
                    str(latest_packet.battery_soh_pct)
                    if latest_packet.battery_soh_pct is not None
                    else None
                ),
                "estimated_range_km": latest_packet.estimated_range_km,
            }
            if latest_packet
            else None
        ),
        "active_alerts": active_alerts,
        "latest_charging_session": (
            {
                "session_id": latest_session.session_id,
                "charger_type": latest_session.charger_type,
                "status": latest_session.status,
                "energy_delivered_kwh": str(latest_session.energy_delivered_kwh),
                "peak_charging_power_kw": str(latest_session.peak_charging_power_kw),
                "started_at": latest_session.started_at.isoformat(),
            }
            if latest_session
            else None
        ),
    }
    cache.set(key, snapshot, timeout=LIVE_TTL_SECONDS)
    return snapshot


def invalidate_vehicle_live_telemetry_cache(vehicle_id: int) -> None:
    cache.delete(_vehicle_live_key(vehicle_id))


def get_tcu_state_cache(tcu_id: int) -> Optional[dict[str, Any]]:
    key = _tcu_state_key(tcu_id)
    cached = cache.get(key)
    if cached is not None:
        return cached

    tcu = (
        TelematicsControlUnit.objects.select_related("vehicle")
        .filter(pk=tcu_id)
        .first()
    )
    if not tcu:
        return None

    state = {
        "tcu_id": tcu.pk,
        "tcu_serial_number": tcu.tcu_serial_number,
        "vehicle_id": tcu.vehicle_id,
        "vin": tcu.vehicle.vin,
        "connectivity_state": tcu.connectivity_state,
        "modem_firmware_version": tcu.modem_firmware_version,
        "telemetry_consent_active": tcu.telemetry_consent_active,
        "last_heartbeat_at": tcu.last_heartbeat_at.isoformat() if tcu.last_heartbeat_at else None,
    }
    cache.set(key, state, timeout=DEFAULT_TTL_SECONDS)
    return state


def invalidate_tcu_cache(tcu_id: int) -> None:
    cache.delete(_tcu_state_key(tcu_id))