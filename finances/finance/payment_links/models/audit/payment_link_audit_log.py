from __future__ import annotations

import uuid
from typing import Any

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class PaymentLinkAuditLog(models.Model):
    """
    Records auditable actions performed on a payment link.

    Audit records are append-oriented historical records. They preserve
    the actor, action, affected object, and relevant before-and-after
    information without storing sensitive payment credentials.
    """

    class Action(models.TextChoices):
        CREATED = "created", "Created"
        UPDATED = "updated", "Updated"
        ACTIVATED = "activated", "Activated"
        PAUSED = "paused", "Paused"
        RESUMED = "resumed", "Resumed"
        EXPIRED = "expired", "Expired"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"
        ARCHIVED = "archived", "Archived"
        DELETED = "deleted", "Deleted"
        RESTORED = "restored", "Restored"
        SETTINGS_CHANGED = "settings_changed", "Settings changed"
        ACCESS_POLICY_CHANGED = "access_policy_changed", "Access policy changed"
        CHECKOUT_CONFIGURATION_CHANGED = (
            "checkout_configuration_changed",
            "Checkout configuration changed",
        )
        PAYMENT_METHOD_CHANGED = (
            "payment_method_changed",
            "Payment method changed",
        )
        DESTINATION_CHANGED = "destination_changed", "Destination changed"
        OWNER_CHANGED = "owner_changed", "Owner changed"
        PERMISSION_CHANGED = "permission_changed", "Permission changed"
        OTHER = "other", "Other"

    class ActorType(models.TextChoices):
        USER = "user", "User"
        SYSTEM = "system", "System"
        API = "api", "API"
        WEBHOOK = "webhook", "Webhook"
        ADMIN = "admin", "Administrator"
        OTHER = "other", "Other"

    class Source(models.TextChoices):
        WEB = "web", "Web"
        API = "api", "API"
        ADMIN = "admin", "Admin"
        MOBILE = "mobile", "Mobile"
        WEBHOOK = "webhook", "Webhook"
        SYSTEM = "system", "System"
        OTHER = "other", "Other"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_link = models.ForeignKey(
        "payment_links.PaymentLink",
        on_delete=models.CASCADE,
        related_name="audit_logs",
        help_text="Payment link associated with this audit record.",
    )

    organization_id = models.UUIDField(
        db_index=True,
        help_text="UUID of the organization that owns the payment link.",
    )

    context_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
        help_text="UUID of the platform context associated with the payment link.",
    )

    actor_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
        help_text="UUID of the user or actor responsible for the action.",
    )

    actor_type = models.CharField(
        max_length=20,
        choices=ActorType.choices,
        default=ActorType.USER,
        db_index=True,
    )

    actor_label = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="Non-sensitive display label identifying the actor.",
    )

    action = models.CharField(
        max_length=40,
        choices=Action.choices,
        db_index=True,
    )

    action_label = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="Optional human-readable description of the action.",
    )

    source = models.CharField(
        max_length=20,
        choices=Source.choices,
        default=Source.WEB,
        db_index=True,
    )

    object_type = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text="Type of related object affected by the action.",
    )

    object_id = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text="Identifier of the related object affected by the action.",
    )

    description = models.TextField(
        blank=True,
        default="",
        help_text="Human-readable explanation of the audited action.",
    )

    changes = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Non-sensitive field-level changes represented as structured data."
        ),
    )

    before_state = models.JSONField(
        null=True,
        blank=True,
        help_text="Optional non-sensitive snapshot of the state before the action.",
    )

    after_state = models.JSONField(
        null=True,
        blank=True,
        help_text="Optional non-sensitive snapshot of the state after the action.",
    )

    request_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Correlation identifier for the originating request.",
    )

    correlation_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Identifier connecting related audit operations.",
    )

    ip_address = models.GenericIPAddressField(
        null=True,
        blank=True,
        help_text="IP address associated with the action, when available.",
    )

    user_agent = models.TextField(
        blank=True,
        default="",
        help_text="Client user-agent string associated with the action.",
    )

    request_path = models.CharField(
        max_length=2048,
        blank=True,
        default="",
    )

    http_method = models.CharField(
        max_length=10,
        blank=True,
        default="",
    )

    http_status_code = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
    )

    is_system_generated = models.BooleanField(
        default=False,
        db_index=True,
    )

    is_sensitive = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Indicates that the audit record requires restricted access.",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional non-sensitive audit attributes.",
    )

    occurred_at = models.DateTimeField(
        db_index=True,
        help_text="Timestamp when the audited action occurred.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    class Meta:
        db_table = "finance_payment_link_audit_logs"
        verbose_name = "Payment Link Audit Log"
        verbose_name_plural = "Payment Link Audit Logs"
        ordering = ["-occurred_at", "-created_at"]

        indexes = [
            models.Index(
                fields=["organization_id", "occurred_at"],
                name="plal_org_occurred_idx",
            ),
            models.Index(
                fields=["organization_id", "context_id", "occurred_at"],
                name="plal_org_ctx_occur_idx",
            ),
            models.Index(
                fields=["payment_link", "occurred_at"],
                name="plal_link_occurred_idx",
            ),
            models.Index(
                fields=["organization_id", "actor_id", "occurred_at"],
                name="plal_org_actor_occur_idx",
            ),
            models.Index(
                fields=["organization_id", "action", "occurred_at"],
                name="plal_org_action_occur_idx",
            ),
            models.Index(
                fields=["request_id"],
                name="plal_request_idx",
            ),
            models.Index(
                fields=["correlation_id"],
                name="plal_correlation_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(http_status_code__isnull=True)
                    | Q(http_status_code__gte=100, http_status_code__lte=599)
                ),
                name="plal_http_status_valid",
            ),
        ]

    def __str__(self) -> str:
        return (
            f"{self.get_action_display()} "
            f"for payment link {self.payment_link_id}"
        )

    def clean(self) -> None:
        super().clean()

        errors: dict[str, str] = {}

        if not self.organization_id:
            errors["organization_id"] = (
                "Payment link audit logs must belong to an organization."
            )

        if self.payment_link_id:
            payment_link = getattr(self, "payment_link", None)

            if payment_link is not None:
                if payment_link.organization_id != self.organization_id:
                    errors["organization_id"] = (
                        "The organization must match the payment link owner."
                    )

                if payment_link.context_id != self.context_id:
                    errors["context_id"] = (
                        "The context must match the payment link context."
                    )

        if self.actor_type not in self.ActorType.values:
            errors["actor_type"] = "Unsupported audit actor type."

        if self.source not in self.Source.values:
            errors["source"] = "Unsupported audit source."

        if self.action not in self.Action.values:
            errors["action"] = "Unsupported audit action."

        if not isinstance(self.changes, dict):
            errors["changes"] = "Audit changes must be provided as a dictionary."

        if self.before_state is not None and not isinstance(
            self.before_state,
            dict,
        ):
            errors["before_state"] = (
                "The before state must be a dictionary or null."
            )

        if self.after_state is not None and not isinstance(
            self.after_state,
            dict,
        ):
            errors["after_state"] = (
                "The after state must be a dictionary or null."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = (
                "Audit metadata must be provided as a dictionary."
            )

        if self.http_method:
            normalized_method = self.http_method.strip().upper()

            if (
                not normalized_method.isalpha()
                or len(normalized_method) > 10
                or normalized_method != self.http_method
            ):
                errors["http_method"] = (
                    "HTTP method must contain uppercase alphabetic characters."
                )

        if self.http_status_code is not None and not (
            100 <= self.http_status_code <= 599
        ):
            errors["http_status_code"] = (
                "HTTP status code must be between 100 and 599."
            )

        if self.actor_label and self.actor_label != self.actor_label.strip():
            errors["actor_label"] = (
                "Actor label cannot contain leading or trailing whitespace."
            )

        if self.object_type and self.object_type != self.object_type.strip():
            errors["object_type"] = (
                "Object type cannot contain leading or trailing whitespace."
            )

        if self.object_id and self.object_id != self.object_id.strip():
            errors["object_id"] = (
                "Object identifier cannot contain leading or trailing whitespace."
            )

        if errors:
            raise ValidationError(errors)

    @property
    def has_changes(self) -> bool:
        return bool(self.changes)

    @property
    def has_state_snapshot(self) -> bool:
        return self.before_state is not None or self.after_state is not None

    @property
    def has_actor(self) -> bool:
        return self.actor_id is not None

    @property
    def is_api_action(self) -> bool:
        return self.source == self.Source.API

    @property
    def is_automated_action(self) -> bool:
        return self.actor_type in {
            self.ActorType.SYSTEM,
            self.ActorType.WEBHOOK,
        } or self.is_system_generated

    def get_safe_changes(self) -> dict[str, Any]:
        """
        Return changes while excluding fields commonly containing secrets
        or personal information.
        """
        if not isinstance(self.changes, dict):
            return {}

        excluded_keys = {
            "password",
            "secret",
            "token",
            "access_token",
            "refresh_token",
            "authorization",
            "api_key",
            "private_key",
            "card_number",
            "cvv",
            "cvc",
            "security_code",
        }

        return {
            key: value
            for key, value in self.changes.items()
            if str(key).lower() not in excluded_keys
        }

    def to_dict(self) -> dict[str, Any]:
        """Return a structured audit representation without request secrets."""
        return {
            "id": str(self.pk),
            "payment_link_id": str(self.payment_link_id),
            "organization_id": str(self.organization_id),
            "context_id": (
                str(self.context_id)
                if self.context_id is not None
                else None
            ),
            "actor_id": str(self.actor_id) if self.actor_id else None,
            "actor_type": self.actor_type,
            "actor_label": self.actor_label,
            "action": self.action,
            "action_label": self.action_label or self.get_action_display(),
            "source": self.source,
            "object_type": self.object_type,
            "object_id": self.object_id,
            "description": self.description,
            "changes": self.get_safe_changes(),
            "request_id": str(self.request_id) if self.request_id else None,
            "correlation_id": (
                str(self.correlation_id)
                if self.correlation_id
                else None
            ),
            "http_method": self.http_method,
            "http_status_code": self.http_status_code,
            "is_system_generated": self.is_system_generated,
            "is_sensitive": self.is_sensitive,
            "occurred_at": self.occurred_at,
            "created_at": self.created_at,
        }