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


class BatteryHealthAssessment(TimeStampedModel):
    """Formal State of Health (SoH), impedance, and safety evaluation for a BatteryAssetUnit."""

    class RecommendedPath(models.TextChoices):
        CONTINUE_EV = "CONTINUE_EV", "Continue in EV Service"
        RECONDITION = "RECONDITION", "Module / BMS Reconditioning"
        SECOND_LIFE_BESS = "SECOND_LIFE", "Repurpose for Second-Life / BESS"
        RECYCLE = "RECYCLE", "End-of-Life Recycling / Material Recovery"
        QUARANTINE_HAZARD = "HAZARD_HOLD", "Thermal / Safety Hold"

    assessment_number = models.CharField(max_length=40, unique=True)
    battery_unit = models.ForeignKey(
        "Battery_Traceability.BatteryAssetUnit",
        on_delete=models.CASCADE,
        related_name="health_assessments",
    )
    repair_order = models.ForeignKey(
        "After_Sales_Service.RepairOrder",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="battery_health_assessments",
    )
    assessed_at = models.DateTimeField(default=timezone.now)
    measured_soh_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("100.00"))],
    )
    measured_internal_resistance_mohm = models.DecimalField(
        max_digits=8,
        decimal_places=3,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.000"))],
    )
    cell_imbalance_mv = models.PositiveIntegerField(
        default=0,
        help_text="Maximum voltage delta across cells/modules in millivolts (mV).",
    )
    thermal_runaway_risk_flag = models.BooleanField(default=False)
    recommended_path = models.CharField(
        max_length=16,
        choices=RecommendedPath.choices,
        default=RecommendedPath.CONTINUE_EV,
    )
    assessed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="battery_health_assessments",
    )
    findings = models.TextField(blank=True)

    class Meta:
        verbose_name = "Battery health assessment"
        verbose_name_plural = "Battery health assessments"
        ordering = ["-assessed_at", "-assessment_number"]

    def __str__(self) -> str:
        return f"{self.assessment_number} ({self.battery_unit.battery_passport_id}) -> {self.recommended_path}"


class BatteryReconditioningOrder(TimeStampedModel):
    """Work order to rebalance, replace weak modules, update BMS, or repurpose a battery unit."""

    class OrderPurpose(models.TextChoices):
        CELL_MODULE_SWAP = "MODULE_SWAP", "Weak Cell / Module Replacement"
        CELL_BALANCING = "BALANCING", "Cell Balancing & Capacity Calibration"
        BMS_REFLASH = "BMS_UPDATE", "BMS Firmware & Contactor Service"
        SECOND_LIFE_CONVERSION = "2ND_LIFE_BUILD", "Second-Life Storage Pack Conversion"

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        SAFETY_VERIFIED = "SAFETY_OK", "HV & Thermal Verified"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    order_number = models.CharField(max_length=40, unique=True)
    battery_unit = models.ForeignKey(
        "Battery_Traceability.BatteryAssetUnit",
        on_delete=models.PROTECT,
        related_name="reconditioning_orders",
    )
    assessment = models.ForeignKey(
        BatteryHealthAssessment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reconditioning_orders",
    )
    purpose = models.CharField(
        max_length=16,
        choices=OrderPurpose.choices,
        default=OrderPurpose.CELL_MODULE_SWAP,
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.OPEN,
    )
    post_soh_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("100.00"))],
    )
    second_life_application = models.CharField(
        max_length=180,
        blank=True,
        help_text="e.g., Solar BESS, Stationary Microgrid, Material Handling Pack.",
    )
    estimated_cost = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    currency_code = models.CharField(max_length=8, default="USD")
    assigned_engineer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_battery_reconditioning_orders",
    )
    completed_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        verbose_name = "Battery reconditioning order"
        verbose_name_plural = "Battery reconditioning orders"
        ordering = ["-created_at", "-order_number"]

    def __str__(self) -> str:
        return f"{self.order_number} ({self.battery_unit.battery_passport_id}) [{self.status}]"


class BatteryRecyclingBatch(TimeStampedModel):
    """End-of-life battery collection and recycling shipment to certified recycler/refiner."""

    class Status(models.TextChoices):
        COLLECTING = "COLLECTING", "Collecting Units"
        DISPATCHED = "DISPATCHED", "Discharged & Dispatched to Recycler"
        PROCESSING = "PROCESSING", "Hydrometallurgical / Recycling in Progress"
        CERTIFIED = "CERTIFIED", "Recycling Certificate Received"

    batch_number = models.CharField(max_length=40, unique=True)
    recycler_supplier = models.ForeignKey(
        "stock.Supplier",
        on_delete=models.PROTECT,
        related_name="battery_recycling_batches",
        help_text="Certified hazardous/battery recycling partner from stock.Supplier.",
    )
    source_warehouse = models.ForeignKey(
        "stock.Warehouse",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="battery_recycling_batches",
    )
    dispatch_date = models.DateField(null=True, blank=True)
    total_gross_weight_kg = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    manifest_reference = models.CharField(
        max_length=120,
        blank=True,
        help_text="Hazardous waste manifest / Basel / EPR compliance certificate number.",
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.COLLECTING,
    )
    journal_entry = models.OneToOneField(
        "Finance_and_Accounting.JournalEntry",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="battery_recycling_batch",
    )
    notes = models.TextField(blank=True)

    class Meta:
        verbose_name = "Battery recycling batch"
        verbose_name_plural = "Battery recycling batches"
        ordering = ["-created_at", "-batch_number"]

    def __str__(self) -> str:
        return f"{self.batch_number} -> {self.recycler_supplier.name} [{self.status}]"


class BatteryRecyclingItem(TimeStampedModel):
    """Individual BatteryAssetUnit included in a BatteryRecyclingBatch with recovered material metrics."""

    recycling_batch = models.ForeignKey(
        BatteryRecyclingBatch,
        on_delete=models.CASCADE,
        related_name="items",
    )
    battery_unit = models.OneToOneField(
        "Battery_Traceability.BatteryAssetUnit",
        on_delete=models.PROTECT,
        related_name="recycling_item",
    )
    assessment = models.ForeignKey(
        BatteryHealthAssessment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recycling_items",
    )
    linked_ncr = models.ForeignKey(
        "Quality_Management.NonConformanceReport",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="battery_recycling_items",
    )
    discharge_state_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("100.00"))],
        help_text="State of Charge (SoC %) safely discharged prior to transport/recycling.",
    )
    unit_weight_kg = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    recovered_lithium_kg = models.DecimalField(
        max_digits=8,
        decimal_places=3,
        default=Decimal("0.000"),
        validators=[MinValueValidator(Decimal("0.000"))],
    )
    recovered_cobalt_kg = models.DecimalField(
        max_digits=8,
        decimal_places=3,
        default=Decimal("0.000"),
        validators=[MinValueValidator(Decimal("0.000"))],
    )
    recovered_nickel_kg = models.DecimalField(
        max_digits=8,
        decimal_places=3,
        default=Decimal("0.000"),
        validators=[MinValueValidator(Decimal("0.000"))],
    )
    recovery_efficiency_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("100.00"))],
    )
    is_processed = models.BooleanField(default=False)

    class Meta:
        verbose_name = "Battery recycling item"
        verbose_name_plural = "Battery recycling items"
        ordering = ["recycling_batch", "id"]

    def __str__(self) -> str:
        return f"{self.recycling_batch.batch_number} | {self.battery_unit.battery_passport_id}"