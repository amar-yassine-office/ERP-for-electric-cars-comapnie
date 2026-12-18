from django.db import models

# Create your models here.
from decimal import Decimal
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class TimeStampedModel(models.Model):
    """Abstract base model adding audit timestamps."""

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class InspectionControlPlan(TimeStampedModel):
    """IATF 16949 Control Plan for incoming (IQC), in-process (IPQC), EOL, and PDI checks."""

    class InspectionStage(models.TextChoices):
        INCOMING_IQC = "IQC", "Incoming Quality Control (Supplier Receipt)"
        IN_PROCESS_IPQC = "IPQC", "In-Process Quality Control (Assembly Station)"
        EOL_TESTING = "EOL", "End-of-Line (EOL) HV / Functional Test"
        FINAL_AUDIT = "PDI", "Pre-Delivery / Final Vehicle Audit"

    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=200)
    stage = models.CharField(
        max_length=12,
        choices=InspectionStage.choices,
        default=InspectionStage.IN_PROCESS_IPQC,
    )
    part = models.ForeignKey(
        "stock.Part",
        on_delete=models.PROTECT,
        related_name="control_plans",
    )
    item_revision = models.ForeignKey(
        "Product_Engineering.ItemRevision",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="control_plans",
    )
    routing_operation = models.ForeignKey(
        "Production_Planning.RoutingOperation",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="control_plans",
    )
    revision = models.CharField(max_length=16, default="A")
    sample_size_rule = models.CharField(
        max_length=100,
        default="100% Inspection",
        help_text="e.g., 100% Inspection, AQL 0.65 Level II, 5 pcs per shift.",
    )
    is_active = models.BooleanField(default=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_control_plans",
    )

    class Meta:
        ordering = ["code", "-revision"]

    def __str__(self) -> str:
        return f"{self.code} Rev {self.revision} - {self.name} [{self.stage}]"


class ControlPlanCharacteristic(TimeStampedModel):
    """Specific characteristic or measurement inside an InspectionControlPlan."""

    class CharacteristicClass(models.TextChoices):
        STANDARD = "STD", "Standard"
        SIGNIFICANT = "SC", "Significant Characteristic (SC)"
        CRITICAL_SAFETY = "CC", "Critical / Safety Characteristic (CC / HV)"

    control_plan = models.ForeignKey(
        InspectionControlPlan,
        on_delete=models.CASCADE,
        related_name="characteristics",
    )
    sequence = models.PositiveIntegerField(default=10)
    characteristic_name = models.CharField(max_length=180)
    classification = models.CharField(
        max_length=10,
        choices=CharacteristicClass.choices,
        default=CharacteristicClass.STANDARD,
    )
    measurement_method = models.CharField(
        max_length=150,
        help_text="e.g., Digital Torque Wrench, Hipot Tester, CMM, Vision AOI.",
    )
    target_value = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        null=True,
        blank=True,
    )
    lower_spec_limit = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        null=True,
        blank=True,
    )
    upper_spec_limit = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        null=True,
        blank=True,
    )
    unit_label = models.CharField(
        max_length=32,
        blank=True,
        help_text="e.g., V, MOhm, Nm, mm, C",
    )
    is_attribute_check = models.BooleanField(
        default=False,
        help_text="True for visual/go-no-go pass/fail checks; False for numeric readings.",
    )
    reaction_plan = models.TextField(
        blank=True,
        help_text="Mandatory containment action if out of spec (e.g., stop line, quarantine lot).",
    )

    class Meta:
        unique_together = ("control_plan", "sequence")
        ordering = ["control_plan", "sequence"]

    def __str__(self) -> str:
        return f"{self.control_plan.code} #{self.sequence} - {self.characteristic_name}"


