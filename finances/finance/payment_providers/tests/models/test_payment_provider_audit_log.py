import uuid
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import PROTECT, ProtectedError
from django.utils import timezone

from core.finance.payment_providers.models.provider_audit.payment_provider_audit_log import (
    PaymentProviderAuditLog,
)
from core.finance.payment_providers.tests.factories.payment_provider_audit_log_factory import (
    PaymentProviderAuditLogFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderAuditLogCreation:
    def test_factory_creates_valid_audit_log(self):
        audit_log = PaymentProviderAuditLogFactory()

        assert audit_log.pk is not None
        assert isinstance(audit_log.pk, uuid.UUID)
        assert audit_log.payment_provider_id is not None
        assert audit_log.action == PaymentProviderAuditLog.Action.UPDATED
        assert audit_log.category == PaymentProviderAuditLog.Category.CONFIGURATION
        assert audit_log.severity == PaymentProviderAuditLog.Severity.INFO
        assert audit_log.outcome == PaymentProviderAuditLog.Outcome.SUCCESS
        assert audit_log.source == PaymentProviderAuditLog.Source.SYSTEM
        assert audit_log.event_type
        assert audit_log.occurred_at is not None
        assert audit_log.created_at is not None

    def test_factory_creates_distinct_records(self):
        first = PaymentProviderAuditLogFactory()
        second = PaymentProviderAuditLogFactory()

        assert first.pk != second.pk
        assert first.event_type != second.event_type
        assert first.actor_identifier != second.actor_identifier
        assert first.target_id != second.target_id
        assert first.correlation_id != second.correlation_id
        assert first.request_id != second.request_id

    def test_factory_uses_saved_payment_provider(self):
        audit_log = PaymentProviderAuditLogFactory()

        assert audit_log.payment_provider.pk is not None
        assert PaymentProviderAuditLog.objects.filter(
            payment_provider=audit_log.payment_provider
        ).exists()

    def test_model_can_be_created_without_optional_context(self):
        audit_log = PaymentProviderAuditLogFactory(
            actor=None,
            actor_identifier="",
            target_type="",
            target_id="",
            target_label="",
            description="",
            previous_state=None,
            new_state=None,
            correlation_id="",
            request_id="",
            ip_address=None,
            user_agent="",
        )

        audit_log.full_clean()

        assert audit_log.actor is None
        assert audit_log.actor_identifier == ""
        assert audit_log.target_type == ""
        assert audit_log.target_id == ""
        assert audit_log.ip_address is None

    def test_factory_default_values(self):
        audit_log = PaymentProviderAuditLogFactory()

        assert audit_log.severity == PaymentProviderAuditLog.Severity.INFO
        assert audit_log.outcome == PaymentProviderAuditLog.Outcome.SUCCESS
        assert audit_log.source == PaymentProviderAuditLog.Source.SYSTEM
        assert audit_log.changes
        assert audit_log.metadata
        assert audit_log.previous_state is not None
        assert audit_log.new_state is not None

    def test_model_field_defaults(self):
        assert (
            PaymentProviderAuditLog._meta.get_field("severity").default
            == PaymentProviderAuditLog.Severity.INFO
        )
        assert (
            PaymentProviderAuditLog._meta.get_field("outcome").default
            == PaymentProviderAuditLog.Outcome.SUCCESS
        )
        assert (
            PaymentProviderAuditLog._meta.get_field("source").default
            == PaymentProviderAuditLog.Source.SYSTEM
        )

    def test_json_dictionary_fields_have_dictionary_defaults(self):
        audit_log = PaymentProviderAuditLogFactory(
            changes={},
            metadata={},
        )

        assert audit_log.changes == {}
        assert audit_log.metadata == {}

    def test_model_uses_supplied_occurred_at(self):
        occurred_at = timezone.now() - timedelta(days=2)

        audit_log = PaymentProviderAuditLogFactory(
            occurred_at=occurred_at
        )

        assert audit_log.occurred_at == occurred_at

    def test_created_at_is_set_automatically(self):
        audit_log = PaymentProviderAuditLogFactory()

        assert audit_log.created_at is not None

    def test_model_string_representation(self):
        audit_log = PaymentProviderAuditLogFactory()

        expected = (
            f"{audit_log.event_type} - {audit_log.payment_provider} "
            f"({audit_log.occurred_at:%Y-%m-%d %H:%M:%S})"
        )

        assert str(audit_log) == expected

    def test_model_verbose_names(self):
        assert str(PaymentProviderAuditLog._meta.verbose_name) == (
            "Payment Provider Audit Log"
        )
        assert str(PaymentProviderAuditLog._meta.verbose_name_plural) == (
            "Payment Provider Audit Logs"
        )

    def test_model_default_ordering(self):
        assert PaymentProviderAuditLog._meta.ordering == (
            "-occurred_at",
            "-created_at",
        )

    def test_primary_key_is_uuid_field(self):
        field = PaymentProviderAuditLog._meta.pk

        assert field.get_internal_type() == "UUIDField"
        assert field.primary_key is True
        assert field.editable is False


class TestPaymentProviderAuditLogChoices:
    @pytest.mark.parametrize(
        "action",
        PaymentProviderAuditLog.Action.values,
    )
    def test_accepts_each_action_choice(self, action):
        audit_log = PaymentProviderAuditLogFactory(action=action)

        audit_log.full_clean()

        assert audit_log.action == action

    @pytest.mark.parametrize(
        "category",
        PaymentProviderAuditLog.Category.values,
    )
    def test_accepts_each_category_choice(self, category):
        audit_log = PaymentProviderAuditLogFactory(category=category)

        audit_log.full_clean()

        assert audit_log.category == category

    @pytest.mark.parametrize(
        "severity",
        PaymentProviderAuditLog.Severity.values,
    )
    def test_accepts_each_severity_choice(self, severity):
        audit_log = PaymentProviderAuditLogFactory(severity=severity)

        audit_log.full_clean()

        assert audit_log.severity == severity

    @pytest.mark.parametrize(
        "outcome",
        PaymentProviderAuditLog.Outcome.values,
    )
    def test_accepts_each_outcome_choice(self, outcome):
        audit_log = PaymentProviderAuditLogFactory(outcome=outcome)

        audit_log.full_clean()

        assert audit_log.outcome == outcome

    @pytest.mark.parametrize(
        "source",
        PaymentProviderAuditLog.Source.values,
    )
    def test_accepts_each_source_choice(self, source):
        audit_log = PaymentProviderAuditLogFactory(source=source)

        audit_log.full_clean()

        assert audit_log.source == source

    @pytest.mark.parametrize(
        ("field_name", "invalid_value"),
        [
            ("action", "UNKNOWN_ACTION"),
            ("category", "UNKNOWN_CATEGORY"),
            ("severity", "UNKNOWN"),
            ("outcome", "UNKNOWN"),
            ("source", "UNKNOWN"),
        ],
    )
    def test_rejects_invalid_choice_values(self, field_name, invalid_value):
        audit_log = PaymentProviderAuditLogFactory(
            **{field_name: invalid_value}
        )

        with pytest.raises(ValidationError) as exc_info:
            audit_log.full_clean()

        assert field_name in exc_info.value.message_dict

    @pytest.mark.parametrize(
        ("field_name", "valid_value"),
        [
            ("action", PaymentProviderAuditLog.Action.CREATED),
            ("category", PaymentProviderAuditLog.Category.PROVIDER),
            ("severity", PaymentProviderAuditLog.Severity.HIGH),
            ("outcome", PaymentProviderAuditLog.Outcome.FAILURE),
            ("source", PaymentProviderAuditLog.Source.ADMIN),
        ],
    )
    def test_save_normalizes_choice_values(
        self,
        field_name,
        valid_value,
    ):
        audit_log = PaymentProviderAuditLogFactory.build(
            **{field_name: f" {valid_value.lower()} "}
        )

        audit_log.payment_provider = PaymentProviderFactory()
        audit_log.save()
        audit_log.refresh_from_db()

        assert getattr(audit_log, field_name) == valid_value


class TestPaymentProviderAuditLogJSONFields:
    @pytest.mark.parametrize(
        "field_name",
        ["changes", "metadata"],
    )
    def test_accepts_dictionary_values(self, field_name):
        value = {
            "enabled": True,
            "configuration": {
                "environment": "test",
            },
        }
        audit_log = PaymentProviderAuditLogFactory(
            **{field_name: value}
        )

        audit_log.full_clean()

        assert getattr(audit_log, field_name) == value

    @pytest.mark.parametrize(
        "field_name",
        ["changes", "metadata"],
    )
    @pytest.mark.parametrize(
        "invalid_value",
        [
            ["not", "a", "dictionary"],
            "not-a-dictionary",
            123,
            True,
        ],
    )
    def test_rejects_non_dictionary_changes_and_metadata(
        self,
        field_name,
        invalid_value,
    ):
        audit_log = PaymentProviderAuditLogFactory(
            **{field_name: invalid_value}
        )

        with pytest.raises(ValidationError) as exc_info:
            audit_log.full_clean()

        assert field_name in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "field_name",
        ["previous_state", "new_state"],
    )
    def test_accepts_dictionary_snapshots(self, field_name):
        value = {
            "status": "active",
            "is_enabled": True,
        }
        audit_log = PaymentProviderAuditLogFactory(
            **{field_name: value}
        )

        audit_log.full_clean()

        assert getattr(audit_log, field_name) == value

    @pytest.mark.parametrize(
        "field_name",
        ["previous_state", "new_state"],
    )
    @pytest.mark.parametrize(
        "invalid_value",
        [
            [],
            "invalid",
            42,
            False,
        ],
    )
    def test_rejects_non_dictionary_snapshots(
        self,
        field_name,
        invalid_value,
    ):
        audit_log = PaymentProviderAuditLogFactory(
            **{field_name: invalid_value}
        )

        with pytest.raises(ValidationError) as exc_info:
            audit_log.full_clean()

        assert field_name in exc_info.value.message_dict

    def test_accepts_null_snapshots(self):
        audit_log = PaymentProviderAuditLogFactory(
            previous_state=None,
            new_state=None,
        )

        audit_log.full_clean()

        assert audit_log.previous_state is None
        assert audit_log.new_state is None

    def test_persists_json_fields(self):
        changes = {
            "status": {
                "previous": "pending",
                "current": "active",
            },
        }
        previous_state = {"status": "pending"}
        new_state = {"status": "active"}
        metadata = {"source": "automated-check"}

        audit_log = PaymentProviderAuditLogFactory(
            changes=changes,
            previous_state=previous_state,
            new_state=new_state,
            metadata=metadata,
        )

        audit_log.refresh_from_db()

        assert audit_log.changes == changes
        assert audit_log.previous_state == previous_state
        assert audit_log.new_state == new_state
        assert audit_log.metadata == metadata


