Pythonimport uuid
from unittest.mock import PropertyMock, patch

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from core.finance.payment_links.models.checkout.payment_link_checkout import (
    PaymentLinkCheckout,
)
from core.finance.payment_links.tests.factories.payment_link_checkout_factory import (
    PaymentLinkCheckoutFactory,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentLinkCheckoutFactory:
    def test_creates_valid_checkout(self):
        checkout = PaymentLinkCheckoutFactory()

        assert checkout.pk is not None
        assert checkout.payment_link_id is not None
        assert checkout.organization_id == checkout.payment_link.organization_id
        assert checkout.context_id == checkout.payment_link.context_id

    def test_uses_model_defaults(self):
        checkout = PaymentLinkCheckoutFactory()

        assert checkout.is_enabled is True
        assert checkout.layout == PaymentLinkCheckout.Layout.STANDARD
        assert (
            checkout.customer_account_mode
            == PaymentLinkCheckout.CustomerAccountMode.GUEST_ONLY
        )
        assert checkout.collect_customer_name is True
        assert checkout.collect_customer_email is True
        assert (
            checkout.phone_collection_mode
            == PaymentLinkCheckout.PhoneCollectionMode.OPTIONAL
        )
        assert (
            checkout.billing_address_collection
            == PaymentLinkCheckout.AddressCollectionMode.DISABLED
        )
        assert (
            checkout.shipping_address_collection
            == PaymentLinkCheckout.AddressCollectionMode.DISABLED
        )
        assert checkout.allow_save_payment_method is False
        assert checkout.allow_customer_note is False
        assert checkout.show_order_summary is True
        assert checkout.show_payment_reference is True
        assert checkout.metadata == {}


class TestPaymentLinkCheckoutIdentityAndPersistence:
    def test_uses_uuid_primary_key(self):
        checkout = PaymentLinkCheckoutFactory()

        assert isinstance(checkout.pk, uuid.UUID)

    def test_string_representation_includes_payment_link(self):
        checkout = PaymentLinkCheckoutFactory()

        assert str(checkout) == (
            f"Checkout configuration for {checkout.payment_link}"
        )

    def test_one_to_one_relationship(self):
        payment_link = PaymentLinkFactory()
        checkout = PaymentLinkCheckoutFactory(payment_link=payment_link)

        assert checkout.payment_link == payment_link
        assert payment_link.checkout == checkout

    def test_rejects_a_second_checkout_for_the_same_payment_link(self):
        payment_link = PaymentLinkFactory()
        PaymentLinkCheckoutFactory(payment_link=payment_link)

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkCheckoutFactory(payment_link=payment_link)

    def test_save_synchronizes_organization_and_context_from_payment_link(self):
        payment_link = PaymentLinkFactory()
        checkout = PaymentLinkCheckoutFactory(
            payment_link=payment_link,
            organization_id=uuid.uuid4(),
            context_id=uuid.uuid4(),
        )

        checkout.refresh_from_db()

        assert checkout.organization_id == payment_link.organization_id
        assert checkout.context_id == payment_link.context_id

    def test_save_replaces_none_metadata_with_empty_dictionary(self):
        checkout = PaymentLinkCheckoutFactory.build(metadata=None)

        checkout.save()

        checkout.refresh_from_db()

        assert checkout.metadata == {}

    def test_created_and_updated_timestamps_are_populated(self):
        checkout = PaymentLinkCheckoutFactory()

        assert checkout.created_at is not None
        assert checkout.updated_at is not None

    def test_metadata_is_independent_between_instances(self):
        first = PaymentLinkCheckoutFactory()
        second = PaymentLinkCheckoutFactory()

        first.metadata["source"] = "first"
        first.save(update_fields=["metadata"])

        second.refresh_from_db()

        assert second.metadata == {}


class TestPaymentLinkCheckoutValidation:
    def test_clean_accepts_valid_configuration(self):
        checkout = PaymentLinkCheckoutFactory.build()

        checkout.full_clean()

    def test_clean_requires_payment_link(self):
        checkout = PaymentLinkCheckoutFactory.build()
        checkout.payment_link = None

        with pytest.raises(ValidationError) as exc_info:
            checkout.clean()

        assert "payment_link" in exc_info.value.message_dict

    def test_clean_rejects_mismatched_organization(self):
        checkout = PaymentLinkCheckoutFactory.build()
        checkout.organization_id = uuid.uuid4()

        with pytest.raises(ValidationError) as exc_info:
            checkout.clean()

        assert "organization_id" in exc_info.value.message_dict

    def test_clean_rejects_mismatched_context(self):
        payment_link = PaymentLinkFactory()
        checkout = PaymentLinkCheckoutFactory.build(
            payment_link=payment_link,
            context_id=uuid.uuid4(),
        )

        with pytest.raises(ValidationError) as exc_info:
            checkout.clean()

        assert "context_id" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "field_name,value",
        [
            ("layout", "INVALID"),
            ("customer_account_mode", "INVALID"),
            ("phone_collection_mode", "INVALID"),
            ("billing_address_collection", "INVALID"),
            ("shipping_address_collection", "INVALID"),
        ],
    )
    def test_clean_rejects_invalid_choice_values(self, field_name, value):
        checkout = PaymentLinkCheckoutFactory.build()
        setattr(checkout, field_name, value)

        with pytest.raises(ValidationError) as exc_info:
            checkout.clean()

        assert field_name in exc_info.value.message_dict

    def test_clean_rejects_required_customer_note_when_notes_disabled(self):
        checkout = PaymentLinkCheckoutFactory.build(
            allow_customer_note=False,
            customer_note_required=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            checkout.clean()

        assert "customer_note_required" in exc_info.value.message_dict

    def test_clean_accepts_required_customer_note_when_notes_enabled(self):
        checkout = PaymentLinkCheckoutFactory.build(
            allow_customer_note=True,
            customer_note_required=True,
        )

        checkout.full_clean()

    def test_clean_rejects_required_terms_without_url(self):
        checkout = PaymentLinkCheckoutFactory.build(
            require_terms_acceptance=True,
            terms_url="",
        )

        with pytest.raises(ValidationError) as exc_info:
            checkout.clean()

        assert "terms_url" in exc_info.value.message_dict

    def test_clean_accepts_required_terms_with_url(self):
        checkout = PaymentLinkCheckoutFactory.build(
            require_terms_acceptance=True,
            terms_url="https://example.com/terms",
        )

        checkout.full_clean()

    def test_clean_rejects_required_privacy_policy_without_url(self):
        checkout = PaymentLinkCheckoutFactory.build(
            require_privacy_policy_acceptance=True,
            privacy_policy_url="",
        )

        with pytest.raises(ValidationError) as exc_info:
            checkout.clean()

        assert "privacy_policy_url" in exc_info.value.message_dict

    def test_clean_accepts_required_privacy_policy_with_url(self):
        checkout = PaymentLinkCheckoutFactory.build(
            require_privacy_policy_acceptance=True,
            privacy_policy_url="https://example.com/privacy",
        )

        checkout.full_clean()

    @pytest.mark.parametrize("value", [0, -1])
    def test_clean_rejects_non_positive_expiration(self, value):
        checkout = PaymentLinkCheckoutFactory.build(
            checkout_expiration_minutes=value,
        )

        with pytest.raises(ValidationError) as exc_info:
            checkout.clean()

        assert (
            "checkout_expiration_minutes"
            in exc_info.value.message_dict
        )

    def test_clean_accepts_positive_expiration(self):
        checkout = PaymentLinkCheckoutFactory.build(
            checkout_expiration_minutes=30,
        )

        checkout.full_clean()

    def test_clean_accepts_unset_expiration(self):
        checkout = PaymentLinkCheckoutFactory.build(
            checkout_expiration_minutes=None,
        )

        checkout.full_clean()

    @pytest.mark.parametrize("value", [None, [], "invalid", 123])
    def test_clean_rejects_non_dictionary_metadata(self, value):
        checkout = PaymentLinkCheckoutFactory.build(metadata=value)

        with pytest.raises(ValidationError) as exc_info:
            checkout.clean()

        assert "metadata" in exc_info.value.message_dict

    def test_clean_rejects_whitespace_in_customer_note_label(self):
        checkout = PaymentLinkCheckoutFactory.build(
            customer_note_label="  Additional information",
        )

        with pytest.raises(ValidationError) as exc_info:
            checkout.clean()

        assert "customer_note_label" in exc_info.value.message_dict

    def test_clean_rejects_whitespace_in_terms_acceptance_label(self):
        checkout = PaymentLinkCheckoutFactory.build(
            terms_acceptance_label="Accept terms ",
        )

        with pytest.raises(ValidationError) as exc_info:
            checkout.clean()

        assert "terms_acceptance_label" in exc_info.value.message_dict

    def test_clean_rejects_whitespace_in_privacy_acceptance_label(self):
        checkout = PaymentLinkCheckoutFactory.build(
            privacy_acceptance_label=" Privacy policy",
        )

        with pytest.raises(ValidationError) as exc_info:
            checkout.clean()

        assert "privacy_acceptance_label" in exc_info.value.message_dict

    def test_clean_rejects_whitespace_in_locale(self):
        checkout = PaymentLinkCheckoutFactory.build(locale=" en-US ")

        with pytest.raises(ValidationError) as exc_info:
            checkout.clean()

        assert "locale" in exc_info.value.message_dict

    def test_clean_accepts_trimmed_labels_and_locale(self):
        checkout = PaymentLinkCheckoutFactory.build(
            customer_note_label="Additional information",
            terms_acceptance_label="I accept the terms",
            privacy_acceptance_label="I accept the privacy policy",
            locale="en-US",
        )

        checkout.full_clean()

    def test_full_clean_rejects_invalid_url(self):
        checkout = PaymentLinkCheckoutFactory.build(
            terms_url="not-a-valid-url",
        )

        with pytest.raises(ValidationError) as exc_info:
            checkout.full_clean()

        assert "terms_url" in exc_info.value.message_dict

    def test_full_clean_accepts_valid_redirect_urls(self):
        checkout = PaymentLinkCheckoutFactory.build(
            success_redirect_url="https://example.com/success",
            cancel_redirect_url="https://example.com/cancel",
        )

        checkout.full_clean()


class TestPaymentLinkCheckoutDatabaseConstraints:
    def test_database_rejects_zero_expiration(self):
        checkout = PaymentLinkCheckoutFactory.build(
            checkout_expiration_minutes=0,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                checkout.save(force_insert=True)

    def test_database_rejects_required_note_when_disabled(self):
        checkout = PaymentLinkCheckoutFactory.build(
            allow_customer_note=False,
            customer_note_required=True,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                checkout.save(force_insert=True)

    def test_database_rejects_required_terms_without_url(self):
        checkout = PaymentLinkCheckoutFactory.build(
            require_terms_acceptance=True,
            terms_url="",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                checkout.save(force_insert=True)

    def test_database_rejects_required_privacy_policy_without_url(self):
        checkout = PaymentLinkCheckoutFactory.build(
            require_privacy_policy_acceptance=True,
            privacy_policy_url="",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                checkout.save(force_insert=True)


class TestPaymentLinkCheckoutProperties:
    def test_requires_customer_email_reflects_collection_setting(self):
        checkout = PaymentLinkCheckoutFactory(
            collect_customer_email=True,
        )

        assert checkout.requires_customer_email is True

        checkout.collect_customer_email = False

        assert checkout.requires_customer_email is False

    def test_requires_customer_name_reflects_collection_setting(self):
        checkout = PaymentLinkCheckoutFactory(
            collect_customer_name=True,
        )

        assert checkout.requires_customer_name is True

        checkout.collect_customer_name = False

        assert checkout.requires_customer_name is False

    @pytest.mark.parametrize(
        "mode,expected",
        [
            (PaymentLinkCheckout.PhoneCollectionMode.DISABLED, False),
            (PaymentLinkCheckout.PhoneCollectionMode.OPTIONAL, False),
            (PaymentLinkCheckout.PhoneCollectionMode.REQUIRED, True),
        ],
    )
    def test_requires_phone(self, mode, expected):
        checkout = PaymentLinkCheckoutFactory(
            phone_collection_mode=mode,
        )

        assert checkout.requires_phone is expected

    @pytest.mark.parametrize(
        "mode,expected",
        [
            (PaymentLinkCheckout.PhoneCollectionMode.DISABLED, False),
            (PaymentLinkCheckout.PhoneCollectionMode.OPTIONAL, True),
            (PaymentLinkCheckout.PhoneCollectionMode.REQUIRED, True),
        ],
    )
    def test_collects_phone(self, mode, expected):
        checkout = PaymentLinkCheckoutFactory(
            phone_collection_mode=mode,
        )

        assert checkout.collects_phone is expected

    @pytest.mark.parametrize(
        "mode,collects,requires",
        [
            (PaymentLinkCheckout.AddressCollectionMode.DISABLED, False, False),
            (PaymentLinkCheckout.AddressCollectionMode.OPTIONAL, True, False),
            (PaymentLinkCheckout.AddressCollectionMode.REQUIRED, True, True),
        ],
    )
    def test_billing_address_properties(self, mode, collects, requires):
        checkout = PaymentLinkCheckoutFactory(
            billing_address_collection=mode,
        )

        assert checkout.collects_billing_address is collects
        assert checkout.requires_billing_address is requires

    @pytest.mark.parametrize(
        "mode,collects,requires",
        [
            (PaymentLinkCheckout.AddressCollectionMode.DISABLED, False, False),
            (PaymentLinkCheckout.AddressCollectionMode.OPTIONAL, True, False),
            (PaymentLinkCheckout.AddressCollectionMode.REQUIRED, True, True),
        ],
    )
    def test_shipping_address_properties(self, mode, collects, requires):
        checkout = PaymentLinkCheckoutFactory(
            shipping_address_collection=mode,
        )

        assert checkout.collects_shipping_address is collects
        assert checkout.requires_shipping_address is requires

    @pytest.mark.parametrize(
        "mode,required,allows_guest",
        [
            (
                PaymentLinkCheckout.CustomerAccountMode.GUEST_ONLY,
                False,
                True,
            ),
            (
                PaymentLinkCheckout.CustomerAccountMode.OPTIONAL,
                False,
                True,
            ),
            (
                PaymentLinkCheckout.CustomerAccountMode.REQUIRED,
                True,
                False,
            ),
        ],
    )
    def test_customer_account_properties(
        self,
        mode,
        required,
        allows_guest,
    ):
        checkout = PaymentLinkCheckoutFactory(
            customer_account_mode=mode,
        )

        assert checkout.requires_customer_account is required
        assert checkout.allows_guest_checkout is allows_guest

    def test_requires_terms_acceptance(self):
        checkout = PaymentLinkCheckoutFactory(
            require_terms_acceptance=True,
        )

        assert checkout.requires_terms_acceptance is True

    def test_requires_privacy_policy_acceptance(self):
        checkout = PaymentLinkCheckoutFactory(
            require_privacy_policy_acceptance=True,
        )

        assert checkout.requires_privacy_policy_acceptance is True


class TestPaymentLinkCheckoutAvailability:
    def test_disabled_checkout_is_unavailable(self):
        checkout = PaymentLinkCheckoutFactory(is_enabled=False)

        assert checkout.is_available() is False

    def test_enabled_checkout_is_available_when_payment_link_accepts_payments(self):
        checkout = PaymentLinkCheckoutFactory(is_enabled=True)

        with patch.object(
            type(checkout.payment_link),
            "can_accept_payments",
            new_callable=PropertyMock,
            return_value=True,
        ):
            assert checkout.is_available() is True

    def test_enabled_checkout_is_unavailable_when_payment_link_cannot_accept_payments(
        self,
    ):
        checkout = PaymentLinkCheckoutFactory(is_enabled=True)

        with patch.object(
            type(checkout.payment_link),
            "can_accept_payments",
            new_callable=PropertyMock,
            return_value=False,
        ):
            assert checkout.is_available() is False


class TestPaymentLinkCheckoutCustomerInformationRequirements:
    def test_returns_all_customer_information_requirements(self):
        checkout = PaymentLinkCheckoutFactory(
            collect_customer_name=True,
            collect_customer_email=True,
            phone_collection_mode=PaymentLinkCheckout.PhoneCollectionMode.REQUIRED,
            billing_address_collection=(
                PaymentLinkCheckout.AddressCollectionMode.REQUIRED
            ),
            shipping_address_collection=(
                PaymentLinkCheckout.AddressCollectionMode.OPTIONAL
            ),
            allow_customer_note=True,
            customer_note_required=True,
            customer_note_label="Additional information",
        )

        requirements = checkout.get_customer_information_requirements()

        assert requirements == {
            "name": {
                "enabled": True,
                "required": True,
            },
            "email": {
                "enabled": True,
                "required": True,
            },
            "phone": {
                "enabled": True,
                "required": True,
            },
            "billing_address": {
                "enabled": True,
                "required": True,
            },
            "shipping_address": {
                "enabled": True,
                "required": False,
            },
            "customer_note": {
                "enabled": True,
                "required": True,
                "label": "Additional information",
            },
        }

    def test_disabled_collection_fields_are_not_enabled(self):
        checkout = PaymentLinkCheckoutFactory(
            collect_customer_name=False,
            collect_customer_email=False,
            phone_collection_mode=PaymentLinkCheckout.PhoneCollectionMode.DISABLED,
            billing_address_collection=(
                PaymentLinkCheckout.AddressCollectionMode.DISABLED
            ),
            shipping_address_collection=(
                PaymentLinkCheckout.AddressCollectionMode.DISABLED
            ),
            allow_customer_note=False,
        )

        requirements = checkout.get_customer_information_requirements()

        assert requirements["name"] == {
            "enabled": False,
            "required": False,
        }
        assert requirements["email"] == {
            "enabled": False,
            "required": False,
        }
        assert requirements["phone"] == {
            "enabled": False,
            "required": False,
        }
        assert requirements["billing_address"] == {
            "enabled": False,
            "required": False,
        }
        assert requirements["shipping_address"] == {
            "enabled": False,
            "required": False,
        }
        assert requirements["customer_note"] == {
            "enabled": False,
            "required": False,
            "label": "",
        }


class TestPaymentLinkCheckoutAcceptanceRequirements:
    def test_returns_terms_and_privacy_policy_requirements(self):
        checkout = PaymentLinkCheckoutFactory(
            require_terms_acceptance=True,
            terms_url="https://example.com/terms",
            terms_acceptance_label="I accept the terms",
            require_privacy_policy_acceptance=True,
            privacy_policy_url="https://example.com/privacy",
            privacy_acceptance_label="I accept the privacy policy",
        )

        assert checkout.get_acceptance_requirements() == {
            "terms": {
                "required": True,
                "url": "https://example.com/terms",
                "label": "I accept the terms",
            },
            "privacy_policy": {
                "required": True,
                "url": "https://example.com/privacy",
                "label": "I accept the privacy policy",
            },
        }

    def test_returns_optional_acceptance_requirements_by_default(self):
        checkout = PaymentLinkCheckoutFactory()

        assert checkout.get_acceptance_requirements() == {
            "terms": {
                "required": False,
                "url": "",
                "label": "",
            },
            "privacy_policy": {
                "required": False,
                "url": "",
                "label": "",
            },
        }


class TestPaymentLinkCheckoutRedirectUrls:
    def test_returns_configured_redirect_urls(self):
        checkout = PaymentLinkCheckoutFactory(
            success_redirect_url="https://example.com/success",
            cancel_redirect_url="https://example.com/cancel",
        )

        assert checkout.get_redirect_urls() == {
            "success": "https://example.com/success",
            "cancel": "https://example.com/cancel",
        }

    def test_returns_none_for_unconfigured_redirect_urls(self):
        checkout = PaymentLinkCheckoutFactory(
            success_redirect_url="",
            cancel_redirect_url="",
        )

        assert checkout.get_redirect_urls() == {
            "success": None,
            "cancel": None,
        }


class TestPaymentLinkCheckoutChoiceCoverage:
    @pytest.mark.parametrize(
        "layout",
        PaymentLinkCheckout.Layout.values,
    )
    def test_accepts_supported_layouts(self, layout):
        checkout = PaymentLinkCheckoutFactory.build(layout=layout)

        checkout.full_clean()

    @pytest.mark.parametrize(
        "mode",
        PaymentLinkCheckout.CustomerAccountMode.values,
    )
    def test_accepts_supported_customer_account_modes(self, mode):
        checkout = PaymentLinkCheckoutFactory.build(
            customer_account_mode=mode,
        )

        checkout.full_clean()

    @pytest.mark.parametrize(
        "mode",
        PaymentLinkCheckout.PhoneCollectionMode.values,
    )
    def test_accepts_supported_phone_collection_modes(self, mode):
        checkout = PaymentLinkCheckoutFactory.build(
            phone_collection_mode=mode,
        )

        checkout.full_clean()

    @pytest.mark.parametrize(
        "mode",
        PaymentLinkCheckout.AddressCollectionMode.values,
    )
    def test_accepts_supported_billing_address_modes(self, mode):
        checkout = PaymentLinkCheckoutFactory.build(
            billing_address_collection=mode,
        )

        checkout.full_clean()

    @pytest.mark.parametrize(
        "mode",
        PaymentLinkCheckout.AddressCollectionMode.values,
    )
    def test_accepts_supported_shipping_address_modes(self, mode):
        checkout = PaymentLinkCheckoutFactory.build(
            shipping_address_collection=mode,
        )

        checkout.full_clean()