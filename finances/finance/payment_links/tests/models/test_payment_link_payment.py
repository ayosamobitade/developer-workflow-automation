import uuid
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_links.models.payments.payment_link_payment import (
    PaymentLinkPayment,
)
from core.finance.payment_links.tests.factories.payment_link_payment_factory import (
    PaymentLinkPaymentFactory,
)

pytestmark = pytest.mark.django_db


class TestPaymentLinkPaymentCreation:
    def test_factory_creates_valid_payment(self):
        payment = PaymentLinkPaymentFactory()

        assert payment.pk is not None
        assert payment.reference
        assert payment.payment_link_id is not None
        assert payment.organization_id is not None

    def test_payment_uses_uuid_primary_key(self):
        payment = PaymentLinkPaymentFactory()

        assert isinstance(payment.pk, uuid.UUID)

    def test_payment_string_representation(self):
        payment = PaymentLinkPaymentFactory(
            reference="PAY-STRING-001",
            amount=Decimal("1250.00"),
            currency="NGN",
        )

        assert str(payment) == "PAY-STRING-001 - 1250.00 NGN"

    def test_payment_default_status(self):
        payment = PaymentLinkPaymentFactory()

        assert payment.status == PaymentLinkPayment.Status.PENDING

    def test_payment_default_channel(self):
        payment = PaymentLinkPaymentFactory()

        assert payment.payment_channel == PaymentLinkPayment.PaymentChannel.ONLINE

    def test_payment_default_financial_values(self):
        payment = PaymentLinkPaymentFactory()

        assert payment.provider_fee == Decimal("0.00")
        assert payment.platform_fee == Decimal("0.00")
        assert payment.total_fee == Decimal("0.00")
        assert payment.net_amount == payment.amount
        assert payment.refunded_amount == Decimal("0.00")

    def test_payment_default_metadata_is_empty_dictionary(self):
        payment = PaymentLinkPaymentFactory()

        assert payment.metadata == {}

    def test_payment_timestamps_are_populated(self):
        payment = PaymentLinkPaymentFactory()

        assert payment.created_at is not None
        assert payment.updated_at is not None

    def test_payment_ordering_is_newest_first(self):
        first = PaymentLinkPaymentFactory()
        second = PaymentLinkPaymentFactory()

        payments = list(PaymentLinkPayment.objects.all())

        assert payments.index(second) < payments.index(first)


class TestPaymentLinkPaymentChoices:
    @pytest.mark.parametrize(
        "status",
        PaymentLinkPayment.Status.values,
    )
    def test_all_payment_status_choices_are_valid(self, status):
        payment = PaymentLinkPaymentFactory(status=status)

        if status == PaymentLinkPayment.Status.SUCCEEDED:
            payment.paid_at = timezone.now()
        elif status == PaymentLinkPayment.Status.FAILED:
            payment.failed_at = timezone.now()
        elif status == PaymentLinkPayment.Status.CANCELLED:
            payment.cancelled_at = timezone.now()
        elif status == PaymentLinkPayment.Status.REFUNDED:
            payment.refunded_amount = payment.amount
        elif status == PaymentLinkPayment.Status.PARTIALLY_REFUNDED:
            payment.refunded_amount = Decimal("1.00")

        payment.full_clean()

    @pytest.mark.parametrize(
        "payment_channel",
        PaymentLinkPayment.PaymentChannel.values,
    )
    def test_all_payment_channels_are_valid(self, payment_channel):
        payment = PaymentLinkPaymentFactory(
            payment_channel=payment_channel,
        )

        payment.full_clean()


