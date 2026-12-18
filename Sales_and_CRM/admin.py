from django.contrib import admin

# Register your models here.
from django.contrib import admin
from .models import (
    Customer,
    CustomerInvoice,
    LeadOpportunity,
    SalesOrder,
    SalesOrderLine,
    VehicleAllocation,
    VehicleOptionPackage,
    VehicleTrimConfiguration,
)


class SalesOrderLineInline(admin.TabularInline):
    model = SalesOrderLine
    extra = 1
    autocomplete_fields = ("trim_configuration",)
    filter_horizontal = ("selected_options",)


class CustomerInvoiceInline(admin.TabularInline):
    model = CustomerInvoice
    extra = 0


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = (
        "customer_code",
        "full_name_or_company",
        "customer_type",
        "country",
        "city",
        "phone",
        "email",
        "is_active",
    )
    list_filter = ("customer_type", "country", "is_active")
    search_fields = ("customer_code", "full_name_or_company", "contact_person", "email", "phone", "tax_or_registration_id")


@admin.register(LeadOpportunity)
class LeadOpportunityAdmin(admin.ModelAdmin):
    list_display = (
        "opportunity_code",
        "title",
        "customer",
        "program",
        "stage",
        "estimated_units",
        "estimated_value",
        "currency",
        "expected_close_date",
        "assigned_sales_rep",
    )
    list_filter = ("stage", "program", "expected_close_date")
    search_fields = ("opportunity_code", "title", "customer__full_name_or_company", "customer__customer_code")
    autocomplete_fields = ("customer", "program", "assigned_sales_rep")


@admin.register(VehicleTrimConfiguration)
class VehicleTrimConfigurationAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "trim_name",
        "program",
        "battery_capacity_kwh",
        "drivetrain",
        "estimated_range_km",
        "base_price",
        "currency",
        "is_available_for_order",
    )
    list_filter = ("program", "drivetrain", "is_available_for_order")
    search_fields = ("code", "trim_name", "program__code", "program__name")
    autocomplete_fields = ("program",)


@admin.register(VehicleOptionPackage)
class VehicleOptionPackageAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "option_category", "additional_price", "currency", "is_active")
    list_filter = ("option_category", "is_active")
    search_fields = ("code", "name", "option_category")


@admin.register(SalesOrder)
class SalesOrderAdmin(admin.ModelAdmin):
    list_display = (
        "order_number",
        "order_type",
        "customer",
        "order_date",
        "target_delivery_date",
        "currency",
        "status",
        "sales_rep",
    )
    list_filter = ("order_type", "status", "order_date")
    search_fields = ("order_number", "customer__full_name_or_company", "customer__customer_code")
    autocomplete_fields = ("customer", "opportunity", "sales_rep")
    inlines = [SalesOrderLineInline, CustomerInvoiceInline]


@admin.register(SalesOrderLine)
class SalesOrderLineAdmin(admin.ModelAdmin):
    list_display = (
        "sales_order",
        "line_number",
        "trim_configuration",
        "quantity",
        "unit_price",
        "discount_amount",
        "line_subtotal",
    )
    search_fields = ("sales_order__order_number", "trim_configuration__code", "trim_configuration__trim_name")
    autocomplete_fields = ("sales_order", "trim_configuration")
    filter_horizontal = ("selected_options",)


@admin.register(VehicleAllocation)
class VehicleAllocationAdmin(admin.ModelAdmin):
    list_display = (
        "sales_order_line",
        "vin",
        "unit_build",
        "serialized_vehicle",
        "status",
        "assigned_at",
        "delivered_at",
    )
    list_filter = ("status", "assigned_at", "delivered_at")
    search_fields = ("vin", "sales_order_line__sales_order__order_number", "unit_build__serial_or_vin")
    autocomplete_fields = ("sales_order_line", "unit_build", "serialized_vehicle")


@admin.register(CustomerInvoice)
class CustomerInvoiceAdmin(admin.ModelAdmin):
    list_display = (
        "invoice_number",
        "sales_order",
        "invoice_type",
        "issue_date",
        "due_date",
        "total_amount",
        "paid_amount",
        "balance_due",
        "currency",
        "payment_status",
    )
    list_filter = ("invoice_type", "payment_status", "issue_date")
    search_fields = ("invoice_number", "sales_order__order_number", "sales_order__customer__full_name_or_company")
    autocomplete_fields = ("sales_order",)