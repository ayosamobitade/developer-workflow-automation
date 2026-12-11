from __future__ import annotations

from decimal import Decimal
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_links.models.payments.payment_link_payment import (
    PaymentLinkPayment,
)
from core.finance.payment_links.services.payments.payment_link_payment_service import (
    PaymentLinkPaymentService,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def payment_link_payment_factory():
    from core.finance.payment_links.tests.factories.payment_link_payment_factory import (
        PaymentLinkPaymentFactory,
    )

    return PaymentLinkPaymentFactory


@pytest.fixture
def payment(payment_link_payment_factory):
    return payment_link_payment_factory()


@pytest.fixture
def payment_set(payment_link_payment_factory):
    pending = payment_link_payment_factory(
        customer_name="Ada Lovelace",
        customer_email="ada@example.com",
        customer_phone="+2348012345678",
        amount=Decimal("1000.00"),
        net_amount=Decimal("1000.00"),
        payment_channel=PaymentLinkPayment.PaymentChannel.ONLINE,
    )

    common = {
        "payment_link": pending.payment_link,
        "organization_id": pending.organization_id,
        "context_id": pending.context_id,
        "currency": pending.currency,
    }

    processing = payment_link_payment_factory(
        **common,
        status=PaymentLinkPayment.Status.PROCESSING,
        payment_channel=PaymentLinkPayment.PaymentChannel.API,
    )
    succeeded = payment_link_payment_factory(
        **common,
        status=PaymentLinkPayment.Status.SUCCEEDED,
        paid_at=timezone.now(),
        payment_channel=PaymentLinkPayment.PaymentChannel.ONLINE,
    )
    failed = payment_link_payment_factory(
        **common,
        status=PaymentLinkPayment.Status.FAILED,
        failed_at=timezone.now(),
        payment_channel=PaymentLinkPayment.PaymentChannel.MANUAL,
    )
    cancelled = payment_link_payment_factory(
        **common,
        status=PaymentLinkPayment.Status.CANCELLED,
        cancelled_at=timezone.now(),
    )
    expired = payment_link_payment_factory(
        **common,
        status=PaymentLinkPayment.Status.EXPIRED,
    )
    partially_refunded = payment_link_payment_factory(
        **common,
        status=PaymentLinkPayment.Status.PARTIALLY_REFUNDED,
        refunded_amount=Decimal("200.00"),
    )
    refunded = payment_link_payment_factory(
        **common,
        status=PaymentLinkPayment.Status.REFUNDED,
        refunded_amount=Decimal("1000.00"),
    )

    return {
        "pending": pending,
        "processing": processing,
        "succeeded": succeeded,
        "failed": failed,
        "cancelled": cancelled,
        "expired": expired,
        "partially_refunded": partially_refunded,
        "refunded": refunded,
    }


class TestPaymentLinkPaymentServiceQueries:
    def test_get_queryset_returns_payment_queryset(self, payment):
        queryset = PaymentLinkPaymentService.get_queryset()

        assert queryset.model is PaymentLinkPayment
        assert queryset.filter(pk=payment.pk).exists()

    def test_get_queryset_can_disable_relationship_loading(self, payment):
        queryset = PaymentLinkPaymentService.get_queryset(
            select_related=False,
            prefetch_related=False,
        )

        assert queryset.model is PaymentLinkPayment
        assert queryset.filter(pk=payment.pk).exists()
        assert not queryset.query.select_related

    def test_get_queryset_can_prefetch_allocations(self):
        queryset = PaymentLinkPaymentService.get_queryset(
            prefetch_related=True,
        )

        assert "allocations" in queryset._prefetch_related_lookups

    def test_get_by_id_returns_payment(self, payment):
        result = PaymentLinkPaymentService.get_by_id(payment.pk)

        assert result.pk == payment.pk

    def test_get_by_id_returns_none_for_missing_payment(self):
        assert PaymentLinkPaymentService.get_by_id(uuid4()) is None

    def test_get_by_id_returns_none_for_none(self):
        assert PaymentLinkPaymentService.get_by_id(None) is None

    def test_get_by_id_or_raise_returns_payment(self, payment):
        result = PaymentLinkPaymentService.get_by_id_or_raise(payment.pk)

        assert result.pk == payment.pk

    def test_get_by_id_or_raise_raises_for_missing_payment(self):
        with pytest.raises(PaymentLinkPayment.DoesNotExist):
            PaymentLinkPaymentService.get_by_id_or_raise(uuid4())

    def test_get_by_reference_returns_payment(self, payment):
        result = PaymentLinkPaymentService.get_by_reference(
            payment.reference,
        )

        assert result.pk == payment.pk

    def test_get_by_reference_returns_none_for_missing_reference(self):
        assert (
            PaymentLinkPaymentService.get_by_reference("missing-reference")
            is None
        )

    def test_get_by_provider_reference_returns_payment(
        self,
        payment_link_payment_factory,
    ):
        payment = payment_link_payment_factory(
            provider_reference="provider-reference-001",
        )

        result = PaymentLinkPaymentService.get_by_provider_reference(
            "provider-reference-001",
        )

        assert result.pk == payment.pk

    def test_get_by_provider_reference_supports_provider_filter(
        self,
        payment_link_payment_factory,
    ):
        payment = payment_link_payment_factory(
            provider_reference="provider-reference-002",
        )

        result = PaymentLinkPaymentService.get_by_provider_reference(
            "provider-reference-002",
            provider_id=payment.provider_id,
        )

        assert result.pk == payment.pk

    def test_get_by_provider_reference_returns_none_for_wrong_provider(
        self,
        payment_link_payment_factory,
    ):
        payment = payment_link_payment_factory(
            provider_reference="provider-reference-003",
        )

        result = PaymentLinkPaymentService.get_by_provider_reference(
            "provider-reference-003",
            provider_id=uuid4(),
        )

        assert result is None
        assert payment.provider_id is None

    def test_get_by_idempotency_key_is_scoped_to_organization(
        self,
        payment_link_payment_factory,
    ):
        payment = payment_link_payment_factory(
            idempotency_key="request-key-001",
        )

        result = PaymentLinkPaymentService.get_by_idempotency_key(
            "request-key-001",
            organization_id=payment.organization_id,
        )

        assert result.pk == payment.pk

    def test_get_by_idempotency_key_does_not_cross_organizations(
        self,
        payment_link_payment_factory,
    ):
        payment = payment_link_payment_factory(
            idempotency_key="request-key-002",
        )

        result = PaymentLinkPaymentService.get_by_idempotency_key(
            "request-key-002",
            organization_id=uuid4(),
        )

        assert result is None
        assert payment.idempotency_key == "request-key-002"

    def test_get_payments_applies_filters(self, payment_set):
        pending = payment_set["pending"]

        queryset = PaymentLinkPaymentService.get_payments(
            payment_link_id=pending.payment_link_id,
            organization_id=pending.organization_id,
            status=PaymentLinkPayment.Status.PENDING,
        )

        assert list(queryset) == [pending]

    @pytest.mark.parametrize(
        ("method_name", "status_key"),
        [
            ("get_pending_payments", "pending"),
            ("get_processing_payments", "processing"),
            ("get_successful_payments", "succeeded"),
            ("get_failed_payments", "failed"),
            ("get_cancelled_payments", "cancelled"),
            ("get_expired_payments", "expired"),
            ("get_refunded_payments", "refunded"),
            ("get_partially_refunded_payments", "partially_refunded"),
        ],
    )
    def test_status_specific_query_methods(
        self,
        payment_set,
        method_name,
        status_key,
    ):
        payment = payment_set[status_key]
        method = getattr(PaymentLinkPaymentService, method_name)

        queryset = method(
            payment_link_id=payment.payment_link_id,
            organization_id=payment.organization_id,
        )

        assert payment.pk in queryset.values_list("pk", flat=True)
        assert all(
            item.status == payment.status
            for item in queryset
        )

    def test_get_terminal_payments_returns_terminal_statuses(
        self,
        payment_set,
    ):
        payment = payment_set["pending"]

        queryset = PaymentLinkPaymentService.get_terminal_payments(
            payment_link_id=payment.payment_link_id,
            organization_id=payment.organization_id,
        )

        expected = {
            payment_set["succeeded"].pk,
            payment_set["failed"].pk,
            payment_set["cancelled"].pk,
            payment_set["expired"].pk,
            payment_set["refunded"].pk,
        }

        assert set(queryset.values_list("pk", flat=True)) == expected

    def test_get_refundable_payments_returns_only_refundable_payments(
        self,
        payment_set,
    ):
        payment = payment_set["pending"]

        queryset = PaymentLinkPaymentService.get_refundable_payments(
            payment_link_id=payment.payment_link_id,
            organization_id=payment.organization_id,
        )

        assert set(queryset.values_list("pk", flat=True)) == {
            payment_set["succeeded"].pk,
            payment_set["partially_refunded"].pk,
        }

    def test_get_payments_by_channel(self, payment_set):
        queryset = PaymentLinkPaymentService.get_payments_by_channel(
            PaymentLinkPayment.PaymentChannel.API,
        )

        assert payment_set["processing"].pk in queryset.values_list(
            "pk",
            flat=True,
        )

    def test_get_payments_by_currency(self, payment):
        queryset = PaymentLinkPaymentService.get_payments_by_currency(
            payment.currency.lower(),
        )

        assert payment.pk in queryset.values_list("pk", flat=True)

    def test_get_payments_for_payment_link(self, payment):
        queryset = PaymentLinkPaymentService.get_payments_for_payment_link(
            payment.payment_link_id,
        )

        assert payment.pk in queryset.values_list("pk", flat=True)

    def test_get_payments_for_payment_method(self, payment):
        if payment.payment_method_id is None:
            pytest.skip("The factory did not assign a payment method.")

        queryset = PaymentLinkPaymentService.get_payments_for_payment_method(
            payment.payment_method_id,
        )

        assert payment.pk in queryset.values_list("pk", flat=True)

    def test_get_payments_for_provider(self, payment):
        if payment.provider_id is None:
            pytest.skip("The factory did not assign a provider.")

        queryset = PaymentLinkPaymentService.get_payments_for_provider(
            payment.provider_id,
        )

        assert payment.pk in queryset.values_list("pk", flat=True)

    def test_get_payments_for_organization(self, payment):
        queryset = PaymentLinkPaymentService.get_payments_for_organization(
            payment.organization_id,
        )

        assert payment.pk in queryset.values_list("pk", flat=True)

    def test_get_payments_for_context(self, payment):
        if payment.context_id is None:
            pytest.skip("The factory did not assign a context.")

        queryset = PaymentLinkPaymentService.get_payments_for_context(
            payment.context_id,
        )

        assert payment.pk in queryset.values_list("pk", flat=True)

    def test_get_payments_for_customer_by_email(self, payment):
        payment.customer_email = "customer@example.com"
        payment.save(update_fields=["customer_email"])

        queryset = PaymentLinkPaymentService.get_payments_for_customer(
            customer_email="CUSTOMER@example.com",
        )

        assert payment.pk in queryset.values_list("pk", flat=True)

    def test_get_payments_for_customer_by_phone(self, payment):
        payment.customer_phone = "+2348012345678"
        payment.save(update_fields=["customer_phone"])

        queryset = PaymentLinkPaymentService.get_payments_for_customer(
            customer_phone="+2348012345678",
        )

        assert payment.pk in queryset.values_list("pk", flat=True)

    def test_get_count_supports_filters(self, payment):
        count = PaymentLinkPaymentService.get_count(
            payment_link_id=payment.payment_link_id,
            organization_id=payment.organization_id,
        )

        assert count >= 1

    def test_get_amounts_returns_aggregates(self, payment):
        amounts = PaymentLinkPaymentService.get_amounts(
            payment_id=payment.pk,
        ) if False else PaymentLinkPaymentService.get_amounts(
            reference=payment.reference,
        )

        assert amounts["total_amount"] == payment.amount
        assert amounts["total_provider_fee"] == payment.provider_fee
        assert amounts["total_platform_fee"] == payment.platform_fee
        assert amounts["total_fees"] == payment.total_fee
        assert amounts["total_net_amount"] == payment.net_amount
        assert amounts["total_refunded_amount"] == payment.refunded_amount
        assert amounts["count"] == 1

    def test_get_amounts_returns_zero_values_for_empty_queryset(self):
        amounts = PaymentLinkPaymentService.get_amounts(
            reference="nonexistent-payment-reference",
        )

        assert amounts == {
            "total_amount": Decimal("0.00"),
            "total_provider_fee": Decimal("0.00"),
            "total_platform_fee": Decimal("0.00"),
            "total_fees": Decimal("0.00"),
            "total_net_amount": Decimal("0.00"),
            "total_refunded_amount": Decimal("0.00"),
            "count": 0,
        }

    def test_get_total_amount(self, payment):
        assert PaymentLinkPaymentService.get_total_amount(
            reference=payment.reference,
        ) == payment.amount

    def test_get_total_net_amount(self, payment):
        assert PaymentLinkPaymentService.get_total_net_amount(
            reference=payment.reference,
        ) == payment.net_amount

    def test_get_total_refunded_amount(self, payment):
        assert PaymentLinkPaymentService.get_total_refunded_amount(
            reference=payment.reference,
        ) == payment.refunded_amount

    def test_exists_by_payment_id(self, payment):
        assert PaymentLinkPaymentService.exists(payment_id=payment.pk)

    def test_exists_by_reference(self, payment):
        assert PaymentLinkPaymentService.exists(
            reference=payment.reference,
        )

    def test_exists_by_provider_reference(self, payment):
        payment.provider_reference = "provider-exists-001"
        payment.save(update_fields=["provider_reference"])

        assert PaymentLinkPaymentService.exists(
            provider_reference="provider-exists-001",
        )

    def test_exists_by_idempotency_key_and_organization(self, payment):
        payment.idempotency_key = "exists-key-001"
        payment.save(update_fields=["idempotency_key"])

        assert PaymentLinkPaymentService.exists(
            idempotency_key="exists-key-001",
            organization_id=payment.organization_id,
        )

    def test_exists_returns_false_without_identity_filters(self):
        assert PaymentLinkPaymentService.exists() is False

    def test_exists_combines_supplied_filters_with_and_semantics(self, payment):
        assert PaymentLinkPaymentService.exists(
            payment_id=payment.pk,
            reference=payment.reference,
            organization_id=payment.organization_id,
        )

        assert not PaymentLinkPaymentService.exists(
            payment_id=payment.pk,
            reference="different-reference",
        )

    def test_get_status_choices_matches_model_choices(self):
        assert PaymentLinkPaymentService.get_status_choices() == list(
            PaymentLinkPayment.Status.choices
        )

    def test_get_channel_choices_matches_model_choices(self):
        assert PaymentLinkPaymentService.get_channel_choices() == list(
            PaymentLinkPayment.PaymentChannel.choices
        )

    def test_get_status_counts(self, payment_set):
        payment = payment_set["pending"]

        counts = PaymentLinkPaymentService.get_status_counts(
            payment_link_id=payment.payment_link_id,
            organization_id=payment.organization_id,
        )

        assert counts[PaymentLinkPayment.Status.PENDING] == 1
        assert counts[PaymentLinkPayment.Status.PROCESSING] == 1
        assert counts[PaymentLinkPayment.Status.SUCCEEDED] == 1
        assert counts[PaymentLinkPayment.Status.FAILED] == 1
        assert counts[PaymentLinkPayment.Status.CANCELLED] == 1
        assert counts[PaymentLinkPayment.Status.EXPIRED] == 1
        assert counts[PaymentLinkPayment.Status.PARTIALLY_REFUNDED] == 1
        assert counts[PaymentLinkPayment.Status.REFUNDED] == 1

    def test_get_channel_counts(self, payment_set):
        payment = payment_set["pending"]

        counts = PaymentLinkPaymentService.get_channel_counts(
            payment_link_id=payment.payment_link_id,
            organization_id=payment.organization_id,
        )

        assert counts[PaymentLinkPayment.PaymentChannel.ONLINE] == 2
        assert counts[PaymentLinkPayment.PaymentChannel.API] == 1
        assert counts[PaymentLinkPayment.PaymentChannel.MANUAL] == 2
        assert counts[PaymentLinkPayment.PaymentChannel.OTHER] == 3


class TestPaymentLinkPaymentServiceCreate:
    def test_create_payment_with_minimal_required_data(self, payment):
        created = PaymentLinkPaymentService.create(
            payment_link_id=payment.payment_link_id,
            organization_id=payment.organization_id,
            context_id=payment.context_id,
            reference="service-create-001",
            amount=Decimal("2500.00"),
            currency="NGN",
        )

        assert created.pk is not None
        assert created.payment_link_id == payment.payment_link_id
        assert created.organization_id == payment.organization_id
        assert created.context_id == payment.context_id
        assert created.reference == "service-create-001"
        assert created.status == PaymentLinkPayment.Status.PENDING
        assert created.amount == Decimal("2500.00")
        assert created.total_fee == Decimal("0.00")
        assert created.net_amount == Decimal("2500.00")
        assert created.refunded_amount == Decimal("0.00")
        assert created.metadata == {}

    def test_create_calculates_fees_and_net_amount(self, payment):
        created = PaymentLinkPaymentService.create(
            payment_link_id=payment.payment_link_id,
            organization_id=payment.organization_id,
            context_id=payment.context_id,
            reference="service-create-fees-001",
            amount=Decimal("5000.00"),
            currency="NGN",
            provider_fee=Decimal("75.00"),
            platform_fee=Decimal("25.00"),
        )

        assert created.provider_fee == Decimal("75.00")
        assert created.platform_fee == Decimal("25.00")
        assert created.total_fee == Decimal("100.00")
        assert created.net_amount == Decimal("4900.00")

    def test_create_preserves_optional_customer_and_metadata(self, payment):
        created = PaymentLinkPaymentService.create(
            payment_link_id=payment.payment_link_id,
            organization_id=payment.organization_id,
            context_id=payment.context_id,
            reference="service-create-customer-001",
            amount=Decimal("1500.00"),
            currency="NGN",
            customer_name="Ada Lovelace",
            customer_email="ada@example.com",
            customer_phone="+2348012345678",
            description="Course registration",
            metadata={"source": "website", "order": "order-001"},
        )

        assert created.customer_name == "Ada Lovelace"
        assert created.customer_email == "ada@example.com"
        assert created.customer_phone == "+2348012345678"
        assert created.description == "Course registration"
        assert created.metadata == {
            "source": "website",
            "order": "order-001",
        }

    def test_create_defaults_organization_and_context_from_payment_link(
        self,
        payment,
    ):
        payment_link = payment.payment_link

        if getattr(payment_link, "organization_id", None) is None:
            pytest.skip("PaymentLink does not expose organization_id.")

        created = PaymentLinkPaymentService.create(
            payment_link_id=payment_link.pk,
            reference="service-create-default-tenant-001",
            amount=Decimal("1000.00"),
            currency=payment.currency,
        )

        assert created.organization_id == payment_link.organization_id

        if hasattr(payment_link, "context_id"):
            assert created.context_id == payment_link.context_id

    def test_create_is_idempotent_within_organization(self, payment):
        data = {
            "payment_link_id": payment.payment_link_id,
            "organization_id": payment.organization_id,
            "context_id": payment.context_id,
            "idempotency_key": "service-idempotency-001",
            "amount": Decimal("1000.00"),
            "currency": "NGN",
        }

        first = PaymentLinkPaymentService.create(
            reference="service-idempotent-first-001",
            **data,
        )
        second = PaymentLinkPaymentService.create(
            reference="service-idempotent-second-001",
            **data,
        )

        assert second.pk == first.pk
        assert PaymentLinkPayment.objects.filter(
            organization_id=payment.organization_id,
            idempotency_key="service-idempotency-001",
        ).count() == 1

    def test_create_allows_same_idempotency_key_for_different_organizations(
        self,
        payment,
        payment_link_payment_factory,
    ):
        other = payment_link_payment_factory()

        first = PaymentLinkPaymentService.create(
            payment_link_id=payment.payment_link_id,
            organization_id=payment.organization_id,
            context_id=payment.context_id,
            reference="service-idempotency-org-a",
            idempotency_key="shared-idempotency-key",
            amount=Decimal("1000.00"),
            currency=payment.currency,
        )

        second = PaymentLinkPaymentService.create(
            payment_link_id=other.payment_link_id,
            organization_id=other.organization_id,
            context_id=other.context_id,
            reference="service-idempotency-org-b",
            idempotency_key="shared-idempotency-key",
            amount=Decimal("1000.00"),
            currency=other.currency,
        )

        assert first.organization_id != second.organization_id
        assert first.pk != second.pk

    def test_create_rejects_missing_payment_link(self):
        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.create(
                payment_link_id=None,
                organization_id=uuid4(),
                reference="service-create-no-link",
                amount=Decimal("1000.00"),
                currency="NGN",
            )

    def test_create_rejects_unknown_payment_link(self):
        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.create(
                payment_link_id=uuid4(),
                organization_id=uuid4(),
                reference="service-create-unknown-link",
                amount=Decimal("1000.00"),
                currency="NGN",
            )

    def test_create_rejects_missing_organization(self, payment):
        payment_link_model = type(payment.payment_link)
        payment_link = payment_link_model.objects.create(
            **{
                field.attname: getattr(payment.payment_link, field.attname)
                for field in payment_link_model._meta.concrete_fields
                if field.primary_key is False
                and field.name not in {"created_at", "updated_at"}
                and not field.auto_created
                and not field.many_to_many
            }
        ) if False else payment.payment_link

        if getattr(payment_link, "organization_id", None) is not None:
            pytest.skip(
                "The supplied payment link provides an organization by default."
            )

        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.create(
                payment_link_id=payment_link.pk,
                reference="service-create-no-organization",
                amount=Decimal("1000.00"),
                currency="NGN",
            )

    def test_create_rejects_unsupported_fields(self, payment):
        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.create(
                payment_link_id=payment.payment_link_id,
                organization_id=payment.organization_id,
                reference="service-create-invalid-field",
                amount=Decimal("1000.00"),
                currency="NGN",
                status=PaymentLinkPayment.Status.SUCCEEDED,
            )

    def test_create_rejects_missing_amount(self, payment):
        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.create(
                payment_link_id=payment.payment_link_id,
                organization_id=payment.organization_id,
                reference="service-create-no-amount",
                currency="NGN",
            )

    def test_create_rejects_invalid_amount(self, payment):
        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.create(
                payment_link_id=payment.payment_link_id,
                organization_id=payment.organization_id,
                reference="service-create-invalid-amount",
                amount="not-a-number",
                currency="NGN",
            )

    def test_create_rejects_non_finite_amount(self, payment):
        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.create(
                payment_link_id=payment.payment_link_id,
                organization_id=payment.organization_id,
                reference="service-create-infinite-amount",
                amount="Infinity",
                currency="NGN",
            )

    def test_create_rejects_fees_exceeding_amount(self, payment):
        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.create(
                payment_link_id=payment.payment_link_id,
                organization_id=payment.organization_id,
                reference="service-create-excessive-fees",
                amount=Decimal("100.00"),
                currency="NGN",
                provider_fee=Decimal("80.00"),
                platform_fee=Decimal("30.00"),
            )

    def test_create_rejects_invalid_currency(self, payment):
        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.create(
                payment_link_id=payment.payment_link_id,
                organization_id=payment.organization_id,
                reference="service-create-invalid-currency",
                amount=Decimal("1000.00"),
                currency="ngn",
            )

    def test_create_rejects_duplicate_reference(self, payment):
        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.create(
                payment_link_id=payment.payment_link_id,
                organization_id=payment.organization_id,
                context_id=payment.context_id,
                reference=payment.reference,
                amount=Decimal("1000.00"),
                currency=payment.currency,
            )

    def test_create_rejects_organization_mismatch(self, payment):
        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.create(
                payment_link_id=payment.payment_link_id,
                organization_id=uuid4(),
                context_id=payment.context_id,
                reference="service-create-org-mismatch",
                amount=Decimal("1000.00"),
                currency=payment.currency,
            )

    def test_create_rejects_context_mismatch(self, payment):
        if payment.context_id is None:
            pytest.skip("The payment link has no context.")

        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.create(
                payment_link_id=payment.payment_link_id,
                organization_id=payment.organization_id,
                context_id=uuid4(),
                reference="service-create-context-mismatch",
                amount=Decimal("1000.00"),
                currency=payment.currency,
            )


class TestPaymentLinkPaymentServiceUpdate:
    def test_update_pending_payment(self, payment):
        updated = PaymentLinkPaymentService.update(
            payment.pk,
            customer_name="Updated Customer",
            description="Updated description",
        )

        assert updated.customer_name == "Updated Customer"
        assert updated.description == "Updated description"

        payment.refresh_from_db()
        assert payment.customer_name == "Updated Customer"
        assert payment.description == "Updated description"

    def test_update_processing_payment(self, payment_link_payment_factory):
        payment = payment_link_payment_factory(
            status=PaymentLinkPayment.Status.PROCESSING,
        )

        updated = PaymentLinkPaymentService.update(
            payment.pk,
            provider_response_message="Processing with provider",
        )

        assert updated.provider_response_message == "Processing with provider"

    def test_update_recalculates_consistent_amount_fields(self, payment):
        updated = PaymentLinkPaymentService.update(
            payment.pk,
            amount=Decimal("2000.00"),
            provider_fee=Decimal("20.00"),
            platform_fee=Decimal("10.00"),
            total_fee=Decimal("30.00"),
            net_amount=Decimal("1970.00"),
        )

        assert updated.amount == Decimal("2000.00")
        assert updated.total_fee == Decimal("30.00")
        assert updated.net_amount == Decimal("1970.00")

    def test_update_rejects_unsupported_fields(self, payment):
        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.update(
                payment.pk,
                status=PaymentLinkPayment.Status.SUCCEEDED,
            )

    def test_update_rejects_terminal_payment(self, payment_link_payment_factory):
        payment = payment_link_payment_factory(
            status=PaymentLinkPayment.Status.SUCCEEDED,
            paid_at=timezone.now(),
        )

        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.update(
                payment.pk,
                description="Should not update",
            )

    def test_update_rejects_failed_payment(self, payment_link_payment_factory):
        payment = payment_link_payment_factory(
            status=PaymentLinkPayment.Status.FAILED,
            failed_at=timezone.now(),
        )

        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.update(
                payment.pk,
                description="Should not update",
            )

    def test_update_rejects_missing_payment(self):
        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.update(
                uuid4(),
                description="Missing payment",
            )

    def test_update_rejects_none_payment_id(self):
        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.update(
                None,
                description="Missing payment",
            )

    def test_update_rejects_inconsistent_total_fee(self, payment):
        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.update(
                payment.pk,
                provider_fee=Decimal("10.00"),
                platform_fee=Decimal("5.00"),
                total_fee=Decimal("20.00"),
                net_amount=Decimal("980.00"),
            )

    def test_update_rejects_inconsistent_net_amount(self, payment):
        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.update(
                payment.pk,
                amount=Decimal("2000.00"),
                net_amount=Decimal("1000.00"),
            )

    def test_update_does_not_persist_invalid_changes(self, payment):
        original_description = payment.description

        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.update(
                payment.pk,
                description="Invalid update",
                currency="invalid",
            )

        payment.refresh_from_db()
        assert payment.description == original_description


class TestPaymentLinkPaymentServiceLifecycle:
    def test_start_processing_changes_status(self, payment):
        updated = PaymentLinkPaymentService.start_processing(
            payment.pk,
            provider_reference="gateway-txn-001",
            provider_response_code="PENDING",
            provider_response_message="Awaiting provider confirmation",
        )

        assert updated.status == PaymentLinkPayment.Status.PROCESSING
        assert updated.provider_reference == "gateway-txn-001"
        assert updated.provider_response_code == "PENDING"
        assert (
            updated.provider_response_message
            == "Awaiting provider confirmation"
        )

    def test_start_processing_accepts_provider_id(self, payment):
        provider = payment.provider
        if provider is None:
            pytest.skip("The payment factory did not assign a provider.")

        updated = PaymentLinkPaymentService.start_processing(
            payment.pk,
            provider_id=provider.pk,
        )

        assert updated.provider_id == provider.pk
        assert updated.status == PaymentLinkPayment.Status.PROCESSING

    def test_start_processing_rejects_non_pending_payment(
        self,
        payment_link_payment_factory,
    ):
        payment = payment_link_payment_factory(
            status=PaymentLinkPayment.Status.PROCESSING,
        )

        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.start_processing(payment.pk)

    def test_start_processing_rejects_missing_payment(self):
        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.start_processing(uuid4())

    def test_mark_succeeded_sets_completion_timestamp(self, payment):
        updated = PaymentLinkPaymentService.mark_succeeded(payment.pk)

        assert updated.status == PaymentLinkPayment.Status.SUCCEEDED
        assert updated.paid_at is not None
        assert updated.failed_at is None
        assert updated.cancelled_at is None

    def test_mark_succeeded_accepts_explicit_paid_timestamp(self, payment):
        paid_at = timezone.now() - timezone.timedelta(minutes=5)

        updated = PaymentLinkPaymentService.mark_succeeded(
            payment.pk,
            paid_at=paid_at,
        )

        assert updated.paid_at == paid_at

    def test_mark_succeeded_calculates_updated_fees(self, payment):
        updated = PaymentLinkPaymentService.mark_succeeded(
            payment.pk,
            provider_fee=Decimal("25.00"),
            platform_fee=Decimal("15.00"),
        )

        assert updated.status == PaymentLinkPayment.Status.SUCCEEDED
        assert updated.provider_fee == Decimal("25.00")
        assert updated.platform_fee == Decimal("15.00")
        assert updated.total_fee == Decimal("40.00")
        assert updated.net_amount == updated.amount - Decimal("40.00")

    def test_mark_succeeded_clears_previous_failure_details(self, payment):
        payment.failure_code = "OLD_FAILURE"
        payment.failure_message = "Previous failure"
        payment.save(update_fields=["failure_code", "failure_message"])

        updated = PaymentLinkPaymentService.mark_succeeded(payment.pk)

        assert updated.failure_code == ""
        assert updated.failure_message == ""

    def test_mark_succeeded_rejects_excessive_fees(self, payment):
        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.mark_succeeded(
                payment.pk,
                provider_fee=payment.amount,
                platform_fee=Decimal("1.00"),
            )

        payment.refresh_from_db()
        assert payment.status == PaymentLinkPayment.Status.PENDING

    def test_mark_succeeded_rejects_already_succeeded_payment(
        self,
        payment_link_payment_factory,
    ):
        payment = payment_link_payment_factory(
            status=PaymentLinkPayment.Status.SUCCEEDED,
            paid_at=timezone.now(),
        )

        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.mark_succeeded(payment.pk)

    def test_mark_failed_sets_failure_details(self, payment):
        updated = PaymentLinkPaymentService.mark_failed(
            payment.pk,
            failure_code="DECLINED",
            failure_message="The transaction was declined.",
            provider_response_code="05",
            provider_response_message="Do not honor",
        )

        assert updated.status == PaymentLinkPayment.Status.FAILED
        assert updated.failed_at is not None
        assert updated.failure_code == "DECLINED"
        assert updated.failure_message == "The transaction was declined."
        assert updated.provider_response_code == "05"
        assert updated.provider_response_message == "Do not honor"

    def test_mark_failed_accepts_explicit_timestamp(self, payment):
        failed_at = timezone.now() - timezone.timedelta(minutes=10)

        updated = PaymentLinkPaymentService.mark_failed(
            payment.pk,
            failed_at=failed_at,
        )

        assert updated.failed_at == failed_at

    def test_mark_failed_rejects_terminal_payment(
        self,
        payment_link_payment_factory,
    ):
        payment = payment_link_payment_factory(
            status=PaymentLinkPayment.Status.CANCELLED,
            cancelled_at=timezone.now(),
        )

        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.mark_failed(payment.pk)

    def test_cancel_sets_timestamp_and_reason(self, payment):
        updated = PaymentLinkPaymentService.cancel(
            payment.pk,
            reason="Customer requested cancellation.",
        )

        assert updated.status == PaymentLinkPayment.Status.CANCELLED
        assert updated.cancelled_at is not None
        assert updated.failure_message == "Customer requested cancellation."

    def test_cancel_accepts_explicit_timestamp(self, payment):
        cancelled_at = timezone.now() - timezone.timedelta(minutes=2)

        updated = PaymentLinkPaymentService.cancel(
            payment.pk,
            cancelled_at=cancelled_at,
        )

        assert updated.cancelled_at == cancelled_at

    def test_cancel_rejects_terminal_payment(
        self,
        payment_link_payment_factory,
    ):
        payment = payment_link_payment_factory(
            status=PaymentLinkPayment.Status.SUCCEEDED,
            paid_at=timezone.now(),
        )

        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.cancel(payment.pk)

    def test_expire_pending_payment_without_expiry_date(self, payment):
        updated = PaymentLinkPaymentService.expire(payment.pk)

        assert updated.status == PaymentLinkPayment.Status.EXPIRED

    def test_expire_payment_after_expiry_time(self, payment):
        payment.expires_at = timezone.now() - timezone.timedelta(minutes=1)
        payment.save(update_fields=["expires_at"])

        updated = PaymentLinkPaymentService.expire(payment.pk)

        assert updated.status == PaymentLinkPayment.Status.EXPIRED

    def test_expire_accepts_explicit_expiry_timestamp(self, payment):
        expires_at = timezone.now() - timezone.timedelta(minutes=5)
        payment.expires_at = expires_at
        payment.save(update_fields=["expires_at"])

        updated = PaymentLinkPaymentService.expire(
            payment.pk,
            expired_at=timezone.now(),
        )

        assert updated.status == PaymentLinkPayment.Status.EXPIRED

    def test_expire_rejects_payment_that_has_not_expired(self, payment):
        payment.expires_at = timezone.now() + timezone.timedelta(hours=1)
        payment.save(update_fields=["expires_at"])

        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.expire(payment.pk)

        payment.refresh_from_db()
        assert payment.status == PaymentLinkPayment.Status.PENDING

    def test_expire_rejects_terminal_payment(
        self,
        payment_link_payment_factory,
    ):
        payment = payment_link_payment_factory(
            status=PaymentLinkPayment.Status.FAILED,
            failed_at=timezone.now(),
        )

        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.expire(payment.pk)

    def test_refund_records_partial_refund(
        self,
        payment_link_payment_factory,
    ):
        payment = payment_link_payment_factory(
            status=PaymentLinkPayment.Status.SUCCEEDED,
            paid_at=timezone.now(),
            amount=Decimal("1000.00"),
            refunded_amount=Decimal("0.00"),
        )

        updated = PaymentLinkPaymentService.refund(
            payment.pk,
            Decimal("250.00"),
        )

        assert updated.status == PaymentLinkPayment.Status.PARTIALLY_REFUNDED
        assert updated.refunded_amount == Decimal("250.00")
        assert updated.remaining_refundable_amount == Decimal("750.00")

    def test_refund_records_full_refund(
        self,
        payment_link_payment_factory,
    ):
        payment = payment_link_payment_factory(
            status=PaymentLinkPayment.Status.SUCCEEDED,
            paid_at=timezone.now(),
            amount=Decimal("1000.00"),
            refunded_amount=Decimal("0.00"),
        )

        updated = PaymentLinkPaymentService.refund(payment.pk)

        assert updated.status == PaymentLinkPayment.Status.REFUNDED
        assert updated.refunded_amount == Decimal("1000.00")
        assert updated.remaining_refundable_amount == Decimal("0.00")

    def test_refund_can_complete_a_previous_partial_refund(
        self,
        payment_link_payment_factory,
    ):
        payment = payment_link_payment_factory(
            status=PaymentLinkPayment.Status.PARTIALLY_REFUNDED,
            paid_at=timezone.now(),
            amount=Decimal("1000.00"),
            refunded_amount=Decimal("300.00"),
        )

        updated = PaymentLinkPaymentService.refund(
            payment.pk,
            Decimal("700.00"),
        )

        assert updated.status == PaymentLinkPayment.Status.REFUNDED
        assert updated.refunded_amount == Decimal("1000.00")

    def test_refund_defaults_to_remaining_refundable_amount(
        self,
        payment_link_payment_factory,
    ):
        payment = payment_link_payment_factory(
            status=PaymentLinkPayment.Status.PARTIALLY_REFUNDED,
            paid_at=timezone.now(),
            amount=Decimal("1000.00"),
            refunded_amount=Decimal("400.00"),
        )

        updated = PaymentLinkPaymentService.refund(payment.pk)

        assert updated.refunded_amount == Decimal("1000.00")
        assert updated.status == PaymentLinkPayment.Status.REFUNDED

    def test_refund_updates_provider_response_details(
        self,
        payment_link_payment_factory,
    ):
        payment = payment_link_payment_factory(
            status=PaymentLinkPayment.Status.SUCCEEDED,
            paid_at=timezone.now(),
            amount=Decimal("1000.00"),
        )

        updated = PaymentLinkPaymentService.refund(
            payment.pk,
            Decimal("100.00"),
            provider_reference="refund-provider-ref-001",
            provider_response_code="REFUND_OK",
            provider_response_message="Refund accepted",
        )

        assert updated.provider_reference == "refund-provider-ref-001"
        assert updated.provider_response_code == "REFUND_OK"
        assert updated.provider_response_message == "Refund accepted"

    def test_refund_rejects_zero_amount(
        self,
        payment_link_payment_factory,
    ):
        payment = payment_link_payment_factory(
            status=PaymentLinkPayment.Status.SUCCEEDED,
            paid_at=timezone.now(),
        )

        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.refund(
                payment.pk,
                Decimal("0.00"),
            )

    def test_refund_rejects_negative_amount(
        self,
        payment_link_payment_factory,
    ):
        payment = payment_link_payment_factory(
            status=PaymentLinkPayment.Status.SUCCEEDED,
            paid_at=timezone.now(),
        )

        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.refund(
                payment.pk,
                Decimal("-1.00"),
            )

    def test_refund_rejects_amount_above_remaining_balance(
        self,
        payment_link_payment_factory,
    ):
        payment = payment_link_payment_factory(
            status=PaymentLinkPayment.Status.PARTIALLY_REFUNDED,
            paid_at=timezone.now(),
            amount=Decimal("1000.00"),
            refunded_amount=Decimal("300.00"),
        )

        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.refund(
                payment.pk,
                Decimal("700.01"),
            )

        payment.refresh_from_db()
        assert payment.refunded_amount == Decimal("300.00")

    def test_refund_rejects_non_refundable_status(
        self,
        payment_link_payment_factory,
    ):
        payment = payment_link_payment_factory(
            status=PaymentLinkPayment.Status.PENDING,
        )

        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.refund(
                payment.pk,
                Decimal("100.00"),
            )

    def test_refund_rejects_invalid_decimal(self, payment):
        payment.status = PaymentLinkPayment.Status.SUCCEEDED
        payment.paid_at = timezone.now()
        payment.save(update_fields=["status", "paid_at"])

        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.refund(
                payment.pk,
                "not-a-decimal",
            )

    def test_refund_rejects_non_finite_decimal(self, payment):
        payment.status = PaymentLinkPayment.Status.SUCCEEDED
        payment.paid_at = timezone.now()
        payment.save(update_fields=["status", "paid_at"])

        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.refund(
                payment.pk,
                "NaN",
            )


class TestPaymentLinkPaymentServiceDelete:
    @pytest.mark.parametrize(
        "status",
        [
            PaymentLinkPayment.Status.PENDING,
            PaymentLinkPayment.Status.FAILED,
            PaymentLinkPayment.Status.CANCELLED,
            PaymentLinkPayment.Status.EXPIRED,
        ],
    )
    def test_delete_allows_unprocessed_or_unsuccessful_payments(
        self,
        payment_link_payment_factory,
        status,
    ):
        timestamp_fields = {
            PaymentLinkPayment.Status.FAILED: {
                "failed_at": timezone.now(),
            },
            PaymentLinkPayment.Status.CANCELLED: {
                "cancelled_at": timezone.now(),
            },
        }

        payment = payment_link_payment_factory(
            status=status,
            **timestamp_fields.get(status, {}),
        )
        payment_id = payment.pk

        result = PaymentLinkPaymentService.delete(payment_id)

        assert result is None
        assert not PaymentLinkPayment.objects.filter(pk=payment_id).exists()

    @pytest.mark.parametrize(
        "status",
        [
            PaymentLinkPayment.Status.PROCESSING,
            PaymentLinkPayment.Status.SUCCEEDED,
            PaymentLinkPayment.Status.PARTIALLY_REFUNDED,
            PaymentLinkPayment.Status.REFUNDED,
        ],
    )
    def test_delete_rejects_active_or_successful_payments(
        self,
        payment_link_payment_factory,
        status,
    ):
        extra = {}
        if status == PaymentLinkPayment.Status.SUCCEEDED:
            extra["paid_at"] = timezone.now()
        elif status == PaymentLinkPayment.Status.PARTIALLY_REFUNDED:
            extra["refunded_amount"] = Decimal("100.00")
        elif status == PaymentLinkPayment.Status.REFUNDED:
            extra["refunded_amount"] = Decimal("1000.00")

        payment = payment_link_payment_factory(
            status=status,
            **extra,
        )

        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.delete(payment.pk)

        assert PaymentLinkPayment.objects.filter(pk=payment.pk).exists()

    def test_delete_rejects_missing_payment(self):
        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.delete(uuid4())

    def test_delete_rejects_none_payment_id(self):
        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.delete(None)


class TestPaymentLinkPaymentServiceHelpers:
    def test_validate_fields_accepts_supported_create_fields(self):
        PaymentLinkPaymentService._validate_fields(
            {
                "reference": "valid-reference",
                "amount": Decimal("100.00"),
            },
            PaymentLinkPaymentService.CREATE_FIELDS,
            "create",
        )

    def test_validate_fields_rejects_unsupported_fields(self):
        with pytest.raises(ValidationError):
            PaymentLinkPaymentService._validate_fields(
                {"status": PaymentLinkPayment.Status.SUCCEEDED},
                PaymentLinkPaymentService.CREATE_FIELDS,
                "create",
            )

    def test_ensure_status_accepts_allowed_status(self, payment):
        PaymentLinkPaymentService._ensure_status(
            payment,
            {PaymentLinkPayment.Status.PENDING},
            "test operation",
        )

    def test_ensure_status_rejects_disallowed_status(
        self,
        payment_link_payment_factory,
    ):
        payment = payment_link_payment_factory(
            status=PaymentLinkPayment.Status.FAILED,
            failed_at=timezone.now(),
        )

        with pytest.raises(ValidationError):
            PaymentLinkPaymentService._ensure_status(
                payment,
                {PaymentLinkPayment.Status.PENDING},
                "test operation",
            )

    def test_apply_updates_changes_supplied_fields(self, payment):
        PaymentLinkPaymentService._apply_updates(
            payment,
            {
                "customer_name": "Updated Name",
                "description": "Updated description",
            },
        )

        assert payment.customer_name == "Updated Name"
        assert payment.description == "Updated description"

    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            ("10.50", Decimal("10.50")),
            (10, Decimal("10")),
            (10.25, Decimal("10.25")),
            (Decimal("15.75"), Decimal("15.75")),
        ],
    )
    def test_to_decimal_converts_valid_values(self, value, expected):
        assert PaymentLinkPaymentService._to_decimal(
            value,
            "amount",
        ) == expected

    def test_to_decimal_rejects_none(self):
        with pytest.raises(ValidationError):
            PaymentLinkPaymentService._to_decimal(None, "amount")

    def test_to_decimal_rejects_invalid_value(self):
        with pytest.raises(ValidationError):
            PaymentLinkPaymentService._to_decimal(
                "not-a-number",
                "amount",
            )

    @pytest.mark.parametrize("value", ["NaN", "Infinity", "-Infinity"])
    def test_to_decimal_rejects_non_finite_values(self, value):
        with pytest.raises(ValidationError):
            PaymentLinkPaymentService._to_decimal(value, "amount")


