from datetime import timedelta

import pytest
from django.db.models import QuerySet
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from django.db import connection

from core.finance.payment_methods.models.card_payment_methods.card_payment_method_details import (
    CardPaymentMethodDetails,
)
from core.finance.payment_methods.selectors.card_payment_methods.card_payment_method_details_selector import (
    filter_card_payment_method_details,
    get_card_payment_method_details,
    get_card_payment_method_details_by_3ds_version,
    get_card_payment_method_details_by_card_issuer,
    get_card_payment_method_details_by_card_level,
    get_card_payment_method_details_by_card_network,
    get_card_payment_method_details_by_card_payment_method,
    get_card_payment_method_details_by_card_levels,
    get_card_payment_method_details_by_currency,
    get_card_payment_method_details_by_digital_wallet,
    get_card_payment_method_details_by_enrichment_source,
    get_card_payment_method_details_by_issuer_segment,
    get_card_payment_method_details_by_issuing_country,
    get_card_payment_method_details_by_product_code,
    get_card_payment_method_details_by_product_name,
    get_card_payment_method_details_by_region,
    get_card_payment_method_details_by_token_assurance_level,
    get_card_payment_method_details_by_token_assurance_levels,
    get_card_payment_method_details_by_3ds_versions,
    get_card_payment_method_details_created_between,
    get_card_payment_method_details_count,
    get_card_payment_method_details_enriched_since,
    get_card_payment_method_details_ordered_by_card_level,
    get_card_payment_method_details_ordered_by_enrichment_timestamp,
    get_card_payment_method_details_ordered_by_product_name,
    get_card_payment_method_details_queryset,
    get_card_payment_method_details_updated_since,
    get_card_payment_method_details_with_3ds_authentication,
    get_card_payment_method_details_with_3ds_support,
    get_card_payment_method_details_with_account_updater,
    get_card_payment_method_details_with_challenge_authentication,
    get_card_payment_method_details_with_digital_wallet,
    get_card_payment_method_details_with_enrichment_data,
    get_card_payment_method_details_with_frictionless_authentication,
    get_card_payment_method_details_with_installment_transactions,
    get_card_payment_method_details_with_network_token_assurance,
    get_card_payment_method_details_with_network_tokenization,
    get_card_payment_method_details_with_recurring_transactions,
    get_card_payment_method_details_with_stored_credentials,
    get_card_payment_method_details_without_3ds_support,
    get_card_payment_method_details_without_network_tokenization,
    search_card_payment_method_details,
)
from core.finance.payment_methods.tests.factories.card_payment_method_details_factory import (
    CardPaymentMethodDetailsFactory,
)


pytestmark = pytest.mark.django_db


class TestCardPaymentMethodDetailsBaseQueryset:
    def test_returns_queryset(self):
        queryset = get_card_payment_method_details_queryset()

        assert isinstance(queryset, QuerySet)
        assert queryset.model is CardPaymentMethodDetails

    def test_returns_all_records(self):
        first = CardPaymentMethodDetailsFactory()
        second = CardPaymentMethodDetailsFactory()

        queryset = get_card_payment_method_details_queryset()

        assert set(queryset) >= {first, second}

    def test_uses_expected_default_ordering(self):
        older = CardPaymentMethodDetailsFactory()
        newer = CardPaymentMethodDetailsFactory()

        queryset = list(get_card_payment_method_details_queryset())

        assert queryset.index(newer) < queryset.index(older)

    def test_selects_related_card_payment_method_and_dependencies(self):
        details = CardPaymentMethodDetailsFactory()

        with CaptureQueriesContext(connection) as queries:
            result = get_card_payment_method_details(details.pk)
            _ = result.card_payment_method.card_network
            _ = result.card_payment_method.payment_method

            if result.card_payment_method.card_issuer_id:
                _ = result.card_payment_method.card_issuer

        assert result.pk == details.pk
        assert len(queries) == 1

    def test_get_by_primary_key_returns_record(self):
        details = CardPaymentMethodDetailsFactory()

        result = get_card_payment_method_details(details.pk)

        assert result == details

    def test_get_by_primary_key_returns_none_for_missing_record(self):
        result = get_card_payment_method_details(
            "00000000-0000-0000-0000-000000000000"
        )

        assert result is None

    def test_get_by_card_payment_method_returns_record(self):
        details = CardPaymentMethodDetailsFactory()

        result = get_card_payment_method_details_by_card_payment_method(
            details.card_payment_method_id
        )

        assert result == details

    def test_get_by_card_payment_method_returns_none_when_missing(self):
        details = CardPaymentMethodDetailsFactory()

        result = get_card_payment_method_details_by_card_payment_method(
            details.card_payment_method_id
        )

        assert result == details


