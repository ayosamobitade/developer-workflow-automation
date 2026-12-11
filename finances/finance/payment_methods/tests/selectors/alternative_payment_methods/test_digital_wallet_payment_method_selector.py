import pytest
from django.db.models import QuerySet

from core.finance.payment_methods.models.alternative_payment_methods.digital_wallet_payment_method import (
    DigitalWalletPaymentMethod,
)
from core.finance.payment_methods.selectors.alternative_payment_methods.digital_wallet_payment_method_selector import (
    DigitalWalletPaymentMethodSelector,
)
from core.finance.payment_methods.tests.factories.digital_wallet_payment_method_factory import (
    DigitalWalletPaymentMethodFactory,
)
from core.finance.payment_methods.tests.factories.alternative_payment_method_details_factory import (
    PaymentMethodFactory,
)

pytestmark = pytest.mark.django_db

Wallet = DigitalWalletPaymentMethod
Provider = Wallet.WalletProvider
WalletType = Wallet.WalletType
Selector = DigitalWalletPaymentMethodSelector


class TestDigitalWalletPaymentMethodSelectorBase:
    def test_get_queryset_returns_queryset(self):
        queryset = Selector.get_queryset()

        assert isinstance(queryset, QuerySet)
        assert queryset.model is Wallet

    def test_get_queryset_selects_related_payment_method(self):
        wallet = DigitalWalletPaymentMethodFactory()

        with pytest.django.assertNumQueries(1):
            result = Selector.get_queryset().get(pk=wallet.pk)
            assert result.payment_method.pk == wallet.payment_method.pk

    def test_get_queryset_selects_related_payment_method_type(self):
        wallet = DigitalWalletPaymentMethodFactory()

        with pytest.django.assertNumQueries(1):
            result = Selector.get_queryset().get(pk=wallet.pk)
            payment_method_type = result.payment_method.payment_method_type
            assert payment_method_type.pk == wallet.payment_method.payment_method_type_id

    def test_get_queryset_selects_related_payment_method_provider(self):
        wallet = DigitalWalletPaymentMethodFactory()

        with pytest.django.assertNumQueries(1):
            result = Selector.get_queryset().get(pk=wallet.pk)
            assert result.payment_method.provider_id == wallet.payment_method.provider_id

    def test_get_queryset_returns_all_wallets(self):
        wallets = DigitalWalletPaymentMethodFactory.create_batch(3)

        assert set(Selector.get_queryset()) == set(wallets)


class TestDigitalWalletPaymentMethodSelectorLookup:
    def test_get_by_id_returns_matching_wallet(self):
        wallet = DigitalWalletPaymentMethodFactory()
        DigitalWalletPaymentMethodFactory()

        result = Selector.get_by_id(wallet.pk)

        assert result.count() == 1
        assert result.get() == wallet

    def test_get_by_id_returns_empty_queryset_for_missing_id(self):
        result = Selector.get_by_id(
            "00000000-0000-0000-0000-000000000000"
        )

        assert not result.exists()

    def test_get_by_id_none_returns_empty_queryset(self):
        assert not Selector.get_by_id(None).exists()

    def test_get_by_payment_method_id_returns_matching_wallet(self):
        wallet = DigitalWalletPaymentMethodFactory()
        DigitalWalletPaymentMethodFactory()

        result = Selector.get_by_payment_method_id(
            wallet.payment_method_id
        )

        assert result.count() == 1
        assert result.get() == wallet

    def test_get_by_payment_method_id_none_returns_empty_queryset(self):
        assert not Selector.get_by_payment_method_id(None).exists()

    def test_get_by_payment_method_accepts_model_instance(self):
        wallet = DigitalWalletPaymentMethodFactory()

        result = Selector.get_by_payment_method(wallet.payment_method)

        assert result.get() == wallet

    def test_get_by_payment_method_accepts_primary_key(self):
        wallet = DigitalWalletPaymentMethodFactory()

        result = Selector.get_by_payment_method(wallet.payment_method_id)

        assert result.get() == wallet

    def test_get_by_payment_method_none_returns_empty_queryset(self):
        assert not Selector.get_by_payment_method(None).exists()


