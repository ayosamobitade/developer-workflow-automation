import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_api.payment_provider_api_endpoint import (
    PaymentProviderAPIEndpoint,
)
from core.finance.payment_providers.services.provider_api.payment_provider_api_endpoint_service import (
    ENDPOINT_UPDATE_FIELDS,
    activate_payment_provider_api_endpoint,
    create_payment_provider_api_endpoint,
    deactivate_payment_provider_api_endpoint,
    delete_payment_provider_api_endpoint,
    get_or_raise_payment_provider_api_endpoint,
    get_or_raise_payment_provider_api_endpoint_by_code,
    resolve_payment_provider_api_endpoint,
    update_payment_provider_api_endpoint,
)
from core.finance.payment_providers.tests.factories.payment_provider_api_endpoint_factory import (
    PaymentProviderAPIEndpointFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


pytestmark = pytest.mark.django_db


def missing_endpoint_id():
    return "00000000-0000-0000-0000-000000000000"


class TestCreatePaymentProviderAPIEndpoint:
    def test_creates_endpoint_with_required_fields(self):
        provider = PaymentProviderFactory()

        endpoint = create_payment_provider_api_endpoint(
            payment_provider=provider,
            code="payment-initiation",
            name="Payment Initiation",
            endpoint_url="https://api.example.com/payments",
        )

        assert endpoint.pk is not None
        assert endpoint.payment_provider == provider
        assert endpoint.code == "payment-initiation"
        assert endpoint.name == "Payment Initiation"
        assert endpoint.endpoint_url == "https://api.example.com/payments"
        assert endpoint.http_method == PaymentProviderAPIEndpoint.HTTPMethod.POST
        assert endpoint.environment == PaymentProviderAPIEndpoint.Environment.TEST
        assert endpoint.is_active is True
        assert PaymentProviderAPIEndpoint.objects.filter(pk=endpoint.pk).exists()

    def test_normalizes_endpoint_fields(self):
        provider = PaymentProviderFactory()

        endpoint = create_payment_provider_api_endpoint(
            payment_provider=provider,
            code="  PAYMENT-INITIATION  ",
            name="  Payment Initiation  ",
            endpoint_url=" https://api.example.com/payments ",
            http_method=" post ",
            environment=" test ",
            api_version=" v2 ",
        )

        assert endpoint.code == "payment-initiation"
        assert endpoint.name == "Payment Initiation"
        assert endpoint.endpoint_url == "https://api.example.com/payments"
        assert endpoint.http_method == "POST"
        assert endpoint.environment == "TEST"
        assert endpoint.api_version == "v2"

    def test_creates_endpoint_with_optional_configuration(self):
        provider = PaymentProviderFactory()
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        query_params = {"format": "json", "version": "2"}
        metadata = {"category": "payments"}

        endpoint = create_payment_provider_api_endpoint(
            payment_provider=provider,
            code="payment-status",
            name="Payment Status",
            endpoint_url="https://api.example.com/payments/status",
            description="Checks payment status.",
            http_method="GET",
            environment="LIVE",
            api_version="v2",
            timeout_seconds=60,
            retry_attempts=3,
            retry_delay_seconds=5,
            default_headers=headers,
            default_query_params=query_params,
            is_active=False,
            display_order=10,
            metadata=metadata,
        )

        assert endpoint.description == "Checks payment status."
        assert endpoint.http_method == "GET"
        assert endpoint.environment == "LIVE"
        assert endpoint.api_version == "v2"
        assert endpoint.timeout_seconds == 60
        assert endpoint.retry_attempts == 3
        assert endpoint.retry_delay_seconds == 5
        assert endpoint.default_headers == headers
        assert endpoint.default_query_params == query_params
        assert endpoint.is_active is False
        assert endpoint.display_order == 10
        assert endpoint.metadata == metadata

    def test_rejects_invalid_http_method(self):
        provider = PaymentProviderFactory()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_api_endpoint(
                payment_provider=provider,
                code="invalid-method",
                name="Invalid Method",
                endpoint_url="https://api.example.com/payments",
                http_method="CONNECT",
            )

        assert "http_method" in exc_info.value.message_dict

    def test_rejects_invalid_environment(self):
        provider = PaymentProviderFactory()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_api_endpoint(
                payment_provider=provider,
                code="invalid-environment",
                name="Invalid Environment",
                endpoint_url="https://api.example.com/payments",
                environment="STAGING",
            )

        assert "environment" in exc_info.value.message_dict

    def test_rejects_test_environment_when_provider_does_not_support_it(self):
        provider = PaymentProviderFactory(is_test_mode_supported=False)

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_api_endpoint(
                payment_provider=provider,
                code="unsupported-test",
                name="Unsupported Test",
                endpoint_url="https://api.example.com/payments",
                environment="TEST",
            )

        assert "environment" in exc_info.value.message_dict

    def test_rejects_live_environment_when_provider_does_not_support_it(self):
        provider = PaymentProviderFactory(is_live_mode_supported=False)

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_api_endpoint(
                payment_provider=provider,
                code="unsupported-live",
                name="Unsupported Live",
                endpoint_url="https://api.example.com/payments",
                environment="LIVE",
            )

        assert "environment" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("timeout_seconds", 0),
            ("timeout_seconds", 301),
            ("retry_attempts", 11),
            ("retry_delay_seconds", 301),
        ],
    )
    def test_rejects_invalid_retry_and_timeout_settings(self, field, value):
        provider = PaymentProviderFactory()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_api_endpoint(
                payment_provider=provider,
                code=f"invalid-{field}-{value}",
                name="Invalid Configuration",
                endpoint_url="https://api.example.com/payments",
                **{field: value},
            )

        assert field in exc_info.value.message_dict

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("default_headers", ["not", "a", "dictionary"]),
            ("default_query_params", "not-a-dictionary"),
            ("metadata", None),
        ],
    )
    def test_rejects_non_dictionary_json_configuration(self, field, value):
        provider = PaymentProviderFactory()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_api_endpoint(
                payment_provider=provider,
                code=f"invalid-json-{field}",
                name="Invalid JSON Configuration",
                endpoint_url="https://api.example.com/payments",
                **{field: value},
            )

        assert field in exc_info.value.message_dict

    def test_rejects_invalid_endpoint_url(self):
        provider = PaymentProviderFactory()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_api_endpoint(
                payment_provider=provider,
                code="invalid-url",
                name="Invalid URL",
                endpoint_url="not-a-valid-url",
            )

        assert "endpoint_url" in exc_info.value.message_dict

    def test_rejects_blank_endpoint_code(self):
        provider = PaymentProviderFactory()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_api_endpoint(
                payment_provider=provider,
                code="   ",
                name="Blank Code",
                endpoint_url="https://api.example.com/payments",
            )

        assert "code" in exc_info.value.message_dict

    def test_rejects_blank_endpoint_name(self):
        provider = PaymentProviderFactory()

        with pytest.raises(ValidationError) as exc_info:
            create_payment_provider_api_endpoint(
                payment_provider=provider,
                code="blank-name",
                name="   ",
                endpoint_url="https://api.example.com/payments",
            )

        assert "name" in exc_info.value.message_dict

    def test_rejects_duplicate_code_for_same_provider_and_environment(self):
        provider = PaymentProviderFactory()
        PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="TEST",
            code="duplicate-endpoint",
        )

        with pytest.raises(ValidationError):
            create_payment_provider_api_endpoint(
                payment_provider=provider,
                code="duplicate-endpoint",
                name="Duplicate Endpoint",
                endpoint_url="https://api.example.com/duplicate",
                environment="TEST",
            )

    def test_allows_same_code_for_different_environments(self):
        provider = PaymentProviderFactory()

        test_endpoint = create_payment_provider_api_endpoint(
            payment_provider=provider,
            code="shared-endpoint",
            name="Test Endpoint",
            endpoint_url="https://test.example.com/payments",
            environment="TEST",
        )
        live_endpoint = create_payment_provider_api_endpoint(
            payment_provider=provider,
            code="shared-endpoint",
            name="Live Endpoint",
            endpoint_url="https://live.example.com/payments",
            environment="LIVE",
        )

        assert test_endpoint.pk != live_endpoint.pk

    def test_allows_same_code_for_different_providers(self):
        provider_one = PaymentProviderFactory()
        provider_two = PaymentProviderFactory()

        endpoint_one = create_payment_provider_api_endpoint(
            payment_provider=provider_one,
            code="shared-endpoint",
            name="Provider One Endpoint",
            endpoint_url="https://one.example.com/payments",
        )
        endpoint_two = create_payment_provider_api_endpoint(
            payment_provider=provider_two,
            code="shared-endpoint",
            name="Provider Two Endpoint",
            endpoint_url="https://two.example.com/payments",
        )

        assert endpoint_one.pk != endpoint_two.pk

    def test_does_not_persist_endpoint_when_validation_fails(self):
        provider = PaymentProviderFactory()

        with pytest.raises(ValidationError):
            create_payment_provider_api_endpoint(
                payment_provider=provider,
                code="invalid-endpoint",
                name="Invalid Endpoint",
                endpoint_url="invalid-url",
            )

        assert not PaymentProviderAPIEndpoint.objects.filter(
            payment_provider=provider,
            code="invalid-endpoint",
        ).exists()


