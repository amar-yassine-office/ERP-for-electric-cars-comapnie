from django.contrib import admin

# Register your models here.
from django.contrib import admin
from .models import (
    DashboardBoard,
    GeneratedReportExecution,
    KPIMetricDefinition,
    KPISnapshot,
    ReportDefinition,
)


class KPIMetricDefinitionInline(admin.TabularInline):
    model = KPIMetricDefinition
    extra = 0


class KPISnapshotInline(admin.TabularInline):
    model = KPISnapshot
    extra = 0
    autocomplete_fields = ("fiscal_period", "cost_center")


class GeneratedReportExecutionInline(admin.TabularInline):
    model = GeneratedReportExecution
    extra = 0
    autocomplete_fields = ("fiscal_period", "requested_by")


@admin.register(ReportDefinition)
class ReportDefinitionAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "domain", "default_format", "query_key", "is_active", "owner")
    list_filter = ("domain", "default_format", "is_active")
    search_fields = ("code", "name", "query_key", "description")
    autocomplete_fields = ("owner",)
    inlines = [GeneratedReportExecutionInline]


@admin.register(DashboardBoard)
class DashboardBoardAdmin(admin.ModelAdmin):
    list_display = ("code", "title", "audience", "department", "is_default", "is_active")
    list_filter = ("audience", "is_default", "is_active", "department")
    search_fields = ("code", "title", "description")
    autocomplete_fields = ("department",)
    inlines = [KPIMetricDefinitionInline]


@admin.register(KPIMetricDefinition)
class KPIMetricDefinitionAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "name",
        "dashboard",
        "unit_label",
        "target_direction",
        "target_value",
        "warning_threshold",
        "critical_threshold",
        "is_active",
    )
    list_filter = ("target_direction", "is_active", "dashboard")
    search_fields = ("code", "name", "unit_label")
    autocomplete_fields = ("dashboard",)
    inlines = [KPISnapshotInline]


@admin.register(KPISnapshot)
class KPISnapshotAdmin(admin.ModelAdmin):
    list_display = (
        "metric",
        "snapshot_date",
        "actual_value",
        "is_breached",
        "fiscal_period",
        "cost_center",
    )
    list_filter = ("is_breached", "snapshot_date", "fiscal_period")
    search_fields = ("metric__code", "metric__name", "notes")
    autocomplete_fields = ("metric", "fiscal_period", "cost_center")


@admin.register(GeneratedReportExecution)
class GeneratedReportExecutionAdmin(admin.ModelAdmin):
    list_display = (
        "report_definition",
        "output_format",
        "status",
        "fiscal_period",
        "row_count",
        "requested_by",
        "created_at",
        "completed_at",
    )
    list_filter = ("output_format", "status", "fiscal_period", "created_at")
    search_fields = ("report_definition__code", "report_definition__name", "file_path")
    autocomplete_fields = ("report_definition", "fiscal_period", "requested_by")