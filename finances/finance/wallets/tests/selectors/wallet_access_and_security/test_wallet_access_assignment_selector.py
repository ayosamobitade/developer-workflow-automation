from future import annotations

from datetime import timedelta
from decimal import Decimal
from uuid import UUID

import pytest
from django.core.exceptions import ObjectDoesNotExist
from django.utils import timezone

from core.finance.wallets.models.wallet_access_and_security.wallet_access_assignment import (
WalletAccessAssignment,
)
from core.finance.wallets.selectors.wallet_access_and_security.wallet_access_assignment_selector import (
WalletAccessAssignmentSelector,
)

pytestmark = pytest.mark.django_db

@pytest.fixture
def assignment_factory(wallet_factory, user_factory):
"""Create valid wallet access assignments with related test objects."""

Code
def create(**overrides):
    wallet = overrides.pop("wallet", None) or wallet_factory()
    user = overrides.pop("user", None) or user_factory()

    now = timezone.now()

    values = {
        "wallet": wallet,
        "user": user,
        "access_level": WalletAccessAssignment.AccessLevel.VIEW,
        "assignment_type": WalletAccessAssignment.AssignmentType.AUTHORIZED_USER,
        "grant_method": WalletAccessAssignment.GrantMethod.OTHER,
        "status": WalletAccessAssignment.Status.PENDING,
        "can_view_balance": True,
        "can_view_transactions": True,
        "starts_at": now - timedelta(days=1),
        "currency": "",
        "reason": "",
        "internal_notes": "",
        "external_reference": "",
    }
    values.update(overrides)

    status = values["status"]

    if status == WalletAccessAssignment.Status.ACTIVE:
        values.setdefault("activated_at", now - timedelta(hours=1))
    elif status == WalletAccessAssignment.Status.SUSPENDED:
        values.setdefault("suspended_at", now - timedelta(minutes=30))
    elif status == WalletAccessAssignment.Status.REVOKED:
        values.setdefault("revoked_at", now)

    return WalletAccessAssignment.objects.create(**values)

return create

def ids(queryset):
"""Return primary keys from a queryset."""
return set(queryset.values_list("pk", flat=True))

class TestWalletAccessAssignmentSelectorRetrieval:
def test_get_queryset_returns_all_assignments(self, assignment_factory):
first = assignment_factory()
second = assignment_factory()

Code
    assert ids(WalletAccessAssignmentSelector.get_queryset()) >= {
        first.pk,
        second.pk,
    }

def test_get_queryset_uses_select_related(self, assignment_factory):
    assignment_factory()

    queryset = WalletAccessAssignmentSelector.get_queryset()

    assert queryset.query.select_related

def test_get_by_id_returns_assignment(self, assignment_factory):
    assignment = assignment_factory()

    result = WalletAccessAssignmentSelector.get_by_id(assignment.pk)

    assert result == assignment

def test_get_by_id_accepts_string_uuid(self, assignment_factory):
    assignment = assignment_factory()

    result = WalletAccessAssignmentSelector.get_by_id(str(assignment.pk))

    assert result == assignment

def test_get_by_id_returns_none_for_missing_assignment(self):
    result = WalletAccessAssignmentSelector.get_by_id(UUID(int=0))

    assert result is None

def test_get_by_id_or_raise_returns_assignment(self, assignment_factory):
    assignment = assignment_factory()

    result = WalletAccessAssignmentSelector.get_by_id_or_raise(
        assignment.pk
    )

    assert result == assignment

def test_get_by_id_or_raise_raises_for_missing_assignment(self):
    with pytest.raises(ObjectDoesNotExist):
        WalletAccessAssignmentSelector.get_by_id_or_raise(UUID(int=0))

class TestWalletAccessAssignmentSelectorFiltering:
def test_filter_assignments_filters_by_wallet(self, assignment_factory):
assignment = assignment_factory()
other = assignment_factory()

Code
    result = WalletAccessAssignmentSelector.filter_assignments(
        wallet_id=assignment.wallet_id
    )

    assert ids(result) == {assignment.pk}
    assert other.pk not in ids(result)

