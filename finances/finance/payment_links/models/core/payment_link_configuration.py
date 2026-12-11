from __future__ import annotations

import uuid

from django.core.exceptions import ValidationError
from django.core.validators import MaxLengthValidator
from django.db import models


class PaymentLinkConfiguration(models.Model):
    """
    Stores operational and customer-interaction settings for a payment link.

    Each payment link has at most one configuration. Core payment-link
    properties such as amount, currency, usage limits, and lifecycle status
    remain on PaymentLink. Checkout presentation and notification settings
    are managed by their respective models.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_link = models.OneToOneField(
        "payment_links.PaymentLink",
        on_delete=models.CASCADE,
        related_name="configuration",
        help_text="Payment link whose operational settings are configured.",
    )

    # Customer information collection

    collect_customer_name = models.BooleanField(
        default=True,
        help_text="Whether the checkout process collects the customer's name.",
    )

    require_customer_name = models.BooleanField(
        default=False,
        help_text="Whether providing the customer's name is mandatory.",
    )

    collect_customer_email = models.BooleanField(
        default=True,
        help_text="Whether the checkout process collects the customer's email.",
    )

    require_customer_email = models.BooleanField(
        default=True,
        help_text="Whether providing the customer's email is mandatory.",
    )

    collect_customer_phone = models.BooleanField(
        default=False,
        help_text="Whether the checkout process collects the customer's phone number.",
    )

    require_customer_phone = models.BooleanField(
        default=False,
        help_text="Whether providing the customer's phone number is mandatory.",
    )

    collect_customer_address = models.BooleanField(
        default=False,
        help_text="Whether the checkout process collects the customer's address.",
    )

    require_customer_address = models.BooleanField(
        default=False,
        help_text="Whether providing the customer's address is mandatory.",
    )

    # Checkout behavior

    allow_guest_checkout = models.BooleanField(
        default=True,
        help_text="Whether customers can complete checkout without an account.",
    )

    allow_customer_to_change_amount = models.BooleanField(
        default=False,
        help_text="Whether customers may change the amount before payment.",
    )

    allow_customer_to_change_quantity = models.BooleanField(
        default=False,
        help_text="Whether customers may change the purchase quantity.",
    )

    require_terms_acceptance = models.BooleanField(
        default=False,
        help_text="Whether customers must accept the configured terms before payment.",
    )

    terms_and_conditions_url = models.URLField(
        max_length=2048,
        blank=True,
        default="",
        help_text="URL containing the terms and conditions applicable to checkout.",
    )

    terms_and_conditions_text = models.TextField(
        blank=True,
        default="",
        validators=[MaxLengthValidator(10000)],
        help_text="Terms and conditions displayed during checkout.",
    )

    # Post-checkout navigation

    redirect_after_success = models.BooleanField(
        default=False,
        help_text="Whether customers are redirected after successful payment.",
    )

    success_redirect_url = models.URLField(
        max_length=2048,
        blank=True,
        default="",
        help_text="Destination URL after successful payment.",
    )

    redirect_after_failure = models.BooleanField(
        default=False,
        help_text="Whether customers are redirected after failed payment.",
    )

    failure_redirect_url = models.URLField(
        max_length=2048,
        blank=True,
        default="",
        help_text="Destination URL after failed payment.",
    )

    redirect_after_cancellation = models.BooleanField(
        default=False,
        help_text="Whether customers are redirected after cancelling checkout.",
    )

    cancellation_redirect_url = models.URLField(
        max_length=2048,
        blank=True,
        default="",
        help_text="Destination URL after checkout cancellation.",
    )

    success_message = models.CharField(
        max_length=500,
        blank=True,
        default="",
        help_text="Optional confirmation message displayed after successful payment.",
    )

    failure_message = models.CharField(
        max_length=500,
        blank=True,
        default="",
        help_text="Optional message displayed when payment fails.",
    )

    # Payment interaction

    allow_payment_retry = models.BooleanField(
        default=True,
        help_text="Whether customers may retry checkout after a failed payment.",
    )

    max_payment_attempts = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text="Maximum payment attempts allowed per checkout session. Null means unlimited.",
    )

    allow_multiple_payment_methods = models.BooleanField(
        default=True,
        help_text="Whether customers may select from multiple available payment methods.",
    )

    # Additional configuration

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional structured application-specific configuration.",
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text="Whether this configuration is enabled for its payment link.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_link_configurations"

        verbose_name = "Payment Link Configuration"
        verbose_name_plural = "Payment Link Configurations"

        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=["is_active", "created_at"],
                name="plc_active_created_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(max_payment_attempts__isnull=True)
                    | models.Q(max_payment_attempts__gte=1)
                ),
                name="plc_attempts_positive",
            ),
        ]

    def __str__(self) -> str:
        return f"Configuration for payment link {self.payment_link_id}"

    def clean(self) -> None:
        super().clean()

        errors = {}

        required_collection_fields = (
            (
                "require_customer_name",
                "collect_customer_name",
                "Customer name cannot be required when name collection is disabled.",
            ),
            (
                "require_customer_email",
                "collect_customer_email",
                "Customer email cannot be required when email collection is disabled.",
            ),
            (
                "require_customer_phone",
                "collect_customer_phone",
                "Customer phone cannot be required when phone collection is disabled.",
            ),
            (
                "require_customer_address",
                "collect_customer_address",
                "Customer address cannot be required when address collection is disabled.",
            ),
        )

        for required_field, collection_field, message in required_collection_fields:
            if getattr(self, required_field) and not getattr(self, collection_field):
                errors[required_field] = message

        if self.redirect_after_success and not self.success_redirect_url:
            errors["success_redirect_url"] = (
                "A success redirect URL is required when success redirection is enabled."
            )

        if self.redirect_after_failure and not self.failure_redirect_url:
            errors["failure_redirect_url"] = (
                "A failure redirect URL is required when failure redirection is enabled."
            )

        if (
            self.redirect_after_cancellation
            and not self.cancellation_redirect_url
        ):
            errors["cancellation_redirect_url"] = (
                "A cancellation redirect URL is required when cancellation redirection is enabled."
            )

        if self.require_terms_acceptance and not (
            self.terms_and_conditions_url or self.terms_and_conditions_text.strip()
        ):
            errors["require_terms_acceptance"] = (
                "Terms and conditions text or URL must be provided when acceptance is required."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = (
                "Configuration metadata must be a dictionary."
            )

        if errors:
            raise ValidationError(errors)

    @property
    def has_customer_information_requirements(self) -> bool:
        return any(
            (
                self.require_customer_name,
                self.require_customer_email,
                self.require_customer_phone,
                self.require_customer_address,
            )
        )

    @property
    def has_redirect_configuration(self) -> bool:
        return any(
            (
                self.redirect_after_success,
                self.redirect_after_failure,
                self.redirect_after_cancellation,
            )
        )

    @property
    def requires_terms_acceptance(self) -> bool:
        return self.require_terms_acceptance

    @property
    def permits_guest_checkout(self) -> bool:
        return self.allow_guest_checkout

    def get_redirect_url(self, outcome: str) -> str | None:
        """
        Return the configured redirect URL for a checkout outcome.

        Supported outcomes are success, failure, and cancellation.
        Returns None when redirection is disabled or no URL is configured.
        """
        redirect_configuration = {
            "success": (
                self.redirect_after_success,
                self.success_redirect_url,
            ),
            "failure": (
                self.redirect_after_failure,
                self.failure_redirect_url,
            ),
            "cancellation": (
                self.redirect_after_cancellation,
                self.cancellation_redirect_url,
            ),
        }

        if outcome not in redirect_configuration:
            raise ValueError(
                "Unsupported checkout outcome. "
                "Expected success, failure, or cancellation."
            )

        enabled, url = redirect_configuration[outcome]

        if not enabled or not url:
            return None

        return url