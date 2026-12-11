import pytest

from core.finance.payment_methods.models.core_payment_method.payment_method_provider import (
    PaymentMethodProvider,
)
from core.finance.payment_methods.selectors.core_payment_method.payment_method_provider_selector import (
    get_active_payment_method_providers,
    get_available_payment_method_providers,
    get_payment_method_provider_by_code,
    get_payment_method_provider_by_id,
    get_payment_method_provider_by_slug,
    get_payment_method_provider_count,
    get_payment_method_provider_queryset,
    get_payment_method_providers,
    get_payment_method_providers_by_category,
    get_payment_method_providers_by_country,
    get_payment_method_providers_by_currency,
    get_payment_method_providers_by_status,
    get_payment_method_providers_supporting_payment_method_type,
    get_verified_payment_method_providers,
    payment_method_provider_exists,
    search_payment_method_providers,
)
from core.finance.payment_methods.tests.factories.payment_method_provider_factory import (
    PaymentMethodProviderFactory,
)


pytestmark = pytest.mark.django_db


def test_get_payment_method_provider_queryset_returns_all_providers():
    first = PaymentMethodProviderFactory()
    second = PaymentMethodProviderFactory()

    queryset = get_payment_method_provider_queryset()

    assert queryset.count() == 2
    assert set(queryset) == {first, second}


def test_get_payment_method_provider_queryset_does_not_prefetch_relation_by_default():
    queryset = get_payment_method_provider_queryset()

    assert "supported_payment_method_types" not in queryset._prefetch_related_lookups


def test_get_payment_method_provider_queryset_can_prefetch_supported_types():
    queryset = get_payment_method_provider_queryset(
        include_supported_payment_method_types=True
    )

    assert "supported_payment_method_types" in queryset._prefetch_related_lookups


def test_get_payment_method_provider_by_id_returns_matching_provider():
    provider = PaymentMethodProviderFactory()

    result = get_payment_method_provider_by_id(provider.pk)

    assert result == provider


def test_get_payment_method_provider_by_id_returns_none_for_unknown_id():
    result = get_payment_method_provider_by_id("00000000-0000-0000-0000-000000000001")

    assert result is None


def test_get_payment_method_provider_by_id_supports_relation_prefetch():
    provider = PaymentMethodProviderFactory()

    result = get_payment_method_provider_by_id(
        provider.pk,
        include_supported_payment_method_types=True,
    )

    assert result == provider
    assert "supported_payment_method_types" in (
        result._prefetched_objects_cache
    )


def test_get_payment_method_provider_by_code_returns_matching_provider():
    provider = PaymentMethodProviderFactory(code="lookup_provider")

    result = get_payment_method_provider_by_code("lookup_provider")

    assert result == provider


def test_get_payment_method_provider_by_code_returns_none_for_unknown_code():
    result = get_payment_method_provider_by_code("unknown_provider")

    assert result is None


def test_get_payment_method_provider_by_code_supports_relation_prefetch():
    provider = PaymentMethodProviderFactory(code="prefetch_provider")

    result = get_payment_method_provider_by_code(
        "prefetch_provider",
        include_supported_payment_method_types=True,
    )

    assert result == provider
    assert "supported_payment_method_types" in (
        result._prefetched_objects_cache
    )


def test_get_payment_method_provider_by_slug_returns_matching_provider():
    provider = PaymentMethodProviderFactory(
        name="Slug Lookup Provider",
        code="slug_lookup_provider",
    )

    result = get_payment_method_provider_by_slug(provider.slug)

    assert result == provider


def test_get_payment_method_provider_by_slug_returns_none_for_unknown_slug():
    result = get_payment_method_provider_by_slug("unknown-provider")

    assert result is None


def test_get_payment_method_provider_by_slug_supports_relation_prefetch():
    provider = PaymentMethodProviderFactory(
        name="Prefetch Slug Provider",
        code="prefetch_slug_provider",
    )

    result = get_payment_method_provider_by_slug(
        provider.slug,
        include_supported_payment_method_types=True,
    )

    assert result == provider
    assert "supported_payment_method_types" in (
        result._prefetched_objects_cache
    )


def test_get_payment_method_providers_returns_all_in_default_order():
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

    result = list(get_payment_method_providers())

    assert result == [earlier, same_order_a, same_order_b, later]


