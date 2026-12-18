from django.db import models

# Create your models here.
from decimal import Decimal
from django.conf import settings
from django.db import models
from django.utils import timezone


class TimeStampedModel(models.Model):
    """Abstract base model adding audit timestamps."""

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class ReportDefinition(TimeStampedModel):
    """Configurable analytical or operational report definition across ERP modules."""

    class Domain(models.TextChoices):
        ENGINEERING = "ENG", "Product Engineering & PLM"
        PRODUCTION = "PROD", "Production Planning & Shop Floor"
        SUPPLY_CHAIN = "SCM", "Procurement, Stock & Warehouse"
        QUALITY = "QUALITY", "Quality Management & IATF"
        MAINTENANCE = "MAINT", "Plant Maintenance & Reliability"
        SALES = "SALES", "Sales, CRM & VIN Delivery"
        AFTER_SALES = "SERVICE", "After-Sales, Warranty & OTA"
        FINANCE = "FINANCE", "Finance & Accounting"
        HR = "HR", "Human Resources & Safety"
        EXECUTIVE = "EXEC", "Cross-Functional Executive"

    class OutputFormat(models.TextChoices):
        JSON = "JSON", "JSON / API Payload"
        CSV = "CSV", "CSV Spreadsheet"
        XLSX = "XLSX", "Excel Workbook"
        PDF = "PDF", "PDF Executive Report"

    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=180)
    domain = models.CharField(
        max_length=16,
        choices=Domain.choices,
        default=Domain.EXECUTIVE,
    )
    default_format = models.CharField(
        max_length=12,
        choices=OutputFormat.choices,
        default=OutputFormat.PDF,
    )
    query_key = models.CharField(
        max_length=120,
        help_text="Internal service/report builder identifier (e.g., oee_by_line, supplier_ppm, warranty_burn).",
    )
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="owned_reports",
    )

    class Meta:
        verbose_name = "Report definition"
        verbose_name_plural = "Report definitions"
        ordering = ["domain", "code"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name} [{self.domain}]"


class DashboardBoard(TimeStampedModel):
    """Executive or operational dashboard container grouping KPI widgets and reports."""

    class Audience(models.TextChoices):
        EXECUTIVE = "EXEC", "C-Suite / Board"
        PLANT_OPS = "PLANT", "Plant & Manufacturing Operations"
        QUALITY_SQA = "QUALITY", "Quality & Supplier Assurance"
        COMMERCIAL = "COMMERCIAL", "Sales, After-Sales & Finance"
        PEOPLE_SAFETY = "HR_EHS", "HR & EHS Safety"

    code = models.CharField(max_length=40, unique=True)
    title = models.CharField(max_length=180)
    audience = models.CharField(
        max_length=16,
        choices=Audience.choices,
        default=Audience.EXECUTIVE,
    )
    department = models.ForeignKey(
        "Human_Resources.Department",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="dashboards",
    )
    description = models.TextField(blank=True)
    is_default = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Dashboard board"
        verbose_name_plural = "Dashboard boards"
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.code} - {self.title}"


class KPIMetricDefinition(TimeStampedModel):
    """Key Performance Indicator (KPI) specification with target thresholds and unit."""

    class Direction(models.TextChoices):
        HIGHER_BETTER = "HIGHER", "Higher is Better"
        LOWER_BETTER = "LOWER", "Lower is Better"
        TARGET_BAND = "TARGET", "Within Target Value"

    dashboard = models.ForeignKey(
        DashboardBoard,
        on_delete=models.CASCADE,
        related_name="kpi_metrics",
    )
    code = models.CharField(max_length=40, unique=True, help_text="e.g., LINE_OEE, SUPPLIER_PPM, HV_SOH_AVG")
    name = models.CharField(max_length=160)
    unit_label = models.CharField(max_length=32, blank=True, help_text="e.g., %, PPM, USD, units, hours")
    target_direction = models.CharField(
        max_length=12,
        choices=Direction.choices,
        default=Direction.HIGHER_BETTER,
    )
    target_value = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True)
    warning_threshold = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True)
    critical_threshold = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True)
    calculation_notes = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "KPI metric definition"
        verbose_name_plural = "KPI metric definitions"
        ordering = ["dashboard", "code"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class KPISnapshot(TimeStampedModel):
    """Recorded value of a KPI metric for a given date, fiscal period, or cost center."""

    metric = models.ForeignKey(
        KPIMetricDefinition,
        on_delete=models.CASCADE,
        related_name="snapshots",
    )
    fiscal_period = models.ForeignKey(
        "Finance_and_Accounting.FiscalPeriod",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="kpi_snapshots",
    )
    cost_center = models.ForeignKey(
        "Finance_and_Accounting.CostCenter",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="kpi_snapshots",
    )
    snapshot_date = models.DateField(default=timezone.now)
    actual_value = models.DecimalField(max_digits=14, decimal_places=4)
    is_breached = models.BooleanField(
        default=False,
        help_text="True if actual_value crossed warning or critical thresholds.",
    )
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        verbose_name = "KPI snapshot"
        verbose_name_plural = "KPI snapshots"
        ordering = ["-snapshot_date", "metric__code"]

    def __str__(self) -> str:
        return f"{self.metric.code} ({self.snapshot_date}): {self.actual_value} {self.metric.unit_label}"


class GeneratedReportExecution(TimeStampedModel):
    """Audit log and output metadata for a generated or scheduled report run."""

    class Status(models.TextChoices):
        QUEUED = "QUEUED", "Queued"
        RUNNING = "RUNNING", "Generating"
        COMPLETED = "COMPLETED", "Completed"
        FAILED = "FAILED", "Failed"

    report_definition = models.ForeignKey(
        ReportDefinition,
        on_delete=models.CASCADE,
        related_name="executions",
    )
    fiscal_period = models.ForeignKey(
        "Finance_and_Accounting.FiscalPeriod",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="report_executions",
    )
    output_format = models.CharField(
        max_length=12,
        choices=ReportDefinition.OutputFormat.choices,
        default=ReportDefinition.OutputFormat.PDF,
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.QUEUED,
    )
    file_path = models.CharField(max_length=500, blank=True)
    row_count = models.PositiveIntegerField(default=0)
    error_message = models.TextField(blank=True)
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="requested_reports",
    )
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Generated report execution"
        verbose_name_plural = "Generated report executions"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.report_definition.code} [{self.output_format} / {self.status}]"