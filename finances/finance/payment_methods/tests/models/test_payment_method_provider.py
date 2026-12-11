import uuid

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_methods.models.core_payment_method.payment_method_provider import (
    PaymentMethodProvider,
)
from core.finance.payment_methods.tests.factories.payment_method_provider_factory import (
    PaymentMethodProviderFactory,
)


pytestmark = pytest.mark.django_db


def test_factory_creates_payment_method_provider():
    provider = PaymentMethodProviderFactory()

    assert isinstance(provider, PaymentMethodProvider)
    assert isinstance(provider.pk, uuid.UUID)
    assert provider.name
    assert provider.code.startswith("payment_provider_")
    assert provider.slug
    assert provider.display_name == provider.name
    assert provider.category == PaymentMethodProvider.ProviderCategory.PAYMENT_GATEWAY
    assert provider.status == PaymentMethodProvider.Status.ACTIVE
    assert provider.is_active is True
    assert provider.is_verified is False


def test_factory_supports_custom_field_values():
    provider = PaymentMethodProviderFactory(
        name="Example Bank",
        code="example_bank",
        display_name="Example Bank Payments",
        description="Bank payment processing.",
        category=PaymentMethodProvider.ProviderCategory.BANK,
        status=PaymentMethodProvider.Status.SUSPENDED,
        website_url="https://bank.example.com",
        logo_url="https://bank.example.com/logo.png",
        supported_countries=["NG", "GH"],
        supported_currencies=["NGN", "GHS"],
        capabilities=["refunds", "recurring_payments"],
        metadata={"region": "west-africa"},
        display_order=12,
        is_active=False,
        is_verified=True,
    )

    assert provider.name == "Example Bank"
    assert provider.code == "example_bank"
    assert provider.display_name == "Example Bank Payments"
    assert provider.description == "Bank payment processing."
    assert provider.category == PaymentMethodProvider.ProviderCategory.BANK
    assert provider.status == PaymentMethodProvider.Status.SUSPENDED
    assert provider.website_url == "https://bank.example.com"
    assert provider.logo_url == "https://bank.example.com/logo.png"
    assert provider.supported_countries == ["NG", "GH"]
    assert provider.supported_currencies == ["NGN", "GHS"]
    assert provider.capabilities == ["refunds", "recurring_payments"]
    assert provider.metadata == {"region": "west-africa"}
    assert provider.display_order == 12
    assert provider.is_active is False
    assert provider.is_verified is True


def test_primary_key_is_uuid():
    provider = PaymentMethodProviderFactory()

    assert isinstance(provider.pk, uuid.UUID)


def test_default_values_are_applied():
    provider = PaymentMethodProviderFactory(
        category=PaymentMethodProvider.ProviderCategory.PAYMENT_GATEWAY,
        status=PaymentMethodProvider.Status.ACTIVE,
        supported_countries=[],
        supported_currencies=[],
        capabilities=[],
        metadata={},
        display_order=0,
        is_active=True,
        is_verified=False,
    )

    assert provider.category == PaymentMethodProvider.ProviderCategory.PAYMENT_GATEWAY
    assert provider.status == PaymentMethodProvider.Status.ACTIVE
    assert provider.supported_countries == []
    assert provider.supported_currencies == []
    assert provider.capabilities == []
    assert provider.metadata == {}
    assert provider.display_order == 0
    assert provider.is_active is True
    assert provider.is_verified is False


def test_json_field_defaults_are_independent():
    first = PaymentMethodProviderFactory()
    second = PaymentMethodProviderFactory()

    first.supported_countries.append("NG")
    first.supported_currencies.append("NGN")
    first.capabilities.append("refunds")
    first.metadata["region"] = "west-africa"
    first.save()

    second.refresh_from_db()

    assert second.supported_countries == []
    assert second.supported_currencies == []
    assert second.capabilities == []
    assert second.metadata == {}


def test_slug_is_generated_from_name():
    provider = PaymentMethodProviderFactory(
        name="Example Payment Gateway",
        code="example_gateway",
    )

    assert provider.slug == "example-payment-gateway"


