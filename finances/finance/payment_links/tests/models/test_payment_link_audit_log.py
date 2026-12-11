import uuid
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from core.finance.payment_links.models.audit.payment_link_audit_log import (
    PaymentLinkAuditLog,
)
from core.finance.payment_links.tests.factories.payment_link_audit_log_factory import (
    PaymentLinkAuditLogFactory,
)


class PaymentLinkAuditLogModelTests(TestCase):
    def setUp(self):
        self.audit_log = PaymentLinkAuditLogFactory()

    def test_factory_creates_valid_audit_log(self):
        self.assertIsInstance(self.audit_log, PaymentLinkAuditLog)
        self.assertIsNotNone(self.audit_log.pk)
        self.assertEqual(
            self.audit_log.organization_id,
            self.audit_log.payment_link.organization_id,
        )
        self.assertEqual(
            self.audit_log.context_id,
            self.audit_log.payment_link.context_id,
        )

    def test_default_values_are_applied(self):
        audit_log = PaymentLinkAuditLogFactory(
            actor_label="",
            action_label="",
            object_type="",
            object_id="",
            description="",
            changes={},
            before_state=None,
            after_state=None,
            request_id=None,
            correlation_id=None,
            ip_address=None,
            user_agent="",
            request_path="",
            http_method="",
            http_status_code=None,
            is_system_generated=False,
            is_sensitive=False,
            metadata={},
        )

        self.assertEqual(
            audit_log.actor_type,
            PaymentLinkAuditLog.ActorType.USER,
        )
        self.assertEqual(
            audit_log.source,
            PaymentLinkAuditLog.Source.WEB,
        )
        self.assertEqual(audit_log.changes, {})
        self.assertEqual(audit_log.metadata, {})
        self.assertIsNone(audit_log.before_state)
        self.assertIsNone(audit_log.after_state)
        self.assertFalse(audit_log.is_system_generated)
        self.assertFalse(audit_log.is_sensitive)

    def test_string_representation_contains_action_and_payment_link(self):
        expected = (
            f"{self.audit_log.get_action_display()} "
            f"for payment link {self.audit_log.payment_link_id}"
        )

        self.assertEqual(str(self.audit_log), expected)

    def test_model_ordering_uses_occurred_at_and_created_at_descending(self):
        older = PaymentLinkAuditLogFactory(
            occurred_at=timezone.now() - timedelta(minutes=10)
        )
        newer = PaymentLinkAuditLogFactory(
            occurred_at=timezone.now() + timedelta(minutes=10)
        )

        results = list(PaymentLinkAuditLog.objects.filter(
            pk__in=[older.pk, newer.pk]
        ))

        self.assertEqual(results, [newer, older])

    def test_database_table_name(self):
        self.assertEqual(
            PaymentLinkAuditLog._meta.db_table,
            "finance_payment_link_audit_logs",
        )

    def test_required_action_choices_are_available(self):
        expected_actions = {
            "created",
            "updated",
            "activated",
            "paused",
            "resumed",
            "expired",
            "completed",
            "cancelled",
            "archived",
            "deleted",
            "restored",
            "settings_changed",
            "access_policy_changed",
            "checkout_configuration_changed",
            "payment_method_changed",
            "destination_changed",
            "owner_changed",
            "permission_changed",
            "other",
        }

        self.assertEqual(
            set(PaymentLinkAuditLog.Action.values),
            expected_actions,
        )

    def test_actor_type_choices_are_available(self):
        self.assertEqual(
            set(PaymentLinkAuditLog.ActorType.values),
            {"user", "system", "api", "webhook", "admin", "other"},
        )

    def test_source_choices_are_available(self):
        self.assertEqual(
            set(PaymentLinkAuditLog.Source.values),
            {"web", "api", "admin", "mobile", "webhook", "system", "other"},
        )

    def test_clean_accepts_matching_organization_and_context(self):
        self.audit_log.full_clean()

    def test_clean_rejects_missing_organization(self):
        self.audit_log.organization_id = None

        with self.assertRaises(ValidationError) as context:
            self.audit_log.clean()

        self.assertIn("organization_id", context.exception.message_dict)

    def test_clean_rejects_organization_mismatch(self):
        self.audit_log.organization_id = uuid.uuid4()

        with self.assertRaises(ValidationError) as context:
            self.audit_log.clean()

        self.assertIn("organization_id", context.exception.message_dict)

    def test_clean_rejects_context_mismatch(self):
        self.audit_log.context_id = uuid.uuid4()

        with self.assertRaises(ValidationError) as context:
            self.audit_log.clean()

        self.assertIn("context_id", context.exception.message_dict)

    def test_clean_rejects_unsupported_actor_type(self):
        self.audit_log.actor_type = "unsupported"

        with self.assertRaises(ValidationError) as context:
            self.audit_log.clean()

        self.assertIn("actor_type", context.exception.message_dict)

    def test_clean_rejects_unsupported_source(self):
        self.audit_log.source = "unsupported"

        with self.assertRaises(ValidationError) as context:
            self.audit_log.clean()

        self.assertIn("source", context.exception.message_dict)

    def test_clean_rejects_unsupported_action(self):
        self.audit_log.action = "unsupported"

        with self.assertRaises(ValidationError) as context:
            self.audit_log.clean()

        self.assertIn("action", context.exception.message_dict)

    def test_clean_rejects_non_dictionary_changes(self):
        self.audit_log.changes = ["invalid"]

        with self.assertRaises(ValidationError) as context:
            self.audit_log.clean()

        self.assertIn("changes", context.exception.message_dict)

    def test_clean_rejects_non_dictionary_before_state(self):
        self.audit_log.before_state = ["invalid"]

        with self.assertRaises(ValidationError) as context:
            self.audit_log.clean()

        self.assertIn("before_state", context.exception.message_dict)

    def test_clean_rejects_non_dictionary_after_state(self):
        self.audit_log.after_state = "invalid"

        with self.assertRaises(ValidationError) as context:
            self.audit_log.clean()

        self.assertIn("after_state", context.exception.message_dict)

    def test_clean_accepts_null_state_snapshots(self):
        self.audit_log.before_state = None
        self.audit_log.after_state = None

        self.audit_log.clean()

    def test_clean_rejects_non_dictionary_metadata(self):
        self.audit_log.metadata = ["invalid"]

        with self.assertRaises(ValidationError) as context:
            self.audit_log.clean()

        self.assertIn("metadata", context.exception.message_dict)

    def test_clean_rejects_lowercase_http_method(self):
        self.audit_log.http_method = "post"

        with self.assertRaises(ValidationError) as context:
            self.audit_log.clean()

        self.assertIn("http_method", context.exception.message_dict)

    def test_clean_rejects_http_method_with_whitespace(self):
        self.audit_log.http_method = " POST "

        with self.assertRaises(ValidationError) as context:
            self.audit_log.clean()

        self.assertIn("http_method", context.exception.message_dict)

    def test_clean_rejects_http_method_with_non_alphabetic_characters(self):
        self.audit_log.http_method = "POST1"

        with self.assertRaises(ValidationError) as context:
            self.audit_log.clean()

        self.assertIn("http_method", context.exception.message_dict)

    def test_clean_accepts_uppercase_http_method(self):
        self.audit_log.http_method = "PATCH"

        self.audit_log.clean()

    def test_clean_rejects_http_status_below_valid_range(self):
        self.audit_log.http_status_code = 99

        with self.assertRaises(ValidationError) as context:
            self.audit_log.clean()

        self.assertIn("http_status_code", context.exception.message_dict)

    def test_clean_rejects_http_status_above_valid_range(self):
        self.audit_log.http_status_code = 600

        with self.assertRaises(ValidationError) as context:
            self.audit_log.clean()

        self.assertIn("http_status_code", context.exception.message_dict)

    def test_clean_accepts_valid_http_status_boundaries(self):
        for status_code in (100, 599):
            with self.subTest(status_code=status_code):
                self.audit_log.http_status_code = status_code
                self.audit_log.clean()

    def test_clean_accepts_null_http_status(self):
        self.audit_log.http_status_code = None

        self.audit_log.clean()

    def test_clean_rejects_actor_label_with_surrounding_whitespace(self):
        self.audit_log.actor_label = " Actor "

        with self.assertRaises(ValidationError) as context:
            self.audit_log.clean()

        self.assertIn("actor_label", context.exception.message_dict)

    def test_clean_rejects_object_type_with_surrounding_whitespace(self):
        self.audit_log.object_type = " PaymentLink "

        with self.assertRaises(ValidationError) as context:
            self.audit_log.clean()

        self.assertIn("object_type", context.exception.message_dict)

    def test_clean_rejects_object_id_with_surrounding_whitespace(self):
        self.audit_log.object_id = " link-123 "

        with self.assertRaises(ValidationError) as context:
            self.audit_log.clean()

        self.assertIn("object_id", context.exception.message_dict)

    def test_clean_accepts_trimmed_actor_and_object_identifiers(self):
        self.audit_log.actor_label = "Administrator"
        self.audit_log.object_type = "PaymentLink"
        self.audit_log.object_id = "link-123"

        self.audit_log.clean()

    def test_has_changes_returns_true_for_nonempty_changes(self):
        self.audit_log.changes = {"status": {"old": "draft", "new": "active"}}

        self.assertTrue(self.audit_log.has_changes)

    def test_has_changes_returns_false_for_empty_changes(self):
        self.audit_log.changes = {}

        self.assertFalse(self.audit_log.has_changes)

    def test_has_changes_handles_non_dictionary_value_safely(self):
        self.audit_log.changes = []

        self.assertFalse(self.audit_log.has_changes)

    def test_has_state_snapshot_returns_true_for_before_state(self):
        self.audit_log.before_state = {"status": "draft"}
        self.audit_log.after_state = None

        self.assertTrue(self.audit_log.has_state_snapshot)

    def test_has_state_snapshot_returns_true_for_after_state(self):
        self.audit_log.before_state = None
        self.audit_log.after_state = {"status": "active"}

        self.assertTrue(self.audit_log.has_state_snapshot)

    def test_has_state_snapshot_returns_false_without_snapshots(self):
        self.audit_log.before_state = None
        self.audit_log.after_state = None

        self.assertFalse(self.audit_log.has_state_snapshot)

    def test_has_actor_returns_true_when_actor_id_exists(self):
        self.audit_log.actor_id = uuid.uuid4()

        self.assertTrue(self.audit_log.has_actor)

    def test_has_actor_returns_false_without_actor_id(self):
        self.audit_log.actor_id = None

        self.assertFalse(self.audit_log.has_actor)

    def test_is_api_action_returns_true_for_api_source(self):
        self.audit_log.source = PaymentLinkAuditLog.Source.API

        self.assertTrue(self.audit_log.is_api_action)

    def test_is_api_action_returns_false_for_non_api_source(self):
        self.audit_log.source = PaymentLinkAuditLog.Source.WEB

        self.assertFalse(self.audit_log.is_api_action)

    def test_is_automated_action_for_system_actor(self):
        self.audit_log.actor_type = PaymentLinkAuditLog.ActorType.SYSTEM
        self.audit_log.is_system_generated = False

        self.assertTrue(self.audit_log.is_automated_action)

    def test_is_automated_action_for_webhook_actor(self):
        self.audit_log.actor_type = PaymentLinkAuditLog.ActorType.WEBHOOK
        self.audit_log.is_system_generated = False

        self.assertTrue(self.audit_log.is_automated_action)

    def test_is_automated_action_for_system_generated_record(self):
        self.audit_log.actor_type = PaymentLinkAuditLog.ActorType.USER
        self.audit_log.is_system_generated = True

        self.assertTrue(self.audit_log.is_automated_action)

    def test_is_automated_action_is_false_for_manual_user_action(self):
        self.audit_log.actor_type = PaymentLinkAuditLog.ActorType.USER
        self.audit_log.is_system_generated = False

        self.assertFalse(self.audit_log.is_automated_action)

    def test_get_safe_changes_removes_sensitive_keys(self):
        self.audit_log.changes = {
            "name": "Updated link",
            "password": "secret-password",
            "secret": "private-secret",
            "token": "private-token",
            "access_token": "access-token",
            "refresh_token": "refresh-token",
            "authorization": "Bearer private",
            "api_key": "private-api-key",
            "private_key": "private-key",
            "card_number": "4111111111111111",
            "cvv": "123",
            "cvc": "123",
            "security_code": "123",
        }

        safe_changes = self.audit_log.get_safe_changes()

        self.assertEqual(safe_changes, {"name": "Updated link"})

    def test_get_safe_changes_is_case_insensitive_for_sensitive_keys(self):
        self.audit_log.changes = {
            "Password": "secret",
            "API_KEY": "private",
            "Name": "Updated",
        }

        self.assertEqual(
            self.audit_log.get_safe_changes(),
            {"Name": "Updated"},
        )

    def test_get_safe_changes_preserves_unlisted_keys(self):
        self.audit_log.changes = {
            "email": "user@example.com",
            "status": "active",
            "payment_method": "bank_transfer",
        }

        self.assertEqual(
            self.audit_log.get_safe_changes(),
            self.audit_log.changes,
        )

    def test_get_safe_changes_returns_empty_dictionary_for_invalid_value(self):
        self.audit_log.changes = ["invalid"]

        self.assertEqual(self.audit_log.get_safe_changes(), {})

    def test_to_dict_returns_expected_fields(self):
        result = self.audit_log.to_dict()

        expected_fields = {
            "id",
            "payment_link_id",
            "organization_id",
            "context_id",
            "actor_id",
            "actor_type",
            "actor_label",
            "action",
            "action_label",
            "source",
            "object_type",
            "object_id",
            "description",
            "changes",
            "request_id",
            "correlation_id",
            "http_method",
            "http_status_code",
            "is_system_generated",
            "is_sensitive",
            "occurred_at",
            "created_at",
        }

        self.assertEqual(set(result), expected_fields)

    def test_to_dict_serializes_uuid_identifiers_as_strings(self):
        result = self.audit_log.to_dict()

        self.assertEqual(result["id"], str(self.audit_log.pk))
        self.assertEqual(
            result["payment_link_id"],
            str(self.audit_log.payment_link_id),
        )
        self.assertEqual(
            result["organization_id"],
            str(self.audit_log.organization_id),
        )
        self.assertEqual(result["actor_id"], str(self.audit_log.actor_id))
        self.assertEqual(result["request_id"], str(self.audit_log.request_id))
        self.assertEqual(
            result["correlation_id"],
            str(self.audit_log.correlation_id),
        )

    def test_to_dict_returns_null_for_optional_identifiers(self):
        self.audit_log.actor_id = None
        self.audit_log.request_id = None
        self.audit_log.correlation_id = None
        self.audit_log.context_id = None

        result = self.audit_log.to_dict()

        self.assertIsNone(result["actor_id"])
        self.assertIsNone(result["request_id"])
        self.assertIsNone(result["correlation_id"])
        self.assertIsNone(result["context_id"])

    def test_to_dict_uses_action_display_when_action_label_is_empty(self):
        self.audit_log.action_label = ""

        result = self.audit_log.to_dict()

        self.assertEqual(
            result["action_label"],
            self.audit_log.get_action_display(),
        )

    def test_to_dict_prefers_custom_action_label(self):
        self.audit_log.action_label = "Payment link updated"

        result = self.audit_log.to_dict()

        self.assertEqual(result["action_label"], "Payment link updated")

    def test_to_dict_excludes_sensitive_request_fields(self):
        result = self.audit_log.to_dict()

        self.assertNotIn("ip_address", result)
        self.assertNotIn("user_agent", result)
        self.assertNotIn("request_path", result)
        self.assertNotIn("metadata", result)
        self.assertNotIn("before_state", result)
        self.assertNotIn("after_state", result)

    def test_to_dict_uses_safe_changes(self):
        self.audit_log.changes = {
            "name": "Updated",
            "token": "sensitive-token",
        }

        result = self.audit_log.to_dict()

        self.assertEqual(result["changes"], {"name": "Updated"})

    def test_created_factory_trait_builds_creation_event(self):
        audit_log = PaymentLinkAuditLogFactory(created=True)

        self.assertEqual(
            audit_log.action,
            PaymentLinkAuditLog.Action.CREATED,
        )
        self.assertIsNone(audit_log.before_state)
        self.assertEqual(audit_log.after_state, {"status": "draft"})

    def test_system_generated_factory_trait_builds_system_event(self):
        audit_log = PaymentLinkAuditLogFactory(system_generated=True)

        self.assertIsNone(audit_log.actor_id)
        self.assertEqual(
            audit_log.actor_type,
            PaymentLinkAuditLog.ActorType.SYSTEM,
        )
        self.assertEqual(
            audit_log.source,
            PaymentLinkAuditLog.Source.SYSTEM,
        )
        self.assertTrue(audit_log.is_system_generated)

    def test_api_action_factory_trait_builds_api_event(self):
        audit_log = PaymentLinkAuditLogFactory(api_action=True)

        self.assertEqual(
            audit_log.source,
            PaymentLinkAuditLog.Source.API,
        )
        self.assertEqual(audit_log.http_method, "POST")

    def test_sensitive_factory_trait_marks_record_sensitive(self):
        audit_log = PaymentLinkAuditLogFactory(sensitive=True)

        self.assertTrue(audit_log.is_sensitive)

    def test_without_actor_factory_trait_removes_actor(self):
        audit_log = PaymentLinkAuditLogFactory(without_actor=True)

        self.assertIsNone(audit_log.actor_id)
        self.assertEqual(audit_log.actor_label, "")

    def test_without_state_factory_trait_removes_snapshots(self):
        audit_log = PaymentLinkAuditLogFactory(without_state=True)

        self.assertIsNone(audit_log.before_state)
        self.assertIsNone(audit_log.after_state)
        self.assertFalse(audit_log.has_state_snapshot)

    def test_without_request_context_factory_trait_clears_request_fields(self):
        audit_log = PaymentLinkAuditLogFactory(
            without_request_context=True
        )

        self.assertIsNone(audit_log.request_id)
        self.assertIsNone(audit_log.correlation_id)
        self.assertIsNone(audit_log.ip_address)
        self.assertEqual(audit_log.user_agent, "")
        self.assertEqual(audit_log.request_path, "")
        self.assertEqual(audit_log.http_method, "")
        self.assertIsNone(audit_log.http_status_code)

    def test_audit_log_is_deleted_when_payment_link_is_deleted(self):
        payment_link = self.audit_log.payment_link
        audit_log_id = self.audit_log.pk

        payment_link.delete()

        self.assertFalse(
            PaymentLinkAuditLog.objects.filter(pk=audit_log_id).exists()
        )

    def test_http_status_database_constraint_rejects_invalid_value(self):
        invalid_log = PaymentLinkAuditLogFactory.build(
            http_status_code=600
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                invalid_log.save(force_insert=True)