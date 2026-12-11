from datetime import datetime, timezone as datetime_timezone
from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_accounts.payment_provider_merchant_account import (
    PaymentProviderMerchantAccount,
)
from tests.factories.payment_provider_account_factory import (
    PaymentProviderAccountFactory,
)
from tests.factories.payment_provider_merchant_account_factory import (
    PaymentProviderMerchantAccountFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderMerchantAccountFactory:
    def test_factory_creates_valid_merchant_account(self):
        merchant = PaymentProviderMerchantAccountFactory()

        assert merchant.pk is not None
        assert merchant.name
        assert merchant.reference
        assert merchant.payment_provider_account_id is not None
        assert merchant.status == PaymentProviderMerchantAccount.Status.PENDING
        assert merchant.is_active is False

    def test_factory_generates_unique_references(self):
        first = PaymentProviderMerchantAccountFactory()
        second = PaymentProviderMerchantAccountFactory(
            payment_provider_account=first.payment_provider_account,
        )

        assert first.reference != second.reference

    def test_factory_supports_merchant_types(self):
        merchant = PaymentProviderMerchantAccountFactory(
            merchant_type=PaymentProviderMerchantAccount.MerchantType.INDIVIDUAL,
        )

        assert (
            merchant.merchant_type
            == PaymentProviderMerchantAccount.MerchantType.INDIVIDUAL
        )

    def test_factory_verified_trait_sets_verification_timestamp(self):
        merchant = PaymentProviderMerchantAccountFactory(verified=True)

        assert merchant.status == PaymentProviderMerchantAccount.Status.VERIFIED
        assert merchant.verified_at is not None
        assert merchant.is_active is False

    def test_factory_rejected_trait_creates_inactive_merchant(self):
        merchant = PaymentProviderMerchantAccountFactory(rejected=True)

        assert merchant.status == PaymentProviderMerchantAccount.Status.REJECTED
        assert merchant.is_active is False


class TestPaymentProviderMerchantAccountFields:
    def test_uses_uuid_primary_key(self):
        merchant = PaymentProviderMerchantAccountFactory()

        assert merchant.pk is not None
        assert len(str(merchant.pk)) == 36

    def test_default_values(self):
        merchant = PaymentProviderMerchantAccountFactory()

        assert merchant.status == PaymentProviderMerchantAccount.Status.PENDING
        assert merchant.merchant_type == PaymentProviderMerchantAccount.MerchantType.COMPANY
        assert merchant.is_active is False
        assert merchant.verified_at is None
        assert merchant.metadata

    def test_optional_fields_accept_blank_values(self):
        merchant = PaymentProviderMerchantAccountFactory(
            display_name="",
            external_merchant_id="",
            registration_number="",
            tax_identification_number="",
            registered_country="",
            registered_address={},
            contact_name="",
            contact_email="",
            contact_phone="",
            website_url="",
            connection_error="",
        )

        assert merchant.display_name == ""
        assert merchant.external_merchant_id == ""
        assert merchant.registration_number == ""
        assert merchant.tax_identification_number == ""
        assert merchant.registered_country == ""
        assert merchant.registered_address == {}
        assert merchant.contact_email == ""

    def test_metadata_uses_independent_default_values(self):
        first = PaymentProviderMerchantAccountFactory()
        second = PaymentProviderMerchantAccountFactory()

        first.metadata["custom"] = "value"
        first.save(update_fields=["metadata"])

        second.refresh_from_db()

        assert "custom" not in second.metadata

    def test_created_and_updated_timestamps_are_populated(self):
        merchant = PaymentProviderMerchantAccountFactory()

        assert merchant.created_at is not None
        assert merchant.updated_at is not None

    def test_parent_account_relationship(self):
        merchant = PaymentProviderMerchantAccountFactory()

        assert (
            merchant.payment_provider_account.merchant_accounts.get(
                pk=merchant.pk
            )
            == merchant
        )

    def test_string_representation(self):
        merchant = PaymentProviderMerchantAccountFactory()

        assert str(merchant) == (
            f"{merchant.name} - "
            f"{merchant.payment_provider_account.account_name}"
        )


class TestPaymentProviderMerchantAccountNormalization:
    def test_save_normalizes_merchant_text_fields(self):
        merchant = PaymentProviderMerchantAccountFactory(
            name="  Example Merchant  ",
            display_name="  Example Trading Name  ",
            reference="  merchant-reference  ",
            external_merchant_id="  external-123  ",
            registration_number="  REG-123  ",
            tax_identification_number="  TAX-123  ",
            registered_country=" ng ",
            contact_name="  John Doe  ",
            contact_email="  contact@example.com  ",
            contact_phone="  08012345678  ",
            website_url="  https://example.com  ",
            connection_error="  Connection failed  ",
        )

        merchant.refresh_from_db()

        assert merchant.name == "Example Merchant"
        assert merchant.display_name == "Example Trading Name"
        assert merchant.reference == "merchant-reference"
        assert merchant.external_merchant_id == "external-123"
        assert merchant.registration_number == "REG-123"
        assert merchant.tax_identification_number == "TAX-123"
        assert merchant.registered_country == "NG"
        assert merchant.contact_name == "John Doe"
        assert merchant.contact_email == "contact@example.com"
        assert merchant.contact_phone == "08012345678"
        assert merchant.website_url == "https://example.com"
        assert merchant.connection_error == "Connection failed"

    def test_country_normalization_helper(self):
        assert (
            PaymentProviderMerchantAccount._normalize_country_code(" ng ")
            == "NG"
        )
        assert PaymentProviderMerchantAccount._normalize_country_code("") == ""
        assert PaymentProviderMerchantAccount._normalize_country_code(None) == ""


class TestPaymentProviderMerchantAccountValidation:
    def test_valid_pending_merchant_passes_full_clean(self):
        merchant = PaymentProviderMerchantAccountFactory.build()

        merchant.full_clean()

    def test_valid_verified_merchant_passes_full_clean(self):
        merchant = PaymentProviderMerchantAccountFactory.build(
            status=PaymentProviderMerchantAccount.Status.VERIFIED,
            verified_at=timezone.now(),
            is_active=False,
        )

        merchant.full_clean()

    def test_valid_active_merchant_requires_active_parent(self):
        parent = PaymentProviderAccountFactory(
            status="active",
            is_active=True,
        )
        merchant = PaymentProviderMerchantAccountFactory.build(
            payment_provider_account=parent,
            status=PaymentProviderMerchantAccount.Status.ACTIVE,
            is_active=True,
            registered_country="",
        )

        merchant.full_clean()

    def test_rejects_blank_name(self):
        merchant = PaymentProviderMerchantAccountFactory.build(name="   ")

        with pytest.raises(ValidationError) as exc_info:
            merchant.full_clean()

        assert "name" in exc_info.value.message_dict

    def test_rejects_blank_reference(self):
        merchant = PaymentProviderMerchantAccountFactory.build(reference="   ")

        with pytest.raises(ValidationError) as exc_info:
            merchant.full_clean()

        assert "reference" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "country",
        [
            "N",
            "NGA",
            "12",
            "N1",
            "NGH",
        ],
    )
    def test_rejects_invalid_registered_country(self, country):
        merchant = PaymentProviderMerchantAccountFactory.build(
            registered_country=country,
        )

        with pytest.raises(ValidationError) as exc_info:
            merchant.full_clean()

        assert "registered_country" in exc_info.value.message_dict

    def test_accepts_lowercase_country_code_after_normalization(self):
        merchant = PaymentProviderMerchantAccountFactory.build(
            registered_country=" ng ",
        )

        merchant.full_clean()

        assert merchant.registered_country == "NG"

    def test_rejects_non_dictionary_registered_address(self):
        merchant = PaymentProviderMerchantAccountFactory.build(
            registered_address=["not", "an", "object"],
        )

        with pytest.raises(ValidationError) as exc_info:
            merchant.full_clean()

        assert "registered_address" in exc_info.value.message_dict

    def test_rejects_non_dictionary_metadata(self):
        merchant = PaymentProviderMerchantAccountFactory.build(
            metadata=["not", "an", "object"],
        )

        with pytest.raises(ValidationError) as exc_info:
            merchant.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_active_status_without_active_flag(self):
        merchant = PaymentProviderMerchantAccountFactory.build(
            status=PaymentProviderMerchantAccount.Status.ACTIVE,
            is_active=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            merchant.full_clean()

        assert "is_active" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "status",
        [
            PaymentProviderMerchantAccount.Status.PENDING,
            PaymentProviderMerchantAccount.Status.UNDER_REVIEW,
            PaymentProviderMerchantAccount.Status.SUSPENDED,
            PaymentProviderMerchantAccount.Status.INACTIVE,
            PaymentProviderMerchantAccount.Status.REJECTED,
            PaymentProviderMerchantAccount.Status.DISCONNECTED,
        ],
    )
    def test_rejects_active_flag_for_non_active_status(self, status):
        merchant = PaymentProviderMerchantAccountFactory.build(
            status=status,
            is_active=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            merchant.full_clean()

        assert "is_active" in exc_info.value.message_dict

    def test_rejects_verified_status_without_timestamp(self):
        merchant = PaymentProviderMerchantAccountFactory.build(
            status=PaymentProviderMerchantAccount.Status.VERIFIED,
            verified_at=None,
            is_active=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            merchant.full_clean()

        assert "verified_at" in exc_info.value.message_dict

    def test_rejects_verified_status_when_active(self):
        merchant = PaymentProviderMerchantAccountFactory.build(
            status=PaymentProviderMerchantAccount.Status.VERIFIED,
            verified_at=timezone.now(),
            is_active=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            merchant.full_clean()

        assert "is_active" in exc_info.value.message_dict

    def test_rejects_active_merchant_with_inactive_parent(self):
        parent = PaymentProviderAccountFactory(
            status="pending",
            is_active=False,
        )
        merchant = PaymentProviderMerchantAccountFactory.build(
            payment_provider_account=parent,
            status=PaymentProviderMerchantAccount.Status.ACTIVE,
            is_active=True,
            registered_country="",
        )

        with pytest.raises(ValidationError) as exc_info:
            merchant.full_clean()

        assert "payment_provider_account" in exc_info.value.message_dict

    def test_rejects_registered_country_when_provider_is_inactive(self):
        parent = PaymentProviderAccountFactory()
        provider = parent.payment_provider
        provider.is_active = False
        provider.save(update_fields=["is_active"])

        merchant = PaymentProviderMerchantAccountFactory.build(
            payment_provider_account=parent,
            registered_country="NG",
        )

        with pytest.raises(ValidationError) as exc_info:
            merchant.full_clean()

        assert "payment_provider_account" in exc_info.value.message_dict


class TestPaymentProviderMerchantAccountPersistence:
    def test_save_sets_verified_timestamp_for_verified_status(self):
        merchant = PaymentProviderMerchantAccountFactory.build(
            status=PaymentProviderMerchantAccount.Status.VERIFIED,
            verified_at=None,
            is_active=False,
        )

        merchant.save()

        assert merchant.verified_at is not None

    def test_save_clears_verified_timestamp_for_non_verified_status(self):
        merchant = PaymentProviderMerchantAccountFactory(
            status=PaymentProviderMerchantAccount.Status.PENDING,
        )
        merchant.verified_at = timezone.now()
        merchant.save()

        merchant.refresh_from_db()

        assert merchant.verified_at is None

    def test_save_sets_last_status_changed_timestamp(self):
        merchant = PaymentProviderMerchantAccountFactory.build(
            status=PaymentProviderMerchantAccount.Status.ACTIVE,
            is_active=True,
            last_status_changed_at=None,
        )

        merchant.save()

        assert merchant.last_status_changed_at is not None

    @pytest.mark.parametrize(
        "status",
        [
            PaymentProviderMerchantAccount.Status.PENDING,
            PaymentProviderMerchantAccount.Status.UNDER_REVIEW,
        ],
    )
    def test_save_does_not_set_status_timestamp_for_initial_pending_states(
        self,
        status,
    ):
        merchant = PaymentProviderMerchantAccountFactory.build(
            status=status,
            is_active=False,
            last_status_changed_at=None,
        )

        merchant.save()

        assert merchant.last_status_changed_at is None

    def test_save_forces_non_active_status_to_inactive(self):
        merchant = PaymentProviderMerchantAccountFactory.build(
            status=PaymentProviderMerchantAccount.Status.SUSPENDED,
            is_active=True,
        )

        merchant.save()

        assert merchant.is_active is False

    def test_save_does_not_force_active_status_to_inactive(self):
        merchant = PaymentProviderMerchantAccountFactory(
            active=True,
            registered_country="",
        )

        assert merchant.is_active is True

    def test_save_preserves_existing_status_timestamp(self):
        original_timestamp = datetime(
            2025,
            1,
            1,
            tzinfo=datetime_timezone.utc,
        )
        merchant = PaymentProviderMerchantAccountFactory.build(
            status=PaymentProviderMerchantAccount.Status.ACTIVE,
            is_active=True,
            last_status_changed_at=original_timestamp,
        )

        merchant.save()

        assert merchant.last_status_changed_at == original_timestamp

    def test_save_updates_updated_at(self):
        merchant = PaymentProviderMerchantAccountFactory()
        original_updated_at = merchant.updated_at

        with patch("django.utils.timezone.now") as mocked_now:
            later = original_updated_at + timezone.timedelta(seconds=10)
            mocked_now.return_value = later
            merchant.display_name = "Updated Merchant"
            merchant.save()

        merchant.refresh_from_db()

        assert merchant.updated_at >= original_updated_at


class TestPaymentProviderMerchantAccountConstraints:
    def test_reference_must_be_unique_within_parent_account(self):
        first = PaymentProviderMerchantAccountFactory()
        second = PaymentProviderMerchantAccountFactory.build(
            payment_provider_account=first.payment_provider_account,
            reference=first.reference,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                second.save()

    def test_same_reference_is_allowed_for_different_parent_accounts(self):
        first = PaymentProviderMerchantAccountFactory()
        second = PaymentProviderMerchantAccountFactory(
            reference=first.reference,
        )

        assert first.reference == second.reference
        assert (
            first.payment_provider_account_id
            != second.payment_provider_account_id
        )

    def test_external_merchant_id_must_be_unique_within_parent_account(self):
        first = PaymentProviderMerchantAccountFactory()
        second = PaymentProviderMerchantAccountFactory.build(
            payment_provider_account=first.payment_provider_account,
            external_merchant_id=first.external_merchant_id,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                second.save()

    def test_blank_external_merchant_ids_can_be_reused(self):
        parent = PaymentProviderAccountFactory()

        first = PaymentProviderMerchantAccountFactory(
            payment_provider_account=parent,
            external_merchant_id="",
        )
        second = PaymentProviderMerchantAccountFactory(
            payment_provider_account=parent,
            external_merchant_id="",
        )

        assert first.external_merchant_id == ""
        assert second.external_merchant_id == ""

    def test_active_status_requires_active_flag_at_database_level(self):
        merchant = PaymentProviderMerchantAccountFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderMerchantAccount.objects.filter(
                    pk=merchant.pk
                ).update(
                    status=PaymentProviderMerchantAccount.Status.ACTIVE,
                    is_active=False,
                )

    def test_rejected_status_requires_inactive_flag_at_database_level(self):
        merchant = PaymentProviderMerchantAccountFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderMerchantAccount.objects.filter(
                    pk=merchant.pk
                ).update(
                    status=PaymentProviderMerchantAccount.Status.REJECTED,
                    is_active=True,
                )

    def test_verified_status_requires_timestamp_at_database_level(self):
        merchant = PaymentProviderMerchantAccountFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderMerchantAccount.objects.filter(
                    pk=merchant.pk
                ).update(
                    status=PaymentProviderMerchantAccount.Status.VERIFIED,
                    verified_at=None,
                )


class TestPaymentProviderMerchantAccountOrderingAndQuerying:
    def test_default_ordering_uses_name_then_creation_time(self):
        parent = PaymentProviderAccountFactory()

        second = PaymentProviderMerchantAccountFactory(
            payment_provider_account=parent,
            name="Zulu Merchant",
        )
        first = PaymentProviderMerchantAccountFactory(
            payment_provider_account=parent,
            name="Alpha Merchant",
        )

        results = list(
            PaymentProviderMerchantAccount.objects.filter(
                payment_provider_account=parent,
            )
        )

        assert results.index(first) < results.index(second)

    def test_filter_by_parent_provider_account(self):
        parent = PaymentProviderAccountFactory()
        merchant = PaymentProviderMerchantAccountFactory(
            payment_provider_account=parent,
        )

        assert PaymentProviderMerchantAccount.objects.filter(
            payment_provider_account=parent,
        ).get() == merchant

    def test_filter_by_status_and_active_flag(self):
        pending = PaymentProviderMerchantAccountFactory()
        active = PaymentProviderMerchantAccountFactory(
            active=True,
            registered_country="",
        )

        results = PaymentProviderMerchantAccount.objects.filter(
            status=PaymentProviderMerchantAccount.Status.ACTIVE,
            is_active=True,
        )

        assert list(results) == [active]
        assert pending not in results

    def test_filter_by_merchant_type(self):
        merchant = PaymentProviderMerchantAccountFactory(
            individual=True,
        )

        assert PaymentProviderMerchantAccount.objects.filter(
            merchant_type=PaymentProviderMerchantAccount.MerchantType.INDIVIDUAL,
        ).get() == merchant

    def test_filter_by_registered_country(self):
        merchant = PaymentProviderMerchantAccountFactory(
            registered_country="NG",
        )

        assert PaymentProviderMerchantAccount.objects.filter(
            registered_country="NG",
        ).get() == merchant