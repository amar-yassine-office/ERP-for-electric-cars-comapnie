from typing import Any, Optional
from django.core.cache import cache

from .models import (
    ChargerConnector,
    ChargerUnit,
    ChargingHubSite,
    ChargingTariffPlan,
    CustomerChargingAccount,
)

ACTIVE_TARIFFS_KEY = "charging_services:active_tariffs:v1"
HUB_SUMMARY_KEY_PREFIX = "charging_services:hub_summary:v1"
ACCOUNT_SUMMARY_KEY_PREFIX = "charging_services:account_summary:v1"

DEFAULT_TTL_SECONDS = 60 * 5    # 5 minutes for live availability/balances
LONG_TTL_SECONDS = 60 * 30    # 30 minutes for tariff plans


def _hub_summary_key(site_id: int) -> str:
    return f"{HUB_SUMMARY_KEY_PREFIX}:{site_id}"


def _account_summary_key(account_id: int) -> str:
    return f"{ACCOUNT_SUMMARY_KEY_PREFIX}:{account_id}"


def get_active_tariffs_cache() -> list[dict[str, Any]]:
    cached = cache.get(ACTIVE_TARIFFS_KEY)
    if cached is not None:
        return cached

    tariffs = list(
        ChargingTariffPlan.objects.filter(is_active=True)
        .select_related("currency")
        .values(
            "id",
            "code",
            "name",
            "billing_model",
            "currency__code",
            "price_per_kwh",
            "price_per_minute",
            "idle_fee_per_minute",
            "idle_grace_minutes",
            "tax_rate_pct",
        )
    )
    cache.set(ACTIVE_TARIFFS_KEY, tariffs, timeout=LONG_TTL_SECONDS)
    return tariffs


def invalidate_tariffs_cache() -> None:
    cache.delete(ACTIVE_TARIFFS_KEY)


def get_charging_hub_summary_cache(site_id: int) -> Optional[dict[str, Any]]:
    key = _hub_summary_key(site_id)
    cached = cache.get(key)
    if cached is not None:
        return cached

    site = ChargingHubSite.objects.filter(pk=site_id).first()
    if not site:
        return None

    chargers = ChargerUnit.objects.filter(site=site)
    connectors = ChargerConnector.objects.filter(charger__site=site)

    summary = {
        "site_id": site.pk,
        "site_code": site.site_code,
        "name": site.name,
        "status": site.status,
        "grid_connection_capacity_kw": str(site.grid_connection_capacity_kw),
        "has_solar_or_bess_storage": site.has_solar_or_bess_storage,
        "chargers_total": chargers.count(),
        "chargers_online": chargers.filter(ocpp_status=ChargerUnit.OCPPStatus.ONLINE).count(),
        "chargers_faulted": chargers.filter(ocpp_status=ChargerUnit.OCPPStatus.FAULTED).count(),
        "connectors_total": connectors.count(),
        "connectors_available": connectors.filter(status=ChargerConnector.PortStatus.AVAILABLE).count(),
        "connectors_charging": connectors.filter(status=ChargerConnector.PortStatus.CHARGING).count(),
        "connectors_faulted": connectors.filter(status=ChargerConnector.PortStatus.FAULTED).count(),
    }
    cache.set(key, summary, timeout=DEFAULT_TTL_SECONDS)
    return summary


def invalidate_charging_hub_cache(site_id: int) -> None:
    cache.delete(_hub_summary_key(site_id))


def get_charging_account_summary_cache(account_id: int) -> Optional[dict[str, Any]]:
    key = _account_summary_key(account_id)
    cached = cache.get(key)
    if cached is not None:
        return cached

    account = (
        CustomerChargingAccount.objects.select_related("customer", "vehicle", "tariff_plan")
        .filter(pk=account_id)
        .first()
    )
    if not account:
        return None

    summary = {
        "account_id": account.pk,
        "account_number": account.account_number,
        "customer_id": account.customer_id,
        "vehicle_vin": account.vehicle.vin if account.vehicle else None,
        "tariff_code": account.tariff_plan.code,
        "plug_and_charge_enabled": account.plug_and_charge_enabled,
        "free_energy_balance_kwh": str(account.free_energy_balance_kwh),
        "wallet_balance": str(account.wallet_balance),
        "status": account.status,
    }
    cache.set(key, summary, timeout=DEFAULT_TTL_SECONDS)
    return summary


def invalidate_charging_account_cache(account_id: int) -> None:
    cache.delete(_account_summary_key(account_id))