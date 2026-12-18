from decimal import Decimal
from typing import Any
from django.core.cache import cache

from .models import (
    CarbonFootprintRecord,
    ComplianceAudit,
    CriticalMaterialDeclaration,
    EHSIncidentReport,
    RegulatoryCertification,
)

COMPLIANCE_OVERVIEW_KEY = "compliance_sustainability:overview:v1"
ESG_SUMMARY_KEY = "compliance_sustainability:esg_summary:v1"

DEFAULT_TTL_SECONDS = 60 * 30  # 30 minutes


def get_compliance_overview_cache() -> dict[str, Any]:
    cached = cache.get(COMPLIANCE_OVERVIEW_KEY)
    if cached is not None:
        return cached

    certs = RegulatoryCertification.objects.all()
    audits = ComplianceAudit.objects.all()
    incidents = EHSIncidentReport.objects.all()

    overview = {
        "certifications": {
            "total": certs.count(),
            "certified": certs.filter(status=RegulatoryCertification.Status.CERTIFIED).count(),
            "expiring_soon": certs.filter(status=RegulatoryCertification.Status.EXPIRING_SOON).count(),
            "expired": certs.filter(status=RegulatoryCertification.Status.EXPIRED).count(),
            "suspended": certs.filter(status=RegulatoryCertification.Status.SUSPENDED).count(),
        },
        "audits": {
            "total": audits.count(),
            "passed": audits.filter(result=ComplianceAudit.Result.PASSED).count(),
            "conditional": audits.filter(result=ComplianceAudit.Result.CONDITIONAL).count(),
            "failed": audits.filter(result=ComplianceAudit.Result.FAILED).count(),
        },
        "ehs_incidents": {
            "total": incidents.count(),
            "open": incidents.exclude(status=EHSIncidentReport.Status.CLOSED).count(),
            "high_or_critical": incidents.filter(
                severity__in=[
                    EHSIncidentReport.Severity.HIGH,
                    EHSIncidentReport.Severity.CRITICAL,
                ]
            )
            .exclude(status=EHSIncidentReport.Status.CLOSED)
            .count(),
        },
    }
    cache.set(COMPLIANCE_OVERVIEW_KEY, overview, timeout=DEFAULT_TTL_SECONDS)
    return overview


def invalidate_compliance_overview_cache() -> None:
    cache.delete(COMPLIANCE_OVERVIEW_KEY)


def get_esg_summary_cache() -> dict[str, Any]:
    cached = cache.get(ESG_SUMMARY_KEY)
    if cached is not None:
        return cached

    records = list(CarbonFootprintRecord.objects.all())
    total_net_co2e = sum(
        (rec.net_co2e_tonnes for rec in records),
        Decimal("0.000"),
    ).quantize(Decimal("0.001"))
    verified_records_count = sum(1 for rec in records if rec.is_third_party_verified)

    declarations = CriticalMaterialDeclaration.objects.all()
    esg_summary = {
        "carbon_records_count": len(records),
        "verified_carbon_records_count": verified_records_count,
        "total_net_co2e_tonnes": str(total_net_co2e),
        "material_declarations": {
            "total": declarations.count(),
            "verified_clean": declarations.filter(
                status=CriticalMaterialDeclaration.DueDiligenceStatus.VERIFIED_CLEAN
            ).count(),
            "high_risk": declarations.filter(
                status=CriticalMaterialDeclaration.DueDiligenceStatus.HIGH_RISK
            ).count(),
            "pending": declarations.filter(
                status=CriticalMaterialDeclaration.DueDiligenceStatus.PENDING
            ).count(),
        },
    }
    cache.set(ESG_SUMMARY_KEY, esg_summary, timeout=DEFAULT_TTL_SECONDS)
    return esg_summary


def invalidate_esg_summary_cache() -> None:
    cache.delete(ESG_SUMMARY_KEY)