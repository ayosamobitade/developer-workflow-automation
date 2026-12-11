from future import annotations

import uuid
from datetime import timedelta
from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_access_log import (
WalletAccessLog,
)
from core.finance.wallets.services.analytics_and_audit.wallet_access_log_service import (
WalletAccessLogService,
)

pytestmark = pytest.mark.django_db

def _create_log(**overrides: object) -> WalletAccessLog:
"""Create a valid access log directly for service query tests."""
attributes: dict[str, object] = {
"wallet_id": uuid.uuid4(),
"actor_id": uuid.uuid4(),
"action": WalletAccessLog.Action.VIEW,
"outcome": WalletAccessLog.Outcome.SUCCESS,
"occurred_at": timezone.now(),
}
attributes.update(overrides)
return WalletAccessLog.objects.create(**attributes)

def _ids(queryset: QuerySet[WalletAccessLog]) -> set[uuid.UUID]:
return set(queryset.values_list("pk", flat=True))

class TestWalletAccessLogServiceCreation:
def test_create_log_persists_valid_record(self) -> None:
wallet_id = uuid.uuid4()
actor_id = uuid.uuid4()

Code
    log = WalletAccessLogService.create_log(
        wallet_id=wallet_id,
        actor_id=actor_id,
        action=WalletAccessLog.Action.VIEW,
        outcome=WalletAccessLog.Outcome.SUCCESS,
        access_method=WalletAccessLog.AccessMethod.WEB,
        endpoint="/api/wallets/",
        http_method="GET",
        response_status_code=200,
        request_metadata={"source": "web"},
        event_metadata={"trace": "trace-001"},
    )

    assert isinstance(log, WalletAccessLog)
    assert log.pk is not None
    assert log.wallet_id == wallet_id
    assert log.actor_id == actor_id
    assert log.action == WalletAccessLog.Action.VIEW
    assert log.outcome == WalletAccessLog.Outcome.SUCCESS
    assert log.access_method == WalletAccessLog.AccessMethod.WEB
    assert log.endpoint == "/api/wallets/"
    assert log.http_method == "GET"
    assert log.response_status_code == 200
    assert log.request_metadata == {"source": "web"}
    assert log.event_metadata == {"trace": "trace-001"}
    assert WalletAccessLog.objects.filter(pk=log.pk).exists()

def test_create_log_uses_model_defaults(self) -> None:
    log = WalletAccessLogService.create_log(
        wallet_id=uuid.uuid4(),
        action=WalletAccessLog.Action.ACCESS,
        outcome=WalletAccessLog.Outcome.SUCCESS,
    )

    assert log.actor_type == WalletAccessLog.ActorType.USER
    assert log.access_method == WalletAccessLog.AccessMethod.WEB
    assert log.actor_id is None
    assert log.request_metadata == {}
    assert log.event_metadata == {}
    assert log.requires_additional_verification is False
    assert log.occurred_at is not None
    assert log.created_at is not None

def test_record_access_creates_an_audit_record(self) -> None:
    wallet_id = uuid.uuid4()

    log = WalletAccessLogService.record_access(
        wallet_id=wallet_id,
        action=WalletAccessLog.Action.BALANCE_VIEW,
        outcome=WalletAccessLog.Outcome.SUCCESS,
        actor_type=WalletAccessLog.ActorType.SERVICE,
        actor_reference="balance-service",
    )

    assert log.wallet_id == wallet_id
    assert log.action == WalletAccessLog.Action.BALANCE_VIEW
    assert log.actor_type == WalletAccessLog.ActorType.SERVICE
    assert log.actor_reference == "balance-service"

def test_create_log_rejects_missing_required_fields(self) -> None:
    with pytest.raises(ValidationError):
        WalletAccessLogService.create_log(
            action=WalletAccessLog.Action.VIEW,
            outcome=WalletAccessLog.Outcome.SUCCESS,
        )

    assert WalletAccessLog.objects.count() == 0

