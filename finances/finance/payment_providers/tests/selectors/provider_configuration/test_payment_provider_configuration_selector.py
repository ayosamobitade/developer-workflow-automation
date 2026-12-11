from datetime import timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from core.finance.payment_providers.models.provider_configuration.payment_provider_configuration import (
    PaymentProviderConfiguration,
)
from core.finance.payment_providers.selectors.provider_configuration.payment_provider_configuration_selector import (
    count_payment_provider_configurations,
    get_active_default_payment_provider_configuration,
    get_active_payment_provider_configurations,
    get_currently_effective_payment_provider_configurations,
    get_default_payment_provider_configuration,
    get_default_payment_provider_configurations,
    get_expired_payment_provider_configurations,
    get_inactive_payment_provider_configurations,
    get_latest_payment_provider_configuration_version,
    get_payment_provider_configuration,
    get_payment_provider_configuration_by_id,
    get_payment_provider_configuration_versions,
    get_payment_provider_configurations,
    get_payment_provider_configurations_by_environment,
    get_payment_provider_configurations_by_provider,
    get_payment_provider_configurations_by_status,
    get_payment_provider_configurations_ordered,
    get_payment_provider_configurations_with_filters,
    get_scheduled_payment_provider_configurations,
    payment_provider_configuration_exists,
    payment_provider_has_default_configuration,
    search_payment_provider_configurations,
)
from core.finance.payment_providers.tests.factories.payment_provider_configuration_factory import (
    PaymentProviderConfigurationFactory,
    PaymentProviderEnvironmentFactory,
    PaymentProviderFactory,
)


pytestmark = pytest.mark.django_db


class TestGetPaymentProviderConfigurations:
    def test_returns_all_payment_provider_configurations(self):
        first = PaymentProviderConfigurationFactory()
        second = PaymentProviderConfigurationFactory()

        results = get_payment_provider_configurations()

        assert set(results) == {first, second}

    def test_returns_queryset(self):
        results = get_payment_provider_configurations()

        assert hasattr(results, "filter")
        assert hasattr(results, "select_related")

    def test_selects_related_provider_and_environment(self):
        configuration = PaymentProviderConfigurationFactory()

        with CaptureQueriesContext(connection) as queries:
            result = get_payment_provider_configurations().get(
                pk=configuration.pk,
            )
            provider_name = result.provider.name
            environment_name = result.environment.name

        assert provider_name == configuration.provider.name
        assert environment_name == configuration.environment.name
        assert len(queries) == 1

    def test_uses_model_default_ordering(self):
        provider = PaymentProviderFactory()
        environment = PaymentProviderEnvironmentFactory()

        third = PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            name="Zulu",
        )
        first = PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            name="Alpha",
        )
        second = PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            name="Middle",
        )

        results = list(
            get_payment_provider_configurations().filter(
                provider=provider,
                environment=environment,
            )
        )

        assert results == [first, second, third]


class TestGetPaymentProviderConfigurationById:
    def test_returns_configuration_for_existing_id(self):
        configuration = PaymentProviderConfigurationFactory()

        result = get_payment_provider_configuration_by_id(
            configuration.pk,
        )

        assert result == configuration

    def test_returns_none_for_unknown_id(self):
        result = get_payment_provider_configuration_by_id(
            "00000000-0000-0000-0000-000000000000",
        )

        assert result is None

    def test_accepts_uuid_primary_key(self):
        configuration = PaymentProviderConfigurationFactory()

        result = get_payment_provider_configuration_by_id(
            configuration.id,
        )

        assert result.pk == configuration.pk


class TestGetPaymentProviderConfigurationsByProvider:
    def test_returns_only_configurations_for_requested_provider(self):
        provider = PaymentProviderFactory()
        first = PaymentProviderConfigurationFactory(provider=provider)
        second = PaymentProviderConfigurationFactory(provider=provider)
        other = PaymentProviderConfigurationFactory()

        results = get_payment_provider_configurations_by_provider(
            provider.pk,
        )

        assert set(results) == {first, second}
        assert other not in results

    def test_returns_empty_queryset_when_provider_has_no_configurations(
        self,
    ):
        provider = PaymentProviderFactory()

        results = get_payment_provider_configurations_by_provider(
            provider.pk,
        )

        assert list(results) == []

    def test_returns_empty_queryset_for_unknown_provider(self):
        results = get_payment_provider_configurations_by_provider(
            "00000000-0000-0000-0000-000000000000",
        )

        assert list(results) == []


class TestGetPaymentProviderConfigurationsByEnvironment:
    def test_returns_only_configurations_for_requested_environment(self):
        environment = PaymentProviderEnvironmentFactory()
        first = PaymentProviderConfigurationFactory(
            environment=environment,
        )
        second = PaymentProviderConfigurationFactory(
            environment=environment,
        )
        other = PaymentProviderConfigurationFactory()

        results = get_payment_provider_configurations_by_environment(
            environment.pk,
        )

        assert set(results) == {first, second}
        assert other not in results

    def test_returns_empty_queryset_when_environment_has_no_configurations(
        self,
    ):
        environment = PaymentProviderEnvironmentFactory(
            code="unused-environment",
            name="Unused Environment",
        )

        results = get_payment_provider_configurations_by_environment(
            environment.pk,
        )

        assert list(results) == []

    def test_returns_empty_queryset_for_unknown_environment(self):
        results = get_payment_provider_configurations_by_environment(
            "00000000-0000-0000-0000-000000000000",
        )

        assert list(results) == []


