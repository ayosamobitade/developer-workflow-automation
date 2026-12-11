import uuid
from decimal import Decimal
from unittest.mock import patch

import factory
import pytest

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_links.models.core.payment_link import PaymentLink
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentLinkFactory:
    def test_factory_creates_payment_link(self):
        payment_link = PaymentLinkFactory()

        assert isinstance(payment_link, PaymentLink)
        assert payment_link.pk is not None
        assert payment_link.name
        assert payment_link.title

    def test_factory_generates_unique_identifiers(self):
        first = PaymentLinkFactory()
        second = PaymentLinkFactory()

        assert first.id != second.id
        assert first.public_id != second.public_id
        assert first.public_token != second.public_token

    def test_factory_generates_public_token_on_save(self):
        payment_link = PaymentLinkFactory()

        assert payment_link.public_token
        assert len(payment_link.public_token) > 20

    def test_factory_default_values(self):
        payment_link = PaymentLinkFactory()

        assert payment_link.link_type == PaymentLink.LinkType.ONE_TIME
        assert payment_link.purpose == PaymentLink.Purpose.GENERAL
        assert payment_link.amount_type == PaymentLink.AmountType.FIXED
        assert payment_link.amount == Decimal("1000.0000")
        assert payment_link.currency == "NGN"
        assert payment_link.status == PaymentLink.Status.DRAFT
        assert payment_link.is_active is False
        assert payment_link.is_public is True
        assert payment_link.usage_count == 0

    def test_factory_active_trait(self):
        payment_link = PaymentLinkFactory(active=True)

        assert payment_link.status == PaymentLink.Status.ACTIVE
        assert payment_link.is_active is True
        assert payment_link.activated_at is not None

    def test_factory_paused_trait(self):
        payment_link = PaymentLinkFactory(paused=True)

        assert payment_link.status == PaymentLink.Status.PAUSED
        assert payment_link.is_active is False

    def test_factory_expired_trait(self):
        payment_link = PaymentLinkFactory(expired=True)

        assert payment_link.status == PaymentLink.Status.EXPIRED
        assert payment_link.expires_at < timezone.now()

    def test_factory_completed_trait(self):
        payment_link = PaymentLinkFactory(completed=True)

        assert payment_link.status == PaymentLink.Status.COMPLETED
        assert payment_link.completed_at is not None

    def test_factory_cancelled_trait(self):
        payment_link = PaymentLinkFactory(cancelled=True)

        assert payment_link.status == PaymentLink.Status.CANCELLED
        assert payment_link.cancelled_at is not None

    def test_factory_reusable_trait(self):
        payment_link = PaymentLinkFactory(reusable=True)

        assert payment_link.link_type == PaymentLink.LinkType.REUSABLE
        assert payment_link.is_reusable is True

    def test_factory_recurring_trait(self):
        payment_link = PaymentLinkFactory(recurring=True)

        assert payment_link.link_type == PaymentLink.LinkType.RECURRING
        assert payment_link.is_recurring is True

    def test_factory_customer_defined_amount_trait(self):
        payment_link = PaymentLinkFactory(customer_defined_amount=True)

        assert payment_link.amount_type == PaymentLink.AmountType.CUSTOMER_DEFINED
        assert payment_link.amount is None
        assert payment_link.minimum_amount == Decimal("100.0000")
        assert payment_link.maximum_amount == Decimal("10000.0000")

    def test_factory_ranged_amount_trait(self):
        payment_link = PaymentLinkFactory(ranged_amount=True)

        assert payment_link.amount_type == PaymentLink.AmountType.RANGE
        assert payment_link.amount is None
        assert payment_link.minimum_amount == Decimal("500.0000")
        assert payment_link.maximum_amount == Decimal("5000.0000")

    def test_factory_limited_usage_trait(self):
        payment_link = PaymentLinkFactory(limited_usage=True)

        assert payment_link.max_uses == 10
        assert payment_link.max_uses_per_customer == 2

    def test_factory_private_trait(self):
        payment_link = PaymentLinkFactory(private=True)

        assert payment_link.is_public is False
        assert payment_link.requires_authentication is True

    def test_factory_scheduled_trait(self):
        payment_link = PaymentLinkFactory(scheduled=True)

        assert payment_link.starts_at > timezone.now()

    def test_factory_with_expiration_trait(self):
        payment_link = PaymentLinkFactory(with_expiration=True)

        assert payment_link.expires_at > timezone.now()