class TestPaymentLinkPaymentValidation:
    def test_full_clean_accepts_valid_payment(self):
        payment = PaymentLinkPaymentFactory()

        payment.full_clean()

    def test_rejects_blank_reference(self):
        payment = PaymentLinkPaymentFactory.build(reference="")

        with pytest.raises(ValidationError) as exc_info:
            payment.full_clean()

        assert "reference" in exc_info.value.message_dict

    def test_rejects_whitespace_reference(self):
        payment = PaymentLinkPaymentFactory.build(reference="   ")

        with pytest.raises(ValidationError) as exc_info:
            payment.full_clean()

        assert "reference" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "currency",
        ["ngn", "NG", "NGNN", "123", "N G"],
    )
    def test_rejects_invalid_currency(self, currency):
        payment = PaymentLinkPaymentFactory.build(currency=currency)

        with pytest.raises(ValidationError) as exc_info:
            payment.full_clean()

        assert "currency" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "status",
        ["unknown", "completed", "success"],
    )
    def test_rejects_unsupported_status(self, status):
        payment = PaymentLinkPaymentFactory.build(status=status)

        with pytest.raises(ValidationError) as exc_info:
            payment.full_clean()

        assert "status" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "payment_channel",
        ["unknown", "mobile", "web"],
    )
    def test_rejects_unsupported_payment_channel(self, payment_channel):
        payment = PaymentLinkPaymentFactory.build(
            payment_channel=payment_channel,
        )

        with pytest.raises(ValidationError) as exc_info:
            payment.full_clean()

        assert "payment_channel" in exc_info.value.message_dict

    def test_rejects_zero_amount(self):
        payment = PaymentLinkPaymentFactory.build(
            amount=Decimal("0.00"),
            net_amount=Decimal("0.00"),
        )

        with pytest.raises(ValidationError) as exc_info:
            payment.full_clean()

        assert "amount" in exc_info.value.message_dict

    def test_rejects_negative_amount(self):
        payment = PaymentLinkPaymentFactory.build(
            amount=Decimal("-10.00"),
            net_amount=Decimal("-10.00"),
        )

        with pytest.raises(ValidationError):
            payment.full_clean()

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("provider_fee", Decimal("-1.00")),
            ("platform_fee", Decimal("-1.00")),
            ("total_fee", Decimal("-1.00")),
            ("net_amount", Decimal("-1.00")),
            ("refunded_amount", Decimal("-1.00")),
        ],
    )
    def test_rejects_negative_monetary_values(self, field, value):
        payment = PaymentLinkPaymentFactory.build()
        setattr(payment, field, value)

        with pytest.raises(ValidationError) as exc_info:
            payment.full_clean()

        assert field in exc_info.value.message_dict

    def test_rejects_refund_greater_than_original_amount(self):
        payment = PaymentLinkPaymentFactory.build(
            refunded_amount=Decimal("1001.00"),
        )

        with pytest.raises(ValidationError) as exc_info:
            payment.full_clean()

        assert "refunded_amount" in exc_info.value.message_dict

    def test_rejects_total_fee_that_does_not_equal_component_fees(self):
        payment = PaymentLinkPaymentFactory.build(
            provider_fee=Decimal("10.00"),
            platform_fee=Decimal("5.00"),
            total_fee=Decimal("20.00"),
            net_amount=Decimal("980.00"),
        )

        with pytest.raises(ValidationError) as exc_info:
            payment.full_clean()

        assert "total_fee" in exc_info.value.message_dict

    def test_rejects_net_amount_that_does_not_match_fees(self):
        payment = PaymentLinkPaymentFactory.build(
            provider_fee=Decimal("10.00"),
            platform_fee=Decimal("5.00"),
            total_fee=Decimal("15.00"),
            net_amount=Decimal("990.00"),
        )

        with pytest.raises(ValidationError) as exc_info:
            payment.full_clean()

        assert "net_amount" in exc_info.value.message_dict

    def test_rejects_successful_payment_without_paid_timestamp(self):
        payment = PaymentLinkPaymentFactory.build(
            status=PaymentLinkPayment.Status.SUCCEEDED,
            paid_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            payment.full_clean()

        assert "paid_at" in exc_info.value.message_dict

    def test_rejects_failed_payment_without_failed_timestamp(self):
        payment = PaymentLinkPaymentFactory.build(
            status=PaymentLinkPayment.Status.FAILED,
            failed_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            payment.full_clean()

        assert "failed_at" in exc_info.value.message_dict

    def test_rejects_cancelled_payment_without_cancelled_timestamp(self):
        payment = PaymentLinkPaymentFactory.build(
            status=PaymentLinkPayment.Status.CANCELLED,
            cancelled_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            payment.full_clean()

        assert "cancelled_at" in exc_info.value.message_dict

    def test_rejects_fully_refunded_status_with_partial_refund(self):
        payment = PaymentLinkPaymentFactory.build(
            status=PaymentLinkPayment.Status.REFUNDED,
            paid_at=timezone.now(),
            refunded_amount=Decimal("500.00"),
        )

        with pytest.raises(ValidationError) as exc_info:
            payment.full_clean()

        assert "refunded_amount" in exc_info.value.message_dict

    def test_rejects_partially_refunded_status_without_refund(self):
        payment = PaymentLinkPaymentFactory.build(
            status=PaymentLinkPayment.Status.PARTIALLY_REFUNDED,
            paid_at=timezone.now(),
            refunded_amount=Decimal("0.00"),
        )

        with pytest.raises(ValidationError) as exc_info:
            payment.full_clean()

        assert "refunded_amount" in exc_info.value.message_dict

    def test_rejects_partially_refunded_status_with_full_refund(self):
        payment = PaymentLinkPaymentFactory.build(
            status=PaymentLinkPayment.Status.PARTIALLY_REFUNDED,
            paid_at=timezone.now(),
            refunded_amount=Decimal("1000.00"),
        )

        with pytest.raises(ValidationError) as exc_info:
            payment.full_clean()

        assert "refunded_amount" in exc_info.value.message_dict

    def test_rejects_non_dictionary_metadata(self):
        payment = PaymentLinkPaymentFactory.build(metadata=["invalid"])

        with pytest.raises(ValidationError) as exc_info:
            payment.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_converts_valid_numeric_monetary_values_to_decimal(self):
        payment = PaymentLinkPaymentFactory.build(
            amount="1000.00",
            provider_fee="10.00",
            platform_fee="5.00",
            total_fee="15.00",
            net_amount="985.00",
            refunded_amount="0.00",
        )

        payment.full_clean()

        assert isinstance(payment.amount, Decimal)
        assert isinstance(payment.provider_fee, Decimal)
        assert isinstance(payment.platform_fee, Decimal)
        assert isinstance(payment.total_fee, Decimal)
        assert isinstance(payment.net_amount, Decimal)
        assert isinstance(payment.refunded_amount, Decimal)


class TestPaymentLinkPaymentRelationships:
    def test_payment_link_relationship(self):
        payment = PaymentLinkPaymentFactory()

        assert payment.payment_link.payments.get(pk=payment.pk) == payment

    def test_payment_method_is_optional(self):
        payment = PaymentLinkPaymentFactory(payment_method=None)

        assert payment.payment_method is None

    def test_provider_is_optional(self):
        payment = PaymentLinkPaymentFactory(provider=None)

        assert payment.provider is None

    def test_organization_identifier_is_required(self):
        payment = PaymentLinkPaymentFactory.build(organization_id=None)

        with pytest.raises(ValidationError):
            payment.full_clean()

    def test_context_identifier_is_optional(self):
        payment = PaymentLinkPaymentFactory(context_id=None)

        payment.full_clean()

    def test_protects_payment_link_from_deletion(self):
        payment = PaymentLinkPaymentFactory()
        payment_link = payment.payment_link

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                payment_link.delete()

    def test_payment_method_deletion_sets_payment_method_to_null(
        self,
        payment_link_payment_method_factory,
    ):
        payment_method = payment_link_payment_method_factory()
        payment = PaymentLinkPaymentFactory(
            payment_link=payment_method.payment_link,
            payment_method=payment_method,
        )

        payment_method.delete()
        payment.refresh_from_db()

        assert payment.payment_method is None

    def test_provider_deletion_sets_provider_to_null(
        self,
        payment_link_provider_factory,
    ):
        provider = payment_link_provider_factory()
        payment = PaymentLinkPaymentFactory(provider=provider)

        provider.delete()
        payment.refresh_from_db()

        assert payment.provider is None

    def test_rejects_payment_method_from_another_payment_link(
        self,
        payment_link_payment_method_factory,
    ):
        payment = PaymentLinkPaymentFactory()
        another_method = payment_link_payment_method_factory()

        payment.payment_method = another_method

        with pytest.raises(ValidationError) as exc_info:
            payment.full_clean()

        assert "payment_method" in exc_info.value.message_dict

    def test_rejects_provider_that_differs_from_payment_method_provider(
        self,
        payment_link_payment_method_factory,
        payment_link_provider_factory,
    ):
        payment = PaymentLinkPaymentFactory()
        method = payment_link_payment_method_factory(
            payment_link=payment.payment_link,
        )
        another_provider = payment_link_provider_factory()

        payment.payment_method = method
        payment.provider = another_provider

        with pytest.raises(ValidationError) as exc_info:
            payment.full_clean()

        assert "provider" in exc_info.value.message_dict

    def test_rejects_organization_that_differs_from_payment_link_owner(self):
        payment = PaymentLinkPaymentFactory.build(
            organization_id=uuid.uuid4(),
        )

        with pytest.raises(ValidationError) as exc_info:
            payment.full_clean()

        assert "organization_id" in exc_info.value.message_dict

    def test_rejects_context_that_differs_from_payment_link_context(self):
        payment = PaymentLinkPaymentFactory()
        payment.payment_link.context_id = uuid.uuid4()
        payment.payment_link.save(update_fields=["context_id"])

        payment.context_id = uuid.uuid4()

        with pytest.raises(ValidationError) as exc_info:
            payment.full_clean()

        assert "context_id" in exc_info.value.message_dict


class TestPaymentLinkPaymentConstraints:
    def test_reference_must_be_unique(self):
        payment = PaymentLinkPaymentFactory()
        duplicate = PaymentLinkPaymentFactory.build(
            payment_link=payment.payment_link,
            organization_id=payment.organization_id,
            reference=payment.reference,
        )

        with pytest.raises(ValidationError) as exc_info:
            duplicate.full_clean()

        assert "reference" in exc_info.value.message_dict

    def test_database_rejects_duplicate_reference(self):
        payment = PaymentLinkPaymentFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkPaymentFactory(
                    payment_link=payment.payment_link,
                    organization_id=payment.organization_id,
                    reference=payment.reference,
                )

    def test_idempotency_key_is_unique_per_organization(self):
        payment = PaymentLinkPaymentFactory(
            with_idempotency_key=True,
        )

        duplicate = PaymentLinkPaymentFactory.build(
            payment_link=payment.payment_link,
            organization_id=payment.organization_id,
            idempotency_key=payment.idempotency_key,
        )

        with pytest.raises(ValidationError) as exc_info:
            duplicate.full_clean()

        assert "idempotency_key" in exc_info.value.message_dict

    def test_same_idempotency_key_is_allowed_for_different_organizations(
        self,
    ):
        first = PaymentLinkPaymentFactory(
            with_idempotency_key=True,
        )
        second = PaymentLinkPaymentFactory(
            with_idempotency_key=True,
            idempotency_key=first.idempotency_key,
            organization_id=uuid.uuid4(),
        )

        assert first.idempotency_key == second.idempotency_key
        assert first.organization_id != second.organization_id

    def test_empty_idempotency_keys_are_not_subject_to_unique_constraint(self):
        first = PaymentLinkPaymentFactory(idempotency_key="")
        second = PaymentLinkPaymentFactory(
            idempotency_key="",
            organization_id=first.organization_id,
        )

        assert first.pk != second.pk

    def test_database_rejects_negative_provider_fee(self):
        payment = PaymentLinkPaymentFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkPayment.objects.filter(pk=payment.pk).update(
                    provider_fee=Decimal("-1.00"),
                )

    def test_database_rejects_refund_above_amount(self):
        payment = PaymentLinkPaymentFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkPayment.objects.filter(pk=payment.pk).update(
                    refunded_amount=Decimal("1001.00"),
                )


class TestPaymentLinkPaymentProperties:
    @pytest.mark.parametrize(
        ("status", "property_name", "expected"),
        [
            (PaymentLinkPayment.Status.PENDING, "is_pending", True),
            (PaymentLinkPayment.Status.PROCESSING, "is_processing", True),
            (PaymentLinkPayment.Status.SUCCEEDED, "is_successful", True),
            (PaymentLinkPayment.Status.FAILED, "is_failed", True),
            (PaymentLinkPayment.Status.CANCELLED, "is_cancelled", True),
            (PaymentLinkPayment.Status.REFUNDED, "is_refunded", True),
            (
                PaymentLinkPayment.Status.PARTIALLY_REFUNDED,
                "is_partially_refunded",
                True,
            ),
        ],
    )
    def test_status_properties(self, status, property_name, expected):
        payment = PaymentLinkPaymentFactory(status=status)

        if status == PaymentLinkPayment.Status.SUCCEEDED:
            payment.paid_at = timezone.now()
        elif status == PaymentLinkPayment.Status.FAILED:
            payment.failed_at = timezone.now()
        elif status == PaymentLinkPayment.Status.CANCELLED:
            payment.cancelled_at = timezone.now()
        elif status == PaymentLinkPayment.Status.REFUNDED:
            payment.refunded_amount = payment.amount
        elif status == PaymentLinkPayment.Status.PARTIALLY_REFUNDED:
            payment.paid_at = timezone.now()
            payment.refunded_amount = Decimal("100.00")

        assert getattr(payment, property_name) is expected

    def test_remaining_refundable_amount_for_unrefunded_payment(self):
        payment = PaymentLinkPaymentFactory(
            amount=Decimal("1000.00"),
            refunded_amount=Decimal("0.00"),
        )

        assert payment.remaining_refundable_amount == Decimal("1000.00")

    def test_remaining_refundable_amount_for_partially_refunded_payment(self):
        payment = PaymentLinkPaymentFactory(
            amount=Decimal("1000.00"),
            refunded_amount=Decimal("250.00"),
        )

        assert payment.remaining_refundable_amount == Decimal("750.00")

    def test_remaining_refundable_amount_is_zero_when_fully_refunded(self):
        payment = PaymentLinkPaymentFactory(
            amount=Decimal("1000.00"),
            refunded_amount=Decimal("1000.00"),
        )

        assert payment.remaining_refundable_amount == Decimal("0.00")

    def test_remaining_refundable_amount_never_becomes_negative(self):
        payment = PaymentLinkPaymentFactory.build(
            amount=Decimal("1000.00"),
            refunded_amount=Decimal("1200.00"),
        )

        assert payment.remaining_refundable_amount == Decimal("0.00")

    def test_successful_payment_is_refundable(self):
        payment = PaymentLinkPaymentFactory(succeeded=True)

        assert payment.is_refundable is True

    def test_partially_refunded_payment_remains_refundable(self):
        payment = PaymentLinkPaymentFactory(partially_refunded=True)

        assert payment.is_refundable is True

    def test_fully_refunded_payment_is_not_refundable(self):
        payment = PaymentLinkPaymentFactory(refunded=True)

        assert payment.is_refundable is False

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
    def test_non_successful_payment_is_not_refundable(self, status):
        payment = PaymentLinkPaymentFactory(status=status)

        assert payment.is_refundable is False

    @pytest.mark.parametrize(
        "status",
        [
            PaymentLinkPayment.Status.SUCCEEDED,
            PaymentLinkPayment.Status.FAILED,
            PaymentLinkPayment.Status.CANCELLED,
            PaymentLinkPayment.Status.EXPIRED,
            PaymentLinkPayment.Status.REFUNDED,
        ],
    )
    def test_terminal_status_property(self, status):
        payment = PaymentLinkPaymentFactory(status=status)

        assert payment.is_terminal is True

    @pytest.mark.parametrize(
        "status",
        [
            PaymentLinkPayment.Status.PENDING,
            PaymentLinkPayment.Status.PROCESSING,
            PaymentLinkPayment.Status.PARTIALLY_REFUNDED,
        ],
    )
    def test_non_terminal_status_property(self, status):
        payment = PaymentLinkPaymentFactory(status=status)

        assert payment.is_terminal is False


class TestPaymentLinkPaymentPersistence:
    def test_save_persists_payment_fields(self):
        payment = PaymentLinkPaymentFactory(
            amount=Decimal("2500.00"),
            provider_fee=Decimal("25.00"),
            platform_fee=Decimal("15.00"),
            total_fee=Decimal("40.00"),
            net_amount=Decimal("2460.00"),
            customer_name="Ada Example",
            metadata={"order_id": "ORDER-001"},
        )

        payment.refresh_from_db()

        assert payment.amount == Decimal("2500.00")
        assert payment.total_fee == Decimal("40.00")
        assert payment.net_amount == Decimal("2460.00")
        assert payment.customer_name == "Ada Example"
        assert payment.metadata == {"order_id": "ORDER-001"}

    def test_updated_at_changes_after_save(self):
        payment = PaymentLinkPaymentFactory()
        original_updated_at = payment.updated_at

        payment.description = "Updated payment description"
        payment.save()
        payment.refresh_from_db()

        assert payment.updated_at >= original_updated_at

    def test_payment_can_be_retrieved_by_reference(self):
        payment = PaymentLinkPaymentFactory()

        assert PaymentLinkPayment.objects.get(
            reference=payment.reference,
        ) == payment

    def test_provider_reference_can_be_blank(self):
        payment = PaymentLinkPaymentFactory(provider_reference="")

        assert payment.provider_reference == ""

    def test_optional_customer_fields_can_be_blank(self):
        payment = PaymentLinkPaymentFactory(
            customer_name="",
            customer_email="",
            customer_phone="",
        )

        payment.full_clean()