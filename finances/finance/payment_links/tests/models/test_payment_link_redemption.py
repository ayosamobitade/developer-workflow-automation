from decimal import Decimal
from uuid import UUID

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_links.models.usage.payment_link_redemption import (
    PaymentLinkRedemption,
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


class TestPaymentLinkRedemptionCreation:
    def test_creates_redemption_with_valid_defaults(self):
        redemption = PaymentLinkRedemptionFactory()

        assert isinstance(redemption.id, UUID)
        assert redemption.payment_link_id is not None
        assert redemption.payment is None
        assert redemption.organization_id == redemption.payment_link.organization_id
        assert redemption.context_id == redemption.payment_link.context_id
        assert redemption.status == PaymentLinkRedemption.Status.PENDING
        assert redemption.amount == Decimal("1000.00")
        assert redemption.currency == "NGN"
        assert redemption.quantity == 1
        assert redemption.metadata == {}
        assert redemption.created_at is not None
        assert redemption.updated_at is not None

    def test_string_representation(self):
        redemption = PaymentLinkRedemptionFactory(
            reference="PLR-STRING-001",
            amount=Decimal("250.00"),
            currency="NGN",
        )

        assert str(redemption) == "PLR-STRING-001 - 250.00 NGN"

    def test_uses_expected_database_table(self):
        assert PaymentLinkRedemption._meta.db_table == (
            "finance_payment_link_redemptions"
        )

    def test_default_ordering_is_newest_first(self):
        assert PaymentLinkRedemption._meta.ordering == ["-created_at"]

    def test_factory_can_create_each_status(self):
        cases = (
            ("redeemed", PaymentLinkRedemption.Status.REDEEMED),
            ("failed", PaymentLinkRedemption.Status.FAILED),
            ("reversed", PaymentLinkRedemption.Status.REVERSED),
            ("cancelled", PaymentLinkRedemption.Status.CANCELLED),
        )

        for trait, expected_status in cases:
            redemption = PaymentLinkRedemptionFactory(**{trait: True})
            assert redemption.status == expected_status
            redemption.full_clean()

    def test_factory_can_create_optional_details_and_metadata(self):
        redemption = PaymentLinkRedemptionFactory(
            with_external_reference=True,
            with_idempotency_key=True,
            with_beneficiary=True,
            with_metadata=True,
        )

        assert redemption.external_reference
        assert redemption.idempotency_key
        assert redemption.beneficiary_reference
        assert redemption.beneficiary_name
        assert redemption.metadata["source"] == "checkout"


class TestPaymentLinkRedemptionValidation:
    def test_full_clean_accepts_valid_pending_redemption(self):
        redemption = PaymentLinkRedemptionFactory()

        redemption.full_clean()

    def test_full_clean_accepts_valid_redeemed_redemption(self):
        redemption = PaymentLinkRedemptionFactory(redeemed=True)

        redemption.full_clean()

    def test_full_clean_accepts_valid_failed_redemption(self):
        redemption = PaymentLinkRedemptionFactory(failed=True)

        redemption.full_clean()

    def test_full_clean_accepts_valid_reversed_redemption(self):
        redemption = PaymentLinkRedemptionFactory(reversed=True)

        redemption.full_clean()

    def test_full_clean_accepts_valid_cancelled_redemption(self):
        redemption = PaymentLinkRedemptionFactory(cancelled=True)

        redemption.full_clean()

    @pytest.mark.parametrize(
        "currency",
        ["ngn", "NG", "US1", "Naira", "12A"],
    )
    def test_rejects_invalid_currency(self, currency):
        redemption = PaymentLinkRedemptionFactory(currency=currency)

        with pytest.raises(ValidationError) as exc_info:
            redemption.full_clean()

        assert "currency" in exc_info.value.message_dict

    def test_accepts_uppercase_three_letter_currency(self):
        redemption = PaymentLinkRedemptionFactory(currency="USD")

        redemption.full_clean()

    def test_rejects_zero_amount(self):
        redemption = PaymentLinkRedemptionFactory(amount=Decimal("0.00"))

        with pytest.raises(ValidationError) as exc_info:
            redemption.full_clean()

        assert "amount" in exc_info.value.message_dict

    def test_rejects_negative_amount(self):
        redemption = PaymentLinkRedemptionFactory(amount=Decimal("-1.00"))

        with pytest.raises(ValidationError) as exc_info:
            redemption.full_clean()

        assert "amount" in exc_info.value.message_dict

    def test_rejects_missing_amount(self):
        redemption = PaymentLinkRedemptionFactory.build(amount=None)

        with pytest.raises(ValidationError) as exc_info:
            redemption.full_clean()

        assert "amount" in exc_info.value.message_dict

    def test_converts_numeric_amount_to_decimal_during_clean(self):
        redemption = PaymentLinkRedemptionFactory.build(amount=125.50)

        redemption.clean()

        assert redemption.amount == Decimal("125.5")

    def test_rejects_non_numeric_amount(self):
        redemption = PaymentLinkRedemptionFactory.build(amount="not-an-amount")

        with pytest.raises(ValidationError) as exc_info:
            redemption.clean()

        assert "amount" in exc_info.value.message_dict

    def test_rejects_non_finite_amount(self):
        redemption = PaymentLinkRedemptionFactory.build(
            amount=Decimal("NaN")
        )

        with pytest.raises(ValidationError) as exc_info:
            redemption.clean()

        assert "amount" in exc_info.value.message_dict

    @pytest.mark.parametrize("quantity", [0, -1])
    def test_rejects_invalid_quantity(self, quantity):
        redemption = PaymentLinkRedemptionFactory(quantity=quantity)

        with pytest.raises(ValidationError) as exc_info:
            redemption.full_clean()

        assert "quantity" in exc_info.value.message_dict

    def test_rejects_missing_quantity(self):
        redemption = PaymentLinkRedemptionFactory.build(quantity=None)

        with pytest.raises(ValidationError) as exc_info:
            redemption.full_clean()

        assert "quantity" in exc_info.value.message_dict

    def test_rejects_invalid_status(self):
        redemption = PaymentLinkRedemptionFactory.build(
            status="unsupported"
        )

        with pytest.raises(ValidationError) as exc_info:
            redemption.full_clean()

        assert "status" in exc_info.value.message_dict

    def test_rejects_non_dictionary_metadata(self):
        redemption = PaymentLinkRedemptionFactory.build(
            metadata=["invalid", "metadata"]
        )

        with pytest.raises(ValidationError) as exc_info:
            redemption.clean()

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_blank_reference(self):
        redemption = PaymentLinkRedemptionFactory.build(reference="   ")

        with pytest.raises(ValidationError) as exc_info:
            redemption.clean()

        assert "reference" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        ("status", "timestamp_field"),
        [
            (PaymentLinkRedemption.Status.REDEEMED, "redeemed_at"),
            (PaymentLinkRedemption.Status.FAILED, "failed_at"),
            (PaymentLinkRedemption.Status.REVERSED, "reversed_at"),
            (PaymentLinkRedemption.Status.CANCELLED, "cancelled_at"),
        ],
    )
    def test_requires_timestamp_for_terminal_status(
        self,
        status,
        timestamp_field,
    ):
        redemption = PaymentLinkRedemptionFactory.build(
            status=status,
            redeemed_at=None,
            failed_at=None,
            reversed_at=None,
            cancelled_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            redemption.clean()

        assert timestamp_field in exc_info.value.message_dict

    def test_pending_redemption_does_not_require_terminal_timestamp(self):
        redemption = PaymentLinkRedemptionFactory.build(
            status=PaymentLinkRedemption.Status.PENDING,
            redeemed_at=None,
            failed_at=None,
            reversed_at=None,
            cancelled_at=None,
        )

        redemption.clean()

    def test_rejects_organization_mismatch_with_payment_link(self):
        redemption = PaymentLinkRedemptionFactory.build()
        redemption.organization_id = UUID(
            "00000000-0000-0000-0000-000000000001"
        )

        with pytest.raises(ValidationError) as exc_info:
            redemption.clean()

        assert "organization_id" in exc_info.value.message_dict

    def test_rejects_context_mismatch_with_payment_link(self):
        redemption = PaymentLinkRedemptionFactory.build()
        redemption.context_id = UUID(
            "00000000-0000-0000-0000-000000000002"
        )

        with pytest.raises(ValidationError) as exc_info:
            redemption.clean()

        assert "context_id" in exc_info.value.message_dict


class TestPaymentLinkRedemptionPaymentRelationship:
    def test_accepts_payment_matching_link_and_redemption(self):
        payment = PaymentLinkPaymentFactory()
        redemption = PaymentLinkRedemptionFactory(
            payment_link=payment.payment_link,
            payment=payment,
            organization_id=payment.organization_id,
            context_id=payment.context_id,
            amount=payment.amount,
            currency=payment.currency,
        )

        redemption.full_clean()

    def test_rejects_payment_from_another_payment_link(self):
        payment = PaymentLinkPaymentFactory()
        other_link = PaymentLinkFactory()

        redemption = PaymentLinkRedemptionFactory.build(
            payment_link=other_link,
            payment=payment,
            organization_id=other_link.organization_id,
            context_id=getattr(other_link, "context_id", None),
            amount=payment.amount,
            currency=payment.currency,
        )

        with pytest.raises(ValidationError) as exc_info:
            redemption.clean()

        assert "payment" in exc_info.value.message_dict

    def test_rejects_payment_organization_mismatch(self):
        payment = PaymentLinkPaymentFactory()
        redemption = PaymentLinkRedemptionFactory.build(
            payment_link=payment.payment_link,
            payment=payment,
            organization_id=UUID(
                "00000000-0000-0000-0000-000000000003"
            ),
            context_id=payment.context_id,
            amount=payment.amount,
            currency=payment.currency,
        )

        with pytest.raises(ValidationError) as exc_info:
            redemption.clean()

        assert "organization_id" in exc_info.value.message_dict

    def test_rejects_payment_context_mismatch(self):
        payment = PaymentLinkPaymentFactory()
        redemption = PaymentLinkRedemptionFactory.build(
            payment_link=payment.payment_link,
            payment=payment,
            organization_id=payment.organization_id,
            context_id=UUID("00000000-0000-0000-0000-000000000004"),
            amount=payment.amount,
            currency=payment.currency,
        )

        with pytest.raises(ValidationError) as exc_info:
            redemption.clean()

        assert "context_id" in exc_info.value.message_dict

    def test_rejects_payment_currency_mismatch(self):
        payment = PaymentLinkPaymentFactory(currency="NGN")
        redemption = PaymentLinkRedemptionFactory.build(
            payment_link=payment.payment_link,
            payment=payment,
            organization_id=payment.organization_id,
            context_id=payment.context_id,
            amount=payment.amount,
            currency="USD",
        )

        with pytest.raises(ValidationError) as exc_info:
            redemption.clean()

        assert "currency" in exc_info.value.message_dict

    def test_rejects_redemption_amount_greater_than_payment(self):
        payment = PaymentLinkPaymentFactory(amount=Decimal("100.00"))
        redemption = PaymentLinkRedemptionFactory.build(
            payment_link=payment.payment_link,
            payment=payment,
            organization_id=payment.organization_id,
            context_id=payment.context_id,
            amount=Decimal("150.00"),
            currency=payment.currency,
        )

        with pytest.raises(ValidationError) as exc_info:
            redemption.clean()

        assert "amount" in exc_info.value.message_dict

    def test_accepts_redemption_amount_equal_to_payment_amount(self):
        payment = PaymentLinkPaymentFactory(amount=Decimal("100.00"))
        redemption = PaymentLinkRedemptionFactory(
            payment_link=payment.payment_link,
            payment=payment,
            organization_id=payment.organization_id,
            context_id=payment.context_id,
            amount=payment.amount,
            currency=payment.currency,
        )

        redemption.full_clean()

    def test_accepts_redemption_amount_less_than_payment_amount(self):
        payment = PaymentLinkPaymentFactory(amount=Decimal("100.00"))
        redemption = PaymentLinkRedemptionFactory(
            payment_link=payment.payment_link,
            payment=payment,
            organization_id=payment.organization_id,
            context_id=payment.context_id,
            amount=Decimal("50.00"),
            currency=payment.currency,
        )

        redemption.full_clean()


class TestPaymentLinkRedemptionDatabaseConstraints:
    def test_reference_must_be_unique(self):
        PaymentLinkRedemptionFactory(reference="PLR-DUPLICATE-001")

        with pytest.raises(ValidationError):
            duplicate = PaymentLinkRedemptionFactory.build(
                reference="PLR-DUPLICATE-001"
            )
            duplicate.full_clean()

    def test_database_rejects_duplicate_reference(self):
        PaymentLinkRedemptionFactory(reference="PLR-DUPLICATE-DB-001")

        duplicate = PaymentLinkRedemptionFactory.build(
            reference="PLR-DUPLICATE-DB-001"
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                duplicate.save(force_insert=True)

    def test_idempotency_key_is_unique_per_organization(self):
        first = PaymentLinkRedemptionFactory(
            idempotency_key="same-redemption-key"
        )

        duplicate = PaymentLinkRedemptionFactory.build(
            payment_link=first.payment_link,
            organization_id=first.organization_id,
            context_id=first.context_id,
            idempotency_key="same-redemption-key",
        )

        with pytest.raises(ValidationError):
            duplicate.full_clean()

    def test_same_idempotency_key_is_allowed_for_different_organizations(self):
        first = PaymentLinkRedemptionFactory(
            idempotency_key="shared-redemption-key"
        )
        second_link = PaymentLinkFactory()
        second_organization_id = second_link.organization_id

        if second_organization_id == first.organization_id:
            second_link = PaymentLinkFactory()
            second_organization_id = second_link.organization_id

        second = PaymentLinkRedemptionFactory(
            payment_link=second_link,
            organization_id=second_organization_id,
            context_id=getattr(second_link, "context_id", None),
            idempotency_key="shared-redemption-key",
        )

        assert first.organization_id != second.organization_id
        assert first.idempotency_key == second.idempotency_key

    def test_empty_idempotency_keys_can_be_reused(self):
        first = PaymentLinkRedemptionFactory(idempotency_key="")
        second = PaymentLinkRedemptionFactory(
            payment_link=first.payment_link,
            organization_id=first.organization_id,
            context_id=first.context_id,
            idempotency_key="",
        )

        assert first.idempotency_key == second.idempotency_key

    def test_database_rejects_zero_amount(self):
        redemption = PaymentLinkRedemptionFactory.build(
            amount=Decimal("0.00")
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                redemption.save(force_insert=True)

    def test_database_rejects_zero_quantity(self):
        redemption = PaymentLinkRedemptionFactory.build(quantity=0)

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                redemption.save(force_insert=True)


class TestPaymentLinkRedemptionProperties:
    def test_pending_properties(self):
        redemption = PaymentLinkRedemptionFactory()

        assert redemption.is_pending is True
        assert redemption.is_active is True
        assert redemption.is_redeemed is False
        assert redemption.is_successful is False
        assert redemption.is_failed is False
        assert redemption.is_reversed is False
        assert redemption.is_cancelled is False
        assert redemption.is_terminal is False
        assert redemption.is_reversible is False

    def test_redeemed_properties(self):
        redemption = PaymentLinkRedemptionFactory(redeemed=True)

        assert redemption.is_pending is False
        assert redemption.is_active is False
        assert redemption.is_redeemed is True
        assert redemption.is_successful is True
        assert redemption.is_terminal is True
        assert redemption.is_reversible is True

    def test_failed_properties(self):
        redemption = PaymentLinkRedemptionFactory(failed=True)

        assert redemption.is_failed is True
        assert redemption.is_terminal is True
        assert redemption.is_reversible is False

    def test_reversed_properties(self):
        redemption = PaymentLinkRedemptionFactory(reversed=True)

        assert redemption.is_reversed is True
        assert redemption.is_terminal is True
        assert redemption.is_reversible is False

    def test_cancelled_properties(self):
        redemption = PaymentLinkRedemptionFactory(cancelled=True)

        assert redemption.is_cancelled is True
        assert redemption.is_terminal is True
        assert redemption.is_reversible is False


class TestPaymentLinkRedemptionModelMetadata:
    def test_payment_link_relationship_configuration(self):
        field = PaymentLinkRedemption._meta.get_field("payment_link")

        assert field.remote_field.model._meta.label == "payment_links.PaymentLink"
        assert field.remote_field.on_delete.__name__ == "PROTECT"
        assert field.remote_field.related_name == "redemptions"
        assert field.null is False

    def test_payment_relationship_configuration(self):
        field = PaymentLinkRedemption._meta.get_field("payment")

        assert (
            field.remote_field.model._meta.label
            == "payment_links.PaymentLinkPayment"
        )
        assert field.remote_field.on_delete.__name__ == "PROTECT"
        assert field.remote_field.related_name == "redemptions"
        assert field.null is True
        assert field.blank is True

    def test_uuid_primary_key_configuration(self):
        field = PaymentLinkRedemption._meta.pk

        assert field.name == "id"
        assert field.get_internal_type() == "UUIDField"
        assert field.editable is False

    def test_expected_indexes_are_declared(self):
        index_names = {
            index.name for index in PaymentLinkRedemption._meta.indexes
        }

        assert {
            "plred_link_status_idx",
            "plred_org_created_idx",
            "plred_status_created_idx",
            "plred_payment_status_idx",
            "plred_email_created_idx",
            "plred_currency_status_idx",
            "plred_beneficiary_status_idx",
        }.issubset(index_names)

    def test_expected_constraints_are_declared(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentLinkRedemption._meta.constraints
        }

        assert {
            "plred_amount_positive",
            "plred_quantity_positive",
            "plred_org_idempotency_uniq",
        }.issubset(constraint_names)

    def test_timestamp_fields_are_configured(self):
        assert PaymentLinkRedemption._meta.get_field(
            "created_at"
        ).auto_now_add is True
        assert PaymentLinkRedemption._meta.get_field(
            "updated_at"
        ).auto_now is True

    def test_redemption_timestamp_is_indexed(self):
        assert PaymentLinkRedemption._meta.get_field(
            "redeemed_at"
        ).db_index is True

    def test_status_choices_match_supported_lifecycle(self):
        assert set(PaymentLinkRedemption.Status.values) == {
            "pending",
            "redeemed",
            "failed",
            "reversed",
            "cancelled",
        }

    def test_terminal_status_factory_timestamps_are_populated(self):
        redemptions = (
            PaymentLinkRedemptionFactory(redeemed=True),
            PaymentLinkRedemptionFactory(failed=True),
            PaymentLinkRedemptionFactory(reversed=True),
            PaymentLinkRedemptionFactory(cancelled=True),
        )

        for redemption in redemptions:
            assert redemption.redeemed_at or redemption.status != (
                PaymentLinkRedemption.Status.REDEEMED
            )
            assert redemption.failed_at or redemption.status != (
                PaymentLinkRedemption.Status.FAILED
            )
            assert redemption.reversed_at or redemption.status != (
                PaymentLinkRedemption.Status.REVERSED
            )
            assert redemption.cancelled_at or redemption.status != (
                PaymentLinkRedemption.Status.CANCELLED
            )

    def test_model_validation_does_not_require_created_or_updated_values(self):
        redemption = PaymentLinkRedemptionFactory.build()

        redemption.created_at = None
        redemption.updated_at = None

        redemption.full_clean()

    def test_factory_uses_current_time_for_terminal_timestamps(self):
        before = timezone.now()
        redemption = PaymentLinkRedemptionFactory(redeemed=True)
        after = timezone.now()

        assert before <= redemption.redeemed_at <= after