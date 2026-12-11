import uuid
from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from core.finance.payment_methods.models.alternative_payment_methods.digital_wallet_payment_method import (
    DigitalWalletPaymentMethod,
)
from core.finance.payment_methods.services.alternative_payment_methods.digital_wallet_payment_method_service import (
    DigitalWalletPaymentMethodService,
)
from core.finance.payment_methods.tests.factories.digital_wallet_payment_method_factory import (
    DigitalWalletPaymentMethodFactory,
)
from core.finance.payment_methods.tests.factories.alternative_payment_method_details_factory import (
    PaymentMethodFactory,
)


pytestmark = pytest.mark.django_db


Wallet = DigitalWalletPaymentMethod
Service = DigitalWalletPaymentMethodService
Provider = Wallet.WalletProvider
WalletType = Wallet.WalletType


class TestDigitalWalletPaymentMethodServiceCreate:
    def test_create_wallet_with_payment_method_instance(self):
        payment_method = PaymentMethodFactory()

        wallet = Service.create(
            payment_method=payment_method,
            wallet_provider=Provider.APPLE_PAY,
            wallet_type=WalletType.DEVICE_WALLET,
            wallet_display_name="Personal Apple Wallet",
            masked_wallet_identifier="apple-****-1234",
        )

        assert wallet.pk is not None
        assert wallet.payment_method == payment_method
        assert wallet.wallet_provider == Provider.APPLE_PAY
        assert wallet.wallet_type == WalletType.DEVICE_WALLET
        assert wallet.wallet_display_name == "Personal Apple Wallet"
        assert wallet.masked_wallet_identifier == "apple-****-1234"
        assert Wallet.objects.filter(pk=wallet.pk).exists()

    def test_create_wallet_with_payment_method_id(self):
        payment_method = PaymentMethodFactory()

        wallet = Service.create(
            payment_method_id=payment_method.pk,
            wallet_provider=Provider.GOOGLE_PAY,
            wallet_type=WalletType.MOBILE_WALLET,
        )

        assert wallet.payment_method_id == payment_method.pk
        assert wallet.wallet_provider == Provider.GOOGLE_PAY

    def test_create_wallet_with_custom_provider(self):
        payment_method = PaymentMethodFactory()

        wallet = Service.create(
            payment_method=payment_method,
            wallet_provider=Provider.OTHER,
            wallet_provider_name="Custom Wallet",
            wallet_type=WalletType.ONLINE_WALLET,
        )

        assert wallet.wallet_provider == Provider.OTHER
        assert wallet.wallet_provider_name == "Custom Wallet"
        assert wallet.provider_display_name == "Custom Wallet"

    def test_create_wallet_with_metadata(self):
        payment_method = PaymentMethodFactory()
        metadata = {
            "region": "NG",
            "supports_recurring": True,
            "features": ["payments", "refunds"],
        }

        wallet = Service.create(
            payment_method=payment_method,
            wallet_provider=Provider.PAYPAL,
            wallet_type=WalletType.ONLINE_WALLET,
            metadata=metadata,
        )

        assert wallet.metadata == metadata

    def test_create_wallet_with_tokenization_enabled(self):
        payment_method = PaymentMethodFactory()

        wallet = Service.create(
            payment_method=payment_method,
            wallet_provider=Provider.APPLE_PAY,
            is_tokenized=True,
        )

        assert wallet.is_tokenized is True

    def test_create_wallet_uses_model_defaults(self):
        payment_method = PaymentMethodFactory()

        wallet = Service.create(
            payment_method=payment_method,
            wallet_provider=Provider.SAMSUNG_PAY,
        )

        assert wallet.wallet_type == WalletType.OTHER
        assert wallet.wallet_provider_name == ""
        assert wallet.wallet_display_name == ""
        assert wallet.masked_wallet_identifier == ""
        assert wallet.is_tokenized is False
        assert wallet.metadata == {}

    def test_create_requires_payment_method(self):
        with pytest.raises(ValidationError) as exc_info:
            Service.create(
                wallet_provider=Provider.APPLE_PAY,
            )

        assert "payment_method" in exc_info.value.message_dict
        assert Wallet.objects.count() == 0

    @pytest.mark.parametrize(
        "field",
        [
            "id",
            "pk",
            "created_at",
            "updated_at",
        ],
    )
    def test_create_rejects_protected_fields(self, field):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError) as exc_info:
            Service.create(
                payment_method=payment_method,
                wallet_provider=Provider.APPLE_PAY,
                **{field: uuid.uuid4()},
            )

        assert "protected_fields" in exc_info.value.message_dict
        assert Wallet.objects.count() == 0

    @pytest.mark.parametrize(
        "field",
        [
            "unknown_field",
            "owner",
            "status",
            "provider",
            "credentials",
        ],
    )
    def test_create_rejects_unsupported_fields(self, field):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError) as exc_info:
            Service.create(
                payment_method=payment_method,
                wallet_provider=Provider.APPLE_PAY,
                **{field: "unsupported"},
            )

        assert "unsupported_fields" in exc_info.value.message_dict
        assert Wallet.objects.count() == 0

    def test_create_rejects_other_provider_without_name(self):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError) as exc_info:
            Service.create(
                payment_method=payment_method,
                wallet_provider=Provider.OTHER,
                wallet_provider_name="",
            )

        assert "wallet_provider_name" in exc_info.value.message_dict
        assert Wallet.objects.count() == 0

    def test_create_rejects_whitespace_only_other_provider_name(self):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError):
            Service.create(
                payment_method=payment_method,
                wallet_provider=Provider.OTHER,
                wallet_provider_name="   ",
            )

        assert Wallet.objects.count() == 0

    def test_create_rejects_invalid_provider_choice(self):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError):
            Service.create(
                payment_method=payment_method,
                wallet_provider="UNSUPPORTED_PROVIDER",
            )

        assert Wallet.objects.count() == 0

    def test_create_rejects_invalid_wallet_type(self):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError):
            Service.create(
                payment_method=payment_method,
                wallet_provider=Provider.APPLE_PAY,
                wallet_type="UNSUPPORTED_TYPE",
            )

        assert Wallet.objects.count() == 0

    def test_create_rejects_invalid_metadata(self):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError):
            Service.create(
                payment_method=payment_method,
                wallet_provider=Provider.APPLE_PAY,
                metadata={"invalid": object()},
            )

        assert Wallet.objects.count() == 0

    def test_create_rejects_duplicate_payment_method(self):
        existing = DigitalWalletPaymentMethodFactory()

        with pytest.raises(ValidationError):
            Service.create(
                payment_method=existing.payment_method,
                wallet_provider=Provider.GOOGLE_PAY,
            )

        assert Wallet.objects.count() == 1

    def test_create_rejects_missing_payment_method_reference(self):
        with pytest.raises(ValidationError):
            Service.create(
                payment_method_id=uuid.uuid4(),
                wallet_provider=Provider.APPLE_PAY,
            )

        assert Wallet.objects.count() == 0

    def test_create_runs_model_validation(self):
        payment_method = PaymentMethodFactory()

        with patch.object(
            Wallet,
            "full_clean",
            autospec=True,
            wraps=Wallet.full_clean,
        ) as full_clean:
            wallet = Service.create(
                payment_method=payment_method,
                wallet_provider=Provider.APPLE_PAY,
            )

        assert wallet.pk is not None
        assert full_clean.call_count >= 1


