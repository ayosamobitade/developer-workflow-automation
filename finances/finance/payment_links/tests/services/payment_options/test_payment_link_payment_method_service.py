from __future__ import annotations

from decimal import Decimal
from unittest.mock import patch
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_links.models.payment_options.payment_link_payment_method import (
    PaymentLinkPaymentMethod,
)
from core.finance.payment_links.models.payment_options.payment_link_provider import (
    PaymentLinkProvider,
)
from core.finance.payment_links.services.payment_options.payment_link_payment_method_service import (
    PaymentLinkPaymentMethodService,
)
from core.finance.payment_links.tests.factories.payment_options.payment_link_payment_method_factory import (
    PaymentLinkFactory,
    PaymentLinkPaymentMethodFactory,
    PaymentLinkProviderFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def payment_link():
    return PaymentLinkFactory()


@pytest.fixture
def provider():
    return PaymentLinkProviderFactory(
        status=PaymentLinkProvider.Status.ACTIVE,
        environment=PaymentLinkProvider.Environment.BOTH,
        supported_payment_methods=["card", "bank-transfer"],
        supported_currencies=["NGN", "USD"],
        supported_countries=["NG"],
    )


@pytest.fixture
def payment_method(payment_link, provider):
    return PaymentLinkPaymentMethodFactory(
        payment_link=payment_link,
        provider=provider,
        method_code="card",
        name="Card Payment",
        status=PaymentLinkPaymentMethod.Status.ACTIVE,
    )


class TestPaymentLinkPaymentMethodServiceRetrieval:
    def test_get_by_id_returns_payment_method(self, payment_method):
        result = PaymentLinkPaymentMethodService.get_by_id(payment_method.pk)

        assert result.pk == payment_method.pk

    def test_get_by_id_returns_none_for_missing_id(self):
        assert PaymentLinkPaymentMethodService.get_by_id(uuid4()) is None

    def test_get_by_id_or_raise_returns_payment_method(self, payment_method):
        result = PaymentLinkPaymentMethodService.get_by_id_or_raise(
            payment_method.pk,
        )

        assert result.pk == payment_method.pk

    def test_get_by_id_or_raise_raises_for_missing_id(self):
        with pytest.raises(PaymentLinkPaymentMethod.DoesNotExist):
            PaymentLinkPaymentMethodService.get_by_id_or_raise(uuid4())

    def test_list_returns_matching_methods(self, payment_link, provider):
        first = PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            method_code="card",
        )
        PaymentLinkPaymentMethodFactory(
            payment_link=PaymentLinkFactory(),
            provider=provider,
            method_code="bank-transfer",
        )

        result = PaymentLinkPaymentMethodService.list(
            payment_link_id=payment_link.pk,
        )

        assert list(result) == [first]

    def test_list_active_excludes_inactive_methods(
        self,
        payment_link,
        provider,
    ):
        active = PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            method_code="card",
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
        )
        inactive = PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            method_code="bank-transfer",
            status=PaymentLinkPaymentMethod.Status.INACTIVE,
        )

        result = PaymentLinkPaymentMethodService.list_active(
            payment_link_id=payment_link.pk,
        )

        assert active in result
        assert inactive not in result

    def test_list_active_excludes_methods_with_inactive_provider(
        self,
        payment_link,
    ):
        inactive_provider = PaymentLinkProviderFactory(
            status=PaymentLinkProvider.Status.INACTIVE,
        )
        method = PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=inactive_provider,
            method_code="card",
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
        )

        result = PaymentLinkPaymentMethodService.list_active(
            payment_link_id=payment_link.pk,
        )

        assert method not in result

    def test_list_available_filters_by_amount_and_environment(
        self,
        payment_link,
        provider,
    ):
        matching = PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            method_code="card",
            environment=PaymentLinkPaymentMethod.Environment.BOTH,
            minimum_amount=Decimal("100.00"),
            maximum_amount=Decimal("5000.00"),
        )
        too_low = PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            method_code="bank-transfer",
            environment=PaymentLinkPaymentMethod.Environment.BOTH,
            minimum_amount=Decimal("200.00"),
        )

        result = PaymentLinkPaymentMethodService.list_available(
            payment_link_id=payment_link.pk,
            environment=PaymentLinkPaymentMethod.Environment.PRODUCTION,
            amount=Decimal("150.00"),
        )

        assert matching in result
        assert too_low not in result

    def test_list_available_filters_by_payment_link_currency(
        self,
        payment_link,
        provider,
    ):
        payment_link.currency = "NGN"
        payment_link.save(update_fields=["currency"])

        method = PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            method_code="card",
        )

        result = PaymentLinkPaymentMethodService.list_available(
            payment_link_id=payment_link.pk,
            currency="NGN",
        )

        assert method in result

    def test_get_default_returns_active_default(self, payment_link, provider):
        method = PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            is_default=True,
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
        )

        assert (
            PaymentLinkPaymentMethodService.get_default(payment_link.pk)
            == method
        )

    def test_get_default_can_include_inactive_default(
        self,
        payment_link,
        provider,
    ):
        method = PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            is_default=True,
            status=PaymentLinkPaymentMethod.Status.INACTIVE,
        )

        assert (
            PaymentLinkPaymentMethodService.get_default(
                payment_link.pk,
                active_only=False,
            )
            == method
        )

    def test_get_default_returns_none_when_no_default_exists(self, payment_link):
        assert PaymentLinkPaymentMethodService.get_default(payment_link.pk) is None

    def test_list_featured_returns_featured_methods(
        self,
        payment_link,
        provider,
    ):
        featured = PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            is_featured=True,
        )
        PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            method_code="bank-transfer",
            is_featured=False,
        )

        result = PaymentLinkPaymentMethodService.list_featured(payment_link.pk)

        assert list(result) == [featured]

    def test_list_by_provider_filters_by_status(
        self,
        payment_link,
        provider,
    ):
        active = PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            method_code="card",
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
        )
        PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            method_code="bank-transfer",
            status=PaymentLinkPaymentMethod.Status.INACTIVE,
        )

        result = PaymentLinkPaymentMethodService.list_by_provider(
            provider.pk,
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
        )

        assert list(result) == [active]

    def test_list_requiring_customer_action(self, payment_link, provider):
        requiring_action = PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            requires_customer_action=True,
        )
        PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            method_code="bank-transfer",
            requires_customer_action=False,
        )

        result = PaymentLinkPaymentMethodService.list_requiring_customer_action(
            payment_link_id=payment_link.pk,
        )

        assert list(result) == [requiring_action]

    def test_list_recurring_returns_recurring_methods(self, payment_link, provider):
        recurring = PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            supports_recurring=True,
        )
        PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            method_code="bank-transfer",
            supports_recurring=False,
        )

        result = PaymentLinkPaymentMethodService.list_recurring(
            payment_link_id=payment_link.pk,
        )

        assert list(result) == [recurring]

    def test_list_refundable_returns_refundable_methods(self, payment_link, provider):
        refundable = PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            supports_refunds=True,
        )
        PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            method_code="bank-transfer",
            supports_refunds=False,
        )

        result = PaymentLinkPaymentMethodService.list_refundable(
            payment_link_id=payment_link.pk,
        )

        assert list(result) == [refundable]

    def test_get_checkout_choices_excludes_configuration_and_metadata(
        self,
        payment_link,
        provider,
    ):
        PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            configuration={"checkout_option": "redirect"},
            metadata={"internal_reference": "private-value"},
        )

        choices = PaymentLinkPaymentMethodService.get_checkout_choices(
            payment_link.pk,
        )

        assert len(choices) == 1
        assert "configuration" not in choices[0]
        assert "metadata" not in choices[0]
        assert "provider__name" in choices[0]

    def test_count_supports_payment_link_and_status_filters(
        self,
        payment_link,
        provider,
    ):
        PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            method_code="card",
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
        )
        PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            method_code="bank-transfer",
            status=PaymentLinkPaymentMethod.Status.INACTIVE,
        )

        result = PaymentLinkPaymentMethodService.count(
            payment_link_id=payment_link.pk,
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
        )

        assert result == 1

    def test_exists_returns_true_for_configured_method(self, payment_method):
        assert PaymentLinkPaymentMethodService.exists(
            payment_link_id=payment_method.payment_link_id,
            provider_id=payment_method.provider_id,
            method_code=payment_method.method_code,
        )

    def test_exists_returns_false_for_unconfigured_method(self, payment_method):
        assert not PaymentLinkPaymentMethodService.exists(
            payment_link_id=payment_method.payment_link_id,
            provider_id=payment_method.provider_id,
            method_code="bank-transfer",
        )

    def test_exists_can_exclude_current_record(self, payment_method):
        assert not PaymentLinkPaymentMethodService.exists(
            payment_link_id=payment_method.payment_link_id,
            provider_id=payment_method.provider_id,
            method_code=payment_method.method_code,
            exclude_id=payment_method.pk,
        )


