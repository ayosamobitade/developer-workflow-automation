from decimal import Decimal
from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_links.models.usage.payment_link_redemption import (
    PaymentLinkRedemption,
)
from core.finance.payment_links.services.usage.payment_link_redemption_service import (
    PaymentLinkRedemptionService,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)
from core.finance.payment_links.tests.factories.payment_link_payment_factory import (
    PaymentLinkPaymentFactory,
)
from core.finance.payment_links.tests.factories.payment_link_redemption_factory import (
    PaymentLinkRedemptionFactory,
)


pytestmark = pytest.mark.django_db


def create_redemption(**overrides):
    return PaymentLinkRedemptionFactory.create(**overrides)


class TestPaymentLinkRedemptionServiceReadOperations:
    def test_get_queryset_returns_redemption_queryset(self):
        redemption = create_redemption()

        queryset = PaymentLinkRedemptionService.get_queryset()

        assert redemption in queryset

    def test_get_queryset_can_disable_select_related(self):
        queryset = PaymentLinkRedemptionService.get_queryset(
            select_related=False,
        )

        assert queryset.model is PaymentLinkRedemption

    def test_get_by_id_returns_redemption(self):
        redemption = create_redemption()

        result = PaymentLinkRedemptionService.get_by_id(redemption.pk)

        assert result.pk == redemption.pk

    def test_get_by_id_returns_none_for_missing_redemption(self):
        result = PaymentLinkRedemptionService.get_by_id(
            "00000000-0000-0000-0000-000000000001",
        )

        assert result is None

    def test_get_by_id_or_raise_returns_redemption(self):
        redemption = create_redemption()

        result = PaymentLinkRedemptionService.get_by_id_or_raise(
            redemption.pk,
        )

        assert result.pk == redemption.pk

    def test_get_by_id_or_raise_raises_for_missing_redemption(self):
        with pytest.raises(PaymentLinkRedemption.DoesNotExist):
            PaymentLinkRedemptionService.get_by_id_or_raise(
                "00000000-0000-0000-0000-000000000001",
            )

    def test_get_by_reference_returns_matching_redemption(self):
        redemption = create_redemption(reference="PLR-REFERENCE-001")

        result = PaymentLinkRedemptionService.get_by_reference(
            "PLR-REFERENCE-001",
        )

        assert result.pk == redemption.pk

    def test_get_by_reference_returns_none_when_not_found(self):
        assert PaymentLinkRedemptionService.get_by_reference(
            "PLR-MISSING",
        ) is None

    def test_get_by_external_reference_returns_matching_redemption(self):
        redemption = create_redemption(
            external_reference="EXT-REDEMPTION-001",
        )

        result = PaymentLinkRedemptionService.get_by_external_reference(
            "EXT-REDEMPTION-001",
        )

        assert result.pk == redemption.pk

    def test_get_by_external_reference_can_scope_to_organization(self):
        redemption = create_redemption(
            external_reference="EXT-REDEMPTION-002",
        )

        result = PaymentLinkRedemptionService.get_by_external_reference(
            "EXT-REDEMPTION-002",
            organization_id=redemption.organization_id,
        )

        assert result.pk == redemption.pk

    def test_get_by_idempotency_key_is_scoped_to_organization(self):
        redemption = create_redemption(
            idempotency_key="redemption-idempotency-001",
        )

        result = PaymentLinkRedemptionService.get_by_idempotency_key(
            "redemption-idempotency-001",
            organization_id=redemption.organization_id,
        )

        assert result.pk == redemption.pk

    def test_get_redemptions_applies_filters(self):
        matching = create_redemption(
            currency="NGN",
            reference="PLR-NGN-001",
        )
        create_redemption(
            currency="USD",
            reference="PLR-USD-001",
        )

        results = PaymentLinkRedemptionService.get_redemptions(
            currency="NGN",
        )

        assert list(results) == [matching]

    @pytest.mark.parametrize(
        ("method_name", "status"),
        [
            ("get_pending_redemptions", PaymentLinkRedemption.Status.PENDING),
            ("get_redeemed_redemptions", PaymentLinkRedemption.Status.REDEEMED),
            ("get_successful_redemptions", PaymentLinkRedemption.Status.REDEEMED),
            ("get_failed_redemptions", PaymentLinkRedemption.Status.FAILED),
            ("get_reversed_redemptions", PaymentLinkRedemption.Status.REVERSED),
            ("get_cancelled_redemptions", PaymentLinkRedemption.Status.CANCELLED),
        ],
    )
    def test_status_specific_read_methods(self, method_name, status):
        redemption = create_redemption(status=status)

        results = getattr(PaymentLinkRedemptionService, method_name)()

        assert redemption in results

    def test_get_active_redemptions_returns_pending_records(self):
        pending = create_redemption(status=PaymentLinkRedemption.Status.PENDING)
        create_redemption(status=PaymentLinkRedemption.Status.REDEEMED)

        results = PaymentLinkRedemptionService.get_active_redemptions()

        assert pending in results
        assert results.count() == 1

    def test_get_terminal_redemptions_returns_terminal_records(self):
        redeemed = create_redemption(status=PaymentLinkRedemption.Status.REDEEMED)
        failed = create_redemption(status=PaymentLinkRedemption.Status.FAILED)
        pending = create_redemption(status=PaymentLinkRedemption.Status.PENDING)

        results = PaymentLinkRedemptionService.get_terminal_redemptions()

        assert redeemed in results
        assert failed in results
        assert pending not in results

    def test_get_reversible_redemptions_returns_redeemed_records(self):
        redeemed = create_redemption(status=PaymentLinkRedemption.Status.REDEEMED)
        create_redemption(status=PaymentLinkRedemption.Status.PENDING)

        results = PaymentLinkRedemptionService.get_reversible_redemptions()

        assert list(results) == [redeemed]

    def test_get_for_payment_link(self):
        redemption = create_redemption()
        create_redemption()

        results = PaymentLinkRedemptionService.get_for_payment_link(
            redemption.payment_link_id,
        )

        assert redemption in results
        assert all(
            item.payment_link_id == redemption.payment_link_id
            for item in results
        )

    def test_get_for_organization(self):
        redemption = create_redemption()
        create_redemption()

        results = PaymentLinkRedemptionService.get_for_organization(
            redemption.organization_id,
        )

        assert redemption in results
        assert all(
            item.organization_id == redemption.organization_id
            for item in results
        )

    def test_get_for_context(self):
        redemption = create_redemption()

        results = PaymentLinkRedemptionService.get_for_context(
            redemption.context_id,
        )

        assert redemption in results

    def test_get_for_customer(self):
        redemption = create_redemption(
            customer_email="customer@example.com",
        )
        create_redemption(customer_email="another@example.com")

        results = PaymentLinkRedemptionService.get_for_customer(
            customer_email="customer@example.com",
        )

        assert list(results) == [redemption]

    def test_get_for_beneficiary(self):
        redemption = create_redemption(
            beneficiary_reference="BENEFICIARY-001",
        )
        create_redemption(beneficiary_reference="BENEFICIARY-002")

        results = PaymentLinkRedemptionService.get_for_beneficiary(
            "BENEFICIARY-001",
        )

        assert list(results) == [redemption]

    def test_get_by_currency(self):
        redemption = create_redemption(currency="NGN")
        create_redemption(currency="USD")

        results = PaymentLinkRedemptionService.get_by_currency("NGN")

        assert redemption in results
        assert all(item.currency == "NGN" for item in results)

    def test_get_by_amount_range(self):
        matching = create_redemption(amount=Decimal("500.00"))
        create_redemption(amount=Decimal("1500.00"))

        results = PaymentLinkRedemptionService.get_by_amount_range(
            Decimal("400.00"),
            Decimal("600.00"),
        )

        assert list(results) == [matching]

    def test_get_created_between(self):
        redemption = create_redemption()
        now = timezone.now()

        results = PaymentLinkRedemptionService.get_created_between(
            now - timezone.timedelta(days=1),
            now + timezone.timedelta(days=1),
        )

        assert redemption in results

    def test_get_recent_redemptions(self):
        redemption = create_redemption()

        results = PaymentLinkRedemptionService.get_recent_redemptions(
            days=30,
            organization_id=redemption.organization_id,
        )

        assert redemption in results

    def test_get_with_failures(self):
        failed = create_redemption(
            status=PaymentLinkRedemption.Status.FAILED,
            failure_code="PAYMENT_FAILED",
        )
        create_redemption(status=PaymentLinkRedemption.Status.PENDING)

        results = PaymentLinkRedemptionService.get_with_failures()

        assert failed in results

    def test_get_with_external_references(self):
        redemption = create_redemption(
            external_reference="EXT-REFERENCE-003",
        )
        create_redemption(external_reference="")

        results = PaymentLinkRedemptionService.get_with_external_references()

        assert redemption in results

    def test_get_without_payment(self):
        redemption = create_redemption(payment=None)

        results = PaymentLinkRedemptionService.get_without_payment()

        assert redemption in results

    def test_get_with_payment(self):
        payment = PaymentLinkPaymentFactory.create()
        redemption = create_redemption(
            payment=payment,
            payment_link=payment.payment_link,
            organization_id=payment.organization_id,
            context_id=payment.context_id,
            currency=payment.currency,
            amount=payment.amount,
        )

        results = PaymentLinkRedemptionService.get_with_payment()

        assert redemption in results

    def test_get_with_beneficiary(self):
        redemption = create_redemption(
            beneficiary_reference="BEN-004",
            beneficiary_name="Beneficiary Name",
        )

        results = PaymentLinkRedemptionService.get_with_beneficiary()

        assert redemption in results

    def test_get_for_email_domain(self):
        redemption = create_redemption(
            customer_email="customer@example.com",
        )
        create_redemption(customer_email="customer@another.com")

        results = PaymentLinkRedemptionService.get_for_email_domain(
            "example.com",
        )

        assert redemption in results

    def test_get_count(self):
        create_redemption()
        create_redemption()

        assert PaymentLinkRedemptionService.get_count() == 2

    def test_get_amount_total(self):
        create_redemption(amount=Decimal("100.00"))
        create_redemption(amount=Decimal("250.00"))

        assert PaymentLinkRedemptionService.get_amount_total() == Decimal(
            "350.00",
        )

    def test_get_quantity_total(self):
        create_redemption(quantity=2)
        create_redemption(quantity=3)

        assert PaymentLinkRedemptionService.get_quantity_total() == 5

    def test_get_status_counts(self):
        create_redemption(status=PaymentLinkRedemption.Status.PENDING)
        create_redemption(status=PaymentLinkRedemption.Status.PENDING)
        create_redemption(status=PaymentLinkRedemption.Status.REDEEMED)

        counts = PaymentLinkRedemptionService.get_status_counts()

        assert counts[PaymentLinkRedemption.Status.PENDING] == 2
        assert counts[PaymentLinkRedemption.Status.REDEEMED] == 1

    def test_get_status_counts_by_organization(self):
        redemption = create_redemption(
            status=PaymentLinkRedemption.Status.PENDING,
        )
        create_redemption(
            status=PaymentLinkRedemption.Status.REDEEMED,
            payment_link=redemption.payment_link,
            organization_id=redemption.organization_id,
            context_id=redemption.context_id,
        )
        create_redemption(status=PaymentLinkRedemption.Status.FAILED)

        counts = PaymentLinkRedemptionService.get_status_counts_by_organization(
            redemption.organization_id,
        )

        assert counts[PaymentLinkRedemption.Status.PENDING] == 1
        assert counts[PaymentLinkRedemption.Status.REDEEMED] == 1
        assert counts.get(PaymentLinkRedemption.Status.FAILED, 0) == 0

    def test_get_currency_totals(self):
        create_redemption(amount=Decimal("100.00"), currency="NGN")
        create_redemption(amount=Decimal("200.00"), currency="NGN")
        create_redemption(amount=Decimal("50.00"), currency="USD")

        totals = PaymentLinkRedemptionService.get_currency_totals()

        assert totals["NGN"] == Decimal("300.00")
        assert totals["USD"] == Decimal("50.00")

    def test_exists_returns_true_for_matching_record(self):
        redemption = create_redemption()

        assert PaymentLinkRedemptionService.exists(pk=redemption.pk) is True

    def test_exists_returns_false_for_missing_record(self):
        assert PaymentLinkRedemptionService.exists(
            reference="PLR-NONEXISTENT",
        ) is False

    def test_get_choices_returns_model_status_choices(self):
        assert PaymentLinkRedemptionService.get_choices() == list(
            PaymentLinkRedemption.Status.choices,
        )


