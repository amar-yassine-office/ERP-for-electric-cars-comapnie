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


class ServiceCenter(TimeStampedModel):
    """Company-owned EV service hub, mobile service fleet, or authorized partner workshop."""

    class CenterType(models.TextChoices):
        FLAGSHIP_HUB = "HUB", "Factory Service Center"
        MOBILE_UNIT = "MOBILE", "Mobile Service Van / Unit"
        AUTHORIZED_PARTNER = "PARTNER", "Authorized Service Partner"
        BODY_SHOP = "BODY", "Certified EV Structural / HV Body Shop"

    code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=180)
    center_type = models.CharField(
        max_length=16,
        choices=CenterType.choices,
        default=CenterType.FLAGSHIP_HUB,
    )
    country = models.CharField(max_length=100, blank=True)
    city = models.CharField(max_length=100, blank=True)
    address = models.TextField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    email = models.EmailField(blank=True)
    hv_certified_bays = models.PositiveIntegerField(
        default=1,
        help_text="Number of service bays certified for High-Voltage battery/drive unit repair.",
    )
    spare_parts_warehouse = models.ForeignKey(
        "stock.Warehouse",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="service_centers",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class DeliveredVehicleRegistry(TimeStampedModel):
    """In-service EV master record linking VIN, owner, warranty terms, mileage, and firmware."""

    class LifecycleStatus(models.TextChoices):
        ACTIVE = "ACTIVE", "Active in Service"
        IN_SERVICE_BAY = "IN_REPAIR", "In Workshop / Repair"
        RECALL_PENDING = "RECALL", "Open Safety / Service Recall"
        TOTAL_LOSS = "TOTAL_LOSS", "Total Loss / Salvage"
        DECOMMISSIONED = "RETIRED", "Decommissioned"

    vin = models.CharField(max_length=64, unique=True)
    vehicle_allocation = models.OneToOneField(
        "Sales_and_CRM.VehicleAllocation",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="service_registry",
    )
    unit_build = models.OneToOneField(
        "Shop_Floor.UnitBuildRecord",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="service_registry",
    )
    program = models.ForeignKey(
        "Product_Engineering.VehicleProgram",
        on_delete=models.PROTECT,
        related_name="registered_vehicles",
    )
    owner = models.ForeignKey(
        "Sales_and_CRM.Customer",
        on_delete=models.PROTECT,
        related_name="owned_vehicles",
    )
    delivery_date = models.DateField()
    warranty_start_date = models.DateField()
    basic_warranty_end_date = models.DateField()
    basic_warranty_max_km = models.PositiveIntegerField(default=80000)
    hv_battery_warranty_end_date = models.DateField(
        help_text="Separate High-Voltage battery & drive unit warranty expiration date.",
    )
    hv_battery_warranty_max_km = models.PositiveIntegerField(default=160000)
    hv_battery_min_soh_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("70.00"),
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("100.00"))],
        help_text="Guaranteed minimum Battery State of Health (SoH %) under warranty.",
    )
    current_odometer_km = models.PositiveIntegerField(default=0)
    latest_battery_soh_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("100.00"))],
    )
    installed_firmware_version = models.CharField(max_length=64, blank=True)
    status = models.CharField(
        max_length=16,
        choices=LifecycleStatus.choices,
        default=LifecycleStatus.ACTIVE,
    )

    class Meta:
        verbose_name = "Delivered vehicle"
        verbose_name_plural = "Delivered vehicles"
        ordering = ["-delivery_date", "vin"]

    def __str__(self) -> str:
        return f"{self.vin} - {self.owner.full_name_or_company} [{self.status}]"


class ServiceTicket(TimeStampedModel):
    """Customer support case, roadside assistance call, or telematics fault alert before repair."""

    class Channel(models.TextChoices):
        MOBILE_APP = "APP", "EV Owner Mobile App"
        TELEMATICS_ALERT = "TELEMATICS", "Connected Vehicle / BMS Alert"
        CALL_CENTER = "CALL", "Roadside / Customer Support Call"
        WALK_IN = "WALK_IN", "Service Center Walk-In"

    class Priority(models.TextChoices):
        LOW = "LOW", "Low"
        NORMAL = "NORMAL", "Normal"
        HIGH = "HIGH", "High (Mobility Impaired)"
        CRITICAL_HV = "CRITICAL", "Critical / HV Isolation / Safety Immobilized"

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        TRIAGED = "TRIAGED", "Remote Diagnostics / Triaged"
        SCHEDULED = "SCHEDULED", "Service Appointment Scheduled"
        IN_REPAIR = "IN_REPAIR", "Converted to Repair Order"
        RESOLVED = "RESOLVED", "Resolved / Closed"

    ticket_number = models.CharField(max_length=40, unique=True)
    vehicle = models.ForeignKey(
        DeliveredVehicleRegistry,
        on_delete=models.CASCADE,
        related_name="service_tickets",
    )
    customer = models.ForeignKey(
        "Sales_and_CRM.Customer",
        on_delete=models.PROTECT,
        related_name="service_tickets",
    )
    preferred_service_center = models.ForeignKey(
        ServiceCenter,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="service_tickets",
    )
    channel = models.CharField(
        max_length=16,
        choices=Channel.choices,
        default=Channel.MOBILE_APP,
    )
    priority = models.CharField(
        max_length=16,
        choices=Priority.choices,
        default=Priority.NORMAL,
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.OPEN,
    )
    dtc_fault_codes = models.CharField(
        max_length=255,
        blank=True,
        help_text="Diagnostic Trouble Codes (e.g., BMS_P0AA6, INV_U0100).",
    )
    symptom_summary = models.CharField(max_length=200)
    description = models.TextField()
    appointment_datetime = models.DateTimeField(null=True, blank=True)
    assigned_advisor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_service_tickets",
    )

    class Meta:
        ordering = ["-created_at", "-ticket_number"]

    def __str__(self) -> str:
        return f"{self.ticket_number} ({self.vehicle.vin}) [{self.status}]"