class TestGetPaymentProviderConfiguration:
    def test_returns_configuration_matching_provider_environment_and_name(
        self,
    ):
        configuration = PaymentProviderConfigurationFactory(
            name="Primary Checkout",
        )

        result = get_payment_provider_configuration(
            configuration.provider_id,
            configuration.environment_id,
            "Primary Checkout",
        )

        assert result == configuration

    def test_returns_none_when_name_does_not_match(self):
        configuration = PaymentProviderConfigurationFactory()

        result = get_payment_provider_configuration(
            configuration.provider_id,
            configuration.environment_id,
            "Missing Configuration",
        )

        assert result is None

    def test_returns_none_when_provider_does_not_match(self):
        configuration = PaymentProviderConfigurationFactory()
        other_provider = PaymentProviderFactory()

        result = get_payment_provider_configuration(
            other_provider.pk,
            configuration.environment_id,
            configuration.name,
        )

        assert result is None

    def test_returns_none_when_environment_does_not_match(self):
        configuration = PaymentProviderConfigurationFactory()
        other_environment = PaymentProviderEnvironmentFactory(
            code="alternate-environment",
            name="Alternate Environment",
        )

        result = get_payment_provider_configuration(
            configuration.provider_id,
            other_environment.pk,
            configuration.name,
        )

        assert result is None


class TestGetActivePaymentProviderConfigurations:
    def test_returns_active_configurations_for_active_enabled_providers(
        self,
    ):
        active = PaymentProviderConfigurationFactory(
            is_active=True,
        )
        inactive_configuration = PaymentProviderConfigurationFactory(
            is_active=False,
        )
        inactive_provider = PaymentProviderFactory(is_active=False)
        inactive_provider_configuration = (
            PaymentProviderConfigurationFactory(
                provider=inactive_provider,
                is_active=False,
            )
        )

        results = get_active_payment_provider_configurations()

        assert active in results
        assert inactive_configuration not in results
        assert inactive_provider_configuration not in results

    def test_excludes_configurations_for_disabled_providers(self):
        disabled_provider = PaymentProviderFactory(is_enabled=False)
        configuration = PaymentProviderConfigurationFactory(
            provider=disabled_provider,
            is_active=False,
        )

        results = get_active_payment_provider_configurations()

        assert configuration not in results

    def test_returns_empty_queryset_when_no_active_configurations_exist(
        self,
    ):
        provider = PaymentProviderFactory()
        configuration = PaymentProviderConfigurationFactory(
            provider=provider,
            is_active=False,
        )

        results = get_active_payment_provider_configurations()

        assert configuration not in results


class TestGetInactivePaymentProviderConfigurations:
    def test_returns_only_inactive_configurations(self):
        inactive = PaymentProviderConfigurationFactory(
            is_active=False,
        )
        active = PaymentProviderConfigurationFactory(
            is_active=True,
        )

        results = get_inactive_payment_provider_configurations()

        assert inactive in results
        assert active not in results

    def test_includes_inactive_configurations_for_inactive_providers(
        self,
    ):
        provider = PaymentProviderFactory(is_active=False)
        configuration = PaymentProviderConfigurationFactory(
            provider=provider,
            is_active=False,
        )

        results = get_inactive_payment_provider_configurations()

        assert configuration in results


class TestGetDefaultPaymentProviderConfigurations:
    def test_returns_only_default_configurations(self):
        default = PaymentProviderConfigurationFactory(
            is_default=True,
        )
        non_default = PaymentProviderConfigurationFactory(
            is_default=False,
        )

        results = get_default_payment_provider_configurations()

        assert default in results
        assert non_default not in results

    def test_can_return_inactive_default_configuration(self):
        default = PaymentProviderConfigurationFactory(
            is_default=True,
            is_active=False,
        )

        results = get_default_payment_provider_configurations()

        assert default in results


class TestGetDefaultPaymentProviderConfiguration:
    def test_returns_default_for_provider_and_environment(self):
        configuration = PaymentProviderConfigurationFactory(
            is_default=True,
        )

        result = get_default_payment_provider_configuration(
            configuration.provider_id,
            configuration.environment_id,
        )

        assert result == configuration

    def test_returns_none_when_no_default_exists(self):
        configuration = PaymentProviderConfigurationFactory(
            is_default=False,
        )

        result = get_default_payment_provider_configuration(
            configuration.provider_id,
            configuration.environment_id,
        )

        assert result is None

    def test_returns_none_for_non_matching_provider(self):
        configuration = PaymentProviderConfigurationFactory(
            is_default=True,
        )
        other_provider = PaymentProviderFactory()

        result = get_default_payment_provider_configuration(
            other_provider.pk,
            configuration.environment_id,
        )

        assert result is None

    def test_returns_none_for_non_matching_environment(self):
        configuration = PaymentProviderConfigurationFactory(
            is_default=True,
        )
        other_environment = PaymentProviderEnvironmentFactory(
            code="different-environment",
            name="Different Environment",
        )

        result = get_default_payment_provider_configuration(
            configuration.provider_id,
            other_environment.pk,
        )

        assert result is None