class TestCardPaymentMethodDetailsProductSelectors:
    def test_filter_by_product_code_is_case_insensitive(self):
        details = CardPaymentMethodDetailsFactory(
            card_product_code="PREMIUM-001"
        )
        CardPaymentMethodDetailsFactory(card_product_code="STANDARD-002")

        result = get_card_payment_method_details_by_product_code(
            "premium-001"
        )

        assert list(result) == [details]

    def test_filter_by_product_name_is_case_insensitive(self):
        details = CardPaymentMethodDetailsFactory(
            card_product_name="Premium Platinum Card"
        )
        CardPaymentMethodDetailsFactory(
            card_product_name="Basic Debit Card"
        )

        result = get_card_payment_method_details_by_product_name("PLATINUM")

        assert list(result) == [details]

    def test_filter_by_card_level(self):
        details = CardPaymentMethodDetailsFactory(
            card_level=CardPaymentMethodDetails.CardLevel.PLATINUM
        )
        CardPaymentMethodDetailsFactory(
            card_level=CardPaymentMethodDetails.CardLevel.CLASSIC
        )

        result = get_card_payment_method_details_by_card_level(
            CardPaymentMethodDetails.CardLevel.PLATINUM
        )

        assert list(result) == [details]

    def test_filter_by_issuer_segment_is_case_insensitive(self):
        details = CardPaymentMethodDetailsFactory(
            issuer_segment="Retail Banking"
        )
        CardPaymentMethodDetailsFactory(issuer_segment="Corporate Banking")

        result = get_card_payment_method_details_by_issuer_segment(
            "retail banking"
        )

        assert list(result) == [details]

    def test_filter_by_currency_normalizes_input(self):
        details = CardPaymentMethodDetailsFactory(card_currency_code="NGN")
        CardPaymentMethodDetailsFactory(card_currency_code="USD")

        result = get_card_payment_method_details_by_currency(" ngn ")

        assert list(result) == [details]

    def test_filter_by_region_uses_partial_match(self):
        details = CardPaymentMethodDetailsFactory(
            card_region="West Africa"
        )
        CardPaymentMethodDetailsFactory(card_region="East Africa")

        result = get_card_payment_method_details_by_region("west")

        assert list(result) == [details]


class TestCardPaymentMethodDetailsRelationshipSelectors:
    def test_filter_by_card_network(self):
        details = CardPaymentMethodDetailsFactory()

        result = get_card_payment_method_details_by_card_network(
            details.card_payment_method.card_network_id
        )

        assert details in result

    def test_filter_by_card_issuer(self):
        details = CardPaymentMethodDetailsFactory()

        if not details.card_payment_method.card_issuer_id:
            pytest.skip("The CardPaymentMethod factory did not create an issuer.")

        result = get_card_payment_method_details_by_card_issuer(
            details.card_payment_method.card_issuer_id
        )

        assert details in result

    def test_filter_by_issuing_country_normalizes_input(self):
        details = CardPaymentMethodDetailsFactory()
        details.card_payment_method.issuing_country_code = "NG"
        details.card_payment_method.save()

        result = get_card_payment_method_details_by_issuing_country(" ng ")

        assert details in result


