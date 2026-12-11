from future import annotations

from typing import Any
from uuid import UUID

from django.db.models import QuerySet
from django.utils import timezone

from core.finance.wallets.models.wallet_access_and_security.wallet_access_assignment import (
WalletAccessAssignment,
)

class WalletAccessAssignmentSelector:
"""
Read-only query interface for wallet access assignments.

Centralizes assignment retrieval, filtering, lifecycle lookups, and
permission-based queries. Querysets are optimized for the model's
wallet and user relationships and remain lazy until evaluated.
"""

MODEL = WalletAccessAssignment

@classmethod
def _base_queryset(cls) -> QuerySet[WalletAccessAssignment]:
    """Return the optimized base queryset."""
    return cls.MODEL.objects.select_related(
        "wallet",
        "user",
        "assigned_by",
        "revoked_by",
    )

@classmethod
def get_queryset(cls) -> QuerySet[WalletAccessAssignment]:
    """Return all assignments using the selector's optimized queryset."""
    return cls._base_queryset()

@classmethod
def get_by_id(
    cls,
    assignment_id: UUID | str,
) -> WalletAccessAssignment | None:
    """Retrieve an assignment by its primary key."""
    return cls._base_queryset().filter(pk=assignment_id).first()

@classmethod
def get_by_id_or_raise(
    cls,
    assignment_id: UUID | str,
) -> WalletAccessAssignment:
    """Retrieve an assignment by primary key or raise DoesNotExist."""
    return cls._base_queryset().get(pk=assignment_id)

@classmethod
def filter_assignments(
    cls,
    *,
    wallet_id: UUID | str | None = None,
    user_id: Any = None,
    assigned_by_id: Any = None,
    revoked_by_id: Any = None,
    access_level: str | None = None,
    assignment_type: str | None = None,
    grant_method: str | None = None,
    status: str | None = None,
    currency: str | None = None,
    external_reference: str | None = None,
    requires_approval: bool | None = None,
    requires_two_factor: bool | None = None,
    can_view_balance: bool | None = None,
    can_view_transactions: bool | None = None,
    can_fund: bool | None = None,
    can_withdraw: bool | None = None,
    can_transfer: bool | None = None,
    can_manage_beneficiaries: bool | None = None,
    can_manage_settings: bool | None = None,
    can_manage_access: bool | None = None,
) -> QuerySet[WalletAccessAssignment]:
    """
    Filter assignments by their direct model attributes.

    A filter is applied only when its argument is not None, allowing
    boolean fields to be explicitly filtered to either True or False.
    """
    filters: dict[str, Any] = {}

    optional_filters = {
        "wallet_id": wallet_id,
        "user_id": user_id,
        "assigned_by_id": assigned_by_id,
        "revoked_by_id": revoked_by_id,
        "access_level": access_level,
        "assignment_type": assignment_type,
        "grant_method": grant_method,
        "status": status,
        "currency": currency,
        "external_reference": external_reference,
        "requires_approval": requires_approval,
        "requires_two_factor": requires_two_factor,
        "can_view_balance": can_view_balance,
        "can_view_transactions": can_view_transactions,
        "can_fund": can_fund,
        "can_withdraw": can_withdraw,
        "can_transfer": can_transfer,
        "can_manage_beneficiaries": can_manage_beneficiaries,
        "can_manage_settings": can_manage_settings,
        "can_manage_access": can_manage_access,
    }

    filters.update(
        {
            field: value
            for field, value in optional_filters.items()
            if value is not None
        }
    )

    return cls._base_queryset().filter(**filters)

@classmethod
def get_for_wallet(
    cls,
    wallet_id: UUID | str,
) -> QuerySet[WalletAccessAssignment]:
    """Return all assignments associated with a wallet."""
    return cls._base_queryset().filter(wallet_id=wallet_id)

@classmethod
def get_for_user(
    cls,
    user_id: Any,
) -> QuerySet[WalletAccessAssignment]:
    """Return all wallet access assignments granted to a user."""
    return cls._base_queryset().filter(user_id=user_id)

@classmethod
def get_for_wallet_and_user(
    cls,
    wallet_id: UUID | str,
    user_id: Any,
) -> QuerySet[WalletAccessAssignment]:
    """Return assignments for a specific wallet and user pair."""
    return cls._base_queryset().filter(
        wallet_id=wallet_id,
        user_id=user_id,
    )

