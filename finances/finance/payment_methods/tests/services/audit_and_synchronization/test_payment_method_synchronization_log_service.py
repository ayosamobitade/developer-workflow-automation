from datetime import datetime, timedelta, timezone as datetime_timezone
from unittest.mock import MagicMock, call, patch
from uuid import UUID, uuid4

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from core.finance.payment_methods.services.audit_and_synchronization import (
    payment_method_synchronization_log_service as service_module,
)


Service = service_module.PaymentMethodSynchronizationLogService


@pytest.fixture
def synchronization_id():
    return uuid4()


@pytest.fixture
def payment_method_id():
    return uuid4()


@pytest.fixture
def provider_id():
    return uuid4()


@pytest.fixture
def log_instance():
    instance = MagicMock()
    instance.pk = uuid4()
    return instance


@pytest.fixture
def model_mock(log_instance):
    with patch.object(Service, "MODEL") as model:
        model.return_value = log_instance
        yield model


@pytest.fixture
def selector_mock():
    with patch.multiple(
        service_module,
        get_payment_method_synchronization_log_by_id=MagicMock(),
        get_payment_method_synchronization_log_by_provider_event_reference=MagicMock(),
        get_payment_method_synchronization_log_queryset=MagicMock(),
        get_payment_method_synchronization_logs=MagicMock(),
        get_critical_payment_method_synchronization_logs=MagicMock(),
        get_error_payment_method_synchronization_logs=MagicMock(),
        get_failed_payment_method_synchronization_logs=MagicMock(),
        get_latest_payment_method_synchronization_failure=MagicMock(),
        get_latest_payment_method_synchronization_log=MagicMock(),
        get_latest_payment_method_synchronization_log_for_attempt=MagicMock(),
        get_latest_payment_method_synchronization_success=MagicMock(),
        get_payment_method_synchronization_logs_by_actor=MagicMock(),
        get_payment_method_synchronization_logs_by_correlation_id=MagicMock(),
        get_payment_method_synchronization_logs_by_event_key=MagicMock(),
        get_payment_method_synchronization_logs_by_event_type=MagicMock(),
        get_payment_method_synchronization_logs_by_idempotency_key=MagicMock(),
        get_payment_method_synchronization_logs_by_outcome=MagicMock(),
        get_payment_method_synchronization_logs_by_severity=MagicMock(),
        get_payment_method_synchronization_logs_for_attempt=MagicMock(),
        get_payment_method_synchronization_logs_for_payment_method=MagicMock(),
        get_payment_method_synchronization_logs_for_provider=MagicMock(),
        get_payment_method_synchronization_logs_for_synchronization=MagicMock(),
        get_payment_method_synchronization_logs_with_request_summaries=MagicMock(),
        get_payment_method_synchronization_logs_with_response_summaries=MagicMock(),
        get_successful_payment_method_synchronization_logs=MagicMock(),
        get_terminal_payment_method_synchronization_logs=MagicMock(),
        get_unsuccessful_payment_method_synchronization_logs=MagicMock(),
    ) as mocks:
        yield mocks


