from datetime import datetime
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_providers.models.core_provider.payment_provider import (
    PaymentProvider,
)
from core.finance.payment_providers.models.core_provider.payment_provider_status import (
    PaymentProviderStatus,
)
from core.finance.payment_providers.models.provider_monitoring.payment_provider_status_history import (
    PaymentProviderStatusHistory,
)
from core.finance.payment_providers.selectors.provider_monitoring.payment_provider_status_history_selector import (
    PaymentProviderStatusHistorySelector,
)


def record_status_change(
    *,
    provider_id: UUID | str,
    new_status_id: UUID | str,
    previous_status_id: UUID | str | None = None,
    changed_by: Any | None = None,
    reason: str = "",
    source: str = "system",
    changed_at: datetime | None = None,
    metadata: dict[str, Any] | None = None,
    expected_previous_status_id: UUID | str | None = None,
) -> PaymentProviderStatusHistory:
    """
    Record a provider status transition as an immutable history entry.

    The provider row is locked while the latest recorded status is checked and
    the new history record is created. This prevents concurrent callers from
    recording transitions based on the same outdated history state.

    When ``previous_status_id`` is omitted, the latest recorded status for the
    provider is used. If the provider has no history, an initial status record
    is created.

    ``expected_previous_status_id`` provides an optional optimistic
    concurrency guard. When supplied, it must match the latest recorded
    status, including ``None`` when no history exists.

    This service records history only. It does not modify the provider's
    operational fields or the status definition.
    """
    normalized_provider_id = _normalize_uuid(provider_id)
    normalized_new_status_id = _normalize_uuid(new_status_id)

    if normalized_provider_id is None:
        raise ValidationError(
            {"provider_id": "A valid payment provider ID is required."}
        )

    if normalized_new_status_id is None:
        raise ValidationError(
            {"new_status_id": "A valid new status ID is required."}
        )

    normalized_previous_status_id = (
        _normalize_uuid(previous_status_id)
        if previous_status_id is not None
        else None
    )

    if previous_status_id is not None and normalized_previous_status_id is None:
        raise ValidationError(
            {"previous_status_id": "A valid previous status ID is required."}
        )

    normalized_expected_status_id = (
        _normalize_uuid(expected_previous_status_id)
        if expected_previous_status_id is not None
        else None
    )

    if (
        expected_previous_status_id is not None
        and normalized_expected_status_id is None
    ):
        raise ValidationError(
            {
                "expected_previous_status_id": (
                    "A valid expected previous status ID is required."
                )
            }
        )

    normalized_source = _normalize_source(source)
    normalized_reason = _normalize_reason(reason)
    normalized_metadata = _normalize_metadata(metadata)
    normalized_changed_at = _normalize_changed_at(changed_at)

    _validate_changed_by(changed_by)

    with transaction.atomic():
        try:
            provider = (
                PaymentProvider.objects.select_for_update()
                .get(pk=normalized_provider_id)
            )
        except PaymentProvider.DoesNotExist as exc:
            raise ValidationError(
                {"provider_id": "The specified payment provider does not exist."}
            ) from exc

        latest_history = (
            PaymentProviderStatusHistorySelector.get_latest_for_provider(
                provider.pk
            )
        )

        latest_status_id = (
            latest_history.new_status_id if latest_history else None
        )

        if expected_previous_status_id is not None:
            if latest_status_id != normalized_expected_status_id:
                raise ValidationError(
                    {
                        "expected_previous_status_id": (
                            "The provider's latest recorded status does not "
                            "match the expected previous status."
                        )
                    }
                )

        if previous_status_id is None:
            normalized_previous_status_id = latest_status_id
        elif normalized_previous_status_id != latest_status_id:
            raise ValidationError(
                {
                    "previous_status_id": (
                        "The supplied previous status does not match the "
                        "provider's latest recorded status."
                    )
                }
            )

        if (
            normalized_previous_status_id is not None
            and normalized_previous_status_id == normalized_new_status_id
        ):
            raise ValidationError(
                {
                    "new_status_id": (
                        "The new status must differ from the previous status."
                    )
                }
            )

        previous_status = None
        if normalized_previous_status_id is not None:
            previous_status = _get_status_or_raise(
                normalized_previous_status_id,
                "previous_status_id",
            )

        new_status = _get_status_or_raise(
            normalized_new_status_id,
            "new_status_id",
        )

        history = PaymentProviderStatusHistory(
            provider=provider,
            previous_status=previous_status,
            new_status=new_status,
            reason=normalized_reason,
            source=normalized_source,
            changed_by=changed_by,
            changed_at=normalized_changed_at,
            metadata=normalized_metadata,
        )
        history.save()

        return history


