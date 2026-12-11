from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction as db_transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_routing.payment_provider_routing_log import (
    PaymentProviderRoutingLog,
)
from core.finance.payment_providers.tests.factories.payment_provider_routing_log_factory import (
    PaymentProviderRoutingLogFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderRoutingLogCreation:
    def test_factory_creates_valid_routing_log(self):
        routing_log = PaymentProviderRoutingLogFactory()

        assert routing_log.pk is not None
        assert routing_log.transaction_id is not None
        assert routing_log.routing_configuration_id is not None
        assert routing_log.routing_rule is None
        assert routing_log.decision == PaymentProviderRoutingLog.Decision.ROUTED
        assert (
            routing_log.selection_status
            == PaymentProviderRoutingLog.SelectionStatus.SELECTED
        )
        assert routing_log.created_at is not None
        assert routing_log.evaluated_at is not None

    def test_factory_uses_matching_provider(self):
        routing_log = PaymentProviderRoutingLogFactory()

        assert (
            routing_log.transaction.provider_id
            == routing_log.routing_configuration.provider_id
        )

    def test_factory_uses_matching_environment(self):
        routing_log = PaymentProviderRoutingLogFactory()

        assert (
            routing_log.transaction.environment.upper()
            == routing_log.routing_configuration.environment.upper()
        )

    def test_factory_creates_live_environment_log(self):
        routing_log = PaymentProviderRoutingLogFactory(live_environment=True)

        assert (
            routing_log.transaction.environment
            == routing_log.transaction.Environment.LIVE
        )
        assert (
            routing_log.routing_configuration.environment
            == routing_log.routing_configuration.Environment.LIVE
        )
        assert (
            routing_log.transaction.provider_id
            == routing_log.routing_configuration.provider_id
        )

    def test_factory_creates_failed_log_with_diagnostics(self):
        routing_log = PaymentProviderRoutingLogFactory(failed=True)

        assert routing_log.decision == PaymentProviderRoutingLog.Decision.FAILED
        assert (
            routing_log.selection_status
            == PaymentProviderRoutingLog.SelectionStatus.ERROR
        )
        assert routing_log.reason or routing_log.error_code or routing_log.error_message

    def test_factory_creates_log_without_optional_values(self):
        routing_log = PaymentProviderRoutingLogFactory(
            without_priority=True,
            without_duration=True,
            without_metadata=True,
        )

        assert routing_log.priority is None
        assert routing_log.evaluation_duration_ms is None
        assert routing_log.metadata == {}

    @pytest.mark.parametrize(
        ("trait", "expected_decision"),
        [
            ("routed", PaymentProviderRoutingLog.Decision.ROUTED),
            ("rejected", PaymentProviderRoutingLog.Decision.REJECTED),
            ("skipped", PaymentProviderRoutingLog.Decision.SKIPPED),
            ("failed", PaymentProviderRoutingLog.Decision.FAILED),
            ("fallback", PaymentProviderRoutingLog.Decision.FALLBACK),
            ("retry", PaymentProviderRoutingLog.Decision.RETRY),
        ],
    )
    def test_factory_supports_each_decision(self, trait, expected_decision):
        routing_log = PaymentProviderRoutingLogFactory(**{trait: True})

        assert routing_log.decision == expected_decision

    @pytest.mark.parametrize(
        ("trait", "expected_status"),
        [
            ("routed", PaymentProviderRoutingLog.SelectionStatus.SELECTED),
            ("skipped", PaymentProviderRoutingLog.SelectionStatus.NOT_SELECTED),
            ("unavailable", PaymentProviderRoutingLog.SelectionStatus.UNAVAILABLE),
            ("ineligible", PaymentProviderRoutingLog.SelectionStatus.INELIGIBLE),
            ("failed", PaymentProviderRoutingLog.SelectionStatus.ERROR),
            ("pending", PaymentProviderRoutingLog.SelectionStatus.PENDING),
        ],
    )
    def test_factory_supports_each_selection_status(self, trait, expected_status):
        routing_log = PaymentProviderRoutingLogFactory(**{trait: True})

        assert routing_log.selection_status == expected_status


class TestPaymentProviderRoutingLogFields:
    def test_primary_key_is_uuid(self):
        routing_log = PaymentProviderRoutingLogFactory()

        assert routing_log.pk is not None
        assert len(str(routing_log.pk)) == 36

    def test_selection_status_model_default_is_pending(self):
        field = PaymentProviderRoutingLog._meta.get_field("selection_status")

        assert field.default == PaymentProviderRoutingLog.SelectionStatus.PENDING

    def test_metadata_model_default_is_dictionary(self):
        field = PaymentProviderRoutingLog._meta.get_field("metadata")

        assert field.default() == {}

    def test_priority_is_nullable(self):
        field = PaymentProviderRoutingLog._meta.get_field("priority")

        assert field.null is True
        assert field.blank is True

    def test_evaluation_duration_is_nullable(self):
        field = PaymentProviderRoutingLog._meta.get_field("evaluation_duration_ms")

        assert field.null is True
        assert field.blank is True

    def test_routing_rule_is_nullable_and_optional(self):
        field = PaymentProviderRoutingLog._meta.get_field("routing_rule")

        assert field.null is True
        assert field.blank is True

    def test_evaluated_at_is_populated(self):
        routing_log = PaymentProviderRoutingLogFactory()

        assert routing_log.evaluated_at is not None

    def test_created_at_is_populated(self):
        routing_log = PaymentProviderRoutingLogFactory()

        assert routing_log.created_at is not None

    def test_string_representation_contains_transaction_and_display_values(self):
        routing_log = PaymentProviderRoutingLogFactory()

        assert routing_log.transaction.reference in str(routing_log)
        assert routing_log.get_decision_display() in str(routing_log)
        assert routing_log.get_selection_status_display() in str(routing_log)

    def test_verbose_names(self):
        assert (
            PaymentProviderRoutingLog._meta.verbose_name
            == "Payment Provider Routing Log"
        )
        assert (
            PaymentProviderRoutingLog._meta.verbose_name_plural
            == "Payment Provider Routing Logs"
        )

    def test_database_table_name(self):
        assert (
            PaymentProviderRoutingLog._meta.db_table
            == "payment_provider_routing_logs"
        )

    def test_model_ordering(self):
        assert PaymentProviderRoutingLog._meta.ordering == (
            "-evaluated_at",
            "-created_at",
        )


class TestPaymentProviderRoutingLogValidation:
    def test_invalid_decision_is_rejected(self):
        routing_log = PaymentProviderRoutingLogFactory.build(
            decision="invalid_decision",
        )

        with pytest.raises(ValidationError) as exc_info:
            routing_log.clean()

        assert "decision" in exc_info.value.message_dict

    def test_invalid_selection_status_is_rejected(self):
        routing_log = PaymentProviderRoutingLogFactory.build(
            selection_status="invalid_status",
        )

        with pytest.raises(ValidationError) as exc_info:
            routing_log.clean()

        assert "selection_status" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "metadata",
        [
            None,
            [],
            ["invalid", "metadata"],
            "invalid",
            42,
        ],
    )
    def test_non_dictionary_metadata_is_rejected(self, metadata):
        routing_log = PaymentProviderRoutingLogFactory.build(
            metadata=metadata,
        )

        with pytest.raises(ValidationError) as exc_info:
            routing_log.clean()

        assert "metadata" in exc_info.value.message_dict

    @pytest.mark.parametrize("priority", [-1, True])
    def test_invalid_priority_is_rejected(self, priority):
        routing_log = PaymentProviderRoutingLogFactory.build(
            priority=priority,
        )

        with pytest.raises(ValidationError) as exc_info:
            routing_log.clean()

        assert "priority" in exc_info.value.message_dict

    @pytest.mark.parametrize("duration", [-1, True])
    def test_invalid_evaluation_duration_is_rejected(self, duration):
        routing_log = PaymentProviderRoutingLogFactory.build(
            evaluation_duration_ms=duration,
        )

        with pytest.raises(ValidationError) as exc_info:
            routing_log.clean()

        assert "evaluation_duration_ms" in exc_info.value.message_dict

    def test_failed_decision_requires_diagnostic_information(self):
        routing_log = PaymentProviderRoutingLogFactory.build(
            decision=PaymentProviderRoutingLog.Decision.FAILED,
            reason="",
            error_code="",
            error_message="",
        )

        with pytest.raises(ValidationError) as exc_info:
            routing_log.clean()

        assert "error_message" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("error_code", "ROUTING_ERROR"),
            ("error_message", "Routing evaluation failed."),
            ("reason", "Provider selection failed."),
        ],
    )
    def test_failed_decision_accepts_any_diagnostic_field(self, field, value):
        routing_log = PaymentProviderRoutingLogFactory.build(
            decision=PaymentProviderRoutingLog.Decision.FAILED,
            reason="",
            error_code="",
            error_message="",
        )
        setattr(routing_log, field, value)

        routing_log.clean()

    @pytest.mark.parametrize(
        "selection_status",
        [
            PaymentProviderRoutingLog.SelectionStatus.NOT_SELECTED,
            PaymentProviderRoutingLog.SelectionStatus.UNAVAILABLE,
            PaymentProviderRoutingLog.SelectionStatus.INELIGIBLE,
            PaymentProviderRoutingLog.SelectionStatus.ERROR,
        ],
    )
    def test_routed_decision_rejects_incompatible_selection_status(
        self,
        selection_status,
    ):
        routing_log = PaymentProviderRoutingLogFactory.build(
            decision=PaymentProviderRoutingLog.Decision.ROUTED,
            selection_status=selection_status,
        )

        with pytest.raises(ValidationError) as exc_info:
            routing_log.clean()

        assert "selection_status" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "selection_status",
        [
            PaymentProviderRoutingLog.SelectionStatus.SELECTED,
            PaymentProviderRoutingLog.SelectionStatus.PENDING,
        ],
    )
    def test_routed_decision_accepts_selected_or_pending_status(
        self,
        selection_status,
    ):
        routing_log = PaymentProviderRoutingLogFactory.build(
            decision=PaymentProviderRoutingLog.Decision.ROUTED,
            selection_status=selection_status,
        )

        routing_log.clean()

    def test_clean_strips_reason(self):
        routing_log = PaymentProviderRoutingLogFactory.build(
            reason="  Provider selected  ",
        )

        routing_log.clean()

        assert routing_log.reason == "Provider selected"

    def test_clean_strips_error_code(self):
        routing_log = PaymentProviderRoutingLogFactory.build(
            error_code="  ROUTING_ERROR  ",
        )

        routing_log.clean()

        assert routing_log.error_code == "ROUTING_ERROR"

    def test_clean_strips_error_message(self):
        routing_log = PaymentProviderRoutingLogFactory.build(
            error_message="  Routing failed.  ",
        )

        routing_log.clean()

        assert routing_log.error_message == "Routing failed."

    def test_transaction_and_configuration_must_have_same_provider(self):
        routing_log = PaymentProviderRoutingLogFactory()
        other_log = PaymentProviderRoutingLogFactory()

        routing_log.routing_configuration = other_log.routing_configuration

        with pytest.raises(ValidationError) as exc_info:
            routing_log.clean()

        assert "routing_configuration" in exc_info.value.message_dict

    def test_transaction_and_configuration_must_have_same_environment(self):
        routing_log = PaymentProviderRoutingLogFactory()
        routing_log.routing_configuration.environment = (
            routing_log.routing_configuration.Environment.LIVE
        )

        with pytest.raises(ValidationError) as exc_info:
            routing_log.clean()

        assert "routing_configuration" in exc_info.value.message_dict

    def test_environment_comparison_is_case_insensitive(self):
        routing_log = PaymentProviderRoutingLogFactory()
        routing_log.transaction.environment = (
            routing_log.transaction.environment.lower()
        )
        routing_log.routing_configuration.environment = (
            routing_log.transaction.environment.upper()
        )

        routing_log.clean()

    def test_matching_provider_and_environment_are_valid(self):
        routing_log = PaymentProviderRoutingLogFactory()

        routing_log.clean()

    def test_save_normalizes_diagnostic_text(self):
        routing_log = PaymentProviderRoutingLogFactory(
            reason="  Provider selected  ",
            error_code="  ROUTING_ERROR  ",
            error_message="  Routing failed.  ",
        )

        routing_log.refresh_from_db()

        assert routing_log.reason == "Provider selected"
        assert routing_log.error_code == "ROUTING_ERROR"
        assert routing_log.error_message == "Routing failed."


