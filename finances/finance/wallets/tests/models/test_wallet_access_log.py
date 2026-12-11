import uuid
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_access_log import (
WalletAccessLog,
)
from core.finance.wallets.tests.factories.wallet_access_log_factory import (
WalletAccessLogFactory,
)

pytestmark = pytest.mark.django_db

class TestWalletAccessLogCreation:
def test_factory_creates_valid_access_log(self):
access_log = WalletAccessLogFactory()

    assert isinstance(access_log, WalletAccessLog)
    assert access_log.pk is not None
    assert access_log.wallet_id is not None
    assert access_log.actor_id is not None
    assert access_log.action == WalletAccessLog.Action.VIEW
    assert access_log.outcome == WalletAccessLog.Outcome.SUCCESS

def test_uuid_primary_key_is_generated(self):
    access_log = WalletAccessLogFactory()

    assert isinstance(access_log.pk, uuid.UUID)

def test_wallet_and_actor_references_are_uuid_values(self):
    wallet_id = uuid.uuid4()
    actor_id = uuid.uuid4()

    access_log = WalletAccessLogFactory(
        wallet_id=wallet_id,
        actor_id=actor_id,
    )

    assert access_log.wallet_id == wallet_id
    assert access_log.actor_id == actor_id

def test_optional_actor_and_policy_references_can_be_null(self):
    access_log = WalletAccessLogFactory(
        actor_id=None,
        access_policy_id=None,
        access_assignment_id=None,
    )

    assert access_log.actor_id is None
    assert access_log.access_policy_id is None
    assert access_log.access_assignment_id is None

def test_default_actor_type_and_access_method(self):
    access_log = WalletAccessLogFactory(
        actor_type=WalletAccessLog.ActorType.USER,
        access_method=WalletAccessLog.AccessMethod.WEB,
    )

    assert access_log.actor_type == WalletAccessLog.ActorType.USER
    assert access_log.access_method == WalletAccessLog.AccessMethod.WEB

def test_json_fields_default_to_dictionaries(self):
    access_log = WalletAccessLogFactory(
        request_metadata={},
        event_metadata={},
    )

    assert access_log.request_metadata == {}
    assert access_log.event_metadata == {}

def test_timestamps_are_populated(self):
    access_log = WalletAccessLogFactory()

    assert access_log.occurred_at is not None
    assert access_log.created_at is not None

def test_custom_fields_are_persisted(self):
    occurred_at = timezone.now() - timedelta(minutes=5)
    request_metadata = {
        "correlation_id": "correlation-123",
        "source": "mobile",
    }
    event_metadata = {
        "resource_type": "wallet",
        "resource_action": "view",
    }

    access_log = WalletAccessLogFactory(
        actor_type=WalletAccessLog.ActorType.API_CLIENT,
        actor_reference="service-client-123",
        action=WalletAccessLog.Action.BALANCE_VIEW,
        outcome=WalletAccessLog.Outcome.SUCCESS,
        access_method=WalletAccessLog.AccessMethod.API,
        endpoint="/api/wallets/balance/",
        http_method="POST",
        response_status_code=200,
        occurred_at=occurred_at,
        request_metadata=request_metadata,
        event_metadata=event_metadata,
    )

    access_log.refresh_from_db()

    assert access_log.actor_type == WalletAccessLog.ActorType.API_CLIENT
    assert access_log.actor_reference == "service-client-123"
    assert access_log.action == WalletAccessLog.Action.BALANCE_VIEW
    assert access_log.outcome == WalletAccessLog.Outcome.SUCCESS
    assert access_log.access_method == WalletAccessLog.AccessMethod.API
    assert access_log.endpoint == "/api/wallets/balance/"
    assert access_log.http_method == "POST"
    assert access_log.response_status_code == 200
    assert access_log.occurred_at == occurred_at
    assert access_log.request_metadata == request_metadata
    assert access_log.event_metadata == event_metadata

class TestWalletAccessLogStringRepresentation:
def test_string_representation_includes_action_wallet_actor_and_outcome(
self,
):
wallet_id = uuid.uuid4()
actor_id = uuid.uuid4()

    access_log = WalletAccessLogFactory(
        wallet_id=wallet_id,
        actor_id=actor_id,
        action=WalletAccessLog.Action.TRANSFER,
        outcome=WalletAccessLog.Outcome.DENIED,
    )

    result = str(access_log)

    assert "TRANSFER" in result
    assert str(wallet_id) in result
    assert str(actor_id) in result
    assert "DENIED" in result

def test_string_representation_uses_actor_type_when_actor_is_null(self):
    access_log = WalletAccessLogFactory(
        actor_id=None,
        actor_type=WalletAccessLog.ActorType.ANONYMOUS,
    )

    assert WalletAccessLog.ActorType.ANONYMOUS in str(access_log)

