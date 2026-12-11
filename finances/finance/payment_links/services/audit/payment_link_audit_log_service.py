from __future__ import annotations

from datetime import date, datetime
from typing import Any, Iterable
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_links.models.audit.payment_link_audit_log import (
    PaymentLinkAuditLog,
)
from core.finance.payment_links.selectors.audit.payment_link_audit_log_selector import (
    PaymentLinkAuditLogSelector,
)


def _validate_choice(value: str, choices: Iterable[tuple[str, str]], field: str) -> None:
    allowed_values = {choice[0] for choice in choices}
    if value not in allowed_values:
        raise ValidationError({field: f"Unsupported {field.replace('_', ' ')}."})


def _validate_json_dictionary(value: Any, field: str) -> None:
    if not isinstance(value, dict):
        raise ValidationError({field: f"{field.replace('_', ' ').capitalize()} must be a dictionary."})


def _validate_optional_text(value: str, field: str) -> None:
    if value and value != value.strip():
        raise ValidationError(
            {field: f"{field.replace('_', ' ').capitalize()} cannot contain leading or trailing whitespace."}
        )


def _validate_http_details(
    *,
    http_method: str,
    http_status_code: int | None,
) -> None:
    errors: dict[str, str] = {}

    if http_method:
        normalized_method = http_method.strip().upper()
        if (
            not normalized_method.isalpha()
            or len(normalized_method) > 10
            or normalized_method != http_method
        ):
            errors["http_method"] = (
                "HTTP method must contain uppercase alphabetic characters."
            )

    if http_status_code is not None and not 100 <= http_status_code <= 599:
        errors["http_status_code"] = (
            "HTTP status code must be between 100 and 599."
        )

    if errors:
        raise ValidationError(errors)


def _validate_audit_payload(
    *,
    actor_type: str,
    action: str,
    source: str,
    actor_label: str,
    object_type: str,
    object_id: str,
    changes: dict[str, Any],
    before_state: dict[str, Any] | None,
    after_state: dict[str, Any] | None,
    metadata: dict[str, Any],
    http_method: str,
    http_status_code: int | None,
) -> None:
    _validate_choice(
        actor_type,
        PaymentLinkAuditLog.ActorType.choices,
        "actor_type",
    )
    _validate_choice(
        action,
        PaymentLinkAuditLog.Action.choices,
        "action",
    )
    _validate_choice(
        source,
        PaymentLinkAuditLog.Source.choices,
        "source",
    )

    _validate_json_dictionary(changes, "changes")
    _validate_json_dictionary(metadata, "metadata")

    if before_state is not None:
        _validate_json_dictionary(before_state, "before_state")

    if after_state is not None:
        _validate_json_dictionary(after_state, "after_state")

    _validate_optional_text(actor_label, "actor_label")
    _validate_optional_text(object_type, "object_type")
    _validate_optional_text(object_id, "object_id")

    _validate_http_details(
        http_method=http_method,
        http_status_code=http_status_code,
    )


@transaction.atomic
def create_payment_link_audit_log_service(
    *,
    payment_link: Any,
    action: str,
    organization_id: UUID | None = None,
    context_id: UUID | None = None,
    actor_id: UUID | None = None,
    actor_type: str = PaymentLinkAuditLog.ActorType.USER,
    actor_label: str = "",
    action_label: str = "",
    source: str = PaymentLinkAuditLog.Source.WEB,
    object_type: str = "",
    object_id: str = "",
    description: str = "",
    changes: dict[str, Any] | None = None,
    before_state: dict[str, Any] | None = None,
    after_state: dict[str, Any] | None = None,
    request_id: UUID | None = None,
    correlation_id: UUID | None = None,
    ip_address: str | None = None,
    user_agent: str = "",
    request_path: str = "",
    http_method: str = "",
    http_status_code: int | None = None,
    is_system_generated: bool = False,
    is_sensitive: bool = False,
    metadata: dict[str, Any] | None = None,
    occurred_at: datetime | None = None,
) -> PaymentLinkAuditLog:
    """
    Create and persist an immutable audit record for a payment link.

    Organization and context scope are derived from the associated payment
    link unless explicitly supplied. Explicit scope values must match the
    payment link's ownership and context.
    """
    if payment_link is None or not getattr(payment_link, "pk", None):
        raise ValidationError(
            {"payment_link": "A saved payment link is required."}
        )

    resolved_organization_id = (
        organization_id
        if organization_id is not None
        else payment_link.organization_id
    )
    resolved_context_id = (
        context_id
        if context_id is not None
        else payment_link.context_id
    )

    if resolved_organization_id != payment_link.organization_id:
        raise ValidationError(
            {"organization_id": "The organization must match the payment link owner."}
        )

    if resolved_context_id != payment_link.context_id:
        raise ValidationError(
            {"context_id": "The context must match the payment link context."}
        )

    resolved_changes = {} if changes is None else changes
    resolved_metadata = {} if metadata is None else metadata
    resolved_occurred_at = occurred_at or timezone.now()

    _validate_audit_payload(
        actor_type=actor_type,
        action=action,
        source=source,
        actor_label=actor_label,
        object_type=object_type,
        object_id=object_id,
        changes=resolved_changes,
        before_state=before_state,
        after_state=after_state,
        metadata=resolved_metadata,
        http_method=http_method,
        http_status_code=http_status_code,
    )

    audit_log = PaymentLinkAuditLog(
        payment_link=payment_link,
        organization_id=resolved_organization_id,
        context_id=resolved_context_id,
        actor_id=actor_id,
        actor_type=actor_type,
        actor_label=actor_label,
        action=action,
        action_label=action_label,
        source=source,
        object_type=object_type,
        object_id=object_id,
        description=description,
        changes=resolved_changes,
        before_state=before_state,
        after_state=after_state,
        request_id=request_id,
        correlation_id=correlation_id,
        ip_address=ip_address,
        user_agent=user_agent,
        request_path=request_path,
        http_method=http_method,
        http_status_code=http_status_code,
        is_system_generated=is_system_generated,
        is_sensitive=is_sensitive,
        metadata=resolved_metadata,
        occurred_at=resolved_occurred_at,
    )
    audit_log.full_clean()
    audit_log.save(force_insert=True)
    return audit_log


