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


class RegulatoryCertification(TimeStampedModel):
    """Homologation, safety, quality, and environmental standards (UNECE, ISO, IATF, EPA/WLTP)."""

    class Domain(models.TextChoices):
        HOMOLOGATION = "HOMOLOGATION", "Vehicle Type Approval / Homologation (UNECE / FMVSS / WLTP)"
        HV_BATTERY_REG = "BATTERY_REG", "HV Battery Safety & EU Battery Regulation (UN R100 / UN 38.3)"
        QUALITY_SAFETY = "QA_FUNC_SAFE", "Quality & Functional Safety (IATF 16949 / ISO 26262 / ISO 21434)"
        ENVIRONMENTAL_EHS = "ENV_EHS", "Environmental & Occupational Safety (ISO 14001 / ISO 45001)"
        CHEMICAL_REACH = "REACH_ROHS", "Hazardous Substances & End-of-Life (REACH / RoHS / ELV)"

    class Status(models.TextChoices):
        IN_PREPARATION = "PREP", "In Preparation / Testing"
        SUBMITTED = "SUBMITTED", "Submitted to Regulatory Body"
        CERTIFIED = "CERTIFIED", "Certified & Valid"
        EXPIRING_SOON = "EXPIRING", "Renewal / Surveillance Due"
        SUSPENDED = "SUSPENDED", "Suspended / Non-Compliant"
        EXPIRED = "EXPIRED", "Expired"

    certificate_code = models.CharField(max_length=40, unique=True)
    standard_reference = models.CharField(
        max_length=120,
        help_text="e.g., UN ECE R100 Rev.3, ISO 26262:2018, IATF 16949:2016, EU 2023/1542.",
    )
    title = models.CharField(max_length=200)
    domain = models.CharField(
        max_length=16,
        choices=Domain.choices,
        default=Domain.HOMOLOGATION,
    )
    issuing_authority = models.CharField(max_length=160)
    jurisdiction_region = models.CharField(
        max_length=100,
        default="EU / UNECE",
        help_text="e.g., EU / UNECE, North America, GCC, Global.",
    )
    program = models.ForeignKey(
        "Product_Engineering.VehicleProgram",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="regulatory_certifications",
    )
    battery_spec = models.ForeignKey(
        "Battery_Traceability.BatteryChemistrySpec",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="regulatory_certifications",
    )
    issue_date = models.DateField(null=True, blank=True)
    expiry_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.IN_PREPARATION,
    )
    compliance_owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="owned_certifications",
    )
    notes = models.TextField(blank=True)

    class Meta:
        verbose_name = "Regulatory certification"
        verbose_name_plural = "Regulatory certifications"
        ordering = ["expiry_date", "certificate_code"]

    def __str__(self) -> str:
        return f"{self.certificate_code} - {self.standard_reference} [{self.status}]"


