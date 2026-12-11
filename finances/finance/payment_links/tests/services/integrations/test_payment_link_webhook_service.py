from __future__ import annotations

from datetime import timedelta
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_links.models.integrations.payment_link_webhook import (
    PaymentLinkWebhook,
)
from core.finance.payment_links.services.integrations.payment_link_webhook_service import (
    PaymentLinkWebhookConfigurationError,
    PaymentLinkWebhookStateError,
    activate_payment_link_webhook,
    count_payment_link_webhooks,
    create_payment_link_webhook,
    deactivate_payment_link_webhook,
    delete_payment_link_webhook,
    get_payment_link_webhook,
    get_payment_link_webhook_or_raise,
    integration_has_operational_webhook,
    list_active_payment_link_webhooks,
    list_enabled_payment_link_webhooks,
    list_expired_payment_link_webhooks,
    list_expiring_payment_link_webhooks,
    list_failed_payment_link_webhooks,
    list_inactive_payment_link_webhooks,
    list_payment_link_webhook_event_types,
    list_payment_link_webhook_providers,
    list_payment_link_webhooks,
    list_payment_link_webhooks_by_creator,
    list_payment_link_webhooks_for_integration,
    list_payment_link_webhooks_for_payment_link,
    list_payment_link_webhooks_needing_attention,
    list_payment_link_webhooks_triggered_between,
    list_payment_link_webhooks_with_event,
    list_payment_link_webhooks_with_recent_failure,
    list_payment_link_webhooks_with_recent_success,
    list_payment_link_webhooks_with_signing_secret,
    list_payment_link_webhooks_with_subscriptions,
    list_payment_link_webhooks_without_signing_secret,
    list_payment_link_webhooks_without_subscriptions,
    list_pending_payment_link_webhooks,
    list_revoked_payment_link_webhooks,
    payment_link_has_operational_webhook,
    record_payment_link_webhook_failure,
    record_payment_link_webhook_success,
    reset_payment_link_webhook_failure_count,
    revoke_payment_link_webhook,
    update_payment_link_webhook,
)
from core.finance.payment_links.tests.factories.payment_link_integration_factory import (
    PaymentLinkIntegrationFactory,
)
from core.finance.payment_links.tests.factories.payment_link_webhook_factory import (
    PaymentLinkWebhookFactory,
)


pytestmark = pytest.mark.django_db


def make_webhook(**kwargs) -> PaymentLinkWebhook:
    """Create a webhook with a unique, valid endpoint URL."""
    kwargs.setdefault(
        "endpoint_url",
        f"https://example.com/webhooks/payment-links/{uuid4()}",
    )
    return PaymentLinkWebhookFactory.create(**kwargs)


class TestCreatePaymentLinkWebhook:
    def test_creates_webhook_with_supplied_configuration(self):
        integration = PaymentLinkIntegrationFactory.create()
        creator_id = uuid4()
        event_types = [
            PaymentLinkWebhook.EventType.PAYMENT_SUCCESSFUL,
            PaymentLinkWebhook.EventType.PAYMENT_FAILED,
        ]
        headers = {"Content-Type": "application/json"}
        metadata = {"environment": "test"}

        webhook = create_payment_link_webhook(
            integration=integration,
            name="Payment notifications",
            endpoint_url="https://example.com/payment-events",
            event_types=event_types,
            signing_secret_reference="secrets/payment-webhook-key",
            headers=headers,
            timeout_seconds=20,
            max_retries=7,
            retry_interval_seconds=90,
            created_by_id=creator_id,
            metadata=metadata,
        )

        assert webhook.pk is not None
        assert webhook.integration == integration
        assert webhook.name == "Payment notifications"
        assert webhook.endpoint_url == "https://example.com/payment-events"
        assert webhook.event_types == event_types
        assert webhook.signing_secret_reference == "secrets/payment-webhook-key"
        assert webhook.headers == headers
        assert webhook.timeout_seconds == 20
        assert webhook.max_retries == 7
        assert webhook.retry_interval_seconds == 90
        assert webhook.created_by_id == creator_id
        assert webhook.metadata == metadata
        assert webhook.status == PaymentLinkWebhook.Status.PENDING
        assert webhook.is_enabled is True

    def test_uses_empty_collections_for_omitted_optional_json_fields(self):
        integration = PaymentLinkIntegrationFactory.create()

        webhook = create_payment_link_webhook(
            integration=integration,
            name="Default webhook",
            endpoint_url="https://example.com/default-webhook",
        )

        assert webhook.event_types == []
        assert webhook.headers == {}
        assert webhook.metadata == {}

    def test_can_create_an_active_webhook(self):
        integration = PaymentLinkIntegrationFactory.create(active=True)

        webhook = create_payment_link_webhook(
            integration=integration,
            name="Active webhook",
            endpoint_url="https://example.com/active-webhook",
            activate=True,
        )

        assert webhook.status == PaymentLinkWebhook.Status.ACTIVE
        assert webhook.activated_at is not None
        assert webhook.revoked_at is None
        assert webhook.is_enabled is True

    def test_can_create_active_webhook_with_explicitly_disabled_delivery(self):
        integration = PaymentLinkIntegrationFactory.create(active=True)

        webhook = create_payment_link_webhook(
            integration=integration,
            name="Disabled active webhook",
            endpoint_url="https://example.com/disabled-active-webhook",
            is_enabled=False,
            activate=True,
        )

        assert webhook.status == PaymentLinkWebhook.Status.ACTIVE
        assert webhook.activated_at is not None
        assert webhook.is_enabled is True

    def test_rejects_invalid_event_subscriptions(self):
        integration = PaymentLinkIntegrationFactory.create()

        with pytest.raises(PaymentLinkWebhookConfigurationError):
            create_payment_link_webhook(
                integration=integration,
                name="Invalid webhook",
                endpoint_url="https://example.com/invalid-events",
                event_types=[
                    PaymentLinkWebhook.EventType.PAYMENT_SUCCESSFUL,
                    PaymentLinkWebhook.EventType.PAYMENT_SUCCESSFUL,
                ],
            )

    def test_rejects_invalid_timeout(self):
        integration = PaymentLinkIntegrationFactory.create()

        with pytest.raises(PaymentLinkWebhookConfigurationError):
            create_payment_link_webhook(
                integration=integration,
                name="Invalid timeout webhook",
                endpoint_url="https://example.com/invalid-timeout",
                timeout_seconds=0,
            )

    def test_rejects_invalid_endpoint_url(self):
        integration = PaymentLinkIntegrationFactory.create()

        with pytest.raises(PaymentLinkWebhookConfigurationError):
            create_payment_link_webhook(
                integration=integration,
                name="Invalid endpoint webhook",
                endpoint_url="not-a-valid-url",
            )

    def test_does_not_persist_a_plaintext_signing_secret_argument(self):
        integration = PaymentLinkIntegrationFactory.create()

        webhook = create_payment_link_webhook(
            integration=integration,
            name="Secret reference webhook",
            endpoint_url="https://example.com/secret-reference",
            signing_secret_reference="vault://payment-links/webhook-key",
        )

        assert webhook.signing_secret_reference == (
            "vault://payment-links/webhook-key"
        )
        assert not hasattr(webhook, "signing_secret")


