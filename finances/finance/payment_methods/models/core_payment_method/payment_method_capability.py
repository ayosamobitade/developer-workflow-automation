import uuid

from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models


class PaymentMethodCapability(models.Model):
    """
    Defines a capability that may be supported by a payment method type.

    Capabilities describe individual features or operations available to a
    payment instrument type, such as refunds, recurring payments, tokenization,
    authorization, payment capture, or partial payments.

    Each capability belongs to a PaymentMethodType. Multiple capabilities
    can be associated with the same payment method type.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_method_type = models.ForeignKey(
        "core_payment_method.PaymentMethodType",
        on_delete=models.CASCADE,
        related_name="capabilities",
        help_text="Payment method type to which this capability belongs.",
    )

    name = models.CharField(
        max_length=100,
        help_text="Human-readable name of the capability.",
    )

    code = models.CharField(
        max_length=50,
        validators=[
            RegexValidator(
                regex=r"^[a-z][a-z0-9_]*$",
                message=(
                    "Capability code must start with a lowercase letter "
                    "and contain only lowercase letters, numbers, "
                    "and underscores."
                ),
            )
        ],
        help_text="Unique machine-readable identifier within the payment method type.",
    )

    description = models.TextField(
        blank=True,
        help_text="Description of what the capability provides.",
    )

    is_supported = models.BooleanField(
        default=True,
        db_index=True,
        help_text="Whether this payment method type supports the capability.",
    )

    is_required = models.BooleanField(
        default=False,
        help_text=(
            "Whether this capability is required when using the payment "
            "method type."
        ),
    )

    configuration = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Optional capability-specific configuration and supported "
            "parameters."
        ),
    )

    display_order = models.PositiveSmallIntegerField(
        default=0,
        help_text="Order in which the capability should be displayed.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_method_capabilities"
        verbose_name = "Payment Method Capability"
        verbose_name_plural = "Payment Method Capabilities"
        ordering = (
            "payment_method_type__category__display_order",
            "payment_method_type__display_order",
            "display_order",
            "name",
        )
        indexes = [
            models.Index(
                fields=["payment_method_type", "is_supported"],
                name="pmcap_type_supported_idx",
            ),
            models.Index(
                fields=["payment_method_type", "display_order"],
                name="pmcap_type_order_idx",
            ),
            models.Index(
                fields=["is_supported", "is_required"],
                name="pmcap_supported_req_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["payment_method_type", "code"],
                name="pmcap_type_code_unique",
            ),
            models.UniqueConstraint(
                fields=["payment_method_type", "name"],
                name="pmcap_type_name_unique",
            ),
            models.CheckConstraint(
                condition=models.Q(display_order__gte=0),
                name="pmcap_display_order_gte_0",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if self.configuration is not None and not isinstance(
            self.configuration,
            dict,
        ):
            errors["configuration"] = (
                "Capability configuration must be a JSON object."
            )

        if self.code:
            normalized_code = self.code.strip()

            if normalized_code != self.code:
                errors["code"] = (
                    "Capability code must not contain leading or trailing "
                    "whitespace."
                )

        if self.name:
            normalized_name = self.name.strip()

            if normalized_name != self.name:
                errors["name"] = (
                    "Capability name must not contain leading or trailing "
                    "whitespace."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f"{self.payment_method_type}: "
            f"{self.name} ({self.code})"
        )

    @property
    def is_available(self):
        """
        Return whether this capability is currently available.

        This property represents the capability's configured support state.
        It does not determine whether a particular payment transaction is
        eligible to use the capability.
        """
        return self.is_supported