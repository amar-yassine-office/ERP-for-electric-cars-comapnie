"""Redis cache helpers for Procurement and Suppliers."""

from decimal import Decimal
from typing import Any, Optional
from django.core.cache import cache
from django.db.models import Sum

from .models import (
    ApprovedSupplierPart,
    GoodsReceiptNote,
    PurchaseOrder,
    PurchaseOrderLine,
    PurchaseRequisition,
    RequestForQuotation,
    SupplierComplianceProfile,
    SupplierPerformanceEvaluation,
)

PROCUREMENT_OVERVIEW_KEY = "procurement:overview:v1"
PO_SUMMARY_KEY_PREFIX = "procurement:po_summary:v1"
SUPPLIER_PROFILE_KEY_PREFIX = "procurement:supplier_profile:v1"

DEFAULT_TTL_SECONDS = 60 * 15  # 15 minutes


def _po_summary_key(purchase_order_id: int) -> str:
    return f"{PO_SUMMARY_KEY_PREFIX}:{purchase_order_id}"


def _supplier_profile_key(supplier_id: int) -> str:
    return f"{SUPPLIER_PROFILE_KEY_PREFIX}:{supplier_id}"


def get_procurement_overview_cache() -> dict[str, Any]:
    """Return cached high-level counts across PRs, RFQs, POs, and GRNs."""
    cached = cache.get(PROCUREMENT_OVERVIEW_KEY)
    if cached is not None:
        return cached

    prs = PurchaseRequisition.objects.all()
    rfqs = RequestForQuotation.objects.all()
    pos = PurchaseOrder.objects.all()
    grns = GoodsReceiptNote.objects.all()

    overview = {
        "requisitions": {
            "total": prs.count(),
            "submitted": prs.filter(status=PurchaseRequisition.Status.SUBMITTED).count(),
            "approved": prs.filter(status=PurchaseRequisition.Status.APPROVED).count(),
        },
        "rfqs": {
            "total": rfqs.count(),
            "open": rfqs.filter(
                status__in=[
                    RequestForQuotation.Status.SENT,
                    RequestForQuotation.Status.EVALUATING,
                ]
            ).count(),
        },
        "purchase_orders": {
            "total": pos.count(),
            "pending_approval": pos.filter(status=PurchaseOrder.Status.PENDING_APPROVAL).count(),
            "issued": pos.filter(status=PurchaseOrder.Status.ISSUED).count(),
            "partially_received": pos.filter(status=PurchaseOrder.Status.PARTIALLY_RECEIVED).count(),
            "received": pos.filter(status=PurchaseOrder.Status.RECEIVED).count(),
        },
        "goods_receipts": {
            "total": grns.count(),
            "qc_pending": grns.filter(status=GoodsReceiptNote.Status.INSPECTION_PENDING).count(),
            "posted": grns.filter(status=GoodsReceiptNote.Status.POSTED).count(),
        },
    }
    cache.set(PROCUREMENT_OVERVIEW_KEY, overview, timeout=DEFAULT_TTL_SECONDS)
    return overview


def invalidate_procurement_overview_cache() -> None:
    """Delete cached procurement overview."""
    cache.delete(PROCUREMENT_OVERVIEW_KEY)


def get_po_summary_cache(purchase_order_id: int) -> Optional[dict[str, Any]]:
    """Return cached ordered/received/financial totals for a PurchaseOrder."""
    key = _po_summary_key(purchase_order_id)
    cached = cache.get(key)
    if cached is not None:
        return cached

    po = PurchaseOrder.objects.prefetch_related("lines").filter(pk=purchase_order_id).first()
    if not po:
        return None

    lines = list(po.lines.all())
    total_ordered = sum((line.quantity_ordered for line in lines), Decimal("0.0000"))
    total_received = sum((line.quantity_received for line in lines), Decimal("0.0000"))
    total_with_tax = sum(
        (
            (line.quantity_ordered * line.unit_price)
            + ((line.quantity_ordered * line.unit_price) * (line.tax_rate_pct / Decimal("100.00")))
            for line in lines
        ),
        Decimal("0.00"),
    )

    summary = {
        "purchase_order_id": po.pk,
        "po_number": po.po_number,
        "status": po.status,
        "currency": po.currency,
        "lines_count": len(lines),
        "total_ordered": str(total_ordered.quantize(Decimal("0.0001"))),
        "total_received": str(total_received.quantize(Decimal("0.0001"))),
        "total_with_tax": str(total_with_tax.quantize(Decimal("0.01"))),
    }
    cache.set(key, summary, timeout=DEFAULT_TTL_SECONDS)
    return summary


def set_po_summary_cache(purchase_order_id: int, summary: dict[str, Any]) -> None:
    """Store computed PO summary in Redis cache."""
    cache.set(_po_summary_key(purchase_order_id), summary, timeout=DEFAULT_TTL_SECONDS)


def invalidate_po_summary_cache(purchase_order_id: int) -> None:
    """Delete cached PO summary."""
    cache.delete(_po_summary_key(purchase_order_id))


def get_supplier_profile_cache(supplier_id: int) -> dict[str, Any]:
    """Return cached compliance profile, ASL/PPAP count, and latest scorecard for a supplier."""
    key = _supplier_profile_key(supplier_id)
    cached = cache.get(key)
    if cached is not None:
        return cached

    profile = SupplierComplianceProfile.objects.filter(supplier_id=supplier_id).first()
    approved_parts_count = ApprovedSupplierPart.objects.filter(
        supplier_id=supplier_id,
        is_active=True,
    ).count()
    full_ppap_count = ApprovedSupplierPart.objects.filter(
        supplier_id=supplier_id,
        is_active=True,
        ppap_status=ApprovedSupplierPart.PPAPStatus.FULL_APPROVED,
    ).count()
    latest_eval = (
        SupplierPerformanceEvaluation.objects.filter(supplier_id=supplier_id)
        .order_by("-period_end", "-id")
        .first()
    )

    data = {
        "supplier_id": supplier_id,
        "risk_tier": profile.risk_tier if profile else None,
        "iatf_16949_certified": profile.iatf_16949_certified if profile else False,
        "iso_9001_certified": profile.iso_9001_certified if profile else False,
        "iso_14001_certified": profile.iso_14001_certified if profile else False,
        "approved_parts_count": approved_parts_count,
        "full_ppap_count": full_ppap_count,
        "latest_scorecard": (
            {
                "id": latest_eval.pk,
                "period_start": latest_eval.period_start.isoformat(),
                "period_end": latest_eval.period_end.isoformat(),
                "on_time_delivery_pct": str(latest_eval.on_time_delivery_pct),
                "defect_ppm": latest_eval.defect_ppm,
                "quality_score": str(latest_eval.quality_score),
                "commercial_score": str(latest_eval.commercial_score),
            }
            if latest_eval
            else None
        ),
    }
    cache.set(key, data, timeout=DEFAULT_TTL_SECONDS)
    return data


def invalidate_supplier_profile_cache(supplier_id: int) -> None:
    """Delete cached supplier compliance and performance summary."""
    cache.delete(_supplier_profile_key(supplier_id))