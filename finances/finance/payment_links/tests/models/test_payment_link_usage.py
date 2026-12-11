from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_links.models.usage.payment_link_usage import (
    PaymentLinkUsage,
)
from core.finance.payment_links.tests.factories.payment_link_usage_factory import (
    PaymentLinkUsageFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentLinkUsageFactory:
    def test_factory_creates_valid_global_usage_record(self):
        usage = PaymentLinkUsageFactory()

        assert usage.pk is not None
        assert usage.payment_link_id is not None
        assert usage.organization_id == usage.payment_link.organization_id
        assert usage.context_id == usage.payment_link.context_id
        assert usage.scope == PaymentLinkUsage.Scope.GLOBAL
        assert usage.scope_reference == ""
        assert usage.status == PaymentLinkUsage.Status.ACTIVE
        assert usage.currency == "NGN"
        assert usage.usage_count == 0
        assert usage.used_quantity == 0
        assert usage.used_amount == Decimal("0.00")
        assert usage.metadata == {}

    def test_factory_customer_scope_trait(self):
        usage = PaymentLinkUsageFactory(customer_scope=True)

        assert usage.scope == PaymentLinkUsage.Scope.CUSTOMER
        assert usage.scope_reference.startswith("customer-")
        usage.full_clean()

    def test_factory_beneficiary_scope_trait(self):
        usage = PaymentLinkUsageFactory(beneficiary_scope=True)

        assert usage.scope == PaymentLinkUsage.Scope.BENEFICIARY
        assert usage.scope_reference.startswith("beneficiary-")
        usage.full_clean()

    @pytest.mark.parametrize(
        ("trait", "expected_status"),
        [
            ("active", PaymentLinkUsage.Status.ACTIVE),
            ("exhausted", PaymentLinkUsage.Status.EXHAUSTED),
            ("inactive", PaymentLinkUsage.Status.INACTIVE),
        ],
    )
    def test_factory_status_traits(self, trait, expected_status):
        usage = PaymentLinkUsageFactory(**{trait: True})

        assert usage.status == expected_status
        if expected_status == PaymentLinkUsage.Status.EXHAUSTED:
            assert usage.exhausted_at is not None
        else:
            assert usage.exhausted_at is None
        usage.full_clean()

    def test_factory_with_usage_trait(self):
        usage = PaymentLinkUsageFactory(with_usage=True)

        assert usage.usage_count == 1
        assert usage.used_quantity == 1
        assert usage.used_amount == Decimal("100.00")
        assert usage.first_used_at is not None
        assert usage.last_used_at is not None
        usage.full_clean()

    def test_factory_limit_traits(self):
        usage = PaymentLinkUsageFactory(
            with_usage_limit=True,
            with_quantity_limit=True,
            with_amount_limit=True,
        )

        assert usage.usage_limit == 10
        assert usage.quantity_limit == 20
        assert usage.amount_limit == Decimal("1000.00")
        usage.full_clean()


class TestPaymentLinkUsageModel:
    def test_creates_and_persists_valid_usage_record(self):
        usage = PaymentLinkUsageFactory()

        usage.refresh_from_db()

        assert usage.pk is not None
        assert usage.payment_link_id is not None
        assert usage.scope == PaymentLinkUsage.Scope.GLOBAL
        assert usage.status == PaymentLinkUsage.Status.ACTIVE

    def test_string_representation_for_global_scope(self):
        usage = PaymentLinkUsageFactory()

        assert str(usage) == (
            f"{usage.payment_link_id} - global - all"
        )

    def test_string_representation_for_customer_scope(self):
        usage = PaymentLinkUsageFactory(customer_scope=True)

        assert str(usage) == (
            f"{usage.payment_link_id} - customer - "
            f"{usage.scope_reference}"
        )

    def test_string_representation_for_beneficiary_scope(self):
        usage = PaymentLinkUsageFactory(beneficiary_scope=True)

        assert str(usage) == (
            f"{usage.payment_link_id} - beneficiary - "
            f"{usage.scope_reference}"
        )

    def test_uuid_primary_key_is_generated(self):
        usage = PaymentLinkUsageFactory()

        assert usage.pk is not None
        assert len(str(usage.pk)) == 36

    def test_default_values(self):
        usage = PaymentLinkUsageFactory()

        assert usage.scope == PaymentLinkUsage.Scope.GLOBAL
        assert usage.status == PaymentLinkUsage.Status.ACTIVE
        assert usage.scope_reference == ""
        assert usage.usage_count == 0
        assert usage.used_quantity == 0
        assert usage.used_amount == Decimal("0.00")
        assert usage.usage_limit is None
        assert usage.quantity_limit is None
        assert usage.amount_limit is None
        assert usage.metadata == {}

    @pytest.mark.parametrize(
        "currency",
        ["NGN", "USD", "EUR", "GBP"],
    )
    def test_accepts_valid_uppercase_currency_codes(self, currency):
        usage = PaymentLinkUsageFactory.build(currency=currency)

        usage.full_clean()

    @pytest.mark.parametrize(
        "currency",
        ["ngn", "US", "USDD", "12A", "N G"],
    )
    def test_rejects_invalid_currency_codes(self, currency):
        usage = PaymentLinkUsageFactory.build(currency=currency)

        with pytest.raises(ValidationError) as exc_info:
            usage.full_clean()

        assert "currency" in exc_info.value.message_dict

    def test_rejects_global_scope_with_scope_reference(self):
        usage = PaymentLinkUsageFactory.build(
            scope=PaymentLinkUsage.Scope.GLOBAL,
            scope_reference="customer-123",
        )

        with pytest.raises(ValidationError) as exc_info:
            usage.full_clean()

        assert "scope_reference" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "scope",
        [
            PaymentLinkUsage.Scope.CUSTOMER,
            PaymentLinkUsage.Scope.BENEFICIARY,
        ],
    )
    def test_rejects_scoped_usage_without_reference(self, scope):
        usage = PaymentLinkUsageFactory.build(
            scope=scope,
            scope_reference="",
        )

        with pytest.raises(ValidationError) as exc_info:
            usage.full_clean()

        assert "scope_reference" in exc_info.value.message_dict

    def test_accepts_customer_scope_with_reference(self):
        usage = PaymentLinkUsageFactory.build(
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="customer-123",
        )

        usage.full_clean()

    def test_accepts_beneficiary_scope_with_reference(self):
        usage = PaymentLinkUsageFactory.build(
            scope=PaymentLinkUsage.Scope.BENEFICIARY,
            scope_reference="beneficiary-123",
        )

        usage.full_clean()

    def test_rejects_unsupported_scope(self):
        usage = PaymentLinkUsageFactory.build(scope="unsupported")

        with pytest.raises(ValidationError) as exc_info:
            usage.full_clean()

        assert "scope" in exc_info.value.message_dict

    def test_rejects_unsupported_status(self):
        usage = PaymentLinkUsageFactory.build(status="unsupported")

        with pytest.raises(ValidationError) as exc_info:
            usage.full_clean()

        assert "status" in exc_info.value.message_dict

    def test_rejects_organization_mismatch_with_payment_link(self):
        usage = PaymentLinkUsageFactory.build()
        usage.organization_id = PaymentLinkUsageFactory().organization_id

        with pytest.raises(ValidationError) as exc_info:
            usage.full_clean()

        assert "organization_id" in exc_info.value.message_dict

    def test_rejects_context_mismatch_with_payment_link(self):
        usage = PaymentLinkUsageFactory.build()
        usage.context_id = PaymentLinkUsageFactory().context_id

        if usage.context_id == usage.payment_link.context_id:
            usage.context_id = PaymentLinkUsageFactory().payment_link.context_id

        if usage.context_id == usage.payment_link.context_id:
            pytest.skip("The related payment links do not have distinct contexts.")

        with pytest.raises(ValidationError) as exc_info:
            usage.full_clean()

        assert "context_id" in exc_info.value.message_dict

    def test_accepts_usage_period_with_start_before_end(self):
        now = timezone.now()
        usage = PaymentLinkUsageFactory.build(
            period_start=now,
            period_end=now + timedelta(days=1),
        )

        usage.full_clean()

    def test_rejects_usage_period_with_end_before_start(self):
        now = timezone.now()
        usage = PaymentLinkUsageFactory.build(
            period_start=now,
            period_end=now - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            usage.full_clean()

        assert "period_end" in exc_info.value.message_dict

    def test_rejects_usage_period_with_equal_start_and_end(self):
        now = timezone.now()
        usage = PaymentLinkUsageFactory.build(
            period_start=now,
            period_end=now,
        )

        with pytest.raises(ValidationError) as exc_info:
            usage.full_clean()

        assert "period_end" in exc_info.value.message_dict

    def test_allows_open_ended_usage_period(self):
        usage = PaymentLinkUsageFactory.build(
            period_start=timezone.now(),
            period_end=None,
        )

        usage.full_clean()

    def test_rejects_last_used_timestamp_before_first_used_timestamp(self):
        now = timezone.now()
        usage = PaymentLinkUsageFactory.build(
            usage_count=1,
            first_used_at=now,
            last_used_at=now - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            usage.full_clean()

        assert "last_used_at" in exc_info.value.message_dict

    def test_rejects_usage_timestamps_when_usage_count_is_zero(self):
        usage = PaymentLinkUsageFactory.build(
            usage_count=0,
            first_used_at=timezone.now(),
            last_used_at=timezone.now(),
        )

        with pytest.raises(ValidationError) as exc_info:
            usage.full_clean()

        assert "usage_count" in exc_info.value.message_dict

    def test_requires_both_usage_timestamps_when_usage_exists(self):
        usage = PaymentLinkUsageFactory.build(
            usage_count=1,
            first_used_at=timezone.now(),
            last_used_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            usage.full_clean()

        assert "usage_count" in exc_info.value.message_dict

    def test_accepts_usage_with_both_timestamps(self):
        now = timezone.now()
        usage = PaymentLinkUsageFactory.build(
            usage_count=1,
            first_used_at=now,
            last_used_at=now,
        )

        usage.full_clean()

    def test_rejects_usage_count_above_usage_limit(self):
        usage = PaymentLinkUsageFactory.build(
            usage_count=6,
            usage_limit=5,
            first_used_at=timezone.now(),
            last_used_at=timezone.now(),
        )

        with pytest.raises(ValidationError) as exc_info:
            usage.full_clean()

        assert "usage_count" in exc_info.value.message_dict

    def test_rejects_zero_usage_limit(self):
        usage = PaymentLinkUsageFactory.build(usage_limit=0)

        with pytest.raises(ValidationError) as exc_info:
            usage.full_clean()

        assert "usage_limit" in exc_info.value.message_dict

    def test_rejects_used_quantity_above_quantity_limit(self):
        usage = PaymentLinkUsageFactory.build(
            used_quantity=11,
            quantity_limit=10,
        )

        with pytest.raises(ValidationError) as exc_info:
            usage.full_clean()

        assert "used_quantity" in exc_info.value.message_dict

    def test_rejects_zero_quantity_limit(self):
        usage = PaymentLinkUsageFactory.build(quantity_limit=0)

        with pytest.raises(ValidationError) as exc_info:
            usage.full_clean()

        assert "quantity_limit" in exc_info.value.message_dict

    def test_rejects_used_amount_above_amount_limit(self):
        usage = PaymentLinkUsageFactory.build(
            used_amount=Decimal("101.00"),
            amount_limit=Decimal("100.00"),
        )

        with pytest.raises(ValidationError) as exc_info:
            usage.full_clean()

        assert "used_amount" in exc_info.value.message_dict

    def test_rejects_zero_amount_limit(self):
        usage = PaymentLinkUsageFactory.build(
            amount_limit=Decimal("0.00"),
        )

        with pytest.raises(ValidationError) as exc_info:
            usage.full_clean()

        assert "amount_limit" in exc_info.value.message_dict

    def test_rejects_negative_used_amount(self):
        usage = PaymentLinkUsageFactory.build(
            used_amount=Decimal("-1.00"),
        )

        with pytest.raises(ValidationError) as exc_info:
            usage.full_clean()

        assert "used_amount" in exc_info.value.message_dict

    def test_rejects_non_finite_used_amount(self):
        usage = PaymentLinkUsageFactory.build(
            used_amount=Decimal("NaN"),
        )

        with pytest.raises(ValidationError) as exc_info:
            usage.full_clean()

        assert "used_amount" in exc_info.value.message_dict

    def test_rejects_non_finite_amount_limit(self):
        usage = PaymentLinkUsageFactory.build(
            amount_limit=Decimal("Infinity"),
        )

        with pytest.raises(ValidationError) as exc_info:
            usage.full_clean()

        assert "amount_limit" in exc_info.value.message_dict

    def test_rejects_exhausted_status_without_exhausted_timestamp(self):
        usage = PaymentLinkUsageFactory.build(
            status=PaymentLinkUsage.Status.EXHAUSTED,
            exhausted_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            usage.full_clean()

        assert "exhausted_at" in exc_info.value.message_dict

    def test_rejects_exhausted_timestamp_for_active_status(self):
        usage = PaymentLinkUsageFactory.build(
            status=PaymentLinkUsage.Status.ACTIVE,
            exhausted_at=timezone.now(),
        )

        with pytest.raises(ValidationError) as exc_info:
            usage.full_clean()

        assert "status" in exc_info.value.message_dict

    def test_rejects_exhausted_timestamp_for_inactive_status(self):
        usage = PaymentLinkUsageFactory.build(
            status=PaymentLinkUsage.Status.INACTIVE,
            exhausted_at=timezone.now(),
        )

        with pytest.raises(ValidationError) as exc_info:
            usage.full_clean()

        assert "status" in exc_info.value.message_dict

    def test_rejects_non_dictionary_metadata(self):
        usage = PaymentLinkUsageFactory.build(metadata=["invalid"])

        with pytest.raises(ValidationError) as exc_info:
            usage.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_accepts_valid_metadata(self):
        usage = PaymentLinkUsageFactory.build(
            metadata={"source": "checkout", "campaign_id": "campaign-1"},
        )

        usage.full_clean()

    def test_database_rejects_negative_used_amount(self):
        usage = PaymentLinkUsageFactory.build(
            used_amount=Decimal("-1.00"),
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                usage.save(force_insert=True)

    def test_database_rejects_zero_usage_limit(self):
        usage = PaymentLinkUsageFactory.build(usage_limit=0)

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                usage.save(force_insert=True)

    def test_database_rejects_zero_quantity_limit(self):
        usage = PaymentLinkUsageFactory.build(quantity_limit=0)

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                usage.save(force_insert=True)

    def test_database_rejects_zero_amount_limit(self):
        usage = PaymentLinkUsageFactory.build(
            amount_limit=Decimal("0.00"),
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                usage.save(force_insert=True)

    def test_database_rejects_invalid_period(self):
        now = timezone.now()
        usage = PaymentLinkUsageFactory.build(
            period_start=now,
            period_end=now - timedelta(seconds=1),
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                usage.save(force_insert=True)

    def test_database_rejects_global_scope_reference(self):
        usage = PaymentLinkUsageFactory.build(
            scope=PaymentLinkUsage.Scope.GLOBAL,
            scope_reference="unexpected-reference",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                usage.save(force_insert=True)

    def test_database_rejects_customer_scope_without_reference(self):
        usage = PaymentLinkUsageFactory.build(
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference="",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                usage.save(force_insert=True)

    def test_unique_bucket_period_constraint(self):
        usage = PaymentLinkUsageFactory()
        duplicate = PaymentLinkUsageFactory.build(
            payment_link=usage.payment_link,
            organization_id=usage.organization_id,
            context_id=usage.context_id,
            scope=usage.scope,
            scope_reference=usage.scope_reference,
            period_start=usage.period_start,
            period_end=usage.period_end,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                duplicate.save(force_insert=True)

    def test_same_scope_can_have_different_periods(self):
        usage = PaymentLinkUsageFactory()
        different_period = PaymentLinkUsageFactory(
            payment_link=usage.payment_link,
            organization_id=usage.organization_id,
            context_id=usage.context_id,
            scope=usage.scope,
            scope_reference=usage.scope_reference,
            period_start=timezone.now(),
            period_end=timezone.now() + timedelta(days=1),
        )

        assert different_period.pk is not None
        assert different_period.payment_link_id == usage.payment_link_id

    def test_same_scope_reference_can_exist_for_different_payment_links(self):
        first = PaymentLinkUsageFactory(customer_scope=True)
        second_link = PaymentLinkUsageFactory().payment_link

        second = PaymentLinkUsageFactory(
            payment_link=second_link,
            organization_id=second_link.organization_id,
            context_id=second_link.context_id,
            scope=PaymentLinkUsage.Scope.CUSTOMER,
            scope_reference=first.scope_reference,
            period_start=first.period_start,
            period_end=first.period_end,
        )

        assert second.payment_link_id != first.payment_link_id

    def test_created_and_updated_timestamps_are_populated(self):
        usage = PaymentLinkUsageFactory()

        assert usage.created_at is not None
        assert usage.updated_at is not None

    def test_updated_at_changes_after_save(self):
        usage = PaymentLinkUsageFactory()
        original_updated_at = usage.updated_at

        usage.metadata = {"updated": True}
        usage.save(update_fields=["metadata", "updated_at"])
        usage.refresh_from_db()

        assert usage.updated_at >= original_updated_at


class TestPaymentLinkUsageProperties:
    def test_is_active_for_active_status(self):
        usage = PaymentLinkUsageFactory(active=True)

        assert usage.is_active is True
        assert usage.is_exhausted is False
        assert usage.is_inactive is False

    def test_is_exhausted_for_exhausted_status(self):
        usage = PaymentLinkUsageFactory(exhausted=True)

        assert usage.is_exhausted is True
        assert usage.is_active is False
        assert usage.is_inactive is False

    def test_is_inactive_for_inactive_status(self):
        usage = PaymentLinkUsageFactory(inactive=True)

        assert usage.is_inactive is True
        assert usage.is_active is False
        assert usage.is_exhausted is False

    def test_limit_presence_properties(self):
        usage = PaymentLinkUsageFactory(
            with_usage_limit=True,
            with_quantity_limit=True,
            with_amount_limit=True,
        )

        assert usage.has_usage_limit is True
        assert usage.has_quantity_limit is True
        assert usage.has_amount_limit is True

    def test_limit_presence_properties_when_unlimited(self):
        usage = PaymentLinkUsageFactory()

        assert usage.has_usage_limit is False
        assert usage.has_quantity_limit is False
        assert usage.has_amount_limit is False

    def test_remaining_usage_count(self):
        usage = PaymentLinkUsageFactory(
            usage_count=3,
            usage_limit=10,
        )

        assert usage.remaining_usage_count == 7

    def test_remaining_quantity(self):
        usage = PaymentLinkUsageFactory(
            used_quantity=4,
            quantity_limit=12,
        )

        assert usage.remaining_quantity == 8

    def test_remaining_amount(self):
        usage = PaymentLinkUsageFactory(
            used_amount=Decimal("25.50"),
            amount_limit=Decimal("100.00"),
        )

        assert usage.remaining_amount == Decimal("74.50")

    def test_remaining_usage_count_is_none_without_limit(self):
        usage = PaymentLinkUsageFactory(usage_limit=None)

        assert usage.remaining_usage_count is None

    def test_remaining_quantity_is_none_without_limit(self):
        usage = PaymentLinkUsageFactory(quantity_limit=None)

        assert usage.remaining_quantity is None

    def test_remaining_amount_is_none_without_limit(self):
        usage = PaymentLinkUsageFactory(amount_limit=None)

        assert usage.remaining_amount is None

    def test_remaining_usage_count_never_goes_below_zero(self):
        usage = PaymentLinkUsageFactory(
            usage_count=5,
            usage_limit=5,
        )

        assert usage.remaining_usage_count == 0

    def test_remaining_quantity_never_goes_below_zero(self):
        usage = PaymentLinkUsageFactory(
            used_quantity=10,
            quantity_limit=10,
        )

        assert usage.remaining_quantity == 0

    def test_remaining_amount_never_goes_below_zero(self):
        usage = PaymentLinkUsageFactory(
            used_amount=Decimal("100.00"),
            amount_limit=Decimal("100.00"),
        )

        assert usage.remaining_amount == Decimal("0.00")

    def test_usage_limit_reached(self):
        usage = PaymentLinkUsageFactory(
            usage_count=5,
            usage_limit=5,
        )

        assert usage.usage_limit_reached is True

    def test_usage_limit_not_reached(self):
        usage = PaymentLinkUsageFactory(
            usage_count=4,
            usage_limit=5,
        )

        assert usage.usage_limit_reached is False

    def test_quantity_limit_reached(self):
        usage = PaymentLinkUsageFactory(
            used_quantity=10,
            quantity_limit=10,
        )

        assert usage.quantity_limit_reached is True

    def test_quantity_limit_not_reached(self):
        usage = PaymentLinkUsageFactory(
            used_quantity=9,
            quantity_limit=10,
        )

        assert usage.quantity_limit_reached is False

    def test_amount_limit_reached(self):
        usage = PaymentLinkUsageFactory(
            used_amount=Decimal("100.00"),
            amount_limit=Decimal("100.00"),
        )

        assert usage.amount_limit_reached is True

    def test_amount_limit_not_reached(self):
        usage = PaymentLinkUsageFactory(
            used_amount=Decimal("99.99"),
            amount_limit=Decimal("100.00"),
        )

        assert usage.amount_limit_reached is False

    @pytest.mark.parametrize(
        "limits",
        [
            {"usage_count": 5, "usage_limit": 5},
            {"used_quantity": 10, "quantity_limit": 10},
            {
                "used_amount": Decimal("100.00"),
                "amount_limit": Decimal("100.00"),
            },
        ],
    )
    def test_is_limit_reached_when_any_limit_is_reached(self, limits):
        usage = PaymentLinkUsageFactory(**limits)

        assert usage.is_limit_reached is True

    def test_is_limit_reached_when_no_limit_is_reached(self):
        usage = PaymentLinkUsageFactory(
            usage_count=1,
            usage_limit=5,
            used_quantity=2,
            quantity_limit=10,
            used_amount=Decimal("20.00"),
            amount_limit=Decimal("100.00"),
            first_used_at=timezone.now(),
            last_used_at=timezone.now(),
        )

        assert usage.is_limit_reached is False

    def test_is_limit_reached_when_no_limits_are_configured(self):
        usage = PaymentLinkUsageFactory()

        assert usage.is_limit_reached is False

    def test_is_within_period_without_period_boundaries(self):
        usage = PaymentLinkUsageFactory(
            period_start=None,
            period_end=None,
        )

        assert usage.is_within_period is True

    def test_is_within_period_with_current_period(self):
        usage = PaymentLinkUsageFactory(
            period_start=timezone.now() - timedelta(days=1),
            period_end=timezone.now() + timedelta(days=1),
        )

        assert usage.is_within_period is True

    def test_is_not_within_period_before_period_start(self):
        usage = PaymentLinkUsageFactory(
            period_start=timezone.now() + timedelta(days=1),
            period_end=timezone.now() + timedelta(days=2),
        )

        assert usage.is_within_period is False

    def test_is_not_within_period_at_or_after_period_end(self):
        usage = PaymentLinkUsageFactory(
            period_start=timezone.now() - timedelta(days=2),
            period_end=timezone.now() - timedelta(seconds=1),
        )

        assert usage.is_within_period is False

    def test_is_usable_for_active_unlimited_usage(self):
        usage = PaymentLinkUsageFactory(active=True)

        assert usage.is_usable is True

    def test_is_not_usable_when_inactive(self):
        usage = PaymentLinkUsageFactory(inactive=True)

        assert usage.is_usable is False

    def test_is_not_usable_when_exhausted(self):
        usage = PaymentLinkUsageFactory(exhausted=True)

        assert usage.is_usable is False

    def test_is_not_usable_when_usage_limit_is_reached(self):
        usage = PaymentLinkUsageFactory(usage_limit_reached=True)

        assert usage.is_usable is False

    def test_is_not_usable_when_quantity_limit_is_reached(self):
        usage = PaymentLinkUsageFactory(quantity_limit_reached=True)

        assert usage.is_usable is False

    def test_is_not_usable_when_amount_limit_is_reached(self):
        usage = PaymentLinkUsageFactory(amount_limit_reached=True)

        assert usage.is_usable is False

    def test_is_not_usable_outside_period(self):
        usage = PaymentLinkUsageFactory(expired_period=True)

        assert usage.is_usable is False

    def test_is_not_usable_before_period_starts(self):
        usage = PaymentLinkUsageFactory(future_period=True)

        assert usage.is_usable is False


class TestPaymentLinkUsageModelMetadata:
    def test_metadata_is_independent_between_instances(self):
        first = PaymentLinkUsageFactory()
        second = PaymentLinkUsageFactory()

        first.metadata["key"] = "value"
        first.save(update_fields=["metadata"])

        second.refresh_from_db()

        assert second.metadata == {}

    def test_metadata_persists_after_refresh(self):
        usage = PaymentLinkUsageFactory(
            metadata={"source": "api", "request_id": "request-123"},
        )

        usage.refresh_from_db()

        assert usage.metadata == {
            "source": "api",
            "request_id": "request-123",
        }


class TestPaymentLinkUsageModelOrderingAndIndexes:
    def test_model_uses_expected_database_table(self):
        assert PaymentLinkUsage._meta.db_table == (
            "finance_payment_link_usage"
        )

    def test_model_default_ordering(self):
        assert PaymentLinkUsage._meta.ordering == ["-updated_at"]

    def test_model_has_expected_indexes(self):
        index_names = {
            index.name for index in PaymentLinkUsage._meta.indexes
        }

        assert index_names == {
            "plusage_link_scope_status_idx",
            "plusage_org_created_idx",
            "plusage_status_last_used_idx",
            "plusage_scope_ref_idx",
            "plusage_currency_status_idx",
            "plusage_period_idx",
        }

    def test_model_has_expected_constraints(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentLinkUsage._meta.constraints
        }

        assert constraint_names == {
            "plusage_used_amount_nonnegative",
            "plusage_usage_limit_positive",
            "plusage_quantity_limit_positive",
            "plusage_amount_limit_positive",
            "plusage_period_valid",
            "plusage_scope_reference_valid",
            "plusage_bucket_period_uniq",
        }