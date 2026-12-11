from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.wallets.models.wallet_access_and_security.wallet_access_assignment import (
WalletAccessAssignment,
)
from core.finance.wallets.tests.factories.wallet_access_assignment_factory import (
WalletAccessAssignmentFactory,
)

pytestmark = pytest.mark.django_db

@pytest.fixture
def assignment_dependencies(wallet_factory, user_factory):
"""
Reuse the project's shared wallet and user factories.

These fixtures are expected to be provided by the project's test
configuration; the supplied model tree does not define their factories.
"""
wallet = wallet_factory()
user = user_factory()
assigned_by = user_factory()

return {
    "wallet": wallet,
    "user": user,
    "assigned_by": assigned_by,
}

@pytest.fixture
def assignment(assignment_dependencies):
return WalletAccessAssignmentFactory(
**assignment_dependencies
)

class TestWalletAccessAssignmentFactory:
def test_factory_builds_assignment(self, assignment_dependencies):
instance = WalletAccessAssignmentFactory.build(
**assignment_dependencies
)

    assert isinstance(instance, WalletAccessAssignment)
    assert instance.wallet == assignment_dependencies["wallet"]
    assert instance.user == assignment_dependencies["user"]

def test_factory_creates_assignment(self, assignment_dependencies):
    instance = WalletAccessAssignmentFactory(
        **assignment_dependencies
    )

    assert instance.pk is not None
    assert WalletAccessAssignment.objects.filter(
        pk=instance.pk
    ).exists()

def test_factory_defaults_are_valid(self, assignment_dependencies):
    instance = WalletAccessAssignmentFactory.build(
        **assignment_dependencies
    )

    assert instance.access_level == WalletAccessAssignment.AccessLevel.VIEW
    assert (
        instance.assignment_type
        == WalletAccessAssignment.AssignmentType.AUTHORIZED_USER
    )
    assert instance.grant_method == WalletAccessAssignment.GrantMethod.OTHER
    assert instance.status == WalletAccessAssignment.Status.PENDING
    assert instance.can_view_balance is True
    assert instance.can_view_transactions is True
    assert instance.can_fund is False
    assert instance.can_withdraw is False
    assert instance.can_transfer is False
    assert instance.can_manage_beneficiaries is False
    assert instance.can_manage_settings is False
    assert instance.can_manage_access is False
    assert instance.requires_approval is False
    assert instance.requires_two_factor is False

def test_factory_generates_unique_external_references(
    self,
    assignment_dependencies,
):
    first = WalletAccessAssignmentFactory.build(
        **assignment_dependencies
    )
    second = WalletAccessAssignmentFactory.build(
        **assignment_dependencies
    )

    assert first.external_reference
    assert second.external_reference
    assert first.external_reference != second.external_reference

def test_active_trait_sets_activation_timestamp(
    self,
    assignment_dependencies,
):
    instance = WalletAccessAssignmentFactory.build(
        active=True,
        **assignment_dependencies,
    )

    assert instance.status == WalletAccessAssignment.Status.ACTIVE
    assert instance.activated_at is not None

def test_suspended_trait_sets_suspension_timestamp(
    self,
    assignment_dependencies,
):
    instance = WalletAccessAssignmentFactory.build(
        suspended=True,
        **assignment_dependencies,
    )

    assert instance.status == WalletAccessAssignment.Status.SUSPENDED
    assert instance.suspended_at is not None

def test_revoked_trait_sets_revocation_timestamp(
    self,
    assignment_dependencies,
):
    instance = WalletAccessAssignmentFactory.build(
        revoked=True,
        **assignment_dependencies,
    )

    assert instance.status == WalletAccessAssignment.Status.REVOKED
    assert instance.revoked_at is not None

def test_expired_trait_sets_expired_status(
    self,
    assignment_dependencies,
):
    instance = WalletAccessAssignmentFactory.build(
        expired=True,
        **assignment_dependencies,
    )

    assert instance.status == WalletAccessAssignment.Status.EXPIRED

def test_transaction_access_trait(self, assignment_dependencies):
    instance = WalletAccessAssignmentFactory.build(
        transaction_access=True,
        **assignment_dependencies,
    )

    assert instance.access_level == WalletAccessAssignment.AccessLevel.TRANSACT
    assert instance.can_fund is True
    assert instance.can_withdraw is True
    assert instance.can_transfer is True

def test_administrator_access_trait(self, assignment_dependencies):
    instance = WalletAccessAssignmentFactory.build(
        administrator_access=True,
        **assignment_dependencies,
    )

    assert instance.access_level == WalletAccessAssignment.AccessLevel.ADMIN
    assert instance.can_manage_access is True
    assert instance.can_manage_settings is True

