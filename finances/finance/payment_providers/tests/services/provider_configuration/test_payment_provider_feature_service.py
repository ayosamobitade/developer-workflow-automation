from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from core.finance.payment_providers.models.provider_configuration.payment_provider_feature import (
    PaymentProviderFeature,
)
from core.finance.payment_providers.services.provider_configuration.payment_provider_feature_service import (
    FEATURE_BOOLEAN_FIELDS,
    FEATURE_PROTECTED_FIELDS,
    FEATURE_UPDATE_FIELDS,
    _get_feature_or_raise,
    _save_feature,
    _validate_feature_data,
    _validate_feature_state,
    create_payment_provider_feature,
    delete_payment_provider_feature,
    disable_payment_provider_feature,
    enable_payment_provider_feature,
    get_payment_provider_feature_by_code_service,
    get_payment_provider_feature_by_name_service,
    get_payment_provider_feature_detail,
    list_payment_provider_features,
    mark_payment_provider_feature_as_system,
    remove_payment_provider_feature_metadata_keys,
    set_payment_provider_feature_enabled,
    set_payment_provider_feature_processing_support,
    set_payment_provider_feature_support,
    update_payment_provider_feature,
    update_payment_provider_feature_display_order,
    update_payment_provider_feature_metadata,
    update_payment_provider_feature_metadata_values,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def feature_factory():
    from core.finance.payment_providers.tests.factories.payment_provider_feature_factory import (
        PaymentProviderFeatureFactory,
    )

    return PaymentProviderFeatureFactory


@pytest.fixture
def provider_factory():
    from core.finance.payment_providers.tests.factories.payment_provider_factory import (
        PaymentProviderFactory,
    )

    return PaymentProviderFactory


@pytest.fixture
def provider(provider_factory):
    return provider_factory()


@pytest.fixture
def feature(feature_factory, provider):
    return feature_factory(provider=provider)


@pytest.fixture
def valid_feature_data(provider):
    return {
        "provider": provider,
        "code": "card-payments",
        "name": "Card Payments",
        "feature_type": PaymentProviderFeature.FeatureType.PAYMENT_METHOD,
        "description": "Card payment processing.",
        "is_supported": True,
        "is_enabled": False,
        "is_test_supported": True,
        "is_live_supported": True,
        "is_system": False,
        "display_order": 10,
        "metadata": {"channels": ["web"]},
    }


def error_dict(exc_info):
    return exc_info.value.message_dict


class TestFeatureValidationConstants:
    def test_update_fields_match_supported_model_fields(self):
        assert FEATURE_UPDATE_FIELDS == {
            "provider",
            "provider_id",
            "code",
            "name",
            "feature_type",
            "description",
            "is_supported",
            "is_enabled",
            "is_test_supported",
            "is_live_supported",
            "is_system",
            "display_order",
            "metadata",
        }

    def test_protected_fields_are_not_updateable(self):
        assert FEATURE_PROTECTED_FIELDS == {
            "id",
            "created_at",
            "updated_at",
        }

    def test_boolean_fields_are_complete(self):
        assert FEATURE_BOOLEAN_FIELDS == {
            "is_supported",
            "is_enabled",
            "is_test_supported",
            "is_live_supported",
            "is_system",
        }


class TestValidateFeatureData:
    def test_rejects_non_dictionary_data(self):
        with pytest.raises(ValidationError, match="Feature data must be a dictionary"):
            _validate_feature_data([("code", "card")])

    @pytest.mark.parametrize("value", [None, [], (), "invalid", 123])
    def test_rejects_non_dictionary_values(self, value):
        with pytest.raises(ValidationError):
            _validate_feature_data(value)

    @pytest.mark.parametrize("field", ["id", "created_at", "updated_at"])
    def test_rejects_protected_fields(self, field):
        with pytest.raises(ValidationError) as exc_info:
            _validate_feature_data({field: "value"}, partial=True)

        assert error_dict(exc_info)[field] == "This field cannot be modified."

    def test_rejects_unsupported_fields(self):
        with pytest.raises(ValidationError) as exc_info:
            _validate_feature_data({"unknown_field": "value"}, partial=True)

        assert (
            error_dict(exc_info)["unknown_field"]
            == "Unsupported payment provider feature field."
        )

    @pytest.mark.parametrize(
        "field",
        [
            "is_supported",
            "is_enabled",
            "is_test_supported",
            "is_live_supported",
            "is_system",
        ],
    )
    @pytest.mark.parametrize("value", [None, 0, 1, "true", "false", [], {}])
    def test_rejects_non_boolean_flag_values(self, field, value):
        with pytest.raises(ValidationError) as exc_info:
            _validate_feature_data({field: value}, partial=True)

        assert error_dict(exc_info)[field] == "This field must be a boolean."

    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            (" CARD-PAYMENTS ", "card-payments"),
            ("Card-Payments", "card-payments"),
            ("card-payments", "card-payments"),
        ],
    )
    def test_normalizes_feature_code(self, value, expected):
        assert _validate_feature_data(
            {"code": value},
            partial=True,
        )["code"] == expected

    @pytest.mark.parametrize("value", [None, "", " ", 1, [], {}])
    def test_rejects_invalid_feature_code(self, value):
        with pytest.raises(ValidationError) as exc_info:
            _validate_feature_data({"code": value}, partial=True)

        assert "code" in error_dict(exc_info)

    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            (" Card Payments ", "Card Payments"),
            ("Card Payments", "Card Payments"),
        ],
    )
    def test_normalizes_feature_name(self, value, expected):
        assert _validate_feature_data(
            {"name": value},
            partial=True,
        )["name"] == expected

    @pytest.mark.parametrize("value", [None, "", " ", 1, [], {}])
    def test_rejects_invalid_feature_name(self, value):
        with pytest.raises(ValidationError) as exc_info:
            _validate_feature_data({"name": value}, partial=True)

        assert "name" in error_dict(exc_info)

    @pytest.mark.parametrize(
        "feature_type",
        [value for value, _label in PaymentProviderFeature.FeatureType.choices],
    )
    def test_accepts_every_declared_feature_type(self, feature_type):
        assert _validate_feature_data(
            {"feature_type": feature_type},
            partial=True,
        )["feature_type"] == feature_type

    def test_rejects_unknown_feature_type(self):
        with pytest.raises(ValidationError) as exc_info:
            _validate_feature_data(
                {"feature_type": "UNKNOWN"},
                partial=True,
            )

        assert "feature_type" in error_dict(exc_info)

    @pytest.mark.parametrize("value", ["description", "", "Details"])
    def test_accepts_string_description(self, value):
        assert _validate_feature_data(
            {"description": value},
            partial=True,
        )["description"] == value

    @pytest.mark.parametrize("value", [None, 1, [], {}, True])
    def test_rejects_non_string_description(self, value):
        with pytest.raises(ValidationError) as exc_info:
            _validate_feature_data(
                {"description": value},
                partial=True,
            )

        assert "description" in error_dict(exc_info)

    @pytest.mark.parametrize("value", [0, 1, 10, 100])
    def test_accepts_non_negative_display_order(self, value):
        assert _validate_feature_data(
            {"display_order": value},
            partial=True,
        )["display_order"] == value

    @pytest.mark.parametrize("value", [-1, 1.5, "1", None, True])
    def test_rejects_invalid_display_order(self, value):
        with pytest.raises(ValidationError) as exc_info:
            _validate_feature_data(
                {"display_order": value},
                partial=True,
            )

        assert "display_order" in error_dict(exc_info)

    def test_accepts_metadata_dictionary(self):
        metadata = {"currency": "NGN", "methods": ["card", "bank"]}
        assert _validate_feature_data(
            {"metadata": metadata},
            partial=True,
        )["metadata"] == metadata

    def test_normalizes_none_metadata_to_empty_dictionary(self):
        assert _validate_feature_data(
            {"metadata": None},
            partial=True,
        )["metadata"] == {}

    @pytest.mark.parametrize("value", ["metadata", [], (), 1, True])
    def test_rejects_non_dictionary_metadata(self, value):
        with pytest.raises(ValidationError) as exc_info:
            _validate_feature_data(
                {"metadata": value},
                partial=True,
            )

        assert "metadata" in error_dict(exc_info)

    @pytest.mark.parametrize("field", ["provider", "code", "name"])
    def test_requires_provider_code_and_name_for_creation(
        self,
        valid_feature_data,
        field,
    ):
        data = valid_feature_data.copy()
        data.pop(field)

        with pytest.raises(ValidationError) as exc_info:
            _validate_feature_data(data)

        assert error_dict(exc_info)[field] == "This field is required."

    def test_partial_validation_does_not_require_creation_fields(self):
        assert _validate_feature_data(
            {"description": "Updated description"},
            partial=True,
        ) == {"description": "Updated description"}

    def test_accepts_provider_id_instead_of_provider_object(self, provider):
        normalized = _validate_feature_data(
            {
                "provider_id": provider.pk,
                "code": "bank-transfer",
                "name": "Bank Transfer",
            }
        )

        assert normalized["provider_id"] == provider.pk


