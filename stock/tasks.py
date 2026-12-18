"""Celery tasks for Stock ledger, balances, low-stock alerts, and serialized/lot tracking."""

from decimal import Decimal
from django.db import transaction
from django.db.models import Sum
from celery import shared_task

from .cache import (
    invalidate_part_stock_cache,
    invalidate_stock_catalog_cache,
    invalidate_stock_overview_cache,
    set_part_stock_summary_cache,
)
from .models import (
    Part,
    SerializedItem,
    StockBalance,
    StockLot,
    StockMovement,
)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def recalculate_part_stock_summary_task(self, part_id: int) -> dict:
    """Aggregate on-hand, reserved, available, and low-stock status for a Part."""
    part = Part.objects.filter(pk=part_id).first()
    if not part:
        return {}

    agg = StockBalance.objects.filter(part=part).aggregate(
        total_on_hand=Sum("quantity_on_hand"),
        total_reserved=Sum("quantity_reserved"),
    )
    on_hand = (agg["total_on_hand"] or Decimal("0.0000")).quantize(Decimal("0.0001"))
    reserved = (agg["total_reserved"] or Decimal("0.0000")).quantize(Decimal("0.0001"))
    available = (on_hand - reserved).quantize(Decimal("0.0001"))
    is_below_min = on_hand < part.min_stock_level
    is_below_safety = on_hand < part.safety_stock_level

    summary = {
        "part_id": part.pk,
        "sku": part.sku,
        "name": part.name,
        "unit_cost": str(part.unit_cost),
        "quantity_on_hand": str(on_hand),
        "quantity_reserved": str(reserved),
        "quantity_available": str(available),
        "min_stock_level": str(part.min_stock_level),
        "safety_stock_level": str(part.safety_stock_level),
        "is_below_min_stock": is_below_min,
        "is_below_safety_stock": is_below_safety,
    }
    set_part_stock_summary_cache(part.pk, summary)

    if is_below_min or is_below_safety:
        # Hook reorder / MRP shortage notification here
        pass

    invalidate_stock_overview_cache()
    return summary


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def process_stock_movement_task(self, movement_id: int) -> None:
    """Sync SerializedItem location/status and refresh Part stock summary after a StockMovement."""
    with transaction.atomic():
        movement = (
            StockMovement.objects.select_for_update()
            .select_related("part", "serialized_item", "source_location", "destination_location")
            .filter(pk=movement_id)
            .first()
        )
        if not movement:
            return

        if movement.serialized_item_id:
            serial_updates = {}
            if movement.destination_location_id:
                serial_updates["location_id"] = movement.destination_location_id

            if movement.movement_type == StockMovement.MovementType.RECEIPT:
                serial_updates["status"] = SerializedItem.Status.IN_STOCK
            elif movement.movement_type == StockMovement.MovementType.ISSUE:
                serial_updates["status"] = SerializedItem.Status.INSTALLED
                if movement.reference_code:
                    serial_updates["vehicle_vin"] = movement.reference_code[:32]
            elif movement.movement_type == StockMovement.MovementType.SCRAP:
                serial_updates["status"] = SerializedItem.Status.SCRAPPED
            elif movement.movement_type == StockMovement.MovementType.RETURN:
                serial_updates["status"] = SerializedItem.Status.IN_STOCK

            if serial_updates:
                SerializedItem.objects.filter(pk=movement.serialized_item_id).update(
                    **serial_updates
                )

        part_id = movement.part_id

    invalidate_part_stock_cache(part_id)
    invalidate_stock_overview_cache()
    recalculate_part_stock_summary_task.delay(part_id)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def sync_lot_quarantine_from_location_task(self, balance_id: int) -> None:
    """Flag lot as QUARANTINED if stored in a quarantine StorageLocation."""
    with transaction.atomic():
        balance = (
            StockBalance.objects.select_for_update()
            .select_related("part", "location", "lot")
            .filter(pk=balance_id)
            .first()
        )
        if not balance:
            return

        if (
            balance.location.is_quarantine
            and balance.quantity_on_hand > Decimal("0.0000")
            and balance.lot_id
            and balance.lot.quality_status == StockLot.QualityStatus.APPROVED
        ):
            StockLot.objects.filter(pk=balance.lot_id).update(
                quality_status=StockLot.QualityStatus.QUARANTINED
            )

        part_id = balance.part_id

    invalidate_part_stock_cache(part_id)
    invalidate_stock_overview_cache()


@shared_task
def refresh_stock_metadata_cache_task() -> None:
    """Refresh cached stock catalog and overview summaries."""
    invalidate_stock_catalog_cache()
    invalidate_stock_overview_cache()