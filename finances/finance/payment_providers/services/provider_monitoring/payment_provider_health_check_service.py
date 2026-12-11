from datetime import datetime
from typing import Any, Iterable
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_monitoring.payment_provider_health_check import (
    PaymentProviderHealthCheck,
)
from core.finance.payment_providers.selectors.provider_monitoring.payment_provider_health_check_selector import (
    PaymentProviderHealthCheckSelector,
)


class PaymentProviderHealthCheckService:
    model = PaymentProviderHealthCheck
    selector = PaymentProviderHealthCheckSelector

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
    def _normalize_metadata(cls, metadata: Any) -> dict[str, Any]:
        if metadata is None:
            return {}

        if not isinstance(metadata, dict):
            raise ValidationError({
                "metadata": "Metadata must be a dictionary.",
            })

        return metadata.copy()

    @classmethod
    def _get_instance(
        cls,
        health_check_id: Any,
        *,
        lock: bool = False,
    ) -> PaymentProviderHealthCheck:
        normalized_id = cls._normalize_uuid(health_check_id)
        if normalized_id is None:
            raise ValidationError({
                "id": "A valid health check ID is required.",
            })

        queryset = cls.model.objects.all()

        if lock:
            queryset = queryset.select_for_update()

        try:
            return queryset.get(pk=normalized_id)
        except cls.model.DoesNotExist:
            raise cls.model.DoesNotExist(
                f"Payment provider health check '{normalized_id}' does not exist."
            )

    @classmethod
    def _validate_provider_id(cls, provider_id: Any) -> UUID:
        normalized_id = cls._normalize_uuid(provider_id)

        if normalized_id is None:
            raise ValidationError({
                "provider": "A valid payment provider ID is required.",
            })

        return normalized_id

    @classmethod
    def _validate_choice(
        cls,
        field_name: str,
        value: str | None,
    ) -> None:
        if value is None:
            return

        field = cls.model._meta.get_field(field_name)
        valid_values = {
            choice[0]
            for choice in field.choices
        }

        if value not in valid_values:
            raise ValidationError({
                field_name: (
                    f"Invalid {field_name.replace('_', ' ')}. "
                    f"Expected one of: {', '.join(sorted(valid_values))}."
                ),
            })

    @classmethod
    def _validate_datetime_range(
        cls,
        checked_at: datetime | None,
        completed_at: datetime | None,
    ) -> None:
        if checked_at is None or completed_at is None:
            return

        normalized_checked_at = cls.selector._normalize_datetime(
            checked_at,
        )
        normalized_completed_at = cls.selector._normalize_datetime(
            completed_at,
        )

        if (
            normalized_checked_at is None
            or normalized_completed_at is None
        ):
            raise ValidationError({
                "completed_at": "Valid check and completion datetimes are required.",
            })

        if normalized_completed_at < normalized_checked_at:
            raise ValidationError({
                "completed_at": "Completion time cannot precede the check time.",
            })

    @classmethod
    def _validate_response_values(
        cls,
        *,
        response_time_ms: int | None = None,
        timeout_ms: int | None = None,
        response_status_code: int | None = None,
    ) -> None:
        errors = {}

        if response_time_ms is not None:
            if (
                not isinstance(response_time_ms, int)
                or isinstance(response_time_ms, bool)
                or response_time_ms < 0
            ):
                errors["response_time_ms"] = (
                    "Response time must be a nonnegative integer."
                )

        if timeout_ms is not None:
            if (
                not isinstance(timeout_ms, int)
                or isinstance(timeout_ms, bool)
                or timeout_ms <= 0
            ):
                errors["timeout_ms"] = (
                    "Timeout must be a positive integer."
                )

        if response_status_code is not None:
            if (
                not isinstance(response_status_code, int)
                or isinstance(response_status_code, bool)
                or not 0 <= response_status_code <= 599
            ):
                errors["response_status_code"] = (
                    "Response status code must be an integer between 0 and 599."
                )

        if errors:
            raise ValidationError(errors)

    @classmethod
    def _validate_text_fields(cls, data: dict[str, Any]) -> None:
        errors = {}

        for field_name in (
            "name",
            "endpoint",
            "description",
            "error_code",
            "error_message",
            "response_summary",
        ):
            value = data.get(field_name)

            if value is not None and not isinstance(value, str):
                errors[field_name] = "This field must be a string."

        if errors:
            raise ValidationError(errors)

    @classmethod
    def _prepare_create_data(
        cls,
        *,
        provider_id: Any,
        check_type: str,
        status: str,
        environment: str,
        name: str,
        endpoint: str,
        description: str,
        response_status_code: int | None,
        response_time_ms: int | None,
        timeout_ms: int | None,
        error_code: str,
        error_message: str,
        response_summary: str,
        checked_at: datetime | None,
        completed_at: datetime | None,
        is_active: bool,
        metadata: dict[str, Any] | None,
    ) -> dict[str, Any]:
        normalized_provider_id = cls._validate_provider_id(
            provider_id,
        )

        cls._validate_choice("check_type", check_type)
        cls._validate_choice("status", status)
        cls._validate_choice("environment", environment)

        data = {
            "provider_id": normalized_provider_id,
            "check_type": check_type,
            "status": status,
            "environment": environment,
            "name": name,
            "endpoint": endpoint,
            "description": description,
            "response_status_code": response_status_code,
            "response_time_ms": response_time_ms,
            "timeout_ms": timeout_ms,
            "error_code": error_code,
            "error_message": error_message,
            "response_summary": response_summary,
            "checked_at": checked_at or timezone.now(),
            "completed_at": completed_at,
            "is_active": is_active,
            "metadata": cls._normalize_metadata(metadata),
        }

        cls._validate_response_values(
            response_time_ms=response_time_ms,
            timeout_ms=timeout_ms,
            response_status_code=response_status_code,
        )
        cls._validate_datetime_range(
            data["checked_at"],
            completed_at,
        )
        cls._validate_text_fields(data)

        return data

    @classmethod
    @transaction.atomic
    def create_health_check(
        cls,
        *,
        provider_id: Any,
        check_type: str = PaymentProviderHealthCheck.CheckType.API,
        status: str = PaymentProviderHealthCheck.Status.HEALTHY,
        environment: str = PaymentProviderHealthCheck.Environment.UNKNOWN,
        name: str = "",
        endpoint: str = "",
        description: str = "",
        response_status_code: int | None = None,
        response_time_ms: int | None = None,
        timeout_ms: int | None = None,
        error_code: str = "",
        error_message: str = "",
        response_summary: str = "",
        checked_at: datetime | None = None,
        completed_at: datetime | None = None,
        is_active: bool = True,
        metadata: dict[str, Any] | None = None,
    ) -> PaymentProviderHealthCheck:
        data = cls._prepare_create_data(
            provider_id=provider_id,
            check_type=check_type,
            status=status,
            environment=environment,
            name=name,
            endpoint=endpoint,
            description=description,
            response_status_code=response_status_code,
            response_time_ms=response_time_ms,
            timeout_ms=timeout_ms,
            error_code=error_code,
            error_message=error_message,
            response_summary=response_summary,
            checked_at=checked_at,
            completed_at=completed_at,
            is_active=is_active,
            metadata=metadata,
        )

        health_check = cls.model(**data)
        health_check.save()

        return health_check

    @classmethod
    @transaction.atomic
    def record_health_check(
        cls,
        *,
        provider_id: Any,
        status: str,
        check_type: str = PaymentProviderHealthCheck.CheckType.API,
        environment: str = PaymentProviderHealthCheck.Environment.UNKNOWN,
        response_time_ms: int | None = None,
        response_status_code: int | None = None,
        timeout_ms: int | None = None,
        error_code: str = "",
        error_message: str = "",
        response_summary: str = "",
        name: str = "",
        endpoint: str = "",
        description: str = "",
        checked_at: datetime | None = None,
        completed_at: datetime | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> PaymentProviderHealthCheck:
        return cls.create_health_check(
            provider_id=provider_id,
            check_type=check_type,
            status=status,
            environment=environment,
            name=name,
            endpoint=endpoint,
            description=description,
            response_status_code=response_status_code,
            response_time_ms=response_time_ms,
            timeout_ms=timeout_ms,
            error_code=error_code,
            error_message=error_message,
            response_summary=response_summary,
            checked_at=checked_at,
            completed_at=completed_at or timezone.now(),
            is_active=True,
            metadata=metadata,
        )

    @classmethod
    @transaction.atomic
    def update_health_check(
        cls,
        health_check_id: Any,
        **updates: Any,
    ) -> PaymentProviderHealthCheck:
        allowed_fields = {
            "check_type",
            "status",
            "environment",
            "name",
            "endpoint",
            "description",
            "response_status_code",
            "response_time_ms",
            "timeout_ms",
            "error_code",
            "error_message",
            "response_summary",
            "checked_at",
            "completed_at",
            "is_active",
            "metadata",
        }

        unsupported_fields = set(updates) - allowed_fields
        if unsupported_fields:
            raise ValidationError({
                "fields": (
                    "Unsupported health check fields: "
                    f"{', '.join(sorted(unsupported_fields))}."
                ),
            })

        health_check = cls._get_instance(
            health_check_id,
            lock=True,
        )

        if not updates:
            return health_check

        for field_name in ("check_type", "status", "environment"):
            if field_name in updates:
                cls._validate_choice(
                    field_name,
                    updates[field_name],
                )

        if "metadata" in updates:
            updates["metadata"] = cls._normalize_metadata(
                updates["metadata"],
            )

        cls._validate_response_values(
            response_time_ms=updates.get(
                "response_time_ms",
                health_check.response_time_ms,
            ),
            timeout_ms=updates.get(
                "timeout_ms",
                health_check.timeout_ms,
            ),
            response_status_code=updates.get(
                "response_status_code",
                health_check.response_status_code,
            ),
        )

        cls._validate_text_fields(updates)

        checked_at = updates.get(
            "checked_at",
            health_check.checked_at,
        )
        completed_at = updates.get(
            "completed_at",
            health_check.completed_at,
        )
        cls._validate_datetime_range(
            checked_at,
            completed_at,
        )

        for field_name, value in updates.items():
            setattr(health_check, field_name, value)

        health_check.save()

        return health_check

    @classmethod
    @transaction.atomic
    def complete_health_check(
        cls,
        health_check_id: Any,
        *,
        status: str,
        response_time_ms: int | None = None,
        response_status_code: int | None = None,
        error_code: str = "",
        error_message: str = "",
        response_summary: str = "",
        completed_at: datetime | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> PaymentProviderHealthCheck:
        cls._validate_choice("status", status)

        if status == cls.model.Status.HEALTHY and error_message:
            raise ValidationError({
                "error_message": (
                    "A healthy check cannot contain an error message."
                ),
            })

        health_check = cls._get_instance(
            health_check_id,
            lock=True,
        )

        if health_check.is_completed:
            raise ValidationError({
                "completed_at": "This health check has already been completed.",
            })

        completion_time = completed_at or timezone.now()

        updates = {
            "status": status,
            "response_time_ms": response_time_ms,
            "response_status_code": response_status_code,
            "error_code": error_code,
            "error_message": error_message,
            "response_summary": response_summary,
            "completed_at": completion_time,
        }

        if metadata is not None:
            updates["metadata"] = cls._normalize_metadata(metadata)

        cls._validate_response_values(
            response_time_ms=response_time_ms,
            response_status_code=response_status_code,
        )
        cls._validate_datetime_range(
            health_check.checked_at,
            completion_time,
        )
        cls._validate_text_fields(updates)

        for field_name, value in updates.items():
            setattr(health_check, field_name, value)

        health_check.save()

        return health_check

    @classmethod
    @transaction.atomic
    def mark_healthy(
        cls,
        health_check_id: Any,
        *,
        response_time_ms: int | None = None,
        response_status_code: int | None = None,
        response_summary: str = "",
        completed_at: datetime | None = None,
    ) -> PaymentProviderHealthCheck:
        return cls.complete_health_check(
            health_check_id,
            status=cls.model.Status.HEALTHY,
            response_time_ms=response_time_ms,
            response_status_code=response_status_code,
            response_summary=response_summary,
            completed_at=completed_at,
        )

    @classmethod
    @transaction.atomic
    def mark_degraded(
        cls,
        health_check_id: Any,
        *,
        error_code: str = "",
        error_message: str = "",
        response_time_ms: int | None = None,
        response_status_code: int | None = None,
        response_summary: str = "",
        completed_at: datetime | None = None,
    ) -> PaymentProviderHealthCheck:
        return cls.complete_health_check(
            health_check_id,
            status=cls.model.Status.DEGRADED,
            response_time_ms=response_time_ms,
            response_status_code=response_status_code,
            error_code=error_code,
            error_message=error_message,
            response_summary=response_summary,
            completed_at=completed_at,
        )

    @classmethod
    @transaction.atomic
    def mark_unhealthy(
        cls,
        health_check_id: Any,
        *,
        error_code: str = "",
        error_message: str = "",
        response_time_ms: int | None = None,
        response_status_code: int | None = None,
        response_summary: str = "",
        completed_at: datetime | None = None,
    ) -> PaymentProviderHealthCheck:
        return cls.complete_health_check(
            health_check_id,
            status=cls.model.Status.UNHEALTHY,
            response_time_ms=response_time_ms,
            response_status_code=response_status_code,
            error_code=error_code,
            error_message=error_message,
            response_summary=response_summary,
            completed_at=completed_at,
        )

    @classmethod
    @transaction.atomic
    def mark_timeout(
        cls,
        health_check_id: Any,
        *,
        error_message: str,
        timeout_ms: int | None = None,
        response_time_ms: int | None = None,
        completed_at: datetime | None = None,
    ) -> PaymentProviderHealthCheck:
        if not error_message or not error_message.strip():
            raise ValidationError({
                "error_message": "A timeout check must include an error message.",
            })

        health_check = cls._get_instance(
            health_check_id,
            lock=True,
        )

        if timeout_ms is not None:
            cls._validate_response_values(
                timeout_ms=timeout_ms,
            )
            health_check.timeout_ms = timeout_ms

        return cls.complete_health_check(
            health_check.pk,
            status=cls.model.Status.TIMEOUT,
            response_time_ms=response_time_ms,
            error_message=error_message,
            completed_at=completed_at,
        )

    @classmethod
    @transaction.atomic
    def mark_error(
        cls,
        health_check_id: Any,
        *,
        error_code: str = "",
        error_message: str = "",
        response_time_ms: int | None = None,
        completed_at: datetime | None = None,
    ) -> PaymentProviderHealthCheck:
        return cls.complete_health_check(
            health_check_id,
            status=cls.model.Status.ERROR,
            response_time_ms=response_time_ms,
            error_code=error_code,
            error_message=error_message,
            completed_at=completed_at,
        )

    @classmethod
    @transaction.atomic
    def skip_health_check(
        cls,
        health_check_id: Any,
        *,
        reason: str = "",
        completed_at: datetime | None = None,
    ) -> PaymentProviderHealthCheck:
        return cls.complete_health_check(
            health_check_id,
            status=cls.model.Status.SKIPPED,
            error_message=reason,
            completed_at=completed_at,
        )

    @classmethod
    @transaction.atomic
    def deactivate_health_check(
        cls,
        health_check_id: Any,
    ) -> PaymentProviderHealthCheck:
        health_check = cls._get_instance(
            health_check_id,
            lock=True,
        )

        if not health_check.is_active:
            return health_check

        health_check.is_active = False
        health_check.save(update_fields=["is_active", "updated_at"])

        return health_check

    @classmethod
    @transaction.atomic
    def activate_health_check(
        cls,
        health_check_id: Any,
    ) -> PaymentProviderHealthCheck:
        health_check = cls._get_instance(
            health_check_id,
            lock=True,
        )

        if health_check.is_active:
            return health_check

        health_check.is_active = True
        health_check.save(update_fields=["is_active", "updated_at"])

        return health_check

    @classmethod
    @transaction.atomic
    def deactivate_provider_checks(
        cls,
        provider_id: Any,
        *,
        check_type: str | None = None,
        environment: str | None = None,
    ) -> int:
        normalized_provider_id = cls._validate_provider_id(
            provider_id,
        )

        queryset = cls.model.objects.filter(
            provider_id=normalized_provider_id,
            is_active=True,
        )

        if check_type is not None:
            cls._validate_choice("check_type", check_type)
            queryset = queryset.filter(check_type=check_type)

        if environment is not None:
            cls._validate_choice("environment", environment)
            queryset = queryset.filter(environment=environment)

        return queryset.update(
            is_active=False,
            updated_at=timezone.now(),
        )

    @classmethod
    @transaction.atomic
    def deactivate_checks_before(
        cls,
        cutoff: datetime,
        *,
        provider_id: Any = None,
        active_only: bool = True,
    ) -> int:
        normalized_cutoff = cls.selector._normalize_datetime(cutoff)

        if normalized_cutoff is None:
            raise ValidationError({
                "cutoff": "A valid cutoff datetime is required.",
            })

        queryset = cls.model.objects.filter(
            checked_at__lt=normalized_cutoff,
        )

        if provider_id is not None:
            normalized_provider_id = cls._validate_provider_id(
                provider_id,
            )
            queryset = queryset.filter(
                provider_id=normalized_provider_id,
            )

        if active_only:
            queryset = queryset.filter(is_active=True)

        return queryset.update(
            is_active=False,
            updated_at=timezone.now(),
        )

    @classmethod
    @transaction.atomic
    def deactivate_superseded_checks(
        cls,
        provider_id: Any,
        *,
        check_type: str,
        environment: str,
        keep_latest: int = 1,
    ) -> int:
        normalized_provider_id = cls._validate_provider_id(
            provider_id,
        )
        cls._validate_choice("check_type", check_type)
        cls._validate_choice("environment", environment)

        if keep_latest < 0:
            raise ValidationError({
                "keep_latest": "The number of checks to keep cannot be negative.",
            })

        queryset = cls.model.objects.filter(
            provider_id=normalized_provider_id,
            check_type=check_type,
            environment=environment,
            is_active=True,
        ).order_by("-checked_at", "-created_at")

        retained_ids = list(
            queryset.values_list("pk", flat=True)[:keep_latest]
        )

        superseded = queryset.exclude(pk__in=retained_ids)

        return superseded.update(
            is_active=False,
            updated_at=timezone.now(),
        )

    @classmethod
    @transaction.atomic
    def update_metadata(
        cls,
        health_check_id: Any,
        updates: dict[str, Any],
        *,
        replace: bool = False,
    ) -> PaymentProviderHealthCheck:
        if not isinstance(updates, dict):
            raise ValidationError({
                "metadata": "Metadata updates must be a dictionary.",
            })

        health_check = cls._get_instance(
            health_check_id,
            lock=True,
        )

        if replace:
            health_check.metadata = updates.copy()
        else:
            metadata = cls._normalize_metadata(
                health_check.metadata,
            )
            metadata.update(updates)
            health_check.metadata = metadata

        health_check.save(update_fields=["metadata", "updated_at"])

        return health_check

    @classmethod
    @transaction.atomic
    def remove_metadata_key(
        cls,
        health_check_id: Any,
        key: str,
    ) -> PaymentProviderHealthCheck:
        if not isinstance(key, str) or not key:
            raise ValidationError({
                "key": "A non-empty metadata key is required.",
            })

        health_check = cls._get_instance(
            health_check_id,
            lock=True,
        )

        metadata = cls._normalize_metadata(health_check.metadata)
        metadata.pop(key, None)
        health_check.metadata = metadata
        health_check.save(update_fields=["metadata", "updated_at"])

        return health_check

    @classmethod
    def get_health_check(
        cls,
        health_check_id: Any,
    ) -> PaymentProviderHealthCheck | None:
        return cls.selector.get_by_id(health_check_id)

    @classmethod
    def get_health_check_or_raise(
        cls,
        health_check_id: Any,
    ) -> PaymentProviderHealthCheck:
        return cls.selector.get_by_id_or_raise(health_check_id)

    @classmethod
    def get_provider_health_checks(
        cls,
        provider_id: Any,
        *,
        include_inactive: bool = True,
    ):
        return cls.selector.get_for_provider(
            provider_id,
            include_inactive=include_inactive,
        )

    @classmethod
    def get_latest_provider_health_check(
        cls,
        provider_id: Any,
        *,
        check_type: str | None = None,
        environment: str | None = None,
        active_only: bool = False,
    ) -> PaymentProviderHealthCheck | None:
        return cls.selector.get_latest_for_provider(
            provider_id,
            check_type=check_type,
            environment=environment,
            active_only=active_only,
        )

    @classmethod
    def get_latest_provider_health_status(
        cls,
        provider_id: Any,
        *,
        check_type: str | None = None,
        environment: str | None = None,
    ) -> str | None:
        return cls.selector.get_latest_status_for_provider(
            provider_id,
            check_type=check_type,
            environment=environment,
        )

    @classmethod
    def get_provider_health_statistics(
        cls,
        provider_id: Any,
    ) -> dict[str, Any]:
        return cls.selector.get_provider_statistics(provider_id)

    @classmethod
    def get_health_statistics(
        cls,
        *,
        provider_ids: Iterable[Any] | None = None,
        environment: str | None = None,
        since: datetime | None = None,
        until: datetime | None = None,
    ) -> dict[str, Any]:
        return cls.selector.get_aggregate_statistics(
            provider_ids=provider_ids,
            environment=environment,
            since=since,
            until=until,
        )

    @classmethod
    def get_provider_health_summary(
        cls,
        provider_id: Any,
        *,
        environment: str | None = None,
        check_type: str | None = None,
    ) -> dict[str, Any]:
        normalized_provider_id = cls._normalize_uuid(provider_id)

        if normalized_provider_id is None:
            return {
                "provider_id": None,
                "latest_check": None,
                "latest_status": None,
                "has_recent_healthy_check": False,
                "statistics": cls.selector._empty_statistics(),
            }

        latest_check = cls.selector.get_latest_for_provider(
            normalized_provider_id,
            check_type=check_type,
            environment=environment,
        )

        statistics_queryset = cls.model.objects.filter(
            provider_id=normalized_provider_id,
        )

        if environment:
            statistics_queryset = statistics_queryset.filter(
                environment=environment,
            )

        if check_type:
            statistics_queryset = statistics_queryset.filter(
                check_type=check_type,
            )

        return {
            "provider_id": normalized_provider_id,
            "latest_check": latest_check,
            "latest_status": (
                latest_check.status if latest_check else None
            ),
            "has_recent_healthy_check": (
                cls.selector.provider_has_healthy_check(
                    normalized_provider_id,
                    environment=environment,
                    check_type=check_type,
                )
            ),
            "statistics": cls.selector._aggregate_statistics(
                statistics_queryset,
            ),
        }

    @classmethod
    def provider_is_healthy(
        cls,
        provider_id: Any,
        *,
        environment: str | None = None,
        check_type: str | None = None,
        within_minutes: int | None = None,
    ) -> bool:
        return cls.selector.provider_has_healthy_check(
            provider_id,
            environment=environment,
            check_type=check_type,
            within_minutes=within_minutes,
        )

    @classmethod
    def get_latest_checks(
        cls,
        *,
        limit: int = 10,
    ):
        return cls.selector.get_latest_checks(limit=limit)

    @classmethod
    def get_latest_checks_for_provider(
        cls,
        provider_id: Any,
        *,
        limit: int = 10,
    ):
        return cls.selector.get_latest_checks_for_provider(
            provider_id,
            limit=limit,
        )

    @classmethod
    def get_latest_check_per_provider(
        cls,
        *,
        provider_ids: Iterable[Any] | None = None,
        environment: str | None = None,
        check_type: str | None = None,
    ):
        return cls.selector.get_latest_check_per_provider(
            provider_ids=provider_ids,
            environment=environment,
            check_type=check_type,
        )

    @classmethod
    def get_healthy_checks(
        cls,
        *,
        provider_id: Any = None,
        environment: str | None = None,
        active_only: bool = True,
    ):
        return cls.selector.get_healthy_checks(
            provider_id=provider_id,
            environment=environment,
            active_only=active_only,
        )

    @classmethod
    def get_unhealthy_checks(
        cls,
        *,
        provider_id: Any = None,
        environment: str | None = None,
        active_only: bool = True,
    ):
        return cls.selector.get_unhealthy_checks(
            provider_id=provider_id,
            environment=environment,
            active_only=active_only,
        )

    @classmethod
    def get_degraded_checks(
        cls,
        *,
        provider_id: Any = None,
        environment: str | None = None,
        active_only: bool = True,
    ):
        return cls.selector.get_degraded_checks(
            provider_id=provider_id,
            environment=environment,
            active_only=active_only,
        )

    @classmethod
    def get_failed_checks(
        cls,
        *,
        provider_id: Any = None,
        environment: str | None = None,
    ):
        return cls.selector.get_failed_checks(
            provider_id=provider_id,
            environment=environment,
        )

    @classmethod
    def get_timeout_checks(
        cls,
        *,
        provider_id: Any = None,
        environment: str | None = None,
    ):
        return cls.selector.get_timeout_checks(
            provider_id=provider_id,
            environment=environment,
        )

    @classmethod
    def get_checks_by_status(
        cls,
        status: str,
        *,
        provider_id: Any = None,
        environment: str | None = None,
    ):
        return cls.selector.get_by_status(
            status,
            provider_id=provider_id,
            environment=environment,
        )

    @classmethod
    def get_checks_by_type(
        cls,
        check_type: str,
        *,
        provider_id: Any = None,
        environment: str | None = None,
    ):
        return cls.selector.get_by_check_type(
            check_type,
            provider_id=provider_id,
            environment=environment,
        )

    @classmethod
    def get_checks_by_environment(
        cls,
        environment: str,
        *,
        provider_id: Any = None,
    ):
        return cls.selector.get_by_environment(
            environment,
            provider_id=provider_id,
        )

    @classmethod
    def search_health_checks(
        cls,
        query: str,
        *,
        provider_id: Any = None,
        check_type: str | None = None,
        status: str | None = None,
        environment: str | None = None,
    ):
        return cls.selector.search(
            query,
            provider_id=provider_id,
            check_type=check_type,
            status=status,
            environment=environment,
        )

    @classmethod
    def filter_health_checks(cls, **filters: Any):
        return cls.selector.filter_checks(**filters)

    @classmethod
    def get_checks_checked_between(
        cls,
        start: datetime,
        end: datetime,
        *,
        provider_id: Any = None,
        check_type: str | None = None,
        environment: str | None = None,
    ):
        return cls.selector.get_checked_between(
            start,
            end,
            provider_id=provider_id,
            check_type=check_type,
            environment=environment,
        )

    @classmethod
    def get_recent_health_checks(
        cls,
        *,
        hours: int = 24,
        provider_id: Any = None,
        active_only: bool = False,
    ):
        return cls.selector.get_recent_checks(
            hours=hours,
            provider_id=provider_id,
            active_only=active_only,
        )

    @classmethod
    def get_stale_health_checks(
        cls,
        *,
        hours: int = 24,
        provider_id: Any = None,
        active_only: bool = True,
    ):
        return cls.selector.get_stale_checks(
            hours=hours,
            provider_id=provider_id,
            active_only=active_only,
        )

    @classmethod
    def get_slow_health_checks(
        cls,
        *,
        minimum_response_time_ms: int,
        provider_id: Any = None,
        environment: str | None = None,
    ):
        return cls.selector.get_slow_checks(
            minimum_response_time_ms=minimum_response_time_ms,
            provider_id=provider_id,
            environment=environment,
        )

    @classmethod
    def get_checks_exceeding_timeout(
        cls,
        *,
        provider_id: Any = None,
    ):
        return cls.selector.get_checks_exceeding_timeout(
            provider_id=provider_id,
        )

    @classmethod
    def get_health_check_count(
        cls,
        *,
        provider_id: Any = None,
        status: str | None = None,
        check_type: str | None = None,
        environment: str | None = None,
        active_only: bool | None = None,
    ) -> int:
        return cls.selector.get_check_count(
            provider_id=provider_id,
            status=status,
            check_type=check_type,
            environment=environment,
            active_only=active_only,
        )

    @classmethod
    def get_provider_health_check_count(
        cls,
        provider_id: Any,
    ) -> int:
        return cls.selector.get_provider_check_count(provider_id)

    @classmethod
    def get_provider_status_counts(
        cls,
        *,
        provider_id: Any = None,
        environment: str | None = None,
    ):
        if provider_id is not None:
            normalized_provider_id = cls._normalize_uuid(provider_id)

            if normalized_provider_id is None:
                return cls.model.objects.none().values(
                    "status",
                ).annotate(total=Count("id"))

            return cls.model.objects.filter(
                provider_id=normalized_provider_id,
            ).filter(
                **(
                    {"environment": environment}
                    if environment
                    else {}
                )
            ).values("status").annotate(
                total=Count("id"),
            ).order_by("status")

        return cls.selector.get_status_counts(
            environment=environment,
        )

    @classmethod
    def get_provider_check_type_counts(
        cls,
        *,
        provider_id: Any = None,
        environment: str | None = None,
    ):
        return cls.selector.get_check_type_counts(
            provider_id=provider_id,
            environment=environment,
        )

    @classmethod
    def get_provider_environment_counts(
        cls,
        *,
        provider_id: Any = None,
    ):
        return cls.selector.get_environment_counts(
            provider_id=provider_id,
        )

    @classmethod
    def get_provider_check_counts(
        cls,
        *,
        provider_ids: Iterable[Any] | None = None,
        status: str | None = None,
        check_type: str | None = None,
        environment: str | None = None,
    ):
        return cls.selector.get_provider_check_counts(
            provider_ids=provider_ids,
            status=status,
            check_type=check_type,
            environment=environment,
        )

    @classmethod
    def get_average_response_time(
        cls,
        *,
        provider_id: Any = None,
        check_type: str | None = None,
        environment: str | None = None,
        successful_only: bool = True,
    ) -> float | None:
        return cls.selector.get_average_response_time(
            provider_id=provider_id,
            check_type=check_type,
            environment=environment,
            successful_only=successful_only,
        )

    @classmethod
    def get_slowest_health_checks(
        cls,
        *,
        limit: int = 10,
        provider_id: Any = None,
        check_type: str | None = None,
        environment: str | None = None,
    ):
        return cls.selector.get_slowest_checks(
            limit=limit,
            provider_id=provider_id,
            check_type=check_type,
            environment=environment,
        )

    @classmethod
    def get_fastest_health_checks(
        cls,
        *,
        limit: int = 10,
        provider_id: Any = None,
        check_type: str | None = None,
        environment: str | None = None,
    ):
        return cls.selector.get_fastest_checks(
            limit=limit,
            provider_id=provider_id,
            check_type=check_type,
            environment=environment,
        )

    @classmethod
    def get_latest_successful_health_check(
        cls,
        provider_id: Any,
        *,
        environment: str | None = None,
        check_type: str | None = None,
    ) -> PaymentProviderHealthCheck | None:
        return cls.selector.get_latest_successful_check_for_provider(
            provider_id,
            environment=environment,
            check_type=check_type,
        )

    @classmethod
    def get_latest_failed_health_check(
        cls,
        provider_id: Any,
        *,
        environment: str | None = None,
        check_type: str | None = None,
    ) -> PaymentProviderHealthCheck | None:
        return cls.selector.get_latest_failed_check_for_provider(
            provider_id,
            environment=environment,
            check_type=check_type,
        )

    @classmethod
    def provider_has_health_checks(
        cls,
        provider_id: Any,
        *,
        status: str | None = None,
        check_type: str | None = None,
    ) -> bool:
        return cls.selector.has_checks(
            provider_id=provider_id,
            status=status,
            check_type=check_type,
        )

    @classmethod
    def get_health_check_metadata_value(
        cls,
        health_check_id: Any,
        key: str,
        default: Any = None,
    ) -> Any:
        return cls.selector.get_metadata_value(
            health_check_id,
            key,
            default,
        )

    @classmethod
    def get_checks_with_errors(
        cls,
        *,
        provider_id: Any = None,
    ):
        return cls.selector.get_with_errors(
            provider_id=provider_id,
        )

    @classmethod
    def get_checks_by_error_code(
        cls,
        error_code: str,
        *,
        provider_id: Any = None,
    ):
        return cls.selector.get_by_error_code(
            error_code,
            provider_id=provider_id,
        )

    @classmethod
    def get_checks_by_endpoint(
        cls,
        endpoint: str,
        *,
        provider_id: Any = None,
    ):
        return cls.selector.get_by_endpoint(
            endpoint,
            provider_id=provider_id,
        )

    @classmethod
    def get_checks_by_metadata(
        cls,
        key: str,
        value: Any,
        *,
        provider_id: Any = None,
    ):
        return cls.selector.get_by_metadata(
            key,
            value,
            provider_id=provider_id,
        )

    @classmethod
    def get_distinct_provider_ids(
        cls,
        *,
        status: str | None = None,
        check_type: str | None = None,
        environment: str | None = None,
        active_only: bool | None = None,
    ):
        return cls.selector.get_distinct_provider_ids(
            status=status,
            check_type=check_type,
            environment=environment,
            active_only=active_only,
        )