"""Service layer for Sales and CRM."""

from typing import Optional
from django.db import transaction
from django.utils import timezone

from .cache import (
    get_configurator_catalog_cache,
    get_customer_summary_cache,
    get_sales_order_summary_cache,
    get_sales_overview_cache,
    invalidate_configurator_catalog_cache,
    invalidate_customer_summary_cache,
    invalidate_sales_order_summary_cache,
    invalidate_sales_overview_cache,
)
from .models import (
    Customer,
    CustomerInvoice,
    LeadOpportunity,
    SalesOrder,
    SalesOrderLine,
    VehicleAllocation,
    VehicleOptionPackage,
    VehicleTrimConfiguration,
)
from .tasks import (
    recalculate_sales_order_summary_task,
    refresh_sales_caches_task,
    sync_customer_invoice_status_task,
)


def get_configurator_catalog_summary() -> dict:
    """Return cached orderable EV trims and active option packages."""
    return get_configurator_catalog_cache()


def get_sales_overview_summary() -> dict:
    """Return cached CRM pipeline and sales overview."""
    return get_sales_overview_cache()


def get_sales_order_summary(sales_order_id: int) -> Optional[dict]:
    """Return cached SalesOrder totals and VIN allocation summary."""
    return get_sales_order_summary_cache(sales_order_id)


def get_customer_summary(customer_id: int) -> Optional[dict]:
    """Return cached customer commercial and billing summary."""
    return get_customer_summary_cache(customer_id)


def save_configurator_item_service(
    item: VehicleTrimConfiguration | VehicleOptionPackage,
):
    """Save a trim configuration or option package and invalidate configurator cache."""
    item.save()
    invalidate_configurator_catalog_cache()
    return item


def save_customer_service(customer: Customer) -> Customer:
    """Save a Customer record and invalidate customer and overview caches."""
    customer.save()
    invalidate_customer_summary_cache(customer.pk)
    invalidate_sales_overview_cache()
    return customer


def save_opportunity_service(opportunity: LeadOpportunity) -> LeadOpportunity:
    """Save a LeadOpportunity and invalidate customer and sales overview caches."""
    opportunity.save()
    invalidate_customer_summary_cache(opportunity.customer.id)
    invalidate_sales_overview_cache()
    return opportunity


def save_sales_order_service(order: SalesOrder) -> SalesOrder:
    """Save a SalesOrder and trigger summary recalculation."""
    with transaction.atomic():
        order.save()
        invalidate_sales_order_summary_cache(order.pk)
        invalidate_customer_summary_cache(order.customer.id)
        invalidate_sales_overview_cache()
        transaction.on_commit(
            lambda: recalculate_sales_order_summary_task.delay(order.pk)
        )
    return order


def upsert_sales_order_line_service(line: SalesOrderLine) -> SalesOrderLine:
    """Save a SalesOrderLine and recalculate parent SalesOrder summary."""
    with transaction.atomic():
        line.save()
        invalidate_sales_order_summary_cache(line.sales_order.id)
        transaction.on_commit(
            lambda: recalculate_sales_order_summary_task.delay(line.sales_order.id)
        )
    return line


def update_vehicle_allocation_service(
    allocation: VehicleAllocation,
    new_status: str,
    vin: str = "",
) -> VehicleAllocation:
    """Update VehicleAllocation status/VIN and recalculate SalesOrder allocation progress."""
    with transaction.atomic():
        allocation.status = new_status
        if vin:
            allocation.vin = vin
        if new_status == VehicleAllocation.AllocationStatus.ASSIGNED and not allocation.assigned_at:
            allocation.assigned_at = timezone.now()
        if new_status == VehicleAllocation.AllocationStatus.DELIVERED and not allocation.delivered_at:
            allocation.delivered_at = timezone.now()
        allocation.save()

        order_id = allocation.sales_order_line.sales_order.id
        invalidate_sales_order_summary_cache(order_id)
        transaction.on_commit(
            lambda: recalculate_sales_order_summary_task.delay(order_id)
        )
    return allocation


def save_customer_invoice_service(invoice: CustomerInvoice) -> CustomerInvoice:
    """Save a CustomerInvoice and synchronize payment/order status asynchronously."""
    with transaction.atomic():
        invoice.save()
        invalidate_sales_order_summary_cache(invoice.sales_order.id)
        invalidate_customer_summary_cache(invoice.sales_order.customer.id)
        invalidate_sales_overview_cache()
        transaction.on_commit(
            lambda: sync_customer_invoice_status_task.delay(invoice.pk)
        )
    return invoice