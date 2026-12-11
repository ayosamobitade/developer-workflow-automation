from datetime import timedelta
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_audit.payment_provider_audit_log import (
    PaymentProviderAuditLog,
)
from core.finance.payment_providers.services.provider_audit.payment_provider_audit_log_service import (
    count_payment_provider_audit_logs,
    create_payment_provider_audit_log,
    filter_payment_provider_audit_log_queryset,
    get_all_payment_provider_audit_logs,
    get_payment_provider_audit_log,
    get_payment_provider_audit_log_statistics,
    get_payment_provider_audit_logs_for_action,
    get_payment_provider_audit_logs_for_actor,
    get_payment_provider_audit_logs_for_actor_id,
    get_payment_provider_audit_logs_for_category,
    get_payment_provider_audit_logs_for_correlation_id,
    get_payment_provider_audit_logs_for_event_type,
    get_payment_provider_audit_logs_for_export,
    get_payment_provider_audit_logs_for_outcome,
    get_payment_provider_audit_logs_for_provider,
    get_payment_provider_audit_logs_for_provider_id,
    get_payment_provider_audit_logs_for_request_id,
    get_payment_provider_audit_logs_for_severity,
    get_payment_provider_audit_logs_for_source,
    get_payment_provider_audit_logs_for_target,
    get_payment_provider_audit_log_statistics,
    get_payment_provider_audit_log,
    list_payment_provider_audit_logs,
    list_payment_provider_audit_logs_for_export,
    list_payment_provider_critical_audit_logs,
    list_payment_provider_failed_audit_logs,
    list_payment_provider_security_audit_logs,
    list_recent_payment_provider_audit_logs,
    record_payment_provider_audit_event,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def payment_provider():
    return PaymentProviderFactory()


@pytest.fixture
def second_payment_provider():
    return PaymentProviderFactory()


def create_event(
    payment_provider,
    *,
    action=PaymentProviderAuditLog.Action.UPDATED,
    category=PaymentProviderAuditLog.Category.CONFIGURATION,
    severity=PaymentProviderAuditLog.Severity.INFO,
    outcome=PaymentProviderAuditLog.Outcome.SUCCESS,
    source=PaymentProviderAuditLog.Source.SYSTEM,
    event_type="provider.configuration.updated",
    occurred_at=None,
    **kwargs,
):
    return record_payment_provider_audit_event(
        payment_provider=payment_provider,
        action=action,
        category=category,
        severity=severity,
        outcome=outcome,
        source=source,
        event_type=event_type,
        occurred_at=occurred_at or timezone.now(),
        **kwargs,
    )


class TestCreatePaymentProviderAuditLog:
    def test_creates_a_valid_audit_log(self, payment_provider):
        audit_log = create_payment_provider_audit_log(
            payment_provider=payment_provider,
            action=" created ",
            category=" provider ",
            event_type=" provider.created ",
        )

        assert isinstance(audit_log, PaymentProviderAuditLog)
        assert audit_log.pk is not None
        assert audit_log.payment_provider == payment_provider
        assert audit_log.action == PaymentProviderAuditLog.Action.CREATED
        assert audit_log.category == PaymentProviderAuditLog.Category.PROVIDER
        assert audit_log.event_type == "provider.created"
        assert audit_log.actor is None
        assert audit_log.actor_identifier == ""
        assert audit_log.severity == PaymentProviderAuditLog.Severity.INFO
        assert audit_log.outcome == PaymentProviderAuditLog.Outcome.SUCCESS
        assert audit_log.source == PaymentProviderAuditLog.Source.SYSTEM
        assert audit_log.description == ""
        assert audit_log.changes == {}
        assert audit_log.metadata == {}
        assert audit_log.previous_state is None
        assert audit_log.new_state is None
        assert audit_log.occurred_at is not None

    def test_generates_a_timestamp_when_occurred_at_is_omitted(
        self,
        payment_provider,
    ):
        before = timezone.now()

        audit_log = create_payment_provider_audit_log(
            payment_provider=payment_provider,
            action="CREATED",
            category="PROVIDER",
            event_type="provider.created",
        )

        after = timezone.now()

        assert before <= audit_log.occurred_at <= after

    def test_preserves_an_explicit_occurred_at(self, payment_provider):
        occurred_at = timezone.now() - timedelta(days=2)

        audit_log = create_payment_provider_audit_log(
            payment_provider=payment_provider,
            action="UPDATED",
            category="CONFIGURATION",
            event_type="provider.configuration.updated",
            occurred_at=occurred_at,
        )

        assert audit_log.occurred_at == occurred_at

    def test_normalizes_choice_fields(self, payment_provider):
        audit_log = create_payment_provider_audit_log(
            payment_provider=payment_provider,
            action="  created ",
            category=" provider ",
            severity=" high ",
            outcome=" failure ",
            source=" admin ",
            event_type="provider.created",
        )

        assert audit_log.action == "CREATED"
        assert audit_log.category == "PROVIDER"
        assert audit_log.severity == "HIGH"
        assert audit_log.outcome == "FAILURE"
        assert audit_log.source == "ADMIN"

    def test_normalizes_text_fields(self, payment_provider):
        audit_log = create_payment_provider_audit_log(
            payment_provider=payment_provider,
            action="UPDATED",
            category="CONFIGURATION",
            event_type=" provider.configuration.updated ",
            actor_identifier=" operator:123 ",
            description=" Configuration changed ",
            target_type=" PaymentProviderConfiguration ",
            target_id=" config-123 ",
            target_label=" Main configuration ",
            correlation_id=" correlation-123 ",
            request_id=" request-123 ",
            user_agent=" Example client ",
        )

        assert audit_log.event_type == "provider.configuration.updated"
        assert audit_log.actor_identifier == "operator:123"
        assert audit_log.description == "Configuration changed"
        assert audit_log.target_type == "PaymentProviderConfiguration"
        assert audit_log.target_id == "config-123"
        assert audit_log.target_label == "Main configuration"
        assert audit_log.correlation_id == "correlation-123"
        assert audit_log.request_id == "request-123"
        assert audit_log.user_agent == "Example client"

    def test_rejects_missing_required_fields(self, payment_provider):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_audit_log(
                payment_provider=payment_provider,
            )

        assert "action" in exc_info.value.message_dict
        assert "category" in exc_info.value.message_dict
        assert "event_type" in exc_info.value.message_dict

    def test_rejects_missing_payment_provider(self):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_audit_log(
                action="CREATED",
                category="PROVIDER",
                event_type="provider.created",
            )

        assert "payment_provider" in exc_info.value.message_dict

    def test_rejects_unsaved_payment_provider(self):
        class UnsavedProvider:
            pk = None

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_audit_log(
                payment_provider=UnsavedProvider(),
                action="CREATED",
                category="PROVIDER",
                event_type="provider.created",
            )

        assert "payment_provider" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        ("field_name", "value"),
        [
            ("action", "INVALID_ACTION"),
            ("category", "INVALID_CATEGORY"),
            ("severity", "INVALID_SEVERITY"),
            ("outcome", "INVALID_OUTCOME"),
            ("source", "INVALID_SOURCE"),
        ],
    )
    def test_rejects_invalid_choice_values(
        self,
        payment_provider,
        field_name,
        value,
    ):
        payload = {
            "payment_provider": payment_provider,
            "action": "CREATED",
            "category": "PROVIDER",
            "event_type": "provider.created",
            field_name: value,
        }

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_audit_log(**payload)

        assert field_name in exc_info.value.message_dict

    def test_rejects_empty_event_type(self, payment_provider):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_audit_log(
                payment_provider=payment_provider,
                action="CREATED",
                category="PROVIDER",
                event_type=" ",
            )

        assert "event_type" in exc_info.value.message_dict

    def test_rejects_non_string_text_values(self, payment_provider):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_audit_log(
                payment_provider=payment_provider,
                action="CREATED",
                category="PROVIDER",
                event_type="provider.created",
                actor_identifier=123,
            )

        assert "actor_identifier" in exc_info.value.message_dict

    def test_rejects_unknown_fields(self, payment_provider):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_audit_log(
                payment_provider=payment_provider,
                action="CREATED",
                category="PROVIDER",
                event_type="provider.created",
                unsupported_field="not allowed",
            )

        assert "data" in exc_info.value.message_dict
        assert "unsupported_field" in str(exc_info.value.message_dict["data"])

    def test_rejects_non_mapping_json_values(self, payment_provider):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_audit_log(
                payment_provider=payment_provider,
                action="CREATED",
                category="PROVIDER",
                event_type="provider.created",
                changes=["not", "an", "object"],
            )

        assert "changes" in exc_info.value.message_dict

    def test_rejects_non_mapping_metadata(self, payment_provider):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_audit_log(
                payment_provider=payment_provider,
                action="CREATED",
                category="PROVIDER",
                event_type="provider.created",
                metadata="not an object",
            )

        assert "metadata" in exc_info.value.message_dict

    @pytest.mark.parametrize("field_name", ["previous_state", "new_state"])
    def test_rejects_non_mapping_snapshots(
        self,
        payment_provider,
        field_name,
    ):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_audit_log(
                payment_provider=payment_provider,
                action="UPDATED",
                category="CONFIGURATION",
                event_type="provider.configuration.updated",
                **{field_name: ["invalid"]},
            )

        assert field_name in exc_info.value.message_dict

    def test_rejects_invalid_occurred_at(self, payment_provider):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_audit_log(
                payment_provider=payment_provider,
                action="CREATED",
                category="PROVIDER",
                event_type="provider.created",
                occurred_at="not-a-datetime",
            )

        assert "occurred_at" in exc_info.value.message_dict

    def test_rejects_unsaved_actor(self, payment_provider):
        class UnsavedActor:
            pk = None

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_audit_log(
                payment_provider=payment_provider,
                actor=UnsavedActor(),
                action="CREATED",
                category="PROVIDER",
                event_type="provider.created",
            )

        assert "actor" in exc_info.value.message_dict

    def test_rejects_incomplete_target_information(self, payment_provider):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_audit_log(
                payment_provider=payment_provider,
                action="UPDATED",
                category="CONFIGURATION",
                event_type="provider.configuration.updated",
                target_type="PaymentProviderConfiguration",
            )

        assert "target_id" in exc_info.value.message_dict

    def test_rejects_target_identifier_without_target_type(
        self,
        payment_provider,
    ):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_audit_log(
                payment_provider=payment_provider,
                action="UPDATED",
                category="CONFIGURATION",
                event_type="provider.configuration.updated",
                target_id="configuration-123",
            )

        assert "target_type" in exc_info.value.message_dict

    def test_derives_actor_identifier_from_saved_actor(
        self,
        payment_provider,
    ):
        from django.contrib.auth import get_user_model

        user_model = get_user_model()
        user = user_model.objects.create_user(
            username="audit-service-user",
            password="test-password",
        )

        audit_log = create_payment_provider_audit_log(
            payment_provider=payment_provider,
            actor=user,
            action="UPDATED",
            category="CONFIGURATION",
            event_type="provider.configuration.updated",
        )

        assert audit_log.actor == user
        assert audit_log.actor_identifier == f"user:{user.pk}"


