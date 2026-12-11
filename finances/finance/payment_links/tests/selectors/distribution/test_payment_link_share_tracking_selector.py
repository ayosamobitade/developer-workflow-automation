from datetime import timedelta
from uuid import UUID

import pytest
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_links.models.distribution.payment_link_share_tracking import (
    PaymentLinkShareTracking,
)
from core.finance.payment_links.selectors.distribution.payment_link_share_tracking_selector import (
    PaymentLinkShareTrackingSelector,
)
from core.finance.payment_links.tests.factories.payment_link_share_tracking_factory import (
    PaymentLinkShareTrackingFactory,
)

pytestmark = pytest.mark.django_db


class TestPaymentLinkShareTrackingSelectorQueryset:
    def test_get_queryset_returns_tracking_queryset(self):
        queryset = PaymentLinkShareTrackingSelector.get_queryset()

        assert isinstance(queryset, QuerySet)
        assert queryset.model is PaymentLinkShareTracking

    def test_get_queryset_selects_related_share_and_payment_link_by_default(self):
        queryset = PaymentLinkShareTrackingSelector.get_queryset()

        assert queryset.query.select_related == {
            "share": {"payment_link": {}}
        }

    def test_get_queryset_can_disable_related_object_optimization(self):
        queryset = PaymentLinkShareTrackingSelector.get_queryset(
            optimize=False
        )

        assert queryset.query.select_related is False

    def test_get_tracking_queryset_exposes_base_queryset(self):
        tracking = PaymentLinkShareTrackingFactory()

        queryset = PaymentLinkShareTrackingSelector.get_tracking_queryset()

        assert isinstance(queryset, QuerySet)
        assert queryset.model is PaymentLinkShareTracking
        assert tracking in queryset

    def test_get_tracking_queryset_respects_optimization_option(self):
        queryset = PaymentLinkShareTrackingSelector.get_tracking_queryset(
            optimize=False
        )

        assert queryset.query.select_related is False


class TestPaymentLinkShareTrackingSelectorRetrieval:
    def test_get_tracking_returns_matching_record(self):
        tracking = PaymentLinkShareTrackingFactory()

        result = PaymentLinkShareTrackingSelector.get_tracking(
            tracking.id
        )

        assert result == tracking

    def test_get_tracking_returns_none_for_missing_record(self):
        result = PaymentLinkShareTrackingSelector.get_tracking(
            UUID("00000000-0000-0000-0000-000000000001")
        )

        assert result is None

    def test_get_tracking_accepts_string_primary_key(self):
        tracking = PaymentLinkShareTrackingFactory()

        result = PaymentLinkShareTrackingSelector.get_tracking(
            str(tracking.id)
        )

        assert result == tracking

    def test_get_tracking_or_raise_returns_matching_record(self):
        tracking = PaymentLinkShareTrackingFactory()

        result = PaymentLinkShareTrackingSelector.get_tracking_or_raise(
            tracking.id
        )

        assert result == tracking

    def test_get_tracking_or_raise_raises_for_missing_record(self):
        with pytest.raises(PaymentLinkShareTracking.DoesNotExist):
            PaymentLinkShareTrackingSelector.get_tracking_or_raise(
                UUID("00000000-0000-0000-0000-000000000002")
            )

    def test_retrieval_methods_respect_optimization_option(self):
        tracking = PaymentLinkShareTrackingFactory()

        result = PaymentLinkShareTrackingSelector.get_tracking(
            tracking.id,
            optimize=False,
        )

        assert result == tracking
        assert result._state.fields_cache == {}


