from django.contrib import admin

# Register your models here.
from django.contrib import admin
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


class SafetyAndSkillCertificationInline(admin.TabularInline):
    model = SafetyAndSkillCertification
    extra = 0


class PayrollPayslipInline(admin.TabularInline):
    model = PayrollPayslip
    extra = 0
    autocomplete_fields = ("employee",)


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "parent_department", "cost_center", "manager", "is_active")
    list_filter = ("is_active",)
    search_fields = ("code", "name", "cost_center__code", "manager__username")
    autocomplete_fields = ("parent_department", "cost_center", "manager")


@admin.register(JobRole)
class JobRoleAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "title",
        "category",
        "department",
        "base_monthly_salary",
        "currency_code",
        "requires_hv_safety_clearance",
        "is_active",
    )
    list_filter = ("category", "requires_hv_safety_clearance", "is_active", "department")
    search_fields = ("code", "title", "department__name")
    autocomplete_fields = ("department",)


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = (
        "employee_number",
        "full_name",
        "department",
        "job_role",
        "assigned_shift",
        "work_center",
        "service_center",
        "employment_type",
        "monthly_salary",
        "currency_code",
        "status",
    )
    list_filter = ("employment_type", "status", "department", "assigned_shift")
    search_fields = ("employee_number", "first_name", "last_name", "email", "phone", "national_id_or_passport")
    autocomplete_fields = (
        "user",
        "department",
        "job_role",
        "direct_supervisor",
        "assigned_shift",
        "work_center",
        "service_center",
    )
    inlines = [SafetyAndSkillCertificationInline]


@admin.register(SafetyAndSkillCertification)
class SafetyAndSkillCertificationAdmin(admin.ModelAdmin):
    list_display = (
        "employee",
        "cert_type",
        "certificate_name",
        "certificate_number",
        "issue_date",
        "expiry_date",
        "is_verified",
    )
    list_filter = ("cert_type", "is_verified", "expiry_date")
    search_fields = ("employee__employee_number", "employee__first_name", "employee__last_name", "certificate_name", "certificate_number")
    autocomplete_fields = ("employee",)


@admin.register(AttendanceRecord)
class AttendanceRecordAdmin(admin.ModelAdmin):
    list_display = (
        "employee",
        "shift",
        "attendance_date",
        "check_in_at",
        "check_out_at",
        "regular_hours",
        "overtime_hours",
        "status",
    )
    list_filter = ("status", "shift", "attendance_date")
    search_fields = ("employee__employee_number", "employee__first_name", "employee__last_name")
    autocomplete_fields = ("employee", "shift")


@admin.register(LeaveRequest)
class LeaveRequestAdmin(admin.ModelAdmin):
    list_display = (
        "employee",
        "leave_type",
        "start_date",
        "end_date",
        "total_days",
        "status",
        "approved_by",
    )
    list_filter = ("leave_type", "status", "start_date")
    search_fields = ("employee__employee_number", "employee__first_name", "employee__last_name", "reason")
    autocomplete_fields = ("employee", "approved_by")


@admin.register(PayrollRun)
class PayrollRunAdmin(admin.ModelAdmin):
    list_display = ("run_code", "fiscal_period", "pay_date", "currency_code", "status", "journal_entry", "approved_by")
    list_filter = ("status", "fiscal_period", "pay_date")
    search_fields = ("run_code", "fiscal_period__code", "notes")
    autocomplete_fields = ("fiscal_period", "journal_entry", "approved_by")
    inlines = [PayrollPayslipInline]


@admin.register(PayrollPayslip)
class PayrollPayslipAdmin(admin.ModelAdmin):
    list_display = (
        "payroll_run",
        "employee",
        "basic_salary",
        "overtime_pay",
        "allowances",
        "bonuses",
        "deductions_and_tax",
        "gross_pay",
        "net_pay",
        "is_paid",
    )
    list_filter = ("is_paid", "payroll_run")
    search_fields = ("payroll_run__run_code", "employee__employee_number", "employee__first_name", "employee__last_name")
    autocomplete_fields = ("payroll_run", "employee")
    # custom  the admin  page 
    admin.site.site_header = "EV ERP Administration"
admin.site.site_title = "EV ERP Admin Portal"
admin.site.index_title = "Electric Vehicle ERP — System Modules"