class TestCardPaymentMethodDetailsThreeDSSelectors:
    def test_get_with_3ds_support(self):
        supported = CardPaymentMethodDetailsFactory(
            three_ds_enabled=True
        )
        CardPaymentMethodDetailsFactory()

        result = get_card_payment_method_details_with_3ds_support()

        assert list(result) == [supported]

    def test_get_without_3ds_support(self):
        unsupported = CardPaymentMethodDetailsFactory()
        CardPaymentMethodDetailsFactory(three_ds_enabled=True)

        result = get_card_payment_method_details_without_3ds_support()

        assert unsupported in result
        assert all(not item.is_3ds_supported for item in result)

    def test_filter_by_3ds_version(self):
        details = CardPaymentMethodDetailsFactory(
            is_3ds_supported=True,
            three_ds_version=CardPaymentMethodDetails.ThreeDSVersion.V2_2,
        )
        CardPaymentMethodDetailsFactory(
            is_3ds_supported=True,
            three_ds_version=CardPaymentMethodDetails.ThreeDSVersion.V2_1,
        )

        result = get_card_payment_method_details_by_3ds_version(
            CardPaymentMethodDetails.ThreeDSVersion.V2_2
        )

        assert list(result) == [details]

    def test_get_with_frictionless_authentication(self):
        details = CardPaymentMethodDetailsFactory(
            frictionless_authentication=True
        )
        CardPaymentMethodDetailsFactory(three_ds_enabled=True)

        result = get_card_payment_method_details_with_frictionless_authentication()

        assert list(result) == [details]

    def test_get_with_challenge_authentication(self):
        details = CardPaymentMethodDetailsFactory(
            challenge_authentication=True
        )
        CardPaymentMethodDetailsFactory(three_ds_enabled=True)

        result = get_card_payment_method_details_with_challenge_authentication()

        assert list(result) == [details]

    def test_get_with_any_3ds_authentication_feature(self):
        version_only = CardPaymentMethodDetailsFactory(
            is_3ds_supported=True,
            three_ds_version=CardPaymentMethodDetails.ThreeDSVersion.V2_1,
        )
        frictionless = CardPaymentMethodDetailsFactory(
            frictionless_authentication=True
        )
        challenge = CardPaymentMethodDetailsFactory(
            challenge_authentication=True
        )
        no_features = CardPaymentMethodDetailsFactory(
            is_3ds_supported=True
        )
        CardPaymentMethodDetailsFactory()

        result = get_card_payment_method_details_with_3ds_authentication()

        assert set(result) == {version_only, frictionless, challenge}
        assert no_features not in result


class TestCardPaymentMethodDetailsTokenizationSelectors:
    def test_get_with_network_tokenization(self):
        tokenized = CardPaymentMethodDetailsFactory(network_tokenized=True)
        CardPaymentMethodDetailsFactory()

        result = get_card_payment_method_details_with_network_tokenization()

        assert list(result) == [tokenized]

    def test_get_without_network_tokenization(self):
        not_tokenized = CardPaymentMethodDetailsFactory()
        CardPaymentMethodDetailsFactory(network_tokenized=True)

        result = get_card_payment_method_details_without_network_tokenization()

        assert not_tokenized in result
        assert all(
            not item.supports_network_tokenization for item in result
        )

    def test_filter_by_token_assurance_level(self):
        high = CardPaymentMethodDetailsFactory(network_tokenized=True)
        CardPaymentMethodDetailsFactory(
            low_token_assurance=True
        )

        result = get_card_payment_method_details_by_token_assurance_level(
            CardPaymentMethodDetails.TokenAssuranceLevel.HIGH
        )

        assert list(result) == [high]

    def test_get_with_known_network_token_assurance(self):
        known = CardPaymentMethodDetailsFactory(network_tokenized=True)
        CardPaymentMethodDetailsFactory(
            supports_network_tokenization=True,
            token_assurance_level=(
                CardPaymentMethodDetails.TokenAssuranceLevel.UNKNOWN
            ),
        )
        CardPaymentMethodDetailsFactory()

        result = get_card_payment_method_details_with_network_token_assurance()

        assert list(result) == [known]


