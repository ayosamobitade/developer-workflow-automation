from __future__ import annotations

import pytest
from django.db.models import QuerySet

from core.finance.payment_links.models.payment_options.payment_link_provider import (
    PaymentLinkProvider,
)
from core.finance.payment_links.selectors.payment_options.payment_link_provider_selector import (
    get_active_payment_link_providers,
    get_available_payment_link_providers,
    get_featured_payment_link_providers,
    get_payment_link_provider_by_code,
    get_payment_link_provider_by_id,
    get_payment_link_provider_by_id_or_raise,
    get_payment_link_provider_choices,
    get_payment_link_provider_count,
    get_payment_link_provider_queryset,
    get_payment_link_providers,
    get_payment_link_providers_by_status,
    get_payment_link_providers_by_type,
    get_payment_link_providers_requiring_test_mode,
    get_payment_link_providers_supporting_capability,
    get_payment_link_providers_supporting_country,
    get_payment_link_providers_supporting_currency,
    get_payment_link_providers_supporting_live_mode,
    get_payment_link_providers_supporting_payment_method,
    payment_link_provider_exists,
)
from core.finance.payment_links.tests.factories.payment_options.payment_link_provider_factory import (
    PaymentLinkProviderFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def provider():
    return PaymentLinkProviderFactory(
        code="provider-primary",
        name="Primary Provider",
        display_name="Primary Provider Display",
        supported_currencies=["NGN", "USD"],
        supported_countries=["NG", "US"],
        supported_payment_methods=["card", "bank_transfer"],
        capabilities={
            "refunds": True,
            "recurring": False,
            "verification": True,
        },
    )


def test_get_payment_link_provider_queryset_returns_queryset(provider):
    queryset = get_payment_link_provider_queryset()

    assert isinstance(queryset, QuerySet)
    assert provider in queryset


def test_get_payment_link_provider_by_id_returns_provider(provider):
    result = get_payment_link_provider_by_id(provider.pk)

    assert result == provider


def test_get_payment_link_provider_by_id_returns_none_for_missing_id():
    assert get_payment_link_provider_by_id(None) is None
    assert get_payment_link_provider_by_id("00000000-0000-0000-0000-000000000000") is None


def test_get_payment_link_provider_by_id_or_raise_returns_provider(provider):
    assert get_payment_link_provider_by_id_or_raise(provider.pk) == provider


def test_get_payment_link_provider_by_id_or_raise_raises_for_missing_id():
    with pytest.raises(PaymentLinkProvider.DoesNotExist):
        get_payment_link_provider_by_id_or_raise(
            "00000000-0000-0000-0000-000000000000"
        )


def test_get_payment_link_provider_by_code_returns_provider(provider):
    assert get_payment_link_provider_by_code(provider.code) == provider


def test_get_payment_link_provider_by_code_returns_none_for_missing_code():
    assert get_payment_link_provider_by_code("") is None
    assert get_payment_link_provider_by_code("missing-provider") is None


def test_get_payment_link_providers_returns_all_providers(provider):
    another = PaymentLinkProviderFactory(code="provider-another")

    results = get_payment_link_providers()

    assert provider in results
    assert another in results


def test_get_payment_link_providers_filters_by_provider_type():
    gateway = PaymentLinkProviderFactory(
        code="provider-gateway",
        provider_type=PaymentLinkProvider.ProviderType.PAYMENT_GATEWAY,
    )
    PaymentLinkProviderFactory(
        code="provider-bank",
        provider_type=PaymentLinkProvider.ProviderType.BANK,
    )

    results = get_payment_link_providers(
        provider_type=PaymentLinkProvider.ProviderType.PAYMENT_GATEWAY
    )

    assert list(results) == [gateway]


def test_get_payment_link_providers_filters_by_status():
    active = PaymentLinkProviderFactory(
        code="provider-active",
        status=PaymentLinkProvider.Status.ACTIVE,
    )
    PaymentLinkProviderFactory(
        code="provider-inactive",
        status=PaymentLinkProvider.Status.INACTIVE,
    )

    results = get_payment_link_providers(
        status=PaymentLinkProvider.Status.ACTIVE
    )

    assert list(results) == [active]


def test_get_payment_link_providers_filters_by_environment():
    sandbox = PaymentLinkProviderFactory(
        code="provider-sandbox",
        environment=PaymentLinkProvider.Environment.SANDBOX,
        is_test_mode_supported=True,
        is_live_mode_supported=False,
    )
    PaymentLinkProviderFactory(
        code="provider-production",
        environment=PaymentLinkProvider.Environment.PRODUCTION,
        is_test_mode_supported=False,
        is_live_mode_supported=True,
    )

    results = get_payment_link_providers(
        environment=PaymentLinkProvider.Environment.SANDBOX
    )

    assert list(results) == [sandbox]


@pytest.mark.parametrize("field,value", [
    ("is_featured", True),
    ("is_test_mode_supported", False),
    ("is_live_mode_supported", False),
])
def test_get_payment_link_providers_filters_boolean_fields(field, value):
    matching = PaymentLinkProviderFactory(
        code=f"provider-matching-{field}",
        **{field: value},
    )
    PaymentLinkProviderFactory(
        code=f"provider-other-{field}",
        **{field: not value},
    )

    results = get_payment_link_providers(**{field: value})

    assert list(results) == [matching]


def test_get_payment_link_providers_filters_supports_sandbox():
    sandbox = PaymentLinkProviderFactory(
        code="provider-sandbox-only",
        environment=PaymentLinkProvider.Environment.SANDBOX,
        is_test_mode_supported=True,
        is_live_mode_supported=False,
    )
    PaymentLinkProviderFactory(
        code="provider-production-only",
        environment=PaymentLinkProvider.Environment.PRODUCTION,
        is_test_mode_supported=False,
        is_live_mode_supported=True,
    )

    results = get_payment_link_providers(supports_sandbox=True)

    assert list(results) == [sandbox]


def test_get_payment_link_providers_filters_not_supporting_sandbox():
    production = PaymentLinkProviderFactory(
        code="provider-production-no-sandbox",
        environment=PaymentLinkProvider.Environment.PRODUCTION,
        is_test_mode_supported=False,
        is_live_mode_supported=True,
    )
    PaymentLinkProviderFactory(
        code="provider-both",
        environment=PaymentLinkProvider.Environment.BOTH,
        is_test_mode_supported=True,
        is_live_mode_supported=True,
    )

    results = get_payment_link_providers(supports_sandbox=False)

    assert list(results) == [production]


def test_get_payment_link_providers_filters_supports_production():
    production = PaymentLinkProviderFactory(
        code="provider-production-supported",
        environment=PaymentLinkProvider.Environment.PRODUCTION,
        is_test_mode_supported=False,
        is_live_mode_supported=True,
    )
    PaymentLinkProviderFactory(
        code="provider-sandbox-only",
        environment=PaymentLinkProvider.Environment.SANDBOX,
        is_test_mode_supported=True,
        is_live_mode_supported=False,
    )

    results = get_payment_link_providers(supports_production=True)

    assert list(results) == [production]


def test_get_payment_link_providers_filters_not_supporting_production():
    sandbox = PaymentLinkProviderFactory(
        code="provider-sandbox-no-production",
        environment=PaymentLinkProvider.Environment.SANDBOX,
        is_test_mode_supported=True,
        is_live_mode_supported=False,
    )
    PaymentLinkProviderFactory(
        code="provider-both",
        environment=PaymentLinkProvider.Environment.BOTH,
        is_test_mode_supported=True,
        is_live_mode_supported=True,
    )

    results = get_payment_link_providers(supports_production=False)

    assert list(results) == [sandbox]


def test_get_payment_link_providers_filters_by_currency(provider):
    matching = get_payment_link_providers(currency="ngn")

    assert list(matching) == [provider]


def test_get_payment_link_providers_filters_by_country(provider):
    matching = get_payment_link_providers(country="ng")

    assert list(matching) == [provider]


def test_get_payment_link_providers_filters_by_payment_method(provider):
    matching = get_payment_link_providers(payment_method="card")

    assert list(matching) == [provider]


def test_get_payment_link_providers_filters_by_capability(provider):
    matching = get_payment_link_providers(capability="refunds")
    non_matching = get_payment_link_providers(capability="recurring")

    assert list(matching) == [provider]
    assert list(non_matching) == []


def test_get_payment_link_providers_searches_code_name_display_name_and_description():
    by_code = PaymentLinkProviderFactory(
        code="unique-code-search",
        name="First Provider",
        display_name="First Display",
        description="First description",
    )
    by_name = PaymentLinkProviderFactory(
        code="second-provider",
        name="Unique Name Search",
        display_name="Second Display",
        description="Second description",
    )
    by_display_name = PaymentLinkProviderFactory(
        code="third-provider",
        name="Third Provider",
        display_name="Unique Display Search",
        description="Third description",
    )
    by_description = PaymentLinkProviderFactory(
        code="fourth-provider",
        name="Fourth Provider",
        display_name="Fourth Display",
        description="Unique Description Search",
    )

    assert list(get_payment_link_providers(search="unique-code")) == [by_code]
    assert list(get_payment_link_providers(search="Unique Name")) == [by_name]
    assert list(get_payment_link_providers(search="Unique Display")) == [
        by_display_name
    ]
    assert list(get_payment_link_providers(search="Unique Description")) == [
        by_description
    ]


def test_get_payment_link_providers_ignores_blank_search():
    provider = PaymentLinkProviderFactory(code="provider-blank-search")

    assert list(get_payment_link_providers(search="   ")) == [provider]


@pytest.mark.parametrize(
    ("ordering", "expected_codes"),
    [
        ("priority", ["provider-low", "provider-high"]),
        ("-priority", ["provider-high", "provider-low"]),
        ("name", ["provider-alpha", "provider-zulu"]),
        ("-name", ["provider-zulu", "provider-alpha"]),
        ("code", ["provider-alpha", "provider-zulu"]),
        ("-code", ["provider-zulu", "provider-alpha"]),
        ("provider_type", ["provider-alpha", "provider-zulu"]),
        ("status", ["provider-alpha", "provider-zulu"]),
    ],
)
def test_get_payment_link_providers_applies_allowed_ordering(
    ordering,
    expected_codes,
):
    PaymentLinkProviderFactory(
        code="provider-alpha",
        name="Alpha Provider",
        priority=20,
        provider_type=PaymentLinkProvider.ProviderType.BANK,
        status=PaymentLinkProvider.Status.ACTIVE,
    )
    PaymentLinkProviderFactory(
        code="provider-zulu",
        name="Zulu Provider",
        priority=1,
        provider_type=PaymentLinkProvider.ProviderType.PAYMENT_GATEWAY,
        status=PaymentLinkProvider.Status.INACTIVE,
    )

    if ordering in {"priority", "-priority"}:
        PaymentLinkProviderFactory(
            code="provider-high",
            name="High Priority",
            priority=10,
        )
        PaymentLinkProviderFactory(
            code="provider-low",
            name="Low Priority",
            priority=1,
        )

    results = get_payment_link_providers(ordering=ordering)

    assert [item.code for item in results] == expected_codes


def test_get_payment_link_providers_uses_default_ordering_for_invalid_ordering():
    second = PaymentLinkProviderFactory(
        code="provider-second",
        name="Second Provider",
        priority=20,
    )
    first = PaymentLinkProviderFactory(
        code="provider-first",
        name="First Provider",
        priority=10,
    )

    results = get_payment_link_providers(ordering="unsupported_field")

    assert list(results) == [first, second]


def test_get_active_payment_link_providers_returns_active_only():
    active = PaymentLinkProviderFactory(
        code="provider-active",
        status=PaymentLinkProvider.Status.ACTIVE,
    )
    PaymentLinkProviderFactory(
        code="provider-inactive",
        status=PaymentLinkProvider.Status.INACTIVE,
    )

    assert list(get_active_payment_link_providers()) == [active]


def test_get_active_payment_link_providers_supports_additional_filters():
    matching = PaymentLinkProviderFactory(
        code="provider-active-bank",
        status=PaymentLinkProvider.Status.ACTIVE,
        provider_type=PaymentLinkProvider.ProviderType.BANK,
        supported_currencies=["NGN"],
    )
    PaymentLinkProviderFactory(
        code="provider-inactive-bank",
        status=PaymentLinkProvider.Status.INACTIVE,
        provider_type=PaymentLinkProvider.ProviderType.BANK,
        supported_currencies=["NGN"],
    )
    PaymentLinkProviderFactory(
        code="provider-active-gateway",
        status=PaymentLinkProvider.Status.ACTIVE,
        provider_type=PaymentLinkProvider.ProviderType.PAYMENT_GATEWAY,
        supported_currencies=["NGN"],
    )

    results = get_active_payment_link_providers(
        provider_type=PaymentLinkProvider.ProviderType.BANK,
        currency="NGN",
    )

    assert list(results) == [matching]


def test_get_available_payment_link_providers_filters_sandbox_environment():
    sandbox = PaymentLinkProviderFactory(
        code="provider-sandbox",
        status=PaymentLinkProvider.Status.ACTIVE,
        environment=PaymentLinkProvider.Environment.SANDBOX,
        is_test_mode_supported=True,
        is_live_mode_supported=False,
    )
    both = PaymentLinkProviderFactory(
        code="provider-both",
        status=PaymentLinkProvider.Status.ACTIVE,
        environment=PaymentLinkProvider.Environment.BOTH,
        is_test_mode_supported=True,
        is_live_mode_supported=True,
    )
    PaymentLinkProviderFactory(
        code="provider-production",
        status=PaymentLinkProvider.Status.ACTIVE,
        environment=PaymentLinkProvider.Environment.PRODUCTION,
        is_test_mode_supported=False,
        is_live_mode_supported=True,
    )

    results = get_available_payment_link_providers(
        environment=PaymentLinkProvider.Environment.SANDBOX
    )

    assert set(results) == {sandbox, both}


def test_get_available_payment_link_providers_filters_production_environment():
    production = PaymentLinkProviderFactory(
        code="provider-production",
        status=PaymentLinkProvider.Status.ACTIVE,
        environment=PaymentLinkProvider.Environment.PRODUCTION,
        is_test_mode_supported=False,
        is_live_mode_supported=True,
    )
    both = PaymentLinkProviderFactory(
        code="provider-both",
        status=PaymentLinkProvider.Status.ACTIVE,
        environment=PaymentLinkProvider.Environment.BOTH,
        is_test_mode_supported=True,
        is_live_mode_supported=True,
    )
    PaymentLinkProviderFactory(
        code="provider-sandbox",
        status=PaymentLinkProvider.Status.ACTIVE,
        environment=PaymentLinkProvider.Environment.SANDBOX,
        is_test_mode_supported=True,
        is_live_mode_supported=False,
    )

    results = get_available_payment_link_providers(
        environment=PaymentLinkProvider.Environment.PRODUCTION
    )

    assert set(results) == {production, both}


def test_get_available_payment_link_providers_filters_both_environment():
    both = PaymentLinkProviderFactory(
        code="provider-both",
        status=PaymentLinkProvider.Status.ACTIVE,
        environment=PaymentLinkProvider.Environment.BOTH,
        is_test_mode_supported=True,
        is_live_mode_supported=True,
    )
    PaymentLinkProviderFactory(
        code="provider-sandbox",
        status=PaymentLinkProvider.Status.ACTIVE,
        environment=PaymentLinkProvider.Environment.SANDBOX,
        is_test_mode_supported=True,
        is_live_mode_supported=False,
    )

    results = get_available_payment_link_providers(
        environment=PaymentLinkProvider.Environment.BOTH
    )

    assert list(results) == [both]


def test_get_available_payment_link_providers_returns_none_for_invalid_environment():
    PaymentLinkProviderFactory(code="provider-active")

    results = get_available_payment_link_providers(environment="invalid")

    assert list(results) == []


def test_get_available_payment_link_providers_without_environment_returns_supported_providers():
    sandbox = PaymentLinkProviderFactory(
        code="provider-sandbox",
        status=PaymentLinkProvider.Status.ACTIVE,
        environment=PaymentLinkProvider.Environment.SANDBOX,
        is_test_mode_supported=True,
        is_live_mode_supported=False,
    )
    production = PaymentLinkProviderFactory(
        code="provider-production",
        status=PaymentLinkProvider.Status.ACTIVE,
        environment=PaymentLinkProvider.Environment.PRODUCTION,
        is_test_mode_supported=False,
        is_live_mode_supported=True,
    )
    PaymentLinkProviderFactory(
        code="provider-inactive",
        status=PaymentLinkProvider.Status.INACTIVE,
    )

    results = get_available_payment_link_providers()

    assert set(results) == {sandbox, production}


def test_get_available_payment_link_providers_applies_feature_filters():
    matching = PaymentLinkProviderFactory(
        code="provider-available-card",
        status=PaymentLinkProvider.Status.ACTIVE,
        supported_currencies=["NGN"],
        supported_countries=["NG"],
        supported_payment_methods=["card"],
        capabilities={"refunds": True},
    )
    PaymentLinkProviderFactory(
        code="provider-available-no-refunds",
        status=PaymentLinkProvider.Status.ACTIVE,
        supported_currencies=["NGN"],
        supported_countries=["NG"],
        supported_payment_methods=["card"],
        capabilities={"refunds": False},
    )

    results = get_available_payment_link_providers(
        currency="NGN",
        country="NG",
        payment_method="card",
        capability="refunds",
    )

    assert list(results) == [matching]


def test_get_featured_payment_link_providers_returns_active_featured_by_default():
    featured = PaymentLinkProviderFactory(
        code="provider-featured",
        is_featured=True,
        status=PaymentLinkProvider.Status.ACTIVE,
    )
    PaymentLinkProviderFactory(
        code="provider-not-featured",
        is_featured=False,
        status=PaymentLinkProvider.Status.ACTIVE,
    )
    PaymentLinkProviderFactory(
        code="provider-featured-inactive",
        is_featured=True,
        status=PaymentLinkProvider.Status.INACTIVE,
    )

    assert list(get_featured_payment_link_providers()) == [featured]


def test_get_featured_payment_link_providers_can_include_inactive():
    active = PaymentLinkProviderFactory(
        code="provider-featured-active",
        is_featured=True,
        status=PaymentLinkProvider.Status.ACTIVE,
    )
    inactive = PaymentLinkProviderFactory(
        code="provider-featured-inactive",
        is_featured=True,
        status=PaymentLinkProvider.Status.INACTIVE,
    )

    results = get_featured_payment_link_providers(active_only=False)

    assert set(results) == {active, inactive}


def test_get_featured_payment_link_providers_filters_by_type():
    matching = PaymentLinkProviderFactory(
        code="provider-featured-bank",
        is_featured=True,
        provider_type=PaymentLinkProvider.ProviderType.BANK,
    )
    PaymentLinkProviderFactory(
        code="provider-featured-gateway",
        is_featured=True,
        provider_type=PaymentLinkProvider.ProviderType.PAYMENT_GATEWAY,
    )

    results = get_featured_payment_link_providers(
        provider_type=PaymentLinkProvider.ProviderType.BANK
    )

    assert list(results) == [matching]


def test_get_payment_link_providers_by_type_can_filter_active():
    active = PaymentLinkProviderFactory(
        code="provider-active-bank",
        provider_type=PaymentLinkProvider.ProviderType.BANK,
        status=PaymentLinkProvider.Status.ACTIVE,
    )
    PaymentLinkProviderFactory(
        code="provider-inactive-bank",
        provider_type=PaymentLinkProvider.ProviderType.BANK,
        status=PaymentLinkProvider.Status.INACTIVE,
    )

    results = get_payment_link_providers_by_type(
        PaymentLinkProvider.ProviderType.BANK,
        active_only=True,
    )

    assert list(results) == [active]


def test_get_payment_link_providers_by_type_includes_all_statuses_by_default():
    active = PaymentLinkProviderFactory(
        code="provider-active-bank",
        provider_type=PaymentLinkProvider.ProviderType.BANK,
        status=PaymentLinkProvider.Status.ACTIVE,
    )
    inactive = PaymentLinkProviderFactory(
        code="provider-inactive-bank",
        provider_type=PaymentLinkProvider.ProviderType.BANK,
        status=PaymentLinkProvider.Status.INACTIVE,
    )

    results = get_payment_link_providers_by_type(
        PaymentLinkProvider.ProviderType.BANK
    )

    assert set(results) == {active, inactive}


def test_get_payment_link_providers_by_status():
    maintenance = PaymentLinkProviderFactory(
        code="provider-maintenance",
        status=PaymentLinkProvider.Status.MAINTENANCE,
    )
    PaymentLinkProviderFactory(
        code="provider-active",
        status=PaymentLinkProvider.Status.ACTIVE,
    )

    assert list(
        get_payment_link_providers_by_status(
            PaymentLinkProvider.Status.MAINTENANCE
        )
    ) == [maintenance]


def test_get_payment_link_providers_supporting_currency_defaults_to_active_only():
    matching = PaymentLinkProviderFactory(
        code="provider-ngn-active",
        status=PaymentLinkProvider.Status.ACTIVE,
        supported_currencies=["NGN"],
    )
    PaymentLinkProviderFactory(
        code="provider-ngn-inactive",
        status=PaymentLinkProvider.Status.INACTIVE,
        supported_currencies=["NGN"],
    )
    PaymentLinkProviderFactory(
        code="provider-usd-active",
        status=PaymentLinkProvider.Status.ACTIVE,
        supported_currencies=["USD"],
    )

    results = get_payment_link_providers_supporting_currency("ngn")

    assert list(results) == [matching]


def test_get_payment_link_providers_supporting_currency_can_include_inactive():
    active = PaymentLinkProviderFactory(
        code="provider-ngn-active",
        status=PaymentLinkProvider.Status.ACTIVE,
        supported_currencies=["NGN"],
    )
    inactive = PaymentLinkProviderFactory(
        code="provider-ngn-inactive",
        status=PaymentLinkProvider.Status.INACTIVE,
        supported_currencies=["NGN"],
    )

    results = get_payment_link_providers_supporting_currency(
        "NGN",
        active_only=False,
    )

    assert set(results) == {active, inactive}


def test_get_payment_link_providers_supporting_country_defaults_to_active_only():
    matching = PaymentLinkProviderFactory(
        code="provider-ng-active",
        status=PaymentLinkProvider.Status.ACTIVE,
        supported_countries=["NG"],
    )
    PaymentLinkProviderFactory(
        code="provider-ng-inactive",
        status=PaymentLinkProvider.Status.INACTIVE,
        supported_countries=["NG"],
    )

    results = get_payment_link_providers_supporting_country("ng")

    assert list(results) == [matching]


def test_get_payment_link_providers_supporting_country_can_include_inactive():
    active = PaymentLinkProviderFactory(
        code="provider-ng-active",
        status=PaymentLinkProvider.Status.ACTIVE,
        supported_countries=["NG"],
    )
    inactive = PaymentLinkProviderFactory(
        code="provider-ng-inactive",
        status=PaymentLinkProvider.Status.INACTIVE,
        supported_countries=["NG"],
    )

    results = get_payment_link_providers_supporting_country(
        "NG",
        active_only=False,
    )

    assert set(results) == {active, inactive}


def test_get_payment_link_providers_supporting_payment_method_defaults_to_active_only():
    matching = PaymentLinkProviderFactory(
        code="provider-card-active",
        status=PaymentLinkProvider.Status.ACTIVE,
        supported_payment_methods=["card"],
    )
    PaymentLinkProviderFactory(
        code="provider-card-inactive",
        status=PaymentLinkProvider.Status.INACTIVE,
        supported_payment_methods=["card"],
    )

    results = get_payment_link_providers_supporting_payment_method("card")

    assert list(results) == [matching]


def test_get_payment_link_providers_supporting_payment_method_can_include_inactive():
    active = PaymentLinkProviderFactory(
        code="provider-card-active",
        status=PaymentLinkProvider.Status.ACTIVE,
        supported_payment_methods=["card"],
    )
    inactive = PaymentLinkProviderFactory(
        code="provider-card-inactive",
        status=PaymentLinkProvider.Status.INACTIVE,
        supported_payment_methods=["card"],
    )

    results = get_payment_link_providers_supporting_payment_method(
        "card",
        active_only=False,
    )

    assert set(results) == {active, inactive}


def test_get_payment_link_providers_supporting_capability_defaults_to_active_only():
    matching = PaymentLinkProviderFactory(
        code="provider-refunds-active",
        status=PaymentLinkProvider.Status.ACTIVE,
        capabilities={"refunds": True},
    )
    PaymentLinkProviderFactory(
        code="provider-refunds-inactive",
        status=PaymentLinkProvider.Status.INACTIVE,
        capabilities={"refunds": True},
    )

    results = get_payment_link_providers_supporting_capability("refunds")

    assert list(results) == [matching]


def test_get_payment_link_providers_supporting_capability_can_include_inactive():
    active = PaymentLinkProviderFactory(
        code="provider-refunds-active",
        status=PaymentLinkProvider.Status.ACTIVE,
        capabilities={"refunds": True},
    )
    inactive = PaymentLinkProviderFactory(
        code="provider-refunds-inactive",
        status=PaymentLinkProvider.Status.INACTIVE,
        capabilities={"refunds": True},
    )

    results = get_payment_link_providers_supporting_capability(
        "refunds",
        active_only=False,
    )

    assert set(results) == {active, inactive}


def test_get_payment_link_providers_requiring_test_mode():
    sandbox = PaymentLinkProviderFactory(
        code="provider-sandbox",
        environment=PaymentLinkProvider.Environment.SANDBOX,
        is_test_mode_supported=True,
        is_live_mode_supported=False,
    )
    both = PaymentLinkProviderFactory(
        code="provider-both",
        environment=PaymentLinkProvider.Environment.BOTH,
        is_test_mode_supported=True,
        is_live_mode_supported=True,
    )
    PaymentLinkProviderFactory(
        code="provider-production",
        environment=PaymentLinkProvider.Environment.PRODUCTION,
        is_test_mode_supported=False,
        is_live_mode_supported=True,
    )

    results = get_payment_link_providers_requiring_test_mode()

    assert set(results) == {sandbox, both}


def test_get_payment_link_providers_supporting_live_mode():
    production = PaymentLinkProviderFactory(
        code="provider-production",
        environment=PaymentLinkProvider.Environment.PRODUCTION,
        is_test_mode_supported=False,
        is_live_mode_supported=True,
    )
    both = PaymentLinkProviderFactory(
        code="provider-both",
        environment=PaymentLinkProvider.Environment.BOTH,
        is_test_mode_supported=True,
        is_live_mode_supported=True,
    )
    PaymentLinkProviderFactory(
        code="provider-sandbox",
        environment=PaymentLinkProvider.Environment.SANDBOX,
        is_test_mode_supported=True,
        is_live_mode_supported=False,
    )

    results = get_payment_link_providers_supporting_live_mode()

    assert set(results) == {production, both}


def test_get_payment_link_provider_count_returns_total():
    PaymentLinkProviderFactory(code="provider-one")
    PaymentLinkProviderFactory(code="provider-two")
    PaymentLinkProviderFactory(code="provider-three")

    assert get_payment_link_provider_count() == 3


def test_get_payment_link_provider_count_filters_by_type_status_and_featured():
    PaymentLinkProviderFactory(
        code="provider-matching",
        provider_type=PaymentLinkProvider.ProviderType.BANK,
        status=PaymentLinkProvider.Status.ACTIVE,
        is_featured=True,
    )
    PaymentLinkProviderFactory(
        code="provider-wrong-status",
        provider_type=PaymentLinkProvider.ProviderType.BANK,
        status=PaymentLinkProvider.Status.INACTIVE,
        is_featured=True,
    )
    PaymentLinkProviderFactory(
        code="provider-wrong-type",
        provider_type=PaymentLinkProvider.ProviderType.PAYMENT_GATEWAY,
        status=PaymentLinkProvider.Status.ACTIVE,
        is_featured=True,
    )

    assert get_payment_link_provider_count(
        provider_type=PaymentLinkProvider.ProviderType.BANK,
        status=PaymentLinkProvider.Status.ACTIVE,
        is_featured=True,
    ) == 1


def test_payment_link_provider_exists_by_code():
    provider = PaymentLinkProviderFactory(code="provider-exists")

    assert payment_link_provider_exists(code=provider.code) is True
    assert payment_link_provider_exists(code="missing-provider") is False


def test_payment_link_provider_exists_by_id():
    provider = PaymentLinkProviderFactory()

    assert payment_link_provider_exists(provider_id=provider.pk) is True
    assert payment_link_provider_exists(
        provider_id="00000000-0000-0000-0000-000000000000"
    ) is False


def test_payment_link_provider_exists_can_filter_by_code_and_id():
    provider = PaymentLinkProviderFactory(code="provider-combined")

    assert payment_link_provider_exists(
        code=provider.code,
        provider_id=provider.pk,
    ) is True
    assert payment_link_provider_exists(
        code=provider.code,
        provider_id="00000000-0000-0000-0000-000000000000",
    ) is False


def test_payment_link_provider_exists_excludes_provider_id():
    provider = PaymentLinkProviderFactory(code="provider-excluded")

    assert payment_link_provider_exists(
        code=provider.code,
        exclude_id=provider.pk,
    ) is False


def test_payment_link_provider_exists_returns_false_without_lookup_arguments():
    PaymentLinkProviderFactory(code="provider-existing")

    assert payment_link_provider_exists() is False


def test_get_payment_link_provider_choices_returns_active_providers_by_default():
    active = PaymentLinkProviderFactory(
        code="provider-choice-active",
        status=PaymentLinkProvider.Status.ACTIVE,
    )
    PaymentLinkProviderFactory(
        code="provider-choice-inactive",
        status=PaymentLinkProvider.Status.INACTIVE,
    )

    results = get_payment_link_provider_choices()

    assert len(results) == 1
    assert results[0]["id"] == active.pk


def test_get_payment_link_provider_choices_can_include_inactive():
    active = PaymentLinkProviderFactory(
        code="provider-choice-active",
        status=PaymentLinkProvider.Status.ACTIVE,
    )
    inactive = PaymentLinkProviderFactory(
        code="provider-choice-inactive",
        status=PaymentLinkProvider.Status.INACTIVE,
    )

    results = get_payment_link_provider_choices(active_only=False)

    assert {item["id"] for item in results} == {active.pk, inactive.pk}


def test_get_payment_link_provider_choices_filters_by_provider_type():
    matching = PaymentLinkProviderFactory(
        code="provider-choice-bank",
        provider_type=PaymentLinkProvider.ProviderType.BANK,
    )
    PaymentLinkProviderFactory(
        code="provider-choice-gateway",
        provider_type=PaymentLinkProvider.ProviderType.PAYMENT_GATEWAY,
    )

    results = get_payment_link_provider_choices(
        provider_type=PaymentLinkProvider.ProviderType.BANK
    )

    assert [item["id"] for item in results] == [matching.pk]


def test_get_payment_link_provider_choices_returns_safe_fields_only():
    provider = PaymentLinkProviderFactory(
        code="provider-safe-choice",
        configuration_schema={"api_key": {"type": "string"}},
        metadata={"internal_reference": "private"},
        capabilities={"refunds": True},
    )

    results = get_payment_link_provider_choices()

    assert len(results) == 1
    choice = results[0]

    assert set(choice) == {
        "id",
        "code",
        "name",
        "display_name",
        "provider_type",
        "status",
        "environment",
        "is_featured",
        "is_test_mode_supported",
        "is_live_mode_supported",
        "priority",
    }
    assert choice["id"] == provider.pk
    assert "configuration_schema" not in choice
    assert "metadata" not in choice
    assert "capabilities" not in choice
    assert "supported_currencies" not in choice
    assert "supported_countries" not in choice
    assert "supported_payment_methods" not in choice


def test_get_payment_link_provider_choices_orders_by_priority_then_name():
    second = PaymentLinkProviderFactory(
        code="provider-choice-second",
        name="Second Provider",
        priority=10,
    )
    first = PaymentLinkProviderFactory(
        code="provider-choice-first",
        name="First Provider",
        priority=1,
    )

    results = get_payment_link_provider_choices()

    assert [item["id"] for item in results] == [first.pk, second.pk]