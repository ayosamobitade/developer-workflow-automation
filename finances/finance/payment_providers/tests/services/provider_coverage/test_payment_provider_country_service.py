from datetime import timedelta
from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_providers.models.provider_coverage.payment_provider_country import (
    PaymentProviderCountry,
)
from core.finance.payment_providers.services.provider_coverage import (
    payment_provider_country_service as service,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


pytestmark = pytest.mark.django_db


def make_country(
    *,
    provider=None,
    country_code="NG",
    country_name="Nigeria",
    status=PaymentProviderCountry.CoverageStatus.PENDING,
    is_active=False,
    **fields,
):
    provider = provider or PaymentProviderFactory(enabled=True)
    return PaymentProviderCountry.objects.create(
        provider=provider,
        country_code=country_code,
        country_name=country_name,
        status=status,
        is_active=is_active,
        **fields,
    )


def make_active_country(*, provider=None, country_code="NG", **fields):
    return make_country(
        provider=provider or PaymentProviderFactory(enabled=True),
        country_code=country_code,
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        is_active=True,
        **fields,
    )


class TestPaymentProviderCountryValidation:
    def test_normalizes_country_identifiers(self):
        provider = PaymentProviderFactory(enabled=True)

        normalized = service.validate_payment_provider_country_data(
            provider=provider,
            country_code=" ng ",
            country_name=" Nigeria ",
            alpha3_code="nga",
            numeric_code=" 566 ",
        )

        assert normalized["country_code"] == "NG"
        assert normalized["country_name"] == "Nigeria"
        assert normalized["alpha3_code"] == "NGA"
        assert normalized["numeric_code"] == "566"

    def test_optional_identifiers_accept_none(self):
        provider = PaymentProviderFactory(enabled=True)

        normalized = service.validate_payment_provider_country_data(
            provider=provider,
            country_code="NG",
            country_name="Nigeria",
            alpha3_code=None,
            numeric_code=None,
        )

        assert normalized["alpha3_code"] == ""
        assert normalized["numeric_code"] == ""

    def test_rejects_non_mapping_data(self):
        with pytest.raises(ValidationError):
            service._validate_payment_provider_country_data(["NG", "Nigeria"])

    def test_rejects_unknown_fields(self):
        with pytest.raises(ValidationError):
            service.validate_payment_provider_country_data(
                unsupported_field="value",
            )

    def test_rejects_conflicting_provider_and_provider_id(self):
        provider = PaymentProviderFactory(enabled=True)
        other_provider = PaymentProviderFactory(enabled=True)

        with pytest.raises(ValidationError):
            service.validate_payment_provider_country_data(
                provider=provider,
                provider_id=other_provider.pk,
                country_code="NG",
                country_name="Nigeria",
            )

    def test_accepts_matching_provider_and_provider_id(self):
        provider = PaymentProviderFactory(enabled=True)

        normalized = service.validate_payment_provider_country_data(
            provider=provider,
            provider_id=provider.pk,
            country_code="NG",
            country_name="Nigeria",
        )

        assert normalized["provider"] == provider
        assert normalized["provider_id"] == provider.pk

    @pytest.mark.parametrize(
        "field,value",
        [
            ("country_code", ""),
            ("country_code", "N"),
            ("country_code", "NGA"),
            ("country_code", 12),
            ("country_name", ""),
            ("country_name", 12),
            ("alpha3_code", "NG"),
            ("alpha3_code", "123"),
            ("alpha3_code", 123),
            ("numeric_code", "56"),
            ("numeric_code", "ABC"),
            ("numeric_code", 566),
        ],
    )
    def test_rejects_invalid_string_fields(self, field, value):
        provider = PaymentProviderFactory(enabled=True)
        data = {
            "provider": provider,
            "country_code": "NG",
            "country_name": "Nigeria",
            field: value,
        }

        with pytest.raises(ValidationError):
            service.validate_payment_provider_country_data(**data)

    @pytest.mark.parametrize(
        "field",
        [
            "is_active",
            "supports_collections",
            "supports_payouts",
            "supports_refunds",
            "supports_cross_border",
        ],
    )
    def test_rejects_non_boolean_values(self, field):
        provider = PaymentProviderFactory(enabled=True)

        with pytest.raises(ValidationError):
            service.validate_payment_provider_country_data(
                provider=provider,
                country_code="NG",
                country_name="Nigeria",
                **{field: 1},
            )

    @pytest.mark.parametrize("value", [-1, True, 1.5, "2"])
    def test_rejects_invalid_display_order(self, value):
        provider = PaymentProviderFactory(enabled=True)

        with pytest.raises(ValidationError):
            service.validate_payment_provider_country_data(
                provider=provider,
                country_code="NG",
                country_name="Nigeria",
                display_order=value,
            )

    def test_accepts_zero_display_order(self):
        provider = PaymentProviderFactory(enabled=True)

        normalized = service.validate_payment_provider_country_data(
            provider=provider,
            country_code="NG",
            country_name="Nigeria",
            display_order=0,
        )

        assert normalized["display_order"] == 0

    def test_rejects_invalid_status(self):
        provider = PaymentProviderFactory(enabled=True)

        with pytest.raises(ValidationError):
            service.validate_payment_provider_country_data(
                provider=provider,
                country_code="NG",
                country_name="Nigeria",
                status="UNKNOWN",
            )

    def test_rejects_non_datetime_effective_values(self):
        provider = PaymentProviderFactory(enabled=True)

        with pytest.raises(ValidationError):
            service.validate_payment_provider_country_data(
                provider=provider,
                country_code="NG",
                country_name="Nigeria",
                effective_from="tomorrow",
            )

    def test_rejects_naive_datetime_when_timezone_support_is_enabled(self):
        provider = PaymentProviderFactory(enabled=True)
        naive_datetime = timezone.now().replace(tzinfo=None)

        with pytest.raises(ValidationError):
            service.validate_payment_provider_country_data(
                provider=provider,
                country_code="NG",
                country_name="Nigeria",
                effective_from=naive_datetime,
            )

    def test_rejects_invalid_effective_range(self):
        provider = PaymentProviderFactory(enabled=True)
        start = timezone.now() + timedelta(days=2)
        end = timezone.now() + timedelta(days=1)

        with pytest.raises(ValidationError):
            service.validate_payment_provider_country_data(
                provider=provider,
                country_code="NG",
                country_name="Nigeria",
                effective_from=start,
                effective_until=end,
            )

    def test_rejects_non_dictionary_metadata(self):
        provider = PaymentProviderFactory(enabled=True)

        with pytest.raises(ValidationError):
            service.validate_payment_provider_country_data(
                provider=provider,
                country_code="NG",
                country_name="Nigeria",
                metadata=["not", "a", "dictionary"],
            )

    def test_rejects_invalid_provider_instance(self):
        with pytest.raises(ValidationError):
            service.validate_payment_provider_country_data(
                provider="provider",
                country_code="NG",
                country_name="Nigeria",
            )

    def test_rejects_unsaved_provider_instance(self):
        provider = PaymentProviderFactory.build()

        with pytest.raises(ValidationError):
            service.validate_payment_provider_country_data(
                provider=provider,
                country_code="NG",
                country_name="Nigeria",
            )

    def test_rejects_null_provider_id(self):
        with pytest.raises(ValidationError):
            service.validate_payment_provider_country_data(
                provider_id=None,
                country_code="NG",
                country_name="Nigeria",
            )

    def test_requires_provider_country_code_and_country_name_on_create(self):
        provider = PaymentProviderFactory(enabled=True)

        with pytest.raises(ValidationError):
            service.create_payment_provider_country(
                provider=provider,
                country_code="NG",
            )

        with pytest.raises(ValidationError):
            service.create_payment_provider_country(
                provider=provider,
                country_name="Nigeria",
            )

        with pytest.raises(ValidationError):
            service.create_payment_provider_country(
                country_code="NG",
                country_name="Nigeria",
            )

    def test_validate_data_does_not_persist_record(self):
        provider = PaymentProviderFactory(enabled=True)

        service.validate_payment_provider_country_data(
            provider=provider,
            country_code="NG",
            country_name="Nigeria",
        )

        assert not PaymentProviderCountry.objects.filter(
            provider=provider,
            country_code="NG",
        ).exists()

    def test_validate_instance_returns_true_for_valid_instance(self):
        country = make_country()

        assert service.validate_payment_provider_country_instance(country) is True

    def test_validate_instance_rejects_non_model_instance(self):
        with pytest.raises(ValidationError):
            service.validate_payment_provider_country_instance(object())


class TestPaymentProviderCountryCreation:
    def test_creates_country_with_normalized_values(self):
        provider = PaymentProviderFactory(enabled=True)

        country = service.create_payment_provider_country(
            provider=provider,
            country_code=" ng ",
            country_name=" Nigeria ",
            alpha3_code="nga",
            numeric_code="566",
        )

        assert country.pk is not None
        assert country.provider_id == provider.pk
        assert country.country_code == "NG"
        assert country.country_name == "Nigeria"
        assert country.alpha3_code == "NGA"
        assert country.numeric_code == "566"
        assert country.status == PaymentProviderCountry.CoverageStatus.PENDING
        assert country.is_active is False

    def test_creates_country_with_optional_configuration(self):
        provider = PaymentProviderFactory(enabled=True)
        start = timezone.now() - timedelta(days=1)
        end = timezone.now() + timedelta(days=30)

        country = service.create_payment_provider_country(
            provider=provider,
            country_code="GH",
            country_name="Ghana",
            supports_collections=False,
            supports_payouts=True,
            supports_refunds=False,
            supports_cross_border=True,
            display_order=8,
            effective_from=start,
            effective_until=end,
            metadata={"region": "west-africa"},
        )

        assert country.supports_collections is False
        assert country.supports_payouts is True
        assert country.supports_refunds is False
        assert country.supports_cross_border is True
        assert country.display_order == 8
        assert country.effective_from == start
        assert country.effective_until == end
        assert country.metadata == {"region": "west-africa"}

    def test_rejects_duplicate_provider_country_pair(self):
        provider = PaymentProviderFactory(enabled=True)
        make_country(provider=provider)

        with pytest.raises(ValidationError):
            service.create_payment_provider_country(
                provider=provider,
                country_code="ng",
                country_name="Nigeria",
            )

    def test_same_country_code_is_allowed_for_different_providers(self):
        first_provider = PaymentProviderFactory(enabled=True)
        second_provider = PaymentProviderFactory(enabled=True)

        first = service.create_payment_provider_country(
            provider=first_provider,
            country_code="NG",
            country_name="Nigeria",
        )
        second = service.create_payment_provider_country(
            provider=second_provider,
            country_code="NG",
            country_name="Nigeria",
        )

        assert first.pk != second.pk


class TestPaymentProviderCountryUpdates:
    def test_updates_multiple_fields(self):
        country = make_country()

        updated = service.update_payment_provider_country(
            country,
            country_code=" gh ",
            country_name=" Ghana ",
            alpha3_code="gha",
            numeric_code="288",
            display_order=5,
            metadata={"source": "updated"},
        )

        updated.refresh_from_db()
        assert updated.country_code == "GH"
        assert updated.country_name == "Ghana"
        assert updated.alpha3_code == "GHA"
        assert updated.numeric_code == "288"
        assert updated.display_order == 5
        assert updated.metadata == {"source": "updated"}

    def test_empty_update_returns_persisted_record(self):
        country = make_country()
        country.country_name = "Unsaved in-memory change"

        result = service.update_payment_provider_country(country)

        assert result.country_name == "Nigeria"

    def test_updates_provider_by_instance(self):
        country = make_country()
        new_provider = PaymentProviderFactory(enabled=True)

        updated = service.update_payment_provider_country(
            country,
            provider=new_provider,
        )

        assert updated.provider_id == new_provider.pk

    def test_updates_provider_by_id(self):
        country = make_country()
        new_provider = PaymentProviderFactory(enabled=True)

        updated = service.update_payment_provider_country(
            country,
            provider_id=new_provider.pk,
        )

        assert updated.provider_id == new_provider.pk

    def test_update_fields_accepts_mapping(self):
        country = make_country()

        updated = service.update_payment_provider_country_fields(
            country,
            {"country_name": "Federal Republic of Nigeria"},
        )

        assert updated.country_name == "Federal Republic of Nigeria"

    @pytest.mark.parametrize("fields", [None, [], "invalid"])
    def test_update_fields_rejects_non_mapping(self, fields):
        country = make_country()

        with pytest.raises(ValidationError):
            service.update_payment_provider_country_fields(country, fields)

    def test_update_rejects_unknown_field(self):
        country = make_country()

        with pytest.raises(ValidationError):
            service.update_payment_provider_country(
                country,
                unsupported_field="value",
            )

    def test_invalid_update_does_not_persist_changes(self):
        country = make_country()

        with pytest.raises(ValidationError):
            service.update_payment_provider_country(
                country,
                country_code="INVALID",
            )

        country.refresh_from_db()
        assert country.country_code == "NG"

    def test_rejects_unsaved_country_instance(self):
        country = PaymentProviderCountry(
            provider=PaymentProviderFactory(enabled=True),
            country_code="NG",
            country_name="Nigeria",
        )

        with pytest.raises(ValidationError):
            service.update_payment_provider_country(
                country,
                country_name="Updated",
            )

    def test_rejects_non_country_instance(self):
        with pytest.raises(ValidationError):
            service.update_payment_provider_country(
                object(),
                country_name="Updated",
            )

    def test_rejects_deleted_country_instance(self):
        country = make_country()
        country.delete()

        with pytest.raises(ValidationError):
            service.update_payment_provider_country(
                country,
                country_name="Updated",
            )

    def test_rejects_update_that_creates_duplicate_provider_country_pair(self):
        provider = PaymentProviderFactory(enabled=True)
        first = make_country(provider=provider, country_code="NG")
        second = make_country(
            provider=provider,
            country_code="GH",
            country_name="Ghana",
        )

        with pytest.raises(ValidationError):
            service.update_payment_provider_country(
                second,
                country_code=first.country_code,
            )

        second.refresh_from_db()
        assert second.country_code == "GH"


class TestPaymentProviderCountryDeletion:
    def test_deletes_existing_country(self):
        country = make_country()
        country_id = country.pk

        result = service.delete_payment_provider_country(country)

        assert result is True
        assert not PaymentProviderCountry.objects.filter(pk=country_id).exists()

    def test_rejects_unsaved_country(self):
        country = PaymentProviderCountry(
            provider=PaymentProviderFactory(enabled=True),
            country_code="NG",
            country_name="Nigeria",
        )

        with pytest.raises(ValidationError):
            service.delete_payment_provider_country(country)

    def test_rejects_deleted_country(self):
        country = make_country()
        country.delete()

        with pytest.raises(ValidationError):
            service.delete_payment_provider_country(country)


class TestPaymentProviderCountryActivation:
    def test_activates_eligible_country(self):
        country = make_country(
            status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        )

        result = service.activate_payment_provider_country(country)

        result.refresh_from_db()
        assert result.is_active is True
        assert result.status == PaymentProviderCountry.CoverageStatus.ACTIVE

    def test_activation_is_idempotent(self):
        country = make_active_country()

        result = service.activate_payment_provider_country(country)

        assert result.is_active is True

    def test_rejects_activation_when_status_is_not_active(self):
        country = make_country()

        with pytest.raises(ValidationError):
            service.activate_payment_provider_country(country)

        country.refresh_from_db()
        assert country.is_active is False

    def test_rejects_activation_for_inactive_provider(self):
        provider = PaymentProviderFactory(inactive=True)
        country = make_country(
            provider=provider,
            status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        )

        with pytest.raises(ValidationError):
            service.activate_payment_provider_country(country)

        country.refresh_from_db()
        assert country.is_active is False

    def test_rejects_activation_for_disabled_provider(self):
        provider = PaymentProviderFactory(disabled=True)
        country = make_country(
            provider=provider,
            status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        )

        with pytest.raises(ValidationError):
            service.activate_payment_provider_country(country)

        country.refresh_from_db()
        assert country.is_active is False

    def test_rejects_activation_before_effective_start(self):
        country = make_country(
            status=PaymentProviderCountry.CoverageStatus.ACTIVE,
            effective_from=timezone.now() + timedelta(days=1),
        )

        with pytest.raises(ValidationError):
            service.activate_payment_provider_country(country)

    def test_rejects_activation_after_effective_expiration(self):
        country = make_country(
            status=PaymentProviderCountry.CoverageStatus.ACTIVE,
            effective_until=timezone.now() - timedelta(days=1),
        )

        with pytest.raises(ValidationError):
            service.activate_payment_provider_country(country)

    def test_deactivates_active_country(self):
        country = make_active_country()

        result = service.deactivate_payment_provider_country(country)

        result.refresh_from_db()
        assert result.is_active is False

    def test_deactivation_is_idempotent(self):
        country = make_country()

        result = service.deactivate_payment_provider_country(country)

        assert result.is_active is False

    def test_setting_non_active_status_deactivates_country(self):
        country = make_active_country()

        result = service.set_payment_provider_country_status(
            country,
            PaymentProviderCountry.CoverageStatus.SUSPENDED,
        )

        result.refresh_from_db()
        assert result.status == PaymentProviderCountry.CoverageStatus.SUSPENDED
        assert result.is_active is False

    def test_setting_active_status_does_not_activate_country(self):
        country = make_country()

        result = service.set_payment_provider_country_status(
            country,
            PaymentProviderCountry.CoverageStatus.ACTIVE,
        )

        assert result.status == PaymentProviderCountry.CoverageStatus.ACTIVE
        assert result.is_active is False

    def test_setting_same_status_is_idempotent(self):
        country = make_country()

        result = service.set_payment_provider_country_status(
            country,
            PaymentProviderCountry.CoverageStatus.PENDING,
        )

        assert result.status == PaymentProviderCountry.CoverageStatus.PENDING

    def test_rejects_invalid_status(self):
        country = make_country()

        with pytest.raises(ValidationError):
            service.set_payment_provider_country_status(country, "UNKNOWN")

    def test_approves_country_without_activating_it(self):
        country = make_country()

        result = service.approve_payment_provider_country(country)

        result.refresh_from_db()
        assert result.status == PaymentProviderCountry.CoverageStatus.ACTIVE
        assert result.is_active is False

    def test_approves_and_activates_eligible_country(self):
        country = make_country()

        result = service.approve_payment_provider_country(
            country,
            activate=True,
        )

        result.refresh_from_db()
        assert result.status == PaymentProviderCountry.CoverageStatus.ACTIVE
        assert result.is_active is True

    def test_approval_activation_rejects_ineligible_provider(self):
        provider = PaymentProviderFactory(disabled=True)
        country = make_country(provider=provider)

        with pytest.raises(ValidationError):
            service.approve_payment_provider_country(
                country,
                activate=True,
            )

        country.refresh_from_db()
        assert country.status == PaymentProviderCountry.CoverageStatus.PENDING
        assert country.is_active is False

    def test_approval_rejects_non_boolean_activate_argument(self):
        country = make_country()

        with pytest.raises(ValidationError):
            service.approve_payment_provider_country(
                country,
                activate="yes",
            )

    def test_suspend_changes_status_and_deactivates_country(self):
        country = make_active_country()

        result = service.suspend_payment_provider_country(country)

        result.refresh_from_db()
        assert result.status == PaymentProviderCountry.CoverageStatus.SUSPENDED
        assert result.is_active is False

    def test_restrict_changes_status_and_deactivates_country(self):
        country = make_active_country()

        result = service.restrict_payment_provider_country(country)

        result.refresh_from_db()
        assert result.status == PaymentProviderCountry.CoverageStatus.RESTRICTED
        assert result.is_active is False


class TestPaymentProviderCountryOperationSupport:
    def test_updates_selected_operation_flags(self):
        country = make_country()

        result = service.set_payment_provider_country_operation_support(
            country,
            supports_collections=False,
            supports_payouts=True,
        )

        result.refresh_from_db()
        assert result.supports_collections is False
        assert result.supports_payouts is True
        assert result.supports_refunds is True
        assert result.supports_cross_border is False

    def test_ignores_none_operation_values(self):
        country = make_country(supports_payouts=False)

        result = service.set_payment_provider_country_operation_support(
            country,
            supports_collections=None,
            supports_payouts=True,
        )

        assert result.supports_payouts is True

    def test_no_operation_values_returns_persisted_record(self):
        country = make_country()

        result = service.set_payment_provider_country_operation_support(country)

        assert result.pk == country.pk

    @pytest.mark.parametrize(
        "field",
        [
            "supports_collections",
            "supports_payouts",
            "supports_refunds",
            "supports_cross_border",
        ],
    )
    def test_rejects_non_boolean_operation_values(self, field):
        country = make_country()

        with pytest.raises(ValidationError):
            service.set_payment_provider_country_operation_support(
                country,
                **{field: 1},
            )


class TestPaymentProviderCountryEffectivePeriod:
    def test_updates_effective_period(self):
        country = make_country()
        start = timezone.now() - timedelta(days=2)
        end = timezone.now() + timedelta(days=10)

        result = service.update_payment_provider_country_effective_period(
            country,
            effective_from=start,
            effective_until=end,
        )

        assert result.effective_from == start
        assert result.effective_until == end

    def test_rejects_invalid_effective_period(self):
        country = make_country()
        start = timezone.now() + timedelta(days=2)
        end = timezone.now() + timedelta(days=1)

        with pytest.raises(ValidationError):
            service.update_payment_provider_country_effective_period(
                country,
                effective_from=start,
                effective_until=end,
            )

        country.refresh_from_db()
        assert country.effective_from is None
        assert country.effective_until is None

    def test_call_with_defaults_clears_both_effective_dates(self):
        country = make_country(
            effective_from=timezone.now() - timedelta(days=1),
            effective_until=timezone.now() + timedelta(days=1),
        )

        result = service.update_payment_provider_country_effective_period(
            country,
        )

        assert result.effective_from is None
        assert result.effective_until is None


class TestPaymentProviderCountryMetadata:
    def test_merges_metadata_by_default(self):
        country = make_country(metadata={"existing": "value"})

        result = service.update_payment_provider_country_metadata(
            country,
            {"added": "value"},
        )

        assert result.metadata == {
            "existing": "value",
            "added": "value",
        }

    def test_replaces_metadata_when_requested(self):
        country = make_country(metadata={"existing": "value"})

        result = service.update_payment_provider_country_metadata(
            country,
            {"replacement": True},
            replace=True,
        )

        assert result.metadata == {"replacement": True}

    def test_rejects_non_mapping_metadata(self):
        country = make_country()

        with pytest.raises(ValidationError):
            service.update_payment_provider_country_metadata(
                country,
                ["invalid"],
            )

    def test_rejects_non_boolean_replace_argument(self):
        country = make_country()

        with pytest.raises(ValidationError):
            service.update_payment_provider_country_metadata(
                country,
                {"key": "value"},
                replace="yes",
            )

    def test_removes_selected_metadata_keys(self):
        country = make_country(
            metadata={
                "keep": "value",
                "remove": "value",
                "also_remove": True,
            }
        )

        result = service.remove_payment_provider_country_metadata_keys(
            country,
            ["remove", "also_remove"],
        )

        assert result.metadata == {"keep": "value"}

    def test_removing_missing_metadata_key_is_safe(self):
        country = make_country(metadata={"keep": "value"})

        result = service.remove_payment_provider_country_metadata_keys(
            country,
            ["missing"],
        )

        assert result.metadata == {"keep": "value"}

    @pytest.mark.parametrize("keys", ["single-key", b"key", None])
    def test_rejects_invalid_key_iterables(self, keys):
        country = make_country()

        with pytest.raises(ValidationError):
            service.remove_payment_provider_country_metadata_keys(
                country,
                keys,
            )

    @pytest.mark.parametrize("keys", [[""], ["  "], [None], [1]])
    def test_rejects_invalid_metadata_key_values(self, keys):
        country = make_country()

        with pytest.raises(ValidationError):
            service.remove_payment_provider_country_metadata_keys(
                country,
                keys,
            )

    def test_clear_metadata_removes_all_entries(self):
        country = make_country(metadata={"one": 1, "two": 2})

        result = service.clear_payment_provider_country_metadata(country)

        assert result.metadata == {}

    def test_metadata_changes_are_persisted(self):
        country = make_country()

        service.update_payment_provider_country_metadata(
            country,
            {"configuration": {"enabled": True}},
        )

        country.refresh_from_db()
        assert country.metadata == {"configuration": {"enabled": True}}


class TestPaymentProviderCountryDisplayOrderAndProvider:
    @pytest.mark.parametrize("display_order", [0, 1, 100])
    def test_updates_display_order(self, display_order):
        country = make_country()

        result = service.update_payment_provider_country_display_order(
            country,
            display_order,
        )

        assert result.display_order == display_order

    @pytest.mark.parametrize("display_order", [-1, True, 1.5, "2"])
    def test_rejects_invalid_display_order(self, display_order):
        country = make_country()

        with pytest.raises(ValidationError):
            service.update_payment_provider_country_display_order(
                country,
                display_order,
            )

    def test_reassigns_country_to_another_provider(self):
        country = make_country()
        new_provider = PaymentProviderFactory(enabled=True)

        result = service.update_payment_provider_country_provider(
            country,
            new_provider,
        )

        assert result.provider_id == new_provider.pk

    def test_rejects_invalid_provider_reassignment(self):
        country = make_country()

        with pytest.raises(ValidationError):
            service.update_payment_provider_country_provider(
                country,
                object(),
            )


class TestPaymentProviderCountryBulkOperations:
    def test_bulk_activates_eligible_countries(self):
        provider = PaymentProviderFactory(enabled=True)
        first = make_country(
            provider=provider,
            country_code="NG",
            status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        )
        second = make_country(
            provider=provider,
            country_code="GH",
            country_name="Ghana",
            status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        )

        count = service.bulk_activate_payment_provider_countries(
            [first, second]
        )

        assert count == 2
        first.refresh_from_db()
        second.refresh_from_db()
        assert first.is_active is True
        assert second.is_active is True

    def test_bulk_deactivates_active_countries(self):
        provider = PaymentProviderFactory(enabled=True)
        first = make_active_country(provider=provider, country_code="NG")
        second = make_active_country(
            provider=provider,
            country_code="GH",
            country_name="Ghana",
        )

        count = service.bulk_deactivate_payment_provider_countries(
            [first, second]
        )

        assert count == 2
        first.refresh_from_db()
        second.refresh_from_db()
        assert first.is_active is False
        assert second.is_active is False

    def test_bulk_activation_skips_already_active_records(self):
        country = make_active_country()

        assert service.bulk_activate_payment_provider_countries([country]) == 0

    def test_bulk_deactivation_skips_already_inactive_records(self):
        country = make_country()

        assert service.bulk_deactivate_payment_provider_countries([country]) == 0

    def test_bulk_operations_return_zero_for_empty_iterables(self):
        assert service.bulk_activate_payment_provider_countries([]) == 0
        assert service.bulk_deactivate_payment_provider_countries([]) == 0

    @pytest.mark.parametrize("value", ["invalid", b"invalid", None])
    def test_bulk_operations_reject_invalid_iterables(self, value):
        with pytest.raises(ValidationError):
            service.bulk_activate_payment_provider_countries(value)

    def test_bulk_activation_rejects_non_country_items(self):
        country = make_country()

        with pytest.raises(ValidationError):
            service.bulk_activate_payment_provider_countries(
                [country, object()]
            )

    def test_bulk_deactivation_rejects_non_country_items(self):
        with pytest.raises(ValidationError):
            service.bulk_deactivate_payment_provider_countries([object()])

    def test_bulk_activation_returns_zero_for_only_unsaved_instances(self):
        unsaved = PaymentProviderCountry(
            provider=PaymentProviderFactory(enabled=True),
            country_code="NG",
            country_name="Nigeria",
        )

        assert service.bulk_activate_payment_provider_countries([unsaved]) == 0

    def test_bulk_activation_rejects_missing_persisted_records(self):
        country = make_country(
            status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        )
        country.delete()

        with pytest.raises(ValidationError):
            service.bulk_activate_payment_provider_countries([country])

    def test_bulk_activation_is_atomic_when_a_country_is_ineligible(self):
        provider = PaymentProviderFactory(enabled=True)
        eligible = make_country(
            provider=provider,
            country_code="NG",
            status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        )
        ineligible = make_country(
            provider=provider,
            country_code="GH",
            country_name="Ghana",
            status=PaymentProviderCountry.CoverageStatus.PENDING,
        )

        with pytest.raises(ValidationError):
            service.bulk_activate_payment_provider_countries(
                [eligible, ineligible]
            )

        eligible.refresh_from_db()
        ineligible.refresh_from_db()
        assert eligible.is_active is False
        assert ineligible.is_active is False

    def test_bulk_activation_updates_only_changed_records(self):
        active = make_active_country()
        inactive = make_country(
            provider=active.provider,
            country_code="GH",
            country_name="Ghana",
            status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        )

        with patch.object(
            PaymentProviderCountry.objects,
            "bulk_update",
            wraps=PaymentProviderCountry.objects.bulk_update,
        ) as bulk_update:
            count = service.bulk_activate_payment_provider_countries(
                [active, inactive]
            )

        assert count == 1
        bulk_update.assert_called_once()


class TestPaymentProviderCountrySerialization:
    def test_returns_complete_service_data(self):
        country = make_active_country(
            metadata={"region": "west-africa"},
            supports_payouts=True,
            supports_cross_border=True,
            display_order=4,
        )

        data = service.get_payment_provider_country_service_data(country)

        assert data["id"] == str(country.pk)
        assert data["provider_id"] == str(country.provider_id)
        assert data["provider_code"] == country.provider.code
        assert data["provider_name"] == country.provider.name
        assert data["country_code"] == "NG"
        assert data["country_name"] == "Nigeria"
        assert data["status"] == PaymentProviderCountry.CoverageStatus.ACTIVE
        assert data["status_display"] == country.get_status_display()
        assert data["is_active"] is True
        assert data["is_currently_effective"] is True
        assert data["is_available"] is True
        assert data["supports_collections"] is True
        assert data["supports_payouts"] is True
        assert data["supports_refunds"] is True
        assert data["supports_cross_border"] is True
        assert data["display_order"] == 4
        assert data["effective_from"] is None
        assert data["effective_until"] is None
        assert data["metadata"] == {"region": "west-africa"}
        assert data["created_at"] == country.created_at
        assert data["updated_at"] == country.updated_at

    def test_service_data_returns_a_copy_of_metadata(self):
        country = make_country(metadata={"region": "west-africa"})

        data = service.get_payment_provider_country_service_data(country)
        data["metadata"]["region"] = "changed"

        country.refresh_from_db()
        assert country.metadata["region"] == "west-africa"

    def test_service_data_rejects_invalid_instance(self):
        with pytest.raises(ValidationError):
            service.get_payment_provider_country_service_data(object())


class TestPaymentProviderCountryRetrieval:
    def test_get_by_id_or_raise_returns_record(self):
        country = make_country()

        result = service.get_payment_provider_country_by_id_or_raise(country.pk)

        assert result.pk == country.pk

    def test_get_by_id_or_raise_rejects_unknown_id(self):
        with pytest.raises(ValidationError):
            service.get_payment_provider_country_by_id_or_raise(
                "00000000-0000-0000-0000-000000000001"
            )

    def test_get_by_provider_and_code_or_raise_returns_record(self):
        country = make_country()

        result = service.get_payment_provider_country_by_provider_and_code_or_raise(
            country.provider_id,
            "ng",
        )

        assert result.pk == country.pk

    def test_get_by_provider_and_code_or_raise_rejects_missing_record(self):
        provider = PaymentProviderFactory(enabled=True)

        with pytest.raises(ValidationError):
            service.get_payment_provider_country_by_provider_and_code_or_raise(
                provider.pk,
                "NG",
            )

    def test_get_by_code_or_none_returns_matching_record(self):
        country = make_country()

        result = service.get_payment_provider_country_by_code_or_none("NG")

        assert result.pk == country.pk

    def test_get_by_code_or_none_returns_none_when_missing(self):
        assert service.get_payment_provider_country_by_code_or_none("XX") is None

    def test_get_by_identifier_returns_matching_record(self):
        country = make_country()

        result = service.get_payment_provider_country_by_identifier(country.pk)

        assert result.pk == country.pk

    def test_get_by_identifier_returns_none_when_missing(self):
        result = service.get_payment_provider_country_by_identifier(
            "00000000-0000-0000-0000-000000000001"
        )

        assert result is None

    def test_provider_service_delegates_to_selector(self):
        with patch.object(
            service,
            "get_payment_provider_countries_by_provider",
            return_value="provider-queryset",
        ) as selector:
            result = service.get_payment_provider_countries_by_provider_service(
                "provider-id"
            )

        assert result == "provider-queryset"
        selector.assert_called_once_with("provider-id")

    def test_status_service_delegates_to_selector(self):
        with patch.object(
            service,
            "get_payment_provider_countries_by_status",
            return_value="status-queryset",
        ) as selector:
            result = service.get_payment_provider_countries_by_status_service(
                PaymentProviderCountry.CoverageStatus.ACTIVE
            )

        assert result == "status-queryset"
        selector.assert_called_once_with(
            PaymentProviderCountry.CoverageStatus.ACTIVE
        )

    def test_status_service_rejects_invalid_status(self):
        with pytest.raises(ValidationError):
            service.get_payment_provider_countries_by_status_service("UNKNOWN")

    def test_country_code_service_delegates_to_selector(self):
        with patch.object(
            service,
            "get_payment_provider_countries_by_country_code",
            return_value="country-queryset",
        ) as selector:
            result = service.get_payment_provider_countries_by_country_code_service(
                "NG"
            )

        assert result == "country-queryset"
        selector.assert_called_once_with("NG")

    @pytest.mark.parametrize("country_code", ["", " ", None, 1])
    def test_country_code_service_returns_empty_queryset_for_invalid_code(
        self,
        country_code,
    ):
        result = service.get_payment_provider_countries_by_country_code_service(
            country_code
        )

        assert result.count() == 0


class TestPaymentProviderCountryManagementAndExport:
    def test_management_includes_inactive_records_by_default(self):
        active = make_active_country()
        inactive = make_country(
            provider=PaymentProviderFactory(enabled=True),
            country_code="GH",
            country_name="Ghana",
        )

        result = service.get_payment_provider_countries_for_management()

        assert set(result.values_list("pk", flat=True)) == {
            active.pk,
            inactive.pk,
        }

    def test_management_can_exclude_inactive_records(self):
        active = make_active_country()
        make_country(
            provider=PaymentProviderFactory(enabled=True),
            country_code="GH",
            country_name="Ghana",
        )

        result = service.get_payment_provider_countries_for_management(
            include_inactive=False,
        )

        assert list(result) == [active]

    def test_management_can_filter_by_provider(self):
        provider = PaymentProviderFactory(enabled=True)
        expected = make_country(provider=provider)
        make_country(provider=PaymentProviderFactory(enabled=True))

        result = service.get_payment_provider_countries_for_management(
            provider_id=provider.pk,
        )

        assert list(result) == [expected]

    def test_selection_returns_available_countries(self):
        expected = make_active_country()

        with patch.object(
            service,
            "get_available_payment_provider_countries",
            return_value="available-queryset",
        ) as selector:
            result = service.get_payment_provider_countries_for_selection(
                provider_id=expected.provider_id,
                operation="collections",
            )

        assert result == "available-queryset"
        selector.assert_called_once_with(
            provider_id=expected.provider_id,
            operation="collections",
        )

    def test_selection_returns_empty_queryset_for_unknown_operation(self):
        make_country()

        result = service.get_payment_provider_countries_for_selection(
            operation="unsupported",
        )

        assert result.count() == 0

    def test_selection_without_operation_delegates_to_selector(self):
        with patch.object(
            service,
            "get_available_payment_provider_countries",
            return_value="available-queryset",
        ) as selector:
            result = service.get_payment_provider_countries_for_selection()

        assert result == "available-queryset"
        selector.assert_called_once_with(
            provider_id=None,
            operation=None,
        )

    def test_export_excludes_inactive_records_by_default(self):
        active = make_active_country()
        make_country(
            provider=PaymentProviderFactory(enabled=True),
            country_code="GH",
            country_name="Ghana",
        )

        result = service.get_payment_provider_countries_for_export()

        assert list(result) == [active]

    def test_export_can_include_inactive_records(self):
        active = make_active_country()
        inactive = make_country(
            provider=PaymentProviderFactory(enabled=True),
            country_code="GH",
            country_name="Ghana",
        )

        result = service.get_payment_provider_countries_for_export(
            include_inactive=True,
        )

        assert set(result.values_list("pk", flat=True)) == {
            active.pk,
            inactive.pk,
        }

    def test_export_can_filter_by_provider(self):
        provider = PaymentProviderFactory(enabled=True)
        expected = make_active_country(provider=provider)
        make_active_country(
            provider=PaymentProviderFactory(enabled=True),
            country_code="GH",
            country_name="Ghana",
        )

        result = service.get_payment_provider_countries_for_export(
            provider_id=provider.pk,
        )

        assert list(result) == [expected]


class TestPaymentProviderCountryAvailabilityQueries:
    def test_active_service_delegates_to_selector(self):
        with patch.object(
            service,
            "get_active_payment_provider_countries",
            return_value="active-queryset",
        ) as selector:
            result = service.get_active_payment_provider_countries_service()

        assert result == "active-queryset"
        selector.assert_called_once_with()

    def test_available_service_delegates_to_selector(self):
        with patch.object(
            service,
            "get_available_payment_provider_countries",
            return_value="available-queryset",
        ) as selector:
            result = service.get_available_payment_provider_countries_service(
                provider_id="provider-id",
                country_code="NG",
                operation="payouts",
            )

        assert result == "available-queryset"
        selector.assert_called_once_with(
            provider_id="provider-id",
            country_code="NG",
            operation="payouts",
        )

    def test_available_service_returns_empty_for_unknown_operation(self):
        make_country()

        result = service.get_available_payment_provider_countries_service(
            operation="unsupported",
        )

        assert result.count() == 0

    def test_effective_service_delegates_to_selector(self):
        with patch.object(
            service,
            "get_effective_payment_provider_countries",
            return_value="effective-queryset",
        ) as selector:
            result = service.get_effective_payment_provider_countries_service(
                provider_id="provider-id",
            )

        assert result == "effective-queryset"
        selector.assert_called_once_with("provider-id")

    def test_expired_service_delegates_to_selector(self):
        with patch.object(
            service,
            "get_expired_payment_provider_countries",
            return_value="expired-queryset",
        ) as selector:
            result = service.get_expired_payment_provider_countries_service(
                provider_id="provider-id",
            )

        assert result == "expired-queryset"
        selector.assert_called_once_with("provider-id")

    def test_future_service_delegates_to_selector(self):
        with patch.object(
            service,
            "get_future_payment_provider_countries",
            return_value="future-queryset",
        ) as selector:
            result = service.get_future_payment_provider_countries_service(
                provider_id="provider-id",
            )

        assert result == "future-queryset"
        selector.assert_called_once_with("provider-id")

    def test_effective_query_returns_records_with_current_effective_period(self):
        expected = make_country(
            effective_from=timezone.now() - timedelta(days=1),
            effective_until=timezone.now() + timedelta(days=1),
        )
        make_country(
            provider=PaymentProviderFactory(enabled=True),
            country_code="GH",
            country_name="Ghana",
            effective_from=timezone.now() + timedelta(days=2),
        )

        result = service.get_effective_payment_provider_countries_service()

        assert list(result) == [expected]

    def test_expired_query_returns_expired_records(self):
        expected = make_country(
            effective_until=timezone.now() - timedelta(days=1),
        )
        make_country(
            provider=PaymentProviderFactory(enabled=True),
            country_code="GH",
            country_name="Ghana",
            effective_until=timezone.now() + timedelta(days=1),
        )

        result = service.get_expired_payment_provider_countries_service()

        assert list(result) == [expected]

    def test_future_query_returns_future_records(self):
        expected = make_country(
            effective_from=timezone.now() + timedelta(days=1),
        )
        make_country(
            provider=PaymentProviderFactory(enabled=True),
            country_code="GH",
            country_name="Ghana",
        )

        result = service.get_future_payment_provider_countries_service()

        assert list(result) == [expected]


class TestPaymentProviderCountryOperationQueries:
    def test_supporting_operation_delegates_to_selector(self):
        with patch.object(
            service,
            "get_payment_provider_countries_for_operation",
            return_value="operation-queryset",
        ) as selector:
            result = service.get_payment_provider_countries_supporting_operation(
                "payouts",
                provider_id="provider-id",
            )

        assert result == "operation-queryset"
        selector.assert_called_once_with(
            "payouts",
            provider_id="provider-id",
        )

    def test_unknown_supporting_operation_returns_empty_queryset(self):
        make_country()

        result = service.get_payment_provider_countries_supporting_operation(
            "unsupported",
        )

        assert result.count() == 0

    @pytest.mark.parametrize(
        "operation,selector_name",
        [
            ("collections", "get_payment_provider_countries_supporting_collections"),
            ("payouts", "get_payment_provider_countries_supporting_payouts"),
            ("refunds", "get_payment_provider_countries_supporting_refunds"),
            (
                "cross_border",
                "get_payment_provider_countries_supporting_cross_border",
            ),
        ],
    )
    def test_operation_specific_services_delegate_to_selectors(
        self,
        operation,
        selector_name,
    ):
        service_function = {
            "collections": service.get_payment_provider_countries_supporting_collections_service,
            "payouts": service.get_payment_provider_countries_supporting_payouts_service,
            "refunds": service.get_payment_provider_countries_supporting_refunds_service,
            "cross_border": service.get_payment_provider_countries_supporting_cross_border_service,
        }[operation]

        with patch.object(
            service,
            selector_name,
            return_value="operation-queryset",
        ) as selector:
            result = service_function(provider_id="provider-id")

        assert result == "operation-queryset"
        selector.assert_called_once_with("provider-id")

    def test_for_operation_service_delegates_with_available_only(self):
        with patch.object(
            service,
            "get_payment_provider_countries_for_operation",
            return_value="operation-queryset",
        ) as selector:
            result = service.get_payment_provider_countries_for_operation_service(
                "refunds",
                provider_id="provider-id",
                available_only=True,
            )

        assert result == "operation-queryset"
        selector.assert_called_once_with(
            "refunds",
            provider_id="provider-id",
            available_only=True,
        )

    def test_for_operation_service_rejects_non_boolean_available_only(self):
        with pytest.raises(ValidationError):
            service.get_payment_provider_countries_for_operation_service(
                "collections",
                available_only=1,
            )

    def test_for_operation_service_returns_empty_for_unknown_operation(self):
        make_country()

        result = service.get_payment_provider_countries_for_operation_service(
            "unsupported",
        )

        assert result.count() == 0

    @pytest.mark.parametrize(
        "operation,field",
        [
            ("collections", "supports_collections"),
            ("payouts", "supports_payouts"),
            ("refunds", "supports_refunds"),
            ("cross_border", "supports_cross_border"),
        ],
    )
    def test_operation_support_queries_filter_records(self, operation, field):
        expected = make_country(**{field: True})
        make_country(
            provider=PaymentProviderFactory(enabled=True),
            country_code="GH",
            country_name="Ghana",
            **{field: False},
        )

        result = service.get_payment_provider_countries_supporting_operation(
            operation,
        )

        assert list(result) == [expected]


class TestPaymentProviderCountrySearchAndFiltering:
    def test_search_service_delegates_to_selector(self):
        with patch.object(
            service,
            "search_payment_provider_countries",
            return_value="search-queryset",
        ) as selector:
            result = service.search_payment_provider_countries_for_management(
                "Nigeria",
            )

        assert result == "search-queryset"
        selector.assert_called_once_with("Nigeria")

    def test_search_finds_country_code(self):
        country = make_country()

        result = service.search_payment_provider_countries_for_management("NG")

        assert country in result

    def test_search_finds_country_name(self):
        country = make_country()

        result = service.search_payment_provider_countries_for_management(
            "Nigeria",
        )

        assert country in result

    def test_filter_service_delegates_to_selector(self):
        queryset = PaymentProviderCountry.objects.all()

        with patch.object(
            service,
            "filter_payment_provider_countries",
            return_value="filtered-queryset",
        ) as selector:
            result = service.filter_payment_provider_countries_for_management(
                queryset,
                country_code="NG",
                is_active=True,
            )

        assert result == "filtered-queryset"
        selector.assert_called_once_with(
            queryset,
            country_code="NG",
            is_active=True,
        )

    def test_filter_accepts_default_queryset(self):
        country = make_country()

        result = service.filter_payment_provider_countries_for_management(
            country_code="NG",
        )

        assert list(result) == [country]

    def test_filter_accepts_custom_queryset(self):
        expected = make_country()
        make_country(
            provider=PaymentProviderFactory(enabled=True),
            country_code="GH",
            country_name="Ghana",
        )
        queryset = PaymentProviderCountry.objects.filter(pk=expected.pk)

        result = service.filter_payment_provider_countries_for_management(
            queryset,
            country_name="Nigeria",
        )

        assert list(result) == [expected]

    def test_filter_rejects_unknown_filter(self):
        with pytest.raises(ValidationError):
            service.filter_payment_provider_countries_for_management(
                unsupported_filter=True,
            )

    @pytest.mark.parametrize(
        "field",
        [
            "is_active",
            "supports_collections",
            "supports_payouts",
            "supports_refunds",
            "supports_cross_border",
            "effective_only",
            "available_only",
        ],
    )
    def test_filter_rejects_non_boolean_flags(self, field):
        with pytest.raises(ValidationError):
            service.filter_payment_provider_countries_for_management(
                **{field: 1},
            )

    def test_filter_rejects_invalid_status(self):
        with pytest.raises(ValidationError):
            service.filter_payment_provider_countries_for_management(
                status="INVALID",
            )

    def test_filter_accepts_valid_status(self):
        expected = make_country()

        result = service.filter_payment_provider_countries_for_management(
            status=PaymentProviderCountry.CoverageStatus.PENDING,
        )

        assert list(result) == [expected]

    def test_filter_can_filter_by_active_flag(self):
        expected = make_active_country()
        make_country(
            provider=PaymentProviderFactory(enabled=True),
            country_code="GH",
            country_name="Ghana",
        )

        result = service.filter_payment_provider_countries_for_management(
            is_active=True,
        )

        assert list(result) == [expected]

    def test_filter_can_filter_by_operation_flag(self):
        expected = make_country(supports_payouts=True)

        result = service.filter_payment_provider_countries_for_management(
            supports_payouts=True,
        )

        assert list(result) == [expected]


class TestPaymentProviderCountryDisplayList:
    def test_display_list_delegates_to_selector(self):
        with patch.object(
            service,
            "get_payment_provider_country_display_list",
            return_value="display-queryset",
        ) as selector:
            result = service.get_payment_provider_country_display_list_service(
                provider_id="provider-id",
                active_only=True,
            )

        assert result == "display-queryset"
        selector.assert_called_once_with(
            "provider-id",
            active_only=True,
        )

    def test_display_list_rejects_non_boolean_active_only(self):
        with pytest.raises(ValidationError):
            service.get_payment_provider_country_display_list_service(
                active_only=1,
            )

    def test_display_list_orders_records_by_display_order(self):
        provider = PaymentProviderFactory(enabled=True)
        second = make_country(
            provider=provider,
            country_code="GH",
            country_name="Ghana",
            display_order=2,
        )
        first = make_country(
            provider=provider,
            country_code="NG",
            country_name="Nigeria",
            display_order=1,
        )

        result = service.get_payment_provider_country_display_list_service(
            provider_id=provider.pk,
        )

        assert list(result) == [first, second]

    def test_display_list_can_limit_to_active_records(self):
        provider = PaymentProviderFactory(enabled=True)
        active = make_active_country(provider=provider)
        make_country(
            provider=provider,
            country_code="GH",
            country_name="Ghana",
        )

        result = service.get_payment_provider_country_display_list_service(
            provider_id=provider.pk,
            active_only=True,
        )

        assert list(result) == [active]


class TestPaymentProviderCountryStatistics:
    def test_statistics_data_delegates_to_aggregate_selectors(self):
        with (
            patch.object(
                service,
                "get_payment_provider_country_count",
                return_value=7,
            ) as total_selector,
            patch.object(
                service,
                "get_payment_provider_country_status_counts",
                return_value={"ACTIVE": 5, "PENDING": 2},
            ) as status_selector,
            patch.object(
                service,
                "get_payment_provider_country_operation_counts",
                return_value={"collections": 7},
            ) as operation_selector,
        ):
            result = service.get_payment_provider_country_statistics_data(
                provider_id="provider-id",
            )

        assert result == {
            "total": 7,
            "by_status": {"ACTIVE": 5, "PENDING": 2},
            "by_operation": {"collections": 7},
        }
        total_selector.assert_called_once_with("provider-id")
        status_selector.assert_called_once_with("provider-id")
        operation_selector.assert_called_once_with("provider-id")

    def test_status_statistics_delegates_to_selector(self):
        with patch.object(
            service,
            "get_payment_provider_country_status_counts",
            return_value={"ACTIVE": 2},
        ) as selector:
            result = service.get_payment_provider_country_status_statistics_data(
                provider_id="provider-id",
            )

        assert result == {"ACTIVE": 2}
        selector.assert_called_once_with("provider-id")

    def test_operation_statistics_delegates_to_selector(self):
        with patch.object(
            service,
            "get_payment_provider_country_operation_counts",
            return_value={"collections": 2},
        ) as selector:
            result = service.get_payment_provider_country_operation_statistics_data(
                provider_id="provider-id",
            )

        assert result == {"collections": 2}
        selector.assert_called_once_with("provider-id")

    def test_counts_by_status_delegates_to_selector(self):
        with patch.object(
            service,
            "get_payment_provider_country_count_by_status",
            return_value={"ACTIVE": 2},
        ) as selector:
            result = service.get_payment_provider_country_counts_by_status(
                provider_id="provider-id",
            )

        assert result == {"ACTIVE": 2}
        selector.assert_called_once_with("provider-id")

    def test_counts_by_country_delegates_to_selector(self):
        with patch.object(
            service,
            "get_payment_provider_country_count_by_country",
            return_value=[{"country_code": "NG", "count": 2}],
        ) as selector:
            result = service.get_payment_provider_country_counts_by_country()

        assert result == [{"country_code": "NG", "count": 2}]
        selector.assert_called_once_with()

    def test_counts_by_provider_delegates_to_selector(self):
        with patch.object(
            service,
            "get_payment_provider_country_count_by_provider",
            return_value=[{"provider_id": "provider-id", "count": 2}],
        ) as selector:
            result = service.get_payment_provider_country_counts_by_provider()

        assert result == [{"provider_id": "provider-id", "count": 2}]
        selector.assert_called_once_with()

    def test_count_service_delegates_to_selector(self):
        with patch.object(
            service,
            "get_payment_provider_country_count",
            return_value=4,
        ) as selector:
            result = service.get_payment_provider_country_count_service(
                provider_id="provider-id",
            )

        assert result == 4
        selector.assert_called_once_with("provider-id")


class TestPaymentProviderCountryExistenceAndAvailability:
    def test_exists_service_delegates_to_selector(self):
        with patch.object(
            service,
            "payment_provider_country_exists",
            return_value=True,
        ) as selector:
            result = service.payment_provider_country_exists_service(
                "provider-id",
                "NG",
            )

        assert result is True
        selector.assert_called_once_with("provider-id", "NG")

    def test_is_available_service_delegates_to_selector(self):
        with patch.object(
            service,
            "payment_provider_country_is_available",
            return_value=True,
        ) as selector:
            result = service.payment_provider_country_is_available_service(
                "provider-id",
                "NG",
                operation="payouts",
            )

        assert result is True
        selector.assert_called_once_with(
            "provider-id",
            "NG",
            operation="payouts",
        )

    def test_is_available_returns_false_for_unknown_operation(self):
        result = service.payment_provider_country_is_available_service(
            "provider-id",
            "NG",
            operation="unsupported",
        )

        assert result is False

    def test_is_available_returns_false_when_selector_reports_unavailable(self):
        with patch.object(
            service,
            "payment_provider_country_is_available",
            return_value=False,
        ):
            result = service.payment_provider_country_is_available_service(
                "provider-id",
                "NG",
            )

        assert result is False


class TestPaymentProviderCountryBaseQuerysets:
    def test_optimized_queryset_service_delegates_to_selector(self):
        with patch.object(
            service,
            "get_payment_provider_country_queryset",
            return_value="optimized-queryset",
        ) as selector:
            result = service.get_payment_provider_country_queryset_for_service()

        assert result == "optimized-queryset"
        selector.assert_called_once_with()

    def test_all_countries_queryset_service_delegates_to_selector(self):
        with patch.object(
            service,
            "get_payment_provider_countries",
            return_value="countries-queryset",
        ) as selector:
            result = service.get_payment_provider_countries_queryset_for_service()

        assert result == "countries-queryset"
        selector.assert_called_once_with()

    def test_identifier_lookup_delegates_to_selector(self):
        country = make_country()

        with patch.object(
            service,
            "get_payment_provider_country_by_id",
            return_value=country,
        ) as selector:
            result = service.get_payment_provider_country_by_identifier(
                country.pk,
            )

        assert result is country
        selector.assert_called_once_with(country.pk)

    def test_identifier_lookup_returns_none_when_not_found(self):
        with patch.object(
            service,
            "get_payment_provider_country_by_id",
            return_value=None,
        ) as selector:
            result = service.get_payment_provider_country_by_identifier(
                "missing-id",
            )

        assert result is None
        selector.assert_called_once_with("missing-id")