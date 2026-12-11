from __future__ import annotations

from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_links.models.distribution.payment_link_share_tracking import (
    PaymentLinkShareTracking,
)
from core.finance.payment_links.services.distribution.payment_link_share_tracking_service import (
    PaymentLinkShareTrackingService,
)
from core.finance.payment_links.tests.factories.payment_link_share_tracking_factory import (
    PaymentLinkShareForTrackingFactory,
    PaymentLinkShareTrackingFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentLinkShareTrackingServiceCreation:
    def test_create_tracking_creates_valid_record(self):
        share = PaymentLinkShareForTrackingFactory()

        tracking = PaymentLinkShareTrackingService.create_tracking(
            share=share,
            event_type=PaymentLinkShareTracking.EventType.VIEWED,
            visitor_id="visitor-001",
            session_id="session-001",
            device_type=PaymentLinkShareTracking.DeviceType.MOBILE,
            browser="Firefox",
            operating_system="Linux",
            country_code="NG",
            metadata={"source": "email"},
        )

        assert isinstance(tracking, PaymentLinkShareTracking)
        assert tracking.pk is not None
        assert tracking.share == share
        assert tracking.event_type == PaymentLinkShareTracking.EventType.VIEWED
        assert tracking.visitor_id == "visitor-001"
        assert tracking.session_id == "session-001"
        assert tracking.device_type == PaymentLinkShareTracking.DeviceType.MOBILE
        assert tracking.browser == "Firefox"
        assert tracking.operating_system == "Linux"
        assert tracking.country_code == "NG"
        assert tracking.metadata == {"source": "email"}

    def test_create_tracking_uses_model_defaults(self):
        share = PaymentLinkShareForTrackingFactory()

        tracking = PaymentLinkShareTrackingService.create_tracking(
            share=share,
            event_type=PaymentLinkShareTracking.EventType.OPENED,
        )

        assert tracking.metadata == {}
        assert tracking.visitor_id == ""
        assert tracking.session_id == ""
        assert tracking.device_type == PaymentLinkShareTracking.DeviceType.UNKNOWN
        assert tracking.tracked_at is not None

    def test_create_tracking_accepts_explicit_tracked_at(self):
        share = PaymentLinkShareForTrackingFactory()
        tracked_at = timezone.now() - timedelta(days=2)

        tracking = PaymentLinkShareTrackingService.create_tracking(
            share=share,
            event_type=PaymentLinkShareTracking.EventType.CLICKED,
            tracked_at=tracked_at,
        )

        assert tracking.tracked_at == tracked_at

    def test_create_tracking_persists_record(self):
        share = PaymentLinkShareForTrackingFactory()

        tracking = PaymentLinkShareTrackingService.create_tracking(
            share=share,
            event_type=PaymentLinkShareTracking.EventType.DOWNLOADED,
        )

        assert PaymentLinkShareTracking.objects.filter(pk=tracking.pk).exists()

    def test_create_tracking_rejects_invalid_event_type(self):
        share = PaymentLinkShareForTrackingFactory()

        with pytest.raises(ValidationError):
            PaymentLinkShareTrackingService.create_tracking(
                share=share,
                event_type="not-a-valid-event",
            )

    def test_create_tracking_rejects_invalid_metadata(self):
        share = PaymentLinkShareForTrackingFactory()

        with pytest.raises(ValidationError):
            PaymentLinkShareTrackingService.create_tracking(
                share=share,
                event_type=PaymentLinkShareTracking.EventType.VIEWED,
                metadata=["invalid", "metadata"],
            )

    def test_create_tracking_rejects_invalid_country_code(self):
        share = PaymentLinkShareForTrackingFactory()

        with pytest.raises(ValidationError):
            PaymentLinkShareTrackingService.create_tracking(
                share=share,
                event_type=PaymentLinkShareTracking.EventType.VIEWED,
                country_code="NGA",
            )

    def test_record_event_creates_tracking_record(self):
        share = PaymentLinkShareForTrackingFactory()

        tracking = PaymentLinkShareTrackingService.record_event(
            share=share,
            event_type=PaymentLinkShareTracking.EventType.CONVERTED,
            visitor_id="converted-visitor",
            metadata={"order_reference": "ORDER-001"},
        )

        assert tracking.share == share
        assert tracking.event_type == PaymentLinkShareTracking.EventType.CONVERTED
        assert tracking.visitor_id == "converted-visitor"
        assert tracking.metadata == {"order_reference": "ORDER-001"}
        assert PaymentLinkShareTracking.objects.filter(pk=tracking.pk).exists()

    def test_record_event_uses_create_tracking(self):
        share = PaymentLinkShareForTrackingFactory()
        expected = PaymentLinkShareTrackingFactory.build(share=share)

        with patch.object(
            PaymentLinkShareTrackingService,
            "create_tracking",
            return_value=expected,
        ) as create_tracking:
            result = PaymentLinkShareTrackingService.record_event(
                share=share,
                event_type=PaymentLinkShareTracking.EventType.VIEWED,
                visitor_id="visitor-002",
            )

        assert result is expected
        create_tracking.assert_called_once_with(
            share=share,
            event_type=PaymentLinkShareTracking.EventType.VIEWED,
            tracked_at=None,
            metadata=None,
            visitor_id="visitor-002",
        )


class TestPaymentLinkShareTrackingServiceRetrieval:
    def test_get_tracking_returns_existing_record(self):
        tracking = PaymentLinkShareTrackingFactory()

        result = PaymentLinkShareTrackingService.get_tracking(tracking.pk)

        assert result == tracking

    def test_get_tracking_returns_none_for_missing_record(self):
        result = PaymentLinkShareTrackingService.get_tracking(uuid4())

        assert result is None

    def test_get_tracking_supports_string_uuid(self):
        tracking = PaymentLinkShareTrackingFactory()

        result = PaymentLinkShareTrackingService.get_tracking(str(tracking.pk))

        assert result == tracking

    def test_get_tracking_passes_optimize_argument(self):
        tracking = PaymentLinkShareTrackingFactory()

        with patch.object(
            PaymentLinkShareTrackingService.SELECTOR,
            "get_tracking",
            return_value=tracking,
        ) as selector_method:
            result = PaymentLinkShareTrackingService.get_tracking(
                tracking.pk,
                optimize=False,
            )

        assert result is tracking
        selector_method.assert_called_once_with(
            tracking.pk,
            optimize=False,
        )

    def test_get_tracking_or_raise_returns_existing_record(self):
        tracking = PaymentLinkShareTrackingFactory()

        result = PaymentLinkShareTrackingService.get_tracking_or_raise(
            tracking.pk,
        )

        assert result == tracking

    def test_get_tracking_or_raise_raises_for_missing_record(self):
        with pytest.raises(PaymentLinkShareTracking.DoesNotExist):
            PaymentLinkShareTrackingService.get_tracking_or_raise(uuid4())

    def test_get_tracking_or_raise_passes_optimize_argument(self):
        tracking = PaymentLinkShareTrackingFactory()

        with patch.object(
            PaymentLinkShareTrackingService.SELECTOR,
            "get_tracking_or_raise",
            return_value=tracking,
        ) as selector_method:
            result = PaymentLinkShareTrackingService.get_tracking_or_raise(
                tracking.pk,
                optimize=False,
            )

        assert result is tracking
        selector_method.assert_called_once_with(
            tracking.pk,
            optimize=False,
        )


class TestPaymentLinkShareTrackingServiceListing:
    def test_list_tracking_records_returns_queryset(self):
        tracking = PaymentLinkShareTrackingFactory()

        queryset = PaymentLinkShareTrackingService.list_tracking_records()

        assert isinstance(queryset, QuerySet)
        assert tracking in queryset

    def test_list_tracking_records_applies_filters(self):
        share = PaymentLinkShareForTrackingFactory()
        matching = PaymentLinkShareTrackingFactory(
            share=share,
            event_type=PaymentLinkShareTracking.EventType.VIEWED,
            visitor_id="visitor-filter",
            device_type=PaymentLinkShareTracking.DeviceType.MOBILE,
            country_code="NG",
        )
        PaymentLinkShareTrackingFactory(
            share=share,
            event_type=PaymentLinkShareTracking.EventType.CLICKED,
            visitor_id="another-visitor",
            device_type=PaymentLinkShareTracking.DeviceType.DESKTOP,
        )

        queryset = PaymentLinkShareTrackingService.list_tracking_records(
            share_id=share.pk,
            event_type=PaymentLinkShareTracking.EventType.VIEWED,
            visitor_id="visitor-filter",
            device_type=PaymentLinkShareTracking.DeviceType.MOBILE,
            country_code="NG",
        )

        assert list(queryset) == [matching]

    def test_list_tracking_records_supports_multiple_event_types(self):
        share = PaymentLinkShareForTrackingFactory()
        viewed = PaymentLinkShareTrackingFactory(
            share=share,
            event_type=PaymentLinkShareTracking.EventType.VIEWED,
        )
        clicked = PaymentLinkShareTrackingFactory(
            share=share,
            event_type=PaymentLinkShareTracking.EventType.CLICKED,
        )
        PaymentLinkShareTrackingFactory(
            share=share,
            event_type=PaymentLinkShareTracking.EventType.REVOKED,
        )

        queryset = PaymentLinkShareTrackingService.list_tracking_records(
            share_id=share.pk,
            event_types=[
                PaymentLinkShareTracking.EventType.VIEWED,
                PaymentLinkShareTracking.EventType.CLICKED,
            ],
        )

        assert set(queryset) == {viewed, clicked}

    def test_list_tracking_records_returns_empty_queryset_for_empty_event_types(self):
        PaymentLinkShareTrackingFactory()

        queryset = PaymentLinkShareTrackingService.list_tracking_records(
            event_types=[],
        )

        assert queryset.count() == 0

    def test_list_tracking_records_supports_tracking_date_range(self):
        share = PaymentLinkShareForTrackingFactory()
        start = timezone.now() - timedelta(days=3)
        end = timezone.now() - timedelta(days=1)

        inside = PaymentLinkShareTrackingFactory(
            share=share,
            tracked_at=start + timedelta(days=1),
        )
        PaymentLinkShareTrackingFactory(
            share=share,
            tracked_at=start - timedelta(days=1),
        )
        PaymentLinkShareTrackingFactory(
            share=share,
            tracked_at=end + timedelta(days=1),
        )

        queryset = PaymentLinkShareTrackingService.list_tracking_records(
            tracked_from=start,
            tracked_to=end,
        )

        assert list(queryset) == [inside]

    def test_list_tracking_records_supports_created_date_range(self):
        tracking = PaymentLinkShareTrackingFactory()
        start = tracking.created_at - timedelta(seconds=1)
        end = tracking.created_at + timedelta(seconds=1)

        queryset = PaymentLinkShareTrackingService.list_tracking_records(
            created_from=start,
            created_to=end,
        )

        assert tracking in queryset

    def test_list_tracking_records_supports_event_category_filters(self):
        engagement = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.VIEWED,
        )
        PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.CONVERTED,
        )

        queryset = PaymentLinkShareTrackingService.list_tracking_records(
            is_engagement_event=True,
        )

        assert list(queryset) == [engagement]

    def test_list_tracking_records_supports_search(self):
        matching = PaymentLinkShareTrackingFactory(
            visitor_id="unique-search-visitor",
        )
        PaymentLinkShareTrackingFactory(
            visitor_id="different-visitor",
        )

        queryset = PaymentLinkShareTrackingService.list_tracking_records(
            search="unique-search-visitor",
        )

        assert list(queryset) == [matching]

    def test_list_tracking_records_supports_ordering(self):
        older = PaymentLinkShareTrackingFactory(
            tracked_at=timezone.now() - timedelta(days=2),
        )
        newer = PaymentLinkShareTrackingFactory(
            tracked_at=timezone.now() - timedelta(days=1),
        )

        queryset = PaymentLinkShareTrackingService.list_tracking_records(
            ordering=("tracked_at",),
        )

        results = list(queryset)
        assert results.index(older) < results.index(newer)

    def test_list_tracking_records_passes_all_arguments_to_selector(self):
        tracked_from = timezone.now() - timedelta(days=1)
        tracked_to = timezone.now()
        expected = PaymentLinkShareTracking.objects.none()

        with patch.object(
            PaymentLinkShareTrackingService.SELECTOR,
            "list_tracking_records",
            return_value=expected,
        ) as selector_method:
            result = PaymentLinkShareTrackingService.list_tracking_records(
                share_id="share-id",
                payment_link_id="payment-link-id",
                event_type="viewed",
                event_types=("viewed", "clicked"),
                device_type="mobile",
                visitor_id="visitor",
                session_id="session",
                ip_address="127.0.0.1",
                browser="Firefox",
                operating_system="Linux",
                country_code="NG",
                region="Lagos",
                city="Ikeja",
                tracked_from=tracked_from,
                tracked_to=tracked_to,
                created_from=tracked_from,
                created_to=tracked_to,
                is_engagement_event=True,
                is_conversion_event=False,
                is_lifecycle_event=False,
                search="visitor",
                optimize=False,
                ordering=("tracked_at",),
            )

        assert result is expected
        selector_method.assert_called_once_with(
            share_id="share-id",
            payment_link_id="payment-link-id",
            event_type="viewed",
            event_types=("viewed", "clicked"),
            device_type="mobile",
            visitor_id="visitor",
            session_id="session",
            ip_address="127.0.0.1",
            browser="Firefox",
            operating_system="Linux",
            country_code="NG",
            region="Lagos",
            city="Ikeja",
            tracked_from=tracked_from,
            tracked_to=tracked_to,
            created_from=tracked_from,
            created_to=tracked_to,
            is_engagement_event=True,
            is_conversion_event=False,
            is_lifecycle_event=False,
            search="visitor",
            optimize=False,
            ordering=("tracked_at",),
        )

    def test_list_tracking_for_share_returns_only_share_records(self):
        share = PaymentLinkShareForTrackingFactory()
        matching = PaymentLinkShareTrackingFactory(share=share)
        PaymentLinkShareTrackingFactory()

        queryset = PaymentLinkShareTrackingService.list_tracking_for_share(
            share.pk,
        )

        assert list(queryset) == [matching]

    def test_list_tracking_for_share_passes_filters_to_selector(self):
        tracked_from = timezone.now() - timedelta(days=1)
        tracked_to = timezone.now()

        with patch.object(
            PaymentLinkShareTrackingService.SELECTOR,
            "list_tracking_for_share",
            return_value=PaymentLinkShareTracking.objects.none(),
        ) as selector_method:
            result = PaymentLinkShareTrackingService.list_tracking_for_share(
                "share-id",
                event_type="viewed",
                device_type="mobile",
                tracked_from=tracked_from,
                tracked_to=tracked_to,
                optimize=False,
            )

        assert isinstance(result, QuerySet)
        selector_method.assert_called_once_with(
            "share-id",
            event_type="viewed",
            device_type="mobile",
            tracked_from=tracked_from,
            tracked_to=tracked_to,
            optimize=False,
        )

    def test_list_tracking_for_payment_link_returns_related_records(self):
        share = PaymentLinkShareForTrackingFactory()
        matching = PaymentLinkShareTrackingFactory(share=share)
        PaymentLinkShareTrackingFactory()

        queryset = PaymentLinkShareTrackingService.list_tracking_for_payment_link(
            share.payment_link_id,
        )

        assert list(queryset) == [matching]

    def test_list_tracking_for_payment_link_delegates_to_selector(self):
        with patch.object(
            PaymentLinkShareTrackingService.SELECTOR,
            "list_tracking_for_payment_link",
            return_value=PaymentLinkShareTracking.objects.none(),
        ) as selector_method:
            result = PaymentLinkShareTrackingService.list_tracking_for_payment_link(
                "payment-link-id",
                event_type="clicked",
                device_type="desktop",
                optimize=False,
            )

        assert isinstance(result, QuerySet)
        selector_method.assert_called_once_with(
            "payment-link-id",
            event_type="clicked",
            device_type="desktop",
            tracked_from=None,
            tracked_to=None,
            optimize=False,
        )

    def test_list_tracking_for_visitor_returns_visitor_history(self):
        matching = PaymentLinkShareTrackingFactory(
            visitor_id="visitor-history",
        )
        PaymentLinkShareTrackingFactory(visitor_id="different-visitor")

        queryset = PaymentLinkShareTrackingService.list_tracking_for_visitor(
            "visitor-history",
        )

        assert list(queryset) == [matching]

    def test_list_tracking_for_visitor_delegates_filters(self):
        with patch.object(
            PaymentLinkShareTrackingService.SELECTOR,
            "list_tracking_for_visitor",
            return_value=PaymentLinkShareTracking.objects.none(),
        ) as selector_method:
            result = PaymentLinkShareTrackingService.list_tracking_for_visitor(
                "visitor",
                share_id="share-id",
                payment_link_id="payment-link-id",
                event_type="viewed",
                optimize=False,
            )

        assert isinstance(result, QuerySet)
        selector_method.assert_called_once_with(
            "visitor",
            share_id="share-id",
            payment_link_id="payment-link-id",
            event_type="viewed",
            optimize=False,
        )

    def test_list_tracking_for_session_returns_session_history(self):
        matching = PaymentLinkShareTrackingFactory(
            session_id="session-history",
        )
        PaymentLinkShareTrackingFactory(session_id="different-session")

        queryset = PaymentLinkShareTrackingService.list_tracking_for_session(
            "session-history",
        )

        assert list(queryset) == [matching]

    def test_list_tracking_for_session_delegates_filters(self):
        with patch.object(
            PaymentLinkShareTrackingService.SELECTOR,
            "list_tracking_for_session",
            return_value=PaymentLinkShareTracking.objects.none(),
        ) as selector_method:
            result = PaymentLinkShareTrackingService.list_tracking_for_session(
                "session",
                share_id="share-id",
                payment_link_id="payment-link-id",
                event_type="clicked",
                optimize=False,
            )

        assert isinstance(result, QuerySet)
        selector_method.assert_called_once_with(
            "session",
            share_id="share-id",
            payment_link_id="payment-link-id",
            event_type="clicked",
            optimize=False,
        )

    def test_list_engagement_events_returns_engagement_events(self):
        engagement = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.CLICKED,
        )
        PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.CONVERTED,
        )

        queryset = PaymentLinkShareTrackingService.list_engagement_events()

        assert list(queryset) == [engagement]

    def test_list_engagement_events_delegates_filters(self):
        tracked_from = timezone.now() - timedelta(days=1)
        tracked_to = timezone.now()

        with patch.object(
            PaymentLinkShareTrackingService.SELECTOR,
            "list_engagement_events",
            return_value=PaymentLinkShareTracking.objects.none(),
        ) as selector_method:
            result = PaymentLinkShareTrackingService.list_engagement_events(
                share_id="share-id",
                payment_link_id="payment-link-id",
                tracked_from=tracked_from,
                tracked_to=tracked_to,
                optimize=False,
            )

        assert isinstance(result, QuerySet)
        selector_method.assert_called_once_with(
            share_id="share-id",
            payment_link_id="payment-link-id",
            tracked_from=tracked_from,
            tracked_to=tracked_to,
            optimize=False,
        )

    def test_list_conversion_events_returns_conversion_events(self):
        conversion = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.CONVERTED,
        )
        PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.VIEWED,
        )

        queryset = PaymentLinkShareTrackingService.list_conversion_events()

        assert list(queryset) == [conversion]

    def test_list_conversion_events_delegates_filters(self):
        with patch.object(
            PaymentLinkShareTrackingService.SELECTOR,
            "list_conversion_events",
            return_value=PaymentLinkShareTracking.objects.none(),
        ) as selector_method:
            result = PaymentLinkShareTrackingService.list_conversion_events(
                share_id="share-id",
                payment_link_id="payment-link-id",
                optimize=False,
            )

        assert isinstance(result, QuerySet)
        selector_method.assert_called_once_with(
            share_id="share-id",
            payment_link_id="payment-link-id",
            tracked_from=None,
            tracked_to=None,
            optimize=False,
        )

    def test_list_lifecycle_events_returns_lifecycle_events(self):
        lifecycle = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.SHARED,
        )
        PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.VIEWED,
        )

        queryset = PaymentLinkShareTrackingService.list_lifecycle_events()

        assert list(queryset) == [lifecycle]

    def test_list_lifecycle_events_delegates_filters(self):
        with patch.object(
            PaymentLinkShareTrackingService.SELECTOR,
            "list_lifecycle_events",
            return_value=PaymentLinkShareTracking.objects.none(),
        ) as selector_method:
            result = PaymentLinkShareTrackingService.list_lifecycle_events(
                share_id="share-id",
                payment_link_id="payment-link-id",
                optimize=False,
            )

        assert isinstance(result, QuerySet)
        selector_method.assert_called_once_with(
            share_id="share-id",
            payment_link_id="payment-link-id",
            tracked_from=None,
            tracked_to=None,
            optimize=False,
        )

    def test_list_tracking_by_device_returns_matching_records(self):
        matching = PaymentLinkShareTrackingFactory(
            device_type=PaymentLinkShareTracking.DeviceType.TABLET,
        )
        PaymentLinkShareTrackingFactory(
            device_type=PaymentLinkShareTracking.DeviceType.DESKTOP,
        )

        queryset = PaymentLinkShareTrackingService.list_tracking_by_device(
            PaymentLinkShareTracking.DeviceType.TABLET,
        )

        assert list(queryset) == [matching]

    def test_list_tracking_by_device_delegates_filters(self):
        with patch.object(
            PaymentLinkShareTrackingService.SELECTOR,
            "list_tracking_by_device",
            return_value=PaymentLinkShareTracking.objects.none(),
        ) as selector_method:
            result = PaymentLinkShareTrackingService.list_tracking_by_device(
                "mobile",
                share_id="share-id",
                payment_link_id="payment-link-id",
                optimize=False,
            )

        assert isinstance(result, QuerySet)
        selector_method.assert_called_once_with(
            "mobile",
            share_id="share-id",
            payment_link_id="payment-link-id",
            tracked_from=None,
            tracked_to=None,
            optimize=False,
        )

    def test_list_tracking_by_location_returns_matching_records(self):
        matching = PaymentLinkShareTrackingFactory(
            country_code="NG",
            region="Lagos",
            city="Ikeja",
        )
        PaymentLinkShareTrackingFactory(
            country_code="US",
            region="California",
            city="Los Angeles",
        )

        queryset = PaymentLinkShareTrackingService.list_tracking_by_location(
            country_code="NG",
            region="Lagos",
            city="Ikeja",
        )

        assert list(queryset) == [matching]

    def test_list_tracking_by_location_delegates_filters(self):
        with patch.object(
            PaymentLinkShareTrackingService.SELECTOR,
            "list_tracking_by_location",
            return_value=PaymentLinkShareTracking.objects.none(),
        ) as selector_method:
            result = PaymentLinkShareTrackingService.list_tracking_by_location(
                country_code="NG",
                region="Lagos",
                city="Ikeja",
                share_id="share-id",
                payment_link_id="payment-link-id",
                optimize=False,
            )

        assert isinstance(result, QuerySet)
        selector_method.assert_called_once_with(
            country_code="NG",
            region="Lagos",
            city="Ikeja",
            share_id="share-id",
            payment_link_id="payment-link-id",
            optimize=False,
        )


