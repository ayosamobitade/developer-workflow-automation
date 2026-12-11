import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class PaymentProviderRoutingLog(models.Model):
    """
    Records routing decisions made while processing a payment provider
    transaction.

    Each record captures the routing configuration and optional routing rule
    involved in a decision, its outcome, and relevant diagnostic information.
    Routing logs provide an auditable history of how transactions were
    evaluated and routed.
    """

    class Decision(models.TextChoices):
        ROUTED = "routed", _("Routed")
        REJECTED = "rejected", _("Rejected")
        SKIPPED = "skipped", _("Skipped")
        FAILED = "failed", _("Failed")
        FALLBACK = "fallback", _("Fallback")
        RETRY = "retry", _("Retry")

    class SelectionStatus(models.TextChoices):
        SELECTED = "selected", _("Selected")
        NOT_SELECTED = "not_selected", _("Not Selected")
        UNAVAILABLE = "unavailable", _("Unavailable")
        INELIGIBLE = "ineligible", _("Ineligible")
        ERROR = "error", _("Error")
        PENDING = "pending", _("Pending")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    transaction = models.ForeignKey(
        "payment_providers.PaymentProviderTransaction",
        on_delete=models.CASCADE,
        related_name="routing_logs",
        help_text=_("Transaction for which this routing decision was recorded."),
    )

    routing_configuration = models.ForeignKey(
        "provider_configuration.PaymentProviderRoutingConfiguration",
        on_delete=models.PROTECT,
        related_name="routing_logs",
        help_text=_("Routing configuration evaluated for this decision."),
    )

    routing_rule = models.ForeignKey(
        "provider_routing.PaymentProviderRoutingRule",
        on_delete=models.SET_NULL,
        related_name="routing_logs",
        null=True,
        blank=True,
        help_text=_(
            "Specific routing rule associated with this decision, when applicable. "
            "The log is retained if the original rule is deleted."
        ),
    )

    decision = models.CharField(
        max_length=20,
        choices=Decision.choices,
        db_index=True,
        help_text=_("Routing decision recorded for the transaction."),
    )

    selection_status = models.CharField(
        max_length=20,
        choices=SelectionStatus.choices,
        default=SelectionStatus.PENDING,
        db_index=True,
        help_text=_("Outcome of evaluating or selecting this routing option."),
    )

    priority = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text=_(
            "Priority of the routing configuration or rule when the decision "
            "was made."
        ),
    )

    reason = models.TextField(
        blank=True,
        help_text=_("Explanation of the routing decision or selection outcome."),
    )

    error_code = models.CharField(
        max_length=100,
        blank=True,
        db_index=True,
        help_text=_("Optional error code associated with a failed routing decision."),
    )

    error_message = models.TextField(
        blank=True,
        help_text=_("Optional diagnostic message associated with a routing error."),
    )

    evaluation_duration_ms = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text=_("Time taken to evaluate this routing decision, in milliseconds."),
    )

    evaluated_at = models.DateTimeField(
        default=timezone.now,
        db_index=True,
        help_text=_("Date and time the routing decision was evaluated."),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Additional non-sensitive routing evaluation information. "
            "Do not store payment credentials, access tokens, card security "
            "codes, or other payment secrets in this field."
        ),
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    class Meta:
        app_label = "payment_providers"
        db_table = "payment_provider_routing_logs"
        verbose_name = _("Payment Provider Routing Log")
        verbose_name_plural = _("Payment Provider Routing Logs")
        ordering = ("-evaluated_at", "-created_at")
        indexes = [
            models.Index(
                fields=["transaction", "evaluated_at"],
                name="pprl_tx_evaluated_idx",
            ),
            models.Index(
                fields=["routing_configuration", "evaluated_at"],
                name="pprl_config_evaluated_idx",
            ),
            models.Index(
                fields=["routing_rule", "evaluated_at"],
                name="pprl_rule_evaluated_idx",
            ),
            models.Index(
                fields=["decision", "evaluated_at"],
                name="pprl_decision_eval_idx",
            ),
            models.Index(
                fields=["selection_status", "evaluated_at"],
                name="pprl_status_eval_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    evaluation_duration_ms__isnull=True
                ) | models.Q(evaluation_duration_ms__gte=0),
                name="pprl_duration_nonnegative",
            ),
            models.CheckConstraint(
                condition=models.Q(priority__isnull=True)
                | models.Q(priority__gte=0),
                name="pprl_priority_nonnegative",
            ),
        ]

    def __str__(self):
        return (
            f"{self.transaction.reference} - "
            f"{self.get_decision_display()} - "
            f"{self.get_selection_status_display()}"
        )

    def clean(self):
        """
        Validate routing relationships and diagnostic information.
        """
        super().clean()

        errors = {}

        if self.decision and self.decision not in self.Decision.values:
            errors["decision"] = _("Invalid routing decision.")

        if (
            self.selection_status
            and self.selection_status not in self.SelectionStatus.values
        ):
            errors["selection_status"] = _("Invalid routing selection status.")

        if self.reason:
            self.reason = self.reason.strip()

        if self.error_code:
            self.error_code = self.error_code.strip()

        if self.error_message:
            self.error_message = self.error_message.strip()

        if self.metadata is None or not isinstance(self.metadata, dict):
            errors["metadata"] = _("Routing log metadata must be a JSON object.")

        if self.priority is not None:
            if isinstance(self.priority, bool) or self.priority < 0:
                errors["priority"] = _("Priority must be a non-negative integer.")

        if self.evaluation_duration_ms is not None:
            if (
                isinstance(self.evaluation_duration_ms, bool)
                or self.evaluation_duration_ms < 0
            ):
                errors["evaluation_duration_ms"] = _(
                    "Evaluation duration must be a non-negative integer."
                )

        if self.transaction_id and self.routing_configuration_id:
            transaction = self.transaction
            configuration = self.routing_configuration

            if transaction.provider_id != configuration.provider_id:
                errors["routing_configuration"] = _(
                    "The routing configuration must belong to the "
                    "transaction's payment provider."
                )

            if transaction.environment and configuration.environment:
                if (
                    transaction.environment.upper()
                    != configuration.environment.upper()
                ):
                    errors["routing_configuration"] = _(
                        "The routing configuration environment must match "
                        "the transaction environment."
                    )

        if self.routing_rule_id and self.routing_configuration_id:
            if (
                self.routing_rule.routing_configuration_id
                != self.routing_configuration_id
            ):
                errors["routing_rule"] = _(
                    "The routing rule must belong to the selected "
                    "routing configuration."
                )

        if self.decision == self.Decision.FAILED:
            if not self.error_code and not self.error_message and not self.reason:
                errors["error_message"] = _(
                    "A failed routing decision must include an error code, "
                    "error message, or reason."
                )

        if self.decision == self.Decision.ROUTED:
            if self.selection_status not in {
                self.SelectionStatus.SELECTED,
                self.SelectionStatus.PENDING,
            }:
                errors["selection_status"] = _(
                    "A routed decision must have a selected or pending "
                    "selection status."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        """
        Normalize diagnostic text and validate the log before persistence.
        """
        if self.reason:
            self.reason = self.reason.strip()

        if self.error_code:
            self.error_code = self.error_code.strip()

        if self.error_message:
            self.error_message = self.error_message.strip()

        self.full_clean()
        super().save(*args, **kwargs)