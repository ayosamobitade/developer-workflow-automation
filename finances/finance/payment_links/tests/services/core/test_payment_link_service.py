from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_links.models.core.payment_link import PaymentLink
from core.finance.payment_links.services.core import payment_link_service as service


pytestmark = pytest.mark.django_db


def make_payment_link(**overrides) -> PaymentLink:
    defaults = {
        "organization_id": uuid4(),
        "name": "Tuition Payment",
        "title": "Pay tuition",
        "description": "Tuition payment link",
        "slug": f"tuition-{uuid4().hex[:10]}",
        "amount_type": PaymentLink.AmountType.FIXED,
        "amount": Decimal("1000.0000"),
        "currency": "NGN",
        "status": PaymentLink.Status.DRAFT,
        "is_active": False,
        "is_public": True,
        "metadata": {},
    }
    defaults.update(overrides)
    return PaymentLink.objects.create(**defaults)


def make_active_payment_link(**overrides) -> PaymentLink:
    defaults = {
        "status": PaymentLink.Status.ACTIVE,
        "is_active": True,
        "amount": Decimal("1000.0000"),
    }
    defaults.update(overrides)
    return make_payment_link(**defaults)


class TestCreatePaymentLink:
    def test_creates_draft_payment_link_with_generated_token(self):
        organization_id = uuid4()
        creator_id = uuid4()
        context_id = uuid4()

        payment_link = service.create_payment_link(
            organization_id=organization_id,
            context_id=context_id,
            created_by_id=creator_id,
            name="Exam fee",
            title="Pay examination fee",
            amount=Decimal("2500.0000"),
        )

        assert payment_link.pk is not None
        assert payment_link.organization_id == organization_id
        assert payment_link.context_id == context_id
        assert payment_link.created_by_id == creator_id
        assert payment_link.status == PaymentLink.Status.DRAFT
        assert payment_link.is_active is False
        assert payment_link.currency == "NGN"
        assert payment_link.public_token
        assert payment_link.amount == Decimal("2500.0000")

    def test_normalizes_currency_to_uppercase(self):
        payment_link = service.create_payment_link(
            organization_id=uuid4(),
            name="Course fee",
            title="Pay course fee",
            amount=Decimal("500.0000"),
            currency="usd",
        )

        assert payment_link.currency == "USD"

    def test_creates_customer_defined_payment_link(self):
        payment_link = service.create_payment_link(
            organization_id=uuid4(),
            name="Donation",
            title="Make a donation",
            amount_type=PaymentLink.AmountType.CUSTOMER_DEFINED,
            amount=None,
            minimum_amount=Decimal("100.0000"),
            maximum_amount=Decimal("50000.0000"),
        )

        assert payment_link.amount_type == PaymentLink.AmountType.CUSTOMER_DEFINED
        assert payment_link.amount is None

    def test_creates_range_payment_link(self):
        payment_link = service.create_payment_link(
            organization_id=uuid4(),
            name="Flexible contribution",
            title="Choose your contribution",
            amount_type=PaymentLink.AmountType.RANGE,
            amount=None,
            minimum_amount=Decimal("500.0000"),
            maximum_amount=Decimal("5000.0000"),
        )

        assert payment_link.amount_type == PaymentLink.AmountType.RANGE
        assert payment_link.minimum_amount == Decimal("500.0000")
        assert payment_link.maximum_amount == Decimal("5000.0000")

    def test_accepts_optional_configuration(self):
        starts_at = timezone.now() + timedelta(days=1)
        expires_at = starts_at + timedelta(days=30)
        metadata = {"invoice": "INV-001", "source": "portal"}

        payment_link = service.create_payment_link(
            organization_id=uuid4(),
            name="Annual subscription",
            title="Annual subscription payment",
            amount=Decimal("12000.0000"),
            link_type=PaymentLink.LinkType.RECURRING,
            purpose=PaymentLink.Purpose.SUBSCRIPTION,
            starts_at=starts_at,
            expires_at=expires_at,
            currency="usd",
            is_public=False,
            requires_authentication=True,
            allow_partial_payment=True,
            allow_overpayment=True,
            max_uses=10,
            max_uses_per_customer=2,
            metadata=metadata,
            internal_notes="Internal billing note",
        )

        assert payment_link.link_type == PaymentLink.LinkType.RECURRING
        assert payment_link.purpose == PaymentLink.Purpose.SUBSCRIPTION
        assert payment_link.starts_at == starts_at
        assert payment_link.expires_at == expires_at
        assert payment_link.is_public is False
        assert payment_link.requires_authentication is True
        assert payment_link.allow_partial_payment is True
        assert payment_link.allow_overpayment is True
        assert payment_link.max_uses == 10
        assert payment_link.max_uses_per_customer == 2
        assert payment_link.metadata == metadata
        assert payment_link.internal_notes == "Internal billing note"

    def test_rejects_missing_organization(self):
        with pytest.raises(ValidationError):
            service.create_payment_link(
                organization_id="",
                name="Tuition",
                title="Pay tuition",
                amount=Decimal("1000.0000"),
            )

    def test_rejects_missing_fixed_amount(self):
        with pytest.raises(ValidationError):
            service.create_payment_link(
                organization_id=uuid4(),
                name="Tuition",
                title="Pay tuition",
                amount=None,
            )

    def test_rejects_invalid_amount_range(self):
        with pytest.raises(ValidationError):
            service.create_payment_link(
                organization_id=uuid4(),
                name="Flexible payment",
                title="Flexible payment",
                amount_type=PaymentLink.AmountType.RANGE,
                amount=None,
                minimum_amount=Decimal("5000.0000"),
                maximum_amount=Decimal("1000.0000"),
            )

    def test_rejects_expiration_before_start(self):
        starts_at = timezone.now() + timedelta(days=2)
        expires_at = starts_at - timedelta(days=1)

        with pytest.raises(ValidationError):
            service.create_payment_link(
                organization_id=uuid4(),
                name="Scheduled payment",
                title="Scheduled payment",
                amount=Decimal("1000.0000"),
                starts_at=starts_at,
                expires_at=expires_at,
            )