class TestAuditPayloadSanitization:
    def test_redacts_sensitive_keys_in_changes(self, payment_provider):
        audit_log = create_event(
            payment_provider,
            changes={
                "enabled": {
                    "previous": False,
                    "current": True,
                },
                "api_key": "top-secret-key",
                "nested": {
                    "access-token": "secret-token",
                    "display_name": "Provider",
                },
            },
        )

        assert audit_log.changes == {
            "enabled": {
                "previous": False,
                "current": True,
            },
            "api_key": "[REDACTED]",
            "nested": {
                "access-token": "[REDACTED]",
                "display_name": "Provider",
            },
        }

    def test_redacts_sensitive_values_in_metadata(self, payment_provider):
        audit_log = create_event(
            payment_provider,
            metadata={
                "source": "admin",
                "authorization": "Bearer private-token",
                "context": [
                    {"password": "secret"},
                    {"operation": "provider.update"},
                ],
            },
        )

        assert audit_log.metadata == {
            "source": "admin",
            "authorization": "[REDACTED]",
            "context": [
                {"password": "[REDACTED]"},
                {"operation": "provider.update"},
            ],
        }

    def test_redacts_sensitive_values_in_snapshots(self, payment_provider):
        audit_log = create_event(
            payment_provider,
            previous_state={
                "enabled": False,
                "credentials": {
                    "client_id": "public-client-id",
                    "client_secret": "private-secret",
                },
            },
            new_state={
                "enabled": True,
                "card_number": "4111111111111111",
            },
        )

        assert audit_log.previous_state == {
            "enabled": False,
            "credentials": "[REDACTED]",
        }
        assert audit_log.new_state == {
            "enabled": True,
            "card_number": "[REDACTED]",
        }

    def test_redacts_sensitive_values_inside_lists(self, payment_provider):
        audit_log = create_event(
            payment_provider,
            changes={
                "items": [
                    {"name": "first", "token": "secret"},
                    {"name": "second", "pin": "1234"},
                ],
            },
        )

        assert audit_log.changes == {
            "items": [
                {"name": "first", "token": "[REDACTED]"},
                {"name": "second", "pin": "[REDACTED]"},
            ],
        }

    def test_does_not_mutate_input_json_objects(self, payment_provider):
        changes = {
            "api_key": "private-value",
            "enabled": True,
        }
        metadata = {"password": "private-password"}

        audit_log = create_event(
            payment_provider,
            changes=changes,
            metadata=metadata,
        )

        assert changes["api_key"] == "private-value"
        assert metadata["password"] == "private-password"
        assert audit_log.changes["api_key"] == "[REDACTED]"
        assert audit_log.metadata["password"] == "[REDACTED]"

    def test_converts_tuple_values_to_json_compatible_lists(
        self,
        payment_provider,
    ):
        audit_log = create_event(
            payment_provider,
            changes={"values": ("first", "second")},
        )

        assert audit_log.changes == {
            "values": ["first", "second"],
        }


