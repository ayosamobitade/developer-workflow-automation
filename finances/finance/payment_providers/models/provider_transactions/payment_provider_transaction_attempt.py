import uuid
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class PaymentProviderTransactionAttempt(models.Model):
    """
    Represents an individual processing attempt for a payment provider
    transaction.

    A transaction may have multiple attempts when processing is retried,
    routed through another processing path, or recovered after a temporary
    failure. Each attempt records its own lifecycle, outcome, provider
    response, and diagnostic information independently of the parent
    transaction's overall lifecycle.
    """

    class AttemptType(models.TextChoices):
        INITIAL = "initial", _("Initial")
        RETRY = "retry", _("Retry")
        FAILOVER = "failover", _("Failover")
        MANUAL = "manual", _("Manual")
        RECOVERY = "recovery", _("Recovery")
        OTHER = "other", _("Other")

    class Outcome(models.TextChoices):
        PENDING = "pending", _("Pending")
        PROCESSING = "processing", _("Processing")
        SUCCESS = "success", _("Successful")
        FAILURE = "failure", _("Failed")
        CANCELLED = "cancelled", _("Cancelled")
        EXPIRED = "expired", _("Expired")
        UNKNOWN = "unknown", _("Unknown")

    class Source(models.TextChoices):
        PLATFORM = "platform", _("Platform")
        PROVIDER = "provider", _("Provider")
        ADMIN = "admin", _("Administrator")
        SYSTEM = "system", _("System")
        OTHER = "other", _("Other")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    transaction = models.ForeignKey(
        "payment_providers.PaymentProviderTransaction",
        on_delete=models.CASCADE,
        related_name="attempts",
        help_text=_("Transaction to which this processing attempt belongs."),
    )

    attempt_number = models.PositiveIntegerField(
        help_text=_("Sequential attempt number within the parent transaction."),
    )

    attempt_type = models.CharField(
        max_length=20,
        choices=AttemptType.choices,
        default=AttemptType.INITIAL,
        db_index=True,
        help_text=_("Type of processing attempt."),
    )

    outcome = models.CharField(
        max_length=20,
        choices=Outcome.choices,
        default=Outcome.PENDING,
        db_index=True,
        help_text=_("Outcome of this individual processing attempt."),
    )

    status = models.ForeignKey(
        "payment_providers.PaymentProviderTransactionStatus",
        on_delete=models.PROTECT,
        related_name="attempts",
        null=True,
        blank=True,
        help_text=_("Optional provider or platform status assigned to this attempt."),
    )

    source = models.CharField(
        max_length=20,
        choices=Source.choices,
        default=Source.PLATFORM,
        db_index=True,
        help_text=_("System or actor that initiated this attempt."),
    )

    provider_reference = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        help_text=_("Reference assigned to this attempt by the payment provider."),
    )

    idempotency_key = models.CharField(
        max_length=255,
        blank=True,
        help_text=_("Optional idempotency key used for this processing attempt."),
    )

    request_id = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        help_text=_("Identifier for the provider API request associated with this attempt."),
    )

    correlation_id = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        help_text=_("Correlation identifier used to trace this attempt across systems."),
    )

    amount = models.DecimalField(
        max_digits=20,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.000001"))],
        help_text=_("Optional amount submitted during this attempt."),
    )

    currency = models.CharField(
        max_length=3,
        blank=True,
        help_text=_("Optional three-letter ISO 4217 currency code for this attempt."),
    )

    started_at = models.DateTimeField(
        default=timezone.now,
        db_index=True,
        help_text=_("Date and time this processing attempt started."),
    )

    processing_started_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("Date and time provider processing began for this attempt."),
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Date and time this attempt completed successfully."),
    )

    failed_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Date and time this attempt failed."),
    )

    cancelled_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("Date and time this attempt was cancelled."),
    )

    expired_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("Date and time this attempt expired."),
    )

    duration_ms = models.PositiveBigIntegerField(
        null=True,
        blank=True,
        help_text=_("Processing duration for this attempt in milliseconds."),
    )

    failure_code = models.CharField(
        max_length=100,
        blank=True,
        help_text=_("Error code returned by the provider or platform."),
    )

    failure_message = models.TextField(
        blank=True,
        help_text=_("Non-sensitive description of why this attempt failed."),
    )

    provider_response_code = models.CharField(
        max_length=100,
        blank=True,
        help_text=_("Response code returned by the payment provider."),
    )

    provider_response_message = models.TextField(
        blank=True,
        help_text=_("Non-sensitive response message returned by the provider."),
    )

    request_metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_("Non-sensitive metadata describing the attempt request."),
    )

    response_metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_("Non-sensitive metadata describing the provider response."),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Additional non-sensitive attempt information. Do not store "
            "credentials, access tokens, card security codes, or payment secrets."
        ),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        app_label = "payment_providers"
        db_table = "payment_provider_transaction_attempts"
        verbose_name = _("Payment Provider Transaction Attempt")
        verbose_name_plural = _("Payment Provider Transaction Attempts")
        ordering = ("transaction", "attempt_number")
        indexes = [
            models.Index(
                fields=["transaction", "attempt_number"],
                name="pp_tx_attempt_number_idx",
            ),
            models.Index(
                fields=["transaction", "outcome"],
                name="pp_tx_attempt_outcome_idx",
            ),
            models.Index(
                fields=["status", "created_at"],
                name="pp_tx_attempt_status_created_idx",
            ),
            models.Index(
                fields=["attempt_type", "created_at"],
                name="pp_tx_attempt_type_created_idx",
            ),
            models.Index(
                fields=["source", "created_at"],
                name="pp_tx_attempt_source_created_idx",
            ),
            models.Index(
                fields=["started_at"],
                name="pp_tx_attempt_started_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(attempt_number__gt=0),
                name="pp_tx_attempt_number_positive",
            ),
            models.CheckConstraint(
                condition=Q(amount__isnull=True) | Q(amount__gt=0),
                name="pp_tx_attempt_amount_positive",
            ),
            models.UniqueConstraint(
                fields=["transaction", "attempt_number"],
                name="uniq_pp_tx_attempt_number",
            ),
            models.UniqueConstraint(
                fields=["transaction", "idempotency_key"],
                condition=~Q(idempotency_key=""),
                name="uniq_pp_tx_attempt_idempotency",
            ),
            models.UniqueConstraint(
                fields=["transaction", "provider_reference"],
                condition=~Q(provider_reference=""),
                name="uniq_pp_tx_attempt_provider_ref",
            ),
        ]

    def __str__(self):
        return (
            f"{self.transaction.reference} - "
            f"Attempt {self.attempt_number} ({self.outcome})"
        )

    def clean(self):
        """
        Validate attempt identity, parent transaction compatibility,
        status consistency, and attempt lifecycle timestamps.
        """
        super().clean()

        errors = {}

        text_fields = (
            "provider_reference",
            "idempotency_key",
            "request_id",
            "correlation_id",
            "failure_code",
            "failure_message",
            "provider_response_code",
            "provider_response_message",
        )

        for field_name in text_fields:
            value = getattr(self, field_name)

            if value:
                setattr(self, field_name, value.strip())

        if self.currency:
            self.currency = self.currency.strip().upper()

            if len(self.currency) != 3 or not self.currency.isalpha():
                errors["currency"] = _(
                    "Currency must be a three-letter alphabetic ISO 4217 code."
                )

        for field_name in (
            "request_metadata",
            "response_metadata",
            "metadata",
        ):
            value = getattr(self, field_name)

            if value is None or not isinstance(value, dict):
                errors[field_name] = _(
                    "Attempt metadata must be a JSON object."
                )

        if self.transaction_id:
            transaction = self.transaction

            if self.amount is not None and self.amount > transaction.amount:
                errors["amount"] = _(
                    "Attempt amount cannot exceed the parent transaction amount."
                )

            if self.currency and self.currency != transaction.currency:
                errors["currency"] = _(
                    "Attempt currency must match the parent transaction currency."
                )

        if self.started_at and self.processing_started_at:
            if self.processing_started_at < self.started_at:
                errors["processing_started_at"] = _(
                    "Attempt processing cannot start before the attempt starts."
                )

        lifecycle_timestamps = [
            ("completed_at", self.completed_at),
            ("failed_at", self.failed_at),
            ("cancelled_at", self.cancelled_at),
            ("expired_at", self.expired_at),
        ]

        for field_name, timestamp in lifecycle_timestamps:
            if self.started_at and timestamp and timestamp < self.started_at:
                errors[field_name] = _(
                    "An attempt lifecycle timestamp cannot precede its start time."
                )

            if (
                timestamp
                and self.processing_started_at
                and timestamp < self.processing_started_at
            ):
                errors[field_name] = _(
                    "An attempt cannot reach a terminal outcome before processing starts."
                )

        populated_terminal_timestamps = [
            field_name
            for field_name, timestamp in lifecycle_timestamps
            if timestamp is not None
        ]

        if len(populated_terminal_timestamps) > 1:
            errors["completed_at"] = _(
                "An attempt cannot have multiple terminal lifecycle timestamps."
            )

        if self.outcome == self.Outcome.SUCCESS:
            if not self.completed_at:
                errors["completed_at"] = _(
                    "A successful attempt must have a completion timestamp."
                )

            if self.failed_at or self.cancelled_at or self.expired_at:
                errors["outcome"] = _(
                    "A successful attempt cannot have another terminal outcome."
                )

            if self.failure_code or self.failure_message:
                errors["failure_message"] = _(
                    "A successful attempt cannot contain failure details."
                )

        elif self.outcome == self.Outcome.FAILURE:
            if not self.failed_at:
                errors["failed_at"] = _(
                    "A failed attempt must have a failure timestamp."
                )

            if not self.failure_code and not self.failure_message:
                errors["failure_message"] = _(
                    "A failed attempt must include a failure code or message."
                )

            if self.completed_at or self.cancelled_at or self.expired_at:
                errors["outcome"] = _(
                    "A failed attempt cannot have another terminal outcome."
                )

        elif self.outcome == self.Outcome.CANCELLED:
            if not self.cancelled_at:
                errors["cancelled_at"] = _(
                    "A cancelled attempt must have a cancellation timestamp."
                )

            if self.completed_at or self.failed_at or self.expired_at:
                errors["outcome"] = _(
                    "A cancelled attempt cannot have another terminal outcome."
                )

        elif self.outcome == self.Outcome.EXPIRED:
            if not self.expired_at:
                errors["expired_at"] = _(
                    "An expired attempt must have an expiration timestamp."
                )

            if self.completed_at or self.failed_at or self.cancelled_at:
                errors["outcome"] = _(
                    "An expired attempt cannot have another terminal outcome."
                )

        elif self.outcome in (
            self.Outcome.PENDING,
            self.Outcome.PROCESSING,
            self.Outcome.UNKNOWN,
        ):
            if any(
                timestamp is not None
                for _, timestamp in lifecycle_timestamps
            ):
                errors["outcome"] = _(
                    "A non-terminal attempt outcome cannot have a terminal lifecycle timestamp."
                )

        if self.status_id:
            status = self.status

            if not status.is_active:
                errors["status"] = _(
                    "An inactive transaction status cannot be assigned to an attempt."
                )

            if self.transaction_id and status.provider_id:
                if status.provider_id != self.transaction.provider_id:
                    errors["status"] = _(
                        "The attempt status belongs to a different payment provider."
                    )

            status_outcome_mapping = {
                status.Category.PENDING: self.Outcome.PENDING,
                status.Category.PROCESSING: self.Outcome.PROCESSING,
                status.Category.SUCCESS: self.Outcome.SUCCESS,
                status.Category.FAILURE: self.Outcome.FAILURE,
                status.Category.CANCELLED: self.Outcome.CANCELLED,
                status.Category.EXPIRED: self.Outcome.EXPIRED,
                status.Category.UNKNOWN: self.Outcome.UNKNOWN,
            }

            expected_outcome = status_outcome_mapping.get(status.category)

            if expected_outcome and self.outcome != expected_outcome:
                errors["status"] = _(
                    "The attempt outcome must match the assigned transaction status category."
                )

            if status.is_success and self.outcome != self.Outcome.SUCCESS:
                errors["status"] = _(
                    "A successful transaction status requires a successful attempt outcome."
                )

            if status.is_failure and self.outcome != self.Outcome.FAILURE:
                errors["status"] = _(
                    "A failure transaction status requires a failed attempt outcome."
                )

            if status.is_terminal and self.outcome in (
                self.Outcome.PENDING,
                self.Outcome.PROCESSING,
                self.Outcome.UNKNOWN,
            ):
                errors["status"] = _(
                    "A terminal transaction status cannot be assigned to a non-terminal attempt."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        """
        Normalize attempt identifiers and validate attempt data before
        persistence.
        """
        text_fields = (
            "provider_reference",
            "idempotency_key",
            "request_id",
            "correlation_id",
            "failure_code",
            "failure_message",
            "provider_response_code",
            "provider_response_message",
        )

        for field_name in text_fields:
            value = getattr(self, field_name)

            if value:
                setattr(self, field_name, value.strip())

        if self.currency:
            self.currency = self.currency.strip().upper()

        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_successful(self):
        return self.outcome == self.Outcome.SUCCESS

    @property
    def is_failed(self):
        return self.outcome == self.Outcome.FAILURE

    @property
    def is_pending(self):
        return self.outcome == self.Outcome.PENDING

    @property
    def is_processing(self):
        return self.outcome == self.Outcome.PROCESSING

    @property
    def is_terminal(self):
        return self.outcome in (
            self.Outcome.SUCCESS,
            self.Outcome.FAILURE,
            self.Outcome.CANCELLED,
            self.Outcome.EXPIRED,
        )

    @property
    def is_completed(self):
        return self.completed_at is not None

    @property
    def is_cancelled(self):
        return self.cancelled_at is not None

    @property
    def is_expired(self):
        return self.expired_at is not None

    @property
    def is_retry(self):
        return self.attempt_type == self.AttemptType.RETRY

    @property
    def is_failover(self):
        return self.attempt_type == self.AttemptType.FAILOVER

    @property
    def has_failure_details(self):
        return bool(self.failure_code or self.failure_message)

    @property
    def duration_seconds(self):
        if self.duration_ms is None:
            return None

        return self.duration_ms / 1000