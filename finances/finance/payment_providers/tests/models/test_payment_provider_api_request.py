from datetime import timedelta
from uuid import UUID

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_api.payment_provider_api_request import (
    PaymentProviderAPIRequest,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_api_endpoint_factory import (
    PaymentProviderAPIEndpointFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_api_request_factory import (
    PaymentProviderAPIRequestFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderAPIRequestFactory:
    def test_factory_creates_valid_request(self):
        request = PaymentProviderAPIRequestFactory()

        assert request.pk is not None
        assert request.payment_provider_id is not None
        assert request.reference
        assert request.environment == "TEST"
        assert request.http_method == PaymentProviderAPIRequest.HTTPMethod.POST
        assert request.status == PaymentProviderAPIRequest.Status.PENDING

    def test_factory_creates_unique_references(self):
        first = PaymentProviderAPIRequestFactory()
        second = PaymentProviderAPIRequestFactory()

        assert first.reference != second.reference

    def test_factory_creates_independent_json_fields(self):
        first = PaymentProviderAPIRequestFactory()
        second = PaymentProviderAPIRequestFactory()

        first.request_headers["X-Test"] = "first"
        first.request_query_params["page"] = 2
        first.metadata["source"] = "first"

        assert "X-Test" not in second.request_headers
        assert "page" not in second.request_query_params
        assert "source" not in second.metadata

    def test_factory_processing_trait(self):
        request = PaymentProviderAPIRequestFactory(processing=True)

        assert request.status == PaymentProviderAPIRequest.Status.PROCESSING
        assert request.started_at is not None
        assert request.completed_at is None

    @pytest.mark.parametrize(
        ("trait", "status"),
        [
            ("succeeded", PaymentProviderAPIRequest.Status.SUCCEEDED),
            ("failed", PaymentProviderAPIRequest.Status.FAILED),
            ("timed_out", PaymentProviderAPIRequest.Status.TIMEOUT),
            ("cancelled", PaymentProviderAPIRequest.Status.CANCELLED),
        ],
    )
    def test_factory_terminal_status_traits(self, trait, status):
        request = PaymentProviderAPIRequestFactory(**{trait: True})

        assert request.status == status
        assert request.started_at is not None
        assert request.completed_at is not None
        assert request.completed_at >= request.started_at

    def test_factory_live_trait(self):
        request = PaymentProviderAPIRequestFactory(live=True)

        assert request.environment == "LIVE"

    @pytest.mark.parametrize(
        ("trait", "method"),
        [
            ("get", PaymentProviderAPIRequest.HTTPMethod.GET),
            ("post", PaymentProviderAPIRequest.HTTPMethod.POST),
            ("put", PaymentProviderAPIRequest.HTTPMethod.PUT),
            ("patch", PaymentProviderAPIRequest.HTTPMethod.PATCH),
            ("delete", PaymentProviderAPIRequest.HTTPMethod.DELETE),
            ("head", PaymentProviderAPIRequest.HTTPMethod.HEAD),
            ("options", PaymentProviderAPIRequest.HTTPMethod.OPTIONS),
        ],
    )
    def test_factory_http_method_traits(self, trait, method):
        request = PaymentProviderAPIRequestFactory(**{trait: True})

        assert request.http_method == method

    def test_factory_retryable_trait(self):
        request = PaymentProviderAPIRequestFactory(retryable=True)

        assert request.retryable is True

    def test_factory_retried_trait(self):
        request = PaymentProviderAPIRequestFactory(retried=True)

        assert request.retryable is True
        assert request.retry_count == 1
        assert request.attempt_number == 2

    def test_factory_with_endpoint_trait(self):
        request = PaymentProviderAPIRequestFactory(with_endpoint=True)

        assert request.api_endpoint is not None
        assert request.api_endpoint.payment_provider_id == (
            request.payment_provider_id
        )
        assert request.api_endpoint.environment == request.environment
        assert request.api_endpoint.http_method == request.http_method

    def test_factory_optional_reference_traits(self):
        request = PaymentProviderAPIRequestFactory(
            with_external_reference=True,
            with_idempotency_key=True,
        )

        assert request.external_reference
        assert request.idempotency_key

    def test_factory_payload_query_headers_and_metadata_traits(self):
        request = PaymentProviderAPIRequestFactory(
            with_payload=True,
            with_query_params=True,
            with_headers=True,
            with_metadata=True,
        )

        assert request.request_payload["transaction_reference"]
        assert request.request_query_params["page"] == 1
        assert request.request_headers["X-Request-Source"]
        assert request.metadata["source"] == "payment-service"


class TestPaymentProviderAPIRequestModel:
    def test_primary_key_is_uuid(self):
        request = PaymentProviderAPIRequestFactory()

        assert isinstance(request.pk, UUID)

    def test_payment_provider_relationship(self):
        request = PaymentProviderAPIRequestFactory()

        assert request.payment_provider.api_requests.filter(
            pk=request.pk
        ).exists()

    def test_api_endpoint_is_optional(self):
        request = PaymentProviderAPIRequestFactory(api_endpoint=None)

        assert request.api_endpoint is None
        assert request.api_endpoint_id is None

    def test_api_endpoint_relationship(self):
        request = PaymentProviderAPIRequestFactory(with_endpoint=True)

        assert request.api_endpoint.api_requests.filter(
            pk=request.pk
        ).exists()

    def test_string_representation(self):
        request = PaymentProviderAPIRequestFactory()

        assert str(request) == (
            f"{request.reference} - {request.payment_provider.name} "
            f"({request.status})"
        )

    def test_default_values(self):
        request = PaymentProviderAPIRequestFactory()

        assert request.http_method == PaymentProviderAPIRequest.HTTPMethod.POST
        assert request.status == PaymentProviderAPIRequest.Status.PENDING
        assert request.attempt_number == 1
        assert request.timeout_seconds == 30
        assert request.retryable is False
        assert request.retry_count == 0
        assert request.request_headers == {
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        assert request.request_query_params == {}
        assert request.metadata == {}

    def test_request_payload_can_be_null(self):
        request = PaymentProviderAPIRequestFactory(request_payload=None)

        assert request.request_payload is None

    def test_timestamps_are_created(self):
        request = PaymentProviderAPIRequestFactory()

        assert request.created_at is not None
        assert request.updated_at is not None

    def test_created_at_is_not_changed_by_update(self):
        request = PaymentProviderAPIRequestFactory()
        created_at = request.created_at

        request.status = PaymentProviderAPIRequest.Status.PROCESSING
        request.started_at = timezone.now()
        request.save()
        request.refresh_from_db()

        assert request.created_at == created_at

    def test_updated_at_changes_after_save(self):
        request = PaymentProviderAPIRequestFactory()
        original_updated_at = request.updated_at

        request.metadata = {"updated": True}
        request.save()
        request.refresh_from_db()

        assert request.updated_at >= original_updated_at

    def test_model_ordering_is_newest_first(self):
        older = PaymentProviderAPIRequestFactory()
        newer = PaymentProviderAPIRequestFactory()

        results = list(PaymentProviderAPIRequest.objects.all())

        assert results.index(newer) < results.index(older)

    def test_status_choices_are_complete(self):
        assert set(PaymentProviderAPIRequest.Status.values) == {
            "PENDING",
            "PROCESSING",
            "SUCCEEDED",
            "FAILED",
            "TIMEOUT",
            "CANCELLED",
        }

    def test_http_method_choices_are_complete(self):
        assert set(PaymentProviderAPIRequest.HTTPMethod.values) == {
            "GET",
            "POST",
            "PUT",
            "PATCH",
            "DELETE",
            "HEAD",
            "OPTIONS",
        }


class TestPaymentProviderAPIRequestNormalization:
    def test_strips_reference(self):
        request = PaymentProviderAPIRequestFactory.build(
            reference="  REQUEST-123  "
        )

        request.save()

        assert request.reference == "REQUEST-123"

    def test_strips_external_reference(self):
        request = PaymentProviderAPIRequestFactory(
            external_reference="  EXTERNAL-123  "
        )

        assert request.external_reference == "EXTERNAL-123"

    def test_strips_idempotency_key(self):
        request = PaymentProviderAPIRequestFactory(
            idempotency_key="  IDEMPOTENCY-123  "
        )

        assert request.idempotency_key == "IDEMPOTENCY-123"

    def test_strips_correlation_id(self):
        request = PaymentProviderAPIRequestFactory(
            correlation_id="  CORRELATION-123  "
        )

        assert request.correlation_id == "CORRELATION-123"

    def test_strips_request_url(self):
        request = PaymentProviderAPIRequestFactory(
            request_url="  https://api.example.com/request  "
        )

        assert request.request_url == "https://api.example.com/request"

    def test_normalizes_environment(self):
        request = PaymentProviderAPIRequestFactory.build(
            environment=" test "
        )

        request.save()

        assert request.environment == "TEST"

    def test_normalizes_http_method(self):
        request = PaymentProviderAPIRequestFactory.build(
            http_method=" get "
        )

        request.save()

        assert request.http_method == "GET"

    def test_normalizes_status(self):
        request = PaymentProviderAPIRequestFactory.build(
            status=" pending "
        )

        request.save()

        assert request.status == "PENDING"


class TestPaymentProviderAPIRequestValidation:
    def test_valid_request_passes_full_clean(self):
        request = PaymentProviderAPIRequestFactory.build()

        request.full_clean()

    def test_valid_terminal_request_passes_full_clean(self):
        request = PaymentProviderAPIRequestFactory.build(succeeded=True)

        request.full_clean()

    def test_rejects_whitespace_only_reference(self):
        request = PaymentProviderAPIRequestFactory.build(reference="   ")

        with pytest.raises(ValidationError) as exc_info:
            request.full_clean()

        assert "reference" in exc_info.value.message_dict

    def test_rejects_invalid_environment(self):
        request = PaymentProviderAPIRequestFactory.build(
            environment="STAGING"
        )

        with pytest.raises(ValidationError) as exc_info:
            request.full_clean()

        assert "environment" in exc_info.value.message_dict

    def test_rejects_invalid_http_method(self):
        request = PaymentProviderAPIRequestFactory.build(
            http_method="TRACE"
        )

        with pytest.raises(ValidationError) as exc_info:
            request.full_clean()

        assert "http_method" in exc_info.value.message_dict

    def test_rejects_invalid_status(self):
        request = PaymentProviderAPIRequestFactory.build(
            status="UNKNOWN"
        )

        with pytest.raises(ValidationError) as exc_info:
            request.full_clean()

        assert "status" in exc_info.value.message_dict

    def test_rejects_non_dictionary_request_headers(self):
        request = PaymentProviderAPIRequestFactory.build(
            request_headers=["invalid"]
        )

        with pytest.raises(ValidationError) as exc_info:
            request.full_clean()

        assert "request_headers" in exc_info.value.message_dict

    def test_rejects_non_dictionary_query_parameters(self):
        request = PaymentProviderAPIRequestFactory.build(
            request_query_params=["invalid"]
        )

        with pytest.raises(ValidationError) as exc_info:
            request.full_clean()

        assert "request_query_params" in exc_info.value.message_dict

    def test_rejects_non_dictionary_metadata(self):
        request = PaymentProviderAPIRequestFactory.build(
            metadata=["invalid"]
        )

        with pytest.raises(ValidationError) as exc_info:
            request.full_clean()

        assert "metadata" in exc_info.value.message_dict

    @pytest.mark.parametrize("timeout", [0, 301])
    def test_rejects_timeout_outside_range(self, timeout):
        request = PaymentProviderAPIRequestFactory.build(
            timeout_seconds=timeout
        )

        with pytest.raises(ValidationError) as exc_info:
            request.full_clean()

        assert "timeout_seconds" in exc_info.value.message_dict

    @pytest.mark.parametrize("attempt_number", [0, 101])
    def test_rejects_attempt_number_outside_range(self, attempt_number):
        request = PaymentProviderAPIRequestFactory.build(
            attempt_number=attempt_number
        )

        with pytest.raises(ValidationError) as exc_info:
            request.full_clean()

        assert "attempt_number" in exc_info.value.message_dict

    def test_rejects_retry_count_over_100(self):
        request = PaymentProviderAPIRequestFactory.build(
            retry_count=101
        )

        with pytest.raises(ValidationError) as exc_info:
            request.full_clean()

        assert "retry_count" in exc_info.value.message_dict

    def test_rejects_completion_before_start(self):
        started_at = timezone.now()
        request = PaymentProviderAPIRequestFactory.build(
            started_at=started_at,
            completed_at=started_at - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            request.full_clean()

        assert "completed_at" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "status",
        [
            PaymentProviderAPIRequest.Status.SUCCEEDED,
            PaymentProviderAPIRequest.Status.FAILED,
            PaymentProviderAPIRequest.Status.TIMEOUT,
            PaymentProviderAPIRequest.Status.CANCELLED,
        ],
    )
    def test_terminal_status_requires_completion_timestamp(self, status):
        request = PaymentProviderAPIRequestFactory.build(
            status=status,
            started_at=timezone.now(),
            completed_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            request.full_clean()

        assert "completed_at" in exc_info.value.message_dict

    def test_pending_request_can_have_no_execution_timestamps(self):
        request = PaymentProviderAPIRequestFactory.build(
            status=PaymentProviderAPIRequest.Status.PENDING,
            started_at=None,
            completed_at=None,
        )

        request.full_clean()

    def test_processing_request_can_have_start_timestamp_without_completion(self):
        request = PaymentProviderAPIRequestFactory.build(
            processing=True
        )

        request.full_clean()

    def test_rejects_endpoint_owned_by_another_provider(self):
        provider = PaymentProviderFactory()
        other_provider = PaymentProviderFactory()
        endpoint = PaymentProviderAPIEndpointFactory(
            payment_provider=other_provider,
            environment="TEST",
            http_method="POST",
        )
        request = PaymentProviderAPIRequestFactory.build(
            payment_provider=provider,
            api_endpoint=endpoint,
            environment="TEST",
            http_method="POST",
        )

        with pytest.raises(ValidationError) as exc_info:
            request.full_clean()

        assert "api_endpoint" in exc_info.value.message_dict

    def test_rejects_endpoint_environment_mismatch(self):
        endpoint = PaymentProviderAPIEndpointFactory(
            environment="TEST",
            http_method="POST",
        )
        request = PaymentProviderAPIRequestFactory.build(
            payment_provider=endpoint.payment_provider,
            api_endpoint=endpoint,
            environment="LIVE",
            http_method="POST",
        )

        with pytest.raises(ValidationError) as exc_info:
            request.full_clean()

        assert "environment" in exc_info.value.message_dict

    def test_rejects_endpoint_http_method_mismatch(self):
        endpoint = PaymentProviderAPIEndpointFactory(
            environment="TEST",
            http_method="GET",
        )
        request = PaymentProviderAPIRequestFactory.build(
            payment_provider=endpoint.payment_provider,
            api_endpoint=endpoint,
            environment="TEST",
            http_method="POST",
        )

        with pytest.raises(ValidationError) as exc_info:
            request.full_clean()

        assert "http_method" in exc_info.value.message_dict

    def test_rejects_unsupported_test_environment(self):
        provider = PaymentProviderFactory(live_only=True)
        request = PaymentProviderAPIRequestFactory.build(
            payment_provider=provider,
            environment="TEST",
        )

        with pytest.raises(ValidationError) as exc_info:
            request.full_clean()

        assert "environment" in exc_info.value.message_dict

    def test_rejects_unsupported_live_environment(self):
        provider = PaymentProviderFactory(test_only=True)
        request = PaymentProviderAPIRequestFactory.build(
            payment_provider=provider,
            environment="LIVE",
        )

        with pytest.raises(ValidationError) as exc_info:
            request.full_clean()

        assert "environment" in exc_info.value.message_dict


class TestPaymentProviderAPIRequestDatabaseConstraints:
    def test_reference_is_unique(self):
        request = PaymentProviderAPIRequestFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderAPIRequestFactory(
                    reference=request.reference
                )

    def test_attempt_number_check_constraint(self):
        request = PaymentProviderAPIRequestFactory.build(
            attempt_number=101
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                request.save()

    def test_timeout_check_constraint(self):
        request = PaymentProviderAPIRequestFactory.build(
            timeout_seconds=301
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                request.save()

    def test_retry_count_check_constraint(self):
        request = PaymentProviderAPIRequestFactory.build(
            retry_count=101
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                request.save()

    def test_completion_after_start_check_constraint(self):
        started_at = timezone.now()
        request = PaymentProviderAPIRequestFactory.build(
            started_at=started_at,
            completed_at=started_at - timedelta(seconds=1),
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                request.save()

    @pytest.mark.parametrize(
        "status",
        [
            PaymentProviderAPIRequest.Status.SUCCEEDED,
            PaymentProviderAPIRequest.Status.FAILED,
            PaymentProviderAPIRequest.Status.TIMEOUT,
            PaymentProviderAPIRequest.Status.CANCELLED,
        ],
    )
    def test_terminal_status_completion_check_constraint(self, status):
        request = PaymentProviderAPIRequestFactory.build(
            status=status,
            completed_at=None,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                request.save()


class TestPaymentProviderAPIRequestRelationships:
    def test_protects_payment_provider_from_deletion(self):
        request = PaymentProviderAPIRequestFactory()
        provider = request.payment_provider

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                provider.delete()

        assert PaymentProviderAPIRequest.objects.filter(
            pk=request.pk
        ).exists()

    def test_protects_endpoint_from_deletion(self):
        request = PaymentProviderAPIRequestFactory(with_endpoint=True)
        endpoint = request.api_endpoint

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                endpoint.delete()

        assert PaymentProviderAPIRequest.objects.filter(
            pk=request.pk
        ).exists()

    def test_multiple_requests_can_share_provider(self):
        first = PaymentProviderAPIRequestFactory()
        second = PaymentProviderAPIRequestFactory(
            payment_provider=first.payment_provider
        )

        assert first.payment_provider.api_requests.count() == 2
        assert second.payment_provider_id == first.payment_provider_id

    def test_multiple_requests_can_share_endpoint(self):
        endpoint = PaymentProviderAPIEndpointFactory()
        first = PaymentProviderAPIRequestFactory(
            payment_provider=endpoint.payment_provider,
            api_endpoint=endpoint,
            environment=endpoint.environment,
            http_method=endpoint.http_method,
        )
        second = PaymentProviderAPIRequestFactory(
            payment_provider=endpoint.payment_provider,
            api_endpoint=endpoint,
            environment=endpoint.environment,
            http_method=endpoint.http_method,
        )

        assert endpoint.api_requests.count() == 2
        assert first.api_endpoint_id == second.api_endpoint_id


class TestPaymentProviderAPIRequestPersistence:
    def test_save_normalizes_values(self):
        request = PaymentProviderAPIRequestFactory.build(
            reference="  REQUEST-REF  ",
            external_reference="  EXTERNAL-REF  ",
            idempotency_key="  IDEMPOTENCY  ",
            correlation_id="  CORRELATION  ",
            environment=" test ",
            http_method=" post ",
            status=" pending ",
        )

        request.save()
        request.refresh_from_db()

        assert request.reference == "REQUEST-REF"
        assert request.external_reference == "EXTERNAL-REF"
        assert request.idempotency_key == "IDEMPOTENCY"
        assert request.correlation_id == "CORRELATION"
        assert request.environment == "TEST"
        assert request.http_method == "POST"
        assert request.status == "PENDING"

    def test_save_does_not_automatically_run_full_clean(self):
        request = PaymentProviderAPIRequestFactory.build(
            environment="INVALID"
        )

        request.save()

        request.refresh_from_db()
        assert request.environment == "INVALID"

    def test_json_fields_persist(self):
        request = PaymentProviderAPIRequestFactory(
            request_headers={"Accept": "application/json"},
            request_query_params={"page": 3},
            request_payload={"amount": 1500},
            metadata={"source": "test"},
        )

        request.refresh_from_db()

        assert request.request_headers == {"Accept": "application/json"}
        assert request.request_query_params == {"page": 3}
        assert request.request_payload == {"amount": 1500}
        assert request.metadata == {"source": "test"}

    def test_execution_fields_persist(self):
        started_at = timezone.now()
        completed_at = started_at + timedelta(seconds=3)
        request = PaymentProviderAPIRequestFactory(
            status=PaymentProviderAPIRequest.Status.SUCCEEDED,
            started_at=started_at,
            completed_at=completed_at,
            duration_ms=3000,
            retryable=True,
            retry_count=2,
            attempt_number=3,
        )

        request.refresh_from_db()

        assert request.started_at == started_at
        assert request.completed_at == completed_at
        assert request.duration_ms == 3000
        assert request.retryable is True
        assert request.retry_count == 2
        assert request.attempt_number == 3