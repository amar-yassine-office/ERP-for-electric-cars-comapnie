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


class Currency(TimeStampedModel):
    """Supported currencies and exchange rate relative to base reporting currency."""

    code = models.CharField(max_length=8, unique=True, help_text="ISO 4217 code: USD, EUR, CNY, DZD.")
    name = models.CharField(max_length=80)
    symbol = models.CharField(max_length=8, default="$")
    exchange_rate_to_base = models.DecimalField(
        max_digits=14,
        decimal_places=6,
        default=Decimal("1.000000"),
        validators=[MinValueValidator(Decimal("0.000001"))],
        help_text="Multiplier to convert this currency into the company's base reporting currency.",
    )
    is_base_currency = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name_plural = "Currencies"
        ordering = ["-is_base_currency", "code"]

    def __str__(self) -> str:
        return f"{self.code} ({self.symbol}) - {self.name}"


class FiscalPeriod(TimeStampedModel):
    """Accounting fiscal period (month/quarter) controlling journal posting."""

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open for Posting"
        CLOSING = "CLOSING", "Period-End Closing Review"
        LOCKED = "LOCKED", "Locked / Closed"

    code = models.CharField(max_length=24, unique=True, help_text="e.g., FY2026-P12 or 2026-12")
    name = models.CharField(max_length=100)
    start_date = models.DateField()
    end_date = models.DateField()
    fiscal_year = models.PositiveIntegerField()
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.OPEN,
    )

    class Meta:
        ordering = ["-start_date", "code"]

    def __str__(self) -> str:
        return f"{self.code} ({self.start_date} to {self.end_date}) [{self.status}]"


class CostCenter(TimeStampedModel):
    """Organizational or operational cost center (R&D, Battery Line, Body Shop, Sales, Service)."""

    code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=150)
    parent_cost_center = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sub_cost_centers",
    )
    manager = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="managed_cost_centers",
    )
    annual_budget = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class ChartOfAccount(TimeStampedModel):
    """General Ledger (GL) account in the EV company's Chart of Accounts."""

    class AccountType(models.TextChoices):
        ASSET = "ASSET", "Asset (Cash, AR, Inventory, PP&E)"
        LIABILITY = "LIABILITY", "Liability (AP, Accruals, Warranty Reserve)"
        EQUITY = "EQUITY", "Equity (Paid-In Capital, Retained Earnings)"
        REVENUE = "REVENUE", "Revenue (Vehicle Sales, OTA, Service)"
        COGS = "COGS", "Cost of Goods Sold / Manufacturing Cost"
        EXPENSE = "EXPENSE", "Operating Expense (R&D, SG&A, Warranty)"

    class NormalBalance(models.TextChoices):
        DEBIT = "DEBIT", "Debit"
        CREDIT = "CREDIT", "Credit"

    account_code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=180)
    account_type = models.CharField(
        max_length=16,
        choices=AccountType.choices,
    )
    normal_balance = models.CharField(
        max_length=8,
        choices=NormalBalance.choices,
        default=NormalBalance.DEBIT,
    )
    parent_account = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="child_accounts",
    )
    currency = models.ForeignKey(
        Currency,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="accounts",
    )
    allow_direct_posting = models.BooleanField(
        default=True,
        help_text="False for summary/header control accounts; True for leaf posting accounts.",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Chart of account"
        verbose_name_plural = "Chart of accounts"
        ordering = ["account_code"]

    def __str__(self) -> str:
        return f"{self.account_code} - {self.name} [{self.account_type}]"


class JournalEntry(TimeStampedModel):
    """Double-entry General Ledger journal voucher (manual or auto-generated from operations)."""

    class SourceModule(models.TextChoices):
        MANUAL = "MANUAL", "Manual Journal Entry"
        PROCUREMENT = "AP", "Procurement / Supplier AP"
        SALES = "AR", "Sales & CRM / Customer AR"
        INVENTORY = "STOCK", "Inventory & Manufacturing Cost"
        AFTER_SALES = "SERVICE", "After-Sales & Warranty"
        PAYROLL_FIXED = "FIXED", "Fixed Assets / Depreciation / Accruals"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        POSTED = "POSTED", "Posted to GL"
        REVERSED = "REVERSED", "Reversed"

    journal_number = models.CharField(max_length=40, unique=True)
    source_module = models.CharField(
        max_length=16,
        choices=SourceModule.choices,
        default=SourceModule.MANUAL,
    )
    fiscal_period = models.ForeignKey(
        FiscalPeriod,
        on_delete=models.PROTECT,
        related_name="journal_entries",
    )
    currency = models.ForeignKey(
        Currency,
        on_delete=models.PROTECT,
        related_name="journal_entries",
    )
    posting_date = models.DateField(default=timezone.now)
    reference_code = models.CharField(
        max_length=100,
        blank=True,
        help_text="External or operational document ref (PO, GRN, Sales Order, Invoice, RO).",
    )
    description = models.TextField()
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
        related_name="created_journal_entries",
    )
    posted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="posted_journal_entries",
    )
    posted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Journal entry"
        verbose_name_plural = "Journal entries"
        ordering = ["-posting_date", "-journal_number"]

    def __str__(self) -> str:
        return f"{self.journal_number} ({self.posting_date}) [{self.status}]"


