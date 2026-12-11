import uuid
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_configuration_log import (
WalletConfigurationLog,
)
from core.finance.wallets.tests.factories.wallet_configuration_log_factory import (
WalletConfigurationLogFactory,
)

pytestmark = pytest.mark.django_db

class TestWalletConfigurationLogCreation:
def test_factory_creates_valid_configuration_log(self):
log = WalletConfigurationLogFactory()

    assert isinstance(log, WalletConfigurationLog)
    assert log.pk is not None
    assert isinstance(log.pk, uuid.UUID)
    assert log.configuration_key
    assert log.configuration_category
    assert log.operation

def test_string_representation_contains_key_and_operation(self):
    log = WalletConfigurationLogFactory(
        configuration_key="wallet.daily_limit",
        operation=WalletConfigurationLog.Operation.UPDATED,
    )

    assert "wallet.daily_limit" in str(log)
    assert "Updated" in str(log)

def test_default_values_are_applied(self):
    log = WalletConfigurationLogFactory(
        change_scope=WalletConfigurationLog.ChangeScope.WALLET,
        outcome=WalletConfigurationLog.Outcome.SUCCESS,
        severity=WalletConfigurationLog.Severity.INFO,
    )

    assert log.change_scope == WalletConfigurationLog.ChangeScope.WALLET
    assert log.outcome == WalletConfigurationLog.Outcome.SUCCESS
    assert log.severity == WalletConfigurationLog.Severity.INFO

def test_nullable_relationships_are_supported(self):
    log = WalletConfigurationLogFactory(
        wallet=None,
        actor=None,
    )

    assert log.wallet is None
    assert log.actor is None

def test_json_values_are_persisted(self):
    before_value = {
        "daily_limit": 1000,
        "enabled": True,
    }
    after_value = {
        "daily_limit": 2000,
        "enabled": False,
    }
    metadata = {
        "source": "admin",
        "reason_code": "POLICY_UPDATE",
    }

    log = WalletConfigurationLogFactory(
        before_value=before_value,
        after_value=after_value,
        metadata=metadata,
        changed_fields=["daily_limit", "enabled"],
    )

    log.refresh_from_db()

    assert log.before_value == before_value
    assert log.after_value == after_value
    assert log.metadata == metadata
    assert log.changed_fields == ["daily_limit", "enabled"]

def test_empty_optional_values_are_supported(self):
    log = WalletConfigurationLogFactory(
        configuration_name="",
        description="",
        reason="",
        source="",
        correlation_id="",
        request_id="",
        user_agent="",
        before_value=None,
        after_value=None,
        changed_fields=[],
        metadata={},
    )

    assert log.configuration_name == ""
    assert log.description == ""
    assert log.reason == ""
    assert log.source == ""
    assert log.correlation_id == ""
    assert log.request_id == ""
    assert log.user_agent == ""
    assert log.before_value is None
    assert log.after_value is None
    assert log.changed_fields == []
    assert log.metadata == {}

class TestWalletConfigurationLogChoices:
@pytest.mark.parametrize(
"category",
WalletConfigurationLog.ConfigurationCategory.values,
)
def test_supported_configuration_categories(self, category):
log = WalletConfigurationLogFactory(
configuration_category=category,
)

    assert log.configuration_category == category
    log.full_clean()

@pytest.mark.parametrize(
    "operation",
    WalletConfigurationLog.Operation.values,
)
def test_supported_operations(self, operation):
    log = WalletConfigurationLogFactory(
        operation=operation,
    )

    assert log.operation == operation
    log.full_clean()

@pytest.mark.parametrize(
    "scope",
    WalletConfigurationLog.ChangeScope.values,
)
def test_supported_change_scopes(self, scope):
    log = WalletConfigurationLogFactory(
        change_scope=scope,
    )

    assert log.change_scope == scope
    log.full_clean()

@pytest.mark.parametrize(
    "outcome",
    WalletConfigurationLog.Outcome.values,
)
def test_supported_outcomes(self, outcome):
    log = WalletConfigurationLogFactory(
        outcome=outcome,
    )

    assert log.outcome == outcome
    log.full_clean()

