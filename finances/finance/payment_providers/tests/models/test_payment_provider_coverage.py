from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_coverage.payment_provider_coverage import (
    PaymentProviderCoverage,
)
from core.finance.payment_providers.tests.factories.payment_provider_coverage_factory import (
    PaymentProviderCoverageFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderCoverageCreation:
    def test_factory_creates_valid_coverage(self):
        coverage = PaymentProviderCoverageFactory()

        assert coverage.pk is not None
        assert coverage.provider_id is not None
        assert coverage.name
        assert coverage.code
        assert coverage.status == PaymentProviderCoverage.CoverageStatus.PENDING
        assert coverage.is_active is False

    def test_primary_key_is_uuid(self):
        coverage = PaymentProviderCoverageFactory()

        assert str(coverage.pk)
        assert coverage.pk.version == 4

    def test_default_operation_support(self):
        coverage = PaymentProviderCoverageFactory()

        assert coverage.supports_collections is True
        assert coverage.supports_payouts is False
        assert coverage.supports_refunds is True
        assert coverage.supports_cross_border is False

    def test_default_metadata_is_independent(self):
        first = PaymentProviderCoverageFactory()
        second = PaymentProviderCoverageFactory()

        first.metadata["custom"] = "value"
        first.save()

        second.refresh_from_db()

        assert second.metadata == {}

    def test_factory_active_trait_creates_available_coverage(self):
        coverage = PaymentProviderCoverageFactory(active=True)

        assert coverage.is_active is True
        assert coverage.status == PaymentProviderCoverage.CoverageStatus.ACTIVE
        assert coverage.provider.is_active is True
        assert coverage.provider.is_enabled is True
        assert coverage.is_available is True

    def test_factory_coverage_type_traits(self):
        cases = (
            ("global_coverage", PaymentProviderCoverage.CoverageType.GLOBAL),
            ("continental", PaymentProviderCoverage.CoverageType.CONTINENTAL),
            ("regional", PaymentProviderCoverage.CoverageType.REGIONAL),
            ("country", PaymentProviderCoverage.CoverageType.COUNTRY),
            ("custom", PaymentProviderCoverage.CoverageType.CUSTOM),
        )

        for trait, expected in cases:
            coverage = PaymentProviderCoverageFactory(**{trait: True})
            assert coverage.coverage_type == expected


class TestPaymentProviderCoverageStringNormalization:
    def test_save_normalizes_code(self):
        coverage = PaymentProviderCoverageFactory.build(
            code="  west-africa  ",
        )

        coverage.save()

        assert coverage.code == "WEST-AFRICA"

    def test_save_trims_name(self):
        coverage = PaymentProviderCoverageFactory.build(
            name="  West Africa Coverage  ",
        )

        coverage.save()

        assert coverage.name == "West Africa Coverage"

    def test_save_trims_description(self):
        coverage = PaymentProviderCoverageFactory.build(
            description="  Regional payment coverage  ",
        )

        coverage.save()

        assert coverage.description == "Regional payment coverage"

    def test_clean_normalizes_code_and_name(self):
        coverage = PaymentProviderCoverageFactory.build(
            code="  eu-zone ",
            name="  Europe ",
        )

        coverage.clean()

        assert coverage.code == "EU-ZONE"
        assert coverage.name == "Europe"


class TestPaymentProviderCoverageValidation:
    def test_rejects_blank_name(self):
        coverage = PaymentProviderCoverageFactory.build(name=" ")

        with pytest.raises(ValidationError) as exc_info:
            coverage.full_clean()

        assert "name" in exc_info.value.message_dict

    def test_rejects_blank_code(self):
        coverage = PaymentProviderCoverageFactory.build(code=" ")

        with pytest.raises(ValidationError) as exc_info:
            coverage.full_clean()

        assert "code" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "coverage_type",
        ["INVALID", "", None],
    )
    def test_rejects_invalid_coverage_type(self, coverage_type):
        coverage = PaymentProviderCoverageFactory.build(
            coverage_type=coverage_type,
        )

        with pytest.raises(ValidationError) as exc_info:
            coverage.full_clean()

        assert "coverage_type" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "status",
        ["INVALID", "", None],
    )
    def test_rejects_invalid_status(self, status):
        coverage = PaymentProviderCoverageFactory.build(status=status)

        with pytest.raises(ValidationError) as exc_info:
            coverage.full_clean()

        assert "status" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "metadata",
        [[], "invalid", 42, None],
    )
    def test_rejects_non_dictionary_metadata(self, metadata):
        coverage = PaymentProviderCoverageFactory.build(metadata=metadata)

        with pytest.raises(ValidationError) as exc_info:
            coverage.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_effective_until_before_effective_from(self):
        now = timezone.now()
        coverage = PaymentProviderCoverageFactory.build(
            effective_from=now,
            effective_until=now - timedelta(minutes=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            coverage.full_clean()

        assert "effective_until" in exc_info.value.message_dict

    def test_rejects_equal_effective_dates(self):
        effective_at = timezone.now()
        coverage = PaymentProviderCoverageFactory.build(
            effective_from=effective_at,
            effective_until=effective_at,
        )

        with pytest.raises(ValidationError) as exc_info:
            coverage.full_clean()

        assert "effective_until" in exc_info.value.message_dict

    def test_rejects_active_coverage_with_non_active_status(self):
        coverage = PaymentProviderCoverageFactory.build(
            provider=PaymentProviderFactory(enabled=True),
            is_active=True,
            status=PaymentProviderCoverage.CoverageStatus.PENDING,
        )

        with pytest.raises(ValidationError) as exc_info:
            coverage.full_clean()

        assert "status" in exc_info.value.message_dict

    def test_rejects_active_coverage_before_effective_start(self):
        coverage = PaymentProviderCoverageFactory.build(
            provider=PaymentProviderFactory(enabled=True),
            is_active=True,
            status=PaymentProviderCoverage.CoverageStatus.ACTIVE,
            effective_from=timezone.now() + timedelta(days=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            coverage.full_clean()

        assert "is_active" in exc_info.value.message_dict

    def test_rejects_expired_active_coverage(self):
        coverage = PaymentProviderCoverageFactory.build(
            provider=PaymentProviderFactory(enabled=True),
            is_active=True,
            status=PaymentProviderCoverage.CoverageStatus.ACTIVE,
            effective_until=timezone.now() - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            coverage.full_clean()

        assert "is_active" in exc_info.value.message_dict

    def test_rejects_active_coverage_for_inactive_provider(self):
        provider = PaymentProviderFactory(is_active=False, is_enabled=False)
        coverage = PaymentProviderCoverageFactory.build(
            provider=provider,
            is_active=True,
            status=PaymentProviderCoverage.CoverageStatus.ACTIVE,
        )

        with pytest.raises(ValidationError) as exc_info:
            coverage.full_clean()

        assert "is_active" in exc_info.value.message_dict

    def test_rejects_active_coverage_for_disabled_provider(self):
        provider = PaymentProviderFactory(is_active=True, is_enabled=False)
        coverage = PaymentProviderCoverageFactory.build(
            provider=provider,
            is_active=True,
            status=PaymentProviderCoverage.CoverageStatus.ACTIVE,
        )

        with pytest.raises(ValidationError) as exc_info:
            coverage.full_clean()

        assert "is_active" in exc_info.value.message_dict

    def test_rejects_active_coverage_without_supported_payment_operation(self):
        coverage = PaymentProviderCoverageFactory.build(
            provider=PaymentProviderFactory(enabled=True),
            is_active=True,
            status=PaymentProviderCoverage.CoverageStatus.ACTIVE,
            supports_collections=False,
            supports_payouts=False,
            supports_refunds=False,
            supports_cross_border=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            coverage.full_clean()

        assert "is_active" in exc_info.value.message_dict

    def test_accepts_active_coverage_with_valid_provider_and_period(self):
        coverage = PaymentProviderCoverageFactory.build(
            provider=PaymentProviderFactory(enabled=True),
            is_active=True,
            status=PaymentProviderCoverage.CoverageStatus.ACTIVE,
            effective_from=timezone.now() - timedelta(days=1),
            effective_until=timezone.now() + timedelta(days=30),
        )

        coverage.full_clean()

        assert coverage.is_active is True


class TestPaymentProviderCoveragePersistence:
    def test_save_persists_coverage(self):
        coverage = PaymentProviderCoverageFactory()
        saved_id = coverage.pk

        retrieved = PaymentProviderCoverage.objects.get(pk=saved_id)

        assert retrieved.provider_id == coverage.provider_id
        assert retrieved.name == coverage.name
        assert retrieved.code == coverage.code

    def test_save_calls_full_clean(self):
        coverage = PaymentProviderCoverageFactory.build(name=" ")

        with pytest.raises(ValidationError):
            coverage.save()

        assert not PaymentProviderCoverage.objects.filter(
            pk=coverage.pk,
        ).exists()

    def test_provider_relationship_uses_coverage_records_related_name(self):
        coverage = PaymentProviderCoverageFactory()

        assert coverage in coverage.provider.coverage_records.all()

    def test_provider_deletion_is_protected(self):
        coverage = PaymentProviderCoverageFactory()

        with pytest.raises(Exception):
            with transaction.atomic():
                coverage.provider.delete()

        assert PaymentProviderCoverage.objects.filter(pk=coverage.pk).exists()

    def test_provider_can_have_multiple_distinct_coverage_records(self):
        provider = PaymentProviderFactory()

        first = PaymentProviderCoverageFactory(
            provider=provider,
            code="AFRICA",
        )
        second = PaymentProviderCoverageFactory(
            provider=provider,
            code="EUROPE",
        )

        assert first.pk != second.pk
        assert provider.coverage_records.count() == 2

    def test_provider_cannot_have_duplicate_coverage_codes(self):
        provider = PaymentProviderFactory()
        PaymentProviderCoverageFactory(
            provider=provider,
            code="AFRICA",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderCoverageFactory(
                    provider=provider,
                    code=" africa ",
                )

    def test_same_code_is_allowed_for_different_providers(self):
        first_provider = PaymentProviderFactory()
        second_provider = PaymentProviderFactory()

        first = PaymentProviderCoverageFactory(
            provider=first_provider,
            code="GLOBAL",
        )
        second = PaymentProviderCoverageFactory(
            provider=second_provider,
            code="GLOBAL",
        )

        assert first.code == second.code


class TestPaymentProviderCoverageEffectivePeriod:
    def test_no_effective_dates_means_currently_effective(self):
        coverage = PaymentProviderCoverageFactory(
            effective_from=None,
            effective_until=None,
        )

        assert coverage.is_currently_effective is True

    def test_future_start_is_not_currently_effective(self):
        coverage = PaymentProviderCoverageFactory(
            effective_from=timezone.now() + timedelta(days=1),
        )

        assert coverage.is_currently_effective is False

    def test_past_end_is_not_currently_effective(self):
        coverage = PaymentProviderCoverageFactory(
            effective_until=timezone.now() - timedelta(seconds=1),
        )

        assert coverage.is_currently_effective is False

    def test_current_period_is_effective(self):
        coverage = PaymentProviderCoverageFactory(
            effective_from=timezone.now() - timedelta(days=1),
            effective_until=timezone.now() + timedelta(days=1),
        )

        assert coverage.is_currently_effective is True

    def test_starting_now_is_currently_effective(self):
        coverage = PaymentProviderCoverageFactory(
            effective_from=timezone.now(),
        )

        assert coverage.is_currently_effective is True


class TestPaymentProviderCoverageAvailability:
    def test_pending_coverage_is_not_available(self):
        coverage = PaymentProviderCoverageFactory(
            status=PaymentProviderCoverage.CoverageStatus.PENDING,
            is_active=False,
        )

        assert coverage.is_available is False

    def test_inactive_coverage_is_not_available(self):
        coverage = PaymentProviderCoverageFactory(
            status=PaymentProviderCoverage.CoverageStatus.INACTIVE,
            is_active=False,
        )

        assert coverage.is_available is False

    def test_active_coverage_with_valid_provider_is_available(self):
        coverage = PaymentProviderCoverageFactory(active=True)

        assert coverage.is_available is True

    def test_active_coverage_with_inactive_provider_is_not_available(self):
        coverage = PaymentProviderCoverageFactory.build(
            provider=PaymentProviderFactory(is_active=False, is_enabled=True),
            status=PaymentProviderCoverage.CoverageStatus.ACTIVE,
            is_active=True,
        )

        assert coverage.is_available is False

    def test_active_coverage_with_disabled_provider_is_not_available(self):
        coverage = PaymentProviderCoverageFactory.build(
            provider=PaymentProviderFactory(is_active=True, is_enabled=False),
            status=PaymentProviderCoverage.CoverageStatus.ACTIVE,
            is_active=True,
        )

        assert coverage.is_available is False

    def test_active_but_expired_coverage_is_not_available(self):
        coverage = PaymentProviderCoverageFactory.build(
            provider=PaymentProviderFactory(enabled=True),
            status=PaymentProviderCoverage.CoverageStatus.ACTIVE,
            is_active=True,
            effective_until=timezone.now() - timedelta(seconds=1),
        )

        assert coverage.is_available is False

    def test_active_but_future_coverage_is_not_available(self):
        coverage = PaymentProviderCoverageFactory.build(
            provider=PaymentProviderFactory(enabled=True),
            status=PaymentProviderCoverage.CoverageStatus.ACTIVE,
            is_active=True,
            effective_from=timezone.now() + timedelta(days=1),
        )

        assert coverage.is_available is False


class TestPaymentProviderCoverageSupportedOperations:
    def test_returns_all_enabled_operations(self):
        coverage = PaymentProviderCoverageFactory.build(
            supports_collections=True,
            supports_payouts=True,
            supports_refunds=True,
            supports_cross_border=True,
        )

        assert coverage.supported_operations == [
            "collections",
            "payouts",
            "refunds",
            "cross_border",
        ]

    def test_returns_only_supported_operations(self):
        coverage = PaymentProviderCoverageFactory.build(
            supports_collections=False,
            supports_payouts=True,
            supports_refunds=False,
            supports_cross_border=True,
        )

        assert coverage.supported_operations == [
            "payouts",
            "cross_border",
        ]

    def test_returns_empty_list_when_no_operations_are_supported(self):
        coverage = PaymentProviderCoverageFactory.build(
            supports_collections=False,
            supports_payouts=False,
            supports_refunds=False,
            supports_cross_border=False,
        )

        assert coverage.supported_operations == []

    def test_cross_border_is_reported_independently(self):
        coverage = PaymentProviderCoverageFactory.build(
            supports_collections=False,
            supports_payouts=False,
            supports_refunds=False,
            supports_cross_border=True,
        )

        assert coverage.supported_operations == ["cross_border"]


class TestPaymentProviderCoverageMetadata:
    def test_persists_metadata(self):
        metadata = {
            "region": "west-africa",
            "configuration": {
                "priority": 2,
                "verified": True,
            },
        }
        coverage = PaymentProviderCoverageFactory(metadata=metadata)

        coverage.refresh_from_db()

        assert coverage.metadata == metadata

    def test_metadata_can_be_updated(self):
        coverage = PaymentProviderCoverageFactory()
        coverage.metadata = {"source": "manual"}
        coverage.save(update_fields=["metadata", "updated_at"])

        coverage.refresh_from_db()

        assert coverage.metadata == {"source": "manual"}


class TestPaymentProviderCoverageModelMetadata:
    def test_model_ordering(self):
        assert PaymentProviderCoverage._meta.ordering == (
            "provider__name",
            "display_order",
            "name",
        )

    def test_model_verbose_names(self):
        assert (
            PaymentProviderCoverage._meta.verbose_name
            == "Payment Provider Coverage"
        )
        assert (
            PaymentProviderCoverage._meta.verbose_name_plural
            == "Payment Provider Coverage"
        )

    def test_expected_database_indexes_exist(self):
        index_names = {
            index.name
            for index in PaymentProviderCoverage._meta.indexes
        }

        assert {
            "ppc_provider_active_idx",
            "ppc_provider_status_idx",
            "ppc_provider_type_idx",
            "ppc_effective_period_idx",
        }.issubset(index_names)

    def test_expected_database_constraints_exist(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentProviderCoverage._meta.constraints
        }

        assert {
            "ppc_provider_code_uniq",
            "ppc_name_not_empty",
            "ppc_code_not_empty",
            "ppc_valid_effective_period",
        }.issubset(constraint_names)

    def test_uuid_field_is_primary_key(self):
        field = PaymentProviderCoverage._meta.get_field("id")

        assert field.primary_key is True
        assert field.get_internal_type() == "UUIDField"

    def test_provider_foreign_key_protects_provider(self):
        field = PaymentProviderCoverage._meta.get_field("provider")

        assert field.remote_field.on_delete.__name__ == "PROTECT"
        assert field.remote_field.related_name == "coverage_records"

    def test_timestamp_fields_have_expected_configuration(self):
        created_at = PaymentProviderCoverage._meta.get_field("created_at")
        updated_at = PaymentProviderCoverage._meta.get_field("updated_at")

        assert created_at.auto_now_add is True
        assert updated_at.auto_now is True