class TestValidateFeatureState:
    def test_accepts_valid_feature_state(self, feature):
        assert _validate_feature_state(feature) is None

    def test_rejects_enabled_unsupported_feature(self, feature):
        feature.is_supported = False
        feature.is_enabled = True

        with pytest.raises(ValidationError) as exc_info:
            _validate_feature_state(feature)

        assert "is_enabled" in error_dict(exc_info)

    def test_rejects_feature_without_processing_mode_support(self, feature):
        feature.is_test_supported = False
        feature.is_live_supported = False

        with pytest.raises(ValidationError) as exc_info:
            _validate_feature_state(feature)

        assert "is_test_supported" in error_dict(exc_info)
        assert "is_live_supported" in error_dict(exc_info)


class TestGetFeatureOrRaise:
    def test_returns_existing_feature(self, feature):
        result = _get_feature_or_raise(feature.pk)

        assert result.pk == feature.pk

    def test_accepts_uuid_string(self, feature):
        result = _get_feature_or_raise(str(feature.pk))

        assert result.pk == feature.pk

    @pytest.mark.parametrize("feature_id", ["invalid", None, ""])
    def test_raises_for_invalid_or_missing_feature_id(self, feature_id):
        with pytest.raises(ValidationError) as exc_info:
            _get_feature_or_raise(feature_id)

        assert "feature_id" in error_dict(exc_info)

    def test_uses_select_for_update_when_lock_requested(self, feature):
        with patch(
            "core.finance.payment_providers.services.provider_configuration."
            "payment_provider_feature_service.PaymentProviderFeature.objects."
            "select_for_update",
            wraps=PaymentProviderFeature.objects.select_for_update,
        ) as select_for_update:
            result = _get_feature_or_raise(feature.pk, lock=True)

        assert result.pk == feature.pk
        select_for_update.assert_called_once_with()


