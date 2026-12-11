Pythonfrom datetime import timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_methods.models.audit_and_synchronization.payment_method_synchronization_log import (
    PaymentMethodSynchronizationLog,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def synchronization():
    """Provide a relationship object for non-persistence model tests."""
    return SimpleNamespace(pk=uuid4())


@pytest.fixture
def log_instance(synchronization):
    """Build a valid, unsaved synchronization log instance."""
    now = timezone.now()
    return PaymentMethodSynchronizationLog(
        synchronization=synchronization,
        event_type=PaymentMethodSynchronizationLog.EventType.CREATED,
        occurred_at=now,
    )


class TestPaymentMethodSynchronizationLogChoices:
    def test_all_event_types_are_declared(self):
        assert {
            value
            for value, _label in PaymentMethodSynchronizationLog.EventType.choices
        } == {
            "CREATED",
            "QUEUED",
            "STARTED",
            "REQUEST_SENT",
            "RESPONSE_RECEIVED",
            "SUCCEEDED",
            "FAILED",
            "PARTIALLY_SUCCEEDED",
            "RETRY_SCHEDULED",
            "RETRY_STARTED",
            "CANCELLED",
            "DISABLED",
            "RE_ENABLED",
            "STATUS_CHANGED",
            "CONFIGURATION_CHANGED",
            "WEBHOOK_RECEIVED",
            "RECONCILIATION",
            "OTHER",
        }

    @pytest.mark.parametrize(
        "field,valid_value",
        [
            ("event_type", PaymentMethodSynchronizationLog.EventType.CREATED),
            ("outcome", PaymentMethodSynchronizationLog.Outcome.SUCCESS),
            ("severity", PaymentMethodSynchronizationLog.Severity.WARNING),
            ("status", PaymentMethodSynchronizationLog.Status.QUEUED),
            ("previous_status", PaymentMethodSynchronizationLog.Status.PENDING),
            ("direction", PaymentMethodSynchronizationLog.Direction.OUTBOUND),
            ("trigger", PaymentMethodSynchronizationLog.Trigger.MANUAL),
            ("actor_type", PaymentMethodSynchronizationLog.ActorType.USER),
        ],
    )
    def test_valid_choice_values_pass_clean(self, log_instance, field, valid_value):
        setattr(log_instance, field, valid_value)

        log_instance.clean()

    @pytest.mark.parametrize(
        "field",
        [
            "event_type",
            "outcome",
            "severity",
            "status",
            "previous_status",
            "direction",
            "trigger",
            "actor_type",
        ],
    )
    def test_invalid_choice_values_fail_clean(self, log_instance, field):
        setattr(log_instance, field, "NOT_A_VALID_CHOICE")

        with pytest.raises(ValidationError) as exc_info:
            log_instance.clean()

        assert field in exc_info.value.message_dict


class TestPaymentMethodSynchronizationLogDefaults:
    def test_model_field_defaults(self, log_instance):
        assert log_instance.outcome == PaymentMethodSynchronizationLog.Outcome.UNKNOWN
        assert log_instance.severity == PaymentMethodSynchronizationLog.Severity.INFO
        assert log_instance.actor_type == PaymentMethodSynchronizationLog.ActorType.SYSTEM
        assert log_instance.attempt_number == 0
        assert log_instance.request_summary == {}
        assert log_instance.response_summary == {}
        assert log_instance.event_metadata == {}

    def test_uuid_primary_key_is_generated(self, log_instance):
        assert log_instance.pk is not None

    def test_default_occurred_at_is_generated(self):
        instance = PaymentMethodSynchronizationLog(
            synchronization=SimpleNamespace(pk=uuid4()),
            event_type=PaymentMethodSynchronizationLog.EventType.CREATED,
        )

        assert instance.occurred_at is not None


class TestPaymentMethodSynchronizationLogNormalization:
    def test_string_fields_are_stripped(self, log_instance):
        log_instance.event_key = "  event-key  "
        log_instance.correlation_id = "  correlation-id  "
        log_instance.idempotency_key = "  idempotency-key  "
        log_instance.provider_event_reference = "  provider-reference  "
        log_instance.actor_reference = "  actor-reference  "
        log_instance.source = "  payment-service  "
        log_instance.operation = "  synchronize  "
        log_instance.message = "  synchronization started  "
        log_instance.error_code = "  provider-error  "
        log_instance.error_message = "  sanitized error  "

        log_instance.clean()

        assert log_instance.event_key == "event-key"
        assert log_instance.correlation_id == "correlation-id"
        assert log_instance.idempotency_key == "idempotency-key"
        assert log_instance.provider_event_reference == "provider-reference"
        assert log_instance.actor_reference == "actor-reference"
        assert log_instance.source == "payment-service"
        assert log_instance.operation == "synchronize"
        assert log_instance.message == "synchronization started"
        assert log_instance.error_code == "provider-error"
        assert log_instance.error_message == "sanitized error"

    def test_choice_fields_are_stripped_and_uppercased(self, log_instance):
        log_instance.event_type = " created "
        log_instance.outcome = " unknown "
        log_instance.severity = " info "
        log_instance.actor_type = " system "

        log_instance.clean()

        assert log_instance.event_type == "CREATED"
        assert log_instance.outcome == "UNKNOWN"
        assert log_instance.severity == "INFO"
        assert log_instance.actor_type == "SYSTEM"


class TestPaymentMethodSynchronizationLogAttemptValidation:
    @pytest.mark.parametrize(
        "event_type",
        [
            PaymentMethodSynchronizationLog.EventType.STARTED,
            PaymentMethodSynchronizationLog.EventType.RETRY_STARTED,
            PaymentMethodSynchronizationLog.EventType.SUCCEEDED,
            PaymentMethodSynchronizationLog.EventType.FAILED,
            PaymentMethodSynchronizationLog.EventType.PARTIALLY_SUCCEEDED,
        ],
    )
    def test_attempt_events_require_positive_attempt_number(
        self,
        log_instance,
        event_type,
    ):
        log_instance.event_type = event_type
        log_instance.attempt_number = 0

        with pytest.raises(ValidationError) as exc_info:
            log_instance.clean()

        assert "attempt_number" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "event_type",
        [
            PaymentMethodSynchronizationLog.EventType.STARTED,
            PaymentMethodSynchronizationLog.EventType.RETRY_STARTED,
            PaymentMethodSynchronizationLog.EventType.SUCCEEDED,
            PaymentMethodSynchronizationLog.EventType.FAILED,
            PaymentMethodSynchronizationLog.EventType.PARTIALLY_SUCCEEDED,
        ],
    )
    def test_attempt_events_accept_positive_attempt_number(
        self,
        log_instance,
        event_type,
    ):
        log_instance.event_type = event_type
        log_instance.attempt_number = 1

        if event_type == PaymentMethodSynchronizationLog.EventType.FAILED:
            log_instance.error_code = "SYNC_FAILED"

        log_instance.clean()

    def test_non_attempt_event_accepts_zero_attempt_number(self, log_instance):
        log_instance.event_type = PaymentMethodSynchronizationLog.EventType.CREATED
        log_instance.attempt_number = 0

        log_instance.clean()