class TestPaymentLinkRedemptionServiceCreate:
    def test_create_inherits_organization_and_context_from_payment_link(self):
        payment_link = PaymentLinkFactory.create()

        redemption = PaymentLinkRedemptionService.create(
            payment_link_id=payment_link.pk,
            amount=Decimal("750.00"),
            currency="NGN",
        )

        assert redemption.payment_link_id == payment_link.pk
        assert redemption.organization_id == payment_link.organization_id
        assert redemption.context_id == payment_link.context_id
        assert redemption.status == PaymentLinkRedemption.Status.PENDING
        assert redemption.reference.startswith("PLR-")

    def test_create_accepts_explicit_organization_and_context(self):
        payment_link = PaymentLinkFactory.create()

        redemption = PaymentLinkRedemptionService.create(
            payment_link_id=payment_link.pk,
            organization_id=payment_link.organization_id,
            context_id=payment_link.context_id,
            amount=Decimal("500.00"),
            currency="NGN",
            reference="PLR-CREATE-EXPLICIT",
        )

        assert redemption.organization_id == payment_link.organization_id
        assert redemption.context_id == payment_link.context_id

    def test_create_persists_supported_optional_fields(self):
        payment_link = PaymentLinkFactory.create()

        redemption = PaymentLinkRedemptionService.create(
            payment_link_id=payment_link.pk,
            amount=Decimal("500.00"),
            currency="NGN",
            external_reference="EXT-CREATE-001",
            beneficiary_reference="BEN-CREATE-001",
            beneficiary_name="Test Beneficiary",
            customer_email="customer@example.com",
            customer_phone="+2348000000000",
            quantity=2,
            description="Test redemption",
            metadata={"source": "service-test"},
        )

        assert redemption.external_reference == "EXT-CREATE-001"
        assert redemption.beneficiary_reference == "BEN-CREATE-001"
        assert redemption.beneficiary_name == "Test Beneficiary"
        assert redemption.customer_email == "customer@example.com"
        assert redemption.customer_phone == "+2348000000000"
        assert redemption.quantity == 2
        assert redemption.description == "Test redemption"
        assert redemption.metadata == {"source": "service-test"}

    def test_create_uses_supplied_reference_and_status(self):
        payment_link = PaymentLinkFactory.create()
        redeemed_at = timezone.now()

        redemption = PaymentLinkRedemptionService.create(
            payment_link_id=payment_link.pk,
            amount=Decimal("500.00"),
            currency="NGN",
            reference="PLR-CUSTOM-REFERENCE",
            status=PaymentLinkRedemption.Status.REDEEMED,
            redeemed_at=redeemed_at,
        )

        assert redemption.reference == "PLR-CUSTOM-REFERENCE"
        assert redemption.status == PaymentLinkRedemption.Status.REDEEMED
        assert redemption.redeemed_at == redeemed_at

    def test_create_returns_existing_redemption_for_reused_idempotency_key(self):
        payment_link = PaymentLinkFactory.create()

        first = PaymentLinkRedemptionService.create(
            payment_link_id=payment_link.pk,
            amount=Decimal("500.00"),
            currency="NGN",
            idempotency_key="create-idempotency-001",
        )
        second = PaymentLinkRedemptionService.create(
            payment_link_id=payment_link.pk,
            amount=Decimal("900.00"),
            currency="NGN",
            idempotency_key="create-idempotency-001",
        )

        assert second.pk == first.pk
        assert second.amount == Decimal("500.00")
        assert PaymentLinkRedemption.objects.count() == 1

    def test_create_rejects_missing_payment_link_id(self):
        with pytest.raises(ValidationError, match="payment_link_id"):
            PaymentLinkRedemptionService.create(
                payment_link_id=None,
                amount=Decimal("500.00"),
                currency="NGN",
            )

    def test_create_rejects_nonexistent_payment_link(self):
        with pytest.raises(ValidationError, match="payment_link_id"):
            PaymentLinkRedemptionService.create(
                payment_link_id="00000000-0000-0000-0000-000000000001",
                amount=Decimal("500.00"),
                currency="NGN",
            )

    def test_create_rejects_missing_organization(self):
        payment_link = PaymentLinkFactory.create()
        payment_link.organization_id = None
        payment_link.save(update_fields=["organization_id"])

        with pytest.raises(ValidationError, match="organization_id"):
            PaymentLinkRedemptionService.create(
                payment_link_id=payment_link.pk,
                amount=Decimal("500.00"),
                currency="NGN",
            )

    def test_create_rejects_unsupported_fields(self):
        payment_link = PaymentLinkFactory.create()

        with pytest.raises(ValidationError, match="unsupported_field"):
            PaymentLinkRedemptionService.create(
                payment_link_id=payment_link.pk,
                amount=Decimal("500.00"),
                currency="NGN",
                unsupported_field="not-allowed",
            )

    def test_create_rejects_invalid_amount(self):
        payment_link = PaymentLinkFactory.create()

        with pytest.raises(ValidationError):
            PaymentLinkRedemptionService.create(
                payment_link_id=payment_link.pk,
                amount=Decimal("0.00"),
                currency="NGN",
            )

    def test_create_rejects_invalid_currency(self):
        payment_link = PaymentLinkFactory.create()

        with pytest.raises(ValidationError):
            PaymentLinkRedemptionService.create(
                payment_link_id=payment_link.pk,
                amount=Decimal("500.00"),
                currency="ngn",
            )

    def test_create_rejects_invalid_metadata(self):
        payment_link = PaymentLinkFactory.create()

        with pytest.raises(ValidationError, match="metadata"):
            PaymentLinkRedemptionService.create(
                payment_link_id=payment_link.pk,
                amount=Decimal("500.00"),
                currency="NGN",
                metadata=["invalid"],
            )

    def test_create_rejects_organization_mismatch(self):
        payment_link = PaymentLinkFactory.create()

        with pytest.raises(ValidationError, match="organization_id"):
            PaymentLinkRedemptionService.create(
                payment_link_id=payment_link.pk,
                organization_id="00000000-0000-0000-0000-000000000001",
                amount=Decimal("500.00"),
                currency="NGN",
            )

    def test_create_rejects_context_mismatch(self):
        payment_link = PaymentLinkFactory.create()

        with pytest.raises(ValidationError, match="context_id"):
            PaymentLinkRedemptionService.create(
                payment_link_id=payment_link.pk,
                context_id="00000000-0000-0000-0000-000000000001",
                amount=Decimal("500.00"),
                currency="NGN",
            )