class TestPaymentLinkPaymentMethodServiceCreation:
    def test_create_persists_payment_method(self, payment_link, provider):
        method = PaymentLinkPaymentMethodService.create(
            payment_link_id=payment_link.pk,
            provider_id=provider.pk,
            method_code="card",
            name="Card Payment",
            display_name="Pay by card",
        )

        assert method.pk is not None
        assert method.payment_link_id == payment_link.pk
        assert method.provider_id == provider.pk
        assert method.method_code == "card"
        assert method.name == "Card Payment"
        assert method.display_name == "Pay by card"
        assert PaymentLinkPaymentMethod.objects.filter(pk=method.pk).exists()

    def test_create_sets_activation_timestamp_for_active_method(
        self,
        payment_link,
        provider,
    ):
        before = timezone.now()

        method = PaymentLinkPaymentMethodService.create(
            payment_link_id=payment_link.pk,
            provider_id=provider.pk,
            method_code="card",
            name="Card Payment",
        )

        assert method.activated_at is not None
        assert method.activated_at >= before

    def test_create_preserves_supplied_activation_timestamp(
        self,
        payment_link,
        provider,
    ):
        activation_time = timezone.now()

        method = PaymentLinkPaymentMethodService.create(
            payment_link_id=payment_link.pk,
            provider_id=provider.pk,
            method_code="card",
            name="Card Payment",
            activated_at=activation_time,
        )

        assert method.activated_at == activation_time

    def test_create_can_create_inactive_method(self, payment_link, provider):
        method = PaymentLinkPaymentMethodService.create(
            payment_link_id=payment_link.pk,
            provider_id=provider.pk,
            method_code="card",
            name="Card Payment",
            status=PaymentLinkPaymentMethod.Status.INACTIVE,
        )

        assert method.status == PaymentLinkPaymentMethod.Status.INACTIVE
        assert method.activated_at is None

    def test_create_rejects_unsupported_status(self, payment_link, provider):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentMethodService.create(
                payment_link_id=payment_link.pk,
                provider_id=provider.pk,
                method_code="card",
                name="Card Payment",
                status="unknown",
            )

        assert "status" in exc_info.value.message_dict

    def test_create_rejects_default_inactive_method(self, payment_link, provider):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentMethodService.create(
                payment_link_id=payment_link.pk,
                provider_id=provider.pk,
                method_code="card",
                name="Card Payment",
                status=PaymentLinkPaymentMethod.Status.INACTIVE,
                is_default=True,
            )

        assert "is_default" in exc_info.value.message_dict

    def test_create_sets_default_method(self, payment_link, provider):
        method = PaymentLinkPaymentMethodService.create(
            payment_link_id=payment_link.pk,
            provider_id=provider.pk,
            method_code="card",
            name="Card Payment",
            is_default=True,
        )

        assert method.is_default is True

    def test_create_replaces_existing_active_default(
        self,
        payment_link,
        provider,
    ):
        previous_default = PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            method_code="card",
            is_default=True,
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
        )

        new_default = PaymentLinkPaymentMethodService.create(
            payment_link_id=payment_link.pk,
            provider_id=provider.pk,
            method_code="bank-transfer",
            name="Bank Transfer",
            is_default=True,
        )

        previous_default.refresh_from_db()
        assert previous_default.is_default is False
        assert new_default.is_default is True

    def test_create_rolls_back_default_change_when_validation_fails(
        self,
        payment_link,
        provider,
    ):
        previous_default = PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            method_code="card",
            is_default=True,
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
        )

        with pytest.raises(ValidationError):
            PaymentLinkPaymentMethodService.create(
                payment_link_id=payment_link.pk,
                provider_id=provider.pk,
                method_code="INVALID CODE",
                name="Invalid Method",
                is_default=True,
            )

        previous_default.refresh_from_db()
        assert previous_default.is_default is True

    def test_create_rejects_missing_payment_link(self, provider):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentMethodService.create(
                payment_link_id=uuid4(),
                provider_id=provider.pk,
                method_code="card",
                name="Card Payment",
            )

        assert "payment_link" in exc_info.value.message_dict

    def test_create_rejects_missing_provider(self, payment_link):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentMethodService.create(
                payment_link_id=payment_link.pk,
                provider_id=uuid4(),
                method_code="card",
                name="Card Payment",
            )

        assert "provider" in exc_info.value.message_dict

    def test_create_rejects_provider_that_does_not_support_method(
        self,
        payment_link,
    ):
        unsupported_provider = PaymentLinkProviderFactory(
            supported_payment_methods=["bank-transfer"],
        )

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentMethodService.create(
                payment_link_id=payment_link.pk,
                provider_id=unsupported_provider.pk,
                method_code="card",
                name="Card Payment",
            )

        assert "method_code" in exc_info.value.message_dict

    def test_create_rejects_invalid_amount_range(self, payment_link, provider):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentMethodService.create(
                payment_link_id=payment_link.pk,
                provider_id=provider.pk,
                method_code="card",
                name="Card Payment",
                minimum_amount=Decimal("500.00"),
                maximum_amount=Decimal("100.00"),
            )

        assert "maximum_amount" in exc_info.value.message_dict