class TestUpdatePaymentLink:
    def test_updates_supported_fields(self):
        payment_link = make_payment_link()
        updated = service.update_payment_link(
            payment_link.pk,
            organization_id=payment_link.organization_id,
            updates={
                "name": "Updated tuition",
                "title": "Updated tuition payment",
                "description": "Updated description",
                "currency": "usd",
                "is_public": False,
                "metadata": {"updated": True},
            },
        )

        assert updated.name == "Updated tuition"
        assert updated.title == "Updated tuition payment"
        assert updated.description == "Updated description"
        assert updated.currency == "USD"
        assert updated.is_public is False
        assert updated.metadata == {"updated": True}

    def test_rejects_empty_updates(self):
        payment_link = make_payment_link()

        with pytest.raises(ValidationError):
            service.update_payment_link(
                payment_link.pk,
                organization_id=payment_link.organization_id,
                updates={},
            )

    def test_rejects_unsupported_fields(self):
        payment_link = make_payment_link()

        with pytest.raises(ValidationError):
            service.update_payment_link(
                payment_link.pk,
                organization_id=payment_link.organization_id,
                updates={"status": PaymentLink.Status.ACTIVE},
            )

    def test_rejects_update_for_another_organization(self):
        payment_link = make_payment_link()

        with pytest.raises(ValidationError):
            service.update_payment_link(
                payment_link.pk,
                organization_id=uuid4(),
                updates={"name": "Unauthorized update"},
            )

    def test_rejects_context_mismatch(self):
        payment_link = make_payment_link(context_id=uuid4())

        with pytest.raises(ValidationError):
            service.update_payment_link(
                payment_link.pk,
                organization_id=payment_link.organization_id,
                context_id=uuid4(),
                updates={"name": "Wrong context"},
            )

    @pytest.mark.parametrize(
        "status",
        [
            PaymentLink.Status.COMPLETED,
            PaymentLink.Status.CANCELLED,
            PaymentLink.Status.ARCHIVED,
        ],
    )
    def test_rejects_updates_to_terminal_links(self, status):
        payment_link = make_payment_link(status=status)

        with pytest.raises(ValidationError):
            service.update_payment_link(
                payment_link.pk,
                organization_id=payment_link.organization_id,
                updates={"name": "Cannot update"},
            )

    def test_rejects_invalid_updated_amount_configuration(self):
        payment_link = make_payment_link()

        with pytest.raises(ValidationError):
            service.update_payment_link(
                payment_link.pk,
                organization_id=payment_link.organization_id,
                updates={"amount": None},
            )

        payment_link.refresh_from_db()
        assert payment_link.amount == Decimal("1000.0000")