def record_initial_status(
    *,
    provider_id: UUID | str,
    new_status_id: UUID | str,
    changed_by: Any | None = None,
    reason: str = "",
    source: str = "system",
    changed_at: datetime | None = None,
    metadata: dict[str, Any] | None = None,
) -> PaymentProviderStatusHistory:
    """
    Record the initial status for a provider that has no status history.

    An initial record cannot have a previous status. If the provider already
    has history, the operation is rejected rather than creating a misleading
    second initial record.
    """
    normalized_provider_id = _normalize_uuid(provider_id)

    if normalized_provider_id is None:
        raise ValidationError(
            {"provider_id": "A valid payment provider ID is required."}
        )

    with transaction.atomic():
        try:
            PaymentProvider.objects.select_for_update().get(
                pk=normalized_provider_id
            )
        except PaymentProvider.DoesNotExist as exc:
            raise ValidationError(
                {"provider_id": "The specified payment provider does not exist."}
            ) from exc

        if PaymentProviderStatusHistorySelector.get_latest_for_provider(
            normalized_provider_id
        ):
            raise ValidationError(
                {
                    "provider_id": (
                        "An initial status can only be recorded when the "
                        "provider has no existing status history."
                    )
                }
            )

        return record_status_change(
            provider_id=normalized_provider_id,
            new_status_id=new_status_id,
            previous_status_id=None,
            changed_by=changed_by,
            reason=reason,
            source=source,
            changed_at=changed_at,
            metadata=metadata,
        )


def get_status_history(
    provider_id: UUID | str,
):
    """Return the ordered status history for a provider."""
    normalized_id = _normalize_uuid(provider_id)

    if normalized_id is None:
        return PaymentProviderStatusHistory.objects.none()

    return PaymentProviderStatusHistorySelector.get_for_provider(
        normalized_id
    )


def get_status_history_entry(
    history_id: UUID | str,
) -> PaymentProviderStatusHistory | None:
    """Retrieve one status history entry by its UUID."""
    return PaymentProviderStatusHistorySelector.get_by_id(history_id)


def get_status_history_entry_or_raise(
    history_id: UUID | str,
) -> PaymentProviderStatusHistory:
    """Retrieve one status history entry or raise DoesNotExist."""
    return PaymentProviderStatusHistorySelector.get_by_id_or_raise(history_id)


def get_latest_provider_status_history(
    provider_id: UUID | str,
) -> PaymentProviderStatusHistory | None:
    """Return the latest recorded status history entry for a provider."""
    return PaymentProviderStatusHistorySelector.get_latest_for_provider(
        provider_id
    )


def get_latest_status_history_for_providers(
    provider_ids: list[UUID | str],
):
    """Return status history entries for a collection of providers."""
    return PaymentProviderStatusHistorySelector.get_latest_for_providers(
        provider_ids
    )


def get_status_history_for_status(
    status_id: UUID | str,
):
    """Return history entries whose resulting status matches the supplied ID."""
    return PaymentProviderStatusHistorySelector.get_for_status(status_id)


def get_status_transitions_from(
    status_id: UUID | str,
):
    """Return history entries representing transitions away from a status."""
    return PaymentProviderStatusHistorySelector.get_transitions_from_status(
        status_id
    )


