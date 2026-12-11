from __future__ import annotations

from datetime import timedelta
from uuid import uuid4

import pytest
from django.db.models import QuerySet
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from django.db import connection

from core.finance.payment_links.models.integrations.payment_link_integration import (
    PaymentLinkIntegration,
)
from core.finance.payment_links.selectors.integrations.payment_link_integration_selector import (
    get_active_payment_link_integrations,
    get_enabled_payment_link_integrations,
    get_expired_payment_link_integrations,
    get_expiring_payment_link_integrations,
    get_failed_payment_link_integrations,
    get_payment_link_integration_by_external_account,
    get_payment_link_integration_by_external_reference,
    get_payment_link_integration_by_id,
    get_payment_link_integration_by_id_or_raise,
    get_payment_link_integration_by_provider,
    get_payment_link_integration_count,
    get_payment_link_integration_providers,
    get_payment_link_integration_queryset,
    get_payment_link_integrations,
    get_payment_link_integrations_by_creator,
    get_payment_link_integrations_for_payment_link,
    get_payment_link_integrations_needing_verification,
    get_payment_link_integrations_with_recent_success,
    get_pending_payment_link_integrations,
    get_primary_payment_link_integration,
    get_revoked_payment_link_integrations,
    payment_link_has_active_integration,
    payment_link_has_provider_integration,
)
from core.finance.payment_links.tests.factories.payment_link_integration_factory import (
    PaymentLinkIntegrationFactory,
)


pytestmark = pytest.mark.django_db


class TestGetPaymentLinkIntegrationQueryset:
    def test_returns_payment_link_integration_queryset(self):
        queryset = get_payment_link_integration_queryset()

        assert isinstance(queryset, QuerySet)
        assert queryset.model is PaymentLinkIntegration

    def test_selects_related_payment_link(self):
        integration = PaymentLinkIntegrationFactory.create()

        with CaptureQueriesContext(connection) as queries:
            result = get_payment_link_integration_queryset().get(
                pk=integration.pk
            )
            payment_link = result.payment_link

        assert payment_link.pk == integration.payment_link_id
        assert len(queries) == 1

    def test_uses_model_default_ordering(self):
        older = PaymentLinkIntegrationFactory.create()
        newer = PaymentLinkIntegrationFactory.create()

        results = list(get_payment_link_integration_queryset())

        assert results.index(newer) < results.index(older)