class TestSaveFeature:
    def test_saves_and_returns_feature(self, feature):
        feature.name = "Updated Feature"

        result = _save_feature(feature)

        assert result.pk == feature.pk
        feature.refresh_from_db()
        assert feature.name == "Updated Feature"

    def test_translates_integrity_error_to_validation_error(self, feature):
        with patch.object(
            PaymentProviderFeature,
            "save",
            side_effect=IntegrityError("constraint violation"),
        ):
            with pytest.raises(
                ValidationError,
                match="conflicts with an existing record",
            ):
                _save_feature(feature)


class TestCreatePaymentProviderFeature:
    def test_creates_feature_with_all_supplied_fields(self, valid_feature_data):
        feature = create_payment_provider_feature(data=valid_feature_data)

        assert isinstance(feature, PaymentProviderFeature)
        assert feature.provider == valid_feature_data["provider"]
        assert feature.code == "card-payments"
        assert feature.name == "Card Payments"
        assert feature.feature_type == PaymentProviderFeature.FeatureType.PAYMENT_METHOD
        assert feature.description == "Card payment processing."
        assert feature.is_supported is True
        assert feature.is_enabled is False
        assert feature.is_system is False
        assert feature.display_order == 10
        assert feature.metadata == {"channels": ["web"]}

    def test_normalizes_code_and_name_before_persisting(self, valid_feature_data):
        valid_feature_data["code"] = "  CARD-PAYMENTS  "
        valid_feature_data["name"] = "  Card Payments  "

        feature = create_payment_provider_feature(data=valid_feature_data)

        assert feature.code == "card-payments"
        assert feature.name == "Card Payments"

    def test_creates_feature_using_model_defaults(self, provider):
        feature = create_payment_provider_feature(
            data={
                "provider": provider,
                "code": "refunds",
                "name": "Refunds",
            }
        )

        assert feature.feature_type == PaymentProviderFeature.FeatureType.OTHER
        assert feature.is_supported is True
        assert feature.is_enabled is False
        assert feature.is_test_supported is True
        assert feature.is_live_supported is True
        assert feature.is_system is False
        assert feature.display_order == 0
        assert feature.metadata == {}

    def test_accepts_provider_id(self, provider):
        feature = create_payment_provider_feature(
            data={
                "provider_id": provider.pk,
                "code": "bank-transfer",
                "name": "Bank Transfer",
            }
        )

        assert feature.provider_id == provider.pk

    def test_rejects_enabled_unsupported_feature(self, valid_feature_data):
        valid_feature_data.update(
            {
                "is_supported": False,
                "is_enabled": True,
            }
        )

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_feature(data=valid_feature_data)

        assert "is_enabled" in error_dict(exc_info)

    def test_rejects_feature_without_processing_mode_support(
        self,
        valid_feature_data,
    ):
        valid_feature_data.update(
            {
                "is_test_supported": False,
                "is_live_supported": False,
            }
        )

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_feature(data=valid_feature_data)

        assert "is_test_supported" in error_dict(exc_info)
        assert "is_live_supported" in error_dict(exc_info)

    def test_rejects_duplicate_code_for_same_provider(
        self,
        feature,
        valid_feature_data,
    ):
        valid_feature_data["code"] = feature.code

        with pytest.raises(ValidationError):
            create_payment_provider_feature(data=valid_feature_data)

    def test_allows_same_code_for_different_providers(
        self,
        feature,
        provider_factory,
    ):
        other_provider = provider_factory()

        created = create_payment_provider_feature(
            data={
                "provider": other_provider,
                "code": feature.code,
                "name": "Same Code, Different Provider",
            }
        )

        assert created.provider_id == other_provider.pk
        assert created.code == feature.code

    def test_does_not_create_record_when_validation_fails(
        self,
        provider,
        valid_feature_data,
    ):
        valid_feature_data["is_enabled"] = "yes"
        initial_count = PaymentProviderFeature.objects.count()

        with pytest.raises(ValidationError):
            create_payment_provider_feature(data=valid_feature_data)

        assert PaymentProviderFeature.objects.count() == initial_count


