from __future__ import annotations

import uuid
from decimal import Decimal
from unittest.mock import patch

import pytest
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import IntegrityError
from django.utils import timezone

from core.finance.payment_links.models.payments.payment_link_payment import (
    PaymentLinkPayment,
)
from core.finance.payment_links.models.payments.payment_link_payment_allocation import (
    PaymentLinkPaymentAllocation,
)
from core.finance.payment_links.services.payments.payment_link_payment_allocation_service import (
    PaymentLinkPaymentAllocationService,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def successful_payment(payment_link_payment_factory):
    return payment_link_payment_factory(
        status=PaymentLinkPayment.Status.SUCCEEDED,
        currency="NGN",
        amount=Decimal("10000.00"),
        provider_fee=Decimal("0.00"),
        platform_fee=Decimal("0.00"),
        total_fee=Decimal("0.00"),
        net_amount=Decimal("10000.00"),
    )


@pytest.fixture
def allocation_data():
    return {
        "reference": f"ALC-{uuid.uuid4().hex[:12].upper()}",
        "beneficiary_reference": "beneficiary-001",
        "beneficiary_name": "Test Beneficiary",
        "destination_reference": "account-001",
        "amount": Decimal("1000.00"),
        "currency": "NGN",
        "metadata": {"source": "test"},
    }


@pytest.fixture
def pending_allocation(successful_payment, allocation_data):
    return PaymentLinkPaymentAllocationService.create(
        payment_id=successful_payment.pk,
        **allocation_data,
    )


class TestPaymentLinkPaymentAllocationServiceReadOperations:
    def test_get_queryset_returns_allocations(self, pending_allocation):
        queryset = PaymentLinkPaymentAllocationService.get_queryset()

        assert pending_allocation in queryset

    def test_get_queryset_supports_relationship_loading(
        self,
        pending_allocation,
    ):
        queryset = PaymentLinkPaymentAllocationService.get_queryset(
            select_related=True,
            prefetch_related=True,
        )

        allocation = queryset.get(pk=pending_allocation.pk)

        assert allocation.payment_id == pending_allocation.payment_id

    def test_get_by_id_returns_allocation(self, pending_allocation):
        result = PaymentLinkPaymentAllocationService.get_by_id(
            pending_allocation.pk,
        )

        assert result.pk == pending_allocation.pk

    def test_get_by_id_returns_none_for_missing_id(self):
        assert PaymentLinkPaymentAllocationService.get_by_id(None) is None

    def test_get_by_id_or_raise_returns_allocation(self, pending_allocation):
        result = PaymentLinkPaymentAllocationService.get_by_id_or_raise(
            pending_allocation.pk,
        )

        assert result.pk == pending_allocation.pk

    def test_get_by_id_or_raise_raises_for_missing_id(self):
        with pytest.raises(PaymentLinkPaymentAllocation.DoesNotExist):
            PaymentLinkPaymentAllocationService.get_by_id_or_raise(
                uuid.uuid4(),
            )

    def test_get_by_reference_returns_allocation(self, pending_allocation):
        result = PaymentLinkPaymentAllocationService.get_by_reference(
            pending_allocation.reference,
        )

        assert result.pk == pending_allocation.pk

    def test_get_by_reference_returns_none_for_empty_reference(self):
        assert PaymentLinkPaymentAllocationService.get_by_reference("") is None

    def test_get_by_external_reference_returns_matching_allocations(
        self,
        successful_payment,
        allocation_data,
    ):
        allocation = PaymentLinkPaymentAllocationService.create(
            payment_id=successful_payment.pk,
            external_reference="SETTLEMENT-001",
            **allocation_data,
        )

        result = PaymentLinkPaymentAllocationService.get_by_external_reference(
            "SETTLEMENT-001",
        )

        assert list(result) == [allocation]

    def test_get_by_external_reference_returns_empty_queryset_for_empty_value(
        self,
    ):
        result = PaymentLinkPaymentAllocationService.get_by_external_reference(
            "",
        )

        assert not result.exists()

    def test_get_allocations_applies_filters(
        self,
        pending_allocation,
        successful_payment,
    ):
        result = PaymentLinkPaymentAllocationService.get_allocations(
            payment_id=successful_payment.pk,
            reference=pending_allocation.reference,
            status=PaymentLinkPaymentAllocation.Status.PENDING,
        )

        assert list(result) == [pending_allocation]

    def test_get_pending_allocations(self, pending_allocation):
        result = PaymentLinkPaymentAllocationService.get_pending_allocations(
            payment_id=pending_allocation.payment_id,
        )

        assert pending_allocation in result

    def test_get_committed_allocations(self, pending_allocation):
        allocated = PaymentLinkPaymentAllocationService.allocate(
            pending_allocation.pk,
        )

        result = PaymentLinkPaymentAllocationService.get_committed_allocations(
            payment_id=allocated.payment_id,
        )

        assert allocated in result

    def test_get_settled_allocations(self, pending_allocation):
        PaymentLinkPaymentAllocationService.allocate(pending_allocation.pk)
        settled = PaymentLinkPaymentAllocationService.settle(
            pending_allocation.pk,
        )

        result = PaymentLinkPaymentAllocationService.get_settled_allocations(
            payment_id=settled.payment_id,
        )

        assert settled in result

    def test_get_failed_allocations(self, pending_allocation):
        failed = PaymentLinkPaymentAllocationService.fail(
            pending_allocation.pk,
        )

        result = PaymentLinkPaymentAllocationService.get_failed_allocations(
            payment_id=failed.payment_id,
        )

        assert failed in result

    def test_get_active_allocations(self, pending_allocation):
        result = PaymentLinkPaymentAllocationService.get_active_allocations(
            payment_id=pending_allocation.payment_id,
        )

        assert pending_allocation in result

    def test_get_terminal_allocations(self, pending_allocation):
        cancelled = PaymentLinkPaymentAllocationService.cancel(
            pending_allocation.pk,
        )

        result = PaymentLinkPaymentAllocationService.get_terminal_allocations(
            payment_id=cancelled.payment_id,
        )

        assert cancelled in result

    def test_get_allocations_by_type(self, pending_allocation):
        result = PaymentLinkPaymentAllocationService.get_allocations_by_type(
            PaymentLinkPaymentAllocation.AllocationType.BENEFICIARY,
        )

        assert pending_allocation in result

    def test_get_allocations_by_beneficiary(self, pending_allocation):
        result = PaymentLinkPaymentAllocationService.get_allocations_by_beneficiary(
            pending_allocation.beneficiary_reference.upper(),
        )

        assert pending_allocation in result

    def test_get_allocations_by_currency(self, pending_allocation):
        result = PaymentLinkPaymentAllocationService.get_allocations_by_currency(
            "ngn",
        )

        assert pending_allocation in result

    def test_get_allocations_for_organization(
        self,
        pending_allocation,
        successful_payment,
    ):
        result = PaymentLinkPaymentAllocationService.get_allocations_for_organization(
            successful_payment.organization_id,
        )

        assert pending_allocation in result

    def test_get_allocations_for_context(
        self,
        pending_allocation,
        successful_payment,
    ):
        if successful_payment.context_id is None:
            pytest.skip("The payment factory does not assign a context.")

        result = PaymentLinkPaymentAllocationService.get_allocations_for_context(
            successful_payment.context_id,
        )

        assert pending_allocation in result

    def test_get_count_supports_payment_filter(self, pending_allocation):
        count = PaymentLinkPaymentAllocationService.get_count(
            payment_id=pending_allocation.payment_id,
        )

        assert count == 1

    def test_get_amounts_returns_total_and_count(self, pending_allocation):
        result = PaymentLinkPaymentAllocationService.get_amounts(
            payment_id=pending_allocation.payment_id,
        )

        assert result == {
            "total_amount": Decimal("1000.00"),
            "count": Decimal("1"),
        }

    def test_get_allocated_amount_returns_committed_total(
        self,
        pending_allocation,
    ):
        PaymentLinkPaymentAllocationService.allocate(pending_allocation.pk)

        result = PaymentLinkPaymentAllocationService.get_allocated_amount(
            pending_allocation.payment_id,
        )

        assert result == Decimal("1000.00")

    def test_get_allocated_amount_returns_zero_for_missing_payment_id(self):
        assert (
            PaymentLinkPaymentAllocationService.get_allocated_amount(None)
            == Decimal("0.00")
        )

    def test_get_remaining_allocatable_amount(self, pending_allocation):
        PaymentLinkPaymentAllocationService.allocate(pending_allocation.pk)

        result = (
            PaymentLinkPaymentAllocationService.get_remaining_allocatable_amount(
                pending_allocation.payment_id,
            )
        )

        assert result == Decimal("9000.00")

    def test_get_remaining_allocatable_amount_returns_zero_for_missing_payment(
        self,
    ):
        assert (
            PaymentLinkPaymentAllocationService.get_remaining_allocatable_amount(
                uuid.uuid4(),
            )
            == Decimal("0.00")
        )

    def test_exists_returns_true_for_matching_reference(
        self,
        pending_allocation,
    ):
        assert PaymentLinkPaymentAllocationService.exists(
            reference=pending_allocation.reference,
        )

    def test_exists_returns_false_without_identifiers(self):
        assert not PaymentLinkPaymentAllocationService.exists()

    def test_get_status_choices_matches_model_choices(self):
        assert PaymentLinkPaymentAllocationService.get_status_choices() == list(
            PaymentLinkPaymentAllocation.Status.choices,
        )

    def test_get_allocation_type_choices_matches_model_choices(self):
        assert (
            PaymentLinkPaymentAllocationService.get_allocation_type_choices()
            == list(PaymentLinkPaymentAllocation.AllocationType.choices)
        )


class TestPaymentLinkPaymentAllocationServiceCreate:
    def test_create_persists_pending_allocation(
        self,
        successful_payment,
        allocation_data,
    ):
        allocation = PaymentLinkPaymentAllocationService.create(
            payment_id=successful_payment.pk,
            **allocation_data,
        )

        assert allocation.pk is not None
        assert allocation.payment_id == successful_payment.pk
        assert allocation.status == PaymentLinkPaymentAllocation.Status.PENDING
        assert allocation.amount == Decimal("1000.00")

    def test_create_uses_default_allocation_type(
        self,
        successful_payment,
        allocation_data,
    ):
        allocation = PaymentLinkPaymentAllocationService.create(
            payment_id=successful_payment.pk,
            **allocation_data,
        )

        assert (
            allocation.allocation_type
            == PaymentLinkPaymentAllocation.AllocationType.BENEFICIARY
        )

    def test_create_rejects_missing_payment_id(self, allocation_data):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentAllocationService.create(
                payment_id=None,
                **allocation_data,
            )

        assert "payment" in exc_info.value.message_dict

    def test_create_rejects_missing_currency(
        self,
        successful_payment,
        allocation_data,
    ):
        allocation_data.pop("currency")

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentAllocationService.create(
                payment_id=successful_payment.pk,
                **allocation_data,
            )

        assert "currency" in exc_info.value.message_dict

    def test_create_rejects_client_supplied_status(
        self,
        successful_payment,
        allocation_data,
    ):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentAllocationService.create(
                payment_id=successful_payment.pk,
                status=PaymentLinkPaymentAllocation.Status.ALLOCATED,
                **allocation_data,
            )

        assert "status" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "status",
        [
            PaymentLinkPayment.Status.PENDING,
            PaymentLinkPayment.Status.PROCESSING,
            PaymentLinkPayment.Status.FAILED,
            PaymentLinkPayment.Status.CANCELLED,
            PaymentLinkPayment.Status.EXPIRED,
        ],
    )
    def test_create_rejects_unsuccessful_payment(
        self,
        payment_link_payment_factory,
        allocation_data,
        status,
    ):
        payment = payment_link_payment_factory(
            status=status,
            currency="NGN",
            amount=Decimal("10000.00"),
            provider_fee=Decimal("0.00"),
            platform_fee=Decimal("0.00"),
            total_fee=Decimal("0.00"),
            net_amount=Decimal("10000.00"),
        )

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentAllocationService.create(
                payment_id=payment.pk,
                **allocation_data,
            )

        assert "payment" in exc_info.value.message_dict

    def test_create_rejects_unknown_payment(self, allocation_data):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentAllocationService.create(
                payment_id=uuid.uuid4(),
                **allocation_data,
            )

        assert "payment" in exc_info.value.message_dict

    def test_create_rejects_duplicate_idempotency_key(
        self,
        successful_payment,
        allocation_data,
    ):
        PaymentLinkPaymentAllocationService.create(
            payment_id=successful_payment.pk,
            idempotency_key="allocation-request-001",
            **allocation_data,
        )

        allocation_data["reference"] = f"ALC-{uuid.uuid4().hex[:12].upper()}"

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentAllocationService.create(
                payment_id=successful_payment.pk,
                idempotency_key="allocation-request-001",
                **allocation_data,
            )

        assert "idempotency_key" in exc_info.value.message_dict

    def test_create_rejects_unknown_fields(
        self,
        successful_payment,
        allocation_data,
    ):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentAllocationService.create(
                payment_id=successful_payment.pk,
                unexpected_field="value",
                **allocation_data,
            )

        assert "unexpected_field" in exc_info.value.message_dict

    def test_create_rejects_invalid_allocation_data(
        self,
        successful_payment,
        allocation_data,
    ):
        allocation_data["amount"] = Decimal("-1.00")

        with pytest.raises(ValidationError):
            PaymentLinkPaymentAllocationService.create(
                payment_id=successful_payment.pk,
                **allocation_data,
            )

    def test_create_rejects_currency_mismatch(
        self,
        successful_payment,
        allocation_data,
    ):
        allocation_data["currency"] = "USD"

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentAllocationService.create(
                payment_id=successful_payment.pk,
                **allocation_data,
            )

        assert "currency" in exc_info.value.message_dict

    def test_create_rejects_duplicate_reference(
        self,
        successful_payment,
        allocation_data,
    ):
        PaymentLinkPaymentAllocationService.create(
            payment_id=successful_payment.pk,
            **allocation_data,
        )

        with pytest.raises((ValidationError, IntegrityError)):
            PaymentLinkPaymentAllocationService.create(
                payment_id=successful_payment.pk,
                **allocation_data,
            )


