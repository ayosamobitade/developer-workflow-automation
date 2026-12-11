import uuid

import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from core.finance.wallets.models.analytics_and_audit.wallet_access_log import (
WalletAccessLog,
)

class WalletAccessLogFactory(DjangoModelFactory):
"""Factory for creating wallet access audit records."""

Code
class Meta:
    model = WalletAccessLog
    django_get_or_create = ()

wallet_id = factory.LazyFunction(uuid.uuid4)
actor_id = factory.LazyFunction(uuid.uuid4)

actor_type = WalletAccessLog.ActorType.USER
actor_reference = factory.Sequence(
    lambda n: f"user-reference-{n}"
)

action = WalletAccessLog.Action.VIEW
outcome = WalletAccessLog.Outcome.SUCCESS
access_method = WalletAccessLog.AccessMethod.WEB

access_policy_id = None
access_assignment_id = None

session_reference = factory.Sequence(
    lambda n: f"wallet-session-{n}"
)
request_id = factory.Sequence(
    lambda n: f"wallet-request-{n}"
)

ip_address = "192.0.2.10"
user_agent = "Mozilla/5.0 (compatible; WalletAccessLogFactory/1.0)"
device_reference = factory.Sequence(
    lambda n: f"device-{n}"
)

endpoint = "/api/wallets/"
http_method = "GET"
response_status_code = 200

reason_code = ""
reason = ""

requires_additional_verification = False
verification_method = ""
verification_reference = ""

request_metadata = factory.LazyFunction(
    lambda: {
        "source": "factory",
        "api_version": "v1",
    }
)
event_metadata = factory.LazyFunction(
    lambda: {
        "resource": "wallet",
        "operation": "view",
    }
)

occurred_at = factory.LazyFunction(timezone.now)