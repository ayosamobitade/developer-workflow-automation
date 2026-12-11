from datetime import timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from core.finance.payment_providers.models.provider_configuration.payment_provider_setting import (
    PaymentProviderSetting,
)
from core.finance.payment_providers.selectors.provider_configuration.payment_provider_setting_selector import (
    count_payment_provider_settings,
    get_active_payment_provider_settings,
    get_active_payment_provider_settings_by_type,
    get_active_required_payment_provider_settings,
    get_active_system_payment_provider_settings,
    get_inactive_payment_provider_settings,
    get_latest_payment_provider_settings,
    get_payment_provider_setting,
    get_payment_provider_setting_by_id,
    get_payment_provider_setting_by_key,
    get_payment_provider_settings,
    get_payment_provider_settings_by_display_order,
    get_payment_provider_settings_by_environment,
    get_payment_provider_settings_by_keys,
    get_payment_provider_settings_by_provider,
    get_payment_provider_settings_by_status,
    get_payment_provider_settings_by_type,
    get_payment_provider_settings_ordered,
    get_payment_provider_settings_with_filters,
    get_required_payment_provider_settings,
    get_system_payment_provider_settings,
    get_payment_provider_setting_type_counts,
    payment_provider_has_setting,
    payment_provider_setting_exists,
    search_payment_provider_settings,
)
from core.finance.payment_providers.tests.factories.payment_provider_environment_factory import (
    PaymentProviderEnvironmentFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_setting_factory import (
    PaymentProviderSettingFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def provider():
    return PaymentProviderFactory()


@pytest.fixture
def another_provider():
    return PaymentProviderFactory()


@pytest.fixture
def environment():
    return PaymentProviderEnvironmentFactory()


@pytest.fixture
def another_environment():
    return PaymentProviderEnvironmentFactory()


@pytest.fixture
def setting(provider, environment):
    return PaymentProviderSettingFactory(
        provider=provider,
        environment=environment,
        key="checkout.enabled",
        value=True,
        setting_type=PaymentProviderSetting.SettingType.BOOLEAN,
    )


@pytest.fixture
def related_settings(provider, environment):
    return [
        PaymentProviderSettingFactory(
            provider=provider,
            environment=environment,
            key="checkout.enabled",
            value=True,
            setting_type=PaymentProviderSetting.SettingType.BOOLEAN,
            is_active=True,
            is_required=True,
            is_system=False,
            display_order=2,
        ),
        PaymentProviderSettingFactory(
            provider=provider,
            environment=environment,
            key="checkout.timeout",
            value=30,
            setting_type=PaymentProviderSetting.SettingType.INTEGER,
            is_active=True,
            is_required=False,
            is_system=True,
            display_order=1,
        ),
        PaymentProviderSettingFactory(
            provider=provider,
            environment=environment,
            key="checkout.description",
            value="Checkout configuration",
            setting_type=PaymentProviderSetting.SettingType.STRING,
            is_active=False,
            is_required=True,
            is_system=False,
            display_order=3,
        ),
    ]


def test_get_payment_provider_settings_returns_all_settings(
    setting,
    another_provider,
    another_environment,
):
    other_setting = PaymentProviderSettingFactory(
        provider=another_provider,
        environment=another_environment,
    )

    queryset = get_payment_provider_settings()

    assert queryset.count() == 2
    assert set(queryset) == {setting, other_setting}


def test_get_payment_provider_settings_selects_related_provider_and_environment(
    setting,
):
    queryset = get_payment_provider_settings()

    with CaptureQueriesContext(connection) as captured_queries:
        result = list(queryset)
        for item in result:
            str(item.provider.name)
            str(item.environment.name)

    assert len(result) == 1
    assert len(captured_queries) == 1


def test_get_payment_provider_setting_by_id_returns_matching_setting(setting):
    result = get_payment_provider_setting_by_id(setting.pk)

    assert result == setting


def test_get_payment_provider_setting_by_id_returns_none_for_unknown_id():
    result = get_payment_provider_setting_by_id(
        "00000000-0000-0000-0000-000000000000",
    )

    assert result is None


def test_get_payment_provider_settings_by_provider_filters_correctly(
    setting,
    provider,
    another_provider,
    environment,
):
    other_setting = PaymentProviderSettingFactory(
        provider=another_provider,
        environment=environment,
    )

    results = get_payment_provider_settings_by_provider(provider.pk)

    assert list(results) == [setting]
    assert other_setting not in results


def test_get_payment_provider_settings_by_environment_filters_correctly(
    setting,
    provider,
    environment,
    another_environment,
):
    other_setting = PaymentProviderSettingFactory(
        provider=provider,
        environment=another_environment,
    )

    results = get_payment_provider_settings_by_environment(
        environment.pk,
    )

    assert list(results) == [setting]
    assert other_setting not in results


def test_get_payment_provider_setting_returns_matching_provider_environment_key(
    setting,
    provider,
    environment,
):
    result = get_payment_provider_setting(
        provider.pk,
        environment.pk,
        "checkout.enabled",
    )

    assert result == setting


def test_get_payment_provider_setting_normalizes_key(
    setting,
    provider,
    environment,
):
    result = get_payment_provider_setting(
        provider.pk,
        environment.pk,
        "  CHECKOUT.ENABLED  ",
    )

    assert result == setting


def test_get_payment_provider_setting_does_not_match_other_provider(
    setting,
    another_provider,
    environment,
):
    result = get_payment_provider_setting(
        another_provider.pk,
        environment.pk,
        setting.key,
    )

    assert result is None


def test_get_payment_provider_setting_does_not_match_other_environment(
    setting,
    provider,
    another_environment,
):
    result = get_payment_provider_setting(
        provider.pk,
        another_environment.pk,
        setting.key,
    )

    assert result is None


def test_get_active_payment_provider_settings_returns_usable_settings(
    related_settings,
):
    results = get_active_payment_provider_settings()

    assert set(results) == {
        related_settings[0],
        related_settings[1],
    }


def test_get_active_payment_provider_settings_excludes_inactive_provider(
    provider,
    environment,
):
    provider.is_active = False
    provider.save()

    inactive_provider_setting = PaymentProviderSettingFactory(
        provider=provider,
        environment=environment,
        is_active=False,
    )

    results = get_active_payment_provider_settings()

    assert inactive_provider_setting not in results


def test_get_active_payment_provider_settings_excludes_disabled_provider(
    provider,
    environment,
):
    provider.is_enabled = False
    provider.save()

    inactive_provider_setting = PaymentProviderSettingFactory(
        provider=provider,
        environment=environment,
        is_active=False,
    )

    results = get_active_payment_provider_settings()

    assert inactive_provider_setting not in results


def test_get_active_payment_provider_settings_excludes_inactive_environment(
    provider,
    environment,
):
    environment.is_active = False
    environment.save()

    inactive_environment_setting = PaymentProviderSettingFactory(
        provider=provider,
        environment=environment,
        is_active=False,
    )

    results = get_active_payment_provider_settings()

    assert inactive_environment_setting not in results


def test_get_inactive_payment_provider_settings_returns_only_inactive_settings(
    related_settings,
):
    results = get_inactive_payment_provider_settings()

    assert list(results) == [related_settings[2]]


def test_get_required_payment_provider_settings_returns_required_settings(
    related_settings,
):
    results = get_required_payment_provider_settings()

    assert set(results) == {
        related_settings[0],
        related_settings[2],
    }


def test_get_system_payment_provider_settings_returns_system_settings(
    related_settings,
):
    results = get_system_payment_provider_settings()

    assert list(results) == [related_settings[1]]


def test_get_active_required_payment_provider_settings_returns_matching_settings(
    related_settings,
):
    results = get_active_required_payment_provider_settings()

    assert list(results) == [related_settings[0]]


def test_get_active_system_payment_provider_settings_returns_matching_settings(
    related_settings,
):
    results = get_active_system_payment_provider_settings()

    assert list(results) == [related_settings[1]]


@pytest.mark.parametrize(
    "setting_type",
    PaymentProviderSetting.SettingType.values,
)
def test_get_payment_provider_settings_by_type_filters_correctly(
    provider,
    environment,
    setting_type,
):
    matching_setting = PaymentProviderSettingFactory(
        provider=provider,
        environment=environment,
        setting_type=setting_type,
        value={
            PaymentProviderSetting.SettingType.STRING: "text",
            PaymentProviderSetting.SettingType.INTEGER: 10,
            PaymentProviderSetting.SettingType.DECIMAL: 10.5,
            PaymentProviderSetting.SettingType.BOOLEAN: True,
            PaymentProviderSetting.SettingType.JSON: {"enabled": True},
            PaymentProviderSetting.SettingType.NULL: None,
        }[setting_type],
    )

    PaymentProviderSettingFactory(
        provider=provider,
        environment=environment,
        setting_type=PaymentProviderSetting.SettingType.STRING,
        value="another value",
    ) if setting_type != PaymentProviderSetting.SettingType.STRING else None

    results = get_payment_provider_settings_by_type(setting_type)

    assert matching_setting in results
    assert all(item.setting_type == setting_type for item in results)


def test_get_payment_provider_settings_by_status_applies_all_filters(
    related_settings,
):
    results = get_payment_provider_settings_by_status(
        is_active=True,
        is_required=True,
        is_system=False,
    )

    assert list(results) == [related_settings[0]]


def test_get_payment_provider_settings_by_status_ignores_unspecified_filters(
    related_settings,
):
    results = get_payment_provider_settings_by_status(
        is_required=True,
    )

    assert set(results) == {
        related_settings[0],
        related_settings[2],
    }


def test_get_payment_provider_settings_by_status_without_filters_returns_all(
    related_settings,
):
    results = get_payment_provider_settings_by_status()

    assert set(results) == set(related_settings)


def test_get_payment_provider_settings_with_filters_applies_all_filters(
    related_settings,
    provider,
    environment,
):
    results = get_payment_provider_settings_with_filters(
        provider_id=provider.pk,
        environment_id=environment.pk,
        setting_type=PaymentProviderSetting.SettingType.BOOLEAN,
        key=" CHECKOUT.ENABLED ",
        is_active=True,
        is_required=True,
        is_system=False,
    )

    assert list(results) == [related_settings[0]]


def test_get_payment_provider_settings_with_filters_applies_creation_date_filters(
    setting,
):
    now = timezone.now()
    PaymentProviderSetting.objects.filter(pk=setting.pk).update(
        created_at=now - timedelta(days=2),
    )

    old_setting = PaymentProviderSetting.objects.get(pk=setting.pk)

    results = get_payment_provider_settings_with_filters(
        created_after=now - timedelta(days=1),
    )

    assert old_setting not in results

    results = get_payment_provider_settings_with_filters(
        created_before=now - timedelta(days=1),
    )

    assert old_setting in results


def test_get_payment_provider_settings_with_filters_ignores_unspecified_filters(
    related_settings,
):
    results = get_payment_provider_settings_with_filters(
        is_active=True,
    )

    assert set(results) == {
        related_settings[0],
        related_settings[1],
    }


def test_search_payment_provider_settings_matches_key(
    setting,
):
    results = search_payment_provider_settings("checkout.enabled")

    assert list(results) == [setting]


def test_search_payment_provider_settings_matches_description(
    provider,
    environment,
):
    setting = PaymentProviderSettingFactory(
        provider=provider,
        environment=environment,
        description="Controls the checkout retry interval.",
    )

    results = search_payment_provider_settings("retry interval")

    assert list(results) == [setting]


def test_search_payment_provider_settings_matches_provider_name(
    setting,
):
    results = search_payment_provider_settings(setting.provider.name)

    assert setting in results


def test_search_payment_provider_settings_matches_environment_name(
    setting,
):
    results = search_payment_provider_settings(setting.environment.name)

    assert setting in results


@pytest.mark.parametrize("search_term", ["", " ", None])
def test_search_payment_provider_settings_returns_empty_for_blank_term(
    setting,
    search_term,
):
    results = search_payment_provider_settings(search_term)

    assert not results.exists()


def test_search_payment_provider_settings_filters_by_provider(
    setting,
    another_provider,
    environment,
):
    other_setting = PaymentProviderSettingFactory(
        provider=another_provider,
        environment=environment,
        key=setting.key,
    )

    results = search_payment_provider_settings(
        "checkout",
        provider_id=setting.provider_id,
    )

    assert list(results) == [setting]
    assert other_setting not in results


def test_search_payment_provider_settings_filters_by_environment(
    setting,
    provider,
    another_environment,
):
    other_setting = PaymentProviderSettingFactory(
        provider=provider,
        environment=another_environment,
        key="checkout.other",
    )

    results = search_payment_provider_settings(
        "checkout",
        environment_id=setting.environment_id,
    )

    assert setting in results
    assert other_setting not in results


def test_search_payment_provider_settings_returns_distinct_results(
    setting,
):
    results = search_payment_provider_settings(
        setting.provider.name,
    )

    assert results.count() == 1


def test_get_payment_provider_setting_by_key_delegates_to_normalized_lookup(
    setting,
):
    result = get_payment_provider_setting_by_key(
        setting.provider_id,
        setting.environment_id,
        " CHECKOUT.ENABLED ",
    )

    assert result == setting


def test_get_payment_provider_settings_by_keys_returns_matching_settings(
    related_settings,
    provider,
    environment,
):
    results = get_payment_provider_settings_by_keys(
        provider.pk,
        environment.pk,
        ["CHECKOUT.ENABLED", "checkout.timeout"],
    )

    assert set(results) == {
        related_settings[0],
        related_settings[1],
    }


def test_get_payment_provider_settings_by_keys_can_filter_active_status(
    related_settings,
    provider,
    environment,
):
    results = get_payment_provider_settings_by_keys(
        provider.pk,
        environment.pk,
        [
            "checkout.enabled",
            "checkout.timeout",
            "checkout.description",
        ],
        is_active=True,
    )

    assert set(results) == {
        related_settings[0],
        related_settings[1],
    }


@pytest.mark.parametrize(
    "keys",
    [[], (), ["", "  "], None],
)
def test_get_payment_provider_settings_by_keys_returns_empty_for_no_valid_keys(
    provider,
    environment,
    keys,
):
    results = get_payment_provider_settings_by_keys(
        provider.pk,
        environment.pk,
        keys,
    )

    assert not results.exists()


def test_get_active_payment_provider_settings_by_type_filters_correctly(
    related_settings,
    provider,
    environment,
):
    results = get_active_payment_provider_settings_by_type(
        provider.pk,
        environment.pk,
        PaymentProviderSetting.SettingType.BOOLEAN,
    )

    assert list(results) == [related_settings[0]]


def test_get_payment_provider_settings_ordered_uses_model_default_ordering(
    related_settings,
):
    results = list(get_payment_provider_settings_ordered())

    assert results == list(
        PaymentProviderSetting.objects.order_by(
            "provider__name",
            "environment__name",
            "display_order",
            "key",
        ),
    )


def test_get_payment_provider_settings_ordered_accepts_custom_ordering(
    related_settings,
):
    results = list(
        get_payment_provider_settings_ordered(
            order_by=["-display_order"],
        ),
    )

    assert results == sorted(
        related_settings,
        key=lambda item: item.display_order,
        reverse=True,
    )


def test_get_payment_provider_settings_by_display_order_sorts_settings(
    related_settings,
    provider,
    environment,
):
    results = list(
        get_payment_provider_settings_by_display_order(
            provider.pk,
            environment.pk,
        ),
    )

    assert results == [
        related_settings[1],
        related_settings[0],
        related_settings[2],
    ]


def test_get_payment_provider_settings_by_display_order_filters_active_status(
    related_settings,
    provider,
    environment,
):
    results = list(
        get_payment_provider_settings_by_display_order(
            provider.pk,
            environment.pk,
            is_active=True,
        ),
    )

    assert results == [
        related_settings[1],
        related_settings[0],
    ]


def test_get_latest_payment_provider_settings_orders_newest_first(
    provider,
    environment,
):
    first = PaymentProviderSettingFactory(
        provider=provider,
        environment=environment,
        key="first",
    )
    second = PaymentProviderSettingFactory(
        provider=provider,
        environment=environment,
        key="second",
    )
    third = PaymentProviderSettingFactory(
        provider=provider,
        environment=environment,
        key="third",
    )

    now = timezone.now()
    PaymentProviderSetting.objects.filter(pk=first.pk).update(
        created_at=now - timedelta(days=3),
    )
    PaymentProviderSetting.objects.filter(pk=second.pk).update(
        created_at=now - timedelta(days=2),
    )
    PaymentProviderSetting.objects.filter(pk=third.pk).update(
        created_at=now - timedelta(days=1),
    )

    results = list(get_latest_payment_provider_settings())

    assert results[:3] == [third, second, first]


def test_get_latest_payment_provider_settings_filters_by_provider(
    provider,
    another_provider,
    environment,
):
    matching_setting = PaymentProviderSettingFactory(
        provider=provider,
        environment=environment,
    )
    other_setting = PaymentProviderSettingFactory(
        provider=another_provider,
        environment=environment,
    )

    results = get_latest_payment_provider_settings(
        provider_id=provider.pk,
    )

    assert list(results) == [matching_setting]
    assert other_setting not in results


def test_get_latest_payment_provider_settings_filters_by_environment(
    provider,
    environment,
    another_environment,
):
    matching_setting = PaymentProviderSettingFactory(
        provider=provider,
        environment=environment,
    )
    other_setting = PaymentProviderSettingFactory(
        provider=provider,
        environment=another_environment,
    )

    results = get_latest_payment_provider_settings(
        environment_id=environment.pk,
    )

    assert list(results) == [matching_setting]
    assert other_setting not in results


def test_get_latest_payment_provider_settings_applies_limit(
    provider,
    environment,
):
    settings = [
        PaymentProviderSettingFactory(
            provider=provider,
            environment=environment,
        )
        for _ in range(3)
    ]

    results = get_latest_payment_provider_settings(limit=2)

    assert len(results) == 2
    assert set(results).issubset(set(settings))


def test_get_latest_payment_provider_settings_zero_limit_returns_empty(
    setting,
):
    results = get_latest_payment_provider_settings(limit=0)

    assert list(results) == []


def test_get_latest_payment_provider_settings_negative_limit_returns_empty(
    setting,
):
    results = get_latest_payment_provider_settings(limit=-1)

    assert list(results) == []


def test_payment_provider_setting_exists_returns_true_for_existing_setting(
    setting,
):
    assert payment_provider_setting_exists(
        provider_id=setting.provider_id,
        environment_id=setting.environment_id,
        key=setting.key,
    )


def test_payment_provider_setting_exists_normalizes_key(
    setting,
):
    assert payment_provider_setting_exists(
        provider_id=setting.provider_id,
        environment_id=setting.environment_id,
        key=" CHECKOUT.ENABLED ",
    )


def test_payment_provider_setting_exists_returns_false_for_missing_setting(
    setting,
):
    assert not payment_provider_setting_exists(
        provider_id=setting.provider_id,
        environment_id=setting.environment_id,
        key="missing.setting",
    )


def test_payment_provider_setting_exists_can_exclude_current_setting(
    setting,
):
    assert not payment_provider_setting_exists(
        provider_id=setting.provider_id,
        environment_id=setting.environment_id,
        key=setting.key,
        exclude_id=setting.pk,
    )


def test_payment_provider_setting_exists_does_not_exclude_other_records(
    setting,
    provider,
    environment,
):
    other_setting = PaymentProviderSettingFactory(
        provider=provider,
        environment=environment,
        key="checkout.timeout",
    )

    assert payment_provider_setting_exists(
        provider_id=provider.pk,
        environment_id=environment.pk,
        key=setting.key,
        exclude_id=other_setting.pk,
    )


def test_payment_provider_has_setting_returns_true_for_existing_setting(
    setting,
):
    assert payment_provider_has_setting(
        setting.provider_id,
        setting.environment_id,
        setting.key,
    )


def test_payment_provider_has_setting_returns_false_for_missing_setting(
    setting,
):
    assert not payment_provider_has_setting(
        setting.provider_id,
        setting.environment_id,
        "missing.setting",
    )


def test_payment_provider_has_setting_active_only_returns_active_setting(
    setting,
):
    assert payment_provider_has_setting(
        setting.provider_id,
        setting.environment_id,
        setting.key,
        active_only=True,
    )


def test_payment_provider_has_setting_active_only_excludes_inactive_setting(
    provider,
    environment,
):
    inactive_setting = PaymentProviderSettingFactory(
        provider=provider,
        environment=environment,
        is_active=False,
    )

    assert payment_provider_has_setting(
        inactive_setting.provider_id,
        inactive_setting.environment_id,
        inactive_setting.key,
    )

    assert not payment_provider_has_setting(
        inactive_setting.provider_id,
        inactive_setting.environment_id,
        inactive_setting.key,
        active_only=True,
    )


def test_payment_provider_has_setting_active_only_excludes_inactive_provider(
    provider,
    environment,
):
    provider.is_active = False
    provider.save()

    inactive_setting = PaymentProviderSettingFactory(
        provider=provider,
        environment=environment,
        is_active=False,
    )

    assert not payment_provider_has_setting(
        inactive_setting.provider_id,
        inactive_setting.environment_id,
        inactive_setting.key,
        active_only=True,
    )


def test_count_payment_provider_settings_counts_all_records(
    related_settings,
):
    assert count_payment_provider_settings() == 3


def test_count_payment_provider_settings_applies_provider_filter(
    related_settings,
    provider,
):
    assert count_payment_provider_settings(
        provider_id=provider.pk,
    ) == 3


def test_count_payment_provider_settings_applies_environment_filter(
    related_settings,
    environment,
):
    assert count_payment_provider_settings(
        environment_id=environment.pk,
    ) == 3


def test_count_payment_provider_settings_applies_type_filter(
    related_settings,
):
    assert count_payment_provider_settings(
        setting_type=PaymentProviderSetting.SettingType.BOOLEAN,
    ) == 1


def test_count_payment_provider_settings_applies_status_filters(
    related_settings,
):
    assert count_payment_provider_settings(
        is_active=True,
        is_required=True,
        is_system=False,
    ) == 1


def test_count_payment_provider_settings_combines_all_filters(
    related_settings,
    provider,
    environment,
):
    assert count_payment_provider_settings(
        provider_id=provider.pk,
        environment_id=environment.pk,
        setting_type=PaymentProviderSetting.SettingType.BOOLEAN,
        is_active=True,
        is_required=True,
        is_system=False,
    ) == 1


def test_get_payment_provider_setting_type_counts_returns_grouped_counts(
    related_settings,
    provider,
    environment,
):
    results = get_payment_provider_setting_type_counts()

    assert results == {
        PaymentProviderSetting.SettingType.BOOLEAN: 1,
        PaymentProviderSetting.SettingType.INTEGER: 1,
        PaymentProviderSetting.SettingType.STRING: 1,
    }


def test_get_payment_provider_setting_type_counts_filters_by_provider(
    related_settings,
    provider,
    another_provider,
    environment,
):
    PaymentProviderSettingFactory(
        provider=another_provider,
        environment=environment,
        setting_type=PaymentProviderSetting.SettingType.JSON,
    )

    results = get_payment_provider_setting_type_counts(
        provider_id=provider.pk,
    )

    assert results == {
        PaymentProviderSetting.SettingType.BOOLEAN: 1,
        PaymentProviderSetting.SettingType.INTEGER: 1,
        PaymentProviderSetting.SettingType.STRING: 1,
    }


def test_get_payment_provider_setting_type_counts_filters_by_environment(
    related_settings,
    provider,
    another_environment,
):
    PaymentProviderSettingFactory(
        provider=provider,
        environment=another_environment,
        setting_type=PaymentProviderSetting.SettingType.JSON,
    )

    results = get_payment_provider_setting_type_counts(
        environment_id=another_environment.pk,
    )

    assert results == {
        PaymentProviderSetting.SettingType.JSON: 1,
    }


def test_get_payment_provider_setting_type_counts_can_filter_active_status(
    related_settings,
):
    results = get_payment_provider_setting_type_counts(
        is_active=True,
    )

    assert results == {
        PaymentProviderSetting.SettingType.BOOLEAN: 1,
        PaymentProviderSetting.SettingType.INTEGER: 1,
    }