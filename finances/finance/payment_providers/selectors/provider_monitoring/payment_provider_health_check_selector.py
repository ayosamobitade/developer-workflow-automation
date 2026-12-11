from datetime import datetime, timedelta
from typing import Any, Iterable
from uuid import UUID

from django.db.models import Avg, Count, Max, Min, Q, QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_monitoring.payment_provider_health_check import (
    PaymentProviderHealthCheck,
)


class PaymentProviderHealthCheckSelector:
    model = PaymentProviderHealthCheck

    @classmethod
    def get_queryset(
        cls,
        *,
        include_provider: bool = True,
        include_provider_details: bool = False,
    ) -> QuerySet:
        queryset = cls.model.objects.all()

        if include_provider:
            queryset = queryset.select_related("provider")

        if include_provider_details:
            queryset = queryset.prefetch_related(
                "provider__capabilities",
                "provider__categories",
            )

        return queryset.order_by("-checked_at", "-created_at")

    @classmethod
    def get_all(cls) -> QuerySet:
        return cls.get_queryset()

    @classmethod
    def _normalize_uuid(cls, value: Any) -> UUID | None:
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
        values: Iterable[Any] | None,
    ) -> list[UUID]:
        if values is None or isinstance(values, (str, bytes)):
            return []

        normalized = []
        for value in values:
            parsed = cls._normalize_uuid(value)
            if parsed is not None:
                normalized.append(parsed)

        return list(dict.fromkeys(normalized))

    @classmethod
    def _normalize_values(
        cls,
        values: Iterable[Any] | None,
    ) -> list[Any]:
        if values is None or isinstance(values, (str, bytes)):
            return []

        return list(dict.fromkeys(
            value for value in values if value is not None
        ))

    @classmethod
    def _normalize_datetime(
        cls,
        value: datetime | None,
    ) -> datetime | None:
        if value is None or not isinstance(value, datetime):
            return None

        if timezone.is_naive(value):
            return timezone.make_aware(value, timezone.get_current_timezone())

        return value

    @classmethod
    def get_by_id(cls, health_check_id: Any) -> PaymentProviderHealthCheck | None:
        normalized_id = cls._normalize_uuid(health_check_id)
        if normalized_id is None:
            return None

        return cls.get_queryset().filter(pk=normalized_id).first()

    @classmethod
    def get_by_id_or_raise(
        cls,
        health_check_id: Any,
    ) -> PaymentProviderHealthCheck:
        normalized_id = cls._normalize_uuid(health_check_id)
        return cls.get_queryset().get(pk=normalized_id)

    @classmethod
    def get_for_provider(
        cls,
        provider_id: Any,
        *,
        include_inactive: bool = True,
    ) -> QuerySet:
        normalized_id = cls._normalize_uuid(provider_id)
        if normalized_id is None:
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(provider_id=normalized_id)

        if not include_inactive:
            queryset = queryset.filter(is_active=True)

        return queryset

    @classmethod
    def get_for_providers(
        cls,
        provider_ids: Iterable[Any],
        *,
        include_inactive: bool = True,
    ) -> QuerySet:
        normalized_ids = cls._normalize_uuid_list(provider_ids)
        if not normalized_ids:
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(provider_id__in=normalized_ids)

        if not include_inactive:
            queryset = queryset.filter(is_active=True)

        return queryset

    @classmethod
    def get_latest_for_provider(
        cls,
        provider_id: Any,
        *,
        check_type: str | None = None,
        environment: str | None = None,
        active_only: bool = False,
    ) -> PaymentProviderHealthCheck | None:
        queryset = cls.get_for_provider(provider_id)

        if check_type:
            queryset = queryset.filter(check_type=check_type)

        if environment:
            queryset = queryset.filter(environment=environment)

        if active_only:
            queryset = queryset.filter(is_active=True)

        return queryset.first()

    @classmethod
    def get_latest_for_provider_and_type(
        cls,
        provider_id: Any,
        check_type: str,
        *,
        environment: str | None = None,
    ) -> PaymentProviderHealthCheck | None:
        return cls.get_latest_for_provider(
            provider_id,
            check_type=check_type,
            environment=environment,
        )

    @classmethod
    def get_latest_for_provider_and_environment(
        cls,
        provider_id: Any,
        environment: str,
        *,
        check_type: str | None = None,
    ) -> PaymentProviderHealthCheck | None:
        return cls.get_latest_for_provider(
            provider_id,
            check_type=check_type,
            environment=environment,
        )

    @classmethod
    def get_latest_for_providers(
        cls,
        provider_ids: Iterable[Any],
        *,
        check_type: str | None = None,
        environment: str | None = None,
        active_only: bool = False,
    ) -> QuerySet:
        queryset = cls.get_for_providers(provider_ids)

        if check_type:
            queryset = queryset.filter(check_type=check_type)

        if environment:
            queryset = queryset.filter(environment=environment)

        if active_only:
            queryset = queryset.filter(is_active=True)

        return queryset.order_by(
            "provider_id",
            "-checked_at",
            "-created_at",
        ).distinct("provider_id")

    @classmethod
    def get_latest_checks(cls, limit: int = 10) -> QuerySet:
        queryset = cls.get_queryset()

        if limit <= 0:
            return queryset.none()

        return queryset[:limit]

    @classmethod
    def get_latest_checks_for_provider(
        cls,
        provider_id: Any,
        limit: int = 10,
    ) -> QuerySet:
        queryset = cls.get_for_provider(provider_id)

        if limit <= 0:
            return queryset.none()

        return queryset[:limit]

    @classmethod
    def get_by_status(
        cls,
        status: str,
        *,
        provider_id: Any = None,
        environment: str | None = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(status=status)

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        if environment:
            queryset = queryset.filter(environment=environment)

        return queryset

    @classmethod
    def get_by_statuses(
        cls,
        statuses: Iterable[str],
        *,
        provider_id: Any = None,
        environment: str | None = None,
    ) -> QuerySet:
        normalized_statuses = cls._normalize_values(statuses)
        if not normalized_statuses:
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(status__in=normalized_statuses)

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        if environment:
            queryset = queryset.filter(environment=environment)

        return queryset

    @classmethod
    def get_healthy_checks(
        cls,
        *,
        provider_id: Any = None,
        environment: str | None = None,
        active_only: bool = True,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            status=cls.model.Status.HEALTHY,
            is_successful=True,
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        if environment:
            queryset = queryset.filter(environment=environment)

        if active_only:
            queryset = queryset.filter(is_active=True)

        return queryset

    @classmethod
    def get_unhealthy_checks(
        cls,
        *,
        provider_id: Any = None,
        environment: str | None = None,
        active_only: bool = True,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            status__in=[
                cls.model.Status.UNHEALTHY,
                cls.model.Status.TIMEOUT,
                cls.model.Status.ERROR,
            ],
            is_successful=False,
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        if environment:
            queryset = queryset.filter(environment=environment)

        if active_only:
            queryset = queryset.filter(is_active=True)

        return queryset

    @classmethod
    def get_degraded_checks(
        cls,
        *,
        provider_id: Any = None,
        environment: str | None = None,
        active_only: bool = True,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            status=cls.model.Status.DEGRADED,
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        if environment:
            queryset = queryset.filter(environment=environment)

        if active_only:
            queryset = queryset.filter(is_active=True)

        return queryset

    @classmethod
    def get_timeout_checks(
        cls,
        *,
        provider_id: Any = None,
        environment: str | None = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            status=cls.model.Status.TIMEOUT,
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        if environment:
            queryset = queryset.filter(environment=environment)

        return queryset

    @classmethod
    def get_failed_checks(
        cls,
        *,
        provider_id: Any = None,
        environment: str | None = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(is_successful=False)

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        if environment:
            queryset = queryset.filter(environment=environment)

        return queryset

    @classmethod
    def get_active_checks(cls) -> QuerySet:
        return cls.get_queryset().filter(is_active=True)

    @classmethod
    def get_inactive_checks(cls) -> QuerySet:
        return cls.get_queryset().filter(is_active=False)

    @classmethod
    def get_completed_checks(
        cls,
        *,
        provider_id: Any = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            completed_at__isnull=False,
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        return queryset

    @classmethod
    def get_pending_checks(
        cls,
        *,
        provider_id: Any = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            completed_at__isnull=True,
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        return queryset

    @classmethod
    def get_by_check_type(
        cls,
        check_type: str,
        *,
        provider_id: Any = None,
        environment: str | None = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(check_type=check_type)

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        if environment:
            queryset = queryset.filter(environment=environment)

        return queryset

    @classmethod
    def get_by_check_types(
        cls,
        check_types: Iterable[str],
        *,
        provider_id: Any = None,
        environment: str | None = None,
    ) -> QuerySet:
        normalized_types = cls._normalize_values(check_types)
        if not normalized_types:
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(
            check_type__in=normalized_types,
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        if environment:
            queryset = queryset.filter(environment=environment)

        return queryset

    @classmethod
    def get_by_environment(
        cls,
        environment: str,
        *,
        provider_id: Any = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(environment=environment)

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        return queryset

    @classmethod
    def get_by_environments(
        cls,
        environments: Iterable[str],
        *,
        provider_id: Any = None,
    ) -> QuerySet:
        normalized_environments = cls._normalize_values(environments)
        if not normalized_environments:
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(
            environment__in=normalized_environments,
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        return queryset

    @classmethod
    def get_by_response_status_code(
        cls,
        response_status_code: int,
        *,
        provider_id: Any = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            response_status_code=response_status_code,
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        return queryset

    @classmethod
    def get_with_errors(
        cls,
        *,
        provider_id: Any = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            Q(error_code__gt="")
            | Q(error_message__gt=""),
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        return queryset

    @classmethod
    def get_without_errors(
        cls,
        *,
        provider_id: Any = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            error_code="",
            error_message="",
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        return queryset

    @classmethod
    def get_by_error_code(
        cls,
        error_code: str,
        *,
        provider_id: Any = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(error_code=error_code)

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        return queryset

    @classmethod
    def get_by_endpoint(
        cls,
        endpoint: str,
        *,
        provider_id: Any = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(endpoint=endpoint)

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        return queryset

    @classmethod
    def search(
        cls,
        query: str,
        *,
        provider_id: Any = None,
        check_type: str | None = None,
        status: str | None = None,
        environment: str | None = None,
    ) -> QuerySet:
        if not query or not query.strip():
            return cls.get_queryset().none()

        search_query = query.strip()
        queryset = cls.get_queryset().filter(
            Q(name__icontains=search_query)
            | Q(endpoint__icontains=search_query)
            | Q(description__icontains=search_query)
            | Q(error_code__icontains=search_query)
            | Q(error_message__icontains=search_query)
            | Q(response_summary__icontains=search_query)
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        if check_type:
            queryset = queryset.filter(check_type=check_type)

        if status:
            queryset = queryset.filter(status=status)

        if environment:
            queryset = queryset.filter(environment=environment)

        return queryset

    @classmethod
    def filter_checks(cls, **filters: Any) -> QuerySet:
        allowed_fields = {
            "provider_id",
            "check_type",
            "check_type__in",
            "status",
            "status__in",
            "environment",
            "environment__in",
            "name",
            "name__icontains",
            "endpoint",
            "endpoint__icontains",
            "response_status_code",
            "response_status_code__gte",
            "response_status_code__lte",
            "response_time_ms",
            "response_time_ms__gte",
            "response_time_ms__lte",
            "timeout_ms",
            "is_successful",
            "is_active",
            "checked_at",
            "checked_at__gte",
            "checked_at__lte",
            "completed_at",
            "completed_at__isnull",
            "error_code",
            "error_code__icontains",
        }

        safe_filters = {
            key: value
            for key, value in filters.items()
            if key in allowed_fields and value is not None
        }

        if "provider_id" in safe_filters:
            normalized_id = cls._normalize_uuid(
                safe_filters["provider_id"],
            )
            if normalized_id is None:
                return cls.get_queryset().none()
            safe_filters["provider_id"] = normalized_id

        return cls.get_queryset().filter(**safe_filters)

    @classmethod
    def get_checked_between(
        cls,
        start: datetime,
        end: datetime,
        *,
        provider_id: Any = None,
        check_type: str | None = None,
        environment: str | None = None,
    ) -> QuerySet:
        start = cls._normalize_datetime(start)
        end = cls._normalize_datetime(end)

        if start is None or end is None or start > end:
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(
            checked_at__gte=start,
            checked_at__lte=end,
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        if check_type:
            queryset = queryset.filter(check_type=check_type)

        if environment:
            queryset = queryset.filter(environment=environment)

        return queryset

    @classmethod
    def get_checked_since(
        cls,
        start: datetime,
        *,
        provider_id: Any = None,
    ) -> QuerySet:
        start = cls._normalize_datetime(start)
        if start is None:
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(checked_at__gte=start)

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        return queryset

    @classmethod
    def get_checked_before(
        cls,
        end: datetime,
        *,
        provider_id: Any = None,
    ) -> QuerySet:
        end = cls._normalize_datetime(end)
        if end is None:
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(checked_at__lte=end)

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        return queryset

    @classmethod
    def get_completed_between(
        cls,
        start: datetime,
        end: datetime,
        *,
        provider_id: Any = None,
    ) -> QuerySet:
        start = cls._normalize_datetime(start)
        end = cls._normalize_datetime(end)

        if start is None or end is None or start > end:
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(
            completed_at__gte=start,
            completed_at__lte=end,
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        return queryset

    @classmethod
    def get_recent_checks(
        cls,
        *,
        hours: int = 24,
        provider_id: Any = None,
        active_only: bool = False,
    ) -> QuerySet:
        if hours <= 0:
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(
            checked_at__gte=timezone.now() - timedelta(hours=hours),
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        if active_only:
            queryset = queryset.filter(is_active=True)

        return queryset

    @classmethod
    def get_stale_checks(
        cls,
        *,
        hours: int = 24,
        provider_id: Any = None,
        active_only: bool = True,
    ) -> QuerySet:
        if hours <= 0:
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(
            checked_at__lt=timezone.now() - timedelta(hours=hours),
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        if active_only:
            queryset = queryset.filter(is_active=True)

        return queryset

    @classmethod
    def get_slow_checks(
        cls,
        *,
        minimum_response_time_ms: int,
        provider_id: Any = None,
        environment: str | None = None,
    ) -> QuerySet:
        if minimum_response_time_ms < 0:
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(
            response_time_ms__gte=minimum_response_time_ms,
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        if environment:
            queryset = queryset.filter(environment=environment)

        return queryset

    @classmethod
    def get_checks_exceeding_timeout(
        cls,
        *,
        provider_id: Any = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            response_time_ms__isnull=False,
            timeout_ms__isnull=False,
            response_time_ms__gt=models_field_reference("timeout_ms"),
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        return queryset

    @classmethod
    def get_by_metadata(
        cls,
        key: str,
        value: Any,
        *,
        provider_id: Any = None,
    ) -> QuerySet:
        if not key:
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(
            **{f"metadata__{key}": value},
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        return queryset

    @classmethod
    def get_with_metadata(cls) -> QuerySet:
        return cls.get_queryset().exclude(metadata={})

    @classmethod
    def get_without_metadata(cls) -> QuerySet:
        return cls.get_queryset().filter(metadata={})

    @classmethod
    def get_metadata_value(
        cls,
        health_check_id: Any,
        key: str,
        default: Any = None,
    ) -> Any:
        health_check = cls.get_by_id(health_check_id)
        if health_check is None or not key:
            return default

        return health_check.metadata.get(key, default)

    @classmethod
    def get_provider_check_counts(
        cls,
        *,
        provider_ids: Iterable[Any] | None = None,
        status: str | None = None,
        check_type: str | None = None,
        environment: str | None = None,
    ) -> QuerySet:
        queryset = cls.model.objects.all()

        if provider_ids is not None:
            normalized_ids = cls._normalize_uuid_list(provider_ids)
            if not normalized_ids:
                return queryset.none()
            queryset = queryset.filter(provider_id__in=normalized_ids)

        if status:
            queryset = queryset.filter(status=status)

        if check_type:
            queryset = queryset.filter(check_type=check_type)

        if environment:
            queryset = queryset.filter(environment=environment)

        return queryset.values("provider_id").annotate(
            total=Count("id"),
            successful=Count(
                "id",
                filter=Q(is_successful=True),
            ),
            failed=Count(
                "id",
                filter=Q(is_successful=False),
            ),
            active=Count(
                "id",
                filter=Q(is_active=True),
            ),
        ).order_by("provider_id")

    @classmethod
    def get_status_counts(
        cls,
        *,
        provider_id: Any = None,
        environment: str | None = None,
    ) -> QuerySet:
        queryset = cls.model.objects.all()

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none().values("status").annotate(total=Count("id"))
            queryset = queryset.filter(provider_id=normalized_id)

        if environment:
            queryset = queryset.filter(environment=environment)

        return queryset.values("status").annotate(
            total=Count("id"),
        ).order_by("status")

    @classmethod
    def get_check_type_counts(
        cls,
        *,
        provider_id: Any = None,
        environment: str | None = None,
    ) -> QuerySet:
        queryset = cls.model.objects.all()

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none().values("check_type").annotate(total=Count("id"))
            queryset = queryset.filter(provider_id=normalized_id)

        if environment:
            queryset = queryset.filter(environment=environment)

        return queryset.values("check_type").annotate(
            total=Count("id"),
        ).order_by("check_type")

    @classmethod
    def get_environment_counts(
        cls,
        *,
        provider_id: Any = None,
    ) -> QuerySet:
        queryset = cls.model.objects.all()

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none().values("environment").annotate(total=Count("id"))
            queryset = queryset.filter(provider_id=normalized_id)

        return queryset.values("environment").annotate(
            total=Count("id"),
        ).order_by("environment")

    @classmethod
    def get_provider_statistics(cls, provider_id: Any) -> dict[str, Any]:
        normalized_id = cls._normalize_uuid(provider_id)
        if normalized_id is None:
            return cls._empty_statistics()

        queryset = cls.model.objects.filter(provider_id=normalized_id)
        return cls._aggregate_statistics(queryset)

    @classmethod
    def get_aggregate_statistics(
        cls,
        *,
        provider_ids: Iterable[Any] | None = None,
        environment: str | None = None,
        since: datetime | None = None,
        until: datetime | None = None,
    ) -> dict[str, Any]:
        queryset = cls.model.objects.all()

        if provider_ids is not None:
            normalized_ids = cls._normalize_uuid_list(provider_ids)
            if not normalized_ids:
                return cls._empty_statistics()
            queryset = queryset.filter(provider_id__in=normalized_ids)

        if environment:
            queryset = queryset.filter(environment=environment)

        if since is not None:
            since = cls._normalize_datetime(since)
            if since is None:
                return cls._empty_statistics()
            queryset = queryset.filter(checked_at__gte=since)

        if until is not None:
            until = cls._normalize_datetime(until)
            if until is None:
                return cls._empty_statistics()
            queryset = queryset.filter(checked_at__lte=until)

        if since is not None and until is not None and since > until:
            return cls._empty_statistics()

        return cls._aggregate_statistics(queryset)

    @classmethod
    def _aggregate_statistics(cls, queryset: QuerySet) -> dict[str, Any]:
        aggregates = queryset.aggregate(
            total=Count("id"),
            successful=Count("id", filter=Q(is_successful=True)),
            failed=Count("id", filter=Q(is_successful=False)),
            healthy=Count(
                "id",
                filter=Q(
                    status=cls.model.Status.HEALTHY,
                    is_successful=True,
                ),
            ),
            degraded=Count(
                "id",
                filter=Q(status=cls.model.Status.DEGRADED),
            ),
            unhealthy=Count(
                "id",
                filter=Q(
                    status__in=[
                        cls.model.Status.UNHEALTHY,
                        cls.model.Status.TIMEOUT,
                        cls.model.Status.ERROR,
                    ],
                ),
            ),
            active=Count("id", filter=Q(is_active=True)),
            inactive=Count("id", filter=Q(is_active=False)),
            average_response_time_ms=Avg("response_time_ms"),
            minimum_response_time_ms=Min("response_time_ms"),
            maximum_response_time_ms=Max("response_time_ms"),
            latest_check_at=Max("checked_at"),
            earliest_check_at=Min("checked_at"),
        )

        total = aggregates["total"] or 0
        successful = aggregates["successful"] or 0
        aggregates["success_rate"] = (
            (successful / total) * 100 if total else 0.0
        )
        aggregates["failure_rate"] = (
            ((aggregates["failed"] or 0) / total) * 100
            if total
            else 0.0
        )

        return aggregates

    @classmethod
    def _empty_statistics(cls) -> dict[str, Any]:
        return {
            "total": 0,
            "successful": 0,
            "failed": 0,
            "healthy": 0,
            "degraded": 0,
            "unhealthy": 0,
            "active": 0,
            "inactive": 0,
            "average_response_time_ms": None,
            "minimum_response_time_ms": None,
            "maximum_response_time_ms": None,
            "latest_check_at": None,
            "earliest_check_at": None,
            "success_rate": 0.0,
            "failure_rate": 0.0,
        }

    @classmethod
    def get_check_count(
        cls,
        *,
        provider_id: Any = None,
        status: str | None = None,
        check_type: str | None = None,
        environment: str | None = None,
        active_only: bool | None = None,
    ) -> int:
        queryset = cls.model.objects.all()

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return 0
            queryset = queryset.filter(provider_id=normalized_id)

        if status:
            queryset = queryset.filter(status=status)

        if check_type:
            queryset = queryset.filter(check_type=check_type)

        if environment:
            queryset = queryset.filter(environment=environment)

        if active_only is not None:
            queryset = queryset.filter(is_active=active_only)

        return queryset.count()

    @classmethod
    def get_provider_check_count(cls, provider_id: Any) -> int:
        normalized_id = cls._normalize_uuid(provider_id)
        if normalized_id is None:
            return 0

        return cls.model.objects.filter(
            provider_id=normalized_id,
        ).count()

    @classmethod
    def get_successful_check_count(
        cls,
        *,
        provider_id: Any = None,
        environment: str | None = None,
    ) -> int:
        queryset = cls.model.objects.filter(is_successful=True)

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return 0
            queryset = queryset.filter(provider_id=normalized_id)

        if environment:
            queryset = queryset.filter(environment=environment)

        return queryset.count()

    @classmethod
    def get_failed_check_count(
        cls,
        *,
        provider_id: Any = None,
        environment: str | None = None,
    ) -> int:
        queryset = cls.model.objects.filter(is_successful=False)

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return 0
            queryset = queryset.filter(provider_id=normalized_id)

        if environment:
            queryset = queryset.filter(environment=environment)

        return queryset.count()

    @classmethod
    def get_healthy_check_count(
        cls,
        *,
        provider_id: Any = None,
        environment: str | None = None,
    ) -> int:
        queryset = cls.model.objects.filter(
            status=cls.model.Status.HEALTHY,
            is_successful=True,
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return 0
            queryset = queryset.filter(provider_id=normalized_id)

        if environment:
            queryset = queryset.filter(environment=environment)

        return queryset.count()

    @classmethod
    def get_unhealthy_check_count(
        cls,
        *,
        provider_id: Any = None,
        environment: str | None = None,
    ) -> int:
        queryset = cls.model.objects.filter(
            status__in=[
                cls.model.Status.UNHEALTHY,
                cls.model.Status.TIMEOUT,
                cls.model.Status.ERROR,
            ],
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return 0
            queryset = queryset.filter(provider_id=normalized_id)

        if environment:
            queryset = queryset.filter(environment=environment)

        return queryset.count()

    @classmethod
    def has_checks(
        cls,
        *,
        provider_id: Any = None,
        status: str | None = None,
        check_type: str | None = None,
    ) -> bool:
        queryset = cls.model.objects.all()

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return False
            queryset = queryset.filter(provider_id=normalized_id)

        if status:
            queryset = queryset.filter(status=status)

        if check_type:
            queryset = queryset.filter(check_type=check_type)

        return queryset.exists()

    @classmethod
    def provider_has_healthy_check(
        cls,
        provider_id: Any,
        *,
        environment: str | None = None,
        check_type: str | None = None,
        within_minutes: int | None = None,
    ) -> bool:
        normalized_id = cls._normalize_uuid(provider_id)
        if normalized_id is None:
            return False

        queryset = cls.model.objects.filter(
            provider_id=normalized_id,
            status=cls.model.Status.HEALTHY,
            is_successful=True,
            is_active=True,
        )

        if environment:
            queryset = queryset.filter(environment=environment)

        if check_type:
            queryset = queryset.filter(check_type=check_type)

        if within_minutes is not None:
            if within_minutes <= 0:
                return False

            queryset = queryset.filter(
                checked_at__gte=timezone.now()
                - timedelta(minutes=within_minutes),
            )

        return queryset.exists()

    @classmethod
    def get_average_response_time(
        cls,
        *,
        provider_id: Any = None,
        check_type: str | None = None,
        environment: str | None = None,
        successful_only: bool = True,
    ) -> float | None:
        queryset = cls.model.objects.filter(
            response_time_ms__isnull=False,
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return None
            queryset = queryset.filter(provider_id=normalized_id)

        if check_type:
            queryset = queryset.filter(check_type=check_type)

        if environment:
            queryset = queryset.filter(environment=environment)

        if successful_only:
            queryset = queryset.filter(is_successful=True)

        return queryset.aggregate(
            average=Avg("response_time_ms"),
        )["average"]

    @classmethod
    def get_slowest_checks(
        cls,
        *,
        limit: int = 10,
        provider_id: Any = None,
        check_type: str | None = None,
        environment: str | None = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            response_time_ms__isnull=False,
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        if check_type:
            queryset = queryset.filter(check_type=check_type)

        if environment:
            queryset = queryset.filter(environment=environment)

        if limit <= 0:
            return queryset.none()

        return queryset.order_by(
            "-response_time_ms",
            "-checked_at",
        )[:limit]

    @classmethod
    def get_fastest_checks(
        cls,
        *,
        limit: int = 10,
        provider_id: Any = None,
        check_type: str | None = None,
        environment: str | None = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            response_time_ms__isnull=False,
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        if check_type:
            queryset = queryset.filter(check_type=check_type)

        if environment:
            queryset = queryset.filter(environment=environment)

        if limit <= 0:
            return queryset.none()

        return queryset.order_by(
            "response_time_ms",
            "-checked_at",
        )[:limit]

    @classmethod
    def get_long_running_checks(
        cls,
        *,
        minimum_duration_ms: int,
        provider_id: Any = None,
    ) -> QuerySet:
        if minimum_duration_ms < 0:
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(
            response_time_ms__gte=minimum_duration_ms,
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        return queryset

    @classmethod
    def get_latest_status_for_provider(
        cls,
        provider_id: Any,
        *,
        environment: str | None = None,
        check_type: str | None = None,
    ) -> str | None:
        latest = cls.get_latest_for_provider(
            provider_id,
            environment=environment,
            check_type=check_type,
        )

        return latest.status if latest else None

    @classmethod
    def get_latest_successful_check_for_provider(
        cls,
        provider_id: Any,
        *,
        environment: str | None = None,
        check_type: str | None = None,
    ) -> PaymentProviderHealthCheck | None:
        normalized_id = cls._normalize_uuid(provider_id)
        if normalized_id is None:
            return None

        queryset = cls.get_queryset().filter(
            provider_id=normalized_id,
            is_successful=True,
        )

        if environment:
            queryset = queryset.filter(environment=environment)

        if check_type:
            queryset = queryset.filter(check_type=check_type)

        return queryset.first()

    @classmethod
    def get_latest_failed_check_for_provider(
        cls,
        provider_id: Any,
        *,
        environment: str | None = None,
        check_type: str | None = None,
    ) -> PaymentProviderHealthCheck | None:
        normalized_id = cls._normalize_uuid(provider_id)
        if normalized_id is None:
            return None

        queryset = cls.get_queryset().filter(
            provider_id=normalized_id,
            is_successful=False,
        )

        if environment:
            queryset = queryset.filter(environment=environment)

        if check_type:
            queryset = queryset.filter(check_type=check_type)

        return queryset.first()

    @classmethod
    def get_latest_check_per_provider(
        cls,
        *,
        provider_ids: Iterable[Any] | None = None,
        environment: str | None = None,
        check_type: str | None = None,
    ) -> QuerySet:
        queryset = cls.model.objects.all()

        if provider_ids is not None:
            normalized_ids = cls._normalize_uuid_list(provider_ids)
            if not normalized_ids:
                return cls.get_queryset().none()
            queryset = queryset.filter(provider_id__in=normalized_ids)

        if environment:
            queryset = queryset.filter(environment=environment)

        if check_type:
            queryset = queryset.filter(check_type=check_type)

        return queryset.select_related("provider").order_by(
            "provider_id",
            "-checked_at",
            "-created_at",
        ).distinct("provider_id")

    @classmethod
    def get_checks_with_response(
        cls,
        *,
        provider_id: Any = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            response_status_code__isnull=False,
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        return queryset

    @classmethod
    def get_checks_without_response(
        cls,
        *,
        provider_id: Any = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            response_status_code__isnull=True,
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        return queryset

    @classmethod
    def get_checks_by_response_code_range(
        cls,
        minimum: int,
        maximum: int,
        *,
        provider_id: Any = None,
    ) -> QuerySet:
        if minimum > maximum:
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(
            response_status_code__gte=minimum,
            response_status_code__lte=maximum,
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        return queryset

    @classmethod
    def get_checks_with_response_time(
        cls,
        *,
        provider_id: Any = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            response_time_ms__isnull=False,
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        return queryset

    @classmethod
    def get_checks_without_response_time(
        cls,
        *,
        provider_id: Any = None,
    ) -> QuerySet:
        queryset = cls.get_queryset().filter(
            response_time_ms__isnull=True,
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        return queryset

    @classmethod
    def get_checks_within_response_time(
        cls,
        minimum_ms: int,
        maximum_ms: int,
        *,
        provider_id: Any = None,
    ) -> QuerySet:
        if minimum_ms < 0 or maximum_ms < minimum_ms:
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(
            response_time_ms__gte=minimum_ms,
            response_time_ms__lte=maximum_ms,
        )

        if provider_id is not None:
            normalized_id = cls._normalize_uuid(provider_id)
            if normalized_id is None:
                return queryset.none()
            queryset = queryset.filter(provider_id=normalized_id)

        return queryset

    @classmethod
    def get_queryset_for_provider_and_type(
        cls,
        provider_id: Any,
        check_type: str,
    ) -> QuerySet:
        normalized_id = cls._normalize_uuid(provider_id)
        if normalized_id is None:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            provider_id=normalized_id,
            check_type=check_type,
        )

    @classmethod
    def get_queryset_for_provider_and_status(
        cls,
        provider_id: Any,
        status: str,
    ) -> QuerySet:
        normalized_id = cls._normalize_uuid(provider_id)
        if normalized_id is None:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            provider_id=normalized_id,
            status=status,
        )

    @classmethod
    def get_queryset_for_provider_and_environment(
        cls,
        provider_id: Any,
        environment: str,
    ) -> QuerySet:
        normalized_id = cls._normalize_uuid(provider_id)
        if normalized_id is None:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            provider_id=normalized_id,
            environment=environment,
        )

    @classmethod
    def get_distinct_provider_ids(
        cls,
        *,
        status: str | None = None,
        check_type: str | None = None,
        environment: str | None = None,
        active_only: bool | None = None,
    ) -> QuerySet:
        queryset = cls.model.objects.all()

        if status:
            queryset = queryset.filter(status=status)

        if check_type:
            queryset = queryset.filter(check_type=check_type)

        if environment:
            queryset = queryset.filter(environment=environment)

        if active_only is not None:
            queryset = queryset.filter(is_active=active_only)

        return queryset.order_by().values_list(
            "provider_id",
            flat=True,
        ).distinct()