class TestPaymentLinkCreation:
    def test_creates_payment_link(self):
        payment_link = PaymentLinkFactory()

        assert PaymentLink.objects.filter(pk=payment_link.pk).exists()

    def test_uses_uuid_primary_key(self):
        payment_link = PaymentLinkFactory()

        assert isinstance(payment_link.pk, uuid.UUID)

    def test_generates_public_id(self):
        payment_link = PaymentLinkFactory()

        assert isinstance(payment_link.public_id, uuid.UUID)

    def test_generates_public_token(self):
        payment_link = PaymentLinkFactory()

        assert payment_link.public_token

    def test_public_token_is_unique(self):
        first = PaymentLinkFactory()
        second = PaymentLinkFactory()

        assert first.public_token != second.public_token

    def test_public_id_is_unique(self):
        first = PaymentLinkFactory()
        second = PaymentLinkFactory()

        assert first.public_id != second.public_id

    def test_organization_id_is_required_by_database(self):
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkFactory(organization_id=None)

    def test_context_id_can_be_null(self):
        payment_link = PaymentLinkFactory(context_id=None)

        assert payment_link.context_id is None

    def test_created_by_id_can_be_null(self):
        payment_link = PaymentLinkFactory(created_by_id=None)

        assert payment_link.created_by_id is None

    def test_default_metadata_is_empty_dictionary(self):
        payment_link = PaymentLinkFactory()

        assert payment_link.metadata == {}

    def test_metadata_is_independent_between_instances(self):
        first = PaymentLinkFactory()
        second = PaymentLinkFactory()

        first.metadata["source"] = "test"
        first.save(update_fields=["metadata"])

        second.refresh_from_db()

        assert second.metadata == {}

    def test_created_at_is_populated(self):
        payment_link = PaymentLinkFactory()

        assert payment_link.created_at is not None

    def test_updated_at_is_populated(self):
        payment_link = PaymentLinkFactory()

        assert payment_link.updated_at is not None

    def test_update_changes_updated_at(self):
        payment_link = PaymentLinkFactory()
        original_updated_at = payment_link.updated_at

        with patch(
            "core.finance.payment_links.models.core.payment_link.timezone.now",
            return_value=original_updated_at + timezone.timedelta(minutes=5),
        ):
            payment_link.name = "Updated Payment Link"
            payment_link.save()

        payment_link.refresh_from_db()

        assert payment_link.updated_at > original_updated_at


class TestPaymentLinkStringRepresentation:
    def test_string_representation(self):
        payment_link = PaymentLinkFactory(name="School Fees")

        assert str(payment_link) == (
            f"School Fees ({payment_link.public_id})"
        )


class TestPaymentLinkTokenGeneration:
    def test_generate_public_token_returns_string(self):
        token = PaymentLink.generate_public_token()

        assert isinstance(token, str)
        assert token

    def test_generate_public_token_returns_unique_values(self):
        tokens = {
            PaymentLink.generate_public_token()
            for _ in range(100)
        }

        assert len(tokens) == 100

    def test_generate_public_token_has_sufficient_length(self):
        token = PaymentLink.generate_public_token()

        assert len(token) >= 32

    def test_save_generates_token_when_missing(self):
        payment_link = PaymentLinkFactory.build(public_token="")
        payment_link.save()

        assert payment_link.public_token

    def test_save_preserves_existing_token(self):
        payment_link = PaymentLinkFactory()
        original_token = payment_link.public_token

        payment_link.name = "Updated Name"
        payment_link.save()

        assert payment_link.public_token == original_token


