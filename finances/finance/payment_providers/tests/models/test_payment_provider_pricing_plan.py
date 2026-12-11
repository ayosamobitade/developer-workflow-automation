from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_pricing.payment_provider_fee import (
    PaymentProviderFee,
)
from core.finance.payment_providers.models.provider_pricing.payment_provider_pricing_plan import (
    PaymentProviderPricingPlan,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_pricing_plan_factory import (
    PaymentProviderPricingPlanFactory,
)


@pytest.mark.django_db
class TestPaymentProviderPricingPlanFactory:
    def test_factory_creates_valid_plan(self):
        plan = PaymentProviderPricingPlanFactory()

        assert isinstance(plan, PaymentProviderPricingPlan)
        assert plan.pk is not None
        assert plan.provider_id is not None
        assert plan.name
        assert plan.code
        assert plan.plan_type == PaymentProviderPricingPlan.PlanType.STANDARD
        assert plan.status == PaymentProviderPricingPlan.Status.DRAFT
        assert plan.is_default is False
        assert plan.priority >= 0
        assert plan.metadata == {}

    def test_factory_uses_supplied_provider(self):
        provider = PaymentProviderFactory()

        plan = PaymentProviderPricingPlanFactory(provider=provider)

        assert plan.provider == provider
        assert plan.provider_id == provider.pk

    def test_factory_generates_unique_names_and_codes(self):
        provider = PaymentProviderFactory()

        first_plan = PaymentProviderPricingPlanFactory(provider=provider)
        second_plan = PaymentProviderPricingPlanFactory(provider=provider)

        assert first_plan.name != second_plan.name
        assert first_plan.code != second_plan.code

    def test_factory_can_create_active_plan(self):
        plan = PaymentProviderPricingPlanFactory(active=True)

        assert plan.status == PaymentProviderPricingPlan.Status.ACTIVE
        assert plan.is_currently_effective is True

    def test_factory_can_create_inactive_plan(self):
        plan = PaymentProviderPricingPlanFactory(inactive=True)

        assert plan.status == PaymentProviderPricingPlan.Status.INACTIVE
        assert plan.is_currently_effective is False

    def test_factory_can_create_archived_plan(self):
        plan = PaymentProviderPricingPlanFactory(archived=True)

        assert plan.status == PaymentProviderPricingPlan.Status.ARCHIVED
        assert plan.is_currently_effective is False

    def test_factory_can_create_default_plan(self):
        plan = PaymentProviderPricingPlanFactory(default=True)

        assert plan.status == PaymentProviderPricingPlan.Status.ACTIVE
        assert plan.is_default is True

    @pytest.mark.parametrize(
        "plan_type",
        PaymentProviderPricingPlan.PlanType.values,
    )
    def test_factory_can_create_each_plan_type(self, plan_type):
        plan = PaymentProviderPricingPlanFactory(plan_type=plan_type)

        assert plan.plan_type == plan_type

    def test_factory_can_create_plan_with_metadata(self):
        plan = PaymentProviderPricingPlanFactory(with_metadata=True)

        assert plan.metadata == {
            "source": "factory",
            "configuration": {
                "enabled": True,
                "environment": "test",
            },
        }

    def test_factory_can_create_plan_without_description(self):
        plan = PaymentProviderPricingPlanFactory(without_description=True)

        assert plan.description == ""

    def test_string_representation(self):
        plan = PaymentProviderPricingPlanFactory()

        assert str(plan) == f"{plan.provider.name} - {plan.name}"

    def test_factory_persists_created_and_updated_timestamps(self):
        plan = PaymentProviderPricingPlanFactory()

        assert plan.created_at is not None
        assert plan.updated_at is not None


@pytest.mark.django_db
class TestPaymentProviderPricingPlanValidation:
    def test_name_is_trimmed_on_save(self):
        plan = PaymentProviderPricingPlanFactory.build(
            name="  Standard Plan  ",
        )

        plan.save()

        assert plan.name == "Standard Plan"

    def test_code_is_trimmed_and_lowercased_on_save(self):
        plan = PaymentProviderPricingPlanFactory.build(
            code="  PREMIUM-PLAN  ",
        )

        plan.save()

        assert plan.code == "premium-plan"

    def test_empty_name_is_rejected(self):
        plan = PaymentProviderPricingPlanFactory.build(name="   ")

        with pytest.raises(ValidationError) as exc_info:
            plan.full_clean()

        assert "name" in exc_info.value.message_dict

    def test_empty_code_is_rejected(self):
        plan = PaymentProviderPricingPlanFactory.build(code="   ")

        with pytest.raises(ValidationError) as exc_info:
            plan.full_clean()

        assert "code" in exc_info.value.message_dict

    def test_invalid_plan_type_is_rejected(self):
        plan = PaymentProviderPricingPlanFactory.build(plan_type="INVALID")

        with pytest.raises(ValidationError) as exc_info:
            plan.full_clean()

        assert "plan_type" in exc_info.value.message_dict

    def test_invalid_status_is_rejected(self):
        plan = PaymentProviderPricingPlanFactory.build(status="INVALID")

        with pytest.raises(ValidationError) as exc_info:
            plan.full_clean()

        assert "status" in exc_info.value.message_dict

    def test_end_date_before_start_date_is_rejected(self):
        now = timezone.now()
        plan = PaymentProviderPricingPlanFactory.build(
            effective_from=now,
            effective_until=now - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            plan.full_clean()

        assert "effective_until" in exc_info.value.message_dict

    def test_default_plan_must_be_active(self):
        plan = PaymentProviderPricingPlanFactory.build(
            status=PaymentProviderPricingPlan.Status.DRAFT,
            is_default=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            plan.full_clean()

        assert "is_default" in exc_info.value.message_dict

    def test_expired_plan_cannot_be_active(self):
        plan = PaymentProviderPricingPlanFactory.build(
            status=PaymentProviderPricingPlan.Status.ACTIVE,
            effective_until=timezone.now() - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            plan.full_clean()

        assert "status" in exc_info.value.message_dict

    def test_none_metadata_is_normalized_to_empty_dictionary(self):
        plan = PaymentProviderPricingPlanFactory.build(metadata=None)

        plan.full_clean()

        assert plan.metadata == {}

    def test_non_dictionary_metadata_is_rejected(self):
        plan = PaymentProviderPricingPlanFactory.build(metadata=["invalid"])

        with pytest.raises(ValidationError) as exc_info:
            plan.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_valid_nested_metadata_is_accepted(self):
        metadata = {
            "source": "provider",
            "configuration": {
                "volume_discount": True,
                "minimum_transactions": 100,
            },
        }
        plan = PaymentProviderPricingPlanFactory.build(metadata=metadata)

        plan.full_clean()

        assert plan.metadata == metadata

    def test_save_runs_full_clean(self):
        plan = PaymentProviderPricingPlanFactory.build(name="   ")

        with pytest.raises(ValidationError):
            plan.save()

    def test_save_persists_normalized_values(self):
        plan = PaymentProviderPricingPlanFactory.build(
            name="  Enterprise Plan  ",
            code="  ENTERPRISE-PLAN  ",
        )

        plan.save()
        plan.refresh_from_db()

        assert plan.name == "Enterprise Plan"
        assert plan.code == "enterprise-plan"


@pytest.mark.django_db
class TestPaymentProviderPricingPlanConstraints:
    def test_provider_and_name_must_be_unique(self):
        existing_plan = PaymentProviderPricingPlanFactory()
        duplicate = PaymentProviderPricingPlanFactory.build(
            provider=existing_plan.provider,
            name=existing_plan.name,
        )

        with pytest.raises(ValidationError) as exc_info:
            duplicate.full_clean()

        assert "name" in exc_info.value.message_dict

    def test_provider_and_code_must_be_unique(self):
        existing_plan = PaymentProviderPricingPlanFactory()
        duplicate = PaymentProviderPricingPlanFactory.build(
            provider=existing_plan.provider,
            code=existing_plan.code,
        )

        with pytest.raises(ValidationError) as exc_info:
            duplicate.full_clean()

        assert "code" in exc_info.value.message_dict

    def test_same_name_is_allowed_for_different_providers(self):
        first_provider = PaymentProviderFactory()
        second_provider = PaymentProviderFactory()

        first_plan = PaymentProviderPricingPlanFactory(
            provider=first_provider,
            name="Standard Plan",
        )
        second_plan = PaymentProviderPricingPlanFactory(
            provider=second_provider,
            name="Standard Plan",
        )

        assert first_plan.name == second_plan.name

    def test_same_code_is_allowed_for_different_providers(self):
        first_provider = PaymentProviderFactory()
        second_provider = PaymentProviderFactory()

        first_plan = PaymentProviderPricingPlanFactory(
            provider=first_provider,
            code="standard-plan",
        )
        second_plan = PaymentProviderPricingPlanFactory(
            provider=second_provider,
            code="standard-plan",
        )

        assert first_plan.code == second_plan.code

    def test_only_one_active_default_plan_is_allowed_per_provider(self):
        provider = PaymentProviderFactory()
        PaymentProviderPricingPlanFactory(
            provider=provider,
            default=True,
        )
        duplicate = PaymentProviderPricingPlanFactory.build(
            provider=provider,
            default=True,
        )

        with pytest.raises(ValidationError):
            duplicate.full_clean()

    def test_multiple_non_default_active_plans_are_allowed(self):
        provider = PaymentProviderFactory()

        first_plan = PaymentProviderPricingPlanFactory(
            provider=provider,
            active=True,
        )
        second_plan = PaymentProviderPricingPlanFactory(
            provider=provider,
            active=True,
        )

        assert first_plan.pk is not None
        assert second_plan.pk is not None

    def test_inactive_default_flag_is_rejected_by_model_validation(self):
        plan = PaymentProviderPricingPlanFactory.build(
            status=PaymentProviderPricingPlan.Status.INACTIVE,
            is_default=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            plan.full_clean()

        assert "is_default" in exc_info.value.message_dict

    def test_database_rejects_duplicate_provider_and_name(self):
        existing_plan = PaymentProviderPricingPlanFactory()
        duplicate = PaymentProviderPricingPlan(
            provider=existing_plan.provider,
            name=existing_plan.name,
            code="different-code",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderPricingPlan.objects.bulk_create([duplicate])

    def test_database_rejects_duplicate_provider_and_code(self):
        existing_plan = PaymentProviderPricingPlanFactory()
        duplicate = PaymentProviderPricingPlan(
            provider=existing_plan.provider,
            name="Different Plan Name",
            code=existing_plan.code,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderPricingPlan.objects.bulk_create([duplicate])

    def test_database_rejects_second_active_default_plan(self):
        provider = PaymentProviderFactory()
        PaymentProviderPricingPlanFactory(
            provider=provider,
            default=True,
        )
        duplicate = PaymentProviderPricingPlan(
            provider=provider,
            name="Second Default Plan",
            code="second-default-plan",
            status=PaymentProviderPricingPlan.Status.ACTIVE,
            is_default=True,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderPricingPlan.objects.bulk_create([duplicate])

    def test_database_rejects_invalid_effective_date_range(self):
        now = timezone.now()
        invalid_plan = PaymentProviderPricingPlan(
            provider=PaymentProviderFactory(),
            name="Invalid Date Range Plan",
            code="invalid-date-range-plan",
            effective_from=now,
            effective_until=now - timedelta(days=1),
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderPricingPlan.objects.bulk_create([invalid_plan])


@pytest.mark.django_db
class TestPaymentProviderPricingPlanEffectivePeriod:
    def test_draft_plan_is_not_currently_effective(self):
        plan = PaymentProviderPricingPlanFactory(
            status=PaymentProviderPricingPlan.Status.DRAFT,
        )

        assert plan.is_currently_effective is False

    def test_inactive_plan_is_not_currently_effective(self):
        plan = PaymentProviderPricingPlanFactory(inactive=True)

        assert plan.is_currently_effective is False

    def test_archived_plan_is_not_currently_effective(self):
        plan = PaymentProviderPricingPlanFactory(archived=True)

        assert plan.is_currently_effective is False

    def test_active_plan_without_boundaries_is_effective(self):
        plan = PaymentProviderPricingPlanFactory(
            active=True,
            effective_from=None,
            effective_until=None,
        )

        assert plan.is_currently_effective is True

    def test_active_plan_with_past_start_date_is_effective(self):
        plan = PaymentProviderPricingPlanFactory(
            active=True,
            effective_from=timezone.now() - timedelta(days=1),
        )

        assert plan.is_currently_effective is True

    def test_active_plan_with_future_start_date_is_not_effective(self):
        plan = PaymentProviderPricingPlanFactory(
            active=True,
            effective_from=timezone.now() + timedelta(days=1),
        )

        assert plan.is_currently_effective is False

    def test_active_plan_with_future_end_date_is_effective(self):
        plan = PaymentProviderPricingPlanFactory(
            active=True,
            effective_until=timezone.now() + timedelta(days=1),
        )

        assert plan.is_currently_effective is True

    def test_inactive_plan_with_past_end_date_is_not_effective(self):
        plan = PaymentProviderPricingPlanFactory(
            status=PaymentProviderPricingPlan.Status.INACTIVE,
            effective_until=timezone.now() - timedelta(days=1),
        )

        assert plan.is_currently_effective is False

    def test_active_plan_with_past_end_date_is_not_effective(self):
        plan = PaymentProviderPricingPlanFactory(
            status=PaymentProviderPricingPlan.Status.INACTIVE,
            effective_until=timezone.now() - timedelta(days=1),
        )

        plan.status = PaymentProviderPricingPlan.Status.ACTIVE

        assert plan.is_currently_effective is False

    def test_active_plan_with_both_valid_boundaries_is_effective(self):
        now = timezone.now()
        plan = PaymentProviderPricingPlanFactory(
            active=True,
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )

        assert plan.is_currently_effective is True


@pytest.mark.django_db
class TestPaymentProviderPricingPlanFees:
    @staticmethod
    def create_fee(provider, name="Transaction Fee"):
        return PaymentProviderFee.objects.create(
            provider=provider,
            name=name,
            fee_type=PaymentProviderFee.FeeType.TRANSACTION,
            calculation_type=PaymentProviderFee.CalculationType.FIXED,
            application_type=PaymentProviderFee.ApplicationType.ALL,
            fixed_amount=Decimal("10.0000"),
            percentage=Decimal("0"),
            currency="NGN",
            is_active=True,
            metadata={},
        )

    def test_add_fee_assigns_fee_to_plan(self):
        plan = PaymentProviderPricingPlanFactory()
        fee = self.create_fee(plan.provider)

        plan.add_fee(fee)

        assert plan.fees.filter(pk=fee.pk).exists()

    def test_add_fee_accepts_multiple_fees_from_same_provider(self):
        plan = PaymentProviderPricingPlanFactory()
        first_fee = self.create_fee(plan.provider, "Transaction Fee")
        second_fee = self.create_fee(plan.provider, "Settlement Fee")

        plan.add_fee(first_fee)
        plan.add_fee(second_fee)

        assert set(plan.fees.values_list("pk", flat=True)) == {
            first_fee.pk,
            second_fee.pk,
        }

    def test_add_fee_rejects_fee_from_another_provider(self):
        plan = PaymentProviderPricingPlanFactory()
        fee = self.create_fee(PaymentProviderFactory())

        with pytest.raises(ValidationError) as exc_info:
            plan.add_fee(fee)

        assert "fees" in exc_info.value.message_dict
        assert not plan.fees.filter(pk=fee.pk).exists()

    def test_clean_fees_accepts_fees_owned_by_same_provider(self):
        plan = PaymentProviderPricingPlanFactory()
        fee = self.create_fee(plan.provider)
        plan.fees.add(fee)

        plan.clean_fees()

    def test_clean_fees_rejects_fees_owned_by_another_provider(self):
        plan = PaymentProviderPricingPlanFactory()
        fee = self.create_fee(PaymentProviderFactory())
        plan.fees.add(fee)

        with pytest.raises(ValidationError) as exc_info:
            plan.clean_fees()

        assert "fees" in exc_info.value.message_dict
        assert str(fee.pk) in exc_info.value.message_dict["fees"]

    def test_clean_fees_accepts_plan_without_fees(self):
        plan = PaymentProviderPricingPlanFactory()

        plan.clean_fees()

    def test_remove_fee_removes_fee_from_plan(self):
        plan = PaymentProviderPricingPlanFactory()
        fee = self.create_fee(plan.provider)
        plan.add_fee(fee)

        plan.remove_fee(fee)

        assert not plan.fees.filter(pk=fee.pk).exists()

    def test_remove_fee_does_not_delete_fee_record(self):
        plan = PaymentProviderPricingPlanFactory()
        fee = self.create_fee(plan.provider)
        plan.add_fee(fee)

        plan.remove_fee(fee)

        assert PaymentProviderFee.objects.filter(pk=fee.pk).exists()

    def test_unsaved_plan_cannot_validate_fees(self):
        plan = PaymentProviderPricingPlanFactory.build(
            provider=PaymentProviderFactory(),
        )

        with pytest.raises(ValidationError):
            plan.clean_fees()

    def test_unsaved_plan_cannot_add_fee(self):
        provider = PaymentProviderFactory()
        plan = PaymentProviderPricingPlanFactory.build(provider=provider)
        fee = self.create_fee(provider)

        with pytest.raises(ValidationError):
            plan.add_fee(fee)

    def test_unsaved_plan_cannot_remove_fee(self):
        provider = PaymentProviderFactory()
        plan = PaymentProviderPricingPlanFactory.build(provider=provider)
        fee = self.create_fee(provider)

        with pytest.raises(ValidationError):
            plan.remove_fee(fee)

    def test_clean_fees_requires_provider(self):
        plan = PaymentProviderPricingPlanFactory()
        plan.provider_id = None

        with pytest.raises(ValidationError) as exc_info:
            plan.clean_fees()

        assert "provider" in exc_info.value.message_dict

    def test_clean_fees_reports_all_invalid_fee_ids(self):
        plan = PaymentProviderPricingPlanFactory()
        first_fee = self.create_fee(
            PaymentProviderFactory(),
            name="First External Fee",
        )
        second_fee = self.create_fee(
            PaymentProviderFactory(),
            name="Second External Fee",
        )
        plan.fees.add(first_fee, second_fee)

        with pytest.raises(ValidationError) as exc_info:
            plan.clean_fees()

        error_message = exc_info.value.message_dict["fees"]
        assert str(first_fee.pk) in error_message
        assert str(second_fee.pk) in error_message

    def test_fee_can_be_assigned_to_multiple_plans_of_same_provider(self):
        provider = PaymentProviderFactory()
        first_plan = PaymentProviderPricingPlanFactory(provider=provider)
        second_plan = PaymentProviderPricingPlanFactory(provider=provider)
        fee = self.create_fee(provider)

        first_plan.add_fee(fee)
        second_plan.add_fee(fee)

        assert first_plan.fees.filter(pk=fee.pk).exists()
        assert second_plan.fees.filter(pk=fee.pk).exists()