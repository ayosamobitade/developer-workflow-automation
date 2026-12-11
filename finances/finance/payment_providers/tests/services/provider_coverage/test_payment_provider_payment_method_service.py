from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_providers.models.provider_coverage.payment_provider_payment_method import (
    PaymentProviderPaymentMethod,
)
from core.finance.payment_providers.services.provider_coverage import (
    payment_provider_payment_method_service as service,
)
from core.finance.payment_providers.tests.factories.payment_provider_payment_method_factory import (
    PaymentProviderPaymentMethodFactory,
)


pytestmark = pytest.mark.django_db


def create_payment_method(**kwargs):
    """Create a persisted payment method using the project factory."""
    return PaymentProviderPaymentMethodFactory(**kwargs)


def create_provider():
    """Create a provider through the payment method factory."""
    return create_payment_method().provider


class TestCreatePaymentProviderPaymentMethod:
    def test_creates_method_with_provider_instance(self):
        provider = create_provider()

        payment_method = service.create_payment_provider_payment_method(
            provider=provider,
            method_code="  test_card  ",
            method_name="  Test Card  ",
            description="  Test payment method  ",
        )

        assert payment_method.pk is not None
        assert payment_method.provider == provider
        assert payment_method.method_code == "TEST_CARD"
        assert payment_method.method_name == "Test Card"
        assert payment_method.description == "Test payment method"
        assert payment_method.status == (
            PaymentProviderPaymentMethod.PaymentMethodStatus.PENDING
        )
        assert payment_method.is_active is False
        assert payment_method.metadata == {}

    def test_creates_method_with_provider_id(self):
        provider = create_provider()

        payment_method = service.create_payment_provider_payment_method(
            provider_id=provider.pk,
            method_code="BANK_TRANSFER_SERVICE",
            method_name="Bank Transfer Service",
            method_type=PaymentProviderPaymentMethod.PaymentMethodType.BANK_TRANSFER,
        )

        assert payment_method.provider_id == provider.pk
        assert payment_method.method_code == "BANK_TRANSFER_SERVICE"
        assert payment_method.method_type == (
            PaymentProviderPaymentMethod.PaymentMethodType.BANK_TRANSFER
        )

    def test_creates_method_with_all_supported_configuration(self):
        provider = create_provider()
        effective_from = timezone.now() - timedelta(days=1)
        effective_until = timezone.now() + timedelta(days=30)

        payment_method = service.create_payment_provider_payment_method(
            provider=provider,
            method_code="FULL_CONFIGURATION",
            method_name="Full Configuration",
            method_type=PaymentProviderPaymentMethod.PaymentMethodType.CARD,
            description="Configured payment method",
            supports_collections=True,
            supports_payouts=True,
            supports_refunds=True,
            supports_cross_border=True,
            supports_recurring=True,
            requires_customer_action=True,
            requires_redirect=True,
            requires_authorization=True,
            minimum_transaction_amount=Decimal("10.000000"),
            maximum_transaction_amount=Decimal("5000.000000"),
            settlement_delay_days=3,
            effective_from=effective_from,
            effective_until=effective_until,
            display_order=15,
            metadata={"source": "service-test", "priority": 2},
        )

        assert payment_method.supports_collections is True
        assert payment_method.supports_payouts is True
        assert payment_method.supports_refunds is True
        assert payment_method.supports_cross_border is True
        assert payment_method.supports_recurring is True
        assert payment_method.requires_customer_action is True
        assert payment_method.requires_redirect is True
        assert payment_method.requires_authorization is True
        assert payment_method.minimum_transaction_amount == Decimal("10.000000")
        assert payment_method.maximum_transaction_amount == Decimal("5000.000000")
        assert payment_method.settlement_delay_days == 3
        assert payment_method.effective_from == effective_from
        assert payment_method.effective_until == effective_until
        assert payment_method.display_order == 15
        assert payment_method.metadata == {
            "source": "service-test",
            "priority": 2,
        }

    def test_uses_empty_metadata_when_metadata_is_omitted(self):
        payment_method = service.create_payment_provider_payment_method(
            provider=create_provider(),
            method_code="EMPTY_METADATA",
            method_name="Empty Metadata",
        )

        assert payment_method.metadata == {}

    def test_rejects_missing_provider(self):
        with pytest.raises(ValidationError) as exc_info:
            service.create_payment_provider_payment_method(
                method_code="NO_PROVIDER",
                method_name="No Provider",
            )

        assert "provider" in exc_info.value.message_dict

    def test_rejects_conflicting_provider_and_provider_id(self):
        provider = create_provider()
        another_provider = create_provider()

        with pytest.raises(ValidationError) as exc_info:
            service.create_payment_provider_payment_method(
                provider=provider,
                provider_id=another_provider.pk,
                method_code="CONFLICTING_PROVIDER",
                method_name="Conflicting Provider",
            )

        assert "provider" in exc_info.value.message_dict

    def test_accepts_matching_provider_and_provider_id(self):
        provider = create_provider()

        payment_method = service.create_payment_provider_payment_method(
            provider=provider,
            provider_id=provider.pk,
            method_code="MATCHING_PROVIDER",
            method_name="Matching Provider",
        )

        assert payment_method.provider_id == provider.pk

    def test_rejects_non_dictionary_metadata(self):
        with pytest.raises(ValidationError) as exc_info:
            service.create_payment_provider_payment_method(
                provider=create_provider(),
                method_code="INVALID_METADATA",
                method_name="Invalid Metadata",
                metadata=["not", "a", "dictionary"],
            )

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_invalid_method_type(self):
        with pytest.raises(ValidationError) as exc_info:
            service.create_payment_provider_payment_method(
                provider=create_provider(),
                method_code="INVALID_TYPE",
                method_name="Invalid Type",
                method_type="NOT_A_VALID_TYPE",
            )

        assert "method_type" in exc_info.value.message_dict

    def test_rejects_invalid_transaction_limit_range(self):
        with pytest.raises(ValidationError) as exc_info:
            service.create_payment_provider_payment_method(
                provider=create_provider(),
                method_code="INVALID_LIMITS",
                method_name="Invalid Limits",
                minimum_transaction_amount=Decimal("100.00"),
                maximum_transaction_amount=Decimal("50.00"),
            )

        assert (
            "maximum_transaction_amount"
            in exc_info.value.message_dict
        )

    def test_rejects_invalid_effective_period(self):
        now = timezone.now()

        with pytest.raises(ValidationError) as exc_info:
            service.create_payment_provider_payment_method(
                provider=create_provider(),
                method_code="INVALID_PERIOD",
                method_name="Invalid Period",
                effective_from=now,
                effective_until=now - timedelta(days=1),
            )

        assert "effective_until" in exc_info.value.message_dict

    def test_rejects_active_method_with_non_active_status(self):
        with pytest.raises(ValidationError) as exc_info:
            service.create_payment_provider_payment_method(
                provider=create_provider(),
                method_code="INVALID_ACTIVE_STATUS",
                method_name="Invalid Active Status",
                is_active=True,
                status=PaymentProviderPaymentMethod.PaymentMethodStatus.PENDING,
            )

        assert "status" in exc_info.value.message_dict