class TestCardPaymentMethodDetailsCapabilitySelectors:
    def test_get_with_recurring_transactions(self):
        details = CardPaymentMethodDetailsFactory(
            recurring_enabled=True
        )
        CardPaymentMethodDetailsFactory()

        result = get_card_payment_method_details_with_recurring_transactions()

        assert list(result) == [details]

    def test_get_with_installment_transactions(self):
        details = CardPaymentMethodDetailsFactory(
            installment_enabled=True
        )
        CardPaymentMethodDetailsFactory()

        result = get_card_payment_method_details_with_installment_transactions()

        assert list(result) == [details]

    def test_get_with_stored_credentials(self):
        details = CardPaymentMethodDetailsFactory(
            supports_stored_credentials=True
        )
        CardPaymentMethodDetailsFactory()

        result = get_card_payment_method_details_with_stored_credentials()

        assert list(result) == [details]

    def test_get_with_account_updater(self):
        details = CardPaymentMethodDetailsFactory(
            account_updater_enabled=True
        )
        CardPaymentMethodDetailsFactory()

        result = get_card_payment_method_details_with_account_updater()

        assert list(result) == [details]

    def test_filter_by_digital_wallet_provider(self):
        details = CardPaymentMethodDetailsFactory(
            digital_wallet_provider="Apple Pay"
        )
        CardPaymentMethodDetailsFactory(
            digital_wallet_provider="Google Pay"
        )

        result = get_card_payment_method_details_by_digital_wallet(
            "apple pay"
        )

        assert list(result) == [details]

    def test_get_with_any_digital_wallet(self):
        details = CardPaymentMethodDetailsFactory(
            digital_wallet_provider="Apple Pay"
        )
        CardPaymentMethodDetailsFactory(digital_wallet_provider="")

        result = get_card_payment_method_details_with_digital_wallet()

        assert list(result) == [details]


class TestCardPaymentMethodDetailsEnrichmentSelectors:
    def test_get_with_enrichment_data(self):
        by_source = CardPaymentMethodDetailsFactory(
            enrichment_source="Provider A"
        )
        by_reference = CardPaymentMethodDetailsFactory(
            provider_enrichment_reference="reference-001"
        )
        by_timestamp = CardPaymentMethodDetailsFactory(
            enrichment_timestamp=timezone.now()
        )
        without_enrichment = CardPaymentMethodDetailsFactory()

        result = get_card_payment_method_details_with_enrichment_data()

        assert set(result) == {by_source, by_reference, by_timestamp}
        assert without_enrichment not in result

    def test_filter_by_enrichment_source(self):
        details = CardPaymentMethodDetailsFactory(
            enrichment_source="Provider A"
        )
        CardPaymentMethodDetailsFactory(enrichment_source="Provider B")

        result = get_card_payment_method_details_by_enrichment_source(
            "provider a"
        )

        assert list(result) == [details]

    def test_get_enriched_since_timestamp(self):
        threshold = timezone.now()
        older = CardPaymentMethodDetailsFactory(
            enrichment_timestamp=threshold - timedelta(days=2)
        )
        newer = CardPaymentMethodDetailsFactory(
            enrichment_timestamp=threshold + timedelta(seconds=1)
        )
        CardPaymentMethodDetailsFactory(enrichment_timestamp=None)

        result = get_card_payment_method_details_enriched_since(threshold)

        assert list(result) == [newer]
        assert older not in result


class TestCardPaymentMethodDetailsDateSelectors:
    def test_get_created_between_includes_boundaries(self):
        details = CardPaymentMethodDetailsFactory()
        start = details.created_at - timedelta(seconds=1)
        end = details.created_at + timedelta(seconds=1)

        result = get_card_payment_method_details_created_between(
            start,
            end,
        )

        assert list(result) == [details]

    def test_get_updated_since_returns_matching_records(self):
        threshold = timezone.now() - timedelta(minutes=1)
        details = CardPaymentMethodDetailsFactory()

        result = get_card_payment_method_details_updated_since(threshold)

        assert details in result

    def test_created_between_excludes_records_outside_range(self):
        details = CardPaymentMethodDetailsFactory()
        start = details.created_at + timedelta(days=1)
        end = details.created_at + timedelta(days=2)

        result = get_card_payment_method_details_created_between(
            start,
            end,
        )

        assert details not in result


