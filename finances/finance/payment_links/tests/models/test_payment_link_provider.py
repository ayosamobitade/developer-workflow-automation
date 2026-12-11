from __future__ import annotations

from uuid import UUID

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_links.models.payment_options.payment_link_provider import (
    PaymentLinkProvider,
)
from core.finance.payment_links.tests.factories.payment_link_provider_factory import (
    PaymentLinkProviderFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentLinkProviderFactory:
    def test_factory_creates_provider(self):
        provider = PaymentLinkProviderFactory()

        assert isinstance(provider, PaymentLinkProvider)
        assert isinstance(provider.pk, UUID)
        assert provider.pk is not None

    def test_factory_creates_valid_provider(self):
        provider = PaymentLinkProviderFactory()

        provider.full_clean()

    def test_factory_generates_unique_codes(self):
        first = PaymentLinkProviderFactory()
        second = PaymentLinkProviderFactory()

        assert first.code != second.code

    def test_factory_uses_expected_defaults(self):
        provider = PaymentLinkProviderFactory()

        assert provider.provider_type == PaymentLinkProvider.ProviderType.PAYMENT_GATEWAY
        assert provider.status == PaymentLinkProvider.Status.ACTIVE
        assert provider.environment == PaymentLinkProvider.Environment.BOTH
        assert provider.is_test_mode_supported is True
        assert provider.is_live_mode_supported is True
        assert provider.is_featured is False
        assert provider.priority == 100

    def test_factory_creates_independent_json_fields(self):
        first = PaymentLinkProviderFactory()
        second = PaymentLinkProviderFactory()

        assert first.supported_currencies is not second.supported_currencies
        assert first.supported_countries is not second.supported_countries
        assert first.supported_payment_methods is not second.supported_payment_methods
        assert first.capabilities is not second.capabilities
        assert first.configuration_schema is not second.configuration_schema
        assert first.metadata is not second.metadata

    def test_factory_featured_trait(self):
        provider = PaymentLinkProviderFactory(featured=True)

        assert provider.is_featured is True
        assert provider.priority == 10

    @pytest.mark.parametrize(
        ("trait", "expected_status"),
        [
            ("inactive", PaymentLinkProvider.Status.INACTIVE),
            ("maintenance", PaymentLinkProvider.Status.MAINTENANCE),
            ("deprecated", PaymentLinkProvider.Status.DEPRECATED),
        ],
    )
    def test_factory_status_traits(self, trait, expected_status):
        provider = PaymentLinkProviderFactory(**{trait: True})

        assert provider.status == expected_status

    @pytest.mark.parametrize(
        ("trait", "expected_type"),
        [
            ("payment_gateway", PaymentLinkProvider.ProviderType.PAYMENT_GATEWAY),
            ("bank", PaymentLinkProvider.ProviderType.BANK),
            ("mobile_money", PaymentLinkProvider.ProviderType.MOBILE_MONEY),
            ("digital_wallet", PaymentLinkProvider.ProviderType.DIGITAL_WALLET),
            ("other", PaymentLinkProvider.ProviderType.OTHER),
        ],
    )
    def test_factory_provider_type_traits(self, trait, expected_type):
        provider = PaymentLinkProviderFactory(**{trait: True})

        assert provider.provider_type == expected_type

    def test_factory_sandbox_only_trait(self):
        provider = PaymentLinkProviderFactory(sandbox_only=True)

        assert provider.environment == PaymentLinkProvider.Environment.SANDBOX
        assert provider.is_test_mode_supported is True
        assert provider.is_live_mode_supported is False
        assert provider.supports_sandbox is True
        assert provider.supports_production is False

    def test_factory_production_only_trait(self):
        provider = PaymentLinkProviderFactory(production_only=True)

        assert provider.environment == PaymentLinkProvider.Environment.PRODUCTION
        assert provider.is_test_mode_supported is False
        assert provider.is_live_mode_supported is True
        assert provider.supports_sandbox is False
        assert provider.supports_production is True


class TestPaymentLinkProviderFields:
    def test_provider_has_uuid_primary_key(self):
        provider = PaymentLinkProviderFactory()

        assert isinstance(provider.id, UUID)
        assert provider._meta.pk.name == "id"
        assert provider._meta.pk.editable is False

    def test_provider_persists_all_supported_fields(self):
        provider = PaymentLinkProviderFactory(
            code="example-provider",
            name="Example Provider",
            display_name="Example Pay",
            description="Example payment provider.",
            provider_type=PaymentLinkProvider.ProviderType.PAYMENT_GATEWAY,
            status=PaymentLinkProvider.Status.ACTIVE,
            environment=PaymentLinkProvider.Environment.BOTH,
            website_url="https://example.com",
            documentation_url="https://docs.example.com",
            logo_reference="providers/example/logo.svg",
            supported_currencies=["NGN", "USD"],
            supported_countries=["NG", "US"],
            supported_payment_methods=["card", "bank-transfer"],
            capabilities={"refunds": True},
            configuration_schema={"type": "object"},
            metadata={"source": "test"},
            is_featured=True,
            is_test_mode_supported=True,
            is_live_mode_supported=True,
            priority=25,
        )

        provider.refresh_from_db()

        assert provider.code == "example-provider"
        assert provider.name == "Example Provider"
        assert provider.display_name == "Example Pay"
        assert provider.description == "Example payment provider."
        assert provider.provider_type == PaymentLinkProvider.ProviderType.PAYMENT_GATEWAY
        assert provider.status == PaymentLinkProvider.Status.ACTIVE
        assert provider.environment == PaymentLinkProvider.Environment.BOTH
        assert provider.website_url == "https://example.com"
        assert provider.documentation_url == "https://docs.example.com"
        assert provider.logo_reference == "providers/example/logo.svg"
        assert provider.supported_currencies == ["NGN", "USD"]
        assert provider.supported_countries == ["NG", "US"]
        assert provider.supported_payment_methods == ["card", "bank-transfer"]
        assert provider.capabilities == {"refunds": True}
        assert provider.configuration_schema == {"type": "object"}
        assert provider.metadata == {"source": "test"}
        assert provider.is_featured is True
        assert provider.is_test_mode_supported is True
        assert provider.is_live_mode_supported is True
        assert provider.priority == 25

    def test_optional_text_fields_default_to_empty_strings(self):
        provider = PaymentLinkProviderFactory(
            display_name="",
            description="",
            website_url="",
            documentation_url="",
            logo_reference="",
        )

        assert provider.display_name == ""
        assert provider.description == ""
        assert provider.website_url == ""
        assert provider.documentation_url == ""
        assert provider.logo_reference == ""

    def test_json_fields_have_expected_empty_defaults(self):
        provider = PaymentLinkProviderFactory(
            supported_currencies=[],
            supported_countries=[],
            supported_payment_methods=[],
            capabilities={},
            configuration_schema={},
            metadata={},
        )

        assert provider.supported_currencies == []
        assert provider.supported_countries == []
        assert provider.supported_payment_methods == []
        assert provider.capabilities == {}
        assert provider.configuration_schema == {}
        assert provider.metadata == {}

    def test_timestamps_are_populated(self):
        provider = PaymentLinkProviderFactory()

        assert provider.created_at is not None
        assert provider.updated_at is not None

    def test_updated_at_changes_after_save(self):
        provider = PaymentLinkProviderFactory()
        original_updated_at = provider.updated_at

        provider.name = "Updated Provider"
        provider.save()

        provider.refresh_from_db()

        assert provider.updated_at >= original_updated_at

    def test_meta_configuration(self):
        model = PaymentLinkProvider

        assert model._meta.db_table == "finance_payment_link_providers"
        assert model._meta.ordering == ["priority", "name"]
        assert model._meta.verbose_name == "Payment Link Provider"
        assert model._meta.verbose_name_plural == "Payment Link Providers"

    def test_string_representation_uses_display_name_when_available(self):
        provider = PaymentLinkProviderFactory(
            name="Canonical Provider",
            display_name="Customer-facing Provider",
        )

        assert str(provider) == "Customer-facing Provider"

    def test_string_representation_falls_back_to_name(self):
        provider = PaymentLinkProviderFactory(
            name="Canonical Provider",
            display_name="",
        )

        assert str(provider) == "Canonical Provider"


class TestPaymentLinkProviderChoices:
    @pytest.mark.parametrize(
        "provider_type",
        PaymentLinkProvider.ProviderType.values,
    )
    def test_accepts_all_provider_types(self, provider_type):
        provider = PaymentLinkProviderFactory(
            provider_type=provider_type,
        )

        provider.full_clean()
        assert provider.provider_type == provider_type

    @pytest.mark.parametrize(
        "status",
        PaymentLinkProvider.Status.values,
    )
    def test_accepts_all_status_values(self, status):
        provider = PaymentLinkProviderFactory(status=status)

        provider.full_clean()
        assert provider.status == status

    @pytest.mark.parametrize(
        "environment",
        PaymentLinkProvider.Environment.values,
    )
    def test_accepts_valid_environment_values(self, environment):
        provider = PaymentLinkProviderFactory(
            environment=environment,
            is_test_mode_supported=(
                environment != PaymentLinkProvider.Environment.PRODUCTION
            ),
            is_live_mode_supported=(
                environment != PaymentLinkProvider.Environment.SANDBOX
            ),
        )

        provider.full_clean()
        assert provider.environment == environment

    def test_rejects_unsupported_provider_type(self):
        provider = PaymentLinkProviderFactory.build(
            provider_type="unsupported",
        )

        with pytest.raises(ValidationError) as exc_info:
            provider.full_clean()

        assert "provider_type" in exc_info.value.message_dict

    def test_rejects_unsupported_status(self):
        provider = PaymentLinkProviderFactory.build(
            status="unsupported",
        )

        with pytest.raises(ValidationError) as exc_info:
            provider.full_clean()

        assert "status" in exc_info.value.message_dict

    def test_rejects_unsupported_environment(self):
        provider = PaymentLinkProviderFactory.build(
            environment="unsupported",
        )

        with pytest.raises(ValidationError) as exc_info:
            provider.full_clean()

        assert "environment" in exc_info.value.message_dict


class TestPaymentLinkProviderValidation:
    @pytest.mark.parametrize(
        "code",
        [
            "",
            "Uppercase",
            "contains spaces",
            "contains_underscore",
            "-leading-hyphen",
            "trailing-hyphen-",
            "double--hyphen",
            "special!character",
        ],
    )
    def test_rejects_invalid_provider_code(self, code):
        provider = PaymentLinkProviderFactory.build(code=code)

        with pytest.raises(ValidationError) as exc_info:
            provider.full_clean()

        assert "code" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "code",
        [
            "provider",
            "provider-1",
            "provider123",
            "123-provider",
            "provider-123-test",
        ],
    )
    def test_accepts_valid_provider_code(self, code):
        provider = PaymentLinkProviderFactory.build(code=code)

        provider.full_clean()

        assert provider.code == code

    @pytest.mark.parametrize(
        "name",
        [
            "",
            " ",
            "   ",
        ],
    )
    def test_rejects_blank_provider_name(self, name):
        provider = PaymentLinkProviderFactory.build(name=name)

        with pytest.raises(ValidationError) as exc_info:
            provider.full_clean()

        assert "name" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "currencies",
        [
            "NGN",
            {"currency": "NGN"},
            ["ngn"],
            ["Ngn"],
            ["NG"],
            ["USDD"],
            ["12A"],
            [None],
            [123],
        ],
    )
    def test_rejects_invalid_supported_currencies(self, currencies):
        provider = PaymentLinkProviderFactory.build(
            supported_currencies=currencies,
        )

        with pytest.raises(ValidationError) as exc_info:
            provider.full_clean()

        assert "supported_currencies" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "countries",
        [
            "NG",
            {"country": "NG"},
            ["ng"],
            ["Ng"],
            ["N"],
            ["NGA"],
            ["1G"],
            [None],
            [123],
        ],
    )
    def test_rejects_invalid_supported_countries(self, countries):
        provider = PaymentLinkProviderFactory.build(
            supported_countries=countries,
        )

        with pytest.raises(ValidationError) as exc_info:
            provider.full_clean()

        assert "supported_countries" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "methods",
        [
            "card",
            {"method": "card"},
            [""],
            [" "],
            [None],
            [123],
        ],
    )
    def test_rejects_invalid_supported_payment_methods(self, methods):
        provider = PaymentLinkProviderFactory.build(
            supported_payment_methods=methods,
        )

        with pytest.raises(ValidationError) as exc_info:
            provider.full_clean()

        assert "supported_payment_methods" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("capabilities", []),
            ("capabilities", ["refunds"]),
            ("capabilities", "refunds"),
            ("configuration_schema", []),
            ("configuration_schema", ["type"]),
            ("configuration_schema", "object"),
            ("metadata", []),
            ("metadata", ["key"]),
            ("metadata", "value"),
        ],
    )
    def test_rejects_non_dictionary_json_fields(self, field, value):
        provider = PaymentLinkProviderFactory.build(**{field: value})

        with pytest.raises(ValidationError) as exc_info:
            provider.full_clean()

        assert field in exc_info.value.message_dict

    def test_rejects_sandbox_environment_with_live_mode_enabled(self):
        provider = PaymentLinkProviderFactory.build(
            environment=PaymentLinkProvider.Environment.SANDBOX,
            is_test_mode_supported=True,
            is_live_mode_supported=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            provider.full_clean()

        assert "is_live_mode_supported" in exc_info.value.message_dict

    def test_rejects_production_environment_with_test_mode_enabled(self):
        provider = PaymentLinkProviderFactory.build(
            environment=PaymentLinkProvider.Environment.PRODUCTION,
            is_test_mode_supported=True,
            is_live_mode_supported=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            provider.full_clean()

        assert "is_test_mode_supported" in exc_info.value.message_dict

    def test_rejects_provider_with_no_supported_transaction_environment(self):
        provider = PaymentLinkProviderFactory.build(
            environment=PaymentLinkProvider.Environment.BOTH,
            is_test_mode_supported=False,
            is_live_mode_supported=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            provider.full_clean()

        assert "is_live_mode_supported" in exc_info.value.message_dict

    def test_accepts_sandbox_only_configuration(self):
        provider = PaymentLinkProviderFactory.build(sandbox_only=True)

        provider.full_clean()

        assert provider.supports_sandbox is True
        assert provider.supports_production is False

    def test_accepts_production_only_configuration(self):
        provider = PaymentLinkProviderFactory.build(production_only=True)

        provider.full_clean()

        assert provider.supports_sandbox is False
        assert provider.supports_production is True

    def test_accepts_both_environment_configuration(self):
        provider = PaymentLinkProviderFactory.build(
            environment=PaymentLinkProvider.Environment.BOTH,
            is_test_mode_supported=True,
            is_live_mode_supported=True,
        )

        provider.full_clean()

        assert provider.supports_sandbox is True
        assert provider.supports_production is True

    def test_rejects_invalid_configuration_without_persisting(self):
        provider = PaymentLinkProviderFactory.build(
            code="Invalid Code",
        )

        with pytest.raises(ValidationError):
            provider.save()

        assert not PaymentLinkProvider.objects.filter(
            code="Invalid Code",
        ).exists()

    def test_full_clean_detects_duplicate_provider_code(self):
        existing = PaymentLinkProviderFactory(code="duplicate-provider")
        duplicate = PaymentLinkProviderFactory.build(
            code=existing.code,
        )

        with pytest.raises(ValidationError) as exc_info:
            duplicate.full_clean()

        assert "code" in exc_info.value.message_dict


class TestPaymentLinkProviderProperties:
    @pytest.mark.parametrize(
        ("status", "expected"),
        [
            (PaymentLinkProvider.Status.ACTIVE, True),
            (PaymentLinkProvider.Status.INACTIVE, False),
            (PaymentLinkProvider.Status.MAINTENANCE, False),
            (PaymentLinkProvider.Status.DEPRECATED, False),
        ],
    )
    def test_is_active(self, status, expected):
        provider = PaymentLinkProviderFactory.build(status=status)

        assert provider.is_active is expected

    @pytest.mark.parametrize(
        ("status", "expected"),
        [
            (PaymentLinkProvider.Status.ACTIVE, True),
            (PaymentLinkProvider.Status.INACTIVE, False),
            (PaymentLinkProvider.Status.MAINTENANCE, False),
            (PaymentLinkProvider.Status.DEPRECATED, False),
        ],
    )
    def test_is_available(self, status, expected):
        provider = PaymentLinkProviderFactory.build(status=status)

        assert provider.is_available is expected

    @pytest.mark.parametrize(
        ("status", "expected"),
        [
            (PaymentLinkProvider.Status.ACTIVE, False),
            (PaymentLinkProvider.Status.INACTIVE, False),
            (PaymentLinkProvider.Status.MAINTENANCE, True),
            (PaymentLinkProvider.Status.DEPRECATED, False),
        ],
    )
    def test_is_maintenance(self, status, expected):
        provider = PaymentLinkProviderFactory.build(status=status)

        assert provider.is_maintenance is expected

    @pytest.mark.parametrize(
        ("status", "expected"),
        [
            (PaymentLinkProvider.Status.ACTIVE, False),
            (PaymentLinkProvider.Status.INACTIVE, False),
            (PaymentLinkProvider.Status.MAINTENANCE, False),
            (PaymentLinkProvider.Status.DEPRECATED, True),
        ],
    )
    def test_is_deprecated(self, status, expected):
        provider = PaymentLinkProviderFactory.build(status=status)

        assert provider.is_deprecated is expected

    @pytest.mark.parametrize(
        ("environment", "test_supported", "live_supported", "expected"),
        [
            (
                PaymentLinkProvider.Environment.SANDBOX,
                True,
                False,
                True,
            ),
            (
                PaymentLinkProvider.Environment.SANDBOX,
                False,
                False,
                False,
            ),
            (
                PaymentLinkProvider.Environment.PRODUCTION,
                False,
                True,
                False,
            ),
            (
                PaymentLinkProvider.Environment.PRODUCTION,
                False,
                False,
                False,
            ),
            (
                PaymentLinkProvider.Environment.BOTH,
                True,
                True,
                True,
            ),
            (
                PaymentLinkProvider.Environment.BOTH,
                False,
                True,
                False,
            ),
        ],
    )
    def test_supports_sandbox(
        self,
        environment,
        test_supported,
        live_supported,
        expected,
    ):
        provider = PaymentLinkProviderFactory.build(
            environment=environment,
            is_test_mode_supported=test_supported,
            is_live_mode_supported=live_supported,
        )

        assert provider.supports_sandbox is expected

    @pytest.mark.parametrize(
        ("environment", "test_supported", "live_supported", "expected"),
        [
            (
                PaymentLinkProvider.Environment.SANDBOX,
                True,
                False,
                False,
            ),
            (
                PaymentLinkProvider.Environment.PRODUCTION,
                False,
                True,
                True,
            ),
            (
                PaymentLinkProvider.Environment.PRODUCTION,
                False,
                False,
                False,
            ),
            (
                PaymentLinkProvider.Environment.BOTH,
                True,
                True,
                True,
            ),
            (
                PaymentLinkProvider.Environment.BOTH,
                True,
                False,
                False,
            ),
        ],
    )
    def test_supports_production(
        self,
        environment,
        test_supported,
        live_supported,
        expected,
    ):
        provider = PaymentLinkProviderFactory.build(
            environment=environment,
            is_test_mode_supported=test_supported,
            is_live_mode_supported=live_supported,
        )

        assert provider.supports_production is expected


class TestPaymentLinkProviderSupportedValues:
    def test_supports_currency_with_exact_code(self):
        provider = PaymentLinkProviderFactory.build(
            supported_currencies=["NGN", "USD"],
        )

        assert provider.supports_currency("NGN") is True

    def test_supports_currency_is_case_insensitive(self):
        provider = PaymentLinkProviderFactory.build(
            supported_currencies=["NGN"],
        )

        assert provider.supports_currency("ngn") is True

    def test_supports_currency_returns_false_for_unsupported_currency(self):
        provider = PaymentLinkProviderFactory.build(
            supported_currencies=["NGN"],
        )

        assert provider.supports_currency("EUR") is False

    def test_supports_currency_returns_false_for_empty_value(self):
        provider = PaymentLinkProviderFactory.build()

        assert provider.supports_currency("") is False

    def test_supports_currency_returns_false_when_supported_currencies_is_empty(self):
        provider = PaymentLinkProviderFactory.build(
            supported_currencies=[],
        )

        assert provider.supports_currency("NGN") is False

    def test_supports_country_with_exact_code(self):
        provider = PaymentLinkProviderFactory.build(
            supported_countries=["NG", "US"],
        )

        assert provider.supports_country("NG") is True

    def test_supports_country_is_case_insensitive(self):
        provider = PaymentLinkProviderFactory.build(
            supported_countries=["NG"],
        )

        assert provider.supports_country("ng") is True

    def test_supports_country_returns_false_for_unsupported_country(self):
        provider = PaymentLinkProviderFactory.build(
            supported_countries=["NG"],
        )

        assert provider.supports_country("GB") is False

    def test_supports_country_returns_false_for_empty_value(self):
        provider = PaymentLinkProviderFactory.build()

        assert provider.supports_country("") is False

    def test_supports_country_returns_false_when_supported_countries_is_empty(self):
        provider = PaymentLinkProviderFactory.build(
            supported_countries=[],
        )

        assert provider.supports_country("NG") is False

    def test_supports_payment_method_with_exact_code(self):
        provider = PaymentLinkProviderFactory.build(
            supported_payment_methods=["card", "bank-transfer"],
        )

        assert provider.supports_payment_method("card") is True

    def test_supports_payment_method_is_case_sensitive(self):
        provider = PaymentLinkProviderFactory.build(
            supported_payment_methods=["card"],
        )

        assert provider.supports_payment_method("CARD") is False

    def test_supports_payment_method_returns_false_for_unsupported_method(self):
        provider = PaymentLinkProviderFactory.build(
            supported_payment_methods=["card"],
        )

        assert provider.supports_payment_method("ussd") is False

    def test_supports_payment_method_returns_false_for_empty_value(self):
        provider = PaymentLinkProviderFactory.build()

        assert provider.supports_payment_method("") is False

    def test_supports_payment_method_returns_false_when_list_is_empty(self):
        provider = PaymentLinkProviderFactory.build(
            supported_payment_methods=[],
        )

        assert provider.supports_payment_method("card") is False

    def test_supports_capability_when_enabled(self):
        provider = PaymentLinkProviderFactory.build(
            capabilities={"refunds": True},
        )

        assert provider.supports_capability("refunds") is True

    @pytest.mark.parametrize(
        "value",
        [
            False,
            None,
            1,
            "true",
            [],
            {},
        ],
    )
    def test_supports_capability_requires_boolean_true(self, value):
        provider = PaymentLinkProviderFactory.build(
            capabilities={"refunds": value},
        )

        assert provider.supports_capability("refunds") is False

    def test_supports_capability_returns_false_for_unknown_capability(self):
        provider = PaymentLinkProviderFactory.build(
            capabilities={"refunds": True},
        )

        assert provider.supports_capability("recurring") is False

    def test_supports_capability_returns_false_for_empty_value(self):
        provider = PaymentLinkProviderFactory.build(
            capabilities={"refunds": True},
        )

        assert provider.supports_capability("") is False


class TestPaymentLinkProviderDatabaseConstraints:
    def test_provider_code_must_be_unique(self):
        PaymentLinkProviderFactory(code="unique-provider")

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkProvider.objects.create(
                    code="unique-provider",
                    name="Duplicate Provider",
                    environment=PaymentLinkProvider.Environment.BOTH,
                    is_test_mode_supported=True,
                    is_live_mode_supported=True,
                )

    def test_priority_must_be_nonnegative_at_database_level(self):
        provider = PaymentLinkProviderFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkProvider.objects.filter(pk=provider.pk).update(
                    priority=-1,
                )

    def test_model_ordering_uses_priority_then_name(self):
        third = PaymentLinkProviderFactory(
            code="provider-third",
            name="Third Provider",
            priority=20,
        )
        second = PaymentLinkProviderFactory(
            code="provider-second",
            name="Second Provider",
            priority=10,
        )
        first = PaymentLinkProviderFactory(
            code="provider-first",
            name="First Provider",
            priority=10,
        )

        result = list(PaymentLinkProvider.objects.all())

        assert result.index(first) < result.index(second)
        assert result.index(second) < result.index(third)

    def test_provider_indexes_are_configured(self):
        index_names = {
            index.name
            for index in PaymentLinkProvider._meta.indexes
        }

        assert {
            "plp_status_type_idx",
            "plp_status_priority_idx",
            "plp_type_priority_idx",
            "plp_featured_status_idx",
        }.issubset(index_names)

    def test_priority_check_constraint_is_configured(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentLinkProvider._meta.constraints
        }

        assert "plp_priority_nonnegative" in constraint_names


class TestPaymentLinkProviderPersistence:
    def test_provider_can_be_retrieved_by_primary_key(self):
        provider = PaymentLinkProviderFactory()

        retrieved = PaymentLinkProvider.objects.get(pk=provider.pk)

        assert retrieved == provider

    def test_provider_can_be_updated(self):
        provider = PaymentLinkProviderFactory()

        provider.name = "Updated Provider"
        provider.display_name = "Updated Display Name"
        provider.priority = 5
        provider.save()

        provider.refresh_from_db()

        assert provider.name == "Updated Provider"
        assert provider.display_name == "Updated Display Name"
        assert provider.priority == 5

    def test_provider_json_fields_persist_nested_values(self):
        provider = PaymentLinkProviderFactory(
            capabilities={
                "refunds": True,
                "transactions": {
                    "verification": True,
                    "settlement": False,
                },
            },
            configuration_schema={
                "type": "object",
                "properties": {
                    "merchant_id": {"type": "string"},
                },
            },
            metadata={
                "integration": {
                    "version": "1.0",
                    "enabled": True,
                },
            },
        )

        provider.refresh_from_db()

        assert provider.capabilities["transactions"]["verification"] is True
        assert provider.configuration_schema["properties"]["merchant_id"]["type"] == "string"
        assert provider.metadata["integration"]["version"] == "1.0"

    def test_provider_can_be_deleted(self):
        provider = PaymentLinkProviderFactory()
        provider_id = provider.pk

        provider.delete()

        assert not PaymentLinkProvider.objects.filter(pk=provider_id).exists()

    def test_model_does_not_define_provider_secret_fields(self):
        field_names = {
            field.name
            for field in PaymentLinkProvider._meta.get_fields()
        }

        forbidden_names = {
            "api_key",
            "secret_key",
            "access_token",
            "private_key",
            "client_secret",
            "credentials",
        }

        assert field_names.isdisjoint(forbidden_names)

    def test_created_and_updated_timestamps_are_datetime_values(self):
        provider = PaymentLinkProviderFactory()

        assert isinstance(provider.created_at, timezone.datetime)
        assert isinstance(provider.updated_at, timezone.datetime)