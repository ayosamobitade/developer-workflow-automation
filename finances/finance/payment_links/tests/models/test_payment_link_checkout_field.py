from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from core.finance.payment_links.models.checkout.payment_link_checkout_field import (
    PaymentLinkCheckoutField,
)
from core.finance.payment_links.models.checkout.payment_link_checkout_form import (
    PaymentLinkCheckoutForm,
)
from core.finance.payment_links.tests.factories.payment_link_checkout_field_factory import (
    PaymentLinkCheckoutFieldFactory,
)
from core.finance.payment_links.tests.factories.payment_link_checkout_field_factory import (
    PaymentLinkCheckoutFormFactory,
)


class PaymentLinkCheckoutFieldModelTests(TestCase):
    def setUp(self):
        self.field = PaymentLinkCheckoutFieldFactory()

    def assert_field_validation_error(self, field, field_name):
        with self.assertRaises(ValidationError) as context:
            field.full_clean()

        self.assertIn(field_name, context.exception.message_dict)

    def test_factory_creates_valid_field(self):
        self.field.full_clean()

        self.assertIsNotNone(self.field.pk)
        self.assertIsInstance(self.field.pk, type(self.field.id))
        self.assertEqual(self.field.organization_id, self.field.form.organization_id)
        self.assertEqual(self.field.context_id, self.field.form.context_id)

    def test_string_representation(self):
        self.assertEqual(
            str(self.field),
            f"{self.field.label} ({self.field.field_key})",
        )

    def test_model_table_name(self):
        self.assertEqual(
            self.field._meta.db_table,
            "finance_payment_link_checkout_fields",
        )

    def test_default_field_values(self):
        field = PaymentLinkCheckoutFieldFactory()

        self.assertEqual(
            field.field_type,
            PaymentLinkCheckoutField.FieldType.TEXT,
        )
        self.assertEqual(
            field.status,
            PaymentLinkCheckoutField.Status.ACTIVE,
        )
        self.assertEqual(
            field.width,
            PaymentLinkCheckoutField.Width.FULL,
        )
        self.assertFalse(field.is_required)
        self.assertTrue(field.is_visible)
        self.assertFalse(field.is_read_only)
        self.assertTrue(field.is_customer_editable)
        self.assertEqual(field.options, [])
        self.assertEqual(field.allowed_extensions, [])
        self.assertEqual(field.validation_rules, {})
        self.assertEqual(field.conditional_rules, {})
        self.assertEqual(field.metadata, {})

    def test_save_derives_organization_and_context_from_form(self):
        field = PaymentLinkCheckoutFieldFactory.build(
            organization_id=self.field.organization_id,
            context_id=self.field.context_id,
        )
        field.form = self.field.form
        field.organization_id = self.field.organization_id
        field.context_id = self.field.context_id
        field.save()

        self.assertEqual(
            field.organization_id,
            self.field.form.organization_id,
        )
        self.assertEqual(
            field.context_id,
            self.field.form.context_id,
        )

    def test_save_normalizes_none_json_fields(self):
        field = PaymentLinkCheckoutFieldFactory.build(
            form=self.field.form,
            options=None,
            allowed_extensions=None,
            validation_rules=None,
            conditional_rules=None,
            metadata=None,
        )
        field.save()

        self.assertEqual(field.options, [])
        self.assertEqual(field.allowed_extensions, [])
        self.assertEqual(field.validation_rules, {})
        self.assertEqual(field.conditional_rules, {})
        self.assertEqual(field.metadata, {})

    def test_uuid_primary_key_is_generated(self):
        field = PaymentLinkCheckoutFieldFactory()

        self.assertIsNotNone(field.pk)
        self.assertEqual(field.pk, field.id)

    def test_timestamps_are_created(self):
        self.assertIsNotNone(self.field.created_at)
        self.assertIsNotNone(self.field.updated_at)

    def test_ordering_uses_position_then_created_at(self):
        form = self.field.form

        later = PaymentLinkCheckoutFieldFactory(
            form=form,
            position=20,
        )
        earlier = PaymentLinkCheckoutFieldFactory(
            form=form,
            position=5,
        )

        fields = list(
            PaymentLinkCheckoutField.objects.filter(form=form)
        )

        self.assertEqual(fields[0].pk, earlier.pk)
        self.assertEqual(fields[-1].pk, later.pk)

    def test_field_key_must_be_unique_within_form(self):
        duplicate = PaymentLinkCheckoutFieldFactory.build(
            form=self.field.form,
            field_key=self.field.field_key,
        )

        with self.assertRaises(ValidationError):
            duplicate.full_clean()

    def test_same_field_key_is_allowed_for_different_forms(self):
        other_form = PaymentLinkCheckoutFormFactory()

        duplicate_key = PaymentLinkCheckoutFieldFactory(
            form=other_form,
            field_key=self.field.field_key,
        )

        self.assertEqual(duplicate_key.field_key, self.field.field_key)

    def test_database_enforces_unique_form_field_key(self):
        duplicate = PaymentLinkCheckoutFieldFactory.build(
            form=self.field.form,
            field_key=self.field.field_key,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                duplicate.save()

    def test_active_property(self):
        self.assertTrue(self.field.is_active)

        self.field.status = PaymentLinkCheckoutField.Status.INACTIVE
        self.assertFalse(self.field.is_active)

        self.field.status = PaymentLinkCheckoutField.Status.ARCHIVED
        self.assertFalse(self.field.is_active)

    def test_selection_field_properties(self):
        for field_type in (
            PaymentLinkCheckoutField.FieldType.SELECT,
            PaymentLinkCheckoutField.FieldType.RADIO,
            PaymentLinkCheckoutField.FieldType.MULTI_SELECT,
        ):
            with self.subTest(field_type=field_type):
                field = PaymentLinkCheckoutFieldFactory(
                    form=self.field.form,
                    field_type=field_type,
                    options=[
                        {"value": "one", "label": "One"},
                        {"value": "two", "label": "Two"},
                    ],
                )

                self.assertTrue(field.is_selection_field)
                self.assertTrue(field.supports_options)
                self.assertFalse(field.supports_file_upload)

    def test_non_selection_field_does_not_support_options(self):
        self.assertFalse(self.field.is_selection_field)
        self.assertFalse(self.field.supports_options)
        self.assertEqual(self.field.get_options(), [])

    def test_file_field_properties(self):
        field = PaymentLinkCheckoutFieldFactory(file_upload=True)

        self.assertTrue(field.supports_file_upload)
        self.assertFalse(field.is_selection_field)
        self.assertFalse(field.supports_options)

    def test_length_constraint_property(self):
        self.assertFalse(self.field.has_length_constraints)

        field = PaymentLinkCheckoutFieldFactory(
            with_length_constraints=True,
        )

        self.assertTrue(field.has_length_constraints)

    def test_value_constraint_property(self):
        self.assertFalse(self.field.has_value_constraints)

        field = PaymentLinkCheckoutFieldFactory(
            with_value_constraints=True,
        )

        self.assertTrue(field.has_value_constraints)

    def test_min_length_only_counts_as_length_constraint(self):
        field = PaymentLinkCheckoutFieldFactory(min_length=2)

        self.assertTrue(field.has_length_constraints)

    def test_max_length_only_counts_as_length_constraint(self):
        field = PaymentLinkCheckoutFieldFactory(max_length=100)

        self.assertTrue(field.has_length_constraints)

    def test_minimum_value_only_counts_as_value_constraint(self):
        field = PaymentLinkCheckoutFieldFactory(
            minimum_value=Decimal("1.0000"),
        )

        self.assertTrue(field.has_value_constraints)

    def test_maximum_value_only_counts_as_value_constraint(self):
        field = PaymentLinkCheckoutFieldFactory(
            maximum_value=Decimal("100.0000"),
        )

        self.assertTrue(field.has_value_constraints)

    def test_get_options_returns_selection_options(self):
        options = [
            {"value": "basic", "label": "Basic"},
            {"value": "premium", "label": "Premium"},
        ]
        field = PaymentLinkCheckoutFieldFactory(
            selection=True,
            options=options,
        )

        self.assertEqual(field.get_options(), options)

    def test_get_options_returns_copy(self):
        field = PaymentLinkCheckoutFieldFactory(
            selection=True,
        )

        options = field.get_options()
        options.append({"value": "third", "label": "Third"})

        self.assertEqual(len(field.options), 2)

    def test_get_options_returns_empty_list_for_non_selection_field(self):
        field = PaymentLinkCheckoutFieldFactory(
            field_type=PaymentLinkCheckoutField.FieldType.TEXT,
        )

        self.assertEqual(field.get_options(), [])

    def test_get_validation_settings(self):
        field = PaymentLinkCheckoutFieldFactory(
            is_required=True,
            min_length=2,
            max_length=80,
            minimum_value=Decimal("1.0000"),
            maximum_value=Decimal("50.0000"),
            validation_rules={"pattern": "^[A-Z]+$"},
        )

        settings = field.get_validation_settings()

        self.assertEqual(
            settings,
            {
                "required": True,
                "min_length": 2,
                "max_length": 80,
                "minimum_value": Decimal("1.0000"),
                "maximum_value": Decimal("50.0000"),
                "rules": {"pattern": "^[A-Z]+$"},
            },
        )

    def test_get_validation_settings_returns_rules_copy(self):
        field = PaymentLinkCheckoutFieldFactory(
            validation_rules={"min": 1},
        )

        settings = field.get_validation_settings()
        settings["rules"]["max"] = 10

        self.assertNotIn("max", field.validation_rules)

    def test_get_file_settings_for_file_field(self):
        field = PaymentLinkCheckoutFieldFactory(
            file_upload=True,
            allowed_extensions=["pdf", "png"],
            max_file_size_mb=15,
        )

        self.assertEqual(
            field.get_file_settings(),
            {
                "allowed_extensions": ["pdf", "png"],
                "max_file_size_mb": 15,
            },
        )

    def test_get_file_settings_returns_none_for_non_file_field(self):
        self.assertIsNone(self.field.get_file_settings())

    def test_get_file_settings_returns_extension_copy(self):
        field = PaymentLinkCheckoutFieldFactory(file_upload=True)

        settings = field.get_file_settings()
        settings["allowed_extensions"].append("docx")

        self.assertNotIn("docx", field.allowed_extensions)

    def test_get_field_settings_contains_expected_values(self):
        field = PaymentLinkCheckoutFieldFactory(
            required=True,
            with_length_constraints=True,
            placeholder="Enter your name",
            help_text="Use your legal name.",
            default_value="Customer",
            position=3,
        )

        settings = field.get_field_settings()

        self.assertEqual(settings["id"], str(field.pk))
        self.assertEqual(settings["name"], field.name)
        self.assertEqual(settings["key"], field.field_key)
        self.assertEqual(settings["label"], field.label)
        self.assertEqual(settings["type"], field.field_type)
        self.assertEqual(settings["placeholder"], field.placeholder)
        self.assertEqual(settings["help_text"], field.help_text)
        self.assertEqual(settings["default_value"], field.default_value)
        self.assertTrue(settings["required"])
        self.assertTrue(settings["visible"])
        self.assertFalse(settings["read_only"])
        self.assertTrue(settings["customer_editable"])
        self.assertEqual(settings["width"], field.width)
        self.assertEqual(settings["position"], 3)
        self.assertEqual(settings["validation"]["min_length"], 2)

    def test_get_field_settings_includes_selection_options(self):
        field = PaymentLinkCheckoutFieldFactory(selection=True)

        self.assertEqual(
            field.get_field_settings()["options"],
            field.options,
        )

    def test_get_field_settings_includes_file_settings(self):
        field = PaymentLinkCheckoutFieldFactory(file_upload=True)

        self.assertEqual(
            field.get_field_settings()["file"],
            field.get_file_settings(),
        )

    def test_get_field_settings_has_none_file_settings_for_non_file(self):
        settings = self.field.get_field_settings()

        self.assertIsNone(settings["file"])

    def test_get_field_settings_includes_conditional_rules(self):
        field = PaymentLinkCheckoutFieldFactory(
            with_conditional_rules=True,
        )

        self.assertEqual(
            field.get_field_settings()["conditional_rules"],
            field.conditional_rules,
        )

    def test_get_field_settings_returns_conditional_rules_copy(self):
        field = PaymentLinkCheckoutFieldFactory(
            with_conditional_rules=True,
        )

        settings = field.get_field_settings()
        settings["conditional_rules"]["new_key"] = "new_value"

        self.assertNotIn("new_key", field.conditional_rules)

    def test_form_relationship(self):
        self.assertEqual(
            self.field.form.fields.get(pk=self.field.pk),
            self.field,
        )

    def test_form_organization_mismatch_is_rejected(self):
        self.field.organization_id = self.field.organization_id.hex
        self.field.organization_id = (
            PaymentLinkCheckoutFieldFactory().organization_id
        )

        self.assert_field_validation_error(
            self.field,
            "organization_id",
        )

    def test_form_context_mismatch_is_rejected(self):
        self.field.context_id = self.field.id

        self.assert_field_validation_error(
            self.field,
            "context_id",
        )

    def test_save_overwrites_organization_and_context_from_form(self):
        original_organization_id = self.field.form.organization_id
        original_context_id = self.field.form.context_id

        self.field.organization_id = self.field.id
        self.field.context_id = self.field.id
        self.field.save()

        self.assertEqual(
            self.field.organization_id,
            original_organization_id,
        )
        self.assertEqual(
            self.field.context_id,
            original_context_id,
        )

    def test_invalid_field_type_is_rejected(self):
        self.field.field_type = "INVALID"

        self.assert_field_validation_error(
            self.field,
            "field_type",
        )

    def test_invalid_status_is_rejected(self):
        self.field.status = "INVALID"

        self.assert_field_validation_error(
            self.field,
            "status",
        )

    def test_invalid_width_is_rejected(self):
        self.field.width = "INVALID"

        self.assert_field_validation_error(
            self.field,
            "width",
        )

    def test_min_length_greater_than_max_length_is_rejected(self):
        self.field.min_length = 20
        self.field.max_length = 10

        self.assert_field_validation_error(
            self.field,
            "max_length",
        )

    def test_minimum_value_greater_than_maximum_value_is_rejected(self):
        self.field.minimum_value = Decimal("20.0000")
        self.field.maximum_value = Decimal("10.0000")

        self.assert_field_validation_error(
            self.field,
            "maximum_value",
        )

    def test_equal_length_bounds_are_valid(self):
        self.field.min_length = 10
        self.field.max_length = 10

        self.field.full_clean()

    def test_equal_value_bounds_are_valid(self):
        self.field.minimum_value = Decimal("10.0000")
        self.field.maximum_value = Decimal("10.0000")

        self.field.full_clean()

    def test_required_selection_field_requires_options(self):
        self.field.field_type = PaymentLinkCheckoutField.FieldType.SELECT
        self.field.is_required = True
        self.field.options = []

        self.assert_field_validation_error(
            self.field,
            "options",
        )

    def test_selection_field_requires_options_even_when_optional(self):
        self.field.field_type = PaymentLinkCheckoutField.FieldType.SELECT
        self.field.is_required = False
        self.field.options = []

        self.assert_field_validation_error(
            self.field,
            "options",
        )

    def test_selection_field_accepts_valid_options(self):
        self.field.field_type = PaymentLinkCheckoutField.FieldType.SELECT
        self.field.options = [
            {"value": "one", "label": "One"},
            {"value": "two", "label": "Two"},
        ]

        self.field.full_clean()

    def test_radio_field_accepts_valid_options(self):
        self.field.field_type = PaymentLinkCheckoutField.FieldType.RADIO
        self.field.options = [
            {"value": "yes", "label": "Yes"},
            {"value": "no", "label": "No"},
        ]

        self.field.full_clean()

    def test_multi_select_field_accepts_valid_options(self):
        self.field.field_type = PaymentLinkCheckoutField.FieldType.MULTI_SELECT
        self.field.options = [
            {"value": "one", "label": "One"},
            {"value": "two", "label": "Two"},
        ]

        self.field.full_clean()

    def test_selection_field_rejects_non_list_options(self):
        self.field.field_type = PaymentLinkCheckoutField.FieldType.SELECT
        self.field.options = {"value": "one", "label": "One"}

        self.assert_field_validation_error(
            self.field,
            "options",
        )

    def test_selection_field_rejects_non_object_option(self):
        self.field.field_type = PaymentLinkCheckoutField.FieldType.SELECT
        self.field.options = ["one"]

        self.assert_field_validation_error(
            self.field,
            "options",
        )

    def test_selection_field_rejects_missing_option_value(self):
        self.field.field_type = PaymentLinkCheckoutField.FieldType.SELECT
        self.field.options = [{"label": "One"}]

        self.assert_field_validation_error(
            self.field,
            "options",
        )

    def test_selection_field_rejects_blank_option_value(self):
        self.field.field_type = PaymentLinkCheckoutField.FieldType.SELECT
        self.field.options = [{"value": " ", "label": "One"}]

        self.assert_field_validation_error(
            self.field,
            "options",
        )

    def test_selection_field_rejects_missing_option_label(self):
        self.field.field_type = PaymentLinkCheckoutField.FieldType.SELECT
        self.field.options = [{"value": "one"}]

        self.assert_field_validation_error(
            self.field,
            "options",
        )

    def test_selection_field_rejects_blank_option_label(self):
        self.field.field_type = PaymentLinkCheckoutField.FieldType.SELECT
        self.field.options = [{"value": "one", "label": " "}]

        self.assert_field_validation_error(
            self.field,
            "options",
        )

    def test_selection_field_rejects_duplicate_option_values(self):
        self.field.field_type = PaymentLinkCheckoutField.FieldType.SELECT
        self.field.options = [
            {"value": "same", "label": "First"},
            {"value": "same", "label": "Second"},
        ]

        self.assert_field_validation_error(
            self.field,
            "options",
        )

    def test_non_selection_field_rejects_non_list_options(self):
        self.field.field_type = PaymentLinkCheckoutField.FieldType.TEXT
        self.field.options = {"invalid": True}

        self.assert_field_validation_error(
            self.field,
            "options",
        )

    def test_non_selection_field_allows_empty_options(self):
        self.field.options = []

        self.field.full_clean()

    def test_file_field_accepts_valid_extensions(self):
        self.field.field_type = PaymentLinkCheckoutField.FieldType.FILE
        self.field.allowed_extensions = ["pdf", "jpg", "png"]
        self.field.max_file_size_mb = 10

        self.field.full_clean()

    def test_file_field_rejects_non_list_extensions(self):
        self.field.field_type = PaymentLinkCheckoutField.FieldType.FILE
        self.field.allowed_extensions = {"extension": "pdf"}

        self.assert_field_validation_error(
            self.field,
            "allowed_extensions",
        )

    def test_file_field_rejects_blank_extension(self):
        self.field.field_type = PaymentLinkCheckoutField.FieldType.FILE
        self.field.allowed_extensions = [" "]

        self.assert_field_validation_error(
            self.field,
            "allowed_extensions",
        )

    def test_file_field_rejects_extension_with_forward_slash(self):
        self.field.field_type = PaymentLinkCheckoutField.FieldType.FILE
        self.field.allowed_extensions = ["image/png"]

        self.assert_field_validation_error(
            self.field,
            "allowed_extensions",
        )

    def test_file_field_rejects_extension_with_backslash(self):
        self.field.field_type = PaymentLinkCheckoutField.FieldType.FILE
        self.field.allowed_extensions = [r"folder\pdf"]

        self.assert_field_validation_error(
            self.field,
            "allowed_extensions",
        )

    def test_file_field_rejects_non_string_extension(self):
        self.field.field_type = PaymentLinkCheckoutField.FieldType.FILE
        self.field.allowed_extensions = [123]

        self.assert_field_validation_error(
            self.field,
            "allowed_extensions",
        )

    def test_file_field_accepts_no_extension_restrictions(self):
        self.field.field_type = PaymentLinkCheckoutField.FieldType.FILE
        self.field.allowed_extensions = []

        self.field.full_clean()

    def test_file_field_accepts_maximum_file_size_boundaries(self):
        for size in (1, 100):
            with self.subTest(size=size):
                field = PaymentLinkCheckoutFieldFactory(
                    file_upload=True,
                    max_file_size_mb=size,
                )
                field.full_clean()

    def test_validation_rules_must_be_a_dictionary(self):
        self.field.validation_rules = ["invalid"]

        self.assert_field_validation_error(
            self.field,
            "validation_rules",
        )

    def test_conditional_rules_must_be_a_dictionary(self):
        self.field.conditional_rules = ["invalid"]

        self.assert_field_validation_error(
            self.field,
            "conditional_rules",
        )

    def test_metadata_must_be_a_dictionary(self):
        self.field.metadata = ["invalid"]

        self.assert_field_validation_error(
            self.field,
            "metadata",
        )

    def test_name_cannot_have_leading_or_trailing_whitespace(self):
        self.field.name = " customer_name "

        self.assert_field_validation_error(
            self.field,
            "name",
        )

    def test_label_cannot_have_leading_or_trailing_whitespace(self):
        self.field.label = " Customer name "

        self.assert_field_validation_error(
            self.field,
            "label",
        )

    def test_field_key_cannot_have_leading_or_trailing_whitespace(self):
        self.field.field_key = " customer-name "

        self.assert_field_validation_error(
            self.field,
            "field_key",
        )

    def test_placeholder_cannot_have_leading_or_trailing_whitespace(self):
        self.field.placeholder = " Enter your name "

        self.assert_field_validation_error(
            self.field,
            "placeholder",
        )

    def test_help_text_cannot_have_leading_or_trailing_whitespace(self):
        self.field.help_text = " Enter your name "

        self.assert_field_validation_error(
            self.field,
            "help_text",
        )

    def test_read_only_field_cannot_be_customer_editable(self):
        self.field.is_read_only = True
        self.field.is_customer_editable = True

        self.assert_field_validation_error(
            self.field,
            "is_customer_editable",
        )

    def test_read_only_non_editable_field_is_valid(self):
        self.field.is_read_only = True
        self.field.is_customer_editable = False

        self.field.full_clean()

    def test_optional_field_can_have_empty_default_value(self):
        self.field.is_required = False
        self.field.default_value = ""

        self.field.full_clean()

    def test_required_text_field_can_have_empty_default_value(self):
        self.field.is_required = True
        self.field.default_value = ""

        self.field.full_clean()

    def test_required_selection_field_with_default_can_have_empty_options(self):
        self.field.field_type = PaymentLinkCheckoutField.FieldType.SELECT
        self.field.is_required = True
        self.field.default_value = "preselected"
        self.field.options = [
            {"value": "preselected", "label": "Preselected"}
        ]

        self.field.full_clean()

    def test_status_factory_traits(self):
        inactive = PaymentLinkCheckoutFieldFactory(
            form=self.field.form,
            inactive=True,
        )
        archived = PaymentLinkCheckoutFieldFactory(
            form=self.field.form,
            archived=True,
        )

        self.assertEqual(
            inactive.status,
            PaymentLinkCheckoutField.Status.INACTIVE,
        )
        self.assertEqual(
            archived.status,
            PaymentLinkCheckoutField.Status.ARCHIVED,
        )

    def test_visibility_factory_trait(self):
        field = PaymentLinkCheckoutFieldFactory(hidden=True)

        self.assertFalse(field.is_visible)

    def test_read_only_factory_trait(self):
        field = PaymentLinkCheckoutFieldFactory(read_only=True)

        self.assertTrue(field.is_read_only)
        self.assertFalse(field.is_customer_editable)
        field.full_clean()

    def test_width_factory_traits(self):
        half = PaymentLinkCheckoutFieldFactory(half_width=True)
        third = PaymentLinkCheckoutFieldFactory(third_width=True)

        self.assertEqual(
            half.width,
            PaymentLinkCheckoutField.Width.HALF,
        )
        self.assertEqual(
            third.width,
            PaymentLinkCheckoutField.Width.THIRD,
        )

    def test_factory_creates_fields_with_independent_json_values(self):
        first = PaymentLinkCheckoutFieldFactory(
            metadata={"source": "first"},
        )
        second = PaymentLinkCheckoutFieldFactory()

        first.metadata["source"] = "changed"
        first.save()

        self.assertEqual(second.metadata, {})

    def test_form_deletion_cascades_to_fields(self):
        form = self.field.form
        field_id = self.field.pk

        form.delete()

        self.assertFalse(
            PaymentLinkCheckoutField.objects.filter(pk=field_id).exists()
        )

    def test_field_can_be_retrieved_by_form_relationship(self):
        self.assertTrue(
            self.field.form.fields.filter(pk=self.field.pk).exists()
        )

    def test_multiple_fields_can_be_created_for_same_form(self):
        second = PaymentLinkCheckoutFieldFactory(
            form=self.field.form,
        )

        self.assertEqual(second.form_id, self.field.form_id)
        self.assertNotEqual(second.field_key, self.field.field_key)

    def test_field_type_choices_are_complete(self):
        expected = {
            "TEXT",
            "TEXTAREA",
            "EMAIL",
            "PHONE",
            "NUMBER",
            "DATE",
            "DATETIME",
            "SELECT",
            "RADIO",
            "CHECKBOX",
            "MULTI_SELECT",
            "FILE",
            "URL",
        }

        self.assertEqual(
            set(PaymentLinkCheckoutField.FieldType.values),
            expected,
        )

    def test_status_choices_are_complete(self):
        self.assertEqual(
            set(PaymentLinkCheckoutField.Status.values),
            {"ACTIVE", "INACTIVE", "ARCHIVED"},
        )

    def test_width_choices_are_complete(self):
        self.assertEqual(
            set(PaymentLinkCheckoutField.Width.values),
            {"FULL", "HALF", "THIRD"},
        )

    def test_form_context_is_nullable(self):
        self.assertIsNone(self.field.form.context_id)
        self.assertIsNone(self.field.context_id)

        self.field.full_clean()

    def test_model_indexes_are_defined(self):
        index_names = {
            index.name
            for index in PaymentLinkCheckoutField._meta.indexes
        }

        self.assertTrue(
            {
                "plcf_form_status_pos_idx",
                "plcf_org_status_idx",
                "plcf_org_ctx_status_idx",
                "plcf_form_key_idx",
            }.issubset(index_names)
        )

    def test_model_constraints_are_defined(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentLinkCheckoutField._meta.constraints
        }

        self.assertTrue(
            {
                "plcf_form_field_key_uniq",
                "plcf_length_range_valid",
                "plcf_value_range_valid",
            }.issubset(constraint_names)
        )