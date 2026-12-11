Pythonfrom __future__ import annotations

import uuid
from decimal import Decimal, InvalidOperation
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_links.models.usage.payment_link_redemption import (
    PaymentLinkRedemption,
)
from core.finance.payment_links.selectors.usage.payment_link_redemption_selector import (
    get_active_payment_link_redemptions,
    get_cancelled_payment_link_redemptions,
    get_failed_payment_link_redemptions,
    get_payment_link_redemption_amount_total,
    get_payment_link_redemption_by_external_reference,
    get_payment_link_redemption_by_id,
    get_payment_link_redemption_by_id_or_raise,
    get_payment_link_redemption_by_idempotency_key,
    get_payment_link_redemption_by_reference,
    get_payment_link_redemption_choices,
    get_payment_link_redemption_count,
    get_payment_link_redemption_currency_totals,
    get_payment_link_redemption_quantity_total,
    get_payment_link_redemption_queryset,
    get_payment_link_redemption_status_counts,
    get_payment_link_redemption_status_counts_by_organization,
    get_payment_link_redemptions,
    get_payment_link_redemptions_by_amount_range,
    get_payment_link_redemptions_by_currency,
    get_payment_link_redemptions_created_between,
    get_payment_link_redemptions_for_beneficiary,
    get_payment_link_redemptions_for_context,
    get_payment_link_redemptions_for_customer,
    get_payment_link_redemptions_for_email_domain,
    get_payment_link_redemptions_for_organization,
    get_payment_link_redemptions_for_payment,
    get_payment_link_redemptions_for_payment_link,
    get_payment_link_redemptions_with_beneficiary,
    get_payment_link_redemptions_with_external_references,
    get_payment_link_redemptions_with_failures,
    get_payment_link_redemptions_with_payment,
    get_payment_link_redemptions_without_payment,
    get_pending_payment_link_redemptions,
    get_recent_payment_link_redemptions,
    get_redeemed_payment_link_redemptions,
    get_reversible_payment_link_redemptions,
    get_reversed_payment_link_redemptions,
    get_successful_payment_link_redemptions,
    get_terminal_payment_link_redemptions,
    payment_link_redemption_exists,
)


