import uuid

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError

from core.finance.payment_methods.models.core_payment_method.payment_method import (
    PaymentMethod,
)
from core.finance.payment_methods.tests.factories.payment_method_category_factory import (
    PaymentMethodCategoryFactory,
)
from core.finance.payment_methods.tests.factories.payment_method_factory import (
    PaymentMethodFactory,
)
from core.finance.payment_methods.tests.factories.payment_method_provider_factory import (
    PaymentMethodProviderFactory,
)
from core.finance.payment_methods.tests.factories.payment_method_type_factory import (
    PaymentMethodTypeFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentMethodFactory:
    def test_creates_valid_payment_method(self):
        payment_method = PaymentMethodFactory()

        assert isinstance(payment_method, PaymentMethod)
        assert isinstance(payment_method.pk, uuid.UUID)
        assert payment_method.payment_method_type is not None
        assert payment_method.provider is None
        assert payment_method.status == PaymentMethod.Status.ACTIVE
        assert (
            payment_method.verification_status
            == PaymentMethod.VerificationStatus.NOT_REQUIRED
        )
        assert payment_method.is_active is True
        assert payment_method.is_verified is False
        assert payment_method.is_reusable is True
        assert payment_method.metadata == {}

    def test_creates_payment_method_with_provider(self):
        payment_method_type = PaymentMethodTypeFactory()
        provider = PaymentMethodProviderFactory()

        payment_method = PaymentMethodFactory(
            payment_method_type=payment_method_type,
            provider=provider,
        )

        assert payment_method.provider == provider
        assert provider.supported_payment_method_types.filter(
            pk=payment_method_type.pk
        ).exists()

    def test_creates_verified_payment_method_with_verified_trait(self):
        payment_method = PaymentMethodFactory(verified=True)

        assert payment_method.is_verified is True
        assert (
            payment_method.verification_status
            == PaymentMethod.VerificationStatus.VERIFIED
        )

    def test_creates_payment_method_with_custom_values(self):
        payment_method = PaymentMethodFactory(
            display_name="Personal Visa",
            nickname="Main card",
            description="Personal card for eligible payments.",
            masked_identifier="****4242",
            status=PaymentMethod.Status.ACTIVE,
            verification_status=PaymentMethod.VerificationStatus.VERIFIED,
            is_active=True,
            is_verified=True,
            is_reusable=False,
            metadata={"source": "customer_portal"},
        )

        assert payment_method.display_name == "Personal Visa"
        assert payment_method.nickname == "Main card"
        assert payment_method.description == (
            "Personal card for eligible payments."
        )
        assert payment_method.masked_identifier == "****4242"
        assert payment_method.is_verified is True
        assert payment_method.is_reusable is False
        assert payment_method.metadata == {
            "source": "customer_portal"
        }

    def test_metadata_is_independent_between_factory_instances(self):
        first_method = PaymentMethodFactory()
        second_method = PaymentMethodFactory()

        first_method.metadata["source"] = "first"
        first_method.save()

        second_method.refresh_from_db()

        assert second_method.metadata == {}


class TestPaymentMethodModelMetadata:
    def test_uses_expected_database_table(self):
        assert PaymentMethod._meta.db_table == "finance_payment_methods"

    def test_uses_expected_verbose_names(self):
        assert PaymentMethod._meta.verbose_name == "Payment Method"
        assert PaymentMethod._meta.verbose_name_plural == "Payment Methods"

    def test_orders_by_newest_first(self):
        assert PaymentMethod._meta.ordering == ("-created_at",)

    def test_has_expected_indexes(self):
        index_names = {
            index.name for index in PaymentMethod._meta.indexes
        }

        assert index_names == {
            "pm_type_status_idx",
            "pm_provider_status_idx",
            "pm_active_verified_idx",
            "pm_status_created_idx",
        }

    def test_has_expected_check_constraints(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentMethod._meta.constraints
        }

        assert constraint_names == {
            "pm_verified_status_consistent",
            "pm_active_status_consistent",
        }

    def test_uuid_primary_key_is_not_editable(self):
        primary_key = PaymentMethod._meta.pk

        assert primary_key.get_internal_type() == "UUIDField"
        assert primary_key.editable is False

    def test_timestamp_fields_are_automatically_managed(self):
        created_at = PaymentMethod._meta.get_field("created_at")
        updated_at = PaymentMethod._meta.get_field("updated_at")

        assert created_at.auto_now_add is True
        assert updated_at.auto_now is True


class TestPaymentMethodChoicesAndDefaults:
    @pytest.mark.parametrize("status", PaymentMethod.Status.values)
    def test_accepts_each_status_with_consistent_active_flag(self, status):
        is_active = status == PaymentMethod.Status.ACTIVE

        payment_method = PaymentMethodFactory(
            status=status,
            is_active=is_active,
        )

        assert payment_method.status == status
        assert payment_method.is_active is is_active

    @pytest.mark.parametrize(
        "verification_status",
        PaymentMethod.VerificationStatus.values,
    )
    def test_accepts_each_verification_status_when_not_verified(
        self,
        verification_status,
    ):
        payment_method = PaymentMethodFactory(
            verification_status=verification_status,
            is_verified=False,
        )

        assert payment_method.verification_status == verification_status
        assert payment_method.is_verified is False

    def test_model_field_defaults(self):
        assert PaymentMethod._meta.get_field("status").default == (
            PaymentMethod.Status.PENDING
        )
        assert PaymentMethod._meta.get_field(
            "verification_status"
        ).default == PaymentMethod.VerificationStatus.NOT_REQUIRED
        assert PaymentMethod._meta.get_field("is_active").default is True
        assert PaymentMethod._meta.get_field("is_verified").default is False
        assert PaymentMethod._meta.get_field("is_reusable").default is True
        assert PaymentMethod._meta.get_field("metadata").default() == {}


class TestPaymentMethodValidation:
    def test_rejects_provider_that_does_not_support_payment_method_type(
        self,
    ):
        payment_method = PaymentMethod(
            payment_method_type=PaymentMethodTypeFactory(),
            provider=PaymentMethodProviderFactory(),
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            payment_method.full_clean()

        assert "provider" in exc_info.value.message_dict
        assert "does not support" in str(
            exc_info.value.message_dict["provider"]
        )

    def test_accepts_provider_that_supports_payment_method_type(self):
        payment_method_type = PaymentMethodTypeFactory()
        provider = PaymentMethodProviderFactory()
        provider.supported_payment_method_types.add(payment_method_type)

        payment_method = PaymentMethodFactory(
            payment_method_type=payment_method_type,
            provider=provider,
        )

        assert payment_method.provider == provider

    def test_rejects_verified_flag_without_verified_status(self):
        payment_method = PaymentMethod(
            payment_method_type=PaymentMethodTypeFactory(),
            is_verified=True,
            verification_status=PaymentMethod.VerificationStatus.PENDING,
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            payment_method.full_clean()

        assert "verification_status" in exc_info.value.message_dict

    def test_rejects_active_status_with_inactive_flag(self):
        payment_method = PaymentMethod(
            payment_method_type=PaymentMethodTypeFactory(),
            status=PaymentMethod.Status.ACTIVE,
            is_active=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            payment_method.full_clean()

        assert "is_active" in exc_info.value.message_dict

    def test_rejects_non_active_status_with_active_flag(self):
        payment_method = PaymentMethod(
            payment_method_type=PaymentMethodTypeFactory(),
            status=PaymentMethod.Status.PENDING,
            is_active=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            payment_method.full_clean()

        assert "is_active" in exc_info.value.message_dict

    def test_save_runs_full_validation(self):
        payment_method = PaymentMethod(
            payment_method_type=PaymentMethodTypeFactory(),
            status=PaymentMethod.Status.ACTIVE,
            is_active=False,
        )

        with pytest.raises(ValidationError):
            payment_method.save()

        assert not PaymentMethod.objects.filter(
            pk=payment_method.pk
        ).exists()

    def test_rejects_invalid_status_choice(self):
        payment_method = PaymentMethod(
            payment_method_type=PaymentMethodTypeFactory(),
            status="UNKNOWN",
            is_active=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            payment_method.full_clean()

        assert "status" in exc_info.value.message_dict

    def test_rejects_invalid_verification_status_choice(self):
        payment_method = PaymentMethod(
            payment_method_type=PaymentMethodTypeFactory(),
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
            verification_status="UNKNOWN",
        )

        with pytest.raises(ValidationError) as exc_info:
            payment_method.full_clean()

        assert "verification_status" in exc_info.value.message_dict

    def test_rejects_display_name_longer_than_maximum_length(self):
        payment_method = PaymentMethod(
            payment_method_type=PaymentMethodTypeFactory(),
            display_name="x" * 151,
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            payment_method.full_clean()

        assert "display_name" in exc_info.value.message_dict

    def test_rejects_nickname_longer_than_maximum_length(self):
        payment_method = PaymentMethod(
            payment_method_type=PaymentMethodTypeFactory(),
            nickname="x" * 101,
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            payment_method.full_clean()

        assert "nickname" in exc_info.value.message_dict

    def test_rejects_masked_identifier_longer_than_maximum_length(self):
        payment_method = PaymentMethod(
            payment_method_type=PaymentMethodTypeFactory(),
            masked_identifier="x" * 101,
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            payment_method.full_clean()

        assert "masked_identifier" in exc_info.value.message_dict


class TestPaymentMethodDatabaseConstraints:
    def test_database_rejects_verified_flag_with_non_verified_status(self):
        payment_method = PaymentMethodFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentMethod.objects.filter(pk=payment_method.pk).update(
                    is_verified=True,
                    verification_status=(
                        PaymentMethod.VerificationStatus.NOT_REQUIRED
                    ),
                )

    def test_database_rejects_active_status_with_inactive_flag(self):
        payment_method = PaymentMethodFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentMethod.objects.filter(pk=payment_method.pk).update(
                    is_active=False,
                )

    def test_database_rejects_non_active_status_with_active_flag(self):
        payment_method = PaymentMethodFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentMethod.objects.filter(pk=payment_method.pk).update(
                    status=PaymentMethod.Status.PENDING,
                )


class TestPaymentMethodCategoryProperty:
    def test_returns_category_from_payment_method_type(self):
        category = PaymentMethodCategoryFactory()
        payment_method_type = PaymentMethodTypeFactory(
            category=category,
        )
        payment_method = PaymentMethodFactory(
            payment_method_type=payment_method_type,
        )

        assert payment_method.category == category

    def test_returns_none_when_payment_method_type_is_unset(self):
        payment_method = PaymentMethod(
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
        )

        assert payment_method.category is None


class TestPaymentMethodAvailability:
    def test_is_available_when_active_and_verification_not_required(self):
        payment_method = PaymentMethodFactory(
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
            verification_status=(
                PaymentMethod.VerificationStatus.NOT_REQUIRED
            ),
            is_verified=False,
        )

        assert payment_method.is_available is True

    def test_is_available_when_active_and_verified(self):
        payment_method = PaymentMethodFactory(verified=True)

        assert payment_method.is_available is True

    @pytest.mark.parametrize(
        "status",
        [
            PaymentMethod.Status.PENDING,
            PaymentMethod.Status.INACTIVE,
            PaymentMethod.Status.SUSPENDED,
            PaymentMethod.Status.EXPIRED,
            PaymentMethod.Status.REMOVED,
        ],
    )
    def test_is_unavailable_when_status_is_not_active(self, status):
        payment_method = PaymentMethodFactory(
            status=status,
            is_active=False,
        )

        assert payment_method.is_available is False

    @pytest.mark.parametrize(
        "verification_status",
        [
            PaymentMethod.VerificationStatus.PENDING,
            PaymentMethod.VerificationStatus.FAILED,
            PaymentMethod.VerificationStatus.EXPIRED,
        ],
    )
    def test_is_unavailable_when_verification_is_not_satisfied(
        self,
        verification_status,
    ):
        payment_method = PaymentMethodFactory(
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
            verification_status=verification_status,
            is_verified=False,
        )

        assert payment_method.is_available is False

    def test_supports_reuse_when_available_and_reusable(self):
        payment_method = PaymentMethodFactory(
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
            verification_status=PaymentMethod.VerificationStatus.NOT_REQUIRED,
            is_reusable=True,
        )

        assert payment_method.supports_reuse() is True

    def test_does_not_support_reuse_when_not_reusable(self):
        payment_method = PaymentMethodFactory(
            status=PaymentMethod.Status.ACTIVE,
            is_active=True,
            verification_status=PaymentMethod.VerificationStatus.NOT_REQUIRED,
            is_reusable=False,
        )

        assert payment_method.supports_reuse() is False

    def test_does_not_support_reuse_when_unavailable(self):
        payment_method = PaymentMethodFactory(
            status=PaymentMethod.Status.SUSPENDED,
            is_active=False,
            is_reusable=True,
        )

        assert payment_method.supports_reuse() is False


class TestPaymentMethodPrimaryOwner:
    def test_returns_none_when_no_ownership_records_exist(self):
        payment_method = PaymentMethodFactory()

        assert payment_method.primary_owner is None


class TestPaymentMethodStringRepresentation:
    def test_uses_display_name_when_available(self):
        payment_method = PaymentMethodFactory(
            display_name="Personal Visa",
            nickname="My Card",
        )

        assert str(payment_method) == (
            f"Personal Visa ({payment_method.pk})"
        )

    def test_uses_nickname_when_display_name_is_blank(self):
        payment_method = PaymentMethodFactory(
            display_name="",
            nickname="Main Account",
        )

        assert str(payment_method) == (
            f"Main Account ({payment_method.pk})"
        )

    def test_falls_back_to_payment_method_type_display_name(self):
        payment_method_type = PaymentMethodTypeFactory(
            name="Credit Card",
            display_name="Cards",
        )
        payment_method = PaymentMethodFactory(
            payment_method_type=payment_method_type,
            display_name="",
            nickname="",
        )

        assert str(payment_method) == (
            f"Cards ({payment_method.pk})"
        )

    def test_falls_back_to_payment_method_type_name(self):
        payment_method_type = PaymentMethodTypeFactory(
            name="Bank Transfer",
            display_name="",
        )
        payment_method = PaymentMethodFactory(
            payment_method_type=payment_method_type,
            display_name="",
            nickname="",
        )

        assert str(payment_method) == (
            f"Bank Transfer ({payment_method.pk})"
        )


class TestPaymentMethodRelationships:
    def test_payment_method_type_deletion_is_protected(self):
        payment_method_type = PaymentMethodTypeFactory()
        PaymentMethodFactory(payment_method_type=payment_method_type)

        with pytest.raises(ProtectedError):
            payment_method_type.delete()

    def test_provider_deletion_is_protected_when_referenced(self):
        payment_method_type = PaymentMethodTypeFactory()
        provider = PaymentMethodProviderFactory()

        PaymentMethodFactory(
            payment_method_type=payment_method_type,
            provider=provider,
        )

        with pytest.raises(ProtectedError):
            provider.delete()

    def test_provider_can_be_null(self):
        payment_method = PaymentMethodFactory(provider=None)

        assert payment_method.provider is None
        assert payment_method.provider_id is None

    def test_payment_method_type_related_name(self):
        payment_method_type = PaymentMethodTypeFactory()
        payment_method = PaymentMethodFactory(
            payment_method_type=payment_method_type,
        )

        assert payment_method_type.payment_methods.get(
            pk=payment_method.pk
        ) == payment_method

    def test_provider_related_name(self):
        payment_method_type = PaymentMethodTypeFactory()
        provider = PaymentMethodProviderFactory()
        payment_method = PaymentMethodFactory(
            payment_method_type=payment_method_type,
            provider=provider,
        )

        assert provider.payment_methods.get(
            pk=payment_method.pk
        ) == payment_method