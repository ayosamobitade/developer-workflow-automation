from __future__ import annotations

import uuid
from datetime import timedelta

import pytest
from django.db import connection
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_links.models.integrations.payment_link_webhook import (
    PaymentLinkWebhook,
)
from core.finance.payment_links.selectors.integrations.payment_link_webhook_selector import (
    get_active_payment_link_webhooks,
    get_enabled_payment_link_webhooks,
    get_expired_payment_link_webhooks,
    get_expiring_payment_link_webhooks,
    get_failed_payment_link_webhooks,
    get_inactive_payment_link_webhooks,
    get_payment_link_webhook_by_id,
    get_payment_link_webhook_by_id_or_raise,
    get_payment_link_webhook_count,
    get_payment_link_webhook_event_types,
    get_payment_link_webhook_providers,
    get_payment_link_webhook_queryset,
    get_payment_link_webhooks,
    get_payment_link_webhooks_by_creator,
    get_payment_link_webhooks_for_integration,
    get_payment_link_webhooks_for_payment_link,
    get_payment_link_webhooks_needing_attention,
    get_payment_link_webhooks_triggered_between,
    get_payment_link_webhooks_with_event,
    get_payment_link_webhooks_with_recent_failure,
    get_payment_link_webhooks_with_recent_success,
    get_payment_link_webhooks_with_signing_secret,
    get_payment_link_webhooks_with_subscriptions,
    get_payment_link_webhooks_without_signing_secret,
    get_payment_link_webhooks_without_subscriptions,
    get_pending_payment_link_webhooks,
    get_revoked_payment_link_webhooks,
    integration_has_active_webhook,
    models_q_integration_unexpired,
    models_q_search,
    models_q_unexpired,
    payment_link_has_active_webhook,
)
from core.finance.payment_links.tests.factories.payment_link_webhook_factory import (
    PaymentLinkWebhookFactory,
)


pytestmark = pytest.mark.django_db


class TestGetPaymentLinkWebhookQueryset:
    def test_returns_queryset_for_payment_link_webhook_model(self):
        queryset = get_payment_link_webhook_queryset()

        assert isinstance(queryset, QuerySet)
        assert queryset.model is PaymentLinkWebhook

    def test_selects_related_integration_and_payment_link(self, django_assert_num_queries):
        webhook = PaymentLinkWebhookFactory()

        with django_assert_num_queries(1):
            result = get_payment_link_webhook_queryset().get(pk=webhook.pk)
            assert result.integration.pk == webhook.integration_id
            assert result.integration.payment_link.pk == (
                webhook.integration.payment_link_id
            )

    def test_returns_empty_queryset_when_no_records_exist(self):
        assert not get_payment_link_webhook_queryset().exists()