class TestPaymentLinkValidation:
    def test_valid_fixed_amount(self):
        payment_link = PaymentLinkFactory(
            amount_type=PaymentLink.AmountType.FIXED,
            amount=Decimal("1500.0000"),
        )

        payment_link.full_clean()

    def test_fixed_amount_requires_positive_amount(self):
        payment_link = PaymentLinkFactory.build(
            amount_type=PaymentLink.AmountType.FIXED,
            amount=None,
        )

        with pytest.raises(ValidationError) as exc:
            payment_link.clean()

        assert "amount" in exc.value.message_dict

    def test_fixed_amount_rejects_zero(self):
        payment_link = PaymentLinkFactory.build(
            amount_type=PaymentLink.AmountType.FIXED,
            amount=Decimal("0.0000"),
        )

        with pytest.raises(ValidationError):
            payment_link.clean()

    def test_customer_defined_amount_must_not_have_fixed_amount(self):
        payment_link = PaymentLinkFactory.build(
            amount_type=PaymentLink.AmountType.CUSTOMER_DEFINED,
            amount=Decimal("1000.0000"),
        )

        with pytest.raises(ValidationError) as exc:
            payment_link.clean()

        assert "amount" in exc.value.message_dict

    def test_valid_customer_defined_amount(self):
        payment_link = PaymentLinkFactory.build(
            customer_defined_amount=True,
        )

        payment_link.full_clean()

    def test_range_amount_must_not_have_fixed_amount(self):
        payment_link = PaymentLinkFactory.build(
            amount_type=PaymentLink.AmountType.RANGE,
            amount=Decimal("1000.0000"),
            minimum_amount=Decimal("500.0000"),
            maximum_amount=Decimal("2000.0000"),
        )

        with pytest.raises(ValidationError) as exc:
            payment_link.clean()

        assert "amount" in exc.value.message_dict

    def test_range_amount_requires_minimum_and_maximum(self):
        payment_link = PaymentLinkFactory.build(
            amount_type=PaymentLink.AmountType.RANGE,
            amount=None,
            minimum_amount=None,
            maximum_amount=None,
        )

        with pytest.raises(ValidationError) as exc:
            payment_link.clean()

        assert "minimum_amount" in exc.value.message_dict

    def test_valid_range_amount(self):
        payment_link = PaymentLinkFactory.build(
            ranged_amount=True,
        )

        payment_link.full_clean()

    def test_minimum_amount_cannot_exceed_maximum_amount(self):
        payment_link = PaymentLinkFactory.build(
            amount_type=PaymentLink.AmountType.RANGE,
            amount=None,
            minimum_amount=Decimal("5000.0000"),
            maximum_amount=Decimal("1000.0000"),
        )

        with pytest.raises(ValidationError) as exc:
            payment_link.clean()

        assert "maximum_amount" in exc.value.message_dict

    def test_currency_must_be_three_uppercase_characters(self):
        payment_link = PaymentLinkFactory.build(currency="ngn")

        with pytest.raises(ValidationError) as exc:
            payment_link.full_clean()

        assert "currency" in exc.value.message_dict

    def test_invalid_currency_length_is_rejected(self):
        payment_link = PaymentLinkFactory.build(currency="NG")

        with pytest.raises(ValidationError):
            payment_link.full_clean()

    def test_valid_currency_is_accepted(self):
        payment_link = PaymentLinkFactory.build(currency="USD")

        payment_link.full_clean()

    def test_expiration_must_follow_start_date(self):
        now = timezone.now()

        payment_link = PaymentLinkFactory.build(
            starts_at=now,
            expires_at=now - timezone.timedelta(days=1),
        )

        with pytest.raises(ValidationError) as exc:
            payment_link.clean()

        assert "expires_at" in exc.value.message_dict

    def test_expiration_can_be_after_start_date(self):
        now = timezone.now()

        payment_link = PaymentLinkFactory.build(
            starts_at=now,
            expires_at=now + timezone.timedelta(days=1),
        )

        payment_link.full_clean()

    def test_usage_count_cannot_exceed_maximum_uses(self):
        payment_link = PaymentLinkFactory.build(
            max_uses=5,
            usage_count=6,
        )

        with pytest.raises(ValidationError) as exc:
            payment_link.clean()

        assert "usage_count" in exc.value.message_dict

    def test_active_link_cannot_exceed_usage_limit(self):
        payment_link = PaymentLinkFactory.build(
            active=True,
            max_uses=5,
            usage_count=5,
        )

        with pytest.raises(ValidationError) as exc:
            payment_link.clean()

        assert "status" in exc.value.message_dict

    def test_active_link_with_remaining_uses_is_valid(self):
        payment_link = PaymentLinkFactory.build(
            active=True,
            max_uses=5,
            usage_count=4,
        )

        payment_link.full_clean()

    def test_inactive_link_can_have_reached_usage_limit(self):
        payment_link = PaymentLinkFactory.build(
            status=PaymentLink.Status.COMPLETED,
            is_active=False,
            max_uses=5,
            usage_count=5,
        )

        payment_link.full_clean()

    def test_positive_max_uses_is_valid(self):
        payment_link = PaymentLinkFactory.build(max_uses=1)

        payment_link.full_clean()

    def test_positive_max_uses_per_customer_is_valid(self):
        payment_link = PaymentLinkFactory.build(
            max_uses_per_customer=1,
        )

        payment_link.full_clean()