class TestPaymentLinkActivation:
    def test_activates_draft_link(self):
        payment_link = make_payment_link()
        activated_at = timezone.now()

        result = service.activate_payment_link(
            payment_link.pk,
            organization_id=payment_link.organization_id,
            at=activated_at,
        )

        assert result.status == PaymentLink.Status.ACTIVE
        assert result.is_active is True
        assert result.activated_at == activated_at

    def test_activates_paused_link(self):
        payment_link = make_payment_link(status=PaymentLink.Status.PAUSED)
        result = service.activate_payment_link(
            payment_link.pk,
            organization_id=payment_link.organization_id,
        )

        assert result.status == PaymentLink.Status.ACTIVE
        assert result.is_active is True

    def test_preserves_existing_activation_timestamp(self):
        original_activation = timezone.now() - timedelta(days=2)
        payment_link = make_payment_link(
            status=PaymentLink.Status.PAUSED,
            activated_at=original_activation,
        )

        result = service.activate_payment_link(
            payment_link.pk,
            organization_id=payment_link.organization_id,
        )

        assert result.activated_at == original_activation

    def test_allows_activation_before_scheduled_start(self):
        starts_at = timezone.now() + timedelta(days=2)
        payment_link = make_payment_link(starts_at=starts_at)

        result = service.activate_payment_link(
            payment_link.pk,
            organization_id=payment_link.organization_id,
        )

        assert result.status == PaymentLink.Status.ACTIVE
        assert result.is_active is True

    def test_rejects_activation_for_missing_link(self):
        with pytest.raises(ValidationError):
            service.activate_payment_link(
                uuid4(),
                organization_id=uuid4(),
            )

    def test_rejects_activation_for_wrong_organization(self):
        payment_link = make_payment_link()

        with pytest.raises(ValidationError):
            service.activate_payment_link(
                payment_link.pk,
                organization_id=uuid4(),
            )

    def test_rejects_activation_for_wrong_context(self):
        payment_link = make_payment_link(context_id=uuid4())

        with pytest.raises(ValidationError):
            service.activate_payment_link(
                payment_link.pk,
                organization_id=payment_link.organization_id,
                context_id=uuid4(),
            )

    def test_rejects_activation_for_completed_link(self):
        payment_link = make_payment_link(
            status=PaymentLink.Status.COMPLETED
        )

        with pytest.raises(ValidationError):
            service.activate_payment_link(
                payment_link.pk,
                organization_id=payment_link.organization_id,
            )

    def test_rejects_activation_when_usage_limit_is_reached(self):
        payment_link = make_payment_link(
            max_uses=2,
            usage_count=2,
        )

        with pytest.raises(ValidationError):
            service.activate_payment_link(
                payment_link.pk,
                organization_id=payment_link.organization_id,
            )

    def test_rejects_activation_of_expired_link(self):
        payment_link = make_payment_link(
            expires_at=timezone.now() - timedelta(minutes=1),
        )

        with pytest.raises(ValidationError):
            service.activate_payment_link(
                payment_link.pk,
                organization_id=payment_link.organization_id,
            )

        payment_link.refresh_from_db()
        assert payment_link.status == PaymentLink.Status.DRAFT
        assert payment_link.is_active is False


