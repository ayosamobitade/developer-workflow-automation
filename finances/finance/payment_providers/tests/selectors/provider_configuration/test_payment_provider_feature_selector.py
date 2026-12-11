from datetime import timedelta
from uuid import uuid4

import pytest
from django.db.models import QuerySet
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from django.db import connection

from core.finance.payment_providers.models.provider_configuration.payment_provider_feature import (
    PaymentProviderFeature,
)
from core.finance.payment_providers.selectors.provider_configuration.payment_provider_feature_selector import (
    ALLOWED_FEATURE_ORDERING_FIELDS,
    DEFAULT_FEATURE_ORDERING,
    _normalize_feature_id,
    _normalize_ordering,
    _normalize_provider_id,
    count_payment_provider_features,
    get_custom_payment_provider_features,
    get_disabled_payment_provider_features,
    get_enabled_payment_provider_features,
    get_live_supported_payment_provider_features,
    get_payment_provider_feature,
    get_payment_provider_feature_by_code,
    get_payment_provider_feature_by_id,
    get_payment_provider_feature_by_name,
    get_payment_provider_feature_ids,
    get_payment_provider_feature_queryset,
    get_payment_provider_feature_type_values,
    get_payment_provider_feature_types,
    get_payment_provider_feature_values,
    get_payment_provider_features,
    get_payment_provider_features_by_provider,
    get_payment_provider_features_by_type,
    get_supported_payment_provider_features,
    get_system_payment_provider_features,
    get_test_supported_payment_provider_features,
    get_unsupported_payment_provider_features,
    payment_provider_feature_exists,
    search_payment_provider_features,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_feature_factory import (
    PaymentProviderFeatureFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def provider():
    return PaymentProviderFactory()


@pytest.fixture
def other_provider():
    return PaymentProviderFactory()


@pytest.fixture
def feature(provider):
    return PaymentProviderFeatureFactory(provider=provider)


@pytest.fixture
def feature_set(provider, other_provider):
    return {
        "supported_enabled": PaymentProviderFeatureFactory(
            provider=provider,
            code="card-payment",
            name="Card Payment",
            feature_type=PaymentProviderFeature.FeatureType.PAYMENT_METHOD,
            is_supported=True,
            is_enabled=True,
            is_test_supported=True,
            is_live_supported=True,
            is_system=False,
            display_order=1,
            description="Card payment processing",
        ),
        "supported_disabled": PaymentProviderFeatureFactory(
            provider=provider,
            code="refund-processing",
            name="Refund Processing",
            feature_type=PaymentProviderFeature.FeatureType.REFUND,
            is_supported=True,
            is_enabled=False,
            is_test_supported=True,
            is_live_supported=False,
            is_system=True,
            display_order=2,
            description="Refund processing capability",
        ),
        "unsupported": PaymentProviderFeatureFactory(
            provider=provider,
            code="payout-processing",
            name="Payout Processing",
            feature_type=PaymentProviderFeature.FeatureType.PAYOUT,
            is_supported=False,
            is_enabled=False,
            is_test_supported=False,
            is_live_supported=True,
            is_system=False,
            display_order=3,
            description="Payout processing capability",
        ),
        "test_only": PaymentProviderFeatureFactory(
            provider=provider,
            code="test-tokenization",
            name="Test Tokenization",
            feature_type=PaymentProviderFeature.FeatureType.TOKENIZATION,
            is_supported=True,
            is_enabled=True,
            is_test_supported=True,
            is_live_supported=False,
            is_system=True,
            display_order=4,
            description="Tokenization for test transactions",
        ),
        "live_only": PaymentProviderFeatureFactory(
            provider=other_provider,
            code="live-disputes",
            name="Live Disputes",
            feature_type=PaymentProviderFeature.FeatureType.DISPUTE,
            is_supported=True,
            is_enabled=True,
            is_test_supported=False,
            is_live_supported=True,
            is_system=False,
            display_order=5,
            description="Live dispute management",
        ),
    }


class TestIdentifierNormalization:
    def test_normalize_feature_id_accepts_uuid(self, feature):
        assert _normalize_feature_id(feature.pk) == feature.pk

    def test_normalize_feature_id_accepts_uuid_string(self, feature):
        assert _normalize_feature_id(str(feature.pk)) == feature.pk

    @pytest.mark.parametrize("value", [None, "", "invalid", object()])
    def test_normalize_feature_id_rejects_invalid_values(self, value):
        assert _normalize_feature_id(value) is None

    def test_normalize_provider_id_accepts_uuid(self, provider):
        assert _normalize_provider_id(provider.pk) == provider.pk

    def test_normalize_provider_id_accepts_uuid_string(self, provider):
        assert _normalize_provider_id(str(provider.pk)) == provider.pk

    @pytest.mark.parametrize("value", [None, "", "invalid", object()])
    def test_normalize_provider_id_rejects_invalid_values(self, value):
        assert _normalize_provider_id(value) is None


class TestOrderingNormalization:
    def test_default_ordering(self):
        assert _normalize_ordering(None) == DEFAULT_FEATURE_ORDERING
        assert DEFAULT_FEATURE_ORDERING == ("display_order", "name", "id")

    def test_string_ordering(self):
        assert _normalize_ordering("name") == ("name",)

    def test_list_ordering(self):
        assert _normalize_ordering(["-display_order", "name"]) == (
            "-display_order",
            "name",
        )

    def test_tuple_ordering(self):
        assert _normalize_ordering(("name", "-created_at")) == (
            "name",
            "-created_at",
        )

    def test_all_allowed_fields_are_accepted(self):
        for field in ALLOWED_FEATURE_ORDERING_FIELDS:
            assert _normalize_ordering(field) == (field,)

    @pytest.mark.parametrize(
        "value",
        [
            1,
            True,
            object(),
            [],
            (),
        ],
    )
    def test_invalid_ordering_container_raises(self, value):
        with pytest.raises(ValueError):
            _normalize_ordering(value)

    @pytest.mark.parametrize("value", ["", " ", None, 1])
    def test_invalid_ordering_field_raises(self, value):
        with pytest.raises(ValueError):
            _normalize_ordering([value])

    @pytest.mark.parametrize(
        "value",
        [
            "provider",
            "metadata",
            "provider__name",
            "name__icontains",
            "--name",
            "-",
        ],
    )
    def test_unsupported_ordering_field_raises(self, value):
        with pytest.raises(ValueError):
            _normalize_ordering(value)


class TestBaseQueryset:
    def test_returns_queryset(self):
        queryset = get_payment_provider_feature_queryset()

        assert isinstance(queryset, QuerySet)
        assert queryset.model is PaymentProviderFeature

    def test_optimizes_provider_relationship_by_default(self, feature):
        queryset = get_payment_provider_feature_queryset()

        with CaptureQueriesContext(connection) as queries:
            result = queryset.get(pk=feature.pk)
            provider_name = result.provider.name

        assert provider_name
        assert len(queries) == 1

    def test_can_disable_provider_relationship_optimization(self, feature):
        queryset = get_payment_provider_feature_queryset(optimize=False)

        with CaptureQueriesContext(connection) as queries:
            result = queryset.get(pk=feature.pk)
            provider_name = result.provider.name

        assert provider_name
        assert len(queries) == 2


class TestGetPaymentProviderFeatures:
    def test_returns_all_features(self, feature_set):
        results = list(get_payment_provider_features())

        assert len(results) == len(feature_set)
        assert all(isinstance(item, PaymentProviderFeature) for item in results)

    def test_filters_by_provider_uuid(self, feature_set, provider):
        results = get_payment_provider_features(provider_id=provider.pk)

        assert results.count() == 4
        assert all(item.provider_id == provider.pk for item in results)

    def test_filters_by_provider_uuid_string(self, feature_set, provider):
        results = get_payment_provider_features(provider_id=str(provider.pk))

        assert results.count() == 4

    def test_invalid_provider_id_returns_empty_queryset(self, feature_set):
        assert not get_payment_provider_features(
            provider_id="invalid-provider-id"
        ).exists()

    def test_filters_code_case_insensitively(self, feature_set):
        results = get_payment_provider_features(code="CARD-PAYMENT")

        assert list(results.values_list("code", flat=True)) == ["card-payment"]

    @pytest.mark.parametrize("code", ["", " ", None])
    def test_invalid_code_returns_empty_queryset(self, feature_set, code):
        if code is None:
            return

        assert not get_payment_provider_features(code=code).exists()

    def test_filters_name_case_insensitively(self, feature_set):
        results = get_payment_provider_features(name="card payment")

        assert list(results.values_list("code", flat=True)) == ["card-payment"]

    def test_invalid_name_returns_empty_queryset(self, feature_set):
        assert not get_payment_provider_features(name=" ").exists()

    def test_filters_by_feature_type(self, feature_set):
        results = get_payment_provider_features(
            feature_type=PaymentProviderFeature.FeatureType.REFUND
        )

        assert list(results.values_list("code", flat=True)) == [
            "refund-processing"
        ]

    def test_invalid_feature_type_returns_empty_queryset(self, feature_set):
        assert not get_payment_provider_features(
            feature_type="INVALID"
        ).exists()

    @pytest.mark.parametrize(
        ("field", "expected_code"),
        [
            ("is_supported", "payout-processing"),
            ("is_enabled", "refund-processing"),
            ("is_test_supported", "live-disputes"),
            ("is_live_supported", "refund-processing"),
            ("is_system", "card-payment"),
        ],
    )
    def test_boolean_filters(self, feature_set, field, expected_code):
        results = get_payment_provider_features(**{field: False})

        assert expected_code in results.values_list("code", flat=True)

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
    def test_boolean_filter_rejects_non_boolean_values(
        self,
        feature_set,
        field,
    ):
        with pytest.raises(ValueError):
            get_payment_provider_features(**{field: "false"})

    def test_filters_by_exact_display_order(self, feature_set):
        results = get_payment_provider_features(display_order=2)

        assert list(results.values_list("code", flat=True)) == [
            "refund-processing"
        ]

    def test_filters_by_minimum_display_order(self, feature_set):
        results = get_payment_provider_features(min_display_order=4)

        assert set(results.values_list("code", flat=True)) == {
            "test-tokenization",
            "live-disputes",
        }

    def test_filters_by_maximum_display_order(self, feature_set):
        results = get_payment_provider_features(max_display_order=2)

        assert set(results.values_list("code", flat=True)) == {
            "card-payment",
            "refund-processing",
        }

    def test_filters_by_display_order_range(self, feature_set):
        results = get_payment_provider_features(
            min_display_order=2,
            max_display_order=4,
        )

        assert set(results.values_list("code", flat=True)) == {
            "refund-processing",
            "payout-processing",
            "test-tokenization",
        }

    @pytest.mark.parametrize(
        "kwargs",
        [
            {"display_order": -1},
            {"display_order": True},
            {"min_display_order": -1},
            {"max_display_order": -1},
            {"min_display_order": True},
        ],
    )
    def test_invalid_display_order_raises(self, feature_set, kwargs):
        with pytest.raises(ValueError):
            get_payment_provider_features(**kwargs)

    def test_minimum_display_order_cannot_exceed_maximum(
        self,
        feature_set,
    ):
        with pytest.raises(ValueError):
            get_payment_provider_features(
                min_display_order=5,
                max_display_order=2,
            )

    def test_search_matches_feature_code(self, feature_set):
        results = get_payment_provider_features(search="card-pay")

        assert list(results.values_list("code", flat=True)) == [
            "card-payment"
        ]

    def test_search_matches_feature_name(self, feature_set):
        results = get_payment_provider_features(search="refund processing")

        assert list(results.values_list("code", flat=True)) == [
            "refund-processing"
        ]

    def test_search_matches_description(self, feature_set):
        results = get_payment_provider_features(search="tokenization for test")

        assert list(results.values_list("code", flat=True)) == [
            "test-tokenization"
        ]

    def test_search_matches_provider_name(self, feature_set, provider):
        results = get_payment_provider_features(search=provider.name)

        assert results.filter(provider=provider).exists()

    def test_search_matches_provider_code(self, feature_set, provider):
        results = get_payment_provider_features(search=provider.code)

        assert results.filter(provider=provider).exists()

    @pytest.mark.parametrize("search", ["", " ", None, 1])
    def test_invalid_search_returns_empty_queryset(
        self,
        feature_set,
        search,
    ):
        if search is None:
            results = get_payment_provider_features(search=None)
            assert results.count() == len(feature_set)
        else:
            assert not get_payment_provider_features(search=search).exists()

    def test_filters_by_creation_datetime(self, feature_set):
        now = timezone.now()

        results = get_payment_provider_features(
            created_after=now - timedelta(days=1),
            created_before=now + timedelta(days=1),
        )

        assert results.count() == len(feature_set)

    def test_filters_by_update_datetime(self, feature_set):
        now = timezone.now()

        results = get_payment_provider_features(
            updated_after=now - timedelta(days=1),
            updated_before=now + timedelta(days=1),
        )

        assert results.count() == len(feature_set)

    def test_invalid_creation_datetime_range_raises(self, feature_set):
        now = timezone.now()

        with pytest.raises(ValueError):
            get_payment_provider_features(
                created_after=now,
                created_before=now - timedelta(seconds=1),
            )

    def test_invalid_update_datetime_range_raises(self, feature_set):
        now = timezone.now()

        with pytest.raises(ValueError):
            get_payment_provider_features(
                updated_after=now,
                updated_before=now - timedelta(seconds=1),
            )

    def test_applies_custom_ordering(self, feature_set):
        results = get_payment_provider_features(order_by="-display_order")

        assert list(results.values_list("display_order", flat=True)) == [
            5,
            4,
            3,
            2,
            1,
        ]

    def test_preserves_model_default_ordering(self, feature_set):
        results = get_payment_provider_features()

        assert list(results.values_list("display_order", flat=True)) == [
            1,
            2,
            3,
            4,
            5,
        ]

    def test_applies_limit(self, feature_set):
        assert get_payment_provider_features(limit=2).count() == 2

    def test_zero_limit_returns_empty_queryset(self, feature_set):
        assert get_payment_provider_features(limit=0).count() == 0

    @pytest.mark.parametrize("limit", [-1, True, 1.5, "2"])
    def test_invalid_limit_raises(self, feature_set, limit):
        with pytest.raises(ValueError):
            get_payment_provider_features(limit=limit)


class TestGetSinglePaymentProviderFeature:
    def test_gets_feature_by_uuid(self, feature):
        assert get_payment_provider_feature(feature.pk) == feature

    def test_gets_feature_by_uuid_string(self, feature):
        assert get_payment_provider_feature(str(feature.pk)) == feature

    def test_invalid_feature_id_returns_none(self):
        assert get_payment_provider_feature("invalid") is None

    def test_missing_feature_returns_none(self):
        assert get_payment_provider_feature(uuid4()) is None

    def test_get_by_id_is_alias(self, feature):
        assert get_payment_provider_feature_by_id(feature.pk) == feature

    def test_get_by_code(self, feature):
        assert get_payment_provider_feature_by_code(feature.code) == feature

    def test_get_by_code_is_case_insensitive(self, feature):
        assert get_payment_provider_feature_by_code(
            feature.code.upper()
        ) == feature

    def test_get_by_code_scoped_to_provider(self, feature, other_provider):
        assert (
            get_payment_provider_feature_by_code(
                feature.code,
                provider_id=other_provider.pk,
            )
            is None
        )

    def test_get_by_code_rejects_invalid_code(self):
        assert get_payment_provider_feature_by_code("") is None
        assert get_payment_provider_feature_by_code(None) is None

    def test_get_by_code_rejects_invalid_provider_id(self, feature):
        assert (
            get_payment_provider_feature_by_code(
                feature.code,
                provider_id="invalid",
            )
            is None
        )

    def test_get_by_name(self, feature):
        assert get_payment_provider_feature_by_name(feature.name) == feature

    def test_get_by_name_is_case_insensitive(self, feature):
        assert get_payment_provider_feature_by_name(
            feature.name.upper()
        ) == feature

    def test_get_by_name_scoped_to_provider(self, feature, other_provider):
        assert (
            get_payment_provider_feature_by_name(
                feature.name,
                provider_id=other_provider.pk,
            )
            is None
        )

    def test_get_by_name_rejects_invalid_name(self):
        assert get_payment_provider_feature_by_name("") is None
        assert get_payment_provider_feature_by_name(None) is None

    def test_get_by_name_rejects_invalid_provider_id(self, feature):
        assert (
            get_payment_provider_feature_by_name(
                feature.name,
                provider_id="invalid",
            )
            is None
        )


class TestProviderAndTypeSelectors:
    def test_get_by_provider(self, feature_set, provider):
        results = get_payment_provider_features_by_provider(provider.pk)

        assert results.count() == 4
        assert all(item.provider_id == provider.pk for item in results)

    def test_get_by_provider_with_uuid_string(self, feature_set, provider):
        results = get_payment_provider_features_by_provider(str(provider.pk))

        assert results.count() == 4

    def test_get_by_provider_invalid_id_returns_empty(self, feature_set):
        assert not get_payment_provider_features_by_provider(
            "invalid"
        ).exists()

    def test_get_by_provider_filters_supported_and_enabled(
        self,
        feature_set,
        provider,
    ):
        results = get_payment_provider_features_by_provider(
            provider.pk,
            is_supported=True,
            is_enabled=True,
        )

        assert list(results.values_list("code", flat=True)) == [
            "card-payment"
        ]

    def test_get_by_provider_applies_ordering(self, feature_set, provider):
        results = get_payment_provider_features_by_provider(
            provider.pk,
            order_by="-display_order",
        )

        assert list(results.values_list("display_order", flat=True)) == [
            4,
            3,
            2,
            1,
        ]

    def test_get_by_type(self, feature_set):
        results = get_payment_provider_features_by_type(
            PaymentProviderFeature.FeatureType.REFUND
        )

        assert list(results.values_list("code", flat=True)) == [
            "refund-processing"
        ]

    def test_get_by_invalid_type_returns_empty(self, feature_set):
        assert not get_payment_provider_features_by_type("INVALID").exists()

    def test_get_by_type_filters_supported_and_enabled(self, feature_set):
        results = get_payment_provider_features_by_type(
            PaymentProviderFeature.FeatureType.PAYMENT_METHOD,
            is_supported=True,
            is_enabled=True,
        )

        assert list(results.values_list("code", flat=True)) == [
            "card-payment"
        ]

    def test_get_by_type_applies_ordering(self, feature_set):
        results = get_payment_provider_features_by_type(
            PaymentProviderFeature.FeatureType.PAYMENT_METHOD,
            order_by="-name",
        )

        assert results.first().name == "Card Payment"


class TestSupportAndEnablementSelectors:
    def test_get_supported_features(self, feature_set):
        results = get_supported_payment_provider_features()

        assert results.count() == 4
        assert all(item.is_supported for item in results)

    def test_get_supported_features_filters_provider_and_type(
        self,
        feature_set,
        provider,
    ):
        results = get_supported_payment_provider_features(
            provider_id=provider.pk,
            feature_type=PaymentProviderFeature.FeatureType.REFUND,
        )

        assert list(results.values_list("code", flat=True)) == [
            "refund-processing"
        ]

    def test_get_unsupported_features(self, feature_set):
        results = get_unsupported_payment_provider_features()

        assert list(results.values_list("code", flat=True)) == [
            "payout-processing"
        ]

    def test_get_unsupported_features_filters_provider_and_type(
        self,
        feature_set,
        provider,
    ):
        results = get_unsupported_payment_provider_features(
            provider_id=provider.pk,
            feature_type=PaymentProviderFeature.FeatureType.PAYOUT,
        )

        assert list(results.values_list("code", flat=True)) == [
            "payout-processing"
        ]

    def test_get_enabled_features(self, feature_set):
        results = get_enabled_payment_provider_features()

        assert set(results.values_list("code", flat=True)) == {
            "card-payment",
            "test-tokenization",
            "live-disputes",
        }

    def test_get_enabled_features_filters_provider_and_type(
        self,
        feature_set,
        provider,
    ):
        results = get_enabled_payment_provider_features(
            provider_id=provider.pk,
            feature_type=PaymentProviderFeature.FeatureType.PAYMENT_METHOD,
        )

        assert list(results.values_list("code", flat=True)) == [
            "card-payment"
        ]

    def test_get_disabled_features(self, feature_set):
        results = get_disabled_payment_provider_features()

        assert set(results.values_list("code", flat=True)) == {
            "refund-processing",
            "payout-processing",
        }

    def test_get_disabled_features_filters_provider_and_type(
        self,
        feature_set,
        provider,
    ):
        results = get_disabled_payment_provider_features(
            provider_id=provider.pk,
            feature_type=PaymentProviderFeature.FeatureType.REFUND,
        )

        assert list(results.values_list("code", flat=True)) == [
            "refund-processing"
        ]

    def test_get_test_supported_features(self, feature_set):
        results = get_test_supported_payment_provider_features()

        assert set(results.values_list("code", flat=True)) == {
            "card-payment",
            "refund-processing",
            "test-tokenization",
        }

    def test_get_test_supported_features_filters_provider_and_enablement(
        self,
        feature_set,
        provider,
    ):
        results = get_test_supported_payment_provider_features(
            provider_id=provider.pk,
            is_enabled=True,
        )

        assert set(results.values_list("code", flat=True)) == {
            "card-payment",
            "test-tokenization",
        }

    def test_get_live_supported_features(self, feature_set):
        results = get_live_supported_payment_provider_features()

        assert set(results.values_list("code", flat=True)) == {
            "card-payment",
            "payout-processing",
            "live-disputes",
        }

    def test_get_live_supported_features_filters_provider_and_enablement(
        self,
        feature_set,
        provider,
    ):
        results = get_live_supported_payment_provider_features(
            provider_id=provider.pk,
            is_enabled=False,
        )

        assert set(results.values_list("code", flat=True)) == {
            "refund-processing",
            "payout-processing",
        }

    def test_get_system_features(self, feature_set):
        results = get_system_payment_provider_features()

        assert set(results.values_list("code", flat=True)) == {
            "refund-processing",
            "test-tokenization",
        }

    def test_get_system_features_filters_provider_and_flags(
        self,
        feature_set,
        provider,
    ):
        results = get_system_payment_provider_features(
            provider_id=provider.pk,
            is_supported=True,
            is_enabled=False,
        )

        assert list(results.values_list("code", flat=True)) == [
            "refund-processing"
        ]

    def test_get_custom_features(self, feature_set):
        results = get_custom_payment_provider_features()

        assert set(results.values_list("code", flat=True)) == {
            "card-payment",
            "payout-processing",
            "live-disputes",
        }

    def test_get_custom_features_filters_provider_and_flags(
        self,
        feature_set,
        provider,
    ):
        results = get_custom_payment_provider_features(
            provider_id=provider.pk,
            is_supported=True,
            is_enabled=True,
        )

        assert list(results.values_list("code", flat=True)) == [
            "card-payment"
        ]

    def test_invalid_provider_id_returns_empty_for_specialized_selectors(
        self,
        feature_set,
    ):
        selectors = (
            get_supported_payment_provider_features,
            get_unsupported_payment_provider_features,
            get_enabled_payment_provider_features,
            get_disabled_payment_provider_features,
            get_test_supported_payment_provider_features,
            get_live_supported_payment_provider_features,
            get_system_payment_provider_features,
            get_custom_payment_provider_features,
        )

        for selector in selectors:
            assert not selector(provider_id="invalid").exists()


class TestSearchPaymentProviderFeatures:
    def test_search_by_code(self, feature_set):
        results = search_payment_provider_features("card-pay")

        assert list(results.values_list("code", flat=True)) == [
            "card-payment"
        ]

    def test_search_by_name(self, feature_set):
        results = search_payment_provider_features("refund processing")

        assert list(results.values_list("code", flat=True)) == [
            "refund-processing"
        ]

    def test_search_by_description(self, feature_set):
        results = search_payment_provider_features("tokenization for test")

        assert list(results.values_list("code", flat=True)) == [
            "test-tokenization"
        ]

    def test_search_by_provider_name(self, feature_set, provider):
        results = search_payment_provider_features(provider.name)

        assert results.filter(provider=provider).exists()

    def test_search_by_provider_code(self, feature_set, provider):
        results = search_payment_provider_features(provider.code)

        assert results.filter(provider=provider).exists()

    @pytest.mark.parametrize("search_term", ["", " ", None, 1])
    def test_invalid_search_term_returns_empty_queryset(
        self,
        feature_set,
        search_term,
    ):
        assert not search_payment_provider_features(search_term).exists()

    def test_search_filters_by_provider(self, feature_set, provider):
        results = search_payment_provider_features(
            "payment",
            provider_id=provider.pk,
        )

        assert all(item.provider_id == provider.pk for item in results)

    def test_search_invalid_provider_returns_empty(self, feature_set):
        assert not search_payment_provider_features(
            "payment",
            provider_id="invalid",
        ).exists()

    def test_search_filters_by_feature_type_and_flags(self, feature_set):
        results = search_payment_provider_features(
            "payment",
            feature_type=PaymentProviderFeature.FeatureType.PAYMENT_METHOD,
            is_supported=True,
            is_enabled=True,
            is_test_supported=True,
            is_live_supported=True,
            is_system=False,
        )

        assert list(results.values_list("code", flat=True)) == [
            "card-payment"
        ]

    def test_search_applies_ordering(self, feature_set):
        results = search_payment_provider_features(
            "processing",
            order_by="-display_order",
        )

        assert list(results.values_list("display_order", flat=True)) == [
            3,
            2,
        ]

    def test_search_applies_limit(self, feature_set):
        assert search_payment_provider_features(
            "processing",
            limit=1,
        ).count() == 1

    def test_search_zero_limit_returns_empty(self, feature_set):
        assert search_payment_provider_features(
            "processing",
            limit=0,
        ).count() == 0

    @pytest.mark.parametrize("limit", [-1, True, 1.5, "2"])
    def test_search_invalid_limit_raises(self, feature_set, limit):
        with pytest.raises(ValueError):
            search_payment_provider_features("payment", limit=limit)


class TestPaymentProviderFeatureExists:
    def test_exists_by_feature_id(self, feature):
        assert payment_provider_feature_exists(feature_id=feature.pk)

    def test_exists_by_feature_id_string(self, feature):
        assert payment_provider_feature_exists(feature_id=str(feature.pk))

    def test_exists_by_provider_id(self, feature):
        assert payment_provider_feature_exists(provider_id=feature.provider_id)

    def test_exists_by_code(self, feature):
        assert payment_provider_feature_exists(code=feature.code.upper())

    def test_exists_by_name(self, feature):
        assert payment_provider_feature_exists(name=feature.name.upper())

    def test_exists_with_combined_identifiers(self, feature):
        assert payment_provider_feature_exists(
            feature_id=feature.pk,
            provider_id=feature.provider_id,
            code=feature.code,
            name=feature.name,
        )

    def test_combined_identifiers_must_match_same_feature(
        self,
        feature_set,
        provider,
    ):
        assert not payment_provider_feature_exists(
            provider_id=provider.pk,
            code="live-disputes",
        )

    def test_excludes_feature_id(self, feature):
        assert not payment_provider_feature_exists(
            feature_id=feature.pk,
            exclude_id=feature.pk,
        )

    def test_invalid_feature_id_returns_false(self):
        assert not payment_provider_feature_exists(feature_id="invalid")

    def test_invalid_provider_id_returns_false(self):
        assert not payment_provider_feature_exists(provider_id="invalid")

    def test_invalid_code_returns_false(self):
        assert not payment_provider_feature_exists(code=" ")

    def test_invalid_name_returns_false(self):
        assert not payment_provider_feature_exists(name=" ")

    def test_no_identifiers_returns_false(self):
        assert not payment_provider_feature_exists()

    def test_nonexistent_feature_returns_false(self):
        assert not payment_provider_feature_exists(feature_id=uuid4())


class TestCountPaymentProviderFeatures:
    def test_counts_all_features(self, feature_set):
        assert count_payment_provider_features() == 5

    def test_counts_by_provider(self, feature_set, provider):
        assert count_payment_provider_features(provider_id=provider.pk) == 4

    def test_invalid_provider_id_returns_zero(self, feature_set):
        assert count_payment_provider_features(provider_id="invalid") == 0

    def test_counts_by_feature_type(self, feature_set):
        assert count_payment_provider_features(
            feature_type=PaymentProviderFeature.FeatureType.PAYMENT_METHOD
        ) == 1

    def test_counts_by_boolean_filters(self, feature_set):
        assert count_payment_provider_features(
            is_supported=True,
            is_enabled=True,
            is_test_supported=True,
            is_live_supported=True,
            is_system=False,
        ) == 1

    def test_counts_empty_result(self, feature_set):
        assert count_payment_provider_features(
            feature_type="INVALID"
        ) == 0


class TestFeatureTypeChoices:
    def test_returns_feature_type_choices(self):
        assert get_payment_provider_feature_types() == (
            PaymentProviderFeature.FeatureType.choices
        )

    def test_returns_feature_type_values(self):
        expected = [
            value
            for value, _label in PaymentProviderFeature.FeatureType.choices
        ]

        assert get_payment_provider_feature_type_values() == expected


class TestPaymentProviderFeatureIDs:
    def test_returns_all_feature_ids(self, feature_set):
        ids = list(get_payment_provider_feature_ids())

        assert len(ids) == 5
        assert all(isinstance(value, type(uuid4())) for value in ids)

    def test_filters_ids_by_provider(self, feature_set, provider):
        ids = list(
            get_payment_provider_feature_ids(provider_id=provider.pk)
        )

        assert len(ids) == 4
        assert all(
            item.provider_id == provider.pk
            for item in PaymentProviderFeature.objects.filter(pk__in=ids)
        )

    def test_filters_ids_by_type_and_flags(self, feature_set):
        ids = list(
            get_payment_provider_feature_ids(
                feature_type=PaymentProviderFeature.FeatureType.PAYMENT_METHOD,
                is_supported=True,
                is_enabled=True,
            )
        )

        assert len(ids) == 1
        assert PaymentProviderFeature.objects.get(pk=ids[0]).code == "card-payment"

    def test_invalid_provider_returns_empty_ids(self, feature_set):
        assert list(
            get_payment_provider_feature_ids(provider_id="invalid")
        ) == []


class TestPaymentProviderFeatureValues:
    def test_returns_default_fields(self, feature):
        result = get_payment_provider_feature_values().get(pk=feature.pk)

        assert result["id"] == feature.pk
        assert result["provider_id"] == feature.provider_id
        assert result["code"] == feature.code
        assert result["name"] == feature.name
        assert result["feature_type"] == feature.feature_type
        assert result["is_supported"] is True
        assert result["is_enabled"] is False

    def test_returns_requested_fields(self, feature):
        result = get_payment_provider_feature_values(
            fields=("id", "code", "name"),
        ).get(pk=feature.pk)

        assert set(result) == {"id", "code", "name"}

    def test_accepts_single_field_string(self, feature):
        result = get_payment_provider_feature_values(
            fields="code",
        ).get(pk=feature.pk)

        assert result == {"code": feature.code}

    def test_filters_values_by_provider(self, feature_set, provider):
        results = get_payment_provider_feature_values(
            fields=("code", "provider_id"),
            provider_id=provider.pk,
        )

        assert results.count() == 4
        assert all(item["provider_id"] == provider.pk for item in results)

    def test_filters_values_by_type_and_flags(self, feature_set):
        results = get_payment_provider_feature_values(
            fields=("code", "feature_type", "is_enabled"),
            feature_type=PaymentProviderFeature.FeatureType.PAYMENT_METHOD,
            is_supported=True,
            is_enabled=True,
        )

        assert list(results) == [
            {
                "code": "card-payment",
                "feature_type": PaymentProviderFeature.FeatureType.PAYMENT_METHOD,
                "is_enabled": True,
            }
        ]

    def test_invalid_provider_returns_empty_values(self):
        results = get_payment_provider_feature_values(
            fields=("id", "code"),
            provider_id="invalid",
        )

        assert list(results) == []

    @pytest.mark.parametrize(
        "fields",
        [
            (),
            [],
            1,
            None,
        ],
    )
    def test_invalid_fields_argument(self, fields):
        if fields is None:
            return

        if fields == ():
            with pytest.raises(ValueError):
                get_payment_provider_feature_values(fields=fields)
        elif fields == []:
            with pytest.raises(ValueError):
                get_payment_provider_feature_values(fields=fields)
        else:
            with pytest.raises(ValueError):
                get_payment_provider_feature_values(fields=fields)

    def test_rejects_unknown_field(self):
        with pytest.raises(ValueError):
            get_payment_provider_feature_values(fields=("id", "unknown_field"))

    def test_rejects_related_field(self):
        with pytest.raises(ValueError):
            get_payment_provider_feature_values(fields=("provider__name",))


class TestQueryOptimization:
    def test_default_queryset_avoids_provider_n_plus_one(self, feature_set):
        queryset = get_payment_provider_feature_queryset()

        with CaptureQueriesContext(connection) as queries:
            features = list(queryset)
            provider_names = [item.provider.name for item in features]

        assert len(provider_names) == 5
        assert len(queries) == 1

    def test_filtered_queryset_avoids_provider_n_plus_one(self, feature_set):
        with CaptureQueriesContext(connection) as queries:
            features = list(get_payment_provider_features())
            provider_names = [item.provider.name for item in features]

        assert len(provider_names) == 5
        assert len(queries) == 1

    def test_search_queryset_avoids_provider_n_plus_one(self, feature_set):
        with CaptureQueriesContext(connection) as queries:
            features = list(search_payment_provider_features("payment"))
            provider_names = [item.provider.name for item in features]

        assert provider_names
        assert len(queries) == 1

    def test_non_optimized_queryset_performs_related_lookup(self, feature_set):
        with CaptureQueriesContext(connection) as queries:
            features = list(
                get_payment_provider_feature_queryset(optimize=False)
            )
            provider_names = [item.provider.name for item in features]

        assert len(provider_names) == 5
        assert len(queries) == 6