from future import annotations

from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_security_audit_log import (
WalletSecurityAuditLog,
)
from core.finance.wallets.services.analytics_and_audit.wallet_security_audit_log_service import (
WalletSecurityAuditLogService,
)

class WalletSecurityAuditLogServiceTests(TestCase):
"""Tests for recording and retrieving wallet security audit records."""

Code
def valid_record_data(self, **overrides):
    data = {
        "actor_type": WalletSecurityAuditLog.ActorType.SERVICE,
        "actor_reference": "security-service",
        "event_category": WalletSecurityAuditLog.EventCategory.AUTHENTICATION,
        "event_type": "authentication.login",
        "description": "Authentication attempt recorded.",
        "outcome": WalletSecurityAuditLog.EventOutcome.SUCCESS,
        "severity": WalletSecurityAuditLog.Severity.INFO,
        "source": "wallets",
    }
    data.update(overrides)
    return data

def record_count(self):
    return WalletSecurityAuditLog.objects.count()

def test_record_creates_and_persists_a_valid_audit_record(self):
    record = WalletSecurityAuditLogService.record(
        **self.valid_record_data()
    )

    self.assertIsInstance(record, WalletSecurityAuditLog)
    self.assertTrue(
        WalletSecurityAuditLog.objects.filter(pk=record.pk).exists()
    )
    self.assertEqual(record.event_type, "authentication.login")
    self.assertEqual(
        record.actor_type,
        WalletSecurityAuditLog.ActorType.SERVICE,
    )
    self.assertEqual(record.actor_reference, "security-service")
    self.assertEqual(
        record.event_category,
        WalletSecurityAuditLog.EventCategory.AUTHENTICATION,
    )
    self.assertEqual(
        record.outcome,
        WalletSecurityAuditLog.EventOutcome.SUCCESS,
    )
    self.assertEqual(
        record.severity,
        WalletSecurityAuditLog.Severity.INFO,
    )

def test_record_uses_model_defaults_for_optional_fields(self):
    record = WalletSecurityAuditLogService.record(
        actor_type=WalletSecurityAuditLog.ActorType.SYSTEM,
        event_category=WalletSecurityAuditLog.EventCategory.OTHER,
        event_type="system.security_check",
    )

    self.assertIsNone(record.wallet_id)
    self.assertIsNone(record.actor_id)
    self.assertEqual(record.actor_reference, "")
    self.assertEqual(record.description, "")
    self.assertEqual(
        record.outcome,
        WalletSecurityAuditLog.EventOutcome.UNKNOWN,
    )
    self.assertEqual(
        record.severity,
        WalletSecurityAuditLog.Severity.INFO,
    )
    self.assertEqual(record.metadata, {})
    self.assertIsNotNone(record.occurred_at)
    self.assertIsNotNone(record.recorded_at)

def test_record_accepts_actor_reference_for_user_actor_type(self):
    record = WalletSecurityAuditLogService.record(
        actor_type=WalletSecurityAuditLog.ActorType.USER,
        actor_reference="external-user-123",
        event_category=WalletSecurityAuditLog.EventCategory.AUTHORIZATION,
        event_type="authorization.permission_checked",
    )

    self.assertEqual(record.actor_type, "USER")
    self.assertEqual(record.actor_reference, "external-user-123")

def test_record_accepts_actor_reference_for_admin_actor_type(self):
    record = WalletSecurityAuditLogService.record(
        actor_type=WalletSecurityAuditLog.ActorType.ADMIN,
        actor_reference="admin-operator-42",
        event_category=WalletSecurityAuditLog.EventCategory.ADMINISTRATION,
        event_type="security.admin_action",
    )

    self.assertEqual(record.actor_type, "ADMIN")
    self.assertEqual(record.actor_reference, "admin-operator-42")

def test_record_accepts_anonymous_event_without_actor(self):
    record = WalletSecurityAuditLogService.record(
        actor_type=WalletSecurityAuditLog.ActorType.ANONYMOUS,
        event_category=WalletSecurityAuditLog.EventCategory.AUTHENTICATION,
        event_type="authentication.unauthenticated_attempt",
    )

    self.assertEqual(record.actor_type, "ANONYMOUS")
    self.assertIsNone(record.actor_id)

