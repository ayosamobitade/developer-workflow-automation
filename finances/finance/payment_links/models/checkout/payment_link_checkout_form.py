import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class PaymentLinkCheckoutForm(models.Model):
    """
    Configurable form associated with a payment link checkout.

    The form defines customer information collection settings and serves as
    the parent container for individual checkout fields.
    """

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        INACTIVE = "INACTIVE", "Inactive"
        ARCHIVED = "ARCHIVED", "Archived"

    class Layout(models.TextChoices):
        SINGLE_COLUMN = "SINGLE_COLUMN", "Single column"
        TWO_COLUMN = "TWO_COLUMN", "Two columns"

    class SubmissionMode(models.TextChoices):
        INLINE = "INLINE", "Inline checkout"
        MULTI_STEP = "MULTI_STEP", "Multi-step form"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    checkout = models.OneToOneField(
        "payment_links.PaymentLinkCheckout",
        on_delete=models.CASCADE,
        related_name="form",
    )

    organization_id = models.UUIDField(
        db_index=True,
    )

    context_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
    )

    name = models.CharField(
        max_length=160,
        default="Checkout form",
    )

    description = models.TextField(
        blank=True,
        default="",
    )

    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
    )

    is_enabled = models.BooleanField(
        default=True,
        db_index=True,
    )

    is_required = models.BooleanField(
        default=False,
    )

    layout = models.CharField(
        max_length=20,
        choices=Layout.choices,
        default=Layout.SINGLE_COLUMN,
    )

    submission_mode = models.CharField(
        max_length=12,
        choices=SubmissionMode.choices,
        default=SubmissionMode.INLINE,
    )

    submit_button_label = models.CharField(
        max_length=80,
        default="Continue to payment",
    )

    success_message = models.CharField(
        max_length=500,
        blank=True,
        default="",
    )

    show_progress_indicator = models.BooleanField(
        default=True,
    )

    allow_customer_to_edit = models.BooleanField(
        default=True,
    )

    validate_on_blur = models.BooleanField(
        default=True,
    )

    validate_on_submit = models.BooleanField(
        default=True,
    )

    settings = models.JSONField(
        default=dict,
        blank=True,
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_link_checkout_forms"
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["organization_id", "status"],
                name="plcfm_org_status_idx",
            ),
            models.Index(
                fields=["organization_id", "context_id", "status"],
                name="plcfm_org_ctx_status_idx",
            ),
            models.Index(
                fields=["organization_id", "is_enabled"],
                name="plcfm_org_enabled_idx",
            ),
            models.Index(
                fields=["checkout", "status"],
                name="plcfm_checkout_status_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~Q(name=""),
                name="plcfm_name_not_empty",
            ),
            models.CheckConstraint(
                condition=~Q(submit_button_label=""),
                name="plcfm_submit_label_not_empty",
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.checkout_id})"

    def clean(self):
        super().clean()

        errors = {}

        if not self.checkout_id:
            errors["checkout"] = "A payment link checkout is required."
        else:
            checkout = self.checkout

            if self.organization_id and (
                self.organization_id != checkout.organization_id
            ):
                errors["organization_id"] = (
                    "The organization must match the associated checkout."
                )

            if self.context_id != checkout.context_id:
                errors["context_id"] = (
                    "The context must match the associated checkout."
                )

        if self.status not in self.Status.values:
            errors["status"] = "Select a valid form status."

        if self.layout not in self.Layout.values:
            errors["layout"] = "Select a valid form layout."

        if self.submission_mode not in self.SubmissionMode.values:
            errors["submission_mode"] = (
                "Select a valid form submission mode."
            )

        if not isinstance(self.settings, dict):
            errors["settings"] = "Settings must be a valid JSON object."

        if not isinstance(self.metadata, dict):
            errors["metadata"] = "Metadata must be a valid JSON object."

        for field_name in (
            "name",
            "submit_button_label",
            "success_message",
        ):
            value = getattr(self, field_name, "")
            if value != value.strip():
                errors[field_name] = (
                    "This value must not contain leading or trailing whitespace."
                )

        if not self.name.strip():
            errors["name"] = "A form name is required."

        if not self.submit_button_label.strip():
            errors["submit_button_label"] = (
                "A submit button label is required."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.checkout_id:
            self.organization_id = self.checkout.organization_id
            self.context_id = self.checkout.context_id

        if self.settings is None:
            self.settings = {}

        if self.metadata is None:
            self.metadata = {}

        super().save(*args, **kwargs)

    @property
    def is_active(self):
        return (
            self.is_enabled
            and self.status == self.Status.ACTIVE
        )

    @property
    def is_multi_step(self):
        return self.submission_mode == self.SubmissionMode.MULTI_STEP

    @property
    def has_fields(self):
        return self.fields.exists()

    def get_fields(self, include_inactive=False):
        queryset = self.fields.all()

        if not include_inactive:
            queryset = queryset.filter(
                status="ACTIVE",
                is_visible=True,
            )

        return queryset.order_by("position", "created_at")

    def get_required_fields(self):
        return self.fields.filter(
            status="ACTIVE",
            is_visible=True,
            is_required=True,
        ).order_by("position", "created_at")

    def get_form_settings(self):
        return {
            "id": str(self.pk),
            "name": self.name,
            "description": self.description,
            "status": self.status,
            "enabled": self.is_enabled,
            "required": self.is_required,
            "layout": self.layout,
            "submission_mode": self.submission_mode,
            "submit_button_label": self.submit_button_label,
            "success_message": self.success_message,
            "show_progress_indicator": self.show_progress_indicator,
            "allow_customer_to_edit": self.allow_customer_to_edit,
            "validate_on_blur": self.validate_on_blur,
            "validate_on_submit": self.validate_on_submit,
            "settings": dict(self.settings or {}),
        }

    def can_accept_submissions(self):
        if not self.is_active:
            return False

        if not self.checkout_id:
            return False

        return self.checkout.is_available()