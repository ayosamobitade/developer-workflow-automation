import uuid
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_security_audit_log import (
WalletSecurityAuditLog,
)
from core.finance.wallets.tests.factories.wallet_security_audit_log_factory import (
WalletSecurityAuditLogFactory,
)

class WalletSecurityAuditLogModelTests(TestCase):
"""Tests for wallet security audit record behavior and constraints."""

def test_factory_creates_valid_record(self):
    audit_log = WalletSecurityAuditLogFactory()

    self.assertIsInstance(audit_log, WalletSecurityAuditLog)
    self.assertIsNotNone(audit_log.pk)
    self.assertTrue(audit_log.event_type)
    self.assertEqual(
        audit_log.actor_type,
        WalletSecurityAuditLog.ActorType.SERVICE,
    )
    self.assertEqual(
        audit_log.outcome,
        WalletSecurityAuditLog.EventOutcome.SUCCESS,
    )

def test_primary_key_is_a_uuid(self):
    audit_log = WalletSecurityAuditLogFactory()

    self.assertIsInstance(audit_log.pk, uuid.UUID)

def test_model_metadata(self):
    audit_log = WalletSecurityAuditLogFactory()

    self.assertEqual(audit_log._meta.app_label, "wallets")
    self.assertEqual(
        audit_log._meta.db_table,
        "wallet_security_audit_logs",
    )
    self.assertEqual(
        audit_log._meta.verbose_name,
        "Wallet security audit log",
    )
    self.assertEqual(
        audit_log._meta.verbose_name_plural,
        "Wallet security audit logs",
    )

def test_default_values(self):
    audit_log = WalletSecurityAuditLogFactory()

    self.assertEqual(
        audit_log.actor_type,
        WalletSecurityAuditLog.ActorType.SERVICE,
    )
    self.assertEqual(
        audit_log.outcome,
        WalletSecurityAuditLog.EventOutcome.SUCCESS,
    )
    self.assertEqual(
        audit_log.severity,
        WalletSecurityAuditLog.Severity.INFO,
    )
    self.assertEqual(audit_log.metadata, {})

def test_optional_relationships_can_be_null(self):
    audit_log = WalletSecurityAuditLogFactory(
        wallet=None,
        actor=None,
    )

    self.assertIsNone(audit_log.wallet)
    self.assertIsNone(audit_log.actor)

def test_optional_security_references_can_be_null(self):
    audit_log = WalletSecurityAuditLogFactory(
        security_event_id=None,
        device_id=None,
    )

    self.assertIsNone(audit_log.security_event_id)
    self.assertIsNone(audit_log.device_id)

def test_all_event_categories_are_available(self):
    expected = {
        "AUTHENTICATION",
        "AUTHORIZATION",
        "CREDENTIAL",
        "ACCESS_CONTROL",
        "DEVICE",
        "SESSION",
        "IP_SECURITY",
        "FRAUD",
        "ANOMALY",
        "SECURITY_POLICY",
        "ACCOUNT_PROTECTION",
        "ADMINISTRATION",
        "OTHER",
    }

    actual = {
        value
        for value, _label in WalletSecurityAuditLog.EventCategory.choices
    }

    self.assertEqual(actual, expected)

def test_all_event_outcomes_are_available(self):
    expected = {
        "SUCCESS",
        "FAILURE",
        "DENIED",
        "BLOCKED",
        "DETECTED",
        "PENDING",
        "UNKNOWN",
    }

    actual = {
        value
        for value, _label in WalletSecurityAuditLog.EventOutcome.choices
    }

    self.assertEqual(actual, expected)

def test_all_severity_levels_are_available(self):
    expected = {
        "INFO",
        "LOW",
        "MEDIUM",
        "HIGH",
        "CRITICAL",
    }

    actual = {
        value
        for value, _label in WalletSecurityAuditLog.Severity.choices
    }

    self.assertEqual(actual, expected)

def test_all_actor_types_are_available(self):
    expected = {
        "USER",
        "SERVICE",
        "SYSTEM",
        "API_CLIENT",
        "ADMIN",
        "ANONYMOUS",
    }

    actual = {
        value
        for value, _label in WalletSecurityAuditLog.ActorType.choices
    }

    self.assertEqual(actual, expected)