class TestUpdatePaymentLinkWebhook:
    def test_updates_configurable_fields(self):
        webhook = make_webhook()

        updated = update_payment_link_webhook(
            webhook.pk,
            name="Updated webhook",
            endpoint_url="https://example.com/updated",
            event_types=[PaymentLinkWebhook.EventType.PAYMENT_CREATED],
            signing_secret_reference="secrets/updated-key",
            headers={"X-Webhook-Version": "2"},
            timeout_seconds=25,
            max_retries=8,
            retry_interval_seconds=120,
            metadata={"revision": 2},
        )

        webhook.refresh_from_db()

        assert updated.pk == webhook.pk
        assert webhook.name == "Updated webhook"
        assert webhook.endpoint_url == "https://example.com/updated"
        assert webhook.event_types == [
            PaymentLinkWebhook.EventType.PAYMENT_CREATED
        ]
        assert webhook.signing_secret_reference == "secrets/updated-key"
        assert webhook.headers == {"X-Webhook-Version": "2"}
        assert webhook.timeout_seconds == 25
        assert webhook.max_retries == 8
        assert webhook.retry_interval_seconds == 120
        assert webhook.metadata == {"revision": 2}

    def test_leaves_unsupplied_fields_unchanged(self):
        webhook = make_webhook(
            name="Original name",
            headers={"X-Original": "yes"},
            metadata={"original": True},
        )
        original_endpoint = webhook.endpoint_url
        original_event_types = webhook.event_types

        update_payment_link_webhook(webhook.pk, name="Changed name")

        webhook.refresh_from_db()

        assert webhook.name == "Changed name"
        assert webhook.endpoint_url == original_endpoint
        assert webhook.event_types == original_event_types
        assert webhook.headers == {"X-Original": "yes"}
        assert webhook.metadata == {"original": True}

    def test_can_clear_expiration_date_explicitly(self):
        webhook = make_webhook(
            expires_at=timezone.now() + timedelta(days=10)
        )

        update_payment_link_webhook(
            webhook.pk,
            expires_at=None,
            update_expires_at=True,
        )

        webhook.refresh_from_db()

        assert webhook.expires_at is None

    def test_does_not_change_expiration_when_update_flag_is_false(self):
        expiration = timezone.now() + timedelta(days=10)
        webhook = make_webhook(expires_at=expiration)

        update_payment_link_webhook(
            webhook.pk,
            expires_at=timezone.now() + timedelta(days=20),
        )

        webhook.refresh_from_db()

        assert webhook.expires_at == expiration

    def test_rejects_invalid_configuration(self):
        webhook = make_webhook()

        with pytest.raises(PaymentLinkWebhookConfigurationError):
            update_payment_link_webhook(
                webhook.pk,
                event_types=[
                    PaymentLinkWebhook.EventType.PAYMENT_FAILED,
                    PaymentLinkWebhook.EventType.PAYMENT_FAILED,
                ],
            )

        webhook.refresh_from_db()
        assert webhook.event_types != [
            PaymentLinkWebhook.EventType.PAYMENT_FAILED,
            PaymentLinkWebhook.EventType.PAYMENT_FAILED,
        ]

    def test_rejects_updates_to_revoked_webhook(self):
        webhook = make_webhook(revoked=True)

        with pytest.raises(PaymentLinkWebhookStateError):
            update_payment_link_webhook(
                webhook.pk,
                name="Attempted update",
            )

    def test_does_not_change_lifecycle_or_delivery_fields(self):
        webhook = make_webhook(
            failure_count=4,
            success_count=3,
        )
        original_status = webhook.status
        original_enabled = webhook.is_enabled
        original_failure_count = webhook.failure_count
        original_success_count = webhook.success_count

        update_payment_link_webhook(
            webhook.pk,
            name="Configuration updated",
        )

        webhook.refresh_from_db()

        assert webhook.status == original_status
        assert webhook.is_enabled == original_enabled
        assert webhook.failure_count == original_failure_count
        assert webhook.success_count == original_success_count