@pytest.mark.parametrize(
    ("attributes", "expected_field"),
    [
        (
            {
                "actor_type": WalletAccessLog.ActorType.ANONYMOUS,
                "actor_id": uuid.uuid4(),
            },
            "actor_id",
        ),
        (
            {
                "request_metadata": ["not", "an", "object"],
            },
            "request_metadata",
        ),
        (
            {
                "event_metadata": "not-an-object",
            },
            "event_metadata",
        ),
        (
            {
                "http_method": "INVALID",
            },
            "http_method",
        ),
        (
            {
                "response_status_code": 99,
            },
            "response_status_code",
        ),
        (
            {
                "response_status_code": 600,
            },
            "response_status_code",
        ),
    ],
)
def test_create_log_rejects_invalid_model_data(
    self,
    attributes: dict[str, object],
    expected_field: str,
) -> None:
    values: dict[str, object] = {
        "wallet_id": uuid.uuid4(),
        "action": WalletAccessLog.Action.VIEW,
        "outcome": WalletAccessLog.Outcome.SUCCESS,
    }
    values.update(attributes)

    with pytest.raises(ValidationError) as exc_info:
        WalletAccessLogService.create_log(**values)

    assert expected_field in exc_info.value.message_dict
    assert WalletAccessLog.objects.count() == 0

def test_create_log_rejects_challenge_without_verification_flag(
    self,
) -> None:
    with pytest.raises(ValidationError) as exc_info:
        WalletAccessLogService.create_log(
            wallet_id=uuid.uuid4(),
            action=WalletAccessLog.Action.ACCESS,
            outcome=WalletAccessLog.Outcome.CHALLENGE_REQUIRED,
            verification_method="TOTP",
        )

    assert "requires_additional_verification" in exc_info.value.message_dict

def test_create_log_rejects_verification_flag_without_method_or_reference(
    self,
) -> None:
    with pytest.raises(ValidationError) as exc_info:
        WalletAccessLogService.create_log(
            wallet_id=uuid.uuid4(),
            action=WalletAccessLog.Action.ACCESS,
            outcome=WalletAccessLog.Outcome.SUCCESS,
            requires_additional_verification=True,
        )

    assert "verification_method" in exc_info.value.message_dict

def test_create_log_accepts_challenge_with_verification_method(
    self,
) -> None:
    log = WalletAccessLogService.create_log(
        wallet_id=uuid.uuid4(),
        action=WalletAccessLog.Action.ACCESS,
        outcome=WalletAccessLog.Outcome.CHALLENGE_REQUIRED,
        requires_additional_verification=True,
        verification_method="TOTP",
    )

    assert log.outcome == WalletAccessLog.Outcome.CHALLENGE_REQUIRED
    assert log.requires_additional_verification is True
    assert log.verification_method == "TOTP"

def test_create_log_accepts_verification_reference_without_method(
    self,
) -> None:
    log = WalletAccessLogService.create_log(
        wallet_id=uuid.uuid4(),
        action=WalletAccessLog.Action.ACCESS,
        outcome=WalletAccessLog.Outcome.SUCCESS,
        requires_additional_verification=True,
        verification_reference="verification-001",
    )

    assert log.verification_reference == "verification-001"

def test_create_log_converts_integrity_error_to_validation_error(
    self,
) -> None:
    with patch.object(
        WalletAccessLog,
        "save",
        side_effect=IntegrityError("constraint violation"),
    ):
        with pytest.raises(ValidationError, match="database constraints"):
            WalletAccessLogService.create_log(
                wallet_id=uuid.uuid4(),
                action=WalletAccessLog.Action.VIEW,
                outcome=WalletAccessLog.Outcome.SUCCESS,
            )

    assert WalletAccessLog.objects.count() == 0

def test_service_does_not_expose_update_or_delete_operations(self) -> None:
    assert not hasattr(WalletAccessLogService, "update_log")
    assert not hasattr(WalletAccessLogService, "delete_log")

class TestWalletAccessLogServiceRetrieval:
def test_get_queryset_returns_ordered_queryset(self) -> None:
older = _create_log(occurred_at=timezone.now() - timedelta(minutes=2))
newer = _create_log(occurred_at=timezone.now())

Code
    queryset = WalletAccessLogService.get_queryset()

    assert isinstance(queryset, QuerySet)
    assert list(queryset[:2]) == [newer, older]

def test_get_by_id_returns_matching_record(self) -> None:
    log = _create_log()

    assert WalletAccessLogService.get_by_id(log.pk) == log

def test_get_by_id_returns_none_for_missing_record(self) -> None:
    assert WalletAccessLogService.get_by_id(uuid.uuid4()) is None