class TestRecordPaymentProviderAuditEvent:
    def test_records_event_with_all_supported_fields(self, payment_provider):
        occurred_at = timezone.now() - timedelta(hours=1)

        audit_log = record_payment_provider_audit_event(
            payment_provider=payment_provider,
            action="CREATED",
            category="PROVIDER",
            event_type="provider.created",
            actor_identifier="system:provisioner",
            description="Payment provider was created.",
            severity="MEDIUM",
            outcome="SUCCESS",
            source="AUTOMATION",
            target_type="PaymentProvider",
            target_id=str(payment_provider.pk),
            target_label="Example provider",
            changes={"created": True},
            previous_state=None,
            new_state={"is_active": True},
            metadata={"workflow": "provisioning"},
            correlation_id="correlation-create-001",
            request_id="request-create-001",
            ip_address="192.0.2.10",
            user_agent="Audit service test",
            occurred_at=occurred_at,
        )

        assert audit_log.payment_provider == payment_provider
        assert audit_log.action == "CREATED"
        assert audit_log.category == "PROVIDER"
        assert audit_log.severity == "MEDIUM"
        assert audit_log.outcome == "SUCCESS"
        assert audit_log.source == "AUTOMATION"
        assert audit_log.event_type == "provider.created"
        assert audit_log.actor_identifier == "system:provisioner"
        assert audit_log.description == "Payment provider was created."
        assert audit_log.target_type == "PaymentProvider"
        assert audit_log.target_id == str(payment_provider.pk)
        assert audit_log.target_label == "Example provider"
        assert audit_log.changes == {"created": True}
        assert audit_log.previous_state is None
        assert audit_log.new_state == {"is_active": True}
        assert audit_log.metadata == {"workflow": "provisioning"}
        assert audit_log.correlation_id == "correlation-create-001"
        assert audit_log.request_id == "request-create-001"
        assert audit_log.ip_address == "192.0.2.10"
        assert audit_log.user_agent == "Audit service test"
        assert audit_log.occurred_at == occurred_at

    def test_applies_defaults_for_optional_fields(self, payment_provider):
        audit_log = record_payment_provider_audit_event(
            payment_provider=payment_provider,
            action="UPDATED",
            category="CONFIGURATION",
            event_type="provider.configuration.updated",
        )

        assert audit_log.actor is None
        assert audit_log.actor_identifier == ""
        assert audit_log.severity == PaymentProviderAuditLog.Severity.INFO
        assert audit_log.outcome == PaymentProviderAuditLog.Outcome.SUCCESS
        assert audit_log.source == PaymentProviderAuditLog.Source.SYSTEM
        assert audit_log.description == ""
        assert audit_log.target_type == ""
        assert audit_log.target_id == ""
        assert audit_log.target_label == ""
        assert audit_log.changes == {}
        assert audit_log.previous_state is None
        assert audit_log.new_state is None
        assert audit_log.metadata == {}
        assert audit_log.correlation_id == ""
        assert audit_log.request_id == ""
        assert audit_log.ip_address is None
        assert audit_log.user_agent == ""

    def test_redacts_sensitive_values_through_record_entry_point(
        self,
        payment_provider,
    ):
        audit_log = record_payment_provider_audit_event(
            payment_provider=payment_provider,
            action="CREDENTIAL_ROTATED",
            category="CREDENTIAL",
            event_type="provider.credential.rotated",
            changes={"api_key": "sensitive"},
            previous_state={"client_secret": "old-secret"},
            new_state={"client_secret": "new-secret"},
            metadata={"access_token": "token-value"},
        )

        assert audit_log.changes == {"api_key": "[REDACTED]"}
        assert audit_log.previous_state == {
            "client_secret": "[REDACTED]",
        }
        assert audit_log.new_state == {
            "client_secret": "[REDACTED]",
        }
        assert audit_log.metadata == {
            "access_token": "[REDACTED]",
        }