class TestPaymentLinkLifecycle:
    def test_pauses_active_link(self):
        payment_link = make_active_payment_link()

        result = service.pause_payment_link(
            payment_link.pk,
            organization_id=payment_link.organization_id,
        )

        assert result.status == PaymentLink.Status.PAUSED
        assert result.is_active is False

    def test_rejects_pausing_non_active_link(self):
        payment_link = make_payment_link()

        with pytest.raises(ValidationError):
            service.pause_payment_link(
                payment_link.pk,
                organization_id=payment_link.organization_id,
            )

    def test_cancels_draft_link_and_records_timestamp(self):
        payment_link = make_payment_link()
        cancelled_at = timezone.now()

        result = service.cancel_payment_link(
            payment_link.pk,
            organization_id=payment_link.organization_id,
            at=cancelled_at,
        )

        assert result.status == PaymentLink.Status.CANCELLED
        assert result.is_active is False
        assert result.cancelled_at == cancelled_at

    def test_cancels_active_link(self):
        payment_link = make_active_payment_link()

        result = service.cancel_payment_link(
            payment_link.pk,
            organization_id=payment_link.organization_id,
        )

        assert result.status == PaymentLink.Status.CANCELLED
        assert result.is_active is False

    def test_rejects_cancelling_cancelled_link(self):
        payment_link = make_payment_link(
            status=PaymentLink.Status.CANCELLED
        )

        with pytest.raises(ValidationError):
            service.cancel_payment_link(
                payment_link.pk,
                organization_id=payment_link.organization_id,
            )

    def test_archives_draft_link(self):
        payment_link = make_payment_link()

        result = service.archive_payment_link(
            payment_link.pk,
            organization_id=payment_link.organization_id,
        )

        assert result.status == PaymentLink.Status.ARCHIVED
        assert result.is_active is False

    def test_archives_completed_link(self):
        payment_link = make_payment_link(
            status=PaymentLink.Status.COMPLETED
        )

        result = service.archive_payment_link(
            payment_link.pk,
            organization_id=payment_link.organization_id,
        )

        assert result.status == PaymentLink.Status.ARCHIVED
        assert result.is_active is False

    def test_rejects_archiving_already_archived_link(self):
        payment_link = make_payment_link(
            status=PaymentLink.Status.ARCHIVED
        )

        with pytest.raises(ValidationError):
            service.archive_payment_link(
                payment_link.pk,
                organization_id=payment_link.organization_id,
            )

    def test_completes_active_link_and_records_timestamp(self):
        payment_link = make_active_payment_link()
        completed_at = timezone.now()

        result = service.complete_payment_link(
            payment_link.pk,
            organization_id=payment_link.organization_id,
            at=completed_at,
        )

        assert result.status == PaymentLink.Status.COMPLETED
        assert result.is_active is False
        assert result.completed_at == completed_at

    def test_rejects_completing_draft_link(self):
        payment_link = make_payment_link()

        with pytest.raises(ValidationError):
            service.complete_payment_link(
                payment_link.pk,
                organization_id=payment_link.organization_id,
            )

    def test_expires_link_after_expiration_time(self):
        payment_link = make_active_payment_link(
            expires_at=timezone.now() - timedelta(minutes=1),
        )
        expiration_time = timezone.now()

        result = service.expire_payment_link(
            payment_link.pk,
            organization_id=payment_link.organization_id,
            at=expiration_time,
        )

        assert result.status == PaymentLink.Status.EXPIRED
        assert result.is_active is False

    def test_rejects_expiring_link_before_expiration_time(self):
        payment_link = make_active_payment_link(
            expires_at=timezone.now() + timedelta(days=1),
        )

        with pytest.raises(ValidationError):
            service.expire_payment_link(
                payment_link.pk,
                organization_id=payment_link.organization_id,
            )

    def test_rejects_expiring_terminal_link(self):
        payment_link = make_payment_link(
            status=PaymentLink.Status.CANCELLED
        )

        with pytest.raises(ValidationError):
            service.expire_payment_link(
                payment_link.pk,
                organization_id=payment_link.organization_id,
            )

    def test_rejects_lifecycle_transition_for_missing_link(self):
        with pytest.raises(ValidationError):
            service.pause_payment_link(
                uuid4(),
                organization_id=uuid4(),
            )


