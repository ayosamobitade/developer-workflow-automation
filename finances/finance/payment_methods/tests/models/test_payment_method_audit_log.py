import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from core.finance.payment_methods.models.audit_and_synchronization.payment_method_audit_log import (
    PaymentMethodAuditLog,
)
from core.finance.payment_methods.tests.factories.payment_method_audit_log_factory import (
    PaymentMethodAuditLogFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentMethodAuditLogFactory:
    def test_factory_creates_valid_audit_log(self):
        audit_log = PaymentMethodAuditLogFactory()

        assert isinstance(audit_log, PaymentMethodAuditLog)
        assert audit_log.pk is not None
        assert audit_log.payment_method is not None
        assert audit_log.event_type == PaymentMethodAuditLog.EventType.CREATED
        assert audit_log.actor_type == PaymentMethodAuditLog.ActorType.SYSTEM
        assert audit_log.severity == PaymentMethodAuditLog.Severity.INFO
        assert audit_log.payment_method_id_snapshot == str(
            audit_log.payment_method_id
        )

    def test_factory_supports_critical_trait(self):
        audit_log = PaymentMethodAuditLogFactory(critical=True)

        assert audit_log.severity == PaymentMethodAuditLog.Severity.CRITICAL
        assert audit_log.is_critical is True

    def test_factory_supports_warning_trait(self):
        audit_log = PaymentMethodAuditLogFactory(warning=True)

        assert audit_log.severity == PaymentMethodAuditLog.Severity.WARNING

    def test_factory_supports_error_trait(self):
        audit_log = PaymentMethodAuditLogFactory(error=True)

        assert audit_log.severity == PaymentMethodAuditLog.Severity.ERROR
        assert audit_log.is_failure is True

    def test_factory_supports_verification_failed_trait(self):
        audit_log = PaymentMethodAuditLogFactory(verification_failed=True)

        assert (
            audit_log.event_type
            == PaymentMethodAuditLog.EventType.VERIFICATION_FAILED
        )
        assert audit_log.is_failure is True

    def test_factory_supports_provider_sync_failed_trait(self):
        audit_log = PaymentMethodAuditLogFactory(provider_sync_failed=True)

        assert (
            audit_log.event_type
            == PaymentMethodAuditLog.EventType.PROVIDER_SYNC_FAILED
        )
        assert audit_log.is_failure is True

    def test_factory_supports_without_payment_method_trait(self):
        audit_log = PaymentMethodAuditLogFactory(
            without_payment_method=True
        )

        assert audit_log.payment_method is None
        assert audit_log.payment_method_id is None
        assert audit_log.payment_method_id_snapshot.startswith(
            "deleted-payment-method-"
        )

    def test_factory_supports_empty_changes_and_metadata_traits(self):
        audit_log = PaymentMethodAuditLogFactory(
            without_changes=True,
            without_metadata=True,
        )

        assert audit_log.changes == {}
        assert audit_log.metadata == {}
        assert audit_log.has_changes is False
        assert audit_log.has_metadata is False

    def test_factory_supports_without_actor_trait(self):
        audit_log = PaymentMethodAuditLogFactory(without_actor=True)

        assert audit_log.actor_type == PaymentMethodAuditLog.ActorType.UNKNOWN
        assert audit_log.actor_id == ""
        assert audit_log.actor_name == ""
        assert audit_log.actor_email == ""

    def test_factory_supports_user_actor_trait(self):
        audit_log = PaymentMethodAuditLogFactory(user_actor=True)

        assert audit_log.actor_type == PaymentMethodAuditLog.ActorType.USER
        assert audit_log.actor_name
        assert audit_log.actor_email

    def test_factory_supports_provider_actor_trait(self):
        audit_log = PaymentMethodAuditLogFactory(provider_actor=True)

        assert (
            audit_log.actor_type
            == PaymentMethodAuditLog.ActorType.PROVIDER
        )
        assert audit_log.actor_name == "Payment Provider"


class TestPaymentMethodAuditLogCreation:
    def test_creates_audit_log_with_default_values(self):
        audit_log = PaymentMethodAuditLogFactory()

        assert audit_log.event_type == PaymentMethodAuditLog.EventType.CREATED
        assert audit_log.actor_type == PaymentMethodAuditLog.ActorType.SYSTEM
        assert audit_log.severity == PaymentMethodAuditLog.Severity.INFO
        assert isinstance(audit_log.changes, dict)
        assert isinstance(audit_log.metadata, dict)
        assert audit_log.occurred_at is not None

    def test_generates_uuid_primary_key(self):
        audit_log = PaymentMethodAuditLogFactory()

        assert audit_log.pk is not None
        assert len(str(audit_log.pk)) == 36

    def test_populates_payment_method_snapshot_on_save(self):
        audit_log = PaymentMethodAuditLogFactory(
            payment_method_id_snapshot=""
        )

        assert audit_log.payment_method_id_snapshot == str(
            audit_log.payment_method_id
        )

    def test_preserves_explicit_payment_method_snapshot(self):
        snapshot = "historical-payment-method-reference"

        audit_log = PaymentMethodAuditLogFactory(
            payment_method_id_snapshot=snapshot
        )

        assert audit_log.payment_method_id_snapshot == snapshot

    def test_allows_audit_log_without_related_payment_method(self):
        audit_log = PaymentMethodAuditLogFactory(
            without_payment_method=True
        )

        assert audit_log.payment_method is None
        assert audit_log.payment_method_id is None
        assert audit_log.payment_method_id_snapshot

    def test_allows_blank_optional_fields(self):
        audit_log = PaymentMethodAuditLogFactory(
            actor_id="",
            actor_name="",
            actor_email="",
            description="",
            correlation_id="",
            request_id="",
            source="",
            user_agent="",
            ip_address=None,
        )

        assert audit_log.pk is not None
        assert audit_log.actor_id == ""
        assert audit_log.actor_name == ""
        assert audit_log.actor_email == ""
        assert audit_log.description == ""
        assert audit_log.correlation_id == ""
        assert audit_log.request_id == ""
        assert audit_log.source == ""
        assert audit_log.user_agent == ""
        assert audit_log.ip_address is None

    def test_strips_whitespace_from_normalized_fields(self):
        audit_log = PaymentMethodAuditLogFactory(
            payment_method_id_snapshot="  historical-reference  ",
            actor_id="  actor-123  ",
            actor_name="  Audit Actor  ",
            actor_email="  actor@example.com  ",
            correlation_id="  correlation-123  ",
            request_id="  request-123  ",
            source="  payment-service  ",
        )

        assert audit_log.payment_method_id_snapshot == "historical-reference"
        assert audit_log.actor_id == "actor-123"
        assert audit_log.actor_name == "Audit Actor"
        assert audit_log.actor_email == "actor@example.com"
        assert audit_log.correlation_id == "correlation-123"
        assert audit_log.request_id == "request-123"
        assert audit_log.source == "payment-service"

    def test_normalizes_choice_values_to_uppercase(self):
        audit_log = PaymentMethodAuditLogFactory(
            event_type="created",
            actor_type="system",
            severity="warning",
        )

        assert audit_log.event_type == PaymentMethodAuditLog.EventType.CREATED
        assert audit_log.actor_type == PaymentMethodAuditLog.ActorType.SYSTEM
        assert audit_log.severity == PaymentMethodAuditLog.Severity.WARNING

    def test_rejects_invalid_event_type(self):
        audit_log = PaymentMethodAuditLogFactory.build(
            event_type="UNKNOWN_EVENT"
        )

        with pytest.raises(ValidationError) as exc_info:
            audit_log.full_clean()

        assert "event_type" in exc_info.value.message_dict

    def test_rejects_invalid_actor_type(self):
        audit_log = PaymentMethodAuditLogFactory.build(
            actor_type="UNKNOWN_ACTOR"
        )

        with pytest.raises(ValidationError) as exc_info:
            audit_log.full_clean()

        assert "actor_type" in exc_info.value.message_dict

    def test_rejects_invalid_severity(self):
        audit_log = PaymentMethodAuditLogFactory.build(
            severity="INVALID_SEVERITY"
        )

        with pytest.raises(ValidationError) as exc_info:
            audit_log.full_clean()

        assert "severity" in exc_info.value.message_dict

    def test_rejects_invalid_actor_email(self):
        audit_log = PaymentMethodAuditLogFactory.build(
            actor_email="not-an-email"
        )

        with pytest.raises(ValidationError) as exc_info:
            audit_log.full_clean()

        assert "actor_email" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "field,value",
        [
            ("changes", []),
            ("changes", "not-a-dictionary"),
            ("changes", None),
            ("metadata", []),
            ("metadata", "not-a-dictionary"),
            ("metadata", None),
        ],
    )
    def test_rejects_non_dictionary_json_fields(self, field, value):
        audit_log = PaymentMethodAuditLogFactory.build(**{field: value})

        with pytest.raises(ValidationError) as exc_info:
            audit_log.full_clean()

        assert field in exc_info.value.message_dict


