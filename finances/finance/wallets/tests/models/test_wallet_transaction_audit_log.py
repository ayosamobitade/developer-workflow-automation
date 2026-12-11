import uuid
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_transaction_audit_log import (
WalletTransactionAuditLog,
)
from core.finance.wallets.tests.factories.wallet_transaction_audit_log_factory import (
WalletTransactionAuditLogFactory,
)

pytestmark = pytest.mark.django_db

class TestWalletTransactionAuditLogFactory:
def test_factory_creates_valid_instance(self):
audit_log = WalletTransactionAuditLogFactory()

Code
    assert isinstance(audit_log, WalletTransactionAuditLog)
    assert audit_log.pk is not None
    assert audit_log.event_type
    assert audit_log.event_category
    assert audit_log.actor_type == WalletTransactionAuditLog.ActorType.UNKNOWN

def test_factory_generates_unique_event_types(self):
    first = WalletTransactionAuditLogFactory()
    second = WalletTransactionAuditLogFactory()

    assert first.event_type != second.event_type

def test_factory_generates_unique_references(self):
    first = WalletTransactionAuditLogFactory()
    second = WalletTransactionAuditLogFactory()

    assert first.transaction_reference != second.transaction_reference
    assert first.external_reference != second.external_reference
    assert first.idempotency_key != second.idempotency_key
    assert first.correlation_id != second.correlation_id
    assert first.request_id != second.request_id

def test_factory_supports_field_overrides(self):
    audit_log = WalletTransactionAuditLogFactory(
        event_category=WalletTransactionAuditLog.EventCategory.REFUND,
        event_type="transaction.refund.completed",
        outcome=WalletTransactionAuditLog.EventOutcome.SUCCESS,
        severity=WalletTransactionAuditLog.Severity.HIGH,
        amount=Decimal("1250.50000000"),
        currency="USD",
    )

    assert audit_log.event_category == WalletTransactionAuditLog.EventCategory.REFUND
    assert audit_log.event_type == "transaction.refund.completed"
    assert audit_log.outcome == WalletTransactionAuditLog.EventOutcome.SUCCESS
    assert audit_log.severity == WalletTransactionAuditLog.Severity.HIGH
    assert audit_log.amount == Decimal("1250.50000000")
    assert audit_log.currency == "USD"

class TestWalletTransactionAuditLogModel:
def test_creates_record_with_expected_defaults(self):
audit_log = WalletTransactionAuditLogFactory()

Code
    assert audit_log.actor_type == WalletTransactionAuditLog.ActorType.UNKNOWN
    assert audit_log.outcome == WalletTransactionAuditLog.EventOutcome.SUCCESS
    assert audit_log.severity == WalletTransactionAuditLog.Severity.INFO
    assert audit_log.metadata == {}
    assert audit_log.recorded_at is not None
    assert audit_log.occurred_at is not None

def test_uses_uuid_primary_key(self):
    audit_log = WalletTransactionAuditLogFactory()

    assert isinstance(audit_log.pk, uuid.UUID)

def test_string_representation_includes_event_severity_and_outcome(self):
    audit_log = WalletTransactionAuditLogFactory(
        event_type="transaction.authorized",
        severity=WalletTransactionAuditLog.Severity.HIGH,
        outcome=WalletTransactionAuditLog.EventOutcome.SUCCESS,
    )

    result = str(audit_log)

    assert "transaction.authorized" in result
    assert "High" in result
    assert "Successful" in result
    assert audit_log.occurred_at.strftime("%Y-%m-%d %H:%M:%S") in result

def test_model_metadata(self):
    meta = WalletTransactionAuditLog._meta

    assert meta.app_label == "wallets"
    assert meta.db_table == "wallet_transaction_audit_logs"
    assert meta.ordering == ("-occurred_at", "-recorded_at")
    assert meta.verbose_name == "Wallet transaction audit log"
    assert meta.verbose_name_plural == "Wallet transaction audit logs"