class TestUpdatePaymentProviderAPIEndpoint:
    def test_updates_endpoint_fields(self):
        endpoint = PaymentProviderAPIEndpointFactory()

        updated = update_payment_provider_api_endpoint(
            endpoint_id=endpoint.pk,
            name="Updated Payment Endpoint",
            description="Updated description.",
            endpoint_url="https://api.example.com/updated-payments",
            http_method="GET",
            api_version="v3",
            timeout_seconds=90,
            retry_attempts=4,
            retry_delay_seconds=10,
            display_order=20,
        )

        endpoint.refresh_from_db()

        assert updated.pk == endpoint.pk
        assert endpoint.name == "Updated Payment Endpoint"
        assert endpoint.description == "Updated description."
        assert endpoint.endpoint_url == "https://api.example.com/updated-payments"
        assert endpoint.http_method == "GET"
        assert endpoint.api_version == "v3"
        assert endpoint.timeout_seconds == 90
        assert endpoint.retry_attempts == 4
        assert endpoint.retry_delay_seconds == 10
        assert endpoint.display_order == 20

    def test_updates_json_configuration(self):
        endpoint = PaymentProviderAPIEndpointFactory()

        headers = {"Accept": "application/json"}
        query_params = {"format": "json"}
        metadata = {"purpose": "payment-status"}

        update_payment_provider_api_endpoint(
            endpoint_id=endpoint.pk,
            default_headers=headers,
            default_query_params=query_params,
            metadata=metadata,
        )

        endpoint.refresh_from_db()

        assert endpoint.default_headers == headers
        assert endpoint.default_query_params == query_params
        assert endpoint.metadata == metadata

    def test_updates_activation_status(self):
        endpoint = PaymentProviderAPIEndpointFactory(is_active=True)

        update_payment_provider_api_endpoint(
            endpoint_id=endpoint.pk,
            is_active=False,
        )

        endpoint.refresh_from_db()

        assert endpoint.is_active is False

    def test_normalizes_updated_fields(self):
        endpoint = PaymentProviderAPIEndpointFactory()

        update_payment_provider_api_endpoint(
            endpoint_id=endpoint.pk,
            code="  UPDATED-CODE  ",
            name="  Updated Name  ",
            endpoint_url=" https://api.example.com/updated ",
            http_method=" get ",
            environment=" test ",
            api_version=" v4 ",
        )

        endpoint.refresh_from_db()

        assert endpoint.code == "updated-code"
        assert endpoint.name == "Updated Name"
        assert endpoint.endpoint_url == "https://api.example.com/updated"
        assert endpoint.http_method == "GET"
        assert endpoint.environment == "TEST"
        assert endpoint.api_version == "v4"

    def test_rejects_update_without_fields(self):
        endpoint = PaymentProviderAPIEndpointFactory()

        with pytest.raises(ValidationError):
            update_payment_provider_api_endpoint(
                endpoint_id=endpoint.pk,
            )

    @pytest.mark.parametrize(
        "field",
        [
            "id",
            "payment_provider",
            "payment_provider_id",
            "created_at",
            "updated_at",
            "unknown_field",
        ],
    )
    def test_rejects_unsupported_update_fields(self, field):
        endpoint = PaymentProviderAPIEndpointFactory()

        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_api_endpoint(
                endpoint_id=endpoint.pk,
                **{field: "unsupported"},
            )

        assert field in exc_info.value.message_dict

    def test_rejects_multiple_unsupported_fields(self):
        endpoint = PaymentProviderAPIEndpointFactory()

        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_api_endpoint(
                endpoint_id=endpoint.pk,
                id="unsupported",
                payment_provider_id="unsupported",
            )

        assert set(exc_info.value.message_dict) == {
            "id",
            "payment_provider_id",
        }

    def test_rejects_update_for_missing_endpoint(self):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_api_endpoint(
                endpoint_id=missing_endpoint_id(),
                name="Missing Endpoint",
            )

        assert "endpoint_id" in exc_info.value.message_dict

    def test_rejects_invalid_updated_configuration(self):
        endpoint = PaymentProviderAPIEndpointFactory()
        original_timeout = endpoint.timeout_seconds

        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_api_endpoint(
                endpoint_id=endpoint.pk,
                timeout_seconds=500,
            )

        assert "timeout_seconds" in exc_info.value.message_dict

        endpoint.refresh_from_db()
        assert endpoint.timeout_seconds == original_timeout

    def test_rejects_environment_not_supported_by_provider(self):
        provider = PaymentProviderFactory(is_live_mode_supported=False)
        endpoint = PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="TEST",
        )

        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_api_endpoint(
                endpoint_id=endpoint.pk,
                environment="LIVE",
            )

        assert "environment" in exc_info.value.message_dict

        endpoint.refresh_from_db()
        assert endpoint.environment == "TEST"

    def test_rejects_duplicate_code_within_provider_environment(self):
        provider = PaymentProviderFactory()
        endpoint = PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="TEST",
            code="existing-endpoint",
        )
        PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="TEST",
            code="another-endpoint",
        )

        with pytest.raises(ValidationError):
            update_payment_provider_api_endpoint(
                endpoint_id=endpoint.pk,
                code="existing-endpoint",
            )

    def test_does_not_allow_changing_payment_provider(self):
        endpoint = PaymentProviderAPIEndpointFactory()
        other_provider = PaymentProviderFactory()

        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_api_endpoint(
                endpoint_id=endpoint.pk,
                payment_provider=other_provider,
            )

        assert "payment_provider" in exc_info.value.message_dict

        endpoint.refresh_from_db()
        assert endpoint.payment_provider_id != other_provider.pk

    def test_updates_only_requested_fields(self):
        endpoint = PaymentProviderAPIEndpointFactory(
            name="Original Name",
            description="Original Description",
        )
        original_description = endpoint.description

        update_payment_provider_api_endpoint(
            endpoint_id=endpoint.pk,
            name="Changed Name",
        )

        endpoint.refresh_from_db()

        assert endpoint.name == "Changed Name"
        assert endpoint.description == original_description

    def test_updates_updated_at(self):
        endpoint = PaymentProviderAPIEndpointFactory()
        original_updated_at = endpoint.updated_at

        update_payment_provider_api_endpoint(
            endpoint_id=endpoint.pk,
            name="Timestamp Updated Endpoint",
        )

        endpoint.refresh_from_db()

        assert endpoint.updated_at >= original_updated_at

    def test_update_fields_allowlist_matches_expected_model_fields(self):
        assert ENDPOINT_UPDATE_FIELDS == {
            "code",
            "name",
            "description",
            "endpoint_url",
            "http_method",
            "environment",
            "api_version",
            "timeout_seconds",
            "retry_attempts",
            "retry_delay_seconds",
            "default_headers",
            "default_query_params",
            "is_active",
            "display_order",
            "metadata",
        }