class TestPaymentLinkPaymentMethodServiceUpdate:
    def test_update_changes_allowed_fields(self, payment_method):
        updated = PaymentLinkPaymentMethodService.update(
            payment_method.pk,
            name="Updated Card",
            display_name="Pay securely by card",
            description="Updated description",
            priority=10,
            is_featured=True,
            supports_refunds=True,
            supports_recurring=True,
            configuration={"redirect": True},
            metadata={"source": "admin"},
        )

        assert updated.name == "Updated Card"
        assert updated.display_name == "Pay securely by card"
        assert updated.description == "Updated description"
        assert updated.priority == 10
        assert updated.is_featured is True
        assert updated.supports_refunds is True
        assert updated.supports_recurring is True
        assert updated.configuration == {"redirect": True}
        assert updated.metadata == {"source": "admin"}

    def test_update_returns_unchanged_method_when_no_attributes_given(
        self,
        payment_method,
    ):
        result = PaymentLinkPaymentMethodService.update(payment_method.pk)

        assert result.pk == payment_method.pk

    @pytest.mark.parametrize(
        "field,value",
        [
            ("payment_link", uuid4()),
            ("payment_link_id", uuid4()),
            ("provider", uuid4()),
            ("provider_id", uuid4()),
            ("status", PaymentLinkPaymentMethod.Status.INACTIVE),
            ("is_default", True),
            ("activated_at", timezone.now()),
            ("deactivated_at", timezone.now()),
            ("created_at", timezone.now()),
            ("updated_at", timezone.now()),
            ("id", uuid4()),
        ],
    )
    def test_update_rejects_managed_fields(self, payment_method, field, value):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentMethodService.update(
                payment_method.pk,
                **{field: value},
            )

        assert field in exc_info.value.message_dict

    def test_update_rejects_invalid_method_code(self, payment_method):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentMethodService.update(
                payment_method.pk,
                method_code="Invalid Code",
            )

        assert "method_code" in exc_info.value.message_dict

    def test_update_rejects_invalid_amount_range(self, payment_method):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentMethodService.update(
                payment_method.pk,
                minimum_amount=Decimal("900.00"),
                maximum_amount=Decimal("100.00"),
            )

        assert "maximum_amount" in exc_info.value.message_dict

    def test_update_rejects_non_dictionary_configuration(self, payment_method):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentMethodService.update(
                payment_method.pk,
                configuration=["not", "a", "dictionary"],
            )

        assert "configuration" in exc_info.value.message_dict

    def test_update_rejects_non_dictionary_metadata(self, payment_method):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentMethodService.update(
                payment_method.pk,
                metadata=["not", "a", "dictionary"],
            )

        assert "metadata" in exc_info.value.message_dict

    def test_update_does_not_persist_invalid_changes(self, payment_method):
        original_name = payment_method.name

        with pytest.raises(ValidationError):
            PaymentLinkPaymentMethodService.update(
                payment_method.pk,
                name="Changed Name",
                method_code="Invalid Code",
            )

        payment_method.refresh_from_db()
        assert payment_method.name == original_name


