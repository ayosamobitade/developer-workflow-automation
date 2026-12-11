import uuid

import factory
import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_methods.models.alternative_payment_methods.alternative_payment_method_details import (
    AlternativePaymentMethodDetails,
)
from core.finance.payment_methods.tests.factories.alternative_payment_method_details_factory import (
    AlternativePaymentMethodDetailsFactory,
    PaymentMethodFactory,
)


pytestmark = pytest.mark.django_db


class TestAlternativePaymentMethodDetailsFactory:
    def test_factory_creates_valid_instance(self):
        details = AlternativePaymentMethodDetailsFactory()

        assert isinstance(details, AlternativePaymentMethodDetails)
        assert details.pk is not None
        assert details.payment_method_id is not None
        assert details.customer_action_type == (
            AlternativePaymentMethodDetails.CustomerActionType.NONE
        )
        assert details.requires_customer_action is False
        assert details.has_customer_action is False

    def test_factory_creates_unique_payment_method_for_each_instance(self):
        first = AlternativePaymentMethodDetailsFactory()
        second = AlternativePaymentMethodDetailsFactory()

        assert first.payment_method_id != second.payment_method_id

    @pytest.mark.parametrize(
        "trait,expected_action",
        [
            (
                "redirect_action",
                AlternativePaymentMethodDetails.CustomerActionType.REDIRECT,
            ),
            (
                "authorization_action",
                AlternativePaymentMethodDetails.CustomerActionType.AUTHORIZATION,
            ),
            (
                "confirmation_action",
                AlternativePaymentMethodDetails.CustomerActionType.CONFIRMATION,
            ),
            (
                "ussd_action",
                AlternativePaymentMethodDetails.CustomerActionType.USSD,
            ),
            (
                "other_action",
                AlternativePaymentMethodDetails.CustomerActionType.OTHER,
            ),
        ],
    )
    def test_customer_action_traits(self, trait, expected_action):
        details = AlternativePaymentMethodDetailsFactory(**{trait: True})

        assert details.customer_action_type == expected_action
        assert details.requires_customer_action is True
        assert details.has_customer_action is True

    def test_nigerian_naira_trait(self):
        details = AlternativePaymentMethodDetailsFactory(nigerian_naira=True)

        assert details.country_code == "NG"
        assert details.currency_code == "NGN"


