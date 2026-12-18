from django.db import models

# Create your models here.
from django.conf import settings
from django.db import models
from django.utils import timezone


class TimeStampedModel(models.Model):
    """Abstract base model adding audit timestamps."""

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class ECUModule(TimeStampedModel):
    """Electronic Control Unit (ECU) / vehicle compute domain in an EV architecture."""

    class Domain(models.TextChoices):
        POWERTRAIN_BMS = "BMS_PT", "Battery Management & Powertrain"
        VEHICLE_MOTION = "MOTION", "Chassis, Steering, Braking & ADAS"
        BODY_THERMAL = "BODY_THM", "Body Control, Thermal & Charging"
        INFOTAINMENT = "IVI_COCPIT", "Infotainment, Cockpit & Telematics"
        CENTRAL_GATEWAY = "GATEWAY", "Central Compute / OTA Gateway"

    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=160)
    domain = models.CharField(
        max_length=16,
        choices=Domain.choices,
        default=Domain.POWERTRAIN_BMS,
    )
    program = models.ForeignKey(
        "Product_Engineering.VehicleProgram",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ecu_modules",
    )
    hardware_version = models.CharField(max_length=64, blank=True)
    supports_ab_rollback = models.BooleanField(
        default=True,
        help_text="True if ECU supports dual-bank A/B firmware image and automatic rollback.",
    )
    is_safety_critical = models.BooleanField(
        default=False,
        help_text="True if ISO 26262 ASIL-relevant or HV/braking/steering/ADAS module.",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "ECU module"
        verbose_name_plural = "ECU modules"
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name} [{self.domain}]"


class FirmwareRelease(TimeStampedModel):
    """Versioned software or firmware image artifact built for a specific ECUModule."""

    class ReleaseStage(models.TextChoices):
        DEV = "DEV", "Development / Bench Build"
        HIL_TEST = "HIL", "HIL / Closed-Track Validation"
        RELEASE_CANDIDATE = "RC", "Release Candidate"
        PRODUCTION = "PROD", "Production Approved"
        DEPRECATED = "DEPRECATED", "Deprecated / Superseded"

    ecu_module = models.ForeignKey(
        ECUModule,
        on_delete=models.CASCADE,
        related_name="firmware_releases",
    )
    version = models.CharField(max_length=64)
    build_number = models.CharField(max_length=64, blank=True)
    stage = models.CharField(
        max_length=16,
        choices=ReleaseStage.choices,
        default=ReleaseStage.DEV,
    )
    artifact_uri = models.CharField(
        max_length=500,
        blank=True,
        help_text="Signed binary package location or repository URI.",
    )
    sha256_checksum = models.CharField(max_length=128, blank=True)
    requires_vehicle_parked = models.BooleanField(default=True)
    min_battery_soc_pct = models.PositiveSmallIntegerField(default=30)
    estimated_install_minutes = models.PositiveIntegerField(default=15)
    release_notes = models.TextField(blank=True)
    released_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_firmware_releases",
    )

    class Meta:
        verbose_name = "Firmware release"
        verbose_name_plural = "Firmware releases"
        unique_together = ("ecu_module", "version")
        ordering = ["-created_at", "ecu_module__code"]

    def __str__(self) -> str:
        return f"{self.ecu_module.code} v{self.version} [{self.stage}]"


class OTACampaign(TimeStampedModel):
    """Over-The-Air rollout campaign bundling one or more FirmwareRelease packages."""

    class RolloutRing(models.TextChoices):
        INTERNAL_FLEET = "RING0_INT", "Ring 0: Internal / Engineering Fleet"
        CANARY = "RING1_CANARY", "Ring 1: Canary / Early Adopters"
        REGIONAL_BATCH = "RING2_BATCH", "Ring 2: Regional / Batch Rollout"
        GENERAL = "RING3_GA", "Ring 3: General Availability"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        SCHEDULED = "SCHEDULED", "Scheduled"
        ACTIVE = "ACTIVE", "Active Rollout"
        PAUSED = "PAUSED", "Paused (Safety / Failure Hold)"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    campaign_code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=180)
    program = models.ForeignKey(
        "Product_Engineering.VehicleProgram",
        on_delete=models.PROTECT,
        related_name="ota_campaigns",
    )
    rollout_ring = models.CharField(
        max_length=16,
        choices=RolloutRing.choices,
        default=RolloutRing.CANARY,
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    firmware_releases = models.ManyToManyField(
        FirmwareRelease,
        blank=True,
        related_name="ota_campaigns",
    )
    mandatory_update = models.BooleanField(default=False)
    start_at = models.DateTimeField(null=True, blank=True)
    end_at = models.DateTimeField(null=True, blank=True)
    release_summary = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_ota_campaigns",
    )

    class Meta:
        verbose_name = "OTA campaign"
        verbose_name_plural = "OTA campaigns"
        ordering = ["-created_at", "campaign_code"]

    def __str__(self) -> str:
        return f"{self.campaign_code} - {self.name} [{self.status}]"


class VehicleOTAInstallation(TimeStampedModel):
    """Per-vehicle OTA installation log tracking download, install, verification, and rollback."""

    class InstallStatus(models.TextChoices):
        QUEUED = "QUEUED", "Queued for Vehicle"
        DOWNLOADING = "DOWNLOADING", "Downloading Package"
        INSTALLING = "INSTALLING", "Installing on ECU"
        INSTALLED = "INSTALLED", "Installed & Verified"
        FAILED = "FAILED", "Installation Failed"
        ROLLED_BACK = "ROLLED_BACK", "Rolled Back to Previous Image"

    campaign = models.ForeignKey(
        OTACampaign,
        on_delete=models.CASCADE,
        related_name="installations",
    )
    vehicle = models.ForeignKey(
        "After_Sales_Service.DeliveredVehicleRegistry",
        on_delete=models.CASCADE,
        related_name="ota_installations",
    )
    firmware_release = models.ForeignKey(
        FirmwareRelease,
        on_delete=models.PROTECT,
        related_name="vehicle_installations",
    )
    previous_firmware_version = models.CharField(max_length=64, blank=True)
    status = models.CharField(
        max_length=16,
        choices=InstallStatus.choices,
        default=InstallStatus.QUEUED,
    )
    progress_pct = models.PositiveSmallIntegerField(default=0)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(default=timezone.now, null=True, blank=True)
    error_code = models.CharField(max_length=64, blank=True)
    diagnostic_log = models.TextField(blank=True)

    class Meta:
        verbose_name = "Vehicle OTA installation"
        verbose_name_plural = "Vehicle OTA installations"
        ordering = ["-created_at", "vehicle__vin"]

    def __str__(self) -> str:
        return f"{self.campaign.campaign_code} | {self.vehicle.vin} -> {self.firmware_release.version} [{self.status}]"