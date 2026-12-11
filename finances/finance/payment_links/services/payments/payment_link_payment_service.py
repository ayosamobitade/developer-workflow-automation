from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_links.models.payments.payment_link_payment import (
    PaymentLinkPayment,
)
from core.finance.payment_links.selectors.payments.payment_link_payment_selector import (
    get_cancelled_payment_link_payments,
    get_expired_payment_link_payments,
    get_failed_payment_link_payments,
    get_partially_refunded_payment_link_payments,
    get_payment_link_payment_amounts,
    get_payment_link_payment_by_id,
    get_payment_link_payment_by_id_or_raise,
    get_payment_link_payment_by_idempotency_key,
    get_payment_link_payment_by_provider_reference,
    get_payment_link_payment_by_reference,
    get_payment_link_payment_channel_choices,
    get_payment_link_payment_channel_counts,
    get_payment_link_payment_count,
    get_payment_link_payment_queryset,
    get_payment_link_payment_status_choices,
    get_payment_link_payment_status_counts,
    get_payment_link_payment_total_amount,
    get_payment_link_payment_total_net_amount,
    get_payment_link_payment_total_refunded_amount,
    get_payment_link_payments,
    get_payment_link_payments_by_channel,
    get_payment_link_payments_by_currency,
    get_payment_link_payments_for_context,
    get_payment_link_payments_for_customer,
    get_payment_link_payments_for_organization,
    get_payment_link_payments_for_payment_link,
    get_payment_link_payments_for_payment_method,
    get_payment_link_payments_for_provider,
    get_pending_payment_link_payments,
    get_processing_payment_link_payments,
    get_refundable_payment_link_payments,
    get_refunded_payment_link_payments,
    get_successful_payment_link_payments,
    get_terminal_payment_link_payments,
    payment_link_payment_exists,
)


