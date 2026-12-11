import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


class PaymentMandate(models.Model):
    """
    Represents an authorization agreement allowing a payment method to be
    charged under defined conditions.

    A mandate records the scope, limits, validity period, and lifecycle of
    recurring or otherwise authorized payment operations. Evidence of
    customer consent and provider-specific mandate references may be stored
    as non-sensitive metadata or managed by their dedicated records.

    Do not store card numbers, CVVs, PINs, passwords, bank credentials,
    authentication secrets, or other sensitive payment credentials here.
    """

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACTIVE = "ACTIVE", "Active"
        SUSPENDED = "SUSPENDED", "Suspended"
        REVOKED = "REVOKED", "Revoked"
        EXPIRED = "EXPIRED", "Expired"
        FAILED = "FAILED", "Failed"

    class MandateType(models.TextChoices):
        RECURRING = "RECURRING", "Recurring"
        ONE_TIME = "ONE_TIME", "One Time"
        VARIABLE = "VARIABLE", "Variable"
        ON_DEMAND = "ON_DEMAND", "On Demand"
        OTHER = "OTHER", "Other"

    class Frequency(models.TextChoices):
        DAILY = "DAILY", "Daily"
        WEEKLY = "WEEKLY", "Weekly"
        BIWEEKLY = "BIWEEKLY", "Every Two Weeks"
        MONTHLY = "MONTHLY", "Monthly"
        BIMONTHLY = "BIMONTHLY", "Every Two Months"
        QUARTERLY = "QUARTERLY", "Quarterly"
        SEMIANNUALLY = "SEMIANNUALLY", "Every Six Months"
        ANNUALLY = "ANNUALLY", "Annually"
        ON_DEMAND = "ON_DEMAND", "On Demand"
        ONE_TIME = "ONE_TIME", "One Time"
        OTHER = "OTHER", "Other"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_method = models.ForeignKey(
        "core_payment_method.PaymentMethod",
        on_delete=models.PROTECT,
        related_name="mandates",
        help_text="Payment method covered by this mandate.",
    )

    reference = models.CharField(
        max_length=150,
        unique=True,
        help_text="Unique application reference identifying this mandate.",
    )

    external_reference = models.CharField(
        max_length=255,
        blank=True,
        help_text=(
            "Mandate reference assigned by an external payment provider, "
            "when applicable."
        ),
    )

    mandate_type = models.CharField(
        max_length=20,
        choices=MandateType.choices,
        default=MandateType.RECURRING,
        db_index=True,
    )

    status = models.CharField(
        max_length=15,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )

    frequency = models.CharField(
        max_length=15,
        choices=Frequency.choices,
        default=Frequency.MONTHLY,
        db_index=True,
    )

    currency = models.CharField(
        max_length=3,
        help_text="ISO 4217 currency code for the mandate's amount limits.",
    )

    amount = models.DecimalField(
        max_digits=20,
        decimal_places=6,
        null=True,
        blank=True,
        help_text=(
            "Fixed authorized amount per payment. Leave blank when the "
            "mandate permits variable amounts."
        ),
    )

    minimum_amount = models.DecimalField(
        max_digits=20,
        decimal_places=6,
        null=True,
        blank=True,
        help_text="Minimum permitted amount for an individual payment.",
    )

    maximum_amount = models.DecimalField(
        max_digits=20,
        decimal_places=6,
        null=True,
        blank=True,
        help_text="Maximum permitted amount for an individual payment.",
    )

    maximum_total_amount = models.DecimalField(
        max_digits=20,
        decimal_places=6,
        null=True,
        blank=True,
        help_text="Maximum cumulative amount permitted under this mandate.",
    )

    starts_at = models.DateTimeField(
        default=timezone.now,
        db_index=True,
    )

    ends_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
    )

    activated_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    suspended_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    revoked_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    expired_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    failed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    last_used_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    usage_count = models.PositiveIntegerField(
        default=0,
        help_text="Number of payment operations performed under this mandate.",
    )

    maximum_usage_count = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Maximum number of payment operations allowed.",
    )

    description = models.TextField(
        blank=True,
    )

    terms_and_conditions = models.TextField(
        blank=True,
        help_text="Terms presented to the customer when the mandate was created.",
    )

    consent_reference = models.CharField(
        max_length=255,
        blank=True,
        help_text=(
            "Reference to separately stored evidence of customer consent. "
            "Do not store authentication secrets or sensitive credentials."
        ),
    )

    failure_reason = models.TextField(
        blank=True,
    )

    revocation_reason = models.TextField(
        blank=True,
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Non-sensitive application or provider metadata. Do not store "
            "payment credentials, authentication secrets, or sensitive "
            "personal data."
        ),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_mandates"
        verbose_name = "Payment Mandate"
        verbose_name_plural = "Payment Mandates"
        ordering = ("-created_at",)
        indexes = [
            models.Index(
                fields=["payment_method", "status"],
                name="pmand_method_status_idx",
            ),
            models.Index(
                fields=["status", "starts_at"],
                name="pmand_status_starts_idx",
            ),
            models.Index(
                fields=["status", "ends_at"],
                name="pmand_status_ends_idx",
            ),
            models.Index(
                fields=["mandate_type", "frequency"],
                name="pmand_type_freq_idx",
            ),
            models.Index(
                fields=["external_reference"],
                name="pmand_external_ref_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__isnull=True) | Q(amount__gt=0),
                name="pmand_amount_positive",
            ),
            models.CheckConstraint(
                condition=(
                    Q(minimum_amount__isnull=True)
                    | Q(minimum_amount__gt=0)
                ),
                name="pmand_min_amount_positive",
            ),
            models.CheckConstraint(
                condition=(
                    Q(maximum_amount__isnull=True)
                    | Q(maximum_amount__gt=0)
                ),
                name="pmand_max_amount_positive",
            ),
            models.CheckConstraint(
                condition=(
                    Q(maximum_total_amount__isnull=True)
                    | Q(maximum_total_amount__gt=0)
                ),
                name="pmand_total_amount_positive",
            ),
            models.CheckConstraint(
                condition=(
                    Q(minimum_amount__isnull=True)
                    | Q(maximum_amount__isnull=True)
                    | Q(minimum_amount__lte=models.F("maximum_amount"))
                ),
                name="pmand_amount_range_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(ends_at__isnull=True)
                    | Q(ends_at__gt=models.F("starts_at"))
                ),
                name="pmand_valid_date_range",
            ),
            models.CheckConstraint(
                condition=(
                    Q(maximum_usage_count__isnull=True)
                    | Q(usage_count__lte=models.F("maximum_usage_count"))
                ),
                name="pmand_usage_within_limit",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="ACTIVE", activated_at__isnull=False)
                    | ~Q(status="ACTIVE")
                ),
                name="pmand_active_has_activation",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="REVOKED", revoked_at__isnull=False)
                    | ~Q(status="REVOKED")
                ),
                name="pmand_revoked_has_timestamp",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="EXPIRED", expired_at__isnull=False)
                    | ~Q(status="EXPIRED")
                ),
                name="pmand_expired_has_timestamp",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="FAILED", failed_at__isnull=False)
                    | ~Q(status="FAILED")
                ),
                name="pmand_failed_has_timestamp",
            ),
        ]

    def clean(self):
        super().clean()

        self.reference = (self.reference or "").strip()
        self.external_reference = (self.external_reference or "").strip()
        self.currency = (self.currency or "").strip().upper()
        self.consent_reference = (self.consent_reference or "").strip()
        self.description = (self.description or "").strip()
        self.terms_and_conditions = (
            self.terms_and_conditions or ""
        ).strip()
        self.failure_reason = (self.failure_reason or "").strip()
        self.revocation_reason = (self.revocation_reason or "").strip()

        if not isinstance(self.metadata, dict):
            raise ValidationError(
                {"metadata": "Metadata must be a JSON object."}
            )

        if self.reference and len(self.reference) > 150:
            raise ValidationError(
                {"reference": "Reference cannot exceed 150 characters."}
            )

        if len(self.currency) != 3 or not self.currency.isalpha():
            raise ValidationError(
                {"currency": "Currency must be a valid three-letter code."}
            )

        if self.amount is not None and self.amount <= 0:
            raise ValidationError(
                {"amount": "Amount must be greater than zero."}
            )

        if self.minimum_amount is not None and self.minimum_amount <= 0:
            raise ValidationError(
                {"minimum_amount": "Minimum amount must be greater than zero."}
            )

        if self.maximum_amount is not None and self.maximum_amount <= 0:
            raise ValidationError(
                {"maximum_amount": "Maximum amount must be greater than zero."}
            )

        if (
            self.maximum_total_amount is not None
            and self.maximum_total_amount <= 0
        ):
            raise ValidationError(
                {
                    "maximum_total_amount": (
                        "Maximum total amount must be greater than zero."
                    )
                }
            )

        if (
            self.minimum_amount is not None
            and self.maximum_amount is not None
            and self.minimum_amount > self.maximum_amount
        ):
            raise ValidationError(
                {
                    "minimum_amount": (
                        "Minimum amount cannot exceed maximum amount."
                    )
                }
            )

        if self.amount is not None:
            if (
                self.minimum_amount is not None
                and self.amount < self.minimum_amount
            ):
                raise ValidationError(
                    {
                        "amount": (
                            "Fixed amount cannot be below the minimum amount."
                        )
                    }
                )

            if (
                self.maximum_amount is not None
                and self.amount > self.maximum_amount
            ):
                raise ValidationError(
                    {
                        "amount": (
                            "Fixed amount cannot exceed the maximum amount."
                        )
                    }
                )

        if self.starts_at and self.ends_at and self.ends_at <= self.starts_at:
            raise ValidationError(
                {"ends_at": "End date must be later than the start date."}
            )

        if self.usage_count < 0:
            raise ValidationError(
                {"usage_count": "Usage count cannot be negative."}
            )

        if (
            self.maximum_usage_count is not None
            and self.usage_count > self.maximum_usage_count
        ):
            raise ValidationError(
                {
                    "maximum_usage_count": (
                        "Usage count cannot exceed the maximum usage count."
                    )
                }
            )

        if self.mandate_type == self.MandateType.ONE_TIME:
            if self.frequency != self.Frequency.ONE_TIME:
                raise ValidationError(
                    {
                        "frequency": (
                            "A one-time mandate must use ONE_TIME frequency."
                        )
                    }
                )

            if self.maximum_usage_count is not None and self.maximum_usage_count > 1:
                raise ValidationError(
                    {
                        "maximum_usage_count": (
                            "A one-time mandate cannot allow more than one use."
                        )
                    }
                )

        if self.frequency == self.Frequency.ONE_TIME:
            if self.mandate_type != self.MandateType.ONE_TIME:
                raise ValidationError(
                    {
                        "mandate_type": (
                            "ONE_TIME frequency requires a ONE_TIME mandate type."
                        )
                    }
                )

        if self.mandate_type == self.MandateType.VARIABLE:
            if self.amount is not None:
                raise ValidationError(
                    {
                        "amount": (
                            "Variable mandates must not define a fixed amount."
                        )
                    }
                )

        if self.mandate_type == self.MandateType.RECURRING:
            if self.frequency in (
                self.Frequency.ONE_TIME,
                self.Frequency.ON_DEMAND,
            ):
                raise ValidationError(
                    {
                        "frequency": (
                            "Recurring mandates require a recurring frequency."
                        )
                    }
                )

        if self.status == self.Status.ACTIVE:
            if not self.activated_at:
                raise ValidationError(
                    {
                        "activated_at": (
                            "An active mandate must have an activation timestamp."
                        )
                    }
                )

            if self.revoked_at or self.expired_at or self.failed_at:
                raise ValidationError(
                    {
                        "status": (
                            "An active mandate cannot have a revoked, expired, "
                            "or failed timestamp."
                        )
                    }
                )

        if self.status == self.Status.SUSPENDED:
            if not self.suspended_at:
                raise ValidationError(
                    {
                        "suspended_at": (
                            "A suspended mandate must have a suspension timestamp."
                        )
                    }
                )

        if self.status == self.Status.REVOKED:
            if not self.revoked_at:
                raise ValidationError(
                    {
                        "revoked_at": (
                            "A revoked mandate must have a revocation timestamp."
                        )
                    }
                )

            if not self.revocation_reason:
                raise ValidationError(
                    {
                        "revocation_reason": (
                            "A revocation reason is required for a revoked mandate."
                        )
                    }
                )

        if self.status == self.Status.EXPIRED:
            if not self.expired_at:
                raise ValidationError(
                    {
                        "expired_at": (
                            "An expired mandate must have an expiration timestamp."
                        )
                    }
                )

        if self.status == self.Status.FAILED:
            if not self.failed_at:
                raise ValidationError(
                    {
                        "failed_at": (
                            "A failed mandate must have a failure timestamp."
                        )
                    }
                )

            if not self.failure_reason:
                raise ValidationError(
                    {
                        "failure_reason": (
                            "A failure reason is required for a failed mandate."
                        )
                    }
                )

        if self.payment_method_id:
            if not self.payment_method.is_reusable:
                if self.mandate_type != self.MandateType.ONE_TIME:
                    raise ValidationError(
                        {
                            "payment_method": (
                                "A non-reusable payment method can only be "
                                "associated with a one-time mandate."
                            )
                        }
                    )

            if self.status == self.Status.ACTIVE:
                if not self.payment_method.is_available:
                    raise ValidationError(
                        {
                            "payment_method": (
                                "An active mandate requires an available "
                                "payment method."
                            )
                        }
                    )

                if not self.payment_method.supports_reuse():
                    if self.mandate_type != self.MandateType.ONE_TIME:
                        raise ValidationError(
                            {
                                "payment_method": (
                                    "The payment method does not support "
                                    "reusable mandates."
                                )
                            }
                        )

    def save(self, *args, **kwargs):
        self.reference = (self.reference or "").strip()
        self.external_reference = (self.external_reference or "").strip()
        self.currency = (self.currency or "").strip().upper()
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_active(self):
        """Indicates whether the mandate is currently active and usable."""
        now = timezone.now()

        return (
            self.status == self.Status.ACTIVE
            and self.activated_at is not None
            and self.starts_at <= now
            and (self.ends_at is None or self.ends_at > now)
            and self.payment_method.is_available
        )

    @property
    def is_terminal(self):
        """Indicates whether the mandate has reached a terminal state."""
        return self.status in (
            self.Status.REVOKED,
            self.Status.EXPIRED,
            self.Status.FAILED,
        )

    @property
    def is_expired(self):
        """Indicates whether the mandate has expired by status or date."""
        if self.status == self.Status.EXPIRED:
            return True

        return self.ends_at is not None and self.ends_at <= timezone.now()

    @property
    def remaining_usage_count(self):
        """Returns the number of permitted uses remaining, if limited."""
        if self.maximum_usage_count is None:
            return None

        return max(self.maximum_usage_count - self.usage_count, 0)

    @property
    def remaining_amount(self):
        """
        Returns the configured maximum total amount.

        Actual consumed amounts are tracked by mandate usage records.
        """
        return self.maximum_total_amount

    def can_be_used(self, amount=None):
        """
        Checks whether the mandate currently permits another payment.

        This method performs an eligibility check only. Usage limits and
        cumulative amount limits must also be enforced atomically by the
        mandate usage service when recording a payment.
        """
        if not self.is_active:
            return False

        if (
            self.maximum_usage_count is not None
            and self.usage_count >= self.maximum_usage_count
        ):
            return False

        if amount is not None:
            if amount <= 0:
                return False

            if self.amount is not None and amount != self.amount:
                return False

            if (
                self.minimum_amount is not None
                and amount < self.minimum_amount
            ):
                return False

            if (
                self.maximum_amount is not None
                and amount > self.maximum_amount
            ):
                return False

        return True

    def __str__(self):
        return f"{self.reference} ({self.get_status_display()})"