class TestPaymentLinkRedemption:
    def test_records_successful_redemption(self):
        payment_link = make_active_payment_link(max_uses=5)

        result = service.record_payment_link_redemption(
            payment_link.pk,
            organization_id=payment_link.organization_id,
            payment_amount=Decimal("1000.0000"),
        )

        assert result.usage_count == 1
        assert result.status == PaymentLink.Status.ACTIVE
        assert result.is_active is True

    def test_completes_link_when_redemption_reaches_usage_limit(self):
        payment_link = make_active_payment_link(
            max_uses=2,
            usage_count=1,
        )
        completed_at = timezone.now()

        result = service.record_payment_link_redemption(
            payment_link.pk,
            organization_id=payment_link.organization_id,
            payment_amount=Decimal("1000.0000"),
            at=completed_at,
        )

        assert result.usage_count == 2
        assert result.status == PaymentLink.Status.COMPLETED
        assert result.is_active is False
        assert result.completed_at == completed_at

    def test_rejects_non_decimal_payment_amount(self):
        payment_link = make_active_payment_link()

        with pytest.raises(ValidationError):
            service.record_payment_link_redemption(
                payment_link.pk,
                organization_id=payment_link.organization_id,
                payment_amount=1000,
            )

    def test_rejects_redemption_for_missing_link(self):
        with pytest.raises(ValidationError):
            service.record_payment_link_redemption(
                uuid4(),
                organization_id=uuid4(),
                payment_amount=Decimal("1000.0000"),
            )

    def test_rejects_redemption_for_wrong_organization(self):
        payment_link = make_active_payment_link()

        with pytest.raises(ValidationError):
            service.record_payment_link_redemption(
                payment_link.pk,
                organization_id=uuid4(),
                payment_amount=Decimal("1000.0000"),
            )

    def test_rejects_redemption_for_wrong_context(self):
        payment_link = make_active_payment_link(context_id=uuid4())

        with pytest.raises(ValidationError):
            service.record_payment_link_redemption(
                payment_link.pk,
                organization_id=payment_link.organization_id,
                context_id=uuid4(),
                payment_amount=Decimal("1000.0000"),
            )

    def test_rejects_redemption_for_inactive_link(self):
        payment_link = make_payment_link()

        with pytest.raises(ValidationError):
            service.record_payment_link_redemption(
                payment_link.pk,
                organization_id=payment_link.organization_id,
                payment_amount=Decimal("1000.0000"),
            )

    def test_rejects_redemption_when_usage_limit_is_reached(self):
        payment_link = make_active_payment_link(
            max_uses=2,
            usage_count=2,
            status=PaymentLink.Status.PAUSED,
            is_active=False,
        )

        with pytest.raises(ValidationError):
            service.record_payment_link_redemption(
                payment_link.pk,
                organization_id=payment_link.organization_id,
                payment_amount=Decimal("1000.0000"),
            )

    def test_rejects_redemption_with_incorrect_fixed_amount(self):
        payment_link = make_active_payment_link()

        with pytest.raises(ValidationError):
            service.record_payment_link_redemption(
                payment_link.pk,
                organization_id=payment_link.organization_id,
                payment_amount=Decimal("900.0000"),
            )

        payment_link.refresh_from_db()
        assert payment_link.usage_count == 0

    def test_rejects_redemption_after_expiration(self):
        payment_link = make_active_payment_link(
            expires_at=timezone.now() - timedelta(minutes=1),
        )

        with pytest.raises(ValidationError):
            service.record_payment_link_redemption(
                payment_link.pk,
                organization_id=payment_link.organization_id,
                payment_amount=Decimal("1000.0000"),
            )

        payment_link.refresh_from_db()
        assert payment_link.usage_count == 0

    def test_rejects_redemption_before_scheduled_start(self):
        payment_link = make_active_payment_link(
            starts_at=timezone.now() + timedelta(days=1),
        )

        with pytest.raises(ValidationError):
            service.record_payment_link_redemption(
                payment_link.pk,
                organization_id=payment_link.organization_id,
                payment_amount=Decimal("1000.0000"),
            )

        payment_link.refresh_from_db()
        assert payment_link.usage_count == 0


class TestValidatePaymentLinkPayment:
    def test_accepts_valid_fixed_payment(self):
        payment_link = make_active_payment_link()

        result = service.validate_payment_link_payment(
            payment_link,
            payment_amount=Decimal("1000.0000"),
        )

        assert result is None

    def test_rejects_payment_for_inactive_link(self):
        payment_link = make_payment_link()

        with pytest.raises(ValidationError):
            service.validate_payment_link_payment(
                payment_link,
                payment_amount=Decimal("1000.0000"),
            )

    def test_rejects_payment_before_start_time(self):
        payment_link = make_active_payment_link(
            starts_at=timezone.now() + timedelta(days=1),
        )

        with pytest.raises(ValidationError):
            service.validate_payment_link_payment(
                payment_link,
                payment_amount=Decimal("1000.0000"),
            )

    def test_rejects_payment_at_or_after_expiration(self):
        payment_link = make_active_payment_link(
            expires_at=timezone.now() - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError):
            service.validate_payment_link_payment(
                payment_link,
                payment_amount=Decimal("1000.0000"),
            )

    def test_rejects_partial_payment_when_not_allowed(self):
        payment_link = make_active_payment_link(
            allow_partial_payment=False,
        )

        with pytest.raises(ValidationError):
            service.validate_payment_link_payment(
                payment_link,
                payment_amount=Decimal("500.0000"),
            )

    def test_rejects_overpayment_when_not_allowed(self):
        payment_link = make_active_payment_link(
            allow_overpayment=False,
        )

        with pytest.raises(ValidationError):
            service.validate_payment_link_payment(
                payment_link,
                payment_amount=Decimal("1500.0000"),
            )

    def test_rejects_non_decimal_amount(self):
        payment_link = make_active_payment_link()

        with pytest.raises(ValidationError):
            service.validate_payment_link_payment(
                payment_link,
                payment_amount="1000.00",
            )

    def test_accepts_customer_defined_amount_within_bounds(self):
        payment_link = make_active_payment_link(
            amount_type=PaymentLink.AmountType.CUSTOMER_DEFINED,
            amount=None,
            minimum_amount=Decimal("100.0000"),
            maximum_amount=Decimal("5000.0000"),
        )

        assert service.validate_payment_link_payment(
            payment_link,
            payment_amount=Decimal("2500.0000"),
        ) is None

    def test_rejects_customer_defined_amount_below_minimum(self):
        payment_link = make_active_payment_link(
            amount_type=PaymentLink.AmountType.CUSTOMER_DEFINED,
            amount=None,
            minimum_amount=Decimal("100.0000"),
            maximum_amount=Decimal("5000.0000"),
        )

        with pytest.raises(ValidationError):
            service.validate_payment_link_payment(
                payment_link,
                payment_amount=Decimal("50.0000"),
            )

    def test_rejects_customer_defined_amount_above_maximum(self):
        payment_link = make_active_payment_link(
            amount_type=PaymentLink.AmountType.CUSTOMER_DEFINED,
            amount=None,
            minimum_amount=Decimal("100.0000"),
            maximum_amount=Decimal("5000.0000"),
        )

        with pytest.raises(ValidationError):
            service.validate_payment_link_payment(
                payment_link,
                payment_amount=Decimal("6000.0000"),
            )

    def test_accepts_range_amount_within_bounds(self):
        payment_link = make_active_payment_link(
            amount_type=PaymentLink.AmountType.RANGE,
            amount=None,
            minimum_amount=Decimal("100.0000"),
            maximum_amount=Decimal("5000.0000"),
        )

        assert service.validate_payment_link_payment(
            payment_link,
            payment_amount=Decimal("2500.0000"),
        ) is None