class TestPaymentLinkRedemptionServiceUpdate:
    def test_update_changes_allowed_fields(self):
        redemption = create_redemption()

        updated = PaymentLinkRedemptionService.update(
            redemption.pk,
            external_reference="EXT-UPDATED-001",
            redeemed_by="Updated Operator",
            description="Updated description",
            quantity=3,
            metadata={"updated": True},
        )

        assert updated.external_reference == "EXT-UPDATED-001"
        assert updated.redeemed_by == "Updated Operator"
        assert updated.description == "Updated description"
        assert updated.quantity == 3
        assert updated.metadata == {"updated": True}

    def test_update_can_change_payment_and_payment_id(self):
        redemption = create_redemption()
        payment = PaymentLinkPaymentFactory.create(
            payment_link=redemption.payment_link,
            organization_id=redemption.organization_id,
            context_id=redemption.context_id,
            currency=redemption.currency,
            amount=redemption.amount,
        )

        updated = PaymentLinkRedemptionService.update(
            redemption.pk,
            payment=payment,
        )

        assert updated.payment_id == payment.pk

    def test_update_rejects_unsupported_fields(self):
        redemption = create_redemption()

        with pytest.raises(ValidationError, match="status"):
            PaymentLinkRedemptionService.update(
                redemption.pk,
                status=PaymentLinkRedemption.Status.REDEEMED,
            )

    def test_update_rejects_lifecycle_timestamp_changes(self):
        redemption = create_redemption()

        with pytest.raises(ValidationError, match="redeemed_at"):
            PaymentLinkRedemptionService.update(
                redemption.pk,
                redeemed_at=timezone.now(),
            )

    def test_update_rejects_non_pending_redemption(self):
        redemption = create_redemption(
            status=PaymentLinkRedemption.Status.REDEEMED,
        )

        with pytest.raises(ValidationError, match="status"):
            PaymentLinkRedemptionService.update(
                redemption.pk,
                description="Not allowed",
            )

    def test_update_validates_changed_fields(self):
        redemption = create_redemption()

        with pytest.raises(ValidationError):
            PaymentLinkRedemptionService.update(
                redemption.pk,
                currency="ngn",
            )

    def test_update_rejects_amount_above_associated_payment(self):
        payment = PaymentLinkPaymentFactory.create(
            amount=Decimal("500.00"),
            net_amount=Decimal("500.00"),
        )
        redemption = create_redemption(
            payment=payment,
            payment_link=payment.payment_link,
            organization_id=payment.organization_id,
            context_id=payment.context_id,
            amount=Decimal("300.00"),
            currency=payment.currency,
        )

        with pytest.raises(ValidationError, match="amount"):
            PaymentLinkRedemptionService.update(
                redemption.pk,
                amount=Decimal("600.00"),
            )

    def test_update_rejects_missing_redemption(self):
        with pytest.raises(PaymentLinkRedemption.DoesNotExist):
            PaymentLinkRedemptionService.update(
                "00000000-0000-0000-0000-000000000001",
                description="Missing",
            )


