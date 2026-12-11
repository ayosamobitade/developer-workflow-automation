import pytest

from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction_status import (
    PaymentProviderTransactionStatus,
)
from core.finance.payment_providers.selectors.provider_transactions.payment_provider_transaction_status_selector import (
    filter_payment_provider_transaction_statuses,
    get_active_payment_provider_transaction_statuses,
    get_failed_payment_provider_transaction_statuses,
    get_initial_payment_provider_transaction_statuses,
    get_payment_provider_transaction_status_by_code,
    get_payment_provider_transaction_status_by_id,
    get_payment_provider_transaction_status_by_name,
    get_payment_provider_transaction_status_for_update,
    get_payment_provider_transaction_statuses,
    get_payment_provider_transaction_statuses_by_category,
    get_payment_provider_transaction_statuses_by_provider,
    get_payment_provider_transaction_statuses_for_update,
    get_successful_payment_provider_transaction_statuses,
    get_terminal_payment_provider_transaction_statuses,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_transaction_status_factory import (
    PaymentProviderTransactionStatusFactory,
)


pytestmark = pytest.mark.django_db


class TestGetPaymentProviderTransactionStatuses:
    def test_returns_all_statuses(self):
        first = PaymentProviderTransactionStatusFactory()
        second = PaymentProviderTransactionStatusFactory()

        statuses = get_payment_provider_transaction_statuses()

        assert set(statuses) >= {first, second}

    def test_preserves_model_ordering(self):
        later = PaymentProviderTransactionStatusFactory(
            display_order=2,
            name="Later",
        )
        second = PaymentProviderTransactionStatusFactory(
            display_order=1,
            name="Zulu",
        )
        first = PaymentProviderTransactionStatusFactory(
            display_order=1,
            name="Alpha",
        )

        statuses = list(get_payment_provider_transaction_statuses())

        assert statuses.index(first) < statuses.index(second)
        assert statuses.index(second) < statuses.index(later)

    def test_selects_related_provider(self, django_assert_num_queries):
        status = PaymentProviderTransactionStatusFactory(
            provider_specific=True,
        )

        queryset = get_payment_provider_transaction_statuses().filter(
            pk=status.pk,
        )

        with django_assert_num_queries(1):
            result = queryset.get()
            assert result.provider is not None


class TestGetPaymentProviderTransactionStatusById:
    def test_returns_matching_status(self):
        status = PaymentProviderTransactionStatusFactory()

        result = get_payment_provider_transaction_status_by_id(status.pk)

        assert result == status

    def test_returns_none_for_unknown_id(self):
        result = get_payment_provider_transaction_status_by_id(
            "00000000-0000-0000-0000-000000000001",
        )

        assert result is None


class TestGetPaymentProviderTransactionStatusByCode:
    def test_returns_matching_status(self):
        status = PaymentProviderTransactionStatusFactory(
            code="awaiting-payment",
        )

        result = get_payment_provider_transaction_status_by_code(
            "awaiting-payment",
        )

        assert result == status

    def test_code_lookup_is_case_insensitive(self):
        status = PaymentProviderTransactionStatusFactory(
            code="awaiting-payment",
        )

        result = get_payment_provider_transaction_status_by_code(
            "AWAITING-PAYMENT",
        )

        assert result == status

    def test_code_lookup_strips_surrounding_whitespace(self):
        status = PaymentProviderTransactionStatusFactory(
            code="awaiting-payment",
        )

        result = get_payment_provider_transaction_status_by_code(
            "  awaiting-payment  ",
        )

        assert result == status

    @pytest.mark.parametrize("code", ["", None])
    def test_returns_none_for_empty_code(self, code):
        assert get_payment_provider_transaction_status_by_code(code) is None

    def test_returns_none_for_unknown_code(self):
        assert (
            get_payment_provider_transaction_status_by_code(
                "unknown-status",
            )
            is None
        )


class TestGetPaymentProviderTransactionStatusByName:
    def test_returns_matching_status(self):
        status = PaymentProviderTransactionStatusFactory(
            name="Awaiting Payment",
        )

        result = get_payment_provider_transaction_status_by_name(
            "Awaiting Payment",
        )

        assert result == status

    def test_name_lookup_is_case_insensitive(self):
        status = PaymentProviderTransactionStatusFactory(
            name="Awaiting Payment",
        )

        result = get_payment_provider_transaction_status_by_name(
            "AWAITING PAYMENT",
        )

        assert result == status

    def test_name_lookup_strips_surrounding_whitespace(self):
        status = PaymentProviderTransactionStatusFactory(
            name="Awaiting Payment",
        )

        result = get_payment_provider_transaction_status_by_name(
            "  Awaiting Payment  ",
        )

        assert result == status

    @pytest.mark.parametrize("name", ["", None])
    def test_returns_none_for_empty_name(self, name):
        assert get_payment_provider_transaction_status_by_name(name) is None

    def test_returns_none_for_unknown_name(self):
        assert (
            get_payment_provider_transaction_status_by_name(
                "Unknown Status",
            )
            is None
        )


class TestGetPaymentProviderTransactionStatusesByProvider:
    def test_returns_statuses_for_provider(self):
        provider = PaymentProviderFactory()
        matching = PaymentProviderTransactionStatusFactory(
            provider=provider,
        )
        PaymentProviderTransactionStatusFactory()

        result = get_payment_provider_transaction_statuses_by_provider(
            provider,
        )

        assert list(result) == [matching]

    def test_excludes_platform_wide_statuses_by_default(self):
        provider = PaymentProviderFactory()
        provider_status = PaymentProviderTransactionStatusFactory(
            provider=provider,
        )
        PaymentProviderTransactionStatusFactory(provider=None)

        result = get_payment_provider_transaction_statuses_by_provider(
            provider,
        )

        assert list(result) == [provider_status]

    def test_includes_platform_wide_statuses_when_requested(self):
        provider = PaymentProviderFactory()
        provider_status = PaymentProviderTransactionStatusFactory(
            provider=provider,
        )
        platform_status = PaymentProviderTransactionStatusFactory(
            provider=None,
        )
        PaymentProviderTransactionStatusFactory()

        result = get_payment_provider_transaction_statuses_by_provider(
            provider,
            include_platform_wide=True,
        )

        assert set(result) == {provider_status, platform_status}

    def test_none_provider_returns_only_platform_wide_statuses(self):
        platform_status = PaymentProviderTransactionStatusFactory(
            provider=None,
        )
        PaymentProviderTransactionStatusFactory(
            provider_specific=True,
        )

        result = get_payment_provider_transaction_statuses_by_provider(None)

        assert list(result) == [platform_status]

    def test_empty_provider_result(self):
        provider = PaymentProviderFactory()
        PaymentProviderTransactionStatusFactory()

        result = get_payment_provider_transaction_statuses_by_provider(
            provider,
        )

        assert not result.exists()


class TestGetActivePaymentProviderTransactionStatuses:
    def test_returns_only_active_statuses(self):
        active = PaymentProviderTransactionStatusFactory()
        PaymentProviderTransactionStatusFactory(inactive=True)

        result = get_active_payment_provider_transaction_statuses()

        assert list(result) == [active]

    def test_filters_by_provider_and_includes_platform_wide_by_default(self):
        provider = PaymentProviderFactory()
        provider_status = PaymentProviderTransactionStatusFactory(
            provider=provider,
        )
        platform_status = PaymentProviderTransactionStatusFactory(
            provider=None,
        )
        PaymentProviderTransactionStatusFactory(provider_specific=True)

        result = get_active_payment_provider_transaction_statuses(
            provider=provider,
        )

        assert set(result) == {provider_status, platform_status}

    def test_can_exclude_platform_wide_statuses(self):
        provider = PaymentProviderFactory()
        provider_status = PaymentProviderTransactionStatusFactory(
            provider=provider,
        )
        PaymentProviderTransactionStatusFactory(provider=None)

        result = get_active_payment_provider_transaction_statuses(
            provider=provider,
            include_platform_wide=False,
        )

        assert list(result) == [provider_status]

    def test_filters_by_category(self):
        pending = PaymentProviderTransactionStatusFactory(pending=True)
        PaymentProviderTransactionStatusFactory(processing=True)

        result = get_active_payment_provider_transaction_statuses(
            category=PaymentProviderTransactionStatus.Category.PENDING,
        )

        assert list(result) == [pending]

    def test_combines_provider_and_category_filters(self):
        provider = PaymentProviderFactory()
        matching = PaymentProviderTransactionStatusFactory(
            provider=provider,
            pending=True,
        )
        PaymentProviderTransactionStatusFactory(
            provider=provider,
            processing=True,
        )
        PaymentProviderTransactionStatusFactory(
            provider=None,
            pending=True,
        )

        result = get_active_payment_provider_transaction_statuses(
            provider=provider,
            category=PaymentProviderTransactionStatus.Category.PENDING,
            include_platform_wide=False,
        )

        assert list(result) == [matching]

    def test_can_return_only_platform_wide_statuses(self):
        platform_status = PaymentProviderTransactionStatusFactory(
            provider=None,
        )
        PaymentProviderTransactionStatusFactory(provider_specific=True)

        result = get_active_payment_provider_transaction_statuses(
            include_platform_wide=False,
        )

        assert list(result) == [platform_status]

    def test_empty_category_result(self):
        result = get_active_payment_provider_transaction_statuses(
            category="NON_EXISTENT",
        )

        assert not result.exists()


class TestGetPaymentProviderTransactionStatusesByCategory:
    def test_returns_statuses_matching_category(self):
        pending = PaymentProviderTransactionStatusFactory(pending=True)
        PaymentProviderTransactionStatusFactory(processing=True)

        result = get_payment_provider_transaction_statuses_by_category(
            PaymentProviderTransactionStatus.Category.PENDING,
        )

        assert list(result) == [pending]

    def test_returns_empty_queryset_for_empty_category(self):
        assert not get_payment_provider_transaction_statuses_by_category(
            "",
        ).exists()

    def test_returns_empty_queryset_for_none_category(self):
        assert not get_payment_provider_transaction_statuses_by_category(
            None,
        ).exists()

    def test_filters_by_provider_and_includes_platform_wide_by_default(self):
        provider = PaymentProviderFactory()
        provider_status = PaymentProviderTransactionStatusFactory(
            provider=provider,
            pending=True,
        )
        platform_status = PaymentProviderTransactionStatusFactory(
            provider=None,
            pending=True,
        )
        PaymentProviderTransactionStatusFactory(
            provider_specific=True,
            pending=True,
        )

        result = get_payment_provider_transaction_statuses_by_category(
            PaymentProviderTransactionStatus.Category.PENDING,
            provider=provider,
        )

        assert set(result) == {provider_status, platform_status}

    def test_can_exclude_platform_wide_statuses(self):
        provider = PaymentProviderFactory()
        provider_status = PaymentProviderTransactionStatusFactory(
            provider=provider,
            pending=True,
        )
        PaymentProviderTransactionStatusFactory(
            provider=None,
            pending=True,
        )

        result = get_payment_provider_transaction_statuses_by_category(
            PaymentProviderTransactionStatus.Category.PENDING,
            provider=provider,
            include_platform_wide=False,
        )

        assert list(result) == [provider_status]

    def test_active_only_excludes_inactive_statuses(self):
        active = PaymentProviderTransactionStatusFactory(pending=True)
        PaymentProviderTransactionStatusFactory(
            pending=True,
            inactive=True,
        )

        result = get_payment_provider_transaction_statuses_by_category(
            PaymentProviderTransactionStatus.Category.PENDING,
            active_only=True,
        )

        assert list(result) == [active]

    def test_includes_inactive_statuses_by_default(self):
        active = PaymentProviderTransactionStatusFactory(pending=True)
        inactive = PaymentProviderTransactionStatusFactory(
            pending=True,
            inactive=True,
        )

        result = get_payment_provider_transaction_statuses_by_category(
            PaymentProviderTransactionStatus.Category.PENDING,
        )

        assert set(result) == {active, inactive}


class TestGetInitialPaymentProviderTransactionStatuses:
    def test_returns_initial_statuses(self):
        initial = PaymentProviderTransactionStatusFactory(pending=True)
        PaymentProviderTransactionStatusFactory(processing=True)

        result = get_initial_payment_provider_transaction_statuses()

        assert list(result) == [initial]

    def test_excludes_inactive_statuses_by_default(self):
        active = PaymentProviderTransactionStatusFactory(pending=True)
        PaymentProviderTransactionStatusFactory(
            pending=True,
            inactive=True,
        )

        result = get_initial_payment_provider_transaction_statuses()

        assert list(result) == [active]

    def test_can_include_inactive_statuses(self):
        active = PaymentProviderTransactionStatusFactory(pending=True)
        inactive = PaymentProviderTransactionStatusFactory(
            pending=True,
            inactive=True,
        )

        result = get_initial_payment_provider_transaction_statuses(
            active_only=False,
        )

        assert set(result) == {active, inactive}

    def test_filters_by_provider_and_includes_platform_wide_by_default(self):
        provider = PaymentProviderFactory()
        provider_status = PaymentProviderTransactionStatusFactory(
            provider=provider,
            pending=True,
        )
        platform_status = PaymentProviderTransactionStatusFactory(
            provider=None,
            pending=True,
        )
        PaymentProviderTransactionStatusFactory(
            provider_specific=True,
            pending=True,
        )

        result = get_initial_payment_provider_transaction_statuses(
            provider=provider,
        )

        assert set(result) == {provider_status, platform_status}

    def test_can_exclude_platform_wide_statuses(self):
        provider = PaymentProviderFactory()
        provider_status = PaymentProviderTransactionStatusFactory(
            provider=provider,
            pending=True,
        )
        PaymentProviderTransactionStatusFactory(
            provider=None,
            pending=True,
        )

        result = get_initial_payment_provider_transaction_statuses(
            provider=provider,
            include_platform_wide=False,
        )

        assert list(result) == [provider_status]


class TestGetTerminalPaymentProviderTransactionStatuses:
    def test_returns_terminal_statuses(self):
        terminal = PaymentProviderTransactionStatusFactory(successful=True)
        PaymentProviderTransactionStatusFactory(pending=True)

        result = get_terminal_payment_provider_transaction_statuses()

        assert list(result) == [terminal]

    def test_excludes_inactive_terminal_statuses_by_default(self):
        active = PaymentProviderTransactionStatusFactory(successful=True)
        PaymentProviderTransactionStatusFactory(
            successful=True,
            inactive=True,
        )

        result = get_terminal_payment_provider_transaction_statuses()

        assert list(result) == [active]

    def test_can_include_inactive_terminal_statuses(self):
        active = PaymentProviderTransactionStatusFactory(successful=True)
        inactive = PaymentProviderTransactionStatusFactory(
            successful=True,
            inactive=True,
        )

        result = get_terminal_payment_provider_transaction_statuses(
            active_only=False,
        )

        assert set(result) == {active, inactive}

    def test_filters_by_provider(self):
        provider = PaymentProviderFactory()
        matching = PaymentProviderTransactionStatusFactory(
            provider=provider,
            successful=True,
        )
        PaymentProviderTransactionStatusFactory(
            provider_specific=True,
            successful=True,
        )

        result = get_terminal_payment_provider_transaction_statuses(
            provider=provider,
            include_platform_wide=False,
        )

        assert list(result) == [matching]


class TestGetSuccessfulPaymentProviderTransactionStatuses:
    def test_returns_successful_statuses(self):
        successful = PaymentProviderTransactionStatusFactory(successful=True)
        PaymentProviderTransactionStatusFactory(failed=True)

        result = get_successful_payment_provider_transaction_statuses()

        assert list(result) == [successful]

    def test_excludes_inactive_successful_statuses_by_default(self):
        active = PaymentProviderTransactionStatusFactory(successful=True)
        PaymentProviderTransactionStatusFactory(
            successful=True,
            inactive=True,
        )

        result = get_successful_payment_provider_transaction_statuses()

        assert list(result) == [active]

    def test_can_include_inactive_successful_statuses(self):
        active = PaymentProviderTransactionStatusFactory(successful=True)
        inactive = PaymentProviderTransactionStatusFactory(
            successful=True,
            inactive=True,
        )

        result = get_successful_payment_provider_transaction_statuses(
            active_only=False,
        )

        assert set(result) == {active, inactive}

    def test_filters_by_provider_and_platform_wide_statuses(self):
        provider = PaymentProviderFactory()
        provider_status = PaymentProviderTransactionStatusFactory(
            provider=provider,
            successful=True,
        )
        platform_status = PaymentProviderTransactionStatusFactory(
            provider=None,
            successful=True,
        )
        PaymentProviderTransactionStatusFactory(
            provider_specific=True,
            successful=True,
        )

        result = get_successful_payment_provider_transaction_statuses(
            provider=provider,
        )

        assert set(result) == {provider_status, platform_status}


class TestGetFailedPaymentProviderTransactionStatuses:
    def test_returns_failed_statuses(self):
        failed = PaymentProviderTransactionStatusFactory(failed=True)
        PaymentProviderTransactionStatusFactory(successful=True)

        result = get_failed_payment_provider_transaction_statuses()

        assert list(result) == [failed]

    def test_excludes_inactive_failed_statuses_by_default(self):
        active = PaymentProviderTransactionStatusFactory(failed=True)
        PaymentProviderTransactionStatusFactory(
            failed=True,
            inactive=True,
        )

        result = get_failed_payment_provider_transaction_statuses()

        assert list(result) == [active]

    def test_can_include_inactive_failed_statuses(self):
        active = PaymentProviderTransactionStatusFactory(failed=True)
        inactive = PaymentProviderTransactionStatusFactory(
            failed=True,
            inactive=True,
        )

        result = get_failed_payment_provider_transaction_statuses(
            active_only=False,
        )

        assert set(result) == {active, inactive}

    def test_filters_by_provider_and_platform_wide_statuses(self):
        provider = PaymentProviderFactory()
        provider_status = PaymentProviderTransactionStatusFactory(
            provider=provider,
            failed=True,
        )
        platform_status = PaymentProviderTransactionStatusFactory(
            provider=None,
            failed=True,
        )
        PaymentProviderTransactionStatusFactory(
            provider_specific=True,
            failed=True,
        )

        result = get_failed_payment_provider_transaction_statuses(
            provider=provider,
        )

        assert set(result) == {provider_status, platform_status}


class TestFilterPaymentProviderTransactionStatuses:
    def test_returns_all_statuses_without_filters(self):
        first = PaymentProviderTransactionStatusFactory()
        second = PaymentProviderTransactionStatusFactory()

        result = filter_payment_provider_transaction_statuses()

        assert set(result) >= {first, second}

    def test_accepts_an_existing_queryset(self):
        matching = PaymentProviderTransactionStatusFactory()
        PaymentProviderTransactionStatusFactory()

        queryset = PaymentProviderTransactionStatus.objects.filter(
            pk=matching.pk,
        )
        result = filter_payment_provider_transaction_statuses(
            queryset,
        )

        assert list(result) == [matching]

    def test_searches_code(self):
        matching = PaymentProviderTransactionStatusFactory(
            code="awaiting-payment",
        )
        PaymentProviderTransactionStatusFactory(
            code="completed-payment",
        )

        result = filter_payment_provider_transaction_statuses(
            search="awaiting",
        )

        assert list(result) == [matching]

    def test_searches_name(self):
        matching = PaymentProviderTransactionStatusFactory(
            name="Awaiting Confirmation",
        )
        PaymentProviderTransactionStatusFactory(
            name="Payment Completed",
        )

        result = filter_payment_provider_transaction_statuses(
            search="confirmation",
        )

        assert list(result) == [matching]

    def test_searches_description(self):
        matching = PaymentProviderTransactionStatusFactory(
            description="Waiting for provider confirmation",
        )
        PaymentProviderTransactionStatusFactory(
            description="Payment completed successfully",
        )

        result = filter_payment_provider_transaction_statuses(
            search="provider confirmation",
        )

        assert list(result) == [matching]

    def test_search_is_case_insensitive(self):
        matching = PaymentProviderTransactionStatusFactory(
            name="Awaiting Confirmation",
        )

        result = filter_payment_provider_transaction_statuses(
            search="AWAITING",
        )

        assert list(result) == [matching]

    def test_search_strips_surrounding_whitespace(self):
        matching = PaymentProviderTransactionStatusFactory(
            name="Awaiting Confirmation",
        )

        result = filter_payment_provider_transaction_statuses(
            search="  Awaiting  ",
        )

        assert list(result) == [matching]

    def test_empty_search_does_not_filter_results(self):
        first = PaymentProviderTransactionStatusFactory()
        second = PaymentProviderTransactionStatusFactory()

        result = filter_payment_provider_transaction_statuses(search="   ")

        assert set(result) >= {first, second}

    def test_filters_by_provider_and_includes_platform_wide_by_default(self):
        provider = PaymentProviderFactory()
        provider_status = PaymentProviderTransactionStatusFactory(
            provider=provider,
        )
        platform_status = PaymentProviderTransactionStatusFactory(
            provider=None,
        )
        PaymentProviderTransactionStatusFactory(provider_specific=True)

        result = filter_payment_provider_transaction_statuses(
            provider=provider,
        )

        assert set(result) == {provider_status, platform_status}

    def test_can_exclude_platform_wide_statuses(self):
        provider = PaymentProviderFactory()
        provider_status = PaymentProviderTransactionStatusFactory(
            provider=provider,
        )
        PaymentProviderTransactionStatusFactory(provider=None)

        result = filter_payment_provider_transaction_statuses(
            provider=provider,
            include_platform_wide=False,
        )

        assert list(result) == [provider_status]

    def test_filters_by_category(self):
        matching = PaymentProviderTransactionStatusFactory(pending=True)
        PaymentProviderTransactionStatusFactory(processing=True)

        result = filter_payment_provider_transaction_statuses(
            category=PaymentProviderTransactionStatus.Category.PENDING,
        )

        assert list(result) == [matching]

    @pytest.mark.parametrize(
        ("filter_name", "filter_value", "trait", "expected"),
        [
            ("is_active", True, "pending", True),
            ("is_active", False, "inactive", True),
            ("is_initial", True, "pending", True),
            ("is_initial", False, "processing", True),
            ("is_success", True, "successful", True),
            ("is_success", False, "pending", True),
            ("is_failure", True, "failed", True),
            ("is_failure", False, "pending", True),
            ("is_terminal", True, "successful", True),
            ("is_terminal", False, "pending", True),
        ],
    )
    def test_filters_by_boolean_flags(
        self,
        filter_name,
        filter_value,
        trait,
        expected,
    ):
        matching = PaymentProviderTransactionStatusFactory(**{trait: True})
        PaymentProviderTransactionStatusFactory(
            successful=True if filter_name != "is_success" else False,
        )

        result = filter_payment_provider_transaction_statuses(
            **{filter_name: filter_value},
        )

        assert (matching in result) is expected
        assert all(
            getattr(status, filter_name) is filter_value
            for status in result
        )

    def test_combines_multiple_filters(self):
        provider = PaymentProviderFactory()
        matching = PaymentProviderTransactionStatusFactory(
            provider=provider,
            pending=True,
            name="Awaiting Payment",
        )
        PaymentProviderTransactionStatusFactory(
            provider=provider,
            processing=True,
            name="Processing Payment",
        )
        PaymentProviderTransactionStatusFactory(
            provider=None,
            pending=True,
            name="Awaiting Platform Payment",
        )

        result = filter_payment_provider_transaction_statuses(
            search="Awaiting",
            provider=provider,
            category=PaymentProviderTransactionStatus.Category.PENDING,
            is_active=True,
            is_initial=True,
            include_platform_wide=False,
        )

        assert list(result) == [matching]

    def test_returns_empty_queryset_when_no_records_match(self):
        PaymentProviderTransactionStatusFactory()

        result = filter_payment_provider_transaction_statuses(
            search="no-matching-status",
        )

        assert not result.exists()


class TestPaymentProviderTransactionStatusForUpdateSelectors:
    def test_returns_queryset_with_provider_relation_selected(
        self,
        django_assert_num_queries,
    ):
        status = PaymentProviderTransactionStatusFactory(
            provider_specific=True,
        )

        with django_assert_num_queries(1):
            result = get_payment_provider_transaction_statuses_for_update().get(
                pk=status.pk,
            )
            assert result.provider is not None

    def test_retrieves_status_for_update_by_id(self):
        status = PaymentProviderTransactionStatusFactory()

        result = get_payment_provider_transaction_status_for_update(
            status_id=status.pk,
        )

        assert result == status

    def test_retrieves_status_for_update_by_code(self):
        status = PaymentProviderTransactionStatusFactory(
            code="locked-status",
        )

        result = get_payment_provider_transaction_status_for_update(
            code="locked-status",
        )

        assert result == status

    def test_code_lookup_for_update_is_case_insensitive(self):
        status = PaymentProviderTransactionStatusFactory(
            code="locked-status",
        )

        result = get_payment_provider_transaction_status_for_update(
            code="LOCKED-STATUS",
        )

        assert result == status

    def test_code_lookup_for_update_strips_whitespace(self):
        status = PaymentProviderTransactionStatusFactory(
            code="locked-status",
        )

        result = get_payment_provider_transaction_status_for_update(
            code="  locked-status  ",
        )

        assert result == status

    def test_returns_none_for_unknown_id(self):
        result = get_payment_provider_transaction_status_for_update(
            status_id="00000000-0000-0000-0000-000000000001",
        )

        assert result is None

    def test_returns_none_for_unknown_code(self):
        result = get_payment_provider_transaction_status_for_update(
            code="unknown-status",
        )

        assert result is None

    def test_returns_none_when_no_lookup_argument_is_supplied(self):
        assert get_payment_provider_transaction_status_for_update() is None

    def test_id_lookup_takes_precedence_over_code(self):
        first = PaymentProviderTransactionStatusFactory(
            code="first-status",
        )
        second = PaymentProviderTransactionStatusFactory(
            code="second-status",
        )

        result = get_payment_provider_transaction_status_for_update(
            status_id=first.pk,
            code=second.code,
        )

        assert result == first

    def test_empty_code_returns_none(self):
        assert (
            get_payment_provider_transaction_status_for_update(code="") is None
        )