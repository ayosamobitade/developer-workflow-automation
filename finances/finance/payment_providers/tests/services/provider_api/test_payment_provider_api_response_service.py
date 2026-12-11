from datetime import timedelta

import pytest
from django.core.exceptions import ProtectedError, ValidationError
from django.utils import timezone

from core.finance.payment_providers.models.provider_api.payment_provider_api_response import (
    PaymentProviderAPIResponse,
)
from core.finance.payment_providers.services.provider_api.payment_provider_api_response_service import (
    ALLOWED_RESPONSE_STATUSES,
    RESPONSE_STATUS_EMPTY,
    RESPONSE_STATUS_INVALID,
    RESPONSE_STATUS_RECEIVED,
    UPDATABLE_RESPONSE_FIELDS,
    create_payment_provider_api_response,
    delete_payment_provider_api_response,
    get_or_create_payment_provider_api_response,
    mark_payment_provider_api_response_empty,
    mark_payment_provider_api_response_invalid,
    record_payment_provider_api_response,
    retrieve_payment_provider_api_response,
    retrieve_payment_provider_api_response_for_request,
    retrieve_payment_provider_api_response_for_request_or_raise,
    retrieve_payment_provider_api_response_or_raise,
    update_payment_provider_api_response,
    update_payment_provider_api_response_status,
)
from core.finance.payment_providers.tests.factories.payment_provider_api_request_factory import (
    PaymentProviderAPIRequestFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_api_response_factory import (
    PaymentProviderAPIResponseFactory,
)


pytestmark = pytest.mark.django_db


def create_api_request(**kwargs):
    return PaymentProviderAPIRequestFactory.create(**kwargs)


def create_response(**kwargs):
    return PaymentProviderAPIResponseFactory.create(**kwargs)


def create_service_response(**kwargs):
    api_request = kwargs.pop("api_request", None) or create_api_request()
    response = create_payment_provider_api_response(
        api_request=api_request,
        **kwargs,
    )
    return api_request, response


class TestCreatePaymentProviderAPIResponse:
    def test_creates_response_with_supplied_values(self):
        api_request = create_api_request()
        received_at = timezone.now()
        headers = {"content-type": "application/json"}
        payload = {"transaction_id": "txn_123"}
        metadata = {"provider": "example"}

        response = create_payment_provider_api_response(
            api_request=api_request,
            status=RESPONSE_STATUS_RECEIVED,
            http_status_code=201,
            response_headers=headers,
            response_body='{"transaction_id": "txn_123"}',
            response_payload=payload,
            content_type="application/json",
            content_length=31,
            received_at=received_at,
            is_successful=True,
            metadata=metadata,
        )

        assert response.pk is not None
        assert response.api_request == api_request
        assert response.status == RESPONSE_STATUS_RECEIVED
        assert response.http_status_code == 201
        assert response.response_headers == headers
        assert response.response_payload == payload
        assert response.content_type == "application/json"
        assert response.content_length == 31
        assert response.received_at == received_at
        assert response.is_successful is True
        assert response.metadata == metadata

    def test_uses_safe_defaults_for_optional_json_fields(self):
        _api_request, response = create_service_response()

        assert response.response_headers == {}
        assert response.response_body == ""
        assert response.response_payload is None
        assert response.content_type == ""
        assert response.metadata == {}
        assert response.status == RESPONSE_STATUS_RECEIVED
        assert response.received_at is not None

    def test_none_status_uses_received_status(self):
        _api_request, response = create_service_response(status=None)

        assert response.status == RESPONSE_STATUS_RECEIVED

    def test_none_headers_and_metadata_use_empty_dictionaries(self):
        _api_request, response = create_service_response(
            response_headers=None,
            metadata=None,
        )

        assert response.response_headers == {}
        assert response.metadata == {}

    def test_none_body_and_content_type_use_empty_strings(self):
        _api_request, response = create_service_response(
            response_body=None,
            content_type=None,
        )

        assert response.response_body == ""
        assert response.content_type == ""

    def test_returns_existing_response_without_overwriting_it(self):
        api_request = create_api_request()
        existing = create_payment_provider_api_response(
            api_request=api_request,
            http_status_code=200,
            is_successful=True,
            response_body='{"original": true}',
        )

        result = create_payment_provider_api_response(
            api_request=api_request,
            http_status_code=500,
            is_successful=False,
            response_body='{"replacement": true}',
        )

        existing.refresh_from_db()

        assert result.pk == existing.pk
        assert result.http_status_code == 200
        assert result.response_body == '{"original": true}'
        assert PaymentProviderAPIResponse.objects.filter(
            api_request=api_request
        ).count() == 1

    @pytest.mark.parametrize("api_request", [None, object()])
    def test_rejects_missing_or_unsaved_request(self, api_request):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_api_response(
                api_request=api_request,
            )

        assert "api_request" in exc_info.value.message_dict

    def test_rejects_invalid_response_status(self):
        api_request = create_api_request()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_api_response(
                api_request=api_request,
                status="UNKNOWN",
            )

        assert "status" in exc_info.value.message_dict

    def test_rejects_inconsistent_http_success_classification(self):
        api_request = create_api_request()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_api_response(
                api_request=api_request,
                http_status_code=500,
                is_successful=True,
            )

        assert "is_successful" in exc_info.value.message_dict

    def test_rejects_non_dictionary_headers(self):
        api_request = create_api_request()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_api_response(
                api_request=api_request,
                response_headers=["invalid"],
            )

        assert "response_headers" in exc_info.value.message_dict

    def test_rejects_non_dictionary_metadata(self):
        api_request = create_api_request()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_api_response(
                api_request=api_request,
                metadata=["invalid"],
            )

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_empty_response_with_body(self):
        api_request = create_api_request()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_api_response(
                api_request=api_request,
                status=RESPONSE_STATUS_EMPTY,
                response_body="not empty",
            )

        assert "response_body" in exc_info.value.message_dict

    def test_rejects_empty_response_with_payload(self):
        api_request = create_api_request()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_api_response(
                api_request=api_request,
                status=RESPONSE_STATUS_EMPTY,
                response_payload={"result": "ok"},
            )

        assert "response_payload" in exc_info.value.message_dict

    def test_rejects_invalid_response_with_payload(self):
        api_request = create_api_request()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_api_response(
                api_request=api_request,
                status=RESPONSE_STATUS_INVALID,
                response_payload={"result": "ok"},
            )

        assert "response_payload" in exc_info.value.message_dict

    def test_rejects_success_classification_without_http_status(self):
        api_request = create_api_request()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_api_response(
                api_request=api_request,
                http_status_code=None,
                is_successful=True,
            )

        assert "is_successful" in exc_info.value.message_dict


class TestUpdatePaymentProviderAPIResponse:
    def test_updates_multiple_allowed_fields(self):
        _api_request, response = create_service_response(
            http_status_code=200,
            is_successful=True,
        )
        received_at = timezone.now()
        updates = {
            "http_status_code": 202,
            "is_successful": True,
            "response_body": '{"accepted": true}',
            "response_payload": {"accepted": True},
            "response_headers": {"content-type": "application/json"},
            "content_type": "application/json",
            "content_length": 18,
            "received_at": received_at,
            "metadata": {"source": "webhook"},
        }

        updated = update_payment_provider_api_response(
            response.pk,
            updates=updates,
        )

        updated.refresh_from_db()

        for field_name, value in updates.items():
            assert getattr(updated, field_name) == value

    def test_updates_response_status(self):
        _api_request, response = create_service_response(
            response_body="",
            response_payload=None,
        )

        updated = update_payment_provider_api_response(
            response.pk,
            updates={"status": RESPONSE_STATUS_EMPTY},
        )

        assert updated.status == RESPONSE_STATUS_EMPTY

    def test_updates_updated_at(self):
        _api_request, response = create_service_response()
        original_updated_at = response.updated_at

        updated = update_payment_provider_api_response(
            response.pk,
            updates={"content_type": "application/json"},
        )

        assert updated.updated_at >= original_updated_at

    def test_rejects_missing_response_id(self):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_api_response(
                None,
                updates={"content_type": "application/json"},
            )

        assert "response_id" in exc_info.value.message_dict

    def test_rejects_empty_response_id(self):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_api_response(
                "",
                updates={"content_type": "application/json"},
            )

        assert "response_id" in exc_info.value.message_dict

    @pytest.mark.parametrize("updates", [None, [], "invalid", 123])
    def test_rejects_non_dictionary_updates(self, updates):
        _api_request, response = create_service_response()

        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_api_response(
                response.pk,
                updates=updates,
            )

        assert "updates" in exc_info.value.message_dict

    def test_rejects_empty_updates(self):
        _api_request, response = create_service_response()

        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_api_response(
                response.pk,
                updates={},
            )

        assert "updates" in exc_info.value.message_dict

    def test_rejects_unknown_update_fields(self):
        _api_request, response = create_service_response()

        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_api_response(
                response.pk,
                updates={"api_request": create_api_request()},
            )

        assert "updates" in exc_info.value.message_dict

    def test_rejects_primary_key_update(self):
        _api_request, response = create_service_response()

        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_api_response(
                response.pk,
                updates={"id": "another-id"},
            )

        assert "updates" in exc_info.value.message_dict

    def test_rejects_nonexistent_response(self):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_api_response(
                "00000000-0000-0000-0000-000000000000",
                updates={"content_type": "application/json"},
            )

        assert "response_id" in exc_info.value.message_dict

    def test_rejects_invalid_model_state(self):
        _api_request, response = create_service_response(
            http_status_code=200,
            is_successful=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_api_response(
                response.pk,
                updates={
                    "http_status_code": 500,
                    "is_successful": True,
                },
            )

        assert "is_successful" in exc_info.value.message_dict

        response.refresh_from_db()
        assert response.http_status_code == 200
        assert response.is_successful is True

    def test_rejects_attempt_to_set_empty_status_without_clearing_body(self):
        _api_request, response = create_service_response(
            response_body='{"result": "ok"}',
            response_payload={"result": "ok"},
        )

        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_api_response(
                response.pk,
                updates={"status": RESPONSE_STATUS_EMPTY},
            )

        assert "response_body" in exc_info.value.message_dict

        response.refresh_from_db()
        assert response.status == RESPONSE_STATUS_RECEIVED

    def test_rejects_fields_outside_allowlist(self):
        assert UPDATABLE_RESPONSE_FIELDS == {
            "status",
            "http_status_code",
            "response_headers",
            "response_body",
            "response_payload",
            "content_type",
            "content_length",
            "received_at",
            "duration_ms",
            "is_successful",
            "metadata",
        }


class TestUpdatePaymentProviderAPIResponseStatus:
    def test_accepts_each_allowed_status_when_resulting_state_is_valid(self):
        for status in ALLOWED_RESPONSE_STATUSES:
            api_request = create_api_request()
            response = create_payment_provider_api_response(
                api_request=api_request,
                status=RESPONSE_STATUS_EMPTY,
            )

            updated = update_payment_provider_api_response_status(
                response.pk,
                status=status,
            )

            assert updated.status == status

    def test_rejects_unknown_status(self):
        _api_request, response = create_service_response()

        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_api_response_status(
                response.pk,
                status="UNKNOWN",
            )

        assert "status" in exc_info.value.message_dict

    def test_rejects_none_status(self):
        _api_request, response = create_service_response()

        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_api_response_status(
                response.pk,
                status=None,
            )

        assert "status" in exc_info.value.message_dict

    def test_model_validation_still_applies_to_status_change(self):
        _api_request, response = create_service_response(
            response_body="existing body",
        )

        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_api_response_status(
                response.pk,
                status=RESPONSE_STATUS_EMPTY,
            )

        assert "response_body" in exc_info.value.message_dict


class TestRecordPaymentProviderAPIResponse:
    def test_records_regular_response(self):
        api_request = create_api_request()

        response = record_payment_provider_api_response(
            api_request=api_request,
            http_status_code=200,
            is_successful=True,
            response_body='{"status": "success"}',
            response_payload={"status": "success"},
            content_type="application/json",
        )

        assert response.api_request == api_request
        assert response.status == RESPONSE_STATUS_RECEIVED
        assert response.http_status_code == 200
        assert response.is_successful is True
        assert response.response_payload == {"status": "success"}

    def test_classifies_response_without_body_or_payload_as_empty(self):
        api_request = create_api_request()

        response = record_payment_provider_api_response(
            api_request=api_request,
            http_status_code=204,
            is_successful=True,
        )

        assert response.status == RESPONSE_STATUS_EMPTY
        assert response.response_body == ""
        assert response.response_payload is None

    def test_does_not_classify_response_with_body_as_empty(self):
        api_request = create_api_request()

        response = record_payment_provider_api_response(
            api_request=api_request,
            http_status_code=200,
            is_successful=True,
            response_body="OK",
        )

        assert response.status == RESPONSE_STATUS_RECEIVED

    def test_does_not_classify_response_with_payload_as_empty(self):
        api_request = create_api_request()

        response = record_payment_provider_api_response(
            api_request=api_request,
            http_status_code=200,
            is_successful=True,
            response_payload={"result": "ok"},
        )

        assert response.status == RESPONSE_STATUS_RECEIVED

    def test_none_status_uses_automatic_classification(self):
        api_request = create_api_request()

        response = record_payment_provider_api_response(
            api_request=api_request,
            status=None,
            http_status_code=204,
            is_successful=True,
        )

        assert response.status == RESPONSE_STATUS_EMPTY

    def test_explicit_empty_status_clears_body_and_payload(self):
        api_request = create_api_request()

        response = record_payment_provider_api_response(
            api_request=api_request,
            status=RESPONSE_STATUS_EMPTY,
            http_status_code=204,
            is_successful=True,
            response_body="unexpected content",
            response_payload={"unexpected": True},
        )

        assert response.status == RESPONSE_STATUS_EMPTY
        assert response.response_body == ""
        assert response.response_payload is None

    def test_explicit_invalid_status_clears_parsed_payload(self):
        api_request = create_api_request()

        response = record_payment_provider_api_response(
            api_request=api_request,
            status=RESPONSE_STATUS_INVALID,
            http_status_code=200,
            is_successful=True,
            response_body="not valid JSON",
            response_payload={"should": "be cleared"},
        )

        assert response.status == RESPONSE_STATUS_INVALID
        assert response.response_body == "not valid JSON"
        assert response.response_payload is None

    def test_rejects_invalid_status(self):
        api_request = create_api_request()

        with pytest.raises(ValidationError):
            record_payment_provider_api_response(
                api_request=api_request,
                status="UNKNOWN",
                http_status_code=200,
                is_successful=True,
                response_body="body",
            )

    def test_rejects_invalid_http_success_classification(self):
        api_request = create_api_request()

        with pytest.raises(ValidationError) as exc_info:
            record_payment_provider_api_response(
                api_request=api_request,
                http_status_code=503,
                is_successful=True,
                response_body="provider unavailable",
            )

        assert "is_successful" in exc_info.value.message_dict

    def test_is_idempotent_for_an_already_recorded_request(self):
        api_request = create_api_request()
        original = record_payment_provider_api_response(
            api_request=api_request,
            http_status_code=200,
            is_successful=True,
            response_body="original",
        )

        result = record_payment_provider_api_response(
            api_request=api_request,
            http_status_code=500,
            is_successful=False,
            response_body="replacement",
        )

        original.refresh_from_db()
        assert result.pk == original.pk
        assert result.response_body == "original"
        assert result.http_status_code == 200


class TestMarkPaymentProviderAPIResponseEmpty:
    def test_marks_response_empty_and_clears_body_and_payload(self):
        _api_request, response = create_service_response(
            http_status_code=200,
            is_successful=True,
            response_body='{"result": "ok"}',
            response_payload={"result": "ok"},
        )

        updated = mark_payment_provider_api_response_empty(response.pk)

        assert updated.status == RESPONSE_STATUS_EMPTY
        assert updated.response_body == ""
        assert updated.response_payload is None
        assert updated.http_status_code is None
        assert updated.is_successful is None

    def test_uses_supplied_empty_response_values(self):
        _api_request, response = create_service_response()
        received_at = timezone.now()
        headers = {"x-provider": "example"}
        metadata = {"source": "callback"}

        updated = mark_payment_provider_api_response_empty(
            response.pk,
            received_at=received_at,
            http_status_code=204,
            response_headers=headers,
            content_type="application/json",
            content_length=0,
            is_successful=True,
            metadata=metadata,
        )

        assert updated.status == RESPONSE_STATUS_EMPTY
        assert updated.received_at == received_at
        assert updated.http_status_code == 204
        assert updated.response_headers == headers
        assert updated.content_type == "application/json"
        assert updated.content_length == 0
        assert updated.is_successful is True
        assert updated.metadata == metadata

    def test_preserves_existing_metadata_when_not_supplied(self):
        _api_request, response = create_service_response(
            metadata={"provider": "example"},
        )

        updated = mark_payment_provider_api_response_empty(response.pk)

        assert updated.metadata == {"provider": "example"}

    def test_uses_existing_received_at_when_not_supplied(self):
        received_at = timezone.now() - timedelta(minutes=5)
        _api_request, response = create_service_response(
            received_at=received_at,
        )

        updated = mark_payment_provider_api_response_empty(response.pk)

        assert updated.received_at == received_at

    def test_raises_for_nonexistent_response(self):
        with pytest.raises(PaymentProviderAPIResponse.DoesNotExist):
            mark_payment_provider_api_response_empty(
                "00000000-0000-0000-0000-000000000000"
            )


class TestMarkPaymentProviderAPIResponseInvalid:
    def test_marks_response_invalid_and_clears_payload(self):
        _api_request, response = create_service_response(
            http_status_code=200,
            is_successful=True,
            response_body='{"result": "ok"}',
            response_payload={"result": "ok"},
        )

        updated = mark_payment_provider_api_response_invalid(response.pk)

        assert updated.status == RESPONSE_STATUS_INVALID
        assert updated.response_payload is None
        assert updated.response_body == '{"result": "ok"}'
        assert updated.http_status_code == 200
        assert updated.is_successful is True

    def test_updates_supplied_invalid_response_values(self):
        _api_request, response = create_service_response(
            http_status_code=200,
            is_successful=True,
        )
        received_at = timezone.now()
        headers = {"content-type": "text/plain"}
        metadata = {"parse_error": "invalid JSON"}

        updated = mark_payment_provider_api_response_invalid(
            response.pk,
            response_body="not JSON",
            received_at=received_at,
            http_status_code=502,
            response_headers=headers,
            content_type="text/plain",
            content_length=8,
            is_successful=False,
            metadata=metadata,
        )

        assert updated.status == RESPONSE_STATUS_INVALID
        assert updated.response_body == "not JSON"
        assert updated.response_payload is None
        assert updated.received_at == received_at
        assert updated.http_status_code == 502
        assert updated.response_headers == headers
        assert updated.content_type == "text/plain"
        assert updated.content_length == 8
        assert updated.is_successful is False
        assert updated.metadata == metadata

    def test_can_clear_existing_http_status_and_success_classification(self):
        _api_request, response = create_service_response(
            http_status_code=200,
            is_successful=True,
        )

        updated = mark_payment_provider_api_response_invalid(
            response.pk,
            http_status_code=None,
            is_successful=None,
        )

        assert updated.http_status_code is None
        assert updated.is_successful is None

    def test_preserves_existing_values_when_optional_arguments_are_omitted(self):
        _api_request, response = create_service_response(
            http_status_code=200,
            is_successful=True,
            response_headers={"x-provider": "example"},
            content_type="application/json",
            content_length=10,
            metadata={"source": "api"},
        )

        updated = mark_payment_provider_api_response_invalid(response.pk)

        assert updated.http_status_code == 200
        assert updated.is_successful is True
        assert updated.response_headers == {"x-provider": "example"}
        assert updated.content_type == "application/json"
        assert updated.content_length == 10
        assert updated.metadata == {"source": "api"}

    def test_raises_for_nonexistent_response(self):
        with pytest.raises(PaymentProviderAPIResponse.DoesNotExist):
            mark_payment_provider_api_response_invalid(
                "00000000-0000-0000-0000-000000000000"
            )


class TestDeletePaymentProviderAPIResponse:
    def test_deletes_existing_response(self):
        api_request, response = create_service_response()

        result = delete_payment_provider_api_response(response.pk)

        assert result is True
        assert not PaymentProviderAPIResponse.objects.filter(
            pk=response.pk
        ).exists()
        assert api_request.__class__.objects.filter(
            pk=api_request.pk
        ).exists()

    def test_returns_false_for_missing_response(self):
        result = delete_payment_provider_api_response(
            "00000000-0000-0000-0000-000000000000"
        )

        assert result is False

    @pytest.mark.parametrize("response_id", [None, ""])
    def test_returns_false_for_empty_response_id(self, response_id):
        assert delete_payment_provider_api_response(response_id) is False

    def test_request_cannot_be_deleted_while_response_exists(self):
        api_request, _response = create_service_response()

        with pytest.raises(ProtectedError):
            api_request.delete()


class TestGetOrCreatePaymentProviderAPIResponse:
    def test_creates_response_when_none_exists(self):
        api_request = create_api_request()

        response, created = get_or_create_payment_provider_api_response(
            api_request=api_request,
            defaults={
                "http_status_code": 200,
                "is_successful": True,
                "response_body": '{"result": "ok"}',
                "response_payload": {"result": "ok"},
                "content_type": "application/json",
            },
        )

        assert created is True
        assert response.api_request == api_request
        assert response.http_status_code == 200
        assert response.is_successful is True
        assert response.response_payload == {"result": "ok"}

    def test_uses_model_defaults_when_defaults_are_omitted(self):
        api_request = create_api_request()

        response, created = get_or_create_payment_provider_api_response(
            api_request=api_request,
        )

        assert created is True
        assert response.status == RESPONSE_STATUS_RECEIVED
        assert response.response_headers == {}
        assert response.response_body == ""
        assert response.metadata == {}

    def test_returns_existing_response_without_modifying_it(self):
        api_request = create_api_request()
        existing = create_payment_provider_api_response(
            api_request=api_request,
            http_status_code=201,
            is_successful=True,
            response_body="original",
        )

        response, created = get_or_create_payment_provider_api_response(
            api_request=api_request,
            defaults={
                "http_status_code": 500,
                "is_successful": False,
                "response_body": "replacement",
            },
        )

        existing.refresh_from_db()

        assert created is False
        assert response.pk == existing.pk
        assert response.http_status_code == 201
        assert response.response_body == "original"

    @pytest.mark.parametrize("api_request", [None, object()])
    def test_rejects_missing_or_unsaved_request(self, api_request):
        with pytest.raises(ValidationError) as exc_info:
            get_or_create_payment_provider_api_response(
                api_request=api_request,
            )

        assert "api_request" in exc_info.value.message_dict

    @pytest.mark.parametrize("defaults", [None, {}])
    def test_accepts_none_or_empty_defaults(self, defaults):
        api_request = create_api_request()

        response, created = get_or_create_payment_provider_api_response(
            api_request=api_request,
            defaults=defaults,
        )

        assert created is True
        assert response.api_request == api_request

    @pytest.mark.parametrize("defaults", [[], "invalid", 123])
    def test_rejects_non_dictionary_defaults(self, defaults):
        api_request = create_api_request()

        with pytest.raises(ValidationError) as exc_info:
            get_or_create_payment_provider_api_response(
                api_request=api_request,
                defaults=defaults,
            )

        assert "defaults" in exc_info.value.message_dict

    def test_rejects_unsupported_default_fields(self):
        api_request = create_api_request()

        with pytest.raises(ValidationError) as exc_info:
            get_or_create_payment_provider_api_response(
                api_request=api_request,
                defaults={"api_request": create_api_request()},
            )

        assert "defaults" in exc_info.value.message_dict

    def test_rejects_invalid_default_model_data(self):
        api_request = create_api_request()

        with pytest.raises(ValidationError) as exc_info:
            get_or_create_payment_provider_api_response(
                api_request=api_request,
                defaults={
                    "http_status_code": 500,
                    "is_successful": True,
                },
            )

        assert "is_successful" in exc_info.value.message_dict


class TestRetrievePaymentProviderAPIResponse:
    def test_retrieves_response_by_id(self):
        _api_request, response = create_service_response()

        result = retrieve_payment_provider_api_response(response.pk)

        assert result.pk == response.pk

    def test_returns_none_for_unknown_id(self):
        result = retrieve_payment_provider_api_response(
            "00000000-0000-0000-0000-000000000000"
        )

        assert result is None

    def test_returns_none_for_none_id(self):
        assert retrieve_payment_provider_api_response(None) is None

    def test_retrieves_response_by_id_or_raises(self):
        _api_request, response = create_service_response()

        result = retrieve_payment_provider_api_response_or_raise(
            response.pk
        )

        assert result.pk == response.pk

    def test_raises_for_unknown_response_id(self):
        with pytest.raises(PaymentProviderAPIResponse.DoesNotExist):
            retrieve_payment_provider_api_response_or_raise(
                "00000000-0000-0000-0000-000000000000"
            )

    def test_retrieves_response_for_request(self):
        api_request, response = create_service_response()

        result = retrieve_payment_provider_api_response_for_request(
            api_request.pk
        )

        assert result.pk == response.pk

    def test_returns_none_when_request_has_no_response(self):
        api_request = create_api_request()

        result = retrieve_payment_provider_api_response_for_request(
            api_request.pk
        )

        assert result is None

    def test_returns_none_for_none_request_id(self):
        assert retrieve_payment_provider_api_response_for_request(None) is None

    def test_retrieves_response_for_request_or_raises(self):
        api_request, response = create_service_response()

        result = retrieve_payment_provider_api_response_for_request_or_raise(
            api_request.pk
        )

        assert result.pk == response.pk

    def test_raises_when_request_has_no_response(self):
        api_request = create_api_request()

        with pytest.raises(PaymentProviderAPIResponse.DoesNotExist):
            retrieve_payment_provider_api_response_for_request_or_raise(
                api_request.pk
            )


class TestPaymentProviderAPIResponseServiceValidation:
    def test_create_rejects_http_status_below_valid_range(self):
        api_request = create_api_request()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_api_response(
                api_request=api_request,
                http_status_code=99,
                is_successful=False,
            )

        assert "http_status_code" in exc_info.value.message_dict

    def test_create_rejects_http_status_above_valid_range(self):
        api_request = create_api_request()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_api_response(
                api_request=api_request,
                http_status_code=600,
                is_successful=False,
            )

        assert "http_status_code" in exc_info.value.message_dict

    def test_create_rejects_negative_content_length(self):
        api_request = create_api_request()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_api_response(
                api_request=api_request,
                content_length=-1,
            )

        assert "content_length" in exc_info.value.message_dict

    def test_create_rejects_negative_duration(self):
        api_request = create_api_request()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_api_response(
                api_request=api_request,
                duration_ms=-1,
            )

        assert "duration_ms" in exc_info.value.message_dict

    def test_create_rejects_receipt_before_request_start(self):
        started_at = timezone.now()
        api_request = create_api_request(started_at=started_at)

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_api_response(
                api_request=api_request,
                received_at=started_at - timedelta(seconds=1),
            )

        assert "received_at" in exc_info.value.message_dict

    def test_create_rejects_duration_that_does_not_match_elapsed_time(self):
        started_at = timezone.now()
        api_request = create_api_request(started_at=started_at)

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_api_response(
                api_request=api_request,
                received_at=started_at + timedelta(seconds=2),
                duration_ms=1000,
            )

        assert "duration_ms" in exc_info.value.message_dict

    def test_create_accepts_duration_matching_elapsed_time(self):
        started_at = timezone.now()
        api_request = create_api_request(started_at=started_at)
        received_at = started_at + timedelta(seconds=2)

        response = create_payment_provider_api_response(
            api_request=api_request,
            received_at=received_at,
            duration_ms=2000,
        )

        assert response.duration_ms == 2000

    def test_model_factory_response_can_be_used_by_retrieval_services(self):
        response = create_response()

        assert retrieve_payment_provider_api_response(response.pk).pk == (
            response.pk
        )