def test_declares_expected_indexes(self):
    index_names = {
        index.name for index in WalletTransactionAuditLog._meta.indexes
    }

    assert index_names == {
        "w_tx_audit_wallet_time_idx",
        "w_tx_audit_tx_time_idx",
        "w_tx_audit_actor_time_idx",
        "w_tx_audit_event_time_idx",
        "w_tx_audit_outcome_time_idx",
        "w_tx_audit_severity_time_idx",
        "w_tx_audit_tx_ref_idx",
        "w_tx_audit_ext_ref_idx",
        "w_tx_audit_corr_idx",
        "w_tx_audit_request_idx",
        "w_tx_audit_target_idx",
        "w_tx_audit_provider_time_idx",
    }

def test_declares_expected_database_constraints(self):
    constraint_names = {
        constraint.name
        for constraint in WalletTransactionAuditLog._meta.constraints
    }

    assert constraint_names == {
        "w_tx_audit_event_type_nonempty",
        "w_tx_audit_amount_nonnegative",
        "w_tx_audit_currency_format",
    }

def test_default_metadata_is_independent_per_record(self):
    first = WalletTransactionAuditLogFactory(metadata={"first": True})
    second = WalletTransactionAuditLogFactory(metadata={"second": True})

    first.metadata["changed"] = True
    first.save(update_fields=["metadata"])
    second.refresh_from_db()

    assert "changed" not in second.metadata

def test_all_event_categories_are_valid_choices(self):
    valid_values = {
        value for value, _label in WalletTransactionAuditLog.EventCategory.choices
    }

    for value in valid_values:
        audit_log = WalletTransactionAuditLogFactory(
            event_category=value
        )
        audit_log.full_clean()

def test_all_outcomes_are_valid_choices(self):
    valid_values = {
        value for value, _label in WalletTransactionAuditLog.EventOutcome.choices
    }

    for value in valid_values:
        audit_log = WalletTransactionAuditLogFactory(outcome=value)
        audit_log.full_clean()

def test_all_severities_are_valid_choices(self):
    valid_values = {
        value for value, _label in WalletTransactionAuditLog.Severity.choices
    }

    for value in valid_values:
        audit_log = WalletTransactionAuditLogFactory(severity=value)
        audit_log.full_clean()

def test_all_actor_types_are_valid_choices(self):
    valid_values = {
        value for value, _label in WalletTransactionAuditLog.ActorType.choices
    }

    for value in valid_values:
        audit_log = WalletTransactionAuditLogFactory(actor_type=value)
        audit_log.full_clean()

class TestWalletTransactionAuditLogValidation:
@pytest.mark.parametrize(
"event_type",
["", " ", "\t", "\n"],
)
def test_rejects_empty_or_whitespace_event_type(self, event_type):
audit_log = WalletTransactionAuditLogFactory.build(
event_type=event_type
)

Code
    with pytest.raises(ValidationError) as exc_info:
        audit_log.full_clean()

    assert "event_type" in exc_info.value.message_dict

@pytest.mark.parametrize(
    "event_type",
    [
        " transaction.created",
        "transaction.created ",
        "\ttransaction.created",
        "transaction.created\n",
    ],
)
def test_rejects_event_type_with_surrounding_whitespace(self, event_type):
    audit_log = WalletTransactionAuditLogFactory.build(
        event_type=event_type
    )

    with pytest.raises(ValidationError) as exc_info:
        audit_log.full_clean()

    assert "event_type" in exc_info.value.message_dict

@pytest.mark.parametrize(
    "field_name",
    ["before_state", "after_state", "metadata"],
)
@pytest.mark.parametrize(
    "invalid_value",
    ["text", 123, 12.5, True],
)
def test_rejects_non_object_or_array_json_values(
    self,
    field_name,
    invalid_value,
):
    audit_log = WalletTransactionAuditLogFactory.build(
        **{field_name: invalid_value}
    )

    with pytest.raises(ValidationError) as exc_info:
        audit_log.full_clean()

    assert field_name in exc_info.value.message_dict

@pytest.mark.parametrize(
    "field_name",
    ["before_state", "after_state", "metadata"],
)
@pytest.mark.parametrize(
    "valid_value",
    [{"status": "SUCCESS"}, ["created", "authorized"], None],
)
def test_accepts_valid_json_values(
    self,
    field_name,
    valid_value,
):
    audit_log = WalletTransactionAuditLogFactory.build(
        **{field_name: valid_value}
    )

    audit_log.full_clean()

