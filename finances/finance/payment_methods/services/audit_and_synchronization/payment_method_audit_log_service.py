from collections.abc import Mapping
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction

from core.finance.payment_methods.models.audit_and_synchronization.payment_method_audit_log import (
    PaymentMethodAuditLog,
)
from core.finance.payment_methods.selectors.audit_and_synchronization.payment_method_audit_log_selector import (
    PaymentMethodAuditLogSelector,
)


class PaymentMethodAuditLogService:
    """
    Business operations for recording and retrieving payment method audit logs.

    Audit records are historical records. This service deliberately exposes
    creation and retrieval operations rather than update or deletion methods.

    Changes and metadata must contain non-sensitive information. Sensitive
    values are rejected when their dictionary keys identify financial data,
    authentication credentials, or security secrets.
    """

    model = PaymentMethodAuditLog
    selector = PaymentMethodAuditLogSelector

    SENSITIVE_KEY_FRAGMENTS = (
        "accountnumber",
        "cardnumber",
        "cardpan",
        "cvv",
        "cvc",
        "securitycode",
        "password",
        "passwd",
        "pin",
        "otp",
        "onetimepassword",
        "token",
        "accesstoken",
        "refreshtoken",
        "authtoken",
        "authorization",
        "credential",
        "secret",
        "privatekey",
        "sessionid",
        "sessiontoken",
        "bankaccount",
        "routingnumber",
        "sortcode",
        "iban",
        "swiftcode",
    )

    ALLOWED_CREATE_FIELDS = frozenset(
        {
            "payment_method",
            "payment_method_id_snapshot",
            "event_type",
            "actor_type",
            "actor_id",
            "actor_name",
            "actor_email",
            "severity",
            "description",
            "changes",
            "metadata",
            "correlation_id",
            "request_id",
            "source",
            "ip_address",
            "user_agent",
        }
    )

    @classmethod
    @transaction.atomic
    def create(
        cls,
        *,
        event_type=None,
        payment_method=None,
        payment_method_id_snapshot="",
        actor_type=None,
        actor_id="",
        actor_name="",
        actor_email="",
        severity=None,
        description="",
        changes=None,
        metadata=None,
        correlation_id="",
        request_id="",
        source="",
        ip_address=None,
        user_agent="",
    ) -> PaymentMethodAuditLog:
        """
        Create and persist an audit record.

        The model performs field validation and snapshot population. This
        service additionally validates the structure of changes and metadata
        and rejects dictionaries containing sensitive keys.
        """
        normalized_changes = {} if changes is None else changes
        normalized_metadata = {} if metadata is None else metadata

        cls._validate_payload(normalized_changes, "changes")
        cls._validate_payload(normalized_metadata, "metadata")

        values = {
            "payment_method": payment_method,
            "payment_method_id_snapshot": payment_method_id_snapshot,
            "event_type": event_type or cls.model.EventType.OTHER,
            "actor_type": actor_type or cls.model.ActorType.UNKNOWN,
            "actor_id": actor_id,
            "actor_name": actor_name,
            "actor_email": actor_email,
            "severity": severity or cls.model.Severity.INFO,
            "description": description,
            "changes": normalized_changes,
            "metadata": normalized_metadata,
            "correlation_id": correlation_id,
            "request_id": request_id,
            "source": source,
            "ip_address": ip_address,
            "user_agent": user_agent,
        }

        return cls.model.objects.create(**values)

    @classmethod
    def record_event(cls, **kwargs) -> PaymentMethodAuditLog:
        """Record an audit event using the standard creation operation."""
        return cls.create(**kwargs)

    @classmethod
    def record_created(cls, *, payment_method=None, **kwargs):
        """Record creation of a payment method."""
        return cls._record_event(
            event_type=cls.model.EventType.CREATED,
            payment_method=payment_method,
            **kwargs,
        )

    @classmethod
    def record_updated(
        cls,
        *,
        payment_method=None,
        changes=None,
        **kwargs,
    ):
        """Record changes made to a payment method."""
        return cls._record_event(
            event_type=cls.model.EventType.UPDATED,
            payment_method=payment_method,
            changes=changes,
            **kwargs,
        )

    @classmethod
    def record_activated(cls, *, payment_method=None, **kwargs):
        """Record activation of a payment method."""
        return cls._record_event(
            event_type=cls.model.EventType.ACTIVATED,
            payment_method=payment_method,
            **kwargs,
        )

    @classmethod
    def record_deactivated(cls, *, payment_method=None, **kwargs):
        """Record deactivation of a payment method."""
        return cls._record_event(
            event_type=cls.model.EventType.DEACTIVATED,
            payment_method=payment_method,
            **kwargs,
        )

    @classmethod
    def record_verified(cls, *, payment_method=None, **kwargs):
        """Record successful verification of a payment method."""
        return cls._record_event(
            event_type=cls.model.EventType.VERIFIED,
            payment_method=payment_method,
            **kwargs,
        )

    @classmethod
    def record_verification_failed(
        cls,
        *,
        payment_method=None,
        severity=None,
        **kwargs,
    ):
        """Record failed payment method verification."""
        return cls._record_event(
            event_type=cls.model.EventType.VERIFICATION_FAILED,
            payment_method=payment_method,
            severity=severity or cls.model.Severity.WARNING,
            **kwargs,
        )

    @classmethod
    def record_default_set(cls, *, payment_method=None, **kwargs):
        """Record when a payment method becomes the default."""
        return cls._record_event(
            event_type=cls.model.EventType.DEFAULT_SET,
            payment_method=payment_method,
            **kwargs,
        )

    @classmethod
    def record_default_removed(cls, *, payment_method=None, **kwargs):
        """Record removal of a payment method's default status."""
        return cls._record_event(
            event_type=cls.model.EventType.DEFAULT_REMOVED,
            payment_method=payment_method,
            **kwargs,
        )

    @classmethod
    def record_shared(cls, *, payment_method=None, **kwargs):
        """Record sharing of a payment method."""
        return cls._record_event(
            event_type=cls.model.EventType.SHARED,
            payment_method=payment_method,
            **kwargs,
        )

    @classmethod
    def record_access_granted(cls, *, payment_method=None, **kwargs):
        """Record access being granted to a payment method."""
        return cls._record_event(
            event_type=cls.model.EventType.ACCESS_GRANTED,
            payment_method=payment_method,
            **kwargs,
        )

    @classmethod
    def record_access_revoked(cls, *, payment_method=None, **kwargs):
        """Record access being revoked from a payment method."""
        return cls._record_event(
            event_type=cls.model.EventType.ACCESS_REVOKED,
            payment_method=payment_method,
            **kwargs,
        )

    @classmethod
    def record_authorization_granted(
        cls,
        *,
        payment_method=None,
        **kwargs,
    ):
        """Record authorization being granted for a payment method."""
        return cls._record_event(
            event_type=cls.model.EventType.AUTHORIZATION_GRANTED,
            payment_method=payment_method,
            **kwargs,
        )

    @classmethod
    def record_authorization_revoked(
        cls,
        *,
        payment_method=None,
        **kwargs,
    ):
        """Record authorization being revoked for a payment method."""
        return cls._record_event(
            event_type=cls.model.EventType.AUTHORIZATION_REVOKED,
            payment_method=payment_method,
            **kwargs,
        )

    @classmethod
    def record_expired(cls, *, payment_method=None, **kwargs):
        """Record expiration of a payment method."""
        return cls._record_event(
            event_type=cls.model.EventType.EXPIRED,
            payment_method=payment_method,
            **kwargs,
        )

    @classmethod
    def record_removed(cls, *, payment_method=None, **kwargs):
        """Record removal of a payment method."""
        return cls._record_event(
            event_type=cls.model.EventType.REMOVED,
            payment_method=payment_method,
            **kwargs,
        )

    @classmethod
    def record_provider_synchronized(
        cls,
        *,
        payment_method=None,
        **kwargs,
    ):
        """Record successful synchronization with a payment provider."""
        return cls._record_event(
            event_type=cls.model.EventType.PROVIDER_SYNCHRONIZED,
            payment_method=payment_method,
            **kwargs,
        )

    @classmethod
    def record_provider_sync_failed(
        cls,
        *,
        payment_method=None,
        severity=None,
        **kwargs,
    ):
        """Record failed synchronization with a payment provider."""
        return cls._record_event(
            event_type=cls.model.EventType.PROVIDER_SYNC_FAILED,
            payment_method=payment_method,
            severity=severity or cls.model.Severity.ERROR,
            **kwargs,
        )

    @classmethod
    def record_compliance_updated(
        cls,
        *,
        payment_method=None,
        changes=None,
        **kwargs,
    ):
        """Record a payment-method compliance update."""
        return cls._record_event(
            event_type=cls.model.EventType.COMPLIANCE_UPDATED,
            payment_method=payment_method,
            changes=changes,
            **kwargs,
        )

    @classmethod
    def record_security_event(
        cls,
        *,
        payment_method=None,
        severity=None,
        **kwargs,
    ):
        """Record a security-related payment-method event."""
        return cls._record_event(
            event_type=cls.model.EventType.SECURITY_EVENT,
            payment_method=payment_method,
            severity=severity or cls.model.Severity.WARNING,
            **kwargs,
        )

    @classmethod
    def _record_event(
        cls,
        *,
        event_type,
        payment_method=None,
        **kwargs,
    ) -> PaymentMethodAuditLog:
        """Create an event with a predefined event type."""
        if "event_type" in kwargs:
            raise ValidationError(
                {"event_type": "The event type is determined by this operation."}
            )

        return cls.create(
            event_type=event_type,
            payment_method=payment_method,
            **kwargs,
        )

    @classmethod
    def get_by_id(cls, audit_log_id):
        """Retrieve an audit record by its UUID."""
        return cls.selector.get_by_id(audit_log_id)

    @classmethod
    def get_all(cls):
        """Return all audit records."""
        return cls.selector.get_all()

    @classmethod
    def get_for_payment_method(cls, payment_method):
        """Return audit records associated with a payment method."""
        return cls.selector.get_by_payment_method(payment_method)

    @classmethod
    def get_by_payment_method_id(cls, payment_method_id):
        """Return audit records associated with a payment method ID."""
        return cls.selector.get_by_payment_method_id(payment_method_id)

    @classmethod
    def get_by_payment_method_snapshot(cls, payment_method_id_snapshot):
        """Retrieve records by their retained payment-method ID snapshot."""
        return cls.selector.get_by_payment_method_snapshot(
            payment_method_id_snapshot
        )

    @classmethod
    def get_by_event_type(cls, event_type):
        """Return records matching an event type."""
        return cls.selector.filter_by_event_type(event_type)

    @classmethod
    def get_by_event_types(cls, event_types):
        """Return records matching any of the supplied event types."""
        return cls.selector.filter_by_event_types(event_types)

    @classmethod
    def get_by_actor_type(cls, actor_type):
        """Return records created by a particular actor category."""
        return cls.selector.filter_by_actor_type(actor_type)

    @classmethod
    def get_by_actor_id(cls, actor_id):
        """Return records created by a particular actor identifier."""
        return cls.selector.filter_by_actor_id(actor_id)

    @classmethod
    def get_by_actor_email(cls, actor_email):
        """Return records matching an actor email address."""
        return cls.selector.filter_by_actor_email(actor_email)

    @classmethod
    def get_by_severity(cls, severity):
        """Return records matching a severity level."""
        return cls.selector.filter_by_severity(severity)

    @classmethod
    def get_failures(cls):
        """Return failed operations and error-level audit records."""
        return cls.selector.get_failures()

    @classmethod
    def get_successful_events(cls):
        """Return events not classified as failures."""
        return cls.selector.get_successful_events()

    @classmethod
    def get_critical_events(cls):
        """Return critical-severity audit records."""
        return cls.selector.get_critical()

    @classmethod
    def get_recent(cls, limit=100):
        """Return the most recent audit records."""
        return cls.selector.get_recent(limit=limit)

    @classmethod
    def get_recent_for_payment_method(cls, payment_method, limit=100):
        """Return recent audit records for one payment method."""
        return cls.selector.get_recent_for_payment_method(
            payment_method,
            limit=limit,
        )

    @classmethod
    def get_recent_failures(cls, limit=100):
        """Return the most recent failed audit events."""
        return cls.selector.get_recent_failures(limit=limit)

    @classmethod
    def search(cls, query):
        """Search descriptive and correlation fields."""
        return cls.selector.search(query)

    @classmethod
    def get_collection(cls, **filters):
        """Return audit records matching the supplied collection filters."""
        return cls.selector.get_collection(**filters)

    @classmethod
    def get_for_date_range(cls, start=None, end=None):
        """Return records occurring within an optional date range."""
        return cls.selector.filter_by_date_range(start=start, end=end)

    @classmethod
    def get_since(cls, since):
        """Return records occurring at or after the supplied timestamp."""
        return cls.selector.get_since(since)

    @classmethod
    def get_until(cls, until):
        """Return records occurring at or before the supplied timestamp."""
        return cls.selector.get_until(until)

    @classmethod
    def get_with_changes(cls):
        """Return records containing change details."""
        return cls.selector.get_with_changes()

    @classmethod
    def get_with_metadata(cls):
        """Return records containing additional metadata."""
        return cls.selector.get_with_metadata()

    @classmethod
    def get_by_metadata_key(cls, key):
        """Return records containing a particular metadata key."""
        return cls.selector.get_by_metadata_key(key)

    @classmethod
    def get_by_metadata_value(cls, key, value):
        """Return records matching a top-level metadata key and value."""
        return cls.selector.get_by_metadata_value(key, value)

    @classmethod
    def get_by_change_key(cls, key):
        """Return records containing a particular change key."""
        return cls.selector.get_by_change_key(key)

    @classmethod
    def get_for_display(cls):
        """Return the optimized queryset for standard audit displays."""
        return cls.selector.get_queryset_for_display()

    @classmethod
    def get_for_export(cls):
        """Return complete audit records in deterministic newest-first order."""
        return cls.selector.get_queryset_for_export()

    @classmethod
    def count_all(cls):
        """Return the total number of audit records."""
        return cls.selector.count_all()

    @classmethod
    def count_for_payment_method(cls, payment_method_id):
        """Count audit records associated with a payment method."""
        return cls.selector.count_by_payment_method(payment_method_id)

    @classmethod
    def count_by_event_type(cls, event_type):
        """Count records for an event type."""
        return cls.selector.count_by_event_type(event_type)

    @classmethod
    def count_by_actor_type(cls, actor_type):
        """Count records for an actor category."""
        return cls.selector.count_by_actor_type(actor_type)

    @classmethod
    def count_by_severity(cls, severity):
        """Count records for a severity level."""
        return cls.selector.count_by_severity(severity)

    @classmethod
    def count_failures(cls):
        """Count failed audit events."""
        return cls.selector.count_failures()

    @classmethod
    def count_critical(cls):
        """Count critical-severity audit records."""
        return cls.selector.count_critical()

    @classmethod
    def count_by_source(cls, source):
        """Count records originating from a source."""
        return cls.selector.count_by_source(source)

    @classmethod
    def count_by_correlation_id(cls, correlation_id):
        """Count records sharing a correlation identifier."""
        return cls.selector.count_by_correlation_id(correlation_id)

    @classmethod
    def count_by_event_type_grouped(cls):
        """Return audit-record counts grouped by event type."""
        return cls.selector.count_by_event_type_grouped()

    @classmethod
    def count_by_severity_grouped(cls):
        """Return audit-record counts grouped by severity."""
        return cls.selector.count_by_severity_grouped()

    @classmethod
    def exists_for_payment_method(cls, payment_method_id):
        """Check whether a payment method has audit records."""
        return cls.selector.exists_for_payment_method(payment_method_id)

    @classmethod
    def exists_for_correlation_id(cls, correlation_id):
        """Check whether an audit record uses a correlation identifier."""
        return cls.selector.exists_for_correlation_id(correlation_id)

    @classmethod
    def exists_for_request_id(cls, request_id):
        """Check whether an audit record uses a request identifier."""
        return cls.selector.exists_for_request_id(request_id)

    @classmethod
    def _validate_payload(cls, payload: Any, field_name: str) -> None:
        """Validate JSON payload structure and reject sensitive dictionary keys."""
        if not isinstance(payload, dict):
            raise ValidationError(
                {field_name: f"{field_name.capitalize()} must be a dictionary."}
            )

        cls._validate_mapping_keys(payload, field_name)

    @classmethod
    def _validate_mapping_keys(
        cls,
        value: Any,
        field_name: str,
        parent_path: str = "",
    ) -> None:
        """Recursively inspect mappings and sequences for sensitive keys."""
        if isinstance(value, Mapping):
            for key, nested_value in value.items():
                normalized_key = cls._normalize_sensitive_key(key)
                current_path = (
                    f"{parent_path}.{key}" if parent_path else str(key)
                )

                if cls._is_sensitive_key(normalized_key):
                    raise ValidationError(
                        {
                            field_name: (
                                f"Sensitive information is not permitted "
                                f"in {field_name}: {current_path}."
                            )
                        }
                    )

                cls._validate_mapping_keys(
                    nested_value,
                    field_name,
                    current_path,
                )

        elif isinstance(value, (list, tuple)):
            for index, nested_value in enumerate(value):
                cls._validate_mapping_keys(
                    nested_value,
                    field_name,
                    f"{parent_path}[{index}]",
                )

    @staticmethod
    def _normalize_sensitive_key(key: Any) -> str:
        """Normalize a dictionary key for sensitive-name detection."""
        return "".join(
            character.lower()
            for character in str(key)
            if character.isalnum()
        )

    @classmethod
    def _is_sensitive_key(cls, normalized_key: str) -> bool:
        """Determine whether a normalized key identifies sensitive data."""
        return any(
            fragment in normalized_key
            for fragment in cls.SENSITIVE_KEY_FRAGMENTS
        )