class TestDigitalWalletPaymentMethodSelectorProviderFilters:
    @pytest.mark.parametrize(
        "provider",
        [
            Provider.APPLE_PAY,
            Provider.GOOGLE_PAY,
            Provider.SAMSUNG_PAY,
            Provider.PAYPAL,
            Provider.AMAZON_PAY,
            Provider.PAYONEER,
        ],
    )
    def test_filter_by_provider(self, provider):
        matching = DigitalWalletPaymentMethodFactory(
            wallet_provider=provider
        )
        DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.APPLE_PAY
            if provider != Provider.APPLE_PAY
            else Provider.GOOGLE_PAY
        )

        result = Selector.filter_by_provider(provider)

        assert list(result) == [matching]

    def test_filter_by_provider_strips_whitespace(self):
        wallet = DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.APPLE_PAY
        )

        assert list(
            Selector.filter_by_provider(" APPLE_PAY ")
        ) == [wallet]

    @pytest.mark.parametrize("provider", ["", " ", None])
    def test_filter_by_provider_empty_value_returns_empty_queryset(self, provider):
        DigitalWalletPaymentMethodFactory()

        assert not Selector.filter_by_provider(provider).exists()

    def test_filter_by_providers(self):
        apple = DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.APPLE_PAY
        )
        paypal = DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.PAYPAL
        )
        DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.GOOGLE_PAY
        )

        result = Selector.filter_by_providers(
            [Provider.APPLE_PAY, Provider.PAYPAL]
        )

        assert set(result) == {apple, paypal}

    def test_filter_by_providers_accepts_single_string(self):
        wallet = DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.GOOGLE_PAY
        )

        assert list(
            Selector.filter_by_providers(Provider.GOOGLE_PAY)
        ) == [wallet]

    def test_filter_by_providers_removes_duplicates_and_empty_values(self):
        wallet = DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.PAYPAL
        )

        result = Selector.filter_by_providers(
            [Provider.PAYPAL, "", None, Provider.PAYPAL]
        )

        assert list(result) == [wallet]

    def test_filter_by_providers_empty_values_returns_empty_queryset(self):
        DigitalWalletPaymentMethodFactory()

        assert not Selector.filter_by_providers([]).exists()


class TestDigitalWalletPaymentMethodSelectorWalletTypeFilters:
    @pytest.mark.parametrize(
        "wallet_type",
        [
            WalletType.MOBILE_WALLET,
            WalletType.ONLINE_WALLET,
            WalletType.DEVICE_WALLET,
            WalletType.MERCHANT_WALLET,
            WalletType.OTHER,
        ],
    )
    def test_filter_by_wallet_type(self, wallet_type):
        matching = DigitalWalletPaymentMethodFactory(
            wallet_type=wallet_type
        )
        DigitalWalletPaymentMethodFactory(
            wallet_type=(
                WalletType.ONLINE_WALLET
                if wallet_type != WalletType.ONLINE_WALLET
                else WalletType.MOBILE_WALLET
            )
        )

        assert list(Selector.filter_by_wallet_type(wallet_type)) == [matching]

    def test_filter_by_wallet_type_strips_whitespace(self):
        wallet = DigitalWalletPaymentMethodFactory(
            wallet_type=WalletType.MOBILE_WALLET
        )

        assert list(
            Selector.filter_by_wallet_type(" MOBILE_WALLET ")
        ) == [wallet]

    @pytest.mark.parametrize("wallet_type", ["", " ", None])
    def test_filter_by_wallet_type_empty_value_returns_empty_queryset(
        self,
        wallet_type,
    ):
        DigitalWalletPaymentMethodFactory()

        assert not Selector.filter_by_wallet_type(wallet_type).exists()

    def test_filter_by_wallet_types(self):
        mobile = DigitalWalletPaymentMethodFactory(
            wallet_type=WalletType.MOBILE_WALLET
        )
        online = DigitalWalletPaymentMethodFactory(
            wallet_type=WalletType.ONLINE_WALLET
        )
        DigitalWalletPaymentMethodFactory(
            wallet_type=WalletType.DEVICE_WALLET
        )

        result = Selector.filter_by_wallet_types(
            [WalletType.MOBILE_WALLET, WalletType.ONLINE_WALLET]
        )

        assert set(result) == {mobile, online}

    def test_filter_by_wallet_types_accepts_single_string(self):
        wallet = DigitalWalletPaymentMethodFactory(
            wallet_type=WalletType.DEVICE_WALLET
        )

        assert list(
            Selector.filter_by_wallet_types(WalletType.DEVICE_WALLET)
        ) == [wallet]

    def test_filter_by_wallet_types_empty_values_returns_empty_queryset(self):
        DigitalWalletPaymentMethodFactory()

        assert not Selector.filter_by_wallet_types([]).exists()