class TestActivatePaymentProviderAPIEndpoint:
    def test_activates_inactive_endpoint(self):
        endpoint = PaymentProviderAPIEndpointFactory(is_active=False)

        result = activate_payment_provider_api_endpoint(
            endpoint_id=endpoint.pk,
        )

        endpoint.refresh_from_db()

        assert result.pk == endpoint.pk
        assert endpoint.is_active is True

    def test_activation_is_idempotent(self):
        endpoint = PaymentProviderAPIEndpointFactory(is_active=True)

        result = activate_payment_provider_api_endpoint(
            endpoint_id=endpoint.pk,
        )

        endpoint.refresh_from_db()

        assert result.pk == endpoint.pk
        assert endpoint.is_active is True

    def test_validates_endpoint_configuration_before_activation(self):
        provider = PaymentProviderFactory(is_test_mode_supported=False)
        endpoint = PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="TEST",
            is_active=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            activate_payment_provider_api_endpoint(
                endpoint_id=endpoint.pk,
            )

        assert "environment" in exc_info.value.message_dict

        endpoint.refresh_from_db()
        assert endpoint.is_active is False

    def test_rejects_activation_of_missing_endpoint(self):
        with pytest.raises(ValidationError) as exc_info:
            activate_payment_provider_api_endpoint(
                endpoint_id=missing_endpoint_id(),
            )

        assert "endpoint_id" in exc_info.value.message_dict

    def test_preserves_other_endpoint_fields(self):
        endpoint = PaymentProviderAPIEndpointFactory(
            is_active=False,
            name="Preserved Endpoint",
            timeout_seconds=45,
        )

        activate_payment_provider_api_endpoint(
            endpoint_id=endpoint.pk,
        )

        endpoint.refresh_from_db()

        assert endpoint.is_active is True
        assert endpoint.name == "Preserved Endpoint"
        assert endpoint.timeout_seconds == 45