class TestPaymentLinkRetrieval:
    def test_gets_link_within_organization(self):
        payment_link = make_payment_link()

        result = service.get_payment_link(
            payment_link.pk,
            organization_id=payment_link.organization_id,
        )

        assert result == payment_link

    def test_returns_none_for_wrong_organization(self):
        payment_link = make_payment_link()

        result = service.get_payment_link(
            payment_link.pk,
            organization_id=uuid4(),
        )

        assert result is None

    def test_rejects_missing_organization_for_scoped_retrieval(self):
        with pytest.raises(ValidationError):
            service.get_payment_link(
                uuid4(),
                organization_id="",
            )

    def test_gets_link_by_public_identifier(self):
        payment_link = make_payment_link()

        result = service.get_payment_link_by_public_identifier(
            payment_link.public_id,
            organization_id=payment_link.organization_id,
        )

        assert result == payment_link

    def test_gets_link_by_public_token(self):
        payment_link = make_payment_link()

        result = service.get_payment_link_by_token(
            payment_link.public_token,
        )

        assert result == payment_link

    def test_requires_public_visibility_when_requested(self):
        payment_link = make_payment_link(is_public=False)

        result = service.get_payment_link_by_token(
            payment_link.public_token,
            require_public=True,
        )

        assert result is None

    def test_requires_payment_acceptance_when_requested(self):
        payment_link = make_payment_link()

        result = service.get_payment_link_by_token(
            payment_link.public_token,
            require_payment_acceptance=True,
        )

        assert result is None

    def test_gets_public_token_for_active_public_link_accepting_payments(self):
        payment_link = make_active_payment_link(is_public=True)

        result = service.get_payment_link_by_token(
            payment_link.public_token,
            require_public=True,
            require_payment_acceptance=True,
        )

        assert result == payment_link

    def test_lists_links_with_organization_and_context_scope(self):
        organization_id = uuid4()
        context_id = uuid4()

        matching = make_payment_link(
            organization_id=organization_id,
            context_id=context_id,
        )
        make_payment_link(
            organization_id=organization_id,
            context_id=uuid4(),
        )
        make_payment_link(organization_id=uuid4(), context_id=context_id)

        results = service.list_payment_links(
            organization_id=organization_id,
            context_id=context_id,
        )

        assert list(results) == [matching]

    def test_lists_links_using_additional_filters(self):
        organization_id = uuid4()
        matching = make_payment_link(
            organization_id=organization_id,
            purpose=PaymentLink.Purpose.ENROLLMENT,
        )
        make_payment_link(
            organization_id=organization_id,
            purpose=PaymentLink.Purpose.COURSE,
        )

        results = service.list_payment_links(
            organization_id=organization_id,
            purpose=PaymentLink.Purpose.ENROLLMENT,
        )

        assert list(results) == [matching]

    def test_returns_links_accepting_new_payments(self):
        organization_id = uuid4()
        context_id = uuid4()
        matching = make_active_payment_link(
            organization_id=organization_id,
            context_id=context_id,
        )
        make_payment_link(
            organization_id=organization_id,
            context_id=context_id,
        )
        make_active_payment_link(
            organization_id=uuid4(),
            context_id=context_id,
        )

        results = service.get_payment_links_accepting_new_payments(
            organization_id=organization_id,
            context_id=context_id,
        )

        assert list(results) == [matching]

    def test_requires_organization_for_payment_acceptance_listing(self):
        with pytest.raises(ValidationError):
            service.get_payment_links_accepting_new_payments(
                organization_id="",
            )

    def test_public_visibility_can_be_changed(self):
        payment_link = make_payment_link(is_public=True)

        result = service.set_payment_link_public_visibility(
            payment_link.pk,
            organization_id=payment_link.organization_id,
            is_public=False,
        )

        assert result.is_public is False

    def test_rotates_public_token(self):
        payment_link = make_payment_link()
        original_token = payment_link.public_token

        result = service.rotate_payment_link_public_token(
            payment_link.pk,
            organization_id=payment_link.organization_id,
        )

        assert result.public_token
        assert result.public_token != original_token

    def test_rejects_token_rotation_for_wrong_organization(self):
        payment_link = make_payment_link()

        with pytest.raises(ValidationError):
            service.rotate_payment_link_public_token(
                payment_link.pk,
                organization_id=uuid4(),
            )


