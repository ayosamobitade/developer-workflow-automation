import factory
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_activity_log import (
WalletActivityLog,
)

class WalletActivityLogFactory(factory.django.DjangoModelFactory):
class Meta:
model = WalletActivityLog

Code
wallet_id = factory.LazyFunction(__import__("uuid").uuid4)
actor_id = factory.LazyFunction(__import__("uuid").uuid4)
actor_type = WalletActivityLog.ActorType.USER
actor_reference = factory.Sequence(
    lambda n: f"user-reference-{n}"
)
activity_type = WalletActivityLog.ActivityType.BALANCE_VIEWED
outcome = WalletActivityLog.Outcome.SUCCESS
severity = WalletActivityLog.Severity.INFO
source = WalletActivityLog.Source.WEB

title = factory.Faker("sentence", nb_words=5)
description = factory.Faker("paragraph")
reason_code = ""
reason = ""

reference_type = ""
reference_id = None
reference = ""

previous_state = factory.LazyFunction(dict)
new_state = factory.LazyFunction(dict)
metadata = factory.LazyFunction(dict)

ip_address = factory.Faker("ipv4")
user_agent = factory.Faker("user_agent")
device_reference = factory.Sequence(
    lambda n: f"device-{n}"
)
session_reference = factory.Sequence(
    lambda n: f"session-{n}"
)
request_id = factory.Sequence(
    lambda n: f"request-{n}"
)
correlation_id = factory.Sequence(
    lambda n: f"correlation-{n}"
)

occurred_at = factory.LazyFunction(timezone.now)