class TestDeactivatePaymentProviderAPIEndpoint:
    def test_deactivates_active_endpoint(self):
        endpoint = PaymentProviderAPIEndpointFactory(is_active=True)

        result = deactivate_payment_provider_api_endpoint(
            endpoint_id=endpoint.pk,
        )

        endpoint.refresh_from_db()

        assert result.pk == endpoint.pk
        assert endpoint.is_active is False

    def test_deactivation_is_idempotent(self):
        endpoint = PaymentProviderAPIEndpointFactory(is_active=False)
        original_updated_at = endpoint.updated_at

        result = deactivate_payment_provider_api_endpoint(
            endpoint_id=endpoint.pk,
        )

        endpoint.refresh_from_db()

        assert result.pk == endpoint.pk
        assert endpoint.is_active is False
        assert endpoint.updated_at == original_updated_at

    def test_rejects_deactivation_of_missing_endpoint(self):
        with pytest.raises(ValidationError) as exc_info:
            deactivate_payment_provider_api_endpoint(
                endpoint_id=missing_endpoint_id(),
            )

        assert "endpoint_id" in exc_info.value.message_dict

    def test_preserves_endpoint_configuration(self):
        endpoint = PaymentProviderAPIEndpointFactory(
            is_active=True,
            name="Preserved Endpoint",
            http_method="PATCH",
            timeout_seconds=75,
        )

        deactivate_payment_provider_api_endpoint(
            endpoint_id=endpoint.pk,
        )

        endpoint.refresh_from_db()

        assert endpoint.is_active is False
        assert endpoint.name == "Preserved Endpoint"
        assert endpoint.http_method == "PATCH"
        assert endpoint.timeout_seconds == 75


