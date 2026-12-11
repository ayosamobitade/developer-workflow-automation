import uuid
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction import (
    PaymentProviderTransaction,
)
from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction_status import (
    PaymentProviderTransactionStatus,
)
from core.finance.payment_providers.services.provider_transactions.payment_provider_transaction_service import (
    assign_payment_provider_transaction_account,
    calculate_payment_provider_transaction_net_amount,
    cancel_payment_provider_transaction,
    change_payment_provider_transaction_status,
    complete_payment_provider_transaction,
    create_payment_provider_transaction,
    expire_payment_provider_transaction,
    fail_payment_provider_transaction,
    get_or_create_payment_provider_transaction,
    mark_payment_provider_transaction_processing,
    record_payment_provider_transaction_response,
    retrieve_payment_provider_transaction,
    retrieve_payment_provider_transaction_by_external_id,
    retrieve_payment_provider_transaction_by_idempotency_key,
    retrieve_payment_provider_transaction_by_reference,
    retrieve_payment_provider_transactions,
    update_payment_provider_transaction,
    update_payment_provider_transaction_metadata,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_transaction_factory import (
    PaymentProviderTransactionFactory,
)


def create_status(category, *, provider=None, is_active=True):
    """Create a valid transaction status for service tests."""
    suffix = uuid.uuid4().hex[:12]

    flags = {
        PaymentProviderTransactionStatus.Category.PENDING: {
            "is_initial": True,
            "is_success": False,
            "is_failure": False,
            "is_terminal": False,
        },
        PaymentProviderTransactionStatus.Category.PROCESSING: {
            "is_initial": False,
            "is_success": False,
            "is_failure": False,
            "is_terminal": False,
        },
        PaymentProviderTransactionStatus.Category.SUCCESS: {
            "is_initial": False,
            "is_success": True,
            "is_failure": False,
            "is_terminal": True,
        },
        PaymentProviderTransactionStatus.Category.FAILURE: {
            "is_initial": False,
            "is_success": False,
            "is_failure": True,
            "is_terminal": True,
        },
        PaymentProviderTransactionStatus.Category.CANCELLED: {
            "is_initial": False,
            "is_success": False,
            "is_failure": False,
            "is_terminal": True,
        },
        PaymentProviderTransactionStatus.Category.EXPIRED: {
            "is_initial": False,
            "is_success": False,
            "is_failure": False,
            "is_terminal": True,
        },
    }[category]

    return PaymentProviderTransactionStatus.objects.create(
        provider=provider,
        code=f"{category}-{suffix}",
        name=f"{category.title()} {suffix}",
        category=category,
        description="Service test transaction status",
        is_active=is_active,
        display_order=0,
        metadata={},
        **flags,
    )


def create_transaction(
    *,
    provider=None,
    status=None,
    **kwargs,
):
    """Create a valid transaction using the existing transaction factory."""
    provider = provider or PaymentProviderFactory()
    status = status or create_status(
        PaymentProviderTransactionStatus.Category.PENDING
    )

    defaults = {
        "provider": provider,
        "status": status,
        "amount": Decimal("1250.000000"),
        "currency": "NGN",
        "initiated_at": timezone.now() - timedelta(minutes=2),
    }
    defaults.update(kwargs)

    return PaymentProviderTransactionFactory.create(**defaults)


@pytest.mark.django_db
class TestCreatePaymentProviderTransaction:
    def test_creates_transaction_with_required_fields(self):
        provider = PaymentProviderFactory()
        status = create_status(PaymentProviderTransactionStatus.Category.PENDING)

        transaction_instance = create_payment_provider_transaction(
            reference="PAY-CREATE-001",
            provider=provider,
            status=status,
            amount=Decimal("2500.000000"),
            currency="ngn",
        )

        assert transaction_instance.pk is not None
        assert transaction_instance.reference == "PAY-CREATE-001"
        assert transaction_instance.provider == provider
        assert transaction_instance.status == status
        assert transaction_instance.amount == Decimal("2500.000000")
        assert transaction_instance.currency == "NGN"
        assert transaction_instance.metadata == {}

    def test_creates_transaction_with_optional_fields(self):
        provider = PaymentProviderFactory()
        status = create_status(PaymentProviderTransactionStatus.Category.PENDING)

        transaction_instance = create_payment_provider_transaction(
            reference="PAY-CREATE-002",
            provider=provider,
            status=status,
            amount=Decimal("5000.000000"),
            currency="USD",
            external_transaction_id="external-001",
            idempotency_key="idempotency-001",
            exchange_rate=Decimal("1500.0000000000"),
            settlement_amount=Decimal("7500000.000000"),
            settlement_currency="NGN",
            customer_reference="customer-001",
            description="Course payment",
            payment_method="card",
            provider_response_code="00",
            provider_response_message="Accepted",
            metadata={"source": "web"},
        )

        assert transaction_instance.external_transaction_id == "external-001"
        assert transaction_instance.idempotency_key == "idempotency-001"
        assert transaction_instance.exchange_rate == Decimal("1500.0000000000")
        assert transaction_instance.settlement_amount == Decimal("7500000.000000")
        assert transaction_instance.settlement_currency == "NGN"
        assert transaction_instance.customer_reference == "customer-001"
        assert transaction_instance.metadata == {"source": "web"}

    def test_normalizes_transaction_values(self):
        provider = PaymentProviderFactory()
        status = create_status(PaymentProviderTransactionStatus.Category.PENDING)

        transaction_instance = create_payment_provider_transaction(
            reference="  PAY-CREATE-003  ",
            provider=provider,
            status=status,
            amount=Decimal("100.000000"),
            currency=" usd ",
            customer_reference=" customer-002 ",
            description="  Test payment  ",
            payment_method="  bank transfer  ",
        )

        assert transaction_instance.reference == "PAY-CREATE-003"
        assert transaction_instance.currency == "USD"
        assert transaction_instance.customer_reference == "customer-002"
        assert transaction_instance.description == "Test payment"
        assert transaction_instance.payment_method == "bank transfer"

    def test_rejects_missing_provider(self):
        status = create_status(PaymentProviderTransactionStatus.Category.PENDING)

        with pytest.raises(ValidationError, match="provider"):
            create_payment_provider_transaction(
                reference="PAY-CREATE-004",
                provider=None,
                status=status,
                amount=Decimal("100.000000"),
                currency="NGN",
            )

    def test_rejects_missing_status(self):
        with pytest.raises(ValidationError, match="status"):
            create_payment_provider_transaction(
                reference="PAY-CREATE-005",
                provider=PaymentProviderFactory(),
                status=None,
                amount=Decimal("100.000000"),
                currency="NGN",
            )

    def test_rejects_inactive_status(self):
        provider = PaymentProviderFactory()
        status = create_status(
            PaymentProviderTransactionStatus.Category.PENDING,
            is_active=False,
        )

        with pytest.raises(ValidationError, match="inactive"):
            create_payment_provider_transaction(
                reference="PAY-CREATE-006",
                provider=provider,
                status=status,
                amount=Decimal("100.000000"),
                currency="NGN",
            )

    def test_rejects_duplicate_reference(self):
        existing = create_transaction()

        with pytest.raises(ValidationError, match="reference"):
            create_payment_provider_transaction(
                reference=existing.reference,
                provider=existing.provider,
                status=existing.status,
                amount=Decimal("100.000000"),
                currency="NGN",
            )

    def test_rejects_duplicate_external_transaction_id_for_provider(self):
        existing = create_transaction(external_transaction_id="external-duplicate")

        with pytest.raises(ValidationError, match="external_transaction_id"):
            create_payment_provider_transaction(
                reference="PAY-CREATE-007",
                provider=existing.provider,
                status=existing.status,
                amount=Decimal("100.000000"),
                currency="NGN",
                external_transaction_id="external-duplicate",
            )

    def test_rejects_invalid_amount(self):
        provider = PaymentProviderFactory()
        status = create_status(PaymentProviderTransactionStatus.Category.PENDING)

        with pytest.raises(ValidationError):
            create_payment_provider_transaction(
                reference="PAY-CREATE-008",
                provider=provider,
                status=status,
                amount=Decimal("0"),
                currency="NGN",
            )

    def test_rejects_invalid_currency(self):
        provider = PaymentProviderFactory()
        status = create_status(PaymentProviderTransactionStatus.Category.PENDING)

        with pytest.raises(ValidationError):
            create_payment_provider_transaction(
                reference="PAY-CREATE-009",
                provider=provider,
                status=status,
                amount=Decimal("100.000000"),
                currency="N1",
            )


@pytest.mark.django_db
class TestUpdatePaymentProviderTransaction:
    def test_updates_allowed_fields(self):
        transaction_instance = create_transaction()

        updated = update_payment_provider_transaction(
            transaction_id=transaction_instance.pk,
            updates={
                "description": "Updated description",
                "payment_method": "bank transfer",
                "currency": "usd",
                "amount": Decimal("2000.000000"),
            },
        )

        assert updated.description == "Updated description"
        assert updated.payment_method == "bank transfer"
        assert updated.currency == "USD"
        assert updated.amount == Decimal("2000.000000")

    def test_rejects_empty_updates(self):
        transaction_instance = create_transaction()

        with pytest.raises(ValidationError, match="updates"):
            update_payment_provider_transaction(
                transaction_id=transaction_instance.pk,
                updates={},
            )

    def test_rejects_non_dictionary_updates(self):
        transaction_instance = create_transaction()

        with pytest.raises(ValidationError, match="updates"):
            update_payment_provider_transaction(
                transaction_id=transaction_instance.pk,
                updates=["description"],
            )

    @pytest.mark.parametrize(
        "field_name",
        [
            "provider",
            "provider_id",
            "provider_account",
            "status",
            "reference",
            "completed_at",
            "failed_at",
            "cancelled_at",
            "expired_at",
            "initiated_at",
        ],
    )
    def test_rejects_protected_fields(self, field_name):
        transaction_instance = create_transaction()

        with pytest.raises(ValidationError, match="Unsupported"):
            update_payment_provider_transaction(
                transaction_id=transaction_instance.pk,
                updates={field_name: None},
            )

    def test_rejects_update_for_missing_transaction(self):
        with pytest.raises(ValidationError, match="not found"):
            update_payment_provider_transaction(
                transaction_id=uuid.uuid4(),
                updates={"description": "Updated"},
            )

    def test_rejects_duplicate_external_transaction_id(self):
        first = create_transaction(external_transaction_id="external-existing")
        second = create_transaction(provider=first.provider)

        with pytest.raises(ValidationError, match="external_transaction_id"):
            update_payment_provider_transaction(
                transaction_id=second.pk,
                updates={"external_transaction_id": "external-existing"},
            )


@pytest.mark.django_db
class TestUpdatePaymentProviderTransactionMetadata:
    def test_merges_metadata_by_default(self):
        transaction_instance = create_transaction(
            metadata={"source": "web", "attempt": 1}
        )

        updated = update_payment_provider_transaction_metadata(
            transaction_id=transaction_instance.pk,
            metadata={"attempt": 2, "channel": "checkout"},
        )

        assert updated.metadata == {
            "source": "web",
            "attempt": 2,
            "channel": "checkout",
        }

    def test_replaces_metadata_when_merge_is_false(self):
        transaction_instance = create_transaction(
            metadata={"source": "web", "attempt": 1}
        )

        updated = update_payment_provider_transaction_metadata(
            transaction_id=transaction_instance.pk,
            metadata={"channel": "mobile"},
            merge=False,
        )

        assert updated.metadata == {"channel": "mobile"}

    def test_rejects_non_dictionary_metadata(self):
        transaction_instance = create_transaction()

        with pytest.raises(ValidationError, match="metadata"):
            update_payment_provider_transaction_metadata(
                transaction_id=transaction_instance.pk,
                metadata=["invalid"],
            )

    def test_rejects_update_for_missing_transaction(self):
        with pytest.raises(ValidationError, match="not found"):
            update_payment_provider_transaction_metadata(
                transaction_id=uuid.uuid4(),
                metadata={"source": "web"},
            )


@pytest.mark.django_db
class TestAssignPaymentProviderTransactionAccount:
    def test_rejects_missing_provider_account(self):
        transaction_instance = create_transaction()

        with pytest.raises(ValidationError, match="provider_account"):
            assign_payment_provider_transaction_account(
                transaction_id=transaction_instance.pk,
                provider_account=None,
            )

    def test_rejects_assignment_for_missing_transaction(self):
        provider_account = object()

        with pytest.raises(ValidationError, match="not found"):
            assign_payment_provider_transaction_account(
                transaction_id=uuid.uuid4(),
                provider_account=provider_account,
            )


@pytest.mark.django_db
class TestChangePaymentProviderTransactionStatus:
    def test_changes_status_by_transaction_id(self):
        transaction_instance = create_transaction()
        processing_status = create_status(
            PaymentProviderTransactionStatus.Category.PROCESSING
        )
        timestamp = timezone.now()

        updated = change_payment_provider_transaction_status(
            transaction_id=transaction_instance.pk,
            status=processing_status,
            timestamp=timestamp,
        )

        assert updated.status == processing_status
        assert updated.processing_started_at == timestamp
        assert updated.completed_at is None
        assert updated.failed_at is None

    def test_changes_status_by_reference(self):
        transaction_instance = create_transaction()
        processing_status = create_status(
            PaymentProviderTransactionStatus.Category.PROCESSING
        )

        updated = change_payment_provider_transaction_status(
            reference=transaction_instance.reference,
            status=processing_status,
        )

        assert updated.status == processing_status

    def test_rejects_missing_status(self):
        transaction_instance = create_transaction()

        with pytest.raises(ValidationError, match="status"):
            change_payment_provider_transaction_status(
                transaction_id=transaction_instance.pk,
                status=None,
            )

    def test_rejects_inactive_status(self):
        transaction_instance = create_transaction()
        inactive_status = create_status(
            PaymentProviderTransactionStatus.Category.PROCESSING,
            is_active=False,
        )

        with pytest.raises(ValidationError, match="inactive"):
            change_payment_provider_transaction_status(
                transaction_id=transaction_instance.pk,
                status=inactive_status,
            )

    def test_rejects_missing_transaction_identifier(self):
        status = create_status(PaymentProviderTransactionStatus.Category.PROCESSING)

        with pytest.raises(ValidationError, match="transaction"):
            change_payment_provider_transaction_status(status=status)

    def test_rejects_missing_transaction(self):
        status = create_status(PaymentProviderTransactionStatus.Category.PROCESSING)

        with pytest.raises(ValidationError, match="not found"):
            change_payment_provider_transaction_status(
                transaction_id=uuid.uuid4(),
                status=status,
            )

    def test_rejects_status_owned_by_another_provider(self):
        transaction_instance = create_transaction()
        other_provider = PaymentProviderFactory()
        status = create_status(
            PaymentProviderTransactionStatus.Category.PROCESSING,
            provider=other_provider,
        )

        with pytest.raises(ValidationError, match="different provider"):
            change_payment_provider_transaction_status(
                transaction_id=transaction_instance.pk,
                status=status,
            )

    def test_rejects_transition_from_terminal_transaction(self):
        provider = PaymentProviderFactory()
        success_status = create_status(
            PaymentProviderTransactionStatus.Category.SUCCESS
        )
        initiated_at = timezone.now() - timedelta(minutes=2)
        completed_at = timezone.now()

        transaction_instance = create_transaction(
            provider=provider,
            status=success_status,
            initiated_at=initiated_at,
            completed_at=completed_at,
        )
        processing_status = create_status(
            PaymentProviderTransactionStatus.Category.PROCESSING
        )

        with pytest.raises(ValidationError, match="terminal"):
            change_payment_provider_transaction_status(
                transaction_id=transaction_instance.pk,
                status=processing_status,
            )

    def test_is_idempotent_when_terminal_status_is_unchanged(self):
        success_status = create_status(
            PaymentProviderTransactionStatus.Category.SUCCESS
        )
        transaction_instance = create_transaction(
            status=success_status,
            completed_at=timezone.now(),
        )

        result = change_payment_provider_transaction_status(
            transaction_id=transaction_instance.pk,
            status=success_status,
        )

        assert result.pk == transaction_instance.pk
        assert result.status == success_status


@pytest.mark.django_db
class TestMarkPaymentProviderTransactionProcessing:
    def test_marks_transaction_as_processing(self):
        transaction_instance = create_transaction()
        processing_status = create_status(
            PaymentProviderTransactionStatus.Category.PROCESSING
        )
        timestamp = timezone.now()

        result = mark_payment_provider_transaction_processing(
            transaction_id=transaction_instance.pk,
            timestamp=timestamp,
        )

        assert result.status.category == PaymentProviderTransactionStatus.Category.PROCESSING
        assert result.processing_started_at == timestamp
        assert result.completed_at is None

    def test_rejects_missing_transaction_identifier(self):
        with pytest.raises(ValidationError, match="transaction"):
            mark_payment_provider_transaction_processing()

    def test_rejects_missing_transaction(self):
        with pytest.raises(ValidationError, match="not found"):
            mark_payment_provider_transaction_processing(
                transaction_id=uuid.uuid4()
            )

    def test_rejects_terminal_transaction(self):
        success_status = create_status(
            PaymentProviderTransactionStatus.Category.SUCCESS
        )
        transaction_instance = create_transaction(
            status=success_status,
            completed_at=timezone.now(),
        )
        create_status(PaymentProviderTransactionStatus.Category.PROCESSING)

        with pytest.raises(ValidationError, match="terminal"):
            mark_payment_provider_transaction_processing(
                transaction_id=transaction_instance.pk
            )

    def test_rejects_when_no_processing_status_is_configured(self):
        transaction_instance = create_transaction()

        with pytest.raises(ValidationError, match="processing status"):
            mark_payment_provider_transaction_processing(
                transaction_id=transaction_instance.pk
            )


@pytest.mark.django_db
class TestCompletePaymentProviderTransaction:
    def test_completes_transaction(self):
        transaction_instance = create_transaction()
        success_status = create_status(
            PaymentProviderTransactionStatus.Category.SUCCESS
        )
        timestamp = timezone.now()

        result = complete_payment_provider_transaction(
            transaction_id=transaction_instance.pk,
            status=success_status,
            timestamp=timestamp,
        )

        assert result.status == success_status
        assert result.completed_at == timestamp
        assert result.failed_at is None
        assert result.cancelled_at is None
        assert result.expired_at is None

    def test_completes_transaction_by_reference(self):
        transaction_instance = create_transaction()
        success_status = create_status(
            PaymentProviderTransactionStatus.Category.SUCCESS
        )

        result = complete_payment_provider_transaction(
            reference=transaction_instance.reference,
            status=success_status,
        )

        assert result.status == success_status
        assert result.completed_at is not None

    def test_rejects_non_success_status(self):
        transaction_instance = create_transaction()
        pending_status = create_status(
            PaymentProviderTransactionStatus.Category.PENDING
        )

        with pytest.raises(ValidationError, match="successful"):
            complete_payment_provider_transaction(
                transaction_id=transaction_instance.pk,
                status=pending_status,
            )

    def test_rejects_missing_transaction_identifier(self):
        success_status = create_status(
            PaymentProviderTransactionStatus.Category.SUCCESS
        )

        with pytest.raises(ValidationError, match="transaction"):
            complete_payment_provider_transaction(status=success_status)

    def test_rejects_missing_transaction(self):
        success_status = create_status(
            PaymentProviderTransactionStatus.Category.SUCCESS
        )

        with pytest.raises(ValidationError, match="not found"):
            complete_payment_provider_transaction(
                transaction_id=uuid.uuid4(),
                status=success_status,
            )

    def test_is_idempotent_for_same_success_status(self):
        success_status = create_status(
            PaymentProviderTransactionStatus.Category.SUCCESS
        )
        transaction_instance = create_transaction(
            status=success_status,
            completed_at=timezone.now(),
        )

        result = complete_payment_provider_transaction(
            transaction_id=transaction_instance.pk,
            status=success_status,
        )

        assert result.pk == transaction_instance.pk
        assert result.status == success_status

    def test_rejects_completion_with_different_terminal_status(self):
        failure_status = create_status(
            PaymentProviderTransactionStatus.Category.FAILURE
        )
        transaction_instance = create_transaction(
            status=failure_status,
            failed_at=timezone.now(),
            failure_code="DECLINED",
        )
        success_status = create_status(
            PaymentProviderTransactionStatus.Category.SUCCESS
        )

        with pytest.raises(ValidationError, match="terminal"):
            complete_payment_provider_transaction(
                transaction_id=transaction_instance.pk,
                status=success_status,
            )


@pytest.mark.django_db
class TestFailPaymentProviderTransaction:
    def test_fails_transaction_with_failure_code(self):
        transaction_instance = create_transaction()
        failure_status = create_status(
            PaymentProviderTransactionStatus.Category.FAILURE
        )
        timestamp = timezone.now()

        result = fail_payment_provider_transaction(
            transaction_id=transaction_instance.pk,
            status=failure_status,
            failure_code="INSUFFICIENT_FUNDS",
            timestamp=timestamp,
        )

        assert result.status == failure_status
        assert result.failed_at == timestamp
        assert result.failure_code == "INSUFFICIENT_FUNDS"
        assert result.completed_at is None

    def test_fails_transaction_with_failure_message(self):
        transaction_instance = create_transaction()
        failure_status = create_status(
            PaymentProviderTransactionStatus.Category.FAILURE
        )

        result = fail_payment_provider_transaction(
            transaction_id=transaction_instance.pk,
            status=failure_status,
            failure_message="Payment was declined.",
        )

        assert result.failed_at is not None
        assert result.failure_message == "Payment was declined."

    def test_rejects_non_failure_status(self):
        transaction_instance = create_transaction()
        pending_status = create_status(
            PaymentProviderTransactionStatus.Category.PENDING
        )

        with pytest.raises(ValidationError, match="failure"):
            fail_payment_provider_transaction(
                transaction_id=transaction_instance.pk,
                status=pending_status,
                failure_code="DECLINED",
            )

    def test_rejects_missing_failure_details(self):
        transaction_instance = create_transaction()
        failure_status = create_status(
            PaymentProviderTransactionStatus.Category.FAILURE
        )

        with pytest.raises(ValidationError, match="failure"):
            fail_payment_provider_transaction(
                transaction_id=transaction_instance.pk,
                status=failure_status,
            )

    def test_rejects_missing_transaction_identifier(self):
        failure_status = create_status(
            PaymentProviderTransactionStatus.Category.FAILURE
        )

        with pytest.raises(ValidationError, match="transaction"):
            fail_payment_provider_transaction(
                status=failure_status,
                failure_code="DECLINED",
            )

    def test_is_idempotent_for_same_failure_status(self):
        failure_status = create_status(
            PaymentProviderTransactionStatus.Category.FAILURE
        )
        transaction_instance = create_transaction(
            status=failure_status,
            failed_at=timezone.now(),
            failure_code="DECLINED",
        )

        result = fail_payment_provider_transaction(
            transaction_id=transaction_instance.pk,
            status=failure_status,
        )

        assert result.pk == transaction_instance.pk
        assert result.status == failure_status

    def test_rejects_failure_after_another_terminal_outcome(self):
        success_status = create_status(
            PaymentProviderTransactionStatus.Category.SUCCESS
        )
        transaction_instance = create_transaction(
            status=success_status,
            completed_at=timezone.now(),
        )
        failure_status = create_status(
            PaymentProviderTransactionStatus.Category.FAILURE
        )

        with pytest.raises(ValidationError, match="terminal"):
            fail_payment_provider_transaction(
                transaction_id=transaction_instance.pk,
                status=failure_status,
                failure_code="DECLINED",
            )


@pytest.mark.django_db
class TestCancelPaymentProviderTransaction:
    def test_cancels_transaction(self):
        transaction_instance = create_transaction()
        cancelled_status = create_status(
            PaymentProviderTransactionStatus.Category.CANCELLED
        )
        timestamp = timezone.now()

        result = cancel_payment_provider_transaction(
            transaction_id=transaction_instance.pk,
            status=cancelled_status,
            timestamp=timestamp,
        )

        assert result.status == cancelled_status
        assert result.cancelled_at == timestamp
        assert result.completed_at is None
        assert result.failed_at is None
        assert result.expired_at is None

    def test_rejects_wrong_status_category(self):
        transaction_instance = create_transaction()
        pending_status = create_status(
            PaymentProviderTransactionStatus.Category.PENDING
        )

        with pytest.raises(ValidationError, match="cancelled"):
            cancel_payment_provider_transaction(
                transaction_id=transaction_instance.pk,
                status=pending_status,
            )

    def test_rejects_inactive_status(self):
        transaction_instance = create_transaction()
        status = create_status(
            PaymentProviderTransactionStatus.Category.CANCELLED,
            is_active=False,
        )

        with pytest.raises(ValidationError, match="inactive"):
            cancel_payment_provider_transaction(
                transaction_id=transaction_instance.pk,
                status=status,
            )

    def test_is_idempotent_for_same_cancelled_status(self):
        cancelled_status = create_status(
            PaymentProviderTransactionStatus.Category.CANCELLED
        )
        transaction_instance = create_transaction(
            status=cancelled_status,
            cancelled_at=timezone.now(),
        )

        result = cancel_payment_provider_transaction(
            transaction_id=transaction_instance.pk,
            status=cancelled_status,
        )

        assert result.pk == transaction_instance.pk


@pytest.mark.django_db
class TestExpirePaymentProviderTransaction:
    def test_expires_transaction(self):
        transaction_instance = create_transaction()
        expired_status = create_status(
            PaymentProviderTransactionStatus.Category.EXPIRED
        )
        timestamp = timezone.now()

        result = expire_payment_provider_transaction(
            transaction_id=transaction_instance.pk,
            status=expired_status,
            timestamp=timestamp,
        )

        assert result.status == expired_status
        assert result.expired_at == timestamp
        assert result.completed_at is None
        assert result.failed_at is None
        assert result.cancelled_at is None

    def test_rejects_wrong_status_category(self):
        transaction_instance = create_transaction()
        pending_status = create_status(
            PaymentProviderTransactionStatus.Category.PENDING
        )

        with pytest.raises(ValidationError, match="expired"):
            expire_payment_provider_transaction(
                transaction_id=transaction_instance.pk,
                status=pending_status,
            )

    def test_rejects_inactive_status(self):
        transaction_instance = create_transaction()
        status = create_status(
            PaymentProviderTransactionStatus.Category.EXPIRED,
            is_active=False,
        )

        with pytest.raises(ValidationError, match="inactive"):
            expire_payment_provider_transaction(
                transaction_id=transaction_instance.pk,
                status=status,
            )

    def test_is_idempotent_for_same_expired_status(self):
        expired_status = create_status(
            PaymentProviderTransactionStatus.Category.EXPIRED
        )
        transaction_instance = create_transaction(
            status=expired_status,
            expired_at=timezone.now(),
        )

        result = expire_payment_provider_transaction(
            transaction_id=transaction_instance.pk,
            status=expired_status,
        )

        assert result.pk == transaction_instance.pk


@pytest.mark.django_db
class TestRecordPaymentProviderTransactionResponse:
    def test_records_provider_response(self):
        transaction_instance = create_transaction()

        result = record_payment_provider_transaction_response(
            transaction_id=transaction_instance.pk,
            response_code="00",
            response_message="Approved",
        )

        assert result.provider_response_code == "00"
        assert result.provider_response_message == "Approved"

    def test_merges_response_metadata(self):
        transaction_instance = create_transaction(
            metadata={"source": "checkout"}
        )

        result = record_payment_provider_transaction_response(
            transaction_id=transaction_instance.pk,
            response_code="00",
            response_message="Approved",
            metadata={"provider_reference": "provider-001"},
        )

        assert result.metadata == {
            "source": "checkout",
            "provider_reference": "provider-001",
        }

    def test_preserves_response_fields_when_none_is_passed(self):
        transaction_instance = create_transaction(
            provider_response_code="00",
            provider_response_message="Approved",
        )

        result = record_payment_provider_transaction_response(
            transaction_id=transaction_instance.pk,
            response_code=None,
            response_message=None,
        )

        assert result.provider_response_code == "00"
        assert result.provider_response_message == "Approved"

    def test_rejects_non_dictionary_metadata(self):
        transaction_instance = create_transaction()

        with pytest.raises(ValidationError, match="metadata"):
            record_payment_provider_transaction_response(
                transaction_id=transaction_instance.pk,
                metadata=["invalid"],
            )

    def test_rejects_missing_transaction(self):
        with pytest.raises(ValidationError, match="not found"):
            record_payment_provider_transaction_response(
                transaction_id=uuid.uuid4(),
                response_code="00",
            )


@pytest.mark.django_db
class TestGetOrCreatePaymentProviderTransaction:
    def test_returns_existing_transaction(self):
        transaction_instance = create_transaction()

        result, created = get_or_create_payment_provider_transaction(
            reference=transaction_instance.reference,
            defaults={},
        )

        assert result.pk == transaction_instance.pk
        assert created is False

    def test_creates_transaction_when_reference_does_not_exist(self):
        provider = PaymentProviderFactory()
        status = create_status(PaymentProviderTransactionStatus.Category.PENDING)

        result, created = get_or_create_payment_provider_transaction(
            reference="PAY-GET-OR-CREATE-001",
            defaults={
                "provider": provider,
                "status": status,
                "amount": Decimal("350.000000"),
                "currency": "NGN",
            },
        )

        assert created is True
        assert result.reference == "PAY-GET-OR-CREATE-001"
        assert result.provider == provider

    def test_rejects_non_dictionary_defaults_when_creation_is_needed(self):
        with pytest.raises(ValidationError, match="defaults"):
            get_or_create_payment_provider_transaction(
                reference="PAY-GET-OR-CREATE-002",
                defaults=None,
            )


@pytest.mark.django_db
class TestRetrievePaymentProviderTransaction:
    def test_retrieves_transaction_by_id(self):
        transaction_instance = create_transaction()

        result = retrieve_payment_provider_transaction(
            transaction_id=transaction_instance.pk
        )

        assert result.pk == transaction_instance.pk

    def test_returns_none_for_unknown_id(self):
        assert (
            retrieve_payment_provider_transaction(
                transaction_id=uuid.uuid4()
            )
            is None
        )

    def test_retrieves_transaction_by_reference(self):
        transaction_instance = create_transaction()

        result = retrieve_payment_provider_transaction_by_reference(
            reference=f" {transaction_instance.reference} "
        )

        assert result.pk == transaction_instance.pk

    def test_retrieves_transaction_by_external_id(self):
        transaction_instance = create_transaction(
            external_transaction_id="external-retrieve-001"
        )

        result = retrieve_payment_provider_transaction_by_external_id(
            provider_id=transaction_instance.provider_id,
            external_transaction_id=" external-retrieve-001 ",
        )

        assert result.pk == transaction_instance.pk

    def test_retrieves_transaction_by_idempotency_key(self):
        transaction_instance = create_transaction(
            idempotency_key="idempotency-retrieve-001"
        )

        result = retrieve_payment_provider_transaction_by_idempotency_key(
            provider_account_id=transaction_instance.provider_account_id,
            idempotency_key="idempotency-retrieve-001",
        )

        assert result is None

    def test_retrieves_transactions_using_filters(self):
        provider = PaymentProviderFactory()
        transaction_instance = create_transaction(
            provider=provider,
            customer_reference="customer-filter-001",
        )
        create_transaction(customer_reference="customer-filter-002")

        results = retrieve_payment_provider_transactions(
            provider_id=provider.pk,
            customer_reference="customer-filter-001",
        )

        assert list(results) == [transaction_instance]


@pytest.mark.django_db
class TestCalculatePaymentProviderTransactionNetAmount:
    def test_returns_settlement_amount_when_available(self):
        transaction_instance = create_transaction(
            amount=Decimal("100.000000"),
            settlement_amount=Decimal("145000.000000"),
            exchange_rate=Decimal("1500.0000000000"),
        )

        result = calculate_payment_provider_transaction_net_amount(
            transaction=transaction_instance
        )

        assert result == Decimal("145000.000000")

    def test_calculates_amount_using_exchange_rate(self):
        transaction_instance = create_transaction(
            amount=Decimal("100.000000"),
            exchange_rate=Decimal("1500.0000000000"),
        )

        result = calculate_payment_provider_transaction_net_amount(
            transaction=transaction_instance
        )

        assert result == Decimal("150000.000000")

    def test_returns_original_amount_without_conversion_details(self):
        transaction_instance = create_transaction(
            amount=Decimal("100.000000"),
            exchange_rate=None,
            settlement_amount=None,
        )

        result = calculate_payment_provider_transaction_net_amount(
            transaction=transaction_instance
        )

        assert result == Decimal("100.000000")

    def test_rejects_missing_transaction(self):
        with pytest.raises(ValidationError, match="transaction"):
            calculate_payment_provider_transaction_net_amount(
                transaction=None
            )