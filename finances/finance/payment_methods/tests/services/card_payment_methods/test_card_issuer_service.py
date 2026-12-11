import pytest
from django.core.exceptions import ValidationError

from core.finance.payment_methods.models.card_payment_methods.card_issuer import (
    CardIssuer,
)
from core.finance.payment_methods.services.card_payment_methods.card_issuer_service import (
    activate_card_issuer,
    card_issuer_already_exists,
    change_card_issuer_status,
    count_card_issuers,
    create_card_issuer,
    deactivate_card_issuer,
    delete_card_issuer,
    get_card_issuer,
    get_card_issuer_by_institution_code,
    get_card_issuer_by_network_and_code,
    get_card_issuer_by_slug_value,
    get_card_issuer_by_slug_value_or_raise,
    get_card_issuer_list_queryset,
    get_card_issuer_or_raise,
    get_or_create_card_issuer,
    get_supported_card_issuer_types,
    list_active_card_issuers,
    list_available_card_issuers,
    list_card_issuers,
    list_card_issuers_by_type,
    list_card_issuers_for_country,
    list_card_issuers_for_network,
    list_card_issuers_supporting_contactless,
    list_card_issuers_supporting_international_cards,
    list_card_issuers_supporting_product,
    list_card_issuers_supporting_virtual_cards,
    list_verified_card_issuers,
    unverify_card_issuer,
    update_card_issuer,
    verify_card_issuer,
)
from core.finance.payment_methods.tests.factories.card_issuer_factory import (
    CardIssuerFactory,
)


@pytest.fixture
def card_issuer():
    return CardIssuerFactory.create()


@pytest.fixture
def card_network(card_issuer):
    return card_issuer.card_network


def create_issuer(card_network, **kwargs):
    defaults = {
        "card_network": card_network,
        "name": "Test Financial Institution",
        "code": "TEST",
        "country_code": "NG",
        "is_active": True,
        "is_verified": True,
    }
    defaults.update(kwargs)
    return CardIssuerFactory.create(**defaults)


@pytest.mark.django_db
class TestCreateCardIssuer:
    def test_creates_issuer(self, card_network):
        issuer = create_card_issuer(
            card_network=card_network,
            name="New Financial Institution",
            code="NEW",
            country_code="NG",
            country_name="Nigeria",
            issuer_type=CardIssuer.IssuerType.BANK,
            is_verified=True,
        )

        assert issuer.pk is not None
        assert issuer.name == "New Financial Institution"
        assert issuer.code == "NEW"
        assert issuer.country_code == "NG"
        assert issuer.display_name == issuer.name
        assert issuer.slug
        assert CardIssuer.objects.filter(pk=issuer.pk).exists()

    def test_model_normalization_is_applied(self, card_network):
        issuer = create_card_issuer(
            card_network=card_network,
            name="  Example Bank  ",
            code="  exb  ",
            country_code=" ng ",
            display_name="  Example  ",
        )

        assert issuer.name == "Example Bank"
        assert issuer.code == "EXB"
        assert issuer.country_code == "NG"
        assert issuer.display_name == "Example"

    def test_invalid_data_raises_validation_error(self, card_network):
        with pytest.raises(ValidationError):
            create_card_issuer(
                card_network=card_network,
                name="",
                code="INVALID",
                country_code="NG",
            )

    def test_duplicate_network_country_code_is_rejected(
        self,
        card_issuer,
    ):
        with pytest.raises(ValidationError):
            create_card_issuer(
                card_network=card_issuer.card_network,
                name="Duplicate Institution",
                code=card_issuer.code,
                country_code=card_issuer.country_code,
            )


