import uuid
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.utils import timezone

from core.finance.payment_methods.models.audit_and_synchronization.payment_method_audit_log import (
    PaymentMethodAuditLog,
)
from core.finance.payment_methods.services.audit_and_synchronization.payment_method_audit_log_service import (
    PaymentMethodAuditLogService,
)
from core.finance.payment_methods.tests.factories.alternative_payment_method_details_factory import (
    PaymentMethodFactory,
)
from core.finance.payment_methods.tests.factories.payment_method_audit_log_factory import (
    PaymentMethodAuditLogFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def payment_method():
    return PaymentMethodFactory()


@pytest.fixture
def audit_log():
    return PaymentMethodAuditLogFactory()


class TestPaymentMethodAuditLogServiceCreate:
    def test_create_persists_audit_log(self):
        audit_log = PaymentMethodAuditLogService.create(
            event_type=PaymentMethodAuditLog.EventType.CREATED,
            actor_type=PaymentMethodAuditLog.ActorType.USER,
            actor_id="user-123",
            description="Payment method created.",
        )

        assert isinstance(audit_log, PaymentMethodAuditLog)
        assert audit_log.pk is not None
        assert PaymentMethodAuditLog.objects.filter(pk=audit_log.pk).exists()

    def test_create_applies_default_values(self):
        audit_log = PaymentMethodAuditLogService.create()

        assert audit_log.event_type == PaymentMethodAuditLog.EventType.OTHER
        assert audit_log.actor_type == PaymentMethodAuditLog.ActorType.UNKNOWN
        assert audit_log.severity == PaymentMethodAuditLog.Severity.INFO
        assert audit_log.changes == {}
        assert audit_log.metadata == {}
        assert audit_log.actor_id == ""
        assert audit_log.description == ""

    def test_create_accepts_all_supported_fields(self, payment_method):
        audit_log = PaymentMethodAuditLogService.create(
            payment_method=payment_method,
            event_type=PaymentMethodAuditLog.EventType.UPDATED,
            payment_method_id_snapshot="",
            actor_type=PaymentMethodAuditLog.ActorType.ADMIN,
            actor_id="admin-123",
            actor_name="Platform Administrator",
            actor_email="admin@example.com",
            severity=PaymentMethodAuditLog.Severity.WARNING,
            description="Payment method details updated.",
            changes={
                "status": {
                    "before": "PENDING",
                    "after": "ACTIVE",
                }
            },
            metadata={
                "origin": "admin_panel",
                "operation_id": "operation-123",
            },
            correlation_id="correlation-123",
            request_id="request-123",
            source="admin_panel",
            ip_address="192.0.2.10",
            user_agent="Test Browser",
        )

        assert audit_log.payment_method == payment_method
        assert audit_log.payment_method_id_snapshot == str(payment_method.pk)
        assert audit_log.event_type == PaymentMethodAuditLog.EventType.UPDATED
        assert audit_log.actor_type == PaymentMethodAuditLog.ActorType.ADMIN
        assert audit_log.actor_id == "admin-123"
        assert audit_log.actor_name == "Platform Administrator"
        assert audit_log.actor_email == "admin@example.com"
        assert audit_log.severity == PaymentMethodAuditLog.Severity.WARNING
        assert audit_log.description == "Payment method details updated."
        assert audit_log.changes["status"]["before"] == "PENDING"
        assert audit_log.changes["status"]["after"] == "ACTIVE"
        assert audit_log.metadata["origin"] == "admin_panel"
        assert audit_log.correlation_id == "correlation-123"
        assert audit_log.request_id == "request-123"
        assert audit_log.source == "admin_panel"
        assert audit_log.ip_address == "192.0.2.10"
        assert audit_log.user_agent == "Test Browser"

    def test_create_populates_payment_method_snapshot(self, payment_method):
        audit_log = PaymentMethodAuditLogService.create(
            payment_method=payment_method,
        )

        assert audit_log.payment_method_id_snapshot == str(payment_method.pk)

    def test_create_preserves_explicit_payment_method_snapshot(
        self,
        payment_method,
    ):
        audit_log = PaymentMethodAuditLogService.create(
            payment_method=payment_method,
            payment_method_id_snapshot="external-payment-method-123",
        )

        assert (
            audit_log.payment_method_id_snapshot
            == "external-payment-method-123"
        )

    def test_create_supports_missing_payment_method(self):
        audit_log = PaymentMethodAuditLogService.create(
            payment_method=None,
            payment_method_id_snapshot="deleted-method-123",
        )

        assert audit_log.payment_method is None
        assert audit_log.payment_method_id_snapshot == "deleted-method-123"

    def test_create_accepts_empty_payloads(self):
        audit_log = PaymentMethodAuditLogService.create(
            changes={},
            metadata={},
        )

        assert audit_log.changes == {}
        assert audit_log.metadata == {}

    def test_create_accepts_non_sensitive_nested_payloads(self):
        changes = {
            "status": {
                "before": "PENDING",
                "after": "ACTIVE",
            },
            "verification": {
                "before": {"verified": False},
                "after": {"verified": True},
            },
        }
        metadata = {
            "request": {
                "origin": "public_api",
                "attempt": 2,
            },
            "labels": ["payment-method", "verification"],
        }

        audit_log = PaymentMethodAuditLogService.create(
            changes=changes,
            metadata=metadata,
        )

        assert audit_log.changes == changes
        assert audit_log.metadata == metadata

    @pytest.mark.parametrize(
        ("field_name", "value"),
        [
            ("changes", None),
            ("metadata", None),
        ],
    )
    def test_create_converts_none_payloads_to_empty_dictionaries(
        self,
        field_name,
        value,
    ):
        audit_log = PaymentMethodAuditLogService.create(
            **{field_name: value}
        )

        assert getattr(audit_log, field_name) == {}

    @pytest.mark.parametrize(
        ("field_name", "value"),
        [
            ("changes", []),
            ("changes", "invalid"),
            ("changes", 123),
            ("changes", True),
            ("metadata", []),
            ("metadata", "invalid"),
            ("metadata", 123),
            ("metadata", True),
        ],
    )
    def test_create_rejects_non_dictionary_payloads(
        self,
        field_name,
        value,
    ):
        with pytest.raises(ValidationError) as exc_info:
            PaymentMethodAuditLogService.create(
                **{field_name: value}
            )

        assert field_name in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "sensitive_key",
        [
            "account_number",
            "accountNumber",
            "card_number",
            "cardPan",
            "cvv",
            "cvc",
            "security_code",
            "password",
            "passwd",
            "pin",
            "otp",
            "one_time_password",
            "token",
            "access_token",
            "refreshToken",
            "auth_token",
            "authorization",
            "credential",
            "secret",
            "private_key",
            "session_id",
            "session_token",
            "bank_account",
            "routing_number",
            "sort_code",
            "iban",
            "swift_code",
        ],
    )
    def test_create_rejects_sensitive_keys_in_changes(self, sensitive_key):
        with pytest.raises(ValidationError) as exc_info:
            PaymentMethodAuditLogService.create(
                changes={sensitive_key: "sensitive-value"},
            )

        assert "changes" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "sensitive_key",
        [
            "account_number",
            "card_number",
            "cvv",
            "password",
            "pin",
            "otp",
            "access_token",
            "refresh_token",
            "authorization",
            "credential",
            "secret",
            "session_token",
            "bank_account",
            "iban",
        ],
    )
    def test_create_rejects_sensitive_keys_in_metadata(self, sensitive_key):
        with pytest.raises(ValidationError) as exc_info:
            PaymentMethodAuditLogService.create(
                metadata={sensitive_key: "sensitive-value"},
            )

        assert "metadata" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        ("field_name", "payload"),
        [
            (
                "changes",
                {"verification": {"credentials": {"password": "secret"}}},
            ),
            (
                "metadata",
                {"request": [{"headers": {"authorization": "secret"}}]},
            ),
            (
                "changes",
                {"items": [{"payment": {"card_number": "4111111111111111"}}]},
            ),
            (
                "metadata",
                {"context": {"nested": [{"session_token": "secret"}]}},
            ),
        ],
    )
    def test_create_rejects_sensitive_keys_recursively(
        self,
        field_name,
        payload,
    ):
        with pytest.raises(ValidationError) as exc_info:
            PaymentMethodAuditLogService.create(
                **{field_name: payload}
            )

        assert field_name in exc_info.value.message_dict

    def test_create_reports_nested_sensitive_key_path(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentMethodAuditLogService.create(
                metadata={
                    "request": {
                        "authentication": {
                            "access_token": "secret",
                        }
                    }
                },
            )

        assert (
            "metadata.request.authentication.access_token"
            in exc_info.value.message_dict["metadata"]
        )

    def test_create_rejects_invalid_actor_email(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentMethodAuditLogService.create(
                actor_email="not-an-email",
            )

        assert "actor_email" in exc_info.value.message_dict

    def test_create_rejects_invalid_event_type(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentMethodAuditLogService.create(
                event_type="NOT_A_REAL_EVENT",
            )

        assert "event_type" in exc_info.value.message_dict

    def test_create_rejects_invalid_actor_type(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentMethodAuditLogService.create(
                actor_type="NOT_A_REAL_ACTOR",
            )

        assert "actor_type" in exc_info.value.message_dict

    def test_create_rejects_invalid_severity(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentMethodAuditLogService.create(
                severity="NOT_A_REAL_SEVERITY",
            )

        assert "severity" in exc_info.value.message_dict

    def test_create_normalizes_choice_values(self):
        audit_log = PaymentMethodAuditLogService.create(
            event_type=" created ",
            actor_type=" user ",
            severity=" warning ",
        )

        assert audit_log.event_type == PaymentMethodAuditLog.EventType.CREATED
        assert audit_log.actor_type == PaymentMethodAuditLog.ActorType.USER
        assert audit_log.severity == PaymentMethodAuditLog.Severity.WARNING

    def test_create_normalizes_text_fields(self):
        audit_log = PaymentMethodAuditLogService.create(
            actor_id=" user-123 ",
            actor_name=" User Name ",
            actor_email="user@example.com",
            correlation_id=" correlation-123 ",
            request_id=" request-123 ",
            source=" public_api ",
            payment_method_id_snapshot=" snapshot-123 ",
        )

        assert audit_log.actor_id == "user-123"
        assert audit_log.actor_name == "User Name"
        assert audit_log.actor_email == "user@example.com"
        assert audit_log.correlation_id == "correlation-123"
        assert audit_log.request_id == "request-123"
        assert audit_log.source == "public_api"
        assert audit_log.payment_method_id_snapshot == "snapshot-123"

    def test_create_records_occurred_at(self):
        before_creation = timezone.now()

        audit_log = PaymentMethodAuditLogService.create()

        after_creation = timezone.now()

        assert before_creation <= audit_log.occurred_at <= after_creation

    def test_create_generates_unique_identifiers(self):
        first = PaymentMethodAuditLogService.create()
        second = PaymentMethodAuditLogService.create()

        assert first.pk != second.pk
        assert isinstance(first.pk, uuid.UUID)
        assert isinstance(second.pk, uuid.UUID)

    def test_create_does_not_persist_invalid_payload(self):
        initial_count = PaymentMethodAuditLog.objects.count()

        with pytest.raises(ValidationError):
            PaymentMethodAuditLogService.create(
                metadata={"password": "must-not-be-stored"},
            )

        assert PaymentMethodAuditLog.objects.count() == initial_count


class TestPaymentMethodAuditLogServiceRecordEvent:
    def test_record_event_delegates_to_create(self):
        audit_log = PaymentMethodAuditLogService.record_event(
            event_type=PaymentMethodAuditLog.EventType.SECURITY_EVENT,
            severity=PaymentMethodAuditLog.Severity.WARNING,
            description="Security event recorded.",
        )

        assert audit_log.event_type == PaymentMethodAuditLog.EventType.SECURITY_EVENT
        assert audit_log.severity == PaymentMethodAuditLog.Severity.WARNING

    def test_record_event_uses_create_defaults(self):
        audit_log = PaymentMethodAuditLogService.record_event()

        assert audit_log.event_type == PaymentMethodAuditLog.EventType.OTHER
        assert audit_log.actor_type == PaymentMethodAuditLog.ActorType.UNKNOWN
        assert audit_log.severity == PaymentMethodAuditLog.Severity.INFO

    def test_record_event_accepts_payment_method(self, payment_method):
        audit_log = PaymentMethodAuditLogService.record_event(
            payment_method=payment_method,
        )

        assert audit_log.payment_method == payment_method
        assert audit_log.payment_method_id_snapshot == str(payment_method.pk)


class TestPaymentMethodAuditLogServicePredefinedEvents:
    @pytest.mark.parametrize(
        ("method_name", "expected_event_type"),
        [
            ("record_created", PaymentMethodAuditLog.EventType.CREATED),
            ("record_updated", PaymentMethodAuditLog.EventType.UPDATED),
            ("record_activated", PaymentMethodAuditLog.EventType.ACTIVATED),
            ("record_deactivated", PaymentMethodAuditLog.EventType.DEACTIVATED),
            ("record_verified", PaymentMethodAuditLog.EventType.VERIFIED),
            (
                "record_verification_failed",
                PaymentMethodAuditLog.EventType.VERIFICATION_FAILED,
            ),
            ("record_default_set", PaymentMethodAuditLog.EventType.DEFAULT_SET),
            (
                "record_default_removed",
                PaymentMethodAuditLog.EventType.DEFAULT_REMOVED,
            ),
            ("record_shared", PaymentMethodAuditLog.EventType.SHARED),
            (
                "record_access_granted",
                PaymentMethodAuditLog.EventType.ACCESS_GRANTED,
            ),
            (
                "record_access_revoked",
                PaymentMethodAuditLog.EventType.ACCESS_REVOKED,
            ),
            (
                "record_authorization_granted",
                PaymentMethodAuditLog.EventType.AUTHORIZATION_GRANTED,
            ),
            (
                "record_authorization_revoked",
                PaymentMethodAuditLog.EventType.AUTHORIZATION_REVOKED,
            ),
            ("record_expired", PaymentMethodAuditLog.EventType.EXPIRED),
            ("record_removed", PaymentMethodAuditLog.EventType.REMOVED),
            (
                "record_provider_synchronized",
                PaymentMethodAuditLog.EventType.PROVIDER_SYNCHRONIZED,
            ),
            (
                "record_provider_sync_failed",
                PaymentMethodAuditLog.EventType.PROVIDER_SYNC_FAILED,
            ),
            (
                "record_compliance_updated",
                PaymentMethodAuditLog.EventType.COMPLIANCE_UPDATED,
            ),
            (
                "record_security_event",
                PaymentMethodAuditLog.EventType.SECURITY_EVENT,
            ),
        ],
    )
    def test_predefined_event_methods_set_expected_event_type(
        self,
        method_name,
        expected_event_type,
    ):
        method = getattr(PaymentMethodAuditLogService, method_name)

        audit_log = method(description="Recorded through event helper.")

        assert audit_log.event_type == expected_event_type

    @pytest.mark.parametrize(
        ("method_name", "expected_severity"),
        [
            (
                "record_verification_failed",
                PaymentMethodAuditLog.Severity.WARNING,
            ),
            (
                "record_provider_sync_failed",
                PaymentMethodAuditLog.Severity.ERROR,
            ),
            (
                "record_security_event",
                PaymentMethodAuditLog.Severity.WARNING,
            ),
        ],
    )
    def test_failure_and_security_helpers_apply_default_severity(
        self,
        method_name,
        expected_severity,
    ):
        audit_log = getattr(
            PaymentMethodAuditLogService,
            method_name,
        )()

        assert audit_log.severity == expected_severity

    @pytest.mark.parametrize(
        "method_name",
        [
            "record_verification_failed",
            "record_provider_sync_failed",
            "record_security_event",
        ],
    )
    def test_failure_and_security_helpers_accept_custom_severity(
        self,
        method_name,
    ):
        audit_log = getattr(
            PaymentMethodAuditLogService,
            method_name,
        )(
            severity=PaymentMethodAuditLog.Severity.CRITICAL,
        )

        assert audit_log.severity == PaymentMethodAuditLog.Severity.CRITICAL

    @pytest.mark.parametrize(
        "method_name",
        [
            "record_created",
            "record_updated",
            "record_activated",
            "record_deactivated",
            "record_verified",
            "record_verification_failed",
            "record_default_set",
            "record_default_removed",
            "record_shared",
            "record_access_granted",
            "record_access_revoked",
            "record_authorization_granted",
            "record_authorization_revoked",
            "record_expired",
            "record_removed",
            "record_provider_synchronized",
            "record_provider_sync_failed",
            "record_compliance_updated",
            "record_security_event",
        ],
    )
    def test_predefined_event_methods_accept_payment_method(
        self,
        method_name,
        payment_method,
    ):
        audit_log = getattr(
            PaymentMethodAuditLogService,
            method_name,
        )(payment_method=payment_method)

        assert audit_log.payment_method == payment_method
        assert audit_log.payment_method_id_snapshot == str(payment_method.pk)

    def test_record_updated_persists_changes(self):
        changes = {
            "status": {
                "before": "PENDING",
                "after": "ACTIVE",
            }
        }

        audit_log = PaymentMethodAuditLogService.record_updated(
            changes=changes,
        )

        assert audit_log.event_type == PaymentMethodAuditLog.EventType.UPDATED
        assert audit_log.changes == changes

    def test_record_updated_defaults_changes_to_empty_dictionary(self):
        audit_log = PaymentMethodAuditLogService.record_updated()

        assert audit_log.changes == {}

    def test_record_compliance_updated_persists_changes(self):
        changes = {
            "compliance_status": {
                "before": "PENDING",
                "after": "APPROVED",
            }
        }

        audit_log = PaymentMethodAuditLogService.record_compliance_updated(
            changes=changes,
        )

        assert (
            audit_log.event_type
            == PaymentMethodAuditLog.EventType.COMPLIANCE_UPDATED
        )
        assert audit_log.changes == changes

    def test_record_event_helper_rejects_event_type_override(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentMethodAuditLogService._record_event(
                event_type=PaymentMethodAuditLog.EventType.CREATED,
                event_type_override="UPDATED",
            )

        assert "event_type" not in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "method_name",
        [
            "record_created",
            "record_updated",
            "record_activated",
            "record_deactivated",
            "record_verified",
            "record_verification_failed",
            "record_default_set",
            "record_default_removed",
            "record_shared",
            "record_access_granted",
            "record_access_revoked",
            "record_authorization_granted",
            "record_authorization_revoked",
            "record_expired",
            "record_removed",
            "record_provider_synchronized",
            "record_provider_sync_failed",
            "record_compliance_updated",
            "record_security_event",
        ],
    )
    def test_predefined_event_methods_reject_event_type_override(
        self,
        method_name,
    ):
        with pytest.raises(TypeError):
            getattr(
                PaymentMethodAuditLogService,
                method_name,
            )(event_type=PaymentMethodAuditLog.EventType.OTHER)


class TestPaymentMethodAuditLogServiceRetrieval:
    def test_get_by_id_returns_matching_record(self, audit_log):
        result = PaymentMethodAuditLogService.get_by_id(audit_log.pk)

        assert result == audit_log

    def test_get_by_id_returns_none_for_unknown_id(self):
        assert PaymentMethodAuditLogService.get_by_id(uuid.uuid4()) is None

    def test_get_by_id_returns_none_for_empty_id(self):
        assert PaymentMethodAuditLogService.get_by_id(None) is None

    def test_get_all_returns_all_records(self):
        first = PaymentMethodAuditLogFactory()
        second = PaymentMethodAuditLogFactory()

        results = PaymentMethodAuditLogService.get_all()

        assert first in results
        assert second in results

    def test_get_for_payment_method_accepts_model_instance(
        self,
        payment_method,
    ):
        audit_log = PaymentMethodAuditLogService.create(
            payment_method=payment_method,
        )

        results = PaymentMethodAuditLogService.get_for_payment_method(
            payment_method
        )

        assert audit_log in results

    def test_get_by_payment_method_id_returns_matching_records(
        self,
        payment_method,
    ):
        audit_log = PaymentMethodAuditLogService.create(
            payment_method=payment_method,
        )

        results = PaymentMethodAuditLogService.get_by_payment_method_id(
            payment_method.pk
        )

        assert audit_log in results

    def test_get_by_payment_method_snapshot_returns_matching_records(
        self,
        payment_method,
    ):
        audit_log = PaymentMethodAuditLogService.create(
            payment_method=payment_method,
        )

        results = PaymentMethodAuditLogService.get_by_payment_method_snapshot(
            str(payment_method.pk)
        )

        assert audit_log in results

    def test_get_by_event_type_returns_matching_records(self):
        audit_log = PaymentMethodAuditLogService.record_created()

        results = PaymentMethodAuditLogService.get_by_event_type(
            PaymentMethodAuditLog.EventType.CREATED
        )

        assert audit_log in results

    def test_get_by_event_types_returns_matching_records(self):
        created = PaymentMethodAuditLogService.record_created()
        updated = PaymentMethodAuditLogService.record_updated()
        PaymentMethodAuditLogService.record_verified()

        results = PaymentMethodAuditLogService.get_by_event_types(
            [
                PaymentMethodAuditLog.EventType.CREATED,
                PaymentMethodAuditLog.EventType.UPDATED,
            ]
        )

        assert created in results
        assert updated in results
        assert results.count() == 2

    def test_get_by_actor_type_returns_matching_records(self):
        audit_log = PaymentMethodAuditLogService.create(
            actor_type=PaymentMethodAuditLog.ActorType.PROVIDER,
        )

        results = PaymentMethodAuditLogService.get_by_actor_type(
            PaymentMethodAuditLog.ActorType.PROVIDER
        )

        assert audit_log in results

    def test_get_by_actor_id_returns_matching_records(self):
        audit_log = PaymentMethodAuditLogService.create(
            actor_id="actor-123",
        )

        results = PaymentMethodAuditLogService.get_by_actor_id("actor-123")

        assert audit_log in results

    def test_get_by_actor_email_returns_matching_records(self):
        audit_log = PaymentMethodAuditLogService.create(
            actor_email="audit@example.com",
        )

        results = PaymentMethodAuditLogService.get_by_actor_email(
            "AUDIT@example.com"
        )

        assert audit_log in results

    def test_get_by_severity_returns_matching_records(self):
        audit_log = PaymentMethodAuditLogService.create(
            severity=PaymentMethodAuditLog.Severity.CRITICAL,
        )

        results = PaymentMethodAuditLogService.get_by_severity(
            PaymentMethodAuditLog.Severity.CRITICAL
        )

        assert audit_log in results

    def test_get_failures_returns_failed_events(self):
        failed = PaymentMethodAuditLogService.record_verification_failed()
        error = PaymentMethodAuditLogService.create(
            severity=PaymentMethodAuditLog.Severity.ERROR,
        )
        successful = PaymentMethodAuditLogService.record_created()

        results = PaymentMethodAuditLogService.get_failures()

        assert failed in results
        assert error in results
        assert successful not in results

    def test_get_successful_events_excludes_failures(self):
        successful = PaymentMethodAuditLogService.record_created()
        failed = PaymentMethodAuditLogService.record_provider_sync_failed()

        results = PaymentMethodAuditLogService.get_successful_events()

        assert successful in results
        assert failed not in results

    def test_get_critical_events_returns_critical_records(self):
        critical = PaymentMethodAuditLogService.create(
            severity=PaymentMethodAuditLog.Severity.CRITICAL,
        )
        PaymentMethodAuditLogService.create(
            severity=PaymentMethodAuditLog.Severity.WARNING,
        )

        results = PaymentMethodAuditLogService.get_critical_events()

        assert critical in results
        assert results.count() == 1

    def test_get_recent_respects_limit(self):
        records = [
            PaymentMethodAuditLogFactory()
            for _ in range(4)
        ]

        results = PaymentMethodAuditLogService.get_recent(limit=2)

        assert results.count() == 2
        assert set(results.values_list("pk", flat=True)).issubset(
            {record.pk for record in records}
        )

    def test_get_recent_for_payment_method_filters_and_limits(
        self,
        payment_method,
    ):
        records = [
            PaymentMethodAuditLogFactory(payment_method=payment_method)
            for _ in range(3)
        ]
        other_payment_method_log = PaymentMethodAuditLogFactory()

        results = PaymentMethodAuditLogService.get_recent_for_payment_method(
            payment_method,
            limit=2,
        )

        assert results.count() == 2
        assert other_payment_method_log not in results
        assert set(results.values_list("pk", flat=True)).issubset(
            {record.pk for record in records}
        )

    def test_get_recent_failures_returns_only_failures(self):
        failed = PaymentMethodAuditLogService.record_verification_failed()
        PaymentMethodAuditLogService.record_created()

        results = PaymentMethodAuditLogService.get_recent_failures()

        assert failed in results
        assert all(record.is_failure for record in results)

    def test_search_returns_matching_records(self):
        audit_log = PaymentMethodAuditLogService.create(
            description="Unique reconciliation operation",
        )

        results = PaymentMethodAuditLogService.search("reconciliation")

        assert audit_log in results

    def test_get_collection_applies_filters(self):
        matching = PaymentMethodAuditLogService.create(
            event_type=PaymentMethodAuditLog.EventType.CREATED,
            actor_type=PaymentMethodAuditLog.ActorType.USER,
            actor_id="user-456",
            severity=PaymentMethodAuditLog.Severity.INFO,
            correlation_id="collection-correlation",
            request_id="collection-request",
            source="public_api",
            changes={"status": {"before": "PENDING", "after": "ACTIVE"}},
            metadata={"origin": "public_api"},
        )
        PaymentMethodAuditLogService.record_updated(
            actor_id="user-456",
        )

        results = PaymentMethodAuditLogService.get_collection(
            event_type=PaymentMethodAuditLog.EventType.CREATED,
            actor_type=PaymentMethodAuditLog.ActorType.USER,
            actor_id="user-456",
            severity=PaymentMethodAuditLog.Severity.INFO,
            correlation_id="collection-correlation",
            request_id="collection-request",
            source="PUBLIC_API",
            has_changes=True,
            has_metadata=True,
        )

        assert list(results) == [matching]

    def test_get_for_date_range_returns_matching_records(self):
        now = timezone.now()
        start = now - timedelta(days=1)
        end = now + timedelta(days=1)

        audit_log = PaymentMethodAuditLogService.create()

        PaymentMethodAuditLog.objects.filter(pk=audit_log.pk).update(
            occurred_at=now
        )

        results = PaymentMethodAuditLogService.get_for_date_range(
            start=start,
            end=end,
        )

        assert audit_log in results

    def test_get_since_returns_matching_records(self):
        audit_log = PaymentMethodAuditLogService.create()
        results = PaymentMethodAuditLogService.get_since(
            timezone.now() - timedelta(minutes=1)
        )

        assert audit_log in results

    def test_get_until_returns_matching_records(self):
        audit_log = PaymentMethodAuditLogService.create()
        results = PaymentMethodAuditLogService.get_until(
            timezone.now() + timedelta(minutes=1)
        )

        assert audit_log in results

    def test_get_with_changes_returns_records_with_changes(self):
        audit_log = PaymentMethodAuditLogService.create(
            changes={"status": "ACTIVE"},
        )

        results = PaymentMethodAuditLogService.get_with_changes()

        assert audit_log in results

    def test_get_with_metadata_returns_records_with_metadata(self):
        audit_log = PaymentMethodAuditLogService.create(
            metadata={"origin": "public_api"},
        )

        results = PaymentMethodAuditLogService.get_with_metadata()

        assert audit_log in results

    def test_get_by_metadata_key_returns_matching_records(self):
        audit_log = PaymentMethodAuditLogService.create(
            metadata={"origin": "public_api"},
        )

        results = PaymentMethodAuditLogService.get_by_metadata_key("origin")

        assert audit_log in results

    def test_get_by_metadata_value_returns_matching_records(self):
        audit_log = PaymentMethodAuditLogService.create(
            metadata={"origin": "public_api"},
        )

        results = PaymentMethodAuditLogService.get_by_metadata_value(
            "origin",
            "public_api",
        )

        assert audit_log in results

    def test_get_by_change_key_returns_matching_records(self):
        audit_log = PaymentMethodAuditLogService.create(
            changes={"status": {"before": "PENDING", "after": "ACTIVE"}},
        )

        results = PaymentMethodAuditLogService.get_by_change_key("status")

        assert audit_log in results

    def test_get_for_display_returns_queryset(self):
        PaymentMethodAuditLogService.create()

        results = PaymentMethodAuditLogService.get_for_display()

        assert results.model is PaymentMethodAuditLog
        assert results.count() == 1

    def test_get_for_export_returns_complete_records(self):
        audit_log = PaymentMethodAuditLogService.create(
            changes={"status": "ACTIVE"},
            metadata={"origin": "public_api"},
            user_agent="Test Browser",
        )

        results = PaymentMethodAuditLogService.get_for_export()

        assert audit_log in results
        assert "changes" not in results.query.deferred_loading[0]
        assert "metadata" not in results.query.deferred_loading[0]
        assert "user_agent" not in results.query.deferred_loading[0]


class TestPaymentMethodAuditLogServiceCountsAndExistence:
    def test_count_all_returns_total_records(self):
        PaymentMethodAuditLogFactory.create_batch(3)

        assert PaymentMethodAuditLogService.count_all() == 3

    def test_count_for_payment_method_returns_matching_count(
        self,
        payment_method,
    ):
        PaymentMethodAuditLogFactory.create_batch(
            2,
            payment_method=payment_method,
        )
        PaymentMethodAuditLogFactory()

        assert (
            PaymentMethodAuditLogService.count_for_payment_method(
                payment_method.pk
            )
            == 2
        )

    def test_count_by_event_type_returns_matching_count(self):
        PaymentMethodAuditLogService.record_created()
        PaymentMethodAuditLogService.record_created()
        PaymentMethodAuditLogService.record_updated()

        assert (
            PaymentMethodAuditLogService.count_by_event_type(
                PaymentMethodAuditLog.EventType.CREATED
            )
            == 2
        )

    def test_count_by_actor_type_returns_matching_count(self):
        PaymentMethodAuditLogService.create(
            actor_type=PaymentMethodAuditLog.ActorType.USER,
        )
        PaymentMethodAuditLogService.create(
            actor_type=PaymentMethodAuditLog.ActorType.USER,
        )
        PaymentMethodAuditLogService.create(
            actor_type=PaymentMethodAuditLog.ActorType.SYSTEM,
        )

        assert (
            PaymentMethodAuditLogService.count_by_actor_type(
                PaymentMethodAuditLog.ActorType.USER
            )
            == 2
        )

    def test_count_by_severity_returns_matching_count(self):
        PaymentMethodAuditLogService.create(
            severity=PaymentMethodAuditLog.Severity.ERROR,
        )
        PaymentMethodAuditLogService.create(
            severity=PaymentMethodAuditLog.Severity.ERROR,
        )
        PaymentMethodAuditLogService.create(
            severity=PaymentMethodAuditLog.Severity.INFO,
        )

        assert (
            PaymentMethodAuditLogService.count_by_severity(
                PaymentMethodAuditLog.Severity.ERROR
            )
            == 2
        )

    def test_count_failures_returns_failure_count(self):
        PaymentMethodAuditLogService.record_verification_failed()
        PaymentMethodAuditLogService.record_provider_sync_failed()
        PaymentMethodAuditLogService.record_created()

        assert PaymentMethodAuditLogService.count_failures() == 2

    def test_count_critical_returns_critical_count(self):
        PaymentMethodAuditLogService.create(
            severity=PaymentMethodAuditLog.Severity.CRITICAL,
        )
        PaymentMethodAuditLogService.create(
            severity=PaymentMethodAuditLog.Severity.INFO,
        )

        assert PaymentMethodAuditLogService.count_critical() == 1

    def test_count_by_source_returns_matching_count(self):
        PaymentMethodAuditLogService.create(source="public_api")
        PaymentMethodAuditLogService.create(source="PUBLIC_API")
        PaymentMethodAuditLogService.create(source="admin_panel")

        assert PaymentMethodAuditLogService.count_by_source("public_api") == 2

    def test_count_by_correlation_id_returns_matching_count(self):
        PaymentMethodAuditLogService.create(
            correlation_id="shared-correlation",
        )
        PaymentMethodAuditLogService.create(
            correlation_id="shared-correlation",
        )
        PaymentMethodAuditLogService.create(
            correlation_id="another-correlation",
        )

        assert (
            PaymentMethodAuditLogService.count_by_correlation_id(
                "shared-correlation"
            )
            == 2
        )

    def test_count_by_event_type_grouped_returns_grouped_counts(self):
        PaymentMethodAuditLogService.record_created()
        PaymentMethodAuditLogService.record_created()
        PaymentMethodAuditLogService.record_updated()

        results = {
            item["event_type"]: item["total"]
            for item in PaymentMethodAuditLogService.count_by_event_type_grouped()
        }

        assert results[PaymentMethodAuditLog.EventType.CREATED] == 2
        assert results[PaymentMethodAuditLog.EventType.UPDATED] == 1

    def test_count_by_severity_grouped_returns_grouped_counts(self):
        PaymentMethodAuditLogService.create(
            severity=PaymentMethodAuditLog.Severity.INFO,
        )
        PaymentMethodAuditLogService.create(
            severity=PaymentMethodAuditLog.Severity.INFO,
        )
        PaymentMethodAuditLogService.create(
            severity=PaymentMethodAuditLog.Severity.ERROR,
        )

        results = {
            item["severity"]: item["total"]
            for item in PaymentMethodAuditLogService.count_by_severity_grouped()
        }

        assert results[PaymentMethodAuditLog.Severity.INFO] == 2
        assert results[PaymentMethodAuditLog.Severity.ERROR] == 1

    def test_exists_for_payment_method_returns_true(
        self,
        payment_method,
    ):
        PaymentMethodAuditLogService.create(
            payment_method=payment_method,
        )

        assert PaymentMethodAuditLogService.exists_for_payment_method(
            payment_method.pk
        )

    def test_exists_for_payment_method_returns_false_for_unknown_id(self):
        assert not PaymentMethodAuditLogService.exists_for_payment_method(
            uuid.uuid4()
        )

    def test_exists_for_correlation_id_returns_true(self):
        PaymentMethodAuditLogService.create(
            correlation_id="exists-correlation",
        )

        assert PaymentMethodAuditLogService.exists_for_correlation_id(
            "exists-correlation"
        )

    def test_exists_for_correlation_id_returns_false(self):
        assert not PaymentMethodAuditLogService.exists_for_correlation_id(
            "missing-correlation"
        )

    def test_exists_for_request_id_returns_true(self):
        PaymentMethodAuditLogService.create(
            request_id="exists-request",
        )

        assert PaymentMethodAuditLogService.exists_for_request_id(
            "exists-request"
        )

    def test_exists_for_request_id_returns_false(self):
        assert not PaymentMethodAuditLogService.exists_for_request_id(
            "missing-request"
        )


class TestPaymentMethodAuditLogServicePayloadValidation:
    @pytest.mark.parametrize(
        "key",
        [
            "accountnumber",
            "cardpan",
            "cvv",
            "cvc",
            "password",
            "passwd",
            "pin",
            "otp",
            "onetimepassword",
            "token",
            "accesstoken",
            "refreshtoken",
            "authtoken",
            "authorization",
            "credential",
            "secret",
            "privatekey",
            "sessionid",
            "sessiontoken",
            "bankaccount",
            "routingnumber",
            "sortcode",
            "iban",
            "swiftcode",
        ],
    )
    def test_sensitive_key_normalization(self, key):
        normalized = PaymentMethodAuditLogService._normalize_sensitive_key(
            key
        )

        assert normalized == key.lower()
        assert PaymentMethodAuditLogService._is_sensitive_key(normalized)

    def test_sensitive_key_normalization_removes_separators(self):
        normalized = PaymentMethodAuditLogService._normalize_sensitive_key(
            "Access_Token"
        )

        assert normalized == "accesstoken"
        assert PaymentMethodAuditLogService._is_sensitive_key(normalized)

    def test_sensitive_key_normalization_handles_non_string_keys(self):
        normalized = PaymentMethodAuditLogService._normalize_sensitive_key(
            12345
        )

        assert normalized == "12345"
        assert not PaymentMethodAuditLogService._is_sensitive_key(normalized)

    def test_is_sensitive_key_rejects_embedded_sensitive_fragment(self):
        assert PaymentMethodAuditLogService._is_sensitive_key(
            "provideraccesstokenvalue"
        )

    def test_is_sensitive_key_accepts_safe_key(self):
        assert not PaymentMethodAuditLogService._is_sensitive_key(
            "verification_status"
        )

    def test_validate_payload_accepts_dictionary(self):
        PaymentMethodAuditLogService._validate_payload(
            {"status": "ACTIVE"},
            "metadata",
        )

    @pytest.mark.parametrize(
        "payload",
        [
            None,
            [],
            (),
            "invalid",
            1,
            False,
        ],
    )
    def test_validate_payload_rejects_non_dictionary(self, payload):
        with pytest.raises(ValidationError):
            PaymentMethodAuditLogService._validate_payload(
                payload,
                "metadata",
            )

    def test_validate_mapping_keys_accepts_safe_nested_values(self):
        PaymentMethodAuditLogService._validate_mapping_keys(
            {
                "status": {
                    "before": "PENDING",
                    "after": "ACTIVE",
                },
                "labels": ["verified", "active"],
            },
            "changes",
        )

    def test_validate_mapping_keys_rejects_sensitive_nested_mapping(self):
        with pytest.raises(ValidationError):
            PaymentMethodAuditLogService._validate_mapping_keys(
                {
                    "request": {
                        "headers": {
                            "authorization": "Bearer secret",
                        }
                    }
                },
                "metadata",
            )

    def test_validate_mapping_keys_rejects_sensitive_mapping_in_sequence(self):
        with pytest.raises(ValidationError):
            PaymentMethodAuditLogService._validate_mapping_keys(
                {
                    "attempts": [
                        {"status": "FAILED"},
                        {"credentials": {"password": "secret"}},
                    ]
                },
                "metadata",
            )

    def test_validate_mapping_keys_accepts_scalar_values(self):
        PaymentMethodAuditLogService._validate_mapping_keys(
            {
                "attempt": 2,
                "successful": True,
                "message": "Verification completed.",
                "optional": None,
            },
            "metadata",
        )


class TestPaymentMethodAuditLogServiceHistoricalBehavior:
    def test_service_does_not_expose_update_operation(self):
        assert not hasattr(PaymentMethodAuditLogService, "update")

    def test_service_does_not_expose_delete_operation(self):
        assert not hasattr(PaymentMethodAuditLogService, "delete")

    def test_payment_method_deletion_preserves_audit_record_snapshot(
        self,
        payment_method,
    ):
        audit_log = PaymentMethodAuditLogService.create(
            payment_method=payment_method,
        )
        payment_method_id = payment_method.pk
        snapshot = str(payment_method_id)

        payment_method.delete()

        audit_log.refresh_from_db()

        assert audit_log.payment_method is None
        assert audit_log.payment_method_id_snapshot == snapshot

    def test_audit_record_remains_after_related_payment_method_deletion(
        self,
        payment_method,
    ):
        audit_log = PaymentMethodAuditLogService.create(
            payment_method=payment_method,
        )

        payment_method.delete()

        assert PaymentMethodAuditLog.objects.filter(
            pk=audit_log.pk
        ).exists()

    def test_service_creation_is_atomic(self, monkeypatch):
        original_create = PaymentMethodAuditLog.objects.create

        def failing_create(**kwargs):
            raise RuntimeError("Simulated persistence failure.")

        monkeypatch.setattr(
            PaymentMethodAuditLog.objects,
            "create",
            failing_create,
        )

        with pytest.raises(RuntimeError):
            PaymentMethodAuditLogService.create()

        monkeypatch.setattr(
            PaymentMethodAuditLog.objects,
            "create",
            original_create,
        )

        assert PaymentMethodAuditLog.objects.count() == 0

    def test_service_uses_expected_model_and_selector(self):
        assert PaymentMethodAuditLogService.model is PaymentMethodAuditLog

        from core.finance.payment_methods.selectors.audit_and_synchronization.payment_method_audit_log_selector import (
            PaymentMethodAuditLogSelector,
        )

        assert PaymentMethodAuditLogService.selector is PaymentMethodAuditLogSelector