import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from core.finance.payment_providers.selectors.provider_api.payment_provider_api_endpoint_selector import (
    get_active_payment_provider_api_endpoints,
    get_payment_provider_api_endpoint_by_code,
    get_payment_provider_api_endpoint_by_id,
    get_payment_provider_api_endpoint_count,
    get_payment_provider_api_endpoint_for_environment,
    get_payment_provider_api_endpoint_queryset,
    get_payment_provider_api_endpoints,
)
from core.finance.payment_providers.tests.factories.payment_provider_api_endpoint_factory import (
    PaymentProviderAPIEndpointFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


pytestmark = pytest.mark.django_db


class TestGetPaymentProviderAPIEndpointQueryset:
    def test_returns_payment_provider_api_endpoint_queryset(self):
        queryset = get_payment_provider_api_endpoint_queryset()

        assert queryset.model is PaymentProviderAPIEndpointFactory._meta.model

    def test_eagerly_loads_payment_provider_relationship(self):
        endpoint = PaymentProviderAPIEndpointFactory()

        with CaptureQueriesContext(connection) as queries:
            result = get_payment_provider_api_endpoint_queryset().get(
                pk=endpoint.pk,
            )
            provider_name = result.payment_provider.name

        assert provider_name == endpoint.payment_provider.name
        assert len(queries) == 1


class TestGetPaymentProviderAPIEndpoints:
    def test_returns_all_endpoints(self):
        endpoint_one = PaymentProviderAPIEndpointFactory()
        endpoint_two = PaymentProviderAPIEndpointFactory()

        results = get_payment_provider_api_endpoints()

        assert set(results) >= {endpoint_one, endpoint_two}

    def test_filters_by_payment_provider_id(self):
        provider = PaymentProviderFactory()
        matching_endpoint = PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
        )
        PaymentProviderAPIEndpointFactory()

        results = get_payment_provider_api_endpoints(
            payment_provider_id=provider.pk,
        )

        assert list(results) == [matching_endpoint]

    def test_filters_by_environment_case_insensitively(self):
        test_endpoint = PaymentProviderAPIEndpointFactory(
            environment="TEST",
        )
        PaymentProviderAPIEndpointFactory(environment="LIVE")

        results = get_payment_provider_api_endpoints(
            environment="test",
        )

        assert list(results) == [test_endpoint]

    def test_filters_by_http_method_case_insensitively(self):
        post_endpoint = PaymentProviderAPIEndpointFactory(
            http_method="POST",
        )
        PaymentProviderAPIEndpointFactory(http_method="GET")

        results = get_payment_provider_api_endpoints(
            http_method="post",
        )

        assert list(results) == [post_endpoint]

    @pytest.mark.parametrize(
        ("is_active", "expected_count"),
        [
            (True, 1),
            (False, 1),
        ],
    )
    def test_filters_by_active_status(self, is_active, expected_count):
        matching_endpoint = PaymentProviderAPIEndpointFactory(
            is_active=is_active,
        )
        PaymentProviderAPIEndpointFactory(
            is_active=not is_active,
        )

        results = get_payment_provider_api_endpoints(
            is_active=is_active,
        )

        assert list(results) == [matching_endpoint]
        assert results.count() == expected_count

    def test_filters_by_api_version_case_insensitively(self):
        matching_endpoint = PaymentProviderAPIEndpointFactory(
            api_version="v2",
        )
        PaymentProviderAPIEndpointFactory(api_version="v1")

        results = get_payment_provider_api_endpoints(
            api_version="V2",
        )

        assert list(results) == [matching_endpoint]

    @pytest.mark.parametrize(
        "search_field",
        [
            "code",
            "name",
            "description",
            "endpoint_url",
            "api_version",
        ],
    )
    def test_searches_endpoint_fields(self, search_field):
        values = {
            "code": "unique-endpoint-code",
            "name": "Unique Endpoint Name",
            "description": "Unique endpoint description",
            "endpoint_url": "https://api.example.com/unique-endpoint",
            "api_version": "unique-version",
        }
        endpoint = PaymentProviderAPIEndpointFactory(
            **{search_field: values[search_field]},
        )

        results = get_payment_provider_api_endpoints(
            search=values[search_field].upper(),
        )

        assert endpoint in results

    def test_searches_payment_provider_name(self):
        provider = PaymentProviderFactory(
            name="Unique Provider Search Name",
        )
        endpoint = PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
        )

        results = get_payment_provider_api_endpoints(
            search="unique provider search",
        )

        assert endpoint in results

    def test_searches_payment_provider_code(self):
        provider = PaymentProviderFactory(
            code="unique-provider-search-code",
        )
        endpoint = PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
        )

        results = get_payment_provider_api_endpoints(
            search="unique-provider-search-code",
        )

        assert endpoint in results

    def test_search_strips_whitespace(self):
        endpoint = PaymentProviderAPIEndpointFactory(
            name="Distinctive Endpoint Name",
        )

        results = get_payment_provider_api_endpoints(
            search="  Distinctive Endpoint Name  ",
        )

        assert endpoint in results

    def test_blank_search_does_not_filter_results(self):
        endpoint_one = PaymentProviderAPIEndpointFactory()
        endpoint_two = PaymentProviderAPIEndpointFactory()

        results = get_payment_provider_api_endpoints(search="   ")

        assert set(results) >= {endpoint_one, endpoint_two}

    def test_combines_multiple_filters(self):
        provider = PaymentProviderFactory()
        matching_endpoint = PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="LIVE",
            http_method="GET",
            api_version="v3",
            is_active=True,
        )
        PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="TEST",
            http_method="GET",
            api_version="v3",
            is_active=True,
        )
        PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="LIVE",
            http_method="POST",
            api_version="v3",
            is_active=True,
        )
        PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="LIVE",
            http_method="GET",
            api_version="v2",
            is_active=True,
        )
        PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="LIVE",
            http_method="GET",
            api_version="v3",
            is_active=False,
        )

        results = get_payment_provider_api_endpoints(
            payment_provider_id=provider.pk,
            environment="live",
            http_method="get",
            api_version="V3",
            is_active=True,
        )

        assert list(results) == [matching_endpoint]

    def test_applies_custom_ordering(self):
        provider = PaymentProviderFactory()
        endpoint_b = PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            name="Endpoint B",
        )
        endpoint_a = PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            name="Endpoint A",
        )

        results = get_payment_provider_api_endpoints(
            payment_provider_id=provider.pk,
            ordering=("name",),
        )

        assert list(results) == [endpoint_a, endpoint_b]

    def test_returns_queryset(self):
        results = get_payment_provider_api_endpoints()

        assert hasattr(results, "filter")
        assert hasattr(results, "select_related")

    def test_uses_select_related_for_provider(self):
        endpoint = PaymentProviderAPIEndpointFactory()

        with CaptureQueriesContext(connection) as queries:
            results = list(get_payment_provider_api_endpoints())
            provider_names = [
                result.payment_provider.name
                for result in results
            ]

        assert endpoint in results
        assert provider_names
        assert len(queries) == 1