class TestDigitalWalletPaymentMethodSelectorCombinedFilters:
    def test_filter_by_provider_and_type(self):
        matching = DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.APPLE_PAY,
            wallet_type=WalletType.DEVICE_WALLET,
        )
        DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.APPLE_PAY,
            wallet_type=WalletType.MOBILE_WALLET,
        )
        DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.PAYPAL,
            wallet_type=WalletType.DEVICE_WALLET,
        )

        result = Selector.filter_by_provider_and_type(
            Provider.APPLE_PAY,
            WalletType.DEVICE_WALLET,
        )

        assert list(result) == [matching]

    @pytest.mark.parametrize(
        "provider,wallet_type",
        [
            ("", WalletType.MOBILE_WALLET),
            (None, WalletType.MOBILE_WALLET),
            (Provider.APPLE_PAY, ""),
            (Provider.APPLE_PAY, None),
        ],
    )
    def test_filter_by_provider_and_type_empty_argument_returns_empty(
        self,
        provider,
        wallet_type,
    ):
        DigitalWalletPaymentMethodFactory()

        assert not Selector.filter_by_provider_and_type(
            provider,
            wallet_type,
        ).exists()


class TestDigitalWalletPaymentMethodSelectorTokenization:
    def test_filter_tokenized_returns_tokenized_wallets(self):
        tokenized = DigitalWalletPaymentMethodFactory(is_tokenized=True)
        DigitalWalletPaymentMethodFactory(is_tokenized=False)

        assert list(Selector.filter_tokenized()) == [tokenized]

    def test_filter_tokenized_false_returns_non_tokenized_wallets(self):
        non_tokenized = DigitalWalletPaymentMethodFactory(is_tokenized=False)
        DigitalWalletPaymentMethodFactory(is_tokenized=True)

        assert list(Selector.filter_tokenized(False)) == [non_tokenized]

    def test_filter_not_tokenized(self):
        non_tokenized = DigitalWalletPaymentMethodFactory(is_tokenized=False)
        DigitalWalletPaymentMethodFactory(is_tokenized=True)

        assert list(Selector.filter_not_tokenized()) == [non_tokenized]


class TestDigitalWalletPaymentMethodSelectorNameFilters:
    def test_filter_by_provider_name(self):
        matching = DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.OTHER,
            wallet_provider_name="Custom Wallet Provider",
        )
        DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.OTHER,
            wallet_provider_name="Another Provider",
        )

        assert list(
            Selector.filter_by_provider_name("Custom Wallet")
        ) == [matching]

    def test_filter_by_provider_name_is_case_insensitive(self):
        wallet = DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.OTHER,
            wallet_provider_name="Custom Wallet Provider",
        )

        assert list(
            Selector.filter_by_provider_name("custom wallet")
        ) == [wallet]

    @pytest.mark.parametrize("name", ["", " ", None])
    def test_filter_by_provider_name_empty_value_returns_empty(self, name):
        DigitalWalletPaymentMethodFactory()

        assert not Selector.filter_by_provider_name(name).exists()

    def test_filter_by_display_name(self):
        matching = DigitalWalletPaymentMethodFactory(
            wallet_display_name="My Personal Wallet"
        )
        DigitalWalletPaymentMethodFactory(
            wallet_display_name="Business Wallet"
        )

        assert list(
            Selector.filter_by_display_name("Personal")
        ) == [matching]

    def test_filter_by_display_name_is_case_insensitive(self):
        wallet = DigitalWalletPaymentMethodFactory(
            wallet_display_name="My Personal Wallet"
        )

        assert list(
            Selector.filter_by_display_name("personal")
        ) == [wallet]

    @pytest.mark.parametrize("name", ["", " ", None])
    def test_filter_by_display_name_empty_value_returns_empty(self, name):
        DigitalWalletPaymentMethodFactory()

        assert not Selector.filter_by_display_name(name).exists()