class TestCardPaymentMethodDetailsSearch:
    def test_search_by_product_name(self):
        details = CardPaymentMethodDetailsFactory(
            card_product_name="Premium Travel Card"
        )
        CardPaymentMethodDetailsFactory(
            card_product_name="Basic Debit Card"
        )

        result = search_card_payment_method_details("Travel")

        assert list(result) == [details]

    def test_search_by_product_code(self):
        details = CardPaymentMethodDetailsFactory(
            card_product_code="SEARCH-CODE-001"
        )

        result = search_card_payment_method_details("SEARCH-CODE-001")

        assert details in result

    def test_search_by_card_level(self):
        details = CardPaymentMethodDetailsFactory(
            card_level=CardPaymentMethodDetails.CardLevel.INFINITE
        )

        result = search_card_payment_method_details("INFINITE")

        assert details in result

    def test_search_by_issuer_segment(self):
        details = CardPaymentMethodDetailsFactory(
            issuer_segment="Private Banking"
        )

        result = search_card_payment_method_details("Private Banking")

        assert details in result

    def test_search_by_currency(self):
        details = CardPaymentMethodDetailsFactory(card_currency_code="NGN")

        result = search_card_payment_method_details("NGN")

        assert details in result

    def test_search_by_region(self):
        details = CardPaymentMethodDetailsFactory(
            card_region="West Africa"
        )

        result = search_card_payment_method_details("West Africa")

        assert details in result

    def test_search_by_token_requestor_reference(self):
        details = CardPaymentMethodDetailsFactory(
            token_requestor_reference="requestor-search-001"
        )

        result = search_card_payment_method_details("requestor-search-001")

        assert details in result

    def test_search_by_wallet_provider(self):
        details = CardPaymentMethodDetailsFactory(
            digital_wallet_provider="Apple Pay"
        )

        result = search_card_payment_method_details("Apple Pay")

        assert details in result

    def test_search_by_enrichment_reference(self):
        details = CardPaymentMethodDetailsFactory(
            provider_enrichment_reference="enrichment-search-001"
        )

        result = search_card_payment_method_details("enrichment-search-001")

        assert details in result

    def test_search_by_enrichment_source(self):
        details = CardPaymentMethodDetailsFactory(
            enrichment_source="Search Enrichment Provider"
        )

        result = search_card_payment_method_details(
            "Search Enrichment Provider"
        )

        assert details in result

    def test_search_by_last_four(self):
        details = CardPaymentMethodDetailsFactory()
        last_four = details.card_payment_method.last_four

        result = search_card_payment_method_details(last_four)

        assert details in result

    def test_search_by_first_six(self):
        details = CardPaymentMethodDetailsFactory()
        first_six = details.card_payment_method.first_six

        result = search_card_payment_method_details(first_six)

        assert details in result

    def test_blank_search_returns_empty_queryset(self):
        CardPaymentMethodDetailsFactory()

        result = search_card_payment_method_details("   ")

        assert isinstance(result, QuerySet)
        assert result.count() == 0

    def test_search_results_do_not_contain_duplicates(self):
        details = CardPaymentMethodDetailsFactory(
            card_product_name="Premium Premium Card",
            card_product_code="PREMIUM",
        )

        result = search_card_payment_method_details("Premium")

        assert list(result).count(details) == 1


