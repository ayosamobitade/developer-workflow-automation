from future import annotations

import uuid

import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from core.finance.subscriptions.models.analytics_and_audit.subscription_access_log import (
SubscriptionAccessLog,
)

class SubscriptionAccessLogFactory(DjangoModelFactory):
"""Factory for creating subscription access audit records."""

Code
class Meta:
    model = SubscriptionAccessLog
    django_get_or_create = ("id",)

id = factory.LazyFunction(uuid.uuid4)

subscription = None
user = None

action = SubscriptionAccessLog.AccessAction.ACCESS
result = SubscriptionAccessLog.AccessResult.GRANTED
source = SubscriptionAccessLog.AccessSource.WEB

resource_type = factory.Faker("word")
resource_identifier = factory.LazyFunction(
    lambda: f"resource-{uuid.uuid4().hex[:12]}"
)

feature_code = factory.Faker("slug")
entitlement_code = factory.Faker("slug")
access_policy_code = factory.Faker("slug")

denial_reason = ""
reason = ""

evaluation_details = factory.LazyFunction(
    lambda: {
        "subscription_valid": True,
        "entitlement_available": True,
        "policy_passed": True,
    }
)

request_id = factory.LazyFunction(
    lambda: f"req-{uuid.uuid4().hex}"
)
correlation_id = factory.LazyFunction(
    lambda: f"corr-{uuid.uuid4().hex}"
)
session_identifier = factory.LazyFunction(
    lambda: f"session-{uuid.uuid4().hex}"
)

ip_address = factory.Faker("ipv4")
user_agent = factory.Faker("user_agent")

request_method = "GET"
request_path = factory.Faker("uri_path")

domain = "example.com"
context_identifier = factory.LazyFunction(
    lambda: f"context-{uuid.uuid4().hex[:12]}"
)
organization_identifier = factory.LazyFunction(
    lambda: f"org-{uuid.uuid4().hex[:12]}"
)

country_code = "NG"

evaluation_duration_ms = factory.Faker(
    "random_int",
    min=1,
    max=500,
)

occurred_at = factory.LazyFunction(timezone.now)

metadata = factory.LazyFunction(
    lambda: {
        "environment": "test",
        "source": "factory",
    }
)

@factory.post_generation
def granted(self, create, extracted, **kwargs):
    """Allow explicit control of the access result."""
    if extracted is not None:
        self.result = (
            SubscriptionAccessLog.AccessResult.GRANTED
            if extracted
            else SubscriptionAccessLog.AccessResult.DENIED
        )

@factory.post_generation
def denied(self, create, extracted, **kwargs):
    """Allow creation of denied access records."""
    if extracted:
        self.result = SubscriptionAccessLog.AccessResult.DENIED

        if not self.denial_reason:
            self.denial_reason = "Access denied by subscription policy"

        if not self.reason:
            self.reason = (
                "The requesting identity does not satisfy "
                "the required subscription access conditions."
            )

@factory.post_generation
def with_evaluation_details(self, create, extracted, **kwargs):
    """Allow custom evaluation details."""
    if extracted is not None:
        self.evaluation_details = extracted

@factory.post_generation
def with_metadata(self, create, extracted, **kwargs):
    """Allow custom metadata."""
    if extracted is not None:
        self.metadata = extracted