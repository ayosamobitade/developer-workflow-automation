from datetime import datetime, timezone as datetime_timezone
from unittest.mock import MagicMock, call, patch
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError

from core.finance.payment_providers.models.provider_routing.payment_provider_routing_log import (
    PaymentProviderRoutingLog,
)
from core.finance.payment_providers.services.provider_routing import (
    payment_provider_routing_log_service as service,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def transaction_id():
    return uuid4()


@pytest.fixture
def configuration_id():
    return uuid4()


@pytest.fixture
def rule_id():
    return uuid4()


@pytest.fixture
def log_id():
    return uuid4()


@pytest.fixture
def valid_log_data(transaction_id, configuration_id):
    return {
        "transaction_id": transaction_id,
        "routing_configuration_id": configuration_id,
        "decision": PaymentProviderRoutingLog.Decision.REJECTED,
        "reason": "No eligible provider was found.",
    }


@pytest.fixture
def log_instance(log_id, transaction_id, configuration_id):
    log = MagicMock(spec=PaymentProviderRoutingLog)
    log.pk = log_id
    log.id = log_id
    log.transaction_id = transaction_id
    log.routing_configuration_id = configuration_id
    log.routing_rule_id = None
    log.decision = PaymentProviderRoutingLog.Decision.REJECTED
    log.selection_status = PaymentProviderRoutingLog.SelectionStatus.PENDING
    log.reason = "Original reason"
    log.error_code = ""
    log.error_message = ""
    log.metadata = {}
    log.priority = None
    log.evaluation_duration_ms = None
    log.evaluated_at = datetime.now(datetime_timezone.utc)
    return log


class TestNormalizeUUID:
    def test_accepts_uuid_instance(self, log_id):
        assert service._normalize_uuid(log_id) == log_id

    def test_accepts_valid_uuid_string(self, log_id):
        assert service._normalize_uuid(str(log_id)) == log_id

    @pytest.mark.parametrize("value", [None, True, False, "", "invalid", 123])
    def test_rejects_invalid_uuid(self, value):
        with pytest.raises(ValidationError):
            service._normalize_uuid(value)

    def test_uses_supplied_field_name(self):
        with pytest.raises(ValidationError) as exc_info:
            service._normalize_uuid("invalid", "transaction_id")

        assert "transaction_id" in exc_info.value.message_dict


class TestNormalizeUUIDList:
    def test_normalizes_uuid_collection(self, log_id):
        result = service._normalize_uuid_list(
            [str(log_id)],
            "log_ids",
        )

        assert result == [log_id]

    def test_accepts_single_uuid(self, log_id):
        assert service._normalize_uuid_list(log_id) == [log_id]

    def test_accepts_single_uuid_string(self, log_id):
        assert service._normalize_uuid_list(str(log_id)) == [log_id]

    def test_rejects_empty_collection(self):
        with pytest.raises(ValidationError):
            service._normalize_uuid_list([])

    @pytest.mark.parametrize("value", [None, 123, {}, ""])
    def test_rejects_unsupported_collection(self, value):
        with pytest.raises(ValidationError):
            service._normalize_uuid_list(value)

    def test_rejects_invalid_uuid_member(self, log_id):
        with pytest.raises(ValidationError):
            service._normalize_uuid_list([log_id, "invalid"])

    def test_rejects_duplicate_uuid_values(self, log_id):
        with pytest.raises(ValidationError):
            service._normalize_uuid_list([log_id, str(log_id)])

    def test_uses_supplied_field_name(self):
        with pytest.raises(ValidationError) as exc_info:
            service._normalize_uuid_list([], "routing_log_ids")

        assert "routing_log_ids" in exc_info.value.message_dict


class TestValidateNonNegativeInteger:
    @pytest.mark.parametrize("value", [0, 1, 100, "0", "12", " 8 "])
    def test_accepts_non_negative_integer_values(self, value):
        result = service._validate_non_negative_integer(
            value,
            "priority",
        )

        assert isinstance(result, int)
        assert result >= 0

    def test_accepts_none_when_allowed(self):
        assert (
            service._validate_non_negative_integer(
                None,
                "priority",
                allow_none=True,
            )
            is None
        )

    @pytest.mark.parametrize(
        "value",
        [-1, "-1", True, False, 1.5, "1.5", "", "abc", None],
    )
    def test_rejects_invalid_values(self, value):
        with pytest.raises(ValidationError):
            service._validate_non_negative_integer(
                value,
                "priority",
            )

    def test_rejects_none_when_not_allowed(self):
        with pytest.raises(ValidationError):
            service._validate_non_negative_integer(
                None,
                "evaluation_duration_ms",
            )


class TestValidateChoice:
    def test_accepts_valid_decision(self):
        assert service._validate_choice(
            "routed",
            PaymentProviderRoutingLog.Decision.values,
            "decision",
        ) == PaymentProviderRoutingLog.Decision.ROUTED

    def test_strips_choice_value(self):
        assert service._validate_choice(
            " rejected ",
            PaymentProviderRoutingLog.Decision.values,
            "decision",
        ) == PaymentProviderRoutingLog.Decision.REJECTED

    @pytest.mark.parametrize("value", [None, "", "unknown", "ROUTED"])
    def test_rejects_invalid_decision(self, value):
        with pytest.raises(ValidationError):
            service._validate_choice(
                value,
                PaymentProviderRoutingLog.Decision.values,
                "decision",
            )


class TestDiagnosticNormalization:
    def test_strips_text(self):
        assert service._normalize_diagnostic_text(
            "  Routing failed  ",
            "reason",
        ) == "Routing failed"

    def test_converts_none_to_empty_string(self):
        assert service._normalize_diagnostic_text(
            None,
            "reason",
        ) == ""

    def test_rejects_non_string_value(self):
        with pytest.raises(ValidationError):
            service._normalize_diagnostic_text(123, "reason")


class TestValidateMetadata:
    def test_accepts_dictionary(self):
        metadata = {"attempt": 2, "provider": "example"}

        assert service._validate_metadata(metadata) is metadata

    @pytest.mark.parametrize("value", [None, [], (), "metadata", 1])
    def test_rejects_non_dictionary_metadata(self, value):
        with pytest.raises(ValidationError) as exc_info:
            service._validate_metadata(value)

        assert "metadata" in exc_info.value.message_dict


class TestValidateLogData:
    def test_validates_complete_create_data(self):
        result = service.validate_payment_provider_routing_log_data(
            {
                "decision": " rejected ",
                "selection_status": " not_selected ",
                "priority": "10",
                "reason": "  No provider matched. ",
                "error_code": None,
                "error_message": " ",
                "evaluation_duration_ms": "25",
                "metadata": {"attempt": 1},
            }
        )

        assert result == {
            "decision": PaymentProviderRoutingLog.Decision.REJECTED,
            "selection_status": (
                PaymentProviderRoutingLog.SelectionStatus.NOT_SELECTED
            ),
            "priority": 10,
            "reason": "No provider matched.",
            "error_code": "",
            "error_message": "",
            "evaluation_duration_ms": 25,
            "metadata": {"attempt": 1},
        }

    def test_requires_decision_for_non_partial_data(self):
        with pytest.raises(ValidationError) as exc_info:
            service.validate_payment_provider_routing_log_data({})

        assert "decision" in exc_info.value.message_dict

    def test_allows_empty_partial_data(self):
        assert service.validate_payment_provider_routing_log_data(
            {},
            partial=True,
        ) == {}

    def test_rejects_non_dictionary_data(self):
        with pytest.raises(ValidationError):
            service.validate_payment_provider_routing_log_data(
                [],
                partial=True,
            )

    def test_rejects_unknown_fields(self):
        with pytest.raises(ValidationError) as exc_info:
            service.validate_payment_provider_routing_log_data(
                {
                    "decision": "rejected",
                    "transaction_id": uuid4(),
                }
            )

        assert "transaction_id" in exc_info.value.message_dict

    def test_rejects_relationship_mutation_fields(self):
        immutable_fields = (
            "transaction",
            "transaction_id",
            "routing_configuration",
            "routing_configuration_id",
            "routing_rule",
            "routing_rule_id",
            "id",
            "created_at",
        )

        for field_name in immutable_fields:
            with pytest.raises(ValidationError):
                service.validate_payment_provider_routing_log_data(
                    {field_name: uuid4()},
                    partial=True,
                )

    @pytest.mark.parametrize(
        "decision",
        ["invalid", "", None],
    )
    def test_rejects_invalid_decision(self, decision):
        with pytest.raises(ValidationError):
            service.validate_payment_provider_routing_log_data(
                {"decision": decision}
            )

    def test_rejects_invalid_selection_status(self):
        with pytest.raises(ValidationError):
            service.validate_payment_provider_routing_log_data(
                {
                    "decision": "rejected",
                    "selection_status": "invalid",
                }
            )

    @pytest.mark.parametrize("field_name", ["priority", "evaluation_duration_ms"])
    @pytest.mark.parametrize("value", [-1, True, False, 1.5, "invalid"])
    def test_rejects_invalid_non_negative_fields(self, field_name, value):
        with pytest.raises(ValidationError):
            service.validate_payment_provider_routing_log_data(
                {
                    "decision": "rejected",
                    field_name: value,
                }
            )

    def test_allows_null_priority_and_duration(self):
        result = service.validate_payment_provider_routing_log_data(
            {
                "decision": "rejected",
                "priority": None,
                "evaluation_duration_ms": None,
            }
        )

        assert result["priority"] is None
        assert result["evaluation_duration_ms"] is None

    def test_rejects_non_string_diagnostic_fields(self):
        for field_name in ("reason", "error_code", "error_message"):
            with pytest.raises(ValidationError):
                service.validate_payment_provider_routing_log_data(
                    {
                        "decision": "rejected",
                        field_name: 123,
                    }
                )

    def test_rejects_non_dictionary_metadata(self):
        with pytest.raises(ValidationError):
            service.validate_payment_provider_routing_log_data(
                {
                    "decision": "rejected",
                    "metadata": [],
                }
            )

    def test_rejects_invalid_evaluated_at(self):
        with pytest.raises(ValidationError) as exc_info:
            service.validate_payment_provider_routing_log_data(
                {
                    "decision": "rejected",
                    "evaluated_at": "2026-01-01",
                }
            )

        assert "evaluated_at" in exc_info.value.message_dict

    def test_accepts_datetime_evaluated_at(self):
        evaluated_at = datetime.now(datetime_timezone.utc)

        result = service.validate_payment_provider_routing_log_data(
            {
                "decision": "rejected",
                "evaluated_at": evaluated_at,
            }
        )

        assert result["evaluated_at"] == evaluated_at


class TestSaveLog:
    @patch.object(PaymentProviderRoutingLog, "save")
    @patch.object(PaymentProviderRoutingLog, "full_clean")
    def test_validates_before_saving(self, full_clean, save, log_instance):
        result = service._save_log(log_instance)

        full_clean.assert_called_once_with()
        save.assert_called_once_with()
        assert result is log_instance

    @patch.object(
        PaymentProviderRoutingLog,
        "save",
        side_effect=IntegrityError("constraint failure"),
    )
    @patch.object(PaymentProviderRoutingLog, "full_clean")
    def test_translates_integrity_error(
        self,
        full_clean,
        save,
        log_instance,
    ):
        with pytest.raises(ValidationError):
            service._save_log(log_instance)

        full_clean.assert_called_once_with()
        save.assert_called_once_with()

    @patch.object(
        PaymentProviderRoutingLog,
        "full_clean",
        side_effect=ValidationError({"decision": "Invalid decision."}),
    )
    @patch.object(PaymentProviderRoutingLog, "save")
    def test_propagates_model_validation_error(
        self,
        save,
        full_clean,
        log_instance,
    ):
        with pytest.raises(ValidationError):
            service._save_log(log_instance)

        save.assert_not_called()


class TestGetLogForUpdate:
    @patch.object(PaymentProviderRoutingLog.objects, "select_for_update")
    def test_retrieves_and_locks_log(
        self,
        select_for_update,
        log_id,
        log_instance,
    ):
        queryset = MagicMock()
        select_for_update.return_value = queryset
        queryset.select_related.return_value = queryset
        queryset.filter.return_value.first.return_value = log_instance

        result = service._get_log_for_update(str(log_id))

        select_for_update.assert_called_once_with()
        queryset.select_related.assert_called_once()
        queryset.filter.assert_called_once_with(pk=log_id)
        assert result is log_instance

    @patch.object(PaymentProviderRoutingLog.objects, "select_for_update")
    def test_raises_when_log_does_not_exist(
        self,
        select_for_update,
        log_id,
    ):
        queryset = MagicMock()
        select_for_update.return_value = queryset
        queryset.select_related.return_value = queryset
        queryset.filter.return_value.first.return_value = None

        with pytest.raises(ValidationError) as exc_info:
            service._get_log_for_update(log_id)

        assert "log_id" in exc_info.value.message_dict

    def test_rejects_invalid_log_id(self):
        with pytest.raises(ValidationError) as exc_info:
            service._get_log_for_update("invalid")

        assert "log_id" in exc_info.value.message_dict


class TestCreatePaymentProviderRoutingLog:
    @patch.object(service, "_save_log")
    @patch.object(service, "PaymentProviderRoutingLog")
    def test_creates_log_with_required_relationships(
        self,
        model_class,
        save_log,
        transaction_id,
        configuration_id,
    ):
        log = MagicMock()
        model_class.return_value = log
        save_log.return_value = log

        result = service.create_payment_provider_routing_log(
            transaction_id=str(transaction_id),
            routing_configuration_id=str(configuration_id),
            decision="rejected",
            reason="No eligible provider.",
        )

        model_class.assert_called_once_with(
            transaction_id=transaction_id,
            routing_configuration_id=configuration_id,
            routing_rule_id=None,
            decision=PaymentProviderRoutingLog.Decision.REJECTED,
            reason="No eligible provider.",
        )
        save_log.assert_called_once_with(log)
        assert result is log

    @patch.object(service, "_save_log")
    @patch.object(service, "PaymentProviderRoutingLog")
    def test_creates_log_with_optional_rule(
        self,
        model_class,
        save_log,
        transaction_id,
        configuration_id,
        rule_id,
    ):
        log = MagicMock()
        model_class.return_value = log
        save_log.return_value = log

        service.create_payment_provider_routing_log(
            transaction_id=transaction_id,
            routing_configuration_id=configuration_id,
            routing_rule_id=str(rule_id),
            decision="rejected",
            reason="Rule did not match.",
        )

        model_class.assert_called_once_with(
            transaction_id=transaction_id,
            routing_configuration_id=configuration_id,
            routing_rule_id=rule_id,
            decision=PaymentProviderRoutingLog.Decision.REJECTED,
            reason="Rule did not match.",
        )

    @pytest.mark.parametrize(
        "field_name",
        ["transaction_id", "routing_configuration_id", "routing_rule_id"],
    )
    def test_rejects_invalid_relationship_uuid(
        self,
        field_name,
        transaction_id,
        configuration_id,
    ):
        values = {
            "transaction_id": transaction_id,
            "routing_configuration_id": configuration_id,
            "decision": "rejected",
            "reason": "No provider matched.",
        }
        values[field_name] = "invalid"

        with pytest.raises(ValidationError):
            service.create_payment_provider_routing_log(**values)

    def test_rejects_missing_required_relationship(self, configuration_id):
        with pytest.raises(ValidationError):
            service.create_payment_provider_routing_log(
                transaction_id=None,
                routing_configuration_id=configuration_id,
                decision="rejected",
                reason="No provider matched.",
            )

    def test_rejects_invalid_decision(
        self,
        transaction_id,
        configuration_id,
    ):
        with pytest.raises(ValidationError):
            service.create_payment_provider_routing_log(
                transaction_id=transaction_id,
                routing_configuration_id=configuration_id,
                decision="invalid",
            )

    @patch.object(service, "_save_log")
    @patch.object(service, "PaymentProviderRoutingLog")
    def test_normalizes_optional_diagnostics(
        self,
        model_class,
        save_log,
        transaction_id,
        configuration_id,
    ):
        model_class.return_value = MagicMock()

        service.create_payment_provider_routing_log(
            transaction_id=transaction_id,
            routing_configuration_id=configuration_id,
            decision="rejected",
            reason="  Not eligible  ",
            error_code="  PROVIDER_UNAVAILABLE  ",
            error_message="  No matching provider  ",
        )

        kwargs = model_class.call_args.kwargs
        assert kwargs["reason"] == "Not eligible"
        assert kwargs["error_code"] == "PROVIDER_UNAVAILABLE"
        assert kwargs["error_message"] == "No matching provider"

    @patch.object(service, "_save_log")
    @patch.object(service, "PaymentProviderRoutingLog")
    def test_passes_valid_metadata(
        self,
        model_class,
        save_log,
        transaction_id,
        configuration_id,
    ):
        model_class.return_value = MagicMock()
        metadata = {"attempt": 1, "source": "routing"}

        service.create_payment_provider_routing_log(
            transaction_id=transaction_id,
            routing_configuration_id=configuration_id,
            decision="rejected",
            metadata=metadata,
        )

        assert model_class.call_args.kwargs["metadata"] == metadata

    def test_rejects_invalid_metadata(
        self,
        transaction_id,
        configuration_id,
    ):
        with pytest.raises(ValidationError):
            service.create_payment_provider_routing_log(
                transaction_id=transaction_id,
                routing_configuration_id=configuration_id,
                decision="rejected",
                metadata=[],
            )


class TestUpdatePaymentProviderRoutingLog:
    @patch.object(service, "_save_log")
    @patch.object(service, "_get_log_for_update")
    def test_updates_mutable_fields(
        self,
        get_log,
        save_log,
        log_id,
        log_instance,
    ):
        get_log.return_value = log_instance
        save_log.return_value = log_instance

        result = service.update_payment_provider_routing_log(
            log_id,
            decision="failed",
            selection_status="error",
            error_code="TIMEOUT",
            error_message="Provider request timed out.",
            reason="Routing evaluation failed.",
            evaluation_duration_ms=500,
            metadata={"retryable": True},
        )

        assert log_instance.decision == "failed"
        assert log_instance.selection_status == "error"
        assert log_instance.error_code == "TIMEOUT"
        assert log_instance.error_message == "Provider request timed out."
        assert log_instance.reason == "Routing evaluation failed."
        assert log_instance.evaluation_duration_ms == 500
        assert log_instance.metadata == {"retryable": True}
        get_log.assert_called_once_with(log_id)
        save_log.assert_called_once_with(log_instance)
        assert result is log_instance

    def test_rejects_empty_update(self, log_id):
        with pytest.raises(ValidationError):
            service.update_payment_provider_routing_log(log_id)

    def test_rejects_immutable_relationship_updates(self, log_id):
        with pytest.raises(ValidationError):
            service.update_payment_provider_routing_log(
                log_id,
                transaction_id=uuid4(),
            )

    @patch.object(service, "_save_log")
    @patch.object(service, "_get_log_for_update")
    def test_rejects_invalid_update_before_retrieval(
        self,
        get_log,
        save_log,
        log_id,
    ):
        with pytest.raises(ValidationError):
            service.update_payment_provider_routing_log(
                log_id,
                priority=-1,
            )

        get_log.assert_not_called()
        save_log.assert_not_called()

    @patch.object(service, "_save_log")
    @patch.object(service, "_get_log_for_update")
    def test_revalidates_updated_log(
        self,
        get_log,
        save_log,
        log_id,
        log_instance,
    ):
        get_log.return_value = log_instance
        save_log.return_value = log_instance

        service.update_payment_provider_routing_log(
            log_id,
            decision="failed",
            error_code="ROUTING_ERROR",
        )

        save_log.assert_called_once_with(log_instance)


class TestDeletePaymentProviderRoutingLog:
    @patch.object(service, "_get_log_for_update")
    def test_deletes_existing_log(
        self,
        get_log,
        log_id,
        log_instance,
    ):
        get_log.return_value = log_instance

        result = service.delete_payment_provider_routing_log(log_id)

        get_log.assert_called_once_with(log_id)
        log_instance.delete.assert_called_once_with()
        assert result is True

    @patch.object(service, "_get_log_for_update")
    def test_propagates_missing_log_error(self, get_log, log_id):
        get_log.side_effect = ValidationError({"log_id": "Not found."})

        with pytest.raises(ValidationError):
            service.delete_payment_provider_routing_log(log_id)


class TestBulkCreatePaymentProviderRoutingLogs:
    @patch.object(service, "create_payment_provider_routing_log")
    def test_creates_all_entries(self, create_log, transaction_id, configuration_id):
        first_log = MagicMock()
        second_log = MagicMock()
        create_log.side_effect = [first_log, second_log]

        entries = [
            {
                "transaction_id": transaction_id,
                "routing_configuration_id": configuration_id,
                "decision": "rejected",
                "reason": "First entry.",
            },
            {
                "transaction_id": transaction_id,
                "routing_configuration_id": configuration_id,
                "decision": "failed",
                "error_code": "TIMEOUT",
            },
        ]

        result = service.bulk_create_payment_provider_routing_logs(entries)

        assert result == [first_log, second_log]
        assert create_log.call_count == 2

    @pytest.mark.parametrize("entries", [None, [], (), "invalid", {}])
    def test_rejects_empty_or_unsupported_entries(self, entries):
        with pytest.raises(ValidationError):
            service.bulk_create_payment_provider_routing_logs(entries)

    def test_rejects_non_dictionary_entry(self):
        with pytest.raises(ValidationError):
            service.bulk_create_payment_provider_routing_logs(
                [{"transaction_id": uuid4()}, "invalid"]
            )

    def test_rejects_missing_required_entry_fields(self):
        with pytest.raises(ValidationError):
            service.bulk_create_payment_provider_routing_logs(
                [{"transaction_id": uuid4()}]
            )

    @patch.object(
        service,
        "create_payment_provider_routing_log",
        side_effect=ValidationError({"decision": ["Invalid choice."]}),
    )
    def test_wraps_entry_validation_error(
        self,
        create_log,
        transaction_id,
        configuration_id,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.bulk_create_payment_provider_routing_logs(
                [
                    {
                        "transaction_id": transaction_id,
                        "routing_configuration_id": configuration_id,
                        "decision": "invalid",
                    }
                ]
            )

        assert "log_entries" in exc_info.value.message_dict

    @patch.object(service, "create_payment_provider_routing_log")
    def test_passes_optional_rule_and_fields(
        self,
        create_log,
        transaction_id,
        configuration_id,
        rule_id,
    ):
        entry = {
            "transaction_id": transaction_id,
            "routing_configuration_id": configuration_id,
            "routing_rule_id": rule_id,
            "decision": "rejected",
            "reason": "Rule rejected.",
        }

        service.bulk_create_payment_provider_routing_logs([entry])

        create_log.assert_called_once_with(
            transaction_id=transaction_id,
            routing_configuration_id=configuration_id,
            routing_rule_id=rule_id,
            decision="rejected",
            reason="Rule rejected.",
        )


class TestBulkUpdatePaymentProviderRoutingLogs:
    @patch.object(service, "_save_log")
    @patch.object(PaymentProviderRoutingLog.objects, "filter")
    @patch.object(PaymentProviderRoutingLog.objects, "select_for_update")
    def test_updates_all_requested_logs(
        self,
        select_for_update,
        filter_queryset,
        save_log,
        log_instance,
    ):
        second_log = MagicMock(spec=PaymentProviderRoutingLog)
        second_log.pk = uuid4()
        queryset = MagicMock()
        select_for_update.return_value = queryset
        queryset.select_related.return_value = queryset
        queryset.filter.return_value = queryset
        queryset.__iter__.return_value = [log_instance, second_log]
        save_log.side_effect = lambda log: log

        result = service.bulk_update_payment_provider_routing_logs(
            [log_instance.pk, second_log.pk],
            selection_status="not_selected",
            reason="No longer eligible.",
        )

        assert len(result) == 2
        assert log_instance.selection_status == "not_selected"
        assert log_instance.reason == "No longer eligible."
        assert second_log.selection_status == "not_selected"
        assert save_log.call_count == 2

    def test_rejects_invalid_ids(self):
        with pytest.raises(ValidationError):
            service.bulk_update_payment_provider_routing_logs(
                [],
                reason="Updated.",
            )

    def test_rejects_empty_updates(self, log_id):
        with pytest.raises(ValidationError):
            service.bulk_update_payment_provider_routing_logs([log_id])

    def test_rejects_invalid_update_data(self, log_id):
        with pytest.raises(ValidationError):
            service.bulk_update_payment_provider_routing_logs(
                [log_id],
                transaction_id=uuid4(),
            )

    @patch.object(PaymentProviderRoutingLog.objects, "select_for_update")
    def test_rejects_missing_log_ids(
        self,
        select_for_update,
        log_id,
    ):
        queryset = MagicMock()
        select_for_update.return_value = queryset
        queryset.select_related.return_value = queryset
        queryset.filter.return_value = []

        with pytest.raises(ValidationError) as exc_info:
            service.bulk_update_payment_provider_routing_logs(
                [log_id],
                reason="Updated.",
            )

        assert "log_ids" in exc_info.value.message_dict

    @patch.object(service, "_save_log")
    @patch.object(PaymentProviderRoutingLog.objects, "select_for_update")
    def test_saves_each_log_after_applying_updates(
        self,
        select_for_update,
        save_log,
        log_instance,
    ):
        queryset = MagicMock()
        select_for_update.return_value = queryset
        queryset.select_related.return_value = queryset
        queryset.filter.return_value = [log_instance]
        save_log.side_effect = lambda log: log

        service.bulk_update_payment_provider_routing_logs(
            [log_instance.pk],
            priority=7,
        )

        assert log_instance.priority == 7
        save_log.assert_called_once_with(log_instance)


class TestBulkDeletePaymentProviderRoutingLogs:
    @patch.object(PaymentProviderRoutingLog.objects, "filter")
    @patch.object(PaymentProviderRoutingLog.objects, "select_for_update")
    def test_deletes_all_requested_logs(
        self,
        select_for_update,
        filter_queryset,
        log_instance,
    ):
        queryset = MagicMock()
        select_for_update.return_value = queryset
        queryset.filter.return_value = [log_instance]
        filter_queryset.return_value.delete.return_value = (1, {})

        result = service.bulk_delete_payment_provider_routing_logs(
            [log_instance.pk]
        )

        assert result == 1
        filter_queryset.assert_called_once_with(pk__in=[log_instance.pk])
        filter_queryset.return_value.delete.assert_called_once_with()

    def test_rejects_empty_ids(self):
        with pytest.raises(ValidationError):
            service.bulk_delete_payment_provider_routing_logs([])

    @patch.object(PaymentProviderRoutingLog.objects, "select_for_update")
    def test_rejects_missing_ids(
        self,
        select_for_update,
        log_id,
    ):
        queryset = MagicMock()
        select_for_update.return_value = queryset
        queryset.filter.return_value = []

        with pytest.raises(ValidationError) as exc_info:
            service.bulk_delete_payment_provider_routing_logs([log_id])

        assert "log_ids" in exc_info.value.message_dict


class TestUpdateRoutingLogOutcome:
    @patch.object(service, "update_payment_provider_routing_log")
    def test_updates_selection_outcome(self, update_log, log_id):
        log = MagicMock()
        update_log.return_value = log

        result = service.update_payment_provider_routing_log_outcome(
            log_id,
            decision="rejected",
            selection_status="not_selected",
            reason="Provider did not match.",
            error_code="NO_MATCH",
            error_message="No eligible provider.",
            evaluation_duration_ms=50,
            metadata={"evaluated": True},
        )

        update_log.assert_called_once_with(
            log_id,
            decision="rejected",
            selection_status="not_selected",
            reason="Provider did not match.",
            error_code="NO_MATCH",
            error_message="No eligible provider.",
            evaluation_duration_ms=50,
            metadata={"evaluated": True},
        )
        assert result is log

    @patch.object(service, "update_payment_provider_routing_log")
    def test_omits_unsupplied_optional_fields(self, update_log, log_id):
        service.update_payment_provider_routing_log_outcome(
            log_id,
            selection_status="selected",
        )

        update_log.assert_called_once_with(
            log_id,
            selection_status="selected",
        )

    @patch.object(service, "update_payment_provider_routing_log")
    def test_rejects_missing_required_selection_status(
        self,
        update_log,
        log_id,
    ):
        with pytest.raises(TypeError):
            service.update_payment_provider_routing_log_outcome(log_id)

        update_log.assert_not_called()


class TestMarkRoutingLogFailed:
    @patch.object(service, "update_payment_provider_routing_log")
    def test_marks_log_failed_with_error_code(self, update_log, log_id):
        log = MagicMock()
        update_log.return_value = log

        result = service.mark_payment_provider_routing_log_failed(
            log_id,
            error_code="PROVIDER_TIMEOUT",
            error_message="Provider did not respond.",
            reason="Routing attempt failed.",
            evaluation_duration_ms=300,
            metadata={"retryable": True},
        )

        update_log.assert_called_once_with(
            log_id,
            decision=PaymentProviderRoutingLog.Decision.FAILED,
            selection_status=PaymentProviderRoutingLog.SelectionStatus.ERROR,
            error_code="PROVIDER_TIMEOUT",
            error_message="Provider did not respond.",
            reason="Routing attempt failed.",
            evaluation_duration_ms=300,
            metadata={"retryable": True},
        )
        assert result is log

    @pytest.mark.parametrize(
        "diagnostics",
        [
            {"error_code": "", "error_message": "", "reason": ""},
            {"error_code": " ", "error_message": " ", "reason": " "},
        ],
    )
    def test_requires_at_least_one_diagnostic(
        self,
        diagnostics,
        log_id,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.mark_payment_provider_routing_log_failed(
                log_id,
                **diagnostics,
            )

        assert "error_message" in exc_info.value.message_dict

    @patch.object(service, "update_payment_provider_routing_log")
    def test_accepts_reason_as_only_diagnostic(self, update_log, log_id):
        service.mark_payment_provider_routing_log_failed(
            log_id,
            reason="Provider routing could not complete.",
        )

        assert update_log.call_args.kwargs["reason"] == (
            "Provider routing could not complete."
        )

    @patch.object(service, "update_payment_provider_routing_log")
    def test_accepts_error_code_as_only_diagnostic(self, update_log, log_id):
        service.mark_payment_provider_routing_log_failed(
            log_id,
            error_code="ROUTING_FAILURE",
        )

        assert update_log.call_args.kwargs["error_code"] == "ROUTING_FAILURE"

    @patch.object(service, "update_payment_provider_routing_log")
    def test_accepts_error_message_as_only_diagnostic(self, update_log, log_id):
        service.mark_payment_provider_routing_log_failed(
            log_id,
            error_message="Routing failed.",
        )

        assert update_log.call_args.kwargs["error_message"] == "Routing failed."


class TestMarkRoutingLogSelected:
    @patch.object(service, "update_payment_provider_routing_log")
    def test_marks_log_selected(self, update_log, log_id):
        log = MagicMock()
        update_log.return_value = log

        result = service.mark_payment_provider_routing_log_selected(
            log_id,
            reason="Provider selected.",
            evaluation_duration_ms=120,
            metadata={"provider": "primary"},
        )

        update_log.assert_called_once_with(
            log_id,
            decision=PaymentProviderRoutingLog.Decision.ROUTED,
            selection_status=PaymentProviderRoutingLog.SelectionStatus.SELECTED,
            reason="Provider selected.",
            evaluation_duration_ms=120,
            metadata={"provider": "primary"},
        )
        assert result is log

    @patch.object(service, "update_payment_provider_routing_log")
    def test_omits_optional_fields_when_not_supplied(self, update_log, log_id):
        service.mark_payment_provider_routing_log_selected(log_id)

        update_log.assert_called_once_with(
            log_id,
            decision=PaymentProviderRoutingLog.Decision.ROUTED,
            selection_status=PaymentProviderRoutingLog.SelectionStatus.SELECTED,
            reason="",
        )


class TestMarkRoutingLogPending:
    @patch.object(service, "update_payment_provider_routing_log")
    def test_marks_log_pending(self, update_log, log_id):
        log = MagicMock()
        update_log.return_value = log

        result = service.mark_payment_provider_routing_log_pending(
            log_id,
            reason="Waiting for provider evaluation.",
            metadata={"stage": "evaluation"},
        )

        update_log.assert_called_once_with(
            log_id,
            selection_status=PaymentProviderRoutingLog.SelectionStatus.PENDING,
            reason="Waiting for provider evaluation.",
            metadata={"stage": "evaluation"},
        )
        assert result is log

    @patch.object(service, "update_payment_provider_routing_log")
    def test_omits_metadata_when_not_supplied(self, update_log, log_id):
        service.mark_payment_provider_routing_log_pending(log_id)

        update_log.assert_called_once_with(
            log_id,
            selection_status=PaymentProviderRoutingLog.SelectionStatus.PENDING,
            reason="",
        )


class TestGetRoutingLogOrRaise:
    @patch.object(service, "get_payment_provider_routing_log")
    def test_returns_existing_log(self, get_log, log_id, log_instance):
        get_log.return_value = log_instance

        result = service.get_payment_provider_routing_log_or_raise(str(log_id))

        get_log.assert_called_once_with(log_id)
        assert result is log_instance

    @patch.object(service, "get_payment_provider_routing_log")
    def test_raises_when_log_is_missing(self, get_log, log_id):
        get_log.return_value = None

        with pytest.raises(ValidationError) as exc_info:
            service.get_payment_provider_routing_log_or_raise(log_id)

        assert "log_id" in exc_info.value.message_dict

    def test_rejects_invalid_log_id_before_selector_call(self):
        with pytest.raises(ValidationError):
            service.get_payment_provider_routing_log_or_raise("invalid")


class TestGetRoutingLogsOrRaise:
    @patch.object(service, "get_payment_provider_routing_logs_by_ids")
    def test_returns_all_requested_logs(
        self,
        get_logs,
        log_id,
        log_instance,
    ):
        queryset = MagicMock()
        queryset.values_list.return_value = [log_id]
        get_logs.return_value = queryset

        result = service.get_payment_provider_routing_logs_or_raise([log_id])

        get_logs.assert_called_once_with([log_id])
        assert result is queryset

    @patch.object(service, "get_payment_provider_routing_logs_by_ids")
    def test_raises_when_any_log_is_missing(
        self,
        get_logs,
        log_id,
    ):
        queryset = MagicMock()
        queryset.values_list.return_value = []
        get_logs.return_value = queryset

        with pytest.raises(ValidationError) as exc_info:
            service.get_payment_provider_routing_logs_or_raise([log_id])

        assert "log_ids" in exc_info.value.message_dict

    def test_rejects_duplicate_ids(self, log_id):
        with pytest.raises(ValidationError):
            service.get_payment_provider_routing_logs_or_raise(
                [log_id, log_id]
            )


class TestGetLogsForTransactionOrRaise:
    @patch.object(service, "get_payment_provider_routing_logs_by_transaction")
    def test_delegates_to_transaction_selector(
        self,
        get_logs,
        transaction_id,
    ):
        queryset = MagicMock()
        get_logs.return_value = queryset

        result = service.get_payment_provider_routing_logs_for_transaction_or_raise(
            str(transaction_id),
            decision="rejected",
            selection_status="not_selected",
            order_by="-evaluated_at",
        )

        get_logs.assert_called_once_with(
            transaction_id,
            decision="rejected",
            selection_status="not_selected",
            order_by="-evaluated_at",
        )
        assert result is queryset

    def test_rejects_invalid_transaction_id(self):
        with pytest.raises(ValidationError):
            service.get_payment_provider_routing_logs_for_transaction_or_raise(
                "invalid"
            )


class TestValidateRoutingLogRelationships:
    @patch.object(PaymentProviderRoutingLog, "full_clean")
    @patch.object(service, "PaymentProviderRoutingLog")
    def test_builds_and_validates_unsaved_log(
        self,
        model_class,
        full_clean,
        transaction_id,
        configuration_id,
        rule_id,
    ):
        log = MagicMock()
        model_class.return_value = log

        result = service.validate_payment_provider_routing_log_relationships(
            transaction_id=str(transaction_id),
            routing_configuration_id=str(configuration_id),
            routing_rule_id=str(rule_id),
        )

        model_class.assert_called_once_with(
            transaction_id=transaction_id,
            routing_configuration_id=configuration_id,
            routing_rule_id=rule_id,
            decision=PaymentProviderRoutingLog.Decision.ROUTED,
            selection_status=PaymentProviderRoutingLog.SelectionStatus.PENDING,
            metadata={},
        )
        full_clean.assert_called_once_with()
        assert result is log

    @patch.object(PaymentProviderRoutingLog, "full_clean")
    @patch.object(service, "PaymentProviderRoutingLog")
    def test_uses_null_rule_when_not_supplied(
        self,
        model_class,
        full_clean,
        transaction_id,
        configuration_id,
    ):
        model_class.return_value = MagicMock()

        service.validate_payment_provider_routing_log_relationships(
            transaction_id=transaction_id,
            routing_configuration_id=configuration_id,
        )

        assert model_class.call_args.kwargs["routing_rule_id"] is None

    def test_rejects_invalid_transaction_id(self, configuration_id):
        with pytest.raises(ValidationError):
            service.validate_payment_provider_routing_log_relationships(
                transaction_id="invalid",
                routing_configuration_id=configuration_id,
            )

    def test_rejects_invalid_configuration_id(self, transaction_id):
        with pytest.raises(ValidationError):
            service.validate_payment_provider_routing_log_relationships(
                transaction_id=transaction_id,
                routing_configuration_id="invalid",
            )

    def test_rejects_invalid_rule_id(
        self,
        transaction_id,
        configuration_id,
    ):
        with pytest.raises(ValidationError):
            service.validate_payment_provider_routing_log_relationships(
                transaction_id=transaction_id,
                routing_configuration_id=configuration_id,
                routing_rule_id="invalid",
            )

    @patch.object(
        PaymentProviderRoutingLog,
        "full_clean",
        side_effect=ValidationError({"routing_configuration": "Invalid provider."}),
    )
    @patch.object(service, "PaymentProviderRoutingLog")
    def test_propagates_relationship_validation_error(
        self,
        model_class,
        full_clean,
        transaction_id,
        configuration_id,
    ):
        model_class.return_value = MagicMock()

        with pytest.raises(ValidationError) as exc_info:
            service.validate_payment_provider_routing_log_relationships(
                transaction_id=transaction_id,
                routing_configuration_id=configuration_id,
            )

        assert "routing_configuration" in exc_info.value.message_dict


class TestSelectorWrappers:
    @pytest.mark.parametrize(
        ("service_function", "selector_name", "args", "kwargs"),
        [
            (
                service.get_payment_provider_routing_logs,
                "get_payment_provider_routing_logs",
                (),
                {"decision": "rejected"},
            ),
            (
                service.get_payment_provider_routing_log_queryset,
                "get_payment_provider_routing_log_queryset",
                (),
                {"provider_id": uuid4()},
            ),
            (
                service.get_payment_provider_routing_logs_by_configuration,
                "get_payment_provider_routing_logs_by_configuration",
                (uuid4(),),
                {"decision": "rejected"},
            ),
            (
                service.get_payment_provider_routing_logs_by_rule,
                "get_payment_provider_routing_logs_by_rule",
                (uuid4(),),
                {"selection_status": "selected"},
            ),
            (
                service.get_payment_provider_routing_logs_by_provider,
                "get_payment_provider_routing_logs_by_provider",
                (uuid4(),),
                {"environment": "LIVE"},
            ),
            (
                service.get_payment_provider_routing_logs_by_environment,
                "get_payment_provider_routing_logs_by_environment",
                ("LIVE",),
                {"decision": "routed"},
            ),
            (
                service.get_payment_provider_routing_logs_by_decision,
                "get_payment_provider_routing_logs_by_decision",
                ("failed",),
                {"environment": "LIVE"},
            ),
            (
                service.get_payment_provider_routing_logs_by_selection_status,
                "get_payment_provider_routing_logs_by_selection_status",
                ("pending",),
                {"environment": "TEST"},
            ),
            (
                service.get_failed_payment_provider_routing_logs,
                "get_failed_payment_provider_routing_logs",
                (),
                {"environment": "LIVE"},
            ),
            (
                service.get_successful_payment_provider_routing_logs,
                "get_successful_payment_provider_routing_logs",
                (),
                {"provider_id": uuid4()},
            ),
            (
                service.get_pending_payment_provider_routing_logs,
                "get_pending_payment_provider_routing_logs",
                (),
                {"environment": "TEST"},
            ),
            (
                service.get_payment_provider_routing_logs_with_errors,
                "get_payment_provider_routing_logs_with_errors",
                (),
                {"error_code": "TIMEOUT"},
            ),
            (
                service.get_payment_provider_routing_logs_by_priority_range,
                "get_payment_provider_routing_logs_by_priority_range",
                (1, 10),
                {"provider_id": uuid4()},
            ),
            (
                service.get_payment_provider_routing_logs_by_duration_range,
                "get_payment_provider_routing_logs_by_duration_range",
                (10, 100),
                {"environment": "LIVE"},
            ),
            (
                service.get_payment_provider_routing_logs_evaluated_between,
                "get_payment_provider_routing_logs_evaluated_between",
                (
                    datetime(2026, 1, 1, tzinfo=datetime_timezone.utc),
                    datetime(2026, 1, 31, tzinfo=datetime_timezone.utc),
                ),
                {},
            ),
            (
                service.get_payment_provider_routing_logs_created_between,
                "get_payment_provider_routing_logs_created_between",
                (
                    datetime(2026, 1, 1, tzinfo=datetime_timezone.utc),
                    datetime(2026, 1, 31, tzinfo=datetime_timezone.utc),
                ),
                {},
            ),
            (
                service.search_payment_provider_routing_logs,
                "search_payment_provider_routing_logs",
                ("transaction reference",),
                {"decision": "routed"},
            ),
            (
                service.get_recent_payment_provider_routing_logs,
                "get_recent_payment_provider_routing_logs",
                (),
                {"limit": 5},
            ),
            (
                service.get_latest_payment_provider_routing_log,
                "get_latest_payment_provider_routing_log",
                (),
                {"provider_id": uuid4()},
            ),
            (
                service.get_first_payment_provider_routing_log,
                "get_first_payment_provider_routing_log",
                (),
                {"transaction_id": uuid4()},
            ),
            (
                service.get_payment_provider_routing_logs_for_transaction_audit,
                "get_payment_provider_routing_logs_for_transaction_audit",
                (uuid4(),),
                {},
            ),
            (
                service.count_payment_provider_routing_logs,
                "count_payment_provider_routing_logs",
                (),
                {"decision": "failed"},
            ),
            (
                service.get_payment_provider_routing_log_ids,
                "get_payment_provider_routing_log_ids",
                (),
                {"decision": "routed"},
            ),
            (
                service.get_payment_provider_routing_log_values,
                "get_payment_provider_routing_log_values",
                (["id", "decision"],),
                {},
            ),
            (
                service.get_payment_provider_routing_log_values_list,
                "get_payment_provider_routing_log_values_list",
                ("decision",),
                {},
            ),
            (
                service.get_payment_provider_routing_logs_by_ids,
                "get_payment_provider_routing_logs_by_ids",
                ([uuid4()],),
                {},
            ),
            (
                service.get_payment_provider_routing_logs_by_transaction,
                "get_payment_provider_routing_logs_by_transaction",
                (uuid4(),),
                {},
            ),
        ],
    )
    def test_delegates_to_selector(
        self,
        service_function,
        selector_name,
        args,
        kwargs,
    ):
        with patch.object(service, selector_name) as selector:
            expected = MagicMock()
            selector.return_value = expected

            result = service_function(*args, **kwargs)

        selector.assert_called_once_with(*args, **kwargs)
        assert result is expected

    @patch.object(service, "payment_provider_routing_log_exists")
    def test_exists_wrapper(self, exists):
        exists.return_value = True

        result = service.payment_provider_routing_log_exists(uuid4())

        assert result is True
        exists.assert_called_once()

    @patch.object(service, "payment_provider_routing_logs_exist_for_transaction")
    def test_exists_for_transaction_wrapper(self, exists):
        exists.return_value = True
        transaction_id = uuid4()

        result = service.payment_provider_routing_logs_exist_for_transaction(
            transaction_id,
            decision="failed",
            selection_status="error",
        )

        assert result is True
        exists.assert_called_once_with(
            transaction_id,
            decision="failed",
            selection_status="error",
        )


class TestSelectorWrapperImports:
    def test_all_expected_selector_functions_are_available(self):
        expected_functions = (
            "count_payment_provider_routing_logs",
            "get_failed_payment_provider_routing_logs",
            "get_first_payment_provider_routing_log",
            "get_latest_payment_provider_routing_log",
            "get_payment_provider_routing_log",
            "get_payment_provider_routing_log_ids",
            "get_payment_provider_routing_log_queryset",
            "get_payment_provider_routing_log_values",
            "get_payment_provider_routing_log_values_list",
            "get_payment_provider_routing_logs",
            "get_payment_provider_routing_logs_by_configuration",
            "get_payment_provider_routing_logs_by_decision",
            "get_payment_provider_routing_logs_by_duration_range",
            "get_payment_provider_routing_logs_by_environment",
            "get_payment_provider_routing_logs_by_ids",
            "get_payment_provider_routing_logs_by_priority_range",
            "get_payment_provider_routing_logs_by_provider",
            "get_payment_provider_routing_logs_by_rule",
            "get_payment_provider_routing_logs_by_selection_status",
            "get_payment_provider_routing_logs_by_transaction",
            "get_payment_provider_routing_logs_created_between",
            "get_payment_provider_routing_logs_evaluated_between",
            "get_payment_provider_routing_logs_for_transaction_audit",
            "get_payment_provider_routing_logs_with_errors",
            "get_pending_payment_provider_routing_logs",
            "get_recent_payment_provider_routing_logs",
            "get_successful_payment_provider_routing_logs",
            "payment_provider_routing_log_exists",
            "payment_provider_routing_logs_exist_for_transaction",
            "search_payment_provider_routing_logs",
        )

        for function_name in expected_functions:
            assert callable(getattr(service, function_name))


class TestModelChoiceCompatibility:
    def test_service_accepts_every_model_decision(self):
        for decision in PaymentProviderRoutingLog.Decision.values:
            result = service.validate_payment_provider_routing_log_data(
                {"decision": decision}
            )
            assert result["decision"] == decision

    def test_service_accepts_every_model_selection_status(self):
        for selection_status in PaymentProviderRoutingLog.SelectionStatus.values:
            result = service.validate_payment_provider_routing_log_data(
                {
                    "decision": "rejected",
                    "selection_status": selection_status,
                }
            )
            assert result["selection_status"] == selection_status

    def test_mutable_fields_match_service_contract(self):
        assert service.MUTABLE_LOG_FIELDS == {
            "decision",
            "selection_status",
            "priority",
            "reason",
            "error_code",
            "error_message",
            "evaluation_duration_ms",
            "evaluated_at",
            "metadata",
        }