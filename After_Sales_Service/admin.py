from django.contrib import admin

# Register your models here.
from django.contrib import admin



from .models import (
    DeliveredVehicleRegistry,
    RecallAndOTACampaign,
    RepairOrder,
    ServiceCenter,
    ServicePartUsage,
    ServiceTicket,
    VehicleCampaignExecution,
    WarrantyClaim,
)


class ServicePartUsageInline(admin.TabularInline):
    model = ServicePartUsage
    extra = 0
    autocomplete_fields = (
        "part",
        "lot",
        "installed_serialized_item",
        "source_location",
        "stock_movement",
    )


class VehicleCampaignExecutionInline(admin.TabularInline):
    model = VehicleCampaignExecution
    extra = 0
    autocomplete_fields = ("vehicle", "repair_order")


@admin.register(ServiceCenter)
class ServiceCenterAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "name",
        "center_type",
        "country",
        "city",
        "hv_certified_bays",
        "spare_parts_warehouse",
        "is_active",
    )
    list_filter = ("center_type", "country", "is_active")
    search_fields = ("code", "name", "city", "country", "email")
    autocomplete_fields = ("spare_parts_warehouse",)


@admin.register(DeliveredVehicleRegistry)
class DeliveredVehicleRegistryAdmin(admin.ModelAdmin):
    list_display = (
        "vin",
        "program",
        "owner",
        "delivery_date",
        "basic_warranty_end_date",
        "hv_battery_warranty_end_date",
        "current_odometer_km",
        "latest_battery_soh_pct",
        "installed_firmware_version",
        "status",
    )
    list_filter = ("status", "program", "delivery_date")
    search_fields = ("vin", "owner__full_name_or_company", "owner__customer_code", "installed_firmware_version")
    autocomplete_fields = ("vehicle_allocation", "unit_build", "program", "owner")


@admin.register(ServiceTicket)
class ServiceTicketAdmin(admin.ModelAdmin):
    list_display = (
        "ticket_number",
        "vehicle",
        "customer",
        "preferred_service_center",
        "channel",
        "priority",
        "status",
        "appointment_datetime",
        "assigned_advisor",
    )
    list_filter = ("channel", "priority", "status", "preferred_service_center")
    search_fields = ("ticket_number", "vehicle__vin", "customer__full_name_or_company", "dtc_fault_codes", "symptom_summary")
    autocomplete_fields = ("vehicle", "customer", "preferred_service_center", "assigned_advisor")


@admin.register(RepairOrder)
class RepairOrderAdmin(admin.ModelAdmin):
    list_display = (
        "ro_number",
        "service_center",
        "vehicle",
        "repair_type",
        "status",
        "odometer_in_km",
        "hv_deenergized_verified",
        "labor_hours",
        "total_labor_cost",
        "opened_at",
    )
    list_filter = ("repair_type", "status", "service_center", "hv_deenergized_verified")
    search_fields = ("ro_number", "vehicle__vin", "service_ticket__ticket_number")
    autocomplete_fields = ("service_center", "vehicle", "service_ticket", "lead_technician")
    inlines = [ServicePartUsageInline]


@admin.register(ServicePartUsage)
class ServicePartUsageAdmin(admin.ModelAdmin):
    list_display = (
        "repair_order",
        "part",
        "lot",
        "installed_serialized_item",
        "removed_serial_number",
        "quantity_used",
        "unit_price",
        "line_total",
        "is_warranty_covered",
    )
    list_filter = ("is_warranty_covered",)
    search_fields = (
        "repair_order__ro_number",
        "part__sku",
        "installed_serialized_item__serial_number",
        "removed_serial_number",
    )
    autocomplete_fields = (
        "repair_order",
        "part",
        "lot",
        "installed_serialized_item",
        "source_location",
        "stock_movement",
    )


@admin.register(WarrantyClaim)
class WarrantyClaimAdmin(admin.ModelAdmin):
    list_display = (
        "claim_number",
        "repair_order",
        "causal_part",
        "responsible_supplier",
        "claimed_parts_amount",
        "claimed_labor_amount",
        "approved_amount",
        "currency",
        "status",
    )
    list_filter = ("status", "currency")
    search_fields = ("claim_number", "repair_order__ro_number", "causal_part__sku", "responsible_supplier__name")
    autocomplete_fields = ("repair_order", "causal_part", "responsible_supplier", "linked_ncr", "reviewed_by")


@admin.register(RecallAndOTACampaign)
class RecallAndOTACampaignAdmin(admin.ModelAdmin):
    list_display = (
        "campaign_code",
        "title",
        "campaign_type",
        "program",
        "target_firmware_version",
        "launch_date",
        "status",
    )
    list_filter = ("campaign_type", "status", "program")
    search_fields = ("campaign_code", "title", "target_firmware_version", "regulatory_reference")
    autocomplete_fields = ("program", "related_eco")
    inlines = [VehicleCampaignExecutionInline]


@admin.register(VehicleCampaignExecution)
class VehicleCampaignExecutionAdmin(admin.ModelAdmin):
    list_display = ("campaign", "vehicle", "repair_order", "status", "completed_at")
    list_filter = ("status", "campaign__campaign_type")
    search_fields = ("campaign__campaign_code", "vehicle__vin", "repair_order__ro_number")
    autocomplete_fields = ("campaign", "vehicle", "repair_order")
    # for excel  creat  files xlsx






from django.http import HttpResponse
from .excel_file import generate_excel_report


def make_excel_export_action(
    *,
    filename: str,
    sheet_name: str,
    columns: list[tuple[str, str]],
):
    @admin.action(description="تصدير المحدد إلى Excel (.xlsx)")
    def export_to_excel(modeladmin, request, queryset):
        headers = [col[0] for col in columns]
        field_names = [col[1] for col in columns]

        rows = []
        for obj in queryset:
            row = []
            for field in field_names:
                val = obj
                for part in field.split("__"):
                    val = getattr(val, part, None) if val is not None else None
                if val is not None and not isinstance(val, (int, float, bool, str)):
                    if type(val).__name__ not in ("date", "datetime", "Decimal"):
                        val = str(val)
                row.append(val)
            rows.append(row)

        excel_buffer = generate_excel_report(
            headers=headers,
            rows=rows,
            sheet_name=sheet_name,
        )

        response = HttpResponse(
            excel_buffer.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = f'attachment; filename="{filename}.xlsx"'
        return response

    export_to_excel.__name__ = f"export_{filename}_excel"
    return export_to_excel
class ServiceCenterAdmin(admin.ModelAdmin):
    # ... الحقول والإعدادات الموجودة لديك مسبقاً ...
    actions = [
        make_excel_export_action(
            filename="service_centers",
            sheet_name="Service Centers",
            columns=[
                ("Code", "code"),
                ("Name", "name"),
                ("Type", "center_type"),
                ("City", "city"),
                ("Active", "is_active"),
            ],
        )
    ]


class RepairOrderAdmin(admin.ModelAdmin):
    # ... الحقول والإعدادات الموجودة لديك مسبقاً ...
    actions = [
        make_excel_export_action(
            filename="repair_orders",
            sheet_name="Repair Orders",
            columns=[
                ("RO #", "ro_number"),
                ("Service Center", "service_center"),
                ("VIN", "vehicle__vin"),
                ("Repair Type", "repair_type"),
                ("Status", "status"),
                ("Odometer In (km)", "odometer_in_km"),
                ("Opened At", "opened_at"),
            ],
        )
    ]