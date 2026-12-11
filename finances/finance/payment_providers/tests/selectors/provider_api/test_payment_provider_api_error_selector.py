Pythonfrom datetime import timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from core.finance.payment_providers.models.provider_api.payment_provider_api_error import (
    PaymentProviderAPIError,
)
from core.finance.payment_providers.selectors.provider_api.payment_provider_api_error_selector import (
    get_open_payment_provider_api_error_count,
    get_open_payment_provider_api_errors,
    get_payment_provider_api_error_by_code,
    get_payment_provider_api_error_by_id,
    get_payment_provider_api_error_count,
    get_payment_provider_api_error_queryset,
    get_payment_provider_api_errors,
    get_payment_provider_api_errors_for_provider,
    get_payment_provider_api_errors_for_request,
    get_retryable_payment_provider_api_error_count,
    get_retryable_payment_provider_api_errors,
    get_unresolved_payment_provider_api_errors,
)
from core.finance.payment_providers.tests.factories.payment_provider_api_error_factory import (
    PaymentProviderAPIErrorFactory,
)


pytestmark = pytest.mark.django_db


class TestGetPaymentProviderAPIErrorQueryset:
    def test_returns_payment_provider_api_error_queryset(self):
        queryset = get_payment_provider_api_error_queryset()

        assert queryset.model is PaymentProviderAPIError

    def test_queryset_eagerly_loads_related_request_and_provider(self):
        error = PaymentProviderAPIErrorFactory()

        queryset = get_payment_provider_api_error_queryset().filter(
            pk=error.pk
        )

        with CaptureQueriesContext(connection) as queries:
            result = queryset.get()
            request_reference = result.api_request.reference
            provider_name = result.api_request.payment_provider.name

        assert request_reference
        assert provider_name
        assert len(queries) == 1

    def test_queryset_eagerly_loads_related_endpoint(self):
        error = PaymentProviderAPIErrorFactory()

        queryset = get_payment_provider_api_error_queryset().filter(
            pk=error.pk
        )

        with CaptureQueriesContext(connection) as queries:
            result = queryset.get()
            endpoint = result.api_request.api_endpoint

            if endpoint is not None:
                endpoint_name = endpoint.name
                assert endpoint_name

        assert len(queries) == 1