@pytest.mark.django_db
class TestGetOrCreateCardIssuer:
    def test_creates_issuer_when_missing(self, card_network):
        issuer, created = get_or_create_card_issuer(
            card_network_id=card_network.pk,
            country_code="ng",
            code="NEWBANK",
            defaults={
                "name": "New Bank",
                "issuer_type": CardIssuer.IssuerType.BANK,
                "is_verified": True,
            },
        )

        assert created is True
        assert issuer.card_network_id == card_network.pk
        assert issuer.country_code == "NG"
        assert issuer.code == "NEWBANK"
        assert issuer.name == "New Bank"

    def test_returns_existing_issuer_without_creating_another(
        self,
        card_issuer,
    ):
        issuer, created = get_or_create_card_issuer(
            card_network_id=card_issuer.card_network_id,
            country_code=card_issuer.country_code.lower(),
            code=card_issuer.code.lower(),
            defaults={"name": "A Different Name"},
        )

        assert created is False
        assert issuer.pk == card_issuer.pk
        assert CardIssuer.objects.filter(
            card_network_id=card_issuer.card_network_id,
            country_code=card_issuer.country_code,
            code=card_issuer.code,
        ).count() == 1

    @pytest.mark.parametrize(
        ("kwargs", "field"),
        [
            (
                {
                    "card_network_id": None,
                    "country_code": "NG",
                    "code": "ABC",
                },
                "card_network",
            ),
            (
                {
                    "card_network_id": "network-id",
                    "country_code": " ",
                    "code": "ABC",
                },
                "country_code",
            ),
            (
                {
                    "card_network_id": "network-id",
                    "country_code": "NG",
                    "code": " ",
                },
                "code",
            ),
        ],
    )
    def test_rejects_missing_lookup_values(self, kwargs, field):
        with pytest.raises(ValidationError) as exc_info:
            get_or_create_card_issuer(**kwargs)

        assert field in exc_info.value.message_dict


@pytest.mark.django_db
class TestUpdateCardIssuer:
    def test_updates_mutable_fields(self, card_issuer):
        updated = update_card_issuer(
            card_issuer.pk,
            updates={
                "name": "Updated Institution",
                "display_name": "Updated Display",
                "description": "Updated description",
                "is_verified": True,
                "supports_virtual_cards": True,
            },
        )

        card_issuer.refresh_from_db()

        assert updated.pk == card_issuer.pk
        assert card_issuer.name == "Updated Institution"
        assert card_issuer.display_name == "Updated Display"
        assert card_issuer.description == "Updated description"
        assert card_issuer.is_verified is True
        assert card_issuer.supports_virtual_cards is True

    def test_updates_card_network(self, card_issuer):
        updated = update_card_issuer(
            card_issuer.pk,
            updates={"card_network": card_issuer.card_network},
        )

        assert updated.card_network_id == card_issuer.card_network_id

    def test_rejects_non_dictionary_updates(self, card_issuer):
        with pytest.raises(ValidationError) as exc_info:
            update_card_issuer(card_issuer.pk, updates=[])

        assert "updates" in exc_info.value.message_dict

    def test_rejects_unsupported_fields(self, card_issuer):
        with pytest.raises(ValidationError) as exc_info:
            update_card_issuer(
                card_issuer.pk,
                updates={"created_at": card_issuer.created_at},
            )

        assert "updates" in exc_info.value.message_dict
        assert "created_at" in str(exc_info.value)

    def test_rejects_invalid_model_data(self, card_issuer):
        original_name = card_issuer.name

        with pytest.raises(ValidationError):
            update_card_issuer(
                card_issuer.pk,
                updates={
                    "name": " ",
                    "supports_credit": False,
                    "supports_debit": False,
                    "supports_prepaid": False,
                },
            )

        card_issuer.refresh_from_db()
        assert card_issuer.name == original_name

    def test_missing_issuer_raises_does_not_exist(self):
        with pytest.raises(CardIssuer.DoesNotExist):
            update_card_issuer(
                "00000000-0000-0000-0000-000000000000",
                updates={"name": "Missing"},
            )