class TestGetPaymentProviderAPIEndpointById:
    def test_returns_endpoint_for_existing_id(self):
        endpoint = PaymentProviderAPIEndpointFactory()

        result = get_payment_provider_api_endpoint_by_id(endpoint.pk)

        assert result == endpoint

    def test_returns_none_for_unknown_id(self):
        endpoint = PaymentProviderAPIEndpointFactory()

        result = get_payment_provider_api_endpoint_by_id(
            "00000000-0000-0000-0000-000000000000",
        )

        assert result is None
        assert endpoint is not None

    def test_eagerly_loads_payment_provider(self):
        endpoint = PaymentProviderAPIEndpointFactory()

        with CaptureQueriesContext(connection) as queries:
            result = get_payment_provider_api_endpoint_by_id(endpoint.pk)
            provider_name = result.payment_provider.name

        assert provider_name == endpoint.payment_provider.name
        assert len(queries) == 1


class TestGetPaymentProviderAPIEndpointByCode:
    def test_returns_endpoint_matching_provider_environment_and_code(self):
        provider = PaymentProviderFactory()
        endpoint = PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="LIVE",
            code="payment-initiation",
        )

        result = get_payment_provider_api_endpoint_by_code(
            payment_provider_id=provider.pk,
            environment="LIVE",
            code="payment-initiation",
        )

        assert result == endpoint

    def test_normalizes_environment_and_code_filters(self):
        provider = PaymentProviderFactory()
        endpoint = PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="LIVE",
            code="payment-initiation",
        )

        result = get_payment_provider_api_endpoint_by_code(
            payment_provider_id=provider.pk,
            environment=" live ",
            code=" PAYMENT-INITIATION ",
        )

        assert result == endpoint

    def test_does_not_return_endpoint_from_another_provider(self):
        provider_one = PaymentProviderFactory()
        provider_two = PaymentProviderFactory()
        endpoint = PaymentProviderAPIEndpointFactory(
            payment_provider=provider_one,
            environment="TEST",
            code="shared-endpoint",
        )
        PaymentProviderAPIEndpointFactory(
            payment_provider=provider_two,
            environment="TEST",
            code="shared-endpoint",
        )

        result = get_payment_provider_api_endpoint_by_code(
            payment_provider_id=provider_two.pk,
            environment="TEST",
            code="shared-endpoint",
        )

        assert result.payment_provider_id == provider_two.pk
        assert result != endpoint

    def test_does_not_return_endpoint_from_another_environment(self):
        provider = PaymentProviderFactory()
        endpoint = PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="TEST",
            code="shared-endpoint",
        )
        PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="LIVE",
            code="shared-endpoint",
        )

        result = get_payment_provider_api_endpoint_by_code(
            payment_provider_id=provider.pk,
            environment="LIVE",
            code="shared-endpoint",
        )

        assert result.environment == "LIVE"
        assert result != endpoint

    def test_returns_none_when_endpoint_does_not_exist(self):
        provider = PaymentProviderFactory()

        result = get_payment_provider_api_endpoint_by_code(
            payment_provider_id=provider.pk,
            environment="TEST",
            code="missing-endpoint",
        )

        assert result is None

    def test_can_return_inactive_endpoint(self):
        provider = PaymentProviderFactory()
        endpoint = PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="TEST",
            code="inactive-endpoint",
            is_active=False,
        )

        result = get_payment_provider_api_endpoint_by_code(
            payment_provider_id=provider.pk,
            environment="TEST",
            code="inactive-endpoint",
        )

        assert result == endpoint


