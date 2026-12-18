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


class ManufacturingBOM(TimeStampedModel):
    """Manufacturing BOM (mBOM): adapts an Engineering BOM for shop-floor assembly & kitting."""

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        REVIEW = "REVIEW", "In Manufacturing Review"
        ACTIVE = "ACTIVE", "Active for Production"
        SUPERSEDED = "SUPERSEDED", "Superseded"

    code = models.CharField(max_length=40, unique=True)
    program = models.ForeignKey(
        "Product_Engineering.VehicleProgram",
        on_delete=models.PROTECT,
        related_name="mboms",
    )
    engineering_bom = models.ForeignKey(
        "Product_Engineering.EngineeringBOM",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="mboms",
    )
    parent_part = models.ForeignKey(
        "stock.Part",
        on_delete=models.PROTECT,
        related_name="as_parent_mboms",
        help_text="Top-level vehicle build or sub-assembly SKU produced (e.g., HV battery pack, chassis).",
    )
    version = models.CharField(max_length=24, default="1.0")
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    effective_from = models.DateField(null=True, blank=True)
    effective_to = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        unique_together = ("parent_part", "version")
        verbose_name = "Manufacturing BOM"
        verbose_name_plural = "Manufacturing BOMs"
        ordering = ["code", "-version"]

    def __str__(self) -> str:
        return f"{self.code} ({self.parent_part.sku} v{self.version}) [{self.status}]"


class ManufacturingBOMLine(TimeStampedModel):
    """Component line inside an mBOM, including scrap allowance and line-side feed location."""

    mbom = models.ForeignKey(
        ManufacturingBOM,
        on_delete=models.CASCADE,
        related_name="lines",
    )
    sequence = models.PositiveIntegerField(default=10)
    component_part = models.ForeignKey(
        "stock.Part",
        on_delete=models.PROTECT,
        related_name="mbom_component_lines",
    )
    quantity_per_unit = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        validators=[MinValueValidator(Decimal("0.0001"))],
    )
    scrap_factor_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="Expected assembly/handling scrap percentage (e.g., 1.50 for 1.5%).",
    )
    line_side_location = models.ForeignKey(
        "stock.StorageLocation",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="mbom_feed_lines",
        help_text="Point-of-use bin or kitting zone on the shop floor.",
    )
    is_phantom = models.BooleanField(
        default=False,
        help_text="True if exploded straight into parent assembly without holding separate stock.",
    )
    notes = models.TextField(blank=True)

    class Meta:
        unique_together = ("mbom", "sequence", "component_part")
        ordering = ["mbom", "sequence"]

    @property
    def gross_quantity_per_unit(self) -> Decimal:
        multiplier = Decimal("1.00") + (self.scrap_factor_pct / Decimal("100.00"))
        return (self.quantity_per_unit * multiplier).quantize(Decimal("0.0001"))

    def __str__(self) -> str:
        return f"#{self.sequence} {self.component_part.sku} x {self.quantity_per_unit}"


