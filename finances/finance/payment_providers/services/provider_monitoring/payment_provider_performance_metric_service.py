from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Iterable
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_monitoring.payment_provider_performance_metric import (
    PaymentProviderPerformanceMetric,
)
from core.finance.payment_providers.selectors.provider_monitoring.payment_provider_performance_metric_selector import (
    PaymentProviderPerformanceMetricSelector,
)


class PaymentProviderPerformanceMetricService:
    """
    Handles business operations for payment provider performance metrics.

    Provides validated metric creation, updates, deletion, bulk recording,
    and access to performance measurements and aggregate statistics.
    Read operations are delegated to the corresponding selector.
    """

    model = PaymentProviderPerformanceMetric
    selector = PaymentProviderPerformanceMetricSelector

    @classmethod
    @transaction.atomic
    def create_metric(
        cls,
        *,
        provider: Any,
        metric_type: str,
        value: Decimal | int | float | str,
        unit: str | None = None,
        metric_name: str = "",
        custom_unit: str = "",
        environment: str | None = None,
        source: str = "",
        measurement_key: str = "",
        measured_at: datetime | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> PaymentProviderPerformanceMetric:
        """Create and validate a performance metric."""
        normalized_value = cls._normalize_value(value)

        metric = cls.model(
            provider=provider,
            metric_type=metric_type,
            metric_name=metric_name,
            value=normalized_value,
            unit=unit or cls.model.Unit.NONE,
            custom_unit=custom_unit,
            environment=environment or cls.model.Environment.UNKNOWN,
            source=source,
            measurement_key=measurement_key,
            measured_at=measured_at or timezone.now(),
            metadata={} if metadata is None else metadata,
        )

        metric.full_clean()
        metric.save()

        return metric

    @classmethod
    @transaction.atomic
    def record_metric(
        cls,
        **metric_data: Any,
    ) -> PaymentProviderPerformanceMetric:
        """
        Record one performance measurement.

        This is an alias for create_metric intended for measurement collection
        workflows.
        """
        return cls.create_metric(**metric_data)

    @classmethod
    @transaction.atomic
    def update_metric(
        cls,
        metric_id: UUID | str,
        *,
        updated_by: Any = None,
        **changes: Any,
    ) -> PaymentProviderPerformanceMetric:
        """
        Update a metric and validate the resulting model state.

        Only model fields that can be safely updated through this service are
        accepted. The metric ID, primary key, and automatically managed
        recorded_at timestamp cannot be changed.
        """
        metric = cls.get_metric_or_raise(metric_id)

        allowed_fields = {
            "provider",
            "metric_type",
            "metric_name",
            "value",
            "unit",
            "custom_unit",
            "environment",
            "source",
            "measurement_key",
            "measured_at",
            "metadata",
        }

        invalid_fields = set(changes) - allowed_fields

        if invalid_fields:
            raise ValidationError(
                {
                    field: "This field cannot be updated through the metric service."
                    for field in sorted(invalid_fields)
                }
            )

        if "value" in changes:
            changes["value"] = cls._normalize_value(changes["value"])

        for field, value in changes.items():
            setattr(metric, field, value)

        metric.full_clean()
        metric.save()

        return metric

    @classmethod
    @transaction.atomic
    def delete_metric(
        cls,
        metric_id: UUID | str,
    ) -> bool:
        """Delete a metric by ID and return whether a record was deleted."""
        metric = cls.get_metric_or_raise(metric_id)
        metric.delete()
        return True

    @classmethod
    @transaction.atomic
    def delete_metrics_for_provider(
        cls,
        provider_id: UUID | str,
    ) -> int:
        """Delete all performance metrics belonging to a provider."""
        normalized_provider_id = cls._normalize_uuid(provider_id)

        if normalized_provider_id is None:
            raise ValidationError(
                {"provider_id": "A valid provider UUID is required."}
            )

        deleted_count, _ = cls.model.objects.filter(
            provider_id=normalized_provider_id
        ).delete()

        return deleted_count

    @classmethod
    @transaction.atomic
    def bulk_record_metrics(
        cls,
        metrics: Iterable[dict[str, Any]],
        *,
        batch_size: int = 500,
    ) -> list[PaymentProviderPerformanceMetric]:
        """
        Validate and bulk-create performance measurements atomically.

        Each item must contain the required provider, metric_type, and value
        fields. Model validation is performed before insertion.
        """
        if isinstance(metrics, (str, bytes, dict)):
            raise ValidationError(
                {"metrics": "Metrics must be an iterable of metric dictionaries."}
            )

        try:
            metric_data = list(metrics)
        except TypeError as exc:
            raise ValidationError(
                {"metrics": "Metrics must be an iterable of metric dictionaries."}
            ) from exc

        if not metric_data:
            return []

        normalized_batch_size = cls._normalize_batch_size(batch_size)
        instances = []

        for index, data in enumerate(metric_data):
            if not isinstance(data, dict):
                raise ValidationError(
                    {
                        "metrics": (
                            f"Metric at index {index} must be a dictionary."
                        )
                    }
                )

            item = dict(data)

            if "provider" not in item:
                raise ValidationError(
                    {
                        "metrics": (
                            f"Metric at index {index} requires a provider."
                        )
                    }
                )

            if "metric_type" not in item:
                raise ValidationError(
                    {
                        "metrics": (
                            f"Metric at index {index} requires a metric_type."
                        )
                    }
                )

            if "value" not in item:
                raise ValidationError(
                    {
                        "metrics": (
                            f"Metric at index {index} requires a value."
                        )
                    }
                )

            item["value"] = cls._normalize_value(item["value"])
            item.setdefault("unit", cls.model.Unit.NONE)
            item.setdefault(
                "environment",
                cls.model.Environment.UNKNOWN,
            )
            item.setdefault("measured_at", timezone.now())
            item.setdefault("metadata", {})

            try:
                metric = cls.model(**item)
                metric.full_clean()
            except ValidationError as exc:
                raise ValidationError(
                    {
                        "metrics": {
                            index: exc.message_dict
                            if hasattr(exc, "message_dict")
                            else exc.messages
                        }
                    }
                ) from exc

            instances.append(metric)

        cls.model.objects.bulk_create(
            instances,
            batch_size=normalized_batch_size,
        )

        return instances

    @classmethod
    @transaction.atomic
    def update_metric_metadata(
        cls,
        metric_id: UUID | str,
        metadata: dict[str, Any],
        *,
        merge: bool = True,
    ) -> PaymentProviderPerformanceMetric:
        """Replace or merge a metric's metadata dictionary."""
        if not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": "Performance metric metadata must be a dictionary."}
            )

        metric = cls.get_metric_or_raise(metric_id)

        if merge:
            existing_metadata = (
                metric.metadata if isinstance(metric.metadata, dict) else {}
            )
            metric.metadata = {**existing_metadata, **metadata}
        else:
            metric.metadata = metadata

        metric.full_clean()
        metric.save()

        return metric

    @classmethod
    @transaction.atomic
    def remove_metric_metadata_key(
        cls,
        metric_id: UUID | str,
        key: str,
    ) -> PaymentProviderPerformanceMetric:
        """Remove a top-level metadata key from a metric."""
        normalized_key = cls._normalize_text(key)

        if not normalized_key:
            raise ValidationError(
                {"key": "A metadata key is required."}
            )

        metric = cls.get_metric_or_raise(metric_id)
        metadata = dict(metric.metadata or {})
        metadata.pop(normalized_key, None)
        metric.metadata = metadata
        metric.full_clean()
        metric.save()

        return metric

    @classmethod
    def get_metric(
        cls,
        metric_id: UUID | str,
    ) -> PaymentProviderPerformanceMetric | None:
        """Retrieve a metric by UUID, returning None when it does not exist."""
        return cls.selector.get_by_id(metric_id)

    @classmethod
    def get_metric_or_raise(
        cls,
        metric_id: UUID | str,
    ) -> PaymentProviderPerformanceMetric:
        """Retrieve a metric by UUID or raise DoesNotExist."""
        return cls.selector.get_by_id_or_raise(metric_id)

    @classmethod
    def get_all_metrics(cls):
        """Return all performance metrics."""
        return cls.selector.get_all()

    @classmethod
    def get_provider_metrics(
        cls,
        provider_id: UUID | str,
        *,
        limit: int | None = None,
    ):
        """Retrieve measurements belonging to one provider."""
        cls._validate_provider_id(provider_id)
        return cls.selector.get_for_provider(provider_id, limit=limit)

    @classmethod
    def get_provider_metrics_by_type(
        cls,
        provider_id: UUID | str,
        metric_type: str,
        *,
        limit: int | None = None,
    ):
        """Retrieve a provider's measurements for a specific metric type."""
        cls._validate_provider_id(provider_id)
        cls._validate_choice(metric_type, cls.model.MetricType, "metric_type")

        return cls.selector.get_for_provider_and_type(
            provider_id,
            metric_type,
            limit=limit,
        )

    @classmethod
    def get_latest_provider_metric(
        cls,
        provider_id: UUID | str,
    ) -> PaymentProviderPerformanceMetric | None:
        """Retrieve the latest measurement recorded for a provider."""
        cls._validate_provider_id(provider_id)
        return cls.selector.get_latest_for_provider(provider_id)

    @classmethod
    def get_latest_provider_metric_by_type(
        cls,
        provider_id: UUID | str,
        metric_type: str,
    ) -> PaymentProviderPerformanceMetric | None:
        """Retrieve the latest provider measurement for a metric type."""
        cls._validate_provider_id(provider_id)
        cls._validate_choice(metric_type, cls.model.MetricType, "metric_type")

        return cls.selector.get_latest_for_provider_and_type(
            provider_id,
            metric_type,
        )

    @classmethod
    def get_latest_metrics_for_providers(
        cls,
        provider_ids: Iterable[UUID | str],
        *,
        limit: int | None = None,
    ):
        """Retrieve measurements for multiple providers."""
        return cls.selector.get_latest_for_providers(
            provider_ids,
            limit=limit,
        )

    @classmethod
    def get_latest_metric_per_type(
        cls,
        *,
        provider_id: UUID | str | None = None,
        environment: str | None = None,
    ):
        """Retrieve the latest measurement for each metric type."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        if environment is not None:
            cls._validate_choice(
                environment,
                cls.model.Environment,
                "environment",
            )

        return cls.selector.get_latest_per_metric_type(
            provider_id=provider_id,
            environment=environment,
        )

    @classmethod
    def get_metrics_by_type(
        cls,
        metric_type: str,
        *,
        limit: int | None = None,
    ):
        """Retrieve measurements for a specific metric type."""
        cls._validate_choice(metric_type, cls.model.MetricType, "metric_type")
        return cls.selector.get_by_metric_type(metric_type, limit=limit)

    @classmethod
    def get_metrics_by_types(
        cls,
        metric_types: Iterable[str],
        *,
        limit: int | None = None,
    ):
        """Retrieve measurements matching any supplied metric type."""
        return cls.selector.get_by_metric_types(metric_types, limit=limit)

    @classmethod
    def get_metrics_by_environment(
        cls,
        environment: str,
        *,
        limit: int | None = None,
    ):
        """Retrieve measurements for a specific environment."""
        cls._validate_choice(
            environment,
            cls.model.Environment,
            "environment",
        )
        return cls.selector.get_by_environment(environment, limit=limit)

    @classmethod
    def get_metrics_by_environments(
        cls,
        environments: Iterable[str],
        *,
        limit: int | None = None,
    ):
        """Retrieve measurements for multiple environments."""
        return cls.selector.get_by_environments(
            environments,
            limit=limit,
        )

    @classmethod
    def get_metrics_by_source(
        cls,
        source: str,
        *,
        limit: int | None = None,
    ):
        """Retrieve measurements collected by a source."""
        return cls.selector.get_by_source(source, limit=limit)

    @classmethod
    def get_metrics_by_measurement_key(
        cls,
        measurement_key: str,
        *,
        limit: int | None = None,
    ):
        """Retrieve measurements sharing a measurement key."""
        return cls.selector.get_by_measurement_key(
            measurement_key,
            limit=limit,
        )

    @classmethod
    def get_metrics_by_name(
        cls,
        metric_name: str,
        *,
        limit: int | None = None,
    ):
        """Retrieve measurements by descriptive metric name."""
        return cls.selector.get_by_metric_name(
            metric_name,
            limit=limit,
        )

    @classmethod
    def get_metrics_by_unit(
        cls,
        unit: str,
        *,
        limit: int | None = None,
    ):
        """Retrieve measurements using a specific unit."""
        cls._validate_choice(unit, cls.model.Unit, "unit")
        return cls.selector.get_by_unit(unit, limit=limit)

    @classmethod
    def get_custom_metrics(
        cls,
        *,
        provider_id: UUID | str | None = None,
        limit: int | None = None,
    ):
        """Retrieve custom metric measurements."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_custom_metrics(
            provider_id=provider_id,
            limit=limit,
        )

    @classmethod
    def get_percentage_metrics(
        cls,
        *,
        provider_id: UUID | str | None = None,
        limit: int | None = None,
    ):
        """Retrieve percentage-based performance measurements."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_percentage_metrics(
            provider_id=provider_id,
            limit=limit,
        )

    @classmethod
    def get_metrics_measured_between(
        cls,
        start: datetime,
        end: datetime,
        *,
        provider_id: UUID | str | None = None,
    ):
        """Retrieve measurements within a measured_at time range."""
        cls._validate_datetime_range(start, end)

        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_measured_between(
            start,
            end,
            provider_id=provider_id,
        )

    @classmethod
    def get_metrics_recorded_between(
        cls,
        start: datetime,
        end: datetime,
        *,
        provider_id: UUID | str | None = None,
    ):
        """Retrieve measurements within a recorded_at time range."""
        cls._validate_datetime_range(start, end)

        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_recorded_between(
            start,
            end,
            provider_id=provider_id,
        )

    @classmethod
    def get_metrics_measured_since(
        cls,
        start: datetime,
        *,
        provider_id: UUID | str | None = None,
    ):
        """Retrieve measurements taken since a timestamp."""
        cls._validate_datetime(start, "start")

        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_measured_since(
            start,
            provider_id=provider_id,
        )

    @classmethod
    def get_metrics_measured_before(
        cls,
        end: datetime,
        *,
        provider_id: UUID | str | None = None,
    ):
        """Retrieve measurements taken before a timestamp."""
        cls._validate_datetime(end, "end")

        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_measured_before(
            end,
            provider_id=provider_id,
        )

    @classmethod
    def get_recent_metrics(
        cls,
        *,
        hours: int = 24,
        provider_id: UUID | str | None = None,
        metric_type: str | None = None,
    ):
        """Retrieve measurements from the most recent number of hours."""
        cls._validate_hours(hours)

        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        if metric_type is not None:
            cls._validate_choice(
                metric_type,
                cls.model.MetricType,
                "metric_type",
            )

        return cls.selector.get_recent(
            hours=hours,
            provider_id=provider_id,
            metric_type=metric_type,
        )

    @classmethod
    def get_recent_metrics_for_provider(
        cls,
        provider_id: UUID | str,
        *,
        hours: int = 24,
        limit: int | None = None,
    ):
        """Retrieve recent measurements for a provider."""
        cls._validate_provider_id(provider_id)
        cls._validate_hours(hours)

        return cls.selector.get_recent_for_provider(
            provider_id,
            hours=hours,
            limit=limit,
        )

    @classmethod
    def filter_metrics(cls, **filters: Any):
        """Retrieve metrics using the selector's supported filter options."""
        allowed_filters = {
            "provider_id",
            "provider_ids",
            "metric_type",
            "metric_types",
            "metric_name",
            "metric_name_contains",
            "environment",
            "environments",
            "unit",
            "units",
            "source",
            "source_contains",
            "measurement_key",
            "measured_from",
            "measured_to",
            "recorded_from",
            "recorded_to",
            "min_value",
            "max_value",
            "metadata_contains",
        }

        invalid_filters = set(filters) - allowed_filters

        if invalid_filters:
            raise ValidationError(
                {
                    field: "This filter is not supported."
                    for field in sorted(invalid_filters)
                }
            )

        normalized_filters = dict(filters)

        if "provider_id" in normalized_filters:
            normalized_filters["provider_id"] = cls._validate_provider_id(
                normalized_filters["provider_id"]
            )

        if "provider_ids" in normalized_filters:
            normalized_filters["provider_ids"] = cls._normalize_uuid_list(
                normalized_filters["provider_ids"]
            )

        if "min_value" in normalized_filters:
            normalized_filters["min_value"] = cls._normalize_value(
                normalized_filters["min_value"]
            )

        if "max_value" in normalized_filters:
            normalized_filters["max_value"] = cls._normalize_value(
                normalized_filters["max_value"]
            )

        return cls.selector.filter_metrics(**normalized_filters)

    @classmethod
    def search_metrics(
        cls,
        term: str,
        *,
        provider_id: UUID | str | None = None,
        limit: int | None = None,
    ):
        """Search metric names, types, sources, keys, and custom units."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.search(
            term,
            provider_id=provider_id,
            limit=limit,
        )

    @classmethod
    def get_metadata_value(
        cls,
        metric_id: UUID | str,
        key: str,
    ) -> Any:
        """Retrieve a top-level metadata value from a metric."""
        return cls.selector.get_metadata_value(metric_id, key)

    @classmethod
    def get_metrics_by_metadata(
        cls,
        key: str,
        value: Any,
        *,
        provider_id: UUID | str | None = None,
    ):
        """Retrieve measurements containing a metadata key-value pair."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_by_metadata(
            key,
            value,
            provider_id=provider_id,
        )

    @classmethod
    def get_metrics_with_metadata(
        cls,
        *,
        provider_id: UUID | str | None = None,
    ):
        """Retrieve measurements with non-empty metadata."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_with_metadata(provider_id=provider_id)

    @classmethod
    def get_metrics_without_metadata(
        cls,
        *,
        provider_id: UUID | str | None = None,
    ):
        """Retrieve measurements with empty metadata."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_without_metadata(provider_id=provider_id)

    @classmethod
    def get_provider_metric_counts(cls):
        """Return measurement counts grouped by provider."""
        return cls.selector.get_provider_metric_counts()

    @classmethod
    def get_metric_type_counts(
        cls,
        *,
        provider_id: UUID | str | None = None,
    ):
        """Return measurement counts grouped by metric type."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_metric_type_counts(provider_id=provider_id)

    @classmethod
    def get_environment_counts(
        cls,
        *,
        provider_id: UUID | str | None = None,
    ):
        """Return measurement counts grouped by environment."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_environment_counts(provider_id=provider_id)

    @classmethod
    def get_source_counts(
        cls,
        *,
        provider_id: UUID | str | None = None,
    ):
        """Return measurement counts grouped by source."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        return cls.selector.get_source_counts(provider_id=provider_id)

    @classmethod
    def get_aggregate_statistics(cls, queryset=None) -> dict[str, Any]:
        """Return aggregate statistics for a metric queryset."""
        return cls.selector.get_aggregate_statistics(queryset)

    @classmethod
    def get_provider_statistics(
        cls,
        provider_id: UUID | str,
        *,
        metric_type: str | None = None,
        environment: str | None = None,
        measured_from: datetime | None = None,
        measured_to: datetime | None = None,
    ) -> dict[str, Any]:
        """Return aggregate performance statistics for one provider."""
        cls._validate_provider_id(provider_id)

        if metric_type is not None:
            cls._validate_choice(
                metric_type,
                cls.model.MetricType,
                "metric_type",
            )

        if environment is not None:
            cls._validate_choice(
                environment,
                cls.model.Environment,
                "environment",
            )

        if measured_from is not None:
            cls._validate_datetime(measured_from, "measured_from")

        if measured_to is not None:
            cls._validate_datetime(measured_to, "measured_to")

        if (
            measured_from is not None
            and measured_to is not None
            and measured_from > measured_to
        ):
            raise ValidationError(
                {"measured_to": "The end timestamp must not precede the start."}
            )

        return cls.selector.get_provider_statistics(
            provider_id,
            metric_type=metric_type,
            environment=environment,
            measured_from=measured_from,
            measured_to=measured_to,
        )

    @classmethod
    def get_average_metric_value(
        cls,
        *,
        provider_id: UUID | str | None = None,
        metric_type: str | None = None,
        environment: str | None = None,
    ) -> Decimal | None:
        """Return the average measurement value for the supplied filters."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        if metric_type is not None:
            cls._validate_choice(
                metric_type,
                cls.model.MetricType,
                "metric_type",
            )

        if environment is not None:
            cls._validate_choice(
                environment,
                cls.model.Environment,
                "environment",
            )

        return cls.selector.get_average_value(
            provider_id=provider_id,
            metric_type=metric_type,
            environment=environment,
        )

    @classmethod
    def get_metric_count(
        cls,
        *,
        provider_id: UUID | str | None = None,
        metric_type: str | None = None,
        environment: str | None = None,
    ) -> int:
        """Return the number of measurements matching the supplied filters."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        if metric_type is not None:
            cls._validate_choice(
                metric_type,
                cls.model.MetricType,
                "metric_type",
            )

        if environment is not None:
            cls._validate_choice(
                environment,
                cls.model.Environment,
                "environment",
            )

        return cls.selector.get_metric_count(
            provider_id=provider_id,
            metric_type=metric_type,
            environment=environment,
        )

    @classmethod
    def provider_has_metrics(
        cls,
        provider_id: UUID | str,
        *,
        metric_type: str | None = None,
    ) -> bool:
        """Check whether a provider has recorded performance measurements."""
        cls._validate_provider_id(provider_id)

        if metric_type is not None:
            cls._validate_choice(
                metric_type,
                cls.model.MetricType,
                "metric_type",
            )

        return cls.selector.has_metrics(
            provider_id,
            metric_type=metric_type,
        )

    @classmethod
    def get_provider_metric_count(
        cls,
        provider_id: UUID | str,
    ) -> int:
        """Return the total number of measurements for a provider."""
        cls._validate_provider_id(provider_id)
        return cls.selector.get_provider_metric_count(provider_id)

    @classmethod
    def get_metric_value_range(
        cls,
        *,
        provider_id: UUID | str | None = None,
        metric_type: str | None = None,
    ) -> dict[str, Decimal | None]:
        """Return the minimum and maximum recorded values."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        if metric_type is not None:
            cls._validate_choice(
                metric_type,
                cls.model.MetricType,
                "metric_type",
            )

        return cls.selector.get_value_range(
            provider_id=provider_id,
            metric_type=metric_type,
        )

    @classmethod
    def get_latest_measurement_time(
        cls,
        *,
        provider_id: UUID | str | None = None,
        metric_type: str | None = None,
    ) -> datetime | None:
        """Return the latest measured_at timestamp for the supplied filters."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        if metric_type is not None:
            cls._validate_choice(
                metric_type,
                cls.model.MetricType,
                "metric_type",
            )

        return cls.selector.get_latest_measurement_time(
            provider_id=provider_id,
            metric_type=metric_type,
        )

    @classmethod
    def get_stale_metrics(
        cls,
        *,
        older_than: datetime | None = None,
        provider_id: UUID | str | None = None,
        metric_type: str | None = None,
    ):
        """Retrieve measurements older than a specified timestamp."""
        if older_than is not None:
            cls._validate_datetime(older_than, "older_than")

        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        if metric_type is not None:
            cls._validate_choice(
                metric_type,
                cls.model.MetricType,
                "metric_type",
            )

        return cls.selector.get_stale_metrics(
            older_than=older_than,
            provider_id=provider_id,
            metric_type=metric_type,
        )

    @classmethod
    def get_metrics_greater_than(
        cls,
        value: Decimal | int | float | str,
        *,
        provider_id: UUID | str | None = None,
        metric_type: str | None = None,
    ):
        """Retrieve measurements whose values exceed a threshold."""
        normalized_value = cls._normalize_value(value)

        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        if metric_type is not None:
            cls._validate_choice(
                metric_type,
                cls.model.MetricType,
                "metric_type",
            )

        return cls.selector.get_greater_than(
            normalized_value,
            provider_id=provider_id,
            metric_type=metric_type,
        )

    @classmethod
    def get_metrics_less_than(
        cls,
        value: Decimal | int | float | str,
        *,
        provider_id: UUID | str | None = None,
        metric_type: str | None = None,
    ):
        """Retrieve measurements whose values are below a threshold."""
        normalized_value = cls._normalize_value(value)

        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        if metric_type is not None:
            cls._validate_choice(
                metric_type,
                cls.model.MetricType,
                "metric_type",
            )

        return cls.selector.get_less_than(
            normalized_value,
            provider_id=provider_id,
            metric_type=metric_type,
        )

    @classmethod
    def get_metrics_ordered_by_value(
        cls,
        *,
        descending: bool = True,
        provider_id: UUID | str | None = None,
        metric_type: str | None = None,
        limit: int | None = None,
    ):
        """Retrieve measurements ordered by their numeric value."""
        if provider_id is not None:
            cls._validate_provider_id(provider_id)

        if metric_type is not None:
            cls._validate_choice(
                metric_type,
                cls.model.MetricType,
                "metric_type",
            )

        return cls.selector.get_ordered_by_value(
            descending=descending,
            provider_id=provider_id,
            metric_type=metric_type,
            limit=limit,
        )

    @classmethod
    def _validate_provider_id(cls, provider_id: UUID | str) -> UUID:
        normalized_id = cls._normalize_uuid(provider_id)

        if normalized_id is None:
            raise ValidationError(
                {"provider_id": "A valid provider UUID is required."}
            )

        return normalized_id

    @staticmethod
    def _normalize_uuid(value: UUID | str | None) -> UUID | None:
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
        if value is None:
            return ""

        return str(value).strip()

    @staticmethod
    def _normalize_value(
        value: Decimal | int | float | str,
    ) -> Decimal:
        if value is None or isinstance(value, bool):
            raise ValidationError(
                {"value": "A valid numeric measurement value is required."}
            )

        try:
            normalized = Decimal(str(value).strip())
        except (InvalidOperation, ValueError, TypeError, AttributeError) as exc:
            raise ValidationError(
                {"value": "The measurement value must be a valid number."}
            ) from exc

        if not normalized.is_finite():
            raise ValidationError(
                {"value": "The measurement value must be finite."}
            )

        if normalized < 0:
            raise ValidationError(
                {"value": "Performance metric values cannot be negative."}
            )

        return normalized

    @staticmethod
    def _validate_choice(
        value: str,
        choices: Any,
        field_name: str,
    ) -> str:
        normalized = str(value).strip() if value is not None else ""
        valid_values = {choice.value for choice in choices}

        if normalized not in valid_values:
            raise ValidationError(
                {
                    field_name: (
                        f"Invalid {field_name}. "
                        f"Expected one of: {', '.join(sorted(valid_values))}."
                    )
                }
            )

        return normalized

    @staticmethod
    def _validate_datetime(value: datetime, field_name: str) -> datetime:
        if not isinstance(value, datetime):
            raise ValidationError(
                {field_name: "A valid datetime value is required."}
            )

        return value

    @classmethod
    def _validate_datetime_range(
        cls,
        start: datetime,
        end: datetime,
    ) -> tuple[datetime, datetime]:
        cls._validate_datetime(start, "start")
        cls._validate_datetime(end, "end")

        if start > end:
            raise ValidationError(
                {"end": "The end timestamp must not precede the start."}
            )

        return start, end

    @staticmethod
    def _validate_hours(hours: int) -> int:
        if isinstance(hours, bool) or not isinstance(hours, int) or hours < 0:
            raise ValidationError(
                {"hours": "Hours must be a non-negative integer."}
            )

        return hours

    @staticmethod
    def _normalize_batch_size(batch_size: int) -> int:
        if (
            isinstance(batch_size, bool)
            or not isinstance(batch_size, int)
            or batch_size < 1
        ):
            raise ValidationError(
                {"batch_size": "Batch size must be a positive integer."}
            )

        return batch_size