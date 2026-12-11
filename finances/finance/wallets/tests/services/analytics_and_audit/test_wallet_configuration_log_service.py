from datetime import timedelta
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_configuration_log import (
WalletConfigurationLog,
)
from core.finance.wallets.services.analytics_and_audit.wallet_configuration_log_service import (
WalletConfigurationLogService,
)
from core.finance.wallets.tests.factories.wallet_configuration_log_factory import (
WalletConfigurationLogFactory,
)

class WalletConfigurationLogServiceTestCase(TestCase):
"""Tests for creating and retrieving wallet configuration audit logs."""

Code
def create_log(self, **overrides):
    data = {
        "configuration_category": (
            WalletConfigurationLog.ConfigurationCategory.GENERAL
        ),
        "configuration_key": "wallet.notifications.enabled",
        "operation": WalletConfigurationLog.Operation.UPDATED,
    }
    data.update(overrides)
    return WalletConfigurationLogService.create_log(**data)

def test_create_log_persists_all_supplied_fields(self):
    occurred_at = timezone.now() - timedelta(minutes=5)
    before_value = {"enabled": False, "channels": ["email"]}
    after_value = {"enabled": True, "channels": ["email", "sms"]}
    metadata = {"source_component": "wallet_settings"}

    log = WalletConfigurationLogService.create_log(
        configuration_category=WalletConfigurationLog.ConfigurationCategory.NOTIFICATION,
        configuration_key="wallet.notifications",
        configuration_name="Notification settings",
        operation=WalletConfigurationLog.Operation.UPDATED,
        change_scope=WalletConfigurationLog.ChangeScope.PLATFORM,
        outcome=WalletConfigurationLog.Outcome.SUCCESS,
        severity=WalletConfigurationLog.Severity.INFO,
        description="Updated notification settings.",
        before_value=before_value,
        after_value=after_value,
        changed_fields=["enabled", "channels"],
        reason="Administrative configuration update.",
        source="wallet_settings_service",
        correlation_id="correlation-001",
        request_id="request-001",
        ip_address="192.0.2.10",
        user_agent="Test client",
        metadata=metadata,
        occurred_at=occurred_at,
    )

    self.assertIsInstance(log, WalletConfigurationLog)
    self.assertIsNotNone(log.pk)
    self.assertEqual(log.configuration_category, "NOTIFICATION")
    self.assertEqual(log.configuration_key, "wallet.notifications")
    self.assertEqual(log.configuration_name, "Notification settings")
    self.assertEqual(log.operation, "UPDATED")
    self.assertEqual(log.change_scope, "PLATFORM")
    self.assertEqual(log.outcome, "SUCCESS")
    self.assertEqual(log.severity, "INFO")
    self.assertEqual(log.description, "Updated notification settings.")
    self.assertEqual(log.before_value, before_value)
    self.assertEqual(log.after_value, after_value)
    self.assertEqual(log.changed_fields, ["enabled", "channels"])
    self.assertEqual(log.reason, "Administrative configuration update.")
    self.assertEqual(log.source, "wallet_settings_service")
    self.assertEqual(log.correlation_id, "correlation-001")
    self.assertEqual(log.request_id, "request-001")
    self.assertEqual(log.ip_address, "192.0.2.10")
    self.assertEqual(log.user_agent, "Test client")
    self.assertEqual(log.metadata, metadata)
    self.assertEqual(log.occurred_at, occurred_at)
    self.assertIsNotNone(log.recorded_at)

def test_create_log_uses_default_values(self):
    before_creation = timezone.now()

    log = self.create_log()

    self.assertEqual(log.change_scope, WalletConfigurationLog.ChangeScope.WALLET)
    self.assertEqual(log.outcome, WalletConfigurationLog.Outcome.SUCCESS)
    self.assertEqual(log.severity, WalletConfigurationLog.Severity.INFO)
    self.assertIsNone(log.wallet)
    self.assertIsNone(log.actor)
    self.assertIsNone(log.before_value)
    self.assertIsNone(log.after_value)
    self.assertEqual(log.changed_fields, [])
    self.assertEqual(log.metadata, {})
    self.assertGreaterEqual(log.occurred_at, before_creation)