class TestGetPaymentProviderAPIErrors:
    def test_returns_all_errors_without_filters(self):
        first = PaymentProviderAPIErrorFactory()
        second = PaymentProviderAPIErrorFactory()

        results = get_payment_provider_api_errors()

        assert first in results
        assert second in results

    def test_filters_by_api_request_id(self):
        first = PaymentProviderAPIErrorFactory()
        second = PaymentProviderAPIErrorFactory()

        results = get_payment_provider_api_errors(
            api_request_id=first.api_request_id
        )

        assert first in results
        assert second not in results

    def test_filters_by_payment_provider_id(self):
        first = PaymentProviderAPIErrorFactory()
        second = PaymentProviderAPIErrorFactory()

        results = get_payment_provider_api_errors(
            payment_provider_id=(
                first.api_request.payment_provider_id
            )
        )

        assert first in results
        assert second not in results

    def test_filters_by_api_endpoint_id(self):
        error = PaymentProviderAPIErrorFactory()

        if error.api_request.api_endpoint_id is None:
            pytest.skip("The request factory did not assign an API endpoint.")

        results = get_payment_provider_api_errors(
            api_endpoint_id=error.api_request.api_endpoint_id
        )

        assert error in results

    def test_filters_by_category(self):
        matching = PaymentProviderAPIErrorFactory(
            category=PaymentProviderAPIError.Category.NETWORK
        )
        PaymentProviderAPIErrorFactory(
            category=PaymentProviderAPIError.Category.VALIDATION
        )

        results = get_payment_provider_api_errors(
            category=PaymentProviderAPIError.Category.NETWORK
        )

        assert list(results) == [matching]

    def test_filters_by_severity(self):
        matching = PaymentProviderAPIErrorFactory(
            severity=PaymentProviderAPIError.Severity.CRITICAL
        )
        PaymentProviderAPIErrorFactory(
            severity=PaymentProviderAPIError.Severity.WARNING
        )

        results = get_payment_provider_api_errors(
            severity=PaymentProviderAPIError.Severity.CRITICAL
        )

        assert list(results) == [matching]

    def test_filters_by_resolution_status(self):
        matching = PaymentProviderAPIErrorFactory(
            resolution_status=PaymentProviderAPIError.ResolutionStatus.OPEN
        )
        PaymentProviderAPIErrorFactory(resolved=True)

        results = get_payment_provider_api_errors(
            resolution_status=PaymentProviderAPIError.ResolutionStatus.OPEN
        )

        assert list(results) == [matching]

    def test_filters_by_retryable_true(self):
        matching = PaymentProviderAPIErrorFactory(retryable=True)
        PaymentProviderAPIErrorFactory(retryable=False)

        results = get_payment_provider_api_errors(retryable=True)

        assert list(results) == [matching]

    def test_filters_by_retryable_false(self):
        matching = PaymentProviderAPIErrorFactory(retryable=False)
        PaymentProviderAPIErrorFactory(retryable=True)

        results = get_payment_provider_api_errors(retryable=False)

        assert list(results) == [matching]

    def test_filters_by_http_status_code(self):
        matching = PaymentProviderAPIErrorFactory(http_status_code=429)
        PaymentProviderAPIErrorFactory(http_status_code=500)

        results = get_payment_provider_api_errors(http_status_code=429)

        assert list(results) == [matching]

    def test_filters_by_minimum_http_status_code(self):
        lower = PaymentProviderAPIErrorFactory(http_status_code=400)
        matching = PaymentProviderAPIErrorFactory(http_status_code=500)
        higher = PaymentProviderAPIErrorFactory(http_status_code=503)

        results = get_payment_provider_api_errors(
            http_status_code_min=500
        )

        assert lower not in results
        assert matching in results
        assert higher in results

    def test_filters_by_maximum_http_status_code(self):
        matching = PaymentProviderAPIErrorFactory(http_status_code=404)
        higher = PaymentProviderAPIErrorFactory(http_status_code=500)

        results = get_payment_provider_api_errors(
            http_status_code_max=499
        )

        assert matching in results
        assert higher not in results

    def test_filters_by_error_code_case_insensitively(self):
        matching = PaymentProviderAPIErrorFactory(code="PROVIDER_DECLINED")
        PaymentProviderAPIErrorFactory(code="NETWORK_FAILURE")

        results = get_payment_provider_api_errors(
            code="provider_declined"
        )

        assert list(results) == [matching]

    def test_filters_by_provider_error_code_case_insensitively(self):
        matching = PaymentProviderAPIErrorFactory(
            provider_error_code="CARD_DECLINED"
        )
        PaymentProviderAPIErrorFactory(
            provider_error_code="INSUFFICIENT_FUNDS"
        )

        results = get_payment_provider_api_errors(
            provider_error_code="card_declined"
        )

        assert list(results) == [matching]

    def test_search_matches_error_code(self):
        matching = PaymentProviderAPIErrorFactory(
            code="UNIQUE_SEARCH_CODE"
        )
        PaymentProviderAPIErrorFactory(code="OTHER_ERROR")

        results = get_payment_provider_api_errors(
            search="unique_search_code"
        )

        assert matching in results

    def test_search_matches_error_message(self):
        matching = PaymentProviderAPIErrorFactory(
            message="Distinctive provider response message."
        )
        PaymentProviderAPIErrorFactory(
            message="A different failure occurred."
        )

        results = get_payment_provider_api_errors(
            search="Distinctive provider response"
        )

        assert matching in results

    def test_search_matches_provider_error_code(self):
        matching = PaymentProviderAPIErrorFactory(
            provider_error_code="SPECIAL_PROVIDER_CODE"
        )
        PaymentProviderAPIErrorFactory(
            provider_error_code="OTHER_CODE"
        )

        results = get_payment_provider_api_errors(
            search="SPECIAL_PROVIDER_CODE"
        )

        assert matching in results

    def test_search_matches_provider_error_message(self):
        matching = PaymentProviderAPIErrorFactory(
            provider_error_message="Distinctive upstream failure detail."
        )
        PaymentProviderAPIErrorFactory(
            provider_error_message="Another provider message."
        )

        results = get_payment_provider_api_errors(
            search="upstream failure detail"
        )

        assert matching in results

    def test_search_matches_resolution_note(self):
        matching = PaymentProviderAPIErrorFactory(
            resolution_note="Distinctive operations resolution note."
        )
        PaymentProviderAPIErrorFactory(
            resolution_note="Unrelated note."
        )

        results = get_payment_provider_api_errors(
            search="operations resolution note"
        )

        assert matching in results

    def test_search_matches_request_reference(self):
        matching = PaymentProviderAPIErrorFactory()
        PaymentProviderAPIErrorFactory()

        results = get_payment_provider_api_errors(
            search=matching.api_request.reference
        )

        assert matching in results

    def test_search_matches_request_external_reference(self):
        error = PaymentProviderAPIErrorFactory()
        request = error.api_request
        request.external_reference = "EXTERNAL-SEARCH-REFERENCE"
        request.save(update_fields=["external_reference"])

        results = get_payment_provider_api_errors(
            search="EXTERNAL-SEARCH-REFERENCE"
        )

        assert error in results

    def test_search_matches_request_correlation_id(self):
        error = PaymentProviderAPIErrorFactory()
        request = error.api_request
        request.correlation_id = "CORRELATION-SEARCH-REFERENCE"
        request.save(update_fields=["correlation_id"])

        results = get_payment_provider_api_errors(
            search="CORRELATION-SEARCH-REFERENCE"
        )

        assert error in results

    def test_blank_search_does_not_filter_results(self):
        first = PaymentProviderAPIErrorFactory()
        second = PaymentProviderAPIErrorFactory()

        results = get_payment_provider_api_errors(search="   ")

        assert first in results
        assert second in results

    def test_filters_by_first_occurred_from(self):
        now = timezone.now()
        older = PaymentProviderAPIErrorFactory(
            first_occurred_at=now - timedelta(days=2),
            last_occurred_at=now - timedelta(days=2),
        )
        matching = PaymentProviderAPIErrorFactory(
            first_occurred_at=now,
            last_occurred_at=now,
        )

        results = get_payment_provider_api_errors(
            first_occurred_from=now - timedelta(days=1)
        )

        assert older not in results
        assert matching in results

    def test_filters_by_first_occurred_to(self):
        now = timezone.now()
        matching = PaymentProviderAPIErrorFactory(
            first_occurred_at=now - timedelta(days=2),
            last_occurred_at=now - timedelta(days=2),
        )
        newer = PaymentProviderAPIErrorFactory(
            first_occurred_at=now,
            last_occurred_at=now,
        )

        results = get_payment_provider_api_errors(
            first_occurred_to=now - timedelta(days=1)
        )

        assert matching in results
        assert newer not in results

    def test_filters_by_last_occurred_from(self):
        now = timezone.now()
        older = PaymentProviderAPIErrorFactory(
            first_occurred_at=now - timedelta(days=2),
            last_occurred_at=now - timedelta(days=2),
        )
        matching = PaymentProviderAPIErrorFactory(
            first_occurred_at=now,
            last_occurred_at=now,
        )

        results = get_payment_provider_api_errors(
            last_occurred_from=now - timedelta(days=1)
        )

        assert older not in results
        assert matching in results

    def test_filters_by_last_occurred_to(self):
        now = timezone.now()
        matching = PaymentProviderAPIErrorFactory(
            first_occurred_at=now - timedelta(days=2),
            last_occurred_at=now - timedelta(days=2),
        )
        newer = PaymentProviderAPIErrorFactory(
            first_occurred_at=now,
            last_occurred_at=now,
        )

        results = get_payment_provider_api_errors(
            last_occurred_to=now - timedelta(days=1)
        )

        assert matching in results
        assert newer not in results

    def test_filters_by_resolved_from(self):
        now = timezone.now()
        matching = PaymentProviderAPIErrorFactory(
            resolved=True,
            resolved_at=now,
        )
        older = PaymentProviderAPIErrorFactory(
            resolved=True,
            resolved_at=now - timedelta(days=2),
        )

        results = get_payment_provider_api_errors(
            resolved_from=now - timedelta(days=1)
        )

        assert matching in results
        assert older not in results

    def test_filters_by_resolved_to(self):
        now = timezone.now()
        matching = PaymentProviderAPIErrorFactory(
            resolved=True,
            resolved_at=now - timedelta(days=2),
        )
        newer = PaymentProviderAPIErrorFactory(
            resolved=True,
            resolved_at=now,
        )

        results = get_payment_provider_api_errors(
            resolved_to=now - timedelta(days=1)
        )

        assert matching in results
        assert newer not in results

    def test_applies_multiple_filters_together(self):
        matching = PaymentProviderAPIErrorFactory(
            category=PaymentProviderAPIError.Category.NETWORK,
            severity=PaymentProviderAPIError.Severity.ERROR,
            retryable=True,
            http_status_code=503,
        )
        PaymentProviderAPIErrorFactory(
            category=PaymentProviderAPIError.Category.NETWORK,
            severity=PaymentProviderAPIError.Severity.WARNING,
            retryable=True,
            http_status_code=503,
        )
        PaymentProviderAPIErrorFactory(
            category=PaymentProviderAPIError.Category.NETWORK,
            severity=PaymentProviderAPIError.Severity.ERROR,
            retryable=False,
            http_status_code=503,
        )

        results = get_payment_provider_api_errors(
            category=PaymentProviderAPIError.Category.NETWORK,
            severity=PaymentProviderAPIError.Severity.ERROR,
            retryable=True,
            http_status_code=503,
        )

        assert list(results) == [matching]

    def test_default_ordering_is_latest_occurrence_first(self):
        now = timezone.now()
        older = PaymentProviderAPIErrorFactory(
            first_occurred_at=now - timedelta(hours=2),
            last_occurred_at=now - timedelta(hours=2),
        )
        newer = PaymentProviderAPIErrorFactory(
            first_occurred_at=now - timedelta(hours=1),
            last_occurred_at=now - timedelta(hours=1),
        )

        results = list(get_payment_provider_api_errors())

        assert results.index(newer) < results.index(older)

    def test_supports_ascending_ordering(self):
        first = PaymentProviderAPIErrorFactory(code="AAA_ERROR")
        second = PaymentProviderAPIErrorFactory(code="ZZZ_ERROR")

        results = list(
            get_payment_provider_api_errors(ordering="code")
        )

        assert results.index(first) < results.index(second)

    def test_supports_multiple_ordering_fields(self):
        first = PaymentProviderAPIErrorFactory(
            category=PaymentProviderAPIError.Category.NETWORK,
            code="FIRST_ERROR",
        )
        second = PaymentProviderAPIErrorFactory(
            category=PaymentProviderAPIError.Category.VALIDATION,
            code="SECOND_ERROR",
        )

        results = list(
            get_payment_provider_api_errors(
                ordering=["category", "code"]
            )
        )

        assert results.index(second) < results.index(first)

    def test_ignores_invalid_ordering_fields(self):
        first = PaymentProviderAPIErrorFactory()
        second = PaymentProviderAPIErrorFactory()

        results = list(
            get_payment_provider_api_errors(
                ordering="api_request__payment_provider__name"
            )
        )

        assert set(results) >= {first, second}

    def test_uses_default_ordering_when_all_requested_fields_are_invalid(self):
        now = timezone.now()
        older = PaymentProviderAPIErrorFactory(
            first_occurred_at=now - timedelta(hours=2),
            last_occurred_at=now - timedelta(hours=2),
        )
        newer = PaymentProviderAPIErrorFactory(
            first_occurred_at=now - timedelta(hours=1),
            last_occurred_at=now - timedelta(hours=1),
        )

        results = list(
            get_payment_provider_api_errors(
                ordering=["api_request__reference"]
            )
        )

        assert results.index(newer) < results.index(older)

    def test_accepts_empty_ordering_list(self):
        error = PaymentProviderAPIErrorFactory()

        results = get_payment_provider_api_errors(ordering=[])

        assert error in results