class TestGetActiveDefaultPaymentProviderConfiguration:
    def test_returns_active_default_for_active_enabled_provider(self):
        configuration = PaymentProviderConfigurationFactory(
            is_default=True,
            is_active=True,
        )

        result = get_active_default_payment_provider_configuration(
            configuration.provider_id,
            configuration.environment_id,
        )

        assert result == configuration

    def test_returns_none_when_default_is_inactive(self):
        configuration = PaymentProviderConfigurationFactory(
            is_default=True,
            is_active=False,
        )

        result = get_active_default_payment_provider_configuration(
            configuration.provider_id,
            configuration.environment_id,
        )

        assert result is None

    def test_returns_none_when_provider_is_inactive(self):
        provider = PaymentProviderFactory(is_active=False)
        configuration = PaymentProviderConfigurationFactory(
            provider=provider,
            is_active=False,
            is_default=True,
        )

        result = get_active_default_payment_provider_configuration(
            provider.pk,
            configuration.environment_id,
        )

        assert result is None

    def test_returns_none_when_provider_is_disabled(self):
        provider = PaymentProviderFactory(is_enabled=False)
        configuration = PaymentProviderConfigurationFactory(
            provider=provider,
            is_active=False,
            is_default=True,
        )

        result = get_active_default_payment_provider_configuration(
            provider.pk,
            configuration.environment_id,
        )

        assert result is None

    def test_returns_none_when_configuration_is_not_default(self):
        configuration = PaymentProviderConfigurationFactory(
            is_default=False,
            is_active=True,
        )

        result = get_active_default_payment_provider_configuration(
            configuration.provider_id,
            configuration.environment_id,
        )

        assert result is None


class TestGetPaymentProviderConfigurationsByStatus:
    def test_filters_by_active_status(self):
        active = PaymentProviderConfigurationFactory(is_active=True)
        PaymentProviderConfigurationFactory(is_active=False)

        results = get_payment_provider_configurations_by_status(
            is_active=True,
        )

        assert set(results) == {active}

    def test_filters_by_default_status(self):
        default = PaymentProviderConfigurationFactory(is_default=True)
        PaymentProviderConfigurationFactory(is_default=False)

        results = get_payment_provider_configurations_by_status(
            is_default=True,
        )

        assert set(results) == {default}

    def test_filters_by_both_status_fields(self):
        matching = PaymentProviderConfigurationFactory(
            is_active=True,
            is_default=True,
        )
        PaymentProviderConfigurationFactory(
            is_active=True,
            is_default=False,
        )
        PaymentProviderConfigurationFactory(
            is_active=False,
            is_default=True,
        )

        results = get_payment_provider_configurations_by_status(
            is_active=True,
            is_default=True,
        )

        assert set(results) == {matching}

    def test_omitted_filters_return_all_configurations(self):
        first = PaymentProviderConfigurationFactory(
            is_active=True,
            is_default=False,
        )
        second = PaymentProviderConfigurationFactory(
            is_active=False,
            is_default=False,
        )

        results = get_payment_provider_configurations_by_status()

        assert set(results) == {first, second}

    def test_false_values_are_applied_as_filters(self):
        inactive = PaymentProviderConfigurationFactory(
            is_active=False,
            is_default=False,
        )
        PaymentProviderConfigurationFactory(
            is_active=True,
            is_default=False,
        )

        results = get_payment_provider_configurations_by_status(
            is_active=False,
            is_default=False,
        )

        assert set(results) == {inactive}