class TestGetPaymentLinkWebhooks:
    def test_returns_all_webhooks_when_no_filters_are_supplied(self):
        first = PaymentLinkWebhookFactory()
        second = PaymentLinkWebhookFactory()

        results = get_payment_link_webhooks()

        assert set(results) == {first, second}

    def test_returns_queryset(self):
        assert isinstance(get_payment_link_webhooks(), QuerySet)

    def test_filters_by_integration_id(self):
        webhook = PaymentLinkWebhookFactory()
        other = PaymentLinkWebhookFactory()

        results = get_payment_link_webhooks(
            integration_id=webhook.integration_id
        )

        assert list(results) == [webhook]
        assert other not in results

    def test_filters_by_payment_link_id(self):
        webhook = PaymentLinkWebhookFactory()
        other = PaymentLinkWebhookFactory()

        results = get_payment_link_webhooks(
            payment_link_id=webhook.integration.payment_link_id
        )

        assert webhook in results
        assert other not in results

    def test_filters_by_provider(self):
        webhook = PaymentLinkWebhookFactory()
        other = PaymentLinkWebhookFactory()

        results = get_payment_link_webhooks(
            provider=webhook.integration.provider
        )

        assert webhook in results
        if other.integration.provider != webhook.integration.provider:
            assert other not in results

    def test_filters_by_status(self):
        pending = PaymentLinkWebhookFactory(
            status=PaymentLinkWebhook.Status.PENDING
        )
        PaymentLinkWebhookFactory(active=True)

        assert list(
            get_payment_link_webhooks(
                status=PaymentLinkWebhook.Status.PENDING
            )
        ) == [pending]

    @pytest.mark.parametrize("enabled", [True, False])
    def test_filters_by_enabled_state(self, enabled):
        matching = PaymentLinkWebhookFactory(is_enabled=enabled)
        PaymentLinkWebhookFactory(is_enabled=not enabled)

        assert list(
            get_payment_link_webhooks(is_enabled=enabled)
        ) == [matching]

    def test_filters_by_creator_id(self):
        creator_id = uuid.uuid4()
        matching = PaymentLinkWebhookFactory(created_by_id=creator_id)
        PaymentLinkWebhookFactory()

        assert list(
            get_payment_link_webhooks(created_by_id=creator_id)
        ) == [matching]

    def test_filters_by_event_type(self):
        event_type = PaymentLinkWebhook.EventType.PAYMENT_SUCCESSFUL
        matching = PaymentLinkWebhookFactory(event_types=[event_type])
        PaymentLinkWebhookFactory(
            event_types=[PaymentLinkWebhook.EventType.PAYMENT_FAILED]
        )

        assert list(
            get_payment_link_webhooks(event_type=event_type)
        ) == [matching]

    @pytest.mark.parametrize(
        ("has_reference", "reference"),
        [
            (True, "secrets/payment-link/test-key"),
            (False, ""),
        ],
    )
    def test_filters_by_signing_secret_reference(
        self,
        has_reference,
        reference,
    ):
        matching = PaymentLinkWebhookFactory(
            signing_secret_reference=reference
        )
        PaymentLinkWebhookFactory(
            signing_secret_reference=(
                "" if has_reference else "secrets/payment-link/other-key"
            )
        )

        assert list(
            get_payment_link_webhooks(
                has_signing_secret_reference=has_reference
            )
        ) == [matching]

    @pytest.mark.parametrize(
        ("has_subscriptions", "event_types"),
        [
            (True, [PaymentLinkWebhook.EventType.PAYMENT_CREATED]),
            (False, []),
        ],
    )
    def test_filters_by_subscription_presence(
        self,
        has_subscriptions,
        event_types,
    ):
        matching = PaymentLinkWebhookFactory(event_types=event_types)
        PaymentLinkWebhookFactory(
            event_types=(
                []
                if has_subscriptions
                else [PaymentLinkWebhook.EventType.PAYMENT_FAILED]
            )
        )

        assert list(
            get_payment_link_webhooks(
                has_subscriptions=has_subscriptions
            )
        ) == [matching]

    def test_filters_by_exact_endpoint_url(self):
        endpoint_url = "https://example.test/webhooks/payment-links/unique"
        matching = PaymentLinkWebhookFactory(endpoint_url=endpoint_url)
        PaymentLinkWebhookFactory()

        assert list(
            get_payment_link_webhooks(endpoint_url=endpoint_url)
        ) == [matching]

    @pytest.mark.parametrize(
        "field_name",
        ["name", "endpoint_url", "last_error", "signing_secret_reference"],
    )
    def test_search_matches_each_supported_field(self, field_name):
        marker = f"unique-search-{uuid.uuid4().hex}"
        matching = PaymentLinkWebhookFactory(**{field_name: marker})
        PaymentLinkWebhookFactory()

        assert matching in get_payment_link_webhooks(search=marker)

    def test_search_is_case_insensitive(self):
        matching = PaymentLinkWebhookFactory(
            name="Unique Mixed Case Endpoint"
        )

        assert matching in get_payment_link_webhooks(
            search="unique mixed case"
        )

    def test_search_matches_partial_values(self):
        matching = PaymentLinkWebhookFactory(
            name="A distinct payment endpoint"
        )

        assert matching in get_payment_link_webhooks(
            search="distinct payment"
        )

    def test_empty_search_does_not_apply_search_filter(self):
        first = PaymentLinkWebhookFactory()
        second = PaymentLinkWebhookFactory()

        assert set(get_payment_link_webhooks(search="")) == {
            first,
            second,
        }

    def test_filters_by_created_after_inclusively(self):
        webhook = PaymentLinkWebhookFactory()
        boundary = timezone.now()

        PaymentLinkWebhook.objects.filter(pk=webhook.pk).update(
            created_at=boundary
        )

        assert webhook in get_payment_link_webhooks(
            created_after=boundary
        )

    def test_filters_by_created_before_inclusively(self):
        webhook = PaymentLinkWebhookFactory()
        boundary = timezone.now()

        PaymentLinkWebhook.objects.filter(pk=webhook.pk).update(
            created_at=boundary
        )

        assert webhook in get_payment_link_webhooks(
            created_before=boundary
        )

    def test_filters_by_triggered_after(self):
        webhook = PaymentLinkWebhookFactory()
        now = timezone.now()

        PaymentLinkWebhook.objects.filter(pk=webhook.pk).update(
            last_triggered_at=now - timedelta(hours=1)
        )

        assert webhook in get_payment_link_webhooks(
            triggered_after=now - timedelta(hours=2)
        )

    def test_filters_by_triggered_before(self):
        webhook = PaymentLinkWebhookFactory()
        now = timezone.now()

        PaymentLinkWebhook.objects.filter(pk=webhook.pk).update(
            last_triggered_at=now - timedelta(hours=2)
        )

        assert webhook in get_payment_link_webhooks(
            triggered_before=now - timedelta(hours=1)
        )

    def test_filters_by_expires_after(self):
        webhook = PaymentLinkWebhookFactory(
            expires_at=timezone.now() + timedelta(days=5)
        )

        assert webhook in get_payment_link_webhooks(
            expires_after=timezone.now()
        )

    def test_filters_by_expires_before(self):
        boundary = timezone.now() + timedelta(days=10)
        webhook = PaymentLinkWebhookFactory(
            expires_at=boundary - timedelta(days=1)
        )

        assert webhook in get_payment_link_webhooks(
            expires_before=boundary
        )

    def test_combines_multiple_filters(self):
        webhook = PaymentLinkWebhookFactory(
            is_enabled=True,
            status=PaymentLinkWebhook.Status.PENDING,
            signing_secret_reference="secrets/payment-links/combined",
        )
        PaymentLinkWebhookFactory(
            is_enabled=False,
            status=PaymentLinkWebhook.Status.PENDING,
            signing_secret_reference="secrets/payment-links/combined",
        )
        PaymentLinkWebhookFactory(
            is_enabled=True,
            status=PaymentLinkWebhook.Status.FAILED,
            signing_secret_reference="secrets/payment-links/combined",
        )

        results = get_payment_link_webhooks(
            integration_id=webhook.integration_id,
            status=PaymentLinkWebhook.Status.PENDING,
            is_enabled=True,
            has_signing_secret_reference=True,
        )

        assert list(results) == [webhook]

    def test_uses_newest_first_default_ordering(self):
        older = PaymentLinkWebhookFactory()
        newer = PaymentLinkWebhookFactory()

        old_timestamp = timezone.now() - timedelta(days=2)
        new_timestamp = timezone.now() - timedelta(days=1)

        PaymentLinkWebhook.objects.filter(pk=older.pk).update(
            created_at=old_timestamp
        )
        PaymentLinkWebhook.objects.filter(pk=newer.pk).update(
            created_at=new_timestamp
        )

        results = list(get_payment_link_webhooks())

        assert results.index(newer) < results.index(older)

    def test_applies_explicit_ordering(self):
        older = PaymentLinkWebhookFactory()
        newer = PaymentLinkWebhookFactory()

        PaymentLinkWebhook.objects.filter(pk=older.pk).update(
            created_at=timezone.now() - timedelta(days=2)
        )
        PaymentLinkWebhook.objects.filter(pk=newer.pk).update(
            created_at=timezone.now() - timedelta(days=1)
        )

        results = list(
            get_payment_link_webhooks(ordering=("created_at",))
        )

        assert results.index(older) < results.index(newer)

    def test_explicit_ordering_replaces_default_ordering(self):
        first = PaymentLinkWebhookFactory()
        second = PaymentLinkWebhookFactory()

        results = get_payment_link_webhooks(ordering=("name",))

        assert results.query.order_by == ("name",)
        assert set(results) == {first, second}