class TestDigitalWalletPaymentMethodSelectorMaskedIdentifier:
    def test_filter_with_masked_identifier(self):
        with_identifier = DigitalWalletPaymentMethodFactory(
            masked_wallet_identifier="wallet-****-1234"
        )
        DigitalWalletPaymentMethodFactory(
            masked_wallet_identifier=""
        )

        assert list(Selector.filter_with_masked_identifier()) == [
            with_identifier
        ]

    def test_filter_without_masked_identifier(self):
        without_identifier = DigitalWalletPaymentMethodFactory(
            masked_wallet_identifier=""
        )
        DigitalWalletPaymentMethodFactory(
            masked_wallet_identifier="wallet-****-1234"
        )

        assert list(Selector.filter_without_masked_identifier()) == [
            without_identifier
        ]


class TestDigitalWalletPaymentMethodSelectorPaymentMethodFilters:
    def test_filter_by_payment_method_status(self):
        payment_method = PaymentMethodFactory(
            status="ACTIVE",
            is_active=True,
            verification_status="NOT_REQUIRED",
        )
        matching = DigitalWalletPaymentMethodFactory(
            payment_method=payment_method
        )
        other_payment_method = PaymentMethodFactory(
            status="PENDING",
            is_active=False,
        )
        DigitalWalletPaymentMethodFactory(
            payment_method=other_payment_method
        )

        assert list(
            Selector.filter_by_payment_method_status("ACTIVE")
        ) == [matching]

    @pytest.mark.parametrize("status", ["", " ", None])
    def test_filter_by_payment_method_status_empty_returns_empty(self, status):
        DigitalWalletPaymentMethodFactory()

        assert not Selector.filter_by_payment_method_status(status).exists()

    def test_filter_by_payment_method_type_accepts_type_id(self):
        wallet = DigitalWalletPaymentMethodFactory()

        result = Selector.filter_by_payment_method_type(
            wallet.payment_method.payment_method_type_id
        )

        assert list(result) == [wallet]

    def test_filter_by_payment_method_type_accepts_type_instance(self):
        wallet = DigitalWalletPaymentMethodFactory()

        result = Selector.filter_by_payment_method_type(
            wallet.payment_method.payment_method_type
        )

        assert list(result) == [wallet]

    def test_filter_by_payment_method_type_none_returns_empty(self):
        DigitalWalletPaymentMethodFactory()

        assert not Selector.filter_by_payment_method_type(None).exists()

    def test_filter_by_payment_method_provider_accepts_provider_id(self):
        wallet = DigitalWalletPaymentMethodFactory()

        provider_id = wallet.payment_method.provider_id

        if provider_id is None:
            pytest.skip("The factory does not configure a payment provider.")

        result = Selector.filter_by_payment_method_provider(provider_id)

        assert list(result) == [wallet]

    def test_filter_by_payment_method_provider_accepts_provider_instance(self):
        wallet = DigitalWalletPaymentMethodFactory()

        provider = wallet.payment_method.provider

        if provider is None:
            pytest.skip("The factory does not configure a payment provider.")

        assert list(
            Selector.filter_by_payment_method_provider(provider)
        ) == [wallet]

    def test_filter_by_payment_method_provider_none_matches_null_provider(self):
        payment_method = PaymentMethodFactory(provider=None)
        wallet = DigitalWalletPaymentMethodFactory(
            payment_method=payment_method
        )

        assert list(
            Selector.filter_by_payment_method_provider(None)
        ) == [wallet]


