from django.db import models

# Create your models here.
from decimal import Decimal
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class TimeStampedModel(models.Model):
    """Abstract base model adding audit timestamps."""

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class ChargingHubSite(TimeStampedModel):
    """Physical EV charging station site (Supercharger hub, dealership charger, or fleet depot)."""

    class SiteType(models.TextChoices):
        PUBLIC_SUPERCHARGER = "SUPERCHARGER", "Public Ultra-Fast Charging Hub"
        DESTINATION = "DESTINATION", "Destination / Partner Charger"
        SERVICE_DEALER = "DEALER_HUB", "Service Center / Showroom Hub"
        FLEET_DEPOT = "FLEET_DEPOT", "Private Corporate Fleet Depot"
        FACTORY_TEST = "FACTORY", "Factory / Engineering Charging Bay"

    class Status(models.TextChoices):
        PLANNED = "PLANNED", "Planned / Under Construction"
        OPERATIONAL = "OPERATIONAL", "Operational"
        PARTIAL_OUTAGE = "PARTIAL", "Partial Outage / Maintenance"
        OFFLINE = "OFFLINE", "Offline / Closed"

    site_code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=180)
    site_type = models.CharField(
        max_length=16,
        choices=SiteType.choices,
        default=SiteType.PUBLIC_SUPERCHARGER,
    )
    country = models.CharField(max_length=100)
    city = models.CharField(max_length=100)
    address = models.TextField()
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    grid_connection_capacity_kw = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("500.00"),
        validators=[MinValueValidator(Decimal("1.00"))],
    )
    has_solar_or_bess_storage = models.BooleanField(
        default=False,
        help_text="True if site uses on-site solar or second-life BESS peak shaving.",
    )
    cost_center = models.ForeignKey(
        "Finance_and_Accounting.CostCenter",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="charging_hub_sites",
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.OPERATIONAL,
    )
    is_24_7 = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Charging hub site"
        verbose_name_plural = "Charging hub sites"
        ordering = ["site_code"]

    def __str__(self) -> str:
        return f"{self.site_code} - {self.name} ({self.city})"


class ChargerUnit(TimeStampedModel):
    """Individual EVSE charging pile / dispenser at a ChargingHubSite managed via OCPP."""

    class PowerArchitecture(models.TextChoices):
        AC_WALLBOX = "AC_22KW", "AC Charger (up to 22 kW)"
        DC_FAST_400V = "DC_400V", "DC Fast Charger (50 - 150 kW)"
        DC_HPC_800V = "DC_800V", "800V High-Power Dispenser (250 - 480 kW)"
        V2G_BI_DC = "V2G_DC", "Bidirectional V2G DC Dispenser"

    class OCPPStatus(models.TextChoices):
        ONLINE = "ONLINE", "Online / Heartbeat OK"
        OFFLINE = "OFFLINE", "Offline / Disconnected"
        MAINTENANCE = "MAINT", "Locked for Maintenance"
        FAULTED = "FAULTED", "Hardware / Isolation Fault"

    charger_code = models.CharField(max_length=40, unique=True)
    ocpp_charge_point_id = models.CharField(
        max_length=80,
        unique=True,
        help_text="OCPP 1.6J / 2.0.1 ChargePointIdentity.",
    )
    site = models.ForeignKey(
        ChargingHubSite,
        on_delete=models.CASCADE,
        related_name="chargers",
    )
    plant_asset = models.OneToOneField(
        "Maintenance.PlantAsset",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="charger_unit",
    )
    manufacturer = models.CharField(max_length=120, blank=True)
    model_number = models.CharField(max_length=120, blank=True)
    serial_number = models.CharField(max_length=120, unique=True)
    power_architecture = models.CharField(
        max_length=16,
        choices=PowerArchitecture.choices,
        default=PowerArchitecture.DC_HPC_800V,
    )
    max_power_kw = models.DecimalField(
        max_digits=7,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("1.00"))],
    )
    supports_plug_and_charge = models.BooleanField(
        default=True,
        help_text="True if ISO 15118 Plug & Charge certificate authentication is supported.",
    )
    firmware_version = models.CharField(max_length=64, blank=True)
    ocpp_status = models.CharField(
        max_length=16,
        choices=OCPPStatus.choices,
        default=OCPPStatus.ONLINE,
    )
    last_heartbeat_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Charger unit (EVSE)"
        verbose_name_plural = "Charger units (EVSE)"
        ordering = ["site__site_code", "charger_code"]

    def __str__(self) -> str:
        return f"{self.charger_code} ({self.site.site_code}) - {self.max_power_kw} kW [{self.ocpp_status}]"