class TestPaymentLinkRedemptionServiceRedeem:
    def test_redeem_changes_pending_redemption_to_redeemed(self):
        redemption = create_redemption()

        updated = PaymentLinkRedemptionService.redeem(redemption.pk)

        assert updated.status == PaymentLinkRedemption.Status.REDEEMED
        assert updated.redeemed_at is not None
        assert updated.is_redeemed

    def test_redeem_accepts_explicit_timestamp_and_operator(self):
        redemption = create_redemption()
        redeemed_at = timezone.now()

        updated = PaymentLinkRedemptionService.redeem(
            redemption.pk,
            redeemed_by="Operator 001",
            external_reference="EXT-REDEEM-001",
            redeemed_at=redeemed_at,
        )

        assert updated.redeemed_at == redeemed_at
        assert updated.redeemed_by == "Operator 001"
        assert updated.external_reference == "EXT-REDEEM-001"

    def test_redeem_merges_metadata(self):
        redemption = create_redemption(
            metadata={"existing": "value", "shared": "old"},
        )

        updated = PaymentLinkRedemptionService.redeem(
            redemption.pk,
            metadata={"new": "value", "shared": "new"},
        )

        assert updated.metadata == {
            "existing": "value",
            "new": "value",
            "shared": "new",
        }

    def test_redeem_can_associate_matching_payment(self):
        redemption = create_redemption()
        payment = PaymentLinkPaymentFactory.create(
            payment_link=redemption.payment_link,
            organization_id=redemption.organization_id,
            context_id=redemption.context_id,
            currency=redemption.currency,
            amount=redemption.amount,
        )

        updated = PaymentLinkRedemptionService.redeem(
            redemption.pk,
            payment=payment,
        )

        assert updated.payment_id == payment.pk
        assert updated.status == PaymentLinkRedemption.Status.REDEEMED

    def test_redeem_can_associate_payment_by_id(self):
        redemption = create_redemption()
        payment = PaymentLinkPaymentFactory.create(
            payment_link=redemption.payment_link,
            organization_id=redemption.organization_id,
            context_id=redemption.context_id,
            currency=redemption.currency,
            amount=redemption.amount,
        )

        updated = PaymentLinkRedemptionService.redeem(
            redemption.pk,
            payment_id=payment.pk,
        )

        assert updated.payment_id == payment.pk

    def test_redeem_rejects_payment_and_payment_id_together(self):
        redemption = create_redemption()
        payment = PaymentLinkPaymentFactory.create(
            payment_link=redemption.payment_link,
            organization_id=redemption.organization_id,
            context_id=redemption.context_id,
            currency=redemption.currency,
            amount=redemption.amount,
        )

        with pytest.raises(ValidationError, match="payment"):
            PaymentLinkRedemptionService.redeem(
                redemption.pk,
                payment=payment,
                payment_id=payment.pk,
            )

    def test_redeem_rejects_payment_from_another_payment_link(self):
        redemption = create_redemption()
        payment = PaymentLinkPaymentFactory.create()

        with pytest.raises(ValidationError, match="payment"):
            PaymentLinkRedemptionService.redeem(
                redemption.pk,
                payment=payment,
            )

    def test_redeem_rejects_payment_with_insufficient_amount(self):
        redemption = create_redemption(amount=Decimal("1000.00"))
        payment = PaymentLinkPaymentFactory.create(
            payment_link=redemption.payment_link,
            organization_id=redemption.organization_id,
            context_id=redemption.context_id,
            currency=redemption.currency,
            amount=Decimal("500.00"),
            net_amount=Decimal("500.00"),
        )

        with pytest.raises(ValidationError, match="amount"):
            PaymentLinkRedemptionService.redeem(
                redemption.pk,
                payment=payment,
            )

    def test_redeem_rejects_invalid_metadata(self):
        redemption = create_redemption()

        with pytest.raises(ValidationError, match="metadata"):
            PaymentLinkRedemptionService.redeem(
                redemption.pk,
                metadata=["invalid"],
            )

    def test_redeem_rejects_non_pending_redemption(self):
        redemption = create_redemption(
            status=PaymentLinkRedemption.Status.FAILED,
        )

        with pytest.raises(ValidationError, match="status"):
            PaymentLinkRedemptionService.redeem(redemption.pk)

    def test_redeem_rejects_missing_redemption(self):
        with pytest.raises(PaymentLinkRedemption.DoesNotExist):
            PaymentLinkRedemptionService.redeem(
                "00000000-0000-0000-0000-000000000001",
            )


