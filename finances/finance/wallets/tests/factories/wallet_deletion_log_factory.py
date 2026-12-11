from future import annotations

from datetime import timedelta

import factory
from django.utils import timezone

from core.finance.wallets.models.analytics_and_audit.wallet_deletion_log import (
WalletDeletionLog,
)

class WalletDeletionLogFactory(factory.django.DjangoModelFactory):
"""Factory for creating valid wallet deletion audit records."""

class Meta:
    model = WalletDeletionLog
    django_get_or_create = ("deletion_reference",)

deletion_reference = factory.Sequence(
    lambda n: f"WALLET-DELETE-{n:08d}"
)
wallet = None
actor = None
approved_by = None

wallet_reference = factory.Sequence(
    lambda n: f"WALLET-REF-{n:08d}"
)
wallet_identifier = factory.Sequence(
    lambda n: f"WALLET-ID-{n:08d}"
)

deletion_type = WalletDeletionLog.DeletionType.USER_REQUESTED
deletion_scope = WalletDeletionLog.DeletionScope.WALLET
deletion_method = WalletDeletionLog.DeletionMethod.SOFT_DELETE
status = WalletDeletionLog.Status.REQUESTED
outcome = WalletDeletionLog.Outcome.PENDING
data_disposition = WalletDeletionLog.DataDisposition.UNKNOWN
severity = WalletDeletionLog.Severity.INFO

reason = factory.Faker("sentence")
description = factory.Faker("paragraph")
rejection_reason = ""
failure_reason = ""

wallet_snapshot = factory.LazyFunction(
    lambda: {
        "wallet_type": "personal",
        "currency": "NGN",
        "status": "active",
    }
)
related_data_snapshot = factory.LazyFunction(
    lambda: {
        "transactions": 0,
        "subaccounts": 0,
        "beneficiaries": 0,
    }
)
deleted_components = factory.LazyFunction(list)
retained_components = factory.LazyFunction(list)
failed_components = factory.LazyFunction(list)
metadata = factory.LazyFunction(dict)

is_permanent = False
requires_approval = False
approval_reference = ""
legal_hold_applied = False

requested_at = factory.LazyFunction(timezone.now)
approved_at = None
started_at = None
completed_at = None
anonymized_at = None
purged_at = None
cancelled_at = None
retention_until = None

source = "wallet_service"
correlation_id = factory.Sequence(
    lambda n: f"wallet-delete-correlation-{n}"
)
request_id = factory.Sequence(
    lambda n: f"wallet-delete-request-{n}"
)
ip_address = "192.0.2.10"
user_agent = "WalletDeletionLogFactory/1.0"

@factory.post_generation
def completed(self, create: bool, extracted: bool, **kwargs):
    """Optionally create a completed deletion record.

    Usage:
        WalletDeletionLogFactory(completed=True)
    """
    if not extracted:
        return

    start_time = self.requested_at + timedelta(minutes=1)
    completion_time = start_time + timedelta(minutes=5)

    self.status = WalletDeletionLog.Status.COMPLETED
    self.outcome = WalletDeletionLog.Outcome.SUCCESS
    self.started_at = start_time
    self.completed_at = completion_time
    self.data_disposition = WalletDeletionLog.DataDisposition.ARCHIVED

    if create:
        self.save(
            update_fields=[
                "status",
                "outcome",
                "started_at",
                "completed_at",
                "data_disposition",
                "updated_at",
            ]
        )

@factory.post_generation
def approved(self, create: bool, extracted: bool, **kwargs):
    """Optionally mark a record as approved.

    An approver must still be assigned by the caller when approval
    is required, because the project's user factory is not specified.
    """
    if not extracted:
        return

    self.status = WalletDeletionLog.Status.APPROVED
    self.approved_at = self.requested_at + timedelta(minutes=1)

    if create:
        self.save(update_fields=["status", "approved_at", "updated_at"])