class TestDeletePaymentProviderAPIEndpoint:
    def test_deletes_existing_endpoint(self):
        endpoint = PaymentProviderAPIEndpointFactory()
        endpoint_id = endpoint.pk

        result = delete_payment_provider_api_endpoint(
            endpoint_id=endpoint_id,
        )

        assert result is None
        assert not PaymentProviderAPIEndpoint.objects.filter(
            pk=endpoint_id,
        ).exists()

    def test_rejects_deletion_of_missing_endpoint(self):
        with pytest.raises(ValidationError) as exc_info:
            delete_payment_provider_api_endpoint(
                endpoint_id=missing_endpoint_id(),
            )

        assert "endpoint_id" in exc_info.value.message_dict

    def test_does_not_delete_payment_provider(self):
        endpoint = PaymentProviderAPIEndpointFactory()
        provider = endpoint.payment_provider

        delete_payment_provider_api_endpoint(
            endpoint_id=endpoint.pk,
        )

        provider.refresh_from_db()
        assert provider.pk is not None

    def test_deletes_only_the_requested_endpoint(self):
        endpoint_to_delete = PaymentProviderAPIEndpointFactory()
        endpoint_to_keep = PaymentProviderAPIEndpointFactory()

        delete_payment_provider_api_endpoint(
            endpoint_id=endpoint_to_delete.pk,
        )

        assert not PaymentProviderAPIEndpoint.objects.filter(
            pk=endpoint_to_delete.pk,
        ).exists()
        assert PaymentProviderAPIEndpoint.objects.filter(
            pk=endpoint_to_keep.pk,
        ).exists()


