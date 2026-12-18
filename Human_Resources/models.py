from django.db import models

# Create your models here.
from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class TimeStampedModel(models.Model):
    """Abstract base model adding audit timestamps."""

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Department(TimeStampedModel):
    """Company department linked to a financial CostCenter and department head."""

    code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=150, unique=True)
    parent_department = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sub_departments",
    )
    cost_center = models.ForeignKey(
        "Finance_and_Accounting.CostCenter",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="departments",
    )
    manager = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="managed_departments",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class JobRole(TimeStampedModel):
    """Job title, pay grade, and safety/technical qualification requirements."""

    class RoleCategory(models.TextChoices):
        ENGINEERING = "ENG", "Engineering & R&D"
        MANUFACTURING = "MFG", "Manufacturing & Shop Floor"
        QUALITY = "QA", "Quality & Compliance"
        MAINTENANCE = "MAINT", "Maintenance & Tooling"
        SUPPLY_CHAIN = "SCM", "Procurement & Warehouse"
        SALES_SERVICE = "SALES_SVC", "Sales & After-Sales Service"
        CORPORATE = "CORP", "Finance, HR & Administration"

    code = models.CharField(max_length=32, unique=True)
    title = models.CharField(max_length=150)
    category = models.CharField(
        max_length=16,
        choices=RoleCategory.choices,
        default=RoleCategory.MANUFACTURING,
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="job_roles",
    )
    base_monthly_salary = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    currency_code = models.CharField(max_length=8, default="USD")
    requires_hv_safety_clearance = models.BooleanField(
        default=False,
        help_text="True if role works on HV battery packs, powertrains, or HV test bays.",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.code} - {self.title}"


class Employee(TimeStampedModel):
    """Employee master record linked optionally to a Django auth user, department, role, and shift."""

    class EmploymentType(models.TextChoices):
        FULL_TIME = "FULL_TIME", "Full-Time Permanent"
        CONTRACT = "CONTRACT", "Fixed-Term / Contractor"
        INTERN = "INTERN", "Engineering / Plant Intern"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        ON_LEAVE = "ON_LEAVE", "On Leave"
        SUSPENDED = "SUSPENDED", "Suspended"
        TERMINATED = "TERMINATED", "Terminated"

    employee_number = models.CharField(max_length=40, unique=True)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employee_profile",
    )
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    national_id_or_passport = models.CharField(max_length=64, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="employees",
    )
    job_role = models.ForeignKey(
        JobRole,
        on_delete=models.PROTECT,
        related_name="employees",
    )
    direct_supervisor = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="direct_reports",
    )
    assigned_shift = models.ForeignKey(
        "Shop_Floor.Shift",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_employees",
    )
    work_center = models.ForeignKey(
        "Production_Planning.WorkCenter",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_employees",
    )
    service_center = models.ForeignKey(
        "After_Sales_Service.ServiceCenter",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_employees",
    )
    employment_type = models.CharField(
        max_length=16,
        choices=EmploymentType.choices,
        default=EmploymentType.FULL_TIME,
    )
    hire_date = models.DateField()
    termination_date = models.DateField(null=True, blank=True)
    monthly_salary = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    currency_code = models.CharField(max_length=8, default="USD")
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.ACTIVE,
    )

    class Meta:
        ordering = ["employee_number", "last_name", "first_name"]

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    def __str__(self) -> str:
        return f"{self.employee_number} - {self.full_name} [{self.status}]"


class SafetyAndSkillCertification(TimeStampedModel):
    """Safety clearances & technical certifications (HV LOTO, Forklift, Robot, IPC, ISO)."""

    class CertType(models.TextChoices):
        HV_SAFETY = "HV_SAFETY", "High-Voltage Safety & LOTO"
        FORKLIFT_CRANE = "MHE", "Forklift / Overhead Crane / AGV"
        ROBOT_PLC = "ROBOT_PLC", "Industrial Robotics / PLC / EOL"
        QUALITY_AUDIT = "QUALITY", "IATF 16949 / IPC / Metrology"
        SERVICE_EV = "EV_SERVICE", "EV Diagnostic & Battery Repair"

    employee = models.ForeignKey(
        Employee,
        on_delete=models.CASCADE,
        related_name="certifications",
    )
    cert_type = models.CharField(
        max_length=16,
        choices=CertType.choices,
        default=CertType.HV_SAFETY,
    )
    certificate_name = models.CharField(max_length=180)
    certificate_number = models.CharField(max_length=100, blank=True)
    issuing_authority = models.CharField(max_length=150, blank=True)
    issue_date = models.DateField()
    expiry_date = models.DateField(null=True, blank=True)
    is_verified = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Safety & skill certification"
        verbose_name_plural = "Safety & skill certifications"
        ordering = ["expiry_date", "employee__employee_number"]

    def __str__(self) -> str:
        return f"{self.employee.employee_number} | {self.certificate_name} [{self.cert_type}]"