class TestPaymentProviderAPIErrorLookupSelectors:
    def test_get_by_id_returns_matching_error(self):
        error = PaymentProviderAPIErrorFactory()

        result = get_payment_provider_api_error_by_id(error.pk)

        assert result == error

    def test_get_by_id_returns_none_for_unknown_id(self):
        error = PaymentProviderAPIErrorFactory()

        result = get_payment_provider_api_error_by_id(
            "00000000-0000-0000-0000-000000000000"
        )

        assert result is None
        assert error.pk is not None

    def test_get_by_id_returns_none_for_none(self):
        assert get_payment_provider_api_error_by_id(None) is None

    def test_get_by_code_returns_matching_error(self):
        error = PaymentProviderAPIErrorFactory(
            code="UNIQUE_LOOKUP_ERROR"
        )

        result = get_payment_provider_api_error_by_code(
            "UNIQUE_LOOKUP_ERROR"
        )

        assert result == error

    def test_get_by_code_is_case_insensitive(self):
        error = PaymentProviderAPIErrorFactory(
            code="UNIQUE_LOOKUP_ERROR"
        )

        result = get_payment_provider_api_error_by_code(
            "unique_lookup_error"
        )

        assert result == error

    def test_get_by_code_returns_none_for_unknown_code(self):
        assert (
            get_payment_provider_api_error_by_code("DOES_NOT_EXIST")
            is None
        )

    def test_get_by_code_returns_none_for_empty_code(self):
        assert get_payment_provider_api_error_by_code("") is None
        assert get_payment_provider_api_error_by_code(None) is None


