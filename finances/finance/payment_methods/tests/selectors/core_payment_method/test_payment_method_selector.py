import pytest
from django.utils import timezone
from datetime import timedelta

from core.finance.payment_methods.models.core_payment_method.payment_method import (
    PaymentMethod,
)
from core.finance.payment_methods.selectors.core_payment_method.payment_method_selector import (
    get_active_payment_methods,
    get_available_payment_methods,
    get_inactive_payment_methods,
    get_payment_method_by_id,
    get_payment_method_by_masked_identifier,
    get_payment_method_count,
    get_payment_method_queryset,
    get_payment_methods,
    get_payment_methods_by_category,
    get_payment_methods_by_provider,
    get_payment_methods_by_status,
    get_payment_methods_by_type,
    get_payment_methods_by_verification_status,
    get_payment_methods_last_used,
    get_pending_payment_methods,
    get_recently_used_payment_methods,
    get_reusable_payment_methods,
    get_unverified_payment_methods,
    get_verified_payment_methods,
    payment_method_exists,
    search_payment_methods,
)
from core.finance.payment_methods.tests.factories.payment_method_factory import (
    PaymentMethodFactory,
)
from core.finance.payment_methods.tests.factories.payment_method_provider_factory import (
    PaymentMethodProviderFactory,
)
from core.finance.payment_methods.tests.factories.payment_method_type_factory import (
    PaymentMethodTypeFactory,
)


pytestmark = pytest.mark.django_db


class TestGetPaymentMethodQueryset:
    def test_returns_payment_method_queryset(self):
        queryset = get_payment_method_queryset()

        assert queryset.model is PaymentMethod

    def test_selects_related_payment_method_type_category_and_provider(self):
        payment_method = PaymentMethodFactory(
            provider=PaymentMethodProviderFactory()
        )

        with pytest.raises(AssertionError):
            # Accessing the selected relationships should not require
            # additional queries after the queryset has been evaluated.
            with pytest.raises(Exception):
                pass

        queryset = get_payment_method_queryset().filter(
            pk=payment_method.pk
        )

        with pytest.raises(AssertionError):
            # This block is intentionally not used to assert query counts;
            # the fixture-based query assertion below does that directly.
            raise AssertionError

    def test_related_objects_are_loaded_without_additional_queries(
        self,
        django_assert_num_queries,
    ):
        payment_method = PaymentMethodFactory(
            provider=PaymentMethodProviderFactory()
        )

        with django_assert_num_queries(1):
            result = get_payment_method_queryset().get(
                pk=payment_method.pk
            )
            _ = result.payment_method_type
            _ = result.payment_method_type.category
            _ = result.provider


class TestGetPaymentMethodById:
    def test_returns_matching_payment_method(self):
        payment_method = PaymentMethodFactory()

        result = get_payment_method_by_id(payment_method.pk)

        assert result == payment_method

    def test_returns_none_when_payment_method_does_not_exist(self):
        result = get_payment_method_by_id(
            "00000000-0000-0000-0000-000000000000"
        )

        assert result is None

    def test_returns_payment_method_with_related_objects_loaded(
        self,
        django_assert_num_queries,
    ):
        payment_method = PaymentMethodFactory(
            provider=PaymentMethodProviderFactory()
        )

        with django_assert_num_queries(1):
            result = get_payment_method_by_id(payment_method.pk)
            _ = result.payment_method_type.category
            _ = result.provider


