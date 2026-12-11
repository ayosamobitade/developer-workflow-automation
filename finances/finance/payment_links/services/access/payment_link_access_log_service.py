from __future__ import annotations

import uuid
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction

from core.finance.payment_links.models.access.payment_link_access_log import (
    PaymentLinkAccessLog,
)
from core.finance.payment_links.selectors.access.payment_link_access_log_selector import (
    PaymentLinkAccessLogSelector,
)


class PaymentLinkAccessLogService:
    """Handles creation and management of payment link access records."""

    @staticmethod
    @transaction.atomic
    def create_access_log(
        *,
        payment_link_id: uuid.UUID | str,
        organization_id: uuid.UUID | str,
        access_type: str = PaymentLinkAccessLog.AccessType.VIEW,
        access_method: str = PaymentLinkAccessLog.AccessMethod.PUBLIC,
        result: str = PaymentLinkAccessLog.Result.ALLOWED,
        context_id: uuid.UUID | str | None = None,
        actor_id: uuid.UUID | str | None = None,
        request_id: uuid.UUID | str | None = None,
        is_authenticated: bool = False,
        visitor_id: str = "",
        session_key: str = "",
        ip_address: str | None = None,
        user_agent: str = "",
        referrer_url: str = "",
        request_path: str = "",
        http_method: str = "",
        http_status_code: int | None = None,
        country_code: str = "",
        failure_reason: str = "",
        duration_ms: int | None = None,
        metadata: dict[str, Any] | None = None,
        accessed_at: Any = None,
    ) -> PaymentLinkAccessLog:
        """
        Create and validate an access log.

        The payment link relationship and organization/context identifiers
        are validated together through the model's clean() implementation.
        """
        access_log = PaymentLinkAccessLog(
            payment_link_id=payment_link_id,
            organization_id=organization_id,
            context_id=context_id,
            actor_id=actor_id,
            request_id=request_id,
            access_type=access_type,
            access_method=access_method,
            result=result,
            is_authenticated=is_authenticated,
            visitor_id=visitor_id,
            session_key=session_key,
            ip_address=ip_address,
            user_agent=user_agent,
            referrer_url=referrer_url,
            request_path=request_path,
            http_method=http_method,
            http_status_code=http_status_code,
            country_code=country_code,
            failure_reason=failure_reason,
            duration_ms=duration_ms,
            metadata={} if metadata is None else metadata,
        )

        if accessed_at is not None:
            access_log.accessed_at = accessed_at

        access_log.full_clean()
        access_log.save()

        return access_log

    @classmethod
    def record_access(
        cls,
        **access_data: Any,
    ) -> PaymentLinkAccessLog:
        """Record an access attempt using the standard creation workflow."""
        return cls.create_access_log(**access_data)

    @staticmethod
    @transaction.atomic
    def update_access_log(
        access_log_id: uuid.UUID | str,
        *,
        include_payment_link: bool = False,
        **updates: Any,
    ) -> PaymentLinkAccessLog:
        """
        Update an existing access log after validating the resulting record.

        Only fields belonging to the access log model may be updated.
        Primary keys, relationship identifiers, and automatically managed
        creation timestamps are not mutable through this operation.
        """
        access_log = PaymentLinkAccessLogSelector.get_by_id(
            access_log_id,
            include_payment_link=include_payment_link,
        )

        if access_log is None:
            raise PaymentLinkAccessLog.DoesNotExist(
                "The requested payment link access log does not exist."
            )

        protected_fields = {
            "id",
            "pk",
            "created_at",
            "payment_link",
            "payment_link_id",
        }

        invalid_fields = protected_fields.intersection(updates)

        if invalid_fields:
            raise ValidationError(
                {
                    field: "This field cannot be updated through this service."
                    for field in sorted(invalid_fields)
                }
            )

        model_fields = {
            field.name
            for field in PaymentLinkAccessLog._meta.concrete_fields
        }

        unknown_fields = set(updates) - model_fields

        if unknown_fields:
            raise ValidationError(
                {
                    field: "This is not an editable payment link access log field."
                    for field in sorted(unknown_fields)
                }
            )

        for field, value in updates.items():
            setattr(access_log, field, value)

        access_log.full_clean()
        access_log.save(update_fields=[*updates.keys()])

        return access_log

    @staticmethod
    def get_access_log(
        access_log_id: uuid.UUID | str,
        *,
        include_payment_link: bool = False,
    ) -> PaymentLinkAccessLog | None:
        """Retrieve an access log by its identifier."""
        return PaymentLinkAccessLogSelector.get_by_id(
            access_log_id,
            include_payment_link=include_payment_link,
        )

    @staticmethod
    def get_access_logs_for_payment_link(
        payment_link_id: uuid.UUID | str,
        *,
        include_payment_link: bool = False,
    ):
        """Retrieve access logs belonging to a payment link."""
        return PaymentLinkAccessLogSelector.get_for_payment_link(
            payment_link_id,
            include_payment_link=include_payment_link,
        )

    @staticmethod
    def get_access_logs_for_organization(
        organization_id: uuid.UUID | str,
        *,
        include_payment_link: bool = False,
    ):
        """Retrieve access logs belonging to an organization."""
        return PaymentLinkAccessLogSelector.get_for_organization(
            organization_id,
            include_payment_link=include_payment_link,
        )

    @staticmethod
    def get_access_logs_for_request(
        request_id: uuid.UUID | str,
        *,
        include_payment_link: bool = False,
    ):
        """Retrieve access logs associated with a request correlation ID."""
        return PaymentLinkAccessLogSelector.get_by_request_id(
            request_id,
            include_payment_link=include_payment_link,
        )

    @staticmethod
    def get_recent_access_logs(
        *,
        limit: int = 100,
        organization_id: uuid.UUID | str | None = None,
        payment_link_id: uuid.UUID | str | None = None,
        include_payment_link: bool = False,
    ):
        """Retrieve the most recent access logs within the supplied scope."""
        return PaymentLinkAccessLogSelector.get_recent(
            limit=limit,
            organization_id=organization_id,
            payment_link_id=payment_link_id,
            include_payment_link=include_payment_link,
        )

    @staticmethod
    def get_access_logs_for_date_range(
        start,
        end,
        *,
        organization_id: uuid.UUID | str | None = None,
        payment_link_id: uuid.UUID | str | None = None,
    ):
        """Retrieve access logs recorded within a date range."""
        return PaymentLinkAccessLogSelector.get_date_range(
            start,
            end,
            organization_id=organization_id,
            payment_link_id=payment_link_id,
        )

    @staticmethod
    def search_access_logs(
        term: str,
        *,
        organization_id: uuid.UUID | str | None = None,
        payment_link_id: uuid.UUID | str | None = None,
        include_payment_link: bool = False,
    ):
        """Search access logs by visitor, request, client, and failure details."""
        return PaymentLinkAccessLogSelector.search(
            term,
            organization_id=organization_id,
            payment_link_id=payment_link_id,
            include_payment_link=include_payment_link,
        )

    @staticmethod
    def get_access_logs_for_export(
        *,
        organization_id: uuid.UUID | str,
        start=None,
        end=None,
    ):
        """Retrieve organization-scoped access logs for export."""
        return PaymentLinkAccessLogSelector.get_queryset_for_export(
            organization_id=organization_id,
            start=start,
            end=end,
        )

    @staticmethod
    def delete_access_log(
        access_log_id: uuid.UUID | str,
    ) -> bool:
        """
        Delete an access log by its identifier.

        Returns whether a record was actually deleted.
        """
        access_log = PaymentLinkAccessLogSelector.get_by_id(access_log_id)

        if access_log is None:
            return False

        access_log.delete()
        return True

    @staticmethod
    def delete_access_logs_for_payment_link(
        payment_link_id: uuid.UUID | str,
    ) -> int:
        """
        Delete all access logs belonging to a payment link.

        Returns the number of access-log records deleted.
        """
        if not PaymentLinkAccessLogSelector._is_valid_uuid(payment_link_id):
            return 0

        deleted_count, _ = PaymentLinkAccessLog.objects.filter(
            payment_link_id=payment_link_id,
        ).delete()

        return deleted_count