class TestPaymentLinkShareTrackingSelectorList:
    def test_list_tracking_records_returns_all_records(self):
        first = PaymentLinkShareTrackingFactory()
        second = PaymentLinkShareTrackingFactory()

        results = PaymentLinkShareTrackingSelector.list_tracking_records()

        assert set(results) == {first, second}

    def test_list_tracking_records_filters_by_share_id(self):
        first = PaymentLinkShareTrackingFactory()
        second = PaymentLinkShareTrackingFactory()
        unrelated = PaymentLinkShareTrackingFactory()

        results = PaymentLinkShareTrackingSelector.list_tracking_records(
            share_id=first.share_id
        )

        assert set(results) == {first}
        assert second not in results
        assert unrelated not in results

    def test_list_tracking_records_filters_by_payment_link_id(self):
        first = PaymentLinkShareTrackingFactory()
        second = PaymentLinkShareTrackingFactory(
            share__payment_link=first.share.payment_link
        )
        unrelated = PaymentLinkShareTrackingFactory()

        results = PaymentLinkShareTrackingSelector.list_tracking_records(
            payment_link_id=first.share.payment_link_id
        )

        assert set(results) == {first, second}
        assert unrelated not in results

    def test_list_tracking_records_filters_by_event_type(self):
        viewed = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.VIEWED
        )
        clicked = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.CLICKED
        )

        results = PaymentLinkShareTrackingSelector.list_tracking_records(
            event_type=PaymentLinkShareTracking.EventType.VIEWED
        )

        assert set(results) == {viewed}
        assert clicked not in results

    def test_list_tracking_records_filters_by_multiple_event_types(self):
        viewed = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.VIEWED
        )
        clicked = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.CLICKED
        )
        converted = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.CONVERTED
        )

        results = PaymentLinkShareTrackingSelector.list_tracking_records(
            event_types=[
                PaymentLinkShareTracking.EventType.VIEWED,
                PaymentLinkShareTracking.EventType.CLICKED,
            ]
        )

        assert set(results) == {viewed, clicked}
        assert converted not in results

    def test_list_tracking_records_with_empty_event_types_returns_none(self):
        PaymentLinkShareTrackingFactory()

        results = PaymentLinkShareTrackingSelector.list_tracking_records(
            event_types=[]
        )

        assert not results.exists()

    def test_list_tracking_records_filters_by_device_type(self):
        desktop = PaymentLinkShareTrackingFactory(
            device_type=PaymentLinkShareTracking.DeviceType.DESKTOP
        )
        mobile = PaymentLinkShareTrackingFactory(
            device_type=PaymentLinkShareTracking.DeviceType.MOBILE
        )

        results = PaymentLinkShareTrackingSelector.list_tracking_records(
            device_type=PaymentLinkShareTracking.DeviceType.DESKTOP
        )

        assert set(results) == {desktop}
        assert mobile not in results

    def test_list_tracking_records_filters_by_visitor_id(self):
        matching = PaymentLinkShareTrackingFactory(
            visitor_id="visitor-123"
        )
        unrelated = PaymentLinkShareTrackingFactory(
            visitor_id="visitor-456"
        )

        results = PaymentLinkShareTrackingSelector.list_tracking_records(
            visitor_id=" visitor-123 "
        )

        assert set(results) == {matching}
        assert unrelated not in results

    def test_list_tracking_records_filters_by_session_id(self):
        matching = PaymentLinkShareTrackingFactory(
            session_id="session-123"
        )
        unrelated = PaymentLinkShareTrackingFactory(
            session_id="session-456"
        )

        results = PaymentLinkShareTrackingSelector.list_tracking_records(
            session_id=" session-123 "
        )

        assert set(results) == {matching}
        assert unrelated not in results

    def test_list_tracking_records_filters_by_ip_address(self):
        matching = PaymentLinkShareTrackingFactory(
            ip_address="192.0.2.10"
        )
        unrelated = PaymentLinkShareTrackingFactory(
            ip_address="192.0.2.20"
        )

        results = PaymentLinkShareTrackingSelector.list_tracking_records(
            ip_address="192.0.2.10"
        )

        assert set(results) == {matching}
        assert unrelated not in results

    def test_list_tracking_records_filters_by_browser_case_insensitively(self):
        matching = PaymentLinkShareTrackingFactory(browser="Firefox")
        unrelated = PaymentLinkShareTrackingFactory(browser="Chrome")

        results = PaymentLinkShareTrackingSelector.list_tracking_records(
            browser="fire"
        )

        assert set(results) == {matching}
        assert unrelated not in results

    def test_list_tracking_records_filters_by_operating_system(self):
        matching = PaymentLinkShareTrackingFactory(
            operating_system="Ubuntu Linux"
        )
        unrelated = PaymentLinkShareTrackingFactory(
            operating_system="Windows"
        )

        results = PaymentLinkShareTrackingSelector.list_tracking_records(
            operating_system="ubuntu"
        )

        assert set(results) == {matching}
        assert unrelated not in results

    def test_list_tracking_records_filters_country_code_case_insensitively(self):
        matching = PaymentLinkShareTrackingFactory(country_code="NG")
        unrelated = PaymentLinkShareTrackingFactory(country_code="US")

        results = PaymentLinkShareTrackingSelector.list_tracking_records(
            country_code=" ng "
        )

        assert set(results) == {matching}
        assert unrelated not in results

    def test_list_tracking_records_filters_region(self):
        matching = PaymentLinkShareTrackingFactory(region="Lagos State")
        unrelated = PaymentLinkShareTrackingFactory(region="Oyo State")

        results = PaymentLinkShareTrackingSelector.list_tracking_records(
            region="lagos"
        )

        assert set(results) == {matching}
        assert unrelated not in results

    def test_list_tracking_records_filters_city(self):
        matching = PaymentLinkShareTrackingFactory(city="Ikeja")
        unrelated = PaymentLinkShareTrackingFactory(city="Ibadan")

        results = PaymentLinkShareTrackingSelector.list_tracking_records(
            city="ike"
        )

        assert set(results) == {matching}
        assert unrelated not in results

    def test_list_tracking_records_filters_tracked_date_range(self):
        start = timezone.now() - timedelta(days=3)
        end = timezone.now() - timedelta(days=1)

        before = PaymentLinkShareTrackingFactory(
            tracked_at=start - timedelta(hours=1)
        )
        within = PaymentLinkShareTrackingFactory(
            tracked_at=start + timedelta(hours=1)
        )
        after = PaymentLinkShareTrackingFactory(
            tracked_at=end + timedelta(hours=1)
        )

        results = PaymentLinkShareTrackingSelector.list_tracking_records(
            tracked_from=start,
            tracked_to=end,
        )

        assert set(results) == {within}
        assert before not in results
        assert after not in results

    def test_list_tracking_records_filters_created_date_range(self):
        start = timezone.now() - timedelta(days=1)
        end = timezone.now() + timedelta(days=1)

        matching = PaymentLinkShareTrackingFactory()
        outside = PaymentLinkShareTrackingFactory()

        results = PaymentLinkShareTrackingSelector.list_tracking_records(
            created_from=start,
            created_to=end,
        )

        assert set(results) == {matching, outside}

    def test_list_tracking_records_filters_engagement_events(self):
        engagement = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.VIEWED
        )
        lifecycle = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.SHARED
        )

        results = PaymentLinkShareTrackingSelector.list_tracking_records(
            is_engagement_event=True
        )

        assert set(results) == {engagement}
        assert lifecycle not in results

    def test_list_tracking_records_excludes_engagement_events_when_false(self):
        engagement = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.CLICKED
        )
        conversion = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.CONVERTED
        )
        lifecycle = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.SHARED
        )

        results = PaymentLinkShareTrackingSelector.list_tracking_records(
            is_engagement_event=False
        )

        assert set(results) == {conversion, lifecycle}
        assert engagement not in results

    def test_list_tracking_records_filters_conversion_events(self):
        conversion = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.CONVERTED
        )
        engagement = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.VIEWED
        )

        results = PaymentLinkShareTrackingSelector.list_tracking_records(
            is_conversion_event=True
        )

        assert set(results) == {conversion}
        assert engagement not in results

    def test_list_tracking_records_excludes_conversion_events_when_false(self):
        conversion = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.CONVERTED
        )
        engagement = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.VIEWED
        )

        results = PaymentLinkShareTrackingSelector.list_tracking_records(
            is_conversion_event=False
        )

        assert set(results) == {engagement}
        assert conversion not in results

    def test_list_tracking_records_filters_lifecycle_events(self):
        lifecycle = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.SHARED
        )
        engagement = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.VIEWED
        )

        results = PaymentLinkShareTrackingSelector.list_tracking_records(
            is_lifecycle_event=True
        )

        assert set(results) == {lifecycle}
        assert engagement not in results

    def test_list_tracking_records_excludes_lifecycle_events_when_false(self):
        lifecycle = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.REVOKED
        )
        engagement = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.VIEWED
        )
        conversion = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.CONVERTED
        )

        results = PaymentLinkShareTrackingSelector.list_tracking_records(
            is_lifecycle_event=False
        )

        assert set(results) == {engagement, conversion}
        assert lifecycle not in results

    def test_list_tracking_records_searches_tracking_text_fields(self):
        matching = PaymentLinkShareTrackingFactory(
            visitor_id="visitor-search-term",
            user_agent="UniqueBrowserAgent",
            browser="SearchBrowser",
            city="SearchCity",
        )
        unrelated = PaymentLinkShareTrackingFactory(
            visitor_id="unrelated-visitor",
            user_agent="GenericAgent",
            browser="GenericBrowser",
            city="OtherCity",
        )

        results = PaymentLinkShareTrackingSelector.list_tracking_records(
            search="SearchBrowser"
        )

        assert set(results) == {matching}
        assert unrelated not in results

    def test_list_tracking_records_searches_related_share_fields(self):
        matching = PaymentLinkShareTrackingFactory(
            share__recipient_name="Search Recipient",
            share__recipient_email="search@example.com",
            share__reference="search-reference",
        )
        unrelated = PaymentLinkShareTrackingFactory(
            share__recipient_name="Other Recipient",
            share__recipient_email="other@example.com",
            share__reference="other-reference",
        )

        results = PaymentLinkShareTrackingSelector.list_tracking_records(
            search="search-reference"
        )

        assert set(results) == {matching}
        assert unrelated not in results

    def test_list_tracking_records_searches_related_payment_link_fields(self):
        matching = PaymentLinkShareTrackingFactory(
            share__payment_link__name="Search Payment Link"
        )
        unrelated = PaymentLinkShareTrackingFactory(
            share__payment_link__name="Other Payment Link"
        )

        results = PaymentLinkShareTrackingSelector.list_tracking_records(
            search="Search Payment Link"
        )

        assert set(results) == {matching}
        assert unrelated not in results

    def test_list_tracking_records_ignores_blank_search(self):
        first = PaymentLinkShareTrackingFactory()
        second = PaymentLinkShareTrackingFactory()

        results = PaymentLinkShareTrackingSelector.list_tracking_records(
            search="   "
        )

        assert set(results) == {first, second}

    def test_list_tracking_records_supports_custom_ordering(self):
        older = PaymentLinkShareTrackingFactory(
            tracked_at=timezone.now() - timedelta(days=2)
        )
        newer = PaymentLinkShareTrackingFactory(
            tracked_at=timezone.now() - timedelta(days=1)
        )

        results = list(
            PaymentLinkShareTrackingSelector.list_tracking_records(
                ordering=("tracked_at",)
            )
        )

        assert results == [older, newer]

    def test_list_tracking_records_returns_distinct_records(self):
        tracking = PaymentLinkShareTrackingFactory()

        results = PaymentLinkShareTrackingSelector.list_tracking_records(
            search=tracking.share.share_token
        )

        assert list(results) == [tracking]