class ChargerConnector(TimeStampedModel):
    """Physical charging nozzle / port on a ChargerUnit (CCS2, NACS, Type 2, GB/T, CHAdeMO)."""

    class ConnectorStandard(models.TextChoices):
        CCS2 = "CCS2", "CCS Combo 2 (IEC 62196)"
        CCS1 = "CCS1", "CCS Combo 1"
        NACS = "NACS", "NACS (SAE J3400)"
        TYPE_2 = "TYPE2", "Type 2 AC (Mennekes)"
        GBT_DC = "GBT_DC", "GB/T DC Fast"
        CHADEMO = "CHADEMO", "CHAdeMO"

    class PortStatus(models.TextChoices):
        AVAILABLE = "AVAILABLE", "Available"
        PREPARING = "PREPARING", "Cable Connected / Preparing"
        CHARGING = "CHARGING", "Charging Active"
        FINISHING = "FINISHING", "Finishing / Cable Locked"
        RESERVED = "RESERVED", "Reserved"
        FAULTED = "FAULTED", "Faulted / Out of Service"

    charger = models.ForeignKey(
        ChargerUnit,
        on_delete=models.CASCADE,
        related_name="connectors",
    )
    connector_number = models.PositiveSmallIntegerField(default=1)
    connector_standard = models.CharField(
        max_length=16,
        choices=ConnectorStandard.choices,
        default=ConnectorStandard.CCS2,
    )
    max_output_kw = models.DecimalField(
        max_digits=7,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("1.00"))],
    )
    max_current_amp = models.PositiveIntegerField(default=500)
    status = models.CharField(
        max_length=16,
        choices=PortStatus.choices,
        default=PortStatus.AVAILABLE,
    )

    class Meta:
        unique_together = ("charger", "connector_number")
        ordering = ["charger__charger_code", "connector_number"]

    def __str__(self) -> str:
        return f"{self.charger.charger_code} #Port-{self.connector_number} ({self.connector_standard}) [{self.status}]"


class ChargingTariffPlan(TimeStampedModel):
    """Pricing rule or subscription package for public, owner-perk, or fleet charging."""

    class BillingModel(models.TextChoices):
        PER_KWH = "PER_KWH", "Energy Based (Per kWh)"
        PER_MINUTE = "PER_MIN", "Time Based (Per Minute)"
        HYBRID_KWH_IDLE = "HYBRID", "Per kWh + Idle Overstay Fee"
        FREE_OWNER_PERK = "FREE_PERK", "Free EV Owner Charging Credit / Perk"

    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=160)
    billing_model = models.CharField(
        max_length=16,
        choices=BillingModel.choices,
        default=BillingModel.PER_KWH,
    )
    currency = models.ForeignKey(
        "Finance_and_Accounting.Currency",
        on_delete=models.PROTECT,
        related_name="charging_tariffs",
    )
    price_per_kwh = models.DecimalField(
        max_digits=8,
        decimal_places=4,
        default=Decimal("0.0000"),
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    price_per_minute = models.DecimalField(
        max_digits=8,
        decimal_places=4,
        default=Decimal("0.0000"),
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    idle_fee_per_minute = models.DecimalField(
        max_digits=8,
        decimal_places=4,
        default=Decimal("0.0000"),
        validators=[MinValueValidator(Decimal("0.0000"))],
        help_text="Penalty fee per minute after charging completes and grace period expires.",
    )
    idle_grace_minutes = models.PositiveSmallIntegerField(default=10)
    tax_rate_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("100.00"))],
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Charging tariff plan"
        verbose_name_plural = "Charging tariff plans"
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name} ({self.price_per_kwh} {self.currency.code}/kWh)"