class RepairOrder(TimeStampedModel):
    """Workshop Repair Order (RO) documenting diagnostics, labor, HV safety checks, and billing."""

    class RepairType(models.TextChoices):
        WARRANTY = "WARRANTY", "Warranty Repair"
        CUSTOMER_PAY = "CUSTOMER", "Customer-Pay Service / Repair"
        RECALL_CAMPAIGN = "RECALL", "Recall / Field Service Action"
        PERIODIC_MAINT = "MAINT", "Scheduled EV Inspection / Cabin / Brake Fluid"
        COLLISION_HV = "COLLISION", "Collision / HV Battery Drop Repair"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Checked In / Draft"
        DIAGNOSING = "DIAGNOSING", "Diagnostics in Progress"
        AWAITING_PARTS = "WAIT_PARTS", "Awaiting Spare Parts"
        IN_PROGRESS = "IN_PROGRESS", "Repair in Progress"
        HV_QC_CHECK = "QC_CHECK", "Post-Repair HV & Road Test Check"
        COMPLETED = "COMPLETED", "Completed & Ready for Pickup"
        CLOSED = "CLOSED", "Closed & Invoiced"

    ro_number = models.CharField(max_length=40, unique=True)
    service_center = models.ForeignKey(
        ServiceCenter,
        on_delete=models.PROTECT,
        related_name="repair_orders",
    )
    vehicle = models.ForeignKey(
        DeliveredVehicleRegistry,
        on_delete=models.PROTECT,
        related_name="repair_orders",
    )
    service_ticket = models.ForeignKey(
        ServiceTicket,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="repair_orders",
    )
    repair_type = models.CharField(
        max_length=16,
        choices=RepairType.choices,
        default=RepairType.WARRANTY,
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    odometer_in_km = models.PositiveIntegerField()
    battery_soh_in_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("100.00"))],
    )
    hv_deenergized_verified = models.BooleanField(
        default=False,
        help_text="Confirms High-Voltage service disconnect & zero-potential verification.",
    )
    labor_hours = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    labor_rate_per_hour = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    currency = models.CharField(max_length=8, default="USD")
    technician_notes = models.TextField(blank=True)
    lead_technician = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="led_repair_orders",
    )
    opened_at = models.DateTimeField(default=timezone.now)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-opened_at", "-ro_number"]

    @property
    def total_labor_cost(self) -> Decimal:
        return (self.labor_hours * self.labor_rate_per_hour).quantize(Decimal("0.01"))

    def __str__(self) -> str:
        return f"{self.ro_number} ({self.vehicle.vin}) [{self.repair_type} / {self.status}]"


class ServicePartUsage(TimeStampedModel):
    """Spare parts, lots, and serialized EV components replaced during a RepairOrder."""

    repair_order = models.ForeignKey(
        RepairOrder,
        on_delete=models.CASCADE,
        related_name="part_usages",
    )
    part = models.ForeignKey(
        "stock.Part",
        on_delete=models.PROTECT,
        related_name="after_sales_usages",
    )
    lot = models.ForeignKey(
        "stock.StockLot",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="after_sales_usages",
    )
    installed_serialized_item = models.ForeignKey(
        "stock.SerializedItem",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="after_sales_installations",
    )
    removed_serial_number = models.CharField(
        max_length=128,
        blank=True,
        help_text="Serial number of failed component removed from the EV (for core/warranty return).",
    )
    source_location = models.ForeignKey(
        "stock.StorageLocation",
        on_delete=models.PROTECT,
        related_name="after_sales_usages",
    )
    quantity_used = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        validators=[MinValueValidator(Decimal("0.0001"))],
    )
    unit_price = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        default=Decimal("0.0000"),
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    is_warranty_covered = models.BooleanField(default=True)
    stock_movement = models.OneToOneField(
        "stock.StockMovement",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="after_sales_usage",
    )

    class Meta:
        ordering = ["repair_order", "id"]

    @property
    def line_total(self) -> Decimal:
        return (self.quantity_used * self.unit_price).quantize(Decimal("0.01"))

    def __str__(self) -> str:
        return f"{self.repair_order.ro_number} | {self.part.sku} x {self.quantity_used}"


