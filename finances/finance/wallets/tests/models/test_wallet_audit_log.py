from future import annotations

import uuid
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_audit_log import (
WalletAuditLog,
)
from core.finance.wallets.tests.factories.wallet_audit_log_factory import (
WalletAuditLogFactory,
)

pytestmark = pytest.mark.django_db

class TestWalletAuditLogFactory:
def test_factory_creates_valid_wallet_audit_log(self):
audit_log = WalletAuditLogFactory()

Code
    assert isinstance(audit_log, WalletAuditLog)
    assert audit_log.pk is not None
    assert audit_log.event_type == "wallet.updated"
    assert audit_log.event_category == WalletAuditLog.EventCategory.WALLET
    assert audit_log.outcome == WalletAuditLog.EventOutcome.SUCCESS
    assert audit_log.severity == WalletAuditLog.Severity.INFO
    assert audit_log.wallet is None
    assert audit_log.actor is None

def test_factory_generates_unique_identifiers(self):
    first = WalletAuditLogFactory()
    second = WalletAuditLogFactory()

    assert first.pk != second.pk
    assert first.target_identifier != second.target_identifier
    assert first.correlation_id != second.correlation_id
    assert first.request_id != second.request_id

class TestWalletAuditLogCreation:
def test_creates_record_with_required_fields(self):
audit_log = WalletAuditLogFactory.create(
event_category=WalletAuditLog.EventCategory.TRANSACTION,
event_type="transaction.completed",
description="A wallet transaction was completed.",
)

Code
    assert WalletAuditLog.objects.filter(pk=audit_log.pk).exists()
    assert audit_log.event_category == WalletAuditLog.EventCategory.TRANSACTION
    assert audit_log.event_type == "transaction.completed"
    assert audit_log.description == "A wallet transaction was completed."

def test_generates_uuid_primary_key(self):
    audit_log = WalletAuditLogFactory.create()

    assert isinstance(audit_log.pk, uuid.UUID)

def test_optional_relationships_can_be_null(self):
    audit_log = WalletAuditLogFactory.create(
        wallet=None,
        actor=None,
    )

    assert audit_log.wallet is None
    assert audit_log.actor is None

def test_default_values_are_applied(self):
    audit_log = WalletAuditLogFactory.create(
        outcome=None,
        severity=None,
        metadata=None,
    )

    audit_log.outcome = WalletAuditLog._meta.get_field("outcome").get_default()
    audit_log.severity = WalletAuditLog._meta.get_field("severity").get_default()

    assert audit_log.outcome == WalletAuditLog.EventOutcome.SUCCESS
    assert audit_log.severity == WalletAuditLog.Severity.INFO

def test_recorded_at_is_set_when_record_is_created(self):
    audit_log = WalletAuditLogFactory.create()

    assert audit_log.recorded_at is not None
    assert audit_log.occurred_at is not None

def test_metadata_defaults_to_empty_dictionary(self):
    audit_log = WalletAuditLog.objects.create(
        event_category=WalletAuditLog.EventCategory.WALLET,
        event_type="wallet.created",
    )

    assert audit_log.metadata == {}

def test_json_fields_persist_structured_data(self):
    before_state = {
        "status": "PENDING",
        "balance": "100.00",
    }
    after_state = {
        "status": "ACTIVE",
        "balance": "100.00",
    }
    metadata = {
        "operation": "activation",
        "initiated_by": "system",
        "attempt": 1,
    }

    audit_log = WalletAuditLogFactory.create(
        before_state=before_state,
        after_state=after_state,
        metadata=metadata,
    )
    audit_log.refresh_from_db()

    assert audit_log.before_state == before_state
    assert audit_log.after_state == after_state
    assert audit_log.metadata == metadata

def test_json_fields_allow_null_values_where_configured(self):
    audit_log = WalletAuditLogFactory.create(
        before_state=None,
        after_state=None,
    )

    assert audit_log.before_state is None
    assert audit_log.after_state is None

class TestWalletAuditLogValidation:
def test_valid_event_type_passes_model_validation(self):
audit_log = WalletAuditLogFactory.build(
event_type="wallet.balance_adjusted",
)

Code
    audit_log.full_clean()

@pytest.mark.parametrize(
    "event_type",
    [
        "",
        " ",
        "\t",
        "\n",
    ],
)
def test_empty_or_whitespace_event_type_fails_validation(self, event_type):
    audit_log = WalletAuditLogFactory.build(
        event_type=event_type,
    )

    with pytest.raises(ValidationError) as exc_info:
        audit_log.full_clean()

    assert "event_type" in exc_info.value.message_dict

@pytest.mark.parametrize(
    "event_type",
    [
        " wallet.updated",
        "wallet.updated ",
        " wallet.updated ",
    ],
)
def test_event_type_with_surrounding_whitespace_fails_validation(
    self,
    event_type,
):
    audit_log = WalletAuditLogFactory.build(
        event_type=event_type,
    )

    with pytest.raises(ValidationError) as exc_info:
        audit_log.full_clean()

    assert "event_type" in exc_info.value.message_dict

@pytest.mark.parametrize(
    "field_name",
    [
        "before_state",
        "after_state",
        "metadata",
    ],
)
def test_json_fields_reject_non_json_values(self, field_name):
    audit_log = WalletAuditLogFactory.build()
    setattr(audit_log, field_name, object())

    with pytest.raises(ValidationError):
        audit_log.full_clean()

def test_json_fields_accept_dictionary_values(self):
    audit_log = WalletAuditLogFactory.build(
        before_state={"status": "PENDING"},
        after_state={"status": "ACTIVE"},
        metadata={"source": "test"},
    )

    audit_log.full_clean()

