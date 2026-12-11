import uuid

from django.core.validators import RegexValidator
from django.db import models
from django.utils.text import slugify


class PaymentMethodCategory(models.Model):
    """
    Classifies payment methods into broad functional categories.

    Categories provide a reusable classification layer for payment method
    types, such as card payments, bank payments, mobile money, digital
    wallets, and alternative payment methods.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    name = models.CharField(
        max_length=100,
        unique=True,
    )

    code = models.CharField(
        max_length=50,
        unique=True,
        validators=[
            RegexValidator(
                regex=r"^[a-z][a-z0-9_]*$",
                message=(
                    "Category code must start with a lowercase letter "
                    "and contain only lowercase letters, numbers, "
                    "and underscores."
                ),
            )
        ],
    )

    slug = models.SlugField(
        max_length=120,
        unique=True,
        blank=True,
    )

    description = models.TextField(
        blank=True,
    )

    display_name = models.CharField(
        max_length=120,
        blank=True,
    )

    display_order = models.PositiveSmallIntegerField(
        default=0,
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_method_categories"
        verbose_name = "Payment Method Category"
        verbose_name_plural = "Payment Method Categories"
        ordering = ("display_order", "name")
        indexes = [
            models.Index(
                fields=["is_active", "display_order"],
                name="pmcat_active_order_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(display_order__gte=0),
                name="pmcat_display_order_gte_0",
            ),
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name) or self.code
            self.slug = base_slug

            if self.pk:
                existing = (
                    type(self).objects
                    .exclude(pk=self.pk)
                    .filter(slug=self.slug)
                    .exists()
                )
            else:
                existing = type(self).objects.filter(
                    slug=self.slug
                ).exists()

            if existing:
                self.slug = f"{base_slug}-{self.code}"

        if not self.display_name:
            self.display_name = self.name

        super().save(*args, **kwargs)

    def __str__(self):
        return self.display_name or self.name