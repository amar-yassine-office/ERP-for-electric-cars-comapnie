"""Service layer for Procurement and Suppliers."""

from typing import Optional
from django.db import transaction
from django.utils import timezone

from .cache import (
    get_po_summary_cache,
    get_procurement_overview_cache,
    get_supplier_profile_cache,
    invalidate_po_summary_cache,
    invalidate_procurement_overview_cache,
    invalidate_supplier_profile_cache,
)
from .models import (
    ApprovedSupplierPart,
    GoodsReceiptNote,
    PurchaseOrder,
    PurchaseRequisition,
    RequestForQuotation,
    SupplierComplianceProfile,
    SupplierPerformanceEvaluation,
)
from .tasks import (
    evaluate_supplier_risk_from_scorecard_task,
    refresh_procurement_cache_task,
    sync_po_receipt_status_task,
)


def get_procurement_overview_summary() -> dict:
    """Return cached procurement overview counters."""
    return get_procurement_overview_cache()


def get_po_summary(purchase_order_id: int) -> Optional[dict]:
    """Return cached PurchaseOrder summary."""
    return get_po_summary_cache(purchase_order_id)


def get_supplier_profile_summary(supplier_id: int) -> dict:
    """Return cached supplier compliance and performance profile."""
    return get_supplier_profile_cache(supplier_id)


def save_supplier_compliance_profile_service(
    profile: SupplierComplianceProfile,
) -> SupplierComplianceProfile:
    """Save supplier compliance profile and invalidate cached supplier summary."""
    profile.save()
    invalidate_supplier_profile_cache(profile.supplier.id)
    return profile


def save_approved_supplier_part_service(
    asl_item: ApprovedSupplierPart,
) -> ApprovedSupplierPart:
    """Save ASL/PPAP entry and invalidate supplier summary."""
    asl_item.save()
    invalidate_supplier_profile_cache(asl_item.supplier.id)
    return asl_item


def approve_purchase_requisition_service(
    requisition: PurchaseRequisition,
    approved_by=None,
) -> PurchaseRequisition:
    """Approve a PurchaseRequisition and refresh procurement overview cache."""
    with transaction.atomic():
        requisition.status = PurchaseRequisition.Status.APPROVED
        if approved_by is not None:
            requisition.approved_by = approved_by
        if not requisition.approved_at:
            requisition.approved_at = timezone.now()
        requisition.save(update_fields=["status", "approved_by", "approved_at", "updated_at"])

        invalidate_procurement_overview_cache()
        transaction.on_commit(lambda: refresh_procurement_cache_task.delay())
    return requisition


def save_rfq_service(rfq: RequestForQuotation) -> RequestForQuotation:
    """Save RequestForQuotation and refresh procurement overview cache."""
    rfq.save()
    invalidate_procurement_overview_cache()
    return rfq


def save_purchase_order_service(po: PurchaseOrder) -> PurchaseOrder:
    """Save PurchaseOrder and schedule PO receipt/total synchronization."""
    with transaction.atomic():
        po.save()
        invalidate_po_summary_cache(po.pk)
        invalidate_procurement_overview_cache()
        invalidate_supplier_profile_cache(po.supplier.id)
        transaction.on_commit(lambda: sync_po_receipt_status_task.delay(po.pk))
    return po


def post_goods_receipt_service(grn: GoodsReceiptNote) -> GoodsReceiptNote:
    """Mark GoodsReceiptNote as POSTED and sync linked PurchaseOrder status."""
    with transaction.atomic():
        grn.status = GoodsReceiptNote.Status.POSTED
        grn.save(update_fields=["status", "updated_at"])

        invalidate_po_summary_cache(grn.purchase_order.id)
        invalidate_procurement_overview_cache()
        transaction.on_commit(
            lambda: sync_po_receipt_status_task.delay(grn.purchase_order.id)
        )
    return grn


def record_supplier_evaluation_service(
    evaluation: SupplierPerformanceEvaluation,
) -> SupplierPerformanceEvaluation:
    """Save supplier scorecard and trigger risk-tier evaluation task."""
    with transaction.atomic():
        evaluation.save()
        invalidate_supplier_profile_cache(evaluation.supplier.id)
        transaction.on_commit(
            lambda: evaluate_supplier_risk_from_scorecard_task.delay(evaluation.pk)
        )
    return evaluation