class TestPaymentMethodSynchronizationLogOutcomeValidation:
    def test_failure_outcome_requires_error_details(self, log_instance):
        log_instance.outcome = PaymentMethodSynchronizationLog.Outcome.FAILURE

        with pytest.raises(ValidationError) as exc_info:
            log_instance.clean()

        assert "error_message" in exc_info.value.message_dict

    def test_failure_outcome_accepts_error_code(self, log_instance):
        log_instance.outcome = PaymentMethodSynchronizationLog.Outcome.FAILURE
        log_instance.error_code = "PROVIDER_ERROR"

        log_instance.clean()

    def test_failure_outcome_accepts_error_message(self, log_instance):
        log_instance.outcome = PaymentMethodSynchronizationLog.Outcome.FAILURE
        log_instance.error_message = "The provider rejected the request."

        log_instance.clean()

    def test_status_changed_event_requires_different_statuses(self, log_instance):
        log_instance.event_type = (
            PaymentMethodSynchronizationLog.EventType.STATUS_CHANGED
        )
        log_instance.previous_status = PaymentMethodSynchronizationLog.Status.PENDING
        log_instance.status = PaymentMethodSynchronizationLog.Status.PENDING

        with pytest.raises(ValidationError) as exc_info:
            log_instance.clean()

        assert "status" in exc_info.value.message_dict

    def test_status_changed_event_accepts_different_statuses(self, log_instance):
        log_instance.event_type = (
            PaymentMethodSynchronizationLog.EventType.STATUS_CHANGED
        )
        log_instance.previous_status = PaymentMethodSynchronizationLog.Status.PENDING
        log_instance.status = PaymentMethodSynchronizationLog.Status.IN_PROGRESS

        log_instance.clean()