class TestUpdatePaymentProviderPaymentMethod:
    def test_updates_method_using_model_instance(self):
        payment_method = create_payment_method()

        updated = service.update_payment_provider_payment_method(
            payment_method,
            method_name="Updated Payment Method",
            description="Updated description",
            display_order=20,
        )

        assert updated.pk == payment_method.pk
        assert updated.method_name == "Updated Payment Method"
        assert updated.description == "Updated description"
        assert updated.display_order == 20

    def test_updates_method_using_primary_key(self):
        payment_method = create_payment_method()

        updated = service.update_payment_provider_payment_method(
            payment_method.pk,
            update_data={
                "method_name": "Updated Through ID",
                "method_code": "UPDATED_THROUGH_ID",
            },
        )

        assert updated.pk == payment_method.pk
        assert updated.method_name == "Updated Through ID"
        assert updated.method_code == "UPDATED_THROUGH_ID"

    def test_combines_update_data_and_keyword_arguments(self):
        payment_method = create_payment_method()

        updated = service.update_payment_provider_payment_method(
            payment_method.pk,
            update_data={"method_name": "Combined Update"},
            description="Combined update description",
        )

        assert updated.method_name == "Combined Update"
        assert updated.description == "Combined update description"

    def test_returns_unchanged_method_when_no_changes_are_supplied(self):
        payment_method = create_payment_method()

        updated = service.update_payment_provider_payment_method(
            payment_method.pk,
        )

        assert updated.pk == payment_method.pk
        assert updated.method_name == payment_method.method_name

    def test_persists_updates_to_database(self):
        payment_method = create_payment_method()

        service.update_payment_provider_payment_method(
            payment_method.pk,
            method_name="Persisted Update",
        )

        payment_method.refresh_from_db()
        assert payment_method.method_name == "Persisted Update"

    def test_normalizes_updated_method_code(self):
        payment_method = create_payment_method()

        updated = service.update_payment_provider_payment_method(
            payment_method.pk,
            method_code="  updated_code  ",
        )

        assert updated.method_code == "UPDATED_CODE"

    def test_rejects_non_dictionary_update_data(self):
        payment_method = create_payment_method()

        with pytest.raises(ValidationError) as exc_info:
            service.update_payment_provider_payment_method(
                payment_method.pk,
                update_data=["invalid"],
            )

        assert "update_data" in exc_info.value.message_dict

    def test_rejects_unsupported_update_fields(self):
        payment_method = create_payment_method()

        with pytest.raises(ValidationError) as exc_info:
            service.update_payment_provider_payment_method(
                payment_method.pk,
                provider_id=payment_method.provider_id,
            )

        assert "update_data" in exc_info.value.message_dict

    def test_rejects_primary_key_changes(self):
        payment_method = create_payment_method()

        with pytest.raises(ValidationError) as exc_info:
            service.update_payment_provider_payment_method(
                payment_method.pk,
                id="another-id",
            )

        assert "update_data" in exc_info.value.message_dict

    def test_rejects_non_dictionary_metadata(self):
        payment_method = create_payment_method()

        with pytest.raises(ValidationError) as exc_info:
            service.update_payment_provider_payment_method(
                payment_method.pk,
                metadata=["invalid"],
            )

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_update_for_missing_method(self):
        with pytest.raises(ValidationError) as exc_info:
            service.update_payment_provider_payment_method(
                "00000000-0000-0000-0000-000000000001",
                method_name="Missing Method",
            )

        assert "payment_method" in exc_info.value.message_dict

    def test_rejects_empty_payment_method_identifier(self):
        with pytest.raises(ValidationError) as exc_info:
            service.update_payment_provider_payment_method(
                None,
                method_name="Missing Identifier",
            )

        assert "payment_method" in exc_info.value.message_dict

    def test_rejects_invalid_amount_update(self):
        payment_method = create_payment_method()

        with pytest.raises(ValidationError) as exc_info:
            service.update_payment_provider_payment_method(
                payment_method.pk,
                minimum_transaction_amount=Decimal("200.00"),
                maximum_transaction_amount=Decimal("100.00"),
            )

        assert (
            "maximum_transaction_amount"
            in exc_info.value.message_dict
        )