class TestGetCurrentlyEffectivePaymentProviderConfigurations:
    def test_returns_configuration_with_no_effective_date_boundaries(self):
        configuration = PaymentProviderConfigurationFactory(
            effective_from=None,
            effective_until=None,
        )

        results = get_currently_effective_payment_provider_configurations()

        assert configuration in results

    def test_returns_configuration_with_started_effective_period(self):
        now = timezone.now()
        configuration = PaymentProviderConfigurationFactory(
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )

        results = get_currently_effective_payment_provider_configurations(
            at=now,
        )

        assert configuration in results

    def test_excludes_configuration_that_has_not_started(self):
        now = timezone.now()
        configuration = PaymentProviderConfigurationFactory(
            effective_from=now + timedelta(minutes=1),
            effective_until=None,
        )

        results = get_currently_effective_payment_provider_configurations(
            at=now,
        )

        assert configuration not in results

    def test_excludes_configuration_that_has_expired(self):
        now = timezone.now()
        configuration = PaymentProviderConfigurationFactory(
            effective_from=now - timedelta(days=2),
            effective_until=now - timedelta(minutes=1),
        )

        results = get_currently_effective_payment_provider_configurations(
            at=now,
        )

        assert configuration not in results

    def test_effective_from_boundary_is_inclusive(self):
        now = timezone.now()
        configuration = PaymentProviderConfigurationFactory(
            effective_from=now,
            effective_until=now + timedelta(days=1),
        )

        results = get_currently_effective_payment_provider_configurations(
            at=now,
        )

        assert configuration in results

    def test_effective_until_boundary_is_exclusive(self):
        now = timezone.now()
        configuration = PaymentProviderConfigurationFactory(
            effective_from=now - timedelta(days=1),
            effective_until=now,
        )

        results = get_currently_effective_payment_provider_configurations(
            at=now,
        )

        assert configuration not in results

    def test_excludes_inactive_configuration(self):
        now = timezone.now()
        configuration = PaymentProviderConfigurationFactory(
            is_active=False,
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )

        results = get_currently_effective_payment_provider_configurations(
            at=now,
        )

        assert configuration not in results

    def test_excludes_configuration_for_disabled_provider(self):
        now = timezone.now()
        provider = PaymentProviderFactory(is_enabled=False)
        configuration = PaymentProviderConfigurationFactory(
            provider=provider,
            is_active=False,
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )

        results = get_currently_effective_payment_provider_configurations(
            at=now,
        )

        assert configuration not in results

    def test_filters_by_provider_id(self):
        now = timezone.now()
        provider = PaymentProviderFactory()
        matching = PaymentProviderConfigurationFactory(
            provider=provider,
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )
        other = PaymentProviderConfigurationFactory(
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )

        results = get_currently_effective_payment_provider_configurations(
            provider_id=provider.pk,
            at=now,
        )

        assert matching in results
        assert other not in results

    def test_filters_by_environment_id(self):
        now = timezone.now()
        environment = PaymentProviderEnvironmentFactory()
        matching = PaymentProviderConfigurationFactory(
            environment=environment,
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )
        other = PaymentProviderConfigurationFactory(
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )

        results = get_currently_effective_payment_provider_configurations(
            environment_id=environment.pk,
            at=now,
        )

        assert matching in results
        assert other not in results

    def test_applies_provider_and_environment_filters_together(self):
        now = timezone.now()
        provider = PaymentProviderFactory()
        environment = PaymentProviderEnvironmentFactory()

        matching = PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )
        wrong_provider = PaymentProviderConfigurationFactory(
            environment=environment,
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )
        wrong_environment = PaymentProviderConfigurationFactory(
            provider=provider,
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )

        results = get_currently_effective_payment_provider_configurations(
            provider_id=provider.pk,
            environment_id=environment.pk,
            at=now,
        )

        assert set(results) == {matching}
        assert wrong_provider not in results
        assert wrong_environment not in results

    def test_uses_current_time_when_at_is_omitted(self):
        configuration = PaymentProviderConfigurationFactory(
            effective_from=timezone.now() - timedelta(minutes=1),
            effective_until=timezone.now() + timedelta(minutes=5),
        )

        results = get_currently_effective_payment_provider_configurations()

        assert configuration in results


class TestGetExpiredPaymentProviderConfigurations:
    def test_returns_active_configurations_that_have_expired(self):
        now = timezone.now()
        expired = PaymentProviderConfigurationFactory(
            effective_from=now - timedelta(days=2),
            effective_until=now - timedelta(minutes=1),
        )
        current = PaymentProviderConfigurationFactory(
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )

        results = get_expired_payment_provider_configurations(at=now)

        assert expired in results
        assert current not in results

    def test_excludes_configurations_without_expiration_date(self):
        configuration = PaymentProviderConfigurationFactory(
            effective_until=None,
        )

        results = get_expired_payment_provider_configurations()

        assert configuration not in results

    def test_excludes_inactive_expired_configurations(self):
        now = timezone.now()
        configuration = PaymentProviderConfigurationFactory(
            is_active=False,
            effective_from=now - timedelta(days=2),
            effective_until=now - timedelta(days=1),
        )

        results = get_expired_payment_provider_configurations(at=now)

        assert configuration not in results

    def test_expiration_boundary_is_inclusive(self):
        now = timezone.now()
        configuration = PaymentProviderConfigurationFactory(
            effective_from=now - timedelta(days=1),
            effective_until=now,
        )

        results = get_expired_payment_provider_configurations(at=now)

        assert configuration in results

    def test_uses_current_time_when_at_is_omitted(self):
        configuration = PaymentProviderConfigurationFactory(
            effective_from=timezone.now() - timedelta(days=2),
            effective_until=timezone.now() - timedelta(minutes=1),
        )

        results = get_expired_payment_provider_configurations()

        assert configuration in results


