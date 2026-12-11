from __future__ import annotations

import uuid

import factory
from django.utils import timezone

from core.finance.payment_links.models.integrations.payment_link_integration import (
    PaymentLinkIntegration,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


class PaymentLinkIntegrationFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PaymentLinkIntegration

    id = factory.LazyFunction(uuid.uuid4)
    payment_link = factory.SubFactory(PaymentLinkFactory)

    provider = PaymentLinkIntegration.Provider.PAYSTACK
    integration_type = PaymentLinkIntegration.IntegrationType.PAYMENT_PROCESSOR
    name = factory.Sequence(lambda n: f"Payment Link Integration {n + 1}")

    external_account_id = factory.Sequence(
        lambda n: f"merchant-account-{n + 1}"
    )
    external_reference = factory.Sequence(
        lambda n: f"integration-reference-{n + 1}"
    )

    status = PaymentLinkIntegration.Status.PENDING
    is_enabled = True
    is_primary = False

    configuration = factory.LazyFunction(
        lambda: {
            "environment": "test",
            "currency": "NGN",
        }
    )
    credentials_reference = "secrets/payment-links/test-provider"
    endpoint_url = "https://api.example.com/payments"
    webhook_url = "https://example.com/webhooks/payment-links"

    last_verified_at = None
    last_success_at = None
    last_failure_at = None
    last_error = ""

    expires_at = None
    activated_at = None
    revoked_at = None

    created_by_id = factory.LazyFunction(uuid.uuid4)
    metadata = factory.LazyFunction(dict)

    class Params:
        active = factory.Trait(
            status=PaymentLinkIntegration.Status.ACTIVE,
            activated_at=factory.LazyFunction(timezone.now),
            is_enabled=True,
        )

        inactive = factory.Trait(
            status=PaymentLinkIntegration.Status.INACTIVE,
            is_enabled=False,
        )

        disabled = factory.Trait(
            is_enabled=False,
        )

        failed = factory.Trait(
            status=PaymentLinkIntegration.Status.FAILED,
            last_failure_at=factory.LazyFunction(timezone.now),
            last_error="Provider connection failed.",
        )

        revoked = factory.Trait(
            status=PaymentLinkIntegration.Status.REVOKED,
            revoked_at=factory.LazyFunction(timezone.now),
            is_enabled=False,
        )

        primary = factory.Trait(
            is_primary=True,
        )

        custom_provider = factory.Trait(
            provider=PaymentLinkIntegration.Provider.CUSTOM,
            integration_type=PaymentLinkIntegration.IntegrationType.OTHER,
        )

        flutterwave = factory.Trait(
            provider=PaymentLinkIntegration.Provider.FLUTTERWAVE,
        )

        stripe = factory.Trait(
            provider=PaymentLinkIntegration.Provider.STRIPE,
        )

        monnify = factory.Trait(
            provider=PaymentLinkIntegration.Provider.MONNIFY,
        )

        remita = factory.Trait(
            provider=PaymentLinkIntegration.Provider.REMITA,
        )

        square = factory.Trait(
            provider=PaymentLinkIntegration.Provider.SQUARE,
        )

        accounting = factory.Trait(
            integration_type=PaymentLinkIntegration.IntegrationType.ACCOUNTING,
        )

        crm = factory.Trait(
            integration_type=PaymentLinkIntegration.IntegrationType.CRM,
        )

        erp = factory.Trait(
            integration_type=PaymentLinkIntegration.IntegrationType.ERP,
        )

        notification = factory.Trait(
            integration_type=PaymentLinkIntegration.IntegrationType.NOTIFICATION,
        )

        analytics = factory.Trait(
            integration_type=PaymentLinkIntegration.IntegrationType.ANALYTICS,
        )

        webhook = factory.Trait(
            integration_type=PaymentLinkIntegration.IntegrationType.WEBHOOK,
        )

        without_external_account = factory.Trait(
            external_account_id="",
        )

        without_credentials_reference = factory.Trait(
            credentials_reference="",
        )

        expired = factory.Trait(
            status=PaymentLinkIntegration.Status.ACTIVE,
            activated_at=factory.LazyFunction(
                lambda: timezone.now() - timezone.timedelta(days=30)
            ),
            expires_at=factory.LazyFunction(
                lambda: timezone.now() - timezone.timedelta(days=1)
            ),
        )

        with_expiration = factory.Trait(
            expires_at=factory.LazyFunction(
                lambda: timezone.now() + timezone.timedelta(days=30)
            ),
        )

        with_recent_success = factory.Trait(
            last_success_at=factory.LazyFunction(timezone.now),
            last_failure_at=None,
            last_error="",
        )

        with_recent_failure = factory.Trait(
            last_success_at=None,
            last_failure_at=factory.LazyFunction(timezone.now),
            last_error="Provider connection failed.",
        )

        verified = factory.Trait(
            last_verified_at=factory.LazyFunction(timezone.now),
        )