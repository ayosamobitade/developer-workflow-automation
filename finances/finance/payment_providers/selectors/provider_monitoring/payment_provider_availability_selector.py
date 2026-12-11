from datetime import datetime
from typing import Any, Iterable

from django.db.models import Avg, Count, Max, Min, QuerySet, Sum
from django.utils import timezone

from core.finance.payment_providers.models.provider_monitoring.payment_provider_availability import (
    PaymentProviderAvailability,
)


class PaymentProviderAvailabilitySelector:
    model = PaymentProviderAvailability

    @classmethod
    def get_queryset(cls) -> QuerySet:
        return cls.model.objects.select_related("provider")

    @classmethod
    def get_by_id(cls, availability_id: Any) -> PaymentProviderAvailability | None:
        return cls.get_queryset().filter(pk=availability_id).first()

    @classmethod
    def get_by_id_or_raise(cls, availability_id: Any) -> PaymentProviderAvailability:
        return cls.get_queryset().get(pk=availability_id)

    @classmethod
    def get_by_ids(cls, availability_ids: Iterable[Any]) -> QuerySet:
        return cls.get_queryset().filter(pk__in=availability_ids)

    @classmethod
    def get_for_provider(cls, provider_id: Any) -> QuerySet:
        return cls.get_queryset().filter(provider_id=provider_id)

    @classmethod
    def get_for_providers(cls, provider_ids: Iterable[Any]) -> QuerySet:
        return cls.get_queryset().filter(provider_id__in=provider_ids)

    @classmethod
    def get_latest_for_provider(
        cls,
        provider_id: Any,
        *,
        environment: str | None = None,
        availability_type: str | None = None,
    ) -> PaymentProviderAvailability | None:
        queryset = cls.get_for_provider(provider_id)

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        if availability_type is not None:
            queryset = queryset.filter(availability_type=availability_type)

        return queryset.order_by("-checked_at", "-created_at").first()

    @classmethod
    def get_latest_for_providers(
        cls,
        provider_ids: Iterable[Any] | None = None,
        *,
        environment: str | None = None,
        availability_type: str | None = None,
        active_only: bool = False,
    ) -> QuerySet:
        queryset = cls.get_queryset()

        if provider_ids is not None:
            queryset = queryset.filter(provider_id__in=provider_ids)

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        if availability_type is not None:
            queryset = queryset.filter(availability_type=availability_type)

        if active_only:
            queryset = queryset.filter(is_active=True)

        return queryset.order_by(
            "provider_id",
            "-checked_at",
            "-created_at",
        ).distinct("provider_id")

    @classmethod
    def get_latest_active_for_provider(
        cls,
        provider_id: Any,
        *,
        environment: str | None = None,
    ) -> PaymentProviderAvailability | None:
        queryset = cls.get_for_provider(provider_id).filter(is_active=True)

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        return queryset.order_by("-checked_at", "-created_at").first()

    @classmethod
    def get_current_for_provider(
        cls,
        provider_id: Any,
        *,
        environment: str | None = None,
    ) -> QuerySet:
        queryset = cls.get_for_provider(provider_id).filter(
            availability_type=PaymentProviderAvailability.AvailabilityType.CURRENT,
            is_active=True,
            ended_at__isnull=True,
        )

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        return queryset.order_by("-checked_at", "-created_at")

    @classmethod
    def get_current_for_providers(
        cls,
        provider_ids: Iterable[Any] | None = None,
        *,
        environment: str | None = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            availability_type=PaymentProviderAvailability.AvailabilityType.CURRENT,
            is_active=True,
            ended_at__isnull=True,
        )

        if provider_ids is not None:
            queryset = queryset.filter(provider_id__in=provider_ids)

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        return queryset.order_by("-checked_at", "-created_at")

    @classmethod
    def get_available(cls) -> QuerySet:
        return cls.get_queryset().filter(
            status=PaymentProviderAvailability.Status.AVAILABLE,
            is_available=True,
        )

    @classmethod
    def get_partially_available(cls) -> QuerySet:
        return cls.get_queryset().filter(
            status=PaymentProviderAvailability.Status.PARTIALLY_AVAILABLE,
        )

    @classmethod
    def get_unavailable(cls) -> QuerySet:
        return cls.get_queryset().filter(
            status=PaymentProviderAvailability.Status.UNAVAILABLE,
            is_available=False,
        )

    @classmethod
    def get_degraded(cls) -> QuerySet:
        return cls.get_queryset().filter(
            status=PaymentProviderAvailability.Status.DEGRADED,
        )

    @classmethod
    def get_unknown(cls) -> QuerySet:
        return cls.get_queryset().filter(
            status=PaymentProviderAvailability.Status.UNKNOWN,
        )

    @classmethod
    def get_maintenance(cls) -> QuerySet:
        return cls.get_queryset().filter(
            status=PaymentProviderAvailability.Status.MAINTENANCE,
            is_available=False,
        )

    @classmethod
    def get_active(cls) -> QuerySet:
        return cls.get_queryset().filter(is_active=True)

    @classmethod
    def get_inactive(cls) -> QuerySet:
        return cls.get_queryset().filter(is_active=False)

    @classmethod
    def get_available_for_provider(
        cls,
        provider_id: Any,
        *,
        environment: str | None = None,
        active_only: bool = False,
    ) -> QuerySet:
        queryset = cls.get_for_provider(provider_id).filter(
            status=PaymentProviderAvailability.Status.AVAILABLE,
            is_available=True,
        )

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        if active_only:
            queryset = queryset.filter(is_active=True)

        return queryset

    @classmethod
    def get_unavailable_for_provider(
        cls,
        provider_id: Any,
        *,
        environment: str | None = None,
        active_only: bool = False,
    ) -> QuerySet:
        queryset = cls.get_for_provider(provider_id).filter(
            status=PaymentProviderAvailability.Status.UNAVAILABLE,
            is_available=False,
        )

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        if active_only:
            queryset = queryset.filter(is_active=True)

        return queryset

    @classmethod
    def get_by_status(cls, status: str) -> QuerySet:
        return cls.get_queryset().filter(status=status)

    @classmethod
    def get_by_statuses(cls, statuses: Iterable[str]) -> QuerySet:
        return cls.get_queryset().filter(status__in=statuses)

    @classmethod
    def get_by_environment(cls, environment: str) -> QuerySet:
        return cls.get_queryset().filter(environment=environment)

    @classmethod
    def get_by_environments(cls, environments: Iterable[str]) -> QuerySet:
        return cls.get_queryset().filter(environment__in=environments)

    @classmethod
    def get_by_availability_type(cls, availability_type: str) -> QuerySet:
        return cls.get_queryset().filter(availability_type=availability_type)

    @classmethod
    def get_by_availability_types(
        cls,
        availability_types: Iterable[str],
    ) -> QuerySet:
        return cls.get_queryset().filter(
            availability_type__in=availability_types,
        )

    @classmethod
    def get_current_records(cls) -> QuerySet:
        return cls.get_queryset().filter(
            availability_type=PaymentProviderAvailability.AvailabilityType.CURRENT,
            is_active=True,
            ended_at__isnull=True,
        )

    @classmethod
    def get_historical_records(cls) -> QuerySet:
        return cls.get_queryset().filter(
            availability_type=PaymentProviderAvailability.AvailabilityType.HISTORICAL,
        )

    @classmethod
    def get_scheduled_records(cls) -> QuerySet:
        return cls.get_queryset().filter(
            availability_type=PaymentProviderAvailability.AvailabilityType.SCHEDULED,
        )

    @classmethod
    def get_incident_records(cls) -> QuerySet:
        return cls.get_queryset().filter(
            availability_type=PaymentProviderAvailability.AvailabilityType.INCIDENT,
        )

    @classmethod
    def get_resolved_records(cls) -> QuerySet:
        return cls.get_queryset().filter(ended_at__isnull=False)

    @classmethod
    def get_unresolved_records(cls) -> QuerySet:
        return cls.get_queryset().filter(ended_at__isnull=True)

    @classmethod
    def get_for_environment_and_provider(
        cls,
        provider_id: Any,
        environment: str,
    ) -> QuerySet:
        return cls.get_for_provider(provider_id).filter(environment=environment)

    @classmethod
    def get_checked_between(
        cls,
        start: datetime,
        end: datetime,
        *,
        provider_id: Any | None = None,
        environment: str | None = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            checked_at__gte=start,
            checked_at__lte=end,
        )

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        return queryset

    @classmethod
    def get_started_between(
        cls,
        start: datetime,
        end: datetime,
        *,
        provider_id: Any | None = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            started_at__gte=start,
            started_at__lte=end,
        )

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        return queryset

    @classmethod
    def get_ended_between(
        cls,
        start: datetime,
        end: datetime,
        *,
        provider_id: Any | None = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            ended_at__gte=start,
            ended_at__lte=end,
        )

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        return queryset

    @classmethod
    def get_checked_after(
        cls,
        checked_at: datetime,
        *,
        provider_id: Any | None = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(checked_at__gte=checked_at)

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        return queryset

    @classmethod
    def get_checked_before(
        cls,
        checked_at: datetime,
        *,
        provider_id: Any | None = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(checked_at__lte=checked_at)

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        return queryset

    @classmethod
    def get_recent(
        cls,
        *,
        hours: int = 24,
        provider_id: Any | None = None,
        environment: str | None = None,
    ) -> QuerySet:
        cutoff = timezone.now() - timezone.timedelta(hours=hours)
        queryset = cls.get_queryset().filter(checked_at__gte=cutoff)

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        return queryset

    @classmethod
    def get_stale(
        cls,
        *,
        minutes: int = 60,
        provider_id: Any | None = None,
        environment: str | None = None,
        active_only: bool = True,
    ) -> QuerySet:
        cutoff = timezone.now() - timezone.timedelta(minutes=minutes)
        queryset = cls.get_queryset().filter(checked_at__lt=cutoff)

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        if active_only:
            queryset = queryset.filter(is_active=True)

        return queryset

    @classmethod
    def get_due_for_check(
        cls,
        *,
        at: datetime | None = None,
        provider_id: Any | None = None,
        environment: str | None = None,
    ) -> QuerySet:
        at = at or timezone.now()
        queryset = cls.get_queryset().filter(
            is_active=True,
            next_check_at__isnull=False,
            next_check_at__lte=at,
        )

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        return queryset

    @classmethod
    def get_scheduled_for_future(
        cls,
        *,
        at: datetime | None = None,
        provider_id: Any | None = None,
    ) -> QuerySet:
        at = at or timezone.now()
        queryset = cls.get_queryset().filter(
            availability_type=PaymentProviderAvailability.AvailabilityType.SCHEDULED,
            started_at__gt=at,
        )

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        return queryset

    @classmethod
    def get_periods_overlapping(
        cls,
        start: datetime,
        end: datetime,
        *,
        provider_id: Any | None = None,
        environment: str | None = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            models_q_period_overlaps(start, end),
        )

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        return queryset

    @classmethod
    def get_active_incidents(
        cls,
        *,
        provider_id: Any | None = None,
        environment: str | None = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            availability_type=PaymentProviderAvailability.AvailabilityType.INCIDENT,
            is_active=True,
            ended_at__isnull=True,
        )

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        return queryset

    @classmethod
    def get_incidents_for_provider(
        cls,
        provider_id: Any,
        *,
        include_resolved: bool = True,
    ) -> QuerySet:
        queryset = cls.get_for_provider(provider_id).filter(
            availability_type=PaymentProviderAvailability.AvailabilityType.INCIDENT,
        )

        if not include_resolved:
            queryset = queryset.filter(ended_at__isnull=True)

        return queryset

    @classmethod
    def get_with_minimum_availability(
        cls,
        percentage: Any,
        *,
        provider_id: Any | None = None,
        environment: str | None = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            availability_percentage__gte=percentage,
        )

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        return queryset

    @classmethod
    def get_with_maximum_availability(
        cls,
        percentage: Any,
        *,
        provider_id: Any | None = None,
        environment: str | None = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            availability_percentage__lte=percentage,
        )

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        return queryset

    @classmethod
    def get_with_availability_percentage(
        cls,
        *,
        provider_id: Any | None = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            availability_percentage__isnull=False,
        )

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        return queryset

    @classmethod
    def get_without_availability_percentage(
        cls,
        *,
        provider_id: Any | None = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            availability_percentage__isnull=True,
        )

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        return queryset

    @classmethod
    def get_with_downtime(
        cls,
        *,
        minimum_seconds: int | None = None,
        provider_id: Any | None = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            downtime_duration_seconds__isnull=False,
        )

        if minimum_seconds is not None:
            queryset = queryset.filter(
                downtime_duration_seconds__gte=minimum_seconds,
            )

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        return queryset

    @classmethod
    def get_with_uptime(
        cls,
        *,
        minimum_seconds: int | None = None,
        provider_id: Any | None = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            uptime_duration_seconds__isnull=False,
        )

        if minimum_seconds is not None:
            queryset = queryset.filter(
                uptime_duration_seconds__gte=minimum_seconds,
            )

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        return queryset

    @classmethod
    def search(
        cls,
        term: str,
        *,
        provider_id: Any | None = None,
        environment: str | None = None,
        status: str | None = None,
    ) -> QuerySet:
        from django.db.models import Q

        queryset = cls.get_queryset().filter(
            Q(name__icontains=term)
            | Q(description__icontains=term)
            | Q(source__icontains=term)
        )

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        if status is not None:
            queryset = queryset.filter(status=status)

        return queryset

    @classmethod
    def filter_availability(
        cls,
        *,
        provider_id: Any | None = None,
        provider_ids: Iterable[Any] | None = None,
        status: str | None = None,
        statuses: Iterable[str] | None = None,
        environment: str | None = None,
        environments: Iterable[str] | None = None,
        availability_type: str | None = None,
        availability_types: Iterable[str] | None = None,
        is_available: bool | None = None,
        is_active: bool | None = None,
        started_after: datetime | None = None,
        started_before: datetime | None = None,
        ended_after: datetime | None = None,
        ended_before: datetime | None = None,
        checked_after: datetime | None = None,
        checked_before: datetime | None = None,
        minimum_percentage: Any | None = None,
        maximum_percentage: Any | None = None,
        name: str | None = None,
        source: str | None = None,
        metadata: dict | None = None,
    ) -> QuerySet:
        queryset = cls.get_queryset()

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        if provider_ids is not None:
            queryset = queryset.filter(provider_id__in=provider_ids)

        if status is not None:
            queryset = queryset.filter(status=status)

        if statuses is not None:
            queryset = queryset.filter(status__in=statuses)

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        if environments is not None:
            queryset = queryset.filter(environment__in=environments)

        if availability_type is not None:
            queryset = queryset.filter(availability_type=availability_type)

        if availability_types is not None:
            queryset = queryset.filter(
                availability_type__in=availability_types,
            )

        if is_available is not None:
            queryset = queryset.filter(is_available=is_available)

        if is_active is not None:
            queryset = queryset.filter(is_active=is_active)

        if started_after is not None:
            queryset = queryset.filter(started_at__gte=started_after)

        if started_before is not None:
            queryset = queryset.filter(started_at__lte=started_before)

        if ended_after is not None:
            queryset = queryset.filter(ended_at__gte=ended_after)

        if ended_before is not None:
            queryset = queryset.filter(ended_at__lte=ended_before)

        if checked_after is not None:
            queryset = queryset.filter(checked_at__gte=checked_after)

        if checked_before is not None:
            queryset = queryset.filter(checked_at__lte=checked_before)

        if minimum_percentage is not None:
            queryset = queryset.filter(
                availability_percentage__gte=minimum_percentage,
            )

        if maximum_percentage is not None:
            queryset = queryset.filter(
                availability_percentage__lte=maximum_percentage,
            )

        if name is not None:
            queryset = queryset.filter(name__icontains=name)

        if source is not None:
            queryset = queryset.filter(source__icontains=source)

        if metadata is not None:
            queryset = queryset.filter(metadata__contains=metadata)

        return queryset

    @classmethod
    def get_distinct_provider_ids(
        cls,
        *,
        status: str | None = None,
        environment: str | None = None,
        is_active: bool | None = None,
    ) -> QuerySet:
        queryset = cls.model.objects.all()

        if status is not None:
            queryset = queryset.filter(status=status)

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        if is_active is not None:
            queryset = queryset.filter(is_active=is_active)

        return queryset.order_by().values_list(
            "provider_id",
            flat=True,
        ).distinct()

    @classmethod
    def get_provider_count(cls) -> int:
        return cls.model.objects.order_by().values("provider_id").distinct().count()

    @classmethod
    def get_count(
        cls,
        *,
        provider_id: Any | None = None,
        status: str | None = None,
        environment: str | None = None,
        is_active: bool | None = None,
    ) -> int:
        queryset = cls.model.objects.all()

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        if status is not None:
            queryset = queryset.filter(status=status)

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        if is_active is not None:
            queryset = queryset.filter(is_active=is_active)

        return queryset.count()

    @classmethod
    def get_status_counts(
        cls,
        *,
        provider_id: Any | None = None,
        environment: str | None = None,
    ) -> QuerySet:
        queryset = cls.model.objects.all()

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        return queryset.values("status").annotate(
            count=Count("id"),
        ).order_by("status")

    @classmethod
    def get_environment_counts(
        cls,
        *,
        provider_id: Any | None = None,
    ) -> QuerySet:
        queryset = cls.model.objects.all()

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        return queryset.values("environment").annotate(
            count=Count("id"),
        ).order_by("environment")

    @classmethod
    def get_availability_type_counts(
        cls,
        *,
        provider_id: Any | None = None,
    ) -> QuerySet:
        queryset = cls.model.objects.all()

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        return queryset.values("availability_type").annotate(
            count=Count("id"),
        ).order_by("availability_type")

    @classmethod
    def get_availability_statistics(
        cls,
        *,
        provider_id: Any | None = None,
        environment: str | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> dict:
        queryset = cls.model.objects.all()

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        if start is not None:
            queryset = queryset.filter(checked_at__gte=start)

        if end is not None:
            queryset = queryset.filter(checked_at__lte=end)

        return queryset.aggregate(
            total_records=Count("id"),
            available_records=Count(
                "id",
                filter=Q(
                    status=PaymentProviderAvailability.Status.AVAILABLE,
                    is_available=True,
                ),
            ),
            unavailable_records=Count(
                "id",
                filter=Q(
                    status=PaymentProviderAvailability.Status.UNAVAILABLE,
                ),
            ),
            degraded_records=Count(
                "id",
                filter=Q(status=PaymentProviderAvailability.Status.DEGRADED),
            ),
            average_availability=Avg("availability_percentage"),
            minimum_availability=Min("availability_percentage"),
            maximum_availability=Max("availability_percentage"),
            total_uptime_seconds=Sum("uptime_duration_seconds"),
            total_downtime_seconds=Sum("downtime_duration_seconds"),
        )

    @classmethod
    def get_provider_availability_statistics(
        cls,
        provider_id: Any,
        *,
        environment: str | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> dict:
        return cls.get_availability_statistics(
            provider_id=provider_id,
            environment=environment,
            start=start,
            end=end,
        )

    @classmethod
    def get_latest_status_for_provider(
        cls,
        provider_id: Any,
        *,
        environment: str | None = None,
    ) -> str | None:
        record = cls.get_latest_for_provider(
            provider_id,
            environment=environment,
        )
        return record.status if record else None

    @classmethod
    def provider_is_available(
        cls,
        provider_id: Any,
        *,
        environment: str | None = None,
    ) -> bool:
        record = cls.get_latest_for_provider(
            provider_id,
            environment=environment,
        )
        return bool(record and record.is_available)

    @classmethod
    def provider_has_availability_records(cls, provider_id: Any) -> bool:
        return cls.model.objects.filter(provider_id=provider_id).exists()

    @classmethod
    def provider_has_current_availability(
        cls,
        provider_id: Any,
        *,
        environment: str | None = None,
    ) -> bool:
        return cls.get_current_for_provider(
            provider_id,
            environment=environment,
        ).exists()

    @classmethod
    def provider_has_active_incidents(
        cls,
        provider_id: Any,
        *,
        environment: str | None = None,
    ) -> bool:
        return cls.get_active_incidents(
            provider_id=provider_id,
            environment=environment,
        ).exists()

    @classmethod
    def get_latest_available_for_provider(
        cls,
        provider_id: Any,
        *,
        environment: str | None = None,
    ) -> PaymentProviderAvailability | None:
        queryset = cls.get_for_provider(provider_id).filter(
            status=PaymentProviderAvailability.Status.AVAILABLE,
            is_available=True,
        )

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        return queryset.order_by("-checked_at", "-created_at").first()

    @classmethod
    def get_latest_unavailable_for_provider(
        cls,
        provider_id: Any,
        *,
        environment: str | None = None,
    ) -> PaymentProviderAvailability | None:
        queryset = cls.get_for_provider(provider_id).filter(
            status=PaymentProviderAvailability.Status.UNAVAILABLE,
            is_available=False,
        )

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        return queryset.order_by("-checked_at", "-created_at").first()

    @classmethod
    def get_latest_degraded_for_provider(
        cls,
        provider_id: Any,
        *,
        environment: str | None = None,
    ) -> PaymentProviderAvailability | None:
        queryset = cls.get_for_provider(provider_id).filter(
            status=PaymentProviderAvailability.Status.DEGRADED,
        )

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        return queryset.order_by("-checked_at", "-created_at").first()

    @classmethod
    def get_next_scheduled_check(
        cls,
        *,
        provider_id: Any | None = None,
        environment: str | None = None,
    ) -> PaymentProviderAvailability | None:
        queryset = cls.get_queryset().filter(
            is_active=True,
            next_check_at__isnull=False,
        )

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        return queryset.order_by("next_check_at").first()

    @classmethod
    def get_records_with_metadata_key(
        cls,
        key: str,
        *,
        provider_id: Any | None = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            metadata__has_key=key,
        )

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        return queryset

    @classmethod
    def get_records_by_metadata(
        cls,
        metadata: dict,
        *,
        provider_id: Any | None = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(metadata__contains=metadata)

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        return queryset

    @classmethod
    def get_records_by_source(
        cls,
        source: str,
        *,
        provider_id: Any | None = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(source__iexact=source)

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        return queryset

    @classmethod
    def get_records_by_name(
        cls,
        name: str,
        *,
        provider_id: Any | None = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(name__icontains=name)

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        return queryset

    @classmethod
    def get_records_without_next_check(
        cls,
        *,
        provider_id: Any | None = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(next_check_at__isnull=True)

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        return queryset

    @classmethod
    def get_records_with_next_check(
        cls,
        *,
        provider_id: Any | None = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(next_check_at__isnull=False)

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        return queryset

    @classmethod
    def get_longest_downtime_records(
        cls,
        *,
        limit: int = 10,
        provider_id: Any | None = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            downtime_duration_seconds__isnull=False,
        )

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        return queryset.order_by(
            "-downtime_duration_seconds",
            "-checked_at",
        )[:limit]

    @classmethod
    def get_longest_uptime_records(
        cls,
        *,
        limit: int = 10,
        provider_id: Any | None = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            uptime_duration_seconds__isnull=False,
        )

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        return queryset.order_by(
            "-uptime_duration_seconds",
            "-checked_at",
        )[:limit]

    @classmethod
    def get_highest_availability_records(
        cls,
        *,
        limit: int = 10,
        provider_id: Any | None = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            availability_percentage__isnull=False,
        )

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        return queryset.order_by(
            "-availability_percentage",
            "-checked_at",
        )[:limit]

    @classmethod
    def get_lowest_availability_records(
        cls,
        *,
        limit: int = 10,
        provider_id: Any | None = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            availability_percentage__isnull=False,
        )

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        return queryset.order_by(
            "availability_percentage",
            "-checked_at",
        )[:limit]

    @classmethod
    def get_latest_record_per_environment(
        cls,
        provider_id: Any,
    ) -> QuerySet:
        return cls.get_for_provider(provider_id).order_by(
            "environment",
            "-checked_at",
            "-created_at",
        ).distinct("environment")

    @classmethod
    def get_latest_record_per_availability_type(
        cls,
        provider_id: Any,
        *,
        environment: str | None = None,
    ) -> QuerySet:
        queryset = cls.get_for_provider(provider_id)

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        return queryset.order_by(
            "availability_type",
            "-checked_at",
            "-created_at",
        ).distinct("availability_type")

    @classmethod
    def get_records_for_provider_ordered(
        cls,
        provider_id: Any,
        *,
        newest_first: bool = True,
    ) -> QuerySet:
        ordering = ("-checked_at", "-created_at") if newest_first else (
            "checked_at",
            "created_at",
        )
        return cls.get_for_provider(provider_id).order_by(*ordering)

    @classmethod
    def get_records_for_provider_and_status(
        cls,
        provider_id: Any,
        status: str,
        *,
        environment: str | None = None,
    ) -> QuerySet:
        queryset = cls.get_for_provider(provider_id).filter(status=status)

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        return queryset

    @classmethod
    def get_records_for_provider_and_type(
        cls,
        provider_id: Any,
        availability_type: str,
        *,
        environment: str | None = None,
    ) -> QuerySet:
        queryset = cls.get_for_provider(provider_id).filter(
            availability_type=availability_type,
        )

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        return queryset

    @classmethod
    def get_records_due_for_check_count(
        cls,
        *,
        at: datetime | None = None,
        provider_id: Any | None = None,
    ) -> int:
        return cls.get_due_for_check(
            at=at,
            provider_id=provider_id,
        ).count()

    @classmethod
    def get_active_incident_count(
        cls,
        *,
        provider_id: Any | None = None,
    ) -> int:
        queryset = cls.get_active_incidents(provider_id=provider_id)
        return queryset.count()

    @classmethod
    def get_availability_percentage_average(
        cls,
        *,
        provider_id: Any | None = None,
        environment: str | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> Any:
        queryset = cls.model.objects.filter(
            availability_percentage__isnull=False,
        )

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        if start is not None:
            queryset = queryset.filter(checked_at__gte=start)

        if end is not None:
            queryset = queryset.filter(checked_at__lte=end)

        return queryset.aggregate(
            average=Avg("availability_percentage"),
        )["average"]

    @classmethod
    def get_uptime_downtime_totals(
        cls,
        *,
        provider_id: Any | None = None,
        environment: str | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> dict:
        queryset = cls.model.objects.all()

        if provider_id is not None:
            queryset = queryset.filter(provider_id=provider_id)

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        if start is not None:
            queryset = queryset.filter(checked_at__gte=start)

        if end is not None:
            queryset = queryset.filter(checked_at__lte=end)

        return queryset.aggregate(
            total_uptime_seconds=Sum("uptime_duration_seconds"),
            total_downtime_seconds=Sum("downtime_duration_seconds"),
        )


def models_q_period_overlaps(start: datetime, end: datetime):
    from django.db.models import Q

    return (
        Q(started_at__isnull=True)
        | Q(started_at__lte=end)
    ) & (
        Q(ended_at__isnull=True)
        | Q(ended_at__gte=start)
    )