class TestPaymentProviderAPIErrorRelationshipSelectors:
    def test_get_errors_for_request_returns_only_matching_request_errors(self):
        first = PaymentProviderAPIErrorFactory()
        second = PaymentProviderAPIErrorFactory(
            api_request=first.api_request
        )
        unrelated = PaymentProviderAPIErrorFactory()

        results = get_payment_provider_api_errors_for_request(
            first.api_request_id
        )

        assert first in results
        assert second in results
        assert unrelated not in results

    def test_get_errors_for_request_applies_additional_filters(self):
        matching = PaymentProviderAPIErrorFactory(
            category=PaymentProviderAPIError.Category.NETWORK,
            api_request=PaymentProviderAPIErrorFactory().api_request,
        )
        PaymentProviderAPIErrorFactory(
            category=PaymentProviderAPIError.Category.VALIDATION,
            api_request=matching.api_request,
        )

        results = get_payment_provider_api_errors_for_request(
            matching.api_request_id,
            category=PaymentProviderAPIError.Category.NETWORK,
        )

        assert list(results) == [matching]

    def test_get_errors_for_provider_returns_only_provider_errors(self):
        first = PaymentProviderAPIErrorFactory()
        second = PaymentProviderAPIErrorFactory(
            api_request=PaymentProviderAPIErrorFactory(
                api_request__payment_provider=first.api_request.payment_provider
            ).api_request
        )
        unrelated = PaymentProviderAPIErrorFactory()

        results = get_payment_provider_api_errors_for_provider(
            first.api_request.payment_provider_id
        )

        assert first in results
        assert second in results
        assert unrelated not in results

    def test_get_errors_for_provider_applies_additional_filters(self):
        matching = PaymentProviderAPIErrorFactory(
            category=PaymentProviderAPIError.Category.NETWORK
        )
        PaymentProviderAPIErrorFactory(
            api_request=matching.api_request,
            category=PaymentProviderAPIError.Category.VALIDATION,
        )

        results = get_payment_provider_api_errors_for_provider(
            matching.api_request.payment_provider_id,
            category=PaymentProviderAPIError.Category.NETWORK,
        )

        assert list(results) == [matching]