def test_clean_accepts_valid_service_actor_without_user(self):
    audit_log = WalletSecurityAuditLogFactory(
        actor=None,
        actor_type=WalletSecurityAuditLog.ActorType.SERVICE,
        actor_reference="service:authentication",
    )

    audit_log.full_clean()

def test_clean_accepts_user_actor_with_actor_reference(self):
    audit_log = WalletSecurityAuditLogFactory(
        actor=None,
        actor_type=WalletSecurityAuditLog.ActorType.USER,
        actor_reference="external-user-123",
    )

    audit_log.full_clean()

def test_clean_accepts_admin_actor_with_actor_reference(self):
    audit_log = WalletSecurityAuditLogFactory(
        actor=None,
        actor_type=WalletSecurityAuditLog.ActorType.ADMIN,
        actor_reference="admin-123",
    )

    audit_log.full_clean()

def test_clean_rejects_missing_event_type(self):
    audit_log = WalletSecurityAuditLogFactory(event_type="")

    with self.assertRaises(ValidationError) as context:
        audit_log.full_clean()

    self.assertIn("event_type", context.exception.message_dict)

def test_clean_rejects_whitespace_only_event_type(self):
    audit_log = WalletSecurityAuditLogFactory(event_type="   ")

    with self.assertRaises(ValidationError) as context:
        audit_log.full_clean()

    self.assertEqual(
        context.exception.message_dict["event_type"],
        ["A security event type is required."],
    )

def test_clean_rejects_event_type_with_leading_whitespace(self):
    audit_log = WalletSecurityAuditLogFactory(
        event_type=" authentication.login"
    )

    with self.assertRaises(ValidationError) as context:
        audit_log.full_clean()

    self.assertEqual(
        context.exception.message_dict["event_type"],
        [
            "Security event type cannot contain leading or trailing "
            "whitespace."
        ],
    )

def test_clean_rejects_event_type_with_trailing_whitespace(self):
    audit_log = WalletSecurityAuditLogFactory(
        event_type="authentication.login "
    )

    with self.assertRaises(ValidationError) as context:
        audit_log.full_clean()

    self.assertIn("event_type", context.exception.message_dict)

def test_clean_accepts_json_objects_and_arrays(self):
    audit_log = WalletSecurityAuditLogFactory(
        before_state={"status": "inactive"},
        after_state={"status": "active"},
        metadata={
            "authentication_method": "password",
            "risk_indicators": ["new_device", "new_location"],
        },
    )

    audit_log.full_clean()

def test_clean_accepts_null_json_states(self):
    audit_log = WalletSecurityAuditLogFactory(
        before_state=None,
        after_state=None,
    )

    audit_log.full_clean()

def test_clean_rejects_scalar_before_state(self):
    audit_log = WalletSecurityAuditLogFactory(before_state="invalid")

    with self.assertRaises(ValidationError) as context:
        audit_log.full_clean()

    self.assertIn("before_state", context.exception.message_dict)

def test_clean_rejects_scalar_after_state(self):
    audit_log = WalletSecurityAuditLogFactory(after_state=123)

    with self.assertRaises(ValidationError) as context:
        audit_log.full_clean()

    self.assertIn("after_state", context.exception.message_dict)

def test_clean_rejects_scalar_metadata(self):
    audit_log = WalletSecurityAuditLogFactory(metadata="invalid")

    with self.assertRaises(ValidationError) as context:
        audit_log.full_clean()

    self.assertIn("metadata", context.exception.message_dict)

def test_clean_rejects_anonymous_actor_with_authenticated_user(self):
    audit_log = WalletSecurityAuditLogFactory(
        actor_type=WalletSecurityAuditLog.ActorType.ANONYMOUS,
        actor_reference="anonymous",
    )

    # A non-null actor_id is sufficient to exercise this validation rule.
    audit_log.actor_id = uuid.uuid4()

    with self.assertRaises(ValidationError) as context:
        audit_log.clean()

    self.assertIn("actor", context.exception.message_dict)

def test_clean_rejects_user_actor_without_user_or_reference(self):
    audit_log = WalletSecurityAuditLogFactory(
        actor=None,
        actor_type=WalletSecurityAuditLog.ActorType.USER,
        actor_reference="",
    )

    with self.assertRaises(ValidationError) as context:
        audit_log.clean()

    self.assertEqual(
        context.exception.message_dict["actor"],
        [
            "Provide an actor user or actor reference for this actor type."
        ],
    )

