from datetime import timedelta

from django.db.models import Avg, Count, Max, Q, QuerySet, Sum
from django.utils import timezone

from core.finance.payment_providers.models.provider_audit.payment_provider_integration_log import (
    PaymentProviderIntegrationLog,
)


class PaymentProviderIntegrationLogSelector:
    """Query and retrieval operations for payment provider integration logs."""

    model = PaymentProviderIntegrationLog

    @classmethod
    def get_queryset(cls) -> QuerySet:
        """Return the base queryset with provider relationships loaded."""
        return cls.model.objects.select_related(
            "provider",
            "provider__provider_type",
        )

    @classmethod
    def get_by_id(cls, log_id):
        """Retrieve an integration log by its primary key."""
        return cls.get_queryset().filter(pk=log_id).first()

    @classmethod
    def get_by_reference(cls, reference):
        """Retrieve an integration log by its reference."""
        if not reference:
            return None

        return cls.get_queryset().filter(
            reference=reference.strip()
        ).first()

    @classmethod
    def get_by_provider_and_reference(cls, provider, reference):
        """Retrieve an integration log for a provider using its reference."""
        if not reference:
            return None

        provider_id = getattr(provider, "pk", provider)

        return cls.get_queryset().filter(
            provider_id=provider_id,
            reference=reference.strip(),
        ).first()

    @classmethod
    def get_all(cls):
        """Return all integration logs."""
        return cls.get_queryset()

    @classmethod
    def get_for_provider(cls, provider):
        """Return integration logs belonging to a provider."""
        provider_id = getattr(provider, "pk", provider)

        return cls.get_queryset().filter(provider_id=provider_id)

    @classmethod
    def get_latest_for_provider(cls, provider):
        """Retrieve the most recently created log for a provider."""
        provider_id = getattr(provider, "pk", provider)

        return cls.get_queryset().filter(
            provider_id=provider_id
        ).order_by("-created_at").first()

    @classmethod
    def get_by_event_type(cls, event_type):
        """Return logs matching an event type."""
        return cls.get_queryset().filter(event_type=event_type)

    @classmethod
    def get_by_status(cls, status):
        """Return logs matching a status."""
        return cls.get_queryset().filter(status=status)

    @classmethod
    def get_by_environment(cls, environment):
        """Return logs matching an environment."""
        return cls.get_queryset().filter(environment=environment)

    @classmethod
    def get_by_severity(cls, severity):
        """Return logs matching a severity level."""
        return cls.get_queryset().filter(severity=severity)

    @classmethod
    def get_by_trigger_type(cls, trigger_type):
        """Return logs matching a trigger type."""
        return cls.get_queryset().filter(trigger_type=trigger_type)

    @classmethod
    def get_by_correlation_id(cls, correlation_id):
        """Return logs associated with a correlation identifier."""
        if not correlation_id:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            correlation_id=correlation_id.strip()
        )

    @classmethod
    def get_active(cls):
        """Return active integration logs."""
        return cls.get_queryset().filter(is_active=True)

    @classmethod
    def get_inactive(cls):
        """Return inactive integration logs."""
        return cls.get_queryset().filter(is_active=False)

    @classmethod
    def get_sensitive(cls):
        """Return logs marked as sensitive."""
        return cls.get_queryset().filter(is_sensitive=True)

    @classmethod
    def get_non_sensitive(cls):
        """Return logs not marked as sensitive."""
        return cls.get_queryset().filter(is_sensitive=False)

    @classmethod
    def get_pending(cls):
        """Return pending integration logs."""
        return cls.get_by_status(PaymentProviderIntegrationLog.Status.PENDING)

    @classmethod
    def get_in_progress(cls):
        """Return integration logs currently in progress."""
        return cls.get_by_status(
            PaymentProviderIntegrationLog.Status.IN_PROGRESS
        )

    @classmethod
    def get_successful(cls):
        """Return successful integration logs."""
        return cls.get_by_status(PaymentProviderIntegrationLog.Status.SUCCESS)

    @classmethod
    def get_failed(cls):
        """Return failed integration logs."""
        return cls.get_by_status(PaymentProviderIntegrationLog.Status.FAILED)

    @classmethod
    def get_partial(cls):
        """Return partially successful integration logs."""
        return cls.get_by_status(PaymentProviderIntegrationLog.Status.PARTIAL)

    @classmethod
    def get_cancelled(cls):
        """Return cancelled integration logs."""
        return cls.get_by_status(
            PaymentProviderIntegrationLog.Status.CANCELLED
        )

    @classmethod
    def get_skipped(cls):
        """Return skipped integration logs."""
        return cls.get_by_status(PaymentProviderIntegrationLog.Status.SKIPPED)

    @classmethod
    def get_requires_attention(cls):
        """Return logs that require operational attention."""
        return cls.get_queryset().filter(
            Q(
                severity__in=[
                    PaymentProviderIntegrationLog.Severity.WARNING,
                    PaymentProviderIntegrationLog.Severity.ERROR,
                    PaymentProviderIntegrationLog.Severity.CRITICAL,
                ]
            )
            | Q(
                status__in=[
                    PaymentProviderIntegrationLog.Status.FAILED,
                    PaymentProviderIntegrationLog.Status.PARTIAL,
                ]
            )
        ).distinct()

    @classmethod
    def get_with_errors(cls):
        """Return logs containing an error code or error message."""
        return cls.get_queryset().filter(
            Q(error_code__gt="")
            | Q(error_message__gt="")
        ).distinct()

    @classmethod
    def get_by_error_code(cls, error_code):
        """Return logs matching an error code."""
        if not error_code:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            error_code__iexact=error_code.strip()
        )

    @classmethod
    def get_started(cls):
        """Return logs for which processing has started."""
        return cls.get_queryset().filter(started_at__isnull=False)

    @classmethod
    def get_completed(cls):
        """Return logs with a completion timestamp."""
        return cls.get_queryset().filter(completed_at__isnull=False)

    @classmethod
    def get_uncompleted(cls):
        """Return logs without a completion timestamp."""
        return cls.get_queryset().filter(completed_at__isnull=True)

    @classmethod
    def get_long_running(cls, at=None, threshold_seconds=300):
        """Return unfinished activities exceeding the duration threshold."""
        at = at or timezone.now()
        cutoff = at - timedelta(seconds=threshold_seconds)

        return cls.get_queryset().filter(
            started_at__isnull=False,
            started_at__lt=cutoff,
            completed_at__isnull=True,
        )

    @classmethod
    def get_recent(cls, since=None):
        """Return logs created on or after the supplied timestamp."""
        since = since or timezone.now() - timedelta(days=7)

        return cls.get_queryset().filter(created_at__gte=since)

    @classmethod
    def get_by_source(cls, source):
        """Return logs matching their originating source."""
        if not source:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(source__iexact=source.strip())

    @classmethod
    def get_by_initiator(cls, initiated_by):
        """Return logs matching the initiating user or service."""
        if not initiated_by:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            initiated_by__iexact=initiated_by.strip()
        )

    @classmethod
    def get_by_operation(cls, operation):
        """Return logs matching an operation name."""
        if not operation:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            operation__icontains=operation.strip()
        )

    @classmethod
    def get_by_retry_count(cls, minimum=None, maximum=None):
        """Return logs within the supplied retry-count range."""
        queryset = cls.get_queryset()

        if minimum is not None:
            queryset = queryset.filter(retry_count__gte=minimum)

        if maximum is not None:
            queryset = queryset.filter(retry_count__lte=maximum)

        return queryset

    @classmethod
    def get_retried(cls, minimum=1):
        """Return logs retried at least the specified number of times."""
        return cls.get_queryset().filter(retry_count__gte=minimum)

    @classmethod
    def get_by_duration_range(cls, minimum=None, maximum=None):
        """Return logs within the supplied duration range in milliseconds."""
        queryset = cls.get_queryset().filter(duration_ms__isnull=False)

        if minimum is not None:
            queryset = queryset.filter(duration_ms__gte=minimum)

        if maximum is not None:
            queryset = queryset.filter(duration_ms__lte=maximum)

        return queryset

    @classmethod
    def get_slow_operations(cls, minimum_duration_ms=5000):
        """Return operations at or above a duration threshold."""
        return cls.get_queryset().filter(
            duration_ms__isnull=False,
            duration_ms__gte=minimum_duration_ms,
        )

    @classmethod
    def search(cls, query):
        """Search logs by reference, correlation, message, errors, or source."""
        if not query or not query.strip():
            return cls.get_queryset().none()

        query = query.strip()

        return cls.get_queryset().filter(
            Q(reference__icontains=query)
            | Q(correlation_id__icontains=query)
            | Q(operation__icontains=query)
            | Q(name__icontains=query)
            | Q(description__icontains=query)
            | Q(message__icontains=query)
            | Q(error_code__icontains=query)
            | Q(error_message__icontains=query)
            | Q(initiated_by__icontains=query)
            | Q(source__icontains=query)
        ).distinct()

    @classmethod
    def filter_records(
        cls,
        *,
        provider=None,
        event_type=None,
        status=None,
        environment=None,
        severity=None,
        trigger_type=None,
        is_active=None,
        is_sensitive=None,
        reference=None,
        correlation_id=None,
        operation=None,
        error_code=None,
        initiated_by=None,
        source=None,
        retry_min=None,
        retry_max=None,
        duration_min=None,
        duration_max=None,
        started_after=None,
        started_before=None,
        completed_after=None,
        completed_before=None,
        created_after=None,
        created_before=None,
    ):
        """Apply optional filters to integration log records."""
        queryset = cls.get_queryset()

        if provider is not None:
            provider_id = getattr(provider, "pk", provider)
            queryset = queryset.filter(provider_id=provider_id)

        if event_type is not None:
            queryset = queryset.filter(event_type=event_type)

        if status is not None:
            queryset = queryset.filter(status=status)

        if environment is not None:
            queryset = queryset.filter(environment=environment)

        if severity is not None:
            queryset = queryset.filter(severity=severity)

        if trigger_type is not None:
            queryset = queryset.filter(trigger_type=trigger_type)

        if is_active is not None:
            queryset = queryset.filter(is_active=is_active)

        if is_sensitive is not None:
            queryset = queryset.filter(is_sensitive=is_sensitive)

        if reference:
            queryset = queryset.filter(
                reference__icontains=reference.strip()
            )

        if correlation_id:
            queryset = queryset.filter(
                correlation_id__icontains=correlation_id.strip()
            )

        if operation:
            queryset = queryset.filter(
                operation__icontains=operation.strip()
            )

        if error_code:
            queryset = queryset.filter(
                error_code__icontains=error_code.strip()
            )

        if initiated_by:
            queryset = queryset.filter(
                initiated_by__icontains=initiated_by.strip()
            )

        if source:
            queryset = queryset.filter(source__icontains=source.strip())

        if retry_min is not None:
            queryset = queryset.filter(retry_count__gte=retry_min)

        if retry_max is not None:
            queryset = queryset.filter(retry_count__lte=retry_max)

        if duration_min is not None:
            queryset = queryset.filter(duration_ms__gte=duration_min)

        if duration_max is not None:
            queryset = queryset.filter(duration_ms__lte=duration_max)

        if started_after is not None:
            queryset = queryset.filter(started_at__gte=started_after)

        if started_before is not None:
            queryset = queryset.filter(started_at__lte=started_before)

        if completed_after is not None:
            queryset = queryset.filter(completed_at__gte=completed_after)

        if completed_before is not None:
            queryset = queryset.filter(completed_at__lte=completed_before)

        if created_after is not None:
            queryset = queryset.filter(created_at__gte=created_after)

        if created_before is not None:
            queryset = queryset.filter(created_at__lte=created_before)

        return queryset

    @classmethod
    def get_for_provider_and_event_type(cls, provider, event_type):
        """Return logs for a provider and event type."""
        provider_id = getattr(provider, "pk", provider)

        return cls.get_queryset().filter(
            provider_id=provider_id,
            event_type=event_type,
        )

    @classmethod
    def get_for_provider_and_status(cls, provider, status):
        """Return logs for a provider and status."""
        provider_id = getattr(provider, "pk", provider)

        return cls.get_queryset().filter(
            provider_id=provider_id,
            status=status,
        )

    @classmethod
    def get_for_provider_and_environment(cls, provider, environment):
        """Return logs for a provider and environment."""
        provider_id = getattr(provider, "pk", provider)

        return cls.get_queryset().filter(
            provider_id=provider_id,
            environment=environment,
        )

    @classmethod
    def get_for_provider_and_correlation_id(cls, provider, correlation_id):
        """Return logs for a provider and correlation identifier."""
        provider_id = getattr(provider, "pk", provider)

        if not correlation_id:
            return cls.get_queryset().none()

        return cls.get_queryset().filter(
            provider_id=provider_id,
            correlation_id=correlation_id.strip(),
        )

    @classmethod
    def get_errors_for_provider(cls, provider):
        """Return provider logs containing errors or failure statuses."""
        provider_id = getattr(provider, "pk", provider)

        return cls.get_queryset().filter(
            provider_id=provider_id,
        ).filter(
            Q(error_code__gt="")
            | Q(error_message__gt="")
            | Q(
                status__in=[
                    PaymentProviderIntegrationLog.Status.FAILED,
                    PaymentProviderIntegrationLog.Status.PARTIAL,
                ]
            )
        ).distinct()

    @classmethod
    def get_latest_by_event_type(cls, provider, event_type):
        """Retrieve the latest provider log for a specific event type."""
        provider_id = getattr(provider, "pk", provider)

        return cls.get_queryset().filter(
            provider_id=provider_id,
            event_type=event_type,
        ).order_by("-created_at").first()

    @classmethod
    def get_count_by_status(cls, provider=None):
        """Return integration log counts grouped by status."""
        queryset = cls.model.objects.all()

        if provider is not None:
            provider_id = getattr(provider, "pk", provider)
            queryset = queryset.filter(provider_id=provider_id)

        return queryset.values("status").annotate(
            count=Count("id")
        ).order_by("status")

    @classmethod
    def get_count_by_event_type(cls, provider=None):
        """Return integration log counts grouped by event type."""
        queryset = cls.model.objects.all()

        if provider is not None:
            provider_id = getattr(provider, "pk", provider)
            queryset = queryset.filter(provider_id=provider_id)

        return queryset.values("event_type").annotate(
            count=Count("id")
        ).order_by("event_type")

    @classmethod
    def get_count_by_environment(cls, provider=None):
        """Return integration log counts grouped by environment."""
        queryset = cls.model.objects.all()

        if provider is not None:
            provider_id = getattr(provider, "pk", provider)
            queryset = queryset.filter(provider_id=provider_id)

        return queryset.values("environment").annotate(
            count=Count("id")
        ).order_by("environment")

    @classmethod
    def get_count_by_severity(cls, provider=None):
        """Return integration log counts grouped by severity."""
        queryset = cls.model.objects.all()

        if provider is not None:
            provider_id = getattr(provider, "pk", provider)
            queryset = queryset.filter(provider_id=provider_id)

        return queryset.values("severity").annotate(
            count=Count("id")
        ).order_by("severity")

    @classmethod
    def get_provider_summary(cls, provider):
        """Return aggregate integration statistics for a provider."""
        provider_id = getattr(provider, "pk", provider)
        queryset = cls.model.objects.filter(provider_id=provider_id)

        return queryset.aggregate(
            total=Count("id"),
            active=Count("id", filter=Q(is_active=True)),
            inactive=Count("id", filter=Q(is_active=False)),
            sensitive=Count("id", filter=Q(is_sensitive=True)),
            successful=Count(
                "id",
                filter=Q(status=PaymentProviderIntegrationLog.Status.SUCCESS),
            ),
            failed=Count(
                "id",
                filter=Q(status=PaymentProviderIntegrationLog.Status.FAILED),
            ),
            partial=Count(
                "id",
                filter=Q(status=PaymentProviderIntegrationLog.Status.PARTIAL),
            ),
            pending=Count(
                "id",
                filter=Q(status=PaymentProviderIntegrationLog.Status.PENDING),
            ),
            in_progress=Count(
                "id",
                filter=Q(
                    status=PaymentProviderIntegrationLog.Status.IN_PROGRESS
                ),
            ),
            retries=Sum("retry_count"),
            average_duration_ms=Avg("duration_ms"),
            maximum_duration_ms=Max("duration_ms"),
        )

    @classmethod
    def get_global_summary(cls):
        """Return aggregate integration statistics across all providers."""
        queryset = cls.model.objects.all()

        return queryset.aggregate(
            total=Count("id"),
            active=Count("id", filter=Q(is_active=True)),
            inactive=Count("id", filter=Q(is_active=False)),
            sensitive=Count("id", filter=Q(is_sensitive=True)),
            successful=Count(
                "id",
                filter=Q(status=PaymentProviderIntegrationLog.Status.SUCCESS),
            ),
            failed=Count(
                "id",
                filter=Q(status=PaymentProviderIntegrationLog.Status.FAILED),
            ),
            partial=Count(
                "id",
                filter=Q(status=PaymentProviderIntegrationLog.Status.PARTIAL),
            ),
            pending=Count(
                "id",
                filter=Q(status=PaymentProviderIntegrationLog.Status.PENDING),
            ),
            in_progress=Count(
                "id",
                filter=Q(
                    status=PaymentProviderIntegrationLog.Status.IN_PROGRESS
                ),
            ),
            retries=Sum("retry_count"),
            average_duration_ms=Avg("duration_ms"),
            maximum_duration_ms=Max("duration_ms"),
        )