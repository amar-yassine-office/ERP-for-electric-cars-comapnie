from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from .models import (
    Part,
    SerializedItem,
    StockBalance,
    StockLot,
    StockMovement,
    StorageLocation,
)


def _get_or_create_balance(
    part: Part,
    location: StorageLocation,
    lot: StockLot | None,
) -> StockBalance:
    balance, _ = StockBalance.objects.select_for_update().get_or_create(
        part=part,
        location=location,
        lot=lot,
        defaults={
            "quantity_on_hand": Decimal("0.0000"),
            "quantity_reserved": Decimal("0.0000"),
        },
    )
    return balance


def _apply_outgoing(
    part: Part,
    location: StorageLocation,
    lot: StockLot | None,
    quantity: Decimal,
) -> None:
    balance = _get_or_create_balance(part, location, lot)
    available = balance.quantity_on_hand - balance.quantity_reserved
    if available < quantity:
        raise ValidationError(
            f"Insufficient available stock for {part.sku} at {location}. "
            f"Available: {available}, requested: {quantity}."
        )
    StockBalance.objects.filter(pk=balance.pk).update(
        quantity_on_hand=F("quantity_on_hand") - quantity,
        updated_at=timezone.now(),
    )


def _apply_incoming(
    part: Part,
    location: StorageLocation,
    lot: StockLot | None,
    quantity: Decimal,
) -> None:
    balance = _get_or_create_balance(part, location, lot)
    StockBalance.objects.filter(pk=balance.pk).update(
        quantity_on_hand=F("quantity_on_hand") + quantity,
        updated_at=timezone.now(),
    )


def _sync_serialized_item(
    serialized_item: SerializedItem,
    movement_type: str,
    destination_location: StorageLocation | None,
) -> None:
    if movement_type == StockMovement.MovementType.RECEIPT:
        serialized_item.status = SerializedItem.Status.IN_STOCK
        if destination_location:
            serialized_item.location = destination_location
    elif movement_type == StockMovement.MovementType.ISSUE:
        serialized_item.status = SerializedItem.Status.RESERVED
    elif movement_type == StockMovement.MovementType.TRANSFER:
        if destination_location:
            serialized_item.location = destination_location
    elif movement_type == StockMovement.MovementType.RETURN:
        serialized_item.status = SerializedItem.Status.IN_STOCK
        if destination_location:
            serialized_item.location = destination_location
    elif movement_type == StockMovement.MovementType.SCRAP:
        serialized_item.status = SerializedItem.Status.SCRAPPED

    serialized_item.save(update_fields=["status", "location", "updated_at"])


@transaction.atomic
def record_stock_movement(
    *,
    movement_type: str,
    part_id: int,
    quantity: Decimal,
    lot_id: int | None = None,
    serialized_item_id: int | None = None,
    source_location_id: int | None = None,
    destination_location_id: int | None = None,
    unit_cost: Decimal | None = None,
    reference_code: str = "",
    notes: str = "",
    user=None,
) -> StockMovement:
    if quantity <= Decimal("0.0000"):
        raise ValidationError("Movement quantity must be greater than zero.")

    part = Part.objects.select_for_update().get(pk=part_id)

    if not part.unit.allows_decimals and quantity != quantity.to_integral_value():
        raise ValidationError(
            f"Unit {part.unit.code} does not allow fractional quantities."
        )

    if part.category.requires_lot_tracking and not lot_id:
        raise ValidationError(
            f"Category '{part.category.name}' requires a lot_id."
        )

    if part.category.requires_serial_tracking and not serialized_item_id:
        raise ValidationError(
            f"Category '{part.category.name}' requires a serialized_item_id."
        )

    lot = StockLot.objects.get(pk=lot_id) if lot_id else None
    if lot and lot.part_id != part.id:
        raise ValidationError("Selected lot does not belong to the specified part.")

    serialized_item = (
        SerializedItem.objects.select_for_update().get(pk=serialized_item_id)
        if serialized_item_id
        else None
    )
    if serialized_item and serialized_item.part_id != part.id:
        raise ValidationError(
            "Selected serialized item does not belong to the specified part."
        )

    source_location = (
        StorageLocation.objects.get(pk=source_location_id)
        if source_location_id
        else None
    )
    destination_location = (
        StorageLocation.objects.get(pk=destination_location_id)
        if destination_location_id
        else None
    )

    m_type = StockMovement.MovementType(movement_type)

    if m_type in (StockMovement.MovementType.RECEIPT, StockMovement.MovementType.RETURN):
        if not destination_location:
            raise ValidationError(
                f"{m_type.label} requires a destination_location_id."
            )
        _apply_incoming(part, destination_location, lot, quantity)

    elif m_type in (StockMovement.MovementType.ISSUE, StockMovement.MovementType.SCRAP):
        if not source_location:
            raise ValidationError(
                f"{m_type.label} requires a source_location_id."
            )
        _apply_outgoing(part, source_location, lot, quantity)

    elif m_type == StockMovement.MovementType.TRANSFER:
        if not source_location or not destination_location:
            raise ValidationError(
                "Transfer requires both source_location_id and destination_location_id."
            )
        if source_location.pk == destination_location.pk:
            raise ValidationError(
                "Source and destination locations must be different."
            )
        _apply_outgoing(part, source_location, lot, quantity)
        _apply_incoming(part, destination_location, lot, quantity)

    elif m_type == StockMovement.MovementType.ADJUSTMENT:
        if destination_location and not source_location:
            _apply_incoming(part, destination_location, lot, quantity)
        elif source_location and not destination_location:
            _apply_outgoing(part, source_location, lot, quantity)
        else:
            raise ValidationError(
                "Adjustment requires either source_location_id (decrease) or destination_location_id (increase)."
            )

    if serialized_item:
        _sync_serialized_item(serialized_item, m_type, destination_location)

    effective_cost = unit_cost if unit_cost is not None else part.unit_cost

    return StockMovement.objects.create(
        movement_type=m_type,
        part=part,
        lot=lot,
        serialized_item=serialized_item,
        source_location=source_location,
        destination_location=destination_location,
        quantity=quantity,
        unit_cost=effective_cost,
        reference_code=reference_code,
        notes=notes,
        created_by=user if getattr(user, "is_authenticated", False) else None,
    )

