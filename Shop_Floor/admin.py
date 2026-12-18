from django.contrib import admin

# Register your models here.
from django.contrib import admin
from .models import (
    DowntimeEvent,
    MaterialConsumption,
    OperationExecution,
    ProcessParameterLog,
    Shift,
    UnitBuildRecord,
)


class ProcessParameterLogInline(admin.TabularInline):
    model = ProcessParameterLog
    extra = 0
    autocomplete_fields = ("unit_build", "recorded_by")


class MaterialConsumptionInline(admin.TabularInline):
    model = MaterialConsumption
    extra = 0
    autocomplete_fields = ("unit_build", "part", "lot", "serialized_item", "source_location", "consumed_by")


@admin.register(Shift)
class ShiftAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "start_time", "end_time", "is_active")
    list_filter = ("is_active",)
    search_fields = ("code", "name")


@admin.register(OperationExecution)
class OperationExecutionAdmin(admin.ModelAdmin):
    list_display = (
        "production_order",
        "routing_operation",
        "shift",
        "status",
        "good_quantity",
        "scrap_quantity",
        "actual_run_minutes",
        "operator",
        "started_at",
    )
    list_filter = ("status", "shift", "routing_operation__work_center")
    search_fields = ("production_order__order_number", "routing_operation__name", "operator__username")
    autocomplete_fields = ("production_order", "routing_operation", "shift", "operator")
    inlines = [ProcessParameterLogInline, MaterialConsumptionInline]


@admin.register(UnitBuildRecord)
class UnitBuildRecordAdmin(admin.ModelAdmin):
    list_display = (
        "serial_or_vin",
        "production_order",
        "current_operation",
        "status",
        "started_at",
        "completed_at",
    )
    list_filter = ("status", "production_order__program")
    search_fields = ("serial_or_vin", "production_order__order_number")
    autocomplete_fields = ("production_order", "current_operation")


@admin.register(MaterialConsumption)
class MaterialConsumptionAdmin(admin.ModelAdmin):
    list_display = (
        "production_order",
        "part",
        "lot",
        "serialized_item",
        "source_location",
        "quantity_consumed",
        "is_scrap",
        "unit_build",
        "created_at",
    )
    list_filter = ("is_scrap", "source_location__warehouse", "created_at")
    search_fields = (
        "production_order__order_number",
        "part__sku",
        "part__name",
        "lot__lot_number",
        "serialized_item__serial_number",
        "unit_build__serial_or_vin",
    )
    autocomplete_fields = (
        "production_order",
        "operation_execution",
        "unit_build",
        "part",
        "lot",
        "serialized_item",
        "source_location",
        "stock_movement",
        "consumed_by",
    )


@admin.register(ProcessParameterLog)
class ProcessParameterLogAdmin(admin.ModelAdmin):
    list_display = (
        "parameter_name",
        "measured_value",
        "unit_label",
        "lower_limit",
        "upper_limit",
        "is_within_spec",
        "operation_execution",
        "unit_build",
        "created_at",
    )
    list_filter = ("is_within_spec", "created_at")
    search_fields = ("parameter_name", "unit_build__serial_or_vin", "operation_execution__production_order__order_number")
    autocomplete_fields = ("operation_execution", "unit_build", "recorded_by")


@admin.register(DowntimeEvent)
class DowntimeEventAdmin(admin.ModelAdmin):
    list_display = (
        "work_center",
        "category",
        "reason_code",
        "duration_minutes",
        "is_resolved",
        "production_order",
        "shift",
        "started_at",
    )
    list_filter = ("category", "is_resolved", "shift", "work_center")
    search_fields = ("work_center__code", "reason_code", "description", "production_order__order_number")
    autocomplete_fields = ("work_center", "production_order", "operation_execution", "shift", "reported_by")