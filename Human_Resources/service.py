from typing import Optional
from django.db import transaction
from django.utils import timezone

from .cache import (
    get_employee_profile_cache,
    get_hr_directory_cache,
    get_payroll_run_summary_cache,
    invalidate_employee_profile_cache,
    invalidate_hr_directory_cache,
    invalidate_payroll_run_cache,
)
from .models import (
    AttendanceRecord,
    Department,
    Employee,
    JobRole,
    LeaveRequest,
    PayrollPayslip,
    PayrollRun,
    SafetyAndSkillCertification,
)
from .tasks import (
    recalculate_payroll_run_totals_task,
    refresh_hr_directory_cache_task,
    sync_approved_leave_to_attendance_task,
)


def get_hr_directory_cached() -> dict:
    return get_hr_directory_cache()


def get_employee_profile_summary(employee_id: int) -> Optional[dict]:
    return get_employee_profile_cache(employee_id)


def get_payroll_run_summary(payroll_run_id: int) -> Optional[dict]:
    return get_payroll_run_summary_cache(payroll_run_id)


def save_department_or_role_service(instance: Department | JobRole):
    instance.save()
    invalidate_hr_directory_cache()
    transaction.on_commit(lambda: refresh_hr_directory_cache_task.delay())
    return instance


def save_employee_service(employee: Employee) -> Employee:
    employee.save()
    invalidate_employee_profile_cache(employee.pk)
    return employee


def save_certification_service(cert: SafetyAndSkillCertification) -> SafetyAndSkillCertification:
    cert.save()
    invalidate_employee_profile_cache(cert.employee_id)
    return cert


def record_attendance_service(record: AttendanceRecord) -> AttendanceRecord:
    record.save()
    invalidate_employee_profile_cache(record.employee_id)
    return record


def approve_leave_request_service(
    leave: LeaveRequest,
    approver: Optional[Employee] = None,
) -> LeaveRequest:
    with transaction.atomic():
        leave.status = LeaveRequest.Status.APPROVED
        if approver is not None:
            leave.approved_by = approver
        if not leave.approved_at:
            leave.approved_at = timezone.now()
        leave.save(update_fields=["status", "approved_by", "approved_at", "updated_at"])

        invalidate_employee_profile_cache(leave.employee_id)
        transaction.on_commit(
            lambda: sync_approved_leave_to_attendance_task.delay(leave.pk)
        )
    return leave


def upsert_payslip_service(payslip: PayrollPayslip) -> PayrollPayslip:
    with transaction.atomic():
        payslip.save()
        invalidate_payroll_run_cache(payslip.payroll_run_id)
        transaction.on_commit(
            lambda: recalculate_payroll_run_totals_task.delay(payslip.payroll_run_id)
        )
    return payslip


def update_payroll_run_status_service(
    run: PayrollRun,
    new_status: str,
    approved_by=None,
) -> PayrollRun:
    with transaction.atomic():
        run.status = new_status
        if approved_by is not None:
            run.approved_by = approved_by
        run.save(update_fields=["status", "approved_by", "updated_at"])
        invalidate_payroll_run_cache(run.pk)
        transaction.on_commit(
            lambda: recalculate_payroll_run_totals_task.delay(run.pk)
        )
    return run