class TestDigitalWalletPaymentMethodServiceUpdate:
    def test_update_wallet_provider(self):
        wallet = DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.APPLE_PAY,
        )

        updated = Service.update(
            wallet.pk,
            wallet_provider=Provider.GOOGLE_PAY,
        )

        wallet.refresh_from_db()

        assert updated.pk == wallet.pk
        assert wallet.wallet_provider == Provider.GOOGLE_PAY

    def test_update_multiple_fields(self):
        wallet = DigitalWalletPaymentMethodFactory()

        updated = Service.update(
            wallet.pk,
            wallet_provider=Provider.PAYPAL,
            wallet_type=WalletType.ONLINE_WALLET,
            wallet_display_name="Updated Wallet",
            masked_wallet_identifier="paypal-****-7890",
            is_tokenized=True,
        )

        wallet.refresh_from_db()

        assert updated.pk == wallet.pk
        assert wallet.wallet_provider == Provider.PAYPAL
        assert wallet.wallet_type == WalletType.ONLINE_WALLET
        assert wallet.wallet_display_name == "Updated Wallet"
        assert wallet.masked_wallet_identifier == "paypal-****-7890"
        assert wallet.is_tokenized is True

    def test_update_custom_provider_name(self):
        wallet = DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.OTHER,
            wallet_provider_name="Original Provider",
        )

        updated = Service.update(
            wallet.pk,
            wallet_provider_name="Updated Provider",
        )

        assert updated.wallet_provider_name == "Updated Provider"

    def test_update_provider_to_other_requires_provider_name(self):
        wallet = DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.APPLE_PAY,
        )

        with pytest.raises(ValidationError) as exc_info:
            Service.update(
                wallet.pk,
                wallet_provider=Provider.OTHER,
            )

        assert "wallet_provider_name" in exc_info.value.message_dict

        wallet.refresh_from_db()
        assert wallet.wallet_provider == Provider.APPLE_PAY

    def test_update_can_change_provider_and_name_together(self):
        wallet = DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.APPLE_PAY,
        )

        updated = Service.update(
            wallet.pk,
            wallet_provider=Provider.OTHER,
            wallet_provider_name="Custom Provider",
        )

        assert updated.wallet_provider == Provider.OTHER
        assert updated.wallet_provider_name == "Custom Provider"

    def test_update_rejects_empty_update(self):
        wallet = DigitalWalletPaymentMethodFactory()

        with pytest.raises(ValidationError):
            Service.update(wallet.pk)

        wallet.refresh_from_db()
        assert wallet.wallet_provider == Provider.APPLE_PAY

    def test_update_rejects_protected_fields(self):
        wallet = DigitalWalletPaymentMethodFactory()

        with pytest.raises(ValidationError) as exc_info:
            Service.update(
                wallet.pk,
                created_at=wallet.created_at,
            )

        assert "protected_fields" in exc_info.value.message_dict

    def test_update_rejects_unsupported_fields(self):
        wallet = DigitalWalletPaymentMethodFactory()

        with pytest.raises(ValidationError) as exc_info:
            Service.update(
                wallet.pk,
                credentials="must-not-be-accepted",
            )

        assert "unsupported_fields" in exc_info.value.message_dict

    def test_update_rejects_invalid_metadata(self):
        wallet = DigitalWalletPaymentMethodFactory()
        original_metadata = wallet.metadata.copy()

        with pytest.raises(ValidationError):
            Service.update(
                wallet.pk,
                metadata={"invalid": object()},
            )

        wallet.refresh_from_db()
        assert wallet.metadata == original_metadata

    def test_update_rejects_invalid_provider_choice(self):
        wallet = DigitalWalletPaymentMethodFactory()

        with pytest.raises(ValidationError):
            Service.update(
                wallet.pk,
                wallet_provider="INVALID",
            )

        wallet.refresh_from_db()
        assert wallet.wallet_provider == Provider.APPLE_PAY

    def test_update_rejects_invalid_wallet_type(self):
        wallet = DigitalWalletPaymentMethodFactory()

        with pytest.raises(ValidationError):
            Service.update(
                wallet.pk,
                wallet_type="INVALID",
            )

        wallet.refresh_from_db()
        assert wallet.wallet_type == WalletType.MOBILE_WALLET

    def test_update_rejects_missing_wallet_id(self):
        with pytest.raises(ValidationError) as exc_info:
            Service.update(None, wallet_provider=Provider.GOOGLE_PAY)

        assert "wallet_id" in exc_info.value.message_dict

    def test_update_rejects_unknown_wallet_id(self):
        with pytest.raises(Wallet.DoesNotExist):
            Service.update(
                uuid.uuid4(),
                wallet_provider=Provider.GOOGLE_PAY,
            )

    def test_update_does_not_change_associated_payment_method_by_default(self):
        wallet = DigitalWalletPaymentMethodFactory()
        original_payment_method_id = wallet.payment_method_id

        updated = Service.update(
            wallet.pk,
            wallet_display_name="Updated Display Name",
        )

        assert updated.payment_method_id == original_payment_method_id

    def test_update_can_reassign_payment_method(self):
        wallet = DigitalWalletPaymentMethodFactory()
        new_payment_method = PaymentMethodFactory()

        updated = Service.update(
            wallet.pk,
            payment_method=new_payment_method,
        )

        assert updated.payment_method_id == new_payment_method.pk

    def test_update_rejects_payment_method_reassignment_to_existing_relation(self):
        wallet = DigitalWalletPaymentMethodFactory()
        another_wallet = DigitalWalletPaymentMethodFactory()

        with pytest.raises(ValidationError):
            Service.update(
                wallet.pk,
                payment_method=another_wallet.payment_method,
            )

        wallet.refresh_from_db()
        assert wallet.payment_method_id != another_wallet.payment_method_id

    def test_update_strips_model_normalized_fields(self):
        wallet = DigitalWalletPaymentMethodFactory()

        updated = Service.update(
            wallet.pk,
            wallet_display_name="  Travel Wallet  ",
            masked_wallet_identifier="  wallet-****-1234  ",
        )

        assert updated.wallet_display_name == "Travel Wallet"
        assert updated.masked_wallet_identifier == "wallet-****-1234"

    def test_update_returns_persisted_model_instance(self):
        wallet = DigitalWalletPaymentMethodFactory()

        updated = Service.update(
            wallet.pk,
            wallet_display_name="Persisted Wallet",
        )

        assert isinstance(updated, Wallet)
        assert Wallet.objects.filter(
            pk=updated.pk,
            wallet_display_name="Persisted Wallet",
        ).exists()


