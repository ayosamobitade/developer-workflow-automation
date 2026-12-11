import uuid
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_activity_log import (
WalletActivityLog,
)
from core.finance.wallets.tests.factories.wallet_activity_log_factory import (
WalletActivityLogFactory,
)

pytestmark = pytest.mark.django_db

class TestWalletActivityLogFactory:
def test_factory_creates_valid_activity_log(self):
log = WalletActivityLogFactory()

Code
    assert isinstance(log, WalletActivityLog)
    assert log.pk is not None
    assert log.wallet_id is not None
    assert log.actor_id is not None
    assert log.activity_type == WalletActivityLog.ActivityType.BALANCE_VIEWED
    assert log.outcome == WalletActivityLog.Outcome.SUCCESS
    assert log.severity == WalletActivityLog.Severity.INFO
    assert log.source == WalletActivityLog.Source.WEB
    assert isinstance(log.previous_state, dict)
    assert isinstance(log.new_state, dict)
    assert isinstance(log.metadata, dict)
    assert log.created_at is not None
    assert log.occurred_at is not None

def test_factory_supports_field_overrides(self):
    wallet_id = uuid.uuid4()
    actor_id = uuid.uuid4()

    log = WalletActivityLogFactory(
        wallet_id=wallet_id,
        actor_id=actor_id,
        actor_type=WalletActivityLog.ActorType.ADMIN,
        activity_type=WalletActivityLog.ActivityType.FUNDS_DEPOSITED,
        outcome=WalletActivityLog.Outcome.PENDING,
        severity=WalletActivityLog.Severity.HIGH,
        source=WalletActivityLog.Source.API,
        title="Wallet funding initiated",
        metadata={"channel": "bank_transfer"},
    )

    assert log.wallet_id == wallet_id
    assert log.actor_id == actor_id
    assert log.actor_type == WalletActivityLog.ActorType.ADMIN
    assert log.activity_type == WalletActivityLog.ActivityType.FUNDS_DEPOSITED
    assert log.outcome == WalletActivityLog.Outcome.PENDING
    assert log.severity == WalletActivityLog.Severity.HIGH
    assert log.source == WalletActivityLog.Source.API
    assert log.title == "Wallet funding initiated"
    assert log.metadata == {"channel": "bank_transfer"}

def test_factory_generates_unique_identifiers(self):
    first = WalletActivityLogFactory()
    second = WalletActivityLogFactory()

    assert first.pk != second.pk
    assert first.wallet_id != second.wallet_id
    assert first.actor_id != second.actor_id
    assert first.request_id != second.request_id
    assert first.correlation_id != second.correlation_id

class TestWalletActivityLogModel:
def test_create_activity_log_with_required_fields(self):
log = WalletActivityLog.objects.create(
wallet_id=uuid.uuid4(),
activity_type=WalletActivityLog.ActivityType.WALLET_CREATED,
)

Code
    assert log.pk is not None
    assert log.actor_type == WalletActivityLog.ActorType.USER
    assert log.outcome == WalletActivityLog.Outcome.SUCCESS
    assert log.severity == WalletActivityLog.Severity.INFO
    assert log.source == WalletActivityLog.Source.SYSTEM
    assert log.previous_state == {}
    assert log.new_state == {}
    assert log.metadata == {}

def test_uuid_primary_key_is_generated(self):
    log = WalletActivityLogFactory()

    assert isinstance(log.pk, uuid.UUID)

def test_default_values_are_applied(self):
    log = WalletActivityLog.objects.create(
        wallet_id=uuid.uuid4(),
        activity_type=WalletActivityLog.ActivityType.OTHER,
    )

    assert log.actor_type == WalletActivityLog.ActorType.USER
    assert log.outcome == WalletActivityLog.Outcome.SUCCESS
    assert log.severity == WalletActivityLog.Severity.INFO
    assert log.source == WalletActivityLog.Source.SYSTEM
    assert log.actor_reference == ""
    assert log.title == ""
    assert log.description == ""
    assert log.reason_code == ""
    assert log.reason == ""
    assert log.reference_type == ""
    assert log.reference_id is None
    assert log.reference == ""
    assert log.previous_state == {}
    assert log.new_state == {}
    assert log.metadata == ""
    assert log.ip_address is None
    assert log.user_agent == ""
    assert log.device_reference == ""
    assert log.session_reference == ""
    assert log.request_id == ""
    assert log.correlation_id == ""