@pytest.mark.parametrize(
    ("service_method", "field_name", "value"),
    [
        ("get_by_wallet", "wallet_id", uuid.uuid4()),
        ("get_by_actor", "actor_id", uuid.uuid4()),
        ("get_by_actor_reference", "actor_reference", "actor-ref-001"),
        ("get_by_actor_type", "actor_type", WalletAccessLog.ActorType.SERVICE),
        ("get_by_action", "action", WalletAccessLog.Action.TRANSFER),
        ("get_by_outcome", "outcome", WalletAccessLog.Outcome.DENIED),
        (
            "get_by_access_method",
            "access_method",
            WalletAccessLog.AccessMethod.API,
        ),
        ("get_by_policy", "access_policy_id", uuid.uuid4()),
        ("get_by_assignment", "access_assignment_id", uuid.uuid4()),
        ("get_by_session", "session_reference", "session-001"),
        ("get_by_request", "request_id", "request-001"),
        ("get_by_ip_address", "ip_address", "192.0.2.10"),
        ("get_by_device", "device_reference", "device-001"),
        ("get_by_reason_code", "reason_code", "ACCESS_DENIED"),
        ("get_by_verification_reference", "verification_reference", "verify-001"),
        ("get_by_response_status", "response_status_code", 403),
        ("get_by_http_method", "http_method", "PATCH"),
        ("get_by_endpoint", "endpoint", "/api/wallets/"),
    ],
)
def test_exact_retrieval_methods(
    self,
    service_method: str,
    field_name: str,
    value: object,
) -> None:
    log = _create_log(**{field_name: value})
    method = getattr(WalletAccessLogService, service_method)

    assert _ids(method(value)) == {log.pk}

def test_get_by_http_method_is_case_insensitive(self) -> None:
    log = _create_log(http_method="POST")

    assert _ids(WalletAccessLogService.get_by_http_method("post")) == {
        log.pk
    }

def test_get_by_wallet_does_not_return_other_wallet_records(self) -> None:
    wallet_id = uuid.uuid4()
    matching = _create_log(wallet_id=wallet_id)
    _create_log(wallet_id=uuid.uuid4())

    assert _ids(WalletAccessLogService.get_by_wallet(wallet_id)) == {
        matching.pk
    }

def test_get_by_actor_does_not_return_other_actor_records(self) -> None:
    actor_id = uuid.uuid4()
    matching = _create_log(actor_id=actor_id)
    _create_log(actor_id=uuid.uuid4())

    assert _ids(WalletAccessLogService.get_by_actor(actor_id)) == {
        matching.pk
    }

class TestWalletAccessLogServiceOutcomeQueries:
def test_security_relevant_returns_all_security_outcomes(self) -> None:
security_logs = [
_create_log(outcome=WalletAccessLog.Outcome.DENIED),
_create_log(outcome=WalletAccessLog.Outcome.FAILED),
_create_log(
outcome=WalletAccessLog.Outcome.CHALLENGE_REQUIRED,
requires_additional_verification=True,
verification_method="TOTP",
),
_create_log(outcome=WalletAccessLog.Outcome.BLOCKED),
]
successful = _create_log(outcome=WalletAccessLog.Outcome.SUCCESS)

Code
    assert _ids(WalletAccessLogService.get_security_relevant()) == {
        log.pk for log in security_logs
    }
    assert successful.pk not in _ids(
        WalletAccessLogService.get_security_relevant()
    )

@pytest.mark.parametrize(
    ("method_name", "outcome"),
    [
        ("get_successful", WalletAccessLog.Outcome.SUCCESS),
        ("get_denied", WalletAccessLog.Outcome.DENIED),
        ("get_failed", WalletAccessLog.Outcome.FAILED),
        ("get_blocked", WalletAccessLog.Outcome.BLOCKED),
        (
            "get_challenge_required",
            WalletAccessLog.Outcome.CHALLENGE_REQUIRED,
        ),
    ],
)
def test_outcome_specific_retrieval_methods(
    self,
    method_name: str,
    outcome: str,
) -> None:
    attributes: dict[str, object] = {"outcome": outcome}
    if outcome == WalletAccessLog.Outcome.CHALLENGE_REQUIRED:
        attributes.update(
            requires_additional_verification=True,
            verification_method="TOTP",
        )

    matching = _create_log(**attributes)
    _create_log(outcome=WalletAccessLog.Outcome.SUCCESS)

    method = getattr(WalletAccessLogService, method_name)

    assert _ids(method()) == {matching.pk}

def test_get_requiring_additional_verification_without_method_filter(
    self,
) -> None:
    first = _create_log(
        requires_additional_verification=True,
        verification_method="TOTP",
    )
    second = _create_log(
        requires_additional_verification=True,
        verification_reference="verification-002",
    )
    _create_log(requires_additional_verification=False)

    assert _ids(
        WalletAccessLogService.get_requiring_additional_verification()
    ) == {first.pk, second.pk}

