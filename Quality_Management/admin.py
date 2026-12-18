from django.contrib import admin

# Register your models here.
from django.contrib import admin
from .models import (
    CAPA8DReport,
    CalibrationEquipment,
    ControlPlanCharacteristic,
    InspectionControlPlan,
    InspectionMeasurement,
    NonConformanceReport,
    QualityInspection,
)


class ControlPlanCharacteristicInline(admin.TabularInline):
    model = ControlPlanCharacteristic
    extra = 1


class InspectionMeasurementInline(admin.TabularInline):
    model = InspectionMeasurement
    extra = 0
    autocomplete_fields = ("characteristic", "equipment")


@admin.register(InspectionControlPlan)
class InspectionControlPlanAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "name",
        "stage",
        "part",
        "item_revision",
        "routing_operation",
        "revision",
        "is_active",
    )
    list_filter = ("stage", "is_active")
    search_fields = ("code", "name", "part__sku", "part__name")
    autocomplete_fields = ("part", "item_revision", "routing_operation", "approved_by")
    inlines = [ControlPlanCharacteristicInline]


@admin.register(ControlPlanCharacteristic)
class ControlPlanCharacteristicAdmin(admin.ModelAdmin):
    list_display = (
        "control_plan",
        "sequence",
        "characteristic_name",
        "classification",
        "measurement_method",
        "lower_spec_limit",
        "target_value",
        "upper_spec_limit",
        "unit_label",
    )
    list_filter = ("classification", "is_attribute_check")
    search_fields = ("control_plan__code", "characteristic_name", "measurement_method")
    autocomplete_fields = ("control_plan",)


@admin.register(CalibrationEquipment)
class CalibrationEquipmentAdmin(admin.ModelAdmin):
    list_display = (
        "asset_tag",
        "name",
        "serial_number",
        "work_center",
        "last_calibrated_date",
        "next_calibration_due",
        "status",
    )
    list_filter = ("status", "work_center", "next_calibration_due")
    search_fields = ("asset_tag", "name", "serial_number", "calibration_certificate_ref")
    autocomplete_fields = ("work_center",)


@admin.register(QualityInspection)
class QualityInspectionAdmin(admin.ModelAdmin):
    list_display = (
        "inspection_number",
        "control_plan",
        "part",
        "lot",
        "serialized_item",
        "unit_build",
        "sample_quantity",
        "result",
        "inspected_at",
        "inspector",
    )
    list_filter = ("result", "control_plan__stage", "inspected_at")
    search_fields = (
        "inspection_number",
        "part__sku",
        "lot__lot_number",
        "serialized_item__serial_number",
        "unit_build__serial_or_vin",
    )
    autocomplete_fields = (
        "control_plan",
        "part",
        "lot",
        "serialized_item",
        "grn_line",
        "production_order",
        "unit_build",
        "inspector",
    )
    inlines = [InspectionMeasurementInline]


@admin.register(InspectionMeasurement)
class InspectionMeasurementAdmin(admin.ModelAdmin):
    list_display = (
        "inspection",
        "characteristic",
        "equipment",
        "measured_value",
        "attribute_passed",
        "is_within_spec",
    )
    list_filter = ("is_within_spec", "attribute_passed")
    search_fields = (
        "inspection__inspection_number",
        "characteristic__characteristic_name",
        "equipment__asset_tag",
    )
    autocomplete_fields = ("inspection", "characteristic", "equipment")


@admin.register(NonConformanceReport)
class NonConformanceReportAdmin(admin.ModelAdmin):
    list_display = (
        "ncr_number",
        "title",
        "source",
        "severity",
        "status",
        "part",
        "lot",
        "supplier",
        "affected_quantity",
        "owner",
    )
    list_filter = ("source", "severity", "status", "created_at")
    search_fields = (
        "ncr_number",
        "title",
        "part__sku",
        "lot__lot_number",
        "serialized_item__serial_number",
        "supplier__name",
    )
    autocomplete_fields = (
        "part",
        "lot",
        "serialized_item",
        "supplier",
        "inspection",
        "quarantine_order",
        "reported_by",
        "owner",
    )


@admin.register(CAPA8DReport)
class CAPA8DReportAdmin(admin.ModelAdmin):
    list_display = (
        "capa_number",
        "ncr",
        "is_supplier_scar",
        "status",
        "lead_engineer",
        "due_date",
        "verified_by",
        "closed_at",
    )
    list_filter = ("is_supplier_scar", "status", "due_date")
    search_fields = (
        "capa_number",
        "ncr__ncr_number",
        "d2_problem_statement",
        "d4_root_cause",
    )
    autocomplete_fields = ("ncr", "lead_engineer", "verified_by")