def test_record_accepts_wallet_foreign_key_id(self):
    wallet_id = uuid4()

    record = WalletSecurityAuditLogService.record(
        wallet_id=wallet_id,
        **self.valid_record_data(),
    )

    self.assertEqual(record.wallet_id, wallet_id)

def test_record_accepts_actor_foreign_key_id(self):
    actor_id = uuid4()

    record = WalletSecurityAuditLogService.record(
        actor_id=actor_id,
        actor_type=WalletSecurityAuditLog.ActorType.USER,
        event_category=WalletSecurityAuditLog.EventCategory.AUTHENTICATION,
        event_type="authentication.user_login",
    )

    self.assertEqual(record.actor_id, actor_id)

def test_record_accepts_supplied_occurrence_timestamp(self):
    occurred_at = timezone.now() - timedelta(hours=3)

    record = WalletSecurityAuditLogService.record(
        occurred_at=occurred_at,
        **self.valid_record_data(),
    )

    self.assertEqual(record.occurred_at, occurred_at)

def test_record_does_not_allow_callers_to_override_recorded_at(self):
    with self.assertRaises(TypeError):
        WalletSecurityAuditLogService.record(
            recorded_at=timezone.now(),
            **self.valid_record_data(),
        )

    self.assertEqual(self.record_count(), 0)

def test_record_does_not_allow_callers_to_override_primary_key(self):
    with self.assertRaises(TypeError):
        WalletSecurityAuditLogService.record(
            id=uuid4(),
            **self.valid_record_data(),
        )

    self.assertEqual(self.record_count(), 0)

def test_record_rejects_missing_required_event_category(self):
    with self.assertRaises(TypeError):
        WalletSecurityAuditLogService.record(
            event_type="authentication.login",
            actor_type=WalletSecurityAuditLog.ActorType.SERVICE,
        )

    self.assertEqual(self.record_count(), 0)

def test_record_rejects_missing_required_event_type(self):
    with self.assertRaises(TypeError):
        WalletSecurityAuditLogService.record(
            event_category=WalletSecurityAuditLog.EventCategory.AUTHENTICATION,
            actor_type=WalletSecurityAuditLog.ActorType.SERVICE,
        )

    self.assertEqual(self.record_count(), 0)

def test_record_rejects_blank_event_type(self):
    with self.assertRaises(ValidationError):
        WalletSecurityAuditLogService.record(
            event_type="",
            **self.valid_record_data(),
        )

    self.assertEqual(self.record_count(), 0)

def test_record_rejects_whitespace_only_event_type(self):
    with self.assertRaises(ValidationError):
        WalletSecurityAuditLogService.record(
            event_type="   ",
            **self.valid_record_data(),
        )

    self.assertEqual(self.record_count(), 0)

def test_record_rejects_event_type_with_surrounding_whitespace(self):
    with self.assertRaises(ValidationError):
        WalletSecurityAuditLogService.record(
            event_type=" authentication.login ",
            **self.valid_record_data(),
        )

    self.assertEqual(self.record_count(), 0)

def test_record_rejects_invalid_metadata(self):
    with self.assertRaises(ValidationError):
        WalletSecurityAuditLogService.record(
            metadata="not-a-json-object-or-array",
            **self.valid_record_data(),
        )

    self.assertEqual(self.record_count(), 0)

def test_record_rejects_invalid_before_state(self):
    with self.assertRaises(ValidationError):
        WalletSecurityAuditLogService.record(
            before_state="invalid-state",
            **self.valid_record_data(),
        )

    self.assertEqual(self.record_count(), 0)

def test_record_rejects_invalid_after_state(self):
    with self.assertRaises(ValidationError):
        WalletSecurityAuditLogService.record(
            after_state=123,
            **self.valid_record_data(),
        )

    self.assertEqual(self.record_count(), 0)

def test_record_accepts_dictionary_and_list_json_values(self):
    record = WalletSecurityAuditLogService.record(
        before_state={"status": "inactive"},
        after_state=[{"status": "active"}],
        metadata={"source": "test", "attempt": 1},
        **self.valid_record_data(),
    )

    self.assertEqual(record.before_state, {"status": "inactive"})
    self.assertEqual(record.after_state, [{"status": "active"}])
    self.assertEqual(
        record.metadata,
        {"source": "test", "attempt": 1},
    )