def record_payment_link_audit_log_service(
    **kwargs: Any,
) -> PaymentLinkAuditLog:
    """Record an audit event using the standard creation workflow."""
    return create_payment_link_audit_log_service(**kwargs)


def get_payment_link_audit_log_service(
    audit_log_id: Any,
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
) -> PaymentLinkAuditLog | None:
    """Retrieve one audit record within the supplied organization scope."""
    return PaymentLinkAuditLogSelector.get_by_id(
        audit_log_id,
        organization_id=organization_id,
        context_id=context_id,
    )


def list_payment_link_audit_logs_service(
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
):
    """List audit records, optionally scoped to an organization and context."""
    return PaymentLinkAuditLogSelector.get_all(
        organization_id=organization_id,
        context_id=context_id,
    )


def get_payment_link_audit_logs_by_organization_service(
    organization_id: Any,
    *,
    context_id: Any | None = None,
):
    return PaymentLinkAuditLogSelector.get_by_organization(
        organization_id,
        context_id=context_id,
    )


def get_payment_link_audit_logs_by_context_service(
    organization_id: Any,
    context_id: Any,
):
    return PaymentLinkAuditLogSelector.get_by_context(
        organization_id,
        context_id,
    )


def get_payment_link_audit_logs_without_context_service(
    organization_id: Any,
):
    return PaymentLinkAuditLogSelector.get_without_context(organization_id)


def get_payment_link_audit_logs_by_payment_link_service(
    payment_link_id: Any,
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
):
    return PaymentLinkAuditLogSelector.get_by_payment_link(
        payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
    )


def get_payment_link_audit_logs_by_actor_service(
    actor_id: Any,
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
):
    return PaymentLinkAuditLogSelector.get_by_actor(
        actor_id,
        organization_id=organization_id,
        context_id=context_id,
    )


def get_payment_link_audit_logs_by_action_service(
    action: str,
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
):
    return PaymentLinkAuditLogSelector.get_by_action(
        action,
        organization_id=organization_id,
        context_id=context_id,
    )


def get_payment_link_audit_logs_by_actions_service(
    actions: Iterable[str],
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
):
    return PaymentLinkAuditLogSelector.get_by_actions(
        actions,
        organization_id=organization_id,
        context_id=context_id,
    )


def get_payment_link_audit_logs_by_source_service(
    source: str,
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
):
    return PaymentLinkAuditLogSelector.get_by_source(
        source,
        organization_id=organization_id,
        context_id=context_id,
    )


def get_payment_link_audit_logs_by_actor_type_service(
    actor_type: str,
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
):
    return PaymentLinkAuditLogSelector.get_by_actor_type(
        actor_type,
        organization_id=organization_id,
        context_id=context_id,
    )


def get_payment_link_audit_logs_by_request_service(
    request_id: Any,
    *,
    organization_id: Any | None = None,
):
    return PaymentLinkAuditLogSelector.get_by_request_id(
        request_id,
        organization_id=organization_id,
    )