class TestGetPaymentLinkIntegrations:
    def test_returns_all_integrations_when_no_filters_are_supplied(self):
        first = PaymentLinkIntegrationFactory.create()
        second = PaymentLinkIntegrationFactory.create()

        results = get_payment_link_integrations()

        assert set(results) == {first, second}

    def test_filters_by_payment_link_id(self):
        first = PaymentLinkIntegrationFactory.create()
        second = PaymentLinkIntegrationFactory.create()

        results = get_payment_link_integrations(
            payment_link_id=first.payment_link_id
        )

        assert first in results
        assert second not in results

    def test_filters_by_provider(self):
        paystack = PaymentLinkIntegrationFactory.create(
            provider=PaymentLinkIntegration.Provider.PAYSTACK
        )
        PaymentLinkIntegrationFactory.create(
            provider=PaymentLinkIntegration.Provider.STRIPE
        )

        results = get_payment_link_integrations(
            provider=PaymentLinkIntegration.Provider.PAYSTACK
        )

        assert list(results) == [paystack]

    def test_filters_by_integration_type(self):
        accounting = PaymentLinkIntegrationFactory.create(
            integration_type=PaymentLinkIntegration.IntegrationType.ACCOUNTING
        )
        PaymentLinkIntegrationFactory.create(
            integration_type=PaymentLinkIntegration.IntegrationType.CRM
        )

        results = get_payment_link_integrations(
            integration_type=PaymentLinkIntegration.IntegrationType.ACCOUNTING
        )

        assert list(results) == [accounting]

    def test_filters_by_status(self):
        pending = PaymentLinkIntegrationFactory.create(
            status=PaymentLinkIntegration.Status.PENDING
        )
        PaymentLinkIntegrationFactory.create(
            status=PaymentLinkIntegration.Status.FAILED
        )

        results = get_payment_link_integrations(
            status=PaymentLinkIntegration.Status.PENDING
        )

        assert list(results) == [pending]

    @pytest.mark.parametrize("is_enabled", [True, False])
    def test_filters_by_enabled_state(self, is_enabled):
        matching = PaymentLinkIntegrationFactory.create(
            is_enabled=is_enabled
        )
        PaymentLinkIntegrationFactory.create(
            is_enabled=not is_enabled
        )

        results = get_payment_link_integrations(
            is_enabled=is_enabled
        )

        assert list(results) == [matching]

    @pytest.mark.parametrize("is_primary", [True, False])
    def test_filters_by_primary_state(self, is_primary):
        matching = PaymentLinkIntegrationFactory.create(
            is_primary=is_primary
        )
        PaymentLinkIntegrationFactory.create(
            is_primary=not is_primary
        )

        results = get_payment_link_integrations(
            is_primary=is_primary
        )

        assert list(results) == [matching]

    def test_filters_by_creator_id(self):
        creator_id = uuid4()
        matching = PaymentLinkIntegrationFactory.create(
            created_by_id=creator_id
        )
        PaymentLinkIntegrationFactory.create(
            created_by_id=uuid4()
        )

        results = get_payment_link_integrations(
            created_by_id=creator_id
        )

        assert list(results) == [matching]

    def test_filters_by_external_account_id(self):
        matching = PaymentLinkIntegrationFactory.create(
            external_account_id="merchant-matching"
        )
        PaymentLinkIntegrationFactory.create(
            external_account_id="merchant-other"
        )

        results = get_payment_link_integrations(
            external_account_id="merchant-matching"
        )

        assert list(results) == [matching]

    def test_filters_by_external_reference(self):
        matching = PaymentLinkIntegrationFactory.create(
            external_reference="reference-matching"
        )
        PaymentLinkIntegrationFactory.create(
            external_reference="reference-other"
        )

        results = get_payment_link_integrations(
            external_reference="reference-matching"
        )

        assert list(results) == [matching]

    @pytest.mark.parametrize(
        ("has_external_account", "expected_count"),
        [
            (True, 1),
            (False, 1),
        ],
    )
    def test_filters_by_external_account_presence(
        self,
        has_external_account,
        expected_count,
    ):
        with_account = PaymentLinkIntegrationFactory.create(
            external_account_id="merchant-account"
        )
        without_account = PaymentLinkIntegrationFactory.create(
            external_account_id=""
        )

        results = list(
            get_payment_link_integrations(
                has_external_account=has_external_account
            )
        )

        assert len(results) == expected_count
        if has_external_account:
            assert results == [with_account]
        else:
            assert results == [without_account]

    @pytest.mark.parametrize(
        ("has_credentials_reference", "expected_reference"),
        [
            (True, "secret://payment/provider"),
            (False, ""),
        ],
    )
    def test_filters_by_credentials_reference_presence(
        self,
        has_credentials_reference,
        expected_reference,
    ):
        matching = PaymentLinkIntegrationFactory.create(
            credentials_reference=expected_reference
        )
        PaymentLinkIntegrationFactory.create(
            credentials_reference=(
                "" if expected_reference else "secret://payment/provider"
            )
        )

        results = list(
            get_payment_link_integrations(
                has_credentials_reference=has_credentials_reference
            )
        )

        assert results == [matching]

    def test_search_matches_name_case_insensitively(self):
        matching = PaymentLinkIntegrationFactory.create(
            name="Primary Payment Gateway"
        )
        PaymentLinkIntegrationFactory.create(
            name="Secondary Gateway"
        )

        results = get_payment_link_integrations(search="PRIMARY PAYMENT")

        assert list(results) == [matching]

    def test_search_matches_external_account_id(self):
        matching = PaymentLinkIntegrationFactory.create(
            external_account_id="merchant-search-token"
        )
        PaymentLinkIntegrationFactory.create(
            external_account_id="merchant-unrelated"
        )

        results = get_payment_link_integrations(search="SEARCH-TOKEN")

        assert list(results) == [matching]

    def test_search_matches_external_reference(self):
        matching = PaymentLinkIntegrationFactory.create(
            external_reference="provider-reference-search"
        )
        PaymentLinkIntegrationFactory.create(
            external_reference="provider-reference-other"
        )

        results = get_payment_link_integrations(search="REFERENCE-SEARCH")

        assert list(results) == [matching]

    def test_search_matches_last_error(self):
        matching = PaymentLinkIntegrationFactory.create(
            last_error="Authentication token rejected"
        )
        PaymentLinkIntegrationFactory.create(
            last_error="Connection timed out"
        )

        results = get_payment_link_integrations(search="TOKEN REJECTED")

        assert list(results) == [matching]

    def test_search_matches_any_searchable_field(self):
        matching_by_name = PaymentLinkIntegrationFactory.create(
            name="Gateway alpha"
        )
        matching_by_account = PaymentLinkIntegrationFactory.create(
            external_account_id="alpha-account"
        )
        matching_by_reference = PaymentLinkIntegrationFactory.create(
            external_reference="alpha-reference"
        )
        matching_by_error = PaymentLinkIntegrationFactory.create(
            last_error="alpha failure"
        )
        PaymentLinkIntegrationFactory.create(
            name="Unrelated integration",
            external_account_id="unrelated-account",
            external_reference="unrelated-reference",
            last_error="Unrelated failure",
        )

        results = set(get_payment_link_integrations(search="alpha"))

        assert results == {
            matching_by_name,
            matching_by_account,
            matching_by_reference,
            matching_by_error,
        }

    def test_ignores_empty_search_string(self):
        first = PaymentLinkIntegrationFactory.create()
        second = PaymentLinkIntegrationFactory.create()

        results = get_payment_link_integrations(search="")

        assert set(results) == {first, second}

    def test_filters_by_created_after_inclusively(self):
        boundary = timezone.now()
        matching = PaymentLinkIntegrationFactory.create()
        earlier = PaymentLinkIntegrationFactory.create()

        PaymentLinkIntegration.objects.filter(pk=matching.pk).update(
            created_at=boundary
        )
        PaymentLinkIntegration.objects.filter(pk=earlier.pk).update(
            created_at=boundary - timedelta(days=1)
        )

        results = get_payment_link_integrations(created_after=boundary)

        assert matching in results
        assert earlier not in results

    def test_filters_by_created_before_inclusively(self):
        boundary = timezone.now()
        matching = PaymentLinkIntegrationFactory.create()
        later = PaymentLinkIntegrationFactory.create()

        PaymentLinkIntegration.objects.filter(pk=matching.pk).update(
            created_at=boundary
        )
        PaymentLinkIntegration.objects.filter(pk=later.pk).update(
            created_at=boundary + timedelta(days=1)
        )

        results = get_payment_link_integrations(created_before=boundary)

        assert matching in results
        assert later not in results

    def test_filters_by_expiration_before_inclusively(self):
        boundary = timezone.now()
        matching = PaymentLinkIntegrationFactory.create(
            expires_at=boundary - timedelta(hours=1)
        )
        PaymentLinkIntegrationFactory.create(
            expires_at=boundary + timedelta(hours=1)
        )
        PaymentLinkIntegrationFactory.create(expires_at=None)

        results = get_payment_link_integrations(
            expires_before=boundary
        )

        assert list(results) == [matching]

    def test_filters_by_expiration_after_inclusively(self):
        boundary = timezone.now()
        matching = PaymentLinkIntegrationFactory.create(
            expires_at=boundary + timedelta(hours=1)
        )
        PaymentLinkIntegrationFactory.create(
            expires_at=boundary - timedelta(hours=1)
        )
        PaymentLinkIntegrationFactory.create(expires_at=None)

        results = get_payment_link_integrations(
            expires_after=boundary
        )

        assert list(results) == [matching]

    def test_applies_multiple_filters_together(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id
        matching = PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            status=PaymentLinkIntegration.Status.ACTIVE,
            is_enabled=True,
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            provider=PaymentLinkIntegration.Provider.STRIPE,
            status=PaymentLinkIntegration.Status.ACTIVE,
            is_enabled=True,
        )
        PaymentLinkIntegrationFactory.create(
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            status=PaymentLinkIntegration.Status.FAILED,
            is_enabled=True,
        )

        results = get_payment_link_integrations(
            payment_link_id=payment_link_id,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            status=PaymentLinkIntegration.Status.ACTIVE,
            is_enabled=True,
        )

        assert list(results) == [matching]

    def test_applies_explicit_ordering(self):
        first = PaymentLinkIntegrationFactory.create(name="First")
        second = PaymentLinkIntegrationFactory.create(name="Second")
        third = PaymentLinkIntegrationFactory.create(name="Third")

        results = list(
            get_payment_link_integrations(ordering=("name",))
        )

        assert results == sorted(
            [first, second, third],
            key=lambda integration: integration.name,
        )

    def test_applies_descending_explicit_ordering(self):
        first = PaymentLinkIntegrationFactory.create(name="Alpha")
        second = PaymentLinkIntegrationFactory.create(name="Zulu")

        results = list(
            get_payment_link_integrations(ordering=("-name",))
        )

        assert results == [second, first]

    def test_returns_queryset_without_evaluating_it(self):
        PaymentLinkIntegrationFactory.create()

        with CaptureQueriesContext(connection) as queries:
            queryset = get_payment_link_integrations()

        assert isinstance(queryset, QuerySet)
        assert len(queries) == 0


