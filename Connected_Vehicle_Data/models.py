from django.db import models

# Create your models here.
from decimal import Decimal
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class TimeStampedModel(models.Model):
    """Abstract base model adding audit timestamps."""

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class TelematicsControlUnit(TimeStampedModel):
    """In-vehicle Telematics Control Unit (TCU / Modem / eSIM) provisioning and connectivity state."""

    class ConnectivityState(models.TextChoices):
        PROVISIONED = "PROVISIONED", "Provisioned / Factory Bench"
        ONLINE = "ONLINE", "Online & Streaming"
        SLEEP = "SLEEP", "Deep Sleep / Parked"
        OFFLINE = "OFFLINE", "Offline / Signal Lost"
        SUSPENDED = "SUSPENDED", "SIM / Service Suspended"

    tcu_serial_number = models.CharField(max_length=64, unique=True)
    imei = models.CharField(max_length=32, unique=True)
    iccid_esim = models.CharField(max_length=40, unique=True)
    vehicle = models.OneToOneField(
        "After_Sales_Service.DeliveredVehicleRegistry",
        on_delete=models.CASCADE,
        related_name="tcu_device",
    )
    modem_firmware_version = models.CharField(max_length=64, blank=True)
    connectivity_state = models.CharField(
        max_length=16,
        choices=ConnectivityState.choices,
        default=ConnectivityState.PROVISIONED,
    )
    last_heartbeat_at = models.DateTimeField(null=True, blank=True)
    telemetry_consent_active = models.BooleanField(
        default=True,
        help_text="Customer data-sharing / GDPR / connected-services consent flag.",
    )

    class Meta:
        verbose_name = "Telematics control unit (TCU)"
        verbose_name_plural = "Telematics control units (TCUs)"
        ordering = ["-last_heartbeat_at", "tcu_serial_number"]

    def __str__(self) -> str:
        return f"{self.tcu_serial_number} ({self.vehicle.vin}) [{self.connectivity_state}]"


class VehicleTelemetryStream(TimeStampedModel):
    """Periodic connected-vehicle telemetry packet (GPS, speed, HV pack SoC/SoH, temperatures)."""

    class VehicleMode(models.TextChoices):
        PARKED = "PARKED", "Parked / Standby"
        DRIVING = "DRIVING", "Driving"
        AC_CHARGING = "AC_CHARGE", "AC Charging"
        DC_FAST_CHARGING = "DC_CHARGE", "DC Fast Charging"
        OTA_UPDATING = "OTA", "OTA Update Mode"
        FAULT_LIMP = "FAULT", "Fault / Limp-Home Mode"

    vehicle = models.ForeignKey(
        "After_Sales_Service.DeliveredVehicleRegistry",
        on_delete=models.CASCADE,
        related_name="telemetry_packets",
    )
    tcu = models.ForeignKey(
        TelematicsControlUnit,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="telemetry_packets",
    )
    battery_unit = models.ForeignKey(
        "Battery_Traceability.BatteryAssetUnit",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="vehicle_telemetry_packets",
    )
    recorded_at = models.DateTimeField(default=timezone.now, db_index=True)
    vehicle_mode = models.CharField(
        max_length=16,
        choices=VehicleMode.choices,
        default=VehicleMode.PARKED,
    )
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    speed_kmh = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    odometer_km = models.PositiveIntegerField(default=0)
    battery_soc_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("100.00"))],
    )
    battery_soh_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("100.00"))],
    )
    hv_pack_voltage_v = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    hv_pack_current_a = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    max_cell_temp_c = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    min_cell_temp_c = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    ambient_temp_c = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    estimated_range_km = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "Vehicle telemetry packet"
        verbose_name_plural = "Vehicle telemetry packets"
        ordering = ["-recorded_at", "vehicle__vin"]

    def __str__(self) -> str:
        return f"{self.vehicle.vin} @ {self.recorded_at:%Y-%m-%d %H:%M} | SoC {self.battery_soc_pct}% [{self.vehicle_mode}]"


