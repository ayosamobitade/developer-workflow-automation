import factory
from factory.django import DjangoModelFactory

from core.finance.payment_links.models.distribution.payment_link_distribution import (
    PaymentLinkDistribution,
)


class PaymentLinkDistributionFactory(DjangoModelFactory):
    """
    Factory for PaymentLinkDistribution.

    The related PaymentLinkShare is deliberately required as an explicit
    argument because its factory is unavailable. Pass an existing share
    instance when creating or building a distribution.
    """

    class Meta:
        model = PaymentLinkDistribution
        skip_postgeneration_save = True

    share = None

    distribution_type = PaymentLinkDistribution.DistributionType.DIRECT
    status = PaymentLinkDistribution.Status.PENDING
    attempt_number = factory.Sequence(lambda n: n + 1)

    destination = factory.Faker("email")
    provider = "test-provider"
    provider_reference = factory.Sequence(
        lambda n: f"provider-reference-{n}"
    )
    idempotency_key = factory.Sequence(
        lambda n: f"payment-link-distribution-{n}"
    )

    scheduled_at = None
    started_at = None
    sent_at = None
    delivered_at = None
    failed_at = None
    cancelled_at = None

    error_code = ""
    error_message = ""

    response_data = factory.LazyFunction(dict)
    metadata = factory.LazyFunction(dict)

    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        if kwargs.get("share") is None:
            raise ValueError(
                "PaymentLinkDistributionFactory requires a PaymentLinkShare "
                "instance through the share argument."
            )

        return super()._create(model_class, *args, **kwargs)

    @classmethod
    def _build(cls, model_class, *args, **kwargs):
        if kwargs.get("share") is None:
            raise ValueError(
                "PaymentLinkDistributionFactory requires a PaymentLinkShare "
                "instance through the share argument."
            )

        return super()._build(model_class, *args, **kwargs)

    @classmethod
    def pending(cls, **kwargs):
        return cls(
            status=PaymentLinkDistribution.Status.PENDING,
            **kwargs,
        )

    @classmethod
    def queued(cls, **kwargs):
        return cls(
            status=PaymentLinkDistribution.Status.QUEUED,
            **kwargs,
        )

    @classmethod
    def processing(cls, **kwargs):
        return cls(
            status=PaymentLinkDistribution.Status.PROCESSING,
            started_at=factory.LazyFunction(
                __import__("django.utils.timezone", fromlist=["now"]).now
            ),
            **kwargs,
        )

    @classmethod
    def sent(cls, **kwargs):
        from django.utils import timezone

        now = timezone.now()
        return cls(
            status=PaymentLinkDistribution.Status.SENT,
            started_at=kwargs.pop("started_at", now),
            sent_at=kwargs.pop("sent_at", now),
            **kwargs,
        )

    @classmethod
    def delivered(cls, **kwargs):
        from django.utils import timezone

        now = timezone.now()
        return cls(
            status=PaymentLinkDistribution.Status.DELIVERED,
            started_at=kwargs.pop("started_at", now),
            sent_at=kwargs.pop("sent_at", now),
            delivered_at=kwargs.pop("delivered_at", now),
            **kwargs,
        )

    @classmethod
    def failed(cls, **kwargs):
        from django.utils import timezone

        now = timezone.now()
        return cls(
            status=PaymentLinkDistribution.Status.FAILED,
            started_at=kwargs.pop("started_at", now),
            failed_at=kwargs.pop("failed_at", now),
            error_code=kwargs.pop("error_code", "delivery_failed"),
            error_message=kwargs.pop(
                "error_message",
                "The distribution could not be delivered.",
            ),
            **kwargs,
        )

    @classmethod
    def cancelled(cls, **kwargs):
        from django.utils import timezone

        return cls(
            status=PaymentLinkDistribution.Status.CANCELLED,
            cancelled_at=kwargs.pop("cancelled_at", timezone.now()),
            **kwargs,
        )