class TestPaymentLinkWebhookLifecycle:
    def test_activates_pending_webhook(self):
        webhook = make_webhook()
        activated_at = timezone.now() - timedelta(minutes=2)

        result = activate_payment_link_webhook(
            webhook.pk,
            activated_at=activated_at,
        )

        webhook.refresh_from_db()

        assert result.pk == webhook.pk
        assert webhook.status == PaymentLinkWebhook.Status.ACTIVE
        assert webhook.activated_at == activated_at
        assert webhook.revoked_at is None
        assert webhook.is_enabled is True

    def test_activation_uses_current_time_when_timestamp_is_omitted(self):
        webhook = make_webhook()

        result = activate_payment_link_webhook(webhook.pk)

        assert result.status == PaymentLinkWebhook.Status.ACTIVE
        assert result.activated_at is not None

    def test_activation_clears_previous_revocation_timestamp_when_not_revoked_status(
        self,
    ):
        webhook = make_webhook(
            status=PaymentLinkWebhook.Status.INACTIVE,
            revoked_at=timezone.now() - timedelta(days=1),
            is_enabled=False,
        )

        result = activate_payment_link_webhook(webhook.pk)

        assert result.status == PaymentLinkWebhook.Status.ACTIVE
        assert result.revoked_at is None
        assert result.is_enabled is True

    def test_cannot_activate_expired_webhook(self):
        webhook = make_webhook(
            expires_at=timezone.now() - timedelta(seconds=1)
        )

        with pytest.raises(PaymentLinkWebhookStateError):
            activate_payment_link_webhook(webhook.pk)

        webhook.refresh_from_db()
        assert webhook.status == PaymentLinkWebhook.Status.PENDING

    def test_cannot_activate_revoked_webhook(self):
        webhook = make_webhook(revoked=True)

        with pytest.raises(PaymentLinkWebhookStateError):
            activate_payment_link_webhook(webhook.pk)

        webhook.refresh_from_db()
        assert webhook.status == PaymentLinkWebhook.Status.REVOKED

    def test_deactivates_webhook_without_changing_status(self):
        webhook = make_webhook(active=True)

        result = deactivate_payment_link_webhook(webhook.pk)

        webhook.refresh_from_db()

        assert result.pk == webhook.pk
        assert webhook.is_enabled is False
        assert webhook.status == PaymentLinkWebhook.Status.ACTIVE
        assert webhook.revoked_at is None

    def test_cannot_deactivate_revoked_webhook(self):
        webhook = make_webhook(revoked=True)

        with pytest.raises(PaymentLinkWebhookStateError):
            deactivate_payment_link_webhook(webhook.pk)

    def test_revokes_webhook_and_disables_delivery(self):
        webhook = make_webhook(active=True)
        revoked_at = timezone.now()

        result = revoke_payment_link_webhook(
            webhook.pk,
            revoked_at=revoked_at,
        )

        webhook.refresh_from_db()

        assert result.pk == webhook.pk
        assert webhook.status == PaymentLinkWebhook.Status.REVOKED
        assert webhook.revoked_at == revoked_at
        assert webhook.is_enabled is False

    def test_revoke_uses_current_time_when_timestamp_is_omitted(self):
        webhook = make_webhook()

        result = revoke_payment_link_webhook(webhook.pk)

        assert result.status == PaymentLinkWebhook.Status.REVOKED
        assert result.revoked_at is not None
        assert result.is_enabled is False

    def test_revoking_already_revoked_webhook_is_idempotent(self):
        webhook = make_webhook(revoked=True)
        original_revoked_at = webhook.revoked_at

        result = revoke_payment_link_webhook(webhook.pk)

        webhook.refresh_from_db()

        assert result.pk == webhook.pk
        assert webhook.revoked_at == original_revoked_at
        assert webhook.status == PaymentLinkWebhook.Status.REVOKED


