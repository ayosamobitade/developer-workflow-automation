import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.provider_api.payment_provider_api_error import (
    PaymentProviderAPIError,
)
from core.finance.payment_providers.tests.factories.payment_provider_api_request_factory import (
    PaymentProviderAPIRequestFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_api_response_factory import (
    PaymentProviderAPIResponseFactory,
)


class PaymentProviderAPIErrorFactory(DjangoModelFactory):
    class Meta:
        model = PaymentProviderAPIError

    api_request = factory.SubFactory(PaymentProviderAPIRequestFactory)
    api_response = None

    error_type = PaymentProviderAPIError.ErrorType.UNKNOWN
    severity = PaymentProviderAPIError.Severity.ERROR
    source = PaymentProviderAPIError.Source.UNKNOWN

    error_code = factory.Sequence(
        lambda n: f"API_ERROR_{n}"
    )
    provider_error_code = ""
    provider_error_type = ""

    message = "Payment provider API request failed."
    description = ""
    error_parameter = ""
    error_path = ""

    details = factory.LazyFunction(dict)
    is_retryable = False
    occurred_at = factory.LazyFunction(timezone.now)
    correlation_id = factory.Sequence(
        lambda n: f"api-error-correlation-{n}"
    )
    metadata = factory.LazyFunction(dict)

    class Params:
        validation = factory.Trait(
            error_type=PaymentProviderAPIError.ErrorType.VALIDATION,
            severity=PaymentProviderAPIError.Severity.WARNING,
            source=PaymentProviderAPIError.Source.VALIDATOR,
            error_code="VALIDATION_ERROR",
            message="The request contains invalid parameters.",
            description="One or more request fields failed validation.",
            error_parameter="amount",
            error_path="request.payload.amount",
            details=factory.LazyFunction(
                lambda: {
                    "field": "amount",
                    "reason": "must_be_positive",
                }
            ),
        )

        authentication = factory.Trait(
            error_type=PaymentProviderAPIError.ErrorType.AUTHENTICATION,
            severity=PaymentProviderAPIError.Severity.CRITICAL,
            source=PaymentProviderAPIError.Source.PROVIDER,
            error_code="AUTHENTICATION_FAILED",
            provider_error_code="AUTH_001",
            provider_error_type="invalid_credentials",
            message="The provider rejected the authentication request.",
        )

        authorization = factory.Trait(
            error_type=PaymentProviderAPIError.ErrorType.AUTHORIZATION,
            severity=PaymentProviderAPIError.Severity.ERROR,
            source=PaymentProviderAPIError.Source.PROVIDER,
            error_code="AUTHORIZATION_FAILED",
            provider_error_code="AUTHZ_001",
            message="The provider rejected the requested operation.",
        )

        not_found = factory.Trait(
            error_type=PaymentProviderAPIError.ErrorType.NOT_FOUND,
            severity=PaymentProviderAPIError.Severity.WARNING,
            source=PaymentProviderAPIError.Source.PROVIDER,
            error_code="RESOURCE_NOT_FOUND",
            provider_error_code="NOT_FOUND",
            message="The requested provider resource was not found.",
        )

        conflict = factory.Trait(
            error_type=PaymentProviderAPIError.ErrorType.CONFLICT,
            severity=PaymentProviderAPIError.Severity.WARNING,
            source=PaymentProviderAPIError.Source.PROVIDER,
            error_code="RESOURCE_CONFLICT",
            provider_error_code="CONFLICT",
            message="The provider reported a conflicting operation.",
        )

        rate_limit = factory.Trait(
            error_type=PaymentProviderAPIError.ErrorType.RATE_LIMIT,
            severity=PaymentProviderAPIError.Severity.WARNING,
            source=PaymentProviderAPIError.Source.PROVIDER,
            error_code="RATE_LIMIT_EXCEEDED",
            provider_error_code="RATE_LIMIT",
            message="The provider rate limit was exceeded.",
            is_retryable=True,
        )

        business = factory.Trait(
            error_type=PaymentProviderAPIError.ErrorType.BUSINESS,
            severity=PaymentProviderAPIError.Severity.ERROR,
            source=PaymentProviderAPIError.Source.PROVIDER,
            error_code="BUSINESS_RULE_VIOLATION",
            message="The provider rejected the operation due to a business rule.",
        )

        network = factory.Trait(
            error_type=PaymentProviderAPIError.ErrorType.NETWORK,
            severity=PaymentProviderAPIError.Severity.ERROR,
            source=PaymentProviderAPIError.Source.TRANSPORT,
            error_code="NETWORK_ERROR",
            message="A network error occurred while contacting the provider.",
            is_retryable=True,
        )

        timeout = factory.Trait(
            error_type=PaymentProviderAPIError.ErrorType.TIMEOUT,
            severity=PaymentProviderAPIError.Severity.ERROR,
            source=PaymentProviderAPIError.Source.TRANSPORT,
            error_code="REQUEST_TIMEOUT",
            message="The provider API request timed out.",
            is_retryable=True,
        )

        server = factory.Trait(
            error_type=PaymentProviderAPIError.ErrorType.SERVER,
            severity=PaymentProviderAPIError.Severity.CRITICAL,
            source=PaymentProviderAPIError.Source.PROVIDER,
            error_code="PROVIDER_SERVER_ERROR",
            message="The provider returned an internal server error.",
            is_retryable=True,
        )

        configuration = factory.Trait(
            error_type=PaymentProviderAPIError.ErrorType.CONFIGURATION,
            severity=PaymentProviderAPIError.Severity.CRITICAL,
            source=PaymentProviderAPIError.Source.SYSTEM,
            error_code="PROVIDER_CONFIGURATION_ERROR",
            message="The provider integration is incorrectly configured.",
        )

        parsing = factory.Trait(
            error_type=PaymentProviderAPIError.ErrorType.PARSING,
            severity=PaymentProviderAPIError.Severity.ERROR,
            source=PaymentProviderAPIError.Source.PARSER,
            error_code="RESPONSE_PARSING_ERROR",
            message="The provider response could not be parsed.",
        )

        request_error = factory.Trait(
            error_type=PaymentProviderAPIError.ErrorType.REQUEST,
            severity=PaymentProviderAPIError.Severity.ERROR,
            source=PaymentProviderAPIError.Source.CLIENT,
            error_code="REQUEST_EXECUTION_ERROR",
            message="The API request could not be executed.",
        )

        informational = factory.Trait(
            severity=PaymentProviderAPIError.Severity.INFO,
        )

        warning = factory.Trait(
            severity=PaymentProviderAPIError.Severity.WARNING,
        )

        critical = factory.Trait(
            severity=PaymentProviderAPIError.Severity.CRITICAL,
        )

        provider = factory.Trait(
            source=PaymentProviderAPIError.Source.PROVIDER,
        )

        client = factory.Trait(
            source=PaymentProviderAPIError.Source.CLIENT,
        )

        transport = factory.Trait(
            source=PaymentProviderAPIError.Source.TRANSPORT,
        )

        validator = factory.Trait(
            source=PaymentProviderAPIError.Source.VALIDATOR,
        )

        parser = factory.Trait(
            source=PaymentProviderAPIError.Source.PARSER,
        )

        system = factory.Trait(
            source=PaymentProviderAPIError.Source.SYSTEM,
        )

        retryable = factory.Trait(
            is_retryable=True,
        )

        with_provider_error = factory.Trait(
            provider_error_code=factory.Sequence(
                lambda n: f"PROVIDER_ERROR_{n}"
            ),
            provider_error_type="provider_error",
        )

        with_response = factory.Trait(
            api_response=factory.SubFactory(
                PaymentProviderAPIResponseFactory,
                api_request=factory.SelfAttribute("..api_request"),
                client_error=True,
            ),
        )

        with_successful_response = factory.Trait(
            api_response=factory.SubFactory(
                PaymentProviderAPIResponseFactory,
                api_request=factory.SelfAttribute("..api_request"),
                successful=True,
            ),
        )

        with_details = factory.Trait(
            details=factory.LazyFunction(
                lambda: {
                    "field": "amount",
                    "reason": "invalid_value",
                    "expected": "positive_number",
                    "received_type": "string",
                }
            ),
        )

        with_metadata = factory.Trait(
            metadata=factory.LazyFunction(
                lambda: {
                    "component": "payment_service",
                    "operation": "charge",
                    "diagnostic_version": 1,
                }
            ),
        )

        with_description = factory.Trait(
            description=(
                "The provider could not complete the operation because "
                "the submitted request did not satisfy its requirements."
            ),
        )

        with_parameter = factory.Trait(
            error_parameter="amount",
        )

        with_path = factory.Trait(
            error_path="request.payload.amount",
        )

        with_correlation_id = factory.Trait(
            correlation_id=factory.Sequence(
                lambda n: f"provider-error-trace-{n}"
            ),
        )

        with_all_diagnostics = factory.Trait(
            details=factory.LazyFunction(
                lambda: {
                    "field": "amount",
                    "reason": "invalid_value",
                    "expected": "positive_number",
                }
            ),
            metadata=factory.LazyFunction(
                lambda: {
                    "component": "payment_service",
                    "operation": "charge",
                }
            ),
            description=(
                "The provider rejected the request after validating "
                "the submitted transaction details."
            ),
            error_parameter="amount",
            error_path="request.payload.amount",
            provider_error_code="INVALID_AMOUNT",
            provider_error_type="validation_error",
        )