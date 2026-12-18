from datetime import timedelta
from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from celery import shared_task

from .cache import (
    invalidate_employee_profile_cache,
    invalidate_hr_directory_cache,
    invalidate_payroll_run_cache,
    set_payroll_run_summary_cache,
)
from .models import (
    AttendanceRecord,
    Employee,
    LeaveRequest,
    PayrollPayslip,
    PayrollRun,
)


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def recalculate_payroll_run_totals_task(self, payroll_run_id: int) -> dict:
    """Aggregate gross, deductions, and net pay across all payslips in a PayrollRun."""
    run = PayrollRun.objects.filter(pk=payroll_run_id).first()
    if not run:
        return {}

    payslips = list(PayrollPayslip.objects.filter(payroll_run=run))
    total_basic = sum((p.basic_salary for p in payslips), Decimal("0.00")).quantize(Decimal("0.01"))
    total_overtime = sum((p.overtime_pay for p in payslips), Decimal("0.00")).quantize(Decimal("0.01"))
    total_allowances = sum((p.allowances for p in payslips), Decimal("0.00")).quantize(Decimal("0.01"))
    total_bonuses = sum((p.bonuses for p in payslips), Decimal("0.00")).quantize(Decimal("0.01"))
    total_deductions = sum((p.deductions_and_tax for p in payslips), Decimal("0.00")).quantize(Decimal("0.01"))
    total_gross = sum((p.gross_pay for p in payslips), Decimal("0.00")).quantize(Decimal("0.01"))
    total_net = sum((p.net_pay for p in payslips), Decimal("0.00")).quantize(Decimal("0.01"))

    summary = {
        "payroll_run_id": run.pk,
        "run_code": run.run_code,
        "status": run.status,
        "currency_code": run.currency_code,
        "payslips_count": len(payslips),
        "paid_count": sum(1 for p in payslips if p.is_paid),
        "total_basic": str(total_basic),
        "total_overtime": str(total_overtime),
        "total_allowances": str(total_allowances),
        "total_bonuses": str(total_bonuses),
        "total_deductions": str(total_deductions),
        "total_gross": str(total_gross),
        "total_net": str(total_net),
    }
    set_payroll_run_summary_cache(run.pk, summary)
    return summary


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def sync_approved_leave_to_attendance_task(self, leave_request_id: int) -> None:
    """Create or mark AttendanceRecord entries as LEAVE when a LeaveRequest is approved."""
    with transaction.atomic():
        leave = (
            LeaveRequest.objects.select_for_update()
            .select_related("employee", "employee__assigned_shift")
            .filter(pk=leave_request_id)
            .first()
        )
        if not leave or leave.status != LeaveRequest.Status.APPROVED:
            return

        current_date = leave.start_date
        while current_date <= leave.end_date:
            AttendanceRecord.objects.update_or_create(
                employee=leave.employee,
                attendance_date=current_date,
                defaults={
                    "shift": leave.employee.assigned_shift,
                    "regular_hours": Decimal("0.00"),
                    "overtime_hours": Decimal("0.00"),
                    "status": AttendanceRecord.Status.LEAVE,
                    "notes": f"Approved {leave.get_leave_type_display()}",
                },
            )
            current_date += timedelta(days=1)

    invalidate_employee_profile_cache(leave.employee_id)


@shared_task
def refresh_hr_directory_cache_task() -> None:
    """Refresh cached active departments and job roles."""
    invalidate_hr_directory_cache()