class TestPaymentLinkWebhookDeliveryRecording:
    def test_records_successful_delivery(self):
        webhook = make_webhook()
        occurred_at = timezone.now()

        result = record_payment_link_webhook_success(
            webhook.pk,
            occurred_at=occurred_at,
            http_status_code=200,
        )

        webhook.refresh_from_db()

        assert result.pk == webhook.pk
        assert webhook.last_triggered_at == occurred_at
        assert webhook.last_success_at == occurred_at
        assert webhook.last_http_status_code == 200
        assert webhook.last_error == ""
        assert webhook.success_count == 1

    def test_success_recording_increments_existing_count_and_clears_error(self):
        webhook = make_webhook(
            success_count=4,
            last_error="Previous delivery failure",
        )

        record_payment_link_webhook_success(
            webhook.pk,
            http_status_code=204,
        )

        webhook.refresh_from_db()

        assert webhook.success_count == 5
        assert webhook.last_error == ""
        assert webhook.last_http_status_code == 204
        assert webhook.last_success_at is not None

    def test_success_recording_uses_current_time_when_omitted(self):
        webhook = make_webhook()

        record_payment_link_webhook_success(webhook.pk)

        webhook.refresh_from_db()

        assert webhook.last_triggered_at is not None
        assert webhook.last_success_at is not None

    def test_records_failed_delivery(self):
        webhook = make_webhook()
        occurred_at = timezone.now()

        result = record_payment_link_webhook_failure(
            webhook.pk,
            "Remote endpoint returned an error.",
            occurred_at=occurred_at,
            http_status_code=500,
        )

        webhook.refresh_from_db()

        assert result.pk == webhook.pk
        assert webhook.last_triggered_at == occurred_at
        assert webhook.last_failure_at == occurred_at
        assert webhook.last_http_status_code == 500
        assert webhook.last_error == "Remote endpoint returned an error."
        assert webhook.failure_count == 1

    def test_failure_recording_converts_error_to_string(self):
        webhook = make_webhook()

        record_payment_link_webhook_failure(
            webhook.pk,
            RuntimeError("Connection failed"),
        )

        webhook.refresh_from_db()

        assert webhook.last_error == "Connection failed"

    def test_failure_recording_increments_existing_count(self):
        webhook = make_webhook(failure_count=3)

        record_payment_link_webhook_failure(
            webhook.pk,
            "Another delivery failure",
        )

        webhook.refresh_from_db()

        assert webhook.failure_count == 4

    def test_failure_recording_uses_current_time_when_omitted(self):
        webhook = make_webhook()

        record_payment_link_webhook_failure(
            webhook.pk,
            "Delivery failed",
        )

        webhook.refresh_from_db()

        assert webhook.last_triggered_at is not None
        assert webhook.last_failure_at is not None

    def test_cannot_record_success_for_revoked_webhook(self):
        webhook = make_webhook(revoked=True)

        with pytest.raises(PaymentLinkWebhookStateError):
            record_payment_link_webhook_success(webhook.pk)

    def test_cannot_record_failure_for_revoked_webhook(self):
        webhook = make_webhook(revoked=True)

        with pytest.raises(PaymentLinkWebhookStateError):
            record_payment_link_webhook_failure(
                webhook.pk,
                "Delivery failed",
            )

    def test_resets_failure_count(self):
        webhook = make_webhook(failure_count=9)

        result = reset_payment_link_webhook_failure_count(webhook.pk)

        webhook.refresh_from_db()

        assert result.pk == webhook.pk
        assert webhook.failure_count == 0

    def test_resets_failure_count_without_changing_delivery_history(self):
        triggered_at = timezone.now() - timedelta(minutes=5)
        webhook = make_webhook(
            failure_count=8,
            success_count=3,
            last_triggered_at=triggered_at,
            last_failure_at=triggered_at,
            last_error="Previous error",
        )

        reset_payment_link_webhook_failure_count(webhook.pk)

        webhook.refresh_from_db()

        assert webhook.failure_count == 0
        assert webhook.success_count == 3
        assert webhook.last_triggered_at == triggered_at
        assert webhook.last_failure_at == triggered_at
        assert webhook.last_error == "Previous error"


class TestDeletePaymentLinkWebhook:
    def test_deletes_existing_webhook(self):
        webhook = make_webhook()
        webhook_id = webhook.pk

        result = delete_payment_link_webhook(webhook_id)

        assert result is None
        assert not PaymentLinkWebhook.objects.filter(pk=webhook_id).exists()

    def test_raises_for_missing_webhook(self):
        with pytest.raises(PaymentLinkWebhook.DoesNotExist):
            delete_payment_link_webhook(uuid4())


class TestGetPaymentLinkWebhook:
    def test_returns_existing_webhook(self):
        webhook = make_webhook()

        result = get_payment_link_webhook(webhook.pk)

        assert result == webhook

    def test_returns_none_for_missing_webhook(self):
        assert get_payment_link_webhook(uuid4()) is None

    def test_get_or_raise_returns_existing_webhook(self):
        webhook = make_webhook()

        result = get_payment_link_webhook_or_raise(webhook.pk)

        assert result == webhook

    def test_get_or_raise_raises_for_missing_webhook(self):
        with pytest.raises(PaymentLinkWebhook.DoesNotExist):
            get_payment_link_webhook_or_raise(uuid4())


