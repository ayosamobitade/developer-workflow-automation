from __future__ import annotations

from datetime import date, datetime, timedelta
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from core.finance.payment_links.models.audit.payment_link_audit_log import (
    PaymentLinkAuditLog,
)
from core.finance.payment_links.services.audit import (
    payment_link_audit_log_service as service,
)
from core.finance.payment_links.tests.factories.payment_link_audit_log_factory import (
    PaymentLinkAuditLogFactory,
)


class PaymentLinkAuditLogServiceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.first_log = PaymentLinkAuditLogFactory.create(
            action=PaymentLinkAuditLog.Action.CREATED,
            actor_type=PaymentLinkAuditLog.ActorType.USER,
            source=PaymentLinkAuditLog.Source.WEB,
            actor_label="Alice",
            actor_id=uuid4(),
            object_type="PaymentLink",
            object_id="link-001",
            description="Payment link created",
            changes={"name": {"old": "", "new": "Tuition"}},
            before_state={"status": "draft"},
            after_state={"status": "active"},
            http_method="POST",
            http_status_code=201,
            occurred_at=timezone.now() - timedelta(minutes=10),
        )
        cls.second_log = PaymentLinkAuditLogFactory.create(
            payment_link=cls.first_log.payment_link,
            organization_id=cls.first_log.organization_id,
            context_id=cls.first_log.context_id,
            action=PaymentLinkAuditLog.Action.UPDATED,
            actor_type=PaymentLinkAuditLog.ActorType.API,
            source=PaymentLinkAuditLog.Source.API,
            actor_label="Billing API",
            actor_id=uuid4(),
            object_type="PaymentLink",
            object_id="link-001",
            description="Payment link updated",
            changes={"amount": {"old": "100.00", "new": "150.00"}},
            request_id=uuid4(),
            correlation_id=uuid4(),
            http_method="PATCH",
            http_status_code=200,
            occurred_at=timezone.now() - timedelta(minutes=5),
        )
        cls.sensitive_log = PaymentLinkAuditLogFactory.create(
            payment_link=cls.first_log.payment_link,
            organization_id=cls.first_log.organization_id,
            context_id=cls.first_log.context_id,
            action=PaymentLinkAuditLog.Action.SETTINGS_CHANGED,
            actor_type=PaymentLinkAuditLog.ActorType.SYSTEM,
            source=PaymentLinkAuditLog.Source.SYSTEM,
            actor_id=None,
            actor_label="System",
            is_system_generated=True,
            is_sensitive=True,
            changes={"setting": {"old": False, "new": True}},
            occurred_at=timezone.now(),
        )

    def create_log(self, **kwargs):
        defaults = {
            "payment_link": self.first_log.payment_link,
            "organization_id": self.first_log.organization_id,
            "context_id": self.first_log.context_id,
            "occurred_at": timezone.now(),
        }
        defaults.update(kwargs)
        return PaymentLinkAuditLogFactory.create(**defaults)

    def ids(self, queryset):
        return set(queryset.values_list("id", flat=True))

    def test_create_service_derives_scope_and_persists_record(self):
        actor_id = uuid4()
        request_id = uuid4()
        correlation_id = uuid4()
        occurred_at = timezone.now() - timedelta(hours=1)

        result = service.create_payment_link_audit_log_service(
            payment_link=self.first_log.payment_link,
            action=PaymentLinkAuditLog.Action.UPDATED,
            actor_id=actor_id,
            actor_type=PaymentLinkAuditLog.ActorType.USER,
            actor_label="Account owner",
            action_label="Updated payment details",
            source=PaymentLinkAuditLog.Source.WEB,
            object_type="PaymentLink",
            object_id="link-100",
            description="Updated payment link details.",
            changes={"name": {"old": "Old", "new": "New"}},
            before_state={"name": "Old"},
            after_state={"name": "New"},
            request_id=request_id,
            correlation_id=correlation_id,
            ip_address="192.0.2.10",
            user_agent="Test client",
            request_path="/payment-links/link-100",
            http_method="PATCH",
            http_status_code=200,
            is_system_generated=False,
            is_sensitive=False,
            metadata={"origin": "test"},
            occurred_at=occurred_at,
        )

        self.assertIsInstance(result, PaymentLinkAuditLog)
        self.assertIsNotNone(result.pk)
        self.assertEqual(result.payment_link, self.first_log.payment_link)
        self.assertEqual(
            result.organization_id,
            self.first_log.organization_id,
        )
        self.assertEqual(result.context_id, self.first_log.context_id)
        self.assertEqual(result.actor_id, actor_id)
        self.assertEqual(result.action, PaymentLinkAuditLog.Action.UPDATED)
        self.assertEqual(result.request_id, request_id)
        self.assertEqual(result.correlation_id, correlation_id)
        self.assertEqual(result.ip_address, "192.0.2.10")
        self.assertEqual(result.http_method, "PATCH")
        self.assertEqual(result.http_status_code, 200)
        self.assertEqual(result.metadata, {"origin": "test"})
        self.assertEqual(result.occurred_at, occurred_at)

    def test_create_service_uses_empty_dictionary_defaults(self):
        result = service.create_payment_link_audit_log_service(
            payment_link=self.first_log.payment_link,
            action=PaymentLinkAuditLog.Action.CREATED,
        )

        self.assertEqual(result.changes, {})
        self.assertEqual(result.metadata, {})
        self.assertIsNone(result.before_state)
        self.assertIsNone(result.after_state)
        self.assertIsNotNone(result.occurred_at)

    def test_create_service_uses_current_time_when_occurred_at_is_omitted(self):
        before = timezone.now()

        result = service.create_payment_link_audit_log_service(
            payment_link=self.first_log.payment_link,
            action=PaymentLinkAuditLog.Action.CREATED,
        )

        after = timezone.now()
        self.assertGreaterEqual(result.occurred_at, before)
        self.assertLessEqual(result.occurred_at, after)

    def test_create_service_accepts_matching_explicit_scope(self):
        payment_link = self.first_log.payment_link

        result = service.create_payment_link_audit_log_service(
            payment_link=payment_link,
            organization_id=payment_link.organization_id,
            context_id=payment_link.context_id,
            action=PaymentLinkAuditLog.Action.CREATED,
        )

        self.assertEqual(result.organization_id, payment_link.organization_id)
        self.assertEqual(result.context_id, payment_link.context_id)

    def test_create_service_rejects_missing_payment_link(self):
        with self.assertRaises(ValidationError) as raised:
            service.create_payment_link_audit_log_service(
                payment_link=None,
                action=PaymentLinkAuditLog.Action.CREATED,
            )

        self.assertIn("payment_link", raised.exception.message_dict)

    def test_create_service_rejects_unsaved_payment_link(self):
        unsaved_link = type(self.first_log.payment_link)()

        with self.assertRaises(ValidationError) as raised:
            service.create_payment_link_audit_log_service(
                payment_link=unsaved_link,
                action=PaymentLinkAuditLog.Action.CREATED,
            )

        self.assertIn("payment_link", raised.exception.message_dict)

    def test_create_service_rejects_mismatched_organization(self):
        with self.assertRaises(ValidationError) as raised:
            service.create_payment_link_audit_log_service(
                payment_link=self.first_log.payment_link,
                organization_id=uuid4(),
                action=PaymentLinkAuditLog.Action.CREATED,
            )

        self.assertIn("organization_id", raised.exception.message_dict)

    def test_create_service_rejects_mismatched_context(self):
        with self.assertRaises(ValidationError) as raised:
            service.create_payment_link_audit_log_service(
                payment_link=self.first_log.payment_link,
                context_id=uuid4(),
                action=PaymentLinkAuditLog.Action.CREATED,
            )

        self.assertIn("context_id", raised.exception.message_dict)

    def test_create_service_rejects_invalid_actor_type(self):
        with self.assertRaises(ValidationError) as raised:
            service.create_payment_link_audit_log_service(
                payment_link=self.first_log.payment_link,
                action=PaymentLinkAuditLog.Action.CREATED,
                actor_type="invalid",
            )

        self.assertIn("actor_type", raised.exception.message_dict)

    def test_create_service_rejects_invalid_action(self):
        with self.assertRaises(ValidationError) as raised:
            service.create_payment_link_audit_log_service(
                payment_link=self.first_log.payment_link,
                action="invalid",
            )

        self.assertIn("action", raised.exception.message_dict)

    def test_create_service_rejects_invalid_source(self):
        with self.assertRaises(ValidationError) as raised:
            service.create_payment_link_audit_log_service(
                payment_link=self.first_log.payment_link,
                action=PaymentLinkAuditLog.Action.CREATED,
                source="invalid",
            )

        self.assertIn("source", raised.exception.message_dict)

    def test_create_service_rejects_non_dictionary_changes(self):
        with self.assertRaises(ValidationError) as raised:
            service.create_payment_link_audit_log_service(
                payment_link=self.first_log.payment_link,
                action=PaymentLinkAuditLog.Action.CREATED,
                changes=["invalid"],
            )

        self.assertIn("changes", raised.exception.message_dict)

    def test_create_service_rejects_non_dictionary_metadata(self):
        with self.assertRaises(ValidationError) as raised:
            service.create_payment_link_audit_log_service(
                payment_link=self.first_log.payment_link,
                action=PaymentLinkAuditLog.Action.CREATED,
                metadata=["invalid"],
            )

        self.assertIn("metadata", raised.exception.message_dict)

    def test_create_service_rejects_invalid_state_snapshots(self):
        invalid_values = [
            {"before_state": ["invalid"]},
            {"after_state": "invalid"},
        ]

        for invalid_value in invalid_values:
            with self.subTest(invalid_value=invalid_value):
                with self.assertRaises(ValidationError):
                    service.create_payment_link_audit_log_service(
                        payment_link=self.first_log.payment_link,
                        action=PaymentLinkAuditLog.Action.CREATED,
                        **invalid_value,
                    )

    def test_create_service_rejects_whitespace_in_optional_labels(self):
        invalid_values = [
            {"actor_label": " Alice"},
            {"actor_label": "Alice "},
            {"object_type": " PaymentLink"},
            {"object_type": "PaymentLink "},
            {"object_id": " link-1"},
            {"object_id": "link-1 "},
        ]

        for invalid_value in invalid_values:
            with self.subTest(invalid_value=invalid_value):
                with self.assertRaises(ValidationError):
                    service.create_payment_link_audit_log_service(
                        payment_link=self.first_log.payment_link,
                        action=PaymentLinkAuditLog.Action.CREATED,
                        **invalid_value,
                    )

    def test_create_service_rejects_invalid_http_methods(self):
        for method in ("get", "GET ", " GET", "GET-POST", "123"):
            with self.subTest(method=method):
                with self.assertRaises(ValidationError) as raised:
                    service.create_payment_link_audit_log_service(
                        payment_link=self.first_log.payment_link,
                        action=PaymentLinkAuditLog.Action.CREATED,
                        http_method=method,
                    )

                self.assertIn("http_method", raised.exception.message_dict)

    def test_create_service_accepts_valid_http_methods(self):
        for method in ("GET", "POST", "PATCH", "DELETE"):
            with self.subTest(method=method):
                result = service.create_payment_link_audit_log_service(
                    payment_link=self.first_log.payment_link,
                    action=PaymentLinkAuditLog.Action.CREATED,
                    http_method=method,
                )
                self.assertEqual(result.http_method, method)

    def test_create_service_rejects_http_status_outside_valid_range(self):
        for status_code in (99, 600):
            with self.subTest(status_code=status_code):
                with self.assertRaises(ValidationError) as raised:
                    service.create_payment_link_audit_log_service(
                        payment_link=self.first_log.payment_link,
                        action=PaymentLinkAuditLog.Action.CREATED,
                        http_status_code=status_code,
                    )

                self.assertIn(
                    "http_status_code",
                    raised.exception.message_dict,
                )

    def test_create_service_accepts_http_status_boundaries(self):
        for status_code in (100, 599):
            with self.subTest(status_code=status_code):
                result = service.create_payment_link_audit_log_service(
                    payment_link=self.first_log.payment_link,
                    action=PaymentLinkAuditLog.Action.CREATED,
                    http_status_code=status_code,
                )
                self.assertEqual(result.http_status_code, status_code)

    def test_record_service_delegates_to_creation_workflow(self):
        result = service.record_payment_link_audit_log_service(
            payment_link=self.first_log.payment_link,
            action=PaymentLinkAuditLog.Action.PAUSED,
            description="Paused by operator",
        )

        self.assertEqual(result.action, PaymentLinkAuditLog.Action.PAUSED)
        self.assertEqual(result.description, "Paused by operator")

    def test_get_service_returns_record(self):
        result = service.get_payment_link_audit_log_service(
            self.first_log.pk,
        )

        self.assertEqual(result, self.first_log)

    def test_get_service_respects_organization_scope(self):
        result = service.get_payment_link_audit_log_service(
            self.first_log.pk,
            organization_id=uuid4(),
        )

        self.assertIsNone(result)

    def test_get_service_respects_context_scope(self):
        result = service.get_payment_link_audit_log_service(
            self.first_log.pk,
            context_id=uuid4(),
        )

        self.assertIsNone(result)

    def test_list_service_returns_all_records(self):
        result = service.list_payment_link_audit_logs_service()

        self.assertSetEqual(
            self.ids(result),
            {
                self.first_log.pk,
                self.second_log.pk,
                self.sensitive_log.pk,
            },
        )

    def test_list_service_applies_organization_and_context_scope(self):
        result = service.list_payment_link_audit_logs_service(
            organization_id=self.first_log.organization_id,
            context_id=self.first_log.context_id,
        )

        self.assertSetEqual(
            self.ids(result),
            {
                self.first_log.pk,
                self.second_log.pk,
                self.sensitive_log.pk,
            },
        )

    def test_organization_and_context_lookup_services(self):
        organization_id = self.first_log.organization_id
        context_id = self.first_log.context_id

        self.assertSetEqual(
            self.ids(
                service.get_payment_link_audit_logs_by_organization_service(
                    organization_id,
                    context_id=context_id,
                )
            ),
            {
                self.first_log.pk,
                self.second_log.pk,
                self.sensitive_log.pk,
            },
        )

        self.assertSetEqual(
            self.ids(
                service.get_payment_link_audit_logs_by_context_service(
                    organization_id,
                    context_id,
                )
            ),
            {
                self.first_log.pk,
                self.second_log.pk,
                self.sensitive_log.pk,
            },
        )

    def test_without_context_service_returns_only_unscoped_records(self):
        unscoped_log = PaymentLinkAuditLogFactory.create(
            context_id=None,
        )

        result = service.get_payment_link_audit_logs_without_context_service(
            unscoped_log.organization_id,
        )

        self.assertIn(unscoped_log.pk, self.ids(result))
        self.assertNotIn(unscoped_log.pk, self.ids(
            service.get_payment_link_audit_logs_without_context_service(
                self.first_log.organization_id,
            )
        ))

    def test_lookup_services_by_payment_link_actor_action_and_source(self):
        self.assertIn(
            self.first_log.pk,
            self.ids(
                service.get_payment_link_audit_logs_by_payment_link_service(
                    self.first_log.payment_link_id,
                    organization_id=self.first_log.organization_id,
                    context_id=self.first_log.context_id,
                )
            ),
        )

        self.assertIn(
            self.first_log.pk,
            self.ids(
                service.get_payment_link_audit_logs_by_actor_service(
                    self.first_log.actor_id,
                    organization_id=self.first_log.organization_id,
                )
            ),
        )

        self.assertIn(
            self.first_log.pk,
            self.ids(
                service.get_payment_link_audit_logs_by_action_service(
                    PaymentLinkAuditLog.Action.CREATED,
                    organization_id=self.first_log.organization_id,
                )
            ),
        )

        self.assertIn(
            self.first_log.pk,
            self.ids(
                service.get_payment_link_audit_logs_by_actions_service(
                    [
                        PaymentLinkAuditLog.Action.CREATED,
                        PaymentLinkAuditLog.Action.UPDATED,
                    ],
                    organization_id=self.first_log.organization_id,
                )
            ),
        )

        self.assertIn(
            self.first_log.pk,
            self.ids(
                service.get_payment_link_audit_logs_by_source_service(
                    PaymentLinkAuditLog.Source.WEB,
                    organization_id=self.first_log.organization_id,
                )
            ),
        )

        self.assertIn(
            self.first_log.pk,
            self.ids(
                service.get_payment_link_audit_logs_by_actor_type_service(
                    PaymentLinkAuditLog.ActorType.USER,
                    organization_id=self.first_log.organization_id,
                )
            ),
        )

    def test_lookup_services_by_request_and_correlation(self):
        request_log = self.second_log
        correlation_log = self.create_log(
            request_id=request_log.request_id,
            correlation_id=request_log.correlation_id,
        )

        self.assertIn(
            request_log.pk,
            self.ids(
                service.get_payment_link_audit_logs_by_request_service(
                    request_log.request_id,
                    organization_id=request_log.organization_id,
                )
            )
        )
        self.assertIn(
            correlation_log.pk,
            self.ids(
                service.get_payment_link_audit_logs_by_correlation_service(
                    request_log.correlation_id,
                    organization_id=request_log.organization_id,
                )
            )
        )

        self.assertIn(
            request_log.pk,
            self.ids(
                service.get_payment_link_audit_logs_for_request_service(
                    request_log.request_id,
                    organization_id=request_log.organization_id,
                )
            )
        )
        self.assertIn(
            correlation_log.pk,
            self.ids(
                service.get_payment_link_audit_logs_for_correlation_service(
                    request_log.correlation_id,
                    organization_id=request_log.organization_id,
                )
            )
        )

    def test_filter_service_combines_supported_criteria(self):
        result = service.filter_payment_link_audit_logs_service(
            organization_id=self.first_log.organization_id,
            context_id=self.first_log.context_id,
            payment_link_id=self.first_log.payment_link_id,
            actor_id=self.first_log.actor_id,
            actor_type=PaymentLinkAuditLog.ActorType.USER,
            action=PaymentLinkAuditLog.Action.CREATED,
            actions=[PaymentLinkAuditLog.Action.CREATED],
            source=PaymentLinkAuditLog.Source.WEB,
            sources=[PaymentLinkAuditLog.Source.WEB],
            object_type="PaymentLink",
            object_id="link-001",
            is_system_generated=False,
            is_sensitive=False,
            has_actor=True,
            has_changes=True,
            has_state_snapshot=True,
            http_method="post",
            http_status_code=201,
            search="created",
        )

        self.assertSetEqual(self.ids(result), {self.first_log.pk})

    def test_filter_service_supports_boolean_false_filters(self):
        result = service.filter_payment_link_audit_logs_service(
            organization_id=self.first_log.organization_id,
            is_system_generated=False,
            is_sensitive=False,
            has_actor=False,
        )

        self.assertIn(
            self.sensitive_log.pk,
            self.ids(
                service.filter_payment_link_audit_logs_service(
                    is_system_generated=True,
                    is_sensitive=True,
                    has_actor=False,
                )
            ),
        )
        self.assertNotIn(self.sensitive_log.pk, self.ids(result))

    def test_filter_service_supports_empty_changes_and_missing_snapshots(self):
        empty_log = self.create_log(
            changes={},
            before_state=None,
            after_state=None,
        )

        result = service.filter_payment_link_audit_logs_service(
            organization_id=empty_log.organization_id,
            has_changes=False,
            has_state_snapshot=False,
        )

        self.assertIn(empty_log.pk, self.ids(result))

    def test_filter_service_supports_date_and_timestamp_bounds(self):
        start = timezone.now() - timedelta(days=1)
        end = timezone.now() + timedelta(days=1)

        result = service.filter_payment_link_audit_logs_service(
            occurred_after=start,
            occurred_before=end,
            created_after=start,
            created_before=end,
        )

        self.assertIn(self.first_log.pk, self.ids(result))

    def test_filter_service_searches_audit_text_fields(self):
        searchable_log = self.create_log(
            actor_label="Unique Actor",
            action_label="Unique action label",
            description="Unique description",
            object_type="UniqueObjectType",
            object_id="unique-object-id",
            request_path="/unique/request/path",
        )

        for term in (
            "Unique Actor",
            "Unique action label",
            "Unique description",
            "UniqueObjectType",
            "unique-object-id",
            "unique/request/path",
        ):
            with self.subTest(term=term):
                result = service.filter_payment_link_audit_logs_service(
                    search=term,
                )
                self.assertIn(searchable_log.pk, self.ids(result))

    def test_recent_services_respect_limits_and_scope(self):
        recent = service.get_recent_payment_link_audit_logs_service(
            organization_id=self.first_log.organization_id,
            context_id=self.first_log.context_id,
            limit=2,
        )
        self.assertEqual(recent.count(), 2)

        for_link = service.get_recent_payment_link_audit_logs_for_link_service(
            self.first_log.payment_link_id,
            organization_id=self.first_log.organization_id,
            context_id=self.first_log.context_id,
            limit=1,
        )
        self.assertEqual(for_link.count(), 1)

        for_actor = service.get_recent_payment_link_audit_logs_for_actor_service(
            self.first_log.actor_id,
            organization_id=self.first_log.organization_id,
            context_id=self.first_log.context_id,
            limit=5,
        )
        self.assertIn(self.first_log.pk, self.ids(for_actor))

    def test_recent_service_rejects_invalid_limits(self):
        for limit in (-1, True, 1.5, "2"):
            with self.subTest(limit=limit):
                with self.assertRaises(ValueError):
                    service.get_recent_payment_link_audit_logs_service(
                        limit=limit,
                    )

    def test_recent_service_accepts_zero_limit(self):
        result = service.get_recent_payment_link_audit_logs_service(limit=0)
        self.assertEqual(list(result), [])

    def test_sensitive_and_non_sensitive_services(self):
        sensitive = service.get_sensitive_payment_link_audit_logs_service(
            organization_id=self.first_log.organization_id,
        )
        non_sensitive = service.get_non_sensitive_payment_link_audit_logs_service(
            organization_id=self.first_log.organization_id,
        )

        self.assertIn(self.sensitive_log.pk, self.ids(sensitive))
        self.assertNotIn(self.sensitive_log.pk, self.ids(non_sensitive))
        self.assertIn(self.first_log.pk, self.ids(non_sensitive))

    def test_system_generated_manual_and_api_services(self):
        system_logs = service.get_system_generated_payment_link_audit_logs_service(
            organization_id=self.first_log.organization_id,
        )
        manual_logs = service.get_manual_payment_link_audit_logs_service(
            organization_id=self.first_log.organization_id,
        )
        api_logs = service.get_api_payment_link_audit_logs_service(
            organization_id=self.first_log.organization_id,
        )

        self.assertIn(self.sensitive_log.pk, self.ids(system_logs))
        self.assertNotIn(self.sensitive_log.pk, self.ids(manual_logs))
        self.assertIn(self.first_log.pk, self.ids(manual_logs))
        self.assertIn(self.second_log.pk, self.ids(api_logs))

    def test_date_range_service_returns_records_inclusive_of_bounds(self):
        start = self.first_log.occurred_at
        end = self.second_log.occurred_at

        result = service.get_payment_link_audit_logs_between_service(
            start,
            end,
            organization_id=self.first_log.organization_id,
        )

        self.assertIn(self.first_log.pk, self.ids(result))
        self.assertIn(self.second_log.pk, self.ids(result))

    def test_date_range_service_rejects_reversed_bounds(self):
        with self.assertRaises(ValueError):
            service.get_payment_link_audit_logs_between_service(
                timezone.now(),
                timezone.now() - timedelta(days=1),
            )

    def test_on_date_service_uses_local_date_boundaries(self):
        target_date = timezone.localdate()
        start = timezone.make_aware(
            datetime.combine(target_date, datetime.min.time()),
            timezone.get_current_timezone(),
        )
        inside = self.create_log(occurred_at=start + timedelta(hours=12))
        outside = self.create_log(occurred_at=start - timedelta(seconds=1))

        result = service.get_payment_link_audit_logs_on_date_service(
            target_date,
            organization_id=inside.organization_id,
        )

        self.assertIn(inside.pk, self.ids(result))
        self.assertNotIn(outside.pk, self.ids(result))

    def test_today_service_returns_current_local_date_records(self):
        today_log = self.create_log(occurred_at=timezone.now())

        result = service.get_todays_payment_link_audit_logs_service(
            organization_id=today_log.organization_id,
        )

        self.assertIn(today_log.pk, self.ids(result))

    def test_object_lookup_service(self):
        result = service.get_payment_link_audit_logs_for_object_service(
            "PaymentLink",
            "link-001",
            organization_id=self.first_log.organization_id,
        )

        self.assertIn(self.first_log.pk, self.ids(result))

    def test_count_services_group_records(self):
        action_counts = service.count_payment_link_audit_logs_by_action_service(
            organization_id=self.first_log.organization_id,
        )
        actor_counts = service.count_payment_link_audit_logs_by_actor_service(
            organization_id=self.first_log.organization_id,
        )
        source_counts = service.count_payment_link_audit_logs_by_source_service(
            organization_id=self.first_log.organization_id,
        )
        link_counts = service.count_payment_link_audit_logs_by_payment_link_service(
            organization_id=self.first_log.organization_id,
        )

        self.assertTrue(action_counts)
        self.assertTrue(actor_counts)
        self.assertTrue(source_counts)
        self.assertTrue(link_counts)
        self.assertTrue(all(item["total"] > 0 for item in action_counts))
        self.assertTrue(all(item["total"] > 0 for item in actor_counts))
        self.assertTrue(all(item["total"] > 0 for item in source_counts))
        self.assertTrue(all(item["total"] > 0 for item in link_counts))

    def test_distinct_value_services(self):
        actions = service.get_distinct_payment_link_audit_actions_service(
            organization_id=self.first_log.organization_id,
        )
        sources = service.get_distinct_payment_link_audit_sources_service(
            organization_id=self.first_log.organization_id,
        )
        actor_types = service.get_distinct_payment_link_audit_actor_types_service(
            organization_id=self.first_log.organization_id,
        )

        self.assertIn(PaymentLinkAuditLog.Action.CREATED, actions)
        self.assertIn(PaymentLinkAuditLog.Action.UPDATED, actions)
        self.assertIn(PaymentLinkAuditLog.Source.WEB, sources)
        self.assertIn(PaymentLinkAuditLog.Source.API, sources)
        self.assertIn(PaymentLinkAuditLog.ActorType.USER, actor_types)
        self.assertIn(PaymentLinkAuditLog.ActorType.API, actor_types)

    def test_latest_for_payment_links_service_returns_latest_per_link(self):
        later_log = self.create_log(
            payment_link=self.first_log.payment_link,
            occurred_at=timezone.now() + timedelta(minutes=5),
        )

        result = service.get_latest_payment_link_audit_logs_for_links_service(
            [self.first_log.payment_link_id],
            organization_id=self.first_log.organization_id,
        )

        self.assertEqual(result.count(), 1)
        self.assertEqual(result.first().pk, later_log.pk)

    def test_get_for_payment_link_ids_service(self):
        result = service.get_payment_link_audit_logs_for_links_service(
            [self.first_log.payment_link_id],
            organization_id=self.first_log.organization_id,
        )

        self.assertIn(self.first_log.pk, self.ids(result))
        self.assertIn(self.second_log.pk, self.ids(result))

    def test_export_service_excludes_sensitive_records_by_default(self):
        result = service.get_payment_link_audit_logs_for_export_service(
            organization_id=self.first_log.organization_id,
        )

        self.assertIn(self.first_log.pk, self.ids(result))
        self.assertNotIn(self.sensitive_log.pk, self.ids(result))

    def test_export_service_can_include_sensitive_records(self):
        result = service.get_payment_link_audit_logs_for_export_service(
            organization_id=self.first_log.organization_id,
            include_sensitive=True,
        )

        self.assertIn(self.sensitive_log.pk, self.ids(result))

    def test_export_service_filters_by_context_time_and_action(self):
        result = service.get_payment_link_audit_logs_for_export_service(
            organization_id=self.first_log.organization_id,
            context_id=self.first_log.context_id,
            occurred_after=self.first_log.occurred_at - timedelta(seconds=1),
            occurred_before=self.first_log.occurred_at + timedelta(seconds=1),
            actions=[PaymentLinkAuditLog.Action.CREATED],
        )

        self.assertSetEqual(self.ids(result), {self.first_log.pk})

    def test_activity_summary_service_returns_expected_totals(self):
        result = service.get_payment_link_audit_activity_summary_service(
            organization_id=self.first_log.organization_id,
        )

        self.assertEqual(result["total"], 3)
        self.assertEqual(result["sensitive"], 1)
        self.assertEqual(result["system_generated"], 1)
        self.assertEqual(result["unique_payment_links"], 1)
        self.assertEqual(result["unique_actors"], 2)

    def test_activity_summary_service_returns_zero_values_for_empty_scope(self):
        result = service.get_payment_link_audit_activity_summary_service(
            organization_id=uuid4(),
        )

        self.assertEqual(
            result,
            {
                "total": 0,
                "sensitive": 0,
                "system_generated": 0,
                "unique_payment_links": 0,
                "unique_actors": 0,
            },
        )

    def test_sensitive_review_service_returns_only_sensitive_records(self):
        result = service.get_payment_link_audit_logs_for_sensitive_review_service(
            organization_id=self.first_log.organization_id,
        )

        self.assertSetEqual(self.ids(result), {self.sensitive_log.pk})

    def test_sensitive_review_service_applies_time_bounds(self):
        result = service.get_payment_link_audit_logs_for_sensitive_review_service(
            organization_id=self.first_log.organization_id,
            occurred_after=self.sensitive_log.occurred_at - timedelta(seconds=1),
            occurred_before=self.sensitive_log.occurred_at + timedelta(seconds=1),
        )

        self.assertSetEqual(self.ids(result), {self.sensitive_log.pk})

    def test_actor_activity_service_scopes_actor_and_time(self):
        result = service.get_payment_link_audit_logs_for_actor_activity_service(
            self.first_log.actor_id,
            organization_id=self.first_log.organization_id,
            context_id=self.first_log.context_id,
            occurred_after=self.first_log.occurred_at - timedelta(seconds=1),
            occurred_before=self.first_log.occurred_at + timedelta(seconds=1),
        )

        self.assertSetEqual(self.ids(result), {self.first_log.pk})

    def test_service_creation_does_not_expose_sensitive_request_fields_in_dict(self):
        result = service.create_payment_link_audit_log_service(
            payment_link=self.first_log.payment_link,
            action=PaymentLinkAuditLog.Action.UPDATED,
            ip_address="192.0.2.20",
            user_agent="Sensitive test agent",
            request_path="/private/path",
            changes={
                "name": "Public name",
                "access_token": "secret-token",
            },
        )

        serialized = result.to_dict()

        self.assertEqual(serialized["changes"], {"name": "Public name"})
        self.assertNotIn("ip_address", serialized)
        self.assertNotIn("user_agent", serialized)
        self.assertNotIn("request_path", serialized)

    def test_service_created_records_are_retrievable_from_database(self):
        result = service.create_payment_link_audit_log_service(
            payment_link=self.first_log.payment_link,
            action=PaymentLinkAuditLog.Action.RESTORED,
        )

        self.assertTrue(
            PaymentLinkAuditLog.objects.filter(pk=result.pk).exists()
        )

    def test_service_creation_is_atomic_when_validation_fails(self):
        before_count = PaymentLinkAuditLog.objects.count()

        with self.assertRaises(ValidationError):
            service.create_payment_link_audit_log_service(
                payment_link=self.first_log.payment_link,
                action="not-a-valid-action",
            )

        self.assertEqual(PaymentLinkAuditLog.objects.count(), before_count)