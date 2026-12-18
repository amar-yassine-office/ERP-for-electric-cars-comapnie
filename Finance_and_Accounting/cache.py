from decimal import Decimal
from typing import Any, Optional
from django.core.cache import cache

from .models import (
    CostCenter,
    Currency,
    FiscalPeriod,
    JournalEntry,
    SupplierBill,
    WarrantyReserveAccrual,
)

ACTIVE_CURRENCIES_KEY = "finance_accounting:active_currencies:v1"
GL_SUMMARY_KEY = "finance_accounting:gl_summary:v1"
AP_SUMMARY_KEY = "finance_accounting:ap_summary:v1"
WARRANTY_RESERVE_KEY_PREFIX = "finance_accounting:warranty_reserve:v1"

DEFAULT_TTL_SECONDS = 60 * 15  # 15 minutes
LONG_TTL_SECONDS = 60 * 60    # 1 hour


def _warranty_reserve_key(vehicle_id: int) -> str:
    return f"{WARRANTY_RESERVE_KEY_PREFIX}:{vehicle_id}"


def get_active_currencies_cache() -> list[dict[str, Any]]:
    cached = cache.get(ACTIVE_CURRENCIES_KEY)
    if cached is not None:
        return cached

    currencies = list(
        Currency.objects.filter(is_active=True).values(
            "id",
            "code",
            "name",
            "symbol",
            "exchange_rate_to_base",
            "is_base_currency",
        )
    )
    cache.set(ACTIVE_CURRENCIES_KEY, currencies, timeout=LONG_TTL_SECONDS)
    return currencies


def invalidate_currencies_cache() -> None:
    cache.delete(ACTIVE_CURRENCIES_KEY)


def get_gl_summary_cache() -> dict[str, Any]:
    cached = cache.get(GL_SUMMARY_KEY)
    if cached is not None:
        return cached

    entries = JournalEntry.objects.all()
    open_periods = list(
        FiscalPeriod.objects.filter(status=FiscalPeriod.Status.OPEN).values(
            "id", "code", "name", "fiscal_year", "start_date", "end_date"
        )
    )
    total_cost_center_budget = (
        CostCenter.objects.filter(is_active=True).aggregate(total=Sum("annual_budget"))["total"]
        or Decimal("0.00")
    ).quantize(Decimal("0.01"))

    summary = {
        "journal_entries": {
            "total": entries.count(),
            "draft": entries.filter(status=JournalEntry.Status.DRAFT).count(),
            "posted": entries.filter(status=JournalEntry.Status.POSTED).count(),
            "reversed": entries.filter(status=JournalEntry.Status.REVERSED).count(),
        },
        "open_fiscal_periods": open_periods,
        "total_active_cost_center_budget": str(total_cost_center_budget),
    }
    cache.set(GL_SUMMARY_KEY, summary, timeout=DEFAULT_TTL_SECONDS)
    return summary


def invalidate_gl_summary_cache() -> None:
    cache.delete(GL_SUMMARY_KEY)


def get_ap_summary_cache() -> dict[str, Any]:
    cached = cache.get(AP_SUMMARY_KEY)
    if cached is not None:
        return cached

    bills = SupplierBill.objects.exclude(status=SupplierBill.Status.VOID)
    agg = bills.aggregate(
        total_billed=Sum("total_amount"),
        total_paid=Sum("paid_amount"),
    )
    total_billed = (agg["total_billed"] or Decimal("0.00")).quantize(Decimal("0.01"))
    total_paid = (agg["total_paid"] or Decimal("0.00")).quantize(Decimal("0.01"))
    balance_due = max(total_billed - total_paid, Decimal("0.00")).quantize(Decimal("0.01"))

    summary = {
        "bills_count": bills.count(),
        "approved_count": bills.filter(status=SupplierBill.Status.APPROVED).count(),
        "partially_paid_count": bills.filter(status=SupplierBill.Status.PARTIALLY_PAID).count(),
        "paid_count": bills.filter(status=SupplierBill.Status.PAID).count(),
        "total_billed_amount": str(total_billed),
        "total_paid_amount": str(total_paid),
        "total_balance_due": str(balance_due),
    }
    cache.set(AP_SUMMARY_KEY, summary, timeout=DEFAULT_TTL_SECONDS)
    return summary


def invalidate_ap_summary_cache() -> None:
    cache.delete(AP_SUMMARY_KEY)


def get_vehicle_warranty_reserve_cache(vehicle_id: int) -> dict[str, Any]:
    key = _warranty_reserve_key(vehicle_id)
    cached = cache.get(key)
    if cached is not None:
        return cached

    agg = WarrantyReserveAccrual.objects.filter(vehicle_id=vehicle_id).aggregate(
        total_accrual=Sum("accrual_amount"),
        total_utilized=Sum("utilized_amount"),
    )
    accrual = (agg["total_accrual"] or Decimal("0.00")).quantize(Decimal("0.01"))
    utilized = (agg["total_utilized"] or Decimal("0.00")).quantize(Decimal("0.01"))
    remaining = max(accrual - utilized, Decimal("0.00")).quantize(Decimal("0.01"))

    summary = {
        "vehicle_id": vehicle_id,
        "accrual_amount": str(accrual),
        "utilized_amount": str(utilized),
        "remaining_reserve": str(remaining),
    }
    cache.set(key, summary, timeout=DEFAULT_TTL_SECONDS)
    return summary


def invalidate_warranty_reserve_cache(vehicle_id: int) -> None:
    cache.delete(_warranty_reserve_key(vehicle_id))