@pytest.mark.django_db
class TestCardIssuerStatusOperations:
    def test_change_status_deactivates_issuer(self, card_issuer):
        issuer = change_card_issuer_status(
            card_issuer.pk,
            is_active=False,
        )

        card_issuer.refresh_from_db()
        assert issuer.is_active is False
        assert card_issuer.is_active is False

    def test_change_status_activates_issuer(self, card_issuer):
        card_issuer.is_active = False
        card_issuer.save()

        issuer = change_card_issuer_status(
            card_issuer.pk,
            is_active=True,
        )

        assert issuer.is_active is True

    @pytest.mark.parametrize("value", ["true", 1, None, "false"])
    def test_rejects_non_boolean_status(self, card_issuer, value):
        with pytest.raises(ValidationError) as exc_info:
            change_card_issuer_status(
                card_issuer.pk,
                is_active=value,
            )

        assert "is_active" in exc_info.value.message_dict

    def test_activate_card_issuer(self, card_issuer):
        card_issuer.is_active = False
        card_issuer.save()

        issuer = activate_card_issuer(card_issuer.pk)

        assert issuer.is_active is True

    def test_deactivate_card_issuer(self, card_issuer):
        issuer = deactivate_card_issuer(card_issuer.pk)

        assert issuer.is_active is False

    def test_verify_card_issuer(self, card_issuer):
        card_issuer.is_verified = False
        card_issuer.save()

        issuer = verify_card_issuer(card_issuer.pk)

        card_issuer.refresh_from_db()
        assert issuer.is_verified is True
        assert card_issuer.is_verified is True

    def test_unverify_card_issuer(self, card_issuer):
        issuer = unverify_card_issuer(card_issuer.pk)

        card_issuer.refresh_from_db()
        assert issuer.is_verified is False
        assert card_issuer.is_verified is False

    def test_missing_issuer_status_change_raises(self):
        with pytest.raises(CardIssuer.DoesNotExist):
            activate_card_issuer(
                "00000000-0000-0000-0000-000000000000"
            )


@pytest.mark.django_db
class TestDeleteCardIssuer:
    def test_deletes_issuer_and_returns_delete_result(self, card_issuer):
        issuer_id = card_issuer.pk

        deleted_count, deleted_objects = delete_card_issuer(issuer_id)

        assert deleted_count >= 1
        assert (
            deleted_objects.get(
                "core_payment_method.CardIssuer",
                deleted_objects.get(
                    "core_finance.CardIssuer",
                    0,
                ),
            )
            >= 1
            or deleted_count >= 1
        )
        assert not CardIssuer.objects.filter(pk=issuer_id).exists()

    def test_missing_issuer_raises_does_not_exist(self):
        with pytest.raises(CardIssuer.DoesNotExist):
            delete_card_issuer(
                "00000000-0000-0000-0000-000000000000"
            )


@pytest.mark.django_db
class TestCardIssuerRetrieval:
    def test_get_card_issuer_returns_record(self, card_issuer):
        issuer = get_card_issuer(card_issuer.pk)

        assert issuer.pk == card_issuer.pk

    def test_get_card_issuer_returns_none_for_missing_id(self):
        assert (
            get_card_issuer("00000000-0000-0000-0000-000000000000")
            is None
        )

    def test_get_card_issuer_returns_none_for_empty_id(self):
        assert get_card_issuer(None) is None

    def test_get_card_issuer_or_raise_returns_record(self, card_issuer):
        issuer = get_card_issuer_or_raise(card_issuer.pk)

        assert issuer.pk == card_issuer.pk

    def test_get_card_issuer_or_raise_raises_for_missing_id(self):
        with pytest.raises(CardIssuer.DoesNotExist):
            get_card_issuer_or_raise(
                "00000000-0000-0000-0000-000000000000"
            )

    def test_get_by_slug_returns_record(self, card_issuer):
        issuer = get_card_issuer_by_slug_value(card_issuer.slug)

        assert issuer.pk == card_issuer.pk

    def test_get_by_slug_returns_none_for_missing_slug(self):
        assert get_card_issuer_by_slug_value("missing-issuer") is None

    def test_get_by_slug_returns_none_for_empty_slug(self):
        assert get_card_issuer_by_slug_value("") is None

    def test_get_by_slug_or_raise_returns_record(self, card_issuer):
        issuer = get_card_issuer_by_slug_value_or_raise(
            card_issuer.slug
        )

        assert issuer.pk == card_issuer.pk

    def test_get_by_slug_or_raise_raises_for_missing_slug(self):
        with pytest.raises(CardIssuer.DoesNotExist):
            get_card_issuer_by_slug_value_or_raise("missing-issuer")

    def test_get_by_network_and_code(self, card_issuer):
        issuer = get_card_issuer_by_network_and_code(
            card_network_id=card_issuer.card_network_id,
            country_code=card_issuer.country_code.lower(),
            code=card_issuer.code.lower(),
        )

        assert issuer.pk == card_issuer.pk

    def test_get_by_institution_code(self, card_issuer):
        issuer = get_card_issuer_by_institution_code(
            card_issuer.code.lower(),
            country_code=card_issuer.country_code.lower(),
            card_network_id=card_issuer.card_network_id,
        )

        assert issuer.pk == card_issuer.pk

    def test_get_by_institution_code_without_network(self, card_issuer):
        issuer = get_card_issuer_by_institution_code(
            card_issuer.code,
            country_code=card_issuer.country_code,
        )

        assert issuer.pk == card_issuer.pk