@pytest.mark.parametrize(
    ("filter_kwargs", "matching_count"),
    [
        (
            {"category": PaymentMethodProvider.ProviderCategory.BANK},
            1,
        ),
        (
            {"status": PaymentMethodProvider.Status.SUSPENDED},
            1,
        ),
        ({"is_active": False}, 1),
        ({"is_verified": True}, 1),
        (
            {
                "category": PaymentMethodProvider.ProviderCategory.BANK,
                "status": PaymentMethodProvider.Status.ACTIVE,
                "is_active": True,
                "is_verified": True,
            },
            1,
        ),
    ],
)
def test_get_payment_method_providers_applies_optional_filters(
    filter_kwargs,
    matching_count,
):
    matching = PaymentMethodProviderFactory(
        name="Matching Provider",
        code="matching_provider",
        category=PaymentMethodProvider.ProviderCategory.BANK,
        status=PaymentMethodProvider.Status.ACTIVE,
        is_active=True,
        is_verified=True,
    )
    PaymentMethodProviderFactory(
        name="Nonmatching Provider",
        code="nonmatching_provider",
        category=PaymentMethodProvider.ProviderCategory.PAYMENT_GATEWAY,
        status=PaymentMethodProvider.Status.SUSPENDED,
        is_active=False,
        is_verified=False,
    )

    result = get_payment_method_providers(**filter_kwargs)

    assert result.count() == matching_count
    assert matching in result


def test_get_payment_method_providers_can_filter_false_boolean_values():
    matching = PaymentMethodProviderFactory(
        is_active=False,
        is_verified=False,
    )
    PaymentMethodProviderFactory(
        is_active=True,
        is_verified=True,
    )

    result = get_payment_method_providers(
        is_active=False,
        is_verified=False,
    )

    assert list(result) == [matching]


def test_get_payment_method_providers_can_prefetch_supported_types():
    queryset = get_payment_method_providers(
        include_supported_payment_method_types=True,
    )

    assert "supported_payment_method_types" in queryset._prefetch_related_lookups


def test_get_active_payment_method_providers_filters_active_flag_only():
    active_unverified = PaymentMethodProviderFactory(
        name="Active Unverified Provider",
        code="active_unverified_provider",
        is_active=True,
        is_verified=False,
        status=PaymentMethodProvider.Status.SUSPENDED,
    )
    PaymentMethodProviderFactory(
        name="Inactive Provider",
        code="inactive_provider",
        is_active=False,
        is_verified=True,
        status=PaymentMethodProvider.Status.ACTIVE,
    )

    result = get_active_payment_method_providers()

    assert list(result) == [active_unverified]


def test_get_active_payment_method_providers_supports_category_filter():
    matching = PaymentMethodProviderFactory(
        name="Active Bank Provider",
        code="active_bank_provider",
        category=PaymentMethodProvider.ProviderCategory.BANK,
        is_active=True,
    )
    PaymentMethodProviderFactory(
        name="Active Gateway Provider",
        code="active_gateway_provider",
        category=PaymentMethodProvider.ProviderCategory.PAYMENT_GATEWAY,
        is_active=True,
    )

    result = get_active_payment_method_providers(
        category=PaymentMethodProvider.ProviderCategory.BANK,
    )

    assert list(result) == [matching]


def test_get_active_payment_method_providers_can_prefetch_supported_types():
    queryset = get_active_payment_method_providers(
        include_supported_payment_method_types=True,
    )

    assert "supported_payment_method_types" in queryset._prefetch_related_lookups


def test_get_verified_payment_method_providers_filters_verified_flag():
    verified = PaymentMethodProviderFactory(
        name="Verified Provider",
        code="verified_provider",
        is_verified=True,
        status=PaymentMethodProvider.Status.SUSPENDED,
    )
    PaymentMethodProviderFactory(
        name="Unverified Provider",
        code="unverified_provider",
        is_verified=False,
    )

    assert list(get_verified_payment_method_providers()) == [verified]