class TestPaymentLinkWebhookLookupSelectors:
    def test_get_by_id_returns_matching_webhook(self):
        webhook = PaymentLinkWebhookFactory()

        assert get_payment_link_webhook_by_id(webhook.pk) == webhook

    def test_get_by_id_accepts_string_uuid(self):
        webhook = PaymentLinkWebhookFactory()

        assert (
            get_payment_link_webhook_by_id(str(webhook.pk))
            == webhook
        )

    def test_get_by_id_returns_none_for_missing_record(self):
        assert get_payment_link_webhook_by_id(uuid.uuid4()) is None

    def test_get_by_id_or_raise_returns_matching_webhook(self):
        webhook = PaymentLinkWebhookFactory()

        assert (
            get_payment_link_webhook_by_id_or_raise(webhook.pk)
            == webhook
        )

    def test_get_by_id_or_raise_raises_for_missing_record(self):
        with pytest.raises(PaymentLinkWebhook.DoesNotExist):
            get_payment_link_webhook_by_id_or_raise(uuid.uuid4())

    def test_for_integration_returns_all_integration_webhooks(self):
        first = PaymentLinkWebhookFactory()
        second = PaymentLinkWebhookFactory(
            integration_id=first.integration_id
        )
        PaymentLinkWebhookFactory()

        results = get_payment_link_webhooks_for_integration(
            first.integration_id
        )

        assert set(results) == {first, second}

    def test_for_integration_applies_status_filter(self):
        webhook = PaymentLinkWebhookFactory()
        matching = PaymentLinkWebhookFactory(
            integration_id=webhook.integration_id,
            status=PaymentLinkWebhook.Status.FAILED,
        )
        PaymentLinkWebhookFactory(
            integration_id=webhook.integration_id,
            status=PaymentLinkWebhook.Status.PENDING,
        )

        assert list(
            get_payment_link_webhooks_for_integration(
                webhook.integration_id,
                status=PaymentLinkWebhook.Status.FAILED,
            )
        ) == [matching]

    def test_for_integration_applies_enabled_filter(self):
        webhook = PaymentLinkWebhookFactory()
        matching = PaymentLinkWebhookFactory(
            integration_id=webhook.integration_id,
            is_enabled=False,
        )
        PaymentLinkWebhookFactory(
            integration_id=webhook.integration_id,
            is_enabled=True,
        )

        assert list(
            get_payment_link_webhooks_for_integration(
                webhook.integration_id,
                is_enabled=False,
            )
        ) == [matching]

    def test_for_payment_link_returns_matching_webhooks(self):
        webhook = PaymentLinkWebhookFactory()
        other = PaymentLinkWebhookFactory()

        results = get_payment_link_webhooks_for_payment_link(
            webhook.integration.payment_link_id
        )

        assert webhook in results
        assert other not in results

    def test_for_payment_link_applies_provider_filter(self):
        webhook = PaymentLinkWebhookFactory()

        results = get_payment_link_webhooks_for_payment_link(
            webhook.integration.payment_link_id,
            provider=webhook.integration.provider,
        )

        assert webhook in results

    def test_for_payment_link_applies_status_and_enabled_filters(self):
        webhook = PaymentLinkWebhookFactory()
        matching = PaymentLinkWebhookFactory(
            integration__payment_link_id=(
                webhook.integration.payment_link_id
            ),
            status=PaymentLinkWebhook.Status.PENDING,
            is_enabled=True,
        )
        PaymentLinkWebhookFactory(
            integration__payment_link_id=(
                webhook.integration.payment_link_id
            ),
            status=PaymentLinkWebhook.Status.FAILED,
            is_enabled=True,
        )

        results = get_payment_link_webhooks_for_payment_link(
            webhook.integration.payment_link_id,
            status=PaymentLinkWebhook.Status.PENDING,
            is_enabled=True,
        )

        assert matching in results