class TestListPaymentLinkWebhooks:
    def test_lists_all_webhooks(self):
        first = make_webhook()
        second = make_webhook()

        results = list(list_payment_link_webhooks())

        assert first in results
        assert second in results

    def test_filters_by_integration(self):
        integration = PaymentLinkIntegrationFactory.create()
        matching = make_webhook(integration=integration)
        make_webhook()

        results = list(
            list_payment_link_webhooks_for_integration(integration.pk)
        )

        assert results == [matching]

    def test_filters_integration_results_by_status_and_enabled(self):
        integration = PaymentLinkIntegrationFactory.create()
        matching = make_webhook(
            integration=integration,
            status=PaymentLinkWebhook.Status.PENDING,
            is_enabled=True,
        )
        make_webhook(
            integration=integration,
            status=PaymentLinkWebhook.Status.FAILED,
            is_enabled=True,
        )
        make_webhook(
            integration=integration,
            status=PaymentLinkWebhook.Status.PENDING,
            is_enabled=False,
        )

        results = list(
            list_payment_link_webhooks_for_integration(
                integration.pk,
                status=PaymentLinkWebhook.Status.PENDING,
                is_enabled=True,
            )
        )

        assert results == [matching]

    def test_filters_by_payment_link(self):
        webhook = make_webhook()
        payment_link_id = webhook.integration.payment_link_id
        unrelated = make_webhook()

        results = list(
            list_payment_link_webhooks_for_payment_link(payment_link_id)
        )

        assert webhook in results
        assert unrelated not in results

    def test_filters_by_enabled_state(self):
        enabled = make_webhook(is_enabled=True)
        make_webhook(is_enabled=False)

        results = list(list_enabled_payment_link_webhooks())

        assert enabled in results
        assert all(item.is_enabled for item in results)

    def test_filters_by_status(self):
        pending = make_webhook(status=PaymentLinkWebhook.Status.PENDING)
        make_webhook(status=PaymentLinkWebhook.Status.FAILED)

        results = list(list_pending_payment_link_webhooks())

        assert pending in results
        assert all(
            item.status == PaymentLinkWebhook.Status.PENDING
            for item in results
        )

    def test_lists_failed_webhooks(self):
        failed = make_webhook(status=PaymentLinkWebhook.Status.FAILED)
        make_webhook(status=PaymentLinkWebhook.Status.PENDING)

        results = list(list_failed_payment_link_webhooks())

        assert failed in results
        assert all(
            item.status == PaymentLinkWebhook.Status.FAILED
            for item in results
        )

    def test_lists_revoked_webhooks(self):
        revoked = make_webhook(revoked=True)
        make_webhook()

        results = list(list_revoked_payment_link_webhooks())

        assert revoked in results
        assert all(
            item.status == PaymentLinkWebhook.Status.REVOKED
            for item in results
        )

    def test_lists_inactive_webhooks(self):
        inactive = make_webhook(
            status=PaymentLinkWebhook.Status.INACTIVE
        )
        make_webhook()

        results = list(list_inactive_payment_link_webhooks())

        assert inactive in results
        assert all(
            item.status == PaymentLinkWebhook.Status.INACTIVE
            for item in results
        )

    def test_filters_by_creator(self):
        creator_id = uuid4()
        matching = make_webhook(created_by_id=creator_id)
        make_webhook(created_by_id=uuid4())

        results = list(list_payment_link_webhooks_by_creator(creator_id))

        assert results == [matching]

    def test_filters_by_endpoint_url(self):
        matching = make_webhook(
            endpoint_url="https://example.com/exact-endpoint"
        )
        make_webhook()

        results = list(
            list_payment_link_webhooks(
                endpoint_url="https://example.com/exact-endpoint"
            )
        )

        assert results == [matching]

    def test_filters_by_search_term(self):
        matching = make_webhook(name="Unique webhook search phrase")
        make_webhook(name="Unrelated webhook")

        results = list(
            list_payment_link_webhooks(search="Unique webhook search phrase")
        )

        assert matching in results
        assert all(
            "Unique webhook search phrase" in item.name
            for item in results
        )

    def test_filters_by_signing_secret_reference(self):
        matching = make_webhook(
            signing_secret_reference="secrets/payment-webhook"
        )
        make_webhook(signing_secret_reference="")

        results = list(
            list_payment_link_webhooks(
                has_signing_secret_reference=True
            )
        )

        assert matching in results
        assert all(item.signing_secret_reference for item in results)

    def test_filters_by_missing_signing_secret_reference(self):
        matching = make_webhook(signing_secret_reference="")
        make_webhook(
            signing_secret_reference="secrets/payment-webhook"
        )

        results = list(
            list_payment_link_webhooks(
                has_signing_secret_reference=False
            )
        )

        assert matching in results
        assert all(not item.signing_secret_reference for item in results)

    def test_filters_by_subscriptions(self):
        matching = make_webhook(
            event_types=[PaymentLinkWebhook.EventType.PAYMENT_CREATED]
        )
        make_webhook(event_types=[])

        results = list(
            list_payment_link_webhooks_with_subscriptions()
        )

        assert matching in results
        assert all(item.event_types for item in results)

    def test_filters_without_subscriptions(self):
        matching = make_webhook(event_types=[])
        make_webhook(
            event_types=[PaymentLinkWebhook.EventType.PAYMENT_CREATED]
        )

        results = list(
            list_payment_link_webhooks_without_subscriptions()
        )

        assert matching in results
        assert all(not item.event_types for item in results)

    def test_filters_by_created_date_range(self):
        lower_bound = timezone.now() - timedelta(days=1)
        upper_bound = timezone.now() + timedelta(days=1)
        matching = make_webhook()

        results = list(
            list_payment_link_webhooks(
                created_after=lower_bound,
                created_before=upper_bound,
            )
        )

        assert matching in results

    def test_filters_by_triggered_date_range(self):
        start = timezone.now() - timedelta(hours=2)
        end = timezone.now() + timedelta(hours=2)
        matching = make_webhook(
            last_triggered_at=timezone.now(),
        )
        make_webhook(last_triggered_at=None)

        results = list(
            list_payment_link_webhooks_triggered_between(
                start=start,
                end=end,
            )
        )

        assert matching in results

    def test_rejects_reversed_triggered_date_range(self):
        with pytest.raises(ValueError, match="start datetime"):
            list_payment_link_webhooks_triggered_between(
                start=timezone.now(),
                end=timezone.now() - timedelta(days=1),
            )

    def test_applies_explicit_ordering(self):
        first = make_webhook(name="A webhook")
        second = make_webhook(name="Z webhook")

        results = list(
            list_payment_link_webhooks(ordering=("name",))
        )

        assert results.index(first) < results.index(second)

    def test_count_returns_matching_number(self):
        integration = PaymentLinkIntegrationFactory.create()
        make_webhook(integration=integration)
        make_webhook(integration=integration)
        make_webhook()

        assert count_payment_link_webhooks(
            integration_id=integration.pk
        ) == 2

    def test_count_supports_status_and_enabled_filters(self):
        integration = PaymentLinkIntegrationFactory.create()
        make_webhook(
            integration=integration,
            status=PaymentLinkWebhook.Status.PENDING,
            is_enabled=True,
        )
        make_webhook(
            integration=integration,
            status=PaymentLinkWebhook.Status.PENDING,
            is_enabled=False,
        )
        make_webhook(
            integration=integration,
            status=PaymentLinkWebhook.Status.FAILED,
            is_enabled=True,
        )

        assert count_payment_link_webhooks(
            integration_id=integration.pk,
            status=PaymentLinkWebhook.Status.PENDING,
            is_enabled=True,
        ) == 1


