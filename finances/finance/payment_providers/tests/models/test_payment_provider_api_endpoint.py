import uuid

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from core.finance.payment_providers.models.provider_api.payment_provider_api_endpoint import (
    PaymentProviderAPIEndpoint,
)
from core.finance.payment_providers.tests.factories.payment_provider_api_endpoint_factory import (
    PaymentProviderAPIEndpointFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderAPIEndpointFactory:
    def test_factory_creates_valid_endpoint(self):
        endpoint = PaymentProviderAPIEndpointFactory()

        assert isinstance(endpoint, PaymentProviderAPIEndpoint)
        assert endpoint.pk is not None
        assert endpoint.payment_provider is not None
        assert endpoint.code.startswith("api-endpoint-")
        assert endpoint.name
        assert endpoint.endpoint_url.startswith("https://")
        assert endpoint.http_method == PaymentProviderAPIEndpoint.HTTPMethod.POST
        assert endpoint.environment == PaymentProviderAPIEndpoint.Environment.TEST
        assert endpoint.is_active is True

    def test_factory_generates_unique_codes(self):
        first = PaymentProviderAPIEndpointFactory()
        second = PaymentProviderAPIEndpointFactory(
            payment_provider=first.payment_provider,
        )

        assert first.code != second.code

    def test_factory_supports_inactive_trait(self):
        endpoint = PaymentProviderAPIEndpointFactory(inactive=True)

        assert endpoint.is_active is False

    def test_factory_supports_live_environment_trait(self):
        endpoint = PaymentProviderAPIEndpointFactory(live=True)

        assert endpoint.environment == PaymentProviderAPIEndpoint.Environment.LIVE

    def test_factory_supports_http_method_traits(self):
        endpoint = PaymentProviderAPIEndpointFactory(get_request=True)

        assert endpoint.http_method == PaymentProviderAPIEndpoint.HTTPMethod.GET

    def test_factory_supports_configuration_traits(self):
        endpoint = PaymentProviderAPIEndpointFactory(
            with_headers=True,
            with_query_params=True,
            with_metadata=True,
        )

        assert "Accept" in endpoint.default_headers
        assert endpoint.default_query_params["format"] == "json"
        assert endpoint.metadata["source"] == "factory"

    def test_factory_can_override_model_fields(self):
        endpoint = PaymentProviderAPIEndpointFactory(
            code="custom-endpoint",
            name="Custom Endpoint",
            timeout_seconds=90,
            retry_attempts=4,
            retry_delay_seconds=5,
            is_active=False,
        )

        assert endpoint.code == "custom-endpoint"
        assert endpoint.name == "Custom Endpoint"
        assert endpoint.timeout_seconds == 90
        assert endpoint.retry_attempts == 4
        assert endpoint.retry_delay_seconds == 5
        assert endpoint.is_active is False


class TestPaymentProviderAPIEndpointModel:
    def test_primary_key_is_uuid(self):
        endpoint = PaymentProviderAPIEndpointFactory()

        assert isinstance(endpoint.pk, uuid.UUID)

    def test_default_values(self):
        endpoint = PaymentProviderAPIEndpointFactory()

        assert endpoint.http_method == PaymentProviderAPIEndpoint.HTTPMethod.POST
        assert endpoint.environment == PaymentProviderAPIEndpoint.Environment.TEST
        assert endpoint.timeout_seconds == 30
        assert endpoint.retry_attempts == 2
        assert endpoint.retry_delay_seconds == 1
        assert endpoint.default_headers
        assert endpoint.default_query_params == {}
        assert endpoint.is_active is True
        assert endpoint.metadata == {}

    def test_payment_provider_relationship(self):
        endpoint = PaymentProviderAPIEndpointFactory()

        assert endpoint.payment_provider.api_endpoints.filter(
            pk=endpoint.pk
        ).exists()

    def test_string_representation(self):
        endpoint = PaymentProviderAPIEndpointFactory()

        assert str(endpoint) == (
            f"{endpoint.payment_provider.name} - "
            f"{endpoint.name} ({endpoint.environment})"
        )

    def test_save_normalizes_identity_fields(self):
        endpoint = PaymentProviderAPIEndpointFactory.build(
            code="  CUSTOM-Endpoint  ",
            name="  Custom Endpoint  ",
            endpoint_url="  https://api.example.com/custom  ",
            api_version="  v2  ",
            http_method="get",
            environment="live",
        )

        endpoint.save()

        assert endpoint.code == "custom-endpoint"
        assert endpoint.name == "Custom Endpoint"
        assert endpoint.endpoint_url == "https://api.example.com/custom"
        assert endpoint.api_version == "v2"
        assert endpoint.http_method == "GET"
        assert endpoint.environment == "LIVE"

    def test_default_json_fields_are_independent(self):
        first = PaymentProviderAPIEndpointFactory()
        second = PaymentProviderAPIEndpointFactory()

        first.default_headers["X-Test"] = "first"
        first.default_query_params["page"] = 1
        first.metadata["source"] = "first"
        first.save()

        second.refresh_from_db()

        assert second.default_headers.get("X-Test") is None
        assert second.default_query_params == {}
        assert second.metadata == {}

    def test_created_and_updated_timestamps_are_populated(self):
        endpoint = PaymentProviderAPIEndpointFactory()

        assert endpoint.created_at is not None
        assert endpoint.updated_at is not None

    def test_endpoint_can_be_deactivated(self):
        endpoint = PaymentProviderAPIEndpointFactory()
        endpoint.is_active = False
        endpoint.save()
        endpoint.refresh_from_db()

        assert endpoint.is_active is False

    def test_endpoint_can_be_assigned_to_another_provider(self):
        endpoint = PaymentProviderAPIEndpointFactory()
        another_provider = PaymentProviderFactory()

        endpoint.payment_provider = another_provider
        endpoint.save()
        endpoint.refresh_from_db()

        assert endpoint.payment_provider == another_provider

    def test_provider_deletion_is_protected(self):
        endpoint = PaymentProviderAPIEndpointFactory()
        provider = endpoint.payment_provider

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                provider.delete()

        assert PaymentProviderAPIEndpoint.objects.filter(
            pk=endpoint.pk
        ).exists()

    def test_model_ordering(self):
        provider = PaymentProviderFactory()

        later = PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment=PaymentProviderAPIEndpoint.Environment.TEST,
            display_order=20,
            name="Later Endpoint",
        )
        earlier = PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment=PaymentProviderAPIEndpoint.Environment.TEST,
            display_order=10,
            name="Earlier Endpoint",
        )

        ordered = list(
            PaymentProviderAPIEndpoint.objects.filter(
                payment_provider=provider,
            )
        )

        assert ordered.index(earlier) < ordered.index(later)


