Pythonimport pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from core.finance.payment_methods.models.alternative_payment_methods.alternative_payment_method_details import (
    AlternativePaymentMethodDetails,
)
from core.finance.payment_methods.selectors.alternative_payment_methods.alternative_payment_method_details_selector import (
    AlternativePaymentMethodDetailsSelector,
)
from core.finance.payment_methods.tests.factories.alternative_payment_method_details_factory import (
    AlternativePaymentMethodDetailsFactory,
    PaymentMethodFactory,
)


pytestmark = pytest.mark.django_db


class TestAlternativePaymentMethodDetailsSelector:
    """Tests for AlternativePaymentMethodDetailsSelector."""

    def test_get_queryset_returns_queryset(self):
        queryset = AlternativePaymentMethodDetailsSelector.get_queryset()

        assert hasattr(queryset, "filter")
        assert queryset.model is AlternativePaymentMethodDetails

    def test_get_queryset_returns_all_records(self):
        first = AlternativePaymentMethodDetailsFactory()
        second = AlternativePaymentMethodDetailsFactory()

        results = AlternativePaymentMethodDetailsSelector.get_queryset()

        assert set(results) == {first, second}

    def test_get_queryset_selects_related_payment_method(self):
        details = AlternativePaymentMethodDetailsFactory()

        queryset = AlternativePaymentMethodDetailsSelector.get_queryset()

        with CaptureQueriesContext(connection) as queries:
            result = queryset.get(pk=details.pk)
            payment_method = result.payment_method
            payment_method.payment_method_type
            payment_method.provider

        assert len(queries) == 1

    def test_get_by_id_returns_matching_record(self):
        details = AlternativePaymentMethodDetailsFactory()
        AlternativePaymentMethodDetailsFactory()

        result = AlternativePaymentMethodDetailsSelector.get_by_id(
            details.pk
        ).get()

        assert result == details

    def test_get_by_id_returns_empty_queryset_for_unknown_id(self):
        result = AlternativePaymentMethodDetailsSelector.get_by_id(
            "00000000-0000-0000-0000-000000000000"
        )

        assert not result.exists()

    def test_get_by_payment_method_id_returns_matching_record(self):
        details = AlternativePaymentMethodDetailsFactory()

        result = (
            AlternativePaymentMethodDetailsSelector
            .get_by_payment_method_id(details.payment_method_id)
            .get()
        )

        assert result == details

    def test_get_by_payment_method_accepts_payment_method_instance(self):
        details = AlternativePaymentMethodDetailsFactory()

        result = (
            AlternativePaymentMethodDetailsSelector
            .get_by_payment_method(details.payment_method)
            .get()
        )

        assert result == details

    def test_get_by_payment_method_accepts_payment_method_id(self):
        details = AlternativePaymentMethodDetailsFactory()

        result = (
            AlternativePaymentMethodDetailsSelector
            .get_by_payment_method(details.payment_method_id)
            .get()
        )

        assert result == details

    def test_filter_by_customer_action_type(self):
        redirect = AlternativePaymentMethodDetailsFactory(
            customer_action_type=(
                AlternativePaymentMethodDetails.CustomerActionType.REDIRECT
            ),
            requires_customer_action=True,
        )
        AlternativePaymentMethodDetailsFactory(
            customer_action_type=(
                AlternativePaymentMethodDetails.CustomerActionType.USSD
            ),
            requires_customer_action=True,
        )

        results = (
            AlternativePaymentMethodDetailsSelector
            .filter_by_customer_action_type(
                AlternativePaymentMethodDetails.CustomerActionType.REDIRECT
            )
        )

        assert list(results) == [redirect]

    def test_filter_requiring_customer_action(self):
        requiring_action = AlternativePaymentMethodDetailsFactory(
            customer_action_type=(
                AlternativePaymentMethodDetails.CustomerActionType.REDIRECT
            ),
            requires_customer_action=True,
        )
        AlternativePaymentMethodDetailsFactory()

        results = (
            AlternativePaymentMethodDetailsSelector
            .filter_requiring_customer_action()
        )

        assert list(results) == [requiring_action]

    def test_filter_without_customer_action(self):
        without_action = AlternativePaymentMethodDetailsFactory()
        AlternativePaymentMethodDetailsFactory(
            customer_action_type=(
                AlternativePaymentMethodDetails.CustomerActionType.REDIRECT
            ),
            requires_customer_action=True,
        )

        results = (
            AlternativePaymentMethodDetailsSelector
            .filter_without_customer_action()
        )

        assert list(results) == [without_action]

    def test_filter_by_country_normalizes_country_code(self):
        details = AlternativePaymentMethodDetailsFactory(
            country_code="NG"
        )
        AlternativePaymentMethodDetailsFactory(country_code="US")

        results = AlternativePaymentMethodDetailsSelector.filter_by_country(
            " ng "
        )

        assert list(results) == [details]

    def test_filter_by_country_returns_empty_for_empty_code(self):
        AlternativePaymentMethodDetailsFactory(country_code="NG")

        results = AlternativePaymentMethodDetailsSelector.filter_by_country(
            ""
        )

        assert not results.exists()

    def test_filter_by_currency_normalizes_currency_code(self):
        details = AlternativePaymentMethodDetailsFactory(
            currency_code="NGN"
        )
        AlternativePaymentMethodDetailsFactory(currency_code="USD")

        results = (
            AlternativePaymentMethodDetailsSelector.filter_by_currency(
                " ngn "
            )
        )

        assert list(results) == [details]

    def test_filter_by_currency_returns_empty_for_empty_code(self):
        AlternativePaymentMethodDetailsFactory(currency_code="NGN")

        results = (
            AlternativePaymentMethodDetailsSelector.filter_by_currency("")
        )

        assert not results.exists()

    def test_filter_by_country_and_currency(self):
        matching = AlternativePaymentMethodDetailsFactory(
            country_code="NG",
            currency_code="NGN",
        )
        AlternativePaymentMethodDetailsFactory(
            country_code="NG",
            currency_code="USD",
        )
        AlternativePaymentMethodDetailsFactory(
            country_code="US",
            currency_code="NGN",
        )

        results = (
            AlternativePaymentMethodDetailsSelector
            .filter_by_country_and_currency("ng", "ngn")
        )

        assert list(results) == [matching]

    @pytest.mark.parametrize(
        ("country_code", "currency_code"),
        [
            ("", "NGN"),
            ("NG", ""),
            ("", ""),
        ],
    )
    def test_filter_by_country_and_currency_returns_empty_when_code_missing(
        self,
        country_code,
        currency_code,
    ):
        AlternativePaymentMethodDetailsFactory(
            country_code="NG",
            currency_code="NGN",
        )

        results = (
            AlternativePaymentMethodDetailsSelector
            .filter_by_country_and_currency(
                country_code,
                currency_code,
            )
        )

        assert not results.exists()

    def test_filter_by_payment_method_status(self):
        matching = AlternativePaymentMethodDetailsFactory(
            payment_method__status="PENDING",
            payment_method__is_active=False,
        )
        AlternativePaymentMethodDetailsFactory(
            payment_method__status="INACTIVE",
            payment_method__is_active=False,
        )

        results = (
            AlternativePaymentMethodDetailsSelector
            .filter_by_payment_method_status("PENDING")
        )

        assert list(results) == [matching]

    def test_filter_by_payment_method_type_accepts_instance(self):
        details = AlternativePaymentMethodDetailsFactory()
        payment_method_type = details.payment_method.payment_method_type

        results = (
            AlternativePaymentMethodDetailsSelector
            .filter_by_payment_method_type(payment_method_type)
        )

        assert details in results

    def test_filter_by_payment_method_type_accepts_id(self):
        details = AlternativePaymentMethodDetailsFactory()
        payment_method_type_id = (
            details.payment_method.payment_method_type_id
        )

        results = (
            AlternativePaymentMethodDetailsSelector
            .filter_by_payment_method_type(payment_method_type_id)
        )

        assert details in results

    def test_filter_by_provider_accepts_none(self):
        details = AlternativePaymentMethodDetailsFactory(
            payment_method__provider=None
        )

        results = AlternativePaymentMethodDetailsSelector.filter_by_provider(
            None
        )

        assert details in results

    def test_filter_available_payment_methods(self):
        available = AlternativePaymentMethodDetailsFactory(
            payment_method__status="ACTIVE",
            payment_method__is_active=True,
            payment_method__verification_status="NOT_REQUIRED",
        )
        AlternativePaymentMethodDetailsFactory(
            payment_method__status="PENDING",
            payment_method__is_active=False,
            payment_method__verification_status="NOT_REQUIRED",
        )
        AlternativePaymentMethodDetailsFactory(
            payment_method__status="ACTIVE",
            payment_method__is_active=True,
            payment_method__verification_status="FAILED",
        )
        AlternativePaymentMethodDetailsFactory(
            payment_method__status="INACTIVE",
            payment_method__is_active=False,
            payment_method__verification_status="VERIFIED",
        )

        results = (
            AlternativePaymentMethodDetailsSelector
            .filter_available_payment_methods()
        )

        assert list(results) == [available]

    def test_filter_available_payment_methods_includes_verified_methods(
        self,
    ):
        verified = AlternativePaymentMethodDetailsFactory(
            payment_method__status="ACTIVE",
            payment_method__is_active=True,
            payment_method__verification_status="VERIFIED",
            payment_method__is_verified=True,
        )

        results = (
            AlternativePaymentMethodDetailsSelector
            .filter_available_payment_methods()
        )

        assert list(results) == [verified]

    def test_filter_available_payment_methods_requiring_action(self):
        available_requiring_action = (
            AlternativePaymentMethodDetailsFactory(
                customer_action_type=(
                    AlternativePaymentMethodDetails.CustomerActionType.REDIRECT
                ),
                requires_customer_action=True,
                payment_method__status="ACTIVE",
                payment_method__is_active=True,
                payment_method__verification_status="NOT_REQUIRED",
            )
        )
        AlternativePaymentMethodDetailsFactory(
            customer_action_type=(
                AlternativePaymentMethodDetails.CustomerActionType.REDIRECT
            ),
            requires_customer_action=True,
            payment_method__status="PENDING",
            payment_method__is_active=False,
        )
        AlternativePaymentMethodDetailsFactory(
            payment_method__status="ACTIVE",
            payment_method__is_active=True,
            payment_method__verification_status="NOT_REQUIRED",
        )

        results = (
            AlternativePaymentMethodDetailsSelector
            .filter_available_payment_methods_requiring_action()
        )

        assert list(results) == [available_requiring_action]

    def test_filter_available_by_country(self):
        available = AlternativePaymentMethodDetailsFactory(
            country_code="NG",
            payment_method__status="ACTIVE",
            payment_method__is_active=True,
            payment_method__verification_status="NOT_REQUIRED",
        )
        AlternativePaymentMethodDetailsFactory(
            country_code="US",
            payment_method__status="ACTIVE",
            payment_method__is_active=True,
            payment_method__verification_status="NOT_REQUIRED",
        )
        AlternativePaymentMethodDetailsFactory(
            country_code="NG",
            payment_method__status="PENDING",
            payment_method__is_active=False,
        )

        results = (
            AlternativePaymentMethodDetailsSelector
            .filter_available_by_country("ng")
        )

        assert list(results) == [available]

    def test_filter_available_by_country_returns_empty_for_empty_code(
        self,
    ):
        AlternativePaymentMethodDetailsFactory(
            country_code="NG",
            payment_method__status="ACTIVE",
            payment_method__is_active=True,
            payment_method__verification_status="NOT_REQUIRED",
        )

        results = (
            AlternativePaymentMethodDetailsSelector
            .filter_available_by_country("")
        )

        assert not results.exists()

    def test_filter_available_by_currency(self):
        available = AlternativePaymentMethodDetailsFactory(
            currency_code="NGN",
            payment_method__status="ACTIVE",
            payment_method__is_active=True,
            payment_method__verification_status="NOT_REQUIRED",
        )
        AlternativePaymentMethodDetailsFactory(
            currency_code="USD",
            payment_method__status="ACTIVE",
            payment_method__is_active=True,
            payment_method__verification_status="NOT_REQUIRED",
        )
        AlternativePaymentMethodDetailsFactory(
            currency_code="NGN",
            payment_method__status="PENDING",
            payment_method__is_active=False,
        )

        results = (
            AlternativePaymentMethodDetailsSelector
            .filter_available_by_currency("ngn")
        )

        assert list(results) == [available]

    def test_filter_available_by_currency_returns_empty_for_empty_code(
        self,
    ):
        AlternativePaymentMethodDetailsFactory(
            currency_code="NGN",
            payment_method__status="ACTIVE",
            payment_method__is_active=True,
            payment_method__verification_status="NOT_REQUIRED",
        )

        results = (
            AlternativePaymentMethodDetailsSelector
            .filter_available_by_currency("")
        )

        assert not results.exists()

    @pytest.mark.parametrize(
        "search_field",
        [
            "customer_action_label",
            "customer_action_instructions",
        ],
    )
    def test_search_matches_customer_action_fields(self, search_field):
        matching = AlternativePaymentMethodDetailsFactory(
            customer_action_type=(
                AlternativePaymentMethodDetails.CustomerActionType.REDIRECT
            ),
            requires_customer_action=True,
            customer_action_label="Continue to secure checkout",
            customer_action_instructions=(
                "Complete the redirect to authorize this payment."
            ),
        )
        AlternativePaymentMethodDetailsFactory()

        search_term = (
            "secure"
            if search_field == "customer_action_label"
            else "authorize"
        )

        results = AlternativePaymentMethodDetailsSelector.search(
            search_term
        )

        assert matching in results

    @pytest.mark.parametrize(
        "payment_method_field",
        [
            "display_name",
            "nickname",
            "masked_identifier",
        ],
    )
    def test_search_matches_related_payment_method_fields(
        self,
        payment_method_field,
    ):
        payment_method = PaymentMethodFactory(
            **{payment_method_field: "Distinctive Searchable Value"}
        )
        matching = AlternativePaymentMethodDetailsFactory(
            payment_method=payment_method
        )
        AlternativePaymentMethodDetailsFactory()

        results = AlternativePaymentMethodDetailsSelector.search(
            "Distinctive Searchable"
        )

        assert matching in results

    def test_search_is_case_insensitive(self):
        matching = AlternativePaymentMethodDetailsFactory(
            customer_action_label="Proceed To Checkout"
        )

        results = AlternativePaymentMethodDetailsSelector.search(
            "proceed to checkout"
        )

        assert matching in results

    @pytest.mark.parametrize("search_term", ["", " ", None])
    def test_search_returns_empty_for_blank_search_term(self, search_term):
        AlternativePaymentMethodDetailsFactory()

        results = AlternativePaymentMethodDetailsSelector.search(
            search_term
        )

        assert not results.exists()

    def test_search_does_not_return_duplicate_records(self):
        matching = AlternativePaymentMethodDetailsFactory(
            customer_action_type=(
                AlternativePaymentMethodDetails.CustomerActionType.REDIRECT
            ),
            requires_customer_action=True,
            customer_action_label="Checkout",
            customer_action_instructions="Complete checkout",
            payment_method__display_name="Checkout payment",
        )

        results = AlternativePaymentMethodDetailsSelector.search(
            "checkout"
        )

        assert list(results) == [matching]

    def test_get_with_customer_action_delegates_to_action_filter(self):
        requiring_action = AlternativePaymentMethodDetailsFactory(
            customer_action_type=(
                AlternativePaymentMethodDetails.CustomerActionType.USSD
            ),
            requires_customer_action=True,
        )
        AlternativePaymentMethodDetailsFactory()

        results = (
            AlternativePaymentMethodDetailsSelector.get_with_customer_action()
        )

        assert list(results) == [requiring_action]

    def test_get_recent_returns_records_in_descending_creation_order(self):
        older = AlternativePaymentMethodDetailsFactory()
        newer = AlternativePaymentMethodDetailsFactory()

        AlternativePaymentMethodDetails.objects.filter(
            pk=older.pk
        ).update(created_at="2025-01-01T00:00:00Z")
        AlternativePaymentMethodDetails.objects.filter(
            pk=newer.pk
        ).update(created_at="2025-01-02T00:00:00Z")

        results = list(
            AlternativePaymentMethodDetailsSelector.get_recent()
        )

        assert results[0] == newer
        assert results[1] == older

    def test_get_recent_respects_limit(self):
        records = [
            AlternativePaymentMethodDetailsFactory()
            for _ in range(4)
        ]

        results = AlternativePaymentMethodDetailsSelector.get_recent(
            limit=2
        )

        assert len(results) == 2
        assert set(results).issubset(set(records))

    @pytest.mark.parametrize("limit", [0, -1, -10])
    def test_get_recent_returns_empty_for_non_positive_limit(self, limit):
        AlternativePaymentMethodDetailsFactory()

        results = AlternativePaymentMethodDetailsSelector.get_recent(
            limit=limit
        )

        assert not results.exists()

    def test_get_for_payment_methods(self):
        first = AlternativePaymentMethodDetailsFactory()
        second = AlternativePaymentMethodDetailsFactory()
        AlternativePaymentMethodDetailsFactory()

        results = (
            AlternativePaymentMethodDetailsSelector.get_for_payment_methods(
                [
                    first.payment_method_id,
                    second.payment_method_id,
                ]
            )
        )

        assert set(results) == {first, second}

    def test_get_for_payment_methods_returns_empty_for_empty_collection(
        self,
    ):
        AlternativePaymentMethodDetailsFactory()

        results = (
            AlternativePaymentMethodDetailsSelector.get_for_payment_methods(
                []
            )
        )

        assert not results.exists()

    def test_get_for_payment_method_types(self):
        first = AlternativePaymentMethodDetailsFactory()
        second = AlternativePaymentMethodDetailsFactory()
        third = AlternativePaymentMethodDetailsFactory()

        selected_type_ids = [
            first.payment_method.payment_method_type_id,
            second.payment_method.payment_method_type_id,
        ]

        results = (
            AlternativePaymentMethodDetailsSelector
            .get_for_payment_method_types(selected_type_ids)
        )

        assert first in results
        assert second in results
        assert third not in results

    def test_get_for_payment_method_types_returns_empty_for_empty_collection(
        self,
    ):
        AlternativePaymentMethodDetailsFactory()

        results = (
            AlternativePaymentMethodDetailsSelector
            .get_for_payment_method_types([])
        )

        assert not results.exists()

    def test_get_for_providers_returns_records_for_provider_ids(self):
        details = AlternativePaymentMethodDetailsFactory(
            payment_method__provider=None
        )

        results = (
            AlternativePaymentMethodDetailsSelector.get_for_providers(
                [None]
            )
        )

        assert details in results

    def test_get_for_providers_returns_empty_for_empty_collection(self):
        AlternativePaymentMethodDetailsFactory()

        results = (
            AlternativePaymentMethodDetailsSelector.get_for_providers([])
        )

        assert not results.exists()

    def test_get_by_metadata_value(self):
        matching = AlternativePaymentMethodDetailsFactory(
            metadata={
                "flow": "redirect",
                "supports_refund": True,
            }
        )
        AlternativePaymentMethodDetailsFactory(
            metadata={
                "flow": "ussd",
                "supports_refund": False,
            }
        )

        results = (
            AlternativePaymentMethodDetailsSelector
            .get_by_metadata_value("flow", "redirect")
        )

        assert list(results) == [matching]

    def test_get_by_metadata_value_supports_boolean_values(self):
        matching = AlternativePaymentMethodDetailsFactory(
            metadata={"supports_refund": True}
        )
        AlternativePaymentMethodDetailsFactory(
            metadata={"supports_refund": False}
        )

        results = (
            AlternativePaymentMethodDetailsSelector
            .get_by_metadata_value("supports_refund", True)
        )

        assert list(results) == [matching]

    def test_get_by_metadata_value_returns_empty_for_empty_key(self):
        AlternativePaymentMethodDetailsFactory(
            metadata={"flow": "redirect"}
        )

        results = (
            AlternativePaymentMethodDetailsSelector
            .get_by_metadata_value("", "redirect")
        )

        assert not results.exists()

    def test_get_by_metadata_key(self):
        matching = AlternativePaymentMethodDetailsFactory(
            metadata={"flow": "redirect"}
        )
        AlternativePaymentMethodDetailsFactory(
            metadata={"supports_refund": True}
        )

        results = (
            AlternativePaymentMethodDetailsSelector
            .get_by_metadata_key("flow")
        )

        assert list(results) == [matching]

    def test_get_by_metadata_key_returns_empty_for_missing_key(self):
        AlternativePaymentMethodDetailsFactory(
            metadata={"flow": "redirect"}
        )

        results = (
            AlternativePaymentMethodDetailsSelector
            .get_by_metadata_key("missing_key")
        )

        assert not results.exists()

    def test_get_by_metadata_key_returns_empty_for_empty_key(self):
        AlternativePaymentMethodDetailsFactory(
            metadata={"flow": "redirect"}
        )

        results = (
            AlternativePaymentMethodDetailsSelector.get_by_metadata_key("")
        )

        assert not results.exists()

    def test_get_distinct_country_codes_excludes_blank_values(self):
        AlternativePaymentMethodDetailsFactory(country_code="NG")
        AlternativePaymentMethodDetailsFactory(country_code="US")
        AlternativePaymentMethodDetailsFactory(country_code="NG")
        AlternativePaymentMethodDetailsFactory(country_code="")

        results = list(
            AlternativePaymentMethodDetailsSelector
            .get_distinct_country_codes()
        )

        assert results == ["NG", "US"]

    def test_get_distinct_currency_codes_excludes_blank_values(self):
        AlternativePaymentMethodDetailsFactory(currency_code="NGN")
        AlternativePaymentMethodDetailsFactory(currency_code="USD")
        AlternativePaymentMethodDetailsFactory(currency_code="NGN")
        AlternativePaymentMethodDetailsFactory(currency_code="")

        results = list(
            AlternativePaymentMethodDetailsSelector
            .get_distinct_currency_codes()
        )

        assert results == ["NGN", "USD"]

    def test_get_distinct_customer_action_types(self):
        AlternativePaymentMethodDetailsFactory(
            customer_action_type=(
                AlternativePaymentMethodDetails.CustomerActionType.REDIRECT
            ),
            requires_customer_action=True,
        )
        AlternativePaymentMethodDetailsFactory(
            customer_action_type=(
                AlternativePaymentMethodDetails.CustomerActionType.USSD
            ),
            requires_customer_action=True,
        )
        AlternativePaymentMethodDetailsFactory()

        results = list(
            AlternativePaymentMethodDetailsSelector
            .get_distinct_customer_action_types()
        )

        assert results == [
            AlternativePaymentMethodDetails.CustomerActionType.NONE,
            AlternativePaymentMethodDetails.CustomerActionType.REDIRECT,
            AlternativePaymentMethodDetails.CustomerActionType.USSD,
        ]

    def test_count_requiring_customer_action(self):
        AlternativePaymentMethodDetailsFactory(
            customer_action_type=(
                AlternativePaymentMethodDetails.CustomerActionType.REDIRECT
            ),
            requires_customer_action=True,
        )
        AlternativePaymentMethodDetailsFactory(
            customer_action_type=(
                AlternativePaymentMethodDetails.CustomerActionType.USSD
            ),
            requires_customer_action=True,
        )
        AlternativePaymentMethodDetailsFactory()

        result = (
            AlternativePaymentMethodDetailsSelector
            .count_requiring_customer_action()
        )

        assert result == 2

    def test_count_by_customer_action_type(self):
        AlternativePaymentMethodDetailsFactory(
            customer_action_type=(
                AlternativePaymentMethodDetails.CustomerActionType.REDIRECT
            ),
            requires_customer_action=True,
        )
        AlternativePaymentMethodDetailsFactory(
            customer_action_type=(
                AlternativePaymentMethodDetails.CustomerActionType.REDIRECT
            ),
            requires_customer_action=True,
        )
        AlternativePaymentMethodDetailsFactory(
            customer_action_type=(
                AlternativePaymentMethodDetails.CustomerActionType.USSD
            ),
            requires_customer_action=True,
        )

        result = (
            AlternativePaymentMethodDetailsSelector
            .count_by_customer_action_type(
                AlternativePaymentMethodDetails.CustomerActionType.REDIRECT
            )
        )

        assert result == 2

    def test_selector_methods_return_lazy_querysets(self):
        queryset = (
            AlternativePaymentMethodDetailsSelector
            .filter_without_customer_action()
        )

        assert hasattr(queryset, "query")
        assert queryset._result_cache is None

    def test_filter_methods_can_be_composed(self):
        matching = AlternativePaymentMethodDetailsFactory(
            country_code="NG",
            currency_code="NGN",
            customer_action_type=(
                AlternativePaymentMethodDetails.CustomerActionType.REDIRECT
            ),
            requires_customer_action=True,
        )
        AlternativePaymentMethodDetailsFactory(
            country_code="NG",
            currency_code="USD",
            customer_action_type=(
                AlternativePaymentMethodDetails.CustomerActionType.REDIRECT
            ),
            requires_customer_action=True,
        )

        results = (
            AlternativePaymentMethodDetailsSelector
            .filter_requiring_customer_action()
            .filter(country_code="NG", currency_code="NGN")
        )

        assert list(results) == [matching]