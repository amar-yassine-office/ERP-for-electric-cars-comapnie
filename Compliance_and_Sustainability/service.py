from django.db import transaction
from django.utils import timezone

from .cache import (
    get_compliance_overview_cache,
    get_esg_summary_cache,
    invalidate_compliance_overview_cache,
    invalidate_esg_summary_cache,
)
from .models import (
    CarbonFootprintRecord,
    ComplianceAudit,
    CriticalMaterialDeclaration,
    EHSIncidentReport,
    RegulatoryCertification,
)
from .tasks import (
    dispatch_ehs_incident_alert_task,
    evaluate_certification_expiry_task,
    refresh_compliance_and_esg_cache_task,
)


def get_compliance_overview_summary() -> dict:
    return get_compliance_overview_cache()


def get_esg_summary() -> dict:
    return get_esg_summary_cache()


def save_certification_service(cert: RegulatoryCertification) -> RegulatoryCertification:
    with transaction.atomic():
        cert.save()
        invalidate_compliance_overview_cache()
        transaction.on_commit(
            lambda: evaluate_certification_expiry_task.delay(certification_id=cert.pk)
        )
    return cert


def save_carbon_footprint_service(record: CarbonFootprintRecord) -> CarbonFootprintRecord:
    record.save()
    invalidate_esg_summary_cache()
    transaction.on_commit(lambda: refresh_compliance_and_esg_cache_task.delay())
    return record


def save_material_declaration_service(
    declaration: CriticalMaterialDeclaration,
) -> CriticalMaterialDeclaration:
    declaration.save()
    invalidate_esg_summary_cache()
    return declaration


def save_compliance_audit_service(audit: ComplianceAudit) -> ComplianceAudit:
    audit.save()
    invalidate_compliance_overview_cache()
    return audit


def report_ehs_incident_service(incident: EHSIncidentReport) -> EHSIncidentReport:
    with transaction.atomic():
        incident.save()
        invalidate_compliance_overview_cache()
        transaction.on_commit(
            lambda: dispatch_ehs_incident_alert_task.delay(incident.pk)
        )
    return incident


def close_ehs_incident_service(
    incident: EHSIncidentReport,
    root_cause_and_prevention: str = "",
) -> EHSIncidentReport:
    with transaction.atomic():
        incident.status = EHSIncidentReport.Status.CLOSED
        if not incident.closed_at:
            incident.closed_at = timezone.now()
        if root_cause_and_prevention:
            incident.root_cause_and_prevention = root_cause_and_prevention
        incident.save(
            update_fields=[
                "status",
                "closed_at",
                "root_cause_and_prevention",
                "updated_at",
            ]
        )
        invalidate_compliance_overview_cache()
    return incident