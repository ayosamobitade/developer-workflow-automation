import factory
from django.utils import timezone

from core.finance.wallets.models.wallet_access_and_security.wallet_access_assignment import (
WalletAccessAssignment,
)

class WalletAccessAssignmentFactory(factory.django.DjangoModelFactory):
"""
Factory for wallet access assignments.

The wallet and user relationships are intentionally supplied by callers
because their factory implementations and required fields are not part
of the supplied project structure.
"""

class Meta:
    model = WalletAccessAssignment

wallet = None
user = None
assigned_by = None
revoked_by = None

access_level = WalletAccessAssignment.AccessLevel.VIEW
assignment_type = WalletAccessAssignment.AssignmentType.AUTHORIZED_USER
grant_method = WalletAccessAssignment.GrantMethod.OTHER
status = WalletAccessAssignment.Status.PENDING

can_view_balance = True
can_view_transactions = True
can_fund = False
can_withdraw = False
can_transfer = False
can_manage_beneficiaries = False
can_manage_settings = False
can_manage_access = False
requires_approval = False
requires_two_factor = False

daily_transaction_limit = None
per_transaction_limit = None
currency = ""
reason = factory.Faker("sentence")
internal_notes = ""
external_reference = factory.Sequence(
    lambda n: f"WALLET-ACCESS-{n:010d}"
)

starts_at = factory.LazyFunction(timezone.now)
expires_at = None
activated_at = None
suspended_at = None
revoked_at = None

class Params:
    active = factory.Trait(
        status=WalletAccessAssignment.Status.ACTIVE,
        activated_at=factory.LazyFunction(timezone.now),
    )

    suspended = factory.Trait(
        status=WalletAccessAssignment.Status.SUSPENDED,
        suspended_at=factory.LazyFunction(timezone.now),
    )

    revoked = factory.Trait(
        status=WalletAccessAssignment.Status.REVOKED,
        revoked_at=factory.LazyFunction(timezone.now),
    )

    expired = factory.Trait(
        status=WalletAccessAssignment.Status.EXPIRED,
    )

    view_only = factory.Trait(
        access_level=WalletAccessAssignment.AccessLevel.VIEW,
        can_view_balance=True,
        can_view_transactions=True,
        can_fund=False,
        can_withdraw=False,
        can_transfer=False,
        can_manage_beneficiaries=False,
        can_manage_settings=False,
        can_manage_access=False,
    )

    transaction_access = factory.Trait(
        access_level=WalletAccessAssignment.AccessLevel.TRANSACT,
        can_view_balance=True,
        can_view_transactions=True,
        can_fund=True,
        can_withdraw=True,
        can_transfer=True,
    )

    management_access = factory.Trait(
        access_level=WalletAccessAssignment.AccessLevel.MANAGE,
        can_view_balance=True,
        can_view_transactions=True,
        can_manage_beneficiaries=True,
        can_manage_settings=True,
    )

    administrator_access = factory.Trait(
        access_level=WalletAccessAssignment.AccessLevel.ADMIN,
        can_view_balance=True,
        can_view_transactions=True,
        can_fund=True,
        can_withdraw=True,
        can_transfer=True,
        can_manage_beneficiaries=True,
        can_manage_settings=True,
        can_manage_access=True,
    )

    approval_required = factory.Trait(
        requires_approval=True,
    )

    two_factor_required = factory.Trait(
        requires_two_factor=True,
    )

    limited_transactions = factory.Trait(
        daily_transaction_limit="100000.00000000",
        per_transaction_limit="25000.00000000",
        currency="NGN",
    )

@factory.post_generation
def validate_assignment(self, create, extracted, **kwargs):
    """
    Ensure factory-created instances satisfy the model's validation
    contract. The model's save method also performs full_clean().
    """
    if create and self.wallet_id and self.user_id:
        self.full_clean()