@classmethod
def get_open_for_wallet_and_user(
    cls,
    wallet_id: UUID | str,
    user_id: Any,
) -> QuerySet[WalletAccessAssignment]:
    """
    Return pending, active, or suspended assignments for a wallet/user.

    The model's conditional unique constraint normally limits this
    queryset to one row.
    """
    return cls.get_for_wallet_and_user(
        wallet_id=wallet_id,
        user_id=user_id,
    ).filter(
        status__in=(
            WalletAccessAssignment.Status.PENDING,
            WalletAccessAssignment.Status.ACTIVE,
            WalletAccessAssignment.Status.SUSPENDED,
        )
    )

@classmethod
def get_active_for_wallet(
    cls,
    wallet_id: UUID | str,
) -> QuerySet[WalletAccessAssignment]:
    """Return assignments currently marked active for a wallet."""
    return cls.get_for_wallet(wallet_id).filter(
        status=WalletAccessAssignment.Status.ACTIVE
    )

@classmethod
def get_active_for_user(
    cls,
    user_id: Any,
) -> QuerySet[WalletAccessAssignment]:
    """Return assignments currently marked active for a user."""
    return cls.get_for_user(user_id).filter(
        status=WalletAccessAssignment.Status.ACTIVE
    )

@classmethod
def get_pending_for_wallet(
    cls,
    wallet_id: UUID | str,
) -> QuerySet[WalletAccessAssignment]:
    """Return pending assignments for a wallet."""
    return cls.get_for_wallet(wallet_id).filter(
        status=WalletAccessAssignment.Status.PENDING
    )

@classmethod
def get_suspended_for_wallet(
    cls,
    wallet_id: UUID | str,
) -> QuerySet[WalletAccessAssignment]:
    """Return suspended assignments for a wallet."""
    return cls.get_for_wallet(wallet_id).filter(
        status=WalletAccessAssignment.Status.SUSPENDED
    )

@classmethod
def get_revoked_for_wallet(
    cls,
    wallet_id: UUID | str,
) -> QuerySet[WalletAccessAssignment]:
    """Return revoked assignments for a wallet."""
    return cls.get_for_wallet(wallet_id).filter(
        status=WalletAccessAssignment.Status.REVOKED
    )

@classmethod
def get_expired_for_wallet(
    cls,
    wallet_id: UUID | str,
) -> QuerySet[WalletAccessAssignment]:
    """Return assignments explicitly marked expired for a wallet."""
    return cls.get_for_wallet(wallet_id).filter(
        status=WalletAccessAssignment.Status.EXPIRED
    )

@classmethod
def get_by_access_level(
    cls,
    access_level: str,
) -> QuerySet[WalletAccessAssignment]:
    """Return assignments with the specified access level."""
    return cls._base_queryset().filter(access_level=access_level)

@classmethod
def get_by_assignment_type(
    cls,
    assignment_type: str,
) -> QuerySet[WalletAccessAssignment]:
    """Return assignments with the specified business relationship."""
    return cls._base_queryset().filter(
        assignment_type=assignment_type
    )

@classmethod
def get_by_grant_method(
    cls,
    grant_method: str,
) -> QuerySet[WalletAccessAssignment]:
    """Return assignments created through the specified grant method."""
    return cls._base_queryset().filter(grant_method=grant_method)

@classmethod
def get_granted_by_user(
    cls,
    assigned_by_id: Any,
) -> QuerySet[WalletAccessAssignment]:
    """Return assignments granted by a particular user."""
    return cls._base_queryset().filter(
        assigned_by_id=assigned_by_id
    )

@classmethod
def get_revoked_by_user(
    cls,
    revoked_by_id: Any,
) -> QuerySet[WalletAccessAssignment]:
    """Return assignments revoked by a particular user."""
    return cls._base_queryset().filter(
        revoked_by_id=revoked_by_id
    )

@classmethod
def get_effective_for_wallet(
    cls,
    wallet_id: UUID | str,
    *,
    at: Any = None,
) -> QuerySet[WalletAccessAssignment]:
    """
    Return active assignments whose validity period includes a time.

    This is a data-level eligibility query only. It does not evaluate
    wallet status, policies, account permissions, or other authorization
    restrictions.
    """
    reference_time = at or timezone.now()

    return cls.get_for_wallet(wallet_id).filter(
        status=WalletAccessAssignment.Status.ACTIVE,
        starts_at__lte=reference_time,
    ).filter(
        # A null expiry represents an unlimited validity period.
        # The Q expression is kept explicit to preserve correct SQL NULL
        # semantics.
        expires_at__isnull=True
    ) | cls.get_for_wallet(wallet_id).filter(
        status=WalletAccessAssignment.Status.ACTIVE,
        starts_at__lte=reference_time,
        expires_at__gt=reference_time,
    )

