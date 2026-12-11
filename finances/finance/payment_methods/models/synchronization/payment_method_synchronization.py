import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


class PaymentMethodSynchronization(models.Model):
    """
    Tracks the synchronization state of a payment method with a provider.

    This model represents the current state of a synchronization operation.
    Individual lifecycle events, attempts, outcomes, and errors are preserved
    in PaymentMethodSynchronizationLog.

    Provider credentials, authentication tokens, raw card information, bank
    account credentials, and other sensitive payment data must never be stored
    in this model or its metadata.
    """

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        QUEUED = "QUEUED", "Queued"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        SUCCEEDED = "SUCCEEDED", "Succeeded"
        FAILED = "FAILED", "Failed"
        PARTIALLY_SUCCEEDED = "PARTIALLY_SUCCEEDED", "Partially Succeeded"
        CANCELLED = "CANCELLED", "Cancelled"
        DISABLED = "DISABLED", "Disabled"

    class Direction(models.TextChoices):
        OUTBOUND = "OUTBOUND", "Outbound"
        INBOUND = "INBOUND", "Inbound"
        BIDIRECTIONAL = "BIDIRECTIONAL", "Bidirectional"

    class Trigger(models.TextChoices):
        MANUAL = "MANUAL", "Manual"
        AUTOMATIC = "AUTOMATIC", "Automatic"
        SCHEDULED = "SCHEDULED", "Scheduled"
        WEBHOOK = "WEBHOOK", "Webhook"
        RETRY = "RETRY", "Retry"
        SYSTEM = "SYSTEM", "System"

    class Frequency(models.TextChoices):
        ON_DEMAND = "ON_DEMAND", "On Demand"
        HOURLY = "HOURLY", "Hourly"
        DAILY = "DAILY", "Daily"
        WEEKLY = "WEEKLY", "Weekly"
        MONTHLY = "MONTHLY", "Monthly"
        CUSTOM = "CUSTOM", "Custom"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_method = models.ForeignKey(
        "core_payment_method.PaymentMethod",
        on_delete=models.CASCADE,
        related_name="synchronizations",
        db_index=True,
        help_text="Payment method whose provider representation is synchronized.",
    )

    provider = models.ForeignKey(
        "core_payment_method.PaymentMethodProvider",
        on_delete=models.PROTECT,
        related_name="payment_method_synchronizations",
        db_index=True,
        help_text="Provider with which the payment method is synchronized.",
    )

    provider_reference = models.ForeignKey(
        "core_payment_method.PaymentMethodProviderReference",
        on_delete=models.SET_NULL,
        related_name="synchronizations",
        null=True,
        blank=True,
        help_text=(
            "Provider-side reference associated with this synchronization, "
            "when one is available."
        ),
    )

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
        help_text="Current state of the synchronization operation.",
    )

    direction = models.CharField(
        max_length=20,
        choices=Direction.choices,
        default=Direction.OUTBOUND,
        db_index=True,
        help_text="Direction in which synchronization data is exchanged.",
    )

    trigger = models.CharField(
        max_length=20,
        choices=Trigger.choices,
        default=Trigger.AUTOMATIC,
        db_index=True,
        help_text="Event or process responsible for initiating synchronization.",
    )

    frequency = models.CharField(
        max_length=20,
        choices=Frequency.choices,
        default=Frequency.ON_DEMAND,
        db_index=True,
        help_text="Configured frequency for recurring synchronization.",
    )

    is_enabled = models.BooleanField(
        default=True,
        db_index=True,
        help_text="Whether this synchronization is enabled.",
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text="Whether this synchronization record is currently active.",
    )

    is_recurring = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Whether synchronization is performed on a recurring schedule.",
    )

    interval_seconds = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text=(
            "Custom synchronization interval in seconds when frequency is CUSTOM."
        ),
    )

    next_scheduled_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Next scheduled synchronization timestamp.",
    )

    last_started_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp when the most recent synchronization attempt started.",
    )

    last_completed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp when the most recent synchronization attempt completed.",
    )

    last_succeeded_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp of the most recent successful synchronization.",
    )

    last_failed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp of the most recent failed synchronization.",
    )

    last_event_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Timestamp of the most recent recorded synchronization event.",
    )

    attempt_count = models.PositiveIntegerField(
        default=0,
        help_text="Total number of synchronization attempts.",
    )

    successful_attempt_count = models.PositiveIntegerField(
        default=0,
        help_text="Number of successful synchronization attempts.",
    )

    failed_attempt_count = models.PositiveIntegerField(
        default=0,
        help_text="Number of failed synchronization attempts.",
    )

    maximum_attempts = models.PositiveIntegerField(
        default=3,
        help_text="Maximum number of attempts permitted for this synchronization.",
    )

    retry_count = models.PositiveIntegerField(
        default=0,
        help_text="Number of retries performed after unsuccessful attempts.",
    )

    retry_delay_seconds = models.PositiveIntegerField(
        default=60,
        help_text="Delay in seconds before a retry is eligible to run.",
    )

    next_retry_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Timestamp when the next retry may be attempted.",
    )

    last_error_code = models.CharField(
        max_length=100,
        blank=True,
        db_index=True,
        help_text="Non-sensitive machine-readable code for the most recent error.",
    )

    last_error_message = models.TextField(
        blank=True,
        help_text="Sanitized description of the most recent synchronization error.",
    )

    last_provider_event_reference = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        help_text=(
            "Non-sensitive identifier of the most recently processed provider event."
        ),
    )

    correlation_id = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        help_text="Non-sensitive identifier used to correlate synchronization activity.",
    )

    idempotency_key = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        help_text="Non-sensitive key used to prevent duplicate synchronization work.",
    )

    configuration = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Non-sensitive synchronization configuration. Never store "
            "credentials, authentication tokens, payment data, or secrets."
        ),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Additional non-sensitive synchronization context. "
            "Sensitive credentials and financial information are prohibited."
        ),
    )

    started_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp when the current synchronization lifecycle started.",
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp when the current synchronization lifecycle completed.",
    )

    expires_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Optional timestamp after which this synchronization is no longer valid.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_method_synchronizations"
        verbose_name = "Payment Method Synchronization"
        verbose_name_plural = "Payment Method Synchronizations"
        ordering = ("-updated_at", "-created_at", "-id")
        indexes = [
            models.Index(
                fields=["payment_method", "status"],
                name="fpms_method_status_idx",
            ),
            models.Index(
                fields=["provider", "status"],
                name="fpms_provider_status_idx",
            ),
            models.Index(
                fields=["provider_reference", "status"],
                name="fpms_ref_status_idx",
            ),
            models.Index(
                fields=["status", "next_scheduled_at"],
                name="fpms_status_schedule_idx",
            ),
            models.Index(
                fields=["status", "next_retry_at"],
                name="fpms_status_retry_idx",
            ),
            models.Index(
                fields=["is_enabled", "is_active", "status"],
                name="fpms_enabled_active_idx",
            ),
            models.Index(
                fields=["correlation_id", "created_at"],
                name="fpms_correlation_created_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    status__in=[
                        choice for choice, _label in Status.choices
                    ]
                ),
                name="fpms_valid_status",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    direction__in=[
                        choice for choice, _label in Direction.choices
                    ]
                ),
                name="fpms_valid_direction",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    trigger__in=[
                        choice for choice, _label in Trigger.choices
                    ]
                ),
                name="fpms_valid_trigger",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    frequency__in=[
                        choice for choice, _label in Frequency.choices
                    ]
                ),
                name="fpms_valid_frequency",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(is_recurring=False)
                    | ~models.Q(frequency=Frequency.ON_DEMAND)
                ),
                name="fpms_recurring_frequency",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(frequency=Frequency.CUSTOM, interval_seconds__gt=0)
                    | (
                        ~models.Q(frequency=Frequency.CUSTOM)
                        & models.Q(interval_seconds__isnull=True)
                    )
                ),
                name="fpms_custom_interval_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(maximum_attempts__gte=1),
                name="fpms_max_attempts_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    successful_attempt_count__lte=models.F("attempt_count")
                ),
                name="fpms_success_count_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    failed_attempt_count__lte=models.F("attempt_count")
                ),
                name="fpms_failure_count_valid",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(last_started_at__isnull=True)
                    | models.Q(last_completed_at__isnull=True)
                    | models.Q(last_completed_at__gte=models.F("last_started_at"))
                ),
                name="fpms_last_attempt_time_valid",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(started_at__isnull=True)
                    | models.Q(completed_at__isnull=True)
                    | models.Q(completed_at__gte=models.F("started_at"))
                ),
                name="fpms_lifecycle_time_valid",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        last_succeeded_at__isnull=True,
                    )
                    | models.Q(
                        last_failed_at__isnull=True,
                    )
                    | models.Q(last_succeeded_at__gte=models.F("last_failed_at"))
                    | models.Q(last_failed_at__gte=models.F("last_succeeded_at"))
                ),
                name="fpms_outcome_timestamps_valid",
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
        "configuration",
        "metadata",
    )

    def clean(self):
        super().clean()

        errors = {}

        string_fields = (
            "last_error_code",
            "last_error_message",
            "last_provider_event_reference",
            "correlation_id",
            "idempotency_key",
        )

        for field in string_fields:
            value = getattr(self, field, None)
            if isinstance(value, str):
                setattr(self, field, value.strip())

        choice_fields = (
            ("status", self.Status.values),
            ("direction", self.Direction.values),
            ("trigger", self.Trigger.values),
            ("frequency", self.Frequency.values),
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

        if self.payment_method_id and self.provider_id:
            payment_method_provider_id = self.payment_method.provider_id

            if (
                payment_method_provider_id is not None
                and payment_method_provider_id != self.provider_id
            ):
                errors["provider"] = (
                    "The synchronization provider does not match the "
                    "payment method's preferred provider."
                )

        if self.provider_reference_id:
            if self.payment_method_id and (
                self.provider_reference.payment_method_id
                != self.payment_method_id
            ):
                errors["provider_reference"] = (
                    "The provider reference belongs to a different payment method."
                )

            if self.provider_id and (
                self.provider_reference.provider_id != self.provider_id
            ):
                errors["provider_reference"] = (
                    "The provider reference belongs to a different provider."
                )

        if self.is_recurring and self.frequency == self.Frequency.ON_DEMAND:
            errors["frequency"] = (
                "Recurring synchronization requires a recurring frequency."
            )

        if self.frequency == self.Frequency.CUSTOM:
            if not self.interval_seconds or self.interval_seconds < 1:
                errors["interval_seconds"] = (
                    "A positive interval is required for custom frequency."
                )
        elif self.interval_seconds is not None:
            errors["interval_seconds"] = (
                "An interval may only be specified for custom frequency."
            )

        if self.maximum_attempts < 1:
            errors["maximum_attempts"] = (
                "The maximum number of attempts must be at least one."
            )

        if self.successful_attempt_count > self.attempt_count:
            errors["successful_attempt_count"] = (
                "Successful attempts cannot exceed the total attempt count."
            )

        if self.failed_attempt_count > self.attempt_count:
            errors["failed_attempt_count"] = (
                "Failed attempts cannot exceed the total attempt count."
            )

        if self.retry_count > self.attempt_count:
            errors["retry_count"] = (
                "Retry count cannot exceed the total attempt count."
            )

        if self.last_started_at and self.last_completed_at:
            if self.last_completed_at < self.last_started_at:
                errors["last_completed_at"] = (
                    "The last completion timestamp cannot precede "
                    "the last start timestamp."
                )

        if self.started_at and self.completed_at:
            if self.completed_at < self.started_at:
                errors["completed_at"] = (
                    "The completion timestamp cannot precede the start timestamp."
                )

        if self.expires_at and self.created_at:
            if self.expires_at < self.created_at:
                errors["expires_at"] = (
                    "The expiration timestamp cannot precede creation."
                )

        if self.status == self.Status.IN_PROGRESS:
            if self.completed_at is not None:
                errors["completed_at"] = (
                    "An in-progress synchronization cannot have a completion timestamp."
                )

        if self.status in {
            self.Status.SUCCEEDED,
            self.Status.FAILED,
            self.Status.PARTIALLY_SUCCEEDED,
            self.Status.CANCELLED,
            self.Status.DISABLED,
        }:
            if self.completed_at is None:
                errors["completed_at"] = (
                    "A terminal synchronization status requires a completion timestamp."
                )

        if self.status == self.Status.SUCCEEDED and self.last_succeeded_at is None:
            errors["last_succeeded_at"] = (
                "A successful synchronization must record its success timestamp."
            )

        if self.status == self.Status.FAILED and self.last_failed_at is None:
            errors["last_failed_at"] = (
                "A failed synchronization must record its failure timestamp."
            )

        if self.status == self.Status.FAILED and not (
            self.last_error_code or self.last_error_message
        ):
            errors["last_error_message"] = (
                "A failed synchronization must include an error code "
                "or error message."
            )

        if not self.is_enabled and self.status not in {
            self.Status.DISABLED,
            self.Status.CANCELLED,
        }:
            errors["status"] = (
                "A disabled synchronization must have DISABLED or CANCELLED status."
            )

        for field in self.METADATA_FIELDS:
            value = getattr(self, field, None)

            if not isinstance(value, dict):
                errors[field] = "Synchronization metadata must be a dictionary."
                continue

            try:
                self._validate_metadata(value)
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
                "Sensitive fields are not permitted in synchronization metadata: "
                + ", ".join(sorted(forbidden))
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_successful(self):
        """Return whether the latest synchronization status is successful."""
        return self.status == self.Status.SUCCEEDED

    @property
    def is_failed(self):
        """Return whether the latest synchronization status is failed."""
        return self.status == self.Status.FAILED

    @property
    def is_terminal(self):
        """Return whether the synchronization has reached a terminal state."""
        return self.status in {
            self.Status.SUCCEEDED,
            self.Status.FAILED,
            self.Status.PARTIALLY_SUCCEEDED,
            self.Status.CANCELLED,
            self.Status.DISABLED,
        }

    @property
    def can_retry(self):
        """Return whether another synchronization attempt is permitted."""
        return (
            self.is_enabled
            and self.is_active
            and self.status
            in {
                self.Status.FAILED,
                self.Status.PARTIALLY_SUCCEEDED,
            }
            and self.attempt_count < self.maximum_attempts
        )

    @property
    def attempts_remaining(self):
        """Return the number of synchronization attempts still available."""
        return max(self.maximum_attempts - self.attempt_count, 0)

    @property
    def has_error(self):
        """Return whether an error code or message is recorded."""
        return bool(self.last_error_code or self.last_error_message)

    @property
    def has_provider_reference(self):
        """Return whether a provider reference is associated with this record."""
        return self.provider_reference_id is not None

    @property
    def is_due(self):
        """Return whether a scheduled synchronization is currently due."""
        if not self.is_enabled or not self.is_active:
            return False

        if self.status in {
            self.Status.IN_PROGRESS,
            self.Status.DISABLED,
            self.Status.CANCELLED,
        }:
            return False

        now = timezone.now()

        if self.next_retry_at is not None:
            return self.next_retry_at <= now

        if self.next_scheduled_at is not None:
            return self.next_scheduled_at <= now

        return self.status in {
            self.Status.PENDING,
            self.Status.QUEUED,
            self.Status.FAILED,
            self.Status.PARTIALLY_SUCCEEDED,
        }

    @property
    def duration_seconds(self):
        """Return the duration of the latest lifecycle, when available."""
        if self.started_at is None or self.completed_at is None:
            return None

        return (self.completed_at - self.started_at).total_seconds()

    def __str__(self):
        return (
            f"{self.payment_method_id} synchronization with "
            f"provider {self.provider_id} ({self.status})"
        )