class TestGetPaymentLinkIntegrationById:
    def test_returns_matching_integration(self):
        integration = PaymentLinkIntegrationFactory.create()

        result = get_payment_link_integration_by_id(integration.pk)

        assert result == integration

    def test_accepts_string_uuid(self):
        integration = PaymentLinkIntegrationFactory.create()

        result = get_payment_link_integration_by_id(str(integration.pk))

        assert result == integration

    def test_returns_none_when_integration_does_not_exist(self):
        result = get_payment_link_integration_by_id(uuid4())

        assert result is None

    def test_by_id_selects_related_payment_link(self):
        integration = PaymentLinkIntegrationFactory.create()

        with CaptureQueriesContext(connection) as queries:
            result = get_payment_link_integration_by_id(integration.pk)
            payment_link = result.payment_link

        assert payment_link.pk == integration.payment_link_id
        assert len(queries) == 1

    def test_by_id_or_raise_returns_matching_integration(self):
        integration = PaymentLinkIntegrationFactory.create()

        result = get_payment_link_integration_by_id_or_raise(
            integration.pk
        )

        assert result == integration

    def test_by_id_or_raise_accepts_string_uuid(self):
        integration = PaymentLinkIntegrationFactory.create()

        result = get_payment_link_integration_by_id_or_raise(
            str(integration.pk)
        )

        assert result == integration

    def test_by_id_or_raise_raises_for_missing_integration(self):
        with pytest.raises(PaymentLinkIntegration.DoesNotExist):
            get_payment_link_integration_by_id_or_raise(uuid4())