def test_get_verified_payment_method_providers_supports_category_and_status():
    matching = PaymentMethodProviderFactory(
        name="Verified Bank Provider",
        code="verified_bank_provider",
        category=PaymentMethodProvider.ProviderCategory.BANK,
        status=PaymentMethodProvider.Status.ACTIVE,
        is_verified=True,
    )
    PaymentMethodProviderFactory(
        name="Verified Gateway Provider",
        code="verified_gateway_provider",
        category=PaymentMethodProvider.ProviderCategory.PAYMENT_GATEWAY,
        status=PaymentMethodProvider.Status.ACTIVE,
        is_verified=True,
    )
    PaymentMethodProviderFactory(
        name="Verified Suspended Bank Provider",
        code="verified_suspended_bank_provider",
        category=PaymentMethodProvider.ProviderCategory.BANK,
        status=PaymentMethodProvider.Status.SUSPENDED,
        is_verified=True,
    )

    result = get_verified_payment_method_providers(
        category=PaymentMethodProvider.ProviderCategory.BANK,
        status=PaymentMethodProvider.Status.ACTIVE,
    )

    assert list(result) == [matching]


def test_get_verified_payment_method_providers_can_prefetch_supported_types():
    queryset = get_verified_payment_method_providers(
        include_supported_payment_method_types=True,
    )

    assert "supported_payment_method_types" in queryset._prefetch_related_lookups


def test_get_available_payment_method_providers_requires_all_availability_conditions():
    available = PaymentMethodProviderFactory(
        name="Available Provider",
        code="available_provider",
        is_active=True,
        is_verified=True,
        status=PaymentMethodProvider.Status.ACTIVE,
    )
    PaymentMethodProviderFactory(
        name="Inactive Flag Provider",
        code="inactive_flag_provider",
        is_active=False,
        is_verified=True,
        status=PaymentMethodProvider.Status.ACTIVE,
    )
    PaymentMethodProviderFactory(
        name="Unverified Provider",
        code="unverified_provider",
        is_active=True,
        is_verified=False,
        status=PaymentMethodProvider.Status.ACTIVE,
    )
    PaymentMethodProviderFactory(
        name="Suspended Provider",
        code="suspended_provider",
        is_active=True,
        is_verified=True,
        status=PaymentMethodProvider.Status.SUSPENDED,
    )

    assert list(get_available_payment_method_providers()) == [available]


def test_get_available_payment_method_providers_supports_category_filter():
    matching = PaymentMethodProviderFactory(
        name="Available Bank Provider",
        code="available_bank_provider",
        category=PaymentMethodProvider.ProviderCategory.BANK,
        is_active=True,
        is_verified=True,
        status=PaymentMethodProvider.Status.ACTIVE,
    )
    PaymentMethodProviderFactory(
        name="Available Gateway Provider",
        code="available_gateway_provider",
        category=PaymentMethodProvider.ProviderCategory.PAYMENT_GATEWAY,
        is_active=True,
        is_verified=True,
        status=PaymentMethodProvider.Status.ACTIVE,
    )

    result = get_available_payment_method_providers(
        category=PaymentMethodProvider.ProviderCategory.BANK,
    )

    assert list(result) == [matching]


def test_get_available_payment_method_providers_can_prefetch_supported_types():
    queryset = get_available_payment_method_providers(
        include_supported_payment_method_types=True,
    )

    assert "supported_payment_method_types" in queryset._prefetch_related_lookups


def test_get_payment_method_providers_by_category_returns_matching_records():
    matching = PaymentMethodProviderFactory(
        name="Bank Provider",
        code="bank_provider",
        category=PaymentMethodProvider.ProviderCategory.BANK,
    )
    PaymentMethodProviderFactory(
        name="Gateway Provider",
        code="gateway_provider",
        category=PaymentMethodProvider.ProviderCategory.PAYMENT_GATEWAY,
    )

    result = get_payment_method_providers_by_category(
        PaymentMethodProvider.ProviderCategory.BANK,
    )

    assert list(result) == [matching]


def test_get_payment_method_providers_by_category_can_prefetch_types():
    queryset = get_payment_method_providers_by_category(
        PaymentMethodProvider.ProviderCategory.BANK,
        include_supported_payment_method_types=True,
    )

    assert "supported_payment_method_types" in queryset._prefetch_related_lookups


def test_get_payment_method_providers_by_status_returns_matching_records():
    matching = PaymentMethodProviderFactory(
        name="Suspended Provider",
        code="suspended_provider",
        status=PaymentMethodProvider.Status.SUSPENDED,
    )
    PaymentMethodProviderFactory(
        name="Active Provider",
        code="active_provider",
        status=PaymentMethodProvider.Status.ACTIVE,
    )

    result = get_payment_method_providers_by_status(
        PaymentMethodProvider.Status.SUSPENDED,
    )

    assert list(result) == [matching]