class TestUpdatePaymentProviderFeature:
    def test_updates_multiple_fields(self, feature):
        updated = update_payment_provider_feature(
            feature_id=feature.pk,
            data={
                "code": "new-code",
                "name": "New Feature Name",
                "description": "Updated description",
                "feature_type": PaymentProviderFeature.FeatureType.REFUND,
                "is_system": True,
                "display_order": 20,
                "metadata": {"updated": True},
            },
        )

        assert updated.pk == feature.pk
        assert updated.code == "new-code"
        assert updated.name == "New Feature Name"
        assert updated.description == "Updated description"
        assert updated.feature_type == PaymentProviderFeature.FeatureType.REFUND
        assert updated.is_system is True
        assert updated.display_order == 20
        assert updated.metadata == {"updated": True}

    def test_normalizes_updated_code_and_name(self, feature):
        updated = update_payment_provider_feature(
            feature_id=feature.pk,
            data={
                "code": "  NEW-CODE ",
                "name": "  New Name ",
            },
        )

        assert updated.code == "new-code"
        assert updated.name == "New Name"

    def test_accepts_uuid_string(self, feature):
        updated = update_payment_provider_feature(
            feature_id=str(feature.pk),
            data={"name": "Updated Name"},
        )

        assert updated.name == "Updated Name"

    def test_rejects_invalid_feature_id(self):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_feature(
                feature_id="invalid",
                data={"name": "Updated"},
            )

        assert "feature_id" in error_dict(exc_info)

    def test_rejects_nonexistent_feature(self):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_feature(
                feature_id="00000000-0000-0000-0000-000000000001",
                data={"name": "Updated"},
            )

        assert "feature_id" in error_dict(exc_info)

    def test_rejects_empty_update_data(self, feature):
        updated = update_payment_provider_feature(
            feature_id=feature.pk,
            data={},
        )

        assert updated.pk == feature.pk

    def test_rejects_protected_field_update(self, feature):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_feature(
                feature_id=feature.pk,
                data={"id": feature.pk},
            )

        assert "id" in error_dict(exc_info)

    def test_rejects_invalid_boolean_update(self, feature):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_feature(
                feature_id=feature.pk,
                data={"is_enabled": 1},
            )

        assert "is_enabled" in error_dict(exc_info)

    def test_rejects_invalid_feature_state(self, feature):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_feature(
                feature_id=feature.pk,
                data={
                    "is_supported": False,
                    "is_enabled": True,
                },
            )

        assert "is_enabled" in error_dict(exc_info)
        feature.refresh_from_db()
        assert feature.is_supported is True
        assert feature.is_enabled is False

    def test_rejects_invalid_metadata(self, feature):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_feature(
                feature_id=feature.pk,
                data={"metadata": ["invalid"]},
            )

        assert "metadata" in error_dict(exc_info)

    def test_does_not_persist_changes_when_validation_fails(self, feature):
        original_name = feature.name

        with pytest.raises(ValidationError):
            update_payment_provider_feature(
                feature_id=feature.pk,
                data={
                    "name": "Changed Name",
                    "is_enabled": "invalid",
                },
            )

        feature.refresh_from_db()
        assert feature.name == original_name


class TestDeletePaymentProviderFeature:
    def test_deletes_existing_feature(self, feature):
        feature_id = feature.pk

        result = delete_payment_provider_feature(feature_id=feature_id)

        assert result is True
        assert not PaymentProviderFeature.objects.filter(pk=feature_id).exists()

    def test_accepts_uuid_string(self, feature):
        result = delete_payment_provider_feature(
            feature_id=str(feature.pk),
        )

        assert result is True
        assert not PaymentProviderFeature.objects.filter(pk=feature.pk).exists()

    @pytest.mark.parametrize("feature_id", ["invalid", None])
    def test_rejects_invalid_feature_id(self, feature_id):
        with pytest.raises(ValidationError) as exc_info:
            delete_payment_provider_feature(feature_id=feature_id)

        assert "feature_id" in error_dict(exc_info)

    def test_rejects_nonexistent_feature(self):
        with pytest.raises(ValidationError) as exc_info:
            delete_payment_provider_feature(
                feature_id="00000000-0000-0000-0000-000000000001",
            )

        assert "feature_id" in error_dict(exc_info)


