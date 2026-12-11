import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from core.finance.payment_methods.models.alternative_payment_methods.alternative_payment_method_details import (
    AlternativePaymentMethodDetails,
)
from core.finance.payment_methods.services.alternative_payment_methods.alternative_payment_method_details_service import (
    AlternativePaymentMethodDetailsService,
)
from core.finance.payment_methods.tests.factories.alternative_payment_method_details_factory import (
    AlternativePaymentMethodDetailsFactory,
    PaymentMethodFactory,
)


pytestmark = pytest.mark.django_db

Service = AlternativePaymentMethodDetailsService
Details = AlternativePaymentMethodDetails
ActionType = Details.CustomerActionType


class TestAlternativePaymentMethodDetailsServiceCreate:
    def test_create_with_defaults(self):
        payment_method = PaymentMethodFactory()

        details = Service.create(payment_method)

        assert details.pk is not None
        assert details.payment_method_id == payment_method.pk
        assert details.customer_action_type == ActionType.NONE
        assert details.requires_customer_action is False
        assert details.customer_action_instructions == ""
        assert details.customer_action_label == ""
        assert details.country_code == ""
        assert details.currency_code == ""
        assert details.metadata == {}

    def test_create_accepts_payment_method_instance(self):
        payment_method = PaymentMethodFactory()

        details = Service.create(payment_method)

        assert details.payment_method == payment_method

    def test_create_accepts_payment_method_primary_key(self):
        payment_method = PaymentMethodFactory()

        details = Service.create(payment_method.pk)

        assert details.payment_method_id == payment_method.pk

    def test_create_with_complete_customer_action_configuration(self):
        payment_method = PaymentMethodFactory()

        details = Service.create(
            payment_method,
            customer_action_type=ActionType.REDIRECT,
            requires_customer_action=True,
            customer_action_instructions="Complete the redirect flow.",
            customer_action_label="Continue to provider",
            country_code="ng",
            currency_code="ngn",
            metadata={"flow": "redirect", "version": 1},
        )

        assert details.customer_action_type == ActionType.REDIRECT
        assert details.requires_customer_action is True
        assert details.customer_action_instructions == (
            "Complete the redirect flow."
        )
        assert details.customer_action_label == "Continue to provider"
        assert details.country_code == "NG"
        assert details.currency_code == "NGN"
        assert details.metadata == {"flow": "redirect", "version": 1}

    def test_create_normalizes_country_and_currency_codes(self):
        payment_method = PaymentMethodFactory()

        details = Service.create(
            payment_method,
            country_code="gb",
            currency_code="gbp",
        )

        assert details.country_code == "GB"
        assert details.currency_code == "GBP"

    def test_create_with_none_metadata_uses_empty_dictionary(self):
        payment_method = PaymentMethodFactory()

        details = Service.create(payment_method, metadata=None)

        assert details.metadata == {}

    def test_create_rejects_missing_payment_method(self):
        with pytest.raises(ValidationError) as exc_info:
            Service.create(None)

        assert "payment_method" in exc_info.value.message_dict

    def test_create_rejects_invalid_payment_method_id(self):
        with pytest.raises(ValidationError) as exc_info:
            Service.create(object())

        assert "payment_method" in exc_info.value.message_dict

    def test_create_rejects_missing_related_payment_method(self):
        with pytest.raises(ValidationError):
            Service.create("00000000-0000-0000-0000-000000000000")

    @pytest.mark.parametrize(
        "action_type",
        [
            ActionType.REDIRECT,
            ActionType.AUTHORIZATION,
            ActionType.CONFIRMATION,
            ActionType.USSD,
            ActionType.OTHER,
        ],
    )
    def test_create_rejects_action_type_without_action_requirement(
        self,
        action_type,
    ):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError):
            Service.create(
                payment_method,
                customer_action_type=action_type,
                requires_customer_action=False,
            )

    def test_create_rejects_required_action_with_none_action_type(self):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError):
            Service.create(
                payment_method,
                customer_action_type=ActionType.NONE,
                requires_customer_action=True,
            )

    def test_create_rejects_invalid_country_code(self):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError):
            Service.create(payment_method, country_code="NGA")

    def test_create_rejects_invalid_currency_code(self):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError):
            Service.create(payment_method, currency_code="NAI")

    def test_create_rejects_non_dictionary_metadata(self):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError):
            Service.create(payment_method, metadata=["invalid"])

    def test_create_enforces_one_details_record_per_payment_method(self):
        payment_method = PaymentMethodFactory()
        Service.create(payment_method)

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Service.create(payment_method)