class TestPaymentProviderAPIErrorStatusSelectors:
    def test_get_open_errors_returns_only_open_errors(self):
        matching = PaymentProviderAPIErrorFactory(
            resolution_status=PaymentProviderAPIError.ResolutionStatus.OPEN
        )
        PaymentProviderAPIErrorFactory(
            resolution_status=(
                PaymentProviderAPIError.ResolutionStatus.RETRY_SCHEDULED
            )
        )
        PaymentProviderAPIErrorFactory(resolved=True)

        results = get_open_payment_provider_api_errors()

        assert list(results) == [matching]

    def test_get_open_errors_can_filter_by_provider(self):
        matching = PaymentProviderAPIErrorFactory()
        unrelated = PaymentProviderAPIErrorFactory()

        results = get_open_payment_provider_api_errors(
            payment_provider_id=matching.api_request.payment_provider_id
        )

        assert matching in results
        assert unrelated not in results

    def test_get_open_errors_can_filter_by_category_and_severity(self):
        matching = PaymentProviderAPIErrorFactory(
            category=PaymentProviderAPIError.Category.NETWORK,
            severity=PaymentProviderAPIError.Severity.CRITICAL,
        )
        PaymentProviderAPIErrorFactory(
            category=PaymentProviderAPIError.Category.NETWORK,
            severity=PaymentProviderAPIError.Severity.WARNING,
        )

        results = get_open_payment_provider_api_errors(
            category=PaymentProviderAPIError.Category.NETWORK,
            severity=PaymentProviderAPIError.Severity.CRITICAL,
        )

        assert list(results) == [matching]

    def test_get_retryable_errors_returns_only_retryable_errors(self):
        matching = PaymentProviderAPIErrorFactory(retryable=True)
        PaymentProviderAPIErrorFactory(retryable=False)

        results = get_retryable_payment_provider_api_errors()

        assert list(results) == [matching]

    def test_get_retryable_errors_can_filter_by_provider(self):
        matching = PaymentProviderAPIErrorFactory(retryable=True)
        unrelated = PaymentProviderAPIErrorFactory(retryable=True)

        results = get_retryable_payment_provider_api_errors(
            payment_provider_id=matching.api_request.payment_provider_id
        )

        assert matching in results
        assert unrelated not in results

    def test_get_retryable_errors_can_filter_by_resolution_status(self):
        matching = PaymentProviderAPIErrorFactory(
            retryable=True,
            retry_scheduled=True,
        )
        PaymentProviderAPIErrorFactory(
            retryable=True,
            resolution_status=PaymentProviderAPIError.ResolutionStatus.OPEN,
        )

        results = get_retryable_payment_provider_api_errors(
            resolution_status=(
                PaymentProviderAPIError.ResolutionStatus.RETRY_SCHEDULED
            )
        )

        assert list(results) == [matching]

    def test_get_unresolved_errors_excludes_resolved_and_ignored(self):
        open_error = PaymentProviderAPIErrorFactory()
        retry_scheduled = PaymentProviderAPIErrorFactory(
            retry_scheduled=True
        )
        retrying = PaymentProviderAPIErrorFactory(retrying=True)
        PaymentProviderAPIErrorFactory(resolved=True)
        PaymentProviderAPIErrorFactory(ignored=True)

        results = get_unresolved_payment_provider_api_errors()

        assert open_error in results
        assert retry_scheduled in results
        assert retrying in results
        assert all(
            error.resolution_status
            not in {
                PaymentProviderAPIError.ResolutionStatus.RESOLVED,
                PaymentProviderAPIError.ResolutionStatus.IGNORED,
            }
            for error in results
        )

    def test_get_unresolved_errors_applies_provider_filter(self):
        matching = PaymentProviderAPIErrorFactory()
        unrelated = PaymentProviderAPIErrorFactory()

        results = get_unresolved_payment_provider_api_errors(
            payment_provider_id=matching.api_request.payment_provider_id
        )

        assert matching in results
        assert unrelated not in results

    def test_get_unresolved_errors_applies_category_filter(self):
        matching = PaymentProviderAPIErrorFactory(
            category=PaymentProviderAPIError.Category.NETWORK
        )
        PaymentProviderAPIErrorFactory(
            category=PaymentProviderAPIError.Category.VALIDATION
        )

        results = get_unresolved_payment_provider_api_errors(
            category=PaymentProviderAPIError.Category.NETWORK
        )

        assert list(results) == [matching]

    def test_get_unresolved_errors_applies_severity_filter(self):
        matching = PaymentProviderAPIErrorFactory(
            severity=PaymentProviderAPIError.Severity.CRITICAL
        )
        PaymentProviderAPIErrorFactory(
            severity=PaymentProviderAPIError.Severity.WARNING
        )

        results = get_unresolved_payment_provider_api_errors(
            severity=PaymentProviderAPIError.Severity.CRITICAL
        )

        assert list(results) == [matching]

    def test_get_unresolved_errors_applies_retryable_filter(self):
        matching = PaymentProviderAPIErrorFactory(retryable=True)
        PaymentProviderAPIErrorFactory(retryable=False)

        results = get_unresolved_payment_provider_api_errors(
            retryable=True
        )

        assert list(results) == [matching]