@pytest.mark.django_db
class TestCreateLog:
    def test_creates_log_with_required_and_optional_values(
        self,
        synchronization_id,
        model_mock,
        log_instance,
    ):
        occurred_at = datetime.now(datetime_timezone.utc)
        started_at = occurred_at - timedelta(seconds=2)
        completed_at = occurred_at - timedelta(seconds=1)

        result = Service.create_log(
            synchronization_id=str(synchronization_id),
            event_type="SUCCEEDED",
            outcome="SUCCESS",
            severity="INFO",
            status="SUCCEEDED",
            previous_status="IN_PROGRESS",
            direction="OUTBOUND",
            trigger="AUTOMATIC",
            attempt_number=1,
            event_key="sync.completed",
            correlation_id="correlation-123",
            idempotency_key="idempotency-123",
            provider_event_reference="provider-event-123",
            actor_type="SYSTEM",
            actor_reference="worker-1",
            source="payment-sync",
            operation="synchronize",
            message="Synchronization completed.",
            request_summary={"method": "POST"},
            response_summary={"status_code": 200},
            event_metadata={"source": "test"},
            started_at=started_at,
            completed_at=completed_at,
            occurred_at=occurred_at,
            duration_ms=1000,
        )

        assert result is log_instance
        model_mock.assert_called_once_with(
            synchronization_id=synchronization_id,
            event_type="SUCCEEDED",
            attempt_number=1,
            event_key="sync.completed",
            correlation_id="correlation-123",
            idempotency_key="idempotency-123",
            provider_event_reference="provider-event-123",
            actor_reference="worker-1",
            source="payment-sync",
            operation="synchronize",
            message="Synchronization completed.",
            error_code="",
            error_message="",
            request_summary={"method": "POST"},
            response_summary={"status_code": 200},
            event_metadata={"source": "test"},
            started_at=started_at,
            completed_at=completed_at,
            duration_ms=1000,
            outcome="SUCCESS",
            severity="INFO",
            status="SUCCEEDED",
            previous_status="IN_PROGRESS",
            direction="OUTBOUND",
            trigger="AUTOMATIC",
            actor_type="SYSTEM",
            occurred_at=occurred_at,
        )
        log_instance.full_clean.assert_called_once_with()
        log_instance.save.assert_called_once_with(force_insert=True)

    def test_omits_optional_values_when_they_are_none(
        self,
        synchronization_id,
        model_mock,
        log_instance,
    ):
        Service.create_log(
            synchronization_id=synchronization_id,
            event_type="CREATED",
        )

        values = model_mock.call_args.kwargs

        assert values["synchronization_id"] == synchronization_id
        assert values["event_type"] == "CREATED"
        assert "outcome" not in values
        assert "severity" not in values
        assert "status" not in values
        assert "previous_status" not in values
        assert "direction" not in values
        assert "trigger" not in values
        assert "actor_type" not in values
        assert "occurred_at" not in values

    def test_defaults_metadata_summaries_to_empty_dictionaries(
        self,
        synchronization_id,
        model_mock,
    ):
        Service.create_log(
            synchronization_id=synchronization_id,
            event_type="CREATED",
        )

        values = model_mock.call_args.kwargs

        assert values["request_summary"] == {}
        assert values["response_summary"] == {}
        assert values["event_metadata"] == {}

    def test_preserves_explicit_empty_metadata_dictionaries(
        self,
        synchronization_id,
        model_mock,
    ):
        Service.create_log(
            synchronization_id=synchronization_id,
            event_type="CREATED",
            request_summary={},
            response_summary={},
            event_metadata={},
        )

        values = model_mock.call_args.kwargs

        assert values["request_summary"] == {}
        assert values["response_summary"] == {}
        assert values["event_metadata"] == {}

    def test_preserves_explicit_falsey_optional_values(
        self,
        synchronization_id,
        model_mock,
    ):
        Service.create_log(
            synchronization_id=synchronization_id,
            event_type="CREATED",
            outcome="",
            severity="",
            status="",
            previous_status="",
            direction="",
            trigger="",
            actor_type="",
            occurred_at=None,
            attempt_number=0,
        )

        values = model_mock.call_args.kwargs

        assert values["attempt_number"] == 0
        assert values["outcome"] == ""
        assert values["severity"] == ""
        assert values["status"] == ""
        assert values["previous_status"] == ""
        assert values["direction"] == ""
        assert values["trigger"] == ""
        assert values["actor_type"] == ""
        assert "occurred_at" not in values

    def test_calls_full_clean_before_saving(
        self,
        synchronization_id,
        log_instance,
    ):
        call_order = []
        log_instance.full_clean.side_effect = lambda: call_order.append(
            "full_clean"
        )
        log_instance.save.side_effect = lambda **kwargs: call_order.append(
            "save"
        )

        Service.create_log(
            synchronization_id=synchronization_id,
            event_type="CREATED",
        )

        assert call_order == ["full_clean", "save"]

    def test_does_not_save_when_full_clean_fails(
        self,
        synchronization_id,
        log_instance,
    ):
        log_instance.full_clean.side_effect = ValidationError(
            {"event_type": "Select a valid choice."}
        )

        with patch.object(Service, "MODEL", return_value=log_instance):
            with pytest.raises(ValidationError):
                Service.create_log(
                    synchronization_id=synchronization_id,
                    event_type="INVALID",
                )

        log_instance.save.assert_not_called()

    def test_converts_integrity_error_to_validation_error(
        self,
        synchronization_id,
        log_instance,
    ):
        integrity_error = IntegrityError("constraint violation")
        log_instance.save.side_effect = integrity_error

        with patch.object(Service, "MODEL", return_value=log_instance):
            with pytest.raises(ValidationError) as exc_info:
                Service.create_log(
                    synchronization_id=synchronization_id,
                    event_type="CREATED",
                )

        assert "could not be created" in str(exc_info.value)
        assert exc_info.value.__cause__ is integrity_error

    @pytest.mark.parametrize(
        "invalid_id",
        [
            "not-a-uuid",
            "",
            None,
            "123",
        ],
    )
    def test_rejects_invalid_synchronization_identifier(
        self,
        invalid_id,
        model_mock,
    ):
        with pytest.raises(ValidationError) as exc_info:
            Service.create_log(
                synchronization_id=invalid_id,
                event_type="CREATED",
            )

        assert "synchronization_id" in exc_info.value.message_dict
        model_mock.assert_not_called()

    def test_accepts_uuid_instance_without_changing_it(
        self,
        synchronization_id,
        model_mock,
    ):
        Service.create_log(
            synchronization_id=synchronization_id,
            event_type="CREATED",
        )

        assert (
            model_mock.call_args.kwargs["synchronization_id"]
            is synchronization_id
        )


@pytest.mark.django_db
class TestRecordEvent:
    def test_delegates_to_create_log(self, synchronization_id, log_instance):
        event_data = {
            "outcome": "SUCCESS",
            "attempt_number": 1,
            "message": "Completed",
        }

        with patch.object(
            Service,
            "create_log",
            return_value=log_instance,
        ) as create_log:
            result = Service.record_event(
                synchronization_id=synchronization_id,
                event_type="SUCCEEDED",
                **event_data,
            )

        assert result is log_instance
        create_log.assert_called_once_with(
            synchronization_id=synchronization_id,
            event_type="SUCCEEDED",
            **event_data,
        )

    def test_propagates_creation_validation_errors(self, synchronization_id):
        error = ValidationError("Invalid event")

        with patch.object(Service, "create_log", side_effect=error):
            with pytest.raises(ValidationError) as exc_info:
                Service.record_event(
                    synchronization_id=synchronization_id,
                    event_type="INVALID",
                )

        assert exc_info.value is error