class TestPaymentLinkPaymentMethodServiceDefaultManagement:
    def test_set_default_marks_method_as_default(
        self,
        payment_link,
        provider,
    ):
        method = PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            is_default=False,
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
        )

        result = PaymentLinkPaymentMethodService.set_default(method.pk)

        assert result.is_default is True

    def test_set_default_unsets_previous_default(
        self,
        payment_link,
        provider,
    ):
        previous = PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            method_code="card",
            is_default=True,
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
        )
        new_method = PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            method_code="bank-transfer",
            is_default=False,
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
        )

        PaymentLinkPaymentMethodService.set_default(new_method.pk)

        previous.refresh_from_db()
        new_method.refresh_from_db()

        assert previous.is_default is False
        assert new_method.is_default is True

    def test_set_default_rejects_inactive_method(
        self,
        payment_link,
        provider,
    ):
        method = PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            status=PaymentLinkPaymentMethod.Status.INACTIVE,
        )

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentMethodService.set_default(method.pk)

        assert "status" in exc_info.value.message_dict

    def test_set_default_rejects_method_with_inactive_provider(
        self,
        payment_link,
    ):
        inactive_provider = PaymentLinkProviderFactory(
            status=PaymentLinkProvider.Status.INACTIVE,
        )
        method = PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=inactive_provider,
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
        )

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentMethodService.set_default(method.pk)

        assert "provider" in exc_info.value.message_dict

    def test_clear_default_removes_default_designation(
        self,
        payment_link,
        provider,
    ):
        PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            is_default=True,
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
        )

        changed_count = PaymentLinkPaymentMethodService.clear_default(
            payment_link.pk,
        )

        assert changed_count == 1
        assert not PaymentLinkPaymentMethod.objects.filter(
            payment_link=payment_link,
            is_default=True,
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
        ).exists()

    def test_clear_default_returns_zero_when_no_default_exists(self, payment_link):
        assert (
            PaymentLinkPaymentMethodService.clear_default(payment_link.pk)
            == 0
        )