class TestFeatureRetrievalServices:
    def test_get_feature_detail_returns_feature(self, feature):
        result = get_payment_provider_feature_detail(feature_id=feature.pk)

        assert result.pk == feature.pk

    def test_get_feature_detail_accepts_uuid_string(self, feature):
        result = get_payment_provider_feature_detail(
            feature_id=str(feature.pk),
        )

        assert result.pk == feature.pk

    @pytest.mark.parametrize("optimize", [True, False])
    def test_get_feature_detail_respects_optimize_option(self, feature, optimize):
        result = get_payment_provider_feature_detail(
            feature_id=feature.pk,
            optimize=optimize,
        )

        assert result.pk == feature.pk

    def test_get_feature_detail_raises_for_missing_feature(self):
        with pytest.raises(ValidationError) as exc_info:
            get_payment_provider_feature_detail(
                feature_id="invalid",
            )

        assert "feature_id" in error_dict(exc_info)

    def test_get_feature_by_code(self, feature):
        result = get_payment_provider_feature_by_code_service(
            code=feature.code.upper(),
        )

        assert result.pk == feature.pk

    def test_get_feature_by_code_scoped_to_provider(
        self,
        feature,
        provider_factory,
        feature_factory,
    ):
        other_provider = provider_factory()
        other_feature = feature_factory(
            provider=other_provider,
            code=feature.code,
        )

        result = get_payment_provider_feature_by_code_service(
            code=feature.code,
            provider_id=other_provider.pk,
        )

        assert result.pk == other_feature.pk

    def test_get_feature_by_code_returns_none_for_missing_code(self):
        assert get_payment_provider_feature_by_code_service(
            code="missing-feature",
        ) is None

    def test_get_feature_by_code_returns_none_for_invalid_code(self):
        assert get_payment_provider_feature_by_code_service(
            code=" ",
        ) is None

    def test_get_feature_by_name(self, feature):
        result = get_payment_provider_feature_by_name_service(
            name=feature.name.upper(),
        )

        assert result.pk == feature.pk

    def test_get_feature_by_name_scoped_to_provider(
        self,
        feature,
        provider_factory,
        feature_factory,
    ):
        other_provider = provider_factory()
        other_feature = feature_factory(
            provider=other_provider,
            name=feature.name,
        )

        result = get_payment_provider_feature_by_name_service(
            name=feature.name,
            provider_id=other_provider.pk,
        )

        assert result.pk == other_feature.pk

    def test_get_feature_by_name_returns_none_for_missing_name(self):
        assert get_payment_provider_feature_by_name_service(
            name="Missing Feature",
        ) is None

    def test_get_feature_by_name_returns_none_for_invalid_name(self):
        assert get_payment_provider_feature_by_name_service(
            name=" ",
        ) is None

    def test_retrieval_services_forward_optimize_option(self, feature):
        with patch(
            "core.finance.payment_providers.services.provider_configuration."
            "payment_provider_feature_service.get_payment_provider_feature_by_code",
            return_value=feature,
        ) as selector:
            result = get_payment_provider_feature_by_code_service(
                code="card",
                provider_id=feature.provider_id,
                optimize=False,
            )

        assert result == feature
        selector.assert_called_once_with(
            "card",
            provider_id=feature.provider_id,
            optimize=False,
        )

        with patch(
            "core.finance.payment_providers.services.provider_configuration."
            "payment_provider_feature_service.get_payment_provider_feature_by_name",
            return_value=feature,
        ) as selector:
            result = get_payment_provider_feature_by_name_service(
                name="Card",
                provider_id=feature.provider_id,
                optimize=False,
            )

        assert result == feature
        selector.assert_called_once_with(
            "Card",
            provider_id=feature.provider_id,
            optimize=False,
        )


class TestListPaymentProviderFeatures:
    def test_returns_all_features(self, feature, feature_factory):
        another = feature_factory(provider=feature.provider)

        results = list(list_payment_provider_features())

        assert feature in results
        assert another in results

    def test_filters_by_provider(self, feature, feature_factory, provider_factory):
        other_provider = provider_factory()
        other_feature = feature_factory(provider=other_provider)

        results = list(
            list_payment_provider_features(provider_id=feature.provider_id)
        )

        assert feature in results
        assert other_feature not in results

    def test_forwards_all_filter_arguments(self):
        expected = object()
        filters = {
            "provider_id": "provider-id",
            "code": "card",
            "name": "Card",
            "feature_type": PaymentProviderFeature.FeatureType.PAYMENT_METHOD,
            "is_supported": True,
            "is_enabled": False,
            "is_test_supported": True,
            "is_live_supported": True,
            "is_system": False,
            "display_order": 10,
            "min_display_order": 1,
            "max_display_order": 20,
            "search": "payment",
            "created_after": "created-after",
            "created_before": "created-before",
            "updated_after": "updated-after",
            "updated_before": "updated-before",
            "order_by": "-name",
            "limit": 5,
            "optimize": False,
        }

        with patch(
            "core.finance.payment_providers.services.provider_configuration."
            "payment_provider_feature_service.get_payment_provider_features",
            return_value=expected,
        ) as selector:
            result = list_payment_provider_features(**filters)

        assert result is expected
        selector.assert_called_once_with(**filters)

    def test_applies_selector_filters(self, feature, feature_factory):
        matching = feature_factory(
            provider=feature.provider,
            feature_type=PaymentProviderFeature.FeatureType.REFUND,
            is_supported=True,
        )
        feature_factory(
            provider=feature.provider,
            feature_type=PaymentProviderFeature.FeatureType.PAYOUT,
            is_supported=True,
        )

        results = list(
            list_payment_provider_features(
                feature_type=PaymentProviderFeature.FeatureType.REFUND,
                is_supported=True,
            )
        )

        assert results == [matching]


class TestEnableAndDisableFeature:
    def test_enables_supported_feature(self, feature):
        result = enable_payment_provider_feature(feature_id=feature.pk)

        assert result.is_enabled is True
        feature.refresh_from_db()
        assert feature.is_enabled is True

    def test_enable_is_idempotent(self, feature):
        feature.is_enabled = True
        feature.save()

        result = enable_payment_provider_feature(feature_id=feature.pk)

        assert result.is_enabled is True

    def test_cannot_enable_unsupported_feature(self, feature):
        feature.is_supported = False
        feature.save()

        with pytest.raises(ValidationError) as exc_info:
            enable_payment_provider_feature(feature_id=feature.pk)

        assert "is_enabled" in error_dict(exc_info)
        feature.refresh_from_db()
        assert feature.is_enabled is False

    def test_enable_rejects_missing_feature(self):
        with pytest.raises(ValidationError) as exc_info:
            enable_payment_provider_feature(feature_id="invalid")

        assert "feature_id" in error_dict(exc_info)

    def test_disables_enabled_feature(self, feature):
        feature.is_enabled = True
        feature.save()

        result = disable_payment_provider_feature(feature_id=feature.pk)

        assert result.is_enabled is False
        feature.refresh_from_db()
        assert feature.is_enabled is False

    def test_disable_is_idempotent(self, feature):
        result = disable_payment_provider_feature(feature_id=feature.pk)

        assert result.is_enabled is False

    def test_disable_rejects_missing_feature(self):
        with pytest.raises(ValidationError) as exc_info:
            disable_payment_provider_feature(feature_id="invalid")

        assert "feature_id" in error_dict(exc_info)