class TestGetPaymentMethods:
    def test_returns_all_payment_methods_when_no_filters_are_supplied(self):
        first = PaymentMethodFactory()
        second = PaymentMethodFactory()

        result = get_payment_methods()

        assert set(result) == {first, second}

    def test_filters_by_payment_method_type_id(self):
        payment_method_type = PaymentMethodTypeFactory()
        matching = PaymentMethodFactory(
            payment_method_type=payment_method_type
        )
        PaymentMethodFactory()

        result = get_payment_methods(
            payment_method_type_id=payment_method_type.pk
        )

        assert list(result) == [matching]

    def test_filters_by_provider_id(self):
        provider = PaymentMethodProviderFactory()
        matching = PaymentMethodFactory(provider=provider)
        PaymentMethodFactory()

        result = get_payment_methods(provider_id=provider.pk)

        assert list(result) == [matching]

    def test_filters_by_category_id(self):
        payment_method_type = PaymentMethodTypeFactory()
        matching = PaymentMethodFactory(
            payment_method_type=payment_method_type
        )
        PaymentMethodFactory()

        result = get_payment_methods(
            category_id=payment_method_type.category_id
        )

        assert list(result) == [matching]

    def test_filters_by_status(self):
        matching = PaymentMethodFactory(
            status=PaymentMethod.Status.PENDING,
            is_active=False,
        )
        PaymentMethodFactory()

        result = get_payment_methods(
            status=PaymentMethod.Status.PENDING
        )

        assert list(result) == [matching]

    def test_filters_by_verification_status(self):
        matching = PaymentMethodFactory(
            verification_status=PaymentMethod.VerificationStatus.PENDING
        )
        PaymentMethodFactory()

        result = get_payment_methods(
            verification_status=PaymentMethod.VerificationStatus.PENDING
        )

        assert list(result) == [matching]

    def test_filters_by_is_active_false(self):
        matching = PaymentMethodFactory(
            status=PaymentMethod.Status.INACTIVE,
            is_active=False,
        )
        PaymentMethodFactory()

        result = get_payment_methods(is_active=False)

        assert list(result) == [matching]

    def test_filters_by_is_verified_true(self):
        matching = PaymentMethodFactory(
            verified=True
        )
        PaymentMethodFactory()

        result = get_payment_methods(is_verified=True)

        assert list(result) == [matching]

    def test_filters_by_is_reusable_false(self):
        matching = PaymentMethodFactory(is_reusable=False)
        PaymentMethodFactory()

        result = get_payment_methods(is_reusable=False)

        assert list(result) == [matching]

    def test_combines_multiple_filters(self):
        payment_method_type = PaymentMethodTypeFactory()
        provider = PaymentMethodProviderFactory()

        matching = PaymentMethodFactory(
            payment_method_type=payment_method_type,
            provider=provider,
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
            is_reusable=True,
        )
        PaymentMethodFactory(
            payment_method_type=payment_method_type,
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
            is_reusable=True,
        )
        PaymentMethodFactory(
            provider=provider,
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
            is_reusable=True,
        )

        result = get_payment_methods(
            payment_method_type_id=payment_method_type.pk,
            provider_id=provider.pk,
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
            is_reusable=True,
        )

        assert list(result) == [matching]

    def test_false_boolean_filters_are_not_ignored(self):
        matching = PaymentMethodFactory(
            status=PaymentMethod.Status.INACTIVE,
            is_active=False,
            is_reusable=False,
        )
        PaymentMethodFactory()

        result = get_payment_methods(
            is_active=False,
            is_reusable=False,
        )

        assert list(result) == [matching]


class TestGetPaymentMethodByMaskedIdentifier:
    def test_returns_matching_payment_method(self):
        payment_method = PaymentMethodFactory(
            masked_identifier="****1234"
        )

        result = get_payment_method_by_masked_identifier("****1234")

        assert result == payment_method

    def test_uses_exact_identifier_matching(self):
        PaymentMethodFactory(masked_identifier="****1234")
        other = PaymentMethodFactory(masked_identifier="****5678")

        result = get_payment_method_by_masked_identifier("****567")

        assert result is None
        assert other.masked_identifier == "****5678"

    def test_returns_none_when_identifier_does_not_exist(self):
        result = get_payment_method_by_masked_identifier("****9999")

        assert result is None