@pytest.mark.parametrize(
    "amount",
    [
        Decimal("-0.00000001"),
        Decimal("-1"),
        Decimal("-100.50"),
    ],
)
def test_rejects_negative_amount(self, amount):
    audit_log = WalletTransactionAuditLogFactory.build(amount=amount)

    with pytest.raises(ValidationError) as exc_info:
        audit_log.full_clean()

    assert "amount" in exc_info.value.message_dict

@pytest.mark.parametrize(
    "amount",
    [
        Decimal("0"),
        Decimal("0.00000001"),
        Decimal("100.25000000"),
        None,
    ],
)
def test_accepts_nonnegative_or_null_amount(self, amount):
    audit_log = WalletTransactionAuditLogFactory.build(amount=amount)

    audit_log.full_clean()

@pytest.mark.parametrize(
    "currency",
    [
        "ng",
        "ngn",
        "Ngn",
        "NGNX",
        "1GN",
        "N$N",
        " NGN",
        "NGN ",
        "ÄBC",
    ],
)
def test_rejects_invalid_currency(self, currency):
    audit_log = WalletTransactionAuditLogFactory.build(
        currency=currency
    )

    with pytest.raises(ValidationError) as exc_info:
        audit_log.full_clean()

    assert "currency" in exc_info.value.message_dict

@pytest.mark.parametrize(
    "currency",
    ["", "NGN", "USD", "EUR", "GBP", "CAD"],
)
def test_accepts_valid_currency(self, currency):
    audit_log = WalletTransactionAuditLogFactory.build(
        currency=currency
    )

    audit_log.full_clean()

def test_unknown_actor_cannot_reference_authenticated_user(self):
    audit_log = WalletTransactionAuditLogFactory.build(
        actor_type=WalletTransactionAuditLog.ActorType.UNKNOWN,
        actor_id=uuid.uuid4(),
    )

    with pytest.raises(ValidationError) as exc_info:
        audit_log.full_clean()

    assert "actor" in exc_info.value.message_dict

@pytest.mark.parametrize(
    "actor_type",
    [
        WalletTransactionAuditLog.ActorType.USER,
        WalletTransactionAuditLog.ActorType.ADMIN,
    ],
)
def test_user_and_admin_actor_types_require_actor_identity(
    self,
    actor_type,
):
    audit_log = WalletTransactionAuditLogFactory.build(
        actor_type=actor_type,
        actor=None,
        actor_reference="",
    )

    with pytest.raises(ValidationError) as exc_info:
        audit_log.full_clean()

    assert "actor" in exc_info.value.message_dict

@pytest.mark.parametrize(
    "actor_type",
    [
        WalletTransactionAuditLog.ActorType.USER,
        WalletTransactionAuditLog.ActorType.ADMIN,
    ],
)
def test_user_and_admin_actor_types_accept_actor_reference(
    self,
    actor_type,
):
    audit_log = WalletTransactionAuditLogFactory.build(
        actor_type=actor_type,
        actor=None,
        actor_reference="user-123",
    )

    audit_log.full_clean()

def test_user_and_admin_actor_types_accept_actor_relation(self, user_factory):
    user = user_factory()
    audit_log = WalletTransactionAuditLogFactory.build(
        actor_type=WalletTransactionAuditLog.ActorType.USER,
        actor=user,
        actor_reference="",
    )

    audit_log.full_clean()

def test_transaction_and_wallet_must_match_when_both_are_set(
    self,
    wallet_factory,
    wallet_transaction_factory,
):
    first_wallet = wallet_factory()
    second_wallet = wallet_factory()
    transaction_record = wallet_transaction_factory(wallet=first_wallet)

    audit_log = WalletTransactionAuditLogFactory.build(
        wallet=second_wallet,
        transaction=transaction_record,
    )

    with pytest.raises(ValidationError) as exc_info:
        audit_log.full_clean()

    assert "wallet" in exc_info.value.message_dict