class TestPaymentMethodSynchronizationLogTimestampValidation:
    def test_completion_cannot_precede_start(self, log_instance):
        now = timezone.now()
        log_instance.started_at = now
        log_instance.completed_at = now - timedelta(seconds=1)
        log_instance.occurred_at = now + timedelta(seconds=1)

        with pytest.raises(ValidationError) as exc_info:
            log_instance.clean()

        assert "completed_at" in exc_info.value.message_dict

    def test_start_cannot_follow_event_occurrence(self, log_instance):
        now = timezone.now()
        log_instance.started_at = now + timedelta(seconds=2)
        log_instance.occurred_at = now

        with pytest.raises(ValidationError) as exc_info:
            log_instance.clean()

        assert "started_at" in exc_info.value.message_dict

    def test_completion_cannot_follow_event_occurrence(self, log_instance):
        now = timezone.now()
        log_instance.started_at = now
        log_instance.completed_at = now + timedelta(seconds=2)
        log_instance.occurred_at = now + timedelta(seconds=1)

        with pytest.raises(ValidationError) as exc_info:
            log_instance.clean()

        assert "completed_at" in exc_info.value.message_dict

    def test_valid_operation_timestamps_pass(self, log_instance):
        now = timezone.now()
        log_instance.started_at = now
        log_instance.completed_at = now + timedelta(seconds=1)
        log_instance.occurred_at = now + timedelta(seconds=1)

        log_instance.clean()


class TestPaymentMethodSynchronizationLogMetadataValidation:
    @pytest.mark.parametrize(
        "field",
        [
            "request_summary",
            "response_summary",
            "event_metadata",
        ],
    )
    def test_metadata_fields_must_be_dictionaries(self, log_instance, field):
        setattr(log_instance, field, ["not", "a", "dictionary"])

        with pytest.raises(ValidationError) as exc_info:
            log_instance.clean()

        assert field in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "field",
        [
            "request_summary",
            "response_summary",
            "event_metadata",
        ],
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
            "cvc",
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
    def test_sensitive_metadata_keys_are_rejected(
        self,
        log_instance,
        field,
        sensitive_key,
    ):
        setattr(log_instance, field, {sensitive_key: "sensitive-value"})

        with pytest.raises(ValidationError) as exc_info:
            log_instance.clean()

        assert field in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "metadata",
        [
            {"request": {"authorization": "Bearer secret"}},
            {"items": [{"card_number": "4111111111111111"}]},
            {"provider": {"credentials": {"username": "example"}}},
            {"access-token": "secret"},
            {"client secret": "secret"},
            {"nested": {"refresh_token": "secret"}},
            {"user_pin": "1234"},
            {"verification_otp": "123456"},
        ],
    )
    def test_nested_and_normalized_sensitive_keys_are_rejected(
        self,
        log_instance,
        metadata,
    ):
        log_instance.event_metadata = metadata

        with pytest.raises(ValidationError):
            log_instance.clean()

    @pytest.mark.parametrize(
        "field",
        [
            "request_summary",
            "response_summary",
            "event_metadata",
        ],
    )
    def test_non_sensitive_metadata_is_accepted(self, log_instance, field):
        setattr(
            log_instance,
            field,
            {
                "provider": "example-provider",
                "http_status": 200,
                "attempt": 1,
                "details": ["accepted", "processed"],
            },
        )

        log_instance.clean()


