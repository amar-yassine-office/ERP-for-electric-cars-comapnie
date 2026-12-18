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


class Supplier(TimeStampedModel):
    """Vendors supplying EV cells, electronics, fasteners, and raw materials."""

    code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=200)
    contact_name = models.CharField(max_length=120, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    address = models.TextField(blank=True)
    lead_time_days = models.PositiveIntegerField(
        default=14,
        help_text="Standard delivery lead time in calendar days.",
    )
    is_approved = models.BooleanField(
        default=True,
        help_text="Indicates whether quality/compliance approved this supplier for EV production.",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class PartCategory(TimeStampedModel):
    """Categorization tailored to EV manufacturing."""

    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=24, unique=True)
    requires_serial_tracking = models.BooleanField(
        default=False,
        help_text="Enable for serialized packs, inverters, BMS units, or high-value assemblies.",
    )
    requires_lot_tracking = models.BooleanField(
        default=True,
        help_text="Enable for battery cells, adhesives, resins, coatings, and batch fasteners.",
    )
    parent = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="subcategories",
    )

    class Meta:
        verbose_name_plural = "Part categories"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class UnitOfMeasure(models.Model):
    """Units such as EA (each), KG, M (meter), L (liter), ROLL."""

    code = models.CharField(max_length=16, unique=True)
    name = models.CharField(max_length=64, unique=True)
    allows_decimals = models.BooleanField(
        default=False,
        help_text="True for bulk materials (kg, liters, meters); False for discrete units.",
    )

    class Meta:
        verbose_name = "Unit of measure"
        verbose_name_plural = "Units of measure"
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.code} ({self.name})"


class Part(TimeStampedModel):
    """Master catalog item (SKU) for an EV part or raw material."""

    class Criticality(models.TextChoices):
        LOW = "LOW", "Low"
        MEDIUM = "MEDIUM", "Medium"
        HIGH = "HIGH", "High"
        SAFETY_CRITICAL = "SAFETY_CRITICAL", "Safety / High-Voltage Critical"

    sku = models.CharField(max_length=64, unique=True)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    category = models.ForeignKey(
        PartCategory,
        on_delete=models.PROTECT,
        related_name="parts",
    )
    unit = models.ForeignKey(
        UnitOfMeasure,
        on_delete=models.PROTECT,
        related_name="parts",
    )
    preferred_supplier = models.ForeignKey(
        Supplier,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="preferred_parts",
    )
    criticality = models.CharField(
        max_length=20,
        choices=Criticality.choices,
        default=Criticality.MEDIUM,
    )
    is_high_voltage = models.BooleanField(
        default=False,
        help_text="Flags high-voltage components requiring insulated handling/storage rules.",
    )
    is_hazardous_material = models.BooleanField(
        default=False,
        help_text="Flags lithium batteries, solvents, coolants, or adhesives with hazmat rules.",
    )
    unit_cost = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        default=Decimal("0.0000"),
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    min_stock_level = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        default=Decimal("0.0000"),
        validators=[MinValueValidator(Decimal("0.0000"))],
        help_text="Reorder point threshold.",
    )
    safety_stock_level = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        default=Decimal("0.0000"),
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["sku"]

    def __str__(self) -> str:
        return f"{self.sku} - {self.name}"


class Warehouse(TimeStampedModel):
    """Physical facility or zone (main warehouse, battery vault, assembly line)."""

    code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=150)
    location = models.CharField(max_length=255, blank=True)
    climate_controlled = models.BooleanField(
        default=False,
        help_text="Important for battery cells, resins, and sensitive electronics.",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class StorageLocation(TimeStampedModel):
    """Specific rack, shelf, or bin inside a warehouse."""

    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.CASCADE,
        related_name="locations",
    )
    code = models.CharField(max_length=64)
    aisle = models.CharField(max_length=24, blank=True)
    rack = models.CharField(max_length=24, blank=True)
    bin = models.CharField(max_length=24, blank=True)
    is_quarantine = models.BooleanField(
        default=False,
        help_text="Quarantine zone for incoming inspection or failed/damaged EV parts.",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ("warehouse", "code")
        ordering = ["warehouse__code", "code"]

    def __str__(self) -> str:
        return f"{self.warehouse.code}:{self.code}"


class StockLot(TimeStampedModel):
    """Batch or lot record for traceability and quality/recall control."""

    class QualityStatus(models.TextChoices):
        PENDING_QC = "PENDING_QC", "Pending QC"
        APPROVED = "APPROVED", "Approved"
        QUARANTINED = "QUARANTINED", "Quarantined"
        REJECTED = "REJECTED", "Rejected"

    part = models.ForeignKey(
        Part,
        on_delete=models.PROTECT,
        related_name="lots",
    )
    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="lots",
    )
    lot_number = models.CharField(max_length=100)
    manufactured_date = models.DateField(null=True, blank=True)
    expiration_date = models.DateField(
        null=True,
        blank=True,
        help_text="Relevant for adhesives, thermal paste, sealants, and shelf-limited items.",
    )
    received_date = models.DateField(default=timezone.now)
    quality_status = models.CharField(
        max_length=20,
        choices=QualityStatus.choices,
        default=QualityStatus.PENDING_QC,
    )
    notes = models.TextField(blank=True)

    class Meta:
        unique_together = ("part", "lot_number")
        ordering = ["-received_date", "lot_number"]

    def __str__(self) -> str:
        return f"{self.part.sku} | Lot {self.lot_number}"