def test_get_requiring_additional_verification_filters_by_method(
    self,
) -> None:
    matching = _create_log(
        requires_additional_verification=True,
        verification_method="TOTP",
    )
    _create_log(
        requires_additional_verification=True,
        verification_method="SMS",
    )

    assert _ids(
        WalletAccessLogService.get_requiring_additional_verification(
            verification_method="TOTP",
        )
    ) == {matching.pk}

def test_get_anonymous_events_returns_only_anonymous_records(self) -> None:
    anonymous = _create_log(
        actor_id=None,
        actor_type=WalletAccessLog.ActorType.ANONYMOUS,
    )
    _create_log(actor_type=WalletAccessLog.ActorType.USER)

    assert _ids(WalletAccessLogService.get_anonymous_events()) == {
        anonymous.pk
    }

class TestWalletAccessLogServiceTimeQueries:
def test_get_in_time_range_includes_boundary_events(self) -> None:
start = timezone.now() - timedelta(hours=1)
end = timezone.now()
at_start = _create_log(occurred_at=start)
at_end = _create_log(occurred_at=end)
outside = _create_log(occurred_at=start - timedelta(seconds=1))

Code
    assert _ids(
        WalletAccessLogService.get_in_time_range(start, end)
    ) == {at_start.pk, at_end.pk}
    assert outside.pk not in _ids(
        WalletAccessLogService.get_in_time_range(start, end)
    )

def test_get_in_time_range_rejects_reversed_range(self) -> None:
    start = timezone.now()
    end = start - timedelta(seconds=1)

    with pytest.raises(ValueError, match="start datetime"):
        WalletAccessLogService.get_in_time_range(start, end)

def test_get_since_includes_start_boundary(self) -> None:
    start = timezone.now()
    matching = _create_log(occurred_at=start)
    _create_log(occurred_at=start - timedelta(seconds=1))

    assert _ids(WalletAccessLogService.get_since(start)) == {
        matching.pk
    }

def test_get_until_includes_end_boundary(self) -> None:
    end = timezone.now()
    matching = _create_log(occurred_at=end)
    _create_log(occurred_at=end + timedelta(seconds=1))

    assert _ids(WalletAccessLogService.get_until(end)) == {
        matching.pk
    }

def test_get_recent_returns_limited_newest_records(self) -> None:
    now = timezone.now()
    oldest = _create_log(occurred_at=now - timedelta(minutes=3))
    middle = _create_log(occurred_at=now - timedelta(minutes=2))
    newest = _create_log(occurred_at=now - timedelta(minutes=1))

    result = list(WalletAccessLogService.get_recent(limit=2))

    assert result == [newest, middle]
    assert oldest not in result

def test_get_recent_rejects_non_positive_limit(self) -> None:
    for limit in (0, -1):
        with pytest.raises(ValueError, match="greater than zero"):
            WalletAccessLogService.get_recent(limit=limit)

def test_get_recent_for_wallet_limits_and_scopes_records(self) -> None:
    wallet_id = uuid.uuid4()
    now = timezone.now()
    older = _create_log(
        wallet_id=wallet_id,
        occurred_at=now - timedelta(minutes=2),
    )
    newer = _create_log(
        wallet_id=wallet_id,
        occurred_at=now - timedelta(minutes=1),
    )
    _create_log(wallet_id=uuid.uuid4(), occurred_at=now)

    assert list(
        WalletAccessLogService.get_recent_for_wallet(wallet_id, limit=1)
    ) == [newer]
    assert older.pk not in _ids(
        WalletAccessLogService.get_recent_for_wallet(wallet_id, limit=1)
    )

def test_get_recent_for_wallet_rejects_invalid_limit(self) -> None:
    with pytest.raises(ValueError, match="greater than zero"):
        WalletAccessLogService.get_recent_for_wallet(
            uuid.uuid4(),
            limit=0,
        )

def test_get_recent_for_actor_limits_and_scopes_records(self) -> None:
    actor_id = uuid.uuid4()
    now = timezone.now()
    older = _create_log(
        actor_id=actor_id,
        occurred_at=now - timedelta(minutes=2),
    )
    newer = _create_log(
        actor_id=actor_id,
        occurred_at=now - timedelta(minutes=1),
    )
    _create_log(actor_id=uuid.uuid4(), occurred_at=now)

    result = WalletAccessLogService.get_recent_for_actor(
        actor_id,
        limit=1,
    )

    assert list(result) == [newer]
    assert older.pk not in _ids(result)

def test_get_recent_for_actor_rejects_invalid_limit(self) -> None:
    with pytest.raises(ValueError, match="greater than zero"):
        WalletAccessLogService.get_recent_for_actor(
            uuid.uuid4(),
            limit=-1,
        )

