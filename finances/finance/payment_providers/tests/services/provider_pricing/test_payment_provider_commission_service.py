from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_providers.models.provider_pricing.payment_provider_commission import (
    PaymentProviderCommission,
)
from core.finance.payment_providers.services.provider_pricing import (
    payment_provider_commission_service as commission_services,
)
from core.finance.payment_provider.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_commission_factory import (
    PaymentProviderCommissionFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def provider():
    return PaymentProviderFactory()


@pytest.fixture
def another_provider():
    return PaymentProviderFactory()


@pytest.fixture
def commission(provider):
    return PaymentProviderCommissionFactory(provider=provider)


@pytest.fixture
def inactive_commission(provider):
    return PaymentProviderCommissionFactory(
        provider=provider,
        inactive=True,
    )


def create_commission(provider, **overrides):
    data = {
        "provider": provider,
        "name": "Transaction Commission",
        "code": "transaction-commission",
        "calculation_type": PaymentProviderCommission.CalculationType.FIXED,
        "fixed_amount": Decimal("100.0000"),
        "percentage": Decimal("0.000000"),
        "currency": "NGN",
    }
    data.update(overrides)
    return commission_services.create_payment_provider_commission(**data)


class TestCreatePaymentProviderCommission:
    def test_creates_commission_with_provider_instance(self, provider):
        commission = create_commission(provider)

        assert commission.pk is not None
        assert commission.provider == provider
        assert commission.name == "Transaction Commission"
        assert commission.code == "transaction-commission"
        assert commission.fixed_amount == Decimal("100.0000")
        assert commission.currency == "NGN"
        assert commission.is_active is True

    def test_creates_commission_using_provider_id(self, provider):
        commission = commission_services.create_payment_provider_commission(
            provider_id=provider.pk,
            name="Provider ID Commission",
            code="provider-id-commission",
            fixed_amount=Decimal("50.0000"),
            percentage=Decimal("0"),
            currency="NGN",
        )

        assert commission.provider_id == provider.pk

    def test_normalizes_values_using_model_validation(self, provider):
        commission = create_commission(
            provider,
            name="  Normalized Commission  ",
            code="  NORMALIZED-COMMISSION  ",
            currency=" ngn ",
        )

        assert commission.name == "Normalized Commission"
        assert commission.code == "normalized-commission"
        assert commission.currency == "NGN"

    def test_uses_empty_metadata_when_metadata_is_omitted(self, provider):
        commission = create_commission(provider)

        assert commission.metadata == {}

    def test_preserves_supplied_metadata(self, provider):
        metadata = {"source": "test", "priority": 2}

        commission = create_commission(provider, metadata=metadata)

        assert commission.metadata == metadata

    def test_rejects_missing_provider(self):
        with pytest.raises(ValidationError) as exc_info:
            commission_services.create_payment_provider_commission(
                name="Missing Provider",
                code="missing-provider",
            )

        assert "provider" in exc_info.value.message_dict

    def test_rejects_mismatched_provider_and_provider_id(
        self,
        provider,
        another_provider,
    ):
        with pytest.raises(ValidationError) as exc_info:
            commission_services.create_payment_provider_commission(
                provider=provider,
                provider_id=another_provider.pk,
                name="Mismatched Provider",
                code="mismatched-provider",
                fixed_amount=Decimal("10"),
                percentage=Decimal("0"),
                currency="NGN",
            )

        assert "provider" in exc_info.value.message_dict

    def test_rejects_unsupported_fields(self, provider):
        with pytest.raises(ValidationError) as exc_info:
            create_commission(provider, unsupported_field="value")

        assert "unsupported_field" in exc_info.value.message_dict

    def test_rejects_invalid_model_configuration(self, provider):
        with pytest.raises(ValidationError) as exc_info:
            create_commission(
                provider,
                fixed_amount=Decimal("-1"),
            )

        assert "fixed_amount" in exc_info.value.message_dict

    def test_translates_integrity_error(self, provider):
        create_commission(provider, code="duplicate-commission")

        with pytest.raises(ValidationError) as exc_info:
            create_commission(provider, code="duplicate-commission")

        assert "code" in exc_info.value.message_dict


class TestUpdatePaymentProviderCommission:
    def test_updates_commission_fields(self, commission):
        updated = commission_services.update_payment_provider_commission(
            commission.pk,
            name="Updated Commission",
            description="Updated description",
            fixed_amount=Decimal("250.0000"),
        )

        assert updated.pk == commission.pk
        assert updated.name == "Updated Commission"
        assert updated.description == "Updated description"
        assert updated.fixed_amount == Decimal("250.0000")

    def test_normalizes_updated_fields(self, commission):
        updated = commission_services.update_payment_provider_commission(
            commission.pk,
            name="  Updated Name  ",
            code="  UPDATED-CODE  ",
            currency=" ngn ",
        )

        assert updated.name == "Updated Name"
        assert updated.code == "updated-code"
        assert updated.currency == "NGN"

    def test_updates_provider(self, commission, another_provider):
        updated = commission_services.update_payment_provider_commission(
            commission.pk,
            provider=another_provider,
        )

        assert updated.provider_id == another_provider.pk

    def test_rejects_mismatched_provider_and_provider_id(
        self,
        commission,
        another_provider,
    ):
        with pytest.raises(ValidationError) as exc_info:
            commission_services.update_payment_provider_commission(
                commission.pk,
                provider=commission.provider,
                provider_id=another_provider.pk,
            )

        assert "provider" in exc_info.value.message_dict

    def test_rejects_unsupported_fields(self, commission):
        with pytest.raises(ValidationError) as exc_info:
            commission_services.update_payment_provider_commission(
                commission.pk,
                unsupported_field="value",
            )

        assert "unsupported_field" in exc_info.value.message_dict

    def test_rejects_primary_key_updates(self, commission):
        with pytest.raises(ValidationError) as exc_info:
            commission_services.update_payment_provider_commission(
                commission.pk,
                id="another-id",
            )

        assert "id" in exc_info.value.message_dict

    def test_rejects_timestamp_updates(self, commission):
        with pytest.raises(ValidationError) as exc_info:
            commission_services.update_payment_provider_commission(
                commission.pk,
                created_at=timezone.now(),
            )

        assert "created_at" in exc_info.value.message_dict

    def test_validates_updated_model_fields(self, commission):
        with pytest.raises(ValidationError) as exc_info:
            commission_services.update_payment_provider_commission(
                commission.pk,
                fixed_amount=Decimal("-10"),
            )

        assert "fixed_amount" in exc_info.value.message_dict

    def test_raises_validation_error_for_missing_commission(self):
        with pytest.raises(ValidationError) as exc_info:
            commission_services.update_payment_provider_commission(
                "00000000-0000-0000-0000-000000000000",
                name="Missing",
            )

        assert "commission_id" in exc_info.value.message_dict

    def test_translates_integrity_error(self, commission):
        another = PaymentProviderCommissionFactory(
            provider=commission.provider,
            code="existing-code",
        )

        with pytest.raises(ValidationError) as exc_info:
            commission_services.update_payment_provider_commission(
                commission.pk,
                code=another.code,
            )

        assert "code" in exc_info.value.message_dict


class TestUpdatePaymentProviderCommissionFields:
    def test_updates_using_fields_dictionary(self, commission):
        updated = commission_services.update_payment_provider_commission_fields(
            commission.pk,
            fields={
                "name": "Dictionary Updated Commission",
                "description": "Updated through fields dictionary",
            },
        )

        assert updated.name == "Dictionary Updated Commission"
        assert updated.description == "Updated through fields dictionary"

    def test_rejects_non_dictionary_fields(self, commission):
        with pytest.raises(ValidationError) as exc_info:
            commission_services.update_payment_provider_commission_fields(
                commission.pk,
                fields=["name", "value"],
            )

        assert "fields" in exc_info.value.message_dict

    def test_rejects_empty_fields_dictionary(self, commission):
        with pytest.raises(ValidationError) as exc_info:
            commission_services.update_payment_provider_commission_fields(
                commission.pk,
                fields={},
            )

        assert "fields" in exc_info.value.message_dict

    def test_propagates_update_validation_errors(self, commission):
        with pytest.raises(ValidationError):
            commission_services.update_payment_provider_commission_fields(
                commission.pk,
                fields={"unsupported_field": "value"},
            )


class TestDeletePaymentProviderCommission:
    def test_deletes_commission(self, commission):
        commission_id = commission.pk

        result = commission_services.delete_payment_provider_commission(
            commission_id,
        )

        assert result is True
        assert not PaymentProviderCommission.objects.filter(
            pk=commission_id,
        ).exists()

    def test_raises_for_missing_commission(self):
        with pytest.raises(ValidationError) as exc_info:
            commission_services.delete_payment_provider_commission(
                "00000000-0000-0000-0000-000000000000",
            )

        assert "commission_id" in exc_info.value.message_dict


class TestDeletePaymentProviderCommissions:
    def test_deletes_multiple_commissions(self, provider):
        commissions = [
            PaymentProviderCommissionFactory(provider=provider),
            PaymentProviderCommissionFactory(provider=provider),
            PaymentProviderCommissionFactory(provider=provider),
        ]
        identifiers = [item.pk for item in commissions]

        deleted_count = commission_services.delete_payment_provider_commissions(
            identifiers,
        )

        assert deleted_count == 3
        assert not PaymentProviderCommission.objects.filter(
            pk__in=identifiers,
        ).exists()

    def test_returns_zero_for_empty_collection(self):
        assert (
            commission_services.delete_payment_provider_commissions([])
            == 0
        )

    def test_restricts_deletion_to_provider(self, provider, another_provider):
        owned = PaymentProviderCommissionFactory(provider=provider)
        foreign = PaymentProviderCommissionFactory(provider=another_provider)

        deleted_count = commission_services.delete_payment_provider_commissions(
            [owned.pk, foreign.pk],
            provider_id=provider.pk,
        )

        assert deleted_count == 1
        assert not PaymentProviderCommission.objects.filter(
            pk=owned.pk,
        ).exists()
        assert PaymentProviderCommission.objects.filter(
            pk=foreign.pk,
        ).exists()

    @pytest.mark.parametrize("identifiers", ["not-a-collection", b"identifiers"])
    def test_rejects_string_identifiers(self, identifiers):
        with pytest.raises(ValidationError) as exc_info:
            commission_services.delete_payment_provider_commissions(
                identifiers,
            )

        assert "commission_ids" in exc_info.value.message_dict

    def test_rejects_non_iterable_identifiers(self):
        with pytest.raises(ValidationError) as exc_info:
            commission_services.delete_payment_provider_commissions(10)

        assert "commission_ids" in exc_info.value.message_dict


class TestRetrievePaymentProviderCommission:
    def test_retrieves_by_id(self, commission):
        result = commission_services.retrieve_payment_provider_commission(
            commission.pk,
        )

        assert result.pk == commission.pk

    def test_passes_optimize_argument_to_selector(self, commission):
        with patch.object(
            commission_services.commission_selectors,
            "get_payment_provider_commission_by_id",
            return_value=commission,
        ) as selector:
            result = commission_services.retrieve_payment_provider_commission(
                commission.pk,
                optimize=False,
            )

        assert result == commission
        selector.assert_called_once_with(
            commission.pk,
            optimize=False,
        )

    def test_raises_for_missing_commission(self):
        with pytest.raises(ValidationError) as exc_info:
            commission_services.retrieve_payment_provider_commission(
                "00000000-0000-0000-0000-000000000000",
            )

        assert "commission_id" in exc_info.value.message_dict

    def test_retrieves_by_provider_scoped_code(self, commission):
        result = commission_services.retrieve_payment_provider_commission_by_code(
            commission.provider_id,
            commission.code,
        )

        assert result.pk == commission.pk

    def test_raises_for_missing_provider_scoped_code(self, provider):
        with pytest.raises(ValidationError) as exc_info:
            commission_services.retrieve_payment_provider_commission_by_code(
                provider.pk,
                "missing-code",
            )

        assert "code" in exc_info.value.message_dict

    def test_retrieves_or_returns_none(self, commission):
        result = commission_services.retrieve_payment_provider_commission_or_none(
            commission.code,
            lookup_field="code",
            provider_id=commission.provider_id,
        )

        assert result.pk == commission.pk

    def test_returns_none_for_unknown_optional_identifier(self):
        result = commission_services.retrieve_payment_provider_commission_or_none(
            "unknown-commission",
            lookup_field="code",
        )

        assert result is None


class TestCommissionListing:
    def test_lists_commissions_with_filters(self, provider):
        matching = PaymentProviderCommissionFactory(
            provider=provider,
            is_active=True,
            currency="NGN",
        )
        PaymentProviderCommissionFactory(
            provider=provider,
            is_active=False,
            currency="NGN",
        )
        PaymentProviderCommissionFactory(
            provider=provider,
            is_active=True,
            currency="USD",
        )

        results = commission_services.list_payment_provider_commissions(
            provider_id=provider.pk,
            currency="NGN",
            is_active=True,
        )

        assert list(results) == [matching]

    def test_lists_active_commissions(self, provider):
        active = PaymentProviderCommissionFactory(provider=provider)
        PaymentProviderCommissionFactory(
            provider=provider,
            inactive=True,
        )

        results = commission_services.list_active_payment_provider_commissions(
            provider_id=provider.pk,
        )

        assert active in results
        assert all(item.is_active for item in results)

    def test_lists_inactive_commissions(self, provider):
        inactive = PaymentProviderCommissionFactory(
            provider=provider,
            inactive=True,
        )
        PaymentProviderCommissionFactory(provider=provider)

        results = commission_services.list_inactive_payment_provider_commissions(
            provider_id=provider.pk,
        )

        assert inactive in results
        assert all(not item.is_active for item in results)

    def test_lists_commissions_for_management(self, provider):
        active = PaymentProviderCommissionFactory(provider=provider)
        inactive = PaymentProviderCommissionFactory(
            provider=provider,
            inactive=True,
        )

        results = commission_services.list_payment_provider_commissions_for_management(
            provider_id=provider.pk,
            include_inactive=True,
        )

        assert active in results
        assert inactive in results

    def test_excludes_inactive_commissions_from_management_when_requested(
        self,
        provider,
    ):
        active = PaymentProviderCommissionFactory(provider=provider)
        PaymentProviderCommissionFactory(
            provider=provider,
            inactive=True,
        )

        results = commission_services.list_payment_provider_commissions_for_management(
            provider_id=provider.pk,
            include_inactive=False,
        )

        assert active in results
        assert all(item.is_active for item in results)

    def test_lists_commissions_for_export(self, provider):
        active = PaymentProviderCommissionFactory(provider=provider)
        PaymentProviderCommissionFactory(
            provider=provider,
            inactive=True,
        )

        results = commission_services.list_payment_provider_commissions_for_export(
            provider_id=provider.pk,
        )

        assert active in results
        assert all(item.is_active for item in results)

    def test_lists_commissions_by_provider(self, provider):
        matching = PaymentProviderCommissionFactory(provider=provider)
        PaymentProviderCommissionFactory(provider=PaymentProviderFactory())

        results = commission_services.list_payment_provider_commissions_by_provider(
            provider.pk,
        )

        assert list(results) == [matching]

    def test_rejects_missing_provider_for_provider_listing(self):
        with pytest.raises(ValidationError) as exc_info:
            commission_services.list_payment_provider_commissions_by_provider(
                None,
            )

        assert "provider" in exc_info.value.message_dict

    def test_lists_commissions_by_type(self, provider):
        matching = PaymentProviderCommissionFactory(
            provider=provider,
            commission_type=PaymentProviderCommission.CommissionType.REFERRAL,
        )
        PaymentProviderCommissionFactory(
            provider=provider,
            commission_type=PaymentProviderCommission.CommissionType.TRANSACTION,
        )

        results = commission_services.list_payment_provider_commissions_by_type(
            PaymentProviderCommission.CommissionType.REFERRAL,
            provider_id=provider.pk,
        )

        assert list(results) == [matching]

    def test_lists_commissions_by_direction(self, provider):
        matching = PaymentProviderCommissionFactory(
            provider=provider,
            direction=PaymentProviderCommission.Direction.CHARGED,
        )

        results = commission_services.list_payment_provider_commissions_by_direction(
            PaymentProviderCommission.Direction.CHARGED,
            provider_id=provider.pk,
        )

        assert matching in results

    def test_lists_commissions_by_calculation_type(self, provider):
        matching = PaymentProviderCommissionFactory(
            provider=provider,
            percentage_based=True,
        )

        results = commission_services.list_payment_provider_commissions_by_calculation_type(
            PaymentProviderCommission.CalculationType.PERCENTAGE,
            provider_id=provider.pk,
        )

        assert matching in results

    def test_lists_commissions_by_application_type(self, provider):
        matching = PaymentProviderCommissionFactory(
            provider=provider,
            application_type=PaymentProviderCommission.ApplicationType.DOMESTIC,
        )

        results = commission_services.list_payment_provider_commissions_by_application_type(
            PaymentProviderCommission.ApplicationType.DOMESTIC,
            provider_id=provider.pk,
        )

        assert matching in results

    def test_lists_fixed_commissions(self, provider):
        matching = PaymentProviderCommissionFactory(
            provider=provider,
            calculation_type=PaymentProviderCommission.CalculationType.FIXED,
        )

        results = commission_services.list_fixed_payment_provider_commissions(
            provider_id=provider.pk,
        )

        assert matching in results

    def test_lists_percentage_commissions(self, provider):
        matching = PaymentProviderCommissionFactory(
            provider=provider,
            percentage_based=True,
        )

        results = commission_services.list_percentage_payment_provider_commissions(
            provider_id=provider.pk,
        )

        assert matching in results

    def test_lists_combined_commissions(self, provider):
        matching = PaymentProviderCommissionFactory(
            provider=provider,
            combined=True,
        )

        results = commission_services.list_combined_payment_provider_commissions(
            provider_id=provider.pk,
        )

        assert matching in results

    def test_lists_commissions_by_currency(self, provider):
        matching = PaymentProviderCommissionFactory(
            provider=provider,
            currency="USD",
        )

        results = commission_services.list_payment_provider_commissions_by_currency(
            "USD",
            provider_id=provider.pk,
        )

        assert matching in results

    def test_lists_commissions_by_country(self, provider):
        matching = PaymentProviderCommissionFactory(
            provider=provider,
            country_restricted=True,
        )

        results = commission_services.list_payment_provider_commissions_by_country(
            matching.country_code,
            provider_id=provider.pk,
        )

        assert matching in results

    def test_lists_commissions_by_payment_method(self, provider):
        matching = PaymentProviderCommissionFactory(
            provider=provider,
            payment_method_restricted=True,
        )

        results = commission_services.list_payment_provider_commissions_by_payment_method(
            matching.payment_method_code,
            provider_id=provider.pk,
        )

        assert matching in results

    def test_searches_commissions(self, provider):
        matching = PaymentProviderCommissionFactory(
            provider=provider,
            name="Special Settlement Commission",
            code="special-settlement",
        )
        PaymentProviderCommissionFactory(
            provider=provider,
            name="Standard Commission",
        )

        results = commission_services.search_payment_provider_commissions(
            "Special Settlement",
            provider_id=provider.pk,
        )

        assert matching in results

    def test_filters_commissions_by_multiple_criteria(self, provider):
        matching = PaymentProviderCommissionFactory(
            provider=provider,
            name="Filtered Commission",
            code="filtered-commission",
            is_active=True,
            fixed_amount=Decimal("150"),
        )

        results = commission_services.filter_payment_provider_commissions(
            provider_id=provider.pk,
            code="filtered-commission",
            name="Filtered Commission",
            is_active=True,
            fixed_amount_min=Decimal("100"),
            fixed_amount_max=Decimal("200"),
        )

        assert list(results) == [matching]

    def test_lists_effective_commissions_at_timestamp(self, provider):
        timestamp = timezone.now()
        matching = PaymentProviderCommissionFactory(
            provider=provider,
            is_active=True,
            effective_from=timestamp - timedelta(days=1),
            effective_until=timestamp + timedelta(days=1),
        )
        PaymentProviderCommissionFactory(
            provider=provider,
            is_active=True,
            effective_from=timestamp + timedelta(days=1),
        )

        results = commission_services.list_effective_payment_provider_commissions(
            timestamp,
            provider_id=provider.pk,
        )

        assert matching in results

    def test_lists_current_commissions(self, provider):
        current = PaymentProviderCommissionFactory(
            provider=provider,
            is_active=True,
            effective_from=timezone.now() - timedelta(days=1),
            effective_until=timezone.now() + timedelta(days=1),
        )
        PaymentProviderCommissionFactory(
            provider=provider,
            inactive=True,
        )

        results = commission_services.list_current_payment_provider_commissions(
            provider_id=provider.pk,
        )

        assert current in results

    def test_lists_scheduled_commissions(self, provider):
        scheduled = PaymentProviderCommissionFactory(
            provider=provider,
            is_active=True,
            effective_from=timezone.now() + timedelta(days=2),
        )

        results = commission_services.list_scheduled_payment_provider_commissions(
            provider_id=provider.pk,
        )

        assert scheduled in results

    def test_lists_expired_commissions(self, provider):
        expired = PaymentProviderCommissionFactory(
            provider=provider,
            is_active=True,
            effective_from=timezone.now() - timedelta(days=3),
            effective_until=timezone.now() - timedelta(days=1),
        )

        results = commission_services.list_expired_payment_provider_commissions(
            provider_id=provider.pk,
        )

        assert expired in results

    def test_lists_commissions_for_application(self, provider):
        matching = PaymentProviderCommissionFactory(
            provider=provider,
            is_active=True,
            currency="NGN",
            application_type=PaymentProviderCommission.ApplicationType.ALL,
            minimum_transaction_amount=Decimal("100"),
            maximum_transaction_amount=Decimal("10000"),
        )

        results = commission_services.list_payment_provider_commissions_for_application(
            provider_id=provider.pk,
            transaction_amount=Decimal("1000"),
            currency="NGN",
        )

        assert matching in results

    def test_lists_commissions_by_identifiers(self, provider):
        matching = PaymentProviderCommissionFactory(provider=provider)
        other = PaymentProviderCommissionFactory(provider=provider)

        results = commission_services.list_payment_provider_commissions_by_identifiers(
            [matching.pk],
            provider_id=provider.pk,
        )

        assert list(results) == [matching]
        assert other not in results

    def test_lists_commissions_by_codes(self, provider):
        matching = PaymentProviderCommissionFactory(
            provider=provider,
            code="code-for-listing",
        )

        results = commission_services.list_payment_provider_commissions_by_codes(
            ["code-for-listing"],
            provider_id=provider.pk,
        )

        assert list(results) == [matching]

    def test_lists_commissions_by_names(self, provider):
        matching = PaymentProviderCommissionFactory(
            provider=provider,
            name="Name For Listing",
        )

        results = commission_services.list_payment_provider_commissions_by_names(
            ["Name For Listing"],
            provider_id=provider.pk,
        )

        assert matching in results


class TestCommissionActivation:
    def test_activates_inactive_commission(self, inactive_commission):
        result = commission_services.activate_payment_provider_commission(
            inactive_commission.pk,
        )

        assert result.is_active is True

    def test_activation_is_idempotent(self, commission):
        result = commission_services.activate_payment_provider_commission(
            commission.pk,
        )

        assert result.is_active is True

    def test_deactivates_active_commission(self, commission):
        result = commission_services.deactivate_payment_provider_commission(
            commission.pk,
        )

        assert result.is_active is False

    def test_deactivation_is_idempotent(self, inactive_commission):
        result = commission_services.deactivate_payment_provider_commission(
            inactive_commission.pk,
        )

        assert result.is_active is False

    def test_activation_raises_for_missing_commission(self):
        with pytest.raises(ValidationError):
            commission_services.activate_payment_provider_commission(
                "00000000-0000-0000-0000-000000000000",
            )

    def test_deactivation_raises_for_missing_commission(self):
        with pytest.raises(ValidationError):
            commission_services.deactivate_payment_provider_commission(
                "00000000-0000-0000-0000-000000000000",
            )


class TestCommissionScheduling:
    def test_schedules_commission_and_activates_it(self, inactive_commission):
        effective_from = timezone.now() + timedelta(days=2)
        effective_until = effective_from + timedelta(days=30)

        result = commission_services.schedule_payment_provider_commission(
            inactive_commission.pk,
            effective_from=effective_from,
            effective_until=effective_until,
        )

        assert result.effective_from == effective_from
        assert result.effective_until == effective_until
        assert result.is_active is True

    def test_schedules_without_activating(self, inactive_commission):
        effective_from = timezone.now() + timedelta(days=2)

        result = commission_services.schedule_payment_provider_commission(
            inactive_commission.pk,
            effective_from=effective_from,
            activate=False,
        )

        assert result.effective_from == effective_from
        assert result.is_active is False

    def test_requires_effective_start_date(self, commission):
        with pytest.raises(ValidationError) as exc_info:
            commission_services.schedule_payment_provider_commission(
                commission.pk,
                effective_from=None,
            )

        assert "effective_from" in exc_info.value.message_dict

    def test_rejects_end_date_before_start_date(self, commission):
        effective_from = timezone.now()
        effective_until = effective_from - timedelta(days=1)

        with pytest.raises(ValidationError) as exc_info:
            commission_services.schedule_payment_provider_commission(
                commission.pk,
                effective_from=effective_from,
                effective_until=effective_until,
            )

        assert "effective_until" in exc_info.value.message_dict

    def test_ends_commission_and_deactivates_it(self, commission):
        effective_until = timezone.now() - timedelta(minutes=1)

        result = commission_services.end_payment_provider_commission(
            commission.pk,
            effective_until=effective_until,
        )

        assert result.effective_until == effective_until
        assert result.is_active is False

    def test_ends_commission_without_deactivating_it(self, commission):
        effective_until = timezone.now() + timedelta(days=1)

        result = commission_services.end_payment_provider_commission(
            commission.pk,
            effective_until=effective_until,
            deactivate=False,
        )

        assert result.effective_until == effective_until
        assert result.is_active is True

    def test_uses_current_time_when_end_date_is_omitted(self, commission):
        before = timezone.now()

        result = commission_services.end_payment_provider_commission(
            commission.pk,
        )

        after = timezone.now()

        assert before <= result.effective_until <= after


class TestBulkCreatePaymentProviderCommissions:
    def test_creates_multiple_commissions(self, provider):
        records = [
            {
                "provider": provider,
                "name": "First Bulk Commission",
                "code": "first-bulk-commission",
                "fixed_amount": Decimal("10"),
                "percentage": Decimal("0"),
                "currency": "NGN",
            },
            {
                "provider": provider,
                "name": "Second Bulk Commission",
                "code": "second-bulk-commission",
                "fixed_amount": Decimal("20"),
                "percentage": Decimal("0"),
                "currency": "NGN",
            },
        ]

        created = commission_services.bulk_create_payment_provider_commissions(
            records,
        )

        assert len(created) == 2
        assert all(item.pk for item in created)
        assert PaymentProviderCommission.objects.filter(
            provider=provider,
        ).count() == 2

    def test_returns_empty_list_for_empty_input(self):
        assert (
            commission_services.bulk_create_payment_provider_commissions([])
            == []
        )

    @pytest.mark.parametrize(
        "records",
        [
            "invalid",
            b"invalid",
            {"provider": "invalid"},
        ],
    )
    def test_rejects_invalid_bulk_input_container(self, records):
        with pytest.raises(ValidationError) as exc_info:
            commission_services.bulk_create_payment_provider_commissions(
                records,
            )

        assert "commissions_data" in exc_info.value.message_dict

    def test_rejects_non_iterable_input(self):
        with pytest.raises(ValidationError) as exc_info:
            commission_services.bulk_create_payment_provider_commissions(10)

        assert "commissions_data" in exc_info.value.message_dict

    def test_rejects_non_dictionary_item(self, provider):
        with pytest.raises(ValidationError) as exc_info:
            commission_services.bulk_create_payment_provider_commissions(
                [{"provider": provider}, "invalid"],
            )

        assert "commissions_data" in exc_info.value.message_dict

    def test_identifies_invalid_record_index(self, provider):
        valid_record = {
            "provider": provider,
            "name": "Valid Bulk Commission",
            "code": "valid-bulk-commission",
            "fixed_amount": Decimal("10"),
            "percentage": Decimal("0"),
            "currency": "NGN",
        }
        invalid_record = {
            "provider": provider,
            "name": "Invalid Bulk Commission",
            "code": "invalid-bulk-commission",
            "fixed_amount": Decimal("-10"),
            "percentage": Decimal("0"),
            "currency": "NGN",
        }

        with pytest.raises(ValidationError) as exc_info:
            commission_services.bulk_create_payment_provider_commissions(
                [valid_record, invalid_record],
            )

        assert "commissions_data[1]" in exc_info.value.message_dict
        assert PaymentProviderCommission.objects.filter(
            code="valid-bulk-commission",
        ).exists() is False


class TestBulkUpdatePaymentProviderCommissions:
    def test_updates_multiple_commissions(self, provider):
        first = PaymentProviderCommissionFactory(provider=provider)
        second = PaymentProviderCommissionFactory(provider=provider)

        results = commission_services.bulk_update_payment_provider_commissions(
            [
                {
                    "commission_id": first.pk,
                    "name": "First Updated Commission",
                },
                {
                    "commission_id": second.pk,
                    "name": "Second Updated Commission",
                },
            ],
        )

        assert len(results) == 2
        first.refresh_from_db()
        second.refresh_from_db()
        assert first.name == "First Updated Commission"
        assert second.name == "Second Updated Commission"

    def test_returns_empty_list_for_empty_input(self):
        assert (
            commission_services.bulk_update_payment_provider_commissions([])
            == []
        )

    @pytest.mark.parametrize("updates", ["invalid", b"invalid", {"name": "value"}])
    def test_rejects_invalid_input_container(self, updates):
        with pytest.raises(ValidationError) as exc_info:
            commission_services.bulk_update_payment_provider_commissions(
                updates,
            )

        assert "updates" in exc_info.value.message_dict

    def test_rejects_non_iterable_input(self):
        with pytest.raises(ValidationError) as exc_info:
            commission_services.bulk_update_payment_provider_commissions(10)

        assert "updates" in exc_info.value.message_dict

    def test_rejects_non_dictionary_item(self):
        with pytest.raises(ValidationError) as exc_info:
            commission_services.bulk_update_payment_provider_commissions(
                ["invalid"],
            )

        assert "updates" in exc_info.value.message_dict

    def test_requires_commission_id(self):
        with pytest.raises(ValidationError) as exc_info:
            commission_services.bulk_update_payment_provider_commissions(
                [{"name": "Missing ID"}],
            )

        assert "updates" in exc_info.value.message_dict

    def test_restricts_updates_to_provider(
        self,
        provider,
        another_provider,
    ):
        foreign_commission = PaymentProviderCommissionFactory(
            provider=another_provider,
        )

        with pytest.raises(ValidationError) as exc_info:
            commission_services.bulk_update_payment_provider_commissions(
                [
                    {
                        "commission_id": foreign_commission.pk,
                        "name": "Unauthorized Update",
                    },
                ],
                provider_id=provider.pk,
            )

        assert "updates" in exc_info.value.message_dict
        foreign_commission.refresh_from_db()
        assert foreign_commission.name != "Unauthorized Update"

    def test_rolls_back_all_updates_when_an_item_fails(self, provider):
        first = PaymentProviderCommissionFactory(provider=provider)
        second = PaymentProviderCommissionFactory(provider=provider)

        with pytest.raises(ValidationError):
            commission_services.bulk_update_payment_provider_commissions(
                [
                    {
                        "commission_id": first.pk,
                        "name": "Should Roll Back",
                    },
                    {
                        "commission_id": second.pk,
                        "unsupported_field": "invalid",
                    },
                ],
            )

        first.refresh_from_db()
        assert first.name != "Should Roll Back"


class TestBulkSetCommissionActiveStatus:
    def test_activates_multiple_commissions(self, provider):
        first = PaymentProviderCommissionFactory(
            provider=provider,
            inactive=True,
        )
        second = PaymentProviderCommissionFactory(
            provider=provider,
            inactive=True,
        )

        results = commission_services.bulk_set_payment_provider_commission_active_status(
            [first.pk, second.pk],
            is_active=True,
            provider_id=provider.pk,
        )

        assert len(results) == 2
        assert all(item.is_active for item in results)

    def test_deactivates_multiple_commissions(self, provider):
        first = PaymentProviderCommissionFactory(provider=provider)
        second = PaymentProviderCommissionFactory(provider=provider)

        results = commission_services.bulk_set_payment_provider_commission_active_status(
            [first.pk, second.pk],
            is_active=False,
        )

        assert len(results) == 2
        assert all(not item.is_active for item in results)

    def test_returns_empty_list_for_empty_identifiers(self):
        assert (
            commission_services.bulk_set_payment_provider_commission_active_status(
                [],
                is_active=True,
            )
            == []
        )

    @pytest.mark.parametrize("value", [1, 0, "true", None])
    def test_rejects_non_boolean_active_status(self, value):
        with pytest.raises(ValidationError) as exc_info:
            commission_services.bulk_set_payment_provider_commission_active_status(
                [],
                is_active=value,
            )

        assert "is_active" in exc_info.value.message_dict

    @pytest.mark.parametrize("identifiers", ["invalid", b"invalid"])
    def test_rejects_string_identifiers(self, identifiers):
        with pytest.raises(ValidationError) as exc_info:
            commission_services.bulk_set_payment_provider_commission_active_status(
                identifiers,
                is_active=True,
            )

        assert "commission_ids" in exc_info.value.message_dict

    def test_rejects_non_iterable_identifiers(self):
        with pytest.raises(ValidationError) as exc_info:
            commission_services.bulk_set_payment_provider_commission_active_status(
                10,
                is_active=True,
            )

        assert "commission_ids" in exc_info.value.message_dict

    def test_rejects_commission_from_another_provider(
        self,
        provider,
        another_provider,
    ):
        foreign_commission = PaymentProviderCommissionFactory(
            provider=another_provider,
            inactive=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            commission_services.bulk_set_payment_provider_commission_active_status(
                [foreign_commission.pk],
                is_active=True,
                provider_id=provider.pk,
            )

        assert "commission_id" in exc_info.value.message_dict

    def test_rolls_back_status_changes_when_a_commission_is_missing(self, provider):
        commission = PaymentProviderCommissionFactory(
            provider=provider,
            inactive=True,
        )

        with pytest.raises(ValidationError):
            commission_services.bulk_set_payment_provider_commission_active_status(
                [
                    commission.pk,
                    "00000000-0000-0000-0000-000000000000",
                ],
                is_active=True,
            )

        commission.refresh_from_db()
        assert commission.is_active is False


class TestCalculatePaymentProviderCommissionAmount:
    def test_calculates_fixed_commission(self, commission):
        commission.calculation_type = (
            PaymentProviderCommission.CalculationType.FIXED
        )
        commission.fixed_amount = Decimal("125.50")
        commission.percentage = Decimal("0")

        result = commission_services.calculate_payment_provider_commission_amount(
            commission,
            Decimal("10000"),
        )

        assert result == Decimal("125.50")

    def test_calculates_percentage_commission(self, commission):
        commission.calculation_type = (
            PaymentProviderCommission.CalculationType.PERCENTAGE
        )
        commission.fixed_amount = Decimal("0")
        commission.percentage = Decimal("2.5")

        result = commission_services.calculate_payment_provider_commission_amount(
            commission,
            Decimal("10000"),
        )

        assert result == Decimal("250.0")

    def test_calculates_combined_commission(self, commission):
        commission.calculation_type = (
            PaymentProviderCommission.CalculationType.FIXED_AND_PERCENTAGE
        )
        commission.fixed_amount = Decimal("50")
        commission.percentage = Decimal("2")

        result = commission_services.calculate_payment_provider_commission_amount(
            commission,
            Decimal("10000"),
        )

        assert result == Decimal("250")

    def test_applies_minimum_commission(self, commission):
        commission.calculation_type = (
            PaymentProviderCommission.CalculationType.PERCENTAGE
        )
        commission.fixed_amount = Decimal("0")
        commission.percentage = Decimal("1")
        commission.minimum_commission = Decimal("100")

        result = commission_services.calculate_payment_provider_commission_amount(
            commission,
            Decimal("1000"),
        )

        assert result == Decimal("100")

    def test_applies_maximum_commission(self, commission):
        commission.calculation_type = (
            PaymentProviderCommission.CalculationType.PERCENTAGE
        )
        commission.fixed_amount = Decimal("0")
        commission.percentage = Decimal("10")
        commission.maximum_commission = Decimal("500")

        result = commission_services.calculate_payment_provider_commission_amount(
            commission,
            Decimal("10000"),
        )

        assert result == Decimal("500")

    def test_applies_minimum_and_maximum_commission(self, commission):
        commission.calculation_type = (
            PaymentProviderCommission.CalculationType.PERCENTAGE
        )
        commission.fixed_amount = Decimal("0")
        commission.percentage = Decimal("10")
        commission.minimum_commission = Decimal("100")
        commission.maximum_commission = Decimal("500")

        result = commission_services.calculate_payment_provider_commission_amount(
            commission,
            Decimal("10000"),
        )

        assert result == Decimal("500")

    def test_accepts_zero_transaction_amount(self, commission):
        commission.calculation_type = (
            PaymentProviderCommission.CalculationType.PERCENTAGE
        )
        commission.fixed_amount = Decimal("0")
        commission.percentage = Decimal("2")

        result = commission_services.calculate_payment_provider_commission_amount(
            commission,
            Decimal("0"),
        )

        assert result == Decimal("0")

    def test_rejects_invalid_commission_object(self):
        with pytest.raises(ValidationError) as exc_info:
            commission_services.calculate_payment_provider_commission_amount(
                object(),
                Decimal("100"),
            )

        assert "commission" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "amount",
        ["invalid", None, "NaN", "Infinity", "-Infinity", "-1"],
    )
    def test_rejects_invalid_or_negative_transaction_amount(
        self,
        commission,
        amount,
    ):
        with pytest.raises(ValidationError) as exc_info:
            commission_services.calculate_payment_provider_commission_amount(
                commission,
                amount,
            )

        assert "transaction_amount" in exc_info.value.message_dict

    def test_rejects_unsupported_calculation_type(self, commission):
        commission.calculation_type = "UNSUPPORTED"

        with pytest.raises(ValidationError) as exc_info:
            commission_services.calculate_payment_provider_commission_amount(
                commission,
                Decimal("100"),
            )

        assert "calculation_type" in exc_info.value.message_dict


class TestCommissionExistenceAndCounts:
    def test_checks_existence_by_id(self, commission):
        assert commission_services.payment_provider_commission_exists_by_id(
            commission.pk,
        ) is True

    def test_returns_false_for_unknown_id(self):
        assert commission_services.payment_provider_commission_exists_by_id(
            "00000000-0000-0000-0000-000000000000",
        ) is False

    def test_checks_existence_by_provider_and_code(self, commission):
        assert commission_services.payment_provider_commission_exists_by_code(
            commission.provider_id,
            commission.code,
        ) is True

    def test_checks_existence_by_provider_and_name(self, commission):
        assert commission_services.payment_provider_commission_exists_by_name(
            commission.provider_id,
            commission.name,
        ) is True

    def test_checks_existence_by_identifier_using_id(self, commission):
        assert commission_services.payment_provider_commission_exists_by_identifier(
            commission_id=commission.pk,
        ) is True

    def test_checks_existence_by_identifier_using_provider_and_code(
        self,
        commission,
    ):
        assert commission_services.payment_provider_commission_exists_by_identifier(
            provider_id=commission.provider_id,
            code=commission.code,
        ) is True

    def test_returns_false_for_unknown_identifier(self, provider):
        assert commission_services.payment_provider_commission_exists_by_identifier(
            provider_id=provider.pk,
            code="unknown-code",
        ) is False

    def test_counts_commissions_with_filters(self, provider):
        PaymentProviderCommissionFactory(
            provider=provider,
            is_active=True,
            commission_type=PaymentProviderCommission.CommissionType.TRANSACTION,
        )
        PaymentProviderCommissionFactory(
            provider=provider,
            is_active=True,
            commission_type=PaymentProviderCommission.CommissionType.TRANSACTION,
        )
        PaymentProviderCommissionFactory(
            provider=provider,
            inactive=True,
            commission_type=PaymentProviderCommission.CommissionType.TRANSACTION,
        )

        count = commission_services.get_payment_provider_commission_count(
            provider_id=provider.pk,
            commission_type=PaymentProviderCommission.CommissionType.TRANSACTION,
            is_active=True,
        )

        assert count == 2

    def test_returns_commission_statistics(self, provider):
        PaymentProviderCommissionFactory(provider=provider)
        PaymentProviderCommissionFactory(provider=provider)
        PaymentProviderCommissionFactory(
            provider=provider,
            inactive=True,
        )

        statistics = commission_services.get_payment_provider_commission_statistics(
            provider_id=provider.pk,
            include_inactive=True,
        )

        assert isinstance(statistics, dict)
        assert statistics

    def test_returns_type_statistics(self, provider):
        PaymentProviderCommissionFactory(
            provider=provider,
            commission_type=PaymentProviderCommission.CommissionType.TRANSACTION,
        )
        PaymentProviderCommissionFactory(
            provider=provider,
            commission_type=PaymentProviderCommission.CommissionType.REFERRAL,
        )

        results = commission_services.get_payment_provider_commission_type_statistics(
            provider_id=provider.pk,
        )

        assert results

    def test_returns_direction_statistics(self, provider):
        PaymentProviderCommissionFactory(
            provider=provider,
            direction=PaymentProviderCommission.Direction.EARNED,
        )
        PaymentProviderCommissionFactory(
            provider=provider,
            direction=PaymentProviderCommission.Direction.CHARGED,
        )

        results = commission_services.get_payment_provider_commission_direction_statistics(
            provider_id=provider.pk,
        )

        assert results

    def test_returns_calculation_statistics(self, provider):
        PaymentProviderCommissionFactory(
            provider=provider,
            calculation_type=PaymentProviderCommission.CalculationType.FIXED,
        )
        PaymentProviderCommissionFactory(
            provider=provider,
            percentage_based=True,
        )

        results = commission_services.get_payment_provider_commission_calculation_statistics(
            provider_id=provider.pk,
        )

        assert results

    def test_returns_currency_statistics(self, provider):
        PaymentProviderCommissionFactory(
            provider=provider,
            currency="NGN",
        )
        PaymentProviderCommissionFactory(
            provider=provider,
            currency="USD",
        )

        results = commission_services.get_payment_provider_commission_currency_statistics(
            provider_id=provider.pk,
        )

        assert results


class TestCommissionChoicesAndIdentifiers:
    def test_returns_commission_choices(self, commission):
        choices = commission_services.get_payment_provider_commission_choices(
            provider_id=commission.provider_id,
        )

        assert (commission.pk, commission.name) in choices

    def test_returns_commission_codes(self, commission):
        codes = commission_services.get_payment_provider_commission_codes(
            provider_id=commission.provider_id,
        )

        assert commission.code in codes

    def test_returns_commission_names(self, commission):
        names = commission_services.get_payment_provider_commission_names(
            provider_id=commission.provider_id,
        )

        assert commission.name in names

    def test_returns_commission_ids(self, commission):
        identifiers = commission_services.get_payment_provider_commission_ids(
            provider_id=commission.provider_id,
        )

        assert commission.pk in identifiers


class TestCommissionQueryHelpers:
    def test_returns_base_queryset(self, commission):
        queryset = commission_services.get_payment_provider_commission_queryset()

        assert commission in queryset

    def test_lists_commissions_with_metadata(self, provider):
        with_metadata = PaymentProviderCommissionFactory(
            provider=provider,
            metadata={"source": "test"},
        )
        PaymentProviderCommissionFactory(
            provider=provider,
            metadata={},
        )

        results = commission_services.get_payment_provider_commissions_with_metadata(
            provider_id=provider.pk,
        )

        assert with_metadata in results

    def test_lists_commissions_without_metadata(self, provider):
        without_metadata = PaymentProviderCommissionFactory(
            provider=provider,
            metadata={},
        )

        results = commission_services.get_payment_provider_commissions_without_metadata(
            provider_id=provider.pk,
        )

        assert without_metadata in results

    def test_lists_commissions_created_in_period(self, commission):
        results = commission_services.get_payment_provider_commissions_created_in_period(
            commission.created_at - timedelta(minutes=1),
            commission.created_at + timedelta(minutes=1),
            provider_id=commission.provider_id,
        )

        assert commission in results

    def test_lists_commissions_modified_since(self, commission):
        results = commission_services.get_payment_provider_commissions_modified_since(
            commission.updated_at - timedelta(minutes=1),
            provider_id=commission.provider_id,
        )

        assert commission in results

    def test_lists_commissions_by_fixed_amount_range(self, provider):
        matching = PaymentProviderCommissionFactory(
            provider=provider,
            fixed_amount=Decimal("150"),
        )

        results = commission_services.get_payment_provider_commissions_by_fixed_amount_range(
            Decimal("100"),
            Decimal("200"),
            provider_id=provider.pk,
        )

        assert matching in results

    def test_lists_commissions_by_percentage_range(self, provider):
        matching = PaymentProviderCommissionFactory(
            provider=provider,
            percentage_based=True,
            percentage=Decimal("2.5"),
        )

        results = commission_services.get_payment_provider_commissions_by_percentage_range(
            Decimal("2"),
            Decimal("3"),
            provider_id=provider.pk,
        )

        assert matching in results

    def test_lists_commissions_by_transaction_amount(self, provider):
        matching = PaymentProviderCommissionFactory(
            provider=provider,
            minimum_transaction_amount=Decimal("100"),
            maximum_transaction_amount=Decimal("1000"),
        )

        results = commission_services.get_payment_provider_commissions_by_transaction_amount(
            Decimal("500"),
            provider_id=provider.pk,
        )

        assert matching in results