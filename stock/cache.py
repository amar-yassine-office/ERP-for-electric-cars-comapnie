"""Redis cache helpers for Stock."""

from decimal import Decimal
from typing import Any, Optional
from django.core.cache import cache
from django.db.models import F, Sum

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

STOCK_CATALOG_KEY = "stock:catalog_metadata:v1"
STOCK_OVERVIEW_KEY = "stock:overview:v1"
PART_STOCK_KEY_PREFIX = "stock:part_summary:v1"

DEFAULT_TTL_SECONDS = 60 * 15  # 15 minutes
LONG_TTL_SECONDS = 60 * 60    # 1 hour


def _part_stock_key(part_id: int) -> str:
    return f"{PART_STOCK_KEY_PREFIX}:{part_id}"


def get_stock_catalog_cache() -> dict[str, Any]:
    """Return cached active suppliers, part categories, units of measure, and warehouses."""
    cached = cache.get(STOCK_CATALOG_KEY)
    if cached is not None:
        return cached

    suppliers = list(
        Supplier.objects.filter(is_active=True).values(
            "id", "code", "name", "lead_time_days", "is_approved"
        )
    )
    categories = list(
        PartCategory.objects.values(
            "id",
            "code",
            "name",
            "parent_id",
            "requires_serial_tracking",
            "requires_lot_tracking",
        )
    )
    units = list(
        UnitOfMeasure.objects.values("id", "code", "name", "allows_decimals")
    )
    warehouses = list(
        Warehouse.objects.filter(is_active=True).values(
            "id", "code", "name", "location", "climate_controlled"
        )
    )

    catalog = {
        "suppliers": suppliers,
        "categories": categories,
        "units": units,
        "warehouses": warehouses,
    }
    cache.set(STOCK_CATALOG_KEY, catalog, timeout=LONG_TTL_SECONDS)
    return catalog


def invalidate_stock_catalog_cache() -> None:
    """Delete cached stock metadata catalog."""
    cache.delete(STOCK_CATALOG_KEY)


def get_stock_overview_cache() -> dict[str, Any]:
    """Return cached inventory totals, lot quality counts, serialized units, and movement counts."""
    cached = cache.get(STOCK_OVERVIEW_KEY)
    if cached is not None:
        return cached

    balance_agg = StockBalance.objects.aggregate(
        total_on_hand=Sum("quantity_on_hand"),
        total_reserved=Sum("quantity_reserved"),
        total_value=Sum(F("quantity_on_hand") * F("part__unit_cost")),
    )
    lots = StockLot.objects.all()
    serials = SerializedItem.objects.all()
    movements = StockMovement.objects.all()

    overview = {
        "active_parts_count": Part.objects.filter(is_active=True).count(),
        "balances": {
            "total_on_hand": str(
                (balance_agg["total_on_hand"] or Decimal("0.0000")).quantize(Decimal("0.0001"))
            ),
            "total_reserved": str(
                (balance_agg["total_reserved"] or Decimal("0.0000")).quantize(Decimal("0.0001"))
            ),
            "estimated_stock_value": str(
                (balance_agg["total_value"] or Decimal("0.00")).quantize(Decimal("0.01"))
            ),
        },
        "lots": {
            "total": lots.count(),
            "pending_qc": lots.filter(quality_status=StockLot.QualityStatus.PENDING_QC).count(),
            "approved": lots.filter(quality_status=StockLot.QualityStatus.APPROVED).count(),
            "quarantined": lots.filter(quality_status=StockLot.QualityStatus.QUARANTINED).count(),
            "rejected": lots.filter(quality_status=StockLot.QualityStatus.REJECTED).count(),
        },
        "serialized_items": {
            "total": serials.count(),
            "in_stock": serials.filter(status=SerializedItem.Status.IN_STOCK).count(),
            "reserved": serials.filter(status=SerializedItem.Status.RESERVED).count(),
            "installed": serials.filter(status=SerializedItem.Status.INSTALLED).count(),
            "quarantined": serials.filter(status=SerializedItem.Status.QUARANTINED).count(),
        },
        "movements_count": movements.count(),
    }
    cache.set(STOCK_OVERVIEW_KEY, overview, timeout=DEFAULT_TTL_SECONDS)
    return overview


def invalidate_stock_overview_cache() -> None:
    """Delete cached stock overview."""
    cache.delete(STOCK_OVERVIEW_KEY)


def get_part_stock_summary_cache(part_id: int) -> Optional[dict[str, Any]]:
    """Return cached stock balance, availability, and reorder thresholds for a Part."""
    key = _part_stock_key(part_id)
    cached = cache.get(key)
    if cached is not None:
        return cached

    part = Part.objects.filter(pk=part_id).first()
    if not part:
        return None

    agg = StockBalance.objects.filter(part=part).aggregate(
        total_on_hand=Sum("quantity_on_hand"),
        total_reserved=Sum("quantity_reserved"),
    )
    on_hand = (agg["total_on_hand"] or Decimal("0.0000")).quantize(Decimal("0.0001"))
    reserved = (agg["total_reserved"] or Decimal("0.0000")).quantize(Decimal("0.0001"))
    available = (on_hand - reserved).quantize(Decimal("0.0001"))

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
        "is_below_min_stock": on_hand < part.min_stock_level,
        "is_below_safety_stock": on_hand < part.safety_stock_level,
    }
    cache.set(key, summary, timeout=DEFAULT_TTL_SECONDS)
    return summary


def set_part_stock_summary_cache(part_id: int, summary: dict[str, Any]) -> None:
    """Store computed Part stock summary in Redis cache."""
    cache.set(_part_stock_key(part_id), summary, timeout=DEFAULT_TTL_SECONDS)


def invalidate_part_stock_cache(part_id: int) -> None:
    """Delete cached stock summary for a Part."""
    cache.delete(_part_stock_key(part_id))