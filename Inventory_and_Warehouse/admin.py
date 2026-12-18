from django.contrib import admin

# Register your models here.
from django.contrib import admin
from .models import (
    CycleCountEntry,
    CycleCountPlan,
    EnvironmentalReading,
    QuarantineOrder,
    StorageZone,
    WarehouseTask,
    WarehouseTaskLine,
)


class EnvironmentalReadingInline(admin.TabularInline):
    model = EnvironmentalReading
    extra = 0
    autocomplete_fields = ("recorded_by",)


class WarehouseTaskLineInline(admin.TabularInline):
    model = WarehouseTaskLine
    extra = 1
    autocomplete_fields = ("part", "lot", "serialized_item", "source_location", "destination_location", "stock_movement")


class CycleCountEntryInline(admin.TabularInline):
    model = CycleCountEntry
    extra = 1
    autocomplete_fields = ("part", "location", "lot", "adjustment_movement", "counted_by")


@admin.register(StorageZone)
class StorageZoneAdmin(admin.ModelAdmin):
    list_display = (
        "warehouse",
        "code",
        "name",
        "zone_type",
        "requires_temperature_monitoring",
        "min_temp_c",
        "max_temp_c",
        "is_active",
    )
    list_filter = ("zone_type", "requires_temperature_monitoring", "is_active", "warehouse")
    search_fields = ("code", "name", "warehouse__code", "warehouse__name")
    autocomplete_fields = ("warehouse",)
    inlines = [EnvironmentalReadingInline]


@admin.register(EnvironmentalReading)
class EnvironmentalReadingAdmin(admin.ModelAdmin):
    list_display = ("zone", "recorded_at", "temperature_c", "humidity_pct", "is_out_of_range", "recorded_by")
    list_filter = ("is_out_of_range", "recorded_at")
    search_fields = ("zone__code", "zone__name", "zone__warehouse__code", "notes")
    autocomplete_fields = ("zone", "recorded_by")


@admin.register(WarehouseTask)
class WarehouseTaskAdmin(admin.ModelAdmin):
    list_display = (
        "task_number",
        "task_type",
        "warehouse",
        "source_zone",
        "destination_zone",
        "priority",
        "status",
        "assigned_to",
        "completed_at",
    )
    list_filter = ("task_type", "status", "warehouse")
    search_fields = ("task_number", "production_order__order_number", "goods_receipt__grn_number")
    autocomplete_fields = (
        "warehouse",
        "source_zone",
        "destination_zone",
        "production_order",
        "goods_receipt",
        "assigned_to",
    )
    inlines = [WarehouseTaskLineInline]


@admin.register(WarehouseTaskLine)
class WarehouseTaskLineAdmin(admin.ModelAdmin):
    list_display = (
        "task",
        "part",
        "lot",
        "serialized_item",
        "source_location",
        "destination_location",
        "quantity_requested",
        "quantity_completed",
        "is_completed",
    )
    list_filter = ("is_completed",)
    search_fields = ("task__task_number", "part__sku", "part__name", "lot__lot_number", "serialized_item__serial_number")
    autocomplete_fields = (
        "task",
        "part",
        "lot",
        "serialized_item",
        "source_location",
        "destination_location",
        "stock_movement",
    )


@admin.register(CycleCountPlan)
class CycleCountPlanAdmin(admin.ModelAdmin):
    list_display = ("count_code", "warehouse", "zone", "count_type", "scheduled_date", "status", "created_by")
    list_filter = ("count_type", "status", "warehouse", "scheduled_date")
    search_fields = ("count_code", "warehouse__code", "zone__code")
    autocomplete_fields = ("warehouse", "zone", "created_by")
    inlines = [CycleCountEntryInline]


@admin.register(CycleCountEntry)
class CycleCountEntryAdmin(admin.ModelAdmin):
    list_display = (
        "plan",
        "part",
        "location",
        "lot",
        "system_quantity",
        "counted_quantity",
        "recount_quantity",
        "variance_quantity",
        "is_reconciled",
    )
    list_filter = ("is_reconciled", "plan__warehouse")
    search_fields = ("plan__count_code", "part__sku", "part__name", "location__code", "lot__lot_number")
    autocomplete_fields = ("plan", "part", "location", "lot", "adjustment_movement", "counted_by")


@admin.register(QuarantineOrder)
class QuarantineOrderAdmin(admin.ModelAdmin):
    list_display = (
        "quarantine_number",
        "part",
        "lot",
        "serialized_item",
        "quarantine_location",
        "quantity",
        "reason",
        "disposition",
        "status",
    )
    list_filter = ("reason", "disposition", "status", "quarantine_location__warehouse")
    search_fields = ("quarantine_number", "part__sku", "part__name", "lot__lot_number", "serialized_item__serial_number")
    autocomplete_fields = (
        "part",
        "lot",
        "serialized_item",
        "quarantine_location",
        "disposition_movement",
        "opened_by",
        "resolved_by",
    )