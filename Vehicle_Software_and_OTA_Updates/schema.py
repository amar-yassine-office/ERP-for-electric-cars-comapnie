"""Pydantic / Django Ninja schemas for Vehicle Software and OTA Updates."""

from datetime import datetime
from typing import Optional
from ninja import Schema


class ECUModuleCreateSchema(Schema):
    code: str
    name: str
    domain: str = "BMS_PT"
    program_id: Optional[int] = None
    hardware_version: str = ""
    supports_ab_rollback: bool = True
    is_safety_critical: bool = False
    is_active: bool = True


class ECUModuleOutSchema(Schema):
    id: int
    code: str
    name: str
    domain: str
    program_id: Optional[int] = None
    hardware_version: str
    supports_ab_rollback: bool
    is_safety_critical: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime


class FirmwareReleaseCreateSchema(Schema):
    ecu_module_id: int
    version: str
    build_number: str = ""
    stage: str = "DEV"
    artifact_uri: str = ""
    sha256_checksum: str = ""
    requires_vehicle_parked: bool = True
    min_battery_soc_pct: int = 30
    estimated_install_minutes: int = 15
    release_notes: str = ""


class FirmwareReleaseOutSchema(Schema):
    id: int
    ecu_module_id: int
    version: str
    build_number: str
    stage: str
    artifact_uri: str
    sha256_checksum: str
    requires_vehicle_parked: bool
    min_battery_soc_pct: int
    estimated_install_minutes: int
    release_notes: str
    released_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class OTACampaignCreateSchema(Schema):
    campaign_code: str
    name: str
    program_id: int
    rollout_ring: str = "RING1_CANARY"
    status: str = "DRAFT"
    firmware_release_ids: list[int] = []
    mandatory_update: bool = False
    start_at: Optional[datetime] = None
    end_at: Optional[datetime] = None
    release_summary: str = ""


class OTACampaignOutSchema(Schema):
    id: int
    campaign_code: str
    name: str
    program_id: int
    rollout_ring: str
    status: str
    mandatory_update: bool
    start_at: Optional[datetime] = None
    end_at: Optional[datetime] = None
    release_summary: str
    created_at: datetime
    updated_at: datetime


class VehicleOTAInstallationCreateSchema(Schema):
    campaign_id: int
    vehicle_id: int
    firmware_release_id: int
    previous_firmware_version: str = ""
    status: str = "QUEUED"
    progress_pct: int = 0
    error_code: str = ""
    diagnostic_log: str = ""


class VehicleOTAInstallationUpdateSchema(Schema):
    status: str
    progress_pct: int
    error_code: str = ""
    diagnostic_log: str = ""
    completed_at: Optional[datetime] = None


class VehicleOTAInstallationOutSchema(Schema):
    id: int
    campaign_id: int
    vehicle_id: int
    firmware_release_id: int
    previous_firmware_version: str
    status: str
    progress_pct: int
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_code: str
    diagnostic_log: str
    created_at: datetime
    updated_at: datetime


class OTAOverviewOutSchema(Schema):
    ecus: dict
    firmware_releases: dict
    campaigns: dict
    installations: dict


class OTACampaignSummaryOutSchema(Schema):
    campaign_id: int
    campaign_code: str
    rollout_ring: str
    status: str
    mandatory_update: bool
    total_installations: int
    queued_count: int
    in_progress_count: int
    installed_count: int
    failed_count: int
    rolled_back_count: int
    failure_and_rollback_rate_pct: float