@pytest.mark.django_db
class TestCardIssuerListing:
    def test_list_card_issuers_returns_filtered_queryset(
        self,
        card_network,
    ):
        matching = create_issuer(
            card_network,
            name="Matching Institution",
            code="MATCH",
            country_code="NG",
        )
        create_issuer(
            card_network,
            name="Other Institution",
            code="OTHER",
            country_code="GH",
        )

        results = list_card_issuers(
            country_code="ng",
            is_active=True,
            is_verified=True,
        )

        assert list(results) == [matching]

    def test_list_card_issuers_supports_all_filters(
        self,
        card_network,
    ):
        issuer = create_issuer(
            card_network,
            name="Filtered Institution",
            code="FILTER",
            country_code="NG",
            issuer_type=CardIssuer.IssuerType.FINTECH,
            supports_credit=True,
            supports_debit=False,
            supports_prepaid=True,
            supports_virtual_cards=True,
            supports_contactless=False,
            supports_international_cards=True,
        )

        results = list_card_issuers(
            card_network_id=card_network.pk,
            country_code="NG",
            issuer_type=CardIssuer.IssuerType.FINTECH,
            is_active=True,
            is_verified=True,
            supports_credit=True,
            supports_debit=False,
            supports_prepaid=True,
            supports_virtual_cards=True,
            supports_contactless=False,
            supports_international_cards=True,
        )

        assert list(results) == [issuer]

    def test_list_card_issuers_searches_issuer_fields(
        self,
        card_network,
    ):
        issuer = create_issuer(
            card_network,
            name="Distinctive Search Bank",
            display_name="Distinctive Customer Name",
            code="DSB",
            country_code="NG",
            description="Specialized search description",
            country_name="Nigeria",
        )

        for term in (
            "Distinctive Search",
            "Distinctive Customer",
            "DSB",
            "Specialized search",
            "Nigeria",
            "NG",
            issuer.slug,
        ):
            assert issuer in list_card_issuers(search=term)

    def test_list_card_issuers_searches_network_fields(
        self,
        card_network,
        card_issuer,
    ):
        assert card_issuer in list_card_issuers(
            search=card_network.code
        )
        assert card_issuer in list_card_issuers(
            search=card_network.name
        )
        assert card_issuer in list_card_issuers(
            search=card_network.display_name
        )

    def test_list_card_issuers_ignores_blank_search(
        self,
        card_issuer,
    ):
        assert card_issuer in list_card_issuers(search="   ")

    def test_get_list_queryset_returns_queryset(self, card_issuer):
        queryset = get_card_issuer_list_queryset(
            card_network_id=card_issuer.card_network_id
        )

        assert queryset.model is CardIssuer
        assert card_issuer in queryset

    def test_queryset_selects_related_network(self, card_issuer):
        queryset = get_card_issuer_list_queryset()

        issuer = queryset.get(pk=card_issuer.pk)
        assert issuer.card_network.pk == card_issuer.card_network_id

    def test_list_ordering_is_forwarded(self, card_network):
        first = create_issuer(
            card_network,
            name="Alpha Institution",
            code="ALPHA",
            country_code="NG",
        )
        second = create_issuer(
            card_network,
            name="Zulu Institution",
            code="ZULU",
            country_code="GH",
        )

        results = list(list_card_issuers(order_by="name"))

        assert results.index(first) < results.index(second)


