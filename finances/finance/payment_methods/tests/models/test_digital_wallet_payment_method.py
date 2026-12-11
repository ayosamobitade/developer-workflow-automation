import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_methods.models.alternative_payment_methods.digital_wallet_payment_method import (
    DigitalWalletPaymentMethod,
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


class TestDigitalWalletPaymentMethodFactory:
    def test_factory_creates_valid_instance(self):
        wallet = DigitalWalletPaymentMethodFactory()

        assert wallet.pk is not None
        assert wallet.payment_method_id is not None
        assert wallet.wallet_provider == Provider.APPLE_PAY
        assert wallet.wallet_type == WalletType.MOBILE_WALLET
        assert wallet.is_tokenized is False
        assert wallet.metadata == {}

    @pytest.mark.parametrize(
        ("trait", "expected_provider"),
        [
            ("apple_pay", Provider.APPLE_PAY),
            ("google_pay", Provider.GOOGLE_PAY),
            ("samsung_pay", Provider.SAMSUNG_PAY),
            ("paypal", Provider.PAYPAL),
            ("amazon_pay", Provider.AMAZON_PAY),
            ("payoneer", Provider.PAYONEER),
            ("other_provider", Provider.OTHER),
        ],
    )
    def test_provider_traits(self, trait, expected_provider):
        wallet = DigitalWalletPaymentMethodFactory(**{trait: True})

        assert wallet.wallet_provider == expected_provider

    @pytest.mark.parametrize(
        ("trait", "expected_type"),
        [
            ("mobile_wallet", WalletType.MOBILE_WALLET),
            ("online_wallet", WalletType.ONLINE_WALLET),
            ("device_wallet", WalletType.DEVICE_WALLET),
            ("merchant_wallet", WalletType.MERCHANT_WALLET),
        ],
    )
    def test_wallet_type_traits(self, trait, expected_type):
        wallet = DigitalWalletPaymentMethodFactory(**{trait: True})

        assert wallet.wallet_type == expected_type

    def test_other_provider_trait_supplies_provider_name(self):
        wallet = DigitalWalletPaymentMethodFactory(other_provider=True)

        assert wallet.wallet_provider == Provider.OTHER
        assert wallet.wallet_provider_name == "Custom Wallet Provider"

    def test_tokenized_trait(self):
        wallet = DigitalWalletPaymentMethodFactory(tokenized=True)

        assert wallet.is_tokenized is True

    def test_without_identifier_trait(self):
        wallet = DigitalWalletPaymentMethodFactory(
            without_identifier=True
        )

        assert wallet.masked_wallet_identifier == ""

    def test_without_display_name_trait(self):
        wallet = DigitalWalletPaymentMethodFactory(
            without_display_name=True
        )

        assert wallet.wallet_display_name == ""

    def test_factory_generates_distinct_payment_methods(self):
        first = DigitalWalletPaymentMethodFactory()
        second = DigitalWalletPaymentMethodFactory()

        assert first.payment_method_id != second.payment_method_id

    def test_factory_generates_distinct_display_names(self):
        first = DigitalWalletPaymentMethodFactory()
        second = DigitalWalletPaymentMethodFactory()

        assert first.wallet_display_name != second.wallet_display_name

    def test_factory_generates_distinct_masked_identifiers(self):
        first = DigitalWalletPaymentMethodFactory()
        second = DigitalWalletPaymentMethodFactory()

        assert (
            first.masked_wallet_identifier
            != second.masked_wallet_identifier
        )


class TestDigitalWalletPaymentMethodCreation:
    def test_create_with_explicit_provider_and_type(self):
        wallet = DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.GOOGLE_PAY,
            wallet_type=WalletType.DEVICE_WALLET,
        )

        assert wallet.wallet_provider == Provider.GOOGLE_PAY
        assert wallet.wallet_type == WalletType.DEVICE_WALLET

    def test_create_with_other_provider_requires_provider_name(self):
        wallet = DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.OTHER,
            wallet_provider_name="Regional Wallet",
        )

        assert wallet.wallet_provider == Provider.OTHER
        assert wallet.wallet_provider_name == "Regional Wallet"

    def test_create_with_other_provider_without_name_is_invalid(self):
        with pytest.raises(ValidationError) as exc_info:
            DigitalWalletPaymentMethodFactory(
                wallet_provider=Provider.OTHER,
                wallet_provider_name="",
            )

        assert "wallet_provider_name" in exc_info.value.message_dict

    def test_create_with_whitespace_only_other_provider_name_is_invalid(
        self,
    ):
        with pytest.raises(ValidationError) as exc_info:
            DigitalWalletPaymentMethodFactory(
                wallet_provider=Provider.OTHER,
                wallet_provider_name="   ",
            )

        assert "wallet_provider_name" in exc_info.value.message_dict

    def test_create_with_optional_fields_blank(self):
        wallet = DigitalWalletPaymentMethodFactory(
            wallet_display_name="",
            masked_wallet_identifier="",
            metadata={},
        )

        assert wallet.wallet_display_name == ""
        assert wallet.masked_wallet_identifier == ""
        assert wallet.metadata == {}

    def test_create_with_metadata(self):
        metadata = {
            "integration": "mobile_wallet",
            "region": "west-africa",
            "configuration": {"version": 2},
        }

        wallet = DigitalWalletPaymentMethodFactory(metadata=metadata)

        assert wallet.metadata == metadata

    def test_create_with_tokenization_enabled(self):
        wallet = DigitalWalletPaymentMethodFactory(is_tokenized=True)

        assert wallet.is_tokenized is True

    def test_create_assigns_uuid_primary_key(self):
        wallet = DigitalWalletPaymentMethodFactory()

        assert wallet.pk is not None
        assert len(str(wallet.pk)) == 36

    def test_create_assigns_timestamps(self):
        wallet = DigitalWalletPaymentMethodFactory()

        assert wallet.created_at is not None
        assert wallet.updated_at is not None

    def test_create_uses_independent_metadata_defaults(self):
        first = DigitalWalletPaymentMethodFactory()
        second = DigitalWalletPaymentMethodFactory()

        first.metadata["first"] = True
        first.save()

        second.refresh_from_db()

        assert second.metadata == {}