class CarbonFootprintRecord(TimeStampedModel):
    """ESG greenhouse gas emissions (Scope 1, 2, 3) & product/battery carbon intensity ledger."""

    class EmissionScope(models.TextChoices):
        SCOPE_1_DIRECT = "SCOPE_1", "Scope 1: Direct Plant & Fleet Emissions"
        SCOPE_2_ENERGY = "SCOPE_2", "Scope 2: Purchased Electricity & Thermal Energy"
        SCOPE_3_SUPPLY = "SCOPE_3_SCM", "Scope 3: Purchased Materials & Cell Supply Chain"
        SCOPE_3_USE = "SCOPE_3_USE", "Scope 3: Vehicle Use-Phase & End-of-Life"
        PRODUCT_LCA = "LCA_UNIT", "Cradle-to-Gate Product / Battery LCA"

    record_code = models.CharField(max_length=40, unique=True)
    emission_scope = models.CharField(
        max_length=16,
        choices=EmissionScope.choices,
        default=EmissionScope.SCOPE_2_ENERGY,
    )
    reporting_period_start = models.DateField()
    reporting_period_end = models.DateField()
    program = models.ForeignKey(
        "Product_Engineering.VehicleProgram",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="carbon_footprint_records",
    )
    battery_spec = models.ForeignKey(
        "Battery_Traceability.BatteryChemistrySpec",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="carbon_footprint_records",
    )
    department = models.ForeignKey(
        "Human_Resources.Department",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="carbon_footprint_records",
    )
    total_co2e_tonnes = models.DecimalField(
        max_digits=14,
        decimal_places=3,
        default=Decimal("0.000"),
        validators=[MinValueValidator(Decimal("0.000"))],
    )
    renewable_energy_share_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("100.00"))],
    )
    carbon_offset_tonnes = models.DecimalField(
        max_digits=14,
        decimal_places=3,
        default=Decimal("0.000"),
        validators=[MinValueValidator(Decimal("0.000"))],
    )
    verification_standard = models.CharField(
        max_length=120,
        blank=True,
        help_text="e.g., GHG Protocol, ISO 14064-1, ISO 14067.",
    )
    is_third_party_verified = models.BooleanField(default=False)
    verified_by_auditor = models.CharField(max_length=160, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        verbose_name = "Carbon footprint record"
        verbose_name_plural = "Carbon footprint records"
        ordering = ["-reporting_period_end", "record_code"]

    @property
    def net_co2e_tonnes(self) -> Decimal:
        return max(self.total_co2e_tonnes - self.carbon_offset_tonnes, Decimal("0.000")).quantize(Decimal("0.001"))

    def __str__(self) -> str:
        return f"{self.record_code} [{self.emission_scope}] - {self.net_co2e_tonnes} tCO2e"


class CriticalMaterialDeclaration(TimeStampedModel):
    """Supplier ESG, conflict minerals, and battery critical raw material traceability declaration."""

    class MineralGroup(models.TextChoices):
        LITHIUM = "LITHIUM", "Lithium (Li)"
        COBALT = "COBALT", "Cobalt (Co)"
        NICKEL = "NICKEL", "Nickel (Ni)"
        NATURAL_GRAPHITE = "GRAPHITE", "Natural Graphite (C)"
        RARE_EARTHS = "RARE_EARTH", "Rare Earth Elements (Nd, Pr, Dy - Motors)"
        CONFLICT_3TG = "3TG", "Conflict Minerals (Tin, Tantalum, Tungsten, Gold)"

    class DueDiligenceStatus(models.TextChoices):
        PENDING = "PENDING", "Pending Supplier Disclosure"
        UNDER_REVIEW = "REVIEW", "Under ESG / Supply Chain Review"
        VERIFIED_CLEAN = "APPROVED", "Verified Responsible Sourcing (IRMA / RMI)"
        HIGH_RISK = "HIGH_RISK", "High Risk / Corrective Plan Required"
        REJECTED = "REJECTED", "Rejected / Non-Compliant"

    declaration_code = models.CharField(max_length=40, unique=True)
    supplier = models.ForeignKey(
        "stock.Supplier",
        on_delete=models.PROTECT,
        related_name="material_declarations",
    )
    part = models.ForeignKey(
        "stock.Part",
        on_delete=models.PROTECT,
        related_name="material_declarations",
    )
    mineral_group = models.CharField(
        max_length=16,
        choices=MineralGroup.choices,
        default=MineralGroup.LITHIUM,
    )
    country_of_origin = models.CharField(max_length=100)
    smelter_or_refiner_name = models.CharField(max_length=180, blank=True)
    recycled_content_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("100.00"))],
    )
    audit_scheme = models.CharField(
        max_length=120,
        blank=True,
        help_text="e.g., RMI RMAP, IRMA, OECD Due Diligence.",
    )
    status = models.CharField(
        max_length=16,
        choices=DueDiligenceStatus.choices,
        default=DueDiligenceStatus.PENDING,
    )
    valid_until = models.DateField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_material_declarations",
    )
    notes = models.TextField(blank=True)

    class Meta:
        verbose_name = "Critical material declaration"
        verbose_name_plural = "Critical material declarations"
        ordering = ["-created_at", "declaration_code"]

    def __str__(self) -> str:
        return f"{self.declaration_code} ({self.supplier.code} / {self.mineral_group}) [{self.status}]"


