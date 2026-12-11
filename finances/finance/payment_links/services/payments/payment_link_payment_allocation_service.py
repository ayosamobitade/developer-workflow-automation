from __future__ import annotations

from decimal import Decimal
from typing import Any

from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_links.models.payments.payment_link_payment import (
    PaymentLinkPayment,
)
from core.finance.payment_links.models.payments.payment_link_payment_allocation import (
    PaymentLinkPaymentAllocation,
)
from core.finance.payment_links.selectors.payments.payment_link_payment_allocation_selector import (
    get_active_payment_link_payment_allocations,
    get_committed_payment_link_payment_allocations,
    get_failed_payment_link_payment_allocations,
    get_payment_link_payment_allocation_amounts,
    get_payment_link_payment_allocation_by_external_reference,
    get_payment_link_payment_allocation_by_id,
    get_payment_link_payment_allocation_by_id_or_raise,
    get_payment_link_payment_allocation_by_reference,
    get_payment_link_payment_allocation_choices,
    get_payment_link_payment_allocation_count,
    get_payment_link_payment_allocation_queryset,
    get_payment_link_payment_allocated_amount,
    get_payment_link_payment_allocation_type_choices,
    get_payment_link_payment_allocations,
    get_payment_link_payment_allocations_by_beneficiary,
    get_payment_link_payment_allocations_by_currency,
    get_payment_link_payment_allocations_by_type,
    get_payment_link_payment_allocations_for_context,
    get_payment_link_payment_allocations_for_organization,
    get_payment_link_payment_remaining_allocatable_amount,
    get_pending_payment_link_payment_allocations,
    get_settled_payment_link_payment_allocations,
    get_terminal_payment_link_payment_allocations,
    payment_link_payment_allocation_exists,
)


