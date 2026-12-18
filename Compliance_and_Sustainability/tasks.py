from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from celery import shared_task

from .cache import (
    invalidate_compliance_overview_cache,
    invalidate_esg_summary_cache,
)
from .models import (
    CarbonFootprintRecord,
    ComplianceAudit,
    EHSIncidentReport,
    RegulatoryCertification,
)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def dispatch_ehs_incident_alert_task(self, incident_id: int) -> None:
    """Send urgent alert for HIGH/CRITICAL EHS incidents or HV/thermal safety events."""
    incident = (
        EHSIncidentReport.objects.select_related("department", "affected_employee", "battery_unit")
        .filter(pk=incident_id)
        .first()
    )
    if not incident:
        return

    is_urgent = (
        incident.severity in (
            EHSIncidentReport.Severity.HIGH,
            EHSIncidentReport.Severity.CRITICAL,
        )
        or incident.category in (
            EHSIncidentReport.IncidentCategory.HV_ELECTRICAL,
            EHSIncidentReport.IncidentCategory.THERMAL_BATTERY,
        )
    )
    if is_urgent:
        # Hook EHS / safety escalation notification here
        pass

    invalidate_compliance_overview_cache()


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def evaluate_certification_expiry_task(self, certification_id: int | None = None, warning_days: int = 30) -> int:
    """Update certification status to EXPIRING_SOON or EXPIRED based on expiry_date."""
    today = timezone.now().date()
    warning_cutoff = today + timedelta(days=warning_days)

    qs = RegulatoryCertification.objects.exclude(status=RegulatoryCertification.Status.SUSPENDED)
    if certification_id is not None:
        qs = qs.filter(pk=certification_id)

    updated_count = 0
    with transaction.atomic():
        for cert in qs.select_for_update().exclude(expiry_date__isnull=True):
            new_status = cert.status
            if cert.expiry_date < today:
                new_status = RegulatoryCertification.Status.EXPIRED
            elif cert.expiry_date <= warning_cutoff and cert.status == RegulatoryCertification.Status.CERTIFIED:
                new_status = RegulatoryCertification.Status.EXPIRING_SOON

            if new_status != cert.status:
                cert.status = new_status
                cert.save(update_fields=["status", "updated_at"])
                updated_count += 1

    invalidate_compliance_overview_cache()
    return updated_count


@shared_task
def refresh_compliance_and_esg_cache_task() -> None:
    """Refresh cached compliance overview and ESG carbon footprint summary."""
    invalidate_compliance_overview_cache()
    invalidate_esg_summary_cache()