class TestDigitalWalletPaymentMethodValidation:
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
    def test_supported_providers_are_valid(self, provider):
        wallet = DigitalWalletPaymentMethodFactory(
            wallet_provider=provider,
            wallet_provider_name="",
        )

        wallet.full_clean()

        assert wallet.wallet_provider == provider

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
    def test_supported_wallet_types_are_valid(self, wallet_type):
        wallet = DigitalWalletPaymentMethodFactory(
            wallet_type=wallet_type,
        )

        wallet.full_clean()

        assert wallet.wallet_type == wallet_type

    def test_invalid_provider_choice_is_rejected(self):
        wallet = DigitalWalletPaymentMethodFactory.build(
            wallet_provider="UNSUPPORTED",
        )

        with pytest.raises(ValidationError) as exc_info:
            wallet.full_clean()

        assert "wallet_provider" in exc_info.value.message_dict

    def test_invalid_wallet_type_choice_is_rejected(self):
        wallet = DigitalWalletPaymentMethodFactory.build(
            wallet_type="UNSUPPORTED",
        )

        with pytest.raises(ValidationError) as exc_info:
            wallet.full_clean()

        assert "wallet_type" in exc_info.value.message_dict

    def test_provider_name_is_trimmed(self):
        wallet = DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.OTHER,
            wallet_provider_name="  Regional Wallet  ",
        )

        wallet.refresh_from_db()

        assert wallet.wallet_provider_name == "Regional Wallet"

    def test_predefined_provider_name_is_trimmed_when_supplied(self):
        wallet = DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.PAYPAL,
            wallet_provider_name="  Optional Display Name  ",
        )

        wallet.refresh_from_db()

        assert wallet.wallet_provider_name == "Optional Display Name"

    def test_wallet_display_name_is_trimmed(self):
        wallet = DigitalWalletPaymentMethodFactory(
            wallet_display_name="  My Wallet  ",
        )

        wallet.refresh_from_db()

        assert wallet.wallet_display_name == "My Wallet"

    def test_masked_identifier_is_trimmed(self):
        wallet = DigitalWalletPaymentMethodFactory(
            masked_wallet_identifier="  wallet-****-1234  ",
        )

        wallet.refresh_from_db()

        assert wallet.masked_wallet_identifier == "wallet-****-1234"

    def test_provider_name_longer_than_maximum_is_rejected(self):
        wallet = DigitalWalletPaymentMethodFactory.build(
            wallet_provider=Provider.OTHER,
            wallet_provider_name="W" * 121,
        )

        with pytest.raises(ValidationError) as exc_info:
            wallet.full_clean()

        assert "wallet_provider_name" in exc_info.value.message_dict

    def test_provider_name_at_maximum_length_is_valid(self):
        wallet = DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.OTHER,
            wallet_provider_name="W" * 120,
        )

        assert len(wallet.wallet_provider_name) == 120

    def test_wallet_display_name_longer_than_maximum_is_rejected(self):
        wallet = DigitalWalletPaymentMethodFactory.build(
            wallet_display_name="W" * 121,
        )

        with pytest.raises(ValidationError) as exc_info:
            wallet.full_clean()

        assert "wallet_display_name" in exc_info.value.message_dict

    def test_masked_identifier_longer_than_maximum_is_rejected(self):
        wallet = DigitalWalletPaymentMethodFactory.build(
            masked_wallet_identifier="X" * 121,
        )

        with pytest.raises(ValidationError) as exc_info:
            wallet.full_clean()

        assert "masked_wallet_identifier" in exc_info.value.message_dict

    def test_metadata_must_be_json_compatible(self):
        wallet = DigitalWalletPaymentMethodFactory.build(
            metadata={"invalid": object()},
        )

        with pytest.raises(ValidationError) as exc_info:
            wallet.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_save_runs_model_validation(self):
        wallet = DigitalWalletPaymentMethodFactory.build(
            wallet_provider=Provider.OTHER,
            wallet_provider_name="",
        )

        with pytest.raises(ValidationError):
            wallet.save()

    def test_full_clean_does_not_require_optional_display_fields(self):
        wallet = DigitalWalletPaymentMethodFactory(
            wallet_display_name="",
            masked_wallet_identifier="",
        )

        wallet.full_clean()

        assert wallet.wallet_display_name == ""
        assert wallet.masked_wallet_identifier == ""