class TestGetOrRaisePaymentProviderAPIEndpoint:
    def test_returns_existing_endpoint(self):
        endpoint = PaymentProviderAPIEndpointFactory()

        result = get_or_raise_payment_provider_api_endpoint(
            endpoint_id=endpoint.pk,
        )

        assert result == endpoint

    def test_raises_for_missing_endpoint(self):
        with pytest.raises(ValidationError) as exc_info:
            get_or_raise_payment_provider_api_endpoint(
                endpoint_id=missing_endpoint_id(),
            )

        assert "endpoint_id" in exc_info.value.message_dict

    def test_returns_inactive_endpoint(self):
        endpoint = PaymentProviderAPIEndpointFactory(is_active=False)

        result = get_or_raise_payment_provider_api_endpoint(
            endpoint_id=endpoint.pk,
        )

        assert result == endpoint


class TestGetOrRaisePaymentProviderAPIEndpointByCode:
    def test_returns_endpoint_matching_provider_environment_and_code(self):
        provider = PaymentProviderFactory()
        endpoint = PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="LIVE",
            code="payment-status",
        )

        result = get_or_raise_payment_provider_api_endpoint_by_code(
            payment_provider_id=provider.pk,
            environment="LIVE",
            code="payment-status",
        )

        assert result == endpoint

    def test_returns_inactive_endpoint(self):
        provider = PaymentProviderFactory()
        endpoint = PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="TEST",
            code="inactive-status",
            is_active=False,
        )

        result = get_or_raise_payment_provider_api_endpoint_by_code(
            payment_provider_id=provider.pk,
            environment="TEST",
            code="inactive-status",
        )

        assert result == endpoint

    def test_raises_when_endpoint_does_not_exist(self):
        provider = PaymentProviderFactory()

        with pytest.raises(ValidationError) as exc_info:
            get_or_raise_payment_provider_api_endpoint_by_code(
                payment_provider_id=provider.pk,
                environment="TEST",
                code="missing-endpoint",
            )

        assert "code" in exc_info.value.message_dict

    def test_does_not_match_endpoint_from_another_provider(self):
        provider_one = PaymentProviderFactory()
        provider_two = PaymentProviderFactory()
        PaymentProviderAPIEndpointFactory(
            payment_provider=provider_one,
            environment="TEST",
            code="payment-status",
        )

        with pytest.raises(ValidationError) as exc_info:
            get_or_raise_payment_provider_api_endpoint_by_code(
                payment_provider_id=provider_two.pk,
                environment="TEST",
                code="payment-status",
            )

        assert "code" in exc_info.value.message_dict