class CalibrationEquipment(TimeStampedModel):
    """MSA / Calibration tracking for gauges, torque tools, hipot testers, and EOL rigs."""

    class Status(models.TextChoices):
        CALIBRATED = "CALIBRATED", "Calibrated & Active"
        DUE_SOON = "DUE_SOON", "Calibration Due Soon"
        OUT_OF_CALIBRATION = "EXPIRED", "Out of Calibration (Locked)"
        MAINTENANCE = "MAINT", "Under Repair / Verification"

    asset_tag = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=180)
    manufacturer = models.CharField(max_length=120, blank=True)
    model_number = models.CharField(max_length=120, blank=True)
    serial_number = models.CharField(max_length=120, unique=True)
    work_center = models.ForeignKey(
        "Production_Planning.WorkCenter",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="calibration_equipment",
    )
    last_calibrated_date = models.DateField()
    next_calibration_due = models.DateField()
    calibration_certificate_ref = models.CharField(max_length=120, blank=True)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.CALIBRATED,
    )

    class Meta:
        ordering = ["next_calibration_due", "asset_tag"]

    def __str__(self) -> str:
        return f"{self.asset_tag} - {self.name} [{self.status}]"


class QualityInspection(TimeStampedModel):
    """Executed inspection for an incoming GRN lot, in-process operation, or EOL vehicle/pack."""

    class Result(models.TextChoices):
        PENDING = "PENDING", "In Progress"
        PASSED = "PASSED", "Passed / Released"
        CONDITIONAL = "CONDITIONAL", "Conditional / Concession"
        FAILED = "FAILED", "Failed / Rejected"

    inspection_number = models.CharField(max_length=40, unique=True)
    control_plan = models.ForeignKey(
        InspectionControlPlan,
        on_delete=models.PROTECT,
        related_name="inspections",
    )
    part = models.ForeignKey(
        "stock.Part",
        on_delete=models.PROTECT,
        related_name="quality_inspections",
    )
    lot = models.ForeignKey(
        "stock.StockLot",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="quality_inspections",
    )
    serialized_item = models.ForeignKey(
        "stock.SerializedItem",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="quality_inspections",
    )
    grn_line = models.ForeignKey(
        "Procurement_and_Suppliers.GoodsReceiptLine",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="quality_inspections",
    )
    production_order = models.ForeignKey(
        "Production_Planning.ProductionOrder",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="quality_inspections",
    )
    unit_build = models.ForeignKey(
        "Shop_Floor.UnitBuildRecord",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="quality_inspections",
    )
    sample_quantity = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        default=Decimal("1.0000"),
        validators=[MinValueValidator(Decimal("0.0001"))],
    )
    result = models.CharField(
        max_length=16,
        choices=Result.choices,
        default=Result.PENDING,
    )
    inspected_at = models.DateTimeField(default=timezone.now)
    inspector = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="conducted_inspections",
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-inspected_at", "-inspection_number"]

    def __str__(self) -> str:
        return f"{self.inspection_number} ({self.part.sku}) [{self.result}]"


class InspectionMeasurement(TimeStampedModel):
    """Individual measurement or pass/fail check recorded during a QualityInspection."""

    inspection = models.ForeignKey(
        QualityInspection,
        on_delete=models.CASCADE,
        related_name="measurements",
    )
    characteristic = models.ForeignKey(
        ControlPlanCharacteristic,
        on_delete=models.PROTECT,
        related_name="measurements",
    )
    equipment = models.ForeignKey(
        CalibrationEquipment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="measurements",
    )
    measured_value = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        null=True,
        blank=True,
    )
    attribute_passed = models.BooleanField(default=True)
    is_within_spec = models.BooleanField(default=True)
    remarks = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["inspection", "characteristic__sequence"]

    def __str__(self) -> str:
        status = "OK" if self.is_within_spec else "OUT_OF_SPEC"
        return f"{self.inspection.inspection_number} | {self.characteristic.characteristic_name} [{status}]"


