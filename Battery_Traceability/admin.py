from django.contrib import admin

# Register your models here.
from django.contrib import admin
from .models import (
    BatteryAssetUnit,
    BatteryChemistrySpec,
    BatteryEventLog,
    BatteryTelemetryReading,
)


class BatteryTelemetryReadingInline(admin.TabularInline):
    model = BatteryTelemetryReading
    extra = 0
    autocomplete_fields = ("recorded_by",)


class BatteryEventLogInline(admin.TabularInline):
    model = BatteryEventLog
    extra = 0
    autocomplete_fields = ("repair_order", "linked_ncr", "actor")


@admin.register(BatteryChemistrySpec)
class BatteryChemistrySpecAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "name",
        "chemistry_type",
        "nominal_cell_voltage_v",
        "nominal_capacity_ah",
        "pack_nominal_voltage_v",
        "pack_energy_kwh",
        "program",
        "is_active",
    )
    list_filter = ("chemistry_type", "program", "is_active")
    search_fields = ("code", "name", "program__code")
    autocomplete_fields = ("program",)


@admin.register(BatteryAssetUnit)
class BatteryAssetUnitAdmin(admin.ModelAdmin):
    list_display = (
        "battery_passport_id",
        "unit_level",
        "chemistry_spec",
        "part",
        "parent_unit",
        "delivered_vehicle",
        "current_soh_pct",
        "charge_cycles_count",
        "lifecycle_state",
    )
    list_filter = ("unit_level", "lifecycle_state", "chemistry_spec", "manufacture_date")
    search_fields = (
        "battery_passport_id",
        "bms_serial_number",
        "part__sku",
        "lot__lot_number",
        "serialized_item__serial_number",
        "delivered_vehicle__vin",
    )
    autocomplete_fields = (
        "chemistry_spec",
        "part",
        "serialized_item",
        "lot",
        "cell_supplier",
        "parent_unit",
        "production_order",
        "unit_build",
        "delivered_vehicle",
    )
    inlines = [BatteryTelemetryReadingInline, BatteryEventLogInline]


@admin.register(BatteryTelemetryReading)
class BatteryTelemetryReadingAdmin(admin.ModelAdmin):
    list_display = (
        "battery_unit",
        "reading_source",
        "recorded_at",
        "pack_voltage_v",
        "state_of_health_pct",
        "state_of_charge_pct",
        "insulation_resistance_mohm",
        "passed_check",
    )
    list_filter = ("reading_source", "passed_check", "recorded_at")
    search_fields = ("battery_unit__battery_passport_id", "fault_codes")
    autocomplete_fields = ("battery_unit", "recorded_by")


@admin.register(BatteryEventLog)
class BatteryEventLogAdmin(admin.ModelAdmin):
    list_display = (
        "battery_unit",
        "event_type",
        "event_timestamp",
        "vin_reference",
        "repair_order",
        "linked_ncr",
        "actor",
    )
    list_filter = ("event_type", "event_timestamp")
    search_fields = ("battery_unit__battery_passport_id", "vin_reference", "details")
    autocomplete_fields = ("battery_unit", "repair_order", "linked_ncr", "actor")