class TestPaymentLinkWebhookStatusSelectors:
    def test_enabled_selector_returns_only_enabled_webhooks(self):
        enabled = PaymentLinkWebhookFactory(is_enabled=True)
        PaymentLinkWebhookFactory(is_enabled=False)

        assert list(get_enabled_payment_link_webhooks()) == [enabled]

    def test_enabled_selector_can_be_scoped_to_integration(self):
        webhook = PaymentLinkWebhookFactory(is_enabled=True)
        PaymentLinkWebhookFactory(is_enabled=True)

        assert list(
            get_enabled_payment_link_webhooks(
                integration_id=webhook.integration_id
            )
        ) == [webhook]

    def test_active_selector_returns_operational_webhooks(self):
        active = PaymentLinkWebhookFactory(active=True)
        PaymentLinkWebhookFactory(active=True, disabled=True)
        PaymentLinkWebhookFactory()
        PaymentLinkWebhookFactory(expired=True)
        PaymentLinkWebhookFactory(revoked=True)

        assert list(get_active_payment_link_webhooks()) == [active]

    def test_active_selector_can_be_scoped_to_integration(self):
        webhook = PaymentLinkWebhookFactory(active=True)
        PaymentLinkWebhookFactory(active=True)

        assert list(
            get_active_payment_link_webhooks(
                integration_id=webhook.integration_id
            )
        ) == [webhook]

    def test_active_selector_can_be_scoped_to_payment_link(self):
        webhook = PaymentLinkWebhookFactory(active=True)
        other = PaymentLinkWebhookFactory(active=True)

        results = get_active_payment_link_webhooks(
            payment_link_id=webhook.integration.payment_link_id
        )

        assert webhook in results
        assert other not in results

    def test_active_selector_can_be_scoped_to_provider(self):
        webhook = PaymentLinkWebhookFactory(active=True)

        results = get_active_payment_link_webhooks(
            provider=webhook.integration.provider
        )

        assert webhook in results

    def test_active_selector_excludes_disabled_webhooks(self):
        webhook = PaymentLinkWebhookFactory(active=True, disabled=True)

        assert webhook not in get_active_payment_link_webhooks()

    def test_active_selector_excludes_webhook_with_revocation_timestamp(self):
        webhook = PaymentLinkWebhookFactory(active=True)
        PaymentLinkWebhook.objects.filter(pk=webhook.pk).update(
            revoked_at=timezone.now()
        )

        assert webhook not in get_active_payment_link_webhooks()

    def test_active_selector_excludes_expired_webhooks(self):
        webhook = PaymentLinkWebhookFactory(active=True)
        PaymentLinkWebhook.objects.filter(pk=webhook.pk).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )

        assert webhook not in get_active_payment_link_webhooks()

    def test_active_selector_excludes_webhooks_with_expired_integration(self):
        webhook = PaymentLinkWebhookFactory(active=True)
        integration = webhook.integration
        integration.expires_at = timezone.now() - timedelta(seconds=1)
        integration.save(update_fields=["expires_at"])

        assert webhook not in get_active_payment_link_webhooks(
            integration_id=integration.pk
        )

    def test_active_selector_excludes_disabled_integration(self):
        webhook = PaymentLinkWebhookFactory(active=True)
        integration = webhook.integration
        integration.is_enabled = False
        integration.save(update_fields=["is_enabled"])

        assert webhook not in get_active_payment_link_webhooks(
            integration_id=integration.pk
        )

    def test_active_selector_excludes_revoked_integration(self):
        webhook = PaymentLinkWebhookFactory(active=True)
        integration = webhook.integration
        integration.revoked_at = timezone.now()
        integration.save(update_fields=["revoked_at"])

        assert webhook not in get_active_payment_link_webhooks(
            integration_id=integration.pk
        )

    def test_pending_selector_returns_pending_webhooks(self):
        pending = PaymentLinkWebhookFactory(
            status=PaymentLinkWebhook.Status.PENDING
        )
        PaymentLinkWebhookFactory(active=True)

        assert list(get_pending_payment_link_webhooks()) == [pending]

    def test_pending_selector_can_be_scoped_to_integration(self):
        webhook = PaymentLinkWebhookFactory()
        matching = PaymentLinkWebhookFactory(
            integration_id=webhook.integration_id,
            status=PaymentLinkWebhook.Status.PENDING,
        )
        PaymentLinkWebhookFactory(
            status=PaymentLinkWebhook.Status.PENDING
        )

        assert list(
            get_pending_payment_link_webhooks(webhook.integration_id)
        ) == [webhook, matching]

    def test_failed_selector_returns_failed_webhooks(self):
        failed = PaymentLinkWebhookFactory(failed=True)
        PaymentLinkWebhookFactory()

        assert list(get_failed_payment_link_webhooks()) == [failed]

    def test_failed_selector_can_be_scoped_to_integration(self):
        webhook = PaymentLinkWebhookFactory(failed=True)
        matching = PaymentLinkWebhookFactory(
            integration_id=webhook.integration_id,
            failed=True,
        )
        PaymentLinkWebhookFactory(failed=True)

        assert set(
            get_failed_payment_link_webhooks(webhook.integration_id)
        ) == {webhook, matching}

    def test_revoked_selector_returns_revoked_webhooks(self):
        revoked = PaymentLinkWebhookFactory(revoked=True)
        PaymentLinkWebhookFactory()

        assert list(get_revoked_payment_link_webhooks()) == [revoked]

    def test_inactive_selector_returns_inactive_webhooks(self):
        inactive = PaymentLinkWebhookFactory(inactive=True)
        PaymentLinkWebhookFactory()

        assert list(get_inactive_payment_link_webhooks()) == [inactive]


class TestPaymentLinkWebhookExpirationSelectors:
    def test_expired_selector_returns_records_with_past_expiration(self):
        expired = PaymentLinkWebhookFactory(expired=True)
        PaymentLinkWebhookFactory(with_expiration=True)
        PaymentLinkWebhookFactory(expires_at=None)

        assert list(get_expired_payment_link_webhooks()) == [expired]

    def test_expired_selector_can_be_scoped_to_integration(self):
        webhook = PaymentLinkWebhookFactory(expired=True)
        matching = PaymentLinkWebhookFactory(
            integration_id=webhook.integration_id,
            expires_at=timezone.now() - timedelta(days=2),
        )
        PaymentLinkWebhookFactory(expired=True)

        assert set(
            get_expired_payment_link_webhooks(webhook.integration_id)
        ) == {webhook, matching}

    def test_expired_selector_can_be_scoped_to_payment_link(self):
        webhook = PaymentLinkWebhookFactory(expired=True)
        other = PaymentLinkWebhookFactory(expired=True)

        results = get_expired_payment_link_webhooks(
            payment_link_id=webhook.integration.payment_link_id
        )

        assert webhook in results
        assert other not in results

    def test_expiring_selector_returns_webhooks_within_window(self):
        now = timezone.now()
        expiring = PaymentLinkWebhookFactory(
            expires_at=now + timedelta(days=5)
        )
        PaymentLinkWebhookFactory(
            expires_at=now + timedelta(days=20)
        )
        PaymentLinkWebhookFactory(expires_at=None)

        results = get_expiring_payment_link_webhooks(
            within=now + timedelta(days=10)
        )

        assert list(results) == [expiring]

    def test_expiring_selector_excludes_already_expired_records(self):
        now = timezone.now()
        expired = PaymentLinkWebhookFactory(
            expires_at=now - timedelta(seconds=1)
        )

        assert expired not in get_expiring_payment_link_webhooks(
            within=now + timedelta(days=1)
        )

    def test_expiring_selector_can_be_scoped_to_integration(self):
        webhook = PaymentLinkWebhookFactory()
        matching = PaymentLinkWebhookFactory(
            integration_id=webhook.integration_id,
            expires_at=timezone.now() + timedelta(days=2),
        )
        PaymentLinkWebhookFactory(
            expires_at=timezone.now() + timedelta(days=2)
        )

        results = get_expiring_payment_link_webhooks(
            within=timezone.now() + timedelta(days=5),
            integration_id=webhook.integration_id,
        )

        assert matching in results


