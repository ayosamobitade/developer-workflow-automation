from decimal import Decimal
from uuid import UUID

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_links.models.payments.payment_link_payment_allocation import (
    PaymentLinkPaymentAllocation,
)
from core.finance.payment_links.tests.factories.payment_link_payment_allocation_factory import (
    PaymentLinkPaymentAllocationFactory,
)
from core.finance.payment_links.tests.factories.payment_link_payment_factory import (
    PaymentLinkPaymentFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentLinkPaymentAllocationModel:
    def test_factory_creates_valid_allocation(self):
        allocation = PaymentLinkPaymentAllocationFactory()

        assert allocation.pk is not None
        assert isinstance(allocation.pk, UUID)
        assert allocation.payment_id is not None
        assert allocation.reference
        assert allocation.beneficiary_reference
        assert allocation.amount == Decimal("100.00")
        assert allocation.currency == allocation.payment.currency
        assert allocation.status == PaymentLinkPaymentAllocation.Status.PENDING

    def test_factory_creates_allocated_allocation(self):
        allocation = PaymentLinkPaymentAllocationFactory(allocated=True)

        assert allocation.status == PaymentLinkPaymentAllocation.Status.ALLOCATED
        assert allocation.allocated_at is not None
        allocation.full_clean()

    def test_factory_creates_settled_allocation(self):
        allocation = PaymentLinkPaymentAllocationFactory(settled=True)

        assert allocation.status == PaymentLinkPaymentAllocation.Status.SETTLED
        assert allocation.allocated_at is not None
        assert allocation.settled_at is not None
        allocation.full_clean()

    def test_factory_creates_failed_allocation(self):
        allocation = PaymentLinkPaymentAllocationFactory(failed=True)

        assert allocation.status == PaymentLinkPaymentAllocation.Status.FAILED
        assert allocation.failed_at is not None
        assert allocation.failure_code
        allocation.full_clean()

    def test_factory_creates_cancelled_allocation(self):
        allocation = PaymentLinkPaymentAllocationFactory(cancelled=True)

        assert allocation.status == PaymentLinkPaymentAllocation.Status.CANCELLED
        assert allocation.cancelled_at is not None
        allocation.full_clean()

    def test_factory_creates_reversed_allocation(self):
        allocation = PaymentLinkPaymentAllocationFactory(reversed=True)

        assert allocation.status == PaymentLinkPaymentAllocation.Status.REVERSED
        assert allocation.reversed_at is not None
        allocation.full_clean()

    def test_string_representation(self):
        allocation = PaymentLinkPaymentAllocationFactory()

        assert str(allocation) == (
            f"{allocation.reference} - {allocation.amount} "
            f"{allocation.currency} ({allocation.status})"
        )

    def test_default_values(self):
        allocation = PaymentLinkPaymentAllocationFactory()

        assert allocation.allocation_type == (
            PaymentLinkPaymentAllocation.AllocationType.BENEFICIARY
        )
        assert allocation.status == PaymentLinkPaymentAllocation.Status.PENDING
        assert allocation.metadata
        assert allocation.failure_code == ""
        assert allocation.failure_message == ""

    def test_metadata_defaults_to_dictionary(self):
        allocation = PaymentLinkPaymentAllocationFactory(metadata={})

        assert allocation.metadata == {}
        allocation.full_clean()

    def test_allocation_type_choices_are_supported(self):
        for allocation_type, _label in (
            PaymentLinkPaymentAllocation.AllocationType.choices
        ):
            allocation = PaymentLinkPaymentAllocationFactory(
                allocation_type=allocation_type,
            )
            allocation.full_clean()
            assert allocation.allocation_type == allocation_type

    def test_status_choices_are_supported_for_pending_allocations(self):
        for status in (
            PaymentLinkPaymentAllocation.Status.PENDING,
            PaymentLinkPaymentAllocation.Status.ALLOCATED,
            PaymentLinkPaymentAllocation.Status.SETTLED,
            PaymentLinkPaymentAllocation.Status.FAILED,
            PaymentLinkPaymentAllocation.Status.CANCELLED,
            PaymentLinkPaymentAllocation.Status.REVERSED,
        ):
            allocation = PaymentLinkPaymentAllocationFactory()

            if status == PaymentLinkPaymentAllocation.Status.ALLOCATED:
                allocation.allocated_at = timezone.now()
            elif status == PaymentLinkPaymentAllocation.Status.SETTLED:
                allocation.allocated_at = timezone.now()
                allocation.settled_at = timezone.now()
            elif status == PaymentLinkPaymentAllocation.Status.FAILED:
                allocation.failed_at = timezone.now()
            elif status == PaymentLinkPaymentAllocation.Status.CANCELLED:
                allocation.cancelled_at = timezone.now()
            elif status == PaymentLinkPaymentAllocation.Status.REVERSED:
                allocation.reversed_at = timezone.now()

            allocation.status = status
            allocation.full_clean()

    def test_rejects_blank_reference(self):
        allocation = PaymentLinkPaymentAllocationFactory.build(
            reference=" ",
        )

        with pytest.raises(ValidationError) as exc_info:
            allocation.full_clean()

        assert "reference" in exc_info.value.message_dict

    def test_rejects_blank_beneficiary_reference(self):
        allocation = PaymentLinkPaymentAllocationFactory.build(
            beneficiary_reference=" ",
        )

        with pytest.raises(ValidationError) as exc_info:
            allocation.full_clean()

        assert "beneficiary_reference" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "allocation_type",
        ["invalid", "", "BENEFICIARY"],
    )
    def test_rejects_unsupported_allocation_type(self, allocation_type):
        allocation = PaymentLinkPaymentAllocationFactory.build(
            allocation_type=allocation_type,
        )

        with pytest.raises(ValidationError) as exc_info:
            allocation.full_clean()

        assert "allocation_type" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "status",
        ["invalid", "", "PENDING"],
    )
    def test_rejects_unsupported_status(self, status):
        allocation = PaymentLinkPaymentAllocationFactory.build(
            status=status,
        )

        with pytest.raises(ValidationError) as exc_info:
            allocation.full_clean()

        assert "status" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "currency",
        ["ngn", "NG", "NGNN", "123", "N G"],
    )
    def test_rejects_invalid_currency_format(self, currency):
        allocation = PaymentLinkPaymentAllocationFactory.build(
            currency=currency,
        )

        with pytest.raises(ValidationError) as exc_info:
            allocation.full_clean()

        assert "currency" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "amount",
        [
            Decimal("0.00"),
            Decimal("-1.00"),
        ],
    )
    def test_rejects_non_positive_amount(self, amount):
        allocation = PaymentLinkPaymentAllocationFactory.build(
            amount=amount,
        )

        with pytest.raises(ValidationError) as exc_info:
            allocation.full_clean()

        assert "amount" in exc_info.value.message_dict

    def test_rejects_non_decimal_amount_when_conversion_fails(self):
        allocation = PaymentLinkPaymentAllocationFactory.build(
            amount="not-a-number",
        )

        with pytest.raises(ValidationError) as exc_info:
            allocation.full_clean()

        assert "amount" in exc_info.value.message_dict

    def test_rejects_non_dictionary_metadata(self):
        allocation = PaymentLinkPaymentAllocationFactory.build(
            metadata=["invalid"],
        )

        with pytest.raises(ValidationError) as exc_info:
            allocation.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_allocation_currency_different_from_payment(self):
        allocation = PaymentLinkPaymentAllocationFactory.build(
            currency="USD",
        )

        with pytest.raises(ValidationError) as exc_info:
            allocation.full_clean()

        assert "currency" in exc_info.value.message_dict

    def test_allocated_status_requires_allocation_timestamp(self):
        allocation = PaymentLinkPaymentAllocationFactory.build(
            status=PaymentLinkPaymentAllocation.Status.ALLOCATED,
            allocated_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            allocation.full_clean()

        assert "allocated_at" in exc_info.value.message_dict

    def test_settled_status_requires_settlement_timestamp(self):
        allocation = PaymentLinkPaymentAllocationFactory.build(
            status=PaymentLinkPaymentAllocation.Status.SETTLED,
            allocated_at=timezone.now(),
            settled_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            allocation.full_clean()

        assert "settled_at" in exc_info.value.message_dict

    def test_failed_status_requires_failure_timestamp(self):
        allocation = PaymentLinkPaymentAllocationFactory.build(
            status=PaymentLinkPaymentAllocation.Status.FAILED,
            failed_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            allocation.full_clean()

        assert "failed_at" in exc_info.value.message_dict

    def test_cancelled_status_requires_cancellation_timestamp(self):
        allocation = PaymentLinkPaymentAllocationFactory.build(
            status=PaymentLinkPaymentAllocation.Status.CANCELLED,
            cancelled_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            allocation.full_clean()

        assert "cancelled_at" in exc_info.value.message_dict

    def test_reversed_status_requires_reversal_timestamp(self):
        allocation = PaymentLinkPaymentAllocationFactory.build(
            status=PaymentLinkPaymentAllocation.Status.REVERSED,
            reversed_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            allocation.full_clean()

        assert "reversed_at" in exc_info.value.message_dict

    def test_cannot_allocate_before_payment_succeeds(self):
        payment = PaymentLinkPaymentFactory(
            status=PaymentLinkPaymentFactory._meta.model.Status.PENDING,
            paid_at=None,
        )
        allocation = PaymentLinkPaymentAllocationFactory.build(
            payment=payment,
            currency=payment.currency,
            status=PaymentLinkPaymentAllocation.Status.ALLOCATED,
            allocated_at=timezone.now(),
        )

        with pytest.raises(ValidationError) as exc_info:
            allocation.full_clean()

        assert "status" in exc_info.value.message_dict

    def test_cannot_settle_before_payment_succeeds(self):
        payment = PaymentLinkPaymentFactory(
            status=PaymentLinkPaymentFactory._meta.model.Status.PENDING,
            paid_at=None,
        )
        allocation = PaymentLinkPaymentAllocationFactory.build(
            payment=payment,
            currency=payment.currency,
            status=PaymentLinkPaymentAllocation.Status.SETTLED,
            allocated_at=timezone.now(),
            settled_at=timezone.now(),
        )

        with pytest.raises(ValidationError) as exc_info:
            allocation.full_clean()

        assert "status" in exc_info.value.message_dict

    def test_committed_allocations_cannot_exceed_payment_net_amount(self):
        payment = PaymentLinkPaymentFactory(
            status=PaymentLinkPaymentFactory._meta.model.Status.SUCCEEDED,
            amount=Decimal("100.00"),
            provider_fee=Decimal("0.00"),
            platform_fee=Decimal("0.00"),
            total_fee=Decimal("0.00"),
            net_amount=Decimal("100.00"),
            refunded_amount=Decimal("0.00"),
            paid_at=timezone.now(),
        )

        PaymentLinkPaymentAllocationFactory(
            payment=payment,
            amount=Decimal("70.00"),
            currency=payment.currency,
            allocated=True,
        )

        allocation = PaymentLinkPaymentAllocationFactory.build(
            payment=payment,
            amount=Decimal("40.00"),
            currency=payment.currency,
            status=PaymentLinkPaymentAllocation.Status.ALLOCATED,
            allocated_at=timezone.now(),
        )

        with pytest.raises(ValidationError) as exc_info:
            allocation.full_clean()

        assert "amount" in exc_info.value.message_dict

    def test_committed_allocations_may_equal_payment_net_amount(self):
        payment = PaymentLinkPaymentFactory(
            status=PaymentLinkPaymentFactory._meta.model.Status.SUCCEEDED,
            amount=Decimal("100.00"),
            provider_fee=Decimal("0.00"),
            platform_fee=Decimal("0.00"),
            total_fee=Decimal("0.00"),
            net_amount=Decimal("100.00"),
            refunded_amount=Decimal("0.00"),
            paid_at=timezone.now(),
        )

        allocation = PaymentLinkPaymentAllocationFactory.build(
            payment=payment,
            amount=Decimal("100.00"),
            currency=payment.currency,
            status=PaymentLinkPaymentAllocation.Status.ALLOCATED,
            allocated_at=timezone.now(),
        )

        allocation.full_clean()

    def test_pending_allocations_do_not_consume_allocatable_balance(self):
        payment = PaymentLinkPaymentFactory(
            status=PaymentLinkPaymentFactory._meta.model.Status.SUCCEEDED,
            amount=Decimal("100.00"),
            provider_fee=Decimal("0.00"),
            platform_fee=Decimal("0.00"),
            total_fee=Decimal("0.00"),
            net_amount=Decimal("100.00"),
            refunded_amount=Decimal("0.00"),
            paid_at=timezone.now(),
        )

        PaymentLinkPaymentAllocationFactory(
            payment=payment,
            amount=Decimal("90.00"),
            currency=payment.currency,
            status=PaymentLinkPaymentAllocation.Status.PENDING,
        )

        allocation = PaymentLinkPaymentAllocationFactory.build(
            payment=payment,
            amount=Decimal("100.00"),
            currency=payment.currency,
            status=PaymentLinkPaymentAllocation.Status.ALLOCATED,
            allocated_at=timezone.now(),
        )

        allocation.full_clean()

    def test_unique_reference_constraint(self):
        allocation = PaymentLinkPaymentAllocationFactory()

        duplicate = PaymentLinkPaymentAllocationFactory.build(
            payment=allocation.payment,
            reference=allocation.reference,
            beneficiary_reference="another-beneficiary",
        )

        with pytest.raises(ValidationError):
            duplicate.full_clean()

    def test_database_enforces_unique_reference(self):
        allocation = PaymentLinkPaymentAllocationFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkPaymentAllocation.objects.create(
                    payment=allocation.payment,
                    reference=allocation.reference,
                    allocation_type=allocation.allocation_type,
                    beneficiary_reference="another-beneficiary",
                    amount=Decimal("10.00"),
                    currency=allocation.currency,
                )

    def test_idempotency_key_is_unique_per_payment(self):
        allocation = PaymentLinkPaymentAllocationFactory(
            idempotency_key="same-key",
        )

        duplicate = PaymentLinkPaymentAllocationFactory.build(
            payment=allocation.payment,
            idempotency_key="same-key",
        )

        with pytest.raises(ValidationError):
            duplicate.full_clean()

    def test_same_idempotency_key_is_allowed_for_different_payments(self):
        first = PaymentLinkPaymentAllocationFactory(
            idempotency_key="shared-key",
        )
        second_payment = PaymentLinkPaymentFactory(
            currency=first.currency,
        )

        second = PaymentLinkPaymentAllocationFactory(
            payment=second_payment,
            currency=second_payment.currency,
            idempotency_key="shared-key",
        )

        assert first.payment_id != second.payment_id
        assert first.idempotency_key == second.idempotency_key

    def test_empty_idempotency_keys_are_not_unique_constrained(self):
        first = PaymentLinkPaymentAllocationFactory(
            idempotency_key="",
        )
        second = PaymentLinkPaymentAllocationFactory(
            payment=first.payment,
            idempotency_key="",
        )

        assert first.pk != second.pk

    def test_database_enforces_positive_amount(self):
        allocation = PaymentLinkPaymentAllocationFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkPaymentAllocation.objects.create(
                    payment=allocation.payment,
                    reference="INVALID-AMOUNT-001",
                    beneficiary_reference="beneficiary-invalid",
                    amount=Decimal("0.00"),
                    currency=allocation.currency,
                )

    def test_property_status_flags(self):
        cases = [
            (
                PaymentLinkPaymentAllocation.Status.PENDING,
                "is_pending",
                True,
            ),
            (
                PaymentLinkPaymentAllocation.Status.ALLOCATED,
                "is_allocated",
                True,
            ),
            (
                PaymentLinkPaymentAllocation.Status.SETTLED,
                "is_settled",
                True,
            ),
            (
                PaymentLinkPaymentAllocation.Status.FAILED,
                "is_failed",
                True,
            ),
            (
                PaymentLinkPaymentAllocation.Status.CANCELLED,
                "is_cancelled",
                True,
            ),
            (
                PaymentLinkPaymentAllocation.Status.REVERSED,
                "is_reversed",
                True,
            ),
        ]

        for status, property_name, expected in cases:
            allocation = PaymentLinkPaymentAllocationFactory.build(
                status=status,
            )
            assert getattr(allocation, property_name) is expected

    @pytest.mark.parametrize(
        ("status", "expected"),
        [
            (PaymentLinkPaymentAllocation.Status.PENDING, True),
            (PaymentLinkPaymentAllocation.Status.ALLOCATED, True),
            (PaymentLinkPaymentAllocation.Status.SETTLED, True),
            (PaymentLinkPaymentAllocation.Status.FAILED, False),
            (PaymentLinkPaymentAllocation.Status.CANCELLED, False),
            (PaymentLinkPaymentAllocation.Status.REVERSED, False),
        ],
    )
    def test_is_active_property(self, status, expected):
        allocation = PaymentLinkPaymentAllocationFactory.build(
            status=status,
        )

        assert allocation.is_active is expected

    @pytest.mark.parametrize(
        ("status", "expected"),
        [
            (PaymentLinkPaymentAllocation.Status.PENDING, False),
            (PaymentLinkPaymentAllocation.Status.ALLOCATED, False),
            (PaymentLinkPaymentAllocation.Status.SETTLED, True),
            (PaymentLinkPaymentAllocation.Status.FAILED, True),
            (PaymentLinkPaymentAllocation.Status.CANCELLED, True),
            (PaymentLinkPaymentAllocation.Status.REVERSED, True),
        ],
    )
    def test_is_terminal_property(self, status, expected):
        allocation = PaymentLinkPaymentAllocationFactory.build(
            status=status,
        )

        assert allocation.is_terminal is expected

    def test_payment_reference_property(self):
        allocation = PaymentLinkPaymentAllocationFactory()

        assert allocation.payment_reference == allocation.payment.reference

    def test_payment_amount_property(self):
        allocation = PaymentLinkPaymentAllocationFactory()

        assert allocation.payment_amount == allocation.payment.amount

    def test_payment_net_amount_property(self):
        allocation = PaymentLinkPaymentAllocationFactory()

        assert allocation.payment_net_amount == allocation.payment.net_amount

    def test_remaining_allocatable_amount_without_other_allocations(self):
        payment = PaymentLinkPaymentFactory(
            status=PaymentLinkPaymentFactory._meta.model.Status.SUCCEEDED,
            amount=Decimal("500.00"),
            provider_fee=Decimal("0.00"),
            platform_fee=Decimal("0.00"),
            total_fee=Decimal("0.00"),
            net_amount=Decimal("500.00"),
            refunded_amount=Decimal("0.00"),
            paid_at=timezone.now(),
        )
        allocation = PaymentLinkPaymentAllocationFactory(
            payment=payment,
            amount=Decimal("100.00"),
            currency=payment.currency,
        )

        assert allocation.remaining_allocatable_amount == Decimal("500.00")

    def test_remaining_allocatable_amount_excludes_current_allocation(self):
        payment = PaymentLinkPaymentFactory(
            status=PaymentLinkPaymentFactory._meta.model.Status.SUCCEEDED,
            amount=Decimal("500.00"),
            provider_fee=Decimal("0.00"),
            platform_fee=Decimal("0.00"),
            total_fee=Decimal("0.00"),
            net_amount=Decimal("500.00"),
            refunded_amount=Decimal("0.00"),
            paid_at=timezone.now(),
        )
        allocation = PaymentLinkPaymentAllocationFactory(
            payment=payment,
            amount=Decimal("100.00"),
            currency=payment.currency,
        )

        assert allocation.remaining_allocatable_amount == Decimal("500.00")

    def test_remaining_allocatable_amount_accounts_for_other_committed_allocations(
        self,
    ):
        payment = PaymentLinkPaymentFactory(
            status=PaymentLinkPaymentFactory._meta.model.Status.SUCCEEDED,
            amount=Decimal("500.00"),
            provider_fee=Decimal("0.00"),
            platform_fee=Decimal("0.00"),
            total_fee=Decimal("0.00"),
            net_amount=Decimal("500.00"),
            refunded_amount=Decimal("0.00"),
            paid_at=timezone.now(),
        )

        PaymentLinkPaymentAllocationFactory(
            payment=payment,
            amount=Decimal("150.00"),
            currency=payment.currency,
            allocated=True,
        )

        allocation = PaymentLinkPaymentAllocationFactory(
            payment=payment,
            amount=Decimal("50.00"),
            currency=payment.currency,
        )

        assert allocation.remaining_allocatable_amount == Decimal("350.00")

    def test_remaining_allocatable_amount_never_becomes_negative(self):
        payment = PaymentLinkPaymentFactory(
            status=PaymentLinkPaymentFactory._meta.model.Status.SUCCEEDED,
            amount=Decimal("100.00"),
            provider_fee=Decimal("0.00"),
            platform_fee=Decimal("0.00"),
            total_fee=Decimal("0.00"),
            net_amount=Decimal("100.00"),
            refunded_amount=Decimal("0.00"),
            paid_at=timezone.now(),
        )

        PaymentLinkPaymentAllocationFactory(
            payment=payment,
            amount=Decimal("100.00"),
            currency=payment.currency,
            allocated=True,
        )

        allocation = PaymentLinkPaymentAllocationFactory(
            payment=payment,
            amount=Decimal("10.00"),
            currency=payment.currency,
        )

        assert allocation.remaining_allocatable_amount == Decimal("0.00")

    def test_model_ordering_is_newest_first(self):
        first = PaymentLinkPaymentAllocationFactory()
        second = PaymentLinkPaymentAllocationFactory()

        allocations = list(
            PaymentLinkPaymentAllocation.objects.filter(
                pk__in=[first.pk, second.pk],
            )
        )

        assert allocations[0].created_at >= allocations[1].created_at

    def test_payment_relationship_uses_allocations_related_name(self):
        allocation = PaymentLinkPaymentAllocationFactory()

        assert allocation in allocation.payment.allocations.all()

    def test_payment_reference_is_protected_from_deletion(self):
        allocation = PaymentLinkPaymentAllocationFactory()

        with pytest.raises(Exception):
            allocation.payment.delete()