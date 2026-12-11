import uuid

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from core.finance.payment_providers.models.provider_configuration.payment_provider_feature import (
    PaymentProviderFeature,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_feature_factory import (
    PaymentProviderFeatureFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderFeatureCreation:
    def test_factory_creates_valid_feature(self):
        feature = PaymentProviderFeatureFactory()

        assert isinstance(feature, PaymentProviderFeature)
        assert isinstance(feature.pk, uuid.UUID)
        assert feature.provider_id is not None
        assert feature.code
        assert feature.name
        assert feature.feature_type == PaymentProviderFeature.FeatureType.OTHER
        assert feature.is_supported is True
        assert feature.is_enabled is False
        assert feature.is_test_supported is True
        assert feature.is_live_supported is True
        assert feature.is_system is False
        assert feature.display_order >= 0
        assert feature.metadata == {}
        assert feature.created_at is not None
        assert feature.updated_at is not None

    def test_factory_accepts_an_explicit_provider(self):
        provider = PaymentProviderFactory()

        feature = PaymentProviderFeatureFactory(provider=provider)

        assert feature.provider == provider
        assert feature.provider_id == provider.pk

    def test_factory_creates_independent_metadata_dictionaries(self):
        first = PaymentProviderFeatureFactory()
        second = PaymentProviderFeatureFactory()

        first.metadata["custom"] = "value"

        assert second.metadata == {}

    def test_factory_supports_custom_metadata(self):
        feature = PaymentProviderFeatureFactory(with_metadata=True)

        assert feature.metadata == {
            "source": "factory",
            "configuration": {
                "enabled": True,
                "environment": "test",
            },
        }

    def test_default_values_are_applied(self):
        feature = PaymentProviderFeatureFactory()

        assert feature.feature_type == PaymentProviderFeature.FeatureType.OTHER
        assert feature.description
        assert feature.is_supported is True
        assert feature.is_enabled is False
        assert feature.is_test_supported is True
        assert feature.is_live_supported is True
        assert feature.is_system is False
        assert feature.display_order >= 0


class TestPaymentProviderFeatureStringRepresentation:
    def test_string_representation_contains_provider_and_feature_names(self):
        feature = PaymentProviderFeatureFactory()

        assert str(feature) == f"{feature.provider.name}: {feature.name}"


class TestPaymentProviderFeatureNormalization:
    def test_clean_normalizes_code_to_lowercase_and_strips_whitespace(self):
        feature = PaymentProviderFeatureFactory.build(
            code="  CARD-PAYMENTS  ",
        )

        feature.clean()

        assert feature.code == "card-payments"

    def test_clean_strips_name_whitespace(self):
        feature = PaymentProviderFeatureFactory.build(
            name="  Card Payments  ",
        )

        feature.clean()

        assert feature.name == "Card Payments"

    def test_save_normalizes_code_and_name(self):
        feature = PaymentProviderFeatureFactory(
            code="card-payments",
            name="Card Payments",
        )
        feature.code = "  RECURRING-PAYMENTS  "
        feature.name = "  Recurring Payments  "

        feature.save()
        feature.refresh_from_db()

        assert feature.code == "recurring-payments"
        assert feature.name == "Recurring Payments"

    def test_clean_converts_none_metadata_to_empty_dictionary(self):
        feature = PaymentProviderFeatureFactory.build(metadata=None)

        feature.clean()

        assert feature.metadata == {}

    def test_save_converts_none_metadata_to_empty_dictionary(self):
        feature = PaymentProviderFeatureFactory(metadata=None)

        feature.refresh_from_db()

        assert feature.metadata == {}


class TestPaymentProviderFeatureValidation:
    def test_clean_rejects_empty_code(self):
        feature = PaymentProviderFeatureFactory.build(code="")

        with pytest.raises(ValidationError) as exc_info:
            feature.clean()

        assert "code" in exc_info.value.message_dict

    def test_clean_rejects_whitespace_only_code(self):
        feature = PaymentProviderFeatureFactory.build(code="   ")

        with pytest.raises(ValidationError) as exc_info:
            feature.clean()

        assert "code" in exc_info.value.message_dict

    def test_clean_rejects_empty_name(self):
        feature = PaymentProviderFeatureFactory.build(name="")

        with pytest.raises(ValidationError) as exc_info:
            feature.clean()

        assert "name" in exc_info.value.message_dict

    def test_clean_rejects_whitespace_only_name(self):
        feature = PaymentProviderFeatureFactory.build(name="   ")

        with pytest.raises(ValidationError) as exc_info:
            feature.clean()

        assert "name" in exc_info.value.message_dict

    def test_save_rejects_empty_code(self):
        feature = PaymentProviderFeatureFactory(
            code="valid-code",
        )
        feature.code = ""

        with pytest.raises(ValidationError) as exc_info:
            feature.save()

        assert "code" in exc_info.value.message_dict

    def test_save_rejects_empty_name(self):
        feature = PaymentProviderFeatureFactory(
            name="Valid Name",
        )
        feature.name = ""

        with pytest.raises(ValidationError) as exc_info:
            feature.save()

        assert "name" in exc_info.value.message_dict

    def test_clean_rejects_enabled_unsupported_feature(self):
        feature = PaymentProviderFeatureFactory.build(
            is_supported=False,
            is_enabled=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            feature.clean()

        assert "is_enabled" in exc_info.value.message_dict

    def test_save_rejects_enabled_unsupported_feature(self):
        feature = PaymentProviderFeatureFactory(
            is_supported=True,
            is_enabled=False,
        )
        feature.is_supported = False
        feature.is_enabled = True

        with pytest.raises(ValidationError) as exc_info:
            feature.save()

        assert "is_enabled" in exc_info.value.message_dict

    def test_clean_rejects_feature_unsupported_in_all_modes(self):
        feature = PaymentProviderFeatureFactory.build(
            is_test_supported=False,
            is_live_supported=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            feature.clean()

        assert "is_test_supported" in exc_info.value.message_dict
        assert "is_live_supported" in exc_info.value.message_dict

    def test_save_rejects_feature_unsupported_in_all_modes(self):
        feature = PaymentProviderFeatureFactory(
            is_test_supported=True,
            is_live_supported=True,
        )
        feature.is_test_supported = False
        feature.is_live_supported = False

        with pytest.raises(ValidationError) as exc_info:
            feature.save()

        assert "is_test_supported" in exc_info.value.message_dict
        assert "is_live_supported" in exc_info.value.message_dict

    def test_clean_rejects_non_dictionary_metadata(self):
        feature = PaymentProviderFeatureFactory.build(
            metadata=["invalid", "metadata"],
        )

        with pytest.raises(ValidationError) as exc_info:
            feature.clean()

        assert "metadata" in exc_info.value.message_dict

    def test_save_rejects_non_dictionary_metadata(self):
        feature = PaymentProviderFeatureFactory()
        feature.metadata = "invalid metadata"

        with pytest.raises(ValidationError) as exc_info:
            feature.save()

        assert "metadata" in exc_info.value.message_dict

    def test_clean_accepts_empty_metadata_dictionary(self):
        feature = PaymentProviderFeatureFactory.build(metadata={})

        feature.clean()

        assert feature.metadata == {}

    def test_clean_accepts_nested_dictionary_metadata(self):
        metadata = {
            "configuration": {
                "supported_methods": ["card", "bank_transfer"],
                "limits": {
                    "minimum": 100,
                    "maximum": 1000000,
                },
            },
            "enabled_by": "platform",
        }
        feature = PaymentProviderFeatureFactory.build(metadata=metadata)

        feature.clean()

        assert feature.metadata == metadata


class TestPaymentProviderFeatureUniqueness:
    def test_same_code_can_be_used_by_different_providers(self):
        first_provider = PaymentProviderFactory()
        second_provider = PaymentProviderFactory()

        first = PaymentProviderFeatureFactory(
            provider=first_provider,
            code="card-payments",
        )
        second = PaymentProviderFeatureFactory(
            provider=second_provider,
            code="card-payments",
        )

        assert first.code == second.code
        assert first.provider_id != second.provider_id

    def test_duplicate_code_for_same_provider_fails_full_clean(self):
        provider = PaymentProviderFactory()

        PaymentProviderFeatureFactory(
            provider=provider,
            code="card-payments",
        )
        duplicate = PaymentProviderFeatureFactory.build(
            provider=provider,
            code="card-payments",
        )

        with pytest.raises(ValidationError) as exc_info:
            duplicate.full_clean()

        assert (
            "provider" in exc_info.value.message_dict
            or "__all__" in exc_info.value.message_dict
        )

    def test_same_provider_can_have_different_feature_codes(self):
        provider = PaymentProviderFactory()

        first = PaymentProviderFeatureFactory(
            provider=provider,
            code="card-payments",
        )
        second = PaymentProviderFeatureFactory(
            provider=provider,
            code="bank-transfers",
        )

        assert first.provider_id == second.provider_id
        assert first.code != second.code

    def test_database_enforces_provider_code_uniqueness(self):
        provider = PaymentProviderFactory()

        PaymentProviderFeatureFactory(
            provider=provider,
            code="duplicate-feature",
        )
        duplicate = PaymentProviderFeature(
            provider=provider,
            code="duplicate-feature",
            name="Duplicate Feature",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderFeature.objects.bulk_create([duplicate])


class TestPaymentProviderFeatureChoices:
    @pytest.mark.parametrize(
        "feature_type",
        [
            PaymentProviderFeature.FeatureType.PAYMENT_METHOD,
            PaymentProviderFeature.FeatureType.TRANSACTION,
            PaymentProviderFeature.FeatureType.REFUND,
            PaymentProviderFeature.FeatureType.PAYOUT,
            PaymentProviderFeature.FeatureType.SUBSCRIPTION,
            PaymentProviderFeature.FeatureType.INSTALLMENT,
            PaymentProviderFeature.FeatureType.TOKENIZATION,
            PaymentProviderFeature.FeatureType.FRAUD_PREVENTION,
            PaymentProviderFeature.FeatureType.DISPUTE,
            PaymentProviderFeature.FeatureType.RECURRING_PAYMENT,
            PaymentProviderFeature.FeatureType.OTHER,
        ],
    )
    def test_factory_creates_each_supported_feature_type(self, feature_type):
        feature = PaymentProviderFeatureFactory(feature_type=feature_type)

        assert feature.feature_type == feature_type

    def test_feature_type_choices_contain_all_expected_values(self):
        values = {
            value
            for value, _label in PaymentProviderFeature.FeatureType.choices
        }

        assert values == {
            "PAYMENT_METHOD",
            "TRANSACTION",
            "REFUND",
            "PAYOUT",
            "SUBSCRIPTION",
            "INSTALLMENT",
            "TOKENIZATION",
            "FRAUD_PREVENTION",
            "DISPUTE",
            "RECURRING_PAYMENT",
            "OTHER",
        }

    def test_default_feature_type_is_other(self):
        feature = PaymentProviderFeatureFactory()

        assert feature.feature_type == PaymentProviderFeature.FeatureType.OTHER


class TestPaymentProviderFeatureRelationships:
    def test_provider_reverse_relationship_returns_feature(self):
        feature = PaymentProviderFeatureFactory()

        assert feature in feature.provider.features.all()

    def test_provider_can_have_multiple_features(self):
        provider = PaymentProviderFactory()

        first = PaymentProviderFeatureFactory(
            provider=provider,
            code="card-payments",
        )
        second = PaymentProviderFeatureFactory(
            provider=provider,
            code="refunds",
        )

        features = list(provider.features.all())

        assert first in features
        assert second in features
        assert len(features) == 2

    def test_deleting_provider_cascades_to_its_features(self):
        feature = PaymentProviderFeatureFactory()
        provider_id = feature.provider_id

        feature.provider.delete()

        assert not PaymentProviderFeature.objects.filter(
            provider_id=provider_id,
        ).exists()


class TestPaymentProviderFeatureOrdering:
    def test_default_ordering_uses_display_order_then_name(self):
        provider = PaymentProviderFactory()

        later = PaymentProviderFeatureFactory(
            provider=provider,
            code="later",
            name="Later Feature",
            display_order=2,
        )
        earlier_name = PaymentProviderFeatureFactory(
            provider=provider,
            code="earlier-name",
            name="Alpha Feature",
            display_order=1,
        )
        earlier_order = PaymentProviderFeatureFactory(
            provider=provider,
            code="earlier-order",
            name="Zulu Feature",
            display_order=1,
        )

        features = list(
            PaymentProviderFeature.objects.filter(provider=provider)
        )

        assert features == [earlier_name, earlier_order, later]

    def test_display_order_defaults_to_zero(self):
        feature = PaymentProviderFeatureFactory(display_order=0)

        assert feature.display_order == 0


class TestPaymentProviderFeatureDatabaseConstraints:
    def test_database_rejects_feature_without_test_or_live_support(self):
        provider = PaymentProviderFactory()
        feature = PaymentProviderFeature(
            provider=provider,
            code="unsupported-in-all-modes",
            name="Unsupported Feature",
            is_test_supported=False,
            is_live_supported=False,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderFeature.objects.bulk_create([feature])

    def test_database_rejects_enabled_unsupported_feature(self):
        provider = PaymentProviderFactory()
        feature = PaymentProviderFeature(
            provider=provider,
            code="enabled-unsupported",
            name="Enabled Unsupported Feature",
            is_supported=False,
            is_enabled=True,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderFeature.objects.bulk_create([feature])

    def test_database_rejects_empty_code(self):
        provider = PaymentProviderFactory()
        feature = PaymentProviderFeature(
            provider=provider,
            code="",
            name="Feature With Empty Code",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderFeature.objects.bulk_create([feature])

    def test_database_rejects_empty_name(self):
        provider = PaymentProviderFactory()
        feature = PaymentProviderFeature(
            provider=provider,
            code="feature-with-empty-name",
            name="",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderFeature.objects.bulk_create([feature])


class TestPaymentProviderFeatureMetadataAndUpdates:
    def test_feature_persists_nested_metadata(self):
        metadata = {
            "provider_feature_id": "feature_123",
            "configuration": {
                "version": 2,
                "options": ["instant", "scheduled"],
            },
        }

        feature = PaymentProviderFeatureFactory(metadata=metadata)
        feature.refresh_from_db()

        assert feature.metadata == metadata

    def test_updated_at_is_refreshed_when_feature_is_saved(self):
        feature = PaymentProviderFeatureFactory()
        original_updated_at = feature.updated_at

        feature.name = "Updated Feature Name"
        feature.save()
        feature.refresh_from_db()

        assert feature.updated_at >= original_updated_at
        assert feature.name == "Updated Feature Name"

    def test_supported_feature_can_be_enabled(self):
        feature = PaymentProviderFeatureFactory(
            is_supported=True,
            is_enabled=False,
        )

        feature.is_enabled = True
        feature.save()
        feature.refresh_from_db()

        assert feature.is_enabled is True

    def test_feature_can_be_disabled(self):
        feature = PaymentProviderFeatureFactory(enabled=True)

        feature.is_enabled = False
        feature.save()
        feature.refresh_from_db()

        assert feature.is_enabled is False

    def test_feature_can_be_marked_as_system_defined(self):
        feature = PaymentProviderFeatureFactory(system=True)

        assert feature.is_system is True

    def test_feature_can_be_test_only(self):
        feature = PaymentProviderFeatureFactory(test_only=True)

        assert feature.is_test_supported is True
        assert feature.is_live_supported is False

    def test_feature_can_be_live_only(self):
        feature = PaymentProviderFeatureFactory(live_only=True)

        assert feature.is_test_supported is False
        assert feature.is_live_supported is True

    def test_feature_can_be_marked_unsupported(self):
        feature = PaymentProviderFeatureFactory(unsupported=True)

        assert feature.is_supported is False
        assert feature.is_enabled is False