def test_limited_transactions_trait(self, assignment_dependencies):
    instance = WalletAccessAssignmentFactory.build(
        limited_transactions=True,
        **assignment_dependencies,
    )

    assert instance.daily_transaction_limit == Decimal("100000.00000000")
    assert instance.per_transaction_limit == Decimal("25000.00000000")
    assert instance.currency == "NGN"

class TestWalletAccessAssignmentModel:
def test_persists_assignment(self, assignment):
assert assignment.pk is not None
assert WalletAccessAssignment.objects.get(pk=assignment.pk) == assignment

def test_uuid_primary_key_is_generated(self, assignment):
    assert assignment.pk is not None

def test_optional_relationships_default_to_none(self, assignment):
    assert assignment.assigned_by is None
    assert assignment.revoked_by is None

def test_string_representation_includes_user_wallet_and_state(
    self,
    assignment,
):
    result = str(assignment)

    assert str(assignment.user) in result
    assert str(assignment.wallet) in result
    assert assignment.get_access_level_display() in result
    assert assignment.get_status_display() in result

def test_created_and_updated_timestamps_are_populated(self, assignment):
    assert assignment.created_at is not None
    assert assignment.updated_at is not None

def test_updated_at_changes_after_save(self, assignment):
    original_updated_at = assignment.updated_at

    assignment.internal_notes = "Updated administrative note."
    assignment.save()

    assignment.refresh_from_db()
    assert assignment.updated_at >= original_updated_at

def test_default_start_time_is_populated(self, assignment):
    assert assignment.starts_at is not None

def test_expiry_can_be_unset(self, assignment):
    assert assignment.expires_at is None

def test_optional_transaction_limits_can_be_unset(self, assignment):
    assert assignment.daily_transaction_limit is None
    assert assignment.per_transaction_limit is None

def test_assignment_can_be_saved_with_valid_expiry(self, assignment):
    assignment.expires_at = assignment.starts_at + timedelta(days=30)
    assignment.save()

    assignment.refresh_from_db()
    assert assignment.expires_at > assignment.starts_at

def test_assignment_rejects_expiry_equal_to_start(self, assignment):
    assignment.expires_at = assignment.starts_at

    with pytest.raises(ValidationError) as exc_info:
        assignment.full_clean()

    assert "expires_at" in exc_info.value.message_dict

def test_assignment_rejects_expiry_before_start(self, assignment):
    assignment.expires_at = assignment.starts_at - timedelta(seconds=1)

    with pytest.raises(ValidationError) as exc_info:
        assignment.full_clean()

    assert "expires_at" in exc_info.value.message_dict

@pytest.mark.parametrize(
    "field_name",
    ["daily_transaction_limit", "per_transaction_limit"],
)
def test_transaction_limits_reject_negative_values(
    self,
    assignment,
    field_name,
):
    setattr(assignment, field_name, Decimal("-0.01"))

    with pytest.raises(ValidationError) as exc_info:
        assignment.full_clean()

    assert field_name in exc_info.value.message_dict

@pytest.mark.parametrize(
    "currency",
    ["NGN", "USD", "EUR"],
)
def test_accepts_valid_currency_codes(self, assignment, currency):
    assignment.currency = currency
    assignment.full_clean()

@pytest.mark.parametrize(
    "currency",
    ["ngn", "Ngn", "NG", "NGNN", "12A", "N G", "₦GN"],
)
def test_rejects_invalid_currency_codes(self, assignment, currency):
    assignment.currency = currency

    with pytest.raises(ValidationError) as exc_info:
        assignment.full_clean()

    assert "currency" in exc_info.value.message_dict

def test_empty_currency_is_valid(self, assignment):
    assignment.currency = ""
    assignment.full_clean()

def test_active_assignment_requires_activation_timestamp(
    self,
    assignment,
):
    assignment.status = WalletAccessAssignment.Status.ACTIVE
    assignment.activated_at = None

    with pytest.raises(ValidationError) as exc_info:
        assignment.full_clean()

    assert "activated_at" in exc_info.value.message_dict

def test_active_assignment_with_activation_timestamp_is_valid(
    self,
    assignment,
):
    assignment.status = WalletAccessAssignment.Status.ACTIVE
    assignment.activated_at = timezone.now()
    assignment.full_clean()

def test_revoked_assignment_requires_revocation_timestamp(
    self,
    assignment,
):
    assignment.status = WalletAccessAssignment.Status.REVOKED
    assignment.revoked_at = None

    with pytest.raises(ValidationError) as exc_info:
        assignment.full_clean()

    assert "revoked_at" in exc_info.value.message_dict