class TestPaymentLinkShareTrackingSelectorScopedLists:
    def test_list_tracking_for_share_returns_only_share_records(self):
        share_tracking = PaymentLinkShareTrackingFactory()
        another_share_tracking = PaymentLinkShareTrackingFactory()

        results = PaymentLinkShareTrackingSelector.list_tracking_for_share(
            share_tracking.share_id
        )

        assert set(results) == {share_tracking}
        assert another_share_tracking not in results

    def test_list_tracking_for_share_supports_event_and_device_filters(self):
        matching = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.VIEWED,
            device_type=PaymentLinkShareTracking.DeviceType.MOBILE,
        )
        wrong_event = PaymentLinkShareTrackingFactory(
            share=matching.share,
            event_type=PaymentLinkShareTracking.EventType.CLICKED,
            device_type=PaymentLinkShareTracking.DeviceType.MOBILE,
        )
        wrong_device = PaymentLinkShareTrackingFactory(
            share=matching.share,
            event_type=PaymentLinkShareTracking.EventType.VIEWED,
            device_type=PaymentLinkShareTracking.DeviceType.DESKTOP,
        )

        results = PaymentLinkShareTrackingSelector.list_tracking_for_share(
            matching.share_id,
            event_type=PaymentLinkShareTracking.EventType.VIEWED,
            device_type=PaymentLinkShareTracking.DeviceType.MOBILE,
        )

        assert set(results) == {matching}
        assert wrong_event not in results
        assert wrong_device not in results

    def test_list_tracking_for_share_filters_tracked_date_range(self):
        start = timezone.now() - timedelta(days=2)
        end = timezone.now() - timedelta(days=1)

        matching = PaymentLinkShareTrackingFactory(
            tracked_at=start + timedelta(hours=1)
        )
        outside = PaymentLinkShareTrackingFactory(
            share=matching.share,
            tracked_at=end + timedelta(hours=1),
        )

        results = PaymentLinkShareTrackingSelector.list_tracking_for_share(
            matching.share_id,
            tracked_from=start,
            tracked_to=end,
        )

        assert set(results) == {matching}
        assert outside not in results

    def test_list_tracking_for_payment_link_returns_records_across_shares(self):
        first = PaymentLinkShareTrackingFactory()
        second = PaymentLinkShareTrackingFactory(
            share__payment_link=first.share.payment_link
        )
        unrelated = PaymentLinkShareTrackingFactory()

        results = (
            PaymentLinkShareTrackingSelector.list_tracking_for_payment_link(
                first.share.payment_link_id
            )
        )

        assert set(results) == {first, second}
        assert unrelated not in results

    def test_list_tracking_for_payment_link_supports_optional_filters(self):
        matching = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.VIEWED,
            device_type=PaymentLinkShareTracking.DeviceType.MOBILE,
        )
        unrelated = PaymentLinkShareTrackingFactory(
            share__payment_link=matching.share.payment_link,
            event_type=PaymentLinkShareTracking.EventType.CLICKED,
            device_type=PaymentLinkShareTracking.DeviceType.MOBILE,
        )

        results = (
            PaymentLinkShareTrackingSelector.list_tracking_for_payment_link(
                matching.share.payment_link_id,
                event_type=PaymentLinkShareTracking.EventType.VIEWED,
                device_type=PaymentLinkShareTracking.DeviceType.MOBILE,
            )
        )

        assert set(results) == {matching}
        assert unrelated not in results

    def test_list_tracking_for_visitor_returns_matching_history(self):
        matching = PaymentLinkShareTrackingFactory(
            visitor_id="visitor-history"
        )
        unrelated = PaymentLinkShareTrackingFactory(
            visitor_id="another-visitor"
        )

        results = PaymentLinkShareTrackingSelector.list_tracking_for_visitor(
            " visitor-history "
        )

        assert set(results) == {matching}
        assert unrelated not in results

    def test_list_tracking_for_visitor_supports_scope_filters(self):
        matching = PaymentLinkShareTrackingFactory(
            visitor_id="visitor-scoped",
            event_type=PaymentLinkShareTracking.EventType.VIEWED,
        )
        same_visitor_other_event = PaymentLinkShareTrackingFactory(
            share=matching.share,
            visitor_id="visitor-scoped",
            event_type=PaymentLinkShareTracking.EventType.CLICKED,
        )
        another_share = PaymentLinkShareTrackingFactory(
            visitor_id="visitor-scoped",
            event_type=PaymentLinkShareTracking.EventType.VIEWED,
        )

        results = PaymentLinkShareTrackingSelector.list_tracking_for_visitor(
            "visitor-scoped",
            share_id=matching.share_id,
            event_type=PaymentLinkShareTracking.EventType.VIEWED,
        )

        assert set(results) == {matching}
        assert same_visitor_other_event not in results
        assert another_share not in results

    def test_list_tracking_for_visitor_returns_empty_for_blank_identifier(self):
        PaymentLinkShareTrackingFactory(visitor_id="visitor-existing")

        results = PaymentLinkShareTrackingSelector.list_tracking_for_visitor(
            "   "
        )

        assert not results.exists()

    def test_list_tracking_for_session_returns_matching_history(self):
        matching = PaymentLinkShareTrackingFactory(
            session_id="session-history"
        )
        unrelated = PaymentLinkShareTrackingFactory(
            session_id="another-session"
        )

        results = PaymentLinkShareTrackingSelector.list_tracking_for_session(
            " session-history "
        )

        assert set(results) == {matching}
        assert unrelated not in results

    def test_list_tracking_for_session_supports_scope_filters(self):
        matching = PaymentLinkShareTrackingFactory(
            session_id="session-scoped",
            event_type=PaymentLinkShareTracking.EventType.VIEWED,
        )
        unrelated = PaymentLinkShareTrackingFactory(
            share=matching.share,
            session_id="session-scoped",
            event_type=PaymentLinkShareTracking.EventType.CLICKED,
        )

        results = PaymentLinkShareTrackingSelector.list_tracking_for_session(
            "session-scoped",
            share_id=matching.share_id,
            event_type=PaymentLinkShareTracking.EventType.VIEWED,
        )

        assert set(results) == {matching}
        assert unrelated not in results

    def test_list_tracking_for_session_returns_empty_for_blank_identifier(self):
        PaymentLinkShareTrackingFactory(session_id="session-existing")

        results = PaymentLinkShareTrackingSelector.list_tracking_for_session(
            ""
        )

        assert not results.exists()