def test_filter_assignments_filters_by_user(self, assignment_factory):
    assignment = assignment_factory()
    other = assignment_factory()

    result = WalletAccessAssignmentSelector.filter_assignments(
        user_id=assignment.user_id
    )

    assert ids(result) == {assignment.pk}
    assert other.pk not in ids(result)

def test_filter_assignments_filters_by_assigned_by(
    self,
    assignment_factory,
    user_factory,
):
    grantor = user_factory()
    assignment = assignment_factory(assigned_by=grantor)
    assignment_factory()

    result = WalletAccessAssignmentSelector.filter_assignments(
        assigned_by_id=grantor.pk
    )

    assert ids(result) == {assignment.pk}

def test_filter_assignments_filters_by_revoked_by(
    self,
    assignment_factory,
    user_factory,
):
    revoker = user_factory()
    assignment = assignment_factory(
        status=WalletAccessAssignment.Status.REVOKED,
        revoked_by=revoker,
    )
    assignment_factory()

    result = WalletAccessAssignmentSelector.filter_assignments(
        revoked_by_id=revoker.pk
    )

    assert ids(result) == {assignment.pk}

@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("access_level", WalletAccessAssignment.AccessLevel.VIEW),
        (
            "assignment_type",
            WalletAccessAssignment.AssignmentType.GUARDIAN,
        ),
        ("grant_method", WalletAccessAssignment.GrantMethod.INVITATION),
        ("status", WalletAccessAssignment.Status.PENDING),
        ("currency", "NGN"),
        ("external_reference", "external-filter-reference"),
    ],
)
def test_filter_assignments_filters_by_scalar_fields(
    self,
    assignment_factory,
    field,
    value,
):
    assignment = assignment_factory(**{field: value})
    assignment_factory()

    result = WalletAccessAssignmentSelector.filter_assignments(
        **{field: value}
    )

    assert ids(result) == {assignment.pk}

@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("requires_approval", True),
        ("requires_two_factor", True),
        ("can_view_balance", False),
        ("can_view_transactions", False),
        ("can_fund", False),
        ("can_withdraw", False),
        ("can_transfer", False),
        ("can_manage_beneficiaries", False),
        ("can_manage_settings", False),
        ("can_manage_access", False),
    ],
)
def test_filter_assignments_supports_explicit_boolean_filters(
    self,
    assignment_factory,
    field,
    value,
):
    assignment = assignment_factory(**{field: value})
    assignment_factory(**{field: not value})

    result = WalletAccessAssignmentSelector.filter_assignments(
        **{field: value}
    )

    assert ids(result) == {assignment.pk}

def test_filter_assignments_combines_multiple_filters(
    self,
    assignment_factory,
):
    assignment = assignment_factory(
        access_level=WalletAccessAssignment.AccessLevel.TRANSACT,
        status=WalletAccessAssignment.Status.ACTIVE,
        activated_at=timezone.now(),
        requires_two_factor=True,
    )
    assignment_factory(
        access_level=WalletAccessAssignment.AccessLevel.VIEW,
        status=WalletAccessAssignment.Status.PENDING,
    )

    result = WalletAccessAssignmentSelector.filter_assignments(
        access_level=WalletAccessAssignment.AccessLevel.TRANSACT,
        status=WalletAccessAssignment.Status.ACTIVE,
        requires_two_factor=True,
    )

    assert ids(result) == {assignment.pk}

class TestWalletAccessAssignmentSelectorRelationshipQueries:
def test_get_for_wallet(self, assignment_factory):
first = assignment_factory()
second = assignment_factory(wallet=first.wallet)
other = assignment_factory()

Code
    result = WalletAccessAssignmentSelector.get_for_wallet(
        first.wallet_id
    )

    assert ids(result) == {first.pk, second.pk}
    assert other.pk not in ids(result)

def test_get_for_user(self, assignment_factory):
    first = assignment_factory()
    second = assignment_factory(user=first.user)
    other = assignment_factory()

    result = WalletAccessAssignmentSelector.get_for_user(first.user_id)

    assert ids(result) == {first.pk, second.pk}
    assert other.pk not in ids(result)

