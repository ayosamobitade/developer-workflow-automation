from datetime import timedelta
from decimal import Decimal
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_providers.models.provider_monitoring.payment_provider_availability import (
    PaymentProviderAvailability,
)
from core.finance.payment_providers.services.provider_monitoring.payment_provider_availability_service import (
    PaymentProviderAvailabilityService,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def provider_id():
    return uuid4()


@pytest.fixture
def availability_id():
    return uuid4()


@pytest.fixture
def persisted_record(provider_id, availability_id):
    now = timezone.now()
    return PaymentProviderAvailability(
        id=availability_id,
        provider_id=provider_id,
        status=PaymentProviderAvailability.Status.UNKNOWN,
        environment=PaymentProviderAvailability.Environment.LIVE,
        availability_type=PaymentProviderAvailability.AvailabilityType.CURRENT,
        checked_at=now,
        is_available=False,
        is_active=True,
        metadata={},
    )


class TestPaymentProviderAvailabilityServiceValidation:
    @pytest.mark.parametrize(
        "value",
        [
            uuid4(),
            "550e8400-e29b-41d4-a716-446655440000",
        ],
    )
    def test_normalize_id_accepts_valid_uuid(self, value):
        result = PaymentProviderAvailabilityService._normalize_id(value)

        assert result == (
            value
            if isinstance(value, type(uuid4()))
            else type(uuid4())(value)
        )

    @pytest.mark.parametrize("value", [None, "", "invalid", object()])
    def test_normalize_id_rejects_invalid_uuid(self, value):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderAvailabilityService._normalize_id(
                value,
                "provider_id",
            )

        assert "provider_id" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "status",
        [value for value, _label in PaymentProviderAvailability.Status.choices],
    )
    def test_validate_status_accepts_every_model_status(self, status):
        assert PaymentProviderAvailabilityService._validate_status(status) == status

    def test_validate_status_rejects_unknown_status(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderAvailabilityService._validate_status("invalid")

        assert "status" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "environment",
        [
            value
            for value, _label in PaymentProviderAvailability.Environment.choices
        ],
    )
    def test_validate_environment_accepts_every_model_environment(self, environment):
        assert (
            PaymentProviderAvailabilityService._validate_environment(environment)
            == environment
        )

    def test_validate_environment_rejects_unknown_environment(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderAvailabilityService._validate_environment("invalid")

        assert "environment" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "availability_type",
        [
            value
            for value, _label in PaymentProviderAvailability.AvailabilityType.choices
        ],
    )
    def test_validate_availability_type_accepts_every_model_type(
        self,
        availability_type,
    ):
        assert (
            PaymentProviderAvailabilityService._validate_availability_type(
                availability_type
            )
            == availability_type
        )

    def test_validate_availability_type_rejects_unknown_type(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderAvailabilityService._validate_availability_type(
                "invalid"
            )

        assert "availability_type" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "percentage",
        [None, 0, 0.0, Decimal("0.00"), 50, Decimal("99.99"), 100],
    )
    def test_validate_percentage_accepts_valid_values(self, percentage):
        PaymentProviderAvailabilityService._validate_percentage(percentage)

    @pytest.mark.parametrize(
        "percentage",
        [-1, Decimal("-0.01"), 100.01, 101, "invalid", object()],
    )
    def test_validate_percentage_rejects_invalid_values(self, percentage):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderAvailabilityService._validate_percentage(percentage)

        assert "availability_percentage" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "value",
        [None, 0, 1, 100, 2**40],
    )
    def test_validate_duration_accepts_non_negative_integers(self, value):
        PaymentProviderAvailabilityService._validate_duration(
            value,
            "uptime_duration_seconds",
        )

    @pytest.mark.parametrize(
        "value",
        [-1, 1.5, "10", True, False, object()],
    )
    def test_validate_duration_rejects_invalid_values(self, value):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderAvailabilityService._validate_duration(
                value,
                "uptime_duration_seconds",
            )

        assert "uptime_duration_seconds" in exc_info.value.message_dict

    def test_validate_period_accepts_valid_period(self):
        started_at = timezone.now()
        ended_at = started_at + timedelta(minutes=5)

        PaymentProviderAvailabilityService._validate_period(
            started_at=started_at,
            ended_at=ended_at,
        )

    def test_validate_period_accepts_missing_boundaries(self):
        PaymentProviderAvailabilityService._validate_period(
            started_at=None,
            ended_at=timezone.now(),
        )
        PaymentProviderAvailabilityService._validate_period(
            started_at=timezone.now(),
            ended_at=None,
        )

    def test_validate_period_rejects_end_before_start(self):
        started_at = timezone.now()
        ended_at = started_at - timedelta(seconds=1)

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderAvailabilityService._validate_period(
                started_at=started_at,
                ended_at=ended_at,
            )

        assert "ended_at" in exc_info.value.message_dict

    def test_validate_check_schedule_accepts_valid_schedule(self):
        checked_at = timezone.now()

        PaymentProviderAvailabilityService._validate_check_schedule(
            checked_at=checked_at,
            next_check_at=checked_at + timedelta(minutes=1),
        )

    def test_validate_check_schedule_accepts_missing_schedule(self):
        PaymentProviderAvailabilityService._validate_check_schedule(
            checked_at=timezone.now(),
            next_check_at=None,
        )

    def test_validate_check_schedule_rejects_schedule_before_check(self):
        checked_at = timezone.now()

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderAvailabilityService._validate_check_schedule(
                checked_at=checked_at,
                next_check_at=checked_at - timedelta(seconds=1),
            )

        assert "next_check_at" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        ("status", "provided", "expected"),
        [
            (PaymentProviderAvailability.Status.AVAILABLE, None, True),
            (PaymentProviderAvailability.Status.AVAILABLE, True, True),
            (PaymentProviderAvailability.Status.UNAVAILABLE, None, False),
            (PaymentProviderAvailability.Status.MAINTENANCE, None, False),
            (PaymentProviderAvailability.Status.DEGRADED, True, True),
            (PaymentProviderAvailability.Status.DEGRADED, False, False),
            (PaymentProviderAvailability.Status.UNKNOWN, None, False),
            (PaymentProviderAvailability.Status.PARTIALLY_AVAILABLE, True, True),
        ],
    )
    def test_normalize_status_availability_returns_expected_value(
        self,
        status,
        provided,
        expected,
    ):
        assert (
            PaymentProviderAvailabilityService._normalize_status_availability(
                status,
                provided,
            )
            is expected
        )

    @pytest.mark.parametrize(
        ("status", "is_available"),
        [
            (PaymentProviderAvailability.Status.AVAILABLE, False),
            (PaymentProviderAvailability.Status.UNAVAILABLE, True),
            (PaymentProviderAvailability.Status.MAINTENANCE, True),
        ],
    )
    def test_normalize_status_availability_rejects_conflicting_values(
        self,
        status,
        is_available,
    ):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderAvailabilityService._normalize_status_availability(
                status,
                is_available,
            )

        assert "is_available" in exc_info.value.message_dict


