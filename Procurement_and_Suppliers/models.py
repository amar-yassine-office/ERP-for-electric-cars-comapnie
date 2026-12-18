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


class SupplierComplianceProfile(TimeStampedModel):
    """Extended automotive SQA, IATF 16949, financial, and risk profile for a stock.Supplier."""

    class RiskTier(models.TextChoices):
        LOW = "LOW", "Low Risk"
        MEDIUM = "MEDIUM", "Medium Risk"
        HIGH = "HIGH", "High Risk (Single-Source / Critical)"
        BLOCKED = "BLOCKED", "Blocked / On Quality Hold"

    supplier = models.OneToOneField(
        "stock.Supplier",
        on_delete=models.CASCADE,
        related_name="compliance_profile",
    )
    tax_id = models.CharField(max_length=64, blank=True)
    country = models.CharField(max_length=100, blank=True)
    currency = models.CharField(max_length=8, default="USD")
    payment_terms_days = models.PositiveIntegerField(
        default=30,
        help_text="Net payment terms in days (e.g., Net 30, Net 60).",
    )
    incoterms = models.CharField(
        max_length=16,
        default="DDP",
        help_text="e.g., EXW, FOB, CIF, DAP, DDP.",
    )
    iatf_16949_certified = models.BooleanField(default=False)
    iso_9001_certified = models.BooleanField(default=False)
    iso_14001_certified = models.BooleanField(default=False)
    certification_expiry_date = models.DateField(null=True, blank=True)
    risk_tier = models.CharField(
        max_length=16,
        choices=RiskTier.choices,
        default=RiskTier.LOW,
    )
    auditor_notes = models.TextField(blank=True)

    class Meta:
        ordering = ["supplier__code"]

    def __str__(self) -> str:
        return f"Profile: {self.supplier.code} [{self.risk_tier}]"


class ApprovedSupplierPart(TimeStampedModel):
    """Approved Supplier List (ASL) & PPAP qualification mapping between Supplier and Part."""

    class PPAPStatus(models.TextChoices):
        NOT_STARTED = "NOT_STARTED", "Not Started"
        SAMPLES_ORDERED = "SAMPLES", "Initial Samples Ordered"
        SUBMITTED = "SUBMITTED", "PPAP Package Submitted"
        INTERIM_APPROVED = "INTERIM", "Interim Approval"
        FULL_APPROVED = "APPROVED", "Full PPAP Approved (PSW Signed)"
        REJECTED = "REJECTED", "Rejected"

    supplier = models.ForeignKey(
        "stock.Supplier",
        on_delete=models.CASCADE,
        related_name="approved_parts",
    )
    part = models.ForeignKey(
        "stock.Part",
        on_delete=models.CASCADE,
        related_name="approved_suppliers",
    )
    supplier_part_number = models.CharField(max_length=100, blank=True)
    ppap_level = models.PositiveSmallIntegerField(
        default=3,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        help_text="AIAG PPAP submission level (1 to 5; Level 3 is standard automotive default).",
    )
    ppap_status = models.CharField(
        max_length=16,
        choices=PPAPStatus.choices,
        default=PPAPStatus.NOT_STARTED,
    )
    interim_expiry_date = models.DateField(null=True, blank=True)
    agreed_unit_price = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        default=Decimal("0.0000"),
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    currency = models.CharField(max_length=8, default="USD")
    minimum_order_quantity = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        default=Decimal("1.0000"),
        validators=[MinValueValidator(Decimal("0.0001"))],
    )
    lead_time_days = models.PositiveIntegerField(default=14)
    tooling_cost = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="Non-recurring engineering (NRE) / die / mold tooling investment.",
    )
    is_primary = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ("supplier", "part")
        ordering = ["part__sku", "-is_primary", "supplier__code"]

    def __str__(self) -> str:
        return f"{self.part.sku} <- {self.supplier.code} [{self.ppap_status}]"


class PurchaseRequisition(TimeStampedModel):
    """Internal demand request (from MRP, R&D engineering, or plant operations) before PO."""

    class SourceType(models.TextChoices):
        MRP = "MRP", "MRP Shortage Run"
        ENGINEERING = "RND", "R&D / Prototype Build"
        PLANT_MAINT = "MAINT", "Plant / Tooling / MRO"
        MANUAL = "MANUAL", "Manual Request"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        SUBMITTED = "SUBMITTED", "Pending Approval"
        APPROVED = "APPROVED", "Approved"
        CONVERTED = "CONVERTED", "Converted to RFQ / PO"
        REJECTED = "REJECTED", "Rejected"

    pr_number = models.CharField(max_length=40, unique=True)
    source_type = models.CharField(
        max_length=16,
        choices=SourceType.choices,
        default=SourceType.MRP,
    )
    program = models.ForeignKey(
        "Product_Engineering.VehicleProgram",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="purchase_requisitions",
    )
    required_by_date = models.DateField()
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    justification = models.TextField(blank=True)
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="purchase_requisitions",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_purchase_requisitions",
    )
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.pr_number} [{self.status}]"