def test_record_rejects_anonymous_actor_with_authenticated_actor_id(self):
    with self.assertRaises(ValidationError):
        WalletSecurityAuditLogService.record(
            actor_id=uuid4(),
            actor_type=WalletSecurityAuditLog.ActorType.ANONYMOUS,
            event_category=WalletSecurityAuditLog.EventCategory.AUTHENTICATION,
            event_type="authentication.anonymous_attempt",
        )

    self.assertEqual(self.record_count(), 0)

def test_record_rejects_user_actor_without_actor_or_reference(self):
    with self.assertRaises(ValidationError):
        WalletSecurityAuditLogService.record(
            actor_type=WalletSecurityAuditLog.ActorType.USER,
            event_category=WalletSecurityAuditLog.EventCategory.AUTHENTICATION,
            event_type="authentication.user_login",
        )

    self.assertEqual(self.record_count(), 0)

def test_record_rejects_admin_actor_without_actor_or_reference(self):
    with self.assertRaises(ValidationError):
        WalletSecurityAuditLogService.record(
            actor_type=WalletSecurityAuditLog.ActorType.ADMIN,
            event_category=WalletSecurityAuditLog.EventCategory.ADMINISTRATION,
            event_type="security.admin_action",
        )

    self.assertEqual(self.record_count(), 0)

def test_record_from_data_persists_a_valid_record(self):
    data = self.valid_record_data(
        event_type="security.device_registered",
        event_category=WalletSecurityAuditLog.EventCategory.DEVICE,
        metadata={"device_trusted": True},
    )

    record = WalletSecurityAuditLogService.record_from_data(data)

    self.assertTrue(
        WalletSecurityAuditLog.objects.filter(pk=record.pk).exists()
    )
    self.assertEqual(record.event_type, "security.device_registered")
    self.assertEqual(record.metadata, {"device_trusted": True})

def test_record_from_data_does_not_mutate_input_dictionary(self):
    data = self.valid_record_data()
    original_data = data.copy()

    WalletSecurityAuditLogService.record_from_data(data)

    self.assertEqual(data, original_data)

def test_record_from_data_rejects_non_dictionary_input(self):
    for invalid_data in (None, [], "invalid", 123):
        with self.subTest(value=invalid_data):
            with self.assertRaises(TypeError):
                WalletSecurityAuditLogService.record_from_data(
                    invalid_data
                )

    self.assertEqual(self.record_count(), 0)

def test_record_from_data_rejects_unknown_fields(self):
    data = self.valid_record_data(unrecognized_field="value")

    with self.assertRaises(ValidationError) as context:
        WalletSecurityAuditLogService.record_from_data(data)

    self.assertIn(
        "unrecognized_field",
        str(context.exception),
    )
    self.assertEqual(self.record_count(), 0)

def test_record_from_data_rejects_primary_key_override(self):
    data = self.valid_record_data(id=uuid4())

    with self.assertRaises(ValidationError):
        WalletSecurityAuditLogService.record_from_data(data)

    self.assertEqual(self.record_count(), 0)

def test_record_from_data_rejects_recorded_at_override(self):
    data = self.valid_record_data(recorded_at=timezone.now())

    with self.assertRaises(ValidationError):
        WalletSecurityAuditLogService.record_from_data(data)

    self.assertEqual(self.record_count(), 0)

def test_record_from_data_rejects_both_wallet_and_wallet_id(self):
    data = self.valid_record_data(
        wallet=None,
        wallet_id=uuid4(),
    )

    with self.assertRaises(ValidationError) as context:
        WalletSecurityAuditLogService.record_from_data(data)

    self.assertIn("wallet", context.exception.message_dict)
    self.assertEqual(self.record_count(), 0)

def test_record_from_data_rejects_both_actor_and_actor_id(self):
    data = self.valid_record_data(
        actor=None,
        actor_id=uuid4(),
    )

    with self.assertRaises(ValidationError) as context:
        WalletSecurityAuditLogService.record_from_data(data)

    self.assertIn("actor", context.exception.message_dict)
    self.assertEqual(self.record_count(), 0)