class TestDigitalWalletPaymentMethodServiceDelete:
    def test_delete_removes_wallet_record(self):
        wallet = DigitalWalletPaymentMethodFactory()
        wallet_id = wallet.pk

        result = Service.delete(wallet_id)

        assert result is True
        assert not Wallet.objects.filter(pk=wallet_id).exists()

    def test_delete_preserves_central_payment_method(self):
        wallet = DigitalWalletPaymentMethodFactory()
        payment_method = wallet.payment_method
        payment_method_id = payment_method.pk

        Service.delete(wallet.pk)

        assert payment_method.__class__.objects.filter(
            pk=payment_method_id
        ).exists()

    def test_delete_does_not_delete_other_wallets(self):
        wallet = DigitalWalletPaymentMethodFactory()
        another_wallet = DigitalWalletPaymentMethodFactory()

        Service.delete(wallet.pk)

        assert Wallet.objects.filter(pk=another_wallet.pk).exists()
        assert Wallet.objects.count() == 1

    def test_delete_returns_true(self):
        wallet = DigitalWalletPaymentMethodFactory()

        assert Service.delete(wallet.pk) is True

    def test_delete_rejects_missing_wallet_id(self):
        with pytest.raises(ValidationError) as exc_info:
            Service.delete(None)

        assert "wallet_id" in exc_info.value.message_dict

    def test_delete_rejects_unknown_wallet_id(self):
        with pytest.raises(Wallet.DoesNotExist):
            Service.delete(uuid.uuid4())


