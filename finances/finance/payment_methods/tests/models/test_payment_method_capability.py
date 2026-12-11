import uuid

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from core.finance.payment_methods.models.core_payment_method.payment_method_capability import (
    PaymentMethodCapability,
)
from core.finance.payment_methods.tests.factories.payment_method_capability_factory import (
    PaymentMethodCapabilityFactory,
)
from core.finance.payment_methods.tests.factories.payment_method_type_factory import (
    PaymentMethodTypeFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentMethodCapabilityFactory:
    def test_factory_creates_payment_method_capability(self):
        capability = PaymentMethodCapabilityFactory()

        assert isinstance(capability, PaymentMethodCapability)
        assert capability.pk is not None
        assert capability.payment_method_type is not None
        assert capability.name
        assert capability.code
        assert capability.is_supported is True

    def test_factory_generates_unique_codes(self):
        first = PaymentMethodCapabilityFactory()
        second = PaymentMethodCapabilityFactory(
            payment_method_type=first.payment_method_type,
        )

        assert first.code != second.code

    def test_factory_generates_unique_names(self):
        first = PaymentMethodCapabilityFactory()
        second = PaymentMethodCapabilityFactory(
            payment_method_type=first.payment_method_type,
        )

        assert first.name != second.name

    def test_factory_can_override_fields(self):
        capability = PaymentMethodCapabilityFactory(
            name="Recurring Payments",
            code="recurring_payments",
            description="Supports recurring payment transactions.",
            is_supported=False,
            is_required=True,
            configuration={"intervals": ["weekly", "monthly"]},
            display_order=10,
        )

        assert capability.name == "Recurring Payments"
        assert capability.code == "recurring_payments"
        assert capability.description == (
            "Supports recurring payment transactions."
        )
        assert capability.is_supported is False
        assert capability.is_required is True
        assert capability.configuration == {
            "intervals": ["weekly", "monthly"],
        }
        assert capability.display_order == 10


class TestPaymentMethodCapabilityModel:
    def test_creates_capability_with_valid_data(self):
        capability = PaymentMethodCapabilityFactory(
            name="Refunds",
            code="refunds",
        )

        capability.refresh_from_db()

        assert capability.name == "Refunds"
        assert capability.code == "refunds"
        assert capability.is_supported is True

    def test_uses_uuid_primary_key(self):
        capability = PaymentMethodCapabilityFactory()

        assert isinstance(capability.pk, uuid.UUID)

    def test_assigns_default_values(self):
        capability = PaymentMethodCapabilityFactory()

        assert capability.is_supported is True
        assert capability.is_required is False
        assert capability.configuration == {}
        assert capability.display_order >= 0

    def test_description_can_be_blank(self):
        capability = PaymentMethodCapabilityFactory(
            description="",
        )

        capability.refresh_from_db()

        assert capability.description == ""

    def test_capability_belongs_to_payment_method_type(self):
        payment_method_type = PaymentMethodTypeFactory()

        capability = PaymentMethodCapabilityFactory(
            payment_method_type=payment_method_type,
        )

        assert capability.payment_method_type == payment_method_type
        assert capability in payment_method_type.capabilities.all()

    def test_payment_method_type_can_have_multiple_capabilities(self):
        payment_method_type = PaymentMethodTypeFactory()

        first = PaymentMethodCapabilityFactory(
            payment_method_type=payment_method_type,
            code="refunds",
        )
        second = PaymentMethodCapabilityFactory(
            payment_method_type=payment_method_type,
            code="recurring_payments",
        )

        capabilities = payment_method_type.capabilities.all()

        assert capabilities.count() == 2
        assert first in capabilities
        assert second in capabilities

    def test_string_representation(self):
        capability = PaymentMethodCapabilityFactory(
            name="Refunds",
            code="refunds",
        )

        assert str(capability) == (
            f"{capability.payment_method_type}: Refunds (refunds)"
        )

    def test_is_available_reflects_support_status(self):
        supported = PaymentMethodCapabilityFactory(
            is_supported=True,
        )
        unsupported = PaymentMethodCapabilityFactory(
            is_supported=False,
        )

        assert supported.is_available is True
        assert unsupported.is_available is False

    def test_configuration_accepts_json_object(self):
        configuration = {
            "partial_refunds": True,
            "maximum_refund_count": 3,
            "supported_currencies": ["NGN", "USD"],
        }

        capability = PaymentMethodCapabilityFactory(
            configuration=configuration,
        )

        capability.refresh_from_db()

        assert capability.configuration == configuration

    def test_configuration_must_be_a_dictionary(self):
        capability = PaymentMethodCapabilityFactory.build(
            configuration=["refunds", "recurring"],
        )

        with pytest.raises(ValidationError) as exc_info:
            capability.full_clean()

        assert "configuration" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "code",
        [
            "refunds",
            "recurring_payments",
            "three_ds",
            "payment_capture_v2",
            "authorization",
        ],
    )
    def test_accepts_valid_codes(self, code):
        capability = PaymentMethodCapabilityFactory.build(
            code=code,
        )

        capability.full_clean()

    @pytest.mark.parametrize(
        "code",
        [
            "",
            "Refunds",
            "1refunds",
            "_refunds",
            "refunds-payments",
            "refunds payments",
            "refunds.payments",
        ],
    )
    def test_rejects_invalid_codes(self, code):
        capability = PaymentMethodCapabilityFactory.build(
            code=code,
        )

        with pytest.raises(ValidationError):
            capability.full_clean()

    def test_rejects_code_with_leading_or_trailing_whitespace(self):
        capability = PaymentMethodCapabilityFactory.build(
            code=" refunds ",
        )

        with pytest.raises(ValidationError) as exc_info:
            capability.full_clean()

        assert "code" in exc_info.value.message_dict

    def test_rejects_name_with_leading_or_trailing_whitespace(self):
        capability = PaymentMethodCapabilityFactory.build(
            name=" Refunds ",
        )

        with pytest.raises(ValidationError) as exc_info:
            capability.full_clean()

        assert "name" in exc_info.value.message_dict

    def test_rejects_duplicate_code_for_same_payment_method_type(self):
        payment_method_type = PaymentMethodTypeFactory()

        PaymentMethodCapabilityFactory(
            payment_method_type=payment_method_type,
            code="refunds",
        )

        duplicate = PaymentMethodCapabilityFactory.build(
            payment_method_type=payment_method_type,
            name="Refund Processing",
            code="refunds",
        )

        with pytest.raises(ValidationError) as exc_info:
            duplicate.full_clean()

        assert any(
            "code" in field or "__all__" == field
            for field in exc_info.value.message_dict
        )

    def test_allows_same_code_for_different_payment_method_types(self):
        first_type = PaymentMethodTypeFactory()
        second_type = PaymentMethodTypeFactory()

        first = PaymentMethodCapabilityFactory(
            payment_method_type=first_type,
            code="refunds",
        )
        second = PaymentMethodCapabilityFactory(
            payment_method_type=second_type,
            code="refunds",
        )

        assert first.code == second.code
        assert first.payment_method_type != second.payment_method_type

    def test_rejects_duplicate_name_for_same_payment_method_type(self):
        payment_method_type = PaymentMethodTypeFactory()

        PaymentMethodCapabilityFactory(
            payment_method_type=payment_method_type,
            name="Refunds",
            code="refunds",
        )

        duplicate = PaymentMethodCapabilityFactory.build(
            payment_method_type=payment_method_type,
            name="Refunds",
            code="refund_processing",
        )

        with pytest.raises(ValidationError):
            duplicate.full_clean()

    def test_allows_same_name_for_different_payment_method_types(self):
        first_type = PaymentMethodTypeFactory()
        second_type = PaymentMethodTypeFactory()

        first = PaymentMethodCapabilityFactory(
            payment_method_type=first_type,
            name="Refunds",
            code="refunds",
        )
        second = PaymentMethodCapabilityFactory(
            payment_method_type=second_type,
            name="Refunds",
            code="refunds",
        )

        assert first.name == second.name
        assert first.payment_method_type != second.payment_method_type

    def test_rejects_negative_display_order(self):
        capability = PaymentMethodCapabilityFactory.build(
            display_order=-1,
        )

        with pytest.raises(ValidationError) as exc_info:
            capability.full_clean()

        assert "display_order" in exc_info.value.message_dict

    def test_save_runs_full_clean(self):
        capability = PaymentMethodCapabilityFactory.build(
            code="Invalid-Code",
        )

        with pytest.raises(ValidationError):
            capability.save()

        assert not PaymentMethodCapability.objects.filter(
            pk=capability.pk,
        ).exists()

    def test_database_enforces_unique_type_and_code(self):
        payment_method_type = PaymentMethodTypeFactory()

        PaymentMethodCapabilityFactory(
            payment_method_type=payment_method_type,
            code="refunds",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentMethodCapability.objects.create(
                    payment_method_type=payment_method_type,
                    name="Refund Processing",
                    code="refunds",
                )

    def test_database_enforces_unique_type_and_name(self):
        payment_method_type = PaymentMethodTypeFactory()

        PaymentMethodCapabilityFactory(
            payment_method_type=payment_method_type,
            name="Refunds",
            code="refunds",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentMethodCapability.objects.create(
                    payment_method_type=payment_method_type,
                    name="Refunds",
                    code="refund_processing",
                )

    def test_database_enforces_non_negative_display_order(self):
        payment_method_type = PaymentMethodTypeFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentMethodCapability.objects.create(
                    payment_method_type=payment_method_type,
                    name="Invalid Display Order",
                    code="invalid_display_order",
                    display_order=-1,
                )

    def test_deleting_payment_method_type_cascades_to_capabilities(self):
        payment_method_type = PaymentMethodTypeFactory()

        capability = PaymentMethodCapabilityFactory(
            payment_method_type=payment_method_type,
        )
        capability_id = capability.pk

        payment_method_type.delete()

        assert not PaymentMethodCapability.objects.filter(
            pk=capability_id,
        ).exists()

    def test_queryset_can_filter_supported_capabilities(self):
        payment_method_type = PaymentMethodTypeFactory()

        supported = PaymentMethodCapabilityFactory(
            payment_method_type=payment_method_type,
            code="supported_refunds",
            is_supported=True,
        )
        PaymentMethodCapabilityFactory(
            payment_method_type=payment_method_type,
            code="unsupported_refunds",
            is_supported=False,
        )

        results = PaymentMethodCapability.objects.filter(
            payment_method_type=payment_method_type,
            is_supported=True,
        )

        assert list(results) == [supported]

    def test_queryset_can_filter_required_capabilities(self):
        payment_method_type = PaymentMethodTypeFactory()

        required = PaymentMethodCapabilityFactory(
            payment_method_type=payment_method_type,
            code="required_refunds",
            is_required=True,
        )
        PaymentMethodCapabilityFactory(
            payment_method_type=payment_method_type,
            code="optional_refunds",
            is_required=False,
        )

        results = PaymentMethodCapability.objects.filter(
            payment_method_type=payment_method_type,
            is_required=True,
        )

        assert list(results) == [required]

    def test_ordering_uses_display_order_then_name(self):
        payment_method_type = PaymentMethodTypeFactory()

        later = PaymentMethodCapabilityFactory(
            payment_method_type=payment_method_type,
            name="Tokenization",
            code="tokenization",
            display_order=2,
        )
        earlier_by_name = PaymentMethodCapabilityFactory(
            payment_method_type=payment_method_type,
            name="Authorization",
            code="authorization",
            display_order=1,
        )
        earlier_by_order = PaymentMethodCapabilityFactory(
            payment_method_type=payment_method_type,
            name="Capture",
            code="capture",
            display_order=1,
        )

        results = list(
            PaymentMethodCapability.objects.filter(
                payment_method_type=payment_method_type,
            )
        )

        assert results == [
            earlier_by_name,
            earlier_by_order,
            later,
        ]

    def test_updates_existing_capability(self):
        capability = PaymentMethodCapabilityFactory(
            name="Refunds",
            code="refunds",
        )

        capability.name = "Partial Refunds"
        capability.description = "Supports partial refund processing."
        capability.is_supported = False
        capability.save()

        capability.refresh_from_db()

        assert capability.name == "Partial Refunds"
        assert capability.description == (
            "Supports partial refund processing."
        )
        assert capability.is_supported is False

    def test_created_and_updated_timestamps_are_populated(self):
        capability = PaymentMethodCapabilityFactory()

        assert capability.created_at is not None
        assert capability.updated_at is not None