from django.contrib import admin

# Register your models here.
from django.contrib import admin
from .models import (
    ChargingSessionRecord,
    TelematicsControlUnit,
    VehicleDiagnosticAlert,
    VehicleTelemetryStream,
)


@admin.register(TelematicsControlUnit)
class TelematicsControlUnitAdmin(admin.ModelAdmin):
    list_display = (
        "tcu_serial_number",
        "vehicle",
        "imei",
        "iccid_esim",
        "modem_firmware_version",
        "connectivity_state",
        "last_heartbeat_at",
        "telemetry_consent_active",
    )
    list_filter = ("connectivity_state", "telemetry_consent_active")
    search_fields = ("tcu_serial_number", "imei", "iccid_esim", "vehicle__vin")
    autocomplete_fields = ("vehicle",)


@admin.register(VehicleTelemetryStream)
class VehicleTelemetryStreamAdmin(admin.ModelAdmin):
    list_display = (
        "vehicle",
        "recorded_at",
        "vehicle_mode",
        "speed_kmh",
        "odometer_km",
        "battery_soc_pct",
        "battery_soh_pct",
        "hv_pack_voltage_v",
        "max_cell_temp_c",
    )
    list_filter = ("vehicle_mode", "recorded_at")
    search_fields = ("vehicle__vin", "tcu__tcu_serial_number", "battery_unit__battery_passport_id")
    autocomplete_fields = ("vehicle", "tcu", "battery_unit")


@admin.register(ChargingSessionRecord)
class ChargingSessionRecordAdmin(admin.ModelAdmin):
    list_display = (
        "session_id",
        "vehicle",
        "charger_type",
        "station_network",
        "started_at",
        "start_soc_pct",
        "end_soc_pct",
        "energy_delivered_kwh",
        "peak_charging_power_kw",
        "status",
    )
    list_filter = ("charger_type", "status", "started_at")
    search_fields = ("session_id", "vehicle__vin", "station_network", "station_location_name")
    autocomplete_fields = ("vehicle", "battery_unit")


@admin.register(VehicleDiagnosticAlert)
class VehicleDiagnosticAlertAdmin(admin.ModelAdmin):
    list_display = (
        "alert_code",
        "vehicle",
        "ecu_source",
        "dtc_code",
        "severity",
        "status",
        "triggered_at",
        "service_ticket",
        "linked_ncr",
    )
    list_filter = ("severity", "status", "ecu_source", "triggered_at")
    search_fields = (
        "alert_code",
        "vehicle__vin",
        "dtc_code",
        "ecu_source",
        "service_ticket__ticket_number",
    )
    autocomplete_fields = ("vehicle", "battery_unit", "service_ticket", "linked_ncr", "reviewed_by")