def test_get_for_wallet_and_user(self, assignment_factory):
    assignment = assignment_factory()

    result = WalletAccessAssignmentSelector.get_for_wallet_and_user(
        assignment.wallet_id,
        assignment.user_id,
    )

    assert ids(result) == {assignment.pk}

def test_get_open_for_wallet_and_user_returns_open_statuses(
    self,
    assignment_factory,
):
    wallet = assignment_factory().wallet

    pending = assignment_factory(wallet=wallet)
    active = assignment_factory(
        wallet=wallet,
        status=WalletAccessAssignment.Status.ACTIVE,
    )
    suspended = assignment_factory(
        wallet=wallet,
        status=WalletAccessAssignment.Status.SUSPENDED,
    )

    result_ids = set()

    for assignment in (pending, active, suspended):
        result_ids.update(
            ids(
                WalletAccessAssignmentSelector.get_open_for_wallet_and_user(
                    assignment.wallet_id,
                    assignment.user_id,
                )
            )
        )

    assert result_ids == {
        pending.pk,
        active.pk,
        suspended.pk,
    }

def test_get_open_for_wallet_and_user_excludes_closed_statuses(
    self,
    assignment_factory,
):
    revoked = assignment_factory(
        status=WalletAccessAssignment.Status.REVOKED,
    )

    result = WalletAccessAssignmentSelector.get_open_for_wallet_and_user(
        revoked.wallet_id,
        revoked.user_id,
    )

    assert not result.exists()

class TestWalletAccessAssignmentSelectorLifecycleQueries:
@pytest.mark.parametrize(
("method_name", "status"),
[
("get_active_for_wallet", WalletAccessAssignment.Status.ACTIVE),
("get_pending_for_wallet", WalletAccessAssignment.Status.PENDING),
(
"get_suspended_for_wallet",
WalletAccessAssignment.Status.SUSPENDED,
),
("get_revoked_for_wallet", WalletAccessAssignment.Status.REVOKED),
("get_expired_for_wallet", WalletAccessAssignment.Status.EXPIRED),
],
)
def test_wallet_lifecycle_queries_filter_by_status(
self,
assignment_factory,
method_name,
status,
):
assignment = assignment_factory(status=status)
assignment_factory(wallet=assignment.wallet)

Code
    method = getattr(WalletAccessAssignmentSelector, method_name)
    result = method(assignment.wallet_id)

    assert ids(result) == {assignment.pk}

def test_get_active_for_user(self, assignment_factory):
    assignment = assignment_factory(
        status=WalletAccessAssignment.Status.ACTIVE,
    )
    assignment_factory(user=assignment.user)

    result = WalletAccessAssignmentSelector.get_active_for_user(
        assignment.user_id
    )

    assert ids(result) == {assignment.pk}

def test_get_by_access_level(self, assignment_factory):
    assignment = assignment_factory(
        access_level=WalletAccessAssignment.AccessLevel.TRANSACT,
    )
    assignment_factory(
        access_level=WalletAccessAssignment.AccessLevel.VIEW,
    )

    result = WalletAccessAssignmentSelector.get_by_access_level(
        WalletAccessAssignment.AccessLevel.TRANSACT
    )

    assert ids(result) == {assignment.pk}

def test_get_by_assignment_type(self, assignment_factory):
    assignment = assignment_factory(
        assignment_type=WalletAccessAssignment.AssignmentType.GUARDIAN,
    )
    assignment_factory()

    result = WalletAccessAssignmentSelector.get_by_assignment_type(
        WalletAccessAssignment.AssignmentType.GUARDIAN
    )

    assert ids(result) == {assignment.pk}

def test_get_by_grant_method(self, assignment_factory):
    assignment = assignment_factory(
        grant_method=WalletAccessAssignment.GrantMethod.INVITATION,
    )
    assignment_factory()

    result = WalletAccessAssignmentSelector.get_by_grant_method(
        WalletAccessAssignment.GrantMethod.INVITATION
    )

    assert ids(result) == {assignment.pk}

class TestWalletAccessAssignmentSelectorActorQueries:
def test_get_granted_by_user(
self,
assignment_factory,
user_factory,
):
grantor = user_factory()
assignment = assignment_factory(assigned_by=grantor)
assignment_factory()

