from datetime import timedelta
from uuid import uuid4

import pytest
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.core_provider.payment_provider import (
    PaymentProvider,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_type_factory import (
    PaymentProviderTypeFactory,
)
from core.finance.payment_providers.selectors.core_provider import (
    payment_provider_selector as selector,
)


pytestmark = pytest.mark.django_db


class TestGetPaymentProviderQueryset:
    def test_returns_all_providers(self):
        providers = PaymentProviderFactory.create_batch(3)

        queryset = selector.get_payment_provider_queryset()

        assert isinstance(queryset, QuerySet)
        assert set(queryset) >= set(providers)

    def test_selects_related_provider_type_by_default(self):
        provider = PaymentProviderFactory()

        queryset = selector.get_payment_provider_queryset()

        with pytest.raises(AssertionError):
            with pytest.assert_num_queries(0):
                list(queryset.filter(pk=provider.pk))

        result = queryset.get(pk=provider.pk)

        with pytest.assert_num_queries(0):
            result.provider_type

    def test_can_disable_related_object_optimization(self):
        provider = PaymentProviderFactory()

        result = selector.get_payment_provider_queryset(
            optimize=False,
        ).get(pk=provider.pk)

        with pytest.assert_num_queries(1):
            result.provider_type


class TestPaymentProviderLookups:
    def test_get_payment_provider_by_id(self):
        provider = PaymentProviderFactory()

        result = selector.get_payment_provider_by_id(provider.pk)

        assert result == provider

    def test_get_payment_provider_by_id_returns_none_for_missing_id(self):
        assert selector.get_payment_provider_by_id(uuid4()) is None

    @pytest.mark.parametrize("provider_id", [None, "", 0])
    def test_get_payment_provider_by_id_rejects_empty_identifiers(
        self,
        provider_id,
    ):
        assert selector.get_payment_provider_by_id(provider_id) is None

    def test_get_payment_provider_by_id_handles_invalid_uuid(self):
        assert selector.get_payment_provider_by_id("not-a-uuid") is None

    def test_get_payment_provider_by_id_can_disable_optimization(self):
        provider = PaymentProviderFactory()

        result = selector.get_payment_provider_by_id(
            provider.pk,
            optimize=False,
        )

        assert result == provider

    def test_get_payment_provider_by_code(self):
        provider = PaymentProviderFactory(code="example-provider")

        result = selector.get_payment_provider_by_code("example-provider")

        assert result == provider

    def test_get_payment_provider_by_code_is_case_insensitive(self):
        provider = PaymentProviderFactory(code="example-provider")

        result = selector.get_payment_provider_by_code("  EXAMPLE-PROVIDER ")

        assert result == provider

    @pytest.mark.parametrize("code", [None, "", "   ", 123])
    def test_get_payment_provider_by_code_rejects_invalid_codes(self, code):
        assert selector.get_payment_provider_by_code(code) is None

    def test_get_payment_provider_by_code_returns_none_when_missing(self):
        assert (
            selector.get_payment_provider_by_code("missing-provider")
            is None
        )

    def test_get_payment_provider_by_code_can_disable_optimization(self):
        provider = PaymentProviderFactory()

        result = selector.get_payment_provider_by_code(
            provider.code,
            optimize=False,
        )

        assert result == provider

    def test_get_payment_provider_or_none_supports_id(self):
        provider = PaymentProviderFactory()

        assert selector.get_payment_provider_or_none(
            provider.pk,
            lookup_field="id",
        ) == provider

    def test_get_payment_provider_or_none_supports_pk(self):
        provider = PaymentProviderFactory()

        assert selector.get_payment_provider_or_none(
            provider.pk,
            lookup_field="pk",
        ) == provider

    def test_get_payment_provider_or_none_supports_code(self):
        provider = PaymentProviderFactory()

        assert selector.get_payment_provider_or_none(
            provider.code,
            lookup_field="code",
        ) == provider

    def test_get_payment_provider_or_none_returns_none_for_unsupported_field(
        self,
    ):
        provider = PaymentProviderFactory()

        assert selector.get_payment_provider_or_none(
            provider.pk,
            lookup_field="name",
        ) is None

    def test_get_payment_provider_or_none_returns_none_for_missing_identifier(
        self,
    ):
        assert selector.get_payment_provider_or_none(None) is None

    def test_get_payment_provider_or_none_returns_none_for_missing_record(
        self,
    ):
        assert selector.get_payment_provider_or_none(uuid4()) is None


class TestPaymentProviderBasicFilters:
    def test_get_payment_providers_without_filters_returns_all(self):
        providers = PaymentProviderFactory.create_batch(3)

        result = selector.get_payment_providers()

        assert set(providers).issubset(set(result))

    def test_filters_by_active_state(self):
        active = PaymentProviderFactory(is_active=True)
        PaymentProviderFactory(inactive=True)

        result = selector.get_payment_providers(is_active=True)

        assert list(result) == [active]

    def test_filters_by_enabled_state(self):
        enabled = PaymentProviderFactory(enabled=True)
        PaymentProviderFactory(disabled=True)

        result = selector.get_payment_providers(is_enabled=True)

        assert list(result) == [enabled]

    def test_filters_by_system_state(self):
        system = PaymentProviderFactory(system=True)
        PaymentProviderFactory(is_system=False)

        result = selector.get_payment_providers(is_system=True)

        assert list(result) == [system]

    def test_filters_by_provider_type(self):
        provider_type = PaymentProviderTypeFactory()
        matching = PaymentProviderFactory(provider_type=provider_type)
        PaymentProviderFactory()

        result = selector.get_payment_providers(
            provider_type_id=provider_type.pk,
        )

        assert list(result) == [matching]

    def test_filters_by_integration_mode(self):
        matching = PaymentProviderFactory(
            integration_mode=PaymentProvider.IntegrationMode.REDIRECT,
        )
        PaymentProviderFactory(
            integration_mode=PaymentProvider.IntegrationMode.API,
        )

        result = selector.get_payment_providers(
            integration_mode=PaymentProvider.IntegrationMode.REDIRECT,
        )

        assert list(result) == [matching]

    def test_combines_multiple_filters(self):
        provider_type = PaymentProviderTypeFactory()
        matching = PaymentProviderFactory(
            provider_type=provider_type,
            is_active=True,
            is_enabled=True,
            is_system=True,
            integration_mode=PaymentProvider.IntegrationMode.API,
        )
        PaymentProviderFactory(
            provider_type=provider_type,
            is_active=True,
            is_enabled=False,
            is_system=True,
        )
        PaymentProviderFactory(
            is_active=True,
            is_enabled=True,
            is_system=True,
        )

        result = selector.get_payment_providers(
            is_active=True,
            is_enabled=True,
            is_system=True,
            provider_type_id=provider_type.pk,
            integration_mode=PaymentProvider.IntegrationMode.API,
        )

        assert list(result) == [matching]

    def test_can_disable_query_optimization(self):
        provider = PaymentProviderFactory()

        result = selector.get_payment_providers(
            optimize=False,
        ).get(pk=provider.pk)

        with pytest.assert_num_queries(1):
            result.provider_type


class TestPaymentProviderStateSelectors:
    def test_get_active_payment_providers(self):
        active = PaymentProviderFactory(is_active=True)
        PaymentProviderFactory(inactive=True)

        assert list(selector.get_active_payment_providers()) == [active]

    def test_get_inactive_payment_providers(self):
        inactive = PaymentProviderFactory(inactive=True)
        PaymentProviderFactory(is_active=True)

        assert list(selector.get_inactive_payment_providers()) == [inactive]

    def test_get_enabled_payment_providers_requires_active_and_enabled(self):
        enabled = PaymentProviderFactory(enabled=True)
        PaymentProviderFactory(is_active=True, is_enabled=False)
        PaymentProviderFactory(is_active=False, is_enabled=True)

        assert list(selector.get_enabled_payment_providers()) == [enabled]

    def test_get_disabled_payment_providers_returns_active_disabled_only(self):
        disabled = PaymentProviderFactory(disabled=True)
        PaymentProviderFactory(enabled=True)
        PaymentProviderFactory(inactive=True)

        assert list(selector.get_disabled_payment_providers()) == [disabled]

    def test_get_system_payment_providers(self):
        system = PaymentProviderFactory(system=True)
        PaymentProviderFactory(is_system=False)

        assert list(selector.get_system_payment_providers()) == [system]

    def test_get_system_payment_providers_can_filter_active_state(self):
        active_system = PaymentProviderFactory(
            system=True,
            is_active=True,
        )
        PaymentProviderFactory(
            system=True,
            inactive=True,
        )

        assert list(
            selector.get_system_payment_providers(is_active=True)
        ) == [active_system]

    def test_get_custom_payment_providers(self):
        custom = PaymentProviderFactory(is_system=False)
        PaymentProviderFactory(system=True)

        assert list(selector.get_custom_payment_providers()) == [custom]

    def test_get_custom_payment_providers_can_filter_active_state(self):
        active_custom = PaymentProviderFactory(is_system=False)
        PaymentProviderFactory(
            is_system=False,
            inactive=True,
        )

        assert list(
            selector.get_custom_payment_providers(is_active=True)
        ) == [active_custom]


class TestPaymentProviderTypeAndIntegrationSelectors:
    def test_get_payment_providers_by_type(self):
        provider_type = PaymentProviderTypeFactory()
        matching = PaymentProviderFactory(provider_type=provider_type)
        PaymentProviderFactory()

        result = selector.get_payment_providers_by_type(
            provider_type.pk,
        )

        assert list(result) == [matching]

    def test_get_payment_providers_by_type_can_filter_active_state(self):
        provider_type = PaymentProviderTypeFactory()
        active = PaymentProviderFactory(
            provider_type=provider_type,
            is_active=True,
        )
        PaymentProviderFactory(
            provider_type=provider_type,
            inactive=True,
        )

        result = selector.get_payment_providers_by_type(
            provider_type.pk,
            is_active=True,
        )

        assert list(result) == [active]

    def test_get_payment_providers_by_type_returns_empty_for_missing_id(self):
        assert not selector.get_payment_providers_by_type(None).exists()

    def test_get_payment_providers_by_integration_mode(self):
        matching = PaymentProviderFactory(
            integration_mode=PaymentProvider.IntegrationMode.HOSTED_CHECKOUT,
        )
        PaymentProviderFactory(
            integration_mode=PaymentProvider.IntegrationMode.API,
        )

        result = selector.get_payment_providers_by_integration_mode(
            PaymentProvider.IntegrationMode.HOSTED_CHECKOUT,
        )

        assert list(result) == [matching]

    def test_get_payment_providers_by_integration_mode_can_filter_active(
        self,
    ):
        active = PaymentProviderFactory(
            integration_mode=PaymentProvider.IntegrationMode.REDIRECT,
            is_active=True,
        )
        PaymentProviderFactory(
            integration_mode=PaymentProvider.IntegrationMode.REDIRECT,
            inactive=True,
        )

        result = selector.get_payment_providers_by_integration_mode(
            PaymentProvider.IntegrationMode.REDIRECT,
            is_active=True,
        )

        assert list(result) == [active]

    @pytest.mark.parametrize(
        "integration_mode",
        [None, "", "INVALID_MODE", 123],
    )
    def test_invalid_integration_mode_returns_empty_queryset(
        self,
        integration_mode,
    ):
        PaymentProviderFactory()

        result = selector.get_payment_providers_by_integration_mode(
            integration_mode,
        )

        assert not result.exists()


class TestPaymentProviderProcessingCapabilities:
    def test_get_providers_supporting_test_mode(self):
        supported = PaymentProviderFactory(
            is_test_mode_supported=True,
            is_live_mode_supported=False,
        )
        PaymentProviderFactory(
            is_test_mode_supported=False,
            is_live_mode_supported=True,
        )

        assert list(
            selector.get_payment_providers_supporting_test_mode()
        ) == [supported]

    def test_test_mode_selector_can_filter_active_state(self):
        active = PaymentProviderFactory(
            is_test_mode_supported=True,
            is_active=True,
        )
        PaymentProviderFactory(
            is_test_mode_supported=True,
            inactive=True,
        )

        assert list(
            selector.get_payment_providers_supporting_test_mode(
                is_active=True,
            )
        ) == [active]

    def test_get_providers_supporting_live_mode(self):
        supported = PaymentProviderFactory(
            is_test_mode_supported=False,
            is_live_mode_supported=True,
        )
        PaymentProviderFactory(
            is_test_mode_supported=True,
            is_live_mode_supported=False,
        )

        assert list(
            selector.get_payment_providers_supporting_live_mode()
        ) == [supported]

    def test_live_mode_selector_can_filter_active_state(self):
        active = PaymentProviderFactory(
            is_live_mode_supported=True,
            is_active=True,
        )
        PaymentProviderFactory(
            is_live_mode_supported=True,
            inactive=True,
        )

        assert list(
            selector.get_payment_providers_supporting_live_mode(
                is_active=True,
            )
        ) == [active]

    def test_get_providers_supporting_both_modes(self):
        both = PaymentProviderFactory(
            is_test_mode_supported=True,
            is_live_mode_supported=True,
        )
        PaymentProviderFactory(
            is_test_mode_supported=True,
            is_live_mode_supported=False,
        )
        PaymentProviderFactory(
            is_test_mode_supported=False,
            is_live_mode_supported=True,
        )

        assert list(
            selector.get_payment_providers_supporting_both_modes()
        ) == [both]

    def test_both_modes_selector_can_filter_active_state(self):
        active = PaymentProviderFactory(
            is_test_mode_supported=True,
            is_live_mode_supported=True,
            is_active=True,
        )
        PaymentProviderFactory(
            is_test_mode_supported=True,
            is_live_mode_supported=True,
            inactive=True,
        )

        assert list(
            selector.get_payment_providers_supporting_both_modes(
                is_active=True,
            )
        ) == [active]

    def test_get_payment_providers_by_processing_mode_requires_a_filter(self):
        PaymentProviderFactory()

        result = selector.get_payment_providers_by_processing_mode()

        assert not result.exists()

    def test_processing_mode_selector_filters_test_support(self):
        supported = PaymentProviderFactory(
            is_test_mode_supported=True,
            is_live_mode_supported=False,
        )
        PaymentProviderFactory(
            is_test_mode_supported=False,
            is_live_mode_supported=True,
        )

        result = selector.get_payment_providers_by_processing_mode(
            test_mode=True,
        )

        assert list(result) == [supported]

    def test_processing_mode_selector_filters_live_support(self):
        supported = PaymentProviderFactory(
            is_test_mode_supported=False,
            is_live_mode_supported=True,
        )
        PaymentProviderFactory(
            is_test_mode_supported=True,
            is_live_mode_supported=False,
        )

        result = selector.get_payment_providers_by_processing_mode(
            live_mode=True,
        )

        assert list(result) == [supported]

    def test_processing_mode_selector_combines_both_capability_filters(self):
        matching = PaymentProviderFactory(
            is_test_mode_supported=True,
            is_live_mode_supported=True,
        )
        PaymentProviderFactory(
            is_test_mode_supported=True,
            is_live_mode_supported=False,
        )

        result = selector.get_payment_providers_by_processing_mode(
            test_mode=True,
            live_mode=True,
        )

        assert list(result) == [matching]

    def test_processing_mode_selector_can_filter_active_state(self):
        active = PaymentProviderFactory(
            is_test_mode_supported=True,
            is_active=True,
        )
        PaymentProviderFactory(
            is_test_mode_supported=True,
            inactive=True,
        )

        result = selector.get_payment_providers_by_processing_mode(
            test_mode=True,
            is_active=True,
        )

        assert list(result) == [active]


class TestSearchPaymentProviders:
    def test_searches_by_code(self):
        matching = PaymentProviderFactory(code="searchable-provider")
        PaymentProviderFactory(code="different-provider")

        assert list(
            selector.search_payment_providers("searchable")
        ) == [matching]

    def test_searches_by_name(self):
        matching = PaymentProviderFactory(name="Acme Payment Services")
        PaymentProviderFactory(name="Other Payment Services")

        assert list(
            selector.search_payment_providers("Acme")
        ) == [matching]

    def test_searches_by_legal_name(self):
        matching = PaymentProviderFactory(
            legal_name="Acme Financial Technologies Limited",
        )
        PaymentProviderFactory(
            legal_name="Other Financial Technologies Limited",
        )

        assert list(
            selector.search_payment_providers("Acme Financial")
        ) == [matching]

    def test_searches_by_description(self):
        matching = PaymentProviderFactory(
            description="Provides specialized cross-border settlements.",
        )
        PaymentProviderFactory(
            description="Provides domestic payment processing.",
        )

        assert list(
            selector.search_payment_providers("cross-border")
        ) == [matching]

    def test_searches_by_support_email(self):
        matching = PaymentProviderFactory(
            support_email="technical@acmepay.example",
        )
        PaymentProviderFactory(
            support_email="support@otherpay.example",
        )

        assert list(
            selector.search_payment_providers("acmepay.example")
        ) == [matching]

    def test_searches_by_support_phone(self):
        matching = PaymentProviderFactory(
            support_phone="+234-801-555-0199",
        )
        PaymentProviderFactory(
            support_phone="+234-802-555-0100",
        )

        assert list(
            selector.search_payment_providers("801-555")
        ) == [matching]

    def test_search_strips_search_term(self):
        matching = PaymentProviderFactory(name="Distinctive Gateway")
        PaymentProviderFactory(name="Another Gateway")

        assert list(
            selector.search_payment_providers("  Distinctive  ")
        ) == [matching]

    @pytest.mark.parametrize("search_term", [None, "", "   ", 123])
    def test_invalid_search_term_returns_empty_queryset(self, search_term):
        PaymentProviderFactory()

        assert not selector.search_payment_providers(search_term).exists()

    def test_search_applies_state_filters(self):
        matching = PaymentProviderFactory(
            name="Target Provider",
            is_active=True,
            is_enabled=True,
            is_system=True,
        )
        PaymentProviderFactory(
            name="Target Provider Inactive",
            inactive=True,
            is_enabled=False,
            is_system=True,
        )
        PaymentProviderFactory(
            name="Target Provider Custom",
            is_active=True,
            is_enabled=True,
            is_system=False,
        )

        result = selector.search_payment_providers(
            "Target Provider",
            is_active=True,
            is_enabled=True,
            is_system=True,
        )

        assert list(result) == [matching]

    def test_search_can_filter_provider_type(self):
        provider_type = PaymentProviderTypeFactory()
        matching = PaymentProviderFactory(
            name="Target Classification Provider",
            provider_type=provider_type,
        )
        PaymentProviderFactory(name="Target Other Provider")

        result = selector.search_payment_providers(
            "Target",
            provider_type_id=provider_type.pk,
        )

        assert list(result) == [matching]

    def test_search_can_filter_integration_mode(self):
        matching = PaymentProviderFactory(
            name="Target Redirect Provider",
            integration_mode=PaymentProvider.IntegrationMode.REDIRECT,
        )
        PaymentProviderFactory(
            name="Target API Provider",
            integration_mode=PaymentProvider.IntegrationMode.API,
        )

        result = selector.search_payment_providers(
            "Target",
            integration_mode=PaymentProvider.IntegrationMode.REDIRECT,
        )

        assert list(result) == [matching]


class TestFilterPaymentProviders:
    def test_filters_by_exact_code_case_insensitively(self):
        matching = PaymentProviderFactory(code="filter-target")
        PaymentProviderFactory(code="filter-other")

        result = selector.filter_payment_providers(code=" FILTER-TARGET ")

        assert list(result) == [matching]

    def test_filters_by_partial_name(self):
        matching = PaymentProviderFactory(name="Acme Global Payments")
        PaymentProviderFactory(name="Other Global Payments")

        assert list(
            selector.filter_payment_providers(name="Acme")
        ) == [matching]

    def test_filters_by_partial_legal_name(self):
        matching = PaymentProviderFactory(
            legal_name="Acme Financial Group",
        )
        PaymentProviderFactory(
            legal_name="Other Financial Group",
        )

        assert list(
            selector.filter_payment_providers(legal_name="Acme")
        ) == [matching]

    def test_empty_code_filter_returns_empty_queryset(self):
        PaymentProviderFactory()

        assert not selector.filter_payment_providers(code=" ").exists()

    def test_empty_name_filter_returns_empty_queryset(self):
        PaymentProviderFactory()

        assert not selector.filter_payment_providers(name=" ").exists()

    def test_empty_legal_name_filter_returns_empty_queryset(self):
        PaymentProviderFactory()

        assert not selector.filter_payment_providers(
            legal_name=" ",
        ).exists()

    def test_filters_by_provider_type_and_integration_mode(self):
        provider_type = PaymentProviderTypeFactory()
        matching = PaymentProviderFactory(
            provider_type=provider_type,
            integration_mode=PaymentProvider.IntegrationMode.WEBHOOK,
        )
        PaymentProviderFactory(
            provider_type=provider_type,
            integration_mode=PaymentProvider.IntegrationMode.API,
        )
        PaymentProviderFactory(
            integration_mode=PaymentProvider.IntegrationMode.WEBHOOK,
        )

        result = selector.filter_payment_providers(
            provider_type_id=provider_type.pk,
            integration_mode=PaymentProvider.IntegrationMode.WEBHOOK,
        )

        assert list(result) == [matching]

    def test_invalid_integration_mode_returns_empty_queryset(self):
        PaymentProviderFactory()

        assert not selector.filter_payment_providers(
            integration_mode="INVALID",
        ).exists()

    def test_filters_by_boolean_fields(self):
        matching = PaymentProviderFactory(
            is_active=True,
            is_enabled=True,
            is_system=True,
            is_test_mode_supported=True,
            is_live_mode_supported=False,
        )
        PaymentProviderFactory(
            is_active=True,
            is_enabled=False,
            is_system=True,
            is_test_mode_supported=True,
            is_live_mode_supported=False,
        )

        result = selector.filter_payment_providers(
            is_active=True,
            is_enabled=True,
            is_system=True,
            is_test_mode_supported=True,
            is_live_mode_supported=False,
        )

        assert list(result) == [matching]

    def test_filters_by_display_order_range(self):
        matching = PaymentProviderFactory(display_order=10)
        PaymentProviderFactory(display_order=5)
        PaymentProviderFactory(display_order=20)

        result = selector.filter_payment_providers(
            display_order_min=10,
            display_order_max=15,
        )

        assert list(result) == [matching]

    @pytest.mark.parametrize(
        "invalid_value",
        [-1, True, 1.5, "2"],
    )
    def test_invalid_display_order_min_returns_empty_queryset(
        self,
        invalid_value,
    ):
        PaymentProviderFactory()

        assert not selector.filter_payment_providers(
            display_order_min=invalid_value,
        ).exists()

    @pytest.mark.parametrize(
        "invalid_value",
        [-1, True, 1.5, "2"],
    )
    def test_invalid_display_order_max_returns_empty_queryset(
        self,
        invalid_value,
    ):
        PaymentProviderFactory()

        assert not selector.filter_payment_providers(
            display_order_max=invalid_value,
        ).exists()

    def test_reversed_display_order_range_returns_empty_queryset(self):
        PaymentProviderFactory(display_order=10)

        assert not selector.filter_payment_providers(
            display_order_min=20,
            display_order_max=10,
        ).exists()

    def test_filters_by_created_date_range(self):
        matching = PaymentProviderFactory()
        PaymentProviderFactory()

        result = selector.filter_payment_providers(
            created_after=matching.created_at - timedelta(seconds=1),
            created_before=matching.created_at + timedelta(seconds=1),
        )

        assert matching in result

    def test_filters_by_updated_date_range(self):
        matching = PaymentProviderFactory()

        result = selector.filter_payment_providers(
            updated_after=matching.updated_at - timedelta(seconds=1),
            updated_before=matching.updated_at + timedelta(seconds=1),
        )

        assert matching in result

    def test_reversed_created_date_range_returns_empty_queryset(self):
        PaymentProviderFactory()

        now = timezone.now()

        assert not selector.filter_payment_providers(
            created_after=now,
            created_before=now - timedelta(days=1),
        ).exists()

    def test_reversed_updated_date_range_returns_empty_queryset(self):
        PaymentProviderFactory()

        now = timezone.now()

        assert not selector.filter_payment_providers(
            updated_after=now,
            updated_before=now - timedelta(days=1),
        ).exists()


class TestPaymentProviderDateAndDisplayOrderSelectors:
    def test_get_payment_providers_created_in_period(self):
        provider = PaymentProviderFactory()
        start = provider.created_at - timedelta(seconds=1)
        end = provider.created_at + timedelta(seconds=1)

        result = selector.get_payment_providers_created_in_period(
            start,
            end,
        )

        assert list(result) == [provider]

    def test_created_in_period_can_filter_active_state(self):
        active = PaymentProviderFactory(is_active=True)
        PaymentProviderFactory(inactive=True)

        start = timezone.now() - timedelta(days=1)
        end = timezone.now() + timedelta(days=1)

        result = selector.get_payment_providers_created_in_period(
            start,
            end,
            is_active=True,
        )

        assert list(result) == [active]

    def test_created_in_period_returns_empty_for_missing_boundaries(self):
        provider = PaymentProviderFactory()

        assert not selector.get_payment_providers_created_in_period(
            None,
            timezone.now(),
        ).exists()

        assert not selector.get_payment_providers_created_in_period(
            provider.created_at,
            None,
        ).exists()

    def test_created_in_period_returns_empty_for_reversed_boundaries(self):
        now = timezone.now()

        assert not selector.get_payment_providers_created_in_period(
            now,
            now - timedelta(days=1),
        ).exists()

    def test_get_payment_providers_modified_since(self):
        provider = PaymentProviderFactory()
        timestamp = provider.updated_at - timedelta(seconds=1)

        result = selector.get_payment_providers_modified_since(timestamp)

        assert provider in result

    def test_modified_since_defaults_to_current_time(self):
        provider = PaymentProviderFactory()

        result = selector.get_payment_providers_modified_since()

        assert provider not in result

    def test_modified_since_can_filter_active_state(self):
        active = PaymentProviderFactory(is_active=True)
        PaymentProviderFactory(inactive=True)

        timestamp = timezone.now() - timedelta(days=1)

        result = selector.get_payment_providers_modified_since(
            timestamp,
            is_active=True,
        )

        assert list(result) == [active]

    def test_get_payment_providers_by_display_order_with_both_bounds(self):
        matching = PaymentProviderFactory(display_order=10)
        PaymentProviderFactory(display_order=5)
        PaymentProviderFactory(display_order=20)

        result = selector.get_payment_providers_by_display_order(
            minimum=10,
            maximum=15,
        )

        assert list(result) == [matching]

    def test_display_order_selector_supports_minimum_only(self):
        matching = PaymentProviderFactory(display_order=10)
        PaymentProviderFactory(display_order=5)

        result = selector.get_payment_providers_by_display_order(
            minimum=10,
        )

        assert list(result) == [matching]

    def test_display_order_selector_supports_maximum_only(self):
        matching = PaymentProviderFactory(display_order=5)
        PaymentProviderFactory(display_order=10)

        result = selector.get_payment_providers_by_display_order(
            maximum=5,
        )

        assert list(result) == [matching]

    def test_display_order_selector_supports_no_bounds(self):
        providers = PaymentProviderFactory.create_batch(2)

        result = selector.get_payment_providers_by_display_order()

        assert set(providers).issubset(set(result))

    @pytest.mark.parametrize("minimum", [-1, True, 1.5, "1"])
    def test_invalid_display_order_minimum_returns_empty_queryset(
        self,
        minimum,
    ):
        PaymentProviderFactory()

        assert not selector.get_payment_providers_by_display_order(
            minimum=minimum,
        ).exists()

    @pytest.mark.parametrize("maximum", [-1, True, 1.5, "1"])
    def test_invalid_display_order_maximum_returns_empty_queryset(
        self,
        maximum,
    ):
        PaymentProviderFactory()

        assert not selector.get_payment_providers_by_display_order(
            maximum=maximum,
        ).exists()

    def test_reversed_display_order_bounds_return_empty_queryset(self):
        PaymentProviderFactory(display_order=10)

        assert not selector.get_payment_providers_by_display_order(
            minimum=20,
            maximum=10,
        ).exists()

    def test_display_order_selector_can_filter_active_state(self):
        active = PaymentProviderFactory(
            display_order=10,
            is_active=True,
        )
        PaymentProviderFactory(
            display_order=10,
            inactive=True,
        )

        result = selector.get_payment_providers_by_display_order(
            minimum=10,
            maximum=10,
            is_active=True,
        )

        assert list(result) == [active]


class TestPaymentProviderMetadataSelectors:
    def test_get_payment_providers_with_metadata(self):
        matching = PaymentProviderFactory(
            metadata={"gateway": "example"},
        )
        PaymentProviderFactory(metadata={})

        assert list(selector.get_payment_providers_with_metadata()) == [
            matching
        ]

    def test_get_payment_providers_without_metadata(self):
        matching = PaymentProviderFactory(metadata={})
        PaymentProviderFactory(metadata={"gateway": "example"})

        assert list(selector.get_payment_providers_without_metadata()) == [
            matching
        ]

    def test_metadata_selectors_can_filter_active_state(self):
        active = PaymentProviderFactory(
            metadata={"configured": True},
            is_active=True,
        )
        PaymentProviderFactory(
            metadata={"configured": True},
            inactive=True,
        )

        assert list(
            selector.get_payment_providers_with_metadata(
                is_active=True,
            )
        ) == [active]

    def test_empty_metadata_selector_can_filter_active_state(self):
        active = PaymentProviderFactory(
            metadata={},
            is_active=True,
        )
        PaymentProviderFactory(
            metadata={},
            inactive=True,
        )

        assert list(
            selector.get_payment_providers_without_metadata(
                is_active=True,
            )
        ) == [active]


class TestPaymentProviderSelectionAndManagement:
    def test_get_payment_providers_for_selection(self):
        eligible = PaymentProviderFactory(enabled=True)
        PaymentProviderFactory(disabled=True)
        PaymentProviderFactory(inactive=True)

        result = selector.get_payment_providers_for_selection()

        assert list(result) == [eligible]

    def test_selection_filters_by_provider_type(self):
        provider_type = PaymentProviderTypeFactory()
        matching = PaymentProviderFactory(
            provider_type=provider_type,
            enabled=True,
        )
        PaymentProviderFactory(enabled=True)

        result = selector.get_payment_providers_for_selection(
            provider_type_id=provider_type.pk,
        )

        assert list(result) == [matching]

    def test_selection_filters_by_integration_mode(self):
        matching = PaymentProviderFactory(
            enabled=True,
            integration_mode=PaymentProvider.IntegrationMode.REDIRECT,
        )
        PaymentProviderFactory(
            enabled=True,
            integration_mode=PaymentProvider.IntegrationMode.API,
        )

        result = selector.get_payment_providers_for_selection(
            integration_mode=PaymentProvider.IntegrationMode.REDIRECT,
        )

        assert list(result) == [matching]

    def test_selection_returns_empty_for_invalid_integration_mode(self):
        PaymentProviderFactory(enabled=True)

        assert not selector.get_payment_providers_for_selection(
            integration_mode="INVALID",
        ).exists()

    def test_get_payment_providers_for_assignment(self):
        eligible = PaymentProviderFactory(enabled=True)
        PaymentProviderFactory(disabled=True)

        assert list(
            selector.get_payment_providers_for_assignment()
        ) == [eligible]

    def test_assignment_can_filter_by_provider_type(self):
        provider_type = PaymentProviderTypeFactory()
        matching = PaymentProviderFactory(
            provider_type=provider_type,
            enabled=True,
        )
        PaymentProviderFactory(enabled=True)

        result = selector.get_payment_providers_for_assignment(
            provider_type_id=provider_type.pk,
        )

        assert list(result) == [matching]

    def test_get_payment_providers_for_export_excludes_inactive_by_default(
        self,
    ):
        active = PaymentProviderFactory(is_active=True)
        PaymentProviderFactory(inactive=True)

        assert list(selector.get_payment_providers_for_export()) == [active]

    def test_export_can_include_inactive_providers(self):
        active = PaymentProviderFactory(is_active=True)
        inactive = PaymentProviderFactory(inactive=True)

        result = selector.get_payment_providers_for_export(
            include_inactive=True,
        )

        assert set(result) == {active, inactive}

    def test_export_can_filter_by_provider_type(self):
        provider_type = PaymentProviderTypeFactory()
        matching = PaymentProviderFactory(provider_type=provider_type)
        PaymentProviderFactory()

        result = selector.get_payment_providers_for_export(
            provider_type_id=provider_type.pk,
        )

        assert list(result) == [matching]

    def test_management_includes_inactive_by_default(self):
        active = PaymentProviderFactory()
        inactive = PaymentProviderFactory(inactive=True)

        result = selector.get_payment_providers_for_management()

        assert set(result) == {active, inactive}

    def test_management_can_exclude_inactive(self):
        active = PaymentProviderFactory()
        PaymentProviderFactory(inactive=True)

        result = selector.get_payment_providers_for_management(
            include_inactive=False,
        )

        assert list(result) == [active]

    def test_management_can_disable_optimization(self):
        provider = PaymentProviderFactory()

        result = selector.get_payment_providers_for_management(
            optimize=False,
        ).get(pk=provider.pk)

        with pytest.assert_num_queries(1):
            result.provider_type


class TestPaymentProviderCollectionSelectors:
    def test_get_payment_providers_by_identifiers(self):
        first = PaymentProviderFactory()
        second = PaymentProviderFactory()
        PaymentProviderFactory()

        result = selector.get_payment_providers_by_identifiers(
            [first.pk, second.pk],
        )

        assert set(result) == {first, second}

    def test_identifiers_selector_can_exclude_inactive(self):
        active = PaymentProviderFactory()
        inactive = PaymentProviderFactory(inactive=True)

        result = selector.get_payment_providers_by_identifiers(
            [active.pk, inactive.pk],
            include_inactive=False,
        )

        assert list(result) == [active]

    def test_identifiers_selector_accepts_tuple_and_set(self):
        first = PaymentProviderFactory()
        second = PaymentProviderFactory()

        tuple_result = selector.get_payment_providers_by_identifiers(
            (first.pk, second.pk),
        )
        set_result = selector.get_payment_providers_by_identifiers(
            {first.pk, second.pk},
        )

        assert set(tuple_result) == {first, second}
        assert set(set_result) == {first, second}

    @pytest.mark.parametrize("identifiers", ["provider-id", b"provider-id", []])
    def test_invalid_or_empty_identifier_collections_return_empty(
        self,
        identifiers,
    ):
        PaymentProviderFactory()

        assert not selector.get_payment_providers_by_identifiers(
            identifiers,
        ).exists()

    def test_get_payment_providers_by_codes(self):
        first = PaymentProviderFactory(code="collection-first")
        second = PaymentProviderFactory(code="collection-second")
        PaymentProviderFactory(code="collection-third")

        result = selector.get_payment_providers_by_codes(
            ["collection-first", "collection-second"],
        )

        assert set(result) == {first, second}

    def test_codes_selector_is_case_insensitive_and_strips_values(self):
        provider = PaymentProviderFactory(code="collection-provider")

        result = selector.get_payment_providers_by_codes(
            [" COLLECTION-PROVIDER "],
        )

        assert list(result) == [provider]

    def test_codes_selector_can_exclude_inactive(self):
        active = PaymentProviderFactory(code="active-collection-provider")
        inactive = PaymentProviderFactory(
            code="inactive-collection-provider",
            inactive=True,
        )

        result = selector.get_payment_providers_by_codes(
            [active.code, inactive.code],
            include_inactive=False,
        )

        assert list(result) == [active]

    @pytest.mark.parametrize("codes", ["single-code", b"single-code", []])
    def test_invalid_or_empty_code_collections_return_empty(self, codes):
        PaymentProviderFactory()

        assert not selector.get_payment_providers_by_codes(codes).exists()

    def test_codes_selector_ignores_invalid_collection_items(self):
        provider = PaymentProviderFactory(code="valid-collection-code")

        result = selector.get_payment_providers_by_codes(
            [None, "", 123, "valid-collection-code"],
        )

        assert list(result) == [provider]

    def test_get_payment_providers_by_names(self):
        first = PaymentProviderFactory(name="Collection Provider First")
        second = PaymentProviderFactory(name="Collection Provider Second")
        PaymentProviderFactory(name="Collection Provider Third")

        result = selector.get_payment_providers_by_names(
            [
                "Collection Provider First",
                "Collection Provider Second",
            ],
        )

        assert set(result) == {first, second}

    def test_names_selector_is_case_insensitive_and_strips_values(self):
        provider = PaymentProviderFactory(name="Collection Name Provider")

        result = selector.get_payment_providers_by_names(
            [" COLLECTION NAME PROVIDER "],
        )

        assert list(result) == [provider]

    def test_names_selector_can_exclude_inactive(self):
        active = PaymentProviderFactory(name="Active Collection Name")
        inactive = PaymentProviderFactory(
            name="Inactive Collection Name",
            inactive=True,
        )

        result = selector.get_payment_providers_by_names(
            [active.name, inactive.name],
            include_inactive=False,
        )

        assert list(result) == [active]

    @pytest.mark.parametrize("names", ["single-name", b"single-name", []])
    def test_invalid_or_empty_name_collections_return_empty(self, names):
        PaymentProviderFactory()

        assert not selector.get_payment_providers_by_names(names).exists()

    def test_names_selector_ignores_invalid_collection_items(self):
        provider = PaymentProviderFactory(name="Valid Collection Name")

        result = selector.get_payment_providers_by_names(
            [None, "", 123, "Valid Collection Name"],
        )

        assert list(result) == [provider]


class TestPaymentProviderProjectionSelectors:
    def test_get_payment_provider_choices_returns_active_id_name_pairs(self):
        active = PaymentProviderFactory(name="Active Choice Provider")
        PaymentProviderFactory(
            name="Inactive Choice Provider",
            inactive=True,
        )

        result = selector.get_payment_provider_choices()

        assert result == [(active.pk, active.name)]

    def test_choices_can_include_inactive_providers(self):
        active = PaymentProviderFactory()
        inactive = PaymentProviderFactory(inactive=True)

        result = selector.get_payment_provider_choices(is_active=False)

        assert result == [(inactive.pk, inactive.name)]
        assert active.pk not in [identifier for identifier, _ in result]

    def test_get_payment_provider_codes(self):
        active = PaymentProviderFactory(code="active-code")
        PaymentProviderFactory(
            code="inactive-code",
            inactive=True,
        )

        assert selector.get_payment_provider_codes() == [active.code]

    def test_codes_can_be_retrieved_for_inactive_providers(self):
        inactive = PaymentProviderFactory(
            code="inactive-code-only",
            inactive=True,
        )

        assert selector.get_payment_provider_codes(
            is_active=False,
        ) == [inactive.code]

    def test_get_payment_provider_names(self):
        active = PaymentProviderFactory(name="Active Name")
        PaymentProviderFactory(
            name="Inactive Name",
            inactive=True,
        )

        assert selector.get_payment_provider_names() == [active.name]

    def test_names_can_be_retrieved_for_inactive_providers(self):
        inactive = PaymentProviderFactory(
            name="Inactive Name Only",
            inactive=True,
        )

        assert selector.get_payment_provider_names(
            is_active=False,
        ) == [inactive.name]

    def test_get_payment_provider_ids_without_filters(self):
        first = PaymentProviderFactory()
        second = PaymentProviderFactory()

        result = selector.get_payment_provider_ids()

        assert set(result) >= {first.pk, second.pk}

    def test_get_payment_provider_ids_filters_active_state(self):
        active = PaymentProviderFactory()
        PaymentProviderFactory(inactive=True)

        assert selector.get_payment_provider_ids(
            is_active=True,
        ) == [active.pk]

    def test_get_payment_provider_ids_filters_enabled_state(self):
        enabled = PaymentProviderFactory(enabled=True)
        PaymentProviderFactory(disabled=True)

        assert selector.get_payment_provider_ids(
            is_enabled=True,
        ) == [enabled.pk]

    def test_get_payment_provider_ids_combines_filters(self):
        matching = PaymentProviderFactory(enabled=True)
        PaymentProviderFactory(inactive=True)
        PaymentProviderFactory(disabled=True)

        result = selector.get_payment_provider_ids(
            is_active=True,
            is_enabled=True,
        )

        assert result == [matching.pk]


class TestPaymentProviderCountAndStatistics:
    def test_get_payment_provider_count_without_filters(self):
        PaymentProviderFactory.create_batch(3)

        assert selector.get_payment_provider_count() == 3

    def test_count_filters_by_active_state(self):
        PaymentProviderFactory.create_batch(2)
        PaymentProviderFactory(inactive=True)

        assert selector.get_payment_provider_count(
            is_active=True,
        ) == 2

    def test_count_filters_by_enabled_state(self):
        PaymentProviderFactory(enabled=True)
        PaymentProviderFactory(disabled=True)

        assert selector.get_payment_provider_count(
            is_enabled=True,
        ) == 1

    def test_count_filters_by_system_state(self):
        PaymentProviderFactory(system=True)
        PaymentProviderFactory(is_system=False)

        assert selector.get_payment_provider_count(
            is_system=True,
        ) == 1

    def test_count_filters_by_provider_type(self):
        provider_type = PaymentProviderTypeFactory()
        PaymentProviderFactory(provider_type=provider_type)
        PaymentProviderFactory()

        assert selector.get_payment_provider_count(
            provider_type_id=provider_type.pk,
        ) == 1

    def test_count_filters_by_integration_mode(self):
        PaymentProviderFactory(
            integration_mode=PaymentProvider.IntegrationMode.WEBHOOK,
        )
        PaymentProviderFactory(
            integration_mode=PaymentProvider.IntegrationMode.API,
        )

        assert selector.get_payment_provider_count(
            integration_mode=PaymentProvider.IntegrationMode.WEBHOOK,
        ) == 1

    def test_get_payment_provider_statistics_excludes_inactive_by_default(
        self,
    ):
        PaymentProviderFactory(enabled=True, system=True)
        PaymentProviderFactory(disabled=True, is_system=False)
        PaymentProviderFactory(inactive=True, is_system=True)

        result = selector.get_payment_provider_statistics()

        assert result == {
            "total": 2,
            "enabled": 1,
            "disabled": 1,
            "active": 2,
            "inactive": 0,
            "system": 1,
            "custom": 1,
            "test_mode_supported": 2,
            "live_mode_supported": 2,
        }

    def test_statistics_can_include_inactive_providers(self):
        PaymentProviderFactory(enabled=True, system=True)
        PaymentProviderFactory(disabled=True, is_system=False)
        PaymentProviderFactory(
            inactive=True,
            is_system=True,
            is_test_mode_supported=False,
            is_live_mode_supported=True,
        )

        result = selector.get_payment_provider_statistics(
            include_inactive=True,
        )

        assert result == {
            "total": 3,
            "enabled": 1,
            "disabled": 2,
            "active": 2,
            "inactive": 1,
            "system": 2,
            "custom": 1,
            "test_mode_supported": 2,
            "live_mode_supported": 3,
        }

    def test_statistics_return_zero_values_when_no_providers_exist(self):
        result = selector.get_payment_provider_statistics()

        assert result == {
            "total": 0,
            "enabled": 0,
            "disabled": 0,
            "active": 0,
            "inactive": 0,
            "system": 0,
            "custom": 0,
            "test_mode_supported": 0,
            "live_mode_supported": 0,
        }

    def test_get_payment_provider_type_statistics_groups_by_type(self):
        provider_type = PaymentProviderTypeFactory()
        PaymentProviderFactory(provider_type=provider_type)
        PaymentProviderFactory(provider_type=provider_type)

        result = list(
            selector.get_payment_provider_type_statistics()
        )

        matching = next(
            row
            for row in result
            if row["provider_type_id"] == provider_type.pk
        )

        assert matching["provider_type__code"] == provider_type.code
        assert matching["provider_type__name"] == provider_type.name
        assert matching["provider_count"] == 2

    def test_type_statistics_exclude_inactive_by_default(self):
        provider_type = PaymentProviderTypeFactory()
        PaymentProviderFactory(provider_type=provider_type)
        PaymentProviderFactory(
            provider_type=provider_type,
            inactive=True,
        )

        result = list(
            selector.get_payment_provider_type_statistics()
        )

        matching = next(
            row
            for row in result
            if row["provider_type_id"] == provider_type.pk
        )

        assert matching["provider_count"] == 1

    def test_type_statistics_can_include_inactive(self):
        provider_type = PaymentProviderTypeFactory()
        PaymentProviderFactory(provider_type=provider_type)
        PaymentProviderFactory(
            provider_type=provider_type,
            inactive=True,
        )

        result = list(
            selector.get_payment_provider_type_statistics(
                include_inactive=True,
            )
        )

        matching = next(
            row
            for row in result
            if row["provider_type_id"] == provider_type.pk
        )

        assert matching["provider_count"] == 2

    def test_get_payment_provider_integration_mode_statistics(self):
        PaymentProviderFactory(
            integration_mode=PaymentProvider.IntegrationMode.API,
        )
        PaymentProviderFactory(
            integration_mode=PaymentProvider.IntegrationMode.API,
        )
        PaymentProviderFactory(
            integration_mode=PaymentProvider.IntegrationMode.REDIRECT,
        )

        result = list(
            selector.get_payment_provider_integration_mode_statistics()
        )

        counts = {
            row["integration_mode"]: row["provider_count"]
            for row in result
        }

        assert counts == {
            PaymentProvider.IntegrationMode.API: 2,
            PaymentProvider.IntegrationMode.REDIRECT: 1,
        }

    def test_integration_statistics_exclude_inactive_by_default(self):
        PaymentProviderFactory(
            integration_mode=PaymentProvider.IntegrationMode.API,
        )
        PaymentProviderFactory(
            integration_mode=PaymentProvider.IntegrationMode.API,
            inactive=True,
        )

        result = list(
            selector.get_payment_provider_integration_mode_statistics()
        )

        assert result == [
            {
                "integration_mode": PaymentProvider.IntegrationMode.API,
                "provider_count": 1,
            }
        ]

    def test_integration_statistics_can_include_inactive(self):
        PaymentProviderFactory(
            integration_mode=PaymentProvider.IntegrationMode.API,
        )
        PaymentProviderFactory(
            integration_mode=PaymentProvider.IntegrationMode.API,
            inactive=True,
        )

        result = list(
            selector.get_payment_provider_integration_mode_statistics(
                include_inactive=True,
            )
        )

        assert result == [
            {
                "integration_mode": PaymentProvider.IntegrationMode.API,
                "provider_count": 2,
            }
        ]


class TestPaymentProviderExistenceSelectors:
    def test_payment_provider_exists_by_id(self):
        provider = PaymentProviderFactory()

        assert selector.payment_provider_exists_by_id(provider.pk)

    def test_payment_provider_exists_by_id_returns_false_for_missing_id(self):
        assert not selector.payment_provider_exists_by_id(uuid4())

    @pytest.mark.parametrize("provider_id", [None, "", 0, "invalid-uuid"])
    def test_payment_provider_exists_by_id_handles_invalid_identifiers(
        self,
        provider_id,
    ):
        assert not selector.payment_provider_exists_by_id(provider_id)

    def test_payment_provider_exists_by_code(self):
        provider = PaymentProviderFactory(code="existence-check-provider")

        assert selector.payment_provider_exists_by_code(
            "existence-check-provider",
        )

    def test_payment_provider_exists_by_code_is_case_insensitive(self):
        PaymentProviderFactory(code="existence-check-provider")

        assert selector.payment_provider_exists_by_code(
            " EXISTENCE-CHECK-PROVIDER ",
        )

    @pytest.mark.parametrize("code", [None, "", "   ", 123])
    def test_payment_provider_exists_by_code_rejects_invalid_values(self, code):
        assert not selector.payment_provider_exists_by_code(code)

    def test_payment_provider_exists_by_name(self):
        PaymentProviderFactory(name="Existence Check Provider")

        assert selector.payment_provider_exists_by_name(
            "Existence Check Provider",
        )

    def test_payment_provider_exists_by_name_is_case_insensitive(self):
        PaymentProviderFactory(name="Existence Check Provider")

        assert selector.payment_provider_exists_by_name(
            " EXISTENCE CHECK PROVIDER ",
        )

    @pytest.mark.parametrize("name", [None, "", "   ", 123])
    def test_payment_provider_exists_by_name_rejects_invalid_values(
        self,
        name,
    ):
        assert not selector.payment_provider_exists_by_name(name)

    def test_payment_provider_exists_by_identifier_matches_id(self):
        provider = PaymentProviderFactory()

        assert selector.payment_provider_exists_by_identifier(
            provider_id=provider.pk,
        )

    def test_payment_provider_exists_by_identifier_matches_code(self):
        provider = PaymentProviderFactory()

        assert selector.payment_provider_exists_by_identifier(
            code=provider.code,
        )

    def test_payment_provider_exists_by_identifier_matches_either_value(self):
        provider = PaymentProviderFactory()

        assert selector.payment_provider_exists_by_identifier(
            provider_id=uuid4(),
            code=provider.code,
        )

    def test_payment_provider_exists_by_identifier_returns_false_without_data(
        self,
    ):
        assert not selector.payment_provider_exists_by_identifier()

    def test_payment_provider_exists_by_identifier_returns_false_for_missing(
        self,
    ):
        assert not selector.payment_provider_exists_by_identifier(
            provider_id=uuid4(),
            code="missing-provider-code",
        )


class TestPaymentProviderOrderingAndQueryOptimization:
    def test_queryset_uses_model_ordering(self):
        later = PaymentProviderFactory(
            display_order=10,
            name="Later Provider",
        )
        second = PaymentProviderFactory(
            display_order=5,
            name="Beta Provider",
        )
        first = PaymentProviderFactory(
            display_order=5,
            name="Alpha Provider",
        )

        result = list(selector.get_payment_provider_queryset())

        assert result == [first, second, later]

    def test_default_queryset_avoids_provider_type_query_per_result(self):
        providers = PaymentProviderFactory.create_batch(3)

        queryset = selector.get_payment_provider_queryset().filter(
            pk__in=[provider.pk for provider in providers],
        )

        with pytest.assert_num_queries(1):
            results = list(queryset)
            [provider.provider_type.name for provider in results]

    def test_unoptimized_queryset_fetches_provider_type_separately(self):
        provider = PaymentProviderFactory()

        queryset = selector.get_payment_provider_queryset(
            optimize=False,
        ).filter(pk=provider.pk)

        with pytest.assert_num_queries(2):
            result = queryset.get()
            result.provider_type.name

    def test_by_identifiers_defaults_to_related_object_optimization(self):
        provider = PaymentProviderFactory()

        queryset = selector.get_payment_providers_by_identifiers(
            [provider.pk],
        )

        with pytest.assert_num_queries(1):
            result = queryset.get()
            result.provider_type.name

    def test_by_codes_defaults_to_related_object_optimization(self):
        provider = PaymentProviderFactory()

        queryset = selector.get_payment_providers_by_codes(
            [provider.code],
        )

        with pytest.assert_num_queries(1):
            result = queryset.get()
            result.provider_type.name

    def test_by_names_defaults_to_related_object_optimization(self):
        provider = PaymentProviderFactory()

        queryset = selector.get_payment_providers_by_names(
            [provider.name],
        )

        with pytest.assert_num_queries(1):
            result = queryset.get()
            result.provider_type.name