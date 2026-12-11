from datetime import timedelta
from unittest.mock import MagicMock, patch

import pytest
from django.db.models import Q, QuerySet
from django.utils import timezone

from core.finance.payment_methods.models.bank_account_methods.bank_account_ownership_verification import (
    BankAccountOwnershipVerification,
)
from core.finance.payment_methods.selectors.bank_account_methods.bank_account_ownership_verification_selector import (
    bank_account_ownership_verification_exists,
    count_bank_account_ownership_verifications,
    get_bank_account_ownership_verification_by_bank_account_verification,
    get_bank_account_ownership_verification_by_id,
    get_bank_account_ownership_verification_by_payment_method,
    get_bank_account_ownership_verification_by_shared_verification,
    get_bank_account_ownership_verification_queryset,
    get_confirmed_bank_account_ownership_verifications,
    get_current_bank_account_ownership_verifications,
    get_expired_bank_account_ownership_verifications,
    get_final_bank_account_ownership_verifications,
    get_latest_bank_account_ownership_verification,
    get_pending_bank_account_ownership_verifications,
)


@pytest.fixture
def queryset_mock():
    queryset = MagicMock(spec=QuerySet)
    queryset.select_related.return_value = queryset
    queryset.filter.return_value = queryset
    queryset.exclude.return_value = queryset
    queryset.order_by.return_value = queryset
    queryset.first.return_value = None
    queryset.count.return_value = 0
    queryset.exists.return_value = False
    return queryset


@pytest.fixture
def manager_mock(queryset_mock):
    with patch.object(
        BankAccountOwnershipVerification.objects,
        "all",
        return_value=queryset_mock,
    ) as manager:
        yield manager


