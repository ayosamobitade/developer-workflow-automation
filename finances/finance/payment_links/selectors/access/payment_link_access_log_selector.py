from __future__ import annotations

import uuid
from datetime import datetime

from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_links.models.access.payment_link_access_log import (
    PaymentLinkAccessLog,
)


class PaymentLinkAccessLogSelector:
    """Provides optimized, read-only queries for payment link access logs."""

    @staticmethod
    def get_queryset(*, include_payment_link: bool = False) -> QuerySet:
        queryset = PaymentLinkAccessLog.objects.all()

        if include_payment_link:
            queryset = queryset.select_related("payment_link")

        return queryset

    @classmethod
    def get_by_id(
        cls,
        access_log_id: uuid.UUID | str,
        *,
        include_payment_link: bool = False,
    ) -> PaymentLinkAccessLog | None:
        if not cls._is_valid_uuid(access_log_id):
            return None

        return (
            cls.get_queryset(include_payment_link=include_payment_link)
            .filter(pk=access_log_id)
            .first()
        )

    @classmethod
    def get_by_request_id(
        cls,
        request_id: uuid.UUID | str,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        if not cls._is_valid_uuid(request_id):
            return cls.get_queryset().none()

        return cls.get_queryset(
            include_payment_link=include_payment_link,
        ).filter(request_id=request_id)

    @classmethod
    def get_for_payment_link(
        cls,
        payment_link_id: uuid.UUID | str,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        if not cls._is_valid_uuid(payment_link_id):
            return cls.get_queryset().none()

        return cls.get_queryset(
            include_payment_link=include_payment_link,
        ).filter(payment_link_id=payment_link_id)

    @classmethod
    def get_for_organization(
        cls,
        organization_id: uuid.UUID | str,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        if not cls._is_valid_uuid(organization_id):
            return cls.get_queryset().none()

        return cls.get_queryset(
            include_payment_link=include_payment_link,
        ).filter(organization_id=organization_id)

    @classmethod
    def get_for_context(
        cls,
        context_id: uuid.UUID | str,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        if not cls._is_valid_uuid(context_id):
            return cls.get_queryset().none()

        return cls.get_queryset(
            include_payment_link=include_payment_link,
        ).filter(context_id=context_id)

    @classmethod
    def get_for_organization_and_context(
        cls,
        organization_id: uuid.UUID | str,
        context_id: uuid.UUID | str | None,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        if not cls._is_valid_uuid(organization_id):
            return cls.get_queryset().none()

        queryset = cls.get_queryset(
            include_payment_link=include_payment_link,
        ).filter(organization_id=organization_id)

        if context_id is None:
            return queryset.filter(context_id__isnull=True)

        if not cls._is_valid_uuid(context_id):
            return queryset.none()

        return queryset.filter(context_id=context_id)

    @classmethod
    def get_for_actor(
        cls,
        actor_id: uuid.UUID | str,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        if not cls._is_valid_uuid(actor_id):
            return cls.get_queryset().none()

        return cls.get_queryset(
            include_payment_link=include_payment_link,
        ).filter(actor_id=actor_id)

    @classmethod
    def get_for_visitor(
        cls,
        visitor_id: str,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        if not isinstance(visitor_id, str) or not visitor_id.strip():
            return cls.get_queryset().none()

        return cls.get_queryset(
            include_payment_link=include_payment_link,
        ).filter(visitor_id=visitor_id.strip())

    @classmethod
    def get_for_session(
        cls,
        session_key: str,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        if not isinstance(session_key, str) or not session_key.strip():
            return cls.get_queryset().none()

        return cls.get_queryset(
            include_payment_link=include_payment_link,
        ).filter(session_key=session_key.strip())

    @classmethod
    def get_for_ip_address(
        cls,
        ip_address: str,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        if not isinstance(ip_address, str) or not ip_address.strip():
            return cls.get_queryset().none()

        return cls.get_queryset(
            include_payment_link=include_payment_link,
        ).filter(ip_address=ip_address.strip())

    @classmethod
    def get_by_access_type(
        cls,
        access_type: str,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        if access_type not in PaymentLinkAccessLog.AccessType.values:
            return cls.get_queryset().none()

        return cls.get_queryset(
            include_payment_link=include_payment_link,
        ).filter(access_type=access_type)

    @classmethod
    def get_by_access_method(
        cls,
        access_method: str,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        if access_method not in PaymentLinkAccessLog.AccessMethod.values:
            return cls.get_queryset().none()

        return cls.get_queryset(
            include_payment_link=include_payment_link,
        ).filter(access_method=access_method)

    @classmethod
    def get_by_result(
        cls,
        result: str,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        if result not in PaymentLinkAccessLog.Result.values:
            return cls.get_queryset().none()

        return cls.get_queryset(
            include_payment_link=include_payment_link,
        ).filter(result=result)

    @classmethod
    def get_allowed(
        cls,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        return cls.get_by_result(
            PaymentLinkAccessLog.Result.ALLOWED,
            include_payment_link=include_payment_link,
        )

    @classmethod
    def get_denied(
        cls,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        return cls.get_by_result(
            PaymentLinkAccessLog.Result.DENIED,
            include_payment_link=include_payment_link,
        )

    @classmethod
    def get_challenged(
        cls,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        return cls.get_by_result(
            PaymentLinkAccessLog.Result.CHALLENGED,
            include_payment_link=include_payment_link,
        )

    @classmethod
    def get_failed(
        cls,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        return cls.get_by_result(
            PaymentLinkAccessLog.Result.FAILED,
            include_payment_link=include_payment_link,
        )

    @classmethod
    def get_unsuccessful(
        cls,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        return cls.get_queryset(
            include_payment_link=include_payment_link,
        ).filter(
            result__in=[
                PaymentLinkAccessLog.Result.DENIED,
                PaymentLinkAccessLog.Result.CHALLENGED,
                PaymentLinkAccessLog.Result.FAILED,
            ]
        )

    @classmethod
    def get_authenticated(
        cls,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        return cls.get_queryset(
            include_payment_link=include_payment_link,
        ).filter(is_authenticated=True)

    @classmethod
    def get_unauthenticated(
        cls,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        return cls.get_queryset(
            include_payment_link=include_payment_link,
        ).filter(is_authenticated=False)

    @classmethod
    def get_public_accesses(
        cls,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        return cls.get_by_access_method(
            PaymentLinkAccessLog.AccessMethod.PUBLIC,
            include_payment_link=include_payment_link,
        )

    @classmethod
    def get_api_accesses(
        cls,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        return cls.get_by_access_method(
            PaymentLinkAccessLog.AccessMethod.API,
            include_payment_link=include_payment_link,
        )

    @classmethod
    def get_with_actor(
        cls,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        return cls.get_queryset(
            include_payment_link=include_payment_link,
        ).filter(actor_id__isnull=False)

    @classmethod
    def get_without_actor(
        cls,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        return cls.get_queryset(
            include_payment_link=include_payment_link,
        ).filter(actor_id__isnull=True)

    @classmethod
    def get_with_visitor_identifier(
        cls,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        return cls.get_queryset(
            include_payment_link=include_payment_link,
        ).exclude(visitor_id="")

    @classmethod
    def get_without_visitor_identifier(
        cls,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        return cls.get_queryset(
            include_payment_link=include_payment_link,
        ).filter(visitor_id="")

    @classmethod
    def get_with_request_identifier(
        cls,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        return cls.get_queryset(
            include_payment_link=include_payment_link,
        ).filter(request_id__isnull=False)

    @classmethod
    def get_with_failure_reason(
        cls,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        return cls.get_queryset(
            include_payment_link=include_payment_link,
        ).exclude(failure_reason="")

    @classmethod
    def get_for_country(
        cls,
        country_code: str,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        normalized_code = cls._normalize_country_code(country_code)

        if normalized_code is None:
            return cls.get_queryset().none()

        return cls.get_queryset(
            include_payment_link=include_payment_link,
        ).filter(country_code=normalized_code)

    @classmethod
    def get_for_http_method(
        cls,
        http_method: str,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        normalized_method = cls._normalize_http_method(http_method)

        if normalized_method is None:
            return cls.get_queryset().none()

        return cls.get_queryset(
            include_payment_link=include_payment_link,
        ).filter(http_method=normalized_method)

    @classmethod
    def get_for_http_status(
        cls,
        status_code: int,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        if (
            isinstance(status_code, bool)
            or not isinstance(status_code, int)
            or not 100 <= status_code <= 599
        ):
            return cls.get_queryset().none()

        return cls.get_queryset(
            include_payment_link=include_payment_link,
        ).filter(http_status_code=status_code)

    @classmethod
    def get_for_http_status_range(
        cls,
        minimum: int,
        maximum: int,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        if (
            isinstance(minimum, bool)
            or isinstance(maximum, bool)
            or not isinstance(minimum, int)
            or not isinstance(maximum, int)
            or minimum < 100
            or maximum > 599
            or minimum > maximum
        ):
            return cls.get_queryset().none()

        return cls.get_queryset(
            include_payment_link=include_payment_link,
        ).filter(
            http_status_code__gte=minimum,
            http_status_code__lte=maximum,
        )

    @classmethod
    def get_for_date_range(
        cls,
        start: datetime | None = None,
        end: datetime | None = None,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        if start is not None and not isinstance(start, datetime):
            return cls.get_queryset().none()

        if end is not None and not isinstance(end, datetime):
            return cls.get_queryset().none()

        if start is not None and end is not None and start >= end:
            return cls.get_queryset().none()

        queryset = cls.get_queryset(
            include_payment_link=include_payment_link,
        )

        if start is not None:
            queryset = queryset.filter(accessed_at__gte=start)

        if end is not None:
            queryset = queryset.filter(accessed_at__lt=end)

        return queryset

    @classmethod
    def get_recent(
        cls,
        *,
        limit: int = 100,
        organization_id: uuid.UUID | str | None = None,
        payment_link_id: uuid.UUID | str | None = None,
        include_payment_link: bool = False,
    ) -> QuerySet:
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            return cls.get_queryset().none()

        queryset = cls.get_queryset(
            include_payment_link=include_payment_link,
        )

        if organization_id is not None:
            if not cls._is_valid_uuid(organization_id):
                return queryset.none()
            queryset = queryset.filter(organization_id=organization_id)

        if payment_link_id is not None:
            if not cls._is_valid_uuid(payment_link_id):
                return queryset.none()
            queryset = queryset.filter(payment_link_id=payment_link_id)

        return queryset.order_by("-accessed_at", "-created_at")[:limit]

    @classmethod
    def get_slow_requests(
        cls,
        *,
        minimum_duration_ms: int = 1000,
        include_payment_link: bool = False,
    ) -> QuerySet:
        if (
            isinstance(minimum_duration_ms, bool)
            or not isinstance(minimum_duration_ms, int)
            or minimum_duration_ms < 0
        ):
            return cls.get_queryset().none()

        return cls.get_queryset(
            include_payment_link=include_payment_link,
        ).filter(duration_ms__gte=minimum_duration_ms)

    @classmethod
    def get_without_duration(
        cls,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        return cls.get_queryset(
            include_payment_link=include_payment_link,
        ).filter(duration_ms__isnull=True)

    @classmethod
    def get_within_duration_range(
        cls,
        minimum_duration_ms: int,
        maximum_duration_ms: int,
        *,
        include_payment_link: bool = False,
    ) -> QuerySet:
        if (
            isinstance(minimum_duration_ms, bool)
            or isinstance(maximum_duration_ms, bool)
            or not isinstance(minimum_duration_ms, int)
            or not isinstance(maximum_duration_ms, int)
            or minimum_duration_ms < 0
            or maximum_duration_ms < minimum_duration_ms
        ):
            return cls.get_queryset().none()

        return cls.get_queryset(
            include_payment_link=include_payment_link,
        ).filter(
            duration_ms__gte=minimum_duration_ms,
            duration_ms__lte=maximum_duration_ms,
        )

    @classmethod
    def search(
        cls,
        term: str,
        *,
        organization_id: uuid.UUID | str | None = None,
        payment_link_id: uuid.UUID | str | None = None,
        include_payment_link: bool = False,
    ) -> QuerySet:
        if not isinstance(term, str) or not term.strip():
            return cls.get_queryset().none()

        from django.db.models import Q

        normalized_term = term.strip()

        queryset = cls.get_queryset(
            include_payment_link=include_payment_link,
        ).filter(
            Q(visitor_id__icontains=normalized_term)
            | Q(session_key__icontains=normalized_term)
            | Q(user_agent__icontains=normalized_term)
            | Q(referrer_url__icontains=normalized_term)
            | Q(request_path__icontains=normalized_term)
            | Q(failure_reason__icontains=normalized_term)
            | Q(ip_address__icontains=normalized_term)
            | Q(country_code__icontains=normalized_term)
            | Q(http_method__icontains=normalized_term)
        )

        if organization_id is not None:
            if not cls._is_valid_uuid(organization_id):
                return queryset.none()
            queryset = queryset.filter(organization_id=organization_id)

        if payment_link_id is not None:
            if not cls._is_valid_uuid(payment_link_id):
                return queryset.none()
            queryset = queryset.filter(payment_link_id=payment_link_id)

        return queryset.distinct()

    @classmethod
    def count_for_payment_link(
        cls,
        payment_link_id: uuid.UUID | str,
    ) -> int:
        if not cls._is_valid_uuid(payment_link_id):
            return 0

        return PaymentLinkAccessLog.objects.filter(
            payment_link_id=payment_link_id,
        ).count()

    @classmethod
    def count_for_organization(
        cls,
        organization_id: uuid.UUID | str,
    ) -> int:
        if not cls._is_valid_uuid(organization_id):
            return 0

        return PaymentLinkAccessLog.objects.filter(
            organization_id=organization_id,
        ).count()

    @classmethod
    def count_by_result(
        cls,
        result: str,
        *,
        organization_id: uuid.UUID | str | None = None,
        payment_link_id: uuid.UUID | str | None = None,
    ) -> int:
        if result not in PaymentLinkAccessLog.Result.values:
            return 0

        queryset = PaymentLinkAccessLog.objects.filter(result=result)

        if organization_id is not None:
            if not cls._is_valid_uuid(organization_id):
                return 0
            queryset = queryset.filter(organization_id=organization_id)

        if payment_link_id is not None:
            if not cls._is_valid_uuid(payment_link_id):
                return 0
            queryset = queryset.filter(payment_link_id=payment_link_id)

        return queryset.count()

    @classmethod
    def count_by_access_type(
        cls,
        access_type: str,
        *,
        organization_id: uuid.UUID | str | None = None,
        payment_link_id: uuid.UUID | str | None = None,
    ) -> int:
        if access_type not in PaymentLinkAccessLog.AccessType.values:
            return 0

        queryset = PaymentLinkAccessLog.objects.filter(
            access_type=access_type,
        )

        if organization_id is not None:
            if not cls._is_valid_uuid(organization_id):
                return 0
            queryset = queryset.filter(organization_id=organization_id)

        if payment_link_id is not None:
            if not cls._is_valid_uuid(payment_link_id):
                return 0
            queryset = queryset.filter(payment_link_id=payment_link_id)

        return queryset.count()

    @classmethod
    def count_authenticated(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        payment_link_id: uuid.UUID | str | None = None,
    ) -> int:
        queryset = PaymentLinkAccessLog.objects.filter(is_authenticated=True)

        if organization_id is not None:
            if not cls._is_valid_uuid(organization_id):
                return 0
            queryset = queryset.filter(organization_id=organization_id)

        if payment_link_id is not None:
            if not cls._is_valid_uuid(payment_link_id):
                return 0
            queryset = queryset.filter(payment_link_id=payment_link_id)

        return queryset.count()

    @classmethod
    def count_unsuccessful(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        payment_link_id: uuid.UUID | str | None = None,
    ) -> int:
        queryset = PaymentLinkAccessLog.objects.filter(
            result__in=[
                PaymentLinkAccessLog.Result.DENIED,
                PaymentLinkAccessLog.Result.CHALLENGED,
                PaymentLinkAccessLog.Result.FAILED,
            ]
        )

        if organization_id is not None:
            if not cls._is_valid_uuid(organization_id):
                return 0
            queryset = queryset.filter(organization_id=organization_id)

        if payment_link_id is not None:
            if not cls._is_valid_uuid(payment_link_id):
                return 0
            queryset = queryset.filter(payment_link_id=payment_link_id)

        return queryset.count()

    @classmethod
    def get_result_counts(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        payment_link_id: uuid.UUID | str | None = None,
    ) -> dict[str, int]:
        queryset = PaymentLinkAccessLog.objects.all()

        if organization_id is not None:
            if not cls._is_valid_uuid(organization_id):
                return {value: 0 for value in PaymentLinkAccessLog.Result.values}
            queryset = queryset.filter(organization_id=organization_id)

        if payment_link_id is not None:
            if not cls._is_valid_uuid(payment_link_id):
                return {value: 0 for value in PaymentLinkAccessLog.Result.values}
            queryset = queryset.filter(payment_link_id=payment_link_id)

        counts = {
            row["result"]: row["total"]
            for row in queryset.values("result").annotate(
                total=__import__("django.db.models", fromlist=["Count"]).Count("id")
            )
        }

        return {
            value: counts.get(value, 0)
            for value in PaymentLinkAccessLog.Result.values
        }

    @classmethod
    def get_access_type_counts(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        payment_link_id: uuid.UUID | str | None = None,
    ) -> dict[str, int]:
        from django.db.models import Count

        queryset = PaymentLinkAccessLog.objects.all()

        if organization_id is not None:
            if not cls._is_valid_uuid(organization_id):
                return {
                    value: 0
                    for value in PaymentLinkAccessLog.AccessType.values
                }
            queryset = queryset.filter(organization_id=organization_id)

        if payment_link_id is not None:
            if not cls._is_valid_uuid(payment_link_id):
                return {
                    value: 0
                    for value in PaymentLinkAccessLog.AccessType.values
                }
            queryset = queryset.filter(payment_link_id=payment_link_id)

        counts = {
            row["access_type"]: row["total"]
            for row in queryset.values("access_type").annotate(
                total=Count("id"),
            )
        }

        return {
            value: counts.get(value, 0)
            for value in PaymentLinkAccessLog.AccessType.values
        }

    @classmethod
    def get_access_method_counts(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        payment_link_id: uuid.UUID | str | None = None,
    ) -> dict[str, int]:
        from django.db.models import Count

        queryset = PaymentLinkAccessLog.objects.all()

        if organization_id is not None:
            if not cls._is_valid_uuid(organization_id):
                return {
                    value: 0
                    for value in PaymentLinkAccessLog.AccessMethod.values
                }
            queryset = queryset.filter(organization_id=organization_id)

        if payment_link_id is not None:
            if not cls._is_valid_uuid(payment_link_id):
                return {
                    value: 0
                    for value in PaymentLinkAccessLog.AccessMethod.values
                }
            queryset = queryset.filter(payment_link_id=payment_link_id)

        counts = {
            row["access_method"]: row["total"]
            for row in queryset.values("access_method").annotate(
                total=Count("id"),
            )
        }

        return {
            value: counts.get(value, 0)
            for value in PaymentLinkAccessLog.AccessMethod.values
        }

    @classmethod
    def get_average_duration(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        payment_link_id: uuid.UUID | str | None = None,
        result: str | None = None,
    ) -> float | None:
        from django.db.models import Avg

        queryset = PaymentLinkAccessLog.objects.filter(
            duration_ms__isnull=False,
        )

        if organization_id is not None:
            if not cls._is_valid_uuid(organization_id):
                return None
            queryset = queryset.filter(organization_id=organization_id)

        if payment_link_id is not None:
            if not cls._is_valid_uuid(payment_link_id):
                return None
            queryset = queryset.filter(payment_link_id=payment_link_id)

        if result is not None:
            if result not in PaymentLinkAccessLog.Result.values:
                return None
            queryset = queryset.filter(result=result)

        return queryset.aggregate(value=Avg("duration_ms"))["value"]

    @classmethod
    def get_latest_access(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        payment_link_id: uuid.UUID | str | None = None,
    ) -> PaymentLinkAccessLog | None:
        queryset = PaymentLinkAccessLog.objects.all()

        if organization_id is not None:
            if not cls._is_valid_uuid(organization_id):
                return None
            queryset = queryset.filter(organization_id=organization_id)

        if payment_link_id is not None:
            if not cls._is_valid_uuid(payment_link_id):
                return None
            queryset = queryset.filter(payment_link_id=payment_link_id)

        return queryset.order_by("-accessed_at", "-created_at").first()

    @classmethod
    def get_oldest_access(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        payment_link_id: uuid.UUID | str | None = None,
    ) -> PaymentLinkAccessLog | None:
        queryset = PaymentLinkAccessLog.objects.all()

        if organization_id is not None:
            if not cls._is_valid_uuid(organization_id):
                return None
            queryset = queryset.filter(organization_id=organization_id)

        if payment_link_id is not None:
            if not cls._is_valid_uuid(payment_link_id):
                return None
            queryset = queryset.filter(payment_link_id=payment_link_id)

        return queryset.order_by("accessed_at", "created_at").first()

    @classmethod
    def exists_for_payment_link(
        cls,
        payment_link_id: uuid.UUID | str,
    ) -> bool:
        if not cls._is_valid_uuid(payment_link_id):
            return False

        return PaymentLinkAccessLog.objects.filter(
            payment_link_id=payment_link_id,
        ).exists()

    @classmethod
    def exists_for_request(
        cls,
        request_id: uuid.UUID | str,
    ) -> bool:
        if not cls._is_valid_uuid(request_id):
            return False

        return PaymentLinkAccessLog.objects.filter(
            request_id=request_id,
        ).exists()

    @classmethod
    def get_distinct_visitor_count(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        payment_link_id: uuid.UUID | str | None = None,
    ) -> int:
        queryset = PaymentLinkAccessLog.objects.exclude(visitor_id="")

        if organization_id is not None:
            if not cls._is_valid_uuid(organization_id):
                return 0
            queryset = queryset.filter(organization_id=organization_id)

        if payment_link_id is not None:
            if not cls._is_valid_uuid(payment_link_id):
                return 0
            queryset = queryset.filter(payment_link_id=payment_link_id)

        return queryset.values("visitor_id").distinct().count()

    @classmethod
    def get_distinct_actor_count(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        payment_link_id: uuid.UUID | str | None = None,
    ) -> int:
        queryset = PaymentLinkAccessLog.objects.filter(
            actor_id__isnull=False,
        )

        if organization_id is not None:
            if not cls._is_valid_uuid(organization_id):
                return 0
            queryset = queryset.filter(organization_id=organization_id)

        if payment_link_id is not None:
            if not cls._is_valid_uuid(payment_link_id):
                return 0
            queryset = queryset.filter(payment_link_id=payment_link_id)

        return queryset.values("actor_id").distinct().count()

    @classmethod
    def get_queryset_for_export(
        cls,
        *,
        organization_id: uuid.UUID | str,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> QuerySet:
        if not cls._is_valid_uuid(organization_id):
            return cls.get_queryset().none()

        queryset = cls.get_queryset(
            include_payment_link=True,
        ).filter(organization_id=organization_id)

        if start is not None:
            queryset = queryset.filter(accessed_at__gte=start)

        if end is not None:
            queryset = queryset.filter(accessed_at__lt=end)

        return queryset.order_by("-accessed_at", "-created_at")

    @classmethod
    def get_today(
        cls,
        *,
        organization_id: uuid.UUID | str | None = None,
        payment_link_id: uuid.UUID | str | None = None,
        now: datetime | None = None,
    ) -> QuerySet:
        current_time = now or timezone.now()
        local_date = timezone.localtime(current_time).date()
        start = timezone.make_aware(
            datetime.combine(local_date, datetime.min.time()),
            timezone.get_current_timezone(),
        )
        end = start + timezone.timedelta(days=1)

        return cls.get_date_range(
            start,
            end,
            organization_id=organization_id,
            payment_link_id=payment_link_id,
        )

    @classmethod
    def get_date_range(
        cls,
        start: datetime,
        end: datetime,
        *,
        organization_id: uuid.UUID | str | None = None,
        payment_link_id: uuid.UUID | str | None = None,
    ) -> QuerySet:
        if not isinstance(start, datetime) or not isinstance(end, datetime):
            return cls.get_queryset().none()

        if start >= end:
            return cls.get_queryset().none()

        queryset = cls.get_queryset().filter(
            accessed_at__gte=start,
            accessed_at__lt=end,
        )

        if organization_id is not None:
            if not cls._is_valid_uuid(organization_id):
                return queryset.none()
            queryset = queryset.filter(organization_id=organization_id)

        if payment_link_id is not None:
            if not cls._is_valid_uuid(payment_link_id):
                return queryset.none()
            queryset = queryset.filter(payment_link_id=payment_link_id)

        return queryset

    @staticmethod
    def _is_valid_uuid(value: uuid.UUID | str) -> bool:
        if isinstance(value, uuid.UUID):
            return True

        if not isinstance(value, str):
            return False

        try:
            uuid.UUID(value)
        except (ValueError, TypeError, AttributeError):
            return False

        return True

    @staticmethod
    def _normalize_country_code(value: str) -> str | None:
        if not isinstance(value, str):
            return None

        normalized = value.strip().upper()

        if len(normalized) != 2 or not normalized.isalpha():
            return None

        return normalized

    @staticmethod
    def _normalize_http_method(value: str) -> str | None:
        if not isinstance(value, str):
            return None

        normalized = value.strip().upper()

        if (
            not normalized
            or len(normalized) > 10
            or not normalized.isalpha()
        ):
            return None

        return normalized