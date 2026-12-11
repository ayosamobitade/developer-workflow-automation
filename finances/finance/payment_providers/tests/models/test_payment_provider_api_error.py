from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.utils import timezone

from core.finance.payment_providers.models.provider_api.payment_provider_api_error import (
    PaymentProviderAPIError,
)
from core.finance.payment_providers.tests.factories.payment_provider_api_error_factory import (
    PaymentProviderAPIErrorFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_api_request_factory import (
    PaymentProviderAPIRequestFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_api_response_factory import (
    PaymentProviderAPIResponseFactory,
)


@pytest.mark.django_db
class TestPaymentProviderAPIErrorCreation:
    def test_factory_creates_valid_error(self):
        error = PaymentProviderAPIErrorFactory()

        assert error.pk is not None
        assert error.api_request_id is not None
        assert error.api_response is None
        assert error.error_type == PaymentProviderAPIError.ErrorType.UNKNOWN
        assert error.severity == PaymentProviderAPIError.Severity.ERROR
        assert error.source == PaymentProviderAPIError.Source.UNKNOWN
        assert error.message
        assert error.occurred_at is not None
        assert isinstance(error.details, dict)
        assert isinstance(error.metadata, dict)

    def test_factory_creates_error_with_response(self):
        error = PaymentProviderAPIErrorFactory(with_response=True)

        assert error.api_response_id is not None
        assert error.api_response.api_request_id == error.api_request_id

    def test_factory_creates_error_with_diagnostic_details(self):
        error = PaymentProviderAPIErrorFactory(with_all_diagnostics=True)

        assert error.provider_error_code == "INVALID_AMOUNT"
        assert error.provider_error_type == "validation_error"
        assert error.error_parameter == "amount"
        assert error.error_path == "request.payload.amount"
        assert error.details["field"] == "amount"
        assert error.metadata["component"] == "payment_service"

    def test_factory_creates_retryable_error(self):
        error = PaymentProviderAPIErrorFactory(retryable=True)

        assert error.is_retryable is True

    def test_factory_creates_each_error_type(self):
        traits = {
            "validation": PaymentProviderAPIError.ErrorType.VALIDATION,
            "authentication": PaymentProviderAPIError.ErrorType.AUTHENTICATION,
            "authorization": PaymentProviderAPIError.ErrorType.AUTHORIZATION,
            "not_found": PaymentProviderAPIError.ErrorType.NOT_FOUND,
            "conflict": PaymentProviderAPIError.ErrorType.CONFLICT,
            "rate_limit": PaymentProviderAPIError.ErrorType.RATE_LIMIT,
            "business": PaymentProviderAPIError.ErrorType.BUSINESS,
            "network": PaymentProviderAPIError.ErrorType.NETWORK,
            "timeout": PaymentProviderAPIError.ErrorType.TIMEOUT,
            "server": PaymentProviderAPIError.ErrorType.SERVER,
            "configuration": PaymentProviderAPIError.ErrorType.CONFIGURATION,
            "parsing": PaymentProviderAPIError.ErrorType.PARSING,
            "request_error": PaymentProviderAPIError.ErrorType.REQUEST,
        }

        for trait, expected_type in traits.items():
            error = PaymentProviderAPIErrorFactory.build(**{trait: True})
            assert error.error_type == expected_type

    def test_factory_creates_each_severity(self):
        traits = {
            "informational": PaymentProviderAPIError.Severity.INFO,
            "warning": PaymentProviderAPIError.Severity.WARNING,
            "critical": PaymentProviderAPIError.Severity.CRITICAL,
        }

        for trait, expected_severity in traits.items():
            error = PaymentProviderAPIErrorFactory.build(**{trait: True})
            assert error.severity == expected_severity

    def test_factory_creates_each_source(self):
        traits = {
            "provider": PaymentProviderAPIError.Source.PROVIDER,
            "client": PaymentProviderAPIError.Source.CLIENT,
            "transport": PaymentProviderAPIError.Source.TRANSPORT,
            "validator": PaymentProviderAPIError.Source.VALIDATOR,
            "parser": PaymentProviderAPIError.Source.PARSER,
            "system": PaymentProviderAPIError.Source.SYSTEM,
        }

        for trait, expected_source in traits.items():
            error = PaymentProviderAPIErrorFactory.build(**{trait: True})
            assert error.source == expected_source


@pytest.mark.django_db
class TestPaymentProviderAPIErrorStringRepresentation:
    def test_string_uses_application_error_code_first(self):
        error = PaymentProviderAPIErrorFactory(error_code="INTERNAL_FAILURE")

        assert str(error) == (
            f"INTERNAL_FAILURE - API request {error.api_request.reference}"
        )

    def test_string_uses_provider_error_code_when_application_code_is_empty(self):
        error = PaymentProviderAPIErrorFactory(
            error_code="",
            provider_error_code="PROVIDER_FAILURE",
        )

        assert str(error) == (
            f"PROVIDER_FAILURE - API request {error.api_request.reference}"
        )

    def test_string_falls_back_to_error_type(self):
        error = PaymentProviderAPIErrorFactory(
            error_code="",
            provider_error_code="",
            error_type=PaymentProviderAPIError.ErrorType.NETWORK,
        )

        assert str(error) == (
            f"NETWORK - API request {error.api_request.reference}"
        )


@pytest.mark.django_db
class TestPaymentProviderAPIErrorValidation:
    def test_valid_error_passes_full_clean(self):
        error = PaymentProviderAPIErrorFactory.build()

        error.full_clean()

    @pytest.mark.parametrize(
        "field_name,invalid_value",
        [
            ("error_type", "INVALID_TYPE"),
            ("severity", "INVALID_SEVERITY"),
            ("source", "INVALID_SOURCE"),
        ],
    )
    def test_invalid_classification_is_rejected(
        self,
        field_name,
        invalid_value,
    ):
        error = PaymentProviderAPIErrorFactory.build(
            **{field_name: invalid_value}
        )

        with pytest.raises(ValidationError) as exc_info:
            error.full_clean()

        assert field_name in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "field_name",
        ["details", "metadata"],
    )
    def test_structured_fields_must_be_json_objects(self, field_name):
        error = PaymentProviderAPIErrorFactory.build(
            **{field_name: ["not", "an", "object"]}
        )

        with pytest.raises(ValidationError) as exc_info:
            error.full_clean()

        assert field_name in exc_info.value.message_dict

    def test_message_cannot_have_leading_whitespace(self):
        error = PaymentProviderAPIErrorFactory.build(
            message=" Invalid request"
        )

        with pytest.raises(ValidationError) as exc_info:
            error.full_clean()

        assert "message" in exc_info.value.message_dict

    def test_message_cannot_have_trailing_whitespace(self):
        error = PaymentProviderAPIErrorFactory.build(
            message="Invalid request "
        )

        with pytest.raises(ValidationError) as exc_info:
            error.full_clean()

        assert "message" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "field_name",
        [
            "error_code",
            "provider_error_code",
            "provider_error_type",
            "description",
            "error_parameter",
            "error_path",
            "correlation_id",
        ],
    )
    def test_textual_diagnostic_fields_reject_surrounding_whitespace(
        self,
        field_name,
    ):
        error = PaymentProviderAPIErrorFactory.build(
            **{field_name: " invalid "}
        )

        with pytest.raises(ValidationError) as exc_info:
            error.full_clean()

        assert field_name in exc_info.value.message_dict

    def test_response_must_belong_to_the_same_request(self):
        request = PaymentProviderAPIRequestFactory()
        another_request = PaymentProviderAPIRequestFactory()
        response = PaymentProviderAPIResponseFactory(
            api_request=another_request
        )
        error = PaymentProviderAPIErrorFactory.build(
            api_request=request,
            api_response=response,
        )

        with pytest.raises(ValidationError) as exc_info:
            error.full_clean()

        assert "api_response" in exc_info.value.message_dict

    def test_provider_response_error_cannot_precede_response_receipt(self):
        response = PaymentProviderAPIResponseFactory()
        error = PaymentProviderAPIErrorFactory.build(
            api_request=response.api_request,
            api_response=response,
            source=PaymentProviderAPIError.Source.PROVIDER,
            occurred_at=response.received_at - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            error.full_clean()

        assert "occurred_at" in exc_info.value.message_dict

    def test_non_provider_error_may_precede_response_receipt(self):
        response = PaymentProviderAPIResponseFactory()
        error = PaymentProviderAPIErrorFactory.build(
            api_request=response.api_request,
            api_response=response,
            source=PaymentProviderAPIError.Source.CLIENT,
            occurred_at=response.received_at - timedelta(seconds=1),
        )

        error.full_clean()

    def test_error_cannot_precede_request_start_time(self):
        request = PaymentProviderAPIRequestFactory(
            processing=True,
        )
        error = PaymentProviderAPIErrorFactory.build(
            api_request=request,
            occurred_at=request.started_at - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            error.full_clean()

        assert "occurred_at" in exc_info.value.message_dict

    def test_error_at_request_start_time_is_valid(self):
        request = PaymentProviderAPIRequestFactory(
            processing=True,
        )
        error = PaymentProviderAPIErrorFactory.build(
            api_request=request,
            occurred_at=request.started_at,
        )

        error.full_clean()


@pytest.mark.django_db
class TestPaymentProviderAPIErrorPersistence:
    def test_error_is_persisted(self):
        error = PaymentProviderAPIErrorFactory()

        assert PaymentProviderAPIError.objects.filter(pk=error.pk).exists()

    def test_textual_values_are_normalized_on_save(self):
        error = PaymentProviderAPIErrorFactory(
            error_type=" network ",
            severity=" critical ",
            source=" transport ",
            error_code=" NETWORK_FAILURE ",
            provider_error_code=" PROVIDER_503 ",
            provider_error_type=" provider_network ",
            message=" Provider connection failed ",
            description=" Temporary connection failure ",
            error_parameter=" amount ",
            error_path=" request.payload.amount ",
            correlation_id=" trace-123 ",
        )

        error.refresh_from_db()

        assert error.error_type == PaymentProviderAPIError.ErrorType.NETWORK
        assert error.severity == PaymentProviderAPIError.Severity.CRITICAL
        assert error.source == PaymentProviderAPIError.Source.TRANSPORT
        assert error.error_code == "NETWORK_FAILURE"
        assert error.provider_error_code == "PROVIDER_503"
        assert error.provider_error_type == "provider_network"
        assert error.message == "Provider connection failed"
        assert error.description == "Temporary connection failure"
        assert error.error_parameter == "amount"
        assert error.error_path == "request.payload.amount"
        assert error.correlation_id == "trace-123"

    def test_blank_optional_fields_are_supported(self):
        error = PaymentProviderAPIErrorFactory(
            error_code="",
            provider_error_code="",
            provider_error_type="",
            description="",
            error_parameter="",
            error_path="",
            correlation_id="",
        )

        error.refresh_from_db()

        assert error.error_code == ""
        assert error.provider_error_code == ""
        assert error.provider_error_type == ""
        assert error.description == ""
        assert error.error_parameter == ""
        assert error.error_path == ""
        assert error.correlation_id == ""

    def test_multiple_errors_can_reference_one_request(self):
        request = PaymentProviderAPIRequestFactory()

        first_error = PaymentProviderAPIErrorFactory(
            api_request=request,
            error_code="FIRST_ERROR",
        )
        second_error = PaymentProviderAPIErrorFactory(
            api_request=request,
            error_code="SECOND_ERROR",
        )

        assert request.api_errors.count() == 2
        assert first_error.api_request_id == second_error.api_request_id

    def test_response_deletion_sets_error_response_to_null(self):
        error = PaymentProviderAPIErrorFactory(with_response=True)
        response = error.api_response

        response.delete()
        error.refresh_from_db()

        assert error.api_response is None
        assert error.api_response_id is None

    def test_request_deletion_is_protected(self):
        error = PaymentProviderAPIErrorFactory()
        request = error.api_request

        with pytest.raises(ProtectedError):
            request.delete()

        assert PaymentProviderAPIError.objects.filter(pk=error.pk).exists()

    def test_created_at_is_populated_automatically(self):
        before_creation = timezone.now()
        error = PaymentProviderAPIErrorFactory()
        after_creation = timezone.now()

        assert before_creation <= error.created_at <= after_creation

    def test_uuid_is_used_as_primary_key(self):
        error = PaymentProviderAPIErrorFactory()

        assert isinstance(error.pk, type(error.id))
        assert error.pk.version == 4


@pytest.mark.django_db
class TestPaymentProviderAPIErrorModelMetadata:
    def test_model_ordering(self):
        assert PaymentProviderAPIError._meta.ordering == (
            "-occurred_at",
            "-created_at",
        )

    def test_model_verbose_names(self):
        assert str(PaymentProviderAPIError._meta.verbose_name) == (
            "Payment Provider API Error"
        )
        assert str(PaymentProviderAPIError._meta.verbose_name_plural) == (
            "Payment Provider API Errors"
        )

    def test_expected_indexes_are_defined(self):
        index_names = {
            index.name
            for index in PaymentProviderAPIError._meta.indexes
        }

        assert index_names == {
            "ppaerr_request_time_idx",
            "ppaerr_response_time_idx",
            "ppaerr_type_time_idx",
            "ppaerr_severity_time_idx",
            "ppaerr_source_time_idx",
            "ppaerr_code_time_idx",
            "ppaerr_provider_code_idx",
            "ppaerr_retryable_time_idx",
            "ppaerr_correlation_idx",
        }

    def test_expected_database_constraints_are_defined(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentProviderAPIError._meta.constraints
        }

        assert constraint_names == {
            "ppaerr_type_valid",
            "ppaerr_severity_valid",
            "ppaerr_source_valid",
        }

    def test_foreign_key_deletion_behaviors(self):
        request_field = PaymentProviderAPIError._meta.get_field("api_request")
        response_field = PaymentProviderAPIError._meta.get_field("api_response")

        assert request_field.remote_field.on_delete.__name__ == "PROTECT"
        assert response_field.remote_field.on_delete.__name__ == "SET_NULL"
        assert response_field.null is True
        assert response_field.blank is True

    def test_related_names(self):
        request_field = PaymentProviderAPIError._meta.get_field("api_request")
        response_field = PaymentProviderAPIError._meta.get_field("api_response")

        assert request_field.remote_field.related_name == "api_errors"
        assert response_field.remote_field.related_name == "api_errors"


@pytest.mark.django_db
class TestPaymentProviderAPIErrorDatabaseConstraints:
    def test_invalid_error_type_is_rejected_by_database(self):
        error = PaymentProviderAPIErrorFactory.build(
            error_type="INVALID_TYPE"
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderAPIError.objects.create(
                    api_request=error.api_request,
                    error_type=error.error_type,
                    severity=error.severity,
                    source=error.source,
                    message=error.message,
                    occurred_at=error.occurred_at,
                )

    def test_invalid_severity_is_rejected_by_database(self):
        error = PaymentProviderAPIErrorFactory.build(
            severity="INVALID"
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderAPIError.objects.create(
                    api_request=error.api_request,
                    error_type=error.error_type,
                    severity=error.severity,
                    source=error.source,
                    message=error.message,
                    occurred_at=error.occurred_at,
                )

    def test_invalid_source_is_rejected_by_database(self):
        error = PaymentProviderAPIErrorFactory.build(
            source="INVALID"
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderAPIError.objects.create(
                    api_request=error.api_request,
                    error_type=error.error_type,
                    severity=error.severity,
                    source=error.source,
                    message=error.message,
                    occurred_at=error.occurred_at,
                )