class TestPaymentMethodAuditLogRelationships:
    def test_payment_method_relationship_uses_audit_logs_related_name(
        self,
    ):
        audit_log = PaymentMethodAuditLogFactory()

        assert audit_log in audit_log.payment_method.audit_logs.all()

    def test_payment_method_deletion_preserves_audit_log(self):
        audit_log = PaymentMethodAuditLogFactory()
        payment_method = audit_log.payment_method
        snapshot = audit_log.payment_method_id_snapshot

        payment_method.delete()

        audit_log.refresh_from_db()

        assert audit_log.payment_method is None
        assert audit_log.payment_method_id is None
        assert audit_log.payment_method_id_snapshot == snapshot

    def test_payment_method_deletion_does_not_remove_historical_record(
        self,
    ):
        audit_log = PaymentMethodAuditLogFactory()
        audit_log_id = audit_log.pk

        audit_log.payment_method.delete()

        assert PaymentMethodAuditLog.objects.filter(
            pk=audit_log_id
        ).exists()


class TestPaymentMethodAuditLogProperties:
    def test_is_critical_is_true_for_critical_severity(self):
        audit_log = PaymentMethodAuditLogFactory(critical=True)

        assert audit_log.is_critical is True

    @pytest.mark.parametrize(
        "severity",
        [
            PaymentMethodAuditLog.Severity.INFO,
            PaymentMethodAuditLog.Severity.WARNING,
            PaymentMethodAuditLog.Severity.ERROR,
        ],
    )
    def test_is_critical_is_false_for_non_critical_severity(self, severity):
        audit_log = PaymentMethodAuditLogFactory(severity=severity)

        assert audit_log.is_critical is False

    @pytest.mark.parametrize(
        "event_type",
        [
            PaymentMethodAuditLog.EventType.VERIFICATION_FAILED,
            PaymentMethodAuditLog.EventType.PROVIDER_SYNC_FAILED,
        ],
    )
    def test_is_failure_is_true_for_failure_event_types(self, event_type):
        audit_log = PaymentMethodAuditLogFactory(
            event_type=event_type,
            severity=PaymentMethodAuditLog.Severity.INFO,
        )

        assert audit_log.is_failure is True

    @pytest.mark.parametrize(
        "severity",
        [
            PaymentMethodAuditLog.Severity.ERROR,
            PaymentMethodAuditLog.Severity.CRITICAL,
        ],
    )
    def test_is_failure_is_true_for_error_severities(self, severity):
        audit_log = PaymentMethodAuditLogFactory(
            event_type=PaymentMethodAuditLog.EventType.UPDATED,
            severity=severity,
        )

        assert audit_log.is_failure is True

    def test_is_failure_is_false_for_successful_informational_event(self):
        audit_log = PaymentMethodAuditLogFactory(
            event_type=PaymentMethodAuditLog.EventType.UPDATED,
            severity=PaymentMethodAuditLog.Severity.INFO,
        )

        assert audit_log.is_failure is False

    def test_has_changes_is_true_when_changes_exist(self):
        audit_log = PaymentMethodAuditLogFactory(
            changes={
                "status": {
                    "before": "PENDING",
                    "after": "ACTIVE",
                }
            }
        )

        assert audit_log.has_changes is True

    def test_has_changes_is_false_when_changes_are_empty(self):
        audit_log = PaymentMethodAuditLogFactory(without_changes=True)

        assert audit_log.has_changes is False

    def test_has_metadata_is_true_when_metadata_exists(self):
        audit_log = PaymentMethodAuditLogFactory(
            metadata={"source": "payment_api"}
        )

        assert audit_log.has_metadata is True

    def test_has_metadata_is_false_when_metadata_is_empty(self):
        audit_log = PaymentMethodAuditLogFactory(without_metadata=True)

        assert audit_log.has_metadata is False