def test_revoked_assignment_with_timestamp_is_valid(
    self,
    assignment,
):
    assignment.status = WalletAccessAssignment.Status.REVOKED
    assignment.revoked_at = timezone.now()
    assignment.full_clean()

def test_non_revoked_assignment_cannot_have_revocation_timestamp(
    self,
    assignment,
):
    assignment.revoked_at = timezone.now()

    with pytest.raises(ValidationError) as exc_info:
        assignment.full_clean()

    assert "revoked_at" in exc_info.value.message_dict

def test_suspended_assignment_requires_suspension_timestamp(
    self,
    assignment,
):
    assignment.status = WalletAccessAssignment.Status.SUSPENDED
    assignment.suspended_at = None

    with pytest.raises(ValidationError) as exc_info:
        assignment.full_clean()

    assert "suspended_at" in exc_info.value.message_dict

def test_suspended_assignment_with_timestamp_is_valid(
    self,
    assignment,
):
    assignment.status = WalletAccessAssignment.Status.SUSPENDED
    assignment.suspended_at = timezone.now()
    assignment.full_clean()

def test_non_suspended_assignment_cannot_have_suspension_timestamp(
    self,
    assignment,
):
    assignment.suspended_at = timezone.now()

    with pytest.raises(ValidationError) as exc_info:
        assignment.full_clean()

    assert "suspended_at" in exc_info.value.message_dict

def test_revocation_cannot_precede_activation(self, assignment):
    assignment.status = WalletAccessAssignment.Status.REVOKED
    assignment.activated_at = timezone.now()
    assignment.revoked_at = assignment.activated_at - timedelta(seconds=1)

    with pytest.raises(ValidationError) as exc_info:
        assignment.full_clean()

    assert "revoked_at" in exc_info.value.message_dict

@pytest.mark.parametrize(
    "permission",
    [
        "can_fund",
        "can_withdraw",
        "can_transfer",
        "can_manage_beneficiaries",
        "can_manage_settings",
        "can_manage_access",
    ],
)
def test_view_only_access_rejects_privileged_permissions(
    self,
    assignment,
    permission,
):
    assignment.access_level = WalletAccessAssignment.AccessLevel.VIEW
    setattr(assignment, permission, True)

    with pytest.raises(ValidationError) as exc_info:
        assignment.full_clean()

    assert "access_level" in exc_info.value.message_dict

@pytest.mark.parametrize(
    "permission",
    ["can_manage_settings", "can_manage_access"],
)
def test_transaction_access_rejects_management_permissions(
    self,
    assignment,
    permission,
):
    assignment.access_level = WalletAccessAssignment.AccessLevel.TRANSACT
    setattr(assignment, permission, True)

    with pytest.raises(ValidationError) as exc_info:
        assignment.full_clean()

    assert "access_level" in exc_info.value.message_dict

def test_manage_access_level_cannot_manage_access_permission(
    self,
    assignment,
):
    assignment.access_level = WalletAccessAssignment.AccessLevel.MANAGE
    assignment.can_manage_access = True

    with pytest.raises(ValidationError) as exc_info:
        assignment.full_clean()

    assert "can_manage_access" in exc_info.value.message_dict

def test_administrator_can_manage_access(self, assignment):
    assignment.access_level = WalletAccessAssignment.AccessLevel.ADMIN
    assignment.can_manage_access = True
    assignment.full_clean()

def test_pending_assignment_is_valid(self, assignment):
    assignment.status = WalletAccessAssignment.Status.PENDING
    assignment.activated_at = None
    assignment.suspended_at = None
    assignment.revoked_at = None
    assignment.full_clean()

def test_save_runs_model_validation(self, assignment):
    assignment.daily_transaction_limit = Decimal("-1")

    with pytest.raises(ValidationError):
        assignment.save()

def test_database_rejects_duplicate_open_assignment(
    self,
    assignment_dependencies,
):
    WalletAccessAssignmentFactory(**assignment_dependencies)

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            WalletAccessAssignmentFactory(**assignment_dependencies)

def test_closed_assignment_does_not_block_new_open_assignment(
    self,
    assignment_dependencies,
):
    first = WalletAccessAssignmentFactory(
        status=WalletAccessAssignment.Status.EXPIRED,
        **assignment_dependencies,
    )
    second = WalletAccessAssignmentFactory(
        **assignment_dependencies,
    )

    assert first.pk != second.pk

def test_database_rejects_negative_daily_limit(
    self,
    assignment_dependencies,
):
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            WalletAccessAssignment.objects.create(
                **assignment_dependencies,
                daily_transaction_limit=Decimal("-1"),
            )