class TestPaymentLinkRedemptionServiceFail:
    def test_fail_changes_pending_redemption_to_failed(self):
        redemption = create_redemption()

        updated = PaymentLinkRedemptionService.fail(
            redemption.pk,
            failure_code="PAYMENT_FAILED",
            failure_message="Payment could not be completed.",
        )

        assert updated.status == PaymentLinkRedemption.Status.FAILED
        assert updated.failure_code == "PAYMENT_FAILED"
        assert updated.failure_message == "Payment could not be completed."
        assert updated.failed_at is not None
        assert updated.is_failed

    def test_fail_accepts_explicit_timestamp(self):
        redemption = create_redemption()
        failed_at = timezone.now()

        updated = PaymentLinkRedemptionService.fail(
            redemption.pk,
            failure_code="PROVIDER_ERROR",
            failed_at=failed_at,
        )

        assert updated.failed_at == failed_at

    @pytest.mark.parametrize("failure_code", ["", " ", None])
    def test_fail_rejects_blank_failure_code(self, failure_code):
        redemption = create_redemption()

        with pytest.raises(ValidationError, match="failure_code"):
            PaymentLinkRedemptionService.fail(
                redemption.pk,
                failure_code=failure_code,
            )

    def test_fail_rejects_non_pending_redemption(self):
        redemption = create_redemption(
            status=PaymentLinkRedemption.Status.REDEEMED,
        )

        with pytest.raises(ValidationError, match="status"):
            PaymentLinkRedemptionService.fail(
                redemption.pk,
                failure_code="PAYMENT_FAILED",
            )


