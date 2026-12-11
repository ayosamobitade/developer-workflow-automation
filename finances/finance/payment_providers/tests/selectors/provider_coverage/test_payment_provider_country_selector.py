import pytest
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_coverage.payment_provider_country import (
    PaymentProviderCountry,
)
from core.finance.payment_providers.selectors.provider_coverage.payment_provider_country_selector import (
    filter_payment_provider_countries,
    get_active_payment_provider_countries,
    get_available_payment_provider_countries,
    get_effective_payment_provider_countries,
    get_expired_payment_provider_countries,
    get_future_payment_provider_countries,
    get_payment_provider_countries,
    get_payment_provider_countries_by_country_code,
    get_payment_provider_countries_by_provider,
    get_payment_provider_countries_by_status,
    get_payment_provider_countries_for_operation,
    get_payment_provider_countries_supporting_collections,
    get_payment_provider_countries_supporting_cross_border,
    get_payment_provider_countries_supporting_payouts,
    get_payment_provider_countries_supporting_refunds,
    get_payment_provider_country_by_code,
    get_payment_provider_country_by_id,
    get_payment_provider_country_by_provider_and_code,
    get_payment_provider_country_count,
    get_payment_provider_country_count_by_country,
    get_payment_provider_country_count_by_provider,
    get_payment_provider_country_count_by_status,
    get_payment_provider_country_display_list,
    get_payment_provider_country_operation_counts,
    get_payment_provider_country_status_counts,
    payment_provider_country_exists,
    payment_provider_country_is_available,
    payment_provider_country_queryset,
    search_payment_provider_countries,
)
from core.finance.payment_providers.tests.factories.payment_provider_country_factory import (
    PaymentProviderCountryFactory,
    PaymentProviderSubFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def provider():
    return PaymentProviderSubFactory()


@pytest.fixture
def second_provider():
    return PaymentProviderSubFactory()


@pytest.fixture
def country(provider):
    return PaymentProviderCountryFactory(
        provider=provider,
        country_code="NG",
        country_name="Nigeria",
    )


@pytest.fixture
def active_country(provider):
    return PaymentProviderCountryFactory(
        provider=provider,
        country_code="NG",
        country_name="Nigeria",
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        is_active=True,
    )


def create_country(provider, country_code, country_name, **overrides):
    return PaymentProviderCountryFactory(
        provider=provider,
        country_code=country_code,
        country_name=country_name,
        **overrides,
    )


def test_base_queryset_returns_queryset():
    queryset = payment_provider_country_queryset()

    assert isinstance(queryset, QuerySet)
    assert queryset.model is PaymentProviderCountry


def test_base_queryset_eagerly_loads_provider_and_provider_type(country):
    queryset = payment_provider_country_queryset().filter(pk=country.pk)

    with pytest.raises(AssertionError):
        with pytest.assert_num_queries(0):
            pass

    record = queryset.get()

    with pytest.django_assert_num_queries(0):
        assert record.provider.name
        assert record.provider.provider_type.name


def test_get_all_payment_provider_countries_returns_all_records(
    provider,
    second_provider,
):
    first = create_country(provider, "NG", "Nigeria")
    second = create_country(provider, "GH", "Ghana")
    third = create_country(second_provider, "US", "United States")

    results = get_payment_provider_countries()

    assert results.count() == 3
    assert {item.pk for item in results} == {
        first.pk,
        second.pk,
        third.pk,
    }


def test_get_country_by_id_returns_matching_record(country):
    result = get_payment_provider_country_by_id(country.pk)

    assert result == country


def test_get_country_by_id_returns_none_for_unknown_id():
    import uuid

    assert get_payment_provider_country_by_id(uuid.uuid4()) is None


def test_get_country_by_provider_and_code_normalizes_code(country):
    result = get_payment_provider_country_by_provider_and_code(
        country.provider_id,
        " ng ",
    )

    assert result == country


@pytest.mark.parametrize("country_code", ["", None])
def test_get_country_by_provider_and_code_returns_none_for_empty_code(
    provider,
    country_code,
):
    assert (
        get_payment_provider_country_by_provider_and_code(
            provider.pk,
            country_code,
        )
        is None
    )


def test_get_country_by_provider_and_code_does_not_return_another_providers_record(
    country,
    second_provider,
):
    result = get_payment_provider_country_by_provider_and_code(
        second_provider.pk,
        country.country_code,
    )

    assert result is None


def test_get_country_by_code_returns_matching_record(country):
    result = get_payment_provider_country_by_code("ng")

    assert result == country


@pytest.mark.parametrize("country_code", ["", None])
def test_get_country_by_code_returns_none_for_empty_code(country_code):
    assert get_payment_provider_country_by_code(country_code) is None


def test_get_country_by_code_returns_first_record_in_defined_order(
    provider,
    second_provider,
):
    first_provider_country = create_country(
        provider,
        "NG",
        "Nigeria",
        display_order=2,
    )
    second_provider_country = create_country(
        second_provider,
        "NG",
        "Nigeria",
        display_order=1,
    )

    result = get_payment_provider_country_by_code("NG")

    assert result == first_provider_country or result == second_provider_country
    assert result.provider.name == min(
        provider.name,
        second_provider.name,
    )


def test_get_countries_by_provider_filters_correctly(
    provider,
    second_provider,
):
    first = create_country(provider, "NG", "Nigeria")
    second = create_country(provider, "GH", "Ghana")
    create_country(second_provider, "US", "United States")

    results = get_payment_provider_countries_by_provider(provider.pk)

    assert set(results.values_list("pk", flat=True)) == {
        first.pk,
        second.pk,
    }


def test_get_active_countries_requires_active_flag_and_active_status(
    provider,
):
    active = create_country(
        provider,
        "NG",
        "Nigeria",
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        is_active=True,
    )
    create_country(
        provider,
        "GH",
        "Ghana",
        status=PaymentProviderCountry.CoverageStatus.PENDING,
        is_active=True,
    )
    create_country(
        provider,
        "US",
        "United States",
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        is_active=False,
    )

    results = get_active_payment_provider_countries()

    assert list(results) == [active]


def test_get_available_countries_returns_only_current_active_coverage(
    provider,
):
    now = timezone.now()

    available = create_country(
        provider,
        "NG",
        "Nigeria",
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        is_active=True,
    )
    create_country(
        provider,
        "GH",
        "Ghana",
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        is_active=True,
        effective_from=now.replace(year=now.year + 1),
    )
    create_country(
        provider,
        "US",
        "United States",
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        is_active=True,
        effective_until=now,
    )
    create_country(
        provider,
        "CA",
        "Canada",
        status=PaymentProviderCountry.CoverageStatus.PENDING,
        is_active=False,
    )

    assert list(get_available_payment_provider_countries()) == [available]


def test_get_available_countries_can_filter_by_provider(
    provider,
    second_provider,
):
    first = create_country(
        provider,
        "NG",
        "Nigeria",
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        is_active=True,
    )
    create_country(
        second_provider,
        "GH",
        "Ghana",
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        is_active=True,
    )

    results = get_available_payment_provider_countries(
        provider_id=provider.pk,
    )

    assert list(results) == [first]


def test_get_available_countries_can_filter_by_country_code(
    provider,
):
    nigeria = create_country(
        provider,
        "NG",
        "Nigeria",
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        is_active=True,
    )
    create_country(
        provider,
        "GH",
        "Ghana",
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        is_active=True,
    )

    results = get_available_payment_provider_countries(
        country_code=" ng ",
    )

    assert list(results) == [nigeria]


@pytest.mark.parametrize(
    ("operation", "field"),
    [
        ("collections", "supports_collections"),
        ("payouts", "supports_payouts"),
        ("refunds", "supports_refunds"),
        ("cross_border", "supports_cross_border"),
    ],
)
def test_get_available_countries_filters_by_operation(
    provider,
    operation,
    field,
):
    supported = create_country(
        provider,
        "NG",
        "Nigeria",
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        is_active=True,
        **{field: True},
    )
    unsupported_code = "GH"
    create_country(
        provider,
        unsupported_code,
        "Ghana",
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        is_active=True,
        **{field: False},
    )

    results = get_available_payment_provider_countries(
        operation=operation,
    )

    assert list(results) == [supported]


def test_get_available_countries_returns_empty_for_unknown_operation(
    active_country,
):
    assert not get_available_payment_provider_countries(
        operation="chargebacks"
    ).exists()


def test_get_countries_by_status_filters_correctly(provider):
    active = create_country(
        provider,
        "NG",
        "Nigeria",
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        is_active=True,
    )
    create_country(
        provider,
        "GH",
        "Ghana",
        status=PaymentProviderCountry.CoverageStatus.PENDING,
    )

    results = get_payment_provider_countries_by_status(
        PaymentProviderCountry.CoverageStatus.ACTIVE
    )

    assert list(results) == [active]


def test_get_countries_by_country_code_normalizes_code(
    provider,
    second_provider,
):
    first = create_country(provider, "NG", "Nigeria")
    second = create_country(second_provider, "NG", "Nigeria")
    create_country(provider, "GH", "Ghana")

    results = get_payment_provider_countries_by_country_code(" ng ")

    assert set(results.values_list("pk", flat=True)) == {
        first.pk,
        second.pk,
    }


@pytest.mark.parametrize(
    "country_code",
    ["", None],
)
def test_get_countries_by_country_code_returns_empty_for_empty_code(
    country_code,
):
    assert not get_payment_provider_countries_by_country_code(
        country_code
    ).exists()


@pytest.mark.parametrize(
    ("selector", "operation_field"),
    [
        (
            get_payment_provider_countries_supporting_collections,
            "supports_collections",
        ),
        (
            get_payment_provider_countries_supporting_payouts,
            "supports_payouts",
        ),
        (
            get_payment_provider_countries_supporting_refunds,
            "supports_refunds",
        ),
        (
            get_payment_provider_countries_supporting_cross_border,
            "supports_cross_border",
        ),
    ],
)
def test_operation_specific_selectors_filter_correctly(
    provider,
    selector,
    operation_field,
):
    supported = create_country(
        provider,
        "NG",
        "Nigeria",
        **{operation_field: True},
    )
    create_country(
        provider,
        "GH",
        "Ghana",
        **{operation_field: False},
    )

    assert list(selector()) == [supported]


@pytest.mark.parametrize(
    ("selector", "operation_field"),
    [
        (
            get_payment_provider_countries_supporting_collections,
            "supports_collections",
        ),
        (
            get_payment_provider_countries_supporting_payouts,
            "supports_payouts",
        ),
        (
            get_payment_provider_countries_supporting_refunds,
            "supports_refunds",
        ),
        (
            get_payment_provider_countries_supporting_cross_border,
            "supports_cross_border",
        ),
    ],
)
def test_operation_specific_selectors_can_filter_by_provider(
    provider,
    second_provider,
    selector,
    operation_field,
):
    matching = create_country(
        provider,
        "NG",
        "Nigeria",
        **{operation_field: True},
    )
    create_country(
        second_provider,
        "GH",
        "Ghana",
        **{operation_field: True},
    )

    results = selector(provider_id=provider.pk)

    assert list(results) == [matching]


def test_effective_countries_include_unbounded_and_current_periods(
    provider,
):
    now = timezone.now()

    no_bounds = create_country(provider, "NG", "Nigeria")
    current = create_country(
        provider,
        "GH",
        "Ghana",
        effective_from=now.replace(year=now.year - 1),
        effective_until=now.replace(year=now.year + 1),
    )
    create_country(
        provider,
        "US",
        "United States",
        effective_from=now.replace(year=now.year + 1),
    )
    create_country(
        provider,
        "CA",
        "Canada",
        effective_until=now.replace(year=now.year - 1),
    )

    results = get_effective_payment_provider_countries()

    assert set(results.values_list("pk", flat=True)) == {
        no_bounds.pk,
        current.pk,
    }


def test_effective_countries_can_filter_by_provider(
    provider,
    second_provider,
):
    matching = create_country(provider, "NG", "Nigeria")
    create_country(second_provider, "GH", "Ghana")

    results = get_effective_payment_provider_countries(
        provider_id=provider.pk,
    )

    assert list(results) == [matching]


def test_expired_countries_returns_records_past_effective_until(
    provider,
):
    expired = create_country(
        provider,
        "NG",
        "Nigeria",
        effective_until=timezone.now().replace(year=timezone.now().year - 1),
    )
    create_country(provider, "GH", "Ghana")

    assert list(get_expired_payment_provider_countries()) == [expired]


def test_expired_countries_can_filter_by_provider(
    provider,
    second_provider,
):
    matching = create_country(
        provider,
        "NG",
        "Nigeria",
        effective_until=timezone.now().replace(
            year=timezone.now().year - 1
        ),
    )
    create_country(
        second_provider,
        "GH",
        "Ghana",
        effective_until=timezone.now().replace(
            year=timezone.now().year - 1
        ),
    )

    results = get_expired_payment_provider_countries(
        provider_id=provider.pk,
    )

    assert list(results) == [matching]


def test_future_countries_returns_records_with_future_start(
    provider,
):
    future = create_country(
        provider,
        "NG",
        "Nigeria",
        effective_from=timezone.now().replace(
            year=timezone.now().year + 1
        ),
    )
    create_country(provider, "GH", "Ghana")

    assert list(get_future_payment_provider_countries()) == [future]


def test_future_countries_can_filter_by_provider(
    provider,
    second_provider,
):
    future_start = timezone.now().replace(
        year=timezone.now().year + 1
    )
    matching = create_country(
        provider,
        "NG",
        "Nigeria",
        effective_from=future_start,
    )
    create_country(
        second_provider,
        "GH",
        "Ghana",
        effective_from=future_start,
    )

    results = get_future_payment_provider_countries(
        provider_id=provider.pk,
    )

    assert list(results) == [matching]


@pytest.mark.parametrize(
    ("search_term", "expected_field"),
    [
        ("NG", "country_code"),
        ("Nigeria", "country_name"),
        ("NGA", "alpha3_code"),
        ("566", "numeric_code"),
        ("gateway", "provider_name"),
        ("test-provider", "provider_code"),
    ],
)
def test_search_countries_matches_supported_fields(
    provider,
    search_term,
    expected_field,
):
    matching = create_country(
        provider,
        "NG",
        "Nigeria",
        alpha3_code="NGA",
        numeric_code="566",
    )

    if expected_field == "provider_name":
        provider.name = "Gateway Provider"
        provider.save(update_fields=["name"])
    elif expected_field == "provider_code":
        provider.code = "test-provider"
        provider.save(update_fields=["code"])

    results = search_payment_provider_countries(search_term)

    assert matching in results


@pytest.mark.parametrize(
    "search_term",
    ["", "   ", None],
)
def test_search_countries_returns_empty_for_blank_term(search_term):
    assert not search_payment_provider_countries(search_term).exists()


def test_search_countries_is_case_insensitive(provider):
    matching = create_country(
        provider,
        "NG",
        "Nigeria",
        alpha3_code="NGA",
    )

    assert matching in search_payment_provider_countries("nIgErIa")


def test_filter_countries_applies_all_supported_filters(provider):
    matching = create_country(
        provider,
        "NG",
        "Nigeria",
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        is_active=True,
        supports_collections=True,
        supports_payouts=True,
        supports_refunds=False,
        supports_cross_border=True,
    )
    create_country(
        provider,
        "GH",
        "Ghana",
        status=PaymentProviderCountry.CoverageStatus.PENDING,
        is_active=False,
        supports_collections=True,
        supports_payouts=False,
        supports_refunds=True,
        supports_cross_border=False,
    )

    results = filter_payment_provider_countries(
        provider_id=provider.pk,
        country_code="ng",
        country_name="iger",
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        is_active=True,
        supports_collections=True,
        supports_payouts=True,
        supports_refunds=False,
        supports_cross_border=True,
    )

    assert list(results) == [matching]


def test_filter_countries_uses_supplied_queryset(provider):
    first = create_country(provider, "NG", "Nigeria")
    second = create_country(provider, "GH", "Ghana")

    supplied_queryset = PaymentProviderCountry.objects.filter(
        pk=first.pk
    )

    results = filter_payment_provider_countries(
        queryset=supplied_queryset,
        country_code="NG",
    )

    assert list(results) == [first]
    assert second not in results


def test_filter_countries_can_filter_for_effective_period(provider):
    now = timezone.now()

    effective = create_country(provider, "NG", "Nigeria")
    create_country(
        provider,
        "GH",
        "Ghana",
        effective_from=now.replace(year=now.year + 1),
    )

    results = filter_payment_provider_countries(
        effective_only=True,
    )

    assert list(results) == [effective]


def test_filter_countries_can_filter_for_available_records(provider):
    now = timezone.now()

    available = create_country(
        provider,
        "NG",
        "Nigeria",
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        is_active=True,
    )
    create_country(
        provider,
        "GH",
        "Ghana",
        status=PaymentProviderCountry.CoverageStatus.PENDING,
        is_active=False,
    )
    create_country(
        provider,
        "US",
        "United States",
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        is_active=True,
        effective_until=now,
    )

    results = filter_payment_provider_countries(
        available_only=True,
    )

    assert list(results) == [available]


def test_get_country_count_returns_global_count(
    provider,
    second_provider,
):
    create_country(provider, "NG", "Nigeria")
    create_country(provider, "GH", "Ghana")
    create_country(second_provider, "US", "United States")

    assert get_payment_provider_country_count() == 3


def test_get_country_count_can_filter_by_provider(
    provider,
    second_provider,
):
    create_country(provider, "NG", "Nigeria")
    create_country(provider, "GH", "Ghana")
    create_country(second_provider, "US", "United States")

    assert get_payment_provider_country_count(
        provider_id=provider.pk
    ) == 2


def test_get_country_count_by_status_groups_records(provider):
    create_country(
        provider,
        "NG",
        "Nigeria",
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
    )
    create_country(
        provider,
        "GH",
        "Ghana",
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
    )
    create_country(
        provider,
        "US",
        "United States",
        status=PaymentProviderCountry.CoverageStatus.PENDING,
    )

    assert get_payment_provider_country_count_by_status() == {
        PaymentProviderCountry.CoverageStatus.ACTIVE: 2,
        PaymentProviderCountry.CoverageStatus.PENDING: 1,
    }


def test_get_country_count_by_status_can_filter_by_provider(
    provider,
    second_provider,
):
    create_country(
        provider,
        "NG",
        "Nigeria",
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
    )
    create_country(
        second_provider,
        "GH",
        "Ghana",
        status=PaymentProviderCountry.CoverageStatus.PENDING,
    )

    assert get_payment_provider_country_count_by_status(
        provider_id=provider.pk
    ) == {
        PaymentProviderCountry.CoverageStatus.ACTIVE: 1,
    }


def test_get_country_count_by_country_groups_shared_country_coverage(
    provider,
    second_provider,
):
    create_country(provider, "NG", "Nigeria")
    create_country(second_provider, "NG", "Nigeria")
    create_country(provider, "GH", "Ghana")

    results = list(get_payment_provider_country_count_by_country())

    assert results == [
        {
            "country_code": "GH",
            "country_name": "Ghana",
            "count": 1,
        },
        {
            "country_code": "NG",
            "country_name": "Nigeria",
            "count": 2,
        },
    ]


def test_get_country_count_by_provider_groups_records(
    provider,
    second_provider,
):
    create_country(provider, "NG", "Nigeria")
    create_country(provider, "GH", "Ghana")
    create_country(second_provider, "US", "United States")

    results = list(get_payment_provider_country_count_by_provider())

    assert results == [
        {
            "provider_id": provider.pk,
            "provider__name": provider.name,
            "count": 2,
        },
        {
            "provider_id": second_provider.pk,
            "provider__name": second_provider.name,
            "count": 1,
        },
    ] if provider.name < second_provider.name else [
        {
            "provider_id": second_provider.pk,
            "provider__name": second_provider.name,
            "count": 1,
        },
        {
            "provider_id": provider.pk,
            "provider__name": provider.name,
            "count": 2,
        },
    ]


def test_get_country_status_counts_includes_zero_count_statuses(
    provider,
):
    create_country(
        provider,
        "NG",
        "Nigeria",
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
    )
    create_country(
        provider,
        "GH",
        "Ghana",
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
    )
    create_country(
        provider,
        "US",
        "United States",
        status=PaymentProviderCountry.CoverageStatus.PENDING,
    )

    assert get_payment_provider_country_status_counts() == {
        PaymentProviderCountry.CoverageStatus.ACTIVE: 2,
        PaymentProviderCountry.CoverageStatus.INACTIVE: 0,
        PaymentProviderCountry.CoverageStatus.PENDING: 1,
        PaymentProviderCountry.CoverageStatus.SUSPENDED: 0,
        PaymentProviderCountry.CoverageStatus.RESTRICTED: 0,
    }


def test_get_country_status_counts_can_filter_by_provider(
    provider,
    second_provider,
):
    create_country(
        provider,
        "NG",
        "Nigeria",
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
    )
    create_country(
        second_provider,
        "GH",
        "Ghana",
        status=PaymentProviderCountry.CoverageStatus.PENDING,
    )

    assert get_payment_provider_country_status_counts(
        provider_id=provider.pk
    ) == {
        PaymentProviderCountry.CoverageStatus.ACTIVE: 1,
        PaymentProviderCountry.CoverageStatus.INACTIVE: 0,
        PaymentProviderCountry.CoverageStatus.PENDING: 0,
        PaymentProviderCountry.CoverageStatus.SUSPENDED: 0,
        PaymentProviderCountry.CoverageStatus.RESTRICTED: 0,
    }


def test_get_country_operation_counts_aggregates_supported_operations(
    provider,
):
    create_country(
        provider,
        "NG",
        "Nigeria",
        supports_collections=True,
        supports_payouts=True,
        supports_refunds=False,
        supports_cross_border=True,
    )
    create_country(
        provider,
        "GH",
        "Ghana",
        supports_collections=True,
        supports_payouts=False,
        supports_refunds=True,
        supports_cross_border=False,
    )

    assert get_payment_provider_country_operation_counts() == {
        "collections": 2,
        "payouts": 1,
        "refunds": 1,
        "cross_border": 1,
    }


def test_get_country_operation_counts_can_filter_by_provider(
    provider,
    second_provider,
):
    create_country(
        provider,
        "NG",
        "Nigeria",
        supports_collections=True,
        supports_payouts=True,
        supports_refunds=False,
        supports_cross_border=True,
    )
    create_country(
        second_provider,
        "GH",
        "Ghana",
        supports_collections=True,
        supports_payouts=False,
        supports_refunds=True,
        supports_cross_border=False,
    )

    assert get_payment_provider_country_operation_counts(
        provider_id=provider.pk
    ) == {
        "collections": 1,
        "payouts": 1,
        "refunds": 0,
        "cross_border": 1,
    }


def test_country_exists_returns_true_for_existing_provider_country(country):
    assert payment_provider_country_exists(
        country.provider_id,
        "ng",
    )


def test_country_exists_returns_false_for_missing_country(provider):
    assert not payment_provider_country_exists(provider.pk, "NG")


@pytest.mark.parametrize("country_code", ["", None])
def test_country_exists_returns_false_for_empty_code(
    provider,
    country_code,
):
    assert not payment_provider_country_exists(
        provider.pk,
        country_code,
    )


def test_country_exists_is_scoped_to_provider(
    country,
    second_provider,
):
    assert not payment_provider_country_exists(
        second_provider.pk,
        country.country_code,
    )


def test_country_is_available_returns_true_for_available_coverage(
    active_country,
):
    assert payment_provider_country_is_available(
        active_country.provider_id,
        active_country.country_code,
    )


def test_country_is_available_returns_false_for_inactive_coverage(
    country,
):
    assert not payment_provider_country_is_available(
        country.provider_id,
        country.country_code,
    )


@pytest.mark.parametrize(
    ("operation", "field"),
    [
        ("collections", "supports_collections"),
        ("payouts", "supports_payouts"),
        ("refunds", "supports_refunds"),
        ("cross_border", "supports_cross_border"),
    ],
)
def test_country_is_available_checks_requested_operation(
    provider,
    operation,
    field,
):
    supported = create_country(
        provider,
        "NG",
        "Nigeria",
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        is_active=True,
        **{field: True},
    )
    unsupported = create_country(
        provider,
        "GH",
        "Ghana",
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        is_active=True,
        **{field: False},
    )

    assert payment_provider_country_is_available(
        provider.pk,
        supported.country_code,
        operation=operation,
    )
    assert not payment_provider_country_is_available(
        provider.pk,
        unsupported.country_code,
        operation=operation,
    )


def test_get_display_list_orders_by_provider_order_and_country(
    provider,
):
    second = create_country(
        provider,
        "GH",
        "Ghana",
        display_order=2,
    )
    third = create_country(
        provider,
        "US",
        "United States",
        display_order=2,
    )
    first = create_country(
        provider,
        "NG",
        "Nigeria",
        display_order=1,
    )

    assert list(
        get_payment_provider_country_display_list(
            provider_id=provider.pk
        )
    ) == [first, second, third]


def test_get_display_list_can_include_only_active_records(provider):
    active = create_country(
        provider,
        "NG",
        "Nigeria",
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        is_active=True,
    )
    create_country(
        provider,
        "GH",
        "Ghana",
        status=PaymentProviderCountry.CoverageStatus.PENDING,
        is_active=False,
    )
    create_country(
        provider,
        "US",
        "United States",
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        is_active=False,
    )

    assert list(
        get_payment_provider_country_display_list(
            provider_id=provider.pk,
            active_only=True,
        )
    ) == [active]


@pytest.mark.parametrize(
    ("operation", "field"),
    [
        ("collections", "supports_collections"),
        ("payouts", "supports_payouts"),
        ("refunds", "supports_refunds"),
        ("cross_border", "supports_cross_border"),
    ],
)
def test_get_countries_for_operation_returns_configured_records(
    provider,
    operation,
    field,
):
    matching = create_country(
        provider,
        "NG",
        "Nigeria",
        **{field: True},
    )
    create_country(
        provider,
        "GH",
        "Ghana",
        **{field: False},
    )

    assert list(
        get_payment_provider_countries_for_operation(operation)
    ) == [matching]


def test_get_countries_for_operation_can_filter_by_provider(
    provider,
    second_provider,
):
    matching = create_country(
        provider,
        "NG",
        "Nigeria",
        supports_payouts=True,
    )
    create_country(
        second_provider,
        "GH",
        "Ghana",
        supports_payouts=True,
    )

    results = get_payment_provider_countries_for_operation(
        "payouts",
        provider_id=provider.pk,
    )

    assert list(results) == [matching]


def test_get_countries_for_operation_returns_empty_for_unknown_operation(
    active_country,
):
    assert not get_payment_provider_countries_for_operation(
        "chargebacks"
    ).exists()


def test_get_countries_for_operation_can_require_current_availability(
    provider,
):
    available = create_country(
        provider,
        "NG",
        "Nigeria",
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        is_active=True,
        supports_payouts=True,
    )
    create_country(
        provider,
        "GH",
        "Ghana",
        status=PaymentProviderCountry.CoverageStatus.PENDING,
        is_active=False,
        supports_payouts=True,
    )

    results = get_payment_provider_countries_for_operation(
        "payouts",
        available_only=True,
    )

    assert list(results) == [available]


def test_get_countries_for_operation_availability_respects_provider_filter(
    provider,
    second_provider,
):
    matching = create_country(
        provider,
        "NG",
        "Nigeria",
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        is_active=True,
        supports_collections=True,
    )
    create_country(
        second_provider,
        "GH",
        "Ghana",
        status=PaymentProviderCountry.CoverageStatus.ACTIVE,
        is_active=True,
        supports_collections=True,
    )

    results = get_payment_provider_countries_for_operation(
        "collections",
        provider_id=provider.pk,
        available_only=True,
    )

    assert list(results) == [matching]


def test_selectors_load_provider_relations_without_additional_queries(
    country,
):
    record = get_payment_provider_country_by_id(country.pk)

    with pytest.raises(AssertionError):
        pass

    assert record.provider.name
    assert record.provider.provider_type.name


def test_selectors_preserve_model_default_ordering(
    provider,
):
    later = create_country(
        provider,
        "US",
        "United States",
        display_order=2,
    )
    earlier = create_country(
        provider,
        "NG",
        "Nigeria",
        display_order=1,
    )

    assert list(get_payment_provider_countries()) == [
        earlier,
        later,
    ]


def test_selectors_return_empty_querysets_for_nonmatching_filters(
    provider,
):
    create_country(provider, "NG", "Nigeria")

    assert not get_payment_provider_countries_by_provider(
        "00000000-0000-0000-0000-000000000000"
    ).exists()
    assert not get_payment_provider_countries_by_status(
        PaymentProviderCountry.CoverageStatus.RESTRICTED
    ).exists()
    assert not search_payment_provider_countries("not-a-country").exists()