Code
    result = WalletAccessAssignmentSelector.get_granted_by_user(
        grantor.pk
    )

    assert ids(result) == {assignment.pk}

def test_get_revoked_by_user(
    self,
    assignment_factory,
    user_factory,
):
    revoker = user_factory()
    assignment = assignment_factory(
        status=WalletAccessAssignment.Status.REVOKED,
        revoked_by=revoker,
    )
    assignment_factory()

    result = WalletAccessAssignmentSelector.get_revoked_by_user(
        revoker.pk
    )

    assert ids(result) == {assignment.pk}

class TestWalletAccessAssignmentSelectorEffectiveQueries:
def test_get_effective_for_wallet_includes_unexpired_active_assignment(
self,
assignment_factory,
):
now = timezone.now()
assignment = assignment_factory(
status=WalletAccessAssignment.Status.ACTIVE,
starts_at=now - timedelta(days=1),
expires_at=now + timedelta(days=1),
)

Code
    result = WalletAccessAssignmentSelector.get_effective_for_wallet(
        assignment.wallet_id,
        at=now,
    )

    assert ids(result) == {assignment.pk}

def test_get_effective_for_wallet_includes_unlimited_active_assignment(
    self,
    assignment_factory,
):
    now = timezone.now()
    assignment = assignment_factory(
        status=WalletAccessAssignment.Status.ACTIVE,
        starts_at=now - timedelta(days=1),
        expires_at=None,
    )

    result = WalletAccessAssignmentSelector.get_effective_for_wallet(
        assignment.wallet_id,
        at=now,
    )

    assert ids(result) == {assignment.pk}

def test_get_effective_for_wallet_excludes_not_yet_started_assignment(
    self,
    assignment_factory,
):
    now = timezone.now()
    assignment = assignment_factory(
        status=WalletAccessAssignment.Status.ACTIVE,
        starts_at=now + timedelta(hours=1),
    )

    result = WalletAccessAssignmentSelector.get_effective_for_wallet(
        assignment.wallet_id,
        at=now,
    )

    assert assignment.pk not in ids(result)

def test_get_effective_for_wallet_excludes_expired_assignment(
    self,
    assignment_factory,
):
    now = timezone.now()
    assignment = assignment_factory(
        status=WalletAccessAssignment.Status.ACTIVE,
        starts_at=now - timedelta(days=2),
        expires_at=now - timedelta(seconds=1),
    )

    result = WalletAccessAssignmentSelector.get_effective_for_wallet(
        assignment.wallet_id,
        at=now,
    )

    assert assignment.pk not in ids(result)

def test_get_effective_for_wallet_excludes_non_active_assignment(
    self,
    assignment_factory,
):
    now = timezone.now()
    assignment = assignment_factory(
        status=WalletAccessAssignment.Status.PENDING,
        starts_at=now - timedelta(days=1),
    )

    result = WalletAccessAssignmentSelector.get_effective_for_wallet(
        assignment.wallet_id,
        at=now,
    )

    assert assignment.pk not in ids(result)

def test_get_effective_for_wallet_excludes_assignment_at_expiry_boundary(
    self,
    assignment_factory,
):
    now = timezone.now()
    assignment = assignment_factory(
        status=WalletAccessAssignment.Status.ACTIVE,
        starts_at=now - timedelta(days=1),
        expires_at=now,
    )

    result = WalletAccessAssignmentSelector.get_effective_for_wallet(
        assignment.wallet_id,
        at=now,
    )

    assert assignment.pk not in ids(result)

def test_get_effective_for_user_returns_valid_active_assignments(
    self,
    assignment_factory,
):
    now = timezone.now()
    user = assignment_factory().user

    effective = assignment_factory(
        user=user,
        status=WalletAccessAssignment.Status.ACTIVE,
        starts_at=now - timedelta(days=1),
        expires_at=now + timedelta(days=1),
    )
    assignment_factory(
        user=user,
        status=WalletAccessAssignment.Status.ACTIVE,
        starts_at=now + timedelta(days=1),
    )

    result = WalletAccessAssignmentSelector.get_effective_for_user(
        user.pk,
        at=now,
    )

    assert ids(result) == {effective.pk}