def test_get_payment_method_providers_by_status_can_prefetch_types():
    queryset = get_payment_method_providers_by_status(
        PaymentMethodProvider.Status.ACTIVE,
        include_supported_payment_method_types=True,
    )

    assert "supported_payment_method_types" in queryset._prefetch_related_lookups


def test_get_payment_method_providers_supporting_payment_method_type_filters_relation():
    from core.finance.payment_methods.models.core_payment_method.payment_method_type import (
        PaymentMethodType,
    )

    payment_method_type = PaymentMethodType.objects.create(
        name="Bank Transfer",
        code="bank_transfer",
    )
    matching = PaymentMethodProviderFactory(
        name="Supporting Provider",
        code="supporting_provider",
    )
    matching.supported_payment_method_types.add(payment_method_type)

    PaymentMethodProviderFactory(
        name="Unrelated Provider",
        code="unrelated_provider",
    )

    result = get_payment_method_providers_supporting_payment_method_type(
        payment_method_type.pk,
    )

    assert list(result) == [matching]


def test_get_payment_method_providers_supporting_payment_method_type_excludes_inactive_method_types():
    from core.finance.payment_methods.models.core_payment_method.payment_method_type import (
        PaymentMethodType,
    )

    payment_method_type = PaymentMethodType.objects.create(
        name="Inactive Bank Transfer",
        code="inactive_bank_transfer",
        is_active=False,
    )
    provider = PaymentMethodProviderFactory(
        name="Inactive Type Provider",
        code="inactive_type_provider",
    )
    provider.supported_payment_method_types.add(payment_method_type)

    result = get_payment_method_providers_supporting_payment_method_type(
        payment_method_type.pk,
    )

    assert list(result) == []


def test_get_payment_method_providers_supporting_payment_method_type_available_only():
    from core.finance.payment_methods.models.core_payment_method.payment_method_type import (
        PaymentMethodType,
    )

    payment_method_type = PaymentMethodType.objects.create(
        name="Card",
        code="card",
    )
    available = PaymentMethodProviderFactory(
        name="Available Card Provider",
        code="available_card_provider",
        is_active=True,
        is_verified=True,
        status=PaymentMethodProvider.Status.ACTIVE,
    )
    available.supported_payment_method_types.add(payment_method_type)

    unavailable = PaymentMethodProviderFactory(
        name="Unavailable Card Provider",
        code="unavailable_card_provider",
        is_active=True,
        is_verified=False,
        status=PaymentMethodProvider.Status.ACTIVE,
    )
    unavailable.supported_payment_method_types.add(payment_method_type)

    result = get_payment_method_providers_supporting_payment_method_type(
        payment_method_type.pk,
        available_only=True,
    )

    assert list(result) == [available]


def test_get_payment_method_providers_supporting_payment_method_type_returns_distinct_providers():
    from core.finance.payment_methods.models.core_payment_method.payment_method_type import (
        PaymentMethodType,
    )

    payment_method_type = PaymentMethodType.objects.create(
        name="Wallet",
        code="wallet",
    )
    provider = PaymentMethodProviderFactory(
        name="Wallet Provider",
        code="wallet_provider",
    )
    provider.supported_payment_method_types.add(payment_method_type)

    result = get_payment_method_providers_supporting_payment_method_type(
        payment_method_type.pk,
    )

    assert result.count() == 1


def test_get_payment_method_providers_by_country_returns_matching_and_unrestricted():
    matching = PaymentMethodProviderFactory(
        name="Nigeria Provider",
        code="nigeria_provider",
        supported_countries=["NG"],
    )
    unrestricted = PaymentMethodProviderFactory(
        name="Unrestricted Provider",
        code="unrestricted_provider",
        supported_countries=[],
    )
    PaymentMethodProviderFactory(
        name="Ghana Provider",
        code="ghana_provider",
        supported_countries=["GH"],
    )

    result = get_payment_method_providers_by_country("NG")

    assert set(result) == {matching, unrestricted}


def test_get_payment_method_providers_by_country_is_case_insensitive():
    provider = PaymentMethodProviderFactory(
        supported_countries=["ng", "Gh"],
    )

    assert list(get_payment_method_providers_by_country("NG")) == [provider]
    assert list(get_payment_method_providers_by_country("gh")) == [provider]