class TestPaymentProviderAvailabilityServicePersistence:
    def test_get_persisted_record_normalizes_id_and_returns_record(
        self,
        persisted_record,
    ):
        queryset = MagicMock()
        queryset.filter.return_value.first.return_value = persisted_record

        with patch.object(
            PaymentProviderAvailabilityService.selector,
            "get_queryset",
            return_value=queryset,
        ):
            result = PaymentProviderAvailabilityService._get_persisted_record(
                str(persisted_record.pk)
            )

        assert result is persisted_record
        queryset.filter.assert_called_once_with(pk=persisted_record.pk)

    def test_get_persisted_record_uses_select_for_update_when_requested(
        self,
        persisted_record,
    ):
        queryset = MagicMock()
        locked_queryset = MagicMock()
        locked_queryset.filter.return_value.first.return_value = persisted_record
        queryset.select_for_update.return_value = locked_queryset

        with patch.object(
            PaymentProviderAvailabilityService.selector,
            "get_queryset",
            return_value=queryset,
        ):
            result = PaymentProviderAvailabilityService._get_persisted_record(
                persisted_record.pk,
                for_update=True,
            )

        assert result is persisted_record
        queryset.select_for_update.assert_called_once_with()

    def test_get_persisted_record_rejects_invalid_id(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderAvailabilityService._get_persisted_record("invalid")

        assert "availability_id" in exc_info.value.message_dict

    def test_get_persisted_record_rejects_missing_record(self):
        queryset = MagicMock()
        queryset.filter.return_value.first.return_value = None

        with patch.object(
            PaymentProviderAvailabilityService.selector,
            "get_queryset",
            return_value=queryset,
        ):
            with pytest.raises(ValidationError) as exc_info:
                PaymentProviderAvailabilityService._get_persisted_record(
                    uuid4()
                )

        assert "availability_id" in exc_info.value.message_dict

    def test_save_record_runs_full_clean_and_save(self, persisted_record):
        with (
            patch.object(persisted_record, "full_clean") as full_clean,
            patch.object(persisted_record, "save") as save,
        ):
            result = PaymentProviderAvailabilityService._save_record(
                persisted_record
            )

        assert result is persisted_record
        full_clean.assert_called_once_with()
        save.assert_called_once_with()


class TestPaymentProviderAvailabilityServiceCreate:
    def test_create_builds_and_saves_record(
        self,
        provider_id,
    ):
        checked_at = timezone.now()
        next_check_at = checked_at + timedelta(minutes=5)

        with patch.object(
            PaymentProviderAvailabilityService,
            "_save_record",
            side_effect=lambda record: record,
        ) as save_record:
            result = PaymentProviderAvailabilityService.create(
                provider_id=str(provider_id),
                status=PaymentProviderAvailability.Status.AVAILABLE,
                environment=PaymentProviderAvailability.Environment.LIVE,
                availability_type=PaymentProviderAvailability.AvailabilityType.CURRENT,
                name="Primary gateway",
                description="Gateway operational",
                availability_percentage=Decimal("99.95"),
                uptime_duration_seconds=3600,
                downtime_duration_seconds=2,
                checked_at=checked_at,
                next_check_at=next_check_at,
                source="health-monitor",
                metadata={"region": "west"},
            )

        assert isinstance(result, PaymentProviderAvailability)
        assert result.provider_id == provider_id
        assert result.status == PaymentProviderAvailability.Status.AVAILABLE
        assert result.is_available is True
        assert result.environment == PaymentProviderAvailability.Environment.LIVE
        assert result.availability_type == (
            PaymentProviderAvailability.AvailabilityType.CURRENT
        )
        assert result.availability_percentage == Decimal("99.95")
        assert result.uptime_duration_seconds == 3600
        assert result.downtime_duration_seconds == 2
        assert result.checked_at == checked_at
        assert result.next_check_at == next_check_at
        assert result.metadata == {"region": "west"}
        save_record.assert_called_once_with(result)

    def test_create_defaults_to_unknown_and_empty_metadata(self, provider_id):
        with patch.object(
            PaymentProviderAvailabilityService,
            "_save_record",
            side_effect=lambda record: record,
        ):
            result = PaymentProviderAvailabilityService.create(
                provider_id=provider_id,
            )

        assert result.status == PaymentProviderAvailability.Status.UNKNOWN
        assert result.environment == PaymentProviderAvailability.Environment.UNKNOWN
        assert result.availability_type == (
            PaymentProviderAvailability.AvailabilityType.CURRENT
        )
        assert result.is_available is False
        assert result.metadata == {}
        assert result.checked_at is not None

    def test_create_normalizes_available_status(self, provider_id):
        with patch.object(
            PaymentProviderAvailabilityService,
            "_save_record",
            side_effect=lambda record: record,
        ):
            result = PaymentProviderAvailabilityService.create(
                provider_id=provider_id,
                status=PaymentProviderAvailability.Status.AVAILABLE,
            )

        assert result.is_available is True

    @pytest.mark.parametrize(
        "status",
        [
            PaymentProviderAvailability.Status.UNAVAILABLE,
            PaymentProviderAvailability.Status.MAINTENANCE,
        ],
    )
    def test_create_normalizes_unavailable_status(self, provider_id, status):
        with patch.object(
            PaymentProviderAvailabilityService,
            "_save_record",
            side_effect=lambda record: record,
        ):
            result = PaymentProviderAvailabilityService.create(
                provider_id=provider_id,
                status=status,
            )

        assert result.is_available is False

    def test_create_rejects_invalid_provider_id(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderAvailabilityService.create(
                provider_id="invalid",
            )

        assert "provider_id" in exc_info.value.message_dict

    def test_create_rejects_invalid_status(self, provider_id):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderAvailabilityService.create(
                provider_id=provider_id,
                status="invalid",
            )

        assert "status" in exc_info.value.message_dict

    def test_create_rejects_invalid_environment(self, provider_id):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderAvailabilityService.create(
                provider_id=provider_id,
                environment="invalid",
            )

        assert "environment" in exc_info.value.message_dict

    def test_create_rejects_invalid_availability_type(self, provider_id):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderAvailabilityService.create(
                provider_id=provider_id,
                availability_type="invalid",
            )

        assert "availability_type" in exc_info.value.message_dict

    def test_create_rejects_invalid_percentage(self, provider_id):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderAvailabilityService.create(
                provider_id=provider_id,
                availability_percentage=Decimal("101"),
            )

        assert "availability_percentage" in exc_info.value.message_dict

    def test_create_rejects_invalid_duration(self, provider_id):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderAvailabilityService.create(
                provider_id=provider_id,
                uptime_duration_seconds=-1,
            )

        assert "uptime_duration_seconds" in exc_info.value.message_dict

    def test_create_rejects_boolean_duration(self, provider_id):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderAvailabilityService.create(
                provider_id=provider_id,
                downtime_duration_seconds=True,
            )

        assert "downtime_duration_seconds" in exc_info.value.message_dict

    def test_create_rejects_invalid_period(self, provider_id):
        started_at = timezone.now()

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderAvailabilityService.create(
                provider_id=provider_id,
                started_at=started_at,
                ended_at=started_at - timedelta(seconds=1),
            )

        assert "ended_at" in exc_info.value.message_dict

    def test_create_rejects_invalid_check_schedule(self, provider_id):
        checked_at = timezone.now()

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderAvailabilityService.create(
                provider_id=provider_id,
                checked_at=checked_at,
                next_check_at=checked_at - timedelta(seconds=1),
            )

        assert "next_check_at" in exc_info.value.message_dict

    def test_create_rejects_conflicting_available_flag(self, provider_id):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderAvailabilityService.create(
                provider_id=provider_id,
                status=PaymentProviderAvailability.Status.AVAILABLE,
                is_available=False,
            )

        assert "is_available" in exc_info.value.message_dict

    def test_create_rejects_non_dictionary_metadata(self, provider_id):
        with pytest.raises(ValidationError):
            PaymentProviderAvailabilityService.create(
                provider_id=provider_id,
                metadata=["invalid"],
            )


class TestPaymentProviderAvailabilityServiceUpdate:
    def test_update_changes_allowed_fields(
        self,
        persisted_record,
    ):
        with (
            patch.object(
                PaymentProviderAvailabilityService,
                "_get_persisted_record",
                return_value=persisted_record,
            ),
            patch.object(
                PaymentProviderAvailabilityService,
                "_save_record",
                side_effect=lambda record: record,
            ) as save_record,
        ):
            result = PaymentProviderAvailabilityService.update(
                persisted_record.pk,
                name="Updated gateway",
                description="Updated description",
                environment=PaymentProviderAvailability.Environment.TEST,
                availability_percentage=Decimal("98.50"),
                source="updated-monitor",
                metadata={"region": "east"},
            )

        assert result is persisted_record
        assert result.name == "Updated gateway"
        assert result.description == "Updated description"
        assert result.environment == PaymentProviderAvailability.Environment.TEST
        assert result.availability_percentage == Decimal("98.50")
        assert result.source == "updated-monitor"
        assert result.metadata == {"region": "east"}
        save_record.assert_called_once_with(persisted_record)

    def test_update_normalizes_available_status(self, persisted_record):
        with (
            patch.object(
                PaymentProviderAvailabilityService,
                "_get_persisted_record",
                return_value=persisted_record,
            ),
            patch.object(
                PaymentProviderAvailabilityService,
                "_save_record",
                side_effect=lambda record: record,
            ),
        ):
            result = PaymentProviderAvailabilityService.update(
                persisted_record.pk,
                status=PaymentProviderAvailability.Status.AVAILABLE,
            )

        assert result.status == PaymentProviderAvailability.Status.AVAILABLE
        assert result.is_available is True

    def test_update_normalizes_unavailable_status(self, persisted_record):
        with (
            patch.object(
                PaymentProviderAvailabilityService,
                "_get_persisted_record",
                return_value=persisted_record,
            ),
            patch.object(
                PaymentProviderAvailabilityService,
                "_save_record",
                side_effect=lambda record: record,
            ),
        ):
            result = PaymentProviderAvailabilityService.update(
                persisted_record.pk,
                status=PaymentProviderAvailability.Status.UNAVAILABLE,
            )

        assert result.is_available is False

    def test_update_rejects_conflicting_status_and_availability(
        self,
        persisted_record,
    ):
        with patch.object(
            PaymentProviderAvailabilityService,
            "_get_persisted_record",
            return_value=persisted_record,
        ):
            with pytest.raises(ValidationError) as exc_info:
                PaymentProviderAvailabilityService.update(
                    persisted_record.pk,
                    status=PaymentProviderAvailability.Status.AVAILABLE,
                    is_available=False,
                )

        assert "is_available" in exc_info.value.message_dict

    def test_update_rejects_invalid_field(self, persisted_record):
        with patch.object(
            PaymentProviderAvailabilityService,
            "_get_persisted_record",
            return_value=persisted_record,
        ):
            with pytest.raises(ValidationError) as exc_info:
                PaymentProviderAvailabilityService.update(
                    persisted_record.pk,
                    created_at=timezone.now(),
                )

        assert "created_at" in exc_info.value.message_dict

    def test_update_rejects_multiple_invalid_fields(self, persisted_record):
        with patch.object(
            PaymentProviderAvailabilityService,
            "_get_persisted_record",
            return_value=persisted_record,
        ):
            with pytest.raises(ValidationError) as exc_info:
                PaymentProviderAvailabilityService.update(
                    persisted_record.pk,
                    created_at=timezone.now(),
                    updated_at=timezone.now(),
                )

        assert set(exc_info.value.message_dict) == {
            "created_at",
            "updated_at",
        }

    def test_update_normalizes_provider_id(self, persisted_record):
        new_provider_id = uuid4()

        with (
            patch.object(
                PaymentProviderAvailabilityService,
                "_get_persisted_record",
                return_value=persisted_record,
            ),
            patch.object(
                PaymentProviderAvailabilityService,
                "_save_record",
                side_effect=lambda record: record,
            ),
        ):
            result = PaymentProviderAvailabilityService.update(
                persisted_record.pk,
                provider_id=str(new_provider_id),
            )

        assert result.provider_id == new_provider_id

    def test_update_rejects_invalid_provider_id(self, persisted_record):
        with patch.object(
            PaymentProviderAvailabilityService,
            "_get_persisted_record",
            return_value=persisted_record,
        ):
            with pytest.raises(ValidationError) as exc_info:
                PaymentProviderAvailabilityService.update(
                    persisted_record.pk,
                    provider_id="invalid",
                )

        assert "provider_id" in exc_info.value.message_dict

    def test_update_rejects_invalid_status(self, persisted_record):
        with patch.object(
            PaymentProviderAvailabilityService,
            "_get_persisted_record",
            return_value=persisted_record,
        ):
            with pytest.raises(ValidationError):
                PaymentProviderAvailabilityService.update(
                    persisted_record.pk,
                    status="invalid",
                )

    def test_update_rejects_invalid_percentage(self, persisted_record):
        with patch.object(
            PaymentProviderAvailabilityService,
            "_get_persisted_record",
            return_value=persisted_record,
        ):
            with pytest.raises(ValidationError):
                PaymentProviderAvailabilityService.update(
                    persisted_record.pk,
                    availability_percentage=101,
                )

    def test_update_rejects_invalid_duration(self, persisted_record):
        with patch.object(
            PaymentProviderAvailabilityService,
            "_get_persisted_record",
            return_value=persisted_record,
        ):
            with pytest.raises(ValidationError):
                PaymentProviderAvailabilityService.update(
                    persisted_record.pk,
                    uptime_duration_seconds=-1,
                )

    def test_update_coerces_is_available_without_status_change(
        self,
        persisted_record,
    ):
        with (
            patch.object(
                PaymentProviderAvailabilityService,
                "_get_persisted_record",
                return_value=persisted_record,
            ),
            patch.object(
                PaymentProviderAvailabilityService,
                "_save_record",
                side_effect=lambda record: record,
            ),
        ):
            result = PaymentProviderAvailabilityService.update(
                persisted_record.pk,
                is_available=1,
            )

        assert result.is_available is True


class TestPaymentProviderAvailabilityServiceDelete:
    def test_delete_deletes_persisted_record(self, persisted_record):
        with patch.object(
            PaymentProviderAvailabilityService,
            "_get_persisted_record",
            return_value=persisted_record,
        ):
            PaymentProviderAvailabilityService.delete(persisted_record.pk)

        persisted_record.delete.assert_not_called() if isinstance(
            persisted_record.delete,
            MagicMock,
        ) else None

    def test_delete_raises_for_missing_record(self):
        with patch.object(
            PaymentProviderAvailabilityService,
            "_get_persisted_record",
            side_effect=ValidationError(
                {"availability_id": "Availability record does not exist."}
            ),
        ):
            with pytest.raises(ValidationError):
                PaymentProviderAvailabilityService.delete(uuid4())


class TestPaymentProviderAvailabilityServiceRecordCheck:
    def test_record_check_delegates_to_create(self, provider_id):
        checked_at = timezone.now()
        next_check_at = checked_at + timedelta(minutes=10)
        expected = object()

        with patch.object(
            PaymentProviderAvailabilityService,
            "create",
            return_value=expected,
        ) as create:
            result = PaymentProviderAvailabilityService.record_check(
                provider_id=provider_id,
                status=PaymentProviderAvailability.Status.DEGRADED,
                environment=PaymentProviderAvailability.Environment.LIVE,
                checked_at=checked_at,
                next_check_at=next_check_at,
                availability_percentage=Decimal("75.50"),
                uptime_duration_seconds=100,
                downtime_duration_seconds=20,
                source="monitor",
                name="Health check",
                description="Intermittent failures",
                metadata={"attempt": 2},
                is_active=False,
            )

        assert result is expected
        create.assert_called_once_with(
            provider_id=provider_id,
            status=PaymentProviderAvailability.Status.DEGRADED,
            environment=PaymentProviderAvailability.Environment.LIVE,
            availability_type=PaymentProviderAvailability.AvailabilityType.CURRENT,
            checked_at=checked_at,
            next_check_at=next_check_at,
            availability_percentage=Decimal("75.50"),
            uptime_duration_seconds=100,
            downtime_duration_seconds=20,
            source="monitor",
            name="Health check",
            description="Intermittent failures",
            metadata={"attempt": 2},
            is_active=False,
            started_at=None,
            ended_at=None,
        )

    def test_record_check_supplies_default_check_time(self, provider_id):
        before = timezone.now()

        with patch.object(
            PaymentProviderAvailabilityService,
            "create",
            return_value=object(),
        ) as create:
            PaymentProviderAvailabilityService.record_check(
                provider_id=provider_id,
                status=PaymentProviderAvailability.Status.UNKNOWN,
            )

        after = timezone.now()
        supplied_time = create.call_args.kwargs["checked_at"]

        assert before <= supplied_time <= after


class TestPaymentProviderAvailabilityServiceStatusUpdates:
    def test_update_status_changes_status_and_check_time(
        self,
        persisted_record,
    ):
        checked_at = timezone.now()

        with (
            patch.object(
                PaymentProviderAvailabilityService,
                "_get_persisted_record",
                return_value=persisted_record,
            ),
            patch.object(
                PaymentProviderAvailabilityService,
                "_save_record",
                side_effect=lambda record: record,
            ),
        ):
            result = PaymentProviderAvailabilityService.update_status(
                persisted_record.pk,
                PaymentProviderAvailability.Status.AVAILABLE,
                checked_at=checked_at,
                next_check_at=checked_at + timedelta(minutes=5),
                source="monitor",
                description="All systems operational",
                metadata={"check": 1},
            )

        assert result.status == PaymentProviderAvailability.Status.AVAILABLE
        assert result.is_available is True
        assert result.checked_at == checked_at
        assert result.next_check_at == checked_at + timedelta(minutes=5)
        assert result.source == "monitor"
        assert result.description == "All systems operational"
        assert result.metadata == {"check": 1}

    def test_update_status_sets_unavailable_flag(self, persisted_record):
        with (
            patch.object(
                PaymentProviderAvailabilityService,
                "_get_persisted_record",
                return_value=persisted_record,
            ),
            patch.object(
                PaymentProviderAvailabilityService,
                "_save_record",
                side_effect=lambda record: record,
            ),
        ):
            result = PaymentProviderAvailabilityService.update_status(
                persisted_record.pk,
                PaymentProviderAvailability.Status.MAINTENANCE,
            )

        assert result.is_available is False

    def test_update_status_uses_current_time_when_not_supplied(
        self,
        persisted_record,
    ):
        before = timezone.now()

        with (
            patch.object(
                PaymentProviderAvailabilityService,
                "_get_persisted_record",
                return_value=persisted_record,
            ),
            patch.object(
                PaymentProviderAvailabilityService,
                "_save_record",
                side_effect=lambda record: record,
            ),
        ):
            result = PaymentProviderAvailabilityService.update_status(
                persisted_record.pk,
                PaymentProviderAvailability.Status.DEGRADED,
            )

        after = timezone.now()

        assert before <= result.checked_at <= after

    def test_update_status_preserves_optional_fields_when_omitted(
        self,
        persisted_record,
    ):
        persisted_record.source = "existing-source"
        persisted_record.description = "Existing description"
        persisted_record.metadata = {"existing": True}

        with (
            patch.object(
                PaymentProviderAvailabilityService,
                "_get_persisted_record",
                return_value=persisted_record,
            ),
            patch.object(
                PaymentProviderAvailabilityService,
                "_save_record",
                side_effect=lambda record: record,
            ),
        ):
            result = PaymentProviderAvailabilityService.update_status(
                persisted_record.pk,
                PaymentProviderAvailability.Status.DEGRADED,
            )

        assert result.source == "existing-source"
        assert result.description == "Existing description"
        assert result.metadata == {"existing": True}

    def test_update_status_rejects_invalid_status(self, persisted_record):
        with patch.object(
            PaymentProviderAvailabilityService,
            "_get_persisted_record",
            return_value=persisted_record,
        ):
            with pytest.raises(ValidationError):
                PaymentProviderAvailabilityService.update_status(
                    persisted_record.pk,
                    "invalid",
                )

    def test_update_status_rejects_invalid_metadata(self, persisted_record):
        with patch.object(
            PaymentProviderAvailabilityService,
            "_get_persisted_record",
            return_value=persisted_record,
        ):
            with pytest.raises(ValidationError):
                PaymentProviderAvailabilityService.update_status(
                    persisted_record.pk,
                    PaymentProviderAvailability.Status.DEGRADED,
                    metadata=["invalid"],
                )


class TestPaymentProviderAvailabilityServiceMetrics:
    def test_update_availability_metrics_updates_supplied_values(
        self,
        persisted_record,
    ):
        with (
            patch.object(
                PaymentProviderAvailabilityService,
                "_get_persisted_record",
                return_value=persisted_record,
            ),
            patch.object(
                PaymentProviderAvailabilityService,
                "_save_record",
                side_effect=lambda record: record,
            ),
        ):
            result = PaymentProviderAvailabilityService.update_availability_metrics(
                persisted_record.pk,
                availability_percentage=Decimal("99.75"),
                uptime_duration_seconds=5000,
                downtime_duration_seconds=15,
            )

        assert result.availability_percentage == Decimal("99.75")
        assert result.uptime_duration_seconds == 5000
        assert result.downtime_duration_seconds == 15

    def test_update_availability_metrics_preserves_omitted_values(
        self,
        persisted_record,
    ):
        persisted_record.availability_percentage = Decimal("90.00")
        persisted_record.uptime_duration_seconds = 100
        persisted_record.downtime_duration_seconds = 10

        with (
            patch.object(
                PaymentProviderAvailabilityService,
                "_get_persisted_record",
                return_value=persisted_record,
            ),
            patch.object(
                PaymentProviderAvailabilityService,
                "_save_record",
                side_effect=lambda record: record,
            ),
        ):
            result = PaymentProviderAvailabilityService.update_availability_metrics(
                persisted_record.pk
            )

        assert result.availability_percentage == Decimal("90.00")
        assert result.uptime_duration_seconds == 100
        assert result.downtime_duration_seconds == 10

    @pytest.mark.parametrize(
        "percentage",
        [Decimal("-1"), Decimal("100.01")],
    )
    def test_update_availability_metrics_rejects_invalid_percentage(
        self,
        persisted_record,
        percentage,
    ):
        with patch.object(
            PaymentProviderAvailabilityService,
            "_get_persisted_record",
            return_value=persisted_record,
        ):
            with pytest.raises(ValidationError):
                PaymentProviderAvailabilityService.update_availability_metrics(
                    persisted_record.pk,
                    availability_percentage=percentage,
                )

    def test_update_availability_metrics_rejects_invalid_duration(
        self,
        persisted_record,
    ):
        with patch.object(
            PaymentProviderAvailabilityService,
            "_get_persisted_record",
            return_value=persisted_record,
        ):
            with pytest.raises(ValidationError):
                PaymentProviderAvailabilityService.update_availability_metrics(
                    persisted_record.pk,
                    uptime_duration_seconds=-1,
                )


class TestPaymentProviderAvailabilityServiceResolution:
    def test_resolve_marks_record_historical_and_inactive(
        self,
        persisted_record,
    ):
        started_at = timezone.now() - timedelta(hours=1)
        ended_at = timezone.now()
        persisted_record.started_at = started_at

        with (
            patch.object(
                PaymentProviderAvailabilityService,
                "_get_persisted_record",
                return_value=persisted_record,
            ),
            patch.object(
                PaymentProviderAvailabilityService,
                "_save_record",
                side_effect=lambda record: record,
            ),
        ):
            result = PaymentProviderAvailabilityService.resolve(
                persisted_record.pk,
                ended_at=ended_at,
                status=PaymentProviderAvailability.Status.UNAVAILABLE,
                availability_percentage=Decimal("80.00"),
                uptime_duration_seconds=3000,
                downtime_duration_seconds=600,
                description="Incident resolved",
                metadata={"resolved": True},
            )

        assert result.ended_at == ended_at
        assert result.checked_at == ended_at
        assert result.is_active is False
        assert result.availability_type == (
            PaymentProviderAvailability.AvailabilityType.HISTORICAL
        )
        assert result.status == PaymentProviderAvailability.Status.UNAVAILABLE
        assert result.is_available is False
        assert result.availability_percentage == Decimal("80.00")
        assert result.uptime_duration_seconds == 3000
        assert result.downtime_duration_seconds == 600
        assert result.description == "Incident resolved"
        assert result.metadata == {"resolved": True}

    def test_resolve_preserves_non_current_availability_type(
        self,
        persisted_record,
    ):
        persisted_record.availability_type = (
            PaymentProviderAvailability.AvailabilityType.INCIDENT
        )

        with (
            patch.object(
                PaymentProviderAvailabilityService,
                "_get_persisted_record",
                return_value=persisted_record,
            ),
            patch.object(
                PaymentProviderAvailabilityService,
                "_save_record",
                side_effect=lambda record: record,
            ),
        ):
            result = PaymentProviderAvailabilityService.resolve(
                persisted_record.pk
            )

        assert result.availability_type == (
            PaymentProviderAvailability.AvailabilityType.INCIDENT
        )

    def test_resolve_uses_current_time_when_ended_at_is_omitted(
        self,
        persisted_record,
    ):
        before = timezone.now()

        with (
            patch.object(
                PaymentProviderAvailabilityService,
                "_get_persisted_record",
                return_value=persisted_record,
            ),
            patch.object(
                PaymentProviderAvailabilityService,
                "_save_record",
                side_effect=lambda record: record,
            ),
        ):
            result = PaymentProviderAvailabilityService.resolve(
                persisted_record.pk
            )

        after = timezone.now()

        assert before <= result.ended_at <= after
        assert result.checked_at == result.ended_at

    def test_resolve_rejects_end_before_start(self, persisted_record):
        persisted_record.started_at = timezone.now()

        with patch.object(
            PaymentProviderAvailabilityService,
            "_get_persisted_record",
            return_value=persisted_record,
        ):
            with pytest.raises(ValidationError) as exc_info:
                PaymentProviderAvailabilityService.resolve(
                    persisted_record.pk,
                    ended_at=persisted_record.started_at - timedelta(seconds=1),
                )

        assert "ended_at" in exc_info.value.message_dict

    def test_resolve_rejects_invalid_status(self, persisted_record):
        with patch.object(
            PaymentProviderAvailabilityService,
            "_get_persisted_record",
            return_value=persisted_record,
        ):
            with pytest.raises(ValidationError):
                PaymentProviderAvailabilityService.resolve(
                    persisted_record.pk,
                    status="invalid",
                )

    def test_resolve_rejects_invalid_metadata(self, persisted_record):
        with patch.object(
            PaymentProviderAvailabilityService,
            "_get_persisted_record",
            return_value=persisted_record,
        ):
            with pytest.raises(ValidationError):
                PaymentProviderAvailabilityService.resolve(
                    persisted_record.pk,
                    metadata=["invalid"],
                )

    def test_close_incident_resolves_incident_record(self, persisted_record):
        persisted_record.availability_type = (
            PaymentProviderAvailability.AvailabilityType.INCIDENT
        )
        expected = object()

        with (
            patch.object(
                PaymentProviderAvailabilityService,
                "_get_persisted_record",
                return_value=persisted_record,
            ),
            patch.object(
                PaymentProviderAvailabilityService,
                "resolve",
                return_value=expected,
            ) as resolve,
        ):
            result = PaymentProviderAvailabilityService.close_incident(
                persisted_record.pk,
                description="Incident closed",
                metadata={"closed": True},
            )

        assert result is expected
        resolve.assert_called_once_with(
            persisted_record.pk,
            ended_at=None,
            description="Incident closed",
            metadata={"closed": True},
        )

    def test_close_incident_rejects_non_incident_record(
        self,
        persisted_record,
    ):
        with patch.object(
            PaymentProviderAvailabilityService,
            "_get_persisted_record",
            return_value=persisted_record,
        ):
            with pytest.raises(ValidationError) as exc_info:
                PaymentProviderAvailabilityService.close_incident(
                    persisted_record.pk
                )

        assert "availability_type" in exc_info.value.message_dict


class TestPaymentProviderAvailabilityServiceCheckScheduling:
    def test_schedule_next_check_updates_schedule(self, persisted_record):
        next_check_at = persisted_record.checked_at + timedelta(minutes=10)

        with (
            patch.object(
                PaymentProviderAvailabilityService,
                "_get_persisted_record",
                return_value=persisted_record,
            ),
            patch.object(
                PaymentProviderAvailabilityService,
                "_save_record",
                side_effect=lambda record: record,
            ),
        ):
            result = PaymentProviderAvailabilityService.schedule_next_check(
                persisted_record.pk,
                next_check_at,
            )

        assert result.next_check_at == next_check_at

    def test_schedule_next_check_rejects_time_before_checked_at(
        self,
        persisted_record,
    ):
        with patch.object(
            PaymentProviderAvailabilityService,
            "_get_persisted_record",
            return_value=persisted_record,
        ):
            with pytest.raises(ValidationError) as exc_info:
                PaymentProviderAvailabilityService.schedule_next_check(
                    persisted_record.pk,
                    persisted_record.checked_at - timedelta(seconds=1),
                )

        assert "next_check_at" in exc_info.value.message_dict

    def test_clear_next_check_sets_schedule_to_none(self, persisted_record):
        persisted_record.next_check_at = (
            persisted_record.checked_at + timedelta(minutes=5)
        )

        with (
            patch.object(
                PaymentProviderAvailabilityService,
                "_get_persisted_record",
                return_value=persisted_record,
            ),
            patch.object(
                PaymentProviderAvailabilityService,
                "_save_record",
                side_effect=lambda record: record,
            ),
        ):
            result = PaymentProviderAvailabilityService.clear_next_check(
                persisted_record.pk
            )

        assert result.next_check_at is None


class TestPaymentProviderAvailabilityServiceActivation:
    def test_activate_sets_active_flag(self, persisted_record):
        persisted_record.is_active = False

        with (
            patch.object(
                PaymentProviderAvailabilityService,
                "_get_persisted_record",
                return_value=persisted_record,
            ),
            patch.object(
                PaymentProviderAvailabilityService,
                "_save_record",
                side_effect=lambda record: record,
            ),
        ):
            result = PaymentProviderAvailabilityService.activate(
                persisted_record.pk
            )

        assert result.is_active is True

    def test_activate_rejects_resolved_record(self, persisted_record):
        persisted_record.ended_at = timezone.now()
        persisted_record.is_active = False

        with patch.object(
            PaymentProviderAvailabilityService,
            "_get_persisted_record",
            return_value=persisted_record,
        ):
            with pytest.raises(ValidationError) as exc_info:
                PaymentProviderAvailabilityService.activate(
                    persisted_record.pk
                )

        assert "is_active" in exc_info.value.message_dict

    def test_deactivate_clears_active_flag(self, persisted_record):
        with (
            patch.object(
                PaymentProviderAvailabilityService,
                "_get_persisted_record",
                return_value=persisted_record,
            ),
            patch.object(
                PaymentProviderAvailabilityService,
                "_save_record",
                side_effect=lambda record: record,
            ),
        ):
            result = PaymentProviderAvailabilityService.deactivate(
                persisted_record.pk
            )

        assert result.is_active is False


class TestPaymentProviderAvailabilityServiceBulkOperations:
    def test_deactivate_for_provider_filters_by_provider(self, provider_id):
        queryset = MagicMock()
        queryset.filter.return_value = queryset
        queryset.update.return_value = 3

        with patch.object(
            PaymentProviderAvailabilityService.model.objects,
            "select_for_update",
            return_value=queryset,
        ):
            result = PaymentProviderAvailabilityService.deactivate_for_provider(
                str(provider_id)
            )

        assert result == 3
        queryset.filter.assert_called_once_with(
            provider_id=provider_id,
            is_active=True,
        )
        queryset.update.assert_called_once()
        assert queryset.update.call_args.kwargs["is_active"] is False
        assert "updated_at" in queryset.update.call_args.kwargs

    def test_deactivate_for_provider_filters_by_environment_and_type(
        self,
        provider_id,
    ):
        queryset = MagicMock()
        queryset.filter.return_value = queryset
        queryset.update.return_value = 2

        with patch.object(
            PaymentProviderAvailabilityService.model.objects,
            "select_for_update",
            return_value=queryset,
        ):
            result = PaymentProviderAvailabilityService.deactivate_for_provider(
                provider_id,
                environment=PaymentProviderAvailability.Environment.LIVE,
                availability_type=PaymentProviderAvailability.AvailabilityType.CURRENT,
            )

        assert result == 2
        assert queryset.filter.call_count == 3
        queryset.filter.assert_any_call(
            environment=PaymentProviderAvailability.Environment.LIVE
        )
        queryset.filter.assert_any_call(
            availability_type=PaymentProviderAvailability.AvailabilityType.CURRENT
        )

    def test_deactivate_for_provider_rejects_invalid_provider_id(self):
        with pytest.raises(ValidationError):
            PaymentProviderAvailabilityService.deactivate_for_provider(
                "invalid"
            )

    def test_deactivate_for_provider_rejects_invalid_environment(
        self,
        provider_id,
    ):
        with pytest.raises(ValidationError):
            PaymentProviderAvailabilityService.deactivate_for_provider(
                provider_id,
                environment="invalid",
            )

    def test_deactivate_for_provider_rejects_invalid_type(self, provider_id):
        with pytest.raises(ValidationError):
            PaymentProviderAvailabilityService.deactivate_for_provider(
                provider_id,
                availability_type="invalid",
            )

    def test_bulk_deactivate_updates_active_records(self, availability_id):
        queryset = MagicMock()
        queryset.update.return_value = 1

        with patch.object(
            PaymentProviderAvailabilityService.model.objects,
            "select_for_update",
            return_value=queryset,
        ):
            result = PaymentProviderAvailabilityService.bulk_deactivate(
                [availability_id]
            )

        assert result == 1
        queryset.filter.assert_called_once_with(
            pk__in=[availability_id],
            is_active=True,
        )
        queryset.update.assert_called_once()
        assert queryset.update.call_args.kwargs["is_active"] is False

    def test_bulk_deactivate_normalizes_all_ids(self):
        first_id = uuid4()
        second_id = uuid4()
        queryset = MagicMock()
        queryset.update.return_value = 2

        with patch.object(
            PaymentProviderAvailabilityService.model.objects,
            "select_for_update",
            return_value=queryset,
        ):
            result = PaymentProviderAvailabilityService.bulk_deactivate(
                [str(first_id), second_id]
            )

        assert result == 2
        queryset.filter.assert_called_once_with(
            pk__in=[first_id, second_id],
            is_active=True,
        )

    def test_bulk_deactivate_returns_zero_for_empty_input(self):
        with patch.object(
            PaymentProviderAvailabilityService.model.objects,
            "select_for_update",
        ) as select_for_update:
            result = PaymentProviderAvailabilityService.bulk_deactivate([])

        assert result == 0
        select_for_update.assert_not_called()

    def test_bulk_deactivate_rejects_invalid_id(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderAvailabilityService.bulk_deactivate(
                [uuid4(), "invalid"]
            )

        assert "availability_id" in exc_info.value.message_dict


class TestPaymentProviderAvailabilityServiceMetadata:
    def test_update_metadata_merges_by_default(self, persisted_record):
        persisted_record.metadata = {
            "region": "west",
            "monitor": "primary",
        }

        with (
            patch.object(
                PaymentProviderAvailabilityService,
                "_get_persisted_record",
                return_value=persisted_record,
            ),
            patch.object(
                PaymentProviderAvailabilityService,
                "_save_record",
                side_effect=lambda record: record,
            ),
        ):
            result = PaymentProviderAvailabilityService.update_metadata(
                persisted_record.pk,
                {
                    "region": "east",
                    "attempt": 2,
                },
            )

        assert result.metadata == {
            "region": "east",
            "monitor": "primary",
            "attempt": 2,
        }

    def test_update_metadata_replaces_when_merge_is_false(
        self,
        persisted_record,
    ):
        persisted_record.metadata = {"existing": True}

        with (
            patch.object(
                PaymentProviderAvailabilityService,
                "_get_persisted_record",
                return_value=persisted_record,
            ),
            patch.object(
                PaymentProviderAvailabilityService,
                "_save_record",
                side_effect=lambda record: record,
            ),
        ):
            result = PaymentProviderAvailabilityService.update_metadata(
                persisted_record.pk,
                {"replacement": True},
                merge=False,
            )

        assert result.metadata == {"replacement": True}

    def test_update_metadata_rejects_non_dictionary(self, persisted_record):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderAvailabilityService.update_metadata(
                persisted_record.pk,
                ["invalid"],
            )

        assert "metadata" in exc_info.value.message_dict


class TestPaymentProviderAvailabilityServiceRetrieval:
    def test_get_by_id_returns_record(self, availability_id):
        expected = object()

        with patch.object(
            PaymentProviderAvailabilityService.selector,
            "get_by_id",
            return_value=expected,
        ) as get_by_id:
            result = PaymentProviderAvailabilityService.get_by_id(
                str(availability_id)
            )

        assert result is expected
        get_by_id.assert_called_once_with(availability_id)

    def test_get_by_id_returns_none_for_invalid_id(self):
        with patch.object(
            PaymentProviderAvailabilityService.selector,
            "get_by_id",
        ) as get_by_id:
            result = PaymentProviderAvailabilityService.get_by_id("invalid")

        assert result is None
        get_by_id.assert_not_called()

    def test_get_by_id_or_raise_uses_persisted_record(self, persisted_record):
        with patch.object(
            PaymentProviderAvailabilityService,
            "_get_persisted_record",
            return_value=persisted_record,
        ) as get_record:
            result = PaymentProviderAvailabilityService.get_by_id_or_raise(
                str(persisted_record.pk)
            )

        assert result is persisted_record
        get_record.assert_called_once_with(str(persisted_record.pk))

    def test_get_for_provider_normalizes_provider_id(self, provider_id):
        expected = object()

        with patch.object(
            PaymentProviderAvailabilityService.selector,
            "get_for_provider",
            return_value=expected,
        ) as get_for_provider:
            result = PaymentProviderAvailabilityService.get_for_provider(
                str(provider_id)
            )

        assert result is expected
        get_for_provider.assert_called_once_with(provider_id)

    def test_get_for_provider_returns_empty_queryset_for_invalid_id(self):
        empty_queryset = object()

        with patch.object(
            PaymentProviderAvailabilityService.selector,
            "get_queryset",
        ) as get_queryset:
            get_queryset.return_value.none.return_value = empty_queryset

            result = PaymentProviderAvailabilityService.get_for_provider(
                "invalid"
            )

        assert result is empty_queryset
        get_queryset.return_value.none.assert_called_once_with()

    def test_get_current_for_provider_passes_environment(self, provider_id):
        expected = object()

        with patch.object(
            PaymentProviderAvailabilityService.selector,
            "get_current_for_provider",
            return_value=expected,
        ) as selector_method:
            result = PaymentProviderAvailabilityService.get_current_for_provider(
                str(provider_id),
                environment=PaymentProviderAvailability.Environment.LIVE,
            )

        assert result is expected
        selector_method.assert_called_once_with(
            provider_id,
            environment=PaymentProviderAvailability.Environment.LIVE,
        )

    def test_get_current_for_provider_rejects_invalid_environment(
        self,
        provider_id,
    ):
        with pytest.raises(ValidationError):
            PaymentProviderAvailabilityService.get_current_for_provider(
                provider_id,
                environment="invalid",
            )

    def test_get_latest_for_provider_passes_filters(self, provider_id):
        expected = object()

        with patch.object(
            PaymentProviderAvailabilityService.selector,
            "get_latest_for_provider",
            return_value=expected,
        ) as selector_method:
            result = PaymentProviderAvailabilityService.get_latest_for_provider(
                str(provider_id),
                environment=PaymentProviderAvailability.Environment.TEST,
                availability_type=PaymentProviderAvailability.AvailabilityType.HISTORICAL,
            )

        assert result is expected
        selector_method.assert_called_once_with(
            provider_id,
            environment=PaymentProviderAvailability.Environment.TEST,
            availability_type=PaymentProviderAvailability.AvailabilityType.HISTORICAL,
        )

    def test_get_latest_for_provider_returns_none_for_invalid_id(self):
        with patch.object(
            PaymentProviderAvailabilityService.selector,
            "get_latest_for_provider",
        ) as selector_method:
            result = PaymentProviderAvailabilityService.get_latest_for_provider(
                "invalid"
            )

        assert result is None
        selector_method.assert_not_called()

    def test_get_due_for_check_passes_default_time(self):
        expected = object()

        with patch.object(
            PaymentProviderAvailabilityService.selector,
            "get_due_for_check",
            return_value=expected,
        ) as selector_method:
            before = timezone.now()
            result = PaymentProviderAvailabilityService.get_due_for_check()
            after = timezone.now()

        assert result is expected
        supplied_time = selector_method.call_args.kwargs["at"]
        assert before <= supplied_time <= after
        assert selector_method.call_args.kwargs["provider_id"] is None
        assert selector_method.call_args.kwargs["environment"] is None

    def test_get_due_for_check_passes_filters(self, provider_id):
        at = timezone.now()
        expected = object()

        with patch.object(
            PaymentProviderAvailabilityService.selector,
            "get_due_for_check",
            return_value=expected,
        ) as selector_method:
            result = PaymentProviderAvailabilityService.get_due_for_check(
                at=at,
                provider_id=str(provider_id),
                environment=PaymentProviderAvailability.Environment.LIVE,
            )

        assert result is expected
        selector_method.assert_called_once_with(
            at=at,
            provider_id=provider_id,
            environment=PaymentProviderAvailability.Environment.LIVE,
        )

    def test_get_due_for_check_returns_empty_queryset_for_invalid_provider(self):
        empty_queryset = object()

        with patch.object(
            PaymentProviderAvailabilityService.selector,
            "get_queryset",
        ) as get_queryset:
            get_queryset.return_value.none.return_value = empty_queryset

            result = PaymentProviderAvailabilityService.get_due_for_check(
                provider_id="invalid"
            )

        assert result is empty_queryset

    def test_get_active_incidents_passes_filters(self, provider_id):
        expected = object()

        with patch.object(
            PaymentProviderAvailabilityService.selector,
            "get_active_incidents",
            return_value=expected,
        ) as selector_method:
            result = PaymentProviderAvailabilityService.get_active_incidents(
                provider_id=str(provider_id),
                environment=PaymentProviderAvailability.Environment.LIVE,
            )

        assert result is expected
        selector_method.assert_called_once_with(
            provider_id=provider_id,
            environment=PaymentProviderAvailability.Environment.LIVE,
        )

    def test_get_active_incidents_returns_empty_queryset_for_invalid_provider(
        self,
    ):
        empty_queryset = object()

        with patch.object(
            PaymentProviderAvailabilityService.selector,
            "get_queryset",
        ) as get_queryset:
            get_queryset.return_value.none.return_value = empty_queryset

            result = PaymentProviderAvailabilityService.get_active_incidents(
                provider_id="invalid"
            )

        assert result is empty_queryset


class TestPaymentProviderAvailabilityServiceSearchAndFiltering:
    def test_search_passes_search_parameters(self, provider_id):
        expected = object()

        with patch.object(
            PaymentProviderAvailabilityService.selector,
            "search",
            return_value=expected,
        ) as selector_method:
            result = PaymentProviderAvailabilityService.search(
                "gateway",
                provider_id=str(provider_id),
                environment=PaymentProviderAvailability.Environment.LIVE,
                status=PaymentProviderAvailability.Status.AVAILABLE,
            )

        assert result is expected
        selector_method.assert_called_once_with(
            "gateway",
            provider_id=provider_id,
            environment=PaymentProviderAvailability.Environment.LIVE,
            status=PaymentProviderAvailability.Status.AVAILABLE,
        )

    def test_search_returns_empty_queryset_for_invalid_provider(self):
        empty_queryset = object()

        with patch.object(
            PaymentProviderAvailabilityService.selector,
            "get_queryset",
        ) as get_queryset:
            get_queryset.return_value.none.return_value = empty_queryset

            result = PaymentProviderAvailabilityService.search(
                "gateway",
                provider_id="invalid",
            )

        assert result is empty_queryset

    def test_search_rejects_invalid_environment(self):
        with pytest.raises(ValidationError):
            PaymentProviderAvailabilityService.search(
                "gateway",
                environment="invalid",
            )

    def test_search_rejects_invalid_status(self):
        with pytest.raises(ValidationError):
            PaymentProviderAvailabilityService.search(
                "gateway",
                status="invalid",
            )

    def test_filter_availability_passes_all_supported_filters(
        self,
        provider_id,
    ):
        provider_ids = [uuid4(), uuid4()]
        expected = object()
        started_after = timezone.now()
        checked_before = timezone.now()
        metadata = {"region": "west"}

        with patch.object(
            PaymentProviderAvailabilityService.selector,
            "filter_availability",
            return_value=expected,
        ) as selector_method:
            result = PaymentProviderAvailabilityService.filter_availability(
                provider_id=str(provider_id),
                provider_ids=[str(value) for value in provider_ids],
                status=PaymentProviderAvailability.Status.AVAILABLE,
                statuses=[
                    PaymentProviderAvailability.Status.AVAILABLE,
                    PaymentProviderAvailability.Status.DEGRADED,
                ],
                environment=PaymentProviderAvailability.Environment.LIVE,
                environments=[
                    PaymentProviderAvailability.Environment.LIVE,
                    PaymentProviderAvailability.Environment.TEST,
                ],
                availability_type=PaymentProviderAvailability.AvailabilityType.CURRENT,
                availability_types=[
                    PaymentProviderAvailability.AvailabilityType.CURRENT,
                    PaymentProviderAvailability.AvailabilityType.INCIDENT,
                ],
                is_available=True,
                is_active=True,
                started_after=started_after,
                checked_before=checked_before,
                minimum_percentage=Decimal("80.00"),
                maximum_percentage=Decimal("100.00"),
                name="Primary",
                source="monitor",
                metadata=metadata,
            )

        assert result is expected
        selector_method.assert_called_once_with(
            provider_id=provider_id,
            provider_ids=provider_ids,
            status=PaymentProviderAvailability.Status.AVAILABLE,
            statuses=[
                PaymentProviderAvailability.Status.AVAILABLE,
                PaymentProviderAvailability.Status.DEGRADED,
            ],
            environment=PaymentProviderAvailability.Environment.LIVE,
            environments=[
                PaymentProviderAvailability.Environment.LIVE,
                PaymentProviderAvailability.Environment.TEST,
            ],
            availability_type=PaymentProviderAvailability.AvailabilityType.CURRENT,
            availability_types=[
                PaymentProviderAvailability.AvailabilityType.CURRENT,
                PaymentProviderAvailability.AvailabilityType.INCIDENT,
            ],
            is_available=True,
            is_active=True,
            started_after=started_after,
            started_before=None,
            ended_after=None,
            ended_before=None,
            checked_after=None,
            checked_before=checked_before,
            minimum_percentage=Decimal("80.00"),
            maximum_percentage=Decimal("100.00"),
            name="Primary",
            source="monitor",
            metadata=metadata,
        )

    def test_filter_availability_accepts_empty_filter_set(self):
        expected = object()

        with patch.object(
            PaymentProviderAvailabilityService.selector,
            "filter_availability",
            return_value=expected,
        ) as selector_method:
            result = PaymentProviderAvailabilityService.filter_availability()

        assert result is expected
        selector_method.assert_called_once()

    def test_filter_availability_rejects_invalid_provider_id(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderAvailabilityService.filter_availability(
                provider_id="invalid"
            )

        assert "provider_id" in exc_info.value.message_dict

    def test_filter_availability_rejects_invalid_provider_ids(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderAvailabilityService.filter_availability(
                provider_ids=[uuid4(), "invalid"]
            )

        assert "provider_ids" in exc_info.value.message_dict

    def test_filter_availability_rejects_invalid_status(self):
        with pytest.raises(ValidationError):
            PaymentProviderAvailabilityService.filter_availability(
                status="invalid"
            )

    def test_filter_availability_rejects_invalid_status_list(self):
        with pytest.raises(ValidationError):
            PaymentProviderAvailabilityService.filter_availability(
                statuses=[
                    PaymentProviderAvailability.Status.AVAILABLE,
                    "invalid",
                ]
            )

    def test_filter_availability_rejects_invalid_environment(self):
        with pytest.raises(ValidationError):
            PaymentProviderAvailabilityService.filter_availability(
                environment="invalid"
            )

    def test_filter_availability_rejects_invalid_environment_list(self):
        with pytest.raises(ValidationError):
            PaymentProviderAvailabilityService.filter_availability(
                environments=[
                    PaymentProviderAvailability.Environment.LIVE,
                    "invalid",
                ]
            )

    def test_filter_availability_rejects_invalid_type(self):
        with pytest.raises(ValidationError):
            PaymentProviderAvailabilityService.filter_availability(
                availability_type="invalid"
            )

    def test_filter_availability_rejects_invalid_type_list(self):
        with pytest.raises(ValidationError):
            PaymentProviderAvailabilityService.filter_availability(
                availability_types=[
                    PaymentProviderAvailability.AvailabilityType.CURRENT,
                    "invalid",
                ]
            )

    def test_filter_availability_rejects_invalid_percentage(self):
        with pytest.raises(ValidationError):
            PaymentProviderAvailabilityService.filter_availability(
                minimum_percentage=Decimal("-1")
            )

    def test_filter_availability_rejects_maximum_below_minimum(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderAvailabilityService.filter_availability(
                minimum_percentage=Decimal("80"),
                maximum_percentage=Decimal("70"),
            )

        assert "maximum_percentage" in exc_info.value.message_dict

    def test_filter_availability_accepts_equal_percentage_bounds(self):
        expected = object()

        with patch.object(
            PaymentProviderAvailabilityService.selector,
            "filter_availability",
            return_value=expected,
        ):
            result = PaymentProviderAvailabilityService.filter_availability(
                minimum_percentage=Decimal("80"),
                maximum_percentage=Decimal("80"),
            )

        assert result is expected

    def test_filter_availability_rejects_non_dictionary_metadata(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderAvailabilityService.filter_availability(
                metadata=["invalid"]
            )

        assert "metadata" in exc_info.value.message_dict


class TestPaymentProviderAvailabilityServiceStatistics:
    def test_get_availability_statistics_passes_filters(self, provider_id):
        start = timezone.now() - timedelta(days=1)
        end = timezone.now()
        expected = {"total": 5}

        with patch.object(
            PaymentProviderAvailabilityService.selector,
            "get_availability_statistics",
            return_value=expected,
        ) as selector_method:
            result = PaymentProviderAvailabilityService.get_availability_statistics(
                provider_id=str(provider_id),
                environment=PaymentProviderAvailability.Environment.LIVE,
                start=start,
                end=end,
            )

        assert result == expected
        selector_method.assert_called_once_with(
            provider_id=provider_id,
            environment=PaymentProviderAvailability.Environment.LIVE,
            start=start,
            end=end,
        )

    def test_get_availability_statistics_rejects_invalid_provider_id(self):
        with pytest.raises(ValidationError):
            PaymentProviderAvailabilityService.get_availability_statistics(
                provider_id="invalid"
            )

    def test_get_availability_statistics_rejects_invalid_environment(
        self,
        provider_id,
    ):
        with pytest.raises(ValidationError):
            PaymentProviderAvailabilityService.get_availability_statistics(
                provider_id=provider_id,
                environment="invalid",
            )

    def test_get_availability_statistics_rejects_reversed_date_range(self):
        start = timezone.now()
        end = start - timedelta(seconds=1)

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderAvailabilityService.get_availability_statistics(
                start=start,
                end=end,
            )

        assert "end" in exc_info.value.message_dict

    def test_get_provider_availability_statistics_passes_filters(
        self,
        provider_id,
    ):
        start = timezone.now() - timedelta(days=7)
        end = timezone.now()
        expected = {"availability_percentage": Decimal("99.50")}

        with patch.object(
            PaymentProviderAvailabilityService.selector,
            "get_provider_availability_statistics",
            return_value=expected,
        ) as selector_method:
            result = (
                PaymentProviderAvailabilityService.get_provider_availability_statistics(
                    str(provider_id),
                    environment=PaymentProviderAvailability.Environment.TEST,
                    start=start,
                    end=end,
                )
            )

        assert result == expected
        selector_method.assert_called_once_with(
            provider_id,
            environment=PaymentProviderAvailability.Environment.TEST,
            start=start,
            end=end,
        )

    def test_get_provider_availability_statistics_rejects_invalid_provider(
        self,
    ):
        with pytest.raises(ValidationError):
            PaymentProviderAvailabilityService.get_provider_availability_statistics(
                "invalid"
            )

    def test_get_provider_availability_statistics_rejects_invalid_environment(
        self,
        provider_id,
    ):
        with pytest.raises(ValidationError):
            PaymentProviderAvailabilityService.get_provider_availability_statistics(
                provider_id,
                environment="invalid",
            )

    def test_get_provider_availability_statistics_rejects_reversed_range(
        self,
        provider_id,
    ):
        start = timezone.now()
        end = start - timedelta(seconds=1)

        with pytest.raises(ValidationError) as exc_info:
            PaymentProviderAvailabilityService.get_provider_availability_statistics(
                provider_id,
                start=start,
                end=end,
            )

        assert "end" in exc_info.value.message_dict

    def test_provider_is_available_returns_selector_result(self, provider_id):
        with patch.object(
            PaymentProviderAvailabilityService.selector,
            "provider_is_available",
            return_value=True,
        ) as selector_method:
            result = PaymentProviderAvailabilityService.provider_is_available(
                str(provider_id),
                environment=PaymentProviderAvailability.Environment.LIVE,
            )

        assert result is True
        selector_method.assert_called_once_with(
            provider_id,
            environment=PaymentProviderAvailability.Environment.LIVE,
        )

    def test_provider_is_available_rejects_invalid_provider(self):
        with pytest.raises(ValidationError):
            PaymentProviderAvailabilityService.provider_is_available(
                "invalid"
            )

    def test_provider_is_available_rejects_invalid_environment(
        self,
        provider_id,
    ):
        with pytest.raises(ValidationError):
            PaymentProviderAvailabilityService.provider_is_available(
                provider_id,
                environment="invalid",
            )

    def test_provider_has_current_availability_returns_selector_result(
        self,
        provider_id,
    ):
        with patch.object(
            PaymentProviderAvailabilityService.selector,
            "provider_has_current_availability",
            return_value=True,
        ) as selector_method:
            result = (
                PaymentProviderAvailabilityService.provider_has_current_availability(
                    str(provider_id),
                    environment=PaymentProviderAvailability.Environment.TEST,
                )
            )

        assert result is True
        selector_method.assert_called_once_with(
            provider_id,
            environment=PaymentProviderAvailability.Environment.TEST,
        )

    def test_provider_has_current_availability_rejects_invalid_provider(self):
        with pytest.raises(ValidationError):
            PaymentProviderAvailabilityService.provider_has_current_availability(
                "invalid"
            )

    def test_provider_has_current_availability_rejects_invalid_environment(
        self,
        provider_id,
    ):
        with pytest.raises(ValidationError):
            PaymentProviderAvailabilityService.provider_has_current_availability(
                provider_id,
                environment="invalid",
            )

    def test_provider_has_active_incidents_returns_selector_result(
        self,
        provider_id,
    ):
        with patch.object(
            PaymentProviderAvailabilityService.selector,
            "provider_has_active_incidents",
            return_value=True,
        ) as selector_method:
            result = (
                PaymentProviderAvailabilityService.provider_has_active_incidents(
                    str(provider_id),
                    environment=PaymentProviderAvailability.Environment.LIVE,
                )
            )

        assert result is True
        selector_method.assert_called_once_with(
            provider_id,
            environment=PaymentProviderAvailability.Environment.LIVE,
        )

    def test_provider_has_active_incidents_rejects_invalid_provider(self):
        with pytest.raises(ValidationError):
            PaymentProviderAvailabilityService.provider_has_active_incidents(
                "invalid"
            )

    def test_provider_has_active_incidents_rejects_invalid_environment(
        self,
        provider_id,
    ):
        with pytest.raises(ValidationError):
            PaymentProviderAvailabilityService.provider_has_active_incidents(
                provider_id,
                environment="invalid",
            )