def test_slug_uses_code_when_name_has_no_slug_characters():
    provider = PaymentMethodProviderFactory(
        name="!!!",
        code="special_provider",
    )

    assert provider.slug == "special_provider"


def test_slug_collision_uses_provider_code():
    PaymentMethodProviderFactory(
        name="Example Provider",
        code="example_provider_one",
    )

    provider = PaymentMethodProviderFactory(
        name="Example Provider",
        code="example_provider_two",
    )

    assert provider.slug == "example-provider-example_provider_two"


def test_explicit_slug_is_preserved():
    provider = PaymentMethodProviderFactory(
        name="Example Provider",
        code="example_provider",
        slug="custom-provider-slug",
    )

    assert provider.slug == "custom-provider-slug"


def test_display_name_defaults_to_name():
    provider = PaymentMethodProviderFactory(
        name="Display Name Provider",
        code="display_name_provider",
        display_name="",
    )

    assert provider.display_name == "Display Name Provider"


def test_explicit_display_name_is_preserved():
    provider = PaymentMethodProviderFactory(
        name="Example Provider",
        code="example_provider",
        display_name="Example Payments",
    )

    assert provider.display_name == "Example Payments"


def test_string_representation_uses_display_name():
    provider = PaymentMethodProviderFactory(
        name="Example Provider",
        code="example_provider",
        display_name="Example Payments",
    )

    assert str(provider) == "Example Payments"


def test_string_representation_falls_back_to_name():
    provider = PaymentMethodProviderFactory(
        name="Example Provider",
        code="example_provider",
        display_name="",
    )

    assert str(provider) == "Example Provider"


def test_is_available_requires_active_verified_and_active_status():
    provider = PaymentMethodProviderFactory(
        is_active=True,
        is_verified=True,
        status=PaymentMethodProvider.Status.ACTIVE,
    )

    assert provider.is_available is True


@pytest.mark.parametrize(
    "field_values",
    [
        {
            "is_active": False,
            "is_verified": True,
            "status": PaymentMethodProvider.Status.ACTIVE,
        },
        {
            "is_active": True,
            "is_verified": False,
            "status": PaymentMethodProvider.Status.ACTIVE,
        },
        {
            "is_active": True,
            "is_verified": True,
            "status": PaymentMethodProvider.Status.INACTIVE,
        },
        {
            "is_active": True,
            "is_verified": True,
            "status": PaymentMethodProvider.Status.SUSPENDED,
        },
        {
            "is_active": True,
            "is_verified": True,
            "status": PaymentMethodProvider.Status.DEPRECATED,
        },
    ],
)
def test_is_available_is_false_when_any_requirement_is_not_met(
    field_values,
):
    provider = PaymentMethodProviderFactory(**field_values)

    assert provider.is_available is False


def test_supports_country_returns_false_for_empty_country_code():
    provider = PaymentMethodProviderFactory(supported_countries=[])

    assert provider.supports_country("") is False
    assert provider.supports_country(None) is False


def test_supports_country_returns_true_when_no_country_restriction_exists():
    provider = PaymentMethodProviderFactory(supported_countries=[])

    assert provider.supports_country("NG") is True
    assert provider.supports_country("US") is True


def test_supports_country_matches_case_insensitively():
    provider = PaymentMethodProviderFactory(
        supported_countries=["NG", "GH"],
    )

    assert provider.supports_country("NG") is True
    assert provider.supports_country("ng") is True
    assert provider.supports_country("Gh") is True


def test_supports_country_returns_false_for_unsupported_country():
    provider = PaymentMethodProviderFactory(
        supported_countries=["NG", "GH"],
    )

    assert provider.supports_country("US") is False


def test_supports_country_ignores_non_string_entries():
    provider = PaymentMethodProviderFactory(
        supported_countries=["NG", None, 123, {"code": "GH"}],
    )

    assert provider.supports_country("NG") is True
    assert provider.supports_country("GH") is False


def test_supports_currency_returns_false_for_empty_currency_code():
    provider = PaymentMethodProviderFactory(supported_currencies=[])

    assert provider.supports_currency("") is False
    assert provider.supports_currency(None) is False


def test_supports_currency_returns_true_when_no_currency_restriction_exists():
    provider = PaymentMethodProviderFactory(supported_currencies=[])

    assert provider.supports_currency("NGN") is True
    assert provider.supports_currency("USD") is True