class TestDigitalWalletPaymentMethodSelectorAvailability:
    def _create_available_wallet(self, **kwargs):
        payment_method = PaymentMethodFactory(
            status="ACTIVE",
            is_active=True,
            verification_status="NOT_REQUIRED",
        )
        return DigitalWalletPaymentMethodFactory(
            payment_method=payment_method,
            **kwargs,
        )

    def test_filter_available_payment_methods(self):
        available = self._create_available_wallet()
        PaymentMethodFactory(
            status="PENDING",
            is_active=False,
        )
        inactive_method = PaymentMethodFactory(
            status="INACTIVE",
            is_active=False,
        )
        DigitalWalletPaymentMethodFactory(
            payment_method=inactive_method
        )

        result = Selector.filter_available_payment_methods()

        assert list(result) == [available]

    def test_filter_available_payment_methods_includes_verified(self):
        payment_method = PaymentMethodFactory(
            status="ACTIVE",
            is_active=True,
            verification_status="VERIFIED",
            is_verified=True,
        )
        wallet = DigitalWalletPaymentMethodFactory(
            payment_method=payment_method
        )

        assert list(
            Selector.filter_available_payment_methods()
        ) == [wallet]

    def test_filter_available_payment_methods_excludes_failed_verification(self):
        payment_method = PaymentMethodFactory(
            status="ACTIVE",
            is_active=True,
            verification_status="FAILED",
            is_verified=False,
        )
        DigitalWalletPaymentMethodFactory(payment_method=payment_method)

        assert not Selector.filter_available_payment_methods().exists()

    def test_filter_available_tokenized(self):
        tokenized = self._create_available_wallet(is_tokenized=True)
        self._create_available_wallet(is_tokenized=False)

        assert list(Selector.filter_available_tokenized()) == [tokenized]

    def test_filter_available_by_provider(self):
        matching = self._create_available_wallet(
            wallet_provider=Provider.PAYPAL
        )
        self._create_available_wallet(
            wallet_provider=Provider.APPLE_PAY
        )

        assert list(
            Selector.filter_available_by_provider(Provider.PAYPAL)
        ) == [matching]

    def test_filter_available_by_type(self):
        matching = self._create_available_wallet(
            wallet_type=WalletType.ONLINE_WALLET
        )
        self._create_available_wallet(
            wallet_type=WalletType.MOBILE_WALLET
        )

        assert list(
            Selector.filter_available_by_type(WalletType.ONLINE_WALLET)
        ) == [matching]

    def test_available_filters_reject_empty_arguments(self):
        self._create_available_wallet()

        assert not Selector.filter_available_by_provider("").exists()
        assert not Selector.filter_available_by_type(" ").exists()


class TestDigitalWalletPaymentMethodSelectorSearch:
    def test_search_matches_wallet_provider_name(self):
        matching = DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.OTHER,
            wallet_provider_name="Acme Wallet",
        )
        DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.OTHER,
            wallet_provider_name="Other Provider",
        )

        assert list(Selector.search("Acme")) == [matching]

    def test_search_matches_wallet_display_name(self):
        matching = DigitalWalletPaymentMethodFactory(
            wallet_display_name="Travel Wallet"
        )
        DigitalWalletPaymentMethodFactory(
            wallet_display_name="Business Wallet"
        )

        assert list(Selector.search("Travel")) == [matching]

    def test_search_matches_masked_wallet_identifier(self):
        matching = DigitalWalletPaymentMethodFactory(
            masked_wallet_identifier="wallet-****-6789"
        )
        DigitalWalletPaymentMethodFactory(
            masked_wallet_identifier="wallet-****-1234"
        )

        assert list(Selector.search("6789")) == [matching]

    def test_search_matches_payment_method_display_name(self):
        payment_method = PaymentMethodFactory(
            display_name="Personal Pay Account"
        )
        matching = DigitalWalletPaymentMethodFactory(
            payment_method=payment_method
        )
        DigitalWalletPaymentMethodFactory()

        assert list(Selector.search("Personal Pay")) == [matching]

    def test_search_matches_payment_method_nickname(self):
        payment_method = PaymentMethodFactory(nickname="Travel Expenses")
        matching = DigitalWalletPaymentMethodFactory(
            payment_method=payment_method
        )

        assert list(Selector.search("Travel Expenses")) == [matching]

    def test_search_matches_payment_method_masked_identifier(self):
        payment_method = PaymentMethodFactory(
            masked_identifier="account-****-4321"
        )
        matching = DigitalWalletPaymentMethodFactory(
            payment_method=payment_method
        )

        assert list(Selector.search("4321")) == [matching]

    @pytest.mark.parametrize("term", ["", " ", None])
    def test_search_empty_term_returns_empty_queryset(self, term):
        DigitalWalletPaymentMethodFactory()

        assert not Selector.search(term).exists()


