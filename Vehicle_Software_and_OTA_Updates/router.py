"""Django Ninja router for Vehicle Software and OTA Updates protected by JWTAuth."""

from typing import Optional
from django.shortcuts import get_object_or_404
from ninja import Router
from ninja_jwt.authentication import JWTAuth

from .models import (
    ECUModule,
    FirmwareRelease,
    OTACampaign,
    VehicleOTAInstallation,
)
from .schema import (
    ECUModuleCreateSchema,
    ECUModuleOutSchema,
    FirmwareReleaseCreateSchema,
    FirmwareReleaseOutSchema,
    OTACampaignCreateSchema,
    OTACampaignOutSchema,
    OTACampaignSummaryOutSchema,
    OTAOverviewOutSchema,
    VehicleOTAInstallationCreateSchema,
    VehicleOTAInstallationOutSchema,
    VehicleOTAInstallationUpdateSchema,
)
from .service import (
    create_ecu_module_service,
    create_firmware_release_service,
    create_ota_campaign_service,
    create_vehicle_ota_installation_service,
    get_ecu_catalog_summary,
    get_ota_campaign_summary,
    get_ota_overview_summary,
    update_vehicle_ota_installation_progress_service,
)

router = Router(tags=["Vehicle Software & OTA"], auth=JWTAuth())


@router.get("/overview", response=OTAOverviewOutSchema)
def get_ota_overview(request):
    """Return cached OTA and vehicle software overview."""
    return get_ota_overview_summary()


@router.get("/catalog")
def get_ecu_firmware_catalog(request):
    """Return cached active ECUs and firmware releases."""
    return get_ecu_catalog_summary()


@router.get("/ecus", response=list[ECUModuleOutSchema])
def list_ecu_modules(request, is_active: Optional[bool] = None):
    """List ECU modules."""
    qs = ECUModule.objects.all()
    if is_active is not None:
        qs = qs.filter(is_active=is_active)
    return list(qs)


@router.post("/ecus", response={201: ECUModuleOutSchema})
def create_ecu_module(request, payload: ECUModuleCreateSchema):
    """Create an ECU module."""
    ecu = create_ecu_module_service(payload.dict())
    return 201, ecu


@router.get("/firmware-releases", response=list[FirmwareReleaseOutSchema])
def list_firmware_releases(
    request,
    ecu_module_id: Optional[int] = None,
    stage: Optional[str] = None,
):
    """List firmware releases."""
    qs = FirmwareRelease.objects.select_related("ecu_module").all()
    if ecu_module_id is not None:
        qs = qs.filter(ecu_module_id=ecu_module_id)
    if stage:
        qs = qs.filter(stage=stage)
    return list(qs)


@router.post("/firmware-releases", response={201: FirmwareReleaseOutSchema})
def create_firmware_release(request, payload: FirmwareReleaseCreateSchema):
    """Create a firmware release."""
    release = create_firmware_release_service(payload.dict(), user=request.user)
    return 201, release


@router.get("/campaigns", response=list[OTACampaignOutSchema])
def list_ota_campaigns(request, status: Optional[str] = None):
    """List OTA campaigns."""
    qs = OTACampaign.objects.select_related("program").all()
    if status:
        qs = qs.filter(status=status)
    return list(qs)


@router.post("/campaigns", response={201: OTACampaignOutSchema})
def create_ota_campaign(request, payload: OTACampaignCreateSchema):
    """Create an OTA rollout campaign."""
    campaign = create_ota_campaign_service(payload.dict(), user=request.user)
    return 201, campaign


@router.get("/campaigns/{campaign_id}/summary", response=OTACampaignSummaryOutSchema)
def get_campaign_summary(request, campaign_id: int):
    """Return cached rollout summary for a specific OTA campaign."""
    get_object_or_404(OTACampaign, pk=campaign_id)
    summary = get_ota_campaign_summary(campaign_id)
    if summary is None:
        return get_object_or_404(OTACampaign, pk=campaign_id)
    return summary


@router.get("/installations", response=list[VehicleOTAInstallationOutSchema])
def list_ota_installations(
    request,
    campaign_id: Optional[int] = None,
    vehicle_id: Optional[int] = None,
    status: Optional[str] = None,
):
    """List vehicle OTA installations."""
    qs = VehicleOTAInstallation.objects.select_related(
        "campaign", "vehicle", "firmware_release"
    ).all()
    if campaign_id is not None:
        qs = qs.filter(campaign_id=campaign_id)
    if vehicle_id is not None:
        qs = qs.filter(vehicle_id=vehicle_id)
    if status:
        qs = qs.filter(status=status)
    return list(qs)


@router.post("/installations", response={201: VehicleOTAInstallationOutSchema})
def create_ota_installation(request, payload: VehicleOTAInstallationCreateSchema):
    """Queue or create a vehicle OTA installation record."""
    installation = create_vehicle_ota_installation_service(payload.dict())
    return 201, installation


@router.patch(
    "/installations/{installation_id}/progress",
    response=VehicleOTAInstallationOutSchema,
)
def update_ota_installation_progress(
    request,
    installation_id: int,
    payload: VehicleOTAInstallationUpdateSchema,
):
    """Update OTA installation status, progress percentage, and diagnostics."""
    return update_vehicle_ota_installation_progress_service(
        installation_id=installation_id,
        status=payload.status,
        progress_pct=payload.progress_pct,
        error_code=payload.error_code,
        diagnostic_log=payload.diagnostic_log,
        completed_at=payload.completed_at,
    )