class ComplianceAudit(TimeStampedModel):
    """Internal, supplier, IATF 16949, EHS, or regulatory compliance audit record."""

    class AuditType(models.TextChoices):
        INTERNAL_QMS = "INT_QMS", "Internal IATF 16949 / ISO 9001 Audit"
        SUPPLIER_ESG_QA = "SUPPLIER", "Supplier Quality & ESG Audit"
        EHS_HV_SAFETY = "EHS_HV", "Plant EHS & High-Voltage Safety Audit"
        REGULATORY_EXT = "REGULATORY", "External Regulatory / Homologation Audit"
        BATTERY_RECYCLING = "EPR_RECYCLE", "Battery EPR & Recycling Compliance Audit"

    class Result(models.TextChoices):
        PLANNED = "PLANNED", "Planned"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        PASSED = "PASSED", "Passed (No Major Findings)"
        CONDITIONAL = "CONDITIONAL", "Conditional (CAPA / NCR Required)"
        FAILED = "FAILED", "Failed"

    audit_code = models.CharField(max_length=40, unique=True)
    title = models.CharField(max_length=200)
    audit_type = models.CharField(
        max_length=16,
        choices=AuditType.choices,
        default=AuditType.INTERNAL_QMS,
    )
    certification = models.ForeignKey(
        RegulatoryCertification,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audits",
    )
    department = models.ForeignKey(
        "Human_Resources.Department",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="compliance_audits",
    )
    supplier = models.ForeignKey(
        "stock.Supplier",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="compliance_audits",
    )
    linked_ncr = models.ForeignKey(
        "Quality_Management.NonConformanceReport",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="compliance_audits",
    )
    audit_date = models.DateField(default=timezone.now)
    lead_auditor_name = models.CharField(max_length=150)
    major_findings_count = models.PositiveIntegerField(default=0)
    minor_findings_count = models.PositiveIntegerField(default=0)
    result = models.CharField(
        max_length=16,
        choices=Result.choices,
        default=Result.PLANNED,
    )
    summary_findings = models.TextField(blank=True)

    class Meta:
        verbose_name = "Compliance audit"
        verbose_name_plural = "Compliance audits"
        ordering = ["-audit_date", "-audit_code"]

    def __str__(self) -> str:
        return f"{self.audit_code} - {self.title} [{self.result}]"


class EHSIncidentReport(TimeStampedModel):
    """Environment, Health & Safety (EHS) incident, near-miss, chemical spill, or HV safety event."""

    class IncidentCategory(models.TextChoices):
        NEAR_MISS = "NEAR_MISS", "Near Miss / Unsafe Condition"
        HV_ELECTRICAL = "HV_ARC", "High-Voltage / Electrical Isolation Event"
        THERMAL_BATTERY = "THERMAL", "Battery Thermal / Off-Gassing Event"
        CHEMICAL_SPILL = "CHEMICAL", "Electrolyte / Coolant / Chemical Spill"
        WORKPLACE_INJURY = "INJURY", "Occupational Injury / First Aid"

    class Severity(models.TextChoices):
        LOW = "LOW", "Low / Near Miss"
        MODERATE = "MODERATE", "Moderate"
        HIGH = "HIGH", "High (Reportable)"
        CRITICAL = "CRITICAL", "Critical / Regulatory Notification Required"

    class Status(models.TextChoices):
        REPORTED = "REPORTED", "Reported"
        INVESTIGATING = "INVESTIGATING", "Root Cause Investigation"
        ACTION_ACTIVE = "ACTION", "Corrective Action Active"
        CLOSED = "CLOSED", "Verified & Closed"

    incident_number = models.CharField(max_length=40, unique=True)
    title = models.CharField(max_length=200)
    category = models.CharField(
        max_length=16,
        choices=IncidentCategory.choices,
        default=IncidentCategory.NEAR_MISS,
    )
    severity = models.CharField(
        max_length=16,
        choices=Severity.choices,
        default=Severity.LOW,
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.REPORTED,
    )
    occurred_at = models.DateTimeField(default=timezone.now)
    department = models.ForeignKey(
        "Human_Resources.Department",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ehs_incidents",
    )
    affected_employee = models.ForeignKey(
        "Human_Resources.Employee",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ehs_incidents",
    )
    battery_unit = models.ForeignKey(
        "Battery_Traceability.BatteryAssetUnit",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ehs_incidents",
    )
    linked_capa = models.ForeignKey(
        "Quality_Management.CAPA8DReport",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ehs_incidents",
    )
    description = models.TextField()
    immediate_containment = models.TextField(blank=True)
    root_cause_and_prevention = models.TextField(blank=True)
    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reported_ehs_incidents",
    )
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "EHS incident report"
        verbose_name_plural = "EHS incident reports"
        ordering = ["-occurred_at", "-incident_number"]

    def __str__(self) -> str:
        return f"{self.incident_number} - {self.title} [{self.severity} / {self.status}]"