@classmethod
def get_effective_for_user(
    cls,
    user_id: Any,
    *,
    at: Any = None,
) -> QuerySet[WalletAccessAssignment]:
    """Return a user's active assignments valid at the specified time."""
    reference_time = at or timezone.now()

    return cls.get_for_user(user_id).filter(
        status=WalletAccessAssignment.Status.ACTIVE,
        starts_at__lte=reference_time,
    ).filter(
        models_q_expiry(reference_time)
    )

@classmethod
def get_expiring_between(
    cls,
    start_at: Any,
    end_at: Any,
) -> QuerySet[WalletAccessAssignment]:
    """Return assignments expiring within the specified time interval."""
    if end_at <= start_at:
        raise ValueError("end_at must be later than start_at.")

    return cls._base_queryset().filter(
        expires_at__gt=start_at,
        expires_at__lte=end_at,
    ).exclude(
        status__in=(
            WalletAccessAssignment.Status.REVOKED,
            WalletAccessAssignment.Status.EXPIRED,
        )
    )

@classmethod
def get_expired_by_time(
    cls,
    *,
    at: Any = None,
) -> QuerySet[WalletAccessAssignment]:
    """
    Return non-revoked assignments whose configured expiry has passed.

    This does not mutate their lifecycle status.
    """
    reference_time = at or timezone.now()

    return cls._base_queryset().filter(
        expires_at__lte=reference_time,
    ).exclude(
        status__in=(
            WalletAccessAssignment.Status.REVOKED,
            WalletAccessAssignment.Status.EXPIRED,
        )
    )

@classmethod
def get_not_yet_started(
    cls,
    *,
    at: Any = None,
) -> QuerySet[WalletAccessAssignment]:
    """Return assignments whose configured start time is in the future."""
    reference_time = at or timezone.now()

    return cls._base_queryset().filter(
        starts_at__gt=reference_time
    ).exclude(
        status__in=(
            WalletAccessAssignment.Status.REVOKED,
            WalletAccessAssignment.Status.EXPIRED,
        )
    )

@classmethod
def get_requiring_approval(
    cls,
    *,
    wallet_id: UUID | str | None = None,
    user_id: Any = None,
) -> QuerySet[WalletAccessAssignment]:
    """Return assignments requiring approval for their operations."""
    queryset = cls._base_queryset().filter(requires_approval=True)

    if wallet_id is not None:
        queryset = queryset.filter(wallet_id=wallet_id)

    if user_id is not None:
        queryset = queryset.filter(user_id=user_id)

    return queryset

@classmethod
def get_requiring_two_factor(
    cls,
    *,
    wallet_id: UUID | str | None = None,
    user_id: Any = None,
) -> QuerySet[WalletAccessAssignment]:
    """Return assignments requiring additional authentication."""
    queryset = cls._base_queryset().filter(requires_two_factor=True)

    if wallet_id is not None:
        queryset = queryset.filter(wallet_id=wallet_id)

    if user_id is not None:
        queryset = queryset.filter(user_id=user_id)

    return queryset

@classmethod
def get_with_transaction_permissions(
    cls,
    *,
    wallet_id: UUID | str | None = None,
    user_id: Any = None,
) -> QuerySet[WalletAccessAssignment]:
    """Return assignments explicitly granting at least one transaction action."""
    from django.db.models import Q

    queryset = cls._base_queryset().filter(
        Q(can_fund=True)
        | Q(can_withdraw=True)
        | Q(can_transfer=True)
    )

    if wallet_id is not None:
        queryset = queryset.filter(wallet_id=wallet_id)

    if user_id is not None:
        queryset = queryset.filter(user_id=user_id)

    return queryset

@classmethod
def get_with_management_permissions(
    cls,
    *,
    wallet_id: UUID | str | None = None,
    user_id: Any = None,
) -> QuerySet[WalletAccessAssignment]:
    """Return assignments explicitly granting at least one management action."""
    from django.db.models import Q

    queryset = cls._base_queryset().filter(
        Q(can_manage_beneficiaries=True)
        | Q(can_manage_settings=True)
        | Q(can_manage_access=True)
    )

    if wallet_id is not None:
        queryset = queryset.filter(wallet_id=wallet_id)

    if user_id is not None:
        queryset = queryset.filter(user_id=user_id)

    return queryset