class TestGetActivePaymentProviderAPIEndpoints:
    def test_returns_only_active_endpoints(self):
        active_endpoint = PaymentProviderAPIEndpointFactory(
            is_active=True,
        )
        PaymentProviderAPIEndpointFactory(
            is_active=False,
        )

        results = get_active_payment_provider_api_endpoints()

        assert list(results) == [active_endpoint]

    def test_can_filter_by_provider(self):
        provider = PaymentProviderFactory()
        matching_endpoint = PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            is_active=True,
        )
        PaymentProviderAPIEndpointFactory(is_active=True)

        results = get_active_payment_provider_api_endpoints(
            payment_provider_id=provider.pk,
        )

        assert list(results) == [matching_endpoint]

    def test_can_filter_by_environment(self):
        live_endpoint = PaymentProviderAPIEndpointFactory(
            environment="LIVE",
            is_active=True,
        )
        PaymentProviderAPIEndpointFactory(
            environment="TEST",
            is_active=True,
        )
        PaymentProviderAPIEndpointFactory(
            environment="LIVE",
            is_active=False,
        )

        results = get_active_payment_provider_api_endpoints(
            environment="live",
        )

        assert list(results) == [live_endpoint]

    def test_can_filter_by_http_method(self):
        get_endpoint = PaymentProviderAPIEndpointFactory(
            http_method="GET",
            is_active=True,
        )
        PaymentProviderAPIEndpointFactory(
            http_method="POST",
            is_active=True,
        )
        PaymentProviderAPIEndpointFactory(
            http_method="GET",
            is_active=False,
        )

        results = get_active_payment_provider_api_endpoints(
            http_method="get",
        )

        assert list(results) == [get_endpoint]

    def test_combines_provider_environment_and_method_filters(self):
        provider = PaymentProviderFactory()
        matching_endpoint = PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="LIVE",
            http_method="POST",
            is_active=True,
        )
        PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="TEST",
            http_method="POST",
            is_active=True,
        )
        PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="LIVE",
            http_method="GET",
            is_active=True,
        )
        PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="LIVE",
            http_method="POST",
            is_active=False,
        )

        results = get_active_payment_provider_api_endpoints(
            payment_provider_id=provider.pk,
            environment="LIVE",
            http_method="POST",
        )

        assert list(results) == [matching_endpoint]