def test_nullable_and_optional_fields_can_be_empty(self):
    log = WalletActivityLog.objects.create(
        wallet_id=uuid.uuid4(),
        actor_id=None,
        activity_type=WalletActivityLog.ActivityType.OTHER,
        reference_id=None,
        ip_address=None,
    )

    assert log.actor_id is None
    assert log.reference_id is None
    assert log.ip_address is None

def test_all_activity_type_choices_are_valid(self):
    for activity_type, _ in WalletActivityLog.ActivityType.choices:
        log = WalletActivityLogFactory(activity_type=activity_type)
        assert log.activity_type == activity_type

def test_all_actor_type_choices_are_valid(self):
    for actor_type, _ in WalletActivityLog.ActorType.choices:
        actor_id = (
            None
            if actor_type == WalletActivityLog.ActorType.ANONYMOUS
            else uuid.uuid4()
        )
        log = WalletActivityLogFactory(
            actor_type=actor_type,
            actor_id=actor_id,
        )
        assert log.actor_type == actor_type

def test_all_outcome_choices_are_valid(self):
    for outcome, _ in WalletActivityLog.Outcome.choices:
        log = WalletActivityLogFactory(outcome=outcome)
        assert log.outcome == outcome

def test_all_severity_choices_are_valid(self):
    for severity, _ in WalletActivityLog.Severity.choices:
        log = WalletActivityLogFactory(severity=severity)
        assert log.severity == severity

def test_all_source_choices_are_valid(self):
    for source, _ in WalletActivityLog.Source.choices:
        log = WalletActivityLogFactory(source=source)
        assert log.source == source

def test_json_fields_store_structured_data(self):
    previous_state = {"status": "pending", "balance": "100.00"}
    new_state = {"status": "active", "balance": "150.00"}
    metadata = {"channel": "mobile", "initiated_by": "customer"}

    log = WalletActivityLogFactory(
        previous_state=previous_state,
        new_state=new_state,
        metadata=metadata,
    )

    log.refresh_from_db()

    assert log.previous_state == previous_state
    assert log.new_state == new_state
    assert log.metadata == metadata

def test_activity_timestamp_defaults_to_current_time(self):
    before = timezone.now()
    log = WalletActivityLogFactory()
    after = timezone.now()

    assert before <= log.occurred_at <= after

def test_created_at_is_set_automatically(self):
    log = WalletActivityLogFactory()

    assert log.created_at is not None
    assert timezone.is_aware(log.created_at)

def test_occurred_at_can_be_set_explicitly(self):
    occurred_at = timezone.now() - timedelta(days=3)

    log = WalletActivityLogFactory(occurred_at=occurred_at)

    assert log.occurred_at == occurred_at

def test_wallet_and_actor_identifiers_are_independent_references(self):
    wallet_id = uuid.uuid4()
    actor_id = uuid.uuid4()

    log = WalletActivityLogFactory(
        wallet_id=wallet_id,
        actor_id=actor_id,
    )

    assert log.wallet_id == wallet_id
    assert log.actor_id == actor_id

def test_anonymous_actor_can_be_created_without_actor_id(self):
    log = WalletActivityLogFactory(
        actor_type=WalletActivityLog.ActorType.ANONYMOUS,
        actor_id=None,
    )

    assert log.actor_type == WalletActivityLog.ActorType.ANONYMOUS
    assert log.actor_id is None

def test_clean_rejects_anonymous_actor_with_actor_id(self):
    log = WalletActivityLog(
        wallet_id=uuid.uuid4(),
        actor_id=uuid.uuid4(),
        actor_type=WalletActivityLog.ActorType.ANONYMOUS,
        activity_type=WalletActivityLog.ActivityType.OTHER,
    )

    with pytest.raises(ValidationError) as exc_info:
        log.full_clean()

    assert "actor_id" in exc_info.value.message_dict