class WarrantyClaim(TimeStampedModel):
    """Internal or supplier-recoverable warranty claim generated from a RepairOrder."""

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        SUBMITTED = "SUBMITTED", "Submitted for Warranty Review"
        APPROVED = "APPROVED", "Approved"
        SUPPLIER_RECOVERY = "RECOVERY", "Submitted for Supplier Chargeback"
        REJECTED = "REJECTED", "Rejected"
        SETTLED = "SETTLED", "Settled / Closed"

    claim_number = models.CharField(max_length=40, unique=True)
    repair_order = models.OneToOneField(
        RepairOrder,
        on_delete=models.PROTECT,
        related_name="warranty_claim",
    )
    causal_part = models.ForeignKey(
        "stock.Part",
        on_delete=models.PROTECT,
        related_name="caused_warranty_claims",
    )
    responsible_supplier = models.ForeignKey(
        "stock.Supplier",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="warranty_claims",
    )
    linked_ncr = models.ForeignKey(
        "Quality_Management.NonConformanceReport",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="warranty_claims",
    )
    claimed_parts_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    claimed_labor_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    approved_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    currency = models.CharField(max_length=8, default="USD")
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    failure_analysis_notes = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_warranty_claims",
    )

    class Meta:
        ordering = ["-created_at", "-claim_number"]

    def __str__(self) -> str:
        return f"{self.claim_number} ({self.repair_order.ro_number}) [{self.status}]"


class RecallAndOTACampaign(TimeStampedModel):
    """Mandatory safety recall, service bulletin, or Over-The-Air (OTA) firmware campaign."""

    class CampaignType(models.TextChoices):
        SAFETY_RECALL = "RECALL", "Mandatory Regulatory Safety Recall"
        SERVICE_CAMPAIGN = "SERVICE", "Voluntary Customer Satisfaction / Service Bulletin"
        OTA_FIRMWARE = "OTA", "Over-The-Air (OTA) Software / BMS Update"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        ACTIVE = "ACTIVE", "Active Rollout"
        PAUSED = "PAUSED", "Paused"
        COMPLETED = "COMPLETED", "Completed"

    campaign_code = models.CharField(max_length=40, unique=True)
    title = models.CharField(max_length=200)
    campaign_type = models.CharField(
        max_length=16,
        choices=CampaignType.choices,
        default=CampaignType.OTA_FIRMWARE,
    )
    program = models.ForeignKey(
        "Product_Engineering.VehicleProgram",
        on_delete=models.PROTECT,
        related_name="campaigns",
    )
    related_eco = models.ForeignKey(
        "Product_Engineering.EngineeringChangeOrder",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="campaigns",
    )
    target_firmware_version = models.CharField(max_length=64, blank=True)
    regulatory_reference = models.CharField(
        max_length=120,
        blank=True,
        help_text="e.g., NHTSA / UNECE / Ministry recall notice number.",
    )
    launch_date = models.DateField(default=timezone.now)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    description = models.TextField()
    remedy_instructions = models.TextField(blank=True)

    class Meta:
        verbose_name = "Recall / OTA campaign"
        verbose_name_plural = "Recall & OTA campaigns"
        ordering = ["-launch_date", "campaign_code"]

    def __str__(self) -> str:
        return f"{self.campaign_code} - {self.title} [{self.campaign_type}]"


class VehicleCampaignExecution(TimeStampedModel):
    """Tracks per-VIN completion status of a Recall or OTA firmware update."""

    class ExecutionStatus(models.TextChoices):
        PENDING = "PENDING", "Pending / Notified"
        DOWNLOADING = "DOWNLOADING", "OTA Downloading / Scheduled"
        COMPLETED = "COMPLETED", "Completed / Verified"
        FAILED = "FAILED", "Failed / Requires Workshop Visit"

    campaign = models.ForeignKey(
        RecallAndOTACampaign,
        on_delete=models.CASCADE,
        related_name="vehicle_executions",
    )
    vehicle = models.ForeignKey(
        DeliveredVehicleRegistry,
        on_delete=models.CASCADE,
        related_name="campaign_executions",
    )
    repair_order = models.ForeignKey(
        RepairOrder,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="campaign_executions",
    )
    status = models.CharField(
        max_length=16,
        choices=ExecutionStatus.choices,
        default=ExecutionStatus.PENDING,
    )
    completed_at = models.DateTimeField(null=True, blank=True)
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        unique_together = ("campaign", "vehicle")
        ordering = ["campaign", "vehicle__vin"]

    def __str__(self) -> str:
        return f"{self.campaign.campaign_code} | {self.vehicle.vin} [{self.status}]"