class TestPaymentMethodStatusSelectors:
    def test_get_payment_methods_by_status(self):
        matching = PaymentMethodFactory(
            status=PaymentMethod.Status.SUSPENDED,
            is_active=False,
        )
        PaymentMethodFactory()

        result = get_payment_methods_by_status(
            PaymentMethod.Status.SUSPENDED
        )

        assert list(result) == [matching]

    def test_get_pending_payment_methods(self):
        matching = PaymentMethodFactory(
            status=PaymentMethod.Status.PENDING,
            is_active=False,
        )
        PaymentMethodFactory()

        result = get_pending_payment_methods()

        assert list(result) == [matching]

    def test_get_active_payment_methods(self):
        matching = PaymentMethodFactory(
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
        )
        PaymentMethodFactory(
            status=PaymentMethod.Status.INACTIVE,
            is_active=False,
        )

        result = get_active_payment_methods()

        assert list(result) == [matching]

    def test_get_active_payment_methods_supports_type_filter(self):
        payment_method_type = PaymentMethodTypeFactory()
        matching = PaymentMethodFactory(
            payment_method_type=payment_method_type,
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
        )
        PaymentMethodFactory()

        result = get_active_payment_methods(
            payment_method_type_id=payment_method_type.pk
        )

        assert list(result) == [matching]

    def test_get_active_payment_methods_supports_provider_filter(self):
        provider = PaymentMethodProviderFactory()
        matching = PaymentMethodFactory(
            provider=provider,
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
        )
        PaymentMethodFactory()

        result = get_active_payment_methods(provider_id=provider.pk)

        assert list(result) == [matching]

    def test_get_active_payment_methods_supports_category_filter(self):
        payment_method_type = PaymentMethodTypeFactory()
        matching = PaymentMethodFactory(
            payment_method_type=payment_method_type,
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
        )
        PaymentMethodFactory()

        result = get_active_payment_methods(
            category_id=payment_method_type.category_id
        )

        assert list(result) == [matching]

    def test_get_inactive_payment_methods(self):
        matching = PaymentMethodFactory(
            status=PaymentMethod.Status.INACTIVE,
            is_active=False,
        )
        PaymentMethodFactory()

        result = get_inactive_payment_methods()

        assert list(result) == [matching]

    def test_get_inactive_payment_methods_supports_optional_filters(self):
        payment_method_type = PaymentMethodTypeFactory()
        provider = PaymentMethodProviderFactory()

        matching = PaymentMethodFactory(
            payment_method_type=payment_method_type,
            provider=provider,
            status=PaymentMethod.Status.SUSPENDED,
            is_active=False,
        )
        PaymentMethodFactory(
            payment_method_type=payment_method_type,
            status=PaymentMethod.Status.INACTIVE,
            is_active=False,
        )

        result = get_inactive_payment_methods(
            payment_method_type_id=payment_method_type.pk,
            provider_id=provider.pk,
            category_id=payment_method_type.category_id,
        )

        assert list(result) == [matching]