class TestGetScheduledPaymentProviderConfigurations:
    def test_returns_active_configurations_that_have_not_started(self):
        now = timezone.now()
        scheduled = PaymentProviderConfigurationFactory(
            effective_from=now + timedelta(minutes=10),
        )
        started = PaymentProviderConfigurationFactory(
            effective_from=now - timedelta(minutes=10),
        )

        results = get_scheduled_payment_provider_configurations(at=now)

        assert scheduled in results
        assert started not in results

    def test_excludes_configurations_without_effective_from(self):
        configuration = PaymentProviderConfigurationFactory(
            effective_from=None,
        )

        results = get_scheduled_payment_provider_configurations()

        assert configuration not in results

    def test_excludes_inactive_scheduled_configurations(self):
        now = timezone.now()
        configuration = PaymentProviderConfigurationFactory(
            is_active=False,
            effective_from=now + timedelta(minutes=10),
        )

        results = get_scheduled_payment_provider_configurations(at=now)

        assert configuration not in results

    def test_start_boundary_is_not_scheduled(self):
        now = timezone.now()
        configuration = PaymentProviderConfigurationFactory(
            effective_from=now,
        )

        results = get_scheduled_payment_provider_configurations(at=now)

        assert configuration not in results

    def test_uses_current_time_when_at_is_omitted(self):
        configuration = PaymentProviderConfigurationFactory(
            effective_from=timezone.now() + timedelta(days=1),
        )

        results = get_scheduled_payment_provider_configurations()

        assert configuration in results


class TestSearchPaymentProviderConfigurations:
    def test_searches_by_configuration_name(self):
        matching = PaymentProviderConfigurationFactory(
            name="Primary Checkout Configuration",
        )
        other = PaymentProviderConfigurationFactory(
            name="Refund Configuration",
        )

        results = search_payment_provider_configurations("Checkout")

        assert matching in results
        assert other not in results

    def test_searches_by_description(self):
        matching = PaymentProviderConfigurationFactory(
            description="Configuration for recurring billing operations.",
        )
        other = PaymentProviderConfigurationFactory(
            description="Configuration for refunds.",
        )

        results = search_payment_provider_configurations("recurring billing")

        assert matching in results
        assert other not in results

    def test_searches_by_provider_name(self):
        provider = PaymentProviderFactory(
            name="Distinctive Gateway Provider",
        )
        matching = PaymentProviderConfigurationFactory(
            provider=provider,
        )
        other = PaymentProviderConfigurationFactory()

        results = search_payment_provider_configurations(
            "Distinctive Gateway",
        )

        assert matching in results
        assert other not in results

    def test_searches_by_environment_name(self):
        environment = PaymentProviderEnvironmentFactory(
            code="searchable-environment",
            name="Searchable Environment",
        )
        matching = PaymentProviderConfigurationFactory(
            environment=environment,
        )
        other = PaymentProviderConfigurationFactory()

        results = search_payment_provider_configurations(
            "Searchable Environment",
        )

        assert matching in results
        assert other not in results

    def test_search_is_case_insensitive(self):
        configuration = PaymentProviderConfigurationFactory(
            name="Distinctive Checkout",
        )

        results = search_payment_provider_configurations("distinctive checkout")

        assert configuration in results

    def test_search_strips_surrounding_whitespace(self):
        configuration = PaymentProviderConfigurationFactory(
            name="Unique Checkout",
        )

        results = search_payment_provider_configurations("  Unique Checkout  ")

        assert configuration in results

    @pytest.mark.parametrize(
        "search_term",
        [
            "",
            " ",
            "   ",
            None,
        ],
    )
    def test_empty_search_term_returns_empty_queryset(self, search_term):
        PaymentProviderConfigurationFactory()

        results = search_payment_provider_configurations(search_term)

        assert list(results) == []

    def test_search_returns_queryset(self):
        results = search_payment_provider_configurations("checkout")

        assert hasattr(results, "filter")
        assert hasattr(results, "distinct")


