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


class BatteryChemistrySpec(TimeStampedModel):
    """Cell chemistry, nominal voltage, capacity, and safety/passport baseline specification."""

    class ChemistryType(models.TextChoices):
        NMC = "NMC", "Nickel Manganese Cobalt (NMC)"
        NCA = "NCA", "Nickel Cobalt Aluminum (NCA)"
        LFP = "LFP", "Lithium Iron Phosphate (LFP)"
        LMFP = "LMFP", "Lithium Manganese Iron Phosphate (LMFP)"
        SOLID_STATE = "SOLID_STATE", "Solid-State / Semi-Solid"
        SODIUM_ION = "SODIUM_ION", "Sodium-Ion"

    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=160)
    chemistry_type = models.CharField(
        max_length=16,
        choices=ChemistryType.choices,
        default=ChemistryType.LFP,
    )
    nominal_cell_voltage_v = models.DecimalField(
        max_digits=6,
        decimal_places=3,
        validators=[MinValueValidator(Decimal("0.100"))],
    )
    nominal_capacity_ah = models.DecimalField(
        max_digits=8,
        decimal_places=3,
        validators=[MinValueValidator(Decimal("0.001"))],
    )
    pack_nominal_voltage_v = models.DecimalField(
        max_digits=7,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("12.00"))],
    )
    pack_energy_kwh = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.10"))],
    )
    recycled_cobalt_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("100.00"))],
    )
    recycled_lithium_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("100.00"))],
    )
    carbon_footprint_kg_co2e_per_kwh = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    program = models.ForeignKey(
        "Product_Engineering.VehicleProgram",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="battery_chemistries",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Battery chemistry specification"
        verbose_name_plural = "Battery chemistry specifications"
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name} [{self.chemistry_type}]"


class BatteryAssetUnit(TimeStampedModel):
    """Traceable EV battery asset: individual Cell, Module, or full High-Voltage Battery Pack."""

    class UnitLevel(models.TextChoices):
        CELL = "CELL", "Battery Cell"
        MODULE = "MODULE", "Battery Module"
        PACK = "PACK", "High-Voltage Battery Pack"

    class LifecycleState(models.TextChoices):
        INCOMING_TEST = "IQC_TEST", "Incoming / Cell Grading"
        IN_ASSEMBLY = "IN_BUILD", "In Module / Pack Assembly"
        EOL_PASSED = "EOL_OK", "Passed EOL & Ready"
        IN_VEHICLE = "IN_VEHICLE", "Installed in EV"
        QUARANTINED = "QUARANTINE", "Safety / Thermal Quarantine"
        IN_SERVICE_REPAIR = "REPAIR", "Under Service / Reconditioning"
        SECOND_LIFE = "SECOND_LIFE", "Second-Life / Energy Storage"
        RECYCLED = "RECYCLED", "Recycled / End-of-Life"

    battery_passport_id = models.CharField(
        max_length=64,
        unique=True,
        help_text="Unique Battery Passport / QR / barcode / serial identifier.",
    )
    unit_level = models.CharField(
        max_length=12,
        choices=UnitLevel.choices,
        default=UnitLevel.PACK,
    )
    chemistry_spec = models.ForeignKey(
        BatteryChemistrySpec,
        on_delete=models.PROTECT,
        related_name="battery_units",
    )
    part = models.ForeignKey(
        "stock.Part",
        on_delete=models.PROTECT,
        related_name="battery_units",
    )
    serialized_item = models.OneToOneField(
        "stock.SerializedItem",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="battery_unit",
    )
    lot = models.ForeignKey(
        "stock.StockLot",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="battery_units",
    )
    cell_supplier = models.ForeignKey(
        "stock.Supplier",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="supplied_battery_units",
    )
    parent_unit = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="child_units",
        help_text="Parent Module (if Cell) or parent HV Pack (if Module).",
    )
    production_order = models.ForeignKey(
        "Production_Planning.ProductionOrder",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="battery_units",
    )
    unit_build = models.ForeignKey(
        "Shop_Floor.UnitBuildRecord",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="battery_units",
    )
    delivered_vehicle = models.ForeignKey(
        "After_Sales_Service.DeliveredVehicleRegistry",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="installed_batteries",
    )
    manufacture_date = models.DateField(null=True, blank=True)
    current_soh_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("100.00"),
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("100.00"))],
    )
    current_soc_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("100.00"))],
    )
    charge_cycles_count = models.PositiveIntegerField(default=0)
    internal_resistance_mohm = models.DecimalField(
        max_digits=8,
        decimal_places=3,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.000"))],
    )
    lifecycle_state = models.CharField(
        max_length=16,
        choices=LifecycleState.choices,
        default=LifecycleState.INCOMING_TEST,
    )
    bms_serial_number = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        verbose_name = "Battery asset unit"
        verbose_name_plural = "Battery asset units"
        ordering = ["-created_at", "battery_passport_id"]

    def __str__(self) -> str:
        return f"{self.battery_passport_id} [{self.unit_level} / {self.lifecycle_state}]"