def test_record_from_data_accepts_wallet_id_without_wallet_object(self):
    wallet_id = uuid4()

    record = WalletSecurityAuditLogService.record_from_data(
        self.valid_record_data(wallet_id=wallet_id)
    )

    self.assertEqual(record.wallet_id, wallet_id)

def test_record_many_persists_multiple_records(self):
    records = [
        self.valid_record_data(
            event_type="authentication.login",
        ),
        self.valid_record_data(
            event_type="authentication.logout",
            event_category=WalletSecurityAuditLog.EventCategory.SESSION,
        ),
        self.valid_record_data(
            event_type="security.device_registered",
            event_category=WalletSecurityAuditLog.EventCategory.DEVICE,
        ),
    ]

    created_records = WalletSecurityAuditLogService.record_many(records)

    self.assertEqual(len(created_records), 3)
    self.assertEqual(self.record_count(), 3)
    self.assertEqual(
        [record.event_type for record in created_records],
        [
            "authentication.login",
            "authentication.logout",
            "security.device_registered",
        ],
    )

def test_record_many_accepts_generator_input(self):
    records = (
        self.valid_record_data(event_type=f"security.event_{index}")
        for index in range(3)
    )

    created_records = WalletSecurityAuditLogService.record_many(records)

    self.assertEqual(len(created_records), 3)
    self.assertEqual(self.record_count(), 3)

def test_record_many_returns_empty_list_for_empty_iterable(self):
    created_records = WalletSecurityAuditLogService.record_many([])

    self.assertEqual(created_records, [])
    self.assertEqual(self.record_count(), 0)

def test_record_many_rejects_dictionary_input(self):
    with self.assertRaises(TypeError):
        WalletSecurityAuditLogService.record_many(
            self.valid_record_data()
        )

    self.assertEqual(self.record_count(), 0)

def test_record_many_rejects_string_input(self):
    with self.assertRaises(TypeError):
        WalletSecurityAuditLogService.record_many("invalid")

    self.assertEqual(self.record_count(), 0)

def test_record_many_rejects_bytes_input(self):
    with self.assertRaises(TypeError):
        WalletSecurityAuditLogService.record_many(b"invalid")

    self.assertEqual(self.record_count(), 0)

def test_record_many_rolls_back_all_records_when_validation_fails(self):
    records = [
        self.valid_record_data(event_type="security.valid_event"),
        self.valid_record_data(event_type=" "),
        self.valid_record_data(event_type="security.unreached_event"),
    ]

    with self.assertRaises(ValidationError):
        WalletSecurityAuditLogService.record_many(records)

    self.assertEqual(self.record_count(), 0)

def test_record_many_rolls_back_all_records_when_later_record_has_unknown_field(
    self,
):
    records = [
        self.valid_record_data(event_type="security.valid_event"),
        self.valid_record_data(
            event_type="security.invalid_event",
            unsupported_field="value",
        ),
    ]

    with self.assertRaises(ValidationError):
        WalletSecurityAuditLogService.record_many(records)

    self.assertEqual(self.record_count(), 0)

def test_record_many_rolls_back_all_records_when_later_record_is_invalid(
    self,
):
    records = [
        self.valid_record_data(event_type="security.valid_event"),
        self.valid_record_data(
            event_type="security.invalid_json",
            metadata="invalid",
        ),
    ]

    with self.assertRaises(ValidationError):
        WalletSecurityAuditLogService.record_many(records)

    self.assertEqual(self.record_count(), 0)

def test_record_many_rejects_non_dictionary_items(self):
    records = [
        self.valid_record_data(),
        "invalid-record",
    ]

    with self.assertRaises(TypeError):
        WalletSecurityAuditLogService.record_many(records)

    self.assertEqual(self.record_count(), 0)

def test_get_by_id_delegates_to_selector(self):
    audit_log_id = uuid4()
    expected = object()

    with patch(
        "core.finance.wallets.services.analytics_and_audit."
        "wallet_security_audit_log_service."
        "WalletSecurityAuditLogSelector.get_by_id",
        return_value=expected,
    ) as selector_method:
        result = WalletSecurityAuditLogService.get_by_id(audit_log_id)

    self.assertIs(result, expected)
    selector_method.assert_called_once_with(audit_log_id)