class TestPaymentProviderAuditLogTargetValidation:
    def test_accepts_target_type_and_target_id_together(self):
        audit_log = PaymentProviderAuditLogFactory(
            target_type="PaymentProviderConfiguration",
            target_id="configuration-123",
        )

        audit_log.full_clean()

        assert audit_log.target_type == "PaymentProviderConfiguration"
        assert audit_log.target_id == "configuration-123"

    def test_accepts_both_target_fields_empty(self):
        audit_log = PaymentProviderAuditLogFactory(
            target_type="",
            target_id="",
        )

        audit_log.full_clean()

        assert audit_log.target_type == ""
        assert audit_log.target_id == ""

    def test_rejects_target_type_without_target_id(self):
        audit_log = PaymentProviderAuditLogFactory(
            target_type="PaymentProviderConfiguration",
            target_id="",
        )

        with pytest.raises(ValidationError) as exc_info:
            audit_log.full_clean()

        assert "target_id" in exc_info.value.message_dict

    def test_rejects_target_id_without_target_type(self):
        audit_log = PaymentProviderAuditLogFactory(
            target_type="",
            target_id="configuration-123",
        )

        with pytest.raises(ValidationError) as exc_info:
            audit_log.full_clean()

        assert "target_type" in exc_info.value.message_dict

    def test_database_constraint_rejects_incomplete_target_pair(self):
        audit_log = PaymentProviderAuditLogFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderAuditLog.objects.filter(
                    pk=audit_log.pk
                ).update(target_id="")

    def test_database_constraint_accepts_empty_target_pair(self):
        audit_log = PaymentProviderAuditLogFactory(
            target_type="",
            target_id="",
        )

        audit_log.refresh_from_db()

        assert audit_log.target_type == ""
        assert audit_log.target_id == ""