class TestPaymentLinkRedemptionServiceReverse:
    def test_reverse_changes_redeemed_redemption_to_reversed(self):
        redemption = create_redemption(
            status=PaymentLinkRedemption.Status.REDEEMED,
        )

        updated = PaymentLinkRedemptionService.reverse(redemption.pk)

        assert updated.status == PaymentLinkRedemption.Status.REVERSED
        assert updated.reversed_at is not None
        assert updated.is_reversed
        assert updated.is_terminal

    def test_reverse_accepts_explicit_timestamp(self):
        redemption = create_redemption(
            status=PaymentLinkRedemption.Status.REDEEMED,
        )
        reversed_at = timezone.now()

        updated = PaymentLinkRedemptionService.reverse(
            redemption.pk,
            reversed_at=reversed_at,
        )

        assert updated.reversed_at == reversed_at

    def test_reverse_merges_metadata(self):
        redemption = create_redemption(
            status=PaymentLinkRedemption.Status.REDEEMED,
            metadata={"original": True},
        )

        updated = PaymentLinkRedemptionService.reverse(
            redemption.pk,
            metadata={"reversal_reason": "requested"},
        )

        assert updated.metadata == {
            "original": True,
            "reversal_reason": "requested",
        }

    def test_reverse_rejects_invalid_metadata(self):
        redemption = create_redemption(
            status=PaymentLinkRedemption.Status.REDEEMED,
        )

        with pytest.raises(ValidationError, match="metadata"):
            PaymentLinkRedemptionService.reverse(
                redemption.pk,
                metadata=["invalid"],
            )

    def test_reverse_rejects_pending_redemption(self):
        redemption = create_redemption()

        with pytest.raises(ValidationError, match="status"):
            PaymentLinkRedemptionService.reverse(redemption.pk)

    def test_reverse_rejects_already_reversed_redemption(self):
        redemption = create_redemption(
            status=PaymentLinkRedemption.Status.REVERSED,
        )

        with pytest.raises(ValidationError, match="status"):
            PaymentLinkRedemptionService.reverse(redemption.pk)