class TestPaymentProviderAuditLogRetrieval:
    def test_gets_audit_log_by_uuid(self, payment_provider):
        audit_log = create_event(payment_provider)

        result = get_payment_provider_audit_log(audit_log.pk)

        assert result == audit_log

    def test_gets_audit_log_by_uuid_string(self, payment_provider):
        audit_log = create_event(payment_provider)

        result = get_payment_provider_audit_log(str(audit_log.pk))

        assert result == audit_log

    def test_returns_none_for_missing_uuid(self):
        assert get_payment_provider_audit_log(uuid4()) is None

    def test_lists_audit_logs_as_a_lazy_queryset(self, payment_provider):
        audit_log = create_event(payment_provider)

        result = list_payment_provider_audit_logs(
            payment_provider=payment_provider,
        )

        assert isinstance(result, QuerySet)
        assert list(result) == [audit_log]

    def test_returns_base_queryset(self, payment_provider):
        audit_log = create_event(payment_provider)

        result = get_all_payment_provider_audit_logs()

        assert isinstance(result, QuerySet)
        assert audit_log in result

    def test_filters_an_existing_queryset(self, payment_provider):
        matching = create_event(
            payment_provider,
            action="CREATED",
            category="PROVIDER",
        )
        create_event(
            payment_provider,
            action="DELETED",
            category="PROVIDER",
        )

        base_queryset = PaymentProviderAuditLog.objects.filter(
            payment_provider=payment_provider,
        )
        result = filter_payment_provider_audit_log_queryset(
            queryset=base_queryset,
            action="CREATED",
        )

        assert isinstance(result, QuerySet)
        assert list(result) == [matching]

    def test_filters_by_provider_instance(
        self,
        payment_provider,
        second_payment_provider,
    ):
        matching = create_event(payment_provider)
        create_event(second_payment_provider)

        result = get_payment_provider_audit_logs_for_provider(
            payment_provider,
        )

        assert list(result) == [matching]

    def test_filters_by_provider_id(
        self,
        payment_provider,
        second_payment_provider,
    ):
        matching = create_event(payment_provider)
        create_event(second_payment_provider)

        result = get_payment_provider_audit_logs_for_provider_id(
            payment_provider.pk,
        )

        assert list(result) == [matching]

    def test_filters_by_null_actor(self, payment_provider):
        audit_log = create_event(payment_provider)

        assert list(
            get_payment_provider_audit_logs_for_actor(None)
        ) == [audit_log]

    def test_filters_by_null_actor_id(self, payment_provider):
        audit_log = create_event(payment_provider)

        assert list(
            get_payment_provider_audit_logs_for_actor_id(None)
        ) == [audit_log]

    def test_filters_by_action(self, payment_provider):
        matching = create_event(
            payment_provider,
            action="CREATED",
        )
        create_event(payment_provider, action="DELETED")

        result = get_payment_provider_audit_logs_for_action(
            " created ",
            payment_provider=payment_provider,
        )

        assert list(result) == [matching]

    def test_filters_by_category(self, payment_provider):
        matching = create_event(
            payment_provider,
            category="SECURITY",
        )
        create_event(payment_provider, category="CONFIGURATION")

        result = get_payment_provider_audit_logs_for_category(
            " security ",
            payment_provider=payment_provider,
        )

        assert list(result) == [matching]

    def test_filters_by_severity(self, payment_provider):
        matching = create_event(
            payment_provider,
            severity="CRITICAL",
        )
        create_event(payment_provider, severity="INFO")

        result = get_payment_provider_audit_logs_for_severity(
            " critical ",
            payment_provider=payment_provider,
        )

        assert list(result) == [matching]

    def test_filters_by_outcome(self, payment_provider):
        matching = create_event(
            payment_provider,
            outcome="FAILURE",
        )
        create_event(payment_provider, outcome="SUCCESS")

        result = get_payment_provider_audit_logs_for_outcome(
            " failure ",
            payment_provider=payment_provider,
        )

        assert list(result) == [matching]

    def test_filters_by_source(self, payment_provider):
        matching = create_event(
            payment_provider,
            source="WEBHOOK",
        )
        create_event(payment_provider, source="SYSTEM")

        result = get_payment_provider_audit_logs_for_source(
            " webhook ",
            payment_provider=payment_provider,
        )

        assert list(result) == [matching]

    def test_filters_by_event_type_case_insensitively(
        self,
        payment_provider,
    ):
        matching = create_event(
            payment_provider,
            event_type="provider.connection.tested",
        )
        create_event(
            payment_provider,
            event_type="provider.configuration.updated",
        )

        result = get_payment_provider_audit_logs_for_event_type(
            " PROVIDER.CONNECTION.TESTED ",
            payment_provider=payment_provider,
        )

        assert list(result) == [matching]

    def test_filters_by_target(self, payment_provider):
        matching = create_event(
            payment_provider,
            target_type="PaymentProviderAccount",
            target_id="account-123",
        )
        create_event(
            payment_provider,
            target_type="PaymentProviderConfiguration",
            target_id="config-123",
        )

        result = get_payment_provider_audit_logs_for_target(
            " paymentprovideraccount ",
            "account-123",
        )

        assert list(result) == [matching]

    def test_filters_by_correlation_id(self, payment_provider):
        matching = create_event(
            payment_provider,
            correlation_id="correlation-123",
        )
        create_event(
            payment_provider,
            correlation_id="correlation-456",
        )

        result = get_payment_provider_audit_logs_for_correlation_id(
            "correlation-123",
        )

        assert list(result) == [matching]

    def test_filters_by_request_id(self, payment_provider):
        matching = create_event(
            payment_provider,
            request_id="request-123",
        )
        create_event(
            payment_provider,
            request_id="request-456",
        )

        result = get_payment_provider_audit_logs_for_request_id(
            "request-123",
        )

        assert list(result) == [matching]