class TestPaymentLinkScopedSelectors:
    def test_get_integrations_for_payment_link(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id
        matching = PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id
        )
        other = PaymentLinkIntegrationFactory.create()

        results = get_payment_link_integrations_for_payment_link(
            payment_link_id
        )

        assert matching in results
        assert other not in results

    def test_get_integrations_for_payment_link_applies_optional_filters(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id
        matching = PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            status=PaymentLinkIntegration.Status.ACTIVE,
            is_enabled=True,
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            provider=PaymentLinkIntegration.Provider.STRIPE,
            status=PaymentLinkIntegration.Status.ACTIVE,
            is_enabled=True,
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            status=PaymentLinkIntegration.Status.FAILED,
            is_enabled=True,
        )

        results = get_payment_link_integrations_for_payment_link(
            payment_link_id,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            status=PaymentLinkIntegration.Status.ACTIVE,
            is_enabled=True,
        )

        assert list(results) == [matching]

    def test_get_enabled_integrations(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id
        enabled = PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            is_enabled=True,
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            is_enabled=False,
        )
        PaymentLinkIntegrationFactory.create(is_enabled=True)

        results = get_enabled_payment_link_integrations(payment_link_id)

        assert list(results) == [enabled]


class TestActivePaymentLinkIntegrationSelectors:
    def test_returns_active_enabled_unexpired_nonrevoked_integrations(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id
        now = timezone.now()

        matching = PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            status=PaymentLinkIntegration.Status.ACTIVE,
            is_enabled=True,
            activated_at=now - timedelta(days=1),
            expires_at=now + timedelta(days=1),
            revoked_at=None,
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            status=PaymentLinkIntegration.Status.PENDING,
            is_enabled=True,
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            status=PaymentLinkIntegration.Status.ACTIVE,
            is_enabled=False,
            activated_at=now - timedelta(days=1),
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            status=PaymentLinkIntegration.Status.ACTIVE,
            is_enabled=True,
            activated_at=now - timedelta(days=1),
            expires_at=now - timedelta(seconds=1),
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            status=PaymentLinkIntegration.Status.ACTIVE,
            is_enabled=True,
            activated_at=now - timedelta(days=1),
            revoked_at=now - timedelta(minutes=1),
        )

        results = get_active_payment_link_integrations(payment_link_id)

        assert list(results) == [matching]

    def test_active_selector_can_filter_by_provider(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id
        now = timezone.now()
        matching = PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            status=PaymentLinkIntegration.Status.ACTIVE,
            is_enabled=True,
            activated_at=now,
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            provider=PaymentLinkIntegration.Provider.STRIPE,
            status=PaymentLinkIntegration.Status.ACTIVE,
            is_enabled=True,
            activated_at=now,
        )

        results = get_active_payment_link_integrations(
            payment_link_id,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
        )

        assert list(results) == [matching]

    def test_active_selector_can_filter_by_integration_type(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id
        now = timezone.now()
        matching = PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            integration_type=PaymentLinkIntegration.IntegrationType.ACCOUNTING,
            status=PaymentLinkIntegration.Status.ACTIVE,
            is_enabled=True,
            activated_at=now,
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            integration_type=PaymentLinkIntegration.IntegrationType.CRM,
            status=PaymentLinkIntegration.Status.ACTIVE,
            is_enabled=True,
            activated_at=now,
        )

        results = get_active_payment_link_integrations(
            payment_link_id,
            integration_type=PaymentLinkIntegration.IntegrationType.ACCOUNTING,
        )

        assert list(results) == [matching]

    def test_active_selector_can_return_integrations_across_payment_links(self):
        now = timezone.now()
        first = PaymentLinkIntegrationFactory.create(
            status=PaymentLinkIntegration.Status.ACTIVE,
            is_enabled=True,
            activated_at=now,
        )
        second = PaymentLinkIntegrationFactory.create(
            status=PaymentLinkIntegration.Status.ACTIVE,
            is_enabled=True,
            activated_at=now,
        )

        results = get_active_payment_link_integrations()

        assert set(results) == {first, second}

    def test_active_selector_excludes_expiration_at_current_time(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id
        now = timezone.now()
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            status=PaymentLinkIntegration.Status.ACTIVE,
            is_enabled=True,
            activated_at=now - timedelta(days=1),
            expires_at=now,
        )

        results = get_active_payment_link_integrations(payment_link_id)

        assert results.count() == 0

    def test_payment_link_has_active_integration_returns_true(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            status=PaymentLinkIntegration.Status.ACTIVE,
            is_enabled=True,
            activated_at=timezone.now(),
        )

        assert payment_link_has_active_integration(payment_link_id) is True

    def test_payment_link_has_active_integration_returns_false(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            status=PaymentLinkIntegration.Status.PENDING,
            is_enabled=True,
        )

        assert payment_link_has_active_integration(payment_link_id) is False

    def test_payment_link_has_active_integration_can_filter_by_provider(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            provider=PaymentLinkIntegration.Provider.STRIPE,
            status=PaymentLinkIntegration.Status.ACTIVE,
            is_enabled=True,
            activated_at=timezone.now(),
        )

        assert payment_link_has_active_integration(
            payment_link_id,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
        ) is False


