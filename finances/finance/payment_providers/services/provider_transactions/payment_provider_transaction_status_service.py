from typing import Any

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import QuerySet

from core.finance.payment_providers.models.provider_transactions.payment_provider_transaction_status import (
    PaymentProviderTransactionStatus,
)
from core.finance.payment_providers.selectors.provider_transactions.payment_provider_transaction_status_selector import (
    filter_payment_provider_transaction_statuses,
    get_active_payment_provider_transaction_statuses,
    get_failed_payment_provider_transaction_statuses,
    get_initial_payment_provider_transaction_statuses,
    get_payment_provider_transaction_status_by_code,
    get_payment_provider_transaction_status_by_id,
    get_payment_provider_transaction_status_by_name,
    get_payment_provider_transaction_status_for_update,
    get_payment_provider_transaction_statuses,
    get_payment_provider_transaction_statuses_by_category,
    get_payment_provider_transaction_statuses_by_provider,
    get_successful_payment_provider_transaction_statuses,
    get_terminal_payment_provider_transaction_statuses,
)


STATUS_UPDATE_FIELDS = {
    "code",
    "name",
    "category",
    "description",
    "provider",
    "is_initial",
    "is_success",
    "is_failure",
    "is_terminal",
    "is_active",
    "display_order",
    "metadata",
}


def _normalize_code(code: str) -> str:
    if not isinstance(code, str) or not code.strip():
        raise ValidationError({"code": "A non-empty status code is required."})
    return code.strip().lower()


def _normalize_name(name: str) -> str:
    if not isinstance(name, str) or not name.strip():
        raise ValidationError({"name": "A non-empty status name is required."})
    return name.strip()


def _validate_status_data(data: dict[str, Any]) -> None:
    unknown_fields = set(data) - STATUS_UPDATE_FIELDS
    if unknown_fields:
        raise ValidationError(
            {
                "fields": (
                    "Unsupported transaction status fields: "
                    f"{', '.join(sorted(unknown_fields))}."
                )
            }
        )

    if "code" in data:
        data["code"] = _normalize_code(data["code"])

    if "name" in data:
        data["name"] = _normalize_name(data["name"])

    if "metadata" in data and not isinstance(data["metadata"], dict):
        raise ValidationError(
            {"metadata": "Status metadata must be a dictionary."}
        )


def create_payment_provider_transaction_status(
    *,
    code: str,
    name: str,
    category: str = PaymentProviderTransactionStatus.Category.PENDING,
    description: str = "",
    provider=None,
    is_initial: bool = False,
    is_success: bool = False,
    is_failure: bool = False,
    is_terminal: bool = False,
    is_active: bool = True,
    display_order: int = 0,
    metadata: dict | None = None,
) -> PaymentProviderTransactionStatus:
    """
    Create and validate a transaction status.

    A null provider creates a platform-wide status. A provider-specific status
    is available only within that provider's configuration scope.
    """
    data = {
        "code": code,
        "name": name,
        "category": category,
        "description": description,
        "provider": provider,
        "is_initial": is_initial,
        "is_success": is_success,
        "is_failure": is_failure,
        "is_terminal": is_terminal,
        "is_active": is_active,
        "display_order": display_order,
        "metadata": {} if metadata is None else metadata,
    }
    _validate_status_data(data)

    try:
        with transaction.atomic():
            status = PaymentProviderTransactionStatus(**data)
            status.full_clean()
            status.save()
            return status
    except IntegrityError as exc:
        raise ValidationError(
            {"code": "A transaction status with this code already exists."}
        ) from exc


def update_payment_provider_transaction_status(
    status_id,
    *,
    updated_by=None,
    **changes,
) -> PaymentProviderTransactionStatus:
    """
    Update a transaction status using row-level locking.

    Only explicitly supported model fields can be changed. The model's own
    validation remains authoritative for lifecycle and category consistency.
    """
    del updated_by

    _validate_status_data(changes)

    if not changes:
        status = get_payment_provider_transaction_status_by_id(status_id)
        if status is None:
            raise ValidationError(
                {"status_id": "The requested transaction status does not exist."}
            )
        return status

    try:
        with transaction.atomic():
            status = get_payment_provider_transaction_status_for_update(
                status_id=status_id
            )
            if status is None:
                raise ValidationError(
                    {"status_id": "The requested transaction status does not exist."}
                )

            for field, value in changes.items():
                setattr(status, field, value)

            status.full_clean()
            status.save()
            return status
    except IntegrityError as exc:
        if "code" in changes:
            raise ValidationError(
                {"code": "A transaction status with this code already exists."}
            ) from exc
        raise ValidationError(
            "The transaction status could not be updated because it conflicts "
            "with an existing database constraint."
        ) from exc