class TestPaymentLinkMetadata:
    def test_merges_metadata_by_default(self):
        payment_link = make_payment_link(
            metadata={"source": "portal", "invoice": "INV-1"}
        )

        result = service.update_payment_link_metadata(
            payment_link.pk,
            organization_id=payment_link.organization_id,
            metadata={"source": "admin", "campaign": "2026"},
        )

        assert result.metadata == {
            "source": "admin",
            "invoice": "INV-1",
            "campaign": "2026",
        }

    def test_replaces_metadata_when_merge_is_false(self):
        payment_link = make_payment_link(
            metadata={"source": "portal", "invoice": "INV-1"}
        )

        result = service.update_payment_link_metadata(
            payment_link.pk,
            organization_id=payment_link.organization_id,
            metadata={"source": "admin"},
            merge=False,
        )

        assert result.metadata == {"source": "admin"}

    def test_rejects_non_dictionary_metadata(self):
        payment_link = make_payment_link()

        with pytest.raises(ValidationError):
            service.update_payment_link_metadata(
                payment_link.pk,
                organization_id=payment_link.organization_id,
                metadata=["invalid"],
            )

    def test_rejects_metadata_update_for_wrong_organization(self):
        payment_link = make_payment_link()

        with pytest.raises(ValidationError):
            service.update_payment_link_metadata(
                payment_link.pk,
                organization_id=uuid4(),
                metadata={"key": "value"},
            )

    def test_rejects_metadata_update_for_wrong_context(self):
        payment_link = make_payment_link(context_id=uuid4())

        with pytest.raises(ValidationError):
            service.update_payment_link_metadata(
                payment_link.pk,
                organization_id=payment_link.organization_id,
                context_id=uuid4(),
                metadata={"key": "value"},
            )


class TestExpireDuePaymentLinks:
    def test_expires_due_links(self):
        organization_id = uuid4()
        now = timezone.now()

        due_active = make_active_payment_link(
            organization_id=organization_id,
            expires_at=now - timedelta(minutes=5),
        )
        due_draft = make_payment_link(
            organization_id=organization_id,
            expires_at=now - timedelta(minutes=2),
        )
        not_due = make_active_payment_link(
            organization_id=organization_id,
            expires_at=now + timedelta(days=1),
        )

        expired_count = service.expire_due_payment_links(
            organization_id=organization_id,
            at=now,
        )

        assert expired_count == 2

        due_active.refresh_from_db()
        due_draft.refresh_from_db()
        not_due.refresh_from_db()

        assert due_active.status == PaymentLink.Status.EXPIRED
        assert due_active.is_active is False
        assert due_draft.status == PaymentLink.Status.EXPIRED
        assert not_due.status == PaymentLink.Status.ACTIVE

    def test_scopes_expiration_by_organization(self):
        now = timezone.now()
        organization_id = uuid4()

        matching = make_active_payment_link(
            organization_id=organization_id,
            expires_at=now - timedelta(minutes=1),
        )
        other = make_active_payment_link(
            expires_at=now - timedelta(minutes=1),
        )

        expired_count = service.expire_due_payment_links(
            organization_id=organization_id,
            at=now,
        )

        assert expired_count == 1
        matching.refresh_from_db()
        other.refresh_from_db()

        assert matching.status == PaymentLink.Status.EXPIRED
        assert other.status == PaymentLink.Status.ACTIVE

    def test_scopes_expiration_by_context(self):
        now = timezone.now()
        organization_id = uuid4()
        context_id = uuid4()

        matching = make_active_payment_link(
            organization_id=organization_id,
            context_id=context_id,
            expires_at=now - timedelta(minutes=1),
        )
        other = make_active_payment_link(
            organization_id=organization_id,
            context_id=uuid4(),
            expires_at=now - timedelta(minutes=1),
        )

        expired_count = service.expire_due_payment_links(
            organization_id=organization_id,
            context_id=context_id,
            at=now,
        )

        assert expired_count == 1
        matching.refresh_from_db()
        other.refresh_from_db()

        assert matching.status == PaymentLink.Status.EXPIRED
        assert other.status == PaymentLink.Status.ACTIVE

    def test_returns_zero_when_no_links_are_due(self):
        make_active_payment_link(
            expires_at=timezone.now() + timedelta(days=1)
        )

        assert service.expire_due_payment_links() == 0

    def test_rejects_invalid_batch_size(self):
        with pytest.raises(ValidationError):
            service.expire_due_payment_links(batch_size=0)

        with pytest.raises(ValidationError):
            service.expire_due_payment_links(batch_size=-1)

    def test_processes_multiple_batches(self):
        now = timezone.now()

        for index in range(5):
            make_active_payment_link(
                name=f"Due payment {index}",
                expires_at=now - timedelta(minutes=1),
            )

        expired_count = service.expire_due_payment_links(
            at=now,
            batch_size=2,
        )

        assert expired_count == 5
        assert PaymentLink.objects.filter(
            status=PaymentLink.Status.EXPIRED
        ).count() == 5