class TestWalletAccessLogServiceFilteringAndSearch:
def test_filter_logs_applies_all_supported_filters(self) -> None:
wallet_id = uuid.uuid4()
actor_id = uuid.uuid4()
policy_id = uuid.uuid4()
assignment_id = uuid.uuid4()
occurred_at = timezone.now()

Code
    matching = _create_log(
        wallet_id=wallet_id,
        actor_id=actor_id,
        actor_type=WalletAccessLog.ActorType.USER,
        actor_reference="customer-001",
        action=WalletAccessLog.Action.ACCESS,
        outcome=WalletAccessLog.Outcome.SUCCESS,
        access_method=WalletAccessLog.AccessMethod.API,
        access_policy_id=policy_id,
        access_assignment_id=assignment_id,
        session_reference="session-001",
        request_id="request-001",
        ip_address="192.0.2.10",
        device_reference="device-001",
        reason_code="VERIFIED",
        response_status_code=200,
        requires_additional_verification=True,
        verification_method="TOTP",
        occurred_at=occurred_at,
    )
    _create_log(wallet_id=wallet_id, actor_id=actor_id)

    result = WalletAccessLogService.filter_logs(
        wallet_id=wallet_id,
        actor_id=actor_id,
        actor_type=WalletAccessLog.ActorType.USER,
        actor_reference="customer-001",
        action=WalletAccessLog.Action.ACCESS,
        outcome=WalletAccessLog.Outcome.SUCCESS,
        access_method=WalletAccessLog.AccessMethod.API,
        access_policy_id=policy_id,
        access_assignment_id=assignment_id,
        session_reference="session-001",
        request_id="request-001",
        ip_address="192.0.2.10",
        device_reference="device-001",
        reason_code="VERIFIED",
        response_status_code=200,
        requires_additional_verification=True,
        verification_method="TOTP",
        start=occurred_at,
        end=occurred_at,
    )

    assert _ids(result) == {matching.pk}

def test_filter_logs_can_filter_false_boolean_values(self) -> None:
    matching = _create_log(requires_additional_verification=False)
    _create_log(
        requires_additional_verification=True,
        verification_method="SMS",
    )

    assert _ids(
        WalletAccessLogService.filter_logs(
            requires_additional_verification=False,
        )
    ) == {matching.pk}

def test_filter_logs_rejects_reversed_time_range(self) -> None:
    start = timezone.now()
    end = start - timedelta(seconds=1)

    with pytest.raises(ValueError, match="start datetime"):
        WalletAccessLogService.filter_logs(start=start, end=end)

@pytest.mark.parametrize(
    "field_name",
    [
        "actor_reference",
        "session_reference",
        "request_id",
        "device_reference",
        "endpoint",
        "reason_code",
        "reason",
        "user_agent",
        "verification_reference",
    ],
)
def test_search_matches_supported_text_fields(
    self,
    field_name: str,
) -> None:
    log = _create_log(**{field_name: "unique-search-token-123"})
    _create_log(**{field_name: "unrelated-value"})

    assert _ids(
        WalletAccessLogService.search("unique-search-token-123")
    ) == {log.pk}

def test_search_is_case_insensitive(self) -> None:
    log = _create_log(reason="Unusual Wallet Access Pattern")

    assert _ids(
        WalletAccessLogService.search("unusual wallet access")
    ) == {log.pk}

@pytest.mark.parametrize("search_term", ["", " ", "\t", "\n"])
def test_search_returns_empty_queryset_for_blank_term(
    self,
    search_term: str,
) -> None:
    _create_log(reason="some event")

    result = WalletAccessLogService.search(search_term)

    assert isinstance(result, QuerySet)
    assert result.count() == 0

class TestWalletAccessLogServiceReporting:
def test_get_wallet_activity_summary_counts_each_outcome(self) -> None:
wallet_id = uuid.uuid4()

Code
    _create_log(wallet_id=wallet_id, outcome=WalletAccessLog.Outcome.SUCCESS)
    _create_log(wallet_id=wallet_id, outcome=WalletAccessLog.Outcome.SUCCESS)
    _create_log(wallet_id=wallet_id, outcome=WalletAccessLog.Outcome.DENIED)
    _create_log(wallet_id=wallet_id, outcome=WalletAccessLog.Outcome.FAILED)
    _create_log(wallet_id=wallet_id, outcome=WalletAccessLog.Outcome.BLOCKED)
    _create_log(
        wallet_id=wallet_id,
        outcome=WalletAccessLog.Outcome.CHALLENGE_REQUIRED,
        requires_additional_verification=True,
        verification_method="TOTP",
    )
    _create_log(wallet_id=uuid.uuid4())

    assert WalletAccessLogService.get_wallet_activity_summary(
        wallet_id
    ) == {
        "total": 6,
        "successful": 2,
        "denied": 1,
        "failed": 1,
        "blocked": 1,
        "challenge_required": 1,
    }

