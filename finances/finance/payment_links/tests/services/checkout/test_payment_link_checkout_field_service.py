from decimal import Decimal
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.test import TestCase

from core.finance.payment_links.models.checkout.payment_link_checkout_field import (
    PaymentLinkCheckoutField,
)
from core.finance.payment_links.services.checkout.payment_link_checkout_field_service import (
    PaymentLinkCheckoutFieldService,
)
from core.finance.payment_links.tests.factories.payment_link_checkout_field_factory import (
    PaymentLinkCheckoutFieldFactory,
    PaymentLinkCheckoutFormFactory,
)


class PaymentLinkCheckoutFieldServiceTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.field = PaymentLinkCheckoutFieldFactory()
        cls.form = cls.field.form
        cls.organization_id = cls.field.organization_id
        cls.context_id = cls.field.context_id

    def setUp(self):
        self.field = PaymentLinkCheckoutFieldFactory()
        self.form = self.field.form
        self.organization_id = self.field.organization_id
        self.context_id = self.field.context_id

    def create_field(self, **attributes):
        defaults = {
            "form": self.form,
            "name": "Customer name",
            "label": "Customer name",
            "field_key": "customer-name",
        }
        defaults.update(attributes)
        return PaymentLinkCheckoutFieldService.create_field(**defaults)

    def test_create_field_creates_valid_field(self):
        field = self.create_field(
            name="Customer email",
            label="Email address",
            field_key="customer-email",
            field_type=PaymentLinkCheckoutField.FieldType.EMAIL,
            is_required=True,
        )

        self.assertIsNotNone(field.pk)
        self.assertEqual(field.form, self.form)
        self.assertEqual(field.organization_id, self.form.organization_id)
        self.assertEqual(field.context_id, self.form.context_id)
        self.assertEqual(field.name, "Customer email")
        self.assertEqual(field.field_type, PaymentLinkCheckoutField.FieldType.EMAIL)
        self.assertTrue(field.is_required)

    def test_create_field_derives_tenant_scope_from_form(self):
        field = self.create_field(
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(field.organization_id, self.form.organization_id)
        self.assertEqual(field.context_id, self.form.context_id)

    def test_create_field_rejects_organization_scope_mismatch(self):
        with self.assertRaises(ValidationError) as raised:
            self.create_field(organization_id="00000000-0000-0000-0000-000000000001")

        self.assertIn("organization_id", raised.exception.message_dict)

    def test_create_field_rejects_context_scope_mismatch(self):
        with self.assertRaises(ValidationError) as raised:
            self.create_field(context_id="00000000-0000-0000-0000-000000000001")

        self.assertIn("context_id", raised.exception.message_dict)

    def test_create_field_requires_saved_form(self):
        with self.assertRaises(ValidationError) as raised:
            PaymentLinkCheckoutFieldService.create_field(
                form=None,
                name="Customer name",
                label="Customer name",
                field_key="customer-name",
            )

        self.assertIn("form", raised.exception.message_dict)

    def test_create_field_validates_model_configuration(self):
        with self.assertRaises(ValidationError) as raised:
            self.create_field(
                name="Invalid selection",
                label="Invalid selection",
                field_key="invalid-selection",
                field_type=PaymentLinkCheckoutField.FieldType.SELECT,
                options=[],
            )

        self.assertIn("options", raised.exception.message_dict)

    def test_create_field_rejects_duplicate_field_key_for_same_form(self):
        with self.assertRaises(ValidationError):
            self.create_field(
                name="Duplicate key",
                label="Duplicate key",
                field_key=self.field.field_key,
            )

    def test_create_field_allows_same_key_on_another_form(self):
        other_form = PaymentLinkCheckoutFormFactory()

        field = PaymentLinkCheckoutFieldService.create_field(
            form=other_form,
            name="Customer name",
            label="Customer name",
            field_key=self.field.field_key,
        )

        self.assertEqual(field.field_key, self.field.field_key)
        self.assertEqual(field.form, other_form)

    def test_get_by_id_returns_field(self):
        result = PaymentLinkCheckoutFieldService.get_by_id(self.field.pk)

        self.assertEqual(result, self.field)

    def test_get_by_id_returns_none_for_wrong_organization(self):
        result = PaymentLinkCheckoutFieldService.get_by_id(
            self.field.pk,
            organization_id="00000000-0000-0000-0000-000000000001",
        )

        self.assertIsNone(result)

    def test_get_by_id_returns_none_for_wrong_context(self):
        result = PaymentLinkCheckoutFieldService.get_by_id(
            self.field.pk,
            context_id="00000000-0000-0000-0000-000000000001",
        )

        self.assertIsNone(result)

    def test_get_by_form_returns_only_form_fields(self):
        other_form = PaymentLinkCheckoutFormFactory()
        other_field = PaymentLinkCheckoutFieldFactory(form=other_form)

        result = PaymentLinkCheckoutFieldService.get_by_form(
            self.form.pk,
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertIn(self.field, result)
        self.assertNotIn(other_field, result)

    def test_get_by_checkout_returns_fields_for_checkout(self):
        result = PaymentLinkCheckoutFieldService.get_by_checkout(
            self.form.checkout_id,
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertIn(self.field, result)

    def test_get_by_payment_link_returns_fields_for_payment_link(self):
        result = PaymentLinkCheckoutFieldService.get_by_payment_link(
            self.form.checkout.payment_link_id,
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertIn(self.field, result)

    def test_get_by_field_key_returns_matching_field(self):
        result = PaymentLinkCheckoutFieldService.get_by_field_key(
            self.form.pk,
            self.field.field_key,
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(result, self.field)

    def test_get_by_field_key_returns_none_for_unknown_key(self):
        result = PaymentLinkCheckoutFieldService.get_by_field_key(
            self.form.pk,
            "unknown-field",
        )

        self.assertIsNone(result)

    def test_get_all_applies_organization_and_context_scope(self):
        result = PaymentLinkCheckoutFieldService.get_all(
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertIn(self.field, result)

    def test_filter_fields_delegates_to_selector(self):
        result = PaymentLinkCheckoutFieldService.filter_fields(
            organization_id=self.organization_id,
            context_id=self.context_id,
            form_id=self.form.pk,
            is_required=False,
        )

        self.assertIn(self.field, result)

    def test_update_field_updates_allowed_attributes(self):
        updated = PaymentLinkCheckoutFieldService.update_field(
            self.field.pk,
            organization_id=self.organization_id,
            context_id=self.context_id,
            label="Updated label",
            placeholder="Enter your name",
            is_required=True,
        )

        self.assertEqual(updated.label, "Updated label")
        self.assertEqual(updated.placeholder, "Enter your name")
        self.assertTrue(updated.is_required)

        self.field.refresh_from_db()
        self.assertEqual(self.field.label, "Updated label")
        self.assertTrue(self.field.is_required)

    def test_update_field_rejects_empty_changes(self):
        with self.assertRaises(ValidationError) as raised:
            PaymentLinkCheckoutFieldService.update_field(self.field.pk)

        self.assertIn("field", raised.exception.message_dict)

    def test_update_field_rejects_protected_attributes(self):
        with self.assertRaises(ValidationError) as raised:
            PaymentLinkCheckoutFieldService.update_field(
                self.field.pk,
                organization_id=self.organization_id,
                organization_id="00000000-0000-0000-0000-000000000001",
            )

        self.assertIn("field", raised.exception.message_dict)

    def test_update_field_rejects_form_changes(self):
        other_form = PaymentLinkCheckoutFormFactory()

        with self.assertRaises(ValidationError) as raised:
            PaymentLinkCheckoutFieldService.update_field(
                self.field.pk,
                form=other_form,
            )

        self.assertIn("field", raised.exception.message_dict)

    def test_update_field_rejects_unknown_attribute(self):
        with self.assertRaises(ValidationError) as raised:
            PaymentLinkCheckoutFieldService.update_field(
                self.field.pk,
                unknown_attribute="value",
            )

        self.assertIn("unknown_attribute", raised.exception.message_dict)

    def test_update_field_rejects_invalid_model_configuration(self):
        with self.assertRaises(ValidationError) as raised:
            PaymentLinkCheckoutFieldService.update_field(
                self.field.pk,
                min_length=20,
                max_length=5,
            )

        self.assertIn("max_length", raised.exception.message_dict)

    def test_update_field_rejects_wrong_organization_scope(self):
        with self.assertRaises(PaymentLinkCheckoutField.DoesNotExist):
            PaymentLinkCheckoutFieldService.update_field(
                self.field.pk,
                organization_id="00000000-0000-0000-0000-000000000001",
                label="Unauthorized update",
            )

    def test_update_field_rejects_wrong_context_scope(self):
        with self.assertRaises(PaymentLinkCheckoutField.DoesNotExist):
            PaymentLinkCheckoutFieldService.update_field(
                self.field.pk,
                context_id="00000000-0000-0000-0000-000000000001",
                label="Unauthorized update",
            )

    def test_set_status_changes_status(self):
        updated = PaymentLinkCheckoutFieldService.set_status(
            self.field.pk,
            PaymentLinkCheckoutField.Status.INACTIVE,
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(updated.status, PaymentLinkCheckoutField.Status.INACTIVE)

    def test_set_status_returns_unchanged_field_without_saving(self):
        with patch.object(
            PaymentLinkCheckoutField,
            "save",
            autospec=True,
        ) as save:
            result = PaymentLinkCheckoutFieldService.set_status(
                self.field.pk,
                PaymentLinkCheckoutField.Status.ACTIVE,
                organization_id=self.organization_id,
                context_id=self.context_id,
            )

        self.assertEqual(result.pk, self.field.pk)
        save.assert_not_called()

    def test_set_status_rejects_invalid_status(self):
        with self.assertRaises(ValidationError) as raised:
            PaymentLinkCheckoutFieldService.set_status(
                self.field.pk,
                "INVALID",
            )

        self.assertIn("status", raised.exception.message_dict)

    def test_activate_field_activates_field(self):
        self.field.status = PaymentLinkCheckoutField.Status.INACTIVE
        self.field.save()

        updated = PaymentLinkCheckoutFieldService.activate_field(self.field.pk)

        self.assertEqual(updated.status, PaymentLinkCheckoutField.Status.ACTIVE)

    def test_deactivate_field_deactivates_field(self):
        updated = PaymentLinkCheckoutFieldService.deactivate_field(self.field.pk)

        self.assertEqual(updated.status, PaymentLinkCheckoutField.Status.INACTIVE)

    def test_archive_field_archives_field(self):
        updated = PaymentLinkCheckoutFieldService.archive_field(self.field.pk)

        self.assertEqual(updated.status, PaymentLinkCheckoutField.Status.ARCHIVED)

    def test_delete_field_deletes_field(self):
        field_id = self.field.pk

        PaymentLinkCheckoutFieldService.delete_field(
            field_id,
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertFalse(
            PaymentLinkCheckoutField.objects.filter(pk=field_id).exists()
        )

    def test_delete_field_rejects_wrong_tenant_scope(self):
        with self.assertRaises(PaymentLinkCheckoutField.DoesNotExist):
            PaymentLinkCheckoutFieldService.delete_field(
                self.field.pk,
                organization_id="00000000-0000-0000-0000-000000000001",
            )

        self.assertTrue(
            PaymentLinkCheckoutField.objects.filter(pk=self.field.pk).exists()
        )

    def test_set_visibility_updates_visibility(self):
        updated = PaymentLinkCheckoutFieldService.set_visibility(
            self.field.pk,
            False,
        )

        self.assertFalse(updated.is_visible)

    def test_set_visibility_rejects_non_boolean(self):
        with self.assertRaises(ValidationError) as raised:
            PaymentLinkCheckoutFieldService.set_visibility(
                self.field.pk,
                "false",
            )

        self.assertIn("is_visible", raised.exception.message_dict)

    def test_set_required_updates_required_state(self):
        updated = PaymentLinkCheckoutFieldService.set_required(
            self.field.pk,
            True,
        )

        self.assertTrue(updated.is_required)

    def test_set_required_rejects_non_boolean(self):
        with self.assertRaises(ValidationError) as raised:
            PaymentLinkCheckoutFieldService.set_required(
                self.field.pk,
                1,
            )

        self.assertIn("is_required", raised.exception.message_dict)

    def test_set_customer_editable_updates_state(self):
        updated = PaymentLinkCheckoutFieldService.set_customer_editable(
            self.field.pk,
            False,
        )

        self.assertFalse(updated.is_customer_editable)

    def test_set_customer_editable_rejects_non_boolean(self):
        with self.assertRaises(ValidationError) as raised:
            PaymentLinkCheckoutFieldService.set_customer_editable(
                self.field.pk,
                "yes",
            )

        self.assertIn("is_customer_editable", raised.exception.message_dict)

    def test_set_customer_editable_cannot_enable_read_only_field(self):
        self.field.is_read_only = True
        self.field.is_customer_editable = False
        self.field.save()

        with self.assertRaises(ValidationError):
            PaymentLinkCheckoutFieldService.set_customer_editable(
                self.field.pk,
                True,
            )

    def test_change_field_type_to_selection_requires_options(self):
        with self.assertRaises(ValidationError) as raised:
            PaymentLinkCheckoutFieldService.change_field_type(
                self.field.pk,
                PaymentLinkCheckoutField.FieldType.SELECT,
            )

        self.assertIn("options", raised.exception.message_dict)

    def test_change_field_type_to_selection_saves_options(self):
        options = [
            {"value": "individual", "label": "Individual"},
            {"value": "business", "label": "Business"},
        ]

        updated = PaymentLinkCheckoutFieldService.change_field_type(
            self.field.pk,
            PaymentLinkCheckoutField.FieldType.SELECT,
            options=options,
        )

        self.assertEqual(updated.field_type, PaymentLinkCheckoutField.FieldType.SELECT)
        self.assertEqual(updated.options, options)

    def test_change_field_type_to_file_sets_file_configuration(self):
        updated = PaymentLinkCheckoutFieldService.change_field_type(
            self.field.pk,
            PaymentLinkCheckoutField.FieldType.FILE,
            allowed_extensions=["pdf", "png"],
            max_file_size_mb=5,
        )

        self.assertEqual(updated.field_type, PaymentLinkCheckoutField.FieldType.FILE)
        self.assertEqual(updated.allowed_extensions, ["pdf", "png"])
        self.assertEqual(updated.max_file_size_mb, 5)

    def test_change_field_type_to_non_file_clears_file_configuration(self):
        file_field = PaymentLinkCheckoutFieldFactory(
            form=self.form,
            field_type=PaymentLinkCheckoutField.FieldType.FILE,
            allowed_extensions=["pdf"],
            max_file_size_mb=10,
        )

        updated = PaymentLinkCheckoutFieldService.change_field_type(
            file_field.pk,
            PaymentLinkCheckoutField.FieldType.TEXT,
        )

        self.assertEqual(updated.field_type, PaymentLinkCheckoutField.FieldType.TEXT)
        self.assertEqual(updated.allowed_extensions, [])
        self.assertIsNone(updated.max_file_size_mb)

    def test_change_field_type_to_non_selection_clears_options(self):
        selection_field = PaymentLinkCheckoutFieldFactory(
            form=self.form,
            field_type=PaymentLinkCheckoutField.FieldType.SELECT,
            options=[{"value": "one", "label": "One"}],
        )

        updated = PaymentLinkCheckoutFieldService.change_field_type(
            selection_field.pk,
            PaymentLinkCheckoutField.FieldType.TEXT,
        )

        self.assertEqual(updated.options, [])

    def test_change_field_type_rejects_invalid_type(self):
        with self.assertRaises(ValidationError) as raised:
            PaymentLinkCheckoutFieldService.change_field_type(
                self.field.pk,
                "INVALID",
            )

        self.assertIn("field_type", raised.exception.message_dict)

    def test_change_field_type_rejects_invalid_selection_options(self):
        with self.assertRaises(ValidationError) as raised:
            PaymentLinkCheckoutFieldService.change_field_type(
                self.field.pk,
                PaymentLinkCheckoutField.FieldType.SELECT,
                options=[{"value": "", "label": "Invalid"}],
            )

        self.assertIn("options", raised.exception.message_dict)

    def test_reorder_fields_updates_positions(self):
        second = PaymentLinkCheckoutFieldFactory(form=self.form, position=1)
        third = PaymentLinkCheckoutFieldFactory(form=self.form, position=2)

        result = PaymentLinkCheckoutFieldService.reorder_fields(
            self.form.pk,
            {
                self.field.pk: 5,
                second.pk: 3,
                third.pk: 1,
            },
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(
            {field.pk: field.position for field in result},
            {
                self.field.pk: 5,
                second.pk: 3,
                third.pk: 1,
            },
        )
        self.assertEqual(
            [field.position for field in result],
            [1, 3, 5],
        )

    def test_reorder_fields_returns_empty_list_for_empty_mapping(self):
        result = PaymentLinkCheckoutFieldService.reorder_fields(
            self.form.pk,
            {},
        )

        self.assertEqual(result, [])

    def test_reorder_fields_rejects_non_mapping(self):
        with self.assertRaises(ValidationError):
            PaymentLinkCheckoutFieldService.reorder_fields(
                self.form.pk,
                [("field", 1)],
            )

    def test_reorder_fields_rejects_negative_position(self):
        with self.assertRaises(ValidationError) as raised:
            PaymentLinkCheckoutFieldService.reorder_fields(
                self.form.pk,
                {self.field.pk: -1},
            )

        self.assertIn("field_positions", raised.exception.message_dict)

    def test_reorder_fields_rejects_boolean_position(self):
        with self.assertRaises(ValidationError):
            PaymentLinkCheckoutFieldService.reorder_fields(
                self.form.pk,
                {self.field.pk: True},
            )

    def test_reorder_fields_rejects_field_from_another_form(self):
        other_form = PaymentLinkCheckoutFormFactory()
        other_field = PaymentLinkCheckoutFieldFactory(form=other_form)

        with self.assertRaises(ValidationError):
            PaymentLinkCheckoutFieldService.reorder_fields(
                self.form.pk,
                {other_field.pk: 3},
            )

    def test_reorder_fields_rejects_field_outside_tenant_scope(self):
        with self.assertRaises(ValidationError):
            PaymentLinkCheckoutFieldService.reorder_fields(
                self.form.pk,
                {self.field.pk: 3},
                organization_id="00000000-0000-0000-0000-000000000001",
            )

    def test_move_field_changes_position(self):
        updated = PaymentLinkCheckoutFieldService.move_field(
            self.field.pk,
            7,
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(updated.position, 7)

    def test_move_field_returns_field_when_position_is_unchanged(self):
        with patch.object(
            PaymentLinkCheckoutField,
            "save",
            autospec=True,
        ) as save:
            result = PaymentLinkCheckoutFieldService.move_field(
                self.field.pk,
                self.field.position,
            )

        self.assertEqual(result.pk, self.field.pk)
        save.assert_not_called()

    def test_move_field_rejects_negative_position(self):
        with self.assertRaises(ValidationError) as raised:
            PaymentLinkCheckoutFieldService.move_field(
                self.field.pk,
                -1,
            )

        self.assertIn("position", raised.exception.message_dict)

    def test_move_field_rejects_boolean_position(self):
        with self.assertRaises(ValidationError):
            PaymentLinkCheckoutFieldService.move_field(
                self.field.pk,
                True,
            )

    def test_append_field_assigns_first_position_when_form_is_empty(self):
        empty_form = PaymentLinkCheckoutFormFactory()

        field = PaymentLinkCheckoutFieldService.append_field(
            form=empty_form,
            name="First field",
            label="First field",
            field_key="first-field",
        )

        self.assertEqual(field.position, 0)

    def test_append_field_assigns_next_position(self):
        self.field.position = 4
        self.field.save()

        appended = PaymentLinkCheckoutFieldService.append_field(
            form=self.form,
            name="Next field",
            label="Next field",
            field_key="next-field",
        )

        self.assertEqual(appended.position, 5)

    def test_append_field_preserves_explicit_position(self):
        appended = PaymentLinkCheckoutFieldService.append_field(
            form=self.form,
            name="Positioned field",
            label="Positioned field",
            field_key="positioned-field",
            position=12,
        )

        self.assertEqual(appended.position, 12)

    def test_append_field_rejects_wrong_organization_scope(self):
        with self.assertRaises(ValidationError):
            PaymentLinkCheckoutFieldService.append_field(
                form=self.form,
                name="Unauthorized field",
                label="Unauthorized field",
                field_key="unauthorized-field",
                organization_id="00000000-0000-0000-0000-000000000001",
            )

    def test_bulk_set_status_updates_multiple_fields(self):
        second = PaymentLinkCheckoutFieldFactory(form=self.form)

        result = PaymentLinkCheckoutFieldService.bulk_set_status(
            [self.field.pk, second.pk],
            PaymentLinkCheckoutField.Status.INACTIVE,
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(len(result), 2)
        self.assertTrue(
            all(
                field.status == PaymentLinkCheckoutField.Status.INACTIVE
                for field in result
            )
        )

    def test_bulk_set_status_returns_empty_for_empty_ids(self):
        result = PaymentLinkCheckoutFieldService.bulk_set_status(
            [],
            PaymentLinkCheckoutField.Status.INACTIVE,
            organization_id=self.organization_id,
        )

        self.assertEqual(result, [])

    def test_bulk_set_status_rejects_invalid_status(self):
        with self.assertRaises(ValidationError) as raised:
            PaymentLinkCheckoutFieldService.bulk_set_status(
                [self.field.pk],
                "INVALID",
                organization_id=self.organization_id,
            )

        self.assertIn("status", raised.exception.message_dict)

    def test_bulk_set_status_rejects_duplicate_ids(self):
        with self.assertRaises(ValidationError) as raised:
            PaymentLinkCheckoutFieldService.bulk_set_status(
                [self.field.pk, self.field.pk],
                PaymentLinkCheckoutField.Status.INACTIVE,
                organization_id=self.organization_id,
            )

        self.assertIn("field_ids", raised.exception.message_dict)

    def test_bulk_set_status_rejects_non_iterable_ids(self):
        with self.assertRaises(ValidationError) as raised:
            PaymentLinkCheckoutFieldService.bulk_set_status(
                123,
                PaymentLinkCheckoutField.Status.INACTIVE,
                organization_id=self.organization_id,
            )

        self.assertIn("field_ids", raised.exception.message_dict)

    def test_bulk_set_status_accepts_single_string_id(self):
        result = PaymentLinkCheckoutFieldService.bulk_set_status(
            str(self.field.pk),
            PaymentLinkCheckoutField.Status.INACTIVE,
            organization_id=self.organization_id,
        )

        self.assertEqual(len(result), 1)
        self.assertEqual(
            result[0].status,
            PaymentLinkCheckoutField.Status.INACTIVE,
        )

    def test_bulk_set_status_rejects_field_from_another_organization(self):
        with self.assertRaises(ValidationError):
            PaymentLinkCheckoutFieldService.bulk_set_status(
                [self.field.pk],
                PaymentLinkCheckoutField.Status.INACTIVE,
                organization_id="00000000-0000-0000-0000-000000000001",
            )

    def test_get_active_fields_for_form_returns_active_fields(self):
        inactive = PaymentLinkCheckoutFieldFactory(
            form=self.form,
            status=PaymentLinkCheckoutField.Status.INACTIVE,
        )

        result = PaymentLinkCheckoutFieldService.get_active_fields_for_form(
            self.form.pk,
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertIn(self.field, result)
        self.assertNotIn(inactive, result)

    def test_get_visible_fields_for_form_excludes_hidden_fields(self):
        hidden = PaymentLinkCheckoutFieldFactory(
            form=self.form,
            is_visible=False,
        )

        result = PaymentLinkCheckoutFieldService.get_visible_fields_for_form(
            self.form.pk,
        )

        self.assertIn(self.field, result)
        self.assertNotIn(hidden, result)

    def test_get_visible_fields_for_form_excludes_inactive_fields(self):
        inactive = PaymentLinkCheckoutFieldFactory(
            form=self.form,
            status=PaymentLinkCheckoutField.Status.INACTIVE,
        )

        result = PaymentLinkCheckoutFieldService.get_visible_fields_for_form(
            self.form.pk,
        )

        self.assertNotIn(inactive, result)

    def test_get_required_fields_for_form_returns_required_active_fields(self):
        required = PaymentLinkCheckoutFieldFactory(
            form=self.form,
            is_required=True,
        )
        inactive_required = PaymentLinkCheckoutFieldFactory(
            form=self.form,
            is_required=True,
            status=PaymentLinkCheckoutField.Status.INACTIVE,
        )

        result = PaymentLinkCheckoutFieldService.get_required_fields_for_form(
            self.form.pk,
        )

        self.assertIn(required, result)
        self.assertNotIn(inactive_required, result)
        self.assertNotIn(self.field, result)

    def test_get_customer_editable_fields_for_form_excludes_read_only(self):
        read_only = PaymentLinkCheckoutFieldFactory(
            form=self.form,
            is_read_only=True,
            is_customer_editable=False,
        )

        result = (
            PaymentLinkCheckoutFieldService
            .get_customer_editable_fields_for_form(self.form.pk)
        )

        self.assertIn(self.field, result)
        self.assertNotIn(read_only, result)

    def test_get_customer_editable_fields_for_form_excludes_inactive(self):
        inactive = PaymentLinkCheckoutFieldFactory(
            form=self.form,
            status=PaymentLinkCheckoutField.Status.INACTIVE,
        )

        result = (
            PaymentLinkCheckoutFieldService
            .get_customer_editable_fields_for_form(self.form.pk)
        )

        self.assertNotIn(inactive, result)

    def test_get_field_settings_returns_field_configuration(self):
        settings = PaymentLinkCheckoutFieldService.get_field_settings(
            self.field.pk,
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(settings["id"], str(self.field.pk))
        self.assertEqual(settings["name"], self.field.name)
        self.assertEqual(settings["key"], self.field.field_key)
        self.assertEqual(settings["label"], self.field.label)
        self.assertEqual(settings["type"], self.field.field_type)
        self.assertIn("validation", settings)
        self.assertIn("conditional_rules", settings)

    def test_get_field_settings_returns_none_for_unknown_field(self):
        settings = PaymentLinkCheckoutFieldService.get_field_settings(
            "00000000-0000-0000-0000-000000000001",
        )

        self.assertIsNone(settings)

    def test_get_form_field_settings_returns_active_fields_by_default(self):
        inactive = PaymentLinkCheckoutFieldFactory(
            form=self.form,
            status=PaymentLinkCheckoutField.Status.INACTIVE,
        )

        settings = PaymentLinkCheckoutFieldService.get_form_field_settings(
            self.form.pk,
        )

        returned_ids = {item["id"] for item in settings}
        self.assertIn(str(self.field.pk), returned_ids)
        self.assertNotIn(str(inactive.pk), returned_ids)

    def test_get_form_field_settings_can_include_inactive_fields(self):
        inactive = PaymentLinkCheckoutFieldFactory(
            form=self.form,
            status=PaymentLinkCheckoutField.Status.INACTIVE,
        )

        settings = PaymentLinkCheckoutFieldService.get_form_field_settings(
            self.form.pk,
            active_only=False,
        )

        returned_ids = {item["id"] for item in settings}
        self.assertIn(str(self.field.pk), returned_ids)
        self.assertIn(str(inactive.pk), returned_ids)

    def test_get_form_field_settings_can_limit_to_visible_fields(self):
        hidden = PaymentLinkCheckoutFieldFactory(
            form=self.form,
            is_visible=False,
        )

        settings = PaymentLinkCheckoutFieldService.get_form_field_settings(
            self.form.pk,
            visible_only=True,
        )

        returned_ids = {item["id"] for item in settings}
        self.assertIn(str(self.field.pk), returned_ids)
        self.assertNotIn(str(hidden.pk), returned_ids)

    def test_get_form_field_settings_can_include_hidden_and_inactive(self):
        hidden_inactive = PaymentLinkCheckoutFieldFactory(
            form=self.form,
            is_visible=False,
            status=PaymentLinkCheckoutField.Status.INACTIVE,
        )

        settings = PaymentLinkCheckoutFieldService.get_form_field_settings(
            self.form.pk,
            visible_only=False,
            active_only=False,
        )

        returned_ids = {item["id"] for item in settings}
        self.assertIn(str(hidden_inactive.pk), returned_ids)

    def test_get_queryset_for_export_delegates_to_selector(self):
        result = PaymentLinkCheckoutFieldService.get_queryset_for_export(
            organization_id=self.organization_id,
            context_id=self.context_id,
            form_id=self.form.pk,
        )

        self.assertIn(self.field, result)

    def test_get_queryset_for_export_requires_organization(self):
        with self.assertRaises(ValueError):
            PaymentLinkCheckoutFieldService.get_queryset_for_export(
                organization_id=None,
            )

    def test_get_activity_summary_returns_expected_counts(self):
        PaymentLinkCheckoutFieldFactory(
            form=self.form,
            status=PaymentLinkCheckoutField.Status.INACTIVE,
            is_required=True,
        )
        PaymentLinkCheckoutFieldFactory(
            form=self.form,
            field_type=PaymentLinkCheckoutField.FieldType.FILE,
            allowed_extensions=["pdf"],
        )
        PaymentLinkCheckoutFieldFactory(
            form=self.form,
            field_type=PaymentLinkCheckoutField.FieldType.SELECT,
            options=[{"value": "one", "label": "One"}],
        )

        summary = PaymentLinkCheckoutFieldService.get_activity_summary(
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        self.assertGreaterEqual(summary["total"], 4)
        self.assertGreaterEqual(summary["active"], 3)
        self.assertGreaterEqual(summary["inactive"], 1)
        self.assertGreaterEqual(summary["required"], 1)
        self.assertGreaterEqual(summary["file_fields"], 1)
        self.assertGreaterEqual(summary["selection_fields"], 1)
        self.assertGreaterEqual(summary["unique_forms"], 1)

    def test_get_activity_summary_requires_organization(self):
        with self.assertRaises(ValueError):
            PaymentLinkCheckoutFieldService.get_activity_summary(
                organization_id=None,
            )

    def test_create_field_accepts_selection_configuration(self):
        field = self.create_field(
            name="Account type",
            label="Account type",
            field_key="account-type",
            field_type=PaymentLinkCheckoutField.FieldType.SELECT,
            options=[
                {"value": "personal", "label": "Personal"},
                {"value": "business", "label": "Business"},
            ],
            is_required=True,
        )

        self.assertTrue(field.is_selection_field)
        self.assertEqual(len(field.get_options()), 2)

    def test_create_field_accepts_file_configuration(self):
        field = self.create_field(
            name="Supporting document",
            label="Supporting document",
            field_key="supporting-document",
            field_type=PaymentLinkCheckoutField.FieldType.FILE,
            allowed_extensions=["pdf", "png"],
            max_file_size_mb=10,
        )

        self.assertTrue(field.supports_file_upload)
        self.assertEqual(
            field.get_file_settings(),
            {
                "allowed_extensions": ["pdf", "png"],
                "max_file_size_mb": 10,
            },
        )

    def test_update_field_can_update_validation_configuration(self):
        updated = PaymentLinkCheckoutFieldService.update_field(
            self.field.pk,
            min_length=2,
            max_length=80,
            minimum_value=Decimal("1.0000"),
            maximum_value=Decimal("100.0000"),
            validation_rules={"pattern": "^[A-Za-z]+$"},
        )

        self.assertEqual(updated.min_length, 2)
        self.assertEqual(updated.max_length, 80)
        self.assertEqual(updated.minimum_value, Decimal("1.0000"))
        self.assertEqual(updated.maximum_value, Decimal("100.0000"))
        self.assertEqual(
            updated.validation_rules,
            {"pattern": "^[A-Za-z]+$"},
        )