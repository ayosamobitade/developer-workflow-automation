from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction import (
    PaymentProviderTransaction,
)
from core.finance.payment_providers.selectors.provider_transactions.payment_provider_transaction_selector import (
    get_payment_provider_transaction_by_external_id,
    get_payment_provider_transaction_by_id,
    get_payment_provider_transaction_by_idempotency_key,
    get_payment_provider_transaction_by_reference,
    get_payment_provider_transaction_for_update,
    get_payment_provider_transactions,
)


def _validate_transaction_identity(
    *,
    reference=None,
    provider_id=None,
    external_transaction_id=None,
    provider_account_id=None,
    idempotency_key=None,
    exclude_transaction_id=None,
):
    """
    Validate transaction identity values against existing transactions.

    Database constraints remain the final protection against concurrent
    duplicate creation.
    """
    if reference:
        existing = get_payment_provider_transaction_by_reference(
            reference=reference
        )
        if existing and existing.pk != exclude_transaction_id:
            raise ValidationError(
                {"reference": "A transaction with this reference already exists."}
            )

    if provider_id is not None and external_transaction_id:
        existing = get_payment_provider_transaction_by_external_id(
            provider_id=provider_id,
            external_transaction_id=external_transaction_id,
        )
        if existing and existing.pk != exclude_transaction_id:
            raise ValidationError(
                {
                    "external_transaction_id": (
                        "This external transaction ID is already registered "
                        "for the selected provider."
                    )
                }
            )

    if provider_account_id is not None and idempotency_key:
        existing = get_payment_provider_transaction_by_idempotency_key(
            provider_account_id=provider_account_id,
            idempotency_key=idempotency_key,
        )
        if existing and existing.pk != exclude_transaction_id:
            raise ValidationError(
                {
                    "idempotency_key": (
                        "This idempotency key has already been used for "
                        "the selected provider account."
                    )
                }
            )


def _get_transaction_for_update(
    *,
    transaction_id=None,
    reference=None,
):
    """Retrieve and lock a transaction before a state-changing operation."""
    transaction_instance = get_payment_provider_transaction_for_update(
        transaction_id=transaction_id,
        reference=reference,
    )

    if transaction_instance is None:
        raise ValidationError(
            {"transaction": "The requested payment provider transaction was not found."}
        )

    return transaction_instance


def _get_status_category(status):
    """Return a normalized status category."""
    return status.category


def _is_terminal_status(status):
    return bool(status.is_terminal)


def _apply_status_lifecycle(
    *,
    transaction_instance,
    status,
    failure_code=None,
    failure_message=None,
    timestamp=None,
):
    """
    Apply lifecycle timestamps and failure details for a target status.

    The model's clean() method remains responsible for validating the final
    combination of status, timestamps, and failure details.
    """
    now = timestamp or timezone.now()
    category = _get_status_category(status)

    if category == status.Category.SUCCESS or status.is_success:
        transaction_instance.completed_at = now
        transaction_instance.failed_at = None
        transaction_instance.cancelled_at = None
        transaction_instance.expired_at = None
        transaction_instance.failure_code = ""
        transaction_instance.failure_message = ""

    elif category == status.Category.FAILURE or status.is_failure:
        transaction_instance.failed_at = now
        transaction_instance.completed_at = None
        transaction_instance.cancelled_at = None
        transaction_instance.expired_at = None

        if failure_code is not None:
            transaction_instance.failure_code = failure_code

        if failure_message is not None:
            transaction_instance.failure_message = failure_message

        if not transaction_instance.failure_code and not transaction_instance.failure_message:
            raise ValidationError(
                {
                    "failure_message": (
                        "A failed transaction must include a failure code or message."
                    )
                }
            )

    elif category == status.Category.CANCELLED:
        transaction_instance.cancelled_at = now
        transaction_instance.completed_at = None
        transaction_instance.failed_at = None
        transaction_instance.expired_at = None
        transaction_instance.failure_code = ""
        transaction_instance.failure_message = ""

    elif category == status.Category.EXPIRED:
        transaction_instance.expired_at = now
        transaction_instance.completed_at = None
        transaction_instance.failed_at = None
        transaction_instance.cancelled_at = None
        transaction_instance.failure_code = ""
        transaction_instance.failure_message = ""

    else:
        if status.is_terminal:
            raise ValidationError(
                {
                    "status": (
                        "The selected terminal status does not have a supported "
                        "transaction lifecycle outcome."
                    )
                }
            )

        transaction_instance.completed_at = None
        transaction_instance.failed_at = None
        transaction_instance.cancelled_at = None
        transaction_instance.expired_at = None

        if category == status.Category.PROCESSING:
            if transaction_instance.processing_started_at is None:
                transaction_instance.processing_started_at = now

        if category == status.Category.PENDING:
            transaction_instance.processing_started_at = None

        transaction_instance.failure_code = ""
        transaction_instance.failure_message = ""

    transaction_instance.status = status