class TestPaymentProviderAuditLogSpecializedLists:
    def test_lists_security_events_by_category_or_severity(
        self,
        payment_provider,
    ):
        credential_event = create_event(
            payment_provider,
            category="CREDENTIAL",
            severity="INFO",
        )
        critical_event = create_event(
            payment_provider,
            category="CONFIGURATION",
            severity="CRITICAL",
        )
        create_event(
            payment_provider,
            category="CONFIGURATION",
            severity="INFO",
        )

        result = list_payment_provider_security_audit_logs(
            payment_provider=payment_provider,
        )

        assert set(result) == {credential_event, critical_event}

    def test_lists_failed_events(self, payment_provider):
        failure = create_event(payment_provider, outcome="FAILURE")
        partial = create_event(payment_provider, outcome="PARTIAL")
        denied = create_event(payment_provider, outcome="DENIED")
        create_event(payment_provider, outcome="SUCCESS")
        create_event(payment_provider, outcome="PENDING")

        result = list_payment_provider_failed_audit_logs(
            payment_provider=payment_provider,
        )

        assert set(result) == {failure, partial, denied}

    def test_lists_critical_events(self, payment_provider):
        critical = create_event(
            payment_provider,
            severity="CRITICAL",
        )
        create_event(payment_provider, severity="HIGH")
        create_event(payment_provider, severity="INFO")

        result = list_payment_provider_critical_audit_logs(
            payment_provider=payment_provider,
        )

        assert list(result) == [critical]

    def test_specialized_lists_can_be_scoped_to_provider(
        self,
        payment_provider,
        second_payment_provider,
    ):
        matching = create_event(
            payment_provider,
            category="SECURITY",
        )
        create_event(
            second_payment_provider,
            category="SECURITY",
        )

        result = list_payment_provider_security_audit_logs(
            payment_provider=payment_provider,
        )

        assert list(result) == [matching]

    def test_lists_recent_events_in_descending_order(self, payment_provider):
        older = create_event(
            payment_provider,
            occurred_at=timezone.now() - timedelta(hours=2),
        )
        newer = create_event(
            payment_provider,
            occurred_at=timezone.now() - timedelta(hours=1),
        )
        newest = create_event(
            payment_provider,
            occurred_at=timezone.now(),
        )

        result = list_recent_payment_provider_audit_logs(
            payment_provider=payment_provider,
            limit=2,
        )

        assert list(result) == [newest, newer]
        assert older not in result

    @pytest.mark.parametrize("limit", [0, -1, -100])
    def test_recent_events_returns_empty_queryset_for_nonpositive_limit(
        self,
        payment_provider,
        limit,
    ):
        create_event(payment_provider)

        result = list_recent_payment_provider_audit_logs(
            payment_provider=payment_provider,
            limit=limit,
        )

        assert isinstance(result, QuerySet)
        assert list(result) == []

    def test_recent_events_rejects_non_integer_limit(self, payment_provider):
        with pytest.raises(ValidationError) as exc_info:
            list_recent_payment_provider_audit_logs(
                payment_provider=payment_provider,
                limit="10",
            )

        assert "limit" in exc_info.value.message_dict


