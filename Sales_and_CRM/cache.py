"""Redis cache helpers for Sales and CRM."""

from decimal import Decimal
from typing import Any, Optional
from django.core.cache import cache
from django.db.models import Sum

from .models import (
    Customer,
    CustomerInvoice,
    LeadOpportunity,
    SalesOrder,
    VehicleAllocation,
    VehicleOptionPackage,
    VehicleTrimConfiguration,
)

SALES_OVERVIEW_KEY = "sales_crm:overview:v1"
CONFIGURATOR_CATALOG_KEY = "sales_crm:configurator_catalog:v1"
SALES_ORDER_KEY_PREFIX = "sales_crm:sales_order:v1"
CUSTOMER_SUMMARY_KEY_PREFIX = "sales_crm:customer_summary:v1"

DEFAULT_TTL_SECONDS = 60 * 15  # 15 minutes
LONG_TTL_SECONDS = 60 * 60    # 1 hour


def _sales_order_key(sales_order_id: int) -> str:
    return f"{SALES_ORDER_KEY_PREFIX}:{sales_order_id}"


def _customer_summary_key(customer_id: int) -> str:
    return f"{CUSTOMER_SUMMARY_KEY_PREFIX}:{customer_id}"


def get_configurator_catalog_cache() -> dict[str, Any]:
    """Return cached orderable EV trims and active option packages."""
    cached = cache.get(CONFIGURATOR_CATALOG_KEY)
    if cached is not None:
        return cached

    trims = list(
        VehicleTrimConfiguration.objects.filter(is_available_for_order=True).values(
            "id",
            "program_id",
            "code",
            "trim_name",
            "battery_capacity_kwh",
            "drivetrain",
            "estimated_range_km",
            "base_price",
            "currency",
        )
    )
    options = list(
        VehicleOptionPackage.objects.filter(is_active=True).values(
            "id",
            "code",
            "name",
            "option_category",
            "additional_price",
            "currency",
        )
    )
    catalog = {
        "trims_count": len(trims),
        "trims": trims,
        "options_count": len(options),
        "options": options,
    }
    cache.set(CONFIGURATOR_CATALOG_KEY, catalog, timeout=LONG_TTL_SECONDS)
    return catalog


def invalidate_configurator_catalog_cache() -> None:
    """Delete cached vehicle configurator trims and options."""
    cache.delete(CONFIGURATOR_CATALOG_KEY)


def get_sales_overview_cache() -> dict[str, Any]:
    """Return cached CRM pipeline, active orders, allocations, and invoice totals."""
    cached = cache.get(SALES_OVERVIEW_KEY)
    if cached is not None:
        return cached

    opps = LeadOpportunity.objects.all()
    open_opps = opps.exclude(
        stage__in=[LeadOpportunity.Stage.WON, LeadOpportunity.Stage.LOST]
    )
    pipeline_value = (
        open_opps.aggregate(total=Sum("estimated_value"))["total"] or Decimal("0.00")
    ).quantize(Decimal("0.01"))

    orders = SalesOrder.objects.all()
    invoices = CustomerInvoice.objects.exclude(
        payment_status=CustomerInvoice.PaymentStatus.VOID
    )
    inv_agg = invoices.aggregate(
        total_invoiced=Sum("total_amount"),
        total_paid=Sum("paid_amount"),
    )

    overview = {
        "customers_active_count": Customer.objects.filter(is_active=True).count(),
        "opportunities": {
            "total": opps.count(),
            "open_count": open_opps.count(),
            "won_count": opps.filter(stage=LeadOpportunity.Stage.WON).count(),
            "open_pipeline_value": str(pipeline_value),
        },
        "sales_orders": {
            "total": orders.count(),
            "reserved": orders.filter(status=SalesOrder.Status.RESERVED).count(),
            "confirmed": orders.filter(status=SalesOrder.Status.CONFIRMED).count(),
            "in_production": orders.filter(status=SalesOrder.Status.IN_PRODUCTION).count(),
            "ready_for_delivery": orders.filter(
                status=SalesOrder.Status.READY_FOR_DELIVERY
            ).count(),
            "delivered": orders.filter(status=SalesOrder.Status.DELIVERED).count(),
        },
        "invoices": {
            "total_invoiced": str(
                (inv_agg["total_invoiced"] or Decimal("0.00")).quantize(Decimal("0.01"))
            ),
            "total_paid": str(
                (inv_agg["total_paid"] or Decimal("0.00")).quantize(Decimal("0.01"))
            ),
        },
    }
    cache.set(SALES_OVERVIEW_KEY, overview, timeout=DEFAULT_TTL_SECONDS)
    return overview