class JournalEntryLine(TimeStampedModel):
    """Debit or Credit line inside a JournalEntry."""

    journal_entry = models.ForeignKey(
        JournalEntry,
        on_delete=models.CASCADE,
        related_name="lines",
    )
    account = models.ForeignKey(
        ChartOfAccount,
        on_delete=models.PROTECT,
        related_name="journal_lines",
    )
    cost_center = models.ForeignKey(
        CostCenter,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="journal_lines",
    )
    debit_amount = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    credit_amount = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    memo = models.CharField(max_length=255, blank=True)

    class Meta:
        verbose_name = "Journal entry line"
        verbose_name_plural = "Journal entry lines"
        ordering = ["journal_entry", "id"]

    def __str__(self) -> str:
        return f"{self.journal_entry.journal_number} | {self.account.account_code}: Dr {self.debit_amount} / Cr {self.credit_amount}"


class SupplierBill(TimeStampedModel):
    """Accounts Payable (AP) vendor invoice matched against PurchaseOrder / GoodsReceiptNote."""

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PENDING_APPROVAL = "APPROVAL", "Pending 3-Way Match / Approval"
        APPROVED = "APPROVED", "Approved / Open"
        PARTIALLY_PAID = "PARTIAL", "Partially Paid"
        PAID = "PAID", "Paid in Full"
        VOID = "VOID", "Void"

    bill_number = models.CharField(max_length=40, unique=True)
    vendor_invoice_ref = models.CharField(max_length=100)
    supplier = models.ForeignKey(
        "stock.Supplier",
        on_delete=models.PROTECT,
        related_name="supplier_bills",
    )
    purchase_order = models.ForeignKey(
        "Procurement_and_Suppliers.PurchaseOrder",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="supplier_bills",
    )
    goods_receipt = models.ForeignKey(
        "Procurement_and_Suppliers.GoodsReceiptNote",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="supplier_bills",
    )
    currency = models.ForeignKey(
        Currency,
        on_delete=models.PROTECT,
        related_name="supplier_bills",
    )
    ap_account = models.ForeignKey(
        ChartOfAccount,
        on_delete=models.PROTECT,
        related_name="ap_bills",
    )
    journal_entry = models.OneToOneField(
        JournalEntry,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="supplier_bill",
    )
    bill_date = models.DateField(default=timezone.now)
    due_date = models.DateField()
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
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-bill_date", "-bill_number"]

    @property
    def balance_due(self) -> Decimal:
        return max(self.total_amount - self.paid_amount, Decimal("0.00")).quantize(Decimal("0.01"))

    def __str__(self) -> str:
        return f"{self.bill_number} ({self.supplier.code}) [{self.status}]"