class TestPaymentLinkShareTrackingSelectorEventCategories:
    def test_list_engagement_events_returns_all_engagement_types(self):
        expected_types = (
            PaymentLinkShareTracking.EventType.VIEWED,
            PaymentLinkShareTracking.EventType.CLICKED,
            PaymentLinkShareTracking.EventType.OPENED,
            PaymentLinkShareTracking.EventType.COPIED,
            PaymentLinkShareTracking.EventType.DOWNLOADED,
        )
        expected = {
            PaymentLinkShareTrackingFactory(event_type=event_type)
            for event_type in expected_types
        }
        unrelated = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.CONVERTED
        )

        results = PaymentLinkShareTrackingSelector.list_engagement_events()

        assert set(results) == expected
        assert unrelated not in results

    def test_list_engagement_events_supports_share_and_payment_link_filters(self):
        matching = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.VIEWED
        )
        another_share = PaymentLinkShareTrackingFactory(
            share__payment_link=matching.share.payment_link,
            event_type=PaymentLinkShareTracking.EventType.CLICKED,
        )
        unrelated = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.VIEWED
        )

        results = PaymentLinkShareTrackingSelector.list_engagement_events(
            share_id=matching.share_id,
            payment_link_id=matching.share.payment_link_id,
        )

        assert set(results) == {matching}
        assert another_share not in results
        assert unrelated not in results

    def test_list_engagement_events_filters_tracked_date_range(self):
        start = timezone.now() - timedelta(days=2)
        end = timezone.now() - timedelta(days=1)

        matching = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.VIEWED,
            tracked_at=start + timedelta(hours=1),
        )
        outside = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.CLICKED,
            tracked_at=end + timedelta(hours=1),
        )

        results = PaymentLinkShareTrackingSelector.list_engagement_events(
            tracked_from=start,
            tracked_to=end,
        )

        assert set(results) == {matching}
        assert outside not in results

    def test_list_conversion_events_returns_only_conversions(self):
        conversion = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.CONVERTED
        )
        engagement = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.VIEWED
        )

        results = PaymentLinkShareTrackingSelector.list_conversion_events()

        assert set(results) == {conversion}
        assert engagement not in results

    def test_list_conversion_events_supports_share_and_payment_link_filters(self):
        matching = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.CONVERTED
        )
        unrelated = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.CONVERTED
        )

        results = PaymentLinkShareTrackingSelector.list_conversion_events(
            share_id=matching.share_id,
            payment_link_id=matching.share.payment_link_id,
        )

        assert set(results) == {matching}
        assert unrelated not in results

    def test_list_conversion_events_filters_tracked_date_range(self):
        start = timezone.now() - timedelta(days=2)
        end = timezone.now() - timedelta(days=1)

        matching = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.CONVERTED,
            tracked_at=start + timedelta(hours=1),
        )
        outside = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.CONVERTED,
            tracked_at=end + timedelta(hours=1),
        )

        results = PaymentLinkShareTrackingSelector.list_conversion_events(
            tracked_from=start,
            tracked_to=end,
        )

        assert set(results) == {matching}
        assert outside not in results

    def test_list_lifecycle_events_returns_all_lifecycle_types(self):
        expected_types = (
            PaymentLinkShareTracking.EventType.CREATED,
            PaymentLinkShareTracking.EventType.SHARED,
            PaymentLinkShareTracking.EventType.EXPIRED,
            PaymentLinkShareTracking.EventType.REVOKED,
        )
        expected = {
            PaymentLinkShareTrackingFactory(event_type=event_type)
            for event_type in expected_types
        }
        unrelated = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.VIEWED
        )

        results = PaymentLinkShareTrackingSelector.list_lifecycle_events()

        assert set(results) == expected
        assert unrelated not in results

    def test_list_lifecycle_events_supports_scope_and_date_filters(self):
        start = timezone.now() - timedelta(days=2)
        end = timezone.now() - timedelta(days=1)

        matching = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.SHARED,
            tracked_at=start + timedelta(hours=1),
        )
        outside = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.CREATED,
            tracked_at=end + timedelta(hours=1),
        )

        results = PaymentLinkShareTrackingSelector.list_lifecycle_events(
            share_id=matching.share_id,
            payment_link_id=matching.share.payment_link_id,
            tracked_from=start,
            tracked_to=end,
        )

        assert set(results) == {matching}
        assert outside not in results