class TestPaymentLinkPaymentMethodServiceStatusTransitions:
    def test_activate_sets_active_status_and_activation_timestamp(
        self,
        payment_link,
        provider,
    ):
        method = PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            status=PaymentLinkPaymentMethod.Status.INACTIVE,
            activated_at=None,
        )

        before = timezone.now()
        result = PaymentLinkPaymentMethodService.activate(method.pk)

        assert result.status == PaymentLinkPaymentMethod.Status.ACTIVE
        assert result.activated_at is not None
        assert result.activated_at >= before
        assert result.deactivated_at is None

    def test_activate_clears_previous_deactivation_timestamp(
        self,
        payment_method,
    ):
        payment_method.deactivated_at = timezone.now()
        payment_method.status = PaymentLinkPaymentMethod.Status.INACTIVE
        payment_method.save(update_fields=["deactivated_at", "status"])

        result = PaymentLinkPaymentMethodService.activate(payment_method.pk)

        assert result.deactivated_at is None
        assert result.status == PaymentLinkPaymentMethod.Status.ACTIVE

    def test_activate_rejects_inactive_provider(self, payment_method):
        PaymentLinkProvider.objects.filter(pk=payment_method.provider_id).update(
            status=PaymentLinkProvider.Status.INACTIVE,
        )

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkPaymentMethodService.activate(payment_method.pk)

        assert "provider" in exc_info.value.message_dict

    def test_deactivate_changes_status_and_removes_default(
        self,
        payment_link,
        provider,
    ):
        method = PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            is_default=True,
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
        )

        result = PaymentLinkPaymentMethodService.deactivate(method.pk)

        assert result.status == PaymentLinkPaymentMethod.Status.INACTIVE
        assert result.is_default is False
        assert result.deactivated_at is not None

    def test_put_into_maintenance_changes_status_and_removes_default(
        self,
        payment_link,
        provider,
    ):
        method = PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            is_default=True,
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
        )

        result = PaymentLinkPaymentMethodService.put_into_maintenance(method.pk)

        assert result.status == PaymentLinkPaymentMethod.Status.MAINTENANCE
        assert result.is_default is False
        assert result.deactivated_at is not None

    def test_deprecate_changes_status_and_removes_default(
        self,
        payment_link,
        provider,
    ):
        method = PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            is_default=True,
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
        )

        result = PaymentLinkPaymentMethodService.deprecate(method.pk)

        assert result.status == PaymentLinkPaymentMethod.Status.DEPRECATED
        assert result.is_default is False
        assert result.deactivated_at is not None

    def test_status_transition_rejects_missing_method(self):
        with pytest.raises(PaymentLinkPaymentMethod.DoesNotExist):
            PaymentLinkPaymentMethodService.deactivate(uuid4())

    def test_status_transition_preserves_activation_timestamp(
        self,
        payment_method,
    ):
        original_activation = payment_method.activated_at

        result = PaymentLinkPaymentMethodService.deactivate(payment_method.pk)

        assert result.activated_at == original_activation


