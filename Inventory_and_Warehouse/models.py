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


class StorageZone(TimeStampedModel):
    """Functional zone inside a stock.Warehouse (e.g., HV Battery Vault, Receiving Dock, Line-Side)."""

    class ZoneType(models.TextChoices):
        RECEIVING = "RECEIVING", "Inbound Receiving / Dock"
        PUTAWAY = "PUTAWAY", "Bulk / Rack Storage"
        BATTERY_VAULT = "BATTERY_VAULT", "HV Battery / Cell Vault"
        HAZMAT = "HAZMAT", "Hazmat / Adhesives / Coolants"
        KITTING = "KITTING", "Production Kitting / Staging"
        LINE_SIDE = "LINE_SIDE", "Line-Side Supermarket"
        QUARANTINE = "QUARANTINE", "Quarantine / Hold"
        DISPATCH = "DISPATCH", "Outbound / Return Dispatch"

    warehouse = models.ForeignKey(
        "stock.Warehouse",
        on_delete=models.CASCADE,
        related_name="zones",
    )
    code = models.CharField(max_length=32)
    name = models.CharField(max_length=150)
    zone_type = models.CharField(
        max_length=16,
        choices=ZoneType.choices,
        default=ZoneType.PUTAWAY,
    )
    requires_temperature_monitoring = models.BooleanField(default=False)
    min_temp_c = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    max_temp_c = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    max_humidity_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ("warehouse", "code")
        ordering = ["warehouse__code", "code"]

    def __str__(self) -> str:
        return f"{self.warehouse.code} / {self.code} - {self.name}"


class EnvironmentalReading(TimeStampedModel):
    """Temperature and humidity log for EV battery storage, adhesives, and climate-controlled zones."""

    zone = models.ForeignKey(
        StorageZone,
        on_delete=models.CASCADE,
        related_name="environmental_readings",
    )
    recorded_at = models.DateTimeField(default=timezone.now)
    temperature_c = models.DecimalField(max_digits=6, decimal_places=2)
    humidity_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    is_out_of_range = models.BooleanField(default=False)
    notes = models.CharField(max_length=255, blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="environmental_readings",
    )

    class Meta:
        ordering = ["-recorded_at"]

    def __str__(self) -> str:
        return f"{self.zone} @ {self.recorded_at:%Y-%m-%d %H:%M}: {self.temperature_c}C"


class WarehouseTask(TimeStampedModel):
    """Actionable warehouse task: putaway from GRN, line-side replenishment, or production kitting."""

    class TaskType(models.TextChoices):
        PUTAWAY = "PUTAWAY", "Inbound Putaway"
        REPLENISH = "REPLENISH", "Line-Side Replenishment"
        KITTING = "KITTING", "Production Order Kitting"
        TRANSFER = "TRANSFER", "Inter-Zone Transfer"

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    task_number = models.CharField(max_length=40, unique=True)
    task_type = models.CharField(
        max_length=16,
        choices=TaskType.choices,
        default=TaskType.PUTAWAY,
    )
    warehouse = models.ForeignKey(
        "stock.Warehouse",
        on_delete=models.PROTECT,
        related_name="warehouse_tasks",
    )
    source_zone = models.ForeignKey(
        StorageZone,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="outgoing_tasks",
    )
    destination_zone = models.ForeignKey(
        StorageZone,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="incoming_tasks",
    )
    production_order = models.ForeignKey(
        "Production_Planning.ProductionOrder",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="warehouse_tasks",
    )
    goods_receipt = models.ForeignKey(
        "Procurement_and_Suppliers.GoodsReceiptNote",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="warehouse_tasks",
    )
    priority = models.PositiveSmallIntegerField(default=5)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.OPEN,
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_warehouse_tasks",
    )
    completed_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at", "task_number"]

    def __str__(self) -> str:
        return f"{self.task_number} [{self.get_task_type_display()}] - {self.status}"


class WarehouseTaskLine(TimeStampedModel):
    """Specific part, lot, serial, and bin movement instructions inside a WarehouseTask."""

    task = models.ForeignKey(
        WarehouseTask,
        on_delete=models.CASCADE,
        related_name="lines",
    )
    part = models.ForeignKey(
        "stock.Part",
        on_delete=models.PROTECT,
        related_name="warehouse_task_lines",
    )
    lot = models.ForeignKey(
        "stock.StockLot",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="warehouse_task_lines",
    )
    serialized_item = models.ForeignKey(
        "stock.SerializedItem",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="warehouse_task_lines",
    )
    source_location = models.ForeignKey(
        "stock.StorageLocation",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="task_source_lines",
    )
    destination_location = models.ForeignKey(
        "stock.StorageLocation",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="task_destination_lines",
    )
    quantity_requested = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        validators=[MinValueValidator(Decimal("0.0001"))],
    )
    quantity_completed = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        default=Decimal("0.0000"),
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    stock_movement = models.ForeignKey(
        "stock.StockMovement",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="warehouse_task_lines",
    )
    is_completed = models.BooleanField(default=False)

    class Meta:
        ordering = ["task", "id"]

    def __str__(self) -> str:
        return f"{self.task.task_number} | {self.part.sku}: {self.quantity_completed}/{self.quantity_requested}"