@pytest.mark.django_db
class TestCreateLogs:
    def test_creates_each_event_for_the_same_synchronization(
        self,
        synchronization_id,
    ):
        first_log = MagicMock()
        second_log = MagicMock()
        events = [
            {
                "event_type": "CREATED",
                "message": "Created",
            },
            {
                "event_type": "QUEUED",
                "message": "Queued",
                "trigger": "AUTOMATIC",
            },
        ]

        with patch.object(
            Service,
            "create_log",
            side_effect=[first_log, second_log],
        ) as create_log:
            result = Service.create_logs(
                synchronization_id=synchronization_id,
                events=events,
            )

        assert result == [first_log, second_log]
        assert create_log.call_args_list == [
            call(
                synchronization_id=synchronization_id,
                event_type="CREATED",
                message="Created",
            ),
            call(
                synchronization_id=synchronization_id,
                event_type="QUEUED",
                message="Queued",
                trigger="AUTOMATIC",
            ),
        ]

    def test_accepts_generator_of_event_dictionaries(self, synchronization_id):
        events = (
            {"event_type": event_type}
            for event_type in ("CREATED", "QUEUED", "STARTED")
        )
        created_logs = [MagicMock(), MagicMock(), MagicMock()]

        with patch.object(
            Service,
            "create_log",
            side_effect=created_logs,
        ) as create_log:
            result = Service.create_logs(
                synchronization_id=synchronization_id,
                events=events,
            )

        assert result == created_logs
        assert create_log.call_count == 3

    @pytest.mark.parametrize("events", ["events", b"events", {"event_type": "CREATED"}])
    def test_rejects_non_iterable_event_containers(
        self,
        synchronization_id,
        events,
    ):
        with pytest.raises(ValidationError) as exc_info:
            Service.create_logs(
                synchronization_id=synchronization_id,
                events=events,
            )

        assert "events" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "events",
        [
            [None],
            ["CREATED"],
            [1],
            [("event_type", "CREATED")],
        ],
    )
    def test_rejects_items_that_are_not_dictionaries(
        self,
        synchronization_id,
        events,
    ):
        with patch.object(Service, "create_log") as create_log:
            with pytest.raises(ValidationError) as exc_info:
                Service.create_logs(
                    synchronization_id=synchronization_id,
                    events=events,
                )

        assert "events" in exc_info.value.message_dict
        assert "position 0" in str(exc_info.value)
        create_log.assert_not_called()

    @pytest.mark.parametrize(
        "event_data",
        [
            {},
            {"message": "Missing event type"},
            {"event_type": ""},
            {"event_type": None},
        ],
    )
    def test_rejects_events_without_event_type(
        self,
        synchronization_id,
        event_data,
    ):
        with patch.object(Service, "create_log") as create_log:
            with pytest.raises(ValidationError) as exc_info:
                Service.create_logs(
                    synchronization_id=synchronization_id,
                    events=[event_data],
                )

        assert "events" in exc_info.value.message_dict
        assert "event_type" in str(exc_info.value)
        create_log.assert_not_called()

    def test_rejects_event_with_invalid_synchronization_identifier(
        self,
        synchronization_id,
    ):
        events = [
            {
                "event_type": "CREATED",
                "synchronization_id": "invalid",
            }
        ]

        with patch.object(Service, "create_log") as create_log:
            with pytest.raises(ValidationError) as exc_info:
                Service.create_logs(
                    synchronization_id=synchronization_id,
                    events=events,
                )

        assert "synchronization_id" in exc_info.value.message_dict
        create_log.assert_not_called()

    def test_rejects_event_belonging_to_another_synchronization(
        self,
        synchronization_id,
    ):
        events = [
            {
                "event_type": "CREATED",
                "synchronization_id": uuid4(),
            }
        ]

        with patch.object(Service, "create_log") as create_log:
            with pytest.raises(ValidationError) as exc_info:
                Service.create_logs(
                    synchronization_id=synchronization_id,
                    events=events,
                )

        assert "events" in exc_info.value.message_dict
        assert "must belong" in str(exc_info.value)
        create_log.assert_not_called()

    def test_accepts_matching_synchronization_identifier_and_removes_it(
        self,
        synchronization_id,
    ):
        with patch.object(Service, "create_log") as create_log:
            Service.create_logs(
                synchronization_id=synchronization_id,
                events=[
                    {
                        "event_type": "CREATED",
                        "synchronization_id": str(synchronization_id),
                    }
                ],
            )

        create_log.assert_called_once_with(
            synchronization_id=synchronization_id,
            event_type="CREATED",
        )

    def test_does_not_mutate_original_event_dictionaries(
        self,
        synchronization_id,
    ):
        event = {
            "event_type": "CREATED",
            "message": "Created",
            "synchronization_id": str(synchronization_id),
        }
        original = dict(event)

        with patch.object(Service, "create_log"):
            Service.create_logs(
                synchronization_id=synchronization_id,
                events=[event],
            )

        assert event == original

    def test_stops_processing_after_creation_failure(self, synchronization_id):
        events = [
            {"event_type": "CREATED"},
            {"event_type": "QUEUED"},
            {"event_type": "STARTED"},
        ]

        with patch.object(
            Service,
            "create_log",
            side_effect=[MagicMock(), ValidationError("Invalid event")],
        ) as create_log:
            with pytest.raises(ValidationError):
                Service.create_logs(
                    synchronization_id=synchronization_id,
                    events=events,
                )

        assert create_log.call_count == 2

    def test_rejects_invalid_synchronization_identifier(self):
        with pytest.raises(ValidationError) as exc_info:
            Service.create_logs(
                synchronization_id="invalid",
                events=[{"event_type": "CREATED"}],
            )

        assert "synchronization_id" in exc_info.value.message_dict