class TestDigitalWalletPaymentMethodRelationships:
    def test_payment_method_relationship(self):
        wallet = DigitalWalletPaymentMethodFactory()

        assert wallet.payment_method is not None
        assert wallet.payment_method_id == wallet.payment_method.pk

    def test_payment_method_reverse_relationship(self):
        wallet = DigitalWalletPaymentMethodFactory()

        assert (
            wallet.payment_method.digital_wallet_details.pk
            == wallet.pk
        )

    def test_payment_method_relationship_is_one_to_one(self):
        wallet = DigitalWalletPaymentMethodFactory()

        with pytest.raises(ValidationError):
            DigitalWalletPaymentMethodFactory(
                payment_method=wallet.payment_method,
            )

    def test_payment_method_deletion_cascades_to_wallet_details(self):
        wallet = DigitalWalletPaymentMethodFactory()
        wallet_id = wallet.pk
        payment_method = wallet.payment_method

        payment_method.delete()

        assert not Wallet.objects.filter(pk=wallet_id).exists()

    def test_deleting_wallet_details_preserves_payment_method(self):
        wallet = DigitalWalletPaymentMethodFactory()
        payment_method = wallet.payment_method

        wallet.delete()

        assert payment_method.__class__.objects.filter(
            pk=payment_method.pk
        ).exists()

    def test_each_wallet_can_have_a_separate_payment_method(self):
        first = DigitalWalletPaymentMethodFactory()
        second = DigitalWalletPaymentMethodFactory()

        assert first.payment_method_id != second.payment_method_id

    def test_payment_method_is_required(self):
        wallet = DigitalWalletPaymentMethodFactory.build(
            payment_method=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            wallet.full_clean()

        assert "payment_method" in exc_info.value.message_dict


class TestDigitalWalletPaymentMethodProperties:
    @pytest.mark.parametrize(
        ("provider", "expected_label"),
        [
            (Provider.APPLE_PAY, "Apple Pay"),
            (Provider.GOOGLE_PAY, "Google Pay"),
            (Provider.SAMSUNG_PAY, "Samsung Pay"),
            (Provider.PAYPAL, "PayPal"),
            (Provider.AMAZON_PAY, "Amazon Pay"),
            (Provider.PAYONEER, "Payoneer"),
        ],
    )
    def test_provider_display_name_uses_choice_label(
        self,
        provider,
        expected_label,
    ):
        wallet = DigitalWalletPaymentMethodFactory(
            wallet_provider=provider,
            wallet_provider_name="",
        )

        assert wallet.provider_display_name == expected_label

    def test_provider_display_name_uses_custom_name_for_other_provider(self):
        wallet = DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.OTHER,
            wallet_provider_name="Regional Wallet",
        )

        assert wallet.provider_display_name == "Regional Wallet"

    def test_has_masked_identifier_returns_true_when_present(self):
        wallet = DigitalWalletPaymentMethodFactory(
            masked_wallet_identifier="wallet-****-1234",
        )

        assert wallet.has_masked_identifier is True

    def test_has_masked_identifier_returns_false_when_blank(self):
        wallet = DigitalWalletPaymentMethodFactory(
            masked_wallet_identifier="",
        )

        assert wallet.has_masked_identifier is False

    def test_string_representation_for_predefined_provider(self):
        wallet = DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.APPLE_PAY,
            wallet_provider_name="",
        )

        assert str(wallet) == (
            f"Apple Pay digital wallet for payment method "
            f"{wallet.payment_method_id}"
        )

    def test_string_representation_for_other_provider(self):
        wallet = DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.OTHER,
            wallet_provider_name="Regional Wallet",
        )

        assert str(wallet) == (
            f"Regional Wallet digital wallet for payment method "
            f"{wallet.payment_method_id}"
        )


