from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from core.finance.payment_providers.models.core_provider.payment_provider_status import (
    PaymentProviderStatus,
)
from core.finance.payment_providers.selectors.core_provider.payment_provider_status_selector import (
    filter_payment_provider_statuses,
    get_active_payment_provider_statuses,
    get_all_payment_provider_statuses,
    get_available_payment_provider_statuses,
    get_custom_payment_provider_statuses,
    get_inactive_payment_provider_statuses,
    get_non_terminal_payment_provider_statuses,
    get_payment_provider_status_by_code,
    get_payment_provider_status_by_id,
    get_payment_provider_status_by_name,
    get_payment_provider_status_by_value,
    get_payment_provider_status_codes,
    get_payment_provider_status_count,
    get_payment_provider_status_names,
    get_payment_provider_status_queryset,
    get_payment_provider_status_queryset_for_export,
    get_payment_provider_status_values,
    get_payment_provider_statuses_by_choice,
    get_payment_provider_statuses_by_choices,
    get_system_payment_provider_statuses,
    get_terminal_payment_provider_statuses,
    get_unavailable_payment_provider_statuses,
    payment_provider_status_exists,
    search_payment_provider_statuses,
)
from core.finance.payment_providers.tests.factories.payment_provider_status_factory import (
    PaymentProviderStatusFactory,
)