class TestUuidNormalization:
    @pytest.mark.parametrize(
        "value",
        [
            "not-a-uuid",
            "",
            None,
            "123",
        ],
    )
    def test_normalize_uuid_rejects_invalid_values(self, value):
        with pytest.raises(ValidationError) as exc_info:
            Service._normalize_uuid(value, field="log_id")

        assert "log_id" in exc_info.value.message_dict

    def test_normalize_uuid_accepts_uuid_instance(self):
        value = uuid4()

        assert Service._normalize_uuid(value, field="log_id") is value

    def test_normalize_uuid_converts_valid_string(self):
        value = uuid4()

        result = Service._normalize_uuid(str(value), field="log_id")

        assert result == value
        assert isinstance(result, UUID)

    def test_normalize_optional_relationship_ids_omits_none_values(self):
        synchronization_id = uuid4()
        provider_id = uuid4()

        result = Service._normalize_optional_relationship_ids(
            synchronization_id=str(synchronization_id),
            payment_method_id=None,
            provider_id=provider_id,
        )

        assert result == {
            "synchronization_id": synchronization_id,
            "provider_id": provider_id,
        }

    def test_normalize_optional_relationship_ids_returns_empty_dict(self):
        assert Service._normalize_optional_relationship_ids() == {}

    def test_normalize_optional_relationship_ids_rejects_invalid_value(self):
        with pytest.raises(ValidationError) as exc_info:
            Service._normalize_optional_relationship_ids(
                synchronization_id="invalid",
            )

        assert "synchronization_id" in exc_info.value.message_dict


class TestBasicRetrieval:
    def test_get_log_normalizes_all_identifiers(
        self,
        synchronization_id,
        payment_method_id,
        provider_id,
        selector_mock,
    ):
        expected = MagicMock()
        selector_mock["get_payment_method_synchronization_log_by_id"].return_value = (
            expected
        )

        result = Service.get_log(
            str(synchronization_id),
            synchronization_id=str(synchronization_id),
            payment_method_id=str(payment_method_id),
            provider_id=str(provider_id),
            select_related=False,
        )

        assert result is expected
        selector_mock[
            "get_payment_method_synchronization_log_by_id"
        ].assert_called_once_with(
            synchronization_id,
            synchronization_id=synchronization_id,
            payment_method_id=payment_method_id,
            provider_id=provider_id,
            select_related=False,
        )

    def test_get_log_passes_only_supplied_relationship_filters(
        self,
        synchronization_id,
        selector_mock,
    ):
        Service.get_log(
            synchronization_id,
            select_related=True,
        )

        selector_mock[
            "get_payment_method_synchronization_log_by_id"
        ].assert_called_once_with(
            synchronization_id,
            select_related=True,
        )

    @pytest.mark.parametrize(
        "log_id",
        ["invalid", "", None],
    )
    def test_get_log_rejects_invalid_log_id(self, log_id, selector_mock):
        with pytest.raises(ValidationError):
            Service.get_log(log_id)

        selector_mock[
            "get_payment_method_synchronization_log_by_id"
        ].assert_not_called()

    def test_get_log_rejects_invalid_relationship_id(
        self,
        synchronization_id,
        selector_mock,
    ):
        with pytest.raises(ValidationError) as exc_info:
            Service.get_log(
                synchronization_id,
                provider_id="invalid",
            )

        assert "provider_id" in exc_info.value.message_dict
        selector_mock[
            "get_payment_method_synchronization_log_by_id"
        ].assert_not_called()

    def test_get_logs_forwards_filters(self, selector_mock):
        expected = MagicMock()
        selector_mock["get_payment_method_synchronization_logs"].return_value = (
            expected
        )

        result = Service.get_logs(
            select_related=False,
            event_type="FAILED",
            outcome="FAILURE",
            has_error=True,
        )

        assert result is expected
        selector_mock["get_payment_method_synchronization_logs"].assert_called_once_with(
            select_related=False,
            event_type="FAILED",
            outcome="FAILURE",
            has_error=True,
        )

    def test_get_queryset_forwards_filters(self, selector_mock):
        expected = MagicMock()
        selector_mock[
            "get_payment_method_synchronization_log_queryset"
        ].return_value = expected

        result = Service.get_queryset(
            select_related=False,
            severity="CRITICAL",
            attempt_number=2,
        )

        assert result is expected
        selector_mock[
            "get_payment_method_synchronization_log_queryset"
        ].assert_called_once_with(
            select_related=False,
            severity="CRITICAL",
            attempt_number=2,
        )