class TestPaymentLinkProperties:
    def test_is_expired_when_status_is_expired(self):
        payment_link = PaymentLinkFactory(expired=True)

        assert payment_link.is_expired is True

    def test_is_expired_when_expiration_time_has_passed(self):
        payment_link = PaymentLinkFactory(
            expires_at=timezone.now() - timezone.timedelta(seconds=1),
        )

        assert payment_link.is_expired is True

    def test_is_not_expired_without_expiration(self):
        payment_link = PaymentLinkFactory(expires_at=None)

        assert payment_link.is_expired is False

    def test_is_not_expired_when_expiration_is_in_future(self):
        payment_link = PaymentLinkFactory(
            expires_at=timezone.now() + timezone.timedelta(days=1),
        )

        assert payment_link.is_expired is False

    def test_has_started_without_start_date(self):
        payment_link = PaymentLinkFactory(starts_at=None)

        assert payment_link.has_started is True

    def test_has_started_when_start_date_is_in_past(self):
        payment_link = PaymentLinkFactory(
            starts_at=timezone.now() - timezone.timedelta(days=1),
        )

        assert payment_link.has_started is True

    def test_has_not_started_when_start_date_is_in_future(self):
        payment_link = PaymentLinkFactory(
            starts_at=timezone.now() + timezone.timedelta(days=1),
        )

        assert payment_link.has_started is False

    def test_has_remaining_uses_without_limit(self):
        payment_link = PaymentLinkFactory(max_uses=None)

        assert payment_link.has_remaining_uses is True

    def test_has_remaining_uses_below_limit(self):
        payment_link = PaymentLinkFactory(
            max_uses=10,
            usage_count=9,
        )

        assert payment_link.has_remaining_uses is True

    def test_has_no_remaining_uses_at_limit(self):
        payment_link = PaymentLinkFactory(
            max_uses=10,
            usage_count=10,
        )

        assert payment_link.has_remaining_uses is False

    def test_can_accept_payments_when_active_and_available(self):
        payment_link = PaymentLinkFactory(
            active=True,
            starts_at=None,
            expires_at=None,
            max_uses=10,
            usage_count=0,
        )

        assert payment_link.can_accept_payments is True

    def test_cannot_accept_payments_when_draft(self):
        payment_link = PaymentLinkFactory()

        assert payment_link.can_accept_payments is False

    def test_cannot_accept_payments_when_inactive(self):
        payment_link = PaymentLinkFactory(
            status=PaymentLink.Status.ACTIVE,
            is_active=False,
        )

        assert payment_link.can_accept_payments is False

    def test_cannot_accept_payments_when_paused(self):
        payment_link = PaymentLinkFactory(paused=True)

        assert payment_link.can_accept_payments is False

    def test_cannot_accept_payments_when_expired(self):
        payment_link = PaymentLinkFactory(
            active=True,
            expires_at=timezone.now() - timezone.timedelta(days=1),
        )

        assert payment_link.can_accept_payments is False

    def test_cannot_accept_payments_before_start_date(self):
        payment_link = PaymentLinkFactory(
            active=True,
            starts_at=timezone.now() + timezone.timedelta(days=1),
        )

        assert payment_link.can_accept_payments is False

    def test_cannot_accept_payments_after_usage_limit(self):
        payment_link = PaymentLinkFactory(
            active=True,
            max_uses=5,
            usage_count=5,
        )

        assert payment_link.can_accept_payments is False

    def test_is_fixed_amount(self):
        payment_link = PaymentLinkFactory()

        assert payment_link.is_fixed_amount is True

    def test_is_not_fixed_amount(self):
        payment_link = PaymentLinkFactory(customer_defined_amount=True)

        assert payment_link.is_fixed_amount is False

    def test_is_reusable(self):
        payment_link = PaymentLinkFactory(reusable=True)

        assert payment_link.is_reusable is True

    def test_is_not_reusable(self):
        payment_link = PaymentLinkFactory()

        assert payment_link.is_reusable is False

    def test_is_recurring(self):
        payment_link = PaymentLinkFactory(recurring=True)

        assert payment_link.is_recurring is True

    def test_is_not_recurring(self):
        payment_link = PaymentLinkFactory()

        assert payment_link.is_recurring is False


