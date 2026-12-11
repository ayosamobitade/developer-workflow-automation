from datetime import timedelta
from uuid import uuid4

from django.db import connection
from django.test import TestCase
from django.utils import timezone

from core.finance.payment_providers.models.provider_credentials.payment_provider_access_token import (
    PaymentProviderAccessToken,
)
from core.finance.payment_providers.selectors.provider_credentials import (
    payment_provider_access_token_selector as selector,
)
from core.finance.payment_providers.tests.factories.payment_provider_region_factory import (
    PaymentProviderRegionFactory,
)


class PaymentProviderAccessTokenSelectorTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        region = PaymentProviderRegionFactory()
        cls.provider = region.provider
        region.delete()

        cls.provider.__class__.objects.filter(pk=cls.provider.pk).update(
            is_active=True,
            is_enabled=True,
        )
        cls.provider.refresh_from_db()

        cls.other_provider_region = PaymentProviderRegionFactory()
        cls.other_provider = cls.other_provider_region.provider
        cls.other_provider.__class__.objects.filter(
            pk=cls.other_provider.pk
        ).update(
            is_active=True,
            is_enabled=True,
        )
        cls.other_provider.refresh_from_db()

    def setUp(self):
        self.now = timezone.now()
        self.token_counter = 0

    def create_token(self, provider=None, **overrides):
        self.token_counter += 1
        values = {
            "provider": provider or self.provider,
            "name": f"token-{self.token_counter}",
            "access_token": f"encrypted-access-token-{self.token_counter}",
            "refresh_token": f"encrypted-refresh-token-{self.token_counter}",
            "token_prefix": f"prefix-{self.token_counter}",
            "scopes": ["payments:read"],
            "environment": PaymentProviderAccessToken.Environment.TEST,
            "status": PaymentProviderAccessToken.Status.PENDING,
            "is_active": False,
        }
        values.update(overrides)
        return PaymentProviderAccessToken.objects.create(**values)

    def create_active_token(self, **overrides):
        values = {
            "status": PaymentProviderAccessToken.Status.ACTIVE,
            "is_active": True,
            "issued_at": self.now - timedelta(days=1),
            "expires_at": self.now + timedelta(days=1),
        }
        values.update(overrides)
        return self.create_token(**values)

    def test_base_queryset_returns_all_tokens(self):
        first = self.create_token()
        second = self.create_token(provider=self.other_provider)

        queryset = selector.get_payment_provider_access_token_queryset()

        self.assertQuerySetEqual(
            queryset.order_by("pk"),
            sorted([first, second], key=lambda token: str(token.pk)),
            transform=lambda token: token,
        )

    def test_base_queryset_selects_related_provider_and_account_by_default(self):
        queryset = selector.get_payment_provider_access_token_queryset()

        self.assertIn("provider", queryset.query.select_related)
        self.assertIn("provider_account", queryset.query.select_related)

    def test_base_queryset_can_disable_related_loading(self):
        queryset = selector.get_payment_provider_access_token_queryset(
            with_relations=False
        )

        self.assertFalse(queryset.query.select_related)

    def test_base_queryset_supports_for_update(self):
        if not connection.features.has_select_for_update:
            self.skipTest("Database backend does not support SELECT FOR UPDATE.")

        with self.assertNumQueries(1):
            list(
                selector.get_payment_provider_access_token_queryset(
                    for_update=True
                )[:1]
            )

    def test_get_all_returns_tokens_using_default_ordering(self):
        older = self.create_token()
        newer = self.create_token()

        queryset = selector.get_all_payment_provider_access_tokens()

        self.assertEqual(
            list(queryset.values_list("pk", flat=True)),
            [newer.pk, older.pk],
        )

    def test_get_all_accepts_valid_custom_ordering(self):
        first = self.create_token(name="Alpha")
        second = self.create_token(name="Zulu")

        queryset = selector.get_all_payment_provider_access_tokens(
            ordering="name"
        )

        self.assertEqual(
            list(queryset.values_list("pk", flat=True)),
            [first.pk, second.pk],
        )

    def test_get_all_ignores_unsupported_ordering_fields(self):
        token = self.create_token()

        queryset = selector.get_all_payment_provider_access_tokens(
            ordering=("unsupported_field",)
        )

        self.assertEqual(list(queryset), [token])

    def test_get_all_accepts_multiple_ordering_fields(self):
        first = self.create_token(
            name="Alpha",
            status=PaymentProviderAccessToken.Status.PENDING,
        )
        second = self.create_token(
            name="Alpha",
            status=PaymentProviderAccessToken.Status.INVALID,
        )

        queryset = selector.get_all_payment_provider_access_tokens(
            ordering=("name", "status")
        )

        self.assertEqual(
            list(queryset.values_list("pk", flat=True)),
            [first.pk, second.pk],
        )

    def test_get_by_id_accepts_uuid(self):
        token = self.create_token()

        result = selector.get_payment_provider_access_token_by_id(token.pk)

        self.assertEqual(result, token)

    def test_get_by_id_accepts_uuid_string(self):
        token = self.create_token()

        result = selector.get_payment_provider_access_token_by_id(str(token.pk))

        self.assertEqual(result, token)

    def test_get_by_id_returns_none_for_invalid_or_missing_id(self):
        self.assertIsNone(
            selector.get_payment_provider_access_token_by_id("not-a-uuid")
        )
        self.assertIsNone(
            selector.get_payment_provider_access_token_by_id(uuid4())
        )
        self.assertIsNone(
            selector.get_payment_provider_access_token_by_id(None)
        )

    def test_get_by_id_can_disable_related_loading(self):
        token = self.create_token()

        result = selector.get_payment_provider_access_token_by_id(
            token.pk,
            with_relations=False,
        )

        self.assertEqual(result, token)
        self.assertFalse(result._state.fields_cache)

    def test_get_by_id_for_update_accepts_uuid_and_string(self):
        token = self.create_token()

        self.assertEqual(
            selector.get_payment_provider_access_token_by_id_for_update(
                token.pk
            ),
            token,
        )
        self.assertEqual(
            selector.get_payment_provider_access_token_by_id_for_update(
                str(token.pk)
            ),
            token,
        )

    def test_get_by_id_for_update_returns_none_for_invalid_or_missing_id(self):
        self.assertIsNone(
            selector.get_payment_provider_access_token_by_id_for_update(
                "invalid"
            )
        )
        self.assertIsNone(
            selector.get_payment_provider_access_token_by_id_for_update(
                uuid4()
            )
        )

    def test_get_by_provider_accepts_model_instance_or_id(self):
        token = self.create_token()

        by_instance = selector.get_payment_provider_access_tokens_by_provider(
            self.provider
        )
        by_id = selector.get_payment_provider_access_tokens_by_provider(
            self.provider.pk
        )

        self.assertEqual(list(by_instance), [token])
        self.assertEqual(list(by_id), [token])

    def test_get_by_provider_returns_empty_for_none(self):
        queryset = selector.get_payment_provider_access_tokens_by_provider(
            None
        )

        self.assertFalse(queryset.exists())

    def test_get_by_provider_supports_environment_status_and_active_filters(self):
        matching = self.create_token(
            environment=PaymentProviderAccessToken.Environment.LIVE,
            status=PaymentProviderAccessToken.Status.ACTIVE,
            is_active=True,
        )
        self.create_token(
            environment=PaymentProviderAccessToken.Environment.TEST,
            status=PaymentProviderAccessToken.Status.ACTIVE,
            is_active=True,
        )
        self.create_token(
            environment=PaymentProviderAccessToken.Environment.LIVE,
            status=PaymentProviderAccessToken.Status.PENDING,
            is_active=False,
        )

        queryset = selector.get_payment_provider_access_tokens_by_provider(
            self.provider,
            environment=PaymentProviderAccessToken.Environment.LIVE,
            status=PaymentProviderAccessToken.Status.ACTIVE,
            is_active=True,
        )

        self.assertEqual(list(queryset), [matching])

    def test_get_by_provider_account_returns_empty_for_nonexistent_account(self):
        token = self.create_token()

        queryset = selector.get_payment_provider_access_tokens_by_provider_account(
            uuid4()
        )

        self.assertFalse(queryset.exists())
        self.assertTrue(
            selector.get_payment_provider_access_tokens_by_provider_account(
                token.provider_account_id
            ).count()
            == 0
        )

    def test_get_by_provider_account_supports_filters(self):
        token = self.create_token(
            provider_account=None,
            environment=PaymentProviderAccessToken.Environment.LIVE,
            status=PaymentProviderAccessToken.Status.ACTIVE,
            is_active=True,
        )

        queryset = selector.get_payment_provider_access_tokens_by_provider_account(
            uuid4(),
            environment=PaymentProviderAccessToken.Environment.LIVE,
            status=PaymentProviderAccessToken.Status.ACTIVE,
            is_active=True,
        )

        self.assertFalse(queryset.exists())
        self.assertEqual(token.provider, self.provider)

    def test_get_by_status_supports_provider_and_environment_filters(self):
        matching = self.create_token(
            status=PaymentProviderAccessToken.Status.INVALID,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )
        self.create_token(
            provider=self.other_provider,
            status=PaymentProviderAccessToken.Status.INVALID,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )
        self.create_token(
            status=PaymentProviderAccessToken.Status.INVALID,
            environment=PaymentProviderAccessToken.Environment.TEST,
        )

        queryset = selector.get_payment_provider_access_tokens_by_status(
            PaymentProviderAccessToken.Status.INVALID,
            provider=self.provider,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )

        self.assertEqual(list(queryset), [matching])

    def test_get_by_environment_supports_provider_and_status_filters(self):
        matching = self.create_token(
            environment=PaymentProviderAccessToken.Environment.LIVE,
            status=PaymentProviderAccessToken.Status.PENDING,
        )
        self.create_token(
            provider=self.other_provider,
            environment=PaymentProviderAccessToken.Environment.LIVE,
            status=PaymentProviderAccessToken.Status.PENDING,
        )
        self.create_token(
            environment=PaymentProviderAccessToken.Environment.LIVE,
            status=PaymentProviderAccessToken.Status.INVALID,
        )

        queryset = selector.get_payment_provider_access_tokens_by_environment(
            PaymentProviderAccessToken.Environment.LIVE,
            provider=self.provider,
            status=PaymentProviderAccessToken.Status.PENDING,
        )

        self.assertEqual(list(queryset), [matching])

    def test_get_active_tokens_excludes_expired_and_revoked_tokens(self):
        valid = self.create_active_token()
        self.create_token(
            status=PaymentProviderAccessToken.Status.ACTIVE,
            is_active=True,
            expires_at=self.now - timedelta(seconds=1),
        )
        self.create_token(
            status=PaymentProviderAccessToken.Status.REVOKED,
            is_active=False,
            revoked_at=self.now,
        )
        self.create_token(
            status=PaymentProviderAccessToken.Status.ACTIVE,
            is_active=False,
        )

        queryset = selector.get_active_payment_provider_access_tokens()

        self.assertEqual(list(queryset), [valid])

    def test_get_active_tokens_supports_provider_and_environment_filters(self):
        matching = self.create_active_token(
            environment=PaymentProviderAccessToken.Environment.LIVE
        )
        self.create_active_token(provider=self.other_provider)
        self.create_active_token(
            environment=PaymentProviderAccessToken.Environment.TEST
        )

        queryset = selector.get_active_payment_provider_access_tokens(
            provider=self.provider,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )

        self.assertEqual(list(queryset), [matching])

    def test_get_active_tokens_supports_provider_account_filter(self):
        self.create_active_token()

        queryset = selector.get_active_payment_provider_access_tokens(
            provider_account=uuid4()
        )

        self.assertFalse(queryset.exists())

    def test_get_valid_tokens_matches_active_valid_tokens(self):
        valid = self.create_active_token()
        self.create_token()

        queryset = selector.get_valid_payment_provider_access_tokens()

        self.assertEqual(list(queryset), [valid])

    def test_get_inactive_tokens_filters_by_provider_and_environment(self):
        matching = self.create_token(
            environment=PaymentProviderAccessToken.Environment.LIVE
        )
        self.create_token(
            provider=self.other_provider,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )
        self.create_token(
            environment=PaymentProviderAccessToken.Environment.TEST
        )
        self.create_active_token()

        queryset = selector.get_inactive_payment_provider_access_tokens(
            provider=self.provider,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )

        self.assertEqual(list(queryset), [matching])

    def test_get_expired_tokens_uses_supplied_as_of_time(self):
        expired = self.create_token(
            expires_at=self.now - timedelta(days=1)
        )
        self.create_token(expires_at=self.now + timedelta(days=1))
        self.create_token(expires_at=None)

        queryset = selector.get_expired_payment_provider_access_tokens(
            as_of=self.now
        )

        self.assertEqual(list(queryset), [expired])

    def test_get_expired_tokens_supports_provider_account_and_environment_filters(self):
        matching = self.create_token(
            environment=PaymentProviderAccessToken.Environment.LIVE,
            expires_at=self.now - timedelta(hours=1),
        )
        self.create_token(
            provider=self.other_provider,
            environment=PaymentProviderAccessToken.Environment.LIVE,
            expires_at=self.now - timedelta(hours=1),
        )
        self.create_token(
            environment=PaymentProviderAccessToken.Environment.TEST,
            expires_at=self.now - timedelta(hours=1),
        )

        queryset = selector.get_expired_payment_provider_access_tokens(
            provider=self.provider,
            environment=PaymentProviderAccessToken.Environment.LIVE,
            as_of=self.now,
        )

        self.assertEqual(list(queryset), [matching])

    def test_get_unexpired_tokens_includes_tokens_without_expiration(self):
        no_expiration = self.create_token(expires_at=None)
        future_expiration = self.create_token(
            expires_at=self.now + timedelta(days=1)
        )
        self.create_token(expires_at=self.now - timedelta(seconds=1))

        queryset = selector.get_unexpired_payment_provider_access_tokens(
            as_of=self.now
        )

        self.assertCountEqual(queryset, [no_expiration, future_expiration])

    def test_get_unexpired_tokens_supports_provider_and_environment_filters(self):
        matching = self.create_token(
            environment=PaymentProviderAccessToken.Environment.LIVE,
            expires_at=self.now + timedelta(days=1),
        )
        self.create_token(
            provider=self.other_provider,
            environment=PaymentProviderAccessToken.Environment.LIVE,
            expires_at=self.now + timedelta(days=1),
        )

        queryset = selector.get_unexpired_payment_provider_access_tokens(
            provider=self.provider,
            environment=PaymentProviderAccessToken.Environment.LIVE,
            as_of=self.now,
        )

        self.assertEqual(list(queryset), [matching])

    def test_get_revoked_tokens_requires_revoked_status_and_timestamp(self):
        revoked = self.create_token(
            status=PaymentProviderAccessToken.Status.REVOKED,
            revoked_at=self.now,
        )
        self.create_token(
            status=PaymentProviderAccessToken.Status.INVALID
        )

        queryset = selector.get_revoked_payment_provider_access_tokens()

        self.assertEqual(list(queryset), [revoked])

    def test_get_revoked_tokens_supports_provider_and_environment_filters(self):
        matching = self.create_token(
            status=PaymentProviderAccessToken.Status.REVOKED,
            revoked_at=self.now,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )
        self.create_token(
            provider=self.other_provider,
            status=PaymentProviderAccessToken.Status.REVOKED,
            revoked_at=self.now,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )

        queryset = selector.get_revoked_payment_provider_access_tokens(
            provider=self.provider,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )

        self.assertEqual(list(queryset), [matching])

    def test_get_pending_tokens_returns_pending_status(self):
        pending = self.create_token()
        self.create_token(status=PaymentProviderAccessToken.Status.INVALID)

        queryset = selector.get_pending_payment_provider_access_tokens()

        self.assertEqual(list(queryset), [pending])

    def test_get_by_token_type_supports_provider_and_environment(self):
        matching = self.create_token(
            token_type=PaymentProviderAccessToken.TokenType.MAC,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )
        self.create_token(
            token_type=PaymentProviderAccessToken.TokenType.BEARER,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )
        self.create_token(
            token_type=PaymentProviderAccessToken.TokenType.MAC,
            provider=self.other_provider,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )

        queryset = selector.get_payment_provider_access_tokens_by_token_type(
            PaymentProviderAccessToken.TokenType.MAC,
            provider=self.provider,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )

        self.assertEqual(list(queryset), [matching])

    def test_get_by_scope_matches_json_scope(self):
        matching = self.create_token(
            scopes=["payments:read", "payments:write"]
        )
        self.create_token(scopes=["payments:read"])
        self.create_token(scopes=["customers:read"])

        queryset = selector.get_payment_provider_access_tokens_by_scope(
            "payments:write"
        )

        self.assertEqual(list(queryset), [matching])

    def test_get_by_scope_strips_scope_and_applies_optional_filters(self):
        matching = self.create_token(
            scopes=["payments:write"],
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )
        self.create_token(
            provider=self.other_provider,
            scopes=["payments:write"],
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )

        queryset = selector.get_payment_provider_access_tokens_by_scope(
            " payments:write ",
            provider=self.provider,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )

        self.assertEqual(list(queryset), [matching])

    def test_get_by_scope_returns_empty_for_invalid_scope(self):
        self.create_token(scopes=["payments:read"])

        for scope in ("", "   ", None, 123):
            with self.subTest(scope=scope):
                queryset = selector.get_payment_provider_access_tokens_by_scope(
                    scope
                )
                self.assertFalse(queryset.exists())

    def test_search_matches_name_and_token_prefix(self):
        by_name = self.create_token(name="Production Gateway")
        by_prefix = self.create_token(token_prefix="prod-prefix")

        self.assertEqual(
            list(selector.search_payment_provider_access_tokens("production")),
            [by_name],
        )
        self.assertEqual(
            list(selector.search_payment_provider_access_tokens("prod-prefix")),
            [by_prefix],
        )

    def test_search_matches_provider_name_and_code(self):
        provider_name = self.provider.name
        provider_code = self.provider.code

        matching = self.create_token()

        self.assertIn(
            matching,
            selector.search_payment_provider_access_tokens(provider_name),
        )
        self.assertIn(
            matching,
            selector.search_payment_provider_access_tokens(provider_code),
        )

    def test_search_strips_search_term_and_applies_filters(self):
        matching = self.create_token(
            environment=PaymentProviderAccessToken.Environment.LIVE,
            status=PaymentProviderAccessToken.Status.ACTIVE,
            is_active=True,
        )
        self.create_token(
            environment=PaymentProviderAccessToken.Environment.TEST,
            status=PaymentProviderAccessToken.Status.ACTIVE,
            is_active=True,
        )

        queryset = selector.search_payment_provider_access_tokens(
            " token- ",
            provider=self.provider,
            environment=PaymentProviderAccessToken.Environment.LIVE,
            status=PaymentProviderAccessToken.Status.ACTIVE,
            is_active=True,
        )

        self.assertEqual(list(queryset), [matching])

    def test_search_returns_empty_for_blank_or_non_string_term(self):
        self.create_token()

        for term in ("", "   ", None, 123):
            with self.subTest(term=term):
                self.assertFalse(
                    selector.search_payment_provider_access_tokens(
                        term
                    ).exists()
                )

    def test_filter_supports_provider_environment_status_and_active(self):
        matching = self.create_token(
            environment=PaymentProviderAccessToken.Environment.LIVE,
            status=PaymentProviderAccessToken.Status.PENDING,
            is_active=False,
        )
        self.create_token(
            provider=self.other_provider,
            environment=PaymentProviderAccessToken.Environment.LIVE,
            status=PaymentProviderAccessToken.Status.PENDING,
            is_active=False,
        )
        self.create_token(
            environment=PaymentProviderAccessToken.Environment.TEST,
            status=PaymentProviderAccessToken.Status.PENDING,
            is_active=False,
        )

        queryset = selector.filter_payment_provider_access_tokens(
            provider=self.provider,
            environment=PaymentProviderAccessToken.Environment.LIVE,
            status=PaymentProviderAccessToken.Status.PENDING,
            is_active=False,
        )

        self.assertEqual(list(queryset), [matching])

    def test_filter_supports_name_prefix_and_scope(self):
        matching = self.create_token(
            name="Production access",
            token_prefix="prod",
            scopes=["payments:read", "payments:write"],
        )
        self.create_token(
            name="Production access",
            token_prefix="prod",
            scopes=["payments:read"],
        )

        queryset = selector.filter_payment_provider_access_tokens(
            name=" production ",
            token_prefix=" prod ",
            scope=" payments:write ",
        )

        self.assertEqual(list(queryset), [matching])

    def test_filter_supports_issued_date_range(self):
        matching = self.create_token(
            issued_at=self.now - timedelta(days=2)
        )
        self.create_token(
            issued_at=self.now - timedelta(days=10)
        )
        self.create_token(issued_at=self.now)

        queryset = selector.filter_payment_provider_access_tokens(
            issued_from=self.now - timedelta(days=3),
            issued_until=self.now - timedelta(days=1),
        )

        self.assertEqual(list(queryset), [matching])

    def test_filter_supports_expiry_date_range(self):
        matching = self.create_token(
            expires_at=self.now + timedelta(days=2)
        )
        self.create_token(
            expires_at=self.now - timedelta(days=2)
        )
        self.create_token(expires_at=self.now + timedelta(days=10))

        queryset = selector.filter_payment_provider_access_tokens(
            expires_from=self.now + timedelta(days=1),
            expires_until=self.now + timedelta(days=3),
        )

        self.assertEqual(list(queryset), [matching])

    def test_filter_supports_last_used_date_range(self):
        matching = self.create_token(
            last_used_at=self.now - timedelta(days=2)
        )
        self.create_token(
            last_used_at=self.now - timedelta(days=10)
        )

        queryset = selector.filter_payment_provider_access_tokens(
            last_used_from=self.now - timedelta(days=3),
            last_used_until=self.now - timedelta(days=1),
        )

        self.assertEqual(list(queryset), [matching])

    def test_filter_supports_created_date_range(self):
        matching = self.create_token()

        queryset = selector.filter_payment_provider_access_tokens(
            created_from=self.now - timedelta(days=1),
            created_until=self.now + timedelta(days=1),
        )

        self.assertEqual(list(queryset), [matching])

    def test_filter_supports_refreshed_date_range(self):
        matching = self.create_token(
            last_refreshed_at=self.now - timedelta(days=2)
        )
        self.create_token(
            last_refreshed_at=self.now - timedelta(days=10)
        )

        queryset = selector.filter_payment_provider_access_tokens(
            refreshed_from=self.now - timedelta(days=3),
            refreshed_until=self.now - timedelta(days=1),
        )

        self.assertEqual(list(queryset), [matching])

    def test_filter_supports_revoked_true_and_false(self):
        revoked = self.create_token(
            status=PaymentProviderAccessToken.Status.REVOKED,
            revoked_at=self.now,
        )
        not_revoked = self.create_token()

        revoked_queryset = selector.filter_payment_provider_access_tokens(
            revoked=True
        )
        not_revoked_queryset = selector.filter_payment_provider_access_tokens(
            revoked=False
        )

        self.assertEqual(list(revoked_queryset), [revoked])
        self.assertEqual(list(not_revoked_queryset), [not_revoked])

    def test_filter_can_exclude_expired_tokens(self):
        unexpired = self.create_token(
            expires_at=self.now + timedelta(days=1)
        )
        self.create_token(expires_at=self.now - timedelta(days=1))
        self.create_token(expires_at=None)

        queryset = selector.filter_payment_provider_access_tokens(
            include_expired=False,
            as_of=self.now,
        )

        self.assertCountEqual(queryset, [unexpired])

    def test_filter_includes_expired_tokens_by_default(self):
        expired = self.create_token(
            expires_at=self.now - timedelta(days=1)
        )
        unexpired = self.create_token(
            expires_at=self.now + timedelta(days=1)
        )

        queryset = selector.filter_payment_provider_access_tokens()

        self.assertCountEqual(queryset, [expired, unexpired])

    def test_get_tokens_issued_between_includes_boundaries(self):
        start = self.now - timedelta(days=5)
        end = self.now + timedelta(days=5)
        first = self.create_token(issued_at=start)
        second = self.create_token(issued_at=end)
        self.create_token(issued_at=start - timedelta(seconds=1))

        queryset = selector.get_payment_provider_access_tokens_issued_between(
            start,
            end,
        )

        self.assertCountEqual(queryset, [first, second])

    def test_get_tokens_issued_between_supports_provider_filter(self):
        matching = self.create_token(issued_at=self.now)
        self.create_token(
            provider=self.other_provider,
            issued_at=self.now,
        )

        queryset = selector.get_payment_provider_access_tokens_issued_between(
            self.now - timedelta(days=1),
            self.now + timedelta(days=1),
            provider=self.provider,
        )

        self.assertEqual(list(queryset), [matching])

    def test_get_tokens_expiring_between_includes_boundaries(self):
        start = self.now - timedelta(days=1)
        end = self.now + timedelta(days=1)
        first = self.create_token(expires_at=start)
        second = self.create_token(expires_at=end)
        self.create_token(expires_at=end + timedelta(seconds=1))
        self.create_token(expires_at=None)

        queryset = selector.get_payment_provider_access_tokens_expiring_between(
            start,
            end,
        )

        self.assertCountEqual(queryset, [first, second])

    def test_get_tokens_expiring_between_supports_provider_and_environment(self):
        matching = self.create_token(
            expires_at=self.now,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )
        self.create_token(
            provider=self.other_provider,
            expires_at=self.now,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )

        queryset = selector.get_payment_provider_access_tokens_expiring_between(
            self.now - timedelta(days=1),
            self.now + timedelta(days=1),
            provider=self.provider,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )

        self.assertEqual(list(queryset), [matching])

    def test_get_tokens_last_used_between_includes_boundaries(self):
        start = self.now - timedelta(days=1)
        end = self.now + timedelta(days=1)
        first = self.create_token(last_used_at=start)
        second = self.create_token(last_used_at=end)
        self.create_token(last_used_at=end + timedelta(seconds=1))

        queryset = selector.get_payment_provider_access_tokens_last_used_between(
            start,
            end,
        )

        self.assertCountEqual(queryset, [first, second])

    def test_get_tokens_last_used_between_supports_provider_filter(self):
        matching = self.create_token(last_used_at=self.now)
        self.create_token(
            provider=self.other_provider,
            last_used_at=self.now,
        )

        queryset = selector.get_payment_provider_access_tokens_last_used_between(
            self.now - timedelta(days=1),
            self.now + timedelta(days=1),
            provider=self.provider,
        )

        self.assertEqual(list(queryset), [matching])

    def test_get_tokens_not_used_since_includes_never_used_by_default(self):
        old_use = self.create_token(
            last_used_at=self.now - timedelta(days=10)
        )
        never_used = self.create_token(last_used_at=None)
        self.create_token(last_used_at=self.now - timedelta(days=1))

        queryset = selector.get_payment_provider_access_tokens_not_used_since(
            self.now - timedelta(days=5)
        )

        self.assertCountEqual(queryset, [old_use, never_used])

    def test_get_tokens_not_used_since_can_exclude_never_used(self):
        old_use = self.create_token(
            last_used_at=self.now - timedelta(days=10)
        )
        self.create_token(last_used_at=None)

        queryset = selector.get_payment_provider_access_tokens_not_used_since(
            self.now - timedelta(days=5),
            include_never_used=False,
        )

        self.assertEqual(list(queryset), [old_use])

    def test_get_tokens_not_used_since_supports_provider_filter(self):
        matching = self.create_token(
            last_used_at=self.now - timedelta(days=10)
        )
        self.create_token(
            provider=self.other_provider,
            last_used_at=self.now - timedelta(days=10),
        )

        queryset = selector.get_payment_provider_access_tokens_not_used_since(
            self.now - timedelta(days=5),
            provider=self.provider,
        )

        self.assertEqual(list(queryset), [matching])

    def test_get_tokens_due_for_refresh_uses_expiry_cutoff(self):
        due = self.create_token(
            status=PaymentProviderAccessToken.Status.ACTIVE,
            is_active=True,
            expires_at=self.now + timedelta(minutes=5),
        )
        self.create_token(
            status=PaymentProviderAccessToken.Status.ACTIVE,
            is_active=True,
            expires_at=self.now + timedelta(hours=1),
        )
        self.create_token(
            status=PaymentProviderAccessToken.Status.PENDING,
            is_active=False,
            expires_at=self.now,
        )
        self.create_token(
            status=PaymentProviderAccessToken.Status.REVOKED,
            is_active=False,
            revoked_at=self.now,
            expires_at=self.now,
        )

        queryset = selector.get_payment_provider_access_tokens_due_for_refresh(
            refresh_before=self.now + timedelta(minutes=10)
        )

        self.assertEqual(list(queryset), [due])

    def test_get_tokens_due_for_refresh_supports_provider_and_environment(self):
        matching = self.create_token(
            status=PaymentProviderAccessToken.Status.ACTIVE,
            is_active=True,
            expires_at=self.now,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )
        self.create_token(
            provider=self.other_provider,
            status=PaymentProviderAccessToken.Status.ACTIVE,
            is_active=True,
            expires_at=self.now,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )

        queryset = selector.get_payment_provider_access_tokens_due_for_refresh(
            refresh_before=self.now + timedelta(minutes=1),
            provider=self.provider,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )

        self.assertEqual(list(queryset), [matching])

    def test_get_tokens_with_refresh_failures_applies_minimum(self):
        matching = self.create_token(refresh_failure_count=3)
        self.create_token(refresh_failure_count=1)
        self.create_token(refresh_failure_count=0)

        queryset = selector.get_payment_provider_access_tokens_with_refresh_failures(
            minimum_failures=2
        )

        self.assertEqual(list(queryset), [matching])

    def test_get_tokens_with_refresh_failures_normalizes_negative_minimum(self):
        first = self.create_token(refresh_failure_count=0)
        second = self.create_token(refresh_failure_count=2)

        queryset = selector.get_payment_provider_access_tokens_with_refresh_failures(
            minimum_failures=-5
        )

        self.assertCountEqual(queryset, [first, second])

    def test_get_tokens_with_refresh_failures_supports_provider_and_environment(self):
        matching = self.create_token(
            refresh_failure_count=2,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )
        self.create_token(
            provider=self.other_provider,
            refresh_failure_count=2,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )

        queryset = selector.get_payment_provider_access_tokens_with_refresh_failures(
            minimum_failures=1,
            provider=self.provider,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )

        self.assertEqual(list(queryset), [matching])

    def test_get_tokens_by_metadata_returns_matching_value(self):
        matching = self.create_token(
            metadata={"integration": "primary", "version": 2}
        )
        self.create_token(metadata={"integration": "secondary"})

        queryset = selector.get_payment_provider_access_tokens_by_metadata(
            "integration",
            "primary",
        )

        self.assertEqual(list(queryset), [matching])

    def test_get_tokens_by_metadata_supports_provider_and_environment(self):
        matching = self.create_token(
            metadata={"integration": "primary"},
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )
        self.create_token(
            provider=self.other_provider,
            metadata={"integration": "primary"},
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )

        queryset = selector.get_payment_provider_access_tokens_by_metadata(
            "integration",
            "primary",
            provider=self.provider,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )

        self.assertEqual(list(queryset), [matching])

    def test_get_tokens_by_metadata_returns_empty_for_invalid_key(self):
        self.create_token(metadata={"integration": "primary"})

        for key in ("", "   ", None, 123):
            with self.subTest(key=key):
                queryset = selector.get_payment_provider_access_tokens_by_metadata(
                    key,
                    "primary",
                )
                self.assertFalse(queryset.exists())

    def test_get_token_ids_returns_only_primary_keys(self):
        first = self.create_token()
        second = self.create_token()

        ids = selector.get_payment_provider_access_token_ids()

        self.assertCountEqual(list(ids), [first.pk, second.pk])

    def test_get_token_ids_accepts_custom_queryset(self):
        first = self.create_token()
        self.create_token(provider=self.other_provider)

        ids = selector.get_payment_provider_access_token_ids(
            queryset=PaymentProviderAccessToken.objects.filter(
                provider=self.provider
            )
        )

        self.assertEqual(list(ids), [first.pk])

    def test_get_token_values_uses_safe_fields_by_default(self):
        token = self.create_token()

        values = selector.get_payment_provider_access_token_values()

        self.assertEqual(len(values), 1)
        self.assertEqual(values[0]["id"], token.pk)
        self.assertEqual(values[0]["name"], token.name)
        self.assertNotIn("access_token", values[0])
        self.assertNotIn("refresh_token", values[0])
        self.assertNotIn("metadata", values[0])

    def test_get_token_values_accepts_explicit_fields(self):
        token = self.create_token()

        values = selector.get_payment_provider_access_token_values(
            fields=("id", "name", "environment")
        )

        self.assertEqual(
            values,
            [
                {
                    "id": token.pk,
                    "name": token.name,
                    "environment": token.environment,
                }
            ],
        )

    def test_get_token_values_accepts_custom_queryset(self):
        token = self.create_token()
        self.create_token(provider=self.other_provider)

        values = selector.get_payment_provider_access_token_values(
            fields=("id",),
            queryset=PaymentProviderAccessToken.objects.filter(
                provider=self.provider
            ),
        )

        self.assertEqual(values, [{"id": token.pk}])

    def test_get_token_count_returns_total_count(self):
        self.create_token()
        self.create_token()
        self.create_token(provider=self.other_provider)

        self.assertEqual(
            selector.get_payment_provider_access_token_count(),
            3,
        )

    def test_get_token_count_supports_all_filters(self):
        matching = self.create_token(
            environment=PaymentProviderAccessToken.Environment.LIVE,
            status=PaymentProviderAccessToken.Status.ACTIVE,
            is_active=True,
        )
        self.create_token(
            provider=self.other_provider,
            environment=PaymentProviderAccessToken.Environment.LIVE,
            status=PaymentProviderAccessToken.Status.ACTIVE,
            is_active=True,
        )
        self.create_token(
            environment=PaymentProviderAccessToken.Environment.TEST,
            status=PaymentProviderAccessToken.Status.ACTIVE,
            is_active=True,
        )

        self.assertEqual(
            selector.get_payment_provider_access_token_count(
                provider=self.provider,
                environment=PaymentProviderAccessToken.Environment.LIVE,
                status=PaymentProviderAccessToken.Status.ACTIVE,
                is_active=True,
            ),
            1,
        )
        self.assertEqual(matching.provider, self.provider)

    def test_get_token_count_accepts_custom_queryset(self):
        self.create_token()
        self.create_token(provider=self.other_provider)

        count = selector.get_payment_provider_access_token_count(
            queryset=PaymentProviderAccessToken.objects.filter(
                provider=self.provider
            )
        )

        self.assertEqual(count, 1)

    def test_exists_can_check_token_id_and_filters(self):
        token = self.create_token(
            environment=PaymentProviderAccessToken.Environment.LIVE
        )

        self.assertTrue(
            selector.payment_provider_access_token_exists(token_id=token.pk)
        )
        self.assertTrue(
            selector.payment_provider_access_token_exists(
                token_id=str(token.pk),
                provider=self.provider,
                environment=PaymentProviderAccessToken.Environment.LIVE,
            )
        )
        self.assertFalse(
            selector.payment_provider_access_token_exists(
                token_id=uuid4()
            )
        )
        self.assertFalse(
            selector.payment_provider_access_token_exists(
                token_id="invalid"
            )
        )

    def test_exists_supports_provider_account_status_and_active_filters(self):
        token = self.create_token(
            status=PaymentProviderAccessToken.Status.PENDING,
            is_active=False,
        )

        self.assertTrue(
            selector.payment_provider_access_token_exists(
                provider=self.provider,
                status=PaymentProviderAccessToken.Status.PENDING,
                is_active=False,
            )
        )
        self.assertFalse(
            selector.payment_provider_access_token_exists(
                provider=self.provider,
                status=PaymentProviderAccessToken.Status.ACTIVE,
            )
        )
        self.assertFalse(
            selector.payment_provider_access_token_exists(
                provider_account=uuid4()
            )
        )
        self.assertEqual(token.provider, self.provider)

    def test_status_counts_returns_every_status(self):
        self.create_token(status=PaymentProviderAccessToken.Status.ACTIVE)
        self.create_token(status=PaymentProviderAccessToken.Status.PENDING)
        self.create_token(status=PaymentProviderAccessToken.Status.INVALID)

        counts = selector.get_payment_provider_access_token_status_counts()

        self.assertEqual(
            set(counts),
            {
                status
                for status, _label in PaymentProviderAccessToken.Status.choices
            },
        )
        self.assertEqual(
            counts[PaymentProviderAccessToken.Status.ACTIVE],
            1,
        )
        self.assertEqual(
            counts[PaymentProviderAccessToken.Status.PENDING],
            1,
        )
        self.assertEqual(
            counts[PaymentProviderAccessToken.Status.INVALID],
            1,
        )

    def test_status_counts_support_provider_and_environment_filters(self):
        self.create_token(
            status=PaymentProviderAccessToken.Status.ACTIVE,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )
        self.create_token(
            status=PaymentProviderAccessToken.Status.PENDING,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )
        self.create_token(
            provider=self.other_provider,
            status=PaymentProviderAccessToken.Status.ACTIVE,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )

        counts = selector.get_payment_provider_access_token_status_counts(
            provider=self.provider,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )

        self.assertEqual(
            counts[PaymentProviderAccessToken.Status.ACTIVE],
            1,
        )
        self.assertEqual(
            counts[PaymentProviderAccessToken.Status.PENDING],
            1,
        )

    def test_environment_counts_returns_every_environment(self):
        self.create_token(
            environment=PaymentProviderAccessToken.Environment.TEST
        )
        self.create_token(
            environment=PaymentProviderAccessToken.Environment.LIVE
        )

        counts = selector.get_payment_provider_access_token_environment_counts()

        self.assertEqual(
            set(counts),
            {
                environment
                for environment, _label in PaymentProviderAccessToken.Environment.choices
            },
        )
        self.assertEqual(
            counts[PaymentProviderAccessToken.Environment.TEST],
            1,
        )
        self.assertEqual(
            counts[PaymentProviderAccessToken.Environment.LIVE],
            1,
        )

    def test_environment_counts_support_provider_and_status_filters(self):
        self.create_token(
            environment=PaymentProviderAccessToken.Environment.TEST,
            status=PaymentProviderAccessToken.Status.ACTIVE,
        )
        self.create_token(
            environment=PaymentProviderAccessToken.Environment.LIVE,
            status=PaymentProviderAccessToken.Status.ACTIVE,
        )
        self.create_token(
            environment=PaymentProviderAccessToken.Environment.LIVE,
            status=PaymentProviderAccessToken.Status.PENDING,
        )

        counts = selector.get_payment_provider_access_token_environment_counts(
            provider=self.provider,
            status=PaymentProviderAccessToken.Status.ACTIVE,
        )

        self.assertEqual(
            counts[PaymentProviderAccessToken.Environment.TEST],
            1,
        )
        self.assertEqual(
            counts[PaymentProviderAccessToken.Environment.LIVE],
            1,
        )

    def test_provider_counts_counts_distinct_providers(self):
        self.create_token()
        self.create_token()
        self.create_token(provider=self.other_provider)

        self.assertEqual(
            selector.get_payment_provider_access_token_provider_counts(),
            2,
        )

    def test_provider_counts_supports_environment_status_and_active_filters(self):
        self.create_token(
            environment=PaymentProviderAccessToken.Environment.LIVE,
            status=PaymentProviderAccessToken.Status.ACTIVE,
            is_active=True,
        )
        self.create_token(
            environment=PaymentProviderAccessToken.Environment.LIVE,
            status=PaymentProviderAccessToken.Status.ACTIVE,
            is_active=True,
        )
        self.create_token(
            provider=self.other_provider,
            environment=PaymentProviderAccessToken.Environment.LIVE,
            status=PaymentProviderAccessToken.Status.ACTIVE,
            is_active=True,
        )
        self.create_token(
            environment=PaymentProviderAccessToken.Environment.TEST,
            status=PaymentProviderAccessToken.Status.ACTIVE,
            is_active=True,
        )

        count = selector.get_payment_provider_access_token_provider_counts(
            environment=PaymentProviderAccessToken.Environment.LIVE,
            status=PaymentProviderAccessToken.Status.ACTIVE,
            is_active=True,
        )

        self.assertEqual(count, 2)

    def test_refresh_failure_total_sums_failure_counts(self):
        self.create_token(refresh_failure_count=2)
        self.create_token(refresh_failure_count=3)
        self.create_token(
            provider=self.other_provider,
            refresh_failure_count=7,
        )

        self.assertEqual(
            selector.get_payment_provider_access_token_refresh_failure_total(),
            12,
        )

    def test_refresh_failure_total_supports_provider_and_environment(self):
        self.create_token(
            refresh_failure_count=2,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )
        self.create_token(
            refresh_failure_count=3,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )
        self.create_token(
            provider=self.other_provider,
            refresh_failure_count=7,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )
        self.create_token(
            refresh_failure_count=11,
            environment=PaymentProviderAccessToken.Environment.TEST,
        )

        total = selector.get_payment_provider_access_token_refresh_failure_total(
            provider=self.provider,
            environment=PaymentProviderAccessToken.Environment.LIVE,
        )

        self.assertEqual(total, 5)

    def test_refresh_failure_total_returns_zero_for_empty_queryset(self):
        self.assertEqual(
            selector.get_payment_provider_access_token_refresh_failure_total(),
            0,
        )

    def test_queryset_for_provider_accepts_instance_and_id(self):
        token = self.create_token()
        self.create_token(provider=self.other_provider)

        by_instance = selector.get_payment_provider_access_token_queryset_for_provider(
            self.provider
        )
        by_id = selector.get_payment_provider_access_token_queryset_for_provider(
            self.provider.pk
        )

        self.assertEqual(list(by_instance), [token])
        self.assertEqual(list(by_id), [token])

    def test_queryset_for_provider_returns_empty_for_none(self):
        self.create_token()

        queryset = selector.get_payment_provider_access_token_queryset_for_provider(
            None
        )

        self.assertFalse(queryset.exists())

    def test_queryset_for_provider_supports_for_update(self):
        if not connection.features.has_select_for_update:
            self.skipTest("Database backend does not support SELECT FOR UPDATE.")

        with self.assertNumQueries(1):
            list(
                selector.get_payment_provider_access_token_queryset_for_provider(
                    self.provider,
                    for_update=True,
                )[:1]
            )

    def test_queryset_for_account_returns_empty_for_unknown_account(self):
        self.create_token()

        queryset = selector.get_payment_provider_access_token_queryset_for_account(
            uuid4()
        )

        self.assertFalse(queryset.exists())

    def test_queryset_for_account_returns_empty_for_none(self):
        self.create_token()

        queryset = selector.get_payment_provider_access_token_queryset_for_account(
            None
        )

        self.assertFalse(queryset.exists())

    def test_queryset_for_account_supports_for_update(self):
        if not connection.features.has_select_for_update:
            self.skipTest("Database backend does not support SELECT FOR UPDATE.")

        with self.assertNumQueries(1):
            list(
                selector.get_payment_provider_access_token_queryset_for_account(
                    uuid4(),
                    for_update=True,
                )[:1]
            )

    def test_with_relations_returns_related_queryset(self):
        queryset = selector.get_payment_provider_access_tokens_with_relations()

        self.assertIn("provider", queryset.query.select_related)
        self.assertIn("provider_account", queryset.query.select_related)

    def test_without_relations_returns_plain_queryset(self):
        queryset = selector.get_payment_provider_access_tokens_without_relations()

        self.assertFalse(queryset.query.select_related)

    def test_export_returns_only_safe_fields_and_related_identifiers(self):
        token = self.create_token()

        queryset = selector.get_payment_provider_access_tokens_for_export()
        result = queryset.get(pk=token.pk)

        self.assertEqual(result.pk, token.pk)
        self.assertEqual(result.provider_id, self.provider.pk)
        self.assertNotIn("access_token", queryset.query.deferred_loading[0])
        self.assertNotIn("refresh_token", queryset.query.deferred_loading[0])

    def test_export_supports_provider_environment_status_and_creation_filters(self):
        matching = self.create_token(
            environment=PaymentProviderAccessToken.Environment.LIVE,
            status=PaymentProviderAccessToken.Status.PENDING,
        )
        self.create_token(
            provider=self.other_provider,
            environment=PaymentProviderAccessToken.Environment.LIVE,
            status=PaymentProviderAccessToken.Status.PENDING,
        )
        self.create_token(
            environment=PaymentProviderAccessToken.Environment.TEST,
            status=PaymentProviderAccessToken.Status.PENDING,
        )

        queryset = selector.get_payment_provider_access_tokens_for_export(
            provider=self.provider,
            environment=PaymentProviderAccessToken.Environment.LIVE,
            status=PaymentProviderAccessToken.Status.PENDING,
            created_from=self.now - timedelta(days=1),
            created_until=self.now + timedelta(days=1),
        )

        self.assertEqual(list(queryset), [matching])

    def test_export_accepts_custom_ordering(self):
        first = self.create_token(name="Alpha")
        second = self.create_token(name="Zulu")

        queryset = selector.get_payment_provider_access_tokens_for_export(
            ordering="name"
        )

        self.assertEqual(
            list(queryset.values_list("pk", flat=True)),
            [first.pk, second.pk],
        )

    def test_safe_value_fields_exclude_secret_credentials(self):
        self.assertNotIn("access_token", selector.SAFE_VALUE_FIELDS)
        self.assertNotIn("refresh_token", selector.SAFE_VALUE_FIELDS)
        self.assertIn("token_prefix", selector.SAFE_VALUE_FIELDS)
        self.assertIn("scopes", selector.SAFE_VALUE_FIELDS)

    def test_ordering_normalizer_uses_default_for_empty_or_invalid_input(self):
        self.assertEqual(
            selector._normalize_ordering(None),
            selector.DEFAULT_ORDERING,
        )
        self.assertEqual(
            selector._normalize_ordering("unsupported"),
            selector.DEFAULT_ORDERING,
        )
        self.assertEqual(
            selector._normalize_ordering((None, 123)),
            selector.DEFAULT_ORDERING,
        )

    def test_ordering_normalizer_accepts_only_allowed_fields(self):
        self.assertEqual(
            selector._normalize_ordering(
                ("name", "-created_at", "unsupported", "-status")
            ),
            ("name", "-created_at", "-status"),
        )

    def test_uuid_normalizer_accepts_uuid_and_string(self):
        value = uuid4()

        self.assertEqual(selector._normalize_uuid(value), value)
        self.assertEqual(selector._normalize_uuid(str(value)), value)

    def test_uuid_normalizer_returns_none_for_invalid_values(self):
        for value in (None, "", "invalid", 123):
            with self.subTest(value=value):
                self.assertIsNone(selector._normalize_uuid(value))