def activate_payment_provider_transaction_status(
    status_id,
) -> PaymentProviderTransactionStatus:
    """Activate a transaction status for transaction processing."""
    with transaction.atomic():
        status = get_payment_provider_transaction_status_for_update(
            status_id=status_id
        )
        if status is None:
            raise ValidationError(
                {"status_id": "The requested transaction status does not exist."}
            )

        if status.is_active:
            return status

        status.activate()
        return status


def deactivate_payment_provider_transaction_status(
    status_id,
) -> PaymentProviderTransactionStatus:
    """Deactivate a transaction status without deleting its history."""
    with transaction.atomic():
        status = get_payment_provider_transaction_status_for_update(
            status_id=status_id
        )
        if status is None:
            raise ValidationError(
                {"status_id": "The requested transaction status does not exist."}
            )

        if not status.is_active:
            return status

        status.deactivate()
        return status


def delete_payment_provider_transaction_status(status_id) -> None:
    """
    Permanently delete a transaction status.

    Prefer deactivation when a status may already be referenced by transaction
    records. Database relationship constraints determine whether deletion is
    permitted.
    """
    with transaction.atomic():
        status = get_payment_provider_transaction_status_for_update(
            status_id=status_id
        )
        if status is None:
            raise ValidationError(
                {"status_id": "The requested transaction status does not exist."}
            )

        status.delete()


def get_payment_provider_transaction_status(
    status_id,
) -> PaymentProviderTransactionStatus | None:
    """Retrieve a transaction status by primary key."""
    return get_payment_provider_transaction_status_by_id(status_id)


def get_payment_provider_transaction_status_by_status_code(
    code: str,
) -> PaymentProviderTransactionStatus | None:
    """Retrieve a transaction status by its normalized machine-readable code."""
    if not code:
        return None
    return get_payment_provider_transaction_status_by_code(code)


def get_payment_provider_transaction_status_by_status_name(
    name: str,
) -> PaymentProviderTransactionStatus | None:
    """Retrieve a transaction status by its human-readable name."""
    if not name:
        return None
    return get_payment_provider_transaction_status_by_name(name)


def list_payment_provider_transaction_statuses() -> QuerySet:
    """Return all transaction statuses with provider relationships loaded."""
    return get_payment_provider_transaction_statuses()


def list_payment_provider_transaction_statuses_by_provider(
    provider,
    *,
    include_platform_wide: bool = False,
) -> QuerySet:
    """List provider-specific statuses, optionally including platform statuses."""
    return get_payment_provider_transaction_statuses_by_provider(
        provider,
        include_platform_wide=include_platform_wide,
    )


def list_active_payment_provider_transaction_statuses(
    *,
    provider=None,
    category: str | None = None,
    include_platform_wide: bool = True,
) -> QuerySet:
    """List active statuses available to a provider and optional category."""
    return get_active_payment_provider_transaction_statuses(
        provider=provider,
        category=category,
        include_platform_wide=include_platform_wide,
    )


def list_payment_provider_transaction_statuses_by_category(
    category: str,
    *,
    provider=None,
    active_only: bool = False,
    include_platform_wide: bool = True,
) -> QuerySet:
    """List statuses matching a lifecycle category and optional provider scope."""
    return get_payment_provider_transaction_statuses_by_category(
        category,
        provider=provider,
        active_only=active_only,
        include_platform_wide=include_platform_wide,
    )


def list_initial_payment_provider_transaction_statuses(
    *,
    provider=None,
    active_only: bool = True,
    include_platform_wide: bool = True,
) -> QuerySet:
    """List statuses eligible to initialize provider transactions."""
    return get_initial_payment_provider_transaction_statuses(
        provider=provider,
        active_only=active_only,
        include_platform_wide=include_platform_wide,
    )


def list_terminal_payment_provider_transaction_statuses(
    *,
    provider=None,
    active_only: bool = True,
    include_platform_wide: bool = True,
) -> QuerySet:
    """List terminal statuses for a provider."""
    return get_terminal_payment_provider_transaction_statuses(
        provider=provider,
        active_only=active_only,
        include_platform_wide=include_platform_wide,
    )


def list_successful_payment_provider_transaction_statuses(
    *,
    provider=None,
    active_only: bool = True,
    include_platform_wide: bool = True,
) -> QuerySet:
    """List statuses explicitly configured as successful."""
    return get_successful_payment_provider_transaction_statuses(
        provider=provider,
        active_only=active_only,
        include_platform_wide=include_platform_wide,
    )


def list_failed_payment_provider_transaction_statuses(
    *,
    provider=None,
    active_only: bool = True,
    include_platform_wide: bool = True,
) -> QuerySet:
    """List statuses explicitly configured as failures."""
    return get_failed_payment_provider_transaction_statuses(
        provider=provider,
        active_only=active_only,
        include_platform_wide=include_platform_wide,
    )