@classmethod
def get_by_external_reference(
    cls,
    external_reference: str,
) -> WalletAccessAssignment | None:
    """Retrieve the first assignment matching an external reference."""
    if not external_reference:
        return None

    return cls._base_queryset().filter(
        external_reference=external_reference
    ).first()

@classmethod
def search(
    cls,
    query: str,
) -> QuerySet[WalletAccessAssignment]:
    """
    Search assignment reference, reason, and internal notes.

    Related user and wallet identifiers are deliberately not guessed:
    their field structures are not supplied by the model specification.
    """
    from django.db.models import Q

    normalized_query = (query or "").strip()
    if not normalized_query:
        return cls._base_queryset().none()

    return cls._base_queryset().filter(
        Q(external_reference__icontains=normalized_query)
        | Q(reason__icontains=normalized_query)
        | Q(internal_notes__icontains=normalized_query)
    )

@classmethod
def count_for_wallet(
    cls,
    wallet_id: UUID | str,
    *,
    status: str | None = None,
) -> int:
    """Count assignments associated with a wallet."""
    queryset = cls.MODEL.objects.filter(wallet_id=wallet_id)

    if status is not None:
        queryset = queryset.filter(status=status)

    return queryset.count()

@classmethod
def count_for_user(
    cls,
    user_id: Any,
    *,
    status: str | None = None,
) -> int:
    """Count assignments granted to a user."""
    queryset = cls.MODEL.objects.filter(user_id=user_id)

    if status is not None:
        queryset = queryset.filter(status=status)

    return queryset.count()

@classmethod
def exists_for_wallet_and_user(
    cls,
    wallet_id: UUID | str,
    user_id: Any,
) -> bool:
    """Return whether any assignment exists for the wallet/user pair."""
    return cls.MODEL.objects.filter(
        wallet_id=wallet_id,
        user_id=user_id,
    ).exists()

@classmethod
def has_open_assignment(
    cls,
    wallet_id: UUID | str,
    user_id: Any,
) -> bool:
    """Return whether a pending, active, or suspended assignment exists."""
    return cls.MODEL.objects.filter(
        wallet_id=wallet_id,
        user_id=user_id,
        status__in=(
            WalletAccessAssignment.Status.PENDING,
            WalletAccessAssignment.Status.ACTIVE,
            WalletAccessAssignment.Status.SUSPENDED,
        ),
    ).exists()

@classmethod
def get_latest_for_wallet(
    cls,
    wallet_id: UUID | str,
) -> WalletAccessAssignment | None:
    """Return the most recently created assignment for a wallet."""
    return cls._base_queryset().filter(
        wallet_id=wallet_id
    ).order_by("-created_at", "-id").first()

@classmethod
def get_latest_for_wallet_and_user(
    cls,
    wallet_id: UUID | str,
    user_id: Any,
) -> WalletAccessAssignment | None:
    """Return the latest assignment for a wallet/user pair."""
    return cls._base_queryset().filter(
        wallet_id=wallet_id,
        user_id=user_id,
    ).order_by("-created_at", "-id").first()

@classmethod
def get_recent(
    cls,
    *,
    limit: int = 20,
) -> QuerySet[WalletAccessAssignment]:
    """Return the most recently created assignments."""
    if limit < 0:
        raise ValueError("limit cannot be negative.")

    return cls._base_queryset()[:limit]

@classmethod
def get_for_wallet_ordered(
    cls,
    wallet_id: UUID | str,
) -> QuerySet[WalletAccessAssignment]:
    """Return wallet assignments ordered by creation time."""
    return cls.get_for_wallet(wallet_id).order_by(
        "-created_at",
        "-id",
    )

@classmethod
def get_for_user_ordered(
    cls,
    user_id: Any,
) -> QuerySet[WalletAccessAssignment]:
    """Return user assignments ordered by creation time."""
    return cls.get_for_user(user_id).order_by(
        "-created_at",
        "-id",
    )

def models_q_expiry(reference_time: Any):
"""
Build the expiry predicate used by effective-assignment selectors.

Kept as a small module-level helper to share the exact NULL-or-future
expiry condition without duplicating query logic.
"""
from django.db.models import Q

return Q(expires_at__isnull=True) | Q(expires_at__gt=reference_time)