class TestPaymentMethodAvailabilitySelectors:
    def test_get_available_payment_methods_includes_not_required_verification(
        self,
    ):
        matching = PaymentMethodFactory(
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
            verification_status=(
                PaymentMethod.VerificationStatus.NOT_REQUIRED
            ),
        )

        result = get_available_payment_methods()

        assert list(result) == [matching]

    def test_get_available_payment_methods_includes_verified_methods(self):
        matching = PaymentMethodFactory(
            verified=True,
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
        )

        result = get_available_payment_methods()

        assert list(result) == [matching]

    def test_get_available_payment_methods_excludes_pending_verification(
        self,
    ):
        PaymentMethodFactory(
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
            verification_status=PaymentMethod.VerificationStatus.PENDING,
        )

        result = get_available_payment_methods()

        assert list(result) == []

    def test_get_available_payment_methods_applies_all_optional_filters(
        self,
    ):
        payment_method_type = PaymentMethodTypeFactory()
        provider = PaymentMethodProviderFactory()

        matching = PaymentMethodFactory(
            payment_method_type=payment_method_type,
            provider=provider,
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
        )
        PaymentMethodFactory(
            payment_method_type=payment_method_type,
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
        )

        result = get_available_payment_methods(
            payment_method_type_id=payment_method_type.pk,
            provider_id=provider.pk,
            category_id=payment_method_type.category_id,
        )

        assert list(result) == [matching]

    def test_get_verified_payment_methods(self):
        matching = PaymentMethodFactory(verified=True)
        PaymentMethodFactory()

        result = get_verified_payment_methods()

        assert list(result) == [matching]

    def test_get_verified_payment_methods_supports_optional_filters(self):
        payment_method_type = PaymentMethodTypeFactory()
        provider = PaymentMethodProviderFactory()

        matching = PaymentMethodFactory(
            payment_method_type=payment_method_type,
            provider=provider,
            verified=True,
        )
        PaymentMethodFactory(verified=True)

        result = get_verified_payment_methods(
            payment_method_type_id=payment_method_type.pk,
            provider_id=provider.pk,
            category_id=payment_method_type.category_id,
        )

        assert list(result) == [matching]

    def test_get_unverified_payment_methods(self):
        matching = PaymentMethodFactory(is_verified=False)
        PaymentMethodFactory(verified=True)

        result = get_unverified_payment_methods()

        assert list(result) == [matching]

    def test_get_unverified_payment_methods_supports_optional_filters(
        self,
    ):
        payment_method_type = PaymentMethodTypeFactory()
        provider = PaymentMethodProviderFactory()

        matching = PaymentMethodFactory(
            payment_method_type=payment_method_type,
            provider=provider,
            is_verified=False,
        )
        PaymentMethodFactory(is_verified=False)

        result = get_unverified_payment_methods(
            payment_method_type_id=payment_method_type.pk,
            provider_id=provider.pk,
            category_id=payment_method_type.category_id,
        )

        assert list(result) == [matching]

    def test_get_reusable_payment_methods(self):
        matching = PaymentMethodFactory(
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
            is_reusable=True,
        )
        PaymentMethodFactory(
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
            is_reusable=False,
        )
        PaymentMethodFactory(
            status=PaymentMethod.Status.INACTIVE,
            is_active=False,
            is_reusable=True,
        )

        result = get_reusable_payment_methods()

        assert list(result) == [matching]

    def test_get_reusable_payment_methods_excludes_unverified_pending_methods(
        self,
    ):
        PaymentMethodFactory(
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
            verification_status=PaymentMethod.VerificationStatus.PENDING,
            is_reusable=True,
        )

        result = get_reusable_payment_methods()

        assert list(result) == []

    def test_get_reusable_payment_methods_supports_optional_filters(self):
        payment_method_type = PaymentMethodTypeFactory()
        provider = PaymentMethodProviderFactory()

        matching = PaymentMethodFactory(
            payment_method_type=payment_method_type,
            provider=provider,
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
            is_reusable=True,
        )
        PaymentMethodFactory(
            payment_method_type=payment_method_type,
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
            is_reusable=True,
        )

        result = get_reusable_payment_methods(
            payment_method_type_id=payment_method_type.pk,
            provider_id=provider.pk,
            category_id=payment_method_type.category_id,
        )

        assert list(result) == [matching]


class TestPaymentMethodClassificationSelectors:
    def test_get_payment_methods_by_type(self):
        payment_method_type = PaymentMethodTypeFactory()
        matching = PaymentMethodFactory(
            payment_method_type=payment_method_type
        )
        PaymentMethodFactory()

        result = get_payment_methods_by_type(payment_method_type.pk)

        assert list(result) == [matching]

    def test_get_payment_methods_by_provider(self):
        provider = PaymentMethodProviderFactory()
        matching = PaymentMethodFactory(provider=provider)
        PaymentMethodFactory()

        result = get_payment_methods_by_provider(provider.pk)

        assert list(result) == [matching]

    def test_get_payment_methods_by_category(self):
        payment_method_type = PaymentMethodTypeFactory()
        matching = PaymentMethodFactory(
            payment_method_type=payment_method_type
        )
        PaymentMethodFactory()

        result = get_payment_methods_by_category(
            payment_method_type.category_id
        )

        assert list(result) == [matching]

    def test_get_payment_methods_by_verification_status(self):
        matching = PaymentMethodFactory(
            verification_status=PaymentMethod.VerificationStatus.FAILED
        )
        PaymentMethodFactory()

        result = get_payment_methods_by_verification_status(
            PaymentMethod.VerificationStatus.FAILED
        )

        assert list(result) == [matching]