def test_transaction_and_matching_wallet_are_valid(
    self,
    wallet_factory,
    wallet_transaction_factory,
):
    wallet = wallet_factory()
    transaction_record = wallet_transaction_factory(wallet=wallet)

    audit_log = WalletTransactionAuditLogFactory.build(
        wallet=wallet,
        transaction=transaction_record,
    )

    audit_log.full_clean()

def test_transaction_without_wallet_is_valid(
    self,
    wallet_transaction_factory,
):
    transaction_record = wallet_transaction_factory()

    audit_log = WalletTransactionAuditLogFactory.build(
        wallet=None,
        transaction=transaction_record,
    )

    audit_log.full_clean()

def test_wallet_without_transaction_is_valid(self, wallet_factory):
    audit_log = WalletTransactionAuditLogFactory.build(
        wallet=wallet_factory(),
        transaction=None,
    )

    audit_log.full_clean()

class TestWalletTransactionAuditLogProperties:
def test_is_successful(self):
audit_log = WalletTransactionAuditLogFactory.build(
outcome=WalletTransactionAuditLog.EventOutcome.SUCCESS
)

Code
    assert audit_log.is_successful is True
    assert audit_log.is_failed is False

def test_is_failed(self):
    audit_log = WalletTransactionAuditLogFactory.build(
        outcome=WalletTransactionAuditLog.EventOutcome.FAILURE
    )

    assert audit_log.is_failed is True
    assert audit_log.is_successful is False

@pytest.mark.parametrize(
    "severity,expected",
    [
        (WalletTransactionAuditLog.Severity.INFO, False),
        (WalletTransactionAuditLog.Severity.LOW, False),
        (WalletTransactionAuditLog.Severity.MEDIUM, False),
        (WalletTransactionAuditLog.Severity.HIGH, True),
        (WalletTransactionAuditLog.Severity.CRITICAL, True),
    ],
)
def test_is_security_or_financial_incident(self, severity, expected):
    audit_log = WalletTransactionAuditLogFactory.build(
        severity=severity
    )

    assert audit_log.is_security_or_financial_incident is expected

@pytest.mark.parametrize(
    "severity,outcome,expected",
    [
        (
            WalletTransactionAuditLog.Severity.HIGH,
            WalletTransactionAuditLog.EventOutcome.SUCCESS,
            True,
        ),
        (
            WalletTransactionAuditLog.Severity.CRITICAL,
            WalletTransactionAuditLog.EventOutcome.PENDING,
            True,
        ),
        (
            WalletTransactionAuditLog.Severity.INFO,
            WalletTransactionAuditLog.EventOutcome.FAILURE,
            True,
        ),
        (
            WalletTransactionAuditLog.Severity.INFO,
            WalletTransactionAuditLog.EventOutcome.DENIED,
            True,
        ),
        (
            WalletTransactionAuditLog.Severity.INFO,
            WalletTransactionAuditLog.EventOutcome.REJECTED,
            True,
        ),
        (
            WalletTransactionAuditLog.Severity.INFO,
            WalletTransactionAuditLog.EventOutcome.SUCCESS,
            False,
        ),
        (
            WalletTransactionAuditLog.Severity.LOW,
            WalletTransactionAuditLog.EventOutcome.PENDING,
            False,
        ),
        (
            WalletTransactionAuditLog.Severity.MEDIUM,
            WalletTransactionAuditLog.EventOutcome.CANCELLED,
            False,
        ),
    ],
)
def test_requires_investigation(self, severity, outcome, expected):
    audit_log = WalletTransactionAuditLogFactory.build(
        severity=severity,
        outcome=outcome,
    )

    assert audit_log.requires_investigation is expected

@pytest.mark.parametrize(
    "previous_status,new_status,expected",
    [
        ("PENDING", "SUCCESS", True),
        ("PENDING", "FAILED", True),
        ("PENDING", "PENDING", False),
        ("", "SUCCESS", False),
        ("PENDING", "", False),
        ("", "", False),
    ],
)
def test_has_status_changed(
    self,
    previous_status,
    new_status,
    expected,
):
    audit_log = WalletTransactionAuditLogFactory.build(
        previous_status=previous_status,
        new_status=new_status,
    )

    assert audit_log.has_status_changed is expected

