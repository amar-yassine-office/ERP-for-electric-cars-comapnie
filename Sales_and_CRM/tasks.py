"""Celery tasks for Sales and CRM (SalesOrder totals, VIN allocations, invoices, pipeline)."""

from decimal import Decimal
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from celery import shared_task

from .cache import (
    invalidate_customer_summary_cache,
    invalidate_sales_order_summary_cache,
    invalidate_sales_overview_cache,
    set_sales_order_summary_cache,
)
from .models import (
    CustomerInvoice,
    SalesOrder,
    VehicleAllocation,
)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def recalculate_sales_order_summary_task(self, sales_order_id: int) -> dict:
    """Recalculate line totals, allocation progress, and invoice payment status for a SalesOrder."""
    with transaction.atomic():
        order = (
            SalesOrder.objects.select_for_update()
            .select_related("customer")
            .prefetch_related("lines__allocations", "invoices")
            .filter(pk=sales_order_id)
            .first()
        )
        if not order:
            return {}

        lines = list(order.lines.all())
        total_vehicles = sum(line.quantity for line in lines)
        subtotal_amount = sum(
            (line.line_subtotal for line in lines),
            Decimal("0.00"),
        ).quantize(Decimal("0.01"))

        allocations = [
            alloc
            for line in lines
            for alloc in line.allocations.all()
            if alloc.status != VehicleAllocation.AllocationStatus.RELEASED
        ]
        assigned_vins_count = sum(
            1
            for alloc in allocations
            if alloc.vin.strip()
            or alloc.status
            in (
                VehicleAllocation.AllocationStatus.ASSIGNED,
                VehicleAllocation.AllocationStatus.IN_TRANSIT,
                VehicleAllocation.AllocationStatus.DELIVERED,
            )
        )
        delivered_count = sum(
            1
            for alloc in allocations
            if alloc.status == VehicleAllocation.AllocationStatus.DELIVERED
        )

        active_invoices = [
            inv for inv in order.invoices.all() if inv.payment_status != CustomerInvoice.PaymentStatus.VOID
        ]
        invoiced_total = sum(
            (inv.total_amount for inv in active_invoices),
            Decimal("0.00"),
        ).quantize(Decimal("0.01"))
        paid_total = sum(
            (inv.paid_amount for inv in active_invoices),
            Decimal("0.00"),
        ).quantize(Decimal("0.01"))

        if (
            total_vehicles > 0
            and delivered_count >= total_vehicles
            and order.status not in (SalesOrder.Status.DELIVERED, SalesOrder.Status.CANCELLED)
        ):
            SalesOrder.objects.filter(pk=order.pk).update(status=SalesOrder.Status.DELIVERED)
            order.status = SalesOrder.Status.DELIVERED

    summary = {
        "sales_order_id": order.pk,
        "order_number": order.order_number,
        "order_type": order.order_type,
        "status": order.status,
        "currency": order.currency,
        "lines_count": len(lines),
        "total_vehicles": total_vehicles,
        "assigned_vins_count": assigned_vins_count,
        "delivered_count": delivered_count,
        "subtotal_amount": str(subtotal_amount),
        "invoiced_total": str(invoiced_total),
        "paid_total": str(paid_total),
    }
    set_sales_order_summary_cache(order.pk, summary)
    invalidate_customer_summary_cache(order.customer.id)
    invalidate_sales_overview_cache()
    return summary


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def sync_customer_invoice_status_task(self, invoice_id: int) -> None:
    """Align CustomerInvoice payment_status with paid_amount vs total_amount."""
    with transaction.atomic():
        invoice = (
            CustomerInvoice.objects.select_for_update()
            .select_related("sales_order")
            .filter(pk=invoice_id)
            .first()
        )
        if not invoice or invoice.payment_status in (
            CustomerInvoice.PaymentStatus.VOID,
            CustomerInvoice.PaymentStatus.REFUNDED,
        ):
            return

        new_status = invoice.payment_status
        if invoice.paid_amount >= invoice.total_amount and invoice.total_amount > Decimal("0.00"):
            new_status = CustomerInvoice.PaymentStatus.PAID
        elif invoice.paid_amount > Decimal("0.00"):
            new_status = CustomerInvoice.PaymentStatus.PARTIALLY_PAID
        else:
            new_status = CustomerInvoice.PaymentStatus.UNPAID

        if new_status != invoice.payment_status:
            CustomerInvoice.objects.filter(pk=invoice.pk).update(payment_status=new_status)

        order = invoice.sales_order
        if (
            invoice.invoice_type == CustomerInvoice.InvoiceType.DEPOSIT
            and new_status == CustomerInvoice.PaymentStatus.PAID
            and order.status == SalesOrder.Status.DRAFT
        ):
            SalesOrder.objects.filter(pk=order.pk).update(status=SalesOrder.Status.RESERVED)

    invalidate_sales_order_summary_cache(invoice.sales_order.id)
    invalidate_customer_summary_cache(invoice.sales_order.customer.id)
    invalidate_sales_overview_cache()


@shared_task
def refresh_sales_caches_task() -> None:
    """Refresh cached sales overview and vehicle configurator catalog."""
    invalidate_sales_overview_cache()