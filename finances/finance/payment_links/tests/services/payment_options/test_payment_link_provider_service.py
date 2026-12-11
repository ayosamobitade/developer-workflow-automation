from __future__ import annotations

from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.db.models import QuerySet

from core.finance.payment_links.models.payment_options.payment_link_provider import (
    PaymentLinkProvider,
)
from core.finance.payment_links.services.payment_options.payment_link_provider_service import (
    PaymentLinkProviderService,
)
from core.finance.payment_links.tests.factories.payment_link_provider_factory import (
    PaymentLinkProviderFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentLinkProviderServiceQueries:
    def test_get_queryset_returns_provider_queryset(self):
        provider = PaymentLinkProviderFactory()

        queryset = PaymentLinkProviderService.get_queryset()

        assert isinstance(queryset, QuerySet)
        assert provider in queryset

    def test_get_by_id_returns_provider(self):
        provider = PaymentLinkProviderFactory()

        result = PaymentLinkProviderService.get_by_id(provider.id)

        assert result == provider

    def test_get_by_id_returns_none_for_missing_provider(self):
        result = PaymentLinkProviderService.get_by_id(None)

        assert result is None

    def test_get_by_id_returns_none_for_unknown_id(self):
        provider = PaymentLinkProviderFactory()
        unknown_id = PaymentLinkProviderFactory.build().id

        assert unknown_id != provider.id
        assert PaymentLinkProviderService.get_by_id(unknown_id) is None

    def test_get_by_id_or_raise_returns_provider(self):
        provider = PaymentLinkProviderFactory()

        result = PaymentLinkProviderService.get_by_id_or_raise(provider.id)

        assert result == provider

    def test_get_by_id_or_raise_raises_for_missing_provider(self):
        with pytest.raises(PaymentLinkProvider.DoesNotExist):
            PaymentLinkProviderService.get_by_id_or_raise(
                PaymentLinkProviderFactory.build().id,
            )

    def test_get_by_code_returns_provider(self):
        provider = PaymentLinkProviderFactory()

        result = PaymentLinkProviderService.get_by_code(provider.code)

        assert result == provider

    def test_get_by_code_returns_none_for_empty_code(self):
        assert PaymentLinkProviderService.get_by_code("") is None

    def test_get_providers_passes_filters_to_selector(self):
        provider = PaymentLinkProviderFactory(
            status=PaymentLinkProvider.Status.ACTIVE,
            provider_type=PaymentLinkProvider.ProviderType.BANK,
        )

        results = PaymentLinkProviderService.get_providers(
            provider_type=PaymentLinkProvider.ProviderType.BANK,
            status=PaymentLinkProvider.Status.ACTIVE,
        )

        assert provider in results
        assert all(
            item.provider_type == PaymentLinkProvider.ProviderType.BANK
            for item in results
        )

    def test_get_active_providers_returns_only_active_providers(self):
        active = PaymentLinkProviderFactory(
            status=PaymentLinkProvider.Status.ACTIVE,
        )
        PaymentLinkProviderFactory(status=PaymentLinkProvider.Status.INACTIVE)
        PaymentLinkProviderFactory(status=PaymentLinkProvider.Status.MAINTENANCE)

        results = PaymentLinkProviderService.get_active_providers()

        assert active in results
        assert all(
            item.status == PaymentLinkProvider.Status.ACTIVE
            for item in results
        )

    @pytest.mark.parametrize(
        ("environment", "expected_environment"),
        [
            (
                PaymentLinkProvider.Environment.SANDBOX,
                PaymentLinkProvider.Environment.SANDBOX,
            ),
            (
                PaymentLinkProvider.Environment.PRODUCTION,
                PaymentLinkProvider.Environment.PRODUCTION,
            ),
            (
                PaymentLinkProvider.Environment.BOTH,
                PaymentLinkProvider.Environment.BOTH,
            ),
        ],
    )
    def test_get_available_providers_filters_environment(
        self,
        environment,
        expected_environment,
    ):
        if environment == PaymentLinkProvider.Environment.SANDBOX:
            matching = PaymentLinkProviderFactory(
                environment=environment,
                is_test_mode_supported=True,
                is_live_mode_supported=False,
            )
        elif environment == PaymentLinkProvider.Environment.PRODUCTION:
            matching = PaymentLinkProviderFactory(
                environment=environment,
                is_test_mode_supported=False,
                is_live_mode_supported=True,
            )
        else:
            matching = PaymentLinkProviderFactory(
                environment=environment,
                is_test_mode_supported=True,
                is_live_mode_supported=True,
            )

        results = PaymentLinkProviderService.get_available_providers(
            environment=environment,
        )

        assert matching in results
        assert all(
            item.environment == expected_environment
            for item in results
        )

    def test_get_available_providers_excludes_inactive_providers(self):
        inactive = PaymentLinkProviderFactory(
            status=PaymentLinkProvider.Status.INACTIVE,
        )

        results = PaymentLinkProviderService.get_available_providers()

        assert inactive not in results

    def test_get_featured_providers_defaults_to_active_only(self):
        featured_active = PaymentLinkProviderFactory(
            is_featured=True,
            status=PaymentLinkProvider.Status.ACTIVE,
        )
        PaymentLinkProviderFactory(
            is_featured=True,
            status=PaymentLinkProvider.Status.INACTIVE,
        )
        PaymentLinkProviderFactory(
            is_featured=False,
            status=PaymentLinkProvider.Status.ACTIVE,
        )

        results = PaymentLinkProviderService.get_featured_providers()

        assert featured_active in results
        assert all(item.is_featured for item in results)
        assert all(
            item.status == PaymentLinkProvider.Status.ACTIVE
            for item in results
        )

    def test_get_featured_providers_can_include_inactive_providers(self):
        inactive_featured = PaymentLinkProviderFactory(
            is_featured=True,
            status=PaymentLinkProvider.Status.INACTIVE,
        )

        results = PaymentLinkProviderService.get_featured_providers(
            active_only=False,
        )

        assert inactive_featured in results

    def test_get_featured_providers_can_filter_by_type(self):
        bank_provider = PaymentLinkProviderFactory(
            is_featured=True,
            provider_type=PaymentLinkProvider.ProviderType.BANK,
        )
        PaymentLinkProviderFactory(
            is_featured=True,
            provider_type=PaymentLinkProvider.ProviderType.PAYMENT_GATEWAY,
        )

        results = PaymentLinkProviderService.get_featured_providers(
            provider_type=PaymentLinkProvider.ProviderType.BANK,
        )

        assert bank_provider in results
        assert all(
            item.provider_type == PaymentLinkProvider.ProviderType.BANK
            for item in results
        )

    def test_get_providers_by_type_can_include_all_statuses(self):
        inactive_bank = PaymentLinkProviderFactory(
            provider_type=PaymentLinkProvider.ProviderType.BANK,
            status=PaymentLinkProvider.Status.INACTIVE,
        )

        results = PaymentLinkProviderService.get_providers_by_type(
            PaymentLinkProvider.ProviderType.BANK,
        )

        assert inactive_bank in results

    def test_get_providers_by_type_can_restrict_to_active(self):
        active_bank = PaymentLinkProviderFactory(
            provider_type=PaymentLinkProvider.ProviderType.BANK,
            status=PaymentLinkProvider.Status.ACTIVE,
        )
        PaymentLinkProviderFactory(
            provider_type=PaymentLinkProvider.ProviderType.BANK,
            status=PaymentLinkProvider.Status.INACTIVE,
        )

        results = PaymentLinkProviderService.get_providers_by_type(
            PaymentLinkProvider.ProviderType.BANK,
            active_only=True,
        )

        assert active_bank in results
        assert all(
            item.status == PaymentLinkProvider.Status.ACTIVE
            for item in results
        )

    def test_get_providers_by_status(self):
        maintenance = PaymentLinkProviderFactory(
            status=PaymentLinkProvider.Status.MAINTENANCE,
        )
        PaymentLinkProviderFactory(
            status=PaymentLinkProvider.Status.ACTIVE,
        )

        results = PaymentLinkProviderService.get_providers_by_status(
            PaymentLinkProvider.Status.MAINTENANCE,
        )

        assert maintenance in results
        assert all(
            item.status == PaymentLinkProvider.Status.MAINTENANCE
            for item in results
        )

    def test_get_providers_supporting_currency(self):
        matching = PaymentLinkProviderFactory(
            supported_currencies=["NGN", "USD"],
            status=PaymentLinkProvider.Status.ACTIVE,
        )
        PaymentLinkProviderFactory(
            supported_currencies=["GBP"],
            status=PaymentLinkProvider.Status.ACTIVE,
        )

        results = PaymentLinkProviderService.get_providers_supporting_currency(
            "NGN",
        )

        assert matching in results

    def test_get_providers_supporting_currency_can_include_inactive(self):
        inactive = PaymentLinkProviderFactory(
            supported_currencies=["NGN"],
            status=PaymentLinkProvider.Status.INACTIVE,
        )

        results = PaymentLinkProviderService.get_providers_supporting_currency(
            "NGN",
            active_only=False,
        )

        assert inactive in results

    def test_get_providers_supporting_country(self):
        matching = PaymentLinkProviderFactory(
            supported_countries=["NG", "GH"],
        )

        results = PaymentLinkProviderService.get_providers_supporting_country(
            "NG",
        )

        assert matching in results

    def test_get_providers_supporting_payment_method(self):
        matching = PaymentLinkProviderFactory(
            supported_payment_methods=["card", "bank-transfer"],
        )

        results = (
            PaymentLinkProviderService
            .get_providers_supporting_payment_method("card")
        )

        assert matching in results

    def test_get_providers_supporting_capability(self):
        matching = PaymentLinkProviderFactory(
            capabilities={"refunds": True, "recurring": False},
        )

        results = (
            PaymentLinkProviderService
            .get_providers_supporting_capability("refunds")
        )

        assert matching in results

    def test_get_providers_requiring_test_mode(self):
        sandbox_provider = PaymentLinkProviderFactory(
            environment=PaymentLinkProvider.Environment.SANDBOX,
            is_test_mode_supported=True,
            is_live_mode_supported=False,
        )

        results = PaymentLinkProviderService.get_providers_requiring_test_mode()

        assert sandbox_provider in results

    def test_get_providers_supporting_live_mode(self):
        production_provider = PaymentLinkProviderFactory(
            environment=PaymentLinkProvider.Environment.PRODUCTION,
            is_test_mode_supported=False,
            is_live_mode_supported=True,
        )

        results = (
            PaymentLinkProviderService.get_providers_supporting_live_mode()
        )

        assert production_provider in results


class TestPaymentLinkProviderServiceCountsAndChoices:
    def test_get_count_returns_total_provider_count(self):
        PaymentLinkProviderFactory.create_batch(3)

        assert PaymentLinkProviderService.get_count() == 3

    def test_get_count_filters_by_provider_type(self):
        PaymentLinkProviderFactory.create_batch(
            2,
            provider_type=PaymentLinkProvider.ProviderType.BANK,
        )
        PaymentLinkProviderFactory.create_batch(
            3,
            provider_type=PaymentLinkProvider.ProviderType.PAYMENT_GATEWAY,
        )

        count = PaymentLinkProviderService.get_count(
            provider_type=PaymentLinkProvider.ProviderType.BANK,
        )

        assert count == 2

    def test_get_count_filters_by_status(self):
        PaymentLinkProviderFactory.create_batch(
            2,
            status=PaymentLinkProvider.Status.ACTIVE,
        )
        PaymentLinkProviderFactory.create_batch(
            3,
            status=PaymentLinkProvider.Status.INACTIVE,
        )

        count = PaymentLinkProviderService.get_count(
            status=PaymentLinkProvider.Status.INACTIVE,
        )

        assert count == 3

    def test_get_count_filters_by_featured_flag(self):
        PaymentLinkProviderFactory.create_batch(2, is_featured=True)
        PaymentLinkProviderFactory.create_batch(3, is_featured=False)

        assert PaymentLinkProviderService.get_count(is_featured=True) == 2

    def test_exists_by_code(self):
        provider = PaymentLinkProviderFactory()

        assert PaymentLinkProviderService.exists(code=provider.code) is True

    def test_exists_by_id(self):
        provider = PaymentLinkProviderFactory()

        assert (
            PaymentLinkProviderService.exists(provider_id=provider.id)
            is True
        )

    def test_exists_returns_false_when_no_lookup_criteria_are_supplied(self):
        assert PaymentLinkProviderService.exists() is False

    def test_exists_can_exclude_a_provider_id(self):
        provider = PaymentLinkProviderFactory()

        assert (
            PaymentLinkProviderService.exists(
                code=provider.code,
                exclude_id=provider.id,
            )
            is False
        )

    def test_get_choices_returns_active_providers_by_default(self):
        active = PaymentLinkProviderFactory(
            status=PaymentLinkProvider.Status.ACTIVE,
        )
        PaymentLinkProviderFactory(
            status=PaymentLinkProvider.Status.INACTIVE,
        )

        choices = PaymentLinkProviderService.get_choices()

        assert len(choices) == 1
        assert choices[0]["id"] == active.id

    def test_get_choices_can_include_inactive_providers(self):
        active = PaymentLinkProviderFactory(
            status=PaymentLinkProvider.Status.ACTIVE,
        )
        inactive = PaymentLinkProviderFactory(
            status=PaymentLinkProvider.Status.INACTIVE,
        )

        choices = PaymentLinkProviderService.get_choices(active_only=False)

        assert {item["id"] for item in choices} == {
            active.id,
            inactive.id,
        }

    def test_get_choices_can_filter_by_provider_type(self):
        bank = PaymentLinkProviderFactory(
            provider_type=PaymentLinkProvider.ProviderType.BANK,
        )
        PaymentLinkProviderFactory(
            provider_type=PaymentLinkProvider.ProviderType.PAYMENT_GATEWAY,
        )

        choices = PaymentLinkProviderService.get_choices(
            provider_type=PaymentLinkProvider.ProviderType.BANK,
        )

        assert len(choices) == 1
        assert choices[0]["id"] == bank.id

    def test_get_choices_excludes_configuration_and_metadata(self):
        provider = PaymentLinkProviderFactory(
            configuration_schema={"account_reference": {"type": "string"}},
            metadata={"internal": "value"},
        )

        choices = PaymentLinkProviderService.get_choices()

        assert len(choices) == 1
        choice = choices[0]

        assert choice["id"] == provider.id
        assert "configuration_schema" not in choice
        assert "metadata" not in choice
        assert "capabilities" not in choice


class TestPaymentLinkProviderServiceCreate:
    def test_create_persists_provider_with_supplied_values(self):
        provider = PaymentLinkProviderService.create(
            code="new-payment-provider",
            name="New Payment Provider",
            display_name="New Provider",
            provider_type=PaymentLinkProvider.ProviderType.PAYMENT_GATEWAY,
            status=PaymentLinkProvider.Status.ACTIVE,
            environment=PaymentLinkProvider.Environment.BOTH,
            supported_currencies=["NGN", "USD"],
            supported_countries=["NG", "US"],
            supported_payment_methods=["card", "bank-transfer"],
            capabilities={"refunds": True},
            priority=25,
        )

        saved = PaymentLinkProvider.objects.get(pk=provider.pk)

        assert saved.code == "new-payment-provider"
        assert saved.name == "New Payment Provider"
        assert saved.display_name == "New Provider"
        assert saved.status == PaymentLinkProvider.Status.ACTIVE
        assert saved.supported_currencies == ["NGN", "USD"]
        assert saved.supported_countries == ["NG", "US"]
        assert saved.supported_payment_methods == ["card", "bank-transfer"]
        assert saved.capabilities == {"refunds": True}
        assert saved.priority == 25

    def test_create_uses_model_defaults_for_omitted_fields(self):
        provider = PaymentLinkProviderService.create(
            code="default-provider",
            name="Default Provider",
        )

        assert provider.provider_type == (
            PaymentLinkProvider.ProviderType.PAYMENT_GATEWAY
        )
        assert provider.status == PaymentLinkProvider.Status.ACTIVE
        assert provider.environment == PaymentLinkProvider.Environment.BOTH
        assert provider.is_test_mode_supported is True
        assert provider.is_live_mode_supported is True
        assert provider.priority == 100
        assert provider.supported_currencies == []
        assert provider.supported_countries == []
        assert provider.supported_payment_methods == []
        assert provider.capabilities == {}
        assert provider.configuration_schema == {}
        assert provider.metadata == {}

    def test_create_accepts_non_active_status(self):
        provider = PaymentLinkProviderService.create(
            code="inactive-provider",
            name="Inactive Provider",
            status=PaymentLinkProvider.Status.INACTIVE,
        )

        assert provider.status == PaymentLinkProvider.Status.INACTIVE

    def test_create_rejects_unexpected_fields(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkProviderService.create(
                code="invalid-provider",
                name="Invalid Provider",
                api_key="must-not-be-stored",
            )

        assert "api_key" in exc_info.value.message_dict
        assert not PaymentLinkProvider.objects.filter(
            code="invalid-provider",
        ).exists()

    def test_create_rejects_credentials_and_secret_fields(self):
        secret_fields = [
            "secret_key",
            "access_token",
            "private_key",
            "password",
        ]

        for index, field in enumerate(secret_fields):
            with pytest.raises(ValidationError) as exc_info:
                PaymentLinkProviderService.create(
                    code=f"secret-provider-{index}",
                    name="Secret Provider",
                    **{field: "sensitive-value"},
                )

            assert field in exc_info.value.message_dict

    def test_create_rejects_invalid_provider_code(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkProviderService.create(
                code="Invalid Code",
                name="Invalid Provider",
            )

        assert "code" in exc_info.value.message_dict
        assert not PaymentLinkProvider.objects.filter(
            code="Invalid Code",
        ).exists()

    def test_create_rejects_blank_provider_name(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkProviderService.create(
                code="blank-name-provider",
                name="   ",
            )

        assert "name" in exc_info.value.message_dict

    def test_create_rejects_invalid_environment_configuration(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkProviderService.create(
                code="invalid-sandbox-provider",
                name="Invalid Sandbox Provider",
                environment=PaymentLinkProvider.Environment.SANDBOX,
                is_test_mode_supported=True,
                is_live_mode_supported=True,
            )

        assert "is_live_mode_supported" in exc_info.value.message_dict

    def test_create_rejects_invalid_supported_currency(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkProviderService.create(
                code="invalid-currency-provider",
                name="Invalid Currency Provider",
                supported_currencies=["ngn"],
            )

        assert "supported_currencies" in exc_info.value.message_dict

    def test_create_rejects_invalid_supported_country(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkProviderService.create(
                code="invalid-country-provider",
                name="Invalid Country Provider",
                supported_countries=["NGA"],
            )

        assert "supported_countries" in exc_info.value.message_dict

    def test_create_rejects_invalid_capabilities_type(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkProviderService.create(
                code="invalid-capabilities-provider",
                name="Invalid Capabilities Provider",
                capabilities=["refunds"],
            )

        assert "capabilities" in exc_info.value.message_dict

    def test_create_rejects_duplicate_code(self):
        provider = PaymentLinkProviderFactory()

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkProviderService.create(
                code=provider.code,
                name="Duplicate Provider",
            )

        assert "code" in exc_info.value.message_dict


class TestPaymentLinkProviderServiceUpdate:
    def test_update_changes_allowed_fields(self):
        provider = PaymentLinkProviderFactory(
            name="Original Provider",
            display_name="Original",
            priority=100,
        )

        updated = PaymentLinkProviderService.update(
            provider.id,
            name="Updated Provider",
            display_name="Updated",
            description="Updated provider description.",
            priority=20,
            is_featured=True,
        )

        provider.refresh_from_db()

        assert updated.pk == provider.pk
        assert provider.name == "Updated Provider"
        assert provider.display_name == "Updated"
        assert provider.description == "Updated provider description."
        assert provider.priority == 20
        assert provider.is_featured is True

    def test_update_can_change_supported_features(self):
        provider = PaymentLinkProviderFactory(
            supported_currencies=["NGN"],
            supported_countries=["NG"],
            supported_payment_methods=["card"],
            capabilities={"refunds": False},
        )

        updated = PaymentLinkProviderService.update(
            provider.id,
            supported_currencies=["NGN", "USD"],
            supported_countries=["NG", "GH"],
            supported_payment_methods=["card", "bank-transfer"],
            capabilities={"refunds": True, "recurring": True},
        )

        assert updated.supported_currencies == ["NGN", "USD"]
        assert updated.supported_countries == ["NG", "GH"]
        assert updated.supported_payment_methods == [
            "card",
            "bank-transfer",
        ]
        assert updated.capabilities == {
            "refunds": True,
            "recurring": True,
        }

    def test_update_rejects_status_field(self):
        provider = PaymentLinkProviderFactory(
            status=PaymentLinkProvider.Status.ACTIVE,
        )

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkProviderService.update(
                provider.id,
                status=PaymentLinkProvider.Status.INACTIVE,
            )

        assert "status" in exc_info.value.message_dict

        provider.refresh_from_db()
        assert provider.status == PaymentLinkProvider.Status.ACTIVE

    def test_update_rejects_unexpected_fields(self):
        provider = PaymentLinkProviderFactory()

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkProviderService.update(
                provider.id,
                api_key="must-not-be-stored",
            )

        assert "api_key" in exc_info.value.message_dict

    def test_update_rejects_secret_fields(self):
        provider = PaymentLinkProviderFactory()

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkProviderService.update(
                provider.id,
                secret_key="sensitive-value",
            )

        assert "secret_key" in exc_info.value.message_dict

    def test_update_rejects_invalid_model_data(self):
        provider = PaymentLinkProviderFactory(
            supported_currencies=["NGN"],
        )

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkProviderService.update(
                provider.id,
                supported_currencies=["ngn"],
            )

        assert "supported_currencies" in exc_info.value.message_dict

        provider.refresh_from_db()
        assert provider.supported_currencies == ["NGN"]

    def test_update_rejects_duplicate_code(self):
        existing = PaymentLinkProviderFactory()
        provider = PaymentLinkProviderFactory()

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkProviderService.update(
                provider.id,
                code=existing.code,
            )

        assert "code" in exc_info.value.message_dict

        provider.refresh_from_db()
        assert provider.code != existing.code

    def test_update_raises_for_missing_provider(self):
        unknown_id = PaymentLinkProviderFactory.build().id

        with pytest.raises(PaymentLinkProvider.DoesNotExist):
            PaymentLinkProviderService.update(
                unknown_id,
                name="Updated Provider",
            )

    def test_update_rejects_none_provider_id(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkProviderService.update(
                None,
                name="Updated Provider",
            )

        assert "provider_id" in exc_info.value.message_dict

    def test_update_with_no_changes_preserves_provider(self):
        provider = PaymentLinkProviderFactory()

        updated = PaymentLinkProviderService.update(provider.id)

        provider.refresh_from_db()

        assert updated.pk == provider.pk
        assert provider.name == updated.name
        assert provider.code == updated.code


class TestPaymentLinkProviderServiceStatusTransitions:
    @pytest.mark.parametrize(
        ("operation", "expected_status"),
        [
            ("activate", PaymentLinkProvider.Status.ACTIVE),
            ("deactivate", PaymentLinkProvider.Status.INACTIVE),
            ("put_into_maintenance", PaymentLinkProvider.Status.MAINTENANCE),
            ("deprecate", PaymentLinkProvider.Status.DEPRECATED),
        ],
    )
    def test_status_transition_methods(
        self,
        operation,
        expected_status,
    ):
        provider = PaymentLinkProviderFactory(
            status=PaymentLinkProvider.Status.ACTIVE,
        )

        result = getattr(PaymentLinkProviderService, operation)(provider.id)

        provider.refresh_from_db()

        assert result.pk == provider.pk
        assert provider.status == expected_status

    def test_activate_can_restore_inactive_provider(self):
        provider = PaymentLinkProviderFactory(
            status=PaymentLinkProvider.Status.INACTIVE,
        )

        result = PaymentLinkProviderService.activate(provider.id)

        provider.refresh_from_db()

        assert result.status == PaymentLinkProvider.Status.ACTIVE
        assert provider.status == PaymentLinkProvider.Status.ACTIVE

    def test_deactivate_can_be_called_on_active_provider(self):
        provider = PaymentLinkProviderFactory(
            status=PaymentLinkProvider.Status.ACTIVE,
        )

        result = PaymentLinkProviderService.deactivate(provider.id)

        assert result.status == PaymentLinkProvider.Status.INACTIVE

    def test_status_transition_to_same_status_is_idempotent(self):
        provider = PaymentLinkProviderFactory(
            status=PaymentLinkProvider.Status.ACTIVE,
        )
        original_updated_at = provider.updated_at

        result = PaymentLinkProviderService.activate(provider.id)

        provider.refresh_from_db()

        assert result.status == PaymentLinkProvider.Status.ACTIVE
        assert provider.updated_at == original_updated_at

    def test_change_status_rejects_unsupported_status(self):
        provider = PaymentLinkProviderFactory()

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkProviderService._change_status(
                provider.id,
                "unsupported",
            )

        assert "status" in exc_info.value.message_dict

        provider.refresh_from_db()
        assert provider.status == PaymentLinkProvider.Status.ACTIVE

    def test_status_transition_raises_for_missing_provider(self):
        unknown_id = PaymentLinkProviderFactory.build().id

        with pytest.raises(PaymentLinkProvider.DoesNotExist):
            PaymentLinkProviderService.deactivate(unknown_id)

    def test_status_transition_rejects_none_provider_id(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkProviderService.deactivate(None)

        assert "provider_id" in exc_info.value.message_dict


class TestPaymentLinkProviderServiceDelete:
    def test_delete_removes_provider(self):
        provider = PaymentLinkProviderFactory()
        provider_id = provider.id

        result = PaymentLinkProviderService.delete(provider_id)

        assert result is None
        assert not PaymentLinkProvider.objects.filter(
            pk=provider_id,
        ).exists()

    def test_delete_raises_for_missing_provider(self):
        unknown_id = PaymentLinkProviderFactory.build().id

        with pytest.raises(PaymentLinkProvider.DoesNotExist):
            PaymentLinkProviderService.delete(unknown_id)

    def test_delete_rejects_none_provider_id(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkProviderService.delete(None)

        assert "provider_id" in exc_info.value.message_dict


class TestPaymentLinkProviderServiceSelectorDelegation:
    def test_get_queryset_delegates_to_selector(self):
        with patch(
            "core.finance.payment_links.services.payment_options."
            "payment_link_provider_service.get_payment_link_provider_queryset",
        ) as selector:
            expected = object()
            selector.return_value = expected

            assert PaymentLinkProviderService.get_queryset() is expected
            selector.assert_called_once_with()

    def test_get_by_id_delegates_to_selector(self):
        provider_id = "provider-id"

        with patch(
            "core.finance.payment_links.services.payment_options."
            "payment_link_provider_service.get_payment_link_provider_by_id",
        ) as selector:
            selector.return_value = None

            assert PaymentLinkProviderService.get_by_id(provider_id) is None
            selector.assert_called_once_with(provider_id)

    def test_get_by_code_delegates_to_selector(self):
        with patch(
            "core.finance.payment_links.services.payment_options."
            "payment_link_provider_service.get_payment_link_provider_by_code",
        ) as selector:
            selector.return_value = None

            assert PaymentLinkProviderService.get_by_code("provider") is None
            selector.assert_called_once_with("provider")

    def test_get_providers_delegates_filters(self):
        filters = {
            "provider_type": PaymentLinkProvider.ProviderType.BANK,
            "status": PaymentLinkProvider.Status.ACTIVE,
        }

        with patch(
            "core.finance.payment_links.services.payment_options."
            "payment_link_provider_service.get_payment_link_providers",
        ) as selector:
            expected = object()
            selector.return_value = expected

            assert PaymentLinkProviderService.get_providers(
                **filters,
            ) is expected
            selector.assert_called_once_with(**filters)

    def test_get_active_providers_delegates_filters(self):
        filters = {"currency": "NGN"}

        with patch(
            "core.finance.payment_links.services.payment_options."
            "payment_link_provider_service.get_active_payment_link_providers",
        ) as selector:
            expected = object()
            selector.return_value = expected

            assert PaymentLinkProviderService.get_active_providers(
                **filters,
            ) is expected
            selector.assert_called_once_with(**filters)

    def test_get_available_providers_delegates_filters(self):
        filters = {
            "environment": PaymentLinkProvider.Environment.SANDBOX,
            "currency": "NGN",
        }

        with patch(
            "core.finance.payment_links.services.payment_options."
            "payment_link_provider_service.get_available_payment_link_providers",
        ) as selector:
            expected = object()
            selector.return_value = expected

            assert PaymentLinkProviderService.get_available_providers(
                **filters,
            ) is expected
            selector.assert_called_once_with(**filters)

    def test_get_count_delegates_filters(self):
        filters = {
            "provider_type": PaymentLinkProvider.ProviderType.BANK,
            "is_featured": True,
        }

        with patch(
            "core.finance.payment_links.services.payment_options."
            "payment_link_provider_service.get_payment_link_provider_count",
        ) as selector:
            selector.return_value = 5

            result = PaymentLinkProviderService.get_count(**filters)

            assert result == 5
            selector.assert_called_once_with(
                provider_type=PaymentLinkProvider.ProviderType.BANK,
                status=None,
                is_featured=True,
            )

    def test_get_choices_delegates_filters(self):
        filters = {
            "active_only": False,
            "provider_type": PaymentLinkProvider.ProviderType.BANK,
        }

        with patch(
            "core.finance.payment_links.services.payment_options."
            "payment_link_provider_service.get_payment_link_provider_choices",
        ) as selector:
            selector.return_value = []

            assert PaymentLinkProviderService.get_choices(
                **filters,
            ) == []
            selector.assert_called_once_with(**filters)