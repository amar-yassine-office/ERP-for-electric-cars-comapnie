from django.contrib import admin

# Register your models here.
from django.contrib import admin
from .models import (
    ApprovedSupplierPart,
    GoodsReceiptLine,
    GoodsReceiptNote,
    PurchaseOrder,
    PurchaseOrderLine,
    PurchaseRequisition,
    PurchaseRequisitionLine,
    RequestForQuotation,
    SupplierComplianceProfile,
    SupplierPerformanceEvaluation,
    SupplierQuotation,
)


class PurchaseRequisitionLineInline(admin.TabularInline):
    model = PurchaseRequisitionLine
    extra = 1
    autocomplete_fields = ("part", "mrp_requirement", "suggested_supplier")


class SupplierQuotationInline(admin.TabularInline):
    model = SupplierQuotation
    extra = 1
    autocomplete_fields = ("supplier", "part")


class PurchaseOrderLineInline(admin.TabularInline):
    model = PurchaseOrderLine
    extra = 1
    autocomplete_fields = ("part",)


class GoodsReceiptLineInline(admin.TabularInline):
    model = GoodsReceiptLine
    extra = 1
    autocomplete_fields = ("po_line", "destination_location", "lot", "stock_movement")


@admin.register(SupplierComplianceProfile)
class SupplierComplianceProfileAdmin(admin.ModelAdmin):
    list_display = (
        "supplier",
        "country",
        "currency",
        "payment_terms_days",
        "incoterms",
        "iatf_16949_certified",
        "iso_9001_certified",
        "certification_expiry_date",
        "risk_tier",
    )
    list_filter = ("iatf_16949_certified", "iso_9001_certified", "risk_tier", "currency")
    search_fields = ("supplier__code", "supplier__name", "tax_id", "country")
    autocomplete_fields = ("supplier",)


@admin.register(ApprovedSupplierPart)
class ApprovedSupplierPartAdmin(admin.ModelAdmin):
    list_display = (
        "part",
        "supplier",
        "supplier_part_number",
        "ppap_level",
        "ppap_status",
        "agreed_unit_price",
        "currency",
        "lead_time_days",
        "is_primary",
        "is_active",
    )
    list_filter = ("ppap_status", "ppap_level", "is_primary", "is_active")
    search_fields = ("part__sku", "part__name", "supplier__code", "supplier__name", "supplier_part_number")
    autocomplete_fields = ("supplier", "part")


@admin.register(PurchaseRequisition)
class PurchaseRequisitionAdmin(admin.ModelAdmin):
    list_display = (
        "pr_number",
        "source_type",
        "program",
        "required_by_date",
        "status",
        "requested_by",
        "approved_by",
    )
    list_filter = ("source_type", "status", "program", "required_by_date")
    search_fields = ("pr_number", "justification", "program__code")
    autocomplete_fields = ("program", "requested_by", "approved_by")
    inlines = [PurchaseRequisitionLineInline]


@admin.register(PurchaseRequisitionLine)
class PurchaseRequisitionLineAdmin(admin.ModelAdmin):
    list_display = (
        "requisition",
        "part",
        "quantity",
        "estimated_unit_price",
        "suggested_supplier",
        "mrp_requirement",
    )
    search_fields = ("requisition__pr_number", "part__sku", "part__name")
    autocomplete_fields = ("requisition", "part", "mrp_requirement", "suggested_supplier")


@admin.register(RequestForQuotation)
class RequestForQuotationAdmin(admin.ModelAdmin):
    list_display = ("rfq_number", "title", "requisition", "submission_deadline", "status", "buyer")
    list_filter = ("status", "submission_deadline")
    search_fields = ("rfq_number", "title")
    autocomplete_fields = ("requisition", "buyer")
    filter_horizontal = ("invited_suppliers",)
    inlines = [SupplierQuotationInline]


@admin.register(SupplierQuotation)
class SupplierQuotationAdmin(admin.ModelAdmin):
    list_display = (
        "rfq",
        "supplier",
        "part",
        "quoted_unit_price",
        "tooling_nre_cost",
        "currency",
        "quoted_lead_time_days",
        "is_selected",
    )
    list_filter = ("is_selected", "currency")
    search_fields = ("rfq__rfq_number", "supplier__code", "supplier__name", "part__sku")
    autocomplete_fields = ("rfq", "supplier", "part")


@admin.register(PurchaseOrder)
class PurchaseOrderAdmin(admin.ModelAdmin):
    list_display = (
        "po_number",
        "order_type",
        "supplier",
        "destination_warehouse",
        "order_date",
        "expected_delivery_date",
        "currency",
        "status",
    )
    list_filter = ("order_type", "status", "order_date", "destination_warehouse")
    search_fields = ("po_number", "supplier__code", "supplier__name")
    autocomplete_fields = ("supplier", "requisition", "destination_warehouse", "buyer", "approved_by")
    inlines = [PurchaseOrderLineInline]


@admin.register(PurchaseOrderLine)
class PurchaseOrderLineAdmin(admin.ModelAdmin):
    list_display = (
        "purchase_order",
        "line_number",
        "part",
        "quantity_ordered",
        "quantity_received",
        "open_quantity",
        "unit_price",
        "promised_date",
    )
    search_fields = ("purchase_order__po_number", "part__sku", "part__name")
    autocomplete_fields = ("purchase_order", "part")


@admin.register(GoodsReceiptNote)
class GoodsReceiptNoteAdmin(admin.ModelAdmin):
    list_display = (
        "grn_number",
        "purchase_order",
        "warehouse",
        "supplier_delivery_note",
        "received_date",
        "status",
        "received_by",
    )
    list_filter = ("status", "warehouse", "received_date")
    search_fields = ("grn_number", "purchase_order__po_number", "supplier_delivery_note")
    autocomplete_fields = ("purchase_order", "warehouse", "received_by")
    inlines = [GoodsReceiptLineInline]


@admin.register(GoodsReceiptLine)
class GoodsReceiptLineAdmin(admin.ModelAdmin):
    list_display = (
        "grn",
        "po_line",
        "destination_location",
        "lot",
        "quantity_received",
        "quantity_rejected",
        "certificate_of_analysis_ref",
    )
    search_fields = ("grn__grn_number", "po_line__part__sku", "lot__lot_number", "certificate_of_analysis_ref")
    autocomplete_fields = ("grn", "po_line", "destination_location", "lot", "stock_movement")


@admin.register(SupplierPerformanceEvaluation)
class SupplierPerformanceEvaluationAdmin(admin.ModelAdmin):
    list_display = (
        "supplier",
        "period_start",
        "period_end",
        "on_time_delivery_pct",
        "defect_ppm",
        "quality_score",
        "commercial_score",
    )
    list_filter = ("period_end",)
    search_fields = ("supplier__code", "supplier__name")
    autocomplete_fields = ("supplier", "evaluated_by")