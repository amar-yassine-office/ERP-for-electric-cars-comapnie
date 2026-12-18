from django.contrib import admin

# Register your models here.
from django.contrib import admin
from .models import (
    ChartOfAccount,
    CostCenter,
    Currency,
    CustomerPaymentReceipt,
    FiscalPeriod,
    JournalEntry,
    JournalEntryLine,
    SupplierBill,
    VendorPayment,
    WarrantyReserveAccrual,
)


class JournalEntryLineInline(admin.TabularInline):
    model = JournalEntryLine
    extra = 2
    autocomplete_fields = ("account", "cost_center")


@admin.register(Currency)
class CurrencyAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "symbol", "exchange_rate_to_base", "is_base_currency", "is_active")
    list_filter = ("is_base_currency", "is_active")
    search_fields = ("code", "name")


@admin.register(FiscalPeriod)
class FiscalPeriodAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "fiscal_year", "start_date", "end_date", "status")
    list_filter = ("fiscal_year", "status")
    search_fields = ("code", "name")


@admin.register(CostCenter)
class CostCenterAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "parent_cost_center", "manager", "annual_budget", "is_active")
    list_filter = ("is_active",)
    search_fields = ("code", "name")
    autocomplete_fields = ("parent_cost_center", "manager")


@admin.register(ChartOfAccount)
class ChartOfAccountAdmin(admin.ModelAdmin):
    list_display = (
        "account_code",
        "name",
        "account_type",
        "normal_balance",
        "parent_account",
        "currency",
        "allow_direct_posting",
        "is_active",
    )
    list_filter = ("account_type", "normal_balance", "allow_direct_posting", "is_active")
    search_fields = ("account_code", "name")
    autocomplete_fields = ("parent_account", "currency")


@admin.register(JournalEntry)
class JournalEntryAdmin(admin.ModelAdmin):
    list_display = (
        "journal_number",
        "source_module",
        "fiscal_period",
        "currency",
        "posting_date",
        "reference_code",
        "status",
        "created_by",
    )
    list_filter = ("source_module", "status", "fiscal_period", "posting_date")
    search_fields = ("journal_number", "reference_code", "description")
    autocomplete_fields = ("fiscal_period", "currency", "created_by", "posted_by")
    inlines = [JournalEntryLineInline]


@admin.register(JournalEntryLine)
class JournalEntryLineAdmin(admin.ModelAdmin):
    list_display = ("journal_entry", "account", "cost_center", "debit_amount", "credit_amount", "memo")
    list_filter = ("account__account_type", "cost_center")
    search_fields = ("journal_entry__journal_number", "account__account_code", "account__name", "memo")
    autocomplete_fields = ("journal_entry", "account", "cost_center")


@admin.register(SupplierBill)
class SupplierBillAdmin(admin.ModelAdmin):
    list_display = (
        "bill_number",
        "vendor_invoice_ref",
        "supplier",
        "purchase_order",
        "bill_date",
        "due_date",
        "total_amount",
        "paid_amount",
        "balance_due",
        "currency",
        "status",
    )
    list_filter = ("status", "currency", "bill_date", "due_date")
    search_fields = ("bill_number", "vendor_invoice_ref", "supplier__code", "supplier__name", "purchase_order__po_number")
    autocomplete_fields = ("supplier", "purchase_order", "goods_receipt", "currency", "ap_account", "journal_entry")


@admin.register(VendorPayment)
class VendorPaymentAdmin(admin.ModelAdmin):
    list_display = (
        "payment_number",
        "supplier",
        "bill",
        "payment_method",
        "payment_date",
        "amount",
        "currency",
        "bank_account",
    )
    list_filter = ("payment_method", "currency", "payment_date")
    search_fields = ("payment_number", "supplier__code", "supplier__name", "transaction_reference")
    autocomplete_fields = ("supplier", "bill", "bank_account", "currency", "journal_entry")


@admin.register(CustomerPaymentReceipt)
class CustomerPaymentReceiptAdmin(admin.ModelAdmin):
    list_display = (
        "receipt_number",
        "customer",
        "sales_order",
        "customer_invoice",
        "payment_method",
        "payment_date",
        "amount",
        "currency",
        "bank_account",
    )
    list_filter = ("payment_method", "currency", "payment_date")
    search_fields = ("receipt_number", "customer__customer_code", "customer__full_name_or_company", "transaction_reference")
    autocomplete_fields = ("customer", "sales_order", "customer_invoice", "bank_account", "currency", "journal_entry")


@admin.register(WarrantyReserveAccrual)
class WarrantyReserveAccrualAdmin(admin.ModelAdmin):
    list_display = (
        "vehicle",
        "warranty_claim",
        "accrual_amount",
        "utilized_amount",
        "remaining_reserve",
        "currency",
        "entry_date",
    )
    list_filter = ("currency", "entry_date")
    search_fields = ("vehicle__vin", "warranty_claim__claim_number", "notes")
    autocomplete_fields = ("vehicle", "warranty_claim", "currency", "journal_entry")