class PurchaseRequisitionLine(TimeStampedModel):
    """Requested part line inside a PurchaseRequisition."""

    requisition = models.ForeignKey(
        PurchaseRequisition,
        on_delete=models.CASCADE,
        related_name="lines",
    )
    part = models.ForeignKey(
        "stock.Part",
        on_delete=models.PROTECT,
        related_name="pr_lines",
    )
    mrp_requirement = models.ForeignKey(
        "Production_Planning.MRPRequirement",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pr_lines",
    )
    suggested_supplier = models.ForeignKey(
        "stock.Supplier",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="suggested_pr_lines",
    )
    quantity = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        validators=[MinValueValidator(Decimal("0.0001"))],
    )
    estimated_unit_price = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        default=Decimal("0.0000"),
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["requisition", "id"]

    def __str__(self) -> str:
        return f"{self.requisition.pr_number} | {self.part.sku} x {self.quantity}"


class RequestForQuotation(TimeStampedModel):
    """RFQ sent to one or more EV component suppliers for competitive bidding."""

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        SENT = "SENT", "Sent to Suppliers"
        EVALUATING = "EVALUATING", "Evaluating Quotes"
        AWARDED = "AWARDED", "Awarded"
        CANCELLED = "CANCELLED", "Cancelled"

    rfq_number = models.CharField(max_length=40, unique=True)
    title = models.CharField(max_length=200)
    requisition = models.ForeignKey(
        PurchaseRequisition,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="rfqs",
    )
    invited_suppliers = models.ManyToManyField(
        "stock.Supplier",
        blank=True,
        related_name="invited_rfqs",
    )
    submission_deadline = models.DateField()
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="managed_rfqs",
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.rfq_number} - {self.title} [{self.status}]"


class SupplierQuotation(TimeStampedModel):
    """Supplier price, tooling, and lead-time bid submitted in response to an RFQ."""

    rfq = models.ForeignKey(
        RequestForQuotation,
        on_delete=models.CASCADE,
        related_name="quotations",
    )
    supplier = models.ForeignKey(
        "stock.Supplier",
        on_delete=models.PROTECT,
        related_name="quotations",
    )
    part = models.ForeignKey(
        "stock.Part",
        on_delete=models.PROTECT,
        related_name="supplier_quotations",
    )
    quoted_unit_price = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    tooling_nre_cost = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    currency = models.CharField(max_length=8, default="USD")
    quoted_lead_time_days = models.PositiveIntegerField(default=14)
    moq = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        default=Decimal("1.0000"),
        validators=[MinValueValidator(Decimal("0.0001"))],
    )
    valid_until = models.DateField(null=True, blank=True)
    is_selected = models.BooleanField(default=False)
    notes = models.TextField(blank=True)

    class Meta:
        unique_together = ("rfq", "supplier", "part")
        ordering = ["rfq", "part__sku", "quoted_unit_price"]

    def __str__(self) -> str:
        return f"{self.rfq.rfq_number} | {self.supplier.code} -> {self.part.sku}: {self.quoted_unit_price} {self.currency}"


class PurchaseOrder(TimeStampedModel):
    """Binding commercial order issued to a supplier for EV parts, cells, or tooling."""

    class OrderType(models.TextChoices):
        PRODUCTION = "PRODUCTION", "Series Production"
        PROTOTYPE = "PROTOTYPE", "Prototype / PPAP Sample"
        TOOLING = "TOOLING", "Tooling / NRE"
        BLANKET = "BLANKET", "Blanket / Framework Agreement"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PENDING_APPROVAL = "APPROVAL", "Pending Approval"
        ISSUED = "ISSUED", "Issued to Supplier"
        PARTIALLY_RECEIVED = "PARTIAL", "Partially Received"
        RECEIVED = "RECEIVED", "Fully Received"
        CLOSED = "CLOSED", "Closed"
        CANCELLED = "CANCELLED", "Cancelled"

    po_number = models.CharField(max_length=40, unique=True)
    order_type = models.CharField(
        max_length=16,
        choices=OrderType.choices,
        default=OrderType.PRODUCTION,
    )
    supplier = models.ForeignKey(
        "stock.Supplier",
        on_delete=models.PROTECT,
        related_name="purchase_orders",
    )
    requisition = models.ForeignKey(
        PurchaseRequisition,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="purchase_orders",
    )
    destination_warehouse = models.ForeignKey(
        "stock.Warehouse",
        on_delete=models.PROTECT,
        related_name="purchase_orders",
    )
    order_date = models.DateField(default=timezone.now)
    expected_delivery_date = models.DateField()
    currency = models.CharField(max_length=8, default="USD")
    incoterms = models.CharField(max_length=16, default="DDP")
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_purchase_orders",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_purchase_orders",
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-order_date", "-po_number"]

    def __str__(self) -> str:
        return f"{self.po_number} - {self.supplier.name} [{self.status}]"