class TestGetBankAccountOwnershipVerificationQueryset:
    def test_returns_queryset(self, manager_mock, queryset_mock):
        result = get_bank_account_ownership_verification_queryset()

        assert result is queryset_mock
        manager_mock.assert_called_once_with()

    def test_returns_lazy_queryset_without_evaluating_it(
        self,
        manager_mock,
        queryset_mock,
    ):
        get_bank_account_ownership_verification_queryset()

        queryset_mock.first.assert_not_called()
        queryset_mock.count.assert_not_called()
        queryset_mock.exists.assert_not_called()

    def test_selects_related_records_by_default(
        self,
        manager_mock,
        queryset_mock,
    ):
        get_bank_account_ownership_verification_queryset()

        queryset_mock.select_related.assert_called_once_with(
            "bank_account_verification",
            "bank_account_verification__bank_account_payment_method",
            (
                "bank_account_verification__bank_account_payment_method"
                "__payment_method"
            ),
            "bank_account_verification__payment_method_verification",
        )

    def test_can_disable_select_related(
        self,
        manager_mock,
        queryset_mock,
    ):
        get_bank_account_ownership_verification_queryset(
            select_related=False,
        )

        queryset_mock.select_related.assert_not_called()

    @pytest.mark.parametrize(
        ("filters", "expected"),
        [
            ({"pk": "verification-id"}, {"pk": "verification-id"}),
            (
                {"ids": ["id-1", "id-2"]},
                {"pk__in": ["id-1", "id-2"]},
            ),
            (
                {"bank_account_verification_id": "bank-verification-id"},
                {"bank_account_verification_id": "bank-verification-id"},
            ),
            (
                {"bank_account_verification_ids": ["bank-1", "bank-2"]},
                {"bank_account_verification_id__in": ["bank-1", "bank-2"]},
            ),
            (
                {"ownership_type": "JOINT_OWNER"},
                {"ownership_type": "JOINT_OWNER"},
            ),
            (
                {"ownership_types": ["JOINT_OWNER", "TRUSTEE"]},
                {"ownership_type__in": ["JOINT_OWNER", "TRUSTEE"]},
            ),
            (
                {"ownership_result": "CONFIRMED"},
                {"ownership_result": "CONFIRMED"},
            ),
            (
                {"ownership_results": ["CONFIRMED", "INCONCLUSIVE"]},
                {"ownership_result__in": ["CONFIRMED", "INCONCLUSIVE"]},
            ),
            (
                {"evidence_type": "BANK_STATEMENT"},
                {"evidence_type": "BANK_STATEMENT"},
            ),
            (
                {"evidence_types": ["BANK_STATEMENT", "BANK_CONFIRMATION"]},
                {"evidence_type__in": ["BANK_STATEMENT", "BANK_CONFIRMATION"]},
            ),
            (
                {"min_ownership_percentage": 25},
                {"ownership_percentage__gte": 25},
            ),
            (
                {"max_ownership_percentage": 75},
                {"ownership_percentage__lte": 75},
            ),
            (
                {"determined_from": "2026-01-01T00:00:00Z"},
                {"determined_at__gte": "2026-01-01T00:00:00Z"},
            ),
            (
                {"determined_to": "2026-12-31T23:59:59Z"},
                {"determined_at__lte": "2026-12-31T23:59:59Z"},
            ),
            (
                {"valid_until_from": "2026-01-01T00:00:00Z"},
                {"valid_until__gte": "2026-01-01T00:00:00Z"},
            ),
            (
                {"valid_until_to": "2026-12-31T23:59:59Z"},
                {"valid_until__lte": "2026-12-31T23:59:59Z"},
            ),
            (
                {"created_from": "2026-01-01T00:00:00Z"},
                {"created_at__gte": "2026-01-01T00:00:00Z"},
            ),
            (
                {"created_to": "2026-12-31T23:59:59Z"},
                {"created_at__lte": "2026-12-31T23:59:59Z"},
            ),
            (
                {"updated_from": "2026-01-01T00:00:00Z"},
                {"updated_at__gte": "2026-01-01T00:00:00Z"},
            ),
            (
                {"updated_to": "2026-12-31T23:59:59Z"},
                {"updated_at__lte": "2026-12-31T23:59:59Z"},
            ),
        ],
    )
    def test_applies_exact_and_range_filters(
        self,
        manager_mock,
        queryset_mock,
        filters,
        expected,
    ):
        get_bank_account_ownership_verification_queryset(**filters)

        queryset_mock.filter.assert_any_call(**expected)

    @pytest.mark.parametrize(
        ("value", "expected_filter"),
        [
            (True, {"ownership_percentage__isnull": False}),
            (False, {"ownership_percentage__isnull": True}),
        ],
    )
    def test_filters_ownership_percentage_presence(
        self,
        manager_mock,
        queryset_mock,
        value,
        expected_filter,
    ):
        get_bank_account_ownership_verification_queryset(
            has_ownership_percentage=value,
        )

        queryset_mock.filter.assert_any_call(**expected_filter)

    @pytest.mark.parametrize(
        ("value", "expected_method", "expected_filter"),
        [
            (True, "exclude", {"evidence_reference": ""}),
            (False, "filter", {"evidence_reference": ""}),
        ],
    )
    def test_filters_evidence_presence(
        self,
        manager_mock,
        queryset_mock,
        value,
        expected_method,
        expected_filter,
    ):
        get_bank_account_ownership_verification_queryset(
            has_evidence=value,
        )

        getattr(queryset_mock, expected_method).assert_any_call(
            **expected_filter
        )

    def test_filters_confirmed_records(self, manager_mock, queryset_mock):
        get_bank_account_ownership_verification_queryset(
            is_confirmed=True,
        )

        queryset_mock.filter.assert_any_call(
            ownership_result=(
                BankAccountOwnershipVerification.OwnershipResult.CONFIRMED
            )
        )

    def test_excludes_confirmed_records_when_false(
        self,
        manager_mock,
        queryset_mock,
    ):
        get_bank_account_ownership_verification_queryset(
            is_confirmed=False,
        )

        queryset_mock.exclude.assert_any_call(
            ownership_result=(
                BankAccountOwnershipVerification.OwnershipResult.CONFIRMED
            )
        )

    def test_filters_pending_records(self, manager_mock, queryset_mock):
        get_bank_account_ownership_verification_queryset(
            is_pending=True,
        )

        queryset_mock.filter.assert_any_call(
            ownership_result=(
                BankAccountOwnershipVerification.OwnershipResult.PENDING
            )
        )

    def test_excludes_pending_records_when_false(
        self,
        manager_mock,
        queryset_mock,
    ):
        get_bank_account_ownership_verification_queryset(
            is_pending=False,
        )

        queryset_mock.exclude.assert_any_call(
            ownership_result=(
                BankAccountOwnershipVerification.OwnershipResult.PENDING
            )
        )

    def test_filters_final_records(self, manager_mock, queryset_mock):
        get_bank_account_ownership_verification_queryset(
            is_final=True,
        )

        queryset_mock.filter.assert_any_call(
            ownership_result__in=(
                BankAccountOwnershipVerification.FINAL_RESULTS
            )
        )

    def test_excludes_final_records_when_false(
        self,
        manager_mock,
        queryset_mock,
    ):
        get_bank_account_ownership_verification_queryset(
            is_final=False,
        )

        queryset_mock.exclude.assert_any_call(
            ownership_result__in=(
                BankAccountOwnershipVerification.FINAL_RESULTS
            )
        )

    def test_filters_current_records(self, manager_mock, queryset_mock):
        now = timezone.now()

        with patch(
            "core.finance.payment_methods.selectors.bank_account_methods."
            "bank_account_ownership_verification_selector.timezone.now",
            return_value=now,
        ):
            get_bank_account_ownership_verification_queryset(
                is_current=True,
            )

        queryset_mock.filter.assert_any_call(
            ownership_result=(
                BankAccountOwnershipVerification.OwnershipResult.CONFIRMED
            )
        )
        queryset_mock.filter.assert_any_call(
            Q(valid_until__isnull=True) | Q(valid_until__gt=now)
        )

    def test_current_false_excludes_current_records(
        self,
        manager_mock,
        queryset_mock,
    ):
        now = timezone.now()

        with patch(
            "core.finance.payment_methods.selectors.bank_account_methods."
            "bank_account_ownership_verification_selector.timezone.now",
            return_value=now,
        ):
            get_bank_account_ownership_verification_queryset(
                is_current=False,
            )

        queryset_mock.exclude.assert_any_call(
            ownership_result=(
                BankAccountOwnershipVerification.OwnershipResult.CONFIRMED
            )
        )
        queryset_mock.exclude.assert_any_call(
            Q(valid_until__isnull=True) | Q(valid_until__gt=now)
        )

    def test_filters_expired_records(self, manager_mock, queryset_mock):
        now = timezone.now()

        with patch(
            "core.finance.payment_methods.selectors.bank_account_methods."
            "bank_account_ownership_verification_selector.timezone.now",
            return_value=now,
        ):
            get_bank_account_ownership_verification_queryset(
                is_expired=True,
            )

        queryset_mock.filter.assert_any_call(valid_until__lte=now)

    def test_filters_non_expired_records(self, manager_mock, queryset_mock):
        now = timezone.now()

        with patch(
            "core.finance.payment_methods.selectors.bank_account_methods."
            "bank_account_ownership_verification_selector.timezone.now",
            return_value=now,
        ):
            get_bank_account_ownership_verification_queryset(
                is_expired=False,
            )

        queryset_mock.filter.assert_any_call(
            Q(valid_until__isnull=True) | Q(valid_until__gt=now)
        )

    def test_search_strips_search_term(self, manager_mock, queryset_mock):
        get_bank_account_ownership_verification_queryset(
            search="  ownership evidence  ",
        )

        search_query = queryset_mock.filter.call_args.args[0]

        assert isinstance(search_query, Q)
        assert search_query.connector == Q.OR
        assert search_query.children

    def test_blank_search_does_not_add_search_filter(
        self,
        manager_mock,
        queryset_mock,
    ):
        get_bank_account_ownership_verification_queryset(
            search="   ",
        )

        queryset_mock.filter.assert_not_called()

    def test_applies_custom_ordering(self, manager_mock, queryset_mock):
        ordering = ("ownership_type", "-created_at")

        get_bank_account_ownership_verification_queryset(
            ordering=ordering,
        )

        queryset_mock.order_by.assert_called_once_with(*ordering)

    def test_uses_model_default_ordering_when_ordering_is_omitted(
        self,
        manager_mock,
        queryset_mock,
    ):
        get_bank_account_ownership_verification_queryset()

        queryset_mock.order_by.assert_not_called()

    def test_combines_multiple_filters(self, manager_mock, queryset_mock):
        get_bank_account_ownership_verification_queryset(
            ownership_type="JOINT_OWNER",
            ownership_result="CONFIRMED",
            min_ownership_percentage=25,
            has_evidence=True,
            is_final=True,
        )

        queryset_mock.filter.assert_any_call(
            ownership_type="JOINT_OWNER",
        )
        queryset_mock.filter.assert_any_call(
            ownership_result="CONFIRMED",
        )
        queryset_mock.filter.assert_any_call(
            ownership_percentage__gte=25,
        )
        queryset_mock.exclude.assert_any_call(
            evidence_reference="",
        )
        queryset_mock.filter.assert_any_call(
            ownership_result__in=(
                BankAccountOwnershipVerification.FINAL_RESULTS
            )
        )