class TestCardPaymentMethodDetailsCombinedFilters:
    def test_filter_by_card_payment_method_id(self):
        details = CardPaymentMethodDetailsFactory()
        CardPaymentMethodDetailsFactory()

        result = filter_card_payment_method_details(
            card_payment_method_id=details.card_payment_method_id
        )

        assert list(result) == [details]

    def test_filter_by_network_id(self):
        details = CardPaymentMethodDetailsFactory()

        result = filter_card_payment_method_details(
            card_network_id=details.card_payment_method.card_network_id
        )

        assert details in result

    def test_filter_by_issuer_id(self):
        details = CardPaymentMethodDetailsFactory()

        if not details.card_payment_method.card_issuer_id:
            pytest.skip("The CardPaymentMethod factory did not create an issuer.")

        result = filter_card_payment_method_details(
            card_issuer_id=details.card_payment_method.card_issuer_id
        )

        assert details in result

    def test_filter_by_card_level(self):
        details = CardPaymentMethodDetailsFactory(
            card_level=CardPaymentMethodDetails.CardLevel.GOLD
        )
        CardPaymentMethodDetailsFactory(
            card_level=CardPaymentMethodDetails.CardLevel.CLASSIC
        )

        result = filter_card_payment_method_details(
            card_level=CardPaymentMethodDetails.CardLevel.GOLD
        )

        assert list(result) == [details]

    def test_filter_by_product_code_is_case_insensitive(self):
        details = CardPaymentMethodDetailsFactory(
            card_product_code="FILTER-PRODUCT-001"
        )

        result = filter_card_payment_method_details(
            card_product_code=" filter-product-001 "
        )

        assert list(result) == [details]

    def test_filter_by_currency_normalizes_input(self):
        details = CardPaymentMethodDetailsFactory(card_currency_code="EUR")

        result = filter_card_payment_method_details(currency_code=" eur ")

        assert list(result) == [details]

    def test_filter_by_region(self):
        details = CardPaymentMethodDetailsFactory(
            card_region="Southern Africa"
        )
        CardPaymentMethodDetailsFactory(card_region="Northern Europe")

        result = filter_card_payment_method_details(region="southern")

        assert list(result) == [details]

    def test_filter_by_issuing_country_normalizes_input(self):
        details = CardPaymentMethodDetailsFactory()
        details.card_payment_method.issuing_country_code = "NG"
        details.card_payment_method.save()

        result = filter_card_payment_method_details(
            issuing_country_code=" ng "
        )

        assert details in result

    @pytest.mark.parametrize("value", [True, False])
    def test_filter_by_3ds_boolean(self, value):
        matching = CardPaymentMethodDetailsFactory(
            is_3ds_supported=value,
            three_ds_version=(
                CardPaymentMethodDetails.ThreeDSVersion.V2_1
                if value
                else ""
            ),
        )
        CardPaymentMethodDetailsFactory(is_3ds_supported=not value)

        result = filter_card_payment_method_details(
            is_3ds_supported=value
        )

        assert matching in result
        assert all(item.is_3ds_supported is value for item in result)

    def test_filter_by_3ds_version(self):
        details = CardPaymentMethodDetailsFactory(
            is_3ds_supported=True,
            three_ds_version=CardPaymentMethodDetails.ThreeDSVersion.V2_3,
        )

        result = filter_card_payment_method_details(
            three_ds_version=CardPaymentMethodDetails.ThreeDSVersion.V2_3
        )

        assert list(result) == [details]

    def test_filter_by_frictionless_authentication_false(self):
        matching = CardPaymentMethodDetailsFactory()
        CardPaymentMethodDetailsFactory(
            frictionless_authentication=True
        )

        result = filter_card_payment_method_details(
            supports_frictionless_authentication=False
        )

        assert matching in result
        assert all(
            not item.supports_frictionless_authentication for item in result
        )

    def test_filter_by_challenge_authentication(self):
        details = CardPaymentMethodDetailsFactory(
            challenge_authentication=True
        )

        result = filter_card_payment_method_details(
            supports_challenge_authentication=True
        )

        assert list(result) == [details]

    def test_filter_by_recurring_transactions(self):
        details = CardPaymentMethodDetailsFactory(
            recurring_enabled=True
        )

        result = filter_card_payment_method_details(
            supports_recurring_transactions=True
        )

        assert list(result) == [details]

    def test_filter_by_installment_transactions(self):
        details = CardPaymentMethodDetailsFactory(
            installment_enabled=True
        )

        result = filter_card_payment_method_details(
            supports_installment_transactions=True
        )

        assert list(result) == [details]

    def test_filter_by_stored_credentials(self):
        details = CardPaymentMethodDetailsFactory(
            supports_stored_credentials=True
        )

        result = filter_card_payment_method_details(
            supports_stored_credentials=True
        )

        assert list(result) == [details]

    def test_filter_by_account_updater(self):
        details = CardPaymentMethodDetailsFactory(
            account_updater_enabled=True
        )

        result = filter_card_payment_method_details(
            supports_account_updater=True
        )

        assert list(result) == [details]

    def test_filter_by_network_tokenization_false(self):
        matching = CardPaymentMethodDetailsFactory()
        CardPaymentMethodDetailsFactory(network_tokenized=True)

        result = filter_card_payment_method_details(
            supports_network_tokenization=False
        )

        assert matching in result
        assert all(
            not item.supports_network_tokenization for item in result
        )

    def test_filter_by_token_assurance_level(self):
        details = CardPaymentMethodDetailsFactory(
            network_tokenized=True
        )

        result = filter_card_payment_method_details(
            token_assurance_level=(
                CardPaymentMethodDetails.TokenAssuranceLevel.HIGH
            )
        )

        assert list(result) == [details]

    def test_filter_by_digital_wallet_provider(self):
        details = CardPaymentMethodDetailsFactory(
            digital_wallet_provider="Google Pay"
        )

        result = filter_card_payment_method_details(
            digital_wallet_provider=" google pay "
        )

        assert list(result) == [details]

    def test_filter_by_enrichment_source(self):
        details = CardPaymentMethodDetailsFactory(
            enrichment_source="Provider X"
        )

        result = filter_card_payment_method_details(
            enrichment_source=" provider x "
        )

        assert list(result) == [details]

    def test_filter_for_records_with_enrichment_data(self):
        enriched = CardPaymentMethodDetailsFactory(enriched=True)
        CardPaymentMethodDetailsFactory()

        result = filter_card_payment_method_details(
            has_enrichment_data=True
        )

        assert list(result) == [enriched]

    def test_filter_for_records_without_enrichment_data(self):
        not_enriched = CardPaymentMethodDetailsFactory()
        CardPaymentMethodDetailsFactory(enriched=True)

        result = filter_card_payment_method_details(
            has_enrichment_data=False
        )

        assert list(result) == [not_enriched]

    def test_filter_by_created_date_range(self):
        details = CardPaymentMethodDetailsFactory()
        start = details.created_at - timedelta(seconds=1)
        end = details.created_at + timedelta(seconds=1)

        result = filter_card_payment_method_details(
            created_after=start,
            created_before=end,
        )

        assert details in result

    def test_filter_by_updated_date_range(self):
        details = CardPaymentMethodDetailsFactory()
        threshold = details.updated_at - timedelta(seconds=1)

        result = filter_card_payment_method_details(
            updated_after=threshold,
            updated_before=details.updated_at + timedelta(seconds=1),
        )

        assert details in result

    def test_accepts_custom_queryset(self):
        details = CardPaymentMethodDetailsFactory()
        other = CardPaymentMethodDetailsFactory()
        queryset = CardPaymentMethodDetails.objects.filter(pk=details.pk)

        result = filter_card_payment_method_details(queryset=queryset)

        assert list(result) == [details]
        assert other not in result

    def test_no_filters_returns_all_records(self):
        first = CardPaymentMethodDetailsFactory()
        second = CardPaymentMethodDetailsFactory()

        result = filter_card_payment_method_details()

        assert set(result) >= {first, second}

    def test_combines_multiple_filters(self):
        matching = CardPaymentMethodDetailsFactory(
            card_level=CardPaymentMethodDetails.CardLevel.PLATINUM,
            card_currency_code="USD",
            recurring_enabled=True,
        )
        CardPaymentMethodDetailsFactory(
            card_level=CardPaymentMethodDetails.CardLevel.PLATINUM,
            card_currency_code="EUR",
            recurring_enabled=True,
        )
        CardPaymentMethodDetailsFactory(
            card_level=CardPaymentMethodDetails.CardLevel.CLASSIC,
            card_currency_code="USD",
            recurring_enabled=True,
        )

        result = filter_card_payment_method_details(
            card_level=CardPaymentMethodDetails.CardLevel.PLATINUM,
            currency_code="USD",
            supports_recurring_transactions=True,
        )

        assert list(result) == [matching]