class TestPaymentProviderAPIErrorCountSelectors:
    def test_get_error_count_returns_total_matching_errors(self):
        first = PaymentProviderAPIErrorFactory()
        second = PaymentProviderAPIErrorFactory(
            api_request=first.api_request
        )
        PaymentProviderAPIErrorFactory()

        count = get_payment_provider_api_error_count(
            api_request_id=first.api_request_id
        )

        assert count == 2
        assert second.api_request_id == first.api_request_id

    def test_get_error_count_applies_all_supported_filters(self):
        matching = PaymentProviderAPIErrorFactory(
            category=PaymentProviderAPIError.Category.NETWORK,
            severity=PaymentProviderAPIError.Severity.ERROR,
            retryable=True,
            resolution_status=PaymentProviderAPIError.ResolutionStatus.OPEN,
        )
        PaymentProviderAPIErrorFactory(
            category=PaymentProviderAPIError.Category.VALIDATION,
            severity=PaymentProviderAPIError.Severity.ERROR,
            retryable=True,
        )
        PaymentProviderAPIErrorFactory(
            category=PaymentProviderAPIError.Category.NETWORK,
            severity=PaymentProviderAPIError.Severity.WARNING,
            retryable=True,
        )

        count = get_payment_provider_api_error_count(
            api_request_id=matching.api_request_id,
            payment_provider_id=matching.api_request.payment_provider_id,
            category=PaymentProviderAPIError.Category.NETWORK,
            severity=PaymentProviderAPIError.Severity.ERROR,
            resolution_status=PaymentProviderAPIError.ResolutionStatus.OPEN,
            retryable=True,
        )

        assert count == 1

    def test_get_open_error_count_returns_open_error_count(self):
        matching = PaymentProviderAPIErrorFactory()
        PaymentProviderAPIErrorFactory()
        PaymentProviderAPIErrorFactory(resolved=True)

        count = get_open_payment_provider_api_error_count()

        assert count == 2
        assert matching.resolution_status == (
            PaymentProviderAPIError.ResolutionStatus.OPEN
        )

    def test_get_open_error_count_can_filter_by_provider(self):
        matching = PaymentProviderAPIErrorFactory()
        PaymentProviderAPIErrorFactory(
            api_request=PaymentProviderAPIErrorFactory().api_request
        )

        count = get_open_payment_provider_api_error_count(
            payment_provider_id=matching.api_request.payment_provider_id
        )

        assert count == 1

    def test_get_retryable_error_count_returns_retryable_count(self):
        PaymentProviderAPIErrorFactory(retryable=True)
        PaymentProviderAPIErrorFactory(retryable=True)
        PaymentProviderAPIErrorFactory(retryable=False)

        assert get_retryable_payment_provider_api_error_count() == 2

    def test_get_retryable_error_count_can_filter_by_provider(self):
        matching = PaymentProviderAPIErrorFactory(retryable=True)
        PaymentProviderAPIErrorFactory(retryable=True)

        count = get_retryable_payment_provider_api_error_count(
            payment_provider_id=matching.api_request.payment_provider_id
        )

        assert count == 1