class TestAlternativePaymentMethodDetailsServiceGetOrCreate:
    def test_get_or_create_creates_missing_details(self):
        payment_method = PaymentMethodFactory()

        details, created = Service.get_or_create(payment_method)

        assert created is True
        assert details.payment_method_id == payment_method.pk
        assert Details.objects.filter(payment_method=payment_method).count() == 1

    def test_get_or_create_returns_existing_details(self):
        existing = AlternativePaymentMethodDetailsFactory()

        details, created = Service.get_or_create(existing.payment_method)

        assert created is False
        assert details.pk == existing.pk

    def test_get_or_create_does_not_overwrite_existing_details_with_defaults(
        self,
    ):
        existing = AlternativePaymentMethodDetailsFactory(
            country_code="NG",
            currency_code="NGN",
            metadata={"existing": True},
        )

        details, created = Service.get_or_create(
            existing.payment_method,
            defaults={
                "country_code": "GB",
                "currency_code": "GBP",
                "metadata": {"replacement": True},
            },
        )

        assert created is False
        assert details.pk == existing.pk
        assert details.country_code == "NG"
        assert details.currency_code == "NGN"
        assert details.metadata == {"existing": True}

    def test_get_or_create_applies_defaults_when_creating(self):
        payment_method = PaymentMethodFactory()

        details, created = Service.get_or_create(
            payment_method,
            defaults={
                "customer_action_type": ActionType.USSD,
                "requires_customer_action": True,
                "customer_action_instructions": "Dial the displayed USSD code.",
                "customer_action_label": "Complete USSD payment",
                "country_code": "NG",
                "currency_code": "NGN",
                "metadata": {"flow": "ussd"},
            },
        )

        assert created is True
        assert details.customer_action_type == ActionType.USSD
        assert details.requires_customer_action is True
        assert details.customer_action_instructions == (
            "Dial the displayed USSD code."
        )
        assert details.customer_action_label == "Complete USSD payment"
        assert details.country_code == "NG"
        assert details.currency_code == "NGN"
        assert details.metadata == {"flow": "ussd"}

    def test_get_or_create_rejects_missing_payment_method(self):
        with pytest.raises(ValidationError) as exc_info:
            Service.get_or_create(None)

        assert "payment_method" in exc_info.value.message_dict

    def test_get_or_create_rejects_unsupported_default_fields(self):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError) as exc_info:
            Service.get_or_create(
                payment_method,
                defaults={"payment_method_id": payment_method.pk},
            )

        assert "fields" in exc_info.value.message_dict

    def test_get_or_create_rejects_invalid_default_configuration(self):
        payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError):
            Service.get_or_create(
                payment_method,
                defaults={
                    "customer_action_type": ActionType.REDIRECT,
                    "requires_customer_action": False,
                },
            )


