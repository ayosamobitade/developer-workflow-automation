from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from core.finance.payment_providers.models.provider_webhooks.payment_provider_webhook_endpoint import (
    PaymentProviderWebhookEndpoint,
)
from core.finance.payment_providers.services.provider_webhooks.payment_provider_webhook_endpoint_service import (
    UPDATABLE_WEBHOOK_ENDPOINT_FIELDS,
    WebhookEndpointNotFoundError,
    activate_webhook_endpoint,
    clear_primary_webhook_endpoint,
    create_webhook_endpoint,
    delete_webhook_endpoint,
    disable_webhook_endpoint,
    get_webhook_endpoint_by_name_or_raise,
    get_webhook_endpoint_delivery_statistics,
    get_webhook_endpoint_or_raise,
    is_webhook_endpoint_ready_for_delivery,
    is_webhook_endpoint_subscribed_to_event,
    mark_webhook_endpoint_verified,
    record_webhook_endpoint_delivery,
    replace_webhook_endpoint_subscriptions,
    reset_webhook_endpoint_delivery_failures,
    set_primary_webhook_endpoint,
    subscribe_webhook_endpoint_to_event,
    suspend_webhook_endpoint,
    unsubscribe_webhook_endpoint_from_event,
    update_webhook_endpoint,
    update_webhook_endpoint_field,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


class WebhookEndpointServiceTestCase(TestCase):
    """Tests for webhook endpoint creation, configuration, and lifecycle services."""

    def setUp(self):
        self.provider = PaymentProviderFactory()
        self.endpoint = self.create_endpoint()

    def create_endpoint(self, **overrides):
        data = {
            "provider": self.provider,
            "name": "Primary webhook",
            "url": "https://example.com/webhooks/payment",
        }
        data.update(overrides)
        return create_webhook_endpoint(**data)

    def assert_endpoint_not_found(self, endpoint_id):
        with self.assertRaises(WebhookEndpointNotFoundError):
            get_webhook_endpoint_or_raise(endpoint_id=endpoint_id)

    def test_create_webhook_endpoint_uses_expected_defaults(self):
        endpoint = self.endpoint

        self.assertIsInstance(endpoint, PaymentProviderWebhookEndpoint)
        self.assertEqual(endpoint.provider, self.provider)
        self.assertEqual(endpoint.name, "Primary webhook")
        self.assertEqual(
            endpoint.status,
            PaymentProviderWebhookEndpoint.Status.PENDING,
        )
        self.assertEqual(
            endpoint.environment,
            PaymentProviderWebhookEndpoint.Environment.LIVE,
        )
        self.assertEqual(
            endpoint.authentication_type,
            PaymentProviderWebhookEndpoint.AuthenticationType.NONE,
        )
        self.assertEqual(endpoint.authentication_config, {})
        self.assertEqual(endpoint.signing_secret, "")
        self.assertEqual(endpoint.subscribed_events, [])
        self.assertEqual(endpoint.custom_headers, {})
        self.assertEqual(endpoint.http_method, "POST")
        self.assertEqual(endpoint.timeout_seconds, 30)
        self.assertEqual(endpoint.maximum_attempts, 5)
        self.assertEqual(endpoint.retry_interval_seconds, 60)
        self.assertEqual(endpoint.retry_backoff_multiplier, Decimal("2.00"))
        self.assertEqual(endpoint.maximum_retry_interval_seconds, 3600)
        self.assertTrue(endpoint.verify_ssl)
        self.assertFalse(endpoint.allow_redirects)
        self.assertTrue(endpoint.is_active)
        self.assertFalse(endpoint.is_primary)
        self.assertEqual(endpoint.metadata, {})
        self.assertIsNone(endpoint.last_verified_at)
        self.assertIsNone(endpoint.last_delivery_at)
        self.assertEqual(endpoint.total_delivery_count, 0)
        self.assertEqual(endpoint.successful_delivery_count, 0)
        self.assertEqual(endpoint.failed_delivery_count, 0)
        self.assertEqual(endpoint.consecutive_failure_count, 0)

    def test_create_webhook_endpoint_persists_record(self):
        self.assertTrue(
            PaymentProviderWebhookEndpoint.objects.filter(
                pk=self.endpoint.pk
            ).exists()
        )

    def test_create_webhook_endpoint_accepts_configuration(self):
        endpoint = self.create_endpoint(
            name="Configured endpoint",
            description="Receives payment events.",
            environment=PaymentProviderWebhookEndpoint.Environment.TEST,
            authentication_type=(
                PaymentProviderWebhookEndpoint.AuthenticationType.BEARER
            ),
            authentication_config={"token": "encrypted-token"},
            signing_secret="encrypted-signing-secret",
            subscribed_events=["payment.succeeded", "payment.failed"],
            custom_headers={"X-Source": "payments"},
            http_method="patch",
            timeout_seconds=45,
            maximum_attempts=7,
            retry_interval_seconds=90,
            retry_backoff_multiplier=Decimal("3.00"),
            maximum_retry_interval_seconds=7200,
            verify_ssl=False,
            allow_redirects=True,
            is_primary=True,
            metadata={"owner": "payments"},
        )

        self.assertEqual(endpoint.name, "Configured endpoint")
        self.assertEqual(endpoint.description, "Receives payment events.")
        self.assertEqual(
            endpoint.environment,
            PaymentProviderWebhookEndpoint.Environment.TEST,
        )
        self.assertEqual(
            endpoint.authentication_type,
            PaymentProviderWebhookEndpoint.AuthenticationType.BEARER,
        )
        self.assertEqual(
            endpoint.authentication_config,
            {"token": "encrypted-token"},
        )
        self.assertEqual(endpoint.signing_secret, "encrypted-signing-secret")
        self.assertEqual(
            endpoint.subscribed_events,
            ["payment.succeeded", "payment.failed"],
        )
        self.assertEqual(endpoint.custom_headers, {"X-Source": "payments"})
        self.assertEqual(endpoint.http_method, "PATCH")
        self.assertEqual(endpoint.timeout_seconds, 45)
        self.assertEqual(endpoint.maximum_attempts, 7)
        self.assertEqual(endpoint.retry_interval_seconds, 90)
        self.assertEqual(endpoint.retry_backoff_multiplier, Decimal("3.00"))
        self.assertEqual(endpoint.maximum_retry_interval_seconds, 7200)
        self.assertFalse(endpoint.verify_ssl)
        self.assertTrue(endpoint.allow_redirects)
        self.assertTrue(endpoint.is_primary)
        self.assertEqual(endpoint.metadata, {"owner": "payments"})

    def test_create_webhook_endpoint_normalizes_http_method(self):
        endpoint = self.create_endpoint(http_method="pAtCh")

        self.assertEqual(endpoint.http_method, "PATCH")

    def test_create_webhook_endpoint_rejects_missing_provider(self):
        with self.assertRaises(ValidationError) as context:
            create_webhook_endpoint(
                provider=None,
                name="Missing provider",
                url="https://example.com/webhooks",
            )

        self.assertIn("provider", context.exception.message_dict)

    def test_create_webhook_endpoint_rejects_non_https_url(self):
        with self.assertRaises(ValidationError) as context:
            self.create_endpoint(url="http://example.com/webhooks")

        self.assertIn("url", context.exception.message_dict)

    def test_create_webhook_endpoint_rejects_invalid_subscriptions(self):
        with self.assertRaises(ValidationError) as context:
            self.create_endpoint(
                subscribed_events=[
                    "payment.succeeded",
                    "payment.succeeded",
                ]
            )

        self.assertIn("subscribed_events", context.exception.message_dict)

    def test_create_webhook_endpoint_rejects_invalid_authentication_config(self):
        with self.assertRaises(ValidationError) as context:
            self.create_endpoint(authentication_config=["invalid"])

        self.assertIn(
            "authentication_config",
            context.exception.message_dict,
        )

    def test_create_webhook_endpoint_rejects_invalid_custom_headers(self):
        with self.assertRaises(ValidationError) as context:
            self.create_endpoint(custom_headers=["invalid"])

        self.assertIn("custom_headers", context.exception.message_dict)

    def test_create_webhook_endpoint_rejects_invalid_metadata(self):
        with self.assertRaises(ValidationError) as context:
            self.create_endpoint(metadata=["invalid"])

        self.assertIn("metadata", context.exception.message_dict)

    def test_create_webhook_endpoint_rejects_zero_timeout(self):
        with self.assertRaises(ValidationError) as context:
            self.create_endpoint(timeout_seconds=0)

        self.assertIn("timeout_seconds", context.exception.message_dict)

    def test_create_webhook_endpoint_rejects_zero_maximum_attempts(self):
        with self.assertRaises(ValidationError) as context:
            self.create_endpoint(maximum_attempts=0)

        self.assertIn("maximum_attempts", context.exception.message_dict)

    def test_create_webhook_endpoint_rejects_backoff_below_one(self):
        with self.assertRaises(ValidationError) as context:
            self.create_endpoint(retry_backoff_multiplier=Decimal("0.50"))

        self.assertIn(
            "retry_backoff_multiplier",
            context.exception.message_dict,
        )

    def test_update_webhook_endpoint_updates_multiple_fields(self):
        endpoint = update_webhook_endpoint(
            endpoint_id=self.endpoint.pk,
            data={
                "name": "Updated webhook",
                "description": "Updated description",
                "url": "https://example.com/webhooks/updated",
                "http_method": "put",
                "timeout_seconds": 50,
                "subscribed_events": ["payment.succeeded"],
                "metadata": {"updated": True},
            },
        )

        self.assertEqual(endpoint.name, "Updated webhook")
        self.assertEqual(endpoint.description, "Updated description")
        self.assertEqual(
            endpoint.url,
            "https://example.com/webhooks/updated",
        )
        self.assertEqual(endpoint.http_method, "PUT")
        self.assertEqual(endpoint.timeout_seconds, 50)
        self.assertEqual(endpoint.subscribed_events, ["payment.succeeded"])
        self.assertEqual(endpoint.metadata, {"updated": True})

        self.endpoint.refresh_from_db()
        self.assertEqual(self.endpoint.name, "Updated webhook")

    def test_update_webhook_endpoint_allows_only_declared_fields(self):
        self.assertIn("name", UPDATABLE_WEBHOOK_ENDPOINT_FIELDS)
        self.assertIn("url", UPDATABLE_WEBHOOK_ENDPOINT_FIELDS)

        with self.assertRaises(ValidationError) as context:
            update_webhook_endpoint(
                endpoint_id=self.endpoint.pk,
                data={"status": PaymentProviderWebhookEndpoint.Status.FAILED},
            )

        self.assertIn("data", context.exception.message_dict)

    def test_update_webhook_endpoint_rejects_non_dictionary_data(self):
        with self.assertRaises(ValidationError) as context:
            update_webhook_endpoint(
                endpoint_id=self.endpoint.pk,
                data=["name", "Updated"],
            )

        self.assertIn("data", context.exception.message_dict)

    def test_update_webhook_endpoint_rejects_empty_data(self):
        with self.assertRaises(ValidationError) as context:
            update_webhook_endpoint(
                endpoint_id=self.endpoint.pk,
                data={},
            )

        self.assertIn("data", context.exception.message_dict)

    def test_update_webhook_endpoint_rejects_invalid_configuration(self):
        with self.assertRaises(ValidationError) as context:
            update_webhook_endpoint(
                endpoint_id=self.endpoint.pk,
                data={"url": "http://example.com/webhooks"},
            )

        self.assertIn("url", context.exception.message_dict)

        self.endpoint.refresh_from_db()
        self.assertEqual(
            self.endpoint.url,
            "https://example.com/webhooks/payment",
        )

    def test_update_webhook_endpoint_rejects_unknown_endpoint(self):
        with self.assertRaises(WebhookEndpointNotFoundError):
            update_webhook_endpoint(
                endpoint_id=uuid4(),
                data={"name": "Updated"},
            )

    def test_update_webhook_endpoint_rejects_missing_endpoint_id(self):
        with self.assertRaises(WebhookEndpointNotFoundError):
            update_webhook_endpoint(
                endpoint_id=None,
                data={"name": "Updated"},
            )

    def test_update_webhook_endpoint_field_updates_one_field(self):
        endpoint = update_webhook_endpoint_field(
            endpoint_id=self.endpoint.pk,
            field="name",
            value="Single-field update",
        )

        self.assertEqual(endpoint.name, "Single-field update")

        self.endpoint.refresh_from_db()
        self.assertEqual(self.endpoint.name, "Single-field update")

    def test_update_webhook_endpoint_field_rejects_unsupported_field(self):
        with self.assertRaises(ValidationError):
            update_webhook_endpoint_field(
                endpoint_id=self.endpoint.pk,
                field="status",
                value=PaymentProviderWebhookEndpoint.Status.FAILED,
            )

    def test_activate_webhook_endpoint_activates_and_clears_old_state(self):
        self.endpoint.status = PaymentProviderWebhookEndpoint.Status.SUSPENDED
        self.endpoint.is_active = False
        self.endpoint.suspended_at = timezone.now()
        self.endpoint.suspension_reason = "Temporary issue"
        self.endpoint.disabled_at = timezone.now()
        self.endpoint.save()

        endpoint = activate_webhook_endpoint(
            endpoint_id=self.endpoint.pk
        )

        self.assertEqual(
            endpoint.status,
            PaymentProviderWebhookEndpoint.Status.ACTIVE,
        )
        self.assertTrue(endpoint.is_active)
        self.assertIsNotNone(endpoint.activated_at)
        self.assertIsNone(endpoint.disabled_at)
        self.assertIsNone(endpoint.suspended_at)
        self.assertEqual(endpoint.suspension_reason, "")

        self.endpoint.refresh_from_db()
        self.assertEqual(
            self.endpoint.status,
            PaymentProviderWebhookEndpoint.Status.ACTIVE,
        )

    def test_activate_webhook_endpoint_rejects_unknown_endpoint(self):
        with self.assertRaises(WebhookEndpointNotFoundError):
            activate_webhook_endpoint(endpoint_id=uuid4())

    def test_disable_webhook_endpoint_disables_endpoint(self):
        endpoint = activate_webhook_endpoint(
            endpoint_id=self.endpoint.pk
        )

        endpoint = disable_webhook_endpoint(endpoint_id=endpoint.pk)

        self.assertEqual(
            endpoint.status,
            PaymentProviderWebhookEndpoint.Status.DISABLED,
        )
        self.assertFalse(endpoint.is_active)
        self.assertIsNotNone(endpoint.disabled_at)

        endpoint.refresh_from_db()
        self.assertFalse(endpoint.is_active)

    def test_disable_webhook_endpoint_rejects_unknown_endpoint(self):
        with self.assertRaises(WebhookEndpointNotFoundError):
            disable_webhook_endpoint(endpoint_id=uuid4())

    def test_suspend_webhook_endpoint_records_reason_and_timestamp(self):
        endpoint = suspend_webhook_endpoint(
            endpoint_id=self.endpoint.pk,
            reason="Repeated delivery failures",
        )

        self.assertEqual(
            endpoint.status,
            PaymentProviderWebhookEndpoint.Status.SUSPENDED,
        )
        self.assertFalse(endpoint.is_active)
        self.assertIsNotNone(endpoint.suspended_at)
        self.assertEqual(
            endpoint.suspension_reason,
            "Repeated delivery failures",
        )

        endpoint.refresh_from_db()
        self.assertEqual(
            endpoint.suspension_reason,
            "Repeated delivery failures",
        )

    def test_suspend_webhook_endpoint_allows_empty_reason(self):
        endpoint = suspend_webhook_endpoint(
            endpoint_id=self.endpoint.pk
        )

        self.assertEqual(endpoint.suspension_reason, "")
        self.assertIsNotNone(endpoint.suspended_at)

    def test_suspend_webhook_endpoint_rejects_unknown_endpoint(self):
        with self.assertRaises(WebhookEndpointNotFoundError):
            suspend_webhook_endpoint(endpoint_id=uuid4())

    def test_mark_webhook_endpoint_verified_uses_supplied_timestamp(self):
        verified_at = timezone.now() - timedelta(hours=1)

        endpoint = mark_webhook_endpoint_verified(
            endpoint_id=self.endpoint.pk,
            verified_at=verified_at,
        )

        self.assertEqual(endpoint.last_verified_at, verified_at)

        endpoint.refresh_from_db()
        self.assertEqual(endpoint.last_verified_at, verified_at)

    def test_mark_webhook_endpoint_verified_defaults_to_current_time(self):
        before = timezone.now()

        endpoint = mark_webhook_endpoint_verified(
            endpoint_id=self.endpoint.pk
        )

        after = timezone.now()

        self.assertIsNotNone(endpoint.last_verified_at)
        self.assertGreaterEqual(endpoint.last_verified_at, before)
        self.assertLessEqual(endpoint.last_verified_at, after)

    def test_mark_webhook_endpoint_verified_rejects_unknown_endpoint(self):
        with self.assertRaises(WebhookEndpointNotFoundError):
            mark_webhook_endpoint_verified(endpoint_id=uuid4())

    def test_record_successful_delivery_updates_counters_and_timestamps(self):
        delivered_at = timezone.now() - timedelta(minutes=5)

        endpoint = record_webhook_endpoint_delivery(
            endpoint_id=self.endpoint.pk,
            successful=True,
            delivered_at=delivered_at,
        )

        self.assertEqual(endpoint.total_delivery_count, 1)
        self.assertEqual(endpoint.successful_delivery_count, 1)
        self.assertEqual(endpoint.failed_delivery_count, 0)
        self.assertEqual(endpoint.consecutive_failure_count, 0)
        self.assertEqual(endpoint.last_delivery_at, delivered_at)
        self.assertEqual(
            endpoint.last_successful_delivery_at,
            delivered_at,
        )
        self.assertIsNone(endpoint.last_failed_delivery_at)

        endpoint.refresh_from_db()
        self.assertEqual(endpoint.total_delivery_count, 1)
        self.assertEqual(endpoint.successful_delivery_count, 1)

    def test_record_failed_delivery_updates_counters_and_timestamps(self):
        delivered_at = timezone.now() - timedelta(minutes=3)

        endpoint = record_webhook_endpoint_delivery(
            endpoint_id=self.endpoint.pk,
            successful=False,
            delivered_at=delivered_at,
        )

        self.assertEqual(endpoint.total_delivery_count, 1)
        self.assertEqual(endpoint.successful_delivery_count, 0)
        self.assertEqual(endpoint.failed_delivery_count, 1)
        self.assertEqual(endpoint.consecutive_failure_count, 1)
        self.assertEqual(endpoint.last_delivery_at, delivered_at)
        self.assertEqual(endpoint.last_failed_delivery_at, delivered_at)
        self.assertIsNone(endpoint.last_successful_delivery_at)

    def test_record_delivery_increments_consecutive_failures(self):
        endpoint = self.endpoint

        for _ in range(3):
            endpoint = record_webhook_endpoint_delivery(
                endpoint_id=endpoint.pk,
                successful=False,
            )

        self.assertEqual(endpoint.total_delivery_count, 3)
        self.assertEqual(endpoint.failed_delivery_count, 3)
        self.assertEqual(endpoint.consecutive_failure_count, 3)

    def test_successful_delivery_resets_consecutive_failures(self):
        endpoint = self.endpoint

        for _ in range(2):
            endpoint = record_webhook_endpoint_delivery(
                endpoint_id=endpoint.pk,
                successful=False,
            )

        endpoint = record_webhook_endpoint_delivery(
            endpoint_id=endpoint.pk,
            successful=True,
        )

        self.assertEqual(endpoint.total_delivery_count, 3)
        self.assertEqual(endpoint.failed_delivery_count, 2)
        self.assertEqual(endpoint.successful_delivery_count, 1)
        self.assertEqual(endpoint.consecutive_failure_count, 0)

    def test_record_delivery_preserves_previous_opposite_result_timestamp(self):
        failed_at = timezone.now() - timedelta(hours=1)
        successful_at = timezone.now()

        record_webhook_endpoint_delivery(
            endpoint_id=self.endpoint.pk,
            successful=False,
            delivered_at=failed_at,
        )
        endpoint = record_webhook_endpoint_delivery(
            endpoint_id=self.endpoint.pk,
            successful=True,
            delivered_at=successful_at,
        )

        self.assertEqual(endpoint.last_failed_delivery_at, failed_at)
        self.assertEqual(
            endpoint.last_successful_delivery_at,
            successful_at,
        )

    def test_record_delivery_defaults_to_current_time(self):
        before = timezone.now()

        endpoint = record_webhook_endpoint_delivery(
            endpoint_id=self.endpoint.pk,
            successful=True,
        )

        after = timezone.now()

        self.assertGreaterEqual(endpoint.last_delivery_at, before)
        self.assertLessEqual(endpoint.last_delivery_at, after)

    def test_record_delivery_rejects_non_boolean_outcome(self):
        invalid_values = (None, 1, 0, "true", "false")

        for value in invalid_values:
            with self.subTest(value=value):
                with self.assertRaises(ValidationError) as context:
                    record_webhook_endpoint_delivery(
                        endpoint_id=self.endpoint.pk,
                        successful=value,
                    )

                self.assertIn(
                    "successful",
                    context.exception.message_dict,
                )

        self.endpoint.refresh_from_db()
        self.assertEqual(self.endpoint.total_delivery_count, 0)

    def test_record_delivery_rejects_unknown_endpoint(self):
        with self.assertRaises(WebhookEndpointNotFoundError):
            record_webhook_endpoint_delivery(
                endpoint_id=uuid4(),
                successful=True,
            )

    def test_reset_delivery_failures_clears_consecutive_failure_count(self):
        endpoint = self.endpoint

        for _ in range(3):
            endpoint = record_webhook_endpoint_delivery(
                endpoint_id=endpoint.pk,
                successful=False,
            )

        endpoint = reset_webhook_endpoint_delivery_failures(
            endpoint_id=endpoint.pk
        )

        self.assertEqual(endpoint.consecutive_failure_count, 0)
        self.assertEqual(endpoint.total_delivery_count, 3)
        self.assertEqual(endpoint.failed_delivery_count, 3)

        endpoint.refresh_from_db()
        self.assertEqual(endpoint.consecutive_failure_count, 0)

    def test_reset_delivery_failures_rejects_unknown_endpoint(self):
        with self.assertRaises(WebhookEndpointNotFoundError):
            reset_webhook_endpoint_delivery_failures(
                endpoint_id=uuid4()
            )

    def test_replace_subscriptions_replaces_entire_list(self):
        endpoint = self.create_endpoint(
            name="Subscription endpoint",
            subscribed_events=["payment.created", "payment.failed"],
        )

        endpoint = replace_webhook_endpoint_subscriptions(
            endpoint_id=endpoint.pk,
            event_types=["payment.succeeded", "refund.created"],
        )

        self.assertEqual(
            endpoint.subscribed_events,
            ["payment.succeeded", "refund.created"],
        )

        endpoint.refresh_from_db()
        self.assertEqual(
            endpoint.subscribed_events,
            ["payment.succeeded", "refund.created"],
        )

    def test_replace_subscriptions_allows_empty_list(self):
        endpoint = self.create_endpoint(
            name="Subscription endpoint",
            subscribed_events=["payment.created"],
        )

        endpoint = replace_webhook_endpoint_subscriptions(
            endpoint_id=endpoint.pk,
            event_types=[],
        )

        self.assertEqual(endpoint.subscribed_events, [])

    def test_replace_subscriptions_rejects_non_list(self):
        with self.assertRaises(ValidationError) as context:
            replace_webhook_endpoint_subscriptions(
                endpoint_id=self.endpoint.pk,
                event_types="payment.succeeded",
            )

        self.assertIn("subscribed_events", context.exception.message_dict)

    def test_replace_subscriptions_rejects_invalid_event_values(self):
        invalid_values = [
            ["payment.succeeded", ""],
            ["payment.succeeded", None],
            ["payment.succeeded", 123],
            ["payment.succeeded", "payment.succeeded"],
        ]

        for event_types in invalid_values:
            with self.subTest(event_types=event_types):
                with self.assertRaises(ValidationError):
                    replace_webhook_endpoint_subscriptions(
                        endpoint_id=self.endpoint.pk,
                        event_types=event_types,
                    )

        self.endpoint.refresh_from_db()
        self.assertEqual(self.endpoint.subscribed_events, [])

    def test_replace_subscriptions_rejects_unknown_endpoint(self):
        with self.assertRaises(WebhookEndpointNotFoundError):
            replace_webhook_endpoint_subscriptions(
                endpoint_id=uuid4(),
                event_types=["payment.succeeded"],
            )

    def test_subscribe_to_event_adds_normalized_event(self):
        endpoint = subscribe_webhook_endpoint_to_event(
            endpoint_id=self.endpoint.pk,
            event_type="  payment.succeeded  ",
        )

        self.assertEqual(
            endpoint.subscribed_events,
            ["payment.succeeded"],
        )

        endpoint.refresh_from_db()
        self.assertEqual(
            endpoint.subscribed_events,
            ["payment.succeeded"],
        )

    def test_subscribe_to_event_does_not_duplicate_existing_event(self):
        endpoint = self.create_endpoint(
            name="Existing subscription",
            subscribed_events=["payment.succeeded"],
        )

        endpoint = subscribe_webhook_endpoint_to_event(
            endpoint_id=endpoint.pk,
            event_type="payment.succeeded",
        )

        self.assertEqual(
            endpoint.subscribed_events,
            ["payment.succeeded"],
        )

    def test_subscribe_to_event_preserves_existing_subscriptions(self):
        endpoint = self.create_endpoint(
            name="Multiple subscriptions",
            subscribed_events=["payment.created"],
        )

        endpoint = subscribe_webhook_endpoint_to_event(
            endpoint_id=endpoint.pk,
            event_type="refund.created",
        )

        self.assertEqual(
            endpoint.subscribed_events,
            ["payment.created", "refund.created"],
        )

    def test_subscribe_to_event_rejects_invalid_event_type(self):
        invalid_values = (None, "", "   ", 123, [], {})

        for value in invalid_values:
            with self.subTest(value=value):
                with self.assertRaises(ValidationError) as context:
                    subscribe_webhook_endpoint_to_event(
                        endpoint_id=self.endpoint.pk,
                        event_type=value,
                    )

                self.assertIn("event_type", context.exception.message_dict)

    def test_subscribe_to_event_rejects_unknown_endpoint(self):
        with self.assertRaises(WebhookEndpointNotFoundError):
            subscribe_webhook_endpoint_to_event(
                endpoint_id=uuid4(),
                event_type="payment.succeeded",
            )

    def test_unsubscribe_from_event_removes_matching_event(self):
        endpoint = self.create_endpoint(
            name="Unsubscribe endpoint",
            subscribed_events=[
                "payment.created",
                "payment.succeeded",
                "payment.failed",
            ],
        )

        endpoint = unsubscribe_webhook_endpoint_from_event(
            endpoint_id=endpoint.pk,
            event_type="payment.succeeded",
        )

        self.assertEqual(
            endpoint.subscribed_events,
            ["payment.created", "payment.failed"],
        )

    def test_unsubscribe_from_event_is_idempotent_for_missing_event(self):
        endpoint = self.create_endpoint(
            name="Unsubscribe missing event",
            subscribed_events=["payment.created"],
        )

        endpoint = unsubscribe_webhook_endpoint_from_event(
            endpoint_id=endpoint.pk,
            event_type="payment.failed",
        )

        self.assertEqual(
            endpoint.subscribed_events,
            ["payment.created"],
        )

    def test_unsubscribe_from_event_rejects_invalid_event_type(self):
        invalid_values = (None, "", "   ", 123, [], {})

        for value in invalid_values:
            with self.subTest(value=value):
                with self.assertRaises(ValidationError) as context:
                    unsubscribe_webhook_endpoint_from_event(
                        endpoint_id=self.endpoint.pk,
                        event_type=value,
                    )

                self.assertIn("event_type", context.exception.message_dict)

    def test_unsubscribe_from_event_rejects_unknown_endpoint(self):
        with self.assertRaises(WebhookEndpointNotFoundError):
            unsubscribe_webhook_endpoint_from_event(
                endpoint_id=uuid4(),
                event_type="payment.succeeded",
            )

    def test_set_primary_endpoint_clears_previous_primary_for_same_provider(self):
        previous_primary = self.create_endpoint(
            name="Previous primary",
            is_primary=True,
        )
        new_primary = self.create_endpoint(name="New primary")

        result = set_primary_webhook_endpoint(
            endpoint_id=new_primary.pk
        )

        self.assertTrue(result.is_primary)

        previous_primary.refresh_from_db()
        new_primary.refresh_from_db()

        self.assertFalse(previous_primary.is_primary)
        self.assertTrue(new_primary.is_primary)

        self.assertEqual(
            PaymentProviderWebhookEndpoint.objects.filter(
                provider=self.provider,
                is_primary=True,
            ).count(),
            1,
        )

    def test_set_primary_endpoint_does_not_clear_another_providers_primary(self):
        other_provider = PaymentProviderFactory()
        other_primary = create_webhook_endpoint(
            provider=other_provider,
            name="Other provider primary",
            url="https://other.example.com/webhooks",
            is_primary=True,
        )
        new_primary = self.create_endpoint(name="Current provider primary")

        set_primary_webhook_endpoint(endpoint_id=new_primary.pk)

        other_primary.refresh_from_db()
        self.assertTrue(other_primary.is_primary)

    def test_set_primary_endpoint_is_idempotent(self):
        endpoint = self.create_endpoint(
            name="Already primary",
            is_primary=True,
        )

        result = set_primary_webhook_endpoint(endpoint_id=endpoint.pk)

        self.assertTrue(result.is_primary)
        self.assertEqual(
            PaymentProviderWebhookEndpoint.objects.filter(
                provider=self.provider,
                is_primary=True,
            ).count(),
            1,
        )

    def test_set_primary_endpoint_rejects_unknown_endpoint(self):
        with self.assertRaises(WebhookEndpointNotFoundError):
            set_primary_webhook_endpoint(endpoint_id=uuid4())

    def test_clear_primary_endpoint_removes_primary_designation(self):
        endpoint = self.create_endpoint(
            name="Primary to clear",
            is_primary=True,
        )

        result = clear_primary_webhook_endpoint(
            endpoint_id=endpoint.pk
        )

        self.assertFalse(result.is_primary)

        endpoint.refresh_from_db()
        self.assertFalse(endpoint.is_primary)

    def test_clear_primary_endpoint_is_idempotent(self):
        result = clear_primary_webhook_endpoint(
            endpoint_id=self.endpoint.pk
        )

        self.assertFalse(result.is_primary)

    def test_clear_primary_endpoint_rejects_unknown_endpoint(self):
        with self.assertRaises(WebhookEndpointNotFoundError):
            clear_primary_webhook_endpoint(endpoint_id=uuid4())

    def test_delete_webhook_endpoint_removes_record(self):
        endpoint_id = self.endpoint.pk

        result = delete_webhook_endpoint(endpoint_id=endpoint_id)

        self.assertTrue(result)
        self.assertFalse(
            PaymentProviderWebhookEndpoint.objects.filter(
                pk=endpoint_id
            ).exists()
        )

    def test_delete_webhook_endpoint_rejects_unknown_endpoint(self):
        with self.assertRaises(WebhookEndpointNotFoundError):
            delete_webhook_endpoint(endpoint_id=uuid4())

    def test_get_webhook_endpoint_or_raise_returns_existing_endpoint(self):
        endpoint = get_webhook_endpoint_or_raise(
            endpoint_id=self.endpoint.pk
        )

        self.assertEqual(endpoint.pk, self.endpoint.pk)

    def test_get_webhook_endpoint_or_raise_raises_for_missing_endpoint(self):
        self.assert_endpoint_not_found(uuid4())

    def test_get_webhook_endpoint_by_name_or_raise_returns_exact_match(self):
        endpoint = get_webhook_endpoint_by_name_or_raise(
            name=self.endpoint.name,
            provider_id=self.provider.pk,
        )

        self.assertEqual(endpoint.pk, self.endpoint.pk)

    def test_get_webhook_endpoint_by_name_or_raise_scopes_to_provider(self):
        other_provider = PaymentProviderFactory()

        with self.assertRaises(WebhookEndpointNotFoundError):
            get_webhook_endpoint_by_name_or_raise(
                name=self.endpoint.name,
                provider_id=other_provider.pk,
            )

    def test_get_webhook_endpoint_by_name_or_raise_raises_when_missing(self):
        with self.assertRaises(WebhookEndpointNotFoundError):
            get_webhook_endpoint_by_name_or_raise(
                name="Unknown endpoint"
            )

    def test_get_webhook_endpoint_delivery_statistics_returns_all_metrics(self):
        endpoint = self.endpoint

        endpoint = record_webhook_endpoint_delivery(
            endpoint_id=endpoint.pk,
            successful=True,
        )
        endpoint = record_webhook_endpoint_delivery(
            endpoint_id=endpoint.pk,
            successful=False,
        )
        endpoint = record_webhook_endpoint_delivery(
            endpoint_id=endpoint.pk,
            successful=True,
        )

        statistics = get_webhook_endpoint_delivery_statistics(
            endpoint_id=endpoint.pk
        )

        self.assertEqual(statistics["total_delivery_count"], 3)
        self.assertEqual(statistics["successful_delivery_count"], 2)
        self.assertEqual(statistics["failed_delivery_count"], 1)
        self.assertEqual(statistics["consecutive_failure_count"], 0)
        self.assertAlmostEqual(
            statistics["delivery_success_rate"],
            200 / 3,
        )
        self.assertIsNotNone(statistics["last_delivery_at"])
        self.assertIsNotNone(
            statistics["last_successful_delivery_at"]
        )
        self.assertIsNotNone(statistics["last_failed_delivery_at"])

    def test_get_webhook_endpoint_delivery_statistics_returns_zero_rate_without_deliveries(self):
        statistics = get_webhook_endpoint_delivery_statistics(
            endpoint_id=self.endpoint.pk
        )

        self.assertEqual(statistics["total_delivery_count"], 0)
        self.assertEqual(statistics["successful_delivery_count"], 0)
        self.assertEqual(statistics["failed_delivery_count"], 0)
        self.assertEqual(statistics["consecutive_failure_count"], 0)
        self.assertEqual(statistics["delivery_success_rate"], 0.0)
        self.assertIsNone(statistics["last_delivery_at"])
        self.assertIsNone(statistics["last_successful_delivery_at"])
        self.assertIsNone(statistics["last_failed_delivery_at"])

    def test_get_webhook_endpoint_delivery_statistics_raises_when_missing(self):
        with self.assertRaises(WebhookEndpointNotFoundError):
            get_webhook_endpoint_delivery_statistics(
                endpoint_id=uuid4()
            )

    def test_ready_for_delivery_returns_false_for_pending_endpoint(self):
        self.assertFalse(
            is_webhook_endpoint_ready_for_delivery(
                endpoint_id=self.endpoint.pk
            )
        )

    def test_ready_for_delivery_returns_true_for_active_https_endpoint(self):
        activate_webhook_endpoint(endpoint_id=self.endpoint.pk)

        self.assertTrue(
            is_webhook_endpoint_ready_for_delivery(
                endpoint_id=self.endpoint.pk
            )
        )

    def test_ready_for_delivery_returns_false_for_disabled_endpoint(self):
        activate_webhook_endpoint(endpoint_id=self.endpoint.pk)
        disable_webhook_endpoint(endpoint_id=self.endpoint.pk)

        self.assertFalse(
            is_webhook_endpoint_ready_for_delivery(
                endpoint_id=self.endpoint.pk
            )
        )

    def test_ready_for_delivery_raises_when_endpoint_is_missing(self):
        with self.assertRaises(WebhookEndpointNotFoundError):
            is_webhook_endpoint_ready_for_delivery(
                endpoint_id=uuid4()
            )

    def test_is_subscribed_to_event_returns_true_for_existing_subscription(self):
        endpoint = self.create_endpoint(
            name="Subscribed endpoint",
            subscribed_events=["payment.succeeded"],
        )

        self.assertTrue(
            is_webhook_endpoint_subscribed_to_event(
                endpoint_id=endpoint.pk,
                event_type="payment.succeeded",
            )
        )

    def test_is_subscribed_to_event_returns_false_for_missing_subscription(self):
        self.assertFalse(
            is_webhook_endpoint_subscribed_to_event(
                endpoint_id=self.endpoint.pk,
                event_type="payment.succeeded",
            )
        )

    def test_is_subscribed_to_event_returns_false_for_invalid_event_type(self):
        invalid_values = (None, "", "   ", 123, [], {})

        for value in invalid_values:
            with self.subTest(value=value):
                self.assertFalse(
                    is_webhook_endpoint_subscribed_to_event(
                        endpoint_id=self.endpoint.pk,
                        event_type=value,
                    )
                )

    def test_is_subscribed_to_event_raises_when_endpoint_is_missing(self):
        with self.assertRaises(WebhookEndpointNotFoundError):
            is_webhook_endpoint_subscribed_to_event(
                endpoint_id=uuid4(),
                event_type="payment.succeeded",
            )

    def test_service_does_not_change_delivery_counters_during_configuration_update(self):
        endpoint = record_webhook_endpoint_delivery(
            endpoint_id=self.endpoint.pk,
            successful=False,
        )

        update_webhook_endpoint(
            endpoint_id=endpoint.pk,
            data={"name": "Renamed endpoint"},
        )

        endpoint.refresh_from_db()

        self.assertEqual(endpoint.total_delivery_count, 1)
        self.assertEqual(endpoint.failed_delivery_count, 1)
        self.assertEqual(endpoint.consecutive_failure_count, 1)

    def test_service_does_not_allow_lifecycle_fields_in_configuration_update(self):
        protected_fields = {
            "status": PaymentProviderWebhookEndpoint.Status.ACTIVE,
            "is_active": False,
            "last_verified_at": timezone.now(),
            "last_delivery_at": timezone.now(),
            "total_delivery_count": 10,
            "successful_delivery_count": 10,
            "failed_delivery_count": 0,
            "consecutive_failure_count": 0,
            "activated_at": timezone.now(),
            "disabled_at": timezone.now(),
            "suspended_at": timezone.now(),
        }

        for field, value in protected_fields.items():
            with self.subTest(field=field):
                with self.assertRaises(ValidationError):
                    update_webhook_endpoint(
                        endpoint_id=self.endpoint.pk,
                        data={field: value},
                    )

    def test_update_webhook_endpoint_allows_each_declared_configuration_field(self):
        self.assertEqual(
            UPDATABLE_WEBHOOK_ENDPOINT_FIELDS,
            frozenset(
                {
                    "provider",
                    "provider_account",
                    "name",
                    "description",
                    "url",
                    "environment",
                    "authentication_type",
                    "authentication_config",
                    "signing_secret",
                    "subscribed_events",
                    "custom_headers",
                    "http_method",
                    "timeout_seconds",
                    "maximum_attempts",
                    "retry_interval_seconds",
                    "retry_backoff_multiplier",
                    "maximum_retry_interval_seconds",
                    "verify_ssl",
                    "allow_redirects",
                    "is_primary",
                    "metadata",
                }
            ),
        )

    def test_update_webhook_endpoint_can_clear_optional_json_configuration(self):
        endpoint = update_webhook_endpoint(
            endpoint_id=self.endpoint.pk,
            data={
                "authentication_config": {},
                "custom_headers": {},
                "subscribed_events": [],
                "metadata": {},
            },
        )

        self.assertEqual(endpoint.authentication_config, {})
        self.assertEqual(endpoint.custom_headers, {})
        self.assertEqual(endpoint.subscribed_events, [])
        self.assertEqual(endpoint.metadata, {})

    def test_mark_verified_and_delivery_recording_do_not_change_endpoint_status(self):
        mark_webhook_endpoint_verified(
            endpoint_id=self.endpoint.pk
        )
        endpoint = record_webhook_endpoint_delivery(
            endpoint_id=self.endpoint.pk,
            successful=True,
        )

        self.assertEqual(
            endpoint.status,
            PaymentProviderWebhookEndpoint.Status.PENDING,
        )
        self.assertTrue(endpoint.is_active)

    def test_delivery_success_rate_is_reflected_after_each_delivery(self):
        endpoint = record_webhook_endpoint_delivery(
            endpoint_id=self.endpoint.pk,
            successful=True,
        )
        self.assertEqual(endpoint.delivery_success_rate, 100.0)

        endpoint = record_webhook_endpoint_delivery(
            endpoint_id=endpoint.pk,
            successful=False,
        )
        self.assertEqual(endpoint.delivery_success_rate, 50.0)

    def test_delivery_recording_uses_one_atomic_service_operation(self):
        with patch(
            "core.finance.payment_providers.services.provider_webhooks.payment_provider_webhook_endpoint_service.transaction.atomic",
            wraps=__import__(
                "django.db",
                fromlist=["transaction"],
            ).transaction.atomic,
        ) as atomic:
            record_webhook_endpoint_delivery(
                endpoint_id=self.endpoint.pk,
                successful=True,
            )

        self.assertTrue(atomic.called)