class AttendanceRecord(TimeStampedModel):
    """Daily attendance, clock-in/clock-out, worked hours, and overtime per Employee."""

    class Status(models.TextChoices):
        PRESENT = "PRESENT", "Present"
        LATE = "LATE", "Late"
        ABSENT = "ABSENT", "Absent"
        REMOTE = "REMOTE", "Remote / Hybrid"
        LEAVE = "LEAVE", "Approved Leave"

    employee = models.ForeignKey(
        Employee,
        on_delete=models.CASCADE,
        related_name="attendance_records",
    )
    shift = models.ForeignKey(
        "Shop_Floor.Shift",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="attendance_records",
    )
    attendance_date = models.DateField(default=timezone.now)
    check_in_at = models.DateTimeField(null=True, blank=True)
    check_out_at = models.DateTimeField(null=True, blank=True)
    regular_hours = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        default=Decimal("8.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    overtime_hours = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PRESENT,
    )
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        unique_together = ("employee", "attendance_date")
        ordering = ["-attendance_date", "employee__employee_number"]

    def __str__(self) -> str:
        return f"{self.employee.employee_number} ({self.attendance_date}) [{self.status}]"


class LeaveRequest(TimeStampedModel):
    """Employee leave request (annual, sick, emergency, parental, or training leave)."""

    class LeaveType(models.TextChoices):
        ANNUAL = "ANNUAL", "Annual Leave"
        SICK = "SICK", "Sick Leave"
        EMERGENCY = "EMERGENCY", "Emergency / Compassionate"
        UNPAID = "UNPAID", "Unpaid Leave"
        TRAINING = "TRAINING", "Technical / Safety Training"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending Approval"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        CANCELLED = "CANCELLED", "Cancelled"

    employee = models.ForeignKey(
        Employee,
        on_delete=models.CASCADE,
        related_name="leave_requests",
    )
    leave_type = models.CharField(
        max_length=16,
        choices=LeaveType.choices,
        default=LeaveType.ANNUAL,
    )
    start_date = models.DateField()
    end_date = models.DateField()
    total_days = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.50"))],
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
    )
    reason = models.TextField(blank=True)
    approved_by = models.ForeignKey(
        Employee,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_leave_requests",
    )
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-start_date", "-created_at"]

    def __str__(self) -> str:
        return f"{self.employee.employee_number} | {self.leave_type} ({self.start_date} to {self.end_date}) [{self.status}]"


class PayrollRun(TimeStampedModel):
    """Monthly or periodic payroll cycle linked to a FiscalPeriod and GL JournalEntry."""

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        CALCULATED = "CALCULATED", "Calculated / Under Review"
        APPROVED = "APPROVED", "Approved for Payment"
        POSTED = "POSTED", "Posted to GL"

    run_code = models.CharField(max_length=40, unique=True)
    fiscal_period = models.ForeignKey(
        "Finance_and_Accounting.FiscalPeriod",
        on_delete=models.PROTECT,
        related_name="payroll_runs",
    )
    pay_date = models.DateField()
    currency_code = models.CharField(max_length=8, default="USD")
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    journal_entry = models.OneToOneField(
        "Finance_and_Accounting.JournalEntry",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payroll_run",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_payroll_runs",
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-pay_date", "-run_code"]

    def __str__(self) -> str:
        return f"{self.run_code} ({self.fiscal_period.code}) [{self.status}]"


class PayrollPayslip(TimeStampedModel):
    """Individual employee compensation breakdown inside a PayrollRun."""

    payroll_run = models.ForeignKey(
        PayrollRun,
        on_delete=models.CASCADE,
        related_name="payslips",
    )
    employee = models.ForeignKey(
        Employee,
        on_delete=models.PROTECT,
        related_name="payslips",
    )
    basic_salary = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    overtime_pay = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    allowances = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    bonuses = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    deductions_and_tax = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    is_paid = models.BooleanField(default=False)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ("payroll_run", "employee")
        ordering = ["payroll_run", "employee__employee_number"]

    @property
    def gross_pay(self) -> Decimal:
        return (self.basic_salary + self.overtime_pay + self.allowances + self.bonuses).quantize(Decimal("0.01"))

    @property
    def net_pay(self) -> Decimal:
        return max(self.gross_pay - self.deductions_and_tax, Decimal("0.00")).quantize(Decimal("0.01"))

    def __str__(self) -> str:
        return f"{self.payroll_run.run_code} | {self.employee.employee_number}: Net {self.net_pay}"