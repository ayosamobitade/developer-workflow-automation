import uuid

from django.core.exceptions import ValidationError
from django.db import models


class AlternativePaymentMethodDetails(models.Model):
    """
    Stores supplementary customer-action details for alternative payment
    methods.

    The central PaymentMethod model remains the source of truth for
    payment method classification, provider association, ownership,
    verification, and lifecycle status.

    Instrument-specific data belongs in the dedicated digital wallet,
    direct debit, USSD, and virtual account models. Provider tokens and
    external references belong in the provider reference model.

    This model stores only supplementary information needed to guide
    customers through alternative payment flows. It must not contain
    payment credentials, PINs, passwords, authentication secrets, or
    other sensitive financial data.
    """

    class CustomerActionType(models.TextChoices):
        NONE = "NONE", "No Customer Action"
        REDIRECT = "REDIRECT", "Redirect"
        AUTHORIZATION = "AUTHORIZATION", "Authorization"
        CONFIRMATION = "CONFIRMATION", "Confirmation"
        USSD = "USSD", "USSD Interaction"
        OTHER = "OTHER", "Other"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_method = models.OneToOneField(
        "core_payment_method.PaymentMethod",
        on_delete=models.CASCADE,
        related_name="alternative_details",
        help_text=(
            "Central payment method record extended by these "
            "alternative payment details."
        ),
    )

    customer_action_type = models.CharField(
        max_length=20,
        choices=CustomerActionType.choices,
        default=CustomerActionType.NONE,
        db_index=True,
    )

    requires_customer_action = models.BooleanField(
        default=False,
        help_text=(
            "Indicates whether the customer must complete an additional "
            "step before the alternative payment method can be used."
        ),
    )

    customer_action_instructions = models.TextField(
        blank=True,
        help_text=(
            "Non-sensitive instructions explaining the additional "
            "customer action required."
        ),
    )

    customer_action_label = models.CharField(
        max_length=120,
        blank=True,
        help_text=(
            "Short customer-facing label describing the required action."
        ),
    )

    country_code = models.CharField(
        max_length=2,
        blank=True,
        help_text="ISO 3166-1 alpha-2 country code, when applicable.",
    )

    currency_code = models.CharField(
        max_length=3,
        blank=True,
        help_text="ISO 4217 currency code, when applicable.",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Additional non-sensitive information required by the "
            "alternative payment flow. Do not store credentials, "
            "provider secrets, PINs, passwords, or authentication data."
        ),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_alternative_payment_method_details"
        verbose_name = "Alternative Payment Method Details"
        verbose_name_plural = "Alternative Payment Method Details"
        ordering = ("-created_at",)
        indexes = [
            models.Index(
                fields=["customer_action_type", "requires_customer_action"],
                name="apmd_action_required_idx",
            ),
            models.Index(
                fields=["country_code", "currency_code"],
                name="apmd_country_currency_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(requires_customer_action=True)
                    | models.Q(customer_action_type="NONE")
                ),
                name="apmd_action_type_consistent",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(country_code="")
                    | models.Q(country_code__regex=r"^[A-Z]{2}$")
                ),
                name="apmd_country_code_format",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(currency_code="")
                    | models.Q(currency_code__regex=r"^[A-Z]{3}$")
                ),
                name="apmd_currency_code_format",
            ),
        ]

    def clean(self):
        super().clean()

        if self.requires_customer_action:
            if self.customer_action_type == self.CustomerActionType.NONE:
                raise ValidationError(
                    {
                        "customer_action_type": (
                            "Select a customer action type when "
                            "customer action is required."
                        )
                    }
                )

        elif self.customer_action_type != self.CustomerActionType.NONE:
            raise ValidationError(
                {
                    "customer_action_type": (
                        "Customer action type must be NONE when no "
                        "customer action is required."
                    )
                }
            )

        if self.country_code:
            self.country_code = self.country_code.upper()

        if self.currency_code:
            self.currency_code = self.currency_code.upper()

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def has_customer_action(self):
        """
        Indicates whether an additional customer action is configured.
        """
        return (
            self.requires_customer_action
            and self.customer_action_type != self.CustomerActionType.NONE
        )

    def __str__(self):
        return (
            f"Alternative details for payment method "
            f"{self.payment_method_id}"
        )