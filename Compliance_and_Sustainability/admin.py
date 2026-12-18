from django.contrib import admin

# Register your models here.
from django.contrib import admin
from .models import (
    CarbonFootprintRecord,
    ComplianceAudit,
    CriticalMaterialDeclaration,
    EHSIncidentReport,
    RegulatoryCertification,
)


@admin.register(RegulatoryCertification)
class RegulatoryCertificationAdmin(admin.ModelAdmin):
    list_display = (
        "certificate_code",
        "standard_reference",
        "title",
        "domain",
        "jurisdiction_region",
        "program",
        "battery_spec",
        "issue_date",
        "expiry_date",
        "status",
    )
    list_filter = ("domain", "status", "jurisdiction_region", "expiry_date")
    search_fields = ("certificate_code", "standard_reference", "title", "issuing_authority")
    autocomplete_fields = ("program", "battery_spec", "compliance_owner")


@admin.register(CarbonFootprintRecord)
class CarbonFootprintRecordAdmin(admin.ModelAdmin):
    list_display = (
        "record_code",
        "emission_scope",
        "reporting_period_start",
        "reporting_period_end",
        "program",
        "battery_spec",
        "total_co2e_tonnes",
        "carbon_offset_tonnes",
        "net_co2e_tonnes",
        "renewable_energy_share_pct",
        "is_third_party_verified",
    )
    list_filter = ("emission_scope", "is_third_party_verified", "reporting_period_end")
    search_fields = ("record_code", "verification_standard", "verified_by_auditor")
    autocomplete_fields = ("program", "battery_spec", "department")


@admin.register(CriticalMaterialDeclaration)
class CriticalMaterialDeclarationAdmin(admin.ModelAdmin):
    list_display = (
        "declaration_code",
        "supplier",
        "part",
        "mineral_group",
        "country_of_origin",
        "recycled_content_pct",
        "status",
        "valid_until",
    )
    list_filter = ("mineral_group", "status", "country_of_origin")
    search_fields = (
        "declaration_code",
        "supplier__code",
        "supplier__name",
        "part__sku",
        "smelter_or_refiner_name",
    )
    autocomplete_fields = ("supplier", "part", "reviewed_by")


@admin.register(ComplianceAudit)
class ComplianceAuditAdmin(admin.ModelAdmin):
    list_display = (
        "audit_code",
        "title",
        "audit_type",
        "audit_date",
        "department",
        "supplier",
        "major_findings_count",
        "minor_findings_count",
        "result",
    )
    list_filter = ("audit_type", "result", "audit_date")
    search_fields = ("audit_code", "title", "lead_auditor_name", "supplier__name")
    autocomplete_fields = ("certification", "department", "supplier", "linked_ncr")


@admin.register(EHSIncidentReport)
class EHSIncidentReportAdmin(admin.ModelAdmin):
    list_display = (
        "incident_number",
        "title",
        "category",
        "severity",
        "status",
        "occurred_at",
        "department",
        "affected_employee",
        "battery_unit",
    )
    list_filter = ("category", "severity", "status", "occurred_at")
    search_fields = (
        "incident_number",
        "title",
        "description",
        "battery_unit__battery_passport_id",
        "affected_employee__employee_number",
    )
    autocomplete_fields = ("department", "affected_employee", "battery_unit", "linked_capa", "reported_by")