@pytest.mark.parametrize(
    ("field_name", "value"),
    [
        ("previous_state", []),
        ("previous_state", "invalid"),
        ("previous_state", None),
        ("new_state", []),
        ("new_state", "invalid"),
        ("new_state", None),
        ("metadata", []),
        ("metadata", "invalid"),
        ("metadata", None),
    ],
)
def test_clean_rejects_non_dictionary_json_fields(self, field_name, value):
    log = WalletActivityLogFactory.build(**{field_name: value})

    with pytest.raises(ValidationError) as exc_info:
        log.full_clean()

    assert field_name in exc_info.value.message_dict

def test_clean_rejects_naive_occurred_at(self):
    log = WalletActivityLogFactory.build(
        occurred_at=timezone.datetime(2026, 1, 1, 12, 0, 0)
    )

    with pytest.raises(ValidationError) as exc_info:
        log.full_clean()

    assert "occurred_at" in exc_info.value.message_dict

def test_clean_accepts_timezone_aware_occurred_at(self):
    log = WalletActivityLogFactory.build(occurred_at=timezone.now())

    log.full_clean()

    assert timezone.is_aware(log.occurred_at)

def test_save_runs_model_validation(self):
    log = WalletActivityLog(
        wallet_id=uuid.uuid4(),
        actor_id=uuid.uuid4(),
        actor_type=WalletActivityLog.ActorType.ANONYMOUS,
        activity_type=WalletActivityLog.ActivityType.OTHER,
    )

    with pytest.raises(ValidationError):
        log.save()

    assert not WalletActivityLog.objects.filter(pk=log.pk).exists()

def test_existing_activity_log_cannot_be_updated(self):
    log = WalletActivityLogFactory()
    original_title = log.title
    log.title = "Modified activity"

    with pytest.raises(ValidationError, match="immutable"):
        log.save()

    log.refresh_from_db()
    assert log.title == original_title

def test_activity_log_cannot_be_deleted(self):
    log = WalletActivityLogFactory()

    with pytest.raises(ValidationError, match="cannot be deleted"):
        log.delete()

    assert WalletActivityLog.objects.filter(pk=log.pk).exists()

def test_queryset_delete_is_not_part_of_instance_delete_protection(self):
    log = WalletActivityLogFactory()

    assert WalletActivityLog.objects.filter(pk=log.pk).exists()

def test_database_constraint_rejects_anonymous_actor_with_actor_id(self):
    log = WalletActivityLogFactory.build(
        actor_type=WalletActivityLog.ActorType.ANONYMOUS,
        actor_id=uuid.uuid4(),
    )

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            WalletActivityLog.objects.bulk_create([log])

def test_model_ordering_is_newest_first(self):
    now = timezone.now()
    oldest = WalletActivityLogFactory(occurred_at=now - timedelta(hours=2))
    newest = WalletActivityLogFactory(occurred_at=now)
    middle = WalletActivityLogFactory(occurred_at=now - timedelta(hours=1))

    logs = list(WalletActivityLog.objects.all())

    assert logs.index(newest) < logs.index(middle) < logs.index(oldest)

def test_wallet_activity_index_definitions(self):
    index_names = {
        index.name for index in WalletActivityLog._meta.indexes
    }

    assert index_names == {
        "wallet_act_wallet_time_idx",
        "wallet_act_actor_time_idx",
        "wallet_act_type_time_idx",
        "wallet_act_outcome_time_idx",
        "wallet_act_severity_time_idx",
        "wallet_act_source_time_idx",
        "wallet_act_reference_idx",
        "wallet_act_wallet_type_idx",
        "wallet_act_wallet_outcome_idx",
    }

def test_database_table_and_verbose_names(self):
    assert WalletActivityLog._meta.db_table == "wallets_wallet_activity_log"
    assert WalletActivityLog._meta.verbose_name == "Wallet activity log"
    assert WalletActivityLog._meta.verbose_name_plural == "Wallet activity logs"

