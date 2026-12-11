import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _


class PaymentProviderRoutingRule(models.Model):
    """
    Defines a condition that determines whether a payment provider routing
    configuration is eligible for a particular payment.

    Multiple rules can belong to one routing configuration. Rules are
    evaluated in priority order by the routing service.
    """

    class RuleType(models.TextChoices):
        COUNTRY = "COUNTRY", _("Country")
        REGION = "REGION", _("Region")
        CURRENCY = "CURRENCY", _("Currency")
        PAYMENT_METHOD = "PAYMENT_METHOD", _("Payment Method")
        PAYMENT_AMOUNT = "PAYMENT_AMOUNT", _("Payment Amount")
        CUSTOMER_TYPE = "CUSTOMER_TYPE", _("Customer Type")
        TRANSACTION_TYPE = "TRANSACTION_TYPE", _("Transaction Type")
        PROVIDER_CAPABILITY = "PROVIDER_CAPABILITY", _("Provider Capability")
        RISK_LEVEL = "RISK_LEVEL", _("Risk Level")
        CUSTOM = "CUSTOM", _("Custom")

    class Operator(models.TextChoices):
        EQUALS = "EQUALS", _("Equals")
        NOT_EQUALS = "NOT_EQUALS", _("Does Not Equal")
        IN = "IN", _("Is In")
        NOT_IN = "NOT_IN", _("Is Not In")
        GREATER_THAN = "GREATER_THAN", _("Greater Than")
        GREATER_THAN_OR_EQUAL = "GREATER_THAN_OR_EQUAL", _("Greater Than or Equal")
        LESS_THAN = "LESS_THAN", _("Less Than")
        LESS_THAN_OR_EQUAL = "LESS_THAN_OR_EQUAL", _("Less Than or Equal")
        BETWEEN = "BETWEEN", _("Between")
        CONTAINS = "CONTAINS", _("Contains")
        NOT_CONTAINS = "NOT_CONTAINS", _("Does Not Contain")
        EXISTS = "EXISTS", _("Exists")
        NOT_EXISTS = "NOT_EXISTS", _("Does Not Exist")

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    routing_configuration = models.ForeignKey(
        "provider_configuration.PaymentProviderRoutingConfiguration",
        on_delete=models.CASCADE,
        related_name="routing_rules",
        help_text=_("Routing configuration to which this rule belongs."),
    )

    name = models.CharField(
        max_length=150,
        help_text=_("Human-readable name identifying this routing rule."),
    )

    description = models.TextField(
        blank=True,
        help_text=_("Optional explanation of the routing rule."),
    )

    rule_type = models.CharField(
        max_length=30,
        choices=RuleType.choices,
        db_index=True,
        help_text=_("Payment attribute or condition evaluated by this rule."),
    )

    field_name = models.CharField(
        max_length=100,
        blank=True,
        help_text=_(
            "Payment context field evaluated by this rule. "
            "Required for custom routing rules."
        ),
    )

    operator = models.CharField(
        max_length=30,
        choices=Operator.choices,
        default=Operator.EQUALS,
        help_text=_("Comparison operation applied when evaluating the rule."),
    )

    value = models.JSONField(
        default=dict,
        blank=True,
        help_text=_(
            "Expected value or values used to evaluate the routing condition. "
            "The JSON structure depends on the selected operator."
        ),
    )

    is_enabled = models.BooleanField(
        default=True,
        db_index=True,
        help_text=_("Whether this rule participates in routing evaluation."),
    )

    is_required = models.BooleanField(
        default=True,
        help_text=_(
            "Whether failure to satisfy this rule makes the provider "
            "ineligible for routing."
        ),
    )

    priority = models.PositiveIntegerField(
        default=100,
        help_text=_(
            "Evaluation order for rules within the same configuration. "
            "Lower values are evaluated first."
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
        verbose_name = _("Payment Provider Routing Rule")
        verbose_name_plural = _("Payment Provider Routing Rules")
        ordering = (
            "routing_configuration",
            "priority",
            "name",
        )
        indexes = [
            models.Index(
                fields=["routing_configuration", "is_enabled"],
                name="pprr_config_enabled_idx",
            ),
            models.Index(
                fields=["routing_configuration", "priority"],
                name="pprr_config_priority_idx",
            ),
            models.Index(
                fields=["rule_type", "is_enabled"],
                name="pprr_type_enabled_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["routing_configuration", "name"],
                name="pprr_config_name_unique",
            ),
        ]

    def __str__(self):
        return f"{self.name} - {self.routing_configuration}"

    def clean(self):
        super().clean()

        errors = {}

        if self.rule_type and self.rule_type not in self.RuleType.values:
            errors["rule_type"] = _(
                "Invalid payment provider routing rule type."
            )

        if self.operator and self.operator not in self.Operator.values:
            errors["operator"] = _(
                "Invalid payment provider routing rule operator."
            )

        if self.value is None:
            self.value = {}
        elif not isinstance(
            self.value,
            (dict, list, str, int, float, bool),
        ):
            errors["value"] = _(
                "Routing rule value must contain valid JSON data."
            )

        if self.rule_type == self.RuleType.CUSTOM and not self.field_name:
            errors["field_name"] = _(
                "A field name is required for custom routing rules."
            )

        numeric_operators = {
            self.Operator.GREATER_THAN,
            self.Operator.GREATER_THAN_OR_EQUAL,
            self.Operator.LESS_THAN,
            self.Operator.LESS_THAN_OR_EQUAL,
            self.Operator.BETWEEN,
        }

        if (
            self.operator in numeric_operators
            and self.rule_type not in {
                self.RuleType.PAYMENT_AMOUNT,
                self.RuleType.CUSTOM,
            }
        ):
            errors["operator"] = _(
                "Numeric comparison operators are only supported for "
                "payment amount and custom routing rules."
            )

        if self.operator == self.Operator.BETWEEN:
            if not isinstance(self.value, list) or len(self.value) != 2:
                errors["value"] = _(
                    "The between operator requires a list containing "
                    "exactly two boundary values."
                )
            elif any(
                isinstance(boundary, bool)
                or not isinstance(boundary, (int, float))
                for boundary in self.value
            ):
                errors["value"] = _(
                    "Between boundaries must be numeric values."
                )
            elif self.value[0] > self.value[1]:
                errors["value"] = _(
                    "The lower boundary cannot exceed the upper boundary."
                )

        if self.operator in {
            self.Operator.IN,
            self.Operator.NOT_IN,
        } and not isinstance(self.value, list):
            errors["value"] = _(
                "The selected operator requires a list of values."
            )

        if self.operator in {
            self.Operator.EXISTS,
            self.Operator.NOT_EXISTS,
        } and self.value not in ({}, [], None):
            errors["value"] = _(
                "Existence operators do not accept a comparison value."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)