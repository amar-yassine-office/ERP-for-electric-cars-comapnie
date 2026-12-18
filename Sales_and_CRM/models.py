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


class Customer(TimeStampedModel):
    """Individual buyer, corporate fleet client, or authorized EV dealer/partner."""

    class CustomerType(models.TextChoices):
        INDIVIDUAL = "INDIVIDUAL", "Individual Retail Buyer"
        CORPORATE_FLEET = "FLEET", "Corporate / Commercial Fleet"
        DEALER = "DEALER", "Authorized Dealer / Distributor"
        GOVERNMENT = "GOV", "Government / Municipal"

    customer_code = models.CharField(max_length=40, unique=True)
    customer_type = models.CharField(
        max_length=16,
        choices=CustomerType.choices,
        default=CustomerType.INDIVIDUAL,
    )
    full_name_or_company = models.CharField(max_length=200)
    contact_person = models.CharField(max_length=150, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    country = models.CharField(max_length=100, blank=True)
    city = models.CharField(max_length=100, blank=True)
    address = models.TextField(blank=True)
    tax_or_registration_id = models.CharField(max_length=64, blank=True)
    credit_limit = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["customer_code", "full_name_or_company"]

    def __str__(self) -> str:
        return f"{self.customer_code} - {self.full_name_or_company}"


class LeadOpportunity(TimeStampedModel):
    """Sales lead or B2B fleet/dealer opportunity in the CRM pipeline."""

    class Stage(models.TextChoices):
        NEW = "NEW", "New Lead"
        QUALIFIED = "QUALIFIED", "Qualified"
        TEST_DRIVE = "TEST_DRIVE", "Test Drive / Demo"
        PROPOSAL = "PROPOSAL", "Quote / Proposal Sent"
        NEGOTIATION = "NEGOTIATION", "Contract / Fleet Negotiation"
        WON = "WON", "Closed Won"
        LOST = "LOST", "Closed Lost"

    opportunity_code = models.CharField(max_length=40, unique=True)
    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="opportunities",
    )
    program = models.ForeignKey(
        "Product_Engineering.VehicleProgram",
        on_delete=models.PROTECT,
        related_name="sales_opportunities",
    )
    title = models.CharField(max_length=200)
    stage = models.CharField(
        max_length=16,
        choices=Stage.choices,
        default=Stage.NEW,
    )
    estimated_units = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
    )
    estimated_value = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    currency = models.CharField(max_length=8, default="USD")
    expected_close_date = models.DateField(null=True, blank=True)
    assigned_sales_rep = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_opportunities",
    )
    notes = models.TextField(blank=True)

    class Meta:
        verbose_name = "Lead / Opportunity"
        verbose_name_plural = "Leads & Opportunities"
        ordering = ["-created_at", "-opportunity_code"]

    def __str__(self) -> str:
        return f"{self.opportunity_code} - {self.title} [{self.stage}]"


class VehicleTrimConfiguration(TimeStampedModel):
    """Sellable EV trim, battery pack option, powertrain, and base price for a VehicleProgram."""

    program = models.ForeignKey(
        "Product_Engineering.VehicleProgram",
        on_delete=models.CASCADE,
        related_name="trim_configurations",
    )
    code = models.CharField(max_length=40, unique=True, help_text="e.g., X1-LR-AWD-82KWH")
    trim_name = models.CharField(max_length=150, help_text="e.g., Long Range AWD, Performance")
    battery_capacity_kwh = models.DecimalField(
        max_digits=7,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("1.00"))],
    )
    drivetrain = models.CharField(
        max_length=32,
        default="AWD",
        help_text="RWD, FWD, Dual-Motor AWD, Tri-Motor.",
    )
    estimated_range_km = models.PositiveIntegerField(default=450)
    base_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    currency = models.CharField(max_length=8, default="USD")
    is_available_for_order = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Vehicle trim configuration"
        verbose_name_plural = "Vehicle trim configurations"
        ordering = ["program__code", "code"]

    def __str__(self) -> str:
        return f"{self.code} - {self.trim_name} ({self.base_price} {self.currency})"


class VehicleOptionPackage(TimeStampedModel):
    """Selectable EV options such as exterior paint, wheels, ADAS/FSD package, or wall charger."""

    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=150)
    option_category = models.CharField(
        max_length=40,
        default="EXTERIOR",
        help_text="e.g., EXTERIOR, INTERIOR, WHEELS, ADAS_SOFTWARE, CHARGING.",
    )
    additional_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    currency = models.CharField(max_length=8, default="USD")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["option_category", "code"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name} (+{self.additional_price} {self.currency})"