class TestResolvePaymentProviderAPIEndpoint:
    def test_resolves_active_test_endpoint(self):
        provider = PaymentProviderFactory(is_test_mode_supported=True)
        endpoint = PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="TEST",
            code="payment-initiation",
            is_active=True,
        )

        result = resolve_payment_provider_api_endpoint(
            payment_provider_id=provider.pk,
            environment="TEST",
            code="payment-initiation",
        )

        assert result == endpoint

    def test_resolves_active_live_endpoint(self):
        provider = PaymentProviderFactory(is_live_mode_supported=True)
        endpoint = PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="LIVE",
            code="payment-initiation",
            is_active=True,
        )

        result = resolve_payment_provider_api_endpoint(
            payment_provider_id=provider.pk,
            environment="LIVE",
            code="payment-initiation",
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

        result = resolve_payment_provider_api_endpoint(
            payment_provider_id=provider.pk,
            environment=" test ",
            code=" PAYMENT-STATUS ",
        )

        assert result == endpoint

    def test_rejects_invalid_environment(self):
        provider = PaymentProviderFactory()

        with pytest.raises(ValidationError) as exc_info:
            resolve_payment_provider_api_endpoint(
                payment_provider_id=provider.pk,
                environment="STAGING",
                code="payment-status",
            )

        assert "environment" in exc_info.value.message_dict

    def test_rejects_inactive_endpoint(self):
        provider = PaymentProviderFactory()
        PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="TEST",
            code="inactive-endpoint",
            is_active=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            resolve_payment_provider_api_endpoint(
                payment_provider_id=provider.pk,
                environment="TEST",
                code="inactive-endpoint",
            )

        assert "endpoint" in exc_info.value.message_dict

    def test_rejects_missing_endpoint(self):
        provider = PaymentProviderFactory()

        with pytest.raises(ValidationError) as exc_info:
            resolve_payment_provider_api_endpoint(
                payment_provider_id=provider.pk,
                environment="TEST",
                code="missing-endpoint",
            )

        assert "endpoint" in exc_info.value.message_dict

    def test_rejects_test_environment_not_supported_by_provider(self):
        provider = PaymentProviderFactory(is_test_mode_supported=False)
        endpoint = PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="TEST",
            is_active=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            resolve_payment_provider_api_endpoint(
                payment_provider_id=provider.pk,
                environment="TEST",
                code=endpoint.code,
            )

        assert "environment" in exc_info.value.message_dict

    def test_rejects_live_environment_not_supported_by_provider(self):
        provider = PaymentProviderFactory(is_live_mode_supported=False)
        endpoint = PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="LIVE",
            is_active=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            resolve_payment_provider_api_endpoint(
                payment_provider_id=provider.pk,
                environment="LIVE",
                code=endpoint.code,
            )

        assert "environment" in exc_info.value.message_dict

    def test_does_not_resolve_endpoint_from_another_provider(self):
        provider_one = PaymentProviderFactory()
        provider_two = PaymentProviderFactory()
        endpoint = PaymentProviderAPIEndpointFactory(
            payment_provider=provider_one,
            environment="TEST",
            code="payment-status",
            is_active=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            resolve_payment_provider_api_endpoint(
                payment_provider_id=provider_two.pk,
                environment="TEST",
                code=endpoint.code,
            )

        assert "endpoint" in exc_info.value.message_dict

    def test_does_not_resolve_endpoint_from_another_environment(self):
        provider = PaymentProviderFactory()
        PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="LIVE",
            code="payment-status",
            is_active=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            resolve_payment_provider_api_endpoint(
                payment_provider_id=provider.pk,
                environment="TEST",
                code="payment-status",
            )

        assert "endpoint" in exc_info.value.message_dict

    def test_returns_endpoint_with_provider_relationship_loaded(self):
        provider = PaymentProviderFactory()
        endpoint = PaymentProviderAPIEndpointFactory(
            payment_provider=provider,
            environment="TEST",
            is_active=True,
        )

        result = resolve_payment_provider_api_endpoint(
            payment_provider_id=provider.pk,
            environment="TEST",
            code=endpoint.code,
        )

        assert result.payment_provider_id == provider.pk
        assert result.payment_provider.name == provider.name


class TestServiceTransactionBehavior:
    def test_failed_update_does_not_persist_partial_changes(self):
        endpoint = PaymentProviderAPIEndpointFactory(
            name="Original Endpoint",
            timeout_seconds=30,
        )

        with pytest.raises(ValidationError):
            update_payment_provider_api_endpoint(
                endpoint_id=endpoint.pk,
                name="Changed Endpoint",
                timeout_seconds=500,
            )

        endpoint.refresh_from_db()

        assert endpoint.name == "Original Endpoint"
        assert endpoint.timeout_seconds == 30

    def test_failed_create_does_not_leave_database_record(self):
        provider = PaymentProviderFactory()

        with pytest.raises(ValidationError):
            create_payment_provider_api_endpoint(
                payment_provider=provider,
                code="invalid-create",
                name="Invalid Create",
                endpoint_url="invalid-url",
            )

        assert not PaymentProviderAPIEndpoint.objects.filter(
            payment_provider=provider,
            code="invalid-create",
        ).exists()

    def test_deactivation_does_not_delete_endpoint(self):
        endpoint = PaymentProviderAPIEndpointFactory(is_active=True)

        deactivate_payment_provider_api_endpoint(
            endpoint_id=endpoint.pk,
        )

        assert PaymentProviderAPIEndpoint.objects.filter(
            pk=endpoint.pk,
        ).exists()

    def test_activation_and_deactivation_preserve_endpoint_identity(self):
        endpoint = PaymentProviderAPIEndpointFactory(is_active=False)
        original_id = endpoint.pk
        original_code = endpoint.code
        original_provider_id = endpoint.payment_provider_id

        activate_payment_provider_api_endpoint(
            endpoint_id=original_id,
        )
        deactivate_payment_provider_api_endpoint(
            endpoint_id=original_id,
        )

        endpoint.refresh_from_db()

        assert endpoint.pk == original_id
        assert endpoint.code == original_code
        assert endpoint.payment_provider_id == original_provider_id
        assert endpoint.is_active is False