class TestPaymentLinkWebhookEventSelectors:
    def test_with_event_returns_matching_subscription(self):
        event_type = PaymentLinkWebhook.EventType.PAYMENT_SUCCESSFUL
        matching = PaymentLinkWebhookFactory(event_types=[event_type])
        PaymentLinkWebhookFactory(
            event_types=[PaymentLinkWebhook.EventType.PAYMENT_FAILED]
        )

        assert list(
            get_payment_link_webhooks_with_event(event_type)
        ) == [matching]

    def test_with_event_matches_custom_subscription(self):
        custom = PaymentLinkWebhookFactory(custom_events=True)

        assert custom in get_payment_link_webhooks_with_event(
            PaymentLinkWebhook.EventType.PAYMENT_REFUNDED
        )

    def test_with_event_can_be_scoped_to_integration(self):
        webhook = PaymentLinkWebhookFactory(
            event_types=[PaymentLinkWebhook.EventType.PAYMENT_CREATED]
        )
        matching = PaymentLinkWebhookFactory(
            integration_id=webhook.integration_id,
            event_types=[PaymentLinkWebhook.EventType.PAYMENT_CREATED],
        )
        PaymentLinkWebhookFactory(
            event_types=[PaymentLinkWebhook.EventType.PAYMENT_CREATED]
        )

        assert set(
            get_payment_link_webhooks_with_event(
                PaymentLinkWebhook.EventType.PAYMENT_CREATED,
                integration_id=webhook.integration_id,
            )
        ) == {webhook, matching}

    def test_with_event_can_be_scoped_to_payment_link(self):
        webhook = PaymentLinkWebhookFactory(
            event_types=[PaymentLinkWebhook.EventType.PAYMENT_CREATED]
        )
        other = PaymentLinkWebhookFactory(
            event_types=[PaymentLinkWebhook.EventType.PAYMENT_CREATED]
        )

        results = get_payment_link_webhooks_with_event(
            PaymentLinkWebhook.EventType.PAYMENT_CREATED,
            payment_link_id=webhook.integration.payment_link_id,
        )

        assert webhook in results
        assert other not in results

    def test_active_only_requires_active_enabled_webhook_and_integration(self):
        active = PaymentLinkWebhookFactory(
            active=True,
            event_types=[PaymentLinkWebhook.EventType.PAYMENT_CREATED],
        )
        PaymentLinkWebhookFactory(
            event_types=[PaymentLinkWebhook.EventType.PAYMENT_CREATED]
        )
        PaymentLinkWebhookFactory(
            active=True,
            disabled=True,
            event_types=[PaymentLinkWebhook.EventType.PAYMENT_CREATED],
        )

        results = get_payment_link_webhooks_with_event(
            PaymentLinkWebhook.EventType.PAYMENT_CREATED,
            active_only=True,
        )

        assert list(results) == [active]

    def test_active_only_excludes_expired_webhook(self):
        webhook = PaymentLinkWebhookFactory(
            active=True,
            event_types=[PaymentLinkWebhook.EventType.PAYMENT_CREATED],
        )
        PaymentLinkWebhook.objects.filter(pk=webhook.pk).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )

        assert webhook not in get_payment_link_webhooks_with_event(
            PaymentLinkWebhook.EventType.PAYMENT_CREATED,
            active_only=True,
        )

    def test_with_subscriptions_returns_nonempty_event_lists(self):
        subscribed = PaymentLinkWebhookFactory()
        PaymentLinkWebhookFactory(without_subscriptions=True)

        results = get_payment_link_webhooks_with_subscriptions()

        assert subscribed in results
        assert all(webhook.event_types for webhook in results)

    def test_with_subscriptions_can_be_scoped_to_integration(self):
        webhook = PaymentLinkWebhookFactory()
        matching = PaymentLinkWebhookFactory(
            integration_id=webhook.integration_id
        )
        PaymentLinkWebhookFactory()

        assert set(
            get_payment_link_webhooks_with_subscriptions(
                webhook.integration_id
            )
        ) == {webhook, matching}

    def test_without_subscriptions_returns_empty_event_lists(self):
        without_subscriptions = PaymentLinkWebhookFactory(
            without_subscriptions=True
        )
        PaymentLinkWebhookFactory()

        assert list(
            get_payment_link_webhooks_without_subscriptions()
        ) == [without_subscriptions]

    def test_without_subscriptions_can_be_scoped_to_integration(self):
        webhook = PaymentLinkWebhookFactory(without_subscriptions=True)
        matching = PaymentLinkWebhookFactory(
            integration_id=webhook.integration_id,
            without_subscriptions=True,
        )
        PaymentLinkWebhookFactory(without_subscriptions=True)

        assert set(
            get_payment_link_webhooks_without_subscriptions(
                webhook.integration_id
            )
        ) == {webhook, matching}


class TestPaymentLinkWebhookSigningSecretSelectors:
    def test_with_signing_secret_returns_records_with_reference(self):
        matching = PaymentLinkWebhookFactory()
        PaymentLinkWebhookFactory(
            without_signing_secret_reference=True
        )

        assert list(
            get_payment_link_webhooks_with_signing_secret()
        ) == [matching]

    def test_with_signing_secret_can_be_scoped_to_integration(self):
        webhook = PaymentLinkWebhookFactory()
        matching = PaymentLinkWebhookFactory(
            integration_id=webhook.integration_id
        )
        PaymentLinkWebhookFactory()

        assert set(
            get_payment_link_webhooks_with_signing_secret(
                webhook.integration_id
            )
        ) == {webhook, matching}

    def test_without_signing_secret_returns_empty_references(self):
        matching = PaymentLinkWebhookFactory(
            without_signing_secret_reference=True
        )
        PaymentLinkWebhookFactory()

        assert list(
            get_payment_link_webhooks_without_signing_secret()
        ) == [matching]

    def test_without_signing_secret_can_be_scoped_to_integration(self):
        webhook = PaymentLinkWebhookFactory(
            without_signing_secret_reference=True
        )
        matching = PaymentLinkWebhookFactory(
            integration_id=webhook.integration_id,
            without_signing_secret_reference=True,
        )
        PaymentLinkWebhookFactory(
            without_signing_secret_reference=True
        )

        assert set(
            get_payment_link_webhooks_without_signing_secret(
                webhook.integration_id
            )
        ) == {webhook, matching}


