Pythonfrom datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_monitoring.payment_provider_availability import (
    PaymentProviderAvailability,
)
from core.finance.payment_providers.tests.factories.payment_provider_availability_factory import (
    PaymentProviderAvailabilityFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderAvailabilityCreation:
    def test_factory_creates_valid_availability(self):
        availability = PaymentProviderAvailabilityFactory()

        assert availability.pk is not None
        assert availability.provider_id is not None
        assert availability.status == PaymentProviderAvailability.Status.UNKNOWN
        assert availability.environment == PaymentProviderAvailability.Environment.UNKNOWN
        assert availability.availability_type == PaymentProviderAvailability.AvailabilityType.CURRENT
        assert availability.is_active is True
        assert isinstance(availability.metadata, dict)

    def test_uuid_primary_key_is_generated(self):
        availability = PaymentProviderAvailabilityFactory()

        assert availability.pk is not None
        assert len(str(availability.pk)) == 36

    def test_default_values_are_applied(self):
        availability = PaymentProviderAvailabilityFactory(
            name="",
            description="",
            availability_percentage=None,
            uptime_duration_seconds=None,
            downtime_duration_seconds=None,
            started_at=None,
            ended_at=None,
            next_check_at=None,
            source="",
            metadata={},
        )

        assert availability.status == PaymentProviderAvailability.Status.UNKNOWN
        assert availability.environment == PaymentProviderAvailability.Environment.UNKNOWN
        assert availability.availability_type == PaymentProviderAvailability.AvailabilityType.CURRENT
        assert availability.is_available is False
        assert availability.is_active is True
        assert availability.metadata == {}

    def test_provider_relationship_uses_availability_records_related_name(self):
        availability = PaymentProviderAvailabilityFactory()

        assert availability in availability.provider.availability_records.all()

    def test_string_representation_uses_name_when_present(self):
        availability = PaymentProviderAvailabilityFactory(
            name="Gateway availability",
            environment=PaymentProviderAvailability.Environment.LIVE,
        )

        assert str(availability) == (
            f"{availability.provider_id}: Gateway availability (live)"
        )

    def test_string_representation_uses_status_display_without_name(self):
        availability = PaymentProviderAvailabilityFactory(
            name="",
            status=PaymentProviderAvailability.Status.UNKNOWN,
        )

        assert str(availability) == (
            f"{availability.provider_id}: Unknown (unknown)"
        )


class TestPaymentProviderAvailabilityChoices:
    @pytest.mark.parametrize(
        "status",
        PaymentProviderAvailability.Status.values,
    )
    def test_all_status_choices_are_valid(self, status):
        availability = PaymentProviderAvailabilityFactory(status=status)

        assert availability.status == status

    @pytest.mark.parametrize(
        "environment",
        PaymentProviderAvailability.Environment.values,
    )
    def test_all_environment_choices_are_valid(self, environment):
        availability = PaymentProviderAvailabilityFactory(
            environment=environment,
        )

        assert availability.environment == environment

    @pytest.mark.parametrize(
        "availability_type",
        PaymentProviderAvailability.AvailabilityType.values,
    )
    def test_all_availability_types_are_valid(self, availability_type):
        availability = PaymentProviderAvailabilityFactory(
            availability_type=availability_type,
        )

        assert availability.availability_type == availability_type

    @pytest.mark.parametrize(
        "status",
        [
            PaymentProviderAvailability.Status.AVAILABLE,
            PaymentProviderAvailability.Status.UNAVAILABLE,
            PaymentProviderAvailability.Status.MAINTENANCE,
            PaymentProviderAvailability.Status.DEGRADED,
            PaymentProviderAvailability.Status.PARTIALLY_AVAILABLE,
            PaymentProviderAvailability.Status.UNKNOWN,
        ],
    )
    def test_status_is_persisted(self, status):
        availability = PaymentProviderAvailabilityFactory(status=status)

        availability.refresh_from_db()

        assert availability.status == status


class TestPaymentProviderAvailabilitySave:
    def test_available_status_sets_is_available_true(self):
        availability = PaymentProviderAvailabilityFactory(
            status=PaymentProviderAvailability.Status.AVAILABLE,
            is_available=False,
        )

        availability.refresh_from_db()

        assert availability.is_available is True

    @pytest.mark.parametrize(
        "status",
        [
            PaymentProviderAvailability.Status.UNAVAILABLE,
            PaymentProviderAvailability.Status.MAINTENANCE,
        ],
    )
    def test_unavailable_status_sets_is_available_false(self, status):
        availability = PaymentProviderAvailabilityFactory(
            status=status,
            is_available=True,
        )

        availability.refresh_from_db()

        assert availability.is_available is False

    def test_other_statuses_preserve_is_available_value(self):
        availability = PaymentProviderAvailabilityFactory(
            status=PaymentProviderAvailability.Status.DEGRADED,
            is_available=True,
        )

        availability.refresh_from_db()

        assert availability.is_available is True

    def test_save_strips_text_fields(self):
        availability = PaymentProviderAvailabilityFactory(
            name="  Provider status  ",
            description="  Availability details  ",
            source="  monitoring service  ",
        )

        assert availability.name == "Provider status"
        assert availability.description == "Availability details"
        assert availability.source == "monitoring service"

        availability.refresh_from_db()

        assert availability.name == "Provider status"
        assert availability.description == "Availability details"
        assert availability.source == "monitoring service"

    def test_save_normalizes_none_metadata_to_empty_dictionary(self):
        availability = PaymentProviderAvailabilityFactory(metadata=None)

        assert availability.metadata == {}

        availability.refresh_from_db()

        assert availability.metadata == {}

    def test_save_updates_updated_at(self):
        availability = PaymentProviderAvailabilityFactory()
        original_updated_at = availability.updated_at

        availability.name = "Updated availability"
        availability.save()

        assert availability.updated_at >= original_updated_at

    def test_created_at_and_updated_at_are_populated(self):
        availability = PaymentProviderAvailabilityFactory()

        assert availability.created_at is not None
        assert availability.updated_at is not None

    def test_save_persists_metadata(self):
        metadata = {
            "region": "africa",
            "provider_status": "operational",
            "checks": ["api", "connectivity"],
        }
        availability = PaymentProviderAvailabilityFactory(
            metadata=metadata,
        )

        availability.refresh_from_db()

        assert availability.metadata == metadata


class TestPaymentProviderAvailabilityValidation:
    def test_rejects_percentage_below_zero(self):
        availability = PaymentProviderAvailabilityFactory.build(
            availability_percentage=Decimal("-0.01"),
        )

        with pytest.raises(ValidationError) as exc_info:
            availability.full_clean()

        assert "availability_percentage" in exc_info.value.message_dict

    def test_rejects_percentage_above_one_hundred(self):
        availability = PaymentProviderAvailabilityFactory.build(
            availability_percentage=Decimal("100.01"),
        )

        with pytest.raises(ValidationError) as exc_info:
            availability.full_clean()

        assert "availability_percentage" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "percentage",
        [
            Decimal("0.00"),
            Decimal("0.01"),
            Decimal("50.00"),
            Decimal("99.99"),
            Decimal("100.00"),
        ],
    )
    def test_accepts_percentage_within_valid_range(self, percentage):
        availability = PaymentProviderAvailabilityFactory.build(
            availability_percentage=percentage,
        )

        availability.full_clean()

        assert availability.availability_percentage == percentage

    def test_accepts_null_availability_percentage(self):
        availability = PaymentProviderAvailabilityFactory(
            availability_percentage=None,
        )

        assert availability.availability_percentage is None

    def test_rejects_non_dictionary_metadata(self):
        availability = PaymentProviderAvailabilityFactory.build(
            metadata=["invalid", "metadata"],
        )

        with pytest.raises(ValidationError) as exc_info:
            availability.clean()

        assert "metadata" in exc_info.value.message_dict

    def test_clean_normalizes_none_metadata(self):
        availability = PaymentProviderAvailabilityFactory.build(
            metadata=None,
        )

        availability.clean()

        assert availability.metadata == {}

    def test_rejects_end_time_before_start_time(self):
        start = timezone.now()
        availability = PaymentProviderAvailabilityFactory.build(
            started_at=start,
            ended_at=start - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            availability.clean()

        assert "ended_at" in exc_info.value.message_dict

    def test_accepts_end_time_equal_to_start_time(self):
        timestamp = timezone.now()
        availability = PaymentProviderAvailabilityFactory.build(
            started_at=timestamp,
            ended_at=timestamp,
        )

        availability.clean()

    def test_accepts_end_time_after_start_time(self):
        start = timezone.now()
        availability = PaymentProviderAvailabilityFactory.build(
            started_at=start,
            ended_at=start + timedelta(seconds=1),
        )

        availability.clean()

    def test_rejects_next_check_before_checked_at(self):
        checked_at = timezone.now()
        availability = PaymentProviderAvailabilityFactory.build(
            checked_at=checked_at,
            next_check_at=checked_at - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            availability.clean()

        assert "next_check_at" in exc_info.value.message_dict

    def test_accepts_next_check_equal_to_checked_at(self):
        timestamp = timezone.now()
        availability = PaymentProviderAvailabilityFactory.build(
            checked_at=timestamp,
            next_check_at=timestamp,
        )

        availability.clean()

    def test_accepts_next_check_after_checked_at(self):
        checked_at = timezone.now()
        availability = PaymentProviderAvailabilityFactory.build(
            checked_at=checked_at,
            next_check_at=checked_at + timedelta(minutes=5),
        )

        availability.clean()

    def test_clean_rejects_available_status_with_false_availability_flag(self):
        availability = PaymentProviderAvailabilityFactory.build(
            status=PaymentProviderAvailability.Status.AVAILABLE,
            is_available=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            availability.clean()

        assert "is_available" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "status",
        [
            PaymentProviderAvailability.Status.UNAVAILABLE,
            PaymentProviderAvailability.Status.MAINTENANCE,
        ],
    )
    def test_clean_rejects_unavailable_status_with_true_availability_flag(
        self,
        status,
    ):
        availability = PaymentProviderAvailabilityFactory.build(
            status=status,
            is_available=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            availability.clean()

        assert "is_available" in exc_info.value.message_dict

    def test_clean_accepts_available_status_with_true_availability_flag(self):
        availability = PaymentProviderAvailabilityFactory.build(
            status=PaymentProviderAvailability.Status.AVAILABLE,
            is_available=True,
        )

        availability.clean()

    def test_clean_accepts_unavailable_status_with_false_availability_flag(self):
        availability = PaymentProviderAvailabilityFactory.build(
            status=PaymentProviderAvailability.Status.UNAVAILABLE,
            is_available=False,
        )

        availability.clean()

    def test_rejects_negative_uptime_duration(self):
        availability = PaymentProviderAvailabilityFactory.build(
            uptime_duration_seconds=-1,
        )

        with pytest.raises(ValidationError) as exc_info:
            availability.full_clean()

        assert "uptime_duration_seconds" in exc_info.value.message_dict

    def test_rejects_negative_downtime_duration(self):
        availability = PaymentProviderAvailabilityFactory.build(
            downtime_duration_seconds=-1,
        )

        with pytest.raises(ValidationError) as exc_info:
            availability.full_clean()

        assert "downtime_duration_seconds" in exc_info.value.message_dict


class TestPaymentProviderAvailabilityProperties:
    def test_is_current_for_active_current_record_without_end_time(self):
        availability = PaymentProviderAvailabilityFactory(
            availability_type=PaymentProviderAvailability.AvailabilityType.CURRENT,
            is_active=True,
            ended_at=None,
        )

        assert availability.is_current is True

    def test_is_not_current_for_inactive_record(self):
        availability = PaymentProviderAvailabilityFactory(
            availability_type=PaymentProviderAvailability.AvailabilityType.CURRENT,
            is_active=False,
            ended_at=None,
        )

        assert availability.is_current is False

    def test_is_not_current_for_record_with_end_time(self):
        started_at = timezone.now()
        availability = PaymentProviderAvailabilityFactory(
            availability_type=PaymentProviderAvailability.AvailabilityType.CURRENT,
            started_at=started_at,
            ended_at=started_at + timedelta(minutes=5),
        )

        assert availability.is_current is False

    @pytest.mark.parametrize(
        "availability_type",
        [
            PaymentProviderAvailability.AvailabilityType.HISTORICAL,
            PaymentProviderAvailability.AvailabilityType.SCHEDULED,
            PaymentProviderAvailability.AvailabilityType.INCIDENT,
        ],
    )
    def test_is_not_current_for_non_current_availability_types(
        self,
        availability_type,
    ):
        availability = PaymentProviderAvailabilityFactory(
            availability_type=availability_type,
            is_active=True,
            ended_at=None,
        )

        assert availability.is_current is False

    def test_is_resolved_when_end_time_exists(self):
        started_at = timezone.now()
        availability = PaymentProviderAvailabilityFactory(
            started_at=started_at,
            ended_at=started_at + timedelta(minutes=5),
        )

        assert availability.is_resolved is True

    def test_is_not_resolved_without_end_time(self):
        availability = PaymentProviderAvailabilityFactory(ended_at=None)

        assert availability.is_resolved is False

    def test_duration_seconds_is_none_without_start_time(self):
        availability = PaymentProviderAvailabilityFactory(
            started_at=None,
            ended_at=None,
        )

        assert availability.duration_seconds is None

    def test_duration_seconds_uses_end_time_when_resolved(self):
        started_at = timezone.now()
        ended_at = started_at + timedelta(seconds=125)
        availability = PaymentProviderAvailabilityFactory(
            started_at=started_at,
            ended_at=ended_at,
        )

        assert availability.duration_seconds == 125

    def test_duration_seconds_uses_current_time_when_unresolved(self):
        started_at = timezone.now() - timedelta(seconds=30)
        availability = PaymentProviderAvailabilityFactory(
            started_at=started_at,
            ended_at=None,
        )

        duration = availability.duration_seconds

        assert duration >= 30
        assert duration <= 31

    def test_duration_seconds_never_returns_negative_value(self):
        timestamp = timezone.now()
        availability = PaymentProviderAvailabilityFactory.build(
            started_at=timestamp,
            ended_at=timestamp,
        )

        assert availability.duration_seconds == 0

    def test_is_degraded_for_degraded_status(self):
        availability = PaymentProviderAvailabilityFactory(
            status=PaymentProviderAvailability.Status.DEGRADED,
        )

        assert availability.is_degraded is True

    def test_is_not_degraded_for_other_statuses(self):
        availability = PaymentProviderAvailabilityFactory(
            status=PaymentProviderAvailability.Status.AVAILABLE,
        )

        assert availability.is_degraded is False

    def test_is_fully_available_for_available_status_and_flag(self):
        availability = PaymentProviderAvailabilityFactory(
            status=PaymentProviderAvailability.Status.AVAILABLE,
            is_available=True,
        )

        assert availability.is_fully_available is True

    def test_is_not_fully_available_for_partially_available_status(self):
        availability = PaymentProviderAvailabilityFactory(
            status=PaymentProviderAvailability.Status.PARTIALLY_AVAILABLE,
            is_available=False,
        )

        assert availability.is_fully_available is False

    def test_is_not_fully_available_for_available_flag_with_other_status(self):
        availability = PaymentProviderAvailabilityFactory(
            status=PaymentProviderAvailability.Status.DEGRADED,
            is_available=True,
        )

        assert availability.is_fully_available is False


class TestPaymentProviderAvailabilityQueryBehavior:
    def test_default_ordering_is_newest_checked_at_first(self):
        provider = PaymentProviderAvailabilityFactory().provider
        older = PaymentProviderAvailabilityFactory(
            provider=provider,
            checked_at=timezone.now() - timedelta(hours=2),
        )
        newer = PaymentProviderAvailabilityFactory(
            provider=provider,
            checked_at=timezone.now() - timedelta(hours=1),
        )

        records = list(PaymentProviderAvailability.objects.filter(provider=provider))

        assert records.index(newer) < records.index(older)

    def test_records_can_be_filtered_by_provider(self):
        first = PaymentProviderAvailabilityFactory()
        second = PaymentProviderAvailabilityFactory()

        records = PaymentProviderAvailability.objects.filter(
            provider=first.provider,
        )

        assert first in records
        assert second not in records

    def test_records_can_be_filtered_by_status(self):
        available = PaymentProviderAvailabilityFactory(available=True)
        unavailable = PaymentProviderAvailabilityFactory(unavailable=True)

        records = PaymentProviderAvailability.objects.filter(
            status=PaymentProviderAvailability.Status.AVAILABLE,
        )

        assert available in records
        assert unavailable not in records

    def test_records_can_be_filtered_by_environment(self):
        live = PaymentProviderAvailabilityFactory(live=True)
        test = PaymentProviderAvailabilityFactory(test=True)

        records = PaymentProviderAvailability.objects.filter(
            environment=PaymentProviderAvailability.Environment.LIVE,
        )

        assert live in records
        assert test not in records

    def test_records_can_be_filtered_by_availability_type(self):
        historical = PaymentProviderAvailabilityFactory(historical=True)
        current = PaymentProviderAvailabilityFactory()

        records = PaymentProviderAvailability.objects.filter(
            availability_type=PaymentProviderAvailability.AvailabilityType.HISTORICAL,
        )

        assert historical in records
        assert current not in records

    def test_provider_cascade_deletes_availability_records(self):
        availability = PaymentProviderAvailabilityFactory()
        provider = availability.provider
        availability_id = availability.pk

        provider.delete()

        assert not PaymentProviderAvailability.objects.filter(
            pk=availability_id,
        ).exists()


class TestPaymentProviderAvailabilityDatabaseConstraints:
    def test_percentage_database_constraint_rejects_value_above_one_hundred(
        self,
    ):
        availability = PaymentProviderAvailabilityFactory(
            availability_percentage=Decimal("50.00"),
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderAvailability.objects.filter(
                    pk=availability.pk,
                ).update(
                    availability_percentage=Decimal("100.01"),
                )

    def test_percentage_database_constraint_rejects_negative_value(self):
        availability = PaymentProviderAvailabilityFactory(
            availability_percentage=Decimal("50.00"),
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderAvailability.objects.filter(
                    pk=availability.pk,
                ).update(
                    availability_percentage=Decimal("-0.01"),
                )

    def test_period_database_constraint_rejects_end_before_start(self):
        started_at = timezone.now()
        availability = PaymentProviderAvailabilityFactory(
            started_at=started_at,
            ended_at=started_at + timedelta(minutes=1),
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderAvailability.objects.filter(
                    pk=availability.pk,
                ).update(
                    ended_at=started_at - timedelta(seconds=1),
                )

    def test_next_check_database_constraint_rejects_time_before_checked_at(
        self,
    ):
        checked_at = timezone.now()
        availability = PaymentProviderAvailabilityFactory(
            checked_at=checked_at,
            next_check_at=checked_at + timedelta(minutes=5),
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderAvailability.objects.filter(
                    pk=availability.pk,
                ).update(
                    next_check_at=checked_at - timedelta(seconds=1),
                )