class TestGetPaymentProviderConfigurationsWithFilters:
    def test_filters_by_provider(self):
        provider = PaymentProviderFactory()
        matching = PaymentProviderConfigurationFactory(provider=provider)
        other = PaymentProviderConfigurationFactory()

        results = get_payment_provider_configurations_with_filters(
            provider_id=provider.pk,
        )

        assert set(results) == {matching}
        assert other not in results

    def test_filters_by_environment(self):
        environment = PaymentProviderEnvironmentFactory()
        matching = PaymentProviderConfigurationFactory(
            environment=environment,
        )
        other = PaymentProviderConfigurationFactory()

        results = get_payment_provider_configurations_with_filters(
            environment_id=environment.pk,
        )

        assert set(results) == {matching}
        assert other not in results

    def test_filters_by_active_status(self):
        active = PaymentProviderConfigurationFactory(is_active=True)
        PaymentProviderConfigurationFactory(is_active=False)

        results = get_payment_provider_configurations_with_filters(
            is_active=True,
        )

        assert set(results) == {active}

    def test_filters_by_default_status(self):
        default = PaymentProviderConfigurationFactory(is_default=True)
        PaymentProviderConfigurationFactory(is_default=False)

        results = get_payment_provider_configurations_with_filters(
            is_default=True,
        )

        assert set(results) == {default}

    def test_filters_by_version(self):
        matching = PaymentProviderConfigurationFactory(version=3)
        PaymentProviderConfigurationFactory(version=1)

        results = get_payment_provider_configurations_with_filters(
            version=3,
        )

        assert set(results) == {matching}

    def test_filters_by_effective_at(self):
        now = timezone.now()
        matching = PaymentProviderConfigurationFactory(
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )
        not_started = PaymentProviderConfigurationFactory(
            effective_from=now + timedelta(days=1),
        )
        expired = PaymentProviderConfigurationFactory(
            effective_from=now - timedelta(days=2),
            effective_until=now - timedelta(days=1),
        )

        results = get_payment_provider_configurations_with_filters(
            effective_at=now,
        )

        assert matching in results
        assert not_started not in results
        assert expired not in results

    def test_effective_at_includes_unbounded_periods(self):
        now = timezone.now()
        no_start = PaymentProviderConfigurationFactory(
            effective_from=None,
            effective_until=now + timedelta(days=1),
        )
        no_end = PaymentProviderConfigurationFactory(
            effective_from=now - timedelta(days=1),
            effective_until=None,
        )
        unbounded = PaymentProviderConfigurationFactory(
            effective_from=None,
            effective_until=None,
        )

        results = get_payment_provider_configurations_with_filters(
            effective_at=now,
        )

        assert no_start in results
        assert no_end in results
        assert unbounded in results

    def test_applies_multiple_filters_together(self):
        provider = PaymentProviderFactory()
        environment = PaymentProviderEnvironmentFactory()
        matching = PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            is_active=True,
            is_default=True,
            version=4,
        )
        PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            is_active=True,
            is_default=False,
            version=4,
        )
        PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            is_active=False,
            is_default=True,
            version=4,
        )

        results = get_payment_provider_configurations_with_filters(
            provider_id=provider.pk,
            environment_id=environment.pk,
            is_active=True,
            is_default=True,
            version=4,
        )

        assert set(results) == {matching}

    def test_omitted_filters_return_all_configurations(self):
        first = PaymentProviderConfigurationFactory()
        second = PaymentProviderConfigurationFactory()

        results = get_payment_provider_configurations_with_filters()

        assert set(results) == {first, second}

    def test_false_boolean_filters_are_applied(self):
        inactive = PaymentProviderConfigurationFactory(
            is_active=False,
            is_default=False,
        )
        PaymentProviderConfigurationFactory(
            is_active=True,
            is_default=False,
        )

        results = get_payment_provider_configurations_with_filters(
            is_active=False,
            is_default=False,
        )

        assert set(results) == {inactive}


class TestGetLatestPaymentProviderConfigurationVersion:
    def test_returns_highest_version(self):
        provider = PaymentProviderFactory()
        environment = PaymentProviderEnvironmentFactory()

        first = PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            version=1,
        )
        latest = PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            version=3,
        )
        PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            version=2,
        )

        result = get_latest_payment_provider_configuration_version(
            provider.pk,
            environment.pk,
        )

        assert result == latest
        assert result != first

    def test_uses_created_at_as_secondary_ordering(self):
        provider = PaymentProviderFactory()
        environment = PaymentProviderEnvironmentFactory()

        older = PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            version=2,
        )
        newer = PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            version=2,
        )

        result = get_latest_payment_provider_configuration_version(
            provider.pk,
            environment.pk,
        )

        assert result == newer
        assert result.created_at >= older.created_at

    def test_returns_none_when_no_configurations_exist(self):
        provider = PaymentProviderFactory()
        environment = PaymentProviderEnvironmentFactory()

        result = get_latest_payment_provider_configuration_version(
            provider.pk,
            environment.pk,
        )

        assert result is None


class TestGetPaymentProviderConfigurationVersions:
    def test_returns_versions_in_descending_order(self):
        provider = PaymentProviderFactory()
        environment = PaymentProviderEnvironmentFactory()

        oldest = PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            version=1,
        )
        newest = PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            version=3,
        )
        middle = PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            version=2,
        )

        results = list(
            get_payment_provider_configuration_versions(
                provider.pk,
                environment.pk,
            )
        )

        assert results == [newest, middle, oldest]

    def test_returns_only_versions_for_requested_provider_and_environment(
        self,
    ):
        provider = PaymentProviderFactory()
        environment = PaymentProviderEnvironmentFactory()
        matching = PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
        )
        other = PaymentProviderConfigurationFactory()

        results = get_payment_provider_configuration_versions(
            provider.pk,
            environment.pk,
        )

        assert list(results) == [matching]
        assert other not in results

    def test_returns_empty_queryset_when_no_versions_exist(self):
        provider = PaymentProviderFactory()
        environment = PaymentProviderEnvironmentFactory()

        results = get_payment_provider_configuration_versions(
            provider.pk,
            environment.pk,
        )

        assert list(results) == []