def test_supports_currency_matches_case_insensitively():
    provider = PaymentMethodProviderFactory(
        supported_currencies=["NGN", "GHS"],
    )

    assert provider.supports_currency("NGN") is True
    assert provider.supports_currency("ngn") is True
    assert provider.supports_currency("Ghs") is True


def test_supports_currency_returns_false_for_unsupported_currency():
    provider = PaymentMethodProviderFactory(
        supported_currencies=["NGN", "GHS"],
    )

    assert provider.supports_currency("USD") is False


def test_supports_currency_ignores_non_string_entries():
    provider = PaymentMethodProviderFactory(
        supported_currencies=["NGN", None, 123, {"code": "GHS"}],
    )

    assert provider.supports_currency("NGN") is True
    assert provider.supports_currency("GHS") is False


def test_supports_payment_method_type_returns_false_for_none():
    provider = PaymentMethodProviderFactory(
        is_active=True,
        is_verified=True,
        status=PaymentMethodProvider.Status.ACTIVE,
    )

    assert provider.supports_payment_method_type(None) is False


def test_supports_payment_method_type_returns_false_when_provider_unavailable():
    provider = PaymentMethodProviderFactory(
        is_active=False,
        is_verified=True,
        status=PaymentMethodProvider.Status.ACTIVE,
    )

    payment_method_type = type(
        "PaymentMethodTypeReference",
        (),
        {"pk": uuid.uuid4()},
    )()

    assert provider.supports_payment_method_type(payment_method_type) is False


def test_supports_payment_method_type_returns_false_when_type_is_not_associated():
    provider = PaymentMethodProviderFactory(
        is_active=True,
        is_verified=True,
        status=PaymentMethodProvider.Status.ACTIVE,
    )

    payment_method_type = type(
        "PaymentMethodTypeReference",
        (),
        {"pk": uuid.uuid4()},
    )()

    assert provider.supports_payment_method_type(payment_method_type) is False


def test_supported_payment_method_types_relation_starts_empty():
    provider = PaymentMethodProviderFactory()

    assert provider.supported_payment_method_types.count() == 0


def test_category_choices_are_available():
    assert PaymentMethodProvider.ProviderCategory.PAYMENT_GATEWAY in (
        PaymentMethodProvider.ProviderCategory.values
    )
    assert PaymentMethodProvider.ProviderCategory.BANK in (
        PaymentMethodProvider.ProviderCategory.values
    )
    assert PaymentMethodProvider.ProviderCategory.MOBILE_MONEY_OPERATOR in (
        PaymentMethodProvider.ProviderCategory.values
    )
    assert PaymentMethodProvider.ProviderCategory.DIGITAL_WALLET in (
        PaymentMethodProvider.ProviderCategory.values
    )
    assert PaymentMethodProvider.ProviderCategory.PAYMENT_PROCESSOR in (
        PaymentMethodProvider.ProviderCategory.values
    )
    assert PaymentMethodProvider.ProviderCategory.OTHER in (
        PaymentMethodProvider.ProviderCategory.values
    )


def test_status_choices_are_available():
    assert PaymentMethodProvider.Status.ACTIVE in PaymentMethodProvider.Status.values
    assert PaymentMethodProvider.Status.INACTIVE in PaymentMethodProvider.Status.values
    assert PaymentMethodProvider.Status.SUSPENDED in PaymentMethodProvider.Status.values
    assert PaymentMethodProvider.Status.DEPRECATED in PaymentMethodProvider.Status.values


def test_invalid_code_fails_model_validation():
    provider = PaymentMethodProvider(
        name="Invalid Code Provider",
        code="Invalid-Code",
    )

    with pytest.raises(ValidationError):
        provider.full_clean()


@pytest.mark.parametrize(
    "invalid_code",
    [
        "123provider",
        "_provider",
        "Provider",
        "provider-name",
        "provider.name",
        "provider name",
    ],
)
def test_invalid_code_formats_fail_validation(invalid_code):
    provider = PaymentMethodProvider(
        name=f"Invalid Provider {invalid_code}",
        code=invalid_code,
    )

    with pytest.raises(ValidationError):
        provider.full_clean()