class TestPaymentProviderPaymentMethodActivation:
    def test_activates_valid_method(self):
        payment_method = create_payment_method(is_active=False)

        activated = service.activate_payment_provider_payment_method(
            payment_method.pk,
        )

        assert activated.is_active is True
        assert activated.status == (
            PaymentProviderPaymentMethod.PaymentMethodStatus.ACTIVE
        )

    def test_activation_persists_changes(self):
        payment_method = create_payment_method(is_active=False)

        service.activate_payment_provider_payment_method(payment_method.pk)

        payment_method.refresh_from_db()
        assert payment_method.is_active is True
        assert payment_method.status == (
            PaymentProviderPaymentMethod.PaymentMethodStatus.ACTIVE
        )

    def test_activation_accepts_model_instance(self):
        payment_method = create_payment_method(is_active=False)

        activated = service.activate_payment_provider_payment_method(
            payment_method,
        )

        assert activated.pk == payment_method.pk
        assert activated.is_active is True

    def test_rejects_activation_for_missing_method(self):
        with pytest.raises(ValidationError) as exc_info:
            service.activate_payment_provider_payment_method(
                "00000000-0000-0000-0000-000000000001",
            )

        assert "payment_method" in exc_info.value.message_dict

    def test_rejects_activation_when_provider_is_inactive(self):
        payment_method = create_payment_method(is_active=False)
        provider = payment_method.provider
        provider.is_active = False
        provider.save()

        with pytest.raises(ValidationError) as exc_info:
            service.activate_payment_provider_payment_method(
                payment_method.pk,
            )

        assert "provider" in exc_info.value.message_dict

    def test_rejects_activation_when_provider_is_disabled(self):
        payment_method = create_payment_method(is_active=False)
        provider = payment_method.provider
        provider.is_enabled = False
        provider.save()

        with pytest.raises(ValidationError) as exc_info:
            service.activate_payment_provider_payment_method(
                payment_method.pk,
            )

        assert "provider" in exc_info.value.message_dict

    def test_rejects_activation_for_future_effective_period(self):
        payment_method = create_payment_method(
            is_active=False,
            effective_from=timezone.now() + timedelta(days=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            service.activate_payment_provider_payment_method(
                payment_method.pk,
            )

        assert "effective_from" in exc_info.value.message_dict

    def test_rejects_activation_for_expired_effective_period(self):
        payment_method = create_payment_method(
            is_active=False,
            effective_until=timezone.now() - timedelta(days=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            service.activate_payment_provider_payment_method(
                payment_method.pk,
            )

        assert "effective_until" in exc_info.value.message_dict

    def test_rejects_activation_without_primary_transaction_operation(self):
        payment_method = create_payment_method(
            is_active=False,
            supports_collections=False,
            supports_payouts=False,
            supports_refunds=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            service.activate_payment_provider_payment_method(
                payment_method.pk,
            )

        assert "supports_collections" in exc_info.value.message_dict


class TestPaymentProviderPaymentMethodDeactivation:
    @pytest.mark.parametrize(
        "status",
        [
            PaymentProviderPaymentMethod.PaymentMethodStatus.INACTIVE,
            PaymentProviderPaymentMethod.PaymentMethodStatus.PENDING,
            PaymentProviderPaymentMethod.PaymentMethodStatus.SUSPENDED,
            PaymentProviderPaymentMethod.PaymentMethodStatus.RESTRICTED,
        ],
    )
    def test_deactivates_method_with_supported_status(self, status):
        payment_method = create_payment_method(is_active=True)

        deactivated = service.deactivate_payment_provider_payment_method(
            payment_method.pk,
            status=status,
        )

        assert deactivated.is_active is False
        assert deactivated.status == status

    def test_deactivation_defaults_to_inactive_status(self):
        payment_method = create_payment_method(is_active=True)

        deactivated = service.deactivate_payment_provider_payment_method(
            payment_method.pk,
        )

        assert deactivated.is_active is False
        assert deactivated.status == (
            PaymentProviderPaymentMethod.PaymentMethodStatus.INACTIVE
        )

    def test_rejects_active_status_for_deactivation(self):
        payment_method = create_payment_method(is_active=True)

        with pytest.raises(ValidationError) as exc_info:
            service.deactivate_payment_provider_payment_method(
                payment_method.pk,
                status=PaymentProviderPaymentMethod.PaymentMethodStatus.ACTIVE,
            )

        assert "status" in exc_info.value.message_dict

    def test_rejects_unknown_deactivation_status(self):
        payment_method = create_payment_method(is_active=True)

        with pytest.raises(ValidationError) as exc_info:
            service.deactivate_payment_provider_payment_method(
                payment_method.pk,
                status="UNKNOWN",
            )

        assert "status" in exc_info.value.message_dict

    def test_deactivation_persists_changes(self):
        payment_method = create_payment_method(is_active=True)

        service.deactivate_payment_provider_payment_method(
            payment_method.pk,
        )

        payment_method.refresh_from_db()
        assert payment_method.is_active is False
        assert payment_method.status == (
            PaymentProviderPaymentMethod.PaymentMethodStatus.INACTIVE
        )


class TestPaymentProviderPaymentMethodStatus:
    @pytest.mark.parametrize(
        "status",
        [
            PaymentProviderPaymentMethod.PaymentMethodStatus.INACTIVE,
            PaymentProviderPaymentMethod.PaymentMethodStatus.PENDING,
            PaymentProviderPaymentMethod.PaymentMethodStatus.SUSPENDED,
            PaymentProviderPaymentMethod.PaymentMethodStatus.RESTRICTED,
        ],
    )
    def test_setting_non_active_status_deactivates_method(self, status):
        payment_method = create_payment_method(is_active=True)

        updated = service.set_payment_provider_payment_method_status(
            payment_method.pk,
            status=status,
        )

        assert updated.status == status
        assert updated.is_active is False

    def test_setting_active_status_activates_method(self):
        payment_method = create_payment_method(is_active=False)

        updated = service.set_payment_provider_payment_method_status(
            payment_method.pk,
            status=PaymentProviderPaymentMethod.PaymentMethodStatus.ACTIVE,
        )

        assert updated.status == (
            PaymentProviderPaymentMethod.PaymentMethodStatus.ACTIVE
        )
        assert updated.is_active is True

    def test_rejects_unknown_status(self):
        payment_method = create_payment_method()

        with pytest.raises(ValidationError) as exc_info:
            service.set_payment_provider_payment_method_status(
                payment_method.pk,
                status="UNKNOWN",
            )

        assert "status" in exc_info.value.message_dict


class TestDeletePaymentProviderPaymentMethod:
    def test_deletes_method_by_primary_key(self):
        payment_method = create_payment_method()
        payment_method_id = payment_method.pk

        result = service.delete_payment_provider_payment_method(
            payment_method_id,
        )

        assert result is None
        assert not PaymentProviderPaymentMethod.objects.filter(
            pk=payment_method_id,
        ).exists()

    def test_deletes_method_by_model_instance(self):
        payment_method = create_payment_method()
        payment_method_id = payment_method.pk

        service.delete_payment_provider_payment_method(payment_method)

        assert not PaymentProviderPaymentMethod.objects.filter(
            pk=payment_method_id,
        ).exists()

    def test_rejects_deletion_of_missing_method(self):
        with pytest.raises(ValidationError) as exc_info:
            service.delete_payment_provider_payment_method(
                "00000000-0000-0000-0000-000000000001",
            )

        assert "payment_method" in exc_info.value.message_dict


class TestPaymentProviderPaymentMethodMetadata:
    def test_replaces_metadata(self):
        payment_method = create_payment_method(
            metadata={"old": "value", "shared": "old"},
        )

        updated = service.update_payment_provider_payment_method_metadata(
            payment_method.pk,
            metadata={"new": "value", "shared": "new"},
        )

        assert updated.metadata == {
            "new": "value",
            "shared": "new",
        }

    def test_merges_metadata(self):
        payment_method = create_payment_method(
            metadata={"existing": "preserved", "shared": "old"},
        )

        updated = service.update_payment_provider_payment_method_metadata(
            payment_method.pk,
            metadata={"added": "new", "shared": "updated"},
            merge=True,
        )

        assert updated.metadata == {
            "existing": "preserved",
            "shared": "updated",
            "added": "new",
        }

    def test_merge_does_not_mutate_supplied_dictionary(self):
        payment_method = create_payment_method(
            metadata={"existing": True},
        )
        supplied_metadata = {"added": True}

        service.update_payment_provider_payment_method_metadata(
            payment_method.pk,
            metadata=supplied_metadata,
            merge=True,
        )

        assert supplied_metadata == {"added": True}

    def test_rejects_non_dictionary_metadata(self):
        payment_method = create_payment_method()

        with pytest.raises(ValidationError) as exc_info:
            service.update_payment_provider_payment_method_metadata(
                payment_method.pk,
                metadata=["invalid"],
            )

        assert "metadata" in exc_info.value.message_dict

    def test_replaces_metadata_with_empty_dictionary(self):
        payment_method = create_payment_method(
            metadata={"existing": True},
        )

        updated = service.update_payment_provider_payment_method_metadata(
            payment_method.pk,
            metadata={},
        )

        assert updated.metadata == {}

    def test_persists_metadata_changes(self):
        payment_method = create_payment_method()

        service.update_payment_provider_payment_method_metadata(
            payment_method.pk,
            metadata={"persisted": True},
        )

        payment_method.refresh_from_db()
        assert payment_method.metadata == {"persisted": True}


class TestPaymentProviderPaymentMethodTransactionLimits:
    def test_updates_both_transaction_limits(self):
        payment_method = create_payment_method()

        updated = service.update_payment_provider_payment_method_transaction_limits(
            payment_method.pk,
            minimum_transaction_amount=Decimal("5.00"),
            maximum_transaction_amount=Decimal("250.00"),
        )

        assert updated.minimum_transaction_amount == Decimal("5.000000")
        assert updated.maximum_transaction_amount == Decimal("250.000000")

    def test_can_clear_transaction_limits(self):
        payment_method = create_payment_method(
            minimum_transaction_amount=Decimal("5.00"),
            maximum_transaction_amount=Decimal("250.00"),
        )

        updated = service.update_payment_provider_payment_method_transaction_limits(
            payment_method.pk,
        )

        assert updated.minimum_transaction_amount is None
        assert updated.maximum_transaction_amount is None

    def test_rejects_negative_minimum_amount(self):
        payment_method = create_payment_method()

        with pytest.raises(ValidationError) as exc_info:
            service.update_payment_provider_payment_method_transaction_limits(
                payment_method.pk,
                minimum_transaction_amount=Decimal("-1.00"),
                maximum_transaction_amount=Decimal("10.00"),
            )

        assert "minimum_transaction_amount" in exc_info.value.message_dict

    def test_rejects_zero_maximum_amount(self):
        payment_method = create_payment_method()

        with pytest.raises(ValidationError) as exc_info:
            service.update_payment_provider_payment_method_transaction_limits(
                payment_method.pk,
                minimum_transaction_amount=Decimal("0.00"),
                maximum_transaction_amount=Decimal("0.00"),
            )

        assert "maximum_transaction_amount" in exc_info.value.message_dict

    def test_rejects_maximum_below_minimum(self):
        payment_method = create_payment_method()

        with pytest.raises(ValidationError) as exc_info:
            service.update_payment_provider_payment_method_transaction_limits(
                payment_method.pk,
                minimum_transaction_amount=Decimal("100.00"),
                maximum_transaction_amount=Decimal("50.00"),
            )

        assert "maximum_transaction_amount" in exc_info.value.message_dict


class TestPaymentProviderPaymentMethodEffectivePeriod:
    def test_updates_effective_period(self):
        payment_method = create_payment_method()
        effective_from = timezone.now() - timedelta(days=2)
        effective_until = timezone.now() + timedelta(days=10)

        updated = service.update_payment_provider_payment_method_effective_period(
            payment_method.pk,
            effective_from=effective_from,
            effective_until=effective_until,
        )

        assert updated.effective_from == effective_from
        assert updated.effective_until == effective_until

    def test_can_clear_effective_period(self):
        payment_method = create_payment_method(
            effective_from=timezone.now() - timedelta(days=2),
            effective_until=timezone.now() + timedelta(days=10),
        )

        updated = service.update_payment_provider_payment_method_effective_period(
            payment_method.pk,
        )

        assert updated.effective_from is None
        assert updated.effective_until is None

    def test_rejects_invalid_effective_period(self):
        payment_method = create_payment_method()
        now = timezone.now()

        with pytest.raises(ValidationError) as exc_info:
            service.update_payment_provider_payment_method_effective_period(
                payment_method.pk,
                effective_from=now,
                effective_until=now,
            )

        assert "effective_until" in exc_info.value.message_dict

    def test_rejects_future_period_for_active_method(self):
        payment_method = create_payment_method(is_active=True)

        with pytest.raises(ValidationError) as exc_info:
            service.update_payment_provider_payment_method_effective_period(
                payment_method.pk,
                effective_from=timezone.now() + timedelta(days=1),
                effective_until=timezone.now() + timedelta(days=10),
            )

        assert "effective_from" in exc_info.value.message_dict


class TestPaymentProviderPaymentMethodOperations:
    def test_updates_supported_operations(self):
        payment_method = create_payment_method()

        updated = service.update_payment_provider_payment_method_operations(
            payment_method.pk,
            supports_collections=False,
            supports_payouts=True,
            supports_refunds=False,
            supports_cross_border=True,
            supports_recurring=True,
        )

        assert updated.supports_collections is False
        assert updated.supports_payouts is True
        assert updated.supports_refunds is False
        assert updated.supports_cross_border is True
        assert updated.supports_recurring is True

    def test_preserves_unspecified_operations(self):
        payment_method = create_payment_method(
            supports_collections=True,
            supports_payouts=False,
            supports_refunds=True,
        )

        updated = service.update_payment_provider_payment_method_operations(
            payment_method.pk,
            supports_payouts=True,
        )

        assert updated.supports_collections is True
        assert updated.supports_payouts is True
        assert updated.supports_refunds is True

    def test_accepts_false_as_an_explicit_operation_update(self):
        payment_method = create_payment_method(
            supports_collections=True,
        )

        updated = service.update_payment_provider_payment_method_operations(
            payment_method.pk,
            supports_collections=False,
        )

        assert updated.supports_collections is False

    def test_updates_processing_requirements(self):
        payment_method = create_payment_method()

        updated = service.update_payment_provider_payment_method_requirements(
            payment_method.pk,
            requires_customer_action=True,
            requires_redirect=True,
            requires_authorization=True,
        )

        assert updated.requires_customer_action is True
        assert updated.requires_redirect is True
        assert updated.requires_authorization is True

    def test_preserves_unspecified_processing_requirements(self):
        payment_method = create_payment_method(
            requires_customer_action=True,
            requires_redirect=False,
            requires_authorization=False,
        )

        updated = service.update_payment_provider_payment_method_requirements(
            payment_method.pk,
            requires_authorization=True,
        )

        assert updated.requires_customer_action is True
        assert updated.requires_redirect is False
        assert updated.requires_authorization is True

    def test_accepts_false_as_explicit_requirement_update(self):
        payment_method = create_payment_method(
            requires_customer_action=True,
        )

        updated = service.update_payment_provider_payment_method_requirements(
            payment_method.pk,
            requires_customer_action=False,
        )

        assert updated.requires_customer_action is False


class TestPaymentProviderPaymentMethodDisplayOrder:
    def test_updates_display_order(self):
        payment_method = create_payment_method()

        updated = service.set_payment_provider_payment_method_display_order(
            payment_method.pk,
            display_order=25,
        )

        assert updated.display_order == 25

    def test_rejects_negative_display_order(self):
        payment_method = create_payment_method()

        with pytest.raises(ValidationError) as exc_info:
            service.set_payment_provider_payment_method_display_order(
                payment_method.pk,
                display_order=-1,
            )

        assert "display_order" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "display_order",
        [1.5, "5", None, True],
    )
    def test_rejects_non_integer_display_order(self, display_order):
        payment_method = create_payment_method()

        with pytest.raises(ValidationError) as exc_info:
            service.set_payment_provider_payment_method_display_order(
                payment_method.pk,
                display_order=display_order,
            )

        assert "display_order" in exc_info.value.message_dict


class TestPaymentProviderPaymentMethodRetrieval:
    def test_gets_payment_method_by_id(self):
        payment_method = create_payment_method()

        result = service.get_payment_provider_payment_method(
            payment_method.pk,
        )

        assert result.pk == payment_method.pk

    def test_returns_none_for_unknown_id(self):
        result = service.get_payment_provider_payment_method(
            "00000000-0000-0000-0000-000000000001",
        )

        assert result is None

    def test_gets_payment_method_by_provider_and_code(self):
        payment_method = create_payment_method(
            method_code="LOOKUP_BY_CODE",
        )

        result = service.get_payment_provider_payment_method_by_code(
            payment_method.provider_id,
            " lookup_by_code ",
        )

        assert result.pk == payment_method.pk

    def test_returns_none_for_unknown_provider_and_code(self):
        payment_method = create_payment_method()

        result = service.get_payment_provider_payment_method_by_code(
            payment_method.provider_id,
            "DOES_NOT_EXIST",
        )

        assert result is None

    def test_retrieves_active_only_when_requested(self):
        payment_method = create_payment_method(is_active=False)

        result = service.get_payment_provider_payment_method(
            payment_method.pk,
            include_inactive=False,
        )

        assert result is None

    def test_base_queryset_excludes_inactive_by_default(self):
        inactive_method = create_payment_method(is_active=False)

        queryset = service.get_payment_provider_payment_method_base_queryset()

        assert inactive_method not in queryset

    def test_base_queryset_can_include_inactive(self):
        payment_method = create_payment_method(is_active=False)

        queryset = service.get_payment_provider_payment_method_base_queryset(
            include_inactive=True,
        )

        assert payment_method in queryset


class TestPaymentProviderPaymentMethodListing:
    def test_lists_methods_for_provider(self):
        first = create_payment_method()
        second = create_payment_method(provider=first.provider)

        results = service.list_payment_provider_payment_methods_by_provider(
            first.provider_id,
            include_inactive=True,
        )

        assert set(results.values_list("pk", flat=True)) == {
            first.pk,
            second.pk,
        }

    def test_provider_listing_returns_empty_for_missing_provider_id(self):
        results = service.list_payment_provider_payment_methods_by_provider(
            None,
            include_inactive=True,
        )

        assert results.count() == 0

    def test_lists_methods_by_status(self):
        payment_method = create_payment_method(
            status=PaymentProviderPaymentMethod.PaymentMethodStatus.PENDING,
        )

        results = service.list_payment_provider_payment_methods_by_status(
            PaymentProviderPaymentMethod.PaymentMethodStatus.PENDING,
        )

        assert payment_method in results

    def test_lists_methods_by_type(self):
        payment_method = create_payment_method(
            method_type=PaymentProviderPaymentMethod.PaymentMethodType.CARD,
        )

        results = service.list_payment_provider_payment_methods_by_type(
            PaymentProviderPaymentMethod.PaymentMethodType.CARD,
            include_inactive=True,
        )

        assert payment_method in results

    def test_lists_active_methods(self):
        payment_method = create_payment_method(is_active=True)

        results = service.list_active_payment_provider_payment_methods()

        assert payment_method in results

    def test_lists_active_methods_by_provider(self):
        payment_method = create_payment_method(is_active=True)

        results = service.list_active_payment_provider_payment_methods(
            provider_id=payment_method.provider_id,
        )

        assert payment_method in results

    def test_lists_available_methods(self):
        payment_method = create_payment_method(is_active=True)

        results = service.list_available_payment_provider_payment_methods()

        assert payment_method in results

    def test_lists_available_methods_by_operation(self):
        payment_method = create_payment_method(
            is_active=True,
            supports_payouts=True,
        )

        results = service.list_available_payment_provider_payment_methods(
            operation="payouts",
        )

        assert payment_method in results

    def test_rejects_unknown_operation_for_available_methods(self):
        with pytest.raises(ValidationError) as exc_info:
            service.list_available_payment_provider_payment_methods(
                operation="unknown",
            )

        assert "operation" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "operation",
        ["collections", "payouts", "refunds", "cross_border", "recurring"],
    )
    def test_lists_methods_supporting_each_operation(self, operation):
        field_name = f"supports_{operation}"
        payment_method = create_payment_method(**{field_name: True})

        results = service.list_payment_provider_payment_methods_supporting_operation(
            operation,
        )

        assert payment_method in results

    def test_rejects_unknown_supported_operation(self):
        with pytest.raises(ValidationError) as exc_info:
            service.list_payment_provider_payment_methods_supporting_operation(
                "unknown",
            )

        assert "operation" in exc_info.value.message_dict

    def test_lists_methods_requiring_customer_action(self):
        payment_method = create_payment_method(
            requires_customer_action=True,
        )

        results = service.list_payment_provider_payment_methods_requiring_customer_action(
            include_inactive=True,
        )

        assert payment_method in results

    def test_lists_methods_requiring_redirect(self):
        payment_method = create_payment_method(
            requires_redirect=True,
        )

        results = service.list_payment_provider_payment_methods_requiring_redirect(
            include_inactive=True,
        )

        assert payment_method in results

    def test_lists_methods_requiring_authorization(self):
        payment_method = create_payment_method(
            requires_authorization=True,
        )

        results = service.list_payment_provider_payment_methods_requiring_authorization(
            include_inactive=True,
        )

        assert payment_method in results

    def test_lists_effective_methods(self):
        payment_method = create_payment_method(
            effective_from=timezone.now() - timedelta(days=1),
            effective_until=timezone.now() + timedelta(days=1),
        )

        results = service.list_effective_payment_provider_payment_methods(
            include_inactive=True,
        )

        assert payment_method in results

    def test_lists_expired_methods(self):
        payment_method = create_payment_method(
            effective_until=timezone.now() - timedelta(days=1),
        )

        results = service.list_expired_payment_provider_payment_methods()

        assert payment_method in results

    def test_lists_future_methods(self):
        payment_method = create_payment_method(
            effective_from=timezone.now() + timedelta(days=1),
        )

        results = service.list_future_payment_provider_payment_methods()

        assert payment_method in results

    def test_lists_methods_with_transaction_limits(self):
        payment_method = create_payment_method(
            minimum_transaction_amount=Decimal("5.00"),
        )

        results = service.list_payment_provider_payment_methods_with_transaction_limits()

        assert payment_method in results

    def test_lists_methods_with_complete_transaction_limits(self):
        payment_method = create_payment_method(
            minimum_transaction_amount=Decimal("5.00"),
            maximum_transaction_amount=Decimal("500.00"),
        )

        results = (
            service.list_payment_provider_payment_methods_with_complete_transaction_limits()
        )

        assert payment_method in results

    def test_lists_methods_by_settlement_delay_range(self):
        payment_method = create_payment_method(
            settlement_delay_days=3,
        )

        results = service.list_payment_provider_payment_methods_by_settlement_delay(
            minimum_days=2,
            maximum_days=5,
        )

        assert payment_method in results

    def test_rejects_negative_minimum_settlement_delay(self):
        with pytest.raises(ValidationError) as exc_info:
            service.list_payment_provider_payment_methods_by_settlement_delay(
                minimum_days=-1,
            )

        assert "minimum_days" in exc_info.value.message_dict

    def test_rejects_negative_maximum_settlement_delay(self):
        with pytest.raises(ValidationError) as exc_info:
            service.list_payment_provider_payment_methods_by_settlement_delay(
                maximum_days=-1,
            )

        assert "maximum_days" in exc_info.value.message_dict

    def test_rejects_invalid_settlement_delay_range(self):
        with pytest.raises(ValidationError) as exc_info:
            service.list_payment_provider_payment_methods_by_settlement_delay(
                minimum_days=5,
                maximum_days=2,
            )

        assert "maximum_days" in exc_info.value.message_dict

    def test_lists_display_order_for_provider(self):
        first = create_payment_method(display_order=20)
        second = create_payment_method(
            provider=first.provider,
            display_order=5,
        )

        results = list(
            service.list_payment_provider_payment_method_display_order(
                first.provider_id,
            )
        )

        assert results.index(second) < results.index(first)

    def test_display_list_orders_by_display_order(self):
        first = create_payment_method(display_order=20)
        second = create_payment_method(
            provider=first.provider,
            display_order=5,
        )

        results = list(
            service.list_payment_provider_payment_method_display_list(
                provider_id=first.provider_id,
                active_only=False,
            )
        )

        assert results.index(second) < results.index(first)


class TestPaymentProviderPaymentMethodFiltering:
    def test_filters_queryset_by_provider(self):
        first = create_payment_method()
        second = create_payment_method()

        results = service.filter_payment_provider_payment_method_queryset(
            provider_id=first.provider_id,
        )

        assert first in results
        assert second not in results

    def test_filters_queryset_by_method_code(self):
        payment_method = create_payment_method(
            method_code="FILTER_CODE",
        )

        results = service.filter_payment_provider_payment_method_queryset(
            method_code=" filter_code ",
        )

        assert payment_method in results

    def test_filters_queryset_by_method_name(self):
        payment_method = create_payment_method(
            method_name="Special Mobile Wallet",
        )

        results = service.filter_payment_provider_payment_method_queryset(
            method_name="mobile",
        )

        assert payment_method in results

    def test_filters_queryset_by_boolean_fields(self):
        payment_method = create_payment_method(
            supports_payouts=True,
            requires_redirect=True,
        )

        results = service.filter_payment_provider_payment_method_queryset(
            supports_payouts=True,
            requires_redirect=True,
        )

        assert payment_method in results

    def test_filters_queryset_by_effective_timestamp(self):
        now = timezone.now()
        effective_method = create_payment_method(
            effective_from=now - timedelta(days=1),
            effective_until=now + timedelta(days=1),
        )
        future_method = create_payment_method(
            effective_from=now + timedelta(days=2),
        )

        results = service.filter_payment_provider_payment_method_queryset(
            effective_at=now,
        )

        assert effective_method in results
        assert future_method not in results

    def test_filters_queryset_by_settlement_delay(self):
        payment_method = create_payment_method(
            settlement_delay_days=4,
        )

        results = service.filter_payment_provider_payment_method_queryset(
            minimum_settlement_delay=3,
            maximum_settlement_delay=5,
        )

        assert payment_method in results

    def test_accepts_explicit_queryset(self):
        payment_method = create_payment_method()
        queryset = PaymentProviderPaymentMethod.objects.filter(
            pk=payment_method.pk,
        )

        results = service.filter_payment_provider_payment_method_queryset(
            queryset,
            method_code=payment_method.method_code,
        )

        assert list(results) == [payment_method]


class TestPaymentProviderPaymentMethodSearch:
    def test_searches_method_code(self):
        payment_method = create_payment_method(
            method_code="UNIQUE_SEARCH_CODE",
        )

        results = service.search_payment_provider_payment_methods(
            "UNIQUE_SEARCH_CODE",
            include_inactive=True,
        )

        assert payment_method in results

    def test_searches_method_name(self):
        payment_method = create_payment_method(
            method_name="Unique Search Wallet",
        )

        results = service.search_payment_provider_payment_methods(
            "Unique Search Wallet",
            include_inactive=True,
        )

        assert payment_method in results

    def test_searches_description(self):
        payment_method = create_payment_method(
            description="Specialized instant settlement service",
        )

        results = service.search_payment_provider_payment_methods(
            "instant settlement",
            include_inactive=True,
        )

        assert payment_method in results

    def test_empty_search_returns_no_results(self):
        results = service.search_payment_provider_payment_methods(
            "   ",
            include_inactive=True,
        )

        assert results.count() == 0

    def test_search_can_be_scoped_to_provider(self):
        first = create_payment_method(
            method_name="Provider Scoped Search",
        )
        second = create_payment_method(
            method_name="Provider Scoped Search",
        )

        results = service.search_payment_provider_payment_methods(
            "Provider Scoped Search",
            provider_id=first.provider_id,
            include_inactive=True,
        )

        assert first in results
        assert second not in results


class TestPaymentProviderPaymentMethodCounts:
    def test_counts_all_payment_methods(self):
        payment_method = create_payment_method()

        result = service.count_payment_provider_payment_methods(
            include_inactive=True,
        )

        assert result >= 1
        assert PaymentProviderPaymentMethod.objects.filter(
            pk=payment_method.pk,
        ).exists()

    def test_counts_methods_for_provider(self):
        first = create_payment_method()
        second = create_payment_method(provider=first.provider)
        create_payment_method()

        result = service.count_payment_provider_payment_methods(
            provider_id=first.provider_id,
            include_inactive=True,
        )

        assert result == 2

    def test_counts_active_methods_only_when_requested(self):
        active_method = create_payment_method(is_active=True)
        create_payment_method(
            provider=active_method.provider,
            is_active=False,
        )

        result = service.count_payment_provider_payment_methods(
            provider_id=active_method.provider_id,
            include_inactive=False,
        )

        assert result == 1

    def test_counts_methods_by_status(self):
        first = create_payment_method(
            status=PaymentProviderPaymentMethod.PaymentMethodStatus.PENDING,
        )
        second = create_payment_method(
            provider=first.provider,
            status=PaymentProviderPaymentMethod.PaymentMethodStatus.SUSPENDED,
        )

        results = {
            item["status"]: item["count"]
            for item in service.count_payment_provider_payment_methods_by_status(
                provider_id=first.provider_id,
            )
        }

        assert results[
            PaymentProviderPaymentMethod.PaymentMethodStatus.PENDING
        ] == 1
        assert results[
            PaymentProviderPaymentMethod.PaymentMethodStatus.SUSPENDED
        ] == 1

    def test_counts_methods_by_type(self):
        first = create_payment_method(
            method_type=PaymentProviderPaymentMethod.PaymentMethodType.CARD,
        )
        second = create_payment_method(
            provider=first.provider,
            method_type=PaymentProviderPaymentMethod.PaymentMethodType.WALLET,
        )

        results = {
            item["method_type"]: item["count"]
            for item in service.count_payment_provider_payment_methods_by_type(
                provider_id=first.provider_id,
            )
        }

        assert results[
            PaymentProviderPaymentMethod.PaymentMethodType.CARD
        ] == 1
        assert results[
            PaymentProviderPaymentMethod.PaymentMethodType.WALLET
        ] == 1


class TestPaymentProviderPaymentMethodAvailabilityAndExistence:
    def test_exists_returns_true_for_existing_code(self):
        payment_method = create_payment_method()

        result = service.payment_provider_payment_method_exists(
            provider_id=payment_method.provider_id,
            method_code=payment_method.method_code.lower(),
        )

        assert result is True

    def test_exists_returns_false_for_unknown_code(self):
        payment_method = create_payment_method()

        result = service.payment_provider_payment_method_exists(
            provider_id=payment_method.provider_id,
            method_code="UNKNOWN_METHOD",
        )

        assert result is False

    def test_exists_can_exclude_inactive_methods(self):
        payment_method = create_payment_method(is_active=False)

        result = service.payment_provider_payment_method_exists(
            provider_id=payment_method.provider_id,
            method_code=payment_method.method_code,
            include_inactive=False,
        )

        assert result is False

    def test_available_check_returns_true_for_available_method(self):
        payment_method = create_payment_method(is_active=True)

        result = service.is_payment_provider_payment_method_available(
            provider_id=payment_method.provider_id,
            method_code=payment_method.method_code,
        )

        assert result is True

    def test_available_check_returns_false_for_inactive_method(self):
        payment_method = create_payment_method(is_active=False)

        result = service.is_payment_provider_payment_method_available(
            provider_id=payment_method.provider_id,
            method_code=payment_method.method_code,
        )

        assert result is False

    def test_available_check_can_require_specific_operation(self):
        payment_method = create_payment_method(
            is_active=True,
            supports_payouts=True,
        )

        result = service.is_payment_provider_payment_method_available(
            provider_id=payment_method.provider_id,
            method_code=payment_method.method_code,
            operation="payouts",
        )

        assert result is True

    def test_available_check_returns_false_for_unsupported_operation(self):
        payment_method = create_payment_method(
            is_active=True,
            supports_payouts=False,
        )

        result = service.is_payment_provider_payment_method_available(
            provider_id=payment_method.provider_id,
            method_code=payment_method.method_code,
            operation="payouts",
        )

        assert result is False

    def test_available_check_rejects_unknown_operation(self):
        payment_method = create_payment_method(is_active=True)

        with pytest.raises(ValidationError) as exc_info:
            service.is_payment_provider_payment_method_available(
                provider_id=payment_method.provider_id,
                method_code=payment_method.method_code,
                operation="unknown",
            )

        assert "operation" in exc_info.value.message_dict


class TestPaymentProviderPaymentMethodDistinctValues:
    def test_returns_distinct_method_codes(self):
        first = create_payment_method(method_code="CARD_A")
        create_payment_method(
            provider=first.provider,
            method_code="CARD_B",
        )

        codes = list(
            service.get_payment_provider_payment_method_codes(
                provider_id=first.provider_id,
                include_inactive=True,
            )
        )

        assert codes == ["CARD_A", "CARD_B"]

    def test_returns_distinct_method_types(self):
        first = create_payment_method(
            method_type=PaymentProviderPaymentMethod.PaymentMethodType.CARD,
        )
        create_payment_method(
            provider=first.provider,
            method_type=PaymentProviderPaymentMethod.PaymentMethodType.CARD,
            method_code="ANOTHER_CARD",
        )
        create_payment_method(
            provider=first.provider,
            method_type=PaymentProviderPaymentMethod.PaymentMethodType.WALLET,
        )

        types = list(
            service.get_payment_provider_payment_method_types(
                provider_id=first.provider_id,
                include_inactive=True,
            )
        )

        assert types == [
            PaymentProviderPaymentMethod.PaymentMethodType.CARD,
            PaymentProviderPaymentMethod.PaymentMethodType.WALLET,
        ]


class TestPaymentProviderPaymentMethodMetadataRetrieval:
    def test_returns_metadata_record(self):
        payment_method = create_payment_method(
            metadata={"provider_key": "value"},
        )

        result = service.get_payment_provider_payment_method_metadata(
            payment_method.pk,
        )

        assert result["id"] == payment_method.pk
        assert result["provider_id"] == payment_method.provider_id
        assert result["method_code"] == payment_method.method_code
        assert result["metadata"] == {"provider_key": "value"}

    def test_returns_none_for_unknown_payment_method(self):
        result = service.get_payment_provider_payment_method_metadata(
            "00000000-0000-0000-0000-000000000001",
        )

        assert result is None

    def test_returns_none_for_empty_payment_method_id(self):
        result = service.get_payment_provider_payment_method_metadata(None)

        assert result is None


class TestPaymentProviderPaymentMethodAggregateCounts:
    def test_returns_operation_counts(self):
        payment_method = create_payment_method(
            supports_collections=True,
            supports_payouts=True,
            supports_refunds=False,
            supports_cross_border=True,
            supports_recurring=False,
        )

        result = service.get_payment_provider_payment_method_operation_counts(
            provider_id=payment_method.provider_id,
        )

        assert result == {
            "collections": 1,
            "payouts": 1,
            "refunds": 0,
            "cross_border": 1,
            "recurring": 0,
        }

    def test_returns_requirement_counts(self):
        payment_method = create_payment_method(
            requires_customer_action=True,
            requires_redirect=False,
            requires_authorization=True,
        )

        result = service.get_payment_provider_payment_method_requirement_counts(
            provider_id=payment_method.provider_id,
        )

        assert result == {
            "customer_action": 1,
            "redirect": 0,
            "authorization": 1,
        }


class TestPaymentProviderPaymentMethodServiceTransactions:
    def test_failed_update_does_not_persist_invalid_changes(self):
        payment_method = create_payment_method(
            method_name="Original Name",
        )

        with pytest.raises(ValidationError):
            service.update_payment_provider_payment_method(
                payment_method.pk,
                method_name="",
            )

        payment_method.refresh_from_db()
        assert payment_method.method_name == "Original Name"

    def test_failed_metadata_update_does_not_change_existing_metadata(self):
        payment_method = create_payment_method(
            metadata={"original": True},
        )

        with pytest.raises(ValidationError):
            service.update_payment_provider_payment_method_metadata(
                payment_method.pk,
                metadata="invalid",
            )

        payment_method.refresh_from_db()
        assert payment_method.metadata == {"original": True}

    def test_failed_activation_does_not_activate_method(self):
        payment_method = create_payment_method(is_active=False)
        provider = payment_method.provider
        provider.is_active = False
        provider.save()

        with pytest.raises(ValidationError):
            service.activate_payment_provider_payment_method(
                payment_method.pk,
            )

        payment_method.refresh_from_db()
        assert payment_method.is_active is False
        assert payment_method.status != (
            PaymentProviderPaymentMethod.PaymentMethodStatus.ACTIVE
        )