import uuid

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from core.finance.payment_methods.models.core_payment_method.payment_method_capability import (
    PaymentMethodCapability,
)
from core.finance.payment_methods.services.core_payment_method.payment_method_capability_service import (
    create_payment_method_capability,
    delete_payment_method_capability,
    disable_payment_method_capability,
    enable_payment_method_capability,
    set_payment_method_capability_required,
    set_payment_method_capability_support,
    update_payment_method_capability,
    update_payment_method_capability_configuration,
)
from core.finance.payment_methods.tests.factories.payment_method_capability_factory import (
    PaymentMethodCapabilityFactory,
)
from core.finance.payment_methods.tests.factories.payment_method_type_factory import (
    PaymentMethodTypeFactory,
)


pytestmark = pytest.mark.django_db


class TestCreatePaymentMethodCapability:
    def test_creates_capability_with_required_fields(self):
        payment_method_type = PaymentMethodTypeFactory()

        capability = create_payment_method_capability(
            payment_method_type=payment_method_type,
            name="Refund Support",
            code="refunds",
        )

        assert isinstance(capability, PaymentMethodCapability)
        assert capability.pk is not None
        assert capability.payment_method_type == payment_method_type
        assert capability.name == "Refund Support"
        assert capability.code == "refunds"
        assert capability.description == ""
        assert capability.is_supported is True
        assert capability.is_required is False
        assert capability.configuration == {}
        assert capability.display_order == 0

    def test_creates_capability_with_all_supported_fields(self):
        payment_method_type = PaymentMethodTypeFactory()
        configuration = {
            "maximum_refund_days": 30,
            "partial_refunds": True,
            "modes": ["automatic", "manual"],
        }

        capability = create_payment_method_capability(
            payment_method_type=payment_method_type,
            name="Refund Support",
            code="refunds",
            description="Supports full and partial refunds.",
            is_supported=False,
            is_required=True,
            configuration=configuration,
            display_order=5,
        )

        assert capability.payment_method_type == payment_method_type
        assert capability.name == "Refund Support"
        assert capability.code == "refunds"
        assert capability.description == "Supports full and partial refunds."
        assert capability.is_supported is False
        assert capability.is_required is True
        assert capability.configuration == configuration
        assert capability.display_order == 5

    def test_persists_created_capability(self):
        payment_method_type = PaymentMethodTypeFactory()

        capability = create_payment_method_capability(
            payment_method_type=payment_method_type,
            name="Tokenization",
            code="tokenization",
        )

        assert PaymentMethodCapability.objects.filter(
            pk=capability.pk,
        ).exists()

    def test_uses_empty_dictionary_when_configuration_is_none(self):
        payment_method_type = PaymentMethodTypeFactory()

        capability = create_payment_method_capability(
            payment_method_type=payment_method_type,
            name="Recurring Payments",
            code="recurring_payments",
            configuration=None,
        )

        assert capability.configuration == {}

    def test_preserves_explicit_empty_configuration(self):
        payment_method_type = PaymentMethodTypeFactory()

        capability = create_payment_method_capability(
            payment_method_type=payment_method_type,
            name="Authorization",
            code="authorization",
            configuration={},
        )

        assert capability.configuration == {}

    def test_rejects_invalid_capability_code(self):
        payment_method_type = PaymentMethodTypeFactory()

        with pytest.raises(ValidationError):
            create_payment_method_capability(
                payment_method_type=payment_method_type,
                name="Refund Support",
                code="Invalid-Code",
            )

        assert not PaymentMethodCapability.objects.filter(
            payment_method_type=payment_method_type,
        ).exists()

    def test_rejects_name_with_surrounding_whitespace(self):
        payment_method_type = PaymentMethodTypeFactory()

        with pytest.raises(ValidationError):
            create_payment_method_capability(
                payment_method_type=payment_method_type,
                name=" Refund Support ",
                code="refunds",
            )

    def test_rejects_code_with_surrounding_whitespace(self):
        payment_method_type = PaymentMethodTypeFactory()

        with pytest.raises(ValidationError):
            create_payment_method_capability(
                payment_method_type=payment_method_type,
                name="Refund Support",
                code=" refunds ",
            )

    def test_rejects_non_dictionary_configuration(self):
        payment_method_type = PaymentMethodTypeFactory()

        with pytest.raises(ValidationError):
            create_payment_method_capability(
                payment_method_type=payment_method_type,
                name="Refund Support",
                code="refunds",
                configuration=["automatic"],
            )

    def test_rejects_duplicate_code_for_same_payment_method_type(self):
        payment_method_type = PaymentMethodTypeFactory()
        PaymentMethodCapabilityFactory(
            payment_method_type=payment_method_type,
            code="refunds",
        )

        with pytest.raises(ValidationError):
            create_payment_method_capability(
                payment_method_type=payment_method_type,
                name="Another Refund Capability",
                code="refunds",
            )

    def test_allows_same_code_for_different_payment_method_types(self):
        first_type = PaymentMethodTypeFactory()
        second_type = PaymentMethodTypeFactory()

        first = create_payment_method_capability(
            payment_method_type=first_type,
            name="Refund Support",
            code="refunds",
        )
        second = create_payment_method_capability(
            payment_method_type=second_type,
            name="Refund Support",
            code="refunds",
        )

        assert first.pk != second.pk
        assert first.code == second.code
        assert second.payment_method_type == second_type

    def test_rejects_duplicate_name_for_same_payment_method_type(self):
        payment_method_type = PaymentMethodTypeFactory()
        PaymentMethodCapabilityFactory(
            payment_method_type=payment_method_type,
            name="Refund Support",
            code="refunds",
        )

        with pytest.raises(ValidationError):
            create_payment_method_capability(
                payment_method_type=payment_method_type,
                name="Refund Support",
                code="partial_refunds",
            )