class TestPaymentLinkWebhookExpirationLists:
    def test_lists_expired_webhooks(self):
        expired = make_webhook(
            expires_at=timezone.now() - timedelta(days=1)
        )
        make_webhook(
            expires_at=timezone.now() + timedelta(days=1)
        )
        make_webhook(expires_at=None)

        results = list(list_expired_payment_link_webhooks())

        assert expired in results
        assert all(
            item.expires_at is not None
            and item.expires_at <= timezone.now()
            for item in results
        )

    def test_lists_expiring_webhooks_within_datetime(self):
        now = timezone.now()
        expiring = make_webhook(
            expires_at=now + timedelta(days=2)
        )
        make_webhook(
            expires_at=now + timedelta(days=10)
        )
        make_webhook(expires_at=now - timedelta(days=1))

        results = list(
            list_expiring_payment_link_webhooks(
                within=now + timedelta(days=5)
            )
        )

        assert expiring in results
        assert all(
            now <= item.expires_at <= now + timedelta(days=5)
            for item in results
        )

    def test_expiration_lists_can_be_scoped_to_integration(self):
        integration = PaymentLinkIntegrationFactory.create()
        matching = make_webhook(
            integration=integration,
            expires_at=timezone.now() - timedelta(days=1),
        )
        make_webhook(
            expires_at=timezone.now() - timedelta(days=1)
        )

        results = list(
            list_expired_payment_link_webhooks(
                integration_id=integration.pk
            )
        )

        assert results == [matching]


