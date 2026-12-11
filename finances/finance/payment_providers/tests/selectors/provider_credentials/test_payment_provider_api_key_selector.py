from datetime import timedelta
from uuid import uuid4

from django.test import TestCase
from django.utils import timezone

from core.finance.payment_providers.models.core_provider.payment_provider import (
    PaymentProvider,
)
from core.finance.payment_providers.models.core_provider.payment_provider_type import (
    PaymentProviderType,
)
from core.finance.payment_providers.models.provider_credentials.payment_provider_api_key import (
    PaymentProviderApiKey,
)
from core.finance.payment_providers.selectors.provider_credentials import (
    payment_provider_api_key_selector as selector,
)


class PaymentProviderApiKeySelectorTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.provider_type = PaymentProviderType.objects.create(
            code=f"gateway-{uuid4().hex[:12]}",
            name=f"Test Gateway Type {uuid4().hex[:8]}",
            type=PaymentProviderType.TypeChoices.PAYMENT_GATEWAY,
        )

        cls.provider = PaymentProvider.objects.create(
            code=f"gateway-{uuid4().hex[:12]}",
            name="Test Payment Gateway",
            provider_type=cls.provider_type,
        )

        cls.other_provider_type = PaymentProviderType.objects.create(
            code=f"processor-{uuid4().hex[:12]}",
            name=f"Test Processor Type {uuid4().hex[:8]}",
            type=PaymentProviderType.TypeChoices.PAYMENT_PROCESSOR,
        )

        cls.other_provider = PaymentProvider.objects.create(
            code=f"processor-{uuid4().hex[:12]}",
            name="Other Payment Processor",
            provider_type=cls.other_provider_type,
        )

    def create_api_key(
        self,
        *,
        provider=None,
        name=None,
        key_type=PaymentProviderApiKey.KeyType.SECRET,
        environment=PaymentProviderApiKey.Environment.TEST,
        status=PaymentProviderApiKey.Status.PENDING,
        is_active=False,
        api_key_value=None,
        key_prefix="pk_test_",
        scopes=None,
        issued_at=None,
        expires_at=None,
        last_used_at=None,
        revoked_at=None,
        last_rotated_at=None,
        rotation_failure_count=0,
        metadata=None,
    ):
        return PaymentProviderApiKey.objects.create(
            provider=provider or self.provider,
            name=name or f"API key {uuid4().hex[:12]}",
            key_type=key_type,
            environment=environment,
            api_key=api_key_value or f"secret-{uuid4().hex}",
            key_prefix=key_prefix,
            scopes=scopes if scopes is not None else ["payments:read"],
            status=status,
            is_active=is_active,
            issued_at=issued_at,
            expires_at=expires_at,
            last_used_at=last_used_at,
            revoked_at=revoked_at,
            last_rotated_at=last_rotated_at,
            rotation_failure_count=rotation_failure_count,
            metadata=metadata if metadata is not None else {},
        )

    def create_active_api_key(self, **kwargs):
        kwargs.setdefault("status", PaymentProviderApiKey.Status.ACTIVE)
        kwargs.setdefault("is_active", True)
        kwargs.setdefault("environment", PaymentProviderApiKey.Environment.LIVE)
        kwargs.setdefault("issued_at", timezone.now() - timedelta(days=2))
        return self.create_api_key(**kwargs)

    def test_base_queryset_returns_queryset_and_selects_relations_by_default(self):
        api_key = self.create_api_key()

        queryset = selector.get_payment_provider_api_key_queryset()

        self.assertEqual(queryset.model, PaymentProviderApiKey)
        self.assertIn("provider", queryset.query.select_related)
        self.assertIn("provider_account", queryset.query.select_related)
        self.assertEqual(queryset.get(pk=api_key.pk), api_key)

    def test_base_queryset_can_disable_related_object_loading(self):
        queryset = selector.get_payment_provider_api_key_queryset(
            with_relations=False,
        )

        self.assertEqual(queryset.query.select_related, False)

    def test_base_queryset_can_be_configured_for_update(self):
        queryset = selector.get_payment_provider_api_key_queryset(
            for_update=True,
        )

        self.assertIsNotNone(queryset.query.select_for_update)

    def test_get_all_api_keys_uses_default_ordering(self):
        older = self.create_api_key(name="Older key")
        newer = self.create_api_key(name="Newer key")

        results = list(selector.get_all_payment_provider_api_keys())

        self.assertEqual(results[0].pk, newer.pk)
        self.assertEqual(results[-1].pk, older.pk)

    def test_get_all_api_keys_accepts_valid_custom_ordering(self):
        first = self.create_api_key(name="Alpha key")
        second = self.create_api_key(name="Zulu key")

        results = list(
            selector.get_all_payment_provider_api_keys(
                ordering="name",
            )
        )

        self.assertLess(
            [item.name for item in results].index(first.name),
            [item.name for item in results].index(second.name),
        )

    def test_get_all_api_keys_ignores_unsupported_ordering_fields(self):
        api_key = self.create_api_key()

        results = selector.get_all_payment_provider_api_keys(
            ordering=("api_key", "unsupported_field"),
        )

        self.assertEqual(list(results), [api_key])

    def test_get_api_key_by_id_accepts_uuid_and_string(self):
        api_key = self.create_api_key()

        self.assertEqual(
            selector.get_payment_provider_api_key_by_id(api_key.pk),
            api_key,
        )
        self.assertEqual(
            selector.get_payment_provider_api_key_by_id(str(api_key.pk)),
            api_key,
        )

    def test_get_api_key_by_id_returns_none_for_invalid_or_unknown_id(self):
        self.assertIsNone(
            selector.get_payment_provider_api_key_by_id("not-a-uuid"),
        )
        self.assertIsNone(
            selector.get_payment_provider_api_key_by_id(uuid4()),
        )

    def test_get_api_key_by_id_for_update_returns_matching_record(self):
        api_key = self.create_api_key()

        result = selector.get_payment_provider_api_key_by_id_for_update(
            str(api_key.pk),
        )

        self.assertEqual(result.pk, api_key.pk)

    def test_get_api_key_by_id_for_update_returns_none_for_invalid_id(self):
        self.assertIsNone(
            selector.get_payment_provider_api_key_by_id_for_update(
                "invalid-id",
            ),
        )

    def test_filter_api_keys_by_provider(self):
        matching = self.create_api_key(provider=self.provider)
        self.create_api_key(provider=self.other_provider)

        results = selector.get_payment_provider_api_keys_by_provider(
            self.provider,
        )

        self.assertEqual(list(results), [matching])

    def test_filter_api_keys_by_provider_accepts_provider_id(self):
        matching = self.create_api_key(provider=self.provider)

        results = selector.get_payment_provider_api_keys_by_provider(
            self.provider.pk,
        )

        self.assertEqual(list(results), [matching])

    def test_filter_api_keys_by_provider_supports_additional_filters(self):
        matching = self.create_api_key(
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            status=PaymentProviderApiKey.Status.PENDING,
        )
        self.create_api_key(
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.TEST,
        )

        results = selector.get_payment_provider_api_keys_by_provider(
            self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            status=PaymentProviderApiKey.Status.PENDING,
            is_active=False,
        )

        self.assertEqual(list(results), [matching])

    def test_filter_api_keys_by_provider_returns_empty_for_missing_provider(self):
        results = selector.get_payment_provider_api_keys_by_provider(None)

        self.assertFalse(results.exists())

    def test_filter_api_keys_by_provider_account_accepts_account_identifier(self):
        api_key = self.create_api_key()

        results = selector.get_payment_provider_api_keys_by_provider_account(
            None,
        )

        self.assertFalse(results.exists())

        account_id = uuid4()
        results = selector.get_payment_provider_api_keys_by_provider_account(
            account_id,
        )

        self.assertFalse(results.exists())

        self.assertIsNotNone(api_key)

    def test_filter_api_keys_by_status(self):
        pending = self.create_api_key(
            status=PaymentProviderApiKey.Status.PENDING,
        )
        self.create_api_key(
            status=PaymentProviderApiKey.Status.INVALID,
        )

        results = selector.get_payment_provider_api_keys_by_status(
            PaymentProviderApiKey.Status.PENDING,
        )

        self.assertEqual(list(results), [pending])

    def test_filter_api_keys_by_status_supports_provider_and_environment(self):
        matching = self.create_api_key(
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            status=PaymentProviderApiKey.Status.INVALID,
        )
        self.create_api_key(
            provider=self.other_provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            status=PaymentProviderApiKey.Status.INVALID,
        )

        results = selector.get_payment_provider_api_keys_by_status(
            PaymentProviderApiKey.Status.INVALID,
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
        )

        self.assertEqual(list(results), [matching])

    def test_filter_api_keys_by_environment(self):
        live_key = self.create_api_key(
            environment=PaymentProviderApiKey.Environment.LIVE,
        )
        self.create_api_key(
            environment=PaymentProviderApiKey.Environment.TEST,
        )

        results = selector.get_payment_provider_api_keys_by_environment(
            PaymentProviderApiKey.Environment.LIVE,
        )

        self.assertEqual(list(results), [live_key])

    def test_filter_api_keys_by_environment_supports_provider_and_status(self):
        matching = self.create_api_key(
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.TEST,
            status=PaymentProviderApiKey.Status.INVALID,
        )
        self.create_api_key(
            provider=self.other_provider,
            environment=PaymentProviderApiKey.Environment.TEST,
            status=PaymentProviderApiKey.Status.INVALID,
        )

        results = selector.get_payment_provider_api_keys_by_environment(
            PaymentProviderApiKey.Environment.TEST,
            provider=self.provider,
            status=PaymentProviderApiKey.Status.INVALID,
        )

        self.assertEqual(list(results), [matching])

    def test_filter_api_keys_by_key_type(self):
        public_key = self.create_api_key(
            key_type=PaymentProviderApiKey.KeyType.PUBLIC,
        )
        self.create_api_key(
            key_type=PaymentProviderApiKey.KeyType.SECRET,
        )

        results = selector.get_payment_provider_api_keys_by_key_type(
            PaymentProviderApiKey.KeyType.PUBLIC,
        )

        self.assertEqual(list(results), [public_key])

    def test_filter_api_keys_by_key_type_supports_provider_and_environment(self):
        matching = self.create_api_key(
            provider=self.provider,
            key_type=PaymentProviderApiKey.KeyType.PRIVATE,
            environment=PaymentProviderApiKey.Environment.LIVE,
        )
        self.create_api_key(
            provider=self.other_provider,
            key_type=PaymentProviderApiKey.KeyType.PRIVATE,
            environment=PaymentProviderApiKey.Environment.LIVE,
        )

        results = selector.get_payment_provider_api_keys_by_key_type(
            PaymentProviderApiKey.KeyType.PRIVATE,
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
        )

        self.assertEqual(list(results), [matching])

    def test_active_api_keys_excludes_inactive_expired_and_revoked_keys(self):
        now = timezone.now()
        valid = self.create_active_api_key(
            name="Valid key",
            expires_at=now + timedelta(days=5),
        )
        self.create_active_api_key(
            name="Expired key",
            expires_at=now - timedelta(seconds=1),
        )
        self.create_api_key(
            name="Inactive key",
            status=PaymentProviderApiKey.Status.ACTIVE,
            is_active=False,
        )
        self.create_api_key(
            name="Revoked key",
            status=PaymentProviderApiKey.Status.REVOKED,
            revoked_at=now,
        )

        results = selector.get_active_payment_provider_api_keys(
            as_of=now,
        )

        self.assertEqual(list(results), [valid])

    def test_active_api_keys_include_keys_without_expiration(self):
        valid = self.create_active_api_key(
            expires_at=None,
        )

        results = selector.get_active_payment_provider_api_keys()

        self.assertIn(valid, results)

    def test_active_api_keys_support_provider_account_and_environment_filters(self):
        matching = self.create_active_api_key(
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
        )
        self.create_active_api_key(
            provider=self.other_provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
        )
        self.create_active_api_key(
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.TEST,
        )

        results = selector.get_active_payment_provider_api_keys(
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
        )

        self.assertEqual(list(results), [matching])

    def test_valid_api_keys_delegate_to_active_api_key_selection(self):
        api_key = self.create_active_api_key()

        results = selector.get_valid_payment_provider_api_keys()

        self.assertEqual(list(results), [api_key])

    def test_inactive_api_keys_returns_only_inactive_records(self):
        inactive = self.create_api_key(is_active=False)
        self.create_active_api_key()

        results = selector.get_inactive_payment_provider_api_keys()

        self.assertEqual(list(results), [inactive])

    def test_inactive_api_keys_can_be_filtered_by_provider_and_environment(self):
        matching = self.create_api_key(
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
        )
        self.create_api_key(
            provider=self.other_provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
        )

        results = selector.get_inactive_payment_provider_api_keys(
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
        )

        self.assertEqual(list(results), [matching])

    def test_expired_api_keys_uses_supplied_reference_time(self):
        now = timezone.now()
        expired = self.create_api_key(
            expires_at=now - timedelta(seconds=1),
        )
        self.create_api_key(
            expires_at=now + timedelta(days=1),
        )
        self.create_api_key(expires_at=None)

        results = selector.get_expired_payment_provider_api_keys(
            as_of=now,
        )

        self.assertEqual(list(results), [expired])

    def test_expired_api_keys_support_provider_account_and_environment_filters(self):
        now = timezone.now()
        matching = self.create_api_key(
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            expires_at=now - timedelta(days=1),
        )
        self.create_api_key(
            provider=self.other_provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            expires_at=now - timedelta(days=1),
        )

        results = selector.get_expired_payment_provider_api_keys(
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            as_of=now,
        )

        self.assertEqual(list(results), [matching])

    def test_unexpired_api_keys_include_non_expiring_and_future_expiring_keys(self):
        non_expiring = self.create_api_key(
            name="Non-expiring key",
            expires_at=None,
        )
        future_expiring = self.create_api_key(
            name="Future key",
            expires_at=timezone.now() + timedelta(days=1),
        )
        self.create_api_key(
            name="Expired key",
            expires_at=timezone.now() - timedelta(days=1),
        )

        results = selector.get_unexpired_payment_provider_api_keys()

        self.assertCountEqual(
            results,
            [non_expiring, future_expiring],
        )

    def test_revoked_api_keys_require_revoked_status_and_timestamp(self):
        revoked = self.create_api_key(
            status=PaymentProviderApiKey.Status.REVOKED,
            revoked_at=timezone.now(),
        )
        self.create_api_key(
            status=PaymentProviderApiKey.Status.INVALID,
        )

        results = selector.get_revoked_payment_provider_api_keys()

        self.assertEqual(list(results), [revoked])

    def test_revoked_api_keys_support_provider_and_environment_filters(self):
        matching = self.create_api_key(
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            status=PaymentProviderApiKey.Status.REVOKED,
            revoked_at=timezone.now(),
        )
        self.create_api_key(
            provider=self.other_provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            status=PaymentProviderApiKey.Status.REVOKED,
            revoked_at=timezone.now(),
        )

        results = selector.get_revoked_payment_provider_api_keys(
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
        )

        self.assertEqual(list(results), [matching])

    def test_pending_api_keys_returns_pending_records(self):
        pending = self.create_api_key(
            status=PaymentProviderApiKey.Status.PENDING,
        )
        self.create_api_key(
            status=PaymentProviderApiKey.Status.INVALID,
        )

        results = selector.get_pending_payment_provider_api_keys()

        self.assertEqual(list(results), [pending])

    def test_api_keys_can_be_filtered_by_scope(self):
        matching = self.create_api_key(
            scopes=["payments:read", "payments:write"],
        )
        self.create_api_key(scopes=["customers:read"])

        results = selector.get_payment_provider_api_keys_by_scope(
            "payments:write",
        )

        self.assertEqual(list(results), [matching])

    def test_scope_filter_supports_provider_and_environment(self):
        matching = self.create_api_key(
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            scopes=["transfers:create"],
        )
        self.create_api_key(
            provider=self.other_provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            scopes=["transfers:create"],
        )

        results = selector.get_payment_provider_api_keys_by_scope(
            "transfers:create",
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
        )

        self.assertEqual(list(results), [matching])

    def test_scope_filter_returns_empty_for_blank_or_invalid_scope(self):
        self.create_api_key(scopes=["payments:read"])

        self.assertFalse(
            selector.get_payment_provider_api_keys_by_scope("").exists(),
        )
        self.assertFalse(
            selector.get_payment_provider_api_keys_by_scope(None).exists(),
        )

    def test_search_matches_name_key_prefix_provider_name_and_provider_code(self):
        by_name = self.create_api_key(name="Production credentials")
        by_prefix = self.create_api_key(
            name="Another key",
            key_prefix="special_prefix_",
        )
        by_provider_name = self.create_api_key(provider=self.provider)
        by_provider_code = self.create_api_key(provider=self.other_provider)

        self.assertIn(
            by_name,
            selector.search_payment_provider_api_keys("Production"),
        )
        self.assertIn(
            by_prefix,
            selector.search_payment_provider_api_keys("special_prefix"),
        )
        self.assertIn(
            by_provider_name,
            selector.search_payment_provider_api_keys("Test Payment Gateway"),
        )
        self.assertIn(
            by_provider_code,
            selector.search_payment_provider_api_keys(
                self.other_provider.code,
            ),
        )

    def test_search_never_matches_raw_api_key_value(self):
        secret_value = f"unique-secret-{uuid4().hex}"
        api_key = self.create_api_key(api_key_value=secret_value)

        results = selector.search_payment_provider_api_keys(secret_value)

        self.assertNotIn(api_key, results)

    def test_search_supports_additional_filters(self):
        matching = self.create_api_key(
            name="Production credentials",
            provider=self.provider,
            key_type=PaymentProviderApiKey.KeyType.SECRET,
            environment=PaymentProviderApiKey.Environment.LIVE,
            status=PaymentProviderApiKey.Status.PENDING,
            is_active=False,
        )
        self.create_api_key(
            name="Production credentials",
            provider=self.other_provider,
            key_type=PaymentProviderApiKey.KeyType.SECRET,
            environment=PaymentProviderApiKey.Environment.LIVE,
            status=PaymentProviderApiKey.Status.PENDING,
        )

        results = selector.search_payment_provider_api_keys(
            "Production",
            provider=self.provider,
            key_type=PaymentProviderApiKey.KeyType.SECRET,
            environment=PaymentProviderApiKey.Environment.LIVE,
            status=PaymentProviderApiKey.Status.PENDING,
            is_active=False,
        )

        self.assertEqual(list(results), [matching])

    def test_search_returns_empty_for_blank_search_term(self):
        self.create_api_key(name="Existing key")

        self.assertFalse(
            selector.search_payment_provider_api_keys(" ").exists(),
        )
        self.assertFalse(
            selector.search_payment_provider_api_keys(None).exists(),
        )

    def test_comprehensive_filter_applies_scalar_and_text_filters(self):
        matching = self.create_api_key(
            name="Production secret",
            key_prefix="prod_",
            key_type=PaymentProviderApiKey.KeyType.SECRET,
            environment=PaymentProviderApiKey.Environment.LIVE,
            status=PaymentProviderApiKey.Status.PENDING,
            is_active=False,
            scopes=["payments:read", "payments:write"],
        )
        self.create_api_key(
            name="Development secret",
            key_prefix="dev_",
            environment=PaymentProviderApiKey.Environment.LIVE,
            scopes=["payments:read"],
        )

        results = selector.filter_payment_provider_api_keys(
            provider=self.provider,
            key_type=PaymentProviderApiKey.KeyType.SECRET,
            environment=PaymentProviderApiKey.Environment.LIVE,
            status=PaymentProviderApiKey.Status.PENDING,
            is_active=False,
            name="Production",
            key_prefix="prod_",
            scope="payments:write",
        )

        self.assertEqual(list(results), [matching])

    def test_comprehensive_filter_applies_date_ranges(self):
        now = timezone.now()
        matching = self.create_api_key(
            issued_at=now - timedelta(days=10),
            expires_at=now + timedelta(days=10),
            last_used_at=now - timedelta(days=2),
            last_rotated_at=now - timedelta(days=3),
        )
        self.create_api_key(
            issued_at=now - timedelta(days=30),
            expires_at=now + timedelta(days=10),
            last_used_at=now - timedelta(days=2),
            last_rotated_at=now - timedelta(days=3),
        )

        results = selector.filter_payment_provider_api_keys(
            issued_from=now - timedelta(days=15),
            issued_until=now,
            expires_from=now,
            expires_until=now + timedelta(days=15),
            last_used_from=now - timedelta(days=5),
            last_used_until=now,
            rotated_from=now - timedelta(days=5),
            rotated_until=now,
        )

        self.assertEqual(list(results), [matching])

    def test_comprehensive_filter_supports_created_date_range(self):
        api_key = self.create_api_key()
        now = timezone.now()

        results = selector.filter_payment_provider_api_keys(
            created_from=api_key.created_at - timedelta(seconds=1),
            created_until=now + timedelta(seconds=1),
        )

        self.assertIn(api_key, results)

    def test_comprehensive_filter_can_include_or_exclude_revoked_records(self):
        revoked = self.create_api_key(
            status=PaymentProviderApiKey.Status.REVOKED,
            revoked_at=timezone.now(),
        )
        not_revoked = self.create_api_key()

        revoked_results = selector.filter_payment_provider_api_keys(
            revoked=True,
        )
        not_revoked_results = selector.filter_payment_provider_api_keys(
            revoked=False,
        )

        self.assertEqual(list(revoked_results), [revoked])
        self.assertEqual(list(not_revoked_results), [not_revoked])

    def test_comprehensive_filter_can_exclude_expired_records(self):
        now = timezone.now()
        valid = self.create_api_key(
            expires_at=now + timedelta(days=1),
        )
        self.create_api_key(
            expires_at=now - timedelta(days=1),
        )
        non_expiring = self.create_api_key(expires_at=None)

        results = selector.filter_payment_provider_api_keys(
            include_expired=False,
            as_of=now,
        )

        self.assertCountEqual(results, [valid, non_expiring])

    def test_get_api_keys_issued_between_includes_boundaries(self):
        start = timezone.now() - timedelta(days=10)
        end = timezone.now()
        matching = self.create_api_key(
            issued_at=start,
        )
        self.create_api_key(
            issued_at=start - timedelta(seconds=1),
        )
        self.create_api_key(
            issued_at=end + timedelta(seconds=1),
        )

        results = selector.get_payment_provider_api_keys_issued_between(
            start,
            end,
        )

        self.assertEqual(list(results), [matching])

    def test_get_api_keys_issued_between_supports_provider_filter(self):
        start = timezone.now() - timedelta(days=1)
        end = timezone.now()
        matching = self.create_api_key(
            provider=self.provider,
            issued_at=start,
        )
        self.create_api_key(
            provider=self.other_provider,
            issued_at=start,
        )

        results = selector.get_payment_provider_api_keys_issued_between(
            start,
            end,
            provider=self.provider,
        )

        self.assertEqual(list(results), [matching])

    def test_get_api_keys_expiring_between(self):
        start = timezone.now()
        end = start + timedelta(days=10)
        matching = self.create_api_key(
            expires_at=start + timedelta(days=5),
        )
        self.create_api_key(
            expires_at=start - timedelta(seconds=1),
        )
        self.create_api_key(expires_at=None)

        results = selector.get_payment_provider_api_keys_expiring_between(
            start,
            end,
        )

        self.assertEqual(list(results), [matching])

    def test_get_api_keys_expiring_between_supports_provider_and_environment(self):
        start = timezone.now()
        end = start + timedelta(days=10)
        matching = self.create_api_key(
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            expires_at=start + timedelta(days=5),
        )
        self.create_api_key(
            provider=self.other_provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            expires_at=start + timedelta(days=5),
        )

        results = selector.get_payment_provider_api_keys_expiring_between(
            start,
            end,
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
        )

        self.assertEqual(list(results), [matching])

    def test_get_api_keys_last_used_between(self):
        start = timezone.now() - timedelta(days=5)
        end = timezone.now()
        matching = self.create_api_key(
            last_used_at=start + timedelta(days=1),
        )
        self.create_api_key(last_used_at=start - timedelta(seconds=1))
        self.create_api_key(last_used_at=None)

        results = selector.get_payment_provider_api_keys_last_used_between(
            start,
            end,
        )

        self.assertEqual(list(results), [matching])

    def test_get_api_keys_last_used_between_supports_provider_filter(self):
        start = timezone.now() - timedelta(days=5)
        end = timezone.now()
        matching = self.create_api_key(
            provider=self.provider,
            last_used_at=start + timedelta(days=1),
        )
        self.create_api_key(
            provider=self.other_provider,
            last_used_at=start + timedelta(days=1),
        )

        results = selector.get_payment_provider_api_keys_last_used_between(
            start,
            end,
            provider=self.provider,
        )

        self.assertEqual(list(results), [matching])

    def test_get_api_keys_not_used_since_includes_never_used_by_default(self):
        since = timezone.now() - timedelta(days=5)
        old_use = self.create_api_key(
            last_used_at=since - timedelta(days=1),
        )
        never_used = self.create_api_key(last_used_at=None)
        self.create_api_key(
            last_used_at=since + timedelta(days=1),
        )

        results = selector.get_payment_provider_api_keys_not_used_since(
            since,
        )

        self.assertCountEqual(results, [old_use, never_used])

    def test_get_api_keys_not_used_since_can_exclude_never_used(self):
        since = timezone.now() - timedelta(days=5)
        old_use = self.create_api_key(
            last_used_at=since - timedelta(days=1),
        )
        self.create_api_key(last_used_at=None)

        results = selector.get_payment_provider_api_keys_not_used_since(
            since,
            include_never_used=False,
        )

        self.assertEqual(list(results), [old_use])

    def test_get_api_keys_not_used_since_supports_provider_filter(self):
        since = timezone.now() - timedelta(days=5)
        matching = self.create_api_key(
            provider=self.provider,
            last_used_at=since - timedelta(days=1),
        )
        self.create_api_key(
            provider=self.other_provider,
            last_used_at=since - timedelta(days=1),
        )

        results = selector.get_payment_provider_api_keys_not_used_since(
            since,
            provider=self.provider,
        )

        self.assertEqual(list(results), [matching])

    def test_get_api_keys_last_rotated_between(self):
        start = timezone.now() - timedelta(days=10)
        end = timezone.now()
        matching = self.create_api_key(
            last_rotated_at=start + timedelta(days=2),
        )
        self.create_api_key(
            last_rotated_at=start - timedelta(seconds=1),
        )
        self.create_api_key(last_rotated_at=None)

        results = selector.get_payment_provider_api_keys_last_rotated_between(
            start,
            end,
        )

        self.assertEqual(list(results), [matching])

    def test_get_api_keys_last_rotated_between_supports_provider_and_environment(self):
        start = timezone.now() - timedelta(days=10)
        end = timezone.now()
        matching = self.create_api_key(
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            last_rotated_at=start + timedelta(days=2),
        )
        self.create_api_key(
            provider=self.other_provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            last_rotated_at=start + timedelta(days=2),
        )

        results = selector.get_payment_provider_api_keys_last_rotated_between(
            start,
            end,
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
        )

        self.assertEqual(list(results), [matching])

    def test_get_api_keys_with_rotation_failures_uses_minimum_count(self):
        matching = self.create_api_key(rotation_failure_count=3)
        self.create_api_key(rotation_failure_count=0)
        self.create_api_key(rotation_failure_count=1)

        results = selector.get_payment_provider_api_keys_with_rotation_failures(
            minimum_failures=2,
        )

        self.assertEqual(list(results), [matching])

    def test_rotation_failure_filter_normalizes_negative_minimum(self):
        first = self.create_api_key(rotation_failure_count=0)
        second = self.create_api_key(rotation_failure_count=2)

        results = selector.get_payment_provider_api_keys_with_rotation_failures(
            minimum_failures=-1,
        )

        self.assertCountEqual(results, [first, second])

    def test_rotation_failure_filter_supports_provider_and_environment(self):
        matching = self.create_api_key(
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            rotation_failure_count=2,
        )
        self.create_api_key(
            provider=self.other_provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            rotation_failure_count=2,
        )

        results = selector.get_payment_provider_api_keys_with_rotation_failures(
            minimum_failures=1,
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
        )

        self.assertEqual(list(results), [matching])

    def test_get_api_keys_by_metadata(self):
        matching = self.create_api_key(
            metadata={"region": "NG", "integration": "primary"},
        )
        self.create_api_key(metadata={"region": "US"})

        results = selector.get_payment_provider_api_keys_by_metadata(
            "region",
            "NG",
        )

        self.assertEqual(list(results), [matching])

    def test_get_api_keys_by_metadata_supports_provider_and_environment(self):
        matching = self.create_api_key(
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            metadata={"integration": "primary"},
        )
        self.create_api_key(
            provider=self.other_provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            metadata={"integration": "primary"},
        )

        results = selector.get_payment_provider_api_keys_by_metadata(
            "integration",
            "primary",
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
        )

        self.assertEqual(list(results), [matching])

    def test_get_api_keys_by_metadata_returns_empty_for_invalid_key(self):
        self.create_api_key(metadata={"region": "NG"})

        self.assertFalse(
            selector.get_payment_provider_api_keys_by_metadata(
                "",
                "NG",
            ).exists(),
        )
        self.assertFalse(
            selector.get_payment_provider_api_keys_by_metadata(
                None,
                "NG",
            ).exists(),
        )

    def test_get_api_key_ids_returns_only_primary_keys(self):
        api_key = self.create_api_key()

        ids = selector.get_payment_provider_api_key_ids()

        self.assertEqual(list(ids), [api_key.pk])

    def test_get_api_key_ids_accepts_custom_queryset(self):
        first = self.create_api_key()
        self.create_api_key(provider=self.other_provider)

        ids = selector.get_payment_provider_api_key_ids(
            queryset=PaymentProviderApiKey.objects.filter(
                provider=self.provider,
            ),
        )

        self.assertEqual(list(ids), [first.pk])

    def test_safe_values_exclude_api_key_by_default(self):
        api_key = self.create_api_key(
            name="Safe metadata key",
            api_key_value="sensitive-secret-value",
        )

        values = selector.get_payment_provider_api_key_values().get(
            id=api_key.pk,
        )

        self.assertEqual(values["name"], api_key.name)
        self.assertEqual(values["key_prefix"], api_key.key_prefix)
        self.assertNotIn("api_key", values)

    def test_safe_values_accept_custom_queryset(self):
        first = self.create_api_key(name="First key")
        self.create_api_key(
            name="Second key",
            provider=self.other_provider,
        )

        values = selector.get_payment_provider_api_key_values(
            queryset=PaymentProviderApiKey.objects.filter(
                provider=self.provider,
            ),
        )

        self.assertEqual(list(values), [
            {
                field: getattr(first, field)
                for field in selector.SAFE_VALUE_FIELDS
            }
        ])

    def test_safe_values_allow_explicit_field_selection(self):
        api_key = self.create_api_key(
            api_key_value="explicitly-selected-secret",
        )

        values = selector.get_payment_provider_api_key_values(
            fields=("id", "api_key"),
        ).get(id=api_key.pk)

        self.assertEqual(
            values["api_key"],
            "explicitly-selected-secret",
        )

    def test_api_key_count_supports_all_filter_arguments(self):
        self.create_api_key(
            provider=self.provider,
            provider_account=None,
            key_type=PaymentProviderApiKey.KeyType.PUBLIC,
            environment=PaymentProviderApiKey.Environment.LIVE,
            status=PaymentProviderApiKey.Status.PENDING,
            is_active=False,
        )
        self.create_api_key(
            provider=self.provider,
            key_type=PaymentProviderApiKey.KeyType.SECRET,
            environment=PaymentProviderApiKey.Environment.LIVE,
            status=PaymentProviderApiKey.Status.PENDING,
            is_active=False,
        )
        self.create_api_key(
            provider=self.other_provider,
            key_type=PaymentProviderApiKey.KeyType.PUBLIC,
            environment=PaymentProviderApiKey.Environment.LIVE,
            status=PaymentProviderApiKey.Status.PENDING,
            is_active=False,
        )

        count = selector.get_payment_provider_api_key_count(
            provider=self.provider,
            key_type=PaymentProviderApiKey.KeyType.PUBLIC,
            environment=PaymentProviderApiKey.Environment.LIVE,
            status=PaymentProviderApiKey.Status.PENDING,
            is_active=False,
        )

        self.assertEqual(count, 1)

    def test_api_key_count_accepts_custom_queryset(self):
        self.create_api_key(provider=self.provider)
        self.create_api_key(provider=self.other_provider)

        count = selector.get_payment_provider_api_key_count(
            queryset=PaymentProviderApiKey.objects.filter(
                provider=self.provider,
            ),
        )

        self.assertEqual(count, 1)

    def test_api_key_exists_can_filter_by_id_and_attributes(self):
        api_key = self.create_api_key(
            key_type=PaymentProviderApiKey.KeyType.PUBLIC,
            environment=PaymentProviderApiKey.Environment.LIVE,
            status=PaymentProviderApiKey.Status.PENDING,
        )

        self.assertTrue(
            selector.payment_provider_api_key_exists(
                api_key_id=str(api_key.pk),
                provider=self.provider,
                key_type=PaymentProviderApiKey.KeyType.PUBLIC,
                environment=PaymentProviderApiKey.Environment.LIVE,
                status=PaymentProviderApiKey.Status.PENDING,
                is_active=False,
            )
        )

    def test_api_key_exists_returns_false_for_invalid_or_unknown_id(self):
        self.create_api_key()

        self.assertFalse(
            selector.payment_provider_api_key_exists(
                api_key_id="invalid-uuid",
            )
        )
        self.assertFalse(
            selector.payment_provider_api_key_exists(
                api_key_id=uuid4(),
            )
        )

    def test_api_key_exists_can_check_provider_account_null(self):
        api_key = self.create_api_key()

        self.assertTrue(
            selector.payment_provider_api_key_exists(
                api_key_id=api_key.pk,
                provider_account=None,
            )
        )

    def test_status_counts_include_every_declared_status(self):
        self.create_api_key(status=PaymentProviderApiKey.Status.PENDING)
        self.create_api_key(status=PaymentProviderApiKey.Status.INVALID)
        self.create_api_key(status=PaymentProviderApiKey.Status.EXPIRED)

        counts = selector.get_payment_provider_api_key_status_counts()

        self.assertEqual(
            set(counts),
            {value for value, _label in PaymentProviderApiKey.Status.choices},
        )
        self.assertEqual(counts[PaymentProviderApiKey.Status.PENDING], 1)
        self.assertEqual(counts[PaymentProviderApiKey.Status.INVALID], 1)
        self.assertEqual(counts[PaymentProviderApiKey.Status.EXPIRED], 1)

    def test_status_counts_support_provider_and_environment(self):
        self.create_api_key(
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            status=PaymentProviderApiKey.Status.PENDING,
        )
        self.create_api_key(
            provider=self.other_provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            status=PaymentProviderApiKey.Status.PENDING,
        )

        counts = selector.get_payment_provider_api_key_status_counts(
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
        )

        self.assertEqual(counts[PaymentProviderApiKey.Status.PENDING], 1)

    def test_environment_counts_include_every_declared_environment(self):
        self.create_api_key(
            environment=PaymentProviderApiKey.Environment.TEST,
        )
        self.create_api_key(
            environment=PaymentProviderApiKey.Environment.LIVE,
        )

        counts = selector.get_payment_provider_api_key_environment_counts()

        self.assertEqual(
            set(counts),
            {
                value
                for value, _label in PaymentProviderApiKey.Environment.choices
            },
        )
        self.assertEqual(counts[PaymentProviderApiKey.Environment.TEST], 1)
        self.assertEqual(counts[PaymentProviderApiKey.Environment.LIVE], 1)

    def test_environment_counts_support_provider_and_status(self):
        self.create_api_key(
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            status=PaymentProviderApiKey.Status.PENDING,
        )
        self.create_api_key(
            provider=self.other_provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            status=PaymentProviderApiKey.Status.PENDING,
        )

        counts = selector.get_payment_provider_api_key_environment_counts(
            provider=self.provider,
            status=PaymentProviderApiKey.Status.PENDING,
        )

        self.assertEqual(counts[PaymentProviderApiKey.Environment.LIVE], 1)

    def test_key_type_counts_include_every_declared_type(self):
        self.create_api_key(key_type=PaymentProviderApiKey.KeyType.SECRET)
        self.create_api_key(key_type=PaymentProviderApiKey.KeyType.PUBLIC)
        self.create_api_key(key_type=PaymentProviderApiKey.KeyType.PRIVATE)

        counts = selector.get_payment_provider_api_key_type_counts()

        self.assertEqual(
            set(counts),
            {value for value, _label in PaymentProviderApiKey.KeyType.choices},
        )
        self.assertEqual(counts[PaymentProviderApiKey.KeyType.SECRET], 1)
        self.assertEqual(counts[PaymentProviderApiKey.KeyType.PUBLIC], 1)
        self.assertEqual(counts[PaymentProviderApiKey.KeyType.PRIVATE], 1)

    def test_key_type_counts_support_provider_environment_and_status(self):
        self.create_api_key(
            provider=self.provider,
            key_type=PaymentProviderApiKey.KeyType.SECRET,
            environment=PaymentProviderApiKey.Environment.LIVE,
            status=PaymentProviderApiKey.Status.PENDING,
        )
        self.create_api_key(
            provider=self.other_provider,
            key_type=PaymentProviderApiKey.KeyType.SECRET,
            environment=PaymentProviderApiKey.Environment.LIVE,
            status=PaymentProviderApiKey.Status.PENDING,
        )

        counts = selector.get_payment_provider_api_key_type_counts(
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            status=PaymentProviderApiKey.Status.PENDING,
        )

        self.assertEqual(counts[PaymentProviderApiKey.KeyType.SECRET], 1)

    def test_provider_count_returns_number_of_distinct_providers(self):
        self.create_api_key(provider=self.provider)
        self.create_api_key(provider=self.provider)
        self.create_api_key(provider=self.other_provider)

        count = selector.get_payment_provider_api_key_provider_counts()

        self.assertEqual(count, 2)

    def test_provider_count_supports_environment_status_and_active_filters(self):
        self.create_api_key(
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            status=PaymentProviderApiKey.Status.ACTIVE,
            is_active=True,
        )
        self.create_api_key(
            provider=self.other_provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            status=PaymentProviderApiKey.Status.ACTIVE,
            is_active=True,
        )
        self.create_api_key(
            provider=self.other_provider,
            environment=PaymentProviderApiKey.Environment.TEST,
            status=PaymentProviderApiKey.Status.ACTIVE,
            is_active=True,
        )

        count = selector.get_payment_provider_api_key_provider_counts(
            environment=PaymentProviderApiKey.Environment.LIVE,
            status=PaymentProviderApiKey.Status.ACTIVE,
            is_active=True,
        )

        self.assertEqual(count, 2)

    def test_rotation_failure_total_sums_failure_counts(self):
        self.create_api_key(rotation_failure_count=2)
        self.create_api_key(rotation_failure_count=3)
        self.create_api_key(
            provider=self.other_provider,
            rotation_failure_count=5,
        )

        total = selector.get_payment_provider_api_key_rotation_failure_total()

        self.assertEqual(total, 10)

    def test_rotation_failure_total_supports_provider_and_environment(self):
        self.create_api_key(
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            rotation_failure_count=2,
        )
        self.create_api_key(
            provider=self.other_provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            rotation_failure_count=5,
        )
        self.create_api_key(
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.TEST,
            rotation_failure_count=7,
        )

        total = selector.get_payment_provider_api_key_rotation_failure_total(
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
        )

        self.assertEqual(total, 2)

    def test_rotation_failure_total_returns_zero_for_empty_queryset(self):
        self.assertEqual(
            selector.get_payment_provider_api_key_rotation_failure_total(),
            0,
        )

    def test_queryset_for_provider_filters_records(self):
        matching = self.create_api_key(provider=self.provider)
        self.create_api_key(provider=self.other_provider)

        results = selector.get_payment_provider_api_key_queryset_for_provider(
            self.provider,
        )

        self.assertEqual(list(results), [matching])

    def test_queryset_for_provider_accepts_provider_id(self):
        matching = self.create_api_key(provider=self.provider)

        results = selector.get_payment_provider_api_key_queryset_for_provider(
            self.provider.pk,
        )

        self.assertEqual(list(results), [matching])

    def test_queryset_for_provider_returns_empty_for_missing_provider(self):
        results = selector.get_payment_provider_api_key_queryset_for_provider(
            None,
        )

        self.assertFalse(results.exists())

    def test_queryset_for_account_returns_empty_for_missing_or_unknown_account(self):
        self.create_api_key()

        self.assertFalse(
            selector.get_payment_provider_api_key_queryset_for_account(
                None,
            ).exists()
        )
        self.assertFalse(
            selector.get_payment_provider_api_key_queryset_for_account(
                uuid4(),
            ).exists()
        )

    def test_queryset_for_provider_and_account_can_be_locked(self):
        provider_queryset = (
            selector.get_payment_provider_api_key_queryset_for_provider(
                self.provider,
                for_update=True,
            )
        )
        account_queryset = (
            selector.get_payment_provider_api_key_queryset_for_account(
                uuid4(),
                for_update=True,
            )
        )

        self.assertTrue(provider_queryset.query.select_for_update)
        self.assertTrue(account_queryset.query.select_for_update)

    def test_with_relations_selector_uses_select_related(self):
        queryset = selector.get_payment_provider_api_keys_with_relations()

        self.assertIn("provider", queryset.query.select_related)
        self.assertIn("provider_account", queryset.query.select_related)

    def test_without_relations_selector_does_not_use_select_related(self):
        queryset = selector.get_payment_provider_api_keys_without_relations()

        self.assertEqual(queryset.query.select_related, False)

    def test_export_queryset_excludes_sensitive_api_key_field(self):
        api_key = self.create_api_key(
            api_key_value="sensitive-export-secret",
        )

        exported = selector.get_payment_provider_api_keys_for_export().get(
            pk=api_key.pk,
        )

        self.assertIn("api_key", exported.get_deferred_fields())
        self.assertNotIn("provider", exported.get_deferred_fields())
        self.assertNotIn("provider_account", exported.get_deferred_fields())
        self.assertEqual(exported.provider, self.provider)

    def test_export_queryset_applies_filters(self):
        now = timezone.now()
        matching = self.create_api_key(
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            status=PaymentProviderApiKey.Status.PENDING,
        )
        self.create_api_key(
            provider=self.other_provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            status=PaymentProviderApiKey.Status.PENDING,
        )
        self.create_api_key(
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.TEST,
            status=PaymentProviderApiKey.Status.PENDING,
        )

        results = selector.get_payment_provider_api_keys_for_export(
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            status=PaymentProviderApiKey.Status.PENDING,
            created_from=matching.created_at - timedelta(seconds=1),
            created_until=now + timedelta(seconds=1),
        )

        self.assertEqual(list(results), [matching])

    def test_export_queryset_supports_custom_ordering(self):
        self.create_api_key(name="Zulu key")
        alpha = self.create_api_key(name="Alpha key")

        results = selector.get_payment_provider_api_keys_for_export(
            ordering="name",
        )

        self.assertEqual(list(results)[0].pk, alpha.pk)

    def test_safe_value_fields_never_include_api_key(self):
        self.assertNotIn("api_key", selector.SAFE_VALUE_FIELDS)

    def test_ordering_allowlist_excludes_sensitive_credential_field(self):
        self.assertNotIn("api_key", selector.ALLOWED_ORDERING_FIELDS)