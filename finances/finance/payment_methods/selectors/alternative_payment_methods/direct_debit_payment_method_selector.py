from django.db.models import Q, QuerySet

from core.finance.payment_methods.models.alternative_payment_methods.direct_debit_payment_method import (
    DirectDebitPaymentMethod,
)


class DirectDebitPaymentMethodSelector:
    """
    Query and retrieve direct debit payment method records.

    The selector centralizes read operations and query optimization for
    direct debit details. Payment method classification, provider association,
    ownership, verification, and lifecycle filtering are delegated through
    the related central PaymentMethod record.

    Sensitive banking credentials and raw account identifiers are never
    accepted as search criteria.
    """

    model = DirectDebitPaymentMethod

    @classmethod
    def get_queryset(cls) -> QuerySet:
        """Return the optimized base queryset."""
        return cls.model.objects.select_related(
            "payment_method",
            "payment_method__payment_method_type",
            "payment_method__provider",
        )

    @classmethod
    def all(cls) -> QuerySet:
        """Return all direct debit payment method records."""
        return cls.get_queryset()

    @classmethod
    def get_by_id(cls, direct_debit_id) -> QuerySet:
        """Retrieve a direct debit record by its primary key."""
        return cls.get_queryset().filter(pk=direct_debit_id)

    @classmethod
    def get_by_payment_method_id(cls, payment_method_id) -> QuerySet:
        """Retrieve direct debit details for a central payment method ID."""
        return cls.get_queryset().filter(
            payment_method_id=payment_method_id,
        )

    @classmethod
    def get_by_payment_method(cls, payment_method) -> QuerySet:
        """Retrieve direct debit details for a central PaymentMethod instance."""
        if payment_method is None:
            return cls.get_queryset().none()

        payment_method_id = getattr(payment_method, "pk", payment_method)

        return cls.get_by_payment_method_id(payment_method_id)

    @classmethod
    def filter_by_debit_scheme(cls, debit_scheme) -> QuerySet:
        """Filter records by one debit scheme."""
        if not debit_scheme:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(debit_scheme=debit_scheme)

    @classmethod
    def filter_by_debit_schemes(cls, debit_schemes) -> QuerySet:
        """Filter records by multiple debit schemes."""
        values = cls._normalize_values(debit_schemes)

        if not values:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(debit_scheme__in=values)

    @classmethod
    def filter_by_account_type(cls, account_type) -> QuerySet:
        """Filter records by one bank account type."""
        if not account_type:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(account_type=account_type)

    @classmethod
    def filter_by_account_types(cls, account_types) -> QuerySet:
        """Filter records by multiple bank account types."""
        values = cls._normalize_values(account_types)

        if not values:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(account_type__in=values)

    @classmethod
    def filter_by_account_holder_type(cls, holder_type) -> QuerySet:
        """Filter records by account holder classification."""
        if not holder_type:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            account_holder_type=holder_type,
        )

    @classmethod
    def filter_by_account_holder_types(cls, holder_types) -> QuerySet:
        """Filter records by multiple account holder classifications."""
        values = cls._normalize_values(holder_types)

        if not values:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            account_holder_type__in=values,
        )

    @classmethod
    def filter_by_bank_country(cls, country_code) -> QuerySet:
        """Filter records by bank country code."""
        if not country_code:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            bank_country__iexact=str(country_code).strip(),
        )

    @classmethod
    def filter_by_bank_countries(cls, country_codes) -> QuerySet:
        """Filter records by multiple bank country codes."""
        values = cls._normalize_values(country_codes, uppercase=True)

        if not values:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(bank_country__in=values)

    @classmethod
    def filter_by_currency(cls, currency) -> QuerySet:
        """Filter records by collection currency."""
        if not currency:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            currency__iexact=str(currency).strip(),
        )

    @classmethod
    def filter_by_currencies(cls, currencies) -> QuerySet:
        """Filter records by multiple collection currencies."""
        values = cls._normalize_values(currencies, uppercase=True)

        if not values:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(currency__in=values)

    @classmethod
    def filter_by_recurring_allowed(
        cls,
        is_recurring_allowed: bool = True,
    ) -> QuerySet:
        """Filter records by recurring collection support."""
        if not isinstance(is_recurring_allowed, bool):
            raise ValueError("is_recurring_allowed must be a boolean.")

        return cls.get_queryset().filter(
            is_recurring_allowed=is_recurring_allowed,
        )

    @classmethod
    def filter_recurring_allowed(cls) -> QuerySet:
        """Return records that permit recurring collections."""
        return cls.filter_by_recurring_allowed(True)

    @classmethod
    def filter_non_recurring(cls) -> QuerySet:
        """Return records that do not permit recurring collections."""
        return cls.filter_by_recurring_allowed(False)

    @classmethod
    def filter_business_accounts(cls) -> QuerySet:
        """Return records belonging to business account holders."""
        return cls.get_queryset().filter(
            account_holder_type=(
                DirectDebitPaymentMethod.AccountHolderType.BUSINESS
            ),
        )

    @classmethod
    def filter_individual_accounts(cls) -> QuerySet:
        """Return records belonging to individual account holders."""
        return cls.get_queryset().filter(
            account_holder_type=(
                DirectDebitPaymentMethod.AccountHolderType.INDIVIDUAL
            ),
        )

    @classmethod
    def filter_by_payment_method_status(cls, status) -> QuerySet:
        """Filter records by their central payment method status."""
        if not status:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            payment_method__status=status,
        )

    @classmethod
    def filter_by_payment_method_statuses(cls, statuses) -> QuerySet:
        """Filter records by multiple central payment method statuses."""
        values = cls._normalize_values(statuses)

        if not values:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            payment_method__status__in=values,
        )

    @classmethod
    def filter_by_payment_method_type(cls, payment_method_type) -> QuerySet:
        """Filter records by central payment method type."""
        if payment_method_type is None:
            return cls.get_queryset().none()

        type_id = getattr(payment_method_type, "pk", payment_method_type)

        return cls.get_queryset().filter(
            payment_method__payment_method_type_id=type_id,
        )

    @classmethod
    def filter_by_payment_method_types(cls, payment_method_types) -> QuerySet:
        """Filter records by multiple central payment method types."""
        values = cls._normalize_related_ids(payment_method_types)

        if not values:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            payment_method__payment_method_type_id__in=values,
        )

    @classmethod
    def filter_by_provider(cls, provider) -> QuerySet:
        """Filter records by their central payment method provider."""
        if provider is None:
            return cls.get_queryset().none()

        provider_id = getattr(provider, "pk", provider)

        return cls.get_queryset().filter(
            payment_method__provider_id=provider_id,
        )

    @classmethod
    def filter_by_providers(cls, providers) -> QuerySet:
        """Filter records by multiple central payment method providers."""
        values = cls._normalize_related_ids(providers)

        if not values:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            payment_method__provider_id__in=values,
        )

    @classmethod
    def filter_by_payment_method_active(
        cls,
        is_active: bool = True,
    ) -> QuerySet:
        """Filter by the active flag on the central payment method."""
        if not isinstance(is_active, bool):
            raise ValueError("is_active must be a boolean.")

        return cls.get_queryset().filter(
            payment_method__is_active=is_active,
        )

    @classmethod
    def filter_by_payment_method_verification(
        cls,
        verification_status,
    ) -> QuerySet:
        """Filter by central payment method verification status."""
        if not verification_status:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            payment_method__verification_status=verification_status,
        )

    @classmethod
    def filter_verified_payment_methods(cls) -> QuerySet:
        """Return records whose central payment method is verified."""
        return cls.get_queryset().filter(
            payment_method__is_verified=True,
        )

    @classmethod
    def filter_available_payment_methods(cls) -> QuerySet:
        """
        Return records whose central payment method is active and usable.

        A payment method is considered available when it is active, has an
        ACTIVE lifecycle status, and has either no verification requirement
        or a completed verification.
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
    def filter_by_payment_method_ids(cls, payment_method_ids) -> QuerySet:
        """Filter records by a collection of central payment method IDs."""
        values = cls._normalize_values(payment_method_ids)

        if not values:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            payment_method_id__in=values,
        )

    @classmethod
    def filter_by_scheme_and_account_type(
        cls,
        debit_scheme=None,
        account_type=None,
    ) -> QuerySet:
        """Filter by debit scheme and account type together."""
        queryset = cls.get_queryset()

        if debit_scheme:
            queryset = queryset.filter(debit_scheme=debit_scheme)

        if account_type:
            queryset = queryset.filter(account_type=account_type)

        return queryset

    @classmethod
    def filter_by_country_and_currency(
        cls,
        country_code=None,
        currency=None,
    ) -> QuerySet:
        """Filter by bank country and collection currency together."""
        queryset = cls.get_queryset()

        if country_code:
            queryset = queryset.filter(
                bank_country__iexact=str(country_code).strip(),
            )

        if currency:
            queryset = queryset.filter(
                currency__iexact=str(currency).strip(),
            )

        return queryset

    @classmethod
    def filter_by_holder_and_recurring(
        cls,
        holder_type=None,
        is_recurring_allowed=None,
    ) -> QuerySet:
        """Filter by account holder type and recurring collection support."""
        queryset = cls.get_queryset()

        if holder_type:
            queryset = queryset.filter(
                account_holder_type=holder_type,
            )

        if is_recurring_allowed is not None:
            if not isinstance(is_recurring_allowed, bool):
                raise ValueError("is_recurring_allowed must be a boolean.")

            queryset = queryset.filter(
                is_recurring_allowed=is_recurring_allowed,
            )

        return queryset

    @classmethod
    def filter_by_bank_name(cls, bank_name) -> QuerySet:
        """Filter by a bank's display name."""
        if not bank_name:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            bank_name__icontains=str(bank_name).strip(),
        )

    @classmethod
    def filter_by_branch_name(cls, branch_name) -> QuerySet:
        """Filter by a bank branch's display name."""
        if not branch_name:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            branch_name__icontains=str(branch_name).strip(),
        )

    @classmethod
    def filter_by_scheme_name(cls, scheme_name) -> QuerySet:
        """Filter by a custom debit scheme display name."""
        if not scheme_name:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            debit_scheme_name__icontains=str(scheme_name).strip(),
        )

    @classmethod
    def filter_with_masked_account_identifier(cls) -> QuerySet:
        """Return records with a masked account identifier."""
        return cls.get_queryset().exclude(
            masked_account_identifier="",
        ).exclude(
            masked_account_identifier__isnull=True,
        )

    @classmethod
    def filter_without_masked_account_identifier(cls) -> QuerySet:
        """Return records without a masked account identifier."""
        return cls.get_queryset().filter(
            Q(masked_account_identifier="")
            | Q(masked_account_identifier__isnull=True)
        )

    @classmethod
    def search(cls, search_term) -> QuerySet:
        """
        Search non-sensitive direct debit display information.

        Searches account holder names, bank and branch names, scheme names,
        masked identifiers, country and currency codes, and selected central
        payment method display fields. It deliberately excludes raw banking
        credentials and authentication data.
        """
        if not search_term:
            return cls.get_queryset()

        term = str(search_term).strip()

        if not term:
            return cls.get_queryset()

        return cls.get_queryset().filter(
            Q(account_holder_name__icontains=term)
            | Q(bank_name__icontains=term)
            | Q(branch_name__icontains=term)
            | Q(debit_scheme_name__icontains=term)
            | Q(masked_account_identifier__icontains=term)
            | Q(bank_country__icontains=term)
            | Q(currency__icontains=term)
            | Q(payment_method__display_name__icontains=term)
            | Q(payment_method__nickname__icontains=term)
            | Q(payment_method__masked_identifier__icontains=term)
        ).distinct()

    @classmethod
    def filter_by_metadata_key(cls, key) -> QuerySet:
        """Return records whose metadata contains a given top-level key."""
        if not isinstance(key, str) or not key.strip():
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            metadata__has_key=key.strip(),
        )

    @classmethod
    def filter_by_metadata_value(cls, key, value) -> QuerySet:
        """Filter records by an exact top-level metadata key and value."""
        if not isinstance(key, str) or not key.strip():
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            **{f"metadata__{key.strip()}": value}
        )

    @classmethod
    def filter_by_metadata(cls, metadata: dict) -> QuerySet:
        """Filter records whose metadata contains the supplied dictionary."""
        if not isinstance(metadata, dict) or not metadata:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(metadata__contains=metadata)

    @classmethod
    def filter_created_after(cls, datetime_value) -> QuerySet:
        """Return records created after the supplied datetime."""
        if datetime_value is None:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            created_at__gt=datetime_value,
        )

    @classmethod
    def filter_created_before(cls, datetime_value) -> QuerySet:
        """Return records created before the supplied datetime."""
        if datetime_value is None:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            created_at__lt=datetime_value,
        )

    @classmethod
    def filter_updated_after(cls, datetime_value) -> QuerySet:
        """Return records updated after the supplied datetime."""
        if datetime_value is None:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            updated_at__gt=datetime_value,
        )

    @classmethod
    def filter_updated_before(cls, datetime_value) -> QuerySet:
        """Return records updated before the supplied datetime."""
        if datetime_value is None:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            updated_at__lt=datetime_value,
        )

    @classmethod
    def get_for_payment_methods(cls, payment_methods) -> QuerySet:
        """Return direct debit records associated with supplied payment methods."""
        values = cls._normalize_related_ids(payment_methods)

        if not values:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            payment_method_id__in=values,
        )

    @classmethod
    def get_for_provider(cls, provider) -> QuerySet:
        """Return direct debit records associated with one provider."""
        return cls.filter_by_provider(provider)

    @classmethod
    def get_for_country(cls, country_code) -> QuerySet:
        """Return direct debit records associated with one bank country."""
        return cls.filter_by_bank_country(country_code)

    @classmethod
    def get_for_currency(cls, currency) -> QuerySet:
        """Return direct debit records configured for one currency."""
        return cls.filter_by_currency(currency)

    @classmethod
    def get_business_accounts(cls) -> QuerySet:
        """Return direct debit records belonging to business account holders."""
        return cls.filter_business_accounts()

    @classmethod
    def get_individual_accounts(cls) -> QuerySet:
        """Return direct debit records belonging to individual account holders."""
        return cls.filter_individual_accounts()

    @classmethod
    def get_recurring_accounts(cls) -> QuerySet:
        """Return direct debit records that allow recurring collections."""
        return cls.filter_recurring_allowed()

    @classmethod
    def get_non_recurring_accounts(cls) -> QuerySet:
        """Return direct debit records that disallow recurring collections."""
        return cls.filter_non_recurring()

    @classmethod
    def get_recent(cls, limit: int = 10) -> QuerySet:
        """Return the most recently created records."""
        if limit <= 0:
            return cls.get_queryset().none()

        return cls.get_queryset().order_by("-created_at")[:limit]

    @classmethod
    def get_recently_updated(cls, limit: int = 10) -> QuerySet:
        """Return the most recently updated records."""
        if limit <= 0:
            return cls.get_queryset().none()

        return cls.get_queryset().order_by("-updated_at")[:limit]

    @classmethod
    def get_by_ids(cls, direct_debit_ids) -> QuerySet:
        """Return records matching a collection of primary keys."""
        values = cls._normalize_values(direct_debit_ids)

        if not values:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(pk__in=values)

    @classmethod
    def get_distinct_debit_schemes(cls):
        """Return distinct debit scheme values in use."""
        return (
            cls.get_queryset()
            .order_by()
            .values_list("debit_scheme", flat=True)
            .distinct()
        )

    @classmethod
    def get_distinct_account_types(cls):
        """Return distinct account type values in use."""
        return (
            cls.get_queryset()
            .order_by()
            .values_list("account_type", flat=True)
            .distinct()
        )

    @classmethod
    def get_distinct_account_holder_types(cls):
        """Return distinct account holder classifications in use."""
        return (
            cls.get_queryset()
            .order_by()
            .values_list("account_holder_type", flat=True)
            .distinct()
        )

    @classmethod
    def get_distinct_bank_countries(cls):
        """Return distinct non-empty bank country codes."""
        return (
            cls.get_queryset()
            .exclude(bank_country="")
            .order_by()
            .values_list("bank_country", flat=True)
            .distinct()
        )

    @classmethod
    def get_distinct_currencies(cls):
        """Return distinct non-empty collection currencies."""
        return (
            cls.get_queryset()
            .exclude(currency="")
            .order_by()
            .values_list("currency", flat=True)
            .distinct()
        )

    @classmethod
    def get_distinct_bank_names(cls):
        """Return distinct non-empty bank display names."""
        return (
            cls.get_queryset()
            .exclude(bank_name="")
            .order_by()
            .values_list("bank_name", flat=True)
            .distinct()
        )

    @classmethod
    def count(cls) -> int:
        """Return the total number of direct debit records."""
        return cls.get_queryset().count()

    @classmethod
    def count_by_debit_scheme(cls, debit_scheme) -> int:
        """Count records using a particular debit scheme."""
        return cls.filter_by_debit_scheme(debit_scheme).count()

    @classmethod
    def count_by_account_type(cls, account_type) -> int:
        """Count records using a particular account type."""
        return cls.filter_by_account_type(account_type).count()

    @classmethod
    def count_by_bank_country(cls, country_code) -> int:
        """Count records associated with a particular bank country."""
        return cls.filter_by_bank_country(country_code).count()

    @classmethod
    def count_recurring_accounts(cls) -> int:
        """Count records that permit recurring collections."""
        return cls.filter_recurring_allowed().count()

    @classmethod
    def count_business_accounts(cls) -> int:
        """Count records belonging to business account holders."""
        return cls.filter_business_accounts().count()

    @staticmethod
    def _normalize_values(values, uppercase: bool = False) -> list:
        """
        Normalize scalar or iterable filter values.

        Model instances are converted to primary keys. Empty values are
        discarded, and duplicate values are removed while preserving order.
        """
        if values is None:
            return []

        if isinstance(values, (str, bytes)):
            items = [values]
        else:
            try:
                items = list(values)
            except TypeError:
                items = [values]

        normalized = []

        for value in items:
            if value is None:
                continue

            value = getattr(value, "pk", value)

            if isinstance(value, str):
                value = value.strip()

                if not value:
                    continue

                if uppercase:
                    value = value.upper()

            if value not in normalized:
                normalized.append(value)

        return normalized

    @classmethod
    def _normalize_related_ids(cls, values) -> list:
        """Normalize related model instances or primary keys."""
        return cls._normalize_values(values)