class TestDigitalWalletPaymentMethodServiceTokenization:
    @pytest.mark.parametrize("is_tokenized", [True, False])
    def test_set_tokenized_updates_status(self, is_tokenized):
        wallet = DigitalWalletPaymentMethodFactory(
            is_tokenized=not is_tokenized,
        )

        updated = Service.set_tokenized(
            wallet.pk,
            is_tokenized,
        )

        wallet.refresh_from_db()

        assert updated.pk == wallet.pk
        assert wallet.is_tokenized is is_tokenized

    def test_set_tokenized_accepts_false(self):
        wallet = DigitalWalletPaymentMethodFactory(is_tokenized=True)

        updated = Service.set_tokenized(wallet.pk, False)

        assert updated.is_tokenized is False

    @pytest.mark.parametrize(
        "invalid_value",
        [
            None,
            0,
            1,
            "true",
            "false",
            [],
            {},
        ],
    )
    def test_set_tokenized_rejects_non_boolean_values(self, invalid_value):
        wallet = DigitalWalletPaymentMethodFactory(
            is_tokenized=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            Service.set_tokenized(wallet.pk, invalid_value)

        assert "is_tokenized" in exc_info.value.message_dict

        wallet.refresh_from_db()
        assert wallet.is_tokenized is False

    def test_set_tokenized_rejects_missing_wallet_id(self):
        with pytest.raises(ValidationError) as exc_info:
            Service.set_tokenized(None, True)

        assert "wallet_id" in exc_info.value.message_dict

    def test_set_tokenized_rejects_unknown_wallet_id(self):
        with pytest.raises(Wallet.DoesNotExist):
            Service.set_tokenized(uuid.uuid4(), True)


class TestDigitalWalletPaymentMethodServiceMetadata:
    def test_update_metadata_merges_by_default(self):
        wallet = DigitalWalletPaymentMethodFactory(
            metadata={
                "region": "NG",
                "supports_recurring": False,
                "existing": "preserved",
            },
        )

        updated = Service.update_metadata(
            wallet.pk,
            {
                "supports_recurring": True,
                "new_key": "new_value",
            },
        )

        assert updated.metadata == {
            "region": "NG",
            "supports_recurring": True,
            "existing": "preserved",
            "new_key": "new_value",
        }

    def test_update_metadata_replaces_when_merge_is_false(self):
        wallet = DigitalWalletPaymentMethodFactory(
            metadata={
                "region": "NG",
                "existing": "value",
            },
        )

        updated = Service.update_metadata(
            wallet.pk,
            {"region": "US"},
            merge=False,
        )

        assert updated.metadata == {"region": "US"}

    def test_update_metadata_can_merge_empty_dictionary(self):
        original_metadata = {
            "region": "NG",
            "enabled": True,
        }
        wallet = DigitalWalletPaymentMethodFactory(
            metadata=original_metadata,
        )

        updated = Service.update_metadata(wallet.pk, {})

        assert updated.metadata == original_metadata

    def test_update_metadata_can_replace_with_empty_dictionary(self):
        wallet = DigitalWalletPaymentMethodFactory(
            metadata={"region": "NG"},
        )

        updated = Service.update_metadata(
            wallet.pk,
            {},
            merge=False,
        )

        assert updated.metadata == {}

    def test_update_metadata_rejects_non_dictionary(self):
        wallet = DigitalWalletPaymentMethodFactory()

        for invalid_metadata in (
            None,
            [],
            (),
            "metadata",
            123,
        ):
            with pytest.raises(ValidationError) as exc_info:
                Service.update_metadata(
                    wallet.pk,
                    invalid_metadata,
                )

            assert "metadata" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "invalid_merge",
        [
            None,
            0,
            1,
            "true",
            "false",
            [],
            {},
        ],
    )
    def test_update_metadata_rejects_non_boolean_merge(self, invalid_merge):
        wallet = DigitalWalletPaymentMethodFactory()

        with pytest.raises(ValidationError) as exc_info:
            Service.update_metadata(
                wallet.pk,
                {"key": "value"},
                merge=invalid_merge,
            )

        assert "merge" in exc_info.value.message_dict

    def test_update_metadata_does_not_mutate_input_dictionary(self):
        wallet = DigitalWalletPaymentMethodFactory(
            metadata={"existing": "value"},
        )
        supplied_metadata = {
            "nested": {
                "items": ["one", "two"],
            },
        }
        original_input = {
            "nested": {
                "items": ["one", "two"],
            },
        }

        Service.update_metadata(
            wallet.pk,
            supplied_metadata,
        )

        assert supplied_metadata == original_input

    def test_update_metadata_does_not_share_nested_mutable_objects(self):
        wallet = DigitalWalletPaymentMethodFactory(
            metadata={"existing": "value"},
        )
        supplied_metadata = {
            "nested": {
                "items": ["one"],
            },
        }

        updated = Service.update_metadata(
            wallet.pk,
            supplied_metadata,
        )
        supplied_metadata["nested"]["items"].append("two")

        assert updated.metadata["nested"]["items"] == ["one"]

    def test_update_metadata_rejects_invalid_json_values(self):
        wallet = DigitalWalletPaymentMethodFactory()

        with pytest.raises(ValidationError):
            Service.update_metadata(
                wallet.pk,
                {"invalid": object()},
            )

        wallet.refresh_from_db()
        assert wallet.metadata == {}

    def test_update_metadata_rejects_missing_wallet_id(self):
        with pytest.raises(ValidationError) as exc_info:
            Service.update_metadata(
                None,
                {"key": "value"},
            )

        assert "wallet_id" in exc_info.value.message_dict

    def test_update_metadata_rejects_unknown_wallet_id(self):
        with pytest.raises(Wallet.DoesNotExist):
            Service.update_metadata(
                uuid.uuid4(),
                {"key": "value"},
            )

    def test_clear_metadata_removes_all_metadata(self):
        wallet = DigitalWalletPaymentMethodFactory(
            metadata={
                "region": "NG",
                "enabled": True,
            },
        )

        updated = Service.clear_metadata(wallet.pk)

        wallet.refresh_from_db()
        assert updated.metadata == {}
        assert wallet.metadata == {}

    def test_clear_metadata_preserves_other_wallet_fields(self):
        wallet = DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.GOOGLE_PAY,
            wallet_display_name="Shopping Wallet",
            metadata={"key": "value"},
        )
        original_provider = wallet.wallet_provider
        original_display_name = wallet.wallet_display_name

        updated = Service.clear_metadata(wallet.pk)

        assert updated.wallet_provider == original_provider
        assert updated.wallet_display_name == original_display_name
        assert updated.metadata == {}

    def test_clear_metadata_rejects_missing_wallet_id(self):
        with pytest.raises(ValidationError) as exc_info:
            Service.clear_metadata(None)

        assert "wallet_id" in exc_info.value.message_dict

    def test_clear_metadata_rejects_unknown_wallet_id(self):
        with pytest.raises(Wallet.DoesNotExist):
            Service.clear_metadata(uuid.uuid4())


