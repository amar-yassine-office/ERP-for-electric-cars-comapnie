from datetime import date, datetime
from decimal import Decimal
from ninja import Field, ModelSchema, Schema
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


# --- Reference & Catalog Schemas ---


class SupplierIn(Schema):
    code: str
    name: str
    contact_name: str = ""
    email: str = ""
    phone: str = ""
    address: str = ""
    lead_time_days: int = 14
    is_approved: bool = True
    is_active: bool = True


class SupplierOut(ModelSchema):
    class Meta:
        model = Supplier
        fields = [
            "id",
            "code",
            "name",
            "contact_name",
            "email",
            "phone",
            "address",
            "lead_time_days",
            "is_approved",
            "is_active",
            "created_at",
            "updated_at",
        ]


class PartCategoryIn(Schema):
    name: str
    code: str
    requires_serial_tracking: bool = False
    requires_lot_tracking: bool = True
    parent_id: int | None = None


class PartCategoryOut(ModelSchema):
    parent_id: int | None = None

    class Meta:
        model = PartCategory
        fields = [
            "id",
            "name",
            "code",
            "requires_serial_tracking",
            "requires_lot_tracking",
            "parent_id",
            "created_at",
            "updated_at",
        ]


class UnitOfMeasureIn(Schema):
    code: str
    name: str
    allows_decimals: bool = False


class UnitOfMeasureOut(ModelSchema):
    class Meta:
        model = UnitOfMeasure
        fields = ["id", "code", "name", "allows_decimals"]


class PartIn(Schema):
    sku: str
    name: str
    description: str = ""
    category_id: int
    unit_id: int
    preferred_supplier_id: int | None = None
    criticality: str = Part.Criticality.MEDIUM
    is_high_voltage: bool = False
    is_hazardous_material: bool = False
    unit_cost: Decimal = Decimal("0.0000")
    min_stock_level: Decimal = Decimal("0.0000")
    safety_stock_level: Decimal = Decimal("0.0000")
    is_active: bool = True


class PartOut(ModelSchema):
    category_id: int
    unit_id: int
    preferred_supplier_id: int | None = None

    class Meta:
        model = Part
        fields = [
            "id",
            "sku",
            "name",
            "description",
            "category_id",
            "unit_id",
            "preferred_supplier_id",
            "criticality",
            "is_high_voltage",
            "is_hazardous_material",
            "unit_cost",
            "min_stock_level",
            "safety_stock_level",
            "is_active",
            "created_at",
            "updated_at",
        ]


# --- Warehouse & Location Schemas ---


class WarehouseIn(Schema):
    code: str
    name: str
    location: str = ""
    climate_controlled: bool = False
    is_active: bool = True


class WarehouseOut(ModelSchema):
    class Meta:
        model = Warehouse
        fields = [
            "id",
            "code",
            "name",
            "location",
            "climate_controlled",
            "is_active",
            "created_at",
            "updated_at",
        ]


class StorageLocationIn(Schema):
    warehouse_id: int
    code: str
    aisle: str = ""
    rack: str = ""
    bin: str = ""
    is_quarantine: bool = False
    is_active: bool = True


class StorageLocationOut(ModelSchema):
    warehouse_id: int

    class Meta:
        model = StorageLocation
        fields = [
            "id",
            "warehouse_id",
            "code",
            "aisle",
            "rack",
            "bin",
            "is_quarantine",
            "is_active",
            "created_at",
            "updated_at",
        ]


# --- Lot, Serial, Balance & Movement Schemas ---


class StockLotIn(Schema):
    part_id: int
    supplier_id: int | None = None
    lot_number: str
    manufactured_date: date | None = None
    expiration_date: date | None = None
    received_date: date | None = None
    quality_status: str = StockLot.QualityStatus.PENDING_QC
    notes: str = ""


class StockLotOut(ModelSchema):
    part_id: int
    supplier_id: int | None = None

    class Meta:
        model = StockLot
        fields = [
            "id",
            "part_id",
            "supplier_id",
            "lot_number",
            "manufactured_date",
            "expiration_date",
            "received_date",
            "quality_status",
            "notes",
            "created_at",
            "updated_at",
        ]


class SerializedItemIn(Schema):
    part_id: int
    lot_id: int | None = None
    location_id: int
    serial_number: str
    status: str = SerializedItem.Status.IN_STOCK
    vehicle_vin: str = ""
    notes: str = ""


class SerializedItemOut(ModelSchema):
    part_id: int
    lot_id: int | None = None
    location_id: int

    class Meta:
        model = SerializedItem
        fields = [
            "id",
            "part_id",
            "lot_id",
            "location_id",
            "serial_number",
            "status",
            "vehicle_vin",
            "notes",
            "created_at",
            "updated_at",
        ]


class StockBalanceOut(Schema):
    id: int
    part_id: int
    part_sku: str
    part_name: str
    location_id: int
    location_code: str
    warehouse_code: str
    lot_id: int | None = None
    lot_number: str | None = None
    quantity_on_hand: Decimal
    quantity_reserved: Decimal
    quantity_available: Decimal
    updated_at: datetime


class StockMovementCreateIn(Schema):
    movement_type: str = Field(..., description="RECEIPT, ISSUE, TRANSFER, ADJUSTMENT, RETURN, SCRAP")
    part_id: int
    lot_id: int | None = None
    serialized_item_id: int | None = None
    source_location_id: int | None = None
    destination_location_id: int | None = None
    quantity: Decimal
    unit_cost: Decimal | None = None
    reference_code: str = ""
    notes: str = ""


class StockMovementOut(ModelSchema):
    part_id: int
    lot_id: int | None = None
    serialized_item_id: int | None = None
    source_location_id: int | None = None
    destination_location_id: int | None = None
    created_by_id: int | None = None

    class Meta:
        model = StockMovement
        fields = [
            "id",
            "movement_type",
            "part_id",
            "lot_id",
            "serialized_item_id",
            "source_location_id",
            "destination_location_id",
            "quantity",
            "unit_cost",
            "reference_code",
            "notes",
            "created_by_id",
            "created_at",
            "updated_at",
        ]