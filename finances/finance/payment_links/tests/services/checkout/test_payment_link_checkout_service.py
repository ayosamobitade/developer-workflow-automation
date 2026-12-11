import uuid
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from core.finance.payment_links.models.payment_link import PaymentLink
from core.finance.payment_links.models.checkout.payment_link_checkout import (
    PaymentLinkCheckout,
)
from core.finance.payment_links.services.checkout.payment_link_checkout_service import (
    PaymentLinkCheckoutService,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def organization_id():
    return uuid.uuid4()


@pytest.fixture
def context_id():
    return uuid.uuid4()


@pytest.fixture
def payment_link_factory():
    def create_payment_link(
        *,
        organization_id=None,
        context_id=None,
        can_accept_payments=True,
        status=PaymentLink.Status.ACTIVE,
        **overrides,
    ):
        values = {
            "organization_id": organization_id or uuid.uuid4(),
            "context_id": context_id,
            "name": "Test payment link",
            "slug": f"test-payment-link-{uuid.uuid4().hex}",
            "amount_mode": PaymentLink.AmountMode.CUSTOMER_DEFINED,
            "currency": "NGN",
            "status": status,
            "is_active": True,
            "can_accept_payments": can_accept_payments,
            "token": uuid.uuid4().hex,
        }
        values.update(overrides)
        return PaymentLink.objects.create(**values)

    return create_payment_link


@pytest.fixture
def payment_link(payment_link_factory, organization_id, context_id):
    return payment_link_factory(
        organization_id=organization_id,
        context_id=context_id,
    )


@pytest.fixture
def checkout(payment_link):
    return PaymentLinkCheckoutService.create_checkout(payment_link)


@pytest.fixture
def disabled_checkout(payment_link_factory):
    payment_link = payment_link_factory()
    return PaymentLinkCheckoutService.create_checkout(
        payment_link,
        is_enabled=False,
    )


class TestCreateCheckout:
    def test_creates_checkout_with_model_defaults(self, payment_link):
        checkout = PaymentLinkCheckoutService.create_checkout(payment_link)

        assert isinstance(checkout, PaymentLinkCheckout)
        assert checkout.pk is not None
        assert checkout.payment_link_id == payment_link.pk
        assert checkout.is_enabled is True
        assert checkout.layout == PaymentLinkCheckout.Layout.STANDARD
        assert checkout.metadata == {}

    def test_persists_checkout(self, payment_link):
        checkout = PaymentLinkCheckoutService.create_checkout(payment_link)

        assert PaymentLinkCheckout.objects.filter(pk=checkout.pk).exists()

    def test_copies_organization_and_context_from_payment_link(
        self,
        payment_link,
    ):
        checkout = PaymentLinkCheckoutService.create_checkout(payment_link)

        assert checkout.organization_id == payment_link.organization_id
        assert checkout.context_id == payment_link.context_id

    def test_copies_null_context_from_payment_link(
        self,
        payment_link_factory,
    ):
        payment_link = payment_link_factory(context_id=None)

        checkout = PaymentLinkCheckoutService.create_checkout(payment_link)

        assert checkout.context_id is None

    def test_cannot_override_organization_id(self, payment_link):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.create_checkout(
                payment_link,
                organization_id=uuid.uuid4(),
            )

        assert "organization_id" in exc_info.value.message_dict

    def test_cannot_override_context_id(self, payment_link):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.create_checkout(
                payment_link,
                context_id=uuid.uuid4(),
            )

        assert "context_id" in exc_info.value.message_dict

    def test_cannot_override_payment_link(self, payment_link):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.create_checkout(
                payment_link,
                payment_link=payment_link,
            )

        assert "payment_link" in exc_info.value.message_dict

    def test_rejects_none_payment_link(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.create_checkout(None)

        assert "payment_link" in exc_info.value.message_dict

    def test_rejects_unsaved_payment_link(self):
        payment_link = PaymentLink(
            organization_id=uuid.uuid4(),
            name="Unsaved payment link",
            slug="unsaved-payment-link",
        )

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.create_checkout(payment_link)

        assert "payment_link" in exc_info.value.message_dict

    def test_accepts_valid_checkout_settings(self, payment_link):
        checkout = PaymentLinkCheckoutService.create_checkout(
            payment_link,
            layout=PaymentLinkCheckout.Layout.COMPACT,
            collect_customer_name=False,
            collect_customer_email=True,
            allow_customer_note=True,
            customer_note_label="Additional instructions",
            metadata={"source": "website"},
        )

        assert checkout.layout == PaymentLinkCheckout.Layout.COMPACT
        assert checkout.collect_customer_name is False
        assert checkout.collect_customer_email is True
        assert checkout.allow_customer_note is True
        assert checkout.customer_note_label == "Additional instructions"
        assert checkout.metadata == {"source": "website"}

    def test_rejects_unknown_fields(self, payment_link):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.create_checkout(
                payment_link,
                unsupported_setting=True,
            )

        assert "updates" in exc_info.value.message_dict

    def test_rejects_non_boolean_boolean_fields(self, payment_link):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.create_checkout(
                payment_link,
                is_enabled="yes",
            )

        assert "is_enabled" in exc_info.value.message_dict

    def test_rejects_non_dictionary_metadata(self, payment_link):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.create_checkout(
                payment_link,
                metadata=["invalid"],
            )

        assert "metadata" in exc_info.value.message_dict

    def test_model_validation_rejects_required_note_without_enabled_note(
        self,
        payment_link,
    ):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.create_checkout(
                payment_link,
                customer_note_required=True,
                allow_customer_note=False,
            )

        assert "customer_note_required" in exc_info.value.message_dict

    def test_model_validation_rejects_terms_acceptance_without_url(
        self,
        payment_link,
    ):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.create_checkout(
                payment_link,
                require_terms_acceptance=True,
            )

        assert "terms_url" in exc_info.value.message_dict

    def test_model_validation_rejects_privacy_acceptance_without_url(
        self,
        payment_link,
    ):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.create_checkout(
                payment_link,
                require_privacy_policy_acceptance=True,
            )

        assert "privacy_policy_url" in exc_info.value.message_dict

    def test_model_validation_rejects_invalid_expiration(
        self,
        payment_link,
    ):
        with pytest.raises(ValidationError):
            PaymentLinkCheckoutService.create_checkout(
                payment_link,
                checkout_expiration_minutes=0,
            )

    def test_model_validation_rejects_whitespace_locale(
        self,
        payment_link,
    ):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.create_checkout(
                payment_link,
                locale=" en ",
            )

        assert "locale" in exc_info.value.message_dict

    def test_validate_false_skips_model_full_clean(self, payment_link):
        checkout = PaymentLinkCheckoutService.create_checkout(
            payment_link,
            validate=False,
            require_terms_acceptance=True,
        )

        assert checkout.pk is not None
        assert checkout.require_terms_acceptance is True


class TestGetOrCreateCheckout:
    def test_creates_checkout_when_one_does_not_exist(self, payment_link):
        checkout, created = (
            PaymentLinkCheckoutService.get_or_create_checkout(payment_link)
        )

        assert created is True
        assert checkout.payment_link_id == payment_link.pk
        assert PaymentLinkCheckout.objects.filter(pk=checkout.pk).exists()

    def test_returns_existing_checkout_without_creating_another(
        self,
        payment_link,
    ):
        existing = PaymentLinkCheckoutService.create_checkout(
            payment_link,
            layout=PaymentLinkCheckout.Layout.COMPACT,
        )

        checkout, created = (
            PaymentLinkCheckoutService.get_or_create_checkout(
                payment_link,
                defaults={"layout": PaymentLinkCheckout.Layout.EXPANDED},
            )
        )

        assert created is False
        assert checkout.pk == existing.pk
        assert checkout.layout == PaymentLinkCheckout.Layout.COMPACT
        assert PaymentLinkCheckout.objects.filter(
            payment_link=payment_link
        ).count() == 1

    def test_uses_defaults_when_creating(self, payment_link):
        checkout, created = (
            PaymentLinkCheckoutService.get_or_create_checkout(
                payment_link,
                defaults={
                    "layout": PaymentLinkCheckout.Layout.EXPANDED,
                    "collect_customer_name": False,
                },
            )
        )

        assert created is True
        assert checkout.layout == PaymentLinkCheckout.Layout.EXPANDED
        assert checkout.collect_customer_name is False

    def test_rejects_none_payment_link(self):
        with pytest.raises(ValidationError):
            PaymentLinkCheckoutService.get_or_create_checkout(None)

    def test_rejects_unsaved_payment_link(self):
        payment_link = PaymentLink(
            organization_id=uuid.uuid4(),
            name="Unsaved payment link",
            slug="unsaved-payment-link",
        )

        with pytest.raises(ValidationError):
            PaymentLinkCheckoutService.get_or_create_checkout(payment_link)

    def test_rejects_protected_default_fields(self, payment_link):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.get_or_create_checkout(
                payment_link,
                defaults={"organization_id": uuid.uuid4()},
            )

        assert "organization_id" in exc_info.value.message_dict

    def test_rejects_invalid_defaults(self, payment_link):
        with pytest.raises(ValidationError):
            PaymentLinkCheckoutService.get_or_create_checkout(
                payment_link,
                defaults={"customer_note_required": True},
            )


class TestCheckoutRetrieval:
    def test_get_checkout_returns_checkout_by_id(self, checkout):
        result = PaymentLinkCheckoutService.get_checkout(checkout.pk)

        assert result.pk == checkout.pk

    def test_get_by_id_is_an_alias(self, checkout):
        result = PaymentLinkCheckoutService.get_by_id(checkout.pk)

        assert result.pk == checkout.pk

    def test_get_checkout_returns_none_for_missing_id(self):
        assert PaymentLinkCheckoutService.get_checkout(None) is None

    def test_get_checkout_returns_none_for_unknown_id(self):
        assert (
            PaymentLinkCheckoutService.get_checkout(uuid.uuid4()) is None
        )

    def test_get_by_payment_link_id_returns_checkout(self, checkout):
        result = PaymentLinkCheckoutService.get_by_payment_link_id(
            checkout.payment_link_id
        )

        assert result.pk == checkout.pk

    def test_get_by_payment_link_id_returns_none_for_missing_id(self):
        assert (
            PaymentLinkCheckoutService.get_by_payment_link_id(None) is None
        )

    def test_get_by_payment_link_returns_checkout(
        self,
        payment_link,
        checkout,
    ):
        result = PaymentLinkCheckoutService.get_by_payment_link(payment_link)

        assert result.pk == checkout.pk

    def test_get_by_payment_link_returns_none_for_none(self):
        assert PaymentLinkCheckoutService.get_by_payment_link(None) is None

    def test_get_by_payment_link_returns_none_for_unsaved_instance(self):
        payment_link = PaymentLink(
            organization_id=uuid.uuid4(),
            name="Unsaved payment link",
            slug="unsaved-payment-link",
        )

        assert (
            PaymentLinkCheckoutService.get_by_payment_link(payment_link)
            is None
        )

    def test_get_all_returns_all_checkouts(
        self,
        payment_link_factory,
    ):
        links = [payment_link_factory() for _ in range(3)]
        checkouts = [
            PaymentLinkCheckoutService.create_checkout(link)
            for link in links
        ]

        results = list(PaymentLinkCheckoutService.get_all())

        assert {item.pk for item in results} >= {
            item.pk for item in checkouts
        }


class TestUpdateCheckout:
    def test_updates_supported_fields(self, checkout):
        PaymentLinkCheckoutService.update_checkout(
            checkout,
            layout=PaymentLinkCheckout.Layout.EXPANDED,
            collect_customer_name=False,
            collect_customer_email=False,
            locale="en",
        )

        checkout.refresh_from_db()

        assert checkout.layout == PaymentLinkCheckout.Layout.EXPANDED
        assert checkout.collect_customer_name is False
        assert checkout.collect_customer_email is False
        assert checkout.locale == "en"

    def test_persists_updates(self, checkout):
        PaymentLinkCheckoutService.update_checkout(
            checkout,
            success_message="Payment completed.",
        )

        refreshed = PaymentLinkCheckout.objects.get(pk=checkout.pk)

        assert refreshed.success_message == "Payment completed."

    def test_returns_same_checkout_instance(self, checkout):
        result = PaymentLinkCheckoutService.update_checkout(
            checkout,
            is_enabled=False,
        )

        assert result is checkout

    def test_rejects_non_checkout_instance(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.update_checkout(
                object(),
                is_enabled=False,
            )

        assert "checkout" in exc_info.value.message_dict

    def test_rejects_unsaved_checkout(self, payment_link):
        unsaved_checkout = PaymentLinkCheckout(
            payment_link=payment_link,
            organization_id=payment_link.organization_id,
            context_id=payment_link.context_id,
        )

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.update_checkout(
                unsaved_checkout,
                is_enabled=False,
            )

        assert "checkout" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "protected_field",
        [
            "id",
            "payment_link",
            "payment_link_id",
            "organization_id",
            "context_id",
            "created_at",
            "updated_at",
        ],
    )
    def test_rejects_protected_fields(self, checkout, protected_field):
        value = uuid.uuid4()

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.update_checkout(
                checkout,
                **{protected_field: value},
            )

        assert protected_field in exc_info.value.message_dict

    def test_rejects_unknown_fields(self, checkout):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.update_checkout(
                checkout,
                unsupported_setting="value",
            )

        assert "updates" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "field_name",
        [
            "is_enabled",
            "collect_customer_name",
            "collect_customer_email",
            "allow_save_payment_method",
            "allow_customer_note",
            "customer_note_required",
            "show_order_summary",
            "show_payment_reference",
            "require_terms_acceptance",
            "require_privacy_policy_acceptance",
        ],
    )
    def test_rejects_non_boolean_values(self, checkout, field_name):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.update_checkout(
                checkout,
                **{field_name: "true"},
            )

        assert field_name in exc_info.value.message_dict

    def test_rejects_non_dictionary_metadata(self, checkout):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.update_checkout(
                checkout,
                metadata=["not", "a", "dictionary"],
            )

        assert "metadata" in exc_info.value.message_dict

    def test_validation_failure_does_not_persist_invalid_settings(
        self,
        checkout,
    ):
        with pytest.raises(ValidationError):
            PaymentLinkCheckoutService.update_checkout(
                checkout,
                customer_note_required=True,
            )

        checkout.refresh_from_db()

        assert checkout.customer_note_required is False

    def test_validate_false_skips_model_validation(self, checkout):
        PaymentLinkCheckoutService.update_checkout(
            checkout,
            validate=False,
            customer_note_required=True,
        )

        checkout.refresh_from_db()

        assert checkout.customer_note_required is True

    def test_update_settings_accepts_dictionary(self, checkout):
        result = PaymentLinkCheckoutService.update_settings(
            checkout,
            {
                "layout": PaymentLinkCheckout.Layout.COMPACT,
                "show_order_summary": False,
            },
        )

        assert result.layout == PaymentLinkCheckout.Layout.COMPACT
        assert result.show_order_summary is False

    def test_update_settings_rejects_non_dictionary(self, checkout):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.update_settings(
                checkout,
                [("is_enabled", False)],
            )

        assert "settings" in exc_info.value.message_dict


class TestCheckoutLifecycle:
    def test_enable_checkout(self, disabled_checkout):
        PaymentLinkCheckoutService.enable_checkout(disabled_checkout)

        disabled_checkout.refresh_from_db()

        assert disabled_checkout.is_enabled is True

    def test_disable_checkout(self, checkout):
        PaymentLinkCheckoutService.disable_checkout(checkout)

        checkout.refresh_from_db()

        assert checkout.is_enabled is False

    def test_set_enabled_true(self, checkout):
        PaymentLinkCheckoutService.set_enabled(checkout, True)

        checkout.refresh_from_db()

        assert checkout.is_enabled is True

    def test_set_enabled_false(self, checkout):
        PaymentLinkCheckoutService.set_enabled(checkout, False)

        checkout.refresh_from_db()

        assert checkout.is_enabled is False

    @pytest.mark.parametrize("value", ["true", 1, None, [], {}])
    def test_set_enabled_rejects_non_boolean_values(self, checkout, value):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.set_enabled(checkout, value)

        assert "is_enabled" in exc_info.value.message_dict


class TestCheckoutMetadata:
    def test_update_metadata_replaces_existing_metadata(self, checkout):
        checkout.metadata = {"old": "value"}
        checkout.save(update_fields=["metadata"])

        PaymentLinkCheckoutService.update_metadata(
            checkout,
            {"new": "value"},
        )

        checkout.refresh_from_db()

        assert checkout.metadata == {"new": "value"}

    def test_update_metadata_rejects_non_dictionary(self, checkout):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.update_metadata(
                checkout,
                ["invalid"],
            )

        assert "metadata" in exc_info.value.message_dict

    def test_merge_metadata_preserves_existing_keys(self, checkout):
        checkout.metadata = {
            "existing": "value",
            "shared": "old",
        }
        checkout.save(update_fields=["metadata"])

        PaymentLinkCheckoutService.merge_metadata(
            checkout,
            {
                "added": "new",
                "shared": "updated",
            },
        )

        checkout.refresh_from_db()

        assert checkout.metadata == {
            "existing": "value",
            "shared": "updated",
            "added": "new",
        }

    def test_merge_metadata_rejects_non_dictionary(self, checkout):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.merge_metadata(
                checkout,
                "invalid",
            )

        assert "metadata" in exc_info.value.message_dict

    def test_remove_metadata_key(self, checkout):
        checkout.metadata = {
            "keep": "value",
            "remove": "value",
        }
        checkout.save(update_fields=["metadata"])

        PaymentLinkCheckoutService.remove_metadata_keys(
            checkout,
            "remove",
        )

        checkout.refresh_from_db()

        assert checkout.metadata == {"keep": "value"}

    def test_remove_multiple_metadata_keys(self, checkout):
        checkout.metadata = {
            "keep": "value",
            "first": 1,
            "second": 2,
        }
        checkout.save(update_fields=["metadata"])

        PaymentLinkCheckoutService.remove_metadata_keys(
            checkout,
            ["first", "second"],
        )

        checkout.refresh_from_db()

        assert checkout.metadata == {"keep": "value"}

    def test_remove_metadata_keys_ignores_missing_keys(self, checkout):
        checkout.metadata = {"keep": "value"}
        checkout.save(update_fields=["metadata"])

        PaymentLinkCheckoutService.remove_metadata_keys(
            checkout,
            ["missing", "also_missing"],
        )

        checkout.refresh_from_db()

        assert checkout.metadata == {"keep": "value"}

    def test_remove_metadata_keys_rejects_invalid_collection(self, checkout):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.remove_metadata_keys(
                checkout,
                123,
            )

        assert "keys" in exc_info.value.message_dict


class TestSpecializedCheckoutUpdates:
    def test_update_customer_information_settings(self, checkout):
        PaymentLinkCheckoutService.update_customer_information_settings(
            checkout,
            collect_name=False,
            collect_email=False,
            phone_collection_mode=(
                PaymentLinkCheckout.PhoneCollectionMode.REQUIRED
            ),
            customer_account_mode=(
                PaymentLinkCheckout.CustomerAccountMode.OPTIONAL
            ),
        )

        checkout.refresh_from_db()

        assert checkout.collect_customer_name is False
        assert checkout.collect_customer_email is False
        assert (
            checkout.phone_collection_mode
            == PaymentLinkCheckout.PhoneCollectionMode.REQUIRED
        )
        assert (
            checkout.customer_account_mode
            == PaymentLinkCheckout.CustomerAccountMode.OPTIONAL
        )

    def test_customer_information_update_ignores_none_values(self, checkout):
        original_name_setting = checkout.collect_customer_name
        original_email_setting = checkout.collect_customer_email

        PaymentLinkCheckoutService.update_customer_information_settings(
            checkout,
            collect_name=None,
            collect_email=None,
        )

        checkout.refresh_from_db()

        assert checkout.collect_customer_name is original_name_setting
        assert checkout.collect_customer_email is original_email_setting

    def test_update_address_collection_settings(self, checkout):
        PaymentLinkCheckoutService.update_address_collection_settings(
            checkout,
            billing_address_collection=(
                PaymentLinkCheckout.AddressCollectionMode.REQUIRED
            ),
            shipping_address_collection=(
                PaymentLinkCheckout.AddressCollectionMode.OPTIONAL
            ),
        )

        checkout.refresh_from_db()

        assert (
            checkout.billing_address_collection
            == PaymentLinkCheckout.AddressCollectionMode.REQUIRED
        )
        assert (
            checkout.shipping_address_collection
            == PaymentLinkCheckout.AddressCollectionMode.OPTIONAL
        )

    def test_update_customer_note_settings(self, checkout):
        PaymentLinkCheckoutService.update_customer_note_settings(
            checkout,
            enabled=True,
            required=True,
            label="Order instructions",
        )

        checkout.refresh_from_db()

        assert checkout.allow_customer_note is True
        assert checkout.customer_note_required is True
        assert checkout.customer_note_label == "Order instructions"

    def test_update_customer_note_settings_can_disable_requirement(
        self,
        checkout,
    ):
        PaymentLinkCheckoutService.update_customer_note_settings(
            checkout,
            enabled=True,
            required=True,
        )
        PaymentLinkCheckoutService.update_customer_note_settings(
            checkout,
            required=False,
        )

        checkout.refresh_from_db()

        assert checkout.allow_customer_note is True
        assert checkout.customer_note_required is False

    def test_update_acceptance_settings(self, checkout):
        PaymentLinkCheckoutService.update_acceptance_settings(
            checkout,
            require_terms=True,
            terms_url="https://example.com/terms",
            terms_label="I accept the terms",
            require_privacy_policy=True,
            privacy_policy_url="https://example.com/privacy",
            privacy_label="I accept the privacy policy",
        )

        checkout.refresh_from_db()

        assert checkout.require_terms_acceptance is True
        assert checkout.terms_url == "https://example.com/terms"
        assert checkout.terms_acceptance_label == "I accept the terms"
        assert checkout.require_privacy_policy_acceptance is True
        assert checkout.privacy_policy_url == "https://example.com/privacy"
        assert (
            checkout.privacy_acceptance_label
            == "I accept the privacy policy"
        )

    def test_update_redirect_settings(self, checkout):
        PaymentLinkCheckoutService.update_redirect_settings(
            checkout,
            success_redirect_url="https://example.com/success",
            cancel_redirect_url="https://example.com/cancel",
        )

        checkout.refresh_from_db()

        assert (
            checkout.success_redirect_url
            == "https://example.com/success"
        )
        assert (
            checkout.cancel_redirect_url
            == "https://example.com/cancel"
        )

    def test_update_checkout_messages(self, checkout):
        PaymentLinkCheckoutService.update_checkout_messages(
            checkout,
            success_message="Your payment was successful.",
            failure_message="Your payment could not be completed.",
        )

        checkout.refresh_from_db()

        assert checkout.success_message == "Your payment was successful."
        assert (
            checkout.failure_message
            == "Your payment could not be completed."
        )

    def test_update_presentation_settings(self, checkout):
        PaymentLinkCheckoutService.update_presentation_settings(
            checkout,
            layout=PaymentLinkCheckout.Layout.EXPANDED,
            show_order_summary=False,
            show_payment_reference=False,
        )

        checkout.refresh_from_db()

        assert checkout.layout == PaymentLinkCheckout.Layout.EXPANDED
        assert checkout.show_order_summary is False
        assert checkout.show_payment_reference is False

    def test_update_expiration_settings(self, checkout):
        PaymentLinkCheckoutService.update_expiration_settings(
            checkout,
            30,
        )

        checkout.refresh_from_db()

        assert checkout.checkout_expiration_minutes == 30

    def test_clear_expiration_settings(self, checkout):
        PaymentLinkCheckoutService.update_expiration_settings(
            checkout,
            30,
        )
        PaymentLinkCheckoutService.update_expiration_settings(
            checkout,
            None,
        )

        checkout.refresh_from_db()

        assert checkout.checkout_expiration_minutes is None

    @pytest.mark.parametrize("value", [0, -1, True, False, 1.5, "30"])
    def test_update_expiration_rejects_invalid_values(self, checkout, value):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.update_expiration_settings(
                checkout,
                value,
            )

        assert "checkout_expiration_minutes" in exc_info.value.message_dict

    def test_update_locale(self, checkout):
        PaymentLinkCheckoutService.update_locale(checkout, "en-GB")

        checkout.refresh_from_db()

        assert checkout.locale == "en-GB"

    def test_update_locale_rejects_non_string(self, checkout):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.update_locale(checkout, None)

        assert "locale" in exc_info.value.message_dict

    def test_update_locale_rejects_surrounding_whitespace(self, checkout):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.update_locale(checkout, " en ")

        assert "locale" in exc_info.value.message_dict


class TestCheckoutDeletion:
    def test_delete_checkout_removes_record(self, checkout):
        checkout_id = checkout.pk

        result = PaymentLinkCheckoutService.delete_checkout(checkout)

        assert result is None
        assert not PaymentLinkCheckout.objects.filter(
            pk=checkout_id
        ).exists()

    def test_delete_checkout_rejects_non_checkout(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.delete_checkout(object())

        assert "checkout" in exc_info.value.message_dict

    def test_delete_checkout_rejects_unsaved_checkout(self, payment_link):
        checkout = PaymentLinkCheckout(
            payment_link=payment_link,
            organization_id=payment_link.organization_id,
            context_id=payment_link.context_id,
        )

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.delete_checkout(checkout)

        assert "checkout" in exc_info.value.message_dict

    def test_delete_by_payment_link_deletes_checkout(
        self,
        payment_link,
        checkout,
    ):
        result = PaymentLinkCheckoutService.delete_by_payment_link(
            payment_link
        )

        assert result == 1
        assert not PaymentLinkCheckout.objects.filter(
            pk=checkout.pk
        ).exists()

    def test_delete_by_payment_link_returns_zero_without_checkout(
        self,
        payment_link,
    ):
        result = PaymentLinkCheckoutService.delete_by_payment_link(
            payment_link
        )

        assert result == 0

    def test_delete_by_payment_link_accepts_none(self):
        assert PaymentLinkCheckoutService.delete_by_payment_link(None) == 0


class TestTenantScopedQueries:
    def test_get_for_organization_returns_only_organization_checkouts(
        self,
        payment_link_factory,
    ):
        organization_id = uuid.uuid4()
        matching_link = payment_link_factory(
            organization_id=organization_id,
        )
        other_link = payment_link_factory()

        matching_checkout = PaymentLinkCheckoutService.create_checkout(
            matching_link
        )
        other_checkout = PaymentLinkCheckoutService.create_checkout(
            other_link
        )

        results = PaymentLinkCheckoutService.get_for_organization(
            organization_id
        )

        result_ids = set(results.values_list("pk", flat=True))

        assert matching_checkout.pk in result_ids
        assert other_checkout.pk not in result_ids

    def test_get_for_context_scopes_by_organization_and_context(
        self,
        payment_link_factory,
    ):
        organization_id = uuid.uuid4()
        context_id = uuid.uuid4()

        matching_link = payment_link_factory(
            organization_id=organization_id,
            context_id=context_id,
        )
        other_context_link = payment_link_factory(
            organization_id=organization_id,
            context_id=uuid.uuid4(),
        )
        other_organization_link = payment_link_factory(
            organization_id=uuid.uuid4(),
            context_id=context_id,
        )

        matching_checkout = PaymentLinkCheckoutService.create_checkout(
            matching_link
        )
        other_context_checkout = PaymentLinkCheckoutService.create_checkout(
            other_context_link
        )
        other_organization_checkout = (
            PaymentLinkCheckoutService.create_checkout(
                other_organization_link
            )
        )

        results = PaymentLinkCheckoutService.get_for_context(
            organization_id,
            context_id,
        )
        result_ids = set(results.values_list("pk", flat=True))

        assert matching_checkout.pk in result_ids
        assert other_context_checkout.pk not in result_ids
        assert other_organization_checkout.pk not in result_ids

    def test_get_platform_level_for_organization(
        self,
        payment_link_factory,
    ):
        organization_id = uuid.uuid4()

        platform_link = payment_link_factory(
            organization_id=organization_id,
            context_id=None,
        )
        contextual_link = payment_link_factory(
            organization_id=organization_id,
            context_id=uuid.uuid4(),
        )

        platform_checkout = PaymentLinkCheckoutService.create_checkout(
            platform_link
        )
        contextual_checkout = PaymentLinkCheckoutService.create_checkout(
            contextual_link
        )

        results = PaymentLinkCheckoutService.get_platform_level_for_organization(
            organization_id
        )
        result_ids = set(results.values_list("pk", flat=True))

        assert platform_checkout.pk in result_ids
        assert contextual_checkout.pk not in result_ids

    def test_tenant_ownership_is_derived_from_payment_link(
        self,
        payment_link_factory,
    ):
        organization_id = uuid.uuid4()
        context_id = uuid.uuid4()
        payment_link = payment_link_factory(
            organization_id=organization_id,
            context_id=context_id,
        )

        checkout = PaymentLinkCheckoutService.create_checkout(payment_link)

        assert checkout.organization_id == organization_id
        assert checkout.context_id == context_id


class TestCheckoutSelectorPassthroughs:
    def test_get_enabled_and_disabled(self, payment_link_factory):
        enabled_link = payment_link_factory()
        disabled_link = payment_link_factory()

        enabled_checkout = PaymentLinkCheckoutService.create_checkout(
            enabled_link,
            is_enabled=True,
        )
        disabled_checkout = PaymentLinkCheckoutService.create_checkout(
            disabled_link,
            is_enabled=False,
        )

        enabled_ids = set(
            PaymentLinkCheckoutService.get_enabled().values_list(
                "pk",
                flat=True,
            )
        )
        disabled_ids = set(
            PaymentLinkCheckoutService.get_disabled().values_list(
                "pk",
                flat=True,
            )
        )

        assert enabled_checkout.pk in enabled_ids
        assert disabled_checkout.pk not in enabled_ids
        assert disabled_checkout.pk in disabled_ids
        assert enabled_checkout.pk not in disabled_ids

    def test_get_enabled_for_organization(
        self,
        payment_link_factory,
    ):
        organization_id = uuid.uuid4()
        matching_link = payment_link_factory(
            organization_id=organization_id,
        )
        disabled_link = payment_link_factory(
            organization_id=organization_id,
        )
        other_link = payment_link_factory()

        matching_checkout = PaymentLinkCheckoutService.create_checkout(
            matching_link,
            is_enabled=True,
        )
        disabled_checkout = PaymentLinkCheckoutService.create_checkout(
            disabled_link,
            is_enabled=False,
        )
        other_checkout = PaymentLinkCheckoutService.create_checkout(
            other_link,
            is_enabled=True,
        )

        results = PaymentLinkCheckoutService.get_enabled_for_organization(
            organization_id
        )
        result_ids = set(results.values_list("pk", flat=True))

        assert matching_checkout.pk in result_ids
        assert disabled_checkout.pk not in result_ids
        assert other_checkout.pk not in result_ids

    def test_get_enabled_for_context(
        self,
        payment_link_factory,
    ):
        organization_id = uuid.uuid4()
        context_id = uuid.uuid4()

        matching_link = payment_link_factory(
            organization_id=organization_id,
            context_id=context_id,
        )
        other_context_link = payment_link_factory(
            organization_id=organization_id,
            context_id=uuid.uuid4(),
        )

        matching_checkout = PaymentLinkCheckoutService.create_checkout(
            matching_link,
            is_enabled=True,
        )
        other_checkout = PaymentLinkCheckoutService.create_checkout(
            other_context_link,
            is_enabled=True,
        )

        results = PaymentLinkCheckoutService.get_enabled_for_context(
            organization_id,
            context_id,
        )
        result_ids = set(results.values_list("pk", flat=True))

        assert matching_checkout.pk in result_ids
        assert other_checkout.pk not in result_ids

    def test_get_available_requires_enabled_checkout_and_payment_link(
        self,
        payment_link_factory,
    ):
        available_link = payment_link_factory(can_accept_payments=True)
        unavailable_link = payment_link_factory(can_accept_payments=False)
        disabled_checkout_link = payment_link_factory(
            can_accept_payments=True
        )

        available_checkout = PaymentLinkCheckoutService.create_checkout(
            available_link,
            is_enabled=True,
        )
        unavailable_checkout = PaymentLinkCheckoutService.create_checkout(
            unavailable_link,
            is_enabled=True,
        )
        disabled_checkout = PaymentLinkCheckoutService.create_checkout(
            disabled_checkout_link,
            is_enabled=False,
        )

        results = PaymentLinkCheckoutService.get_available()
        result_ids = set(results.values_list("pk", flat=True))

        assert available_checkout.pk in result_ids
        assert unavailable_checkout.pk not in result_ids
        assert disabled_checkout.pk not in result_ids

    def test_get_available_for_organization(
        self,
        payment_link_factory,
    ):
        organization_id = uuid.uuid4()
        available_link = payment_link_factory(
            organization_id=organization_id,
            can_accept_payments=True,
        )
        unavailable_link = payment_link_factory(
            organization_id=organization_id,
            can_accept_payments=False,
        )
        other_link = payment_link_factory(can_accept_payments=True)

        available_checkout = PaymentLinkCheckoutService.create_checkout(
            available_link
        )
        unavailable_checkout = PaymentLinkCheckoutService.create_checkout(
            unavailable_link
        )
        other_checkout = PaymentLinkCheckoutService.create_checkout(other_link)

        results = PaymentLinkCheckoutService.get_available_for_organization(
            organization_id
        )
        result_ids = set(results.values_list("pk", flat=True))

        assert available_checkout.pk in result_ids
        assert unavailable_checkout.pk not in result_ids
        assert other_checkout.pk not in result_ids

    def test_get_available_for_context(
        self,
        payment_link_factory,
    ):
        organization_id = uuid.uuid4()
        context_id = uuid.uuid4()

        matching_link = payment_link_factory(
            organization_id=organization_id,
            context_id=context_id,
            can_accept_payments=True,
        )
        other_link = payment_link_factory(
            organization_id=organization_id,
            context_id=uuid.uuid4(),
            can_accept_payments=True,
        )

        matching_checkout = PaymentLinkCheckoutService.create_checkout(
            matching_link
        )
        other_checkout = PaymentLinkCheckoutService.create_checkout(other_link)

        results = PaymentLinkCheckoutService.get_available_for_context(
            organization_id,
            context_id,
        )
        result_ids = set(results.values_list("pk", flat=True))

        assert matching_checkout.pk in result_ids
        assert other_checkout.pk not in result_ids

    def test_filter_accepts_supported_fields(self, checkout):
        results = PaymentLinkCheckoutService.filter(
            payment_link_id=checkout.payment_link_id,
            is_enabled=True,
        )

        assert checkout.pk in set(results.values_list("pk", flat=True))

    def test_filter_rejects_unknown_fields(self):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.filter(unknown_field="value")

        assert "filters" in exc_info.value.message_dict

    def test_get_recent_returns_limited_results(
        self,
        payment_link_factory,
    ):
        checkouts = []
        for _ in range(3):
            link = payment_link_factory()
            checkouts.append(
                PaymentLinkCheckoutService.create_checkout(link)
            )

        results = list(PaymentLinkCheckoutService.get_recent(limit=2))

        assert len(results) == 2
        assert all(
            item.pk in {checkout.pk for checkout in checkouts}
            for item in results
        )

    def test_get_oldest_returns_limited_results(
        self,
        payment_link_factory,
    ):
        checkouts = []
        for _ in range(3):
            link = payment_link_factory()
            checkouts.append(
                PaymentLinkCheckoutService.create_checkout(link)
            )

        results = list(PaymentLinkCheckoutService.get_oldest(limit=2))

        assert len(results) == 2
        assert all(
            item.pk in {checkout.pk for checkout in checkouts}
            for item in results
        )

    @pytest.mark.parametrize("limit", [0, -1, True, False, 1.5, "2"])
    def test_get_recent_rejects_invalid_limit(self, limit):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.get_recent(limit=limit)

        assert "limit" in exc_info.value.message_dict

    @pytest.mark.parametrize("limit", [0, -1, True, False, 1.5, "2"])
    def test_get_oldest_rejects_invalid_limit(self, limit):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutService.get_oldest(limit=limit)

        assert "limit" in exc_info.value.message_dict


class TestCheckoutCounts:
    def test_count_all(self, payment_link_factory):
        initial_count = PaymentLinkCheckoutService.count_all()

        for _ in range(3):
            link = payment_link_factory()
            PaymentLinkCheckoutService.create_checkout(link)

        assert PaymentLinkCheckoutService.count_all() == initial_count + 3

    def test_count_for_organization(self, payment_link_factory):
        organization_id = uuid.uuid4()
        initial_count = PaymentLinkCheckoutService.count_for_organization(
            organization_id
        )

        for _ in range(2):
            link = payment_link_factory(organization_id=organization_id)
            PaymentLinkCheckoutService.create_checkout(link)

        other_link = payment_link_factory()
        PaymentLinkCheckoutService.create_checkout(other_link)

        assert (
            PaymentLinkCheckoutService.count_for_organization(
                organization_id
            )
            == initial_count + 2
        )

    def test_count_enabled_and_disabled(self, payment_link_factory):
        initial_enabled = PaymentLinkCheckoutService.count_enabled()
        initial_disabled = PaymentLinkCheckoutService.count_disabled()

        enabled_link = payment_link_factory()
        disabled_link = payment_link_factory()

        PaymentLinkCheckoutService.create_checkout(
            enabled_link,
            is_enabled=True,
        )
        PaymentLinkCheckoutService.create_checkout(
            disabled_link,
            is_enabled=False,
        )

        assert PaymentLinkCheckoutService.count_enabled() == initial_enabled + 1
        assert (
            PaymentLinkCheckoutService.count_disabled()
            == initial_disabled + 1
        )

    def test_count_by_layout(self, payment_link_factory):
        initial_count = PaymentLinkCheckoutService.count_by_layout(
            PaymentLinkCheckout.Layout.COMPACT
        )

        link = payment_link_factory()
        PaymentLinkCheckoutService.create_checkout(
            link,
            layout=PaymentLinkCheckout.Layout.COMPACT,
        )

        assert (
            PaymentLinkCheckoutService.count_by_layout(
                PaymentLinkCheckout.Layout.COMPACT
            )
            == initial_count + 1
        )

    def test_count_requiring_terms_acceptance(self, payment_link_factory):
        initial_count = (
            PaymentLinkCheckoutService.count_requiring_terms_acceptance()
        )

        link = payment_link_factory()
        PaymentLinkCheckoutService.create_checkout(
            link,
            require_terms_acceptance=True,
            terms_url="https://example.com/terms",
        )

        assert (
            PaymentLinkCheckoutService.count_requiring_terms_acceptance()
            == initial_count + 1
        )

    def test_count_requiring_privacy_policy_acceptance(
        self,
        payment_link_factory,
    ):
        initial_count = (
            PaymentLinkCheckoutService.count_requiring_privacy_policy_acceptance()
        )

        link = payment_link_factory()
        PaymentLinkCheckoutService.create_checkout(
            link,
            require_privacy_policy_acceptance=True,
            privacy_policy_url="https://example.com/privacy",
        )

        assert (
            PaymentLinkCheckoutService.count_requiring_privacy_policy_acceptance()
            == initial_count + 1
        )


class TestCheckoutModelHelperPassthroughs:
    def test_get_customer_information_requirements(self, checkout):
        PaymentLinkCheckoutService.update_checkout(
            checkout,
            collect_customer_name=True,
            collect_customer_email=False,
            phone_collection_mode=(
                PaymentLinkCheckout.PhoneCollectionMode.REQUIRED
            ),
            billing_address_collection=(
                PaymentLinkCheckout.AddressCollectionMode.OPTIONAL
            ),
            shipping_address_collection=(
                PaymentLinkCheckout.AddressCollectionMode.REQUIRED
            ),
            allow_customer_note=True,
            customer_note_required=True,
            customer_note_label="Instructions",
        )

        requirements = (
            PaymentLinkCheckoutService.get_customer_information_requirements(
                checkout
            )
        )

        assert requirements["name"] == {
            "enabled": True,
            "required": True,
        }
        assert requirements["email"] == {
            "enabled": False,
            "required": False,
        }
        assert requirements["phone"] == {
            "enabled": True,
            "required": True,
        }
        assert requirements["billing_address"] == {
            "enabled": True,
            "required": False,
        }
        assert requirements["shipping_address"] == {
            "enabled": True,
            "required": True,
        }
        assert requirements["customer_note"] == {
            "enabled": True,
            "required": True,
            "label": "Instructions",
        }

    def test_get_acceptance_requirements(self, checkout):
        PaymentLinkCheckoutService.update_acceptance_settings(
            checkout,
            require_terms=True,
            terms_url="https://example.com/terms",
            terms_label="Accept terms",
            require_privacy_policy=True,
            privacy_policy_url="https://example.com/privacy",
            privacy_label="Accept privacy policy",
        )

        requirements = (
            PaymentLinkCheckoutService.get_acceptance_requirements(checkout)
        )

        assert requirements["terms"] == {
            "required": True,
            "url": "https://example.com/terms",
            "label": "Accept terms",
        }
        assert requirements["privacy_policy"] == {
            "required": True,
            "url": "https://example.com/privacy",
            "label": "Accept privacy policy",
        }

    def test_get_redirect_urls(self, checkout):
        PaymentLinkCheckoutService.update_redirect_settings(
            checkout,
            success_redirect_url="https://example.com/success",
            cancel_redirect_url="https://example.com/cancel",
        )

        assert PaymentLinkCheckoutService.get_redirect_urls(checkout) == {
            "success": "https://example.com/success",
            "cancel": "https://example.com/cancel",
        }

    def test_get_redirect_urls_returns_none_for_empty_urls(self, checkout):
        assert PaymentLinkCheckoutService.get_redirect_urls(checkout) == {
            "success": None,
            "cancel": None,
        }

    def test_is_available_requires_enabled_checkout_and_accepting_link(
        self,
        checkout,
    ):
        assert PaymentLinkCheckoutService.is_available(checkout) is True

        checkout.is_enabled = False
        checkout.save(update_fields=["is_enabled"])

        assert PaymentLinkCheckoutService.is_available(checkout) is False

    def test_can_accept_payments_is_alias_for_is_available(self, checkout):
        assert (
            PaymentLinkCheckoutService.can_accept_payments(checkout)
            is PaymentLinkCheckoutService.is_available(checkout)
        )

    def test_is_available_returns_false_when_payment_link_cannot_accept(
        self,
        payment_link_factory,
    ):
        link = payment_link_factory(can_accept_payments=False)
        checkout = PaymentLinkCheckoutService.create_checkout(link)

        assert PaymentLinkCheckoutService.is_available(checkout) is False

    def test_model_helper_methods_reject_invalid_checkout(self):
        with pytest.raises(ValidationError):
            PaymentLinkCheckoutService.get_customer_information_requirements(
                object()
            )

        with pytest.raises(ValidationError):
            PaymentLinkCheckoutService.get_acceptance_requirements(object())

        with pytest.raises(ValidationError):
            PaymentLinkCheckoutService.get_redirect_urls(object())

        with pytest.raises(ValidationError):
            PaymentLinkCheckoutService.is_available(object())


class TestCheckoutModelPersistence:
    def test_checkout_one_to_one_relationship(self, payment_link, checkout):
        assert payment_link.checkout.pk == checkout.pk

    def test_deleting_payment_link_cascades_to_checkout(
        self,
        payment_link,
        checkout,
    ):
        checkout_id = checkout.pk

        payment_link.delete()

        assert not PaymentLinkCheckout.objects.filter(
            pk=checkout_id
        ).exists()

    def test_checkout_save_derives_tenant_fields_from_payment_link(
        self,
        payment_link,
    ):
        checkout = PaymentLinkCheckout(
            payment_link=payment_link,
            organization_id=uuid.uuid4(),
            context_id=uuid.uuid4(),
        )
        checkout.save()

        assert checkout.organization_id == payment_link.organization_id
        assert checkout.context_id == payment_link.context_id

    def test_checkout_save_normalizes_none_metadata(self, payment_link):
        checkout = PaymentLinkCheckout(
            payment_link=payment_link,
            organization_id=payment_link.organization_id,
            context_id=payment_link.context_id,
            metadata=None,
        )
        checkout.save()

        assert checkout.metadata == {}

    def test_checkout_string_representation(self, checkout):
        assert str(checkout) == (
            f"Checkout configuration for {checkout.payment_link}"
        )

    def test_updated_at_changes_after_update(self, checkout):
        original_updated_at = checkout.updated_at

        PaymentLinkCheckoutService.update_checkout(
            checkout,
            success_message="Updated message",
        )

        checkout.refresh_from_db()

        assert checkout.updated_at >= original_updated_at