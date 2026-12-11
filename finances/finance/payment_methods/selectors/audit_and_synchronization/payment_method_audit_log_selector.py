from typing import Iterable

from django.db.models import Count, Q, QuerySet

from core.finance.payment_methods.models.audit_and_synchronization.payment_method_audit_log import (
    PaymentMethodAuditLog,
)


class PaymentMethodAuditLogSelector:
    """Read-only query operations for payment method audit records."""

    model = PaymentMethodAuditLog

    @classmethod
    def get_queryset(cls) -> QuerySet:
        """Return the base queryset with its optional payment method joined."""
        return cls.model.objects.select_related("payment_method")

    @classmethod
    def get_by_id(cls, audit_log_id):
        """Retrieve one audit record by its UUID."""
        if not audit_log_id:
            return None
        return cls.get_queryset().filter(pk=audit_log_id).first()

    @classmethod
    def get_all(cls) -> QuerySet:
        return cls.get_queryset()

    @classmethod
    def get_by_payment_method_id(cls, payment_method_id) -> QuerySet:
        if not payment_method_id:
            return cls.model.objects.none()
        return cls.get_queryset().filter(payment_method_id=payment_method_id)

    @classmethod
    def get_by_payment_method(cls, payment_method) -> QuerySet:
        payment_method_id = getattr(payment_method, "pk", payment_method)
        return cls.get_by_payment_method_id(payment_method_id)

    @classmethod
    def get_by_payment_method_snapshot(
        cls,
        payment_method_id_snapshot: str,
    ) -> QuerySet:
        value = cls._normalize_string(payment_method_id_snapshot)
        if not value:
            return cls.model.objects.none()
        return cls.get_queryset().filter(
            payment_method_id_snapshot=value
        )

    @classmethod
    def filter_by_ids(cls, audit_log_ids: Iterable) -> QuerySet:
        values = cls._normalize_values(audit_log_ids)
        if not values:
            return cls.model.objects.none()
        return cls.get_queryset().filter(pk__in=values)

    @classmethod
    def filter_by_payment_method_ids(
        cls,
        payment_method_ids: Iterable,
    ) -> QuerySet:
        values = cls._normalize_values(payment_method_ids)
        if not values:
            return cls.model.objects.none()
        return cls.get_queryset().filter(payment_method_id__in=values)

    @classmethod
    def filter_by_event_type(cls, event_type: str) -> QuerySet:
        value = cls._normalize_choice(event_type)
        if not value:
            return cls.model.objects.none()
        return cls.get_queryset().filter(event_type=value)

    @classmethod
    def filter_by_event_types(
        cls,
        event_types: Iterable[str],
    ) -> QuerySet:
        values = cls._normalize_choice_values(event_types)
        if not values:
            return cls.model.objects.none()
        return cls.get_queryset().filter(event_type__in=values)

    @classmethod
    def get_created(cls) -> QuerySet:
        return cls.filter_by_event_type(cls.model.EventType.CREATED)

    @classmethod
    def get_updated(cls) -> QuerySet:
        return cls.filter_by_event_type(cls.model.EventType.UPDATED)

    @classmethod
    def get_verification_events(cls) -> QuerySet:
        return cls.filter_by_event_types(
            [
                cls.model.EventType.VERIFIED,
                cls.model.EventType.VERIFICATION_FAILED,
            ]
        )

    @classmethod
    def get_failed_verification_events(cls) -> QuerySet:
        return cls.filter_by_event_type(
            cls.model.EventType.VERIFICATION_FAILED
        )

    @classmethod
    def get_provider_synchronization_events(cls) -> QuerySet:
        return cls.filter_by_event_types(
            [
                cls.model.EventType.PROVIDER_SYNCHRONIZED,
                cls.model.EventType.PROVIDER_SYNC_FAILED,
            ]
        )

    @classmethod
    def get_failed_provider_synchronizations(cls) -> QuerySet:
        return cls.filter_by_event_type(
            cls.model.EventType.PROVIDER_SYNC_FAILED
        )

    @classmethod
    def filter_by_actor_type(cls, actor_type: str) -> QuerySet:
        value = cls._normalize_choice(actor_type)
        if not value:
            return cls.model.objects.none()
        return cls.get_queryset().filter(actor_type=value)

    @classmethod
    def filter_by_actor_types(
        cls,
        actor_types: Iterable[str],
    ) -> QuerySet:
        values = cls._normalize_choice_values(actor_types)
        if not values:
            return cls.model.objects.none()
        return cls.get_queryset().filter(actor_type__in=values)

    @classmethod
    def filter_by_actor_id(cls, actor_id: str) -> QuerySet:
        value = cls._normalize_string(actor_id)
        if not value:
            return cls.model.objects.none()
        return cls.get_queryset().filter(actor_id=value)

    @classmethod
    def filter_by_actor_email(cls, actor_email: str) -> QuerySet:
        value = cls._normalize_string(actor_email)
        if not value:
            return cls.model.objects.none()
        return cls.get_queryset().filter(actor_email__iexact=value)

    @classmethod
    def filter_by_actor_name(cls, actor_name: str) -> QuerySet:
        value = cls._normalize_string(actor_name)
        if not value:
            return cls.model.objects.none()
        return cls.get_queryset().filter(actor_name__icontains=value)

    @classmethod
    def filter_by_severity(cls, severity: str) -> QuerySet:
        value = cls._normalize_choice(severity)
        if not value:
            return cls.model.objects.none()
        return cls.get_queryset().filter(severity=value)

    @classmethod
    def filter_by_severities(
        cls,
        severities: Iterable[str],
    ) -> QuerySet:
        values = cls._normalize_choice_values(severities)
        if not values:
            return cls.model.objects.none()
        return cls.get_queryset().filter(severity__in=values)

    @classmethod
    def get_critical(cls) -> QuerySet:
        return cls.filter_by_severity(cls.model.Severity.CRITICAL)

    @classmethod
    def get_errors(cls) -> QuerySet:
        return cls.filter_by_severity(cls.model.Severity.ERROR)

    @classmethod
    def get_warnings(cls) -> QuerySet:
        return cls.filter_by_severity(cls.model.Severity.WARNING)

    @classmethod
    def get_informational(cls) -> QuerySet:
        return cls.filter_by_severity(cls.model.Severity.INFO)

    @classmethod
    def get_failures(cls) -> QuerySet:
        return cls.get_queryset().filter(
            Q(
                event_type__in=[
                    cls.model.EventType.VERIFICATION_FAILED,
                    cls.model.EventType.PROVIDER_SYNC_FAILED,
                ]
            )
            | Q(
                severity__in=[
                    cls.model.Severity.ERROR,
                    cls.model.Severity.CRITICAL,
                ]
            )
        )

    @classmethod
    def get_successful_events(cls) -> QuerySet:
        return cls.get_queryset().exclude(
            Q(
                event_type__in=[
                    cls.model.EventType.VERIFICATION_FAILED,
                    cls.model.EventType.PROVIDER_SYNC_FAILED,
                ]
            )
            | Q(
                severity__in=[
                    cls.model.Severity.ERROR,
                    cls.model.Severity.CRITICAL,
                ]
            )
        )

    @classmethod
    def filter_by_correlation_id(cls, correlation_id: str) -> QuerySet:
        value = cls._normalize_string(correlation_id)
        if not value:
            return cls.model.objects.none()
        return cls.get_queryset().filter(correlation_id=value)

    @classmethod
    def filter_by_request_id(cls, request_id: str) -> QuerySet:
        value = cls._normalize_string(request_id)
        if not value:
            return cls.model.objects.none()
        return cls.get_queryset().filter(request_id=value)

    @classmethod
    def filter_by_source(cls, source: str) -> QuerySet:
        value = cls._normalize_string(source)
        if not value:
            return cls.model.objects.none()
        return cls.get_queryset().filter(source__iexact=value)

    @classmethod
    def filter_by_ip_address(cls, ip_address: str) -> QuerySet:
        value = cls._normalize_string(ip_address)
        if not value:
            return cls.model.objects.none()
        return cls.get_queryset().filter(ip_address=value)

    @classmethod
    def search(cls, query: str) -> QuerySet:
        """
        Search descriptive and correlation fields.

        JSON payloads and raw user-agent content are excluded from search to
        avoid broad scans and accidental matching of sensitive information.
        """
        value = cls._normalize_string(query)
        if not value:
            return cls.model.objects.none()

        return cls.get_queryset().filter(
            Q(description__icontains=value)
            | Q(actor_id__icontains=value)
            | Q(actor_name__icontains=value)
            | Q(actor_email__icontains=value)
            | Q(payment_method_id_snapshot__icontains=value)
            | Q(correlation_id__icontains=value)
            | Q(request_id__icontains=value)
            | Q(source__icontains=value)
        )

    @classmethod
    def filter_by_date_range(
        cls,
        start=None,
        end=None,
    ) -> QuerySet:
        queryset = cls.get_queryset()
        if start is not None:
            queryset = queryset.filter(occurred_at__gte=start)
        if end is not None:
            queryset = queryset.filter(occurred_at__lte=end)
        return queryset

    @classmethod
    def get_since(cls, since) -> QuerySet:
        if since is None:
            return cls.model.objects.none()
        return cls.get_queryset().filter(occurred_at__gte=since)

    @classmethod
    def get_until(cls, until) -> QuerySet:
        if until is None:
            return cls.model.objects.none()
        return cls.get_queryset().filter(occurred_at__lte=until)

    @classmethod
    def get_recent(cls, limit: int = 100) -> QuerySet:
        limit = cls._normalize_limit(limit)
        if limit is None:
            return cls.model.objects.none()
        return cls.get_queryset().order_by("-occurred_at", "-id")[:limit]

    @classmethod
    def get_recent_for_payment_method(
        cls,
        payment_method,
        limit: int = 100,
    ) -> QuerySet:
        limit = cls._normalize_limit(limit)
        if limit is None:
            return cls.model.objects.none()
        return cls.get_by_payment_method(payment_method).order_by(
            "-occurred_at",
            "-id",
        )[:limit]

    @classmethod
    def get_recent_failures(cls, limit: int = 100) -> QuerySet:
        limit = cls._normalize_limit(limit)
        if limit is None:
            return cls.model.objects.none()
        return cls.get_failures().order_by("-occurred_at", "-id")[:limit]

    @classmethod
    def get_with_changes(cls) -> QuerySet:
        return cls.get_queryset().exclude(changes={})

    @classmethod
    def get_without_changes(cls) -> QuerySet:
        return cls.get_queryset().filter(changes={})

    @classmethod
    def get_with_metadata(cls) -> QuerySet:
        return cls.get_queryset().exclude(metadata={})

    @classmethod
    def get_without_metadata(cls) -> QuerySet:
        return cls.get_queryset().filter(metadata={})

    @classmethod
    def get_with_actor(cls) -> QuerySet:
        return cls.get_queryset().exclude(actor_id="")

    @classmethod
    def get_without_actor(cls) -> QuerySet:
        return cls.get_queryset().filter(actor_id="")

    @classmethod
    def get_with_payment_method(cls) -> QuerySet:
        return cls.get_queryset().filter(payment_method__isnull=False)

    @classmethod
    def get_without_payment_method(cls) -> QuerySet:
        return cls.get_queryset().filter(payment_method__isnull=True)

    @classmethod
    def get_with_snapshot(cls) -> QuerySet:
        return cls.get_queryset().exclude(payment_method_id_snapshot="")

    @classmethod
    def get_without_snapshot(cls) -> QuerySet:
        return cls.get_queryset().filter(payment_method_id_snapshot="")

    @classmethod
    def get_by_metadata_key(cls, key: str) -> QuerySet:
        value = cls._normalize_string(key)
        if not value:
            return cls.model.objects.none()
        return cls.get_queryset().filter(metadata__has_key=value)

    @classmethod
    def get_by_metadata_value(cls, key: str, value) -> QuerySet:
        normalized_key = cls._normalize_string(key)
        if not normalized_key:
            return cls.model.objects.none()
        return cls.get_queryset().filter(
            **{f"metadata__{normalized_key}": value}
        )

    @classmethod
    def get_by_change_key(cls, key: str) -> QuerySet:
        value = cls._normalize_string(key)
        if not value:
            return cls.model.objects.none()
        return cls.get_queryset().filter(changes__has_key=value)

    @classmethod
    def get_collection(
        cls,
        *,
        payment_method_id=None,
        event_type=None,
        event_types=None,
        actor_type=None,
        actor_id=None,
        severity=None,
        severities=None,
        correlation_id=None,
        request_id=None,
        source=None,
        start=None,
        end=None,
        failures_only=False,
        critical_only=False,
        has_changes=None,
        has_metadata=None,
        has_payment_method=None,
    ) -> QuerySet:
        queryset = cls.get_queryset()

        if payment_method_id is not None:
            queryset = queryset.filter(
                payment_method_id=payment_method_id
            )

        if event_type is not None:
            value = cls._normalize_choice(event_type)
            if not value:
                return cls.model.objects.none()
            queryset = queryset.filter(event_type=value)

        if event_types is not None:
            values = cls._normalize_choice_values(event_types)
            if not values:
                return cls.model.objects.none()
            queryset = queryset.filter(event_type__in=values)

        if actor_type is not None:
            value = cls._normalize_choice(actor_type)
            if not value:
                return cls.model.objects.none()
            queryset = queryset.filter(actor_type=value)

        if actor_id is not None:
            value = cls._normalize_string(actor_id)
            if not value:
                return cls.model.objects.none()
            queryset = queryset.filter(actor_id=value)

        if severity is not None:
            value = cls._normalize_choice(severity)
            if not value:
                return cls.model.objects.none()
            queryset = queryset.filter(severity=value)

        if severities is not None:
            values = cls._normalize_choice_values(severities)
            if not values:
                return cls.model.objects.none()
            queryset = queryset.filter(severity__in=values)

        if correlation_id is not None:
            value = cls._normalize_string(correlation_id)
            if not value:
                return cls.model.objects.none()
            queryset = queryset.filter(correlation_id=value)

        if request_id is not None:
            value = cls._normalize_string(request_id)
            if not value:
                return cls.model.objects.none()
            queryset = queryset.filter(request_id=value)

        if source is not None:
            value = cls._normalize_string(source)
            if not value:
                return cls.model.objects.none()
            queryset = queryset.filter(source__iexact=value)

        if start is not None:
            queryset = queryset.filter(occurred_at__gte=start)

        if end is not None:
            queryset = queryset.filter(occurred_at__lte=end)

        if failures_only:
            queryset = queryset.filter(
                Q(
                    event_type__in=[
                        cls.model.EventType.VERIFICATION_FAILED,
                        cls.model.EventType.PROVIDER_SYNC_FAILED,
                    ]
                )
                | Q(
                    severity__in=[
                        cls.model.Severity.ERROR,
                        cls.model.Severity.CRITICAL,
                    ]
                )
            )

        if critical_only:
            queryset = queryset.filter(
                severity=cls.model.Severity.CRITICAL
            )

        if has_changes is True:
            queryset = queryset.exclude(changes={})
        elif has_changes is False:
            queryset = queryset.filter(changes={})

        if has_metadata is True:
            queryset = queryset.exclude(metadata={})
        elif has_metadata is False:
            queryset = queryset.filter(metadata={})

        if has_payment_method is True:
            queryset = queryset.filter(payment_method__isnull=False)
        elif has_payment_method is False:
            queryset = queryset.filter(payment_method__isnull=True)

        return queryset

    @classmethod
    def count_all(cls) -> int:
        return cls.model.objects.count()

    @classmethod
    def count_by_payment_method(cls, payment_method_id) -> int:
        if not payment_method_id:
            return 0
        return cls.model.objects.filter(
            payment_method_id=payment_method_id
        ).count()

    @classmethod
    def count_by_event_type(cls, event_type: str) -> int:
        value = cls._normalize_choice(event_type)
        if not value:
            return 0
        return cls.model.objects.filter(event_type=value).count()

    @classmethod
    def count_by_actor_type(cls, actor_type: str) -> int:
        value = cls._normalize_choice(actor_type)
        if not value:
            return 0
        return cls.model.objects.filter(actor_type=value).count()

    @classmethod
    def count_by_severity(cls, severity: str) -> int:
        value = cls._normalize_choice(severity)
        if not value:
            return 0
        return cls.model.objects.filter(severity=value).count()

    @classmethod
    def count_failures(cls) -> int:
        return cls.get_failures().count()

    @classmethod
    def count_critical(cls) -> int:
        return cls.model.objects.filter(
            severity=cls.model.Severity.CRITICAL
        ).count()

    @classmethod
    def count_by_source(cls, source: str) -> int:
        value = cls._normalize_string(source)
        if not value:
            return 0
        return cls.model.objects.filter(source__iexact=value).count()

    @classmethod
    def count_by_correlation_id(cls, correlation_id: str) -> int:
        value = cls._normalize_string(correlation_id)
        if not value:
            return 0
        return cls.model.objects.filter(correlation_id=value).count()

    @classmethod
    def count_by_event_type_grouped(cls):
        return (
            cls.model.objects.values("event_type")
            .annotate(total=Count("id"))
            .order_by("event_type")
        )

    @classmethod
    def count_by_severity_grouped(cls):
        return (
            cls.model.objects.values("severity")
            .annotate(total=Count("id"))
            .order_by("severity")
        )

    @classmethod
    def exists_for_payment_method(cls, payment_method_id) -> bool:
        if not payment_method_id:
            return False
        return cls.model.objects.filter(
            payment_method_id=payment_method_id
        ).exists()

    @classmethod
    def exists_for_correlation_id(cls, correlation_id: str) -> bool:
        value = cls._normalize_string(correlation_id)
        if not value:
            return False
        return cls.model.objects.filter(
            correlation_id=value
        ).exists()

    @classmethod
    def exists_for_request_id(cls, request_id: str) -> bool:
        value = cls._normalize_string(request_id)
        if not value:
            return False
        return cls.model.objects.filter(request_id=value).exists()

    @classmethod
    def get_queryset_for_display(cls) -> QuerySet:
        """Return only fields required by standard audit-log displays."""
        return cls.get_queryset().only(
            "id",
            "payment_method",
            "payment_method_id_snapshot",
            "event_type",
            "actor_type",
            "actor_id",
            "actor_name",
            "actor_email",
            "severity",
            "description",
            "correlation_id",
            "request_id",
            "source",
            "ip_address",
            "occurred_at",
        )

    @classmethod
    def get_queryset_for_export(cls) -> QuerySet:
        """Return complete audit records in deterministic newest-first order."""
        return cls.get_queryset().order_by("-occurred_at", "-id")

    @staticmethod
    def _normalize_string(value) -> str:
        if value is None:
            return ""
        if not isinstance(value, str):
            value = str(value)
        return value.strip()

    @classmethod
    def _normalize_choice(cls, value) -> str:
        return cls._normalize_string(value).upper()

    @classmethod
    def _normalize_values(cls, values):
        if values is None:
            return []

        if isinstance(values, (str, bytes)):
            values = [values]

        try:
            return [
                value
                for value in values
                if value is not None and value != ""
            ]
        except TypeError:
            return [values] if values else []

    @classmethod
    def _normalize_choice_values(cls, values):
        normalized = cls._normalize_values(values)
        return list(
            dict.fromkeys(
                choice
                for choice in (
                    cls._normalize_choice(value)
                    for value in normalized
                )
                if choice
            )
        )

    @staticmethod
    def _normalize_limit(limit):
        if isinstance(limit, bool) or not isinstance(limit, int):
            return None
        if limit <= 0:
            return None
        return limit