class PaymentLinkRedemptionService:
    """
    Application service for creating and managing payment link redemptions.

    The service centralizes redemption validation, idempotency, lifecycle
    transitions, and transactional persistence. Read operations delegate to
    the payment link redemption selectors.
    """

    CREATE_FIELDS = {
        "payment",
        "payment_id",
        "organization_id",
        "context_id",
        "reference",
        "external_reference",
        "idempotency_key",
        "status",
        "amount",
        "currency",
        "redeemed_by",
        "beneficiary_reference",
        "beneficiary_name",
        "customer_email",
        "customer_phone",
        "quantity",
        "description",
        "failure_code",
        "failure_message",
        "redeemed_at",
        "failed_at",
        "reversed_at",
        "cancelled_at",
        "metadata",
    }

    UPDATABLE_FIELDS = {
        "payment",
        "payment_id",
        "external_reference",
        "amount",
        "currency",
        "redeemed_by",
        "beneficiary_reference",
        "beneficiary_name",
        "customer_email",
        "customer_phone",
        "quantity",
        "description",
        "metadata",
    }

    TERMINAL_STATUSES = {
        PaymentLinkRedemption.Status.REDEEMED,
        PaymentLinkRedemption.Status.FAILED,
        PaymentLinkRedemption.Status.REVERSED,
        PaymentLinkRedemption.Status.CANCELLED,
    }

    @classmethod
    def get_queryset(cls, *, select_related: bool = True):
        return get_payment_link_redemption_queryset(
            select_related=select_related,
        )

    @classmethod
    def get_by_id(
        cls,
        redemption_id: UUID | str,
        *,
        select_related: bool = True,
    ) -> PaymentLinkRedemption | None:
        return get_payment_link_redemption_by_id(
            redemption_id,
            select_related=select_related,
        )

    @classmethod
    def get_by_id_or_raise(
        cls,
        redemption_id: UUID | str,
        *,
        select_related: bool = True,
    ) -> PaymentLinkRedemption:
        return get_payment_link_redemption_by_id_or_raise(
            redemption_id,
            select_related=select_related,
        )

    @classmethod
    def get_by_reference(
        cls,
        reference: str,
        *,
        select_related: bool = True,
    ) -> PaymentLinkRedemption | None:
        return get_payment_link_redemption_by_reference(
            reference,
            select_related=select_related,
        )

    @classmethod
    def get_by_external_reference(
        cls,
        external_reference: str,
        *,
        organization_id: UUID | str | None = None,
        select_related: bool = True,
    ) -> PaymentLinkRedemption | None:
        return get_payment_link_redemption_by_external_reference(
            external_reference,
            organization_id=organization_id,
            select_related=select_related,
        )

    @classmethod
    def get_by_idempotency_key(
        cls,
        idempotency_key: str,
        *,
        organization_id: UUID | str,
        select_related: bool = True,
    ) -> PaymentLinkRedemption | None:
        return get_payment_link_redemption_by_idempotency_key(
            idempotency_key,
            organization_id=organization_id,
            select_related=select_related,
        )

    @classmethod
    def get_redemptions(cls, **filters: Any):
        return get_payment_link_redemptions(**filters)

    @classmethod
    def get_pending_redemptions(cls, **filters: Any):
        return get_pending_payment_link_redemptions(**filters)

    @classmethod
    def get_active_redemptions(cls, **filters: Any):
        return get_active_payment_link_redemptions(**filters)

    @classmethod
    def get_redeemed_redemptions(cls, **filters: Any):
        return get_redeemed_payment_link_redemptions(**filters)

    @classmethod
    def get_successful_redemptions(cls, **filters: Any):
        return get_successful_payment_link_redemptions(**filters)

    @classmethod
    def get_failed_redemptions(cls, **filters: Any):
        return get_failed_payment_link_redemptions(**filters)

    @classmethod
    def get_reversed_redemptions(cls, **filters: Any):
        return get_reversed_payment_link_redemptions(**filters)

    @classmethod
    def get_cancelled_redemptions(cls, **filters: Any):
        return get_cancelled_payment_link_redemptions(**filters)

    @classmethod
    def get_terminal_redemptions(cls, **filters: Any):
        return get_terminal_payment_link_redemptions(**filters)

    @classmethod
    def get_reversible_redemptions(cls, **filters: Any):
        return get_reversible_payment_link_redemptions(**filters)

    @classmethod
    def get_for_payment_link(
        cls,
        payment_link_id: UUID | str,
        **filters: Any,
    ):
        return get_payment_link_redemptions_for_payment_link(
            payment_link_id,
            **filters,
        )

    @classmethod
    def get_for_payment(
        cls,
        payment_id: UUID | str,
        **filters: Any,
    ):
        return get_payment_link_redemptions_for_payment(
            payment_id,
            **filters,
        )

    @classmethod
    def get_for_organization(
        cls,
        organization_id: UUID | str,
        **filters: Any,
    ):
        return get_payment_link_redemptions_for_organization(
            organization_id,
            **filters,
        )

    @classmethod
    def get_for_context(
        cls,
        context_id: UUID | str,
        **filters: Any,
    ):
        return get_payment_link_redemptions_for_context(
            context_id,
            **filters,
        )

    @classmethod
    def get_for_customer(
        cls,
        *,
        customer_email: str | None = None,
        customer_phone: str | None = None,
        organization_id: UUID | str | None = None,
        **filters: Any,
    ):
        return get_payment_link_redemptions_for_customer(
            customer_email=customer_email,
            customer_phone=customer_phone,
            organization_id=organization_id,
            **filters,
        )

    @classmethod
    def get_for_beneficiary(
        cls,
        beneficiary_reference: str,
        *,
        organization_id: UUID | str | None = None,
        **filters: Any,
    ):
        return get_payment_link_redemptions_for_beneficiary(
            beneficiary_reference,
            organization_id=organization_id,
            **filters,
        )

    @classmethod
    def get_by_currency(cls, currency: str, **filters: Any):
        return get_payment_link_redemptions_by_currency(
            currency,
            **filters,
        )

    @classmethod
    def get_by_amount_range(
        cls,
        minimum: Decimal | int | str,
        maximum: Decimal | int | str,
        **filters: Any,
    ):
        return get_payment_link_redemptions_by_amount_range(
            minimum,
            maximum,
            **filters,
        )

    @classmethod
    def get_created_between(cls, start, end, **filters: Any):
        return get_payment_link_redemptions_created_between(
            start,
            end,
            **filters,
        )

    @classmethod
    def get_recent_redemptions(
        cls,
        *,
        days: int = 30,
        organization_id: UUID | str | None = None,
        **filters: Any,
    ):
        return get_recent_payment_link_redemptions(
            days=days,
            organization_id=organization_id,
            **filters,
        )

    @classmethod
    def get_with_failures(
        cls,
        *,
        organization_id: UUID | str | None = None,
        **filters: Any,
    ):
        return get_payment_link_redemptions_with_failures(
            organization_id=organization_id,
            **filters,
        )

    @classmethod
    def get_with_external_references(
        cls,
        *,
        organization_id: UUID | str | None = None,
        **filters: Any,
    ):
        return get_payment_link_redemptions_with_external_references(
            organization_id=organization_id,
            **filters,
        )

    @classmethod
    def get_without_payment(cls, **filters: Any):
        return get_payment_link_redemptions_without_payment(**filters)

    @classmethod
    def get_with_payment(cls, **filters: Any):
        return get_payment_link_redemptions_with_payment(**filters)

    @classmethod
    def get_with_beneficiary(cls, **filters: Any):
        return get_payment_link_redemptions_with_beneficiary(**filters)

    @classmethod
    def get_for_email_domain(
        cls,
        domain: str,
        *,
        organization_id: UUID | str | None = None,
        **filters: Any,
    ):
        return get_payment_link_redemptions_for_email_domain(
            domain,
            organization_id=organization_id,
            **filters,
        )

    @classmethod
    def get_count(cls, **filters: Any) -> int:
        return get_payment_link_redemption_count(**filters)

    @classmethod
    def get_amount_total(cls, **filters: Any) -> Decimal:
        return get_payment_link_redemption_amount_total(**filters)

    @classmethod
    def get_quantity_total(cls, **filters: Any) -> int:
        return get_payment_link_redemption_quantity_total(**filters)

    @classmethod
    def get_status_counts(cls, **filters: Any) -> dict[str, int]:
        return get_payment_link_redemption_status_counts(**filters)

    @classmethod
    def get_status_counts_by_organization(
        cls,
        organization_id: UUID | str,
    ) -> dict[str, int]:
        return get_payment_link_redemption_status_counts_by_organization(
            organization_id,
        )

    @classmethod
    def get_currency_totals(cls, **filters: Any) -> dict[str, Decimal]:
        return get_payment_link_redemption_currency_totals(**filters)

    @classmethod
    def exists(cls, **filters: Any) -> bool:
        return payment_link_redemption_exists(**filters)

    @classmethod
    def get_choices(cls) -> list[tuple[str, str]]:
        return get_payment_link_redemption_choices()

    @classmethod
    @transaction.atomic
    def create(
        cls,
        *,
        payment_link_id: UUID | str,
        **data: Any,
    ) -> PaymentLinkRedemption:
        """
        Create a pending redemption.

        Organization and context are inherited from the payment link unless
        explicitly supplied. An idempotency key is unique within an
        organization and returns the existing redemption when reused.
        """
        cls._validate_fields(data, cls.CREATE_FIELDS)

        if not payment_link_id:
            raise ValidationError(
                {"payment_link_id": "A payment link is required."}
            )

        payment_link_model = (
            PaymentLinkRedemption._meta
            .get_field("payment_link")
            .remote_field.model
        )

        try:
            payment_link = (
                payment_link_model.objects.select_for_update().get(
                    pk=payment_link_id,
                )
            )
        except payment_link_model.DoesNotExist as exc:
            raise ValidationError(
                {"payment_link_id": "The selected payment link does not exist."}
            ) from exc

        organization_id = data.get(
            "organization_id",
            getattr(payment_link, "organization_id", None),
        )
        context_id = data.get(
            "context_id",
            getattr(payment_link, "context_id", None),
        )

        if organization_id is None:
            raise ValidationError(
                {"organization_id": "An organization is required."}
            )

        idempotency_key = data.get("idempotency_key", "")
        if idempotency_key:
            existing = get_payment_link_redemption_by_idempotency_key(
                idempotency_key,
                organization_id=organization_id,
            )
            if existing is not None:
                return existing

        values = dict(data)
        values.pop("organization_id", None)
        values.pop("context_id", None)

        values.setdefault(
            "reference",
            f"PLR-{uuid.uuid4().hex.upper()}",
        )
        values.setdefault("status", PaymentLinkRedemption.Status.PENDING)

        redemption = PaymentLinkRedemption(
            payment_link=payment_link,
            organization_id=organization_id,
            context_id=context_id,
            **values,
        )

        redemption.full_clean()
        try:
            redemption.save(force_insert=True)
        except IntegrityError:
            if idempotency_key:
                existing = get_payment_link_redemption_by_idempotency_key(
                    idempotency_key,
                    organization_id=organization_id,
                )
                if existing is not None:
                    return existing
            raise

        return redemption

    @classmethod
    @transaction.atomic
    def update(
        cls,
        redemption_id: UUID | str,
        **updates: Any,
    ) -> PaymentLinkRedemption:
        """
        Update editable details on a pending redemption.

        Lifecycle status and lifecycle timestamps must be changed through
        their dedicated transition methods.
        """
        cls._validate_fields(updates, cls.UPDATABLE_FIELDS)

        redemption = cls._get_locked_redemption(redemption_id)
        cls._ensure_status(
            redemption,
            allowed_statuses={PaymentLinkRedemption.Status.PENDING},
            operation="update",
        )

        cls._apply_updates(redemption, updates)
        redemption.full_clean()
        redemption.save()

        return redemption

    @classmethod
    @transaction.atomic
    def redeem(
        cls,
        redemption_id: UUID | str,
        *,
        payment: Any = None,
        payment_id: UUID | str | None = None,
        redeemed_by: str | None = None,
        external_reference: str | None = None,
        redeemed_at=None,
        metadata: dict[str, Any] | None = None,
    ) -> PaymentLinkRedemption:
        """
        Complete a pending redemption.

        An optional payment must belong to the same payment link and match
        the redemption's organization, context, currency, and amount rules.
        """
        redemption = cls._get_locked_redemption(redemption_id)
        cls._ensure_status(
            redemption,
            allowed_statuses={PaymentLinkRedemption.Status.PENDING},
            operation="redeem",
        )

        if payment is not None and payment_id is not None:
            raise ValidationError(
                {"payment": "Provide payment or payment_id, not both."}
            )

        if payment is not None:
            redemption.payment = payment
        elif payment_id is not None:
            redemption.payment_id = payment_id

        if redeemed_by is not None:
            redemption.redeemed_by = redeemed_by
        if external_reference is not None:
            redemption.external_reference = external_reference

        redemption.redeemed_at = redeemed_at or timezone.now()
        redemption.status = PaymentLinkRedemption.Status.REDEEMED

        if metadata is not None:
            cls._validate_metadata(metadata)
            redemption.metadata = {
                **(redemption.metadata or {}),
                **metadata,
            }

        redemption.full_clean()
        redemption.save()

        return redemption

    @classmethod
    @transaction.atomic
    def fail(
        cls,
        redemption_id: UUID | str,
        *,
        failure_code: str,
        failure_message: str = "",
        failed_at=None,
    ) -> PaymentLinkRedemption:
        """Mark a pending redemption as failed."""
        if not failure_code or not failure_code.strip():
            raise ValidationError(
                {"failure_code": "A failure code is required."}
            )

        redemption = cls._get_locked_redemption(redemption_id)
        cls._ensure_status(
            redemption,
            allowed_statuses={PaymentLinkRedemption.Status.PENDING},
            operation="fail",
        )

        redemption.status = PaymentLinkRedemption.Status.FAILED
        redemption.failure_code = failure_code
        redemption.failure_message = failure_message
        redemption.failed_at = failed_at or timezone.now()

        redemption.full_clean()
        redemption.save()

        return redemption

    @classmethod
    @transaction.atomic
    def reverse(
        cls,
        redemption_id: UUID | str,
        *,
        reversed_at=None,
        metadata: dict[str, Any] | None = None,
    ) -> PaymentLinkRedemption:
        """Reverse a previously redeemed redemption."""
        redemption = cls._get_locked_redemption(redemption_id)
        cls._ensure_status(
            redemption,
            allowed_statuses={PaymentLinkRedemption.Status.REDEEMED},
            operation="reverse",
        )

        redemption.status = PaymentLinkRedemption.Status.REVERSED
        redemption.reversed_at = reversed_at or timezone.now()

        if metadata is not None:
            cls._validate_metadata(metadata)
            redemption.metadata = {
                **(redemption.metadata or {}),
                **metadata,
            }

        redemption.full_clean()
        redemption.save()

        return redemption

    @classmethod
    @transaction.atomic
    def cancel(
        cls,
        redemption_id: UUID | str,
        *,
        cancelled_at=None,
    ) -> PaymentLinkRedemption:
        """Cancel a pending redemption."""
        redemption = cls._get_locked_redemption(redemption_id)
        cls._ensure_status(
            redemption,
            allowed_statuses={PaymentLinkRedemption.Status.PENDING},
            operation="cancel",
        )

        redemption.status = PaymentLinkRedemption.Status.CANCELLED
        redemption.cancelled_at = cancelled_at or timezone.now()

        redemption.full_clean()
        redemption.save()

        return redemption

    @classmethod
    @transaction.atomic
    def delete(cls, redemption_id: UUID | str) -> None:
        """
        Delete a redemption only while it is pending.

        Completed, failed, reversed, and cancelled records remain available
        as audit history.
        """
        redemption = cls._get_locked_redemption(redemption_id)
        cls._ensure_status(
            redemption,
            allowed_statuses={PaymentLinkRedemption.Status.PENDING},
            operation="delete",
        )
        redemption.delete()

    @classmethod
    def _get_locked_redemption(
        cls,
        redemption_id: UUID | str,
    ) -> PaymentLinkRedemption:
        if not redemption_id:
            raise ValidationError(
                {"redemption_id": "A redemption ID is required."}
            )

        try:
            return (
                PaymentLinkRedemption.objects.select_for_update()
                .select_related("payment_link", "payment")
                .get(pk=redemption_id)
            )
        except PaymentLinkRedemption.DoesNotExist as exc:
            raise PaymentLinkRedemption.DoesNotExist(
                f"Payment link redemption '{redemption_id}' does not exist."
            ) from exc

    @classmethod
    def _ensure_status(
        cls,
        redemption: PaymentLinkRedemption,
        *,
        allowed_statuses: set[str],
        operation: str,
    ) -> None:
        if redemption.status not in allowed_statuses:
            allowed_labels = ", ".join(
                status.replace("_", " ") for status in sorted(allowed_statuses)
            )
            raise ValidationError(
                {
                    "status": (
                        f"Cannot {operation} a redemption with status "
                        f"'{redemption.status}'. Allowed status: "
                        f"{allowed_labels}."
                    )
                }
            )

    @classmethod
    def _validate_fields(
        cls,
        data: dict[str, Any],
        allowed_fields: set[str],
    ) -> None:
        unsupported_fields = set(data) - allowed_fields
        if unsupported_fields:
            raise ValidationError(
                {
                    field: "This field cannot be supplied for this operation."
                    for field in sorted(unsupported_fields)
                }
            )

    @classmethod
    def _apply_updates(
        cls,
        redemption: PaymentLinkRedemption,
        updates: dict[str, Any],
    ) -> None:
        for field, value in updates.items():
            if field == "payment_id":
                redemption.payment_id = value
            else:
                setattr(redemption, field, value)

    @staticmethod
    def _validate_metadata(metadata: Any) -> None:
        if not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": "Redemption metadata must be a dictionary."}
            )

    @staticmethod
    def _to_decimal(value: Decimal | int | str) -> Decimal:
        try:
            amount = Decimal(str(value))
        except (InvalidOperation, TypeError, ValueError) as exc:
            raise ValidationError(
                {"amount": "A valid decimal amount is required."}
            ) from exc

        if not amount.is_finite():
            raise ValidationError(
                {"amount": "The amount must be a finite decimal value."}
            )

        return amount