class TestWalletAccessAssignmentSelectorTimeQueries:
def test_get_expiring_between_returns_assignments_in_interval(
self,
assignment_factory,
):
now = timezone.now()

Code
    inside = assignment_factory(
        expires_at=now + timedelta(hours=2),
    )
    assignment_factory(
        expires_at=now + timedelta(hours=5),
    )
    assignment_factory(expires_at=now - timedelta(hours=1))

    result = WalletAccessAssignmentSelector.get_expiring_between(
        now,
        now + timedelta(hours=3),
    )

    assert ids(result) == {inside.pk}

def test_get_expiring_between_excludes_revoked_and_expired(
    self,
    assignment_factory,
):
    now = timezone.now()

    revoked = assignment_factory(
        status=WalletAccessAssignment.Status.REVOKED,
        revoked_at=now,
        expires_at=now + timedelta(hours=1),
    )
    expired = assignment_factory(
        status=WalletAccessAssignment.Status.EXPIRED,
        expires_at=now + timedelta(hours=1),
    )
    eligible = assignment_factory(
        expires_at=now + timedelta(hours=1),
    )

    result = WalletAccessAssignmentSelector.get_expiring_between(
        now,
        now + timedelta(hours=2),
    )

    assert ids(result) == {eligible.pk}
    assert revoked.pk not in ids(result)
    assert expired.pk not in ids(result)

def test_get_expiring_between_rejects_invalid_interval(self):
    now = timezone.now()

    with pytest.raises(ValueError, match="end_at must be later"):
        WalletAccessAssignmentSelector.get_expiring_between(
            now,
            now,
        )

def test_get_expired_by_time_returns_non_revoked_expired_records(
    self,
    assignment_factory,
):
    now = timezone.now()

    expired_by_time = assignment_factory(
        expires_at=now - timedelta(seconds=1),
    )
    assignment_factory(
        expires_at=now + timedelta(days=1),
    )

    result = WalletAccessAssignmentSelector.get_expired_by_time(at=now)

    assert ids(result) == {expired_by_time.pk}

def test_get_expired_by_time_excludes_revoked_and_expired_statuses(
    self,
    assignment_factory,
):
    now = timezone.now()

    assignment_factory(
        status=WalletAccessAssignment.Status.REVOKED,
        revoked_at=now - timedelta(days=1),
        expires_at=now - timedelta(seconds=1),
    )
    assignment_factory(
        status=WalletAccessAssignment.Status.EXPIRED,
        expires_at=now - timedelta(seconds=1),
    )

    result = WalletAccessAssignmentSelector.get_expired_by_time(at=now)

    assert not result.exists()

def test_get_not_yet_started_returns_future_assignments(
    self,
    assignment_factory,
):
    now = timezone.now()

    future = assignment_factory(
        starts_at=now + timedelta(hours=1),
    )
    assignment_factory(
        starts_at=now - timedelta(hours=1),
    )

    result = WalletAccessAssignmentSelector.get_not_yet_started(at=now)

    assert ids(result) == {future.pk}

def test_get_not_yet_started_excludes_revoked_and_expired(
    self,
    assignment_factory,
):
    now = timezone.now()

    assignment_factory(
        status=WalletAccessAssignment.Status.REVOKED,
        revoked_at=now,
        starts_at=now + timedelta(hours=1),
    )
    assignment_factory(
        status=WalletAccessAssignment.Status.EXPIRED,
        starts_at=now + timedelta(hours=1),
    )

    result = WalletAccessAssignmentSelector.get_not_yet_started(at=now)

    assert not result.exists()

class TestWalletAccessAssignmentSelectorSecurityQueries:
def test_get_requiring_approval(self, assignment_factory):
required = assignment_factory(requires_approval=True)
assignment_factory(requires_approval=False)

Code
    result = WalletAccessAssignmentSelector.get_requiring_approval()

    assert ids(result) == {required.pk}

