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


class Shift(TimeStampedModel):
    """Factory shift definition for labor, OEE, and downtime reporting."""

    code = models.CharField(max_length=24, unique=True, help_text="e.g., SHIFT-A, SHIFT-B, NIGHT")
    name = models.CharField(max_length=100)
    start_time = models.TimeField()
    end_time = models.TimeField()
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["start_time", "code"]

    def __str__(self) -> str:
        return f"{self.code} ({self.start_time} - {self.end_time})"


class OperationExecution(TimeStampedModel):
    """Tracks actual shop-floor execution of a RoutingOperation for a ProductionOrder."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        RUNNING = "RUNNING", "Running"
        PAUSED = "PAUSED", "Paused"
        COMPLETED = "COMPLETED", "Completed"

    production_order = models.ForeignKey(
        "Production_Planning.ProductionOrder",
        on_delete=models.CASCADE,
        related_name="operation_executions",
    )
    routing_operation = models.ForeignKey(
        "Production_Planning.RoutingOperation",
        on_delete=models.PROTECT,
        related_name="executions",
    )
    shift = models.ForeignKey(
        Shift,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="operation_executions",
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
    )
    good_quantity = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        default=Decimal("0.0000"),
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    scrap_quantity = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        default=Decimal("0.0000"),
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    actual_setup_minutes = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    actual_run_minutes = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    operator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="operation_executions",
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["production_order", "routing_operation__operation_number", "-created_at"]

    def __str__(self) -> str:
        return f"{self.production_order.order_number} | {self.routing_operation} [{self.status}]"


class UnitBuildRecord(TimeStampedModel):
    """Tracks an individual EV chassis/VIN or serialized sub-assembly moving through stations."""

    class BuildStatus(models.TextChoices):
        IN_BUILD = "IN_BUILD", "In Build"
        HOLD = "HOLD", "Quality / Engineering Hold"
        REWORK = "REWORK", "In Rework"
        PASSED = "PASSED", "Passed / Released"
        SCRAPPED = "SCRAPPED", "Scrapped"

    production_order = models.ForeignKey(
        "Production_Planning.ProductionOrder",
        on_delete=models.CASCADE,
        related_name="unit_build_records",
    )
    serial_or_vin = models.CharField(
        max_length=64,
        unique=True,
        help_text="Vehicle VIN, prototype chassis ID, or battery pack/motor serial number.",
    )
    current_operation = models.ForeignKey(
        "Production_Planning.RoutingOperation",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="current_units",
    )
    status = models.CharField(
        max_length=16,
        choices=BuildStatus.choices,
        default=BuildStatus.IN_BUILD,
    )
    started_at = models.DateTimeField(default=timezone.now)
    completed_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-started_at", "serial_or_vin"]

    def __str__(self) -> str:
        return f"{self.serial_or_vin} ({self.production_order.order_number}) [{self.status}]"


class MaterialConsumption(TimeStampedModel):
    """Records actual parts, lots, and serialized units consumed on the shop floor."""

    production_order = models.ForeignKey(
        "Production_Planning.ProductionOrder",
        on_delete=models.CASCADE,
        related_name="material_consumptions",
    )
    operation_execution = models.ForeignKey(
        OperationExecution,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="material_consumptions",
    )
    unit_build = models.ForeignKey(
        UnitBuildRecord,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="consumed_materials",
        help_text="Optional VIN/serial genealogy link for full EV build traceability.",
    )
    part = models.ForeignKey(
        "stock.Part",
        on_delete=models.PROTECT,
        related_name="shop_floor_consumptions",
    )
    lot = models.ForeignKey(
        "stock.StockLot",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="shop_floor_consumptions",
    )
    serialized_item = models.ForeignKey(
        "stock.SerializedItem",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="shop_floor_consumptions",
    )
    source_location = models.ForeignKey(
        "stock.StorageLocation",
        on_delete=models.PROTECT,
        related_name="shop_floor_consumptions",
    )
    quantity_consumed = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        validators=[MinValueValidator(Decimal("0.0001"))],
    )
    is_scrap = models.BooleanField(
        default=False,
        help_text="True if this material was scrapped during assembly rather than installed.",
    )
    stock_movement = models.OneToOneField(
        "stock.StockMovement",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="shop_floor_consumption",
    )
    consumed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recorded_consumptions",
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.production_order.order_number} | {self.part.sku}: {self.quantity_consumed}"


class ProcessParameterLog(TimeStampedModel):
    """Captures critical EV manufacturing parameters (torque, voltage, insulation, adhesive)."""

    operation_execution = models.ForeignKey(
        OperationExecution,
        on_delete=models.CASCADE,
        related_name="parameter_logs",
    )
    unit_build = models.ForeignKey(
        UnitBuildRecord,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="parameter_logs",
    )
    parameter_name = models.CharField(
        max_length=120,
        help_text="e.g., HV Busbar Bolt Torque, Pack Insulation Resistance, Cell OCV.",
    )
    measured_value = models.DecimalField(max_digits=14, decimal_places=4)
    unit_label = models.CharField(max_length=32, help_text="e.g., Nm, V, MOhm, g, bar")
    lower_limit = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True)
    upper_limit = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True)
    is_within_spec = models.BooleanField(default=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recorded_parameters",
    )

    class Meta:
        ordering = ["-created_at", "parameter_name"]

    def __str__(self) -> str:
        spec_flag = "PASS" if self.is_within_spec else "FAIL"
        return f"{self.parameter_name}: {self.measured_value} {self.unit_label} [{spec_flag}]"


class DowntimeEvent(TimeStampedModel):
    """Tracks planned/unplanned stoppages and Andon calls on work centers or operations."""

    class Category(models.TextChoices):
        EQUIPMENT_FAULT = "EQUIP", "Equipment / Robot / PLC Fault"
        MATERIAL_SHORTAGE = "MAT_SHORT", "Line-Side Material Shortage"
        TOOLING_CHANGEOVER = "CHANGEOVER", "Tooling / Fixture Changeover"
        QUALITY_HOLD = "QUALITY", "Quality / Safety Hold"
        PLANNED_MAINT = "MAINT", "Planned Maintenance"
        OTHER = "OTHER", "Other"

    work_center = models.ForeignKey(
        "Production_Planning.WorkCenter",
        on_delete=models.PROTECT,
        related_name="downtime_events",
    )
    production_order = models.ForeignKey(
        "Production_Planning.ProductionOrder",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="downtime_events",
    )
    operation_execution = models.ForeignKey(
        OperationExecution,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="downtime_events",
    )
    shift = models.ForeignKey(
        Shift,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="downtime_events",
    )
    category = models.CharField(
        max_length=16,
        choices=Category.choices,
        default=Category.EQUIPMENT_FAULT,
    )
    reason_code = models.CharField(max_length=64, blank=True)
    description = models.TextField()
    started_at = models.DateTimeField(default=timezone.now)
    ended_at = models.DateTimeField(null=True, blank=True)
    duration_minutes = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    is_resolved = models.BooleanField(default=False)
    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reported_downtime_events",
    )

    class Meta:
        ordering = ["-started_at"]

    def __str__(self) -> str:
        return f"{self.work_center.code} | {self.get_category_display()} ({self.duration_minutes}m)"