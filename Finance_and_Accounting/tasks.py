from decimal import Decimal
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from celery import shared_task

from .cache import (
    invalidate_ap_summary_cache,
    invalidate_currencies_cache,
    invalidate_gl_summary_cache,
    invalidate_warranty_reserve_cache,
)
from .models import (
    FiscalPeriod,
    JournalEntry,
    SupplierBill,
    VendorPayment,
    WarrantyReserveAccrual,
)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def post_journal_entry_task(self, journal_entry_id: int) -> None:
    """Validate double-entry balance and fiscal period status before finalizing POSTED state."""
    with transaction.atomic():
        entry = (
            JournalEntry.objects.select_for_update()
            .select_related("fiscal_period")
            .prefetch_related("lines")
            .filter(pk=journal_entry_id)
            .first()
        )
        if not entry or entry.status == JournalEntry.Status.REVERSED:
            return

        if entry.fiscal_period.status == FiscalPeriod.Status.LOCKED:
            raise ValueError(f"Fiscal period {entry.fiscal_period.code} is locked.")

        totals = entry.lines.aggregate(
            total_debit=Sum("debit_amount"),
            total_credit=Sum("credit_amount"),
        )
        total_debit = (totals["total_debit"] or Decimal("0.00")).quantize(Decimal("0.01"))
        total_credit = (totals["total_credit"] or Decimal("0.00")).quantize(Decimal("0.01"))

        if total_debit != total_credit or total_debit <= Decimal("0.00"):
            raise ValueError(
                f"Unbalanced or zero journal entry {entry.journal_number}: Dr={total_debit}, Cr={total_credit}"
            )

        updates = {"status": JournalEntry.Status.POSTED}
        if not entry.posted_at:
            updates["posted_at"] = timezone.now()

        JournalEntry.objects.filter(pk=entry.pk).update(**updates)

    invalidate_gl_summary_cache()


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def apply_vendor_payment_to_bill_task(self, payment_id: int) -> None:
    """Recalculate paid_amount and payment status on linked SupplierBill."""
    with transaction.atomic():
        payment = (
            VendorPayment.objects.select_for_update()
            .select_related("bill")
            .filter(pk=payment_id)
            .first()
        )
        if not payment or not payment.bill_id:
            return

        bill = SupplierBill.objects.select_for_update().filter(pk=payment.bill_id).first()
        if not bill or bill.status == SupplierBill.Status.VOID:
            return

        paid_total = (
            VendorPayment.objects.filter(bill=bill).aggregate(total=Sum("amount"))["total"]
            or Decimal("0.00")
        ).quantize(Decimal("0.01"))

        new_status = bill.status
        if paid_total >= bill.total_amount:
            new_status = SupplierBill.Status.PAID
        elif paid_total > Decimal("0.00"):
            new_status = SupplierBill.Status.PARTIALLY_PAID

        SupplierBill.objects.filter(pk=bill.pk).update(
            paid_amount=paid_total,
            status=new_status,
        )

    invalidate_ap_summary_cache()
    invalidate_gl_summary_cache()


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def recalculate_vehicle_warranty_reserve_task(self, vehicle_id: int) -> None:
    """Refresh cached warranty reserve balance for a vehicle."""
    invalidate_warranty_reserve_cache(vehicle_id)


@shared_task
def refresh_finance_metadata_cache_task() -> None:
    """Refresh cached currencies, GL overview, and AP summary."""
    invalidate_currencies_cache()
    invalidate_gl_summary_cache()
    invalidate_ap_summary_cache()