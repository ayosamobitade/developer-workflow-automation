import uuid

from django.core.validators import RegexValidator
from django.db import models
from django.utils.text import slugify


class PaymentMethodType(models.Model):
    """
    Defines a specific payment instrument type within a payment method
    category.

    Payment method types provide a structured classification for individual
    payment instruments, such as credit cards, debit cards, bank transfers,
    direct debits, mobile money, USSD payments, virtual accounts, and
    digital wallets.

    Each type belongs to a PaymentMethodCategory and can be associated
    with multiple PaymentMethod records.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    category = models.ForeignKey(
        "core_payment_method.PaymentMethodCategory",
        on_delete=models.PROTECT,
        related_name="payment_method_types",
        help_text="Category to which this payment method type belongs.",
    )

    name = models.CharField(
        max_length=100,
    )

    code = models.CharField(
        max_length=50,
        validators=[
            RegexValidator(
                regex=r"^[a-z][a-z0-9_]*$",
                message=(
                    "Payment method type code must start with a lowercase "
                    "letter and contain only lowercase letters, numbers, "
                    "and underscores."
                ),
            )
        ],
    )

    slug = models.SlugField(
        max_length=150,
        unique=True,
        blank=True,
    )

    display_name = models.CharField(
        max_length=120,
        blank=True,
    )

    description = models.TextField(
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
        db_table = "finance_payment_method_types"
        verbose_name = "Payment Method Type"
        verbose_name_plural = "Payment Method Types"
        ordering = (
            "category__display_order",
            "display_order",
            "name",
        )
        indexes = [
            models.Index(
                fields=["category", "is_active"],
                name="pmtype_cat_active_idx",
            ),
            models.Index(
                fields=["is_active", "display_order"],
                name="pmtype_active_order_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["category", "name"],
                name="pmtype_category_name_unique",
            ),
            models.UniqueConstraint(
                fields=["category", "code"],
                name="pmtype_category_code_unique",
            ),
            models.CheckConstraint(
                condition=models.Q(display_order__gte=0),
                name="pmtype_display_order_gte_0",
            ),
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(
                f"{self.category.code}-{self.code}"
            )

            self.slug = base_slug

            queryset = type(self).objects.filter(
                slug=self.slug,
            )

            if self.pk:
                queryset = queryset.exclude(pk=self.pk)

            if queryset.exists():
                self.slug = f"{base_slug}-{self.pk or uuid.uuid4().hex[:8]}"

        if not self.display_name:
            self.display_name = self.name

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.category.name}: {self.display_name or self.name}"