def invalidate_sales_overview_cache() -> None:
    """Delete cached sales overview."""
    cache.delete(SALES_OVERVIEW_KEY)


def get_sales_order_summary_cache(sales_order_id: int) -> Optional[dict[str, Any]]:
    """Return cached totals, VIN allocation progress, and invoice summary for a SalesOrder."""
    key = _sales_order_key(sales_order_id)
    cached = cache.get(key)
    if cached is not None:
        return cached

    order = (
        SalesOrder.objects.prefetch_related("lines__allocations", "invoices")
        .filter(pk=sales_order_id)
        .first()
    )
    if not order:
        return None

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
    cache.set(key, summary, timeout=DEFAULT_TTL_SECONDS)
    return summary


def set_sales_order_summary_cache(sales_order_id: int, summary: dict[str, Any]) -> None:
    """Store computed SalesOrder summary in Redis cache."""
    cache.set(_sales_order_key(sales_order_id), summary, timeout=DEFAULT_TTL_SECONDS)


def invalidate_sales_order_summary_cache(sales_order_id: int) -> None:
    """Delete cached SalesOrder summary."""
    cache.delete(_sales_order_key(sales_order_id))


def get_customer_summary_cache(customer_id: int) -> Optional[dict[str, Any]]:
    """Return cached customer commercial summary (orders, opportunities, unpaid balance)."""
    key = _customer_summary_key(customer_id)
    cached = cache.get(key)
    if cached is not None:
        return cached

    customer = Customer.objects.filter(pk=customer_id).first()
    if not customer:
        return None

    orders_qs = SalesOrder.objects.filter(customer=customer)
    opps_qs = LeadOpportunity.objects.filter(customer=customer)
    invoices_qs = CustomerInvoice.objects.filter(sales_order__customer=customer).exclude(
        payment_status=CustomerInvoice.PaymentStatus.VOID
    )
    inv_agg = invoices_qs.aggregate(
        total_billed=Sum("total_amount"),
        total_paid=Sum("paid_amount"),
    )
    total_billed = (inv_agg["total_billed"] or Decimal("0.00")).quantize(Decimal("0.01"))
    total_paid = (inv_agg["total_paid"] or Decimal("0.00")).quantize(Decimal("0.01"))

    summary = {
        "customer_id": customer.pk,
        "customer_code": customer.customer_code,
        "customer_type": customer.customer_type,
        "full_name_or_company": customer.full_name_or_company,
        "credit_limit": str(customer.credit_limit),
        "orders_count": orders_qs.count(),
        "open_opportunities_count": opps_qs.exclude(
            stage__in=[LeadOpportunity.Stage.WON, LeadOpportunity.Stage.LOST]
        ).count(),
        "total_billed": str(total_billed),
        "total_paid": str(total_paid),
        "balance_due": str(max(total_billed - total_paid, Decimal("0.00")).quantize(Decimal("0.01"))),
    }
    cache.set(key, summary, timeout=DEFAULT_TTL_SECONDS)
    return summary


def invalidate_customer_summary_cache(customer_id: int) -> None:
    """Delete cached customer commercial summary."""
    cache.delete(_customer_summary_key(customer_id))