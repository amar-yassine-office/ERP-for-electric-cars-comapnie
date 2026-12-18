from typing import Optional
from django.db import transaction
from django.utils import timezone

from .cache import (
    get_active_currencies_cache,
    get_ap_summary_cache,
    get_gl_summary_cache,
    get_vehicle_warranty_reserve_cache,
    invalidate_ap_summary_cache,
    invalidate_currencies_cache,
    invalidate_gl_summary_cache,
    invalidate_warranty_reserve_cache,
)
from .models import (
    Currency,
    CustomerPaymentReceipt,
    JournalEntry,
    SupplierBill,
    VendorPayment,
    WarrantyReserveAccrual,
)
from .tasks import (
    apply_vendor_payment_to_bill_task,
    post_journal_entry_task,
    recalculate_vehicle_warranty_reserve_task,
    refresh_finance_metadata_cache_task,
)


def list_active_currencies_cached():
    return get_active_currencies_cache()


def get_gl_summary() -> dict:
    return get_gl_summary_cache()


def get_ap_summary() -> dict:
    return get_ap_summary_cache()


def get_vehicle_warranty_reserve_summary(vehicle_id: int) -> dict:
    return get_vehicle_warranty_reserve_cache(vehicle_id)


def save_currency_service(currency: Currency) -> Currency:
    currency.save()
    invalidate_currencies_cache()
    transaction.on_commit(lambda: refresh_finance_metadata_cache_task.delay())
    return currency


def post_journal_entry_service(
    entry: JournalEntry,
    posted_by=None,
) -> JournalEntry:
    with transaction.atomic():
        entry.status = JournalEntry.Status.POSTED
        if posted_by is not None:
            entry.posted_by = posted_by
        if not entry.posted_at:
            entry.posted_at = timezone.now()
        entry.save(update_fields=["status", "posted_by", "posted_at", "updated_at"])

        invalidate_gl_summary_cache()
        transaction.on_commit(
            lambda: post_journal_entry_task.delay(entry.pk)
        )
    return entry


def save_supplier_bill_service(bill: SupplierBill) -> SupplierBill:
    bill.save()
    invalidate_ap_summary_cache()
    return bill


def record_vendor_payment_service(payment: VendorPayment) -> VendorPayment:
    with transaction.atomic():
        payment.save()
        invalidate_ap_summary_cache()
        invalidate_gl_summary_cache()
        if payment.bill_id:
            transaction.on_commit(
                lambda: apply_vendor_payment_to_bill_task.delay(payment.pk)
            )
    return payment


def record_customer_receipt_service(
    receipt: CustomerPaymentReceipt,
) -> CustomerPaymentReceipt:
    receipt.save()
    invalidate_gl_summary_cache()
    return receipt


def record_warranty_reserve_service(
    reserve_entry: WarrantyReserveAccrual,
) -> WarrantyReserveAccrual:
    with transaction.atomic():
        reserve_entry.save()
        invalidate_warranty_reserve_cache(reserve_entry.vehicle_id)
        transaction.on_commit(
            lambda: recalculate_vehicle_warranty_reserve_task.delay(reserve_entry.vehicle_id)
        )
    return reserve_entry