from __future__ import annotations

from datetime import timedelta
from unittest.mock import Mock
from uuid import uuid4

import pytest
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_links.models.distribution.payment_link_distribution import (
    PaymentLinkDistribution,
)
from core.finance.payment_links.selectors.distribution import (
    payment_link_distribution_selector as selector,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def identifiers():
    return {
        "share_id": uuid4(),
        "payment_link_id": uuid4(),
        "organization_id": uuid4(),
        "context_id": uuid4(),
        "created_by_id": uuid4(),
        "distribution_id": uuid4(),
    }


@pytest.fixture
def queryset(monkeypatch):
    query = Mock(spec=QuerySet)
    query.filter.return_value = query
    query.exclude.return_value = query
    query.order_by.return_value = query
    query.select_related.return_value = query
    query.select_for_update.return_value = query
    query.first.return_value = None
    query.count.return_value = 0
    query.exists.return_value = False

    monkeypatch.setattr(
        selector,
        "get_payment_link_distribution_queryset",
        lambda: query,
    )
    return query


class TestPaymentLinkDistributionBaseQueryset:
    def test_base_queryset_selects_related_share_and_payment_link(
        self,
        monkeypatch,
    ):
        expected = Mock(spec=QuerySet)
        manager = Mock()
        manager.select_related.return_value = expected

        monkeypatch.setattr(
            PaymentLinkDistribution,
            "objects",
            manager,
        )

        result = selector.get_payment_link_distribution_queryset()

        assert result is expected
        manager.select_related.assert_called_once_with(
            "share",
            "share__payment_link",
        )

    def test_get_distributions_returns_queryset(self, queryset):
        result = selector.get_payment_link_distributions()

        assert result is queryset

    def test_get_distributions_applies_all_identity_scope_filters(
        self,
        queryset,
        identifiers,
    ):
        selector.get_payment_link_distributions(
            share_id=identifiers["share_id"],
            payment_link_id=identifiers["payment_link_id"],
            organization_id=identifiers["organization_id"],
            context_id=identifiers["context_id"],
            created_by_id=identifiers["created_by_id"],
        )

        queryset.filter.assert_any_call(
            share_id=identifiers["share_id"]
        )
        queryset.filter.assert_any_call(
            share__payment_link_id=identifiers["payment_link_id"]
        )
        queryset.filter.assert_any_call(
            share__payment_link__organization_id=identifiers[
                "organization_id"
            ]
        )
        queryset.filter.assert_any_call(
            share__payment_link__context_id=identifiers["context_id"]
        )
        queryset.filter.assert_any_call(
            share__created_by_id=identifiers["created_by_id"]
        )

    def test_get_distributions_applies_type_and_status_filters(
        self,
        queryset,
    ):
        selector.get_payment_link_distributions(
            distribution_type=PaymentLinkDistribution.DistributionType.RETRY,
            status=PaymentLinkDistribution.Status.FAILED,
            statuses=[
                PaymentLinkDistribution.Status.FAILED,
                PaymentLinkDistribution.Status.CANCELLED,
            ],
        )

        queryset.filter.assert_any_call(
            distribution_type=PaymentLinkDistribution.DistributionType.RETRY
        )
        queryset.filter.assert_any_call(
            status=PaymentLinkDistribution.Status.FAILED
        )
        queryset.filter.assert_any_call(
            status__in=[
                PaymentLinkDistribution.Status.FAILED,
                PaymentLinkDistribution.Status.CANCELLED,
            ]
        )

    def test_get_distributions_applies_attempt_number_filters(
        self,
        queryset,
    ):
        selector.get_payment_link_distributions(
            attempt_number=3,
            minimum_attempt_number=2,
            maximum_attempt_number=5,
        )

        queryset.filter.assert_any_call(attempt_number=3)
        queryset.filter.assert_any_call(attempt_number__gte=2)
        queryset.filter.assert_any_call(attempt_number__lte=5)

    def test_get_distributions_applies_destination_and_provider_filters(
        self,
        queryset,
    ):
        selector.get_payment_link_distributions(
            destination="USER@example.com",
            provider="ExampleProvider",
            provider_reference="provider-ref-123",
            idempotency_key="idempotency-123",
        )

        queryset.filter.assert_any_call(
            destination__iexact="USER@example.com"
        )
        queryset.filter.assert_any_call(
            provider__iexact="ExampleProvider"
        )
        queryset.filter.assert_any_call(
            provider_reference="provider-ref-123"
        )
        queryset.filter.assert_any_call(
            idempotency_key="idempotency-123"
        )

    def test_get_distributions_ignores_empty_string_filters(self, queryset):
        selector.get_payment_link_distributions(
            destination="",
            provider="",
            provider_reference="",
            idempotency_key="",
            search="",
        )

        queryset.filter.assert_not_called()
        queryset.exclude.assert_not_called()

    def test_get_distributions_searches_all_configured_fields(
        self,
        queryset,
    ):
        selector.get_payment_link_distributions(search="delivery error")

        expected_query = None
        from django.db.models import Q

        for field in selector.PAYMENT_LINK_DISTRIBUTION_SEARCH_FIELDS:
            condition = Q(**{f"{field}__icontains": "delivery error"})
            expected_query = (
                condition
                if expected_query is None
                else expected_query | condition
            )

        queryset.filter.assert_called_once_with(expected_query)

    @pytest.mark.parametrize(
        ("filter_name", "field_name", "lookup"),
        [
            ("scheduled_after", "scheduled_at", "gte"),
            ("scheduled_before", "scheduled_at", "lte"),
            ("started_after", "started_at", "gte"),
            ("started_before", "started_at", "lte"),
            ("sent_after", "sent_at", "gte"),
            ("sent_before", "sent_at", "lte"),
            ("delivered_after", "delivered_at", "gte"),
            ("delivered_before", "delivered_at", "lte"),
            ("failed_after", "failed_at", "gte"),
            ("failed_before", "failed_at", "lte"),
            ("created_after", "created_at", "gte"),
            ("created_before", "created_at", "lte"),
            ("updated_after", "updated_at", "gte"),
            ("updated_before", "updated_at", "lte"),
        ],
    )
    def test_get_distributions_applies_datetime_boundaries(
        self,
        queryset,
        filter_name,
        field_name,
        lookup,
    ):
        boundary = timezone.now()

        selector.get_payment_link_distributions(
            **{filter_name: boundary}
        )

        queryset.filter.assert_called_once_with(
            **{f"{field_name}__{lookup}": boundary}
        )

    @pytest.mark.parametrize(
        ("filter_name", "expected_call"),
        [
            ("has_provider", ("exclude", {"provider": ""})),
            ("has_provider_reference", ("exclude", {"provider_reference": ""})),
            ("has_error", ("filter", None)),
            ("has_scheduled_time", ("filter", {"scheduled_at__isnull": False})),
            ("has_started", ("filter", {"started_at__isnull": False})),
            ("has_been_sent", ("filter", {"sent_at__isnull": False})),
        ],
    )
    def test_boolean_presence_filters_when_true(
        self,
        queryset,
        filter_name,
        expected_call,
    ):
        selector.get_payment_link_distributions(
            **{filter_name: True}
        )

        method_name, kwargs = expected_call
        method = getattr(queryset, method_name)

        if kwargs is None:
            assert method.called
        else:
            method.assert_any_call(**kwargs)

    @pytest.mark.parametrize(
        ("filter_name", "expected_call"),
        [
            ("has_provider", ("filter", {"provider": ""})),
            (
                "has_provider_reference",
                ("filter", {"provider_reference": ""}),
            ),
            (
                "has_scheduled_time",
                ("filter", {"scheduled_at__isnull": True}),
            ),
            ("has_started", ("filter", {"started_at__isnull": True})),
            ("has_been_sent", ("filter", {"sent_at__isnull": True})),
        ],
    )
    def test_boolean_presence_filters_when_false(
        self,
        queryset,
        filter_name,
        expected_call,
    ):
        selector.get_payment_link_distributions(
            **{filter_name: False}
        )

        method_name, kwargs = expected_call
        getattr(queryset, method_name).assert_any_call(**kwargs)

    def test_has_error_false_requires_both_error_fields_to_be_empty(
        self,
        queryset,
    ):
        selector.get_payment_link_distributions(has_error=False)

        queryset.filter.assert_called_once_with(
            error_code="",
            error_message="",
        )

    def test_has_error_true_matches_either_error_field(self, queryset):
        from django.db.models import Q

        selector.get_payment_link_distributions(has_error=True)

        queryset.filter.assert_called_once_with(
            Q(error_code__gt="") | Q(error_message__gt="")
        )

    def test_has_been_delivered_true_requires_delivered_status_and_timestamp(
        self,
        queryset,
    ):
        selector.get_payment_link_distributions(has_been_delivered=True)

        queryset.filter.assert_called_once_with(
            status=PaymentLinkDistribution.Status.DELIVERED,
            delivered_at__isnull=False,
        )

    def test_has_been_delivered_false_excludes_confirmed_deliveries(
        self,
        queryset,
    ):
        selector.get_payment_link_distributions(has_been_delivered=False)

        queryset.exclude.assert_called_once_with(
            status=PaymentLinkDistribution.Status.DELIVERED,
            delivered_at__isnull=False,
        )

    def test_terminal_true_filters_terminal_statuses(self, queryset):
        selector.get_payment_link_distributions(is_terminal=True)

        queryset.filter.assert_called_once_with(
            status__in=selector.PAYMENT_LINK_DISTRIBUTION_TERMINAL_STATUSES
        )

    def test_terminal_false_excludes_terminal_statuses(self, queryset):
        selector.get_payment_link_distributions(is_terminal=False)

        queryset.exclude.assert_called_once_with(
            status__in=selector.PAYMENT_LINK_DISTRIBUTION_TERMINAL_STATUSES
        )

    def test_can_be_retried_true_filters_failed_status(self, queryset):
        selector.get_payment_link_distributions(can_be_retried=True)

        queryset.filter.assert_called_once_with(
            status=PaymentLinkDistribution.Status.FAILED
        )

    def test_can_be_retried_false_excludes_failed_status(self, queryset):
        selector.get_payment_link_distributions(can_be_retried=False)

        queryset.exclude.assert_called_once_with(
            status=PaymentLinkDistribution.Status.FAILED
        )

    @pytest.mark.parametrize(
        "ordering",
        sorted(selector.PAYMENT_LINK_DISTRIBUTION_ORDERING_FIELDS),
    )
    def test_get_distributions_accepts_supported_ordering(
        self,
        queryset,
        ordering,
    ):
        selector.get_payment_link_distributions(ordering=ordering)

        queryset.order_by.assert_called_once_with(ordering)

    @pytest.mark.parametrize(
        "ordering",
        [
            "id",
            "share",
            "share__payment_link",
            "destination",
            "metadata",
            "created_at; DROP TABLE",
            "__class__",
        ],
    )
    def test_get_distributions_ignores_unsupported_ordering(
        self,
        queryset,
        ordering,
    ):
        selector.get_payment_link_distributions(ordering=ordering)

        queryset.order_by.assert_not_called()

    def test_get_distributions_combines_multiple_filters(self, queryset):
        selector.get_payment_link_distributions(
            status=PaymentLinkDistribution.Status.FAILED,
            provider="provider-a",
            has_error=True,
            can_be_retried=True,
            ordering="-created_at",
        )

        assert queryset.filter.call_count >= 3
        queryset.order_by.assert_called_once_with("-created_at")


class TestPaymentLinkDistributionSingleRecordSelectors:
    def test_get_by_id_returns_first_matching_record(
        self,
        queryset,
        identifiers,
    ):
        expected = Mock(spec=PaymentLinkDistribution)
        queryset.first.return_value = expected

        result = selector.get_payment_link_distribution_by_id(
            identifiers["distribution_id"],
            share_id=identifiers["share_id"],
            payment_link_id=identifiers["payment_link_id"],
            organization_id=identifiers["organization_id"],
            context_id=identifiers["context_id"],
        )

        assert result is expected
        queryset.filter.assert_any_call(
            pk=identifiers["distribution_id"]
        )
        queryset.filter.assert_any_call(
            share_id=identifiers["share_id"]
        )
        queryset.filter.assert_any_call(
            share__payment_link_id=identifiers["payment_link_id"]
        )
        queryset.filter.assert_any_call(
            share__payment_link__organization_id=identifiers[
                "organization_id"
            ]
        )
        queryset.filter.assert_any_call(
            share__payment_link__context_id=identifiers["context_id"]
        )
        queryset.first.assert_called_once_with()

    def test_get_by_id_returns_none_when_not_found(
        self,
        queryset,
        identifiers,
    ):
        queryset.first.return_value = None

        result = selector.get_payment_link_distribution_by_id(
            identifiers["distribution_id"]
        )

        assert result is None

    def test_get_by_idempotency_key_returns_none_for_empty_key(
        self,
        monkeypatch,
    ):
        manager = Mock()
        monkeypatch.setattr(
            selector,
            "get_payment_link_distribution_queryset",
            Mock(),
        )

        result = selector.get_payment_link_distribution_by_idempotency_key("")

        assert result is None
        selector.get_payment_link_distribution_queryset.assert_not_called()

    def test_get_by_idempotency_key_returns_matching_record(
        self,
        queryset,
    ):
        expected = Mock(spec=PaymentLinkDistribution)
        queryset.first.return_value = expected

        result = selector.get_payment_link_distribution_by_idempotency_key(
            "idempotency-key"
        )

        assert result is expected
        queryset.filter.assert_called_once_with(
            idempotency_key="idempotency-key"
        )
        queryset.first.assert_called_once_with()

    def test_get_by_provider_reference_returns_none_for_empty_reference(
        self,
        monkeypatch,
    ):
        get_queryset = Mock()
        monkeypatch.setattr(
            selector,
            "get_payment_link_distribution_queryset",
            get_queryset,
        )

        result = selector.get_payment_link_distribution_by_provider_reference(
            ""
        )

        assert result is None
        get_queryset.assert_not_called()

    def test_get_by_provider_reference_applies_optional_provider(
        self,
        queryset,
    ):
        expected = Mock(spec=PaymentLinkDistribution)
        queryset.first.return_value = expected

        result = selector.get_payment_link_distribution_by_provider_reference(
            "provider-ref",
            provider="provider-a",
        )

        assert result is expected
        queryset.filter.assert_any_call(
            provider_reference="provider-ref"
        )
        queryset.filter.assert_any_call(provider="provider-a")

    def test_get_by_provider_reference_without_provider(
        self,
        queryset,
    ):
        selector.get_payment_link_distribution_by_provider_reference(
            "provider-ref"
        )

        queryset.filter.assert_called_once_with(
            provider_reference="provider-ref"
        )


class TestPaymentLinkDistributionScopeSelectors:
    def test_for_share_delegates_to_general_selector(
        self,
        monkeypatch,
        identifiers,
    ):
        expected = Mock(spec=QuerySet)
        get_distributions = Mock(return_value=expected)
        monkeypatch.setattr(
            selector,
            "get_payment_link_distributions",
            get_distributions,
        )

        result = selector.get_payment_link_distributions_for_share(
            identifiers["share_id"],
            status=PaymentLinkDistribution.Status.FAILED,
        )

        assert result is expected
        get_distributions.assert_called_once_with(
            share_id=identifiers["share_id"],
            status=PaymentLinkDistribution.Status.FAILED,
        )

    def test_for_payment_link_delegates_with_scope(
        self,
        monkeypatch,
        identifiers,
    ):
        expected = Mock(spec=QuerySet)
        get_distributions = Mock(return_value=expected)
        monkeypatch.setattr(
            selector,
            "get_payment_link_distributions",
            get_distributions,
        )

        result = selector.get_payment_link_distributions_for_payment_link(
            identifiers["payment_link_id"],
            organization_id=identifiers["organization_id"],
            context_id=identifiers["context_id"],
            status=PaymentLinkDistribution.Status.SENT,
        )

        assert result is expected
        get_distributions.assert_called_once_with(
            payment_link_id=identifiers["payment_link_id"],
            organization_id=identifiers["organization_id"],
            context_id=identifiers["context_id"],
            status=PaymentLinkDistribution.Status.SENT,
        )

    def test_for_organization_delegates_with_optional_context(
        self,
        monkeypatch,
        identifiers,
    ):
        expected = Mock(spec=QuerySet)
        get_distributions = Mock(return_value=expected)
        monkeypatch.setattr(
            selector,
            "get_payment_link_distributions",
            get_distributions,
        )

        result = selector.get_payment_link_distributions_for_organization(
            identifiers["organization_id"],
            context_id=identifiers["context_id"],
            provider="provider-a",
        )

        assert result is expected
        get_distributions.assert_called_once_with(
            organization_id=identifiers["organization_id"],
            context_id=identifiers["context_id"],
            provider="provider-a",
        )

    def test_for_context_delegates_with_both_scope_identifiers(
        self,
        monkeypatch,
        identifiers,
    ):
        expected = Mock(spec=QuerySet)
        get_distributions = Mock(return_value=expected)
        monkeypatch.setattr(
            selector,
            "get_payment_link_distributions",
            get_distributions,
        )

        result = selector.get_payment_link_distributions_for_context(
            identifiers["organization_id"],
            identifiers["context_id"],
            status=PaymentLinkDistribution.Status.QUEUED,
        )

        assert result is expected
        get_distributions.assert_called_once_with(
            organization_id=identifiers["organization_id"],
            context_id=identifiers["context_id"],
            status=PaymentLinkDistribution.Status.QUEUED,
        )


class TestPaymentLinkDistributionStatusSelectors:
    @pytest.mark.parametrize(
        ("function", "expected_filters"),
        [
            (
                selector.get_pending_payment_link_distributions,
                {"status": PaymentLinkDistribution.Status.PENDING},
            ),
            (
                selector.get_processing_payment_link_distributions,
                {"status": PaymentLinkDistribution.Status.PROCESSING},
            ),
            (
                selector.get_sent_payment_link_distributions,
                {"status": PaymentLinkDistribution.Status.SENT},
            ),
            (
                selector.get_cancelled_payment_link_distributions,
                {"status": PaymentLinkDistribution.Status.CANCELLED},
            ),
        ],
    )
    def test_simple_status_selectors_delegate_correctly(
        self,
        monkeypatch,
        identifiers,
        function,
        expected_filters,
    ):
        expected = Mock(spec=QuerySet)
        get_distributions = Mock(return_value=expected)
        monkeypatch.setattr(
            selector,
            "get_payment_link_distributions",
            get_distributions,
        )

        result = function(
            organization_id=identifiers["organization_id"],
            context_id=identifiers["context_id"],
        )

        assert result is expected
        get_distributions.assert_called_once_with(
            **expected_filters,
            organization_id=identifiers["organization_id"],
            context_id=identifiers["context_id"],
        )

    def test_pending_selector_accepts_share_scope(
        self,
        monkeypatch,
        identifiers,
    ):
        get_distributions = Mock()
        monkeypatch.setattr(
            selector,
            "get_payment_link_distributions",
            get_distributions,
        )

        selector.get_pending_payment_link_distributions(
            organization_id=identifiers["organization_id"],
            context_id=identifiers["context_id"],
            share_id=identifiers["share_id"],
        )

        get_distributions.assert_called_once_with(
            status=PaymentLinkDistribution.Status.PENDING,
            organization_id=identifiers["organization_id"],
            context_id=identifiers["context_id"],
            share_id=identifiers["share_id"],
        )

    def test_queued_selector_without_due_time(self, monkeypatch):
        expected = Mock(spec=QuerySet)
        get_distributions = Mock(return_value=expected)
        monkeypatch.setattr(
            selector,
            "get_payment_link_distributions",
            get_distributions,
        )

        result = selector.get_queued_payment_link_distributions()

        assert result is expected
        get_distributions.assert_called_once_with(
            status=PaymentLinkDistribution.Status.QUEUED,
            organization_id=None,
            context_id=None,
        )
        expected.filter.assert_not_called()

    def test_queued_selector_includes_unscheduled_and_due_records(
        self,
        monkeypatch,
    ):
        from django.db.models import Q

        expected = Mock(spec=QuerySet)
        get_distributions = Mock(return_value=expected)
        monkeypatch.setattr(
            selector,
            "get_payment_link_distributions",
            get_distributions,
        )
        due_at = timezone.now()

        result = selector.get_queued_payment_link_distributions(
            due_at=due_at
        )

        assert result is expected
        expected.filter.assert_called_once_with(
            Q(scheduled_at__isnull=True) | Q(scheduled_at__lte=due_at)
        )

    def test_active_processing_selector_includes_queued_and_processing(
        self,
        monkeypatch,
    ):
        get_distributions = Mock()
        monkeypatch.setattr(
            selector,
            "get_payment_link_distributions",
            get_distributions,
        )

        selector.get_active_processing_payment_link_distributions()

        get_distributions.assert_called_once_with(
            statuses=[
                PaymentLinkDistribution.Status.QUEUED,
                PaymentLinkDistribution.Status.PROCESSING,
            ],
            organization_id=None,
            context_id=None,
        )

    def test_delivered_selector_passes_delivery_date_range(
        self,
        monkeypatch,
    ):
        get_distributions = Mock()
        monkeypatch.setattr(
            selector,
            "get_payment_link_distributions",
            get_distributions,
        )
        delivered_after = timezone.now() - timedelta(days=2)
        delivered_before = timezone.now()

        selector.get_delivered_payment_link_distributions(
            delivered_after=delivered_after,
            delivered_before=delivered_before,
        )

        get_distributions.assert_called_once_with(
            status=PaymentLinkDistribution.Status.DELIVERED,
            organization_id=None,
            context_id=None,
            delivered_after=delivered_after,
            delivered_before=delivered_before,
        )

    def test_failed_selector_passes_failure_date_range(
        self,
        monkeypatch,
    ):
        get_distributions = Mock()
        monkeypatch.setattr(
            selector,
            "get_payment_link_distributions",
            get_distributions,
        )
        failed_after = timezone.now() - timedelta(days=1)
        failed_before = timezone.now()

        selector.get_failed_payment_link_distributions(
            failed_after=failed_after,
            failed_before=failed_before,
        )

        get_distributions.assert_called_once_with(
            status=PaymentLinkDistribution.Status.FAILED,
            organization_id=None,
            context_id=None,
            failed_after=failed_after,
            failed_before=failed_before,
        )

    def test_terminal_selector_uses_all_terminal_statuses(
        self,
        monkeypatch,
    ):
        get_distributions = Mock()
        monkeypatch.setattr(
            selector,
            "get_payment_link_distributions",
            get_distributions,
        )

        selector.get_terminal_payment_link_distributions()

        get_distributions.assert_called_once_with(
            statuses=list(
                selector.PAYMENT_LINK_DISTRIBUTION_TERMINAL_STATUSES
            ),
            organization_id=None,
            context_id=None,
        )

    def test_retryable_selector_delegates_to_failed_selector(
        self,
        monkeypatch,
    ):
        expected = Mock(spec=QuerySet)
        get_failed = Mock(return_value=expected)
        monkeypatch.setattr(
            selector,
            "get_failed_payment_link_distributions",
            get_failed,
        )

        result = selector.get_retryable_payment_link_distributions(
            organization_id="organization-id",
            context_id="context-id",
        )

        assert result is expected
        get_failed.assert_called_once_with(
            organization_id="organization-id",
            context_id="context-id",
        )

    def test_scheduled_selector_filters_pending_and_queued_records(
        self,
        monkeypatch,
    ):
        get_distributions = Mock()
        monkeypatch.setattr(
            selector,
            "get_payment_link_distributions",
            get_distributions,
        )

        selector.get_scheduled_payment_link_distributions()

        get_distributions.assert_called_once_with(
            organization_id=None,
            context_id=None,
            has_scheduled_time=True,
            statuses=[
                PaymentLinkDistribution.Status.PENDING,
                PaymentLinkDistribution.Status.QUEUED,
            ],
        )

    def test_scheduled_selector_applies_due_time(self, monkeypatch):
        expected = Mock(spec=QuerySet)
        get_distributions = Mock(return_value=expected)
        monkeypatch.setattr(
            selector,
            "get_payment_link_distributions",
            get_distributions,
        )
        due_at = timezone.now()

        result = selector.get_scheduled_payment_link_distributions(
            due_at=due_at
        )

        assert result is expected
        expected.filter.assert_called_once_with(
            scheduled_at__lte=due_at
        )


class TestPaymentLinkDistributionAttemptSelectors:
    def test_attempts_are_ordered_by_attempt_number(
        self,
        queryset,
        identifiers,
    ):
        result = selector.get_payment_link_distribution_attempts(
            identifiers["share_id"]
        )

        assert result is queryset
        queryset.filter.assert_called_once_with(
            share_id=identifiers["share_id"]
        )
        queryset.order_by.assert_called_once_with("attempt_number")

    def test_latest_attempt_is_ordered_descending(
        self,
        queryset,
        identifiers,
    ):
        expected = Mock(spec=PaymentLinkDistribution)
        queryset.first.return_value = expected

        result = selector.get_latest_payment_link_distribution_attempt(
            identifiers["share_id"]
        )

        assert result is expected
        queryset.filter.assert_called_once_with(
            share_id=identifiers["share_id"]
        )
        queryset.order_by.assert_called_once_with("-attempt_number")
        queryset.first.assert_called_once_with()

    def test_latest_attempt_returns_none_when_no_attempt_exists(
        self,
        queryset,
        identifiers,
    ):
        queryset.first.return_value = None

        result = selector.get_latest_payment_link_distribution_attempt(
            identifiers["share_id"]
        )

        assert result is None

    def test_next_attempt_number_starts_at_one_when_no_attempt_exists(
        self,
        monkeypatch,
        identifiers,
    ):
        latest_attempt = Mock(return_value=None)
        monkeypatch.setattr(
            selector,
            "get_latest_payment_link_distribution_attempt",
            latest_attempt,
        )

        result = selector.get_next_payment_link_distribution_attempt_number(
            identifiers["share_id"]
        )

        assert result == 1
        latest_attempt.assert_called_once_with(
            identifiers["share_id"]
        )

    def test_next_attempt_number_increments_latest_attempt(
        self,
        monkeypatch,
        identifiers,
    ):
        latest_attempt = Mock(
            return_value=Mock(attempt_number=4)
        )
        monkeypatch.setattr(
            selector,
            "get_latest_payment_link_distribution_attempt",
            latest_attempt,
        )

        result = selector.get_next_payment_link_distribution_attempt_number(
            identifiers["share_id"]
        )

        assert result == 5
        latest_attempt.assert_called_once_with(
            identifiers["share_id"]
        )


class TestPaymentLinkDistributionAggregateSelectors:
    def test_count_uses_all_supplied_scope_filters(
        self,
        monkeypatch,
        identifiers,
    ):
        manager = Mock()
        query = Mock()
        query.filter.return_value = query
        query.count.return_value = 7
        manager.all.return_value = query

        monkeypatch.setattr(
            PaymentLinkDistribution,
            "objects",
            manager,
        )

        result = selector.get_payment_link_distribution_count(
            share_id=identifiers["share_id"],
            payment_link_id=identifiers["payment_link_id"],
            organization_id=identifiers["organization_id"],
            context_id=identifiers["context_id"],
            status=PaymentLinkDistribution.Status.FAILED,
            distribution_type=PaymentLinkDistribution.DistributionType.RETRY,
        )

        assert result == 7
        query.filter.assert_any_call(
            share_id=identifiers["share_id"]
        )
        query.filter.assert_any_call(
            share__payment_link_id=identifiers["payment_link_id"]
        )
        query.filter.assert_any_call(
            share__payment_link__organization_id=identifiers[
                "organization_id"
            ]
        )
        query.filter.assert_any_call(
            share__payment_link__context_id=identifiers["context_id"]
        )
        query.filter.assert_any_call(
            status=PaymentLinkDistribution.Status.FAILED
        )
        query.filter.assert_any_call(
            distribution_type=PaymentLinkDistribution.DistributionType.RETRY
        )
        query.count.assert_called_once_with()

    def test_count_without_filters_counts_all_distributions(
        self,
        monkeypatch,
    ):
        manager = Mock()
        query = Mock()
        query.count.return_value = 12
        manager.all.return_value = query

        monkeypatch.setattr(
            PaymentLinkDistribution,
            "objects",
            manager,
        )

        result = selector.get_payment_link_distribution_count()

        assert result == 12
        manager.all.assert_called_once_with()
        query.filter.assert_not_called()

    def test_exists_returns_false_without_identifiers(
        self,
        monkeypatch,
    ):
        manager = Mock()
        monkeypatch.setattr(
            PaymentLinkDistribution,
            "objects",
            manager,
        )

        result = selector.payment_link_distribution_exists()

        assert result is False
        manager.all.assert_not_called()

    def test_exists_applies_all_supplied_identifiers(
        self,
        monkeypatch,
        identifiers,
    ):
        manager = Mock()
        query = Mock()
        query.filter.return_value = query
        query.exists.return_value = True
        manager.all.return_value = query

        monkeypatch.setattr(
            PaymentLinkDistribution,
            "objects",
            manager,
        )

        result = selector.payment_link_distribution_exists(
            distribution_id=identifiers["distribution_id"],
            share_id=identifiers["share_id"],
            idempotency_key="idempotency-key",
            provider_reference="provider-reference",
        )

        assert result is True
        query.filter.assert_any_call(
            pk=identifiers["distribution_id"]
        )
        query.filter.assert_any_call(
            share_id=identifiers["share_id"]
        )
        query.filter.assert_any_call(
            idempotency_key="idempotency-key"
        )
        query.filter.assert_any_call(
            provider_reference="provider-reference"
        )
        query.exists.assert_called_once_with()

    def test_exists_returns_false_when_no_record_matches(
        self,
        monkeypatch,
        identifiers,
    ):
        manager = Mock()
        query = Mock()
        query.filter.return_value = query
        query.exists.return_value = False
        manager.all.return_value = query

        monkeypatch.setattr(
            PaymentLinkDistribution,
            "objects",
            manager,
        )

        result = selector.payment_link_distribution_exists(
            distribution_id=identifiers["distribution_id"]
        )

        assert result is False


class TestPaymentLinkDistributionSpecializedSelectors:
    def test_with_errors_delegates_to_general_selector(
        self,
        monkeypatch,
    ):
        expected = Mock(spec=QuerySet)
        get_distributions = Mock(return_value=expected)
        monkeypatch.setattr(
            selector,
            "get_payment_link_distributions",
            get_distributions,
        )

        result = selector.get_payment_link_distributions_with_errors(
            organization_id="organization-id",
            context_id="context-id",
        )

        assert result is expected
        get_distributions.assert_called_once_with(
            organization_id="organization-id",
            context_id="context-id",
            has_error=True,
        )

    def test_by_provider_delegates_to_general_selector(
        self,
        monkeypatch,
    ):
        expected = Mock(spec=QuerySet)
        get_distributions = Mock(return_value=expected)
        monkeypatch.setattr(
            selector,
            "get_payment_link_distributions",
            get_distributions,
        )

        result = selector.get_payment_link_distributions_by_provider(
            "provider-a",
            organization_id="organization-id",
            context_id="context-id",
        )

        assert result is expected
        get_distributions.assert_called_once_with(
            provider="provider-a",
            organization_id="organization-id",
            context_id="context-id",
        )

    def test_created_between_uses_inclusive_datetime_boundaries(
        self,
        monkeypatch,
    ):
        get_distributions = Mock()
        monkeypatch.setattr(
            selector,
            "get_payment_link_distributions",
            get_distributions,
        )
        start = timezone.now() - timedelta(days=7)
        end = timezone.now()

        selector.get_payment_link_distributions_created_between(
            start,
            end,
            organization_id="organization-id",
            context_id="context-id",
        )

        get_distributions.assert_called_once_with(
            created_after=start,
            created_before=end,
            organization_id="organization-id",
            context_id="context-id",
        )

    def test_updated_since_uses_inclusive_updated_boundary(
        self,
        monkeypatch,
    ):
        get_distributions = Mock()
        monkeypatch.setattr(
            selector,
            "get_payment_link_distributions",
            get_distributions,
        )
        since = timezone.now() - timedelta(hours=2)

        selector.get_payment_link_distributions_updated_since(
            since,
            organization_id="organization-id",
            context_id="context-id",
        )

        get_distributions.assert_called_once_with(
            updated_after=since,
            organization_id="organization-id",
            context_id="context-id",
        )


class TestPaymentLinkDistributionLockingSelectors:
    def test_for_update_uses_row_lock_and_related_selection(
        self,
        monkeypatch,
    ):
        manager = Mock()
        query = Mock(spec=QuerySet)
        query.select_related.return_value = query
        query.filter.return_value = query
        manager.select_for_update.return_value = query

        monkeypatch.setattr(
            PaymentLinkDistribution,
            "objects",
            manager,
        )

        result = selector.get_payment_link_distributions_for_update()

        assert result is query
        manager.select_for_update.assert_called_once_with()
        query.select_related.assert_called_once_with(
            "share",
            "share__payment_link",
        )

    def test_for_update_applies_share_organization_and_id_filters(
        self,
        monkeypatch,
        identifiers,
    ):
        manager = Mock()
        query = Mock(spec=QuerySet)
        query.select_related.return_value = query
        query.filter.return_value = query
        manager.select_for_update.return_value = query

        monkeypatch.setattr(
            PaymentLinkDistribution,
            "objects",
            manager,
        )

        result = selector.get_payment_link_distributions_for_update(
            share_id=identifiers["share_id"],
            organization_id=identifiers["organization_id"],
            distribution_ids=[
                identifiers["distribution_id"],
            ],
        )

        assert result is query
        query.filter.assert_any_call(
            share_id=identifiers["share_id"]
        )
        query.filter.assert_any_call(
            share__payment_link__organization_id=identifiers[
                "organization_id"
            ]
        )
        query.filter.assert_any_call(
            pk__in=[identifiers["distribution_id"]]
        )

    def test_for_update_with_empty_distribution_ids_returns_empty_filter(
        self,
        monkeypatch,
    ):
        manager = Mock()
        query = Mock(spec=QuerySet)
        query.select_related.return_value = query
        query.filter.return_value = query
        manager.select_for_update.return_value = query

        monkeypatch.setattr(
            PaymentLinkDistribution,
            "objects",
            manager,
        )

        result = selector.get_payment_link_distributions_for_update(
            distribution_ids=[]
        )

        assert result is query
        query.filter.assert_called_once_with(pk__in=[])

    def test_single_for_update_delegates_to_multiple_row_lock_selector(
        self,
        monkeypatch,
    ):
        expected = Mock(spec=QuerySet)
        expected.first.return_value = Mock(spec=PaymentLinkDistribution)
        get_for_update = Mock(return_value=expected)
        monkeypatch.setattr(
            selector,
            "get_payment_link_distributions_for_update",
            get_for_update,
        )
        distribution_id = uuid4()

        result = selector.get_payment_link_distribution_for_update(
            distribution_id,
            share_id="share-id",
            organization_id="organization-id",
        )

        assert result is expected.first.return_value
        get_for_update.assert_called_once_with(
            share_id="share-id",
            organization_id="organization-id",
            distribution_ids=[distribution_id],
        )
        expected.first.assert_called_once_with()

    def test_single_for_update_returns_none_when_not_found(
        self,
        monkeypatch,
    ):
        queryset = Mock(spec=QuerySet)
        queryset.first.return_value = None
        monkeypatch.setattr(
            selector,
            "get_payment_link_distributions_for_update",
            Mock(return_value=queryset),
        )

        result = selector.get_payment_link_distribution_for_update(
            uuid4()
        )

        assert result is None


class TestPaymentLinkDistributionSelectorConstants:
    def test_ordering_fields_include_expected_safe_fields(self):
        expected_fields = {
            "created_at",
            "-created_at",
            "updated_at",
            "-updated_at",
            "scheduled_at",
            "-scheduled_at",
            "attempt_number",
            "-attempt_number",
            "status",
            "-status",
            "distribution_type",
            "-distribution_type",
            "provider",
            "-provider",
        }

        assert expected_fields.issubset(
            selector.PAYMENT_LINK_DISTRIBUTION_ORDERING_FIELDS
        )

    def test_search_fields_match_searchable_distribution_attributes(self):
        assert selector.PAYMENT_LINK_DISTRIBUTION_SEARCH_FIELDS == (
            "destination",
            "provider",
            "provider_reference",
            "error_code",
            "error_message",
        )

    def test_terminal_statuses_include_delivered_failed_and_cancelled(self):
        assert selector.PAYMENT_LINK_DISTRIBUTION_TERMINAL_STATUSES == (
            PaymentLinkDistribution.Status.DELIVERED,
            PaymentLinkDistribution.Status.FAILED,
            PaymentLinkDistribution.Status.CANCELLED,
        )