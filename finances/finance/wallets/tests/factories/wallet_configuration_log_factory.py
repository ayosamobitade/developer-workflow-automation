import uuid

import factory
from django.contrib.auth import get_user_model
from django.utils import timezone
from factory.django import DjangoModelFactory

from core.finance.wallets.models.analytics_and_audit.wallet_configuration_log import (
WalletConfigurationLog,
)
from core.finance.wallets.models.wallet_registry.wallet import Wallet

class WalletConfigurationLogFactory(DjangoModelFactory):
class Meta:
model = WalletConfigurationLog

Code
id = factory.LazyFunction(uuid.uuid4)

wallet = factory.LazyFunction(
    lambda: Wallet.objects.create()
)
actor = factory.LazyFunction(
    lambda: get_user_model().objects.create_user(
        **_build_user_creation_kwargs()
    )
)

configuration_category = (
    WalletConfigurationLog.ConfigurationCategory.GENERAL
)
configuration_key = factory.Sequence(
    lambda n: f"wallet.configuration.setting_{n}"
)
configuration_name = factory.Faker("sentence", nb_words=4)

operation = WalletConfigurationLog.Operation.UPDATED
change_scope = WalletConfigurationLog.ChangeScope.WALLET
outcome = WalletConfigurationLog.Outcome.SUCCESS
severity = WalletConfigurationLog.Severity.INFO

description = factory.Faker("paragraph")
before_value = factory.LazyFunction(
    lambda: {"enabled": False}
)
after_value = factory.LazyFunction(
    lambda: {"enabled": True}
)
changed_fields = factory.LazyFunction(
    lambda: ["enabled"]
)
reason = factory.Faker("sentence")
source = "wallet.configuration.service"

correlation_id = factory.LazyFunction(
    lambda: str(uuid.uuid4())
)
request_id = factory.LazyFunction(
    lambda: str(uuid.uuid4())
)

ip_address = "192.0.2.10"
user_agent = factory.Faker("user_agent")

metadata = factory.LazyFunction(dict)

occurred_at = factory.LazyFunction(timezone.now)

def _build_user_creation_kwargs():
"""
Return the minimum standard credentials accepted by Django's
configured user manager.

Code
Projects using a custom user model with additional required fields
should override this helper to match that model's creation contract.
"""
user_model = get_user_model()
field_names = {
    field.name for field in user_model._meta.get_fields()
}

kwargs = {}

if "email" in field_names:
    kwargs["email"] = factory.Faker("email").evaluate(
        None, None, extra={}
    )

if "username" in field_names:
    kwargs["username"] = f"wallet-audit-{uuid.uuid4().hex[:12]}"

if "password" in field_names:
    kwargs["password"] = "TestPassword!234"

return kwargs