class TestPaymentProviderAuditLogTextValidation:
    @pytest.mark.parametrize(
        ("field_name", "value"),
        [
            ("event_type", " provider.updated"),
            ("event_type", "provider.updated "),
            ("actor_identifier", " actor-123"),
            ("actor_identifier", "actor-123 "),
            ("correlation_id", " correlation-123"),
            ("correlation_id", "correlation-123 "),
            ("request_id", " request-123"),
            ("request_id", "request-123 "),
        ],
    )
    def test_rejects_leading_or_trailing_whitespace(
        self,
        field_name,
        value,
    ):
        audit_log = PaymentProviderAuditLogFactory(
            **{field_name: value}
        )

        with pytest.raises(ValidationError) as exc_info:
            audit_log.full_clean()

        assert field_name in exc_info.value.message_dict

    @pytest.mark.parametrize(
        ("field_name", "value", "expected"),
        [
            ("event_type", " provider.updated ", "provider.updated"),
            ("actor_identifier", " actor-123 ", "actor-123"),
            ("target_type", " PaymentProvider ", "PaymentProvider"),
            ("target_id", " provider-123 ", "provider-123"),
            ("target_label", " Provider label ", "Provider label"),
            ("correlation_id", " correlation-123 ", "correlation-123"),
            ("request_id", " request-123 ", "request-123"),
        ],
    )
    def test_save_normalizes_text_fields(
        self,
        field_name,
        value,
        expected,
    ):
        audit_log = PaymentProviderAuditLogFactory.build(
            **{field_name: value}
        )

        audit_log.payment_provider = PaymentProviderFactory()
        audit_log.save()
        audit_log.refresh_from_db()

        assert getattr(audit_log, field_name) == expected

    def test_description_can_be_blank(self):
        audit_log = PaymentProviderAuditLogFactory(
            description=""
        )

        audit_log.full_clean()

        assert audit_log.description == ""

    def test_user_agent_can_be_blank(self):
        audit_log = PaymentProviderAuditLogFactory(
            user_agent=""
        )

        audit_log.full_clean()

        assert audit_log.user_agent == ""

    def test_blank_optional_identifiers_are_valid(self):
        audit_log = PaymentProviderAuditLogFactory(
            actor_identifier="",
            correlation_id="",
            request_id="",
        )

        audit_log.full_clean()

        assert audit_log.actor_identifier == ""
        assert audit_log.correlation_id == ""
        assert audit_log.request_id == ""


