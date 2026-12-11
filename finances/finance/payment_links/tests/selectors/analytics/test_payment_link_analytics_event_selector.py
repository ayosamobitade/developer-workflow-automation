from __future__ import annotations

import uuid
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

import pytest
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_links.models.analytics.payment_link_analytics_event import (
    PaymentLinkAnalyticsEvent,
)
from core.finance.payment_links.selectors.analytics.payment_link_analytics_event_selector import (
    PaymentLinkAnalyticsEventSelector,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def organization_id():
    return uuid.uuid4()


@pytest.fixture
def other_organization_id():
    return uuid.uuid4()


@pytest.fixture
def context_id():
    return uuid.uuid4()


@pytest.fixture
def actor_id():
    return uuid.uuid4()


@pytest.fixture
def request_id():
    return uuid.uuid4()


@pytest.fixture
def payment_link_factory(db):
    """
    Create payment links using the project's model factory when available.

    The fallback deliberately constructs the supplied PaymentLink model
    directly so selector tests do not depend on an unrelated factory.
    """
    from core.finance.payment_links.models.core.payment_link import PaymentLink

    def create_payment_link(
        organization_id,
        *,
        context_id=None,
        name=None,
    ):
        return PaymentLink.objects.create(
            organization_id=organization_id,
            context_id=context_id,
            name=name or f"Test payment link {uuid.uuid4().hex[:8]}",
            title=name or "Test payment link",
            slug=f"test-{uuid.uuid4().hex[:12]}",
            amount_type=PaymentLink.AmountType.FIXED,
            amount=Decimal("100.00"),
            currency="NGN",
            status=PaymentLink.Status.ACTIVE,
            is_active=True,
            is_public=True,
        )

    return create_payment_link


@pytest.fixture
def event_factory(db, payment_link_factory):
    def create_event(
        organization_id,
        *,
        payment_link=None,
        context_id=None,
        event_type=PaymentLinkAnalyticsEvent.EventType.VIEW,
        source=PaymentLinkAnalyticsEvent.Source.WEB,
        device_type=PaymentLinkAnalyticsEvent.DeviceType.DESKTOP,
        occurred_at=None,
        **kwargs,
    ):
        if payment_link is None:
            payment_link = payment_link_factory(
                organization_id,
                context_id=context_id,
            )

        defaults = {
            "payment_link": payment_link,
            "organization_id": organization_id,
            "context_id": context_id,
            "event_type": event_type,
            "source": source,
            "device_type": device_type,
            "occurred_at": occurred_at or timezone.now(),
        }
        defaults.update(kwargs)

        return PaymentLinkAnalyticsEvent.objects.create(**defaults)

    return create_event


@pytest.fixture
def selector_events(
    event_factory,
    organization_id,
    other_organization_id,
    context_id,
):
    now = timezone.now()
    link_one = event_factory(
        organization_id,
        context_id=context_id,
        event_type=PaymentLinkAnalyticsEvent.EventType.VIEW,
        occurred_at=now - timedelta(minutes=5),
        visitor_id="visitor-one",
        session_key="session-one",
        country_code="NG",
        device_type=PaymentLinkAnalyticsEvent.DeviceType.MOBILE,
        browser_name="Chrome",
        operating_system="Android",
        is_unique_visitor=True,
    )
    link_two = event_factory(
        organization_id,
        context_id=context_id,
        event_type=PaymentLinkAnalyticsEvent.EventType.PAYMENT_SUCCEEDED,
        source=PaymentLinkAnalyticsEvent.Source.API,
        occurred_at=now - timedelta(minutes=3),
        visitor_id="visitor-one",
        session_key="session-one",
        actor_id=uuid.uuid4(),
        is_authenticated=True,
        amount=Decimal("250.0000"),
        currency="NGN",
        duration_ms=1200,
        country_code="NG",
        device_type=PaymentLinkAnalyticsEvent.DeviceType.DESKTOP,
    )
    internal_event = event_factory(
        organization_id,
        context_id=context_id,
        event_type=PaymentLinkAnalyticsEvent.EventType.CLICK,
        occurred_at=now - timedelta(minutes=2),
        is_internal=True,
        visitor_id="internal-visitor",
    )
    other_context_event = event_factory(
        organization_id,
        context_id=uuid.uuid4(),
        event_type=PaymentLinkAnalyticsEvent.EventType.SHARE,
        occurred_at=now - timedelta(minutes=1),
    )
    other_organization_event = event_factory(
        other_organization_id,
        event_type=PaymentLinkAnalyticsEvent.EventType.VIEW,
    )

    return {
        "link_one": link_one,
        "link_two": link_two,
        "internal": internal_event,
        "other_context": other_context_event,
        "other_organization": other_organization_event,
        "now": now,
    }


class TestBaseQuerysets:
    def test_base_queryset_returns_all_events(self, selector_events):
        queryset = PaymentLinkAnalyticsEventSelector.base_queryset()

        assert isinstance(queryset, QuerySet)
        assert queryset.count() == 5

    def test_optimized_queryset_selects_payment_link(self, selector_events):
        queryset = PaymentLinkAnalyticsEventSelector.optimized_queryset()

        assert "payment_link" in queryset.query.select_related

    def test_for_organization_scopes_results(
        self,
        selector_events,
        organization_id,
    ):
        events = PaymentLinkAnalyticsEventSelector.for_organization(
            organization_id
        )

        assert events.count() == 4
        assert all(
            event.organization_id == organization_id
            for event in events
        )

    def test_for_organization_excludes_internal_events_when_requested(
        self,
        selector_events,
        organization_id,
    ):
        events = PaymentLinkAnalyticsEventSelector.for_organization(
            organization_id,
            include_internal=False,
        )

        assert events.count() == 3
        assert not events.filter(is_internal=True).exists()

    def test_for_organization_can_skip_related_loading(
        self,
        selector_events,
        organization_id,
    ):
        queryset = PaymentLinkAnalyticsEventSelector.for_organization(
            organization_id,
            include_related=False,
        )

        assert queryset.query.select_related is False

    def test_for_context_filters_organization_and_context(
        self,
        selector_events,
        organization_id,
        context_id,
    ):
        events = PaymentLinkAnalyticsEventSelector.for_context(
            organization_id,
            context_id,
        )

        assert set(events.values_list("pk", flat=True)) == {
            selector_events["link_one"].pk,
            selector_events["link_two"].pk,
            selector_events["internal"].pk,
        }

    def test_for_context_supports_null_context(
        self,
        event_factory,
        organization_id,
    ):
        event = event_factory(organization_id, context_id=None)

        events = PaymentLinkAnalyticsEventSelector.for_context(
            organization_id,
            None,
        )

        assert list(events) == [event]

    def test_for_payment_link_filters_by_organization_and_link(
        self,
        selector_events,
        organization_id,
    ):
        event = selector_events["link_one"]

        events = PaymentLinkAnalyticsEventSelector.for_payment_link(
            organization_id,
            event.payment_link_id,
        )

        assert list(events) == [event]

    def test_for_payment_link_does_not_return_other_organizations(
        self,
        selector_events,
        other_organization_id,
    ):
        event = selector_events["link_one"]

        events = PaymentLinkAnalyticsEventSelector.for_payment_link(
            other_organization_id,
            event.payment_link_id,
        )

        assert not events.exists()


class TestSingleEventLookups:
    def test_get_by_id_returns_event_in_organization(
        self,
        selector_events,
        organization_id,
    ):
        event = selector_events["link_one"]

        result = PaymentLinkAnalyticsEventSelector.get_by_id(
            organization_id,
            event.pk,
        )

        assert result == event

    def test_get_by_id_returns_none_for_wrong_organization(
        self,
        selector_events,
        other_organization_id,
    ):
        event = selector_events["link_one"]

        result = PaymentLinkAnalyticsEventSelector.get_by_id(
            other_organization_id,
            event.pk,
        )

        assert result is None

    def test_get_by_id_returns_none_for_unknown_id(self, organization_id):
        result = PaymentLinkAnalyticsEventSelector.get_by_id(
            organization_id,
            uuid.uuid4(),
        )

        assert result is None

    def test_get_by_deduplication_key_is_organization_scoped(
        self,
        event_factory,
        organization_id,
        other_organization_id,
    ):
        event = event_factory(
            organization_id,
            deduplication_key="event-key-001",
        )

        result = PaymentLinkAnalyticsEventSelector.get_by_deduplication_key(
            organization_id,
            "event-key-001",
        )
        wrong_tenant_result = (
            PaymentLinkAnalyticsEventSelector.get_by_deduplication_key(
                other_organization_id,
                "event-key-001",
            )
        )

        assert result == event
        assert wrong_tenant_result is None

    def test_get_by_request_id_returns_matching_events(
        self,
        event_factory,
        organization_id,
        request_id,
    ):
        first = event_factory(organization_id, request_id=request_id)
        second = event_factory(
            organization_id,
            event_type=PaymentLinkAnalyticsEvent.EventType.CLICK,
            request_id=request_id,
        )
        event_factory(organization_id, request_id=uuid.uuid4())

        results = PaymentLinkAnalyticsEventSelector.get_by_request_id(
            organization_id,
            request_id,
        )

        assert set(results) == {first, second}


class TestFilterEvents:
    def test_filter_events_applies_all_supported_filters(
        self,
        event_factory,
        organization_id,
        context_id,
        actor_id,
        request_id,
    ):
        occurred_at = timezone.now() - timedelta(hours=1)
        event = event_factory(
            organization_id,
            context_id=context_id,
            event_type=PaymentLinkAnalyticsEvent.EventType.PAYMENT_SUCCEEDED,
            source=PaymentLinkAnalyticsEvent.Source.API,
            device_type=PaymentLinkAnalyticsEvent.DeviceType.DESKTOP,
            actor_id=actor_id,
            request_id=request_id,
            visitor_id="visitor-filter",
            session_key="session-filter",
            country_code="NG",
            browser_name="Chrome",
            operating_system="Linux",
            is_authenticated=True,
            is_unique_visitor=True,
            is_internal=False,
            amount=Decimal("125.5000"),
            occurred_at=occurred_at,
        )

        results = PaymentLinkAnalyticsEventSelector.filter_events(
            organization_id,
            context_id=context_id,
            payment_link_id=event.payment_link_id,
            event_types=[PaymentLinkAnalyticsEvent.EventType.PAYMENT_SUCCEEDED],
            sources=[PaymentLinkAnalyticsEvent.Source.API],
            device_types=[PaymentLinkAnalyticsEvent.DeviceType.DESKTOP],
            actor_id=actor_id,
            visitor_id="visitor-filter",
            session_key="session-filter",
            request_id=request_id,
            country_code="ng",
            browser_name=" chrome ",
            operating_system=" linux ",
            is_authenticated=True,
            is_unique_visitor=True,
            is_internal=False,
            has_monetary_value=True,
            occurred_after=occurred_at - timedelta(minutes=1),
            occurred_before=occurred_at + timedelta(minutes=1),
            minimum_amount=Decimal("100.00"),
            maximum_amount=Decimal("150.00"),
        )

        assert list(results) == [event]

    def test_filter_events_returns_empty_for_empty_event_types(
        self,
        selector_events,
        organization_id,
    ):
        results = PaymentLinkAnalyticsEventSelector.filter_events(
            organization_id,
            event_types=[],
        )

        assert not results.exists()

    def test_filter_events_returns_empty_for_empty_sources(
        self,
        selector_events,
        organization_id,
    ):
        results = PaymentLinkAnalyticsEventSelector.filter_events(
            organization_id,
            sources=[],
        )

        assert not results.exists()

    def test_filter_events_returns_empty_for_empty_device_types(
        self,
        selector_events,
        organization_id,
    ):
        results = PaymentLinkAnalyticsEventSelector.filter_events(
            organization_id,
            device_types=[],
        )

        assert not results.exists()

    def test_filter_events_filters_events_without_monetary_value(
        self,
        selector_events,
        organization_id,
    ):
        results = PaymentLinkAnalyticsEventSelector.filter_events(
            organization_id,
            has_monetary_value=False,
        )

        assert results.count() == 3
        assert not results.filter(amount__isnull=False).exists()

    def test_filter_events_filters_events_with_monetary_value(
        self,
        selector_events,
        organization_id,
    ):
        results = PaymentLinkAnalyticsEventSelector.filter_events(
            organization_id,
            has_monetary_value=True,
        )

        assert list(results) == [selector_events["link_two"]]

    def test_filter_events_supports_custom_ordering(
        self,
        event_factory,
        organization_id,
    ):
        older = event_factory(
            organization_id,
            occurred_at=timezone.now() - timedelta(hours=2),
        )
        newer = event_factory(
            organization_id,
            occurred_at=timezone.now() - timedelta(hours=1),
        )

        results = PaymentLinkAnalyticsEventSelector.filter_events(
            organization_id,
            ordering=("occurred_at",),
        )

        assert list(results) == [older, newer]

    def test_filter_events_defaults_to_newest_first(
        self,
        selector_events,
        organization_id,
    ):
        results = list(
            PaymentLinkAnalyticsEventSelector.filter_events(
                organization_id
            )
        )

        assert results == sorted(
            results,
            key=lambda event: (event.occurred_at, event.created_at),
            reverse=True,
        )


class TestDateAndRecentSelectors:
    def test_in_date_range_includes_boundaries(
        self,
        event_factory,
        organization_id,
    ):
        start = timezone.now() - timedelta(hours=2)
        end = timezone.now() - timedelta(hours=1)
        first = event_factory(organization_id, occurred_at=start)
        event_factory(
            organization_id,
            occurred_at=start - timedelta(seconds=1),
        )
        middle = event_factory(
            organization_id,
            occurred_at=start + timedelta(minutes=30),
        )
        last = event_factory(organization_id, occurred_at=end)
        event_factory(
            organization_id,
            occurred_at=end + timedelta(seconds=1),
        )

        results = PaymentLinkAnalyticsEventSelector.in_date_range(
            organization_id,
            start,
            end,
        )

        assert set(results) == {first, middle, last}

    def test_in_date_range_can_filter_link_and_context(
        self,
        event_factory,
        organization_id,
        context_id,
    ):
        link = event_factory(
            organization_id,
            context_id=context_id,
        ).payment_link
        expected = event_factory(
            organization_id,
            payment_link=link,
            context_id=context_id,
        )
        event_factory(organization_id, context_id=context_id)
        event_factory(organization_id, payment_link=link, context_id=None)

        results = PaymentLinkAnalyticsEventSelector.in_date_range(
            organization_id,
            timezone.now() - timedelta(days=1),
            timezone.now() + timedelta(days=1),
            payment_link_id=link.pk,
            context_id=context_id,
        )

        assert list(results) == [expected]

    def test_today_returns_only_events_from_current_local_day(
        self,
        event_factory,
        organization_id,
    ):
        now = timezone.localtime()
        today_event = event_factory(organization_id, occurred_at=now)
        yesterday_event = event_factory(
            organization_id,
            occurred_at=now - timedelta(days=1),
        )

        results = PaymentLinkAnalyticsEventSelector.today(organization_id)

        assert today_event in results
        assert yesterday_event not in results

    def test_today_can_filter_by_payment_link(
        self,
        event_factory,
        organization_id,
    ):
        link = event_factory(organization_id).payment_link
        expected = event_factory(organization_id, payment_link=link)
        event_factory(organization_id)

        results = PaymentLinkAnalyticsEventSelector.today(
            organization_id,
            payment_link_id=link.pk,
        )

        assert list(results) == [expected]

    def test_recent_applies_default_limit(
        self,
        event_factory,
        organization_id,
    ):
        events = [
            event_factory(
                organization_id,
                occurred_at=timezone.now() + timedelta(seconds=index),
            )
            for index in range(5)
        ]

        results = list(
            PaymentLinkAnalyticsEventSelector.recent(
                organization_id,
                limit=3,
            )
        )

        assert len(results) == 3
        assert results == sorted(
            events,
            key=lambda event: (event.occurred_at, event.created_at),
            reverse=True,
        )[:3]

    def test_recent_filters_event_types_and_link(
        self,
        event_factory,
        organization_id,
    ):
        link = event_factory(organization_id).payment_link
        expected = event_factory(
            organization_id,
            payment_link=link,
            event_type=PaymentLinkAnalyticsEvent.EventType.PAYMENT_SUCCEEDED,
        )
        event_factory(
            organization_id,
            payment_link=link,
            event_type=PaymentLinkAnalyticsEvent.EventType.VIEW,
        )
        event_factory(
            organization_id,
            event_type=PaymentLinkAnalyticsEvent.EventType.PAYMENT_SUCCEEDED,
        )

        results = PaymentLinkAnalyticsEventSelector.recent(
            organization_id,
            payment_link_id=link.pk,
            event_types=[
                PaymentLinkAnalyticsEvent.EventType.PAYMENT_SUCCEEDED
            ],
        )

        assert list(results) == [expected]

    def test_recent_empty_event_types_returns_empty_queryset(
        self,
        selector_events,
        organization_id,
    ):
        results = PaymentLinkAnalyticsEventSelector.recent(
            organization_id,
            event_types=[],
        )

        assert not results.exists()

    def test_recent_negative_limit_returns_empty_queryset(
        self,
        selector_events,
        organization_id,
    ):
        results = PaymentLinkAnalyticsEventSelector.recent(
            organization_id,
            limit=-1,
        )

        assert list(results) == []


class TestEventCategorySelectors:
    @pytest.mark.parametrize(
        ("method_name", "event_type"),
        [
            ("views", PaymentLinkAnalyticsEvent.EventType.VIEW),
            (
                "conversion_events",
                PaymentLinkAnalyticsEvent.EventType.PAYMENT_SUCCEEDED,
            ),
            (
                "payment_events",
                PaymentLinkAnalyticsEvent.EventType.PAYMENT_FAILED,
            ),
            (
                "successful_payments",
                PaymentLinkAnalyticsEvent.EventType.PAYMENT_SUCCEEDED,
            ),
            (
                "failed_payments",
                PaymentLinkAnalyticsEvent.EventType.PAYMENT_FAILED,
            ),
        ],
    )
    def test_category_selectors_return_expected_event_types(
        self,
        event_factory,
        organization_id,
        method_name,
        event_type,
    ):
        expected = event_factory(
            organization_id,
            event_type=event_type,
        )
        event_factory(
            organization_id,
            event_type=PaymentLinkAnalyticsEvent.EventType.OTHER,
        )

        method = getattr(PaymentLinkAnalyticsEventSelector, method_name)
        results = method(organization_id)

        assert list(results) == [expected]

    def test_engagement_events_returns_all_engagement_types(
        self,
        event_factory,
        organization_id,
    ):
        engagement_types = (
            PaymentLinkAnalyticsEvent.EventType.VIEW,
            PaymentLinkAnalyticsEvent.EventType.CLICK,
            PaymentLinkAnalyticsEvent.EventType.SHARE,
            PaymentLinkAnalyticsEvent.EventType.COPY,
            PaymentLinkAnalyticsEvent.EventType.REDIRECT,
            PaymentLinkAnalyticsEvent.EventType.DOWNLOAD,
        )
        expected = {
            event_factory(organization_id, event_type=event_type)
            for event_type in engagement_types
        }
        event_factory(
            organization_id,
            event_type=PaymentLinkAnalyticsEvent.EventType.OTHER,
        )

        results = PaymentLinkAnalyticsEventSelector.engagement_events(
            organization_id
        )

        assert set(results) == expected

    def test_category_selectors_exclude_internal_by_default(
        self,
        event_factory,
        organization_id,
    ):
        event_factory(
            organization_id,
            event_type=PaymentLinkAnalyticsEvent.EventType.VIEW,
        )
        event_factory(
            organization_id,
            event_type=PaymentLinkAnalyticsEvent.EventType.VIEW,
            is_internal=True,
        )

        results = PaymentLinkAnalyticsEventSelector.views(organization_id)

        assert results.count() == 1
        assert not results.filter(is_internal=True).exists()

    def test_category_selectors_can_include_internal_events(
        self,
        event_factory,
        organization_id,
    ):
        event_factory(
            organization_id,
            event_type=PaymentLinkAnalyticsEvent.EventType.VIEW,
        )
        event_factory(
            organization_id,
            event_type=PaymentLinkAnalyticsEvent.EventType.VIEW,
            is_internal=True,
        )

        results = PaymentLinkAnalyticsEventSelector.views(
            organization_id,
            include_internal=True,
        )

        assert results.count() == 2

    def test_anonymous_events_require_no_actor_and_no_authentication(
        self,
        event_factory,
        organization_id,
    ):
        anonymous = event_factory(organization_id)
        event_factory(
            organization_id,
            actor_id=uuid.uuid4(),
            is_authenticated=False,
        )
        event_factory(
            organization_id,
            is_authenticated=True,
        )

        results = PaymentLinkAnalyticsEventSelector.anonymous_events(
            organization_id
        )

        assert list(results) == [anonymous]

    def test_authenticated_events_filter_by_authentication(
        self,
        event_factory,
        organization_id,
    ):
        authenticated = event_factory(
            organization_id,
            actor_id=uuid.uuid4(),
            is_authenticated=True,
        )
        event_factory(organization_id, is_authenticated=False)

        results = PaymentLinkAnalyticsEventSelector.authenticated_events(
            organization_id
        )

        assert list(results) == [authenticated]

    def test_unique_visitor_events_filter_unique_flag(
        self,
        event_factory,
        organization_id,
    ):
        unique_event = event_factory(
            organization_id,
            is_unique_visitor=True,
        )
        event_factory(organization_id, is_unique_visitor=False)

        results = PaymentLinkAnalyticsEventSelector.unique_visitor_events(
            organization_id
        )

        assert list(results) == [unique_event]


class TestVisitorAndActorSelectors:
    def test_events_for_visitor_filters_visitor_and_optional_link(
        self,
        event_factory,
        organization_id,
    ):
        link = event_factory(
            organization_id,
            visitor_id="visitor-123",
        ).payment_link
        expected = event_factory(
            organization_id,
            payment_link=link,
            visitor_id="visitor-123",
        )
        event_factory(
            organization_id,
            visitor_id="visitor-123",
        )
        event_factory(
            organization_id,
            payment_link=link,
            visitor_id="another-visitor",
        )

        results = PaymentLinkAnalyticsEventSelector.events_for_visitor(
            organization_id,
            "visitor-123",
            payment_link_id=link.pk,
        )

        assert set(results) == {
            event
            for event in results
            if event.payment_link_id == link.pk
        }
        assert expected in results
        assert results.count() == 2

    def test_events_for_session_filters_by_session_key(
        self,
        event_factory,
        organization_id,
    ):
        expected = event_factory(
            organization_id,
            session_key="session-123",
        )
        event_factory(organization_id, session_key="session-456")

        results = PaymentLinkAnalyticsEventSelector.events_for_session(
            organization_id,
            "session-123",
        )

        assert list(results) == [expected]

    def test_events_for_actor_filters_by_actor_id(
        self,
        event_factory,
        organization_id,
        actor_id,
    ):
        expected = event_factory(
            organization_id,
            actor_id=actor_id,
        )
        event_factory(organization_id, actor_id=uuid.uuid4())

        results = PaymentLinkAnalyticsEventSelector.events_for_actor(
            organization_id,
            actor_id,
        )

        assert list(results) == [expected]


class TestSourceDeviceAndLocationSelectors:
    def test_events_from_source_filters_source_and_optional_link(
        self,
        event_factory,
        organization_id,
    ):
        link = event_factory(
            organization_id,
            source=PaymentLinkAnalyticsEvent.Source.API,
        ).payment_link
        expected = event_factory(
            organization_id,
            payment_link=link,
            source=PaymentLinkAnalyticsEvent.Source.API,
        )
        event_factory(
            organization_id,
            payment_link=link,
            source=PaymentLinkAnalyticsEvent.Source.WEB,
        )

        results = PaymentLinkAnalyticsEventSelector.events_from_source(
            organization_id,
            PaymentLinkAnalyticsEvent.Source.API,
            payment_link_id=link.pk,
        )

        assert expected in results
        assert results.count() == 2

    def test_events_from_device_filters_device_type(
        self,
        event_factory,
        organization_id,
    ):
        expected = event_factory(
            organization_id,
            device_type=PaymentLinkAnalyticsEvent.DeviceType.MOBILE,
        )
        event_factory(
            organization_id,
            device_type=PaymentLinkAnalyticsEvent.DeviceType.DESKTOP,
        )

        results = PaymentLinkAnalyticsEventSelector.events_from_device(
            organization_id,
            PaymentLinkAnalyticsEvent.DeviceType.MOBILE,
        )

        assert list(results) == [expected]

    def test_events_from_country_normalizes_country_code(
        self,
        event_factory,
        organization_id,
    ):
        expected = event_factory(
            organization_id,
            country_code="NG",
        )
        event_factory(organization_id, country_code="US")

        results = PaymentLinkAnalyticsEventSelector.events_from_country(
            organization_id,
            "ng",
        )

        assert list(results) == [expected]


class TestMonetaryAndDurationSelectors:
    def test_events_with_monetary_value_filters_currency(
        self,
        event_factory,
        organization_id,
    ):
        expected = event_factory(
            organization_id,
            amount=Decimal("250.00"),
            currency="NGN",
        )
        event_factory(
            organization_id,
            amount=Decimal("10.00"),
            currency="USD",
        )
        event_factory(organization_id, amount=None)

        results = PaymentLinkAnalyticsEventSelector.events_with_monetary_value(
            organization_id,
            currency="ngn",
        )

        assert list(results) == [expected]

    def test_events_with_duration_applies_inclusive_bounds(
        self,
        event_factory,
        organization_id,
    ):
        expected = event_factory(
            organization_id,
            duration_ms=1000,
        )
        event_factory(organization_id, duration_ms=999)
        event_factory(organization_id, duration_ms=1501)
        event_factory(organization_id, duration_ms=None)

        results = PaymentLinkAnalyticsEventSelector.events_with_duration(
            organization_id,
            minimum_duration_ms=1000,
            maximum_duration_ms=1500,
        )

        assert list(results) == [expected]


class TestAggregateSelectors:
    def test_count_events_applies_filters(
        self,
        event_factory,
        organization_id,
    ):
        link = event_factory(organization_id).payment_link
        event_factory(
            organization_id,
            payment_link=link,
            event_type=PaymentLinkAnalyticsEvent.EventType.VIEW,
        )
        event_factory(
            organization_id,
            payment_link=link,
            event_type=PaymentLinkAnalyticsEvent.EventType.VIEW,
        )
        event_factory(
            organization_id,
            payment_link=link,
            event_type=PaymentLinkAnalyticsEvent.EventType.CLICK,
        )
        event_factory(
            organization_id,
            payment_link=link,
            event_type=PaymentLinkAnalyticsEvent.EventType.VIEW,
            is_internal=True,
        )

        result = PaymentLinkAnalyticsEventSelector.count_events(
            organization_id,
            payment_link_id=link.pk,
            event_type=PaymentLinkAnalyticsEvent.EventType.VIEW,
        )

        assert result == 2

    def test_count_by_event_type_groups_correctly(
        self,
        event_factory,
        organization_id,
    ):
        event_factory(
            organization_id,
            event_type=PaymentLinkAnalyticsEvent.EventType.VIEW,
        )
        event_factory(
            organization_id,
            event_type=PaymentLinkAnalyticsEvent.EventType.VIEW,
        )
        event_factory(
            organization_id,
            event_type=PaymentLinkAnalyticsEvent.EventType.CLICK,
        )

        results = PaymentLinkAnalyticsEventSelector.count_by_event_type(
            organization_id
        )

        counts = {
            item["event_type"]: item["event_count"]
            for item in results
        }

        assert counts == {
            PaymentLinkAnalyticsEvent.EventType.VIEW: 2,
            PaymentLinkAnalyticsEvent.EventType.CLICK: 1,
        }

    def test_count_by_source_groups_correctly(
        self,
        event_factory,
        organization_id,
    ):
        event_factory(
            organization_id,
            source=PaymentLinkAnalyticsEvent.Source.WEB,
        )
        event_factory(
            organization_id,
            source=PaymentLinkAnalyticsEvent.Source.WEB,
        )
        event_factory(
            organization_id,
            source=PaymentLinkAnalyticsEvent.Source.API,
        )

        results = PaymentLinkAnalyticsEventSelector.count_by_source(
            organization_id
        )

        counts = {item["source"]: item["event_count"] for item in results}

        assert counts == {
            PaymentLinkAnalyticsEvent.Source.WEB: 2,
            PaymentLinkAnalyticsEvent.Source.API: 1,
        }

    def test_count_by_device_type_groups_correctly(
        self,
        event_factory,
        organization_id,
    ):
        event_factory(
            organization_id,
            device_type=PaymentLinkAnalyticsEvent.DeviceType.MOBILE,
        )
        event_factory(
            organization_id,
            device_type=PaymentLinkAnalyticsEvent.DeviceType.MOBILE,
        )
        event_factory(
            organization_id,
            device_type=PaymentLinkAnalyticsEvent.DeviceType.DESKTOP,
        )

        results = PaymentLinkAnalyticsEventSelector.count_by_device_type(
            organization_id
        )

        counts = {
            item["device_type"]: item["event_count"]
            for item in results
        }

        assert counts == {
            PaymentLinkAnalyticsEvent.DeviceType.MOBILE: 2,
            PaymentLinkAnalyticsEvent.DeviceType.DESKTOP: 1,
        }

    def test_count_by_country_excludes_empty_country_codes(
        self,
        event_factory,
        organization_id,
    ):
        event_factory(organization_id, country_code="NG")
        event_factory(organization_id, country_code="NG")
        event_factory(organization_id, country_code="US")
        event_factory(organization_id, country_code="")

        results = PaymentLinkAnalyticsEventSelector.count_by_country(
            organization_id
        )

        counts = {
            item["country_code"]: item["event_count"]
            for item in results
        }

        assert counts == {"NG": 2, "US": 1}

    def test_count_unique_visitors_counts_flagged_events(
        self,
        event_factory,
        organization_id,
    ):
        event_factory(organization_id, is_unique_visitor=True)
        event_factory(organization_id, is_unique_visitor=True)
        event_factory(organization_id, is_unique_visitor=False)

        result = PaymentLinkAnalyticsEventSelector.count_unique_visitors(
            organization_id
        )

        assert result == 2

    def test_distinct_visitor_count_counts_unique_identifiers(
        self,
        event_factory,
        organization_id,
    ):
        event_factory(organization_id, visitor_id="visitor-one")
        event_factory(organization_id, visitor_id="visitor-one")
        event_factory(organization_id, visitor_id="visitor-two")
        event_factory(organization_id, visitor_id="")

        result = PaymentLinkAnalyticsEventSelector.distinct_visitor_count(
            organization_id
        )

        assert result == 2

    def test_distinct_session_count_counts_unique_identifiers(
        self,
        event_factory,
        organization_id,
    ):
        event_factory(organization_id, session_key="session-one")
        event_factory(organization_id, session_key="session-one")
        event_factory(organization_id, session_key="session-two")
        event_factory(organization_id, session_key="")

        result = PaymentLinkAnalyticsEventSelector.distinct_session_count(
            organization_id
        )

        assert result == 2

    def test_monetary_totals_groups_by_currency(
        self,
        event_factory,
        organization_id,
    ):
        event_factory(
            organization_id,
            amount=Decimal("100.00"),
            currency="NGN",
        )
        event_factory(
            organization_id,
            amount=Decimal("50.00"),
            currency="NGN",
        )
        event_factory(
            organization_id,
            amount=Decimal("20.00"),
            currency="USD",
        )
        event_factory(organization_id, amount=None)

        results = PaymentLinkAnalyticsEventSelector.monetary_totals(
            organization_id
        )

        totals = {
            item["currency"]: item["total_amount"]
            for item in results
        }

        assert totals == {
            "NGN": Decimal("150.0000"),
            "USD": Decimal("20.0000"),
        }

    def test_monetary_totals_returns_empty_for_empty_event_types(
        self,
        event_factory,
        organization_id,
    ):
        event_factory(
            organization_id,
            amount=Decimal("100.00"),
            currency="NGN",
        )

        results = PaymentLinkAnalyticsEventSelector.monetary_totals(
            organization_id,
            event_types=[],
        )

        assert results == []

    def test_average_duration_ms_returns_average(
        self,
        event_factory,
        organization_id,
    ):
        event_factory(organization_id, duration_ms=1000)
        event_factory(organization_id, duration_ms=2000)
        event_factory(organization_id, duration_ms=None)

        result = PaymentLinkAnalyticsEventSelector.average_duration_ms(
            organization_id
        )

        assert result == 1500

    def test_average_duration_ms_returns_none_for_no_matching_events(
        self,
        organization_id,
    ):
        result = PaymentLinkAnalyticsEventSelector.average_duration_ms(
            organization_id
        )

        assert result is None

    def test_average_duration_ms_returns_none_for_empty_event_types(
        self,
        event_factory,
        organization_id,
    ):
        event_factory(organization_id, duration_ms=1000)

        result = PaymentLinkAnalyticsEventSelector.average_duration_ms(
            organization_id,
            event_types=[],
        )

        assert result is None

    def test_payment_link_event_counts_groups_by_link(
        self,
        event_factory,
        organization_id,
    ):
        first_link = event_factory(organization_id).payment_link
        second_link = event_factory(organization_id).payment_link

        event_factory(organization_id, payment_link=first_link)
        event_factory(organization_id, payment_link=first_link)
        event_factory(organization_id, payment_link=second_link)

        results = PaymentLinkAnalyticsEventSelector.payment_link_event_counts(
            organization_id
        )

        counts = {
            item["payment_link_id"]: item["event_count"]
            for item in results
        }

        assert counts[first_link.pk] == 3
        assert counts[second_link.pk] == 2

    def test_payment_link_event_counts_returns_empty_for_empty_ids(
        self,
        event_factory,
        organization_id,
    ):
        event_factory(organization_id)

        results = PaymentLinkAnalyticsEventSelector.payment_link_event_counts(
            organization_id,
            payment_link_ids=[],
        )

        assert results == []


class TestReportingSelectors:
    def test_lightweight_values_returns_only_safe_reporting_fields(
        self,
        event_factory,
        organization_id,
    ):
        event = event_factory(
            organization_id,
            event_type=PaymentLinkAnalyticsEvent.EventType.PAYMENT_SUCCEEDED,
            visitor_id="visitor-report",
            session_key="private-session",
            request_id=uuid.uuid4(),
            ip_address="192.0.2.1",
            user_agent="Private user agent",
            referrer="https://example.com",
            request_path="/private/path",
            metadata={"secret": "value"},
            amount=Decimal("125.00"),
            currency="NGN",
        )

        result = PaymentLinkAnalyticsEventSelector.lightweight_values(
            organization_id
        ).get(pk=event.pk)

        assert result["id"] == event.pk
        assert result["payment_link_id"] == event.payment_link_id
        assert result["event_type"] == event.event_type
        assert result["amount"] == Decimal("125.0000")
        assert "ip_address" not in result
        assert "user_agent" not in result
        assert "session_key" not in result
        assert "request_id" not in result
        assert "metadata" not in result
        assert "request_path" not in result

    def test_lightweight_values_filters_by_link_and_date(
        self,
        event_factory,
        organization_id,
    ):
        link = event_factory(organization_id).payment_link
        expected = event_factory(
            organization_id,
            payment_link=link,
            occurred_at=timezone.now(),
        )
        event_factory(organization_id, occurred_at=timezone.now())

        results = PaymentLinkAnalyticsEventSelector.lightweight_values(
            organization_id,
            payment_link_id=link.pk,
            start=timezone.now() - timedelta(days=1),
            end=timezone.now() + timedelta(days=1),
        )

        assert list(results.values_list("id", flat=True)) == [expected.pk]

    def test_for_reporting_defers_sensitive_fields(
        self,
        event_factory,
        organization_id,
    ):
        event = event_factory(
            organization_id,
            ip_address="192.0.2.10",
            user_agent="Private agent",
            metadata={"private": True},
        )

        queryset = PaymentLinkAnalyticsEventSelector.for_reporting(
            organization_id
        )
        result = queryset.get(pk=event.pk)

        deferred_fields = result.get_deferred_fields()

        assert {
            "ip_address",
            "user_agent",
            "referrer",
            "request_path",
            "http_method",
            "http_status_code",
            "session_key",
            "request_id",
            "deduplication_key",
            "metadata",
        }.issubset(deferred_fields)

    def test_for_reporting_selects_payment_link(
        self,
        event_factory,
        organization_id,
    ):
        event = event_factory(organization_id)

        with patch.object(
            PaymentLinkAnalyticsEventSelector,
            "for_organization",
            wraps=PaymentLinkAnalyticsEventSelector.for_organization,
        ):
            queryset = PaymentLinkAnalyticsEventSelector.for_reporting(
                organization_id
            )

        assert "payment_link" in queryset.query.select_related
        assert queryset.get(pk=event.pk).payment_link_id == event.payment_link_id

    def test_reporting_selectors_exclude_internal_by_default(
        self,
        event_factory,
        organization_id,
    ):
        event_factory(organization_id, is_internal=False)
        event_factory(organization_id, is_internal=True)

        assert PaymentLinkAnalyticsEventSelector.lightweight_values(
            organization_id
        ).count() == 1
        assert PaymentLinkAnalyticsEventSelector.for_reporting(
            organization_id
        ).count() == 1

    def test_reporting_selectors_can_include_internal_events(
        self,
        event_factory,
        organization_id,
    ):
        event_factory(organization_id, is_internal=False)
        event_factory(organization_id, is_internal=True)

        assert PaymentLinkAnalyticsEventSelector.lightweight_values(
            organization_id,
            include_internal=True,
        ).count() == 2
        assert PaymentLinkAnalyticsEventSelector.for_reporting(
            organization_id,
            include_internal=True,
        ).count() == 2


class TestQueryOptimization:
    def test_optimized_queryset_avoids_extra_payment_link_query(
        self,
        event_factory,
        organization_id,
        django_assert_num_queries,
    ):
        event = event_factory(organization_id)

        with django_assert_num_queries(1):
            result = PaymentLinkAnalyticsEventSelector.optimized_queryset().get(
                pk=event.pk
            )
            _ = result.payment_link.name

    def test_for_organization_loads_related_payment_link(
        self,
        event_factory,
        organization_id,
        django_assert_num_queries,
    ):
        event = event_factory(organization_id)

        with django_assert_num_queries(1):
            result = PaymentLinkAnalyticsEventSelector.for_organization(
                organization_id
            ).get(pk=event.pk)
            _ = result.payment_link.name

    def test_lightweight_values_does_not_join_payment_link(
        self,
        event_factory,
        organization_id,
    ):
        event_factory(organization_id)

        queryset = PaymentLinkAnalyticsEventSelector.lightweight_values(
            organization_id
        )

        assert "payment_link" not in queryset.query.select_related

    def test_aggregate_methods_return_scalars_or_materialized_results(
        self,
        event_factory,
        organization_id,
    ):
        event_factory(organization_id)

        count = PaymentLinkAnalyticsEventSelector.count_events(
            organization_id
        )
        grouped = PaymentLinkAnalyticsEventSelector.count_by_event_type(
            organization_id
        )
        totals = PaymentLinkAnalyticsEventSelector.monetary_totals(
            organization_id
        )

        assert isinstance(count, int)
        assert isinstance(grouped, list)
        assert isinstance(totals, list)