def test_get_by_id_or_raise_delegates_to_selector(self):
    audit_log_id = uuid4()
    expected = object()

    with patch(
        "core.finance.wallets.services.analytics_and_audit."
        "wallet_security_audit_log_service."
        "WalletSecurityAuditLogSelector.get_by_id_or_raise",
        return_value=expected,
    ) as selector_method:
        result = WalletSecurityAuditLogService.get_by_id_or_raise(
            audit_log_id
        )

    self.assertIs(result, expected)
    selector_method.assert_called_once_with(audit_log_id)

def test_get_all_delegates_to_selector(self):
    expected = object()

    with patch(
        "core.finance.wallets.services.analytics_and_audit."
        "wallet_security_audit_log_service."
        "WalletSecurityAuditLogSelector.all",
        return_value=expected,
    ) as selector_method:
        result = WalletSecurityAuditLogService.get_all()

    self.assertIs(result, expected)
    selector_method.assert_called_once_with()

def test_get_wallet_audit_history_delegates_with_date_range(self):
    wallet_id = uuid4()
    start = timezone.now() - timedelta(days=7)
    end = timezone.now()
    expected = object()

    with patch(
        "core.finance.wallets.services.analytics_and_audit."
        "wallet_security_audit_log_service."
        "WalletSecurityAuditLogSelector.for_wallet_security_review",
        return_value=expected,
    ) as selector_method:
        result = WalletSecurityAuditLogService.get_wallet_audit_history(
            wallet_id,
            start=start,
            end=end,
        )

    self.assertIs(result, expected)
    selector_method.assert_called_once_with(
        wallet_id,
        start=start,
        end=end,
    )

def test_get_wallet_audit_history_supports_omitted_date_range(self):
    wallet_id = uuid4()

    with patch(
        "core.finance.wallets.services.analytics_and_audit."
        "wallet_security_audit_log_service."
        "WalletSecurityAuditLogSelector.for_wallet_security_review",
    ) as selector_method:
        WalletSecurityAuditLogService.get_wallet_audit_history(wallet_id)

    selector_method.assert_called_once_with(
        wallet_id,
        start=None,
        end=None,
    )

def test_get_actor_audit_history_delegates_with_date_range(self):
    actor_id = uuid4()
    start = timezone.now() - timedelta(days=2)
    end = timezone.now()
    expected = object()

    with patch(
        "core.finance.wallets.services.analytics_and_audit."
        "wallet_security_audit_log_service."
        "WalletSecurityAuditLogSelector.for_actor_security_review",
        return_value=expected,
    ) as selector_method:
        result = WalletSecurityAuditLogService.get_actor_audit_history(
            actor_id,
            start=start,
            end=end,
        )

    self.assertIs(result, expected)
    selector_method.assert_called_once_with(
        actor_id,
        start=start,
        end=end,
    )

def test_get_actor_audit_history_supports_omitted_date_range(self):
    actor_id = uuid4()

    with patch(
        "core.finance.wallets.services.analytics_and_audit."
        "wallet_security_audit_log_service."
        "WalletSecurityAuditLogSelector.for_actor_security_review",
    ) as selector_method:
        WalletSecurityAuditLogService.get_actor_audit_history(actor_id)

    selector_method.assert_called_once_with(
        actor_id,
        start=None,
        end=None,
    )

def test_get_security_incidents_delegates_with_default_limit(self):
    expected = object()

    with patch(
        "core.finance.wallets.services.analytics_and_audit."
        "wallet_security_audit_log_service."
        "WalletSecurityAuditLogSelector.latest_security_incidents",
        return_value=expected,
    ) as selector_method:
        result = WalletSecurityAuditLogService.get_security_incidents()

    self.assertIs(result, expected)
    selector_method.assert_called_once_with(limit=100)

def test_get_security_incidents_delegates_custom_limit(self):
    expected = object()

    with patch(
        "core.finance.wallets.services.analytics_and_audit."
        "wallet_security_audit_log_service."
        "WalletSecurityAuditLogSelector.latest_security_incidents",
        return_value=expected,
    ) as selector_method:
        result = WalletSecurityAuditLogService.get_security_incidents(
            limit=25
        )

    self.assertIs(result, expected)
    selector_method.assert_called_once_with(limit=25)