def test_create_log_accepts_wallet_and_actor_objects(self):
    related_log = WalletConfigurationLogFactory.create()

    log = self.create_log(
        wallet=related_log.wallet,
        actor=related_log.actor,
    )

    self.assertEqual(log.wallet_id, related_log.wallet_id)
    self.assertEqual(log.actor_id, related_log.actor_id)

def test_create_log_accepts_wallet_and_actor_ids(self):
    related_log = WalletConfigurationLogFactory.create()

    log = self.create_log(
        wallet_id=related_log.wallet_id,
        actor_id=related_log.actor_id,
    )

    self.assertEqual(log.wallet_id, related_log.wallet_id)
    self.assertEqual(log.actor_id, related_log.actor_id)

def test_create_log_rejects_wallet_and_wallet_id_together(self):
    related_log = WalletConfigurationLogFactory.create()

    with self.assertRaises(ValidationError) as context:
        self.create_log(
            wallet=related_log.wallet,
            wallet_id=related_log.wallet_id,
        )

    self.assertIn("wallet", context.exception.message_dict)

def test_create_log_rejects_actor_and_actor_id_together(self):
    related_log = WalletConfigurationLogFactory.create()

    with self.assertRaises(ValidationError) as context:
        self.create_log(
            actor=related_log.actor,
            actor_id=related_log.actor_id,
        )

    self.assertIn("actor", context.exception.message_dict)

def test_create_log_rejects_non_string_configuration_key(self):
    with self.assertRaises(ValidationError) as context:
        self.create_log(configuration_key=123)

    self.assertIn("configuration_key", context.exception.message_dict)

def test_create_log_rejects_invalid_configuration_category(self):
    with self.assertRaises(ValidationError) as context:
        self.create_log(configuration_category="INVALID")

    self.assertIn(
        "configuration_category",
        context.exception.message_dict,
    )

def test_create_log_rejects_invalid_operation(self):
    with self.assertRaises(ValidationError) as context:
        self.create_log(operation="INVALID")

    self.assertIn("operation", context.exception.message_dict)

def test_create_log_rejects_invalid_change_scope(self):
    with self.assertRaises(ValidationError) as context:
        self.create_log(change_scope="INVALID")

    self.assertIn("change_scope", context.exception.message_dict)

def test_create_log_rejects_invalid_outcome(self):
    with self.assertRaises(ValidationError) as context:
        self.create_log(outcome="INVALID")

    self.assertIn("outcome", context.exception.message_dict)

def test_create_log_rejects_invalid_severity(self):
    with self.assertRaises(ValidationError) as context:
        self.create_log(severity="INVALID")

    self.assertIn("severity", context.exception.message_dict)

def test_create_log_rejects_empty_configuration_key(self):
    with self.assertRaises(ValidationError) as context:
        self.create_log(configuration_key="")

    self.assertIn("configuration_key", context.exception.message_dict)

def test_create_log_rejects_whitespace_configuration_key(self):
    with self.assertRaises(ValidationError) as context:
        self.create_log(configuration_key="   ")

    self.assertIn("configuration_key", context.exception.message_dict)

def test_create_log_rejects_configuration_key_with_outer_whitespace(self):
    with self.assertRaises(ValidationError) as context:
        self.create_log(configuration_key=" wallet.currency ")

    self.assertIn("configuration_key", context.exception.message_dict)

def test_create_log_rejects_non_object_or_array_json_values(self):
    invalid_fields = (
        "before_value",
        "after_value",
        "metadata",
    )

    for field_name in invalid_fields:
        with self.subTest(field=field_name):
            with self.assertRaises(ValidationError) as context:
                self.create_log(**{field_name: "invalid-json-value"})

            self.assertIn(field_name, context.exception.message_dict)

def test_create_log_accepts_list_json_values(self):
    log = self.create_log(
        before_value=["old", "values"],
        after_value=["new", "values"],
        metadata=["additional", "details"],
    )

    self.assertEqual(log.before_value, ["old", "values"])
    self.assertEqual(log.after_value, ["new", "values"])
    self.assertEqual(log.metadata, ["additional", "details"])

def test_create_log_normalizes_missing_metadata_to_empty_dictionary(self):
    log = self.create_log(metadata=None)

    self.assertEqual(log.metadata, {})