class SerializedItem(TimeStampedModel):
    """Individual serialized unit for high-value or safety-critical EV components."""

    class Status(models.TextChoices):
        IN_STOCK = "IN_STOCK", "In Stock"
        RESERVED = "RESERVED", "Reserved"
        INSTALLED = "INSTALLED", "Installed in Vehicle"
        TESTING = "TESTING", "In Lab / Bench Testing"
        QUARANTINED = "QUARANTINED", "Quarantined"
        SCRAPPED = "SCRAPPED", "Scrapped"

    part = models.ForeignKey(
        Part,
        on_delete=models.PROTECT,
        related_name="serialized_items",
    )
    lot = models.ForeignKey(
        StockLot,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="serialized_items",
    )
    location = models.ForeignKey(
        StorageLocation,
        on_delete=models.PROTECT,
        related_name="serialized_items",
    )
    serial_number = models.CharField(max_length=128, unique=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.IN_STOCK,
    )
    vehicle_vin = models.CharField(
        max_length=32,
        blank=True,
        help_text="Optional VIN or prototype chassis ID once assigned or installed.",
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["serial_number"]

    def __str__(self) -> str:
        return f"{self.serial_number} ({self.part.sku})"


class StockBalance(TimeStampedModel):
    """Current quantity on hand and reserved quantity per part, location, and lot."""

    part = models.ForeignKey(
        Part,
        on_delete=models.PROTECT,
        related_name="balances",
    )
    location = models.ForeignKey(
        StorageLocation,
        on_delete=models.PROTECT,
        related_name="balances",
    )
    lot = models.ForeignKey(
        StockLot,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="balances",
    )
    quantity_on_hand = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        default=Decimal("0.0000"),
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    quantity_reserved = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        default=Decimal("0.0000"),
        validators=[MinValueValidator(Decimal("0.0000"))],
    )

    class Meta:
        unique_together = ("part", "location", "lot")
        ordering = ["part__sku", "location__warehouse__code", "location__code"]

    @property
    def quantity_available(self) -> Decimal:
        return self.quantity_on_hand - self.quantity_reserved

    def __str__(self) -> str:
        lot_label = self.lot.lot_number if self.lot else "NO-LOT"
        return f"{self.part.sku} @ {self.location} [{lot_label}]: {self.quantity_on_hand}"


class StockMovement(TimeStampedModel):
    """Audit trail (ledger) of every stock receipt, consumption, transfer, or adjustment."""

    class MovementType(models.TextChoices):
        RECEIPT = "RECEIPT", "Supplier Receipt"
        ISSUE = "ISSUE", "Issue to Production / R&D"
        TRANSFER = "TRANSFER", "Location Transfer"
        ADJUSTMENT = "ADJUSTMENT", "Inventory Adjustment"
        RETURN = "RETURN", "Return to Stock"
        SCRAP = "SCRAP", "Scrap / Write-Off"

    movement_type = models.CharField(
        max_length=20,
        choices=MovementType.choices,
    )
    part = models.ForeignKey(
        Part,
        on_delete=models.PROTECT,
        related_name="movements",
    )
    lot = models.ForeignKey(
        StockLot,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="movements",
    )
    serialized_item = models.ForeignKey(
        SerializedItem,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="movements",
    )
    source_location = models.ForeignKey(
        StorageLocation,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="outgoing_movements",
    )
    destination_location = models.ForeignKey(
        StorageLocation,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="incoming_movements",
    )
    quantity = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        validators=[MinValueValidator(Decimal("0.0001"))],
    )
    unit_cost = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    reference_code = models.CharField(
        max_length=100,
        blank=True,
        help_text="PO number, work order, prototype build ID, or NCR reference.",
    )
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="stock_movements",
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.get_movement_type_display()} - {self.part.sku} ({self.quantity})"