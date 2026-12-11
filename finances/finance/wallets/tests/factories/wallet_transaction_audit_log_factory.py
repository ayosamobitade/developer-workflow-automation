import factory
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_transaction_audit_log import (
WalletTransactionAuditLog,
)

class WalletTransactionAuditLogFactory(factory.django.DjangoModelFactory):
"""Factory for wallet transaction audit log records."""

Code
class Meta:
    model = WalletTransactionAuditLog

actor_type = WalletTransactionAuditLog.ActorType.UNKNOWN
actor_reference = factory.Sequence(
    lambda n: f"audit-actor-{n}"
)
event_category = WalletTransactionAuditLog.EventCategory.PROCESSING
event_type = factory.Sequence(
    lambda n: f"transaction.processing.{n}"
)
description = factory.Faker("sentence")
outcome = WalletTransactionAuditLog.EventOutcome.SUCCESS
severity = WalletTransactionAuditLog.Severity.INFO

previous_status = "PENDING"
new_status = "PROCESSING"

target_type = "WALLET_TRANSACTION"
target_identifier = factory.Sequence(
    lambda n: f"transaction-target-{n}"
)

transaction_reference = factory.Sequence(
    lambda n: f"TXN-AUDIT-{n:08d}"
)
external_reference = factory.Sequence(
    lambda n: f"EXT-AUDIT-{n:08d}"
)
idempotency_key = factory.Sequence(
    lambda n: f"wallet-audit-idempotency-{n}"
)
correlation_id = factory.Sequence(
    lambda n: f"wallet-audit-correlation-{n}"
)
request_id = factory.Sequence(
    lambda n: f"wallet-audit-request-{n}"
)

provider = "internal"
source = "wallets.transaction_service"
reason_code = ""
reason = ""

amount = factory.Faker(
    "pydecimal",
    left_digits=5,
    right_digits=2,
    positive=True,
)
currency = "NGN"

before_state = factory.LazyFunction(
    lambda: {"status": "PENDING"}
)
after_state = factory.LazyFunction(
    lambda: {"status": "PROCESSING"}
)
metadata = factory.LazyFunction(
    lambda: {"source": "test", "audit_version": 1}
)

ip_address = "192.0.2.10"
user_agent = "WalletAuditTest/1.0"

occurred_at = factory.LazyFunction(timezone.now)