class TestPaymentProviderAuditLogStatistics:
    def test_returns_grouped_statistics(self, payment_provider):
        create_event(
            payment_provider,
            action="CREATED",
            category="PROVIDER",
            severity="INFO",
            outcome="SUCCESS",
            source="SYSTEM",
        )
        create_event(
            payment_provider,
            action="UPDATED",
            category="CONFIGURATION",
            severity="HIGH",
            outcome="FAILURE",
            source="ADMIN",
        )
        create_event(
            payment_provider,
            action="UPDATED",
            category="CONFIGURATION",
            severity="HIGH",
            outcome="SUCCESS",
            source="ADMIN",
        )

        statistics = get_payment_provider_audit_log_statistics(
            payment_provider=payment_provider,
        )

        assert statistics["total"] == 3
        assert statistics["by_action"] == [
            {"action": "CREATED", "count": 1},
            {"action": "UPDATED", "count": 2},
        ]
        assert statistics["by_category"] == [
            {"category": "CONFIGURATION", "count": 2},
            {"category": "PROVIDER", "count": 1},
        ]
        assert statistics["by_severity"] == [
            {"severity": "HIGH", "count": 2},
            {"severity": "INFO", "count": 1},
        ]
        assert statistics["by_outcome"] == [
            {"outcome": "FAILURE", "count": 1},
            {"outcome": "SUCCESS", "count": 2},
        ]
        assert statistics["by_source"] == [
            {"source": "ADMIN", "count": 2},
            {"source": "SYSTEM", "count": 1},
        ]

    def test_statistics_can_include_all_providers(
        self,
        payment_provider,
        second_payment_provider,
    ):
        create_event(payment_provider)
        create_event(second_payment_provider)

        statistics = get_payment_provider_audit_log_statistics()

        assert statistics["total"] == 2

    def test_statistics_are_scoped_to_provider(
        self,
        payment_provider,
        second_payment_provider,
    ):
        create_event(payment_provider)
        create_event(second_payment_provider)

        statistics = get_payment_provider_audit_log_statistics(
            payment_provider=payment_provider,
        )

        assert statistics["total"] == 1

    def test_counts_matching_audit_logs(self, payment_provider):
        create_event(payment_provider, action="CREATED")
        create_event(payment_provider, action="UPDATED")
        create_event(payment_provider, action="UPDATED")

        assert count_payment_provider_audit_logs(
            payment_provider=payment_provider,
        ) == 3
        assert count_payment_provider_audit_logs(
            payment_provider=payment_provider,
            action="UPDATED",
        ) == 2
        assert count_payment_provider_audit_logs(
            payment_provider=payment_provider,
            action="DELETED",
        ) == 0

    def test_count_can_apply_multiple_filters(self, payment_provider):
        create_event(
            payment_provider,
            action="UPDATED",
            category="CONFIGURATION",
            severity="HIGH",
        )
        create_event(
            payment_provider,
            action="UPDATED",
            category="CONFIGURATION",
            severity="INFO",
        )
        create_event(
            payment_provider,
            action="CREATED",
            category="PROVIDER",
            severity="HIGH",
        )

        assert count_payment_provider_audit_logs(
            payment_provider=payment_provider,
            action="UPDATED",
            category="CONFIGURATION",
            severity="HIGH",
        ) == 1


