from django.db import models

# Create your models here.
from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class TimeStampedModel(models.Model):
    """Abstract base model adding audit timestamps."""

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class AssetCategory(TimeStampedModel):
    """Classification of plant, assembly, test, and HV safety equipment."""

    code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=150, unique=True)
    requires_loto_procedure = models.BooleanField(
        default=False,
        help_text="Requires Lockout/Tagout (LOTO) or High-Voltage safe isolation before maintenance.",
    )
    description = models.TextField(blank=True)

    class Meta:
        verbose_name = "Asset category"
        verbose_name_plural = "Asset categories"
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class PlantAsset(TimeStampedModel):
    """Industrial machine, robotic cell, press, EOL rig, or HV facility asset."""

    class Criticality(models.TextChoices):
        LOW = "LOW", "Low"
        MEDIUM = "MEDIUM", "Medium"
        HIGH = "HIGH", "High (Bottleneck / Line Critical)"
        SAFETY_CRITICAL = "SAFETY", "Safety / High-Voltage / Fire Critical"

    class Status(models.TextChoices):
        OPERATIONAL = "OPERATIONAL", "Operational"
        DOWN = "DOWN", "Down / Breakdown"
        IN_MAINTENANCE = "IN_MAINT", "Under Maintenance"
        STANDBY = "STANDBY", "Standby / Idle"
        DECOMMISSIONED = "DECOMM", "Decommissioned"

    asset_code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=200)
    category = models.ForeignKey(
        AssetCategory,
        on_delete=models.PROTECT,
        related_name="assets",
    )
    parent_asset = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sub_assets",
    )
    work_center = models.ForeignKey(
        "Production_Planning.WorkCenter",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="plant_assets",
    )
    storage_zone = models.ForeignKey(
        "Inventory_and_Warehouse.StorageZone",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="plant_assets",
    )
    manufacturer = models.CharField(max_length=120, blank=True)
    model_number = models.CharField(max_length=120, blank=True)
    serial_number = models.CharField(max_length=120, blank=True)
    commission_date = models.DateField(null=True, blank=True)
    warranty_expiry_date = models.DateField(null=True, blank=True)
    criticality = models.CharField(
        max_length=16,
        choices=Criticality.choices,
        default=Criticality.MEDIUM,
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.OPERATIONAL,
    )
    operating_hours_total = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    cycle_count_total = models.PositiveBigIntegerField(default=0)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["asset_code"]

    def __str__(self) -> str:
        return f"{self.asset_code} - {self.name} [{self.status}]"


class MaintenancePlan(TimeStampedModel):
    """Preventive or condition-based maintenance schedule for a PlantAsset."""

    class TriggerType(models.TextChoices):
        CALENDAR_DAYS = "DAYS", "Calendar Interval (Days)"
        OPERATING_HOURS = "HOURS", "Operating Hours"
        CYCLE_COUNT = "CYCLES", "Machine Cycles / Strokes"

    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=200)
    asset = models.ForeignKey(
        PlantAsset,
        on_delete=models.CASCADE,
        related_name="maintenance_plans",
    )
    trigger_type = models.CharField(
        max_length=16,
        choices=TriggerType.choices,
        default=TriggerType.CALENDAR_DAYS,
    )
    interval_value = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
        help_text="Number of days, operating hours, or cycles between preventive services.",
    )
    estimated_duration_hours = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        default=Decimal("1.00"),
        validators=[MinValueValidator(Decimal("0.10"))],
    )
    last_performed_at = models.DateTimeField(null=True, blank=True)
    next_due_date = models.DateField(null=True, blank=True)
    checklist = models.TextField(
        blank=True,
        help_text="Standard PM steps, torque checks, HV safety checks, and lubrication points.",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["next_due_date", "code"]

    def __str__(self) -> str:
        return f"{self.code} ({self.asset.asset_code}) - {self.name}"


class MaintenanceWorkOrder(TimeStampedModel):
    """Work order for preventive (PM), corrective/breakdown (CM), or predictive maintenance."""

    class MaintenanceType(models.TextChoices):
        PREVENTIVE = "PM", "Preventive Maintenance"
        CORRECTIVE = "CM", "Corrective / Breakdown"
        PREDICTIVE = "PDM", "Predictive / Condition-Based"
        CALIBRATION_SUPPORT = "CAL", "Calibration / Rig Verification"

    class Priority(models.TextChoices):
        LOW = "LOW", "Low"
        MEDIUM = "MEDIUM", "Medium"
        HIGH = "HIGH", "High"
        EMERGENCY = "EMERGENCY", "Emergency (Line Stop)"

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        ASSIGNED = "ASSIGNED", "Assigned"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        WAITING_PARTS = "WAIT_PARTS", "Waiting for Spare Parts"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    wo_number = models.CharField(max_length=40, unique=True)
    title = models.CharField(max_length=200)
    maintenance_type = models.CharField(
        max_length=16,
        choices=MaintenanceType.choices,
        default=MaintenanceType.PREVENTIVE,
    )
    priority = models.CharField(
        max_length=16,
        choices=Priority.choices,
        default=Priority.MEDIUM,
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.OPEN,
    )
    asset = models.ForeignKey(
        PlantAsset,
        on_delete=models.PROTECT,
        related_name="work_orders",
    )
    maintenance_plan = models.ForeignKey(
        MaintenancePlan,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="work_orders",
    )
    downtime_event = models.ForeignKey(
        "Shop_Floor.DowntimeEvent",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="maintenance_work_orders",
    )
    loto_verified = models.BooleanField(
        default=False,
        help_text="Confirms Lockout/Tagout & zero-energy / HV discharge verification before work.",
    )
    scheduled_start = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    labor_hours = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="requested_maintenance_wos",
    )
    assigned_technician = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_maintenance_wos",
    )
    work_performed = models.TextField(blank=True)
    root_cause_notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at", "-wo_number"]

    def __str__(self) -> str:
        return f"{self.wo_number} ({self.asset.asset_code}) [{self.maintenance_type} / {self.status}]"


class MaintenancePartUsage(TimeStampedModel):
    """Spare parts (MRO) consumed during a MaintenanceWorkOrder, linked to stock movements."""

    work_order = models.ForeignKey(
        MaintenanceWorkOrder,
        on_delete=models.CASCADE,
        related_name="part_usages",
    )
    part = models.ForeignKey(
        "stock.Part",
        on_delete=models.PROTECT,
        related_name="maintenance_usages",
    )
    lot = models.ForeignKey(
        "stock.StockLot",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="maintenance_usages",
    )
    source_location = models.ForeignKey(
        "stock.StorageLocation",
        on_delete=models.PROTECT,
        related_name="maintenance_usages",
    )
    quantity_used = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        validators=[MinValueValidator(Decimal("0.0001"))],
    )
    unit_cost = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        default=Decimal("0.0000"),
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    stock_movement = models.OneToOneField(
        "stock.StockMovement",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="maintenance_usage",
    )
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        verbose_name = "Maintenance part usage"
        verbose_name_plural = "Maintenance part usages"
        ordering = ["work_order", "id"]

    @property
    def total_cost(self) -> Decimal:
        return (self.quantity_used * self.unit_cost).quantize(Decimal("0.0001"))

    def __str__(self) -> str:
        return f"{self.work_order.wo_number} | {self.part.sku} x {self.quantity_used}"