def get_payment_link_audit_logs_by_correlation_service(
    correlation_id: Any,
    *,
    organization_id: Any | None = None,
):
    return PaymentLinkAuditLogSelector.get_by_correlation_id(
        correlation_id,
        organization_id=organization_id,
    )


def filter_payment_link_audit_logs_service(
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
    payment_link_id: Any | None = None,
    actor_id: Any | None = None,
    actor_type: str | None = None,
    action: str | None = None,
    actions: Iterable[str] | None = None,
    source: str | None = None,
    sources: Iterable[str] | None = None,
    object_type: str | None = None,
    object_id: str | None = None,
    request_id: Any | None = None,
    correlation_id: Any | None = None,
    is_system_generated: bool | None = None,
    is_sensitive: bool | None = None,
    has_actor: bool | None = None,
    has_changes: bool | None = None,
    has_state_snapshot: bool | None = None,
    occurred_after: datetime | None = None,
    occurred_before: datetime | None = None,
    created_after: datetime | None = None,
    created_before: datetime | None = None,
    http_method: str | None = None,
    http_status_code: int | None = None,
    search: str | None = None,
):
    """Filter audit records using the supported selector criteria."""
    return PaymentLinkAuditLogSelector.filter_audit_logs(
        organization_id=organization_id,
        context_id=context_id,
        payment_link_id=payment_link_id,
        actor_id=actor_id,
        actor_type=actor_type,
        action=action,
        actions=actions,
        source=source,
        sources=sources,
        object_type=object_type,
        object_id=object_id,
        request_id=request_id,
        correlation_id=correlation_id,
        is_system_generated=is_system_generated,
        is_sensitive=is_sensitive,
        has_actor=has_actor,
        has_changes=has_changes,
        has_state_snapshot=has_state_snapshot,
        occurred_after=occurred_after,
        occurred_before=occurred_before,
        created_after=created_after,
        created_before=created_before,
        http_method=http_method,
        http_status_code=http_status_code,
        search=search,
    )


def get_recent_payment_link_audit_logs_service(
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
    limit: int = 20,
):
    return PaymentLinkAuditLogSelector.get_recent(
        organization_id=organization_id,
        context_id=context_id,
        limit=limit,
    )


def get_recent_payment_link_audit_logs_for_link_service(
    payment_link_id: Any,
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
    limit: int = 20,
):
    return PaymentLinkAuditLogSelector.get_recent_for_payment_link(
        payment_link_id,
        organization_id=organization_id,
        context_id=context_id,
        limit=limit,
    )


def get_recent_payment_link_audit_logs_for_actor_service(
    actor_id: Any,
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
    limit: int = 20,
):
    return PaymentLinkAuditLogSelector.get_recent_for_actor(
        actor_id,
        organization_id=organization_id,
        context_id=context_id,
        limit=limit,
    )


def get_sensitive_payment_link_audit_logs_service(
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
):
    return PaymentLinkAuditLogSelector.get_sensitive(
        organization_id=organization_id,
        context_id=context_id,
    )


def get_non_sensitive_payment_link_audit_logs_service(
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
):
    return PaymentLinkAuditLogSelector.get_non_sensitive(
        organization_id=organization_id,
        context_id=context_id,
    )


def get_system_generated_payment_link_audit_logs_service(
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
):
    return PaymentLinkAuditLogSelector.get_system_generated(
        organization_id=organization_id,
        context_id=context_id,
    )


def get_manual_payment_link_audit_logs_service(
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
):
    return PaymentLinkAuditLogSelector.get_manual_actions(
        organization_id=organization_id,
        context_id=context_id,
    )


def get_api_payment_link_audit_logs_service(
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
):
    return PaymentLinkAuditLogSelector.get_api_actions(
        organization_id=organization_id,
        context_id=context_id,
    )


def get_payment_link_audit_logs_between_service(
    start: datetime,
    end: datetime,
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
):
    return PaymentLinkAuditLogSelector.get_actions_between(
        start,
        end,
        organization_id=organization_id,
        context_id=context_id,
    )


def get_payment_link_audit_logs_on_date_service(
    target_date: date,
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
):
    return PaymentLinkAuditLogSelector.get_actions_on_date(
        target_date,
        organization_id=organization_id,
        context_id=context_id,
    )


def get_todays_payment_link_audit_logs_service(
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
):
    return PaymentLinkAuditLogSelector.get_actions_today(
        organization_id=organization_id,
        context_id=context_id,
    )


def get_payment_link_audit_logs_for_object_service(
    object_type: str,
    object_id: str,
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
):
    return PaymentLinkAuditLogSelector.get_actions_for_object(
        object_type,
        object_id,
        organization_id=organization_id,
        context_id=context_id,
    )