class TestPaymentLinkWebhookDeliverySelectors:
    def test_recent_success_returns_records_whose_success_is_latest(self):
        recent_success = PaymentLinkWebhookFactory(
            with_recent_success=True
        )
        PaymentLinkWebhookFactory(with_recent_failure=True)

        assert list(
            get_payment_link_webhooks_with_recent_success()
        ) == [recent_success]

    def test_recent_success_includes_success_without_failure(self):
        webhook = PaymentLinkWebhookFactory(
            last_success_at=timezone.now(),
            last_failure_at=None,
        )

        assert webhook in get_payment_link_webhooks_with_recent_success()

    def test_recent_success_excludes_records_without_success(self):
        webhook = PaymentLinkWebhookFactory(
            last_success_at=None,
            last_failure_at=None,
        )

        assert webhook not in get_payment_link_webhooks_with_recent_success()

    def test_recent_success_can_be_scoped_to_integration(self):
        webhook = PaymentLinkWebhookFactory(
            with_recent_success=True
        )
        matching = PaymentLinkWebhookFactory(
            integration_id=webhook.integration_id,
            with_recent_success=True,
        )
        PaymentLinkWebhookFactory(with_recent_success=True)

        assert set(
            get_payment_link_webhooks_with_recent_success(
                webhook.integration_id
            )
        ) == {webhook, matching}

    def test_recent_failure_returns_records_whose_failure_is_latest(self):
        recent_failure = PaymentLinkWebhookFactory(
            with_recent_failure=True
        )
        PaymentLinkWebhookFactory(with_recent_success=True)

        assert list(
            get_payment_link_webhooks_with_recent_failure()
        ) == [recent_failure]

    def test_recent_failure_includes_failure_without_success(self):
        webhook = PaymentLinkWebhookFactory(
            last_failure_at=timezone.now(),
            last_success_at=None,
        )

        assert webhook in get_payment_link_webhooks_with_recent_failure()

    def test_recent_failure_excludes_records_without_failure(self):
        webhook = PaymentLinkWebhookFactory(
            last_failure_at=None,
            last_success_at=None,
        )

        assert webhook not in get_payment_link_webhooks_with_recent_failure()

    def test_recent_failure_can_be_scoped_to_integration(self):
        webhook = PaymentLinkWebhookFactory(
            with_recent_failure=True
        )
        matching = PaymentLinkWebhookFactory(
            integration_id=webhook.integration_id,
            with_recent_failure=True,
        )
        PaymentLinkWebhookFactory(with_recent_failure=True)

        assert set(
            get_payment_link_webhooks_with_recent_failure(
                webhook.integration_id
            )
        ) == {webhook, matching}

    def test_needing_attention_uses_default_failure_threshold(self):
        matching = PaymentLinkWebhookFactory(
            is_enabled=True,
            failure_count=1,
        )
        PaymentLinkWebhookFactory(
            is_enabled=True,
            failure_count=0,
        )
        PaymentLinkWebhookFactory(
            is_enabled=False,
            failure_count=5,
        )

        assert list(
            get_payment_link_webhooks_needing_attention()
        ) == [matching]

    def test_needing_attention_applies_custom_failure_threshold(self):
        matching = PaymentLinkWebhookFactory(
            is_enabled=True,
            failure_count=3,
        )
        PaymentLinkWebhookFactory(
            is_enabled=True,
            failure_count=2,
        )

        assert list(
            get_payment_link_webhooks_needing_attention(
                failure_threshold=3
            )
        ) == [matching]

    def test_needing_attention_can_be_scoped_to_integration(self):
        webhook = PaymentLinkWebhookFactory(
            is_enabled=True,
            failure_count=4,
        )
        matching = PaymentLinkWebhookFactory(
            integration_id=webhook.integration_id,
            is_enabled=True,
            failure_count=5,
        )
        PaymentLinkWebhookFactory(
            is_enabled=True,
            failure_count=5,
        )

        assert set(
            get_payment_link_webhooks_needing_attention(
                integration_id=webhook.integration_id,
                failure_threshold=2,
            )
        ) == {webhook, matching}

    def test_needing_attention_orders_by_failure_count_then_trigger_time(self):
        older_trigger = timezone.now() - timedelta(hours=2)
        newer_trigger = timezone.now() - timedelta(hours=1)

        lower_failure_count = PaymentLinkWebhookFactory(
            is_enabled=True,
            failure_count=2,
            last_triggered_at=newer_trigger,
        )
        higher_failure_count = PaymentLinkWebhookFactory(
            is_enabled=True,
            failure_count=5,
            last_triggered_at=older_trigger,
        )
        same_count_older = PaymentLinkWebhookFactory(
            is_enabled=True,
            failure_count=5,
            last_triggered_at=older_trigger,
        )
        same_count_newer = PaymentLinkWebhookFactory(
            is_enabled=True,
            failure_count=5,
            last_triggered_at=newer_trigger,
        )

        results = list(get_payment_link_webhooks_needing_attention())

        assert results[0] == same_count_newer
        assert results.index(higher_failure_count) < results.index(
            lower_failure_count
        )
        assert results.index(same_count_newer) < results.index(
            same_count_older
        )

    def test_triggered_between_returns_records_within_inclusive_range(self):
        now = timezone.now()
        matching = PaymentLinkWebhookFactory(
            last_triggered_at=now - timedelta(hours=2)
        )
        PaymentLinkWebhookFactory(
            last_triggered_at=now - timedelta(hours=5)
        )
        PaymentLinkWebhookFactory(last_triggered_at=None)

        results = get_payment_link_webhooks_triggered_between(
            start=now - timedelta(hours=3),
            end=now - timedelta(hours=1),
        )

        assert list(results) == [matching]

    def test_triggered_between_can_be_scoped_to_integration(self):
        webhook = PaymentLinkWebhookFactory()
        matching = PaymentLinkWebhookFactory(
            integration_id=webhook.integration_id
        )
        other = PaymentLinkWebhookFactory()
        now = timezone.now()

        PaymentLinkWebhook.objects.filter(
            pk__in=[webhook.pk, matching.pk, other.pk]
        ).update(last_triggered_at=now - timedelta(minutes=30))

        results = get_payment_link_webhooks_triggered_between(
            start=now - timedelta(hours=1),
            end=now,
            integration_id=webhook.integration_id,
        )

        assert set(results) == {webhook, matching}
        assert other not in results