class TestRelationshipRetrieval:
    @pytest.mark.parametrize(
        ("method_name", "selector_name", "identifier_field"),
        [
            (
                "get_for_synchronization",
                "get_payment_method_synchronization_logs_for_synchronization",
                "synchronization_id",
            ),
            (
                "get_for_payment_method",
                "get_payment_method_synchronization_logs_for_payment_method",
                "payment_method_id",
            ),
            (
                "get_for_provider",
                "get_payment_method_synchronization_logs_for_provider",
                "provider_id",
            ),
        ],
    )
    def test_relationship_retrieval_normalizes_id_and_forwards_filters(
        self,
        method_name,
        selector_name,
        identifier_field,
        synchronization_id,
        payment_method_id,
        provider_id,
        selector_mock,
    ):
        identifiers = {
            "synchronization_id": synchronization_id,
            "payment_method_id": payment_method_id,
            "provider_id": provider_id,
        }
        identifier = identifiers[identifier_field]
        expected = MagicMock()
        selector_mock[selector_name].return_value = expected

        method = getattr(Service, method_name)
        result = method(
            str(identifier),
            select_related=False,
            event_type="FAILED",
        )

        assert result is expected
        selector_mock[selector_name].assert_called_once_with(
            identifier,
            select_related=False,
            event_type="FAILED",
        )

    @pytest.mark.parametrize(
        "method_name",
        [
            "get_for_synchronization",
            "get_for_payment_method",
            "get_for_provider",
        ],
    )
    def test_relationship_retrieval_rejects_invalid_identifier(
        self,
        method_name,
        selector_mock,
    ):
        with pytest.raises(ValidationError):
            getattr(Service, method_name)("invalid")

        for selector_name in (
            "get_payment_method_synchronization_logs_for_synchronization",
            "get_payment_method_synchronization_logs_for_payment_method",
            "get_payment_method_synchronization_logs_for_provider",
        ):
            selector_mock[selector_name].assert_not_called()

    def test_get_for_attempt_normalizes_synchronization_id(
        self,
        synchronization_id,
        selector_mock,
    ):
        expected = MagicMock()
        selector_mock[
            "get_payment_method_synchronization_logs_for_attempt"
        ].return_value = expected

        result = Service.get_for_attempt(
            str(synchronization_id),
            3,
            select_related=False,
            event_type="FAILED",
        )

        assert result is expected
        selector_mock[
            "get_payment_method_synchronization_logs_for_attempt"
        ].assert_called_once_with(
            synchronization_id,
            3,
            select_related=False,
            event_type="FAILED",
        )

    def test_get_for_attempt_rejects_invalid_synchronization_id(
        self,
        selector_mock,
    ):
        with pytest.raises(ValidationError):
            Service.get_for_attempt("invalid", 1)

        selector_mock[
            "get_payment_method_synchronization_logs_for_attempt"
        ].assert_not_called()


class TestLatestLogRetrieval:
    @pytest.mark.parametrize(
        ("method_name", "selector_name", "with_attempt"),
        [
            (
                "get_latest",
                "get_latest_payment_method_synchronization_log",
                False,
            ),
            (
                "get_latest_for_attempt",
                "get_latest_payment_method_synchronization_log_for_attempt",
                True,
            ),
        ],
    )
    def test_latest_retrieval_methods_forward_arguments(
        self,
        method_name,
        selector_name,
        with_attempt,
        synchronization_id,
        selector_mock,
    ):
        expected = MagicMock()
        selector_mock[selector_name].return_value = expected

        method = getattr(Service, method_name)

        if with_attempt:
            result = method(
                str(synchronization_id),
                2,
                select_related=False,
            )
            selector_mock[selector_name].assert_called_once_with(
                synchronization_id,
                2,
                select_related=False,
            )
        else:
            result = method(
                str(synchronization_id),
                select_related=False,
                event_type="FAILED",
            )
            selector_mock[selector_name].assert_called_once_with(
                synchronization_id,
                select_related=False,
                event_type="FAILED",
            )

        assert result is expected

    @pytest.mark.parametrize(
        ("method_name", "selector_name"),
        [
            (
                "get_latest_failure",
                "get_latest_payment_method_synchronization_failure",
            ),
            (
                "get_latest_success",
                "get_latest_payment_method_synchronization_success",
            ),
        ],
    )
    def test_latest_outcome_retrieval_methods_forward_arguments(
        self,
        method_name,
        selector_name,
        synchronization_id,
        selector_mock,
    ):
        expected = MagicMock()
        selector_mock[selector_name].return_value = expected

        result = getattr(Service, method_name)(
            str(synchronization_id),
            select_related=False,
        )

        assert result is expected
        selector_mock[selector_name].assert_called_once_with(
            synchronization_id,
            select_related=False,
        )

    @pytest.mark.parametrize(
        "method_name",
        [
            "get_latest",
            "get_latest_for_attempt",
            "get_latest_failure",
            "get_latest_success",
        ],
    )
    def test_latest_retrieval_rejects_invalid_synchronization_id(
        self,
        method_name,
        selector_mock,
    ):
        with pytest.raises(ValidationError):
            if method_name == "get_latest_for_attempt":
                getattr(Service, method_name)("invalid", 1)
            else:
                getattr(Service, method_name)("invalid")

        for selector_name in (
            "get_latest_payment_method_synchronization_log",
            "get_latest_payment_method_synchronization_log_for_attempt",
            "get_latest_payment_method_synchronization_failure",
            "get_latest_payment_method_synchronization_success",
        ):
            selector_mock[selector_name].assert_not_called()