class TestDigitalWalletPaymentMethodSelectorMetadata:
    def test_filter_by_metadata_value(self):
        matching = DigitalWalletPaymentMethodFactory(
            metadata={"region": "NG", "settings": {"preferred": True}}
        )
        DigitalWalletPaymentMethodFactory(
            metadata={"region": "US"}
        )

        assert list(
            Selector.filter_by_metadata_value("region", "NG")
        ) == [matching]

    def test_filter_by_nested_metadata_value(self):
        matching = DigitalWalletPaymentMethodFactory(
            metadata={"settings": {"preferred": True}}
        )
        DigitalWalletPaymentMethodFactory(
            metadata={"settings": {"preferred": False}}
        )

        assert list(
            Selector.filter_by_metadata_value(
                "settings__preferred",
                True,
            )
        ) == [matching]

    def test_filter_by_metadata_key(self):
        matching = DigitalWalletPaymentMethodFactory(
            metadata={"region": "NG"}
        )
        DigitalWalletPaymentMethodFactory(metadata={"currency": "NGN"})

        assert list(
            Selector.filter_by_metadata_key("region")
        ) == [matching]

    def test_filter_by_metadata_key_empty_returns_empty(self):
        DigitalWalletPaymentMethodFactory(metadata={"region": "NG"})

        assert not Selector.filter_by_metadata_key("").exists()

    def test_filter_by_metadata_value_empty_key_returns_empty(self):
        DigitalWalletPaymentMethodFactory(metadata={"region": "NG"})

        assert not Selector.filter_by_metadata_value("", "NG").exists()


class TestDigitalWalletPaymentMethodSelectorCollections:
    def test_get_for_payment_methods_accepts_model_instances(self):
        first = DigitalWalletPaymentMethodFactory()
        second = DigitalWalletPaymentMethodFactory()
        DigitalWalletPaymentMethodFactory()

        result = Selector.get_for_payment_methods(
            [first.payment_method, second.payment_method]
        )

        assert set(result) == {first, second}

    def test_get_for_payment_methods_accepts_primary_keys(self):
        first = DigitalWalletPaymentMethodFactory()
        second = DigitalWalletPaymentMethodFactory()
        DigitalWalletPaymentMethodFactory()

        result = Selector.get_for_payment_methods(
            [
                first.payment_method_id,
                second.payment_method_id,
            ]
        )

        assert set(result) == {first, second}

    def test_get_for_payment_methods_accepts_single_instance(self):
        wallet = DigitalWalletPaymentMethodFactory()

        assert list(
            Selector.get_for_payment_methods(wallet.payment_method)
        ) == [wallet]

    def test_get_for_payment_methods_accepts_single_primary_key(self):
        wallet = DigitalWalletPaymentMethodFactory()

        assert list(
            Selector.get_for_payment_methods(wallet.payment_method_id)
        ) == [wallet]

    def test_get_for_payment_methods_empty_values_returns_empty(self):
        DigitalWalletPaymentMethodFactory()

        assert not Selector.get_for_payment_methods([]).exists()

    def test_get_for_payment_methods_none_returns_empty(self):
        DigitalWalletPaymentMethodFactory()

        assert not Selector.get_for_payment_methods(None).exists()

    def test_get_recent_returns_wallets_in_descending_creation_order(self):
        first = DigitalWalletPaymentMethodFactory()
        second = DigitalWalletPaymentMethodFactory()
        third = DigitalWalletPaymentMethodFactory()

        Wallet.objects.filter(pk=first.pk).update(
            created_at=first.created_at.replace(year=2020)
        )
        Wallet.objects.filter(pk=second.pk).update(
            created_at=second.created_at.replace(year=2021)
        )
        Wallet.objects.filter(pk=third.pk).update(
            created_at=third.created_at.replace(year=2022)
        )

        result = list(Selector.get_recent())

        assert result == [
            Wallet.objects.get(pk=third.pk),
            Wallet.objects.get(pk=second.pk),
            Wallet.objects.get(pk=first.pk),
        ]

    def test_get_recent_respects_limit(self):
        wallets = DigitalWalletPaymentMethodFactory.create_batch(4)

        assert Selector.get_recent(limit=2).count() == 2
        assert len(list(Selector.get_recent(limit=2))) == 2

    @pytest.mark.parametrize("limit", [0, -1, -10])
    def test_get_recent_non_positive_limit_returns_empty(self, limit):
        DigitalWalletPaymentMethodFactory()

        assert not Selector.get_recent(limit=limit).exists()