class TestDigitalWalletPaymentMethodServiceFieldValidation:
    def test_validate_fields_accepts_all_writable_fields(self):
        values = {
            "payment_method": PaymentMethodFactory(),
            "wallet_provider": Provider.APPLE_PAY,
            "wallet_provider_name": "",
            "wallet_type": WalletType.MOBILE_WALLET,
            "wallet_display_name": "Wallet",
            "masked_wallet_identifier": "wallet-****-1234",
            "is_tokenized": True,
            "metadata": {"region": "NG"},
        }

        Service._validate_fields(values)

    def test_validate_fields_accepts_payment_method_id(self):
        payment_method = PaymentMethodFactory()

        Service._validate_fields(
            {
                "payment_method_id": payment_method.pk,
            }
        )

    @pytest.mark.parametrize(
        "protected_field",
        [
            "id",
            "pk",
            "created_at",
            "updated_at",
        ],
    )
    def test_validate_fields_rejects_protected_fields(self, protected_field):
        with pytest.raises(ValidationError) as exc_info:
            Service._validate_fields(
                {protected_field: uuid.uuid4()}
            )

        assert "protected_fields" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "unsupported_field",
        [
            "owner",
            "status",
            "provider",
            "credentials",
            "token",
            "password",
            "pin",
        ],
    )
    def test_validate_fields_rejects_unsupported_fields(
        self,
        unsupported_field,
    ):
        with pytest.raises(ValidationError) as exc_info:
            Service._validate_fields(
                {unsupported_field: "not-supported"}
            )

        assert "unsupported_fields" in exc_info.value.message_dict

    def test_validate_fields_reports_protected_and_unsupported_fields(self):
        with pytest.raises(ValidationError) as exc_info:
            Service._validate_fields(
                {
                    "created_at": uuid.uuid4(),
                    "unknown_field": "value",
                }
            )

        assert "protected_fields" in exc_info.value.message_dict
        assert "unsupported_fields" in exc_info.value.message_dict

    def test_validate_fields_rejects_non_dictionary(self):
        for invalid_values in (
            None,
            [],
            (),
            "values",
            123,
        ):
            with pytest.raises(ValidationError):
                Service._validate_fields(invalid_values)

    def test_validate_fields_accepts_empty_dictionary(self):
        Service._validate_fields({})


