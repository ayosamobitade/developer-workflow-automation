import uuid

import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from core.finance.wallets.models.analytics_and_audit.wallet_error_log import (
WalletErrorLog,
)

class WalletErrorLogFactory(DjangoModelFactory):
class Meta:
model = WalletErrorLog
django_get_or_create = ("error_reference",)

id = factory.LazyFunction(uuid.uuid4)
error_reference = factory.Sequence(
    lambda n: f"WALLET-ERROR-{n:010d}"
)

wallet = None
actor = None
resolved_by = None

error_category = WalletErrorLog.ErrorCategory.OTHER
severity = WalletErrorLog.Severity.ERROR
status = WalletErrorLog.Status.OPEN

error_code = factory.Sequence(lambda n: f"WALLET_ERR_{n:06d}")
error_type = "WalletOperationError"
message = factory.Faker("sentence")
description = factory.Faker("paragraph")
traceback = ""

operation = "wallet_operation"
component = "wallets"
service_name = "wallet_service"
endpoint = ""
http_method = ""
http_status_code = None

wallet_reference = ""
wallet_identifier = ""
transaction_reference = ""
external_reference = ""
provider_reference = ""

source = "wallet_service"
correlation_id = factory.Sequence(
    lambda n: f"correlation-{n:010d}"
)
request_id = factory.Sequence(lambda n: f"request-{n:010d}")
idempotency_key = ""

request_payload = factory.LazyFunction(dict)
response_payload = factory.LazyFunction(dict)
context = factory.LazyFunction(dict)
metadata = factory.LazyFunction(dict)

ip_address = None
user_agent = ""

is_retryable = False
retry_count = 0
max_retries = 0
last_retry_at = None
next_retry_at = None

first_occurred_at = factory.LazyFunction(timezone.now)
last_occurred_at = factory.LazyAttribute(
    lambda obj: obj.first_occurred_at
)

acknowledged_at = None
resolved_at = None
closed_at = None

resolution_type = ""
resolution_notes = ""

occurrence_count = 1

class Params:
    acknowledged = factory.Trait(
        status=WalletErrorLog.Status.ACKNOWLEDGED,
        acknowledged_at=factory.LazyAttribute(
            lambda obj: obj.first_occurred_at
        ),
    )

    investigating = factory.Trait(
        status=WalletErrorLog.Status.INVESTIGATING,
        acknowledged_at=factory.LazyAttribute(
            lambda obj: obj.first_occurred_at
        ),
    )

    resolved = factory.Trait(
        status=WalletErrorLog.Status.RESOLVED,
        acknowledged_at=factory.LazyAttribute(
            lambda obj: obj.first_occurred_at
        ),
        resolved_at=factory.LazyAttribute(
            lambda obj: obj.first_occurred_at
        ),
        resolution_type=WalletErrorLog.ResolutionType.CODE_FIX,
        resolution_notes="The underlying issue was corrected.",
    )

    closed = factory.Trait(
        status=WalletErrorLog.Status.CLOSED,
        acknowledged_at=factory.LazyAttribute(
            lambda obj: obj.first_occurred_at
        ),
        resolved_at=factory.LazyAttribute(
            lambda obj: obj.first_occurred_at
        ),
        closed_at=factory.LazyAttribute(
            lambda obj: obj.first_occurred_at
        ),
        resolution_type=WalletErrorLog.ResolutionType.CODE_FIX,
        resolution_notes="The issue was resolved and closed.",
    )

    ignored = factory.Trait(
        status=WalletErrorLog.Status.IGNORED,
    )

    retryable = factory.Trait(
        is_retryable=True,
        max_retries=3,
    )

    retried = factory.Trait(
        is_retryable=True,
        retry_count=1,
        max_retries=3,
        last_retry_at=factory.LazyFunction(timezone.now),
    )

    retry_scheduled = factory.Trait(
        is_retryable=True,
        retry_count=0,
        max_retries=3,
        next_retry_at=factory.LazyFunction(timezone.now),
    )

    critical = factory.Trait(
        severity=WalletErrorLog.Severity.CRITICAL,
    )

    provider_error = factory.Trait(
        error_category=WalletErrorLog.ErrorCategory.PROVIDER,
        component="payment_provider",
        service_name="provider_service",
    )

    integration_error = factory.Trait(
        error_category=WalletErrorLog.ErrorCategory.INTEGRATION,
        component="wallet_integration",
    )

    http_error = factory.Trait(
        http_method="POST",
        endpoint="/api/wallets/fund/",
        http_status_code=502,
    )