class TestWalletAccessLogValidation:
def test_valid_access_log_passes_full_clean(self):
access_log = WalletAccessLogFactory()

    access_log.full_clean()

def test_anonymous_actor_cannot_have_actor_uuid(self):
    access_log = WalletAccessLogFactory(
        actor_type=WalletAccessLog.ActorType.ANONYMOUS,
        actor_id=uuid.uuid4(),
    )

    with pytest.raises(ValidationError) as exc_info:
        access_log.full_clean()

    assert "actor_id" in exc_info.value.message_dict

def test_anonymous_actor_can_have_null_actor_uuid(self):
    access_log = WalletAccessLogFactory(
        actor_type=WalletAccessLog.ActorType.ANONYMOUS,
        actor_id=None,
    )

    access_log.full_clean()

def test_challenge_required_outcome_requires_verification_flag(self):
    access_log = WalletAccessLogFactory(
        outcome=WalletAccessLog.Outcome.CHALLENGE_REQUIRED,
        requires_additional_verification=False,
    )

    with pytest.raises(ValidationError) as exc_info:
        access_log.full_clean()

    assert "requires_additional_verification" in (
        exc_info.value.message_dict
    )

def test_challenge_required_outcome_passes_with_verification_method(self):
    access_log = WalletAccessLogFactory(
        outcome=WalletAccessLog.Outcome.CHALLENGE_REQUIRED,
        requires_additional_verification=True,
        verification_method="SMS_OTP",
    )

    access_log.full_clean()

def test_additional_verification_requires_method_or_reference(self):
    access_log = WalletAccessLogFactory(
        requires_additional_verification=True,
        verification_method="",
        verification_reference="",
    )

    with pytest.raises(ValidationError) as exc_info:
        access_log.full_clean()

    assert "verification_method" in exc_info.value.message_dict

def test_additional_verification_accepts_verification_reference(self):
    access_log = WalletAccessLogFactory(
        requires_additional_verification=True,
        verification_method="",
        verification_reference="verification-123",
    )

    access_log.full_clean()

def test_request_metadata_must_be_a_dictionary(self):
    access_log = WalletAccessLogFactory(
        request_metadata=["invalid", "metadata"],
    )

    with pytest.raises(ValidationError) as exc_info:
        access_log.full_clean()

    assert "request_metadata" in exc_info.value.message_dict

def test_event_metadata_must_be_a_dictionary(self):
    access_log = WalletAccessLogFactory(
        event_metadata="invalid metadata",
    )

    with pytest.raises(ValidationError) as exc_info:
        access_log.full_clean()

    assert "event_metadata" in exc_info.value.message_dict

@pytest.mark.parametrize(
    "http_method",
    [
        "INVALID",
        "FETCH",
        "INVALID_METHOD",
        "get ",
        "POST/GET",
    ],
)
def test_invalid_http_method_fails_validation(self, http_method):
    access_log = WalletAccessLogFactory(http_method=http_method)

    with pytest.raises(ValidationError) as exc_info:
        access_log.full_clean()

    assert "http_method" in exc_info.value.message_dict

@pytest.mark.parametrize(
    "http_method",
    [
        "GET",
        "POST",
        "PUT",
        "PATCH",
        "DELETE",
        "HEAD",
        "OPTIONS",
        "TRACE",
        "CONNECT",
        "get",
        "post",
    ],
)
def test_supported_http_methods_pass_validation(self, http_method):
    access_log = WalletAccessLogFactory(http_method=http_method)

    access_log.full_clean()

def test_blank_http_method_is_valid(self):
    access_log = WalletAccessLogFactory(http_method="")

    access_log.full_clean()

class TestWalletAccessLogProperties:
def test_is_successful_for_success_outcome(self):
access_log = WalletAccessLogFactory(
outcome=WalletAccessLog.Outcome.SUCCESS,
)

    assert access_log.is_successful is True
    assert access_log.is_denied is False

def test_is_denied_for_denied_outcome(self):
    access_log = WalletAccessLogFactory(
        outcome=WalletAccessLog.Outcome.DENIED,
    )

    assert access_log.is_denied is True
    assert access_log.is_successful is False

@pytest.mark.parametrize(
    "outcome",
    [
        WalletAccessLog.Outcome.DENIED,
        WalletAccessLog.Outcome.FAILED,
        WalletAccessLog.Outcome.CHALLENGE_REQUIRED,
        WalletAccessLog.Outcome.BLOCKED,
    ],
)
def test_security_relevant_outcomes(self, outcome):
    access_log = WalletAccessLogFactory(
        outcome=outcome,
        requires_additional_verification=(
            outcome == WalletAccessLog.Outcome.CHALLENGE_REQUIRED
        ),
        verification_method=(
            "SMS_OTP"
            if outcome == WalletAccessLog.Outcome.CHALLENGE_REQUIRED
            else ""
        ),
    )

    assert access_log.is_security_relevant is True