def test_get_payment_method_providers_by_country_ignores_non_string_entries():
    provider = PaymentMethodProviderFactory(
        supported_countries=["NG", None, 123, {"code": "GH"}],
    )

    result = get_payment_method_providers_by_country("NG")

    assert list(result) == [provider]


@pytest.mark.parametrize("country_code", ["", None])
def test_get_payment_method_providers_by_country_returns_empty_for_blank_code(
    country_code,
):
    PaymentMethodProviderFactory(supported_countries=[])

    assert not get_payment_method_providers_by_country(country_code).exists()


def test_get_payment_method_providers_by_country_available_only():
    available = PaymentMethodProviderFactory(
        name="Available Nigeria Provider",
        code="available_nigeria_provider",
        supported_countries=["NG"],
        is_active=True,
        is_verified=True,
        status=PaymentMethodProvider.Status.ACTIVE,
    )
    PaymentMethodProviderFactory(
        name="Unavailable Nigeria Provider",
        code="unavailable_nigeria_provider",
        supported_countries=["NG"],
        is_active=True,
        is_verified=False,
        status=PaymentMethodProvider.Status.ACTIVE,
    )
    PaymentMethodProviderFactory(
        name="Unrestricted Unavailable Provider",
        code="unrestricted_unavailable_provider",
        supported_countries=[],
        is_active=False,
        is_verified=True,
        status=PaymentMethodProvider.Status.ACTIVE,
    )

    result = get_payment_method_providers_by_country(
        "NG",
        available_only=True,
    )

    assert list(result) == [available]


def test_get_payment_method_providers_by_currency_returns_matching_and_unrestricted():
    matching = PaymentMethodProviderFactory(
        name="Naira Provider",
        code="naira_provider",
        supported_currencies=["NGN"],
    )
    unrestricted = PaymentMethodProviderFactory(
        name="Unrestricted Currency Provider",
        code="unrestricted_currency_provider",
        supported_currencies=[],
    )
    PaymentMethodProviderFactory(
        name="Dollar Provider",
        code="dollar_provider",
        supported_currencies=["USD"],
    )

    result = get_payment_method_providers_by_currency("NGN")

    assert set(result) == {matching, unrestricted}


def test_get_payment_method_providers_by_currency_is_case_insensitive():
    provider = PaymentMethodProviderFactory(
        supported_currencies=["ngn", "Ghs"],
    )

    assert list(get_payment_method_providers_by_currency("NGN")) == [provider]
    assert list(get_payment_method_providers_by_currency("ghs")) == [provider]


def test_get_payment_method_providers_by_currency_ignores_non_string_entries():
    provider = PaymentMethodProviderFactory(
        supported_currencies=["NGN", None, 123, {"code": "GHS"}],
    )

    result = get_payment_method_providers_by_currency("NGN")

    assert list(result) == [provider]


@pytest.mark.parametrize("currency_code", ["", None])
def test_get_payment_method_providers_by_currency_returns_empty_for_blank_code(
    currency_code,
):
    PaymentMethodProviderFactory(supported_currencies=[])

    assert not get_payment_method_providers_by_currency(currency_code).exists()


def test_get_payment_method_providers_by_currency_available_only():
    available = PaymentMethodProviderFactory(
        name="Available Naira Provider",
        code="available_naira_provider",
        supported_currencies=["NGN"],
        is_active=True,
        is_verified=True,
        status=PaymentMethodProvider.Status.ACTIVE,
    )
    PaymentMethodProviderFactory(
        name="Unverified Naira Provider",
        code="unverified_naira_provider",
        supported_currencies=["NGN"],
        is_active=True,
        is_verified=False,
        status=PaymentMethodProvider.Status.ACTIVE,
    )

    result = get_payment_method_providers_by_currency(
        "NGN",
        available_only=True,
    )

    assert list(result) == [available]


@pytest.mark.parametrize(
    ("search_field", "search_value"),
    [
        ("name", "Searchable Provider"),
        ("display_name", "Searchable Payments"),
        ("code", "searchable_provider"),
        ("slug", "searchable-provider"),
        ("description", "specialized payment processing"),
    ],
)
def test_search_payment_method_providers_searches_supported_fields(
    search_field,
    search_value,
):
    provider = PaymentMethodProviderFactory(
        name="Searchable Provider",
        code="searchable_provider",
        display_name="Searchable Payments",
        description="Specialized payment processing services.",
    )

    result = search_payment_method_providers(search_value)

    assert list(result) == [provider]