class TestPaymentLinkPaymentAllocationServiceUpdate:
    def test_update_changes_editable_fields(self, pending_allocation):
        updated = PaymentLinkPaymentAllocationService.update(
            pending_allocation.pk,
            beneficiary_name="Updated Beneficiary",
            description="Updated allocation description",
            metadata={"updated": True},
        )

        assert updated.beneficiary_name == "Updated Beneficiary"
        assert updated.description == "Updated allocation description"
        assert updated.metadata == {"updated": True}

    def test_update_changes_amount(self, pending_allocation):
        updated = PaymentLinkPaymentAllocationService.update(
            pending_allocation.pk,
            amount=Decimal("1500.00"),
        )

        assert updated.amount == Decimal("1500.00")

    def test_update_rejects_unknown_fields(self, pending_allocation):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentAllocationService.update(
                pending_allocation.pk,
                status=PaymentLinkPaymentAllocation.Status.ALLOCATED,
            )

        assert "status" in exc_info.value.message_dict

    def test_update_rejects_missing_allocation(self):
        with pytest.raises(ObjectDoesNotExist):
            PaymentLinkPaymentAllocationService.update(
                uuid.uuid4(),
                beneficiary_name="Unknown",
            )

    def test_update_rejects_missing_allocation_id(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentAllocationService.update(
                None,
                beneficiary_name="Unknown",
            )

        assert "allocation" in exc_info.value.message_dict

    def test_update_validates_amount(self, pending_allocation):
        with pytest.raises(ValidationError):
            PaymentLinkPaymentAllocationService.update(
                pending_allocation.pk,
                amount=Decimal("0.00"),
            )

    def test_update_rejects_currency_change_as_non_updatable(
        self,
        pending_allocation,
    ):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentAllocationService.update(
                pending_allocation.pk,
                currency="USD",
            )

        assert "currency" in exc_info.value.message_dict


class TestPaymentLinkPaymentAllocationServiceLifecycle:
    def test_allocate_transitions_pending_to_allocated(self, pending_allocation):
        allocated = PaymentLinkPaymentAllocationService.allocate(
            pending_allocation.pk,
        )

        assert allocated.status == PaymentLinkPaymentAllocation.Status.ALLOCATED
        assert allocated.allocated_at is not None

    def test_allocate_accepts_explicit_timestamp(self, pending_allocation):
        timestamp = timezone.now()

        allocated = PaymentLinkPaymentAllocationService.allocate(
            pending_allocation.pk,
            allocated_at=timestamp,
        )

        assert allocated.allocated_at == timestamp

    def test_allocate_updates_external_reference(self, pending_allocation):
        allocated = PaymentLinkPaymentAllocationService.allocate(
            pending_allocation.pk,
            external_reference="EXT-ALLOC-001",
        )

        assert allocated.external_reference == "EXT-ALLOC-001"

    def test_allocate_rejects_non_pending_status(self, pending_allocation):
        PaymentLinkPaymentAllocationService.allocate(pending_allocation.pk)

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentAllocationService.allocate(
                pending_allocation.pk,
            )

        assert "status" in exc_info.value.message_dict

    def test_settle_transitions_allocated_to_settled(self, pending_allocation):
        PaymentLinkPaymentAllocationService.allocate(pending_allocation.pk)

        settled = PaymentLinkPaymentAllocationService.settle(
            pending_allocation.pk,
        )

        assert settled.status == PaymentLinkPaymentAllocation.Status.SETTLED
        assert settled.settled_at is not None

    def test_settle_accepts_explicit_timestamp(self, pending_allocation):
        PaymentLinkPaymentAllocationService.allocate(pending_allocation.pk)
        timestamp = timezone.now()

        settled = PaymentLinkPaymentAllocationService.settle(
            pending_allocation.pk,
            settled_at=timestamp,
        )

        assert settled.settled_at == timestamp

    def test_settle_updates_external_reference(self, pending_allocation):
        PaymentLinkPaymentAllocationService.allocate(pending_allocation.pk)

        settled = PaymentLinkPaymentAllocationService.settle(
            pending_allocation.pk,
            external_reference="EXT-SETTLEMENT-001",
        )

        assert settled.external_reference == "EXT-SETTLEMENT-001"

    def test_settle_rejects_pending_allocation(self, pending_allocation):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentAllocationService.settle(
                pending_allocation.pk,
            )

        assert "status" in exc_info.value.message_dict

    def test_fail_transitions_pending_to_failed(self, pending_allocation):
        failed = PaymentLinkPaymentAllocationService.fail(
            pending_allocation.pk,
            failure_code="BENEFICIARY_UNAVAILABLE",
            failure_message="Beneficiary account is unavailable.",
        )

        assert failed.status == PaymentLinkPaymentAllocation.Status.FAILED
        assert failed.failure_code == "BENEFICIARY_UNAVAILABLE"
        assert failed.failure_message == "Beneficiary account is unavailable."
        assert failed.failed_at is not None

    def test_fail_accepts_explicit_timestamp(self, pending_allocation):
        timestamp = timezone.now()

        failed = PaymentLinkPaymentAllocationService.fail(
            pending_allocation.pk,
            failed_at=timestamp,
        )

        assert failed.failed_at == timestamp

    def test_fail_accepts_allocated_allocation(self, pending_allocation):
        PaymentLinkPaymentAllocationService.allocate(pending_allocation.pk)

        failed = PaymentLinkPaymentAllocationService.fail(
            pending_allocation.pk,
        )

        assert failed.status == PaymentLinkPaymentAllocation.Status.FAILED

    def test_fail_rejects_settled_allocation(self, pending_allocation):
        PaymentLinkPaymentAllocationService.allocate(pending_allocation.pk)
        PaymentLinkPaymentAllocationService.settle(pending_allocation.pk)

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentAllocationService.fail(
                pending_allocation.pk,
            )

        assert "status" in exc_info.value.message_dict

    def test_cancel_transitions_pending_to_cancelled(self, pending_allocation):
        cancelled = PaymentLinkPaymentAllocationService.cancel(
            pending_allocation.pk,
        )

        assert cancelled.status == PaymentLinkPaymentAllocation.Status.CANCELLED
        assert cancelled.cancelled_at is not None

    def test_cancel_accepts_explicit_timestamp(self, pending_allocation):
        timestamp = timezone.now()

        cancelled = PaymentLinkPaymentAllocationService.cancel(
            pending_allocation.pk,
            cancelled_at=timestamp,
        )

        assert cancelled.cancelled_at == timestamp

    def test_cancel_rejects_allocated_allocation(self, pending_allocation):
        PaymentLinkPaymentAllocationService.allocate(pending_allocation.pk)

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentAllocationService.cancel(
                pending_allocation.pk,
            )

        assert "status" in exc_info.value.message_dict

    def test_reverse_transitions_allocated_to_reversed(self, pending_allocation):
        PaymentLinkPaymentAllocationService.allocate(pending_allocation.pk)

        reversed_allocation = PaymentLinkPaymentAllocationService.reverse(
            pending_allocation.pk,
            failure_code="SETTLEMENT_REVERSED",
            failure_message="The settlement was reversed.",
        )

        assert (
            reversed_allocation.status
            == PaymentLinkPaymentAllocation.Status.REVERSED
        )
        assert reversed_allocation.reversed_at is not None
        assert reversed_allocation.failure_code == "SETTLEMENT_REVERSED"
        assert reversed_allocation.failure_message == (
            "The settlement was reversed."
        )

    def test_reverse_accepts_settled_allocation(self, pending_allocation):
        PaymentLinkPaymentAllocationService.allocate(pending_allocation.pk)
        PaymentLinkPaymentAllocationService.settle(pending_allocation.pk)

        reversed_allocation = PaymentLinkPaymentAllocationService.reverse(
            pending_allocation.pk,
        )

        assert (
            reversed_allocation.status
            == PaymentLinkPaymentAllocation.Status.REVERSED
        )

    def test_reverse_accepts_explicit_timestamp(self, pending_allocation):
        PaymentLinkPaymentAllocationService.allocate(pending_allocation.pk)
        timestamp = timezone.now()

        reversed_allocation = PaymentLinkPaymentAllocationService.reverse(
            pending_allocation.pk,
            reversed_at=timestamp,
        )

        assert reversed_allocation.reversed_at == timestamp

    def test_reverse_rejects_pending_allocation(self, pending_allocation):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentAllocationService.reverse(
                pending_allocation.pk,
            )

        assert "status" in exc_info.value.message_dict

    def test_lifecycle_methods_reject_missing_allocation(self):
        missing_id = uuid.uuid4()

        lifecycle_calls = [
            lambda: PaymentLinkPaymentAllocationService.allocate(missing_id),
            lambda: PaymentLinkPaymentAllocationService.settle(missing_id),
            lambda: PaymentLinkPaymentAllocationService.fail(missing_id),
            lambda: PaymentLinkPaymentAllocationService.cancel(missing_id),
            lambda: PaymentLinkPaymentAllocationService.reverse(missing_id),
            lambda: PaymentLinkPaymentAllocationService.delete(missing_id),
        ]

        for operation in lifecycle_calls:
            with pytest.raises(ObjectDoesNotExist):
                operation()

    def test_lifecycle_methods_reject_missing_identifier(self):
        lifecycle_calls = [
            lambda: PaymentLinkPaymentAllocationService.allocate(None),
            lambda: PaymentLinkPaymentAllocationService.settle(None),
            lambda: PaymentLinkPaymentAllocationService.fail(None),
            lambda: PaymentLinkPaymentAllocationService.cancel(None),
            lambda: PaymentLinkPaymentAllocationService.reverse(None),
            lambda: PaymentLinkPaymentAllocationService.delete(None),
        ]

        for operation in lifecycle_calls:
            with pytest.raises(ValidationError):
                operation()


class TestPaymentLinkPaymentAllocationServiceDelete:
    def test_delete_removes_pending_allocation(self, pending_allocation):
        allocation_id = pending_allocation.pk

        PaymentLinkPaymentAllocationService.delete(allocation_id)

        assert not PaymentLinkPaymentAllocation.objects.filter(
            pk=allocation_id,
        ).exists()

    @pytest.mark.parametrize(
        "transition",
        [
            PaymentLinkPaymentAllocationService.allocate,
            PaymentLinkPaymentAllocationService.fail,
            PaymentLinkPaymentAllocationService.cancel,
        ],
    )
    def test_delete_rejects_non_pending_allocation(
        self,
        pending_allocation,
        transition,
    ):
        transition(pending_allocation.pk)

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentAllocationService.delete(
                pending_allocation.pk,
            )

        assert "status" in exc_info.value.message_dict

    def test_delete_preserves_settled_financial_history(
        self,
        pending_allocation,
    ):
        PaymentLinkPaymentAllocationService.allocate(pending_allocation.pk)
        PaymentLinkPaymentAllocationService.settle(pending_allocation.pk)

        with pytest.raises(ValidationError):
            PaymentLinkPaymentAllocationService.delete(
                pending_allocation.pk,
            )

        assert PaymentLinkPaymentAllocation.objects.filter(
            pk=pending_allocation.pk,
        ).exists()


class TestPaymentLinkPaymentAllocationServiceBalanceRules:
    def test_allocation_cannot_exceed_payment_net_amount(
        self,
        successful_payment,
        allocation_data,
    ):
        allocation_data["amount"] = Decimal("10001.00")

        allocation = PaymentLinkPaymentAllocationService.create(
            payment_id=successful_payment.pk,
            **allocation_data,
        )

        with pytest.raises(ValidationError):
            PaymentLinkPaymentAllocationService.allocate(allocation.pk)

    def test_multiple_committed_allocations_cannot_exceed_payment_balance(
        self,
        successful_payment,
        allocation_data,
    ):
        first = PaymentLinkPaymentAllocationService.create(
            payment_id=successful_payment.pk,
            **allocation_data,
        )
        PaymentLinkPaymentAllocationService.allocate(first.pk)

        second_data = {
            **allocation_data,
            "reference": f"ALC-{uuid.uuid4().hex[:12].upper()}",
            "beneficiary_reference": "beneficiary-002",
            "amount": Decimal("9500.00"),
        }
        second = PaymentLinkPaymentAllocationService.create(
            payment_id=successful_payment.pk,
            **second_data,
        )

        with pytest.raises(ValidationError):
            PaymentLinkPaymentAllocationService.allocate(second.pk)

    def test_failed_allocation_does_not_reduce_remaining_balance(
        self,
        pending_allocation,
    ):
        PaymentLinkPaymentAllocationService.fail(pending_allocation.pk)

        remaining = (
            PaymentLinkPaymentAllocationService.get_remaining_allocatable_amount(
                pending_allocation.payment_id,
            )
        )

        assert remaining == Decimal("10000.00")

    def test_cancelled_allocation_does_not_reduce_remaining_balance(
        self,
        pending_allocation,
    ):
        PaymentLinkPaymentAllocationService.cancel(pending_allocation.pk)

        remaining = (
            PaymentLinkPaymentAllocationService.get_remaining_allocatable_amount(
                pending_allocation.payment_id,
            )
        )

        assert remaining == Decimal("10000.00")

    def test_reversed_allocation_is_not_counted_as_committed(
        self,
        pending_allocation,
    ):
        PaymentLinkPaymentAllocationService.allocate(pending_allocation.pk)
        PaymentLinkPaymentAllocationService.reverse(pending_allocation.pk)

        allocated_amount = (
            PaymentLinkPaymentAllocationService.get_allocated_amount(
                pending_allocation.payment_id,
            )
        )

        assert allocated_amount == Decimal("0.00")

    def test_pending_allocations_do_not_reduce_remaining_balance(
        self,
        pending_allocation,
    ):
        remaining = (
            PaymentLinkPaymentAllocationService.get_remaining_allocatable_amount(
                pending_allocation.payment_id,
            )
        )

        assert remaining == Decimal("10000.00")


class TestPaymentLinkPaymentAllocationServiceValidationHelpers:
    def test_validate_fields_accepts_allowed_fields(self):
        PaymentLinkPaymentAllocationService._validate_fields(
            {"amount": Decimal("10.00")},
            PaymentLinkPaymentAllocationService.UPDATABLE_FIELDS,
            "update",
        )

    def test_validate_fields_rejects_disallowed_fields(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentAllocationService._validate_fields(
                {"status": "settled", "payment_id": uuid.uuid4()},
                PaymentLinkPaymentAllocationService.UPDATABLE_FIELDS,
                "update",
            )

        assert set(exc_info.value.message_dict) == {
            "payment_id",
            "status",
        }

    def test_get_locked_payment_rejects_missing_id(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentAllocationService._get_locked_payment(None)

        assert "payment" in exc_info.value.message_dict

    def test_get_locked_payment_rejects_unknown_payment(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentAllocationService._get_locked_payment(
                uuid.uuid4(),
            )

        assert "payment" in exc_info.value.message_dict

    def test_get_locked_allocation_rejects_missing_id(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentAllocationService._get_locked_allocation(None)

        assert "allocation" in exc_info.value.message_dict

    def test_get_locked_allocation_rejects_unknown_allocation(self):
        with pytest.raises(ObjectDoesNotExist):
            PaymentLinkPaymentAllocationService._get_locked_allocation(
                uuid.uuid4(),
            )

    def test_ensure_status_accepts_allowed_status(self, pending_allocation):
        PaymentLinkPaymentAllocationService._ensure_status(
            pending_allocation,
            allowed={PaymentLinkPaymentAllocation.Status.PENDING},
            action="allocate",
        )

    def test_ensure_status_rejects_disallowed_status(self, pending_allocation):
        pending_allocation.status = PaymentLinkPaymentAllocation.Status.SETTLED

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentAllocationService._ensure_status(
                pending_allocation,
                allowed={PaymentLinkPaymentAllocation.Status.PENDING},
                action="allocate",
            )

        assert "status" in exc_info.value.message_dict


class TestPaymentLinkPaymentAllocationServiceTransactions:
    def test_create_is_atomic(self, successful_payment, allocation_data):
        with patch.object(
            PaymentLinkPaymentAllocationService.MODEL,
            "save",
            side_effect=IntegrityError("database failure"),
        ):
            with pytest.raises(IntegrityError):
                PaymentLinkPaymentAllocationService.create(
                    payment_id=successful_payment.pk,
                    **allocation_data,
                )

        assert not PaymentLinkPaymentAllocation.objects.filter(
            reference=allocation_data["reference"],
        ).exists()

    def test_update_does_not_persist_invalid_changes(self, pending_allocation):
        original_name = pending_allocation.beneficiary_name

        with pytest.raises(ValidationError):
            PaymentLinkPaymentAllocationService.update(
                pending_allocation.pk,
                amount=Decimal("-5.00"),
            )

        pending_allocation.refresh_from_db()
        assert pending_allocation.beneficiary_name == original_name
        assert pending_allocation.amount == Decimal("1000.00")

    def test_failed_transition_does_not_persist_invalid_status_change(
        self,
        pending_allocation,
    ):
        with pytest.raises(ValidationError):
            PaymentLinkPaymentAllocationService.settle(
                pending_allocation.pk,
            )

        pending_allocation.refresh_from_db()
        assert pending_allocation.status == PaymentLinkPaymentAllocation.Status.PENDING
        assert pending_allocation.settled_at is None