def _save_transaction(transaction_instance):
    """Run model validation and persist a transaction."""
    transaction_instance.full_clean()
    transaction_instance.save()
    return transaction_instance


@transaction.atomic
def create_payment_provider_transaction(
    *,
    reference,
    provider,
    status,
    amount,
    currency,
    transaction_type=PaymentProviderTransaction.TransactionType.PAYMENT,
    environment=PaymentProviderTransaction.Environment.TEST,
    provider_account=None,
    external_transaction_id="",
    idempotency_key="",
    exchange_rate=None,
    settlement_amount=None,
    settlement_currency="",
    customer_reference="",
    description="",
    payment_method="",
    initiated_at=None,
    processing_started_at=None,
    completed_at=None,
    failed_at=None,
    cancelled_at=None,
    expired_at=None,
    failure_code="",
    failure_message="",
    provider_response_code="",
    provider_response_message="",
    metadata=None,
):
    """
    Create and validate a payment provider transaction.

    The supplied status must be an active initial or otherwise valid
    non-terminal status. Terminal transactions should be created through
    an explicit business workflow only when their lifecycle timestamps and
    failure details are supplied consistently.
    """
    if provider is None:
        raise ValidationError({"provider": "A payment provider is required."})

    if status is None:
        raise ValidationError({"status": "A transaction status is required."})

    if not status.is_active:
        raise ValidationError(
            {"status": "An inactive transaction status cannot be assigned."}
        )

    if metadata is None:
        metadata = {}

    _validate_transaction_identity(
        reference=reference,
        provider_id=provider.pk,
        external_transaction_id=external_transaction_id,
        provider_account_id=(
            provider_account.pk if provider_account is not None else None
        ),
        idempotency_key=idempotency_key,
    )

    transaction_instance = PaymentProviderTransaction(
        reference=reference,
        provider=provider,
        provider_account=provider_account,
        status=status,
        transaction_type=transaction_type,
        environment=environment,
        amount=amount,
        currency=currency,
        external_transaction_id=external_transaction_id,
        idempotency_key=idempotency_key,
        exchange_rate=exchange_rate,
        settlement_amount=settlement_amount,
        settlement_currency=settlement_currency,
        customer_reference=customer_reference,
        description=description,
        payment_method=payment_method,
        initiated_at=initiated_at or timezone.now(),
        processing_started_at=processing_started_at,
        completed_at=completed_at,
        failed_at=failed_at,
        cancelled_at=cancelled_at,
        expired_at=expired_at,
        failure_code=failure_code,
        failure_message=failure_message,
        provider_response_code=provider_response_code,
        provider_response_message=provider_response_message,
        metadata=metadata,
    )

    try:
        return _save_transaction(transaction_instance)
    except IntegrityError as exc:
        raise ValidationError(
            {
                "transaction": (
                    "The transaction could not be created because one or more "
                    "unique transaction identifiers already exist."
                )
            }
        ) from exc