class TestAlternativePaymentMethodDetailsServiceUpdate:
    def test_update_changes_supported_fields(self):
        details = AlternativePaymentMethodDetailsFactory()

        updated = Service.update(
            details.pk,
            customer_action_type=ActionType.REDIRECT,
            requires_customer_action=True,
            customer_action_instructions="Authorize the payment.",
            customer_action_label="Authorize",
            country_code="ng",
            currency_code="ngn",
            metadata={"flow": "redirect"},
        )

        assert updated.pk == details.pk
        assert updated.customer_action_type == ActionType.REDIRECT
        assert updated.requires_customer_action is True
        assert updated.customer_action_instructions == (
            "Authorize the payment."
        )
        assert updated.customer_action_label == "Authorize"
        assert updated.country_code == "NG"
        assert updated.currency_code == "NGN"
        assert updated.metadata == {"flow": "redirect"}

    def test_update_persists_changes_to_database(self):
        details = AlternativePaymentMethodDetailsFactory()

        Service.update(
            details.pk,
            customer_action_label="Continue",
            country_code="GB",
        )

        details.refresh_from_db()

        assert details.customer_action_label == "Continue"
        assert details.country_code == "GB"

    def test_update_rejects_unsupported_fields(self):
        details = AlternativePaymentMethodDetailsFactory()

        with pytest.raises(ValidationError) as exc_info:
            Service.update(details.pk, payment_method_id=details.payment_method_id)

        assert "fields" in exc_info.value.message_dict

    def test_update_rejects_payment_method_reassignment(self):
        details = AlternativePaymentMethodDetailsFactory()
        another_payment_method = PaymentMethodFactory()

        with pytest.raises(ValidationError):
            Service.update(
                details.pk,
                payment_method=another_payment_method,
            )

        details.refresh_from_db()
        assert details.payment_method_id != another_payment_method.pk

    def test_update_rejects_unknown_details_id(self):
        with pytest.raises(Details.DoesNotExist):
            Service.update("00000000-0000-0000-0000-000000000000", country_code="NG")

    def test_update_rejects_invalid_action_configuration(self):
        details = AlternativePaymentMethodDetailsFactory()

        with pytest.raises(ValidationError):
            Service.update(
                details.pk,
                customer_action_type=ActionType.REDIRECT,
                requires_customer_action=False,
            )

        details.refresh_from_db()
        assert details.customer_action_type == ActionType.NONE
        assert details.requires_customer_action is False

    def test_update_with_no_changes_preserves_record(self):
        details = AlternativePaymentMethodDetailsFactory(
            country_code="NG",
            currency_code="NGN",
        )

        updated = Service.update(details.pk)

        assert updated.pk == details.pk
        assert updated.country_code == "NG"
        assert updated.currency_code == "NGN"

    def test_update_by_payment_method_accepts_instance(self):
        details = AlternativePaymentMethodDetailsFactory()

        updated = Service.update_by_payment_method(
            details.payment_method,
            customer_action_label="Pay now",
        )

        assert updated.pk == details.pk
        assert updated.customer_action_label == "Pay now"

    def test_update_by_payment_method_accepts_primary_key(self):
        details = AlternativePaymentMethodDetailsFactory()

        updated = Service.update_by_payment_method(
            details.payment_method_id,
            country_code="GB",
        )

        assert updated.pk == details.pk
        assert updated.country_code == "GB"

    def test_update_by_payment_method_rejects_none(self):
        with pytest.raises(ValidationError) as exc_info:
            Service.update_by_payment_method(None, country_code="NG")

        assert "payment_method" in exc_info.value.message_dict

    def test_update_by_payment_method_raises_when_details_do_not_exist(self):
        payment_method = PaymentMethodFactory()

        with pytest.raises(Details.DoesNotExist):
            Service.update_by_payment_method(
                payment_method,
                country_code="NG",
            )

    def test_update_by_payment_method_rejects_unsupported_fields(self):
        details = AlternativePaymentMethodDetailsFactory()

        with pytest.raises(ValidationError) as exc_info:
            Service.update_by_payment_method(
                details.payment_method,
                payment_method_id=details.payment_method_id,
            )

        assert "fields" in exc_info.value.message_dict


