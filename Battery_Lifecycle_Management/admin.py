from django.contrib import admin

# Register your models here.
from django.contrib import admin
from .models import (
    BatteryHealthAssessment,
    BatteryReconditioningOrder,
    BatteryRecyclingBatch,
    BatteryRecyclingItem,
)


class BatteryRecyclingItemInline(admin.TabularInline):
    model = BatteryRecyclingItem
    extra = 0
    autocomplete_fields = ("battery_unit", "assessment", "linked_ncr")


@admin.register(BatteryHealthAssessment)
class BatteryHealthAssessmentAdmin(admin.ModelAdmin):
    list_display = (
        "assessment_number",
        "battery_unit",
        "measured_soh_pct",
        "cell_imbalance_mv",
        "thermal_runaway_risk_flag",
        "recommended_path",
        "assessed_at",
        "assessed_by",
    )
    list_filter = ("recommended_path", "thermal_runaway_risk_flag", "assessed_at")
    search_fields = ("assessment_number", "battery_unit__battery_passport_id", "findings")
    autocomplete_fields = ("battery_unit", "repair_order", "assessed_by")


@admin.register(BatteryReconditioningOrder)
class BatteryReconditioningOrderAdmin(admin.ModelAdmin):
    list_display = (
        "order_number",
        "battery_unit",
        "purpose",
        "status",
        "post_soh_pct",
        "estimated_cost",
        "currency_code",
        "assigned_engineer",
        "completed_at",
    )
    list_filter = ("purpose", "status", "currency_code")
    search_fields = ("order_number", "battery_unit__battery_passport_id", "second_life_application")
    autocomplete_fields = ("battery_unit", "assessment", "assigned_engineer")


@admin.register(BatteryRecyclingBatch)
class BatteryRecyclingBatchAdmin(admin.ModelAdmin):
    list_display = (
        "batch_number",
        "recycler_supplier",
        "source_warehouse",
        "dispatch_date",
        "total_gross_weight_kg",
        "manifest_reference",
        "status",
    )
    list_filter = ("status", "dispatch_date")
    search_fields = ("batch_number", "recycler_supplier__name", "recycler_supplier__code", "manifest_reference")
    autocomplete_fields = ("recycler_supplier", "source_warehouse", "journal_entry")
    inlines = [BatteryRecyclingItemInline]


@admin.register(BatteryRecyclingItem)
class BatteryRecyclingItemAdmin(admin.ModelAdmin):
    list_display = (
        "recycling_batch",
        "battery_unit",
        "discharge_state_pct",
        "unit_weight_kg",
        "recovered_lithium_kg",
        "recovered_cobalt_kg",
        "recovered_nickel_kg",
        "is_processed",
    )
    list_filter = ("is_processed",)
    search_fields = ("recycling_batch__batch_number", "battery_unit__battery_passport_id")
    autocomplete_fields = ("recycling_batch", "battery_unit", "assessment", "linked_ncr")