class TestPaymentProviderAPIEndpointValidation:
    def test_full_clean_accepts_valid_endpoint(self):
        endpoint = PaymentProviderAPIEndpointFactory.build()

        endpoint.full_clean()

    def test_clean_normalizes_code(self):
        endpoint = PaymentProviderAPIEndpointFactory.build(
            code="  MY-CUSTOM-ENDPOINT  ",
        )

        endpoint.clean()

        assert endpoint.code == "my-custom-endpoint"

    def test_clean_normalizes_name(self):
        endpoint = PaymentProviderAPIEndpointFactory.build(
            name="  Transfers Endpoint  ",
        )

        endpoint.clean()

        assert endpoint.name == "Transfers Endpoint"

    @pytest.mark.parametrize(
        "http_method",
        PaymentProviderAPIEndpoint.HTTPMethod.values,
    )
    def test_full_clean_accepts_supported_http_methods(self, http_method):
        endpoint = PaymentProviderAPIEndpointFactory.build(
            http_method=http_method,
        )

        endpoint.full_clean()

    @pytest.mark.parametrize(
        "environment",
        PaymentProviderAPIEndpoint.Environment.values,
    )
    def test_full_clean_accepts_supported_environments(self, environment):
        endpoint = PaymentProviderAPIEndpointFactory.build(
            environment=environment,
        )

        endpoint.full_clean()

    def test_clean_rejects_invalid_http_method(self):
        endpoint = PaymentProviderAPIEndpointFactory.build(
            http_method="TRACE",
        )

        with pytest.raises(ValidationError) as exc_info:
            endpoint.clean()

        assert "http_method" in exc_info.value.message_dict

    def test_clean_rejects_invalid_environment(self):
        endpoint = PaymentProviderAPIEndpointFactory.build(
            environment="STAGING",
        )

        with pytest.raises(ValidationError) as exc_info:
            endpoint.clean()

        assert "environment" in exc_info.value.message_dict

    def test_full_clean_rejects_invalid_code_format(self):
        endpoint = PaymentProviderAPIEndpointFactory.build(
            code="Invalid Code!",
        )

        with pytest.raises(ValidationError) as exc_info:
            endpoint.full_clean()

        assert "code" in exc_info.value.message_dict

    def test_clean_rejects_whitespace_only_code(self):
        endpoint = PaymentProviderAPIEndpointFactory.build(
            code="   ",
        )

        with pytest.raises(ValidationError) as exc_info:
            endpoint.clean()

        assert "code" in exc_info.value.message_dict

    def test_clean_rejects_whitespace_only_name(self):
        endpoint = PaymentProviderAPIEndpointFactory.build(
            name="   ",
        )

        with pytest.raises(ValidationError) as exc_info:
            endpoint.clean()

        assert "name" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("default_headers", []),
            ("default_headers", "invalid"),
            ("default_query_params", []),
            ("default_query_params", "invalid"),
            ("metadata", []),
            ("metadata", "invalid"),
        ],
    )
    def test_clean_requires_json_object_fields(self, field, value):
        endpoint = PaymentProviderAPIEndpointFactory.build()
        setattr(endpoint, field, value)

        with pytest.raises(ValidationError) as exc_info:
            endpoint.clean()

        assert field in exc_info.value.message_dict

    @pytest.mark.parametrize(
        ("timeout_seconds", "valid"),
        [
            (0, False),
            (1, True),
            (30, True),
            (300, True),
            (301, False),
        ],
    )
    def test_full_clean_validates_timeout(self, timeout_seconds, valid):
        endpoint = PaymentProviderAPIEndpointFactory.build(
            timeout_seconds=timeout_seconds,
        )

        if valid:
            endpoint.full_clean()
        else:
            with pytest.raises(ValidationError) as exc_info:
                endpoint.full_clean()

            assert "timeout_seconds" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        ("retry_attempts", "valid"),
        [
            (0, True),
            (2, True),
            (10, True),
            (11, False),
        ],
    )
    def test_full_clean_validates_retry_attempts(self, retry_attempts, valid):
        endpoint = PaymentProviderAPIEndpointFactory.build(
            retry_attempts=retry_attempts,
        )

        if valid:
            endpoint.full_clean()
        else:
            with pytest.raises(ValidationError) as exc_info:
                endpoint.full_clean()

            assert "retry_attempts" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        ("retry_delay_seconds", "valid"),
        [
            (0, True),
            (1, True),
            (300, True),
            (301, False),
        ],
    )
    def test_full_clean_validates_retry_delay(self, retry_delay_seconds, valid):
        endpoint = PaymentProviderAPIEndpointFactory.build(
            retry_delay_seconds=retry_delay_seconds,
        )

        if valid:
            endpoint.full_clean()
        else:
            with pytest.raises(ValidationError) as exc_info:
                endpoint.full_clean()

            assert "retry_delay_seconds" in exc_info.value.message_dict

    def test_test_environment_requires_provider_test_mode_support(self):
        provider = PaymentProviderFactory(
            test_only=False,
            live_only=True,
        )
        endpoint = PaymentProviderAPIEndpointFactory.build(
            payment_provider=provider,
            environment=PaymentProviderAPIEndpoint.Environment.TEST,
        )

        with pytest.raises(ValidationError) as exc_info:
            endpoint.clean()

        assert "environment" in exc_info.value.message_dict

    def test_live_environment_requires_provider_live_mode_support(self):
        provider = PaymentProviderFactory(
            test_only=True,
            live_only=False,
        )
        endpoint = PaymentProviderAPIEndpointFactory.build(
            payment_provider=provider,
            environment=PaymentProviderAPIEndpoint.Environment.LIVE,
        )

        with pytest.raises(ValidationError) as exc_info:
            endpoint.clean()

        assert "environment" in exc_info.value.message_dict

    def test_test_environment_accepts_provider_with_test_support(self):
        provider = PaymentProviderFactory(test_only=True)
        endpoint = PaymentProviderAPIEndpointFactory.build(
            payment_provider=provider,
            environment=PaymentProviderAPIEndpoint.Environment.TEST,
        )

        endpoint.clean()

    def test_live_environment_accepts_provider_with_live_support(self):
        provider = PaymentProviderFactory(live_only=True)
        endpoint = PaymentProviderAPIEndpointFactory.build(
            payment_provider=provider,
            environment=PaymentProviderAPIEndpoint.Environment.LIVE,
        )

        endpoint.clean()