class TestAlternativePaymentMethodDetailsServiceCustomerAction:
    def test_configure_customer_action_updates_action_fields(self):
        details = AlternativePaymentMethodDetailsFactory()

        updated = Service.configure_customer_action(
            details.pk,
            action_type=ActionType.REDIRECT,
            instructions="Follow the provider redirect.",
            label="Continue",
        )

        assert updated.customer_action_type == ActionType.REDIRECT
        assert updated.requires_customer_action is True
        assert updated.customer_action_instructions == (
            "Follow the provider redirect."
        )
        assert updated.customer_action_label == "Continue"
        assert updated.has_customer_action is True

    @pytest.mark.parametrize(
        "action_type",
        [
            ActionType.AUTHORIZATION,
            ActionType.CONFIRMATION,
            ActionType.USSD,
            ActionType.OTHER,
        ],
    )
    def test_configure_customer_action_supports_all_action_types(
        self,
        action_type,
    ):
        details = AlternativePaymentMethodDetailsFactory()

        updated = Service.configure_customer_action(
            details.pk,
            action_type=action_type,
        )

        assert updated.customer_action_type == action_type
        assert updated.requires_customer_action is True

    def test_configure_customer_action_rejects_none(self):
        details = AlternativePaymentMethodDetailsFactory()

        with pytest.raises(ValidationError) as exc_info:
            Service.configure_customer_action(
                details.pk,
                action_type=ActionType.NONE,
            )

        assert "customer_action_type" in exc_info.value.message_dict

    def test_configure_customer_action_rejects_invalid_action_type(self):
        details = AlternativePaymentMethodDetailsFactory()

        with pytest.raises(ValidationError) as exc_info:
            Service.configure_customer_action(
                details.pk,
                action_type="INVALID",
            )

        assert "customer_action_type" in exc_info.value.message_dict

    def test_configure_customer_action_rejects_missing_details(self):
        with pytest.raises(Details.DoesNotExist):
            Service.configure_customer_action(
                "00000000-0000-0000-0000-000000000000",
                action_type=ActionType.REDIRECT,
            )

    def test_clear_customer_action_resets_action_configuration(self):
        details = AlternativePaymentMethodDetailsFactory(
            customer_action_type=ActionType.REDIRECT,
            requires_customer_action=True,
            customer_action_instructions="Complete the redirect.",
            customer_action_label="Continue",
            country_code="NG",
            currency_code="NGN",
            metadata={"flow": "redirect"},
        )

        updated = Service.clear_customer_action(details.pk)

        assert updated.customer_action_type == ActionType.NONE
        assert updated.requires_customer_action is False
        assert updated.customer_action_instructions == ""
        assert updated.customer_action_label == ""

    def test_clear_customer_action_preserves_localization_and_metadata(self):
        details = AlternativePaymentMethodDetailsFactory(
            customer_action_type=ActionType.USSD,
            requires_customer_action=True,
            customer_action_instructions="Dial the USSD code.",
            country_code="NG",
            currency_code="NGN",
            metadata={"provider_flow": "ussd"},
        )

        updated = Service.clear_customer_action(details.pk)

        assert updated.country_code == "NG"
        assert updated.currency_code == "NGN"
        assert updated.metadata == {"provider_flow": "ussd"}

    def test_update_customer_action_instructions_changes_instructions(self):
        details = AlternativePaymentMethodDetailsFactory(
            customer_action_type=ActionType.REDIRECT,
            requires_customer_action=True,
            customer_action_instructions="Old instructions",
            customer_action_label="Old label",
        )

        updated = Service.update_customer_action_instructions(
            details.pk,
            instructions="New instructions",
        )

        assert updated.customer_action_instructions == "New instructions"
        assert updated.customer_action_label == "Old label"
        assert updated.customer_action_type == ActionType.REDIRECT
        assert updated.requires_customer_action is True

    def test_update_customer_action_instructions_can_update_label(self):
        details = AlternativePaymentMethodDetailsFactory(
            customer_action_type=ActionType.AUTHORIZATION,
            requires_customer_action=True,
        )

        updated = Service.update_customer_action_instructions(
            details.pk,
            instructions="Approve the authorization request.",
            label="Approve payment",
        )

        assert updated.customer_action_instructions == (
            "Approve the authorization request."
        )
        assert updated.customer_action_label == "Approve payment"

    def test_update_customer_action_instructions_preserves_label_when_none(
        self,
    ):
        details = AlternativePaymentMethodDetailsFactory(
            customer_action_type=ActionType.REDIRECT,
            requires_customer_action=True,
            customer_action_label="Existing label",
        )

        updated = Service.update_customer_action_instructions(
            details.pk,
            instructions="Updated instructions",
            label=None,
        )

        assert updated.customer_action_label == "Existing label"

    def test_update_customer_action_instructions_rejects_missing_details(self):
        with pytest.raises(Details.DoesNotExist):
            Service.update_customer_action_instructions(
                "00000000-0000-0000-0000-000000000000",
                instructions="Instructions",
            )

    def test_update_customer_action_instructions_validates_action_consistency(
        self,
    ):
        details = AlternativePaymentMethodDetailsFactory()

        with pytest.raises(ValidationError):
            Service.update_customer_action_instructions(
                details.pk,
                instructions="Action required.",
            )