def search_payment_provider_transaction_statuses(
    *,
    search: str | None = None,
    provider=None,
    category: str | None = None,
    is_active: bool | None = None,
    is_initial: bool | None = None,
    is_success: bool | None = None,
    is_failure: bool | None = None,
    is_terminal: bool | None = None,
    include_platform_wide: bool = True,
    queryset: QuerySet | None = None,
) -> QuerySet:
    """
    Search and filter transaction statuses.

    Provider filtering includes platform-wide statuses by default when a
    provider is supplied.
    """
    return filter_payment_provider_transaction_statuses(
        queryset=queryset,
        search=search,
        provider=provider,
        category=category,
        is_active=is_active,
        is_initial=is_initial,
        is_success=is_success,
        is_failure=is_failure,
        is_terminal=is_terminal,
        include_platform_wide=include_platform_wide,
    )


def get_or_create_payment_provider_transaction_status(
    *,
    code: str,
    defaults: dict[str, Any] | None = None,
) -> tuple[PaymentProviderTransactionStatus, bool]:
    """
    Retrieve a status by code or create it from the supplied defaults.

    The code is normalized before lookup. Existing records are returned
    unchanged; defaults are applied only when creating a new record.
    """
    normalized_code = _normalize_code(code)
    existing = get_payment_provider_transaction_status_by_code(normalized_code)

    if existing is not None:
        return existing, False

    create_data = dict(defaults or {})
    create_data["code"] = normalized_code

    if "name" not in create_data:
        raise ValidationError(
            {"name": "A name is required when creating a transaction status."}
        )

    try:
        return create_payment_provider_transaction_status(**create_data), True
    except ValidationError:
        # Another request may have created the same code after the initial
        # lookup. Return that record only when the unique code now exists.
        existing = get_payment_provider_transaction_status_by_code(
            normalized_code
        )
        if existing is not None:
            return existing, False
        raise


def ensure_initial_payment_provider_transaction_status(
    *,
    provider=None,
    status_id=None,
    code: str | None = None,
) -> PaymentProviderTransactionStatus:
    """
    Validate and retrieve an active initial status for transaction creation.

    The selected status must be configured for the requested provider or be
    platform-wide. Exactly one of status_id or code must be supplied.
    """
    if (status_id is None) == (not code):
        raise ValidationError(
            "Provide exactly one of status_id or code."
        )

    if status_id is not None:
        status = get_payment_provider_transaction_status_by_id(status_id)
    else:
        status = get_payment_provider_transaction_status_by_code(code)

    if status is None:
        raise ValidationError(
            {"status": "The requested transaction status does not exist."}
        )

    if not status.is_active:
        raise ValidationError(
            {"status": "An inactive status cannot initialize a transaction."}
        )

    if not status.is_initial:
        raise ValidationError(
            {"status": "The selected status is not configured as an initial status."}
        )

    if provider is None:
        if status.provider_id is not None:
            raise ValidationError(
                {"provider": "The selected status is not platform-wide."}
            )
    elif status.provider_id is not None and status.provider_id != getattr(
        provider, "pk", provider
    ):
        raise ValidationError(
            {"provider": "The selected status belongs to another provider."}
        )

    return status


def validate_payment_provider_transaction_status(
    status: PaymentProviderTransactionStatus,
    *,
    provider=None,
    require_active: bool = True,
    require_initial: bool = False,
    require_terminal: bool = False,
    require_success: bool = False,
    require_failure: bool = False,
) -> PaymentProviderTransactionStatus:
    """
    Validate a status for a specific transaction-processing requirement.

    This function performs no writes and returns the validated status.
    """
    if not isinstance(status, PaymentProviderTransactionStatus):
        raise ValidationError(
            {"status": "A valid payment provider transaction status is required."}
        )

    if status.pk is None:
        raise ValidationError(
            {"status": "The transaction status must be saved before use."}
        )

    if require_active and not status.is_active:
        raise ValidationError(
            {"status": "The selected transaction status is inactive."}
        )

    if require_initial and not status.is_initial:
        raise ValidationError(
            {"status": "The selected status is not an initial status."}
        )

    if require_terminal and not status.is_terminal:
        raise ValidationError(
            {"status": "The selected status is not terminal."}
        )

    if require_success and not status.is_success:
        raise ValidationError(
            {"status": "The selected status does not represent success."}
        )

    if require_failure and not status.is_failure:
        raise ValidationError(
            {"status": "The selected status does not represent failure."}
        )

    if require_success and require_failure:
        raise ValidationError(
            "A status cannot be required to represent both success and failure."
        )

    if provider is not None and status.provider_id is not None:
        provider_id = getattr(provider, "pk", provider)
        if status.provider_id != provider_id:
            raise ValidationError(
                {"provider": "The selected status belongs to another provider."}
            )

    return status