def test_create_log_derives_changed_fields_from_dictionary_snapshots(self):
    log = self.create_log(
        before_value={
            "enabled": False,
            "daily_limit": 1000,
            "currency": "NGN",
            "unchanged": "same",
        },
        after_value={
            "enabled": True,
            "daily_limit": 2000,
            "currency": "NGN",
            "added": "new",
        },
    )

    self.assertEqual(
        log.changed_fields,
        ["added", "daily_limit", "enabled", "unchanged"]
        if False
        else ["added", "daily_limit", "enabled", "unchanged"],
    )

def test_create_log_derives_empty_changed_fields_for_equal_snapshots(self):
    snapshot = {"enabled": True, "daily_limit": 1000}

    log = self.create_log(
        before_value=snapshot,
        after_value=snapshot.copy(),
    )

    self.assertEqual(log.changed_fields, [])

def test_create_log_does_not_derive_fields_for_non_dictionary_snapshots(self):
    log = self.create_log(
        before_value=["old"],
        after_value=["new"],
    )

    self.assertEqual(log.changed_fields, [])

def test_create_log_normalizes_explicit_changed_fields(self):
    log = self.create_log(
        changed_fields=("enabled", "daily_limit", "enabled"),
    )

    self.assertEqual(log.changed_fields, ["enabled", "daily_limit"])

def test_create_log_preserves_explicit_empty_changed_fields(self):
    log = self.create_log(
        before_value={"enabled": False},
        after_value={"enabled": True},
        changed_fields=[],
    )

    self.assertEqual(log.changed_fields, [])

def test_create_log_rejects_changed_fields_that_are_not_a_list_or_tuple(self):
    with self.assertRaises(ValidationError) as context:
        self.create_log(changed_fields="enabled")

    self.assertIn("changed_fields", context.exception.message_dict)

def test_create_log_rejects_empty_changed_field_names(self):
    with self.assertRaises(ValidationError) as context:
        self.create_log(changed_fields=["enabled", " "])

    self.assertIn("changed_fields", context.exception.message_dict)

def test_create_log_rejects_non_string_changed_field_names(self):
    with self.assertRaises(ValidationError) as context:
        self.create_log(changed_fields=["enabled", 123])

    self.assertIn("changed_fields", context.exception.message_dict)

def test_record_change_creates_log_and_derives_changed_fields(self):
    log = WalletConfigurationLogService.record_change(
        configuration_category=WalletConfigurationLog.ConfigurationCategory.LIMIT,
        configuration_key="wallet.daily_limit",
        operation=WalletConfigurationLog.Operation.UPDATED,
        before_value={"amount": 1000, "enabled": True},
        after_value={"amount": 2000, "enabled": False},
        source="configuration_service",
    )

    self.assertEqual(log.configuration_key, "wallet.daily_limit")
    self.assertEqual(log.operation, WalletConfigurationLog.Operation.UPDATED)
    self.assertEqual(log.changed_fields, ["amount", "enabled"])
    self.assertEqual(log.source, "configuration_service")

def test_record_change_uses_explicit_changed_fields(self):
    log = WalletConfigurationLogService.record_change(
        configuration_category=WalletConfigurationLog.ConfigurationCategory.GENERAL,
        configuration_key="wallet.general",
        operation=WalletConfigurationLog.Operation.UPDATED,
        before_value={"enabled": False},
        after_value={"enabled": True},
        changed_fields=["manually_recorded_field"],
    )

    self.assertEqual(log.changed_fields, ["manually_recorded_field"])

def test_record_success_forces_success_outcome(self):
    log = WalletConfigurationLogService.record_success(
        configuration_category=WalletConfigurationLog.ConfigurationCategory.SECURITY,
        configuration_key="wallet.pin.enabled",
        operation=WalletConfigurationLog.Operation.ENABLED,
        outcome=WalletConfigurationLog.Outcome.FAILURE,
    )

    self.assertEqual(log.outcome, WalletConfigurationLog.Outcome.SUCCESS)

def test_record_failure_forces_failure_outcome_and_default_error_severity(self):
    log = WalletConfigurationLogService.record_failure(
        configuration_category=WalletConfigurationLog.ConfigurationCategory.SECURITY,
        configuration_key="wallet.pin.enabled",
        operation=WalletConfigurationLog.Operation.DISABLED,
        outcome=WalletConfigurationLog.Outcome.SUCCESS,
    )

    self.assertEqual(log.outcome, WalletConfigurationLog.Outcome.FAILURE)
    self.assertEqual(log.severity, WalletConfigurationLog.Severity.ERROR)

