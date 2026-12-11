from datetime import datetime
from typing import Any, Iterable
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_monitoring.payment_provider_availability import (
    PaymentProviderAvailability,
)
from core.finance.payment_providers.selectors.provider_monitoring.payment_provider_availability_selector import (
    PaymentProviderAvailabilitySelector,
)


class PaymentProviderAvailabilityService:
    model = PaymentProviderAvailability
    selector = PaymentProviderAvailabilitySelector

    @classmethod
    def _normalize_id(cls, value: Any, field_name: str = "id") -> UUID:
        if isinstance(value, UUID):
            return value

        try:
            return UUID(str(value))
        except (TypeError, ValueError, AttributeError):
            raise ValidationError({field_name: "A valid UUID is required."})

    @classmethod
    def _get_persisted_record(
        cls,
        availability_id: Any,
        *,
        for_update: bool = False,
    ) -> PaymentProviderAvailability:
        normalized_id = cls._normalize_id(
            availability_id,
            "availability_id",
        )

        queryset = cls.selector.get_queryset()

        if for_update:
            queryset = queryset.select_for_update()

        record = queryset.filter(pk=normalized_id).first()

        if record is None:
            raise ValidationError(
                {"availability_id": "Availability record does not exist."}
            )

        return record

    @classmethod
    def _validate_status(cls, status: str) -> str:
        valid_statuses = {
            value for value, _label in cls.model.Status.choices
        }

        if status not in valid_statuses:
            raise ValidationError(
                {"status": f"Invalid availability status: {status}."}
            )

        return status

    @classmethod
    def _validate_environment(cls, environment: str) -> str:
        valid_environments = {
            value for value, _label in cls.model.Environment.choices
        }

        if environment not in valid_environments:
            raise ValidationError(
                {
                    "environment": (
                        f"Invalid availability environment: {environment}."
                    )
                }
            )

        return environment

    @classmethod
    def _validate_availability_type(
        cls,
        availability_type: str,
    ) -> str:
        valid_types = {
            value for value, _label in cls.model.AvailabilityType.choices
        }

        if availability_type not in valid_types:
            raise ValidationError(
                {
                    "availability_type": (
                        f"Invalid availability type: {availability_type}."
                    )
                }
            )

        return availability_type

    @classmethod
    def _validate_percentage(cls, percentage: Any) -> None:
        if percentage is None:
            return

        try:
            is_valid = 0 <= percentage <= 100
        except TypeError:
            is_valid = False

        if not is_valid:
            raise ValidationError(
                {
                    "availability_percentage": (
                        "Availability percentage must be between 0 and 100."
                    )
                }
            )

    @classmethod
    def _validate_duration(
        cls,
        value: int | None,
        field_name: str,
    ) -> None:
        if value is None:
            return

        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValidationError(
                {field_name: "Duration must be a non-negative integer."}
            )

    @classmethod
    def _validate_period(
        cls,
        *,
        started_at: datetime | None,
        ended_at: datetime | None,
    ) -> None:
        if started_at and ended_at and ended_at < started_at:
            raise ValidationError(
                {"ended_at": "End time cannot precede the start time."}
            )

    @classmethod
    def _validate_check_schedule(
        cls,
        *,
        checked_at: datetime | None,
        next_check_at: datetime | None,
    ) -> None:
        if (
            checked_at is not None
            and next_check_at is not None
            and next_check_at < checked_at
        ):
            raise ValidationError(
                {
                    "next_check_at": (
                        "Next check time cannot precede the current check time."
                    )
                }
            )

    @classmethod
    def _normalize_status_availability(
        cls,
        status: str,
        is_available: bool | None = None,
    ) -> bool:
        cls._validate_status(status)

        if status == cls.model.Status.AVAILABLE:
            if is_available is False:
                raise ValidationError(
                    {
                        "is_available": (
                            "An available provider must be marked as available."
                        )
                    }
                )
            return True

        if status in {
            cls.model.Status.UNAVAILABLE,
            cls.model.Status.MAINTENANCE,
        }:
            if is_available is True:
                raise ValidationError(
                    {
                        "is_available": (
                            "An unavailable or maintenance provider cannot "
                            "be marked as available."
                        )
                    }
                )
            return False

        return bool(is_available) if is_available is not None else False

    @classmethod
    def _save_record(
        cls,
        record: PaymentProviderAvailability,
    ) -> PaymentProviderAvailability:
        record.full_clean()
        record.save()
        return record

    @classmethod
    @transaction.atomic
    def create(
        cls,
        *,
        provider_id: Any,
        status: str = PaymentProviderAvailability.Status.UNKNOWN,
        environment: str = PaymentProviderAvailability.Environment.UNKNOWN,
        availability_type: str = (
            PaymentProviderAvailability.AvailabilityType.CURRENT
        ),
        name: str = "",
        description: str = "",
        availability_percentage: Any | None = None,
        uptime_duration_seconds: int | None = None,
        downtime_duration_seconds: int | None = None,
        started_at: datetime | None = None,
        ended_at: datetime | None = None,
        checked_at: datetime | None = None,
        next_check_at: datetime | None = None,
        is_available: bool | None = None,
        is_active: bool = True,
        source: str = "",
        metadata: dict | None = None,
    ) -> PaymentProviderAvailability:
        provider_id = cls._normalize_id(provider_id, "provider_id")
        status = cls._validate_status(status)
        environment = cls._validate_environment(environment)
        availability_type = cls._validate_availability_type(
            availability_type
        )

        cls._validate_percentage(availability_percentage)
        cls._validate_duration(
            uptime_duration_seconds,
            "uptime_duration_seconds",
        )
        cls._validate_duration(
            downtime_duration_seconds,
            "downtime_duration_seconds",
        )
        cls._validate_period(
            started_at=started_at,
            ended_at=ended_at,
        )

        checked_at = checked_at or timezone.now()
        cls._validate_check_schedule(
            checked_at=checked_at,
            next_check_at=next_check_at,
        )

        normalized_availability = cls._normalize_status_availability(
            status,
            is_available,
        )

        record = cls.model(
            provider_id=provider_id,
            status=status,
            environment=environment,
            availability_type=availability_type,
            name=name,
            description=description,
            availability_percentage=availability_percentage,
            uptime_duration_seconds=uptime_duration_seconds,
            downtime_duration_seconds=downtime_duration_seconds,
            started_at=started_at,
            ended_at=ended_at,
            checked_at=checked_at,
            next_check_at=next_check_at,
            is_available=normalized_availability,
            is_active=is_active,
            source=source,
            metadata={} if metadata is None else metadata,
        )

        return cls._save_record(record)

    @classmethod
    @transaction.atomic
    def update(
        cls,
        availability_id: Any,
        **updates: Any,
    ) -> PaymentProviderAvailability:
        record = cls._get_persisted_record(
            availability_id,
            for_update=True,
        )

        allowed_fields = {
            "provider_id",
            "status",
            "environment",
            "availability_type",
            "name",
            "description",
            "availability_percentage",
            "uptime_duration_seconds",
            "downtime_duration_seconds",
            "started_at",
            "ended_at",
            "checked_at",
            "next_check_at",
            "is_available",
            "is_active",
            "source",
            "metadata",
        }

        invalid_fields = set(updates) - allowed_fields

        if invalid_fields:
            raise ValidationError(
                {
                    field: "This field cannot be updated through this service."
                    for field in sorted(invalid_fields)
                }
            )

        if "provider_id" in updates:
            updates["provider_id"] = cls._normalize_id(
                updates["provider_id"],
                "provider_id",
            )

        if "status" in updates:
            updates["status"] = cls._validate_status(updates["status"])

        if "environment" in updates:
            updates["environment"] = cls._validate_environment(
                updates["environment"]
            )

        if "availability_type" in updates:
            updates["availability_type"] = (
                cls._validate_availability_type(
                    updates["availability_type"]
                )
            )

        if "availability_percentage" in updates:
            cls._validate_percentage(
                updates["availability_percentage"]
            )

        if "uptime_duration_seconds" in updates:
            cls._validate_duration(
                updates["uptime_duration_seconds"],
                "uptime_duration_seconds",
            )

        if "downtime_duration_seconds" in updates:
            cls._validate_duration(
                updates["downtime_duration_seconds"],
                "downtime_duration_seconds",
            )

        if "status" in updates:
            current_availability = updates.get(
                "is_available",
                record.is_available,
            )
            updates["is_available"] = cls._normalize_status_availability(
                updates["status"],
                current_availability,
            )
        elif "is_available" in updates:
            updates["is_available"] = bool(updates["is_available"])

        for field, value in updates.items():
            setattr(record, field, value)

        return cls._save_record(record)

    @classmethod
    @transaction.atomic
    def delete(cls, availability_id: Any) -> None:
        record = cls._get_persisted_record(
            availability_id,
            for_update=True,
        )
        record.delete()

    @classmethod
    @transaction.atomic
    def record_check(
        cls,
        *,
        provider_id: Any,
        status: str,
        environment: str = PaymentProviderAvailability.Environment.UNKNOWN,
        availability_type: str = (
            PaymentProviderAvailability.AvailabilityType.CURRENT
        ),
        checked_at: datetime | None = None,
        next_check_at: datetime | None = None,
        availability_percentage: Any | None = None,
        uptime_duration_seconds: int | None = None,
        downtime_duration_seconds: int | None = None,
        source: str = "",
        name: str = "",
        description: str = "",
        metadata: dict | None = None,
        is_active: bool = True,
        started_at: datetime | None = None,
        ended_at: datetime | None = None,
    ) -> PaymentProviderAvailability:
        return cls.create(
            provider_id=provider_id,
            status=status,
            environment=environment,
            availability_type=availability_type,
            checked_at=checked_at or timezone.now(),
            next_check_at=next_check_at,
            availability_percentage=availability_percentage,
            uptime_duration_seconds=uptime_duration_seconds,
            downtime_duration_seconds=downtime_duration_seconds,
            source=source,
            name=name,
            description=description,
            metadata=metadata,
            is_active=is_active,
            started_at=started_at,
            ended_at=ended_at,
        )

    @classmethod
    @transaction.atomic
    def update_status(
        cls,
        availability_id: Any,
        status: str,
        *,
        checked_at: datetime | None = None,
        next_check_at: datetime | None = None,
        source: str | None = None,
        description: str | None = None,
        metadata: dict | None = None,
    ) -> PaymentProviderAvailability:
        record = cls._get_persisted_record(
            availability_id,
            for_update=True,
        )

        status = cls._validate_status(status)
        record.status = status
        record.is_available = cls._normalize_status_availability(status)
        record.checked_at = checked_at or timezone.now()

        if next_check_at is not None:
            record.next_check_at = next_check_at

        if source is not None:
            record.source = source

        if description is not None:
            record.description = description

        if metadata is not None:
            record.metadata = metadata

        return cls._save_record(record)

    @classmethod
    @transaction.atomic
    def update_availability_metrics(
        cls,
        availability_id: Any,
        *,
        availability_percentage: Any | None = None,
        uptime_duration_seconds: int | None = None,
        downtime_duration_seconds: int | None = None,
    ) -> PaymentProviderAvailability:
        record = cls._get_persisted_record(
            availability_id,
            for_update=True,
        )

        if availability_percentage is not None:
            cls._validate_percentage(availability_percentage)
            record.availability_percentage = availability_percentage

        if uptime_duration_seconds is not None:
            cls._validate_duration(
                uptime_duration_seconds,
                "uptime_duration_seconds",
            )
            record.uptime_duration_seconds = uptime_duration_seconds

        if downtime_duration_seconds is not None:
            cls._validate_duration(
                downtime_duration_seconds,
                "downtime_duration_seconds",
            )
            record.downtime_duration_seconds = downtime_duration_seconds

        return cls._save_record(record)

    @classmethod
    @transaction.atomic
    def resolve(
        cls,
        availability_id: Any,
        *,
        ended_at: datetime | None = None,
        checked_at: datetime | None = None,
        status: str | None = None,
        availability_percentage: Any | None = None,
        uptime_duration_seconds: int | None = None,
        downtime_duration_seconds: int | None = None,
        description: str | None = None,
        metadata: dict | None = None,
    ) -> PaymentProviderAvailability:
        record = cls._get_persisted_record(
            availability_id,
            for_update=True,
        )

        resolution_time = ended_at or timezone.now()

        if record.started_at and resolution_time < record.started_at:
            raise ValidationError(
                {"ended_at": "End time cannot precede the start time."}
            )

        record.ended_at = resolution_time
        record.checked_at = checked_at or resolution_time
        record.is_active = False

        if status is not None:
            status = cls._validate_status(status)
            record.status = status
            record.is_available = cls._normalize_status_availability(
                status
            )

        if availability_percentage is not None:
            cls._validate_percentage(availability_percentage)
            record.availability_percentage = availability_percentage

        if uptime_duration_seconds is not None:
            cls._validate_duration(
                uptime_duration_seconds,
                "uptime_duration_seconds",
            )
            record.uptime_duration_seconds = uptime_duration_seconds

        if downtime_duration_seconds is not None:
            cls._validate_duration(
                downtime_duration_seconds,
                "downtime_duration_seconds",
            )
            record.downtime_duration_seconds = downtime_duration_seconds

        if description is not None:
            record.description = description

        if metadata is not None:
            record.metadata = metadata

        if record.availability_type == cls.model.AvailabilityType.CURRENT:
            record.availability_type = (
                cls.model.AvailabilityType.HISTORICAL
            )

        return cls._save_record(record)

    @classmethod
    @transaction.atomic
    def close_incident(
        cls,
        availability_id: Any,
        *,
        ended_at: datetime | None = None,
        description: str | None = None,
        metadata: dict | None = None,
    ) -> PaymentProviderAvailability:
        record = cls._get_persisted_record(
            availability_id,
            for_update=True,
        )

        if (
            record.availability_type
            != cls.model.AvailabilityType.INCIDENT
        ):
            raise ValidationError(
                {
                    "availability_type": (
                        "Only incident records can be closed through this method."
                    )
                }
            )

        return cls.resolve(
            record.pk,
            ended_at=ended_at,
            description=description,
            metadata=metadata,
        )

    @classmethod
    @transaction.atomic
    def schedule_next_check(
        cls,
        availability_id: Any,
        next_check_at: datetime,
    ) -> PaymentProviderAvailability:
        record = cls._get_persisted_record(
            availability_id,
            for_update=True,
        )

        if next_check_at < record.checked_at:
            raise ValidationError(
                {
                    "next_check_at": (
                        "Next check time cannot precede the current check time."
                    )
                }
            )

        record.next_check_at = next_check_at
        return cls._save_record(record)

    @classmethod
    @transaction.atomic
    def clear_next_check(
        cls,
        availability_id: Any,
    ) -> PaymentProviderAvailability:
        record = cls._get_persisted_record(
            availability_id,
            for_update=True,
        )
        record.next_check_at = None
        return cls._save_record(record)

    @classmethod
    @transaction.atomic
    def activate(
        cls,
        availability_id: Any,
    ) -> PaymentProviderAvailability:
        record = cls._get_persisted_record(
            availability_id,
            for_update=True,
        )

        if record.ended_at is not None:
            raise ValidationError(
                {
                    "is_active": (
                        "A resolved availability record cannot be activated."
                    )
                }
            )

        record.is_active = True
        return cls._save_record(record)

    @classmethod
    @transaction.atomic
    def deactivate(
        cls,
        availability_id: Any,
    ) -> PaymentProviderAvailability:
        record = cls._get_persisted_record(
            availability_id,
            for_update=True,
        )
        record.is_active = False
        return cls._save_record(record)

    @classmethod
    @transaction.atomic
    def deactivate_for_provider(
        cls,
        provider_id: Any,
        *,
        environment: str | None = None,
        availability_type: str | None = None,
    ) -> int:
        provider_id = cls._normalize_id(provider_id, "provider_id")
        queryset = cls.model.objects.select_for_update().filter(
            provider_id=provider_id,
            is_active=True,
        )

        if environment is not None:
            cls._validate_environment(environment)
            queryset = queryset.filter(environment=environment)

        if availability_type is not None:
            cls._validate_availability_type(availability_type)
            queryset = queryset.filter(
                availability_type=availability_type
            )

        return queryset.update(
            is_active=False,
            updated_at=timezone.now(),
        )

    @classmethod
    @transaction.atomic
    def bulk_deactivate(
        cls,
        availability_ids: Iterable[Any],
    ) -> int:
        normalized_ids = [
            cls._normalize_id(value, "availability_id")
            for value in availability_ids
        ]

        if not normalized_ids:
            return 0

        queryset = cls.model.objects.select_for_update().filter(
            pk__in=normalized_ids,
            is_active=True,
        )

        return queryset.update(
            is_active=False,
            updated_at=timezone.now(),
        )

    @classmethod
    @transaction.atomic
    def update_metadata(
        cls,
        availability_id: Any,
        metadata: dict,
        *,
        merge: bool = True,
    ) -> PaymentProviderAvailability:
        if not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": "Metadata must be a dictionary."}
            )

        record = cls._get_persisted_record(
            availability_id,
            for_update=True,
        )

        if merge:
            current_metadata = (
                record.metadata if isinstance(record.metadata, dict) else {}
            )
            record.metadata = {**current_metadata, **metadata}
        else:
            record.metadata = metadata

        return cls._save_record(record)

    @classmethod
    def get_by_id(
        cls,
        availability_id: Any,
    ) -> PaymentProviderAvailability | None:
        try:
            normalized_id = cls._normalize_id(
                availability_id,
                "availability_id",
            )
        except ValidationError:
            return None

        return cls.selector.get_by_id(normalized_id)

    @classmethod
    def get_by_id_or_raise(
        cls,
        availability_id: Any,
    ) -> PaymentProviderAvailability:
        return cls._get_persisted_record(availability_id)

    @classmethod
    def get_for_provider(
        cls,
        provider_id: Any,
    ):
        try:
            provider_id = cls._normalize_id(provider_id, "provider_id")
        except ValidationError:
            return cls.selector.get_queryset().none()

        return cls.selector.get_for_provider(provider_id)

    @classmethod
    def get_current_for_provider(
        cls,
        provider_id: Any,
        *,
        environment: str | None = None,
    ):
        try:
            provider_id = cls._normalize_id(provider_id, "provider_id")
        except ValidationError:
            return cls.selector.get_queryset().none()

        if environment is not None:
            cls._validate_environment(environment)

        return cls.selector.get_current_for_provider(
            provider_id,
            environment=environment,
        )

    @classmethod
    def get_latest_for_provider(
        cls,
        provider_id: Any,
        *,
        environment: str | None = None,
        availability_type: str | None = None,
    ) -> PaymentProviderAvailability | None:
        try:
            provider_id = cls._normalize_id(provider_id, "provider_id")
        except ValidationError:
            return None

        if environment is not None:
            cls._validate_environment(environment)

        if availability_type is not None:
            cls._validate_availability_type(availability_type)

        return cls.selector.get_latest_for_provider(
            provider_id,
            environment=environment,
            availability_type=availability_type,
        )

    @classmethod
    def get_due_for_check(
        cls,
        *,
        at: datetime | None = None,
        provider_id: Any | None = None,
        environment: str | None = None,
    ):
        if provider_id is not None:
            try:
                provider_id = cls._normalize_id(
                    provider_id,
                    "provider_id",
                )
            except ValidationError:
                return cls.selector.get_queryset().none()

        if environment is not None:
            cls._validate_environment(environment)

        return cls.selector.get_due_for_check(
            at=at or timezone.now(),
            provider_id=provider_id,
            environment=environment,
        )

    @classmethod
    def get_active_incidents(
        cls,
        *,
        provider_id: Any | None = None,
        environment: str | None = None,
    ):
        if provider_id is not None:
            try:
                provider_id = cls._normalize_id(
                    provider_id,
                    "provider_id",
                )
            except ValidationError:
                return cls.selector.get_queryset().none()

        if environment is not None:
            cls._validate_environment(environment)

        return cls.selector.get_active_incidents(
            provider_id=provider_id,
            environment=environment,
        )

    @classmethod
    def search(
        cls,
        term: str,
        *,
        provider_id: Any | None = None,
        environment: str | None = None,
        status: str | None = None,
    ):
        if provider_id is not None:
            try:
                provider_id = cls._normalize_id(
                    provider_id,
                    "provider_id",
                )
            except ValidationError:
                return cls.selector.get_queryset().none()

        if environment is not None:
            cls._validate_environment(environment)

        if status is not None:
            cls._validate_status(status)

        return cls.selector.search(
            term,
            provider_id=provider_id,
            environment=environment,
            status=status,
        )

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
    ):
        if provider_id is not None:
            provider_id = cls._normalize_id(provider_id, "provider_id")

        if provider_ids is not None:
            provider_ids = [
                cls._normalize_id(value, "provider_ids")
                for value in provider_ids
            ]

        if status is not None:
            cls._validate_status(status)

        if statuses is not None:
            statuses = [
                cls._validate_status(value)
                for value in statuses
            ]

        if environment is not None:
            cls._validate_environment(environment)

        if environments is not None:
            environments = [
                cls._validate_environment(value)
                for value in environments
            ]

        if availability_type is not None:
            cls._validate_availability_type(availability_type)

        if availability_types is not None:
            availability_types = [
                cls._validate_availability_type(value)
                for value in availability_types
            ]

        cls._validate_percentage(minimum_percentage)
        cls._validate_percentage(maximum_percentage)

        if (
            minimum_percentage is not None
            and maximum_percentage is not None
            and minimum_percentage > maximum_percentage
        ):
            raise ValidationError(
                {
                    "maximum_percentage": (
                        "Maximum percentage cannot be lower than minimum "
                        "percentage."
                    )
                }
            )

        if metadata is not None and not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": "Metadata must be a dictionary."}
            )

        return cls.selector.filter_availability(
            provider_id=provider_id,
            provider_ids=provider_ids,
            status=status,
            statuses=statuses,
            environment=environment,
            environments=environments,
            availability_type=availability_type,
            availability_types=availability_types,
            is_available=is_available,
            is_active=is_active,
            started_after=started_after,
            started_before=started_before,
            ended_after=ended_after,
            ended_before=ended_before,
            checked_after=checked_after,
            checked_before=checked_before,
            minimum_percentage=minimum_percentage,
            maximum_percentage=maximum_percentage,
            name=name,
            source=source,
            metadata=metadata,
        )

    @classmethod
    def get_availability_statistics(
        cls,
        *,
        provider_id: Any | None = None,
        environment: str | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> dict:
        if provider_id is not None:
            provider_id = cls._normalize_id(provider_id, "provider_id")

        if environment is not None:
            cls._validate_environment(environment)

        if start is not None and end is not None and end < start:
            raise ValidationError(
                {"end": "End time cannot precede start time."}
            )

        return cls.selector.get_availability_statistics(
            provider_id=provider_id,
            environment=environment,
            start=start,
            end=end,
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
        provider_id = cls._normalize_id(provider_id, "provider_id")

        if environment is not None:
            cls._validate_environment(environment)

        if start is not None and end is not None and end < start:
            raise ValidationError(
                {"end": "End time cannot precede start time."}
            )

        return cls.selector.get_provider_availability_statistics(
            provider_id,
            environment=environment,
            start=start,
            end=end,
        )

    @classmethod
    def provider_is_available(
        cls,
        provider_id: Any,
        *,
        environment: str | None = None,
    ) -> bool:
        provider_id = cls._normalize_id(provider_id, "provider_id")

        if environment is not None:
            cls._validate_environment(environment)

        return cls.selector.provider_is_available(
            provider_id,
            environment=environment,
        )

    @classmethod
    def provider_has_current_availability(
        cls,
        provider_id: Any,
        *,
        environment: str | None = None,
    ) -> bool:
        provider_id = cls._normalize_id(provider_id, "provider_id")

        if environment is not None:
            cls._validate_environment(environment)

        return cls.selector.provider_has_current_availability(
            provider_id,
            environment=environment,
        )

    @classmethod
    def provider_has_active_incidents(
        cls,
        provider_id: Any,
        *,
        environment: str | None = None,
    ) -> bool:
        provider_id = cls._normalize_id(provider_id, "provider_id")

        if environment is not None:
            cls._validate_environment(environment)

        return cls.selector.provider_has_active_incidents(
            provider_id,
            environment=environment,
        )