class TestPaymentProviderAuditLogRelationships:
    def test_payment_provider_relationship_is_required(self):
        field = PaymentProviderAuditLog._meta.get_field(
            "payment_provider"
        )

        assert field.null is False
        assert field.blank is False
        assert field.remote_field.on_delete is PROTECT

    def test_payment_provider_reverse_relationship(self):
        audit_log = PaymentProviderAuditLogFactory()

        related_logs = audit_log.payment_provider.audit_logs.all()

        assert audit_log in related_logs

    def test_payment_provider_deletion_is_protected(self):
        audit_log = PaymentProviderAuditLogFactory()
        provider = audit_log.payment_provider

        with pytest.raises(ProtectedError):
            provider.delete()

        assert PaymentProviderAuditLog.objects.filter(
            pk=audit_log.pk
        ).exists()

    def test_actor_relationship_is_optional(self):
        field = PaymentProviderAuditLog._meta.get_field("actor")

        assert field.null is True
        assert field.blank is True
        assert field.remote_field.on_delete.__name__ == "SET_NULL"

    def test_actor_reverse_relationship_name(self):
        field = PaymentProviderAuditLog._meta.get_field("actor")

        assert (
            field.remote_field.related_name
            == "payment_provider_audit_logs"
        )

    def test_provider_reverse_relationship_name(self):
        field = PaymentProviderAuditLog._meta.get_field(
            "payment_provider"
        )

        assert field.remote_field.related_name == "audit_logs"

    def test_actor_can_be_null_on_persisted_record(self):
        audit_log = PaymentProviderAuditLogFactory(actor=None)

        audit_log.refresh_from_db()

        assert audit_log.actor is None
        assert audit_log.actor_id is None