class TestReferenceBasedRetrieval:
    def test_get_by_provider_event_reference_with_optional_filters(
        self,
        synchronization_id,
        provider_id,
        selector_mock,
    ):
        expected = MagicMock()
        selector_mock[
            "get_payment_method_synchronization_log_by_provider_event_reference"
        ].return_value = expected

        result = Service.get_by_provider_event_reference(
            "provider-event-123",
            synchronization_id=str(synchronization_id),
            provider_id=str(provider_id),
            select_related=False,
        )

        assert result is expected
        selector_mock[
            "get_payment_method_synchronization_log_by_provider_event_reference"
        ].assert_called_once_with(
            "provider-event-123",
            select_related=False,
            synchronization_id=synchronization_id,
            provider_id=provider_id,
        )

    def test_get_by_provider_event_reference_without_optional_filters(
        self,
        selector_mock,
    ):
        Service.get_by_provider_event_reference("provider-event-123")

        selector_mock[
            "get_payment_method_synchronization_log_by_provider_event_reference"
        ].assert_called_once_with(
            "provider-event-123",
            select_related=True,
        )

    @pytest.mark.parametrize(
        "invalid_field",
        ["synchronization_id", "provider_id"],
    )
    def test_get_by_provider_event_reference_rejects_invalid_relationship_ids(
        self,
        invalid_field,
        selector_mock,
    ):
        with pytest.raises(ValidationError) as exc_info:
            Service.get_by_provider_event_reference(
                "provider-event-123",
                **{invalid_field: "invalid"},
            )

        assert invalid_field in exc_info.value.message_dict
        selector_mock[
            "get_payment_method_synchronization_log_by_provider_event_reference"
        ].assert_not_called()

    @pytest.mark.parametrize(
        ("method_name", "selector_name", "reference"),
        [
            (
                "get_by_correlation_id",
                "get_payment_method_synchronization_logs_by_correlation_id",
                "correlation-123",
            ),
            (
                "get_by_idempotency_key",
                "get_payment_method_synchronization_logs_by_idempotency_key",
                "idempotency-123",
            ),
            (
                "get_by_event_key",
                "get_payment_method_synchronization_logs_by_event_key",
                "event.created",
            ),
        ],
    )
    def test_reference_query_methods_forward_normalized_filters(
        self,
        method_name,
        selector_name,
        reference,
        synchronization_id,
        provider_id,
        selector_mock,
    ):
        expected = MagicMock()
        selector_mock[selector_name].return_value = expected

        result = getattr(Service, method_name)(
            reference,
            synchronization_id=str(synchronization_id),
            provider_id=str(provider_id),
            select_related=False,
        )

        assert result is expected
        selector_mock[selector_name].assert_called_once_with(
            reference,
            synchronization_id=synchronization_id,
            provider_id=provider_id,
            select_related=False,
        )

    @pytest.mark.parametrize(
        ("method_name", "selector_name", "reference"),
        [
            (
                "get_by_correlation_id",
                "get_payment_method_synchronization_logs_by_correlation_id",
                "correlation-123",
            ),
            (
                "get_by_idempotency_key",
                "get_payment_method_synchronization_logs_by_idempotency_key",
                "idempotency-123",
            ),
            (
                "get_by_event_key",
                "get_payment_method_synchronization_logs_by_event_key",
                "event.created",
            ),
        ],
    )
    def test_reference_query_methods_preserve_none_relationship_filters(
        self,
        method_name,
        selector_name,
        reference,
        selector_mock,
    ):
        getattr(Service, method_name)(reference)

        selector_mock[selector_name].assert_called_once_with(
            reference,
            synchronization_id=None,
            provider_id=None,
            select_related=True,
        )

    @pytest.mark.parametrize(
        ("method_name", "invalid_field"),
        [
            ("get_by_correlation_id", "synchronization_id"),
            ("get_by_correlation_id", "provider_id"),
            ("get_by_idempotency_key", "synchronization_id"),
            ("get_by_idempotency_key", "provider_id"),
            ("get_by_event_key", "synchronization_id"),
            ("get_by_event_key", "provider_id"),
        ],
    )
    def test_reference_query_methods_reject_invalid_relationship_ids(
        self,
        method_name,
        invalid_field,
        selector_mock,
    ):
        with pytest.raises(ValidationError) as exc_info:
            getattr(Service, method_name)(
                "reference",
                **{invalid_field: "invalid"},
            )

        assert invalid_field in exc_info.value.message_dict


class TestActorRetrieval:
    def test_get_by_actor_forwards_actor_and_filters(
        self,
        synchronization_id,
        provider_id,
        selector_mock,
    ):
        expected = MagicMock()
        selector_mock["get_payment_method_synchronization_logs_by_actor"].return_value = (
            expected
        )

        result = Service.get_by_actor(
            "USER",
            actor_reference="user-123",
            synchronization_id=str(synchronization_id),
            provider_id=str(provider_id),
            select_related=False,
            event_type="FAILED",
        )

        assert result is expected
        selector_mock[
            "get_payment_method_synchronization_logs_by_actor"
        ].assert_called_once_with(
            "USER",
            actor_reference="user-123",
            synchronization_id=synchronization_id,
            provider_id=provider_id,
            select_related=False,
            event_type="FAILED",
        )

    def test_get_by_actor_preserves_optional_values(self, selector_mock):
        Service.get_by_actor("SYSTEM")

        selector_mock[
            "get_payment_method_synchronization_logs_by_actor"
        ].assert_called_once_with(
            "SYSTEM",
            actor_reference=None,
            synchronization_id=None,
            provider_id=None,
            select_related=True,
        )

    @pytest.mark.parametrize(
        "invalid_field",
        ["synchronization_id", "provider_id"],
    )
    def test_get_by_actor_rejects_invalid_relationship_ids(
        self,
        invalid_field,
        selector_mock,
    ):
        with pytest.raises(ValidationError) as exc_info:
            Service.get_by_actor(
                "USER",
                **{invalid_field: "invalid"},
            )

        assert invalid_field in exc_info.value.message_dict
        selector_mock[
            "get_payment_method_synchronization_logs_by_actor"
        ].assert_not_called()