class ChargingSessionRecord(TimeStampedModel):
    """EV AC/DC charging session log tracking energy delivered, peak power, thermal peak, and cost."""

    class ChargerType(models.TextChoices):
        AC_LEVEL_1_2 = "AC", "AC Home / Destination Charger"
        DC_FAST = "DC_FAST", "DC Fast Charger (CCS / NACS / GB/T)"
        ULTRA_FAST_800V = "DC_ULTRA", "800V Ultra-Fast HPC Charger"
        V2G_BIDIRECTIONAL = "V2G", "Bidirectional V2G / V2L Discharge"

    class SessionStatus(models.TextChoices):
        ACTIVE = "ACTIVE", "Charging in Progress"
        COMPLETED = "COMPLETED", "Completed Normally"
        INTERRUPTED = "INTERRUPTED", "Interrupted by User / Station"
        FAULT_ABORTED = "FAULT", "Aborted due to BMS / Charger Fault"

    session_id = models.CharField(max_length=64, unique=True)
    vehicle = models.ForeignKey(
        "After_Sales_Service.DeliveredVehicleRegistry",
        on_delete=models.CASCADE,
        related_name="charging_sessions",
    )
    battery_unit = models.ForeignKey(
        "Battery_Traceability.BatteryAssetUnit",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="charging_sessions",
    )
    charger_type = models.CharField(
        max_length=16,
        choices=ChargerType.choices,
        default=ChargerType.DC_FAST,
    )
    station_network = models.CharField(max_length=120, blank=True)
    station_location_name = models.CharField(max_length=180, blank=True)
    started_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)
    start_soc_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("100.00"))],
    )
    end_soc_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("100.00"))],
    )
    energy_delivered_kwh = models.DecimalField(
        max_digits=9,
        decimal_places=3,
        default=Decimal("0.000"),
        validators=[MinValueValidator(Decimal("0.000"))],
    )
    peak_charging_power_kw = models.DecimalField(
        max_digits=7,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    max_battery_temp_c = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    session_cost = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    currency_code = models.CharField(max_length=8, default="USD")
    status = models.CharField(
        max_length=16,
        choices=SessionStatus.choices,
        default=SessionStatus.ACTIVE,
    )

    class Meta:
        verbose_name = "Charging session record"
        verbose_name_plural = "Charging session records"
        ordering = ["-started_at", "-session_id"]

    def __str__(self) -> str:
        return f"{self.session_id} ({self.vehicle.vin}) | {self.energy_delivered_kwh} kWh [{self.status}]"


class VehicleDiagnosticAlert(TimeStampedModel):
    """Real-time DTC fault or predictive maintenance alert streamed from a connected EV."""

    class Severity(models.TextChoices):
        INFO = "INFO", "Informational / Driver Advisory"
        WARNING = "WARNING", "Warning / Service Soon"
        CRITICAL = "CRITICAL", "Critical / Pull Over Safely"
        HV_EMERGENCY = "HV_EMERG", "HV Isolation / Thermal Runaway Alert"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active Fault"
        ACKNOWLEDGED = "ACK", "Acknowledged by Fleet / Support"
        TICKET_CREATED = "TICKETED", "Service Ticket Dispatched"
        CLEARED = "CLEARED", "Cleared / Resolved"

    alert_code = models.CharField(max_length=40, unique=True)
    vehicle = models.ForeignKey(
        "After_Sales_Service.DeliveredVehicleRegistry",
        on_delete=models.CASCADE,
        related_name="diagnostic_alerts",
    )
    battery_unit = models.ForeignKey(
        "Battery_Traceability.BatteryAssetUnit",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="diagnostic_alerts",
    )
    ecu_source = models.CharField(
        max_length=64,
        help_text="Source ECU code (e.g., BMS, INVERTER, OBC, ADAS_CTRL, THERMAL).",
    )
    dtc_code = models.CharField(max_length=40, help_text="e.g., P0AA6, P0A80, U0100.")
    severity = models.CharField(
        max_length=16,
        choices=Severity.choices,
        default=Severity.WARNING,
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    triggered_at = models.DateTimeField(default=timezone.now)
    cleared_at = models.DateTimeField(null=True, blank=True)
    odometer_at_trigger_km = models.PositiveIntegerField(default=0)
    freeze_frame_summary = models.TextField(blank=True)
    service_ticket = models.ForeignKey(
        "After_Sales_Service.ServiceTicket",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="telematics_alerts",
    )
    linked_ncr = models.ForeignKey(
        "Quality_Management.NonConformanceReport",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="telematics_alerts",
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_vehicle_alerts",
    )

    class Meta:
        verbose_name = "Vehicle diagnostic alert"
        verbose_name_plural = "Vehicle diagnostic alerts"
        ordering = ["-triggered_at", "-alert_code"]

    def __str__(self) -> str:
        return f"{self.alert_code} | {self.vehicle.vin} [{self.dtc_code} / {self.severity}]"