class TestPaymentProviderAuditLogExport:
    def test_returns_lazy_queryset(self, payment_provider):
        audit_log = create_event(payment_provider)

        result = list_payment_provider_audit_logs_for_export(
            payment_provider=payment_provider,
        )

        assert isinstance(result, QuerySet)
        assert list(result) == [audit_log]

    def test_filters_export_by_provider(
        self,
        payment_provider,
        second_payment_provider,
    ):
        matching = create_event(payment_provider)
        create_event(second_payment_provider)

        result = list_payment_provider_audit_logs_for_export(
            payment_provider=payment_provider,
        )

        assert list(result) == [matching]

    def test_filters_export_by_occurred_at_range(self, payment_provider):
        start = timezone.now() - timedelta(days=2)
        end = timezone.now() - timedelta(days=1)

        before = create_event(
            payment_provider,
            occurred_at=start - timedelta(hours=1),
        )
        inside = create_event(
            payment_provider,
            occurred_at=start + timedelta(hours=1),
        )
        after = create_event(
            payment_provider,
            occurred_at=end + timedelta(hours=1),
        )

        result = list_payment_provider_audit_logs_for_export(
            payment_provider=payment_provider,
            occurred_after=start,
            occurred_before=end,
        )

        assert list(result) == [inside]
        assert before not in result
        assert after not in result

    def test_filters_export_by_category_severity_and_outcome(
        self,
        payment_provider,
    ):
        matching = create_event(
            payment_provider,
            category="SECURITY",
            severity="CRITICAL",
            outcome="FAILURE",
        )
        create_event(
            payment_provider,
            category="SECURITY",
            severity="HIGH",
            outcome="FAILURE",
        )
        create_event(
            payment_provider,
            category="CONFIGURATION",
            severity="CRITICAL",
            outcome="FAILURE",
        )
        create_event(
            payment_provider,
            category="SECURITY",
            severity="CRITICAL",
            outcome="SUCCESS",
        )

        result = list_payment_provider_audit_logs_for_export(
            payment_provider=payment_provider,
            category=" security ",
            severity=" critical ",
            outcome=" failure ",
        )

        assert list(result) == [matching]

    def test_export_orders_events_by_occurred_at_descending(
        self,
        payment_provider,
    ):
        oldest = create_event(
            payment_provider,
            occurred_at=timezone.now() - timedelta(days=2),
        )
        newest = create_event(
            payment_provider,
            occurred_at=timezone.now(),
        )
        middle = create_event(
            payment_provider,
            occurred_at=timezone.now() - timedelta(days=1),
        )

        result = list_payment_provider_audit_logs_for_export(
            payment_provider=payment_provider,
        )

        assert list(result) == [newest, middle, oldest]

    def test_export_alias_matches_primary_export_function(
        self,
        payment_provider,
    ):
        audit_log = create_event(payment_provider)

        result = get_payment_provider_audit_logs_for_export(
            payment_provider=payment_provider,
        )

        assert list(result) == [audit_log]


