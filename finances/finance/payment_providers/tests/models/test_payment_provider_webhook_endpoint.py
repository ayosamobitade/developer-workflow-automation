from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from core.finance.payment_providers.models.provider_webhooks.payment_provider_webhook_endpoint import (
    PaymentProviderWebhookEndpoint,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_webhook_endpoint_factory import (
    PaymentProviderWebhookEndpointFactory,
)


class PaymentProviderWebhookEndpointFactoryTests(TestCase):
    def test_factory_creates_valid_endpoint(self):
        endpoint = PaymentProviderWebhookEndpointFactory()

        self.assertIsInstance(endpoint, PaymentProviderWebhookEndpoint)
        self.assertIsNotNone(endpoint.pk)
        self.assertIsNotNone(endpoint.provider_id)
        self.assertTrue(endpoint.url.startswith("https://"))
        self.assertEqual(endpoint.status, PaymentProviderWebhookEndpoint.Status.PENDING)
        self.assertEqual(endpoint.environment, PaymentProviderWebhookEndpoint.Environment.LIVE)
        self.assertEqual(endpoint.authentication_type, PaymentProviderWebhookEndpoint.AuthenticationType.NONE)
        self.assertEqual(endpoint.http_method, "POST")
        self.assertTrue(endpoint.is_active)

    def test_factory_creates_distinct_endpoint_names_and_urls(self):
        first = PaymentProviderWebhookEndpointFactory()
        second = PaymentProviderWebhookEndpointFactory()

        self.assertNotEqual(first.name, second.name)
        self.assertNotEqual(first.url, second.url)

    def test_factory_supports_active_trait(self):
        endpoint = PaymentProviderWebhookEndpointFactory(active=True)

        self.assertEqual(endpoint.status, PaymentProviderWebhookEndpoint.Status.ACTIVE)
        self.assertTrue(endpoint.is_active)
        self.assertIsNotNone(endpoint.activated_at)

    def test_factory_supports_suspended_trait(self):
        endpoint = PaymentProviderWebhookEndpointFactory(suspended=True)

        self.assertEqual(endpoint.status, PaymentProviderWebhookEndpoint.Status.SUSPENDED)
        self.assertFalse(endpoint.is_active)
        self.assertIsNotNone(endpoint.suspended_at)
        self.assertTrue(endpoint.suspension_reason)

    def test_factory_supports_disabled_trait(self):
        endpoint = PaymentProviderWebhookEndpointFactory(disabled=True)

        self.assertEqual(endpoint.status, PaymentProviderWebhookEndpoint.Status.DISABLED)
        self.assertFalse(endpoint.is_active)
        self.assertIsNotNone(endpoint.disabled_at)

    def test_factory_supports_delivery_history_trait(self):
        endpoint = PaymentProviderWebhookEndpointFactory(with_delivery_history=True)

        self.assertEqual(endpoint.total_delivery_count, 10)
        self.assertEqual(endpoint.successful_delivery_count, 8)
        self.assertEqual(endpoint.failed_delivery_count, 2)


class PaymentProviderWebhookEndpointModelTests(TestCase):
    def setUp(self):
        self.provider = PaymentProviderFactory()
        self.endpoint = PaymentProviderWebhookEndpointFactory(
            provider=self.provider
        )

    def test_model_uses_expected_database_table(self):
        self.assertEqual(
            PaymentProviderWebhookEndpoint._meta.db_table,
            "payment_provider_webhook_endpoints",
        )

    def test_model_has_expected_app_label(self):
        self.assertEqual(
            PaymentProviderWebhookEndpoint._meta.app_label,
            "payment_providers",
        )

    def test_model_orders_by_provider_and_name(self):
        self.assertEqual(
            PaymentProviderWebhookEndpoint._meta.ordering,
            ("provider", "name"),
        )

    def test_string_representation_contains_name_and_provider(self):
        self.assertEqual(
            str(self.endpoint),
            f"{self.endpoint.name} ({self.provider})",
        )

    def test_primary_key_is_uuid(self):
        self.assertIsNotNone(self.endpoint.pk)
        self.assertEqual(self.endpoint.pk.version, 4)

    def test_default_field_values(self):
        endpoint = PaymentProviderWebhookEndpointFactory()

        self.assertEqual(endpoint.environment, PaymentProviderWebhookEndpoint.Environment.LIVE)
        self.assertEqual(endpoint.status, PaymentProviderWebhookEndpoint.Status.PENDING)
        self.assertEqual(endpoint.authentication_type, PaymentProviderWebhookEndpoint.AuthenticationType.NONE)
        self.assertEqual(endpoint.authentication_config, {})
        self.assertEqual(endpoint.signing_secret, "")
        self.assertEqual(endpoint.subscribed_events, ["payment.successful", "payment.failed"])
        self.assertEqual(endpoint.custom_headers, {})
        self.assertEqual(endpoint.http_method, "POST")
        self.assertEqual(endpoint.timeout_seconds, 30)
        self.assertEqual(endpoint.maximum_attempts, 5)
        self.assertEqual(endpoint.retry_interval_seconds, 60)
        self.assertEqual(endpoint.retry_backoff_multiplier, Decimal("2.00"))
        self.assertEqual(endpoint.maximum_retry_interval_seconds, 3600)
        self.assertTrue(endpoint.verify_ssl)
        self.assertFalse(endpoint.allow_redirects)
        self.assertEqual(endpoint.consecutive_failure_count, 0)
        self.assertEqual(endpoint.total_delivery_count, 0)
        self.assertEqual(endpoint.successful_delivery_count, 0)
        self.assertEqual(endpoint.failed_delivery_count, 0)
        self.assertFalse(endpoint.is_primary)
        self.assertTrue(endpoint.is_active)
        self.assertEqual(endpoint.metadata, {})

    def test_optional_provider_account_defaults_to_none(self):
        self.assertIsNone(self.endpoint.provider_account_id)

    def test_provider_relationship_uses_expected_related_name(self):
        self.assertIn(
            self.endpoint,
            self.provider.webhook_endpoints.all(),
        )

    def test_provider_account_can_be_null(self):
        self.endpoint.provider_account = None
        self.endpoint.save()

        self.assertIsNone(self.endpoint.provider_account_id)

    def test_save_uppercases_http_method(self):
        self.endpoint.http_method = "patch"
        self.endpoint.save()

        self.endpoint.refresh_from_db()
        self.assertEqual(self.endpoint.http_method, "PATCH")

    def test_save_uppercases_mixed_case_http_method(self):
        self.endpoint.http_method = "pAtCh"
        self.endpoint.save()

        self.assertEqual(self.endpoint.http_method, "PATCH")

    def test_save_persists_valid_json_configuration(self):
        self.endpoint.authentication_config = {"scheme": "bearer"}
        self.endpoint.custom_headers = {"X-Source": "test"}
        self.endpoint.metadata = {"source": "unit-test"}
        self.endpoint.subscribed_events = ["payment.created"]
        self.endpoint.save()

        self.endpoint.refresh_from_db()

        self.assertEqual(self.endpoint.authentication_config, {"scheme": "bearer"})
        self.assertEqual(self.endpoint.custom_headers, {"X-Source": "test"})
        self.assertEqual(self.endpoint.metadata, {"source": "unit-test"})
        self.assertEqual(self.endpoint.subscribed_events, ["payment.created"])

    def test_save_updates_updated_at(self):
        original_updated_at = self.endpoint.updated_at
        self.endpoint.name = "Updated webhook endpoint"
        self.endpoint.save()
        self.endpoint.refresh_from_db()

        self.assertGreaterEqual(self.endpoint.updated_at, original_updated_at)

    def test_created_at_is_populated(self):
        self.assertIsNotNone(self.endpoint.created_at)

    def test_accepts_deliveries_for_active_endpoint(self):
        self.endpoint.activate()

        self.assertTrue(self.endpoint.accepts_deliveries)

    def test_does_not_accept_deliveries_when_pending(self):
        self.assertFalse(self.endpoint.accepts_deliveries)

    def test_does_not_accept_deliveries_when_inactive(self):
        self.endpoint.status = PaymentProviderWebhookEndpoint.Status.INACTIVE
        self.endpoint.is_active = False
        self.endpoint.save()

        self.assertFalse(self.endpoint.accepts_deliveries)

    def test_does_not_accept_deliveries_when_disabled(self):
        self.endpoint.disable()

        self.assertFalse(self.endpoint.accepts_deliveries)

    def test_has_subscriptions_when_events_are_configured(self):
        self.assertTrue(self.endpoint.has_subscriptions)

    def test_has_no_subscriptions_when_event_list_is_empty(self):
        self.endpoint.subscribed_events = []

        self.assertFalse(self.endpoint.has_subscriptions)

    def test_delivery_success_rate_is_zero_without_deliveries(self):
        self.endpoint.total_delivery_count = 0
        self.endpoint.successful_delivery_count = 0

        self.assertEqual(self.endpoint.delivery_success_rate, 0.0)

    def test_delivery_success_rate_is_calculated_as_percentage(self):
        self.endpoint.total_delivery_count = 20
        self.endpoint.successful_delivery_count = 15

        self.assertEqual(self.endpoint.delivery_success_rate, 75.0)

    def test_delivery_success_rate_can_be_one_hundred_percent(self):
        self.endpoint.total_delivery_count = 5
        self.endpoint.successful_delivery_count = 5

        self.assertEqual(self.endpoint.delivery_success_rate, 100.0)

    def test_is_subscribed_to_existing_event(self):
        self.assertTrue(self.endpoint.is_subscribed_to("payment.successful"))

    def test_is_subscribed_to_unknown_event(self):
        self.assertFalse(self.endpoint.is_subscribed_to("payment.refunded"))

    def test_is_subscribed_to_rejects_empty_event_type(self):
        self.assertFalse(self.endpoint.is_subscribed_to(""))

    def test_is_subscribed_to_rejects_whitespace_event_type(self):
        self.assertFalse(self.endpoint.is_subscribed_to("   "))

    def test_is_subscribed_to_rejects_non_string_event_type(self):
        self.assertFalse(self.endpoint.is_subscribed_to(None))
        self.assertFalse(self.endpoint.is_subscribed_to(123))

    def test_activate_sets_active_state_and_timestamp(self):
        self.endpoint.status = PaymentProviderWebhookEndpoint.Status.SUSPENDED
        self.endpoint.is_active = False
        self.endpoint.suspended_at = timezone.now()
        self.endpoint.suspension_reason = "Previous suspension"
        self.endpoint.disabled_at = timezone.now()

        self.endpoint.activate()

        self.assertEqual(self.endpoint.status, PaymentProviderWebhookEndpoint.Status.ACTIVE)
        self.assertTrue(self.endpoint.is_active)
        self.assertIsNotNone(self.endpoint.activated_at)
        self.assertIsNone(self.endpoint.disabled_at)
        self.assertIsNone(self.endpoint.suspended_at)
        self.assertEqual(self.endpoint.suspension_reason, "")

    def test_activate_can_update_instance_without_saving(self):
        self.endpoint.activate(save=False)

        self.assertEqual(self.endpoint.status, PaymentProviderWebhookEndpoint.Status.ACTIVE)
        self.assertTrue(self.endpoint.is_active)
        self.assertIsNotNone(self.endpoint.activated_at)

        self.endpoint.refresh_from_db()
        self.assertEqual(self.endpoint.status, PaymentProviderWebhookEndpoint.Status.PENDING)

    def test_disable_sets_disabled_state_and_timestamp(self):
        self.endpoint.disable()

        self.assertEqual(self.endpoint.status, PaymentProviderWebhookEndpoint.Status.DISABLED)
        self.assertFalse(self.endpoint.is_active)
        self.assertIsNotNone(self.endpoint.disabled_at)

    def test_disable_can_update_instance_without_saving(self):
        self.endpoint.disable(save=False)

        self.assertEqual(self.endpoint.status, PaymentProviderWebhookEndpoint.Status.DISABLED)
        self.assertFalse(self.endpoint.is_active)
        self.assertIsNotNone(self.endpoint.disabled_at)

        self.endpoint.refresh_from_db()
        self.assertEqual(self.endpoint.status, PaymentProviderWebhookEndpoint.Status.PENDING)

    def test_suspend_sets_suspended_state_timestamp_and_reason(self):
        self.endpoint.suspend("Repeated delivery failures")

        self.assertEqual(self.endpoint.status, PaymentProviderWebhookEndpoint.Status.SUSPENDED)
        self.assertFalse(self.endpoint.is_active)
        self.assertIsNotNone(self.endpoint.suspended_at)
        self.assertEqual(self.endpoint.suspension_reason, "Repeated delivery failures")

    def test_suspend_uses_empty_reason_when_reason_is_falsy(self):
        self.endpoint.suspend(None)

        self.assertEqual(self.endpoint.suspension_reason, "")

    def test_suspend_can_update_instance_without_saving(self):
        self.endpoint.suspend("Manual suspension", save=False)

        self.assertEqual(self.endpoint.status, PaymentProviderWebhookEndpoint.Status.SUSPENDED)
        self.assertFalse(self.endpoint.is_active)
        self.assertIsNotNone(self.endpoint.suspended_at)

        self.endpoint.refresh_from_db()
        self.assertEqual(self.endpoint.status, PaymentProviderWebhookEndpoint.Status.PENDING)

    def test_clean_rejects_non_https_url(self):
        self.endpoint.url = "http://webhooks.example.com/events"

        with self.assertRaises(ValidationError) as context:
            self.endpoint.full_clean()

        self.assertIn("url", context.exception.message_dict)

    def test_clean_accepts_https_url_case_insensitively(self):
        self.endpoint.url = "HTTPS://webhooks.example.com/events"
        self.endpoint.full_clean()

    def test_clean_rejects_non_dict_authentication_config(self):
        self.endpoint.authentication_config = ["invalid"]

        with self.assertRaises(ValidationError) as context:
            self.endpoint.full_clean()

        self.assertIn("authentication_config", context.exception.message_dict)

    def test_clean_rejects_non_dict_custom_headers(self):
        self.endpoint.custom_headers = ["invalid"]

        with self.assertRaises(ValidationError) as context:
            self.endpoint.full_clean()

        self.assertIn("custom_headers", context.exception.message_dict)

    def test_clean_rejects_non_list_subscribed_events(self):
        self.endpoint.subscribed_events = {"payment.created": True}

        with self.assertRaises(ValidationError) as context:
            self.endpoint.full_clean()

        self.assertIn("subscribed_events", context.exception.message_dict)

    def test_clean_rejects_empty_subscribed_event(self):
        self.endpoint.subscribed_events = ["payment.created", " "]

        with self.assertRaises(ValidationError) as context:
            self.endpoint.full_clean()

        self.assertIn("subscribed_events", context.exception.message_dict)

    def test_clean_rejects_non_string_subscribed_event(self):
        self.endpoint.subscribed_events = ["payment.created", 123]

        with self.assertRaises(ValidationError) as context:
            self.endpoint.full_clean()

        self.assertIn("subscribed_events", context.exception.message_dict)

    def test_clean_rejects_duplicate_subscribed_events(self):
        self.endpoint.subscribed_events = [
            "payment.created",
            "payment.created",
        ]

        with self.assertRaises(ValidationError) as context:
            self.endpoint.full_clean()

        self.assertIn("subscribed_events", context.exception.message_dict)

    def test_clean_rejects_non_dict_metadata(self):
        self.endpoint.metadata = ["invalid"]

        with self.assertRaises(ValidationError) as context:
            self.endpoint.full_clean()

        self.assertIn("metadata", context.exception.message_dict)

    def test_clean_rejects_zero_timeout(self):
        self.endpoint.timeout_seconds = 0

        with self.assertRaises(ValidationError) as context:
            self.endpoint.full_clean()

        self.assertIn("timeout_seconds", context.exception.message_dict)

    def test_clean_rejects_zero_maximum_attempts(self):
        self.endpoint.maximum_attempts = 0

        with self.assertRaises(ValidationError) as context:
            self.endpoint.full_clean()

        self.assertIn("maximum_attempts", context.exception.message_dict)

    def test_clean_rejects_backoff_multiplier_below_one(self):
        self.endpoint.retry_backoff_multiplier = Decimal("0.99")

        with self.assertRaises(ValidationError) as context:
            self.endpoint.full_clean()

        self.assertIn("retry_backoff_multiplier", context.exception.message_dict)

    def test_clean_rejects_successful_count_greater_than_total(self):
        self.endpoint.total_delivery_count = 2
        self.endpoint.successful_delivery_count = 3

        with self.assertRaises(ValidationError) as context:
            self.endpoint.full_clean()

        self.assertIn("successful_delivery_count", context.exception.message_dict)

    def test_clean_rejects_failed_count_greater_than_total(self):
        self.endpoint.total_delivery_count = 2
        self.endpoint.failed_delivery_count = 3

        with self.assertRaises(ValidationError) as context:
            self.endpoint.full_clean()

        self.assertIn("failed_delivery_count", context.exception.message_dict)

    def test_clean_rejects_active_status_with_inactive_flag(self):
        self.endpoint.status = PaymentProviderWebhookEndpoint.Status.ACTIVE
        self.endpoint.is_active = False

        with self.assertRaises(ValidationError) as context:
            self.endpoint.full_clean()

        self.assertIn("is_active", context.exception.message_dict)

    def test_clean_rejects_disabled_status_with_active_flag(self):
        self.endpoint.status = PaymentProviderWebhookEndpoint.Status.DISABLED
        self.endpoint.is_active = True
        self.endpoint.disabled_at = timezone.now()

        with self.assertRaises(ValidationError) as context:
            self.endpoint.full_clean()

        self.assertIn("is_active", context.exception.message_dict)

    def test_clean_rejects_suspended_status_with_active_flag(self):
        self.endpoint.status = PaymentProviderWebhookEndpoint.Status.SUSPENDED
        self.endpoint.is_active = True
        self.endpoint.suspended_at = timezone.now()

        with self.assertRaises(ValidationError) as context:
            self.endpoint.full_clean()

        self.assertIn("is_active", context.exception.message_dict)

    def test_clean_requires_suspension_timestamp(self):
        self.endpoint.status = PaymentProviderWebhookEndpoint.Status.SUSPENDED
        self.endpoint.is_active = False
        self.endpoint.suspended_at = None

        with self.assertRaises(ValidationError) as context:
            self.endpoint.full_clean()

        self.assertIn("suspended_at", context.exception.message_dict)

    def test_clean_requires_disabled_timestamp(self):
        self.endpoint.status = PaymentProviderWebhookEndpoint.Status.DISABLED
        self.endpoint.is_active = False
        self.endpoint.disabled_at = None

        with self.assertRaises(ValidationError) as context:
            self.endpoint.full_clean()

        self.assertIn("disabled_at", context.exception.message_dict)

    def test_clean_allows_null_json_fields(self):
        self.endpoint.authentication_config = None
        self.endpoint.custom_headers = None
        self.endpoint.subscribed_events = None
        self.endpoint.metadata = None

        self.endpoint.full_clean()

    def test_database_constraint_rejects_zero_timeout(self):
        self.endpoint.timeout_seconds = 0

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.endpoint.save(validate=False)

    def test_database_constraint_rejects_zero_maximum_attempts(self):
        self.endpoint.maximum_attempts = 0

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.endpoint.save(validate=False)

    def test_database_constraint_rejects_backoff_below_one(self):
        self.endpoint.retry_backoff_multiplier = Decimal("0.50")

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.endpoint.save(validate=False)

    def test_database_constraint_rejects_successful_count_above_total(self):
        self.endpoint.total_delivery_count = 1
        self.endpoint.successful_delivery_count = 2

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.endpoint.save(validate=False)

    def test_database_constraint_rejects_failed_count_above_total(self):
        self.endpoint.total_delivery_count = 1
        self.endpoint.failed_delivery_count = 2

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.endpoint.save(validate=False)

    def test_indexes_are_defined(self):
        index_names = {
            index.name
            for index in PaymentProviderWebhookEndpoint._meta.indexes
        }

        self.assertSetEqual(
            index_names,
            {
                "ppwh_ep_provider_status_idx",
                "ppwh_ep_provider_env_idx",
                "ppwh_ep_status_delivery_idx",
                "ppwh_ep_active_primary_idx",
            },
        )

    def test_check_constraints_are_defined(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentProviderWebhookEndpoint._meta.constraints
        }

        self.assertSetEqual(
            constraint_names,
            {
                "ppwh_ep_timeout_gte_1",
                "ppwh_ep_max_attempts_gte_1",
                "ppwh_ep_backoff_gte_1",
                "ppwh_ep_success_lte_total",
                "ppwh_ep_failed_lte_total",
            },
        )

    def test_nullable_delivery_timestamps_can_be_set(self):
        self.assertIsNone(self.endpoint.last_verified_at)
        self.assertIsNone(self.endpoint.last_delivery_at)
        self.assertIsNone(self.endpoint.last_successful_delivery_at)
        self.assertIsNone(self.endpoint.last_failed_delivery_at)

        timestamp = timezone.now()
        self.endpoint.last_verified_at = timestamp
        self.endpoint.last_delivery_at = timestamp
        self.endpoint.last_successful_delivery_at = timestamp
        self.endpoint.last_failed_delivery_at = timestamp
        self.endpoint.save()
        self.endpoint.refresh_from_db()

        self.assertIsNotNone(self.endpoint.last_verified_at)
        self.assertIsNotNone(self.endpoint.last_delivery_at)
        self.assertIsNotNone(self.endpoint.last_successful_delivery_at)
        self.assertIsNotNone(self.endpoint.last_failed_delivery_at)

    def test_endpoint_can_be_created_with_custom_retry_configuration(self):
        endpoint = PaymentProviderWebhookEndpointFactory(
            timeout_seconds=90,
            maximum_attempts=7,
            retry_interval_seconds=180,
            retry_backoff_multiplier=Decimal("1.50"),
            maximum_retry_interval_seconds=7200,
        )

        self.assertEqual(endpoint.timeout_seconds, 90)
        self.assertEqual(endpoint.maximum_attempts, 7)
        self.assertEqual(endpoint.retry_interval_seconds, 180)
        self.assertEqual(endpoint.retry_backoff_multiplier, Decimal("1.50"))
        self.assertEqual(endpoint.maximum_retry_interval_seconds, 7200)

    def test_endpoint_can_be_created_with_delivery_statistics(self):
        endpoint = PaymentProviderWebhookEndpointFactory(
            total_delivery_count=100,
            successful_delivery_count=90,
            failed_delivery_count=10,
            consecutive_failure_count=2,
        )

        self.assertEqual(endpoint.total_delivery_count, 100)
        self.assertEqual(endpoint.successful_delivery_count, 90)
        self.assertEqual(endpoint.failed_delivery_count, 10)
        self.assertEqual(endpoint.consecutive_failure_count, 2)

    def test_endpoint_can_be_created_with_different_environment(self):
        endpoint = PaymentProviderWebhookEndpointFactory(
            environment=PaymentProviderWebhookEndpoint.Environment.TEST
        )

        self.assertEqual(endpoint.environment, PaymentProviderWebhookEndpoint.Environment.TEST)

    def test_endpoint_can_be_created_with_different_authentication_types(self):
        for authentication_type in PaymentProviderWebhookEndpoint.AuthenticationType.values:
            with self.subTest(authentication_type=authentication_type):
                endpoint = PaymentProviderWebhookEndpointFactory(
                    authentication_type=authentication_type,
                )

                self.assertEqual(endpoint.authentication_type, authentication_type)

    def test_activation_clears_previous_suspension_and_disablement(self):
        self.endpoint.status = PaymentProviderWebhookEndpoint.Status.SUSPENDED
        self.endpoint.is_active = False
        self.endpoint.suspended_at = timezone.now()
        self.endpoint.disabled_at = timezone.now()
        self.endpoint.suspension_reason = "Maintenance"
        self.endpoint.save()

        self.endpoint.activate()

        self.endpoint.refresh_from_db()
        self.assertEqual(self.endpoint.status, PaymentProviderWebhookEndpoint.Status.ACTIVE)
        self.assertTrue(self.endpoint.is_active)
        self.assertIsNone(self.endpoint.suspended_at)
        self.assertIsNone(self.endpoint.disabled_at)
        self.assertEqual(self.endpoint.suspension_reason, "")

    def test_disable_preserves_other_delivery_statistics(self):
        self.endpoint.total_delivery_count = 5
        self.endpoint.successful_delivery_count = 4
        self.endpoint.failed_delivery_count = 1
        self.endpoint.save()

        self.endpoint.disable()
        self.endpoint.refresh_from_db()

        self.assertEqual(self.endpoint.total_delivery_count, 5)
        self.assertEqual(self.endpoint.successful_delivery_count, 4)
        self.assertEqual(self.endpoint.failed_delivery_count, 1)

    def test_suspend_preserves_other_delivery_statistics(self):
        self.endpoint.total_delivery_count = 5
        self.endpoint.successful_delivery_count = 4
        self.endpoint.failed_delivery_count = 1
        self.endpoint.save()

        self.endpoint.suspend("Repeated failures")
        self.endpoint.refresh_from_db()

        self.assertEqual(self.endpoint.total_delivery_count, 5)
        self.assertEqual(self.endpoint.successful_delivery_count, 4)
        self.assertEqual(self.endpoint.failed_delivery_count, 1)

    def test_timestamp_fields_use_timezone_aware_values(self):
        self.endpoint.activate()

        self.assertIsNotNone(self.endpoint.activated_at)
        self.assertIsNotNone(self.endpoint.activated_at.utcoffset())

    def test_unused_import_guard(self):
        self.assertGreaterEqual(
            self.endpoint.created_at,
            timezone.now() - timedelta(days=1),
        )