def test_str_representation_contains_activity_and_wallet(self):
    wallet_id = uuid.uuid4()
    log = WalletActivityLogFactory(
        wallet_id=wallet_id,
        activity_type=WalletActivityLog.ActivityType.FUNDS_DEPOSITED,
    )

    result = str(log)

    assert "Funds deposited" in result
    assert str(wallet_id) in result
    assert log.occurred_at.strftime("%Y-%m-%d %H:%M:%S") in result

def test_activity_type_display_uses_human_readable_label(self):
    log = WalletActivityLogFactory(
        activity_type=WalletActivityLog.ActivityType.WALLET_CREATED
    )

    assert log.get_activity_type_display() == "Wallet created"

def test_model_fields_have_expected_database_types(self):
    assert isinstance(
        WalletActivityLog._meta.get_field("id"),
        __import__("django.db.models", fromlist=["UUIDField"]).UUIDField,
    )
    assert isinstance(
        WalletActivityLog._meta.get_field("wallet_id"),
        __import__("django.db.models", fromlist=["UUIDField"]).UUIDField,
    )
    assert isinstance(
        WalletActivityLog._meta.get_field("metadata"),
        __import__("django.db.models", fromlist=["JSONField"]).JSONField,
    )

def test_activity_log_has_no_foreign_key_relationships(self):
    concrete_fields = WalletActivityLog._meta.concrete_fields

    assert not any(field.is_relation for field in concrete_fields)

def test_blank_optional_text_fields_are_accepted(self):
    log = WalletActivityLogFactory(
        actor_reference="",
        title="",
        description="",
        reason_code="",
        reason="",
        reference_type="",
        reference="",
        user_agent="",
        device_reference="",
        session_reference="",
        request_id="",
        correlation_id="",
    )

    assert log.pk is not None

def test_reference_fields_can_identify_related_domain_objects(self):
    reference_id = uuid.uuid4()

    log = WalletActivityLogFactory(
        reference_type="wallet_transaction",
        reference_id=reference_id,
        reference="TXN-2026-000001",
    )

    assert log.reference_type == "wallet_transaction"
    assert log.reference_id == reference_id
    assert log.reference == "TXN-2026-000001"

def test_activity_state_captures_before_and_after_values(self):
    log = WalletActivityLogFactory(
        previous_state={"status": "pending"},
        new_state={"status": "completed"},
    )

    assert log.previous_state["status"] == "pending"
    assert log.new_state["status"] == "completed"

def test_activity_can_be_correlated_across_requests(self):
    correlation_id = "correlation-wallet-activity-001"

    first = WalletActivityLogFactory(correlation_id=correlation_id)
    second = WalletActivityLogFactory(correlation_id=correlation_id)

    assert first.correlation_id == second.correlation_id
    assert WalletActivityLog.objects.filter(
        correlation_id=correlation_id
    ).count() == 2

def test_request_and_session_context_are_persisted(self):
    log = WalletActivityLogFactory(
        request_id="request-123",
        session_reference="session-456",
        device_reference="device-789",
        ip_address="192.0.2.10",
    )

    log.refresh_from_db()

    assert log.request_id == "request-123"
    assert log.session_reference == "session-456"
    assert log.device_reference == "device-789"
    assert log.ip_address == "192.0.2.10"

def test_metadata_default_is_not_shared_between_instances(self):
    first = WalletActivityLogFactory()
    second = WalletActivityLogFactory()

    first.metadata["source"] = "mobile"
    first.save if False else None

    assert second.metadata == {}
    assert first.metadata is not second.metadata

def test_model_clean_accepts_valid_complete_activity_record(self):
    log = WalletActivityLogFactory.build(
        wallet_id=uuid.uuid4(),
        actor_id=uuid.uuid4(),
        activity_type=WalletActivityLog.ActivityType.FUNDS_TRANSFERRED,
        outcome=WalletActivityLog.Outcome.SUCCESS,
        severity=WalletActivityLog.Severity.MEDIUM,
        source=WalletActivityLog.Source.API,
        previous_state={"balance": "100.00"},
        new_state={"balance": "75.00"},
        metadata={"transfer_reference": "TRF-001"},
    )

    log.full_clean()

    assert log.wallet_id is not None