class TestDigitalWalletPaymentMethodPersistence:
    def test_update_changes_wallet_fields(self):
        wallet = DigitalWalletPaymentMethodFactory()

        wallet.wallet_provider = Provider.GOOGLE_PAY
        wallet.wallet_provider_name = ""
        wallet.wallet_type = WalletType.DEVICE_WALLET
        wallet.wallet_display_name = "Google Pay"
        wallet.masked_wallet_identifier = "google-****-1234"
        wallet.is_tokenized = True
        wallet.metadata = {"updated": True}
        wallet.save()

        wallet.refresh_from_db()

        assert wallet.wallet_provider == Provider.GOOGLE_PAY
        assert wallet.wallet_type == WalletType.DEVICE_WALLET
        assert wallet.wallet_display_name == "Google Pay"
        assert wallet.masked_wallet_identifier == "google-****-1234"
        assert wallet.is_tokenized is True
        assert wallet.metadata == {"updated": True}

    def test_updated_at_changes_after_save(self):
        wallet = DigitalWalletPaymentMethodFactory()
        original_updated_at = wallet.updated_at

        wallet.wallet_display_name = "Updated Wallet"
        wallet.save()

        wallet.refresh_from_db()

        assert wallet.updated_at >= original_updated_at

    def test_created_at_remains_unchanged_after_update(self):
        wallet = DigitalWalletPaymentMethodFactory()
        original_created_at = wallet.created_at

        wallet.wallet_display_name = "Updated Wallet"
        wallet.save()

        wallet.refresh_from_db()

        assert wallet.created_at == original_created_at

    def test_created_at_is_not_null(self):
        wallet = DigitalWalletPaymentMethodFactory()

        assert wallet.created_at is not None

    def test_updated_at_is_not_null(self):
        wallet = DigitalWalletPaymentMethodFactory()

        assert wallet.updated_at is not None

    def test_wallet_records_are_ordered_newest_first(self):
        older = DigitalWalletPaymentMethodFactory()
        newer = DigitalWalletPaymentMethodFactory()

        records = list(Wallet.objects.all())

        assert records.index(newer) < records.index(older)

    def test_primary_key_is_unique(self):
        first = DigitalWalletPaymentMethodFactory()
        second = DigitalWalletPaymentMethodFactory()

        assert first.pk != second.pk

    def test_factory_does_not_store_sensitive_credentials(self):
        wallet = DigitalWalletPaymentMethodFactory(
            metadata={"display_context": "mobile"},
        )

        assert wallet.metadata == {"display_context": "mobile"}
        assert not hasattr(wallet, "access_token")
        assert not hasattr(wallet, "password")
        assert not hasattr(wallet, "pin")