def test_record_failure_preserves_explicit_severity(self):
    log = WalletConfigurationLogService.record_failure(
        configuration_category=WalletConfigurationLog.ConfigurationCategory.SECURITY,
        configuration_key="wallet.pin.enabled",
        operation=WalletConfigurationLog.Operation.DISABLED,
        severity=WalletConfigurationLog.Severity.CRITICAL,
    )

    self.assertEqual(log.severity, WalletConfigurationLog.Severity.CRITICAL)

def test_record_denied_forces_denied_outcome_and_default_warning_severity(self):
    log = WalletConfigurationLogService.record_denied(
        configuration_category=WalletConfigurationLog.ConfigurationCategory.ACCESS,
        configuration_key="wallet.access.restricted",
        operation=WalletConfigurationLog.Operation.UPDATED,
        outcome=WalletConfigurationLog.Outcome.SUCCESS,
    )

    self.assertEqual(log.outcome, WalletConfigurationLog.Outcome.DENIED)
    self.assertEqual(log.severity, WalletConfigurationLog.Severity.WARNING)

def test_record_denied_preserves_explicit_severity(self):
    log = WalletConfigurationLogService.record_denied(
        configuration_category=WalletConfigurationLog.ConfigurationCategory.ACCESS,
        configuration_key="wallet.access.restricted",
        operation=WalletConfigurationLog.Operation.UPDATED,
        severity=WalletConfigurationLog.Severity.CRITICAL,
    )

    self.assertEqual(log.severity, WalletConfigurationLog.Severity.CRITICAL)

def test_record_pending_forces_pending_outcome(self):
    log = WalletConfigurationLogService.record_pending(
        configuration_category=WalletConfigurationLog.ConfigurationCategory.TRANSFER,
        configuration_key="wallet.transfer.enabled",
        operation=WalletConfigurationLog.Operation.ENABLED,
        outcome=WalletConfigurationLog.Outcome.SUCCESS,
    )

    self.assertEqual(log.outcome, WalletConfigurationLog.Outcome.PENDING)

def test_record_wallet_change_requires_wallet_or_wallet_id(self):
    with self.assertRaises(ValidationError) as context:
        WalletConfigurationLogService.record_wallet_change(
            configuration_category=WalletConfigurationLog.ConfigurationCategory.LIMIT,
            configuration_key="wallet.daily_limit",
            operation=WalletConfigurationLog.Operation.UPDATED,
        )

    self.assertIn("wallet", context.exception.message_dict)

def test_record_wallet_change_sets_wallet_scope(self):
    related_log = WalletConfigurationLogFactory.create()

    log = WalletConfigurationLogService.record_wallet_change(
        wallet=related_log.wallet,
        configuration_category=WalletConfigurationLog.ConfigurationCategory.LIMIT,
        configuration_key="wallet.daily_limit",
        operation=WalletConfigurationLog.Operation.UPDATED,
    )

    self.assertEqual(log.wallet_id, related_log.wallet_id)
    self.assertEqual(log.change_scope, WalletConfigurationLog.ChangeScope.WALLET)

def test_record_wallet_change_accepts_wallet_id(self):
    related_log = WalletConfigurationLogFactory.create()

    log = WalletConfigurationLogService.record_wallet_change(
        wallet_id=related_log.wallet_id,
        configuration_category=WalletConfigurationLog.ConfigurationCategory.LIMIT,
        configuration_key="wallet.daily_limit",
        operation=WalletConfigurationLog.Operation.UPDATED,
    )

    self.assertEqual(log.wallet_id, related_log.wallet_id)
    self.assertEqual(log.change_scope, WalletConfigurationLog.ChangeScope.WALLET)

def test_record_wallet_change_rejects_explicit_change_scope(self):
    related_log = WalletConfigurationLogFactory.create()

    with self.assertRaises(ValidationError) as context:
        WalletConfigurationLogService.record_wallet_change(
            wallet=related_log.wallet,
            configuration_category=WalletConfigurationLog.ConfigurationCategory.LIMIT,
            configuration_key="wallet.daily_limit",
            operation=WalletConfigurationLog.Operation.UPDATED,
            change_scope=WalletConfigurationLog.ChangeScope.ORGANIZATION,
        )

    self.assertIn("change_scope", context.exception.message_dict)