def test_clean_rejects_admin_actor_without_user_or_reference(self):
    audit_log = WalletSecurityAuditLogFactory(
        actor=None,
        actor_type=WalletSecurityAuditLog.ActorType.ADMIN,
        actor_reference="",
    )

    with self.assertRaises(ValidationError) as context:
        audit_log.clean()

    self.assertIn("actor", context.exception.message_dict)

def test_clean_does_not_require_actor_for_service_actor(self):
    audit_log = WalletSecurityAuditLogFactory(
        actor=None,
        actor_type=WalletSecurityAuditLog.ActorType.SERVICE,
        actor_reference="",
    )

    audit_log.clean()

def test_save_persists_record(self):
    audit_log = WalletSecurityAuditLogFactory()

    audit_log.refresh_from_db()

    self.assertEqual(
        WalletSecurityAuditLog.objects.get(pk=audit_log.pk),
        audit_log,
    )

def test_recorded_at_is_set_when_record_is_created(self):
    audit_log = WalletSecurityAuditLogFactory()

    self.assertIsNotNone(audit_log.recorded_at)

def test_occurred_at_defaults_to_current_time(self):
    before_creation = timezone.now()
    audit_log = WalletSecurityAuditLogFactory()
    after_creation = timezone.now()

    self.assertGreaterEqual(audit_log.occurred_at, before_creation)
    self.assertLessEqual(audit_log.occurred_at, after_creation)

def test_ordering_uses_occurred_at_then_recorded_at_descending(self):
    older = WalletSecurityAuditLogFactory(
        occurred_at=timezone.now() - timedelta(minutes=10)
    )
    newer = WalletSecurityAuditLogFactory(
        occurred_at=timezone.now()
    )

    records = list(WalletSecurityAuditLog.objects.all())

    self.assertEqual(records[0].pk, newer.pk)
    self.assertEqual(records[1].pk, older.pk)

def test_is_successful_returns_true_for_success(self):
    audit_log = WalletSecurityAuditLogFactory(
        outcome=WalletSecurityAuditLog.EventOutcome.SUCCESS
    )

    self.assertTrue(audit_log.is_successful)
    self.assertFalse(audit_log.is_failed)

def test_is_failed_returns_true_for_failure(self):
    audit_log = WalletSecurityAuditLogFactory(
        outcome=WalletSecurityAuditLog.EventOutcome.FAILURE
    )

    self.assertTrue(audit_log.is_failed)
    self.assertFalse(audit_log.is_successful)

def test_is_security_incident_for_high_severity(self):
    audit_log = WalletSecurityAuditLogFactory(
        severity=WalletSecurityAuditLog.Severity.HIGH
    )

    self.assertTrue(audit_log.is_security_incident)

def test_is_security_incident_for_critical_severity(self):
    audit_log = WalletSecurityAuditLogFactory(
        severity=WalletSecurityAuditLog.Severity.CRITICAL
    )

    self.assertTrue(audit_log.is_security_incident)

def test_medium_severity_is_not_security_incident(self):
    audit_log = WalletSecurityAuditLogFactory(
        severity=WalletSecurityAuditLog.Severity.MEDIUM
    )

    self.assertFalse(audit_log.is_security_incident)

def test_info_severity_is_not_security_incident(self):
    audit_log = WalletSecurityAuditLogFactory(
        severity=WalletSecurityAuditLog.Severity.INFO
    )

    self.assertFalse(audit_log.is_security_incident)

def test_high_severity_requires_investigation(self):
    audit_log = WalletSecurityAuditLogFactory(
        severity=WalletSecurityAuditLog.Severity.HIGH,
        outcome=WalletSecurityAuditLog.EventOutcome.SUCCESS,
    )

    self.assertTrue(audit_log.requires_investigation)

def test_critical_severity_requires_investigation(self):
    audit_log = WalletSecurityAuditLogFactory(
        severity=WalletSecurityAuditLog.Severity.CRITICAL,
        outcome=WalletSecurityAuditLog.EventOutcome.SUCCESS,
    )

    self.assertTrue(audit_log.requires_investigation)

def test_failure_outcome_requires_investigation(self):
    audit_log = WalletSecurityAuditLogFactory(
        severity=WalletSecurityAuditLog.Severity.INFO,
        outcome=WalletSecurityAuditLog.EventOutcome.FAILURE,
    )

    self.assertTrue(audit_log.requires_investigation)

