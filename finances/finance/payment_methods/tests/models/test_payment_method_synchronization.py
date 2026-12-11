from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_methods.models.audit_and_synchronization.payment_method_synchronization import (
    PaymentMethodSynchronization,
)
from core.finance.payment_methods.tests.factories.payment_method_synchronization_factory import (
    PaymentMethodSynchronizationFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentMethodSynchronizationCreation:
    def test_factory_creates_valid_synchronization(self):
        synchronization = PaymentMethodSynchronizationFactory()

        assert synchronization.pk is not None
        assert synchronization.payment_method_id is not None
        assert synchronization.provider_id is not None
        assert synchronization.provider_reference_id is None
        assert synchronization.status == PaymentMethodSynchronization.Status.PENDING
        assert synchronization.resource_type == (
            PaymentMethodSynchronization.ResourceType.PAYMENT_METHOD
        )
        assert synchronization.direction == (
            PaymentMethodSynchronization.Direction.BIDIRECTIONAL
        )
        assert synchronization.trigger == (
            PaymentMethodSynchronization.Trigger.AUTOMATIC
        )
        assert synchronization.is_enabled is True
        assert synchronization.attempt_count == 0
        assert synchronization.maximum_attempts == 5
        assert synchronization.provider_metadata == {}
        assert synchronization.synchronization_metadata == {}

    def test_factory_supports_field_overrides(self):
        synchronization = PaymentMethodSynchronizationFactory(
            status=PaymentMethodSynchronization.Status.QUEUED,
            direction=PaymentMethodSynchronization.Direction.OUTBOUND,
            trigger=PaymentMethodSynchronization.Trigger.MANUAL,
            resource_type=PaymentMethodSynchronization.ResourceType.CUSTOMER,
            is_enabled=False,
            attempt_count=2,
            maximum_attempts=4,
            synchronization_metadata={"source": "test"},
        )

        assert synchronization.status == PaymentMethodSynchronization.Status.QUEUED
        assert synchronization.direction == PaymentMethodSynchronization.Direction.OUTBOUND
        assert synchronization.trigger == PaymentMethodSynchronization.Trigger.MANUAL
        assert synchronization.resource_type == PaymentMethodSynchronization.ResourceType.CUSTOMER
        assert synchronization.is_enabled is False
        assert synchronization.attempt_count == 2
        assert synchronization.maximum_attempts == 4
        assert synchronization.synchronization_metadata == {"source": "test"}

    def test_factory_creates_distinct_related_objects_by_default(self):
        first = PaymentMethodSynchronizationFactory()
        second = PaymentMethodSynchronizationFactory()

        assert first.payment_method_id != second.payment_method_id
        assert first.provider_id != second.provider_id

    def test_timestamps_are_populated_on_creation(self):
        synchronization = PaymentMethodSynchronizationFactory()

        assert synchronization.created_at is not None
        assert synchronization.updated_at is not None


class TestPaymentMethodSynchronizationStringRepresentation:
    def test_string_representation_contains_related_ids_and_status(self):
        synchronization = PaymentMethodSynchronizationFactory()

        assert str(synchronization) == (
            f"{synchronization.payment_method_id} synchronization with "
            f"{synchronization.provider_id} ({synchronization.status})"
        )


class TestPaymentMethodSynchronizationProperties:
    @pytest.mark.parametrize(
        "status",
        [
            PaymentMethodSynchronization.Status.SUCCEEDED,
            PaymentMethodSynchronization.Status.FAILED,
            PaymentMethodSynchronization.Status.PARTIALLY_SUCCEEDED,
            PaymentMethodSynchronization.Status.CANCELLED,
            PaymentMethodSynchronization.Status.DISABLED,
        ],
    )
    def test_is_terminal_for_terminal_statuses(self, status):
        synchronization = PaymentMethodSynchronizationFactory.build(
            status=status
        )

        assert synchronization.is_terminal is True

    @pytest.mark.parametrize(
        "status",
        [
            PaymentMethodSynchronization.Status.PENDING,
            PaymentMethodSynchronization.Status.QUEUED,
            PaymentMethodSynchronization.Status.IN_PROGRESS,
        ],
    )
    def test_is_not_terminal_for_nonterminal_statuses(self, status):
        synchronization = PaymentMethodSynchronizationFactory.build(
            status=status
        )

        assert synchronization.is_terminal is False

    @pytest.mark.parametrize(
        "status",
        [
            PaymentMethodSynchronization.Status.PENDING,
            PaymentMethodSynchronization.Status.QUEUED,
            PaymentMethodSynchronization.Status.IN_PROGRESS,
            PaymentMethodSynchronization.Status.FAILED,
            PaymentMethodSynchronization.Status.PARTIALLY_SUCCEEDED,
        ],
    )
    def test_can_retry_for_retryable_statuses(self, status):
        synchronization = PaymentMethodSynchronizationFactory.build(
            status=status,
            is_enabled=True,
            attempt_count=1,
            maximum_attempts=5,
        )

        assert synchronization.can_retry is True

    @pytest.mark.parametrize(
        "status",
        [
            PaymentMethodSynchronization.Status.SUCCEEDED,
            PaymentMethodSynchronization.Status.CANCELLED,
            PaymentMethodSynchronization.Status.DISABLED,
        ],
    )
    def test_cannot_retry_for_non_retryable_statuses(self, status):
        synchronization = PaymentMethodSynchronizationFactory.build(
            status=status,
            is_enabled=True,
            attempt_count=1,
            maximum_attempts=5,
        )

        assert synchronization.can_retry is False

    def test_cannot_retry_when_disabled(self):
        synchronization = PaymentMethodSynchronizationFactory.build(
            is_enabled=False,
            attempt_count=0,
            maximum_attempts=5,
        )

        assert synchronization.can_retry is False

    def test_cannot_retry_when_attempt_limit_is_reached(self):
        synchronization = PaymentMethodSynchronizationFactory.build(
            attempt_count=5,
            maximum_attempts=5,
        )

        assert synchronization.can_retry is False

    def test_has_attempts_remaining_when_below_limit(self):
        synchronization = PaymentMethodSynchronizationFactory.build(
            attempt_count=2,
            maximum_attempts=5,
        )

        assert synchronization.has_attempts_remaining is True

    def test_has_no_attempts_remaining_at_limit(self):
        synchronization = PaymentMethodSynchronizationFactory.build(
            attempt_count=5,
            maximum_attempts=5,
        )

        assert synchronization.has_attempts_remaining is False

    def test_is_due_for_retry_when_no_next_attempt_is_scheduled(self):
        synchronization = PaymentMethodSynchronizationFactory.build(
            status=PaymentMethodSynchronization.Status.FAILED,
            is_enabled=True,
            attempt_count=1,
            maximum_attempts=5,
            next_attempt_at=None,
        )

        assert synchronization.is_due_for_retry is True

    def test_is_due_for_retry_when_next_attempt_is_in_the_past(self):
        synchronization = PaymentMethodSynchronizationFactory.build(
            status=PaymentMethodSynchronization.Status.FAILED,
            is_enabled=True,
            attempt_count=1,
            maximum_attempts=5,
            next_attempt_at=timezone.now() - timedelta(minutes=1),
        )

        assert synchronization.is_due_for_retry is True

    def test_is_due_for_retry_when_next_attempt_is_now(self):
        now = timezone.now()
        synchronization = PaymentMethodSynchronizationFactory.build(
            status=PaymentMethodSynchronization.Status.FAILED,
            is_enabled=True,
            attempt_count=1,
            maximum_attempts=5,
            next_attempt_at=now,
        )

        with pytest.MonkeyPatch.context() as monkeypatch:
            monkeypatch.setattr(
                "core.finance.payment_methods.models.audit_and_synchronization.payment_method_synchronization.timezone.now",
                lambda: now,
            )
            assert synchronization.is_due_for_retry is True

    def test_is_not_due_for_retry_when_next_attempt_is_in_the_future(self):
        synchronization = PaymentMethodSynchronizationFactory.build(
            status=PaymentMethodSynchronization.Status.FAILED,
            is_enabled=True,
            attempt_count=1,
            maximum_attempts=5,
            next_attempt_at=timezone.now() + timedelta(hours=1),
        )

        assert synchronization.is_due_for_retry is False

    def test_is_not_due_for_retry_when_retry_is_not_permitted(self):
        synchronization = PaymentMethodSynchronizationFactory.build(
            status=PaymentMethodSynchronization.Status.SUCCEEDED,
            next_attempt_at=timezone.now() - timedelta(minutes=1),
        )

        assert synchronization.is_due_for_retry is False

    def test_is_successful_only_for_succeeded_status(self):
        synchronization = PaymentMethodSynchronizationFactory.build(
            status=PaymentMethodSynchronization.Status.SUCCEEDED
        )

        assert synchronization.is_successful is True

    def test_is_running_only_for_in_progress_status(self):
        synchronization = PaymentMethodSynchronizationFactory.build(
            status=PaymentMethodSynchronization.Status.IN_PROGRESS,
            started_at=timezone.now(),
        )

        assert synchronization.is_running is True

    def test_has_failed_only_for_failed_status(self):
        synchronization = PaymentMethodSynchronizationFactory.build(
            status=PaymentMethodSynchronization.Status.FAILED
        )

        assert synchronization.has_failed is True

    def test_has_error_when_error_code_is_present(self):
        synchronization = PaymentMethodSynchronizationFactory.build(
            last_error_code="PROVIDER_UNAVAILABLE"
        )

        assert synchronization.has_error is True

    def test_has_error_when_error_message_is_present(self):
        synchronization = PaymentMethodSynchronizationFactory.build(
            last_error_message="Provider request failed."
        )

        assert synchronization.has_error is True

    def test_has_no_error_when_error_fields_are_empty(self):
        synchronization = PaymentMethodSynchronizationFactory.build()

        assert synchronization.has_error is False

    def test_has_provider_metadata_when_metadata_is_not_empty(self):
        synchronization = PaymentMethodSynchronizationFactory.build(
            provider_metadata={"provider_status": "active"}
        )

        assert synchronization.has_provider_metadata is True

    def test_has_no_provider_metadata_when_metadata_is_empty(self):
        synchronization = PaymentMethodSynchronizationFactory.build(
            provider_metadata={}
        )

        assert synchronization.has_provider_metadata is False

    def test_has_synchronization_metadata_when_metadata_is_not_empty(self):
        synchronization = PaymentMethodSynchronizationFactory.build(
            synchronization_metadata={"source": "webhook"}
        )

        assert synchronization.has_synchronization_metadata is True

    def test_has_no_synchronization_metadata_when_metadata_is_empty(self):
        synchronization = PaymentMethodSynchronizationFactory.build(
            synchronization_metadata={}
        )

        assert synchronization.has_synchronization_metadata is False


class TestPaymentMethodSynchronizationValidation:
    def test_save_normalizes_choice_fields(self):
        synchronization = PaymentMethodSynchronizationFactory.build(
            status=" pending ",
            direction=" outbound ",
            trigger=" manual ",
            resource_type=" customer ",
        )

        synchronization.save()

        assert synchronization.status == PaymentMethodSynchronization.Status.PENDING
        assert synchronization.direction == PaymentMethodSynchronization.Direction.OUTBOUND
        assert synchronization.trigger == PaymentMethodSynchronization.Trigger.MANUAL
        assert synchronization.resource_type == PaymentMethodSynchronization.ResourceType.CUSTOMER

    def test_save_strips_text_fields(self):
        synchronization = PaymentMethodSynchronizationFactory.build(
            synchronization_key="  sync-key  ",
            provider_resource_reference="  provider-resource  ",
            last_error_code="  PROVIDER_ERROR  ",
            last_error_message="  Provider failed.  ",
        )

        synchronization.save()

        assert synchronization.synchronization_key == "sync-key"
        assert synchronization.provider_resource_reference == "provider-resource"
        assert synchronization.last_error_code == "PROVIDER_ERROR"
        assert synchronization.last_error_message == "Provider failed."

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("status", "UNKNOWN"),
            ("direction", "SIDEWAYS"),
            ("trigger", "UNSUPPORTED"),
            ("resource_type", "UNSUPPORTED"),
        ],
    )
    def test_rejects_invalid_choice_values(self, field, value):
        synchronization = PaymentMethodSynchronizationFactory.build()
        setattr(synchronization, field, value)

        with pytest.raises(ValidationError) as exc_info:
            synchronization.full_clean()

        assert field in exc_info.value.message_dict

    def test_rejects_attempt_count_above_maximum(self):
        synchronization = PaymentMethodSynchronizationFactory.build(
            attempt_count=6,
            maximum_attempts=5,
        )

        with pytest.raises(ValidationError) as exc_info:
            synchronization.full_clean()

        assert "attempt_count" in exc_info.value.message_dict

    def test_rejects_zero_maximum_attempts(self):
        synchronization = PaymentMethodSynchronizationFactory.build(
            maximum_attempts=0,
        )

        with pytest.raises(ValidationError) as exc_info:
            synchronization.full_clean()

        assert "maximum_attempts" in exc_info.value.message_dict

    def test_rejects_in_progress_without_start_timestamp(self):
        synchronization = PaymentMethodSynchronizationFactory.build(
            status=PaymentMethodSynchronization.Status.IN_PROGRESS,
            started_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            synchronization.full_clean()

        assert "started_at" in exc_info.value.message_dict

    def test_rejects_in_progress_with_completion_timestamp(self):
        attempted_at = timezone.now()
        synchronization = PaymentMethodSynchronizationFactory.build(
            status=PaymentMethodSynchronization.Status.IN_PROGRESS,
            last_attempted_at=attempted_at,
            started_at=attempted_at + timedelta(seconds=1),
            completed_at=attempted_at + timedelta(minutes=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            synchronization.full_clean()

        assert "completed_at" in exc_info.value.message_dict

    def test_rejects_terminal_operation_without_completion_timestamp(self):
        attempted_at = timezone.now()
        synchronization = PaymentMethodSynchronizationFactory.build(
            status=PaymentMethodSynchronization.Status.SUCCEEDED,
            last_attempted_at=attempted_at,
            started_at=attempted_at + timedelta(seconds=1),
            completed_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            synchronization.full_clean()

        assert "completed_at" in exc_info.value.message_dict

    def test_disabled_status_does_not_require_completion_timestamp(self):
        attempted_at = timezone.now()
        synchronization = PaymentMethodSynchronizationFactory.build(
            status=PaymentMethodSynchronization.Status.DISABLED,
            last_attempted_at=attempted_at,
            started_at=attempted_at + timedelta(seconds=1),
            completed_at=None,
        )

        synchronization.full_clean()

    def test_rejects_start_before_last_attempt(self):
        attempted_at = timezone.now()
        synchronization = PaymentMethodSynchronizationFactory.build(
            status=PaymentMethodSynchronization.Status.IN_PROGRESS,
            last_attempted_at=attempted_at,
            started_at=attempted_at - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            synchronization.full_clean()

        assert "started_at" in exc_info.value.message_dict

    def test_rejects_completion_before_start(self):
        started_at = timezone.now()
        synchronization = PaymentMethodSynchronizationFactory.build(
            status=PaymentMethodSynchronization.Status.SUCCEEDED,
            last_attempted_at=started_at - timedelta(minutes=1),
            started_at=started_at,
            completed_at=started_at - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            synchronization.full_clean()

        assert "completed_at" in exc_info.value.message_dict

    def test_rejects_last_success_after_last_attempt(self):
        attempted_at = timezone.now()
        synchronization = PaymentMethodSynchronizationFactory.build(
            last_attempted_at=attempted_at,
            last_succeeded_at=attempted_at + timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            synchronization.full_clean()

        assert "last_succeeded_at" in exc_info.value.message_dict

    def test_rejects_next_attempt_before_completion(self):
        completed_at = timezone.now()
        synchronization = PaymentMethodSynchronizationFactory.build(
            status=PaymentMethodSynchronization.Status.SUCCEEDED,
            last_attempted_at=completed_at - timedelta(minutes=2),
            started_at=completed_at - timedelta(minutes=1),
            completed_at=completed_at,
            next_attempt_at=completed_at - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            synchronization.full_clean()

        assert "next_attempt_at" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "metadata",
        [
            None,
            [],
            "not-a-dictionary",
            123,
        ],
    )
    def test_rejects_non_dictionary_provider_metadata(self, metadata):
        synchronization = PaymentMethodSynchronizationFactory.build(
            provider_metadata=metadata
        )

        with pytest.raises(ValidationError) as exc_info:
            synchronization.full_clean()

        assert "provider_metadata" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "metadata",
        [
            None,
            [],
            "not-a-dictionary",
            123,
        ],
    )
    def test_rejects_non_dictionary_synchronization_metadata(self, metadata):
        synchronization = PaymentMethodSynchronizationFactory.build(
            synchronization_metadata=metadata
        )

        with pytest.raises(ValidationError) as exc_info:
            synchronization.full_clean()

        assert (
            "synchronization_metadata" in exc_info.value.message_dict
            or "provider_metadata" in exc_info.value.message_dict
        )

    @pytest.mark.parametrize(
        "sensitive_key",
        [
            "access_token",
            "account_number",
            "api_key",
            "authorization",
            "bank_account",
            "card_number",
            "client_secret",
            "credentials",
            "cvv",
            "iban",
            "otp",
            "password",
            "pin",
            "private_key",
            "refresh_token",
            "routing_number",
            "secret",
            "token",
        ],
    )
    def test_rejects_sensitive_provider_metadata_keys(self, sensitive_key):
        synchronization = PaymentMethodSynchronizationFactory.build(
            provider_metadata={sensitive_key: "sensitive-value"}
        )

        with pytest.raises(ValidationError) as exc_info:
            synchronization.full_clean()

        assert "provider_metadata" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "sensitive_key",
        [
            "access_token",
            "api-key",
            "client secret",
            "password",
            "refresh_token",
            "private_key",
        ],
    )
    def test_rejects_sensitive_nested_synchronization_metadata(self, sensitive_key):
        synchronization = PaymentMethodSynchronizationFactory.build(
            synchronization_metadata={
                "configuration": {
                    "credentials": [
                        {"name": "safe"},
                        {sensitive_key: "sensitive-value"},
                    ]
                }
            }
        )

        with pytest.raises(ValidationError):
            synchronization.full_clean()

    def test_accepts_safe_nested_metadata(self):
        synchronization = PaymentMethodSynchronizationFactory.build(
            provider_metadata={
                "provider_status": "active",
                "response": {"code": "200", "message": "accepted"},
            },
            synchronization_metadata={
                "source": "webhook",
                "options": ["customer", "payment_method"],
            },
        )

        synchronization.full_clean()

    def test_save_runs_full_clean(self):
        synchronization = PaymentMethodSynchronizationFactory.build(
            maximum_attempts=0
        )

        with pytest.raises(ValidationError):
            synchronization.save()


class TestPaymentMethodSynchronizationDatabaseBehavior:
    def test_persists_and_retrieves_synchronization(self):
        synchronization = PaymentMethodSynchronizationFactory()

        retrieved = PaymentMethodSynchronization.objects.get(
            pk=synchronization.pk
        )

        assert retrieved.payment_method_id == synchronization.payment_method_id
        assert retrieved.provider_id == synchronization.provider_id
        assert retrieved.status == synchronization.status

    def test_unique_constraint_prevents_duplicate_relationship_configuration(self):
        first = PaymentMethodSynchronizationFactory()
        second = PaymentMethodSynchronizationFactory.build(
            payment_method=first.payment_method,
            provider=first.provider,
            resource_type=first.resource_type,
            direction=first.direction,
        )

        with pytest.raises(ValidationError):
            second.save()

    def test_same_relationship_allows_different_resource_types(self):
        first = PaymentMethodSynchronizationFactory()
        second = PaymentMethodSynchronizationFactory(
            payment_method=first.payment_method,
            provider=first.provider,
            resource_type=PaymentMethodSynchronization.ResourceType.CUSTOMER,
            direction=first.direction,
        )

        assert first.pk != second.pk
        assert first.payment_method_id == second.payment_method_id
        assert first.provider_id == second.provider_id

    def test_same_relationship_allows_different_directions(self):
        first = PaymentMethodSynchronizationFactory()
        second = PaymentMethodSynchronizationFactory(
            payment_method=first.payment_method,
            provider=first.provider,
            resource_type=first.resource_type,
            direction=PaymentMethodSynchronization.Direction.OUTBOUND,
        )

        assert first.pk != second.pk
        assert first.payment_method_id == second.payment_method_id
        assert first.provider_id == second.provider_id

    def test_model_ordering_uses_updated_at_then_id_descending(self):
        first = PaymentMethodSynchronizationFactory()
        second = PaymentMethodSynchronizationFactory()

        first.updated_at = timezone.now() - timedelta(minutes=2)
        first.save(update_fields=["updated_at"])

        second.updated_at = timezone.now()
        second.save(update_fields=["updated_at"])

        records = list(PaymentMethodSynchronization.objects.all())

        assert records.index(second) < records.index(first)

    def test_created_at_is_not_changed_by_regular_update(self):
        synchronization = PaymentMethodSynchronizationFactory()
        original_created_at = synchronization.created_at

        synchronization.last_error_code = "TEMPORARY_ERROR"
        synchronization.save()

        synchronization.refresh_from_db()

        assert synchronization.created_at == original_created_at
        assert synchronization.last_error_code == "TEMPORARY_ERROR"

    def test_updated_at_changes_after_save(self):
        synchronization = PaymentMethodSynchronizationFactory()
        original_updated_at = synchronization.updated_at

        synchronization.last_error_code = "UPDATED_ERROR"
        synchronization.save()

        synchronization.refresh_from_db()

        assert synchronization.updated_at >= original_updated_at

    def test_database_check_constraint_rejects_attempts_above_limit(self):
        synchronization = PaymentMethodSynchronizationFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentMethodSynchronization.objects.filter(
                    pk=synchronization.pk
                ).update(
                    attempt_count=6,
                    maximum_attempts=5,
                )

    def test_database_check_constraint_rejects_zero_maximum_attempts(self):
        synchronization = PaymentMethodSynchronizationFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentMethodSynchronization.objects.filter(
                    pk=synchronization.pk
                ).update(maximum_attempts=0)

    def test_database_check_constraint_requires_attempt_timestamp_for_start(self):
        synchronization = PaymentMethodSynchronizationFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentMethodSynchronization.objects.filter(
                    pk=synchronization.pk
                ).update(started_at=timezone.now())

    def test_database_check_constraint_requires_start_timestamp_for_completion(self):
        synchronization = PaymentMethodSynchronizationFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentMethodSynchronization.objects.filter(
                    pk=synchronization.pk
                ).update(completed_at=timezone.now())