class TestDigitalWalletPaymentMethodServiceTransactions:
    def test_create_is_atomic(self):
        assert hasattr(Service.create, "atomic")

    def test_update_is_atomic(self):
        assert hasattr(Service.update, "atomic")

    def test_delete_is_atomic(self):
        assert hasattr(Service.delete, "atomic")

    def test_set_tokenized_is_atomic(self):
        assert hasattr(Service.set_tokenized, "atomic")

    def test_update_metadata_is_atomic(self):
        assert hasattr(Service.update_metadata, "atomic")

    def test_clear_metadata_is_atomic(self):
        assert hasattr(Service.clear_metadata, "atomic")

    def test_failed_update_does_not_persist_partial_changes(self):
        wallet = DigitalWalletPaymentMethodFactory(
            wallet_provider=Provider.APPLE_PAY,
            wallet_display_name="Original Name",
        )

        with pytest.raises(ValidationError):
            Service.update(
                wallet.pk,
                wallet_provider=Provider.OTHER,
                wallet_display_name="Changed Name",
            )

        wallet.refresh_from_db()

        assert wallet.wallet_provider == Provider.APPLE_PAY
        assert wallet.wallet_display_name == "Original Name"

    def test_failed_metadata_update_does_not_persist_partial_changes(self):
        wallet = DigitalWalletPaymentMethodFactory(
            metadata={"original": "value"},
        )

        with pytest.raises(ValidationError):
            Service.update_metadata(
                wallet.pk,
                {"invalid": object()},
            )

        wallet.refresh_from_db()
        assert wallet.metadata == {"original": "value"}