class TestPaymentProviderAPIEndpointConstraints:
    def test_code_must_be_unique_per_provider_and_environment(self):
        endpoint = PaymentProviderAPIEndpointFactory()
        duplicate = PaymentProviderAPIEndpointFactory.build(
            payment_provider=endpoint.payment_provider,
            environment=endpoint.environment,
            code=endpoint.code,
        )

        with pytest.raises(ValidationError) as exc_info:
            duplicate.full_clean()

        assert "__all__" in exc_info.value.message_dict

    def test_same_code_is_allowed_for_different_providers(self):
        first = PaymentProviderAPIEndpointFactory()
        second = PaymentProviderAPIEndpointFactory(
            code=first.code,
            environment=first.environment,
        )

        assert first.code == second.code
        assert first.payment_provider_id != second.payment_provider_id

    def test_same_code_is_allowed_in_different_environments(self):
        endpoint = PaymentProviderAPIEndpointFactory(
            environment=PaymentProviderAPIEndpoint.Environment.TEST,
        )
        live_endpoint = PaymentProviderAPIEndpointFactory(
            payment_provider=endpoint.payment_provider,
            environment=PaymentProviderAPIEndpoint.Environment.LIVE,
            code=endpoint.code,
        )

        assert endpoint.code == live_endpoint.code
        assert endpoint.environment != live_endpoint.environment

    def test_database_rejects_duplicate_provider_environment_code(self):
        endpoint = PaymentProviderAPIEndpointFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderAPIEndpoint.objects.create(
                    payment_provider=endpoint.payment_provider,
                    code=endpoint.code,
                    name="Duplicate Endpoint",
                    endpoint_url="https://api.example.com/duplicate",
                    http_method=PaymentProviderAPIEndpoint.HTTPMethod.POST,
                    environment=endpoint.environment,
                )

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("timeout_seconds", 0),
            ("timeout_seconds", 301),
            ("retry_attempts", 11),
            ("retry_delay_seconds", 301),
        ],
    )
    def test_database_rejects_values_outside_check_constraints(
        self,
        field,
        value,
    ):
        endpoint = PaymentProviderAPIEndpointFactory()
        values = {
            "payment_provider": endpoint.payment_provider,
            "code": f"invalid-{field}-{value}",
            "name": "Invalid Configuration Endpoint",
            "endpoint_url": "https://api.example.com/invalid",
            "http_method": PaymentProviderAPIEndpoint.HTTPMethod.POST,
            "environment": PaymentProviderAPIEndpoint.Environment.TEST,
            field: value,
        }

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderAPIEndpoint.objects.create(**values)

    def test_database_allows_boundary_timeout_values(self):
        provider = PaymentProviderFactory()

        minimum = PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            timeout_seconds=1,
        )
        maximum = PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            timeout_seconds=300,
        )

        assert minimum.timeout_seconds == 1
        assert maximum.timeout_seconds == 300

    def test_database_allows_maximum_retry_attempts(self):
        endpoint = PaymentProviderAPIEndpointFactory(
            retry_attempts=10,
        )

        assert endpoint.retry_attempts == 10

    def test_database_allows_maximum_retry_delay(self):
        endpoint = PaymentProviderAPIEndpointFactory(
            retry_delay_seconds=300,
        )

        assert endpoint.retry_delay_seconds == 300