class TestPaymentLinkRedemptionServiceCancel:
    def test_cancel_changes_pending_redemption_to_cancelled(self):
        redemption = create_redemption()

        updated = PaymentLinkRedemptionService.cancel(redemption.pk)

        assert updated.status == PaymentLinkRedemption.Status.CANCELLED
        assert updated.cancelled_at is not None
        assert updated.is_cancelled
        assert updated.is_terminal

    def test_cancel_accepts_explicit_timestamp(self):
        redemption = create_redemption()
        cancelled_at = timezone.now()

        updated = PaymentLinkRedemptionService.cancel(
            redemption.pk,
            cancelled_at=cancelled_at,
        )

        assert updated.cancelled_at == cancelled_at

    def test_cancel_rejects_redeemed_redemption(self):
        redemption = create_redemption(
            status=PaymentLinkRedemption.Status.REDEEMED,
        )

        with pytest.raises(ValidationError, match="status"):
            PaymentLinkRedemptionService.cancel(redemption.pk)

    def test_cancel_rejects_failed_redemption(self):
        redemption = create_redemption(
            status=PaymentLinkRedemption.Status.FAILED,
        )

        with pytest.raises(ValidationError, match="status"):
            PaymentLinkRedemptionService.cancel(redemption.pk)


class TestPaymentLinkRedemptionServiceDelete:
    def test_delete_removes_pending_redemption(self):
        redemption = create_redemption()
        redemption_id = redemption.pk

        result = PaymentLinkRedemptionService.delete(redemption_id)

        assert result is None
        assert not PaymentLinkRedemption.objects.filter(
            pk=redemption_id,
        ).exists()

    @pytest.mark.parametrize(
        "status",
        [
            PaymentLinkRedemption.Status.REDEEMED,
            PaymentLinkRedemption.Status.FAILED,
            PaymentLinkRedemption.Status.REVERSED,
            PaymentLinkRedemption.Status.CANCELLED,
        ],
    )
    def test_delete_rejects_terminal_redemption(self, status):
        redemption = create_redemption(status=status)

        with pytest.raises(ValidationError, match="status"):
            PaymentLinkRedemptionService.delete(redemption.pk)

        assert PaymentLinkRedemption.objects.filter(
            pk=redemption.pk,
        ).exists()

    def test_delete_rejects_missing_redemption(self):
        with pytest.raises(PaymentLinkRedemption.DoesNotExist):
            PaymentLinkRedemptionService.delete(
                "00000000-0000-0000-0000-000000000001",
            )