class PaymentLinkPaymentAllocationService:
    """
    Coordinate payment allocation creation, updates, lifecycle transitions,
    and read operations.

    Allocation writes lock the parent payment so concurrent allocation
    requests cannot independently commit amounts against the same available
    payment balance.
    """

    MODEL = PaymentLinkPaymentAllocation

    CREATE_FIELDS = {
        "reference",
        "allocation_type",
        "beneficiary_reference",
        "beneficiary_name",
        "destination_reference",
        "amount",
        "currency",
        "idempotency_key",
        "description",
        "external_reference",
        "metadata",
    }

    UPDATABLE_FIELDS = {
        "allocation_type",
        "beneficiary_reference",
        "beneficiary_name",
        "destination_reference",
        "amount",
        "description",
        "failure_code",
        "failure_message",
        "external_reference",
        "metadata",
    }

    STATUS_VALUES = set(MODEL.Status.values)
    ALLOCATION_TYPE_VALUES = set(MODEL.AllocationType.values)

    @classmethod
    def get_queryset(cls, *, select_related: bool = True, prefetch_related: bool = False):
        return get_payment_link_payment_allocation_queryset(
            select_related=select_related,
            prefetch_related=prefetch_related,
        )

    @classmethod
    def get_by_id(cls, allocation_id: Any):
        return get_payment_link_payment_allocation_by_id(allocation_id)

    @classmethod
    def get_by_id_or_raise(cls, allocation_id: Any):
        return get_payment_link_payment_allocation_by_id_or_raise(
            allocation_id,
        )

    @classmethod
    def get_by_reference(cls, reference: str):
        return get_payment_link_payment_allocation_by_reference(reference)

    @classmethod
    def get_by_external_reference(cls, external_reference: str):
        return get_payment_link_payment_allocation_by_external_reference(
            external_reference,
        )

    @classmethod
    def get_allocations(cls, **filters):
        return get_payment_link_payment_allocations(**filters)

    @classmethod
    def get_pending_allocations(cls, *, payment_id: Any = None):
        return get_pending_payment_link_payment_allocations(
            payment_id=payment_id,
        )

    @classmethod
    def get_committed_allocations(cls, *, payment_id: Any = None):
        return get_committed_payment_link_payment_allocations(
            payment_id=payment_id,
        )

    @classmethod
    def get_settled_allocations(cls, *, payment_id: Any = None):
        return get_settled_payment_link_payment_allocations(
            payment_id=payment_id,
        )

    @classmethod
    def get_failed_allocations(cls, *, payment_id: Any = None):
        return get_failed_payment_link_payment_allocations(
            payment_id=payment_id,
        )

    @classmethod
    def get_active_allocations(cls, *, payment_id: Any = None):
        return get_active_payment_link_payment_allocations(
            payment_id=payment_id,
        )

    @classmethod
    def get_terminal_allocations(cls, *, payment_id: Any = None):
        return get_terminal_payment_link_payment_allocations(
            payment_id=payment_id,
        )

    @classmethod
    def get_allocations_by_type(cls, allocation_type: str):
        return get_payment_link_payment_allocations_by_type(
            allocation_type,
        )

    @classmethod
    def get_allocations_by_beneficiary(cls, beneficiary_reference: str):
        return get_payment_link_payment_allocations_by_beneficiary(
            beneficiary_reference,
        )

    @classmethod
    def get_allocations_by_currency(cls, currency: str):
        return get_payment_link_payment_allocations_by_currency(currency)

    @classmethod
    def get_allocations_for_organization(cls, organization_id: Any):
        return get_payment_link_payment_allocations_for_organization(
            organization_id,
        )

    @classmethod
    def get_allocations_for_context(cls, context_id: Any):
        return get_payment_link_payment_allocations_for_context(context_id)

    @classmethod
    def get_count(cls, **filters) -> int:
        return get_payment_link_payment_allocation_count(**filters)

    @classmethod
    def get_amounts(cls, **filters) -> dict[str, Decimal]:
        return get_payment_link_payment_allocation_amounts(**filters)

    @classmethod
    def get_allocated_amount(cls, payment_id: Any) -> Decimal:
        return get_payment_link_payment_allocated_amount(payment_id)

    @classmethod
    def get_remaining_allocatable_amount(cls, payment_id: Any) -> Decimal:
        return get_payment_link_payment_remaining_allocatable_amount(
            payment_id,
        )

    @classmethod
    def exists(cls, **identifiers) -> bool:
        return payment_link_payment_allocation_exists(**identifiers)

    @classmethod
    def get_status_choices(cls) -> list[tuple[str, str]]:
        return get_payment_link_payment_allocation_choices()

    @classmethod
    def get_allocation_type_choices(cls) -> list[tuple[str, str]]:
        return get_payment_link_payment_allocation_type_choices()

    @classmethod
    @transaction.atomic
    def create(cls, *, payment_id: Any, **data) -> PaymentLinkPaymentAllocation:
        """
        Create a pending allocation for a successful payment.

        The payment is locked before validation and insertion to serialize
        allocation writes against the same payment balance.
        """
        cls._validate_fields(data, cls.CREATE_FIELDS, "create")

        if not payment_id:
            raise ValidationError(
                {"payment": "A payment transaction is required."},
            )

        if "status" in data:
            raise ValidationError(
                {"status": "New allocations must start in the pending state."},
            )

        if "currency" not in data:
            raise ValidationError(
                {"currency": "Allocation currency is required."},
            )

        payment = cls._get_locked_payment(payment_id)

        if payment.status not in {
            PaymentLinkPayment.Status.SUCCEEDED,
            PaymentLinkPayment.Status.PARTIALLY_REFUNDED,
        }:
            raise ValidationError(
                {
                    "payment": (
                        "Allocations can only be created for successful "
                        "or partially refunded payments."
                    ),
                },
            )

        idempotency_key = data.get("idempotency_key")
        if idempotency_key:
            existing = cls.MODEL.objects.filter(
                payment=payment,
                idempotency_key=idempotency_key,
            ).first()
            if existing:
                raise ValidationError(
                    {
                        "idempotency_key": (
                            "An allocation with this idempotency key "
                            "already exists for the payment."
                        ),
                    },
                )

        allocation = cls.MODEL(
            payment=payment,
            status=cls.MODEL.Status.PENDING,
            **data,
        )
        allocation.full_clean()
        allocation.save(force_insert=True)
        return allocation

    @classmethod
    @transaction.atomic
    def update(
        cls,
        allocation_id: Any,
        **updates,
    ) -> PaymentLinkPaymentAllocation:
        """Update editable allocation details without bypassing lifecycle rules."""
        cls._validate_fields(
            updates,
            cls.UPDATABLE_FIELDS,
            "update",
        )

        allocation = cls._get_locked_allocation(allocation_id)
        cls._get_locked_payment(allocation.payment_id)

        for field, value in updates.items():
            setattr(allocation, field, value)

        allocation.full_clean()
        allocation.save(
            update_fields=[*updates.keys(), "updated_at"],
        )
        return allocation

    @classmethod
    @transaction.atomic
    def allocate(
        cls,
        allocation_id: Any,
        *,
        allocated_at=None,
        external_reference: str | None = None,
    ) -> PaymentLinkPaymentAllocation:
        """Commit a pending allocation against the payment's net proceeds."""
        allocation = cls._get_locked_allocation(allocation_id)
        cls._get_locked_payment(allocation.payment_id)

        cls._ensure_status(
            allocation,
            allowed={cls.MODEL.Status.PENDING},
            action="allocate",
        )

        allocation.status = cls.MODEL.Status.ALLOCATED
        allocation.allocated_at = allocated_at or timezone.now()

        if external_reference is not None:
            allocation.external_reference = external_reference

        allocation.full_clean()
        allocation.save(
            update_fields=[
                "status",
                "allocated_at",
                "external_reference",
                "updated_at",
            ],
        )
        return allocation

    @classmethod
    @transaction.atomic
    def settle(
        cls,
        allocation_id: Any,
        *,
        settled_at=None,
        external_reference: str | None = None,
    ) -> PaymentLinkPaymentAllocation:
        """Mark a committed allocation as settled."""
        allocation = cls._get_locked_allocation(allocation_id)
        cls._get_locked_payment(allocation.payment_id)

        cls._ensure_status(
            allocation,
            allowed={cls.MODEL.Status.ALLOCATED},
            action="settle",
        )

        allocation.status = cls.MODEL.Status.SETTLED
        allocation.settled_at = settled_at or timezone.now()

        if external_reference is not None:
            allocation.external_reference = external_reference

        allocation.full_clean()
        allocation.save(
            update_fields=[
                "status",
                "settled_at",
                "external_reference",
                "updated_at",
            ],
        )
        return allocation

    @classmethod
    @transaction.atomic
    def fail(
        cls,
        allocation_id: Any,
        *,
        failure_code: str = "",
        failure_message: str = "",
        failed_at=None,
    ) -> PaymentLinkPaymentAllocation:
        """Mark a pending or committed allocation as failed."""
        allocation = cls._get_locked_allocation(allocation_id)
        cls._get_locked_payment(allocation.payment_id)

        cls._ensure_status(
            allocation,
            allowed={
                cls.MODEL.Status.PENDING,
                cls.MODEL.Status.ALLOCATED,
            },
            action="fail",
        )

        allocation.status = cls.MODEL.Status.FAILED
        allocation.failure_code = failure_code
        allocation.failure_message = failure_message
        allocation.failed_at = failed_at or timezone.now()

        allocation.full_clean()
        allocation.save(
            update_fields=[
                "status",
                "failure_code",
                "failure_message",
                "failed_at",
                "updated_at",
            ],
        )
        return allocation

    @classmethod
    @transaction.atomic
    def cancel(
        cls,
        allocation_id: Any,
        *,
        cancelled_at=None,
    ) -> PaymentLinkPaymentAllocation:
        """Cancel an allocation that has not yet been committed."""
        allocation = cls._get_locked_allocation(allocation_id)
        cls._get_locked_payment(allocation.payment_id)

        cls._ensure_status(
            allocation,
            allowed={cls.MODEL.Status.PENDING},
            action="cancel",
        )

        allocation.status = cls.MODEL.Status.CANCELLED
        allocation.cancelled_at = cancelled_at or timezone.now()

        allocation.full_clean()
        allocation.save(
            update_fields=[
                "status",
                "cancelled_at",
                "updated_at",
            ],
        )
        return allocation

    @classmethod
    @transaction.atomic
    def reverse(
        cls,
        allocation_id: Any,
        *,
        reversed_at=None,
        failure_code: str = "",
        failure_message: str = "",
    ) -> PaymentLinkPaymentAllocation:
        """Reverse an allocation that has already been committed or settled."""
        allocation = cls._get_locked_allocation(allocation_id)
        cls._get_locked_payment(allocation.payment_id)

        cls._ensure_status(
            allocation,
            allowed={
                cls.MODEL.Status.ALLOCATED,
                cls.MODEL.Status.SETTLED,
            },
            action="reverse",
        )

        allocation.status = cls.MODEL.Status.REVERSED
        allocation.reversed_at = reversed_at or timezone.now()
        allocation.failure_code = failure_code
        allocation.failure_message = failure_message

        allocation.full_clean()
        allocation.save(
            update_fields=[
                "status",
                "reversed_at",
                "failure_code",
                "failure_message",
                "updated_at",
            ],
        )
        return allocation

    @classmethod
    @transaction.atomic
    def delete(cls, allocation_id: Any) -> None:
        """
        Delete a pending allocation.

        Allocated, settled, failed, cancelled, and reversed records are
        retained as financial audit history.
        """
        allocation = cls._get_locked_allocation(allocation_id)
        cls._get_locked_payment(allocation.payment_id)

        cls._ensure_status(
            allocation,
            allowed={cls.MODEL.Status.PENDING},
            action="delete",
        )
        allocation.delete()

    @classmethod
    def _validate_fields(
        cls,
        data: dict[str, Any],
        allowed_fields: set[str],
        operation: str,
    ) -> None:
        invalid_fields = set(data) - allowed_fields
        if invalid_fields:
            raise ValidationError(
                {
                    field: (
                        f"This field cannot be supplied during {operation}."
                    )
                    for field in sorted(invalid_fields)
                },
            )

    @classmethod
    def _get_locked_payment(cls, payment_id: Any) -> PaymentLinkPayment:
        if payment_id is None:
            raise ValidationError(
                {"payment": "A payment transaction is required."},
            )

        try:
            return PaymentLinkPayment.objects.select_for_update().get(
                pk=payment_id,
            )
        except PaymentLinkPayment.DoesNotExist as exc:
            raise ValidationError(
                {"payment": "The specified payment transaction does not exist."},
            ) from exc

    @classmethod
    def _get_locked_allocation(
        cls,
        allocation_id: Any,
    ) -> PaymentLinkPaymentAllocation:
        if allocation_id is None:
            raise ValidationError(
                {"allocation": "An allocation identifier is required."},
            )

        try:
            return cls.MODEL.objects.select_for_update().get(
                pk=allocation_id,
            )
        except cls.MODEL.DoesNotExist as exc:
            raise ObjectDoesNotExist(
                f"Payment allocation '{allocation_id}' does not exist.",
            ) from exc

    @classmethod
    def _ensure_status(
        cls,
        allocation: PaymentLinkPaymentAllocation,
        *,
        allowed: set[str],
        action: str,
    ) -> None:
        if allocation.status not in allowed:
            raise ValidationError(
                {
                    "status": (
                        f"Cannot {action} an allocation with status "
                        f"'{allocation.status}'."
                    ),
                },
            )