class TestDeletePaymentLink:
    def test_deletes_draft_link(self):
        payment_link = make_payment_link()
        payment_link_id = payment_link.pk

        result = service.delete_payment_link(
            payment_link_id,
            organization_id=payment_link.organization_id,
        )

        assert result is None
        assert not PaymentLink.objects.filter(pk=payment_link_id).exists()

    def test_rejects_deleting_active_link(self):
        payment_link = make_active_payment_link()

        with pytest.raises(ValidationError):
            service.delete_payment_link(
                payment_link.pk,
                organization_id=payment_link.organization_id,
            )

        assert PaymentLink.objects.filter(pk=payment_link.pk).exists()

    def test_rejects_deleting_link_with_usage(self):
        payment_link = make_payment_link(usage_count=1)

        with pytest.raises(ValidationError):
            service.delete_payment_link(
                payment_link.pk,
                organization_id=payment_link.organization_id,
            )

        assert PaymentLink.objects.filter(pk=payment_link.pk).exists()

    def test_rejects_deleting_missing_link(self):
        with pytest.raises(ValidationError):
            service.delete_payment_link(
                uuid4(),
                organization_id=uuid4(),
            )

    def test_rejects_deleting_for_wrong_organization(self):
        payment_link = make_payment_link()

        with pytest.raises(ValidationError):
            service.delete_payment_link(
                payment_link.pk,
                organization_id=uuid4(),
            )

        assert PaymentLink.objects.filter(pk=payment_link.pk).exists()

    def test_rejects_deleting_for_wrong_context(self):
        payment_link = make_payment_link(context_id=uuid4())

        with pytest.raises(ValidationError):
            service.delete_payment_link(
                payment_link.pk,
                organization_id=payment_link.organization_id,
                context_id=uuid4(),
            )

        assert PaymentLink.objects.filter(pk=payment_link.pk).exists()


class TestServiceTransactions:
    def test_redemption_changes_are_persisted(self):
        payment_link = make_active_payment_link(max_uses=3)

        service.record_payment_link_redemption(
            payment_link.pk,
            organization_id=payment_link.organization_id,
            payment_amount=Decimal("1000.0000"),
        )

        payment_link.refresh_from_db()
        assert payment_link.usage_count == 1

    def test_failed_update_does_not_persist_partial_changes(self):
        payment_link = make_payment_link()
        original_name = payment_link.name

        with pytest.raises(ValidationError):
            service.update_payment_link(
                payment_link.pk,
                organization_id=payment_link.organization_id,
                updates={
                    "name": "Changed name",
                    "amount": None,
                },
            )

        payment_link.refresh_from_db()
        assert payment_link.name == original_name
        assert payment_link.amount == Decimal("1000.0000")

    def test_status_transition_is_persisted(self):
        payment_link = make_active_payment_link()

        service.pause_payment_link(
            payment_link.pk,
            organization_id=payment_link.organization_id,
        )

        with transaction.atomic():
            refreshed = PaymentLink.objects.get(pk=payment_link.pk)

        assert refreshed.status == PaymentLink.Status.PAUSED
        assert refreshed.is_active is False