def test_get_wallet_activity_summary_returns_zero_counts_for_empty_wallet(
    self,
) -> None:
    assert WalletAccessLogService.get_wallet_activity_summary(
        uuid.uuid4()
    ) == {
        "total": 0,
        "successful": 0,
        "denied": 0,
        "failed": 0,
        "blocked": 0,
        "challenge_required": 0,
    }

def test_get_outcome_counts_groups_records_and_applies_filters(
    self,
) -> None:
    wallet_id = uuid.uuid4()
    actor_id = uuid.uuid4()

    _create_log(
        wallet_id=wallet_id,
        actor_id=actor_id,
        outcome=WalletAccessLog.Outcome.SUCCESS,
    )
    _create_log(
        wallet_id=wallet_id,
        actor_id=actor_id,
        outcome=WalletAccessLog.Outcome.SUCCESS,
    )
    _create_log(
        wallet_id=wallet_id,
        actor_id=actor_id,
        outcome=WalletAccessLog.Outcome.DENIED,
    )
    _create_log(
        wallet_id=uuid.uuid4(),
        outcome=WalletAccessLog.Outcome.FAILED,
    )

    result = {
        row["outcome"]: row["total"]
        for row in WalletAccessLogService.get_outcome_counts(
            wallet_id=wallet_id,
            actor_id=actor_id,
        )
    }

    assert result == {
        WalletAccessLog.Outcome.DENIED: 1,
        WalletAccessLog.Outcome.SUCCESS: 2,
    }

def test_get_action_counts_groups_records(self) -> None:
    wallet_id = uuid.uuid4()
    actor_id = uuid.uuid4()

    _create_log(
        wallet_id=wallet_id,
        actor_id=actor_id,
        action=WalletAccessLog.Action.VIEW,
    )
    _create_log(
        wallet_id=wallet_id,
        actor_id=actor_id,
        action=WalletAccessLog.Action.VIEW,
    )
    _create_log(
        wallet_id=wallet_id,
        actor_id=actor_id,
        action=WalletAccessLog.Action.TRANSFER,
    )
    _create_log(
        wallet_id=uuid.uuid4(),
        action=WalletAccessLog.Action.DELETE,
    )

    result = {
        row["action"]: row["total"]
        for row in WalletAccessLogService.get_action_counts(
            wallet_id=wallet_id,
            actor_id=actor_id,
        )
    }

    assert result == {
        WalletAccessLog.Action.TRANSFER: 1,
        WalletAccessLog.Action.VIEW: 2,
    }

def test_get_access_method_counts_groups_records(self) -> None:
    wallet_id = uuid.uuid4()

    _create_log(
        wallet_id=wallet_id,
        access_method=WalletAccessLog.AccessMethod.WEB,
    )
    _create_log(
        wallet_id=wallet_id,
        access_method=WalletAccessLog.AccessMethod.WEB,
    )
    _create_log(
        wallet_id=wallet_id,
        access_method=WalletAccessLog.AccessMethod.API,
    )
    _create_log(
        wallet_id=uuid.uuid4(),
        access_method=WalletAccessLog.AccessMethod.MOBILE,
    )

    result = {
        row["access_method"]: row["total"]
        for row in WalletAccessLogService.get_access_method_counts(
            wallet_id=wallet_id,
        )
    }

    assert result == {
        WalletAccessLog.AccessMethod.API: 1,
        WalletAccessLog.AccessMethod.WEB: 2,
    }

def test_get_actor_type_counts_groups_records(self) -> None:
    wallet_id = uuid.uuid4()

    _create_log(
        wallet_id=wallet_id,
        actor_type=WalletAccessLog.ActorType.USER,
    )
    _create_log(
        wallet_id=wallet_id,
        actor_type=WalletAccessLog.ActorType.USER,
    )
    _create_log(
        wallet_id=wallet_id,
        actor_type=WalletAccessLog.ActorType.SERVICE,
    )

    result = {
        row["actor_type"]: row["total"]
        for row in WalletAccessLogService.get_actor_type_counts(
            wallet_id=wallet_id,
        )
    }

    assert result == {
        WalletAccessLog.ActorType.SERVICE: 1,
        WalletAccessLog.ActorType.USER: 2,
    }

