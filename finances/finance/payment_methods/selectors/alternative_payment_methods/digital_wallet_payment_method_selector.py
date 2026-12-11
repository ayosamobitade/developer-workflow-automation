from django.db.models import Q, QuerySet

from core.finance.payment_methods.models.alternative_payment_methods.digital_wallet_payment_method import (
    DigitalWalletPaymentMethod,
)


class DigitalWalletPaymentMethodSelector:
    """
    Provides optimized read-only queries for digital wallet payment methods.
    """

    model = DigitalWalletPaymentMethod

    @classmethod
    def get_queryset(cls) -> QuerySet:
        """Return the base queryset with its central payment method loaded."""
        return cls.model.objects.select_related(
            "payment_method",
            "payment_method__payment_method_type",
            "payment_method__provider",
        )

    @classmethod
    def get_by_id(cls, wallet_id) -> QuerySet:
        """Return a wallet queryset filtered by its UUID."""
        if wallet_id is None:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(pk=wallet_id)

    @classmethod
    def get_by_payment_method_id(cls, payment_method_id) -> QuerySet:
        """Return wallet details associated with a payment method ID."""
        if payment_method_id is None:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            payment_method_id=payment_method_id
        )

    @classmethod
    def get_by_payment_method(cls, payment_method) -> QuerySet:
        """Return wallet details associated with a payment method instance or ID."""
        payment_method_id = getattr(payment_method, "pk", payment_method)

        return cls.get_by_payment_method_id(payment_method_id)

    @classmethod
    def filter_by_provider(cls, provider: str) -> QuerySet:
        """Filter wallets by their provider choice."""
        if not provider or not provider.strip():
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            wallet_provider=provider.strip()
        )

    @classmethod
    def filter_by_providers(cls, providers) -> QuerySet:
        """Filter wallets by multiple provider choices."""
        values = cls._normalize_values(providers)

        if not values:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(wallet_provider__in=values)

    @classmethod
    def filter_by_wallet_type(cls, wallet_type: str) -> QuerySet:
        """Filter wallets by wallet type."""
        if not wallet_type or not wallet_type.strip():
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            wallet_type=wallet_type.strip()
        )

    @classmethod
    def filter_by_wallet_types(cls, wallet_types) -> QuerySet:
        """Filter wallets by multiple wallet types."""
        values = cls._normalize_values(wallet_types)

        if not values:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(wallet_type__in=values)

    @classmethod
    def filter_by_provider_and_type(
        cls,
        provider: str,
        wallet_type: str,
    ) -> QuerySet:
        """Filter wallets by provider and wallet type."""
        if (
            not provider
            or not provider.strip()
            or not wallet_type
            or not wallet_type.strip()
        ):
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            wallet_provider=provider.strip(),
            wallet_type=wallet_type.strip(),
        )

    @classmethod
    def filter_tokenized(cls, is_tokenized: bool = True) -> QuerySet:
        """Filter wallets by tokenization status."""
        return cls.get_queryset().filter(is_tokenized=is_tokenized)

    @classmethod
    def filter_not_tokenized(cls) -> QuerySet:
        """Return wallets that are not tokenized."""
        return cls.filter_tokenized(False)

    @classmethod
    def filter_by_provider_name(cls, provider_name: str) -> QuerySet:
        """Search custom wallet provider names."""
        if not provider_name or not provider_name.strip():
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            wallet_provider_name__icontains=provider_name.strip()
        )

    @classmethod
    def filter_by_display_name(cls, display_name: str) -> QuerySet:
        """Search customer-facing wallet display names."""
        if not display_name or not display_name.strip():
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            wallet_display_name__icontains=display_name.strip()
        )

    @classmethod
    def filter_with_masked_identifier(cls) -> QuerySet:
        """Return wallets with a masked account identifier."""
        return cls.get_queryset().exclude(
            Q(masked_wallet_identifier="")
            | Q(masked_wallet_identifier__isnull=True)
        )

    @classmethod
    def filter_without_masked_identifier(cls) -> QuerySet:
        """Return wallets without a masked account identifier."""
        return cls.get_queryset().filter(
            Q(masked_wallet_identifier="")
            | Q(masked_wallet_identifier__isnull=True)
        )

    @classmethod
    def filter_by_payment_method_status(cls, status: str) -> QuerySet:
        """Filter wallets by their central payment method status."""
        if not status or not status.strip():
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            payment_method__status=status.strip()
        )

    @classmethod
    def filter_by_payment_method_type(
        cls,
        payment_method_type,
    ) -> QuerySet:
        """Filter wallets by their central payment method type."""
        type_id = getattr(payment_method_type, "pk", payment_method_type)

        if type_id is None:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            payment_method__payment_method_type_id=type_id
        )

    @classmethod
    def filter_by_payment_method_provider(
        cls,
        payment_method_provider,
    ) -> QuerySet:
        """Filter wallets by the provider of their central payment method."""
        provider_id = getattr(
            payment_method_provider,
            "pk",
            payment_method_provider,
        )

        if provider_id is None:
            return cls.get_queryset().filter(
                payment_method__provider__isnull=True
            )

        return cls.get_queryset().filter(
            payment_method__provider_id=provider_id
        )

    @classmethod
    def filter_available_payment_methods(cls) -> QuerySet:
        """
        Return wallets whose central payment methods are active and usable.

        A payment method is considered usable when its status is ACTIVE,
        its active flag is set, and verification is either not required
        or completed successfully.
        """
        return cls.get_queryset().filter(
            payment_method__is_active=True,
            payment_method__status="ACTIVE",
            payment_method__verification_status__in=(
                "NOT_REQUIRED",
                "VERIFIED",
            ),
        )

    @classmethod
    def filter_available_tokenized(cls) -> QuerySet:
        """Return available wallets using provider-managed tokenization."""
        return cls.filter_available_payment_methods().filter(
            is_tokenized=True
        )

    @classmethod
    def filter_available_by_provider(cls, provider: str) -> QuerySet:
        """Return available wallets for a specific wallet provider."""
        if not provider or not provider.strip():
            return cls.get_queryset().none()

        return cls.filter_available_payment_methods().filter(
            wallet_provider=provider.strip()
        )

    @classmethod
    def filter_available_by_type(cls, wallet_type: str) -> QuerySet:
        """Return available wallets of a specific wallet type."""
        if not wallet_type or not wallet_type.strip():
            return cls.get_queryset().none()

        return cls.filter_available_payment_methods().filter(
            wallet_type=wallet_type.strip()
        )

    @classmethod
    def search(cls, search_term: str) -> QuerySet:
        """
        Search non-sensitive wallet display information and related
        payment method display fields.
        """
        if not search_term or not search_term.strip():
            return cls.get_queryset().none()

        term = search_term.strip()

        return cls.get_queryset().filter(
            Q(wallet_provider_name__icontains=term)
            | Q(wallet_display_name__icontains=term)
            | Q(masked_wallet_identifier__icontains=term)
            | Q(payment_method__display_name__icontains=term)
            | Q(payment_method__nickname__icontains=term)
            | Q(payment_method__masked_identifier__icontains=term)
        )

    @classmethod
    def filter_by_metadata_value(cls, key: str, value) -> QuerySet:
        """Filter wallets by a top-level JSON metadata key and value."""
        if not key:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            **{f"metadata__{key}": value}
        )

    @classmethod
    def filter_by_metadata_key(cls, key: str) -> QuerySet:
        """Return wallets containing a specified top-level metadata key."""
        if not key:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(metadata__has_key=key)

    @classmethod
    def get_for_payment_methods(cls, payment_methods) -> QuerySet:
        """Return wallets associated with multiple payment methods."""
        payment_method_ids = cls._normalize_related_ids(payment_methods)

        if not payment_method_ids:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            payment_method_id__in=payment_method_ids
        )

    @classmethod
    def get_recent(cls, limit: int = 20) -> QuerySet:
        """Return the most recently created wallet records."""
        if limit <= 0:
            return cls.get_queryset().none()

        return cls.get_queryset().order_by(
            "-created_at",
            "-pk",
        )[:limit]

    @classmethod
    def get_distinct_wallet_providers(cls):
        """Return distinct wallet provider values currently in use."""
        return (
            cls.model.objects.order_by()
            .values_list("wallet_provider", flat=True)
            .distinct()
        )

    @classmethod
    def get_distinct_wallet_types(cls):
        """Return distinct wallet types currently in use."""
        return (
            cls.model.objects.order_by()
            .values_list("wallet_type", flat=True)
            .distinct()
        )

    @classmethod
    def get_distinct_provider_names(cls):
        """Return distinct non-empty custom provider names."""
        return (
            cls.model.objects.exclude(wallet_provider_name="")
            .exclude(wallet_provider_name__isnull=True)
            .order_by()
            .values_list("wallet_provider_name", flat=True)
            .distinct()
        )

    @classmethod
    def count_by_provider(cls, provider: str) -> int:
        """Count wallets for a specific wallet provider."""
        return cls.filter_by_provider(provider).count()

    @classmethod
    def count_by_wallet_type(cls, wallet_type: str) -> int:
        """Count wallets for a specific wallet type."""
        return cls.filter_by_wallet_type(wallet_type).count()

    @classmethod
    def count_tokenized(cls) -> int:
        """Count wallets using provider-managed tokenization."""
        return cls.filter_tokenized(True).count()

    @classmethod
    def count_available(cls) -> int:
        """Count wallets with available central payment methods."""
        return cls.filter_available_payment_methods().count()

    @classmethod
    def _normalize_values(cls, values) -> list:
        """Normalize scalar or iterable filter values."""
        if values is None:
            return []

        if isinstance(values, str):
            values = [values]

        normalized = []

        for value in values:
            if value is None:
                continue

            normalized_value = str(value).strip()

            if normalized_value and normalized_value not in normalized:
                normalized.append(normalized_value)

        return normalized

    @classmethod
    def _normalize_related_ids(cls, objects) -> list:
        """Extract unique primary keys from model instances or raw IDs."""
        if objects is None:
            return []

        if isinstance(objects, (str, bytes)):
            objects = [objects]
        else:
            try:
                iter(objects)
            except TypeError:
                objects = [objects]

        normalized = []

        for obj in objects:
            value = getattr(obj, "pk", obj)

            if value is not None and value not in normalized:
                normalized.append(value)

        return normalized