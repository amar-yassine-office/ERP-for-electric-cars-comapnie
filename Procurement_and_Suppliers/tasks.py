"""Celery tasks for Procurement and Suppliers workflows."""

from decimal import Decimal
from django.db import transaction
from django.db.models import F, Sum
from celery import shared_task

from .cache import (
    invalidate_po_summary_cache,
    invalidate_procurement_overview_cache,
    invalidate_supplier_profile_cache,
    set_po_summary_cache,
)
from .models import (
    GoodsReceiptLine,
    GoodsReceiptNote,
    PurchaseOrder,
    PurchaseOrderLine,
    SupplierComplianceProfile,
    SupplierPerformanceEvaluation,
)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def sync_po_receipt_status_task(self, purchase_order_id: int) -> dict:
    """Update PurchaseOrderLine received quantities, PO status, and cached PO summary."""
    with transaction.atomic():
        po = (
            PurchaseOrder.objects.select_for_update()
            .prefetch_related("lines")
            .filter(pk=purchase_order_id)
            .first()
        )
        if not po:
            return {}

        po_lines = list(po.lines.all())
        total_ordered = Decimal("0.0000")
        total_received = Decimal("0.0000")
        total_net_amount = Decimal("0.00")

        for line in po_lines:
            line_received = (
                GoodsReceiptLine.objects.filter(
                    po_line=line,
                    grn__status=GoodsReceiptNote.Status.POSTED,
                ).aggregate(total=Sum("quantity_received"))["total"]
                or Decimal("0.0000")
            ).quantize(Decimal("0.0001"))

            if line.quantity_received != line_received:
                PurchaseOrderLine.objects.filter(pk=line.pk).update(
                    quantity_received=line_received
                )

            capped_received = min(line_received, line.quantity_ordered)
            total_ordered += line.quantity_ordered
            total_received += capped_received

            line_subtotal = line.quantity_ordered * line.unit_price
            line_tax = line_subtotal * (line.tax_rate_pct / Decimal("100.00"))
            total_net_amount += line_subtotal + line_tax

        new_status = po.status
        if po.status not in (PurchaseOrder.Status.CANCELLED, PurchaseOrder.Status.CLOSED):
            if total_ordered > Decimal("0.0000") and total_received >= total_ordered:
                new_status = PurchaseOrder.Status.RECEIVED
            elif total_received > Decimal("0.0000"):
                new_status = PurchaseOrder.Status.PARTIALLY_RECEIVED

        if new_status != po.status:
            PurchaseOrder.objects.filter(pk=po.pk).update(status=new_status)

    summary = {
        "purchase_order_id": po.pk,
        "po_number": po.po_number,
        "status": new_status,
        "currency": po.currency,
        "lines_count": len(po_lines),
        "total_ordered": str(total_ordered.quantize(Decimal("0.0001"))),
        "total_received": str(total_received.quantize(Decimal("0.0001"))),
        "total_with_tax": str(total_net_amount.quantize(Decimal("0.01"))),
    }
    set_po_summary_cache(po.pk, summary)
    invalidate_procurement_overview_cache()
    invalidate_supplier_profile_cache(po.supplier_id)
    return summary


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def evaluate_supplier_risk_from_scorecard_task(self, evaluation_id: int) -> None:
    """Adjust SupplierComplianceProfile risk_tier if scorecard shows severe PPM or low OTD."""
    evaluation = (
        SupplierPerformanceEvaluation.objects.select_related("supplier")
        .filter(pk=evaluation_id)
        .first()
    )
    if not evaluation:
        return

    profile = SupplierComplianceProfile.objects.filter(supplier=evaluation.supplier).first()
    if profile and profile.risk_tier != SupplierComplianceProfile.RiskTier.BLOCKED:
        new_tier = profile.risk_tier
        if evaluation.defect_ppm >= 1000 or evaluation.on_time_delivery_pct < Decimal("80.00"):
            new_tier = SupplierComplianceProfile.RiskTier.HIGH
        elif evaluation.defect_ppm >= 250 or evaluation.on_time_delivery_pct < Decimal("92.00"):
            new_tier = SupplierComplianceProfile.RiskTier.MEDIUM

        if new_tier != profile.risk_tier:
            SupplierComplianceProfile.objects.filter(pk=profile.pk).update(risk_tier=new_tier)

    invalidate_supplier_profile_cache(evaluation.supplier_id)
    invalidate_procurement_overview_cache()


@shared_task
def refresh_procurement_cache_task() -> None:
    """Refresh cached procurement overview counters."""
    invalidate_procurement_overview_cache()