class TestDigitalWalletPaymentMethodServiceLocking:
    def test_locked_lookup_uses_selector_queryset(self):
        wallet = DigitalWalletPaymentMethodFactory()

        with patch.object(
            Service.selector,
            "get_by_id",
            wraps=Service.selector.get_by_id,
        ) as selector_get:
            result = Service._get_locked_wallet(wallet.pk)

        assert result.pk == wallet.pk
        selector_get.assert_called_once_with(wallet.pk)

    def test_locked_lookup_rejects_none_id(self):
        with pytest.raises(ValidationError) as exc_info:
            Service._get_locked_wallet(None)

        assert "wallet_id" in exc_info.value.message_dict

    def test_locked_lookup_raises_for_unknown_id(self):
        with pytest.raises(Wallet.DoesNotExist):
            Service._get_locked_wallet(uuid.uuid4())


class TestDigitalWalletPaymentMethodServiceIntegration:
    def test_create_then_update_then_delete(self):
        payment_method = PaymentMethodFactory()

        wallet = Service.create(
            payment_method=payment_method,
            wallet_provider=Provider.APPLE_PAY,
            wallet_type=WalletType.DEVICE_WALLET,
        )

        updated = Service.update(
            wallet.pk,
            wallet_display_name="Updated Wallet",
            is_tokenized=True,
        )

        assert updated.wallet_display_name == "Updated Wallet"
        assert updated.is_tokenized is True

        wallet_id = updated.pk
        assert Service.delete(wallet_id) is True
        assert not Wallet.objects.filter(pk=wallet_id).exists()

    def test_create_update_and_clear_metadata(self):
        payment_method = PaymentMethodFactory()

        wallet = Service.create(
            payment_method=payment_method,
            wallet_provider=Provider.PAYPAL,
            metadata={"region": "NG"},
        )

        updated = Service.update_metadata(
            wallet.pk,
            {"supports_refunds": True},
        )

        assert updated.metadata == {
            "region": "NG",
            "supports_refunds": True,
        }

        cleared = Service.clear_metadata(wallet.pk)

        assert cleared.metadata == {}

    def test_service_does_not_modify_payment_method_lifecycle(self):
        wallet = DigitalWalletPaymentMethodFactory()
        payment_method = wallet.payment_method

        original_status = payment_method.status
        original_is_active = payment_method.is_active
        original_verification_status = payment_method.verification_status

        Service.update(
            wallet.pk,
            wallet_display_name="Updated Wallet",
            is_tokenized=True,
        )

        payment_method.refresh_from_db()

        assert payment_method.status == original_status
        assert payment_method.is_active is original_is_active
        assert (
            payment_method.verification_status
            == original_verification_status
        )

    def test_service_does_not_store_provider_credentials(self):
        wallet = DigitalWalletPaymentMethodFactory()

        for field in (
            "access_token",
            "refresh_token",
            "provider_secret",
            "password",
            "pin",
            "raw_account_number",
        ):
            with pytest.raises(ValidationError):
                Service.update(
                    wallet.pk,
                    **{field: "sensitive-value"},
                )

        wallet.refresh_from_db()

        assert wallet.metadata == {}
        assert not hasattr(wallet, "access_token")
        assert not hasattr(wallet, "provider_secret")


class TestDigitalWalletPaymentMethodServiceModelCompatibility:
    def test_service_model_matches_digital_wallet_model(self):
        assert Service.model is Wallet

    def test_service_selector_matches_digital_wallet_selector(self):
        from core.finance.payment_methods.selectors.alternative_payment_methods.digital_wallet_payment_method_selector import (
            DigitalWalletPaymentMethodSelector,
        )

        assert Service.selector is DigitalWalletPaymentMethodSelector

    def test_service_writable_fields_match_supported_model_fields(self):
        model_field_names = {
            field.name
            for field in Wallet._meta.get_fields()
            if getattr(field, "concrete", False)
        }

        assert Service.WRITABLE_FIELDS <= model_field_names

    def test_service_protected_fields_are_not_writable(self):
        assert not (
            Service.WRITABLE_FIELDS & Service.PROTECTED_FIELDS
        )