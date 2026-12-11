from __future__ import annotations

import uuid

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone


class PaymentLinkAccessLog(models.Model):
    """
    Records attempts to access a payment link.

    Access logs provide an operational record of public and authenticated
    access, including successful access, denied requests, and failed
    authentication attempts.

    The log stores organization and context identifiers independently of
    the payment link relationship so that access events can be efficiently
    filtered within an organization's scope.
    """

    class AccessType(models.TextChoices):
        VIEW = "view", "View"
        CHECKOUT = "checkout", "Checkout"
        PAYMENT = "payment", "Payment"
        REDIRECT = "redirect", "Redirect"
        API = "api", "API"
        OTHER = "other", "Other"

    class AccessMethod(models.TextChoices):
        PUBLIC = "public", "Public"
        AUTHENTICATED = "authenticated", "Authenticated"
        API = "api", "API"
        EMBEDDED = "embedded", "Embedded"
        OTHER = "other", "Other"

    class Result(models.TextChoices):
        ALLOWED = "allowed", "Allowed"
        DENIED = "denied", "Denied"
        CHALLENGED = "challenged", "Authentication Required"
        FAILED = "failed", "Failed"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_link = models.ForeignKey(
        "payment_links.PaymentLink",
        on_delete=models.CASCADE,
        related_name="access_logs",
        help_text="Payment link targeted by this access attempt.",
    )

    organization_id = models.UUIDField(
        db_index=True,
        help_text="UUID of the organization that owns the payment link.",
    )

    context_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
        help_text="UUID of the platform context associated with the access attempt.",
    )

    actor_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
        help_text="UUID of the authenticated user who initiated the access, if known.",
    )

    request_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Optional request correlation identifier.",
    )

    access_type = models.CharField(
        max_length=20,
        choices=AccessType.choices,
        default=AccessType.VIEW,
        db_index=True,
        help_text="Operation the visitor attempted to perform.",
    )

    access_method = models.CharField(
        max_length=20,
        choices=AccessMethod.choices,
        default=AccessMethod.PUBLIC,
        db_index=True,
        help_text="Channel through which the payment link was accessed.",
    )

    result = models.CharField(
        max_length=20,
        choices=Result.choices,
        default=Result.ALLOWED,
        db_index=True,
        help_text="Outcome of the access attempt.",
    )

    is_authenticated = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Whether the visitor was authenticated during the request.",
    )

    visitor_id = models.CharField(
        max_length=128,
        blank=True,
        default="",
        db_index=True,
        help_text="Optional pseudonymous visitor identifier.",
    )

    session_key = models.CharField(
        max_length=128,
        blank=True,
        default="",
        db_index=True,
        help_text="Optional application session identifier.",
    )

    ip_address = models.GenericIPAddressField(
        null=True,
        blank=True,
        help_text="IP address observed for the access attempt.",
    )

    user_agent = models.TextField(
        blank=True,
        default="",
        help_text="Browser or client user-agent string.",
    )

    referrer_url = models.URLField(
        max_length=2048,
        blank=True,
        default="",
        help_text="Referring URL, when supplied by the client.",
    )

    request_path = models.CharField(
        max_length=2048,
        blank=True,
        default="",
        help_text="Application request path associated with the access attempt.",
    )

    http_method = models.CharField(
        max_length=10,
        blank=True,
        default="",
        help_text="HTTP method used for the request.",
    )

    http_status_code = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[
            MinValueValidator(100),
            MaxValueValidator(599),
        ],
        help_text="HTTP response status code, when available.",
    )

    country_code = models.CharField(
        max_length=2,
        blank=True,
        default="",
        help_text="Two-letter country code derived from the request location.",
    )

    failure_reason = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="Non-sensitive explanation of a denied or failed access attempt.",
    )

    duration_ms = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Time taken to process the access request, in milliseconds.",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional non-sensitive access information.",
    )

    accessed_at = models.DateTimeField(
        default=timezone.now,
        db_index=True,
        help_text="Date and time when the access attempt occurred.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    class Meta:
        db_table = "finance_payment_link_access_logs"

        verbose_name = "Payment Link Access Log"
        verbose_name_plural = "Payment Link Access Logs"

        ordering = ["-accessed_at", "-created_at"]

        indexes = [
            models.Index(
                fields=["payment_link", "accessed_at"],
                name="placcess_link_time_idx",
            ),
            models.Index(
                fields=["organization_id", "accessed_at"],
                name="placcess_org_time_idx",
            ),
            models.Index(
                fields=["organization_id", "result", "accessed_at"],
                name="placcess_org_result_idx",
            ),
            models.Index(
                fields=["payment_link", "access_type", "accessed_at"],
                name="placcess_link_type_idx",
            ),
            models.Index(
                fields=["payment_link", "result", "accessed_at"],
                name="placcess_link_result_idx",
            ),
            models.Index(
                fields=["actor_id", "accessed_at"],
                name="placcess_actor_time_idx",
            ),
            models.Index(
                fields=["visitor_id", "accessed_at"],
                name="placcess_visitor_time_idx",
            ),
            models.Index(
                fields=["request_id"],
                name="placcess_request_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=Q(duration_ms__isnull=True) | Q(duration_ms__gte=0),
                name="placcess_duration_nonnegative",
            ),
            models.CheckConstraint(
                condition=(
                    Q(http_status_code__isnull=True)
                    | (
                        Q(http_status_code__gte=100)
                        & Q(http_status_code__lte=599)
                    )
                ),
                name="placcess_http_status_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(result="allowed")
                    | Q(failure_reason__gt="")
                    | Q(result__in=["denied", "challenged", "failed"])
                ),
                name="placcess_result_reason_valid",
            ),
        ]

    def __str__(self) -> str:
        return (
            f"{self.payment_link_id} - {self.access_type} - "
            f"{self.result} - {self.accessed_at.isoformat()}"
        )

    def clean(self) -> None:
        super().clean()

        errors = {}

        if self.payment_link_id and self.organization_id:
            link_organization_id = getattr(
                self.payment_link,
                "organization_id",
                None,
            )

            if (
                link_organization_id is not None
                and link_organization_id != self.organization_id
            ):
                errors["organization_id"] = (
                    "The organization must match the payment link owner."
                )

        if self.payment_link_id and self.context_id:
            link_context_id = getattr(
                self.payment_link,
                "context_id",
                None,
            )

            if (
                link_context_id is not None
                and link_context_id != self.context_id
            ):
                errors["context_id"] = (
                    "The context must match the payment link context."
                )

        if self.access_type not in self.AccessType.values:
            errors["access_type"] = "Unsupported payment link access type."

        if self.access_method not in self.AccessMethod.values:
            errors["access_method"] = "Unsupported payment link access method."

        if self.result not in self.Result.values:
            errors["result"] = "Unsupported payment link access result."

        if self.is_authenticated and self.access_method == self.AccessMethod.PUBLIC:
            errors["access_method"] = (
                "Authenticated requests cannot use the public access method."
            )

        if not self.is_authenticated and self.access_method == self.AccessMethod.AUTHENTICATED:
            errors["is_authenticated"] = (
                "The authenticated access method requires an authenticated visitor."
            )

        if self.country_code:
            normalized_country_code = self.country_code.strip().upper()

            if (
                len(normalized_country_code) != 2
                or not normalized_country_code.isalpha()
            ):
                errors["country_code"] = (
                    "Country code must contain exactly two alphabetic characters."
                )
            else:
                self.country_code = normalized_country_code

        if self.http_method:
            normalized_method = self.http_method.strip().upper()

            if (
                len(normalized_method) > 10
                or not normalized_method.isalpha()
            ):
                errors["http_method"] = (
                    "HTTP method must contain only alphabetic characters "
                    "and be no longer than 10 characters."
                )
            else:
                self.http_method = normalized_method

        if self.http_status_code is not None:
            if not 100 <= self.http_status_code <= 599:
                errors["http_status_code"] = (
                    "HTTP status code must be between 100 and 599."
                )

        if self.duration_ms is not None and self.duration_ms < 0:
            errors["duration_ms"] = (
                "Request duration cannot be negative."
            )

        if self.result == self.Result.ALLOWED and self.failure_reason:
            errors["failure_reason"] = (
                "Successful access records cannot have a failure reason."
            )

        if self.result != self.Result.ALLOWED and not self.failure_reason.strip():
            errors["failure_reason"] = (
                "A failure reason is required for unsuccessful access attempts."
            )

        if not isinstance(self.metadata, dict):
            errors["metadata"] = (
                "Access log metadata must be provided as a dictionary."
            )

        if errors:
            raise ValidationError(errors)

    @property
    def is_allowed(self) -> bool:
        return self.result == self.Result.ALLOWED

    @property
    def is_denied(self) -> bool:
        return self.result == self.Result.DENIED

    @property
    def is_challenged(self) -> bool:
        return self.result == self.Result.CHALLENGED

    @property
    def is_failed(self) -> bool:
        return self.result == self.Result.FAILED

    @property
    def is_successful(self) -> bool:
        return self.is_allowed

    @property
    def is_unsuccessful(self) -> bool:
        return self.result in {
            self.Result.DENIED,
            self.Result.CHALLENGED,
            self.Result.FAILED,
        }

    @property
    def is_authenticated_access(self) -> bool:
        return self.is_authenticated

    @property
    def is_public_access(self) -> bool:
        return self.access_method == self.AccessMethod.PUBLIC

    @property
    def has_actor(self) -> bool:
        return self.actor_id is not None

    @property
    def has_visitor_identifier(self) -> bool:
        return bool(self.visitor_id)

    @property
    def has_request_identifier(self) -> bool:
        return self.request_id is not None