class TestDigitalWalletPaymentMethodModelMetadata:
    def test_database_table_name(self):
        assert Wallet._meta.db_table == (
            "finance_digital_wallet_payment_methods"
        )

    def test_verbose_name(self):
        assert str(Wallet._meta.verbose_name) == (
            "Digital Wallet Payment Method"
        )

    def test_verbose_name_plural(self):
        assert str(Wallet._meta.verbose_name_plural) == (
            "Digital Wallet Payment Methods"
        )

    def test_default_ordering(self):
        assert Wallet._meta.ordering == ("-created_at",)

    def test_payment_method_field_is_one_to_one(self):
        field = Wallet._meta.get_field("payment_method")

        assert field.one_to_one is True
        assert field.remote_field.related_name == "digital_wallet_details"

    def test_primary_key_is_uuid(self):
        field = Wallet._meta.pk

        assert field.get_internal_type() == "UUIDField"
        assert field.editable is False

    def test_provider_field_configuration(self):
        field = Wallet._meta.get_field("wallet_provider")

        assert field.max_length == 30
        assert field.db_index is True
        assert field.default == Provider.OTHER

    def test_wallet_type_field_configuration(self):
        field = Wallet._meta.get_field("wallet_type")

        assert field.max_length == 30
        assert field.db_index is True
        assert field.default == WalletType.OTHER

    def test_provider_name_field_configuration(self):
        field = Wallet._meta.get_field("wallet_provider_name")

        assert field.max_length == 120
        assert field.blank is True

    def test_wallet_display_name_field_configuration(self):
        field = Wallet._meta.get_field("wallet_display_name")

        assert field.max_length == 120
        assert field.blank is True

    def test_masked_identifier_field_configuration(self):
        field = Wallet._meta.get_field("masked_wallet_identifier")

        assert field.max_length == 120
        assert field.blank is True

    def test_tokenized_field_defaults_to_false(self):
        field = Wallet._meta.get_field("is_tokenized")

        assert field.default is False

    def test_metadata_field_defaults_to_dictionary(self):
        field = Wallet._meta.get_field("metadata")

        assert field.default is dict
        assert field.blank is True

    def test_expected_indexes_are_defined(self):
        index_names = {
            index.name
            for index in Wallet._meta.indexes
        }

        assert "fdw_provider_type_idx" in index_names
        assert "fdw_token_provider_idx" in index_names

    def test_expected_constraints_are_defined(self):
        constraint_names = {
            constraint.name
            for constraint in Wallet._meta.constraints
        }

        assert "fdw_valid_wallet_provider" in constraint_names
        assert "fdw_valid_wallet_type" in constraint_names

    def test_provider_choices_cover_expected_values(self):
        values = {
            value
            for value, _label in Provider.choices
        }

        assert values == {
            "APPLE_PAY",
            "GOOGLE_PAY",
            "SAMSUNG_PAY",
            "PAYPAL",
            "AMAZON_PAY",
            "PAYONEER",
            "OTHER",
        }

    def test_wallet_type_choices_cover_expected_values(self):
        values = {
            value
            for value, _label in WalletType.choices
        }

        assert values == {
            "MOBILE_WALLET",
            "ONLINE_WALLET",
            "DEVICE_WALLET",
            "MERCHANT_WALLET",
            "OTHER",
        }