@pytest.mark.django_db
class TestCardIssuerStatusListings:
    def test_list_active_card_issuers(self, card_network):
        active = create_issuer(
            card_network,
            name="Active Institution",
            code="ACTIVE",
            country_code="NG",
            is_active=True,
        )
        create_issuer(
            card_network,
            name="Inactive Institution",
            code="INACTIVE",
            country_code="GH",
            is_active=False,
        )

        assert list(list_active_card_issuers()) == [active]

    def test_list_verified_card_issuers(self, card_network):
        verified = create_issuer(
            card_network,
            name="Verified Institution",
            code="VERIFIED",
            country_code="NG",
            is_verified=True,
        )
        create_issuer(
            card_network,
            name="Unverified Institution",
            code="UNVERIFIED",
            country_code="GH",
            is_verified=False,
        )

        assert list(list_verified_card_issuers()) == [verified]

    def test_list_available_card_issuers(self, card_network):
        available = create_issuer(
            card_network,
            name="Available Institution",
            code="AVAILABLE",
            country_code="NG",
            is_active=True,
            is_verified=True,
        )
        create_issuer(
            card_network,
            name="Inactive Institution",
            code="INACTIVE",
            country_code="GH",
            is_active=False,
            is_verified=True,
        )
        create_issuer(
            card_network,
            name="Unverified Institution",
            code="UNVERIFIED",
            country_code="KE",
            is_active=True,
            is_verified=False,
        )

        assert list(list_available_card_issuers()) == [available]


@pytest.mark.django_db
class TestCardIssuerGroupedListings:
    def test_list_for_network(self, card_network):
        issuer = create_issuer(
            card_network,
            name="Network Institution",
            code="NETWORK",
            country_code="NG",
        )

        results = list_card_issuers_for_network(card_network.pk)

        assert list(results) == [issuer]

    def test_list_for_network_can_filter_country_and_status(
        self,
        card_network,
    ):
        matching = create_issuer(
            card_network,
            name="Matching Network Institution",
            code="MATCH",
            country_code="NG",
            is_active=True,
            is_verified=True,
        )
        create_issuer(
            card_network,
            name="Inactive Network Institution",
            code="INACTIVE",
            country_code="NG",
            is_active=False,
            is_verified=True,
        )

        results = list_card_issuers_for_network(
            card_network.pk,
            country_code="ng",
            active_only=True,
            verified_only=True,
        )

        assert list(results) == [matching]

    def test_list_for_country(self, card_network):
        issuer = create_issuer(
            card_network,
            name="Country Institution",
            code="COUNTRY",
            country_code="NG",
        )

        results = list_card_issuers_for_country("ng")

        assert list(results) == [issuer]

    def test_list_for_country_can_filter_network_and_status(
        self,
        card_network,
    ):
        issuer = create_issuer(
            card_network,
            name="Country Filter Institution",
            code="COUNTRYFILTER",
            country_code="NG",
            is_active=True,
            is_verified=True,
        )
        create_issuer(
            card_network,
            name="Inactive Country Institution",
            code="COUNTRYINACTIVE",
            country_code="NG",
            is_active=False,
            is_verified=True,
        )

        results = list_card_issuers_for_country(
            "NG",
            card_network_id=card_network.pk,
            active_only=True,
            verified_only=True,
        )

        assert list(results) == [issuer]

    def test_list_by_type(self, card_network):
        fintech = create_issuer(
            card_network,
            name="Fintech Institution",
            code="FINTECH",
            country_code="NG",
            issuer_type=CardIssuer.IssuerType.FINTECH,
        )
        create_issuer(
            card_network,
            name="Bank Institution",
            code="BANK",
            country_code="GH",
            issuer_type=CardIssuer.IssuerType.BANK,
        )

        results = list_card_issuers_by_type(
            CardIssuer.IssuerType.FINTECH
        )

        assert list(results) == [fintech]

    def test_list_by_type_can_filter_country_and_status(
        self,
        card_network,
    ):
        issuer = create_issuer(
            card_network,
            name="Verified Fintech",
            code="VFINTECH",
            country_code="NG",
            issuer_type=CardIssuer.IssuerType.FINTECH,
            is_active=True,
            is_verified=True,
        )
        create_issuer(
            card_network,
            name="Unverified Fintech",
            code="UFINTECH",
            country_code="NG",
            issuer_type=CardIssuer.IssuerType.FINTECH,
            is_active=True,
            is_verified=False,
        )

        results = list_card_issuers_by_type(
            CardIssuer.IssuerType.FINTECH,
            country_code="NG",
            active_only=True,
            verified_only=True,
        )

        assert list(results) == [issuer]