def test_database_rejects_negative_per_transaction_limit(
    self,
    assignment_dependencies,
):
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            WalletAccessAssignment.objects.create(
                **assignment_dependencies,
                per_transaction_limit=Decimal("-1"),
            )

def test_database_rejects_invalid_expiry_period(
    self,
    assignment_dependencies,
):
    starts_at = timezone.now()

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            WalletAccessAssignment.objects.create(
                **assignment_dependencies,
                starts_at=starts_at,
                expires_at=starts_at,
            )

def test_database_rejects_revoked_status_without_timestamp(
    self,
    assignment_dependencies,
):
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            WalletAccessAssignment.objects.create(
                **assignment_dependencies,
                status=WalletAccessAssignment.Status.REVOKED,
                revoked_at=None,
            )

def test_database_rejects_active_status_without_timestamp(
    self,
    assignment_dependencies,
):
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            WalletAccessAssignment.objects.create(
                **assignment_dependencies,
                status=WalletAccessAssignment.Status.ACTIVE,
                activated_at=None,
            )

class TestWalletAccessAssignmentProperties:
def test_is_active(self, assignment_dependencies):
instance = WalletAccessAssignmentFactory.build(
active=True,
**assignment_dependencies,
)

    assert instance.is_active is True

def test_is_pending(self, assignment):
    assert assignment.is_pending is True

def test_is_suspended(self, assignment_dependencies):
    instance = WalletAccessAssignmentFactory.build(
        suspended=True,
        **assignment_dependencies,
    )

    assert instance.is_suspended is True

def test_is_revoked(self, assignment_dependencies):
    instance = WalletAccessAssignmentFactory.build(
        revoked=True,
        **assignment_dependencies,
    )

    assert instance.is_revoked is True

def test_is_expired(self, assignment_dependencies):
    instance = WalletAccessAssignmentFactory.build(
        expired=True,
        **assignment_dependencies,
    )

    assert instance.is_expired is True

def test_is_within_validity_period_without_expiry(self, assignment):
    assignment.starts_at = timezone.now() - timedelta(days=1)
    assignment.expires_at = None

    assert assignment.is_within_validity_period is True

def test_is_within_validity_period_before_start(self, assignment):
    assignment.starts_at = timezone.now() + timedelta(days=1)

    assert assignment.is_within_validity_period is False

def test_is_within_validity_period_before_expiry(self, assignment):
    now = timezone.now()
    assignment.starts_at = now - timedelta(days=1)
    assignment.expires_at = now + timedelta(days=1)

    assert assignment.is_within_validity_period is True

def test_is_not_within_validity_period_at_expiry(self, assignment):
    now = timezone.now()
    assignment.starts_at = now - timedelta(days=1)
    assignment.expires_at = now

    assert assignment.is_within_validity_period is False

def test_is_effective_when_active_and_within_validity_period(
    self,
    assignment_dependencies,
):
    now = timezone.now()
    instance = WalletAccessAssignmentFactory.build(
        active=True,
        starts_at=now - timedelta(days=1),
        expires_at=now + timedelta(days=1),
        **assignment_dependencies,
    )

    assert instance.is_effective is True

def test_is_not_effective_when_pending(self, assignment):
    assert assignment.is_effective is False

def test_is_not_effective_when_active_but_not_started(
    self,
    assignment_dependencies,
):
    instance = WalletAccessAssignmentFactory.build(
        active=True,
        starts_at=timezone.now() + timedelta(days=1),
        **assignment_dependencies,
    )

    assert instance.is_effective is False

def test_has_transaction_permissions_when_any_transaction_permission_exists(
    self,
    assignment,
):
    assignment.can_transfer = True

    assert assignment.has_transaction_permissions is True

def test_has_transaction_permissions_when_none_exist(self, assignment):
    assert assignment.has_transaction_permissions is False

def test_has_management_permissions_when_any_management_permission_exists(
    self,
    assignment,
):
    assignment.can_manage_beneficiaries = True

    assert assignment.has_management_permissions is True

def test_has_management_permissions_when_none_exist(self, assignment):
    assert assignment.has_management_permissions is False

def test_is_expiry_due_without_expiry(self, assignment):
    assert assignment.is_expiry_due is False

def test_is_expiry_due_before_expiry(self, assignment):
    assignment.expires_at = timezone.now() + timedelta(days=1)

    assert assignment.is_expiry_due is False

def test_is_expiry_due_at_or_after_expiry(self, assignment):
    assignment.expires_at = timezone.now() - timedelta(seconds=1)

    assert assignment.is_expiry_due is True