def test_search_payment_method_providers_is_case_insensitive():
    provider = PaymentMethodProviderFactory(
        name="Case Search Provider",
        code="case_search_provider",
    )

    assert list(search_payment_method_providers("CASE SEARCH")) == [provider]


def test_search_payment_method_providers_returns_empty_for_blank_term():
    PaymentMethodProviderFactory()

    assert not search_payment_method_providers("").exists()
    assert not search_payment_method_providers(None).exists()


def test_search_payment_method_providers_combines_optional_filters():
    matching = PaymentMethodProviderFactory(
        name="Search Bank Provider",
        code="search_bank_provider",
        category=PaymentMethodProvider.ProviderCategory.BANK,
        status=PaymentMethodProvider.Status.ACTIVE,
        is_active=True,
        is_verified=True,
    )
    PaymentMethodProviderFactory(
        name="Search Gateway Provider",
        code="search_gateway_provider",
        category=PaymentMethodProvider.ProviderCategory.PAYMENT_GATEWAY,
        status=PaymentMethodProvider.Status.ACTIVE,
        is_active=True,
        is_verified=True,
    )
    PaymentMethodProviderFactory(
        name="Search Suspended Bank Provider",
        code="search_suspended_bank_provider",
        category=PaymentMethodProvider.ProviderCategory.BANK,
        status=PaymentMethodProvider.Status.SUSPENDED,
        is_active=True,
        is_verified=True,
    )

    result = search_payment_method_providers(
        "Search",
        category=PaymentMethodProvider.ProviderCategory.BANK,
        status=PaymentMethodProvider.Status.ACTIVE,
        is_active=True,
        is_verified=True,
    )

    assert list(result) == [matching]


def test_search_payment_method_providers_can_prefetch_supported_types():
    queryset = search_payment_method_providers(
        "provider",
        include_supported_payment_method_types=True,
    )

    assert "supported_payment_method_types" in queryset._prefetch_related_lookups


def test_get_payment_method_provider_count_returns_total_count():
    PaymentMethodProviderFactory()
    PaymentMethodProviderFactory()

    assert get_payment_method_provider_count() == 2


def test_get_payment_method_provider_count_applies_filters():
    PaymentMethodProviderFactory(
        category=PaymentMethodProvider.ProviderCategory.BANK,
        is_active=True,
    )
    PaymentMethodProviderFactory(
        category=PaymentMethodProvider.ProviderCategory.BANK,
        is_active=False,
    )
    PaymentMethodProviderFactory(
        category=PaymentMethodProvider.ProviderCategory.PAYMENT_GATEWAY,
        is_active=True,
    )

    assert get_payment_method_provider_count(
        category=PaymentMethodProvider.ProviderCategory.BANK,
    ) == 2

    assert get_payment_method_provider_count(
        is_active=True,
    ) == 2

    assert get_payment_method_provider_count(
        category=PaymentMethodProvider.ProviderCategory.BANK,
        is_active=True,
    ) == 1


def test_payment_method_provider_exists_returns_false_without_lookup_values():
    PaymentMethodProviderFactory()

    assert payment_method_provider_exists() is False


def test_payment_method_provider_exists_by_id():
    provider = PaymentMethodProviderFactory()

    assert payment_method_provider_exists(provider_id=provider.pk) is True
    assert payment_method_provider_exists(
        provider_id="00000000-0000-0000-0000-000000000001"
    ) is False


def test_payment_method_provider_exists_by_code():
    provider = PaymentMethodProviderFactory(code="exists_by_code")

    assert payment_method_provider_exists(code=provider.code) is True
    assert payment_method_provider_exists(code="missing_code") is False


def test_payment_method_provider_exists_by_slug():
    provider = PaymentMethodProviderFactory()

    assert payment_method_provider_exists(slug=provider.slug) is True
    assert payment_method_provider_exists(slug="missing-slug") is False


def test_payment_method_provider_exists_requires_all_supplied_values_to_match_same_record():
    first = PaymentMethodProviderFactory(
        name="First Exists Provider",
        code="first_exists_provider",
    )
    second = PaymentMethodProviderFactory(
        name="Second Exists Provider",
        code="second_exists_provider",
    )

    assert payment_method_provider_exists(
        provider_id=first.pk,
        code=first.code,
        slug=first.slug,
    ) is True

    assert payment_method_provider_exists(
        provider_id=first.pk,
        code=second.code,
    ) is False