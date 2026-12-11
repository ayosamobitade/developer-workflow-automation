from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db.models.deletion import ProtectedError
from django.utils import timezone

from core.finance.payment_providers.models.provider_coverage.payment_provider_payment_method import (
    PaymentProviderPaymentMethod,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_payment_method_factory import (
    PaymentProviderPaymentMethodFactory,
)


PaymentMethod = PaymentProviderPaymentMethod


@pytest.mark.django_db
class TestPaymentProviderPaymentMethodCreation:
    def test_factory_creates_payment_method(self):
        payment_method = PaymentProviderPaymentMethodFactory()

        assert payment_method.pk is not None
        assert payment_method.provider_id is not None
        assert payment_method.method_code
        assert payment_method.method_name
        assert payment_method.status == PaymentMethod.PaymentMethodStatus.PENDING
        assert payment_method.is_active is False

    def test_factory_creates_unique_method_codes(self):
        first = PaymentProviderPaymentMethodFactory()
        second = PaymentProviderPaymentMethodFactory(provider=first.provider)

        assert first.method_code != second.method_code

    def test_factory_creates_different_methods_for_different_providers(self):
        first = PaymentProviderPaymentMethodFactory()
        second = PaymentProviderPaymentMethodFactory()

        assert first.provider_id != second.provider_id

    def test_factory_applies_default_values(self):
        payment_method = PaymentProviderPaymentMethodFactory()

        assert payment_method.method_type == PaymentMethod.PaymentMethodType.CARD
        assert payment_method.description == ""
        assert payment_method.supports_collections is True
        assert payment_method.supports_payouts is False
        assert payment_method.supports_refunds is True
        assert payment_method.supports_cross_border is False
        assert payment_method.supports_recurring is False
        assert payment_method.requires_customer_action is False
        assert payment_method.requires_redirect is False
        assert payment_method.requires_authorization is False
        assert payment_method.minimum_transaction_amount is None
        assert payment_method.maximum_transaction_amount is None
        assert payment_method.settlement_delay_days == 0
        assert payment_method.metadata == {}

    def test_factory_active_trait_creates_available_method(self):
        payment_method = PaymentProviderPaymentMethodFactory(active=True)

        assert payment_method.is_active is True
        assert payment_method.status == PaymentMethod.PaymentMethodStatus.ACTIVE
        assert payment_method.provider.is_active is True
        assert payment_method.provider.is_enabled is True
        assert payment_method.is_available is True

    def test_factory_status_traits_create_inactive_methods(self):
        traits = (
            ("inactive", PaymentMethod.PaymentMethodStatus.INACTIVE),
            ("pending", PaymentMethod.PaymentMethodStatus.PENDING),
            ("suspended", PaymentMethod.PaymentMethodStatus.SUSPENDED),
            ("restricted", PaymentMethod.PaymentMethodStatus.RESTRICTED),
        )

        for trait, expected_status in traits:
            payment_method = PaymentProviderPaymentMethodFactory(**{trait: True})

            assert payment_method.status == expected_status
            assert payment_method.is_active is False

    def test_factory_operation_traits(self):
        collections = PaymentProviderPaymentMethodFactory(collections_only=True)
        payouts = PaymentProviderPaymentMethodFactory(payouts_only=True)
        refunds = PaymentProviderPaymentMethodFactory(refunds_only=True)

        assert collections.supports_collections is True
        assert collections.supports_payouts is False
        assert collections.supports_refunds is False

        assert payouts.supports_collections is False
        assert payouts.supports_payouts is True
        assert payouts.supports_refunds is False

        assert refunds.supports_collections is False
        assert refunds.supports_payouts is False
        assert refunds.supports_refunds is True

    def test_factory_limit_trait(self):
        payment_method = PaymentProviderPaymentMethodFactory(with_limits=True)

        assert payment_method.minimum_transaction_amount == Decimal("10.000000")
        assert payment_method.maximum_transaction_amount == Decimal("100000.000000")

    def test_factory_effective_period_trait(self):
        payment_method = PaymentProviderPaymentMethodFactory(
            with_effective_period=True
        )

        assert payment_method.effective_from < timezone.now()
        assert payment_method.effective_until > timezone.now()
        assert payment_method.is_currently_effective is True

    def test_factory_expired_trait(self):
        payment_method = PaymentProviderPaymentMethodFactory(expired=True)

        assert payment_method.effective_until < timezone.now()
        assert payment_method.is_currently_effective is False

    def test_factory_future_trait(self):
        payment_method = PaymentProviderPaymentMethodFactory(future=True)

        assert payment_method.effective_from > timezone.now()
        assert payment_method.is_currently_effective is False

    def test_factory_metadata_trait(self):
        payment_method = PaymentProviderPaymentMethodFactory(with_metadata=True)

        assert payment_method.metadata["integration_method"] == "hosted"
        assert payment_method.metadata["configuration_version"] == 1


@pytest.mark.django_db
class TestPaymentProviderPaymentMethodNormalization:
    def test_method_code_is_trimmed_and_uppercased_on_save(self):
        payment_method = PaymentMethod(
            provider=PaymentProviderFactory(),
            method_code="  visa_card  ",
            method_name="Visa Card",
        )

        payment_method.save()

        assert payment_method.method_code == "VISA_CARD"

    def test_method_name_is_trimmed_on_save(self):
        payment_method = PaymentMethod(
            provider=PaymentProviderFactory(),
            method_code="CARD",
            method_name="  Card Payment  ",
        )

        payment_method.save()

        assert payment_method.method_name == "Card Payment"

    def test_description_is_trimmed_on_save(self):
        payment_method = PaymentMethod(
            provider=PaymentProviderFactory(),
            method_code="CARD",
            method_name="Card",
            description="  Card payment processing  ",
        )

        payment_method.save()

        assert payment_method.description == "Card payment processing"

    def test_normalization_occurs_during_clean(self):
        payment_method = PaymentMethod(
            provider=PaymentProviderFactory(),
            method_code="  bank_transfer ",
            method_name="  Bank Transfer ",
        )

        payment_method.clean()

        assert payment_method.method_code == "BANK_TRANSFER"
        assert payment_method.method_name == "Bank Transfer"


@pytest.mark.django_db
class TestPaymentProviderPaymentMethodValidation:
    def test_empty_method_code_is_rejected(self):
        payment_method = PaymentMethod(
            provider=PaymentProviderFactory(),
            method_code=" ",
            method_name="Card",
        )

        with pytest.raises(ValidationError) as exc:
            payment_method.full_clean()

        assert "method_code" in exc.value.message_dict

    def test_empty_method_name_is_rejected(self):
        payment_method = PaymentMethod(
            provider=PaymentProviderFactory(),
            method_code="CARD",
            method_name=" ",
        )

        with pytest.raises(ValidationError) as exc:
            payment_method.full_clean()

        assert "method_name" in exc.value.message_dict

    def test_invalid_method_type_is_rejected(self):
        payment_method = PaymentMethod(
            provider=PaymentProviderFactory(),
            method_code="CARD",
            method_name="Card",
            method_type="INVALID",
        )

        with pytest.raises(ValidationError):
            payment_method.full_clean()

    def test_negative_minimum_transaction_amount_is_rejected(self):
        payment_method = PaymentMethod(
            provider=PaymentProviderFactory(),
            method_code="CARD",
            method_name="Card",
            minimum_transaction_amount=Decimal("-1"),
        )

        with pytest.raises(ValidationError) as exc:
            payment_method.full_clean()

        assert "minimum_transaction_amount" in exc.value.message_dict

    def test_zero_maximum_transaction_amount_is_rejected(self):
        payment_method = PaymentMethod(
            provider=PaymentProviderFactory(),
            method_code="CARD",
            method_name="Card",
            maximum_transaction_amount=Decimal("0"),
        )

        with pytest.raises(ValidationError) as exc:
            payment_method.full_clean()

        assert "maximum_transaction_amount" in exc.value.message_dict

    def test_maximum_less_than_minimum_is_rejected(self):
        payment_method = PaymentMethod(
            provider=PaymentProviderFactory(),
            method_code="CARD",
            method_name="Card",
            minimum_transaction_amount=Decimal("100"),
            maximum_transaction_amount=Decimal("50"),
        )

        with pytest.raises(ValidationError) as exc:
            payment_method.full_clean()

        assert "maximum_transaction_amount" in exc.value.message_dict

    def test_equal_minimum_and_maximum_are_valid(self):
        payment_method = PaymentMethod(
            provider=PaymentProviderFactory(),
            method_code="CARD",
            method_name="Card",
            minimum_transaction_amount=Decimal("100"),
            maximum_transaction_amount=Decimal("100"),
        )

        payment_method.full_clean()

    def test_invalid_effective_period_is_rejected(self):
        now = timezone.now()
        payment_method = PaymentMethod(
            provider=PaymentProviderFactory(),
            method_code="CARD",
            method_name="Card",
            effective_from=now,
            effective_until=now - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc:
            payment_method.full_clean()

        assert "effective_until" in exc.value.message_dict

    def test_non_dictionary_metadata_is_rejected(self):
        payment_method = PaymentMethod(
            provider=PaymentProviderFactory(),
            method_code="CARD",
            method_name="Card",
            metadata=["invalid"],
        )

        with pytest.raises(ValidationError) as exc:
            payment_method.full_clean()

        assert "metadata" in exc.value.message_dict

    def test_active_method_requires_active_status(self):
        payment_method = PaymentMethod(
            provider=PaymentProviderFactory(enabled=True),
            method_code="CARD",
            method_name="Card",
            status=PaymentMethod.PaymentMethodStatus.PENDING,
            is_active=True,
        )

        with pytest.raises(ValidationError) as exc:
            payment_method.full_clean()

        assert "status" in exc.value.message_dict

    def test_active_method_rejects_future_effective_start(self):
        payment_method = PaymentProviderPaymentMethodFactory.build(
            active=True,
            effective_from=timezone.now() + timedelta(days=1),
        )

        with pytest.raises(ValidationError) as exc:
            payment_method.full_clean()

        assert "effective_from" in exc.value.message_dict

    def test_active_method_rejects_expired_configuration(self):
        payment_method = PaymentProviderPaymentMethodFactory.build(
            active=True,
            effective_until=timezone.now() - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc:
            payment_method.full_clean()

        assert "effective_until" in exc.value.message_dict

    def test_active_method_requires_enabled_provider(self):
        provider = PaymentProviderFactory()
        provider.is_enabled = False
        provider.save(update_fields=["is_enabled"])

        payment_method = PaymentMethod(
            provider=provider,
            method_code="CARD",
            method_name="Card",
            status=PaymentMethod.PaymentMethodStatus.ACTIVE,
            is_active=True,
        )

        with pytest.raises(ValidationError) as exc:
            payment_method.full_clean()

        assert "provider" in exc.value.message_dict

    def test_active_method_requires_active_provider(self):
        provider = PaymentProviderFactory()
        provider.is_active = False
        provider.save(update_fields=["is_active"])

        payment_method = PaymentMethod(
            provider=provider,
            method_code="CARD",
            method_name="Card",
            status=PaymentMethod.PaymentMethodStatus.ACTIVE,
            is_active=True,
        )

        with pytest.raises(ValidationError) as exc:
            payment_method.full_clean()

        assert "provider" in exc.value.message_dict

    def test_active_method_requires_at_least_one_supported_operation(self):
        payment_method = PaymentMethod(
            provider=PaymentProviderFactory(enabled=True),
            method_code="CARD",
            method_name="Card",
            status=PaymentMethod.PaymentMethodStatus.ACTIVE,
            is_active=True,
            supports_collections=False,
            supports_payouts=False,
            supports_refunds=False,
            supports_cross_border=True,
        )

        with pytest.raises(ValidationError) as exc:
            payment_method.full_clean()

        assert "supports_collections" in exc.value.message_dict

    def test_cross_border_support_alone_does_not_satisfy_active_operation_rule(
        self,
    ):
        payment_method = PaymentMethod(
            provider=PaymentProviderFactory(enabled=True),
            method_code="CROSS_BORDER",
            method_name="Cross-border",
            status=PaymentMethod.PaymentMethodStatus.ACTIVE,
            is_active=True,
            supports_collections=False,
            supports_payouts=False,
            supports_refunds=False,
            supports_cross_border=True,
        )

        with pytest.raises(ValidationError):
            payment_method.full_clean()

    def test_valid_active_method_passes_validation(self):
        payment_method = PaymentProviderPaymentMethodFactory.build(active=True)

        payment_method.full_clean()

    def test_negative_settlement_delay_is_rejected(self):
        payment_method = PaymentMethod(
            provider=PaymentProviderFactory(),
            method_code="CARD",
            method_name="Card",
            settlement_delay_days=-1,
        )

        with pytest.raises(ValidationError):
            payment_method.full_clean()


@pytest.mark.django_db
class TestPaymentProviderPaymentMethodConstraints:
    def test_method_code_must_be_unique_per_provider(self):
        first = PaymentProviderPaymentMethodFactory(method_code="CARD")

        duplicate = PaymentMethod(
            provider=first.provider,
            method_code="CARD",
            method_name="Duplicate Card",
        )

        with pytest.raises(ValidationError):
            duplicate.full_clean()

    def test_same_method_code_is_allowed_for_different_providers(self):
        first = PaymentProviderPaymentMethodFactory(method_code="CARD")
        second = PaymentProviderPaymentMethodFactory(method_code="CARD")

        assert first.provider_id != second.provider_id
        assert first.method_code == second.method_code

    def test_provider_relationship_uses_protect(self):
        payment_method = PaymentProviderPaymentMethodFactory()

        with pytest.raises(ProtectedError):
            payment_method.provider.delete()


@pytest.mark.django_db
class TestPaymentProviderPaymentMethodProperties:
    def test_string_representation(self):
        payment_method = PaymentProviderPaymentMethodFactory(
            method_code="VISA",
            method_name="Visa",
        )

        assert str(payment_method) == (
            f"Visa (VISA) - {payment_method.provider.name}"
        )

    def test_currently_effective_without_dates(self):
        payment_method = PaymentProviderPaymentMethodFactory()

        assert payment_method.is_currently_effective is True

    def test_currently_effective_with_valid_period(self):
        payment_method = PaymentProviderPaymentMethodFactory(
            with_effective_period=True
        )

        assert payment_method.is_currently_effective is True

    def test_not_currently_effective_before_start(self):
        payment_method = PaymentProviderPaymentMethodFactory(future=True)

        assert payment_method.is_currently_effective is False

    def test_not_currently_effective_after_expiration(self):
        payment_method = PaymentProviderPaymentMethodFactory(expired=True)

        assert payment_method.is_currently_effective is False

    def test_active_method_is_available(self):
        payment_method = PaymentProviderPaymentMethodFactory(active=True)

        assert payment_method.is_available is True

    def test_inactive_method_is_not_available(self):
        payment_method = PaymentProviderPaymentMethodFactory()

        assert payment_method.is_available is False

    def test_method_with_non_active_status_is_not_available(self):
        payment_method = PaymentProviderPaymentMethodFactory(
            status=PaymentMethod.PaymentMethodStatus.SUSPENDED,
            is_active=False,
        )

        assert payment_method.is_available is False

    def test_method_with_expired_period_is_not_available(self):
        payment_method = PaymentProviderPaymentMethodFactory(
            active=True,
            effective_until=timezone.now() + timedelta(days=1),
        )
        payment_method.effective_until = timezone.now() - timedelta(seconds=1)

        assert payment_method.is_available is False

    def test_method_with_disabled_provider_is_not_available(self):
        payment_method = PaymentProviderPaymentMethodFactory(active=True)

        payment_method.provider.is_enabled = False
        payment_method.provider.save(update_fields=["is_enabled"])

        assert payment_method.is_available is False

    def test_method_with_inactive_provider_is_not_available(self):
        payment_method = PaymentProviderPaymentMethodFactory(active=True)

        payment_method.provider.is_active = False
        payment_method.provider.save(update_fields=["is_active"])

        assert payment_method.is_available is False

    def test_supported_operations_returns_enabled_operations(self):
        payment_method = PaymentProviderPaymentMethodFactory(
            supports_collections=True,
            supports_payouts=False,
            supports_refunds=True,
            supports_cross_border=True,
            supports_recurring=True,
        )

        assert payment_method.supported_operations == (
            "collections",
            "refunds",
            "cross_border",
            "recurring",
        )

    def test_supported_operations_can_be_empty_for_inactive_method(self):
        payment_method = PaymentProviderPaymentMethodFactory(
            supports_collections=False,
            supports_payouts=False,
            supports_refunds=False,
            supports_cross_border=False,
            supports_recurring=False,
        )

        assert payment_method.supported_operations == ()

    def test_supported_operations_includes_payouts(self):
        payment_method = PaymentProviderPaymentMethodFactory(
            supports_collections=False,
            supports_payouts=True,
            supports_refunds=False,
        )

        assert payment_method.supported_operations == ("payouts",)


@pytest.mark.django_db
class TestPaymentProviderPaymentMethodPersistence:
    def test_created_and_updated_timestamps_are_populated(self):
        payment_method = PaymentProviderPaymentMethodFactory()

        assert payment_method.created_at is not None
        assert payment_method.updated_at is not None

    def test_update_changes_updated_at(self):
        payment_method = PaymentProviderPaymentMethodFactory()
        original_updated_at = payment_method.updated_at

        payment_method.method_name = "Updated Payment Method"
        payment_method.save()

        payment_method.refresh_from_db()

        assert payment_method.method_name == "Updated Payment Method"
        assert payment_method.updated_at >= original_updated_at

    def test_uuid_primary_key_is_generated(self):
        payment_method = PaymentProviderPaymentMethodFactory()

        assert payment_method.pk is not None
        assert str(payment_method.pk)

    def test_metadata_is_independent_between_instances(self):
        first = PaymentProviderPaymentMethodFactory()
        second = PaymentProviderPaymentMethodFactory()

        first.metadata["key"] = "value"
        first.save()

        second.refresh_from_db()

        assert second.metadata == {}

    def test_display_order_is_persisted(self):
        payment_method = PaymentProviderPaymentMethodFactory(display_order=25)

        payment_method.refresh_from_db()

        assert payment_method.display_order == 25

    def test_method_type_choices_cover_supported_categories(self):
        expected_values = {
            "CARD",
            "BANK_TRANSFER",
            "BANK_ACCOUNT",
            "MOBILE_MONEY",
            "USSD",
            "WALLET",
            "DIRECT_DEBIT",
            "QR_CODE",
            "CASH",
            "CRYPTOCURRENCY",
            "BUY_NOW_PAY_LATER",
            "OTHER",
        }

        actual_values = {
            value for value, _label in PaymentMethod.PaymentMethodType.choices
        }

        assert actual_values == expected_values

    def test_status_choices_cover_supported_lifecycle_states(self):
        expected_values = {
            "ACTIVE",
            "INACTIVE",
            "PENDING",
            "SUSPENDED",
            "RESTRICTED",
        }

        actual_values = {
            value for value, _label in PaymentMethod.PaymentMethodStatus.choices
        }

        assert actual_values == expected_values