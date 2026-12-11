import factory
from django.utils import timezone

from core.finance.payment_providers.models.provider_accounts.payment_provider_account_status_history import (
    PaymentProviderAccountStatusHistory,
)


class PaymentProviderAccountStatusHistoryFactory(factory.django.DjangoModelFactory):
    """Factory for payment provider account status history records."""

    class Meta:
        model = PaymentProviderAccountStatusHistory

    payment_provider_account = factory.SubFactory(
        "core.finance.payment_providers.tests.factories.payment_provider_account_factory.PaymentProviderAccountFactory"
    )

    previous_status = "pending"
    new_status = "under_review"

    change_reason = factory.Faker("sentence")
    change_source = PaymentProviderAccountStatusHistory.ChangeSource.SYSTEM
    external_reference = factory.Sequence(
        lambda n: f"provider-account-status-event-{n:08d}"
    )

    changed_by = None
    is_system_generated = True

    metadata = factory.LazyFunction(
        lambda: {
            "source": "factory",
            "event_type": "account_status_transition",
        }
    )

    changed_at = factory.LazyFunction(timezone.now)

    @factory.post_generation
    def configure_actor(self, create, extracted, **kwargs):
        """
        Allow callers to supply an actor explicitly.

        System-generated records default to having no direct user actor.
        """
        if extracted is not None:
            self.changed_by = extracted