class TestPaymentProviderAuditLogDatabaseConstraints:
    @pytest.mark.parametrize(
        ("field_name", "invalid_value"),
        [
            ("action", "INVALID"),
            ("category", "INVALID"),
            ("severity", "INVALID"),
            ("outcome", "INVALID"),
            ("source", "INVALID"),
        ],
    )
    def test_database_rejects_invalid_choice_values(
        self,
        field_name,
        invalid_value,
    ):
        audit_log = PaymentProviderAuditLogFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderAuditLog.objects.filter(
                    pk=audit_log.pk
                ).update(**{field_name: invalid_value})

    def test_database_accepts_valid_choice_values(self):
        audit_log = PaymentProviderAuditLogFactory(
            action=PaymentProviderAuditLog.Action.CREATED,
            category=PaymentProviderAuditLog.Category.PROVIDER,
            severity=PaymentProviderAuditLog.Severity.CRITICAL,
            outcome=PaymentProviderAuditLog.Outcome.SUCCESS,
            source=PaymentProviderAuditLog.Source.ADMIN,
        )

        audit_log.refresh_from_db()

        assert audit_log.action == PaymentProviderAuditLog.Action.CREATED
        assert audit_log.category == PaymentProviderAuditLog.Category.PROVIDER
        assert audit_log.severity == PaymentProviderAuditLog.Severity.CRITICAL
        assert audit_log.outcome == PaymentProviderAuditLog.Outcome.SUCCESS
        assert audit_log.source == PaymentProviderAuditLog.Source.ADMIN

    def test_target_pair_constraint_is_declared(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentProviderAuditLog._meta.constraints
        }

        assert "pp_audit_target_pair_valid" in constraint_names

    def test_all_choice_constraints_are_declared(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentProviderAuditLog._meta.constraints
        }

        assert {
            "pp_audit_action_valid",
            "pp_audit_category_valid",
            "pp_audit_severity_valid",
            "pp_audit_outcome_valid",
            "pp_audit_source_valid",
            "pp_audit_target_pair_valid",
        }.issubset(constraint_names)


class TestPaymentProviderAuditLogIndexes:
    def test_expected_indexes_are_declared(self):
        index_names = {
            index.name
            for index in PaymentProviderAuditLog._meta.indexes
        }

        assert {
            "pp_audit_provider_time_idx",
            "pp_audit_provider_cat_idx",
            "pp_audit_provider_act_idx",
            "pp_audit_provider_sev_idx",
            "pp_audit_provider_out_idx",
            "pp_audit_actor_time_idx",
            "pp_audit_target_idx",
            "pp_audit_event_time_idx",
        }.issubset(index_names)

    def test_payment_provider_and_occurred_at_index(self):
        index = next(
            index
            for index in PaymentProviderAuditLog._meta.indexes
            if index.name == "pp_audit_provider_time_idx"
        )

        assert index.fields == ["payment_provider", "occurred_at"]

    def test_target_index(self):
        index = next(
            index
            for index in PaymentProviderAuditLog._meta.indexes
            if index.name == "pp_audit_target_idx"
        )

        assert index.fields == ["target_type", "target_id"]

    def test_event_type_index(self):
        index = next(
            index
            for index in PaymentProviderAuditLog._meta.indexes
            if index.name == "pp_audit_event_time_idx"
        )

        assert index.fields == ["event_type", "occurred_at"]

    def test_individually_indexed_fields_are_configured(self):
        indexed_fields = {
            "actor_identifier",
            "action",
            "category",
            "severity",
            "outcome",
            "source",
            "event_type",
            "target_type",
            "target_id",
            "correlation_id",
            "request_id",
            "occurred_at",
            "created_at",
        }

        for field_name in indexed_fields:
            field = PaymentProviderAuditLog._meta.get_field(field_name)

            assert field.db_index is True, field_name