class TestDigitalWalletPaymentMethodSelectorDistinctValues:
    def test_get_distinct_wallet_providers(self):
        DigitalWalletPaymentMethodFactory(wallet_provider=Provider.APPLE_PAY)
        DigitalWalletPaymentMethodFactory(wallet_provider=Provider.APPLE_PAY)
        DigitalWalletPaymentMethodFactory(wallet_provider=Provider.PAYPAL)

        result = set(Selector.get_distinct_wallet_providers())

        assert result == {
            Provider.APPLE_PAY,
            Provider.PAYPAL,
        }

    def test_get_distinct_wallet_types(self):
        DigitalWalletPaymentMethodFactory(
            wallet_type=WalletType.MOBILE_WALLET
        )
        DigitalWalletPaymentMethodFactory(
            wallet_type=WalletType.MOBILE_WALLET
        )
        DigitalWalletPaymentMethodFactory(
            wallet_type=WalletType.ONLINE_WALLET
        )

        result = set(Selector.get_distinct_wallet_types())

        assert result == {
            WalletType.MOBILE_WALLET,
            WalletType.ONLINE_WALLET,
        }

    def test_get_distinct_provider_names(self):
        DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.OTHER,
            wallet_provider_name="Custom Provider",
        )
        DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.OTHER,
            wallet_provider_name="Custom Provider",
        )
        DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.OTHER,
            wallet_provider_name="Another Provider",
        )
        DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.APPLE_PAY,
            wallet_provider_name="",
        )

        result = set(Selector.get_distinct_provider_names())

        assert result == {
            "Custom Provider",
            "Another Provider",
        }


class TestDigitalWalletPaymentMethodSelectorCounts:
    def test_count_by_provider(self):
        DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.APPLE_PAY
        )
        DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.APPLE_PAY
        )
        DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.PAYPAL
        )

        assert Selector.count_by_provider(Provider.APPLE_PAY) == 2
        assert Selector.count_by_provider(Provider.PAYPAL) == 1

    def test_count_by_wallet_type(self):
        DigitalWalletPaymentMethodFactory(
            wallet_type=WalletType.MOBILE_WALLET
        )
        DigitalWalletPaymentMethodFactory(
            wallet_type=WalletType.MOBILE_WALLET
        )
        DigitalWalletPaymentMethodFactory(
            wallet_type=WalletType.ONLINE_WALLET
        )

        assert Selector.count_by_wallet_type(WalletType.MOBILE_WALLET) == 2
        assert Selector.count_by_wallet_type(WalletType.ONLINE_WALLET) == 1

    def test_count_tokenized(self):
        DigitalWalletPaymentMethodFactory(is_tokenized=True)
        DigitalWalletPaymentMethodFactory(is_tokenized=True)
        DigitalWalletPaymentMethodFactory(is_tokenized=False)

        assert Selector.count_tokenized() == 2

    def test_count_available(self):
        payment_method = PaymentMethodFactory(
            status="ACTIVE",
            is_active=True,
            verification_status="NOT_REQUIRED",
        )
        DigitalWalletPaymentMethodFactory(payment_method=payment_method)
        DigitalWalletPaymentMethodFactory()

        assert Selector.count_available() == 1

    def test_counts_return_zero_when_no_records_match(self):
        assert Selector.count_by_provider(Provider.PAYPAL) == 0
        assert Selector.count_by_wallet_type(WalletType.ONLINE_WALLET) == 0
        assert Selector.count_tokenized() == 0
        assert Selector.count_available() == 0