class TestGetPaymentProviderAPIEndpointForEnvironment:
    def test_returns_active_endpoint_for_provider_environment_and_code(self):
        provider = PaymentProviderFactory()
        endpoint = PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="LIVE",
            code="payment-status",
            is_active=True,
        )

        result = get_payment_provider_api_endpoint_for_environment(
            payment_provider_id=provider.pk,
            environment="LIVE",
            code="payment-status",
        )

        assert result == endpoint

    def test_normalizes_environment_and_code(self):
        provider = PaymentProviderFactory()
        endpoint = PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="TEST",
            code="payment-status",
            is_active=True,
        )

        result = get_payment_provider_api_endpoint_for_environment(
            payment_provider_id=provider.pk,
            environment=" test ",
            code=" PAYMENT-STATUS ",
        )

        assert result == endpoint

    def test_excludes_inactive_endpoint(self):
        provider = PaymentProviderFactory()
        PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="TEST",
            code="inactive-payment",
            is_active=False,
        )

        result = get_payment_provider_api_endpoint_for_environment(
            payment_provider_id=provider.pk,
            environment="TEST",
            code="inactive-payment",
        )

        assert result is None

    def test_returns_none_for_unknown_endpoint(self):
        provider = PaymentProviderFactory()

        result = get_payment_provider_api_endpoint_for_environment(
            payment_provider_id=provider.pk,
            environment="TEST",
            code="unknown-payment",
        )

        assert result is None

    def test_does_not_return_endpoint_from_another_provider(self):
        provider_one = PaymentProviderFactory()
        provider_two = PaymentProviderFactory()
        PaymentProviderAPIEndpointFactory(
            payment_provider=provider_one,
            environment="TEST",
            code="payment-status",
            is_active=True,
        )

        result = get_payment_provider_api_endpoint_for_environment(
            payment_provider_id=provider_two.pk,
            environment="TEST",
            code="payment-status",
        )

        assert result is None


class TestGetPaymentProviderAPIEndpointCount:
    def test_returns_total_endpoint_count(self):
        PaymentProviderAPIEndpointFactory()
        PaymentProviderAPIEndpointFactory()
        PaymentProviderAPIEndpointFactory()

        assert get_payment_provider_api_endpoint_count() == 3

    def test_returns_zero_when_no_endpoints_exist(self):
        assert get_payment_provider_api_endpoint_count() == 0

    def test_filters_count_by_provider(self):
        provider = PaymentProviderFactory()
        PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
        )
        PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
        )
        PaymentProviderAPIEndpointFactory()

        result = get_payment_provider_api_endpoint_count(
            payment_provider_id=provider.pk,
        )

        assert result == 2

    def test_filters_count_by_environment(self):
        PaymentProviderAPIEndpointFactory(environment="TEST")
        PaymentProviderAPIEndpointFactory(environment="TEST")
        PaymentProviderAPIEndpointFactory(environment="LIVE")

        result = get_payment_provider_api_endpoint_count(
            environment="test",
        )

        assert result == 2

    @pytest.mark.parametrize(
        ("is_active", "expected_count"),
        [
            (True, 2),
            (False, 1),
        ],
    )
    def test_filters_count_by_active_status(
        self,
        is_active,
        expected_count,
    ):
        PaymentProviderAPIEndpointFactory(is_active=True)
        PaymentProviderAPIEndpointFactory(is_active=True)
        PaymentProviderAPIEndpointFactory(is_active=False)

        result = get_payment_provider_api_endpoint_count(
            is_active=is_active,
        )

        assert result == expected_count

    def test_combines_count_filters(self):
        provider = PaymentProviderFactory()
        PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="LIVE",
            is_active=True,
        )
        PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="LIVE",
            is_active=False,
        )
        PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="TEST",
            is_active=True,
        )
        PaymentProviderAPIEndpointFactory(
            environment="LIVE",
            is_active=True,
        )

        result = get_payment_provider_api_endpoint_count(
            payment_provider_id=provider.pk,
            environment="live",
            is_active=True,
        )

        assert result == 1

    def test_returns_integer(self):
        PaymentProviderAPIEndpointFactory()

        result = get_payment_provider_api_endpoint_count()

        assert isinstance(result, int)