@transaction.atomic
def update_payment_provider_transaction(
    *,
    transaction_id,
    updates,
):
    """
    Update permitted transaction fields while holding a row-level lock.

    Provider, provider account, status, reference, and lifecycle fields are
    intentionally excluded. Those changes must use dedicated service
    operations so that transaction identity and lifecycle rules are enforced.
    """
    if not isinstance(updates, dict) or not updates:
        raise ValidationError(
            {"updates": "Provide a non-empty dictionary of transaction updates."}
        )

    transaction_instance = _get_transaction_for_update(
        transaction_id=transaction_id
    )

    allowed_fields = {
        "external_transaction_id",
        "idempotency_key",
        "transaction_type",
        "environment",
        "amount",
        "currency",
        "exchange_rate",
        "settlement_amount",
        "settlement_currency",
        "customer_reference",
        "description",
        "payment_method",
        "failure_code",
        "failure_message",
        "provider_response_code",
        "provider_response_message",
        "metadata",
    }

    unsupported_fields = set(updates) - allowed_fields
    if unsupported_fields:
        raise ValidationError(
            {
                "updates": (
                    "Unsupported transaction fields: "
                    + ", ".join(sorted(unsupported_fields))
                )
            }
        )

    for field_name, value in updates.items():
        setattr(transaction_instance, field_name, value)

    _validate_transaction_identity(
        reference=transaction_instance.reference,
        provider_id=transaction_instance.provider_id,
        external_transaction_id=transaction_instance.external_transaction_id,
        provider_account_id=transaction_instance.provider_account_id,
        idempotency_key=transaction_instance.idempotency_key,
        exclude_transaction_id=transaction_instance.pk,
    )

    try:
        return _save_transaction(transaction_instance)
    except IntegrityError as exc:
        raise ValidationError(
            {
                "transaction": (
                    "The transaction update conflicts with an existing "
                    "transaction identifier."
                )
            }
        ) from exc


@transaction.atomic
def update_payment_provider_transaction_metadata(
    *,
    transaction_id,
    metadata,
    merge=True,
):
    """Replace or merge a transaction's non-sensitive metadata."""
    if not isinstance(metadata, dict):
        raise ValidationError(
            {"metadata": "Transaction metadata must be a dictionary."}
        )

    transaction_instance = _get_transaction_for_update(
        transaction_id=transaction_id
    )

    if merge:
        current_metadata = transaction_instance.metadata or {}
        transaction_instance.metadata = {
            **current_metadata,
            **metadata,
        }
    else:
        transaction_instance.metadata = metadata

    return _save_transaction(transaction_instance)


@transaction.atomic
def assign_payment_provider_transaction_account(
    *,
    transaction_id,
    provider_account,
):
    """Assign a compatible provider account to a transaction."""
    if provider_account is None:
        raise ValidationError(
            {"provider_account": "A provider account is required."}
        )

    transaction_instance = _get_transaction_for_update(
        transaction_id=transaction_id
    )

    if transaction_instance.is_terminal:
        raise ValidationError(
            {"transaction": "A terminal transaction cannot change provider account."}
        )

    transaction_instance.provider_account = provider_account
    return _save_transaction(transaction_instance)


@transaction.atomic
def change_payment_provider_transaction_status(
    *,
    status,
    transaction_id=None,
    reference=None,
    failure_code=None,
    failure_message=None,
    timestamp=None,
):
    """
    Change a transaction's lifecycle status.

    The transaction is locked before its current state is inspected. Terminal
    transactions cannot be moved to a different status.
    """
    if status is None:
        raise ValidationError({"status": "A transaction status is required."})

    if not status.is_active:
        raise ValidationError(
            {"status": "An inactive transaction status cannot be assigned."}
        )

    if transaction_id is None and not reference:
        raise ValidationError(
            {"transaction": "Provide a transaction ID or reference."}
        )

    transaction_instance = _get_transaction_for_update(
        transaction_id=transaction_id,
        reference=reference,
    )

    if transaction_instance.is_terminal:
        if transaction_instance.status_id == status.pk:
            return transaction_instance

        raise ValidationError(
            {"status": "A terminal transaction cannot transition to another status."}
        )

    if (
        status.provider_id is not None
        and status.provider_id != transaction_instance.provider_id
    ):
        raise ValidationError(
            {"status": "The selected status belongs to a different provider."}
        )

    _apply_status_lifecycle(
        transaction_instance=transaction_instance,
        status=status,
        failure_code=failure_code,
        failure_message=failure_message,
        timestamp=timestamp,
    )

    return _save_transaction(transaction_instance)


