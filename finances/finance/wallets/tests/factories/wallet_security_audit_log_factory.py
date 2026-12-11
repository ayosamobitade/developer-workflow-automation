import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from core.finance.wallets.models.analytics_and_audit.wallet_security_audit_log import (
WalletSecurityAuditLog,
)

class WalletSecurityAuditLogFactory(DjangoModelFactory):
"""Factory for creating valid wallet security audit records."""

class Meta:
    model = WalletSecurityAuditLog

wallet = None
actor = None

actor_type = WalletSecurityAuditLog.ActorType.SERVICE
actor_reference = factory.Sequence(
    lambda n: f"service:wallet-security-{n}"
)

event_category = WalletSecurityAuditLog.EventCategory.AUTHENTICATION
event_type = factory.Sequence(
    lambda n: f"authentication.login_attempt.{n}"
)
description = factory.Faker("sentence")

outcome = WalletSecurityAuditLog.EventOutcome.SUCCESS
severity = WalletSecurityAuditLog.Severity.INFO

target_type = "wallet"
target_identifier = factory.Sequence(
    lambda n: f"wallet-target-{n}"
)

security_event_id = None
device_id = None
session_reference = factory.Sequence(
    lambda n: f"session-{n}"
)
correlation_id = factory.Sequence(
    lambda n: f"correlation-{n}"
)
request_id = factory.Sequence(
    lambda n: f"request-{n}"
)

ip_address = "192.0.2.10"
user_agent = "WalletSecurityAuditLogFactory/1.0"
source = "wallets"
reason_code = ""
reason = ""

before_state = None
after_state = None
metadata = factory.LazyFunction(dict)

occurred_at = factory.LazyFunction(timezone.now)