class TestPaymentLinkPaymentMethodServiceDeletion:
    def test_delete_removes_payment_method(self, payment_method):
        payment_method_id = payment_method.pk

        PaymentLinkPaymentMethodService.delete(payment_method_id)

        assert not PaymentLinkPaymentMethod.objects.filter(
            pk=payment_method_id,
        ).exists()

    def test_delete_raises_for_missing_method(self):
        with pytest.raises(PaymentLinkPaymentMethod.DoesNotExist):
            PaymentLinkPaymentMethodService.delete(uuid4())


class TestPaymentLinkPaymentMethodServiceTransactions:
    def test_create_is_atomic_when_save_fails(
        self,
        payment_link,
        provider,
    ):
        with patch.object(
            PaymentLinkPaymentMethod,
            "save",
            side_effect=RuntimeError("Database write failed"),
        ):
            with pytest.raises(RuntimeError):
                PaymentLinkPaymentMethodService.create(
                    payment_link_id=payment_link.pk,
                    provider_id=provider.pk,
                    method_code="card",
                    name="Card Payment",
                )

        assert not PaymentLinkPaymentMethod.objects.filter(
            payment_link=payment_link,
            provider=provider,
            method_code="card",
        ).exists()

    def test_update_is_atomic_when_validation_fails(self, payment_method):
        original_name = payment_method.name

        with pytest.raises(ValidationError):
            PaymentLinkPaymentMethodService.update(
                payment_method.pk,
                name="Updated Name",
                method_code="Invalid Code",
            )

        payment_method.refresh_from_db()
        assert payment_method.name == original_name

    def test_default_replacement_keeps_one_active_default(
        self,
        payment_link,
        provider,
    ):
        first = PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            method_code="card",
            is_default=True,
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
        )
        second = PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            provider=provider,
            method_code="bank-transfer",
            is_default=False,
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
        )

        PaymentLinkPaymentMethodService.set_default(second.pk)

        assert PaymentLinkPaymentMethod.objects.filter(
            payment_link=payment_link,
            is_default=True,
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
        ).count() == 1

        first.refresh_from_db()
        second.refresh_from_db()
        assert first.is_default is False
        assert second.is_default is True