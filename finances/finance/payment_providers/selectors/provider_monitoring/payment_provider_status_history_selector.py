from datetime import datetime
from typing import Any
from uuid import UUID

from django.db.models import Count, QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_monitoring.payment_provider_status_history import (
    PaymentProviderStatusHistory,
)


class PaymentProviderStatusHistorySelector:
    """
    Read-only query operations for payment provider status history.

    Querysets are optimized for the relationships commonly needed when
    displaying provider status transitions. Authorization and business
    mutations belong in the service layer.
    """

    @classmethod
    def get_queryset(cls) -> QuerySet[PaymentProviderStatusHistory]:
        """Return the optimized base queryset."""
        return (
            PaymentProviderStatusHistory.objects.select_related(
                "provider",
                "provider__provider_type",
                "previous_status",
                "new_status",
                "changed_by",
            )
            .order_by("-changed_at", "-created_at")
        )

    @classmethod
    def get_all(
        cls,
    ) -> QuerySet[PaymentProviderStatusHistory]:
        """Return all status history records."""
        return cls.get_queryset()

    @classmethod
    def get_by_id(
        cls,
        history_id: UUID | str,
    ) -> PaymentProviderStatusHistory | None:
        """Retrieve a history record by its UUID."""
        normalized_id = cls._normalize_uuid(history_id)

        if normalized_id is None:
            return None

        return cls.get_queryset().filter(pk=normalized_id).first()

    @classmethod
    def get_by_id_or_raise(
        cls,
        history_id: UUID | str,
    ) -> PaymentProviderStatusHistory:
        """Retrieve a history record or raise DoesNotExist."""
        normalized_id = cls._normalize_uuid(history_id)

        if normalized_id is None:
            raise PaymentProviderStatusHistory.DoesNotExist(
                "Invalid payment provider status history ID."
            )

        return cls.get_queryset().get(pk=normalized_id)

    @classmethod
    def get_for_provider(
        cls,
        provider_id: UUID | str,
    ) -> QuerySet[PaymentProviderStatusHistory]:
        """Return status history records belonging to a provider."""
        normalized_id = cls._normalize_uuid(provider_id)

        if normalized_id is None:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(provider_id=normalized_id)

    @classmethod
    def get_for_provider_by_id(
        cls,
        provider_id: UUID | str,
        history_id: UUID | str,
    ) -> PaymentProviderStatusHistory | None:
        """Retrieve a history record constrained to its provider."""
        normalized_provider_id = cls._normalize_uuid(provider_id)
        normalized_history_id = cls._normalize_uuid(history_id)

        if normalized_provider_id is None or normalized_history_id is None:
            return None

        return cls.get_queryset().filter(
            provider_id=normalized_provider_id,
            pk=normalized_history_id,
        ).first()

    @classmethod
    def get_latest_for_provider(
        cls,
        provider_id: UUID | str,
    ) -> PaymentProviderStatusHistory | None:
        """Return the most recent status history record for a provider."""
        normalized_id = cls._normalize_uuid(provider_id)

        if normalized_id is None:
            return None

        return (
            cls.get_queryset()
            .filter(provider_id=normalized_id)
            .order_by("-changed_at", "-created_at")
            .first()
        )

    @classmethod
    def get_latest_for_providers(
        cls,
        provider_ids: list[UUID | str],
    ) -> QuerySet[PaymentProviderStatusHistory]:
        """Return history records for the supplied providers."""
        normalized_ids = cls._normalize_uuid_list(provider_ids)

        if not normalized_ids:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            provider_id__in=normalized_ids,
        )

    @classmethod
    def get_for_status(
        cls,
        status_id: UUID | str,
    ) -> QuerySet[PaymentProviderStatusHistory]:
        """Return records where the supplied status is the new status."""
        normalized_id = cls._normalize_uuid(status_id)

        if normalized_id is None:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(new_status_id=normalized_id)

    @classmethod
    def get_transitions_from_status(
        cls,
        status_id: UUID | str,
    ) -> QuerySet[PaymentProviderStatusHistory]:
        """Return records representing transitions away from a status."""
        normalized_id = cls._normalize_uuid(status_id)

        if normalized_id is None:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(previous_status_id=normalized_id)

    @classmethod
    def get_transitions_between_statuses(
        cls,
        previous_status_id: UUID | str,
        new_status_id: UUID | str,
    ) -> QuerySet[PaymentProviderStatusHistory]:
        """Return records matching an exact status transition."""
        normalized_previous_id = cls._normalize_uuid(previous_status_id)
        normalized_new_id = cls._normalize_uuid(new_status_id)

        if (
            normalized_previous_id is None
            or normalized_new_id is None
        ):
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            previous_status_id=normalized_previous_id,
            new_status_id=normalized_new_id,
        )

    @classmethod
    def get_initial_status_records(
        cls,
    ) -> QuerySet[PaymentProviderStatusHistory]:
        """Return records representing initial provider statuses."""
        return cls.get_queryset().filter(previous_status__isnull=True)

    @classmethod
    def get_for_source(
        cls,
        source: str,
    ) -> QuerySet[PaymentProviderStatusHistory]:
        """Return records created by a specified source."""
        normalized_source = cls._normalize_text(source)

        if not normalized_source:
            return cls.get_queryset().filter(source="")

        return cls.get_queryset().filter(source=normalized_source)

    @classmethod
    def get_for_user(
        cls,
        user_id: UUID | str,
    ) -> QuerySet[PaymentProviderStatusHistory]:
        """Return status changes initiated by a user."""
        normalized_id = cls._normalize_uuid(user_id)

        if normalized_id is None:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(changed_by_id=normalized_id)

    @classmethod
    def get_system_initiated(
        cls,
    ) -> QuerySet[PaymentProviderStatusHistory]:
        """Return records without an associated initiating user."""
        return cls.get_queryset().filter(changed_by__isnull=True)

    @classmethod
    def get_with_user(
        cls,
    ) -> QuerySet[PaymentProviderStatusHistory]:
        """Return records associated with an initiating user."""
        return cls.get_queryset().filter(changed_by__isnull=False)

    @classmethod
    def get_changed_between(
        cls,
        start: datetime,
        end: datetime,
    ) -> QuerySet[PaymentProviderStatusHistory]:
        """Return records whose change timestamps fall within a range."""
        if not cls._is_valid_datetime_range(start, end):
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            changed_at__gte=start,
            changed_at__lte=end,
        )

    @classmethod
    def get_changed_since(
        cls,
        start: datetime,
    ) -> QuerySet[PaymentProviderStatusHistory]:
        """Return records changed at or after a timestamp."""
        if not isinstance(start, datetime):
            return cls.get_queryset().none()

        return cls.get_queryset().filter(changed_at__gte=start)

    @classmethod
    def get_changed_before(
        cls,
        end: datetime,
    ) -> QuerySet[PaymentProviderStatusHistory]:
        """Return records changed at or before a timestamp."""
        if not isinstance(end, datetime):
            return cls.get_queryset().none()

        return cls.get_queryset().filter(changed_at__lte=end)

    @classmethod
    def get_recent(
        cls,
        limit: int = 20,
    ) -> QuerySet[PaymentProviderStatusHistory]:
        """Return the most recent records, optionally limited."""
        queryset = cls.get_queryset()

        if limit <= 0:
            return queryset.none()

        return queryset[:limit]

    @classmethod
    def get_recent_for_provider(
        cls,
        provider_id: UUID | str,
        limit: int = 20,
    ) -> QuerySet[PaymentProviderStatusHistory]:
        """Return the most recent records for one provider."""
        queryset = cls.get_for_provider(provider_id)

        if limit <= 0:
            return queryset.none()

        return queryset[:limit]

    @classmethod
    def filter_records(
        cls,
        queryset: QuerySet[PaymentProviderStatusHistory] | None = None,
        *,
        provider_id: UUID | str | None = None,
        previous_status_id: UUID | str | None = None,
        new_status_id: UUID | str | None = None,
        changed_by_id: UUID | str | None = None,
        source: str | None = None,
        initial_only: bool | None = None,
        system_initiated: bool | None = None,
        changed_from: datetime | None = None,
        changed_to: datetime | None = None,
    ) -> QuerySet[PaymentProviderStatusHistory]:
        """
        Apply optional filters to a history queryset.

        Invalid supplied UUIDs produce an empty queryset rather than
        accidentally returning unfiltered records.
        """
        queryset = queryset if queryset is not None else cls.get_queryset()

        uuid_filters = {
            "provider_id": provider_id,
            "previous_status_id": previous_status_id,
            "new_status_id": new_status_id,
            "changed_by_id": changed_by_id,
        }

        for field, value in uuid_filters.items():
            if value is None:
                continue

            normalized_id = cls._normalize_uuid(value)

            if normalized_id is None:
                return queryset.none()

            queryset = queryset.filter(**{field: normalized_id})

        if source is not None:
            queryset = queryset.filter(
                source=cls._normalize_text(source),
            )

        if initial_only is True:
            queryset = queryset.filter(previous_status__isnull=True)
        elif initial_only is False:
            queryset = queryset.filter(previous_status__isnull=False)

        if system_initiated is True:
            queryset = queryset.filter(changed_by__isnull=True)
        elif system_initiated is False:
            queryset = queryset.filter(changed_by__isnull=False)

        if changed_from is not None:
            if not isinstance(changed_from, datetime):
                return queryset.none()

            queryset = queryset.filter(changed_at__gte=changed_from)

        if changed_to is not None:
            if not isinstance(changed_to, datetime):
                return queryset.none()

            queryset = queryset.filter(changed_at__lte=changed_to)

        if (
            changed_from is not None
            and changed_to is not None
            and changed_from > changed_to
        ):
            return queryset.none()

        return queryset

    @classmethod
    def search(
        cls,
        search_term: str,
        queryset: QuerySet[PaymentProviderStatusHistory] | None = None,
    ) -> QuerySet[PaymentProviderStatusHistory]:
        """
        Search status history snapshots, reasons, sources, and provider
        identification fields.
        """
        from django.db.models import Q

        normalized_term = cls._normalize_text(search_term)

        if not normalized_term:
            return (
                queryset if queryset is not None else cls.get_queryset()
            ).none()

        queryset = queryset if queryset is not None else cls.get_queryset()

        return queryset.filter(
            Q(previous_status_code__icontains=normalized_term)
            | Q(previous_status_name__icontains=normalized_term)
            | Q(new_status_code__icontains=normalized_term)
            | Q(new_status_name__icontains=normalized_term)
            | Q(reason__icontains=normalized_term)
            | Q(source__icontains=normalized_term)
            | Q(provider__code__icontains=normalized_term)
            | Q(provider__name__icontains=normalized_term)
        ).distinct()

    @classmethod
    def get_provider_counts_by_new_status(
        cls,
        provider_id: UUID | str,
    ) -> QuerySet:
        """Return grouped history counts by resulting status for a provider."""
        normalized_id = cls._normalize_uuid(provider_id)

        if normalized_id is None:
            return PaymentProviderStatusHistory.objects.none().values(
                "new_status_id",
                "new_status_code",
                "new_status_name",
            ).annotate(total=Count("id"))

        return (
            PaymentProviderStatusHistory.objects.filter(
                provider_id=normalized_id,
            )
            .values(
                "new_status_id",
                "new_status_code",
                "new_status_name",
            )
            .annotate(total=Count("id"))
            .order_by("-total", "new_status_name")
        )

    @classmethod
    def get_source_counts(
        cls,
        *,
        provider_id: UUID | str | None = None,
    ) -> QuerySet:
        """Return grouped history counts by source."""
        queryset = PaymentProviderStatusHistory.objects.all()

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)

            if normalized_id is None:
                return queryset.none().values("source").annotate(
                    total=Count("id")
                )

            queryset = queryset.filter(provider_id=normalized_id)

        return (
            queryset.values("source")
            .annotate(total=Count("id"))
            .order_by("-total", "source")
        )

    @classmethod
    def get_provider_history_count(
        cls,
        provider_id: UUID | str,
    ) -> int:
        """Return the number of status history records for a provider."""
        normalized_id = cls._normalize_uuid(provider_id)

        if normalized_id is None:
            return 0

        return PaymentProviderStatusHistory.objects.filter(
            provider_id=normalized_id,
        ).count()

    @classmethod
    def get_status_change_count(
        cls,
        *,
        provider_id: UUID | str | None = None,
        status_id: UUID | str | None = None,
        changed_from: datetime | None = None,
        changed_to: datetime | None = None,
    ) -> int:
        """Return the number of records matching the supplied criteria."""
        queryset = cls.get_queryset()

        queryset = cls.filter_records(
            queryset,
            provider_id=provider_id,
            new_status_id=status_id,
            changed_from=changed_from,
            changed_to=changed_to,
        )

        return queryset.count()

    @classmethod
    def has_history(
        cls,
        provider_id: UUID | str,
    ) -> bool:
        """Check whether a provider has any status history records."""
        normalized_id = cls._normalize_uuid(provider_id)

        if normalized_id is None:
            return False

        return PaymentProviderStatusHistory.objects.filter(
            provider_id=normalized_id,
        ).exists()

    @classmethod
    def has_status_transition(
        cls,
        provider_id: UUID | str,
        previous_status_id: UUID | str,
        new_status_id: UUID | str,
    ) -> bool:
        """Check whether a provider has recorded a specific transition."""
        normalized_provider_id = cls._normalize_uuid(provider_id)
        normalized_previous_id = cls._normalize_uuid(previous_status_id)
        normalized_new_id = cls._normalize_uuid(new_status_id)

        if (
            normalized_provider_id is None
            or normalized_previous_id is None
            or normalized_new_id is None
        ):
            return False

        return PaymentProviderStatusHistory.objects.filter(
            provider_id=normalized_provider_id,
            previous_status_id=normalized_previous_id,
            new_status_id=normalized_new_id,
        ).exists()

    @classmethod
    def get_for_metadata_value(
        cls,
        key: str,
        value: Any,
        *,
        provider_id: UUID | str | None = None,
    ) -> QuerySet[PaymentProviderStatusHistory]:
        """Filter records by a top-level JSON metadata key and value."""
        normalized_key = cls._normalize_text(key)

        if not normalized_key:
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(
            **{f"metadata__{normalized_key}": value}
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)

            if normalized_id is None:
                return queryset.none()

            queryset = queryset.filter(provider_id=normalized_id)

        return queryset

    @staticmethod
    def _normalize_uuid(value: UUID | str | None) -> UUID | None:
        """Normalize a UUID value, returning None when invalid."""
        if value is None:
            return None

        if isinstance(value, UUID):
            return value

        try:
            return UUID(str(value))
        except (TypeError, ValueError, AttributeError):
            return None

    @classmethod
    def _normalize_uuid_list(
        cls,
        values: list[UUID | str] | tuple[UUID | str, ...] | None,
    ) -> list[UUID]:
        """Normalize a collection of UUIDs and discard invalid values."""
        if not values:
            return []

        normalized = []

        for value in values:
            normalized_id = cls._normalize_uuid(value)

            if normalized_id is not None:
                normalized.append(normalized_id)

        return list(dict.fromkeys(normalized))

    @staticmethod
    def _normalize_text(value: str | None) -> str:
        """Strip surrounding whitespace and normalize text to lowercase."""
        if not isinstance(value, str):
            return ""

        return value.strip().lower()

    @staticmethod
    def _is_valid_datetime_range(
        start: datetime,
        end: datetime,
    ) -> bool:
        """Validate datetime range inputs and their ordering."""
        if not isinstance(start, datetime) or not isinstance(end, datetime):
            return False

        try:
            return start <= end
        except TypeError:
            return False