class TestGetPaymentProviderConfigurationsOrdered:
    def test_uses_model_ordering_when_order_by_is_omitted(self):
        provider = PaymentProviderFactory()
        environment = PaymentProviderEnvironmentFactory()

        third = PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            name="Zulu",
        )
        first = PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            name="Alpha",
        )
        second = PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            name="Middle",
        )

        results = list(
            get_payment_provider_configurations_ordered().filter(
                provider=provider,
                environment=environment,
            )
        )

        assert results == [first, second, third]

    def test_applies_custom_ascending_order(self):
        provider = PaymentProviderFactory()
        environment = PaymentProviderEnvironmentFactory()

        highest = PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            version=3,
        )
        lowest = PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            version=1,
        )
        middle = PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            version=2,
        )

        results = list(
            get_payment_provider_configurations_ordered(
                order_by=("version",),
            ).filter(
                provider=provider,
                environment=environment,
            )
        )

        assert results == [lowest, middle, highest]

    def test_applies_custom_descending_order(self):
        provider = PaymentProviderFactory()
        environment = PaymentProviderEnvironmentFactory()

        highest = PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            version=3,
        )
        lowest = PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            version=1,
        )
        middle = PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            version=2,
        )

        results = list(
            get_payment_provider_configurations_ordered(
                order_by=("-version",),
            ).filter(
                provider=provider,
                environment=environment,
            )
        )

        assert results == [highest, middle, lowest]

    def test_accepts_multiple_ordering_fields(self):
        provider = PaymentProviderFactory()
        environment = PaymentProviderEnvironmentFactory()

        second = PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            is_active=True,
            version=2,
        )
        first = PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            is_active=False,
            version=1,
        )
        third = PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            is_active=True,
            version=1,
        )

        results = list(
            get_payment_provider_configurations_ordered(
                order_by=("is_active", "version"),
            ).filter(
                provider=provider,
                environment=environment,
            )
        )

        assert results == [first, third, second]


class TestPaymentProviderConfigurationExists:
    def test_returns_true_when_matching_configuration_exists(self):
        configuration = PaymentProviderConfigurationFactory()

        result = payment_provider_configuration_exists(
            provider_id=configuration.provider_id,
            environment_id=configuration.environment_id,
            name=configuration.name,
        )

        assert result is True

    def test_returns_false_when_configuration_does_not_exist(self):
        provider = PaymentProviderFactory()
        environment = PaymentProviderEnvironmentFactory()

        result = payment_provider_configuration_exists(
            provider_id=provider.pk,
            environment_id=environment.pk,
            name="Missing Configuration",
        )

        assert result is False

    def test_returns_false_for_different_provider(self):
        configuration = PaymentProviderConfigurationFactory()
        other_provider = PaymentProviderFactory()

        result = payment_provider_configuration_exists(
            provider_id=other_provider.pk,
            environment_id=configuration.environment_id,
            name=configuration.name,
        )

        assert result is False

    def test_returns_false_for_different_environment(self):
        configuration = PaymentProviderConfigurationFactory()
        other_environment = PaymentProviderEnvironmentFactory(
            code="exists-check-environment",
            name="Exists Check Environment",
        )

        result = payment_provider_configuration_exists(
            provider_id=configuration.provider_id,
            environment_id=other_environment.pk,
            name=configuration.name,
        )

        assert result is False

    def test_excludes_configuration_by_id(self):
        configuration = PaymentProviderConfigurationFactory()

        result = payment_provider_configuration_exists(
            provider_id=configuration.provider_id,
            environment_id=configuration.environment_id,
            name=configuration.name,
            exclude_id=configuration.pk,
        )

        assert result is False

    def test_excluding_another_id_does_not_hide_existing_configuration(
        self,
    ):
        configuration = PaymentProviderConfigurationFactory()

        result = payment_provider_configuration_exists(
            provider_id=configuration.provider_id,
            environment_id=configuration.environment_id,
            name=configuration.name,
            exclude_id="00000000-0000-0000-0000-000000000000",
        )

        assert result is True


class TestPaymentProviderHasDefaultConfiguration:
    def test_returns_true_when_default_exists(self):
        configuration = PaymentProviderConfigurationFactory(
            is_default=True,
        )

        result = payment_provider_has_default_configuration(
            configuration.provider_id,
            configuration.environment_id,
        )

        assert result is True

    def test_returns_false_when_no_default_exists(self):
        configuration = PaymentProviderConfigurationFactory(
            is_default=False,
        )

        result = payment_provider_has_default_configuration(
            configuration.provider_id,
            configuration.environment_id,
        )

        assert result is False

    def test_returns_false_for_another_provider(self):
        configuration = PaymentProviderConfigurationFactory(
            is_default=True,
        )
        other_provider = PaymentProviderFactory()

        result = payment_provider_has_default_configuration(
            other_provider.pk,
            configuration.environment_id,
        )

        assert result is False

    def test_returns_false_for_another_environment(self):
        configuration = PaymentProviderConfigurationFactory(
            is_default=True,
        )
        other_environment = PaymentProviderEnvironmentFactory(
            code="default-check-environment",
            name="Default Check Environment",
        )

        result = payment_provider_has_default_configuration(
            configuration.provider_id,
            other_environment.pk,
        )

        assert result is False

    def test_excludes_default_configuration_by_id(self):
        configuration = PaymentProviderConfigurationFactory(
            is_default=True,
        )

        result = payment_provider_has_default_configuration(
            configuration.provider_id,
            configuration.environment_id,
            exclude_id=configuration.pk,
        )

        assert result is False

    def test_excluding_another_id_keeps_default_visible(self):
        configuration = PaymentProviderConfigurationFactory(
            is_default=True,
        )

        result = payment_provider_has_default_configuration(
            configuration.provider_id,
            configuration.environment_id,
            exclude_id="00000000-0000-0000-0000-000000000000",
        )

        assert result is True