@pytest.mark.django_db
class TestCardIssuerProductCapabilities:
    @pytest.mark.parametrize(
        ("product_type", "field_name"),
        [
            ("credit", "supports_credit"),
            ("debit", "supports_debit"),
            ("prepaid", "supports_prepaid"),
        ],
    )
    def test_list_supporting_product(
        self,
        card_network,
        product_type,
        field_name,
    ):
        issuer = create_issuer(
            card_network,
            name=f"{product_type.title()} Institution",
            code=f"{product_type.upper()}",
            country_code="NG",
            supports_credit=False,
            supports_debit=False,
            supports_prepaid=False,
            **{field_name: True},
        )

        results = list_card_issuers_supporting_product(product_type)

        assert list(results) == [issuer]

    @pytest.mark.parametrize(
        "product_type",
        ["CREDIT", " Debit ", "Prepaid"],
    )
    def test_product_type_is_case_and_whitespace_insensitive(
        self,
        card_network,
        product_type,
    ):
        normalized = product_type.strip().lower()
        field_name = f"supports_{normalized}"

        issuer = create_issuer(
            card_network,
            name=f"{normalized.title()} Provider",
            code=f"{normalized.upper()}PROVIDER",
            country_code="NG",
            supports_credit=False,
            supports_debit=False,
            supports_prepaid=False,
            **{field_name: True},
        )

        assert issuer in list_card_issuers_supporting_product(
            product_type
        )

    @pytest.mark.parametrize("product_type", ["", "charge", None, 1])
    def test_invalid_product_type_raises(self, product_type):
        with pytest.raises(ValueError):
            list_card_issuers_supporting_product(product_type)

    def test_product_listing_available_only(
        self,
        card_network,
    ):
        available = create_issuer(
            card_network,
            name="Available Debit Provider",
            code="AVDEBIT",
            country_code="NG",
            supports_debit=True,
            is_active=True,
            is_verified=True,
        )
        create_issuer(
            card_network,
            name="Inactive Debit Provider",
            code="INDEBIT",
            country_code="GH",
            supports_debit=True,
            is_active=False,
            is_verified=True,
        )

        results = list_card_issuers_supporting_product(
            "debit",
            available_only=True,
        )

        assert list(results) == [available]

    def test_list_supporting_virtual_cards(self, card_network):
        issuer = create_issuer(
            card_network,
            name="Virtual Card Provider",
            code="VIRTUAL",
            country_code="NG",
            supports_virtual_cards=True,
        )
        create_issuer(
            card_network,
            name="Physical Card Provider",
            code="PHYSICAL",
            country_code="GH",
            supports_virtual_cards=False,
        )

        assert list(list_card_issuers_supporting_virtual_cards()) == [
            issuer
        ]

    def test_virtual_cards_available_only(self, card_network):
        available = create_issuer(
            card_network,
            name="Available Virtual Provider",
            code="AVIRTUAL",
            country_code="NG",
            supports_virtual_cards=True,
            is_active=True,
            is_verified=True,
        )
        create_issuer(
            card_network,
            name="Inactive Virtual Provider",
            code="IVIRTUAL",
            country_code="GH",
            supports_virtual_cards=True,
            is_active=False,
            is_verified=True,
        )

        results = list_card_issuers_supporting_virtual_cards(
            available_only=True
        )

        assert list(results) == [available]

    def test_list_supporting_contactless(self, card_network):
        issuer = create_issuer(
            card_network,
            name="Contactless Provider",
            code="CONTACT",
            country_code="NG",
            supports_contactless=True,
        )
        create_issuer(
            card_network,
            name="Non Contactless Provider",
            code="NOCONTACT",
            country_code="GH",
            supports_contactless=False,
        )

        assert list(list_card_issuers_supporting_contactless()) == [
            issuer
        ]

    def test_contactless_available_only(self, card_network):
        available = create_issuer(
            card_network,
            name="Available Contactless Provider",
            code="ACONTACT",
            country_code="NG",
            supports_contactless=True,
            is_active=True,
            is_verified=True,
        )
        create_issuer(
            card_network,
            name="Unverified Contactless Provider",
            code="UCONTACT",
            country_code="GH",
            supports_contactless=True,
            is_active=True,
            is_verified=False,
        )

        results = list_card_issuers_supporting_contactless(
            available_only=True
        )

        assert list(results) == [available]

    def test_list_supporting_international_cards(self, card_network):
        issuer = create_issuer(
            card_network,
            name="International Provider",
            code="INTERNATIONAL",
            country_code="NG",
            supports_international_cards=True,
        )
        create_issuer(
            card_network,
            name="Domestic Provider",
            code="DOMESTIC",
            country_code="GH",
            supports_international_cards=False,
        )

        assert list(
            list_card_issuers_supporting_international_cards()
        ) == [issuer]

    def test_international_cards_available_only(self, card_network):
        available = create_issuer(
            card_network,
            name="Available International Provider",
            code="AINTERNATIONAL",
            country_code="NG",
            supports_international_cards=True,
            is_active=True,
            is_verified=True,
        )
        create_issuer(
            card_network,
            name="Inactive International Provider",
            code="IINTERNATIONAL",
            country_code="GH",
            supports_international_cards=True,
            is_active=False,
            is_verified=True,
        )

        results = list(
            list_card_issuers_supporting_international_cards(
                available_only=True
            )
        )

        assert results == [available]