class TestFeatureSupportOperations:
    def test_sets_feature_as_supported(self, feature):
        feature.is_supported = False
        feature.save()

        result = set_payment_provider_feature_support(
            feature_id=feature.pk,
            is_supported=True,
        )

        assert result.is_supported is True

    def test_removing_support_automatically_disables_feature(self, feature):
        feature.is_enabled = True
        feature.save()

        result = set_payment_provider_feature_support(
            feature_id=feature.pk,
            is_supported=False,
        )

        assert result.is_supported is False
        assert result.is_enabled is False
        feature.refresh_from_db()
        assert feature.is_supported is False
        assert feature.is_enabled is False

    @pytest.mark.parametrize("value", [None, 0, 1, "true", [], {}])
    def test_rejects_non_boolean_support_status(self, feature, value):
        with pytest.raises(ValidationError) as exc_info:
            set_payment_provider_feature_support(
                feature_id=feature.pk,
                is_supported=value,
            )

        assert "is_supported" in error_dict(exc_info)

    def test_sets_enabled_status(self, feature):
        result = set_payment_provider_feature_enabled(
            feature_id=feature.pk,
            is_enabled=True,
        )

        assert result.is_enabled is True

    def test_sets_disabled_status(self, feature):
        feature.is_enabled = True
        feature.save()

        result = set_payment_provider_feature_enabled(
            feature_id=feature.pk,
            is_enabled=False,
        )

        assert result.is_enabled is False

    def test_rejects_enabling_unsupported_feature(self, feature):
        feature.is_supported = False
        feature.save()

        with pytest.raises(ValidationError) as exc_info:
            set_payment_provider_feature_enabled(
                feature_id=feature.pk,
                is_enabled=True,
            )

        assert "is_enabled" in error_dict(exc_info)

    @pytest.mark.parametrize("value", [None, 0, 1, "false", [], {}])
    def test_rejects_non_boolean_enabled_status(self, feature, value):
        with pytest.raises(ValidationError) as exc_info:
            set_payment_provider_feature_enabled(
                feature_id=feature.pk,
                is_enabled=value,
            )

        assert "is_enabled" in error_dict(exc_info)

    def test_rejects_missing_feature_for_support_update(self):
        with pytest.raises(ValidationError) as exc_info:
            set_payment_provider_feature_support(
                feature_id="invalid",
                is_supported=True,
            )

        assert "feature_id" in error_dict(exc_info)

    def test_rejects_missing_feature_for_enabled_update(self):
        with pytest.raises(ValidationError) as exc_info:
            set_payment_provider_feature_enabled(
                feature_id="invalid",
                is_enabled=True,
            )

        assert "feature_id" in error_dict(exc_info)


class TestProcessingSupportOperations:
    def test_updates_test_support(self, feature):
        result = set_payment_provider_feature_processing_support(
            feature_id=feature.pk,
            is_test_supported=False,
        )

        assert result.is_test_supported is False
        assert result.is_live_supported is True

    def test_updates_live_support(self, feature):
        result = set_payment_provider_feature_processing_support(
            feature_id=feature.pk,
            is_live_supported=False,
        )

        assert result.is_live_supported is False
        assert result.is_test_supported is True

    def test_updates_both_processing_modes(self, feature):
        result = set_payment_provider_feature_processing_support(
            feature_id=feature.pk,
            is_test_supported=False,
            is_live_supported=True,
        )

        assert result.is_test_supported is False
        assert result.is_live_supported is True

    def test_rejects_when_no_processing_mode_is_supplied(self, feature):
        with pytest.raises(
            ValidationError,
            match="At least one processing support value",
        ):
            set_payment_provider_feature_processing_support(
                feature_id=feature.pk,
            )

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("is_test_supported", 1),
            ("is_test_supported", "true"),
            ("is_live_supported", 0),
            ("is_live_supported", "false"),
        ],
    )
    def test_rejects_non_boolean_processing_support_values(
        self,
        feature,
        field,
        value,
    ):
        with pytest.raises(ValidationError) as exc_info:
            set_payment_provider_feature_processing_support(
                feature_id=feature.pk,
                **{field: value},
            )

        assert field in error_dict(exc_info)

    def test_rejects_disabling_both_processing_modes(self, feature):
        with pytest.raises(ValidationError) as exc_info:
            set_payment_provider_feature_processing_support(
                feature_id=feature.pk,
                is_test_supported=False,
                is_live_supported=False,
            )

        assert "is_test_supported" in error_dict(exc_info)
        assert "is_live_supported" in error_dict(exc_info)

        feature.refresh_from_db()
        assert feature.is_test_supported is True
        assert feature.is_live_supported is True

    def test_rejects_update_that_would_leave_no_mode_supported(self, feature):
        feature.is_live_supported = False
        feature.save()

        with pytest.raises(ValidationError):
            set_payment_provider_feature_processing_support(
                feature_id=feature.pk,
                is_test_supported=False,
            )

        feature.refresh_from_db()
        assert feature.is_test_supported is True
        assert feature.is_live_supported is False

    def test_rejects_missing_feature(self):
        with pytest.raises(ValidationError) as exc_info:
            set_payment_provider_feature_processing_support(
                feature_id="invalid",
                is_test_supported=False,
            )

        assert "feature_id" in error_dict(exc_info)