class TestUpdatePaymentMethodCapability:
    def test_updates_all_supplied_fields(self):
        capability = PaymentMethodCapabilityFactory()
        new_type = PaymentMethodTypeFactory()
        configuration = {
            "partial_refunds": True,
            "maximum_refund_days": 45,
        }

        result = update_payment_method_capability(
            capability.id,
            name="Updated Refund Support",
            code="updated_refunds",
            description="Updated capability description.",
            is_supported=False,
            is_required=True,
            configuration=configuration,
            display_order=10,
            payment_method_type=new_type,
        )

        capability.refresh_from_db()

        assert result.pk == capability.pk
        assert capability.name == "Updated Refund Support"
        assert capability.code == "updated_refunds"
        assert capability.description == "Updated capability description."
        assert capability.is_supported is False
        assert capability.is_required is True
        assert capability.configuration == configuration
        assert capability.display_order == 10
        assert capability.payment_method_type == new_type

    def test_updates_only_the_supplied_fields(self):
        capability = PaymentMethodCapabilityFactory(
            name="Original Name",
            code="original_code",
            description="Original description.",
            is_supported=True,
            is_required=False,
            configuration={"original": True},
            display_order=3,
        )

        result = update_payment_method_capability(
            capability.id,
            name="Updated Name",
        )

        capability.refresh_from_db()

        assert result.pk == capability.pk
        assert capability.name == "Updated Name"
        assert capability.code == "original_code"
        assert capability.description == "Original description."
        assert capability.is_supported is True
        assert capability.is_required is False
        assert capability.configuration == {"original": True}
        assert capability.display_order == 3

    def test_none_values_leave_existing_fields_unchanged(self):
        capability = PaymentMethodCapabilityFactory(
            name="Original Name",
            code="original_code",
            description="Original description.",
            is_supported=True,
            is_required=True,
            configuration={"enabled": True},
            display_order=7,
        )

        result = update_payment_method_capability(
            capability.id,
            name=None,
            code=None,
            description=None,
            is_supported=None,
            is_required=None,
            configuration=None,
            display_order=None,
            payment_method_type=None,
        )

        capability.refresh_from_db()

        assert result.pk == capability.pk
        assert capability.name == "Original Name"
        assert capability.code == "original_code"
        assert capability.description == "Original description."
        assert capability.is_supported is True
        assert capability.is_required is True
        assert capability.configuration == {"enabled": True}
        assert capability.display_order == 7

    def test_returns_existing_instance_when_no_fields_are_supplied(self):
        capability = PaymentMethodCapabilityFactory()

        result = update_payment_method_capability(capability.id)

        assert result.pk == capability.pk

    def test_accepts_uuid_string(self):
        capability = PaymentMethodCapabilityFactory()

        result = update_payment_method_capability(
            str(capability.id),
            name="Updated Name",
        )

        assert result.name == "Updated Name"

    def test_raises_does_not_exist_for_unknown_id(self):
        with pytest.raises(PaymentMethodCapability.DoesNotExist):
            update_payment_method_capability(
                uuid.uuid4(),
                name="Updated Name",
            )

    def test_rejects_invalid_updated_code(self):
        capability = PaymentMethodCapabilityFactory()
        original_code = capability.code

        with pytest.raises(ValidationError):
            update_payment_method_capability(
                capability.id,
                code="Invalid-Code",
            )

        capability.refresh_from_db()
        assert capability.code == original_code

    def test_rejects_updated_name_with_surrounding_whitespace(self):
        capability = PaymentMethodCapabilityFactory()
        original_name = capability.name

        with pytest.raises(ValidationError):
            update_payment_method_capability(
                capability.id,
                name=" Updated Name ",
            )

        capability.refresh_from_db()
        assert capability.name == original_name

    def test_rejects_duplicate_code_within_same_type(self):
        payment_method_type = PaymentMethodTypeFactory()
        capability = PaymentMethodCapabilityFactory(
            payment_method_type=payment_method_type,
            code="refunds",
        )
        PaymentMethodCapabilityFactory(
            payment_method_type=payment_method_type,
            code="tokenization",
        )

        with pytest.raises(ValidationError):
            update_payment_method_capability(
                capability.id,
                code="tokenization",
            )

        capability.refresh_from_db()
        assert capability.code == "refunds"

    def test_rejects_duplicate_name_within_same_type(self):
        payment_method_type = PaymentMethodTypeFactory()
        capability = PaymentMethodCapabilityFactory(
            payment_method_type=payment_method_type,
            name="Refund Support",
        )
        PaymentMethodCapabilityFactory(
            payment_method_type=payment_method_type,
            name="Tokenization Support",
        )

        with pytest.raises(ValidationError):
            update_payment_method_capability(
                capability.id,
                name="Tokenization Support",
            )

        capability.refresh_from_db()
        assert capability.name == "Refund Support"

    def test_can_move_capability_to_another_payment_method_type(self):
        capability = PaymentMethodCapabilityFactory()
        new_type = PaymentMethodTypeFactory()

        result = update_payment_method_capability(
            capability.id,
            payment_method_type=new_type,
        )

        capability.refresh_from_db()

        assert result.payment_method_type == new_type
        assert capability.payment_method_type == new_type

    def test_rejects_move_when_it_would_duplicate_code(self):
        first_type = PaymentMethodTypeFactory()
        second_type = PaymentMethodTypeFactory()
        capability = PaymentMethodCapabilityFactory(
            payment_method_type=first_type,
            code="refunds",
        )
        PaymentMethodCapabilityFactory(
            payment_method_type=second_type,
            code="refunds",
        )

        with pytest.raises(ValidationError):
            update_payment_method_capability(
                capability.id,
                payment_method_type=second_type,
            )

        capability.refresh_from_db()
        assert capability.payment_method_type == first_type