class TestPaymentMethodAuditLogStringRepresentation:
    def test_string_representation_includes_event_type_and_snapshot(self):
        audit_log = PaymentMethodAuditLogFactory(
            event_type=PaymentMethodAuditLog.EventType.ACTIVATED,
            payment_method_id_snapshot="payment-reference-123",
        )

        result = str(audit_log)

        assert "ACTIVATED" in result
        assert "payment-reference-123" in result
        assert "audit event for payment method" in result

    def test_string_representation_uses_related_payment_method_when_snapshot_missing(
        self,
    ):
        audit_log = PaymentMethodAuditLogFactory()
        audit_log.payment_method_id_snapshot = ""
        audit_log.save(update_fields=["payment_method_id_snapshot"])

        result = str(audit_log)

        assert str(audit_log.payment_method_id) in result

    def test_string_representation_uses_unknown_when_no_reference_exists(
        self,
    ):
        audit_log = PaymentMethodAuditLogFactory(
            without_payment_method=True,
            payment_method_id_snapshot="",
        )

        result = str(audit_log)

        assert "unknown" in result


class TestPaymentMethodAuditLogPersistence:
    def test_save_updates_existing_record(self):
        audit_log = PaymentMethodAuditLogFactory()
        original_description = audit_log.description

        audit_log.description = "Updated audit description"
        audit_log.save()

        audit_log.refresh_from_db()

        assert audit_log.description == "Updated audit description"
        assert audit_log.description != original_description

    def test_save_runs_model_validation(self):
        audit_log = PaymentMethodAuditLogFactory()
        audit_log.actor_email = "invalid-email"

        with pytest.raises(ValidationError):
            audit_log.save()

    def test_save_populates_snapshot_when_related_payment_method_is_set(
        self,
    ):
        audit_log = PaymentMethodAuditLogFactory()
        audit_log.payment_method_id_snapshot = ""

        audit_log.save()

        assert audit_log.payment_method_id_snapshot == str(
            audit_log.payment_method_id
        )

    def test_save_does_not_overwrite_existing_snapshot(self):
        audit_log = PaymentMethodAuditLogFactory()
        snapshot = "original-historical-reference"

        audit_log.payment_method_id_snapshot = snapshot
        audit_log.save()

        audit_log.refresh_from_db()

        assert audit_log.payment_method_id_snapshot == snapshot

    def test_occurred_at_is_set_automatically(self):
        audit_log = PaymentMethodAuditLogFactory()

        assert audit_log.occurred_at is not None

    def test_model_uses_expected_database_table(self):
        assert (
            PaymentMethodAuditLog._meta.db_table
            == "finance_payment_method_audit_logs"
        )

    def test_model_uses_expected_ordering(self):
        assert PaymentMethodAuditLog._meta.ordering == (
            "-occurred_at",
            "-id",
        )

    def test_model_has_expected_indexes(self):
        index_names = {
            index.name for index in PaymentMethodAuditLog._meta.indexes
        }

        assert {
            "fpma_method_event_idx",
            "fpma_actor_idx",
            "fpma_event_time_idx",
            "fpma_severity_time_idx",
            "fpma_correlation_idx",
        }.issubset(index_names)

    def test_model_has_expected_constraints(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentMethodAuditLog._meta.constraints
        }

        assert {
            "fpma_valid_event_type",
            "fpma_valid_actor_type",
            "fpma_valid_severity",
        }.issubset(constraint_names)

    @pytest.mark.parametrize(
        "field,value",
        [
            ("event_type", "INVALID_EVENT"),
            ("actor_type", "INVALID_ACTOR"),
            ("severity", "INVALID_SEVERITY"),
        ],
    )
    def test_database_rejects_invalid_choice_values(self, field, value):
        audit_log = PaymentMethodAuditLogFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentMethodAuditLog.objects.filter(
                    pk=audit_log.pk
                ).update(**{field: value})