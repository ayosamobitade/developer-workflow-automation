import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _


class PaymentProviderAuditLog(models.Model):
    """
    Records security-relevant and operational activities involving a payment
    provider.

    Audit records provide an attributable history of provider configuration,
    account, credential, integration, compliance, and operational changes.

    Audit logs are intended to be append-only records. They should not contain
    passwords, API keys, access tokens, private keys, cardholder data, payment
    credentials, or other sensitive information. Before and after snapshots
    must be sanitized before persistence.

    The affected object is represented by its application-level type and
    identifier rather than a generic foreign key. This allows audit records
    to remain available when the affected object is removed.
    """

    class Action(models.TextChoices):
        CREATED = "CREATED", _("Created")
        UPDATED = "UPDATED", _("Updated")
        DELETED = "DELETED", _("Deleted")
        ACTIVATED = "ACTIVATED", _("Activated")
        DEACTIVATED = "DEACTIVATED", _("Deactivated")
        ENABLED = "ENABLED", _("Enabled")
        DISABLED = "DISABLED", _("Disabled")
        VERIFIED = "VERIFIED", _("Verified")
        VERIFICATION_FAILED = "VERIFICATION_FAILED", _("Verification failed")
        APPROVED = "APPROVED", _("Approved")
        REJECTED = "REJECTED", _("Rejected")
        SUSPENDED = "SUSPENDED", _("Suspended")
        REINSTATED = "REINSTATED", _("Reinstated")
        CONFIGURED = "CONFIGURED", _("Configured")
        CREDENTIAL_ROTATED = "CREDENTIAL_ROTATED", _("Credential rotated")
        CREDENTIAL_REVOKED = "CREDENTIAL_REVOKED", _("Credential revoked")
        CONNECTION_TESTED = "CONNECTION_TESTED", _("Connection tested")
        SYNCHRONIZED = "SYNCHRONIZED", _("Synchronized")
        OTHER = "OTHER", _("Other")

    class Category(models.TextChoices):
        PROVIDER = "PROVIDER", _("Provider")
        ACCOUNT = "ACCOUNT", _("Provider account")
        CONFIGURATION = "CONFIGURATION", _("Configuration")
        CREDENTIAL = "CREDENTIAL", _("Credential")
        API = "API", _("API integration")
        TRANSACTION = "TRANSACTION", _("Transaction")
        WEBHOOK = "WEBHOOK", _("Webhook")
        ROUTING = "ROUTING", _("Routing")
        PRICING = "PRICING", _("Pricing")
        COVERAGE = "COVERAGE", _("Coverage")
        COMPLIANCE = "COMPLIANCE", _("Compliance")
        VERIFICATION = "VERIFICATION", _("Verification")
        MONITORING = "MONITORING", _("Monitoring")
        SECURITY = "SECURITY", _("Security")
        OTHER = "OTHER", _("Other")

    class Severity(models.TextChoices):
        INFO = "INFO", _("Informational")
        LOW = "LOW", _("Low")
        MEDIUM = "MEDIUM", _("Medium")
        HIGH = "HIGH", _("High")
        CRITICAL = "CRITICAL", _("Critical")

    class Outcome(models.TextChoices):
        SUCCESS = "SUCCESS", _("Successful")
        FAILURE = "FAILURE", _("Failed")
        PARTIAL = "PARTIAL", _("Partially successful")
        DENIED = "DENIED", _("Denied")
        PENDING = "PENDING", _("Pending")

    class Source(models.TextChoices):
        ADMIN = "ADMIN", _("Administrative interface")
        API = "API", _("Application API")
        SYSTEM = "SYSTEM", _("System process")
        WEBHOOK = "WEBHOOK", _("Webhook")
        BACKGROUND = "BACKGROUND", _("Background task")
        AUTOMATION = "AUTOMATION", _("Automation")
        EXTERNAL = "EXTERNAL", _("External integration")
        OTHER = "OTHER", _("Other")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    payment_provider = models.ForeignKey(
        "payment_providers.PaymentProvider",
        on_delete=models.PROTECT,
        related_name="audit_logs",
        help_text=_("Payment provider associated with this audit event."),
    )

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payment_provider_audit_logs",
        help_text=_(
            "Authenticated user responsible for the activity, when applicable."
        ),
    )

    actor_identifier = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        help_text=_(
            "Non-sensitive identifier of the user or system actor at the time "
            "of the activity."
        ),
    )

    action = models.CharField(
        max_length=30,
        choices=Action.choices,
        db_index=True,
        help_text=_("Action performed against the payment provider or resource."),
    )

    category = models.CharField(
        max_length=30,
        choices=Category.choices,
        db_index=True,
        help_text=_("Functional area associated with the audit event."),
    )

    severity = models.CharField(
        max_length=10,
        choices=Severity.choices,
        default=Severity.INFO,
        db_index=True,
        help_text=_("Security or operational severity of the event."),
    )

    outcome = models.CharField(
        max_length=10,
        choices=Outcome.choices,
        default=Outcome.SUCCESS,
        db_index=True,
        help_text=_("Outcome of the recorded activity."),
    )

    source = models.CharField(
        max_length=15,
        choices=Source.choices,
        default=Source.SYSTEM,
        db_index=True,
        help_text=_("Origin of the activity that generated the audit event."),
    )

    event_type = models.CharField(
        max_length=100,
        db_index=True,
        help_text=_(
            "Stable application-level event identifier, such as "
            "'provider.configuration.updated'."
        ),
    )

    description = models.TextField(
        blank=True,
        help_text=_("Human-readable description of the recorded activity."),
    )

    target_type = models.CharField(
        max_length=100,
        blank=True,
        db_index=True,
        help_text=_(
            "Application-level type of the affected object, such as "
            "'PaymentProviderConfiguration'."
        ),
    )

    target_id = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        help_text=_(
            "String representation of the affected object's identifier."
        ),
    )

    target_label = models.CharField(
        max_length=255,
        blank=True,
        help_text=_(
            "Non-sensitive human-readable label of the affected object."
        ),
    )

    changes = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Sanitized description of changed fields. Do not store credentials, "
            "tokens, payment credentials, or other sensitive values."
        ),
    )

    previous_state = models.JSONField(
        null=True,
        blank=True,
        help_text=_(
            "Optional sanitized snapshot of the affected object's previous "
            "state."
        ),
    )

    new_state = models.JSONField(
        null=True,
        blank=True,
        help_text=_(
            "Optional sanitized snapshot of the affected object's resulting "
            "state."
        ),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Additional non-sensitive audit context. Secrets and sensitive "
            "financial information must not be stored."
        ),
    )

    correlation_id = models.CharField(
        max_length=150,
        blank=True,
        db_index=True,
        help_text=_(
            "Identifier connecting this event to related application "
            "operations."
        ),
    )

    request_id = models.CharField(
        max_length=150,
        blank=True,
        db_index=True,
        help_text=_(
            "Optional identifier of the application request that initiated "
            "the activity."
        ),
    )

    ip_address = models.GenericIPAddressField(
        null=True,
        blank=True,
        help_text=_("IP address from which the activity originated, when known."),
    )

    user_agent = models.CharField(
        max_length=1000,
        blank=True,
        help_text=_("Client or application user-agent associated with the event."),
    )

    occurred_at = models.DateTimeField(
        db_index=True,
        help_text=_("Timestamp when the audited activity occurred."),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    class Meta:
        verbose_name = _("Payment Provider Audit Log")
        verbose_name_plural = _("Payment Provider Audit Logs")
        ordering = ("-occurred_at", "-created_at")
        indexes = [
            models.Index(
                fields=["payment_provider", "occurred_at"],
                name="pp_audit_provider_time_idx",
            ),
            models.Index(
                fields=["payment_provider", "category", "occurred_at"],
                name="pp_audit_provider_cat_idx",
            ),
            models.Index(
                fields=["payment_provider", "action", "occurred_at"],
                name="pp_audit_provider_act_idx",
            ),
            models.Index(
                fields=["payment_provider", "severity", "occurred_at"],
                name="pp_audit_provider_sev_idx",
            ),
            models.Index(
                fields=["payment_provider", "outcome", "occurred_at"],
                name="pp_audit_provider_out_idx",
            ),
            models.Index(
                fields=["actor", "occurred_at"],
                name="pp_audit_actor_time_idx",
            ),
            models.Index(
                fields=["target_type", "target_id"],
                name="pp_audit_target_idx",
            ),
            models.Index(
                fields=["event_type", "occurred_at"],
                name="pp_audit_event_time_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(action__in=[
                    "CREATED",
                    "UPDATED",
                    "DELETED",
                    "ACTIVATED",
                    "DEACTIVATED",
                    "ENABLED",
                    "DISABLED",
                    "VERIFIED",
                    "VERIFICATION_FAILED",
                    "APPROVED",
                    "REJECTED",
                    "SUSPENDED",
                    "REINSTATED",
                    "CONFIGURED",
                    "CREDENTIAL_ROTATED",
                    "CREDENTIAL_REVOKED",
                    "CONNECTION_TESTED",
                    "SYNCHRONIZED",
                    "OTHER",
                ]),
                name="pp_audit_action_valid",
            ),
            models.CheckConstraint(
                condition=Q(category__in=[
                    "PROVIDER",
                    "ACCOUNT",
                    "CONFIGURATION",
                    "CREDENTIAL",
                    "API",
                    "TRANSACTION",
                    "WEBHOOK",
                    "ROUTING",
                    "PRICING",
                    "COVERAGE",
                    "COMPLIANCE",
                    "VERIFICATION",
                    "MONITORING",
                    "SECURITY",
                    "OTHER",
                ]),
                name="pp_audit_category_valid",
            ),
            models.CheckConstraint(
                condition=Q(severity__in=[
                    "INFO",
                    "LOW",
                    "MEDIUM",
                    "HIGH",
                    "CRITICAL",
                ]),
                name="pp_audit_severity_valid",
            ),
            models.CheckConstraint(
                condition=Q(outcome__in=[
                    "SUCCESS",
                    "FAILURE",
                    "PARTIAL",
                    "DENIED",
                    "PENDING",
                ]),
                name="pp_audit_outcome_valid",
            ),
            models.CheckConstraint(
                condition=Q(source__in=[
                    "ADMIN",
                    "API",
                    "SYSTEM",
                    "WEBHOOK",
                    "BACKGROUND",
                    "AUTOMATION",
                    "EXTERNAL",
                    "OTHER",
                ]),
                name="pp_audit_source_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(target_type="", target_id="")
                    | Q(target_type__gt="", target_id__gt="")
                ),
                name="pp_audit_target_pair_valid",
            ),
        ]

    def __str__(self):
        return (
            f"{self.event_type} - {self.payment_provider} "
            f"({self.occurred_at:%Y-%m-%d %H:%M:%S})"
        )

    def clean(self):
        """
        Validate event classification, actor context, and JSON structures.
        """
        super().clean()

        errors = {}

        if self.action not in self.Action.values:
            errors["action"] = _("Select a valid audit action.")

        if self.category not in self.Category.values:
            errors["category"] = _("Select a valid audit category.")

        if self.severity not in self.Severity.values:
            errors["severity"] = _("Select a valid audit severity.")

        if self.outcome not in self.Outcome.values:
            errors["outcome"] = _("Select a valid audit outcome.")

        if self.source not in self.Source.values:
            errors["source"] = _("Select a valid audit source.")

        if not isinstance(self.changes, dict):
            errors["changes"] = _("Audit changes must be a JSON object.")

        if not isinstance(self.metadata, dict):
            errors["metadata"] = _("Audit metadata must be a JSON object.")

        if self.previous_state is not None and not isinstance(
            self.previous_state, dict
        ):
            errors["previous_state"] = _(
                "Previous state must be a JSON object or null."
            )

        if self.new_state is not None and not isinstance(
            self.new_state, dict
        ):
            errors["new_state"] = _(
                "New state must be a JSON object or null."
            )

        if self.target_type and not self.target_id:
            errors["target_id"] = _(
                "A target identifier is required when a target type is supplied."
            )

        if self.target_id and not self.target_type:
            errors["target_type"] = _(
                "A target type is required when a target identifier is supplied."
            )

        if self.event_type and self.event_type != self.event_type.strip():
            errors["event_type"] = _(
                "Event type cannot contain leading or trailing whitespace."
            )

        if self.actor_identifier and (
            self.actor_identifier != self.actor_identifier.strip()
        ):
            errors["actor_identifier"] = _(
                "Actor identifier cannot contain leading or trailing whitespace."
            )

        if self.correlation_id and (
            self.correlation_id != self.correlation_id.strip()
        ):
            errors["correlation_id"] = _(
                "Correlation ID cannot contain leading or trailing whitespace."
            )

        if self.request_id and self.request_id != self.request_id.strip():
            errors["request_id"] = _(
                "Request ID cannot contain leading or trailing whitespace."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        """
        Normalize textual identifiers before persistence.

        Full model validation is intentionally left to callers and services.
        Audit records should be treated as append-only by application services
        and permissions.
        """
        if self.action:
            self.action = self.action.strip().upper()

        if self.category:
            self.category = self.category.strip().upper()

        if self.severity:
            self.severity = self.severity.strip().upper()

        if self.outcome:
            self.outcome = self.outcome.strip().upper()

        if self.source:
            self.source = self.source.strip().upper()

        if self.event_type:
            self.event_type = self.event_type.strip()

        if self.actor_identifier:
            self.actor_identifier = self.actor_identifier.strip()

        if self.target_type:
            self.target_type = self.target_type.strip()

        if self.target_id:
            self.target_id = self.target_id.strip()

        if self.target_label:
            self.target_label = self.target_label.strip()

        if self.correlation_id:
            self.correlation_id = self.correlation_id.strip()

        if self.request_id:
            self.request_id = self.request_id.strip()

        super().save(*args, **kwargs)