class TestPaymentProviderAPIErrorSelectorEdgeCases:
    def test_empty_database_returns_empty_queryset(self):
        assert list(get_payment_provider_api_errors()) == []

    def test_empty_database_count_is_zero(self):
        assert get_payment_provider_api_error_count() == 0

    def test_none_relationship_filters_are_ignored(self):
        error = PaymentProviderAPIErrorFactory()

        results = get_payment_provider_api_errors(
            api_request_id=None,
            payment_provider_id=None,
            api_endpoint_id=None,
        )

        assert error in results

    def test_combined_date_ranges_return_intersection(self):
        now = timezone.now()
        matching = PaymentProviderAPIErrorFactory(
            first_occurred_at=now - timedelta(hours=2),
            last_occurred_at=now - timedelta(hours=1),
        )
        outside = PaymentProviderAPIErrorFactory(
            first_occurred_at=now - timedelta(days=3),
            last_occurred_at=now - timedelta(days=3),
        )

        results = get_payment_provider_api_errors(
            first_occurred_from=now - timedelta(days=1),
            last_occurred_to=now,
        )

        assert matching in results
        assert outside not in results

    def test_selector_returns_queryset_without_evaluating_it(self):
        PaymentProviderAPIErrorFactory()

        queryset = get_payment_provider_api_errors()

        assert hasattr(queryset, "filter")
        assert hasattr(queryset, "count")