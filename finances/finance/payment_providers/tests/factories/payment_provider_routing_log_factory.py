import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from core.finance.payment_providers.models.provider_routing.payment_provider_routing_log import (
    PaymentProviderRoutingLog,
)
from core.finance.payment_providers.tests.factories.payment_provider_routing_configuration_factory import (
    PaymentProviderRoutingConfigurationFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_transaction_factory import (
    PaymentProviderTransactionFactory,
)


class PaymentProviderRoutingLogFactory(DjangoModelFactory):
    """Create valid payment provider routing log records."""

    class Meta:
        model = PaymentProviderRoutingLog

    transaction = factory.SubFactory(PaymentProviderTransactionFactory)

    routing_configuration = factory.SubFactory(
        PaymentProviderRoutingConfigurationFactory,
        provider=factory.SelfAttribute("..transaction.provider"),
        environment=factory.SelfAttribute("..transaction.environment"),
    )

    routing_rule = None

    decision = PaymentProviderRoutingLog.Decision.ROUTED
    selection_status = PaymentProviderRoutingLog.SelectionStatus.SELECTED

    priority = 100
    reason = "Payment provider selected by the routing engine."
    error_code = ""
    error_message = ""
    evaluation_duration_ms = 25
    evaluated_at = factory.LazyFunction(timezone.now)

    metadata = factory.LazyFunction(
        lambda: {
            "source": "routing_engine",
            "routing_strategy": "priority",
            "evaluation": {
                "matched": True,
                "candidate_count": 1,
            },
        }
    )

    class Params:
        routed = factory.Trait(
            decision=PaymentProviderRoutingLog.Decision.ROUTED,
            selection_status=PaymentProviderRoutingLog.SelectionStatus.SELECTED,
            reason="Payment provider selected by the routing engine.",
            error_code="",
            error_message="",
        )

        rejected = factory.Trait(
            decision=PaymentProviderRoutingLog.Decision.REJECTED,
            selection_status=PaymentProviderRoutingLog.SelectionStatus.INELIGIBLE,
            reason="The provider did not satisfy the routing requirements.",
        )

        skipped = factory.Trait(
            decision=PaymentProviderRoutingLog.Decision.SKIPPED,
            selection_status=PaymentProviderRoutingLog.SelectionStatus.NOT_SELECTED,
            reason="The provider was skipped during routing evaluation.",
        )

        failed = factory.Trait(
            decision=PaymentProviderRoutingLog.Decision.FAILED,
            selection_status=PaymentProviderRoutingLog.SelectionStatus.ERROR,
            reason="The routing evaluation could not be completed.",
            error_code="ROUTING_ERROR",
            error_message="An error occurred while evaluating the provider.",
        )

        fallback = factory.Trait(
            decision=PaymentProviderRoutingLog.Decision.FALLBACK,
            selection_status=PaymentProviderRoutingLog.SelectionStatus.SELECTED,
            reason="The provider was selected through the fallback route.",
        )

        retry = factory.Trait(
            decision=PaymentProviderRoutingLog.Decision.RETRY,
            selection_status=PaymentProviderRoutingLog.SelectionStatus.PENDING,
            reason="The routing operation will be retried.",
        )

        pending = factory.Trait(
            selection_status=PaymentProviderRoutingLog.SelectionStatus.PENDING,
        )

        unavailable = factory.Trait(
            decision=PaymentProviderRoutingLog.Decision.REJECTED,
            selection_status=PaymentProviderRoutingLog.SelectionStatus.UNAVAILABLE,
            reason="The provider is currently unavailable.",
        )

        ineligible = factory.Trait(
            decision=PaymentProviderRoutingLog.Decision.REJECTED,
            selection_status=PaymentProviderRoutingLog.SelectionStatus.INELIGIBLE,
            reason="The provider does not meet the routing criteria.",
        )

        with_error = factory.Trait(
            error_code="PROVIDER_ROUTING_ERROR",
            error_message="The provider could not be selected.",
        )

        without_priority = factory.Trait(
            priority=None,
        )

        without_duration = factory.Trait(
            evaluation_duration_ms=None,
        )

        without_diagnostics = factory.Trait(
            reason="",
            error_code="",
            error_message="",
        )

        with_metadata = factory.Trait(
            metadata=factory.LazyFunction(
                lambda: {
                    "source": "routing_engine",
                    "routing_strategy": "weighted",
                    "weight": 10,
                    "evaluation": {
                        "matched_rules": ["country", "currency"],
                        "candidate_count": 3,
                    },
                }
            ),
        )

        without_metadata = factory.Trait(
            metadata=factory.LazyFunction(dict),
        )

        test_environment = factory.Trait(
            transaction=factory.SubFactory(
                PaymentProviderTransactionFactory,
                environment="test",
            ),
        )

        live_environment = factory.Trait(
            transaction=factory.SubFactory(
                PaymentProviderTransactionFactory,
                live=True,
            ),
        )