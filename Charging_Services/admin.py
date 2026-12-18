from django.contrib import admin

# Register your models here.
from django.contrib import admin
from .models import (
    ChargerConnector,
    ChargerUnit,
    ChargingHubSite,
    ChargingTariffPlan,
    ChargingTransaction,
    CustomerChargingAccount,
)


class ChargerUnitInline(admin.TabularInline):
    model = ChargerUnit
    extra = 0
    autocomplete_fields = ("plant_asset",)


class ChargerConnectorInline(admin.TabularInline):
    model = ChargerConnector
    extra = 1


@admin.register(ChargingHubSite)
class ChargingHubSiteAdmin(admin.ModelAdmin):
    list_display = (
        "site_code",
        "name",
        "site_type",
        "country",
        "city",
        "grid_connection_capacity_kw",
        "has_solar_or_bess_storage",
        "status",
    )
    list_filter = ("site_type", "status", "country", "has_solar_or_bess_storage")
    search_fields = ("site_code", "name", "city", "country", "address")
    autocomplete_fields = ("cost_center",)
    inlines = [ChargerUnitInline]


@admin.register(ChargerUnit)
class ChargerUnitAdmin(admin.ModelAdmin):
    list_display = (
        "charger_code",
        "ocpp_charge_point_id",
        "site",
        "power_architecture",
        "max_power_kw",
        "supports_plug_and_charge",
        "ocpp_status",
        "last_heartbeat_at",
    )
    list_filter = ("power_architecture", "ocpp_status", "supports_plug_and_charge", "site")
    search_fields = ("charger_code", "ocpp_charge_point_id", "serial_number", "site__site_code", "site__name")
    autocomplete_fields = ("site", "plant_asset")
    inlines = [ChargerConnectorInline]


@admin.register(ChargerConnector)
class ChargerConnectorAdmin(admin.ModelAdmin):
    list_display = (
        "charger",
        "connector_number",
        "connector_standard",
        "max_output_kw",
        "max_current_amp",
        "status",
    )
    list_filter = ("connector_standard", "status", "charger__site")
    search_fields = ("charger__charger_code", "charger__ocpp_charge_point_id")
    autocomplete_fields = ("charger",)


@admin.register(ChargingTariffPlan)
class ChargingTariffPlanAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "name",
        "billing_model",
        "currency",
        "price_per_kwh",
        "price_per_minute",
        "idle_fee_per_minute",
        "tax_rate_pct",
        "is_active",
    )
    list_filter = ("billing_model", "currency", "is_active")
    search_fields = ("code", "name")
    autocomplete_fields = ("currency",)


@admin.register(CustomerChargingAccount)
class CustomerChargingAccountAdmin(admin.ModelAdmin):
    list_display = (
        "account_number",
        "customer",
        "vehicle",
        "tariff_plan",
        "plug_and_charge_enabled",
        "free_energy_balance_kwh",
        "wallet_balance",
        "status",
    )
    list_filter = ("status", "plug_and_charge_enabled", "tariff_plan")
    search_fields = (
        "account_number",
        "customer__full_name_or_company",
        "customer__customer_code",
        "vehicle__vin",
        "rfid_card_uid",
    )
    autocomplete_fields = ("customer", "vehicle", "tariff_plan")


@admin.register(ChargingTransaction)
class ChargingTransactionAdmin(admin.ModelAdmin):
    list_display = (
        "transaction_number",
        "connector",
        "charging_account",
        "vehicle",
        "auth_method",
        "started_at",
        "energy_billed_kwh",
        "total_amount",
        "billing_status",
    )
    list_filter = ("auth_method", "billing_status", "started_at")
    search_fields = (
        "transaction_number",
        "ocpp_transaction_id",
        "charging_account__account_number",
        "vehicle__vin",
        "connector__charger__charger_code",
    )
    autocomplete_fields = (
        "connector",
        "charging_account",
        "vehicle",
        "telemetry_session",
        "tariff_plan",
        "journal_entry",
    )