class WorkCenter(TimeStampedModel):
    """Physical EV manufacturing station, cell, or assembly line (e.g., Pack Line 1, BIW Weld)."""

    class CenterType(models.TextChoices):
        ASSEMBLY_LINE = "LINE", "Assembly Line"
        WORK_CELL = "CELL", "Automated / Robotic Cell"
        TESTING_BAY = "TEST_BAY", "EOL / HV Functional Test Bay"
        KITTING_ZONE = "KITTING", "Kitting & Sub-Assembly"
        PAINT_COAT = "COATING", "Coating / Thermal / Curing"

    code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=150)
    center_type = models.CharField(
        max_length=16,
        choices=CenterType.choices,
        default=CenterType.ASSEMBLY_LINE,
    )
    warehouse = models.ForeignKey(
        "stock.Warehouse",
        on_delete=models.PROTECT,
        related_name="work_centers",
    )
    daily_available_hours = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        default=Decimal("16.00"),
        validators=[MinValueValidator(Decimal("0.50"))],
        help_text="Planned operating hours per day across active shifts.",
    )
    efficiency_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("85.00"),
        validators=[MinValueValidator(Decimal("1.00"))],
        help_text="Historical performance / OEE availability factor.",
    )
    hourly_cost = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class RoutingOperation(TimeStampedModel):
    """Step-by-step manufacturing operation and cycle/takt timing for an mBOM."""

    mbom = models.ForeignKey(
        ManufacturingBOM,
        on_delete=models.CASCADE,
        related_name="operations",
    )
    operation_number = models.PositiveIntegerField(help_text="e.g., 10, 20, 30.")
    name = models.CharField(max_length=180)
    work_center = models.ForeignKey(
        WorkCenter,
        on_delete=models.PROTECT,
        related_name="routing_operations",
    )
    setup_time_minutes = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="Changeover / tooling setup time per batch in minutes.",
    )
    cycle_time_minutes = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal("1.00"),
        validators=[MinValueValidator(Decimal("0.01"))],
        help_text="Active processing / takt time per unit in minutes.",
    )
    standard_headcount = models.PositiveIntegerField(default=1)
    quality_gate_required = models.BooleanField(
        default=False,
        help_text="Requires quality sign-off (e.g., HV torque check, dielectric test).",
    )
    instructions = models.TextField(blank=True)

    class Meta:
        unique_together = ("mbom", "operation_number")
        ordering = ["mbom", "operation_number"]

    def __str__(self) -> str:
        return f"OP{self.operation_number} - {self.name} @ {self.work_center.code}"


class MasterProductionSchedule(TimeStampedModel):
    """MPS: Top-level build demand plan by vehicle program, part, and planning bucket/period."""

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft Forecast"
        APPROVED = "APPROVED", "Approved Schedule"
        LOCKED = "LOCKED", "Frozen / Firm"
        COMPLETED = "COMPLETED", "Completed"

    schedule_code = models.CharField(max_length=40, unique=True)
    program = models.ForeignKey(
        "Product_Engineering.VehicleProgram",
        on_delete=models.PROTECT,
        related_name="mps_entries",
    )
    part = models.ForeignKey(
        "stock.Part",
        on_delete=models.PROTECT,
        related_name="mps_entries",
    )
    period_start = models.DateField()
    period_end = models.DateField()
    forecast_quantity = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        default=Decimal("0.0000"),
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    firm_order_quantity = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        default=Decimal("0.0000"),
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_mps_entries",
    )

    class Meta:
        unique_together = ("program", "part", "period_start", "period_end")
        verbose_name = "Master production schedule"
        verbose_name_plural = "Master production schedules"
        ordering = ["period_start", "schedule_code"]

    @property
    def planned_quantity(self) -> Decimal:
        return max(self.firm_order_quantity, self.forecast_quantity)

    def __str__(self) -> str:
        return f"{self.schedule_code} | {self.part.sku} ({self.period_start} to {self.period_end})"


class MRPRequirement(TimeStampedModel):
    """MRP output row: net material or sub-assembly shortage calculated against MPS and stock."""

    class ActionType(models.TextChoices):
        NO_ACTION = "NONE", "Stock Sufficient"
        MAKE_WORK_ORDER = "MAKE", "Create Production Work Order"
        BUY_REQUISITION = "BUY", "Create Purchase Requisition"

    mps_entry = models.ForeignKey(
        MasterProductionSchedule,
        on_delete=models.CASCADE,
        related_name="mrp_requirements",
    )
    part = models.ForeignKey(
        "stock.Part",
        on_delete=models.PROTECT,
        related_name="mrp_requirements",
    )
    required_date = models.DateField()
    gross_requirement = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    projected_on_hand = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        default=Decimal("0.0000"),
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    net_requirement = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        default=Decimal("0.0000"),
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    suggested_action = models.CharField(
        max_length=10,
        choices=ActionType.choices,
        default=ActionType.NO_ACTION,
    )
    suggested_order_date = models.DateField(null=True, blank=True)
    is_released = models.BooleanField(default=False)

    class Meta:
        verbose_name = "MRP requirement"
        verbose_name_plural = "MRP requirements"
        ordering = ["required_date", "part__sku"]

    def __str__(self) -> str:
        return f"MRP {self.part.sku} | Net: {self.net_requirement} due {self.required_date}"