class TestPaymentLinkShareTrackingServiceLatestAndAggregates:
    def test_get_latest_tracking_for_share_returns_latest_record(self):
        share = PaymentLinkShareForTrackingFactory()
        older = PaymentLinkShareTrackingFactory(
            share=share,
            tracked_at=timezone.now() - timedelta(days=2),
        )
        newer = PaymentLinkShareTrackingFactory(
            share=share,
            tracked_at=timezone.now() - timedelta(days=1),
        )

        result = PaymentLinkShareTrackingService.get_latest_tracking_for_share(
            share.pk,
        )

        assert result == newer
        assert result != older

    def test_get_latest_tracking_for_share_filters_by_event_type(self):
        share = PaymentLinkShareForTrackingFactory()
        PaymentLinkShareTrackingFactory(
            share=share,
            event_type=PaymentLinkShareTracking.EventType.VIEWED,
        )
        clicked = PaymentLinkShareTrackingFactory(
            share=share,
            event_type=PaymentLinkShareTracking.EventType.CLICKED,
        )

        result = PaymentLinkShareTrackingService.get_latest_tracking_for_share(
            share.pk,
            event_type=PaymentLinkShareTracking.EventType.CLICKED,
        )

        assert result == clicked

    def test_get_latest_tracking_for_share_returns_none_when_empty(self):
        share = PaymentLinkShareForTrackingFactory()

        result = PaymentLinkShareTrackingService.get_latest_tracking_for_share(
            share.pk,
        )

        assert result is None

    def test_get_latest_tracking_for_visitor_returns_latest_record(self):
        older = PaymentLinkShareTrackingFactory(
            visitor_id="latest-visitor",
            tracked_at=timezone.now() - timedelta(days=2),
        )
        newer = PaymentLinkShareTrackingFactory(
            visitor_id="latest-visitor",
            tracked_at=timezone.now() - timedelta(days=1),
        )

        result = PaymentLinkShareTrackingService.get_latest_tracking_for_visitor(
            "latest-visitor",
        )

        assert result == newer
        assert result != older

    def test_get_latest_tracking_for_visitor_returns_none_for_blank_identifier(self):
        assert (
            PaymentLinkShareTrackingService.get_latest_tracking_for_visitor("")
            is None
        )
        assert (
            PaymentLinkShareTrackingService.get_latest_tracking_for_visitor("   ")
            is None
        )

    def test_get_latest_tracking_for_session_returns_latest_record(self):
        older = PaymentLinkShareTrackingFactory(
            session_id="latest-session",
            tracked_at=timezone.now() - timedelta(days=2),
        )
        newer = PaymentLinkShareTrackingFactory(
            session_id="latest-session",
            tracked_at=timezone.now() - timedelta(days=1),
        )

        result = PaymentLinkShareTrackingService.get_latest_tracking_for_session(
            "latest-session",
        )

        assert result == newer
        assert result != older

    def test_get_latest_tracking_for_session_returns_none_for_blank_identifier(self):
        assert (
            PaymentLinkShareTrackingService.get_latest_tracking_for_session("")
            is None
        )
        assert (
            PaymentLinkShareTrackingService.get_latest_tracking_for_session("   ")
            is None
        )

    def test_count_tracking_records_returns_total_count(self):
        PaymentLinkShareTrackingFactory.create_batch(3)

        assert PaymentLinkShareTrackingService.count_tracking_records() == 3

    def test_count_tracking_records_applies_supported_filters(self):
        share = PaymentLinkShareForTrackingFactory()
        PaymentLinkShareTrackingFactory(
            share=share,
            event_type=PaymentLinkShareTracking.EventType.VIEWED,
            device_type=PaymentLinkShareTracking.DeviceType.MOBILE,
            country_code="NG",
        )
        PaymentLinkShareTrackingFactory(
            share=share,
            event_type=PaymentLinkShareTracking.EventType.CLICKED,
            device_type=PaymentLinkShareTracking.DeviceType.DESKTOP,
            country_code="US",
        )

        count = PaymentLinkShareTrackingService.count_tracking_records(
            share_id=share.pk,
            event_type=PaymentLinkShareTracking.EventType.VIEWED,
            device_type=PaymentLinkShareTracking.DeviceType.MOBILE,
            country_code="NG",
        )

        assert count == 1

    def test_count_tracking_records_ignores_unsupported_extra_filters(self):
        PaymentLinkShareTrackingFactory()

        count = PaymentLinkShareTrackingService.count_tracking_records(
            unsupported_field="ignored",
        )

        assert count == 1

    def test_count_tracking_records_delegates_to_selector(self):
        tracked_from = timezone.now() - timedelta(days=1)
        tracked_to = timezone.now()

        with patch.object(
            PaymentLinkShareTrackingService.SELECTOR,
            "count_tracking_records",
            return_value=7,
        ) as selector_method:
            result = PaymentLinkShareTrackingService.count_tracking_records(
                share_id="share-id",
                payment_link_id="payment-link-id",
                event_type="viewed",
                device_type="mobile",
                visitor_id="visitor",
                session_id="session",
                tracked_from=tracked_from,
                tracked_to=tracked_to,
                browser="Firefox",
            )

        assert result == 7
        selector_method.assert_called_once_with(
            share_id="share-id",
            payment_link_id="payment-link-id",
            event_type="viewed",
            device_type="mobile",
            visitor_id="visitor",
            session_id="session",
            tracked_from=tracked_from,
            tracked_to=tracked_to,
            browser="Firefox",
        )

    def test_tracking_exists_returns_true_for_existing_tracking_id(self):
        tracking = PaymentLinkShareTrackingFactory()

        assert PaymentLinkShareTrackingService.tracking_exists(
            tracking_id=tracking.pk,
        )

    def test_tracking_exists_returns_true_for_matching_criteria(self):
        tracking = PaymentLinkShareTrackingFactory(
            visitor_id="exists-visitor",
            session_id="exists-session",
        )

        assert PaymentLinkShareTrackingService.tracking_exists(
            share_id=tracking.share_id,
            event_type=tracking.event_type,
            visitor_id="exists-visitor",
            session_id="exists-session",
        )

    def test_tracking_exists_returns_false_for_missing_record(self):
        assert not PaymentLinkShareTrackingService.tracking_exists(
            tracking_id=uuid4(),
        )

    def test_tracking_exists_returns_false_without_criteria(self):
        assert not PaymentLinkShareTrackingService.tracking_exists()

    def test_tracking_exists_delegates_to_selector(self):
        with patch.object(
            PaymentLinkShareTrackingService.SELECTOR,
            "tracking_exists",
            return_value=True,
        ) as selector_method:
            result = PaymentLinkShareTrackingService.tracking_exists(
                tracking_id="tracking-id",
                share_id="share-id",
                event_type="viewed",
                visitor_id="visitor",
                session_id="session",
            )

        assert result is True
        selector_method.assert_called_once_with(
            tracking_id="tracking-id",
            share_id="share-id",
            event_type="viewed",
            visitor_id="visitor",
            session_id="session",
        )