class CustomerChargingAccount(TimeStampedModel):
    """EV driver or fleet charging wallet, RFID card, Plug & Charge VIN link, and free kWh quota."""

    class AccountStatus(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        LOW_BALANCE = "LOW_BAL", "Low Balance / Top-Up Needed"
        SUSPENDED = "SUSPENDED", "Suspended / Unpaid Balance"
        CLOSED = "CLOSED", "Closed"

    account_number = models.CharField(max_length=40, unique=True)
    customer = models.ForeignKey(
        "Sales_and_CRM.Customer",
        on_delete=models.PROTECT,
        related_name="charging_accounts",
    )
    vehicle = models.OneToOneField(
        "After_Sales_Service.DeliveredVehicleRegistry",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="charging_account",
    )
    tariff_plan = models.ForeignKey(
        ChargingTariffPlan,
        on_delete=models.PROTECT,
        related_name="customer_accounts",
    )
    rfid_card_uid = models.CharField(max_length=64, blank=True)
    plug_and_charge_enabled = models.BooleanField(default=True)
    free_energy_balance_kwh = models.DecimalField(
        max_digits=10,
        decimal_places=3,
        default=Decimal("0.000"),
        validators=[MinValueValidator(Decimal("0.000"))],
        help_text="Promotional or vehicle-purchase complimentary fast-charging kWh balance.",
    )
    wallet_balance = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    status = models.CharField(
        max_length=16,
        choices=AccountStatus.choices,
        default=AccountStatus.ACTIVE,
    )

    class Meta:
        verbose_name = "Customer charging account"
        verbose_name_plural = "Customer charging accounts"
        ordering = ["account_number"]

    def __str__(self) -> str:
        return f"{self.account_number} - {self.customer.full_name_or_company} [{self.status}]"


class ChargingTransaction(TimeStampedModel):
    """Commercial OCPP charging transaction linking connector, account, telemetry session, and billing."""

    class AuthMethod(models.TextChoices):
        PLUG_AND_CHARGE = "PNC", "ISO 15118 Plug & Charge (VIN)"
        MOBILE_APP = "APP", "Mobile App Remote Start"
        RFID_CARD = "RFID", "RFID Charging Card"
        FLEET_AUTO = "FLEET", "Fleet Depot Auto-Auth"

    class BillingStatus(models.TextChoices):
        IN_PROGRESS = "IN_PROGRESS", "Session Active"
        CALCULATED = "CALCULATED", "Calculated / Ready to Bill"
        COVERED_BY_PERK = "FREE_PERK", "Covered by Free kWh Quota"
        PAID = "PAID", "Paid / Settled"
        FAILED_PAYMENT = "FAILED", "Payment Failed / Disputed"

    transaction_number = models.CharField(max_length=40, unique=True)
    ocpp_transaction_id = models.CharField(max_length=80, blank=True)
    connector = models.ForeignKey(
        ChargerConnector,
        on_delete=models.PROTECT,
        related_name="transactions",
    )
    charging_account = models.ForeignKey(
        CustomerChargingAccount,
        on_delete=models.PROTECT,
        related_name="transactions",
    )
    vehicle = models.ForeignKey(
        "After_Sales_Service.DeliveredVehicleRegistry",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="network_charging_transactions",
    )
    telemetry_session = models.OneToOneField(
        "Connected_Vehicle_Data.ChargingSessionRecord",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="commercial_transaction",
    )
    tariff_plan = models.ForeignKey(
        ChargingTariffPlan,
        on_delete=models.PROTECT,
        related_name="transactions",
    )
    auth_method = models.CharField(
        max_length=16,
        choices=AuthMethod.choices,
        default=AuthMethod.PLUG_AND_CHARGE,
    )
    started_at = models.DateTimeField(default=timezone.now)
    ended_at = models.DateTimeField(null=True, blank=True)
    meter_start_wh = models.PositiveBigIntegerField(default=0)
    meter_stop_wh = models.PositiveBigIntegerField(default=0)
    energy_billed_kwh = models.DecimalField(
        max_digits=10,
        decimal_places=3,
        default=Decimal("0.000"),
        validators=[MinValueValidator(Decimal("0.000"))],
    )
    idle_minutes = models.PositiveIntegerField(default=0)
    subtotal_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    tax_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    journal_entry = models.OneToOneField(
        "Finance_and_Accounting.JournalEntry",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="charging_transaction",
    )
    billing_status = models.CharField(
        max_length=16,
        choices=BillingStatus.choices,
        default=BillingStatus.IN_PROGRESS,
    )

    class Meta:
        verbose_name = "Charging transaction"
        verbose_name_plural = "Charging transactions"
        ordering = ["-started_at", "-transaction_number"]

    def __str__(self) -> str:
        return f"{self.transaction_number} | {self.energy_billed_kwh} kWh ({self.total_amount}) [{self.billing_status}]"