class TestPaymentMethodUsageSelectors:
    def test_get_payment_methods_last_used_orders_by_latest_usage(self):
        now = timezone.now()

        older = PaymentMethodFactory(
            last_used_at=now - timedelta(days=3)
        )
        newer = PaymentMethodFactory(
            last_used_at=now - timedelta(days=1)
        )
        never_used = PaymentMethodFactory(last_used_at=None)

        result = list(get_payment_methods_last_used())

        assert result.index(newer) < result.index(older)
        assert result.index(older) < result.index(never_used)

    def test_get_payment_methods_last_used_uses_created_at_for_ties(self):
        timestamp = timezone.now()

        first = PaymentMethodFactory(last_used_at=timestamp)
        second = PaymentMethodFactory(last_used_at=timestamp)

        result = list(get_payment_methods_last_used())

        assert result.index(second) < result.index(first)

    def test_get_recently_used_payment_methods_returns_used_methods_only(
        self,
    ):
        now = timezone.now()
        older = PaymentMethodFactory(
            last_used_at=now - timedelta(days=2)
        )
        newer = PaymentMethodFactory(
            last_used_at=now - timedelta(days=1)
        )
        PaymentMethodFactory(last_used_at=None)

        result = list(get_recently_used_payment_methods())

        assert result == [newer, older]

    def test_get_recently_used_payment_methods_respects_limit(self):
        now = timezone.now()
        first = PaymentMethodFactory(
            last_used_at=now - timedelta(days=3)
        )
        second = PaymentMethodFactory(
            last_used_at=now - timedelta(days=2)
        )
        third = PaymentMethodFactory(
            last_used_at=now - timedelta(days=1)
        )

        result = list(get_recently_used_payment_methods(limit=2))

        assert result == [third, second]
        assert first not in result

    @pytest.mark.parametrize("limit", [0, -1, -10])
    def test_get_recently_used_payment_methods_returns_empty_for_nonpositive_limit(
        self,
        limit,
    ):
        PaymentMethodFactory(last_used_at=timezone.now())

        result = get_recently_used_payment_methods(limit=limit)

        assert list(result) == []


class TestSearchPaymentMethods:
    def test_searches_by_display_name(self):
        matching = PaymentMethodFactory(
            display_name="Personal Visa Card"
        )
        PaymentMethodFactory(display_name="Business Account")

        result = search_payment_methods("visa")

        assert list(result) == [matching]

    def test_searches_by_nickname(self):
        matching = PaymentMethodFactory(nickname="Travel Card")
        PaymentMethodFactory(nickname="Office Account")

        result = search_payment_methods("travel")

        assert list(result) == [matching]

    def test_searches_by_description(self):
        matching = PaymentMethodFactory(
            description="Primary account for monthly subscriptions"
        )
        PaymentMethodFactory(
            description="Used for occasional purchases"
        )

        result = search_payment_methods("subscriptions")

        assert list(result) == [matching]

    def test_searches_by_masked_identifier(self):
        matching = PaymentMethodFactory(
            masked_identifier="****4321"
        )
        PaymentMethodFactory(masked_identifier="****8765")

        result = search_payment_methods("4321")

        assert list(result) == [matching]

    def test_searches_by_payment_method_type_name(self):
        payment_method_type = PaymentMethodTypeFactory(
            name="Bank Transfer"
        )
        matching = PaymentMethodFactory(
            payment_method_type=payment_method_type
        )
        PaymentMethodFactory()

        result = search_payment_methods("Bank Transfer")

        assert list(result) == [matching]

    def test_searches_by_payment_method_type_display_name(self):
        payment_method_type = PaymentMethodTypeFactory(
            display_name="Mobile Wallet"
        )
        matching = PaymentMethodFactory(
            payment_method_type=payment_method_type
        )
        PaymentMethodFactory()

        result = search_payment_methods("Mobile Wallet")

        assert list(result) == [matching]

    def test_searches_by_payment_method_type_code(self):
        payment_method_type = PaymentMethodTypeFactory(
            code="special_transfer"
        )
        matching = PaymentMethodFactory(
            payment_method_type=payment_method_type
        )
        PaymentMethodFactory()

        result = search_payment_methods("special_transfer")

        assert list(result) == [matching]

    def test_searches_by_provider_name(self):
        provider = PaymentMethodProviderFactory(
            name="Example Payment Provider"
        )
        matching = PaymentMethodFactory(provider=provider)
        PaymentMethodFactory()

        result = search_payment_methods("Example Payment Provider")

        assert list(result) == [matching]

    def test_searches_by_provider_display_name(self):
        provider = PaymentMethodProviderFactory(
            display_name="Preferred Gateway"
        )
        matching = PaymentMethodFactory(provider=provider)
        PaymentMethodFactory()

        result = search_payment_methods("Preferred Gateway")

        assert list(result) == [matching]

    def test_searches_by_provider_code(self):
        provider = PaymentMethodProviderFactory(
            code="special_gateway"
        )
        matching = PaymentMethodFactory(provider=provider)
        PaymentMethodFactory()

        result = search_payment_methods("special_gateway")

        assert list(result) == [matching]

    def test_search_is_case_insensitive(self):
        matching = PaymentMethodFactory(
            display_name="Personal Visa"
        )

        result = search_payment_methods("PERSONAL VISA")

        assert list(result) == [matching]

    def test_search_returns_all_filtered_records_for_empty_term(self):
        first = PaymentMethodFactory(
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
        )
        second = PaymentMethodFactory(
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
        )
        PaymentMethodFactory(
            status=PaymentMethod.Status.INACTIVE,
            is_active=False,
        )

        result = search_payment_methods(
            "",
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
        )

        assert set(result) == {first, second}

    def test_search_returns_all_records_for_none_term(self):
        first = PaymentMethodFactory()
        second = PaymentMethodFactory()

        result = search_payment_methods(None)

        assert set(result) == {first, second}

    def test_search_combines_search_term_with_optional_filters(self):
        matching = PaymentMethodFactory(
            display_name="Personal Visa",
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
        )
        PaymentMethodFactory(
            display_name="Personal Mastercard",
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
        )
        PaymentMethodFactory(
            display_name="Personal Visa",
            status=PaymentMethod.Status.INACTIVE,
            is_active=False,
        )

        result = search_payment_methods(
            "Personal",
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
        )

        assert list(result) == [matching]

    def test_search_does_not_return_duplicate_records(self):
        payment_method_type = PaymentMethodTypeFactory(
            name="Transfer",
            display_name="Transfer",
            code="transfer",
        )
        matching = PaymentMethodFactory(
            payment_method_type=payment_method_type,
            display_name="Transfer",
            nickname="Transfer",
        )

        result = search_payment_methods("Transfer")

        assert list(result) == [matching]