class CycleCountPlan(TimeStampedModel):
    """Periodic or ABC cycle count batch for verifying physical vs. system stock balances."""

    class CountType(models.TextChoices):
        ABC = "ABC", "ABC High-Value / Fast-Mover Count"
        BLIND = "BLIND", "Blind Bin Count"
        ANNUAL = "ANNUAL", "Full Physical Inventory"
        SPOT = "SPOT", "Ad-Hoc / Discrepancy Spot Count"

    class Status(models.TextChoices):
        PLANNED = "PLANNED", "Planned"
        IN_PROGRESS = "IN_PROGRESS", "Counting in Progress"
        RECONCILING = "RECONCILING", "Variance Review"
        CLOSED = "CLOSED", "Closed & Reconciled"

    count_code = models.CharField(max_length=40, unique=True)
    warehouse = models.ForeignKey(
        "stock.Warehouse",
        on_delete=models.PROTECT,
        related_name="cycle_count_plans",
    )
    zone = models.ForeignKey(
        StorageZone,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="cycle_count_plans",
    )
    count_type = models.CharField(
        max_length=16,
        choices=CountType.choices,
        default=CountType.ABC,
    )
    scheduled_date = models.DateField(default=timezone.now)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PLANNED,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_cycle_counts",
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-scheduled_date", "count_code"]

    def __str__(self) -> str:
        return f"{self.count_code} ({self.warehouse.code}) [{self.status}]"


class CycleCountEntry(TimeStampedModel):
    """Individual bin/part/lot count line comparing system balance against physical count."""

    plan = models.ForeignKey(
        CycleCountPlan,
        on_delete=models.CASCADE,
        related_name="entries",
    )
    part = models.ForeignKey(
        "stock.Part",
        on_delete=models.PROTECT,
        related_name="cycle_count_entries",
    )
    location = models.ForeignKey(
        "stock.StorageLocation",
        on_delete=models.PROTECT,
        related_name="cycle_count_entries",
    )
    lot = models.ForeignKey(
        "stock.StockLot",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="cycle_count_entries",
    )
    system_quantity = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        default=Decimal("0.0000"),
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    counted_quantity = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    recount_quantity = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    adjustment_movement = models.ForeignKey(
        "stock.StockMovement",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="cycle_count_entries",
    )
    counted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="counted_entries",
    )
    is_reconciled = models.BooleanField(default=False)

    class Meta:
        verbose_name = "Cycle count entry"
        verbose_name_plural = "Cycle count entries"
        ordering = ["plan", "location__code", "part__sku"]

    @property
    def effective_counted_quantity(self) -> Decimal | None:
        if self.recount_quantity is not None:
            return self.recount_quantity
        return self.counted_quantity

    @property
    def variance_quantity(self) -> Decimal | None:
        actual = self.effective_counted_quantity
        if actual is None:
            return None
        return actual - self.system_quantity

    def __str__(self) -> str:
        return f"{self.plan.count_code} | {self.part.sku} @ {self.location}"


class QuarantineOrder(TimeStampedModel):
    """Holds suspect, damaged, or non-conforming EV parts/lots/serials and records disposition."""

    class Reason(models.TextChoices):
        INCOMING_DEFECT = "INCOMING_QC", "Incoming Inspection Failure"
        DAMAGED_HANDLING = "DAMAGED", "Physical / Thermal Damage"
        EXPIRED_SHELF_LIFE = "EXPIRED", "Expired Shelf Life / Adhesive / Cell"
        ECO_HOLD = "ECO_HOLD", "Engineering Change Hold"
        RECALL_SUSPECT = "RECALL", "Lot / Serial Recall Suspect"

    class Disposition(models.TextChoices):
        PENDING = "PENDING", "Pending Decision"
        RELEASE_TO_STOCK = "RELEASE", "Release Back to Available Stock"
        RETURN_TO_VENDOR = "RTV", "Return to Vendor (RTV)"
        REWORK = "REWORK", "Send to Rework"
        SCRAP = "SCRAP", "Scrap / Hazmat Disposal"

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open / On Hold"
        DISPOSITION_APPROVED = "APPROVED", "Disposition Approved"
        CLOSED = "CLOSED", "Closed"

    quarantine_number = models.CharField(max_length=40, unique=True)
    part = models.ForeignKey(
        "stock.Part",
        on_delete=models.PROTECT,
        related_name="quarantine_orders",
    )
    lot = models.ForeignKey(
        "stock.StockLot",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="quarantine_orders",
    )
    serialized_item = models.ForeignKey(
        "stock.SerializedItem",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="quarantine_orders",
    )
    quarantine_location = models.ForeignKey(
        "stock.StorageLocation",
        on_delete=models.PROTECT,
        related_name="quarantine_orders",
    )
    quantity = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        validators=[MinValueValidator(Decimal("0.0001"))],
    )
    reason = models.CharField(
        max_length=16,
        choices=Reason.choices,
        default=Reason.INCOMING_DEFECT,
    )
    disposition = models.CharField(
        max_length=16,
        choices=Disposition.choices,
        default=Disposition.PENDING,
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.OPEN,
    )
    disposition_movement = models.ForeignKey(
        "stock.StockMovement",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="quarantine_dispositions",
    )
    opened_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="opened_quarantine_orders",
    )
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resolved_quarantine_orders",
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at", "quarantine_number"]

    def __str__(self) -> str:
        return f"{self.quarantine_number} | {self.part.sku} ({self.quantity}) [{self.status}]"