def get_status_transitions_between(
    previous_status_id: UUID | str,
    new_status_id: UUID | str,
):
    """Return history entries matching an exact status transition."""
    return PaymentProviderStatusHistorySelector.get_transitions_between_statuses(
        previous_status_id,
        new_status_id,
    )


def get_initial_status_history():
    """Return all provider status history entries representing initial states."""
    return PaymentProviderStatusHistorySelector.get_initial_status_records()


def get_status_history_for_source(source: str):
    """Return history entries recorded by the specified source."""
    return PaymentProviderStatusHistorySelector.get_for_source(source)


def get_status_history_for_user(user_id: UUID | str):
    """Return history entries initiated by the specified user."""
    return PaymentProviderStatusHistorySelector.get_for_user(user_id)


def get_system_initiated_status_history():
    """Return history entries that have no associated initiating user."""
    return PaymentProviderStatusHistorySelector.get_system_initiated()


def get_user_initiated_status_history():
    """Return history entries associated with an initiating user."""
    return PaymentProviderStatusHistorySelector.get_with_user()


def get_status_history_changed_between(
    start: datetime,
    end: datetime,
):
    """Return history entries recorded within an inclusive datetime range."""
    return PaymentProviderStatusHistorySelector.get_changed_between(
        start,
        end,
    )


def get_status_history_changed_since(start: datetime):
    """Return history entries changed at or after the supplied datetime."""
    return PaymentProviderStatusHistorySelector.get_changed_since(start)


def get_status_history_changed_before(end: datetime):
    """Return history entries changed at or before the supplied datetime."""
    return PaymentProviderStatusHistorySelector.get_changed_before(end)


def get_recent_status_history(limit: int = 20):
    """Return the most recent status history entries."""
    return PaymentProviderStatusHistorySelector.get_recent(limit)


def get_recent_status_history_for_provider(
    provider_id: UUID | str,
    limit: int = 20,
):
    """Return the most recent status history entries for one provider."""
    return PaymentProviderStatusHistorySelector.get_recent_for_provider(
        provider_id,
        limit,
    )


def filter_status_history(
    queryset=None,
    *,
    provider_id: UUID | str | None = None,
    previous_status_id: UUID | str | None = None,
    new_status_id: UUID | str | None = None,
    changed_by_id: UUID | str | None = None,
    source: str | None = None,
    initial_only: bool | None = None,
    system_initiated: bool | None = None,
    changed_from: datetime | None = None,
    changed_to: datetime | None = None,
):
    """Apply supported filters to a status history queryset."""
    return PaymentProviderStatusHistorySelector.filter_records(
        queryset,
        provider_id=provider_id,
        previous_status_id=previous_status_id,
        new_status_id=new_status_id,
        changed_by_id=changed_by_id,
        source=source,
        initial_only=initial_only,
        system_initiated=system_initiated,
        changed_from=changed_from,
        changed_to=changed_to,
    )


def search_status_history(
    search_term: str,
    queryset=None,
):
    """Search history snapshots, reasons, sources, and provider details."""
    return PaymentProviderStatusHistorySelector.search(
        search_term,
        queryset,
    )


def get_provider_status_history_counts(
    provider_id: UUID | str,
):
    """Return grouped history counts by resulting status for one provider."""
    return PaymentProviderStatusHistorySelector.get_provider_counts_by_new_status(
        provider_id
    )


def get_status_history_source_counts(
    *,
    provider_id: UUID | str | None = None,
):
    """Return grouped history counts by source."""
    return PaymentProviderStatusHistorySelector.get_source_counts(
        provider_id=provider_id
    )


def get_provider_status_history_count(
    provider_id: UUID | str,
) -> int:
    """Return the number of status history entries for a provider."""
    return PaymentProviderStatusHistorySelector.get_provider_history_count(
        provider_id
    )