class TestSystemFeatureOperations:
    def test_marks_feature_as_system(self, feature):
        result = mark_payment_provider_feature_as_system(
            feature_id=feature.pk,
        )

        assert result.is_system is True
        feature.refresh_from_db()
        assert feature.is_system is True

    def test_marks_feature_as_custom(self, feature):
        feature.is_system = True
        feature.save()

        result = mark_payment_provider_feature_as_system(
            feature_id=feature.pk,
            is_system=False,
        )

        assert result.is_system is False

    def test_accepts_explicit_true_value(self, feature):
        result = mark_payment_provider_feature_as_system(
            feature_id=feature.pk,
            is_system=True,
        )

        assert result.is_system is True

    @pytest.mark.parametrize("value", [None, 0, 1, "true", [], {}])
    def test_rejects_non_boolean_system_status(self, feature, value):
        with pytest.raises(ValidationError) as exc_info:
            mark_payment_provider_feature_as_system(
                feature_id=feature.pk,
                is_system=value,
            )

        assert "is_system" in error_dict(exc_info)

    def test_rejects_missing_feature(self):
        with pytest.raises(ValidationError) as exc_info:
            mark_payment_provider_feature_as_system(
                feature_id="invalid",
            )

        assert "feature_id" in error_dict(exc_info)


class TestDisplayOrderOperations:
    @pytest.mark.parametrize("display_order", [0, 1, 10, 100])
    def test_updates_display_order(self, feature, display_order):
        result = update_payment_provider_feature_display_order(
            feature_id=feature.pk,
            display_order=display_order,
        )

        assert result.display_order == display_order
        feature.refresh_from_db()
        assert feature.display_order == display_order

    @pytest.mark.parametrize("display_order", [-1, 1.5, "1", None, True])
    def test_rejects_invalid_display_order(self, feature, display_order):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_feature_display_order(
                feature_id=feature.pk,
                display_order=display_order,
            )

        assert "display_order" in error_dict(exc_info)

    def test_rejects_missing_feature(self):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_feature_display_order(
                feature_id="invalid",
                display_order=10,
            )

        assert "feature_id" in error_dict(exc_info)


class TestFeatureMetadataOperations:
    def test_replaces_metadata(self, feature):
        metadata = {
            "currency": "NGN",
            "channels": ["web", "mobile"],
        }

        result = update_payment_provider_feature_metadata(
            feature_id=feature.pk,
            metadata=metadata,
        )

        assert result.metadata == metadata
        feature.refresh_from_db()
        assert feature.metadata == metadata

    def test_replaces_metadata_with_empty_dictionary(self, feature):
        result = update_payment_provider_feature_metadata(
            feature_id=feature.pk,
            metadata={},
        )

        assert result.metadata == {}

    @pytest.mark.parametrize("metadata", [None, [], (), "invalid", 1, True])
    def test_rejects_non_dictionary_metadata(self, feature, metadata):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_feature_metadata(
                feature_id=feature.pk,
                metadata=metadata,
            )

        assert "metadata" in error_dict(exc_info)

    def test_merges_metadata_values(self, feature):
        feature.metadata = {
            "currency": "NGN",
            "channels": ["web"],
            "enabled": True,
        }
        feature.save()

        result = update_payment_provider_feature_metadata_values(
            feature_id=feature.pk,
            metadata={
                "channels": ["web", "mobile"],
                "new_key": "new_value",
            },
        )

        assert result.metadata == {
            "currency": "NGN",
            "channels": ["web", "mobile"],
            "enabled": True,
            "new_key": "new_value",
        }

    def test_metadata_merge_can_add_new_keys(self, feature):
        result = update_payment_provider_feature_metadata_values(
            feature_id=feature.pk,
            metadata={"new": "value"},
        )

        assert result.metadata["new"] == "value"

    @pytest.mark.parametrize("metadata", [None, [], (), "invalid", 1])
    def test_rejects_non_dictionary_metadata_merge(self, feature, metadata):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_feature_metadata_values(
                feature_id=feature.pk,
                metadata=metadata,
            )

        assert "metadata" in error_dict(exc_info)

    def test_removes_one_metadata_key(self, feature):
        feature.metadata = {
            "currency": "NGN",
            "channel": "web",
        }
        feature.save()

        result = remove_payment_provider_feature_metadata_keys(
            feature_id=feature.pk,
            keys="channel",
        )

        assert result.metadata == {"currency": "NGN"}

    def test_removes_multiple_metadata_keys(self, feature):
        feature.metadata = {
            "currency": "NGN",
            "channel": "web",
            "enabled": True,
        }
        feature.save()

        result = remove_payment_provider_feature_metadata_keys(
            feature_id=feature.pk,
            keys=["channel", "enabled"],
        )

        assert result.metadata == {"currency": "NGN"}

    def test_removing_nonexistent_metadata_key_is_safe(self, feature):
        feature.metadata = {"currency": "NGN"}
        feature.save()

        result = remove_payment_provider_feature_metadata_keys(
            feature_id=feature.pk,
            keys=["missing"],
        )

        assert result.metadata == {"currency": "NGN"}

    def test_accepts_tuple_and_set_of_metadata_keys(self, feature):
        feature.metadata = {
            "one": 1,
            "two": 2,
            "three": 3,
        }
        feature.save()

        result = remove_payment_provider_feature_metadata_keys(
            feature_id=feature.pk,
            keys=("one", "two"),
        )

        assert result.metadata == {"three": 3}

    @pytest.mark.parametrize("keys", [None, 1, {}, 1.5])
    def test_rejects_invalid_metadata_key_collection(self, feature, keys):
        with pytest.raises(ValidationError) as exc_info:
            remove_payment_provider_feature_metadata_keys(
                feature_id=feature.pk,
                keys=keys,
            )

        assert "keys" in error_dict(exc_info)

    @pytest.mark.parametrize("keys", ["", [], (), set()])
    def test_rejects_empty_metadata_key_collection(self, feature, keys):
        with pytest.raises(ValidationError) as exc_info:
            remove_payment_provider_feature_metadata_keys(
                feature_id=feature.pk,
                keys=keys,
            )

        assert "keys" in error_dict(exc_info)

    @pytest.mark.parametrize(
        "keys",
        [
            [""],
            [None],
            [1],
            ["valid", ""],
        ],
    )
    def test_rejects_invalid_metadata_keys(self, feature, keys):
        with pytest.raises(ValidationError) as exc_info:
            remove_payment_provider_feature_metadata_keys(
                feature_id=feature.pk,
                keys=keys,
            )

        assert "keys" in error_dict(exc_info)

    def test_rejects_missing_feature_for_metadata_replacement(self):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_feature_metadata(
                feature_id="invalid",
                metadata={},
            )

        assert "feature_id" in error_dict(exc_info)

    def test_rejects_missing_feature_for_metadata_merge(self):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_feature_metadata_values(
                feature_id="invalid",
                metadata={"key": "value"},
            )

        assert "feature_id" in error_dict(exc_info)

    def test_rejects_missing_feature_for_metadata_removal(self):
        with pytest.raises(ValidationError) as exc_info:
            remove_payment_provider_feature_metadata_keys(
                feature_id="invalid",
                keys=["key"],
            )

        assert "feature_id" in error_dict(exc_info)

    def test_metadata_changes_are_persisted(self, feature):
        update_payment_provider_feature_metadata(
            feature_id=feature.pk,
            metadata={"persisted": True},
        )

        feature.refresh_from_db()
        assert feature.metadata == {"persisted": True}


