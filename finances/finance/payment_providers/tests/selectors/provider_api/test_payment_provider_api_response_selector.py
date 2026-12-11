from datetime import timedelta

import pytest
from django.core.exceptions import ObjectDoesNotExist
from django.db.models.query import QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_api.payment_provider_api_response import (
    PaymentProviderAPIResponse,
)
from core.finance.payment_providers.selectors.provider_api.payment_provider_api_response_selector import (
    ALLOWED_ORDERING_FIELDS,
    DEFAULT_ORDERING,
    _normalize_ordering,
    get_client_error_payment_provider_api_responses,
    get_empty_payment_provider_api_responses,
    get_invalid_payment_provider_api_responses,
    get_latest_payment_provider_api_response,
    get_oldest_payment_provider_api_response,
    get_payment_provider_api_response_by_api_request_id,
    get_payment_provider_api_response_by_id,
    get_payment_provider_api_response_count,
    get_payment_provider_api_response_count_by_status,
    get_payment_provider_api_response_for_request_or_raise,
    get_payment_provider_api_response_or_raise,
    get_payment_provider_api_response_queryset,
    get_payment_provider_api_responses,
    get_payment_provider_api_responses_by_content_type,
    get_payment_provider_api_responses_by_http_status,
    get_payment_provider_api_responses_by_http_status_range,
    get_payment_provider_api_responses_by_status,
    get_payment_provider_api_responses_for_endpoint,
    get_payment_provider_api_responses_for_environment,
    get_payment_provider_api_responses_for_provider,
    get_payment_provider_api_responses_for_request,
    get_payment_provider_api_responses_for_request_references,
    get_payment_provider_api_responses_with_content_type,
    get_payment_provider_api_responses_with_http_status,
    get_payment_provider_api_responses_with_payload,
    get_payment_provider_api_responses_without_content_type,
    get_payment_provider_api_responses_without_http_status,
    get_payment_provider_api_responses_without_payload,
    get_received_payment_provider_api_responses,
    get_recent_payment_provider_api_responses,
    get_server_error_payment_provider_api_responses,
    get_successful_http_payment_provider_api_responses,
    get_successful_payment_provider_api_response_count,
    get_successful_payment_provider_api_responses,
    get_unclassified_payment_provider_api_responses,
    get_unsuccessful_payment_provider_api_response_count,
    get_unsuccessful_payment_provider_api_responses,
)
from core.finance.payment_providers.tests.factories.payment_provider_api_request_factory import (
    PaymentProviderAPIRequestFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_api_response_factory import (
    PaymentProviderAPIResponseFactory,
)


pytestmark = pytest.mark.django_db


def create_response(**kwargs):
    """Create a response with valid factory defaults."""
    return PaymentProviderAPIResponseFactory.create(**kwargs)


def create_response_for_provider(provider, **kwargs):
    """Create a response associated with a specific provider."""
    request = PaymentProviderAPIRequestFactory.create(
        payment_provider=provider,
        **kwargs.pop("request_kwargs", {}),
    )
    return create_response(api_request=request, **kwargs)


class TestPaymentProviderAPIResponseSelectorBase:
    def test_base_queryset_returns_queryset(self):
        queryset = get_payment_provider_api_response_queryset()

        assert isinstance(queryset, QuerySet)
        assert queryset.model is PaymentProviderAPIResponse

    def test_base_queryset_selects_related_request_and_provider(self):
        queryset = get_payment_provider_api_response_queryset()

        assert {
            "api_request",
            "api_request__payment_provider",
            "api_request__api_endpoint",
        }.issubset(queryset.query.select_related)

    def test_base_queryset_uses_model_default_ordering(self):
        response = create_response()

        queryset = get_payment_provider_api_response_queryset()

        assert queryset.ordered
        assert queryset.first() == response

    def test_ordering_constants_include_supported_fields(self):
        assert DEFAULT_ORDERING == ("-received_at",)
        assert "received_at" in ALLOWED_ORDERING_FIELDS
        assert "-received_at" in ALLOWED_ORDERING_FIELDS
        assert "status" in ALLOWED_ORDERING_FIELDS
        assert "-status" in ALLOWED_ORDERING_FIELDS

    @pytest.mark.parametrize(
        ("ordering", "expected"),
        [
            (None, DEFAULT_ORDERING),
            ("received_at", ("received_at",)),
            ("-status", ("-status",)),
            (("status", "-received_at"), ("status", "-received_at")),
            (["created_at", "-updated_at"], ("created_at", "-updated_at")),
            ("invalid_field", DEFAULT_ORDERING),
            (("status", "invalid_field"), ("status",)),
            ((), DEFAULT_ORDERING),
            ([], DEFAULT_ORDERING),
        ],
    )
    def test_normalize_ordering(self, ordering, expected):
        assert _normalize_ordering(ordering) == expected

    def test_normalize_ordering_ignores_non_string_values(self):
        assert _normalize_ordering(("status", None, 123)) == ("status",)


class TestGetPaymentProviderAPIResponses:
    def test_returns_all_responses(self):
        responses = [create_response() for _ in range(3)]

        result = get_payment_provider_api_responses()

        assert result.count() == 3
        assert set(result) == set(responses)

    def test_filters_by_api_request_id(self):
        response = create_response()
        create_response()

        result = get_payment_provider_api_responses(
            api_request_id=response.api_request_id
        )

        assert list(result) == [response]

    def test_filters_by_payment_provider_id(self):
        response = create_response()
        create_response()

        result = get_payment_provider_api_responses(
            payment_provider_id=response.api_request.payment_provider_id
        )

        assert response in result

    def test_filters_by_api_endpoint_id(self):
        response = create_response(with_endpoint=True)
        create_response()

        result = get_payment_provider_api_responses(
            api_endpoint_id=response.api_request.api_endpoint_id
        )

        assert list(result) == [response]

    def test_filters_by_single_status(self):
        received = create_response(
            status=PaymentProviderAPIResponse.Status.RECEIVED
        )
        create_response(
            status=PaymentProviderAPIResponse.Status.EMPTY,
            response_body="",
            response_payload=None,
        )

        result = get_payment_provider_api_responses(
            status=PaymentProviderAPIResponse.Status.RECEIVED
        )

        assert list(result) == [received]

    def test_filters_by_multiple_statuses(self):
        received = create_response(
            status=PaymentProviderAPIResponse.Status.RECEIVED
        )
        empty = create_response(
            status=PaymentProviderAPIResponse.Status.EMPTY,
            response_body="",
            response_payload=None,
        )
        create_response(
            status=PaymentProviderAPIResponse.Status.INVALID,
            response_payload=None,
        )

        result = get_payment_provider_api_responses(
            status=[
                PaymentProviderAPIResponse.Status.RECEIVED,
                PaymentProviderAPIResponse.Status.EMPTY,
            ]
        )

        assert set(result) == {received, empty}

    def test_filters_by_http_status_code(self):
        response = create_response(http_status_code=201)
        create_response(http_status_code=404)

        result = get_payment_provider_api_responses(http_status_code=201)

        assert list(result) == [response]

    def test_filters_by_http_status_codes(self):
        success = create_response(http_status_code=200)
        created = create_response(http_status_code=201)
        create_response(
            http_status_code=404,
            is_successful=False,
        )

        result = get_payment_provider_api_responses(
            http_status_codes=[200, 201]
        )

        assert set(result) == {success, created}

    def test_filters_by_success_classification(self):
        successful = create_response(
            http_status_code=200,
            is_successful=True,
        )
        create_response(
            http_status_code=400,
            is_successful=False,
        )

        result = get_payment_provider_api_responses(is_successful=True)

        assert list(result) == [successful]

    def test_filters_by_exact_content_type(self):
        response = create_response(content_type="application/xml")
        create_response(content_type="application/json")

        result = get_payment_provider_api_responses(
            content_type="application/xml"
        )

        assert list(result) == [response]

    def test_filters_by_content_type_substring(self):
        response = create_response(
            content_type="application/problem+json"
        )
        create_response(content_type="text/plain")

        result = get_payment_provider_api_responses(
            content_type_contains="json"
        )

        assert list(result) == [response]

    def test_filters_by_minimum_duration(self):
        response = create_response(duration_ms=500)
        create_response(duration_ms=100)

        result = get_payment_provider_api_responses(min_duration_ms=300)

        assert list(result) == [response]

    def test_filters_by_maximum_duration(self):
        response = create_response(duration_ms=100)
        create_response(duration_ms=500)

        result = get_payment_provider_api_responses(max_duration_ms=300)

        assert list(result) == [response]

    def test_filters_by_duration_range(self):
        matching = create_response(duration_ms=300)
        create_response(duration_ms=100)
        create_response(duration_ms=700)

        result = get_payment_provider_api_responses(
            min_duration_ms=200,
            max_duration_ms=400,
        )

        assert list(result) == [matching]

    def test_filters_by_minimum_content_length(self):
        response = create_response(content_length=500)
        create_response(content_length=100)

        result = get_payment_provider_api_responses(
            min_content_length=300
        )

        assert list(result) == [response]

    def test_filters_by_maximum_content_length(self):
        response = create_response(content_length=100)
        create_response(content_length=500)

        result = get_payment_provider_api_responses(
            max_content_length=300
        )

        assert list(result) == [response]

    def test_filters_by_content_length_range(self):
        matching = create_response(content_length=300)
        create_response(content_length=100)
        create_response(content_length=700)

        result = get_payment_provider_api_responses(
            min_content_length=200,
            max_content_length=400,
        )

        assert list(result) == [matching]

    def test_filters_by_received_date_lower_boundary(self):
        now = timezone.now()
        matching = create_response(received_at=now)
        create_response(received_at=now - timedelta(days=2))

        result = get_payment_provider_api_responses(
            received_from=now - timedelta(days=1)
        )

        assert list(result) == [matching]

    def test_filters_by_received_date_upper_boundary(self):
        now = timezone.now()
        matching = create_response(received_at=now)
        create_response(received_at=now + timedelta(days=2))

        result = get_payment_provider_api_responses(
            received_to=now + timedelta(days=1)
        )

        assert list(result) == [matching]

    def test_filters_by_received_date_range(self):
        now = timezone.now()
        matching = create_response(received_at=now)
        create_response(received_at=now - timedelta(days=2))
        create_response(received_at=now + timedelta(days=2))

        result = get_payment_provider_api_responses(
            received_from=now - timedelta(days=1),
            received_to=now + timedelta(days=1),
        )

        assert list(result) == [matching]

    def test_filters_by_created_date_range(self):
        response = create_response()
        now = timezone.now()

        result = get_payment_provider_api_responses(
            created_from=response.created_at - timedelta(seconds=1),
            created_to=now + timedelta(seconds=1),
        )

        assert list(result) == [response]

    def test_filters_by_updated_date_range(self):
        response = create_response()
        now = timezone.now()

        result = get_payment_provider_api_responses(
            updated_from=response.updated_at - timedelta(seconds=1),
            updated_to=now + timedelta(seconds=1),
        )

        assert list(result) == [response]

    def test_filters_by_request_reference(self):
        response = create_response()
        create_response()

        result = get_payment_provider_api_responses(
            request_reference=response.api_request.reference
        )

        assert list(result) == [response]

    def test_filters_by_external_reference(self):
        response = create_response(with_external_reference=True)
        create_response()

        result = get_payment_provider_api_responses(
            external_reference=response.api_request.external_reference
        )

        assert list(result) == [response]

    def test_filters_by_correlation_id(self):
        response = create_response()
        create_response()

        result = get_payment_provider_api_responses(
            correlation_id=response.api_request.correlation_id
        )

        assert list(result) == [response]

    def test_filters_by_environment(self):
        live_response = create_response(live=True)
        create_response()

        result = get_payment_provider_api_responses(environment="LIVE")

        assert list(result) == [live_response]

    def test_normalizes_environment_filter(self):
        live_response = create_response(live=True)

        result = get_payment_provider_api_responses(environment=" live ")

        assert list(result) == [live_response]

    @pytest.mark.parametrize(
        "search_field",
        [
            "response_body",
            "content_type",
        ],
    )
    def test_searches_response_fields(self, search_field):
        if search_field == "response_body":
            response = create_response(
                response_body='{"transaction_reference": "unique-value"}'
            )
        else:
            response = create_response(
                content_type="application/x-unique-value"
            )

        create_response()

        result = get_payment_provider_api_responses(
            search="unique-value"
        )

        assert list(result) == [response]

    def test_searches_related_request_reference(self):
        response = create_response()
        create_response()

        result = get_payment_provider_api_responses(
            search=response.api_request.reference
        )

        assert list(result) == [response]

    def test_searches_related_external_reference(self):
        response = create_response(with_external_reference=True)
        create_response()

        result = get_payment_provider_api_responses(
            search=response.api_request.external_reference
        )

        assert list(result) == [response]

    def test_searches_related_correlation_id(self):
        response = create_response()
        create_response()

        result = get_payment_provider_api_responses(
            search=response.api_request.correlation_id
        )

        assert list(result) == [response]

    def test_search_is_case_insensitive(self):
        response = create_response(
            response_body="UniqueResponseBodyValue"
        )

        result = get_payment_provider_api_responses(
            search="uniqueresponsebodyvalue"
        )

        assert list(result) == [response]

    def test_blank_search_does_not_filter_results(self):
        responses = [create_response() for _ in range(2)]

        result = get_payment_provider_api_responses(search="   ")

        assert set(result) == set(responses)

    def test_uses_default_ordering(self):
        older = create_response(
            received_at=timezone.now() - timedelta(hours=2)
        )
        newer = create_response(
            received_at=timezone.now() - timedelta(hours=1)
        )

        result = list(get_payment_provider_api_responses())

        assert result.index(newer) < result.index(older)

    def test_applies_allowed_custom_ordering(self):
        older = create_response(
            received_at=timezone.now() - timedelta(hours=2)
        )
        newer = create_response(
            received_at=timezone.now() - timedelta(hours=1)
        )

        result = list(
            get_payment_provider_api_responses(ordering="received_at")
        )

        assert result.index(older) < result.index(newer)

    def test_ignores_unsupported_ordering_fields(self):
        response = create_response()

        result = get_payment_provider_api_responses(
            ordering=("unsupported_field",)
        )

        assert list(result) == [response]

    def test_combines_multiple_filters(self):
        matching = create_response(
            http_status_code=200,
            is_successful=True,
            content_type="application/json",
            duration_ms=250,
            content_length=400,
        )
        create_response(
            http_status_code=200,
            is_successful=True,
            content_type="text/plain",
            duration_ms=250,
            content_length=400,
        )
        create_response(
            http_status_code=400,
            is_successful=False,
            content_type="application/json",
            duration_ms=250,
            content_length=400,
        )

        result = get_payment_provider_api_responses(
            http_status_code=200,
            is_successful=True,
            content_type_contains="json",
            min_duration_ms=200,
            max_content_length=500,
        )

        assert list(result) == [matching]


class TestPaymentProviderAPIResponseLookups:
    def test_get_by_id_returns_matching_response(self):
        response = create_response()

        result = get_payment_provider_api_response_by_id(response.pk)

        assert result == response

    def test_get_by_id_returns_none_for_missing_response(self):
        assert get_payment_provider_api_response_by_id(
            "00000000-0000-0000-0000-000000000000"
        ) is None

    def test_get_by_id_returns_none_for_none_id(self):
        assert get_payment_provider_api_response_by_id(None) is None

    def test_get_by_api_request_id_returns_matching_response(self):
        response = create_response()

        result = get_payment_provider_api_response_by_api_request_id(
            response.api_request_id
        )

        assert result == response

    def test_get_by_api_request_id_returns_none_when_missing(self):
        request = PaymentProviderAPIRequestFactory.create()

        assert get_payment_provider_api_response_by_api_request_id(
            request.pk
        ) is None

    def test_get_by_api_request_id_returns_none_for_none_id(self):
        assert (
            get_payment_provider_api_response_by_api_request_id(None)
            is None
        )

    def test_get_by_id_or_raise_returns_matching_response(self):
        response = create_response()

        result = get_payment_provider_api_response_or_raise(response.pk)

        assert result == response

    def test_get_by_id_or_raise_raises_for_missing_response(self):
        with pytest.raises(PaymentProviderAPIResponse.DoesNotExist):
            get_payment_provider_api_response_or_raise(
                "00000000-0000-0000-0000-000000000000"
            )

    def test_get_for_request_or_raise_returns_matching_response(self):
        response = create_response()

        result = get_payment_provider_api_response_for_request_or_raise(
            response.api_request_id
        )

        assert result == response

    def test_get_for_request_or_raise_raises_when_missing(self):
        request = PaymentProviderAPIRequestFactory.create()

        with pytest.raises(PaymentProviderAPIResponse.DoesNotExist):
            get_payment_provider_api_response_for_request_or_raise(
                request.pk
            )

    def test_get_responses_for_request_returns_matching_response(self):
        response = create_response()

        result = get_payment_provider_api_responses_for_request(
            response.api_request_id
        )

        assert list(result) == [response]

    def test_get_responses_for_request_returns_empty_for_none_id(self):
        assert not get_payment_provider_api_responses_for_request(None).exists()

    def test_get_responses_for_provider_returns_provider_responses(self):
        response = create_response()
        create_response()

        result = get_payment_provider_api_responses_for_provider(
            response.api_request.payment_provider_id
        )

        assert response in result

    def test_get_responses_for_provider_returns_empty_for_none_id(self):
        assert not get_payment_provider_api_responses_for_provider(
            None
        ).exists()

    def test_get_responses_for_endpoint_returns_endpoint_responses(self):
        response = create_response(with_endpoint=True)
        create_response()

        result = get_payment_provider_api_responses_for_endpoint(
            response.api_request.api_endpoint_id
        )

        assert list(result) == [response]

    def test_get_responses_for_endpoint_returns_empty_for_none_id(self):
        assert not get_payment_provider_api_responses_for_endpoint(
            None
        ).exists()


class TestPaymentProviderAPIResponseStatusSelectors:
    def test_get_by_status_returns_matching_status(self):
        response = create_response(
            status=PaymentProviderAPIResponse.Status.EMPTY,
            response_body="",
            response_payload=None,
        )
        create_response()

        result = get_payment_provider_api_responses_by_status(
            PaymentProviderAPIResponse.Status.EMPTY
        )

        assert list(result) == [response]

    def test_get_by_status_accepts_multiple_statuses(self):
        received = create_response()
        empty = create_response(
            status=PaymentProviderAPIResponse.Status.EMPTY,
            response_body="",
            response_payload=None,
        )

        result = get_payment_provider_api_responses_by_status(
            [
                PaymentProviderAPIResponse.Status.RECEIVED,
                PaymentProviderAPIResponse.Status.EMPTY,
            ]
        )

        assert set(result) == {received, empty}

    def test_get_by_status_returns_empty_for_none_status(self):
        create_response()

        assert not get_payment_provider_api_responses_by_status(
            None
        ).exists()

    def test_get_received_responses(self):
        response = create_response(
            status=PaymentProviderAPIResponse.Status.RECEIVED
        )
        create_response(
            status=PaymentProviderAPIResponse.Status.EMPTY,
            response_body="",
            response_payload=None,
        )

        assert list(get_received_payment_provider_api_responses()) == [
            response
        ]

    def test_get_empty_responses(self):
        response = create_response(
            status=PaymentProviderAPIResponse.Status.EMPTY,
            response_body="",
            response_payload=None,
        )
        create_response()

        assert list(get_empty_payment_provider_api_responses()) == [
            response
        ]

    def test_get_invalid_responses(self):
        response = create_response(
            status=PaymentProviderAPIResponse.Status.INVALID,
            response_payload=None,
        )
        create_response()

        assert list(get_invalid_payment_provider_api_responses()) == [
            response
        ]

    def test_status_selectors_filter_by_provider_and_environment(self):
        live_response = create_response(
            live=True,
            status=PaymentProviderAPIResponse.Status.RECEIVED,
        )
        create_response(
            status=PaymentProviderAPIResponse.Status.RECEIVED
        )

        result = get_received_payment_provider_api_responses(
            payment_provider_id=live_response.api_request.payment_provider_id,
            environment="LIVE",
        )

        assert list(result) == [live_response]

    def test_get_successful_responses(self):
        response = create_response(
            http_status_code=200,
            is_successful=True,
        )
        create_response(
            http_status_code=400,
            is_successful=False,
        )

        assert list(get_successful_payment_provider_api_responses()) == [
            response
        ]

    def test_get_unsuccessful_responses(self):
        response = create_response(
            http_status_code=400,
            is_successful=False,
        )
        create_response(
            http_status_code=200,
            is_successful=True,
        )

        assert list(get_unsuccessful_payment_provider_api_responses()) == [
            response
        ]

    def test_get_unclassified_responses(self):
        response = create_response(
            http_status_code=None,
            is_successful=None,
        )
        create_response(
            http_status_code=200,
            is_successful=True,
        )

        assert list(get_unclassified_payment_provider_api_responses()) == [
            response
        ]

    def test_get_unclassified_responses_filters_by_provider(self):
        response = create_response(
            http_status_code=None,
            is_successful=None,
        )
        create_response(
            http_status_code=None,
            is_successful=None,
        )

        result = get_unclassified_payment_provider_api_responses(
            payment_provider_id=response.api_request.payment_provider_id
        )

        assert response in result


class TestPaymentProviderAPIResponseHTTPStatusSelectors:
    def test_get_by_http_status(self):
        response = create_response(http_status_code=201)
        create_response(http_status_code=404)

        result = get_payment_provider_api_responses_by_http_status(201)

        assert list(result) == [response]

    def test_get_by_http_status_returns_empty_for_none(self):
        create_response()

        assert not get_payment_provider_api_responses_by_http_status(
            None
        ).exists()

    def test_get_by_http_status_range(self):
        matching = create_response(
            http_status_code=404,
            is_successful=False,
        )
        create_response(
            http_status_code=200,
            is_successful=True,
        )
        create_response(
            http_status_code=500,
            is_successful=False,
        )

        result = get_payment_provider_api_responses_by_http_status_range(
            400,
            499,
        )

        assert list(result) == [matching]

    def test_get_successful_http_responses(self):
        matching = create_response(
            http_status_code=201,
            is_successful=True,
        )
        create_response(
            http_status_code=400,
            is_successful=False,
        )

        assert list(
            get_successful_http_payment_provider_api_responses()
        ) == [matching]

    def test_get_client_error_responses(self):
        matching = create_response(
            http_status_code=422,
            is_successful=False,
        )
        create_response(
            http_status_code=500,
            is_successful=False,
        )

        assert list(
            get_client_error_payment_provider_api_responses()
        ) == [matching]

    def test_get_server_error_responses(self):
        matching = create_response(
            http_status_code=503,
            is_successful=False,
        )
        create_response(
            http_status_code=404,
            is_successful=False,
        )

        assert list(
            get_server_error_payment_provider_api_responses()
        ) == [matching]

    def test_http_status_range_filters_by_provider_and_environment(self):
        matching = create_response(
            live=True,
            http_status_code=404,
            is_successful=False,
        )
        create_response(
            http_status_code=404,
            is_successful=False,
        )

        result = get_payment_provider_api_responses_by_http_status_range(
            400,
            499,
            payment_provider_id=matching.api_request.payment_provider_id,
            environment="LIVE",
        )

        assert list(result) == [matching]

    def test_get_responses_with_http_status(self):
        response = create_response(http_status_code=200)
        create_response(
            http_status_code=None,
            is_successful=None,
        )

        assert list(
            get_payment_provider_api_responses_with_http_status()
        ) == [response]

    def test_get_responses_without_http_status(self):
        response = create_response(
            http_status_code=None,
            is_successful=None,
        )
        create_response(http_status_code=200)

        assert list(
            get_payment_provider_api_responses_without_http_status()
        ) == [response]


class TestPaymentProviderAPIResponseContentSelectors:
    def test_get_responses_with_payload(self):
        response = create_response(response_payload={"result": "success"})
        create_response(response_payload=None)

        assert list(
            get_payment_provider_api_responses_with_payload()
        ) == [response]

    def test_get_responses_without_payload(self):
        response = create_response(response_payload=None)
        create_response(response_payload={"result": "success"})

        assert list(
            get_payment_provider_api_responses_without_payload()
        ) == [response]

    def test_get_responses_by_content_type(self):
        response = create_response(content_type="application/json")
        create_response(content_type="text/plain")

        result = get_payment_provider_api_responses_by_content_type(
            "application/json"
        )

        assert list(result) == [response]

    def test_get_responses_by_content_type_returns_empty_for_none(self):
        create_response()

        assert not get_payment_provider_api_responses_by_content_type(
            None
        ).exists()

    def test_get_responses_with_content_type(self):
        response = create_response(content_type="application/json")
        create_response(content_type="")

        assert list(
            get_payment_provider_api_responses_with_content_type()
        ) == [response]

    def test_get_responses_without_content_type(self):
        response = create_response(content_type="")
        create_response(content_type="application/json")

        assert list(
            get_payment_provider_api_responses_without_content_type()
        ) == [response]

    def test_content_selectors_filter_by_provider_and_environment(self):
        response = create_response(
            live=True,
            response_payload={"result": "success"},
        )
        create_response(response_payload={"result": "success"})

        result = get_payment_provider_api_responses_with_payload(
            payment_provider_id=response.api_request.payment_provider_id,
            environment="LIVE",
        )

        assert list(result) == [response]


class TestPaymentProviderAPIResponseEnvironmentAndTimeSelectors:
    def test_get_responses_for_environment(self):
        response = create_response(live=True)
        create_response()

        result = get_payment_provider_api_responses_for_environment("LIVE")

        assert list(result) == [response]

    def test_get_responses_for_environment_normalizes_value(self):
        response = create_response(live=True)

        result = get_payment_provider_api_responses_for_environment(
            " live "
        )

        assert list(result) == [response]

    def test_get_responses_for_environment_returns_empty_for_blank_value(self):
        create_response()

        assert not get_payment_provider_api_responses_for_environment(
            ""
        ).exists()

    def test_get_recent_responses(self):
        recent = create_response(
            received_at=timezone.now() - timedelta(hours=1)
        )
        create_response(
            received_at=timezone.now() - timedelta(hours=48)
        )

        result = get_recent_payment_provider_api_responses(hours=24)

        assert list(result) == [recent]

    def test_get_recent_responses_supports_provider_and_environment(self):
        response = create_response(
            live=True,
            received_at=timezone.now() - timedelta(hours=1),
        )
        create_response(
            received_at=timezone.now() - timedelta(hours=1)
        )

        result = get_recent_payment_provider_api_responses(
            hours=24,
            payment_provider_id=response.api_request.payment_provider_id,
            environment="LIVE",
        )

        assert list(result) == [response]

    @pytest.mark.parametrize("hours", [None, 0, -1])
    def test_get_recent_responses_returns_empty_for_nonpositive_hours(
        self,
        hours,
    ):
        create_response()

        assert not get_recent_payment_provider_api_responses(
            hours=hours
        ).exists()

    def test_get_latest_response(self):
        older = create_response(
            received_at=timezone.now() - timedelta(hours=2)
        )
        newer = create_response(
            received_at=timezone.now() - timedelta(hours=1)
        )

        assert get_latest_payment_provider_api_response() == newer
        assert get_latest_payment_provider_api_response() != older

    def test_get_oldest_response(self):
        older = create_response(
            received_at=timezone.now() - timedelta(hours=2)
        )
        create_response(
            received_at=timezone.now() - timedelta(hours=1)
        )

        assert get_oldest_payment_provider_api_response() == older

    def test_latest_and_oldest_filter_by_provider(self):
        response = create_response()
        create_response()

        provider_id = response.api_request.payment_provider_id

        assert get_latest_payment_provider_api_response(
            payment_provider_id=provider_id
        ) == response
        assert get_oldest_payment_provider_api_response(
            payment_provider_id=provider_id
        ) == response

    def test_latest_and_oldest_return_none_when_no_responses_exist(self):
        assert get_latest_payment_provider_api_response() is None
        assert get_oldest_payment_provider_api_response() is None


class TestPaymentProviderAPIResponseCountSelectors:
    def test_get_response_count(self):
        create_response()
        create_response()

        assert get_payment_provider_api_response_count() == 2

    def test_get_response_count_filters_by_request(self):
        response = create_response()
        create_response()

        assert get_payment_provider_api_response_count(
            api_request_id=response.api_request_id
        ) == 1

    def test_get_response_count_filters_by_provider(self):
        response = create_response()
        create_response()

        assert get_payment_provider_api_response_count(
            payment_provider_id=response.api_request.payment_provider_id
        ) >= 1

    def test_get_response_count_filters_by_endpoint(self):
        response = create_response(with_endpoint=True)
        create_response()

        assert get_payment_provider_api_response_count(
            api_endpoint_id=response.api_request.api_endpoint_id
        ) == 1

    def test_get_response_count_filters_by_status(self):
        create_response()
        create_response(
            status=PaymentProviderAPIResponse.Status.EMPTY,
            response_body="",
            response_payload=None,
        )

        assert get_payment_provider_api_response_count(
            status=PaymentProviderAPIResponse.Status.EMPTY
        ) == 1

    def test_get_response_count_accepts_multiple_statuses(self):
        create_response()
        create_response(
            status=PaymentProviderAPIResponse.Status.EMPTY,
            response_body="",
            response_payload=None,
        )
        create_response(
            status=PaymentProviderAPIResponse.Status.INVALID,
            response_payload=None,
        )

        assert get_payment_provider_api_response_count(
            status=[
                PaymentProviderAPIResponse.Status.EMPTY,
                PaymentProviderAPIResponse.Status.INVALID,
            ]
        ) == 2

    def test_get_response_count_filters_by_http_status(self):
        create_response(http_status_code=200)
        create_response(
            http_status_code=404,
            is_successful=False,
        )

        assert get_payment_provider_api_response_count(
            http_status_code=404
        ) == 1

    def test_get_response_count_filters_by_success_classification(self):
        create_response(
            http_status_code=200,
            is_successful=True,
        )
        create_response(
            http_status_code=400,
            is_successful=False,
        )

        assert get_payment_provider_api_response_count(
            is_successful=False
        ) == 1

    def test_get_response_count_filters_by_environment(self):
        create_response(live=True)
        create_response()

        assert get_payment_provider_api_response_count(
            environment="LIVE"
        ) == 1

    def test_get_response_count_by_status_includes_all_defined_statuses(self):
        create_response(
            status=PaymentProviderAPIResponse.Status.RECEIVED
        )
        create_response(
            status=PaymentProviderAPIResponse.Status.EMPTY,
            response_body="",
            response_payload=None,
        )

        result = get_payment_provider_api_response_count_by_status()

        assert result == {
            PaymentProviderAPIResponse.Status.RECEIVED: 1,
            PaymentProviderAPIResponse.Status.EMPTY: 1,
            PaymentProviderAPIResponse.Status.INVALID: 0,
        }

    def test_get_response_count_by_status_filters_by_provider_and_environment(
        self,
    ):
        response = create_response(live=True)
        create_response()

        result = get_payment_provider_api_response_count_by_status(
            payment_provider_id=response.api_request.payment_provider_id,
            environment="LIVE",
        )

        assert result[PaymentProviderAPIResponse.Status.RECEIVED] == 1

    def test_get_successful_response_count(self):
        create_response(
            http_status_code=200,
            is_successful=True,
        )
        create_response(
            http_status_code=400,
            is_successful=False,
        )

        assert get_successful_payment_provider_api_response_count() == 1

    def test_get_unsuccessful_response_count(self):
        create_response(
            http_status_code=200,
            is_successful=True,
        )
        create_response(
            http_status_code=400,
            is_successful=False,
        )

        assert get_unsuccessful_payment_provider_api_response_count() == 1


class TestPaymentProviderAPIResponseReferenceSelectors:
    def test_get_responses_for_request_references(self):
        first = create_response()
        second = create_response()
        create_response()

        result = get_payment_provider_api_responses_for_request_references(
            [
                first.api_request.reference,
                second.api_request.reference,
            ]
        )

        assert set(result) == {first, second}

    def test_get_responses_for_request_references_filters_by_provider(self):
        response = create_response()
        create_response()

        result = get_payment_provider_api_responses_for_request_references(
            [response.api_request.reference],
            payment_provider_id=response.api_request.payment_provider_id,
        )

        assert list(result) == [response]

    def test_get_responses_for_request_references_filters_by_environment(
        self,
    ):
        response = create_response(live=True)
        create_response()

        result = get_payment_provider_api_responses_for_request_references(
            [response.api_request.reference],
            environment="LIVE",
        )

        assert list(result) == [response]

    @pytest.mark.parametrize("references", [None, [], (), set()])
    def test_get_responses_for_empty_references_returns_empty_queryset(
        self,
        references,
    ):
        create_response()

        result = get_payment_provider_api_responses_for_request_references(
            references
        )

        assert not result.exists()


class TestPaymentProviderAPIResponseSelectorQueryOptimization:
    def test_related_request_is_loaded_without_additional_query(self):
        response = create_response()

        queryset = get_payment_provider_api_response_queryset().filter(
            pk=response.pk
        )

        with pytest.assert_num_queries(1):
            loaded_response = queryset.get()
            _ = loaded_response.api_request.reference

    def test_related_provider_is_loaded_without_additional_query(self):
        response = create_response()

        queryset = get_payment_provider_api_response_queryset().filter(
            pk=response.pk
        )

        with pytest.assert_num_queries(1):
            loaded_response = queryset.get()
            _ = loaded_response.api_request.payment_provider

    def test_related_endpoint_is_loaded_without_additional_query(self):
        response = create_response(with_endpoint=True)

        queryset = get_payment_provider_api_response_queryset().filter(
            pk=response.pk
        )

        with pytest.assert_num_queries(1):
            loaded_response = queryset.get()
            _ = loaded_response.api_request.api_endpoint

    def test_selector_returns_distinct_response_records(self):
        response = create_response()

        result = get_payment_provider_api_responses(
            payment_provider_id=response.api_request.payment_provider_id
        )

        assert result.count() == len(set(result))


class TestPaymentProviderAPIResponseSelectorEdgeCases:
    def test_empty_database_returns_empty_querysets(self):
        assert not get_payment_provider_api_responses().exists()
        assert not get_received_payment_provider_api_responses().exists()
        assert not get_successful_payment_provider_api_responses().exists()
        assert not get_unsuccessful_payment_provider_api_responses().exists()

    def test_filtering_for_nonexistent_provider_returns_empty_queryset(self):
        assert not get_payment_provider_api_responses_for_provider(
            "00000000-0000-0000-0000-000000000000"
        ).exists()

    def test_filtering_for_nonexistent_endpoint_returns_empty_queryset(self):
        assert not get_payment_provider_api_responses_for_endpoint(
            "00000000-0000-0000-0000-000000000000"
        ).exists()

    def test_lookup_does_not_raise_object_does_not_exist_for_optional_lookup(
        self,
    ):
        result = get_payment_provider_api_response_by_id(
            "00000000-0000-0000-0000-000000000000"
        )

        assert result is None

    def test_raise_lookup_uses_django_model_does_not_exist(self):
        with pytest.raises(ObjectDoesNotExist):
            get_payment_provider_api_response_or_raise(
                "00000000-0000-0000-0000-000000000000"
            )