class TestSetPaymentMethodCapabilitySupport:
    @pytest.mark.parametrize("is_supported", [True, False])
    def test_sets_support_status(self, is_supported):
        capability = PaymentMethodCapabilityFactory(
            is_supported=not is_supported,
        )

        result = set_payment_method_capability_support(
            capability.id,
            is_supported=is_supported,
        )

        capability.refresh_from_db()

        assert result.pk == capability.pk
        assert capability.is_supported is is_supported

    def test_preserves_other_capability_fields(self):
        configuration = {"partial_refunds": True}
        capability = PaymentMethodCapabilityFactory(
            name="Refund Support",
            code="refunds",
            description="Refund description.",
            is_supported=True,
            is_required=True,
            configuration=configuration,
            display_order=4,
        )

        set_payment_method_capability_support(
            capability.id,
            is_supported=False,
        )

        capability.refresh_from_db()

        assert capability.name == "Refund Support"
        assert capability.code == "refunds"
        assert capability.description == "Refund description."
        assert capability.is_required is True
        assert capability.configuration == configuration
        assert capability.display_order == 4

    def test_returns_existing_capability_when_status_is_unchanged(self):
        capability = PaymentMethodCapabilityFactory(
            is_supported=True,
        )

        result = set_payment_method_capability_support(
            capability.id,
            is_supported=True,
        )

        assert result.pk == capability.pk
        assert result.is_supported is True

    def test_raises_does_not_exist_for_unknown_id(self):
        with pytest.raises(PaymentMethodCapability.DoesNotExist):
            set_payment_method_capability_support(
                uuid.uuid4(),
                is_supported=True,
            )