class TestPaymentLinkShareTrackingServiceQuerysets:
    def test_get_tracking_queryset_returns_queryset(self):
        tracking = PaymentLinkShareTrackingFactory()

        queryset = PaymentLinkShareTrackingService.get_tracking_queryset()

        assert isinstance(queryset, QuerySet)
        assert tracking in queryset

    def test_get_tracking_queryset_passes_optimize_argument(self):
        expected = PaymentLinkShareTracking.objects.none()

        with patch.object(
            PaymentLinkShareTrackingService.SELECTOR,
            "get_tracking_queryset",
            return_value=expected,
        ) as selector_method:
            result = PaymentLinkShareTrackingService.get_tracking_queryset(
                optimize=False,
            )

        assert result is expected
        selector_method.assert_called_once_with(optimize=False)

    def test_get_tracking_queryset_for_update_returns_queryset(self):
        tracking = PaymentLinkShareTrackingFactory()

        queryset = (
            PaymentLinkShareTrackingService.get_tracking_queryset_for_update(
                tracking_id=tracking.pk,
            )
        )

        assert isinstance(queryset, QuerySet)
        assert queryset.get() == tracking

    def test_get_tracking_queryset_for_update_filters_by_share(self):
        share = PaymentLinkShareForTrackingFactory()
        matching = PaymentLinkShareTrackingFactory(share=share)
        PaymentLinkShareTrackingFactory()

        queryset = (
            PaymentLinkShareTrackingService.get_tracking_queryset_for_update(
                share_id=share.pk,
            )
        )

        assert list(queryset) == [matching]

    def test_get_tracking_queryset_for_update_delegates_to_selector(self):
        expected = PaymentLinkShareTracking.objects.none()

        with patch.object(
            PaymentLinkShareTrackingService.SELECTOR,
            "get_tracking_queryset_for_update",
            return_value=expected,
        ) as selector_method:
            result = (
                PaymentLinkShareTrackingService.get_tracking_queryset_for_update(
                    tracking_id="tracking-id",
                    share_id="share-id",
                )
            )

        assert result is expected
        selector_method.assert_called_once_with(
            tracking_id="tracking-id",
            share_id="share-id",
        )