class TestPaymentLinkRedemptionServiceValidationHelpers:
    def test_validate_fields_accepts_supported_fields(self):
        PaymentLinkRedemptionService._validate_fields(
            {
                "amount": Decimal("100.00"),
                "currency": "NGN",
            },
            PaymentLinkRedemptionService.CREATE_FIELDS,
        )

    def test_validate_fields_rejects_unsupported_fields(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkRedemptionService._validate_fields(
                {"unsupported": "value"},
                PaymentLinkRedemptionService.CREATE_FIELDS,
            )

        assert "unsupported" in exc_info.value.message_dict

    def test_ensure_status_accepts_allowed_status(self):
        redemption = create_redemption()

        PaymentLinkRedemptionService._ensure_status(
            redemption,
            allowed_statuses={PaymentLinkRedemption.Status.PENDING},
            operation="update",
        )

    def test_ensure_status_rejects_disallowed_status(self):
        redemption = create_redemption(
            status=PaymentLinkRedemption.Status.REDEEMED,
        )

        with pytest.raises(ValidationError, match="status"):
            PaymentLinkRedemptionService._ensure_status(
                redemption,
                allowed_statuses={PaymentLinkRedemption.Status.PENDING},
                operation="update",
            )

    def test_apply_updates_handles_payment_id(self):
        redemption = create_redemption()
        payment = PaymentLinkPaymentFactory.create(
            payment_link=redemption.payment_link,
            organization_id=redemption.organization_id,
            context_id=redemption.context_id,
            currency=redemption.currency,
            amount=redemption.amount,
        )

        PaymentLinkRedemptionService._apply_updates(
            redemption,
            {"payment_id": payment.pk},
        )

        assert redemption.payment_id == payment.pk

    def test_apply_updates_handles_regular_fields(self):
        redemption = create_redemption()

        PaymentLinkRedemptionService._apply_updates(
            redemption,
            {"description": "Updated through helper"},
        )

        assert redemption.description == "Updated through helper"

    def test_validate_metadata_accepts_dictionary(self):
        PaymentLinkRedemptionService._validate_metadata(
            {"source": "test"},
        )

    @pytest.mark.parametrize(
        "metadata",
        [None, [], "invalid", 123],
    )
    def test_validate_metadata_rejects_non_dictionary(self, metadata):
        with pytest.raises(ValidationError, match="metadata"):
            PaymentLinkRedemptionService._validate_metadata(metadata)

    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            ("100.25", Decimal("100.25")),
            (100, Decimal("100")),
            (Decimal("25.50"), Decimal("25.50")),
        ],
    )
    def test_to_decimal_converts_valid_values(self, value, expected):
        assert PaymentLinkRedemptionService._to_decimal(value) == expected

    @pytest.mark.parametrize(
        "value",
        ["invalid", None, float("inf"), float("nan")],
    )
    def test_to_decimal_rejects_invalid_or_non_finite_values(self, value):
        with pytest.raises(ValidationError, match="amount"):
            PaymentLinkRedemptionService._to_decimal(value)

    def test_create_delegates_idempotency_lookup(self):
        payment_link = PaymentLinkFactory.create()
        existing = create_redemption(
            payment_link=payment_link,
            organization_id=payment_link.organization_id,
            context_id=payment_link.context_id,
            idempotency_key="delegation-key",
        )

        with patch(
            "core.finance.payment_links.services.usage."
            "payment_link_redemption_service."
            "get_payment_link_redemption_by_idempotency_key",
            return_value=existing,
        ) as lookup:
            result = PaymentLinkRedemptionService.create(
                payment_link_id=payment_link.pk,
                amount=Decimal("500.00"),
                currency="NGN",
                idempotency_key="delegation-key",
            )

        assert result.pk == existing.pk
        lookup.assert_called_once_with(
            "delegation-key",
            organization_id=payment_link.organization_id,
        )