def test_get_events_requiring_investigation_delegates_with_default_limit(
    self,
):
    expected = object()

    with patch(
        "core.finance.wallets.services.analytics_and_audit."
        "wallet_security_audit_log_service."
        "WalletSecurityAuditLogSelector."
        "latest_events_requiring_investigation",
        return_value=expected,
    ) as selector_method:
        result = (
            WalletSecurityAuditLogService
            .get_events_requiring_investigation()
        )

    self.assertIs(result, expected)
    selector_method.assert_called_once_with(limit=100)

def test_get_events_requiring_investigation_delegates_custom_limit(self):
    expected = object()

    with patch(
        "core.finance.wallets.services.analytics_and_audit."
        "wallet_security_audit_log_service."
        "WalletSecurityAuditLogSelector."
        "latest_events_requiring_investigation",
        return_value=expected,
    ) as selector_method:
        result = (
            WalletSecurityAuditLogService
            .get_events_requiring_investigation(limit=15)
        )

    self.assertIs(result, expected)
    selector_method.assert_called_once_with(limit=15)

def test_search_delegates_search_term_to_selector(self):
    expected = object()

    with patch(
        "core.finance.wallets.services.analytics_and_audit."
        "wallet_security_audit_log_service."
        "WalletSecurityAuditLogSelector.search",
        return_value=expected,
    ) as selector_method:
        result = WalletSecurityAuditLogService.search(
            "authentication.login"
        )

    self.assertIs(result, expected)
    selector_method.assert_called_once_with("authentication.login")

def test_filter_by_criteria_delegates_all_criteria(self):
    expected = object()
    criteria = {
        "event_category": WalletSecurityAuditLog.EventCategory.FRAUD,
        "severity": WalletSecurityAuditLog.Severity.CRITICAL,
        "outcome": WalletSecurityAuditLog.EventOutcome.BLOCKED,
        "actor_type": WalletSecurityAuditLog.ActorType.SERVICE,
        "source": "risk-engine",
    }

    with patch(
        "core.finance.wallets.services.analytics_and_audit."
        "wallet_security_audit_log_service."
        "WalletSecurityAuditLogSelector.filter_by_criteria",
        return_value=expected,
    ) as selector_method:
        result = WalletSecurityAuditLogService.filter_by_criteria(
            **criteria
        )

    self.assertIs(result, expected)
    selector_method.assert_called_once_with(**criteria)

def test_get_by_id_returns_persisted_record_through_selector(self):
    record = WalletSecurityAuditLogService.record(
        **self.valid_record_data()
    )

    result = WalletSecurityAuditLogService.get_by_id(record.pk)

    self.assertIsNotNone(result)
    self.assertEqual(result.pk, record.pk)

def test_get_by_id_returns_none_for_unknown_id(self):
    result = WalletSecurityAuditLogService.get_by_id(uuid4())

    self.assertIsNone(result)

def test_get_by_id_or_raise_raises_for_unknown_id(self):
    with self.assertRaises(WalletSecurityAuditLog.DoesNotExist):
        WalletSecurityAuditLogService.get_by_id_or_raise(uuid4())

def test_get_all_returns_persisted_audit_records(self):
    first = WalletSecurityAuditLogService.record(
        **self.valid_record_data(event_type="security.first_event")
    )
    second = WalletSecurityAuditLogService.record(
        **self.valid_record_data(event_type="security.second_event")
    )

    result = WalletSecurityAuditLogService.get_all()

    self.assertEqual(result.count(), 2)
    self.assertSetEqual(
        set(result.values_list("pk", flat=True)),
        {first.pk, second.pk},
    )

def test_get_security_incidents_returns_high_and_critical_records(self):
    high = WalletSecurityAuditLogService.record(
        severity=WalletSecurityAuditLog.Severity.HIGH,
        **self.valid_record_data(event_type="security.high_incident"),
    )
    critical = WalletSecurityAuditLogService.record(
        severity=WalletSecurityAuditLog.Severity.CRITICAL,
        **self.valid_record_data(event_type="security.critical_incident"),
    )
    WalletSecurityAuditLogService.record(
        severity=WalletSecurityAuditLog.Severity.LOW,
        **self.valid_record_data(event_type="security.low_event"),
    )

    result = WalletSecurityAuditLogService.get_security_incidents()

    self.assertSetEqual(
        set(result.values_list("pk", flat=True)),
        {high.pk, critical.pk},
    )