@pytest.mark.parametrize(
    "severity",
    WalletConfigurationLog.Severity.values,
)
def test_supported_severities(self, severity):
    log = WalletConfigurationLogFactory(
        severity=severity,
    )

    assert log.severity == severity
    log.full_clean()

class TestWalletConfigurationLogValidation:
def test_configuration_key_is_required(self):
log = WalletConfigurationLogFactory.build(
configuration_key="",
)

    with pytest.raises(ValidationError) as exc_info:
        log.full_clean()

    assert "configuration_key" in exc_info.value.message_dict

def test_configuration_key_cannot_contain_only_whitespace(self):
    log = WalletConfigurationLogFactory.build(
        configuration_key="   ",
    )

    with pytest.raises(ValidationError) as exc_info:
        log.full_clean()

    assert "configuration_key" in exc_info.value.message_dict

@pytest.mark.parametrize(
    "configuration_key",
    [
        " wallet.daily_limit",
        "wallet.daily_limit ",
        " wallet.daily_limit ",
    ],
)
def test_configuration_key_rejects_leading_or_trailing_whitespace(
    self,
    configuration_key,
):
    log = WalletConfigurationLogFactory.build(
        configuration_key=configuration_key,
    )

    with pytest.raises(ValidationError) as exc_info:
        log.full_clean()

    assert "configuration_key" in exc_info.value.message_dict

@pytest.mark.parametrize(
    "field_name",
    ["before_value", "after_value", "metadata"],
)
@pytest.mark.parametrize(
    "invalid_value",
    [
        "text",
        123,
        12.5,
        True,
    ],
)
def test_json_fields_reject_non_object_and_non_array_values(
    self,
    field_name,
    invalid_value,
):
    log = WalletConfigurationLogFactory.build(
        **{field_name: invalid_value},
    )

    with pytest.raises(ValidationError) as exc_info:
        log.full_clean()

    assert field_name in exc_info.value.message_dict

@pytest.mark.parametrize(
    "field_name",
    ["before_value", "after_value", "metadata"],
)
@pytest.mark.parametrize(
    "valid_value",
    [
        None,
        {},
        [],
        {"enabled": True},
        ["enabled", "daily_limit"],
    ],
)
def test_json_fields_accept_objects_arrays_and_none(
    self,
    field_name,
    valid_value,
):
    log = WalletConfigurationLogFactory.build(
        **{field_name: valid_value},
    )

    log.full_clean()

def test_changed_fields_must_be_a_list(self):
    log = WalletConfigurationLogFactory.build(
        changed_fields={"enabled": True},
    )

    with pytest.raises(ValidationError) as exc_info:
        log.full_clean()

    assert "changed_fields" in exc_info.value.message_dict

@pytest.mark.parametrize(
    "changed_fields",
    [
        ["", "enabled"],
        ["enabled", "   "],
        ["enabled", None],
        ["enabled", 123],
        ["enabled", False],
    ],
)
def test_changed_fields_must_contain_nonempty_strings(
    self,
    changed_fields,
):
    log = WalletConfigurationLogFactory.build(
        changed_fields=changed_fields,
    )

    with pytest.raises(ValidationError) as exc_info:
        log.full_clean()

    assert "changed_fields" in exc_info.value.message_dict

@pytest.mark.parametrize(
    "changed_fields",
    [
        [],
        ["enabled"],
        ["daily_limit", "currency"],
    ],
)
def test_changed_fields_accept_valid_lists(self, changed_fields):
    log = WalletConfigurationLogFactory.build(
        changed_fields=changed_fields,
    )

    log.full_clean()

class TestWalletConfigurationLogPersistence:
def test_log_is_persisted(self):
log = WalletConfigurationLogFactory()

    assert WalletConfigurationLog.objects.filter(pk=log.pk).exists()

def test_recorded_at_is_set_on_creation(self):
    log = WalletConfigurationLogFactory()

    assert log.recorded_at is not None
    assert log.recorded_at <= timezone.now()

def test_occurred_at_defaults_to_current_time(self):
    before_creation = timezone.now()
    log = WalletConfigurationLogFactory()
    after_creation = timezone.now()

    assert before_creation <= log.occurred_at <= after_creation

