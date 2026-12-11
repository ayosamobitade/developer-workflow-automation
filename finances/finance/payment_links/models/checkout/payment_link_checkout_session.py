import uuid
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


class PaymentLinkCheckoutSession(models.Model):
    """
    Tracks an individual customer checkout attempt for a payment link.

    A session captures the checkout state, customer-provided information,
    acceptance records, expiration, and lifecycle timestamps independently
    of the payment transaction itself.
    """

    class Status(models.TextChoices):
        CREATED = "CREATED", "Created"
        IN_PROGRESS = "IN_PROGRESS", "In progress"
        PENDING_PAYMENT = "PENDING_PAYMENT", "Pending payment"
        COMPLETED = "COMPLETED", "Completed"
        FAILED = "FAILED", "Failed"
        CANCELLED = "CANCELLED", "Cancelled"
        EXPIRED = "EXPIRED", "Expired"

    class CustomerType(models.TextChoices):
        GUEST = "GUEST", "Guest"
        REGISTERED = "REGISTERED", "Registered customer"

    class Step(models.TextChoices):
        CUSTOMER_INFORMATION = "CUSTOMER_INFORMATION", "Customer information"
        BILLING_ADDRESS = "BILLING_ADDRESS", "Billing address"
        SHIPPING_ADDRESS = "SHIPPING_ADDRESS", "Shipping address"
        REVIEW = "REVIEW", "Review"
        PAYMENT = "PAYMENT", "Payment"
        COMPLETED = "COMPLETED", "Completed"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    checkout = models.ForeignKey(
        "payment_links.PaymentLinkCheckout",
        on_delete=models.CASCADE,
        related_name="sessions",
    )

    organization_id = models.UUIDField(
        db_index=True,
    )

    context_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
    )

    customer_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
    )

    customer_type = models.CharField(
        max_length=12,
        choices=CustomerType.choices,
        default=CustomerType.GUEST,
        db_index=True,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.CREATED,
        db_index=True,
    )

    current_step = models.CharField(
        max_length=24,
        choices=Step.choices,
        default=Step.CUSTOMER_INFORMATION,
    )

    session_key = models.CharField(
        max_length=128,
        unique=True,
        db_index=True,
    )

    idempotency_key = models.CharField(
        max_length=128,
        blank=True,
        default="",
    )

    customer_email = models.EmailField(
        max_length=254,
        blank=True,
        default="",
        db_index=True,
    )

    customer_name = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    customer_phone = models.CharField(
        max_length=32,
        blank=True,
        default="",
    )

    customer_note = models.TextField(
        blank=True,
        default="",
    )

    customer_information = models.JSONField(
        default=dict,
        blank=True,
    )

    billing_address = models.JSONField(
        default=dict,
        blank=True,
    )

    shipping_address = models.JSONField(
        default=dict,
        blank=True,
    )

    form_data = models.JSONField(
        default=dict,
        blank=True,
    )

    acceptance_records = models.JSONField(
        default=dict,
        blank=True,
    )

    terms_accepted_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    privacy_policy_accepted_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    amount = models.DecimalField(
        max_digits=20,
        decimal_places=4,
        null=True,
        blank=True,
    )

    currency = models.CharField(
        max_length=3,
        blank=True,
        default="",
    )

    payment_reference = models.CharField(
        max_length=160,
        blank=True,
        default="",
        db_index=True,
    )

    payment_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
    )

    failure_code = models.CharField(
        max_length=100,
        blank=True,
        default="",
    )

    failure_message = models.TextField(
        blank=True,
        default="",
    )

    expires_at = models.DateTimeField(
        db_index=True,
    )

    started_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    cancelled_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    last_activity_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "finance_payment_link_checkout_sessions"
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["organization_id", "status"],
                name="plcs_org_status_idx",
            ),
            models.Index(
                fields=["organization_id", "context_id", "status"],
                name="plcs_org_ctx_status_idx",
            ),
            models.Index(
                fields=["checkout", "status"],
                name="plcs_checkout_status_idx",
            ),
            models.Index(
                fields=["organization_id", "customer_id", "created_at"],
                name="plcs_org_customer_idx",
            ),
            models.Index(
                fields=["status", "expires_at"],
                name="plcs_status_expires_idx",
            ),
            models.Index(
                fields=["organization_id", "created_at"],
                name="plcs_org_created_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__isnull=True) | Q(amount__gte=0),
                name="plcs_amount_non_negative",
            ),
            models.CheckConstraint(
                condition=(
                    Q(customer_type="GUEST", customer_id__isnull=True)
                    | Q(
                        customer_type="REGISTERED",
                        customer_id__isnull=False,
                    )
                ),
                name="plcs_customer_type_identity",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="COMPLETED", completed_at__isnull=False)
                    | ~Q(status="COMPLETED")
                ),
                name="plcs_completed_timestamp",
            ),
        ]

    def __str__(self):
        return f"Checkout session {self.pk} ({self.status})"

    def clean(self):
        super().clean()

        errors = {}

        if not self.checkout_id:
            errors["checkout"] = "A payment link checkout is required."
        else:
            checkout = self.checkout

            if self.organization_id and (
                self.organization_id != checkout.organization_id
            ):
                errors["organization_id"] = (
                    "The organization must match the associated checkout."
                )

            if self.context_id != checkout.context_id:
                errors["context_id"] = (
                    "The context must match the associated checkout."
                )

        if self.status not in self.Status.values:
            errors["status"] = "Select a valid checkout session status."

        if self.customer_type not in self.CustomerType.values:
            errors["customer_type"] = "Select a valid customer type."

        if self.current_step not in self.Step.values:
            errors["current_step"] = "Select a valid checkout session step."

        for field_name in (
            "customer_information",
            "billing_address",
            "shipping_address",
            "form_data",
            "acceptance_records",
            "metadata",
        ):
            if not isinstance(getattr(self, field_name), dict):
                errors[field_name] = "This value must be a valid JSON object."

        if self.customer_type == self.CustomerType.GUEST and self.customer_id:
            errors["customer_id"] = (
                "Guest checkout sessions cannot have a registered customer ID."
            )

        if (
            self.customer_type == self.CustomerType.REGISTERED
            and not self.customer_id
        ):
            errors["customer_id"] = (
                "A registered customer ID is required for this customer type."
            )

        if self.amount is not None and self.amount < 0:
            errors["amount"] = "The checkout amount cannot be negative."

        if self.currency and (
            len(self.currency) != 3 or not self.currency.isalpha()
        ):
            errors["currency"] = (
                "Currency must be a three-character alphabetic code."
            )

        if self.expires_at and self.created_at:
            if self.expires_at <= self.created_at:
                errors["expires_at"] = (
                    "Session expiration must be later than its creation time."
                )

        if self.started_at and self.completed_at:
            if self.completed_at < self.started_at:
                errors["completed_at"] = (
                    "Completion time cannot be earlier than the start time."
                )

        if self.status == self.Status.COMPLETED and not self.completed_at:
            errors["completed_at"] = (
                "A completion timestamp is required for completed sessions."
            )

        if self.status == self.Status.CANCELLED and not self.cancelled_at:
            errors["cancelled_at"] = (
                "A cancellation timestamp is required for cancelled sessions."
            )

        if self.terms_accepted_at and not self.acceptance_records.get(
            "terms", {}
        ).get("accepted", False):
            errors["terms_accepted_at"] = (
                "Terms acceptance timestamp requires a matching acceptance record."
            )

        if self.privacy_policy_accepted_at and not self.acceptance_records.get(
            "privacy_policy", {}
        ).get("accepted", False):
            errors["privacy_policy_accepted_at"] = (
                "Privacy acceptance timestamp requires a matching acceptance record."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.checkout_id:
            self.organization_id = self.checkout.organization_id
            self.context_id = self.checkout.context_id

        for field_name in (
            "customer_information",
            "billing_address",
            "shipping_address",
            "form_data",
            "acceptance_records",
            "metadata",
        ):
            if getattr(self, field_name) is None:
                setattr(self, field_name, {})

        super().save(*args, **kwargs)

    @property
    def is_terminal(self):
        return self.status in {
            self.Status.COMPLETED,
            self.Status.FAILED,
            self.Status.CANCELLED,
            self.Status.EXPIRED,
        }

    @property
    def is_open(self):
        return self.status in {
            self.Status.CREATED,
            self.Status.IN_PROGRESS,
            self.Status.PENDING_PAYMENT,
        }

    @property
    def is_expired(self):
        return (
            self.status == self.Status.EXPIRED
            or (
                self.is_open
                and self.expires_at is not None
                and self.expires_at <= timezone.now()
            )
        )

    @property
    def is_completed(self):
        return self.status == self.Status.COMPLETED

    @property
    def is_guest(self):
        return self.customer_type == self.CustomerType.GUEST

    @property
    def is_registered_customer(self):
        return self.customer_type == self.CustomerType.REGISTERED

    @property
    def remaining_time(self):
        if not self.is_open or not self.expires_at:
            return timedelta(0)

        remaining = self.expires_at - timezone.now()
        return max(remaining, timedelta(0))

    def can_continue(self):
        if not self.is_open:
            return False

        if self.is_expired:
            return False

        return self.checkout.is_available()

    def can_accept_payment(self):
        return (
            self.status == self.Status.PENDING_PAYMENT
            and not self.is_expired
            and self.checkout.is_available()
        )

    def mark_started(self):
        if self.status != self.Status.CREATED:
            raise ValidationError(
                {"status": "Only newly created sessions can be started."}
            )

        now = timezone.now()
        self.status = self.Status.IN_PROGRESS
        self.started_at = now
        self.last_activity_at = now

    def mark_pending_payment(self):
        if self.status not in {
            self.Status.CREATED,
            self.Status.IN_PROGRESS,
        }:
            raise ValidationError(
                {
                    "status": (
                        "Only active checkout sessions can become pending payment."
                    )
                }
            )

        if self.is_expired:
            raise ValidationError(
                {"status": "An expired checkout session cannot accept payment."}
            )

        self.status = self.Status.PENDING_PAYMENT
        self.last_activity_at = timezone.now()

    def mark_completed(self):
        if self.status != self.Status.PENDING_PAYMENT:
            raise ValidationError(
                {
                    "status": (
                        "Only sessions pending payment can be completed."
                    )
                }
            )

        now = timezone.now()
        self.status = self.Status.COMPLETED
        self.completed_at = now
        self.current_step = self.Step.COMPLETED
        self.last_activity_at = now

    def mark_failed(self, *, failure_code="", failure_message=""):
        if self.is_terminal:
            raise ValidationError(
                {"status": "A terminal checkout session cannot be failed again."}
            )

        self.status = self.Status.FAILED
        self.failure_code = failure_code
        self.failure_message = failure_message
        self.last_activity_at = timezone.now()

    def mark_cancelled(self):
        if self.is_terminal:
            raise ValidationError(
                {"status": "A terminal checkout session cannot be cancelled."}
            )

        now = timezone.now()
        self.status = self.Status.CANCELLED
        self.cancelled_at = now
        self.last_activity_at = now

    def mark_expired(self):
        if not self.is_open:
            raise ValidationError(
                {"status": "Only open checkout sessions can expire."}
            )

        if self.expires_at > timezone.now():
            raise ValidationError(
                {"expires_at": "The checkout session has not expired yet."}
            )

        self.status = self.Status.EXPIRED
        self.last_activity_at = timezone.now()

    def record_activity(self):
        if not self.is_open:
            raise ValidationError(
                {"status": "Activity cannot be recorded on a closed session."}
            )

        if self.is_expired:
            raise ValidationError(
                {"status": "Activity cannot be recorded on an expired session."}
            )

        self.last_activity_at = timezone.now()

    def record_terms_acceptance(self, *, accepted):
        if not isinstance(accepted, bool):
            raise ValidationError(
                {"accepted": "A boolean acceptance value is required."}
            )

        now = timezone.now()
        self.acceptance_records = dict(self.acceptance_records or {})
        self.acceptance_records["terms"] = {
            "accepted": accepted,
            "accepted_at": now.isoformat() if accepted else None,
        }
        self.terms_accepted_at = now if accepted else None
        self.last_activity_at = now

    def record_privacy_policy_acceptance(self, *, accepted):
        if not isinstance(accepted, bool):
            raise ValidationError(
                {"accepted": "A boolean acceptance value is required."}
            )

        now = timezone.now()
        self.acceptance_records = dict(self.acceptance_records or {})
        self.acceptance_records["privacy_policy"] = {
            "accepted": accepted,
            "accepted_at": now.isoformat() if accepted else None,
        }
        self.privacy_policy_accepted_at = now if accepted else None
        self.last_activity_at = now

    def get_customer_data(self):
        return {
            "id": str(self.customer_id) if self.customer_id else None,
            "type": self.customer_type,
            "name": self.customer_name,
            "email": self.customer_email,
            "phone": self.customer_phone,
            "note": self.customer_note,
            "information": dict(self.customer_information or {}),
            "billing_address": dict(self.billing_address or {}),
            "shipping_address": dict(self.shipping_address or {}),
        }

    def get_acceptance_summary(self):
        return {
            "terms": {
                "accepted": bool(self.terms_accepted_at),
                "accepted_at": self.terms_accepted_at,
            },
            "privacy_policy": {
                "accepted": bool(self.privacy_policy_accepted_at),
                "accepted_at": self.privacy_policy_accepted_at,
            },
        }

    def get_session_summary(self):
        return {
            "id": str(self.pk),
            "checkout_id": str(self.checkout_id),
            "status": self.status,
            "current_step": self.current_step,
            "customer_type": self.customer_type,
            "customer_email": self.customer_email,
            "customer_name": self.customer_name,
            "amount": str(self.amount) if self.amount is not None else None,
            "currency": self.currency,
            "payment_reference": self.payment_reference,
            "expires_at": self.expires_at,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "completed_at": self.completed_at,
        }