"""Celery tasks for Product Engineering (PLM, eBOM, ECR/ECO, DVP&R, DFMEA)."""

from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from celery import shared_task

from .cache import (
    invalidate_ebom_summary_cache,
    invalidate_engineering_catalog_cache,
    invalidate_program_readiness_cache,
    set_ebom_summary_cache,
)
from .models import (
    DFMEAItem,
    DesignVerificationPlan,
    EngineeringBOM,
    EngineeringChangeOrder,
    ItemRevision,
    VehicleProgram,
)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def recalculate_ebom_summary_task(self, ebom_id: int) -> dict:
    """Compute total lines, optional lines, and estimated nominal mass for an EngineeringBOM."""
    ebom = (
        EngineeringBOM.objects.select_related("program", "parent_revision")
        .prefetch_related("lines__child_item", "lines__child_revision")
        .filter(pk=ebom_id)
        .first()
    )
    if not ebom:
        return {}

    lines = list(ebom.lines.all())
    total_lines = len(lines)
    optional_lines = sum(1 for line in lines if line.is_optional)
    total_mass_kg = Decimal("0.0000")

    for line in lines:
        rev = line.child_revision
        if rev is None:
            rev = (
                ItemRevision.objects.filter(
                    item=line.child_item,
                    status=ItemRevision.MaturityStatus.RELEASED,
                )
                .order_by("-revision_code", "-id")
                .first()
            )
        if rev is not None:
            total_mass_kg += line.quantity * rev.nominal_mass_kg

    summary = {
        "ebom_id": ebom.pk,
        "program_code": ebom.program.code,
        "bom_version": ebom.bom_version,
        "is_baseline": ebom.is_baseline,
        "total_lines": total_lines,
        "optional_lines": optional_lines,
        "estimated_mass_kg": str(total_mass_kg.quantize(Decimal("0.0001"))),
    }
    set_ebom_summary_cache(ebom.pk, summary)
    return summary


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def apply_eco_implementation_task(self, eco_id: int) -> None:
    """Finalize ECO approval/implementation timestamp and refresh affected caches."""
    with transaction.atomic():
        eco = (
            EngineeringChangeOrder.objects.select_for_update()
            .select_related("ecr", "ecr__program")
            .filter(pk=eco_id)
            .first()
        )
        if not eco:
            return

        updates = {}
        if (
            eco.status
            in (
                EngineeringChangeOrder.Status.APPROVED,
                EngineeringChangeOrder.Status.IMPLEMENTED,
            )
            and not eco.approved_at
        ):
            updates["approved_at"] = timezone.now()

        if updates:
            EngineeringChangeOrder.objects.filter(pk=eco.pk).update(**updates)

        program_id = eco.ecr.program_id if eco.ecr else None

    if program_id:
        invalidate_program_readiness_cache(program_id)
    invalidate_engineering_catalog_cache()


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def evaluate_dfmea_high_rpn_task(self, dfmea_item_id: int) -> None:
    """Flag high-RPN or high-severity DFMEA items and refresh item revision/program caches."""
    item = (
        DFMEAItem.objects.select_related("item_revision", "item_revision__item")
        .filter(pk=dfmea_item_id)
        .first()
    )
    if not item:
        return

    if (not item.is_closed) and (item.rpn >= 100 or item.severity >= 8):
        # Hook engineering risk review escalation here
        pass

    invalidate_engineering_catalog_cache()


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def refresh_program_readiness_task(self, program_id: int) -> None:
    """Refresh cached DVP&R and program engineering readiness metrics."""
    if VehicleProgram.objects.filter(pk=program_id).exists():
        invalidate_program_readiness_cache(program_id)