class TestAlternativePaymentMethodDetailsModel:
    def test_create_with_default_values(self):
        details = AlternativePaymentMethodDetailsFactory()

        assert isinstance(details.id, uuid.UUID)
        assert details.customer_action_type == (
            AlternativePaymentMethodDetails.CustomerActionType.NONE
        )
        assert details.requires_customer_action is False
        assert details.customer_action_instructions == ""
        assert details.customer_action_label == ""
        assert details.country_code == ""
        assert details.currency_code == ""
        assert details.metadata == {}
        assert details.created_at is not None
        assert details.updated_at is not None

    def test_payment_method_relationship(self):
        details = AlternativePaymentMethodDetailsFactory()

        assert details.payment_method.alternative_details == details
        assert details.payment_method_id == details.payment_method.pk

    def test_payment_method_is_required(self):
        details = AlternativePaymentMethodDetailsFactory.build(
            payment_method=None,
        )

        with pytest.raises(ValidationError):
            details.full_clean()

    def test_one_to_one_relationship_prevents_duplicate_details(self):
        payment_method = PaymentMethodFactory()
        AlternativePaymentMethodDetailsFactory(
            payment_method=payment_method,
        )

        duplicate = AlternativePaymentMethodDetailsFactory.build(
            payment_method=payment_method,
        )

        with pytest.raises(ValidationError):
            duplicate.full_clean()

    def test_customer_action_is_not_required_by_default(self):
        details = AlternativePaymentMethodDetailsFactory()

        assert details.requires_customer_action is False
        assert details.customer_action_type == (
            AlternativePaymentMethodDetails.CustomerActionType.NONE
        )
        assert details.has_customer_action is False

    @pytest.mark.parametrize(
        "action_type",
        [
            AlternativePaymentMethodDetails.CustomerActionType.REDIRECT,
            AlternativePaymentMethodDetails.CustomerActionType.AUTHORIZATION,
            AlternativePaymentMethodDetails.CustomerActionType.CONFIRMATION,
            AlternativePaymentMethodDetails.CustomerActionType.USSD,
            AlternativePaymentMethodDetails.CustomerActionType.OTHER,
        ],
    )
    def test_valid_customer_action_configuration(self, action_type):
        details = AlternativePaymentMethodDetailsFactory(
            customer_action_type=action_type,
            requires_customer_action=True,
        )

        assert details.has_customer_action is True
        assert details.customer_action_type == action_type

    def test_required_action_cannot_use_none_action_type(self):
        details = AlternativePaymentMethodDetailsFactory.build(
            requires_customer_action=True,
            customer_action_type=(
                AlternativePaymentMethodDetails.CustomerActionType.NONE
            ),
        )

        with pytest.raises(ValidationError) as exc_info:
            details.full_clean()

        assert "customer_action_type" in exc_info.value.message_dict

    def test_action_type_must_be_none_when_action_is_not_required(self):
        details = AlternativePaymentMethodDetailsFactory.build(
            requires_customer_action=False,
            customer_action_type=(
                AlternativePaymentMethodDetails.CustomerActionType.REDIRECT
            ),
        )

        with pytest.raises(ValidationError) as exc_info:
            details.full_clean()

        assert "customer_action_type" in exc_info.value.message_dict

    def test_country_code_is_normalized_to_uppercase_on_save(self):
        details = AlternativePaymentMethodDetailsFactory.build(
            country_code="ng",
        )

        details.save()

        assert details.country_code == "NG"

    def test_currency_code_is_normalized_to_uppercase_on_save(self):
        details = AlternativePaymentMethodDetailsFactory.build(
            currency_code="ngn",
        )

        details.save()

        assert details.currency_code == "NGN"

    def test_country_and_currency_codes_are_normalized_together(self):
        details = AlternativePaymentMethodDetailsFactory.build(
            country_code="ng",
            currency_code="ngn",
        )

        details.save()

        assert details.country_code == "NG"
        assert details.currency_code == "NGN"

    @pytest.mark.parametrize(
        "country_code",
        ["NGA", "U1", "1G"],
    )
    def test_invalid_country_code_is_rejected(self, country_code):
        details = AlternativePaymentMethodDetailsFactory.build(
            country_code=country_code,
        )

        with pytest.raises(ValidationError):
            details.full_clean()

    @pytest.mark.parametrize(
        "currency_code",
        ["US", "US1", "1GN"],
    )
    def test_invalid_currency_code_is_rejected(self, currency_code):
        details = AlternativePaymentMethodDetailsFactory.build(
            currency_code=currency_code,
        )

        with pytest.raises(ValidationError):
            details.full_clean()

    def test_country_code_must_not_exceed_maximum_length(self):
        details = AlternativePaymentMethodDetailsFactory.build(
            country_code="NGA",
        )

        with pytest.raises(ValidationError) as exc_info:
            details.full_clean()

        assert "country_code" in exc_info.value.message_dict

    def test_currency_code_must_not_exceed_maximum_length(self):
        details = AlternativePaymentMethodDetailsFactory.build(
            currency_code="USDX",
        )

        with pytest.raises(ValidationError) as exc_info:
            details.full_clean()

        assert "currency_code" in exc_info.value.message_dict

    def test_metadata_accepts_non_sensitive_structured_data(self):
        metadata = {
            "payment_flow": "redirect",
            "provider_options": {
                "supports_callback": True,
                "integration_version": 2,
            },
            "supported_channels": ["web", "mobile"],
        }
        details = AlternativePaymentMethodDetailsFactory(
            metadata=metadata,
        )

        assert details.metadata == metadata

    def test_metadata_default_is_independent_between_instances(self):
        first = AlternativePaymentMethodDetailsFactory()
        second = AlternativePaymentMethodDetailsFactory()

        first.metadata["flow"] = "redirect"

        assert second.metadata == {}

    def test_customer_action_fields_are_persisted(self):
        details = AlternativePaymentMethodDetailsFactory(
            redirect_action=True,
            customer_action_label="Continue",
            customer_action_instructions="Continue to the provider.",
        )

        details.refresh_from_db()

        assert details.customer_action_type == (
            AlternativePaymentMethodDetails.CustomerActionType.REDIRECT
        )
        assert details.requires_customer_action is True
        assert details.customer_action_label == "Continue"
        assert (
            details.customer_action_instructions
            == "Continue to the provider."
        )

    def test_has_customer_action_property_for_configured_action(self):
        details = AlternativePaymentMethodDetailsFactory(
            ussd_action=True,
        )

        assert details.has_customer_action is True

    def test_has_customer_action_property_without_action(self):
        details = AlternativePaymentMethodDetailsFactory()

        assert details.has_customer_action is False

    def test_str_representation(self):
        details = AlternativePaymentMethodDetailsFactory()

        assert str(details) == (
            f"Alternative details for payment method "
            f"{details.payment_method_id}"
        )

    def test_created_at_and_updated_at_are_set(self):
        details = AlternativePaymentMethodDetailsFactory()

        assert details.created_at <= timezone.now()
        assert details.updated_at <= timezone.now()

    def test_updated_at_changes_when_record_is_saved(self):
        details = AlternativePaymentMethodDetailsFactory()
        original_updated_at = details.updated_at

        details.customer_action_label = "Updated action"
        details.save()
        details.refresh_from_db()

        assert details.updated_at >= original_updated_at

    def test_ordering_is_newest_first(self):
        first = AlternativePaymentMethodDetailsFactory()
        second = AlternativePaymentMethodDetailsFactory()

        records = list(AlternativePaymentMethodDetails.objects.all())

        assert records[0].pk == second.pk
        assert records[1].pk == first.pk

    def test_deleting_payment_method_cascades_to_details(self):
        details = AlternativePaymentMethodDetailsFactory()
        details_id = details.pk
        payment_method = details.payment_method

        payment_method.delete()

        assert not AlternativePaymentMethodDetails.objects.filter(
            pk=details_id,
        ).exists()

    def test_model_indexes_are_declared(self):
        index_names = {
            index.name
            for index in AlternativePaymentMethodDetails._meta.indexes
        }

        assert "apmd_action_required_idx" in index_names
        assert "apmd_country_currency_idx" in index_names

    def test_model_constraints_are_declared(self):
        constraint_names = {
            constraint.name
            for constraint in AlternativePaymentMethodDetails._meta.constraints
        }

        assert "apmd_action_type_consistent" in constraint_names
        assert "apmd_country_code_format" in constraint_names
        assert "apmd_currency_code_format" in constraint_names

    def test_database_rejects_invalid_action_type_configuration(self):
        details = AlternativePaymentMethodDetailsFactory()
        details.requires_customer_action = False
        details.customer_action_type = (
            AlternativePaymentMethodDetails.CustomerActionType.REDIRECT
        )

        with pytest.raises(ValidationError):
            details.save()

    def test_database_rejects_invalid_country_code_format(self):
        details = AlternativePaymentMethodDetailsFactory()
        details.country_code = "U1"

        with pytest.raises(ValidationError):
            details.save()

    def test_database_rejects_invalid_currency_code_format(self):
        details = AlternativePaymentMethodDetailsFactory()
        details.currency_code = "US1"

        with pytest.raises(ValidationError):
            details.save()

    def test_payment_method_is_not_shared_between_factory_instances(self):
        first = AlternativePaymentMethodDetailsFactory()
        second = AlternativePaymentMethodDetailsFactory()

        assert first.payment_method_id != second.payment_method_id
        assert first.payment_method_id != second.pk
        assert second.payment_method_id != first.pk