class TestPaymentLinkShareTrackingSelectorDeviceAndLocation:
    def test_list_tracking_by_device_returns_matching_device_records(self):
        matching = PaymentLinkShareTrackingFactory(
            device_type=PaymentLinkShareTracking.DeviceType.TABLET
        )
        unrelated = PaymentLinkShareTrackingFactory(
            device_type=PaymentLinkShareTracking.DeviceType.DESKTOP
        )

        results = PaymentLinkShareTrackingSelector.list_tracking_by_device(
            PaymentLinkShareTracking.DeviceType.TABLET
        )

        assert set(results) == {matching}
        assert unrelated not in results

    def test_list_tracking_by_device_supports_scope_and_date_filters(self):
        start = timezone.now() - timedelta(days=2)
        end = timezone.now() - timedelta(days=1)

        matching = PaymentLinkShareTrackingFactory(
            device_type=PaymentLinkShareTracking.DeviceType.MOBILE,
            tracked_at=start + timedelta(hours=1),
        )
        outside = PaymentLinkShareTrackingFactory(
            share=matching.share,
            device_type=PaymentLinkShareTracking.DeviceType.MOBILE,
            tracked_at=end + timedelta(hours=1),
        )

        results = PaymentLinkShareTrackingSelector.list_tracking_by_device(
            PaymentLinkShareTracking.DeviceType.MOBILE,
            share_id=matching.share_id,
            payment_link_id=matching.share.payment_link_id,
            tracked_from=start,
            tracked_to=end,
        )

        assert set(results) == {matching}
        assert outside not in results

    def test_list_tracking_by_location_filters_country_code(self):
        matching = PaymentLinkShareTrackingFactory(country_code="NG")
        unrelated = PaymentLinkShareTrackingFactory(country_code="US")

        results = PaymentLinkShareTrackingSelector.list_tracking_by_location(
            country_code=" ng "
        )

        assert set(results) == {matching}
        assert unrelated not in results

    def test_list_tracking_by_location_filters_region_and_city(self):
        matching = PaymentLinkShareTrackingFactory(
            region="Lagos State",
            city="Ikeja",
        )
        unrelated = PaymentLinkShareTrackingFactory(
            region="Oyo State",
            city="Ibadan",
        )

        results = PaymentLinkShareTrackingSelector.list_tracking_by_location(
            region="lagos",
            city="ike",
        )

        assert set(results) == {matching}
        assert unrelated not in results

    def test_list_tracking_by_location_supports_share_and_payment_link_scope(self):
        matching = PaymentLinkShareTrackingFactory(
            country_code="NG",
            region="Lagos",
        )
        same_location_other_share = PaymentLinkShareTrackingFactory(
            share__payment_link=matching.share.payment_link,
            country_code="NG",
            region="Lagos",
        )
        unrelated = PaymentLinkShareTrackingFactory(
            country_code="NG",
            region="Lagos",
        )

        results = PaymentLinkShareTrackingSelector.list_tracking_by_location(
            country_code="NG",
            region="Lagos",
            share_id=matching.share_id,
            payment_link_id=matching.share.payment_link_id,
        )

        assert set(results) == {matching}
        assert same_location_other_share not in results
        assert unrelated not in results


