from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_links.models.distribution.payment_link_share import (
    PaymentLinkShare,
)


class PaymentLinkShareSelector:
    """
    Query and retrieve payment link shares.

    Provides optimized read operations for individual shares, share
 collections, recipient lookups, and lifecycle-based filtering.
    """

    @staticmethod
    def get_queryset(*, optimize: bool = True) -> QuerySet[PaymentLinkShare]:
        """
        Return the base queryset for payment link shares.

        The related payment link is selected eagerly because it is commonly
        needed when displaying or processing a share.
        """
        queryset = PaymentLinkShare.objects.all()

        if optimize:
            queryset = queryset.select_related("payment_link")

        return queryset

    @classmethod
    def get_share(
        cls,
        share_id: UUID | str,
        *,
        optimize: bool = True,
    ) -> PaymentLinkShare | None:
        """Return a share by its primary key, or None when it does not exist."""
        return (
            cls.get_queryset(optimize=optimize)
            .filter(pk=share_id)
            .first()
        )

    @classmethod
    def get_share_or_raise(
        cls,
        share_id: UUID | str,
        *,
        optimize: bool = True,
    ) -> PaymentLinkShare:
        """Return a share by primary key or raise DoesNotExist."""
        return cls.get_queryset(optimize=optimize).get(pk=share_id)

    @classmethod
    def get_share_by_token(
        cls,
        share_token: str,
        *,
        optimize: bool = True,
    ) -> PaymentLinkShare | None:
        """Return a share by its unique public share token."""
        if not share_token:
            return None

        return (
            cls.get_queryset(optimize=optimize)
            .filter(share_token=share_token)
            .first()
        )

    @classmethod
    def get_share_by_reference(
        cls,
        reference: str,
        *,
        payment_link_id: UUID | str | None = None,
        optimize: bool = True,
    ) -> PaymentLinkShare | None:
        """Return a share matching an external reference."""
        if not reference:
            return None

        queryset = cls.get_queryset(optimize=optimize).filter(
            reference=reference
        )

        if payment_link_id is not None:
            queryset = queryset.filter(
                payment_link_id=payment_link_id
            )

        return queryset.first()

    @classmethod
    def list_shares(
        cls,
        *,
        payment_link_id: UUID | str | None = None,
        created_by_id: UUID | str | None = None,
        channel: str | None = None,
        status: str | None = None,
        recipient_email: str | None = None,
        recipient_phone: str | None = None,
        recipient_identifier: str | None = None,
        reference: str | None = None,
        shared_from: datetime | None = None,
        shared_to: datetime | None = None,
        created_from: datetime | None = None,
        created_to: datetime | None = None,
        expires_before: datetime | None = None,
        expires_after: datetime | None = None,
        is_expired: bool | None = None,
        has_recipient: bool | None = None,
        search: str | None = None,
        optimize: bool = True,
        ordering: tuple[str, ...] | list[str] | None = None,
    ) -> QuerySet[PaymentLinkShare]:
        """
        Return shares filtered by the supplied criteria.

        All filters are optional. Multiple supplied filters are combined
        using AND semantics.
        """
        queryset = cls.get_queryset(optimize=optimize)

        if payment_link_id is not None:
            queryset = queryset.filter(
                payment_link_id=payment_link_id
            )

        if created_by_id is not None:
            queryset = queryset.filter(
                created_by_id=created_by_id
            )

        if channel:
            queryset = queryset.filter(channel=channel)

        if status:
            queryset = queryset.filter(status=status)

        if recipient_email:
            queryset = queryset.filter(
                recipient_email__iexact=recipient_email.strip()
            )

        if recipient_phone:
            queryset = queryset.filter(
                recipient_phone=recipient_phone.strip()
            )

        if recipient_identifier:
            queryset = queryset.filter(
                recipient_identifier=recipient_identifier.strip()
            )

        if reference:
            queryset = queryset.filter(reference=reference.strip())

        if shared_from is not None:
            queryset = queryset.filter(shared_at__gte=shared_from)

        if shared_to is not None:
            queryset = queryset.filter(shared_at__lte=shared_to)

        if created_from is not None:
            queryset = queryset.filter(created_at__gte=created_from)

        if created_to is not None:
            queryset = queryset.filter(created_at__lte=created_to)

        if expires_before is not None:
            queryset = queryset.filter(
                expires_at__isnull=False,
                expires_at__lte=expires_before,
            )

        if expires_after is not None:
            queryset = queryset.filter(
                expires_at__isnull=False,
                expires_at__gte=expires_after,
            )

        if is_expired is True:
            now = timezone.now()
            queryset = queryset.filter(
                status=PaymentLinkShare.Status.EXPIRED
            ) | queryset.filter(expires_at__lte=now)

        elif is_expired is False:
            now = timezone.now()
            queryset = queryset.exclude(
                status=PaymentLinkShare.Status.EXPIRED
            ).filter(
                models_q_expiration_after(now)
            )

        if has_recipient is True:
            queryset = queryset.exclude(
                recipient_email=""
            ) | queryset.exclude(
                recipient_phone=""
            ) | queryset.exclude(
                recipient_identifier=""
            )

        elif has_recipient is False:
            queryset = queryset.filter(
                recipient_email="",
                recipient_phone="",
                recipient_identifier="",
            )

        if search:
            from django.db.models import Q

            search_term = search.strip()

            if search_term:
                queryset = queryset.filter(
                    Q(recipient_name__icontains=search_term)
                    | Q(recipient_email__icontains=search_term)
                    | Q(recipient_phone__icontains=search_term)
                    | Q(recipient_identifier__icontains=search_term)
                    | Q(reference__icontains=search_term)
                    | Q(message__icontains=search_term)
                    | Q(share_token__icontains=search_term)
                    | Q(payment_link__name__icontains=search_term)
                    | Q(payment_link__title__icontains=search_term)
                )

        if ordering:
            queryset = queryset.order_by(*ordering)

        return queryset.distinct()

    @classmethod
    def list_shares_for_payment_link(
        cls,
        payment_link_id: UUID | str,
        *,
        status: str | None = None,
        channel: str | None = None,
        optimize: bool = True,
    ) -> QuerySet[PaymentLinkShare]:
        """Return all shares associated with a payment link."""
        queryset = cls.get_queryset(optimize=optimize).filter(
            payment_link_id=payment_link_id
        )

        if status:
            queryset = queryset.filter(status=status)

        if channel:
            queryset = queryset.filter(channel=channel)

        return queryset

    @classmethod
    def list_shares_for_recipient(
        cls,
        *,
        email: str | None = None,
        phone: str | None = None,
        identifier: str | None = None,
        optimize: bool = True,
    ) -> QuerySet[PaymentLinkShare]:
        """
        Return shares associated with a recipient.

        At least one recipient identifier must be provided. When multiple
        identifiers are supplied, matching any of them is sufficient.
        """
        from django.db.models import Q

        conditions = Q()

        if email:
            conditions |= Q(recipient_email__iexact=email.strip())

        if phone:
            conditions |= Q(recipient_phone=phone.strip())

        if identifier:
            conditions |= Q(
                recipient_identifier=identifier.strip()
            )

        if not conditions:
            return cls.get_queryset(optimize=optimize).none()

        return (
            cls.get_queryset(optimize=optimize)
            .filter(conditions)
            .distinct()
        )

    @classmethod
    def list_active_shares(
        cls,
        *,
        payment_link_id: UUID | str | None = None,
        channel: str | None = None,
        optimize: bool = True,
    ) -> QuerySet[PaymentLinkShare]:
        """Return currently active shares."""
        now = timezone.now()

        queryset = cls.get_queryset(optimize=optimize).filter(
            status=PaymentLinkShare.Status.SHARED
        ).filter(
            models_q_expiration_after(now)
        )

        if payment_link_id is not None:
            queryset = queryset.filter(
                payment_link_id=payment_link_id
            )

        if channel:
            queryset = queryset.filter(channel=channel)

        return queryset

    @classmethod
    def list_expired_shares(
        cls,
        *,
        payment_link_id: UUID | str | None = None,
        optimize: bool = True,
    ) -> QuerySet[PaymentLinkShare]:
        """Return shares whose status or expiration timestamp is expired."""
        from django.db.models import Q

        now = timezone.now()

        queryset = cls.get_queryset(optimize=optimize).filter(
            Q(status=PaymentLinkShare.Status.EXPIRED)
            | Q(expires_at__lte=now)
        )

        if payment_link_id is not None:
            queryset = queryset.filter(
                payment_link_id=payment_link_id
            )

        return queryset

    @classmethod
    def list_revoked_shares(
        cls,
        *,
        payment_link_id: UUID | str | None = None,
        optimize: bool = True,
    ) -> QuerySet[PaymentLinkShare]:
        """Return revoked shares."""
        queryset = cls.get_queryset(optimize=optimize).filter(
            status=PaymentLinkShare.Status.REVOKED
        )

        if payment_link_id is not None:
            queryset = queryset.filter(
                payment_link_id=payment_link_id
            )

        return queryset

    @classmethod
    def list_shares_by_channel(
        cls,
        channel: str,
        *,
        payment_link_id: UUID | str | None = None,
        optimize: bool = True,
    ) -> QuerySet[PaymentLinkShare]:
        """Return shares created through a specific channel."""
        queryset = cls.get_queryset(optimize=optimize).filter(
            channel=channel
        )

        if payment_link_id is not None:
            queryset = queryset.filter(
                payment_link_id=payment_link_id
            )

        return queryset

    @classmethod
    def count_shares(
        cls,
        *,
        payment_link_id: UUID | str | None = None,
        created_by_id: UUID | str | None = None,
        channel: str | None = None,
        status: str | None = None,
        **filters: Any,
    ) -> int:
        """Return the number of shares matching the supplied filters."""
        queryset = cls.get_queryset(optimize=False)

        if payment_link_id is not None:
            queryset = queryset.filter(
                payment_link_id=payment_link_id
            )

        if created_by_id is not None:
            queryset = queryset.filter(
                created_by_id=created_by_id
            )

        if channel:
            queryset = queryset.filter(channel=channel)

        if status:
            queryset = queryset.filter(status=status)

        allowed_filters = {
            "recipient_email",
            "recipient_phone",
            "recipient_identifier",
            "reference",
        }

        for field, value in filters.items():
            if field in allowed_filters and value is not None:
                queryset = queryset.filter(**{field: value})

        return queryset.count()

    @classmethod
    def share_exists(
        cls,
        *,
        share_id: UUID | str | None = None,
        share_token: str | None = None,
        reference: str | None = None,
        payment_link_id: UUID | str | None = None,
    ) -> bool:
        """Check whether a share matching the supplied identifiers exists."""
        queryset = PaymentLinkShare.objects.all()

        if share_id is not None:
            queryset = queryset.filter(pk=share_id)

        if share_token:
            queryset = queryset.filter(share_token=share_token)

        if reference:
            queryset = queryset.filter(reference=reference)

        if payment_link_id is not None:
            queryset = queryset.filter(
                payment_link_id=payment_link_id
            )

        if (
            share_id is None
            and not share_token
            and not reference
            and payment_link_id is None
        ):
            return False

        return queryset.exists()

    @classmethod
    def get_latest_share_for_payment_link(
        cls,
        payment_link_id: UUID | str,
        *,
        status: str | None = None,
        channel: str | None = None,
        optimize: bool = True,
    ) -> PaymentLinkShare | None:
        """Return the most recently created share for a payment link."""
        queryset = cls.get_queryset(optimize=optimize).filter(
            payment_link_id=payment_link_id
        )

        if status:
            queryset = queryset.filter(status=status)

        if channel:
            queryset = queryset.filter(channel=channel)

        return queryset.order_by("-created_at", "-pk").first()

    @classmethod
    def get_share_queryset_for_update(
        cls,
        *,
        share_id: UUID | str | None = None,
        payment_link_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkShare]:
        """
        Return a share queryset suitable for transactional row locking.

        Call this queryset inside transaction.atomic() before mutating a
        share whose state must be protected against concurrent updates.
        """
        queryset = PaymentLinkShare.objects.select_for_update()

        if share_id is not None:
            queryset = queryset.filter(pk=share_id)

        if payment_link_id is not None:
            queryset = queryset.filter(
                payment_link_id=payment_link_id
            )

        return queryset

    @classmethod
    def get_share_queryset(
        cls,
        *,
        optimize: bool = True,
    ) -> QuerySet[PaymentLinkShare]:
        """Expose the base share queryset for composing custom queries."""
        return cls.get_queryset(optimize=optimize)


def models_q_expiration_after(value: datetime):
    """
    Return a Q expression matching shares without an expiration or with
    an expiration later than the supplied timestamp.
    """
    from django.db.models import Q

    return Q(expires_at__isnull=True) | Q(expires_at__gt=value)