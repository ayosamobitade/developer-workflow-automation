import uuid
from datetime import timedelta

import factory
from django.utils import timezone

from core.finance.payment_methods.models.mandates_and_authorizations.payment_mandate_authorization import (
    PaymentMandateAuthorization,
)
from tests.factories.payment_mandate_factory import PaymentMandateFactory


class PaymentMandateAuthorizationFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PaymentMandateAuthorization
        django_get_or_create = ("reference",)

    id = factory.LazyFunction(uuid.uuid4)

    mandate = factory.SubFactory(PaymentMandateFactory)

    reference = factory.Sequence(
        lambda n: f"MANDATE-AUTH-{n:08d}"
    )
    external_reference = factory.Sequence(
        lambda n: f"EXT-MANDATE-AUTH-{n:08d}"
    )

    status = PaymentMandateAuthorization.Status.PENDING
    authorization_method = (
        PaymentMandateAuthorization.AuthorizationMethod.OTP
    )
    channel = PaymentMandateAuthorization.Channel.WEB

    consent_reference = ""
    consent_version = ""
    consent_text_hash = ""

    authorized_at = None
    declined_at = None
    revoked_at = None
    expired_at = None
    failed_at = None

    expires_at = factory.LazyFunction(
        lambda: timezone.now() + timedelta(minutes=15)
    )

    ip_address = "192.0.2.10"
    user_agent = "PaymentMandateAuthorizationFactory/1.0"
    device_reference = factory.Sequence(
        lambda n: f"device-{n:08d}"
    )

    failure_code = ""
    failure_reason = ""
    decline_reason = ""
    revocation_reason = ""

    provider_response_code = ""
    provider_response_message = ""

    metadata = factory.LazyFunction(dict)

    class Params:
        authorized = factory.Trait(
            status=PaymentMandateAuthorization.Status.AUTHORIZED,
            consent_reference=factory.Sequence(
                lambda n: f"consent-reference-{n:08d}"
            ),
            consent_version="1.0",
            consent_text_hash=factory.LazyFunction(
                lambda: uuid.uuid4().hex
            ),
            authorized_at=factory.LazyFunction(timezone.now),
        )

        declined = factory.Trait(
            status=PaymentMandateAuthorization.Status.DECLINED,
            declined_at=factory.LazyFunction(timezone.now),
            decline_reason="Authorization declined by the customer.",
        )

        revoked = factory.Trait(
            status=PaymentMandateAuthorization.Status.REVOKED,
            revoked_at=factory.LazyFunction(timezone.now),
            revocation_reason="Customer revoked authorization.",
        )

        expired = factory.Trait(
            status=PaymentMandateAuthorization.Status.EXPIRED,
            expired_at=factory.LazyFunction(timezone.now),
        )

        failed = factory.Trait(
            status=PaymentMandateAuthorization.Status.FAILED,
            failed_at=factory.LazyFunction(timezone.now),
            failure_code="AUTHORIZATION_FAILED",
            failure_reason="The authorization provider rejected the request.",
        )

        without_expiry = factory.Trait(
            expires_at=None,
        )

        with_provider_response = factory.Trait(
            provider_response_code="00",
            provider_response_message="Authorization request processed.",
        )

        with_consent_evidence = factory.Trait(
            consent_reference=factory.Sequence(
                lambda n: f"consent-reference-{n:08d}"
            ),
            consent_version="1.0",
            consent_text_hash=factory.LazyFunction(
                lambda: uuid.uuid4().hex
            ),
        )