class TestCountPaymentProviderConfigurations:
    def test_counts_all_configurations(self):
        PaymentProviderConfigurationFactory()
        PaymentProviderConfigurationFactory()
        PaymentProviderConfigurationFactory()

        assert count_payment_provider_configurations() == 3

    def test_counts_by_provider(self):
        provider = PaymentProviderFactory()
        PaymentProviderConfigurationFactory(provider=provider)
        PaymentProviderConfigurationFactory(provider=provider)
        PaymentProviderConfigurationFactory()

        result = count_payment_provider_configurations(
            provider_id=provider.pk,
        )

        assert result == 2

    def test_counts_by_environment(self):
        environment = PaymentProviderEnvironmentFactory()
        PaymentProviderConfigurationFactory(environment=environment)
        PaymentProviderConfigurationFactory(environment=environment)
        PaymentProviderConfigurationFactory()

        result = count_payment_provider_configurations(
            environment_id=environment.pk,
        )

        assert result == 2

    def test_counts_by_active_status(self):
        PaymentProviderConfigurationFactory(is_active=True)
        PaymentProviderConfigurationFactory(is_active=True)
        PaymentProviderConfigurationFactory(is_active=False)

        result = count_payment_provider_configurations(
            is_active=True,
        )

        assert result == 2

    def test_counts_by_default_status(self):
        PaymentProviderConfigurationFactory(is_default=True)
        PaymentProviderConfigurationFactory(is_default=False)
        PaymentProviderConfigurationFactory(is_default=False)

        result = count_payment_provider_configurations(
            is_default=False,
        )

        assert result == 2

    def test_counts_using_multiple_filters(self):
        provider = PaymentProviderFactory()
        environment = PaymentProviderEnvironmentFactory()

        PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            is_active=True,
            is_default=True,
        )
        PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            is_active=True,
            is_default=False,
        )
        PaymentProviderConfigurationFactory(
            provider=provider,
            environment=environment,
            is_active=False,
            is_default=True,
        )
        PaymentProviderConfigurationFactory()

        result = count_payment_provider_configurations(
            provider_id=provider.pk,
            environment_id=environment.pk,
            is_active=True,
            is_default=True,
        )

        assert result == 1

    def test_false_boolean_filters_are_applied(self):
        PaymentProviderConfigurationFactory(is_active=True)
        PaymentProviderConfigurationFactory(is_active=False)

        result = count_payment_provider_configurations(
            is_active=False,
        )

        assert result == 1

    def test_returns_zero_when_no_records_match(self):
        provider = PaymentProviderFactory()

        result = count_payment_provider_configurations(
            provider_id=provider.pk,
        )

        assert result == 0

    def test_returns_integer(self):
        PaymentProviderConfigurationFactory()

        result = count_payment_provider_configurations()

        assert isinstance(result, int)


class TestPaymentProviderConfigurationSelectorIntegration:
    def test_selector_results_are_model_instances(self):
        configuration = PaymentProviderConfigurationFactory()

        results = get_payment_provider_configurations()

        assert all(
            isinstance(item, PaymentProviderConfiguration)
            for item in results
        )
        assert configuration in results

    def test_related_objects_are_available_without_additional_queries(
        self,
    ):
        configuration = PaymentProviderConfigurationFactory()

        with CaptureQueriesContext(connection) as queries:
            result = get_payment_provider_configurations().get(
                pk=configuration.pk,
            )
            _ = result.provider.name
            _ = result.environment.name

        assert len(queries) == 1

    def test_selector_functions_do_not_modify_configuration_records(self):
        configuration = PaymentProviderConfigurationFactory(
            name="Immutable Selector Record",
            is_active=True,
            is_default=False,
            version=2,
        )
        original_values = {
            "name": configuration.name,
            "is_active": configuration.is_active,
            "is_default": configuration.is_default,
            "version": configuration.version,
            "configuration": configuration.configuration.copy(),
            "metadata": configuration.metadata.copy(),
        }

        list(get_payment_provider_configurations())
        list(get_active_payment_provider_configurations())
        list(
            get_payment_provider_configurations_by_provider(
                configuration.provider_id,
            )
        )
        list(
            get_payment_provider_configurations_by_environment(
                configuration.environment_id,
            )
        )
        search_payment_provider_configurations(configuration.name)
        count_payment_provider_configurations()

        configuration.refresh_from_db()

        assert configuration.name == original_values["name"]
        assert configuration.is_active == original_values["is_active"]
        assert configuration.is_default == original_values["is_default"]
        assert configuration.version == original_values["version"]
        assert configuration.configuration == original_values["configuration"]
        assert configuration.metadata == original_values["metadata"]