class TestPaymentLinkWebhookEventLists:
    def test_lists_webhooks_subscribed_to_event(self):
        event_type = PaymentLinkWebhook.EventType.PAYMENT_SUCCESSFUL
        matching = make_webhook(event_types=[event_type])
        make_webhook(
            event_types=[PaymentLinkWebhook.EventType.PAYMENT_FAILED]
        )

        results = list(
            list_payment_link_webhooks_with_event(event_type)
        )

        assert matching in results

    def test_custom_subscription_matches_any_event(self):
        custom = make_webhook(
            event_types=[PaymentLinkWebhook.EventType.CUSTOM]
        )
        make_webhook(
            event_types=[PaymentLinkWebhook.EventType.PAYMENT_FAILED]
        )

        results = list(
            list_payment_link_webhooks_with_event(
                PaymentLinkWebhook.EventType.PAYMENT_SUCCESSFUL
            )
        )

        assert custom in results

    def test_event_list_can_be_limited_to_active_webhooks(self):
        active = make_webhook(
            active=True,
            integration=PaymentLinkIntegrationFactory.create(active=True),
            event_types=[
                PaymentLinkWebhook.EventType.PAYMENT_SUCCESSFUL
            ],
        )
        make_webhook(
            event_types=[PaymentLinkWebhook.EventType.PAYMENT_SUCCESSFUL]
        )

        results = list(
            list_payment_link_webhooks_with_event(
                PaymentLinkWebhook.EventType.PAYMENT_SUCCESSFUL,
                active_only=True,
            )
        )

        assert active in results
        assert all(item.status == PaymentLinkWebhook.Status.ACTIVE for item in results)

    def test_lists_distinct_event_subscription_arrays(self):
        integration = PaymentLinkIntegrationFactory.create()
        events = [PaymentLinkWebhook.EventType.PAYMENT_SUCCESSFUL]
        make_webhook(integration=integration, event_types=events)
        make_webhook(integration=integration, event_types=events)
        make_webhook(
            integration=integration,
            event_types=[PaymentLinkWebhook.EventType.PAYMENT_FAILED],
        )

        results = list(
            list_payment_link_webhook_event_types(integration.pk)
        )

        assert len(results) == 2
        assert events in results
        assert [PaymentLinkWebhook.EventType.PAYMENT_FAILED] in results

    def test_event_subscription_lists_can_be_limited_to_active_webhooks(self):
        integration = PaymentLinkIntegrationFactory.create(active=True)
        active_events = [
            PaymentLinkWebhook.EventType.PAYMENT_SUCCESSFUL
        ]
        make_webhook(
            integration=integration,
            active=True,
            event_types=active_events,
        )
        make_webhook(
            integration=integration,
            event_types=[PaymentLinkWebhook.EventType.PAYMENT_FAILED],
        )

        results = list(
            list_payment_link_webhook_event_types(
                integration.pk,
                active_only=True,
            )
        )

        assert results == [active_events]


class TestPaymentLinkWebhookDeliveryHistoryLists:
    def test_lists_webhooks_with_recent_success(self):
        now = timezone.now()
        successful = make_webhook(
            last_success_at=now,
            last_failure_at=now - timedelta(minutes=1),
        )
        make_webhook(
            last_success_at=now - timedelta(minutes=2),
            last_failure_at=now,
        )
        make_webhook(last_success_at=None, last_failure_at=None)

        results = list(list_payment_link_webhooks_with_recent_success())

        assert successful in results
        assert all(
            item.last_success_at is not None
            and (
                item.last_failure_at is None
                or item.last_success_at >= item.last_failure_at
            )
            for item in results
        )

    def test_lists_webhooks_with_recent_failure(self):
        now = timezone.now()
        failed = make_webhook(
            last_success_at=now - timedelta(minutes=2),
            last_failure_at=now,
        )
        never_successful = make_webhook(
            last_success_at=None,
            last_failure_at=now,
        )
        make_webhook(
            last_success_at=now,
            last_failure_at=now - timedelta(minutes=1),
        )

        results = list(list_payment_link_webhooks_with_recent_failure())

        assert failed in results
        assert never_successful in results
        assert all(
            item.last_failure_at is not None
            and (
                item.last_success_at is None
                or item.last_failure_at > item.last_success_at
            )
            for item in results
        )

    def test_lists_webhooks_needing_attention(self):
        high_failure = make_webhook(
            failure_count=5,
            last_triggered_at=timezone.now(),
            is_enabled=True,
        )
        low_failure = make_webhook(
            failure_count=1,
            is_enabled=True,
        )
        make_webhook(failure_count=5, is_enabled=False)

        results = list(
            list_payment_link_webhooks_needing_attention(
                failure_threshold=2
            )
        )

        assert high_failure in results
        assert low_failure not in results
        assert all(
            item.is_enabled and item.failure_count >= 2
            for item in results
        )

    def test_orders_attention_results_by_failure_count(self):
        lower = make_webhook(failure_count=2)
        higher = make_webhook(failure_count=7)

        results = list(
            list_payment_link_webhooks_needing_attention()
        )

        assert results.index(higher) < results.index(lower)

    def test_rejects_negative_failure_threshold(self):
        with pytest.raises(ValueError, match="failure_threshold"):
            list_payment_link_webhooks_needing_attention(
                failure_threshold=-1
            )