def test_actor_reference_value_prefers_actor_id(self):
    actor_id = uuid.uuid4()
    audit_log = WalletTransactionAuditLogFactory.build(
        actor_id=actor_id,
        actor_reference="external-actor",
    )

    assert audit_log.actor_reference_value == str(actor_id)

def test_actor_reference_value_uses_actor_reference(self):
    audit_log = WalletTransactionAuditLogFactory.build(
        actor_type=WalletTransactionAuditLog.ActorType.PROVIDER,
        actor=None,
        actor_reference="provider-actor-123",
    )

    assert audit_log.actor_reference_value == "provider-actor-123"

def test_actor_reference_value_falls_back_to_actor_type(self):
    audit_log = WalletTransactionAuditLogFactory.build(
        actor_type=WalletTransactionAuditLog.ActorType.WEBHOOK,
        actor=None,
        actor_reference="",
    )

    assert audit_log.actor_reference_value == WalletTransactionAuditLog.ActorType.WEBHOOK

def test_transaction_reference_value_prefers_transaction_id(self):
    transaction_id = uuid.uuid4()
    audit_log = WalletTransactionAuditLogFactory.build(
        transaction_id=transaction_id,
        transaction_reference="TXN-REFERENCE",
        external_reference="EXT-REFERENCE",
    )

    assert audit_log.transaction_reference_value == str(transaction_id)

def test_transaction_reference_value_uses_transaction_reference(self):
    audit_log = WalletTransactionAuditLogFactory.build(
        transaction=None,
        transaction_reference="TXN-REFERENCE",
        external_reference="EXT-REFERENCE",
    )

    assert audit_log.transaction_reference_value == "TXN-REFERENCE"

def test_transaction_reference_value_falls_back_to_external_reference(self):
    audit_log = WalletTransactionAuditLogFactory.build(
        transaction=None,
        transaction_reference="",
        external_reference="EXT-REFERENCE",
    )

    assert audit_log.transaction_reference_value == "EXT-REFERENCE"

class TestWalletTransactionAuditLogPersistence:
def test_persists_and_retrieves_record(self):
audit_log = WalletTransactionAuditLogFactory()

Code
    retrieved = WalletTransactionAuditLog.objects.get(pk=audit_log.pk)

    assert retrieved.event_type == audit_log.event_type
    assert retrieved.transaction_reference == audit_log.transaction_reference
    assert retrieved.metadata == audit_log.metadata

def test_orders_records_by_occurred_at_then_recorded_at(self):
    now = timezone.now()

    older = WalletTransactionAuditLogFactory(
        occurred_at=now - timedelta(minutes=2)
    )
    newer = WalletTransactionAuditLogFactory(
        occurred_at=now - timedelta(minutes=1)
    )

    records = list(WalletTransactionAuditLog.objects.all())

    assert records.index(newer) < records.index(older)

def test_event_type_database_constraint_rejects_empty_string(self):
    audit_log = WalletTransactionAuditLogFactory.build(event_type="")

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            audit_log.save(force_insert=True)

def test_amount_database_constraint_rejects_negative_value(self):
    audit_log = WalletTransactionAuditLogFactory.build(
        amount=Decimal("-1.00")
    )

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            audit_log.save(force_insert=True)

def test_currency_database_constraint_rejects_invalid_format(self):
    audit_log = WalletTransactionAuditLogFactory.build(currency="ngn")

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            audit_log.save(force_insert=True)

def test_nullable_relationships_can_be_cleared(self):
    audit_log = WalletTransactionAuditLogFactory()

    audit_log.wallet = None
    audit_log.transaction = None
    audit_log.actor = None
    audit_log.save(
        update_fields=["wallet", "transaction", "actor"]
    )

    audit_log.refresh_from_db()

    assert audit_log.wallet_id is None
    assert audit_log.transaction_id is None
    assert audit_log.actor_id is None

def test_occurred_at_can_be_backdated(self):
    occurred_at = timezone.now() - timedelta(days=30)
    audit_log = WalletTransactionAuditLogFactory(
        occurred_at=occurred_at
    )

    assert audit_log.occurred_at == occurred_at
    assert audit_log.recorded_at >= occurred_at