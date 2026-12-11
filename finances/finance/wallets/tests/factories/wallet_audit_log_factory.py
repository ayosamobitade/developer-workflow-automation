from future import annotations

import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from core.finance.wallets.models.analytics_and_audit.wallet_audit_log import (
WalletAuditLog,
)

class WalletAuditLogFactory(DjangoModelFactory):
"""Factory for creating wallet audit log records in tests."""

Code
class Meta:
    model = WalletAuditLog

id = factory.LazyFunction(__import__("uuid").uuid4)

wallet = None
actor = None

event_category = WalletAuditLog.EventCategory.WALLET
event_type = "wallet.updated"
description = factory.Faker("sentence")

outcome = WalletAuditLog.EventOutcome.SUCCESS
severity = WalletAuditLog.Severity.INFO

target_type = "Wallet"
target_identifier = factory.Sequence(lambda n: f"wallet-{n}")

correlation_id = factory.Sequence(
    lambda n: f"correlation-{n:08d}"
)
request_id = factory.Sequence(
    lambda n: f"request-{n:08d}"
)

ip_address = "192.0.2.10"
user_agent = "WalletAuditLogFactory/1.0"
source = "wallets.tests"

before_state = factory.LazyFunction(
    lambda: {"status": "PENDING"}
)
after_state = factory.LazyFunction(
    lambda: {"status": "ACTIVE"}
)
metadata = factory.LazyFunction(dict)

occurred_at = factory.LazyFunction(timezone.now)