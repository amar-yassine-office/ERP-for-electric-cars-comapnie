from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from celery import shared_task

from .cache import (
    invalidate_charging_account_cache,
    invalidate_charging_hub_cache,
    invalidate_tariffs_cache,
)
from .models import (
    ChargerConnector,
    ChargerUnit,
    ChargingHubSite,
    ChargingTariffPlan,
    ChargingTransaction,
    CustomerChargingAccount,
)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def settle_charging_transaction_task(self, transaction_id: int) -> None:
    """Calculate energy/idle charges, apply free kWh or wallet balance, and update statuses."""
    with transaction.atomic():
        tx = (
            ChargingTransaction.objects.select_for_update()
            .select_related("charging_account", "tariff_plan", "connector__charger__site")
            .filter(pk=transaction_id)
            .first()
        )
        if not tx:
            return

        account = CustomerChargingAccount.objects.select_for_update().get(pk=tx.charging_account_id)
        tariff = tx.tariff_plan

        if tx.energy_billed_kwh <= Decimal("0.000") and tx.meter_stop_wh > tx.meter_start_wh:
            wh_delta = Decimal(tx.meter_stop_wh - tx.meter_start_wh)
            tx.energy_billed_kwh = (wh_delta / Decimal("1000.000")).quantize(Decimal("0.001"))

        if not tx.ended_at:
            tx.ended_at = timezone.now()

        duration_minutes = Decimal("0.00")
        if tx.ended_at and tx.started_at:
            seconds = max(Decimal("0.00"), Decimal((tx.ended_at - tx.started_at).total_seconds()))
            duration_minutes = (seconds / Decimal("60.00")).quantize(Decimal("0.01"))

        idle_billable_minutes = Decimal(
            max(0, tx.idle_minutes - int(tariff.idle_grace_minutes))
        )

        if tariff.billing_model == ChargingTariffPlan.BillingModel.FREE_OWNER_PERK:
            subtotal = Decimal("0.00")
            tax = Decimal("0.00")
            total = Decimal("0.00")
            billing_status = ChargingTransaction.BillingStatus.COVERED_BY_PERK
        else:
            billable_kwh = tx.energy_billed_kwh
            if account.free_energy_balance_kwh > Decimal("0.000") and tx.energy_billed_kwh > Decimal("0.000"):
                used_free = min(account.free_energy_balance_kwh, tx.energy_billed_kwh)
                account.free_energy_balance_kwh = (
                    account.free_energy_balance_kwh - used_free
                ).quantize(Decimal("0.001"))
                billable_kwh = (tx.energy_billed_kwh - used_free).quantize(Decimal("0.001"))

            if tariff.billing_model == ChargingTariffPlan.BillingModel.PER_MIN:
                raw_subtotal = duration_minutes * tariff.price_per_minute
            elif tariff.billing_model == ChargingTariffPlan.BillingModel.HYBRID_KWH_IDLE:
                raw_subtotal = (billable_kwh * tariff.price_per_kwh) + (
                    idle_billable_minutes * tariff.idle_fee_per_minute
                )
            else:
                raw_subtotal = billable_kwh * tariff.price_per_kwh

            subtotal = raw_subtotal.quantize(Decimal("0.01"))
            tax = (subtotal * (tariff.tax_rate_pct / Decimal("100.00"))).quantize(Decimal("0.01"))
            total = (subtotal + tax).quantize(Decimal("0.01"))

            if total <= Decimal("0.00"):
                billing_status = ChargingTransaction.BillingStatus.COVERED_BY_PERK
            elif account.wallet_balance >= total:
                account.wallet_balance = (account.wallet_balance - total).quantize(Decimal("0.01"))
                billing_status = ChargingTransaction.BillingStatus.PAID
                if account.wallet_balance <= Decimal("0.00"):
                    account.status = CustomerChargingAccount.AccountStatus.LOW_BALANCE
            else:
                billing_status = ChargingTransaction.BillingStatus.FAILED_PAYMENT
                account.status = CustomerChargingAccount.AccountStatus.LOW_BALANCE

        account.save(update_fields=["free_energy_balance_kwh", "wallet_balance", "status", "updated_at"])

        tx.subtotal_amount = subtotal
        tx.tax_amount = tax
        tx.total_amount = total
        tx.billing_status = billing_status
        tx.save(
            update_fields=[
                "ended_at",
                "energy_billed_kwh",
                "subtotal_amount",
                "tax_amount",
                "total_amount",
                "billing_status",
                "updated_at",
            ]
        )

    invalidate_charging_account_cache(account.pk)
    invalidate_charging_hub_cache(tx.connector.charger.site_id)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def handle_charger_fault_alert_task(self, charger_id: int) -> None:
    """Flag site partial outage when a charger unit is faulted and notify ops."""
    with transaction.atomic():
        charger = (
            ChargerUnit.objects.select_for_update()
            .select_related("site")
            .filter(pk=charger_id)
            .first()
        )
        if not charger:
            return

        if charger.ocpp_status == ChargerUnit.OCPPStatus.FAULTED:
            site = charger.site
            if site.status == ChargingHubSite.Status.OPERATIONAL:
                ChargingHubSite.objects.filter(pk=site.pk).update(
                    status=ChargingHubSite.Status.PARTIAL_OUTAGE
                )
            # Hook OCPP / maintenance alert dispatch here

    invalidate_charging_hub_cache(charger.site_id)


@shared_task
def refresh_charging_metadata_cache_task(site_id: int | None = None) -> None:
    """Refresh cached tariffs and charging hub availability."""
    invalidate_tariffs_cache()
    if site_id:
        invalidate_charging_hub_cache(site_id)