class ProductionOrder(TimeStampedModel):
    """Released shop-floor build / work order for a specific quantity of vehicles or sub-assemblies."""

    class OrderType(models.TextChoices):
        PROTOTYPE = "PROTOTYPE", "Prototype / Mule / DVT Build"
        PILOT = "PILOT", "Pilot / PVT Lot"
        SERIES = "SERIES", "Series Production"
        REWORK = "REWORK", "Rework Order"

    class Status(models.TextChoices):
        PLANNED = "PLANNED", "Planned"
        RELEASED = "RELEASED", "Released to Shop Floor"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        ON_HOLD = "ON_HOLD", "On Hold"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    order_number = models.CharField(max_length=40, unique=True)
    order_type = models.CharField(
        max_length=16,
        choices=OrderType.choices,
        default=OrderType.SERIES,
    )
    program = models.ForeignKey(
        "Product_Engineering.VehicleProgram",
        on_delete=models.PROTECT,
        related_name="production_orders",
    )
    mbom = models.ForeignKey(
        ManufacturingBOM,
        on_delete=models.PROTECT,
        related_name="production_orders",
    )
    mps_entry = models.ForeignKey(
        MasterProductionSchedule,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="production_orders",
    )
    work_center = models.ForeignKey(
        WorkCenter,
        on_delete=models.PROTECT,
        related_name="production_orders",
    )
    target_warehouse = models.ForeignKey(
        "stock.Warehouse",
        on_delete=models.PROTECT,
        related_name="production_orders",
    )
    planned_quantity = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        validators=[MinValueValidator(Decimal("0.0001"))],
    )
    completed_quantity = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        default=Decimal("0.0000"),
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    scrapped_quantity = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        default=Decimal("0.0000"),
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    planned_start_date = models.DateField(default=timezone.now)
    planned_end_date = models.DateField()
    priority = models.PositiveSmallIntegerField(default=5)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PLANNED,
    )
    planner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="managed_production_orders",
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-planned_start_date", "order_number"]

    @property
    def remaining_quantity(self) -> Decimal:
        remaining = self.planned_quantity - self.completed_quantity - self.scrapped_quantity
        return max(remaining, Decimal("0.0000"))

    def __str__(self) -> str:
        return f"{self.order_number} ({self.mbom.parent_part.sku}) [{self.status}]"


class MaterialReservation(TimeStampedModel):
    """Allocates available stock.StockBalance to a specific ProductionOrder before kitting."""

    class Status(models.TextChoices):
        RESERVED = "RESERVED", "Reserved"
        PARTIALLY_ISSUED = "PARTIAL", "Partially Issued"
        FULFILLED = "FULFILLED", "Fulfilled"
        RELEASED = "RELEASED", "Reservation Released"

    production_order = models.ForeignKey(
        ProductionOrder,
        on_delete=models.CASCADE,
        related_name="material_reservations",
    )
    part = models.ForeignKey(
        "stock.Part",
        on_delete=models.PROTECT,
        related_name="material_reservations",
    )
    lot = models.ForeignKey(
        "stock.StockLot",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="material_reservations",
    )
    storage_location = models.ForeignKey(
        "stock.StorageLocation",
        on_delete=models.PROTECT,
        related_name="material_reservations",
    )
    quantity_reserved = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        validators=[MinValueValidator(Decimal("0.0001"))],
    )
    quantity_issued = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        default=Decimal("0.0000"),
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.RESERVED,
    )

    class Meta:
        ordering = ["production_order", "part__sku"]

    def __str__(self) -> str:
        return f"{self.production_order.order_number} | {self.part.sku}: {self.quantity_reserved}"