from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any, Iterable
from uuid import UUID

from django.db.models import Avg, Count, Max, Min, QuerySet, Sum
from django.utils import timezone

from core.finance.payment_providers.models.provider_monitoring.payment_provider_performance_metric import (
    PaymentProviderPerformanceMetric,
)


class PaymentProviderPerformanceMetricSelector:
    """
    Provides optimized read operations for payment provider performance metrics.

    This selector centralizes filtering, retrieval, aggregation, and time-series
    queries without performing database mutations.
    """

    model = PaymentProviderPerformanceMetric

    @classmethod
    def get_queryset(cls, include_provider: bool = True) -> QuerySet:
        """Return the base queryset with optional provider relationship loading."""
        queryset = cls.model.objects.all()

        if include_provider:
            queryset = queryset.select_related("provider")

        return queryset

    @classmethod
    def get_all(cls) -> QuerySet:
        """Return all performance metrics using the model's default ordering."""
        return cls.get_queryset()

    @classmethod
    def get_by_id(cls, metric_id: UUID | str) -> PaymentProviderPerformanceMetric | None:
        """Retrieve a metric by its UUID."""
        normalized_id = cls._normalize_uuid(metric_id)

        if normalized_id is None:
            return None

        return cls.get_queryset().filter(id=normalized_id).first()

    @classmethod
    def get_by_id_or_raise(
        cls,
        metric_id: UUID | str,
    ) -> PaymentProviderPerformanceMetric:
        """Retrieve a metric by UUID or raise the model's DoesNotExist exception."""
        normalized_id = cls._normalize_uuid(metric_id)

        if normalized_id is None:
            raise cls.model.DoesNotExist(
                f"Invalid payment provider performance metric ID: {metric_id}"
            )

        return cls.get_queryset().get(id=normalized_id)

    @classmethod
    def get_for_provider(
        cls,
        provider_id: UUID | str,
        limit: int | None = None,
    ) -> QuerySet:
        """Retrieve metrics belonging to a provider."""
        queryset = cls._filter_by_provider(provider_id)

        if limit is not None:
            queryset = queryset[:cls._normalize_limit(limit)]

        return queryset

    @classmethod
    def get_for_provider_and_type(
        cls,
        provider_id: UUID | str,
        metric_type: str,
        limit: int | None = None,
    ) -> QuerySet:
        """Retrieve metrics for a provider and metric type."""
        queryset = cls._filter_by_provider(provider_id).filter(
            metric_type=metric_type
        )

        if limit is not None:
            queryset = queryset[:cls._normalize_limit(limit)]

        return queryset

    @classmethod
    def get_latest_for_provider(
        cls,
        provider_id: UUID | str,
    ) -> PaymentProviderPerformanceMetric | None:
        """Retrieve the latest measurement for a provider."""
        return cls._filter_by_provider(provider_id).first()

    @classmethod
    def get_latest_for_providers(
        cls,
        provider_ids: Iterable[UUID | str],
        limit: int | None = None,
    ) -> QuerySet:
        """
        Retrieve metrics for multiple providers, ordered newest first.

        This returns the matching measurements for all supplied providers;
        it does not restrict the result to one measurement per provider.
        """
        normalized_ids = cls._normalize_uuid_list(provider_ids)

        if not normalized_ids:
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(
            provider_id__in=normalized_ids
        ).order_by("provider_id", "-measured_at", "-recorded_at")

        if limit is not None:
            queryset = queryset[:cls._normalize_limit(limit)]

        return queryset

    @classmethod
    def get_latest_for_provider_and_type(
        cls,
        provider_id: UUID | str,
        metric_type: str,
    ) -> PaymentProviderPerformanceMetric | None:
        """Retrieve the latest measurement of a specific type for a provider."""
        return (
            cls._filter_by_provider(provider_id)
            .filter(metric_type=metric_type)
            .first()
        )

    @classmethod
    def get_latest_per_metric_type(
        cls,
        provider_id: UUID | str | None = None,
        environment: str | None = None,
    ) -> QuerySet:
        """Retrieve the latest measurement for each metric type."""
        queryset = cls.get_queryset()

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)

            if normalized_id is None:
                return queryset.none()

            queryset = queryset.filter(provider_id=normalized_id)

        if environment:
            queryset = queryset.filter(environment=environment)

        return (
            queryset.order_by(
                "metric_type",
                "-measured_at",
                "-recorded_at",
            )
            .distinct("metric_type")
        )

    @classmethod
    def get_by_metric_type(
        cls,
        metric_type: str,
        limit: int | None = None,
    ) -> QuerySet:
        """Retrieve metrics of a specific type."""
        queryset = cls.get_queryset().filter(metric_type=metric_type)

        if limit is not None:
            queryset = queryset[:cls._normalize_limit(limit)]

        return queryset

    @classmethod
    def get_by_metric_types(
        cls,
        metric_types: Iterable[str],
        limit: int | None = None,
    ) -> QuerySet:
        """Retrieve metrics matching any of the supplied metric types."""
        normalized_types = cls._normalize_choice_list(
            metric_types,
            cls.model.MetricType,
        )

        if not normalized_types:
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(
            metric_type__in=normalized_types
        )

        if limit is not None:
            queryset = queryset[:cls._normalize_limit(limit)]

        return queryset

    @classmethod
    def get_by_environment(
        cls,
        environment: str,
        limit: int | None = None,
    ) -> QuerySet:
        """Retrieve metrics recorded in a specific environment."""
        queryset = cls.get_queryset().filter(environment=environment)

        if limit is not None:
            queryset = queryset[:cls._normalize_limit(limit)]

        return queryset

    @classmethod
    def get_by_environments(
        cls,
        environments: Iterable[str],
        limit: int | None = None,
    ) -> QuerySet:
        """Retrieve metrics matching any of the supplied environments."""
        normalized_environments = cls._normalize_choice_list(
            environments,
            cls.model.Environment,
        )

        if not normalized_environments:
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(
            environment__in=normalized_environments
        )

        if limit is not None:
            queryset = queryset[:cls._normalize_limit(limit)]

        return queryset

    @classmethod
    def get_by_source(
        cls,
        source: str,
        limit: int | None = None,
    ) -> QuerySet:
        """Retrieve metrics collected by a specific source."""
        normalized_source = cls._normalize_text(source)

        if not normalized_source:
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(source=normalized_source)

        if limit is not None:
            queryset = queryset[:cls._normalize_limit(limit)]

        return queryset

    @classmethod
    def get_by_measurement_key(
        cls,
        measurement_key: str,
        limit: int | None = None,
    ) -> QuerySet:
        """Retrieve metrics sharing a measurement key."""
        normalized_key = cls._normalize_text(measurement_key)

        if not normalized_key:
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(
            measurement_key=normalized_key
        )

        if limit is not None:
            queryset = queryset[:cls._normalize_limit(limit)]

        return queryset

    @classmethod
    def get_by_metric_name(
        cls,
        metric_name: str,
        limit: int | None = None,
    ) -> QuerySet:
        """Retrieve metrics matching a descriptive metric name."""
        normalized_name = cls._normalize_text(metric_name)

        if not normalized_name:
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(
            metric_name__iexact=normalized_name
        )

        if limit is not None:
            queryset = queryset[:cls._normalize_limit(limit)]

        return queryset

    @classmethod
    def get_by_unit(
        cls,
        unit: str,
        limit: int | None = None,
    ) -> QuerySet:
        """Retrieve metrics measured using a specific unit."""
        queryset = cls.get_queryset().filter(unit=unit)

        if limit is not None:
            queryset = queryset[:cls._normalize_limit(limit)]

        return queryset

    @classmethod
    def get_custom_metrics(
        cls,
        provider_id: UUID | str | None = None,
        limit: int | None = None,
    ) -> QuerySet:
        """Retrieve custom metric measurements."""
        queryset = cls.get_queryset().filter(
            metric_type=cls.model.MetricType.CUSTOM
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)

            if normalized_id is None:
                return queryset.none()

            queryset = queryset.filter(provider_id=normalized_id)

        if limit is not None:
            queryset = queryset[:cls._normalize_limit(limit)]

        return queryset

    @classmethod
    def get_percentage_metrics(
        cls,
        provider_id: UUID | str | None = None,
        limit: int | None = None,
    ) -> QuerySet:
        """Retrieve success, failure, error, and availability measurements."""
        percentage_types = [
            cls.model.MetricType.SUCCESS_RATE,
            cls.model.MetricType.FAILURE_RATE,
            cls.model.MetricType.ERROR_RATE,
            cls.model.MetricType.AVAILABILITY,
        ]

        queryset = cls.get_queryset().filter(
            metric_type__in=percentage_types
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)

            if normalized_id is None:
                return queryset.none()

            queryset = queryset.filter(provider_id=normalized_id)

        if limit is not None:
            queryset = queryset[:cls._normalize_limit(limit)]

        return queryset

    @classmethod
    def get_measured_between(
        cls,
        start: datetime,
        end: datetime,
        provider_id: UUID | str | None = None,
    ) -> QuerySet:
        """Retrieve measurements whose measured_at timestamp is in a range."""
        if not cls._is_valid_datetime_range(start, end):
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(
            measured_at__gte=start,
            measured_at__lte=end,
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)

            if normalized_id is None:
                return queryset.none()

            queryset = queryset.filter(provider_id=normalized_id)

        return queryset

    @classmethod
    def get_recorded_between(
        cls,
        start: datetime,
        end: datetime,
        provider_id: UUID | str | None = None,
    ) -> QuerySet:
        """Retrieve measurements whose recorded_at timestamp is in a range."""
        if not cls._is_valid_datetime_range(start, end):
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(
            recorded_at__gte=start,
            recorded_at__lte=end,
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)

            if normalized_id is None:
                return queryset.none()

            queryset = queryset.filter(provider_id=normalized_id)

        return queryset

    @classmethod
    def get_measured_since(
        cls,
        start: datetime,
        provider_id: UUID | str | None = None,
    ) -> QuerySet:
        """Retrieve measurements taken at or after a timestamp."""
        if not isinstance(start, datetime):
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(measured_at__gte=start)

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)

            if normalized_id is None:
                return queryset.none()

            queryset = queryset.filter(provider_id=normalized_id)

        return queryset

    @classmethod
    def get_measured_before(
        cls,
        end: datetime,
        provider_id: UUID | str | None = None,
    ) -> QuerySet:
        """Retrieve measurements taken at or before a timestamp."""
        if not isinstance(end, datetime):
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(measured_at__lte=end)

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)

            if normalized_id is None:
                return queryset.none()

            queryset = queryset.filter(provider_id=normalized_id)

        return queryset

    @classmethod
    def get_recent(
        cls,
        hours: int = 24,
        provider_id: UUID | str | None = None,
        metric_type: str | None = None,
    ) -> QuerySet:
        """Retrieve measurements from the most recent number of hours."""
        if not isinstance(hours, int) or hours < 0:
            return cls.get_queryset().none()

        cutoff = timezone.now() - timedelta(hours=hours)
        queryset = cls.get_queryset().filter(measured_at__gte=cutoff)

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)

            if normalized_id is None:
                return queryset.none()

            queryset = queryset.filter(provider_id=normalized_id)

        if metric_type:
            queryset = queryset.filter(metric_type=metric_type)

        return queryset

    @classmethod
    def get_recent_for_provider(
        cls,
        provider_id: UUID | str,
        hours: int = 24,
        limit: int | None = None,
    ) -> QuerySet:
        """Retrieve recent measurements for one provider."""
        queryset = cls.get_recent(
            hours=hours,
            provider_id=provider_id,
        )

        if limit is not None:
            queryset = queryset[:cls._normalize_limit(limit)]

        return queryset

    @classmethod
    def filter_metrics(
        cls,
        *,
        provider_id: UUID | str | None = None,
        provider_ids: Iterable[UUID | str] | None = None,
        metric_type: str | None = None,
        metric_types: Iterable[str] | None = None,
        metric_name: str | None = None,
        metric_name_contains: str | None = None,
        environment: str | None = None,
        environments: Iterable[str] | None = None,
        unit: str | None = None,
        units: Iterable[str] | None = None,
        source: str | None = None,
        source_contains: str | None = None,
        measurement_key: str | None = None,
        measured_from: datetime | None = None,
        measured_to: datetime | None = None,
        recorded_from: datetime | None = None,
        recorded_to: datetime | None = None,
        min_value: Decimal | int | float | str | None = None,
        max_value: Decimal | int | float | str | None = None,
        metadata_contains: dict[str, Any] | None = None,
    ) -> QuerySet:
        """Apply supported metric filters and return an optimized queryset."""
        queryset = cls.get_queryset()

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)

            if normalized_id is None:
                return queryset.none()

            queryset = queryset.filter(provider_id=normalized_id)

        if provider_ids is not None:
            normalized_ids = cls._normalize_uuid_list(provider_ids)

            if not normalized_ids:
                return queryset.none()

            queryset = queryset.filter(provider_id__in=normalized_ids)

        if metric_type:
            queryset = queryset.filter(metric_type=metric_type)

        if metric_types is not None:
            normalized_types = cls._normalize_choice_list(
                metric_types,
                cls.model.MetricType,
            )

            if not normalized_types:
                return queryset.none()

            queryset = queryset.filter(metric_type__in=normalized_types)

        if metric_name:
            queryset = queryset.filter(metric_name__iexact=metric_name.strip())

        if metric_name_contains:
            queryset = queryset.filter(
                metric_name__icontains=metric_name_contains.strip()
            )

        if environment:
            queryset = queryset.filter(environment=environment)

        if environments is not None:
            normalized_environments = cls._normalize_choice_list(
                environments,
                cls.model.Environment,
            )

            if not normalized_environments:
                return queryset.none()

            queryset = queryset.filter(
                environment__in=normalized_environments
            )

        if unit:
            queryset = queryset.filter(unit=unit)

        if units is not None:
            normalized_units = cls._normalize_choice_list(
                units,
                cls.model.Unit,
            )

            if not normalized_units:
                return queryset.none()

            queryset = queryset.filter(unit__in=normalized_units)

        if source:
            queryset = queryset.filter(source=source.strip().lower())

        if source_contains:
            queryset = queryset.filter(
                source__icontains=source_contains.strip().lower()
            )

        if measurement_key:
            queryset = queryset.filter(
                measurement_key=measurement_key.strip()
            )

        if measured_from is not None:
            if not isinstance(measured_from, datetime):
                return queryset.none()

            queryset = queryset.filter(measured_at__gte=measured_from)

        if measured_to is not None:
            if not isinstance(measured_to, datetime):
                return queryset.none()

            queryset = queryset.filter(measured_at__lte=measured_to)

        if recorded_from is not None:
            if not isinstance(recorded_from, datetime):
                return queryset.none()

            queryset = queryset.filter(recorded_at__gte=recorded_from)

        if recorded_to is not None:
            if not isinstance(recorded_to, datetime):
                return queryset.none()

            queryset = queryset.filter(recorded_at__lte=recorded_to)

        if (
            measured_from is not None
            and measured_to is not None
            and measured_from > measured_to
        ):
            return queryset.none()

        if (
            recorded_from is not None
            and recorded_to is not None
            and recorded_from > recorded_to
        ):
            return queryset.none()

        if min_value is not None:
            normalized_min = cls._normalize_decimal(min_value)

            if normalized_min is None:
                return queryset.none()

            queryset = queryset.filter(value__gte=normalized_min)

        if max_value is not None:
            normalized_max = cls._normalize_decimal(max_value)

            if normalized_max is None:
                return queryset.none()

            queryset = queryset.filter(value__lte=normalized_max)

        if min_value is not None and max_value is not None:
            if normalized_min > normalized_max:
                return queryset.none()

        if metadata_contains is not None:
            if not isinstance(metadata_contains, dict):
                return queryset.none()

            queryset = queryset.filter(metadata__contains=metadata_contains)

        return queryset

    @classmethod
    def search(
        cls,
        term: str,
        provider_id: UUID | str | None = None,
        limit: int | None = None,
    ) -> QuerySet:
        """Search metric names, types, sources, keys, and custom units."""
        normalized_term = cls._normalize_text(term)

        if not normalized_term:
            return cls.get_queryset().none()

        from django.db.models import Q

        queryset = cls.get_queryset().filter(
            Q(metric_name__icontains=normalized_term)
            | Q(metric_type__icontains=normalized_term)
            | Q(source__icontains=normalized_term)
            | Q(measurement_key__icontains=normalized_term)
            | Q(custom_unit__icontains=normalized_term)
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)

            if normalized_id is None:
                return queryset.none()

            queryset = queryset.filter(provider_id=normalized_id)

        if limit is not None:
            queryset = queryset[:cls._normalize_limit(limit)]

        return queryset

    @classmethod
    def get_metadata_value(
        cls,
        metric_id: UUID | str,
        key: str,
    ) -> Any:
        """Retrieve one top-level metadata value for a metric."""
        normalized_id = cls._normalize_uuid(metric_id)
        normalized_key = cls._normalize_text(key)

        if normalized_id is None or not normalized_key:
            return None

        metric = cls.model.objects.filter(id=normalized_id).only(
            "id",
            "metadata",
        ).first()

        if metric is None or not isinstance(metric.metadata, dict):
            return None

        return metric.metadata.get(normalized_key)

    @classmethod
    def get_by_metadata(
        cls,
        key: str,
        value: Any,
        provider_id: UUID | str | None = None,
    ) -> QuerySet:
        """Retrieve metrics whose metadata contains a key-value pair."""
        normalized_key = cls._normalize_text(key)

        if not normalized_key:
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(
            metadata__contains={normalized_key: value}
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)

            if normalized_id is None:
                return queryset.none()

            queryset = queryset.filter(provider_id=normalized_id)

        return queryset

    @classmethod
    def get_with_metadata(
        cls,
        provider_id: UUID | str | None = None,
    ) -> QuerySet:
        """Retrieve metrics with non-empty metadata."""
        queryset = cls.get_queryset().exclude(metadata={})

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)

            if normalized_id is None:
                return queryset.none()

            queryset = queryset.filter(provider_id=normalized_id)

        return queryset

    @classmethod
    def get_without_metadata(
        cls,
        provider_id: UUID | str | None = None,
    ) -> QuerySet:
        """Retrieve metrics with empty metadata."""
        queryset = cls.get_queryset().filter(metadata={})

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)

            if normalized_id is None:
                return queryset.none()

            queryset = queryset.filter(provider_id=normalized_id)

        return queryset

    @classmethod
    def get_provider_metric_counts(cls) -> QuerySet:
        """Return metric counts grouped by provider."""
        return (
            cls.model.objects.values("provider_id")
            .annotate(metric_count=Count("id"))
            .order_by("-metric_count")
        )

    @classmethod
    def get_metric_type_counts(
        cls,
        provider_id: UUID | str | None = None,
    ) -> QuerySet:
        """Return metric counts grouped by metric type."""
        queryset = cls.model.objects.all()

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)

            if normalized_id is None:
                return queryset.none().values("metric_type").annotate(
                    metric_count=Count("id")
                )

            queryset = queryset.filter(provider_id=normalized_id)

        return (
            queryset.values("metric_type")
            .annotate(metric_count=Count("id"))
            .order_by("-metric_count")
        )

    @classmethod
    def get_environment_counts(
        cls,
        provider_id: UUID | str | None = None,
    ) -> QuerySet:
        """Return metric counts grouped by environment."""
        queryset = cls.model.objects.all()

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)

            if normalized_id is None:
                return queryset.none().values("environment").annotate(
                    metric_count=Count("id")
                )

            queryset = queryset.filter(provider_id=normalized_id)

        return (
            queryset.values("environment")
            .annotate(metric_count=Count("id"))
            .order_by("-metric_count")
        )

    @classmethod
    def get_source_counts(
        cls,
        provider_id: UUID | str | None = None,
    ) -> QuerySet:
        """Return metric counts grouped by collection source."""
        queryset = cls.model.objects.all()

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)

            if normalized_id is None:
                return queryset.none().values("source").annotate(
                    metric_count=Count("id")
                )

            queryset = queryset.filter(provider_id=normalized_id)

        return (
            queryset.values("source")
            .annotate(metric_count=Count("id"))
            .order_by("-metric_count")
        )

    @classmethod
    def get_aggregate_statistics(
        cls,
        queryset: QuerySet | None = None,
    ) -> dict[str, Any]:
        """Return count, average, minimum, maximum, sum, and time boundaries."""
        queryset = queryset if queryset is not None else cls.model.objects.all()

        if not isinstance(queryset, QuerySet):
            raise TypeError("queryset must be a Django QuerySet.")

        result = queryset.aggregate(
            count=Count("id"),
            average=Avg("value"),
            minimum=Min("value"),
            maximum=Max("value"),
            total=Sum("value"),
            earliest_measurement=Min("measured_at"),
            latest_measurement=Max("measured_at"),
        )

        return {
            "count": result["count"] or 0,
            "average": result["average"],
            "minimum": result["minimum"],
            "maximum": result["maximum"],
            "total": result["total"],
            "earliest_measurement": result["earliest_measurement"],
            "latest_measurement": result["latest_measurement"],
        }

    @classmethod
    def get_provider_statistics(
        cls,
        provider_id: UUID | str,
        metric_type: str | None = None,
        environment: str | None = None,
        measured_from: datetime | None = None,
        measured_to: datetime | None = None,
    ) -> dict[str, Any]:
        """Return aggregate statistics for a provider's measurements."""
        queryset = cls._filter_by_provider(provider_id)

        if metric_type:
            queryset = queryset.filter(metric_type=metric_type)

        if environment:
            queryset = queryset.filter(environment=environment)

        if measured_from is not None:
            if not isinstance(measured_from, datetime):
                return cls._empty_statistics()

            queryset = queryset.filter(measured_at__gte=measured_from)

        if measured_to is not None:
            if not isinstance(measured_to, datetime):
                return cls._empty_statistics()

            queryset = queryset.filter(measured_at__lte=measured_to)

        if (
            measured_from is not None
            and measured_to is not None
            and measured_from > measured_to
        ):
            return cls._empty_statistics()

        return cls.get_aggregate_statistics(queryset)

    @classmethod
    def get_average_value(
        cls,
        provider_id: UUID | str | None = None,
        metric_type: str | None = None,
        environment: str | None = None,
    ) -> Decimal | None:
        """Return the average metric value for the supplied filters."""
        queryset = cls.model.objects.all()

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)

            if normalized_id is None:
                return None

            queryset = queryset.filter(provider_id=normalized_id)

        if metric_type:
            queryset = queryset.filter(metric_type=metric_type)

        if environment:
            queryset = queryset.filter(environment=environment)

        return queryset.aggregate(average=Avg("value"))["average"]

    @classmethod
    def get_metric_count(
        cls,
        provider_id: UUID | str | None = None,
        metric_type: str | None = None,
        environment: str | None = None,
    ) -> int:
        """Return the number of measurements matching the supplied filters."""
        queryset = cls.model.objects.all()

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)

            if normalized_id is None:
                return 0

            queryset = queryset.filter(provider_id=normalized_id)

        if metric_type:
            queryset = queryset.filter(metric_type=metric_type)

        if environment:
            queryset = queryset.filter(environment=environment)

        return queryset.count()

    @classmethod
    def has_metrics(
        cls,
        provider_id: UUID | str,
        metric_type: str | None = None,
    ) -> bool:
        """Check whether a provider has any recorded performance metrics."""
        queryset = cls._filter_by_provider(provider_id)

        if metric_type:
            queryset = queryset.filter(metric_type=metric_type)

        return queryset.exists()

    @classmethod
    def get_provider_metric_count(
        cls,
        provider_id: UUID | str,
    ) -> int:
        """Return the total number of measurements belonging to a provider."""
        return cls._filter_by_provider(provider_id).count()

    @classmethod
    def get_value_range(
        cls,
        provider_id: UUID | str | None = None,
        metric_type: str | None = None,
    ) -> dict[str, Decimal | None]:
        """Return the minimum and maximum measurement values."""
        queryset = cls.model.objects.all()

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)

            if normalized_id is None:
                return {"minimum": None, "maximum": None}

            queryset = queryset.filter(provider_id=normalized_id)

        if metric_type:
            queryset = queryset.filter(metric_type=metric_type)

        result = queryset.aggregate(
            minimum=Min("value"),
            maximum=Max("value"),
        )

        return result

    @classmethod
    def get_latest_measurement_time(
        cls,
        provider_id: UUID | str | None = None,
        metric_type: str | None = None,
    ) -> datetime | None:
        """Return the latest measured_at timestamp."""
        queryset = cls.model.objects.all()

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)

            if normalized_id is None:
                return None

            queryset = queryset.filter(provider_id=normalized_id)

        if metric_type:
            queryset = queryset.filter(metric_type=metric_type)

        return queryset.aggregate(latest=Max("measured_at"))["latest"]

    @classmethod
    def get_stale_metrics(
        cls,
        older_than: datetime | None = None,
        provider_id: UUID | str | None = None,
        metric_type: str | None = None,
    ) -> QuerySet:
        """Retrieve measurements older than a supplied cutoff timestamp."""
        cutoff = older_than or timezone.now()

        if not isinstance(cutoff, datetime):
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(measured_at__lt=cutoff)

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)

            if normalized_id is None:
                return queryset.none()

            queryset = queryset.filter(provider_id=normalized_id)

        if metric_type:
            queryset = queryset.filter(metric_type=metric_type)

        return queryset

    @classmethod
    def get_greater_than(
        cls,
        value: Decimal | int | float | str,
        provider_id: UUID | str | None = None,
        metric_type: str | None = None,
    ) -> QuerySet:
        """Retrieve measurements with values greater than the supplied value."""
        normalized_value = cls._normalize_decimal(value)

        if normalized_value is None:
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(value__gt=normalized_value)

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)

            if normalized_id is None:
                return queryset.none()

            queryset = queryset.filter(provider_id=normalized_id)

        if metric_type:
            queryset = queryset.filter(metric_type=metric_type)

        return queryset

    @classmethod
    def get_less_than(
        cls,
        value: Decimal | int | float | str,
        provider_id: UUID | str | None = None,
        metric_type: str | None = None,
    ) -> QuerySet:
        """Retrieve measurements with values less than the supplied value."""
        normalized_value = cls._normalize_decimal(value)

        if normalized_value is None:
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(value__lt=normalized_value)

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)

            if normalized_id is None:
                return queryset.none()

            queryset = queryset.filter(provider_id=normalized_id)

        if metric_type:
            queryset = queryset.filter(metric_type=metric_type)

        return queryset

    @classmethod
    def get_ordered_by_value(
        cls,
        descending: bool = True,
        provider_id: UUID | str | None = None,
        metric_type: str | None = None,
        limit: int | None = None,
    ) -> QuerySet:
        """Retrieve measurements ordered by numeric value."""
        ordering = "-value" if descending else "value"
        queryset = cls.get_queryset().order_by(ordering, "-measured_at")

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)

            if normalized_id is None:
                return queryset.none()

            queryset = queryset.filter(provider_id=normalized_id)

        if metric_type:
            queryset = queryset.filter(metric_type=metric_type)

        if limit is not None:
            queryset = queryset[:cls._normalize_limit(limit)]

        return queryset

    @classmethod
    def _filter_by_provider(
        cls,
        provider_id: UUID | str,
    ) -> QuerySet:
        """Return an optimized queryset filtered by provider UUID."""
        normalized_id = cls._normalize_uuid(provider_id)

        if normalized_id is None:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(provider_id=normalized_id)

    @staticmethod
    def _normalize_uuid(value: UUID | str | None) -> UUID | None:
        """Normalize a UUID value without raising conversion errors."""
        if value is None:
            return None

        if isinstance(value, UUID):
            return value

        try:
            return UUID(str(value).strip())
        except (ValueError, TypeError, AttributeError):
            return None

    @classmethod
    def _normalize_uuid_list(
        cls,
        values: Iterable[UUID | str] | None,
    ) -> list[UUID]:
        """Normalize an iterable of UUID values and discard invalid entries."""
        if values is None:
            return []

        if isinstance(values, (str, UUID)):
            values = [values]

        normalized = []

        for value in values:
            normalized_id = cls._normalize_uuid(value)

            if normalized_id is not None:
                normalized.append(normalized_id)

        return list(dict.fromkeys(normalized))

    @staticmethod
    def _normalize_text(value: str | None) -> str:
        """Normalize a text value for selector lookups."""
        if value is None:
            return ""

        return str(value).strip()

    @classmethod
    def _normalize_choice_list(
        cls,
        values: Iterable[str] | str | None,
        choices: Any,
    ) -> list[str]:
        """Normalize values against a Django TextChoices enumeration."""
        if values is None:
            return []

        if isinstance(values, str):
            values = [values]

        valid_values = {choice.value for choice in choices}
        normalized = []

        for value in values:
            if value is None:
                continue

            candidate = str(value).strip()

            if candidate in valid_values:
                normalized.append(candidate)

        return list(dict.fromkeys(normalized))

    @staticmethod
    def _normalize_limit(limit: int) -> int:
        """Normalize a result limit to a non-negative integer."""
        try:
            normalized = int(limit)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("limit must be a valid integer.") from exc

        if normalized < 0:
            raise ValueError("limit cannot be negative.")

        return normalized

    @staticmethod
    def _normalize_decimal(
        value: Decimal | int | float | str | None,
    ) -> Decimal | None:
        """Convert a numeric value to Decimal without raising conversion errors."""
        if value is None or isinstance(value, bool):
            return None

        try:
            normalized = Decimal(str(value).strip())
        except (InvalidOperation, ValueError, TypeError, AttributeError):
            return None

        if not normalized.is_finite():
            return None

        return normalized

    @staticmethod
    def _is_valid_datetime_range(
        start: datetime,
        end: datetime,
    ) -> bool:
        """Check that both timestamps are valid and ordered."""
        return (
            isinstance(start, datetime)
            and isinstance(end, datetime)
            and start <= end
        )

    @staticmethod
    def _empty_statistics() -> dict[str, Any]:
        """Return the standard empty aggregate-statistics structure."""
        return {
            "count": 0,
            "average": None,
            "minimum": None,
            "maximum": None,
            "total": None,
            "earliest_measurement": None,
            "latest_measurement": None,
        }