class TestAlternativePaymentMethodDetailsServiceLocalization:
    def test_update_localization_updates_both_codes(self):
        details = AlternativePaymentMethodDetailsFactory()

        updated = Service.update_localization(
            details.pk,
            country_code="ng",
            currency_code="ngn",
        )

        assert updated.country_code == "NG"
        assert updated.currency_code == "NGN"

    def test_update_localization_updates_only_country(self):
        details = AlternativePaymentMethodDetailsFactory(
            country_code="GB",
            currency_code="GBP",
        )

        updated = Service.update_localization(
            details.pk,
            country_code="NG",
        )

        assert updated.country_code == "NG"
        assert updated.currency_code == "GBP"

    def test_update_localization_updates_only_currency(self):
        details = AlternativePaymentMethodDetailsFactory(
            country_code="GB",
            currency_code="GBP",
        )

        updated = Service.update_localization(
            details.pk,
            currency_code="NGN",
        )

        assert updated.country_code == "GB"
        assert updated.currency_code == "NGN"

    def test_update_localization_none_leaves_codes_unchanged(self):
        details = AlternativePaymentMethodDetailsFactory(
            country_code="NG",
            currency_code="NGN",
        )

        updated = Service.update_localization(
            details.pk,
            country_code=None,
            currency_code=None,
        )

        assert updated.country_code == "NG"
        assert updated.currency_code == "NGN"

    def test_update_localization_empty_string_clears_codes(self):
        details = AlternativePaymentMethodDetailsFactory(
            country_code="NG",
            currency_code="NGN",
        )

        updated = Service.update_localization(
            details.pk,
            country_code="",
            currency_code="",
        )

        assert updated.country_code == ""
        assert updated.currency_code == ""

    def test_update_localization_rejects_invalid_country_code(self):
        details = AlternativePaymentMethodDetailsFactory()

        with pytest.raises(ValidationError):
            Service.update_localization(details.pk, country_code="NGA")

    def test_update_localization_rejects_invalid_currency_code(self):
        details = AlternativePaymentMethodDetailsFactory()

        with pytest.raises(ValidationError):
            Service.update_localization(details.pk, currency_code="NAIRA")

    def test_update_localization_rejects_missing_details(self):
        with pytest.raises(Details.DoesNotExist):
            Service.update_localization(
                "00000000-0000-0000-0000-000000000000",
                country_code="NG",
            )