class TestPaymentMethodSynchronizationLogProperties:
    def test_is_successful(self, log_instance):
        log_instance.outcome = PaymentMethodSynchronizationLog.Outcome.SUCCESS

        assert log_instance.is_successful is True
        assert log_instance.is_failure is False

    def test_is_failure(self, log_instance):
        log_instance.outcome = PaymentMethodSynchronizationLog.Outcome.FAILURE

        assert log_instance.is_failure is True
        assert log_instance.is_successful is False

    @pytest.mark.parametrize(
        "event_type",
        [
            PaymentMethodSynchronizationLog.EventType.SUCCEEDED,
            PaymentMethodSynchronizationLog.EventType.FAILED,
            PaymentMethodSynchronizationLog.EventType.PARTIALLY_SUCCEEDED,
            PaymentMethodSynchronizationLog.EventType.CANCELLED,
            PaymentMethodSynchronizationLog.EventType.DISABLED,
        ],
    )
    def test_terminal_event_types(self, log_instance, event_type):
        log_instance.event_type = event_type

        assert log_instance.is_terminal_event is True

    def test_non_terminal_event(self, log_instance):
        log_instance.event_type = PaymentMethodSynchronizationLog.EventType.QUEUED

        assert log_instance.is_terminal_event is False

    def test_has_error_when_error_code_exists(self, log_instance):
        log_instance.error_code = "PROVIDER_ERROR"

        assert log_instance.has_error is True

    def test_has_error_when_error_message_exists(self, log_instance):
        log_instance.error_message = "Provider request failed."

        assert log_instance.has_error is True

    def test_has_error_is_false_without_error_details(self, log_instance):
        assert log_instance.has_error is False

    def test_request_and_response_summary_properties(self, log_instance):
        assert log_instance.has_request_summary is False
        assert log_instance.has_response_summary is False

        log_instance.request_summary = {"method": "POST"}
        log_instance.response_summary = {"http_status": 200}

        assert log_instance.has_request_summary is True
        assert log_instance.has_response_summary is True

    def test_duration_seconds_returns_none_when_duration_is_missing(
        self,
        log_instance,
    ):
        assert log_instance.duration_seconds is None

    def test_duration_seconds_converts_milliseconds(self, log_instance):
        log_instance.duration_ms = 2500

        assert log_instance.duration_seconds == 2.5

    def test_string_representation_contains_event_and_synchronization(
        self,
        log_instance,
    ):
        result = str(log_instance)

        assert log_instance.event_type in result
        assert str(log_instance.synchronization.pk) in result


class TestPaymentMethodSynchronizationLogMetadataConstants:
    def test_metadata_fields_are_declared(self):
        assert PaymentMethodSynchronizationLog.METADATA_FIELDS == (
            "request_summary",
            "response_summary",
            "event_metadata",
        )

    def test_immutable_fields_include_all_mutable_event_data(self):
        expected_fields = {
            "synchronization",
            "event_type",
            "outcome",
            "severity",
            "status",
            "previous_status",
            "direction",
            "trigger",
            "attempt_number",
            "event_key",
            "correlation_id",
            "idempotency_key",
            "provider_event_reference",
            "actor_type",
            "actor_reference",
            "source",
            "operation",
            "message",
            "error_code",
            "error_message",
            "request_summary",
            "response_summary",
            "event_metadata",
            "started_at",
            "completed_at",
            "occurred_at",
            "duration_ms",
        }

        assert set(PaymentMethodSynchronizationLog.IMMUTABLE_FIELDS) == expected_fields


class TestPaymentMethodSynchronizationLogModelMetadata:
    def test_database_table_name(self):
        assert (
            PaymentMethodSynchronizationLog._meta.db_table
            == "finance_payment_method_sync_logs"
        )

    def test_default_ordering(self):
        assert PaymentMethodSynchronizationLog._meta.ordering == (
            "-occurred_at",
            "-created_at",
            "-id",
        )

    def test_expected_indexes_are_declared(self):
        index_names = {
            index.name
            for index in PaymentMethodSynchronizationLog._meta.indexes
        }

        assert index_names == {
            "fpmsl_sync_occurred_idx",
            "fpmsl_sync_event_time_idx",
            "fpmsl_sync_attempt_idx",
            "fpmsl_outcome_severity_idx",
            "fpmsl_correlation_time_idx",
            "fpmsl_provider_event_idx",
        }

    def test_expected_database_constraints_are_declared(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentMethodSynchronizationLog._meta.constraints
        }

        assert constraint_names == {
            "fpmsl_valid_event_type",
            "fpmsl_valid_outcome",
            "fpmsl_valid_severity",
            "fpmsl_valid_status",
            "fpmsl_valid_previous_status",
            "fpmsl_valid_direction",
            "fpmsl_valid_trigger",
            "fpmsl_valid_actor_type",
            "fpmsl_attempt_nonnegative",
            "fpmsl_valid_event_duration",
        }

    def test_synchronization_relationship_configuration(self):
        field = PaymentMethodSynchronizationLog._meta.get_field(
            "synchronization"
        )

        assert field.remote_field.model._meta.object_name == (
            "PaymentMethodSynchronization"
        )
        assert field.remote_field.related_name == "logs"
        assert field.remote_field.on_delete.__name__ == "CASCADE"