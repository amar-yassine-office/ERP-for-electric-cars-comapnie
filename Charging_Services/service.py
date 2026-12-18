from typing import Optional
from django.db import transaction
from django.utils import timezone

from .cache import (
    get_active_tariffs_cache,
    get_charging_account_summary_cache,
    get_charging_hub_summary_cache,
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
)
from .tasks import (
    handle_charger_fault_alert_task,
    refresh_charging_metadata_cache_task,
    settle_charging_transaction_task,
)


def list_active_tariffs_cached():
    return get_active_tariffs_cache()


def get_charging_hub_summary(site_id: int) -> Optional[dict]:
    return get_charging_hub_summary_cache(site_id)


def get_charging_account_summary(account_id: int) -> Optional[dict]:
    return get_charging_account_summary_cache(account_id)


def save_tariff_plan_service(tariff: ChargingTariffPlan) -> ChargingTariffPlan:
    tariff.save()
    invalidate_tariffs_cache()
    transaction.on_commit(lambda: refresh_charging_metadata_cache_task.delay())
    return tariff


def update_connector_status_service(
    connector: ChargerConnector,
    new_status: str,
) -> ChargerConnector:
    with transaction.atomic():
        connector.status = new_status
        connector.save(update_fields=["status", "updated_at"])
        invalidate_charging_hub_cache(connector.charger.site_id)
    return connector


def update_charger_ocpp_status_service(
    charger: ChargerUnit,
    new_status: str,
) -> ChargerUnit:
    with transaction.atomic():
        charger.ocpp_status = new_status
        charger.last_heartbeat_at = timezone.now()
        charger.save(update_fields=["ocpp_status", "last_heartbeat_at", "updated_at"])
        invalidate_charging_hub_cache(charger.site_id)

        if new_status == ChargerUnit.OCPPStatus.FAULTED:
            transaction.on_commit(
                lambda: handle_charger_fault_alert_task.delay(charger.pk)
            )
    return charger


def complete_charging_transaction_service(
    tx: ChargingTransaction,
    meter_stop_wh: int,
    idle_minutes: int = 0,
) -> ChargingTransaction:
    with transaction.atomic():
        tx.meter_stop_wh = meter_stop_wh
        tx.idle_minutes = idle_minutes
        if not tx.ended_at:
            tx.ended_at = timezone.now()
        tx.billing_status = ChargingTransaction.BillingStatus.CALCULATED
        tx.save(
            update_fields=[
                "meter_stop_wh",
                "idle_minutes",
                "ended_at",
                "billing_status",
                "updated_at",
            ]
        )

        invalidate_charging_account_cache(tx.charging_account_id)
        invalidate_charging_hub_cache(tx.connector.charger.site_id)
        transaction.on_commit(
            lambda: settle_charging_transaction_task.delay(tx.pk)
        )
    return tx

# THIS FOR THE API'S
