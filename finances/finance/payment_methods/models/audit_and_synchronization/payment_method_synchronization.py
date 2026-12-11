import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class PaymentMethodSynchronization(models.Model):
    """
    Tracks synchronization state between a central payment method and an
    external payment provider.

    This model represents the current synchronization state. Individual
    synchronization attempts and lifecycle events should be recorded
    separately through PaymentMethodSynchronizationLog.

    Provider responses and metadata stored here must not contain credentials,
    authentication tokens, card data, bank account details, or other secrets.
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

    class ResourceType(models.TextChoices):
        PAYMENT_METHOD = "PAYMENT_METHOD", "Payment Method"
        PROVIDER_REFERENCE = "PROVIDER_REFERENCE", "Provider Reference"
        CUSTOMER = "CUSTOMER", "Customer"
        ACCOUNT = "ACCOUNT", "Account"
        OTHER = "OTHER", "Other"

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
        help_text="Central payment method participating in synchronization.",
    )

    provider = models.ForeignKey(
        "core_payment_method.PaymentMethodProvider",
        on_delete=models.PROTECT,
        related_name="payment_method_synchronizations",
        db_index=True,
        help_text="External payment provider involved in synchronization.",
    )

    provider_reference = models.ForeignKey(
        "core_payment_method.PaymentMethodProviderReference",
        on_delete=models.SET_NULL,
        related_name="synchronizations",
        null=True,
        blank=True,
        db_index=True,
        help_text="Optional provider reference associated with synchronization.",
    )

    resource_type = models.CharField(
        max_length=30,
        choices=ResourceType.choices,
        default=ResourceType.PAYMENT_METHOD,
        db_index=True,
        help_text="Type of resource being synchronized.",
    )

    direction = models.CharField(
        max_length=20,
        choices=Direction.choices,
        default=Direction.BIDIRECTIONAL,
        db_index=True,
        help_text="Direction in which synchronization data flows.",
    )

    trigger = models.CharField(
        max_length=20,
        choices=Trigger.choices,
        default=Trigger.AUTOMATIC,
        db_index=True,
        help_text="Event or process that initiated synchronization.",
    )

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
        help_text="Current synchronization lifecycle status.",
    )

    is_enabled = models.BooleanField(
        default=True,
        db_index=True,
        help_text="Whether synchronization is enabled for this relationship.",
    )

    synchronization_key = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        help_text="Optional idempotency or correlation key for synchronization.",
    )

    provider_resource_reference = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        help_text="Non-sensitive identifier of the synchronized provider resource.",
    )

    attempt_count = models.PositiveIntegerField(
        default=0,
        help_text="Total number of synchronization attempts.",
    )

    maximum_attempts = models.PositiveIntegerField(
        default=5,
        help_text="Maximum number of permitted synchronization attempts.",
    )

    last_attempted_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Timestamp of the most recent synchronization attempt.",
    )

    last_succeeded_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Timestamp of the most recent successful synchronization.",
    )

    next_attempt_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Scheduled timestamp for the next synchronization attempt.",
    )

    started_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp when the current synchronization operation started.",
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp when the most recent synchronization operation ended.",
    )

    last_error_code = models.CharField(
        max_length=100,
        blank=True,
        help_text="Non-sensitive machine-readable error code from the last attempt.",
    )

    last_error_message = models.TextField(
        blank=True,
        help_text="Sanitized error description from the last synchronization attempt.",
    )

    provider_metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Additional non-sensitive provider synchronization information. "
            "Credentials and financial secrets must never be stored here."
        ),
    )

    synchronization_metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional non-sensitive synchronization configuration and context.",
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
        ordering = ("-updated_at", "-id")
        indexes = [
            models.Index(
                fields=["payment_method", "provider", "status"],
                name="fpms_method_provider_status_idx",
            ),
            models.Index(
                fields=["provider", "status", "next_attempt_at"],
                name="fpms_provider_retry_idx",
            ),
            models.Index(
                fields=["status", "last_attempted_at"],
                name="fpms_status_attempt_idx",
            ),
            models.Index(
                fields=["payment_method", "is_enabled"],
                name="fpms_method_enabled_idx",
            ),
            models.Index(
                fields=["provider", "resource_type", "direction"],
                name="fpms_provider_resource_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "payment_method",
                    "provider",
                    "resource_type",
                    "direction",
                ],
                name="fpms_unique_method_provider_sync",
            ),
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
                    resource_type__in=[
                        choice for choice, _label in ResourceType.choices
                    ]
                ),
                name="fpms_valid_resource_type",
            ),
            models.CheckConstraint(
                condition=models.Q(attempt_count__gte=0),
                name="fpms_attempt_count_nonnegative",
            ),
            models.CheckConstraint(
                condition=models.Q(maximum_attempts__gte=1),
                name="fpms_max_attempts_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    attempt_count__lte=models.F("maximum_attempts")
                ),
                name="fpms_attempts_within_limit",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(started_at__isnull=True)
                    | models.Q(last_attempted_at__isnull=False)
                ),
                name="fpms_started_requires_attempt",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(completed_at__isnull=True)
                    | models.Q(started_at__isnull=False)
                ),
                name="fpms_completed_requires_start",
            ),
        ]

    TERMINAL_STATUSES = frozenset(
        {
            Status.SUCCEEDED,
            Status.FAILED,
            Status.PARTIALLY_SUCCEEDED,
            Status.CANCELLED,
            Status.DISABLED,
        }
    )

    NON_RETRYABLE_STATUSES = frozenset(
        {
            Status.SUCCEEDED,
            Status.CANCELLED,
            Status.DISABLED,
        }
    )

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

    def clean(self):
        super().clean()

        errors = {}

        for field in (
            "synchronization_key",
            "provider_resource_reference",
            "last_error_code",
            "last_error_message",
        ):
            value = getattr(self, field, None)
            if isinstance(value, str):
                setattr(self, field, value.strip())

        for field, choices, message in (
            (
                "status",
                self.Status.values,
                "Select a valid synchronization status.",
            ),
            (
                "direction",
                self.Direction.values,
                "Select a valid synchronization direction.",
            ),
            (
                "trigger",
                self.Trigger.values,
                "Select a valid synchronization trigger.",
            ),
            (
                "resource_type",
                self.ResourceType.values,
                "Select a valid synchronization resource type.",
            ),
        ):
            value = getattr(self, field, None)
            if isinstance(value, str):
                value = value.strip().upper()
                setattr(self, field, value)
                if value not in choices:
                    errors[field] = message

        if self.attempt_count > self.maximum_attempts:
            errors["attempt_count"] = (
                "Attempt count cannot exceed the maximum number of attempts."
            )

        if self.maximum_attempts < 1:
            errors["maximum_attempts"] = (
                "Maximum attempts must be at least one."
            )

        if self.status == self.Status.IN_PROGRESS:
            if self.started_at is None:
                errors["started_at"] = (
                    "An in-progress synchronization must have a start timestamp."
                )

            if self.completed_at is not None:
                errors["completed_at"] = (
                    "An in-progress synchronization cannot have a completion timestamp."
                )

        if self.status in self.TERMINAL_STATUSES:
            if (
                self.status != self.Status.DISABLED
                and self.started_at is not None
                and self.completed_at is None
            ):
                errors["completed_at"] = (
                    "A completed synchronization operation requires a completion timestamp."
                )

        if self.started_at and self.last_attempted_at:
            if self.started_at < self.last_attempted_at:
                errors["started_at"] = (
                    "The start timestamp cannot precede the last attempt timestamp."
                )

        if self.completed_at and self.started_at:
            if self.completed_at < self.started_at:
                errors["completed_at"] = (
                    "The completion timestamp cannot precede the start timestamp."
                )

        if self.last_succeeded_at and self.last_attempted_at:
            if self.last_succeeded_at > self.last_attempted_at:
                errors["last_succeeded_at"] = (
                    "The last successful timestamp cannot be later than the last attempt timestamp."
                )

        if self.next_attempt_at and self.completed_at:
            if self.next_attempt_at < self.completed_at:
                errors["next_attempt_at"] = (
                    "The next attempt cannot be scheduled before the previous operation completed."
                )

        if not isinstance(self.provider_metadata, dict):
            errors["provider_metadata"] = (
                "Provider metadata must be a dictionary."
            )
        else:
            try:
                self._validate_metadata(self.provider_metadata)
            except ValidationError as exc:
                errors.update(exc.message_dict)

        if not isinstance(self.synchronization_metadata, dict):
            errors["synchronization_metadata"] = (
                "Synchronization metadata must be a dictionary."
            )
        else:
            try:
                self._validate_metadata(self.synchronization_metadata)
            except ValidationError as exc:
                errors.update(exc.message_dict)

        if (
            self.provider_reference_id
            and self.provider_id
            and self.provider_reference.provider_id != self.provider_id
        ):
            errors["provider_reference"] = (
                "The provider reference must belong to the selected provider."
            )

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
                {
                    "provider_metadata": (
                        "Sensitive credential or secret fields are not "
                        "permitted in synchronization metadata: "
                        + ", ".join(sorted(forbidden))
                    )
                }
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_terminal(self):
        """Return whether the synchronization has reached a terminal state."""
        return self.status in self.TERMINAL_STATUSES

    @property
    def can_retry(self):
        """Return whether another synchronization attempt is permitted."""
        return (
            self.is_enabled
            and self.status not in self.NON_RETRYABLE_STATUSES
            and self.attempt_count < self.maximum_attempts
        )

    @property
    def has_attempts_remaining(self):
        """Return whether the configured attempt limit has not been reached."""
        return self.attempt_count < self.maximum_attempts

    @property
    def is_due_for_retry(self):
        """Return whether a retry is due at the current time."""
        if not self.can_retry:
            return False

        if self.next_attempt_at is None:
            return True

        return self.next_attempt_at <= timezone.now()

    @property
    def is_successful(self):
        """Return whether the most recent synchronization succeeded."""
        return self.status == self.Status.SUCCEEDED

    @property
    def is_running(self):
        """Return whether synchronization is currently in progress."""
        return self.status == self.Status.IN_PROGRESS

    @property
    def has_failed(self):
        """Return whether the latest synchronization attempt failed."""
        return self.status == self.Status.FAILED

    @property
    def has_error(self):
        """Return whether an error code or message is recorded."""
        return bool(self.last_error_code or self.last_error_message)

    @property
    def has_provider_metadata(self):
        """Return whether provider metadata is available."""
        return bool(self.provider_metadata)

    @property
    def has_synchronization_metadata(self):
        """Return whether synchronization metadata is available."""
        return bool(self.synchronization_metadata)

    def __str__(self):
        return (
            f"{self.payment_method_id} synchronization with "
            f"{self.provider_id} ({self.status})"
        )