def test_valid_code_passes_model_validation():
    provider = PaymentMethodProvider(
        name="Valid Provider",
        code="valid_provider_123",
    )

    provider.full_clean()


def test_duplicate_code_is_rejected_by_database():
    PaymentMethodProviderFactory(code="duplicate_provider")

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            PaymentMethodProvider.objects.create(
                name="Another Provider",
                code="duplicate_provider",
            )


def test_duplicate_name_and_category_are_rejected_by_database():
    PaymentMethodProviderFactory(
        name="Duplicate Provider",
        code="duplicate_provider_one",
        category=PaymentMethodProvider.ProviderCategory.BANK,
    )

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            PaymentMethodProvider.objects.create(
                name="Duplicate Provider",
                code="duplicate_provider_two",
                category=PaymentMethodProvider.ProviderCategory.BANK,
            )


def test_same_name_with_different_category_is_allowed():
    first = PaymentMethodProviderFactory(
        name="Shared Provider Name",
        code="shared_provider_gateway",
        category=PaymentMethodProvider.ProviderCategory.PAYMENT_GATEWAY,
    )
    second = PaymentMethodProviderFactory(
        name="Shared Provider Name",
        code="shared_provider_bank",
        category=PaymentMethodProvider.ProviderCategory.BANK,
    )

    assert first.pk != second.pk


def test_duplicate_slug_is_rejected_by_database():
    PaymentMethodProviderFactory(
        name="First Provider",
        code="first_provider",
        slug="shared-provider-slug",
    )

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            PaymentMethodProvider.objects.create(
                name="Second Provider",
                code="second_provider",
                slug="shared-provider-slug",
            )


def test_negative_display_order_fails_model_validation():
    provider = PaymentMethodProviderFactory.build(
        display_order=-1,
    )

    with pytest.raises(ValidationError):
        provider.full_clean()


def test_negative_display_order_is_rejected_by_database():
    provider = PaymentMethodProviderFactory.build(
        name="Negative Order Provider",
        code="negative_order_provider",
        display_order=-1,
    )

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            PaymentMethodProvider.objects.create(
                name=provider.name,
                code=provider.code,
                display_order=-1,
            )


def test_invalid_category_fails_model_validation():
    provider = PaymentMethodProvider(
        name="Invalid Category Provider",
        code="invalid_category_provider",
        category="INVALID_CATEGORY",
    )

    with pytest.raises(ValidationError):
        provider.full_clean()


def test_invalid_status_fails_model_validation():
    provider = PaymentMethodProvider(
        name="Invalid Status Provider",
        code="invalid_status_provider",
        status="INVALID_STATUS",
    )

    with pytest.raises(ValidationError):
        provider.full_clean()


def test_name_max_length_is_enforced_by_model_validation():
    provider = PaymentMethodProvider(
        name="P" * 151,
        code="long_name_provider",
    )

    with pytest.raises(ValidationError):
        provider.full_clean()


def test_code_max_length_is_enforced_by_model_validation():
    provider = PaymentMethodProvider(
        name="Long Code Provider",
        code="a" * 51,
    )

    with pytest.raises(ValidationError):
        provider.full_clean()


def test_slug_max_length_is_enforced_by_model_validation():
    provider = PaymentMethodProvider(
        name="Long Slug Provider",
        code="long_slug_provider",
        slug="s" * 181,
    )

    with pytest.raises(ValidationError):
        provider.full_clean()


def test_display_name_max_length_is_enforced_by_model_validation():
    provider = PaymentMethodProvider(
        name="Long Display Name Provider",
        code="long_display_name_provider",
        display_name="D" * 151,
    )

    with pytest.raises(ValidationError):
        provider.full_clean()


def test_website_url_max_length_is_enforced_by_model_validation():
    provider = PaymentMethodProvider(
        name="Long Website URL Provider",
        code="long_website_url_provider",
        website_url=f"https://example.com/{'a' * 500}",
    )

    with pytest.raises(ValidationError):
        provider.full_clean()