class TestAlternativePaymentMethodDetailsServiceMetadata:
    def test_update_metadata_replaces_existing_metadata_by_default(self):
        details = AlternativePaymentMethodDetailsFactory(
            metadata={"old_key": "old_value", "preserved": False},
        )

        updated = Service.update_metadata(
            details.pk,
            {"new_key": "new_value"},
        )

        assert updated.metadata == {"new_key": "new_value"}

    def test_update_metadata_merges_top_level_keys(self):
        details = AlternativePaymentMethodDetailsFactory(
            metadata={"existing": "value", "shared": "old"},
        )

        updated = Service.update_metadata(
            details.pk,
            {"new": "value", "shared": "new"},
            merge=True,
        )

        assert updated.metadata == {
            "existing": "value",
            "new": "value",
            "shared": "new",
        }

    def test_update_metadata_merge_preserves_existing_metadata(self):
        details = AlternativePaymentMethodDetailsFactory(
            metadata={"existing": {"nested": True}},
        )

        updated = Service.update_metadata(
            details.pk,
            {"additional": 1},
            merge=True,
        )

        assert updated.metadata == {
            "existing": {"nested": True},
            "additional": 1,
        }

    def test_update_metadata_accepts_empty_dictionary(self):
        details = AlternativePaymentMethodDetailsFactory(
            metadata={"existing": True},
        )

        updated = Service.update_metadata(details.pk, {})

        assert updated.metadata == {}

    def test_update_metadata_rejects_non_dictionary(self):
        details = AlternativePaymentMethodDetailsFactory()

        with pytest.raises(ValidationError) as exc_info:
            Service.update_metadata(details.pk, ["invalid"])

        assert "metadata" in exc_info.value.message_dict

    def test_update_metadata_rejects_none(self):
        details = AlternativePaymentMethodDetailsFactory()

        with pytest.raises(ValidationError) as exc_info:
            Service.update_metadata(details.pk, None)

        assert "metadata" in exc_info.value.message_dict

    def test_update_metadata_rejects_missing_details(self):
        with pytest.raises(Details.DoesNotExist):
            Service.update_metadata(
                "00000000-0000-0000-0000-000000000000",
                {"key": "value"},
            )

    def test_remove_metadata_key_removes_existing_key(self):
        details = AlternativePaymentMethodDetailsFactory(
            metadata={"remove": True, "keep": "value"},
        )

        updated = Service.remove_metadata_key(details.pk, "remove")

        assert updated.metadata == {"keep": "value"}

    def test_remove_metadata_key_is_idempotent_for_missing_key(self):
        details = AlternativePaymentMethodDetailsFactory(
            metadata={"keep": "value"},
        )

        updated = Service.remove_metadata_key(details.pk, "missing")

        assert updated.metadata == {"keep": "value"}

    def test_remove_metadata_key_rejects_empty_key(self):
        details = AlternativePaymentMethodDetailsFactory()

        with pytest.raises(ValidationError) as exc_info:
            Service.remove_metadata_key(details.pk, "")

        assert "key" in exc_info.value.message_dict

    def test_remove_metadata_key_rejects_missing_details(self):
        with pytest.raises(Details.DoesNotExist):
            Service.remove_metadata_key(
                "00000000-0000-0000-0000-000000000000",
                "key",
            )


class TestAlternativePaymentMethodDetailsServiceDelete:
    def test_delete_removes_details_record(self):
        details = AlternativePaymentMethodDetailsFactory()
        details_id = details.pk

        result = Service.delete(details_id)

        assert result is True
        assert not Details.objects.filter(pk=details_id).exists()

    def test_delete_preserves_associated_payment_method(self):
        details = AlternativePaymentMethodDetailsFactory()
        payment_method = details.payment_method

        Service.delete(details.pk)

        assert payment_method.__class__.objects.filter(
            pk=payment_method.pk
        ).exists()

    def test_delete_does_not_delete_other_payment_methods(self):
        details = AlternativePaymentMethodDetailsFactory()
        unrelated_payment_method = PaymentMethodFactory()

        Service.delete(details.pk)

        assert unrelated_payment_method.__class__.objects.filter(
            pk=unrelated_payment_method.pk
        ).exists()

    def test_delete_returns_true_for_existing_record(self):
        details = AlternativePaymentMethodDetailsFactory()

        assert Service.delete(details.pk) is True

    def test_delete_raises_for_missing_record(self):
        with pytest.raises(Details.DoesNotExist):
            Service.delete("00000000-0000-0000-0000-000000000000")