class TestPaymentLinkShareTrackingServiceUpdates:
    def test_update_tracking_updates_permitted_fields(self):
        tracking = PaymentLinkShareTrackingFactory(
            visitor_id="old-visitor",
            session_id="old-session",
            browser="Old Browser",
            metadata={"old": True},
        )

        updated = PaymentLinkShareTrackingService.update_tracking(
            tracking.pk,
            visitor_id="new-visitor",
            session_id="new-session",
            browser="Firefox",
            metadata={"new": True},
        )

        tracking.refresh_from_db()

        assert updated.pk == tracking.pk
        assert tracking.visitor_id == "new-visitor"
        assert tracking.session_id == "new-session"
        assert tracking.browser == "Firefox"
        assert tracking.metadata == {"new": True}

    def test_update_tracking_accepts_updates_dictionary(self):
        tracking = PaymentLinkShareTrackingFactory()

        updated = PaymentLinkShareTrackingService.update_tracking(
            tracking.pk,
            updates={
                "visitor_id": "dictionary-visitor",
                "country_code": "NG",
            },
        )

        tracking.refresh_from_db()

        assert updated.pk == tracking.pk
        assert tracking.visitor_id == "dictionary-visitor"
        assert tracking.country_code == "NG"

    def test_update_tracking_accepts_combined_dictionary_and_keyword_fields(self):
        tracking = PaymentLinkShareTrackingFactory()

        updated = PaymentLinkShareTrackingService.update_tracking(
            tracking.pk,
            updates={"visitor_id": "combined-visitor"},
            browser="Firefox",
        )

        tracking.refresh_from_db()

        assert updated.pk == tracking.pk
        assert tracking.visitor_id == "combined-visitor"
        assert tracking.browser == "Firefox"

    def test_update_tracking_rejects_empty_changes(self):
        tracking = PaymentLinkShareTrackingFactory()

        with pytest.raises(ValidationError):
            PaymentLinkShareTrackingService.update_tracking(tracking.pk)

    def test_update_tracking_rejects_empty_updates_dictionary(self):
        tracking = PaymentLinkShareTrackingFactory()

        with pytest.raises(ValidationError):
            PaymentLinkShareTrackingService.update_tracking(
                tracking.pk,
                updates={},
            )

    @pytest.mark.parametrize(
        "field,value",
        [
            ("id", uuid4()),
            ("pk", uuid4()),
            ("share", None),
            ("share_id", uuid4()),
            ("created_at", timezone.now()),
            ("updated_at", timezone.now()),
            ("unknown_field", "value"),
        ],
    )
    def test_update_tracking_rejects_protected_or_unknown_fields(
        self,
        field,
        value,
    ):
        tracking = PaymentLinkShareTrackingFactory()

        with pytest.raises(ValidationError):
            PaymentLinkShareTrackingService.update_tracking(
                tracking.pk,
                **{field: value},
            )

    def test_update_tracking_rejects_duplicate_field_arguments(self):
        tracking = PaymentLinkShareTrackingFactory()

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkShareTrackingService.update_tracking(
                tracking.pk,
                updates={"visitor_id": "first"},
                visitor_id="second",
            )

        assert "visitor_id" in exc_info.value.message_dict

    def test_update_tracking_validates_updated_model(self):
        tracking = PaymentLinkShareTrackingFactory(
            country_code="NG",
        )

        with pytest.raises(ValidationError):
            PaymentLinkShareTrackingService.update_tracking(
                tracking.pk,
                country_code="NGA",
            )

        tracking.refresh_from_db()
        assert tracking.country_code == "NG"

    def test_update_tracking_rejects_invalid_metadata(self):
        tracking = PaymentLinkShareTrackingFactory(
            metadata={"valid": True},
        )

        with pytest.raises(ValidationError):
            PaymentLinkShareTrackingService.update_tracking(
                tracking.pk,
                metadata=["invalid"],
            )

        tracking.refresh_from_db()
        assert tracking.metadata == {"valid": True}

    def test_update_tracking_raises_for_missing_record(self):
        with pytest.raises(PaymentLinkShareTracking.DoesNotExist):
            PaymentLinkShareTrackingService.update_tracking(
                uuid4(),
                visitor_id="visitor",
            )

    def test_update_tracking_does_not_change_share_relationship(self):
        tracking = PaymentLinkShareTrackingFactory()
        original_share_id = tracking.share_id
        another_share = PaymentLinkShareForTrackingFactory()

        with pytest.raises(ValidationError):
            PaymentLinkShareTrackingService.update_tracking(
                tracking.pk,
                share=another_share,
            )

        tracking.refresh_from_db()
        assert tracking.share_id == original_share_id

    def test_update_tracking_persists_event_type_change(self):
        tracking = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.VIEWED,
        )

        updated = PaymentLinkShareTrackingService.update_tracking(
            tracking.pk,
            event_type=PaymentLinkShareTracking.EventType.CLICKED,
        )

        tracking.refresh_from_db()

        assert updated.event_type == PaymentLinkShareTracking.EventType.CLICKED
        assert tracking.event_type == PaymentLinkShareTracking.EventType.CLICKED

    def test_update_tracking_persists_tracked_at_change(self):
        tracking = PaymentLinkShareTrackingFactory()
        new_tracked_at = timezone.now() - timedelta(days=5)

        updated = PaymentLinkShareTrackingService.update_tracking(
            tracking.pk,
            tracked_at=new_tracked_at,
        )

        tracking.refresh_from_db()

        assert updated.tracked_at == new_tracked_at
        assert tracking.tracked_at == new_tracked_at

    def test_update_tracking_persists_updated_at(self):
        tracking = PaymentLinkShareTrackingFactory()
        original_updated_at = tracking.updated_at

        updated = PaymentLinkShareTrackingService.update_tracking(
            tracking.pk,
            visitor_id="updated-at-visitor",
        )

        assert updated.updated_at >= original_updated_at

    def test_update_tracking_accepts_all_supported_fields(self):
        tracking = PaymentLinkShareTrackingFactory()
        new_tracked_at = timezone.now() - timedelta(hours=1)

        updated = PaymentLinkShareTrackingService.update_tracking(
            tracking.pk,
            event_type=PaymentLinkShareTracking.EventType.OPENED,
            tracked_at=new_tracked_at,
            visitor_id="all-fields-visitor",
            session_id="all-fields-session",
            ip_address="192.0.2.10",
            user_agent="Test User Agent",
            device_type=PaymentLinkShareTracking.DeviceType.TABLET,
            browser="Firefox",
            operating_system="Ubuntu",
            referrer_url="https://example.com/referrer",
            destination_url="https://example.com/destination",
            country_code="NG",
            region="Lagos",
            city="Ikeja",
            metadata={"campaign": "test"},
        )

        tracking.refresh_from_db()

        assert updated.event_type == PaymentLinkShareTracking.EventType.OPENED
        assert tracking.tracked_at == new_tracked_at
        assert tracking.visitor_id == "all-fields-visitor"
        assert tracking.session_id == "all-fields-session"
        assert tracking.ip_address == "192.0.2.10"
        assert tracking.user_agent == "Test User Agent"
        assert tracking.device_type == PaymentLinkShareTracking.DeviceType.TABLET
        assert tracking.browser == "Firefox"
        assert tracking.operating_system == "Ubuntu"
        assert tracking.referrer_url == "https://example.com/referrer"
        assert tracking.destination_url == "https://example.com/destination"
        assert tracking.country_code == "NG"
        assert tracking.region == "Lagos"
        assert tracking.city == "Ikeja"
        assert tracking.metadata == {"campaign": "test"}