class TestPaymentProviderRoutingLogRelationships:
    def test_transaction_reverse_relationship(self):
        routing_log = PaymentProviderRoutingLogFactory()

        assert routing_log in routing_log.transaction.routing_logs.all()

    def test_configuration_reverse_relationship(self):
        routing_log = PaymentProviderRoutingLogFactory()

        assert routing_log in routing_log.routing_configuration.routing_logs.all()

    def test_transaction_deletion_cascades_to_routing_log(self):
        routing_log = PaymentProviderRoutingLogFactory()
        routing_log_id = routing_log.pk

        routing_log.transaction.delete()

        assert not PaymentProviderRoutingLog.objects.filter(
            pk=routing_log_id,
        ).exists()

    def test_configuration_deletion_is_protected(self):
        routing_log = PaymentProviderRoutingLogFactory()
        routing_log_id = routing_log.pk
        configuration = routing_log.routing_configuration

        with pytest.raises(Exception) as exc_info:
            configuration.delete()

        assert exc_info.type.__name__ == "ProtectedError"
        assert PaymentProviderRoutingLog.objects.filter(
            pk=routing_log_id,
        ).exists()

    def test_routing_rule_can_be_omitted(self):
        routing_log = PaymentProviderRoutingLogFactory(routing_rule=None)

        assert routing_log.routing_rule is None
        assert routing_log.routing_rule_id is None