class TestPaymentLinkAmountBounds:
    def test_fixed_amount_bounds(self):
        payment_link = PaymentLinkFactory(
            amount=Decimal("1500.0000"),
        )

        assert payment_link.get_amount_bounds() == (
            Decimal("1500.0000"),
            Decimal("1500.0000"),
        )

    def test_customer_defined_amount_bounds(self):
        payment_link = PaymentLinkFactory(customer_defined_amount=True)

        assert payment_link.get_amount_bounds() == (
            Decimal("100.0000"),
            Decimal("10000.0000"),
        )

    def test_range_amount_bounds(self):
        payment_link = PaymentLinkFactory(ranged_amount=True)

        assert payment_link.get_amount_bounds() == (
            Decimal("500.0000"),
            Decimal("5000.0000"),
        )

    def test_amount_bounds_with_no_limits(self):
        payment_link = PaymentLinkFactory(
            amount_type=PaymentLink.AmountType.CUSTOMER_DEFINED,
            amount=None,
            minimum_amount=None,
            maximum_amount=None,
        )

        assert payment_link.get_amount_bounds() == (None, None)


class TestPaymentLinkPaymentAmountValidation:
    def test_valid_fixed_payment_amount(self):
        payment_link = PaymentLinkFactory(
            amount=Decimal("1000.0000"),
        )

        payment_link.validate_payment_amount(Decimal("1000.0000"))

    def test_fixed_payment_amount_must_match_configured_amount(self):
        payment_link = PaymentLinkFactory(
            amount=Decimal("1000.0000"),
        )

        with pytest.raises(ValidationError):
            payment_link.validate_payment_amount(Decimal("1500.0000"))

    def test_payment_amount_must_be_decimal(self):
        payment_link = PaymentLinkFactory()

        with pytest.raises(ValidationError):
            payment_link.validate_payment_amount(1000)

    def test_payment_amount_must_be_positive(self):
        payment_link = PaymentLinkFactory()

        with pytest.raises(ValidationError):
            payment_link.validate_payment_amount(Decimal("0.0000"))

    def test_negative_payment_amount_is_rejected(self):
        payment_link = PaymentLinkFactory()

        with pytest.raises(ValidationError):
            payment_link.validate_payment_amount(Decimal("-100.0000"))

    def test_valid_range_payment_amount(self):
        payment_link = PaymentLinkFactory(ranged_amount=True)

        payment_link.validate_payment_amount(Decimal("2500.0000"))

    def test_range_payment_amount_below_minimum_is_rejected(self):
        payment_link = PaymentLinkFactory(ranged_amount=True)

        with pytest.raises(ValidationError):
            payment_link.validate_payment_amount(Decimal("100.0000"))

    def test_range_payment_amount_above_maximum_is_rejected(self):
        payment_link = PaymentLinkFactory(ranged_amount=True)

        with pytest.raises(ValidationError):
            payment_link.validate_payment_amount(Decimal("6000.0000"))

    def test_range_payment_amount_at_minimum_is_valid(self):
        payment_link = PaymentLinkFactory(ranged_amount=True)

        payment_link.validate_payment_amount(Decimal("500.0000"))

    def test_range_payment_amount_at_maximum_is_valid(self):
        payment_link = PaymentLinkFactory(ranged_amount=True)

        payment_link.validate_payment_amount(Decimal("5000.0000"))

    def test_valid_customer_defined_payment_amount(self):
        payment_link = PaymentLinkFactory(customer_defined_amount=True)

        payment_link.validate_payment_amount(Decimal("5000.0000"))

    def test_customer_defined_amount_below_minimum_is_rejected(self):
        payment_link = PaymentLinkFactory(customer_defined_amount=True)

        with pytest.raises(ValidationError):
            payment_link.validate_payment_amount(Decimal("50.0000"))

    def test_customer_defined_amount_above_maximum_is_rejected(self):
        payment_link = PaymentLinkFactory(customer_defined_amount=True)

        with pytest.raises(ValidationError):
            payment_link.validate_payment_amount(Decimal("15000.0000"))

    def test_customer_defined_amount_without_limits_accepts_positive_amount(self):
        payment_link = PaymentLinkFactory(
            amount_type=PaymentLink.AmountType.CUSTOMER_DEFINED,
            amount=None,
            minimum_amount=None,
            maximum_amount=None,
        )

        payment_link.validate_payment_amount(Decimal("25000.0000"))