class TestPaymentLinkShareTrackingSelectorLatestRecords:
    def test_get_latest_tracking_for_share_returns_most_recent_event(self):
        share = PaymentLinkShareTrackingFactory().share
        older = PaymentLinkShareTrackingFactory(
            share=share,
            tracked_at=timezone.now() - timedelta(days=2),
        )
        newer = PaymentLinkShareTrackingFactory(
            share=share,
            tracked_at=timezone.now() - timedelta(days=1),
        )
        PaymentLinkShareTrackingFactory(
            share=share,
            tracked_at=timezone.now() - timedelta(days=3),
        )

        result = (
            PaymentLinkShareTrackingSelector.get_latest_tracking_for_share(
                share.id
            )
        )

        assert result == newer
        assert result != older

    def test_get_latest_tracking_for_share_can_filter_event_type(self):
        share = PaymentLinkShareTrackingFactory().share
        matching = PaymentLinkShareTrackingFactory(
            share=share,
            event_type=PaymentLinkShareTracking.EventType.CLICKED,
            tracked_at=timezone.now() - timedelta(days=1),
        )
        PaymentLinkShareTrackingFactory(
            share=share,
            event_type=PaymentLinkShareTracking.EventType.VIEWED,
            tracked_at=timezone.now(),
        )

        result = (
            PaymentLinkShareTrackingSelector.get_latest_tracking_for_share(
                share.id,
                event_type=PaymentLinkShareTracking.EventType.CLICKED,
            )
        )

        assert result == matching

    def test_get_latest_tracking_for_share_returns_none_when_absent(self):
        result = (
            PaymentLinkShareTrackingSelector.get_latest_tracking_for_share(
                UUID("00000000-0000-0000-0000-000000000003")
            )
        )

        assert result is None

    def test_get_latest_tracking_for_visitor_returns_most_recent_event(self):
        older = PaymentLinkShareTrackingFactory(
            visitor_id="latest-visitor",
            tracked_at=timezone.now() - timedelta(days=2),
        )
        newer = PaymentLinkShareTrackingFactory(
            visitor_id="latest-visitor",
            tracked_at=timezone.now() - timedelta(days=1),
        )
        PaymentLinkShareTrackingFactory(visitor_id="another-visitor")

        result = (
            PaymentLinkShareTrackingSelector.get_latest_tracking_for_visitor(
                " latest-visitor "
            )
        )

        assert result == newer
        assert result != older

    @pytest.mark.parametrize("visitor_id", ["", "   ", None])
    def test_get_latest_tracking_for_visitor_returns_none_for_blank_id(
        self,
        visitor_id,
    ):
        result = (
            PaymentLinkShareTrackingSelector.get_latest_tracking_for_visitor(
                visitor_id
            )
        )

        assert result is None

    def test_get_latest_tracking_for_session_returns_most_recent_event(self):
        older = PaymentLinkShareTrackingFactory(
            session_id="latest-session",
            tracked_at=timezone.now() - timedelta(days=2),
        )
        newer = PaymentLinkShareTrackingFactory(
            session_id="latest-session",
            tracked_at=timezone.now() - timedelta(days=1),
        )

        result = (
            PaymentLinkShareTrackingSelector.get_latest_tracking_for_session(
                " latest-session "
            )
        )

        assert result == newer
        assert result != older

    @pytest.mark.parametrize("session_id", ["", "   ", None])
    def test_get_latest_tracking_for_session_returns_none_for_blank_id(
        self,
        session_id,
    ):
        result = (
            PaymentLinkShareTrackingSelector.get_latest_tracking_for_session(
                session_id
            )
        )

        assert result is None


