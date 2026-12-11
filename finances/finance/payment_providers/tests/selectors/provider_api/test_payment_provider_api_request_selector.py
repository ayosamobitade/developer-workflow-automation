from datetime import timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from core.finance.payment_providers.models.provider_api.payment_provider_api_request import (
    PaymentProviderAPIRequest,
)
from core.finance.payment_providers.selectors.provider_api.payment_provider_api_request_selector import (
    ALLOWED_REQUEST_ORDERING_FIELDS,
    DEFAULT_REQUEST_ORDERING,
    get_failed_payment_provider_api_requests,
    get_incomplete_payment_provider_api_requests,
    get_payment_provider_api_request_by_id,
    get_payment_provider_api_request_by_idempotency_key,
    get_payment_provider_api_request_by_reference,
    get_payment_provider_api_request_count,
    get_payment_provider_api_request_count_by_status,
    get_payment_provider_api_request_queryset,
    get_payment_provider_api_requests,
    get_payment_provider_api_requests_by_status,
    get_payment_provider_api_requests_for_endpoint,
    get_payment_provider_api_requests_for_provider,
    get_pending_payment_provider_api_requests,
    get_processing_payment_provider_api_requests,
    get_retryable_payment_provider_api_request_count,
    get_retryable_payment_provider_api_requests,
    get_terminal_payment_provider_api_requests,
    get_uncompleted_payment_provider_api_requests,
)
from core.finance.payment_providers.tests.factories.payment_provider_api_request_factory import (
    PaymentProviderAPIRequestFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def request_factory():
    return PaymentProviderAPIRequestFactory


@pytest.fixture
def provider():
    return PaymentProviderFactory()


@pytest.fixture
def api_request(provider):
    return PaymentProviderAPIRequestFactory(payment_provider=provider)


def create_request(**kwargs):
    return PaymentProviderAPIRequestFactory(**kwargs)


def set_request_timestamps(api_request, *, created_at=None, started_at=None, completed_at=None):
    update_fields = []

    if created_at is not None:
        api_request.created_at = created_at
        update_fields.append("created_at")

    if started_at is not None:
        api_request.started_at = started_at
        update_fields.append("started_at")

    if completed_at is not None:
        api_request.completed_at = completed_at
        update_fields.append("completed_at")

    if update_fields:
        PaymentProviderAPIRequest.objects.filter(pk=api_request.pk).update(
            **{field: getattr(api_request, field) for field in update_fields}
        )
        api_request.refresh_from_db()


class TestPaymentProviderAPIRequestQueryset:
    def test_returns_queryset(self):
        queryset = get_payment_provider_api_request_queryset()

        assert queryset.model is PaymentProviderAPIRequest

    def test_eagerly_loads_provider_and_endpoint(self, api_request):
        queryset = get_payment_provider_api_request_queryset().filter(
            pk=api_request.pk
        )

        with CaptureQueriesContext(connection) as queries:
            result = queryset.get()
            provider_name = result.payment_provider.name
            endpoint = result.api_endpoint

        assert provider_name
        assert endpoint is None
        assert len(queries) == 1

    def test_returns_all_requests(self):
        requests = [create_request() for _ in range(3)]

        result_ids = set(
            get_payment_provider_api_request_queryset().values_list(
                "id",
                flat=True,
            )
        )

        assert {request.id for request in requests}.issubset(result_ids)


class TestGetPaymentProviderAPIRequests:
    def test_returns_all_requests_by_default(self):
        requests = [create_request() for _ in range(3)]

        result = get_payment_provider_api_requests()

        assert result.count() == len(requests)

    def test_filters_by_provider(self):
        provider = PaymentProviderFactory()
        matching = create_request(payment_provider=provider)
        create_request()

        result = get_payment_provider_api_requests(
            payment_provider_id=provider.pk
        )

        assert list(result) == [matching]

    def test_filters_by_endpoint(self):
        api_request = create_request()
        endpoint = api_request.api_endpoint

        if endpoint is None:
            endpoint = None
            result = get_payment_provider_api_requests(
                api_endpoint_id=api_request.api_endpoint_id
            )
            assert result.count() == 0
        else:
            matching = get_payment_provider_api_requests(
                api_endpoint_id=endpoint.pk
            )
            assert list(matching) == [api_request]

    @pytest.mark.parametrize(
        "status",
        [
            PaymentProviderAPIRequest.Status.PENDING,
            PaymentProviderAPIRequest.Status.PROCESSING,
            PaymentProviderAPIRequest.Status.SUCCEEDED,
            PaymentProviderAPIRequest.Status.FAILED,
            PaymentProviderAPIRequest.Status.TIMEOUT,
            PaymentProviderAPIRequest.Status.CANCELLED,
        ],
    )
    def test_filters_by_single_status(self, status):
        matching = create_request(status=status)
        create_request()

        result = get_payment_provider_api_requests(status=status)

        assert list(result) == [matching]

    def test_filters_by_multiple_statuses(self):
        pending = create_request(
            status=PaymentProviderAPIRequest.Status.PENDING
        )
        processing = create_request(
            status=PaymentProviderAPIRequest.Status.PROCESSING
        )
        create_request(status=PaymentProviderAPIRequest.Status.FAILED)

        result = get_payment_provider_api_requests(
            status=[
                PaymentProviderAPIRequest.Status.PENDING,
                PaymentProviderAPIRequest.Status.PROCESSING,
            ]
        )

        assert set(result) == {pending, processing}

    @pytest.mark.parametrize("environment", ["TEST", "LIVE"])
    def test_filters_by_single_environment(self, environment):
        matching = create_request(environment=environment)
        other_environment = "LIVE" if environment == "TEST" else "TEST"
        create_request(environment=other_environment)

        result = get_payment_provider_api_requests(
            environment=environment
        )

        assert list(result) == [matching]

    def test_filters_by_multiple_environments(self):
        test_request = create_request(environment="TEST")
        live_request = create_request(environment="LIVE")

        result = get_payment_provider_api_requests(
            environment=["TEST", "LIVE"]
        )

        assert set(result) == {test_request, live_request}

    @pytest.mark.parametrize("retryable", [True, False])
    def test_filters_by_retryable(self, retryable):
        matching = create_request(retryable=retryable)
        create_request(retryable=not retryable)

        result = get_payment_provider_api_requests(
            retryable=retryable
        )

        assert list(result) == [matching]

    def test_filters_by_attempt_number(self):
        matching = create_request(attempt_number=3)
        create_request(attempt_number=1)

        result = get_payment_provider_api_requests(attempt_number=3)

        assert list(result) == [matching]

    def test_filters_by_retry_count(self):
        matching = create_request(retry_count=2)
        create_request(retry_count=0)

        result = get_payment_provider_api_requests(retry_count=2)

        assert list(result) == [matching]

    def test_filters_by_external_reference_case_insensitively(self):
        matching = create_request(external_reference="provider-ref-123")
        create_request(external_reference="another-ref")

        result = get_payment_provider_api_requests(
            external_reference=" PROVIDER-REF-123 "
        )

        assert list(result) == [matching]

    def test_filters_by_idempotency_key_case_insensitively(self):
        matching = create_request(idempotency_key="idempotency-123")
        create_request(idempotency_key="idempotency-456")

        result = get_payment_provider_api_requests(
            idempotency_key=" IDEMPOTENCY-123 "
        )

        assert list(result) == [matching]

    def test_filters_by_correlation_id_case_insensitively(self):
        matching = create_request(correlation_id="correlation-123")
        create_request(correlation_id="correlation-456")

        result = get_payment_provider_api_requests(
            correlation_id=" CORRELATION-123 "
        )

        assert list(result) == [matching]

    def test_filters_by_reference_case_insensitively(self):
        matching = create_request(reference="request-reference-123")
        create_request(reference="request-reference-456")

        result = get_payment_provider_api_requests(
            reference=" REQUEST-REFERENCE-123 "
        )

        assert list(result) == [matching]

    def test_filters_by_created_at_range(self):
        matching = create_request()
        excluded = create_request()

        start = timezone.now() - timedelta(minutes=1)
        end = timezone.now() + timedelta(minutes=1)

        set_request_timestamps(
            matching,
            created_at=timezone.now(),
        )
        set_request_timestamps(
            excluded,
            created_at=timezone.now() - timedelta(days=2),
        )

        result = get_payment_provider_api_requests(
            created_from=start,
            created_to=end,
        )

        assert list(result) == [matching]

    def test_filters_by_started_at_range(self):
        matching = create_request()
        excluded = create_request()

        start = timezone.now()
        set_request_timestamps(
            matching,
            started_at=start + timedelta(minutes=1),
        )
        set_request_timestamps(
            excluded,
            started_at=start - timedelta(days=1),
        )

        result = get_payment_provider_api_requests(
            started_from=start,
        )

        assert list(result) == [matching]

    def test_filters_by_started_to(self):
        matching = create_request()
        excluded = create_request()

        cutoff = timezone.now()
        set_request_timestamps(
            matching,
            started_at=cutoff - timedelta(minutes=1),
        )
        set_request_timestamps(
            excluded,
            started_at=cutoff + timedelta(days=1),
        )

        result = get_payment_provider_api_requests(
            started_to=cutoff,
        )

        assert list(result) == [matching]

    def test_filters_by_completed_at_range(self):
        matching = create_request(
            status=PaymentProviderAPIRequest.Status.SUCCEEDED
        )
        excluded = create_request(
            status=PaymentProviderAPIRequest.Status.SUCCEEDED
        )

        start = timezone.now()
        set_request_timestamps(
            matching,
            completed_at=start + timedelta(minutes=1),
        )
        set_request_timestamps(
            excluded,
            completed_at=start - timedelta(days=1),
        )

        result = get_payment_provider_api_requests(
            completed_from=start,
        )

        assert list(result) == [matching]

    def test_filters_by_completed_to(self):
        matching = create_request(
            status=PaymentProviderAPIRequest.Status.SUCCEEDED
        )
        excluded = create_request(
            status=PaymentProviderAPIRequest.Status.SUCCEEDED
        )

        cutoff = timezone.now()
        set_request_timestamps(
            matching,
            completed_at=cutoff - timedelta(minutes=1),
        )
        set_request_timestamps(
            excluded,
            completed_at=cutoff + timedelta(days=1),
        )

        result = get_payment_provider_api_requests(
            completed_to=cutoff,
        )

        assert list(result) == [matching]

    @pytest.mark.parametrize(
        "search_field,search_value",
        [
            ("reference", "search-reference"),
            ("external_reference", "search-external"),
            ("idempotency_key", "search-idempotency"),
            ("correlation_id", "search-correlation"),
            ("request_url", "search-path"),
        ],
    )
    def test_search_matches_request_fields(
        self,
        search_field,
        search_value,
    ):
        matching = create_request(**{search_field: search_value})
        create_request()

        result = get_payment_provider_api_requests(search=search_value)

        assert matching in result
        assert result.count() == 1

    def test_search_matches_provider_name(self):
        provider = PaymentProviderFactory(name="Searchable Provider")
        matching = create_request(payment_provider=provider)
        create_request()

        result = get_payment_provider_api_requests(
            search="Searchable Provider"
        )

        assert list(result) == [matching]

    def test_search_matches_provider_code(self):
        provider = PaymentProviderFactory(code="searchable-provider")
        matching = create_request(payment_provider=provider)
        create_request()

        result = get_payment_provider_api_requests(
            search="searchable-provider"
        )

        assert list(result) == [matching]

    def test_search_matches_endpoint_name_and_code_when_endpoint_exists(self):
        api_request = create_request()

        if api_request.api_endpoint is None:
            pytest.skip("The request factory does not configure an API endpoint.")

        result_by_name = get_payment_provider_api_requests(
            search=api_request.api_endpoint.name
        )
        result_by_code = get_payment_provider_api_requests(
            search=api_request.api_endpoint.code
        )

        assert api_request in result_by_name
        assert api_request in result_by_code

    def test_blank_search_does_not_filter(self):
        first = create_request()
        second = create_request()

        result = get_payment_provider_api_requests(search="   ")

        assert set(result) == {first, second}

    def test_default_ordering_is_newest_first(self):
        older = create_request()
        newer = create_request()

        base_time = timezone.now()
        set_request_timestamps(
            older,
            created_at=base_time - timedelta(minutes=1),
        )
        set_request_timestamps(
            newer,
            created_at=base_time,
        )

        result = list(get_payment_provider_api_requests())

        assert result.index(newer) < result.index(older)

    def test_applies_valid_ascending_ordering(self):
        first = create_request(reference="request-a")
        second = create_request(reference="request-b")

        result = list(
            get_payment_provider_api_requests(ordering="reference")
        )

        assert result.index(first) < result.index(second)

    def test_applies_valid_descending_ordering(self):
        first = create_request(reference="request-a")
        second = create_request(reference="request-b")

        result = list(
            get_payment_provider_api_requests(ordering="-reference")
        )

        assert result.index(second) < result.index(first)

    def test_applies_multiple_ordering_fields(self):
        provider = PaymentProviderFactory()
        first = create_request(
            payment_provider=provider,
            status=PaymentProviderAPIRequest.Status.PENDING,
            reference="request-a",
        )
        second = create_request(
            payment_provider=provider,
            status=PaymentProviderAPIRequest.Status.PENDING,
            reference="request-b",
        )

        result = list(
            get_payment_provider_api_requests(
                payment_provider_id=provider.pk,
                ordering=["status", "reference"],
            )
        )

        assert result.index(first) < result.index(second)

    def test_ignores_unsafe_ordering_fields(self):
        request = create_request()

        result = list(
            get_payment_provider_api_requests(
                ordering="payment_provider__name"
            )
        )

        assert result == [request]

    def test_uses_default_ordering_when_all_requested_fields_are_unsafe(self):
        older = create_request()
        newer = create_request()

        base_time = timezone.now()
        set_request_timestamps(
            older,
            created_at=base_time - timedelta(minutes=1),
        )
        set_request_timestamps(newer, created_at=base_time)

        result = list(
            get_payment_provider_api_requests(
                ordering=["payment_provider__name", "unknown_field"]
            )
        )

        assert result.index(newer) < result.index(older)

    def test_allowed_ordering_fields_match_supported_model_fields(self):
        expected_fields = {
            "reference",
            "external_reference",
            "idempotency_key",
            "environment",
            "http_method",
            "status",
            "attempt_number",
            "timeout_seconds",
            "started_at",
            "completed_at",
            "duration_ms",
            "retryable",
            "retry_count",
            "correlation_id",
            "created_at",
            "updated_at",
        }

        assert ALLOWED_REQUEST_ORDERING_FIELDS == expected_fields
        assert DEFAULT_REQUEST_ORDERING == ("-created_at",)


class TestPaymentProviderAPIRequestLookups:
    def test_get_by_id_returns_matching_request(self, api_request):
        result = get_payment_provider_api_request_by_id(api_request.pk)

        assert result == api_request

    def test_get_by_id_returns_none_for_unknown_id(self):
        assert get_payment_provider_api_request_by_id(None) is None
        assert get_payment_provider_api_request_by_id(
            "00000000-0000-0000-0000-000000000000"
        ) is None

    def test_get_by_reference_returns_matching_request(self):
        api_request = create_request(reference="unique-reference-123")

        result = get_payment_provider_api_request_by_reference(
            " UNIQUE-REFERENCE-123 "
        )

        assert result == api_request

    def test_get_by_reference_returns_none_for_missing_reference(self):
        assert get_payment_provider_api_request_by_reference("") is None
        assert get_payment_provider_api_request_by_reference(None) is None
        assert (
            get_payment_provider_api_request_by_reference(
                "does-not-exist"
            )
            is None
        )

    def test_get_by_idempotency_key_is_scoped_to_provider(self):
        provider = PaymentProviderFactory()
        matching = create_request(
            payment_provider=provider,
            idempotency_key="shared-key",
            environment="TEST",
        )
        create_request(
            idempotency_key="shared-key",
            environment="TEST",
        )

        result = get_payment_provider_api_request_by_idempotency_key(
            provider.pk,
            " SHARED-KEY ",
        )

        assert result == matching

    def test_get_by_idempotency_key_can_filter_by_environment(self):
        provider = PaymentProviderFactory()
        test_request = create_request(
            payment_provider=provider,
            idempotency_key="environment-key",
            environment="TEST",
        )
        live_request = create_request(
            payment_provider=provider,
            idempotency_key="environment-key",
            environment="LIVE",
        )

        test_result = get_payment_provider_api_request_by_idempotency_key(
            provider.pk,
            "environment-key",
            environment="TEST",
        )
        live_result = get_payment_provider_api_request_by_idempotency_key(
            provider.pk,
            "environment-key",
            environment="LIVE",
        )

        assert test_result == test_request
        assert live_result == live_request

    def test_get_by_idempotency_key_returns_latest_matching_request(self):
        provider = PaymentProviderFactory()
        older = create_request(
            payment_provider=provider,
            idempotency_key="reused-key",
        )
        newer = create_request(
            payment_provider=provider,
            idempotency_key="reused-key",
        )

        base_time = timezone.now()
        set_request_timestamps(
            older,
            created_at=base_time - timedelta(minutes=1),
        )
        set_request_timestamps(newer, created_at=base_time)

        result = get_payment_provider_api_request_by_idempotency_key(
            provider.pk,
            "reused-key",
        )

        assert result == newer

    def test_get_by_idempotency_key_returns_none_for_missing_arguments(self):
        assert (
            get_payment_provider_api_request_by_idempotency_key(
                None,
                "some-key",
            )
            is None
        )
        assert (
            get_payment_provider_api_request_by_idempotency_key(
                "provider-id",
                "",
            )
            is None
        )


class TestPaymentProviderAPIRequestRelationshipSelectors:
    def test_get_requests_for_provider(self):
        provider = PaymentProviderFactory()
        matching = create_request(payment_provider=provider)
        create_request()

        result = get_payment_provider_api_requests_for_provider(
            provider.pk
        )

        assert list(result) == [matching]

    def test_provider_selector_passes_additional_filters(self):
        provider = PaymentProviderFactory()
        matching = create_request(
            payment_provider=provider,
            status=PaymentProviderAPIRequest.Status.FAILED,
        )
        create_request(
            payment_provider=provider,
            status=PaymentProviderAPIRequest.Status.PENDING,
        )

        result = get_payment_provider_api_requests_for_provider(
            provider.pk,
            status=PaymentProviderAPIRequest.Status.FAILED,
        )

        assert list(result) == [matching]

    def test_get_requests_for_endpoint(self):
        api_request = create_request()

        if api_request.api_endpoint is None:
            pytest.skip("The request factory does not configure an API endpoint.")

        other_request = create_request()
        result = get_payment_provider_api_requests_for_endpoint(
            api_request.api_endpoint_id
        )

        assert api_request in result
        assert other_request not in result

    def test_endpoint_selector_passes_additional_filters(self):
        api_request = create_request(
            status=PaymentProviderAPIRequest.Status.FAILED
        )

        if api_request.api_endpoint is None:
            pytest.skip("The request factory does not configure an API endpoint.")

        create_request(
            api_endpoint=api_request.api_endpoint,
            payment_provider=api_request.payment_provider,
            environment=api_request.environment,
            http_method=api_request.http_method,
            status=PaymentProviderAPIRequest.Status.PENDING,
        )

        result = get_payment_provider_api_requests_for_endpoint(
            api_request.api_endpoint_id,
            status=PaymentProviderAPIRequest.Status.FAILED,
        )

        assert list(result) == [api_request]


class TestPaymentProviderAPIRequestStatusSelectors:
    def test_get_requests_by_status(self):
        matching = create_request(
            status=PaymentProviderAPIRequest.Status.FAILED
        )
        create_request(status=PaymentProviderAPIRequest.Status.PENDING)

        result = get_payment_provider_api_requests_by_status(
            PaymentProviderAPIRequest.Status.FAILED
        )

        assert list(result) == [matching]

    def test_get_requests_by_multiple_statuses(self):
        pending = create_request(
            status=PaymentProviderAPIRequest.Status.PENDING
        )
        failed = create_request(
            status=PaymentProviderAPIRequest.Status.FAILED
        )

        result = get_payment_provider_api_requests_by_status(
            [
                PaymentProviderAPIRequest.Status.PENDING,
                PaymentProviderAPIRequest.Status.FAILED,
            ]
        )

        assert set(result) == {pending, failed}

    def test_get_pending_requests(self):
        provider = PaymentProviderFactory()
        matching = create_request(
            payment_provider=provider,
            status=PaymentProviderAPIRequest.Status.PENDING,
        )
        create_request(
            payment_provider=provider,
            status=PaymentProviderAPIRequest.Status.PROCESSING,
        )
        create_request(
            status=PaymentProviderAPIRequest.Status.PENDING
        )

        result = get_pending_payment_provider_api_requests(
            payment_provider_id=provider.pk
        )

        assert list(result) == [matching]

    def test_get_pending_requests_can_filter_by_environment(self):
        provider = PaymentProviderFactory()
        matching = create_request(
            payment_provider=provider,
            environment="TEST",
            status=PaymentProviderAPIRequest.Status.PENDING,
        )
        create_request(
            payment_provider=provider,
            environment="LIVE",
            status=PaymentProviderAPIRequest.Status.PENDING,
        )

        result = get_pending_payment_provider_api_requests(
            payment_provider_id=provider.pk,
            environment="TEST",
        )

        assert list(result) == [matching]

    def test_get_processing_requests(self):
        provider = PaymentProviderFactory()
        matching = create_request(
            payment_provider=provider,
            status=PaymentProviderAPIRequest.Status.PROCESSING,
        )
        create_request(
            payment_provider=provider,
            status=PaymentProviderAPIRequest.Status.PENDING,
        )

        result = get_processing_payment_provider_api_requests(
            payment_provider_id=provider.pk
        )

        assert list(result) == [matching]

    def test_get_failed_requests(self):
        provider = PaymentProviderFactory()
        matching = create_request(
            payment_provider=provider,
            status=PaymentProviderAPIRequest.Status.FAILED,
        )
        create_request(
            payment_provider=provider,
            status=PaymentProviderAPIRequest.Status.TIMEOUT,
        )

        result = get_failed_payment_provider_api_requests(
            payment_provider_id=provider.pk
        )

        assert list(result) == [matching]

    def test_get_failed_requests_can_filter_by_retryable(self):
        provider = PaymentProviderFactory()
        matching = create_request(
            payment_provider=provider,
            status=PaymentProviderAPIRequest.Status.FAILED,
            retryable=True,
        )
        create_request(
            payment_provider=provider,
            status=PaymentProviderAPIRequest.Status.FAILED,
            retryable=False,
        )

        result = get_failed_payment_provider_api_requests(
            payment_provider_id=provider.pk,
            retryable=True,
        )

        assert list(result) == [matching]

    def test_get_retryable_requests_includes_failed_and_timed_out(self):
        provider = PaymentProviderFactory()
        failed = create_request(
            payment_provider=provider,
            status=PaymentProviderAPIRequest.Status.FAILED,
            retryable=True,
        )
        timed_out = create_request(
            payment_provider=provider,
            status=PaymentProviderAPIRequest.Status.TIMEOUT,
            retryable=True,
        )
        create_request(
            payment_provider=provider,
            status=PaymentProviderAPIRequest.Status.SUCCEEDED,
            retryable=True,
            completed_at=timezone.now(),
        )
        create_request(
            payment_provider=provider,
            status=PaymentProviderAPIRequest.Status.FAILED,
            retryable=False,
        )

        result = get_retryable_payment_provider_api_requests(
            payment_provider_id=provider.pk
        )

        assert set(result) == {failed, timed_out}

    def test_get_retryable_requests_can_filter_by_environment(self):
        provider = PaymentProviderFactory()
        matching = create_request(
            payment_provider=provider,
            environment="TEST",
            status=PaymentProviderAPIRequest.Status.FAILED,
            retryable=True,
        )
        create_request(
            payment_provider=provider,
            environment="LIVE",
            status=PaymentProviderAPIRequest.Status.FAILED,
            retryable=True,
        )

        result = get_retryable_payment_provider_api_requests(
            payment_provider_id=provider.pk,
            environment="TEST",
        )

        assert list(result) == [matching]

    def test_get_retryable_requests_uses_default_ordering(self):
        older = create_request(
            status=PaymentProviderAPIRequest.Status.FAILED,
            retryable=True,
        )
        newer = create_request(
            status=PaymentProviderAPIRequest.Status.FAILED,
            retryable=True,
        )

        base_time = timezone.now()
        set_request_timestamps(
            older,
            created_at=base_time - timedelta(minutes=1),
        )
        set_request_timestamps(newer, created_at=base_time)

        result = list(get_retryable_payment_provider_api_requests())

        assert result.index(newer) < result.index(older)

    def test_get_retryable_requests_accepts_string_ordering(self):
        first = create_request(
            status=PaymentProviderAPIRequest.Status.FAILED,
            retryable=True,
            reference="request-a",
        )
        second = create_request(
            status=PaymentProviderAPIRequest.Status.TIMEOUT,
            retryable=True,
            reference="request-b",
        )

        result = list(
            get_retryable_payment_provider_api_requests(
                ordering="reference"
            )
        )

        assert result.index(first) < result.index(second)

    def test_get_retryable_requests_accepts_multiple_ordering_fields(self):
        first = create_request(
            status=PaymentProviderAPIRequest.Status.FAILED,
            retryable=True,
            reference="request-a",
        )
        second = create_request(
            status=PaymentProviderAPIRequest.Status.FAILED,
            retryable=True,
            reference="request-b",
        )

        result = list(
            get_retryable_payment_provider_api_requests(
                ordering=["reference", "-created_at"]
            )
        )

        assert result.index(first) < result.index(second)

    def test_get_terminal_requests_returns_all_terminal_statuses(self):
        statuses = [
            PaymentProviderAPIRequest.Status.SUCCEEDED,
            PaymentProviderAPIRequest.Status.FAILED,
            PaymentProviderAPIRequest.Status.TIMEOUT,
            PaymentProviderAPIRequest.Status.CANCELLED,
        ]
        requests = [
            create_request(
                status=status,
                completed_at=timezone.now(),
            )
            for status in statuses
        ]
        create_request(status=PaymentProviderAPIRequest.Status.PENDING)

        result = get_terminal_payment_provider_api_requests()

        assert set(result) == set(requests)

    def test_get_terminal_requests_can_filter_by_status(self):
        matching = create_request(
            status=PaymentProviderAPIRequest.Status.FAILED,
            completed_at=timezone.now(),
        )
        create_request(
            status=PaymentProviderAPIRequest.Status.SUCCEEDED,
            completed_at=timezone.now(),
        )

        result = get_terminal_payment_provider_api_requests(
            status=PaymentProviderAPIRequest.Status.FAILED
        )

        assert list(result) == [matching]

    def test_get_terminal_requests_ignores_non_terminal_requested_statuses(self):
        create_request(
            status=PaymentProviderAPIRequest.Status.PENDING
        )
        create_request(
            status=PaymentProviderAPIRequest.Status.FAILED,
            completed_at=timezone.now(),
        )

        result = get_terminal_payment_provider_api_requests(
            status=[
                PaymentProviderAPIRequest.Status.PENDING,
                PaymentProviderAPIRequest.Status.FAILED,
            ]
        )

        assert [request.status for request in result] == [
            PaymentProviderAPIRequest.Status.FAILED
        ]

    def test_get_terminal_requests_returns_empty_for_only_non_terminal_statuses(self):
        create_request(
            status=PaymentProviderAPIRequest.Status.PENDING
        )

        result = get_terminal_payment_provider_api_requests(
            status=PaymentProviderAPIRequest.Status.PROCESSING
        )

        assert result.count() == 0

    def test_get_incomplete_requests_returns_pending_and_processing(self):
        pending = create_request(
            status=PaymentProviderAPIRequest.Status.PENDING
        )
        processing = create_request(
            status=PaymentProviderAPIRequest.Status.PROCESSING
        )
        create_request(
            status=PaymentProviderAPIRequest.Status.FAILED,
            completed_at=timezone.now(),
        )

        result = get_incomplete_payment_provider_api_requests()

        assert set(result) == {pending, processing}

    def test_get_incomplete_requests_can_filter_by_provider_and_environment(self):
        provider = PaymentProviderFactory()
        matching = create_request(
            payment_provider=provider,
            environment="TEST",
            status=PaymentProviderAPIRequest.Status.PENDING,
        )
        create_request(
            payment_provider=provider,
            environment="LIVE",
            status=PaymentProviderAPIRequest.Status.PROCESSING,
        )
        create_request(
            environment="TEST",
            status=PaymentProviderAPIRequest.Status.PENDING,
        )

        result = get_incomplete_payment_provider_api_requests(
            payment_provider_id=provider.pk,
            environment="TEST",
        )

        assert list(result) == [matching]

    def test_get_uncompleted_requests_filters_by_missing_completion_timestamp(self):
        incomplete = create_request(
            status=PaymentProviderAPIRequest.Status.PENDING
        )
        completed = create_request(
            status=PaymentProviderAPIRequest.Status.SUCCEEDED,
            completed_at=timezone.now(),
        )

        result = get_uncompleted_payment_provider_api_requests()

        assert incomplete in result
        assert completed not in result

    def test_get_uncompleted_requests_can_filter_by_provider_and_environment(self):
        provider = PaymentProviderFactory()
        matching = create_request(
            payment_provider=provider,
            environment="TEST",
        )
        create_request(
            payment_provider=provider,
            environment="LIVE",
        )
        create_request(environment="TEST")

        result = get_uncompleted_payment_provider_api_requests(
            payment_provider_id=provider.pk,
            environment="TEST",
        )

        assert list(result) == [matching]

    def test_get_uncompleted_requests_accepts_string_ordering(self):
        first = create_request(reference="request-a")
        second = create_request(reference="request-b")

        result = list(
            get_uncompleted_payment_provider_api_requests(
                ordering="reference"
            )
        )

        assert result.index(first) < result.index(second)

    def test_get_uncompleted_requests_accepts_multiple_ordering_fields(self):
        first = create_request(reference="request-a")
        second = create_request(reference="request-b")

        result = list(
            get_uncompleted_payment_provider_api_requests(
                ordering=["reference", "-created_at"]
            )
        )

        assert result.index(first) < result.index(second)


class TestPaymentProviderAPIRequestCounts:
    def test_get_request_count_returns_total_matching_count(self):
        provider = PaymentProviderFactory()
        create_request(payment_provider=provider)
        create_request(payment_provider=provider)
        create_request()

        result = get_payment_provider_api_request_count(
            payment_provider_id=provider.pk
        )

        assert result == 2

    def test_get_request_count_combines_filters(self):
        provider = PaymentProviderFactory()
        create_request(
            payment_provider=provider,
            environment="TEST",
            status=PaymentProviderAPIRequest.Status.PENDING,
        )
        create_request(
            payment_provider=provider,
            environment="LIVE",
            status=PaymentProviderAPIRequest.Status.PENDING,
        )
        create_request(
            payment_provider=provider,
            environment="TEST",
            status=PaymentProviderAPIRequest.Status.FAILED,
        )

        result = get_payment_provider_api_request_count(
            payment_provider_id=provider.pk,
            status=PaymentProviderAPIRequest.Status.PENDING,
            environment="TEST",
        )

        assert result == 1

    def test_get_request_count_returns_zero_when_no_records_match(self):
        result = get_payment_provider_api_request_count(
            payment_provider_id="00000000-0000-0000-0000-000000000000"
        )

        assert result == 0

    def test_get_request_count_by_status_groups_all_statuses(self):
        create_request(status=PaymentProviderAPIRequest.Status.PENDING)
        create_request(status=PaymentProviderAPIRequest.Status.PENDING)
        create_request(status=PaymentProviderAPIRequest.Status.PROCESSING)
        create_request(
            status=PaymentProviderAPIRequest.Status.FAILED,
            completed_at=timezone.now(),
        )

        result = get_payment_provider_api_request_count_by_status()

        assert result == {
            PaymentProviderAPIRequest.Status.PENDING: 2,
            PaymentProviderAPIRequest.Status.PROCESSING: 1,
            PaymentProviderAPIRequest.Status.FAILED: 1,
        }

    def test_get_request_count_by_status_filters_by_provider(self):
        provider = PaymentProviderFactory()
        create_request(
            payment_provider=provider,
            status=PaymentProviderAPIRequest.Status.PENDING,
        )
        create_request(
            payment_provider=provider,
            status=PaymentProviderAPIRequest.Status.FAILED,
            completed_at=timezone.now(),
        )
        create_request(
            status=PaymentProviderAPIRequest.Status.PENDING
        )

        result = get_payment_provider_api_request_count_by_status(
            payment_provider_id=provider.pk
        )

        assert result == {
            PaymentProviderAPIRequest.Status.PENDING: 1,
            PaymentProviderAPIRequest.Status.FAILED: 1,
        }

    def test_get_request_count_by_status_filters_by_environment(self):
        provider = PaymentProviderFactory()
        create_request(
            payment_provider=provider,
            environment="TEST",
            status=PaymentProviderAPIRequest.Status.PENDING,
        )
        create_request(
            payment_provider=provider,
            environment="LIVE",
            status=PaymentProviderAPIRequest.Status.FAILED,
            completed_at=timezone.now(),
        )

        result = get_payment_provider_api_request_count_by_status(
            payment_provider_id=provider.pk,
            environment="TEST",
        )

        assert result == {
            PaymentProviderAPIRequest.Status.PENDING: 1,
        }

    def test_get_retryable_request_count(self):
        provider = PaymentProviderFactory()
        create_request(
            payment_provider=provider,
            status=PaymentProviderAPIRequest.Status.FAILED,
            retryable=True,
        )
        create_request(
            payment_provider=provider,
            status=PaymentProviderAPIRequest.Status.TIMEOUT,
            retryable=True,
        )
        create_request(
            payment_provider=provider,
            status=PaymentProviderAPIRequest.Status.FAILED,
            retryable=False,
        )

        result = get_retryable_payment_provider_api_request_count(
            payment_provider_id=provider.pk
        )

        assert result == 2

    def test_get_retryable_request_count_can_filter_by_environment(self):
        provider = PaymentProviderFactory()
        create_request(
            payment_provider=provider,
            environment="TEST",
            status=PaymentProviderAPIRequest.Status.FAILED,
            retryable=True,
        )
        create_request(
            payment_provider=provider,
            environment="LIVE",
            status=PaymentProviderAPIRequest.Status.TIMEOUT,
            retryable=True,
        )

        result = get_retryable_payment_provider_api_request_count(
            payment_provider_id=provider.pk,
            environment="TEST",
        )

        assert result == 1


class TestPaymentProviderAPIRequestSelectorQueryOptimization:
    def test_list_query_does_not_issue_extra_queries_for_related_provider(
        self,
        api_request,
    ):
        with CaptureQueriesContext(connection) as queries:
            result = list(
                get_payment_provider_api_requests(
                    payment_provider_id=api_request.payment_provider_id
                )
            )
            provider_names = [
                request.payment_provider.name for request in result
            ]

        assert provider_names
        assert len(queries) == 1

    def test_list_query_does_not_issue_extra_queries_for_related_endpoint(self):
        api_request = create_request()

        if api_request.api_endpoint is None:
            pytest.skip("The request factory does not configure an API endpoint.")

        with CaptureQueriesContext(connection) as queries:
            result = list(
                get_payment_provider_api_requests(
                    api_endpoint_id=api_request.api_endpoint_id
                )
            )
            endpoint_names = [
                request.api_endpoint.name for request in result
            ]

        assert endpoint_names
        assert len(queries) == 1

    def test_grouped_count_uses_aggregation(self):
        create_request()
        create_request()

        with CaptureQueriesContext(connection) as queries:
            result = get_payment_provider_api_request_count_by_status()

        assert result
        assert len(queries) == 1