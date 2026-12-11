from __future__ import annotations

import uuid

import pytest
from django.core.exceptions import ValidationError
from django.db.models import CASCADE
from django.utils import timezone

from core.finance.payment_links.models.distribution.payment_link_share_tracking import (
    PaymentLinkShareTracking,
)
from core.finance.payment_links.tests.factories.payment_link_share_tracking_factory import (
    PaymentLinkShareTrackingFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentLinkShareTrackingFactory:
    def test_factory_creates_tracking_record(self):
        tracking = PaymentLinkShareTrackingFactory()

        assert isinstance(tracking, PaymentLinkShareTracking)
        assert isinstance(tracking.pk, uuid.UUID)
        assert tracking.share_id is not None
        assert tracking.event_type == PaymentLinkShareTracking.EventType.VIEWED

    def test_factory_creates_valid_related_share(self):
        tracking = PaymentLinkShareTrackingFactory()

        assert tracking.share.payment_link_id is not None
        assert tracking.share.share_token
        assert tracking.share.status == tracking.share.Status.SHARED
        assert tracking.share.shared_at is not None

    def test_factory_generates_distinct_visitor_and_session_ids(self):
        first = PaymentLinkShareTrackingFactory()
        second = PaymentLinkShareTrackingFactory()

        assert first.visitor_id != second.visitor_id
        assert first.session_id != second.session_id

    def test_factory_supports_field_overrides(self):
        tracking = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.CONVERTED,
            device_type=PaymentLinkShareTracking.DeviceType.MOBILE,
            country_code="US",
            city="New York",
        )

        assert tracking.event_type == PaymentLinkShareTracking.EventType.CONVERTED
        assert tracking.device_type == PaymentLinkShareTracking.DeviceType.MOBILE
        assert tracking.country_code == "US"
        assert tracking.city == "New York"