class TestEnablePaymentMethodCapability:
    def test_enables_unsupported_capability(self):
        capability = PaymentMethodCapabilityFactory(
            is_supported=False,
        )

        result = enable_payment_method_capability(capability.id)

        capability.refresh_from_db()

        assert result.pk == capability.pk
        assert capability.is_supported is True

    def test_leaves_already_supported_capability_supported(self):
        capability = PaymentMethodCapabilityFactory(
            is_supported=True,
        )

        result = enable_payment_method_capability(capability.id)

        assert result.pk == capability.pk
        assert result.is_supported is True

    def test_raises_does_not_exist_for_unknown_id(self):
        with pytest.raises(PaymentMethodCapability.DoesNotExist):
            enable_payment_method_capability(uuid.uuid4())


class TestDisablePaymentMethodCapability:
    def test_disables_supported_capability(self):
        capability = PaymentMethodCapabilityFactory(
            is_supported=True,
        )

        result = disable_payment_method_capability(capability.id)

        capability.refresh_from_db()

        assert result.pk == capability.pk
        assert capability.is_supported is False

    def test_leaves_already_unsupported_capability_unsupported(self):
        capability = PaymentMethodCapabilityFactory(
            is_supported=False,
        )

        result = disable_payment_method_capability(capability.id)

        assert result.pk == capability.pk
        assert result.is_supported is False

    def test_raises_does_not_exist_for_unknown_id(self):
        with pytest.raises(PaymentMethodCapability.DoesNotExist):
            disable_payment_method_capability(uuid.uuid4())


class TestSetPaymentMethodCapabilityRequired:
    @pytest.mark.parametrize("is_required", [True, False])
    def test_sets_required_status(self, is_required):
        capability = PaymentMethodCapabilityFactory(
            is_required=not is_required,
        )

        result = set_payment_method_capability_required(
            capability.id,
            is_required=is_required,
        )

        capability.refresh_from_db()

        assert result.pk == capability.pk
        assert capability.is_required is is_required

    def test_required_status_is_independent_of_support_status(self):
        capability = PaymentMethodCapabilityFactory(
            is_supported=False,
            is_required=False,
        )

        result = set_payment_method_capability_required(
            capability.id,
            is_required=True,
        )

        capability.refresh_from_db()

        assert result.is_required is True
        assert result.is_supported is False
        assert capability.is_required is True
        assert capability.is_supported is False

    def test_preserves_other_fields(self):
        configuration = {"enabled": True}
        capability = PaymentMethodCapabilityFactory(
            name="Refund Support",
            code="refunds",
            description="Refund description.",
            is_supported=False,
            configuration=configuration,
            display_order=6,
        )

        set_payment_method_capability_required(
            capability.id,
            is_required=True,
        )

        capability.refresh_from_db()

        assert capability.name == "Refund Support"
        assert capability.code == "refunds"
        assert capability.description == "Refund description."
        assert capability.is_supported is False
        assert capability.configuration == configuration
        assert capability.display_order == 6

    def test_returns_existing_capability_when_status_is_unchanged(self):
        capability = PaymentMethodCapabilityFactory(
            is_required=True,
        )

        result = set_payment_method_capability_required(
            capability.id,
            is_required=True,
        )

        assert result.pk == capability.pk
        assert result.is_required is True

    def test_raises_does_not_exist_for_unknown_id(self):
        with pytest.raises(PaymentMethodCapability.DoesNotExist):
            set_payment_method_capability_required(
                uuid.uuid4(),
                is_required=True,
            )