class TestPaymentProviderAuditLogFactoryTraits:
    def test_created_trait(self):
        audit_log = PaymentProviderAuditLogFactory(created=True)

        assert audit_log.action == PaymentProviderAuditLog.Action.CREATED
        assert audit_log.category == PaymentProviderAuditLog.Category.PROVIDER
        assert audit_log.event_type == "provider.created"
        assert audit_log.previous_state is None
        assert audit_log.new_state == {"is_active": True}

    def test_updated_trait(self):
        audit_log = PaymentProviderAuditLogFactory(updated=True)

        assert audit_log.action == PaymentProviderAuditLog.Action.UPDATED
        assert audit_log.category == PaymentProviderAuditLog.Category.CONFIGURATION

    def test_deleted_trait(self):
        audit_log = PaymentProviderAuditLogFactory(deleted=True)

        assert audit_log.action == PaymentProviderAuditLog.Action.DELETED
        assert audit_log.event_type == "provider.deleted"
        assert audit_log.new_state is None

    def test_activated_trait(self):
        audit_log = PaymentProviderAuditLogFactory(activated=True)

        assert audit_log.action == PaymentProviderAuditLog.Action.ACTIVATED

    def test_deactivated_trait(self):
        audit_log = PaymentProviderAuditLogFactory(deactivated=True)

        assert audit_log.action == PaymentProviderAuditLog.Action.DEACTIVATED

    def test_security_trait(self):
        audit_log = PaymentProviderAuditLogFactory(security=True)

        assert audit_log.category == PaymentProviderAuditLog.Category.SECURITY
        assert audit_log.severity == PaymentProviderAuditLog.Severity.HIGH
        assert audit_log.source == PaymentProviderAuditLog.Source.ADMIN

    def test_critical_trait(self):
        audit_log = PaymentProviderAuditLogFactory(critical=True)

        assert audit_log.severity == PaymentProviderAuditLog.Severity.CRITICAL

    def test_high_severity_trait(self):
        audit_log = PaymentProviderAuditLogFactory(high_severity=True)

        assert audit_log.severity == PaymentProviderAuditLog.Severity.HIGH

    def test_failed_trait(self):
        audit_log = PaymentProviderAuditLogFactory(failed=True)

        assert audit_log.outcome == PaymentProviderAuditLog.Outcome.FAILURE
        assert audit_log.severity == PaymentProviderAuditLog.Severity.HIGH

    def test_denied_trait(self):
        audit_log = PaymentProviderAuditLogFactory(denied=True)

        assert audit_log.outcome == PaymentProviderAuditLog.Outcome.DENIED

    def test_credential_trait(self):
        audit_log = PaymentProviderAuditLogFactory(credential=True)

        assert (
            audit_log.action
            == PaymentProviderAuditLog.Action.CREDENTIAL_ROTATED
        )
        assert audit_log.category == PaymentProviderAuditLog.Category.CREDENTIAL
        assert audit_log.target_type == "PaymentProviderCredential"

    def test_credential_revoked_trait(self):
        audit_log = PaymentProviderAuditLogFactory(
            credential_revoked=True
        )

        assert (
            audit_log.action
            == PaymentProviderAuditLog.Action.CREDENTIAL_REVOKED
        )

    def test_verification_failed_trait(self):
        audit_log = PaymentProviderAuditLogFactory(
            verification_failed=True
        )

        assert (
            audit_log.action
            == PaymentProviderAuditLog.Action.VERIFICATION_FAILED
        )
        assert audit_log.outcome == PaymentProviderAuditLog.Outcome.FAILURE

    def test_without_target_trait(self):
        audit_log = PaymentProviderAuditLogFactory(without_target=True)

        assert audit_log.target_type == ""
        assert audit_log.target_id == ""
        audit_log.full_clean()

    def test_without_snapshots_trait(self):
        audit_log = PaymentProviderAuditLogFactory(
            without_snapshots=True
        )

        assert audit_log.previous_state is None
        assert audit_log.new_state is None

    def test_without_request_context_trait(self):
        audit_log = PaymentProviderAuditLogFactory(
            without_request_context=True
        )

        assert audit_log.correlation_id == ""
        assert audit_log.request_id == ""
        assert audit_log.ip_address is None
        assert audit_log.user_agent == ""

    def test_without_actor_trait(self):
        audit_log = PaymentProviderAuditLogFactory(
            without_actor=True
        )

        assert audit_log.actor is None
        assert audit_log.actor_identifier == ""

    def test_all_factory_traits_create_valid_records(self):
        trait_names = [
            "created",
            "updated",
            "deleted",
            "activated",
            "deactivated",
            "security",
            "critical",
            "high_severity",
            "medium_severity",
            "low_severity",
            "failed",
            "denied",
            "partial",
            "pending",
            "admin",
            "api",
            "webhook",
            "background",
            "automation",
            "external",
            "credential",
            "credential_revoked",
            "verification",
            "verification_failed",
            "configuration",
            "transaction",
            "webhook_event",
            "routing",
            "compliance",
            "monitoring",
            "without_actor",
            "without_target",
            "without_snapshots",
            "without_changes",
            "without_metadata",
            "without_request_context",
            "without_description",
            "without_ip_address",
        ]

        for trait_name in trait_names:
            audit_log = PaymentProviderAuditLogFactory(
                **{trait_name: True}
            )

            audit_log.full_clean()