def test_distinct_actor_ids_excludes_null_and_duplicates(self) -> None:
    wallet_id = uuid.uuid4()
    actor_id = uuid.uuid4()
    other_actor_id = uuid.uuid4()

    _create_log(wallet_id=wallet_id, actor_id=actor_id)
    _create_log(wallet_id=wallet_id, actor_id=actor_id)
    _create_log(wallet_id=wallet_id, actor_id=other_actor_id)
    _create_log(
        wallet_id=wallet_id,
        actor_id=None,
        actor_type=WalletAccessLog.ActorType.ANONYMOUS,
    )
    _create_log(wallet_id=uuid.uuid4(), actor_id=uuid.uuid4())

    result = set(
        WalletAccessLogService.get_distinct_actor_ids(
            wallet_id=wallet_id,
        )
    )

    assert result == {actor_id, other_actor_id}

def test_distinct_ip_addresses_excludes_null_and_duplicates(self) -> None:
    wallet_id = uuid.uuid4()

    _create_log(wallet_id=wallet_id, ip_address="192.0.2.10")
    _create_log(wallet_id=wallet_id, ip_address="192.0.2.10")
    _create_log(wallet_id=wallet_id, ip_address="198.51.100.20")
    _create_log(wallet_id=wallet_id, ip_address=None)
    _create_log(wallet_id=uuid.uuid4(), ip_address="203.0.113.10")

    result = set(
        WalletAccessLogService.get_distinct_ip_addresses(
            wallet_id=wallet_id,
        )
    )

    assert result == {"192.0.2.10", "198.51.100.20"}

def test_distinct_actor_ids_and_ips_support_time_filters(self) -> None:
    wallet_id = uuid.uuid4()
    start = timezone.now()
    included_actor = uuid.uuid4()
    excluded_actor = uuid.uuid4()

    _create_log(
        wallet_id=wallet_id,
        actor_id=included_actor,
        ip_address="192.0.2.10",
        occurred_at=start,
    )
    _create_log(
        wallet_id=wallet_id,
        actor_id=excluded_actor,
        ip_address="198.51.100.20",
        occurred_at=start - timedelta(days=1),
    )

    assert set(
        WalletAccessLogService.get_distinct_actor_ids(
            wallet_id=wallet_id,
            start=start,
        )
    ) == {included_actor}
    assert set(
        WalletAccessLogService.get_distinct_ip_addresses(
            wallet_id=wallet_id,
            start=start,
        )
    ) == {"192.0.2.10"}

def test_get_suspicious_activity_scopes_by_wallet_actor_and_time(
    self,
) -> None:
    wallet_id = uuid.uuid4()
    actor_id = uuid.uuid4()
    start = timezone.now()

    matching = _create_log(
        wallet_id=wallet_id,
        actor_id=actor_id,
        outcome=WalletAccessLog.Outcome.DENIED,
        occurred_at=start,
    )
    _create_log(
        wallet_id=wallet_id,
        actor_id=actor_id,
        outcome=WalletAccessLog.Outcome.SUCCESS,
        occurred_at=start,
    )
    _create_log(
        wallet_id=wallet_id,
        actor_id=uuid.uuid4(),
        outcome=WalletAccessLog.Outcome.BLOCKED,
        occurred_at=start,
    )
    _create_log(
        wallet_id=wallet_id,
        actor_id=actor_id,
        outcome=WalletAccessLog.Outcome.FAILED,
        occurred_at=start - timedelta(days=1),
    )

    result = WalletAccessLogService.get_suspicious_activity(
        wallet_id=wallet_id,
        actor_id=actor_id,
        start=start,
    )

    assert _ids(result) == {matching.pk}

def test_get_by_metadata_value_searches_request_metadata(self) -> None:
    matching = _create_log(
        request_metadata={"source": "mobile", "version": 2},
    )
    _create_log(request_metadata={"source": "web"})

    assert _ids(
        WalletAccessLogService.get_by_metadata_value(
            field="request_metadata",
            key="source",
            value="mobile",
        )
    ) == {matching.pk}

def test_get_by_metadata_value_searches_event_metadata(self) -> None:
    matching = _create_log(
        event_metadata={"risk_level": "high"},
    )
    _create_log(event_metadata={"risk_level": "low"})

    assert _ids(
        WalletAccessLogService.get_by_metadata_value(
            field="event_metadata",
            key="risk_level",
            value="high",
        )
    ) == {matching.pk}

def test_get_by_metadata_value_rejects_unsupported_field(self) -> None:
    with pytest.raises(ValueError, match="request_metadata"):
        WalletAccessLogService.get_by_metadata_value(
            field="wallet_id",
            key="id",
            value="anything",
        )

