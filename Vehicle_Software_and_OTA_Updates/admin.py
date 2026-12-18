from django.contrib import admin

# Register your models here.
from django.contrib import admin
from .models import (
    ECUModule,
    FirmwareRelease,
    OTACampaign,
    VehicleOTAInstallation,
)


class FirmwareReleaseInline(admin.TabularInline):
    model = FirmwareRelease
    extra = 0
    autocomplete_fields = ("approved_by",)


class VehicleOTAInstallationInline(admin.TabularInline):
    model = VehicleOTAInstallation
    extra = 0
    autocomplete_fields = ("vehicle", "firmware_release")


@admin.register(ECUModule)
class ECUModuleAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "name",
        "domain",
        "program",
        "hardware_version",
        "supports_ab_rollback",
        "is_safety_critical",
        "is_active",
    )
    list_filter = ("domain", "supports_ab_rollback", "is_safety_critical", "is_active", "program")
    search_fields = ("code", "name", "hardware_version", "program__code")
    autocomplete_fields = ("program",)
    inlines = [FirmwareReleaseInline]


@admin.register(FirmwareRelease)
class FirmwareReleaseAdmin(admin.ModelAdmin):
    list_display = (
        "ecu_module",
        "version",
        "build_number",
        "stage",
        "requires_vehicle_parked",
        "min_battery_soc_pct",
        "estimated_install_minutes",
        "released_at",
    )
    list_filter = ("stage", "requires_vehicle_parked", "ecu_module__domain")
    search_fields = ("ecu_module__code", "ecu_module__name", "version", "build_number", "sha256_checksum")
    autocomplete_fields = ("ecu_module", "approved_by")


@admin.register(OTACampaign)
class OTACampaignAdmin(admin.ModelAdmin):
    list_display = (
        "campaign_code",
        "name",
        "program",
        "rollout_ring",
        "status",
        "mandatory_update",
        "start_at",
        "end_at",
    )
    list_filter = ("rollout_ring", "status", "mandatory_update", "program")
    search_fields = ("campaign_code", "name", "program__code", "release_summary")
    autocomplete_fields = ("program", "created_by")
    filter_horizontal = ("firmware_releases",)
    inlines = [VehicleOTAInstallationInline]


@admin.register(VehicleOTAInstallation)
class VehicleOTAInstallationAdmin(admin.ModelAdmin):
    list_display = (
        "campaign",
        "vehicle",
        "firmware_release",
        "previous_firmware_version",
        "status",
        "progress_pct",
        "error_code",
        "completed_at",
    )
    list_filter = ("status", "campaign__rollout_ring")
    search_fields = (
        "campaign__campaign_code",
        "vehicle__vin",
        "firmware_release__version",
        "firmware_release__ecu_module__code",
        "error_code",
    )
    autocomplete_fields = ("campaign", "vehicle", "firmware_release")