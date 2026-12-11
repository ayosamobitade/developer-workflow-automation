import uuid

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import models
from django.db.models import Q


class PaymentLinkCheckout(models.Model):
    """
    Defines the checkout behavior and customer-facing checkout settings
    for a payment link.

    Visual presentation and styling are managed separately by
    PaymentLinkCheckoutCustomization.
    """

    class Layout(models.TextChoices):
        STANDARD = "STANDARD", "Standard"
        COMPACT = "COMPACT", "Compact"
        EXPANDED = "EXPANDED", "Expanded"

    class CustomerAccountMode(models.TextChoices):
        GUEST_ONLY = "GUEST_ONLY", "Guest checkout only"
        OPTIONAL = "OPTIONAL", "Account optional"
        REQUIRED = "REQUIRED", "Account required"

    class AddressCollectionMode(models.TextChoices):
        DISABLED = "DISABLED", "Do not collect"
        OPTIONAL = "OPTIONAL", "Optional"
        REQUIRED = "REQUIRED", "Required"

    class PhoneCollectionMode(models.TextChoices):
        DISABLED = "DISABLED", "Do not collect"
        OPTIONAL = "OPTIONAL", "Optional"
        REQUIRED = "REQUIRED", "Required"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_link = models.OneToOneField(
        "payment_links.PaymentLink",
        on_delete=models.CASCADE,
        related_name="checkout",
    )

    organization_id = models.UUIDField(
        db_index=True,
    )

    context_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
    )

    is_enabled = models.BooleanField(
        default=True,
        db_index=True,
    )

    layout = models.CharField(
        max_length=20,
        choices=Layout.choices,
        default=Layout.STANDARD,
    )

    customer_account_mode = models.CharField(
        max_length=20,
        choices=CustomerAccountMode.choices,
        default=CustomerAccountMode.GUEST_ONLY,
    )

    collect_customer_name = models.BooleanField(
        default=True,
    )

    collect_customer_email = models.BooleanField(
        default=True,
    )

    phone_collection_mode = models.CharField(
        max_length=20,
        choices=PhoneCollectionMode.choices,
        default=PhoneCollectionMode.OPTIONAL,
    )

    billing_address_collection = models.CharField(
        max_length=20,
        choices=AddressCollectionMode.choices,
        default=AddressCollectionMode.DISABLED,
    )

    shipping_address_collection = models.CharField(
        max_length=20,
        choices=AddressCollectionMode.choices,
        default=AddressCollectionMode.DISABLED,
    )

    allow_save_payment_method = models.BooleanField(
        default=False,
    )

    allow_customer_note = models.BooleanField(
        default=False,
    )

    customer_note_label = models.CharField(
        max_length=120,
        blank=True,
        default="",
    )

    customer_note_required = models.BooleanField(
        default=False,
    )

    show_order_summary = models.BooleanField(
        default=True,
    )

    show_payment_reference = models.BooleanField(
        default=True,
    )

    require_terms_acceptance = models.BooleanField(
        default=False,
    )

    terms_url = models.URLField(
        max_length=2048,
        blank=True,
        default="",
    )

    require_privacy_policy_acceptance = models.BooleanField(
        default=False,
    )

    privacy_policy_url = models.URLField(
        max_length=2048,
        blank=True,
        default="",
    )

    terms_acceptance_label = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    privacy_acceptance_label = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    success_redirect_url = models.URLField(
        max_length=2048,
        blank=True,
        default="",
    )

    cancel_redirect_url = models.URLField(
        max_length=2048,
        blank=True,
        default="",
    )

    success_message = models.TextField(
        blank=True,
        default="",
    )

    failure_message = models.TextField(
        blank=True,
        default="",
    )

    checkout_expiration_minutes = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    locale = models.CharField(
        max_length=20,
        blank=True,
        default="",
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
        db_table = "finance_payment_link_checkouts"
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["organization_id", "is_enabled"],
                name="plc_org_enabled_idx",
            ),
            models.Index(
                fields=["organization_id", "context_id", "is_enabled"],
                name="plc_org_ctx_enabled_idx",
            ),
            models.Index(
                fields=["organization_id", "created_at"],
                name="plc_org_created_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(checkout_expiration_minutes__isnull=True)
                    | Q(checkout_expiration_minutes__gt=0)
                ),
                name="plc_expiration_positive",
            ),
            models.CheckConstraint(
                condition=(
                    Q(customer_note_required=False)
                    | Q(allow_customer_note=True)
                ),
                name="plc_note_required_enabled",
            ),
            models.CheckConstraint(
                condition=(
                    Q(require_terms_acceptance=False)
                    | ~Q(terms_url="")
                ),
                name="plc_terms_url_required",
            ),
            models.CheckConstraint(
                condition=(
                    Q(require_privacy_policy_acceptance=False)
                    | ~Q(privacy_policy_url="")
                ),
                name="plc_privacy_url_required",
            ),
        ]

    def __str__(self):
        return f"Checkout configuration for {self.payment_link}"

    def clean(self):
        super().clean()

        errors = {}

        if not self.payment_link_id:
            errors["payment_link"] = "A payment link is required."
        else:
            payment_link = self.payment_link

            if self.organization_id and (
                self.organization_id != payment_link.organization_id
            ):
                errors["organization_id"] = (
                    "The organization must match the associated payment link."
                )

            if self.context_id != payment_link.context_id:
                errors["context_id"] = (
                    "The context must match the associated payment link."
                )

        if self.layout not in self.Layout.values:
            errors["layout"] = "Select a valid checkout layout."

        if self.customer_account_mode not in self.CustomerAccountMode.values:
            errors["customer_account_mode"] = (
                "Select a valid customer account mode."
            )

        if self.phone_collection_mode not in self.PhoneCollectionMode.values:
            errors["phone_collection_mode"] = (
                "Select a valid phone collection mode."
            )

        if (
            self.billing_address_collection
            not in self.AddressCollectionMode.values
        ):
            errors["billing_address_collection"] = (
                "Select a valid billing address collection mode."
            )

        if (
            self.shipping_address_collection
            not in self.AddressCollectionMode.values
        ):
            errors["shipping_address_collection"] = (
                "Select a valid shipping address collection mode."
            )

        if self.customer_note_required and not self.allow_customer_note:
            errors["customer_note_required"] = (
                "Customer notes must be enabled when they are required."
            )

        if self.require_terms_acceptance and not self.terms_url:
            errors["terms_url"] = (
                "A terms URL is required when terms acceptance is enabled."
            )

        if (
            self.require_privacy_policy_acceptance
            and not self.privacy_policy_url
        ):
            errors["privacy_policy_url"] = (
                "A privacy policy URL is required when acceptance is enabled."
            )

        if self.checkout_expiration_minutes is not None:
            if self.checkout_expiration_minutes <= 0:
                errors["checkout_expiration_minutes"] = (
                    "Checkout expiration must be greater than zero."
                )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = "Metadata must be a valid JSON object."

        for field_name in (
            "customer_note_label",
            "terms_acceptance_label",
            "privacy_acceptance_label",
            "locale",
        ):
            value = getattr(self, field_name, "")
            if value != value.strip():
                errors[field_name] = (
                    "This value must not contain leading or trailing whitespace."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.payment_link_id:
            self.organization_id = self.payment_link.organization_id
            self.context_id = self.payment_link.context_id

        if self.metadata is None:
            self.metadata = {}

        super().save(*args, **kwargs)

    @property
    def requires_customer_email(self):
        return self.collect_customer_email

    @property
    def requires_customer_name(self):
        return self.collect_customer_name

    @property
    def requires_phone(self):
        return self.phone_collection_mode == self.PhoneCollectionMode.REQUIRED

    @property
    def collects_phone(self):
        return self.phone_collection_mode != self.PhoneCollectionMode.DISABLED

    @property
    def collects_billing_address(self):
        return (
            self.billing_address_collection
            != self.AddressCollectionMode.DISABLED
        )

    @property
    def requires_billing_address(self):
        return (
            self.billing_address_collection
            == self.AddressCollectionMode.REQUIRED
        )

    @property
    def collects_shipping_address(self):
        return (
            self.shipping_address_collection
            != self.AddressCollectionMode.DISABLED
        )

    @property
    def requires_shipping_address(self):
        return (
            self.shipping_address_collection
            == self.AddressCollectionMode.REQUIRED
        )

    @property
    def requires_customer_account(self):
        return (
            self.customer_account_mode
            == self.CustomerAccountMode.REQUIRED
        )

    @property
    def allows_guest_checkout(self):
        return (
            self.customer_account_mode
            != self.CustomerAccountMode.REQUIRED
        )

    @property
    def requires_terms_acceptance(self):
        return self.require_terms_acceptance

    @property
    def requires_privacy_policy_acceptance(self):
        return self.require_privacy_policy_acceptance

    def is_available(self):
        if not self.is_enabled:
            return False

        if not self.payment_link_id:
            return False

        return self.payment_link.can_accept_payments

    def get_customer_information_requirements(self):
        return {
            "name": {
                "enabled": self.collect_customer_name,
                "required": self.collect_customer_name,
            },
            "email": {
                "enabled": self.collect_customer_email,
                "required": self.collect_customer_email,
            },
            "phone": {
                "enabled": self.collects_phone,
                "required": self.requires_phone,
            },
            "billing_address": {
                "enabled": self.collects_billing_address,
                "required": self.requires_billing_address,
            },
            "shipping_address": {
                "enabled": self.collects_shipping_address,
                "required": self.requires_shipping_address,
            },
            "customer_note": {
                "enabled": self.allow_customer_note,
                "required": self.customer_note_required,
                "label": self.customer_note_label,
            },
        }

    def get_acceptance_requirements(self):
        return {
            "terms": {
                "required": self.require_terms_acceptance,
                "url": self.terms_url,
                "label": self.terms_acceptance_label,
            },
            "privacy_policy": {
                "required": self.require_privacy_policy_acceptance,
                "url": self.privacy_policy_url,
                "label": self.privacy_acceptance_label,
            },
        }

    def get_redirect_urls(self):
        return {
            "success": self.success_redirect_url or None,
            "cancel": self.cancel_redirect_url or None,
        }