class TestPaymentLinkShareTrackingSelectorAggregates:
    def test_count_tracking_records_counts_all_records(self):
        PaymentLinkShareTrackingFactory()
        PaymentLinkShareTrackingFactory()

        assert (
            PaymentLinkShareTrackingSelector.count_tracking_records() == 2
        )

    def test_count_tracking_records_filters_by_share(self):
        matching = PaymentLinkShareTrackingFactory()
        PaymentLinkShareTrackingFactory()
        PaymentLinkShareTrackingFactory(share=matching.share)

        assert (
            PaymentLinkShareTrackingSelector.count_tracking_records(
                share_id=matching.share_id
            )
            == 2
        )

    def test_count_tracking_records_filters_by_payment_link(self):
        first = PaymentLinkShareTrackingFactory()
        PaymentLinkShareTrackingFactory(
            share__payment_link=first.share.payment_link
        )
        PaymentLinkShareTrackingFactory()

        assert (
            PaymentLinkShareTrackingSelector.count_tracking_records(
                payment_link_id=first.share.payment_link_id
            )
            == 2
        )

    def test_count_tracking_records_supports_event_device_and_identity_filters(self):
        PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.VIEWED,
            device_type=PaymentLinkShareTracking.DeviceType.MOBILE,
            visitor_id="count-visitor",
            session_id="count-session",
        )
        PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.CLICKED,
            device_type=PaymentLinkShareTracking.DeviceType.MOBILE,
            visitor_id="count-visitor",
            session_id="count-session",
        )
        PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.VIEWED,
            device_type=PaymentLinkShareTracking.DeviceType.DESKTOP,
            visitor_id="other-visitor",
            session_id="other-session",
        )

        assert (
            PaymentLinkShareTrackingSelector.count_tracking_records(
                event_type=PaymentLinkShareTracking.EventType.VIEWED,
                device_type=PaymentLinkShareTracking.DeviceType.MOBILE,
                visitor_id=" count-visitor ",
                session_id=" count-session ",
            )
            == 1
        )

    def test_count_tracking_records_filters_tracked_date_range(self):
        start = timezone.now() - timedelta(days=2)
        end = timezone.now() - timedelta(days=1)

        PaymentLinkShareTrackingFactory(
            tracked_at=start + timedelta(hours=1)
        )
        PaymentLinkShareTrackingFactory(
            tracked_at=end + timedelta(hours=1)
        )

        assert (
            PaymentLinkShareTrackingSelector.count_tracking_records(
                tracked_from=start,
                tracked_to=end,
            )
            == 1
        )

    def test_count_tracking_records_applies_allowed_extra_filters(self):
        PaymentLinkShareTrackingFactory(
            ip_address="192.0.2.50",
            browser="Firefox",
            operating_system="Ubuntu",
            country_code="NG",
            region="Lagos",
            city="Ikeja",
        )
        PaymentLinkShareTrackingFactory(
            ip_address="192.0.2.51",
            browser="Chrome",
            operating_system="Windows",
            country_code="US",
            region="California",
            city="Los Angeles",
        )

        assert (
            PaymentLinkShareTrackingSelector.count_tracking_records(
                ip_address="192.0.2.50",
                browser="Firefox",
                operating_system="Ubuntu",
                country_code="NG",
                region="Lagos",
                city="Ikeja",
            )
            == 1
        )

    def test_count_tracking_records_ignores_unsupported_extra_filters(self):
        PaymentLinkShareTrackingFactory()
        PaymentLinkShareTrackingFactory()

        assert (
            PaymentLinkShareTrackingSelector.count_tracking_records(
                unsupported_field="ignored"
            )
            == 2
        )

    def test_tracking_exists_matches_by_primary_key(self):
        tracking = PaymentLinkShareTrackingFactory()

        assert PaymentLinkShareTrackingSelector.tracking_exists(
            tracking_id=tracking.id
        )

    def test_tracking_exists_matches_by_share_and_event_type(self):
        tracking = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.VIEWED
        )

        assert PaymentLinkShareTrackingSelector.tracking_exists(
            share_id=tracking.share_id,
            event_type=PaymentLinkShareTracking.EventType.VIEWED,
        )

    def test_tracking_exists_matches_visitor_and_session(self):
        tracking = PaymentLinkShareTrackingFactory(
            visitor_id="exists-visitor",
            session_id="exists-session",
        )

        assert PaymentLinkShareTrackingSelector.tracking_exists(
            visitor_id=" exists-visitor ",
            session_id=" exists-session ",
        )

    def test_tracking_exists_returns_false_when_no_criteria_are_supplied(self):
        PaymentLinkShareTrackingFactory()

        assert not PaymentLinkShareTrackingSelector.tracking_exists()

    def test_tracking_exists_returns_false_for_nonmatching_criteria(self):
        PaymentLinkShareTrackingFactory(
            visitor_id="existing-visitor"
        )

        assert not PaymentLinkShareTrackingSelector.tracking_exists(
            visitor_id="missing-visitor"
        )

    def test_tracking_exists_combines_supplied_criteria_with_and_semantics(self):
        tracking = PaymentLinkShareTrackingFactory(
            visitor_id="and-visitor",
            session_id="and-session",
        )

        assert not PaymentLinkShareTrackingSelector.tracking_exists(
            visitor_id="and-visitor",
            session_id="different-session",
        )
        assert PaymentLinkShareTrackingSelector.tracking_exists(
            tracking_id=tracking.id,
            visitor_id="and-visitor",
        )