class TestBankAccountOwnershipVerificationRelationshipFilters:
    def test_payment_method_filter_uses_related_payment_method_id(
        self,
        manager_mock,
        queryset_mock,
    ):
        get_bank_account_ownership_verification_queryset(
            payment_method_id="payment-method-id",
        )

        queryset_mock.filter.assert_any_call(
            **{
                (
                    "bank_account_verification__bank_account_payment_method"
                    "__payment_method_id"
                ): "payment-method-id"
            }
        )

    def test_shared_verification_filter_uses_related_verification_id(
        self,
        manager_mock,
        queryset_mock,
    ):
        get_bank_account_ownership_verification_queryset(
            shared_verification_id="shared-verification-id",
        )

        queryset_mock.filter.assert_any_call(
            **{
                (
                    "bank_account_verification__"
                    "payment_method_verification_id"
                ): "shared-verification-id"
            }
        )


class TestBankAccountOwnershipVerificationConvenienceSelectors:
    def test_get_by_id_returns_first_matching_record(
        self,
        manager_mock,
        queryset_mock,
    ):
        expected = object()
        queryset_mock.first.return_value = expected

        result = get_bank_account_ownership_verification_by_id(
            "verification-id",
        )

        assert result is expected
        queryset_mock.filter.assert_any_call(pk="verification-id")
        queryset_mock.first.assert_called_once_with()

    def test_get_by_id_returns_none_when_not_found(
        self,
        manager_mock,
        queryset_mock,
    ):
        queryset_mock.first.return_value = None

        result = get_bank_account_ownership_verification_by_id(
            "missing-id",
        )

        assert result is None

    def test_get_by_bank_account_verification(
        self,
        manager_mock,
        queryset_mock,
    ):
        expected = object()
        queryset_mock.first.return_value = expected

        result = (
            get_bank_account_ownership_verification_by_bank_account_verification(
                "bank-verification-id",
            )
        )

        assert result is expected
        queryset_mock.filter.assert_any_call(
            bank_account_verification_id="bank-verification-id",
        )

    def test_get_by_payment_method(
        self,
        manager_mock,
        queryset_mock,
    ):
        expected = object()
        queryset_mock.first.return_value = expected

        result = get_bank_account_ownership_verification_by_payment_method(
            "payment-method-id",
        )

        assert result is expected
        queryset_mock.filter.assert_any_call(
            **{
                (
                    "bank_account_verification__bank_account_payment_method"
                    "__payment_method_id"
                ): "payment-method-id"
            }
        )

    def test_get_by_shared_verification(
        self,
        manager_mock,
        queryset_mock,
    ):
        expected = object()
        queryset_mock.first.return_value = expected

        result = (
            get_bank_account_ownership_verification_by_shared_verification(
                "shared-verification-id",
            )
        )

        assert result is expected
        queryset_mock.filter.assert_any_call(
            **{
                (
                    "bank_account_verification__"
                    "payment_method_verification_id"
                ): "shared-verification-id"
            }
        )

    @pytest.mark.parametrize(
        ("selector", "expected_filter"),
        [
            (
                get_confirmed_bank_account_ownership_verifications,
                {
                    "ownership_result": (
                        BankAccountOwnershipVerification.OwnershipResult.CONFIRMED
                    )
                },
            ),
            (
                get_pending_bank_account_ownership_verifications,
                {
                    "ownership_result": (
                        BankAccountOwnershipVerification.OwnershipResult.PENDING
                    )
                },
            ),
            (
                get_final_bank_account_ownership_verifications,
                {
                    "ownership_result__in": (
                        BankAccountOwnershipVerification.FINAL_RESULTS
                    )
                },
            ),
        ],
    )
    def test_result_collection_selectors(
        self,
        manager_mock,
        queryset_mock,
        selector,
        expected_filter,
    ):
        result = selector()

        assert result is queryset_mock
        queryset_mock.filter.assert_any_call(**expected_filter)

    def test_get_current_records_delegates_to_queryset_selector(
        self,
        manager_mock,
        queryset_mock,
    ):
        result = get_current_bank_account_ownership_verifications()

        assert result is queryset_mock
        queryset_mock.filter.assert_any_call(
            ownership_result=(
                BankAccountOwnershipVerification.OwnershipResult.CONFIRMED
            )
        )

    def test_get_expired_records_delegates_to_queryset_selector(
        self,
        manager_mock,
        queryset_mock,
    ):
        result = get_expired_bank_account_ownership_verifications()

        assert result is queryset_mock
        queryset_mock.filter.assert_any_call(
            valid_until__lte=pytest.approx(timezone.now(), abs=timedelta(seconds=2))
        )

    def test_latest_selector_orders_by_creation_and_primary_key(
        self,
        manager_mock,
        queryset_mock,
    ):
        expected = object()
        queryset_mock.first.return_value = expected

        result = get_latest_bank_account_ownership_verification()

        assert result is expected
        queryset_mock.order_by.assert_called_once_with(
            "-created_at",
            "-pk",
        )
        queryset_mock.first.assert_called_once_with()

    def test_latest_selector_applies_relationship_filters(
        self,
        manager_mock,
        queryset_mock,
    ):
        get_latest_bank_account_ownership_verification(
            bank_account_verification_id="bank-verification-id",
        )

        queryset_mock.filter.assert_any_call(
            bank_account_verification_id="bank-verification-id",
        )

    def test_latest_selector_can_filter_by_payment_method(
        self,
        manager_mock,
        queryset_mock,
    ):
        get_latest_bank_account_ownership_verification(
            payment_method_id="payment-method-id",
        )

        queryset_mock.filter.assert_any_call(
            **{
                (
                    "bank_account_verification__bank_account_payment_method"
                    "__payment_method_id"
                ): "payment-method-id"
            }
        )


