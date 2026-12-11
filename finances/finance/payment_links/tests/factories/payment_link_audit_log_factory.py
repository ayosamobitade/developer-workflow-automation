import uuid

import factory
from django.utils import timezone

from core.finance.payment_links.models.audit.payment_link_audit_log import (
    PaymentLinkAuditLog,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


class PaymentLinkAuditLogFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PaymentLinkAuditLog

    payment_link = factory.SubFactory(PaymentLinkFactory)
    organization_id = factory.LazyAttribute(
        lambda obj: obj.payment_link.organization_id
    )
    context_id = factory.LazyAttribute(
        lambda obj: obj.payment_link.context_id
    )

    actor_id = factory.LazyFunction(uuid.uuid4)
    actor_type = PaymentLinkAuditLog.ActorType.USER
    actor_label = factory.Faker("name")

    action = PaymentLinkAuditLog.Action.UPDATED
    action_label = factory.Faker("sentence", nb_words=4)
    source = PaymentLinkAuditLog.Source.WEB

    object_type = "PaymentLink"
    object_id = factory.LazyAttribute(
        lambda obj: str(obj.payment_link_id)
    )
    description = factory.Faker("sentence")

    changes = factory.LazyFunction(
        lambda: {
            "name": {
                "old": "Previous payment link",
                "new": "Updated payment link",
            }
        }
    )
    before_state = factory.LazyFunction(
        lambda: {"name": "Previous payment link"}
    )
    after_state = factory.LazyFunction(
        lambda: {"name": "Updated payment link"}
    )

    request_id = factory.LazyFunction(uuid.uuid4)
    correlation_id = factory.LazyFunction(uuid.uuid4)

    ip_address = "192.0.2.10"
    user_agent = "Mozilla/5.0"
    request_path = "/api/payment-links/"
    http_method = "PATCH"
    http_status_code = 200

    is_system_generated = False
    is_sensitive = False

    metadata = factory.LazyFunction(
        lambda: {"source": "factory", "version": 1}
    )
    occurred_at = factory.LazyFunction(timezone.now)

    class Params:
        created = factory.Trait(
            action=PaymentLinkAuditLog.Action.CREATED,
            action_label="Payment link created",
            changes=factory.LazyFunction(
                lambda: {"created": True}
            ),
            before_state=None,
            after_state=factory.LazyFunction(
                lambda: {"status": "draft"}
            ),
        )

        system_generated = factory.Trait(
            actor_id=None,
            actor_type=PaymentLinkAuditLog.ActorType.SYSTEM,
            actor_label="System",
            source=PaymentLinkAuditLog.Source.SYSTEM,
            is_system_generated=True,
        )

        api_action = factory.Trait(
            source=PaymentLinkAuditLog.Source.API,
            http_method="POST",
            request_path="/api/payment-links/",
        )

        sensitive = factory.Trait(
            is_sensitive=True,
        )

        without_actor = factory.Trait(
            actor_id=None,
            actor_label="",
        )

        without_state = factory.Trait(
            before_state=None,
            after_state=None,
        )

        without_request_context = factory.Trait(
            request_id=None,
            correlation_id=None,
            ip_address=None,
            user_agent="",
            request_path="",
            http_method="",
            http_status_code=None,
        )