class TestAlternativePaymentMethodDetailsServiceRetrieval:
    def test_get_by_id_returns_matching_record(self):
        details = AlternativePaymentMethodDetailsFactory()

        result = Service.get_by_id(details.pk)

        assert result is not None
        assert result.pk == details.pk

    def test_get_by_id_returns_none_when_missing(self):
        result = Service.get_by_id("00000000-0000-0000-0000-000000000000")

        assert result is None

    def test_get_by_payment_method_returns_matching_record(self):
        details = AlternativePaymentMethodDetailsFactory()

        result = Service.get_by_payment_method(details.payment_method)

        assert result is not None
        assert result.pk == details.pk

    def test_get_by_payment_method_accepts_primary_key(self):
        details = AlternativePaymentMethodDetailsFactory()

        result = Service.get_by_payment_method(
            details.payment_method_id
        )

        assert result is not None
        assert result.pk == details.pk

    def test_get_by_payment_method_returns_none_for_none(self):
        assert Service.get_by_payment_method(None) is None

    def test_get_by_payment_method_returns_none_when_missing(self):
        payment_method = PaymentMethodFactory()

        assert Service.get_by_payment_method(payment_method) is None

    def test_get_required_returns_matching_record(self):
        details = AlternativePaymentMethodDetailsFactory()

        result = Service.get_required(details.pk)

        assert result.pk == details.pk

    def test_get_required_raises_when_missing(self):
        with pytest.raises(Details.DoesNotExist):
            Service.get_required("00000000-0000-0000-0000-000000000000")

    def test_list_requiring_customer_action_returns_only_required_records(self):
        required = AlternativePaymentMethodDetailsFactory(
            customer_action_type=ActionType.REDIRECT,
            requires_customer_action=True,
        )
        AlternativePaymentMethodDetailsFactory()

        results = Service.list_requiring_customer_action()

        assert list(results) == [required]

    def test_list_available_payment_methods_returns_only_available_records(
        self,
    ):
        available = AlternativePaymentMethodDetailsFactory(
            payment_method__status="ACTIVE",
            payment_method__is_active=True,
            payment_method__verification_status="NOT_REQUIRED",
        )
        AlternativePaymentMethodDetailsFactory(
            payment_method__status="PENDING",
            payment_method__is_active=False,
        )

        results = Service.list_available_payment_methods()

        assert list(results) == [available]

    def test_list_available_payment_methods_requiring_action_filters_results(
        self,
    ):
        available_with_action = AlternativePaymentMethodDetailsFactory(
            customer_action_type=ActionType.REDIRECT,
            requires_customer_action=True,
            payment_method__status="ACTIVE",
            payment_method__is_active=True,
            payment_method__verification_status="VERIFIED",
        )
        AlternativePaymentMethodDetailsFactory(
            customer_action_type=ActionType.NONE,
            requires_customer_action=False,
            payment_method__status="ACTIVE",
            payment_method__is_active=True,
            payment_method__verification_status="NOT_REQUIRED",
        )
        AlternativePaymentMethodDetailsFactory(
            customer_action_type=ActionType.USSD,
            requires_customer_action=True,
            payment_method__status="PENDING",
            payment_method__is_active=False,
        )

        results = Service.list_available_payment_methods_requiring_action()

        assert list(results) == [available_with_action]

    def test_list_by_country_normalizes_country_code(self):
        matching = AlternativePaymentMethodDetailsFactory(country_code="NG")
        AlternativePaymentMethodDetailsFactory(country_code="GB")

        results = Service.list_by_country(" ng ")

        assert list(results) == [matching]

    def test_list_by_currency_normalizes_currency_code(self):
        matching = AlternativePaymentMethodDetailsFactory(currency_code="NGN")
        AlternativePaymentMethodDetailsFactory(currency_code="GBP")

        results = Service.list_by_currency(" ngn ")

        assert list(results) == [matching]

    def test_list_by_country_and_currency_filters_both_codes(self):
        matching = AlternativePaymentMethodDetailsFactory(
            country_code="NG",
            currency_code="NGN",
        )
        AlternativePaymentMethodDetailsFactory(
            country_code="NG",
            currency_code="USD",
        )
        AlternativePaymentMethodDetailsFactory(
            country_code="GB",
            currency_code="NGN",
        )

        results = Service.list_by_country_and_currency("ng", "ngn")

        assert list(results) == [matching]

    def test_list_by_country_returns_empty_for_empty_code(self):
        AlternativePaymentMethodDetailsFactory(country_code="NG")

        assert not Service.list_by_country("").exists()

    def test_list_by_currency_returns_empty_for_empty_code(self):
        AlternativePaymentMethodDetailsFactory(currency_code="NGN")

        assert not Service.list_by_currency("").exists()

    def test_list_by_country_and_currency_returns_empty_if_country_missing(
        self,
    ):
        AlternativePaymentMethodDetailsFactory(
            country_code="NG",
            currency_code="NGN",
        )

        assert not Service.list_by_country_and_currency("", "NGN").exists()

    def test_list_by_country_and_currency_returns_empty_if_currency_missing(
        self,
    ):
        AlternativePaymentMethodDetailsFactory(
            country_code="NG",
            currency_code="NGN",
        )

        assert not Service.list_by_country_and_currency("NG", "").exists()

    def test_search_finds_customer_action_label(self):
        matching = AlternativePaymentMethodDetailsFactory(
            customer_action_label="Continue to provider",
        )
        AlternativePaymentMethodDetailsFactory(
            customer_action_label="Authorize payment",
        )

        results = Service.search("provider")

        assert list(results) == [matching]

    def test_search_finds_customer_action_instructions(self):
        matching = AlternativePaymentMethodDetailsFactory(
            customer_action_instructions="Dial the USSD code to continue.",
        )

        results = Service.search("USSD code")

        assert list(results) == [matching]

    def test_search_finds_related_payment_method_display_name(self):
        matching = AlternativePaymentMethodDetailsFactory(
            payment_method__display_name="Mobile wallet",
        )

        results = Service.search("Mobile wallet")

        assert list(results) == [matching]

    def test_search_finds_related_payment_method_nickname(self):
        matching = AlternativePaymentMethodDetailsFactory(
            payment_method__nickname="Personal wallet",
        )

        results = Service.search("Personal wallet")

        assert list(results) == [matching]

    def test_search_finds_related_masked_identifier(self):
        matching = AlternativePaymentMethodDetailsFactory(
            payment_method__masked_identifier="****1234",
        )

        results = Service.search("1234")

        assert list(results) == [matching]

    def test_search_returns_empty_for_blank_term(self):
        AlternativePaymentMethodDetailsFactory()

        assert not Service.search("").exists()
        assert not Service.search("   ").exists()

    def test_get_recent_returns_records_in_recent_first_order(self):
        older = AlternativePaymentMethodDetailsFactory()
        newer = AlternativePaymentMethodDetailsFactory()

        results = list(Service.get_recent())

        assert results.index(newer) < results.index(older)

    def test_get_recent_respects_limit(self):
        AlternativePaymentMethodDetailsFactory.create_batch(4)

        assert Service.get_recent(limit=2).count() == 2

    def test_get_recent_returns_empty_for_non_positive_limit(self):
        AlternativePaymentMethodDetailsFactory()

        assert not Service.get_recent(limit=0).exists()
        assert not Service.get_recent(limit=-1).exists()