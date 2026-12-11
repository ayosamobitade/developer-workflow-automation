from datetime import datetime

from django.db.models import Count, Q, QuerySet
from django.utils import timezone

from core.finance.payment_methods.models.audit_and_synchronization.payment_method_provider_reference import (
    PaymentMethodProviderReference,
)


class PaymentMethodProviderReferenceSelector:
    """
    Provides optimized, reusable query operations for provider references
    associated with payment methods.
    """

    model = PaymentMethodProviderReference

    @classmethod
    def get_queryset(cls) -> QuerySet:
        return cls.model.objects.select_related(
            "payment_method",
            "provider",
        )

    @classmethod
    def get_by_id(cls, reference_id):
        if not reference_id:
            return None

        return cls.get_queryset().filter(pk=reference_id).first()

    @classmethod
    def get_all(cls) -> QuerySet:
        return cls.get_queryset()

    @classmethod
    def get_for_payment_method(cls, payment_method) -> QuerySet:
        if not payment_method:
            return cls.get_queryset().none()

        payment_method_id = getattr(payment_method, "pk", payment_method)
        if not payment_method_id:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            payment_method_id=payment_method_id,
        )

    @classmethod
    def get_by_payment_method_id(cls, payment_method_id) -> QuerySet:
        if not payment_method_id:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            payment_method_id=payment_method_id,
        )

    @classmethod
    def get_for_provider(cls, provider) -> QuerySet:
        if not provider:
            return cls.get_queryset().none()

        provider_id = getattr(provider, "pk", provider)
        if not provider_id:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(provider_id=provider_id)

    @classmethod
    def get_by_provider_id(cls, provider_id) -> QuerySet:
        if not provider_id:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(provider_id=provider_id)

    @classmethod
    def get_by_reference(cls, reference) -> QuerySet:
        if not isinstance(reference, str) or not reference.strip():
            return cls.get_queryset().none()

        return cls.get_queryset().filter(reference=reference.strip())

    @classmethod
    def get_by_provider_reference(
        cls,
        provider,
        reference,
        environment=None,
    ) -> QuerySet:
        if not provider or not isinstance(reference, str):
            return cls.get_queryset().none()

        provider_id = getattr(provider, "pk", provider)
        if not provider_id or not reference.strip():
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(
            provider_id=provider_id,
            reference=reference.strip(),
        )

        if environment is not None:
            environment = cls._normalize_choice(environment)
            if environment not in cls.model.Environment.values:
                return cls.get_queryset().none()

            queryset = queryset.filter(environment=environment)

        return queryset

    @classmethod
    def get_by_provider_customer_reference(
        cls,
        provider,
        customer_reference,
        environment=None,
    ) -> QuerySet:
        if (
            not provider
            or not isinstance(customer_reference, str)
            or not customer_reference.strip()
        ):
            return cls.get_queryset().none()

        provider_id = getattr(provider, "pk", provider)
        if not provider_id:
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(
            provider_id=provider_id,
            provider_customer_reference=customer_reference.strip(),
        )

        if environment is not None:
            environment = cls._normalize_choice(environment)
            if environment not in cls.model.Environment.values:
                return cls.get_queryset().none()

            queryset = queryset.filter(environment=environment)

        return queryset

    @classmethod
    def get_by_provider_account_reference(
        cls,
        provider,
        account_reference,
        environment=None,
    ) -> QuerySet:
        if (
            not provider
            or not isinstance(account_reference, str)
            or not account_reference.strip()
        ):
            return cls.get_queryset().none()

        provider_id = getattr(provider, "pk", provider)
        if not provider_id:
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(
            provider_id=provider_id,
            provider_account_reference=account_reference.strip(),
        )

        if environment is not None:
            environment = cls._normalize_choice(environment)
            if environment not in cls.model.Environment.values:
                return cls.get_queryset().none()

            queryset = queryset.filter(environment=environment)

        return queryset

    @classmethod
    def get_by_reference_type(cls, reference_type) -> QuerySet:
        reference_type = cls._normalize_choice(reference_type)
        if reference_type not in cls.model.ReferenceType.values:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(reference_type=reference_type)

    @classmethod
    def get_by_environment(cls, environment) -> QuerySet:
        environment = cls._normalize_choice(environment)
        if environment not in cls.model.Environment.values:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(environment=environment)

    @classmethod
    def get_by_status(cls, status) -> QuerySet:
        status = cls._normalize_choice(status)
        if status not in cls.model.Status.values:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(status=status)

    @classmethod
    def get_active(cls) -> QuerySet:
        return cls.get_queryset().filter(
            is_active=True,
            status=cls.model.Status.ACTIVE,
        )

    @classmethod
    def get_inactive(cls) -> QuerySet:
        return cls.get_queryset().filter(
            Q(is_active=False)
            | Q(
                status__in=[
                    cls.model.Status.INACTIVE,
                    cls.model.Status.EXPIRED,
                    cls.model.Status.REVOKED,
                    cls.model.Status.FAILED,
                ]
            )
        )

    @classmethod
    def get_pending(cls) -> QuerySet:
        return cls.get_queryset().filter(
            status=cls.model.Status.PENDING,
            is_active=True,
        )

    @classmethod
    def get_expired(cls, at=None) -> QuerySet:
        at = at or timezone.now()

        return cls.get_queryset().filter(
            expires_at__isnull=False,
            expires_at__lte=at,
        )

    @classmethod
    def get_not_expired(cls, at=None) -> QuerySet:
        at = at or timezone.now()

        return cls.get_queryset().filter(
            Q(expires_at__isnull=True)
            | Q(expires_at__gt=at)
        )

    @classmethod
    def get_usable(cls, at=None) -> QuerySet:
        at = at or timezone.now()

        return cls.get_queryset().filter(
            is_active=True,
            status=cls.model.Status.ACTIVE,
        ).filter(
            Q(expires_at__isnull=True)
            | Q(expires_at__gt=at)
        )

    @classmethod
    def get_unusable(cls, at=None) -> QuerySet:
        at = at or timezone.now()

        return cls.get_queryset().filter(
            Q(is_active=False)
            | ~Q(status=cls.model.Status.ACTIVE)
            | Q(expires_at__lte=at)
        )

    @classmethod
    def get_primary(cls) -> QuerySet:
        return cls.get_queryset().filter(
            is_primary=True,
            is_active=True,
        )

    @classmethod
    def get_primary_for_payment_method(
        cls,
        payment_method,
        provider=None,
        environment=None,
    ) -> QuerySet:
        if not payment_method:
            return cls.get_queryset().none()

        payment_method_id = getattr(payment_method, "pk", payment_method)
        if not payment_method_id:
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(
            payment_method_id=payment_method_id,
            is_primary=True,
            is_active=True,
        )

        if provider is not None:
            provider_id = getattr(provider, "pk", provider)
            if not provider_id:
                return cls.get_queryset().none()

            queryset = queryset.filter(provider_id=provider_id)

        if environment is not None:
            environment = cls._normalize_choice(environment)
            if environment not in cls.model.Environment.values:
                return cls.get_queryset().none()

            queryset = queryset.filter(environment=environment)

        return queryset

    @classmethod
    def get_primary_for_provider(
        cls,
        provider,
        payment_method=None,
        environment=None,
    ) -> QuerySet:
        if not provider:
            return cls.get_queryset().none()

        provider_id = getattr(provider, "pk", provider)
        if not provider_id:
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(
            provider_id=provider_id,
            is_primary=True,
            is_active=True,
        )

        if payment_method is not None:
            payment_method_id = getattr(
                payment_method,
                "pk",
                payment_method,
            )
            if not payment_method_id:
                return cls.get_queryset().none()

            queryset = queryset.filter(
                payment_method_id=payment_method_id,
            )

        if environment is not None:
            environment = cls._normalize_choice(environment)
            if environment not in cls.model.Environment.values:
                return cls.get_queryset().none()

            queryset = queryset.filter(environment=environment)

        return queryset

    @classmethod
    def get_with_provider_metadata(cls) -> QuerySet:
        return cls.get_queryset().exclude(provider_metadata={})

    @classmethod
    def get_without_provider_metadata(cls) -> QuerySet:
        return cls.get_queryset().filter(provider_metadata={})

    @classmethod
    def get_synchronized(cls) -> QuerySet:
        return cls.get_queryset().filter(
            last_synchronized_at__isnull=False,
        )

    @classmethod
    def get_never_synchronized(cls) -> QuerySet:
        return cls.get_queryset().filter(
            last_synchronized_at__isnull=True,
        )

    @classmethod
    def get_expiring_before(cls, expires_at) -> QuerySet:
        if not expires_at:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            expires_at__isnull=False,
            expires_at__lte=expires_at,
        )

    @classmethod
    def get_expiring_between(
        cls,
        start,
        end,
    ) -> QuerySet:
        if not start or not end or start > end:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            expires_at__gte=start,
            expires_at__lte=end,
        )

    @classmethod
    def get_synchronized_between(
        cls,
        start,
        end,
    ) -> QuerySet:
        if not start or not end or start > end:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            last_synchronized_at__gte=start,
            last_synchronized_at__lte=end,
        )

    @classmethod
    def get_created_between(
        cls,
        start,
        end,
    ) -> QuerySet:
        if not start or not end or start > end:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            created_at__gte=start,
            created_at__lte=end,
        )

    @classmethod
    def get_updated_since(cls, timestamp) -> QuerySet:
        if not timestamp:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            updated_at__gte=timestamp,
        )

    @classmethod
    def get_recent(cls, limit=100) -> QuerySet:
        queryset = cls.get_queryset()

        if limit is None:
            return queryset

        try:
            limit = int(limit)
        except (TypeError, ValueError):
            return queryset.none()

        if limit <= 0:
            return queryset.none()

        return queryset[:limit]

    @classmethod
    def get_recent_for_payment_method(
        cls,
        payment_method,
        limit=100,
    ) -> QuerySet:
        queryset = cls.get_for_payment_method(payment_method)

        if limit is None:
            return queryset

        try:
            limit = int(limit)
        except (TypeError, ValueError):
            return queryset.none()

        if limit <= 0:
            return queryset.none()

        return queryset[:limit]

    @classmethod
    def get_recent_for_provider(
        cls,
        provider,
        limit=100,
    ) -> QuerySet:
        queryset = cls.get_for_provider(provider)

        if limit is None:
            return queryset

        try:
            limit = int(limit)
        except (TypeError, ValueError):
            return queryset.none()

        if limit <= 0:
            return queryset.none()

        return queryset[:limit]

    @classmethod
    def search(cls, query) -> QuerySet:
        if not isinstance(query, str) or not query.strip():
            return cls.get_queryset().none()

        query = query.strip()

        return cls.get_queryset().filter(
            Q(reference__icontains=query)
            | Q(provider_name__icontains=query)
            | Q(provider_customer_reference__icontains=query)
            | Q(provider_account_reference__icontains=query)
            | Q(provider__name__icontains=query)
            | Q(provider__code__icontains=query)
            | Q(payment_method__id__icontains=query)
        ).distinct()

    @classmethod
    def filter_by_payment_method(
        cls,
        queryset=None,
        payment_method=None,
    ) -> QuerySet:
        queryset = queryset if queryset is not None else cls.get_queryset()

        if not payment_method:
            return queryset.none()

        payment_method_id = getattr(payment_method, "pk", payment_method)
        if not payment_method_id:
            return queryset.none()

        return queryset.filter(payment_method_id=payment_method_id)

    @classmethod
    def filter_by_provider(
        cls,
        queryset=None,
        provider=None,
    ) -> QuerySet:
        queryset = queryset if queryset is not None else cls.get_queryset()

        if not provider:
            return queryset.none()

        provider_id = getattr(provider, "pk", provider)
        if not provider_id:
            return queryset.none()

        return queryset.filter(provider_id=provider_id)

    @classmethod
    def filter_by_reference_type(
        cls,
        queryset=None,
        reference_type=None,
    ) -> QuerySet:
        queryset = queryset if queryset is not None else cls.get_queryset()
        reference_type = cls._normalize_choice(reference_type)

        if reference_type not in cls.model.ReferenceType.values:
            return queryset.none()

        return queryset.filter(reference_type=reference_type)

    @classmethod
    def filter_by_environment(
        cls,
        queryset=None,
        environment=None,
    ) -> QuerySet:
        queryset = queryset if queryset is not None else cls.get_queryset()
        environment = cls._normalize_choice(environment)

        if environment not in cls.model.Environment.values:
            return queryset.none()

        return queryset.filter(environment=environment)

    @classmethod
    def filter_by_status(
        cls,
        queryset=None,
        status=None,
    ) -> QuerySet:
        queryset = queryset if queryset is not None else cls.get_queryset()
        status = cls._normalize_choice(status)

        if status not in cls.model.Status.values:
            return queryset.none()

        return queryset.filter(status=status)

    @classmethod
    def filter_by_reference(
        cls,
        queryset=None,
        reference=None,
    ) -> QuerySet:
        queryset = queryset if queryset is not None else cls.get_queryset()

        if not isinstance(reference, str) or not reference.strip():
            return queryset.none()

        return queryset.filter(reference=reference.strip())

    @classmethod
    def filter_by_primary(
        cls,
        queryset=None,
        is_primary=True,
    ) -> QuerySet:
        queryset = queryset if queryset is not None else cls.get_queryset()

        if not isinstance(is_primary, bool):
            return queryset.none()

        return queryset.filter(is_primary=is_primary)

    @classmethod
    def filter_by_active(
        cls,
        queryset=None,
        is_active=True,
    ) -> QuerySet:
        queryset = queryset if queryset is not None else cls.get_queryset()

        if not isinstance(is_active, bool):
            return queryset.none()

        return queryset.filter(is_active=is_active)

    @classmethod
    def filter_by_expiration(
        cls,
        queryset=None,
        expired=None,
        at=None,
    ) -> QuerySet:
        queryset = queryset if queryset is not None else cls.get_queryset()
        at = at or timezone.now()

        if expired is True:
            return queryset.filter(
                expires_at__isnull=False,
                expires_at__lte=at,
            )

        if expired is False:
            return queryset.filter(
                Q(expires_at__isnull=True)
                | Q(expires_at__gt=at)
            )

        return queryset

    @classmethod
    def filter_by_synchronization(
        cls,
        queryset=None,
        synchronized=None,
    ) -> QuerySet:
        queryset = queryset if queryset is not None else cls.get_queryset()

        if synchronized is True:
            return queryset.filter(
                last_synchronized_at__isnull=False,
            )

        if synchronized is False:
            return queryset.filter(
                last_synchronized_at__isnull=True,
            )

        return queryset

    @classmethod
    def filter_by_provider_metadata_key(
        cls,
        queryset=None,
        key=None,
    ) -> QuerySet:
        queryset = queryset if queryset is not None else cls.get_queryset()

        if not isinstance(key, str) or not key.strip():
            return queryset.none()

        return queryset.filter(
            provider_metadata__has_key=key.strip(),
        )

    @classmethod
    def filter_by_provider_metadata_value(
        cls,
        queryset=None,
        key=None,
        value=None,
    ) -> QuerySet:
        queryset = queryset if queryset is not None else cls.get_queryset()

        if not isinstance(key, str) or not key.strip():
            return queryset.none()

        return queryset.filter(
            **{f"provider_metadata__{key.strip()}": value}
        )

    @classmethod
    def get_collection(cls, **filters) -> QuerySet:
        queryset = cls.get_queryset()

        supported_filters = {
            "payment_method": cls.filter_by_payment_method,
            "provider": cls.filter_by_provider,
            "reference_type": cls.filter_by_reference_type,
            "environment": cls.filter_by_environment,
            "status": cls.filter_by_status,
            "reference": cls.filter_by_reference,
            "is_primary": cls.filter_by_primary,
            "is_active": cls.filter_by_active,
            "expired": cls.filter_by_expiration,
            "synchronized": cls.filter_by_synchronization,
        }

        for filter_name, filter_value in filters.items():
            filter_method = supported_filters.get(filter_name)

            if filter_method is None:
                continue

            if filter_name in {"expired", "synchronized"}:
                queryset = filter_method(
                    queryset=queryset,
                    **{filter_name: filter_value},
                )
            else:
                queryset = filter_method(
                    queryset=queryset,
                    **{filter_name: filter_value},
                )

        return queryset

    @classmethod
    def get_for_date_range(
        cls,
        start: datetime = None,
        end: datetime = None,
    ) -> QuerySet:
        if start and end and start > end:
            return cls.get_queryset().none()

        queryset = cls.get_queryset()

        if start:
            queryset = queryset.filter(created_at__gte=start)

        if end:
            queryset = queryset.filter(created_at__lte=end)

        return queryset

    @classmethod
    def get_by_metadata_key(cls, key) -> QuerySet:
        return cls.filter_by_provider_metadata_key(key=key)

    @classmethod
    def get_by_metadata_value(cls, key, value) -> QuerySet:
        return cls.filter_by_provider_metadata_value(
            key=key,
            value=value,
        )

    @classmethod
    def get_for_display(cls) -> QuerySet:
        return cls.get_queryset().only(
            "id",
            "payment_method",
            "provider",
            "provider_name",
            "reference_type",
            "reference",
            "environment",
            "status",
            "is_primary",
            "is_active",
            "expires_at",
            "created_at",
        )

    @classmethod
    def get_for_export(cls) -> QuerySet:
        return cls.get_queryset().only(
            "id",
            "payment_method",
            "provider",
            "provider_name",
            "reference_type",
            "reference",
            "environment",
            "status",
            "is_primary",
            "is_active",
            "provider_customer_reference",
            "provider_account_reference",
            "provider_metadata",
            "last_synchronized_at",
            "expires_at",
            "created_at",
            "updated_at",
        )

    @classmethod
    def count_all(cls) -> int:
        return cls.model.objects.count()

    @classmethod
    def count_for_payment_method(cls, payment_method) -> int:
        if not payment_method:
            return 0

        payment_method_id = getattr(payment_method, "pk", payment_method)
        if not payment_method_id:
            return 0

        return cls.model.objects.filter(
            payment_method_id=payment_method_id,
        ).count()

    @classmethod
    def count_for_provider(cls, provider) -> int:
        if not provider:
            return 0

        provider_id = getattr(provider, "pk", provider)
        if not provider_id:
            return 0

        return cls.model.objects.filter(
            provider_id=provider_id,
        ).count()

    @classmethod
    def count_by_reference_type(cls, reference_type) -> int:
        reference_type = cls._normalize_choice(reference_type)
        if reference_type not in cls.model.ReferenceType.values:
            return 0

        return cls.model.objects.filter(
            reference_type=reference_type,
        ).count()

    @classmethod
    def count_by_environment(cls, environment) -> int:
        environment = cls._normalize_choice(environment)
        if environment not in cls.model.Environment.values:
            return 0

        return cls.model.objects.filter(
            environment=environment,
        ).count()

    @classmethod
    def count_by_status(cls, status) -> int:
        status = cls._normalize_choice(status)
        if status not in cls.model.Status.values:
            return 0

        return cls.model.objects.filter(status=status).count()

    @classmethod
    def count_active(cls) -> int:
        return cls.model.objects.filter(
            is_active=True,
            status=cls.model.Status.ACTIVE,
        ).count()

    @classmethod
    def count_inactive(cls) -> int:
        return cls.get_inactive().count()

    @classmethod
    def count_expired(cls, at=None) -> int:
        return cls.get_expired(at=at).count()

    @classmethod
    def count_usable(cls, at=None) -> int:
        return cls.get_usable(at=at).count()

    @classmethod
    def count_primary(cls) -> int:
        return cls.model.objects.filter(
            is_primary=True,
            is_active=True,
        ).count()

    @classmethod
    def count_with_provider_metadata(cls) -> int:
        return cls.model.objects.exclude(provider_metadata={}).count()

    @classmethod
    def count_by_provider_and_status(cls) -> QuerySet:
        return cls.model.objects.values(
            "provider_id",
            "status",
        ).annotate(
            total=Count("id"),
        ).order_by(
            "provider_id",
            "status",
        )

    @classmethod
    def count_by_environment_and_status(cls) -> QuerySet:
        return cls.model.objects.values(
            "environment",
            "status",
        ).annotate(
            total=Count("id"),
        ).order_by(
            "environment",
            "status",
        )

    @classmethod
    def count_by_reference_type(cls) -> QuerySet:
        return cls.model.objects.values(
            "reference_type",
        ).annotate(
            total=Count("id"),
        ).order_by(
            "reference_type",
        )

    @classmethod
    def exists_for_payment_method(cls, payment_method) -> bool:
        if not payment_method:
            return False

        payment_method_id = getattr(payment_method, "pk", payment_method)
        if not payment_method_id:
            return False

        return cls.model.objects.filter(
            payment_method_id=payment_method_id,
        ).exists()

    @classmethod
    def exists_for_provider(cls, provider) -> bool:
        if not provider:
            return False

        provider_id = getattr(provider, "pk", provider)
        if not provider_id:
            return False

        return cls.model.objects.filter(
            provider_id=provider_id,
        ).exists()

    @classmethod
    def exists_for_reference(
        cls,
        provider,
        environment,
        reference,
    ) -> bool:
        if not provider or not isinstance(reference, str):
            return False

        provider_id = getattr(provider, "pk", provider)
        environment = cls._normalize_choice(environment)

        if (
            not provider_id
            or environment not in cls.model.Environment.values
            or not reference.strip()
        ):
            return False

        return cls.model.objects.filter(
            provider_id=provider_id,
            environment=environment,
            reference=reference.strip(),
        ).exists()

    @classmethod
    def exists_primary_for_payment_method(
        cls,
        payment_method,
        provider,
        environment=None,
    ) -> bool:
        if not payment_method or not provider:
            return False

        payment_method_id = getattr(payment_method, "pk", payment_method)
        provider_id = getattr(provider, "pk", provider)

        if not payment_method_id or not provider_id:
            return False

        queryset = cls.model.objects.filter(
            payment_method_id=payment_method_id,
            provider_id=provider_id,
            is_primary=True,
            is_active=True,
        )

        if environment is not None:
            environment = cls._normalize_choice(environment)
            if environment not in cls.model.Environment.values:
                return False

            queryset = queryset.filter(environment=environment)

        return queryset.exists()

    @classmethod
    def _normalize_choice(cls, value):
        if not isinstance(value, str):
            return ""

        return value.strip().upper()