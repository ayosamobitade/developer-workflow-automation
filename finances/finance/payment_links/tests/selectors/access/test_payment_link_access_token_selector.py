from datetime import timedelta
from uuid import uuid4

import pytest
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_links.models.access.payment_link_access_token import (
    PaymentLinkAccessToken,
)
from core.finance.payment_links.selectors.access.payment_link_access_token_selector import (
    PaymentLinkAccessTokenSelector,
)
from core.finance.payment_links.tests.factories.payment_link_access_policy_factory import (
    PaymentLinkAccessPolicyFactory,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def organization_id():
    return uuid4()


@pytest.fixture
def context_id():
    return uuid4()


@pytest.fixture
def payment_link(organization_id, context_id):
    return PaymentLinkFactory(
        organization_id=organization_id,
        context_id=context_id,
    )


@pytest.fixture
def access_policy(payment_link):
    return PaymentLinkAccessPolicyFactory(
        payment_link=payment_link,
        organization_id=payment_link.organization_id,
        context_id=payment_link.context_id,
        token_required=True,
        access_mode="token",
    )


@pytest.fixture
def token_factory(payment_link, access_policy):
    def create_token(**kwargs):
        defaults = {
            "payment_link": payment_link,
            "access_policy": access_policy,
            "organization_id": payment_link.organization_id,
            "context_id": payment_link.context_id,
            "token_hash": PaymentLinkAccessToken.hash_token(
                f"test-token-{uuid4()}"
            ),
            "token_prefix": f"test-{uuid4().hex[:8]}",
            "status": PaymentLinkAccessToken.Status.ACTIVE,
            "is_enabled": True,
        }
        defaults.update(kwargs)
        return PaymentLinkAccessToken.objects.create(**defaults)

    return create_token


@pytest.fixture
def token(token_factory):
    return token_factory()


class TestPaymentLinkAccessTokenSelectorQueryset:
    def test_get_queryset_returns_queryset(self, token):
        queryset = PaymentLinkAccessTokenSelector.get_queryset()

        assert isinstance(queryset, QuerySet)
        assert token in queryset

    def test_get_queryset_selects_related_records_by_default(self, token):
        queryset = PaymentLinkAccessTokenSelector.get_queryset()
        selected = queryset.get(pk=token.pk)

        assert selected._state.fields_cache["payment_link"].pk == token.payment_link_id
        assert selected._state.fields_cache["access_policy"].pk == token.access_policy_id

    def test_get_queryset_can_disable_select_related(self, token):
        queryset = PaymentLinkAccessTokenSelector.get_queryset(
            select_related=False
        )

        assert "payment_link" not in queryset.query.select_related
        assert "access_policy" not in queryset.query.select_related

    def test_get_queryset_can_prefetch_related_records(self, token):
        queryset = PaymentLinkAccessTokenSelector.get_queryset(
            prefetch_related=True
        )

        selected = queryset.get(pk=token.pk)

        assert selected._prefetched_objects_cache is not None
        assert "access_tokens" in selected.payment_link._prefetched_objects_cache
        assert "access_tokens" in selected.access_policy._prefetched_objects_cache


class TestPaymentLinkAccessTokenSelectorBasicLookups:
    def test_get_by_id_returns_matching_token(self, token):
        result = PaymentLinkAccessTokenSelector.get_by_id(token.pk)

        assert result == token

    def test_get_by_id_returns_none_for_unknown_id(self):
        result = PaymentLinkAccessTokenSelector.get_by_id(uuid4())

        assert result is None

    def test_get_by_id_scopes_by_organization(self, token):
        assert (
            PaymentLinkAccessTokenSelector.get_by_id(
                token.pk,
                organization_id=token.organization_id,
            )
            == token
        )

        assert (
            PaymentLinkAccessTokenSelector.get_by_id(
                token.pk,
                organization_id=uuid4(),
            )
            is None
        )

    def test_get_by_id_scopes_by_context(self, token):
        assert (
            PaymentLinkAccessTokenSelector.get_by_id(
                token.pk,
                context_id=token.context_id,
            )
            == token
        )

        assert (
            PaymentLinkAccessTokenSelector.get_by_id(
                token.pk,
                context_id=uuid4(),
            )
            is None
        )

    def test_get_by_token_hash_returns_matching_token(self, token):
        result = PaymentLinkAccessTokenSelector.get_by_token_hash(
            token.token_hash
        )

        assert result == token

    def test_get_by_token_hash_returns_none_for_empty_hash(self):
        assert PaymentLinkAccessTokenSelector.get_by_token_hash("") is None

    def test_get_by_token_hash_scopes_by_organization(self, token):
        assert (
            PaymentLinkAccessTokenSelector.get_by_token_hash(
                token.token_hash,
                organization_id=token.organization_id,
            )
            == token
        )

        assert (
            PaymentLinkAccessTokenSelector.get_by_token_hash(
                token.token_hash,
                organization_id=uuid4(),
            )
            is None
        )

    def test_get_by_prefix_returns_matching_tokens(self, token):
        result = PaymentLinkAccessTokenSelector.get_by_prefix(
            token.token_prefix
        )

        assert list(result) == [token]

    def test_get_by_prefix_scopes_by_organization(self, token):
        assert token in PaymentLinkAccessTokenSelector.get_by_prefix(
            token.token_prefix,
            organization_id=token.organization_id,
        )

        assert not PaymentLinkAccessTokenSelector.get_by_prefix(
            token.token_prefix,
            organization_id=uuid4(),
        ).exists()

    def test_get_by_payment_link(self, token):
        result = PaymentLinkAccessTokenSelector.get_by_payment_link(
            token.payment_link_id
        )

        assert list(result) == [token]

    def test_get_by_access_policy(self, token):
        result = PaymentLinkAccessTokenSelector.get_by_access_policy(
            token.access_policy_id
        )

        assert list(result) == [token]

    def test_get_by_organization(self, token):
        result = PaymentLinkAccessTokenSelector.get_by_organization(
            token.organization_id
        )

        assert token in result

    def test_get_by_context(self, token):
        result = PaymentLinkAccessTokenSelector.get_by_context(
            token.context_id
        )

        assert token in result

    def test_get_by_organization_and_context(self, token):
        result = PaymentLinkAccessTokenSelector.get_by_organization_and_context(
            token.organization_id,
            token.context_id,
        )

        assert token in result

    def test_get_by_organization_and_null_context(self, token_factory, token):
        null_context_token = token_factory(
            context_id=None,
            token_prefix=f"null-{uuid4().hex[:8]}",
        )

        result = PaymentLinkAccessTokenSelector.get_by_organization_and_context(
            token.organization_id,
            None,
        )

        assert null_context_token in result
        assert token not in result

    def test_get_by_creator(self, token_factory):
        creator_id = uuid4()
        created_token = token_factory(created_by_id=creator_id)

        result = PaymentLinkAccessTokenSelector.get_by_creator(creator_id)

        assert list(result) == [created_token]


class TestPaymentLinkAccessTokenSelectorLifecycle:
    def test_get_active_returns_enabled_unexpired_active_tokens(
        self,
        token_factory,
        token,
    ):
        active_token = token_factory(
            token_prefix=f"active-{uuid4().hex[:8]}",
            expires_at=timezone.now() + timedelta(days=1),
        )
        token_factory(
            status=PaymentLinkAccessToken.Status.REVOKED,
            is_enabled=False,
            revoked_at=timezone.now(),
        )
        token_factory(
            is_enabled=False,
            token_prefix=f"disabled-{uuid4().hex[:8]}",
        )
        token_factory(
            expires_at=timezone.now() - timedelta(seconds=1),
            token_prefix=f"expired-{uuid4().hex[:8]}",
        )

        results = PaymentLinkAccessTokenSelector.get_active()

        assert active_token in results
        assert token in results
        assert results.count() == 2

    def test_get_active_excludes_tokens_at_usage_limit(self, token_factory):
        exhausted_by_count = token_factory(
            max_uses=2,
            usage_count=2,
        )

        results = PaymentLinkAccessTokenSelector.get_active()

        assert exhausted_by_count not in results

    def test_get_active_applies_organization_and_context_scope(
        self,
        token_factory,
        token,
    ):
        other_organization_token = token_factory(
            organization_id=uuid4(),
            token_prefix=f"other-{uuid4().hex[:8]}",
        )

        results = PaymentLinkAccessTokenSelector.get_active(
            organization_id=token.organization_id,
            context_id=token.context_id,
        )

        assert token in results
        assert other_organization_token not in results

    def test_get_valid_delegates_to_active_filter(self, token):
        results = PaymentLinkAccessTokenSelector.get_valid()

        assert token in results

    def test_get_disabled(self, token_factory):
        disabled_token = token_factory(is_enabled=False)

        results = PaymentLinkAccessTokenSelector.get_disabled()

        assert disabled_token in results

    def test_get_revoked(self, token_factory):
        revoked_token = token_factory(
            status=PaymentLinkAccessToken.Status.REVOKED,
            is_enabled=False,
            revoked_at=timezone.now(),
        )

        results = PaymentLinkAccessTokenSelector.get_revoked()

        assert revoked_token in results

    def test_get_expired_includes_expired_status(self, token_factory):
        expired_token = token_factory(
            status=PaymentLinkAccessToken.Status.EXPIRED,
            is_enabled=False,
        )

        results = PaymentLinkAccessTokenSelector.get_expired()

        assert expired_token in results

    def test_get_expired_includes_elapsed_expiration(self, token_factory):
        elapsed_token = token_factory(
            expires_at=timezone.now() - timedelta(seconds=1),
        )

        results = PaymentLinkAccessTokenSelector.get_expired()

        assert elapsed_token in results

    def test_get_not_expired_excludes_expired_tokens(self, token_factory):
        valid_token = token_factory(
            expires_at=timezone.now() + timedelta(days=1),
        )
        expired_token = token_factory(
            status=PaymentLinkAccessToken.Status.EXPIRED,
            is_enabled=False,
        )
        elapsed_token = token_factory(
            expires_at=timezone.now() - timedelta(seconds=1),
        )

        results = PaymentLinkAccessTokenSelector.get_not_expired()

        assert valid_token in results
        assert expired_token not in results
        assert elapsed_token not in results

    def test_get_exhausted_includes_exhausted_status(self, token_factory):
        exhausted_token = token_factory(
            status=PaymentLinkAccessToken.Status.EXHAUSTED,
            is_enabled=False,
            max_uses=5,
            usage_count=5,
        )

        results = PaymentLinkAccessTokenSelector.get_exhausted()

        assert exhausted_token in results

    def test_get_exhausted_includes_usage_limit_reached(self, token_factory):
        exhausted_token = token_factory(
            max_uses=3,
            usage_count=3,
        )

        results = PaymentLinkAccessTokenSelector.get_exhausted()

        assert exhausted_token in results

    def test_get_unlimited(self, token_factory):
        unlimited_token = token_factory(max_uses=None)

        results = PaymentLinkAccessTokenSelector.get_unlimited()

        assert unlimited_token in results

    def test_get_with_usage_limit(self, token_factory):
        limited_token = token_factory(max_uses=10)

        results = PaymentLinkAccessTokenSelector.get_with_usage_limit()

        assert limited_token in results

    def test_get_near_usage_limit(self, token_factory):
        near_limit_token = token_factory(
            max_uses=10,
            usage_count=8,
        )
        below_window_token = token_factory(
            max_uses=10,
            usage_count=7,
        )
        exhausted_token = token_factory(
            max_uses=10,
            usage_count=10,
        )

        results = PaymentLinkAccessTokenSelector.get_near_usage_limit(
            minimum_remaining_uses=2,
        )

        assert near_limit_token in results
        assert below_window_token not in results
        assert exhausted_token not in results

    def test_get_near_usage_limit_rejects_negative_minimum(self):
        with pytest.raises(ValueError, match="cannot be negative"):
            PaymentLinkAccessTokenSelector.get_near_usage_limit(
                minimum_remaining_uses=-1
            )

    def test_get_expiring_returns_tokens_within_window(self, token_factory):
        now = timezone.now()
        expiring_token = token_factory(
            expires_at=now + timedelta(days=3),
        )
        outside_window_token = token_factory(
            expires_at=now + timedelta(days=10),
        )
        already_expired_token = token_factory(
            expires_at=now - timedelta(days=1),
        )
        disabled_token = token_factory(
            expires_at=now + timedelta(days=2),
            is_enabled=False,
            token_prefix=f"disabled-{uuid4().hex[:8]}",
        )

        results = PaymentLinkAccessTokenSelector.get_expiring(
            within=timedelta(days=7),
            now=now,
        )

        assert expiring_token in results
        assert outside_window_token not in results
        assert already_expired_token not in results
        assert disabled_token not in results

    def test_get_expiring_rejects_negative_window(self):
        with pytest.raises(ValueError, match="cannot be negative"):
            PaymentLinkAccessTokenSelector.get_expiring(
                within=timedelta(days=-1)
            )

    def test_get_without_expiration(self, token_factory):
        no_expiration_token = token_factory(expires_at=None)

        results = PaymentLinkAccessTokenSelector.get_without_expiration()

        assert no_expiration_token in results


class TestPaymentLinkAccessTokenSelectorUsage:
    def test_get_recently_used(self, token_factory):
        recent_token = token_factory(
            usage_count=1,
            last_used_at=timezone.now() - timedelta(days=2),
        )
        old_token = token_factory(
            usage_count=1,
            last_used_at=timezone.now() - timedelta(days=60),
        )
        never_used_token = token_factory(
            usage_count=0,
            last_used_at=None,
        )

        results = PaymentLinkAccessTokenSelector.get_recently_used()

        assert recent_token in results
        assert old_token not in results
        assert never_used_token not in results

    def test_get_recently_used_accepts_custom_start_time(self, token_factory):
        start = timezone.now() - timedelta(hours=12)
        recent_token = token_factory(
            usage_count=1,
            last_used_at=start + timedelta(hours=1),
        )
        old_token = token_factory(
            usage_count=1,
            last_used_at=start - timedelta(seconds=1),
        )

        results = PaymentLinkAccessTokenSelector.get_recently_used(
            since=start
        )

        assert recent_token in results
        assert old_token not in results

    def test_get_never_used(self, token_factory):
        never_used_token = token_factory(
            usage_count=0,
            last_used_at=None,
        )
        used_token = token_factory(
            usage_count=1,
            last_used_at=timezone.now(),
        )

        results = PaymentLinkAccessTokenSelector.get_never_used()

        assert never_used_token in results
        assert used_token not in results

    def test_get_used(self, token_factory):
        used_by_count = token_factory(
            usage_count=1,
            last_used_at=None,
        )
        used_by_timestamp = token_factory(
            usage_count=0,
            last_used_at=timezone.now(),
        )
        never_used = token_factory(
            usage_count=0,
            last_used_at=None,
        )

        results = PaymentLinkAccessTokenSelector.get_used()

        assert used_by_count in results
        assert used_by_timestamp in results
        assert never_used not in results


class TestPaymentLinkAccessTokenSelectorDateFilters:
    def test_get_created_between(self, token_factory):
        start = timezone.now()
        first = token_factory()
        second = token_factory()
        end = timezone.now()

        results = PaymentLinkAccessTokenSelector.get_created_between(
            start,
            end,
        )

        assert first in results
        assert second in results

    def test_get_created_between_rejects_missing_dates(self):
        with pytest.raises(ValueError, match="Both start and end"):
            PaymentLinkAccessTokenSelector.get_created_between(
                None,
                timezone.now(),
            )

    def test_get_created_between_rejects_reversed_dates(self):
        now = timezone.now()

        with pytest.raises(ValueError, match="later than end"):
            PaymentLinkAccessTokenSelector.get_created_between(
                now,
                now - timedelta(days=1),
            )

    def test_get_last_used_between(self, token_factory):
        start = timezone.now()
        used_at = start + timedelta(minutes=1)
        matching_token = token_factory(
            usage_count=1,
            last_used_at=used_at,
        )
        outside_token = token_factory(
            usage_count=1,
            last_used_at=start - timedelta(days=1),
        )

        results = PaymentLinkAccessTokenSelector.get_last_used_between(
            start,
            start + timedelta(hours=1),
        )

        assert matching_token in results
        assert outside_token not in results

    def test_get_updated_between(self, token_factory):
        start = timezone.now()
        matching_token = token_factory()
        end = timezone.now() + timedelta(seconds=1)

        results = PaymentLinkAccessTokenSelector.get_updated_between(
            start,
            end,
        )

        assert matching_token in results

    def test_date_filters_reject_reversed_ranges(self):
        now = timezone.now()

        with pytest.raises(ValueError, match="later than end"):
            PaymentLinkAccessTokenSelector.get_last_used_between(
                now,
                now - timedelta(days=1),
            )

        with pytest.raises(ValueError, match="later than end"):
            PaymentLinkAccessTokenSelector.get_updated_between(
                now,
                now - timedelta(days=1),
            )


class TestPaymentLinkAccessTokenSelectorSearchAndFilters:
    def test_search_matches_name(self, token_factory):
        matching_token = token_factory(name="Finance department access")
        token_factory(name="General access")

        results = PaymentLinkAccessTokenSelector.search("Finance")

        assert matching_token in results

    def test_search_matches_description(self, token_factory):
        matching_token = token_factory(
            description="Credential for the finance department"
        )

        results = PaymentLinkAccessTokenSelector.search("finance department")

        assert matching_token in results

    def test_search_matches_token_prefix(self, token_factory):
        matching_token = token_factory(token_prefix="finance-key-123")

        results = PaymentLinkAccessTokenSelector.search("finance-key")

        assert matching_token in results

    def test_search_matches_internal_notes(self, token_factory):
        matching_token = token_factory(
            internal_notes="Issued for annual registration"
        )

        results = PaymentLinkAccessTokenSelector.search("annual registration")

        assert matching_token in results

    def test_search_ignores_blank_term(self, token):
        results = PaymentLinkAccessTokenSelector.search("   ")

        assert token in results

    def test_search_applies_organization_and_context_scope(
        self,
        token_factory,
        token,
    ):
        other_organization_token = token_factory(
            organization_id=uuid4(),
            token_prefix=f"other-{uuid4().hex[:8]}",
            name="Matching search term",
        )

        results = PaymentLinkAccessTokenSelector.search(
            "Matching search term",
            organization_id=token.organization_id,
            context_id=token.context_id,
        )

        assert other_organization_token not in results

    @pytest.mark.parametrize(
        "status",
        [
            PaymentLinkAccessToken.Status.ACTIVE,
            PaymentLinkAccessToken.Status.REVOKED,
            PaymentLinkAccessToken.Status.EXPIRED,
            PaymentLinkAccessToken.Status.EXHAUSTED,
        ],
    )
    def test_filter_by_status(self, token_factory, status):
        token_kwargs = {"status": status}

        if status == PaymentLinkAccessToken.Status.REVOKED:
            token_kwargs["revoked_at"] = timezone.now()
            token_kwargs["is_enabled"] = False

        if status in (
            PaymentLinkAccessToken.Status.EXPIRED,
            PaymentLinkAccessToken.Status.EXHAUSTED,
        ):
            token_kwargs["is_enabled"] = False

        created_token = token_factory(**token_kwargs)

        results = PaymentLinkAccessTokenSelector.filter_by_status(status)

        assert created_token in results

    def test_filter_by_status_rejects_unsupported_status(self):
        with pytest.raises(ValueError, match="Unsupported access token status"):
            PaymentLinkAccessTokenSelector.filter_by_status("unknown")

    def test_filter_by_enabled(self, token_factory):
        enabled_token = token_factory(is_enabled=True)
        disabled_token = token_factory(
            is_enabled=False,
            token_prefix=f"disabled-{uuid4().hex[:8]}",
        )

        enabled_results = PaymentLinkAccessTokenSelector.filter_by_enabled(
            enabled=True
        )
        disabled_results = PaymentLinkAccessTokenSelector.filter_by_enabled(
            enabled=False
        )

        assert enabled_token in enabled_results
        assert disabled_token not in enabled_results
        assert disabled_token in disabled_results

    def test_filter_by_usage_range(self, token_factory):
        matching_token = token_factory(usage_count=5)
        below_range = token_factory(
            usage_count=1,
            token_prefix=f"below-{uuid4().hex[:8]}",
        )
        above_range = token_factory(
            usage_count=10,
            token_prefix=f"above-{uuid4().hex[:8]}",
        )

        results = PaymentLinkAccessTokenSelector.filter_by_usage_range(
            minimum=3,
            maximum=7,
        )

        assert matching_token in results
        assert below_range not in results
        assert above_range not in results

    @pytest.mark.parametrize(
        ("minimum", "maximum"),
        [
            (-1, None),
            (None, -1),
            (5, 2),
        ],
    )
    def test_filter_by_usage_range_rejects_invalid_bounds(
        self,
        minimum,
        maximum,
    ):
        with pytest.raises(ValueError):
            PaymentLinkAccessTokenSelector.filter_by_usage_range(
                minimum=minimum,
                maximum=maximum,
            )

    def test_filter_by_expiration_range(self, token_factory):
        now = timezone.now()
        matching_token = token_factory(
            expires_at=now + timedelta(days=3),
        )
        outside_token = token_factory(
            expires_at=now + timedelta(days=10),
        )

        results = PaymentLinkAccessTokenSelector.filter_by_expiration_range(
            start=now + timedelta(days=1),
            end=now + timedelta(days=5),
        )

        assert matching_token in results
        assert outside_token not in results

    def test_filter_by_expiration_range_can_include_non_expiring_tokens(
        self,
        token_factory,
    ):
        now = timezone.now()
        non_expiring_token = token_factory(expires_at=None)
        matching_token = token_factory(
            expires_at=now + timedelta(days=2),
        )

        results = PaymentLinkAccessTokenSelector.filter_by_expiration_range(
            start=now,
            end=now + timedelta(days=5),
            include_non_expiring=True,
        )

        assert non_expiring_token in results
        assert matching_token in results

    def test_filter_by_expiration_range_rejects_reversed_bounds(self):
        now = timezone.now()

        with pytest.raises(ValueError, match="later than end"):
            PaymentLinkAccessTokenSelector.filter_by_expiration_range(
                start=now,
                end=now - timedelta(days=1),
            )

    def test_filter_by_metadata(self, token_factory):
        matching_token = token_factory(
            metadata={
                "source": "dashboard",
                "campaign": "registration",
            }
        )
        token_factory(metadata={"source": "api"})

        results = PaymentLinkAccessTokenSelector.filter_by_metadata(
            {"source": "dashboard"}
        )

        assert matching_token in results

    def test_filter_by_metadata_rejects_non_dictionary(self):
        with pytest.raises(TypeError, match="dictionary"):
            PaymentLinkAccessTokenSelector.filter_by_metadata(["invalid"])

    def test_get_with_metadata_key(self, token_factory):
        matching_token = token_factory(
            metadata={"campaign": "registration"}
        )

        results = PaymentLinkAccessTokenSelector.get_with_metadata_key(
            "campaign"
        )

        assert matching_token in results

    def test_get_with_metadata_key_rejects_blank_key(self):
        with pytest.raises(ValueError, match="cannot be empty"):
            PaymentLinkAccessTokenSelector.get_with_metadata_key("   ")


class TestPaymentLinkAccessTokenSelectorRelationshipFilters:
    def test_get_by_payment_link_and_status(self, token_factory):
        matching_token = token_factory(
            status=PaymentLinkAccessToken.Status.ACTIVE,
        )

        results = PaymentLinkAccessTokenSelector.get_by_payment_link_and_status(
            matching_token.payment_link_id,
            PaymentLinkAccessToken.Status.ACTIVE,
        )

        assert matching_token in results

    def test_get_by_payment_link_and_status_rejects_invalid_status(self, token):
        with pytest.raises(ValueError, match="Unsupported access token status"):
            PaymentLinkAccessTokenSelector.get_by_payment_link_and_status(
                token.payment_link_id,
                "invalid",
            )

    def test_get_by_policy_and_status(self, token):
        results = PaymentLinkAccessTokenSelector.get_by_policy_and_status(
            token.access_policy_id,
            token.status,
        )

        assert token in results

    def test_get_by_policy_and_status_rejects_invalid_status(self, token):
        with pytest.raises(ValueError, match="Unsupported access token status"):
            PaymentLinkAccessTokenSelector.get_by_policy_and_status(
                token.access_policy_id,
                "invalid",
            )

    def test_get_with_payment_link_selects_related_records(self, token):
        result = PaymentLinkAccessTokenSelector.get_with_payment_link().get(
            pk=token.pk
        )

        assert "payment_link" in result._state.fields_cache
        assert "access_policy" in result._state.fields_cache

    def test_get_with_access_policy_selects_related_records(self, token):
        result = PaymentLinkAccessTokenSelector.get_with_access_policy().get(
            pk=token.pk
        )

        assert "access_policy" in result._state.fields_cache

    def test_get_with_related_records_prefetches_relationships(self, token):
        result = (
            PaymentLinkAccessTokenSelector.get_with_related_records()
            .get(pk=token.pk)
        )

        assert "access_tokens" in result.payment_link._prefetched_objects_cache
        assert "access_tokens" in result.access_policy._prefetched_objects_cache

    def test_get_with_related_records_scopes_by_organization(self, token):
        results = PaymentLinkAccessTokenSelector.get_with_related_records(
            organization_id=token.organization_id
        )

        assert token in results


class TestPaymentLinkAccessTokenSelectorValidationLookup:
    def test_get_for_validation_returns_valid_candidate(self, token):
        result = PaymentLinkAccessTokenSelector.get_for_validation(
            token.token_hash
        )

        assert result == token

    def test_get_for_validation_returns_none_for_unknown_hash(self):
        result = PaymentLinkAccessTokenSelector.get_for_validation(
            PaymentLinkAccessToken.hash_token("unknown-token")
        )

        assert result is None

    def test_get_for_validation_excludes_disabled_tokens(self, token_factory):
        disabled_token = token_factory(is_enabled=False)

        result = PaymentLinkAccessTokenSelector.get_for_validation(
            disabled_token.token_hash
        )

        assert result is None

    def test_get_for_validation_excludes_non_active_tokens(self, token_factory):
        revoked_token = token_factory(
            status=PaymentLinkAccessToken.Status.REVOKED,
            is_enabled=False,
            revoked_at=timezone.now(),
        )

        result = PaymentLinkAccessTokenSelector.get_for_validation(
            revoked_token.token_hash
        )

        assert result is None

    def test_get_for_validation_excludes_expired_tokens(self, token_factory):
        expired_token = token_factory(
            expires_at=timezone.now() - timedelta(seconds=1),
        )

        result = PaymentLinkAccessTokenSelector.get_for_validation(
            expired_token.token_hash
        )

        assert result is None

    def test_get_for_validation_excludes_exhausted_tokens(self, token_factory):
        exhausted_token = token_factory(
            max_uses=2,
            usage_count=2,
        )

        result = PaymentLinkAccessTokenSelector.get_for_validation(
            exhausted_token.token_hash
        )

        assert result is None

    def test_get_for_validation_applies_organization_scope(self, token):
        assert (
            PaymentLinkAccessTokenSelector.get_for_validation(
                token.token_hash,
                organization_id=uuid4(),
            )
            is None
        )

    def test_get_for_validation_accepts_custom_current_time(self, token_factory):
        now = timezone.now()
        candidate = token_factory(
            expires_at=now + timedelta(minutes=5),
        )

        result = PaymentLinkAccessTokenSelector.get_for_validation(
            candidate.token_hash,
            now=now,
        )

        assert result == candidate


class TestPaymentLinkAccessTokenSelectorStatistics:
    def test_get_usage_statistics_returns_all_expected_counts(
        self,
        token_factory,
    ):
        token_factory()
        token_factory(
            status=PaymentLinkAccessToken.Status.REVOKED,
            is_enabled=False,
            revoked_at=timezone.now(),
            usage_count=1,
        )
        token_factory(
            status=PaymentLinkAccessToken.Status.EXPIRED,
            is_enabled=False,
        )
        token_factory(
            status=PaymentLinkAccessToken.Status.EXHAUSTED,
            is_enabled=False,
            max_uses=1,
            usage_count=1,
        )
        token_factory(
            is_enabled=False,
            token_prefix=f"disabled-{uuid4().hex[:8]}",
        )
        token_factory(
            max_uses=5,
            usage_count=0,
            token_prefix=f"limited-{uuid4().hex[:8]}",
        )

        statistics = PaymentLinkAccessTokenSelector.get_usage_statistics()

        assert statistics == {
            "total": 6,
            "active": 2,
            "revoked": 1,
            "expired": 1,
            "exhausted": 1,
            "disabled": 4,
            "used": 2,
            "never_used": 4,
            "unlimited": 5,
            "limited": 1,
        }

    def test_get_usage_statistics_applies_organization_scope(
        self,
        token_factory,
        token,
    ):
        token_factory(
            organization_id=uuid4(),
            token_prefix=f"other-{uuid4().hex[:8]}",
        )

        statistics = PaymentLinkAccessTokenSelector.get_usage_statistics(
            organization_id=token.organization_id
        )

        assert statistics["total"] == 1

    def test_get_usage_statistics_applies_context_scope(
        self,
        token_factory,
        token,
    ):
        token_factory(
            context_id=uuid4(),
            token_prefix=f"other-{uuid4().hex[:8]}",
        )

        statistics = PaymentLinkAccessTokenSelector.get_usage_statistics(
            context_id=token.context_id
        )

        assert statistics["total"] == 1

    def test_get_usage_totals_by_payment_link(self, token_factory, token):
        token_factory(
            payment_link=token.payment_link,
            access_policy=token.access_policy,
            organization_id=token.organization_id,
            context_id=token.context_id,
            usage_count=3,
        )

        results = list(
            PaymentLinkAccessTokenSelector.get_usage_totals_by_payment_link()
        )

        assert len(results) == 1
        assert results[0]["payment_link_id"] == token.payment_link_id
        assert results[0]["token_count"] == 2
        assert results[0]["total_usage"] == 2

    def test_get_counts_by_status(self, token_factory):
        token_factory()
        token_factory(
            status=PaymentLinkAccessToken.Status.REVOKED,
            is_enabled=False,
            revoked_at=timezone.now(),
        )

        results = {
            row["status"]: row["total"]
            for row in PaymentLinkAccessTokenSelector.get_counts_by_status()
        }

        assert results[PaymentLinkAccessToken.Status.ACTIVE] == 1
        assert results[PaymentLinkAccessToken.Status.REVOKED] == 1

    def test_get_distinct_payment_link_ids(self, token):
        results = list(
            PaymentLinkAccessTokenSelector.get_distinct_payment_link_ids()
        )

        assert results == [token.payment_link_id]

    def test_get_distinct_access_policy_ids(self, token):
        results = list(
            PaymentLinkAccessTokenSelector.get_distinct_access_policy_ids()
        )

        assert results == [token.access_policy_id]

    def test_get_distinct_creator_ids(self, token_factory):
        creator_id = uuid4()
        token_factory(created_by_id=creator_id)
        token_factory(created_by_id=None)

        results = list(
            PaymentLinkAccessTokenSelector.get_distinct_creator_ids()
        )

        assert results == [creator_id]


class TestPaymentLinkAccessTokenSelectorMaintenance:
    def test_get_requiring_expiration(self, token_factory):
        now = timezone.now()
        requiring_expiration = token_factory(
            expires_at=now - timedelta(seconds=1),
        )
        not_yet_expired = token_factory(
            expires_at=now + timedelta(days=1),
        )

        results = PaymentLinkAccessTokenSelector.get_requiring_expiration(
            now=now
        )

        assert requiring_expiration in results
        assert not_yet_expired not in results

    def test_get_requiring_exhaustion_update(self, token_factory):
        requiring_update = token_factory(
            max_uses=3,
            usage_count=3,
        )
        below_limit = token_factory(
            max_uses=3,
            usage_count=2,
        )

        results = (
            PaymentLinkAccessTokenSelector.get_requiring_exhaustion_update()
        )

        assert requiring_update in results
        assert below_limit not in results

    def test_get_requiring_revocation_review(self, token_factory):
        revoked_by_status = token_factory(
            status=PaymentLinkAccessToken.Status.REVOKED,
            is_enabled=False,
            revoked_at=timezone.now(),
        )
        revoked_timestamp = token_factory(
            revoked_at=timezone.now(),
        )
        normal_token = token_factory()

        results = (
            PaymentLinkAccessTokenSelector.get_requiring_revocation_review()
        )

        assert revoked_by_status in results
        assert revoked_timestamp in results
        assert normal_token not in results

    def test_get_ordered_by_expiration_places_nulls_last(self, token_factory):
        no_expiration = token_factory(
            expires_at=None,
            token_prefix=f"none-{uuid4().hex[:8]}",
        )
        later_expiration = token_factory(
            expires_at=timezone.now() + timedelta(days=5),
            token_prefix=f"later-{uuid4().hex[:8]}",
        )
        earlier_expiration = token_factory(
            expires_at=timezone.now() + timedelta(days=1),
            token_prefix=f"earlier-{uuid4().hex[:8]}",
        )

        results = list(
            PaymentLinkAccessTokenSelector.get_ordered_by_expiration()
        )

        assert results.index(earlier_expiration) < results.index(later_expiration)
        assert results.index(later_expiration) < results.index(no_expiration)

    def test_get_ordered_by_usage_descending(self, token_factory):
        low_usage = token_factory(
            usage_count=1,
            token_prefix=f"low-{uuid4().hex[:8]}",
        )
        high_usage = token_factory(
            usage_count=8,
            token_prefix=f"high-{uuid4().hex[:8]}",
        )

        results = list(
            PaymentLinkAccessTokenSelector.get_ordered_by_usage()
        )

        assert results.index(high_usage) < results.index(low_usage)

    def test_get_ordered_by_usage_ascending(self, token_factory):
        low_usage = token_factory(
            usage_count=1,
            token_prefix=f"low-{uuid4().hex[:8]}",
        )
        high_usage = token_factory(
            usage_count=8,
            token_prefix=f"high-{uuid4().hex[:8]}",
        )

        results = list(
            PaymentLinkAccessTokenSelector.get_ordered_by_usage(
                descending=False
            )
        )

        assert results.index(low_usage) < results.index(high_usage)

    def test_get_ordered_by_last_used_descending(self, token_factory):
        older_use = token_factory(
            usage_count=1,
            last_used_at=timezone.now() - timedelta(days=2),
            token_prefix=f"older-{uuid4().hex[:8]}",
        )
        newer_use = token_factory(
            usage_count=1,
            last_used_at=timezone.now() - timedelta(hours=1),
            token_prefix=f"newer-{uuid4().hex[:8]}",
        )
        never_used = token_factory(
            usage_count=0,
            last_used_at=None,
            token_prefix=f"never-{uuid4().hex[:8]}",
        )

        results = list(
            PaymentLinkAccessTokenSelector.get_ordered_by_last_used()
        )

        assert results.index(newer_use) < results.index(older_use)
        assert results.index(older_use) < results.index(never_used)

    def test_get_ordered_by_last_used_ascending(self, token_factory):
        older_use = token_factory(
            usage_count=1,
            last_used_at=timezone.now() - timedelta(days=2),
            token_prefix=f"older-{uuid4().hex[:8]}",
        )
        newer_use = token_factory(
            usage_count=1,
            last_used_at=timezone.now() - timedelta(hours=1),
            token_prefix=f"newer-{uuid4().hex[:8]}",
        )

        results = list(
            PaymentLinkAccessTokenSelector.get_ordered_by_last_used(
                descending=False
            )
        )

        assert results.index(older_use) < results.index(newer_use)