class TestPaymentLinkPaymentServiceTransactions:
    def test_failed_update_does_not_persist_partial_changes(self, payment):
        original_name = payment.customer_name

        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.update(
                payment.pk,
                customer_name="Should roll back",
                currency="bad",
            )

        payment.refresh_from_db()
        assert payment.customer_name == original_name

    def test_failed_refund_does_not_change_payment(self, payment):
        payment.status = PaymentLinkPayment.Status.SUCCEEDED
        payment.paid_at = timezone.now()
        payment.save(update_fields=["status", "paid_at"])

        original_refunded_amount = payment.refunded_amount

        with pytest.raises(ValidationError):
            PaymentLinkPaymentService.refund(
                payment.pk,
                payment.amount + Decimal("1.00"),
            )

        payment.refresh_from_db()
        assert payment.refunded_amount == original_refunded_amount
        assert payment.status == PaymentLinkPayment.Status.SUCCEEDED

    def test_successful_lifecycle_operations_persist_changes(self, payment):
        PaymentLinkPaymentService.start_processing(payment.pk)
        PaymentLinkPaymentService.mark_succeeded(payment.pk)

        payment.refresh_from_db()

        assert payment.status == PaymentLinkPayment.Status.SUCCEEDED
        assert payment.paid_at is not None

    def test_create_persists_payment_with_consistent_financial_values(
        self,
        payment,
    ):
        created = PaymentLinkPaymentService.create(
            payment_link_id=payment.payment_link_id,
            organization_id=payment.organization_id,
            context_id=payment.context_id,
            reference="service-transactional-create-001",
            amount=Decimal("10000.00"),
            currency=payment.currency,
            provider_fee=Decimal("100.00"),
            platform_fee=Decimal("50.00"),
        )

        persisted = PaymentLinkPayment.objects.get(pk=created.pk)

        assert persisted.total_fee == Decimal("150.00")
        assert persisted.net_amount == Decimal("9850.00")