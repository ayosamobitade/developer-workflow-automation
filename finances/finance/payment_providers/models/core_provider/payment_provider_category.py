import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _


class PaymentProviderCategory(models.Model):
    """
    Groups payment providers into functional categories.

    Categories make it possible to organize and discover providers by the
    services they offer, such as payment gateways, mobile money services,
    banks, and alternative payment providers. A provider may belong to
    multiple categories.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    code = models.SlugField(
        max_length=100,
        unique=True,
        help_text=_("Unique machine-readable category identifier."),
    )

    name = models.CharField(
        max_length=150,
        unique=True,
        help_text=_("Human-readable payment provider category name."),
    )

    description = models.TextField(
        blank=True,
        help_text=_("Description of the category and the providers it groups."),
    )

    providers = models.ManyToManyField(
        "core_provider.PaymentProvider",
        blank=True,
        related_name="categories",
        help_text=_("Payment providers assigned to this category."),
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text=_("Whether this category is available for provider classification."),
    )

    is_system = models.BooleanField(
        default=False,
        db_index=True,
        help_text=_("Whether this category is managed by the platform."),
    )

    display_order = models.PositiveIntegerField(
        default=0,
        help_text=_("Display priority when listing provider categories."),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_("Additional category-specific metadata."),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        verbose_name = _("Payment Provider Category")
        verbose_name_plural = _("Payment Provider Categories")
        ordering = ("display_order", "name")
        indexes = [
            models.Index(
                fields=["is_active", "display_order"],
                name="pp_cat_active_order_idx",
            ),
            models.Index(
                fields=["is_system", "is_active"],
                name="pp_cat_system_active_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(code__gt=""),
                name="pp_cat_code_not_empty",
            ),
            models.CheckConstraint(
                condition=models.Q(name__gt=""),
                name="pp_cat_name_not_empty",
            ),
        ]

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()

        errors = {}

        if self.code and not self.code.strip():
            errors["code"] = _("Category code cannot be empty.")

        if self.name and not self.name.strip():
            errors["name"] = _("Category name cannot be empty.")

        if self.metadata is not None and not isinstance(self.metadata, dict):
            errors["metadata"] = _("Category metadata must be a dictionary.")

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.code:
            self.code = self.code.strip().lower()

        if self.name:
            self.name = self.name.strip()

        super().save(*args, **kwargs)

    @property
    def provider_count(self):
        return self.providers.count()

    @property
    def active_provider_count(self):
        return self.providers.filter(
            is_active=True,
            is_enabled=True,
        ).count()

    @property
    def has_providers(self):
        return self.providers.exists()