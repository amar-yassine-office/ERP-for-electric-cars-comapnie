from django.db import models

# Create your models here.
from decimal import Decimal
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class TimeStampedModel(models.Model):
    """Abstract audit base model."""

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class VehiclePlatform(TimeStampedModel):
    """Core EV skateboard / chassis architecture shared across vehicle models."""

    code = models.CharField(max_length=32, unique=True, help_text="e.g., EVP-800V-GEN1")
    name = models.CharField(max_length=150)
    architecture_voltage_v = models.PositiveIntegerField(
        default=400,
        help_text="Nominal system voltage (e.g., 400V or 800V).",
    )
    drive_configuration = models.CharField(
        max_length=32,
        default="AWD",
        help_text="RWD, FWD, AWD Dual-Motor, Tri-Motor, etc.",
    )
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name} ({self.architecture_voltage_v}V)"


class VehicleProgram(TimeStampedModel):
    """Specific EV vehicle model/program built on a platform (e.g., Sedan, SUV, Van)."""

    class LifecyclePhase(models.TextChoices):
        CONCEPT = "CONCEPT", "Concept / Styling"
        ALPHA_PROTOTYPE = "ALPHA", "Alpha Prototype (Mule)"
        BETA_PROTOTYPE = "BETA", "Beta Prototype (DVT)"
        VALIDATION = "PVT", "Production Validation (PVT)"
        SOP = "SOP", "Start of Production (SOP)"
        EOL = "EOL", "End of Life"

    code = models.CharField(max_length=32, unique=True, help_text="e.g., EV-X1")
    name = models.CharField(max_length=150)
    model_year = models.PositiveIntegerField()
    platform = models.ForeignKey(
        VehiclePlatform,
        on_delete=models.PROTECT,
        related_name="programs",
    )
    phase = models.CharField(
        max_length=16,
        choices=LifecyclePhase.choices,
        default=LifecyclePhase.CONCEPT,
    )
    target_range_km = models.PositiveIntegerField(null=True, blank=True)
    target_battery_kwh = models.DecimalField(
        max_digits=7,
        decimal_places=2,
        null=True,
        blank=True,
    )
    target_curb_weight_kg = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
    )
    chief_engineer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="led_vehicle_programs",
    )
    sop_target_date = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["-model_year", "code"]

    def __str__(self) -> str:
        return f"{self.code} ({self.model_year}) - {self.name}"


class VehicleSystem(TimeStampedModel):
    """Automotive functional subsystem (e.g., HV Battery, E-Powertrain, ADAS, BIW, Thermal)."""

    code = models.CharField(max_length=24, unique=True, help_text="e.g., SYS-HV-BAT, SYS-ADAS")
    name = models.CharField(max_length=120, unique=True)
    parent = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="subsystems",
    )
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class EngineeringItem(TimeStampedModel):
    """PLM master engineering item linking CAD/revisions to physical stock.Part."""

    class ItemType(models.TextChoices):
        ASSEMBLY = "ASSEMBLY", "Assembly / Sub-Assembly"
        COMPONENT = "COMPONENT", "Manufactured Component"
        STANDARD_PART = "STANDARD", "Standard / COTS Part"
        RAW_MATERIAL = "RAW_MAT", "Raw Material"
        FIRMWARE = "FIRMWARE", "Embedded Firmware / Calibration"
        HARNESS = "HARNESS", "Wire Harness"

    class AsilRating(models.TextChoices):
        QM = "QM", "QM (Quality Management)"
        ASIL_A = "ASIL_A", "ASIL A"
        ASIL_B = "ASIL_B", "ASIL B"
        ASIL_C = "ASIL_C", "ASIL C"
        ASIL_D = "ASIL_D", "ASIL D"

    part = models.OneToOneField(
        "stock.Part",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="engineering_item",
        help_text="Linked inventory SKU once released to procurement/warehouse.",
    )
    engineering_number = models.CharField(max_length=64, unique=True)
    name = models.CharField(max_length=200)
    item_type = models.CharField(
        max_length=20,
        choices=ItemType.choices,
        default=ItemType.COMPONENT,
    )
    system = models.ForeignKey(
        VehicleSystem,
        on_delete=models.PROTECT,
        related_name="engineering_items",
    )
    asil_rating = models.CharField(
        max_length=10,
        choices=AsilRating.choices,
        default=AsilRating.QM,
        help_text="ISO 26262 Automotive Safety Integrity Level.",
    )
    make_or_buy = models.CharField(
        max_length=10,
        choices=[("MAKE", "Make In-House"), ("BUY", "Buy from Supplier")],
        default="BUY",
    )
    lead_engineer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="owned_engineering_items",
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["engineering_number"]

    def __str__(self) -> str:
        return f"{self.engineering_number} - {self.name}"