def test_json_fields_accept_list_values(self):
    audit_log = WalletAuditLogFactory.build(
        before_state=["PENDING", "ACTIVE"],
        after_state=["ACTIVE"],
        metadata=["audit", "wallet"],
    )

    audit_log.full_clean()

@pytest.mark.parametrize(
    ("field_name", "invalid_value"),
    [
        ("event_category", "INVALID"),
        ("outcome", "INVALID"),
        ("severity", "INVALID"),
    ],
)
def test_choice_fields_reject_unsupported_values(
    self,
    field_name,
    invalid_value,
):
    audit_log = WalletAuditLogFactory.build()
    setattr(audit_log, field_name, invalid_value)

    with pytest.raises(ValidationError) as exc_info:
        audit_log.full_clean()

    assert field_name in exc_info.value.message_dict

def test_event_type_database_constraint_rejects_empty_string(self):
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            WalletAuditLog.objects.create(
                event_category=WalletAuditLog.EventCategory.WALLET,
                event_type="",
            )

class TestWalletAuditLogChoices:
@pytest.mark.parametrize(
"category",
WalletAuditLog.EventCategory.values,
)
def test_all_event_categories_are_supported(self, category):
audit_log = WalletAuditLogFactory.create(
event_category=category,
)

Code
    assert audit_log.event_category == category

@pytest.mark.parametrize(
    "outcome",
    WalletAuditLog.EventOutcome.values,
)
def test_all_event_outcomes_are_supported(self, outcome):
    audit_log = WalletAuditLogFactory.create(
        outcome=outcome,
    )

    assert audit_log.outcome == outcome

@pytest.mark.parametrize(
    "severity",
    WalletAuditLog.Severity.values,
)
def test_all_severity_levels_are_supported(self, severity):
    audit_log = WalletAuditLogFactory.create(
        severity=severity,
    )

    assert audit_log.severity == severity

def test_choice_display_methods_return_labels(self):
    audit_log = WalletAuditLogFactory.create(
        event_category=WalletAuditLog.EventCategory.SECURITY,
        outcome=WalletAuditLog.EventOutcome.DENIED,
        severity=WalletAuditLog.Severity.WARNING,
    )

    assert audit_log.get_event_category_display() == "Security"
    assert audit_log.get_outcome_display() == "Denied"
    assert audit_log.get_severity_display() == "Warning"

class TestWalletAuditLogOrdering:
def test_records_are_ordered_by_occurred_at_descending(self):
now = timezone.now()

Code
    older = WalletAuditLogFactory.create(
        occurred_at=now - timedelta(minutes=10),
    )
    newer = WalletAuditLogFactory.create(
        occurred_at=now,
    )

    records = list(WalletAuditLog.objects.all())

    assert records.index(newer) < records.index(older)

def test_recorded_at_breaks_occurred_at_ties(self):
    occurred_at = timezone.now()

    first = WalletAuditLogFactory.create(
        occurred_at=occurred_at,
    )
    second = WalletAuditLogFactory.create(
        occurred_at=occurred_at,
    )

    first.recorded_at = timezone.now() - timedelta(minutes=1)
    first.save(update_fields=["recorded_at"])

    records = list(
        WalletAuditLog.objects.filter(
            occurred_at=occurred_at,
        )
    )

    assert records[0].pk == second.pk
    assert records[1].pk == first.pk

class TestWalletAuditLogStringRepresentation:
def test_string_representation_contains_event_type_and_outcome(self):
audit_log = WalletAuditLogFactory.create(
event_type="wallet.suspended",
outcome=WalletAuditLog.EventOutcome.SUCCESS,
)

Code
    result = str(audit_log)

    assert "wallet.suspended" in result
    assert "Success" in result
    assert audit_log.occurred_at.strftime("%Y-%m-%d %H:%M:%S") in result

def test_string_representation_uses_outcome_display_label(self):
    audit_log = WalletAuditLogFactory.create(
        event_type="wallet.access_denied",
        outcome=WalletAuditLog.EventOutcome.DENIED,
    )

    assert "(Denied)" in str(audit_log)

class TestWalletAuditLogModelMetadata:
def test_model_uses_expected_database_table(self):
assert WalletAuditLog._meta.db_table == "wallet_audit_logs"

Code
def test_model_uses_expected_app_label(self):
    assert WalletAuditLog._meta.app_label == "wallets"

def test_model_has_expected_verbose_names(self):
    assert WalletAuditLog._meta.verbose_name == "Wallet audit log"
    assert WalletAuditLog._meta.verbose_name_plural == "Wallet audit logs"

def test_model_has_expected_ordering(self):
    assert WalletAuditLog._meta.ordering == (
        "-occurred_at",
        "-recorded_at",
    )

def test_model_declares_expected_indexes(self):
    index_names = {
        index.name
        for index in WalletAuditLog._meta.indexes
    }

    assert index_names == {
        "w_audit_wallet_time_idx",
        "w_audit_actor_time_idx",
        "w_audit_event_time_idx",
        "w_audit_outcome_time_idx",
        "w_audit_severity_time_idx",
        "w_audit_target_idx",
        "w_audit_correlation_idx",
        "w_audit_request_idx",
    }

def test_model_declares_event_type_constraint(self):
    constraint_names = {
        constraint.name
        for constraint in WalletAuditLog._meta.constraints
    }

    assert "w_audit_event_type_nonempty" in constraint_names

def test_database_supports_declared_check_constraint(self):
    assert connection.features.supports_table_check_constraints