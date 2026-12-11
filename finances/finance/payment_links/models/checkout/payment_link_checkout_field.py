import uuid

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q


class PaymentLinkCheckoutField(models.Model):
    """
    Defines a configurable customer-input field for a payment link checkout.

    Fields belong to a checkout form and control the information collected
    from customers during checkout. They contain presentation and validation
    configuration only; submitted values belong to checkout submissions.
    """

    class FieldType(models.TextChoices):
        TEXT = "TEXT", "Text"
        TEXTAREA = "TEXTAREA", "Multiline text"
        EMAIL = "EMAIL", "Email"
        PHONE = "PHONE", "Phone number"
        NUMBER = "NUMBER", "Number"
        DATE = "DATE", "Date"
        DATETIME = "DATETIME", "Date and time"
        SELECT = "SELECT", "Dropdown selection"
        RADIO = "RADIO", "Radio selection"
        CHECKBOX = "CHECKBOX", "Checkbox"
        MULTI_SELECT = "MULTI_SELECT", "Multiple selection"
        FILE = "FILE", "File upload"
        URL = "URL", "Website URL"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        INACTIVE = "INACTIVE", "Inactive"
        ARCHIVED = "ARCHIVED", "Archived"

    class Width(models.TextChoices):
        FULL = "FULL", "Full width"
        HALF = "HALF", "Half width"
        THIRD = "THIRD", "One third"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    form = models.ForeignKey(
        "payment_links.PaymentLinkCheckoutForm",
        on_delete=models.CASCADE,
        related_name="fields",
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
        max_length=120,
    )

    label = models.CharField(
        max_length=160,
    )

    field_key = models.SlugField(
        max_length=120,
    )

    field_type = models.CharField(
        max_length=20,
        choices=FieldType.choices,
        default=FieldType.TEXT,
    )

    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
    )

    placeholder = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    help_text = models.CharField(
        max_length=500,
        blank=True,
        default="",
    )

    default_value = models.TextField(
        blank=True,
        default="",
    )

    is_required = models.BooleanField(
        default=False,
    )

    is_visible = models.BooleanField(
        default=True,
    )

    is_read_only = models.BooleanField(
        default=False,
    )

    is_customer_editable = models.BooleanField(
        default=True,
    )

    width = models.CharField(
        max_length=10,
        choices=Width.choices,
        default=Width.FULL,
    )

    position = models.PositiveIntegerField(
        default=0,
        db_index=True,
    )

    min_length = models.PositiveIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(10000)],
    )

    max_length = models.PositiveIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(10000)],
    )

    minimum_value = models.DecimalField(
        max_digits=18,
        decimal_places=4,
        null=True,
        blank=True,
    )

    maximum_value = models.DecimalField(
        max_digits=18,
        decimal_places=4,
        null=True,
        blank=True,
    )

    allowed_extensions = models.JSONField(
        default=list,
        blank=True,
    )

    max_file_size_mb = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(100)],
    )

    options = models.JSONField(
        default=list,
        blank=True,
    )

    validation_rules = models.JSONField(
        default=dict,
        blank=True,
    )

    conditional_rules = models.JSONField(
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
        db_table = "finance_payment_link_checkout_fields"
        ordering = ["position", "created_at"]
        indexes = [
            models.Index(
                fields=["form", "status", "position"],
                name="plcf_form_status_pos_idx",
            ),
            models.Index(
                fields=["organization_id", "status"],
                name="plcf_org_status_idx",
            ),
            models.Index(
                fields=["organization_id", "context_id", "status"],
                name="plcf_org_ctx_status_idx",
            ),
            models.Index(
                fields=["form", "field_key"],
                name="plcf_form_key_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["form", "field_key"],
                name="plcf_form_field_key_uniq",
            ),
            models.CheckConstraint(
                condition=(
                    Q(min_length__isnull=True)
                    | Q(max_length__isnull=True)
                    | Q(min_length__lte=models.F("max_length"))
                ),
                name="plcf_length_range_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(minimum_value__isnull=True)
                    | Q(maximum_value__isnull=True)
                    | Q(minimum_value__lte=models.F("maximum_value"))
                ),
                name="plcf_value_range_valid",
            ),
        ]

    def __str__(self):
        return f"{self.label} ({self.field_key})"

    def clean(self):
        super().clean()

        errors = {}

        if not self.form_id:
            errors["form"] = "A checkout form is required."
        else:
            form = self.form

            if self.organization_id and (
                self.organization_id != form.organization_id
            ):
                errors["organization_id"] = (
                    "The organization must match the associated checkout form."
                )

            if self.context_id != form.context_id:
                errors["context_id"] = (
                    "The context must match the associated checkout form."
                )

        choice_fields = {
            "field_type": self.FieldType.values,
            "status": self.Status.values,
            "width": self.Width.values,
        }

        for field_name, allowed_values in choice_fields.items():
            if getattr(self, field_name) not in allowed_values:
                errors[field_name] = "Select a valid option."

        if self.min_length is not None and self.max_length is not None:
            if self.min_length > self.max_length:
                errors["max_length"] = (
                    "Maximum length must be greater than or equal to minimum length."
                )

        if (
            self.minimum_value is not None
            and self.maximum_value is not None
            and self.minimum_value > self.maximum_value
        ):
            errors["maximum_value"] = (
                "Maximum value must be greater than or equal to minimum value."
            )

        if self.is_required and self.default_value == "":
            if self.field_type in {
                self.FieldType.SELECT,
                self.FieldType.RADIO,
                self.FieldType.MULTI_SELECT,
            } and not self.options:
                errors["options"] = (
                    "Selection fields must define at least one option."
                )

        if self.field_type in {
            self.FieldType.SELECT,
            self.FieldType.RADIO,
            self.FieldType.MULTI_SELECT,
        }:
            if not isinstance(self.options, list):
                errors["options"] = "Options must be a valid JSON list."
            elif not self.options:
                errors["options"] = (
                    "At least one option is required for selection fields."
                )
            else:
                seen_values = set()

                for option in self.options:
                    if not isinstance(option, dict):
                        errors["options"] = (
                            "Each option must be a JSON object."
                        )
                        break

                    value = option.get("value")
                    label = option.get("label")

                    if not isinstance(value, str) or not value.strip():
                        errors["options"] = (
                            "Each option must have a non-empty string value."
                        )
                        break

                    if not isinstance(label, str) or not label.strip():
                        errors["options"] = (
                            "Each option must have a non-empty string label."
                        )
                        break

                    if value in seen_values:
                        errors["options"] = (
                            "Option values must be unique within a field."
                        )
                        break

                    seen_values.add(value)
        elif self.options not in (None, []):
            if not isinstance(self.options, list):
                errors["options"] = "Options must be a valid JSON list."

        if self.field_type == self.FieldType.FILE:
            if not isinstance(self.allowed_extensions, list):
                errors["allowed_extensions"] = (
                    "Allowed extensions must be a valid JSON list."
                )
            else:
                for extension in self.allowed_extensions:
                    if (
                        not isinstance(extension, str)
                        or not extension.strip()
                        or "/" in extension
                        or "\\" in extension
                    ):
                        errors["allowed_extensions"] = (
                            "Each allowed extension must be a non-empty "
                            "file extension."
                        )
                        break

            if (
                self.max_file_size_mb is not None
                and not 1 <= self.max_file_size_mb <= 100
            ):
                errors["max_file_size_mb"] = (
                    "Maximum file size must be between 1 and 100 MB."
                )

        if not isinstance(self.validation_rules, dict):
            errors["validation_rules"] = (
                "Validation rules must be a valid JSON object."
            )

        if not isinstance(self.conditional_rules, dict):
            errors["conditional_rules"] = (
                "Conditional rules must be a valid JSON object."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = "Metadata must be a valid JSON object."

        for field_name in (
            "name",
            "label",
            "field_key",
            "placeholder",
            "help_text",
        ):
            value = getattr(self, field_name, "")
            if value != value.strip():
                errors[field_name] = (
                    "This value must not contain leading or trailing whitespace."
                )

        if self.is_read_only and self.is_customer_editable:
            errors["is_customer_editable"] = (
                "A read-only field cannot be customer editable."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.form_id:
            self.organization_id = self.form.organization_id
            self.context_id = self.form.context_id

        if self.options is None:
            self.options = []

        if self.allowed_extensions is None:
            self.allowed_extensions = []

        if self.validation_rules is None:
            self.validation_rules = {}

        if self.conditional_rules is None:
            self.conditional_rules = {}

        if self.metadata is None:
            self.metadata = {}

        super().save(*args, **kwargs)

    @property
    def is_active(self):
        return self.status == self.Status.ACTIVE

    @property
    def is_selection_field(self):
        return self.field_type in {
            self.FieldType.SELECT,
            self.FieldType.RADIO,
            self.FieldType.MULTI_SELECT,
        }

    @property
    def supports_options(self):
        return self.is_selection_field

    @property
    def supports_file_upload(self):
        return self.field_type == self.FieldType.FILE

    @property
    def has_length_constraints(self):
        return self.min_length is not None or self.max_length is not None

    @property
    def has_value_constraints(self):
        return (
            self.minimum_value is not None
            or self.maximum_value is not None
        )

    def get_options(self):
        if not self.is_selection_field:
            return []

        return list(self.options or [])

    def get_validation_settings(self):
        return {
            "required": self.is_required,
            "min_length": self.min_length,
            "max_length": self.max_length,
            "minimum_value": self.minimum_value,
            "maximum_value": self.maximum_value,
            "rules": dict(self.validation_rules or {}),
        }

    def get_file_settings(self):
        if not self.supports_file_upload:
            return None

        return {
            "allowed_extensions": list(self.allowed_extensions or []),
            "max_file_size_mb": self.max_file_size_mb,
        }

    def get_field_settings(self):
        return {
            "id": str(self.pk),
            "name": self.name,
            "key": self.field_key,
            "label": self.label,
            "type": self.field_type,
            "placeholder": self.placeholder,
            "help_text": self.help_text,
            "default_value": self.default_value,
            "required": self.is_required,
            "visible": self.is_visible,
            "read_only": self.is_read_only,
            "customer_editable": self.is_customer_editable,
            "width": self.width,
            "position": self.position,
            "options": self.get_options(),
            "validation": self.get_validation_settings(),
            "file": self.get_file_settings(),
            "conditional_rules": dict(self.conditional_rules or {}),
        }