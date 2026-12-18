from django.contrib import admin

# Register your models here.
from django.contrib import admin
from .models import (
    MRPRequirement,
    ManufacturingBOM,
    ManufacturingBOMLine,
    MasterProductionSchedule,
    MaterialReservation,
    ProductionOrder,
    RoutingOperation,
    WorkCenter,
)


class ManufacturingBOMLineInline(admin.TabularInline):
    model = ManufacturingBOMLine
    extra = 1
    autocomplete_fields = ("component_part", "line_side_location")


class RoutingOperationInline(admin.TabularInline):
    model = RoutingOperation
    extra = 1
    autocomplete_fields = ("work_center",)


class MaterialReservationInline(admin.TabularInline):
    model = MaterialReservation
    extra = 0
    autocomplete_fields = ("part", "lot", "storage_location")


@admin.register(ManufacturingBOM)
class ManufacturingBOMAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "parent_part",
        "program",
        "version",
        "status",
        "effective_from",
        "effective_to",
    )
    list_filter = ("status", "program", "effective_from")
    search_fields = ("code", "parent_part__sku", "parent_part__name", "program__code")
    autocomplete_fields = ("program", "engineering_bom", "parent_part")
    inlines = [ManufacturingBOMLineInline, RoutingOperationInline]


@admin.register(ManufacturingBOMLine)
class ManufacturingBOMLineAdmin(admin.ModelAdmin):
    list_display = (
        "mbom",
        "sequence",
        "component_part",
        "quantity_per_unit",
        "scrap_factor_pct",
        "gross_quantity_per_unit",
        "line_side_location",
        "is_phantom",
    )
    list_filter = ("is_phantom", "mbom__status")
    search_fields = ("mbom__code", "component_part__sku", "component_part__name")
    autocomplete_fields = ("mbom", "component_part", "line_side_location")


@admin.register(WorkCenter)
class WorkCenterAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "name",
        "center_type",
        "warehouse",
        "daily_available_hours",
        "efficiency_pct",
        "hourly_cost",
        "is_active",
    )
    list_filter = ("center_type", "warehouse", "is_active")
    search_fields = ("code", "name", "warehouse__code")
    autocomplete_fields = ("warehouse",)


@admin.register(RoutingOperation)
class RoutingOperationAdmin(admin.ModelAdmin):
    list_display = (
        "mbom",
        "operation_number",
        "name",
        "work_center",
        "setup_time_minutes",
        "cycle_time_minutes",
        "standard_headcount",
        "quality_gate_required",
    )
    list_filter = ("quality_gate_required", "work_center")
    search_fields = ("mbom__code", "name", "work_center__code")
    autocomplete_fields = ("mbom", "work_center")


@admin.register(MasterProductionSchedule)
class MasterProductionScheduleAdmin(admin.ModelAdmin):
    list_display = (
        "schedule_code",
        "program",
        "part",
        "period_start",
        "period_end",
        "forecast_quantity",
        "firm_order_quantity",
        "status",
    )
    list_filter = ("status", "program", "period_start")
    search_fields = ("schedule_code", "part__sku", "part__name", "program__code")
    autocomplete_fields = ("program", "part", "created_by")


@admin.register(MRPRequirement)
class MRPRequirementAdmin(admin.ModelAdmin):
    list_display = (
        "mps_entry",
        "part",
        "required_date",
        "gross_requirement",
        "projected_on_hand",
        "net_requirement",
        "suggested_action",
        "suggested_order_date",
        "is_released",
    )
    list_filter = ("suggested_action", "is_released", "required_date")
    search_fields = ("part__sku", "part__name", "mps_entry__schedule_code")
    autocomplete_fields = ("mps_entry", "part")


@admin.register(ProductionOrder)
class ProductionOrderAdmin(admin.ModelAdmin):
    list_display = (
        "order_number",
        "order_type",
        "program",
        "mbom",
        "work_center",
        "planned_quantity",
        "completed_quantity",
        "scrapped_quantity",
        "planned_start_date",
        "planned_end_date",
        "status",
    )
    list_filter = ("order_type", "status", "program", "work_center")
    search_fields = ("order_number", "mbom__parent_part__sku", "program__code")
    autocomplete_fields = ("program", "mbom", "mps_entry", "work_center", "target_warehouse", "planner")
    inlines = [MaterialReservationInline]


@admin.register(MaterialReservation)
class MaterialReservationAdmin(admin.ModelAdmin):
    list_display = (
        "production_order",
        "part",
        "lot",
        "storage_location",
        "quantity_reserved",
        "quantity_issued",
        "status",
    )
    list_filter = ("status", "storage_location__warehouse")
    search_fields = ("production_order__order_number", "part__sku", "lot__lot_number")
    autocomplete_fields = ("production_order", "part", "lot", "storage_location")