def test_record_global_change_defaults_to_platform_scope(self):
    log = WalletConfigurationLogService.record_global_change(
        configuration_category=WalletConfigurationLog.ConfigurationCategory.GENERAL,
        configuration_key="platform.maintenance_mode",
        operation=WalletConfigurationLog.Operation.ENABLED,
    )

    self.assertIsNone(log.wallet)
    self.assertEqual(log.change_scope, WalletConfigurationLog.ChangeScope.PLATFORM)

def test_record_global_change_accepts_other_non_wallet_scopes(self):
    for scope in (
        WalletConfigurationLog.ChangeScope.ORGANIZATION,
        WalletConfigurationLog.ChangeScope.USER,
        WalletConfigurationLog.ChangeScope.SYSTEM,
        WalletConfigurationLog.ChangeScope.OTHER,
    ):
        with self.subTest(scope=scope):
            log = WalletConfigurationLogService.record_global_change(
                configuration_category=WalletConfigurationLog.ConfigurationCategory.GENERAL,
                configuration_key=f"configuration.{scope.lower()}",
                operation=WalletConfigurationLog.Operation.UPDATED,
                change_scope=scope,
            )

            self.assertEqual(log.change_scope, scope)
            self.assertIsNone(log.wallet)

def test_record_global_change_rejects_wallet_scope(self):
    with self.assertRaises(ValidationError) as context:
        WalletConfigurationLogService.record_global_change(
            configuration_category=WalletConfigurationLog.ConfigurationCategory.GENERAL,
            configuration_key="platform.setting",
            operation=WalletConfigurationLog.Operation.UPDATED,
            change_scope=WalletConfigurationLog.ChangeScope.WALLET,
        )

    self.assertIn("change_scope", context.exception.message_dict)

def test_record_global_change_rejects_wallet_object(self):
    related_log = WalletConfigurationLogFactory.create()

    with self.assertRaises(ValidationError) as context:
        WalletConfigurationLogService.record_global_change(
            configuration_category=WalletConfigurationLog.ConfigurationCategory.GENERAL,
            configuration_key="platform.setting",
            operation=WalletConfigurationLog.Operation.UPDATED,
            wallet=related_log.wallet,
        )

    self.assertIn("wallet", context.exception.message_dict)

def test_record_global_change_rejects_wallet_id(self):
    related_log = WalletConfigurationLogFactory.create()

    with self.assertRaises(ValidationError) as context:
        WalletConfigurationLogService.record_global_change(
            configuration_category=WalletConfigurationLog.ConfigurationCategory.GENERAL,
            configuration_key="platform.setting",
            operation=WalletConfigurationLog.Operation.UPDATED,
            wallet_id=related_log.wallet_id,
        )

    self.assertIn("wallet", context.exception.message_dict)

def test_get_log_returns_existing_log(self):
    log = self.create_log()

    retrieved = WalletConfigurationLogService.get_log(log.pk)

    self.assertEqual(retrieved, log)

def test_get_log_returns_none_for_unknown_id(self):
    self.assertIsNone(WalletConfigurationLogService.get_log(uuid4()))

def test_get_logs_returns_matching_records(self):
    matching = self.create_log(configuration_key="wallet.currency")
    self.create_log(configuration_key="wallet.daily_limit")

    results = WalletConfigurationLogService.get_logs(
        configuration_key="wallet.currency",
    )

    self.assertEqual(list(results), [matching])

def test_search_logs_finds_matching_configuration_key(self):
    matching = self.create_log(
        configuration_key="wallet.withdrawal.enabled",
    )
    self.create_log(configuration_key="wallet.currency")

    results = WalletConfigurationLogService.search_logs("withdrawal")

    self.assertIn(matching, results)

def test_search_logs_returns_empty_queryset_for_no_match(self):
    self.create_log(configuration_key="wallet.currency")

    results = WalletConfigurationLogService.search_logs(
        "nonexistent-configuration-term",
    )

    self.assertEqual(results.count(), 0)

