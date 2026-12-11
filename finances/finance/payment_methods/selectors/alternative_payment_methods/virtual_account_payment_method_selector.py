from datetime import timedelta

from django.db.models import Q, QuerySet
from django.utils import timezone

from core.finance.payment_methods.models.alternative_payment_methods.virtual_account_payment_method import (
    VirtualAccountPaymentMethod,
)


class VirtualAccountPaymentMethodSelector:
    """
    Provides optimized read operations for virtual account payment methods.

    Account numbers and provider references are sensitive financial
    identifiers. Callers must enforce authorization before exposing these
    values or returning records containing them.
    """

    model = VirtualAccountPaymentMethod

    @classmethod
    def get_queryset(cls) -> QuerySet:
        """Return the base queryset with commonly accessed relations loaded."""
        return cls.model.objects.select_related("payment_method")

    @classmethod
    def get_by_id(cls, account_id) -> VirtualAccountPaymentMethod | None:
        """Retrieve a virtual account by its primary key."""
        if not account_id:
            return None

        return cls.get_queryset().filter(pk=account_id).first()

    @classmethod
    def get_by_payment_method_id(
        cls,
        payment_method_id,
    ) -> VirtualAccountPaymentMethod | None:
        """Retrieve the virtual account associated with a payment method."""
        if not payment_method_id:
            return None

        return cls.get_queryset().filter(
            payment_method_id=payment_method_id,
        ).first()

    @classmethod
    def get_by_payment_method(
        cls,
        payment_method,
    ) -> VirtualAccountPaymentMethod | None:
        """Retrieve the virtual account associated with a payment method instance."""
        if not payment_method or not getattr(payment_method, "pk", None):
            return None

        return cls.get_by_payment_method_id(payment_method.pk)

    @classmethod
    def get_all(cls) -> QuerySet:
        """Return all virtual accounts using the model's default ordering."""
        return cls.get_queryset()

    @classmethod
    def filter_by_ids(cls, account_ids) -> QuerySet:
        """Filter virtual accounts by a collection of primary keys."""
        values = cls._normalize_values(account_ids)

        if not values:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(pk__in=values)

    @classmethod
    def filter_by_payment_method_ids(cls, payment_method_ids) -> QuerySet:
        """Filter virtual accounts by associated payment method IDs."""
        values = cls._normalize_values(payment_method_ids)

        if not values:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(payment_method_id__in=values)

    @classmethod
    def filter_by_account_type(cls, account_type: str) -> QuerySet:
        """Filter virtual accounts by account allocation type."""
        value = cls._normalize_string(account_type, uppercase=True)

        if not value:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(account_type=value)

    @classmethod
    def filter_by_account_types(cls, account_types) -> QuerySet:
        """Filter virtual accounts by multiple allocation types."""
        values = cls._normalize_string_values(
            account_types,
            uppercase=True,
        )

        if not values:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(account_type__in=values)

    @classmethod
    def filter_by_status(cls, status: str) -> QuerySet:
        """Filter virtual accounts by operational status."""
        value = cls._normalize_string(status, uppercase=True)

        if not value:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(status=value)

    @classmethod
    def filter_by_statuses(cls, statuses) -> QuerySet:
        """Filter virtual accounts by multiple operational statuses."""
        values = cls._normalize_string_values(
            statuses,
            uppercase=True,
        )

        if not values:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(status__in=values)

    @classmethod
    def get_pending(cls) -> QuerySet:
        """Return virtual accounts awaiting activation."""
        return cls.filter_by_status(
            cls.model.AccountStatus.PENDING,
        )

    @classmethod
    def get_active(cls) -> QuerySet:
        """Return active virtual accounts that are available and unexpired."""
        now = timezone.now()

        return cls.get_queryset().filter(
            status=cls.model.AccountStatus.ACTIVE,
            is_available=True,
        ).filter(
            Q(expires_at__isnull=True) | Q(expires_at__gt=now),
        )

    @classmethod
    def get_inactive(cls) -> QuerySet:
        """Return virtual accounts with inactive status."""
        return cls.filter_by_status(
            cls.model.AccountStatus.INACTIVE,
        )

    @classmethod
    def get_expired(cls) -> QuerySet:
        """Return accounts explicitly expired or whose expiration date has passed."""
        now = timezone.now()

        return cls.get_queryset().filter(
            Q(status=cls.model.AccountStatus.EXPIRED)
            | Q(expires_at__lte=now),
        )

    @classmethod
    def get_closed(cls) -> QuerySet:
        """Return closed virtual accounts."""
        return cls.filter_by_status(
            cls.model.AccountStatus.CLOSED,
        )

    @classmethod
    def get_available(cls) -> QuerySet:
        """Return accounts marked as available."""
        return cls.get_queryset().filter(is_available=True)

    @classmethod
    def get_unavailable(cls) -> QuerySet:
        """Return accounts marked as unavailable."""
        return cls.get_queryset().filter(is_available=False)

    @classmethod
    def get_usable(cls) -> QuerySet:
        """Return accounts currently usable according to the model's rules."""
        now = timezone.now()

        return cls.get_queryset().filter(
            status=cls.model.AccountStatus.ACTIVE,
            is_available=True,
        ).filter(
            Q(expires_at__isnull=True) | Q(expires_at__gt=now),
        )

    @classmethod
    def get_reusable(cls) -> QuerySet:
        """Return accounts that can be reused for subsequent payments."""
        return cls.get_queryset().filter(is_reusable=True)

    @classmethod
    def get_non_reusable(cls) -> QuerySet:
        """Return accounts that cannot be reused."""
        return cls.get_queryset().filter(is_reusable=False)

    @classmethod
    def get_available_for_payment(cls) -> QuerySet:
        """
        Return available accounts that are active and have not expired.

        This does not establish whether the associated central payment method
        is active, verified, or otherwise eligible for payment processing.
        """
        return cls.get_usable()

    @classmethod
    def filter_by_country_code(cls, country_code: str) -> QuerySet:
        """Filter virtual accounts by country code."""
        value = cls._normalize_string(country_code, uppercase=True)

        if not value:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(country_code=value)

    @classmethod
    def filter_by_country_codes(cls, country_codes) -> QuerySet:
        """Filter virtual accounts by multiple country codes."""
        values = cls._normalize_string_values(
            country_codes,
            uppercase=True,
        )

        if not values:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(country_code__in=values)

    @classmethod
    def filter_by_currency(cls, currency: str) -> QuerySet:
        """Filter virtual accounts by currency code."""
        value = cls._normalize_string(currency, uppercase=True)

        if not value:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(currency=value)

    @classmethod
    def filter_by_currencies(cls, currencies) -> QuerySet:
        """Filter virtual accounts by multiple currency codes."""
        values = cls._normalize_string_values(
            currencies,
            uppercase=True,
        )

        if not values:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(currency__in=values)

    @classmethod
    def filter_by_bank_code(cls, bank_code: str) -> QuerySet:
        """Filter virtual accounts by bank code."""
        value = cls._normalize_string(bank_code)

        if not value:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(bank_code__iexact=value)

    @classmethod
    def filter_by_bank_codes(cls, bank_codes) -> QuerySet:
        """Filter virtual accounts by multiple bank codes."""
        values = cls._normalize_string_values(bank_codes)

        if not values:
            return cls.get_queryset().none()

        query = Q()

        for value in values:
            query |= Q(bank_code__iexact=value)

        return cls.get_queryset().filter(query)

    @classmethod
    def filter_by_bank_name(cls, bank_name: str) -> QuerySet:
        """Filter virtual accounts by an exact bank name."""
        value = cls._normalize_string(bank_name)

        if not value:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(bank_name__iexact=value)

    @classmethod
    def search_by_bank_name(cls, bank_name: str) -> QuerySet:
        """Search virtual accounts by partial bank name."""
        value = cls._normalize_string(bank_name)

        if not value:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(bank_name__icontains=value)

    @classmethod
    def filter_by_provider_name(cls, provider_name: str) -> QuerySet:
        """Filter virtual accounts by an exact provider name."""
        value = cls._normalize_string(provider_name)

        if not value:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(provider_name__iexact=value)

    @classmethod
    def search_by_provider_name(cls, provider_name: str) -> QuerySet:
        """Search virtual accounts by partial provider name."""
        value = cls._normalize_string(provider_name)

        if not value:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(provider_name__icontains=value)

    @classmethod
    def get_by_provider_reference(
        cls,
        provider_reference: str,
    ) -> VirtualAccountPaymentMethod | None:
        """Retrieve an account by its provider-assigned reference."""
        value = cls._normalize_string(provider_reference)

        if not value:
            return None

        return cls.get_queryset().filter(
            provider_reference=value,
        ).first()

    @classmethod
    def filter_by_provider_reference(
        cls,
        provider_reference: str,
    ) -> QuerySet:
        """Filter virtual accounts by an exact provider reference."""
        value = cls._normalize_string(provider_reference)

        if not value:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            provider_reference=value,
        )

    @classmethod
    def search_by_provider_reference(
        cls,
        provider_reference: str,
    ) -> QuerySet:
        """Search virtual accounts by partial provider reference."""
        value = cls._normalize_string(provider_reference)

        if not value:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            provider_reference__icontains=value,
        )

    @classmethod
    def get_by_account_number(
        cls,
        account_number: str,
    ) -> VirtualAccountPaymentMethod | None:
        """Retrieve an account by its normalized account number."""
        value = cls._normalize_account_number(account_number)

        if not value:
            return None

        return cls.get_queryset().filter(
            account_number__iexact=value,
        ).first()

    @classmethod
    def filter_by_account_number(cls, account_number: str) -> QuerySet:
        """Filter virtual accounts by an exact normalized account number."""
        value = cls._normalize_account_number(account_number)

        if not value:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            account_number__iexact=value,
        )

    @classmethod
    def get_by_bank_account(
        cls,
        bank_code: str,
        account_number: str,
    ) -> VirtualAccountPaymentMethod | None:
        """Retrieve a virtual account using its bank code and account number."""
        normalized_bank_code = cls._normalize_string(bank_code)
        normalized_account_number = cls._normalize_account_number(
            account_number,
        )

        if not normalized_bank_code or not normalized_account_number:
            return None

        return cls.get_queryset().filter(
            bank_code__iexact=normalized_bank_code,
            account_number__iexact=normalized_account_number,
        ).first()

    @classmethod
    def filter_by_expiration_range(
        cls,
        start_at=None,
        end_at=None,
    ) -> QuerySet:
        """Filter accounts by an inclusive expiration-date range."""
        queryset = cls.get_queryset()

        if start_at is not None and end_at is not None and start_at > end_at:
            return queryset.none()

        if start_at is not None:
            queryset = queryset.filter(expires_at__gte=start_at)

        if end_at is not None:
            queryset = queryset.filter(expires_at__lte=end_at)

        return queryset

    @classmethod
    def get_expiring_soon(cls, days: int = 7) -> QuerySet:
        """Return active, available accounts expiring within the given days."""
        if days < 0:
            return cls.get_queryset().none()

        now = timezone.now()
        expiration_limit = now + timedelta(days=days)

        return cls.get_queryset().filter(
            status=cls.model.AccountStatus.ACTIVE,
            is_available=True,
            expires_at__gt=now,
            expires_at__lte=expiration_limit,
        )

    @classmethod
    def get_without_expiration(cls) -> QuerySet:
        """Return virtual accounts without an expiration date."""
        return cls.get_queryset().filter(expires_at__isnull=True)

    @classmethod
    def get_with_expiration(cls) -> QuerySet:
        """Return virtual accounts with an expiration date."""
        return cls.get_queryset().filter(expires_at__isnull=False)

    @classmethod
    def filter_by_reusability(cls, is_reusable: bool) -> QuerySet:
        """Filter virtual accounts by their reusability flag."""
        return cls.get_queryset().filter(is_reusable=is_reusable)

    @classmethod
    def filter_by_availability(cls, is_available: bool) -> QuerySet:
        """Filter virtual accounts by their availability flag."""
        return cls.get_queryset().filter(is_available=is_available)

    @classmethod
    def filter_by_country_and_currency(
        cls,
        country_code: str,
        currency: str,
    ) -> QuerySet:
        """Filter virtual accounts by country and currency."""
        normalized_country = cls._normalize_string(
            country_code,
            uppercase=True,
        )
        normalized_currency = cls._normalize_string(
            currency,
            uppercase=True,
        )

        if not normalized_country or not normalized_currency:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            country_code=normalized_country,
            currency=normalized_currency,
        )

    @classmethod
    def filter_by_bank_and_currency(
        cls,
        bank_code: str,
        currency: str,
    ) -> QuerySet:
        """Filter virtual accounts by bank code and currency."""
        normalized_bank_code = cls._normalize_string(bank_code)
        normalized_currency = cls._normalize_string(
            currency,
            uppercase=True,
        )

        if not normalized_bank_code or not normalized_currency:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            bank_code__iexact=normalized_bank_code,
            currency=normalized_currency,
        )

    @classmethod
    def search(
        cls,
        query: str,
        include_account_number: bool = False,
    ) -> QuerySet:
        """
        Search account display information and provider details.

        Account-number searching is disabled by default because account
        numbers are sensitive financial identifiers.
        """
        value = cls._normalize_string(query)

        if not value:
            return cls.get_queryset().none()

        filters = (
            Q(account_name__icontains=value)
            | Q(bank_name__icontains=value)
            | Q(bank_code__icontains=value)
            | Q(provider_name__icontains=value)
            | Q(provider_reference__icontains=value)
        )

        if include_account_number:
            normalized_account_number = cls._normalize_account_number(value)

            if normalized_account_number:
                filters |= Q(
                    account_number__icontains=normalized_account_number,
                )

        return cls.get_queryset().filter(filters)

    @classmethod
    def get_with_instructions(cls) -> QuerySet:
        """Return accounts containing customer-facing instructions."""
        return cls.get_queryset().exclude(instructions="")

    @classmethod
    def get_without_instructions(cls) -> QuerySet:
        """Return accounts without customer-facing instructions."""
        return cls.get_queryset().filter(instructions="")

    @classmethod
    def filter_by_metadata_key(cls, key: str) -> QuerySet:
        """Filter accounts whose metadata contains the specified key."""
        value = cls._normalize_string(key)

        if not value:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(metadata__has_key=value)

    @classmethod
    def filter_by_metadata_value(cls, key: str, value) -> QuerySet:
        """Filter accounts by an exact metadata key and value."""
        normalized_key = cls._normalize_string(key)

        if not normalized_key:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            **{f"metadata__{normalized_key}": value},
        )

    @classmethod
    def filter_by_payment_method_status(cls, status: str) -> QuerySet:
        """
        Filter accounts by the status of their associated payment method.

        The central PaymentMethod model remains responsible for its own
        lifecycle and status semantics.
        """
        value = cls._normalize_string(status, uppercase=True)

        if not value:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            payment_method__status=value,
        )

    @classmethod
    def filter_by_payment_method_type(cls, payment_method_type) -> QuerySet:
        """Filter accounts by their associated payment method type ID."""
        if not payment_method_type:
            return cls.get_queryset().none()

        value = getattr(payment_method_type, "pk", payment_method_type)

        if not value:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            payment_method__payment_method_type_id=value,
        )

    @classmethod
    def filter_by_payment_method_provider(cls, provider) -> QuerySet:
        """Filter accounts by their associated payment provider ID."""
        if not provider:
            return cls.get_queryset().none()

        value = getattr(provider, "pk", provider)

        if not value:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            payment_method__provider_id=value,
        )

    @classmethod
    def get_with_payment_method(cls) -> QuerySet:
        """Return accounts with an associated central payment method."""
        return cls.get_queryset().filter(
            payment_method__isnull=False,
        )

    @classmethod
    def get_with_provider_reference(cls) -> QuerySet:
        """Return accounts with a provider-assigned reference."""
        return cls.get_queryset().exclude(provider_reference="")

    @classmethod
    def get_without_provider_reference(cls) -> QuerySet:
        """Return accounts without a provider-assigned reference."""
        return cls.get_queryset().filter(provider_reference="")

    @classmethod
    def get_available_by_country_and_currency(
        cls,
        country_code: str,
        currency: str,
    ) -> QuerySet:
        """Return usable accounts for a specific country and currency."""
        return cls.get_usable().filter(
            country_code=cls._normalize_string(
                country_code,
                uppercase=True,
            ),
            currency=cls._normalize_string(
                currency,
                uppercase=True,
            ),
        )

    @classmethod
    def get_active_by_bank_code(cls, bank_code: str) -> QuerySet:
        """Return usable accounts belonging to a specific bank."""
        value = cls._normalize_string(bank_code)

        if not value:
            return cls.get_queryset().none()

        return cls.get_usable().filter(bank_code__iexact=value)

    @classmethod
    def get_collection(
        cls,
        account_type=None,
        status=None,
        country_code=None,
        currency=None,
        bank_code=None,
        provider_name=None,
        is_available=None,
        is_reusable=None,
        payment_method_id=None,
        expires_before=None,
        expires_after=None,
    ) -> QuerySet:
        """
        Return a filtered virtual account collection.

        Optional filters are combined using AND semantics. Unspecified
        filters do not restrict the queryset.
        """
        queryset = cls.get_queryset()

        if account_type is not None:
            value = cls._normalize_string(
                account_type,
                uppercase=True,
            )

            if not value:
                return queryset.none()

            queryset = queryset.filter(account_type=value)

        if status is not None:
            value = cls._normalize_string(status, uppercase=True)

            if not value:
                return queryset.none()

            queryset = queryset.filter(status=value)

        if country_code is not None:
            value = cls._normalize_string(
                country_code,
                uppercase=True,
            )

            if not value:
                return queryset.none()

            queryset = queryset.filter(country_code=value)

        if currency is not None:
            value = cls._normalize_string(currency, uppercase=True)

            if not value:
                return queryset.none()

            queryset = queryset.filter(currency=value)

        if bank_code is not None:
            value = cls._normalize_string(bank_code)

            if not value:
                return queryset.none()

            queryset = queryset.filter(bank_code__iexact=value)

        if provider_name is not None:
            value = cls._normalize_string(provider_name)

            if not value:
                return queryset.none()

            queryset = queryset.filter(
                provider_name__icontains=value,
            )

        if is_available is not None:
            queryset = queryset.filter(is_available=is_available)

        if is_reusable is not None:
            queryset = queryset.filter(is_reusable=is_reusable)

        if payment_method_id is not None:
            if not payment_method_id:
                return queryset.none()

            queryset = queryset.filter(
                payment_method_id=payment_method_id,
            )

        if expires_before is not None:
            queryset = queryset.filter(
                expires_at__lte=expires_before,
            )

        if expires_after is not None:
            queryset = queryset.filter(
                expires_at__gte=expires_after,
            )

        if (
            expires_before is not None
            and expires_after is not None
            and expires_after > expires_before
        ):
            return queryset.none()

        return queryset

    @classmethod
    def count_all(cls) -> int:
        """Return the total number of virtual accounts."""
        return cls.get_queryset().count()

    @classmethod
    def count_available(cls) -> int:
        """Return the number of accounts marked as available."""
        return cls.get_available().count()

    @classmethod
    def count_usable(cls) -> int:
        """Return the number of accounts currently usable for payment."""
        return cls.get_usable().count()

    @classmethod
    def count_by_status(cls, status: str) -> int:
        """Count virtual accounts with a specific status."""
        return cls.filter_by_status(status).count()

    @classmethod
    def count_by_account_type(cls, account_type: str) -> int:
        """Count virtual accounts with a specific allocation type."""
        return cls.filter_by_account_type(account_type).count()

    @classmethod
    def count_by_bank_code(cls, bank_code: str) -> int:
        """Count virtual accounts associated with a bank code."""
        return cls.filter_by_bank_code(bank_code).count()

    @classmethod
    def count_by_country_and_currency(
        cls,
        country_code: str,
        currency: str,
    ) -> int:
        """Count virtual accounts for a country and currency combination."""
        return cls.filter_by_country_and_currency(
            country_code,
            currency,
        ).count()

    @classmethod
    def exists_for_payment_method(cls, payment_method_id) -> bool:
        """Check whether a virtual account exists for a payment method."""
        if not payment_method_id:
            return False

        return cls.get_queryset().filter(
            payment_method_id=payment_method_id,
        ).exists()

    @classmethod
    def exists_for_bank_account(
        cls,
        bank_code: str,
        account_number: str,
    ) -> bool:
        """Check whether a bank account combination already exists."""
        normalized_bank_code = cls._normalize_string(bank_code)
        normalized_account_number = cls._normalize_account_number(
            account_number,
        )

        if not normalized_bank_code or not normalized_account_number:
            return False

        return cls.get_queryset().filter(
            bank_code__iexact=normalized_bank_code,
            account_number__iexact=normalized_account_number,
        ).exists()

    @classmethod
    def get_queryset_for_display(cls) -> QuerySet:
        """
        Return accounts in their default ordering for authorized display flows.

        This method does not mask account numbers in the database queryset.
        Consumers should use the model's masked_account_number property and
        enforce authorization before exposing account details.
        """
        return cls.get_queryset().order_by("-created_at")

    @staticmethod
    def _normalize_string(value, uppercase: bool = False) -> str:
        """Normalize a scalar string filter value."""
        if value is None:
            return ""

        normalized = str(value).strip()

        if uppercase:
            normalized = normalized.upper()

        return normalized

    @classmethod
    def _normalize_values(cls, values) -> list:
        """Normalize a scalar or iterable into a list of non-empty values."""
        if values is None:
            return []

        if isinstance(values, (str, bytes)):
            values = [values]

        try:
            normalized = list(values)
        except TypeError:
            normalized = [values]

        return [
            value
            for value in normalized
            if value is not None and value != ""
        ]

    @classmethod
    def _normalize_string_values(
        cls,
        values,
        uppercase: bool = False,
    ) -> list[str]:
        """Normalize a scalar or iterable of string values."""
        normalized = cls._normalize_values(values)

        result = []

        for value in normalized:
            item = cls._normalize_string(
                value,
                uppercase=uppercase,
            )

            if item:
                result.append(item)

        return list(dict.fromkeys(result))

    @staticmethod
    def _normalize_account_number(value) -> str:
        """Normalize account-number whitespace without changing its case."""
        if value is None:
            return ""

        return "".join(str(value).split())