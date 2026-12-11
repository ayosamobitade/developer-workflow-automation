import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone
from datetime import timedelta

from core.finance.payment_methods.models.card_payment_methods.card_payment_method_details import (
    CardPaymentMethodDetails,
)
from core.finance.payment_methods.services.card_payment_methods.card_payment_method_details_service import (
    CardPaymentMethodDetailsService,
)
from core.finance.payment_methods.tests.factories.card_payment_method_details_factory import (
    CardPaymentMethodDetailsFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def details():
    return CardPaymentMethodDetailsFactory()


@pytest.fixture
def service():
    return CardPaymentMethodDetailsService


def make_details(**overrides):
    return CardPaymentMethodDetailsFactory(**overrides)


def ids(queryset):
    return set(queryset.values_list("pk", flat=True))


class TestCardPaymentMethodDetailsCreation:
    def test_create_details(self, service):
        card_payment_method = make_details().card_payment_method

        details = service.create_card_payment_method_details(
            card_payment_method=card_payment_method,
            card_product_name="Premium Rewards",
            card_product_code="PRM-001",
            card_level=CardPaymentMethodDetails.CardLevel.GOLD,
            card_currency_code="usd",
            metadata={"source": "test"},
        )

        assert isinstance(details, CardPaymentMethodDetails)
        assert details.card_payment_method_id == card_payment_method.pk
        assert details.card_product_name == "Premium Rewards"
        assert details.card_product_code == "PRM-001"
        assert details.card_level == CardPaymentMethodDetails.CardLevel.GOLD
        assert details.card_currency_code == "USD"
        assert details.metadata == {"source": "test"}

    def test_create_details_normalizes_text_fields(self, service):
        card_payment_method = make_details().card_payment_method

        details = service.create_card_payment_method_details(
            card_payment_method=card_payment_method,
            card_product_name="  Premium Rewards  ",
            card_product_code="  PRM-001  ",
            issuer_segment="  Retail  ",
            card_currency_code=" usd ",
            card_region="  West Africa  ",
        )

        assert details.card_product_name == "Premium Rewards"
        assert details.card_product_code == "PRM-001"
        assert details.issuer_segment == "Retail"
        assert details.card_currency_code == "USD"
        assert details.card_region == "West Africa"

    def test_create_details_requires_card_payment_method(self, service):
        with pytest.raises(ValidationError) as exc_info:
            service.create_card_payment_method_details(
                card_payment_method=None
            )

        assert "card_payment_method" in exc_info.value.message_dict

    def test_create_details_rejects_duplicate_relationship_argument(
        self,
        service,
        details,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.create_card_payment_method_details(
                card_payment_method=details.card_payment_method,
                card_payment_method_id=details.card_payment_method_id,
            )

        assert "card_payment_method" in exc_info.value.message_dict

    def test_create_details_validates_model_fields(self, service):
        card_payment_method = make_details().card_payment_method

        with pytest.raises(ValidationError):
            service.create_card_payment_method_details(
                card_payment_method=card_payment_method,
                card_currency_code="INVALID",
            )

    def test_create_details_validates_3ds_relationships(self, service):
        card_payment_method = make_details().card_payment_method

        with pytest.raises(ValidationError):
            service.create_card_payment_method_details(
                card_payment_method=card_payment_method,
                is_3ds_supported=False,
                three_ds_version=(
                    CardPaymentMethodDetails.ThreeDSVersion.V2_2
                ),
            )

    def test_create_details_validates_token_assurance(self, service):
        card_payment_method = make_details().card_payment_method

        with pytest.raises(ValidationError):
            service.create_card_payment_method_details(
                card_payment_method=card_payment_method,
                supports_network_tokenization=False,
                token_assurance_level=(
                    CardPaymentMethodDetails.TokenAssuranceLevel.HIGH
                ),
            )

    def test_get_or_create_creates_record(self, service):
        card_payment_method = make_details().card_payment_method

        details, created = (
            service.get_or_create_card_payment_method_details(
                card_payment_method=card_payment_method,
                defaults={"card_product_name": "Everyday Card"},
            )
        )

        assert created is True
        assert details.card_product_name == "Everyday Card"

    def test_get_or_create_returns_existing_record(self, service, details):
        result, created = service.get_or_create_card_payment_method_details(
            card_payment_method=details.card_payment_method,
            defaults={"card_product_name": "Replacement Name"},
        )

        assert created is False
        assert result.pk == details.pk
        assert result.card_product_name == details.card_product_name

    def test_get_or_create_requires_card_payment_method(self, service):
        with pytest.raises(ValidationError):
            service.get_or_create_card_payment_method_details(
                card_payment_method=None
            )

    @pytest.mark.parametrize(
        "forbidden_field",
        ["id", "pk", "card_payment_method", "card_payment_method_id"],
    )
    def test_get_or_create_rejects_forbidden_defaults(
        self,
        service,
        details,
        forbidden_field,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.get_or_create_card_payment_method_details(
                card_payment_method=details.card_payment_method,
                defaults={forbidden_field: "invalid"},
            )

        assert forbidden_field in exc_info.value.message_dict

    def test_get_or_create_requires_dictionary_defaults(
        self,
        service,
        details,
    ):
        with pytest.raises(ValidationError):
            service.get_or_create_card_payment_method_details(
                card_payment_method=details.card_payment_method,
                defaults=[],
            )

    def test_update_or_create_creates_record(self, service):
        card_payment_method = make_details().card_payment_method

        details, created = (
            service.update_or_create_card_payment_method_details(
                card_payment_method=card_payment_method,
                defaults={"card_product_name": "Travel Card"},
            )
        )

        assert created is True
        assert details.card_product_name == "Travel Card"

    def test_update_or_create_updates_existing_record(
        self,
        service,
        details,
    ):
        result, created = (
            service.update_or_create_card_payment_method_details(
                card_payment_method=details.card_payment_method,
                defaults={"card_product_name": "Updated Product"},
            )
        )

        details.refresh_from_db()

        assert created is False
        assert result.pk == details.pk
        assert details.card_product_name == "Updated Product"

    def test_update_or_create_requires_card_payment_method(self, service):
        with pytest.raises(ValidationError):
            service.update_or_create_card_payment_method_details(
                card_payment_method=None
            )

    @pytest.mark.parametrize(
        "forbidden_field",
        ["id", "pk", "card_payment_method", "card_payment_method_id"],
    )
    def test_update_or_create_rejects_forbidden_defaults(
        self,
        service,
        details,
        forbidden_field,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.update_or_create_card_payment_method_details(
                card_payment_method=details.card_payment_method,
                defaults={forbidden_field: "invalid"},
            )

        assert forbidden_field in exc_info.value.message_dict

    def test_update_or_create_requires_dictionary_defaults(
        self,
        service,
        details,
    ):
        with pytest.raises(ValidationError):
            service.update_or_create_card_payment_method_details(
                card_payment_method=details.card_payment_method,
                defaults="invalid",
            )


class TestCardPaymentMethodDetailsUpdates:
    def test_update_details(self, service, details):
        result = service.update_card_payment_method_details(
            details.pk,
            card_product_name="Updated Card",
            card_product_code="UPDATED-001",
            card_currency_code="eur",
        )

        details.refresh_from_db()

        assert result.pk == details.pk
        assert details.card_product_name == "Updated Card"
        assert details.card_product_code == "UPDATED-001"
        assert details.card_currency_code == "EUR"

    def test_update_details_with_empty_updates_returns_existing_record(
        self,
        service,
        details,
    ):
        result = service.update_card_payment_method_details(details.pk)

        assert result.pk == details.pk

    def test_update_details_rejects_unknown_record(self, service):
        with pytest.raises(ValidationError) as exc_info:
            service.update_card_payment_method_details(
                "00000000-0000-0000-0000-000000000000",
                card_product_name="Updated",
            )

        assert "details_id" in exc_info.value.message_dict

    @pytest.mark.parametrize("primary_key_field", ["id", "pk"])
    def test_update_details_rejects_primary_key_changes(
        self,
        service,
        details,
        primary_key_field,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.update_card_payment_method_details(
                details.pk,
                **{primary_key_field: "new-value"},
            )

        assert "id" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "relationship_field",
        ["card_payment_method", "card_payment_method_id"],
    )
    def test_update_details_rejects_relationship_changes(
        self,
        service,
        details,
        relationship_field,
    ):
        other_card_payment_method = make_details().card_payment_method

        with pytest.raises(ValidationError) as exc_info:
            service.update_card_payment_method_details(
                details.pk,
                **{relationship_field: other_card_payment_method},
            )

        assert relationship_field in exc_info.value.message_dict

    def test_update_details_rejects_unknown_attribute(
        self,
        service,
        details,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.update_card_payment_method_details(
                details.pk,
                unknown_attribute="value",
            )

        assert "unknown_attribute" in exc_info.value.message_dict

    def test_update_details_rejects_private_attribute(
        self,
        service,
        details,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.update_card_payment_method_details(
                details.pk,
                _state="invalid",
            )

        assert "_state" in exc_info.value.message_dict

    def test_update_details_validates_model_constraints(
        self,
        service,
        details,
    ):
        with pytest.raises(ValidationError):
            service.update_card_payment_method_details(
                details.pk,
                card_currency_code="INVALID",
            )

        details.refresh_from_db()
        assert details.card_currency_code != "INVALID"

    def test_update_details_fields_accepts_dictionary(
        self,
        service,
        details,
    ):
        result = service.update_card_payment_method_details_fields(
            details.pk,
            {"card_product_name": "Dictionary Update"},
        )

        details.refresh_from_db()

        assert result.pk == details.pk
        assert details.card_product_name == "Dictionary Update"

    def test_update_details_fields_rejects_non_dictionary(
        self,
        service,
        details,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.update_card_payment_method_details_fields(
                details.pk,
                ["card_product_name"],
            )

        assert "updates" in exc_info.value.message_dict

    def test_update_details_fields_rejects_invalid_update(
        self,
        service,
        details,
    ):
        with pytest.raises(ValidationError):
            service.update_card_payment_method_details_fields(
                details.pk,
                {"unknown_attribute": "value"},
            )


class TestCardPaymentMethodDetailsDeletion:
    def test_delete_details_returns_true(self, service, details):
        details_id = details.pk

        result = service.delete_card_payment_method_details(details_id)

        assert result is True
        assert not CardPaymentMethodDetails.objects.filter(
            pk=details_id
        ).exists()

    def test_delete_details_returns_false_for_missing_record(self, service):
        result = service.delete_card_payment_method_details(
            "00000000-0000-0000-0000-000000000000"
        )

        assert result is False

    def test_delete_details_for_card_returns_true(self, service, details):
        card_payment_method_id = details.card_payment_method_id

        result = service.delete_card_payment_method_details_for_card(
            card_payment_method_id
        )

        assert result is True
        assert not CardPaymentMethodDetails.objects.filter(
            card_payment_method_id=card_payment_method_id
        ).exists()

    def test_delete_details_for_card_returns_false_for_missing_record(
        self,
        service,
    ):
        result = service.delete_card_payment_method_details_for_card(
            "00000000-0000-0000-0000-000000000000"
        )

        assert result is False


class TestCardPaymentMethodDetailsPrimaryRetrieval:
    def test_get_queryset_returns_queryset(self, service, details):
        queryset = service.get_card_payment_method_details_queryset()

        assert queryset.model is CardPaymentMethodDetails
        assert details.pk in ids(queryset)

    def test_get_details_returns_record(self, service, details):
        result = service.get_card_payment_method_details(details.pk)

        assert result.pk == details.pk

    def test_get_details_returns_none_for_missing_record(self, service):
        result = service.get_card_payment_method_details(
            "00000000-0000-0000-0000-000000000000"
        )

        assert result is None

    def test_get_details_by_card_payment_method(self, service, details):
        result = service.get_card_payment_method_details_by_card_payment_method(
            details.card_payment_method_id
        )

        assert result.pk == details.pk

    def test_get_details_by_card_payment_method_returns_none(
        self,
        service,
    ):
        result = service.get_card_payment_method_details_by_card_payment_method(
            "00000000-0000-0000-0000-000000000000"
        )

        assert result is None


class TestCardPaymentMethodDetailsProductAndClassificationRetrieval:
    def test_get_by_product_code(self, service):
        details = make_details(card_product_code="GOLD-001")

        result = service.get_card_payment_method_details_by_product_code(
            " gold-001 "
        )

        assert details.pk in ids(result)

    def test_get_by_product_name(self, service):
        details = make_details(card_product_name="Premium Travel Rewards")

        result = service.get_card_payment_method_details_by_product_name(
            "travel rewards"
        )

        assert details.pk in ids(result)

    def test_get_by_card_level(self, service):
        details = make_details(
            card_level=CardPaymentMethodDetails.CardLevel.PLATINUM
        )

        result = service.get_card_payment_method_details_by_card_level(
            CardPaymentMethodDetails.CardLevel.PLATINUM
        )

        assert details.pk in ids(result)

    def test_get_by_issuer_segment(self, service):
        details = make_details(issuer_segment="Retail Banking")

        result = service.get_card_payment_method_details_by_issuer_segment(
            " retail banking "
        )

        assert details.pk in ids(result)

    def test_get_by_currency(self, service):
        details = make_details(card_currency_code="NGN")

        result = service.get_card_payment_method_details_by_currency(" ngn ")

        assert details.pk in ids(result)

    def test_get_by_region(self, service):
        details = make_details(card_region="West Africa")

        result = service.get_card_payment_method_details_by_region("west")

        assert details.pk in ids(result)


class TestCardPaymentMethodDetailsRelatedRetrieval:
    def test_get_by_card_network(self, service, details):
        network_id = details.card_payment_method.card_network_id

        result = service.get_card_payment_method_details_by_card_network(
            network_id
        )

        assert details.pk in ids(result)

    def test_get_by_card_issuer(self, service, details):
        issuer_id = details.card_payment_method.card_issuer_id

        result = service.get_card_payment_method_details_by_card_issuer(
            issuer_id
        )

        assert details.pk in ids(result)

    def test_get_by_issuing_country(self, service, details):
        country_code = (
            details.card_payment_method.issuing_country_code
        )

        if not country_code:
            pytest.skip("The card factory does not assign an issuing country.")

        result = service.get_card_payment_method_details_by_issuing_country(
            f" {country_code.lower()} "
        )

        assert details.pk in ids(result)


class TestCardPaymentMethodDetailsAuthenticationRetrieval:
    def test_get_with_3ds_support(self, service):
        details = make_details(
            is_3ds_supported=True,
            three_ds_version=(
                CardPaymentMethodDetails.ThreeDSVersion.V2_2
            ),
        )

        result = service.get_card_payment_method_details_with_3ds_support()

        assert details.pk in ids(result)

    def test_get_without_3ds_support(self, service):
        details = make_details(is_3ds_supported=False)

        result = service.get_card_payment_method_details_without_3ds_support()

        assert details.pk in ids(result)

    def test_get_by_3ds_version(self, service):
        details = make_details(
            is_3ds_supported=True,
            three_ds_version=(
                CardPaymentMethodDetails.ThreeDSVersion.V2_3
            ),
        )

        result = service.get_card_payment_method_details_by_3ds_version(
            CardPaymentMethodDetails.ThreeDSVersion.V2_3
        )

        assert details.pk in ids(result)

    def test_get_with_frictionless_authentication(self, service):
        details = make_details(
            is_3ds_supported=True,
            supports_frictionless_authentication=True,
        )

        result = (
            service
            .get_card_payment_method_details_with_frictionless_authentication()
        )

        assert details.pk in ids(result)

    def test_get_with_challenge_authentication(self, service):
        details = make_details(
            is_3ds_supported=True,
            supports_challenge_authentication=True,
        )

        result = (
            service
            .get_card_payment_method_details_with_challenge_authentication()
        )

        assert details.pk in ids(result)

    def test_get_with_any_3ds_authentication(self, service):
        details = make_details(
            is_3ds_supported=True,
            supports_frictionless_authentication=True,
        )

        result = service.get_card_payment_method_details_with_3ds_authentication()

        assert details.pk in ids(result)


class TestCardPaymentMethodDetailsTokenizationRetrieval:
    def test_get_with_network_tokenization(self, service):
        details = make_details(supports_network_tokenization=True)

        result = (
            service
            .get_card_payment_method_details_with_network_tokenization()
        )

        assert details.pk in ids(result)

    def test_get_without_network_tokenization(self, service):
        details = make_details(supports_network_tokenization=False)

        result = (
            service
            .get_card_payment_method_details_without_network_tokenization()
        )

        assert details.pk in ids(result)

    def test_get_by_token_assurance_level(self, service):
        details = make_details(
            supports_network_tokenization=True,
            token_assurance_level=(
                CardPaymentMethodDetails.TokenAssuranceLevel.HIGH
            ),
        )

        result = (
            service
            .get_card_payment_method_details_by_token_assurance_level(
                CardPaymentMethodDetails.TokenAssuranceLevel.HIGH
            )
        )

        assert details.pk in ids(result)

    def test_get_with_network_token_assurance(self, service):
        details = make_details(
            supports_network_tokenization=True,
            token_assurance_level=(
                CardPaymentMethodDetails.TokenAssuranceLevel.MEDIUM
            ),
        )

        result = (
            service
            .get_card_payment_method_details_with_network_token_assurance()
        )

        assert details.pk in ids(result)


class TestCardPaymentMethodDetailsTransactionCapabilities:
    @pytest.mark.parametrize(
        "field,service_method",
        [
            (
                "supports_recurring_transactions",
                "get_card_payment_method_details_with_recurring_transactions",
            ),
            (
                "supports_installment_transactions",
                "get_card_payment_method_details_with_installment_transactions",
            ),
            (
                "supports_stored_credentials",
                "get_card_payment_method_details_with_stored_credentials",
            ),
            (
                "supports_account_updater",
                "get_card_payment_method_details_with_account_updater",
            ),
        ],
    )
    def test_get_by_transaction_capability(
        self,
        service,
        field,
        service_method,
    ):
        details = make_details(**{field: True})

        result = getattr(service, service_method)()

        assert details.pk in ids(result)


class TestCardPaymentMethodDetailsWalletAndEnrichmentRetrieval:
    def test_get_by_digital_wallet(self, service):
        details = make_details(digital_wallet_provider="Apple Pay")

        result = service.get_card_payment_method_details_by_digital_wallet(
            " apple pay "
        )

        assert details.pk in ids(result)

    def test_get_with_digital_wallet(self, service):
        details = make_details(digital_wallet_provider="Google Pay")

        result = service.get_card_payment_method_details_with_digital_wallet()

        assert details.pk in ids(result)

    def test_get_with_enrichment_data_by_source(self, service):
        details = make_details(
            enrichment_source="Card Enrichment Provider"
        )

        result = service.get_card_payment_method_details_with_enrichment_data()

        assert details.pk in ids(result)

    def test_get_by_enrichment_source(self, service):
        details = make_details(enrichment_source="Provider Alpha")

        result = service.get_card_payment_method_details_by_enrichment_source(
            " provider alpha "
        )

        assert details.pk in ids(result)

    def test_get_enriched_since(self, service):
        timestamp = timezone.now()
        details = make_details(
            enrichment_timestamp=timestamp + timedelta(seconds=1)
        )

        result = service.get_card_payment_method_details_enriched_since(
            timestamp
        )

        assert details.pk in ids(result)


class TestCardPaymentMethodDetailsDateRetrieval:
    def test_get_created_between_includes_record(self, service, details):
        now = timezone.now()

        result = service.get_card_payment_method_details_created_between(
            details.created_at - timedelta(seconds=1),
            now + timedelta(seconds=1),
        )

        assert details.pk in ids(result)

    def test_get_created_between_rejects_reversed_range(
        self,
        service,
    ):
        start = timezone.now()
        end = start - timedelta(seconds=1)

        with pytest.raises(ValidationError) as exc_info:
            service.get_card_payment_method_details_created_between(
                start,
                end,
            )

        assert "date_range" in exc_info.value.message_dict

    def test_get_updated_since(self, service, details):
        timestamp = timezone.now() - timedelta(minutes=1)

        result = service.get_card_payment_method_details_updated_since(
            timestamp
        )

        assert details.pk in ids(result)


class TestCardPaymentMethodDetailsSearchAndFiltering:
    def test_search_matches_product_name(self, service):
        details = make_details(
            card_product_name="Distinctive Platinum Product"
        )

        result = service.search_card_payment_method_details("Distinctive")

        assert details.pk in ids(result)

    def test_search_matches_product_code(self, service):
        details = make_details(card_product_code="SEARCH-CODE-901")

        result = service.search_card_payment_method_details("SEARCH-CODE-901")

        assert details.pk in ids(result)

    def test_search_matches_related_card_last_four(self, service):
        details = make_details()
        last_four = details.card_payment_method.last_four

        if not last_four:
            pytest.skip("The card factory does not assign last_four.")

        result = service.search_card_payment_method_details(last_four)

        assert details.pk in ids(result)

    def test_search_returns_empty_queryset_for_blank_term(self, service):
        result = service.search_card_payment_method_details("   ")

        assert result.exists() is False

    def test_search_rejects_non_string_term(self, service):
        with pytest.raises(ValidationError) as exc_info:
            service.search_card_payment_method_details(None)

        assert "search_term" in exc_info.value.message_dict

    def test_filter_can_use_supplied_queryset(self, service):
        first = make_details(card_product_code="FILTER-A")
        second = make_details(card_product_code="FILTER-B")

        result = service.filter_card_payment_method_details(
            CardPaymentMethodDetails.objects.filter(pk=first.pk),
            card_product_code="FILTER-A",
        )

        assert ids(result) == {first.pk}
        assert second.pk not in ids(result)

    def test_filter_by_card_payment_method(self, service, details):
        result = service.filter_card_payment_method_details(
            card_payment_method_id=details.card_payment_method_id
        )

        assert ids(result) == {details.pk}

    def test_filter_by_network(self, service, details):
        result = service.filter_card_payment_method_details(
            card_network_id=details.card_payment_method.card_network_id
        )

        assert details.pk in ids(result)

    def test_filter_by_issuer(self, service, details):
        result = service.filter_card_payment_method_details(
            card_issuer_id=details.card_payment_method.card_issuer_id
        )

        assert details.pk in ids(result)

    def test_filter_by_classification_and_product(self, service):
        details = make_details(
            card_level=CardPaymentMethodDetails.CardLevel.GOLD,
            card_product_code="FILTER-GOLD",
        )

        result = service.filter_card_payment_method_details(
            card_level=CardPaymentMethodDetails.CardLevel.GOLD,
            card_product_code=" filter-gold ",
        )

        assert details.pk in ids(result)

    def test_filter_by_currency_and_region(self, service):
        details = make_details(
            card_currency_code="NGN",
            card_region="West Africa",
        )

        result = service.filter_card_payment_method_details(
            currency_code=" ngn ",
            region="west",
        )

        assert details.pk in ids(result)

    def test_filter_preserves_explicit_false_boolean_values(self, service):
        details = make_details(
            is_3ds_supported=False,
            supports_frictionless_authentication=False,
            supports_challenge_authentication=False,
            supports_recurring_transactions=False,
            supports_installment_transactions=False,
            supports_stored_credentials=False,
            supports_account_updater=False,
            supports_network_tokenization=False,
        )

        result = service.filter_card_payment_method_details(
            is_3ds_supported=False,
            supports_frictionless_authentication=False,
            supports_challenge_authentication=False,
            supports_recurring_transactions=False,
            supports_installment_transactions=False,
            supports_stored_credentials=False,
            supports_account_updater=False,
            supports_network_tokenization=False,
        )

        assert details.pk in ids(result)

    def test_filter_by_3ds_version(self, service):
        details = make_details(
            is_3ds_supported=True,
            three_ds_version=(
                CardPaymentMethodDetails.ThreeDSVersion.V2_1
            ),
        )

        result = service.filter_card_payment_method_details(
            three_ds_version=CardPaymentMethodDetails.ThreeDSVersion.V2_1
        )

        assert details.pk in ids(result)

    def test_filter_by_token_assurance(self, service):
        details = make_details(
            supports_network_tokenization=True,
            token_assurance_level=(
                CardPaymentMethodDetails.TokenAssuranceLevel.HIGH
            ),
        )

        result = service.filter_card_payment_method_details(
            token_assurance_level=(
                CardPaymentMethodDetails.TokenAssuranceLevel.HIGH
            )
        )

        assert details.pk in ids(result)

    def test_filter_by_wallet_and_enrichment_source(self, service):
        details = make_details(
            digital_wallet_provider="Apple Pay",
            enrichment_source="Provider Beta",
        )

        result = service.filter_card_payment_method_details(
            digital_wallet_provider="apple pay",
            enrichment_source="provider beta",
        )

        assert details.pk in ids(result)

    def test_filter_by_enrichment_presence(self, service):
        enriched = make_details(enrichment_source="Provider Gamma")
        unenriched = make_details()

        enriched_result = service.filter_card_payment_method_details(
            has_enrichment_data=True
        )
        unenriched_result = service.filter_card_payment_method_details(
            has_enrichment_data=False
        )

        assert enriched.pk in ids(enriched_result)
        assert unenriched.pk in ids(unenriched_result)
        assert unenriched.pk not in ids(enriched_result)
        assert enriched.pk not in ids(unenriched_result)

    def test_filter_by_date_boundaries(self, service, details):
        before = details.created_at - timedelta(seconds=1)
        after = details.created_at + timedelta(seconds=1)

        result = service.filter_card_payment_method_details(
            created_after=before,
            created_before=after,
            updated_after=before,
            updated_before=after,
        )

        assert details.pk in ids(result)


class TestCardPaymentMethodDetailsCountsChoicesAndOrdering:
    def test_count_all_details(self, service, details):
        assert service.get_card_payment_method_details_count() >= 1

    def test_count_supplied_queryset(self, service):
        first = make_details()
        second = make_details()

        queryset = CardPaymentMethodDetails.objects.filter(pk=first.pk)

        assert service.get_card_payment_method_details_count(
            queryset
        ) == 1
        assert second.pk not in ids(queryset)

    def test_get_card_level_choices(self, service):
        result = service.get_card_payment_method_details_by_card_levels()

        assert result == [
            value
            for value, _label in CardPaymentMethodDetails.CardLevel.choices
        ]

    def test_get_3ds_version_choices(self, service):
        result = service.get_card_payment_method_details_by_3ds_versions()

        assert result == [
            value
            for value, _label in CardPaymentMethodDetails.ThreeDSVersion.choices
        ]

    def test_get_token_assurance_choices(self, service):
        result = (
            service
            .get_card_payment_method_details_by_token_assurance_levels()
        )

        assert result == [
            value
            for value, _label in (
                CardPaymentMethodDetails.TokenAssuranceLevel.choices
            )
        ]

    def test_order_by_product_name(self, service):
        first = make_details(card_product_name="Alpha Product")
        second = make_details(card_product_name="Zulu Product")

        result = list(
            service.get_card_payment_method_details_ordered_by_product_name()
        )

        result_ids = [item.pk for item in result]

        assert result_ids.index(first.pk) < result_ids.index(second.pk)

    def test_order_by_card_level(self, service):
        classic = make_details(
            card_level=CardPaymentMethodDetails.CardLevel.CLASSIC,
            card_product_name="Classic",
        )
        platinum = make_details(
            card_level=CardPaymentMethodDetails.CardLevel.PLATINUM,
            card_product_name="Platinum",
        )

        result = list(
            service.get_card_payment_method_details_ordered_by_card_level()
        )

        result_ids = [item.pk for item in result]

        assert result_ids.index(classic.pk) < result_ids.index(platinum.pk)

    def test_order_by_enrichment_timestamp(self, service):
        older = make_details(
            enrichment_timestamp=timezone.now() - timedelta(days=2)
        )
        newer = make_details(
            enrichment_timestamp=timezone.now() - timedelta(days=1)
        )

        result = list(
            service
            .get_card_payment_method_details_ordered_by_enrichment_timestamp()
        )

        result_ids = [item.pk for item in result]

        assert result_ids.index(newer.pk) < result_ids.index(older.pk)