def test_get_latest_logs_returns_logs_in_latest_first_order(self):
    older = self.create_log(
        configuration_key="wallet.older",
        occurred_at=timezone.now() - timedelta(days=2),
    )
    newer = self.create_log(
        configuration_key="wallet.newer",
        occurred_at=timezone.now() - timedelta(days=1),
    )

    results = list(WalletConfigurationLogService.get_latest_logs())

    self.assertEqual(results[0], newer)
    self.assertEqual(results[1], older)

def test_get_latest_logs_applies_limit(self):
    self.create_log(configuration_key="wallet.first")
    self.create_log(configuration_key="wallet.second")
    self.create_log(configuration_key="wallet.third")

    results = WalletConfigurationLogService.get_latest_logs(limit=2)

    self.assertEqual(results.count(), 2)

def test_get_latest_logs_accepts_zero_limit(self):
    self.create_log()

    results = WalletConfigurationLogService.get_latest_logs(limit=0)

    self.assertEqual(results.count(), 0)

def test_get_wallet_logs_returns_only_logs_for_requested_wallet(self):
    related_log = WalletConfigurationLogFactory.create()
    wallet = related_log.wallet

    matching = self.create_log(
        wallet=wallet,
        configuration_key="wallet.matching",
    )
    self.create_log(configuration_key="wallet.unrelated")

    results = WalletConfigurationLogService.get_wallet_logs(wallet.pk)

    self.assertIn(matching, results)
    self.assertEqual(results.count(), 1)

def test_get_wallet_logs_applies_limit(self):
    related_log = WalletConfigurationLogFactory.create()
    wallet = related_log.wallet

    self.create_log(wallet=wallet, configuration_key="wallet.first")
    self.create_log(wallet=wallet, configuration_key="wallet.second")

    results = WalletConfigurationLogService.get_wallet_logs(
        wallet.pk,
        limit=1,
    )

    self.assertEqual(results.count(), 1)

def test_get_actor_logs_returns_only_logs_for_requested_actor(self):
    related_log = WalletConfigurationLogFactory.create()
    actor = related_log.actor

    matching = self.create_log(
        actor=actor,
        configuration_key="wallet.actor_log",
    )
    self.create_log(configuration_key="wallet.other_log")

    results = WalletConfigurationLogService.get_actor_logs(actor.pk)

    self.assertIn(matching, results)
    self.assertEqual(results.count(), 1)

def test_get_actor_logs_applies_limit(self):
    related_log = WalletConfigurationLogFactory.create()
    actor = related_log.actor

    self.create_log(actor=actor, configuration_key="wallet.first")
    self.create_log(actor=actor, configuration_key="wallet.second")

    results = WalletConfigurationLogService.get_actor_logs(
        actor.pk,
        limit=1,
    )

    self.assertEqual(results.count(), 1)

def test_get_configuration_history_filters_by_category_and_key(self):
    matching = self.create_log(
        configuration_category=WalletConfigurationLog.ConfigurationCategory.LIMIT,
        configuration_key="wallet.daily_limit",
    )
    self.create_log(
        configuration_category=WalletConfigurationLog.ConfigurationCategory.FUNDING,
        configuration_key="wallet.daily_limit",
    )
    self.create_log(
        configuration_category=WalletConfigurationLog.ConfigurationCategory.LIMIT,
        configuration_key="wallet.monthly_limit",
    )

    results = WalletConfigurationLogService.get_configuration_history(
        configuration_category=WalletConfigurationLog.ConfigurationCategory.LIMIT,
        configuration_key="wallet.daily_limit",
    )

    self.assertEqual(list(results), [matching])

def test_get_configuration_history_applies_limit(self):
    for index in range(3):
        self.create_log(
            configuration_category=WalletConfigurationLog.ConfigurationCategory.LIMIT,
            configuration_key="wallet.daily_limit",
            occurred_at=timezone.now() + timedelta(minutes=index),
        )

    results = WalletConfigurationLogService.get_configuration_history(
        configuration_category=WalletConfigurationLog.ConfigurationCategory.LIMIT,
        configuration_key="wallet.daily_limit",
        limit=2,
    )

    self.assertEqual(results.count(), 2)

def test_get_configuration_history_accepts_zero_limit(self):
    self.create_log(
        configuration_category=WalletConfigurationLog.ConfigurationCategory.LIMIT,
        configuration_key="wallet.daily_limit",
    )

    results = WalletConfigurationLogService.get_configuration_history(
        configuration_category=WalletConfigurationLog.ConfigurationCategory.LIMIT,
        configuration_key="wallet.daily_limit",
        limit=0,
    )

    self.assertEqual(results.count(), 0)

