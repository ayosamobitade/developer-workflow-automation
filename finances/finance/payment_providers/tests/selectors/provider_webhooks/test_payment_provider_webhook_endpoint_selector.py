from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from core.finance.payment_providers.models.provider_webhooks.payment_provider_webhook_endpoint import (
    PaymentProviderWebhookEndpoint,
)
from core.finance.payment_providers.selectors.provider_webhooks.payment_provider_webhook_endpoint_selector import (
    get_active_webhook_endpoints,
    get_disabled_webhook_endpoints,
    get_failed_webhook_endpoints,
    get_inactive_webhook_endpoints,
    get_pending_webhook_endpoints,
    get_primary_webhook_endpoints,
    get_recent_webhook_endpoints,
    get_suspended_webhook_endpoints,
    get_unverified_webhook_endpoints,
    get_webhook_endpoint_by_id,
    get_webhook_endpoint_by_name,
    get_webhook_endpoint_queryset,
    get_webhook_endpoints,
    get_webhook_endpoints_accepting_deliveries,
    get_webhook_endpoints_by_authentication_type,
    get_webhook_endpoints_by_environment,
    get_webhook_endpoints_by_status,
    get_webhook_endpoints_due_for_verification,
    get_webhook_endpoints_for_provider,
    get_webhook_endpoints_for_provider_account,
    get_webhook_endpoints_not_accepting_deliveries,
    get_webhook_endpoints_subscribed_to,
    get_webhook_endpoints_verified,
    get_webhook_endpoints_with_authentication,
    get_webhook_endpoints_with_delivery_activity,
    get_webhook_endpoints_with_failures,
    get_webhook_endpoints_with_failed_deliveries,
    get_webhook_endpoints_with_signing_secrets,
    get_webhook_endpoints_with_subscriptions,
    get_webhook_endpoints_with_successful_deliveries,
    get_webhook_endpoints_without_delivery_activity,
    search_webhook_endpoints,
)
from core.finance.payment_providers.tests.factories.payment_provider_webhook_endpoint_factory import (
    PaymentProviderWebhookEndpointFactory,
)


class PaymentProviderWebhookEndpointSelectorTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.endpoint = PaymentProviderWebhookEndpointFactory(
            name="Primary Payments Webhook",
            description="Receives payment event notifications.",
            subscribed_events=[
                "payment.successful",
                "payment.failed",
            ],
        )
        cls.provider = cls.endpoint.provider

    def create_endpoint(self, **kwargs):
        return PaymentProviderWebhookEndpointFactory(**kwargs)

    def endpoint_ids(self, queryset):
        return set(queryset.values_list("pk", flat=True))

    def test_get_webhook_endpoint_queryset_returns_all_endpoints(self):
        another_endpoint = self.create_endpoint()

        queryset = get_webhook_endpoint_queryset()

        self.assertEqual(
            self.endpoint_ids(queryset),
            {self.endpoint.pk, another_endpoint.pk},
        )

    def test_get_webhook_endpoint_queryset_optimizes_related_objects(self):
        queryset = get_webhook_endpoint_queryset(optimize=True)
        endpoint = queryset.get(pk=self.endpoint.pk)

        self.assertIn("provider", endpoint._state.fields_cache)
        self.assertIn("provider_account", endpoint._state.fields_cache)

    def test_get_webhook_endpoint_queryset_can_disable_optimization(self):
        queryset = get_webhook_endpoint_queryset(optimize=False)
        endpoint = queryset.get(pk=self.endpoint.pk)

        self.assertNotIn("provider", endpoint._state.fields_cache)
        self.assertNotIn("provider_account", endpoint._state.fields_cache)

    def test_get_webhook_endpoint_by_id_returns_matching_endpoint(self):
        result = get_webhook_endpoint_by_id(self.endpoint.pk)

        self.assertEqual(result, self.endpoint)

    def test_get_webhook_endpoint_by_id_returns_none_for_missing_id(self):
        result = get_webhook_endpoint_by_id(
            "00000000-0000-0000-0000-000000000000"
        )

        self.assertIsNone(result)

    def test_get_webhook_endpoint_by_id_returns_none_for_none_id(self):
        self.assertIsNone(get_webhook_endpoint_by_id(None))

    def test_get_webhook_endpoint_by_name_returns_matching_endpoint(self):
        result = get_webhook_endpoint_by_name("Primary Payments Webhook")

        self.assertEqual(result, self.endpoint)

    def test_get_webhook_endpoint_by_name_strips_surrounding_whitespace(self):
        result = get_webhook_endpoint_by_name(
            "  Primary Payments Webhook  "
        )

        self.assertEqual(result, self.endpoint)

    def test_get_webhook_endpoint_by_name_can_filter_by_provider(self):
        other_provider_endpoint = self.create_endpoint(
            name="Primary Payments Webhook"
        )

        result = get_webhook_endpoint_by_name(
            "Primary Payments Webhook",
            provider_id=self.provider.pk,
        )

        self.assertEqual(result, self.endpoint)
        self.assertNotEqual(result, other_provider_endpoint)

    def test_get_webhook_endpoint_by_name_returns_none_for_wrong_provider(self):
        other_endpoint = self.create_endpoint()

        result = get_webhook_endpoint_by_name(
            self.endpoint.name,
            provider_id=other_endpoint.provider_id,
        )

        self.assertIsNone(result)

    def test_get_webhook_endpoint_by_name_returns_none_for_invalid_name(self):
        for name in (None, "", "   ", 123):
            with self.subTest(name=name):
                self.assertIsNone(get_webhook_endpoint_by_name(name))

    def test_get_webhook_endpoints_combines_supplied_filters(self):
        matching_endpoint = self.create_endpoint(
            provider=self.provider,
            name="Production Payments",
            status=PaymentProviderWebhookEndpoint.Status.ACTIVE,
            environment=PaymentProviderWebhookEndpoint.Environment.LIVE,
            authentication_type=(
                PaymentProviderWebhookEndpoint.AuthenticationType.BEARER
            ),
            is_active=True,
            is_primary=True,
            subscribed_events=["payment.successful"],
        )
        self.create_endpoint(
            provider=self.provider,
            name="Production Payments",
            status=PaymentProviderWebhookEndpoint.Status.PENDING,
            environment=PaymentProviderWebhookEndpoint.Environment.LIVE,
            authentication_type=(
                PaymentProviderWebhookEndpoint.AuthenticationType.BEARER
            ),
            is_active=True,
            is_primary=True,
            subscribed_events=["payment.successful"],
        )

        queryset = get_webhook_endpoints(
            provider_id=self.provider.pk,
            name="production",
            status=PaymentProviderWebhookEndpoint.Status.ACTIVE,
            environment=PaymentProviderWebhookEndpoint.Environment.LIVE,
            authentication_type=(
                PaymentProviderWebhookEndpoint.AuthenticationType.BEARER
            ),
            is_active=True,
            is_primary=True,
            event_type="payment.successful",
        )

        self.assertEqual(list(queryset), [matching_endpoint])

    def test_get_webhook_endpoints_filters_by_provider(self):
        other_endpoint = self.create_endpoint()

        queryset = get_webhook_endpoints(provider_id=self.provider.pk)

        self.assertIn(self.endpoint, queryset)
        self.assertNotIn(other_endpoint, queryset)

    def test_get_webhook_endpoints_filters_by_name_case_insensitively(self):
        queryset = get_webhook_endpoints(name="PRIMARY PAYMENTS")

        self.assertIn(self.endpoint, queryset)

    def test_get_webhook_endpoints_returns_empty_for_non_string_name(self):
        self.assertFalse(get_webhook_endpoints(name=123).exists())

    def test_get_webhook_endpoints_filters_by_status(self):
        queryset = get_webhook_endpoints(
            status=PaymentProviderWebhookEndpoint.Status.PENDING
        )

        self.assertIn(self.endpoint, queryset)

    def test_get_webhook_endpoints_filters_by_environment(self):
        queryset = get_webhook_endpoints(
            environment=PaymentProviderWebhookEndpoint.Environment.LIVE
        )

        self.assertIn(self.endpoint, queryset)

    def test_get_webhook_endpoints_filters_by_authentication_type(self):
        queryset = get_webhook_endpoints(
            authentication_type=(
                PaymentProviderWebhookEndpoint.AuthenticationType.NONE
            )
        )

        self.assertIn(self.endpoint, queryset)

    def test_get_webhook_endpoints_filters_by_active_flag(self):
        queryset = get_webhook_endpoints(is_active=True)

        self.assertIn(self.endpoint, queryset)

    def test_get_webhook_endpoints_filters_by_primary_flag(self):
        primary_endpoint = self.create_endpoint(
            provider=self.provider,
            is_primary=True,
        )

        queryset = get_webhook_endpoints(is_primary=True)

        self.assertEqual(list(queryset), [primary_endpoint])

    def test_get_webhook_endpoints_filters_endpoints_accepting_deliveries(self):
        accepting_endpoint = self.create_endpoint(
            provider=self.provider,
            status=PaymentProviderWebhookEndpoint.Status.ACTIVE,
            is_active=True,
        )
        self.create_endpoint(
            provider=self.provider,
            status=PaymentProviderWebhookEndpoint.Status.PENDING,
            is_active=True,
        )

        queryset = get_webhook_endpoints(accepts_deliveries=True)

        self.assertEqual(list(queryset), [accepting_endpoint])

    def test_get_webhook_endpoints_filters_endpoints_not_accepting_deliveries(self):
        accepting_endpoint = self.create_endpoint(
            provider=self.provider,
            status=PaymentProviderWebhookEndpoint.Status.ACTIVE,
            is_active=True,
        )
        non_accepting_endpoint = self.create_endpoint(
            provider=self.provider,
            status=PaymentProviderWebhookEndpoint.Status.PENDING,
            is_active=True,
        )

        queryset = get_webhook_endpoints(accepts_deliveries=False)

        self.assertIn(non_accepting_endpoint, queryset)
        self.assertNotIn(accepting_endpoint, queryset)

    def test_get_webhook_endpoints_filters_by_event_type(self):
        queryset = get_webhook_endpoints(
            event_type="payment.successful"
        )

        self.assertIn(self.endpoint, queryset)

    def test_get_webhook_endpoints_returns_empty_for_invalid_event_type(self):
        for event_type in ("", "   ", 123):
            with self.subTest(event_type=event_type):
                self.assertFalse(
                    get_webhook_endpoints(event_type=event_type).exists()
                )

    def test_get_webhook_endpoints_filters_by_creation_date_range(self):
        lower_bound = self.endpoint.created_at - timedelta(seconds=1)
        upper_bound = self.endpoint.created_at + timedelta(seconds=1)

        queryset = get_webhook_endpoints(
            created_after=lower_bound,
            created_before=upper_bound,
        )

        self.assertIn(self.endpoint, queryset)

    def test_get_webhook_endpoints_filters_by_last_delivery_date_range(self):
        delivery_time = timezone.now()
        delivered_endpoint = self.create_endpoint(
            provider=self.provider,
            last_delivery_at=delivery_time,
        )
        self.create_endpoint(
            provider=self.provider,
            last_delivery_at=None,
        )

        queryset = get_webhook_endpoints(
            last_delivery_after=delivery_time - timedelta(seconds=1),
            last_delivery_before=delivery_time + timedelta(seconds=1),
        )

        self.assertEqual(list(queryset), [delivered_endpoint])

    def test_get_webhook_endpoints_for_provider_returns_provider_endpoints(self):
        other_endpoint = self.create_endpoint()

        queryset = get_webhook_endpoints_for_provider(self.provider.pk)

        self.assertIn(self.endpoint, queryset)
        self.assertNotIn(other_endpoint, queryset)

    def test_get_webhook_endpoints_for_provider_returns_empty_for_none(self):
        self.assertFalse(
            get_webhook_endpoints_for_provider(None).exists()
        )

    def test_get_webhook_endpoints_for_provider_account_returns_empty_for_none(self):
        self.assertFalse(
            get_webhook_endpoints_for_provider_account(None).exists()
        )

    def test_get_webhook_endpoints_for_provider_account_filters_by_account(self):
        queryset = get_webhook_endpoints_for_provider_account(
            provider_account_id=-1
        )

        self.assertFalse(queryset.exists())

    def test_get_webhook_endpoints_by_status_returns_matching_endpoints(self):
        queryset = get_webhook_endpoints_by_status(
            PaymentProviderWebhookEndpoint.Status.PENDING
        )

        self.assertIn(self.endpoint, queryset)

    def test_get_pending_webhook_endpoints_returns_pending_endpoints(self):
        pending_endpoint = self.create_endpoint(
            provider=self.provider,
            status=PaymentProviderWebhookEndpoint.Status.PENDING,
        )
        self.create_endpoint(
            provider=self.provider,
            status=PaymentProviderWebhookEndpoint.Status.ACTIVE,
        )

        queryset = get_pending_webhook_endpoints()

        self.assertEqual(list(queryset), [pending_endpoint])

    def test_get_active_webhook_endpoints_requires_active_status_and_flag(self):
        active_endpoint = self.create_endpoint(
            provider=self.provider,
            status=PaymentProviderWebhookEndpoint.Status.ACTIVE,
            is_active=True,
        )
        self.create_endpoint(
            provider=self.provider,
            status=PaymentProviderWebhookEndpoint.Status.INACTIVE,
            is_active=False,
        )

        queryset = get_active_webhook_endpoints()

        self.assertEqual(list(queryset), [active_endpoint])

    def test_get_inactive_webhook_endpoints_returns_inactive_flag_records(self):
        inactive_endpoint = self.create_endpoint(
            provider=self.provider,
            status=PaymentProviderWebhookEndpoint.Status.INACTIVE,
            is_active=False,
        )
        self.create_endpoint(
            provider=self.provider,
            status=PaymentProviderWebhookEndpoint.Status.PENDING,
            is_active=True,
        )

        queryset = get_inactive_webhook_endpoints()

        self.assertEqual(list(queryset), [inactive_endpoint])

    def test_get_suspended_webhook_endpoints_returns_suspended_records(self):
        suspended_endpoint = self.create_endpoint(
            provider=self.provider,
            suspended=True,
        )

        queryset = get_suspended_webhook_endpoints()

        self.assertEqual(list(queryset), [suspended_endpoint])

    def test_get_disabled_webhook_endpoints_returns_disabled_records(self):
        disabled_endpoint = self.create_endpoint(
            provider=self.provider,
            disabled=True,
        )

        queryset = get_disabled_webhook_endpoints()

        self.assertEqual(list(queryset), [disabled_endpoint])

    def test_get_failed_webhook_endpoints_returns_failed_records(self):
        failed_endpoint = self.create_endpoint(
            provider=self.provider,
            failed=True,
        )

        queryset = get_failed_webhook_endpoints()

        self.assertEqual(list(queryset), [failed_endpoint])

    def test_get_webhook_endpoints_accepting_deliveries_returns_eligible_records(self):
        accepting_endpoint = self.create_endpoint(
            provider=self.provider,
            status=PaymentProviderWebhookEndpoint.Status.ACTIVE,
            is_active=True,
        )
        self.create_endpoint(
            provider=self.provider,
            status=PaymentProviderWebhookEndpoint.Status.PENDING,
            is_active=True,
        )
        self.create_endpoint(
            provider=self.provider,
            status=PaymentProviderWebhookEndpoint.Status.ACTIVE,
            is_active=False,
        )

        queryset = get_webhook_endpoints_accepting_deliveries()

        self.assertEqual(list(queryset), [accepting_endpoint])

    def test_get_webhook_endpoints_not_accepting_deliveries_excludes_eligible_records(self):
        accepting_endpoint = self.create_endpoint(
            provider=self.provider,
            status=PaymentProviderWebhookEndpoint.Status.ACTIVE,
            is_active=True,
        )
        non_accepting_endpoint = self.create_endpoint(
            provider=self.provider,
            status=PaymentProviderWebhookEndpoint.Status.PENDING,
            is_active=True,
        )

        queryset = get_webhook_endpoints_not_accepting_deliveries()

        self.assertIn(non_accepting_endpoint, queryset)
        self.assertNotIn(accepting_endpoint, queryset)

    def test_get_primary_webhook_endpoints_returns_primary_records(self):
        primary_endpoint = self.create_endpoint(
            provider=self.provider,
            is_primary=True,
        )
        self.create_endpoint(
            provider=self.provider,
            is_primary=False,
        )

        queryset = get_primary_webhook_endpoints()

        self.assertEqual(list(queryset), [primary_endpoint])

    def test_get_primary_webhook_endpoints_can_filter_by_provider(self):
        primary_endpoint = self.create_endpoint(
            provider=self.provider,
            is_primary=True,
        )
        other_primary_endpoint = self.create_endpoint(is_primary=True)

        queryset = get_primary_webhook_endpoints(
            provider_id=self.provider.pk
        )

        self.assertEqual(list(queryset), [primary_endpoint])
        self.assertNotIn(other_primary_endpoint, queryset)

    def test_get_webhook_endpoints_with_subscriptions_excludes_empty_lists(self):
        subscribed_endpoint = self.create_endpoint(
            provider=self.provider,
            subscribed_events=["payment.successful"],
        )
        self.create_endpoint(
            provider=self.provider,
            subscribed_events=[],
        )

        queryset = get_webhook_endpoints_with_subscriptions()

        self.assertEqual(list(queryset), [subscribed_endpoint])

    def test_get_webhook_endpoints_subscribed_to_returns_matching_event(self):
        matching_endpoint = self.create_endpoint(
            provider=self.provider,
            subscribed_events=["payment.refunded"],
        )
        self.create_endpoint(
            provider=self.provider,
            subscribed_events=["payment.successful"],
        )

        queryset = get_webhook_endpoints_subscribed_to(
            "payment.refunded"
        )

        self.assertEqual(list(queryset), [matching_endpoint])

    def test_get_webhook_endpoints_subscribed_to_can_filter_by_provider(self):
        matching_endpoint = self.create_endpoint(
            provider=self.provider,
            subscribed_events=["payment.refunded"],
        )
        other_endpoint = self.create_endpoint(
            subscribed_events=["payment.refunded"],
        )

        queryset = get_webhook_endpoints_subscribed_to(
            "payment.refunded",
            provider_id=self.provider.pk,
        )

        self.assertEqual(list(queryset), [matching_endpoint])
        self.assertNotIn(other_endpoint, queryset)

    def test_get_webhook_endpoints_subscribed_to_returns_empty_for_invalid_event(self):
        for event_type in (None, "", "   ", 123):
            with self.subTest(event_type=event_type):
                self.assertFalse(
                    get_webhook_endpoints_subscribed_to(
                        event_type
                    ).exists()
                )

    def test_get_webhook_endpoints_by_environment_returns_matching_records(self):
        test_endpoint = self.create_endpoint(
            provider=self.provider,
            environment=PaymentProviderWebhookEndpoint.Environment.TEST,
        )
        self.create_endpoint(
            provider=self.provider,
            environment=PaymentProviderWebhookEndpoint.Environment.LIVE,
        )

        queryset = get_webhook_endpoints_by_environment(
            PaymentProviderWebhookEndpoint.Environment.TEST
        )

        self.assertEqual(list(queryset), [test_endpoint])

    def test_get_webhook_endpoints_by_environment_can_filter_by_provider(self):
        test_endpoint = self.create_endpoint(
            provider=self.provider,
            environment=PaymentProviderWebhookEndpoint.Environment.TEST,
        )
        other_endpoint = self.create_endpoint(
            environment=PaymentProviderWebhookEndpoint.Environment.TEST,
        )

        queryset = get_webhook_endpoints_by_environment(
            PaymentProviderWebhookEndpoint.Environment.TEST,
            provider_id=self.provider.pk,
        )

        self.assertEqual(list(queryset), [test_endpoint])
        self.assertNotIn(other_endpoint, queryset)

    def test_get_webhook_endpoints_by_authentication_type_returns_matching_records(self):
        authenticated_endpoint = self.create_endpoint(
            provider=self.provider,
            authentication_type=(
                PaymentProviderWebhookEndpoint.AuthenticationType.BEARER
            ),
        )
        self.create_endpoint(
            provider=self.provider,
            authentication_type=(
                PaymentProviderWebhookEndpoint.AuthenticationType.NONE
            ),
        )

        queryset = get_webhook_endpoints_by_authentication_type(
            PaymentProviderWebhookEndpoint.AuthenticationType.BEARER
        )

        self.assertEqual(list(queryset), [authenticated_endpoint])

    def test_get_webhook_endpoints_with_delivery_activity_returns_delivered_records(self):
        delivered_endpoint = self.create_endpoint(
            provider=self.provider,
            total_delivery_count=1,
            successful_delivery_count=1,
        )
        self.create_endpoint(
            provider=self.provider,
            total_delivery_count=0,
        )

        queryset = get_webhook_endpoints_with_delivery_activity()

        self.assertEqual(list(queryset), [delivered_endpoint])

    def test_get_webhook_endpoints_without_delivery_activity_returns_undelivered_records(self):
        undelivered_endpoint = self.create_endpoint(
            provider=self.provider,
            total_delivery_count=0,
        )
        self.create_endpoint(
            provider=self.provider,
            total_delivery_count=3,
            successful_delivery_count=2,
            failed_delivery_count=1,
        )

        queryset = get_webhook_endpoints_without_delivery_activity()

        self.assertEqual(list(queryset), [undelivered_endpoint])

    def test_get_webhook_endpoints_with_failures_uses_default_minimum(self):
        matching_endpoint = self.create_endpoint(
            provider=self.provider,
            consecutive_failure_count=1,
        )
        self.create_endpoint(
            provider=self.provider,
            consecutive_failure_count=0,
        )

        queryset = get_webhook_endpoints_with_failures()

        self.assertEqual(list(queryset), [matching_endpoint])

    def test_get_webhook_endpoints_with_failures_supports_custom_minimum(self):
        matching_endpoint = self.create_endpoint(
            provider=self.provider,
            consecutive_failure_count=3,
        )
        self.create_endpoint(
            provider=self.provider,
            consecutive_failure_count=2,
        )

        queryset = get_webhook_endpoints_with_failures(
            minimum_failures=3
        )

        self.assertEqual(list(queryset), [matching_endpoint])

    def test_get_webhook_endpoints_with_failures_accepts_zero_minimum(self):
        queryset = get_webhook_endpoints_with_failures(
            minimum_failures=0
        )

        self.assertTrue(queryset.exists())

    def test_get_webhook_endpoints_with_failures_rejects_negative_minimum(self):
        with self.assertRaisesMessage(
            ValueError,
            "minimum_failures must be greater than or equal to zero.",
        ):
            get_webhook_endpoints_with_failures(minimum_failures=-1)

    def test_get_webhook_endpoints_with_successful_deliveries_returns_successes(self):
        successful_endpoint = self.create_endpoint(
            provider=self.provider,
            total_delivery_count=2,
            successful_delivery_count=2,
        )
        self.create_endpoint(
            provider=self.provider,
            total_delivery_count=1,
            successful_delivery_count=0,
            failed_delivery_count=1,
        )

        queryset = get_webhook_endpoints_with_successful_deliveries()

        self.assertEqual(list(queryset), [successful_endpoint])

    def test_get_webhook_endpoints_with_failed_deliveries_returns_failures(self):
        failed_endpoint = self.create_endpoint(
            provider=self.provider,
            total_delivery_count=2,
            failed_delivery_count=1,
            successful_delivery_count=1,
        )
        self.create_endpoint(
            provider=self.provider,
            total_delivery_count=1,
            failed_delivery_count=0,
            successful_delivery_count=1,
        )

        queryset = get_webhook_endpoints_with_failed_deliveries()

        self.assertEqual(list(queryset), [failed_endpoint])

    def test_get_webhook_endpoints_verified_returns_verified_records(self):
        verification_time = timezone.now()
        verified_endpoint = self.create_endpoint(
            provider=self.provider,
            last_verified_at=verification_time,
        )
        self.create_endpoint(
            provider=self.provider,
            last_verified_at=None,
        )

        queryset = get_webhook_endpoints_verified()

        self.assertEqual(list(queryset), [verified_endpoint])

    def test_get_unverified_webhook_endpoints_returns_unverified_records(self):
        unverified_endpoint = self.create_endpoint(
            provider=self.provider,
            last_verified_at=None,
        )
        self.create_endpoint(
            provider=self.provider,
            last_verified_at=timezone.now(),
        )

        queryset = get_unverified_webhook_endpoints()

        self.assertEqual(list(queryset), [unverified_endpoint])

    def test_get_webhook_endpoints_due_for_verification_includes_never_verified(self):
        never_verified_endpoint = self.create_endpoint(
            provider=self.provider,
            last_verified_at=None,
        )
        recently_verified_endpoint = self.create_endpoint(
            provider=self.provider,
            last_verified_at=timezone.now(),
        )

        queryset = get_webhook_endpoints_due_for_verification(
            before=timezone.now() - timedelta(days=1)
        )

        self.assertIn(never_verified_endpoint, queryset)
        self.assertNotIn(recently_verified_endpoint, queryset)

    def test_get_webhook_endpoints_due_for_verification_includes_old_verifications(self):
        reference_time = timezone.now()
        old_endpoint = self.create_endpoint(
            provider=self.provider,
            last_verified_at=reference_time - timedelta(days=2),
        )
        recent_endpoint = self.create_endpoint(
            provider=self.provider,
            last_verified_at=reference_time + timedelta(seconds=1),
        )

        queryset = get_webhook_endpoints_due_for_verification(
            before=reference_time
        )

        self.assertIn(old_endpoint, queryset)
        self.assertNotIn(recent_endpoint, queryset)

    def test_get_webhook_endpoints_due_for_verification_defaults_to_current_time(self):
        old_endpoint = self.create_endpoint(
            provider=self.provider,
            last_verified_at=timezone.now() - timedelta(days=1),
        )
        future_endpoint = self.create_endpoint(
            provider=self.provider,
            last_verified_at=timezone.now() + timedelta(days=1),
        )

        queryset = get_webhook_endpoints_due_for_verification()

        self.assertIn(old_endpoint, queryset)
        self.assertNotIn(future_endpoint, queryset)

    def test_search_webhook_endpoints_matches_name(self):
        queryset = search_webhook_endpoints("Primary Payments")

        self.assertIn(self.endpoint, queryset)

    def test_search_webhook_endpoints_matches_description(self):
        queryset = search_webhook_endpoints("payment event notifications")

        self.assertIn(self.endpoint, queryset)

    def test_search_webhook_endpoints_matches_url(self):
        endpoint = self.create_endpoint(
            provider=self.provider,
            url="https://unique-search.example.com/webhooks",
        )

        queryset = search_webhook_endpoints("unique-search.example.com")

        self.assertIn(endpoint, queryset)

    def test_search_webhook_endpoints_matches_suspension_reason(self):
        endpoint = self.create_endpoint(
            provider=self.provider,
            suspended=True,
            suspension_reason="security investigation",
        )

        queryset = search_webhook_endpoints("security investigation")

        self.assertIn(endpoint, queryset)

    def test_search_webhook_endpoints_is_case_insensitive(self):
        queryset = search_webhook_endpoints("PRIMARY PAYMENTS")

        self.assertIn(self.endpoint, queryset)

    def test_search_webhook_endpoints_strips_search_term_whitespace(self):
        queryset = search_webhook_endpoints("  Primary Payments  ")

        self.assertIn(self.endpoint, queryset)

    def test_search_webhook_endpoints_returns_empty_for_invalid_search_terms(self):
        for search_term in (None, "", "   ", 123):
            with self.subTest(search_term=search_term):
                self.assertFalse(
                    search_webhook_endpoints(search_term).exists()
                )

    def test_get_webhook_endpoints_with_authentication_excludes_none_type(self):
        authenticated_endpoint = self.create_endpoint(
            provider=self.provider,
            authentication_type=(
                PaymentProviderWebhookEndpoint.AuthenticationType.BEARER
            ),
        )
        self.create_endpoint(
            provider=self.provider,
            authentication_type=(
                PaymentProviderWebhookEndpoint.AuthenticationType.NONE
            ),
        )

        queryset = get_webhook_endpoints_with_authentication()

        self.assertEqual(list(queryset), [authenticated_endpoint])

    def test_get_webhook_endpoints_with_signing_secrets_returns_configured_records(self):
        endpoint = self.create_endpoint(
            provider=self.provider,
            authentication_type=(
                PaymentProviderWebhookEndpoint.AuthenticationType.HMAC
            ),
            signing_secret="encrypted-signing-secret",
        )
        self.create_endpoint(
            provider=self.provider,
            signing_secret="",
        )

        queryset = get_webhook_endpoints_with_signing_secrets()

        self.assertEqual(list(queryset), [endpoint])

    def test_get_recent_webhook_endpoints_returns_newest_first(self):
        older_endpoint = self.create_endpoint(provider=self.provider)
        newer_endpoint = self.create_endpoint(provider=self.provider)

        older_created_at = timezone.now() - timedelta(days=2)
        newer_created_at = timezone.now() - timedelta(days=1)

        PaymentProviderWebhookEndpoint.objects.filter(
            pk=older_endpoint.pk
        ).update(created_at=older_created_at)
        PaymentProviderWebhookEndpoint.objects.filter(
            pk=newer_endpoint.pk
        ).update(created_at=newer_created_at)

        queryset = get_recent_webhook_endpoints()

        results = list(queryset)
        self.assertLess(
            results.index(newer_endpoint),
            results.index(older_endpoint),
        )

    def test_get_recent_webhook_endpoints_respects_limit(self):
        self.create_endpoint(provider=self.provider)
        self.create_endpoint(provider=self.provider)

        queryset = get_recent_webhook_endpoints(limit=1)

        self.assertEqual(queryset.count(), 1)

    def test_get_recent_webhook_endpoints_supports_zero_limit(self):
        queryset = get_recent_webhook_endpoints(limit=0)

        self.assertEqual(queryset.count(), 0)

    def test_get_recent_webhook_endpoints_supports_unlimited_results(self):
        self.create_endpoint(provider=self.provider)
        self.create_endpoint(provider=self.provider)

        queryset = get_recent_webhook_endpoints(limit=None)

        self.assertEqual(queryset.count(), 3)

    def test_get_recent_webhook_endpoints_can_filter_by_provider(self):
        provider_endpoint = self.create_endpoint(provider=self.provider)
        other_provider_endpoint = self.create_endpoint()

        queryset = get_recent_webhook_endpoints(
            provider_id=self.provider.pk
        )

        self.assertIn(provider_endpoint, queryset)
        self.assertIn(self.endpoint, queryset)
        self.assertNotIn(other_provider_endpoint, queryset)

    def test_get_recent_webhook_endpoints_rejects_negative_limit(self):
        with self.assertRaisesMessage(
            ValueError,
            "limit must be greater than or equal to zero.",
        ):
            get_recent_webhook_endpoints(limit=-1)