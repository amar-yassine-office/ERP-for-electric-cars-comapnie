from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.shortcuts import get_object_or_404
from ninja import Router
from ninja_jwt.authentication import JWTAuth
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
from .schema import (
    PartCategoryIn,
    PartCategoryOut,
    PartIn,
    PartOut,
    SerializedItemIn,
    SerializedItemOut,
    StockBalanceOut,
    StockLotIn,
    StockLotOut,
    StockMovementCreateIn,
    StockMovementOut,
    StorageLocationIn,
    StorageLocationOut,
    SupplierIn,
    SupplierOut,
    UnitOfMeasureIn,
    UnitOfMeasureOut,
    WarehouseIn,
    WarehouseOut,
)
from .service import record_stock_movement

router = Router(tags=["Stock"], auth=JWTAuth())


# --- Suppliers ---


@router.get("/suppliers", response=list[SupplierOut])
def list_suppliers(request, approved_only: bool | None = None):
    qs = Supplier.objects.filter(is_active=True)
    if approved_only is not None:
        qs = qs.filter(is_approved=approved_only)
    return qs


@router.post("/suppliers", response={201: SupplierOut})
def create_supplier(request, payload: SupplierIn):
    return 201, Supplier.objects.create(**payload.dict())


# --- Categories & Units ---


@router.get("/categories", response=list[PartCategoryOut])
def list_categories(request):
    return PartCategory.objects.all()


@router.post("/categories", response={201: PartCategoryOut})
def create_category(request, payload: PartCategoryIn):
    return 201, PartCategory.objects.create(**payload.dict())


@router.get("/units", response=list[UnitOfMeasureOut])
def list_units(request):
    return UnitOfMeasure.objects.all()


@router.post("/units", response={201: UnitOfMeasureOut})
def create_unit(request, payload: UnitOfMeasureIn):
    return 201, UnitOfMeasure.objects.create(**payload.dict())


# --- Parts ---


@router.get("/parts", response=list[PartOut])
def list_parts(
    request,
    sku: str | None = None,
    high_voltage: bool | None = None,
    hazardous: bool | None = None,
):
    qs = Part.objects.select_related("category", "unit", "preferred_supplier").filter(is_active=True)
    if sku:
        qs = qs.filter(sku__icontains=sku)
    if high_voltage is not None:
        qs = qs.filter(is_high_voltage=high_voltage)
    if hazardous is not None:
        qs = qs.filter(is_hazardous_material=hazardous)
    return qs


@router.post("/parts", response={201: PartOut})
def create_part(request, payload: PartIn):
    return 201, Part.objects.create(**payload.dict())


@router.get("/parts/{part_id}", response=PartOut)
def get_part(request, part_id: int):
    return get_object_or_404(Part, pk=part_id)


@router.patch("/parts/{part_id}", response=PartOut)
def update_part(request, part_id: int, payload: PartIn):
    part = get_object_or_404(Part, pk=part_id)
    for attr, value in payload.dict().items():
        setattr(part, attr, value)
    part.save()
    return part


# --- Warehouses & Storage Locations ---


@router.get("/warehouses", response=list[WarehouseOut])
def list_warehouses(request):
    return Warehouse.objects.filter(is_active=True)


@router.post("/warehouses", response={201: WarehouseOut})
def create_warehouse(request, payload: WarehouseIn):
    return 201, Warehouse.objects.create(**payload.dict())


@router.get("/locations", response=list[StorageLocationOut])
def list_locations(request, warehouse_id: int | None = None, quarantine: bool | None = None):
    qs = StorageLocation.objects.select_related("warehouse").filter(is_active=True)
    if warehouse_id is not None:
        qs = qs.filter(warehouse_id=warehouse_id)
    if quarantine is not None:
        qs = qs.filter(is_quarantine=quarantine)
    return qs


@router.post("/locations", response={201: StorageLocationOut})
def create_location(request, payload: StorageLocationIn):
    return 201, StorageLocation.objects.create(**payload.dict())


# --- Lots & Serialized Items ---


@router.get("/lots", response=list[StockLotOut])
def list_lots(request, part_id: int | None = None, quality_status: str | None = None):
    qs = StockLot.objects.select_related("part", "supplier").all()
    if part_id is not None:
        qs = qs.filter(part_id=part_id)
    if quality_status:
        qs = qs.filter(quality_status=quality_status)
    return qs


@router.post("/lots", response={201: StockLotOut})
def create_lot(request, payload: StockLotIn):
    data = payload.dict()
    if not data.get("received_date"):
        data.pop("received_date", None)
    return 201, StockLot.objects.create(**data)


@router.get("/serialized-items", response=list[SerializedItemOut])
def list_serialized_items(
    request,
    part_id: int | None = None,
    status: str | None = None,
    vin: str | None = None,
):
    qs = SerializedItem.objects.select_related("part", "lot", "location").all()
    if part_id is not None:
        qs = qs.filter(part_id=part_id)
    if status:
        qs = qs.filter(status=status)
    if vin:
        qs = qs.filter(vehicle_vin__icontains=vin)
    return qs


@router.post("/serialized-items", response={201: SerializedItemOut})
def create_serialized_item(request, payload: SerializedItemIn):
    return 201, SerializedItem.objects.create(**payload.dict())


# --- Balances & Movements ---


@router.get("/balances", response=list[StockBalanceOut])
def list_balances(
    request,
    part_id: int | None = None,
    warehouse_id: int | None = None,
    lot_id: int | None = None,
):
    qs = StockBalance.objects.select_related(
        "part",
        "location",
        "location__warehouse",
        "lot",
    ).all()
    if part_id is not None:
        qs = qs.filter(part_id=part_id)
    if warehouse_id is not None:
        qs = qs.filter(location__warehouse_id=warehouse_id)
    if lot_id is not None:
        qs = qs.filter(lot_id=lot_id)

    return [
        StockBalanceOut(
            id=b.id,
            part_id=b.part_id,
            part_sku=b.part.sku,
            part_name=b.part.name,
            location_id=b.location_id,
            location_code=b.location.code,
            warehouse_code=b.location.warehouse.code,
            lot_id=b.lot_id,
            lot_number=b.lot.lot_number if b.lot else None,
            quantity_on_hand=b.quantity_on_hand,
            quantity_reserved=b.quantity_reserved,
            quantity_available=b.quantity_available,
            updated_at=b.updated_at,
        )
        for b in qs
    ]


@router.get("/movements", response=list[StockMovementOut])
def list_movements(
    request,
    part_id: int | None = None,
    movement_type: str | None = None,
    reference_code: str | None = None,
):
    qs = StockMovement.objects.select_related(
        "part",
        "lot",
        "serialized_item",
        "source_location",
        "destination_location",
        "created_by",
    ).all()
    if part_id is not None:
        qs = qs.filter(part_id=part_id)
    if movement_type:
        qs = qs.filter(movement_type=movement_type)
    if reference_code:
        qs = qs.filter(reference_code__icontains=reference_code)
    return qs


@router.post("/movements", response={201: StockMovementOut, 400: dict, 404: dict})
def create_movement(request, payload: StockMovementCreateIn):
    try:
        movement = record_stock_movement(
            **payload.dict(),
            user=request.user,
        )
        return 201, movement
    except ValidationError as exc:
        return 400, {"detail": exc.messages if hasattr(exc, "messages") else str(exc)}
    except ObjectDoesNotExist as exc:
        return 404, {"detail": str(exc)}