def test_get_logs_requiring_attention_returns_failure_denied_error_and_critical_logs(self):
    failure = self.create_log(
        configuration_key="wallet.failure",
        outcome=WalletConfigurationLog.Outcome.FAILURE,
    )
    denied = self.create_log(
        configuration_key="wallet.denied",
        outcome=WalletConfigurationLog.Outcome.DENIED,
    )
    error = self.create_log(
        configuration_key="wallet.error",
        severity=WalletConfigurationLog.Severity.ERROR,
    )
    critical = self.create_log(
        configuration_key="wallet.critical",
        severity=WalletConfigurationLog.Severity.CRITICAL,
    )
    self.create_log(
        configuration_key="wallet.normal",
        outcome=WalletConfigurationLog.Outcome.SUCCESS,
        severity=WalletConfigurationLog.Severity.INFO,
    )

    results = WalletConfigurationLogService.get_logs_requiring_attention()

    self.assertEqual(
        set(results),
        {failure, denied, error, critical},
    )

def test_count_logs_returns_total_matching_records(self):
    self.create_log(configuration_key="wallet.currency")
    self.create_log(configuration_key="wallet.currency")
    self.create_log(configuration_key="wallet.limit")

    self.assertEqual(
        WalletConfigurationLogService.count_logs(
            configuration_key="wallet.currency",
        ),
        2,
    )

def test_count_wallet_logs_returns_wallet_record_count(self):
    related_log = WalletConfigurationLogFactory.create()
    wallet = related_log.wallet

    self.create_log(wallet=wallet, configuration_key="wallet.first")
    self.create_log(wallet=wallet, configuration_key="wallet.second")
    self.create_log(configuration_key="wallet.unrelated")

    self.assertEqual(
        WalletConfigurationLogService.count_wallet_logs(wallet.pk),
        2,
    )

def test_count_actor_logs_returns_actor_record_count(self):
    related_log = WalletConfigurationLogFactory.create()
    actor = related_log.actor

    self.create_log(actor=actor, configuration_key="wallet.first")
    self.create_log(actor=actor, configuration_key="wallet.second")
    self.create_log(configuration_key="wallet.unrelated")

    self.assertEqual(
        WalletConfigurationLogService.count_actor_logs(actor.pk),
        2,
    )

def test_has_correlation_id_returns_true_for_existing_id(self):
    self.create_log(correlation_id="correlation-existing")

    self.assertTrue(
        WalletConfigurationLogService.has_correlation_id(
            "correlation-existing",
        )
    )

def test_has_correlation_id_returns_false_for_unknown_id(self):
    self.assertFalse(
        WalletConfigurationLogService.has_correlation_id(
            "correlation-missing",
        )
    )

def test_has_request_id_returns_true_for_existing_id(self):
    self.create_log(request_id="request-existing")

    self.assertTrue(
        WalletConfigurationLogService.has_request_id("request-existing")
    )

def test_has_request_id_returns_false_for_unknown_id(self):
    self.assertFalse(
        WalletConfigurationLogService.has_request_id("request-missing")
    )

def test_service_does_not_expose_update_or_delete_methods(self):
    self.assertFalse(hasattr(WalletConfigurationLogService, "update_log"))
    self.assertFalse(hasattr(WalletConfigurationLogService, "delete_log"))

def test_created_log_is_retrievable_from_database(self):
    log = self.create_log()

    self.assertTrue(
        WalletConfigurationLog.objects.filter(pk=log.pk).exists()
    )

def test_failed_creation_does_not_persist_a_record(self):
    initial_count = WalletConfigurationLog.objects.count()

    with self.assertRaises(ValidationError):
        self.create_log(configuration_key=" ")

    self.assertEqual(
        WalletConfigurationLog.objects.count(),
        initial_count,
    )

def test_string_representation_is_preserved_for_created_log(self):
    log = self.create_log(
        configuration_key="wallet.currency",
        operation=WalletConfigurationLog.Operation.UPDATED,
    )

    self.assertIn("wallet.currency", str(log))
    self.assertIn("Updated", str(log))
    self.assertIn(log.occurred_at.strftime("%Y-%m-%d %H:%M:%S"), str(log))