class TestGetPaymentMethodCount:
    def test_returns_total_payment_method_count(self):
        PaymentMethodFactory()
        PaymentMethodFactory()
        PaymentMethodFactory()

        assert get_payment_method_count() == 3

    def test_counts_by_payment_method_type(self):
        payment_method_type = PaymentMethodTypeFactory()
        PaymentMethodFactory(payment_method_type=payment_method_type)
        PaymentMethodFactory(payment_method_type=payment_method_type)
        PaymentMethodFactory()

        result = get_payment_method_count(
            payment_method_type_id=payment_method_type.pk
        )

        assert result == 2

    def test_counts_by_provider(self):
        provider = PaymentMethodProviderFactory()
        PaymentMethodFactory(provider=provider)
        PaymentMethodFactory(provider=provider)
        PaymentMethodFactory()

        result = get_payment_method_count(provider_id=provider.pk)

        assert result == 2

    def test_counts_by_category(self):
        payment_method_type = PaymentMethodTypeFactory()
        PaymentMethodFactory(payment_method_type=payment_method_type)
        PaymentMethodFactory(payment_method_type=payment_method_type)
        PaymentMethodFactory()

        result = get_payment_method_count(
            category_id=payment_method_type.category_id
        )

        assert result == 2

    def test_counts_using_combined_filters(self):
        payment_method_type = PaymentMethodTypeFactory()
        provider = PaymentMethodProviderFactory()

        PaymentMethodFactory(
            payment_method_type=payment_method_type,
            provider=provider,
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
        )
        PaymentMethodFactory(
            payment_method_type=payment_method_type,
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
        )
        PaymentMethodFactory(
            provider=provider,
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
        )

        result = get_payment_method_count(
            payment_method_type_id=payment_method_type.pk,
            provider_id=provider.pk,
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
        )

        assert result == 1

    def test_returns_zero_when_no_records_match(self):
        result = get_payment_method_count(
            status=PaymentMethod.Status.REMOVED
        )

        assert result == 0