def test_denied_outcome_requires_investigation(self):
    audit_log = WalletSecurityAuditLogFactory(
        severity=WalletSecurityAuditLog.Severity.INFO,
        outcome=WalletSecurityAuditLog.EventOutcome.DENIED,
    )

    self.assertTrue(audit_log.requires_investigation)

def test_blocked_outcome_requires_investigation(self):
    audit_log = WalletSecurityAuditLogFactory(
        severity=WalletSecurityAuditLog.Severity.INFO,
        outcome=WalletSecurityAuditLog.EventOutcome.BLOCKED,
    )

    self.assertTrue(audit_log.requires_investigation)

def test_successful_low_severity_event_does_not_require_investigation(self):
    audit_log = WalletSecurityAuditLogFactory(
        severity=WalletSecurityAuditLog.Severity.LOW,
        outcome=WalletSecurityAuditLog.EventOutcome.SUCCESS,
    )

    self.assertFalse(audit_log.requires_investigation)

def test_actor_reference_value_prefers_actor_id(self):
    audit_log = WalletSecurityAuditLogFactory(
        actor=None,
        actor_type=WalletSecurityAuditLog.ActorType.SERVICE,
        actor_reference="service:authentication",
    )
    expected_actor_id = uuid.uuid4()
    audit_log.actor_id = expected_actor_id

    self.assertEqual(
        audit_log.actor_reference_value,
        str(expected_actor_id),
    )

def test_actor_reference_value_uses_actor_reference_when_no_actor(self):
    audit_log = WalletSecurityAuditLogFactory(
        actor=None,
        actor_type=WalletSecurityAuditLog.ActorType.SERVICE,
        actor_reference="service:authentication",
    )

    self.assertEqual(
        audit_log.actor_reference_value,
        "service:authentication",
    )

def test_actor_reference_value_falls_back_to_actor_type(self):
    audit_log = WalletSecurityAuditLogFactory(
        actor=None,
        actor_type=WalletSecurityAuditLog.ActorType.ANONYMOUS,
        actor_reference="",
    )

    self.assertEqual(
        audit_log.actor_reference_value,
        WalletSecurityAuditLog.ActorType.ANONYMOUS,
    )

def test_string_representation_contains_event_severity_and_outcome(self):
    audit_log = WalletSecurityAuditLogFactory(
        event_type="authentication.login",
        severity=WalletSecurityAuditLog.Severity.HIGH,
        outcome=WalletSecurityAuditLog.EventOutcome.FAILURE,
    )

    result = str(audit_log)

    self.assertIn("authentication.login", result)
    self.assertIn("High", result)
    self.assertIn("Failed", result)
    self.assertIn(audit_log.occurred_at.strftime("%Y-%m-%d %H:%M:%S"), result)

def test_database_constraint_rejects_empty_event_type(self):
    audit_log = WalletSecurityAuditLogFactory.build(event_type="")

    with self.assertRaises(IntegrityError):
        with transaction.atomic():
            audit_log.save(force_insert=True)

def test_database_constraint_allows_nonempty_event_type(self):
    audit_log = WalletSecurityAuditLogFactory.build(
        event_type="authentication.login"
    )

    audit_log.save(force_insert=True)

    self.assertTrue(
        WalletSecurityAuditLog.objects.filter(pk=audit_log.pk).exists()
    )

def test_model_indexes_are_declared(self):
    index_names = {
        index.name for index in WalletSecurityAuditLog._meta.indexes
    }

    expected = {
        "w_sec_audit_wallet_time_idx",
        "w_sec_audit_actor_time_idx",
        "w_sec_audit_event_time_idx",
        "w_sec_audit_outcome_time_idx",
        "w_sec_audit_severity_time_idx",
        "w_sec_audit_target_idx",
        "w_sec_audit_correlation_idx",
        "w_sec_audit_request_idx",
        "w_sec_audit_event_ref_idx",
        "w_sec_audit_device_time_idx",
    }

    self.assertEqual(index_names, expected)

def test_model_check_constraint_is_declared(self):
    constraint_names = {
        constraint.name
        for constraint in WalletSecurityAuditLog._meta.constraints
    }

    self.assertIn(
        "w_sec_audit_event_type_nonempty",
        constraint_names,
    )