def test_get_requiring_approval_can_filter_by_wallet_and_user(
    self,
    assignment_factory,
):
    assignment = assignment_factory(requires_approval=True)
    assignment_factory(
        requires_approval=True,
        wallet=assignment.wallet,
    )

    result = WalletAccessAssignmentSelector.get_requiring_approval(
        wallet_id=assignment.wallet_id,
        user_id=assignment.user_id,
    )

    assert ids(result) == {assignment.pk}

def test_get_requiring_two_factor(self, assignment_factory):
    required = assignment_factory(requires_two_factor=True)
    assignment_factory(requires_two_factor=False)

    result = WalletAccessAssignmentSelector.get_requiring_two_factor()

    assert ids(result) == {required.pk}

def test_get_requiring_two_factor_can_filter_by_wallet_and_user(
    self,
    assignment_factory,
):
    assignment = assignment_factory(requires_two_factor=True)
    assignment_factory(
        requires_two_factor=True,
        wallet=assignment.wallet,
    )

    result = WalletAccessAssignmentSelector.get_requiring_two_factor(
        wallet_id=assignment.wallet_id,
        user_id=assignment.user_id,
    )

    assert ids(result) == {assignment.pk}

def test_get_with_transaction_permissions_returns_any_transaction_permission(
    self,
    assignment_factory,
):
    fund = assignment_factory(
        access_level=WalletAccessAssignment.AccessLevel.TRANSACT,
        can_fund=True,
    )
    withdraw = assignment_factory(
        access_level=WalletAccessAssignment.AccessLevel.TRANSACT,
        can_withdraw=True,
    )
    transfer = assignment_factory(
        access_level=WalletAccessAssignment.AccessLevel.TRANSACT,
        can_transfer=True,
    )
    assignment_factory()

    result = WalletAccessAssignmentSelector.get_with_transaction_permissions()

    assert ids(result) == {
        fund.pk,
        withdraw.pk,
        transfer.pk,
    }

def test_get_with_transaction_permissions_can_filter_by_wallet_and_user(
    self,
    assignment_factory,
):
    assignment = assignment_factory(
        access_level=WalletAccessAssignment.AccessLevel.TRANSACT,
        can_fund=True,
    )
    assignment_factory(
        access_level=WalletAccessAssignment.AccessLevel.TRANSACT,
        can_fund=True,
        wallet=assignment.wallet,
    )

    result = WalletAccessAssignmentSelector.get_with_transaction_permissions(
        wallet_id=assignment.wallet_id,
        user_id=assignment.user_id,
    )

    assert ids(result) == {assignment.pk}

def test_get_with_management_permissions_returns_any_management_permission(
    self,
    assignment_factory,
):
    beneficiary = assignment_factory(
        access_level=WalletAccessAssignment.AccessLevel.MANAGE,
        can_manage_beneficiaries=True,
    )
    settings_assignment = assignment_factory(
        access_level=WalletAccessAssignment.AccessLevel.MANAGE,
        can_manage_settings=True,
    )
    administrator = assignment_factory(
        access_level=WalletAccessAssignment.AccessLevel.ADMIN,
        can_manage_access=True,
    )
    assignment_factory()

    result = WalletAccessAssignmentSelector.get_with_management_permissions()

    assert ids(result) == {
        beneficiary.pk,
        settings_assignment.pk,
        administrator.pk,
    }

def test_get_with_management_permissions_can_filter_by_wallet_and_user(
    self,
    assignment_factory,
):
    assignment = assignment_factory(
        access_level=WalletAccessAssignment.AccessLevel.MANAGE,
        can_manage_settings=True,
    )
    assignment_factory(
        access_level=WalletAccessAssignment.AccessLevel.MANAGE,
        can_manage_settings=True,
        wallet=assignment.wallet,
    )

    result = WalletAccessAssignmentSelector.get_with_management_permissions(
        wallet_id=assignment.wallet_id,
        user_id=assignment.user_id,
    )

    assert ids(result) == {assignment.pk}

class TestWalletAccessAssignmentSelectorReferenceAndSearch:
def test_get_by_external_reference_returns_matching_assignment(
self,
assignment_factory,
):
assignment = assignment_factory(
external_reference="wallet-access-reference-001",
)

