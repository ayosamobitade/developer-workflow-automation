from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from core.finance.payment_links.models.checkout.payment_link_checkout import (
    PaymentLinkCheckout,
)
from core.finance.payment_links.selectors.checkout.payment_link_checkout_selector import (
    PaymentLinkCheckoutSelector,
)


class PaymentLinkCheckoutService:
    """
    Handles checkout configuration creation, updates, lifecycle operations,
    validation, and retrieval.

    Tenant ownership is always derived from the associated payment link when
    creating a checkout configuration. Updates are validated before persistence
    to prevent invalid checkout settings from being stored.
    """

    SELECTOR = PaymentLinkCheckoutSelector

    PROTECTED_FIELDS = frozenset(
        {
            "id",
            "payment_link",
            "payment_link_id",
            "organization_id",
            "context_id",
            "created_at",
            "updated_at",
        }
    )

    UPDATABLE_FIELDS = frozenset(
        {
            "is_enabled",
            "layout",
            "customer_account_mode",
            "collect_customer_name",
            "collect_customer_email",
            "phone_collection_mode",
            "billing_address_collection",
            "shipping_address_collection",
            "allow_save_payment_method",
            "allow_customer_note",
            "customer_note_label",
            "customer_note_required",
            "show_order_summary",
            "show_payment_reference",
            "require_terms_acceptance",
            "terms_url",
            "require_privacy_policy_acceptance",
            "privacy_policy_url",
            "terms_acceptance_label",
            "privacy_acceptance_label",
            "success_redirect_url",
            "cancel_redirect_url",
            "success_message",
            "failure_message",
            "checkout_expiration_minutes",
            "locale",
            "metadata",
        }
    )

    BOOLEAN_FIELDS = frozenset(
        {
            "is_enabled",
            "collect_customer_name",
            "collect_customer_email",
            "allow_save_payment_method",
            "allow_customer_note",
            "customer_note_required",
            "show_order_summary",
            "show_payment_reference",
            "require_terms_acceptance",
            "require_privacy_policy_acceptance",
        }
    )

    JSON_OBJECT_FIELDS = frozenset({"metadata"})

    @classmethod
    def create_checkout(
        cls,
        payment_link,
        *,
        validate: bool = True,
        **kwargs,
    ) -> PaymentLinkCheckout:
        """
        Create a checkout configuration for a payment link.

        Organization and context ownership are copied from the payment link.
        Callers cannot override those tenant values.
        """
        if payment_link is None or not getattr(payment_link, "pk", None):
            raise ValidationError(
                {"payment_link": "A valid payment link is required."}
            )

        cls._validate_update_fields(kwargs)

        checkout = PaymentLinkCheckout(
            payment_link=payment_link,
            organization_id=payment_link.organization_id,
            context_id=payment_link.context_id,
            **kwargs,
        )

        if validate:
            checkout.full_clean()

        with transaction.atomic():
            checkout.save()

        return checkout

    @classmethod
    def get_or_create_checkout(
        cls,
        payment_link,
        defaults=None,
    ) -> tuple[PaymentLinkCheckout, bool]:
        """
        Return the checkout configuration for a payment link, creating it
        when one does not already exist.
        """
        if payment_link is None or not getattr(payment_link, "pk", None):
            raise ValidationError(
                {"payment_link": "A valid payment link is required."}
            )

        existing = cls.get_by_payment_link(payment_link)
        if existing is not None:
            return existing, False

        values = dict(defaults or {})
        cls._validate_update_fields(values)

        checkout = PaymentLinkCheckout(
            payment_link=payment_link,
            organization_id=payment_link.organization_id,
            context_id=payment_link.context_id,
            **values,
        )
        checkout.full_clean()

        try:
            with transaction.atomic():
                checkout.save()
            return checkout, True
        except IntegrityError:
            existing = cls.get_by_payment_link(payment_link)
            if existing is not None:
                return existing, False
            raise

    @classmethod
    def get_checkout(cls, checkout_id) -> PaymentLinkCheckout | None:
        """Retrieve a checkout configuration by its UUID."""
        if not checkout_id:
            return None
        return cls.SELECTOR.get_by_id(checkout_id)

    @classmethod
    def get_by_id(cls, checkout_id) -> PaymentLinkCheckout | None:
        """Alias for retrieving a checkout configuration by UUID."""
        return cls.get_checkout(checkout_id)

    @classmethod
    def get_by_payment_link_id(
        cls,
        payment_link_id,
    ) -> PaymentLinkCheckout | None:
        """Retrieve the checkout configuration associated with a payment link."""
        if not payment_link_id:
            return None
        return cls.SELECTOR.get_by_payment_link_id(payment_link_id)

    @classmethod
    def get_by_payment_link(
        cls,
        payment_link,
    ) -> PaymentLinkCheckout | None:
        """Retrieve the checkout configuration using a payment link instance."""
        if payment_link is None or not getattr(payment_link, "pk", None):
            return None
        return cls.SELECTOR.get_by_payment_link(payment_link)

    @classmethod
    def get_all(cls):
        """Return all checkout configurations."""
        return cls.SELECTOR.get_all()

    @classmethod
    def update_checkout(
        cls,
        checkout: PaymentLinkCheckout,
        *,
        validate: bool = True,
        **updates,
    ) -> PaymentLinkCheckout:
        """
        Update supported checkout settings.

        Identity, payment-link association, tenant ownership, and timestamps
        cannot be changed through this method.
        """
        cls._ensure_checkout(checkout)
        cls._validate_update_fields(updates)

        for field_name, value in updates.items():
            setattr(checkout, field_name, value)

        if validate:
            checkout.full_clean()

        cls._save(checkout, updates.keys())
        return checkout

    @classmethod
    def update_settings(
        cls,
        checkout: PaymentLinkCheckout,
        settings: dict,
        *,
        validate: bool = True,
    ) -> PaymentLinkCheckout:
        """Update checkout settings from a dictionary."""
        if not isinstance(settings, dict):
            raise ValidationError(
                {"settings": "Checkout settings must be a dictionary."}
            )

        return cls.update_checkout(
            checkout,
            validate=validate,
            **settings,
        )

    @classmethod
    def enable_checkout(
        cls,
        checkout: PaymentLinkCheckout,
    ) -> PaymentLinkCheckout:
        """Enable a checkout configuration."""
        return cls.update_checkout(checkout, is_enabled=True)

    @classmethod
    def disable_checkout(
        cls,
        checkout: PaymentLinkCheckout,
    ) -> PaymentLinkCheckout:
        """Disable a checkout configuration."""
        return cls.update_checkout(checkout, is_enabled=False)

    @classmethod
    def set_enabled(
        cls,
        checkout: PaymentLinkCheckout,
        enabled: bool,
    ) -> PaymentLinkCheckout:
        """Set the enabled state of a checkout configuration."""
        if not isinstance(enabled, bool):
            raise ValidationError(
                {"is_enabled": "Enabled state must be a boolean."}
            )

        return cls.update_checkout(checkout, is_enabled=enabled)

    @classmethod
    def update_metadata(
        cls,
        checkout: PaymentLinkCheckout,
        metadata: dict,
    ) -> PaymentLinkCheckout:
        """Replace the checkout metadata object."""
        if not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": "Metadata must be a valid JSON object."}
            )

        return cls.update_checkout(checkout, metadata=metadata)

    @classmethod
    def merge_metadata(
        cls,
        checkout: PaymentLinkCheckout,
        metadata: dict,
    ) -> PaymentLinkCheckout:
        """Merge values into the existing checkout metadata."""
        cls._ensure_checkout(checkout)

        if not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": "Metadata must be a valid JSON object."}
            )

        current_metadata = checkout.metadata
        if not isinstance(current_metadata, dict):
            current_metadata = {}

        merged_metadata = {**current_metadata, **metadata}
        return cls.update_metadata(checkout, merged_metadata)

    @classmethod
    def remove_metadata_keys(
        cls,
        checkout: PaymentLinkCheckout,
        keys,
    ) -> PaymentLinkCheckout:
        """Remove one or more keys from checkout metadata."""
        cls._ensure_checkout(checkout)

        if isinstance(keys, str):
            keys = [keys]

        if not isinstance(keys, (list, tuple, set)):
            raise ValidationError(
                {"keys": "Metadata keys must be a string or collection."}
            )

        metadata = checkout.metadata
        if not isinstance(metadata, dict):
            metadata = {}

        for key in keys:
            metadata.pop(key, None)

        return cls.update_metadata(checkout, metadata)

    @classmethod
    def update_customer_information_settings(
        cls,
        checkout: PaymentLinkCheckout,
        *,
        collect_name=None,
        collect_email=None,
        phone_collection_mode=None,
        customer_account_mode=None,
    ) -> PaymentLinkCheckout:
        """Update customer identity and phone collection settings."""
        updates = {}

        if collect_name is not None:
            updates["collect_customer_name"] = collect_name

        if collect_email is not None:
            updates["collect_customer_email"] = collect_email

        if phone_collection_mode is not None:
            updates["phone_collection_mode"] = phone_collection_mode

        if customer_account_mode is not None:
            updates["customer_account_mode"] = customer_account_mode

        return cls.update_checkout(checkout, **updates)

    @classmethod
    def update_address_collection_settings(
        cls,
        checkout: PaymentLinkCheckout,
        *,
        billing_address_collection=None,
        shipping_address_collection=None,
    ) -> PaymentLinkCheckout:
        """Update billing and shipping address collection modes."""
        updates = {}

        if billing_address_collection is not None:
            updates["billing_address_collection"] = (
                billing_address_collection
            )

        if shipping_address_collection is not None:
            updates["shipping_address_collection"] = (
                shipping_address_collection
            )

        return cls.update_checkout(checkout, **updates)

    @classmethod
    def update_customer_note_settings(
        cls,
        checkout: PaymentLinkCheckout,
        *,
        enabled=None,
        required=None,
        label=None,
    ) -> PaymentLinkCheckout:
        """Update customer note collection settings."""
        updates = {}

        if enabled is not None:
            updates["allow_customer_note"] = enabled

        if required is not None:
            updates["customer_note_required"] = required

        if label is not None:
            updates["customer_note_label"] = label

        return cls.update_checkout(checkout, **updates)

    @classmethod
    def update_acceptance_settings(
        cls,
        checkout: PaymentLinkCheckout,
        *,
        require_terms=None,
        terms_url=None,
        terms_label=None,
        require_privacy_policy=None,
        privacy_policy_url=None,
        privacy_label=None,
    ) -> PaymentLinkCheckout:
        """Update terms and privacy policy acceptance requirements."""
        updates = {}

        if require_terms is not None:
            updates["require_terms_acceptance"] = require_terms

        if terms_url is not None:
            updates["terms_url"] = terms_url

        if terms_label is not None:
            updates["terms_acceptance_label"] = terms_label

        if require_privacy_policy is not None:
            updates["require_privacy_policy_acceptance"] = (
                require_privacy_policy
            )

        if privacy_policy_url is not None:
            updates["privacy_policy_url"] = privacy_policy_url

        if privacy_label is not None:
            updates["privacy_acceptance_label"] = privacy_label

        return cls.update_checkout(checkout, **updates)

    @classmethod
    def update_redirect_settings(
        cls,
        checkout: PaymentLinkCheckout,
        *,
        success_redirect_url=None,
        cancel_redirect_url=None,
    ) -> PaymentLinkCheckout:
        """Update successful and cancelled checkout redirect destinations."""
        updates = {}

        if success_redirect_url is not None:
            updates["success_redirect_url"] = success_redirect_url

        if cancel_redirect_url is not None:
            updates["cancel_redirect_url"] = cancel_redirect_url

        return cls.update_checkout(checkout, **updates)

    @classmethod
    def update_checkout_messages(
        cls,
        checkout: PaymentLinkCheckout,
        *,
        success_message=None,
        failure_message=None,
    ) -> PaymentLinkCheckout:
        """Update customer-facing success and failure messages."""
        updates = {}

        if success_message is not None:
            updates["success_message"] = success_message

        if failure_message is not None:
            updates["failure_message"] = failure_message

        return cls.update_checkout(checkout, **updates)

    @classmethod
    def update_presentation_settings(
        cls,
        checkout: PaymentLinkCheckout,
        *,
        layout=None,
        show_order_summary=None,
        show_payment_reference=None,
    ) -> PaymentLinkCheckout:
        """Update checkout layout and presentation preferences."""
        updates = {}

        if layout is not None:
            updates["layout"] = layout

        if show_order_summary is not None:
            updates["show_order_summary"] = show_order_summary

        if show_payment_reference is not None:
            updates["show_payment_reference"] = show_payment_reference

        return cls.update_checkout(checkout, **updates)

    @classmethod
    def update_expiration_settings(
        cls,
        checkout: PaymentLinkCheckout,
        expiration_minutes,
    ) -> PaymentLinkCheckout:
        """Set or clear the checkout expiration duration."""
        if expiration_minutes is not None:
            if (
                isinstance(expiration_minutes, bool)
                or not isinstance(expiration_minutes, int)
                or expiration_minutes <= 0
            ):
                raise ValidationError(
                    {
                        "checkout_expiration_minutes": (
                            "Checkout expiration must be a positive integer "
                            "or None."
                        )
                    }
                )

        return cls.update_checkout(
            checkout,
            checkout_expiration_minutes=expiration_minutes,
        )

    @classmethod
    def update_locale(
        cls,
        checkout: PaymentLinkCheckout,
        locale: str,
    ) -> PaymentLinkCheckout:
        """Update the checkout locale."""
        if not isinstance(locale, str):
            raise ValidationError(
                {"locale": "Locale must be a string."}
            )

        return cls.update_checkout(checkout, locale=locale)

    @classmethod
    def delete_checkout(
        cls,
        checkout: PaymentLinkCheckout,
    ) -> None:
        """Delete a checkout configuration."""
        cls._ensure_checkout(checkout)
        checkout.delete()

    @classmethod
    def delete_by_payment_link(cls, payment_link) -> int:
        """Delete the checkout configuration associated with a payment link."""
        checkout = cls.get_by_payment_link(payment_link)
        if checkout is None:
            return 0

        checkout.delete()
        return 1

    @classmethod
    def get_for_organization(cls, organization_id):
        """Return checkout configurations belonging to an organization."""
        return cls.SELECTOR.get_for_organization(organization_id)

    @classmethod
    def get_for_context(cls, organization_id, context_id):
        """Return checkout configurations belonging to an organization context."""
        return cls.SELECTOR.get_for_context(
            organization_id,
            context_id,
        )

    @classmethod
    def get_platform_level_for_organization(cls, organization_id):
        """Return organization-level configurations without a context."""
        return cls.SELECTOR.get_platform_level_for_organization(
            organization_id
        )

    @classmethod
    def get_enabled(cls):
        """Return all enabled checkout configurations."""
        return cls.SELECTOR.get_enabled()

    @classmethod
    def get_disabled(cls):
        """Return all disabled checkout configurations."""
        return cls.SELECTOR.get_disabled()

    @classmethod
    def get_enabled_for_organization(cls, organization_id):
        """Return enabled checkout configurations for an organization."""
        return cls.SELECTOR.get_enabled_for_organization(organization_id)

    @classmethod
    def get_enabled_for_context(cls, organization_id, context_id):
        """Return enabled checkout configurations for an organization context."""
        return cls.SELECTOR.get_enabled_for_context(
            organization_id,
            context_id,
        )

    @classmethod
    def get_available(cls):
        """Return enabled configurations whose payment links accept payments."""
        return cls.SELECTOR.get_available()

    @classmethod
    def get_available_for_organization(cls, organization_id):
        """Return available checkout configurations for an organization."""
        return cls.SELECTOR.get_available_for_organization(organization_id)

    @classmethod
    def get_available_for_context(cls, organization_id, context_id):
        """Return available checkout configurations for an organization context."""
        return cls.SELECTOR.get_available_for_context(
            organization_id,
            context_id,
        )

    @classmethod
    def get_by_layout(cls, layout):
        """Return configurations using a specified layout."""
        return cls.SELECTOR.get_by_layout(layout)

    @classmethod
    def get_by_customer_account_mode(cls, mode):
        """Return configurations using a specified customer account mode."""
        return cls.SELECTOR.get_by_customer_account_mode(mode)

    @classmethod
    def get_by_phone_collection_mode(cls, mode):
        """Return configurations using a specified phone collection mode."""
        return cls.SELECTOR.get_by_phone_collection_mode(mode)

    @classmethod
    def get_collecting_billing_addresses(cls):
        """Return configurations collecting billing addresses."""
        return cls.SELECTOR.get_collecting_billing_addresses()

    @classmethod
    def get_requiring_billing_addresses(cls):
        """Return configurations requiring billing addresses."""
        return cls.SELECTOR.get_requiring_billing_addresses()

    @classmethod
    def get_collecting_shipping_addresses(cls):
        """Return configurations collecting shipping addresses."""
        return cls.SELECTOR.get_collecting_shipping_addresses()

    @classmethod
    def get_requiring_shipping_addresses(cls):
        """Return configurations requiring shipping addresses."""
        return cls.SELECTOR.get_requiring_shipping_addresses()

    @classmethod
    def get_collecting_phone_numbers(cls):
        """Return configurations collecting customer phone numbers."""
        return cls.SELECTOR.get_collecting_phone_numbers()

    @classmethod
    def get_requiring_phone_numbers(cls):
        """Return configurations requiring customer phone numbers."""
        return cls.SELECTOR.get_requiring_phone_numbers()

    @classmethod
    def get_requiring_customer_accounts(cls):
        """Return configurations requiring registered customer accounts."""
        return cls.SELECTOR.get_requiring_customer_accounts()

    @classmethod
    def get_allowing_guest_checkout(cls):
        """Return configurations allowing guest checkout."""
        return cls.SELECTOR.get_allowing_guest_checkout()

    @classmethod
    def get_allowing_customer_notes(cls):
        """Return configurations allowing customer notes."""
        return cls.SELECTOR.get_allowing_customer_notes()

    @classmethod
    def get_requiring_customer_notes(cls):
        """Return configurations requiring customer notes."""
        return cls.SELECTOR.get_requiring_customer_notes()

    @classmethod
    def get_allowing_saved_payment_methods(cls):
        """Return configurations allowing saved payment methods."""
        return cls.SELECTOR.get_allowing_saved_payment_methods()

    @classmethod
    def get_requiring_terms_acceptance(cls):
        """Return configurations requiring terms acceptance."""
        return cls.SELECTOR.get_requiring_terms_acceptance()

    @classmethod
    def get_requiring_privacy_policy_acceptance(cls):
        """Return configurations requiring privacy policy acceptance."""
        return cls.SELECTOR.get_requiring_privacy_policy_acceptance()

    @classmethod
    def get_requiring_any_acceptance(cls):
        """Return configurations requiring terms or privacy acceptance."""
        return cls.SELECTOR.get_requiring_any_acceptance()

    @classmethod
    def get_with_checkout_expiration(cls):
        """Return configurations with a configured checkout expiration."""
        return cls.SELECTOR.get_with_checkout_expiration()

    @classmethod
    def get_without_checkout_expiration(cls):
        """Return configurations without a configured checkout expiration."""
        return cls.SELECTOR.get_without_checkout_expiration()

    @classmethod
    def get_by_locale(cls, locale):
        """Return configurations matching a locale."""
        return cls.SELECTOR.get_by_locale(locale)

    @classmethod
    def get_with_metadata_key(cls, key):
        """Return configurations whose metadata contains a specified key."""
        return cls.SELECTOR.get_with_metadata_key(key)

    @classmethod
    def search(
        cls,
        query,
        organization_id=None,
        context_id=None,
        enabled_only=False,
    ):
        """Search customer-facing checkout configuration content."""
        return cls.SELECTOR.search(
            query=query,
            organization_id=organization_id,
            context_id=context_id,
            enabled_only=enabled_only,
        )

    @classmethod
    def filter(cls, **filters):
        """Filter checkout configurations using supported selector fields."""
        allowed_filters = {
            "organization_id",
            "context_id",
            "payment_link_id",
            "is_enabled",
            "layout",
            "customer_account_mode",
            "phone_collection_mode",
            "billing_address_collection",
            "shipping_address_collection",
            "allow_save_payment_method",
            "allow_customer_note",
            "customer_note_required",
            "require_terms_acceptance",
            "require_privacy_policy_acceptance",
            "locale",
        }

        unknown_filters = set(filters) - allowed_filters
        if unknown_filters:
            raise ValidationError(
                {
                    "filters": (
                        "Unsupported checkout filters: "
                        + ", ".join(sorted(unknown_filters))
                    )
                }
            )

        return cls.SELECTOR.filter(**filters)

    @classmethod
    def get_recent(cls, limit=10, organization_id=None):
        """Return the most recently created checkout configurations."""
        cls._validate_limit(limit)
        return cls.SELECTOR.get_recent(
            limit=limit,
            organization_id=organization_id,
        )

    @classmethod
    def get_oldest(cls, limit=10, organization_id=None):
        """Return the oldest checkout configurations."""
        cls._validate_limit(limit)
        return cls.SELECTOR.get_oldest(
            limit=limit,
            organization_id=organization_id,
        )

    @classmethod
    def count_all(cls) -> int:
        """Return the total number of checkout configurations."""
        return cls.SELECTOR.count_all()

    @classmethod
    def count_for_organization(cls, organization_id) -> int:
        """Return the number of configurations belonging to an organization."""
        return cls.SELECTOR.count_for_organization(organization_id)

    @classmethod
    def count_enabled(cls) -> int:
        """Return the number of enabled checkout configurations."""
        return cls.SELECTOR.count_enabled()

    @classmethod
    def count_disabled(cls) -> int:
        """Return the number of disabled checkout configurations."""
        return cls.SELECTOR.count_disabled()

    @classmethod
    def count_by_layout(cls, layout) -> int:
        """Return the number of configurations using a specified layout."""
        return cls.SELECTOR.count_by_layout(layout)

    @classmethod
    def count_requiring_terms_acceptance(cls) -> int:
        """Return the number of configurations requiring terms acceptance."""
        return cls.SELECTOR.count_requiring_terms_acceptance()

    @classmethod
    def count_requiring_privacy_policy_acceptance(cls) -> int:
        """Return the number of configurations requiring privacy acceptance."""
        return cls.SELECTOR.count_requiring_privacy_policy_acceptance()

    @classmethod
    def get_statistics(cls, organization_id=None, context_id=None):
        """Return checkout configuration statistics, optionally tenant-scoped."""
        return cls.SELECTOR.get_statistics(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_customer_information_requirements(
        cls,
        checkout: PaymentLinkCheckout,
    ) -> dict:
        """Return the customer information requirements for a checkout."""
        cls._ensure_checkout(checkout)
        return checkout.get_customer_information_requirements()

    @classmethod
    def get_acceptance_requirements(
        cls,
        checkout: PaymentLinkCheckout,
    ) -> dict:
        """Return terms and privacy policy acceptance requirements."""
        cls._ensure_checkout(checkout)
        return checkout.get_acceptance_requirements()

    @classmethod
    def get_redirect_urls(
        cls,
        checkout: PaymentLinkCheckout,
    ) -> dict:
        """Return configured success and cancellation redirect URLs."""
        cls._ensure_checkout(checkout)
        return checkout.get_redirect_urls()

    @classmethod
    def is_available(cls, checkout: PaymentLinkCheckout) -> bool:
        """Determine whether the checkout can currently accept payments."""
        cls._ensure_checkout(checkout)
        return checkout.is_available()

    @classmethod
    def can_accept_payments(cls, checkout: PaymentLinkCheckout) -> bool:
        """Alias for checking checkout availability."""
        return cls.is_available(checkout)

    @classmethod
    def _validate_update_fields(cls, updates: dict) -> None:
        """Validate supported fields and reject protected or unknown fields."""
        if not isinstance(updates, dict):
            raise ValidationError(
                {"updates": "Checkout updates must be a dictionary."}
            )

        protected_fields = set(updates) & cls.PROTECTED_FIELDS
        if protected_fields:
            raise ValidationError(
                {
                    field_name: "This checkout field cannot be modified."
                    for field_name in sorted(protected_fields)
                }
            )

        unknown_fields = set(updates) - cls.UPDATABLE_FIELDS
        if unknown_fields:
            raise ValidationError(
                {
                    "updates": (
                        "Unsupported checkout fields: "
                        + ", ".join(sorted(unknown_fields))
                    )
                }
            )

        for field_name in cls.BOOLEAN_FIELDS:
            if field_name in updates and not isinstance(
                updates[field_name],
                bool,
            ):
                raise ValidationError(
                    {field_name: "This field must be a boolean."}
                )

        for field_name in cls.JSON_OBJECT_FIELDS:
            if field_name in updates and not isinstance(
                updates[field_name],
                dict,
            ):
                raise ValidationError(
                    {field_name: "This field must be a valid JSON object."}
                )

    @classmethod
    def _ensure_checkout(cls, checkout) -> None:
        """Ensure that a persisted checkout model instance was supplied."""
        if not isinstance(checkout, PaymentLinkCheckout):
            raise ValidationError(
                {"checkout": "A valid checkout configuration is required."}
            )

        if not checkout.pk:
            raise ValidationError(
                {"checkout": "The checkout configuration must be saved first."}
            )

    @classmethod
    def _save(cls, checkout, updated_fields=None) -> None:
        """Persist a validated checkout configuration."""
        if updated_fields is None:
            checkout.save()
            return

        fields = set(updated_fields)
        fields.update({"updated_at"})

        checkout.save(update_fields=fields)

    @staticmethod
    def _validate_limit(limit) -> None:
        """Validate a pagination limit used by recent and oldest queries."""
        if (
            isinstance(limit, bool)
            or not isinstance(limit, int)
            or limit <= 0
        ):
            raise ValidationError(
                {"limit": "Limit must be a positive integer."}
            )