class VendorPayment(TimeStampedModel):
    """Outgoing payment settlement against one or more SupplierBill records."""

    class PaymentMethod(models.TextChoices):
        BANK_TRANSFER = "WIRE", "Bank Wire / SEPA / SWIFT"
        ACH = "ACH", "ACH / Local Transfer"
        LETTER_OF_CREDIT = "LC", "Letter of Credit (L/C)"
        CHECK = "CHECK", "Check"

    payment_number = models.CharField(max_length=40, unique=True)
    supplier = models.ForeignKey(
        "stock.Supplier",
        on_delete=models.PROTECT,
        related_name="vendor_payments",
    )
    bill = models.ForeignKey(
        SupplierBill,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payments",
    )
    bank_account = models.ForeignKey(
        ChartOfAccount,
        on_delete=models.PROTECT,
        related_name="outgoing_vendor_payments",
    )
    currency = models.ForeignKey(
        Currency,
        on_delete=models.PROTECT,
        related_name="vendor_payments",
    )
    journal_entry = models.OneToOneField(
        JournalEntry,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="vendor_payment",
    )
    payment_method = models.CharField(
        max_length=16,
        choices=PaymentMethod.choices,
        default=PaymentMethod.BANK_TRANSFER,
    )
    payment_date = models.DateField(default=timezone.now)
    amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    transaction_reference = models.CharField(max_length=120, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-payment_date", "-payment_number"]

    def __str__(self) -> str:
        return f"{self.payment_number} -> {self.supplier.code}: {self.amount} {self.currency.code}"


class CustomerPaymentReceipt(TimeStampedModel):
    """Incoming customer payment (reservation deposit, vehicle settlement, or service billing)."""

    class PaymentMethod(models.TextChoices):
        BANK_TRANSFER = "WIRE", "Bank Transfer / Wire"
        CARD = "CARD", "Credit / Debit Card"
        FINANCING = "FINANCE", "Auto Loan / Fleet Lease Financing"
        CASH = "CASH", "Cash / Counter"

    receipt_number = models.CharField(max_length=40, unique=True)
    customer = models.ForeignKey(
        "Sales_and_CRM.Customer",
        on_delete=models.PROTECT,
        related_name="payment_receipts",
    )
    sales_order = models.ForeignKey(
        "Sales_and_CRM.SalesOrder",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payment_receipts",
    )
    customer_invoice = models.ForeignKey(
        "Sales_and_CRM.CustomerInvoice",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payment_receipts",
    )
    bank_account = models.ForeignKey(
        ChartOfAccount,
        on_delete=models.PROTECT,
        related_name="incoming_customer_receipts",
    )
    currency = models.ForeignKey(
        Currency,
        on_delete=models.PROTECT,
        related_name="customer_receipts",
    )
    journal_entry = models.OneToOneField(
        JournalEntry,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="customer_receipt",
    )
    payment_method = models.CharField(
        max_length=16,
        choices=PaymentMethod.choices,
        default=PaymentMethod.BANK_TRANSFER,
    )
    payment_date = models.DateField(default=timezone.now)
    amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    transaction_reference = models.CharField(max_length=120, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-payment_date", "-receipt_number"]

    def __str__(self) -> str:
        return f"{self.receipt_number} <- {self.customer.customer_code}: {self.amount} {self.currency.code}"


class WarrantyReserveAccrual(TimeStampedModel):
    """Warranty provision / reserve tracking per delivered EV for HV battery and vehicle coverage."""

    vehicle = models.ForeignKey(
        "After_Sales_Service.DeliveredVehicleRegistry",
        on_delete=models.CASCADE,
        related_name="warranty_reserves",
    )
    warranty_claim = models.ForeignKey(
        "After_Sales_Service.WarrantyClaim",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reserve_entries",
    )
    currency = models.ForeignKey(
        Currency,
        on_delete=models.PROTECT,
        related_name="warranty_reserves",
    )
    journal_entry = models.ForeignKey(
        JournalEntry,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="warranty_reserves",
    )
    accrual_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    utilized_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    entry_date = models.DateField(default=timezone.now)
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        verbose_name = "Warranty reserve entry"
        verbose_name_plural = "Warranty reserve entries"
        ordering = ["-entry_date", "-id"]

    @property
    def remaining_reserve(self) -> Decimal:
        return max(self.accrual_amount - self.utilized_amount, Decimal("0.00")).quantize(Decimal("0.01"))

    def __str__(self) -> str:
        return f"{self.vehicle.vin} | Accrual: {self.accrual_amount} / Used: {self.utilized_amount} {self.currency.code}"