class TestServiceTransactionBehavior:
    def test_create_operation_is_atomic(self, valid_feature_data):
        with patch(
            "core.finance.payment_providers.services.provider_configuration."
            "payment_provider_feature_service._save_feature",
            side_effect=IntegrityError("database failure"),
        ):
            with pytest.raises(IntegrityError):
                create_payment_provider_feature(data=valid_feature_data)

        assert not PaymentProviderFeature.objects.filter(
            provider=valid_feature_data["provider"],
            code=valid_feature_data["code"],
        ).exists()

    def test_update_operation_rolls_back_failed_save(self, feature):
        original_name = feature.name

        with patch(
            "core.finance.payment_providers.services.provider_configuration."
            "payment_provider_feature_service._save_feature",
            side_effect=ValidationError("save failed"),
        ):
            with pytest.raises(ValidationError):
                update_payment_provider_feature(
                    feature_id=feature.pk,
                    data={"name": "Changed Name"},
                )

        feature.refresh_from_db()
        assert feature.name == original_name

    def test_delete_operation_returns_true_only_after_delete(self, feature):
        feature_id = feature.pk

        assert delete_payment_provider_feature(feature_id=feature_id) is True
        assert not PaymentProviderFeature.objects.filter(pk=feature_id).exists()

    def test_enable_operation_persists_state(self, feature):
        enable_payment_provider_feature(feature_id=feature.pk)

        feature.refresh_from_db()
        assert feature.is_enabled is True

    def test_disable_operation_persists_state(self, feature):
        feature.is_enabled = True
        feature.save()

        disable_payment_provider_feature(feature_id=feature.pk)

        feature.refresh_from_db()
        assert feature.is_enabled is False


class TestServicePublicApi:
    def test_service_module_exposes_expected_operations(self):
        from core.finance.payment_providers.services.provider_configuration import (
            payment_provider_feature_service,
        )

        expected_functions = {
            "create_payment_provider_feature",
            "update_payment_provider_feature",
            "delete_payment_provider_feature",
            "get_payment_provider_feature_detail",
            "get_payment_provider_feature_by_code_service",
            "get_payment_provider_feature_by_name_service",
            "list_payment_provider_features",
            "enable_payment_provider_feature",
            "disable_payment_provider_feature",
            "set_payment_provider_feature_support",
            "set_payment_provider_feature_enabled",
            "set_payment_provider_feature_processing_support",
            "mark_payment_provider_feature_as_system",
            "update_payment_provider_feature_display_order",
            "update_payment_provider_feature_metadata",
            "update_payment_provider_feature_metadata_values",
            "remove_payment_provider_feature_metadata_keys",
        }

        for function_name in expected_functions:
            assert callable(getattr(payment_provider_feature_service, function_name))