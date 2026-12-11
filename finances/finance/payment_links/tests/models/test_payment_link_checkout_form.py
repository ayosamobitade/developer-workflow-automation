from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from core.finance.payment_links.models.checkout.payment_link_checkout_form import (
    PaymentLinkCheckoutForm,
)
from core.finance.payment_links.tests.factories.payment_link_checkout_form_factory import (
    PaymentLinkCheckoutFormFactory,
)


class PaymentLinkCheckoutFormModelTests(TestCase):
    def setUp(self):
        self.form = PaymentLinkCheckoutFormFactory()
        self.checkout = self.form.checkout

    def test_factory_creates_valid_form(self):
        self.assertIsInstance(self.form, PaymentLinkCheckoutForm)
        self.assertTrue(self.form.pk)
        self.assertEqual(self.form.organization_id, self.checkout.organization_id)
        self.assertEqual(self.form.context_id, self.checkout.context_id)

    def test_string_representation_includes_name_and_checkout_id(self):
        self.assertEqual(
            str(self.form),
            f"{self.form.name} ({self.form.checkout_id})",
        )

    def test_uuid_primary_key_is_generated(self):
        self.assertIsNotNone(self.form.pk)

    def test_default_values(self):
        form = PaymentLinkCheckoutFormFactory()

        self.assertEqual(form.name, "Checkout form 1")
        self.assertEqual(form.status, PaymentLinkCheckoutForm.Status.ACTIVE)
        self.assertTrue(form.is_enabled)
        self.assertFalse(form.is_required)
        self.assertEqual(
            form.layout,
            PaymentLinkCheckoutForm.Layout.SINGLE_COLUMN,
        )
        self.assertEqual(
            form.submission_mode,
            PaymentLinkCheckoutForm.SubmissionMode.INLINE,
        )
        self.assertEqual(form.submit_button_label, "Continue to payment")
        self.assertTrue(form.show_progress_indicator)
        self.assertTrue(form.allow_customer_to_edit)
        self.assertTrue(form.validate_on_blur)
        self.assertTrue(form.validate_on_submit)
        self.assertEqual(form.settings, {})
        self.assertEqual(form.metadata, {})

    def test_save_derives_organization_and_context_from_checkout(self):
        self.form.organization_id = self.form.organization_id.__class__(
            "00000000000000000000000000000001"
        )
        self.form.context_id = None

        self.form.save()

        self.form.refresh_from_db()
        self.assertEqual(
            self.form.organization_id,
            self.checkout.organization_id,
        )
        self.assertEqual(self.form.context_id, self.checkout.context_id)

    def test_save_normalizes_none_json_fields(self):
        self.form.settings = None
        self.form.metadata = None

        self.form.save()

        self.form.refresh_from_db()
        self.assertEqual(self.form.settings, {})
        self.assertEqual(self.form.metadata, {})

    def test_timestamps_are_populated(self):
        self.assertIsNotNone(self.form.created_at)
        self.assertIsNotNone(self.form.updated_at)

    def test_updated_at_changes_when_form_is_saved(self):
        original_updated_at = self.form.updated_at

        self.form.description = "Updated checkout form description."
        self.form.save()
        self.form.refresh_from_db()

        self.assertGreaterEqual(self.form.updated_at, original_updated_at)

    def test_is_active_for_enabled_active_form(self):
        self.assertTrue(self.form.is_active)

    def test_is_not_active_when_disabled(self):
        form = PaymentLinkCheckoutFormFactory(disabled=True)

        self.assertFalse(form.is_active)

    def test_is_not_active_when_inactive(self):
        form = PaymentLinkCheckoutFormFactory(inactive=True)

        self.assertFalse(form.is_active)

    def test_is_not_active_when_archived(self):
        form = PaymentLinkCheckoutFormFactory(archived=True)

        self.assertFalse(form.is_active)

    def test_is_multi_step_for_multi_step_submission_mode(self):
        form = PaymentLinkCheckoutFormFactory(multi_step=True)

        self.assertTrue(form.is_multi_step)

    def test_is_not_multi_step_for_inline_submission_mode(self):
        self.assertFalse(self.form.is_multi_step)

    def test_has_fields_is_false_without_fields(self):
        self.assertFalse(self.form.has_fields)

    def test_clean_rejects_missing_checkout(self):
        form = PaymentLinkCheckoutForm(
            organization_id=self.form.organization_id,
            context_id=self.form.context_id,
            name="Missing checkout",
        )

        with self.assertRaises(ValidationError) as raised:
            form.full_clean()

        self.assertIn("checkout", raised.exception.message_dict)

    def test_clean_rejects_invalid_status(self):
        self.form.status = "INVALID"

        with self.assertRaises(ValidationError) as raised:
            self.form.full_clean()

        self.assertIn("status", raised.exception.message_dict)

    def test_clean_rejects_invalid_layout(self):
        self.form.layout = "INVALID"

        with self.assertRaises(ValidationError) as raised:
            self.form.full_clean()

        self.assertIn("layout", raised.exception.message_dict)

    def test_clean_rejects_invalid_submission_mode(self):
        self.form.submission_mode = "INVALID"

        with self.assertRaises(ValidationError) as raised:
            self.form.full_clean()

        self.assertIn("submission_mode", raised.exception.message_dict)

    def test_clean_rejects_non_dictionary_settings(self):
        self.form.settings = ["invalid"]

        with self.assertRaises(ValidationError) as raised:
            self.form.full_clean()

        self.assertIn("settings", raised.exception.message_dict)

    def test_clean_rejects_non_dictionary_metadata(self):
        self.form.metadata = ["invalid"]

        with self.assertRaises(ValidationError) as raised:
            self.form.full_clean()

        self.assertIn("metadata", raised.exception.message_dict)

    def test_clean_rejects_whitespace_around_name(self):
        self.form.name = " Checkout form "

        with self.assertRaises(ValidationError) as raised:
            self.form.full_clean()

        self.assertIn("name", raised.exception.message_dict)

    def test_clean_rejects_whitespace_around_submit_button_label(self):
        self.form.submit_button_label = " Continue "

        with self.assertRaises(ValidationError) as raised:
            self.form.full_clean()

        self.assertIn("submit_button_label", raised.exception.message_dict)

    def test_clean_rejects_whitespace_around_success_message(self):
        self.form.success_message = " Success "

        with self.assertRaises(ValidationError) as raised:
            self.form.full_clean()

        self.assertIn("success_message", raised.exception.message_dict)

    def test_clean_rejects_blank_name(self):
        self.form.name = "   "

        with self.assertRaises(ValidationError) as raised:
            self.form.full_clean()

        self.assertIn("name", raised.exception.message_dict)

    def test_clean_rejects_blank_submit_button_label(self):
        self.form.submit_button_label = "   "

        with self.assertRaises(ValidationError) as raised:
            self.form.full_clean()

        self.assertIn("submit_button_label", raised.exception.message_dict)

    def test_clean_accepts_valid_settings_and_metadata(self):
        self.form.settings = {
            "theme": "minimal",
            "show_description": True,
        }
        self.form.metadata = {
            "source": "checkout",
            "version": 2,
        }

        self.form.full_clean()

    def test_database_constraint_rejects_empty_name(self):
        form = PaymentLinkCheckoutFormFactory.build(
            checkout=self.checkout,
            name="",
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                form.save(force_insert=True)

    def test_database_constraint_rejects_empty_submit_button_label(self):
        form = PaymentLinkCheckoutFormFactory.build(
            checkout=self.checkout,
            submit_button_label="",
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                form.save(force_insert=True)

    def test_form_settings_contains_public_configuration(self):
        settings = self.form.get_form_settings()

        self.assertEqual(settings["id"], str(self.form.pk))
        self.assertEqual(settings["name"], self.form.name)
        self.assertEqual(settings["description"], self.form.description)
        self.assertEqual(settings["status"], self.form.status)
        self.assertEqual(settings["enabled"], self.form.is_enabled)
        self.assertEqual(settings["required"], self.form.is_required)
        self.assertEqual(settings["layout"], self.form.layout)
        self.assertEqual(
            settings["submission_mode"],
            self.form.submission_mode,
        )
        self.assertEqual(
            settings["submit_button_label"],
            self.form.submit_button_label,
        )
        self.assertEqual(settings["success_message"], self.form.success_message)
        self.assertEqual(
            settings["show_progress_indicator"],
            self.form.show_progress_indicator,
        )
        self.assertEqual(
            settings["allow_customer_to_edit"],
            self.form.allow_customer_to_edit,
        )
        self.assertEqual(settings["validate_on_blur"], self.form.validate_on_blur)
        self.assertEqual(
            settings["validate_on_submit"],
            self.form.validate_on_submit,
        )
        self.assertEqual(settings["settings"], self.form.settings)

    def test_form_settings_returns_a_copy_of_settings(self):
        settings = self.form.get_form_settings()
        settings["settings"]["new_key"] = "new_value"

        self.assertNotIn("new_key", self.form.settings)

    def test_can_accept_submissions_returns_false_when_form_is_inactive(self):
        form = PaymentLinkCheckoutFormFactory(disabled=True)

        self.assertFalse(form.can_accept_submissions())

    def test_can_accept_submissions_returns_checkout_availability(self):
        with patch.object(
            self.checkout.__class__,
            "is_available",
            return_value=True,
        ):
            self.assertTrue(self.form.can_accept_submissions())

        with patch.object(
            self.checkout.__class__,
            "is_available",
            return_value=False,
        ):
            self.assertFalse(self.form.can_accept_submissions())

    def test_can_accept_submissions_does_not_check_checkout_when_inactive(self):
        inactive_form = PaymentLinkCheckoutFormFactory(inactive=True)

        with patch.object(
            inactive_form.checkout.__class__,
            "is_available",
        ) as availability_check:
            self.assertFalse(inactive_form.can_accept_submissions())

        availability_check.assert_not_called()

    def test_form_can_be_created_with_two_column_layout(self):
        form = PaymentLinkCheckoutFormFactory(two_column=True)

        self.assertEqual(form.layout, PaymentLinkCheckoutForm.Layout.TWO_COLUMN)

    def test_form_can_be_created_with_multi_step_submission(self):
        form = PaymentLinkCheckoutFormFactory(multi_step=True)

        self.assertEqual(
            form.submission_mode,
            PaymentLinkCheckoutForm.SubmissionMode.MULTI_STEP,
        )

    def test_form_can_be_created_as_required(self):
        form = PaymentLinkCheckoutFormFactory(required=True)

        self.assertTrue(form.is_required)

    def test_form_can_be_created_with_custom_settings_and_metadata(self):
        form = PaymentLinkCheckoutFormFactory(
            with_settings=True,
            with_metadata=True,
        )

        self.assertEqual(form.settings["theme"], "default")
        self.assertTrue(form.settings["show_description"])
        self.assertEqual(form.metadata["source"], "factory")
        self.assertEqual(form.metadata["version"], 1)