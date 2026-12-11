from datetime import timedelta
from uuid import uuid4

from django.test import TestCase
from django.utils import timezone

from core.finance.payment_links.models.audit.payment_link_audit_log import (
    PaymentLinkAuditLog,
)
from core.finance.payment_links.selectors.audit.payment_link_audit_log_selector import (
    PaymentLinkAuditLogSelector,
)
from core.finance.payment_links.tests.factories.payment_link_audit_log_factory import (
    PaymentLinkAuditLogFactory,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


class PaymentLinkAuditLogSelectorTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.organization_id = uuid4()
        cls.context_id = uuid4()
        cls.other_context_id = uuid4()
        cls.other_organization_id = uuid4()
        cls.actor_id = uuid4()
        cls.other_actor_id = uuid4()
        cls.request_id = uuid4()
        cls.correlation_id = uuid4()

        cls.payment_link = PaymentLinkFactory(
            organization_id=cls.organization_id,
            context_id=cls.context_id,
        )
        cls.other_payment_link = PaymentLinkFactory(
            organization_id=cls.organization_id,
            context_id=cls.context_id,
        )
        cls.other_organization_payment_link = PaymentLinkFactory(
            organization_id=cls.other_organization_id,
            context_id=cls.other_context_id,
        )

        cls.now = timezone.now()

        cls.created_log = PaymentLinkAuditLogFactory(
            payment_link=cls.payment_link,
            organization_id=cls.organization_id,
            context_id=cls.context_id,
            actor_id=cls.actor_id,
            actor_type=PaymentLinkAuditLog.ActorType.USER,
            actor_label="Audit User",
            action=PaymentLinkAuditLog.Action.CREATED,
            action_label="Payment link created",
            source=PaymentLinkAuditLog.Source.WEB,
            object_type="PaymentLink",
            object_id="link-001",
            description="Created a payment link",
            changes={"name": {"old": "", "new": "Registration"}},
            before_state=None,
            after_state={"name": "Registration"},
            request_id=cls.request_id,
            correlation_id=cls.correlation_id,
            http_method="POST",
            http_status_code=201,
            is_system_generated=False,
            is_sensitive=False,
            occurred_at=cls.now - timedelta(hours=3),
        )

        cls.updated_log = PaymentLinkAuditLogFactory(
            payment_link=cls.payment_link,
            organization_id=cls.organization_id,
            context_id=cls.context_id,
            actor_id=cls.actor_id,
            actor_type=PaymentLinkAuditLog.ActorType.USER,
            actor_label="Audit User",
            action=PaymentLinkAuditLog.Action.UPDATED,
            action_label="Payment link updated",
            source=PaymentLinkAuditLog.Source.API,
            object_type="PaymentLink",
            object_id="link-001",
            description="Updated payment link details",
            changes={"description": {"old": "Old", "new": "New"}},
            before_state={"description": "Old"},
            after_state={"description": "New"},
            request_id=uuid4(),
            correlation_id=cls.correlation_id,
            http_method="PATCH",
            http_status_code=200,
            is_system_generated=False,
            is_sensitive=False,
            occurred_at=cls.now - timedelta(hours=2),
        )

        cls.system_log = PaymentLinkAuditLogFactory(
            payment_link=cls.payment_link,
            organization_id=cls.organization_id,
            context_id=cls.context_id,
            actor_id=None,
            actor_type=PaymentLinkAuditLog.ActorType.SYSTEM,
            actor_label="System",
            action=PaymentLinkAuditLog.Action.EXPIRED,
            source=PaymentLinkAuditLog.Source.SYSTEM,
            changes={},
            before_state=None,
            after_state=None,
            is_system_generated=True,
            is_sensitive=True,
            occurred_at=cls.now - timedelta(hours=1),
        )

        cls.webhook_log = PaymentLinkAuditLogFactory(
            payment_link=cls.payment_link,
            organization_id=cls.organization_id,
            context_id=cls.context_id,
            actor_id=cls.other_actor_id,
            actor_type=PaymentLinkAuditLog.ActorType.WEBHOOK,
            action=PaymentLinkAuditLog.Action.PAYMENT_METHOD_CHANGED,
            source=PaymentLinkAuditLog.Source.WEBHOOK,
            is_system_generated=False,
            is_sensitive=False,
            occurred_at=cls.now,
        )

        cls.other_context_log = PaymentLinkAuditLogFactory(
            payment_link=cls.other_organization_payment_link,
            organization_id=cls.other_organization_id,
            context_id=cls.other_context_id,
            actor_id=cls.other_actor_id,
            action=PaymentLinkAuditLog.Action.CANCELLED,
            source=PaymentLinkAuditLog.Source.MOBILE,
            occurred_at=cls.now,
        )

        cls.no_context_payment_link = PaymentLinkFactory(
            organization_id=cls.organization_id,
            context_id=None,
        )
        cls.no_context_log = PaymentLinkAuditLogFactory(
            payment_link=cls.no_context_payment_link,
            organization_id=cls.organization_id,
            context_id=None,
            actor_id=None,
            action=PaymentLinkAuditLog.Action.OTHER,
            occurred_at=cls.now,
        )

    def create_log(self, **kwargs):
        defaults = {
            "payment_link": self.payment_link,
            "organization_id": self.organization_id,
            "context_id": self.context_id,
            "occurred_at": timezone.now(),
        }
        defaults.update(kwargs)
        return PaymentLinkAuditLogFactory(**defaults)

    def ids(self, queryset):
        return set(queryset.values_list("pk", flat=True))

    def test_base_queryset_selects_related_payment_link(self):
        queryset = PaymentLinkAuditLogSelector.base_queryset()

        self.assertIn(
            "payment_link",
            queryset.query.select_related,
        )

        with self.assertNumQueries(1):
            logs = list(queryset[:1])
            if logs:
                _ = logs[0].payment_link

    def test_get_by_id_returns_matching_record(self):
        result = PaymentLinkAuditLogSelector.get_by_id(
            self.created_log.pk,
        )

        self.assertEqual(result, self.created_log)

    def test_get_by_id_returns_none_for_unknown_id(self):
        self.assertIsNone(
            PaymentLinkAuditLogSelector.get_by_id(uuid4()),
        )

    def test_get_by_id_applies_organization_scope(self):
        self.assertIsNone(
            PaymentLinkAuditLogSelector.get_by_id(
                self.created_log.pk,
                organization_id=self.other_organization_id,
            ),
        )

    def test_get_by_id_applies_context_scope(self):
        self.assertIsNone(
            PaymentLinkAuditLogSelector.get_by_id(
                self.created_log.pk,
                context_id=self.other_context_id,
            ),
        )

    def test_get_all_returns_all_records_without_scope(self):
        queryset = PaymentLinkAuditLogSelector.get_all()

        self.assertEqual(
            queryset.count(),
            PaymentLinkAuditLog.objects.count(),
        )

    def test_get_all_filters_by_organization(self):
        queryset = PaymentLinkAuditLogSelector.get_all(
            organization_id=self.organization_id,
        )

        self.assertIn(self.created_log.pk, self.ids(queryset))
        self.assertNotIn(self.other_context_log.pk, self.ids(queryset))

    def test_get_all_filters_by_context(self):
        queryset = PaymentLinkAuditLogSelector.get_all(
            context_id=self.context_id,
        )

        self.assertIn(self.created_log.pk, self.ids(queryset))
        self.assertNotIn(self.other_context_log.pk, self.ids(queryset))

    def test_get_all_combines_organization_and_context_scopes(self):
        queryset = PaymentLinkAuditLogSelector.get_all(
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(
            self.ids(queryset),
            {
                self.created_log.pk,
                self.updated_log.pk,
                self.system_log.pk,
                self.webhook_log.pk,
            },
        )

    def test_get_by_organization_delegates_to_scoped_records(self):
        queryset = PaymentLinkAuditLogSelector.get_by_organization(
            self.organization_id,
        )

        self.assertIn(self.created_log.pk, self.ids(queryset))
        self.assertNotIn(self.other_context_log.pk, self.ids(queryset))

    def test_get_by_organization_can_filter_context(self):
        queryset = PaymentLinkAuditLogSelector.get_by_organization(
            self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(
            self.ids(queryset),
            {
                self.created_log.pk,
                self.updated_log.pk,
                self.system_log.pk,
                self.webhook_log.pk,
            },
        )

    def test_get_by_context_filters_organization_and_context(self):
        queryset = PaymentLinkAuditLogSelector.get_by_context(
            self.organization_id,
            self.context_id,
        )

        self.assertEqual(
            self.ids(queryset),
            {
                self.created_log.pk,
                self.updated_log.pk,
                self.system_log.pk,
                self.webhook_log.pk,
            },
        )

    def test_get_without_context_returns_organization_records_without_context(self):
        queryset = PaymentLinkAuditLogSelector.get_without_context(
            self.organization_id,
        )

        self.assertEqual(self.ids(queryset), {self.no_context_log.pk})

    def test_get_by_payment_link_filters_payment_link(self):
        queryset = PaymentLinkAuditLogSelector.get_by_payment_link(
            self.payment_link.pk,
        )

        self.assertEqual(
            self.ids(queryset),
            {
                self.created_log.pk,
                self.updated_log.pk,
                self.system_log.pk,
                self.webhook_log.pk,
            },
        )

    def test_get_by_payment_link_applies_additional_scopes(self):
        queryset = PaymentLinkAuditLogSelector.get_by_payment_link(
            self.payment_link.pk,
            organization_id=self.organization_id,
            context_id=self.other_context_id,
        )

        self.assertFalse(queryset.exists())

    def test_get_by_actor_filters_actor(self):
        queryset = PaymentLinkAuditLogSelector.get_by_actor(
            self.actor_id,
        )

        self.assertEqual(
            self.ids(queryset),
            {self.created_log.pk, self.updated_log.pk},
        )

    def test_get_by_actor_applies_organization_and_context_scopes(self):
        queryset = PaymentLinkAuditLogSelector.get_by_actor(
            self.actor_id,
            organization_id=self.other_organization_id,
            context_id=self.context_id,
        )

        self.assertFalse(queryset.exists())

    def test_get_by_action_filters_action(self):
        queryset = PaymentLinkAuditLogSelector.get_by_action(
            PaymentLinkAuditLog.Action.CREATED,
        )

        self.assertEqual(self.ids(queryset), {self.created_log.pk})

    def test_get_by_action_applies_scopes(self):
        queryset = PaymentLinkAuditLogSelector.get_by_action(
            PaymentLinkAuditLog.Action.CREATED,
            organization_id=self.other_organization_id,
        )

        self.assertFalse(queryset.exists())

    def test_get_by_actions_filters_multiple_actions(self):
        queryset = PaymentLinkAuditLogSelector.get_by_actions(
            [
                PaymentLinkAuditLog.Action.CREATED,
                PaymentLinkAuditLog.Action.UPDATED,
            ],
        )

        self.assertEqual(
            self.ids(queryset),
            {self.created_log.pk, self.updated_log.pk},
        )

    def test_get_by_actions_ignores_empty_values(self):
        queryset = PaymentLinkAuditLogSelector.get_by_actions(
            [
                "",
                PaymentLinkAuditLog.Action.CREATED,
                None,
            ],
        )

        self.assertEqual(self.ids(queryset), {self.created_log.pk})

    def test_get_by_actions_with_empty_values_returns_no_records(self):
        queryset = PaymentLinkAuditLogSelector.get_by_actions([])

        self.assertFalse(queryset.exists())

    def test_get_by_source_filters_source(self):
        queryset = PaymentLinkAuditLogSelector.get_by_source(
            PaymentLinkAuditLog.Source.API,
        )

        self.assertEqual(self.ids(queryset), {self.updated_log.pk})

    def test_get_by_actor_type_filters_actor_type(self):
        queryset = PaymentLinkAuditLogSelector.get_by_actor_type(
            PaymentLinkAuditLog.ActorType.SYSTEM,
        )

        self.assertEqual(self.ids(queryset), {self.system_log.pk})

    def test_get_by_request_id_filters_request_id(self):
        queryset = PaymentLinkAuditLogSelector.get_by_request_id(
            self.request_id,
        )

        self.assertEqual(self.ids(queryset), {self.created_log.pk})

    def test_get_by_request_id_can_scope_organization(self):
        queryset = PaymentLinkAuditLogSelector.get_by_request_id(
            self.request_id,
            organization_id=self.other_organization_id,
        )

        self.assertFalse(queryset.exists())

    def test_get_by_correlation_id_filters_correlation_id(self):
        queryset = PaymentLinkAuditLogSelector.get_by_correlation_id(
            self.correlation_id,
        )

        self.assertEqual(
            self.ids(queryset),
            {self.created_log.pk, self.updated_log.pk},
        )

    def test_get_by_correlation_id_can_scope_organization(self):
        queryset = PaymentLinkAuditLogSelector.get_by_correlation_id(
            self.correlation_id,
            organization_id=self.other_organization_id,
        )

        self.assertFalse(queryset.exists())

    def test_filter_audit_logs_applies_all_supported_exact_filters(self):
        queryset = PaymentLinkAuditLogSelector.filter_audit_logs(
            organization_id=self.organization_id,
            context_id=self.context_id,
            payment_link_id=self.payment_link.pk,
            actor_id=self.actor_id,
            actor_type=PaymentLinkAuditLog.ActorType.USER,
            action=PaymentLinkAuditLog.Action.CREATED,
            source=PaymentLinkAuditLog.Source.WEB,
            object_type="PaymentLink",
            object_id="link-001",
            request_id=self.request_id,
            correlation_id=self.correlation_id,
            is_system_generated=False,
            is_sensitive=False,
            has_actor=True,
            has_changes=True,
            has_state_snapshot=True,
            http_method="post",
            http_status_code=201,
        )

        self.assertEqual(self.ids(queryset), {self.created_log.pk})

    def test_filter_audit_logs_supports_action_and_source_lists(self):
        queryset = PaymentLinkAuditLogSelector.filter_audit_logs(
            organization_id=self.organization_id,
            actions=[
                PaymentLinkAuditLog.Action.CREATED,
                PaymentLinkAuditLog.Action.UPDATED,
            ],
            sources=[
                PaymentLinkAuditLog.Source.WEB,
                PaymentLinkAuditLog.Source.API,
            ],
        )

        self.assertEqual(
            self.ids(queryset),
            {self.created_log.pk, self.updated_log.pk},
        )

    def test_filter_audit_logs_combines_single_and_multiple_action_filters(self):
        queryset = PaymentLinkAuditLogSelector.filter_audit_logs(
            organization_id=self.organization_id,
            action=PaymentLinkAuditLog.Action.CREATED,
            actions=[PaymentLinkAuditLog.Action.UPDATED],
        )

        self.assertFalse(queryset.exists())

    def test_filter_audit_logs_filters_records_without_actor(self):
        queryset = PaymentLinkAuditLogSelector.filter_audit_logs(
            organization_id=self.organization_id,
            has_actor=False,
        )

        self.assertEqual(self.ids(queryset), {self.system_log.pk, self.no_context_log.pk})

    def test_filter_audit_logs_filters_records_with_actor(self):
        queryset = PaymentLinkAuditLogSelector.filter_audit_logs(
            organization_id=self.organization_id,
            has_actor=True,
        )

        self.assertIn(self.created_log.pk, self.ids(queryset))
        self.assertNotIn(self.system_log.pk, self.ids(queryset))

    def test_filter_audit_logs_filters_records_with_changes(self):
        queryset = PaymentLinkAuditLogSelector.filter_audit_logs(
            organization_id=self.organization_id,
            has_changes=True,
        )

        self.assertIn(self.created_log.pk, self.ids(queryset))
        self.assertNotIn(self.system_log.pk, self.ids(queryset))

    def test_filter_audit_logs_filters_records_without_changes(self):
        queryset = PaymentLinkAuditLogSelector.filter_audit_logs(
            organization_id=self.organization_id,
            has_changes=False,
        )

        self.assertEqual(self.ids(queryset), {self.system_log.pk, self.no_context_log.pk})

    def test_filter_audit_logs_filters_records_with_state_snapshots(self):
        queryset = PaymentLinkAuditLogSelector.filter_audit_logs(
            organization_id=self.organization_id,
            has_state_snapshot=True,
        )

        self.assertEqual(
            self.ids(queryset),
            {self.created_log.pk, self.updated_log.pk},
        )

    def test_filter_audit_logs_filters_records_without_state_snapshots(self):
        queryset = PaymentLinkAuditLogSelector.filter_audit_logs(
            organization_id=self.organization_id,
            has_state_snapshot=False,
        )

        self.assertEqual(
            self.ids(queryset),
            {self.system_log.pk, self.webhook_log.pk, self.no_context_log.pk},
        )

    def test_filter_audit_logs_filters_occurred_at_range(self):
        queryset = PaymentLinkAuditLogSelector.filter_audit_logs(
            organization_id=self.organization_id,
            occurred_after=self.now - timedelta(hours=2, minutes=30),
            occurred_before=self.now - timedelta(minutes=30),
        )

        self.assertEqual(
            self.ids(queryset),
            {self.updated_log.pk, self.system_log.pk},
        )

    def test_filter_audit_logs_filters_created_at_range(self):
        lower_bound = self.created_log.created_at - timedelta(seconds=1)
        upper_bound = self.created_log.created_at + timedelta(seconds=1)

        queryset = PaymentLinkAuditLogSelector.filter_audit_logs(
            organization_id=self.organization_id,
            created_after=lower_bound,
            created_before=upper_bound,
        )

        self.assertEqual(self.ids(queryset), {self.created_log.pk})

    def test_filter_audit_logs_filters_http_method_case_insensitively(self):
        queryset = PaymentLinkAuditLogSelector.filter_audit_logs(
            organization_id=self.organization_id,
            http_method=" post ",
        )

        self.assertEqual(self.ids(queryset), {self.created_log.pk})

    def test_filter_audit_logs_filters_http_status_code(self):
        queryset = PaymentLinkAuditLogSelector.filter_audit_logs(
            organization_id=self.organization_id,
            http_status_code=200,
        )

        self.assertEqual(self.ids(queryset), {self.updated_log.pk})

    def test_filter_audit_logs_searches_actor_label(self):
        queryset = PaymentLinkAuditLogSelector.filter_audit_logs(
            organization_id=self.organization_id,
            search="Audit User",
        )

        self.assertEqual(
            self.ids(queryset),
            {self.created_log.pk, self.updated_log.pk},
        )

    def test_filter_audit_logs_searches_action_label(self):
        queryset = PaymentLinkAuditLogSelector.filter_audit_logs(
            organization_id=self.organization_id,
            search="Payment link updated",
        )

        self.assertEqual(self.ids(queryset), {self.updated_log.pk})

    def test_filter_audit_logs_searches_description(self):
        queryset = PaymentLinkAuditLogSelector.filter_audit_logs(
            organization_id=self.organization_id,
            search="Created a payment link",
        )

        self.assertEqual(self.ids(queryset), {self.created_log.pk})

    def test_filter_audit_logs_searches_object_type_and_id(self):
        by_type = PaymentLinkAuditLogSelector.filter_audit_logs(
            organization_id=self.organization_id,
            search="PaymentLink",
        )
        by_id = PaymentLinkAuditLogSelector.filter_audit_logs(
            organization_id=self.organization_id,
            search="link-001",
        )

        self.assertEqual(
            self.ids(by_type),
            {self.created_log.pk, self.updated_log.pk},
        )
        self.assertEqual(
            self.ids(by_id),
            {self.created_log.pk, self.updated_log.pk},
        )

    def test_filter_audit_logs_searches_request_path(self):
        log = self.create_log(
            request_path="/api/payment-links/audit-search/",
        )

        queryset = PaymentLinkAuditLogSelector.filter_audit_logs(
            organization_id=self.organization_id,
            search="audit-search",
        )

        self.assertEqual(self.ids(queryset), {log.pk})

    def test_filter_audit_logs_ignores_blank_search(self):
        queryset = PaymentLinkAuditLogSelector.filter_audit_logs(
            organization_id=self.organization_id,
            search="   ",
        )

        self.assertEqual(
            self.ids(queryset),
            {
                self.created_log.pk,
                self.updated_log.pk,
                self.system_log.pk,
                self.webhook_log.pk,
            },
        )

    def test_get_recent_returns_records_in_default_order(self):
        queryset = PaymentLinkAuditLogSelector.get_recent(
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(
            list(queryset.values_list("pk", flat=True)),
            [
                self.webhook_log.pk,
                self.system_log.pk,
                self.updated_log.pk,
                self.created_log.pk,
            ],
        )

    def test_get_recent_respects_limit(self):
        queryset = PaymentLinkAuditLogSelector.get_recent(
            organization_id=self.organization_id,
            context_id=self.context_id,
            limit=2,
        )

        self.assertEqual(queryset.count(), 2)
        self.assertEqual(
            list(queryset.values_list("pk", flat=True)),
            [self.webhook_log.pk, self.system_log.pk],
        )

    def test_get_recent_with_zero_limit_returns_empty_queryset(self):
        queryset = PaymentLinkAuditLogSelector.get_recent(limit=0)

        self.assertFalse(queryset.exists())

    def test_get_recent_rejects_negative_limit(self):
        with self.assertRaises(ValueError):
            PaymentLinkAuditLogSelector.get_recent(limit=-1)

    def test_get_recent_rejects_boolean_limit(self):
        with self.assertRaises(ValueError):
            PaymentLinkAuditLogSelector.get_recent(limit=True)

    def test_get_recent_rejects_non_integer_limit(self):
        with self.assertRaises(ValueError):
            PaymentLinkAuditLogSelector.get_recent(limit="5")

    def test_get_recent_for_payment_link_limits_results(self):
        queryset = PaymentLinkAuditLogSelector.get_recent_for_payment_link(
            self.payment_link.pk,
            limit=2,
        )

        self.assertEqual(queryset.count(), 2)
        self.assertEqual(
            list(queryset.values_list("pk", flat=True)),
            [self.webhook_log.pk, self.system_log.pk],
        )

    def test_get_recent_for_actor_filters_actor_and_limits_results(self):
        queryset = PaymentLinkAuditLogSelector.get_recent_for_actor(
            self.actor_id,
            limit=1,
        )

        self.assertEqual(list(queryset), [self.updated_log])

    def test_get_recent_for_actor_returns_empty_for_unknown_actor(self):
        queryset = PaymentLinkAuditLogSelector.get_recent_for_actor(uuid4())

        self.assertFalse(queryset.exists())

    def test_get_sensitive_returns_only_sensitive_records(self):
        queryset = PaymentLinkAuditLogSelector.get_sensitive(
            organization_id=self.organization_id,
        )

        self.assertEqual(self.ids(queryset), {self.system_log.pk})

    def test_get_sensitive_applies_context_scope(self):
        queryset = PaymentLinkAuditLogSelector.get_sensitive(
            organization_id=self.organization_id,
            context_id=self.other_context_id,
        )

        self.assertFalse(queryset.exists())

    def test_get_non_sensitive_returns_only_non_sensitive_records(self):
        queryset = PaymentLinkAuditLogSelector.get_non_sensitive(
            organization_id=self.organization_id,
        )

        self.assertEqual(
            self.ids(queryset),
            {
                self.created_log.pk,
                self.updated_log.pk,
                self.webhook_log.pk,
                self.no_context_log.pk,
            },
        )

    def test_get_system_generated_includes_system_flag(self):
        queryset = PaymentLinkAuditLogSelector.get_system_generated(
            organization_id=self.organization_id,
        )

        self.assertIn(self.system_log.pk, self.ids(queryset))

    def test_get_system_generated_includes_system_actor_type(self):
        log = self.create_log(
            actor_type=PaymentLinkAuditLog.ActorType.SYSTEM,
            is_system_generated=False,
        )

        queryset = PaymentLinkAuditLogSelector.get_system_generated(
            organization_id=self.organization_id,
        )

        self.assertIn(log.pk, self.ids(queryset))

    def test_get_system_generated_includes_webhook_actor_type(self):
        queryset = PaymentLinkAuditLogSelector.get_system_generated(
            organization_id=self.organization_id,
        )

        self.assertIn(self.webhook_log.pk, self.ids(queryset))

    def test_get_manual_actions_excludes_system_generated_records(self):
        queryset = PaymentLinkAuditLogSelector.get_manual_actions(
            organization_id=self.organization_id,
        )

        self.assertNotIn(self.system_log.pk, self.ids(queryset))

    def test_get_manual_actions_excludes_system_and_webhook_actor_types(self):
        queryset = PaymentLinkAuditLogSelector.get_manual_actions(
            organization_id=self.organization_id,
        )

        self.assertNotIn(self.webhook_log.pk, self.ids(queryset))

    def test_get_manual_actions_includes_manual_user_actions(self):
        queryset = PaymentLinkAuditLogSelector.get_manual_actions(
            organization_id=self.organization_id,
        )

        self.assertIn(self.created_log.pk, self.ids(queryset))
        self.assertIn(self.updated_log.pk, self.ids(queryset))

    def test_get_api_actions_returns_api_source_records(self):
        queryset = PaymentLinkAuditLogSelector.get_api_actions(
            organization_id=self.organization_id,
        )

        self.assertEqual(self.ids(queryset), {self.updated_log.pk})

    def test_get_actions_between_includes_both_boundaries(self):
        start = self.updated_log.occurred_at
        end = self.system_log.occurred_at

        queryset = PaymentLinkAuditLogSelector.get_actions_between(
            start,
            end,
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(
            self.ids(queryset),
            {self.updated_log.pk, self.system_log.pk},
        )

    def test_get_actions_between_rejects_start_after_end(self):
        with self.assertRaises(ValueError):
            PaymentLinkAuditLogSelector.get_actions_between(
                self.now,
                self.now - timedelta(seconds=1),
            )

    def test_get_actions_between_accepts_equal_boundaries(self):
        queryset = PaymentLinkAuditLogSelector.get_actions_between(
            self.created_log.occurred_at,
            self.created_log.occurred_at,
        )

        self.assertEqual(self.ids(queryset), {self.created_log.pk})

    def test_get_actions_on_date_returns_records_within_local_day(self):
        target_date = timezone.localtime(self.created_log.occurred_at).date()

        log = self.create_log(
            occurred_at=timezone.make_aware(
                timezone.datetime.combine(
                    target_date,
                    timezone.datetime.min.time(),
                ),
                timezone.get_current_timezone(),
            ),
        )

        queryset = PaymentLinkAuditLogSelector.get_actions_on_date(
            target_date,
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertIn(log.pk, self.ids(queryset))

    def test_get_actions_on_date_excludes_records_from_other_dates(self):
        target_date = timezone.localdate(self.created_log.occurred_at)

        queryset = PaymentLinkAuditLogSelector.get_actions_on_date(
            target_date,
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertNotIn(self.webhook_log.pk, self.ids(queryset))

    def test_get_actions_today_uses_current_local_date(self):
        today_log = self.create_log(occurred_at=timezone.now())

        queryset = PaymentLinkAuditLogSelector.get_actions_today(
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertIn(today_log.pk, self.ids(queryset))

    def test_get_actions_for_object_filters_object_type_and_id(self):
        queryset = PaymentLinkAuditLogSelector.get_actions_for_object(
            "PaymentLink",
            "link-001",
            organization_id=self.organization_id,
        )

        self.assertEqual(
            self.ids(queryset),
            {self.created_log.pk, self.updated_log.pk},
        )

    def test_get_actions_for_object_applies_context_scope(self):
        queryset = PaymentLinkAuditLogSelector.get_actions_for_object(
            "PaymentLink",
            "link-001",
            organization_id=self.organization_id,
            context_id=self.other_context_id,
        )

        self.assertFalse(queryset.exists())

    def test_get_actions_for_request_filters_request_id(self):
        queryset = PaymentLinkAuditLogSelector.get_actions_for_request(
            self.request_id,
            organization_id=self.organization_id,
        )

        self.assertEqual(self.ids(queryset), {self.created_log.pk})

    def test_get_actions_for_correlation_filters_correlation_id(self):
        queryset = PaymentLinkAuditLogSelector.get_actions_for_correlation(
            self.correlation_id,
            organization_id=self.organization_id,
        )

        self.assertEqual(
            self.ids(queryset),
            {self.created_log.pk, self.updated_log.pk},
        )

    def test_count_by_action_returns_grouped_counts(self):
        self.create_log(
            action=PaymentLinkAuditLog.Action.CREATED,
        )

        results = PaymentLinkAuditLogSelector.count_by_action(
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        counts = {item["action"]: item["total"] for item in results}

        self.assertEqual(counts[PaymentLinkAuditLog.Action.CREATED], 2)
        self.assertEqual(counts[PaymentLinkAuditLog.Action.UPDATED], 1)
        self.assertEqual(counts[PaymentLinkAuditLog.Action.EXPIRED], 1)

    def test_count_by_action_orders_by_count_then_action(self):
        results = PaymentLinkAuditLogSelector.count_by_action(
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        totals = [item["total"] for item in results]

        self.assertEqual(totals, sorted(totals, reverse=True))

    def test_count_by_actor_groups_actor_fields(self):
        results = PaymentLinkAuditLogSelector.count_by_actor(
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        user_group = next(
            item
            for item in results
            if item["actor_id"] == self.actor_id
        )

        self.assertEqual(user_group["actor_type"], PaymentLinkAuditLog.ActorType.USER)
        self.assertEqual(user_group["actor_label"], "Audit User")
        self.assertEqual(user_group["total"], 2)

    def test_count_by_source_returns_grouped_counts(self):
        results = PaymentLinkAuditLogSelector.count_by_source(
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        counts = {item["source"]: item["total"] for item in results}

        self.assertEqual(counts[PaymentLinkAuditLog.Source.WEB], 1)
        self.assertEqual(counts[PaymentLinkAuditLog.Source.API], 1)
        self.assertEqual(counts[PaymentLinkAuditLog.Source.SYSTEM], 1)

    def test_count_by_payment_link_returns_grouped_counts(self):
        results = PaymentLinkAuditLogSelector.count_by_payment_link(
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        counts = {
            item["payment_link_id"]: item["total"]
            for item in results
        }

        self.assertEqual(counts[self.payment_link.pk], 4)

    def test_count_methods_return_empty_list_for_empty_scope(self):
        self.assertEqual(
            PaymentLinkAuditLogSelector.count_by_action(
                organization_id=uuid4(),
            ),
            [],
        )
        self.assertEqual(
            PaymentLinkAuditLogSelector.count_by_actor(
                organization_id=uuid4(),
            ),
            [],
        )
        self.assertEqual(
            PaymentLinkAuditLogSelector.count_by_source(
                organization_id=uuid4(),
            ),
            [],
        )
        self.assertEqual(
            PaymentLinkAuditLogSelector.count_by_payment_link(
                organization_id=uuid4(),
            ),
            [],
        )

    def test_get_distinct_actions_returns_unique_action_values(self):
        self.create_log(action=PaymentLinkAuditLog.Action.CREATED)

        values = PaymentLinkAuditLogSelector.get_distinct_actions(
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(
            set(values),
            {
                PaymentLinkAuditLog.Action.CREATED,
                PaymentLinkAuditLog.Action.UPDATED,
                PaymentLinkAuditLog.Action.EXPIRED,
                PaymentLinkAuditLog.Action.PAYMENT_METHOD_CHANGED,
            },
        )

    def test_get_distinct_sources_returns_unique_source_values(self):
        values = PaymentLinkAuditLogSelector.get_distinct_sources(
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(
            set(values),
            {
                PaymentLinkAuditLog.Source.WEB,
                PaymentLinkAuditLog.Source.API,
                PaymentLinkAuditLog.Source.SYSTEM,
                PaymentLinkAuditLog.Source.WEBHOOK,
            },
        )

    def test_get_distinct_actor_types_returns_unique_actor_types(self):
        values = PaymentLinkAuditLogSelector.get_distinct_actor_types(
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(
            set(values),
            {
                PaymentLinkAuditLog.ActorType.USER,
                PaymentLinkAuditLog.ActorType.SYSTEM,
                PaymentLinkAuditLog.ActorType.WEBHOOK,
            },
        )

    def test_get_latest_for_payment_links_returns_latest_record_per_link(self):
        other_link_log = self.create_log(
            payment_link=self.other_payment_link,
            action=PaymentLinkAuditLog.Action.CREATED,
            occurred_at=self.now - timedelta(minutes=10),
        )
        latest_other_link_log = self.create_log(
            payment_link=self.other_payment_link,
            action=PaymentLinkAuditLog.Action.UPDATED,
            occurred_at=self.now,
        )

        queryset = PaymentLinkAuditLogSelector.get_latest_for_payment_links(
            [self.payment_link.pk, self.other_payment_link.pk],
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        results = {
            log.payment_link_id: log
            for log in queryset
        }

        self.assertEqual(
            set(results),
            {self.payment_link.pk, self.other_payment_link.pk},
        )
        self.assertEqual(
            results[self.payment_link.pk],
            self.webhook_log,
        )
        self.assertEqual(
            results[self.other_payment_link.pk],
            latest_other_link_log,
        )
        self.assertNotEqual(results[self.other_payment_link.pk], other_link_log)

    def test_get_latest_for_payment_links_returns_empty_for_empty_ids(self):
        queryset = PaymentLinkAuditLogSelector.get_latest_for_payment_links([])

        self.assertFalse(queryset.exists())

    def test_get_queryset_for_export_requires_organization_scope(self):
        queryset = PaymentLinkAuditLogSelector.get_queryset_for_export(
            organization_id=self.organization_id,
        )

        self.assertTrue(
            all(
                log.organization_id == self.organization_id
                for log in queryset
            )
        )

    def test_get_queryset_for_export_excludes_sensitive_by_default(self):
        queryset = PaymentLinkAuditLogSelector.get_queryset_for_export(
            organization_id=self.organization_id,
        )

        self.assertNotIn(self.system_log.pk, self.ids(queryset))

    def test_get_queryset_for_export_can_include_sensitive_records(self):
        queryset = PaymentLinkAuditLogSelector.get_queryset_for_export(
            organization_id=self.organization_id,
            include_sensitive=True,
        )

        self.assertIn(self.system_log.pk, self.ids(queryset))

    def test_get_queryset_for_export_filters_context_and_date_range(self):
        queryset = PaymentLinkAuditLogSelector.get_queryset_for_export(
            organization_id=self.organization_id,
            context_id=self.context_id,
            occurred_after=self.updated_log.occurred_at,
            occurred_before=self.system_log.occurred_at,
            include_sensitive=True,
        )

        self.assertEqual(
            self.ids(queryset),
            {self.updated_log.pk, self.system_log.pk},
        )

    def test_get_queryset_for_export_filters_actions(self):
        queryset = PaymentLinkAuditLogSelector.get_queryset_for_export(
            organization_id=self.organization_id,
            actions=[
                PaymentLinkAuditLog.Action.CREATED,
                PaymentLinkAuditLog.Action.UPDATED,
            ],
        )

        self.assertEqual(
            self.ids(queryset),
            {self.created_log.pk, self.updated_log.pk},
        )

    def test_get_queryset_for_export_ignores_empty_action_values(self):
        queryset = PaymentLinkAuditLogSelector.get_queryset_for_export(
            organization_id=self.organization_id,
            actions=["", None],
        )

        self.assertNotIn(self.other_context_log.pk, self.ids(queryset))
        self.assertIn(self.system_log.pk, self.ids(queryset))

    def test_get_activity_summary_returns_expected_aggregates(self):
        summary = PaymentLinkAuditLogSelector.get_activity_summary(
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(summary["total"], 4)
        self.assertEqual(summary["sensitive"], 1)
        self.assertEqual(summary["system_generated"], 1)
        self.assertEqual(summary["unique_payment_links"], 1)
        self.assertEqual(summary["unique_actors"], 2)

    def test_get_activity_summary_applies_date_range(self):
        summary = PaymentLinkAuditLogSelector.get_activity_summary(
            organization_id=self.organization_id,
            context_id=self.context_id,
            occurred_after=self.updated_log.occurred_at,
            occurred_before=self.system_log.occurred_at,
        )

        self.assertEqual(summary["total"], 2)
        self.assertEqual(summary["sensitive"], 1)
        self.assertEqual(summary["unique_payment_links"], 1)

    def test_get_activity_summary_returns_zero_values_for_empty_scope(self):
        summary = PaymentLinkAuditLogSelector.get_activity_summary(
            organization_id=uuid4(),
        )

        self.assertEqual(
            summary,
            {
                "total": 0,
                "sensitive": 0,
                "system_generated": 0,
                "unique_payment_links": 0,
                "unique_actors": 0,
            },
        )

    def test_get_for_payment_link_ids_returns_records_for_supplied_links(self):
        queryset = PaymentLinkAuditLogSelector.get_for_payment_link_ids(
            [self.payment_link.pk],
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(
            self.ids(queryset),
            {
                self.created_log.pk,
                self.updated_log.pk,
                self.system_log.pk,
                self.webhook_log.pk,
            },
        )

    def test_get_for_payment_link_ids_returns_empty_for_empty_ids(self):
        queryset = PaymentLinkAuditLogSelector.get_for_payment_link_ids([])

        self.assertFalse(queryset.exists())

    def test_get_queryset_for_sensitive_review_returns_sensitive_records(self):
        queryset = PaymentLinkAuditLogSelector.get_queryset_for_sensitive_review(
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(self.ids(queryset), {self.system_log.pk})

    def test_get_queryset_for_sensitive_review_filters_date_range(self):
        queryset = PaymentLinkAuditLogSelector.get_queryset_for_sensitive_review(
            organization_id=self.organization_id,
            context_id=self.context_id,
            occurred_after=self.system_log.occurred_at,
            occurred_before=self.system_log.occurred_at,
        )

        self.assertEqual(self.ids(queryset), {self.system_log.pk})

    def test_get_queryset_for_actor_activity_filters_actor_and_scope(self):
        queryset = PaymentLinkAuditLogSelector.get_queryset_for_actor_activity(
            self.actor_id,
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(
            self.ids(queryset),
            {self.created_log.pk, self.updated_log.pk},
        )

    def test_get_queryset_for_actor_activity_filters_date_range(self):
        queryset = PaymentLinkAuditLogSelector.get_queryset_for_actor_activity(
            self.actor_id,
            organization_id=self.organization_id,
            context_id=self.context_id,
            occurred_after=self.updated_log.occurred_at,
            occurred_before=self.updated_log.occurred_at,
        )

        self.assertEqual(self.ids(queryset), {self.updated_log.pk})

    def test_get_queryset_for_actor_activity_returns_empty_for_unknown_actor(self):
        queryset = PaymentLinkAuditLogSelector.get_queryset_for_actor_activity(
            uuid4(),
            organization_id=self.organization_id,
        )

        self.assertFalse(queryset.exists())

    def test_scoped_selectors_do_not_return_another_organizations_records(self):
        selectors = [
            PaymentLinkAuditLogSelector.get_by_organization(
                self.organization_id,
            ),
            PaymentLinkAuditLogSelector.get_by_payment_link(
                self.payment_link.pk,
                organization_id=self.organization_id,
            ),
            PaymentLinkAuditLogSelector.filter_audit_logs(
                organization_id=self.organization_id,
            ),
            PaymentLinkAuditLogSelector.get_queryset_for_export(
                organization_id=self.organization_id,
            ),
            PaymentLinkAuditLogSelector.get_queryset_for_sensitive_review(
                organization_id=self.organization_id,
            ),
        ]

        for queryset in selectors:
            with self.subTest(queryset=queryset.query):
                self.assertNotIn(
                    self.other_context_log.pk,
                    self.ids(queryset),
                )

    def test_selector_methods_return_querysets_for_record_queries(self):
        querysets = [
            PaymentLinkAuditLogSelector.base_queryset(),
            PaymentLinkAuditLogSelector.get_all(),
            PaymentLinkAuditLogSelector.get_by_organization(
                self.organization_id,
            ),
            PaymentLinkAuditLogSelector.get_by_context(
                self.organization_id,
                self.context_id,
            ),
            PaymentLinkAuditLogSelector.get_without_context(
                self.organization_id,
            ),
            PaymentLinkAuditLogSelector.get_by_payment_link(
                self.payment_link.pk,
            ),
            PaymentLinkAuditLogSelector.get_by_actor(self.actor_id),
            PaymentLinkAuditLogSelector.get_by_action(
                PaymentLinkAuditLog.Action.CREATED,
            ),
            PaymentLinkAuditLogSelector.get_by_actions(
                [PaymentLinkAuditLog.Action.CREATED],
            ),
            PaymentLinkAuditLogSelector.get_by_source(
                PaymentLinkAuditLog.Source.WEB,
            ),
            PaymentLinkAuditLogSelector.get_by_actor_type(
                PaymentLinkAuditLog.ActorType.USER,
            ),
            PaymentLinkAuditLogSelector.filter_audit_logs(),
            PaymentLinkAuditLogSelector.get_recent(),
            PaymentLinkAuditLogSelector.get_recent_for_payment_link(
                self.payment_link.pk,
            ),
            PaymentLinkAuditLogSelector.get_recent_for_actor(self.actor_id),
            PaymentLinkAuditLogSelector.get_sensitive(),
            PaymentLinkAuditLogSelector.get_non_sensitive(),
            PaymentLinkAuditLogSelector.get_system_generated(),
            PaymentLinkAuditLogSelector.get_manual_actions(),
            PaymentLinkAuditLogSelector.get_api_actions(),
            PaymentLinkAuditLogSelector.get_actions_between(
                self.now - timedelta(days=1),
                self.now + timedelta(days=1),
            ),
            PaymentLinkAuditLogSelector.get_actions_on_date(
                timezone.localdate(),
            ),
            PaymentLinkAuditLogSelector.get_actions_today(),
            PaymentLinkAuditLogSelector.get_actions_for_object(
                "PaymentLink",
                "link-001",
            ),
            PaymentLinkAuditLogSelector.get_actions_for_request(
                self.request_id,
            ),
            PaymentLinkAuditLogSelector.get_actions_for_correlation(
                self.correlation_id,
            ),
            PaymentLinkAuditLogSelector.get_latest_for_payment_links(
                [self.payment_link.pk],
            ),
            PaymentLinkAuditLogSelector.get_queryset_for_export(
                organization_id=self.organization_id,
            ),
            PaymentLinkAuditLogSelector.get_for_payment_link_ids(
                [self.payment_link.pk],
            ),
            PaymentLinkAuditLogSelector.get_queryset_for_sensitive_review(
                organization_id=self.organization_id,
            ),
            PaymentLinkAuditLogSelector.get_queryset_for_actor_activity(
                self.actor_id,
                organization_id=self.organization_id,
            ),
        ]

        for queryset in querysets:
            with self.subTest(queryset=type(queryset).__name__):
                self.assertTrue(hasattr(queryset, "query"))
                self.assertTrue(hasattr(queryset, "filter"))