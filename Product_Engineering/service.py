"""Service layer for Product Engineering."""

from typing import Optional
from django.db import transaction
from django.utils import timezone

from .cache import (
    get_ebom_summary_cache,
    get_engineering_catalog_cache,
    get_program_readiness_cache,
    invalidate_ebom_summary_cache,
    invalidate_engineering_catalog_cache,
    invalidate_program_readiness_cache,
)
from .models import (
    DFMEAItem,
    DesignVerificationPlan,
    EngineeringBOM,
    EngineeringBOMLine,
    EngineeringChangeOrder,
    EngineeringChangeRequest,
    EngineeringItem,
    ItemRevision,
    VehicleProgram,
)
from .tasks import (
    apply_eco_implementation_task,
    evaluate_dfmea_high_rpn_task,
    recalculate_ebom_summary_task,
    refresh_program_readiness_task,
)


def get_engineering_catalog_summary() -> dict:
    """Return cached engineering catalog summary."""
    return get_engineering_catalog_cache()


def get_ebom_summary(ebom_id: int) -> Optional[dict]:
    """Return cached eBOM line and mass summary."""
    return get_ebom_summary_cache(ebom_id)


def get_program_readiness_summary(program_id: int) -> Optional[dict]:
    """Return cached program readiness summary."""
    return get_program_readiness_cache(program_id)


def save_engineering_item_service(item: EngineeringItem) -> EngineeringItem:
    """Save an EngineeringItem and invalidate catalog cache."""
    item.save()
    invalidate_engineering_catalog_cache()
    return item


def release_item_revision_service(
    revision: ItemRevision,
    released_by=None,
) -> ItemRevision:
    """Mark an ItemRevision as RELEASED and invalidate catalog cache."""
    with transaction.atomic():
        revision.status = ItemRevision.MaturityStatus.RELEASED
        if released_by is not None:
            revision.released_by = released_by
        if not revision.released_at:
            revision.released_at = timezone.now()
        if not revision.effective_from:
            revision.effective_from = timezone.now().date()
        revision.save(
            update_fields=[
                "status",
                "released_by",
                "released_at",
                "effective_from",
                "updated_at",
            ]
        )
        invalidate_engineering_catalog_cache()
    return revision


def upsert_ebom_line_service(line: EngineeringBOMLine) -> EngineeringBOMLine:
    """Save an EngineeringBOMLine and schedule eBOM summary recalculation."""
    with transaction.atomic():
        line.save()
        invalidate_ebom_summary_cache(line.ebom.id)
        transaction.on_commit(
            lambda: recalculate_ebom_summary_task.delay(line.ebom.id)
        )
    return line


def save_ecr_service(ecr: EngineeringChangeRequest) -> EngineeringChangeRequest:
    """Save an ECR and invalidate program readiness cache."""
    ecr.save()
    invalidate_program_readiness_cache(ecr.program.id)
    return ecr


def approve_and_implement_eco_service(
    eco: EngineeringChangeOrder,
    new_status: str = EngineeringChangeOrder.Status.APPROVED,
    approved_by=None,
) -> EngineeringChangeOrder:
    """Update ECO status/approval and trigger background implementation task."""
    with transaction.atomic():
        eco.status = new_status
        if approved_by is not None:
            eco.approved_by = approved_by
        if not eco.approved_at:
            eco.approved_at = timezone.now()
        eco.save(update_fields=["status", "approved_by", "approved_at", "updated_at"])

        invalidate_engineering_catalog_cache()
        if eco.ecr and eco.ecr.program_id:
            invalidate_program_readiness_cache(eco.ecr.program_id)

        transaction.on_commit(lambda: apply_eco_implementation_task.delay(eco.pk))
    return eco


def save_dvp_test_service(dvp_test: DesignVerificationPlan) -> DesignVerificationPlan:
    """Save a DVP&R test item and refresh program readiness cache."""
    with transaction.atomic():
        dvp_test.save()
        invalidate_program_readiness_cache(dvp_test.program.id)
        transaction.on_commit(
            lambda: refresh_program_readiness_task.delay(dvp_test.program.id)
        )
    return dvp_test


def save_dfmea_item_service(dfmea_item: DFMEAItem) -> DFMEAItem:
    """Save a DFMEA item and evaluate RPN risk in background."""
    with transaction.atomic():
        dfmea_item.save()
        invalidate_engineering_catalog_cache()
        transaction.on_commit(
            lambda: evaluate_dfmea_high_rpn_task.delay(dfmea_item.pk)
        )
    return dfmea_item