class BatteryTelemetryReading(TimeStampedModel):
    """EOL test bench, BMS diagnostic, or field telemetry snapshot for a BatteryAssetUnit."""

    class ReadingSource(models.TextChoices):
        EOL_BENCH = "EOL", "End-of-Line Test Bench"
        BMS_TELEMETRY = "BMS", "Vehicle / Pack BMS Telemetry"
        SERVICE_BAY = "SERVICE", "Service Bay Diagnostic Tool"
        CELL_GRADING = "GRADING", "Incoming Cell Grading / OCV"

    battery_unit = models.ForeignKey(
        BatteryAssetUnit,
        on_delete=models.CASCADE,
        related_name="telemetry_readings",
    )
    reading_source = models.CharField(
        max_length=12,
        choices=ReadingSource.choices,
        default=ReadingSource.EOL_BENCH,
    )
    recorded_at = models.DateTimeField(default=timezone.now)
    pack_voltage_v = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    min_cell_voltage_v = models.DecimalField(max_digits=6, decimal_places=4, null=True, blank=True)
    max_cell_voltage_v = models.DecimalField(max_digits=6, decimal_places=4, null=True, blank=True)
    min_temp_c = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    max_temp_c = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    insulation_resistance_mohm = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
    )
    state_of_health_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("100.00"))],
    )
    state_of_charge_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("100.00"))],
    )
    fault_codes = models.CharField(max_length=255, blank=True)
    passed_check = models.BooleanField(default=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="battery_telemetry_readings",
    )

    class Meta:
        verbose_name = "Battery telemetry reading"
        verbose_name_plural = "Battery telemetry readings"
        ordering = ["-recorded_at"]

    def __str__(self) -> str:
        return f"{self.battery_unit.battery_passport_id} @ {self.recorded_at:%Y-%m-%d %H:%M} (SoH {self.state_of_health_pct}%)"


class BatteryEventLog(TimeStampedModel):
    """Immutable-style lifecycle custody and event trail (assembly, VIN install, swap, NCR, recycle)."""

    class EventType(models.TextChoices):
        RECEIVED = "RECEIVED", "Received / Graded"
        ASSEMBLED = "ASSEMBLED", "Assembled into Module / Pack"
        EOL_CERTIFIED = "EOL_CERT", "EOL Certified"
        INSTALLED_IN_EV = "INSTALLED", "Installed in Vehicle VIN"
        REMOVED_FROM_EV = "REMOVED", "Removed from Vehicle VIN"
        THERMAL_ALERT = "THERMAL", "Thermal / Safety Event"
        NCR_HOLD = "NCR_HOLD", "Quality NCR / Quarantine Hold"
        SECOND_LIFE_TRANSFER = "2ND_LIFE", "Transferred to Second-Life"
        RECYCLED_DISPOSAL = "RECYCLED", "Sent to Recycling"

    battery_unit = models.ForeignKey(
        BatteryAssetUnit,
        on_delete=models.CASCADE,
        related_name="event_logs",
    )
    event_type = models.CharField(
        max_length=16,
        choices=EventType.choices,
    )
    event_timestamp = models.DateTimeField(default=timezone.now)
    vin_reference = models.CharField(max_length=64, blank=True)
    repair_order = models.ForeignKey(
        "After_Sales_Service.RepairOrder",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="battery_events",
    )
    linked_ncr = models.ForeignKey(
        "Quality_Management.NonConformanceReport",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="battery_events",
    )
    details = models.TextField(blank=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="battery_event_logs",
    )

    class Meta:
        verbose_name = "Battery lifecycle event"
        verbose_name_plural = "Battery lifecycle events"
        ordering = ["-event_timestamp", "-id"]

    def __str__(self) -> str:
        return f"{self.battery_unit.battery_passport_id} | {self.get_event_type_display()}"