class TestPaymentProviderAuditLogFilterComposition:
    def test_combines_multiple_filter_fields(self, payment_provider):
        matching = create_event(
            payment_provider,
            action="UPDATED",
            category="CONFIGURATION",
            severity="HIGH",
            outcome="FAILURE",
            source="ADMIN",
            event_type="provider.configuration.failed",
            actor_identifier="operator-123",
            target_type="PaymentProviderConfiguration",
            target_id="config-123",
            correlation_id="correlation-123",
            request_id="request-123",
            ip_address="192.0.2.25",
            description="Provider configuration update failed.",
        )
        create_event(
            payment_provider,
            action="UPDATED",
            category="CONFIGURATION",
            severity="INFO",
            outcome="SUCCESS",
        )

        result = filter_payment_provider_audit_log_queryset(
            payment_provider=payment_provider,
            actor_identifier="OPERATOR-123",
            action=" updated ",
            category=" configuration ",
            severity=" high ",
            outcome=" failure ",
            source=" admin ",
            event_type="PROVIDER.CONFIGURATION.FAILED",
            target_type=" paymentproviderconfiguration ",
            target_id="config-123",
            correlation_id="correlation-123",
            request_id="request-123",
            ip_address="192.0.2.25",
            search="configuration update failed",
        )

        assert list(result) == [matching]

    def test_search_matches_event_description_and_actor_identifier(
        self,
        payment_provider,
    ):
        event_type_match = create_event(
            payment_provider,
            event_type="provider.connection.tested",
        )
        description_match = create_event(
            payment_provider,
            description="A connection attempt timed out.",
        )
        actor_match = create_event(
            payment_provider,
            actor_identifier="integration-runner-42",
        )

        assert event_type_match in filter_payment_provider_audit_log_queryset(
            search="connection.tested",
        )
        assert description_match in filter_payment_provider_audit_log_queryset(
            search="timed out",
        )
        assert actor_match in filter_payment_provider_audit_log_queryset(
            search="integration-runner-42",
        )

    def test_filters_by_occurred_at_bounds(self, payment_provider):
        start = timezone.now()
        before = create_event(
            payment_provider,
            occurred_at=start - timedelta(hours=1),
        )
        inside = create_event(
            payment_provider,
            occurred_at=start + timedelta(minutes=1),
        )
        after = create_event(
            payment_provider,
            occurred_at=start + timedelta(hours=1),
        )

        result = filter_payment_provider_audit_log_queryset(
            occurred_after=start,
            occurred_before=start + timedelta(minutes=30),
        )

        assert list(result) == [inside]
        assert before not in result
        assert after not in result

    def test_filters_by_created_at_bounds(self, payment_provider):
        first = create_event(payment_provider)
        second = create_event(payment_provider)

        lower_bound = first.created_at - timedelta(seconds=1)
        upper_bound = first.created_at + timedelta(seconds=1)

        result = filter_payment_provider_audit_log_queryset(
            created_after=lower_bound,
            created_before=upper_bound,
        )

        assert list(result) == [first]
        assert second not in result

    def test_filters_by_target_presence(self, payment_provider):
        targeted = create_event(
            payment_provider,
            target_type="PaymentProvider",
            target_id=str(payment_provider.pk),
        )
        untargeted = create_event(
            payment_provider,
            target_type="",
            target_id="",
            target_label="",
        )

        assert list(
            filter_payment_provider_audit_log_queryset(has_target=True)
        ) == [targeted]
        assert list(
            filter_payment_provider_audit_log_queryset(has_target=False)
        ) == [untargeted]

    def test_filters_by_actor_presence(self, payment_provider):
        audit_log = create_event(payment_provider)

        assert list(
            filter_payment_provider_audit_log_queryset(has_actor=False)
        ) == [audit_log]
        assert list(
            filter_payment_provider_audit_log_queryset(has_actor=True)
        ) == []

    def test_returns_no_results_for_nonmatching_filters(
        self,
        payment_provider,
    ):
        create_event(payment_provider)

        result = filter_payment_provider_audit_log_queryset(
            payment_provider=payment_provider,
            action="DELETED",
        )

        assert list(result) == []

    def test_list_function_applies_allowed_ordering(self, payment_provider):
        older = create_event(
            payment_provider,
            occurred_at=timezone.now() - timedelta(hours=1),
        )
        newer = create_event(
            payment_provider,
            occurred_at=timezone.now(),
        )

        descending = list_payment_provider_audit_logs(
            payment_provider=payment_provider,
            ordering="-occurred_at",
        )
        ascending = list_payment_provider_audit_logs(
            payment_provider=payment_provider,
            ordering="occurred_at",
        )

        assert list(descending) == [newer, older]
        assert list(ascending) == [older, newer]

    def test_list_function_uses_default_ordering_for_invalid_ordering(
        self,
        payment_provider,
    ):
        older = create_event(
            payment_provider,
            occurred_at=timezone.now() - timedelta(hours=1),
        )
        newer = create_event(
            payment_provider,
            occurred_at=timezone.now(),
        )

        result = list_payment_provider_audit_logs(
            payment_provider=payment_provider,
            ordering="payment_provider__name",
        )

        assert list(result) == [newer, older]