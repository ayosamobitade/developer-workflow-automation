from django.db.models import Q, QuerySet

from core.finance.payment_methods.models.alternative_payment_methods.alternative_payment_method_details import (
    AlternativePaymentMethodDetails,
)


class AlternativePaymentMethodDetailsSelector:
    """
    Provides optimized read operations for alternative payment method details.

    This selector is responsible only for querying supplementary customer-action
    information. Payment method classification, provider association, ownership,
    verification, and lifecycle status remain the responsibility of the central
    PaymentMethod model and its related selectors.

    Querysets are returned lazily so callers can compose additional filters,
    ordering, and pagination before evaluation.
    """

    @staticmethod
    def get_queryset() -> QuerySet:
        """
        Return the base queryset with the central payment method selected.

        Selecting the OneToOne-related payment method avoids additional queries
        when callers access payment method fields.
        """
        return AlternativePaymentMethodDetails.objects.select_related(
            "payment_method",
            "payment_method__payment_method_type",
            "payment_method__payment_method_type__category",
            "payment_method__provider",
        )

    @classmethod
    def get_by_id(cls, details_id) -> QuerySet:
        """Return alternative payment details matching the supplied UUID."""
        return cls.get_queryset().filter(id=details_id)

    @classmethod
    def get_by_payment_method_id(cls, payment_method_id) -> QuerySet:
        """Return details associated with a specific payment method."""
        return cls.get_queryset().filter(
            payment_method_id=payment_method_id
        )

    @classmethod
    def get_by_payment_method(cls, payment_method) -> QuerySet:
        """Return details associated with a PaymentMethod instance or ID."""
        payment_method_id = getattr(
            payment_method,
            "pk",
            payment_method,
        )
        return cls.get_by_payment_method_id(payment_method_id)

    @classmethod
    def filter_by_customer_action_type(
        cls,
        action_type: str,
    ) -> QuerySet:
        """Filter details by their configured customer action type."""
        return cls.get_queryset().filter(
            customer_action_type=action_type
        )

    @classmethod
    def filter_requiring_customer_action(cls) -> QuerySet:
        """Return details that require an additional customer action."""
        return cls.get_queryset().filter(
            requires_customer_action=True
        ).exclude(
            customer_action_type=AlternativePaymentMethodDetails.CustomerActionType.NONE
        )

    @classmethod
    def filter_without_customer_action(cls) -> QuerySet:
        """Return details that do not require an additional customer action."""
        return cls.get_queryset().filter(
            requires_customer_action=False,
            customer_action_type=AlternativePaymentMethodDetails.CustomerActionType.NONE,
        )

    @classmethod
    def filter_by_country(cls, country_code: str) -> QuerySet:
        """Filter details by their country code."""
        if not country_code:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            country_code=country_code.strip().upper()
        )

    @classmethod
    def filter_by_currency(cls, currency_code: str) -> QuerySet:
        """Filter details by their currency code."""
        if not currency_code:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            currency_code=currency_code.strip().upper()
        )

    @classmethod
    def filter_by_country_and_currency(
        cls,
        country_code: str,
        currency_code: str,
    ) -> QuerySet:
        """Filter details by both country and currency codes."""
        if not country_code or not currency_code:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            country_code=country_code.strip().upper(),
            currency_code=currency_code.strip().upper(),
        )

    @classmethod
    def filter_by_payment_method_status(
        cls,
        status: str,
    ) -> QuerySet:
        """Filter details by the lifecycle status of their payment method."""
        return cls.get_queryset().filter(
            payment_method__status=status
        )

    @classmethod
    def filter_by_payment_method_type(
        cls,
        payment_method_type,
    ) -> QuerySet:
        """Filter details by their payment method type."""
        payment_method_type_id = getattr(
            payment_method_type,
            "pk",
            payment_method_type,
        )
        return cls.get_queryset().filter(
            payment_method__payment_method_type_id=payment_method_type_id
        )

    @classmethod
    def filter_by_provider(cls, provider) -> QuerySet:
        """Filter details by the provider associated with the payment method."""
        provider_id = getattr(provider, "pk", provider)
        return cls.get_queryset().filter(
            payment_method__provider_id=provider_id
        )

    @classmethod
    def filter_available_payment_methods(cls) -> QuerySet:
        """
        Return details whose associated payment methods are available.

        A payment method is considered available when it is active, has ACTIVE
        lifecycle status, and either does not require verification or has
        successfully completed verification.
        """
        return cls.get_queryset().filter(
            payment_method__is_active=True,
            payment_method__status="ACTIVE",
            payment_method__verification_status__in=[
                "NOT_REQUIRED",
                "VERIFIED",
            ],
        )

    @classmethod
    def filter_available_payment_methods_requiring_action(
        cls,
    ) -> QuerySet:
        """Return available payment methods that require customer action."""
        return cls.filter_available_payment_methods().filter(
            requires_customer_action=True
        ).exclude(
            customer_action_type=AlternativePaymentMethodDetails.CustomerActionType.NONE
        )

    @classmethod
    def filter_available_by_country(
        cls,
        country_code: str,
    ) -> QuerySet:
        """Return available payment methods applicable to a country."""
        if not country_code:
            return cls.get_queryset().none()

        return cls.filter_available_payment_methods().filter(
            country_code=country_code.strip().upper()
        )

    @classmethod
    def filter_available_by_currency(
        cls,
        currency_code: str,
    ) -> QuerySet:
        """Return available payment methods applicable to a currency."""
        if not currency_code:
            return cls.get_queryset().none()

        return cls.filter_available_payment_methods().filter(
            currency_code=currency_code.strip().upper()
        )

    @classmethod
    def search(cls, search_term: str) -> QuerySet:
        """
        Search customer-facing action information and related payment details.

        The search covers action labels, instructions, payment method names,
        nicknames, and masked identifiers. Sensitive payment credentials are
        not stored or searched by this model.
        """
        if not search_term or not search_term.strip():
            return cls.get_queryset().none()

        term = search_term.strip()

        return (
            cls.get_queryset()
            .filter(
                Q(customer_action_label__icontains=term)
                | Q(customer_action_instructions__icontains=term)
                | Q(payment_method__display_name__icontains=term)
                | Q(payment_method__nickname__icontains=term)
                | Q(payment_method__masked_identifier__icontains=term)
            )
            .distinct()
        )

    @classmethod
    def get_with_customer_action(cls) -> QuerySet:
        """Return all details configured with a customer action."""
        return cls.filter_requiring_customer_action()

    @classmethod
    def get_recent(cls, limit: int = 20) -> QuerySet:
        """Return the most recently created alternative payment details."""
        if limit <= 0:
            return cls.get_queryset().none()

        return cls.get_queryset().order_by(
            "-created_at",
            "-id",
        )[:limit]

    @classmethod
    def get_for_payment_methods(
        cls,
        payment_method_ids,
    ) -> QuerySet:
        """Return details belonging to a collection of payment method IDs."""
        if not payment_method_ids:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            payment_method_id__in=payment_method_ids
        )

    @classmethod
    def get_for_payment_method_types(
        cls,
        payment_method_type_ids,
    ) -> QuerySet:
        """Return details for a collection of payment method types."""
        if not payment_method_type_ids:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            payment_method__payment_method_type_id__in=payment_method_type_ids
        )

    @classmethod
    def get_for_providers(cls, provider_ids) -> QuerySet:
        """Return details for payment methods associated with providers."""
        if not provider_ids:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            payment_method__provider_id__in=provider_ids
        )

    @classmethod
    def get_by_metadata_value(
        cls,
        key: str,
        value,
    ) -> QuerySet:
        """
        Filter details by a top-level JSON metadata key and value.

        This method deliberately supports top-level keys only. Callers should
        not place credentials, authentication secrets, PINs, or passwords in
        metadata.
        """
        if not key:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            **{f"metadata__{key}": value}
        )

    @classmethod
    def get_by_metadata_key(cls, key: str) -> QuerySet:
        """Return details containing a specified top-level metadata key."""
        if not key:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            **{f"metadata__has_key": key}
        )

    @classmethod
    def get_distinct_country_codes(cls) -> QuerySet:
        """Return distinct non-empty country codes in use."""
        return (
            cls.get_queryset()
            .exclude(country_code="")
            .order_by("country_code")
            .values_list("country_code", flat=True)
            .distinct()
        )

    @classmethod
    def get_distinct_currency_codes(cls) -> QuerySet:
        """Return distinct non-empty currency codes in use."""
        return (
            cls.get_queryset()
            .exclude(currency_code="")
            .order_by("currency_code")
            .values_list("currency_code", flat=True)
            .distinct()
        )

    @classmethod
    def get_distinct_customer_action_types(cls) -> QuerySet:
        """Return distinct customer action types currently configured."""
        return (
            cls.get_queryset()
            .order_by("customer_action_type")
            .values_list("customer_action_type", flat=True)
            .distinct()
        )

    @classmethod
    def count_requiring_customer_action(cls):
        """Return the number of records requiring customer action."""
        return cls.filter_requiring_customer_action().count()

    @classmethod
    def count_by_customer_action_type(
        cls,
        action_type: str,
    ):
        """Return the number of records configured for an action type."""
        return cls.filter_by_customer_action_type(action_type).count()