class TestDigitalWalletPaymentMethodSelectorQueryOptimization:
    def test_related_payment_method_access_does_not_cause_extra_queries(self):
        wallets = DigitalWalletPaymentMethodFactory.create_batch(3)

        with pytest.django.assertNumQueries(1):
            results = list(Selector.get_queryset())

            for wallet in results:
                _ = wallet.payment_method.display_name
                _ = wallet.payment_method.payment_method_type
                _ = wallet.payment_method.provider

        assert len(results) == len(wallets)

    def test_search_does_not_return_duplicate_wallets(self):
        payment_method = PaymentMethodFactory(
            display_name="Matching Wallet",
            nickname="Matching Wallet",
        )
        wallet = DigitalWalletPaymentMethodFactory(
            payment_method=payment_method,
            wallet_display_name="Matching Wallet",
        )

        result = list(Selector.search("Matching Wallet"))

        assert result == [wallet]

    def test_filter_methods_return_querysets_without_evaluating_them(self):
        wallet = DigitalWalletPaymentMethodFactory()

        queryset = Selector.filter_by_provider(wallet.wallet_provider)

        assert isinstance(queryset, QuerySet)
        assert queryset._result_cache is None

    def test_get_recent_returns_lazy_queryset(self):
        DigitalWalletPaymentMethodFactory()

        queryset = Selector.get_recent()

        assert isinstance(queryset, QuerySet)
        assert queryset._result_cache is None


class TestDigitalWalletPaymentMethodSelectorNormalization:
    @pytest.mark.parametrize(
        "values,expected",
        [
            (None, []),
            ("APPLE_PAY", ["APPLE_PAY"]),
            (["APPLE_PAY", "PAYPAL"], ["APPLE_PAY", "PAYPAL"]),
            (["APPLE_PAY", "", None, "APPLE_PAY"], ["APPLE_PAY"]),
            ([], []),
        ],
    )
    def test_normalize_values(self, values, expected):
        assert Selector._normalize_values(values) == expected

    def test_normalize_values_strips_whitespace(self):
        assert Selector._normalize_values(
            [" APPLE_PAY ", " PAYPAL "]
        ) == ["APPLE_PAY", "PAYPAL"]

    def test_normalize_related_ids_accepts_model_instances(self):
        first = PaymentMethodFactory()
        second = PaymentMethodFactory()

        assert Selector._normalize_related_ids(
            [first, second]
        ) == [first.pk, second.pk]

    def test_normalize_related_ids_accepts_raw_ids(self):
        first = PaymentMethodFactory()
        second = PaymentMethodFactory()

        assert Selector._normalize_related_ids(
            [first.pk, second.pk]
        ) == [first.pk, second.pk]

    def test_normalize_related_ids_removes_duplicates(self):
        payment_method = PaymentMethodFactory()

        assert Selector._normalize_related_ids(
            [payment_method, payment_method.pk, payment_method]
        ) == [payment_method.pk]

    def test_normalize_related_ids_accepts_single_instance(self):
        payment_method = PaymentMethodFactory()

        assert Selector._normalize_related_ids(
            payment_method
        ) == [payment_method.pk]

    def test_normalize_related_ids_accepts_single_uuid(self):
        payment_method = PaymentMethodFactory()

        assert Selector._normalize_related_ids(
            payment_method.pk
        ) == [payment_method.pk]

    def test_normalize_related_ids_none_returns_empty(self):
        assert Selector._normalize_related_ids(None) == []