class NonConformanceReport(TimeStampedModel):
    """NCR: Formal report for supplier, in-process, EOL, or field non-conformance."""

    class Source(models.TextChoices):
        SUPPLIER_IQC = "SUPPLIER", "Supplier / Incoming Inspection"
        IN_PROCESS = "IN_PROCESS", "In-Process / Shop Floor"
        EOL_TEST = "EOL", "End-of-Line (EOL) Test Failure"
        CUSTOMER_FIELD = "CUSTOMER", "Customer / Field / Warranty"
        INTERNAL_AUDIT = "AUDIT", "Internal / IATF Audit Finding"

    class Severity(models.TextChoices):
        MINOR = "MINOR", "Minor"
        MAJOR = "MAJOR", "Major"
        CRITICAL_SAFETY = "CRITICAL", "Critical / HV Safety / Regulatory"

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        CONTAINED = "CONTAINED", "Containment Active"
        MRB_REVIEW = "MRB", "Material Review Board (MRB)"
        CLOSED = "CLOSED", "Closed"

    ncr_number = models.CharField(max_length=40, unique=True)
    title = models.CharField(max_length=200)
    source = models.CharField(
        max_length=16,
        choices=Source.choices,
        default=Source.IN_PROCESS,
    )
    severity = models.CharField(
        max_length=16,
        choices=Severity.choices,
        default=Severity.MAJOR,
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.OPEN,
    )
    part = models.ForeignKey(
        "stock.Part",
        on_delete=models.PROTECT,
        related_name="ncrs",
    )
    lot = models.ForeignKey(
        "stock.StockLot",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ncrs",
    )
    serialized_item = models.ForeignKey(
        "stock.SerializedItem",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ncrs",
    )
    supplier = models.ForeignKey(
        "stock.Supplier",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ncrs",
    )
    inspection = models.ForeignKey(
        QualityInspection,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ncrs",
    )
    quarantine_order = models.ForeignKey(
        "Inventory_and_Warehouse.QuarantineOrder",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ncrs",
    )
    affected_quantity = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        default=Decimal("1.0000"),
        validators=[MinValueValidator(Decimal("0.0001"))],
    )
    defect_description = models.TextField()
    containment_action = models.TextField(blank=True)
    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="reported_ncrs",
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="owned_ncrs",
    )
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-ncr_number"]

    def __str__(self) -> str:
        return f"{self.ncr_number} - {self.title} [{self.severity} / {self.status}]"


class CAPA8DReport(TimeStampedModel):
    """IATF 16949 Eight Disciplines (8D) Corrective and Preventive Action report."""

    class Status(models.TextChoices):
        D1_D3_CONTAINMENT = "D1_D3", "D1-D3: Team & Containment"
        D4_ROOT_CAUSE = "D4_RCA", "D4: Root Cause Analysis (5-Why / Ishikawa)"
        D5_D6_ACTION = "D5_D6", "D5-D6: Corrective Action Implementation"
        D7_PREVENTION = "D7_PREV", "D7: Systemic Prevention (FMEA / Control Plan Update)"
        VERIFICATION = "VERIFY", "Effectiveness Verification"
        D8_CLOSED = "CLOSED", "D8: Verified & Closed"

    capa_number = models.CharField(max_length=40, unique=True)
    ncr = models.ForeignKey(
        NonConformanceReport,
        on_delete=models.PROTECT,
        related_name="capa_reports",
    )
    is_supplier_scar = models.BooleanField(
        default=False,
        help_text="True if issued as a Supplier Corrective Action Request (SCAR).",
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.D1_D3_CONTAINMENT,
    )
    d1_team_members = models.TextField(
        blank=True,
        help_text="Cross-functional 8D team & champion.",
    )
    d2_problem_statement = models.TextField(
        help_text="5W2H quantified problem description.",
    )
    d3_interim_containment = models.TextField(
        blank=True,
        help_text="Immediate sorting/containment & clean-point VIN/lot.",
    )
    d4_root_cause = models.TextField(
        blank=True,
        help_text="Verified technical & systemic root cause (5-Why / Fishbone).",
    )
    d5_permanent_corrective_action = models.TextField(blank=True)
    d6_implementation_evidence = models.TextField(blank=True)
    d7_preventive_action = models.TextField(
        blank=True,
        help_text="DFMEA/PFMEA, Control Plan, or Work Instruction updates.",
    )
    d8_effectiveness_verification = models.TextField(blank=True)
    lead_engineer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="led_capas",
    )
    due_date = models.DateField()
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="verified_capas",
    )
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "CAPA / 8D report"
        verbose_name_plural = "CAPA / 8D reports"
        ordering = ["-created_at", "-capa_number"]

    def __str__(self) -> str:
        prefix = "SCAR" if self.is_supplier_scar else "8D-CAPA"
        return f"{prefix} {self.capa_number} ({self.ncr.ncr_number}) [{self.status}]"