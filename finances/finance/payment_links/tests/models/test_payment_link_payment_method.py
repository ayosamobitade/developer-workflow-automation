Pythonfrom datetime import timedelta
from decimal import Decimal
from uuid import UUID

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_links.models.payment_options.payment_link_payment_method import (
    PaymentLinkPaymentMethod,
)
from core.finance.payment_links.tests.factories.payment_options.payment_link_payment_method_factory import (
    PaymentLinkPaymentMethodFactory,
    PaymentLinkProviderFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentLinkPaymentMethodFactory:
    def test_factory_creates_valid_payment_method(self):
        payment_method = PaymentLinkPaymentMethodFactory()

        assert isinstance(payment_method, PaymentLinkPaymentMethod)
        assert payment_method.pk is not None
        assert payment_method.payment_link_id is not None
        assert payment_method.provider_id is not None
        assert payment_method.method_code == "card"
        assert payment_method.status == PaymentLinkPaymentMethod.Status.ACTIVE

    def test_factory_creates_persisted_related_objects(self):
        payment_method = PaymentLinkPaymentMethodFactory()

        assert payment_method.payment_link.pk is not None
        assert payment_method.provider.pk is not None

    def test_factory_supports_overriding_fields(self):
        payment_method = PaymentLinkPaymentMethodFactory(
            method_code="bank-transfer",
            name="Bank Transfer",
            display_name="Pay by Bank Transfer",
            priority=20,
            is_featured=True,
            requires_customer_action=True,
        )

        assert payment_method.method_code == "bank-transfer"
        assert payment_method.name == "Bank Transfer"
        assert payment_method.display_name == "Pay by Bank Transfer"
        assert payment_method.priority == 20
        assert payment_method.is_featured is True
        assert payment_method.requires_customer_action is True


class TestPaymentLinkPaymentMethodCreation:
    def test_creates_payment_method_with_uuid_primary_key(self):
        payment_method = PaymentLinkPaymentMethodFactory()

        assert isinstance(payment_method.pk, UUID)

    def test_uses_expected_database_table(self):
        assert (
            PaymentLinkPaymentMethod._meta.db_table
            == "finance_payment_link_payment_methods"
        )

    def test_uses_expected_default_ordering(self):
        assert PaymentLinkPaymentMethod._meta.ordering == ["priority", "name"]

    def test_sets_timestamp_fields_on_creation(self):
        payment_method = PaymentLinkPaymentMethodFactory()

        assert payment_method.created_at is not None
        assert payment_method.updated_at is not None

    def test_defaults_are_applied(self):
        payment_method = PaymentLinkPaymentMethodFactory(
            is_default=False,
            is_featured=False,
            requires_customer_action=False,
            supports_refunds=False,
            supports_recurring=False,
            minimum_amount=None,
            maximum_amount=None,
            configuration={},
            metadata={},
            priority=100,
        )

        assert payment_method.status == PaymentLinkPaymentMethod.Status.ACTIVE
        assert payment_method.environment == PaymentLinkPaymentMethod.Environment.BOTH
        assert payment_method.is_default is False
        assert payment_method.is_featured is False
        assert payment_method.requires_customer_action is False
        assert payment_method.supports_refunds is False
        assert payment_method.supports_recurring is False
        assert payment_method.minimum_amount is None
        assert payment_method.maximum_amount is None
        assert payment_method.configuration == {}
        assert payment_method.metadata == {}
        assert payment_method.priority == 100

    def test_string_representation_uses_display_name_when_available(self):
        payment_method = PaymentLinkPaymentMethodFactory(
            name="Card",
            display_name="Pay with Card",
        )

        assert str(payment_method) == (
            f"Pay with Card ({payment_method.payment_link_id})"
        )

    def test_string_representation_falls_back_to_internal_name(self):
        payment_method = PaymentLinkPaymentMethodFactory(
            name="Bank Transfer",
            display_name="",
        )

        assert str(payment_method) == (
            f"Bank Transfer ({payment_method.payment_link_id})"
        )


class TestPaymentLinkPaymentMethodValidation:
    def test_full_clean_accepts_valid_payment_method(self):
        payment_method = PaymentLinkPaymentMethodFactory()

        payment_method.full_clean()

    @pytest.mark.parametrize(
        "method_code",
        [
            "",
            "Card",
            "card payment",
            "-card",
            "card-",
            "card--payment",
            "card_payment",
            "card.payment",
        ],
    )
    def test_full_clean_rejects_invalid_method_code(self, method_code):
        payment_method = PaymentLinkPaymentMethodFactory.build(
            method_code=method_code,
        )

        with pytest.raises(ValidationError) as exc_info:
            payment_method.full_clean()

        assert "method_code" in exc_info.value.message_dict

    def test_full_clean_rejects_blank_name(self):
        payment_method = PaymentLinkPaymentMethodFactory.build(name="   ")

        with pytest.raises(ValidationError) as exc_info:
            payment_method.full_clean()

        assert "name" in exc_info.value.message_dict

    def test_full_clean_rejects_unsupported_status(self):
        payment_method = PaymentLinkPaymentMethodFactory.build(
            status="unsupported",
        )

        with pytest.raises(ValidationError) as exc_info:
            payment_method.full_clean()

        assert "status" in exc_info.value.message_dict

    def test_full_clean_rejects_unsupported_environment(self):
        payment_method = PaymentLinkPaymentMethodFactory.build(
            environment="unsupported",
        )

        with pytest.raises(ValidationError) as exc_info:
            payment_method.full_clean()

        assert "environment" in exc_info.value.message_dict

    def test_full_clean_rejects_minimum_amount_greater_than_maximum(self):
        payment_method = PaymentLinkPaymentMethodFactory.build(
            minimum_amount=Decimal("500.0000"),
            maximum_amount=Decimal("100.0000"),
        )

        with pytest.raises(ValidationError) as exc_info:
            payment_method.full_clean()

        assert "maximum_amount" in exc_info.value.message_dict

    def test_full_clean_rejects_non_dictionary_configuration(self):
        payment_method = PaymentLinkPaymentMethodFactory.build(
            configuration=["invalid"],
        )

        with pytest.raises(ValidationError) as exc_info:
            payment_method.full_clean()

        assert "configuration" in exc_info.value.message_dict

    def test_full_clean_rejects_non_dictionary_metadata(self):
        payment_method = PaymentLinkPaymentMethodFactory.build(
            metadata=["invalid"],
        )

        with pytest.raises(ValidationError) as exc_info:
            payment_method.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_full_clean_rejects_default_method_that_is_not_active(self):
        payment_method = PaymentLinkPaymentMethodFactory.build(
            status=PaymentLinkPaymentMethod.Status.INACTIVE,
            is_default=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            payment_method.full_clean()

        assert "is_default" in exc_info.value.message_dict

    def test_full_clean_rejects_deactivation_before_activation(self):
        now = timezone.now()
        payment_method = PaymentLinkPaymentMethodFactory.build(
            activated_at=now,
            deactivated_at=now - timedelta(minutes=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            payment_method.full_clean()

        assert "deactivated_at" in exc_info.value.message_dict

    def test_full_clean_rejects_inactive_provider(self):
        provider = PaymentLinkProviderFactory(
            status=PaymentLinkPaymentMethodFactory._meta.model.provider.field.related_model.Status.INACTIVE,
        )
        payment_method = PaymentLinkPaymentMethodFactory.build(
            provider=provider,
        )

        with pytest.raises(ValidationError) as exc_info:
            payment_method.full_clean()

        assert "provider" in exc_info.value.message_dict

    def test_full_clean_rejects_unsupported_provider_method(self):
        provider = PaymentLinkProviderFactory(
            supported_payment_methods=["bank-transfer"],
        )
        payment_method = PaymentLinkPaymentMethodFactory.build(
            provider=provider,
            method_code="card",
        )

        with pytest.raises(ValidationError) as exc_info:
            payment_method.full_clean()

        assert "method_code" in exc_info.value.message_dict

    def test_full_clean_rejects_unsupported_payment_link_currency(self):
        provider = PaymentLinkProviderFactory(
            supported_currencies=["USD"],
        )
        payment_method = PaymentLinkPaymentMethodFactory.build(
            provider=provider,
        )

        with pytest.raises(ValidationError) as exc_info:
            payment_method.full_clean()

        assert "provider" in exc_info.value.message_dict

    def test_full_clean_rejects_active_method_for_cancelled_payment_link(self):
        payment_method = PaymentLinkPaymentMethodFactory()
        payment_method.payment_link.status = (
            payment_method.payment_link.Status.CANCELLED
        )
        payment_method.payment_link.save(update_fields=["status"])

        payment_method.status = PaymentLinkPaymentMethod.Status.ACTIVE

        with pytest.raises(ValidationError) as exc_info:
            payment_method.full_clean()

        assert "status" in exc_info.value.message_dict

    def test_full_clean_rejects_active_method_for_archived_payment_link(self):
        payment_method = PaymentLinkPaymentMethodFactory()
        payment_method.payment_link.status = (
            payment_method.payment_link.Status.ARCHIVED
        )
        payment_method.payment_link.save(update_fields=["status"])

        payment_method.status = PaymentLinkPaymentMethod.Status.ACTIVE

        with pytest.raises(ValidationError) as exc_info:
            payment_method.full_clean()

        assert "status" in exc_info.value.message_dict


class TestPaymentLinkPaymentMethodProperties:
    def test_is_active_returns_true_for_active_method(self):
        payment_method = PaymentLinkPaymentMethodFactory(
            status=PaymentLinkPaymentMethod.Status.ACTIVE,
        )

        assert payment_method.is_active is True

    @pytest.mark.parametrize(
        "status, expected",
        [
            (PaymentLinkPaymentMethod.Status.INACTIVE, False),
            (PaymentLinkPaymentMethod.Status.MAINTENANCE, False),
            (PaymentLinkPaymentMethod.Status.DEPRECATED, False),
        ],
    )
    def test_is_active_returns_false_for_non_active_statuses(
        self,
        status,
        expected,
    ):
        payment_method = PaymentLinkPaymentMethodFactory(status=status)

        assert payment_method.is_active is expected

    def test_is_available_requires_active_method_and_provider(self):
        payment_method = PaymentLinkPaymentMethodFactory()

        assert payment_method.is_available is True

    def test_is_available_returns_false_for_inactive_method(self):
        payment_method = PaymentLinkPaymentMethodFactory(
            status=PaymentLinkPaymentMethod.Status.INACTIVE,
        )

        assert payment_method.is_available is False

    def test_is_maintenance_identifies_maintenance_status(self):
        payment_method = PaymentLinkPaymentMethodFactory(
            status=PaymentLinkPaymentMethod.Status.MAINTENANCE,
        )

        assert payment_method.is_maintenance is True

    def test_is_deprecated_identifies_deprecated_status(self):
        payment_method = PaymentLinkPaymentMethodFactory(
            status=PaymentLinkPaymentMethod.Status.DEPRECATED,
        )

        assert payment_method.is_deprecated is True

    def test_is_disabled_identifies_inactive_status(self):
        payment_method = PaymentLinkPaymentMethodFactory(
            status=PaymentLinkPaymentMethod.Status.INACTIVE,
        )

        assert payment_method.is_disabled is True

    @pytest.mark.parametrize(
        "environment, expected",
        [
            (PaymentLinkPaymentMethod.Environment.SANDBOX, True),
            (PaymentLinkPaymentMethod.Environment.BOTH, True),
            (PaymentLinkPaymentMethod.Environment.PRODUCTION, False),
        ],
    )
    def test_supports_sandbox_respects_method_environment(
        self,
        environment,
        expected,
    ):
        payment_method = PaymentLinkPaymentMethodFactory(
            environment=environment,
        )

        assert payment_method.supports_sandbox is expected

    @pytest.mark.parametrize(
        "environment, expected",
        [
            (PaymentLinkPaymentMethod.Environment.PRODUCTION, True),
            (PaymentLinkPaymentMethod.Environment.BOTH, True),
            (PaymentLinkPaymentMethod.Environment.SANDBOX, False),
        ],
    )
    def test_supports_production_respects_method_environment(
        self,
        environment,
        expected,
    ):
        payment_method = PaymentLinkPaymentMethodFactory(
            environment=environment,
        )

        assert payment_method.supports_production is expected

    def test_has_amount_limits_is_false_without_limits(self):
        payment_method = PaymentLinkPaymentMethodFactory(
            minimum_amount=None,
            maximum_amount=None,
        )

        assert payment_method.has_amount_limits is False

    def test_has_amount_limits_is_true_with_minimum(self):
        payment_method = PaymentLinkPaymentMethodFactory(
            minimum_amount=Decimal("10.0000"),
        )

        assert payment_method.has_amount_limits is True

    def test_has_amount_limits_is_true_with_maximum(self):
        payment_method = PaymentLinkPaymentMethodFactory(
            maximum_amount=Decimal("100.0000"),
        )

        assert payment_method.has_amount_limits is True


class TestPaymentLinkPaymentMethodAmountSupport:
    def test_supports_amount_without_limits(self):
        payment_method = PaymentLinkPaymentMethodFactory()

        assert payment_method.supports_amount(Decimal("1.0000")) is True

    def test_supports_amount_accepts_amount_at_minimum(self):
        payment_method = PaymentLinkPaymentMethodFactory(
            minimum_amount=Decimal("10.0000"),
        )

        assert payment_method.supports_amount(Decimal("10.0000")) is True

    def test_supports_amount_rejects_amount_below_minimum(self):
        payment_method = PaymentLinkPaymentMethodFactory(
            minimum_amount=Decimal("10.0000"),
        )

        assert payment_method.supports_amount(Decimal("9.9999")) is False

    def test_supports_amount_accepts_amount_at_maximum(self):
        payment_method = PaymentLinkPaymentMethodFactory(
            maximum_amount=Decimal("100.0000"),
        )

        assert payment_method.supports_amount(Decimal("100.0000")) is True

    def test_supports_amount_rejects_amount_above_maximum(self):
        payment_method = PaymentLinkPaymentMethodFactory(
            maximum_amount=Decimal("100.0000"),
        )

        assert payment_method.supports_amount(Decimal("100.0001")) is False

    def test_supports_amount_enforces_both_limits(self):
        payment_method = PaymentLinkPaymentMethodFactory(
            minimum_amount=Decimal("10.0000"),
            maximum_amount=Decimal("100.0000"),
        )

        assert payment_method.supports_amount(Decimal("50.0000")) is True
        assert payment_method.supports_amount(Decimal("5.0000")) is False
        assert payment_method.supports_amount(Decimal("150.0000")) is False

    @pytest.mark.parametrize(
        "amount",
        [
            Decimal("0"),
            Decimal("-1.0000"),
            10,
            10.0,
            "10.0000",
            None,
        ],
    )
    def test_supports_amount_rejects_non_positive_or_non_decimal_values(
        self,
        amount,
    ):
        payment_method = PaymentLinkPaymentMethodFactory()

        assert payment_method.supports_amount(amount) is False


class TestPaymentLinkPaymentMethodProviderSupport:
    def test_supports_currency_when_provider_supports_currency(self):
        payment_method = PaymentLinkPaymentMethodFactory()

        assert payment_method.supports_currency("NGN") is True

    def test_supports_currency_is_case_insensitive(self):
        payment_method = PaymentLinkPaymentMethodFactory()

        assert payment_method.supports_currency("ngn") is True

    def test_supports_currency_rejects_unsupported_currency(self):
        payment_method = PaymentLinkPaymentMethodFactory()

        assert payment_method.supports_currency("USD") is False

    def test_supports_currency_accepts_any_currency_when_provider_list_is_empty(
        self,
    ):
        payment_method = PaymentLinkPaymentMethodFactory(
            provider__supported_currencies=[],
        )

        assert payment_method.supports_currency("USD") is True

    def test_supports_currency_rejects_empty_currency(self):
        payment_method = PaymentLinkPaymentMethodFactory()

        assert payment_method.supports_currency("") is False

    def test_supports_country_when_provider_supports_country(self):
        payment_method = PaymentLinkPaymentMethodFactory()

        assert payment_method.supports_country("NG") is True

    def test_supports_country_is_case_insensitive(self):
        payment_method = PaymentLinkPaymentMethodFactory()

        assert payment_method.supports_country("ng") is True

    def test_supports_country_rejects_unsupported_country(self):
        payment_method = PaymentLinkPaymentMethodFactory()

        assert payment_method.supports_country("US") is False

    def test_supports_country_accepts_any_country_when_provider_list_is_empty(
        self,
    ):
        payment_method = PaymentLinkPaymentMethodFactory(
            provider__supported_countries=[],
        )

        assert payment_method.supports_country("US") is True

    def test_supports_country_rejects_empty_country(self):
        payment_method = PaymentLinkPaymentMethodFactory()

        assert payment_method.supports_country("") is False

    def test_supports_capability_delegates_to_provider(self):
        payment_method = PaymentLinkPaymentMethodFactory(
            provider__capabilities={"refunds": True},
        )

        assert payment_method.supports_capability("refunds") is True

    def test_supports_capability_returns_false_for_disabled_capability(self):
        payment_method = PaymentLinkPaymentMethodFactory(
            provider__capabilities={"refunds": False},
        )

        assert payment_method.supports_capability("refunds") is False

    def test_supports_capability_rejects_empty_capability(self):
        payment_method = PaymentLinkPaymentMethodFactory()

        assert payment_method.supports_capability("") is False


class TestPaymentLinkPaymentMethodDatabaseConstraints:
    def test_rejects_duplicate_method_code_for_same_link_and_provider(self):
        payment_method = PaymentLinkPaymentMethodFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkPaymentMethodFactory(
                    payment_link=payment_method.payment_link,
                    provider=payment_method.provider,
                    method_code=payment_method.method_code,
                )

    def test_allows_same_method_code_for_different_payment_links(self):
        first = PaymentLinkPaymentMethodFactory()
        second = PaymentLinkPaymentMethodFactory(
            provider=first.provider,
            method_code=first.method_code,
        )

        assert first.pk != second.pk
        assert first.payment_link_id != second.payment_link_id

    def test_allows_same_method_code_for_different_providers(self):
        first = PaymentLinkPaymentMethodFactory()
        second = PaymentLinkPaymentMethodFactory(
            payment_link=first.payment_link,
            method_code=first.method_code,
        )

        assert first.pk != second.pk
        assert first.provider_id != second.provider_id

    def test_rejects_two_active_default_methods_for_same_link(self):
        payment_method = PaymentLinkPaymentMethodFactory(is_default=True)

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkPaymentMethodFactory(
                    payment_link=payment_method.payment_link,
                    is_default=True,
                )

    def test_allows_inactive_default_flag_alongside_active_default(self):
        payment_method = PaymentLinkPaymentMethodFactory(is_default=True)

        inactive_method = PaymentLinkPaymentMethodFactory(
            payment_link=payment_method.payment_link,
            status=PaymentLinkPaymentMethod.Status.INACTIVE,
            is_default=True,
        )

        assert inactive_method.is_default is True

    def test_allows_only_one_active_default_per_link_after_status_change(self):
        first = PaymentLinkPaymentMethodFactory(is_default=True)
        second = PaymentLinkPaymentMethodFactory(
            payment_link=first.payment_link,
            is_default=False,
        )

        first.status = PaymentLinkPaymentMethod.Status.INACTIVE
        first.is_default = False
        first.save(update_fields=["status", "is_default"])

        second.is_default = True
        second.save(update_fields=["is_default"])

        assert second.is_default is True

    def test_provider_deletion_is_protected(self):
        payment_method = PaymentLinkPaymentMethodFactory()

        with pytest.raises(Exception):
            payment_method.provider.delete()

        assert payment_method.provider.__class__.objects.filter(
            pk=payment_method.provider_id,
        ).exists()

    def test_payment_link_deletion_cascades_to_payment_methods(self):
        payment_method = PaymentLinkPaymentMethodFactory()
        payment_method_id = payment_method.pk
        payment_method.payment_link.delete()

        assert not PaymentLinkPaymentMethod.objects.filter(
            pk=payment_method_id,
        ).exists()

    def test_payment_method_is_ordered_by_priority_then_name(self):
        payment_link = PaymentLinkPaymentMethodFactory().payment_link

        later = PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            priority=20,
            name="Later",
        )
        earlier = PaymentLinkPaymentMethodFactory(
            payment_link=payment_link,
            priority=10,
            name="Earlier",
        )

        assert list(
            PaymentLinkPaymentMethod.objects.filter(payment_link=payment_link)
        ) == [earlier, later]