class TestPaymentLinkWebhookCreatorSelector:
    def test_returns_webhooks_created_by_user(self):
        creator_id = uuid.uuid4()
        first = PaymentLinkWebhookFactory(created_by_id=creator_id)
        second = PaymentLinkWebhookFactory(created_by_id=creator_id)
        PaymentLinkWebhookFactory()

        assert set(
            get_payment_link_webhooks_by_creator(creator_id)
        ) == {first, second}

    def test_accepts_string_creator_uuid(self):
        creator_id = uuid.uuid4()
        webhook = PaymentLinkWebhookFactory(created_by_id=creator_id)

        assert webhook in get_payment_link_webhooks_by_creator(
            str(creator_id)
        )

    def test_returns_empty_queryset_when_creator_has_no_webhooks(self):
        PaymentLinkWebhookFactory()

        assert not get_payment_link_webhooks_by_creator(
            uuid.uuid4()
        ).exists()


class TestPaymentLinkWebhookAggregateSelectors:
    def test_count_returns_total_number_of_webhooks(self):
        PaymentLinkWebhookFactory()
        PaymentLinkWebhookFactory()
        PaymentLinkWebhookFactory()

        assert get_payment_link_webhook_count() == 3

    def test_count_returns_zero_when_no_records_match(self):
        PaymentLinkWebhookFactory()

        assert get_payment_link_webhook_count(
            integration_id=uuid.uuid4()
        ) == 0

    def test_count_filters_by_integration(self):
        webhook = PaymentLinkWebhookFactory()
        PaymentLinkWebhookFactory(
            integration_id=webhook.integration_id
        )
        PaymentLinkWebhookFactory()

        assert get_payment_link_webhook_count(
            integration_id=webhook.integration_id
        ) == 2

    def test_count_filters_by_payment_link(self):
        webhook = PaymentLinkWebhookFactory()
        other = PaymentLinkWebhookFactory()

        count = get_payment_link_webhook_count(
            payment_link_id=webhook.integration.payment_link_id
        )

        assert count >= 1
        assert other.integration.payment_link_id != (
            webhook.integration.payment_link_id
        )

    def test_count_filters_by_status(self):
        webhook = PaymentLinkWebhookFactory(
            status=PaymentLinkWebhook.Status.PENDING
        )
        PaymentLinkWebhookFactory(
            status=PaymentLinkWebhook.Status.FAILED
        )

        assert get_payment_link_webhook_count(
            status=PaymentLinkWebhook.Status.PENDING
        ) == 1

    def test_count_filters_by_enabled_state(self):
        PaymentLinkWebhookFactory(is_enabled=True)
        PaymentLinkWebhookFactory(is_enabled=False)

        assert get_payment_link_webhook_count(is_enabled=False) == 1

    def test_count_filters_by_provider(self):
        webhook = PaymentLinkWebhookFactory()

        assert get_payment_link_webhook_count(
            integration_id=webhook.integration_id,
            provider=webhook.integration.provider,
        ) == 1

    def test_count_combines_filters(self):
        webhook = PaymentLinkWebhookFactory(
            status=PaymentLinkWebhook.Status.PENDING,
            is_enabled=True,
        )
        PaymentLinkWebhookFactory(
            integration_id=webhook.integration_id,
            status=PaymentLinkWebhook.Status.FAILED,
            is_enabled=True,
        )
        PaymentLinkWebhookFactory(
            integration_id=webhook.integration_id,
            status=PaymentLinkWebhook.Status.PENDING,
            is_enabled=False,
        )

        assert get_payment_link_webhook_count(
            integration_id=webhook.integration_id,
            status=PaymentLinkWebhook.Status.PENDING,
            is_enabled=True,
            provider=webhook.integration.provider,
        ) == 1

    def test_event_types_returns_distinct_configured_json_lists(self):
        integration_id = PaymentLinkWebhookFactory().integration_id
        first_events = [
            PaymentLinkWebhook.EventType.PAYMENT_CREATED
        ]
        second_events = [
            PaymentLinkWebhook.EventType.PAYMENT_FAILED
        ]

        PaymentLinkWebhookFactory(
            integration_id=integration_id,
            event_types=first_events,
        )
        PaymentLinkWebhookFactory(
            integration_id=integration_id,
            event_types=first_events,
        )
        PaymentLinkWebhookFactory(
            integration_id=integration_id,
            event_types=second_events,
        )

        results = list(
            get_payment_link_webhook_event_types(integration_id)
        )

        assert results.count(first_events) == 1
        assert results.count(second_events) == 1
        assert len(results) == 2

    def test_event_types_can_be_limited_to_active_webhooks(self):
        active = PaymentLinkWebhookFactory(active=True)
        inactive = PaymentLinkWebhookFactory(
            integration_id=active.integration_id,
            event_types=[PaymentLinkWebhook.EventType.PAYMENT_FAILED],
        )

        results = list(
            get_payment_link_webhook_event_types(
                active.integration_id,
                active_only=True,
            )
        )

        assert active.event_types in results
        assert inactive.event_types not in results

    def test_event_types_returns_empty_queryset_for_unknown_integration(self):
        assert not get_payment_link_webhook_event_types(
            uuid.uuid4()
        ).exists()

    def test_providers_returns_distinct_provider_values(self):
        webhook = PaymentLinkWebhookFactory()
        payment_link_id = webhook.integration.payment_link_id

        results = list(
            get_payment_link_webhook_providers(payment_link_id)
        )

        assert webhook.integration.provider in results
        assert len(results) == len(set(results))

    def test_providers_returns_empty_queryset_for_unknown_payment_link(self):
        assert not get_payment_link_webhook_providers(
            uuid.uuid4()
        ).exists()