class TestPaymentLinkDatabaseConstraints:
    def test_database_rejects_customer_defined_amount_with_fixed_amount(self):
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkFactory(
                    amount_type=PaymentLink.AmountType.CUSTOMER_DEFINED,
                    amount=Decimal("1000.0000"),
                )

    def test_database_rejects_range_amount_with_fixed_amount(self):
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkFactory(
                    amount_type=PaymentLink.AmountType.RANGE,
                    amount=Decimal("1000.0000"),
                    minimum_amount=Decimal("500.0000"),
                    maximum_amount=Decimal("2000.0000"),
                )

    def test_database_rejects_invalid_amount_range(self):
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkFactory(
                    minimum_amount=Decimal("5000.0000"),
                    maximum_amount=Decimal("1000.0000"),
                )

    def test_database_rejects_usage_above_maximum(self):
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkFactory(
                    max_uses=5,
                    usage_count=6,
                )

    def test_database_rejects_expiration_before_start(self):
        now = timezone.now()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkFactory(
                    starts_at=now,
                    expires_at=now - timezone.timedelta(days=1),
                )

    def test_database_accepts_valid_fixed_payment_link(self):
        payment_link = PaymentLinkFactory(
            amount_type=PaymentLink.AmountType.FIXED,
            amount=Decimal("1000.0000"),
        )

        assert payment_link.pk is not None

    def test_database_accepts_unlimited_usage(self):
        payment_link = PaymentLinkFactory(
            max_uses=None,
            usage_count=100,
        )

        assert payment_link.pk is not None


class TestPaymentLinkQuerying:
    def test_filter_by_organization(self):
        organization_id = uuid.uuid4()

        PaymentLinkFactory.create_batch(
            3,
            organization_id=organization_id,
        )
        PaymentLinkFactory()

        queryset = PaymentLink.objects.filter(
            organization_id=organization_id,
        )

        assert queryset.count() == 3

    def test_filter_by_status(self):
        PaymentLinkFactory(active=True)
        PaymentLinkFactory(paused=True)
        PaymentLinkFactory()

        assert PaymentLink.objects.filter(
            status=PaymentLink.Status.ACTIVE,
        ).count() == 1

    def test_filter_by_context(self):
        context_id = uuid.uuid4()

        PaymentLinkFactory.create_batch(
            2,
            context_id=context_id,
        )
        PaymentLinkFactory()

        assert PaymentLink.objects.filter(
            context_id=context_id,
        ).count() == 2

    def test_filter_by_purpose(self):
        PaymentLinkFactory(invoice=True)
        PaymentLinkFactory(course=True)
        PaymentLinkFactory()

        assert PaymentLink.objects.filter(
            purpose=PaymentLink.Purpose.INVOICE,
        ).count() == 1

    def test_filter_by_link_type(self):
        PaymentLinkFactory(reusable=True)
        PaymentLinkFactory(recurring=True)
        PaymentLinkFactory()

        assert PaymentLink.objects.filter(
            link_type=PaymentLink.LinkType.REUSABLE,
        ).count() == 1

    def test_filter_by_public_token(self):
        payment_link = PaymentLinkFactory()

        result = PaymentLink.objects.get(
            public_token=payment_link.public_token,
        )

        assert result.pk == payment_link.pk

    def test_filter_by_public_id(self):
        payment_link = PaymentLinkFactory()

        result = PaymentLink.objects.get(
            public_id=payment_link.public_id,
        )

        assert result.pk == payment_link.pk

    def test_default_ordering_is_newest_first(self):
        first = PaymentLinkFactory()
        second = PaymentLinkFactory()

        queryset = list(PaymentLink.objects.all())

        assert queryset.index(second) < queryset.index(first)


class TestPaymentLinkPersistence:
    def test_updates_payment_link(self):
        payment_link = PaymentLinkFactory()

        payment_link.name = "Updated School Fees"
        payment_link.title = "Updated Payment Request"
        payment_link.save()

        payment_link.refresh_from_db()

        assert payment_link.name == "Updated School Fees"
        assert payment_link.title == "Updated Payment Request"

    def test_updates_status(self):
        payment_link = PaymentLinkFactory()

        payment_link.status = PaymentLink.Status.ACTIVE
        payment_link.is_active = True
        payment_link.activated_at = timezone.now()
        payment_link.save()

        payment_link.refresh_from_db()

        assert payment_link.status == PaymentLink.Status.ACTIVE
        assert payment_link.is_active is True

    def test_updates_usage_count(self):
        payment_link = PaymentLinkFactory(
            max_uses=10,
            usage_count=0,
        )

        payment_link.usage_count = 1
        payment_link.save()

        payment_link.refresh_from_db()

        assert payment_link.usage_count == 1

    def test_deletes_payment_link(self):
        payment_link = PaymentLinkFactory()
        payment_link_id = payment_link.pk

        payment_link.delete()

        assert not PaymentLink.objects.filter(
            pk=payment_link_id,
        ).exists()