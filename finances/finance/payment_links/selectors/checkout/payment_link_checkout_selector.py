from django.db.models import Q, QuerySet

from core.finance.payment_links.models.checkout.payment_link_checkout import (
    PaymentLinkCheckout,
)


class PaymentLinkCheckoutSelector:
    """
    Provides optimized query operations for payment link checkout configurations.

    All queryset methods use select_related("payment_link") because checkout
    operations commonly require payment-link information for availability,
    tenant validation, and checkout presentation.
    """

    @staticmethod
    def get_queryset() -> QuerySet:
        """Return the base checkout queryset with its payment link selected."""
        return PaymentLinkCheckout.objects.select_related("payment_link")

    @classmethod
    def get_by_id(cls, checkout_id) -> PaymentLinkCheckout | None:
        """Retrieve a checkout configuration by its UUID."""
        return cls.get_queryset().filter(id=checkout_id).first()

    @classmethod
    def get_by_payment_link_id(
        cls,
        payment_link_id,
    ) -> PaymentLinkCheckout | None:
        """Retrieve the checkout configuration for a payment link."""
        return cls.get_queryset().filter(
            payment_link_id=payment_link_id,
        ).first()

    @classmethod
    def get_by_payment_link(
        cls,
        payment_link,
    ) -> PaymentLinkCheckout | None:
        """Retrieve the checkout configuration for a payment link instance."""
        return cls.get_by_payment_link_id(payment_link.pk)

    @classmethod
    def get_all(cls) -> QuerySet:
        """Return all checkout configurations using model ordering."""
        return cls.get_queryset()

    @classmethod
    def get_for_organization(
        cls,
        organization_id,
    ) -> QuerySet:
        """Return checkout configurations belonging to an organization."""
        return cls.get_queryset().filter(
            organization_id=organization_id,
        )

    @classmethod
    def get_for_context(
        cls,
        organization_id,
        context_id,
    ) -> QuerySet:
        """Return checkout configurations for an organization and context."""
        return cls.get_for_organization(organization_id).filter(
            context_id=context_id,
        )

    @classmethod
    def get_platform_level_for_organization(
        cls,
        organization_id,
    ) -> QuerySet:
        """Return organization-level configurations without a context."""
        return cls.get_for_organization(organization_id).filter(
            context_id__isnull=True,
        )

    @classmethod
    def get_enabled(cls) -> QuerySet:
        """Return all enabled checkout configurations."""
        return cls.get_queryset().filter(is_enabled=True)

    @classmethod
    def get_disabled(cls) -> QuerySet:
        """Return all disabled checkout configurations."""
        return cls.get_queryset().filter(is_enabled=False)

    @classmethod
    def get_enabled_for_organization(
        cls,
        organization_id,
    ) -> QuerySet:
        """Return enabled checkout configurations for an organization."""
        return cls.get_for_organization(organization_id).filter(
            is_enabled=True,
        )

    @classmethod
    def get_enabled_for_context(
        cls,
        organization_id,
        context_id,
    ) -> QuerySet:
        """Return enabled checkout configurations for an organization context."""
        return cls.get_for_context(
            organization_id,
            context_id,
        ).filter(is_enabled=True)

    @classmethod
    def get_available(cls) -> QuerySet:
        """
        Return enabled checkout configurations whose payment links accept
        payments.
        """
        return cls.get_enabled().filter(
            payment_link__can_accept_payments=True,
        )

    @classmethod
    def get_available_for_organization(
        cls,
        organization_id,
    ) -> QuerySet:
        """Return available checkout configurations for an organization."""
        return cls.get_available().filter(
            organization_id=organization_id,
        )

    @classmethod
    def get_available_for_context(
        cls,
        organization_id,
        context_id,
    ) -> QuerySet:
        """Return available checkout configurations for an organization context."""
        return cls.get_available().filter(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_by_layout(
        cls,
        layout: str,
    ) -> QuerySet:
        """Return checkout configurations using a specified layout."""
        return cls.get_queryset().filter(layout=layout)

    @classmethod
    def get_by_customer_account_mode(
        cls,
        mode: str,
    ) -> QuerySet:
        """Return checkout configurations using a customer account mode."""
        return cls.get_queryset().filter(customer_account_mode=mode)

    @classmethod
    def get_by_phone_collection_mode(
        cls,
        mode: str,
    ) -> QuerySet:
        """Return checkout configurations using a phone collection mode."""
        return cls.get_queryset().filter(phone_collection_mode=mode)

    @classmethod
    def get_collecting_billing_addresses(cls) -> QuerySet:
        """Return configurations that collect billing addresses."""
        return cls.get_queryset().exclude(
            billing_address_collection=(
                PaymentLinkCheckout.AddressCollectionMode.DISABLED
            ),
        )

    @classmethod
    def get_requiring_billing_addresses(cls) -> QuerySet:
        """Return configurations requiring billing addresses."""
        return cls.get_queryset().filter(
            billing_address_collection=(
                PaymentLinkCheckout.AddressCollectionMode.REQUIRED
            ),
        )

    @classmethod
    def get_collecting_shipping_addresses(cls) -> QuerySet:
        """Return configurations that collect shipping addresses."""
        return cls.get_queryset().exclude(
            shipping_address_collection=(
                PaymentLinkCheckout.AddressCollectionMode.DISABLED
            ),
        )

    @classmethod
    def get_requiring_shipping_addresses(cls) -> QuerySet:
        """Return configurations requiring shipping addresses."""
        return cls.get_queryset().filter(
            shipping_address_collection=(
                PaymentLinkCheckout.AddressCollectionMode.REQUIRED
            ),
        )

    @classmethod
    def get_collecting_phone_numbers(cls) -> QuerySet:
        """Return configurations that collect customer phone numbers."""
        return cls.get_queryset().exclude(
            phone_collection_mode=(
                PaymentLinkCheckout.PhoneCollectionMode.DISABLED
            ),
        )

    @classmethod
    def get_requiring_phone_numbers(cls) -> QuerySet:
        """Return configurations requiring customer phone numbers."""
        return cls.get_queryset().filter(
            phone_collection_mode=(
                PaymentLinkCheckout.PhoneCollectionMode.REQUIRED
            ),
        )

    @classmethod
    def get_requiring_customer_accounts(cls) -> QuerySet:
        """Return configurations requiring registered customer accounts."""
        return cls.get_queryset().filter(
            customer_account_mode=(
                PaymentLinkCheckout.CustomerAccountMode.REQUIRED
            ),
        )

    @classmethod
    def get_allowing_guest_checkout(cls) -> QuerySet:
        """Return configurations that allow guest checkout."""
        return cls.get_queryset().exclude(
            customer_account_mode=(
                PaymentLinkCheckout.CustomerAccountMode.REQUIRED
            ),
        )

    @classmethod
    def get_allowing_customer_notes(cls) -> QuerySet:
        """Return configurations that allow customer notes."""
        return cls.get_queryset().filter(allow_customer_note=True)

    @classmethod
    def get_requiring_customer_notes(cls) -> QuerySet:
        """Return configurations requiring customer notes."""
        return cls.get_queryset().filter(
            allow_customer_note=True,
            customer_note_required=True,
        )

    @classmethod
    def get_allowing_saved_payment_methods(cls) -> QuerySet:
        """Return configurations that allow saving payment methods."""
        return cls.get_queryset().filter(
            allow_save_payment_method=True,
        )

    @classmethod
    def get_requiring_terms_acceptance(cls) -> QuerySet:
        """Return configurations requiring terms acceptance."""
        return cls.get_queryset().filter(
            require_terms_acceptance=True,
        )

    @classmethod
    def get_requiring_privacy_policy_acceptance(cls) -> QuerySet:
        """Return configurations requiring privacy policy acceptance."""
        return cls.get_queryset().filter(
            require_privacy_policy_acceptance=True,
        )

    @classmethod
    def get_requiring_any_acceptance(cls) -> QuerySet:
        """Return configurations requiring terms or privacy acceptance."""
        return cls.get_queryset().filter(
            Q(require_terms_acceptance=True)
            | Q(require_privacy_policy_acceptance=True)
        )

    @classmethod
    def get_with_checkout_expiration(cls) -> QuerySet:
        """Return configurations with a configured checkout expiration."""
        return cls.get_queryset().filter(
            checkout_expiration_minutes__isnull=False,
        )

    @classmethod
    def get_without_checkout_expiration(cls) -> QuerySet:
        """Return configurations without a configured checkout expiration."""
        return cls.get_queryset().filter(
            checkout_expiration_minutes__isnull=True,
        )

    @classmethod
    def get_by_locale(cls, locale: str) -> QuerySet:
        """Return configurations matching a locale."""
        return cls.get_queryset().filter(locale=locale)

    @classmethod
    def get_with_metadata_key(cls, key: str) -> QuerySet:
        """Return configurations whose metadata contains a specified key."""
        return cls.get_queryset().filter(
            metadata__has_key=key,
        )

    @classmethod
    def search(
        cls,
        query: str,
        organization_id=None,
        context_id=None,
        enabled_only: bool = False,
    ) -> QuerySet:
        """
        Search checkout configurations by customer-facing labels, messages,
        locale, and redirect or policy URLs.

        Optional tenant and enabled filters can be applied to constrain
        the search scope.
        """
        queryset = cls.get_queryset()

        if organization_id is not None:
            queryset = queryset.filter(
                organization_id=organization_id,
            )

        if context_id is not None:
            queryset = queryset.filter(
                context_id=context_id,
            )

        if enabled_only:
            queryset = queryset.filter(is_enabled=True)

        if not query:
            return queryset

        return queryset.filter(
            Q(customer_note_label__icontains=query)
            | Q(terms_acceptance_label__icontains=query)
            | Q(privacy_acceptance_label__icontains=query)
            | Q(success_message__icontains=query)
            | Q(failure_message__icontains=query)
            | Q(locale__icontains=query)
            | Q(terms_url__icontains=query)
            | Q(privacy_policy_url__icontains=query)
            | Q(success_redirect_url__icontains=query)
            | Q(cancel_redirect_url__icontains=query)
        ).distinct()

    @classmethod
    def filter(
        cls,
        *,
        organization_id=None,
        context_id=None,
        payment_link_id=None,
        is_enabled=None,
        layout=None,
        customer_account_mode=None,
        phone_collection_mode=None,
        billing_address_collection=None,
        shipping_address_collection=None,
        allow_save_payment_method=None,
        allow_customer_note=None,
        customer_note_required=None,
        require_terms_acceptance=None,
        require_privacy_policy_acceptance=None,
        locale=None,
    ) -> QuerySet:
        """
        Filter checkout configurations using supported model fields.

        Unspecified filters are ignored. Explicit False values are preserved.
        """
        queryset = cls.get_queryset()

        filters = {
            "organization_id": organization_id,
            "context_id": context_id,
            "payment_link_id": payment_link_id,
            "is_enabled": is_enabled,
            "layout": layout,
            "customer_account_mode": customer_account_mode,
            "phone_collection_mode": phone_collection_mode,
            "billing_address_collection": billing_address_collection,
            "shipping_address_collection": shipping_address_collection,
            "allow_save_payment_method": allow_save_payment_method,
            "allow_customer_note": allow_customer_note,
            "customer_note_required": customer_note_required,
            "require_terms_acceptance": require_terms_acceptance,
            "require_privacy_policy_acceptance": (
                require_privacy_policy_acceptance
            ),
            "locale": locale,
        }

        active_filters = {
            field_name: value
            for field_name, value in filters.items()
            if value is not None
        }

        if active_filters:
            queryset = queryset.filter(**active_filters)

        return queryset

    @classmethod
    def get_recent(
        cls,
        limit: int = 10,
        organization_id=None,
    ) -> QuerySet:
        """Return the most recently created checkout configurations."""
        queryset = cls.get_queryset()

        if organization_id is not None:
            queryset = queryset.filter(
                organization_id=organization_id,
            )

        return queryset.order_by("-created_at")[:limit]

    @classmethod
    def get_oldest(
        cls,
        limit: int = 10,
        organization_id=None,
    ) -> QuerySet:
        """Return the oldest checkout configurations."""
        queryset = cls.get_queryset()

        if organization_id is not None:
            queryset = queryset.filter(
                organization_id=organization_id,
            )

        return queryset.order_by("created_at")[:limit]

    @classmethod
    def count_all(cls) -> int:
        """Return the total number of checkout configurations."""
        return cls.get_queryset().count()

    @classmethod
    def count_for_organization(
        cls,
        organization_id,
    ) -> int:
        """Return the number of configurations belonging to an organization."""
        return cls.get_for_organization(organization_id).count()

    @classmethod
    def count_enabled(cls) -> int:
        """Return the number of enabled checkout configurations."""
        return cls.get_enabled().count()

    @classmethod
    def count_disabled(cls) -> int:
        """Return the number of disabled checkout configurations."""
        return cls.get_disabled().count()

    @classmethod
    def count_by_layout(cls, layout: str) -> int:
        """Return the number of configurations using a specified layout."""
        return cls.get_by_layout(layout).count()

    @classmethod
    def count_requiring_terms_acceptance(cls) -> int:
        """Return the number of configurations requiring terms acceptance."""
        return cls.get_requiring_terms_acceptance().count()

    @classmethod
    def count_requiring_privacy_policy_acceptance(cls) -> int:
        """Return the number of configurations requiring privacy acceptance."""
        return cls.get_requiring_privacy_policy_acceptance().count()

    @classmethod
    def get_statistics(
        cls,
        organization_id=None,
        context_id=None,
    ) -> dict:
        """
        Return aggregate counts for checkout configurations.

        Tenant filters are applied before calculating the statistics.
        """
        queryset = cls.get_queryset()

        if organization_id is not None:
            queryset = queryset.filter(
                organization_id=organization_id,
            )

        if context_id is not None:
            queryset = queryset.filter(
                context_id=context_id,
            )

        return {
            "total": queryset.count(),
            "enabled": queryset.filter(is_enabled=True).count(),
            "disabled": queryset.filter(is_enabled=False).count(),
            "layouts": {
                layout: queryset.filter(layout=layout).count()
                for layout, _ in PaymentLinkCheckout.Layout.choices
            },
            "customer_account_modes": {
                mode: queryset.filter(
                    customer_account_mode=mode,
                ).count()
                for mode, _ in PaymentLinkCheckout.CustomerAccountMode.choices
            },
            "phone_collection_modes": {
                mode: queryset.filter(
                    phone_collection_mode=mode,
                ).count()
                for mode, _ in PaymentLinkCheckout.PhoneCollectionMode.choices
            },
            "billing_address_collection_modes": {
                mode: queryset.filter(
                    billing_address_collection=mode,
                ).count()
                for mode, _ in PaymentLinkCheckout.AddressCollectionMode.choices
            },
            "shipping_address_collection_modes": {
                mode: queryset.filter(
                    shipping_address_collection=mode,
                ).count()
                for mode, _ in PaymentLinkCheckout.AddressCollectionMode.choices
            },
            "requiring_terms_acceptance": queryset.filter(
                require_terms_acceptance=True,
            ).count(),
            "requiring_privacy_policy_acceptance": queryset.filter(
                require_privacy_policy_acceptance=True,
            ).count(),
            "allowing_customer_notes": queryset.filter(
                allow_customer_note=True,
            ).count(),
            "allowing_saved_payment_methods": queryset.filter(
                allow_save_payment_method=True,
            ).count(),
            "with_checkout_expiration": queryset.filter(
                checkout_expiration_minutes__isnull=False,
            ).count(),
        }