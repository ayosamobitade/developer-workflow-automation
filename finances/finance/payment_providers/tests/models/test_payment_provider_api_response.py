from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.utils import timezone

from core.finance.payment_providers.models.provider_api.payment_provider_api_response import (
    PaymentProviderAPIResponse,
)
from core.finance.payment_providers.tests.factories.payment_provider_api_request_factory import (
    PaymentProviderAPIRequestFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_api_response_factory import (
    PaymentProviderAPIResponseFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderAPIResponseFactory:
    def test_factory_creates_valid_response(self):
        response = PaymentProviderAPIResponseFactory()

        assert isinstance(response, PaymentProviderAPIResponse)
        assert response.pk is not None
        assert response.api_request_id is not None
        assert response.status == PaymentProviderAPIResponse.Status.RECEIVED
        assert response.http_status_code == 200
        assert response.is_successful is True

    def test_factory_creates_distinct_requests_for_responses(self):
        first = PaymentProviderAPIResponseFactory()
        second = PaymentProviderAPIResponseFactory()

        assert first.api_request_id != second.api_request_id

    def test_factory_supports_empty_response_trait(self):
        response = PaymentProviderAPIResponseFactory(empty=True)

        assert response.status == PaymentProviderAPIResponse.Status.EMPTY
        assert response.response_body == ""
        assert response.response_payload is None
        assert response.content_length == 0

    def test_factory_supports_invalid_response_trait(self):
        response = PaymentProviderAPIResponseFactory(invalid=True)

        assert response.status == PaymentProviderAPIResponse.Status.INVALID
        assert response.response_payload is None
        assert response.http_status_code == 502
        assert response.is_successful is False

    def test_factory_supports_response_without_http_status(self):
        response = PaymentProviderAPIResponseFactory(
            without_http_status=True
        )

        assert response.http_status_code is None
        assert response.is_successful is None

    def test_factory_supports_timed_response(self):
        response = PaymentProviderAPIResponseFactory(with_duration=True)

        assert response.api_request.started_at is not None
        assert response.duration_ms == 2000
        assert response.received_at == (
            response.api_request.started_at + timedelta(seconds=2)
        )

    def test_factory_content_length_matches_utf8_response_body(self):
        response = PaymentProviderAPIResponseFactory(
            response_body="Payment received: ₦2,500"
        )

        assert response.content_length == len(
            response.response_body.encode("utf-8")
        )


class TestPaymentProviderAPIResponseFields:
    def test_primary_key_is_uuid(self):
        response = PaymentProviderAPIResponseFactory()

        assert response.pk is not None
        assert len(str(response.pk)) == 36

    def test_default_status_is_received(self):
        response = PaymentProviderAPIResponseFactory()

        assert response.status == PaymentProviderAPIResponse.Status.RECEIVED

    def test_default_json_fields_are_objects(self):
        response = PaymentProviderAPIResponseFactory()

        assert isinstance(response.response_headers, dict)
        assert isinstance(response.metadata, dict)

    def test_response_payload_can_be_null(self):
        response = PaymentProviderAPIResponseFactory(
            response_payload=None
        )

        assert response.response_payload is None

    def test_optional_http_status_can_be_null(self):
        response = PaymentProviderAPIResponseFactory(
            http_status_code=None,
            is_successful=None,
        )

        assert response.http_status_code is None

    def test_optional_duration_can_be_null(self):
        response = PaymentProviderAPIResponseFactory(duration_ms=None)

        assert response.duration_ms is None

    def test_optional_content_length_can_be_null(self):
        response = PaymentProviderAPIResponseFactory(content_length=None)

        assert response.content_length is None

    def test_blank_response_body_is_supported(self):
        response = PaymentProviderAPIResponseFactory(response_body="")

        assert response.response_body == ""

    def test_timestamps_are_populated(self):
        response = PaymentProviderAPIResponseFactory()

        assert response.created_at is not None
        assert response.updated_at is not None
        assert response.received_at is not None

    def test_response_headers_can_be_empty(self):
        response = PaymentProviderAPIResponseFactory(
            response_headers={}
        )

        assert response.response_headers == {}

    def test_metadata_can_be_empty(self):
        response = PaymentProviderAPIResponseFactory(metadata={})

        assert response.metadata == {}

    def test_content_type_can_be_blank(self):
        response = PaymentProviderAPIResponseFactory(content_type="")

        assert response.content_type == ""

    def test_content_length_can_be_zero(self):
        response = PaymentProviderAPIResponseFactory(content_length=0)

        assert response.content_length == 0

    def test_duration_can_be_zero(self):
        response = PaymentProviderAPIResponseFactory(duration_ms=0)

        assert response.duration_ms == 0


class TestPaymentProviderAPIResponseRelationships:
    def test_response_is_related_to_api_request(self):
        request = PaymentProviderAPIRequestFactory()
        response = PaymentProviderAPIResponseFactory(
            api_request=request
        )

        assert response.api_request == request
        assert response.api_request_id == request.pk

    def test_api_request_has_reverse_response_relationship(self):
        response = PaymentProviderAPIResponseFactory()

        assert response.api_request.response == response

    def test_one_response_per_api_request_is_enforced(self):
        request = PaymentProviderAPIRequestFactory()
        PaymentProviderAPIResponseFactory(api_request=request)

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderAPIResponseFactory(
                    api_request=request
                )

    def test_api_request_deletion_is_protected(self):
        response = PaymentProviderAPIResponseFactory()
        request = response.api_request

        with pytest.raises(ProtectedError):
            request.delete()

        assert PaymentProviderAPIResponse.objects.filter(
            pk=response.pk
        ).exists()


class TestPaymentProviderAPIResponseValidation:
    def test_valid_response_passes_full_clean(self):
        response = PaymentProviderAPIResponseFactory()

        response.full_clean()

    @pytest.mark.parametrize(
        "status",
        [
            PaymentProviderAPIResponse.Status.RECEIVED,
            PaymentProviderAPIResponse.Status.EMPTY,
            PaymentProviderAPIResponse.Status.INVALID,
        ],
    )
    def test_valid_status_choices_pass_validation(self, status):
        response = PaymentProviderAPIResponseFactory(
            status=status,
            response_body="",
            response_payload=None,
        )

        response.full_clean()

    def test_invalid_status_fails_validation(self):
        response = PaymentProviderAPIResponseFactory.build(
            status="UNKNOWN"
        )

        with pytest.raises(ValidationError) as exc_info:
            response.full_clean()

        assert "status" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "status_code",
        [100, 200, 299, 300, 400, 599],
    )
    def test_valid_http_status_codes_pass_validation(self, status_code):
        response = PaymentProviderAPIResponseFactory(
            http_status_code=status_code,
            is_successful=200 <= status_code < 300,
        )

        response.full_clean()

    @pytest.mark.parametrize("status_code", [99, 600])
    def test_out_of_range_http_status_code_fails_validation(
        self,
        status_code,
    ):
        response = PaymentProviderAPIResponseFactory.build(
            http_status_code=status_code,
            is_successful=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            response.full_clean()

        assert "http_status_code" in exc_info.value.message_dict

    def test_non_object_response_headers_fail_validation(self):
        response = PaymentProviderAPIResponseFactory.build(
            response_headers=["invalid"]
        )

        with pytest.raises(ValidationError) as exc_info:
            response.full_clean()

        assert "response_headers" in exc_info.value.message_dict

    def test_non_object_metadata_fails_validation(self):
        response = PaymentProviderAPIResponseFactory.build(
            metadata=["invalid"]
        )

        with pytest.raises(ValidationError) as exc_info:
            response.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_success_flag_must_match_successful_http_status(self):
        response = PaymentProviderAPIResponseFactory.build(
            http_status_code=200,
            is_successful=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            response.full_clean()

        assert "is_successful" in exc_info.value.message_dict

    def test_success_flag_must_match_unsuccessful_http_status(self):
        response = PaymentProviderAPIResponseFactory.build(
            http_status_code=400,
            is_successful=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            response.full_clean()

        assert "is_successful" in exc_info.value.message_dict

    def test_success_flag_must_be_null_without_http_status(self):
        response = PaymentProviderAPIResponseFactory.build(
            http_status_code=None,
            is_successful=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            response.full_clean()

        assert "is_successful" in exc_info.value.message_dict

    def test_empty_response_cannot_contain_body(self):
        response = PaymentProviderAPIResponseFactory.build(
            status=PaymentProviderAPIResponse.Status.EMPTY,
            response_body="Unexpected content",
            response_payload=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            response.full_clean()

        assert "response_body" in exc_info.value.message_dict

    def test_empty_response_cannot_contain_parsed_payload(self):
        response = PaymentProviderAPIResponseFactory.build(
            status=PaymentProviderAPIResponse.Status.EMPTY,
            response_body="",
            response_payload={"status": "success"},
        )

        with pytest.raises(ValidationError) as exc_info:
            response.full_clean()

        assert "response_payload" in exc_info.value.message_dict

    def test_invalid_response_cannot_contain_parsed_payload(self):
        response = PaymentProviderAPIResponseFactory.build(
            status=PaymentProviderAPIResponse.Status.INVALID,
            http_status_code=502,
            is_successful=False,
            response_payload={"unexpected": "payload"},
        )

        with pytest.raises(ValidationError) as exc_info:
            response.full_clean()

        assert "response_payload" in exc_info.value.message_dict

    def test_empty_response_without_body_or_payload_is_valid(self):
        response = PaymentProviderAPIResponseFactory(
            empty=True
        )

        response.full_clean()

    def test_invalid_response_without_parsed_payload_is_valid(self):
        response = PaymentProviderAPIResponseFactory(
            invalid=True
        )

        response.full_clean()

    def test_response_received_before_request_start_fails_validation(self):
        started_at = timezone.now()
        request = PaymentProviderAPIRequestFactory(
            processing=True,
            started_at=started_at,
        )
        response = PaymentProviderAPIResponseFactory.build(
            api_request=request,
            received_at=started_at - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            response.full_clean()

        assert "received_at" in exc_info.value.message_dict

    def test_response_received_after_request_start_passes_validation(self):
        started_at = timezone.now()
        request = PaymentProviderAPIRequestFactory(
            processing=True,
            started_at=started_at,
        )
        response = PaymentProviderAPIResponseFactory.build(
            api_request=request,
            received_at=started_at + timedelta(seconds=2),
            duration_ms=2000,
        )

        response.full_clean()

    def test_duration_must_match_request_elapsed_time(self):
        started_at = timezone.now()
        request = PaymentProviderAPIRequestFactory(
            processing=True,
            started_at=started_at,
        )
        response = PaymentProviderAPIResponseFactory.build(
            api_request=request,
            received_at=started_at + timedelta(seconds=2),
            duration_ms=1500,
        )

        with pytest.raises(ValidationError) as exc_info:
            response.full_clean()

        assert "duration_ms" in exc_info.value.message_dict

    def test_duration_is_not_checked_without_request_start_time(self):
        request = PaymentProviderAPIRequestFactory()
        response = PaymentProviderAPIResponseFactory.build(
            api_request=request,
            duration_ms=500,
        )

        response.full_clean()

    def test_duration_can_be_zero_when_request_and_response_times_match(self):
        started_at = timezone.now()
        request = PaymentProviderAPIRequestFactory(
            processing=True,
            started_at=started_at,
        )
        response = PaymentProviderAPIResponseFactory.build(
            api_request=request,
            received_at=started_at,
            duration_ms=0,
        )

        response.full_clean()

    def test_duration_can_be_null_when_request_has_started(self):
        started_at = timezone.now()
        request = PaymentProviderAPIRequestFactory(
            processing=True,
            started_at=started_at,
        )
        response = PaymentProviderAPIResponseFactory.build(
            api_request=request,
            received_at=started_at + timedelta(seconds=2),
            duration_ms=None,
        )

        response.full_clean()


class TestPaymentProviderAPIResponsePersistence:
    def test_save_persists_response(self):
        response = PaymentProviderAPIResponseFactory()

        assert PaymentProviderAPIResponse.objects.filter(
            pk=response.pk
        ).exists()

    def test_save_normalizes_status_to_uppercase(self):
        response = PaymentProviderAPIResponseFactory.build(
            status="received"
        )

        response.save()

        assert response.status == PaymentProviderAPIResponse.Status.RECEIVED

    def test_save_strips_status_whitespace(self):
        response = PaymentProviderAPIResponseFactory.build(
            status=" RECEIVED "
        )

        response.save()

        assert response.status == PaymentProviderAPIResponse.Status.RECEIVED

    def test_save_strips_content_type_whitespace(self):
        response = PaymentProviderAPIResponseFactory.build(
            content_type=" application/json "
        )

        response.save()

        assert response.content_type == "application/json"

    def test_save_does_not_automatically_run_full_clean(self):
        response = PaymentProviderAPIResponseFactory.build(
            http_status_code=700,
            is_successful=False,
        )

        response.save()

        assert response.pk is not None
        assert response.http_status_code == 700

    def test_update_refreshes_updated_at(self):
        response = PaymentProviderAPIResponseFactory()
        original_updated_at = response.updated_at

        response.metadata = {"updated": True}
        response.save(update_fields=["metadata", "updated_at"])

        response.refresh_from_db()

        assert response.metadata == {"updated": True}
        assert response.updated_at >= original_updated_at

    def test_response_body_and_payload_are_persisted(self):
        response = PaymentProviderAPIResponseFactory(
            response_body='{"status": "success"}',
            response_payload={"status": "success"},
        )

        response.refresh_from_db()

        assert response.response_body == '{"status": "success"}'
        assert response.response_payload == {"status": "success"}

    def test_json_headers_and_metadata_are_persisted(self):
        response = PaymentProviderAPIResponseFactory(
            response_headers={"Content-Type": "application/json"},
            metadata={"source": "payment-service"},
        )

        response.refresh_from_db()

        assert response.response_headers == {
            "Content-Type": "application/json"
        }
        assert response.metadata == {"source": "payment-service"}

    def test_save_normalizes_status_when_updating_existing_response(self):
        response = PaymentProviderAPIResponseFactory()
        response.status = " invalid "
        response.save()

        response.refresh_from_db()

        assert response.status == PaymentProviderAPIResponse.Status.INVALID

    def test_save_normalizes_content_type_when_updating_existing_response(self):
        response = PaymentProviderAPIResponseFactory()
        response.content_type = " text/plain "
        response.save()

        response.refresh_from_db()

        assert response.content_type == "text/plain"


class TestPaymentProviderAPIResponseMetadata:
    def test_status_field_has_expected_choices(self):
        field = PaymentProviderAPIResponse._meta.get_field("status")

        assert field.choices == PaymentProviderAPIResponse.Status.choices

    def test_status_field_is_indexed(self):
        field = PaymentProviderAPIResponse._meta.get_field("status")

        assert field.db_index is True

    def test_http_status_field_is_indexed(self):
        field = PaymentProviderAPIResponse._meta.get_field(
            "http_status_code"
        )

        assert field.db_index is True

    def test_received_at_field_is_indexed(self):
        field = PaymentProviderAPIResponse._meta.get_field("received_at")

        assert field.db_index is True

    def test_success_field_is_indexed(self):
        field = PaymentProviderAPIResponse._meta.get_field("is_successful")

        assert field.db_index is True

    def test_created_at_field_is_indexed(self):
        field = PaymentProviderAPIResponse._meta.get_field("created_at")

        assert field.db_index is True

    def test_declared_indexes_are_present(self):
        index_names = {
            index.name
            for index in PaymentProviderAPIResponse._meta.indexes
        }

        assert {
            "ppares_status_received_idx",
            "ppares_http_received_idx",
            "ppares_success_received_idx",
            "ppares_content_received_idx",
        }.issubset(index_names)

    def test_declared_constraints_are_present(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentProviderAPIResponse._meta.constraints
        }

        assert {
            "ppares_http_status_valid",
            "ppares_status_valid",
        }.issubset(constraint_names)

    def test_model_ordering_uses_received_at_descending(self):
        earlier = PaymentProviderAPIResponseFactory(
            received_at=timezone.now() - timedelta(minutes=5)
        )
        later = PaymentProviderAPIResponseFactory(
            received_at=timezone.now()
        )

        responses = list(PaymentProviderAPIResponse.objects.all())

        assert responses.index(later) < responses.index(earlier)

    def test_verbose_names_are_configured(self):
        assert (
            PaymentProviderAPIResponse._meta.verbose_name
            == "Payment Provider API Response"
        )
        assert (
            PaymentProviderAPIResponse._meta.verbose_name_plural
            == "Payment Provider API Responses"
        )

    def test_one_to_one_relationship_has_expected_reverse_name(self):
        field = PaymentProviderAPIResponse._meta.get_field("api_request")

        assert field.one_to_one
        assert field.remote_field.related_name == "response"

    def test_api_request_relationship_uses_protect(self):
        field = PaymentProviderAPIResponse._meta.get_field("api_request")

        assert field.remote_field.on_delete == ProtectedError.__mro__[1] or (
            field.remote_field.on_delete.__name__ == "PROTECT"
        )


class TestPaymentProviderAPIResponseRepresentation:
    def test_string_representation_includes_request_reference_and_status_code(
        self,
    ):
        response = PaymentProviderAPIResponseFactory(
            http_status_code=201
        )

        assert str(response) == (
            f"Response for {response.api_request.reference} (201)"
        )

    def test_string_representation_handles_missing_http_status(self):
        response = PaymentProviderAPIResponseFactory(
            http_status_code=None,
            is_successful=None,
        )

        assert str(response) == (
            f"Response for {response.api_request.reference} "
            "(No HTTP status)"
        )