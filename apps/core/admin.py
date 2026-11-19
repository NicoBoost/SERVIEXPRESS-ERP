from django.contrib import admin

from apps.core.models import OutboxEvent
from apps.core.services.outbox_monitoring import get_outbox_status


@admin.register(OutboxEvent)
class OutboxEventAdmin(admin.ModelAdmin):
    change_list_template = "admin/core/outboxevent/change_list.html"
    fields = (
        "event_id",
        "event_type",
        "action",
        "status",
        "aggregate_type",
        "aggregate_id",
        "attempts",
        "last_attempt_at",
        "next_attempt_at",
        "locked_until",
        "delivered_at",
        "last_error_code",
        "occurred_at",
        "created_at",
    )
    list_display = (
        "event_id",
        "event_type_label",
        "action",
        "status_label",
        "attempts",
        "last_attempt_at",
        "delivered_at",
        "last_error_code",
    )
    list_filter = ("event_type", "status", "action")
    search_fields = ("event_id", "action", "aggregate_type", "aggregate_id")
    date_hierarchy = "created_at"
    ordering = ("-created_at",)
    list_per_page = 50
    actions = None
    readonly_fields = fields

    def get_queryset(self, request):
        return super().get_queryset(request).defer(
            "payload",
            "dedupe_key",
            "claim_token",
        )

    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        extra_context["outbox_status"] = get_outbox_status()
        return super().changelist_view(request, extra_context=extra_context)

    @admin.display(description="Tipo de evento")
    def event_type_label(self, obj):
        return obj.get_event_type_display()

    @admin.display(description="Estado")
    def status_label(self, obj):
        return obj.get_status_display()

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
