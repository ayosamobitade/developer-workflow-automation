import uuid

from django.db import models


class PaymentProvider(models.Model):
    """
    Represents a payment service provider integrated with the platform.

    This model stores the provider's public identity, availability, and
    supported operating environments. Provider-specific credentials,
    configurations, API interactions, and account relationships are managed
    by their respective payment-provider domains.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    name = models.CharField(
        max_length=255,
        unique=True,
        help_text="Display name of the payment provider.",
    )

    code = models.SlugField(
        max_length=100,
        unique=True,
        help_text="Unique identifier used to reference the payment provider.",
    )

    description = models.TextField(
        blank=True,
        help_text="Description of the payment provider and its services.",
    )

    website = models.URLField(
        blank=True,
        help_text="Official website of the payment provider.",
    )

    logo_url = models.URLField(
        blank=True,
        help_text="URL of the payment provider's logo.",
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text="Whether the payment provider is available on the platform.",
    )

    is_enabled = models.BooleanField(
        default=True,
        db_index=True,
        help_text=(
            "Whether new payment provider integrations and operations "
            "are permitted."
        ),
    )

    is_test_mode_supported = models.BooleanField(
        default=True,
        help_text="Whether the provider supports test or sandbox environments.",
    )

    is_live_mode_supported = models.BooleanField(
        default=True,
        help_text="Whether the provider supports live payment operations.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "payment_providers"

        ordering = [
            "name",
        ]

        indexes = [
            models.Index(
                fields=[
                    "is_active",
                    "is_enabled",
                ],
                name="pp_active_enabled_idx",
            ),
        ]

    def __str__(self):
        return self.name