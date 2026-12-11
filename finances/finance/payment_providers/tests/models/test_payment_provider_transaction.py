from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction import (
    PaymentProviderTransaction,
)
from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction_status import (
    PaymentProviderTransactionStatus,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_transaction_factory import (
    PaymentProviderTransactionFactory,
)


pytestmark = pytest.mark.django_db


def create_status(
    *,
    category=PaymentProviderTransactionStatus.Category.PENDING,
    provider=None,
    is_initial=False,
    is_success=False,
    is_failure=False,
    is_terminal=False,
    is_active=True,
):
    import uuid

    suffix = uuid.uuid4().hex

    return PaymentProviderTransactionStatus.objects.create(
        code=f"status-{suffix}",
        name=f"Status {suffix[:8]}",
        category=category,
        provider=provider,
        is_initial=is_initial,
        is_success=is_success,
        is_failure=is_failure,
        is_terminal=is_terminal,
        is_active=is_active,
        metadata={},
    )


class TestPaymentProviderTransactionFactory:
    def test_factory_creates_valid_transaction(self):
        transaction_record = PaymentProviderTransactionFactory()

        assert isinstance(transaction_record, PaymentProviderTransaction)
        assert transaction_record.pk is not None
        assert transaction_record.reference
        assert transaction_record.provider_id is not None
        assert transaction_record.status_id is not None
        assert transaction_record.amount == Decimal("1500.000000")
        assert transaction_record.currency == "NGN"
        assert transaction_record.environment == PaymentProviderTransaction.Environment.TEST

    def test_factory_creates_unique_references(self):
        first = PaymentProviderTransactionFactory()
        second = PaymentProviderTransactionFactory()

        assert first.reference != second.reference

    def test_factory_creates_transactions_without_provider_account(self):
        transaction_record = PaymentProviderTransactionFactory()

        assert transaction_record.provider_account is None

    def test_factory_supports_optional_external_transaction_id(self):
        transaction_record = PaymentProviderTransactionFactory(
            with_external_transaction_id=True
        )

        assert transaction_record.external_transaction_id

    def test_factory_supports_optional_idempotency_key(self):
        transaction_record = PaymentProviderTransactionFactory(
            with_idempotency_key=True
        )

        assert transaction_record.idempotency_key

    def test_factory_supports_metadata(self):
        transaction_record = PaymentProviderTransactionFactory(
            with_metadata=True
        )

        assert transaction_record.metadata["source"] == "factory"
        assert transaction_record.metadata["details"]["test_transaction"] is True


class TestPaymentProviderTransactionModel:
    def test_creates_transaction_with_required_fields(self):
        transaction_record = PaymentProviderTransactionFactory()

        transaction_record.refresh_from_db()

        assert transaction_record.reference
        assert transaction_record.provider
        assert transaction_record.status
        assert transaction_record.amount == Decimal("1500.000000")
        assert transaction_record.currency == "NGN"

    def test_uses_uuid_primary_key(self):
        transaction_record = PaymentProviderTransactionFactory()

        assert transaction_record.pk is not None
        assert len(str(transaction_record.pk)) == 36

    def test_uses_expected_database_table(self):
        assert PaymentProviderTransaction._meta.db_table == (
            "payment_provider_transactions"
        )

    def test_uses_expected_ordering(self):
        assert PaymentProviderTransaction._meta.ordering == ("-created_at",)

    def test_string_representation(self):
        transaction_record = PaymentProviderTransactionFactory(
            reference="TXN-STRING-001",
            amount=Decimal("2500.500000"),
            currency="NGN",
        )

        assert str(transaction_record) == "TXN-STRING-001 - 2500.500000 NGN"

    def test_default_transaction_type_is_payment(self):
        transaction_record = PaymentProviderTransactionFactory()

        assert transaction_record.transaction_type == (
            PaymentProviderTransaction.TransactionType.PAYMENT
        )

    def test_default_environment_is_test(self):
        transaction_record = PaymentProviderTransactionFactory()

        assert transaction_record.environment == (
            PaymentProviderTransaction.Environment.TEST
        )

    def test_default_metadata_is_dictionary(self):
        transaction_record = PaymentProviderTransactionFactory()

        assert transaction_record.metadata == {}

    def test_optional_fields_default_to_empty_or_none(self):
        transaction_record = PaymentProviderTransactionFactory()

        assert transaction_record.external_transaction_id == ""
        assert transaction_record.idempotency_key == ""
        assert transaction_record.provider_account is None
        assert transaction_record.exchange_rate is None
        assert transaction_record.settlement_amount is None
        assert transaction_record.completed_at is None
        assert transaction_record.failed_at is None
        assert transaction_record.cancelled_at is None
        assert transaction_record.expired_at is None

    def test_saves_all_transaction_types(self):
        for transaction_type in PaymentProviderTransaction.TransactionType.values:
            transaction_record = PaymentProviderTransactionFactory(
                transaction_type=transaction_type
            )

            assert transaction_record.transaction_type == transaction_type

    def test_saves_test_and_live_environments(self):
        test_transaction = PaymentProviderTransactionFactory(
            environment=PaymentProviderTransaction.Environment.TEST
        )
        live_transaction = PaymentProviderTransactionFactory(
            environment=PaymentProviderTransaction.Environment.LIVE
        )

        assert test_transaction.is_test is True
        assert test_transaction.is_live is False
        assert live_transaction.is_live is True
        assert live_transaction.is_test is False

    def test_normalizes_currency_to_uppercase(self):
        transaction_record = PaymentProviderTransactionFactory(
            currency="ngn"
        )

        assert transaction_record.currency == "NGN"

    def test_normalizes_settlement_currency_to_uppercase(self):
        transaction_record = PaymentProviderTransactionFactory(
            settlement_currency="usd",
            settlement_amount=Decimal("100.000000"),
        )

        assert transaction_record.settlement_currency == "USD"

    def test_strips_reference_whitespace(self):
        transaction_record = PaymentProviderTransactionFactory(
            reference="  TXN-TRIM-001  "
        )

        assert transaction_record.reference == "TXN-TRIM-001"

    def test_strips_external_transaction_id_whitespace(self):
        transaction_record = PaymentProviderTransactionFactory(
            external_transaction_id="  EXT-001  "
        )

        assert transaction_record.external_transaction_id == "EXT-001"

    def test_strips_idempotency_key_whitespace(self):
        transaction_record = PaymentProviderTransactionFactory(
            idempotency_key="  IDEMPOTENCY-001  "
        )

        assert transaction_record.idempotency_key == "IDEMPOTENCY-001"

    def test_strips_customer_reference_whitespace(self):
        transaction_record = PaymentProviderTransactionFactory(
            customer_reference="  CUSTOMER-001  "
        )

        assert transaction_record.customer_reference == "CUSTOMER-001"

    def test_accepts_valid_exchange_rate(self):
        transaction_record = PaymentProviderTransactionFactory(
            exchange_rate=Decimal("1.2500000000")
        )

        assert transaction_record.exchange_rate == Decimal("1.2500000000")

    def test_accepts_zero_settlement_amount(self):
        transaction_record = PaymentProviderTransactionFactory(
            settlement_amount=Decimal("0.000000"),
            settlement_currency="NGN",
        )

        assert transaction_record.settlement_amount == Decimal("0.000000")

    def test_accepts_valid_processing_timestamp(self):
        initiated_at = timezone.now() - timedelta(minutes=5)
        processing_started_at = initiated_at + timedelta(minutes=1)

        transaction_record = PaymentProviderTransactionFactory(
            initiated_at=initiated_at,
            processing_started_at=processing_started_at,
        )

        assert transaction_record.processing_started_at == processing_started_at

    def test_accepts_metadata_dictionary(self):
        metadata = {
            "channel": "web",
            "gateway": {
                "name": "example",
                "attempt": 1,
            },
        }

        transaction_record = PaymentProviderTransactionFactory(
            metadata=metadata
        )

        assert transaction_record.metadata == metadata

    def test_created_and_updated_timestamps_are_populated(self):
        transaction_record = PaymentProviderTransactionFactory()

        assert transaction_record.created_at is not None
        assert transaction_record.updated_at is not None

    def test_provider_relationship_uses_protect(self):
        field = PaymentProviderTransaction._meta.get_field("provider")

        assert field.remote_field.on_delete.__name__ == "PROTECT"

    def test_provider_account_relationship_is_optional(self):
        field = PaymentProviderTransaction._meta.get_field("provider_account")

        assert field.null is True
        assert field.blank is True

    def test_status_relationship_uses_protect(self):
        field = PaymentProviderTransaction._meta.get_field("status")

        assert field.remote_field.on_delete.__name__ == "PROTECT"

    def test_related_names_are_configured(self):
        assert (
            PaymentProviderTransaction._meta.get_field("provider")
            .remote_field.related_name
            == "transactions"
        )
        assert (
            PaymentProviderTransaction._meta.get_field("provider_account")
            .remote_field.related_name
            == "transactions"
        )
        assert (
            PaymentProviderTransaction._meta.get_field("status")
            .remote_field.related_name
            == "transactions"
        )


class TestPaymentProviderTransactionValidation:
    def test_rejects_reference_containing_only_whitespace(self):
        transaction_record = PaymentProviderTransactionFactory.build(
            reference="   "
        )

        with pytest.raises(ValidationError) as exc_info:
            transaction_record.clean()

        assert "reference" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "currency",
        ["N", "NGNN", "12A", "N1G", "   "],
    )
    def test_rejects_invalid_currency(self, currency):
        transaction_record = PaymentProviderTransactionFactory.build(
            currency=currency
        )

        with pytest.raises(ValidationError) as exc_info:
            transaction_record.clean()

        assert "currency" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "settlement_currency",
        ["N", "NGNN", "12A", "N1G"],
    )
    def test_rejects_invalid_settlement_currency(self, settlement_currency):
        transaction_record = PaymentProviderTransactionFactory.build(
            settlement_currency=settlement_currency
        )

        with pytest.raises(ValidationError) as exc_info:
            transaction_record.clean()

        assert "settlement_currency" in exc_info.value.message_dict

    def test_rejects_non_dictionary_metadata(self):
        transaction_record = PaymentProviderTransactionFactory.build(
            metadata=["invalid"]
        )

        with pytest.raises(ValidationError) as exc_info:
            transaction_record.clean()

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_null_metadata(self):
        transaction_record = PaymentProviderTransactionFactory.build(
            metadata=None
        )

        with pytest.raises(ValidationError) as exc_info:
            transaction_record.clean()

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_processing_before_initiation(self):
        initiated_at = timezone.now()
        transaction_record = PaymentProviderTransactionFactory.build(
            initiated_at=initiated_at,
            processing_started_at=initiated_at - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            transaction_record.clean()

        assert "processing_started_at" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "timestamp_field",
        [
            "completed_at",
            "failed_at",
            "cancelled_at",
            "expired_at",
        ],
    )
    def test_rejects_terminal_timestamp_before_initiation(self, timestamp_field):
        initiated_at = timezone.now()
        transaction_record = PaymentProviderTransactionFactory.build(
            initiated_at=initiated_at,
            **{
                timestamp_field: initiated_at - timedelta(seconds=1),
            },
        )

        with pytest.raises(ValidationError) as exc_info:
            transaction_record.clean()

        assert timestamp_field in exc_info.value.message_dict

    def test_rejects_multiple_terminal_timestamps(self):
        initiated_at = timezone.now()
        transaction_record = PaymentProviderTransactionFactory.build(
            initiated_at=initiated_at,
            completed_at=initiated_at + timedelta(minutes=1),
            failed_at=initiated_at + timedelta(minutes=2),
            failure_code="FAILED",
        )

        with pytest.raises(ValidationError) as exc_info:
            transaction_record.clean()

        assert "completed_at" in exc_info.value.message_dict

    def test_rejects_failure_timestamp_without_failure_details(self):
        initiated_at = timezone.now()
        transaction_record = PaymentProviderTransactionFactory.build(
            initiated_at=initiated_at,
            failed_at=initiated_at + timedelta(minutes=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            transaction_record.clean()

        assert "failure_message" in exc_info.value.message_dict

    def test_rejects_inactive_provider(self):
        provider = PaymentProviderFactory(inactive=True)
        transaction_record = PaymentProviderTransactionFactory.build(
            provider=provider
        )

        with pytest.raises(ValidationError) as exc_info:
            transaction_record.clean()

        assert "provider" in exc_info.value.message_dict

    def test_rejects_provider_without_test_environment_support(self):
        provider = PaymentProviderFactory(live_only=True)
        transaction_record = PaymentProviderTransactionFactory.build(
            provider=provider,
            environment=PaymentProviderTransaction.Environment.TEST,
        )

        with pytest.raises(ValidationError) as exc_info:
            transaction_record.clean()

        assert "environment" in exc_info.value.message_dict

    def test_rejects_provider_without_live_environment_support(self):
        provider = PaymentProviderFactory(test_only=True)
        transaction_record = PaymentProviderTransactionFactory.build(
            provider=provider,
            environment=PaymentProviderTransaction.Environment.LIVE,
        )

        with pytest.raises(ValidationError) as exc_info:
            transaction_record.clean()

        assert "environment" in exc_info.value.message_dict

    def test_rejects_status_belonging_to_another_provider(self):
        provider = PaymentProviderFactory()
        another_provider = PaymentProviderFactory()
        status = create_status(provider=another_provider)

        transaction_record = PaymentProviderTransactionFactory.build(
            provider=provider,
            status=status,
        )

        with pytest.raises(ValidationError) as exc_info:
            transaction_record.clean()

        assert "status" in exc_info.value.message_dict

    def test_rejects_inactive_status(self):
        status = create_status(is_active=False)
        transaction_record = PaymentProviderTransactionFactory.build(
            status=status
        )

        with pytest.raises(ValidationError) as exc_info:
            transaction_record.clean()

        assert "status" in exc_info.value.message_dict

    def test_rejects_success_status_without_completion_timestamp(self):
        status = create_status(
            category=PaymentProviderTransactionStatus.Category.SUCCESS,
            is_success=True,
            is_terminal=True,
        )
        transaction_record = PaymentProviderTransactionFactory.build(
            status=status
        )

        with pytest.raises(ValidationError) as exc_info:
            transaction_record.clean()

        assert "completed_at" in exc_info.value.message_dict

    def test_rejects_failure_status_without_failure_timestamp(self):
        status = create_status(
            category=PaymentProviderTransactionStatus.Category.FAILURE,
            is_failure=True,
            is_terminal=True,
        )
        transaction_record = PaymentProviderTransactionFactory.build(
            status=status,
            failure_code="FAILED",
            failure_message="Processing failed.",
        )

        with pytest.raises(ValidationError) as exc_info:
            transaction_record.clean()

        assert "failed_at" in exc_info.value.message_dict

    def test_rejects_cancelled_status_without_cancellation_timestamp(self):
        status = create_status(
            category=PaymentProviderTransactionStatus.Category.CANCELLED,
            is_terminal=True,
        )
        transaction_record = PaymentProviderTransactionFactory.build(
            status=status
        )

        with pytest.raises(ValidationError) as exc_info:
            transaction_record.clean()

        assert "cancelled_at" in exc_info.value.message_dict

    def test_rejects_expired_status_without_expiration_timestamp(self):
        status = create_status(
            category=PaymentProviderTransactionStatus.Category.EXPIRED,
            is_terminal=True,
        )
        transaction_record = PaymentProviderTransactionFactory.build(
            status=status
        )

        with pytest.raises(ValidationError) as exc_info:
            transaction_record.clean()

        assert "expired_at" in exc_info.value.message_dict

    def test_rejects_terminal_timestamp_for_non_terminal_status(self):
        initiated_at = timezone.now()
        transaction_record = PaymentProviderTransactionFactory.build(
            initiated_at=initiated_at,
            completed_at=initiated_at + timedelta(minutes=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            transaction_record.clean()

        assert "status" in exc_info.value.message_dict

    def test_rejects_success_status_with_failure_timestamp(self):
        status = create_status(
            category=PaymentProviderTransactionStatus.Category.SUCCESS,
            is_success=True,
            is_terminal=True,
        )
        initiated_at = timezone.now()

        transaction_record = PaymentProviderTransactionFactory.build(
            status=status,
            initiated_at=initiated_at,
            completed_at=initiated_at + timedelta(minutes=1),
            failed_at=initiated_at + timedelta(minutes=2),
            failure_code="FAILED",
        )

        with pytest.raises(ValidationError) as exc_info:
            transaction_record.clean()

        assert "status" in exc_info.value.message_dict

    def test_rejects_failure_status_with_completion_timestamp(self):
        status = create_status(
            category=PaymentProviderTransactionStatus.Category.FAILURE,
            is_failure=True,
            is_terminal=True,
        )
        initiated_at = timezone.now()

        transaction_record = PaymentProviderTransactionFactory.build(
            status=status,
            initiated_at=initiated_at,
            completed_at=initiated_at + timedelta(minutes=1),
            failure_code="FAILED",
            failure_message="Processing failed.",
        )

        with pytest.raises(ValidationError) as exc_info:
            transaction_record.clean()

        assert "status" in exc_info.value.message_dict

    def test_accepts_valid_successful_transaction(self):
        initiated_at = timezone.now()
        status = create_status(
            category=PaymentProviderTransactionStatus.Category.SUCCESS,
            is_success=True,
            is_terminal=True,
        )

        transaction_record = PaymentProviderTransactionFactory(
            status=status,
            initiated_at=initiated_at,
            completed_at=initiated_at + timedelta(minutes=1),
        )

        assert transaction_record.is_successful is True
        assert transaction_record.is_terminal is True
        assert transaction_record.is_completed is True

    def test_accepts_valid_failed_transaction(self):
        initiated_at = timezone.now()
        status = create_status(
            category=PaymentProviderTransactionStatus.Category.FAILURE,
            is_failure=True,
            is_terminal=True,
        )

        transaction_record = PaymentProviderTransactionFactory(
            status=status,
            initiated_at=initiated_at,
            failed_at=initiated_at + timedelta(minutes=1),
            failure_code="PROVIDER_ERROR",
        )

        assert transaction_record.is_failed is True
        assert transaction_record.is_terminal is True

    def test_accepts_valid_cancelled_transaction(self):
        initiated_at = timezone.now()
        status = create_status(
            category=PaymentProviderTransactionStatus.Category.CANCELLED,
            is_terminal=True,
        )

        transaction_record = PaymentProviderTransactionFactory(
            status=status,
            initiated_at=initiated_at,
            cancelled_at=initiated_at + timedelta(minutes=1),
        )

        assert transaction_record.is_cancelled is True
        assert transaction_record.is_terminal is True

    def test_accepts_valid_expired_transaction(self):
        initiated_at = timezone.now()
        status = create_status(
            category=PaymentProviderTransactionStatus.Category.EXPIRED,
            is_terminal=True,
        )

        transaction_record = PaymentProviderTransactionFactory(
            status=status,
            initiated_at=initiated_at,
            expired_at=initiated_at + timedelta(minutes=1),
        )

        assert transaction_record.is_expired is True
        assert transaction_record.is_terminal is True


class TestPaymentProviderTransactionLifecycleProperties:
    def test_pending_property(self):
        transaction_record = PaymentProviderTransactionFactory()

        assert transaction_record.is_pending is True

    def test_processing_property(self):
        status = create_status(
            category=PaymentProviderTransactionStatus.Category.PROCESSING
        )
        transaction_record = PaymentProviderTransactionFactory(status=status)

        assert transaction_record.is_processing is True

    def test_successful_property(self):
        status = create_status(
            category=PaymentProviderTransactionStatus.Category.SUCCESS,
            is_success=True,
            is_terminal=True,
        )
        initiated_at = timezone.now()

        transaction_record = PaymentProviderTransactionFactory(
            status=status,
            initiated_at=initiated_at,
            completed_at=initiated_at,
        )

        assert transaction_record.is_successful is True

    def test_failed_property(self):
        status = create_status(
            category=PaymentProviderTransactionStatus.Category.FAILURE,
            is_failure=True,
            is_terminal=True,
        )
        initiated_at = timezone.now()

        transaction_record = PaymentProviderTransactionFactory(
            status=status,
            initiated_at=initiated_at,
            failed_at=initiated_at,
            failure_code="FAILED",
        )

        assert transaction_record.is_failed is True

    def test_terminal_property(self):
        status = create_status(
            category=PaymentProviderTransactionStatus.Category.CANCELLED,
            is_terminal=True,
        )
        initiated_at = timezone.now()

        transaction_record = PaymentProviderTransactionFactory(
            status=status,
            initiated_at=initiated_at,
            cancelled_at=initiated_at,
        )

        assert transaction_record.is_terminal is True

    def test_completed_property(self):
        transaction_record = PaymentProviderTransactionFactory(
            successful=True
        )

        assert transaction_record.is_completed is True

    def test_cancelled_property(self):
        transaction_record = PaymentProviderTransactionFactory(
            cancelled=True
        )

        assert transaction_record.is_cancelled is True

    def test_expired_property(self):
        transaction_record = PaymentProviderTransactionFactory(
            expired=True
        )

        assert transaction_record.is_expired is True

    def test_live_property(self):
        transaction_record = PaymentProviderTransactionFactory(
            live=True
        )

        assert transaction_record.is_live is True
        assert transaction_record.is_test is False

    def test_test_property(self):
        transaction_record = PaymentProviderTransactionFactory()

        assert transaction_record.is_test is True
        assert transaction_record.is_live is False


class TestPaymentProviderTransactionDatabaseConstraints:
    def test_reference_must_be_unique(self):
        transaction_record = PaymentProviderTransactionFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderTransaction.objects.create(
                    reference=transaction_record.reference,
                    provider=transaction_record.provider,
                    status=transaction_record.status,
                    amount=Decimal("100.000000"),
                    currency="NGN",
                )

    def test_external_transaction_id_is_unique_per_provider(self):
        provider = PaymentProviderFactory()
        PaymentProviderTransactionFactory(
            provider=provider,
            external_transaction_id="EXT-DUPLICATE-001",
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderTransaction.objects.create(
                    reference="TXN-EXT-DUPLICATE-002",
                    provider=provider,
                    status=create_status(),
                    external_transaction_id="EXT-DUPLICATE-001",
                    amount=Decimal("100.000000"),
                    currency="NGN",
                )

    def test_same_external_transaction_id_is_allowed_for_different_providers(self):
        first_provider = PaymentProviderFactory()
        second_provider = PaymentProviderFactory()

        first = PaymentProviderTransactionFactory(
            provider=first_provider,
            external_transaction_id="EXT-SHARED-001",
        )
        second = PaymentProviderTransactionFactory(
            provider=second_provider,
            external_transaction_id="EXT-SHARED-001",
        )

        assert first.pk != second.pk

    def test_same_external_transaction_id_is_allowed_when_blank(self):
        provider = PaymentProviderFactory()

        first = PaymentProviderTransactionFactory(
            provider=provider,
            external_transaction_id="",
        )
        second = PaymentProviderTransactionFactory(
            provider=provider,
            external_transaction_id="",
        )

        assert first.pk != second.pk

    def test_idempotency_key_is_unique_per_provider_account(self):
        pytest.skip(
            "Requires a valid PaymentProviderAccount factory and organization setup."
        )

    def test_idempotency_key_can_be_reused_without_provider_account(self):
        provider = PaymentProviderFactory()

        first = PaymentProviderTransactionFactory(
            provider=provider,
            idempotency_key="SHARED-IDEMPOTENCY-001",
        )
        second = PaymentProviderTransactionFactory(
            provider=provider,
            idempotency_key="SHARED-IDEMPOTENCY-001",
        )

        assert first.pk != second.pk

    def test_database_rejects_non_positive_amount(self):
        transaction_record = PaymentProviderTransactionFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderTransaction.objects.filter(
                    pk=transaction_record.pk
                ).update(amount=Decimal("0.000000"))

    def test_database_rejects_non_positive_exchange_rate(self):
        transaction_record = PaymentProviderTransactionFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderTransaction.objects.filter(
                    pk=transaction_record.pk
                ).update(exchange_rate=Decimal("0.0000000000"))

    def test_database_rejects_negative_settlement_amount(self):
        transaction_record = PaymentProviderTransactionFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderTransaction.objects.filter(
                    pk=transaction_record.pk
                ).update(settlement_amount=Decimal("-1.000000"))


class TestPaymentProviderTransactionIndexes:
    def test_provider_created_index_exists(self):
        self.assert_index_exists("pp_tx_provider_created_idx")

    def test_provider_account_created_index_exists(self):
        self.assert_index_exists("pp_tx_account_created_idx")

    def test_status_created_index_exists(self):
        self.assert_index_exists("pp_tx_status_created_idx")

    def test_transaction_type_created_index_exists(self):
        self.assert_index_exists("pp_tx_type_created_idx")

    def test_environment_created_index_exists(self):
        self.assert_index_exists("pp_tx_env_created_idx")

    def test_currency_created_index_exists(self):
        self.assert_index_exists("pp_tx_currency_created_idx")

    def test_customer_reference_index_exists(self):
        self.assert_index_exists("pp_tx_customer_ref_idx")

    @staticmethod
    def assert_index_exists(index_name):
        index_names = {
            index.name
            for index in PaymentProviderTransaction._meta.indexes
        }

        assert index_name in index_names