class ItemRevision(TimeStampedModel):
    """Controlled revision lifecycle (A, B, C... or 01, 02...) for an EngineeringItem."""

    class MaturityStatus(models.TextChoices):
        WIP = "WIP", "Work In Progress"
        IN_REVIEW = "IN_REVIEW", "In Design Review"
        RELEASED = "RELEASED", "Released for Build / Production"
        OBSOLETE = "OBSOLETE", "Obsolete / Superseded"

    item = models.ForeignKey(
        EngineeringItem,
        on_delete=models.CASCADE,
        related_name="revisions",
    )
    revision_code = models.CharField(max_length=16, help_text="e.g., A, B, C or 01, 02")
    status = models.CharField(
        max_length=16,
        choices=MaturityStatus.choices,
        default=MaturityStatus.WIP,
    )
    nominal_mass_kg = models.DecimalField(
        max_digits=10,
        decimal_places=4,
        default=Decimal("0.0000"),
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    material_spec = models.CharField(
        max_length=120,
        blank=True,
        help_text="e.g., AlSi10Mg, 6061-T6, PA66-GF30, NMC 811.",
    )
    cad_reference = models.CharField(
        max_length=255,
        blank=True,
        help_text="PDM/CAD file path or assembly ID (CATIA, NX, SolidWorks).",
    )
    drawing_number = models.CharField(max_length=100, blank=True)
    change_summary = models.TextField(blank=True)
    effective_from = models.DateField(null=True, blank=True)
    released_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="released_revisions",
    )
    released_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ("item", "revision_code")
        ordering = ["item__engineering_number", "-revision_code"]

    def __str__(self) -> str:
        return f"{self.item.engineering_number} Rev {self.revision_code} [{self.status}]"


class EngineeringBOM(TimeStampedModel):
    """Engineering Bill of Materials header for a vehicle program or top-level assembly."""

    program = models.ForeignKey(
        VehicleProgram,
        on_delete=models.CASCADE,
        related_name="eboms",
    )
    parent_revision = models.ForeignKey(
        ItemRevision,
        on_delete=models.PROTECT,
        related_name="as_parent_eboms",
        help_text="Top-level vehicle or sub-assembly revision.",
    )
    bom_version = models.CharField(max_length=24, default="1.0")
    is_baseline = models.BooleanField(
        default=False,
        help_text="Marks the frozen eBOM baseline for a build phase (Alpha, Beta, SOP).",
    )
    notes = models.TextField(blank=True)

    class Meta:
        unique_together = ("program", "parent_revision", "bom_version")
        verbose_name = "Engineering BOM"
        verbose_name_plural = "Engineering BOMs"
        ordering = ["program__code", "-bom_version"]

    def __str__(self) -> str:
        return f"eBOM {self.program.code} | {self.parent_revision} (v{self.bom_version})"


class EngineeringBOMLine(TimeStampedModel):
    """Child component line inside an EngineeringBOM."""

    ebom = models.ForeignKey(
        EngineeringBOM,
        on_delete=models.CASCADE,
        related_name="lines",
    )
    find_number = models.PositiveIntegerField(help_text="Balloon / callout number on 2D/3D drawing.")
    child_item = models.ForeignKey(
        EngineeringItem,
        on_delete=models.PROTECT,
        related_name="bom_usages",
    )
    child_revision = models.ForeignKey(
        ItemRevision,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="bom_line_revisions",
        help_text="Pinned revision (leave blank to float to latest released revision).",
    )
    quantity = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        validators=[MinValueValidator(Decimal("0.0001"))],
    )
    reference_designator = models.CharField(
        max_length=120,
        blank=True,
        help_text="PCB or harness connector designator (e.g., U12, J4, HV-BUS-01).",
    )
    torque_spec_nm = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Fastener tightening torque in Nm for assembly instructions.",
    )
    is_optional = models.BooleanField(
        default=False,
        help_text="True for trim-dependent options (e.g., panoramic roof, tow package).",
    )
    notes = models.TextField(blank=True)

    class Meta:
        unique_together = ("ebom", "find_number")
        ordering = ["ebom", "find_number"]

    def __str__(self) -> str:
        return f"#{self.find_number} {self.child_item.engineering_number} x {self.quantity}"


