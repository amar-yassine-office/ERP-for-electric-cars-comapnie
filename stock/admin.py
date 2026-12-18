from django.contrib import admin

# Register your models here.
from django.contrib import admin
from .models import (
    Part,
    PartCategory,
    SerializedItem,
    StockBalance,
    StockLot,
    StockMovement,
    StorageLocation,
    Supplier,
    UnitOfMeasure,
    Warehouse,
)


class StorageLocationInline(admin.TabularInline):
    model = StorageLocation
    extra = 1


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "contact_name", "email", "lead_time_days", "is_approved", "is_active")
    list_filter = ("is_approved", "is_active")
    search_fields = ("code", "name", "email")


@admin.register(PartCategory)
class PartCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "parent", "requires_lot_tracking", "requires_serial_tracking")
    list_filter = ("requires_lot_tracking", "requires_serial_tracking")
    search_fields = ("name", "code")


@admin.register(UnitOfMeasure)
class UnitOfMeasureAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "allows_decimals")
    search_fields = ("code", "name")


@admin.register(Part)
class PartAdmin(admin.ModelAdmin):
    list_display = (
        "sku",
        "name",
        "category",
        "unit",
        "criticality",
        "is_high_voltage",
        "is_hazardous_material",
        "min_stock_level",
        "unit_cost",
        "is_active",
    )
    list_filter = ("category", "criticality", "is_high_voltage", "is_hazardous_material", "is_active")
    search_fields = ("sku", "name", "description")
    autocomplete_fields = ("category", "unit", "preferred_supplier")


@admin.register(Warehouse)
class WarehouseAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "location", "climate_controlled", "is_active")
    list_filter = ("climate_controlled", "is_active")
    search_fields = ("code", "name", "location")
    inlines = [StorageLocationInline]


@admin.register(StorageLocation)
class StorageLocationAdmin(admin.ModelAdmin):
    list_display = ("warehouse", "code", "aisle", "rack", "bin", "is_quarantine", "is_active")
    list_filter = ("warehouse", "is_quarantine", "is_active")
    search_fields = ("code", "warehouse__code", "warehouse__name")


@admin.register(StockLot)
class StockLotAdmin(admin.ModelAdmin):
    list_display = ("lot_number", "part", "supplier", "quality_status", "received_date", "expiration_date")
    list_filter = ("quality_status", "received_date")
    search_fields = ("lot_number", "part__sku", "part__name", "supplier__name")
    autocomplete_fields = ("part", "supplier")


@admin.register(SerializedItem)
class SerializedItemAdmin(admin.ModelAdmin):
    list_display = ("serial_number", "part", "lot", "location", "status", "vehicle_vin")
    list_filter = ("status", "location__warehouse")
    search_fields = ("serial_number", "part__sku", "lot__lot_number", "vehicle_vin")
    autocomplete_fields = ("part", "lot", "location")


@admin.register(StockBalance)
class StockBalanceAdmin(admin.ModelAdmin):
    list_display = ("part", "location", "lot", "quantity_on_hand", "quantity_reserved", "quantity_available")
    list_filter = ("location__warehouse", "location__is_quarantine")
    search_fields = ("part__sku", "part__name", "lot__lot_number", "location__code")
    autocomplete_fields = ("part", "location", "lot")


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = (
        "created_at",
        "movement_type",
        "part",
        "lot",
        "serialized_item",
        "source_location",
        "destination_location",
        "quantity",
        "reference_code",
        "created_by",
    )
    list_filter = ("movement_type", "created_at", "source_location__warehouse", "destination_location__warehouse")
    search_fields = ("part__sku", "part__name", "lot__lot_number", "serialized_item__serial_number", "reference_code")
    autocomplete_fields = ("part", "lot", "serialized_item", "source_location", "destination_location", "created_by")
    readonly_fields = ("created_at", "updated_at")
    # the customasation of the pages 
    

    