class TestUpdatePaymentMethodCapabilityConfiguration:
    def test_replaces_existing_configuration(self):
        capability = PaymentMethodCapabilityFactory(
            configuration={
                "partial_refunds": False,
                "maximum_refund_days": 15,
            },
        )
        new_configuration = {
            "partial_refunds": True,
            "maximum_refund_days": 60,
            "modes": ["automatic", "manual"],
        }

        result = update_payment_method_capability_configuration(
            capability.id,
            configuration=new_configuration,
        )

        capability.refresh_from_db()

        assert result.pk == capability.pk
        assert capability.configuration == new_configuration

    def test_replaces_configuration_with_empty_dictionary(self):
        capability = PaymentMethodCapabilityFactory(
            configuration={"enabled": True},
        )

        result = update_payment_method_capability_configuration(
            capability.id,
            configuration={},
        )

        capability.refresh_from_db()

        assert result.configuration == {}
        assert capability.configuration == {}

    def test_preserves_other_capability_fields(self):
        capability = PaymentMethodCapabilityFactory(
            name="Refund Support",
            code="refunds",
            description="Refund description.",
            is_supported=False,
            is_required=True,
            display_order=9,
        )

        update_payment_method_capability_configuration(
            capability.id,
            configuration={"partial_refunds": True},
        )

        capability.refresh_from_db()

        assert capability.name == "Refund Support"
        assert capability.code == "refunds"
        assert capability.description == "Refund description."
        assert capability.is_supported is False
        assert capability.is_required is True
        assert capability.display_order == 9

    @pytest.mark.parametrize(
        "invalid_configuration",
        [
            None,
            [],
            ["enabled"],
            "enabled",
            "not-json",
            123,
            True,
        ],
    )
    def test_rejects_non_dictionary_configuration(
        self,
        invalid_configuration,
    ):
        capability = PaymentMethodCapabilityFactory(
            configuration={"original": True},
        )

        with pytest.raises(ValidationError):
            update_payment_method_capability_configuration(
                capability.id,
                configuration=invalid_configuration,
            )

        capability.refresh_from_db()
        assert capability.configuration == {"original": True}

    def test_rejects_invalid_configuration_before_looking_up_capability(self):
        with pytest.raises(ValidationError):
            update_payment_method_capability_configuration(
                uuid.uuid4(),
                configuration=["invalid"],
            )

    def test_raises_does_not_exist_for_unknown_id(self):
        with pytest.raises(PaymentMethodCapability.DoesNotExist):
            update_payment_method_capability_configuration(
                uuid.uuid4(),
                configuration={"enabled": True},
            )

    def test_accepts_uuid_string(self):
        capability = PaymentMethodCapabilityFactory()

        result = update_payment_method_capability_configuration(
            str(capability.id),
            configuration={"enabled": True},
        )

        assert result.configuration == {"enabled": True}


class TestDeletePaymentMethodCapability:
    def test_deletes_existing_capability(self):
        capability = PaymentMethodCapabilityFactory()
        capability_id = capability.id

        result = delete_payment_method_capability(capability_id)

        assert result is None
        assert not PaymentMethodCapability.objects.filter(
            pk=capability_id,
        ).exists()

    def test_accepts_uuid_string(self):
        capability = PaymentMethodCapabilityFactory()
        capability_id = str(capability.id)

        result = delete_payment_method_capability(capability_id)

        assert result is None
        assert not PaymentMethodCapability.objects.filter(
            pk=capability.id,
        ).exists()

    def test_does_not_delete_other_capabilities(self):
        capability = PaymentMethodCapabilityFactory()
        another_capability = PaymentMethodCapabilityFactory()

        delete_payment_method_capability(capability.id)

        assert not PaymentMethodCapability.objects.filter(
            pk=capability.id,
        ).exists()
        assert PaymentMethodCapability.objects.filter(
            pk=another_capability.id,
        ).exists()

    def test_raises_does_not_exist_for_unknown_id(self):
        with pytest.raises(PaymentMethodCapability.DoesNotExist):
            delete_payment_method_capability(uuid.uuid4())


class TestPaymentMethodCapabilityServiceTransactions:
    def test_failed_create_does_not_persist_partial_record(self):
        payment_method_type = PaymentMethodTypeFactory()

        with pytest.raises(ValidationError):
            create_payment_method_capability(
                payment_method_type=payment_method_type,
                name="Invalid Capability",
                code="Invalid-Code",
            )

        assert not PaymentMethodCapability.objects.filter(
            payment_method_type=payment_method_type,
        ).exists()

    def test_failed_update_preserves_persisted_record(self):
        capability = PaymentMethodCapabilityFactory(
            name="Original Name",
            code="original_code",
        )

        with pytest.raises(ValidationError):
            update_payment_method_capability(
                capability.id,
                name="Changed Name",
                code="Invalid-Code",
            )

        capability.refresh_from_db()

        assert capability.name == "Original Name"
        assert capability.code == "original_code"

    def test_successful_update_is_persisted(self):
        capability = PaymentMethodCapabilityFactory()

        update_payment_method_capability(
            capability.id,
            name="Persisted Update",
            is_supported=False,
        )

        persisted = PaymentMethodCapability.objects.get(
            pk=capability.pk,
        )

        assert persisted.name == "Persisted Update"
        assert persisted.is_supported is False