class TestPaymentLinkWebhookOperationalChecks:
    def test_lists_active_operational_webhooks(self):
        integration = PaymentLinkIntegrationFactory.create(active=True)
        active = make_webhook(
            integration=integration,
            active=True,
        )
        make_webhook()
        make_webhook(
            integration=integration,
            status=PaymentLinkWebhook.Status.ACTIVE,
            activated_at=timezone.now(),
            is_enabled=False,
        )

        results = list(
            list_active_payment_link_webhooks(integration.pk)
        )

        assert active in results
        assert all(item.is_enabled for item in results)

    def test_active_list_excludes_expired_webhooks(self):
        integration = PaymentLinkIntegrationFactory.create(active=True)
        make_webhook(
            integration=integration,
            status=PaymentLinkWebhook.Status.ACTIVE,
            activated_at=timezone.now() - timedelta(days=2),
            expires_at=timezone.now() - timedelta(days=1),
        )

        results = list(
            list_active_payment_link_webhooks(integration.pk)
        )

        assert results == []

    def test_active_list_excludes_webhooks_with_inactive_integration(self):
        integration = PaymentLinkIntegrationFactory.create()
        make_webhook(
            integration=integration,
            active=True,
        )

        results = list(
            list_active_payment_link_webhooks(integration.pk)
        )

        assert results == []

    def test_payment_link_operational_check_returns_true(self):
        webhook = make_webhook(
            integration=PaymentLinkIntegrationFactory.create(active=True),
            active=True,
            event_types=[
                PaymentLinkWebhook.EventType.PAYMENT_SUCCESSFUL
            ],
        )

        assert payment_link_has_operational_webhook(
            webhook.integration.payment_link_id
        ) is True

    def test_payment_link_operational_check_supports_event_filter(self):
        webhook = make_webhook(
            integration=PaymentLinkIntegrationFactory.create(active=True),
            active=True,
            event_types=[
                PaymentLinkWebhook.EventType.PAYMENT_SUCCESSFUL
            ],
        )

        assert payment_link_has_operational_webhook(
            webhook.integration.payment_link_id,
            event_type=PaymentLinkWebhook.EventType.PAYMENT_SUCCESSFUL,
        ) is True

        assert payment_link_has_operational_webhook(
            webhook.integration.payment_link_id,
            event_type=PaymentLinkWebhook.EventType.PAYMENT_FAILED,
        ) is False

    def test_custom_subscription_matches_operational_event_check(self):
        webhook = make_webhook(
            integration=PaymentLinkIntegrationFactory.create(active=True),
            active=True,
            event_types=[PaymentLinkWebhook.EventType.CUSTOM],
        )

        assert payment_link_has_operational_webhook(
            webhook.integration.payment_link_id,
            event_type=PaymentLinkWebhook.EventType.PAYMENT_FAILED,
        ) is True

    def test_integration_operational_check_returns_true(self):
        integration = PaymentLinkIntegrationFactory.create(active=True)
        make_webhook(
            integration=integration,
            active=True,
        )

        assert integration_has_operational_webhook(integration.pk) is True

    def test_integration_operational_check_supports_event_filter(self):
        integration = PaymentLinkIntegrationFactory.create(active=True)
        make_webhook(
            integration=integration,
            active=True,
            event_types=[
                PaymentLinkWebhook.EventType.PAYMENT_CREATED
            ],
        )

        assert integration_has_operational_webhook(
            integration.pk,
            event_type=PaymentLinkWebhook.EventType.PAYMENT_CREATED,
        ) is True

        assert integration_has_operational_webhook(
            integration.pk,
            event_type=PaymentLinkWebhook.EventType.PAYMENT_FAILED,
        ) is False

    def test_operational_checks_return_false_without_active_webhook(self):
        integration = PaymentLinkIntegrationFactory.create(active=True)
        webhook = make_webhook(integration=integration)

        assert integration_has_operational_webhook(integration.pk) is False
        assert payment_link_has_operational_webhook(
            webhook.integration.payment_link_id
        ) is False


class TestPaymentLinkWebhookProviderLists:
    def test_lists_distinct_providers_for_payment_link(self):
        webhook = make_webhook()
        payment_link_id = webhook.integration.payment_link_id
        provider = webhook.integration.provider

        results = list(
            list_payment_link_webhook_providers(payment_link_id)
        )

        assert provider in results
        assert len(results) == len(set(results))

    def test_returns_empty_provider_list_without_webhooks(self):
        webhook = make_webhook()
        payment_link_id = webhook.integration.payment_link_id

        webhook.delete()

        assert list(
            list_payment_link_webhook_providers(payment_link_id)
        ) == []


class TestPaymentLinkWebhookMissingRecords:
    def test_state_changing_operations_raise_for_missing_webhook(self):
        missing_id = uuid4()

        operations = [
            lambda: update_payment_link_webhook(
                missing_id,
                name="Missing",
            ),
            lambda: activate_payment_link_webhook(missing_id),
            lambda: deactivate_payment_link_webhook(missing_id),
            lambda: revoke_payment_link_webhook(missing_id),
            lambda: record_payment_link_webhook_success(missing_id),
            lambda: record_payment_link_webhook_failure(
                missing_id,
                "Failure",
            ),
            lambda: reset_payment_link_webhook_failure_count(missing_id),
        ]

        for operation in operations:
            with pytest.raises(PaymentLinkWebhook.DoesNotExist):
                operation()


class TestPaymentLinkWebhookServiceExceptions:
    def test_configuration_error_is_a_service_error(self):
        error = PaymentLinkWebhookConfigurationError("Invalid configuration")

        assert isinstance(error, Exception)

    def test_state_error_is_a_service_error(self):
        error = PaymentLinkWebhookStateError("Invalid state")

        assert isinstance(error, Exception)

    def test_validation_error_is_wrapped_as_configuration_error(self):
        integration = PaymentLinkIntegrationFactory.create()

        with pytest.raises(
            PaymentLinkWebhookConfigurationError
        ) as exc_info:
            from core.finance.payment_links.services.integrations.payment_link_webhook_service import (
                _validate_webhook,
            )

            webhook = PaymentLinkWebhook(
                integration=integration,
                name="Invalid webhook",
                endpoint_url="https://example.com/invalid",
                event_types=["duplicate", "duplicate"],
            )
            _validate_webhook(webhook)

        assert isinstance(exc_info.value.__cause__, ValidationError)