def test_success_outcome_is_not_security_relevant(self):
    access_log = WalletAccessLogFactory(
        outcome=WalletAccessLog.Outcome.SUCCESS,
    )

    assert access_log.is_security_relevant is False

def test_actor_reference_value_prefers_actor_uuid(self):
    actor_id = uuid.uuid4()
    access_log = WalletAccessLogFactory(
        actor_id=actor_id,
        actor_reference="external-actor-123",
        actor_type=WalletAccessLog.ActorType.USER,
    )

    assert access_log.actor_reference_value == str(actor_id)

def test_actor_reference_value_uses_actor_reference_without_uuid(self):
    access_log = WalletAccessLogFactory(
        actor_id=None,
        actor_reference="external-actor-123",
    )

    assert access_log.actor_reference_value == "external-actor-123"

def test_actor_reference_value_falls_back_to_actor_type(self):
    access_log = WalletAccessLogFactory(
        actor_id=None,
        actor_reference="",
        actor_type=WalletAccessLog.ActorType.SYSTEM,
    )

    assert access_log.actor_reference_value == WalletAccessLog.ActorType.SYSTEM

class TestWalletAccessLogDatabaseConstraints:
@pytest.mark.parametrize(
"response_status_code",
[99, 600, 700],
)
def test_invalid_response_status_code_violates_database_constraint(
self,
response_status_code,
):
access_log = WalletAccessLogFactory.build(
response_status_code=response_status_code,
)

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            access_log.save(force_insert=True)

@pytest.mark.parametrize(
    "response_status_code",
    [100, 200, 301, 400, 403, 404, 500, 599],
)
def test_valid_response_status_code_persists(self, response_status_code):
    access_log = WalletAccessLogFactory(
        response_status_code=response_status_code,
    )

    access_log.refresh_from_db()

    assert access_log.response_status_code == response_status_code

def test_null_response_status_code_is_allowed(self):
    access_log = WalletAccessLogFactory(response_status_code=None)

    access_log.refresh_from_db()

    assert access_log.response_status_code is None

def test_challenge_outcome_without_verification_flag_violates_constraint(
    self,
):
    access_log = WalletAccessLogFactory.build(
        outcome=WalletAccessLog.Outcome.CHALLENGE_REQUIRED,
        requires_additional_verification=False,
    )

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            access_log.save(force_insert=True)

def test_challenge_outcome_with_verification_flag_persists(self):
    access_log = WalletAccessLogFactory(
        outcome=WalletAccessLog.Outcome.CHALLENGE_REQUIRED,
        requires_additional_verification=True,
        verification_method="AUTHENTICATOR",
    )

    access_log.refresh_from_db()

    assert access_log.outcome == WalletAccessLog.Outcome.CHALLENGE_REQUIRED
    assert access_log.requires_additional_verification is True

class TestWalletAccessLogOrderingAndMetadata:
def test_default_ordering_is_newest_event_first(self):
earlier = WalletAccessLogFactory(
occurred_at=timezone.now() - timedelta(minutes=10),
)
later = WalletAccessLogFactory(
occurred_at=timezone.now(),
)

    records = list(WalletAccessLog.objects.all())

    assert records.index(later) < records.index(earlier)

def test_records_with_same_occurrence_time_use_uuid_as_secondary_ordering(
    self,
):
    occurred_at = timezone.now()
    first = WalletAccessLogFactory(occurred_at=occurred_at)
    second = WalletAccessLogFactory(occurred_at=occurred_at)

    records = list(
        WalletAccessLog.objects.filter(occurred_at=occurred_at)
    )
    expected = sorted(
        [first, second],
        key=lambda record: str(record.pk),
        reverse=True,
    )

    assert [record.pk for record in records] == [
        record.pk for record in expected
    ]

def test_database_table_name(self):
    assert WalletAccessLog._meta.db_table == "wallets_wallet_access_log"

def test_model_verbose_names(self):
    assert WalletAccessLog._meta.verbose_name == "Wallet Access Log"
    assert WalletAccessLog._meta.verbose_name_plural == "Wallet Access Logs"

def test_expected_indexes_are_configured(self):
    index_names = {
        index.name for index in WalletAccessLog._meta.indexes
    }

    assert index_names == {
        "w_access_wallet_time_idx",
        "w_access_actor_time_idx",
        "w_access_action_out_idx",
        "w_access_outcome_time_idx",
        "w_access_actor_type_idx",
        "w_access_request_time_idx",
    }

def test_expected_database_constraints_are_configured(self):
    constraint_names = {
        constraint.name
        for constraint in WalletAccessLog._meta.constraints
    }

    assert constraint_names == {
        "w_access_http_status_valid",
        "w_access_challenge_requires_verification",
    }