def test_get_events_requiring_investigation_returns_relevant_records(self):
    high_severity = WalletSecurityAuditLogService.record(
        severity=WalletSecurityAuditLog.Severity.HIGH,
        **self.valid_record_data(event_type="security.high_severity"),
    )
    failed = WalletSecurityAuditLogService.record(
        outcome=WalletSecurityAuditLog.EventOutcome.FAILURE,
        **self.valid_record_data(event_type="security.failed_event"),
    )
    denied = WalletSecurityAuditLogService.record(
        outcome=WalletSecurityAuditLog.EventOutcome.DENIED,
        **self.valid_record_data(event_type="security.denied_event"),
    )
    blocked = WalletSecurityAuditLogService.record(
        outcome=WalletSecurityAuditLog.EventOutcome.BLOCKED,
        **self.valid_record_data(event_type="security.blocked_event"),
    )
    WalletSecurityAuditLogService.record(
        severity=WalletSecurityAuditLog.Severity.LOW,
        outcome=WalletSecurityAuditLog.EventOutcome.SUCCESS,
        **self.valid_record_data(event_type="security.normal_event"),
    )

    result = WalletSecurityAuditLogService.get_events_requiring_investigation()

    self.assertSetEqual(
        set(result.values_list("pk", flat=True)),
        {
            high_severity.pk,
            failed.pk,
            denied.pk,
            blocked.pk,
        },
    )

def test_search_finds_matching_event_type(self):
    matching = WalletSecurityAuditLogService.record(
        **self.valid_record_data(
            event_type="authentication.password_reset",
        )
    )
    WalletSecurityAuditLogService.record(
        **self.valid_record_data(
            event_type="authentication.login",
        )
    )

    result = WalletSecurityAuditLogService.search("password_reset")

    self.assertIn(matching.pk, result.values_list("pk", flat=True))

def test_filter_by_criteria_returns_matching_records(self):
    matching = WalletSecurityAuditLogService.record(
        **self.valid_record_data(
            event_type="security.fraud_detected",
            event_category=WalletSecurityAuditLog.EventCategory.FRAUD,
            severity=WalletSecurityAuditLog.Severity.CRITICAL,
            outcome=WalletSecurityAuditLog.EventOutcome.DETECTED,
        )
    )
    WalletSecurityAuditLogService.record(
        **self.valid_record_data(
            event_type="security.normal_event",
            event_category=WalletSecurityAuditLog.EventCategory.OTHER,
            severity=WalletSecurityAuditLog.Severity.INFO,
            outcome=WalletSecurityAuditLog.EventOutcome.SUCCESS,
        )
    )

    result = WalletSecurityAuditLogService.filter_by_criteria(
        event_category=WalletSecurityAuditLog.EventCategory.FRAUD,
        severity=WalletSecurityAuditLog.Severity.CRITICAL,
        outcome=WalletSecurityAuditLog.EventOutcome.DETECTED,
    )

    self.assertEqual(list(result), [matching])

def test_service_exposes_no_update_or_delete_methods(self):
    self.assertFalse(hasattr(WalletSecurityAuditLogService, "update"))
    self.assertFalse(hasattr(WalletSecurityAuditLogService, "delete"))
    self.assertFalse(hasattr(WalletSecurityAuditLogService, "delete_by_id"))

def test_service_model_constant_references_expected_model(self):
    self.assertIs(
        WalletSecurityAuditLogService.MODEL,
        WalletSecurityAuditLog,
    )

def test_recordable_fields_exclude_primary_key_and_recorded_timestamp(self):
    self.assertNotIn("id", WalletSecurityAuditLogService.RECORDABLE_FIELDS)
    self.assertNotIn(
        "pk",
        WalletSecurityAuditLogService.RECORDABLE_FIELDS,
    )
    self.assertNotIn(
        "recorded_at",
        WalletSecurityAuditLogService.RECORDABLE_FIELDS,
    )