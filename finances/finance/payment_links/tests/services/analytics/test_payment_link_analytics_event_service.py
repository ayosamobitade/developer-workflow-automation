from __future__ import annotations

from decimal import Decimal
from unittest.mock import patch
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from core.finance.payment_links.models.analytics.payment_link_analytics_event import (
    PaymentLinkAnalyticsEvent,
)
from core.finance.payment_links.models.core.payment_link import PaymentLink
from core.finance.payment_links.services.analytics.payment_link_analytics_event_service import (
    PaymentLinkAnalyticsEventService,
)


class PaymentLinkAnalyticsEventServiceTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.organization_id = uuid4()
        cls.other_organization_id = uuid4()
        cls.context_id = uuid4()
        cls.other_context_id = uuid4()

        cls.payment_link = PaymentLink.objects.create(
            organization_id=cls.organization_id,
            context_id=cls.context_id,
            name="Test payment link",
            title="Test payment link",
            slug=f"test-payment-link-{uuid4().hex[:8]}",
        )
        cls.second_payment_link = PaymentLink.objects.create(
            organization_id=cls.organization_id,
            context_id=cls.context_id,
            name="Second payment link",
            title="Second payment link",
            slug=f"second-payment-link-{uuid4().hex[:8]}",
        )
        cls.other_organization_payment_link = PaymentLink.objects.create(
            organization_id=cls.other_organization_id,
            context_id=cls.other_context_id,
            name="Other organization payment link",
            title="Other organization payment link",
            slug=f"other-payment-link-{uuid4().hex[:8]}",
        )

    def create_event(self, **overrides):
        data = {
            "organization_id": self.organization_id,
            "payment_link_id": self.payment_link.pk,
            "event_type": PaymentLinkAnalyticsEvent.EventType.VIEW,
        }
        data.update(overrides)
        return PaymentLinkAnalyticsEventService.create_event(**data)

    def record_event(self, **overrides):
        data = {
            "organization_id": self.organization_id,
            "payment_link_id": self.payment_link.pk,
            "event_type": PaymentLinkAnalyticsEvent.EventType.VIEW,
        }
        data.update(overrides)
        return PaymentLinkAnalyticsEventService.record_event(**data)

    def test_create_event_persists_valid_event(self):
        event = self.create_event(
            event_name="Payment page viewed",
            visitor_id="visitor-1",
            session_key="session-1",
            source=PaymentLinkAnalyticsEvent.Source.WEB,
            metadata={"campaign": "launch"},
        )

        self.assertTrue(
            PaymentLinkAnalyticsEvent.objects.filter(pk=event.pk).exists()
        )
        self.assertEqual(event.organization_id, self.organization_id)
        self.assertEqual(event.payment_link_id, self.payment_link.pk)
        self.assertEqual(event.context_id, None)
        self.assertEqual(event.event_name, "Payment page viewed")
        self.assertEqual(event.visitor_id, "visitor-1")
        self.assertEqual(event.session_key, "session-1")
        self.assertEqual(event.metadata, {"campaign": "launch"})

    def test_create_event_uses_empty_metadata_when_none_is_supplied(self):
        event = self.create_event(metadata=None)

        self.assertEqual(event.metadata, {})

    def test_create_event_uses_current_time_when_occurred_at_is_omitted(self):
        before = timezone.now()

        event = self.create_event()

        after = timezone.now()
        self.assertGreaterEqual(event.occurred_at, before)
        self.assertLessEqual(event.occurred_at, after)

    def test_create_event_preserves_supplied_occurred_at(self):
        occurred_at = timezone.now() - timezone.timedelta(hours=2)

        event = self.create_event(occurred_at=occurred_at)

        self.assertEqual(event.occurred_at, occurred_at)

    def test_create_event_normalizes_fields_during_model_validation(self):
        event = self.create_event(
            http_method=" get ",
            currency="ngn",
            country_code="ng",
            visitor_id=" visitor-1 ",
            session_key=" session-1 ",
        )

        self.assertEqual(event.http_method, "GET")
        self.assertEqual(event.currency, "NGN")
        self.assertEqual(event.country_code, "NG")
        self.assertEqual(event.visitor_id, "visitor-1")
        self.assertEqual(event.session_key, "session-1")

    def test_create_event_accepts_valid_monetary_data(self):
        event = self.create_event(
            amount=Decimal("1250.5000"),
            currency="NGN",
        )

        self.assertEqual(event.amount, Decimal("1250.5000"))
        self.assertEqual(event.currency, "NGN")

    def test_create_event_rejects_payment_link_from_another_organization(self):
        with self.assertRaises(ValidationError) as raised:
            self.create_event(
                payment_link_id=self.other_organization_payment_link.pk,
            )

        self.assertIn("payment_link_id", raised.exception.message_dict)

    def test_create_event_rejects_nonexistent_payment_link(self):
        with self.assertRaises(ValidationError) as raised:
            self.create_event(payment_link_id=uuid4())

        self.assertIn("payment_link_id", raised.exception.message_dict)

    def test_create_event_rejects_context_that_does_not_match_payment_link(self):
        with self.assertRaises(ValidationError) as raised:
            self.create_event(context_id=self.other_context_id)

        self.assertIn("context_id", raised.exception.message_dict)

    def test_create_event_rejects_unsupported_event_type(self):
        with self.assertRaises(ValidationError) as raised:
            self.create_event(event_type="unsupported")

        self.assertIn("event_type", raised.exception.message_dict)

    def test_create_event_rejects_unsupported_source(self):
        with self.assertRaises(ValidationError) as raised:
            self.create_event(source="unsupported")

        self.assertIn("source", raised.exception.message_dict)

    def test_create_event_rejects_unsupported_device_type(self):
        with self.assertRaises(ValidationError) as raised:
            self.create_event(device_type="unsupported")

        self.assertIn("device_type", raised.exception.message_dict)

    def test_create_event_rejects_non_dictionary_metadata(self):
        with self.assertRaises(ValidationError) as raised:
            self.create_event(metadata=["invalid"])

        self.assertIn("metadata", raised.exception.message_dict)

    def test_create_event_rejects_non_decimal_amount(self):
        with self.assertRaises(ValidationError) as raised:
            self.create_event(amount="100.00", currency="NGN")

        self.assertIn("amount", raised.exception.message_dict)

    def test_create_event_rejects_negative_amount(self):
        with self.assertRaises(ValidationError) as raised:
            self.create_event(amount=Decimal("-1.00"), currency="NGN")

        self.assertIn("amount", raised.exception.message_dict)

    def test_create_event_requires_currency_for_amount(self):
        with self.assertRaises(ValidationError) as raised:
            self.create_event(amount=Decimal("100.00"))

        self.assertIn("currency", raised.exception.message_dict)

    def test_create_event_rejects_invalid_currency(self):
        with self.assertRaises(ValidationError) as raised:
            self.create_event(
                amount=Decimal("100.00"),
                currency="ng",
            )

        self.assertIn("currency", raised.exception.message_dict)

    def test_create_event_rejects_invalid_country_code(self):
        with self.assertRaises(ValidationError) as raised:
            self.create_event(country_code="nga")

        self.assertIn("country_code", raised.exception.message_dict)

    def test_create_event_rejects_invalid_http_method(self):
        with self.assertRaises(ValidationError) as raised:
            self.create_event(http_method="GET 123")

        self.assertIn("http_method", raised.exception.message_dict)

    def test_create_event_rejects_http_status_outside_valid_range(self):
        with self.assertRaises(ValidationError) as raised:
            self.create_event(http_status_code=600)

        self.assertIn("http_status_code", raised.exception.message_dict)

    def test_create_event_rejects_blank_deduplication_key(self):
        with self.assertRaises(ValidationError) as raised:
            self.create_event(deduplication_key="   ")

        self.assertIn("deduplication_key", raised.exception.message_dict)

    def test_create_event_strips_deduplication_key(self):
        event = self.create_event(deduplication_key="  event-key-1  ")

        self.assertEqual(event.deduplication_key, "event-key-1")

    def test_record_event_creates_event_without_deduplication_key(self):
        event, created = self.record_event()

        self.assertTrue(created)
        self.assertIsNotNone(event.pk)
        self.assertIsNone(event.deduplication_key)

    def test_record_event_creates_event_with_deduplication_key(self):
        event, created = self.record_event(
            deduplication_key="event-key-1",
            visitor_id="visitor-1",
        )

        self.assertTrue(created)
        self.assertEqual(event.deduplication_key, "event-key-1")
        self.assertEqual(
            PaymentLinkAnalyticsEvent.objects.filter(
                organization_id=self.organization_id,
                deduplication_key="event-key-1",
            ).count(),
            1,
        )

    def test_record_event_normalizes_deduplication_key(self):
        event, created = self.record_event(
            deduplication_key="  event-key-2  ",
        )

        self.assertTrue(created)
        self.assertEqual(event.deduplication_key, "event-key-2")

    def test_record_event_rejects_blank_deduplication_key(self):
        with self.assertRaises(ValidationError) as raised:
            self.record_event(deduplication_key="   ")

        self.assertIn("deduplication_key", raised.exception.message_dict)

    def test_record_event_returns_existing_event_for_duplicate_key(self):
        original, original_created = self.record_event(
            deduplication_key="duplicate-key",
            event_name="Original event",
        )

        duplicate, duplicate_created = self.record_event(
            deduplication_key="duplicate-key",
            event_name="Duplicate event",
        )

        self.assertTrue(original_created)
        self.assertFalse(duplicate_created)
        self.assertEqual(duplicate.pk, original.pk)
        self.assertEqual(duplicate.event_name, "Original event")
        self.assertEqual(
            PaymentLinkAnalyticsEvent.objects.filter(
                organization_id=self.organization_id,
                deduplication_key="duplicate-key",
            ).count(),
            1,
        )

    def test_record_event_rejects_duplicate_key_for_another_payment_link(self):
        self.record_event(deduplication_key="link-specific-key")

        with self.assertRaises(ValidationError) as raised:
            self.record_event(
                payment_link_id=self.second_payment_link.pk,
                deduplication_key="link-specific-key",
            )

        self.assertIn("deduplication_key", raised.exception.message_dict)

    def test_record_event_deduplication_is_scoped_to_organization(self):
        first, first_created = self.record_event(
            deduplication_key="organization-scoped-key",
        )

        second, second_created = PaymentLinkAnalyticsEventService.record_event(
            organization_id=self.other_organization_id,
            payment_link_id=self.other_organization_payment_link.pk,
            event_type=PaymentLinkAnalyticsEvent.EventType.VIEW,
            deduplication_key="organization-scoped-key",
        )

        self.assertTrue(first_created)
        self.assertTrue(second_created)
        self.assertNotEqual(first.pk, second.pk)
        self.assertEqual(first.deduplication_key, second.deduplication_key)

    def test_record_event_recovers_from_integrity_error_when_duplicate_exists(self):
        existing = self.create_event(deduplication_key="race-key")

        with patch.object(
            PaymentLinkAnalyticsEventService,
            "create_event",
            side_effect=__import__(
                "django.db"
            ).db.IntegrityError("duplicate"),
        ):
            with patch(
                "core.finance.payment_links.services.analytics."
                "payment_link_analytics_event_service."
                "PaymentLinkAnalyticsEventSelector.get_by_deduplication_key",
                side_effect=[None, existing],
            ):
                event, created = self.record_event(
                    deduplication_key="race-key",
                )

        self.assertFalse(created)
        self.assertEqual(event.pk, existing.pk)

    def test_record_event_reraises_integrity_error_when_no_duplicate_exists(self):
        from django.db import IntegrityError

        with patch(
            "core.finance.payment_links.services.analytics."
            "payment_link_analytics_event_service."
            "PaymentLinkAnalyticsEventSelector.get_by_deduplication_key",
            return_value=None,
        ):
            with patch.object(
                PaymentLinkAnalyticsEventService,
                "create_event",
                side_effect=IntegrityError("database failure"),
            ):
                with self.assertRaises(IntegrityError):
                    self.record_event(deduplication_key="unrecoverable-key")

    def test_record_view_creates_view_event(self):
        event, created = PaymentLinkAnalyticsEventService.record_view(
            organization_id=self.organization_id,
            payment_link_id=self.payment_link.pk,
            visitor_id="visitor-view",
        )

        self.assertTrue(created)
        self.assertEqual(event.event_type, PaymentLinkAnalyticsEvent.EventType.VIEW)
        self.assertEqual(event.visitor_id, "visitor-view")

    def test_record_view_supports_idempotency(self):
        first, first_created = PaymentLinkAnalyticsEventService.record_view(
            organization_id=self.organization_id,
            payment_link_id=self.payment_link.pk,
            deduplication_key="view-idempotency-key",
        )
        second, second_created = PaymentLinkAnalyticsEventService.record_view(
            organization_id=self.organization_id,
            payment_link_id=self.payment_link.pk,
            deduplication_key="view-idempotency-key",
        )

        self.assertTrue(first_created)
        self.assertFalse(second_created)
        self.assertEqual(first.pk, second.pk)

    def test_record_engagement_accepts_each_supported_engagement_type(self):
        for index, event_type in enumerate(
            PaymentLinkAnalyticsEventService.__dict__.get(
                "ENGAGEMENT_EVENT_TYPES",
                (
                    PaymentLinkAnalyticsEvent.EventType.VIEW,
                    PaymentLinkAnalyticsEvent.EventType.CLICK,
                    PaymentLinkAnalyticsEvent.EventType.SHARE,
                    PaymentLinkAnalyticsEvent.EventType.COPY,
                    PaymentLinkAnalyticsEvent.EventType.REDIRECT,
                    PaymentLinkAnalyticsEvent.EventType.DOWNLOAD,
                ),
            )
        ):
            with self.subTest(event_type=event_type):
                event, created = (
                    PaymentLinkAnalyticsEventService.record_engagement(
                        organization_id=self.organization_id,
                        payment_link_id=self.payment_link.pk,
                        event_type=event_type,
                        deduplication_key=f"engagement-{index}",
                    )
                )

                self.assertTrue(created)
                self.assertEqual(event.event_type, event_type)

    def test_record_engagement_rejects_non_engagement_event(self):
        with self.assertRaises(ValidationError) as raised:
            PaymentLinkAnalyticsEventService.record_engagement(
                organization_id=self.organization_id,
                payment_link_id=self.payment_link.pk,
                event_type=PaymentLinkAnalyticsEvent.EventType.PAYMENT_SUCCEEDED,
            )

        self.assertIn("event_type", raised.exception.message_dict)

    def test_record_payment_event_accepts_supported_payment_types(self):
        supported_types = (
            PaymentLinkAnalyticsEvent.EventType.PAYMENT_INITIATED,
            PaymentLinkAnalyticsEvent.EventType.PAYMENT_SUCCEEDED,
            PaymentLinkAnalyticsEvent.EventType.PAYMENT_FAILED,
            PaymentLinkAnalyticsEvent.EventType.PAYMENT_CANCELLED,
        )

        for index, event_type in enumerate(supported_types):
            with self.subTest(event_type=event_type):
                event, created = (
                    PaymentLinkAnalyticsEventService.record_payment_event(
                        organization_id=self.organization_id,
                        payment_link_id=self.payment_link.pk,
                        event_type=event_type,
                        deduplication_key=f"payment-{index}",
                    )
                )

                self.assertTrue(created)
                self.assertEqual(event.event_type, event_type)

    def test_record_payment_event_rejects_non_payment_event(self):
        with self.assertRaises(ValidationError) as raised:
            PaymentLinkAnalyticsEventService.record_payment_event(
                organization_id=self.organization_id,
                payment_link_id=self.payment_link.pk,
                event_type=PaymentLinkAnalyticsEvent.EventType.VIEW,
            )

        self.assertIn("event_type", raised.exception.message_dict)

    def test_record_conversion_accepts_supported_conversion_types(self):
        supported_types = (
            PaymentLinkAnalyticsEvent.EventType.CHECKOUT_COMPLETED,
            PaymentLinkAnalyticsEvent.EventType.PAYMENT_SUCCEEDED,
        )

        for index, event_type in enumerate(supported_types):
            with self.subTest(event_type=event_type):
                event, created = (
                    PaymentLinkAnalyticsEventService.record_conversion(
                        organization_id=self.organization_id,
                        payment_link_id=self.payment_link.pk,
                        event_type=event_type,
                        deduplication_key=f"conversion-{index}",
                    )
                )

                self.assertTrue(created)
                self.assertEqual(event.event_type, event_type)

    def test_record_conversion_rejects_non_conversion_event(self):
        with self.assertRaises(ValidationError) as raised:
            PaymentLinkAnalyticsEventService.record_conversion(
                organization_id=self.organization_id,
                payment_link_id=self.payment_link.pk,
                event_type=PaymentLinkAnalyticsEvent.EventType.PAYMENT_FAILED,
            )

        self.assertIn("event_type", raised.exception.message_dict)

    def test_bulk_create_events_creates_multiple_events(self):
        events = PaymentLinkAnalyticsEventService.bulk_create_events(
            organization_id=self.organization_id,
            payment_link_id=self.payment_link.pk,
            events=[
                {
                    "event_type": PaymentLinkAnalyticsEvent.EventType.VIEW,
                    "visitor_id": "visitor-1",
                },
                {
                    "event_type": PaymentLinkAnalyticsEvent.EventType.CLICK,
                    "visitor_id": "visitor-2",
                },
            ],
        )

        self.assertEqual(len(events), 2)
        self.assertEqual(
            PaymentLinkAnalyticsEvent.objects.filter(
                organization_id=self.organization_id,
                payment_link_id=self.payment_link.pk,
            ).count(),
            2,
        )
        self.assertEqual(
            {event.event_type for event in events},
            {
                PaymentLinkAnalyticsEvent.EventType.VIEW,
                PaymentLinkAnalyticsEvent.EventType.CLICK,
            },
        )

    def test_bulk_create_events_uses_supplied_batch_size(self):
        with patch.object(
            PaymentLinkAnalyticsEvent.objects,
            "bulk_create",
            wraps=PaymentLinkAnalyticsEvent.objects.bulk_create,
        ) as bulk_create:
            PaymentLinkAnalyticsEventService.bulk_create_events(
                organization_id=self.organization_id,
                payment_link_id=self.payment_link.pk,
                events=[
                    {"event_type": PaymentLinkAnalyticsEvent.EventType.VIEW},
                    {"event_type": PaymentLinkAnalyticsEvent.EventType.CLICK},
                ],
                batch_size=1,
            )

        self.assertEqual(bulk_create.call_args.kwargs["batch_size"], 1)

    def test_bulk_create_events_returns_empty_list_for_empty_input(self):
        events = PaymentLinkAnalyticsEventService.bulk_create_events(
            organization_id=self.organization_id,
            payment_link_id=self.payment_link.pk,
            events=[],
        )

        self.assertEqual(events, [])

    def test_bulk_create_events_rejects_invalid_batch_size(self):
        with self.assertRaises(ValidationError) as raised:
            PaymentLinkAnalyticsEventService.bulk_create_events(
                organization_id=self.organization_id,
                payment_link_id=self.payment_link.pk,
                events=[],
                batch_size=0,
            )

        self.assertIn("batch_size", raised.exception.message_dict)

    def test_bulk_create_events_rejects_payment_link_from_another_organization(self):
        with self.assertRaises(ValidationError) as raised:
            PaymentLinkAnalyticsEventService.bulk_create_events(
                organization_id=self.organization_id,
                payment_link_id=self.other_organization_payment_link.pk,
                events=[
                    {"event_type": PaymentLinkAnalyticsEvent.EventType.VIEW}
                ],
            )

        self.assertIn("payment_link_id", raised.exception.message_dict)

    def test_bulk_create_events_validates_all_events_before_insertion(self):
        initial_count = PaymentLinkAnalyticsEvent.objects.count()

        with self.assertRaises(ValidationError):
            PaymentLinkAnalyticsEventService.bulk_create_events(
                organization_id=self.organization_id,
                payment_link_id=self.payment_link.pk,
                events=[
                    {"event_type": PaymentLinkAnalyticsEvent.EventType.VIEW},
                    {"event_type": "unsupported"},
                ],
            )

        self.assertEqual(PaymentLinkAnalyticsEvent.objects.count(), initial_count)

    def test_bulk_create_events_uses_supplied_organization_and_payment_link(self):
        events = PaymentLinkAnalyticsEventService.bulk_create_events(
            organization_id=self.organization_id,
            payment_link_id=self.payment_link.pk,
            events=[
                {
                    "organization_id": self.other_organization_id,
                    "payment_link_id": self.other_organization_payment_link.pk,
                    "event_type": PaymentLinkAnalyticsEvent.EventType.VIEW,
                }
            ],
        )

        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].organization_id, self.organization_id)
        self.assertEqual(events[0].payment_link_id, self.payment_link.pk)

    def test_delete_event_deletes_event_in_same_organization(self):
        event = self.create_event()

        deleted = PaymentLinkAnalyticsEventService.delete_event(
            organization_id=self.organization_id,
            event_id=event.pk,
        )

        self.assertTrue(deleted)
        self.assertFalse(
            PaymentLinkAnalyticsEvent.objects.filter(pk=event.pk).exists()
        )

    def test_delete_event_returns_false_for_missing_event(self):
        deleted = PaymentLinkAnalyticsEventService.delete_event(
            organization_id=self.organization_id,
            event_id=uuid4(),
        )

        self.assertFalse(deleted)

    def test_delete_event_does_not_delete_event_from_another_organization(self):
        event = PaymentLinkAnalyticsEventService.create_event(
            organization_id=self.other_organization_id,
            payment_link_id=self.other_organization_payment_link.pk,
            event_type=PaymentLinkAnalyticsEvent.EventType.VIEW,
        )

        deleted = PaymentLinkAnalyticsEventService.delete_event(
            organization_id=self.organization_id,
            event_id=event.pk,
        )

        self.assertFalse(deleted)
        self.assertTrue(
            PaymentLinkAnalyticsEvent.objects.filter(pk=event.pk).exists()
        )

    def test_get_event_returns_event_in_same_organization(self):
        event = self.create_event()

        result = PaymentLinkAnalyticsEventService.get_event(
            organization_id=self.organization_id,
            event_id=event.pk,
        )

        self.assertEqual(result.pk, event.pk)

    def test_get_event_returns_none_for_missing_event(self):
        result = PaymentLinkAnalyticsEventService.get_event(
            organization_id=self.organization_id,
            event_id=uuid4(),
        )

        self.assertIsNone(result)

    def test_get_event_does_not_expose_event_from_another_organization(self):
        event = PaymentLinkAnalyticsEventService.create_event(
            organization_id=self.other_organization_id,
            payment_link_id=self.other_organization_payment_link.pk,
            event_type=PaymentLinkAnalyticsEvent.EventType.VIEW,
        )

        result = PaymentLinkAnalyticsEventService.get_event(
            organization_id=self.organization_id,
            event_id=event.pk,
        )

        self.assertIsNone(result)

    def test_get_event_details_returns_safe_details(self):
        event = self.create_event(
            event_name="Safe details event",
            visitor_id="visitor-1",
            session_key="private-session",
            request_id=uuid4(),
            ip_address="192.0.2.10",
            user_agent="Private user agent",
            metadata={"private": "value"},
            country_code="NG",
            device_type=PaymentLinkAnalyticsEvent.DeviceType.MOBILE,
        )

        details = PaymentLinkAnalyticsEventService.get_event_details(
            organization_id=self.organization_id,
            event_id=event.pk,
        )

        self.assertEqual(details["id"], str(event.pk))
        self.assertEqual(details["event_name"], "Safe details event")
        self.assertEqual(details["country_code"], "NG")
        self.assertNotIn("ip_address", details)
        self.assertNotIn("user_agent", details)
        self.assertNotIn("request_id", details)
        self.assertNotIn("session_key", details)
        self.assertNotIn("metadata", details)

    def test_get_event_details_returns_none_for_missing_event(self):
        details = PaymentLinkAnalyticsEventService.get_event_details(
            organization_id=self.organization_id,
            event_id=uuid4(),
        )

        self.assertIsNone(details)

    def test_get_events_delegates_organization_scoped_filters(self):
        matching = self.create_event(
            event_type=PaymentLinkAnalyticsEvent.EventType.VIEW,
        )
        self.create_event(
            event_type=PaymentLinkAnalyticsEvent.EventType.CLICK,
        )
        self.create_event(
            event_type=PaymentLinkAnalyticsEvent.EventType.VIEW,
            is_internal=True,
        )

        results = PaymentLinkAnalyticsEventService.get_events(
            organization_id=self.organization_id,
            event_type=PaymentLinkAnalyticsEvent.EventType.VIEW,
            include_internal=False,
        )

        self.assertEqual(list(results), [matching])

    def test_get_events_does_not_return_other_organization_events(self):
        own_event = self.create_event()
        PaymentLinkAnalyticsEventService.create_event(
            organization_id=self.other_organization_id,
            payment_link_id=self.other_organization_payment_link.pk,
            event_type=PaymentLinkAnalyticsEvent.EventType.VIEW,
        )

        results = PaymentLinkAnalyticsEventService.get_events(
            organization_id=self.organization_id,
        )

        self.assertEqual(list(results), [own_event])

    def test_get_recent_events_returns_newest_events_first(self):
        older = self.create_event(
            occurred_at=timezone.now() - timezone.timedelta(minutes=10),
        )
        newer = self.create_event(
            event_type=PaymentLinkAnalyticsEvent.EventType.CLICK,
            occurred_at=timezone.now(),
        )

        results = list(
            PaymentLinkAnalyticsEventService.get_recent_events(
                organization_id=self.organization_id,
            )
        )

        self.assertEqual(results[:2], [newer, older])

    def test_get_recent_events_filters_by_payment_link(self):
        first = self.create_event()
        second, _ = PaymentLinkAnalyticsEventService.record_event(
            organization_id=self.organization_id,
            payment_link_id=self.second_payment_link.pk,
            event_type=PaymentLinkAnalyticsEvent.EventType.CLICK,
        )

        results = list(
            PaymentLinkAnalyticsEventService.get_recent_events(
                organization_id=self.organization_id,
                payment_link_id=self.second_payment_link.pk,
            )
        )

        self.assertEqual(results, [second])
        self.assertNotIn(first, results)

    def test_get_recent_events_filters_by_event_types(self):
        self.create_event(event_type=PaymentLinkAnalyticsEvent.EventType.VIEW)
        click = self.create_event(
            event_type=PaymentLinkAnalyticsEvent.EventType.CLICK,
        )

        results = list(
            PaymentLinkAnalyticsEventService.get_recent_events(
                organization_id=self.organization_id,
                event_types=[PaymentLinkAnalyticsEvent.EventType.CLICK],
            )
        )

        self.assertEqual(results, [click])

    def test_get_recent_events_excludes_internal_events_by_default(self):
        external = self.create_event()
        self.create_event(is_internal=True)

        results = list(
            PaymentLinkAnalyticsEventService.get_recent_events(
                organization_id=self.organization_id,
            )
        )

        self.assertEqual(results, [external])

    def test_get_recent_events_can_include_internal_events(self):
        self.create_event()
        internal = self.create_event(is_internal=True)

        results = list(
            PaymentLinkAnalyticsEventService.get_recent_events(
                organization_id=self.organization_id,
                include_internal=True,
            )
        )

        self.assertEqual(len(results), 2)
        self.assertIn(internal, results)

    def test_get_recent_events_rejects_negative_limit(self):
        with self.assertRaises(ValidationError) as raised:
            PaymentLinkAnalyticsEventService.get_recent_events(
                organization_id=self.organization_id,
                limit=-1,
            )

        self.assertIn("limit", raised.exception.message_dict)

    def test_get_recent_events_accepts_zero_limit(self):
        self.create_event()

        results = PaymentLinkAnalyticsEventService.get_recent_events(
            organization_id=self.organization_id,
            limit=0,
        )

        self.assertEqual(list(results), [])

    def test_get_event_counts_returns_organization_scoped_count(self):
        self.create_event()
        self.create_event(event_type=PaymentLinkAnalyticsEvent.EventType.CLICK)
        self.create_event(is_internal=True)

        count = PaymentLinkAnalyticsEventService.get_event_counts(
            organization_id=self.organization_id,
        )

        self.assertEqual(count, 2)

    def test_get_event_counts_filters_by_link_and_event_type(self):
        self.create_event()
        self.create_event(event_type=PaymentLinkAnalyticsEvent.EventType.CLICK)
        PaymentLinkAnalyticsEventService.record_event(
            organization_id=self.organization_id,
            payment_link_id=self.second_payment_link.pk,
            event_type=PaymentLinkAnalyticsEvent.EventType.VIEW,
        )

        count = PaymentLinkAnalyticsEventService.get_event_counts(
            organization_id=self.organization_id,
            payment_link_id=self.payment_link.pk,
            event_type=PaymentLinkAnalyticsEvent.EventType.VIEW,
        )

        self.assertEqual(count, 1)

    def test_get_event_counts_validates_date_range(self):
        with self.assertRaises(ValidationError) as raised:
            PaymentLinkAnalyticsEventService.get_event_counts(
                organization_id=self.organization_id,
                start=timezone.now(),
                end=timezone.now() - timezone.timedelta(days=1),
            )

        self.assertIn("end", raised.exception.message_dict)

    def test_get_event_type_breakdown_groups_by_event_type(self):
        self.create_event(event_type=PaymentLinkAnalyticsEvent.EventType.VIEW)
        self.create_event(event_type=PaymentLinkAnalyticsEvent.EventType.VIEW)
        self.create_event(event_type=PaymentLinkAnalyticsEvent.EventType.CLICK)

        breakdown = PaymentLinkAnalyticsEventService.get_event_type_breakdown(
            organization_id=self.organization_id,
        )

        counts = {row["event_type"]: row["count"] for row in breakdown}
        self.assertEqual(
            counts,
            {
                PaymentLinkAnalyticsEvent.EventType.VIEW: 2,
                PaymentLinkAnalyticsEvent.EventType.CLICK: 1,
            },
        )

    def test_get_source_breakdown_groups_by_source(self):
        self.create_event(source=PaymentLinkAnalyticsEvent.Source.WEB)
        self.create_event(source=PaymentLinkAnalyticsEvent.Source.WEB)
        self.create_event(source=PaymentLinkAnalyticsEvent.Source.API)

        breakdown = PaymentLinkAnalyticsEventService.get_source_breakdown(
            organization_id=self.organization_id,
        )

        counts = {row["source"]: row["count"] for row in breakdown}
        self.assertEqual(
            counts,
            {
                PaymentLinkAnalyticsEvent.Source.WEB: 2,
                PaymentLinkAnalyticsEvent.Source.API: 1,
            },
        )

    def test_get_device_breakdown_groups_by_device_type(self):
        self.create_event(device_type=PaymentLinkAnalyticsEvent.DeviceType.MOBILE)
        self.create_event(device_type=PaymentLinkAnalyticsEvent.DeviceType.MOBILE)
        self.create_event(device_type=PaymentLinkAnalyticsEvent.DeviceType.DESKTOP)

        breakdown = PaymentLinkAnalyticsEventService.get_device_breakdown(
            organization_id=self.organization_id,
        )

        counts = {row["device_type"]: row["count"] for row in breakdown}
        self.assertEqual(
            counts,
            {
                PaymentLinkAnalyticsEvent.DeviceType.MOBILE: 2,
                PaymentLinkAnalyticsEvent.DeviceType.DESKTOP: 1,
            },
        )

    def test_get_country_breakdown_groups_by_country_code(self):
        self.create_event(country_code="NG")
        self.create_event(country_code="NG")
        self.create_event(country_code="US")

        breakdown = PaymentLinkAnalyticsEventService.get_country_breakdown(
            organization_id=self.organization_id,
        )

        counts = {row["country_code"]: row["count"] for row in breakdown}
        self.assertEqual(counts, {"NG": 2, "US": 1})

    def test_get_unique_visitor_count_counts_marked_unique_events(self):
        self.create_event(is_unique_visitor=True, visitor_id="visitor-1")
        self.create_event(is_unique_visitor=True, visitor_id="visitor-2")
        self.create_event(is_unique_visitor=False, visitor_id="visitor-3")

        count = PaymentLinkAnalyticsEventService.get_unique_visitor_count(
            organization_id=self.organization_id,
        )

        self.assertEqual(count, 2)

    def test_get_distinct_visitor_count_ignores_empty_identifiers(self):
        self.create_event(visitor_id="visitor-1")
        self.create_event(visitor_id="visitor-1")
        self.create_event(visitor_id="visitor-2")
        self.create_event(visitor_id="")

        count = PaymentLinkAnalyticsEventService.get_distinct_visitor_count(
            organization_id=self.organization_id,
        )

        self.assertEqual(count, 2)

    def test_get_distinct_session_count_ignores_empty_identifiers(self):
        self.create_event(session_key="session-1")
        self.create_event(session_key="session-1")
        self.create_event(session_key="session-2")
        self.create_event(session_key="")

        count = PaymentLinkAnalyticsEventService.get_distinct_session_count(
            organization_id=self.organization_id,
        )

        self.assertEqual(count, 2)

    def test_get_monetary_totals_groups_by_currency(self):
        self.create_event(
            amount=Decimal("100.00"),
            currency="NGN",
        )
        self.create_event(
            amount=Decimal("50.00"),
            currency="NGN",
        )
        self.create_event(
            amount=Decimal("20.00"),
            currency="USD",
        )
        self.create_event()

        totals = PaymentLinkAnalyticsEventService.get_monetary_totals(
            organization_id=self.organization_id,
        )

        amounts = {row["currency"]: row["total"] for row in totals}
        self.assertEqual(amounts["NGN"], Decimal("150.00"))
        self.assertEqual(amounts["USD"], Decimal("20.00"))
        self.assertNotIn("", amounts)

    def test_get_monetary_totals_filters_by_currency_and_event_type(self):
        self.create_event(
            event_type=PaymentLinkAnalyticsEvent.EventType.PAYMENT_SUCCEEDED,
            amount=Decimal("100.00"),
            currency="NGN",
        )
        self.create_event(
            event_type=PaymentLinkAnalyticsEvent.EventType.PAYMENT_FAILED,
            amount=Decimal("50.00"),
            currency="NGN",
        )
        self.create_event(
            event_type=PaymentLinkAnalyticsEvent.EventType.PAYMENT_SUCCEEDED,
            amount=Decimal("20.00"),
            currency="USD",
        )

        totals = PaymentLinkAnalyticsEventService.get_monetary_totals(
            organization_id=self.organization_id,
            event_types=[
                PaymentLinkAnalyticsEvent.EventType.PAYMENT_SUCCEEDED
            ],
            currency="NGN",
        )

        self.assertEqual(len(totals), 1)
        self.assertEqual(totals[0]["currency"], "NGN")
        self.assertEqual(totals[0]["total"], Decimal("100.00"))

    def test_get_average_duration_returns_average(self):
        self.create_event(duration_ms=100)
        self.create_event(duration_ms=300)
        self.create_event()

        average = PaymentLinkAnalyticsEventService.get_average_duration(
            organization_id=self.organization_id,
        )

        self.assertEqual(average, 200.0)

    def test_get_average_duration_returns_none_without_duration_values(self):
        self.create_event()

        average = PaymentLinkAnalyticsEventService.get_average_duration(
            organization_id=self.organization_id,
        )

        self.assertIsNone(average)

    def test_get_payment_link_event_counts_groups_by_payment_link(self):
        self.create_event()
        self.create_event()
        PaymentLinkAnalyticsEventService.record_event(
            organization_id=self.organization_id,
            payment_link_id=self.second_payment_link.pk,
            event_type=PaymentLinkAnalyticsEvent.EventType.CLICK,
        )

        counts = PaymentLinkAnalyticsEventService.get_payment_link_event_counts(
            organization_id=self.organization_id,
        )

        result = {
            row["payment_link_id"]: row["count"]
            for row in counts
        }
        self.assertEqual(result[self.payment_link.pk], 2)
        self.assertEqual(result[self.second_payment_link.pk], 1)

    def test_get_payment_link_event_counts_can_filter_link_ids(self):
        self.create_event()
        PaymentLinkAnalyticsEventService.record_event(
            organization_id=self.organization_id,
            payment_link_id=self.second_payment_link.pk,
            event_type=PaymentLinkAnalyticsEvent.EventType.CLICK,
        )

        counts = PaymentLinkAnalyticsEventService.get_payment_link_event_counts(
            organization_id=self.organization_id,
            payment_link_ids=[self.second_payment_link.pk],
        )

        self.assertEqual(len(counts), 1)
        self.assertEqual(
            counts[0]["payment_link_id"],
            self.second_payment_link.pk,
        )

    def test_get_reporting_events_returns_reporting_queryset(self):
        event = self.create_event()
        self.create_event(is_internal=True)

        results = PaymentLinkAnalyticsEventService.get_reporting_events(
            organization_id=self.organization_id,
        )

        self.assertEqual(list(results), [event])
        self.assertIn("payment_link", results[0]._state.fields_cache)

    def test_get_reporting_events_validates_date_range(self):
        with self.assertRaises(ValidationError):
            PaymentLinkAnalyticsEventService.get_reporting_events(
                organization_id=self.organization_id,
                start=timezone.now(),
                end=timezone.now() - timezone.timedelta(days=1),
            )

    def test_get_export_values_returns_lightweight_non_sensitive_fields(self):
        self.create_event(
            event_name="Export event",
            visitor_id="visitor-export",
            session_key="private-session",
            ip_address="192.0.2.20",
            user_agent="Private user agent",
            request_id=uuid4(),
            metadata={"private": "value"},
        )

        values = list(
            PaymentLinkAnalyticsEventService.get_export_values(
                organization_id=self.organization_id,
            )
        )

        self.assertEqual(len(values), 1)
        row = values[0]
        self.assertEqual(row["event_name"], "Export event")
        self.assertNotIn("ip_address", row)
        self.assertNotIn("user_agent", row)
        self.assertNotIn("request_id", row)
        self.assertNotIn("session_key", row)
        self.assertNotIn("metadata", row)

    def test_get_export_values_validates_date_range(self):
        with self.assertRaises(ValidationError):
            PaymentLinkAnalyticsEventService.get_export_values(
                organization_id=self.organization_id,
                start=timezone.now(),
                end=timezone.now() - timezone.timedelta(days=1),
            )

    def test_date_range_validation_accepts_equal_boundaries(self):
        boundary = timezone.now()

        PaymentLinkAnalyticsEventService._validate_date_range(
            boundary,
            boundary,
        )

    def test_date_range_validation_accepts_open_ended_ranges(self):
        PaymentLinkAnalyticsEventService._validate_date_range(
            timezone.now(),
            None,
        )
        PaymentLinkAnalyticsEventService._validate_date_range(
            None,
            timezone.now(),
        )

    def test_date_range_validation_rejects_start_after_end(self):
        with self.assertRaises(ValidationError) as raised:
            PaymentLinkAnalyticsEventService._validate_date_range(
                timezone.now(),
                timezone.now() - timezone.timedelta(seconds=1),
            )

        self.assertIn("end", raised.exception.message_dict)

    def test_all_reporting_methods_validate_reversed_date_ranges(self):
        invalid_range = {
            "start": timezone.now(),
            "end": timezone.now() - timezone.timedelta(days=1),
        }
        methods = (
            PaymentLinkAnalyticsEventService.get_event_type_breakdown,
            PaymentLinkAnalyticsEventService.get_source_breakdown,
            PaymentLinkAnalyticsEventService.get_device_breakdown,
            PaymentLinkAnalyticsEventService.get_country_breakdown,
            PaymentLinkAnalyticsEventService.get_unique_visitor_count,
            PaymentLinkAnalyticsEventService.get_distinct_visitor_count,
            PaymentLinkAnalyticsEventService.get_distinct_session_count,
            PaymentLinkAnalyticsEventService.get_monetary_totals,
            PaymentLinkAnalyticsEventService.get_average_duration,
            PaymentLinkAnalyticsEventService.get_payment_link_event_counts,
        )

        for method in methods:
            with self.subTest(method=method.__name__):
                with self.assertRaises(ValidationError):
                    method(
                        organization_id=self.organization_id,
                        **invalid_range,
                    )