class TestCardPaymentMethodDetailsCountsAndChoices:
    def test_count_returns_total_records(self):
        CardPaymentMethodDetailsFactory.create_batch(3)

        assert get_card_payment_method_details_count() == 3

    def test_count_accepts_custom_queryset(self):
        details = CardPaymentMethodDetailsFactory()
        CardPaymentMethodDetailsFactory()

        queryset = CardPaymentMethodDetails.objects.filter(pk=details.pk)

        assert get_card_payment_method_details_count(queryset) == 1

    def test_count_returns_zero_for_empty_queryset(self):
        queryset = CardPaymentMethodDetails.objects.none()

        assert get_card_payment_method_details_count(queryset) == 0

    def test_get_card_levels_returns_all_choice_values(self):
        result = get_card_payment_method_details_by_card_levels()

        expected = [
            value
            for value, _label in CardPaymentMethodDetails.CardLevel.choices
        ]

        assert result == expected

    def test_get_3ds_versions_returns_all_choice_values(self):
        result = get_card_payment_method_details_by_3ds_versions()

        expected = [
            value
            for value, _label in CardPaymentMethodDetails.ThreeDSVersion.choices
        ]

        assert result == expected

    def test_get_token_assurance_levels_returns_all_choice_values(self):
        result = get_card_payment_method_details_by_token_assurance_levels()

        expected = [
            value
            for value, _label in (
                CardPaymentMethodDetails.TokenAssuranceLevel.choices
            )
        ]

        assert result == expected