class PaymentLinkPaymentService:
    """
    Business operations for payment-link transactions.

    All writes are transactional and lock the payment row when changing an
    existing transaction. Provider credentials and authentication secrets
    must be managed by the secure credentials facility, never stored here.
    """

    CREATE_FIELDS = {
        "payment_method",
        "payment_method_id",
        "provider",
        "provider_id",
        "organization_id",
        "context_id",
        "reference",
        "provider_reference",
        "idempotency_key",
        "payment_channel",
        "amount",
        "currency",
        "provider_fee",
        "platform_fee",
        "total_fee",
        "net_amount",
        "customer_name",
        "customer_email",
        "customer_phone",
        "description",
        "expires_at",
        "metadata",
    }

    UPDATABLE_FIELDS = {
        "payment_method",
        "payment_method_id",
        "provider",
        "provider_id",
        "provider_reference",
        "payment_channel",
        "amount",
        "currency",
        "provider_fee",
        "platform_fee",
        "total_fee",
        "net_amount",
        "customer_name",
        "customer_email",
        "customer_phone",
        "description",
        "failure_code",
        "failure_message",
        "provider_response_code",
        "provider_response_message",
        "expires_at",
        "metadata",
    }

    PROCESSABLE_STATUSES = {
        PaymentLinkPayment.Status.PENDING,
    }

    REFUNDABLE_STATUSES = {
        PaymentLinkPayment.Status.SUCCEEDED,
        PaymentLinkPayment.Status.PARTIALLY_REFUNDED,
    }

    TERMINAL_STATUSES = {
        PaymentLinkPayment.Status.SUCCEEDED,
        PaymentLinkPayment.Status.FAILED,
        PaymentLinkPayment.Status.CANCELLED,
        PaymentLinkPayment.Status.EXPIRED,
        PaymentLinkPayment.Status.REFUNDED,
    }

    @classmethod
    def get_queryset(
        cls,
        *,
        select_related: bool = True,
        prefetch_related: bool = False,
    ) -> QuerySet[PaymentLinkPayment]:
        return get_payment_link_payment_queryset(
            select_related=select_related,
            prefetch_related=prefetch_related,
        )

    @classmethod
    def get_by_id(cls, payment_id: Any) -> PaymentLinkPayment | None:
        return get_payment_link_payment_by_id(payment_id)

    @classmethod
    def get_by_id_or_raise(cls, payment_id: Any) -> PaymentLinkPayment:
        return get_payment_link_payment_by_id_or_raise(payment_id)

    @classmethod
    def get_by_reference(cls, reference: str) -> PaymentLinkPayment | None:
        return get_payment_link_payment_by_reference(reference)

    @classmethod
    def get_by_provider_reference(
        cls,
        provider_reference: str,
        *,
        provider_id: Any = None,
    ) -> PaymentLinkPayment | None:
        return get_payment_link_payment_by_provider_reference(
            provider_reference,
            provider_id=provider_id,
        )

    @classmethod
    def get_by_idempotency_key(
        cls,
        idempotency_key: str,
        *,
        organization_id: Any,
    ) -> PaymentLinkPayment | None:
        return get_payment_link_payment_by_idempotency_key(
            idempotency_key,
            organization_id=organization_id,
        )

    @classmethod
    def get_payments(cls, **filters) -> QuerySet[PaymentLinkPayment]:
        return get_payment_link_payments(**filters)

    @classmethod
    def get_pending_payments(
        cls,
        *,
        payment_link_id: Any = None,
        organization_id: Any = None,
    ) -> QuerySet[PaymentLinkPayment]:
        return get_pending_payment_link_payments(
            payment_link_id=payment_link_id,
            organization_id=organization_id,
        )

    @classmethod
    def get_processing_payments(
        cls,
        *,
        payment_link_id: Any = None,
        organization_id: Any = None,
    ) -> QuerySet[PaymentLinkPayment]:
        return get_processing_payment_link_payments(
            payment_link_id=payment_link_id,
            organization_id=organization_id,
        )

    @classmethod
    def get_successful_payments(
        cls,
        *,
        payment_link_id: Any = None,
        organization_id: Any = None,
    ) -> QuerySet[PaymentLinkPayment]:
        return get_successful_payment_link_payments(
            payment_link_id=payment_link_id,
            organization_id=organization_id,
        )

    @classmethod
    def get_failed_payments(
        cls,
        *,
        payment_link_id: Any = None,
        organization_id: Any = None,
    ) -> QuerySet[PaymentLinkPayment]:
        return get_failed_payment_link_payments(
            payment_link_id=payment_link_id,
            organization_id=organization_id,
        )

    @classmethod
    def get_cancelled_payments(
        cls,
        *,
        payment_link_id: Any = None,
        organization_id: Any = None,
    ) -> QuerySet[PaymentLinkPayment]:
        return get_cancelled_payment_link_payments(
            payment_link_id=payment_link_id,
            organization_id=organization_id,
        )

    @classmethod
    def get_expired_payments(
        cls,
        *,
        payment_link_id: Any = None,
        organization_id: Any = None,
    ) -> QuerySet[PaymentLinkPayment]:
        return get_expired_payment_link_payments(
            payment_link_id=payment_link_id,
            organization_id=organization_id,
        )

    @classmethod
    def get_refunded_payments(
        cls,
        *,
        payment_link_id: Any = None,
        organization_id: Any = None,
    ) -> QuerySet[PaymentLinkPayment]:
        return get_refunded_payment_link_payments(
            payment_link_id=payment_link_id,
            organization_id=organization_id,
        )

    @classmethod
    def get_partially_refunded_payments(
        cls,
        *,
        payment_link_id: Any = None,
        organization_id: Any = None,
    ) -> QuerySet[PaymentLinkPayment]:
        return get_partially_refunded_payment_link_payments(
            payment_link_id=payment_link_id,
            organization_id=organization_id,
        )

    @classmethod
    def get_terminal_payments(
        cls,
        *,
        payment_link_id: Any = None,
        organization_id: Any = None,
    ) -> QuerySet[PaymentLinkPayment]:
        return get_terminal_payment_link_payments(
            payment_link_id=payment_link_id,
            organization_id=organization_id,
        )

    @classmethod
    def get_refundable_payments(
        cls,
        *,
        payment_link_id: Any = None,
        organization_id: Any = None,
    ) -> QuerySet[PaymentLinkPayment]:
        return get_refundable_payment_link_payments(
            payment_link_id=payment_link_id,
            organization_id=organization_id,
        )

    @classmethod
    def get_payments_by_channel(
        cls,
        payment_channel: str,
    ) -> QuerySet[PaymentLinkPayment]:
        return get_payment_link_payments_by_channel(payment_channel)

    @classmethod
    def get_payments_by_currency(
        cls,
        currency: str,
    ) -> QuerySet[PaymentLinkPayment]:
        return get_payment_link_payments_by_currency(currency)

    @classmethod
    def get_payments_for_payment_link(
        cls,
        payment_link_id: Any,
    ) -> QuerySet[PaymentLinkPayment]:
        return get_payment_link_payments_for_payment_link(payment_link_id)

    @classmethod
    def get_payments_for_payment_method(
        cls,
        payment_method_id: Any,
    ) -> QuerySet[PaymentLinkPayment]:
        return get_payment_link_payments_for_payment_method(payment_method_id)

    @classmethod
    def get_payments_for_provider(
        cls,
        provider_id: Any,
    ) -> QuerySet[PaymentLinkPayment]:
        return get_payment_link_payments_for_provider(provider_id)

    @classmethod
    def get_payments_for_organization(
        cls,
        organization_id: Any,
    ) -> QuerySet[PaymentLinkPayment]:
        return get_payment_link_payments_for_organization(organization_id)

    @classmethod
    def get_payments_for_context(
        cls,
        context_id: Any,
    ) -> QuerySet[PaymentLinkPayment]:
        return get_payment_link_payments_for_context(context_id)

    @classmethod
    def get_payments_for_customer(
        cls,
        *,
        customer_email: str | None = None,
        customer_phone: str | None = None,
    ) -> QuerySet[PaymentLinkPayment]:
        return get_payment_link_payments_for_customer(
            customer_email=customer_email,
            customer_phone=customer_phone,
        )

    @classmethod
    def get_count(cls, **filters) -> int:
        return get_payment_link_payment_count(**filters)

    @classmethod
    def get_amounts(cls, **filters) -> dict[str, Decimal | int]:
        return get_payment_link_payment_amounts(**filters)

    @classmethod
    def get_total_amount(cls, **filters) -> Decimal:
        return get_payment_link_payment_total_amount(**filters)

    @classmethod
    def get_total_net_amount(cls, **filters) -> Decimal:
        return get_payment_link_payment_total_net_amount(**filters)

    @classmethod
    def get_total_refunded_amount(cls, **filters) -> Decimal:
        return get_payment_link_payment_total_refunded_amount(**filters)

    @classmethod
    def exists(
        cls,
        *,
        payment_id: Any = None,
        reference: str | None = None,
        provider_reference: str | None = None,
        idempotency_key: str | None = None,
        organization_id: Any = None,
    ) -> bool:
        return payment_link_payment_exists(
            payment_id=payment_id,
            reference=reference,
            provider_reference=provider_reference,
            idempotency_key=idempotency_key,
            organization_id=organization_id,
        )

    @classmethod
    def get_status_choices(cls) -> list[tuple[str, str]]:
        return get_payment_link_payment_status_choices()

    @classmethod
    def get_channel_choices(cls) -> list[tuple[str, str]]:
        return get_payment_link_payment_channel_choices()

    @classmethod
    def get_status_counts(cls, **filters) -> dict[str, int]:
        return get_payment_link_payment_status_counts(**filters)

    @classmethod
    def get_channel_counts(cls, **filters) -> dict[str, int]:
        return get_payment_link_payment_channel_counts(**filters)

    @classmethod
    @transaction.atomic
    def create(
        cls,
        *,
        payment_link_id: Any,
        **data,
    ) -> PaymentLinkPayment:
        """
        Create a pending payment for an existing payment link.

        Organization and context identifiers default to the corresponding
        values on the payment link when those attributes are available.
        The caller may provide explicit identifiers when the link model does
        not expose them, but model validation still enforces consistency.
        """
        cls._validate_fields(data, cls.CREATE_FIELDS, "create")

        if payment_link_id is None:
            raise ValidationError(
                {"payment_link": "A payment link is required."}
            )

        payment_link_model = (
            PaymentLinkPayment._meta.get_field("payment_link")
            .remote_field.model
        )

        try:
            payment_link = payment_link_model.objects.select_for_update().get(
                pk=payment_link_id
            )
        except payment_link_model.DoesNotExist as exc:
            raise ValidationError(
                {"payment_link": "The specified payment link does not exist."}
            ) from exc

        organization_id = data.pop(
            "organization_id",
            getattr(payment_link, "organization_id", None),
        )
        context_id = data.pop(
            "context_id",
            getattr(payment_link, "context_id", None),
        )

        if organization_id is None:
            raise ValidationError(
                {
                    "organization_id": (
                        "An organization identifier is required to create "
                        "a payment."
                    )
                }
            )

        idempotency_key = data.get("idempotency_key", "")
        if idempotency_key:
            existing = cls.get_by_idempotency_key(
                idempotency_key,
                organization_id=organization_id,
            )
            if existing is not None:
                return existing

        amount = cls._to_decimal(data.get("amount"), "amount")
        provider_fee = cls._to_decimal(
            data.get("provider_fee", Decimal("0.00")),
            "provider_fee",
        )
        platform_fee = cls._to_decimal(
            data.get("platform_fee", Decimal("0.00")),
            "platform_fee",
        )
        total_fee = provider_fee + platform_fee

        if total_fee > amount:
            raise ValidationError(
                {"total_fee": "Total fees cannot exceed the payment amount."}
            )

        data.setdefault("provider_fee", provider_fee)
        data.setdefault("platform_fee", platform_fee)
        data.setdefault("total_fee", total_fee)
        data.setdefault("net_amount", amount - total_fee)
        data.setdefault("refunded_amount", Decimal("0.00"))
        data.setdefault("provider_reference", "")
        data.setdefault("idempotency_key", "")
        data.setdefault("payment_channel", PaymentLinkPayment.PaymentChannel.ONLINE)
        data.setdefault("customer_name", "")
        data.setdefault("customer_email", "")
        data.setdefault("customer_phone", "")
        data.setdefault("description", "")
        data.setdefault("metadata", {})

        payment = PaymentLinkPayment(
            payment_link=payment_link,
            organization_id=organization_id,
            context_id=context_id,
            status=PaymentLinkPayment.Status.PENDING,
            **data,
        )

        try:
            payment.full_clean()
            payment.save()
        except IntegrityError as exc:
            if idempotency_key:
                existing = cls.get_by_idempotency_key(
                    idempotency_key,
                    organization_id=organization_id,
                )
                if existing is not None:
                    return existing
            raise ValidationError(
                {"reference": "A payment with this reference already exists."}
            ) from exc

        return payment

    @classmethod
    @transaction.atomic
    def update(
        cls,
        payment_id: Any,
        **updates,
    ) -> PaymentLinkPayment:
        cls._validate_fields(updates, cls.UPDATABLE_FIELDS, "update")

        payment = cls._get_locked_payment(payment_id)

        if payment.status not in {
            PaymentLinkPayment.Status.PENDING,
            PaymentLinkPayment.Status.PROCESSING,
        }:
            raise ValidationError(
                "Only pending or processing payments can be updated."
            )

        cls._apply_updates(payment, updates)
        payment.full_clean()
        payment.save()

        return payment

    @classmethod
    @transaction.atomic
    def start_processing(
        cls,
        payment_id: Any,
        *,
        provider: Any = None,
        provider_id: Any = None,
        payment_method: Any = None,
        payment_method_id: Any = None,
        provider_reference: str | None = None,
        provider_response_code: str = "",
        provider_response_message: str = "",
    ) -> PaymentLinkPayment:
        payment = cls._get_locked_payment(payment_id)
        cls._ensure_status(
            payment,
            {PaymentLinkPayment.Status.PENDING},
            "start processing",
        )

        if provider is not None:
            payment.provider = provider
        elif provider_id is not None:
            payment.provider_id = provider_id

        if payment_method is not None:
            payment.payment_method = payment_method
        elif payment_method_id is not None:
            payment.payment_method_id = payment_method_id

        if provider_reference is not None:
            payment.provider_reference = provider_reference

        payment.provider_response_code = provider_response_code
        payment.provider_response_message = provider_response_message
        payment.status = PaymentLinkPayment.Status.PROCESSING

        payment.full_clean()
        payment.save()

        return payment

    @classmethod
    @transaction.atomic
    def mark_succeeded(
        cls,
        payment_id: Any,
        *,
        paid_at=None,
        provider_reference: str | None = None,
        provider_response_code: str = "",
        provider_response_message: str = "",
        provider_fee: Decimal | int | str | None = None,
        platform_fee: Decimal | int | str | None = None,
    ) -> PaymentLinkPayment:
        payment = cls._get_locked_payment(payment_id)
        cls._ensure_status(
            payment,
            {
                PaymentLinkPayment.Status.PENDING,
                PaymentLinkPayment.Status.PROCESSING,
            },
            "mark successful",
        )

        if provider_fee is not None:
            payment.provider_fee = cls._to_decimal(
                provider_fee,
                "provider_fee",
            )

        if platform_fee is not None:
            payment.platform_fee = cls._to_decimal(
                platform_fee,
                "platform_fee",
            )

        payment.total_fee = payment.provider_fee + payment.platform_fee
        if payment.total_fee > payment.amount:
            raise ValidationError(
                {"total_fee": "Total fees cannot exceed the payment amount."}
            )

        payment.net_amount = payment.amount - payment.total_fee
        payment.status = PaymentLinkPayment.Status.SUCCEEDED
        payment.paid_at = paid_at or timezone.now()
        payment.failed_at = None
        payment.cancelled_at = None
        payment.failure_code = ""
        payment.failure_message = ""

        if provider_reference is not None:
            payment.provider_reference = provider_reference

        payment.provider_response_code = provider_response_code
        payment.provider_response_message = provider_response_message

        payment.full_clean()
        payment.save()

        return payment

    @classmethod
    @transaction.atomic
    def mark_failed(
        cls,
        payment_id: Any,
        *,
        failure_code: str = "",
        failure_message: str = "",
        provider_response_code: str = "",
        provider_response_message: str = "",
        provider_reference: str | None = None,
        failed_at=None,
    ) -> PaymentLinkPayment:
        payment = cls._get_locked_payment(payment_id)
        cls._ensure_status(
            payment,
            {
                PaymentLinkPayment.Status.PENDING,
                PaymentLinkPayment.Status.PROCESSING,
            },
            "mark failed",
        )

        payment.status = PaymentLinkPayment.Status.FAILED
        payment.failed_at = failed_at or timezone.now()
        payment.failure_code = failure_code
        payment.failure_message = failure_message
        payment.provider_response_code = provider_response_code
        payment.provider_response_message = provider_response_message

        if provider_reference is not None:
            payment.provider_reference = provider_reference

        payment.full_clean()
        payment.save()

        return payment

    @classmethod
    @transaction.atomic
    def cancel(
        cls,
        payment_id: Any,
        *,
        reason: str = "",
        cancelled_at=None,
    ) -> PaymentLinkPayment:
        payment = cls._get_locked_payment(payment_id)
        cls._ensure_status(
            payment,
            {
                PaymentLinkPayment.Status.PENDING,
                PaymentLinkPayment.Status.PROCESSING,
            },
            "cancel",
        )

        payment.status = PaymentLinkPayment.Status.CANCELLED
        payment.cancelled_at = cancelled_at or timezone.now()

        if reason:
            payment.failure_message = reason

        payment.full_clean()
        payment.save()

        return payment

    @classmethod
    @transaction.atomic
    def expire(
        cls,
        payment_id: Any,
        *,
        expired_at=None,
    ) -> PaymentLinkPayment:
        payment = cls._get_locked_payment(payment_id)
        cls._ensure_status(
            payment,
            {
                PaymentLinkPayment.Status.PENDING,
                PaymentLinkPayment.Status.PROCESSING,
            },
            "expire",
        )

        now = expired_at or timezone.now()
        if payment.expires_at is not None and payment.expires_at > now:
            raise ValidationError(
                {"expires_at": "The payment has not reached its expiry time."}
            )

        payment.status = PaymentLinkPayment.Status.EXPIRED
        payment.full_clean()
        payment.save()

        return payment

    @classmethod
    @transaction.atomic
    def refund(
        cls,
        payment_id: Any,
        amount: Decimal | int | str | None = None,
        *,
        refunded_at=None,
        provider_reference: str | None = None,
        provider_response_code: str = "",
        provider_response_message: str = "",
    ) -> PaymentLinkPayment:
        """
        Record a successful full or partial refund.

        This method records the refund state after the refund has been
        confirmed by the payment provider. It does not initiate a provider
        refund request.
        """
        payment = cls._get_locked_payment(payment_id)
        cls._ensure_status(
            payment,
            cls.REFUNDABLE_STATUSES,
            "refund",
        )

        refund_amount = (
            payment.remaining_refundable_amount
            if amount is None
            else cls._to_decimal(amount, "amount")
        )

        if refund_amount <= Decimal("0.00"):
            raise ValidationError(
                {"amount": "Refund amount must be greater than zero."}
            )

        if refund_amount > payment.remaining_refundable_amount:
            raise ValidationError(
                {
                    "amount": (
                        "Refund amount cannot exceed the remaining "
                        "refundable balance."
                    )
                }
            )

        payment.refunded_amount += refund_amount

        if payment.refunded_amount == payment.amount:
            payment.status = PaymentLinkPayment.Status.REFUNDED
        else:
            payment.status = PaymentLinkPayment.Status.PARTIALLY_REFUNDED

        if provider_reference is not None:
            payment.provider_reference = provider_reference

        payment.provider_response_code = provider_response_code
        payment.provider_response_message = provider_response_message

        payment.full_clean()
        payment.save()

        return payment

    @classmethod
    @transaction.atomic
    def delete(cls, payment_id: Any) -> None:
        payment = cls._get_locked_payment(payment_id)

        if payment.status not in {
            PaymentLinkPayment.Status.PENDING,
            PaymentLinkPayment.Status.FAILED,
            PaymentLinkPayment.Status.CANCELLED,
            PaymentLinkPayment.Status.EXPIRED,
        }:
            raise ValidationError(
                "Only unprocessed or unsuccessful payments can be deleted."
            )

        payment.delete()

    @classmethod
    def _get_locked_payment(cls, payment_id: Any) -> PaymentLinkPayment:
        if payment_id is None:
            raise ValidationError(
                {"payment_id": "A payment identifier is required."}
            )

        try:
            return (
                PaymentLinkPayment.objects.select_for_update()
                .select_related(
                    "payment_link",
                    "payment_method",
                    "provider",
                )
                .get(pk=payment_id)
            )
        except PaymentLinkPayment.DoesNotExist as exc:
            raise ValidationError(
                {"payment_id": "The specified payment does not exist."}
            ) from exc

    @classmethod
    def _ensure_status(
        cls,
        payment: PaymentLinkPayment,
        allowed_statuses: set[str],
        operation: str,
    ) -> None:
        if payment.status not in allowed_statuses:
            allowed = ", ".join(sorted(allowed_statuses))
            raise ValidationError(
                {
                    "status": (
                        f"Cannot {operation} a payment with status "
                        f"'{payment.status}'. Allowed status values: {allowed}."
                    )
                }
            )

    @classmethod
    def _validate_fields(
        cls,
        data: dict[str, Any],
        allowed_fields: set[str],
        operation: str,
    ) -> None:
        unsupported = set(data) - allowed_fields
        if unsupported:
            raise ValidationError(
                {
                    "fields": (
                        f"Unsupported payment fields for {operation}: "
                        f"{', '.join(sorted(unsupported))}."
                    )
                }
            )

    @classmethod
    def _apply_updates(
        cls,
        payment: PaymentLinkPayment,
        updates: dict[str, Any],
    ) -> None:
        for field, value in updates.items():
            setattr(payment, field, value)

    @staticmethod
    def _to_decimal(value: Any, field: str) -> Decimal:
        if value is None:
            raise ValidationError(
                {field: "A monetary value is required."}
            )

        try:
            result = value if isinstance(value, Decimal) else Decimal(str(value))
        except (InvalidOperation, TypeError, ValueError) as exc:
            raise ValidationError(
                {field: "A valid decimal amount is required."}
            ) from exc

        if not result.is_finite():
            raise ValidationError(
                {field: "A finite decimal amount is required."}
            )

        return result