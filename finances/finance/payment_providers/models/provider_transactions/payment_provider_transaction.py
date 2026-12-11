import uuid
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class PaymentProviderTransaction(models.Model):
    """
    Represents a financial transaction processed or managed through a
    payment provider.

    A transaction belongs to a payment provider and may be associated with
    a specific provider account. Its current lifecycle state is represented
    by a PaymentProviderTransactionStatus record.

    Provider transaction attempts, events, and external references are
    managed through their respective transaction-domain models.
    """

    class TransactionType(models.TextChoices):
        PAYMENT = "payment", _("Payment")
        REFUND = "refund", _("Refund")
        PAYOUT = "payout", _("Payout")
        TRANSFER = "transfer", _("Transfer")
        CHARGE = "charge", _("Charge")
        CHARGEBACK = "chargeback", _("Chargeback")
        REVERSAL = "reversal", _("Reversal")
        VERIFICATION = "verification", _("Verification")
        OTHER = "other", _("Other")

    class Environment(models.TextChoices):
        TEST = "test", _("Test")
        LIVE = "live", _("Live")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    # ------------------------------------------------------------------
    # Transaction identity
    # ------------------------------------------------------------------

    reference = models.CharField(
        max_length=150,
        unique=True,
        db_index=True,
        help_text=_("Unique platform-generated transaction reference."),
    )

    external_transaction_id = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        help_text=_("Transaction identifier assigned by the payment provider."),
    )

    idempotency_key = models.CharField(
        max_length=255,
        blank=True,
        help_text=_(
            "Optional key used to prevent duplicate transaction processing."
        ),
    )

    # ------------------------------------------------------------------
    # Provider relationships
    # ------------------------------------------------------------------

    provider = models.ForeignKey(
        "core_provider.PaymentProvider",
        on_delete=models.PROTECT,
        related_name="transactions",
        help_text=_("Payment provider responsible for processing the transaction."),
    )

    provider_account = models.ForeignKey(
        "payment_providers.PaymentProviderAccount",
        on_delete=models.PROTECT,
        related_name="transactions",
        null=True,
        blank=True,
        help_text=_(
            "Provider account used to process the transaction, when applicable."
        ),
    )

    status = models.ForeignKey(
        "payment_providers.PaymentProviderTransactionStatus",
        on_delete=models.PROTECT,
        related_name="transactions",
        help_text=_("Current lifecycle status of the transaction."),
    )

    # ------------------------------------------------------------------
    # Transaction classification
    # ------------------------------------------------------------------

    transaction_type = models.CharField(
        max_length=30,
        choices=TransactionType.choices,
        default=TransactionType.PAYMENT,
        db_index=True,
        help_text=_("Type of financial operation represented by this transaction."),
    )

    environment = models.CharField(
        max_length=20,
        choices=Environment.choices,
        default=Environment.TEST,
        db_index=True,
        help_text=_("Provider environment in which the transaction was processed."),
    )

    # ------------------------------------------------------------------
    # Financial information
    # ------------------------------------------------------------------

    amount = models.DecimalField(
        max_digits=20,
        decimal_places=6,
        validators=[MinValueValidator(Decimal("0.000001"))],
        help_text=_("Transaction amount in the specified currency."),
    )

    currency = models.CharField(
        max_length=3,
        db_index=True,
        help_text=_("Three-letter ISO 4217 transaction currency code."),
    )

    exchange_rate = models.DecimalField(
        max_digits=20,
        decimal_places=10,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.0000000001"))],
        help_text=_(
            "Optional exchange rate applied when converting the transaction "
            "amount into another currency."
        ),
    )

    settlement_amount = models.DecimalField(
        max_digits=20,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0"))],
        help_text=_("Optional amount settled by the payment provider."),
    )

    settlement_currency = models.CharField(
        max_length=3,
        blank=True,
        help_text=_("Currency in which the provider settled the transaction."),
    )

    # ------------------------------------------------------------------
    # Transaction references and descriptions
    # ------------------------------------------------------------------

    customer_reference = models.CharField(
        max_length=150,
        blank=True,
        db_index=True,
        help_text=_("Optional customer or initiating-system reference."),
    )

    description = models.TextField(
        blank=True,
        help_text=_("Human-readable description of the transaction."),
    )

    payment_method = models.CharField(
        max_length=100,
        blank=True,
        help_text=_("Payment method used for the transaction, when known."),
    )

    # ------------------------------------------------------------------
    # Processing lifecycle
    # ------------------------------------------------------------------

    initiated_at = models.DateTimeField(
        default=timezone.now,
        db_index=True,
        help_text=_("Date and time the transaction was initiated."),
    )

    processing_started_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("Date and time transaction processing began."),
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Date and time the transaction completed successfully."),
    )

    failed_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text=_("Date and time the transaction failed."),
    )

    cancelled_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("Date and time the transaction was cancelled."),
    )

    expired_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("Date and time the transaction expired."),
    )

    # ------------------------------------------------------------------
    # Failure information
    # ------------------------------------------------------------------

    failure_code = models.CharField(
        max_length=100,
        blank=True,
        help_text=_("Provider or platform error code associated with a failure."),
    )

    failure_message = models.TextField(
        blank=True,
        help_text=_("Description of the transaction failure, when applicable."),
    )

    # ------------------------------------------------------------------
    # Provider response information
    # ------------------------------------------------------------------

    provider_response_code = models.CharField(
        max_length=100,
        blank=True,
        help_text=_("Response code returned by the payment provider."),
    )

    provider_response_message = models.TextField(
        blank=True,
        help_text=_("Non-sensitive response message returned by the provider."),
    )

    # ------------------------------------------------------------------
    # Extensible metadata
    # ------------------------------------------------------------------

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Additional non-sensitive transaction information. "
            "Do not store credentials, access tokens, card security codes, "
            "or other payment secrets in this field."
        ),
    )

    # ------------------------------------------------------------------
    # Audit information
    # ------------------------------------------------------------------

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        app_label = "payment_providers"
        db_table = "payment_provider_transactions"
        verbose_name = _("Payment Provider Transaction")
        verbose_name_plural = _("Payment Provider Transactions")
        ordering = ("-created_at",)
        indexes = [
            models.Index(
                fields=["provider", "created_at"],
                name="pp_tx_provider_created_idx",
            ),
            models.Index(
                fields=["provider_account", "created_at"],
                name="pp_tx_account_created_idx",
            ),
            models.Index(
                fields=["status", "created_at"],
                name="pp_tx_status_created_idx",
            ),
            models.Index(
                fields=["transaction_type", "created_at"],
                name="pp_tx_type_created_idx",
            ),
            models.Index(
                fields=["environment", "created_at"],
                name="pp_tx_env_created_idx",
            ),
            models.Index(
                fields=["currency", "created_at"],
                name="pp_tx_currency_created_idx",
            ),
            models.Index(
                fields=["customer_reference"],
                name="pp_tx_customer_ref_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=0),
                name="pp_tx_amount_positive",
            ),
            models.CheckConstraint(
                condition=(
                    Q(exchange_rate__isnull=True)
                    | Q(exchange_rate__gt=0)
                ),
                name="pp_tx_exchange_rate_positive",
            ),
            models.CheckConstraint(
                condition=(
                    Q(settlement_amount__isnull=True)
                    | Q(settlement_amount__gte=0)
                ),
                name="pp_tx_settlement_amount_valid",
            ),
            models.UniqueConstraint(
                fields=["provider", "external_transaction_id"],
                condition=~Q(external_transaction_id=""),
                name="uniq_pp_tx_provider_external_id",
            ),
            models.UniqueConstraint(
                fields=["provider_account", "idempotency_key"],
                condition=(
                    Q(provider_account__isnull=False)
                    & ~Q(idempotency_key="")
                ),
                name="uniq_pp_tx_account_idempotency",
            ),
        ]

    def __str__(self):
        return f"{self.reference} - {self.amount} {self.currency}"

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    def clean(self):
        """
        Validate transaction identity, provider relationships, financial
        information, and lifecycle timestamps.
        """
        super().clean()

        errors = {}

        if self.reference:
            self.reference = self.reference.strip()

            if not self.reference:
                errors["reference"] = _(
                    "Transaction reference cannot contain only whitespace."
                )

        if self.external_transaction_id:
            self.external_transaction_id = self.external_transaction_id.strip()

        if self.idempotency_key:
            self.idempotency_key = self.idempotency_key.strip()

        if self.currency:
            self.currency = self.currency.strip().upper()

            if len(self.currency) != 3 or not self.currency.isalpha():
                errors["currency"] = _(
                    "Currency must be a three-letter alphabetic ISO 4217 code."
                )

        if self.settlement_currency:
            self.settlement_currency = self.settlement_currency.strip().upper()

            if (
                len(self.settlement_currency) != 3
                or not self.settlement_currency.isalpha()
            ):
                errors["settlement_currency"] = _(
                    "Settlement currency must be a three-letter alphabetic code."
                )

        if self.payment_method:
            self.payment_method = self.payment_method.strip()

        if self.customer_reference:
            self.customer_reference = self.customer_reference.strip()

        if self.failure_code:
            self.failure_code = self.failure_code.strip()

        if self.failure_message:
            self.failure_message = self.failure_message.strip()

        if self.provider_response_code:
            self.provider_response_code = self.provider_response_code.strip()

        if self.provider_response_message:
            self.provider_response_message = (
                self.provider_response_message.strip()
            )

        if self.description:
            self.description = self.description.strip()

        if self.metadata is None or not isinstance(self.metadata, dict):
            errors["metadata"] = _("Transaction metadata must be a JSON object.")

        if self.initiated_at and self.processing_started_at:
            if self.processing_started_at < self.initiated_at:
                errors["processing_started_at"] = _(
                    "Processing cannot start before the transaction is initiated."
                )

        if self.initiated_at and self.completed_at:
            if self.completed_at < self.initiated_at:
                errors["completed_at"] = _(
                    "Completion cannot occur before transaction initiation."
                )

        if self.initiated_at and self.failed_at:
            if self.failed_at < self.initiated_at:
                errors["failed_at"] = _(
                    "Failure cannot occur before transaction initiation."
                )

        if self.initiated_at and self.cancelled_at:
            if self.cancelled_at < self.initiated_at:
                errors["cancelled_at"] = _(
                    "Cancellation cannot occur before transaction initiation."
                )

        if self.initiated_at and self.expired_at:
            if self.expired_at < self.initiated_at:
                errors["expired_at"] = _(
                    "Expiration cannot occur before transaction initiation."
                )

        terminal_timestamps = [
            ("completed_at", self.completed_at),
            ("failed_at", self.failed_at),
            ("cancelled_at", self.cancelled_at),
            ("expired_at", self.expired_at),
        ]

        populated_terminal_timestamps = [
            field_name
            for field_name, timestamp in terminal_timestamps
            if timestamp is not None
        ]

        if len(populated_terminal_timestamps) > 1:
            errors["completed_at"] = _(
                "A transaction cannot have multiple terminal lifecycle timestamps."
            )

        if self.failed_at:
            if not self.failure_code and not self.failure_message:
                errors["failure_message"] = _(
                    "A failed transaction must include a failure code or message."
                )

        if self.provider_id:
            provider = self.provider

            if not provider.is_active:
                errors["provider"] = _(
                    "The selected payment provider is inactive."
                )

            if self.environment == self.Environment.TEST:
                if not provider.is_test_mode_supported:
                    errors["environment"] = _(
                        "The selected payment provider does not support test mode."
                    )

            if self.environment == self.Environment.LIVE:
                if not provider.is_live_mode_supported:
                    errors["environment"] = _(
                        "The selected payment provider does not support live mode."
                    )

        if self.provider_account_id:
            account = self.provider_account

            if self.provider_id and account.payment_provider_id != self.provider_id:
                errors["provider_account"] = _(
                    "The provider account must belong to the selected payment provider."
                )

            if account.environment != self.environment:
                errors["environment"] = _(
                    "The transaction environment must match the provider account environment."
                )

            if not account.is_active:
                errors["provider_account"] = _(
                    "The selected provider account is inactive."
                )

            if account.status != account.Status.ACTIVE:
                errors["provider_account"] = _(
                    "The selected provider account must have active status."
                )

        if self.status_id:
            status = self.status

            if not status.is_active:
                errors["status"] = _(
                    "An inactive transaction status cannot be assigned to a transaction."
                )

            if status.provider_id and self.provider_id:
                if status.provider_id != self.provider_id:
                    errors["status"] = _(
                        "The transaction status belongs to a different payment provider."
                    )

            if status.is_success:
                if not self.completed_at:
                    errors["completed_at"] = _(
                        "A successful transaction must have a completion timestamp."
                    )

                if self.failed_at or self.cancelled_at or self.expired_at:
                    errors["status"] = _(
                        "A successful transaction cannot have another terminal outcome."
                    )

            if status.is_failure:
                if not self.failed_at:
                    errors["failed_at"] = _(
                        "A failed transaction must have a failure timestamp."
                    )

                if not self.failure_code and not self.failure_message:
                    errors["failure_message"] = _(
                        "A failed transaction must include failure details."
                    )

                if self.completed_at or self.cancelled_at or self.expired_at:
                    errors["status"] = _(
                        "A failed transaction cannot have another terminal outcome."
                    )

            if status.category == status.Category.CANCELLED:
                if not self.cancelled_at:
                    errors["cancelled_at"] = _(
                        "A cancelled transaction must have a cancellation timestamp."
                    )

                if self.completed_at or self.failed_at or self.expired_at:
                    errors["status"] = _(
                        "A cancelled transaction cannot have another terminal outcome."
                    )

            if status.category == status.Category.EXPIRED:
                if not self.expired_at:
                    errors["expired_at"] = _(
                        "An expired transaction must have an expiration timestamp."
                    )

                if self.completed_at or self.failed_at or self.cancelled_at:
                    errors["status"] = _(
                        "An expired transaction cannot have another terminal outcome."
                    )

            if status.is_terminal and not any(
                timestamp is not None
                for _, timestamp in terminal_timestamps
            ):
                errors["status"] = _(
                    "A terminal transaction status requires a terminal lifecycle timestamp."
                )

            if not status.is_terminal and any(
                timestamp is not None
                for _, timestamp in terminal_timestamps
            ):
                errors["status"] = _(
                    "A transaction with a non-terminal status cannot have a terminal lifecycle timestamp."
                )

        if errors:
            raise ValidationError(errors)

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def save(self, *args, **kwargs):
        """
        Normalize transaction identifiers and validate transaction data
        before persistence.
        """
        if self.reference:
            self.reference = self.reference.strip()

        if self.external_transaction_id:
            self.external_transaction_id = self.external_transaction_id.strip()

        if self.idempotency_key:
            self.idempotency_key = self.idempotency_key.strip()

        if self.currency:
            self.currency = self.currency.strip().upper()

        if self.settlement_currency:
            self.settlement_currency = self.settlement_currency.strip().upper()

        if self.customer_reference:
            self.customer_reference = self.customer_reference.strip()

        self.full_clean()
        super().save(*args, **kwargs)

    # ------------------------------------------------------------------
    # Lifecycle properties
    # ------------------------------------------------------------------

    @property
    def is_successful(self):
        return self.status.is_success

    @property
    def is_failed(self):
        return self.status.is_failure

    @property
    def is_pending(self):
        return self.status.is_pending

    @property
    def is_processing(self):
        return self.status.is_processing

    @property
    def is_terminal(self):
        return self.status.is_terminal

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
    def is_live(self):
        return self.environment == self.Environment.LIVE

    @property
    def is_test(self):
        return self.environment == self.Environment.TEST