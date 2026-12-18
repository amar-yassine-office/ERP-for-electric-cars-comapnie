from django.contrib import admin

# Register your models here.
from django.contrib import admin
from .models import (
    AssetCategory,
    MaintenancePartUsage,
    MaintenancePlan,
    MaintenanceWorkOrder,
    PlantAsset,
)


class MaintenancePlanInline(admin.TabularInline):
    model = MaintenancePlan
    extra = 0


class MaintenancePartUsageInline(admin.TabularInline):
    model = MaintenancePartUsage
    extra = 0
    autocomplete_fields = ("part", "lot", "source_location", "stock_movement")


@admin.register(AssetCategory)
class AssetCategoryAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "requires_loto_procedure")
    list_filter = ("requires_loto_procedure",)
    search_fields = ("code", "name", "description")


@admin.register(PlantAsset)
class PlantAssetAdmin(admin.ModelAdmin):
    list_display = (
        "asset_code",
        "name",
        "category",
        "work_center",
        "criticality",
        "status",
        "operating_hours_total",
        "cycle_count_total",
    )
    list_filter = ("category", "criticality", "status", "work_center")
    search_fields = ("asset_code", "name", "manufacturer", "model_number", "serial_number")
    autocomplete_fields = ("category", "parent_asset", "work_center", "storage_zone")
    inlines = [MaintenancePlanInline]


@admin.register(MaintenancePlan)
class MaintenancePlanAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "name",
        "asset",
        "trigger_type",
        "interval_value",
        "estimated_duration_hours",
        "next_due_date",
        "is_active",
    )
    list_filter = ("trigger_type", "is_active", "next_due_date")
    search_fields = ("code", "name", "asset__asset_code", "asset__name")
    autocomplete_fields = ("asset",)


@admin.register(MaintenanceWorkOrder)
class MaintenanceWorkOrderAdmin(admin.ModelAdmin):
    list_display = (
        "wo_number",
        "title",
        "maintenance_type",
        "priority",
        "status",
        "asset",
        "loto_verified",
        "labor_hours",
        "assigned_technician",
        "completed_at",
    )
    list_filter = ("maintenance_type", "priority", "status", "loto_verified")
    search_fields = ("wo_number", "title", "asset__asset_code", "asset__name", "work_performed")
    autocomplete_fields = (
        "asset",
        "maintenance_plan",
        "downtime_event",
        "requested_by",
        "assigned_technician",
    )
    inlines = [MaintenancePartUsageInline]


@admin.register(MaintenancePartUsage)
class MaintenancePartUsageAdmin(admin.ModelAdmin):
    list_display = (
        "work_order",
        "part",
        "lot",
        "source_location",
        "quantity_used",
        "unit_cost",
        "total_cost",
    )
    list_filter = ("source_location__warehouse",)
    search_fields = ("work_order__wo_number", "part__sku", "part__name", "lot__lot_number")
    autocomplete_fields = ("work_order", "part", "lot", "source_location", "stock_movement")