class TestBankAccountOwnershipVerificationAggregateSelectors:
    def test_count_returns_queryset_count(
        self,
        manager_mock,
        queryset_mock,
    ):
        queryset_mock.count.return_value = 4

        result = count_bank_account_ownership_verifications()

        assert result == 4
        queryset_mock.count.assert_called_once_with()

    def test_count_passes_filters_to_queryset_selector(
        self,
        manager_mock,
        queryset_mock,
    ):
        count_bank_account_ownership_verifications(
            ownership_type="JOINT_OWNER",
            is_pending=True,
        )

        queryset_mock.filter.assert_any_call(
            ownership_type="JOINT_OWNER",
        )
        queryset_mock.filter.assert_any_call(
            ownership_result=(
                BankAccountOwnershipVerification.OwnershipResult.PENDING
            )
        )
        queryset_mock.count.assert_called_once_with()

    def test_exists_returns_true_when_matching_record_exists(
        self,
        manager_mock,
        queryset_mock,
    ):
        queryset_mock.exists.return_value = True

        result = bank_account_ownership_verification_exists()

        assert result is True
        queryset_mock.exists.assert_called_once_with()

    def test_exists_returns_false_when_no_matching_record_exists(
        self,
        manager_mock,
        queryset_mock,
    ):
        queryset_mock.exists.return_value = False

        result = bank_account_ownership_verification_exists()

        assert result is False

    def test_exists_passes_filters_to_queryset_selector(
        self,
        manager_mock,
        queryset_mock,
    ):
        bank_account_ownership_verification_exists(
            ownership_result="CONFIRMED",
            has_evidence=True,
        )

        queryset_mock.filter.assert_any_call(
            ownership_result="CONFIRMED",
        )
        queryset_mock.exclude.assert_any_call(
            evidence_reference="",
        )
        queryset_mock.exists.assert_called_once_with()


class TestSelectorRelatedLoadingOptions:
    def test_convenience_getter_passes_select_related_option(
        self,
        manager_mock,
        queryset_mock,
    ):
        get_bank_account_ownership_verification_by_id(
            "verification-id",
            select_related=False,
        )

        queryset_mock.select_related.assert_not_called()

    def test_collection_getter_passes_select_related_option(
        self,
        manager_mock,
        queryset_mock,
    ):
        result = get_confirmed_bank_account_ownership_verifications(
            select_related=False,
        )

        assert result is queryset_mock
        queryset_mock.select_related.assert_not_called()

    def test_latest_getter_passes_select_related_option(
        self,
        manager_mock,
        queryset_mock,
    ):
        get_latest_bank_account_ownership_verification(
            select_related=False,
        )

        queryset_mock.select_related.assert_not_called()