class TestPrimaryPaymentLinkIntegrationSelector:
    def test_returns_primary_integration(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id
        primary = PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            is_primary=True,
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            is_primary=False,
        )

        result = get_primary_payment_link_integration(payment_link_id)

        assert result == primary

    def test_returns_none_when_no_primary_integration_exists(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            is_primary=False,
        )

        result = get_primary_payment_link_integration(payment_link_id)

        assert result is None

    def test_filters_primary_integration_by_provider(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id
        paystack = PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            is_primary=True,
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            provider=PaymentLinkIntegration.Provider.STRIPE,
            is_primary=True,
        )

        result = get_primary_payment_link_integration(
            payment_link_id,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
        )

        assert result == paystack

    def test_active_only_requires_active_enabled_unexpired_nonrevoked(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id
        now = timezone.now()
        active_primary = PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            is_primary=True,
            status=PaymentLinkIntegration.Status.ACTIVE,
            is_enabled=True,
            activated_at=now - timedelta(hours=1),
            expires_at=now + timedelta(days=1),
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            is_primary=True,
            status=PaymentLinkIntegration.Status.PENDING,
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            is_primary=True,
            status=PaymentLinkIntegration.Status.ACTIVE,
            is_enabled=False,
            activated_at=now,
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            is_primary=True,
            status=PaymentLinkIntegration.Status.ACTIVE,
            is_enabled=True,
            activated_at=now,
            expires_at=now - timedelta(seconds=1),
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            is_primary=True,
            status=PaymentLinkIntegration.Status.ACTIVE,
            is_enabled=True,
            activated_at=now,
            revoked_at=now - timedelta(seconds=1),
        )

        result = get_primary_payment_link_integration(
            payment_link_id,
            active_only=True,
        )

        assert result == active_primary

    def test_active_only_returns_none_when_no_active_primary_exists(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            is_primary=True,
            status=PaymentLinkIntegration.Status.PENDING,
        )

        result = get_primary_payment_link_integration(
            payment_link_id,
            active_only=True,
        )

        assert result is None


