import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class PaymentMethodSynchronizationLog(models.Model):
    """
    Immutable record of a payment-method synchronization event or attempt.

    PaymentMethodSynchronization stores the current synchronization state;
    this model preserves the historical events and outcomes that produced
    that state.

    Request and response summaries must contain sanitized, non-sensitive
    information only. Credentials, authentication tokens, card data, bank
    account details, and other secrets must never be stored in this log.
    """

    class EventType(models.TextChoices):
        CREATED = "CREATED", "Created"
        QUEUED = "QUEUED", "Queued"
        STARTED = "STARTED", "Started"
        REQUEST_SENT = "REQUEST_SENT", "Request Sent"
        RESPONSE_RECEIVED = "RESPONSE_RECEIVED", "Response Received"
        SUCCEEDED = "SUCCEEDED", "Succeeded"
        FAILED = "FAILED", "Failed"
        PARTIALLY_SUCCEEDED = "PARTIALLY_SUCCEEDED", "Partially Succeeded"
        RETRY_SCHEDULED = "RETRY_SCHEDULED", "Retry Scheduled"
        RETRY_STARTED = "RETRY_STARTED", "Retry Started"
        CANCELLED = "CANCELLED", "Cancelled"
        DISABLED = "DISABLED", "Disabled"
        RE_ENABLED = "RE_ENABLED", "Re-enabled"
        STATUS_CHANGED = "STATUS_CHANGED", "Status Changed"
        CONFIGURATION_CHANGED = "CONFIGURATION_CHANGED", "Configuration Changed"
        WEBHOOK_RECEIVED = "WEBHOOK_RECEIVED", "Webhook Received"
        RECONCILIATION = "RECONCILIATION", "Reconciliation"
        OTHER = "OTHER", "Other"

    class Outcome(models.TextChoices):
        SUCCESS = "SUCCESS", "Success"
        FAILURE = "FAILURE", "Failure"
        PARTIAL = "PARTIAL", "Partial Success"
        PENDING = "PENDING", "Pending"
        SKIPPED = "SKIPPED", "Skipped"
        CANCELLED = "CANCELLED", "Cancelled"
        UNKNOWN = "UNKNOWN", "Unknown"

    class ActorType(models.TextChoices):
        SYSTEM = "SYSTEM", "System"
        USER = "USER", "User"
        PROVIDER = "PROVIDER", "Provider"
        WEBHOOK = "WEBHOOK", "Webhook"
        SCHEDULED_TASK = "SCHEDULED_TASK", "Scheduled Task"
        API = "API", "API"
        OTHER = "OTHER", "Other"

    class Severity(models.TextChoices):
        DEBUG = "DEBUG", "Debug"
        INFO = "INFO", "Info"
        WARNING = "WARNING", "Warning"
        ERROR = "ERROR", "Error"
        CRITICAL = "CRITICAL", "Critical"

    class Direction(models.TextChoices):
        OUTBOUND = "OUTBOUND", "Outbound"
        INBOUND = "INBOUND", "Inbound"
        BIDIRECTIONAL = "BIDIRECTIONAL", "Bidirectional"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        QUEUED = "QUEUED", "Queued"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        SUCCEEDED = "SUCCEEDED", "Succeeded"
        FAILED = "FAILED", "Failed"
        PARTIALLY_SUCCEEDED = "PARTIALLY_SUCCEEDED", "Partially Succeeded"
        CANCELLED = "CANCELLED", "Cancelled"
        DISABLED = "DISABLED", "Disabled"

    class Trigger(models.TextChoices):
        MANUAL = "MANUAL", "Manual"
        AUTOMATIC = "AUTOMATIC", "Automatic"
        SCHEDULED = "SCHEDULED", "Scheduled"
        WEBHOOK = "WEBHOOK", "Webhook"
        RETRY = "RETRY", "Retry"
        SYSTEM = "SYSTEM", "System"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    synchronization = models.ForeignKey(
        "core_payment_method.PaymentMethodSynchronization",
        on_delete=models.CASCADE,
        related_name="logs",
        db_index=True,
        help_text="Synchronization operation associated with this log entry.",
    )

    event_type = models.CharField(
        max_length=30,
        choices=EventType.choices,
        db_index=True,
        help_text="Specific event recorded in the synchronization lifecycle.",
    )

    outcome = models.CharField(
        max_length=20,
        choices=Outcome.choices,
        default=Outcome.UNKNOWN,
        db_index=True,
        help_text="Outcome of the event or synchronization attempt.",
    )

    severity = models.CharField(
        max_length=10,
        choices=Severity.choices,
        default=Severity.INFO,
        db_index=True,
        help_text="Severity level assigned to this event.",
    )

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        null=True,
        blank=True,
        db_index=True,
        help_text="Synchronization status after this event, when applicable.",
    )

    previous_status = models.CharField(
        max_length=30,
        choices=Status.choices,
        null=True,
        blank=True,
        help_text="Synchronization status before this event, when applicable.",
    )

    direction = models.CharField(
        max_length=20,
        choices=Direction.choices,
        null=True,
        blank=True,
        db_index=True,
        help_text="Direction of data flow associated with this event.",
    )

    trigger = models.CharField(
        max_length=20,
        choices=Trigger.choices,
        null=True,
        blank=True,
        help_text="Trigger responsible for the event, when applicable.",
    )

    attempt_number = models.PositiveIntegerField(
        default=0,
        db_index=True,
        help_text=(
            "Attempt number associated with this event. Zero represents "
            "an event that is not associated with a specific attempt."
        ),
    )

    event_key = models.CharField(
        max_length=150,
        blank=True,
        db_index=True,
        help_text="Optional stable key for identifying or correlating an event.",
    )

    correlation_id = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        help_text="Non-sensitive identifier used to correlate related operations.",
    )

    idempotency_key = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        help_text="Non-sensitive idempotency key associated with the event.",
    )

    provider_event_reference = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        help_text="Non-sensitive identifier assigned to the event by the provider.",
    )

    actor_type = models.CharField(
        max_length=20,
        choices=ActorType.choices,
        default=ActorType.SYSTEM,
        db_index=True,
        help_text="Category of actor responsible for generating the event.",
    )

    actor_reference = models.CharField(
        max_length=255,
        blank=True,
        help_text="Non-sensitive identifier of the user, service, or actor.",
    )

    source = models.CharField(
        max_length=100,
        blank=True,
        help_text="Application component or process that generated the event.",
    )

    operation = models.CharField(
        max_length=100,
        blank=True,
        help_text="Operation or action associated with the event.",
    )

    message = models.TextField(
        blank=True,
        help_text="Human-readable description of the synchronization event.",
    )

    error_code = models.CharField(
        max_length=100,
        blank=True,
        db_index=True,
        help_text="Non-sensitive machine-readable error code, when applicable.",
    )

    error_message = models.TextField(
        blank=True,
        help_text="Sanitized error description, when applicable.",
    )

    request_summary = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Sanitized summary of the outbound request. Never store "
            "credentials, authentication headers, payment credentials, "
            "or sensitive financial information."
        ),
    )

    response_summary = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Sanitized summary of the provider response. Never store "
            "credentials, authentication tokens, card data, or bank details."
        ),
    )

    event_metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional non-sensitive context describing this event.",
    )

    started_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp when the operation represented by this event started.",
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp when the operation represented by this event completed.",
    )

    occurred_at = models.DateTimeField(
        default=timezone.now,
        db_index=True,
        help_text="Timestamp when the synchronization event occurred.",
    )

    duration_ms = models.PositiveBigIntegerField(
        null=True,
        blank=True,
        help_text="Duration of the operation in milliseconds, when available.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    class Meta:
        db_table = "finance_payment_method_sync_logs"
        verbose_name = "Payment Method Synchronization Log"
        verbose_name_plural = "Payment Method Synchronization Logs"
        ordering = ("-occurred_at", "-created_at", "-id")
        indexes = [
            models.Index(
                fields=["synchronization", "occurred_at"],
                name="fpmsl_sync_occurred_idx",
            ),
            models.Index(
                fields=["synchronization", "event_type", "occurred_at"],
                name="fpmsl_sync_event_time_idx",
            ),
            models.Index(
                fields=["synchronization", "attempt_number"],
                name="fpmsl_sync_attempt_idx",
            ),
            models.Index(
                fields=["outcome", "severity", "occurred_at"],
                name="fpmsl_outcome_severity_idx",
            ),
            models.Index(
                fields=["correlation_id", "occurred_at"],
                name="fpmsl_correlation_time_idx",
            ),
            models.Index(
                fields=["provider_event_reference"],
                name="fpmsl_provider_event_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    event_type__in=[
                        choice for choice, _label in EventType.choices
                    ]
                ),
                name="fpmsl_valid_event_type",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    outcome__in=[
                        choice for choice, _label in Outcome.choices
                    ]
                ),
                name="fpmsl_valid_outcome",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    severity__in=[
                        choice for choice, _label in Severity.choices
                    ]
                ),
                name="fpmsl_valid_severity",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(status__isnull=True)
                    | models.Q(
                        status__in=[
                            choice for choice, _label in Status.choices
                        ]
                    )
                ),
                name="fpmsl_valid_status",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(previous_status__isnull=True)
                    | models.Q(
                        previous_status__in=[
                            choice for choice, _label in Status.choices
                        ]
                    )
                ),
                name="fpmsl_valid_previous_status",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(direction__isnull=True)
                    | models.Q(
                        direction__in=[
                            choice for choice, _label in Direction.choices
                        ]
                    )
                ),
                name="fpmsl_valid_direction",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(trigger__isnull=True)
                    | models.Q(
                        trigger__in=[
                            choice for choice, _label in Trigger.choices
                        ]
                    )
                ),
                name="fpmsl_valid_trigger",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    actor_type__in=[
                        choice for choice, _label in ActorType.choices
                    ]
                ),
                name="fpmsl_valid_actor_type",
            ),
            models.CheckConstraint(
                condition=models.Q(attempt_number__gte=0),
                name="fpmsl_attempt_nonnegative",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(started_at__isnull=True)
                    | models.Q(completed_at__isnull=True)
                    | models.Q(completed_at__gte=models.F("started_at"))
                ),
                name="fpmsl_valid_event_duration",
            ),
        ]

    FORBIDDEN_METADATA_KEYS = frozenset(
        {
            "access_token",
            "account_number",
            "api_key",
            "apikey",
            "auth_token",
            "authentication_token",
            "authorization",
            "bank_account",
            "bank_account_number",
            "bearer_token",
            "card_data",
            "card_number",
            "client_secret",
            "credential",
            "credentials",
            "cvv",
            "cvc",
            "iban",
            "otp",
            "password",
            "pin",
            "private_key",
            "refresh_token",
            "routing_number",
            "secret",
            "secret_key",
            "security_code",
            "token",
        }
    )

    METADATA_FIELDS = (
        "request_summary",
        "response_summary",
        "event_metadata",
    )

    IMMUTABLE_FIELDS = (
        "synchronization",
        "event_type",
        "outcome",
        "severity",
        "status",
        "previous_status",
        "direction",
        "trigger",
        "attempt_number",
        "event_key",
        "correlation_id",
        "idempotency_key",
        "provider_event_reference",
        "actor_type",
        "actor_reference",
        "source",
        "operation",
        "message",
        "error_code",
        "error_message",
        "request_summary",
        "response_summary",
        "event_metadata",
        "started_at",
        "completed_at",
        "occurred_at",
        "duration_ms",
    )

    def clean(self):
        super().clean()

        errors = {}

        string_fields = (
            "event_key",
            "correlation_id",
            "idempotency_key",
            "provider_event_reference",
            "actor_reference",
            "source",
            "operation",
            "message",
            "error_code",
            "error_message",
        )

        for field in string_fields:
            value = getattr(self, field, None)
            if isinstance(value, str):
                setattr(self, field, value.strip())

        choice_fields = (
            ("event_type", self.EventType.values),
            ("outcome", self.Outcome.values),
            ("severity", self.Severity.values),
            ("status", self.Status.values),
            ("previous_status", self.Status.values),
            ("direction", self.Direction.values),
            ("trigger", self.Trigger.values),
            ("actor_type", self.ActorType.values),
        )

        for field, choices in choice_fields:
            value = getattr(self, field, None)

            if value is None:
                continue

            if isinstance(value, str):
                value = value.strip().upper()
                setattr(self, field, value)

            if value not in choices:
                errors[field] = "Select a valid choice."

        if self.completed_at and self.started_at:
            if self.completed_at < self.started_at:
                errors["completed_at"] = (
                    "Completion timestamp cannot precede the start timestamp."
                )

        if self.occurred_at and self.started_at:
            if self.started_at > self.occurred_at:
                errors["started_at"] = (
                    "The operation start timestamp cannot be later than "
                    "the event occurrence timestamp."
                )

        if self.occurred_at and self.completed_at:
            if self.completed_at > self.occurred_at:
                errors["completed_at"] = (
                    "The operation completion timestamp cannot be later "
                    "than the event occurrence timestamp."
                )

        if (
            self.event_type in {
                self.EventType.STARTED,
                self.EventType.RETRY_STARTED,
            }
            and self.attempt_number < 1
        ):
            errors["attempt_number"] = (
                "Started synchronization events must have a positive attempt number."
            )

        if (
            self.event_type
            in {
                self.EventType.SUCCEEDED,
                self.EventType.FAILED,
                self.EventType.PARTIALLY_SUCCEEDED,
            }
            and self.attempt_number < 1
        ):
            errors["attempt_number"] = (
                "Attempt outcome events must have a positive attempt number."
            )

        if self.outcome == self.Outcome.FAILURE and not (
            self.error_code or self.error_message
        ):
            errors["error_message"] = (
                "Failure events must include an error code or error message."
            )

        if (
            self.previous_status
            and self.status
            and self.previous_status == self.status
            and self.event_type == self.EventType.STATUS_CHANGED
        ):
            errors["status"] = (
                "A status-change event must record different previous and current statuses."
            )

        for field in self.METADATA_FIELDS:
            metadata = getattr(self, field, None)

            if not isinstance(metadata, dict):
                errors[field] = "Event metadata must be a dictionary."
                continue

            try:
                self._validate_metadata(metadata)
            except ValidationError as exc:
                errors[field] = exc.messages

        if errors:
            raise ValidationError(errors)

    @classmethod
    def _validate_metadata(cls, metadata):
        forbidden = set()

        def inspect(value):
            if isinstance(value, dict):
                for key, nested_value in value.items():
                    normalized_key = (
                        str(key)
                        .strip()
                        .lower()
                        .replace("-", "_")
                        .replace(" ", "_")
                    )

                    if (
                        normalized_key in cls.FORBIDDEN_METADATA_KEYS
                        or normalized_key.endswith("_token")
                        or normalized_key.endswith("_secret")
                        or normalized_key.endswith("_password")
                        or normalized_key.endswith("_pin")
                        or normalized_key.endswith("_otp")
                    ):
                        forbidden.add(str(key))

                    inspect(nested_value)

            elif isinstance(value, (list, tuple)):
                for item in value:
                    inspect(item)

        inspect(metadata)

        if forbidden:
            raise ValidationError(
                "Sensitive fields are not permitted in synchronization logs: "
                + ", ".join(sorted(forbidden))
            )

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError(
                "Synchronization log entries are immutable and cannot be updated."
            )

        if self.pk and type(self).objects.filter(pk=self.pk).exists():
            raise ValidationError(
                "Synchronization log entries are immutable and cannot be updated."
            )

        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_successful(self):
        """Return whether the recorded event represents a successful outcome."""
        return self.outcome == self.Outcome.SUCCESS

    @property
    def is_failure(self):
        """Return whether the recorded event represents a failed outcome."""
        return self.outcome == self.Outcome.FAILURE

    @property
    def is_terminal_event(self):
        """Return whether this event represents a terminal synchronization result."""
        return self.event_type in {
            self.EventType.SUCCEEDED,
            self.EventType.FAILED,
            self.EventType.PARTIALLY_SUCCEEDED,
            self.EventType.CANCELLED,
            self.EventType.DISABLED,
        }

    @property
    def has_error(self):
        """Return whether an error code or message is recorded."""
        return bool(self.error_code or self.error_message)

    @property
    def has_request_summary(self):
        """Return whether a request summary is available."""
        return bool(self.request_summary)

    @property
    def has_response_summary(self):
        """Return whether a response summary is available."""
        return bool(self.response_summary)

    @property
    def duration_seconds(self):
        """Return the recorded duration in seconds, if available."""
        if self.duration_ms is None:
            return None

        return self.duration_ms / 1000

    def __str__(self):
        return (
            f"{self.event_type} for synchronization "
            f"{self.synchronization_id} at {self.occurred_at}"
        )