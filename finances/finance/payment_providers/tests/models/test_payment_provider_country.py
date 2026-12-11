from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.utils import timezone

from core.finance.payment_providers.models.provider_coverage.payment_provider_country import (
    PaymentProviderCountry,
)
from core.finance.payment_providers.tests.factories.payment_provider_country_factory import (
    PaymentProviderCountryFactory,
    PaymentProviderSubFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderCountryFactory:
    def test_factory_creates_valid_country(self):
        country = PaymentProviderCountryFactory()

        assert country.pk is not None
        assert country.provider_id is not None
        assert country.country_code
        assert country.country_name
        assert country.status == PaymentProviderCountry.CoverageStatus.PENDING
        assert country.is_active is False
        assert country.metadata == {}

    def test_factory_creates_active_country(self):
        country = PaymentProviderCountryFactory(active=True)

        assert country.is_active is True
        assert country.status == PaymentProviderCountry.CoverageStatus.ACTIVE
        assert country.provider.is_active is True
        assert country.provider.is_enabled is True
        assert country.is_available is True

    @pytest.mark.parametrize(
        ("trait", "expected_status"),
        [
            ("inactive", PaymentProviderCountry.CoverageStatus.INACTIVE),
            ("pending", PaymentProviderCountry.CoverageStatus.PENDING),
            ("suspended", PaymentProviderCountry.CoverageStatus.SUSPENDED),
            ("restricted", PaymentProviderCountry.CoverageStatus.RESTRICTED),
        ],
    )
    def test_factory_status_traits(self, trait, expected_status):
        country = PaymentProviderCountryFactory(**{trait: True})

        assert country.status == expected_status
        assert country.is_active is False

    def test_factory_supports_all_operations_trait(self):
        country = PaymentProviderCountryFactory(
            supports_all_operations=True
        )

        assert country.supports_collections is True
        assert country.supports_payouts is True
        assert country.supports_refunds is True
        assert country.supports_cross_border is True

    def test_factory_creates_expired_country(self):
        country = PaymentProviderCountryFactory(expired=True)

        assert country.effective_from < timezone.now()
        assert country.effective_until < timezone.now()
        assert country.is_currently_effective is False
        assert country.is_available is False

    def test_factory_creates_future_country(self):
        country = PaymentProviderCountryFactory(future=True)

        assert country.effective_from > timezone.now()
        assert country.is_currently_effective is False
        assert country.is_available is False

    def test_factory_can_override_fields(self):
        country = PaymentProviderCountryFactory(
            country_code="GH",
            country_name="Ghana",
            alpha3_code="GHA",
            numeric_code="288",
            supports_payouts=True,
            display_order=15,
            metadata={"region": "West Africa"},
        )

        assert country.country_code == "GH"
        assert country.country_name == "Ghana"
        assert country.alpha3_code == "GHA"
        assert country.numeric_code == "288"
        assert country.supports_payouts is True
        assert country.display_order == 15
        assert country.metadata == {"region": "West Africa"}


class TestPaymentProviderCountryCreation:
    def test_creates_country_with_uuid_primary_key(self):
        country = PaymentProviderCountryFactory()

        assert country.pk is not None
        assert str(country.pk)

    def test_country_has_expected_default_values(self):
        country = PaymentProviderCountryFactory()

        assert country.status == PaymentProviderCountry.CoverageStatus.PENDING
        assert country.is_active is False
        assert country.supports_collections is True
        assert country.supports_payouts is False
        assert country.supports_refunds is True
        assert country.supports_cross_border is False
        assert country.display_order == 0
        assert country.effective_from is None
        assert country.effective_until is None
        assert country.metadata == {}

    def test_country_is_related_to_provider(self):
        country = PaymentProviderCountryFactory()

        assert country.provider is not None
        assert country in country.provider.supported_countries.all()

    def test_country_timestamps_are_populated(self):
        country = PaymentProviderCountryFactory()

        assert country.created_at is not None
        assert country.updated_at is not None

    def test_country_string_representation(self):
        country = PaymentProviderCountryFactory(
            country_code="NG",
            country_name="Nigeria",
        )

        assert str(country) == (
            f"{country.provider.name} - Nigeria (NG)"
        )

    def test_country_identifiers_are_normalized_on_save(self):
        country = PaymentProviderCountryFactory(
            country_code=" ng ",
            country_name=" Nigeria ",
            alpha3_code=" nga ",
            numeric_code=" 566 ",
        )

        assert country.country_code == "NG"
        assert country.country_name == "Nigeria"
        assert country.alpha3_code == "NGA"
        assert country.numeric_code == "566"

    def test_related_name_returns_provider_countries(self):
        provider = PaymentProviderSubFactory()
        first = PaymentProviderCountryFactory(
            provider=provider,
            country_code="NG",
        )
        second = PaymentProviderCountryFactory(
            provider=provider,
            country_code="GH",
        )

        assert set(provider.supported_countries.all()) == {
            first,
            second,
        }


class TestPaymentProviderCountryValidation:
    @pytest.mark.parametrize(
        "country_code",
        ["N", "NGA", "12", "N1"],
    )
    def test_rejects_invalid_country_code(self, country_code):
        country = PaymentProviderCountryFactory.build(
            country_code=country_code
        )

        with pytest.raises(ValidationError) as exc_info:
            country.full_clean()

        assert "country_code" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "alpha3_code",
        ["NG", "NGA1", "12A", "1A2"],
    )
    def test_rejects_invalid_alpha3_code(self, alpha3_code):
        country = PaymentProviderCountryFactory.build(
            alpha3_code=alpha3_code
        )

        with pytest.raises(ValidationError) as exc_info:
            country.full_clean()

        assert "alpha3_code" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "numeric_code",
        ["12", "1234", "12A", "A12"],
    )
    def test_rejects_invalid_numeric_code(self, numeric_code):
        country = PaymentProviderCountryFactory.build(
            numeric_code=numeric_code
        )

        with pytest.raises(ValidationError) as exc_info:
            country.full_clean()

        assert "numeric_code" in exc_info.value.message_dict

    def test_rejects_empty_country_name(self):
        country = PaymentProviderCountryFactory.build(
            country_name="   "
        )

        with pytest.raises(ValidationError) as exc_info:
            country.full_clean()

        assert "country_name" in exc_info.value.message_dict

    def test_rejects_invalid_status(self):
        country = PaymentProviderCountryFactory.build(
            status="UNKNOWN"
        )

        with pytest.raises(ValidationError) as exc_info:
            country.full_clean()

        assert "status" in exc_info.value.message_dict

    def test_rejects_non_dictionary_metadata(self):
        country = PaymentProviderCountryFactory.build(
            metadata=["not", "an", "object"]
        )

        with pytest.raises(ValidationError) as exc_info:
            country.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_effective_until_before_effective_from(self):
        start = timezone.now()
        country = PaymentProviderCountryFactory.build(
            effective_from=start,
            effective_until=start - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            country.full_clean()

        assert "effective_until" in exc_info.value.message_dict

    def test_rejects_equal_effective_start_and_end(self):
        start = timezone.now()
        country = PaymentProviderCountryFactory.build(
            effective_from=start,
            effective_until=start,
        )

        with pytest.raises(ValidationError) as exc_info:
            country.full_clean()

        assert "effective_until" in exc_info.value.message_dict

    def test_rejects_active_country_with_non_active_status(self):
        country = PaymentProviderCountryFactory.build(
            status=PaymentProviderCountry.CoverageStatus.PENDING,
            is_active=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            country.full_clean()

        assert "status" in exc_info.value.message_dict

    def test_rejects_active_country_with_inactive_provider(self):
        provider = PaymentProviderSubFactory(
            is_active=False,
            is_enabled=True,
        )
        country = PaymentProviderCountryFactory.build(
            provider=provider,
            status=PaymentProviderCountry.CoverageStatus.ACTIVE,
            is_active=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            country.full_clean()

        assert "is_active" in exc_info.value.message_dict

    def test_rejects_active_country_with_disabled_provider(self):
        provider = PaymentProviderSubFactory(
            is_active=True,
            is_enabled=False,
        )
        country = PaymentProviderCountryFactory.build(
            provider=provider,
            status=PaymentProviderCountry.CoverageStatus.ACTIVE,
            is_active=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            country.full_clean()

        assert "is_active" in exc_info.value.message_dict

    def test_rejects_active_country_before_effective_start(self):
        provider = PaymentProviderSubFactory(
            is_active=True,
            is_enabled=True,
        )
        country = PaymentProviderCountryFactory.build(
            provider=provider,
            status=PaymentProviderCountry.CoverageStatus.ACTIVE,
            is_active=True,
            effective_from=timezone.now() + timedelta(days=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            country.full_clean()

        assert "is_active" in exc_info.value.message_dict

    def test_rejects_active_expired_country(self):
        provider = PaymentProviderSubFactory(
            is_active=True,
            is_enabled=True,
        )
        country = PaymentProviderCountryFactory.build(
            provider=provider,
            status=PaymentProviderCountry.CoverageStatus.ACTIVE,
            is_active=True,
            effective_from=timezone.now() - timedelta(days=10),
            effective_until=timezone.now() - timedelta(days=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            country.full_clean()

        assert "is_active" in exc_info.value.message_dict

    def test_accepts_valid_optional_country_identifiers(self):
        country = PaymentProviderCountryFactory.build(
            country_code="NG",
            alpha3_code="NGA",
            numeric_code="566",
        )

        country.full_clean()

        assert country.country_code == "NG"
        assert country.alpha3_code == "NGA"
        assert country.numeric_code == "566"

    def test_accepts_active_country_with_valid_provider(self):
        country = PaymentProviderCountryFactory(active=True)

        country.full_clean()

        assert country.is_active is True
        assert country.provider.is_active is True
        assert country.provider.is_enabled is True


class TestPaymentProviderCountryEffectiveProperties:
    def test_country_without_effective_dates_is_currently_effective(self):
        country = PaymentProviderCountryFactory()

        assert country.is_currently_effective is True

    def test_country_with_past_start_date_is_currently_effective(self):
        country = PaymentProviderCountryFactory(
            effective_from=timezone.now() - timedelta(days=5)
        )

        assert country.is_currently_effective is True

    def test_country_with_future_start_date_is_not_currently_effective(self):
        country = PaymentProviderCountryFactory(
            effective_from=timezone.now() + timedelta(days=1)
        )

        assert country.is_currently_effective is False

    def test_country_with_future_expiration_is_currently_effective(self):
        country = PaymentProviderCountryFactory(
            effective_until=timezone.now() + timedelta(days=5)
        )

        assert country.is_currently_effective is True

    def test_country_with_past_expiration_is_not_currently_effective(self):
        country = PaymentProviderCountryFactory(
            effective_until=timezone.now() - timedelta(seconds=1)
        )

        assert country.is_currently_effective is False

    def test_available_requires_active_flag_and_active_status(self):
        country = PaymentProviderCountryFactory(
            status=PaymentProviderCountry.CoverageStatus.ACTIVE,
            is_active=False,
        )

        assert country.is_available is False

    def test_available_requires_active_status(self):
        country = PaymentProviderCountryFactory(
            status=PaymentProviderCountry.CoverageStatus.PENDING,
            is_active=False,
        )

        assert country.is_available is False

    def test_active_and_effective_country_is_available(self):
        country = PaymentProviderCountryFactory(active=True)

        assert country.is_currently_effective is True
        assert country.is_available is True

    def test_active_but_expired_country_is_not_available(self):
        country = PaymentProviderCountryFactory(
            active=True,
            effective_until=timezone.now() + timedelta(days=1),
        )
        country.effective_until = timezone.now() - timedelta(seconds=1)

        assert country.is_currently_effective is False
        assert country.is_available is False

    def test_active_country_with_future_start_is_not_available(self):
        country = PaymentProviderCountryFactory(
            active=True,
            effective_from=timezone.now() - timedelta(days=1),
        )
        country.effective_from = timezone.now() + timedelta(days=1)

        assert country.is_currently_effective is False
        assert country.is_available is False


class TestPaymentProviderCountryDatabaseConstraints:
    def test_provider_and_country_code_must_be_unique(self):
        country = PaymentProviderCountryFactory(
            country_code="NG"
        )

        with pytest.raises(ValidationError):
            PaymentProviderCountryFactory(
                provider=country.provider,
                country_code="NG",
            )

    def test_same_country_code_can_exist_for_different_providers(self):
        first = PaymentProviderCountryFactory(country_code="NG")
        second = PaymentProviderCountryFactory(country_code="NG")

        assert first.provider_id != second.provider_id
        assert first.country_code == second.country_code

    def test_country_code_database_constraint_rejects_empty_value(self):
        country = PaymentProviderCountryFactory.build(
            country_code=""
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderCountry.objects.bulk_create([country])

    def test_country_name_database_constraint_rejects_empty_value(self):
        country = PaymentProviderCountryFactory.build(
            country_name=""
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderCountry.objects.bulk_create([country])

    def test_effective_period_database_constraint_rejects_invalid_period(self):
        start = timezone.now()
        country = PaymentProviderCountryFactory.build(
            effective_from=start,
            effective_until=start - timedelta(seconds=1),
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderCountry.objects.bulk_create([country])

    def test_provider_deletion_is_protected(self):
        country = PaymentProviderCountryFactory()
        provider = country.provider

        with pytest.raises(ProtectedError):
            provider.delete()

        assert PaymentProviderCountry.objects.filter(
            pk=country.pk
        ).exists()


class TestPaymentProviderCountryOrderingAndUpdates:
    def test_default_ordering_uses_provider_name_display_order_and_country_name(
        self,
    ):
        provider = PaymentProviderSubFactory(
            name="Ordering Provider"
        )
        later = PaymentProviderCountryFactory(
            provider=provider,
            country_code="GH",
            country_name="Ghana",
            display_order=2,
        )
        later_name = PaymentProviderCountryFactory(
            provider=provider,
            country_code="ZA",
            country_name="South Africa",
            display_order=1,
        )
        earlier_name = PaymentProviderCountryFactory(
            provider=provider,
            country_code="NG",
            country_name="Nigeria",
            display_order=1,
        )

        results = list(
            PaymentProviderCountry.objects.filter(
                provider=provider
            )
        )

        assert results == [
            earlier_name,
            later_name,
            later,
        ]

    def test_save_updates_updated_at(self):
        country = PaymentProviderCountryFactory()
        original_updated_at = country.updated_at

        country.country_name = "Updated Country"
        country.save()

        country.refresh_from_db()

        assert country.country_name == "Updated Country"
        assert country.updated_at >= original_updated_at

    def test_metadata_can_store_nested_json_data(self):
        metadata = {
            "region": "West Africa",
            "settlement": {
                "currency": "NGN",
                "enabled": True,
            },
            "supported_methods": ["bank_transfer", "card"],
        }
        country = PaymentProviderCountryFactory(
            metadata=metadata
        )

        country.refresh_from_db()

        assert country.metadata == metadata

    def test_operation_flags_can_be_configured_independently(self):
        country = PaymentProviderCountryFactory(
            supports_collections=True,
            supports_payouts=False,
            supports_refunds=False,
            supports_cross_border=True,
        )

        assert country.supports_collections is True
        assert country.supports_payouts is False
        assert country.supports_refunds is False
        assert country.supports_cross_border is True

    def test_display_order_can_be_set(self):
        country = PaymentProviderCountryFactory(display_order=25)

        assert country.display_order == 25