# this import  of tasks in this service.py
"""Service layer for Stock."""

from typing import Optional
from django.db import transaction

from .cache import (
    get_part_stock_summary_cache,
    get_stock_catalog_cache,
    get_stock_overview_cache,
    invalidate_part_stock_cache,
    invalidate_stock_catalog_cache,
    invalidate_stock_overview_cache,
)
from .models import (
    Part,
    PartCategory,
    SerializedItem,
    StockBalance,
    StockLot,
    StockMovement,
    Supplier,
    UnitOfMeasure,
    Warehouse,
)
from .tasks import (
    process_stock_movement_task,
    recalculate_part_stock_summary_task,
    refresh_stock_metadata_cache_task,
    sync_lot_quarantine_from_location_task,
)


def get_stock_catalog_summary() -> dict:
    """Return cached stock metadata catalog (suppliers, categories, units, warehouses)."""
    return get_stock_catalog_cache()


def get_stock_overview_summary() -> dict:
    """Return cached stock overview."""
    return get_stock_overview_cache()


def get_part_stock_summary(part_id: int) -> Optional[dict]:
    """Return cached stock summary for a Part."""
    return get_part_stock_summary_cache(part_id)


def save_stock_metadata_service(
    instance: Supplier | PartCategory | UnitOfMeasure | Warehouse,
):
    """Save stock metadata model and refresh catalog cache."""
    instance.save()
    invalidate_stock_catalog_cache()
    invalidate_stock_overview_cache()
    transaction.on_commit(lambda: refresh_stock_metadata_cache_task.delay())
    return instance


def save_part_service(part: Part) -> Part:
    """Save a Part and recalculate its cached stock summary."""
    with transaction.atomic():
        part.save()
        invalidate_part_stock_cache(part.pk)
        invalidate_stock_overview_cache()
        transaction.on_commit(
            lambda: recalculate_part_stock_summary_task.delay(part.pk)
        )
    return part


def save_stock_lot_service(lot: StockLot) -> StockLot:
    """Save a StockLot and invalidate part and overview caches."""
    lot.save()
    invalidate_part_stock_cache(lot.part.id)
    invalidate_stock_overview_cache()
    return lot


def save_serialized_item_service(serial_item: SerializedItem) -> SerializedItem:
    """Save a SerializedItem and invalidate part and overview caches."""
    serial_item.save()
    invalidate_part_stock_cache(serial_item.part.id)
    invalidate_stock_overview_cache()
    return serial_item


def save_stock_balance_service(balance: StockBalance) -> StockBalance:
    """Save a StockBalance and schedule lot quarantine check and part summary recalculation."""
    with transaction.atomic():
        balance.save()
        invalidate_part_stock_cache(balance.part.id)
        invalidate_stock_overview_cache()
        transaction.on_commit(
            lambda: sync_lot_quarantine_from_location_task.delay(balance.pk)
        )
        transaction.on_commit(
            lambda: recalculate_part_stock_summary_task.delay(balance.part.id)
        )
    return balance


def record_stock_movement_service(movement: StockMovement) -> StockMovement:
    """Save a StockMovement and process serialized/part summary updates asynchronously."""
    with transaction.atomic():
        movement.save()
        invalidate_part_stock_cache(movement.part.id)
        invalidate_stock_overview_cache()
        transaction.on_commit(
            lambda: process_stock_movement_task.delay(movement.pk)
        )
    return movement