class TestPaymentLinkShareTrackingSelectorLocking:
    def test_get_tracking_queryset_for_update_returns_queryset(self):
        queryset = (
            PaymentLinkShareTrackingSelector.get_tracking_queryset_for_update()
        )

        assert isinstance(queryset, QuerySet)
        assert queryset.model is PaymentLinkShareTracking

    def test_get_tracking_queryset_for_update_filters_by_tracking_id(self):
        matching = PaymentLinkShareTrackingFactory()
        unrelated = PaymentLinkShareTrackingFactory()

        queryset = (
            PaymentLinkShareTrackingSelector.get_tracking_queryset_for_update(
                tracking_id=matching.id
            )
        )

        assert set(queryset) == {matching}
        assert unrelated not in queryset

    def test_get_tracking_queryset_for_update_filters_by_share_id(self):
        matching = PaymentLinkShareTrackingFactory()
        same_share = PaymentLinkShareTrackingFactory(
            share=matching.share
        )
        unrelated = PaymentLinkShareTrackingFactory()

        queryset = (
            PaymentLinkShareTrackingSelector.get_tracking_queryset_for_update(
                share_id=matching.share_id
            )
        )

        assert set(queryset) == {matching, same_share}
        assert unrelated not in queryset

    def test_get_tracking_queryset_for_update_combines_filters(self):
        matching = PaymentLinkShareTrackingFactory()
        another_record_for_share = PaymentLinkShareTrackingFactory(
            share=matching.share
        )
        unrelated = PaymentLinkShareTrackingFactory()

        queryset = (
            PaymentLinkShareTrackingSelector.get_tracking_queryset_for_update(
                tracking_id=matching.id,
                share_id=matching.share_id,
            )
        )

        assert set(queryset) == {matching}
        assert another_record_for_share not in queryset
        assert unrelated not in queryset