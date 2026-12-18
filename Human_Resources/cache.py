from decimal import Decimal
from typing import Any, Optional
from django.core.cache import cache

from .models import (
    Department,
    Employee,
    JobRole,
    LeaveRequest,
    PayrollPayslip,
    PayrollRun,
    SafetyAndSkillCertification,
)

HR_DIRECTORY_KEY = "human_resources:directory:v1"
EMPLOYEE_PROFILE_KEY_PREFIX = "human_resources:employee_profile:v1"
PAYROLL_RUN_KEY_PREFIX = "human_resources:payroll_run:v1"

DEFAULT_TTL_SECONDS = 60 * 15  # 15 minutes
LONG_TTL_SECONDS = 60 * 60    # 1 hour


def _employee_profile_key(employee_id: int) -> str:
    return f"{EMPLOYEE_PROFILE_KEY_PREFIX}:{employee_id}"


def _payroll_run_key(payroll_run_id: int) -> str:
    return f"{PAYROLL_RUN_KEY_PREFIX}:{payroll_run_id}"


def get_hr_directory_cache() -> dict[str, Any]:
    cached = cache.get(HR_DIRECTORY_KEY)
    if cached is not None:
        return cached

    departments = list(
        Department.objects.filter(is_active=True).values(
            "id",
            "code",
            "name",
            "parent_department_id",
            "cost_center_id",
            "manager_id",
        )
    )
    job_roles = list(
        JobRole.objects.filter(is_active=True).values(
            "id",
            "code",
            "title",
            "category",
            "department_id",
            "requires_hv_safety_clearance",
        )
    )
    directory = {
        "departments": departments,
        "job_roles": job_roles,
    }
    cache.set(HR_DIRECTORY_KEY, directory, timeout=LONG_TTL_SECONDS)
    return directory


def invalidate_hr_directory_cache() -> None:
    cache.delete(HR_DIRECTORY_KEY)


def get_employee_profile_cache(employee_id: int) -> Optional[dict[str, Any]]:
    key = _employee_profile_key(employee_id)
    cached = cache.get(key)
    if cached is not None:
        return cached

    emp = (
        Employee.objects.select_related(
            "department",
            "job_role",
            "assigned_shift",
            "work_center",
            "service_center",
        )
        .filter(pk=employee_id)
        .first()
    )
    if not emp:
        return None

    certs = list(
        SafetyAndSkillCertification.objects.filter(employee=emp).values(
            "id",
            "cert_type",
            "certificate_name",
            "issue_date",
            "expiry_date",
            "is_verified",
        )
    )
    pending_leaves_count = LeaveRequest.objects.filter(
        employee=emp,
        status=LeaveRequest.Status.PENDING,
    ).count()

    profile = {
        "employee_id": emp.pk,
        "employee_number": emp.employee_number,
        "full_name": emp.full_name,
        "status": emp.status,
        "employment_type": emp.employment_type,
        "department_id": emp.department_id,
        "department_code": emp.department.code,
        "job_role_id": emp.job_role_id,
        "job_role_title": emp.job_role.title,
        "requires_hv_safety_clearance": emp.job_role.requires_hv_safety_clearance,
        "assigned_shift_id": emp.assigned_shift_id,
        "work_center_id": emp.work_center_id,
        "service_center_id": emp.service_center_id,
        "pending_leaves_count": pending_leaves_count,
        "certifications": certs,
    }
    cache.set(key, profile, timeout=DEFAULT_TTL_SECONDS)
    return profile


def invalidate_employee_profile_cache(employee_id: int) -> None:
    cache.delete(_employee_profile_key(employee_id))


def get_payroll_run_summary_cache(payroll_run_id: int) -> Optional[dict[str, Any]]:
    key = _payroll_run_key(payroll_run_id)
    cached = cache.get(key)
    if cached is not None:
        return cached

    run = PayrollRun.objects.filter(pk=payroll_run_id).first()
    if not run:
        return None

    payslips = list(PayrollPayslip.objects.filter(payroll_run=run))
    total_gross = sum((p.gross_pay for p in payslips), Decimal("0.00")).quantize(Decimal("0.01"))
    total_deductions = sum((p.deductions_and_tax for p in payslips), Decimal("0.00")).quantize(Decimal("0.01"))
    total_net = sum((p.net_pay for p in payslips), Decimal("0.00")).quantize(Decimal("0.01"))

    summary = {
        "payroll_run_id": run.pk,
        "run_code": run.run_code,
        "status": run.status,
        "currency_code": run.currency_code,
        "payslips_count": len(payslips),
        "paid_count": sum(1 for p in payslips if p.is_paid),
        "total_gross": str(total_gross),
        "total_deductions": str(total_deductions),
        "total_net": str(total_net),
    }
    cache.set(key, summary, timeout=DEFAULT_TTL_SECONDS)
    return summary


def set_payroll_run_summary_cache(payroll_run_id: int, summary: dict[str, Any]) -> None:
    cache.set(_payroll_run_key(payroll_run_id), summary, timeout=DEFAULT_TTL_SECONDS)


def invalidate_payroll_run_cache(payroll_run_id: int) -> None:
    cache.delete(_payroll_run_key(payroll_run_id))