@transaction.atomic
def mark_payment_provider_transaction_processing(
    *,
    transaction_id=None,
    reference=None,
    timestamp=None,
):
    """Move a transaction into its processing status."""
    from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction_status import (
        PaymentProviderTransactionStatus,
    )

    if transaction_id is None and not reference:
        raise ValidationError(
            {"transaction": "Provide a transaction ID or reference."}
        )

    transaction_instance = _get_transaction_for_update(
        transaction_id=transaction_id,
        reference=reference,
    )

    if transaction_instance.is_terminal:
        raise ValidationError(
            {"transaction": "A terminal transaction cannot enter processing."}
        )

    status = PaymentProviderTransactionStatus.objects.filter(
        category=PaymentProviderTransactionStatus.Category.PROCESSING,
        is_active=True,
    ).filter(
        Q(provider__isnull=True)
        | Q(provider_id=transaction_instance.provider_id)
    ).order_by("display_order", "name").first()

    if status is None:
        raise ValidationError(
            {
                "status": (
                    "No active processing status is configured for this provider."
                )
            }
        )

    _apply_status_lifecycle(
        transaction_instance=transaction_instance,
        status=status,
        timestamp=timestamp,
    )

    return _save_transaction(transaction_instance)


@transaction.atomic
def complete_payment_provider_transaction(
    *,
    status,
    transaction_id=None,
    reference=None,
    timestamp=None,
):
    """Mark a transaction as successfully completed."""
    if status is None or not status.is_success:
        raise ValidationError(
            {"status": "An active successful transaction status is required."}
        )

    if transaction_id is None and not reference:
        raise ValidationError(
            {"transaction": "Provide a transaction ID or reference."}
        )

    transaction_instance = _get_transaction_for_update(
        transaction_id=transaction_id,
        reference=reference,
    )

    if transaction_instance.is_terminal:
        if transaction_instance.status_id == status.pk:
            return transaction_instance

        raise ValidationError(
            {"transaction": "A terminal transaction cannot be completed again."}
        )

    _apply_status_lifecycle(
        transaction_instance=transaction_instance,
        status=status,
        timestamp=timestamp,
    )

    return _save_transaction(transaction_instance)


@transaction.atomic
def fail_payment_provider_transaction(
    *,
    status,
    transaction_id=None,
    reference=None,
    failure_code="",
    failure_message="",
    timestamp=None,
):
    """Mark a transaction as failed with the required failure details."""
    if status is None or not status.is_failure:
        raise ValidationError(
            {"status": "An active failure transaction status is required."}
        )

    if transaction_id is None and not reference:
        raise ValidationError(
            {"transaction": "Provide a transaction ID or reference."}
        )

    if not failure_code and not failure_message:
        raise ValidationError(
            {"failure_message": "A failure code or message is required."}
        )

    transaction_instance = _get_transaction_for_update(
        transaction_id=transaction_id,
        reference=reference,
    )

    if transaction_instance.is_terminal:
        if transaction_instance.status_id == status.pk:
            return transaction_instance

        raise ValidationError(
            {"transaction": "A terminal transaction cannot be failed again."}
        )

    _apply_status_lifecycle(
        transaction_instance=transaction_instance,
        status=status,
        failure_code=failure_code,
        failure_message=failure_message,
        timestamp=timestamp,
    )

    return _save_transaction(transaction_instance)


@transaction.atomic
def cancel_payment_provider_transaction(
    *,
    status,
    transaction_id=None,
    reference=None,
    timestamp=None,
):
    """Cancel a transaction using an active cancelled status."""
    if status is None or status.category != status.Category.CANCELLED:
        raise ValidationError(
            {"status": "A cancelled transaction status is required."}
        )

    if not status.is_active:
        raise ValidationError(
            {"status": "An inactive transaction status cannot be assigned."}
        )

    if transaction_id is None and not reference:
        raise ValidationError(
            {"transaction": "Provide a transaction ID or reference."}
        )

    transaction_instance = _get_transaction_for_update(
        transaction_id=transaction_id,
        reference=reference,
    )

    if transaction_instance.is_terminal:
        if transaction_instance.status_id == status.pk:
            return transaction_instance

        raise ValidationError(
            {"transaction": "A terminal transaction cannot be cancelled."}
        )

    _apply_status_lifecycle(
        transaction_instance=transaction_instance,
        status=status,
        timestamp=timestamp,
    )

    return _save_transaction(transaction_instance)