class TestPaymentLinkShareTrackingServiceDeletion:
    def test_delete_tracking_deletes_record(self):
        tracking = PaymentLinkShareTrackingFactory()
        tracking_id = tracking.pk

        result = PaymentLinkShareTrackingService.delete_tracking(tracking_id)

        assert result[0] == 1
        assert not PaymentLinkShareTracking.objects.filter(
            pk=tracking_id,
        ).exists()

    def test_delete_tracking_returns_django_delete_result(self):
        tracking = PaymentLinkShareTrackingFactory()

        result = PaymentLinkShareTrackingService.delete_tracking(tracking.pk)

        assert isinstance(result, tuple)
        assert len(result) == 2
        assert isinstance(result[0], int)
        assert isinstance(result[1], dict)

    def test_delete_tracking_raises_for_missing_record(self):
        with pytest.raises(PaymentLinkShareTracking.DoesNotExist):
            PaymentLinkShareTrackingService.delete_tracking(uuid4())

    def test_delete_tracking_for_share_deletes_all_share_records(self):
        share = PaymentLinkShareForTrackingFactory()
        PaymentLinkShareTrackingFactory.create_batch(3, share=share)
        unrelated = PaymentLinkShareTrackingFactory()

        result = PaymentLinkShareTrackingService.delete_tracking_for_share(
            share.pk,
        )

        assert result[0] == 3
        assert not PaymentLinkShareTracking.objects.filter(
            share=share,
        ).exists()
        assert PaymentLinkShareTracking.objects.filter(
            pk=unrelated.pk,
        ).exists()

    def test_delete_tracking_for_share_returns_zero_when_no_records_exist(self):
        share = PaymentLinkShareForTrackingFactory()

        result = PaymentLinkShareTrackingService.delete_tracking_for_share(
            share.pk,
        )

        assert result[0] == 0
        assert result[1] == {}

    def test_delete_tracking_for_share_returns_delete_result_tuple(self):
        share = PaymentLinkShareForTrackingFactory()
        PaymentLinkShareTrackingFactory(share=share)

        result = PaymentLinkShareTrackingService.delete_tracking_for_share(
            share.pk,
        )

        assert isinstance(result, tuple)
        assert len(result) == 2
        assert isinstance(result[0], int)
        assert isinstance(result[1], dict)


class TestPaymentLinkShareTrackingServiceTransactions:
    def test_create_tracking_is_atomic(self):
        method = PaymentLinkShareTrackingService.create_tracking

        assert hasattr(method, "atomic")

    def test_record_event_is_atomic(self):
        method = PaymentLinkShareTrackingService.record_event

        assert hasattr(method, "atomic")

    def test_update_tracking_is_atomic(self):
        method = PaymentLinkShareTrackingService.update_tracking

        assert hasattr(method, "atomic")

    def test_delete_tracking_is_atomic(self):
        method = PaymentLinkShareTrackingService.delete_tracking

        assert hasattr(method, "atomic")

    def test_delete_tracking_for_share_is_atomic(self):
        method = PaymentLinkShareTrackingService.delete_tracking_for_share

        assert hasattr(method, "atomic")