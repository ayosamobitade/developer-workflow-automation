from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_links.models.distribution.payment_link_share import (
    PaymentLinkShare,
)
from core.finance.payment_links.selectors.distribution.payment_link_share_selector import (
    PaymentLinkShareSelector,
)


class PaymentLinkShareServiceError(Exception):
    """Base exception for payment link share service operations."""


class PaymentLinkShareService:
    """
    Manage payment link shares and their lifecycle.

    Provides transactional creation, retrieval, filtering, updating, sharing,
    revocation, and deletion operations while delegating read queries to
    PaymentLinkShareSelector.
    """

    MODEL = PaymentLinkShare
    SELECTOR = PaymentLinkShareSelector

    UPDATABLE_FIELDS = frozenset(
        {
            "payment_link",
            "payment_link_id",
            "created_by_id",
            "channel",
            "status",
            "recipient_name",
            "recipient_email",
            "recipient_phone",
            "recipient_identifier",
            "share_url",
            "message",
            "reference",
            "shared_at",
            "revoked_at",
            "expires_at",
            "metadata",
        }
    )

    @classmethod
    @transaction.atomic
    def create_share(
        cls,
        *,
        payment_link: Any,
        channel: str | None = None,
        created_by_id: UUID | str | None = None,
        recipient_name: str = "",
        recipient_email: str = "",
        recipient_phone: str = "",
        recipient_identifier: str = "",
        share_url: str = "",
        message: str = "",
        reference: str = "",
        shared_at: datetime | None = None,
        expires_at: datetime | None = None,
        metadata: dict[str, Any] | None = None,
        **extra_fields: Any,
    ) -> PaymentLinkShare:
        """
        Create and persist a payment link share.

        The model's validation rules are applied before the record is saved.
        """
        values = {
            "payment_link": payment_link,
            "created_by_id": created_by_id,
            "recipient_name": recipient_name,
            "recipient_email": recipient_email,
            "recipient_phone": recipient_phone,
            "recipient_identifier": recipient_identifier,
            "share_url": share_url,
            "message": message,
            "reference": reference,
            "shared_at": shared_at,
            "expires_at": expires_at,
            "metadata": {} if metadata is None else metadata,
        }

        if channel is not None:
            values["channel"] = channel

        overlapping_fields = values.keys() & extra_fields.keys()
        if overlapping_fields:
            raise ValidationError(
                {
                    field: "This field was supplied more than once."
                    for field in overlapping_fields
                }
            )

        values.update(extra_fields)

        share = cls.MODEL(**values)
        share.full_clean()
        share.save()
        return share

    @classmethod
    @transaction.atomic
    def record_share(
        cls,
        *,
        payment_link: Any,
        channel: str | None = None,
        **share_data: Any,
    ) -> PaymentLinkShare:
        """Record a sharing action by creating a payment link share."""
        return cls.create_share(
            payment_link=payment_link,
            channel=channel,
            **share_data,
        )

    @classmethod
    def get_share(
        cls,
        share_id: UUID | str,
        *,
        optimize: bool = True,
    ) -> PaymentLinkShare | None:
        """Return a share by its primary key, or None if it does not exist."""
        return cls.SELECTOR.get_share(
            share_id,
            optimize=optimize,
        )

    @classmethod
    def get_share_or_raise(
        cls,
        share_id: UUID | str,
        *,
        optimize: bool = True,
    ) -> PaymentLinkShare:
        """Return a share by primary key or raise DoesNotExist."""
        return cls.SELECTOR.get_share_or_raise(
            share_id,
            optimize=optimize,
        )

    @classmethod
    def get_share_by_token(
        cls,
        share_token: str,
        *,
        optimize: bool = True,
    ) -> PaymentLinkShare | None:
        """Retrieve a share using its unique public token."""
        return cls.SELECTOR.get_share_by_token(
            share_token,
            optimize=optimize,
        )

    @classmethod
    def get_share_by_reference(
        cls,
        reference: str,
        *,
        payment_link_id: UUID | str | None = None,
        optimize: bool = True,
    ) -> PaymentLinkShare | None:
        """Retrieve a share using its external or application reference."""
        return cls.SELECTOR.get_share_by_reference(
            reference,
            payment_link_id=payment_link_id,
            optimize=optimize,
        )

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
        """Return shares matching the supplied filters."""
        return cls.SELECTOR.list_shares(
            payment_link_id=payment_link_id,
            created_by_id=created_by_id,
            channel=channel,
            status=status,
            recipient_email=recipient_email,
            recipient_phone=recipient_phone,
            recipient_identifier=recipient_identifier,
            reference=reference,
            shared_from=shared_from,
            shared_to=shared_to,
            created_from=created_from,
            created_to=created_to,
            expires_before=expires_before,
            expires_after=expires_after,
            is_expired=is_expired,
            has_recipient=has_recipient,
            search=search,
            optimize=optimize,
            ordering=ordering,
        )

    @classmethod
    def list_shares_for_payment_link(
        cls,
        payment_link_id: UUID | str,
        *,
        status: str | None = None,
        channel: str | None = None,
        optimize: bool = True,
    ) -> QuerySet[PaymentLinkShare]:
        """Return shares belonging to a payment link."""
        return cls.SELECTOR.list_shares_for_payment_link(
            payment_link_id,
            status=status,
            channel=channel,
            optimize=optimize,
        )

    @classmethod
    def list_shares_for_recipient(
        cls,
        *,
        email: str | None = None,
        phone: str | None = None,
        identifier: str | None = None,
        optimize: bool = True,
    ) -> QuerySet[PaymentLinkShare]:
        """Return shares matching any supplied recipient identifier."""
        return cls.SELECTOR.list_shares_for_recipient(
            email=email,
            phone=phone,
            identifier=identifier,
            optimize=optimize,
        )

    @classmethod
    def list_active_shares(
        cls,
        *,
        payment_link_id: UUID | str | None = None,
        channel: str | None = None,
        optimize: bool = True,
    ) -> QuerySet[PaymentLinkShare]:
        """Return shares that are currently active."""
        return cls.SELECTOR.list_active_shares(
            payment_link_id=payment_link_id,
            channel=channel,
            optimize=optimize,
        )

    @classmethod
    def list_expired_shares(
        cls,
        *,
        payment_link_id: UUID | str | None = None,
        optimize: bool = True,
    ) -> QuerySet[PaymentLinkShare]:
        """Return shares whose status or expiration timestamp is expired."""
        return cls.SELECTOR.list_expired_shares(
            payment_link_id=payment_link_id,
            optimize=optimize,
        )

    @classmethod
    def list_revoked_shares(
        cls,
        *,
        payment_link_id: UUID | str | None = None,
        optimize: bool = True,
    ) -> QuerySet[PaymentLinkShare]:
        """Return revoked shares."""
        return cls.SELECTOR.list_revoked_shares(
            payment_link_id=payment_link_id,
            optimize=optimize,
        )

    @classmethod
    def list_shares_by_channel(
        cls,
        channel: str,
        *,
        payment_link_id: UUID | str | None = None,
        optimize: bool = True,
    ) -> QuerySet[PaymentLinkShare]:
        """Return shares created through a particular channel."""
        return cls.SELECTOR.list_shares_by_channel(
            channel,
            payment_link_id=payment_link_id,
            optimize=optimize,
        )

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
        """Count shares matching the supplied filters."""
        return cls.SELECTOR.count_shares(
            payment_link_id=payment_link_id,
            created_by_id=created_by_id,
            channel=channel,
            status=status,
            **filters,
        )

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
        return cls.SELECTOR.share_exists(
            share_id=share_id,
            share_token=share_token,
            reference=reference,
            payment_link_id=payment_link_id,
        )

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
        return cls.SELECTOR.get_latest_share_for_payment_link(
            payment_link_id,
            status=status,
            channel=channel,
            optimize=optimize,
        )

    @classmethod
    def get_share_queryset(
        cls,
        *,
        optimize: bool = True,
    ) -> QuerySet[PaymentLinkShare]:
        """Expose the base share queryset for custom queries."""
        return cls.SELECTOR.get_share_queryset(
            optimize=optimize,
        )

    @classmethod
    def get_share_queryset_for_update(
        cls,
        *,
        share_id: UUID | str | None = None,
        payment_link_id: UUID | str | None = None,
    ) -> QuerySet[PaymentLinkShare]:
        """
        Return a queryset suitable for transactional row locking.

        Evaluate this queryset inside transaction.atomic() before performing
        state changes that require protection against concurrent updates.
        """
        return cls.SELECTOR.get_share_queryset_for_update(
            share_id=share_id,
            payment_link_id=payment_link_id,
        )

    @classmethod
    @transaction.atomic
    def update_share(
        cls,
        share_id: UUID | str,
        *,
        updates: dict[str, Any] | None = None,
        **fields: Any,
    ) -> PaymentLinkShare:
        """
        Update permitted share fields after validating the resulting model.

        The share is locked before changes are applied. Primary keys,
        generated tokens, and timestamp-managed fields cannot be updated
        through this method.
        """
        changes = dict(updates or {})

        overlapping_fields = changes.keys() & fields.keys()
        if overlapping_fields:
            raise ValidationError(
                {
                    field: "This field was supplied more than once."
                    for field in overlapping_fields
                }
            )

        changes.update(fields)

        if not changes:
            raise ValidationError("At least one field must be supplied.")

        invalid_fields = set(changes) - cls.UPDATABLE_FIELDS
        if invalid_fields:
            raise ValidationError(
                {
                    field: "This field cannot be updated through this service."
                    for field in invalid_fields
                }
            )

        share = cls.get_share_queryset_for_update(
            share_id=share_id,
        ).first()

        if share is None:
            raise cls.MODEL.DoesNotExist(
                f"PaymentLinkShare matching query does not exist: {share_id}"
            )

        for field, value in changes.items():
            setattr(share, field, value)

        share.full_clean()
        share.save(
            update_fields=[
                *changes.keys(),
                "updated_at",
            ]
        )
        return share

    @classmethod
    @transaction.atomic
    def mark_share_as_shared(
        cls,
        share_id: UUID | str,
        *,
        shared_at: datetime | None = None,
    ) -> PaymentLinkShare:
        """Mark a share as successfully shared."""
        share = cls.get_share_queryset_for_update(
            share_id=share_id,
        ).first()

        if share is None:
            raise cls.MODEL.DoesNotExist(
                f"PaymentLinkShare matching query does not exist: {share_id}"
            )

        share.mark_as_shared(
            shared_at=shared_at or timezone.now(),
        )
        return share

    @classmethod
    @transaction.atomic
    def revoke_share(
        cls,
        share_id: UUID | str,
        *,
        revoked_at: datetime | None = None,
    ) -> PaymentLinkShare:
        """Revoke an individual share."""
        share = cls.get_share_queryset_for_update(
            share_id=share_id,
        ).first()

        if share is None:
            raise cls.MODEL.DoesNotExist(
                f"PaymentLinkShare matching query does not exist: {share_id}"
            )

        share.revoke(
            revoked_at=revoked_at or timezone.now(),
        )
        return share

    @classmethod
    @transaction.atomic
    def delete_share(
        cls,
        share_id: UUID | str,
    ) -> tuple[int, dict[str, int]]:
        """Delete a share and return Django's standard deletion result."""
        share = cls.get_share_queryset_for_update(
            share_id=share_id,
        ).first()

        if share is None:
            raise cls.MODEL.DoesNotExist(
                f"PaymentLinkShare matching query does not exist: {share_id}"
            )

        return share.delete()

    @classmethod
    @transaction.atomic
    def delete_shares_for_payment_link(
        cls,
        payment_link_id: UUID | str,
    ) -> tuple[int, dict[str, int]]:
        """Delete all shares associated with a payment link."""
        queryset = cls.get_share_queryset_for_update(
            payment_link_id=payment_link_id,
        )

        list(queryset.values_list("pk", flat=True))
        return queryset.delete()