def get_status_change_count(
    *,
    provider_id: UUID | str | None = None,
    status_id: UUID | str | None = None,
    changed_from: datetime | None = None,
    changed_to: datetime | None = None,
) -> int:
    """Count status history entries matching the supplied criteria."""
    return PaymentProviderStatusHistorySelector.get_status_change_count(
        provider_id=provider_id,
        status_id=status_id,
        changed_from=changed_from,
        changed_to=changed_to,
    )


def provider_has_status_history(provider_id: UUID | str) -> bool:
    """Check whether a provider has at least one status history entry."""
    return PaymentProviderStatusHistorySelector.has_history(provider_id)


def provider_has_status_transition(
    provider_id: UUID | str,
    previous_status_id: UUID | str,
    new_status_id: UUID | str,
) -> bool:
    """Check whether a provider has recorded a specific status transition."""
    return PaymentProviderStatusHistorySelector.has_status_transition(
        provider_id,
        previous_status_id,
        new_status_id,
    )


def get_status_history_for_metadata_value(
    key: str,
    value: Any,
    *,
    provider_id: UUID | str | None = None,
):
    """Return history entries matching a top-level metadata key and value."""
    return PaymentProviderStatusHistorySelector.get_for_metadata_value(
        key,
        value,
        provider_id=provider_id,
    )


def _get_status_or_raise(
    status_id: UUID,
    field_name: str,
) -> PaymentProviderStatus:
    """Retrieve an active status definition or raise a field validation error."""
    try:
        status = PaymentProviderStatus.objects.get(pk=status_id)
    except PaymentProviderStatus.DoesNotExist as exc:
        raise ValidationError(
            {field_name: "The specified payment provider status does not exist."}
        ) from exc

    if not status.is_active:
        raise ValidationError(
            {field_name: "The specified payment provider status is inactive."}
        )

    return status


def _validate_changed_by(changed_by: Any | None) -> None:
    """Validate the optional user reference before creating a history entry."""
    if changed_by is None:
        return

    from django.contrib.auth import get_user_model

    user_model = get_user_model()

    if not isinstance(changed_by, user_model):
        raise ValidationError(
            {"changed_by": "The initiating user must be a valid user instance."}
        )

    if changed_by.pk is None:
        raise ValidationError(
            {"changed_by": "The initiating user must be saved before use."}
        )


def _normalize_uuid(value: UUID | str | None) -> UUID | None:
    """Normalize a UUID value, returning None when the value is invalid."""
    if value is None:
        return None

    if isinstance(value, UUID):
        return value

    try:
        return UUID(str(value))
    except (TypeError, ValueError, AttributeError):
        return None


def _normalize_source(source: str) -> str:
    """Normalize and validate the status history source."""
    if not isinstance(source, str):
        raise ValidationError(
            {"source": "The status history source must be a string."}
        )

    normalized_source = source.strip().lower()

    if len(normalized_source) > 100:
        raise ValidationError(
            {"source": "The status history source cannot exceed 100 characters."}
        )

    return normalized_source


def _normalize_reason(reason: str) -> str:
    """Validate the optional status change reason."""
    if not isinstance(reason, str):
        raise ValidationError(
            {"reason": "The status change reason must be a string."}
        )

    return reason.strip()


def _normalize_metadata(metadata: dict[str, Any] | None) -> dict[str, Any]:
    """Validate and normalize status history metadata."""
    if metadata is None:
        return {}

    if not isinstance(metadata, dict):
        raise ValidationError(
            {"metadata": "Status history metadata must be a dictionary."}
        )

    return metadata.copy()


def _normalize_changed_at(changed_at: datetime | None) -> datetime:
    """Validate the supplied change timestamp or return the current time."""
    if changed_at is None:
        return timezone.now()

    if not isinstance(changed_at, datetime):
        raise ValidationError(
            {"changed_at": "The status change timestamp must be a datetime."}
        )

    if timezone.is_naive(changed_at) and timezone.is_aware(timezone.now()):
        raise ValidationError(
            {"changed_at": "The status change timestamp must be timezone-aware."}
        )

    return changed_at