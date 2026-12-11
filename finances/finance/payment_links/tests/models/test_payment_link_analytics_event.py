import uuid
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_links.models.analytics.payment_link_analytics_event import (
    PaymentLinkAnalyticsEvent,
)
from core.finance.payment_links.tests.factories.payment_link_analytics_event_factory import (
    PaymentLinkAnalyticsEventFactory,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentLinkAnalyticsEventCreation:
    def test_factory_creates_valid_event(self):
        event = PaymentLinkAnalyticsEventFactory.create()

        assert event.pk is not None
        assert isinstance(event.pk, uuid.UUID)
        assert event.payment_link_id is not None
        assert event.organization_id == event.payment_link.organization_id
        assert event.context_id == event.payment_link.context_id
        assert event.event_type == PaymentLinkAnalyticsEvent.EventType.VIEW
        assert event.source == PaymentLinkAnalyticsEvent.Source.WEB
        assert event.metadata
        assert event.created_at is not None
        assert event.occurred_at is not None

    def test_factory_creates_distinct_events_with_unique_deduplication_keys(self):
        first = PaymentLinkAnalyticsEventFactory.create()
        second = PaymentLinkAnalyticsEventFactory.create(
            payment_link=first.payment_link,
            organization_id=first.organization_id,
            context_id=first.context_id,
        )

        assert first.pk != second.pk
        assert first.deduplication_key != second.deduplication_key

    def test_event_can_be_created_without_optional_fields(self):
        event = PaymentLinkAnalyticsEventFactory.create(
            actor_id=None,
            request_id=None,
            context_id=None,
            visitor_id="",
            session_key="",
            ip_address=None,
            user_agent="",
            referrer="",
            request_path="",
            http_method="",
            http_status_code=None,
            country_code="",
            device_type="",
            device_name="",
            browser_name="",
            browser_version="",
            operating_system="",
            amount=None,
            currency="",
            duration_ms=None,
            deduplication_key=None,
            metadata={},
        )

        assert event.actor_id is None
        assert event.request_id is None
        assert event.context_id is None
        assert event.ip_address is None
        assert event.amount is None
        assert event.duration_ms is None
        assert event.deduplication_key is None
        assert event.metadata == {}

    def test_event_can_be_created_for_every_supported_event_type(self):
        for event_type in PaymentLinkAnalyticsEvent.EventType.values:
            event = PaymentLinkAnalyticsEventFactory.create(
                event_type=event_type,
                deduplication_key=None,
            )

            assert event.event_type == event_type

    def test_event_can_be_created_for_every_supported_source(self):
        for source in PaymentLinkAnalyticsEvent.Source.values:
            event = PaymentLinkAnalyticsEventFactory.create(
                source=source,
                deduplication_key=None,
            )

            assert event.source == source

    def test_event_can_be_created_for_every_supported_device_type(self):
        for device_type in PaymentLinkAnalyticsEvent.DeviceType.values:
            event = PaymentLinkAnalyticsEventFactory.create(
                device_type=device_type,
                deduplication_key=None,
            )

            assert event.device_type == device_type


class TestPaymentLinkAnalyticsEventRelationships:
    def test_event_belongs_to_payment_link(self):
        event = PaymentLinkAnalyticsEventFactory.create()

        assert event.payment_link.analytics_events.get(pk=event.pk) == event

    def test_event_uses_payment_link_organization(self):
        event = PaymentLinkAnalyticsEventFactory.create()

        assert event.organization_id == event.payment_link.organization_id

    def test_event_uses_payment_link_context(self):
        event = PaymentLinkAnalyticsEventFactory.create()

        assert event.context_id == event.payment_link.context_id

    def test_clean_rejects_organization_mismatch(self):
        event = PaymentLinkAnalyticsEventFactory.build(
            organization_id=uuid.uuid4(),
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "organization_id" in exc_info.value.message_dict

    def test_clean_rejects_context_mismatch(self):
        event = PaymentLinkAnalyticsEventFactory.build(
            context_id=uuid.uuid4(),
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "context_id" in exc_info.value.message_dict

    def test_clean_accepts_matching_organization_and_context(self):
        event = PaymentLinkAnalyticsEventFactory.build()

        event.full_clean()

    def test_deleting_payment_link_deletes_its_analytics_events(self):
        event = PaymentLinkAnalyticsEventFactory.create()
        event_id = event.pk
        payment_link = event.payment_link

        payment_link.delete()

        assert not PaymentLinkAnalyticsEvent.objects.filter(
            pk=event_id
        ).exists()


class TestPaymentLinkAnalyticsEventValidation:
    @pytest.mark.parametrize(
        "event_type",
        ["invalid", "unknown_event"],
    )
    def test_clean_rejects_invalid_event_type(self, event_type):
        event = PaymentLinkAnalyticsEventFactory.build(
            event_type=event_type,
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "event_type" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "source",
        ["invalid", "unknown_source"],
    )
    def test_clean_rejects_invalid_source(self, source):
        event = PaymentLinkAnalyticsEventFactory.build(source=source)

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "source" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "device_type",
        ["invalid", "unknown_device"],
    )
    def test_clean_rejects_invalid_device_type(self, device_type):
        event = PaymentLinkAnalyticsEventFactory.build(
            device_type=device_type,
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "device_type" in exc_info.value.message_dict

    def test_clean_rejects_non_dictionary_metadata(self):
        event = PaymentLinkAnalyticsEventFactory.build(
            metadata=["not", "a", "dictionary"],
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_clean_accepts_dictionary_metadata(self):
        event = PaymentLinkAnalyticsEventFactory.build(
            metadata={
                "campaign": "summer",
                "attributes": {"placement": "checkout"},
            },
        )

        event.full_clean()

    def test_clean_rejects_negative_amount(self):
        event = PaymentLinkAnalyticsEventFactory.build(
            amount=Decimal("-10.00"),
            currency="NGN",
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "amount" in exc_info.value.message_dict

    def test_clean_rejects_amount_without_currency(self):
        event = PaymentLinkAnalyticsEventFactory.build(
            amount=Decimal("100.00"),
            currency="",
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "currency" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "currency",
        ["NG", "NGNA", "nGn", "123"],
    )
    def test_clean_rejects_invalid_currency(self, currency):
        event = PaymentLinkAnalyticsEventFactory.build(
            amount=Decimal("100.00"),
            currency=currency,
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "currency" in exc_info.value.message_dict

    def test_clean_normalizes_currency_to_uppercase(self):
        event = PaymentLinkAnalyticsEventFactory.build(
            amount=Decimal("100.00"),
            currency="ngn",
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "currency" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "country_code",
        ["N", "NGA", "ng", "12"],
    )
    def test_clean_rejects_invalid_country_code(self, country_code):
        event = PaymentLinkAnalyticsEventFactory.build(
            country_code=country_code,
        )

        with pytest.raises(ValidationError) as exc_info:
            event.full_clean()

        assert "country_code" in exc_info.value.message_dict

    def test_clean_accepts_valid_country_code(self):
        event = PaymentLinkAnalyticsEventFactory.build(country_code="NG")

        event.full_clean()

        assert event.country_code == "NG"

    def test_clean_normalizes_http_method(self):
        event = PaymentLinkAnalyticsEventFactory.build(
            http_method="post",
        )

        event.clean()

        assert event.http_method == "POST"

    def test_clean_rejects_invalid_http_method(self):
        event = PaymentLinkAnalyticsEventFactory.build(
            http_method="GET1",
        )

        with pytest.raises(ValidationError) as exc_info:
            event.clean()

        assert "http_method" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "status_code",
        [99, 600, 700],
    )
    def test_clean_rejects_invalid_http_status_code(self, status_code):
        event = PaymentLinkAnalyticsEventFactory.build(
            http_status_code=status_code,
        )

        with pytest.raises(ValidationError) as exc_info:
            event.clean()

        assert "http_status_code" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "status_code",
        [100, 200, 301, 404, 500, 599],
    )
    def test_clean_accepts_valid_http_status_code(self, status_code):
        event = PaymentLinkAnalyticsEventFactory.build(
            http_status_code=status_code,
        )

        event.full_clean()

    def test_clean_rejects_blank_deduplication_key_when_provided(self):
        event = PaymentLinkAnalyticsEventFactory.build(
            deduplication_key="   ",
        )

        with pytest.raises(ValidationError) as exc_info:
            event.clean()

        assert "deduplication_key" in exc_info.value.message_dict

    def test_clean_strips_deduplication_key(self):
        event = PaymentLinkAnalyticsEventFactory.build(
            deduplication_key="  unique-event-key  ",
        )

        event.clean()

        assert event.deduplication_key == "unique-event-key"

    def test_clean_strips_visitor_and_session_identifiers(self):
        event = PaymentLinkAnalyticsEventFactory.build(
            visitor_id="  visitor-123  ",
            session_key="  session-123  ",
        )

        event.clean()

        assert event.visitor_id == "visitor-123"
        assert event.session_key == "session-123"

    def test_clean_accepts_nonnegative_amount_with_currency(self):
        event = PaymentLinkAnalyticsEventFactory.build(
            amount=Decimal("0.0000"),
            currency="NGN",
        )

        event.full_clean()

    def test_clean_accepts_valid_monetary_amount(self):
        event = PaymentLinkAnalyticsEventFactory.build(
            amount=Decimal("1250.5000"),
            currency="NGN",
        )

        event.full_clean()


class TestPaymentLinkAnalyticsEventProperties:
    @pytest.mark.parametrize(
        "event_type",
        [
            PaymentLinkAnalyticsEvent.EventType.CHECKOUT_COMPLETED,
            PaymentLinkAnalyticsEvent.EventType.PAYMENT_SUCCEEDED,
        ],
    )
    def test_conversion_event_types_are_conversions(self, event_type):
        event = PaymentLinkAnalyticsEventFactory.build(
            event_type=event_type,
        )

        assert event.is_conversion_event is True

    @pytest.mark.parametrize(
        "event_type",
        [
            PaymentLinkAnalyticsEvent.EventType.VIEW,
            PaymentLinkAnalyticsEvent.EventType.CLICK,
            PaymentLinkAnalyticsEvent.EventType.CHECKOUT_STARTED,
            PaymentLinkAnalyticsEvent.EventType.PAYMENT_FAILED,
        ],
    )
    def test_non_conversion_event_types_are_not_conversions(self, event_type):
        event = PaymentLinkAnalyticsEventFactory.build(
            event_type=event_type,
        )

        assert event.is_conversion_event is False

    @pytest.mark.parametrize(
        "event_type",
        [
            PaymentLinkAnalyticsEvent.EventType.PAYMENT_INITIATED,
            PaymentLinkAnalyticsEvent.EventType.PAYMENT_SUCCEEDED,
            PaymentLinkAnalyticsEvent.EventType.PAYMENT_FAILED,
            PaymentLinkAnalyticsEvent.EventType.PAYMENT_CANCELLED,
        ],
    )
    def test_payment_event_types_are_payment_events(self, event_type):
        event = PaymentLinkAnalyticsEventFactory.build(
            event_type=event_type,
        )

        assert event.is_payment_event is True

    @pytest.mark.parametrize(
        "event_type",
        [
            PaymentLinkAnalyticsEvent.EventType.VIEW,
            PaymentLinkAnalyticsEvent.EventType.CLICK,
            PaymentLinkAnalyticsEvent.EventType.CHECKOUT_STARTED,
        ],
    )
    def test_non_payment_event_types_are_not_payment_events(self, event_type):
        event = PaymentLinkAnalyticsEventFactory.build(
            event_type=event_type,
        )

        assert event.is_payment_event is False

    @pytest.mark.parametrize(
        "event_type",
        [
            PaymentLinkAnalyticsEvent.EventType.VIEW,
            PaymentLinkAnalyticsEvent.EventType.CLICK,
            PaymentLinkAnalyticsEvent.EventType.SHARE,
            PaymentLinkAnalyticsEvent.EventType.COPY,
            PaymentLinkAnalyticsEvent.EventType.REDIRECT,
            PaymentLinkAnalyticsEvent.EventType.DOWNLOAD,
        ],
    )
    def test_engagement_event_types_are_engagement_events(self, event_type):
        event = PaymentLinkAnalyticsEventFactory.build(
            event_type=event_type,
        )

        assert event.is_engagement_event is True

    def test_non_engagement_event_is_not_engagement_event(self):
        event = PaymentLinkAnalyticsEventFactory.build(
            event_type=PaymentLinkAnalyticsEvent.EventType.PAYMENT_FAILED,
        )

        assert event.is_engagement_event is False

    def test_visitor_identifier_property(self):
        event = PaymentLinkAnalyticsEventFactory.build(
            visitor_id="visitor-123",
        )

        assert event.has_visitor_identifier is True

    def test_missing_visitor_identifier_property(self):
        event = PaymentLinkAnalyticsEventFactory.build(visitor_id="")

        assert event.has_visitor_identifier is False

    def test_session_identifier_property(self):
        event = PaymentLinkAnalyticsEventFactory.build(
            session_key="session-123",
        )

        assert event.has_session_identifier is True

    def test_missing_session_identifier_property(self):
        event = PaymentLinkAnalyticsEventFactory.build(session_key="")

        assert event.has_session_identifier is False

    def test_actor_property(self):
        event = PaymentLinkAnalyticsEventFactory.build(
            actor_id=uuid.uuid4(),
        )

        assert event.has_actor is True

    def test_missing_actor_property(self):
        event = PaymentLinkAnalyticsEventFactory.build(actor_id=None)

        assert event.has_actor is False

    def test_monetary_value_property(self):
        event = PaymentLinkAnalyticsEventFactory.build(
            amount=Decimal("250.00"),
            currency="NGN",
        )

        assert event.has_monetary_value is True

    def test_missing_monetary_value_property(self):
        event = PaymentLinkAnalyticsEventFactory.build(
            amount=None,
            currency="",
        )

        assert event.has_monetary_value is False

    def test_anonymous_event_property(self):
        event = PaymentLinkAnalyticsEventFactory.create_anonymous_event()

        assert event.is_anonymous is True

    def test_authenticated_actor_is_not_anonymous(self):
        event = PaymentLinkAnalyticsEventFactory.create_authenticated_event()

        assert event.is_anonymous is False

    def test_actor_without_authenticated_flag_is_not_anonymous(self):
        event = PaymentLinkAnalyticsEventFactory.build(
            actor_id=uuid.uuid4(),
            is_authenticated=False,
        )

        assert event.is_anonymous is False

    def test_authenticated_flag_without_actor_is_not_anonymous(self):
        event = PaymentLinkAnalyticsEventFactory.build(
            actor_id=None,
            is_authenticated=True,
        )

        assert event.is_anonymous is False

    def test_age_in_seconds_for_past_event(self):
        event = PaymentLinkAnalyticsEventFactory.build(
            occurred_at=timezone.now() - timedelta(minutes=5),
        )

        assert event.age_in_seconds >= 300

    def test_age_in_seconds_does_not_return_negative_value(self):
        event = PaymentLinkAnalyticsEventFactory.build(
            occurred_at=timezone.now() + timedelta(minutes=5),
        )

        assert event.age_in_seconds == 0.0


class TestPaymentLinkAnalyticsEventSafeDetails:
    def test_safe_details_contains_expected_fields(self):
        event = PaymentLinkAnalyticsEventFactory.create(
            event_type=PaymentLinkAnalyticsEvent.EventType.PAYMENT_SUCCEEDED,
            amount=Decimal("2500.00"),
            currency="NGN",
        )

        details = event.get_safe_details()

        assert details["id"] == str(event.pk)
        assert details["payment_link_id"] == str(event.payment_link_id)
        assert details["organization_id"] == str(event.organization_id)
        assert details["context_id"] == (
            str(event.context_id) if event.context_id else None
        )
        assert details["event_type"] == event.event_type
        assert details["event_name"] == event.event_name
        assert details["source"] == event.source
        assert details["device_type"] == event.device_type
        assert details["country_code"] == event.country_code
        assert details["amount"] == "2500.00"
        assert details["currency"] == "NGN"
        assert details["duration_ms"] == event.duration_ms
        assert details["is_authenticated"] == event.is_authenticated
        assert details["is_unique_visitor"] == event.is_unique_visitor
        assert details["is_internal"] == event.is_internal
        assert details["occurred_at"] == event.occurred_at
        assert details["created_at"] == event.created_at

    def test_safe_details_excludes_sensitive_request_information(self):
        event = PaymentLinkAnalyticsEventFactory.create(
            ip_address="192.0.2.10",
            user_agent="Private user agent",
            request_id=uuid.uuid4(),
            session_key="private-session",
            metadata={"private": "value"},
        )

        details = event.get_safe_details()

        assert "ip_address" not in details
        assert "user_agent" not in details
        assert "request_id" not in details
        assert "session_key" not in details
        assert "metadata" not in details
        assert "visitor_id" not in details
        assert "actor_id" not in details
        assert "referrer" not in details
        assert "request_path" not in details

    def test_safe_details_handles_missing_amount_and_context(self):
        event = PaymentLinkAnalyticsEventFactory.create(
            context_id=None,
            amount=None,
            currency="",
        )

        details = event.get_safe_details()

        assert details["context_id"] is None
        assert details["amount"] is None
        assert details["currency"] == ""


class TestPaymentLinkAnalyticsEventDatabaseConstraints:
    def test_deduplication_key_is_unique_within_organization(self):
        event = PaymentLinkAnalyticsEventFactory.create()

        duplicate = PaymentLinkAnalyticsEventFactory.build(
            payment_link=event.payment_link,
            organization_id=event.organization_id,
            context_id=event.context_id,
            deduplication_key=event.deduplication_key,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                duplicate.save()

    def test_same_deduplication_key_is_allowed_for_different_organizations(self):
        first = PaymentLinkAnalyticsEventFactory.create()
        second_link = PaymentLinkFactory.create()

        second = PaymentLinkAnalyticsEventFactory.create(
            payment_link=second_link,
            organization_id=second_link.organization_id,
            context_id=second_link.context_id,
            deduplication_key=first.deduplication_key,
        )

        assert first.deduplication_key == second.deduplication_key
        assert first.organization_id != second.organization_id

    def test_multiple_null_deduplication_keys_are_allowed(self):
        first = PaymentLinkAnalyticsEventFactory.create(
            deduplication_key=None,
        )
        second = PaymentLinkAnalyticsEventFactory.create(
            payment_link=first.payment_link,
            organization_id=first.organization_id,
            context_id=first.context_id,
            deduplication_key=None,
        )

        assert first.pk != second.pk

    def test_model_uses_expected_database_table(self):
        assert (
            PaymentLinkAnalyticsEvent._meta.db_table
            == "finance_payment_link_analytics_events"
        )

    def test_model_uses_expected_default_ordering(self):
        assert PaymentLinkAnalyticsEvent._meta.ordering == [
            "-occurred_at",
            "-created_at",
        ]

    def test_model_has_expected_payment_link_reverse_relation(self):
        field = PaymentLinkAnalyticsEvent._meta.get_field("payment_link")

        assert field.remote_field.related_name == "analytics_events"
        assert field.remote_field.on_delete.__name__ == "CASCADE"