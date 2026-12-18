"""Redis cache helpers for Product Engineering."""

from decimal import Decimal
from typing import Any, Optional
from django.core.cache import cache

from .models import (
    DFMEAItem,
    DesignVerificationPlan,
    EngineeringBOM,
    EngineeringChangeOrder,
    EngineeringChangeRequest,
    EngineeringItem,
    ItemRevision,
    VehiclePlatform,
    VehicleProgram,
    VehicleSystem,
)

ENGINEERING_CATALOG_KEY = "product_engineering:catalog_summary:v1"
EBOM_SUMMARY_KEY_PREFIX = "product_engineering:ebom_summary:v1"
PROGRAM_READINESS_KEY_PREFIX = "product_engineering:program_readiness:v1"

DEFAULT_TTL_SECONDS = 60 * 15  # 15 minutes
LONG_TTL_SECONDS = 60 * 60    # 1 hour


def _ebom_summary_key(ebom_id: int) -> str:
    return f"{EBOM_SUMMARY_KEY_PREFIX}:{ebom_id}"


def _program_readiness_key(program_id: int) -> str:
    return f"{PROGRAM_READINESS_KEY_PREFIX}:{program_id}"


def get_engineering_catalog_cache() -> dict[str, Any]:
    """Return cached summary of platforms, systems, items, revisions, and open ECOs."""
    cached = cache.get(ENGINEERING_CATALOG_KEY)
    if cached is not None:
        return cached

    platforms = list(
        VehiclePlatform.objects.filter(is_active=True).values(
            "id",
            "code",
            "name",
            "architecture_voltage_v",
            "drive_configuration",
        )
    )
    systems = list(
        VehicleSystem.objects.values("id", "code", "name", "parent_id")
    )
    items = EngineeringItem.objects.all()
    revisions = ItemRevision.objects.all()
    open_ecos = EngineeringChangeOrder.objects.exclude(
        status__in=[
            EngineeringChangeOrder.Status.IMPLEMENTED,
            EngineeringChangeOrder.Status.CANCELLED,
        ]
    ).count()

    summary = {
        "active_platforms": platforms,
        "systems_count": len(systems),
        "systems": systems,
        "items_count": items.count(),
        "revisions": {
            "total": revisions.count(),
            "released": revisions.filter(status=ItemRevision.MaturityStatus.RELEASED).count(),
            "in_review": revisions.filter(status=ItemRevision.MaturityStatus.IN_REVIEW).count(),
        },
        "open_ecos_count": open_ecos,
    }
    cache.set(ENGINEERING_CATALOG_KEY, summary, timeout=LONG_TTL_SECONDS)
    return summary


def invalidate_engineering_catalog_cache() -> None:
    """Delete cached engineering catalog summary."""
    cache.delete(ENGINEERING_CATALOG_KEY)


def get_ebom_summary_cache(ebom_id: int) -> Optional[dict[str, Any]]:
    """Return cached line counts and estimated nominal mass for an EngineeringBOM."""
    key = _ebom_summary_key(ebom_id)
    cached = cache.get(key)
    if cached is not None:
        return cached

    ebom = (
        EngineeringBOM.objects.select_related("program", "parent_revision")
        .prefetch_related("lines__child_item", "lines__child_revision")
        .filter(pk=ebom_id)
        .first()
    )
    if not ebom:
        return None

    lines = list(ebom.lines.all())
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
        "total_lines": len(lines),
        "optional_lines": sum(1 for line in lines if line.is_optional),
        "estimated_mass_kg": str(total_mass_kg.quantize(Decimal("0.0001"))),
    }
    cache.set(key, summary, timeout=DEFAULT_TTL_SECONDS)
    return summary


def set_ebom_summary_cache(ebom_id: int, summary: dict[str, Any]) -> None:
    """Store computed eBOM summary in Redis cache."""
    cache.set(_ebom_summary_key(ebom_id), summary, timeout=DEFAULT_TTL_SECONDS)


def invalidate_ebom_summary_cache(ebom_id: int) -> None:
    """Delete cached eBOM summary."""
    cache.delete(_ebom_summary_key(ebom_id))


def get_program_readiness_cache(program_id: int) -> Optional[dict[str, Any]]:
    """Return cached DVP&R test status, ECRs, and open high-risk DFMEA count for a program."""
    key = _program_readiness_key(program_id)
    cached = cache.get(key)
    if cached is not None:
        return cached

    program = VehicleProgram.objects.filter(pk=program_id).first()
    if not program:
        return None

    dvp_qs = DesignVerificationPlan.objects.filter(program=program)
    ecrs_qs = EngineeringChangeRequest.objects.filter(program=program)
    open_dfmea_qs = DFMEAItem.objects.filter(
        item_revision__dvp_tests__program=program,
        is_closed=False,
    ).distinct()
    high_rpn_open_count = sum(1 for item in open_dfmea_qs if item.rpn >= 100)

    readiness = {
        "program_id": program.pk,
        "program_code": program.code,
        "phase": program.phase,
        "dvp_tests": {
            "total": dvp_qs.count(),
            "passed": dvp_qs.filter(status=DesignVerificationPlan.TestStatus.PASSED).count(),
            "failed": dvp_qs.filter(status=DesignVerificationPlan.TestStatus.FAILED).count(),
            "in_progress": dvp_qs.filter(status=DesignVerificationPlan.TestStatus.IN_PROGRESS).count(),
        },
        "ecrs": {
            "total": ecrs_qs.count(),
            "approved": ecrs_qs.filter(status=EngineeringChangeRequest.Status.APPROVED).count(),
        },
        "open_high_rpn_dfmea_count": high_rpn_open_count,
    }
    cache.set(key, readiness, timeout=DEFAULT_TTL_SECONDS)
    return readiness


def invalidate_program_readiness_cache(program_id: int) -> None:
    """Delete cached program readiness summary."""
    cache.delete(_program_readiness_key(program_id))