class EngineeringChangeRequest(TimeStampedModel):
    """ECR: Formal proposal to modify an EV part, software calibration, or eBOM."""

    class Priority(models.TextChoices):
        LOW = "LOW", "Low"
        MEDIUM = "MEDIUM", "Medium"
        HIGH = "HIGH", "High"
        SAFETY_STOP = "SAFETY_STOP", "Critical / Safety Stop-Build"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        SUBMITTED = "SUBMITTED", "Submitted for Review"
        UNDER_EVALUATION = "EVALUATING", "Impact Analysis"
        APPROVED = "APPROVED", "Approved (Ready for ECO)"
        REJECTED = "REJECTED", "Rejected"

    ecr_number = models.CharField(max_length=32, unique=True)
    title = models.CharField(max_length=200)
    program = models.ForeignKey(
        VehicleProgram,
        on_delete=models.PROTECT,
        related_name="ecrs",
    )
    reason_category = models.CharField(
        max_length=40,
        default="DESIGN_IMPROVEMENT",
        help_text="SAFETY, COST_REDUCTION, WEIGHT_SAVING, SUPPLIER_CHANGE, DFM, SOFTWARE.",
    )
    priority = models.CharField(
        max_length=16,
        choices=Priority.choices,
        default=Priority.MEDIUM,
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    problem_description = models.TextField()
    proposed_solution = models.TextField()
    estimated_cost_impact = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    estimated_weight_impact_kg = models.DecimalField(
        max_digits=8,
        decimal_places=3,
        default=Decimal("0.000"),
    )
    affected_items = models.ManyToManyField(
        EngineeringItem,
        blank=True,
        related_name="ecrs",
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="submitted_ecrs",
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.ecr_number} - {self.title}"


class EngineeringChangeOrder(TimeStampedModel):
    """ECO: Approved execution order implementing an ECR across revisions, eBOMs, and factory stock."""

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open / Preparing"
        CCB_REVIEW = "CCB_REVIEW", "Change Control Board Review"
        APPROVED = "APPROVED", "Approved for Implementation"
        IMPLEMENTED = "IMPLEMENTED", "Implemented"
        CANCELLED = "CANCELLED", "Cancelled"

    class StockDisposition(models.TextChoices):
        USE_AS_IS = "USE_AS_IS", "Use Existing Stock As-Is"
        REWORK = "REWORK", "Rework Existing Stock"
        SCRAP = "SCRAP", "Scrap / Quarantine Old Revision"
        SERVICE_ONLY = "SERVICE_ONLY", "Divert to Spare Parts / Service"

    eco_number = models.CharField(max_length=32, unique=True)
    ecr = models.OneToOneField(
        EngineeringChangeRequest,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="eco",
    )
    title = models.CharField(max_length=200)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.OPEN,
    )
    old_stock_disposition = models.CharField(
        max_length=20,
        choices=StockDisposition.choices,
        default=StockDisposition.USE_AS_IS,
        help_text="Instructs warehouse/manufacturing what to do with previous-revision inventory.",
    )
    effectivity_date = models.DateField(null=True, blank=True)
    effectivity_vin = models.CharField(
        max_length=32,
        blank=True,
        help_text="Starting chassis/VIN breakpoint where this change takes effect.",
    )
    implementation_notes = models.TextField(blank=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_ecos",
    )
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.eco_number} - {self.title} [{self.status}]"


class DesignVerificationPlan(TimeStampedModel):
    """DVP&R: Engineering validation & homologation test tracking (crash, thermal, HV isolation, EMC)."""

    class TestStatus(models.TextChoices):
        PLANNED = "PLANNED", "Planned"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        PASSED = "PASSED", "Passed"
        FAILED = "FAILED", "Failed"
        WAIVED = "WAIVED", "Waived"

    test_code = models.CharField(max_length=40, unique=True, help_text="e.g., DVP-UN38.3-04")
    program = models.ForeignKey(
        VehicleProgram,
        on_delete=models.CASCADE,
        related_name="dvp_tests",
    )
    item_revision = models.ForeignKey(
        ItemRevision,
        on_delete=models.PROTECT,
        related_name="dvp_tests",
    )
    test_name = models.CharField(max_length=200)
    standard_reference = models.CharField(
        max_length=120,
        blank=True,
        help_text="e.g., UN ECE R100, UN 38.3, ISO 26262, FMVSS 305.",
    )
    acceptance_criteria = models.TextField()
    status = models.CharField(
        max_length=16,
        choices=TestStatus.choices,
        default=TestStatus.PLANNED,
    )
    test_engineer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_dvp_tests",
    )
    completed_date = models.DateField(null=True, blank=True)
    report_reference = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["test_code"]

    def __str__(self) -> str:
        return f"{self.test_code} - {self.test_name} [{self.status}]"


class DFMEAItem(TimeStampedModel):
    """Design Failure Mode and Effects Analysis (AIAG-VDA automotive risk management)."""

    item_revision = models.ForeignKey(
        ItemRevision,
        on_delete=models.CASCADE,
        related_name="dfmea_items",
    )
    function_requirement = models.CharField(max_length=255)
    potential_failure_mode = models.CharField(max_length=255)
    potential_effect = models.TextField()
    potential_cause = models.TextField()
    severity = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(10)],
        help_text="1 (No effect) to 10 (Safety/regulatory hazard without warning).",
    )
    occurrence = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(10)],
        help_text="1 (Remote) to 10 (Almost inevitable).",
    )
    detection = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(10)],
        help_text="1 (Almost certain detection) to 10 (No known control).",
    )
    current_design_controls = models.TextField(blank=True)
    recommended_action = models.TextField(blank=True)
    action_owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="dfmea_actions",
    )
    is_closed = models.BooleanField(default=False)

    class Meta:
        verbose_name = "DFMEA item"
        verbose_name_plural = "DFMEA items"
        ordering = ["-severity", "-occurrence"]

    @property
    def rpn(self) -> int:
        """Risk Priority Number (Severity x Occurrence x Detection)."""
        return self.severity * self.occurrence * self.detection

    def __str__(self) -> str:
        return f"DFMEA ({self.item_revision}) - {self.potential_failure_mode} [RPN {self.rpn}]"