class TestPaymentLinkWebhookExistenceSelectors:
    def test_payment_link_has_active_webhook_returns_true(self):
        webhook = PaymentLinkWebhookFactory(active=True)

        assert payment_link_has_active_webhook(
            webhook.integration.payment_link_id
        ) is True

    def test_payment_link_has_active_webhook_returns_false_without_active_webhook(
        self,
    ):
        webhook = PaymentLinkWebhookFactory()

        assert payment_link_has_active_webhook(
            webhook.integration.payment_link_id
        ) is False

    def test_payment_link_has_active_webhook_filters_by_provider(self):
        webhook = PaymentLinkWebhookFactory(active=True)

        assert payment_link_has_active_webhook(
            webhook.integration.payment_link_id,
            provider=webhook.integration.provider,
        )

    def test_payment_link_has_active_webhook_filters_by_event(self):
        event_type = PaymentLinkWebhook.EventType.PAYMENT_SUCCESSFUL
        webhook = PaymentLinkWebhookFactory(
            active=True,
            event_types=[event_type],
        )

        assert payment_link_has_active_webhook(
            webhook.integration.payment_link_id,
            event_type=event_type,
        )

    def test_payment_link_has_active_webhook_returns_false_for_unsubscribed_event(
        self,
    ):
        webhook = PaymentLinkWebhookFactory(
            active=True,
            event_types=[PaymentLinkWebhook.EventType.PAYMENT_CREATED],
        )

        assert not payment_link_has_active_webhook(
            webhook.integration.payment_link_id,
            event_type=PaymentLinkWebhook.EventType.PAYMENT_REFUNDED,
        )

    def test_payment_link_has_active_webhook_matches_custom_subscription(
        self,
    ):
        webhook = PaymentLinkWebhookFactory(
            active=True,
            custom_events=True,
        )

        assert payment_link_has_active_webhook(
            webhook.integration.payment_link_id,
            event_type=PaymentLinkWebhook.EventType.PAYMENT_REFUNDED,
        )

    def test_integration_has_active_webhook_returns_true(self):
        webhook = PaymentLinkWebhookFactory(active=True)

        assert integration_has_active_webhook(
            webhook.integration_id
        ) is True

    def test_integration_has_active_webhook_returns_false_without_match(self):
        webhook = PaymentLinkWebhookFactory()

        assert integration_has_active_webhook(
            webhook.integration_id
        ) is False

    def test_integration_has_active_webhook_filters_by_event(self):
        webhook = PaymentLinkWebhookFactory(
            active=True,
            event_types=[PaymentLinkWebhook.EventType.PAYMENT_CREATED],
        )

        assert integration_has_active_webhook(
            webhook.integration_id,
            event_type=PaymentLinkWebhook.EventType.PAYMENT_CREATED,
        )

        assert not integration_has_active_webhook(
            webhook.integration_id,
            event_type=PaymentLinkWebhook.EventType.PAYMENT_REFUNDED,
        )

    def test_integration_has_active_webhook_matches_custom_subscription(self):
        webhook = PaymentLinkWebhookFactory(
            active=True,
            custom_events=True,
        )

        assert integration_has_active_webhook(
            webhook.integration_id,
            event_type=PaymentLinkWebhook.EventType.PAYMENT_REFUNDED,
        )


class TestPaymentLinkWebhookQueryConditions:
    def test_search_condition_matches_name(self):
        marker = f"search-{uuid.uuid4().hex}"
        webhook = PaymentLinkWebhookFactory(name=marker)

        assert get_payment_link_webhook_queryset().filter(
            models_q_search(marker),
            pk=webhook.pk,
        ).exists()

    def test_search_condition_matches_endpoint_url(self):
        marker = f"endpoint-{uuid.uuid4().hex}"
        webhook = PaymentLinkWebhookFactory(
            endpoint_url=f"https://example.test/{marker}"
        )

        assert get_payment_link_webhook_queryset().filter(
            models_q_search(marker),
            pk=webhook.pk,
        ).exists()

    def test_search_condition_matches_last_error(self):
        marker = f"error-{uuid.uuid4().hex}"
        webhook = PaymentLinkWebhookFactory(last_error=marker)

        assert get_payment_link_webhook_queryset().filter(
            models_q_search(marker),
            pk=webhook.pk,
        ).exists()

    def test_search_condition_matches_signing_secret_reference(self):
        marker = f"secret-reference-{uuid.uuid4().hex}"
        webhook = PaymentLinkWebhookFactory(
            signing_secret_reference=marker
        )

        assert get_payment_link_webhook_queryset().filter(
            models_q_search(marker),
            pk=webhook.pk,
        ).exists()

    def test_unexpired_condition_includes_null_expiration(self):
        webhook = PaymentLinkWebhookFactory(expires_at=None)

        assert get_payment_link_webhook_queryset().filter(
            models_q_unexpired(timezone.now()),
            pk=webhook.pk,
        ).exists()

    def test_unexpired_condition_includes_future_expiration(self):
        webhook = PaymentLinkWebhookFactory(
            expires_at=timezone.now() + timedelta(days=1)
        )

        assert get_payment_link_webhook_queryset().filter(
            models_q_unexpired(timezone.now()),
            pk=webhook.pk,
        ).exists()

    def test_unexpired_condition_excludes_past_expiration(self):
        webhook = PaymentLinkWebhookFactory(
            expires_at=timezone.now() - timedelta(seconds=1)
        )

        assert not get_payment_link_webhook_queryset().filter(
            models_q_unexpired(timezone.now()),
            pk=webhook.pk,
        ).exists()

    def test_integration_unexpired_condition_includes_null_expiration(self):
        webhook = PaymentLinkWebhookFactory()
        integration = webhook.integration
        integration.expires_at = None
        integration.save(update_fields=["expires_at"])

        assert get_payment_link_webhook_queryset().filter(
            models_q_integration_unexpired(timezone.now()),
            pk=webhook.pk,
        ).exists()

    def test_integration_unexpired_condition_includes_future_expiration(self):
        webhook = PaymentLinkWebhookFactory()
        integration = webhook.integration
        integration.expires_at = timezone.now() + timedelta(days=1)
        integration.save(update_fields=["expires_at"])

        assert get_payment_link_webhook_queryset().filter(
            models_q_integration_unexpired(timezone.now()),
            pk=webhook.pk,
        ).exists()

    def test_integration_unexpired_condition_excludes_past_expiration(self):
        webhook = PaymentLinkWebhookFactory()
        integration = webhook.integration
        integration.expires_at = timezone.now() - timedelta(seconds=1)
        integration.save(update_fields=["expires_at"])

        assert not get_payment_link_webhook_queryset().filter(
            models_q_integration_unexpired(timezone.now()),
            pk=webhook.pk,
        ).exists()