class TestCategorizedRetrieval:
    @pytest.mark.parametrize(
        ("method_name", "selector_name", "value"),
        [
            (
                "get_by_event_type",
                "get_payment_method_synchronization_logs_by_event_type",
                "FAILED",
            ),
            (
                "get_by_outcome",
                "get_payment_method_synchronization_logs_by_outcome",
                "FAILURE",
            ),
            (
                "get_by_severity",
                "get_payment_method_synchronization_logs_by_severity",
                "CRITICAL",
            ),
        ],
    )
    def test_categorized_retrieval_methods_normalize_relationship_ids(
        self,
        method_name,
        selector_name,
        value,
        synchronization_id,
        payment_method_id,
        provider_id,
        selector_mock,
    ):
        expected = MagicMock()
        selector_mock[selector_name].return_value = expected

        result = getattr(Service, method_name)(
            value,
            synchronization_id=str(synchronization_id),
            payment_method_id=str(payment_method_id),
            provider_id=str(provider_id),
            select_related=False,
            attempt_number=2,
        )

        assert result is expected
        selector_mock[selector_name].assert_called_once_with(
            value,
            synchronization_id=synchronization_id,
            payment_method_id=payment_method_id,
            provider_id=provider_id,
            select_related=False,
            attempt_number=2,
        )

    @pytest.mark.parametrize(
        ("method_name", "selector_name", "value"),
        [
            (
                "get_by_event_type",
                "get_payment_method_synchronization_logs_by_event_type",
                "FAILED",
            ),
            (
                "get_by_outcome",
                "get_payment_method_synchronization_logs_by_outcome",
                "FAILURE",
            ),
            (
                "get_by_severity",
                "get_payment_method_synchronization_logs_by_severity",
                "CRITICAL",
            ),
        ],
    )
    def test_categorized_retrieval_methods_omit_unsupplied_relationship_ids(
        self,
        method_name,
        selector_name,
        value,
        selector_mock,
    ):
        getattr(Service, method_name)(value)

        selector_mock[selector_name].assert_called_once_with(
            value,
            select_related=True,
        )

    @pytest.mark.parametrize(
        ("method_name", "invalid_field"),
        [
            ("get_by_event_type", "synchronization_id"),
            ("get_by_event_type", "payment_method_id"),
            ("get_by_event_type", "provider_id"),
            ("get_by_outcome", "synchronization_id"),
            ("get_by_outcome", "payment_method_id"),
            ("get_by_outcome", "provider_id"),
            ("get_by_severity", "synchronization_id"),
            ("get_by_severity", "payment_method_id"),
            ("get_by_severity", "provider_id"),
        ],
    )
    def test_categorized_retrieval_rejects_invalid_relationship_ids(
        self,
        method_name,
        invalid_field,
        selector_mock,
    ):
        with pytest.raises(ValidationError) as exc_info:
            getattr(Service, method_name)(
                "value",
                **{invalid_field: "invalid"},
            )

        assert invalid_field in exc_info.value.message_dict


