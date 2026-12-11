from __future__ import annotations

import uuid
from datetime import timedelta

import pytest
from django.db import connection
from django.utils import timezone

from core.finance.payment_links.models.access.payment_link_access_policy import (
    PaymentLinkAccessPolicy,
)
from core.finance.payment_links.selectors.access.payment_link_access_policy_selector import (
    PaymentLinkAccessPolicySelector,
)
from core.finance.payment_links.tests.factories.payment_link_access_policy_factory import (
    PaymentLinkAccessPolicyFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentLinkAccessPolicySelector:
    @pytest.fixture
    def policy(self):
        return PaymentLinkAccessPolicyFactory()

    @pytest.fixture
    def organization_id(self):
        return uuid.uuid4()

    @pytest.fixture
    def context_id(self):
        return uuid.uuid4()

    def create_policy(self, **kwargs):
        return PaymentLinkAccessPolicyFactory(**kwargs)

    def ids(self, queryset):
        return set(queryset.values_list("pk", flat=True))

    def test_get_queryset_returns_all_policies(self):
        first = self.create_policy()
        second = self.create_policy()

        queryset = PaymentLinkAccessPolicySelector.get_queryset()

        assert queryset.count() == 2
        assert self.ids(queryset) == {first.pk, second.pk}

    def test_get_queryset_applies_all_supported_filters(self):
        organization_id = uuid.uuid4()
        context_id = uuid.uuid4()

        matching = self.create_policy(
            organization_id=organization_id,
            context_id=context_id,
            status=PaymentLinkAccessPolicy.Status.ACTIVE,
            access_mode=PaymentLinkAccessPolicy.AccessMode.PUBLIC,
            is_enabled=True,
        )
        self.create_policy(
            organization_id=organization_id,
            context_id=context_id,
            status=PaymentLinkAccessPolicy.Status.DISABLED,
            access_mode=PaymentLinkAccessPolicy.AccessMode.PUBLIC,
            is_enabled=False,
        )
        self.create_policy()

        queryset = PaymentLinkAccessPolicySelector.get_queryset(
            organization_id=organization_id,
            context_id=context_id,
            status=PaymentLinkAccessPolicy.Status.ACTIVE,
            access_mode=PaymentLinkAccessPolicy.AccessMode.PUBLIC,
            is_enabled=True,
        )

        assert list(queryset) == [matching]

    def test_get_queryset_can_select_related_payment_link(self):
        policy = self.create_policy()

        queryset = PaymentLinkAccessPolicySelector.get_queryset(
            include_payment_link=True,
        ).filter(pk=policy.pk)

        with self.assert_num_queries(1):
            result = queryset.get()
            assert result.payment_link.pk == policy.payment_link_id

    def test_get_by_id_accepts_uuid_and_string(self, policy):
        assert PaymentLinkAccessPolicySelector.get_by_id(policy.pk) == policy
        assert (
            PaymentLinkAccessPolicySelector.get_by_id(str(policy.pk))
            == policy
        )

    @pytest.mark.parametrize(
        "invalid_id",
        ["", "not-a-uuid", None, 123, object()],
    )
    def test_get_by_id_returns_none_for_invalid_uuid(self, invalid_id):
        assert PaymentLinkAccessPolicySelector.get_by_id(invalid_id) is None

    def test_get_by_id_returns_none_for_unknown_uuid(self):
        assert (
            PaymentLinkAccessPolicySelector.get_by_id(uuid.uuid4())
            is None
        )

    def test_get_by_payment_link_returns_matching_policy(self, policy):
        result = PaymentLinkAccessPolicySelector.get_by_payment_link(
            policy.payment_link_id,
        )

        assert result == policy

    def test_get_by_payment_link_accepts_string_uuid(self, policy):
        result = PaymentLinkAccessPolicySelector.get_by_payment_link(
            str(policy.payment_link_id),
        )

        assert result == policy

    def test_get_by_payment_link_returns_none_for_invalid_id(self):
        assert (
            PaymentLinkAccessPolicySelector.get_by_payment_link("invalid")
            is None
        )

    def test_get_for_payment_links_filters_and_ignores_invalid_ids(self):
        first = self.create_policy()
        second = self.create_policy()
        self.create_policy()

        queryset = PaymentLinkAccessPolicySelector.get_for_payment_links(
            [
                first.payment_link_id,
                str(second.payment_link_id),
                "invalid",
            ],
        )

        assert self.ids(queryset) == {first.pk, second.pk}

    def test_get_for_payment_links_returns_empty_for_no_valid_ids(self):
        self.create_policy()

        queryset = PaymentLinkAccessPolicySelector.get_for_payment_links(
            ["invalid", None],
        )

        assert not queryset.exists()

    def test_get_for_organization_filters_by_organization(self):
        organization_id = uuid.uuid4()
        first = self.create_policy(organization_id=organization_id)
        second = self.create_policy(organization_id=organization_id)
        self.create_policy()

        queryset = PaymentLinkAccessPolicySelector.get_for_organization(
            organization_id,
        )

        assert self.ids(queryset) == {first.pk, second.pk}

    def test_get_for_organization_returns_empty_for_invalid_uuid(self):
        self.create_policy()

        queryset = PaymentLinkAccessPolicySelector.get_for_organization(
            "invalid",
        )

        assert not queryset.exists()

    def test_get_for_context_filters_by_context(self):
        context_id = uuid.uuid4()
        first = self.create_policy(context_id=context_id)
        second = self.create_policy(context_id=context_id)
        self.create_policy(context_id=None)

        queryset = PaymentLinkAccessPolicySelector.get_for_context(
            context_id,
        )

        assert self.ids(queryset) == {first.pk, second.pk}

    def test_get_for_context_returns_empty_for_invalid_uuid(self):
        self.create_policy(context_id=uuid.uuid4())

        queryset = PaymentLinkAccessPolicySelector.get_for_context(
            "invalid",
        )

        assert not queryset.exists()

    def test_get_for_organization_and_context_matches_both_scopes(self):
        organization_id = uuid.uuid4()
        context_id = uuid.uuid4()

        matching = self.create_policy(
            organization_id=organization_id,
            context_id=context_id,
        )
        self.create_policy(
            organization_id=organization_id,
            context_id=uuid.uuid4(),
        )
        self.create_policy(
            organization_id=uuid.uuid4(),
            context_id=context_id,
        )

        queryset = (
            PaymentLinkAccessPolicySelector
            .get_for_organization_and_context(
                organization_id,
                context_id,
            )
        )

        assert list(queryset) == [matching]

    def test_get_for_organization_and_context_supports_null_context(self):
        organization_id = uuid.uuid4()

        matching = self.create_policy(
            organization_id=organization_id,
            context_id=None,
        )
        self.create_policy(
            organization_id=organization_id,
            context_id=uuid.uuid4(),
        )

        queryset = (
            PaymentLinkAccessPolicySelector
            .get_for_organization_and_context(
                organization_id,
                None,
            )
        )

        assert list(queryset) == [matching]

    def test_get_for_organization_and_context_rejects_invalid_ids(self):
        self.create_policy()

        invalid_organization = (
            PaymentLinkAccessPolicySelector
            .get_for_organization_and_context("invalid", None)
        )
        invalid_context = (
            PaymentLinkAccessPolicySelector
            .get_for_organization_and_context(
                uuid.uuid4(),
                "invalid",
            )
        )

        assert not invalid_organization.exists()
        assert not invalid_context.exists()

    def test_get_active_returns_enabled_active_policies_in_date_window(self):
        now = timezone.now()

        active = self.create_policy(
            status=PaymentLinkAccessPolicy.Status.ACTIVE,
            is_enabled=True,
            starts_at=now - timedelta(hours=1),
            expires_at=now + timedelta(hours=1),
        )
        self.create_policy(
            status=PaymentLinkAccessPolicy.Status.DISABLED,
            is_enabled=True,
        )
        self.create_policy(
            status=PaymentLinkAccessPolicy.Status.ACTIVE,
            is_enabled=False,
        )
        self.create_policy(
            status=PaymentLinkAccessPolicy.Status.ACTIVE,
            is_enabled=True,
            starts_at=now + timedelta(hours=1),
        )
        self.create_policy(
            status=PaymentLinkAccessPolicy.Status.ACTIVE,
            is_enabled=True,
            expires_at=now - timedelta(seconds=1),
        )

        queryset = PaymentLinkAccessPolicySelector.get_active(at=now)

        assert list(queryset) == [active]

    def test_get_active_accepts_organization_and_context_scope(self):
        organization_id = uuid.uuid4()
        context_id = uuid.uuid4()

        matching = self.create_policy(
            organization_id=organization_id,
            context_id=context_id,
            status=PaymentLinkAccessPolicy.Status.ACTIVE,
            is_enabled=True,
        )
        self.create_policy(
            organization_id=organization_id,
            context_id=uuid.uuid4(),
            status=PaymentLinkAccessPolicy.Status.ACTIVE,
            is_enabled=True,
        )

        queryset = PaymentLinkAccessPolicySelector.get_active(
            organization_id=organization_id,
            context_id=context_id,
        )

        assert list(queryset) == [matching]

    def test_get_effective_returns_policies_currently_in_effect(self):
        now = timezone.now()

        active = self.create_policy(
            status=PaymentLinkAccessPolicy.Status.ACTIVE,
            is_enabled=True,
            starts_at=now - timedelta(minutes=5),
            expires_at=now + timedelta(minutes=5),
        )
        self.create_policy(
            status=PaymentLinkAccessPolicy.Status.SCHEDULED,
            is_enabled=True,
        )
        self.create_policy(
            status=PaymentLinkAccessPolicy.Status.ACTIVE,
            is_enabled=False,
        )
        self.create_policy(
            status=PaymentLinkAccessPolicy.Status.ACTIVE,
            is_enabled=True,
            expires_at=now - timedelta(minutes=1),
        )

        queryset = PaymentLinkAccessPolicySelector.get_effective(at=now)

        assert list(queryset) == [active]

    def test_get_inactive_returns_disabled_flag_policies(self):
        inactive = self.create_policy(is_enabled=False)
        self.create_policy(is_enabled=True)

        queryset = PaymentLinkAccessPolicySelector.get_inactive()

        assert list(queryset) == [inactive]

    def test_get_disabled_filters_by_disabled_status(self):
        disabled = self.create_policy(
            status=PaymentLinkAccessPolicy.Status.DISABLED,
        )
        self.create_policy(status=PaymentLinkAccessPolicy.Status.ACTIVE)

        queryset = PaymentLinkAccessPolicySelector.get_disabled()

        assert list(queryset) == [disabled]

    def test_get_scheduled_returns_scheduled_and_future_active_policies(self):
        now = timezone.now()

        scheduled = self.create_policy(
            status=PaymentLinkAccessPolicy.Status.SCHEDULED,
        )
        future_active = self.create_policy(
            status=PaymentLinkAccessPolicy.Status.ACTIVE,
            starts_at=now + timedelta(hours=1),
        )
        self.create_policy(
            status=PaymentLinkAccessPolicy.Status.ACTIVE,
            starts_at=now - timedelta(hours=1),
        )

        queryset = PaymentLinkAccessPolicySelector.get_scheduled(at=now)

        assert self.ids(queryset) == {scheduled.pk, future_active.pk}

    def test_get_expired_returns_expired_status_or_elapsed_expiration(self):
        now = timezone.now()

        status_expired = self.create_policy(
            status=PaymentLinkAccessPolicy.Status.EXPIRED,
        )
        date_expired = self.create_policy(
            status=PaymentLinkAccessPolicy.Status.ACTIVE,
            expires_at=now - timedelta(seconds=1),
        )
        self.create_policy(
            status=PaymentLinkAccessPolicy.Status.ACTIVE,
            expires_at=now + timedelta(hours=1),
        )

        queryset = PaymentLinkAccessPolicySelector.get_expired(at=now)

        assert self.ids(queryset) == {status_expired.pk, date_expired.pk}

    def test_get_expiring_returns_expiration_within_requested_window(self):
        now = timezone.now()

        first = self.create_policy(
            expires_at=now + timedelta(minutes=10),
        )
        second = self.create_policy(
            expires_at=now + timedelta(minutes=30),
        )
        self.create_policy(
            expires_at=now - timedelta(minutes=1),
        )
        self.create_policy(
            expires_at=now + timedelta(hours=2),
        )

        queryset = PaymentLinkAccessPolicySelector.get_expiring(
            at=now,
            within=now + timedelta(hours=1),
        )

        assert self.ids(queryset) == {first.pk, second.pk}

    def test_get_expiring_returns_empty_when_window_is_not_in_future(self):
        now = timezone.now()
        self.create_policy(expires_at=now)

        queryset = PaymentLinkAccessPolicySelector.get_expiring(
            at=now,
            within=now,
        )

        assert not queryset.exists()

    @pytest.mark.parametrize(
        ("access_mode", "selector_method"),
        [
            (
                PaymentLinkAccessPolicy.AccessMode.PUBLIC,
                "get_public",
            ),
            (
                PaymentLinkAccessPolicy.AccessMode.TOKEN,
                "get_token_protected",
            ),
            (
                PaymentLinkAccessPolicy.AccessMode.PASSWORD,
                "get_password_protected",
            ),
            (
                PaymentLinkAccessPolicy.AccessMode.AUTHENTICATED,
                "get_authenticated",
            ),
            (
                PaymentLinkAccessPolicy.AccessMode.RESTRICTED,
                "get_restricted",
            ),
        ],
    )
    def test_access_mode_shortcuts_return_only_matching_policies(
        self,
        access_mode,
        selector_method,
    ):
        matching = self.create_policy(access_mode=access_mode)
        self.create_policy(
            access_mode=PaymentLinkAccessPolicy.AccessMode.PUBLIC
            if access_mode != PaymentLinkAccessPolicy.AccessMode.PUBLIC
            else PaymentLinkAccessPolicy.AccessMode.TOKEN,
        )

        queryset = getattr(
            PaymentLinkAccessPolicySelector,
            selector_method,
        )()

        assert list(queryset) == [matching]

    def test_get_by_access_mode_rejects_unknown_mode(self):
        self.create_policy()

        queryset = PaymentLinkAccessPolicySelector.get_by_access_mode(
            "unsupported",
        )

        assert not queryset.exists()

    def test_get_by_access_mode_applies_tenant_scope(self):
        organization_id = uuid.uuid4()
        matching = self.create_policy(
            organization_id=organization_id,
            access_mode=PaymentLinkAccessPolicy.AccessMode.PUBLIC,
        )
        self.create_policy(
            access_mode=PaymentLinkAccessPolicy.AccessMode.PUBLIC,
        )

        queryset = PaymentLinkAccessPolicySelector.get_by_access_mode(
            PaymentLinkAccessPolicy.AccessMode.PUBLIC,
            organization_id=organization_id,
        )

        assert list(queryset) == [matching]

    def test_get_requiring_authentication_includes_flag_and_mode(self):
        flagged = self.create_policy(require_authentication=True)
        mode_based = self.create_policy(
            access_mode=PaymentLinkAccessPolicy.AccessMode.AUTHENTICATED,
        )
        self.create_policy()

        queryset = (
            PaymentLinkAccessPolicySelector.get_requiring_authentication()
        )

        assert self.ids(queryset) == {flagged.pk, mode_based.pk}

    def test_get_requiring_password_includes_flag_and_mode(self):
        flagged = self.create_policy(password_required=True)
        mode_based = self.create_policy(
            access_mode=PaymentLinkAccessPolicy.AccessMode.PASSWORD,
            password_required=True,
            password_hash="hashed-value",
        )
        self.create_policy()

        queryset = PaymentLinkAccessPolicySelector.get_requiring_password()

        assert self.ids(queryset) == {flagged.pk, mode_based.pk}

    def test_get_requiring_token_includes_flag_and_mode(self):
        flagged = self.create_policy(token_required=True)
        mode_based = self.create_policy(
            access_mode=PaymentLinkAccessPolicy.AccessMode.TOKEN,
            token_required=True,
        )
        self.create_policy()

        queryset = PaymentLinkAccessPolicySelector.get_requiring_token()

        assert self.ids(queryset) == {flagged.pk, mode_based.pk}

    def test_get_domain_restricted_requires_enabled_nonempty_list(self):
        restricted = self.create_policy(
            restrict_domains=True,
            allowed_domains=["example.com"],
        )
        self.create_policy(
            restrict_domains=False,
            allowed_domains=["example.org"],
        )
        self.create_policy(
            restrict_domains=True,
            allowed_domains=[],
        )

        queryset = PaymentLinkAccessPolicySelector.get_domain_restricted()

        assert list(queryset) == [restricted]

    def test_get_ip_restricted_requires_enabled_nonempty_list(self):
        restricted = self.create_policy(
            restrict_ip_addresses=True,
            allowed_ip_addresses=["192.0.2.0/24"],
        )
        self.create_policy(
            restrict_ip_addresses=False,
            allowed_ip_addresses=["192.0.2.1"],
        )
        self.create_policy(
            restrict_ip_addresses=True,
            allowed_ip_addresses=[],
        )

        queryset = PaymentLinkAccessPolicySelector.get_ip_restricted()

        assert list(queryset) == [restricted]

    def test_get_rate_limited_returns_enabled_rate_limiting(self):
        enabled = self.create_policy(enable_rate_limiting=True)
        self.create_policy(enable_rate_limiting=False)

        queryset = PaymentLinkAccessPolicySelector.get_rate_limited()

        assert list(queryset) == [enabled]

    def test_get_with_suspicious_access_detection_filters_flag(self):
        enabled = self.create_policy(
            enable_suspicious_access_detection=True,
        )
        self.create_policy(enable_suspicious_access_detection=False)

        queryset = (
            PaymentLinkAccessPolicySelector
            .get_with_suspicious_access_detection()
        )

        assert list(queryset) == [enabled]

    def test_get_blocking_suspicious_access_filters_flag(self):
        blocking = self.create_policy(block_suspicious_access=True)
        self.create_policy(block_suspicious_access=False)

        queryset = (
            PaymentLinkAccessPolicySelector.get_blocking_suspicious_access()
        )

        assert list(queryset) == [blocking]

    def test_get_with_multiple_tokens_filters_flag(self):
        multiple = self.create_policy(allow_multiple_tokens=True)
        self.create_policy(allow_multiple_tokens=False)

        queryset = PaymentLinkAccessPolicySelector.get_with_multiple_tokens()

        assert list(queryset) == [multiple]

    def test_get_with_token_expiration_required_filters_flag(self):
        required = self.create_policy(token_expiration_required=True)
        self.create_policy(token_expiration_required=False)

        queryset = (
            PaymentLinkAccessPolicySelector
            .get_with_token_expiration_required()
        )

        assert list(queryset) == [required]

    def test_get_with_token_limit_excludes_unlimited_policies(self):
        limited = self.create_policy(max_active_tokens=10)
        self.create_policy(max_active_tokens=None)

        queryset = PaymentLinkAccessPolicySelector.get_with_token_limit()

        assert list(queryset) == [limited]

    def test_get_without_token_limit_returns_unlimited_policies(self):
        unlimited = self.create_policy(max_active_tokens=None)
        self.create_policy(max_active_tokens=10)

        queryset = (
            PaymentLinkAccessPolicySelector.get_without_token_limit()
        )

        assert list(queryset) == [unlimited]

    def test_get_allowing_embedded_access_filters_flag(self):
        allowed = self.create_policy(allow_embedded_access=True)
        self.create_policy(allow_embedded_access=False)

        queryset = (
            PaymentLinkAccessPolicySelector.get_allowing_embedded_access()
        )

        assert list(queryset) == [allowed]

    def test_get_allowing_api_access_filters_flag(self):
        allowed = self.create_policy(allow_api_access=True)
        self.create_policy(allow_api_access=False)

        queryset = PaymentLinkAccessPolicySelector.get_allowing_api_access()

        assert list(queryset) == [allowed]

    def test_get_allowing_public_access_filters_flag(self):
        allowed = self.create_policy(allow_public_access=True)
        self.create_policy(allow_public_access=False)

        queryset = (
            PaymentLinkAccessPolicySelector.get_allowing_public_access()
        )

        assert list(queryset) == [allowed]

    @pytest.mark.parametrize(
        "field",
        [
            "created_at",
            "updated_at",
            "starts_at",
            "expires_at",
            "last_activated_at",
        ],
    )
    def test_get_for_date_range_supports_allowed_fields(self, field):
        start = timezone.now() - timedelta(days=1)
        end = timezone.now() + timedelta(days=1)

        policy = self.create_policy(
            starts_at=start,
            expires_at=end,
            last_activated_at=start,
        )

        queryset = PaymentLinkAccessPolicySelector.get_for_date_range(
            start,
            end,
            field=field,
        )

        assert policy in queryset

    def test_get_for_date_range_rejects_unsupported_field(self):
        self.create_policy()

        queryset = PaymentLinkAccessPolicySelector.get_for_date_range(
            timezone.now() - timedelta(days=1),
            timezone.now() + timedelta(days=1),
            field="password_hash",
        )

        assert not queryset.exists()

    def test_get_for_date_range_rejects_reversed_dates(self):
        self.create_policy()

        queryset = PaymentLinkAccessPolicySelector.get_for_date_range(
            timezone.now(),
            timezone.now() - timedelta(days=1),
        )

        assert not queryset.exists()

    def test_get_recent_returns_limited_newest_records(self):
        first = self.create_policy()
        second = self.create_policy()
        third = self.create_policy()

        queryset = PaymentLinkAccessPolicySelector.get_recent(limit=2)

        assert list(queryset) == [third, second]
        assert first not in queryset

    @pytest.mark.parametrize("limit", [0, -1])
    def test_get_recent_returns_empty_for_nonpositive_limit(self, limit):
        self.create_policy()

        queryset = PaymentLinkAccessPolicySelector.get_recent(limit=limit)

        assert not queryset.exists()

    def test_search_matches_name_description_and_internal_notes(self):
        name_match = self.create_policy(name="Restricted checkout")
        description_match = self.create_policy(
            description="Special restricted access",
        )
        notes_match = self.create_policy(
            internal_notes="Review restricted requests",
        )
        self.create_policy(name="Ordinary policy")

        queryset = PaymentLinkAccessPolicySelector.search("restricted")

        assert self.ids(queryset) == {
            name_match.pk,
            description_match.pk,
            notes_match.pk,
        }

    def test_search_is_case_insensitive_and_strips_query(self):
        policy = self.create_policy(name="VIP Payment Access")

        queryset = PaymentLinkAccessPolicySelector.search("  vip  ")

        assert list(queryset) == [policy]

    @pytest.mark.parametrize("query", ["", "   ", None, 123])
    def test_search_returns_empty_for_invalid_query(self, query):
        self.create_policy(name="Existing policy")

        queryset = PaymentLinkAccessPolicySelector.search(query)

        assert not queryset.exists()

    def test_search_applies_additional_filters(self):
        organization_id = uuid.uuid4()
        matching = self.create_policy(
            organization_id=organization_id,
            name="Special access",
            status=PaymentLinkAccessPolicy.Status.ACTIVE,
        )
        self.create_policy(
            name="Special access",
            status=PaymentLinkAccessPolicy.Status.DISABLED,
        )

        queryset = PaymentLinkAccessPolicySelector.search(
            "special",
            organization_id=organization_id,
            status=PaymentLinkAccessPolicy.Status.ACTIVE,
        )

        assert list(queryset) == [matching]

    def test_get_with_password_hash_excludes_empty_hashes(self):
        hashed = self.create_policy(password_hash="encoded-password")
        self.create_policy(password_hash="")

        queryset = PaymentLinkAccessPolicySelector.get_with_password_hash()

        assert list(queryset) == [hashed]

    def test_get_without_password_hash_returns_empty_hashes(self):
        empty = self.create_policy(password_hash="")
        self.create_policy(password_hash="encoded-password")

        queryset = (
            PaymentLinkAccessPolicySelector.get_without_password_hash()
        )

        assert list(queryset) == [empty]

    def test_password_hash_selectors_apply_tenant_scope(self):
        organization_id = uuid.uuid4()
        matching = self.create_policy(
            organization_id=organization_id,
            password_hash="encoded",
        )
        self.create_policy(password_hash="encoded")

        queryset = (
            PaymentLinkAccessPolicySelector.get_with_password_hash(
                organization_id=organization_id,
            )
        )

        assert list(queryset) == [matching]

    def test_get_with_metadata_excludes_empty_metadata(self):
        populated = self.create_policy(metadata={"source": "checkout"})
        self.create_policy(metadata={})

        queryset = PaymentLinkAccessPolicySelector.get_with_metadata()

        assert list(queryset) == [populated]

    def test_count_for_organization_returns_number_of_policies(self):
        organization_id = uuid.uuid4()
        self.create_policy(organization_id=organization_id)
        self.create_policy(organization_id=organization_id)
        self.create_policy()

        assert (
            PaymentLinkAccessPolicySelector.count_for_organization(
                organization_id,
            )
            == 2
        )

    def test_count_for_organization_returns_zero_for_invalid_uuid(self):
        self.create_policy()

        assert (
            PaymentLinkAccessPolicySelector.count_for_organization("invalid")
            == 0
        )

    def test_count_for_context_returns_number_of_policies(self):
        context_id = uuid.uuid4()
        self.create_policy(context_id=context_id)
        self.create_policy(context_id=context_id)
        self.create_policy(context_id=uuid.uuid4())

        assert (
            PaymentLinkAccessPolicySelector.count_for_context(context_id)
            == 2
        )

    def test_count_for_context_returns_zero_for_invalid_uuid(self):
        self.create_policy(context_id=uuid.uuid4())

        assert (
            PaymentLinkAccessPolicySelector.count_for_context("invalid")
            == 0
        )

    def test_count_by_status_returns_every_status(self):
        self.create_policy(status=PaymentLinkAccessPolicy.Status.ACTIVE)
        self.create_policy(status=PaymentLinkAccessPolicy.Status.ACTIVE)
        self.create_policy(status=PaymentLinkAccessPolicy.Status.DISABLED)

        counts = PaymentLinkAccessPolicySelector.count_by_status()

        assert counts == {
            PaymentLinkAccessPolicy.Status.ACTIVE: 2,
            PaymentLinkAccessPolicy.Status.DISABLED: 1,
            PaymentLinkAccessPolicy.Status.SCHEDULED: 0,
            PaymentLinkAccessPolicy.Status.EXPIRED: 0,
        }

    def test_count_by_status_applies_organization_scope(self):
        organization_id = uuid.uuid4()
        self.create_policy(
            organization_id=organization_id,
            status=PaymentLinkAccessPolicy.Status.ACTIVE,
        )
        self.create_policy(
            status=PaymentLinkAccessPolicy.Status.DISABLED,
        )

        counts = PaymentLinkAccessPolicySelector.count_by_status(
            organization_id=organization_id,
        )

        assert counts[PaymentLinkAccessPolicy.Status.ACTIVE] == 1
        assert counts[PaymentLinkAccessPolicy.Status.DISABLED] == 0

    def test_count_by_access_mode_returns_every_mode(self):
        self.create_policy(
            access_mode=PaymentLinkAccessPolicy.AccessMode.PUBLIC,
        )
        self.create_policy(
            access_mode=PaymentLinkAccessPolicy.AccessMode.TOKEN,
            token_required=True,
        )

        counts = (
            PaymentLinkAccessPolicySelector.count_by_access_mode()
        )

        assert counts == {
            PaymentLinkAccessPolicy.AccessMode.PUBLIC: 1,
            PaymentLinkAccessPolicy.AccessMode.TOKEN: 1,
            PaymentLinkAccessPolicy.AccessMode.PASSWORD: 0,
            PaymentLinkAccessPolicy.AccessMode.AUTHENTICATED: 0,
            PaymentLinkAccessPolicy.AccessMode.RESTRICTED: 0,
        }

    def test_count_by_access_mode_applies_context_scope(self):
        context_id = uuid.uuid4()
        self.create_policy(
            context_id=context_id,
            access_mode=PaymentLinkAccessPolicy.AccessMode.PUBLIC,
        )
        self.create_policy(
            access_mode=PaymentLinkAccessPolicy.AccessMode.TOKEN,
            token_required=True,
        )

        counts = (
            PaymentLinkAccessPolicySelector.count_by_access_mode(
                context_id=context_id,
            )
        )

        assert counts[PaymentLinkAccessPolicy.AccessMode.PUBLIC] == 1
        assert counts[PaymentLinkAccessPolicy.AccessMode.TOKEN] == 0

    def test_get_distinct_organization_ids_returns_unique_values(self):
        first_organization = uuid.uuid4()
        second_organization = uuid.uuid4()

        self.create_policy(organization_id=first_organization)
        self.create_policy(organization_id=first_organization)
        self.create_policy(organization_id=second_organization)

        organization_ids = set(
            PaymentLinkAccessPolicySelector
            .get_distinct_organization_ids()
        )

        assert organization_ids == {
            first_organization,
            second_organization,
        }

    def test_get_distinct_context_ids_excludes_null_and_duplicates(self):
        first_context = uuid.uuid4()
        second_context = uuid.uuid4()

        self.create_policy(context_id=first_context)
        self.create_policy(context_id=first_context)
        self.create_policy(context_id=second_context)
        self.create_policy(context_id=None)

        context_ids = set(
            PaymentLinkAccessPolicySelector.get_distinct_context_ids()
        )

        assert context_ids == {first_context, second_context}

    def test_get_needing_activation_returns_due_enabled_policies(self):
        now = timezone.now()

        scheduled = self.create_policy(
            status=PaymentLinkAccessPolicy.Status.SCHEDULED,
            is_enabled=True,
            starts_at=now - timedelta(minutes=1),
        )
        active_due = self.create_policy(
            status=PaymentLinkAccessPolicy.Status.ACTIVE,
            is_enabled=True,
            starts_at=now - timedelta(minutes=1),
        )
        self.create_policy(
            status=PaymentLinkAccessPolicy.Status.SCHEDULED,
            is_enabled=False,
            starts_at=now - timedelta(minutes=1),
        )
        self.create_policy(
            status=PaymentLinkAccessPolicy.Status.SCHEDULED,
            is_enabled=True,
            starts_at=now + timedelta(minutes=1),
        )

        queryset = PaymentLinkAccessPolicySelector.get_needing_activation(
            at=now,
        )

        assert self.ids(queryset) == {scheduled.pk, active_due.pk}

    def test_get_needing_expiration_returns_elapsed_nonexpired_policies(self):
        now = timezone.now()

        elapsed = self.create_policy(
            status=PaymentLinkAccessPolicy.Status.ACTIVE,
            expires_at=now - timedelta(seconds=1),
        )
        self.create_policy(
            status=PaymentLinkAccessPolicy.Status.EXPIRED,
            expires_at=now - timedelta(seconds=1),
        )
        self.create_policy(
            status=PaymentLinkAccessPolicy.Status.ACTIVE,
            expires_at=now + timedelta(hours=1),
        )

        queryset = PaymentLinkAccessPolicySelector.get_needing_expiration(
            at=now,
        )

        assert list(queryset) == [elapsed]

    def test_get_needing_activation_or_expiration_returns_due_policies(self):
        now = timezone.now()

        scheduled = self.create_policy(
            status=PaymentLinkAccessPolicy.Status.SCHEDULED,
            is_enabled=True,
            starts_at=now - timedelta(minutes=1),
        )
        expired_by_date = self.create_policy(
            status=PaymentLinkAccessPolicy.Status.ACTIVE,
            expires_at=now - timedelta(minutes=1),
        )
        self.create_policy(
            status=PaymentLinkAccessPolicy.Status.EXPIRED,
            expires_at=now - timedelta(minutes=1),
        )
        self.create_policy(
            status=PaymentLinkAccessPolicy.Status.SCHEDULED,
            is_enabled=False,
            starts_at=now - timedelta(minutes=1),
        )

        queryset = (
            PaymentLinkAccessPolicySelector
            .get_needing_activation_or_expiration(at=now)
        )

        assert self.ids(queryset) == {scheduled.pk, expired_by_date.pk}

    def test_get_with_payment_link_selects_related_payment_link(self):
        policy = self.create_policy()

        queryset = (
            PaymentLinkAccessPolicySelector.get_with_payment_link()
            .filter(pk=policy.pk)
        )

        with self.assert_num_queries(1):
            result = queryset.get()
            assert result.payment_link.pk == policy.payment_link_id

    def test_get_for_payment_link_slug_matches_related_link_slug(self):
        policy = self.create_policy()
        slug = policy.payment_link.slug
        self.create_policy()

        queryset = (
            PaymentLinkAccessPolicySelector.get_for_payment_link_slug(slug)
        )

        assert list(queryset) == [policy]

    def test_get_for_payment_link_slug_strips_whitespace(self):
        policy = self.create_policy()

        queryset = (
            PaymentLinkAccessPolicySelector.get_for_payment_link_slug(
                f"  {policy.payment_link.slug}  ",
            )
        )

        assert list(queryset) == [policy]

    @pytest.mark.parametrize("slug", ["", "   ", None, 123])
    def test_get_for_payment_link_slug_returns_empty_for_invalid_slug(
        self,
        slug,
    ):
        self.create_policy()

        queryset = (
            PaymentLinkAccessPolicySelector.get_for_payment_link_slug(slug)
        )

        assert not queryset.exists()

    def test_get_for_payment_link_slug_applies_organization_scope(self):
        organization_id = uuid.uuid4()
        matching = self.create_policy(organization_id=organization_id)
        other = self.create_policy()

        queryset = (
            PaymentLinkAccessPolicySelector.get_for_payment_link_slug(
                matching.payment_link.slug,
                organization_id=other.organization_id,
            )
        )

        assert not queryset.exists()

    def test_get_for_payment_link_public_id_returns_matching_policy(self):
        policy = self.create_policy()

        result = (
            PaymentLinkAccessPolicySelector
            .get_for_payment_link_public_id(
                policy.payment_link.public_id,
            )
        )

        assert result == policy

    def test_get_for_payment_link_public_id_accepts_string_uuid(self):
        policy = self.create_policy()

        result = (
            PaymentLinkAccessPolicySelector
            .get_for_payment_link_public_id(
                str(policy.payment_link.public_id),
            )
        )

        assert result == policy

    def test_get_for_payment_link_public_id_returns_none_for_invalid_id(self):
        self.create_policy()

        result = (
            PaymentLinkAccessPolicySelector
            .get_for_payment_link_public_id("invalid")
        )

        assert result is None

    def test_get_for_payment_link_public_id_applies_organization_scope(self):
        policy = self.create_policy()

        result = (
            PaymentLinkAccessPolicySelector
            .get_for_payment_link_public_id(
                policy.payment_link.public_id,
                organization_id=uuid.uuid4(),
            )
        )

        assert result is None

    @pytest.mark.parametrize(
        ("requirement", "factory_kwargs"),
        [
            (
                "password",
                {"password_required": True},
            ),
            (
                "token",
                {"token_required": True},
            ),
            (
                "authentication",
                {"require_authentication": True},
            ),
            (
                "domains",
                {
                    "restrict_domains": True,
                    "allowed_domains": ["example.com"],
                },
            ),
            (
                "ip_addresses",
                {
                    "restrict_ip_addresses": True,
                    "allowed_ip_addresses": ["192.0.2.0/24"],
                },
            ),
        ],
    )
    def test_get_with_policy_requirements_matches_each_requirement(
        self,
        requirement,
        factory_kwargs,
    ):
        matching = self.create_policy(**factory_kwargs)
        self.create_policy()

        queryset = (
            PaymentLinkAccessPolicySelector.get_with_policy_requirements(
                **{requirement: True},
            )
        )

        assert list(queryset) == [matching]

    def test_get_with_policy_requirements_combines_requirements_with_or(self):
        password_policy = self.create_policy(password_required=True)
        domain_policy = self.create_policy(
            restrict_domains=True,
            allowed_domains=["example.com"],
        )
        self.create_policy()

        queryset = (
            PaymentLinkAccessPolicySelector.get_with_policy_requirements(
                password=True,
                domains=True,
            )
        )

        assert self.ids(queryset) == {
            password_policy.pk,
            domain_policy.pk,
        }

    def test_get_with_policy_requirements_returns_empty_when_no_flags(self):
        self.create_policy()

        queryset = (
            PaymentLinkAccessPolicySelector.get_with_policy_requirements()
        )

        assert not queryset.exists()

    def test_get_with_policy_requirements_applies_tenant_scope(self):
        organization_id = uuid.uuid4()
        matching = self.create_policy(
            organization_id=organization_id,
            password_required=True,
        )
        self.create_policy(password_required=True)

        queryset = (
            PaymentLinkAccessPolicySelector.get_with_policy_requirements(
                password=True,
                organization_id=organization_id,
            )
        )

        assert list(queryset) == [matching]

    def test_get_ordered_by_expiration_places_earliest_first_and_null_last(self):
        now = timezone.now()

        later = self.create_policy(
            expires_at=now + timedelta(days=2),
        )
        earlier = self.create_policy(
            expires_at=now + timedelta(days=1),
        )
        without_expiration = self.create_policy(expires_at=None)

        queryset = (
            PaymentLinkAccessPolicySelector.get_ordered_by_expiration()
        )

        assert list(queryset) == [
            earlier,
            later,
            without_expiration,
        ]

    def test_get_ordered_by_activation_places_earliest_first_and_null_last(self):
        now = timezone.now()

        later = self.create_policy(
            starts_at=now + timedelta(days=2),
        )
        earlier = self.create_policy(
            starts_at=now + timedelta(days=1),
        )
        without_start = self.create_policy(starts_at=None)

        queryset = (
            PaymentLinkAccessPolicySelector.get_ordered_by_activation()
        )

        assert list(queryset) == [
            earlier,
            later,
            without_start,
        ]

    def test_selector_methods_apply_organization_and_context_scope(self):
        organization_id = uuid.uuid4()
        context_id = uuid.uuid4()

        matching = self.create_policy(
            organization_id=organization_id,
            context_id=context_id,
            allow_api_access=True,
            allow_embedded_access=True,
            enable_rate_limiting=True,
            enable_suspicious_access_detection=True,
            block_suspicious_access=True,
            allow_multiple_tokens=True,
            token_expiration_required=True,
            max_active_tokens=5,
        )
        self.create_policy(
            organization_id=organization_id,
            context_id=uuid.uuid4(),
            allow_api_access=True,
            allow_embedded_access=True,
            enable_rate_limiting=True,
            enable_suspicious_access_detection=True,
            block_suspicious_access=True,
            allow_multiple_tokens=True,
            token_expiration_required=True,
            max_active_tokens=5,
        )

        scoped_calls = [
            PaymentLinkAccessPolicySelector.get_rate_limited,
            PaymentLinkAccessPolicySelector.get_with_suspicious_access_detection,
            PaymentLinkAccessPolicySelector.get_blocking_suspicious_access,
            PaymentLinkAccessPolicySelector.get_with_multiple_tokens,
            PaymentLinkAccessPolicySelector.get_with_token_expiration_required,
            PaymentLinkAccessPolicySelector.get_with_token_limit,
            PaymentLinkAccessPolicySelector.get_allowing_api_access,
            PaymentLinkAccessPolicySelector.get_allowing_embedded_access,
        ]

        for selector_method in scoped_calls:
            queryset = selector_method(
                organization_id=organization_id,
                context_id=context_id,
            )
            assert list(queryset) == [matching]

    def test_invalid_scope_does_not_match_unrelated_records(self):
        self.create_policy()

        assert not PaymentLinkAccessPolicySelector.get_for_organization(
            "not-a-uuid",
        ).exists()
        assert not PaymentLinkAccessPolicySelector.get_for_context(
            "not-a-uuid",
        ).exists()

    def test_queryset_methods_return_querysets(self, policy):
        queryset_methods = [
            PaymentLinkAccessPolicySelector.get_queryset,
            PaymentLinkAccessPolicySelector.get_for_organization,
            PaymentLinkAccessPolicySelector.get_for_context,
            PaymentLinkAccessPolicySelector.get_active,
            PaymentLinkAccessPolicySelector.get_effective,
            PaymentLinkAccessPolicySelector.get_inactive,
            PaymentLinkAccessPolicySelector.get_disabled,
            PaymentLinkAccessPolicySelector.get_scheduled,
            PaymentLinkAccessPolicySelector.get_expired,
            PaymentLinkAccessPolicySelector.get_public,
            PaymentLinkAccessPolicySelector.get_rate_limited,
            PaymentLinkAccessPolicySelector.get_with_payment_link,
            PaymentLinkAccessPolicySelector.get_ordered_by_expiration,
            PaymentLinkAccessPolicySelector.get_ordered_by_activation,
        ]

        for selector_method in queryset_methods:
            queryset = selector_method()
            assert hasattr(queryset, "filter")
            assert hasattr(queryset, "count")

    def test_get_by_id_uses_select_related_by_default(self, policy):
        queryset = PaymentLinkAccessPolicySelector.get_by_id(policy.pk)

        assert queryset is not None
        assert "payment_link" in queryset._state.fields_cache

    def test_get_by_id_can_skip_related_payment_link(self, policy):
        queryset = PaymentLinkAccessPolicySelector.get_by_id(
            policy.pk,
            include_payment_link=False,
        )

        assert queryset is not None
        assert "payment_link" not in queryset._state.fields_cache

    def test_get_by_payment_link_can_select_related_payment_link(self, policy):
        result = PaymentLinkAccessPolicySelector.get_by_payment_link(
            policy.payment_link_id,
            include_payment_link=True,
        )

        assert result is not None
        assert "payment_link" in result._state.fields_cache

    def test_get_for_payment_links_can_select_related_payment_link(self, policy):
        queryset = PaymentLinkAccessPolicySelector.get_for_payment_links(
            [policy.payment_link_id],
            include_payment_link=True,
        )

        result = queryset.get()

        assert "payment_link" in result._state.fields_cache

    def test_get_queryset_does_not_duplicate_policy_rows(self):
        policy = self.create_policy()

        queryset = PaymentLinkAccessPolicySelector.get_queryset(
            include_payment_link=True,
        )

        assert queryset.count() == 1
        assert queryset.first().pk == policy.pk

    class assert_num_queries:
        def __init__(self, test_case, expected):
            self.test_case = test_case
            self.expected = expected

        def __enter__(self):
            self.context = self.test_case._query_assertion(self.expected)
            return self.context.__enter__()

        def __exit__(self, exc_type, exc_value, traceback):
            return self.context.__exit__(
                exc_type,
                exc_value,
                traceback,
            )

    @staticmethod
    def _query_assertion(expected):
        from django.test.utils import CaptureQueriesContext

        class QueryAssertion:
            def __enter__(self):
                self.context = CaptureQueriesContext(connection)
                self.context.__enter__()
                return self.context

            def __exit__(self, exc_type, exc_value, traceback):
                self.context.__exit__(exc_type, exc_value, traceback)
                assert len(self.context) == expected

        return QueryAssertion()