class TestPaymentProviderAuditLogQueryBehavior:
    def test_default_ordering_uses_occurred_at_descending(self):
        earlier = timezone.now() - timedelta(hours=2)
        later = timezone.now() - timedelta(hours=1)

        older_log = PaymentProviderAuditLogFactory(
            occurred_at=earlier
        )
        newer_log = PaymentProviderAuditLogFactory(
            occurred_at=later
        )

        results = list(PaymentProviderAuditLog.objects.all())

        assert results.index(newer_log) < results.index(older_log)

    def test_logs_can_be_filtered_by_provider(self):
        provider = PaymentProviderFactory()
        other_provider = PaymentProviderFactory()

        matching_log = PaymentProviderAuditLogFactory(
            payment_provider=provider
        )
        PaymentProviderAuditLogFactory(
            payment_provider=other_provider
        )

        results = PaymentProviderAuditLog.objects.filter(
            payment_provider=provider
        )

        assert list(results) == [matching_log]

    def test_logs_can_be_filtered_by_event_type(self):
        event_type = "provider.credentials.rotated"

        matching_log = PaymentProviderAuditLogFactory(
            event_type=event_type
        )
        PaymentProviderAuditLogFactory(
            event_type="provider.configuration.updated"
        )

        results = PaymentProviderAuditLog.objects.filter(
            event_type=event_type
        )

        assert list(results) == [matching_log]

    def test_logs_can_be_filtered_by_correlation_id(self):
        correlation_id = "correlation-for-test"

        matching_log = PaymentProviderAuditLogFactory(
            correlation_id=correlation_id
        )
        PaymentProviderAuditLogFactory(
            correlation_id="another-correlation"
        )

        results = PaymentProviderAuditLog.objects.filter(
            correlation_id=correlation_id
        )

        assert list(results) == [matching_log]

    def test_logs_can_be_filtered_by_category_and_severity(self):
        matching_log = PaymentProviderAuditLogFactory(
            category=PaymentProviderAuditLog.Category.SECURITY,
            severity=PaymentProviderAuditLog.Severity.CRITICAL,
        )
        PaymentProviderAuditLogFactory(
            category=PaymentProviderAuditLog.Category.CONFIGURATION,
            severity=PaymentProviderAuditLog.Severity.INFO,
        )

        results = PaymentProviderAuditLog.objects.filter(
            category=PaymentProviderAuditLog.Category.SECURITY,
            severity=PaymentProviderAuditLog.Severity.CRITICAL,
        )

        assert list(results) == [matching_log]

    def test_provider_can_have_multiple_audit_logs(self):
        provider = PaymentProviderFactory()

        first_log = PaymentProviderAuditLogFactory(
            payment_provider=provider
        )
        second_log = PaymentProviderAuditLogFactory(
            payment_provider=provider
        )

        assert provider.audit_logs.count() == 2
        assert set(provider.audit_logs.all()) == {
            first_log,
            second_log,
        }

    def test_audit_log_remains_associated_with_provider(self):
        audit_log = PaymentProviderAuditLogFactory()

        assert PaymentProviderAuditLog.objects.filter(
            pk=audit_log.pk,
            payment_provider_id=audit_log.payment_provider_id,
        ).exists()