class TestIntegrationLookupSelectors:
    def test_get_by_provider_returns_matching_integration(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id
        matching = PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            provider=PaymentLinkIntegration.Provider.STRIPE,
        )

        result = get_payment_link_integration_by_provider(
            payment_link_id,
            PaymentLinkIntegration.Provider.PAYSTACK,
        )

        assert result == matching

    def test_get_by_provider_can_filter_by_external_account_id(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id
        matching = PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            external_account_id="merchant-target",
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            external_account_id="merchant-other",
        )

        result = get_payment_link_integration_by_provider(
            payment_link_id,
            PaymentLinkIntegration.Provider.PAYSTACK,
            external_account_id="merchant-target",
        )

        assert result == matching

    def test_get_by_provider_returns_none_when_not_found(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id

        result = get_payment_link_integration_by_provider(
            payment_link_id,
            PaymentLinkIntegration.Provider.PAYSTACK,
        )

        assert result is None

    def test_get_by_external_reference_returns_matching_integration(self):
        matching = PaymentLinkIntegrationFactory.create(
            external_reference="external-reference-target"
        )
        PaymentLinkIntegrationFactory.create(
            external_reference="external-reference-other"
        )

        result = get_payment_link_integration_by_external_reference(
            "external-reference-target"
        )

        assert result == matching

    def test_get_by_external_reference_can_filter_by_provider(self):
        matching = PaymentLinkIntegrationFactory.create(
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            external_reference="shared-external-reference",
        )
        PaymentLinkIntegrationFactory.create(
            provider=PaymentLinkIntegration.Provider.STRIPE,
            external_reference="shared-external-reference",
        )

        result = get_payment_link_integration_by_external_reference(
            "shared-external-reference",
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
        )

        assert result == matching

    def test_get_by_external_reference_returns_none_when_not_found(self):
        result = get_payment_link_integration_by_external_reference(
            "missing-reference"
        )

        assert result is None

    def test_get_by_external_account_returns_matching_integration(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id
        matching = PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            external_account_id="merchant-target",
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            external_account_id="merchant-other",
        )

        result = get_payment_link_integration_by_external_account(
            payment_link_id,
            PaymentLinkIntegration.Provider.PAYSTACK,
            "merchant-target",
        )

        assert result == matching

    def test_get_by_external_account_returns_none_when_not_found(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id

        result = get_payment_link_integration_by_external_account(
            payment_link_id,
            PaymentLinkIntegration.Provider.PAYSTACK,
            "missing-account",
        )

        assert result is None


class TestStatusBasedIntegrationSelectors:
    def test_get_pending_integrations(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id
        pending = PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            status=PaymentLinkIntegration.Status.PENDING,
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            status=PaymentLinkIntegration.Status.ACTIVE,
            activated_at=timezone.now(),
        )
        PaymentLinkIntegrationFactory.create(
            status=PaymentLinkIntegration.Status.PENDING
        )

        results = get_pending_payment_link_integrations(payment_link_id)

        assert list(results) == [pending]

    def test_get_pending_integrations_without_payment_link_filter(self):
        first = PaymentLinkIntegrationFactory.create(
            status=PaymentLinkIntegration.Status.PENDING
        )
        second = PaymentLinkIntegrationFactory.create(
            status=PaymentLinkIntegration.Status.PENDING
        )
        PaymentLinkIntegrationFactory.create(
            status=PaymentLinkIntegration.Status.FAILED
        )

        results = get_pending_payment_link_integrations()

        assert set(results) == {first, second}

    def test_get_failed_integrations(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id
        failed = PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            status=PaymentLinkIntegration.Status.FAILED,
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            status=PaymentLinkIntegration.Status.PENDING,
        )

        results = get_failed_payment_link_integrations(payment_link_id)

        assert list(results) == [failed]

    def test_get_revoked_integrations(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id
        revoked = PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            status=PaymentLinkIntegration.Status.REVOKED,
            revoked_at=timezone.now(),
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            status=PaymentLinkIntegration.Status.INACTIVE,
        )

        results = get_revoked_payment_link_integrations(payment_link_id)

        assert list(results) == [revoked]

    def test_get_expired_integrations(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id
        expired = PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            expires_at=timezone.now() - timedelta(seconds=1),
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            expires_at=timezone.now() + timedelta(days=1),
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            expires_at=None,
        )
        PaymentLinkIntegrationFactory.create(
            expires_at=timezone.now() - timedelta(days=1)
        )

        results = get_expired_payment_link_integrations(payment_link_id)

        assert list(results) == [expired]

    def test_get_expired_integrations_can_filter_by_provider(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id
        matching = PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            expires_at=timezone.now() - timedelta(seconds=1),
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            provider=PaymentLinkIntegration.Provider.STRIPE,
            expires_at=timezone.now() - timedelta(seconds=1),
        )

        results = get_expired_payment_link_integrations(
            payment_link_id,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
        )

        assert list(results) == [matching]

    def test_get_expiring_integrations_within_window(self):
        now = timezone.now()
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id
        matching = PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            expires_at=now + timedelta(days=2),
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            expires_at=now - timedelta(days=1),
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            expires_at=now + timedelta(days=5),
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            expires_at=None,
        )

        results = get_expiring_payment_link_integrations(
            within=now + timedelta(days=3),
            payment_link_id=payment_link_id,
        )

        assert list(results) == [matching]

    def test_get_expiring_integrations_excludes_expired_records(self):
        now = timezone.now()
        expired = PaymentLinkIntegrationFactory.create(
            expires_at=now - timedelta(seconds=1)
        )
        future = PaymentLinkIntegrationFactory.create(
            expires_at=now + timedelta(days=1)
        )

        results = get_expiring_payment_link_integrations(
            within=now + timedelta(days=2)
        )

        assert future in results
        assert expired not in results

    def test_get_expiring_integrations_excludes_records_without_expiration(self):
        now = timezone.now()
        PaymentLinkIntegrationFactory.create(expires_at=None)

        results = get_expiring_payment_link_integrations(
            within=now + timedelta(days=2)
        )

        assert results.count() == 0


class TestIntegrationActivitySelectors:
    def test_get_integrations_with_recent_success(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id
        now = timezone.now()
        successful = PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            last_success_at=now,
            last_failure_at=now - timedelta(minutes=1),
        )
        without_failure = PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            last_success_at=now - timedelta(minutes=1),
            last_failure_at=None,
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            last_success_at=now - timedelta(minutes=2),
            last_failure_at=now,
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            last_success_at=None,
            last_failure_at=None,
        )

        results = get_payment_link_integrations_with_recent_success(
            payment_link_id
        )

        assert set(results) == {successful, without_failure}

    def test_recent_success_includes_equal_success_and_failure_timestamps(self):
        timestamp = timezone.now()
        matching = PaymentLinkIntegrationFactory.create(
            last_success_at=timestamp,
            last_failure_at=timestamp,
        )

        results = get_payment_link_integrations_with_recent_success()

        assert matching in results

    def test_get_integrations_needing_verification(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id
        cutoff = timezone.now()
        never_verified = PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            is_enabled=True,
            last_verified_at=None,
        )
        stale_verification = PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            is_enabled=True,
            last_verified_at=cutoff - timedelta(days=1),
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            is_enabled=True,
            last_verified_at=cutoff + timedelta(minutes=1),
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            is_enabled=False,
            last_verified_at=None,
        )

        results = get_payment_link_integrations_needing_verification(
            verified_before=cutoff,
            payment_link_id=payment_link_id,
        )

        assert set(results) == {never_verified, stale_verification}

    def test_get_integrations_needing_verification_without_payment_link_filter(
        self,
    ):
        cutoff = timezone.now()
        first = PaymentLinkIntegrationFactory.create(
            is_enabled=True,
            last_verified_at=None,
        )
        second = PaymentLinkIntegrationFactory.create(
            is_enabled=True,
            last_verified_at=cutoff - timedelta(days=1),
        )
        PaymentLinkIntegrationFactory.create(
            is_enabled=True,
            last_verified_at=cutoff + timedelta(days=1),
        )

        results = get_payment_link_integrations_needing_verification(
            verified_before=cutoff
        )

        assert set(results) == {first, second}

    def test_get_integrations_by_creator(self):
        creator_id = uuid4()
        matching = PaymentLinkIntegrationFactory.create(
            created_by_id=creator_id
        )
        PaymentLinkIntegrationFactory.create(
            created_by_id=uuid4()
        )

        results = get_payment_link_integrations_by_creator(creator_id)

        assert list(results) == [matching]

    def test_get_integrations_by_creator_accepts_string_uuid(self):
        creator_id = uuid4()
        matching = PaymentLinkIntegrationFactory.create(
            created_by_id=creator_id
        )

        results = get_payment_link_integrations_by_creator(str(creator_id))

        assert list(results) == [matching]