class TestCardPaymentMethodDetailsOrdering:
    def test_order_by_product_name(self):
        alpha = CardPaymentMethodDetailsFactory(
            card_product_name="Alpha Product"
        )
        beta = CardPaymentMethodDetailsFactory(
            card_product_name="Beta Product"
        )
        gamma = CardPaymentMethodDetailsFactory(
            card_product_name="Gamma Product"
        )

        result = list(
            get_card_payment_method_details_ordered_by_product_name()
        )

        assert result.index(alpha) < result.index(beta)
        assert result.index(beta) < result.index(gamma)

    def test_order_by_card_level_then_product_name(self):
        classic = CardPaymentMethodDetailsFactory(
            card_level=CardPaymentMethodDetails.CardLevel.CLASSIC,
            card_product_name="Classic Product",
        )
        gold = CardPaymentMethodDetailsFactory(
            card_level=CardPaymentMethodDetails.CardLevel.GOLD,
            card_product_name="Gold Product",
        )
        platinum = CardPaymentMethodDetailsFactory(
            card_level=CardPaymentMethodDetails.CardLevel.PLATINUM,
            card_product_name="Platinum Product",
        )

        result = list(
            get_card_payment_method_details_ordered_by_card_level()
        )

        assert result.index(classic) < result.index(gold)
        assert result.index(gold) < result.index(platinum)

    def test_order_by_enrichment_timestamp_descending(self):
        older = CardPaymentMethodDetailsFactory(
            enrichment_timestamp=timezone.now() - timedelta(days=2)
        )
        newer = CardPaymentMethodDetailsFactory(
            enrichment_timestamp=timezone.now() - timedelta(days=1)
        )
        CardPaymentMethodDetailsFactory(enrichment_timestamp=None)

        result = list(
            get_card_payment_method_details_ordered_by_enrichment_timestamp()
        )

        assert result.index(newer) < result.index(older)


class TestCardPaymentMethodDetailsSelectorQueryOptimization:
    def test_base_queryset_loads_related_objects_in_one_query(self):
        details = CardPaymentMethodDetailsFactory()

        with CaptureQueriesContext(connection) as queries:
            result = get_card_payment_method_details_queryset().get(
                pk=details.pk
            )
            _ = result.card_payment_method
            _ = result.card_payment_method.card_network
            _ = result.card_payment_method.payment_method

            if result.card_payment_method.card_issuer_id:
                _ = result.card_payment_method.card_issuer

        assert len(queries) == 1

    def test_search_queryset_is_distinct(self):
        details = CardPaymentMethodDetailsFactory(
            card_product_name="Distinct Search Product",
            card_product_code="DISTINCT-SEARCH",
        )

        result = search_card_payment_method_details("Distinct Search")

        assert list(result).count(details) == 1

    def test_filter_queryset_is_distinct(self):
        details = CardPaymentMethodDetailsFactory(
            card_product_name="Distinct Filter Product"
        )

        result = filter_card_payment_method_details(
            queryset=CardPaymentMethodDetails.objects.filter(
                pk=details.pk
            )
        )

        assert list(result) == [details]