class TestPaymentLinkShareTrackingModel:
    def test_creates_record_with_uuid_primary_key(self):
        tracking = PaymentLinkShareTrackingFactory()

        assert isinstance(tracking.pk, uuid.UUID)

    def test_uses_expected_database_table(self):
        assert (
            PaymentLinkShareTracking._meta.db_table
            == "finance_payment_link_share_tracking"
        )

    def test_uses_expected_verbose_names(self):
        assert (
            PaymentLinkShareTracking._meta.verbose_name
            == "Payment Link Share Tracking"
        )
        assert (
            PaymentLinkShareTracking._meta.verbose_name_plural
            == "Payment Link Share Tracking Records"
        )

    def test_uses_expected_ordering(self):
        assert PaymentLinkShareTracking._meta.ordering == [
            "-tracked_at",
            "-created_at",
        ]

    def test_string_representation(self):
        tracking = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.VIEWED,
        )

        assert str(tracking) == (
            f"Viewed - {tracking.share.share_token} "
            f"({tracking.tracked_at.isoformat()})"
        )

    def test_default_metadata_is_dictionary(self):
        tracking = PaymentLinkShareTrackingFactory(metadata={})

        assert tracking.metadata == {}

    def test_optional_fields_accept_empty_values(self):
        tracking = PaymentLinkShareTrackingFactory(
            visitor_id="",
            session_id="",
            ip_address=None,
            user_agent="",
            browser="",
            operating_system="",
            referrer_url="",
            destination_url="",
            country_code="",
            region="",
            city="",
            metadata={},
        )

        assert tracking.visitor_id == ""
        assert tracking.session_id == ""
        assert tracking.ip_address is None
        assert tracking.user_agent == ""
        assert tracking.browser == ""
        assert tracking.operating_system == ""
        assert tracking.referrer_url == ""
        assert tracking.destination_url == ""
        assert tracking.country_code == ""
        assert tracking.region == ""
        assert tracking.city == ""

    def test_share_relationship_uses_expected_related_name(self):
        tracking = PaymentLinkShareTrackingFactory()

        assert tracking in tracking.share.tracking_records.all()

    def test_foreign_key_uses_cascade_deletion(self):
        field = PaymentLinkShareTracking._meta.get_field("share")

        assert field.remote_field.on_delete is CASCADE
        assert field.remote_field.related_name == "tracking_records"

    def test_deleting_share_cascades_to_tracking_records(self):
        tracking = PaymentLinkShareTrackingFactory()
        tracking_id = tracking.pk
        share = tracking.share

        share.delete()

        assert not PaymentLinkShareTracking.objects.filter(
            pk=tracking_id
        ).exists()

    def test_multiple_tracking_records_can_belong_to_same_share(self):
        first = PaymentLinkShareTrackingFactory()
        second = PaymentLinkShareTrackingFactory(
            share=first.share,
            event_type=PaymentLinkShareTracking.EventType.CLICKED,
        )

        assert first.share_id == second.share_id
        assert first.share.tracking_records.count() == 2

    def test_all_event_types_are_available(self):
        expected = {
            "created",
            "shared",
            "viewed",
            "clicked",
            "opened",
            "copied",
            "downloaded",
            "converted",
            "expired",
            "revoked",
            "other",
        }

        actual = {
            value
            for value, _label in PaymentLinkShareTracking.EventType.choices
        }

        assert actual == expected

    def test_all_device_types_are_available(self):
        expected = {
            "desktop",
            "mobile",
            "tablet",
            "bot",
            "unknown",
        }

        actual = {
            value
            for value, _label in PaymentLinkShareTracking.DeviceType.choices
        }

        assert actual == expected

    @pytest.mark.parametrize(
        "event_type",
        [
            PaymentLinkShareTracking.EventType.VIEWED,
            PaymentLinkShareTracking.EventType.CLICKED,
            PaymentLinkShareTracking.EventType.OPENED,
            PaymentLinkShareTracking.EventType.COPIED,
            PaymentLinkShareTracking.EventType.DOWNLOADED,
        ],
    )
    def test_engagement_event_classification(self, event_type):
        tracking = PaymentLinkShareTrackingFactory(
            event_type=event_type,
        )

        assert tracking.is_engagement_event is True
        assert tracking.is_conversion_event is False
        assert tracking.is_lifecycle_event is False

    @pytest.mark.parametrize(
        "event_type",
        [
            PaymentLinkShareTracking.EventType.CREATED,
            PaymentLinkShareTracking.EventType.SHARED,
            PaymentLinkShareTracking.EventType.EXPIRED,
            PaymentLinkShareTracking.EventType.REVOKED,
        ],
    )
    def test_lifecycle_event_classification(self, event_type):
        tracking = PaymentLinkShareTrackingFactory(
            event_type=event_type,
        )

        assert tracking.is_lifecycle_event is True
        assert tracking.is_engagement_event is False
        assert tracking.is_conversion_event is False

    def test_conversion_event_classification(self):
        tracking = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.CONVERTED,
        )

        assert tracking.is_conversion_event is True
        assert tracking.is_engagement_event is False
        assert tracking.is_lifecycle_event is False

    def test_other_event_is_not_classified(self):
        tracking = PaymentLinkShareTrackingFactory(
            event_type=PaymentLinkShareTracking.EventType.OTHER,
        )

        assert tracking.is_engagement_event is False
        assert tracking.is_conversion_event is False
        assert tracking.is_lifecycle_event is False

    def test_clean_accepts_valid_tracking_data(self):
        tracking = PaymentLinkShareTrackingFactory(
            country_code="NG",
            metadata={"campaign": "email"},
        )

        tracking.full_clean()

    def test_clean_accepts_empty_country_code(self):
        tracking = PaymentLinkShareTrackingFactory(
            country_code="",
        )

        tracking.full_clean()

    @pytest.mark.parametrize(
        "country_code",
        [
            "N",
            "NGA",
            "1G",
            "N1",
            "NG1",
            " ",
        ],
    )
    def test_clean_rejects_invalid_country_code(self, country_code):
        tracking = PaymentLinkShareTrackingFactory(
            country_code=country_code,
        )

        with pytest.raises(ValidationError) as exc_info:
            tracking.full_clean()

        assert "country_code" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "metadata",
        [
            None,
            [],
            "invalid",
            123,
            True,
        ],
    )
    def test_clean_rejects_non_dictionary_metadata(self, metadata):
        tracking = PaymentLinkShareTrackingFactory(
            metadata=metadata,
        )

        with pytest.raises(ValidationError) as exc_info:
            tracking.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_record_event_persists_tracking_record(self):
        share = PaymentLinkShareTrackingFactory().share
        tracked_at = timezone.now()
        metadata = {"campaign": "newsletter"}

        tracking = PaymentLinkShareTracking.record_event(
            share=share,
            event_type=PaymentLinkShareTracking.EventType.CLICKED,
            tracked_at=tracked_at,
            visitor_id="visitor-123",
            session_id="session-123",
            device_type=PaymentLinkShareTracking.DeviceType.MOBILE,
            country_code="NG",
            metadata=metadata,
        )

        assert tracking.pk is not None
        assert tracking.share_id == share.pk
        assert tracking.event_type == PaymentLinkShareTracking.EventType.CLICKED
        assert tracking.tracked_at == tracked_at
        assert tracking.visitor_id == "visitor-123"
        assert tracking.session_id == "session-123"
        assert tracking.device_type == PaymentLinkShareTracking.DeviceType.MOBILE
        assert tracking.country_code == "NG"
        assert tracking.metadata == metadata
        assert PaymentLinkShareTracking.objects.filter(
            pk=tracking.pk
        ).exists()

    def test_record_event_defaults_tracked_at(self):
        share = PaymentLinkShareTrackingFactory().share

        before = timezone.now()
        tracking = PaymentLinkShareTracking.record_event(
            share=share,
            event_type=PaymentLinkShareTracking.EventType.VIEWED,
        )
        after = timezone.now()

        assert before <= tracking.tracked_at <= after

    def test_record_event_defaults_metadata_to_empty_dictionary(self):
        share = PaymentLinkShareTrackingFactory().share

        tracking = PaymentLinkShareTracking.record_event(
            share=share,
            event_type=PaymentLinkShareTracking.EventType.VIEWED,
        )

        assert tracking.metadata == {}

    def test_record_event_rejects_invalid_country_code(self):
        share = PaymentLinkShareTrackingFactory().share

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkShareTracking.record_event(
                share=share,
                event_type=PaymentLinkShareTracking.EventType.VIEWED,
                country_code="NGA",
            )

        assert "country_code" in exc_info.value.message_dict

    def test_record_event_rejects_non_dictionary_metadata(self):
        share = PaymentLinkShareTrackingFactory().share

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkShareTracking.record_event(
                share=share,
                event_type=PaymentLinkShareTracking.EventType.VIEWED,
                metadata=["invalid"],
            )

        assert "metadata" in exc_info.value.message_dict

    def test_record_event_rejects_invalid_event_type(self):
        share = PaymentLinkShareTrackingFactory().share

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkShareTracking.record_event(
                share=share,
                event_type="invalid_event",
            )

        assert "event_type" in exc_info.value.message_dict

    def test_record_event_rejects_invalid_ip_address(self):
        share = PaymentLinkShareTrackingFactory().share

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkShareTracking.record_event(
                share=share,
                event_type=PaymentLinkShareTracking.EventType.VIEWED,
                ip_address="not-an-ip-address",
            )

        assert "ip_address" in exc_info.value.message_dict

    def test_indexes_are_declared(self):
        index_names = {
            index.name
            for index in PaymentLinkShareTracking._meta.indexes
        }

        assert index_names == {
            "plst_share_event_idx",
            "plst_share_tracked_idx",
            "plst_event_tracked_idx",
            "plst_visitor_tracked_idx",
            "plst_session_tracked_idx",
            "plst_device_tracked_idx",
        }

    def test_country_code_check_constraint_is_declared(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentLinkShareTracking._meta.constraints
        }

        assert "plst_valid_country_code" in constraint_names

    def test_created_and_updated_timestamps_are_populated(self):
        tracking = PaymentLinkShareTrackingFactory()

        assert tracking.created_at is not None
        assert tracking.updated_at is not None

    def test_updated_at_changes_when_record_is_saved(self):
        tracking = PaymentLinkShareTrackingFactory()
        original_updated_at = tracking.updated_at

        tracking.city = "Abuja"
        tracking.save()
        tracking.refresh_from_db()

        assert tracking.updated_at >= original_updated_at
        assert tracking.city == "Abuja"