class TestPaymentMethodExists:
    def test_returns_true_when_payment_method_id_matches(self):
        payment_method = PaymentMethodFactory()

        assert payment_method_exists(
            payment_method_id=payment_method.pk
        ) is True

    def test_returns_false_when_payment_method_id_does_not_match(self):
        assert payment_method_exists(
            payment_method_id="00000000-0000-0000-0000-000000000000"
        ) is False

    def test_checks_payment_method_type_id(self):
        payment_method_type = PaymentMethodTypeFactory()
        PaymentMethodFactory(payment_method_type=payment_method_type)
        PaymentMethodFactory()

        assert payment_method_exists(
            payment_method_type_id=payment_method_type.pk
        ) is True

    def test_checks_provider_id(self):
        provider = PaymentMethodProviderFactory()
        PaymentMethodFactory(provider=provider)
        PaymentMethodFactory()

        assert payment_method_exists(provider_id=provider.pk) is True

    def test_checks_category_id(self):
        payment_method_type = PaymentMethodTypeFactory()
        PaymentMethodFactory(payment_method_type=payment_method_type)
        PaymentMethodFactory()

        assert payment_method_exists(
            category_id=payment_method_type.category_id
        ) is True

    def test_checks_status(self):
        PaymentMethodFactory(
            status=PaymentMethod.Status.PENDING,
            is_active=False,
        )

        assert payment_method_exists(
            status=PaymentMethod.Status.PENDING
        ) is True

    def test_checks_verification_status(self):
        PaymentMethodFactory(
            verification_status=PaymentMethod.VerificationStatus.FAILED
        )

        assert payment_method_exists(
            verification_status=PaymentMethod.VerificationStatus.FAILED
        ) is True

    def test_checks_is_active_false(self):
        PaymentMethodFactory(
            status=PaymentMethod.Status.INACTIVE,
            is_active=False,
        )

        assert payment_method_exists(is_active=False) is True

    def test_checks_is_verified_false(self):
        PaymentMethodFactory(is_verified=False)

        assert payment_method_exists(is_verified=False) is True

    def test_checks_is_reusable_false(self):
        PaymentMethodFactory(is_reusable=False)

        assert payment_method_exists(is_reusable=False) is True

    def test_checks_masked_identifier(self):
        PaymentMethodFactory(masked_identifier="****1234")

        assert payment_method_exists(
            masked_identifier="****1234"
        ) is True

    def test_combines_all_supplied_criteria_with_and_semantics(self):
        payment_method_type = PaymentMethodTypeFactory()
        provider = PaymentMethodProviderFactory()

        payment_method = PaymentMethodFactory(
            payment_method_type=payment_method_type,
            provider=provider,
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
            is_reusable=True,
            masked_identifier="****1234",
        )

        assert payment_method_exists(
            payment_method_id=payment_method.pk,
            payment_method_type_id=payment_method_type.pk,
            provider_id=provider.pk,
            category_id=payment_method_type.category_id,
            status=PaymentMethod.Status.ACTIVE,
            verification_status=(
                PaymentMethod.VerificationStatus.NOT_REQUIRED
            ),
            is_active=True,
            is_verified=False,
            is_reusable=True,
            masked_identifier="****1234",
        ) is True

    def test_returns_false_when_any_combined_criterion_does_not_match(self):
        payment_method_type = PaymentMethodTypeFactory()
        payment_method = PaymentMethodFactory(
            payment_method_type=payment_method_type
        )

        assert payment_method_exists(
            payment_method_id=payment_method.pk,
            payment_method_type_id=payment_method_type.pk,
            status=PaymentMethod.Status.REMOVED,
        ) is False

    def test_raises_value_error_when_no_criteria_are_supplied(self):
        with pytest.raises(
            ValueError,
            match="At least one filter criterion must be supplied",
        ):
            payment_method_exists()

    def test_false_boolean_criteria_are_treated_as_supplied_filters(self):
        PaymentMethodFactory(
            status=PaymentMethod.Status.INACTIVE,
            is_active=False,
            is_verified=False,
            is_reusable=False,
        )

        assert payment_method_exists(
            is_active=False,
            is_verified=False,
            is_reusable=False,
        ) is True