@transaction.atomic
def expire_payment_provider_transaction(
    *,
    status,
    transaction_id=None,
    reference=None,
    timestamp=None,
):
    """Expire a transaction using an active expired status."""
    if status is None or status.category != status.Category.EXPIRED:
        raise ValidationError(
            {"status": "An expired transaction status is required."}
        )

    if not status.is_active:
        raise ValidationError(
            {"status": "An inactive transaction status cannot be assigned."}
        )

    if transaction_id is None and not reference:
        raise ValidationError(
            {"transaction": "Provide a transaction ID or reference."}
        )

    transaction_instance = _get_transaction_for_update(
        transaction_id=transaction_id,
        reference=reference,
    )

    if transaction_instance.is_terminal:
        if transaction_instance.status_id == status.pk:
            return transaction_instance

        raise ValidationError(
            {"transaction": "A terminal transaction cannot be expired."}
        )

    _apply_status_lifecycle(
        transaction_instance=transaction_instance,
        status=status,
        timestamp=timestamp,
    )

    return _save_transaction(transaction_instance)


@transaction.atomic
def record_payment_provider_transaction_response(
    *,
    transaction_id,
    response_code="",
    response_message="",
    metadata=None,
):
    """Record non-sensitive response information returned by a provider."""
    transaction_instance = _get_transaction_for_update(
        transaction_id=transaction_id
    )

    if response_code is not None:
        transaction_instance.provider_response_code = response_code

    if response_message is not None:
        transaction_instance.provider_response_message = response_message

    if metadata is not None:
        if not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": "Transaction metadata must be a dictionary."}
            )

        transaction_instance.metadata = {
            **(transaction_instance.metadata or {}),
            **metadata,
        }

    return _save_transaction(transaction_instance)


def get_or_create_payment_provider_transaction(
    *,
    reference,
    defaults=None,
):
    """
    Return an existing transaction by reference or create it from defaults.

    The defaults dictionary must contain the required provider, status,
    amount, and currency values when creation is necessary.
    """
    existing = get_payment_provider_transaction_by_reference(
        reference=reference
    )

    if existing is not None:
        return existing, False

    if not isinstance(defaults, dict):
        raise ValidationError(
            {"defaults": "Transaction creation defaults must be a dictionary."}
        )

    creation_data = dict(defaults)
    creation_data["reference"] = reference

    try:
        return create_payment_provider_transaction(**creation_data), True
    except IntegrityError:
        existing = get_payment_provider_transaction_by_reference(
            reference=reference
        )
        if existing is not None:
            return existing, False
        raise


def retrieve_payment_provider_transaction(*, transaction_id):
    """Retrieve a transaction by its primary key."""
    return get_payment_provider_transaction_by_id(
        transaction_id=transaction_id
    )


def retrieve_payment_provider_transaction_by_reference(*, reference):
    """Retrieve a transaction by its platform reference."""
    return get_payment_provider_transaction_by_reference(
        reference=reference
    )


def retrieve_payment_provider_transaction_by_external_id(
    *,
    provider_id,
    external_transaction_id,
):
    """Retrieve a transaction by its provider-assigned transaction ID."""
    return get_payment_provider_transaction_by_external_id(
        provider_id=provider_id,
        external_transaction_id=external_transaction_id,
    )


def retrieve_payment_provider_transaction_by_idempotency_key(
    *,
    provider_account_id,
    idempotency_key,
):
    """Retrieve a transaction by its provider-account idempotency key."""
    return get_payment_provider_transaction_by_idempotency_key(
        provider_account_id=provider_account_id,
        idempotency_key=idempotency_key,
    )


def retrieve_payment_provider_transactions(**filters):
    """Retrieve transactions using the supplied selector filters."""
    return get_payment_provider_transactions(**filters)


def calculate_payment_provider_transaction_net_amount(
    *,
    transaction,
):
    """
    Return the transaction amount expressed in its settlement currency.

    When a settlement amount is recorded, it is authoritative. Otherwise,
    the original amount is returned when no exchange rate is available.
    """
    if transaction is None:
        raise ValidationError({"transaction": "A transaction is required."})

    if transaction.settlement_amount is not None:
        return transaction.settlement_amount

    if transaction.exchange_rate is not None:
        return (transaction.amount * transaction.exchange_rate).quantize(
            Decimal("0.000001")
        )

    return transaction.amount