Code
    result = WalletAccessAssignmentSelector.get_by_external_reference(
        "wallet-access-reference-001"
    )

    assert result == assignment

def test_get_by_external_reference_returns_none_for_missing_reference(
    self,
):
    result = WalletAccessAssignmentSelector.get_by_external_reference(
        "missing-reference"
    )

    assert result is None

def test_get_by_external_reference_returns_none_for_empty_reference(self):
    assert (
        WalletAccessAssignmentSelector.get_by_external_reference("")
        is None
    )

@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("external_reference", "unique-search-reference"),
        ("reason", "guardian authorization request"),
        ("internal_notes", "security review completed"),
    ],
)
def test_search_matches_supported_text_fields(
    self,
    assignment_factory,
    field,
    value,
):
    assignment = assignment_factory(**{field: value})
    assignment_factory()

    result = WalletAccessAssignmentSelector.search(value)

    assert ids(result) == {assignment.pk}

def test_search_is_case_insensitive(self, assignment_factory):
    assignment = assignment_factory(
        reason="Emergency Wallet Access",
    )

    result = WalletAccessAssignmentSelector.search("emergency wallet")

    assert ids(result) == {assignment.pk}

def test_search_trims_query_whitespace(self, assignment_factory):
    assignment = assignment_factory(
        external_reference="trimmed-search-reference",
    )

    result = WalletAccessAssignmentSelector.search(
        "  trimmed-search-reference  "
    )

    assert ids(result) == {assignment.pk}

@pytest.mark.parametrize("query", ["", " ", "   ", None])
def test_search_returns_empty_queryset_for_blank_query(self, query):
    result = WalletAccessAssignmentSelector.search(query)

    assert not result.exists()

class TestWalletAccessAssignmentSelectorCountsAndExistence:
def test_count_for_wallet_returns_all_assignments(
self,
assignment_factory,
):
first = assignment_factory()
assignment_factory(wallet=first.wallet)
assignment_factory()

Code
    assert (
        WalletAccessAssignmentSelector.count_for_wallet(first.wallet_id)
        == 2
    )

def test_count_for_wallet_can_filter_by_status(
    self,
    assignment_factory,
):
    first = assignment_factory()
    assignment_factory(
        wallet=first.wallet,
        status=WalletAccessAssignment.Status.EXPIRED,
    )
    assignment_factory(wallet=first.wallet)

    assert (
        WalletAccessAssignmentSelector.count_for_wallet(
            first.wallet_id,
            status=WalletAccessAssignment.Status.PENDING,
        )
        == 2
    )

def test_count_for_user_returns_all_assignments(
    self,
    assignment_factory,
):
    first = assignment_factory()
    assignment_factory(user=first.user)
    assignment_factory()

    assert (
        WalletAccessAssignmentSelector.count_for_user(first.user_id) == 2
    )

def test_count_for_user_can_filter_by_status(
    self,
    assignment_factory,
):
    first = assignment_factory()
    assignment_factory(
        user=first.user,
        status=WalletAccessAssignment.Status.EXPIRED,
    )
    assignment_factory(user=first.user)

    assert (
        WalletAccessAssignmentSelector.count_for_user(
            first.user_id,
            status=WalletAccessAssignment.Status.PENDING,
        )
        == 2
    )

def test_exists_for_wallet_and_user_returns_true(
    self,
    assignment_factory,
):
    assignment = assignment_factory()

    assert WalletAccessAssignmentSelector.exists_for_wallet_and_user(
        assignment.wallet_id,
        assignment.user_id,
    )

def test_exists_for_wallet_and_user_returns_false(self, assignment_factory):
    assignment = assignment_factory()

    assert not WalletAccessAssignmentSelector.exists_for_wallet_and_user(
        assignment.wallet_id,
        UUID(int=0),
    )

@pytest.mark.parametrize(
    "status",
    [
        WalletAccessAssignment.Status.PENDING,
        WalletAccessAssignment.Status.ACTIVE,
        WalletAccessAssignment.Status.SUSPENDED,
    ],
)
def test_has_open_assignment_returns_true_for_open_statuses(
    self,
    assignment_factory,
    status,
):
    assignment_factory(status=status)
    assignment = WalletAccessAssignment.objects.latest("created_at")

    assert WalletAccessAssignmentSelector.has_open_assignment(
        assignment.wallet_id,
        assignment.user_id,
    )