class TestOutcomeAndStatusRetrieval:
    @pytest.mark.parametrize(
        ("method_name", "selector_name"),
        [
            (
                "get_successful",
                "get_successful_payment_method_synchronization_logs",
            ),
            (
                "get_failed",
                "get_failed_payment_method_synchronization_logs",
            ),
            (
                "get_unsuccessful",
                "get_unsuccessful_payment_method_synchronization_logs",
            ),
            (
                "get_critical",
                "get_critical_payment_method_synchronization_logs",
            ),
            (
                "get_terminal",
                "get_terminal_payment_method_synchronization_logs",
            ),
            (
                "get_with_request_summaries",
                "get_payment_method_synchronization_logs_with_request_summaries",
            ),
            (
                "get_with_response_summaries",
                "get_payment_method_synchronization_logs_with_response_summaries",
            ),
        ],
    )
    def test_category_methods_forward_normalized_relationships_and_filters(
        self,
        method_name,
        selector_name,
        synchronization_id,
        payment_method_id,
        provider_id,
        selector_mock,
    ):
        expected = MagicMock()
        selector_mock[selector_name].return_value = expected

        result = getattr(Service, method_name)(
            synchronization_id=str(synchronization_id),
            payment_method_id=str(payment_method_id),
            provider_id=str(provider_id),
            select_related=False,
            event_type="FAILED",
        )

        assert result is expected
        selector_mock[selector_name].assert_called_once_with(
            synchronization_id=synchronization_id,
            payment_method_id=payment_method_id,
            provider_id=provider_id,
            select_related=False,
            event_type="FAILED",
        )

    @pytest.mark.parametrize(
        ("method_name", "selector_name"),
        [
            (
                "get_successful",
                "get_successful_payment_method_synchronization_logs",
            ),
            (
                "get_failed",
                "get_failed_payment_method_synchronization_logs",
            ),
            (
                "get_unsuccessful",
                "get_unsuccessful_payment_method_synchronization_logs",
            ),
            (
                "get_critical",
                "get_critical_payment_method_synchronization_logs",
            ),
            (
                "get_terminal",
                "get_terminal_payment_method_synchronization_logs",
            ),
            (
                "get_with_request_summaries",
                "get_payment_method_synchronization_logs_with_request_summaries",
            ),
            (
                "get_with_response_summaries",
                "get_payment_method_synchronization_logs_with_response_summaries",
            ),
        ],
    )
    def test_category_methods_preserve_unsupplied_relationships(
        self,
        method_name,
        selector_name,
        selector_mock,
    ):
        getattr(Service, method_name)()

        selector_mock[selector_name].assert_called_once_with(
            select_related=True,
            **(
                {"event_type": None}
                if method_name == "get_terminal"
                else {}
            ),
        )

    def test_get_errors_forwards_minimum_severity_and_filters(
        self,
        synchronization_id,
        payment_method_id,
        provider_id,
        selector_mock,
    ):
        expected = MagicMock()
        selector_mock[
            "get_error_payment_method_synchronization_logs"
        ].return_value = expected

        result = Service.get_errors(
            synchronization_id=str(synchronization_id),
            payment_method_id=str(payment_method_id),
            provider_id=str(provider_id),
            minimum_severity="ERROR",
            select_related=False,
            event_type="FAILED",
        )

        assert result is expected
        selector_mock[
            "get_error_payment_method_synchronization_logs"
        ].assert_called_once_with(
            synchronization_id=synchronization_id,
            payment_method_id=payment_method_id,
            provider_id=provider_id,
            minimum_severity="ERROR",
            select_related=False,
            event_type="FAILED",
        )

    def test_get_errors_preserves_none_minimum_severity(self, selector_mock):
        Service.get_errors()

        selector_mock[
            "get_error_payment_method_synchronization_logs"
        ].assert_called_once_with(
            minimum_severity=None,
            select_related=True,
        )

    def test_get_terminal_forwards_explicit_event_type(
        self,
        selector_mock,
    ):
        Service.get_terminal(event_type="CANCELLED")

        selector_mock[
            "get_terminal_payment_method_synchronization_logs"
        ].assert_called_once_with(
            event_type="CANCELLED",
            select_related=True,
        )

    @pytest.mark.parametrize(
        "method_name",
        [
            "get_successful",
            "get_failed",
            "get_unsuccessful",
            "get_errors",
            "get_critical",
            "get_terminal",
            "get_with_request_summaries",
            "get_with_response_summaries",
        ],
    )
    def test_category_methods_reject_invalid_relationship_ids(
        self,
        method_name,
        selector_mock,
    ):
        with pytest.raises(ValidationError) as exc_info:
            getattr(Service, method_name)(
                provider_id="invalid",
            )

        assert "provider_id" in exc_info.value.message_dict

    def test_get_errors_forwards_arbitrary_selector_filters(self, selector_mock):
        Service.get_errors(
            error_code="PROVIDER_TIMEOUT",
            occurred_after=datetime.now(datetime_timezone.utc),
            has_error=True,
        )

        selector_mock[
            "get_error_payment_method_synchronization_logs"
        ].assert_called_once()
        kwargs = selector_mock[
            "get_error_payment_method_synchronization_logs"
        ].call_args.kwargs

        assert kwargs["error_code"] == "PROVIDER_TIMEOUT"
        assert kwargs["has_error"] is True
        assert kwargs["minimum_severity"] is None


class TestServiceApiConsistency:
    def test_service_model_attribute_references_log_model(self):
        assert Service.MODEL is (
            service_module.PaymentMethodSynchronizationLog
        )

    def test_service_exposes_no_update_or_delete_methods(self):
        assert not hasattr(Service, "update_log")
        assert not hasattr(Service, "delete_log")
        assert not hasattr(Service, "update_logs")
        assert not hasattr(Service, "delete_logs")

    def test_get_logs_and_get_queryset_return_selector_results(
        self,
        selector_mock,
    ):
        logs_result = MagicMock(name="logs_result")
        queryset_result = MagicMock(name="queryset_result")

        selector_mock[
            "get_payment_method_synchronization_logs"
        ].return_value = logs_result
        selector_mock[
            "get_payment_method_synchronization_log_queryset"
        ].return_value = queryset_result

        assert Service.get_logs() is logs_result
        assert Service.get_queryset() is queryset_result

    def test_methods_do_not_mutate_filter_dictionaries(self, selector_mock):
        filters = {
            "event_type": "FAILED",
            "has_error": True,
        }
        original = dict(filters)

        Service.get_logs(**filters)

        assert filters == original

    def test_all_public_read_methods_return_selector_results(
        self,
        selector_mock,
    ):
        methods = [
            lambda: Service.get_logs(),
            lambda: Service.get_queryset(),
            lambda: Service.get_by_correlation_id("correlation-1"),
            lambda: Service.get_by_idempotency_key("idempotency-1"),
            lambda: Service.get_by_event_key("event-1"),
            lambda: Service.get_by_actor("SYSTEM"),
            lambda: Service.get_by_event_type("FAILED"),
            lambda: Service.get_by_outcome("FAILURE"),
            lambda: Service.get_by_severity("ERROR"),
            lambda: Service.get_successful(),
            lambda: Service.get_failed(),
            lambda: Service.get_unsuccessful(),
            lambda: Service.get_errors(),
            lambda: Service.get_critical(),
            lambda: Service.get_terminal(),
            lambda: Service.get_with_request_summaries(),
            lambda: Service.get_with_response_summaries(),
        ]

        for method in methods:
            assert method() is not None