class TestWalletAccessLogServiceExportAndSecurityReview:
def test_get_queryset_for_export_filters_records(self) -> None:
wallet_id = uuid.uuid4()
actor_id = uuid.uuid4()
matching = _create_log(
wallet_id=wallet_id,
actor_id=actor_id,
)
_create_log(wallet_id=uuid.uuid4(), actor_id=actor_id)

Code
    result = WalletAccessLogService.get_queryset_for_export(
        wallet_id=wallet_id,
        actor_id=actor_id,
    )

    assert _ids(result) == {matching.pk}

def test_get_queryset_for_export_limits_selected_fields(self) -> None:
    wallet_id = uuid.uuid4()
    log = _create_log(
        wallet_id=wallet_id,
        request_metadata={"sensitive": "not-selected"},
        event_metadata={"details": "not-selected"},
        user_agent="Example user agent",
    )

    result = WalletAccessLogService.get_queryset_for_export(
        wallet_id=wallet_id,
    )
    exported = result.get(pk=log.pk)
    selected_fields, is_deferred = exported.get_deferred_fields(), True

    assert is_deferred
    assert "request_metadata" in selected_fields
    assert "event_metadata" in selected_fields
    assert "user_agent" in selected_fields
    assert "wallet_id" not in selected_fields
    assert "outcome" not in selected_fields
    assert "id" not in selected_fields

def test_get_events_for_security_review_returns_recent_security_events(
    self,
) -> None:
    now = timezone.now()
    older = _create_log(
        outcome=WalletAccessLog.Outcome.DENIED,
        occurred_at=now - timedelta(minutes=3),
    )
    middle = _create_log(
        outcome=WalletAccessLog.Outcome.FAILED,
        occurred_at=now - timedelta(minutes=2),
    )
    newest = _create_log(
        outcome=WalletAccessLog.Outcome.BLOCKED,
        occurred_at=now - timedelta(minutes=1),
    )
    _create_log(
        outcome=WalletAccessLog.Outcome.SUCCESS,
        occurred_at=now,
    )

    result = list(
        WalletAccessLogService.get_events_for_security_review(limit=2)
    )

    assert result == [newest, middle]
    assert older not in result

def test_get_events_for_security_review_applies_time_range(self) -> None:
    start = timezone.now()
    matching = _create_log(
        outcome=WalletAccessLog.Outcome.DENIED,
        occurred_at=start,
    )
    _create_log(
        outcome=WalletAccessLog.Outcome.BLOCKED,
        occurred_at=start - timedelta(seconds=1),
    )
    _create_log(
        outcome=WalletAccessLog.Outcome.FAILED,
        occurred_at=start + timedelta(seconds=1),
    )

    result = WalletAccessLogService.get_events_for_security_review(
        start=start,
        end=start,
    )

    assert _ids(result) == {matching.pk}

def test_get_events_for_security_review_rejects_invalid_limit(
    self,
) -> None:
    for limit in (0, -1):
        with pytest.raises(ValueError, match="greater than zero"):
            WalletAccessLogService.get_events_for_security_review(
                limit=limit,
            )

def test_get_events_for_security_review_returns_queryset(self) -> None:
    _create_log(outcome=WalletAccessLog.Outcome.DENIED)

    result = WalletAccessLogService.get_events_for_security_review()

    assert isinstance(result, QuerySet)
    assert result.model is WalletAccessLog

class TestWalletAccessLogServiceSelectorDelegation:
def test_service_uses_configured_selector(self) -> None:
assert WalletAccessLogService.selector is not None
assert WalletAccessLogService.selector.name == (
"WalletAccessLogSelector"
)

Code
def test_recording_service_returns_persisted_record(self) -> None:
    log = WalletAccessLogService.record_access(
        wallet_id=uuid.uuid4(),
        action=WalletAccessLog.Action.EXPORT,
        outcome=WalletAccessLog.Outcome.DENIED,
        actor_type=WalletAccessLog.ActorType.ANONYMOUS,
        actor_id=None,
        reason_code="AUTH_REQUIRED",
        reason="Authentication is required.",
    )

    retrieved = WalletAccessLogService.get_by_id(log.pk)

    assert retrieved is not None
    assert retrieved.pk == log.pk
    assert retrieved.reason_code == "AUTH_REQUIRED"
    assert retrieved.reason == "Authentication is required."
    assert retrieved.actor_reference_value == (
        WalletAccessLog.ActorType.ANONYMOUS
    )