class PurchaseOrderLine(TimeStampedModel):
    """Line item inside a PurchaseOrder tracking ordered vs. received quantities and cost."""

    purchase_order = models.ForeignKey(
        PurchaseOrder,
        on_delete=models.CASCADE,
        related_name="lines",
    )
    line_number = models.PositiveIntegerField(default=10)
    part = models.ForeignKey(
        "stock.Part",
        on_delete=models.PROTECT,
        related_name="po_lines",
    )
    quantity_ordered = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        validators=[MinValueValidator(Decimal("0.0001"))],
    )
    quantity_received = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        default=Decimal("0.0000"),
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    unit_price = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    tax_rate_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    promised_date = models.DateField(null=True, blank=True)

    class Meta:
        unique_together = ("purchase_order", "line_number")
        ordering = ["purchase_order", "line_number"]

    @property
    def open_quantity(self) -> Decimal:
        return max(self.quantity_ordered - self.quantity_received, Decimal("0.0000"))

    @property
    def line_total(self) -> Decimal:
        return (self.quantity_ordered * self.unit_price).quantize(Decimal("0.0001"))

    def __str__(self) -> str:
        return f"{self.purchase_order.po_number} #{self.line_number} - {self.part.sku}"


class GoodsReceiptNote(TimeStampedModel):
    """GRN: Inbound dock receiving document connecting supplier shipments to stock & incoming QC."""

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft / Dock Check-In"
        INSPECTION_PENDING = "QC_PENDING", "Awaiting Incoming QC"
        POSTED = "POSTED", "Posted to Stock"
        REJECTED = "REJECTED", "Rejected / Returned to Vendor"

    grn_number = models.CharField(max_length=40, unique=True)
    purchase_order = models.ForeignKey(
        PurchaseOrder,
        on_delete=models.PROTECT,
        related_name="goods_receipts",
    )
    warehouse = models.ForeignKey(
        "stock.Warehouse",
        on_delete=models.PROTECT,
        related_name="goods_receipts",
    )
    supplier_delivery_note = models.CharField(
        max_length=100,
        blank=True,
        help_text="Supplier ASN / packing slip / airway bill reference.",
    )
    received_date = models.DateTimeField(default=timezone.now)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="received_grns",
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-received_date", "-grn_number"]

    def __str__(self) -> str:
        return f"{self.grn_number} ({self.purchase_order.po_number}) [{self.status}]"


class GoodsReceiptLine(TimeStampedModel):
    """Received batch/lot line on a GRN, linked directly to stock.StockLot and stock.StockMovement."""

    grn = models.ForeignKey(
        GoodsReceiptNote,
        on_delete=models.CASCADE,
        related_name="lines",
    )
    po_line = models.ForeignKey(
        PurchaseOrderLine,
        on_delete=models.PROTECT,
        related_name="receipt_lines",
    )
    destination_location = models.ForeignKey(
        "stock.StorageLocation",
        on_delete=models.PROTECT,
        related_name="grn_lines",
        help_text="Receiving dock or quarantine bin prior to incoming quality clearance.",
    )
    lot = models.ForeignKey(
        "stock.StockLot",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="grn_lines",
    )
    quantity_received = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        validators=[MinValueValidator(Decimal("0.0001"))],
    )
    quantity_rejected = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        default=Decimal("0.0000"),
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    certificate_of_analysis_ref = models.CharField(
        max_length=120,
        blank=True,
        help_text="Mill Test Certificate (MTC), CoA, or UN 38.3 battery test doc reference.",
    )
    stock_movement = models.OneToOneField(
        "stock.StockMovement",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="grn_line",
    )

    class Meta:
        ordering = ["grn", "id"]

    def __str__(self) -> str:
        return f"{self.grn.grn_number} | {self.po_line.part.sku}: +{self.quantity_received}"


class SupplierPerformanceEvaluation(TimeStampedModel):
    """Periodic automotive supplier scorecard tracking On-Time Delivery (OTD), PPM defects, and responsiveness."""

    supplier = models.ForeignKey(
        "stock.Supplier",
        on_delete=models.CASCADE,
        related_name="performance_evaluations",
    )
    period_start = models.DateField()
    period_end = models.DateField()
    on_time_delivery_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("100.00"),
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("100.00"))],
    )
    defect_ppm = models.PositiveIntegerField(
        default=0,
        help_text="Defective Parts Per Million (PPM) detected at receiving or assembly line.",
    )
    quality_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("100.00"),
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("100.00"))],
    )
    commercial_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("100.00"),
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("100.00"))],
    )
    evaluated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="supplier_evaluations",
    )
    remarks = models.TextField(blank=True)

    class Meta:
        unique_together = ("supplier", "period_start", "period_end")
        ordering = ["-period_end", "supplier__code"]

    def __str__(self) -> str:
        return f"{self.supplier.code} Scorecard ({self.period_start} to {self.period_end})"