def test_explicit_occurred_at_is_preserved(self):
    occurred_at = timezone.now() - timedelta(days=2)

    log = WalletConfigurationLogFactory(
        occurred_at=occurred_at,
    )

    assert log.occurred_at == occurred_at

def test_configuration_key_database_constraint_rejects_empty_value(self):
    log = WalletConfigurationLogFactory.build(
        configuration_key="",
    )

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            log.save(force_insert=True)

def test_deleting_wallet_preserves_log_and_nullifies_wallet_reference(self):
    log = WalletConfigurationLogFactory()
    wallet = log.wallet

    wallet.delete()
    log.refresh_from_db()

    assert log.wallet is None

def test_deleting_actor_preserves_log_and_nullifies_actor_reference(self):
    log = WalletConfigurationLogFactory()
    actor = log.actor

    actor.delete()
    log.refresh_from_db()

    assert log.actor is None

class TestWalletConfigurationLogMetadata:
def test_log_records_configuration_change_details(self):
log = WalletConfigurationLogFactory(
configuration_category=(
WalletConfigurationLog.ConfigurationCategory.LIMIT
),
configuration_key="wallet.daily_limit",
configuration_name="Daily transaction limit",
operation=WalletConfigurationLog.Operation.UPDATED,
before_value={"amount": 10000},
after_value={"amount": 25000},
changed_fields=["amount"],
reason="Increase approved transaction limit.",
)

    assert log.configuration_category == (
        WalletConfigurationLog.ConfigurationCategory.LIMIT
    )
    assert log.configuration_key == "wallet.daily_limit"
    assert log.configuration_name == "Daily transaction limit"
    assert log.operation == WalletConfigurationLog.Operation.UPDATED
    assert log.before_value == {"amount": 10000}
    assert log.after_value == {"amount": 25000}
    assert log.changed_fields == ["amount"]
    assert log.reason == "Increase approved transaction limit."

def test_audit_context_fields_are_stored(self):
    log = WalletConfigurationLogFactory(
        source="wallet.configuration.api",
        correlation_id="correlation-123",
        request_id="request-456",
        ip_address="203.0.113.10",
        user_agent="WalletConfigurationTest/1.0",
    )

    assert log.source == "wallet.configuration.api"
    assert log.correlation_id == "correlation-123"
    assert log.request_id == "request-456"
    assert log.ip_address == "203.0.113.10"
    assert log.user_agent == "WalletConfigurationTest/1.0"

def test_sensitive_configuration_values_are_not_required(self):
    log = WalletConfigurationLogFactory(
        before_value={"api_key_configured": True},
        after_value={"api_key_configured": False},
    )

    assert log.before_value == {"api_key_configured": True}
    assert log.after_value == {"api_key_configured": False}

class TestWalletConfigurationLogOrdering:
def test_default_ordering_uses_occurred_at_then_recorded_at_descending(
self,
):
older = WalletConfigurationLogFactory(
occurred_at=timezone.now() - timedelta(days=2),
)
newer = WalletConfigurationLogFactory(
occurred_at=timezone.now() - timedelta(days=1),
)

    logs = list(WalletConfigurationLog.objects.all())

    assert logs.index(newer) < logs.index(older)

def test_meta_configuration(self):
    assert WalletConfigurationLog._meta.db_table == (
        "wallet_configuration_logs"
    )
    assert WalletConfigurationLog._meta.ordering == (
        "-occurred_at",
        "-recorded_at",
    )

def test_expected_database_indexes_are_defined(self):
    index_names = {
        index.name
        for index in WalletConfigurationLog._meta.indexes
    }

    assert {
        "w_config_wallet_time_idx",
        "w_config_actor_time_idx",
        "w_config_category_key_idx",
        "w_config_operation_time_idx",
        "w_config_outcome_time_idx",
        "w_config_severity_time_idx",
        "w_config_scope_time_idx",
        "w_config_correlation_idx",
        "w_config_request_idx",
    }.issubset(index_names)

def test_expected_database_constraint_is_defined(self):
    constraint_names = {
        constraint.name
        for constraint in WalletConfigurationLog._meta.constraints
    }

    assert "w_config_key_nonempty" in constraint_names