@pytest.mark.parametrize(
    "status",
    [
        WalletAccessAssignment.Status.EXPIRED,
        WalletAccessAssignment.Status.REVOKED,
    ],
)
def test_has_open_assignment_returns_false_for_closed_statuses(
    self,
    assignment_factory,
    status,
):
    assignment = assignment_factory(status=status)

    assert not WalletAccessAssignmentSelector.has_open_assignment(
        assignment.wallet_id,
        assignment.user_id,
    )

class TestWalletAccessAssignmentSelectorLatestAndRecent:
def test_get_latest_for_wallet_returns_assignment(
self,
assignment_factory,
):
first = assignment_factory()
latest = assignment_factory(wallet=first.wallet)

Code
    result = WalletAccessAssignmentSelector.get_latest_for_wallet(
        first.wallet_id
    )

    assert result in (first, latest)
    assert result.wallet_id == first.wallet_id

def test_get_latest_for_wallet_returns_none_when_empty(
    self,
    wallet_factory,
):
    wallet = wallet_factory()

    assert (
        WalletAccessAssignmentSelector.get_latest_for_wallet(wallet.pk)
        is None
    )

def test_get_latest_for_wallet_and_user_returns_matching_assignment(
    self,
    assignment_factory,
):
    first = assignment_factory()
    latest = assignment_factory(
        wallet=first.wallet,
        user=first.user,
        status=WalletAccessAssignment.Status.EXPIRED,
    )

    result = WalletAccessAssignmentSelector.get_latest_for_wallet_and_user(
        first.wallet_id,
        first.user_id,
    )

    assert result in (first, latest)
    assert result.wallet_id == first.wallet_id
    assert result.user_id == first.user_id

def test_get_latest_for_wallet_and_user_returns_none_when_empty(
    self,
    assignment_factory,
):
    assignment = assignment_factory()

    result = WalletAccessAssignmentSelector.get_latest_for_wallet_and_user(
        assignment.wallet_id,
        UUID(int=0),
    )

    assert result is None

def test_get_recent_respects_limit(self, assignment_factory):
    assignments = [assignment_factory() for _ in range(3)]

    result = list(WalletAccessAssignmentSelector.get_recent(limit=2))

    assert len(result) == 2
    assert all(
        assignment.pk in {item.pk for item in assignments}
        for assignment in result
    )

def test_get_recent_defaults_to_twenty(self, assignment_factory):
    for _ in range(3):
        assignment_factory()

    result = WalletAccessAssignmentSelector.get_recent()

    assert result.count() == 3

def test_get_recent_zero_limit_returns_empty_queryset(
    self,
    assignment_factory,
):
    assignment_factory()

    result = WalletAccessAssignmentSelector.get_recent(limit=0)

    assert list(result) == []

def test_get_recent_rejects_negative_limit(self):
    with pytest.raises(ValueError, match="limit cannot be negative"):
        WalletAccessAssignmentSelector.get_recent(limit=-1)

def test_get_for_wallet_ordered_uses_newest_first(
    self,
    assignment_factory,
):
    first = assignment_factory()
    second = assignment_factory(wallet=first.wallet)

    result = list(
        WalletAccessAssignmentSelector.get_for_wallet_ordered(
            first.wallet_id
        )
    )

    assert len(result) == 2
    assert result == sorted(
        result,
        key=lambda item: (item.created_at, str(item.pk)),
        reverse=True,
    )
    assert {item.pk for item in result} == {first.pk, second.pk}

def test_get_for_user_ordered_uses_newest_first(
    self,
    assignment_factory,
):
    first = assignment_factory()
    second = assignment_factory(user=first.user)

    result = list(
        WalletAccessAssignmentSelector.get_for_user_ordered(
            first.user_id
        )
    )

    assert len(result) == 2
    assert result == sorted(
        result,
        key=lambda item: (item.created_at, str(item.pk)),
        reverse=True,
    )
    assert {item.pk for item in result} == {first.pk, second.pk}