class SalesOrder(TimeStampedModel):
    """Binding EV reservation or sales order placed by a Customer."""

    class OrderType(models.TextChoices):
        RESERVATION = "RESERVATION", "Vehicle Reservation / Deposit"
        RETAIL_ORDER = "RETAIL", "Confirmed Retail Order"
        FLEET_ORDER = "FLEET", "Fleet / B2B Order"
        DEALER_ALLOCATION = "DEALER", "Dealer Allocation Order"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        RESERVED = "RESERVED", "Deposit Paid / Reserved"
        CONFIRMED = "CONFIRMED", "Order Confirmed"
        IN_PRODUCTION = "IN_PROD", "Scheduled / In Production"
        READY_FOR_DELIVERY = "READY", "Ready for Delivery"
        DELIVERED = "DELIVERED", "Delivered"
        CANCELLED = "CANCELLED", "Cancelled"

    order_number = models.CharField(max_length=40, unique=True)
    order_type = models.CharField(
        max_length=16,
        choices=OrderType.choices,
        default=OrderType.RETAIL_ORDER,
    )
    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        related_name="sales_orders",
    )
    opportunity = models.ForeignKey(
        LeadOpportunity,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sales_orders",
    )
    order_date = models.DateField(default=timezone.now)
    target_delivery_date = models.DateField(null=True, blank=True)
    currency = models.CharField(max_length=8, default="USD")
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    sales_rep = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_sales_orders",
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-order_date", "-order_number"]

    def __str__(self) -> str:
        return f"{self.order_number} - {self.customer.full_name_or_company} [{self.status}]"


class SalesOrderLine(TimeStampedModel):
    """Configured vehicle line inside a SalesOrder with selected trim, options, and quantity."""

    sales_order = models.ForeignKey(
        SalesOrder,
        on_delete=models.CASCADE,
        related_name="lines",
    )
    line_number = models.PositiveIntegerField(default=10)
    trim_configuration = models.ForeignKey(
        VehicleTrimConfiguration,
        on_delete=models.PROTECT,
        related_name="order_lines",
    )
    selected_options = models.ManyToManyField(
        VehicleOptionPackage,
        blank=True,
        related_name="order_lines",
    )
    quantity = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
    )
    unit_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    discount_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )

    class Meta:
        unique_together = ("sales_order", "line_number")
        ordering = ["sales_order", "line_number"]

    @property
    def line_subtotal(self) -> Decimal:
        gross = self.unit_price * Decimal(self.quantity)
        return max(gross - self.discount_amount, Decimal("0.00")).quantize(Decimal("0.01"))

    def __str__(self) -> str:
        return f"{self.sales_order.order_number} #{self.line_number} - {self.trim_configuration.code} x {self.quantity}"


class VehicleAllocation(TimeStampedModel):
    """Links a SalesOrderLine to a specific built unit/VIN from Shop_Floor and/or stock item."""

    class AllocationStatus(models.TextChoices):
        PENDING_BUILD = "PENDING", "Awaiting Build / VIN Assignment"
        ASSIGNED = "ASSIGNED", "VIN Assigned"
        IN_TRANSIT = "IN_TRANSIT", "In Transit to Delivery Hub"
        DELIVERED = "DELIVERED", "Handed Over to Customer"
        RELEASED = "RELEASED", "Allocation Released"

    sales_order_line = models.ForeignKey(
        SalesOrderLine,
        on_delete=models.CASCADE,
        related_name="allocations",
    )
    unit_build = models.OneToOneField(
        "Shop_Floor.UnitBuildRecord",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sales_allocation",
    )
    serialized_vehicle = models.OneToOneField(
        "stock.SerializedItem",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sales_allocation",
    )
    vin = models.CharField(max_length=64, blank=True, help_text="Assigned Vehicle Identification Number (VIN).")
    status = models.CharField(
        max_length=16,
        choices=AllocationStatus.choices,
        default=AllocationStatus.PENDING_BUILD,
    )
    assigned_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    delivery_notes = models.TextField(blank=True)

    class Meta:
        ordering = ["sales_order_line", "id"]

    def __str__(self) -> str:
        vin_label = self.vin or "UNASSIGNED-VIN"
        return f"{self.sales_order_line.sales_order.order_number} | {vin_label} [{self.status}]"


class CustomerInvoice(TimeStampedModel):
    """Customer billing / deposit / final settlement invoice tied to a SalesOrder."""

    class InvoiceType(models.TextChoices):
        DEPOSIT = "DEPOSIT", "Reservation / Deposit Invoice"
        FINAL_VEHICLE = "FINAL", "Final Vehicle Invoice"
        OPTION_SERVICE = "OTHER", "Options / Accessories / Delivery"

    class PaymentStatus(models.TextChoices):
        UNPAID = "UNPAID", "Unpaid"
        PARTIALLY_PAID = "PARTIAL", "Partially Paid"
        PAID = "PAID", "Paid in Full"
        REFUNDED = "REFUNDED", "Refunded"
        VOID = "VOID", "Void"

    invoice_number = models.CharField(max_length=40, unique=True)
    sales_order = models.ForeignKey(
        SalesOrder,
        on_delete=models.PROTECT,
        related_name="invoices",
    )
    invoice_type = models.CharField(
        max_length=16,
        choices=InvoiceType.choices,
        default=InvoiceType.FINAL_VEHICLE,
    )
    issue_date = models.DateField(default=timezone.now)
    due_date = models.DateField(null=True, blank=True)
    subtotal_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    tax_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    total_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    paid_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    currency = models.CharField(max_length=8, default="USD")
    payment_status = models.CharField(
        max_length=16,
        choices=PaymentStatus.choices,
        default=PaymentStatus.UNPAID,
    )

    class Meta:
        ordering = ["-issue_date", "-invoice_number"]

    @property
    def balance_due(self) -> Decimal:
        return max(self.total_amount - self.paid_amount, Decimal("0.00")).quantize(Decimal("0.01"))

    def __str__(self) -> str:
        return f"{self.invoice_number} ({self.sales_order.order_number}) [{self.payment_status}]"