def get_payment_link_audit_logs_for_request_service(
    request_id: Any,
    *,
    organization_id: Any | None = None,
):
    return PaymentLinkAuditLogSelector.get_actions_for_request(
        request_id,
        organization_id=organization_id,
    )


def get_payment_link_audit_logs_for_correlation_service(
    correlation_id: Any,
    *,
    organization_id: Any | None = None,
):
    return PaymentLinkAuditLogSelector.get_actions_for_correlation(
        correlation_id,
        organization_id=organization_id,
    )


def count_payment_link_audit_logs_by_action_service(
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
) -> list[dict[str, Any]]:
    return PaymentLinkAuditLogSelector.count_by_action(
        organization_id=organization_id,
        context_id=context_id,
    )


def count_payment_link_audit_logs_by_actor_service(
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
) -> list[dict[str, Any]]:
    return PaymentLinkAuditLogSelector.count_by_actor(
        organization_id=organization_id,
        context_id=context_id,
    )


def count_payment_link_audit_logs_by_source_service(
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
) -> list[dict[str, Any]]:
    return PaymentLinkAuditLogSelector.count_by_source(
        organization_id=organization_id,
        context_id=context_id,
    )


def count_payment_link_audit_logs_by_payment_link_service(
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
) -> list[dict[str, Any]]:
    return PaymentLinkAuditLogSelector.count_by_payment_link(
        organization_id=organization_id,
        context_id=context_id,
    )


def get_distinct_payment_link_audit_actions_service(
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
) -> list[str]:
    return PaymentLinkAuditLogSelector.get_distinct_actions(
        organization_id=organization_id,
        context_id=context_id,
    )


def get_distinct_payment_link_audit_sources_service(
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
) -> list[str]:
    return PaymentLinkAuditLogSelector.get_distinct_sources(
        organization_id=organization_id,
        context_id=context_id,
    )


def get_distinct_payment_link_audit_actor_types_service(
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
) -> list[str]:
    return PaymentLinkAuditLogSelector.get_distinct_actor_types(
        organization_id=organization_id,
        context_id=context_id,
    )


def get_latest_payment_link_audit_logs_for_links_service(
    payment_link_ids: Iterable[Any],
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
):
    return PaymentLinkAuditLogSelector.get_latest_for_payment_links(
        payment_link_ids,
        organization_id=organization_id,
        context_id=context_id,
    )


def get_payment_link_audit_logs_for_links_service(
    payment_link_ids: Iterable[Any],
    *,
    organization_id: Any | None = None,
    context_id: Any | None = None,
):
    return PaymentLinkAuditLogSelector.get_for_payment_link_ids(
        payment_link_ids,
        organization_id=organization_id,
        context_id=context_id,
    )


def get_payment_link_audit_logs_for_export_service(
    *,
    organization_id: Any,
    context_id: Any | None = None,
    occurred_after: datetime | None = None,
    occurred_before: datetime | None = None,
    actions: Iterable[str] | None = None,
    include_sensitive: bool = False,
):
    """Return an export queryset, excluding sensitive records by default."""
    return PaymentLinkAuditLogSelector.get_queryset_for_export(
        organization_id=organization_id,
        context_id=context_id,
        occurred_after=occurred_after,
        occurred_before=occurred_before,
        actions=actions,
        include_sensitive=include_sensitive,
    )


def get_payment_link_audit_activity_summary_service(
    *,
    organization_id: Any,
    context_id: Any | None = None,
    occurred_after: datetime | None = None,
    occurred_before: datetime | None = None,
) -> dict[str, int]:
    return PaymentLinkAuditLogSelector.get_activity_summary(
        organization_id=organization_id,
        context_id=context_id,
        occurred_after=occurred_after,
        occurred_before=occurred_before,
    )


def get_payment_link_audit_logs_for_sensitive_review_service(
    *,
    organization_id: Any,
    context_id: Any | None = None,
    occurred_after: datetime | None = None,
    occurred_before: datetime | None = None,
):
    """Retrieve sensitive audit records for an authorized review workflow."""
    return PaymentLinkAuditLogSelector.get_queryset_for_sensitive_review(
        organization_id=organization_id,
        context_id=context_id,
        occurred_after=occurred_after,
        occurred_before=occurred_before,
    )


def get_payment_link_audit_logs_for_actor_activity_service(
    actor_id: Any,
    *,
    organization_id: Any,
    context_id: Any | None = None,
    occurred_after: datetime | None = None,
    occurred_before: datetime | None = None,
):
    return PaymentLinkAuditLogSelector.get_queryset_for_actor_activity(
        actor_id,
        organization_id=organization_id,
        context_id=context_id,
        occurred_after=occurred_after,
        occurred_before=occurred_before,
    )