@pytest.mark.django_db
class TestCardIssuerCountsAndExistence:
    def test_count_all_card_issuers(self, card_network):
        create_issuer(
            card_network,
            name="Count Institution One",
            code="COUNT1",
            country_code="NG",
        )
        create_issuer(
            card_network,
            name="Count Institution Two",
            code="COUNT2",
            country_code="GH",
        )

        assert count_card_issuers() == 2

    def test_count_with_filters(self, card_network):
        create_issuer(
            card_network,
            name="Matching Count Institution",
            code="MATCHCOUNT",
            country_code="NG",
            issuer_type=CardIssuer.IssuerType.BANK,
            is_active=True,
            is_verified=True,
        )
        create_issuer(
            card_network,
            name="Nonmatching Count Institution",
            code="OTHERCOUNT",
            country_code="NG",
            issuer_type=CardIssuer.IssuerType.FINTECH,
            is_active=False,
            is_verified=False,
        )

        assert count_card_issuers(
            card_network_id=card_network.pk,
            country_code="ng",
            issuer_type=CardIssuer.IssuerType.BANK,
            is_active=True,
            is_verified=True,
        ) == 1

    def test_exists_returns_true_for_existing_combination(
        self,
        card_issuer,
    ):
        assert card_issuer_already_exists(
            code=card_issuer.code.lower(),
            country_code=card_issuer.country_code.lower(),
            card_network_id=card_issuer.card_network_id,
        )

    def test_exists_returns_false_for_missing_combination(
        self,
        card_issuer,
    ):
        assert not card_issuer_already_exists(
            code="MISSING",
            country_code=card_issuer.country_code,
            card_network_id=card_issuer.card_network_id,
        )

    def test_exists_can_exclude_current_issuer(self, card_issuer):
        assert not card_issuer_already_exists(
            code=card_issuer.code,
            country_code=card_issuer.country_code,
            card_network_id=card_issuer.card_network_id,
            exclude_id=card_issuer.pk,
        )

    def test_exists_returns_false_for_missing_arguments(self):
        assert not card_issuer_already_exists(
            code="",
            country_code="NG",
            card_network_id="network-id",
        )
        assert not card_issuer_already_exists(
            code="ABC",
            country_code="",
            card_network_id="network-id",
        )
        assert not card_issuer_already_exists(
            code="ABC",
            country_code="NG",
            card_network_id=None,
        )


@pytest.mark.django_db
class TestCardIssuerTypeChoices:
    def test_returns_model_issuer_type_choices(self):
        assert get_supported_card_issuer_types() == (
            CardIssuer.IssuerType.choices
        )