from django.contrib import admin

# Register your models here.
from django.contrib import admin
from .models import (
    DFMEAItem,
    DesignVerificationPlan,
    EngineeringBOM,
    EngineeringBOMLine,
    EngineeringChangeOrder,
    EngineeringChangeRequest,
    EngineeringItem,
    ItemRevision,
    VehiclePlatform,
    VehicleProgram,
    VehicleSystem,
)


class ItemRevisionInline(admin.TabularInline):
    model = ItemRevision
    extra = 1
    fields = (
        "revision_code",
        "status",
        "nominal_mass_kg",
        "material_spec",
        "drawing_number",
        "effective_from",
    )


class EngineeringBOMLineInline(admin.TabularInline):
    model = EngineeringBOMLine
    extra = 1
    autocomplete_fields = ("child_item", "child_revision")


@admin.register(VehiclePlatform)
class VehiclePlatformAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "architecture_voltage_v", "drive_configuration", "is_active")
    list_filter = ("architecture_voltage_v", "is_active")
    search_fields = ("code", "name")


@admin.register(VehicleProgram)
class VehicleProgramAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "name",
        "model_year",
        "platform",
        "phase",
        "target_battery_kwh",
        "target_range_km",
        "sop_target_date",
    )
    list_filter = ("phase", "platform", "model_year")
    search_fields = ("code", "name")
    autocomplete_fields = ("platform", "chief_engineer")


@admin.register(VehicleSystem)
class VehicleSystemAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "parent")
    search_fields = ("code", "name")
    autocomplete_fields = ("parent",)


@admin.register(EngineeringItem)
class EngineeringItemAdmin(admin.ModelAdmin):
    list_display = (
        "engineering_number",
        "name",
        "item_type",
        "system",
        "asil_rating",
        "make_or_buy",
        "part",
        "lead_engineer",
    )
    list_filter = ("item_type", "system", "asil_rating", "make_or_buy")
    search_fields = ("engineering_number", "name", "part__sku")
    autocomplete_fields = ("system", "part", "lead_engineer")
    inlines = [ItemRevisionInline]


@admin.register(ItemRevision)
class ItemRevisionAdmin(admin.ModelAdmin):
    list_display = (
        "item",
        "revision_code",
        "status",
        "nominal_mass_kg",
        "material_spec",
        "drawing_number",
        "effective_from",
    )
    list_filter = ("status", "effective_from")
    search_fields = ("item__engineering_number", "item__name", "revision_code", "drawing_number")
    autocomplete_fields = ("item", "released_by")


@admin.register(EngineeringBOM)
class EngineeringBOMAdmin(admin.ModelAdmin):
    list_display = ("program", "parent_revision", "bom_version", "is_baseline", "created_at")
    list_filter = ("program", "is_baseline")
    search_fields = ("program__code", "parent_revision__item__engineering_number", "bom_version")
    autocomplete_fields = ("program", "parent_revision")
    inlines = [EngineeringBOMLineInline]


@admin.register(EngineeringBOMLine)
class EngineeringBOMLineAdmin(admin.ModelAdmin):
    list_display = (
        "ebom",
        "find_number",
        "child_item",
        "child_revision",
        "quantity",
        "torque_spec_nm",
        "is_optional",
    )
    list_filter = ("is_optional", "ebom__program")
    search_fields = ("child_item__engineering_number", "child_item__name", "reference_designator")
    autocomplete_fields = ("ebom", "child_item", "child_revision")


@admin.register(EngineeringChangeRequest)
class EngineeringChangeRequestAdmin(admin.ModelAdmin):
    list_display = (
        "ecr_number",
        "title",
        "program",
        "reason_category",
        "priority",
        "status",
        "estimated_cost_impact",
        "estimated_weight_impact_kg",
    )
    list_filter = ("status", "priority", "reason_category", "program")
    search_fields = ("ecr_number", "title", "problem_description")
    autocomplete_fields = ("program", "requested_by")
    filter_horizontal = ("affected_items",)


@admin.register(EngineeringChangeOrder)
class EngineeringChangeOrderAdmin(admin.ModelAdmin):
    list_display = (
        "eco_number",
        "title",
        "ecr",
        "status",
        "old_stock_disposition",
        "effectivity_date",
        "effectivity_vin",
        "approved_by",
    )
    list_filter = ("status", "old_stock_disposition", "effectivity_date")
    search_fields = ("eco_number", "title", "effectivity_vin")
    autocomplete_fields = ("ecr", "approved_by")


@admin.register(DesignVerificationPlan)
class DesignVerificationPlanAdmin(admin.ModelAdmin):
    list_display = (
        "test_code",
        "test_name",
        "program",
        "item_revision",
        "standard_reference",
        "status",
        "test_engineer",
        "completed_date",
    )
    list_filter = ("status", "program")
    search_fields = ("test_code", "test_name", "standard_reference")
    autocomplete_fields = ("program", "item_revision", "test_engineer")


@admin.register(DFMEAItem)
class DFMEAItemAdmin(admin.ModelAdmin):
    list_display = (
        "item_revision",
        "potential_failure_mode",
        "severity",
        "occurrence",
        "detection",
        "rpn",
        "is_closed",
        "action_owner",
    )
    list_filter = ("is_closed", "severity")
    search_fields = ("item_revision__item__engineering_number", "potential_failure_mode", "potential_cause")
    autocomplete_fields = ("item_revision", "action_owner")