class TestIntegrationAggregateSelectors:
    def test_get_integration_count_returns_total_count(self):
        PaymentLinkIntegrationFactory.create()
        PaymentLinkIntegrationFactory.create()
        PaymentLinkIntegrationFactory.create()

        assert get_payment_link_integration_count() == 3

    def test_get_integration_count_applies_filters(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            status=PaymentLinkIntegration.Status.ACTIVE,
            is_enabled=True,
            activated_at=timezone.now(),
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            status=PaymentLinkIntegration.Status.FAILED,
            is_enabled=True,
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            provider=PaymentLinkIntegration.Provider.STRIPE,
            status=PaymentLinkIntegration.Status.ACTIVE,
            is_enabled=True,
            activated_at=timezone.now(),
        )

        result = get_payment_link_integration_count(
            payment_link_id=payment_link_id,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            status=PaymentLinkIntegration.Status.ACTIVE,
            is_enabled=True,
        )

        assert result == 1

    def test_payment_link_has_provider_integration_returns_true(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
        )

        assert payment_link_has_provider_integration(
            payment_link_id,
            PaymentLinkIntegration.Provider.PAYSTACK,
        ) is True

    def test_payment_link_has_provider_integration_returns_false(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id

        assert payment_link_has_provider_integration(
            payment_link_id,
            PaymentLinkIntegration.Provider.PAYSTACK,
        ) is False

    def test_get_distinct_providers_for_payment_link(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
        )
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            provider=PaymentLinkIntegration.Provider.STRIPE,
        )
        PaymentLinkIntegrationFactory.create(
            provider=PaymentLinkIntegration.Provider.MONNIFY
        )

        providers = set(
            get_payment_link_integration_providers(payment_link_id)
        )

        assert providers == {
            PaymentLinkIntegration.Provider.PAYSTACK,
            PaymentLinkIntegration.Provider.STRIPE,
        }

    def test_get_distinct_providers_returns_queryset_of_values(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id
        PaymentLinkIntegrationFactory.create(
            payment_link_id=payment_link_id,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
        )

        providers = get_payment_link_integration_providers(payment_link_id)

        assert isinstance(providers, QuerySet)
        assert list(providers) == [
            PaymentLinkIntegration.Provider.PAYSTACK
        ]

    def test_get_distinct_providers_does_not_evaluate_queryset(self):
        payment_link_id = PaymentLinkIntegrationFactory.create().payment_link_id

        with CaptureQueriesContext(connection) as queries:
            providers = get_payment_link_integration_providers(payment_link_id)

        assert isinstance(providers, QuerySet)
        assert len(queries) == 0