class TestPaymentProviderStatusSelectors(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.active_system_available = PaymentProviderStatusFactory(
            code="active-system-available",
            name="Active System Available",
            status=PaymentProviderStatus.StatusChoices.ACTIVE,
            description="A system provider that is operational and available.",
            is_active=True,
            is_system=True,
            is_available=True,
            is_terminal=False,
            display_order=1,
            metadata={"source": "platform"},
        )

        cls.active_custom_unavailable = PaymentProviderStatusFactory(
            code="active-custom-unavailable",
            name="Active Custom Unavailable",
            status=PaymentProviderStatus.StatusChoices.PENDING,
            description="A custom provider awaiting activation.",
            is_active=True,
            is_system=False,
            is_available=False,
            is_terminal=False,
            display_order=2,
            metadata={"source": "custom"},
        )

        cls.active_system_terminal = PaymentProviderStatusFactory(
            code="active-system-terminal",
            name="Active System Terminal",
            status=PaymentProviderStatus.StatusChoices.RETIRED,
            description="A terminal system provider status.",
            is_active=True,
            is_system=True,
            is_available=False,
            is_terminal=True,
            display_order=3,
        )

        cls.inactive_system_available = PaymentProviderStatusFactory(
            code="inactive-system-available",
            name="Inactive System Available",
            status=PaymentProviderStatus.StatusChoices.MAINTENANCE,
            description="An inactive status that was previously available.",
            is_active=False,
            is_system=True,
            is_available=True,
            is_terminal=False,
            display_order=4,
        )

        cls.inactive_custom_terminal = PaymentProviderStatusFactory(
            code="inactive-custom-terminal",
            name="Inactive Custom Terminal",
            status=PaymentProviderStatus.StatusChoices.FAILED,
            description="An inactive custom terminal status.",
            is_active=False,
            is_system=False,
            is_available=False,
            is_terminal=True,
            display_order=5,
        )

    def assert_queryset_contains(self, queryset, *objects):
        result_ids = set(queryset.values_list("pk", flat=True))

        for obj in objects:
            self.assertIn(obj.pk, result_ids)

    def assert_queryset_excludes(self, queryset, *objects):
        result_ids = set(queryset.values_list("pk", flat=True))

        for obj in objects:
            self.assertNotIn(obj.pk, result_ids)

    def test_get_payment_provider_status_queryset_returns_all_statuses(self):
        queryset = get_payment_provider_status_queryset()

        self.assertQuerySetEqual(
            queryset.order_by("pk"),
            PaymentProviderStatus.objects.all().order_by("pk"),
            transform=lambda item: item.pk,
        )
        self.assertEqual(queryset.count(), 5)

    def test_get_payment_provider_status_queryset_returns_queryset(self):
        queryset = get_payment_provider_status_queryset()

        self.assertEqual(queryset.model, PaymentProviderStatus)

    def test_get_all_payment_provider_statuses_excludes_inactive_by_default(self):
        queryset = get_all_payment_provider_statuses()

        self.assertEqual(queryset.count(), 3)
        self.assert_queryset_contains(
            queryset,
            self.active_system_available,
            self.active_custom_unavailable,
            self.active_system_terminal,
        )
        self.assert_queryset_excludes(
            queryset,
            self.inactive_system_available,
            self.inactive_custom_terminal,
        )

    def test_get_all_payment_provider_statuses_can_include_inactive(self):
        queryset = get_all_payment_provider_statuses(include_inactive=True)

        self.assertEqual(queryset.count(), 5)
        self.assert_queryset_contains(
            queryset,
            self.inactive_system_available,
            self.inactive_custom_terminal,
        )

    def test_get_payment_provider_status_by_id_returns_matching_status(self):
        result = get_payment_provider_status_by_id(
            self.active_system_available.pk,
        )

        self.assertEqual(result, self.active_system_available)

    def test_get_payment_provider_status_by_id_returns_none_for_unknown_id(self):
        result = get_payment_provider_status_by_id(
            "00000000-0000-0000-0000-000000000000",
        )

        self.assertIsNone(result)

    def test_get_payment_provider_status_by_code_is_case_insensitive(self):
        result = get_payment_provider_status_by_code(
            "ACTIVE-SYSTEM-AVAILABLE",
        )

        self.assertEqual(result, self.active_system_available)

    def test_get_payment_provider_status_by_code_strips_whitespace(self):
        result = get_payment_provider_status_by_code(
            "  active-system-available  ",
        )

        self.assertEqual(result, self.active_system_available)

    def test_get_payment_provider_status_by_code_returns_none_for_empty_code(self):
        self.assertIsNone(get_payment_provider_status_by_code(""))
        self.assertIsNone(get_payment_provider_status_by_code(None))

    def test_get_payment_provider_status_by_code_excludes_inactive_by_default(self):
        result = get_payment_provider_status_by_code(
            "inactive-system-available",
        )

        self.assertIsNone(result)

    def test_get_payment_provider_status_by_code_can_include_inactive(self):
        result = get_payment_provider_status_by_code(
            "inactive-system-available",
            include_inactive=True,
        )

        self.assertEqual(result, self.inactive_system_available)

    def test_get_payment_provider_status_by_name_is_case_insensitive(self):
        result = get_payment_provider_status_by_name(
            "ACTIVE SYSTEM AVAILABLE",
        )

        self.assertEqual(result, self.active_system_available)

    def test_get_payment_provider_status_by_name_strips_whitespace(self):
        result = get_payment_provider_status_by_name(
            "  Active System Available  ",
        )

        self.assertEqual(result, self.active_system_available)

    def test_get_payment_provider_status_by_name_returns_none_for_empty_name(self):
        self.assertIsNone(get_payment_provider_status_by_name(""))
        self.assertIsNone(get_payment_provider_status_by_name(None))

    def test_get_payment_provider_status_by_name_excludes_inactive_by_default(self):
        result = get_payment_provider_status_by_name(
            "Inactive System Available",
        )

        self.assertIsNone(result)

    def test_get_payment_provider_status_by_name_can_include_inactive(self):
        result = get_payment_provider_status_by_name(
            "Inactive System Available",
            include_inactive=True,
        )

        self.assertEqual(result, self.inactive_system_available)

    def test_get_payment_provider_status_by_value_returns_matching_status(self):
        result = get_payment_provider_status_by_value(
            PaymentProviderStatus.StatusChoices.ACTIVE,
        )

        self.assertEqual(result, self.active_system_available)

    def test_get_payment_provider_status_by_value_returns_none_for_empty_value(self):
        self.assertIsNone(get_payment_provider_status_by_value(""))
        self.assertIsNone(get_payment_provider_status_by_value(None))

    def test_get_payment_provider_status_by_value_excludes_inactive_by_default(self):
        result = get_payment_provider_status_by_value(
            PaymentProviderStatus.StatusChoices.MAINTENANCE,
        )

        self.assertIsNone(result)

    def test_get_payment_provider_status_by_value_can_include_inactive(self):
        result = get_payment_provider_status_by_value(
            PaymentProviderStatus.StatusChoices.MAINTENANCE,
            include_inactive=True,
        )

        self.assertEqual(result, self.inactive_system_available)

    def test_get_active_payment_provider_statuses_returns_only_active_statuses(self):
        queryset = get_active_payment_provider_statuses()

        self.assertEqual(queryset.count(), 3)
        self.assert_queryset_contains(
            queryset,
            self.active_system_available,
            self.active_custom_unavailable,
            self.active_system_terminal,
        )
        self.assert_queryset_excludes(
            queryset,
            self.inactive_system_available,
            self.inactive_custom_terminal,
        )

    def test_get_inactive_payment_provider_statuses_returns_only_inactive_statuses(self):
        queryset = get_inactive_payment_provider_statuses()

        self.assertEqual(queryset.count(), 2)
        self.assert_queryset_contains(
            queryset,
            self.inactive_system_available,
            self.inactive_custom_terminal,
        )
        self.assert_queryset_excludes(
            queryset,
            self.active_system_available,
            self.active_custom_unavailable,
            self.active_system_terminal,
        )

    def test_get_system_payment_provider_statuses_excludes_inactive_by_default(self):
        queryset = get_system_payment_provider_statuses()

        self.assertEqual(queryset.count(), 2)
        self.assert_queryset_contains(
            queryset,
            self.active_system_available,
            self.active_system_terminal,
        )
        self.assert_queryset_excludes(
            queryset,
            self.active_custom_unavailable,
            self.inactive_system_available,
        )

    def test_get_system_payment_provider_statuses_can_include_inactive(self):
        queryset = get_system_payment_provider_statuses(
            include_inactive=True,
        )

        self.assertEqual(queryset.count(), 3)
        self.assert_queryset_contains(
            queryset,
            self.active_system_available,
            self.active_system_terminal,
            self.inactive_system_available,
        )

    def test_get_custom_payment_provider_statuses_excludes_inactive_by_default(self):
        queryset = get_custom_payment_provider_statuses()

        self.assertEqual(queryset.count(), 1)
        self.assert_queryset_contains(
            queryset,
            self.active_custom_unavailable,
        )
        self.assert_queryset_excludes(
            queryset,
            self.active_system_available,
            self.active_system_terminal,
            self.inactive_custom_terminal,
        )

    def test_get_custom_payment_provider_statuses_can_include_inactive(self):
        queryset = get_custom_payment_provider_statuses(
            include_inactive=True,
        )

        self.assertEqual(queryset.count(), 2)
        self.assert_queryset_contains(
            queryset,
            self.active_custom_unavailable,
            self.inactive_custom_terminal,
        )

    def test_get_available_payment_provider_statuses_returns_available_non_terminal(self):
        queryset = get_available_payment_provider_statuses()

        self.assertEqual(queryset.count(), 1)
        self.assert_queryset_contains(
            queryset,
            self.active_system_available,
        )
        self.assert_queryset_excludes(
            queryset,
            self.active_system_terminal,
            self.active_custom_unavailable,
        )

    def test_get_available_payment_provider_statuses_can_include_inactive(self):
        queryset = get_available_payment_provider_statuses(
            include_inactive=True,
        )

        self.assertEqual(queryset.count(), 2)
        self.assert_queryset_contains(
            queryset,
            self.active_system_available,
            self.inactive_system_available,
        )

    def test_get_unavailable_payment_provider_statuses_returns_unavailable_statuses(self):
        queryset = get_unavailable_payment_provider_statuses()

        self.assertEqual(queryset.count(), 2)
        self.assert_queryset_contains(
            queryset,
            self.active_custom_unavailable,
            self.active_system_terminal,
        )
        self.assert_queryset_excludes(
            queryset,
            self.active_system_available,
        )

    def test_get_unavailable_payment_provider_statuses_can_include_inactive(self):
        queryset = get_unavailable_payment_provider_statuses(
            include_inactive=True,
        )

        self.assertEqual(queryset.count(), 3)
        self.assert_queryset_contains(
            queryset,
            self.inactive_custom_terminal,
        )

    def test_get_terminal_payment_provider_statuses_returns_terminal_statuses(self):
        queryset = get_terminal_payment_provider_statuses()

        self.assertEqual(queryset.count(), 1)
        self.assert_queryset_contains(
            queryset,
            self.active_system_terminal,
        )
        self.assert_queryset_excludes(
            queryset,
            self.active_system_available,
            self.active_custom_unavailable,
        )

    def test_get_terminal_payment_provider_statuses_can_include_inactive(self):
        queryset = get_terminal_payment_provider_statuses(
            include_inactive=True,
        )

        self.assertEqual(queryset.count(), 2)
        self.assert_queryset_contains(
            queryset,
            self.active_system_terminal,
            self.inactive_custom_terminal,
        )

    def test_get_non_terminal_payment_provider_statuses_returns_non_terminal_statuses(self):
        queryset = get_non_terminal_payment_provider_statuses()

        self.assertEqual(queryset.count(), 2)
        self.assert_queryset_contains(
            queryset,
            self.active_system_available,
            self.active_custom_unavailable,
        )
        self.assert_queryset_excludes(
            queryset,
            self.active_system_terminal,
        )

    def test_get_non_terminal_payment_provider_statuses_can_include_inactive(self):
        queryset = get_non_terminal_payment_provider_statuses(
            include_inactive=True,
        )

        self.assertEqual(queryset.count(), 3)
        self.assert_queryset_contains(
            queryset,
            self.inactive_system_available,
        )

    def test_search_payment_provider_statuses_matches_code(self):
        queryset = search_payment_provider_statuses(
            "system-available",
        )

        self.assert_queryset_contains(
            queryset,
            self.active_system_available,
        )

    def test_search_payment_provider_statuses_matches_name(self):
        queryset = search_payment_provider_statuses(
            "Active System",
        )

        self.assert_queryset_contains(
            queryset,
            self.active_system_available,
        )

    def test_search_payment_provider_statuses_matches_description(self):
        queryset = search_payment_provider_statuses(
            "operational and available",
        )

        self.assert_queryset_contains(
            queryset,
            self.active_system_available,
        )

    def test_search_payment_provider_statuses_matches_status_value(self):
        queryset = search_payment_provider_statuses("PENDING")

        self.assert_queryset_contains(
            queryset,
            self.active_custom_unavailable,
        )

    def test_search_payment_provider_statuses_is_case_insensitive(self):
        queryset = search_payment_provider_statuses(
            "ACTIVE SYSTEM AVAILABLE",
        )

        self.assert_queryset_contains(
            queryset,
            self.active_system_available,
        )

    def test_search_payment_provider_statuses_strips_search_term(self):
        queryset = search_payment_provider_statuses(
            "  active-system-available  ",
        )

        self.assert_queryset_contains(
            queryset,
            self.active_system_available,
        )

    def test_search_payment_provider_statuses_empty_term_returns_filtered_queryset(self):
        queryset = search_payment_provider_statuses("")

        self.assertEqual(queryset.count(), 3)

    def test_search_payment_provider_statuses_none_term_returns_filtered_queryset(self):
        queryset = search_payment_provider_statuses(None)

        self.assertEqual(queryset.count(), 3)

    def test_search_payment_provider_statuses_can_include_inactive(self):
        queryset = search_payment_provider_statuses(
            "inactive",
            include_inactive=True,
        )

        self.assert_queryset_contains(
            queryset,
            self.inactive_system_available,
            self.inactive_custom_terminal,
        )

    def test_search_payment_provider_statuses_filters_by_system_flag(self):
        queryset = search_payment_provider_statuses(
            "",
            is_system=True,
        )

        self.assertEqual(queryset.count(), 2)
        self.assert_queryset_contains(
            queryset,
            self.active_system_available,
            self.active_system_terminal,
        )

    def test_search_payment_provider_statuses_filters_by_availability(self):
        queryset = search_payment_provider_statuses(
            "",
            is_available=True,
        )

        self.assertEqual(queryset.count(), 1)
        self.assert_queryset_contains(
            queryset,
            self.active_system_available,
        )

    def test_search_payment_provider_statuses_filters_by_terminal_flag(self):
        queryset = search_payment_provider_statuses(
            "",
            is_terminal=True,
        )

        self.assertEqual(queryset.count(), 1)
        self.assert_queryset_contains(
            queryset,
            self.active_system_terminal,
        )

    def test_search_payment_provider_statuses_combines_optional_filters(self):
        queryset = search_payment_provider_statuses(
            "system",
            is_system=True,
            is_available=True,
            is_terminal=False,
        )

        self.assertEqual(queryset.count(), 1)
        self.assert_queryset_contains(
            queryset,
            self.active_system_available,
        )

    def test_filter_payment_provider_statuses_by_code(self):
        queryset = filter_payment_provider_statuses(
            code="ACTIVE-SYSTEM-AVAILABLE",
        )

        self.assertEqual(list(queryset), [self.active_system_available])

    def test_filter_payment_provider_statuses_by_name(self):
        queryset = filter_payment_provider_statuses(
            name="Custom Unavailable",
        )

        self.assertEqual(list(queryset), [self.active_custom_unavailable])

    def test_filter_payment_provider_statuses_by_status_choice(self):
        queryset = filter_payment_provider_statuses(
            status=PaymentProviderStatus.StatusChoices.ACTIVE,
        )

        self.assertEqual(list(queryset), [self.active_system_available])

    def test_filter_payment_provider_statuses_by_search_term(self):
        queryset = filter_payment_provider_statuses(
            search="terminal",
        )

        self.assert_queryset_contains(
            queryset,
            self.active_system_terminal,
        )
        self.assert_queryset_excludes(
            queryset,
            self.active_system_available,
        )

    def test_filter_payment_provider_statuses_by_active_flag(self):
        queryset = filter_payment_provider_statuses(is_active=False)

        self.assertEqual(queryset.count(), 2)
        self.assert_queryset_contains(
            queryset,
            self.inactive_system_available,
            self.inactive_custom_terminal,
        )

    def test_filter_payment_provider_statuses_by_system_flag(self):
        queryset = filter_payment_provider_statuses(is_system=True)

        self.assertEqual(queryset.count(), 3)
        self.assert_queryset_excludes(
            queryset,
            self.active_custom_unavailable,
            self.inactive_custom_terminal,
        )

    def test_filter_payment_provider_statuses_by_availability_flag(self):
        queryset = filter_payment_provider_statuses(is_available=True)

        self.assertEqual(queryset.count(), 2)
        self.assert_queryset_contains(
            queryset,
            self.active_system_available,
            self.inactive_system_available,
        )

    def test_filter_payment_provider_statuses_by_terminal_flag(self):
        queryset = filter_payment_provider_statuses(is_terminal=True)

        self.assertEqual(queryset.count(), 2)
        self.assert_queryset_contains(
            queryset,
            self.active_system_terminal,
            self.inactive_custom_terminal,
        )

    def test_filter_payment_provider_statuses_by_display_order(self):
        queryset = filter_payment_provider_statuses(display_order=2)

        self.assertEqual(list(queryset), [self.active_custom_unavailable])

    def test_filter_payment_provider_statuses_by_created_after(self):
        queryset = filter_payment_provider_statuses(
            created_after=self.active_custom_unavailable.created_at,
        )

        self.assert_queryset_contains(
            queryset,
            self.active_custom_unavailable,
        )
        self.assert_queryset_excludes(
            queryset,
            self.active_system_available,
        )

    def test_filter_payment_provider_statuses_by_created_before(self):
        queryset = filter_payment_provider_statuses(
            created_before=self.active_custom_unavailable.created_at,
        )

        self.assert_queryset_contains(
            queryset,
            self.active_system_available,
            self.active_custom_unavailable,
        )
        self.assert_queryset_excludes(
            queryset,
            self.active_system_terminal,
        )

    def test_filter_payment_provider_statuses_by_updated_after(self):
        queryset = filter_payment_provider_statuses(
            updated_after=self.active_custom_unavailable.updated_at,
        )

        self.assert_queryset_contains(
            queryset,
            self.active_custom_unavailable,
        )

    def test_filter_payment_provider_statuses_by_updated_before(self):
        queryset = filter_payment_provider_statuses(
            updated_before=self.active_custom_unavailable.updated_at,
        )

        self.assert_queryset_contains(
            queryset,
            self.active_system_available,
            self.active_custom_unavailable,
        )
        self.assert_queryset_excludes(
            queryset,
            self.active_system_terminal,
        )

    def test_filter_payment_provider_statuses_combines_filters(self):
        queryset = filter_payment_provider_statuses(
            is_active=True,
            is_system=True,
            is_available=True,
            is_terminal=False,
            display_order=1,
        )

        self.assertEqual(list(queryset), [self.active_system_available])

    def test_filter_payment_provider_statuses_with_no_filters_returns_all(self):
        queryset = filter_payment_provider_statuses()

        self.assertEqual(queryset.count(), 5)

    def test_filter_payment_provider_statuses_with_empty_search_does_not_restrict_results(self):
        queryset = filter_payment_provider_statuses(search="   ")

        self.assertEqual(queryset.count(), 5)

    def test_get_payment_provider_statuses_by_choice_returns_matching_active_status(self):
        queryset = get_payment_provider_statuses_by_choice(
            PaymentProviderStatus.StatusChoices.ACTIVE,
        )

        self.assertEqual(list(queryset), [self.active_system_available])

    def test_get_payment_provider_statuses_by_choice_excludes_inactive_by_default(self):
        queryset = get_payment_provider_statuses_by_choice(
            PaymentProviderStatus.StatusChoices.MAINTENANCE,
        )

        self.assertEqual(queryset.count(), 0)

    def test_get_payment_provider_statuses_by_choice_can_include_inactive(self):
        queryset = get_payment_provider_statuses_by_choice(
            PaymentProviderStatus.StatusChoices.MAINTENANCE,
            include_inactive=True,
        )

        self.assertEqual(list(queryset), [self.inactive_system_available])

    def test_get_payment_provider_statuses_by_choices_returns_matching_statuses(self):
        queryset = get_payment_provider_statuses_by_choices(
            [
                PaymentProviderStatus.StatusChoices.ACTIVE,
                PaymentProviderStatus.StatusChoices.PENDING,
            ],
        )

        self.assertEqual(queryset.count(), 2)
        self.assert_queryset_contains(
            queryset,
            self.active_system_available,
            self.active_custom_unavailable,
        )

    def test_get_payment_provider_statuses_by_choices_excludes_inactive_by_default(self):
        queryset = get_payment_provider_statuses_by_choices(
            [
                PaymentProviderStatus.StatusChoices.MAINTENANCE,
                PaymentProviderStatus.StatusChoices.FAILED,
            ],
        )

        self.assertEqual(queryset.count(), 0)

    def test_get_payment_provider_statuses_by_choices_can_include_inactive(self):
        queryset = get_payment_provider_statuses_by_choices(
            [
                PaymentProviderStatus.StatusChoices.MAINTENANCE,
                PaymentProviderStatus.StatusChoices.FAILED,
            ],
            include_inactive=True,
        )

        self.assertEqual(queryset.count(), 2)
        self.assert_queryset_contains(
            queryset,
            self.inactive_system_available,
            self.inactive_custom_terminal,
        )

    def test_get_payment_provider_status_count_excludes_inactive_by_default(self):
        self.assertEqual(
            get_payment_provider_status_count(),
            3,
        )

    def test_get_payment_provider_status_count_can_include_inactive(self):
        self.assertEqual(
            get_payment_provider_status_count(include_inactive=True),
            5,
        )

    def test_get_payment_provider_status_count_filters_by_system(self):
        self.assertEqual(
            get_payment_provider_status_count(is_system=True),
            2,
        )

    def test_get_payment_provider_status_count_filters_by_availability(self):
        self.assertEqual(
            get_payment_provider_status_count(is_available=True),
            1,
        )

    def test_get_payment_provider_status_count_filters_by_terminal_flag(self):
        self.assertEqual(
            get_payment_provider_status_count(is_terminal=True),
            1,
        )

    def test_get_payment_provider_status_count_combines_filters(self):
        self.assertEqual(
            get_payment_provider_status_count(
                is_system=True,
                is_available=True,
                is_terminal=False,
            ),
            1,
        )

    def test_payment_provider_status_exists_by_id(self):
        self.assertTrue(
            payment_provider_status_exists(
                status_id=self.active_system_available.pk,
            ),
        )

    def test_payment_provider_status_exists_by_code_case_insensitively(self):
        self.assertTrue(
            payment_provider_status_exists(
                code="ACTIVE-SYSTEM-AVAILABLE",
            ),
        )

    def test_payment_provider_status_exists_by_name_case_insensitively(self):
        self.assertTrue(
            payment_provider_status_exists(
                name="ACTIVE SYSTEM AVAILABLE",
            ),
        )

    def test_payment_provider_status_exists_by_choice_value(self):
        self.assertTrue(
            payment_provider_status_exists(
                status=PaymentProviderStatus.StatusChoices.ACTIVE,
            ),
        )

    def test_payment_provider_status_exists_combines_supplied_filters(self):
        self.assertTrue(
            payment_provider_status_exists(
                code="active-system-available",
                name="Active System Available",
                status=PaymentProviderStatus.StatusChoices.ACTIVE,
            ),
        )

    def test_payment_provider_status_exists_returns_false_for_unknown_values(self):
        self.assertFalse(
            payment_provider_status_exists(
                code="missing-status",
            ),
        )

    def test_payment_provider_status_exists_returns_false_without_arguments(self):
        self.assertFalse(payment_provider_status_exists())

    def test_get_payment_provider_status_codes_returns_active_codes_by_default(self):
        codes = get_payment_provider_status_codes()

        self.assertEqual(
            set(codes),
            {
                self.active_system_available.code,
                self.active_custom_unavailable.code,
                self.active_system_terminal.code,
            },
        )

    def test_get_payment_provider_status_codes_can_include_inactive(self):
        codes = get_payment_provider_status_codes(
            include_inactive=True,
        )

        self.assertEqual(len(codes), 5)
        self.assertIn(self.inactive_system_available.code, codes)
        self.assertIn(self.inactive_custom_terminal.code, codes)

    def test_get_payment_provider_status_names_returns_active_names_by_default(self):
        names = get_payment_provider_status_names()

        self.assertEqual(
            set(names),
            {
                self.active_system_available.name,
                self.active_custom_unavailable.name,
                self.active_system_terminal.name,
            },
        )

    def test_get_payment_provider_status_names_can_include_inactive(self):
        names = get_payment_provider_status_names(
            include_inactive=True,
        )

        self.assertEqual(len(names), 5)
        self.assertIn(self.inactive_system_available.name, names)
        self.assertIn(self.inactive_custom_terminal.name, names)

    def test_get_payment_provider_status_values_returns_active_values_by_default(self):
        values = get_payment_provider_status_values()

        self.assertEqual(
            set(values),
            {
                PaymentProviderStatus.StatusChoices.ACTIVE,
                PaymentProviderStatus.StatusChoices.PENDING,
                PaymentProviderStatus.StatusChoices.RETIRED,
            },
        )

    def test_get_payment_provider_status_values_can_include_inactive(self):
        values = get_payment_provider_status_values(
            include_inactive=True,
        )

        self.assertEqual(len(values), 5)
        self.assertIn(
            PaymentProviderStatus.StatusChoices.MAINTENANCE,
            values,
        )
        self.assertIn(
            PaymentProviderStatus.StatusChoices.FAILED,
            values,
        )

    def test_get_payment_provider_status_queryset_for_export_excludes_inactive_by_default(self):
        queryset = get_payment_provider_status_queryset_for_export()

        self.assertEqual(queryset.count(), 3)
        self.assertEqual(
            list(queryset),
            [
                self.active_system_available,
                self.active_custom_unavailable,
                self.active_system_terminal,
            ],
        )

    def test_get_payment_provider_status_queryset_for_export_can_include_inactive(self):
        queryset = get_payment_provider_status_queryset_for_export(
            include_inactive=True,
        )

        self.assertEqual(queryset.count(), 5)
        self.assertEqual(
            list(queryset),
            [
                self.active_system_available,
                self.active_custom_unavailable,
                self.active_system_terminal,
                self.inactive_system_available,
                self.inactive_custom_terminal,
            ],
        )

    def test_selectors_return_querysets_that_support_chaining(self):
        queryset = get_all_payment_provider_statuses().filter(
            is_system=True,
        ).order_by("-display_order")

        self.assertEqual(queryset.count(), 2)
        self.assertEqual(
            queryset.first(),
            self.active_system_terminal,
        )

    def test_date_filters_accept_timezone_aware_values(self):
        boundary = timezone.now() - timedelta(days=1)

        queryset = filter_payment_provider_statuses(
            created_after=boundary,
            updated_after=boundary,
        )

        self.assertEqual(queryset.count(), 5)