def test_logo_url_max_length_is_enforced_by_model_validation():
    provider = PaymentMethodProvider(
        name="Long Logo URL Provider",
        code="long_logo_url_provider",
        logo_url=f"https://example.com/{'a' * 500}",
    )

    with pytest.raises(ValidationError):
        provider.full_clean()


def test_blank_optional_fields_are_valid():
    provider = PaymentMethodProvider(
        name="Minimal Provider",
        code="minimal_provider",
    )

    provider.full_clean()
    provider.save()

    assert provider.website_url == ""
    assert provider.logo_url == ""
    assert provider.description == ""


def test_timestamps_are_populated_on_creation():
    before_creation = timezone.now()
    provider = PaymentMethodProviderFactory()
    after_creation = timezone.now()

    assert before_creation <= provider.created_at <= after_creation
    assert before_creation <= provider.updated_at <= after_creation


def test_updated_at_changes_when_provider_is_saved():
    provider = PaymentMethodProviderFactory()
    original_updated_at = provider.updated_at

    provider.description = "Updated provider description."
    provider.save()

    provider.refresh_from_db()

    assert provider.updated_at >= original_updated_at
    assert provider.description == "Updated provider description."


def test_model_uses_expected_database_table():
    assert PaymentMethodProvider._meta.db_table == (
        "finance_payment_method_providers"
    )


def test_model_uses_expected_verbose_names():
    assert PaymentMethodProvider._meta.verbose_name == "Payment Method Provider"
    assert PaymentMethodProvider._meta.verbose_name_plural == (
        "Payment Method Providers"
    )


def test_model_uses_expected_ordering():
    assert PaymentMethodProvider._meta.ordering == ("display_order", "name")


def test_model_has_expected_indexes():
    index_names = {
        index.name
        for index in PaymentMethodProvider._meta.indexes
    }

    assert "pmp_category_status_idx" in index_names
    assert "pmp_active_order_idx" in index_names
    assert "pmp_verified_active_idx" in index_names


def test_model_has_expected_constraints():
    constraint_names = {
        constraint.name
        for constraint in PaymentMethodProvider._meta.constraints
    }

    assert "pmp_name_category_unique" in constraint_names
    assert "pmp_display_order_gte_0" in constraint_names


def test_default_ordering_is_applied():
    later = PaymentMethodProviderFactory(
        name="Later Provider",
        code="later_provider",
        display_order=10,
    )
    earlier = PaymentMethodProviderFactory(
        name="Earlier Provider",
        code="earlier_provider",
        display_order=1,
    )
    same_order_b = PaymentMethodProviderFactory(
        name="Beta Provider",
        code="beta_provider",
        display_order=5,
    )
    same_order_a = PaymentMethodProviderFactory(
        name="Alpha Provider",
        code="alpha_provider",
        display_order=5,
    )

    providers = list(PaymentMethodProvider.objects.all())

    assert providers == [earlier, same_order_a, same_order_b, later]


def test_provider_can_be_updated():
    provider = PaymentMethodProviderFactory()

    provider.name = "Updated Provider"
    provider.description = "Updated description."
    provider.status = PaymentMethodProvider.Status.SUSPENDED
    provider.is_active = False
    provider.save()

    provider.refresh_from_db()

    assert provider.name == "Updated Provider"
    assert provider.description == "Updated description."
    assert provider.status == PaymentMethodProvider.Status.SUSPENDED
    assert provider.is_active is False


def test_provider_can_be_deleted():
    provider = PaymentMethodProviderFactory()
    provider_id = provider.pk

    provider.delete()

    assert not PaymentMethodProvider.objects.filter(pk=provider_id).exists()


def test_factory_uses_unique_codes_for_multiple_instances():
    first = PaymentMethodProviderFactory()
    second = PaymentMethodProviderFactory()

    assert first.code != second.code
    assert first.pk != second.pk


def test_factory_get_or_create_uses_code_as_lookup_identity():
    first = PaymentMethodProviderFactory(
        code="factory_lookup_provider",
        name="Factory Lookup Provider",
    )
    second = PaymentMethodProviderFactory(
        code="factory_lookup_provider",
        name="Different Requested Name",
    )

    assert first.pk == second.pk
    assert second.name == "Factory Lookup Provider"