class TestPaymentProviderRoutingLogPersistence:
    def test_save_persists_model_fields(self):
        routing_log = PaymentProviderRoutingLogFactory()

        persisted_log = PaymentProviderRoutingLog.objects.get(pk=routing_log.pk)

        assert persisted_log.transaction_id == routing_log.transaction_id
        assert (
            persisted_log.routing_configuration_id
            == routing_log.routing_configuration_id
        )
        assert persisted_log.decision == routing_log.decision
        assert persisted_log.selection_status == routing_log.selection_status
        assert persisted_log.priority == routing_log.priority
        assert persisted_log.reason == routing_log.reason
        assert persisted_log.error_code == routing_log.error_code
        assert persisted_log.error_message == routing_log.error_message
        assert persisted_log.evaluation_duration_ms == (
            routing_log.evaluation_duration_ms
        )
        assert persisted_log.metadata == routing_log.metadata

    def test_evaluated_at_can_be_set_explicitly(self):
        evaluated_at = timezone.now() - timedelta(hours=1)

        routing_log = PaymentProviderRoutingLogFactory(
            evaluated_at=evaluated_at,
        )

        assert routing_log.evaluated_at == evaluated_at

    def test_created_at_is_automatically_populated(self):
        routing_log = PaymentProviderRoutingLogFactory()

        assert routing_log.created_at is not None

    def test_queryset_update_does_not_call_model_save(self):
        routing_log = PaymentProviderRoutingLogFactory()

        PaymentProviderRoutingLog.objects.filter(
            pk=routing_log.pk,
        ).update(reason="Updated directly")

        routing_log.refresh_from_db()

        assert routing_log.reason == "Updated directly"

    def test_database_rejects_negative_priority(self):
        routing_log = PaymentProviderRoutingLogFactory()

        with pytest.raises(IntegrityError):
            with db_transaction.atomic():
                PaymentProviderRoutingLog.objects.filter(
                    pk=routing_log.pk,
                ).update(priority=-1)

    def test_database_rejects_negative_evaluation_duration(self):
        routing_log = PaymentProviderRoutingLogFactory()

        with pytest.raises(IntegrityError):
            with db_transaction.atomic():
                PaymentProviderRoutingLog.objects.filter(
                    pk=routing_log.pk,
                ).update(evaluation_duration_ms=-1)

    def test_model_declares_expected_indexes(self):
        index_names = {
            index.name
            for index in PaymentProviderRoutingLog._meta.indexes
        }

        assert index_names == {
            "pprl_tx_evaluated_idx",
            "pprl_config_evaluated_idx",
            "pprl_rule_evaluated_idx",
            "pprl_decision_eval_idx",
            "pprl_status_eval_idx",
        }

    def test_model_declares_expected_check_constraints(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentProviderRoutingLog._meta.constraints
        }

        assert constraint_names == {
            "pprl_duration_nonnegative",
            "pprl_priority_nonnegative",
        }

    def test_records_are_ordered_by_evaluation_time_descending(self):
        older = PaymentProviderRoutingLogFactory(
            evaluated_at=timezone.now() - timedelta(hours=2),
        )
        newer = PaymentProviderRoutingLogFactory(
            evaluated_at=timezone.now() - timedelta(hours=1),
        )

        logs = list(
            PaymentProviderRoutingLog.objects.filter(
                pk__in=[older.pk, newer.pk],
            )
        )

        assert logs[0].pk == newer.pk
        assert logs[1].pk == older.pk