from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone

from core.finance.payment_links.models.checkout.payment_link_checkout_field import (
    PaymentLinkCheckoutField,
)
from core.finance.payment_links.selectors.checkout.payment_link_checkout_field_selector import (
    PaymentLinkCheckoutFieldSelector,
)
from core.finance.payment_links.tests.factories.payment_link_checkout_field_factory import (
    PaymentLinkCheckoutFieldFactory,
    PaymentLinkCheckoutFormFactory,
)


class PaymentLinkCheckoutFieldSelectorTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.field = PaymentLinkCheckoutFieldFactory()
        cls.form = cls.field.form
        cls.checkout = cls.form.checkout
        cls.payment_link = cls.checkout.payment_link
        cls.organization_id = cls.field.organization_id
        cls.context_id = cls.field.context_id

    def create_field(self, **kwargs):
        defaults = {
            "form": self.form,
        }
        defaults.update(kwargs)
        return PaymentLinkCheckoutFieldFactory(**defaults)

    def create_selection_field(self, **kwargs):
        defaults = {
            "field_type": PaymentLinkCheckoutField.FieldType.SELECT,
            "options": [
                {"value": "first", "label": "First"},
                {"value": "second", "label": "Second"},
            ],
        }
        defaults.update(kwargs)
        return self.create_field(**defaults)

    def test_base_queryset_returns_queryset(self):
        queryset = PaymentLinkCheckoutFieldSelector.base_queryset()

        self.assertTrue(hasattr(queryset, "filter"))
        self.assertEqual(queryset.model, PaymentLinkCheckoutField)

    def test_base_queryset_selects_related_objects(self):
        queryset = PaymentLinkCheckoutFieldSelector.base_queryset()
        related = queryset.query.select_related

        self.assertIn("form", related)
        self.assertIn("form__checkout", related)
        self.assertIn("form__checkout__payment_link", related)

    def test_get_by_id_returns_matching_field(self):
        result = PaymentLinkCheckoutFieldSelector.get_by_id(self.field.pk)

        self.assertEqual(result, self.field)

    def test_get_by_id_returns_none_for_unknown_id(self):
        result = PaymentLinkCheckoutFieldSelector.get_by_id(
            "00000000-0000-0000-0000-000000000001"
        )

        self.assertIsNone(result)

    def test_get_by_id_respects_organization_scope(self):
        result = PaymentLinkCheckoutFieldSelector.get_by_id(
            self.field.pk,
            organization_id=self.field.organization_id,
        )

        self.assertEqual(result, self.field)

        result = PaymentLinkCheckoutFieldSelector.get_by_id(
            self.field.pk,
            organization_id=PaymentLinkCheckoutFieldFactory().organization_id,
        )

        self.assertIsNone(result)

    def test_get_by_id_respects_context_scope(self):
        result = PaymentLinkCheckoutFieldSelector.get_by_id(
            self.field.pk,
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        if self.context_id is None:
            self.assertIsNone(result)
        else:
            self.assertEqual(result, self.field)

    def test_get_all_returns_all_fields(self):
        second = self.create_field()

        results = PaymentLinkCheckoutFieldSelector.get_all()

        self.assertIn(self.field, results)
        self.assertIn(second, results)

    def test_get_all_can_be_scoped_by_organization(self):
        second = self.create_field()

        results = PaymentLinkCheckoutFieldSelector.get_all(
            organization_id=self.organization_id,
        )

        self.assertIn(self.field, results)
        self.assertIn(second, results)

    def test_get_all_can_be_scoped_by_context(self):
        results = PaymentLinkCheckoutFieldSelector.get_all(
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        if self.context_id is None:
            self.assertNotIn(self.field, results)
        else:
            self.assertIn(self.field, results)

    def test_get_by_organization_returns_organization_fields(self):
        second = self.create_field()

        results = PaymentLinkCheckoutFieldSelector.get_by_organization(
            self.organization_id,
        )

        self.assertIn(self.field, results)
        self.assertIn(second, results)

    def test_get_by_context_returns_matching_context_fields(self):
        if self.context_id is None:
            self.skipTest("The factory form has no context.")

        results = PaymentLinkCheckoutFieldSelector.get_by_context(
            self.organization_id,
            self.context_id,
        )

        self.assertIn(self.field, results)

    def test_get_without_context_returns_only_global_fields(self):
        global_field = PaymentLinkCheckoutFieldFactory(
            context_id=None,
        )

        results = PaymentLinkCheckoutFieldSelector.get_without_context(
            global_field.organization_id,
        )

        self.assertIn(global_field, results)
        self.assertTrue(
            all(field.context_id is None for field in results)
        )

    def test_get_by_form_returns_form_fields(self):
        second = self.create_field()
        other_form_field = PaymentLinkCheckoutFieldFactory()

        results = PaymentLinkCheckoutFieldSelector.get_by_form(
            self.form.pk,
        )

        self.assertIn(self.field, results)
        self.assertIn(second, results)
        self.assertNotIn(other_form_field, results)

    def test_get_by_checkout_returns_checkout_fields(self):
        second = self.create_field()
        other_field = PaymentLinkCheckoutFieldFactory()

        results = PaymentLinkCheckoutFieldSelector.get_by_checkout(
            self.checkout.pk,
        )

        self.assertIn(self.field, results)
        self.assertIn(second, results)
        self.assertNotIn(other_field, results)

    def test_get_by_payment_link_returns_payment_link_fields(self):
        second = self.create_field()
        other_field = PaymentLinkCheckoutFieldFactory()

        results = PaymentLinkCheckoutFieldSelector.get_by_payment_link(
            self.payment_link.pk,
        )

        self.assertIn(self.field, results)
        self.assertIn(second, results)
        self.assertNotIn(other_field, results)

    def test_get_by_field_key_returns_matching_field(self):
        result = PaymentLinkCheckoutFieldSelector.get_by_field_key(
            self.form.pk,
            self.field.field_key,
        )

        self.assertEqual(result, self.field)

    def test_get_by_field_key_returns_none_for_unknown_key(self):
        result = PaymentLinkCheckoutFieldSelector.get_by_field_key(
            self.form.pk,
            "unknown-field-key",
        )

        self.assertIsNone(result)

    def test_get_by_field_key_respects_organization_scope(self):
        result = PaymentLinkCheckoutFieldSelector.get_by_field_key(
            self.form.pk,
            self.field.field_key,
            organization_id=self.organization_id,
        )

        self.assertEqual(result, self.field)

        result = PaymentLinkCheckoutFieldSelector.get_by_field_key(
            self.form.pk,
            self.field.field_key,
            organization_id=PaymentLinkCheckoutFieldFactory().organization_id,
        )

        self.assertIsNone(result)

    def test_get_by_status_returns_matching_status(self):
        inactive = self.create_field(
            status=PaymentLinkCheckoutField.Status.INACTIVE,
        )

        results = PaymentLinkCheckoutFieldSelector.get_by_status(
            PaymentLinkCheckoutField.Status.INACTIVE,
        )

        self.assertIn(inactive, results)
        self.assertNotIn(self.field, results)

    def test_get_active_returns_active_fields(self):
        inactive = self.create_field(
            status=PaymentLinkCheckoutField.Status.INACTIVE,
        )

        results = PaymentLinkCheckoutFieldSelector.get_active()

        self.assertIn(self.field, results)
        self.assertNotIn(inactive, results)
        self.assertTrue(
            all(
                field.status == PaymentLinkCheckoutField.Status.ACTIVE
                for field in results
            )
        )

    def test_get_inactive_returns_inactive_fields(self):
        inactive = self.create_field(
            status=PaymentLinkCheckoutField.Status.INACTIVE,
        )

        results = PaymentLinkCheckoutFieldSelector.get_inactive()

        self.assertIn(inactive, results)
        self.assertNotIn(self.field, results)

    def test_get_archived_returns_archived_fields(self):
        archived = self.create_field(
            status=PaymentLinkCheckoutField.Status.ARCHIVED,
        )

        results = PaymentLinkCheckoutFieldSelector.get_archived()

        self.assertIn(archived, results)
        self.assertNotIn(self.field, results)

    def test_status_selectors_respect_organization_scope(self):
        inactive = self.create_field(
            status=PaymentLinkCheckoutField.Status.INACTIVE,
        )

        results = PaymentLinkCheckoutFieldSelector.get_inactive(
            organization_id=self.organization_id,
        )

        self.assertIn(inactive, results)

    def test_get_by_field_type_returns_matching_type(self):
        email_field = self.create_field(
            field_type=PaymentLinkCheckoutField.FieldType.EMAIL,
        )

        results = PaymentLinkCheckoutFieldSelector.get_by_field_type(
            PaymentLinkCheckoutField.FieldType.EMAIL,
        )

        self.assertIn(email_field, results)
        self.assertNotIn(self.field, results)

    def test_get_by_field_types_returns_all_requested_types(self):
        email_field = self.create_field(
            field_type=PaymentLinkCheckoutField.FieldType.EMAIL,
        )
        number_field = self.create_field(
            field_type=PaymentLinkCheckoutField.FieldType.NUMBER,
        )

        results = PaymentLinkCheckoutFieldSelector.get_by_field_types(
            (
                PaymentLinkCheckoutField.FieldType.EMAIL,
                PaymentLinkCheckoutField.FieldType.NUMBER,
            )
        )

        self.assertIn(email_field, results)
        self.assertIn(number_field, results)
        self.assertNotIn(self.field, results)

    def test_get_by_field_types_accepts_single_string(self):
        email_field = self.create_field(
            field_type=PaymentLinkCheckoutField.FieldType.EMAIL,
        )

        results = PaymentLinkCheckoutFieldSelector.get_by_field_types(
            PaymentLinkCheckoutField.FieldType.EMAIL,
        )

        self.assertIn(email_field, results)

    def test_get_by_field_types_returns_empty_queryset_for_empty_values(self):
        results = PaymentLinkCheckoutFieldSelector.get_by_field_types([])

        self.assertFalse(results.exists())

    def test_get_selection_fields_returns_selection_types(self):
        select_field = self.create_selection_field()
        radio_field = self.create_selection_field(
            field_type=PaymentLinkCheckoutField.FieldType.RADIO,
        )
        multi_select_field = self.create_selection_field(
            field_type=PaymentLinkCheckoutField.FieldType.MULTI_SELECT,
        )

        results = PaymentLinkCheckoutFieldSelector.get_selection_fields()

        self.assertIn(select_field, results)
        self.assertIn(radio_field, results)
        self.assertIn(multi_select_field, results)
        self.assertNotIn(self.field, results)

    def test_get_file_fields_returns_file_fields(self):
        file_field = self.create_field(
            field_type=PaymentLinkCheckoutField.FieldType.FILE,
            allowed_extensions=["pdf", "png"],
        )

        results = PaymentLinkCheckoutFieldSelector.get_file_fields()

        self.assertIn(file_field, results)
        self.assertNotIn(self.field, results)

    def test_get_visible_returns_visible_fields(self):
        hidden = self.create_field(is_visible=False)

        results = PaymentLinkCheckoutFieldSelector.get_visible()

        self.assertIn(self.field, results)
        self.assertNotIn(hidden, results)

    def test_get_hidden_returns_hidden_fields(self):
        hidden = self.create_field(is_visible=False)

        results = PaymentLinkCheckoutFieldSelector.get_hidden()

        self.assertIn(hidden, results)
        self.assertNotIn(self.field, results)

    def test_get_required_returns_required_fields(self):
        required = self.create_field(is_required=True)

        results = PaymentLinkCheckoutFieldSelector.get_required()

        self.assertIn(required, results)
        self.assertNotIn(self.field, results)

    def test_get_optional_returns_optional_fields(self):
        required = self.create_field(is_required=True)

        results = PaymentLinkCheckoutFieldSelector.get_optional()

        self.assertIn(self.field, results)
        self.assertNotIn(required, results)

    def test_get_read_only_returns_read_only_fields(self):
        read_only = self.create_field(
            is_read_only=True,
            is_customer_editable=False,
        )

        results = PaymentLinkCheckoutFieldSelector.get_read_only()

        self.assertIn(read_only, results)
        self.assertNotIn(self.field, results)

    def test_get_customer_editable_excludes_read_only_fields(self):
        read_only = self.create_field(
            is_read_only=True,
            is_customer_editable=False,
        )

        results = PaymentLinkCheckoutFieldSelector.get_customer_editable()

        self.assertIn(self.field, results)
        self.assertNotIn(read_only, results)

    def test_get_by_width_returns_matching_width(self):
        half_width = self.create_field(
            width=PaymentLinkCheckoutField.Width.HALF,
        )

        results = PaymentLinkCheckoutFieldSelector.get_by_width(
            PaymentLinkCheckoutField.Width.HALF,
        )

        self.assertIn(half_width, results)
        self.assertNotIn(self.field, results)

    def test_get_with_length_constraints_returns_constrained_fields(self):
        constrained = self.create_field(
            min_length=2,
            max_length=50,
        )

        results = PaymentLinkCheckoutFieldSelector.get_with_length_constraints()

        self.assertIn(constrained, results)
        self.assertNotIn(self.field, results)

    def test_get_with_value_constraints_returns_constrained_fields(self):
        constrained = self.create_field(
            minimum_value=Decimal("1.0000"),
            maximum_value=Decimal("10.0000"),
        )

        results = PaymentLinkCheckoutFieldSelector.get_with_value_constraints()

        self.assertIn(constrained, results)
        self.assertNotIn(self.field, results)

    def test_get_with_options_returns_selection_fields(self):
        selection = self.create_selection_field()

        results = PaymentLinkCheckoutFieldSelector.get_with_options()

        self.assertIn(selection, results)
        self.assertNotIn(self.field, results)

    def test_get_with_file_restrictions_returns_restricted_file_fields(self):
        restricted = self.create_field(
            field_type=PaymentLinkCheckoutField.FieldType.FILE,
            allowed_extensions=["pdf"],
        )
        unrestricted = self.create_field(
            field_type=PaymentLinkCheckoutField.FieldType.FILE,
            allowed_extensions=[],
            max_file_size_mb=None,
        )

        results = PaymentLinkCheckoutFieldSelector.get_with_file_restrictions()

        self.assertIn(restricted, results)
        self.assertNotIn(unrestricted, results)
        self.assertNotIn(self.field, results)

    def test_filter_fields_filters_by_form(self):
        matching = self.create_field()
        other = PaymentLinkCheckoutFieldFactory()

        results = PaymentLinkCheckoutFieldSelector.filter_fields(
            form_id=self.form.pk,
        )

        self.assertIn(self.field, results)
        self.assertIn(matching, results)
        self.assertNotIn(other, results)

    def test_filter_fields_filters_by_checkout(self):
        matching = self.create_field()

        results = PaymentLinkCheckoutFieldSelector.filter_fields(
            checkout_id=self.checkout.pk,
        )

        self.assertIn(self.field, results)
        self.assertIn(matching, results)

    def test_filter_fields_filters_by_payment_link(self):
        matching = self.create_field()

        results = PaymentLinkCheckoutFieldSelector.filter_fields(
            payment_link_id=self.payment_link.pk,
        )

        self.assertIn(self.field, results)
        self.assertIn(matching, results)

    def test_filter_fields_filters_by_multiple_statuses(self):
        inactive = self.create_field(
            status=PaymentLinkCheckoutField.Status.INACTIVE,
        )
        archived = self.create_field(
            status=PaymentLinkCheckoutField.Status.ARCHIVED,
        )

        results = PaymentLinkCheckoutFieldSelector.filter_fields(
            statuses=[
                PaymentLinkCheckoutField.Status.INACTIVE,
                PaymentLinkCheckoutField.Status.ARCHIVED,
            ],
        )

        self.assertIn(inactive, results)
        self.assertIn(archived, results)
        self.assertNotIn(self.field, results)

    def test_filter_fields_filters_by_field_type(self):
        email = self.create_field(
            field_type=PaymentLinkCheckoutField.FieldType.EMAIL,
        )

        results = PaymentLinkCheckoutFieldSelector.filter_fields(
            field_type=PaymentLinkCheckoutField.FieldType.EMAIL,
        )

        self.assertIn(email, results)
        self.assertNotIn(self.field, results)

    def test_filter_fields_filters_by_multiple_field_types(self):
        email = self.create_field(
            field_type=PaymentLinkCheckoutField.FieldType.EMAIL,
        )
        phone = self.create_field(
            field_type=PaymentLinkCheckoutField.FieldType.PHONE,
        )

        results = PaymentLinkCheckoutFieldSelector.filter_fields(
            field_types=[
                PaymentLinkCheckoutField.FieldType.EMAIL,
                PaymentLinkCheckoutField.FieldType.PHONE,
            ],
        )

        self.assertIn(email, results)
        self.assertIn(phone, results)
        self.assertNotIn(self.field, results)

    def test_filter_fields_filters_by_width(self):
        half_width = self.create_field(
            width=PaymentLinkCheckoutField.Width.HALF,
        )

        results = PaymentLinkCheckoutFieldSelector.filter_fields(
            width=PaymentLinkCheckoutField.Width.HALF,
        )

        self.assertIn(half_width, results)
        self.assertNotIn(self.field, results)

    def test_filter_fields_filters_by_multiple_widths(self):
        half_width = self.create_field(
            width=PaymentLinkCheckoutField.Width.HALF,
        )
        third_width = self.create_field(
            width=PaymentLinkCheckoutField.Width.THIRD,
        )

        results = PaymentLinkCheckoutFieldSelector.filter_fields(
            widths=[
                PaymentLinkCheckoutField.Width.HALF,
                PaymentLinkCheckoutField.Width.THIRD,
            ],
        )

        self.assertIn(half_width, results)
        self.assertIn(third_width, results)
        self.assertNotIn(self.field, results)

    def test_filter_fields_filters_active_fields(self):
        inactive = self.create_field(
            status=PaymentLinkCheckoutField.Status.INACTIVE,
        )

        results = PaymentLinkCheckoutFieldSelector.filter_fields(
            is_active=True,
        )

        self.assertIn(self.field, results)
        self.assertNotIn(inactive, results)

    def test_filter_fields_filters_non_active_fields(self):
        inactive = self.create_field(
            status=PaymentLinkCheckoutField.Status.INACTIVE,
        )
        archived = self.create_field(
            status=PaymentLinkCheckoutField.Status.ARCHIVED,
        )

        results = PaymentLinkCheckoutFieldSelector.filter_fields(
            is_active=False,
        )

        self.assertIn(inactive, results)
        self.assertIn(archived, results)
        self.assertNotIn(self.field, results)

    def test_filter_fields_filters_visibility(self):
        hidden = self.create_field(is_visible=False)

        results = PaymentLinkCheckoutFieldSelector.filter_fields(
            is_visible=False,
        )

        self.assertIn(hidden, results)
        self.assertNotIn(self.field, results)

    def test_filter_fields_filters_required_fields(self):
        required = self.create_field(is_required=True)

        results = PaymentLinkCheckoutFieldSelector.filter_fields(
            is_required=True,
        )

        self.assertIn(required, results)
        self.assertNotIn(self.field, results)

    def test_filter_fields_filters_read_only_fields(self):
        read_only = self.create_field(
            is_read_only=True,
            is_customer_editable=False,
        )

        results = PaymentLinkCheckoutFieldSelector.filter_fields(
            is_read_only=True,
        )

        self.assertIn(read_only, results)
        self.assertNotIn(self.field, results)

    def test_filter_fields_filters_customer_editable_fields(self):
        read_only = self.create_field(
            is_read_only=True,
            is_customer_editable=False,
        )

        results = PaymentLinkCheckoutFieldSelector.filter_fields(
            is_customer_editable=True,
        )

        self.assertIn(self.field, results)
        self.assertNotIn(read_only, results)

    def test_filter_fields_filters_selection_fields(self):
        selection = self.create_selection_field()

        results = PaymentLinkCheckoutFieldSelector.filter_fields(
            supports_options=True,
        )

        self.assertIn(selection, results)
        self.assertNotIn(self.field, results)

    def test_filter_fields_excludes_selection_fields(self):
        selection = self.create_selection_field()

        results = PaymentLinkCheckoutFieldSelector.filter_fields(
            supports_options=False,
        )

        self.assertIn(self.field, results)
        self.assertNotIn(selection, results)

    def test_filter_fields_filters_file_upload_fields(self):
        file_field = self.create_field(
            field_type=PaymentLinkCheckoutField.FieldType.FILE,
        )

        results = PaymentLinkCheckoutFieldSelector.filter_fields(
            supports_file_upload=True,
        )

        self.assertIn(file_field, results)
        self.assertNotIn(self.field, results)

    def test_filter_fields_excludes_file_upload_fields(self):
        file_field = self.create_field(
            field_type=PaymentLinkCheckoutField.FieldType.FILE,
        )

        results = PaymentLinkCheckoutFieldSelector.filter_fields(
            supports_file_upload=False,
        )

        self.assertIn(self.field, results)
        self.assertNotIn(file_field, results)

    def test_filter_fields_filters_length_constraints(self):
        constrained = self.create_field(min_length=1)

        results = PaymentLinkCheckoutFieldSelector.filter_fields(
            has_length_constraints=True,
        )

        self.assertIn(constrained, results)
        self.assertNotIn(self.field, results)

    def test_filter_fields_excludes_length_constraints(self):
        constrained = self.create_field(min_length=1)

        results = PaymentLinkCheckoutFieldSelector.filter_fields(
            has_length_constraints=False,
        )

        self.assertIn(self.field, results)
        self.assertNotIn(constrained, results)

    def test_filter_fields_filters_value_constraints(self):
        constrained = self.create_field(
            minimum_value=Decimal("2.0000"),
        )

        results = PaymentLinkCheckoutFieldSelector.filter_fields(
            has_value_constraints=True,
        )

        self.assertIn(constrained, results)
        self.assertNotIn(self.field, results)

    def test_filter_fields_excludes_value_constraints(self):
        constrained = self.create_field(
            minimum_value=Decimal("2.0000"),
        )

        results = PaymentLinkCheckoutFieldSelector.filter_fields(
            has_value_constraints=False,
        )

        self.assertIn(self.field, results)
        self.assertNotIn(constrained, results)

    def test_filter_fields_filters_position_range(self):
        lower = self.create_field(position=5)
        matching = self.create_field(position=10)
        upper = self.create_field(position=20)

        results = PaymentLinkCheckoutFieldSelector.filter_fields(
            position_min=8,
            position_max=15,
        )

        self.assertIn(matching, results)
        self.assertNotIn(lower, results)
        self.assertNotIn(upper, results)

    def test_filter_fields_filters_created_date_range(self):
        now = timezone.now()
        earlier = self.create_field()
        matching = self.create_field()
        later = self.create_field()

        PaymentLinkCheckoutField.objects.filter(pk=earlier.pk).update(
            created_at=now - timedelta(days=3),
        )
        PaymentLinkCheckoutField.objects.filter(pk=matching.pk).update(
            created_at=now - timedelta(days=1),
        )
        PaymentLinkCheckoutField.objects.filter(pk=later.pk).update(
            created_at=now + timedelta(days=1),
        )

        results = PaymentLinkCheckoutFieldSelector.filter_fields(
            created_after=now - timedelta(days=2),
            created_before=now,
        )

        self.assertIn(matching, results)
        self.assertNotIn(earlier, results)
        self.assertNotIn(later, results)

    def test_filter_fields_filters_updated_date_range(self):
        now = timezone.now()
        matching = self.create_field()
        later = self.create_field()

        PaymentLinkCheckoutField.objects.filter(pk=matching.pk).update(
            updated_at=now - timedelta(days=1),
        )
        PaymentLinkCheckoutField.objects.filter(pk=later.pk).update(
            updated_at=now + timedelta(days=1),
        )

        results = PaymentLinkCheckoutFieldSelector.filter_fields(
            updated_before=now,
        )

        self.assertIn(matching, results)
        self.assertNotIn(later, results)

    def test_filter_fields_searches_name(self):
        matching = self.create_field(name="Customer Reference")

        results = PaymentLinkCheckoutFieldSelector.filter_fields(
            search="customer reference",
        )

        self.assertIn(matching, results)
        self.assertNotIn(self.field, results)

    def test_filter_fields_searches_label(self):
        matching = self.create_field(label="Billing Contact")

        results = PaymentLinkCheckoutFieldSelector.filter_fields(
            search="billing contact",
        )

        self.assertIn(matching, results)

    def test_filter_fields_searches_field_key(self):
        matching = self.create_field(field_key="billing-reference")

        results = PaymentLinkCheckoutFieldSelector.filter_fields(
            search="billing-reference",
        )

        self.assertIn(matching, results)

    def test_filter_fields_searches_placeholder(self):
        matching = self.create_field(placeholder="Enter invoice number")

        results = PaymentLinkCheckoutFieldSelector.filter_fields(
            search="invoice number",
        )

        self.assertIn(matching, results)

    def test_filter_fields_searches_help_text(self):
        matching = self.create_field(help_text="Provide a valid reference")

        results = PaymentLinkCheckoutFieldSelector.filter_fields(
            search="valid reference",
        )

        self.assertIn(matching, results)

    def test_filter_fields_combines_multiple_filters(self):
        matching = self.create_field(
            field_type=PaymentLinkCheckoutField.FieldType.EMAIL,
            status=PaymentLinkCheckoutField.Status.ACTIVE,
            is_required=True,
            is_visible=True,
        )
        wrong_type = self.create_field(
            field_type=PaymentLinkCheckoutField.FieldType.PHONE,
            is_required=True,
        )
        not_required = self.create_field(
            field_type=PaymentLinkCheckoutField.FieldType.EMAIL,
            is_required=False,
        )

        results = PaymentLinkCheckoutFieldSelector.filter_fields(
            organization_id=self.organization_id,
            form_id=self.form.pk,
            field_type=PaymentLinkCheckoutField.FieldType.EMAIL,
            is_active=True,
            is_required=True,
            is_visible=True,
        )

        self.assertIn(matching, results)
        self.assertNotIn(wrong_type, results)
        self.assertNotIn(not_required, results)

    def test_get_recent_returns_newest_fields_first(self):
        older = self.create_field()
        newer = self.create_field()
        now = timezone.now()

        PaymentLinkCheckoutField.objects.filter(pk=older.pk).update(
            created_at=now - timedelta(days=2),
        )
        PaymentLinkCheckoutField.objects.filter(pk=newer.pk).update(
            created_at=now - timedelta(days=1),
        )

        results = list(
            PaymentLinkCheckoutFieldSelector.get_recent(
                organization_id=self.organization_id,
            )
        )

        self.assertLess(results.index(newer), results.index(older))

    def test_get_recent_respects_limit(self):
        self.create_field()
        self.create_field()
        self.create_field()

        results = PaymentLinkCheckoutFieldSelector.get_recent(limit=2)

        self.assertEqual(len(results), 2)

    def test_get_recent_accepts_unlimited_limit(self):
        self.create_field()
        self.create_field()

        results = PaymentLinkCheckoutFieldSelector.get_recent(limit=None)

        self.assertGreaterEqual(results.count(), 3)

    def test_get_recent_active_returns_only_active_fields(self):
        inactive = self.create_field(
            status=PaymentLinkCheckoutField.Status.INACTIVE,
        )

        results = PaymentLinkCheckoutFieldSelector.get_recent_active()

        self.assertIn(self.field, results)
        self.assertNotIn(inactive, results)

    def test_get_recent_active_respects_limit(self):
        self.create_field()
        self.create_field()

        results = PaymentLinkCheckoutFieldSelector.get_recent_active(limit=1)

        self.assertEqual(len(results), 1)

    def test_get_recent_for_form_returns_form_fields(self):
        second = self.create_field()
        other = PaymentLinkCheckoutFieldFactory()

        results = PaymentLinkCheckoutFieldSelector.get_recent_for_form(
            self.form.pk,
        )

        self.assertIn(self.field, results)
        self.assertIn(second, results)
        self.assertNotIn(other, results)

    def test_get_recent_for_form_respects_limit(self):
        self.create_field()
        self.create_field()

        results = PaymentLinkCheckoutFieldSelector.get_recent_for_form(
            self.form.pk,
            limit=1,
        )

        self.assertEqual(len(results), 1)

    def test_get_recent_for_checkout_returns_checkout_fields(self):
        second = self.create_field()

        results = PaymentLinkCheckoutFieldSelector.get_recent_for_checkout(
            self.checkout.pk,
        )

        self.assertIn(self.field, results)
        self.assertIn(second, results)

    def test_get_recent_for_payment_link_returns_payment_link_fields(self):
        second = self.create_field()

        results = PaymentLinkCheckoutFieldSelector.get_recent_for_payment_link(
            self.payment_link.pk,
        )

        self.assertIn(self.field, results)
        self.assertIn(second, results)

    def test_get_with_default_value_returns_non_empty_defaults(self):
        configured = self.create_field(default_value="default value")

        results = PaymentLinkCheckoutFieldSelector.get_with_default_value()

        self.assertIn(configured, results)
        self.assertNotIn(self.field, results)

    def test_get_with_validation_rules_returns_configured_fields(self):
        configured = self.create_field(
            validation_rules={"pattern": "^[A-Z]+$"},
        )

        results = PaymentLinkCheckoutFieldSelector.get_with_validation_rules()

        self.assertIn(configured, results)
        self.assertNotIn(self.field, results)

    def test_get_with_conditional_rules_returns_configured_fields(self):
        configured = self.create_field(
            conditional_rules={"depends_on": "account_type"},
        )

        results = PaymentLinkCheckoutFieldSelector.get_with_conditional_rules()

        self.assertIn(configured, results)
        self.assertNotIn(self.field, results)

    def test_get_created_between_includes_boundary_values(self):
        now = timezone.now()
        start_field = self.create_field()
        end_field = self.create_field()
        outside_field = self.create_field()

        PaymentLinkCheckoutField.objects.filter(pk=start_field.pk).update(
            created_at=now - timedelta(days=1),
        )
        PaymentLinkCheckoutField.objects.filter(pk=end_field.pk).update(
            created_at=now,
        )
        PaymentLinkCheckoutField.objects.filter(pk=outside_field.pk).update(
            created_at=now - timedelta(days=2),
        )

        results = PaymentLinkCheckoutFieldSelector.get_created_between(
            now - timedelta(days=1),
            now,
        )

        self.assertIn(start_field, results)
        self.assertIn(end_field, results)
        self.assertNotIn(outside_field, results)

    def test_get_created_between_accepts_open_start(self):
        now = timezone.now()
        recent = self.create_field()
        old = self.create_field()

        PaymentLinkCheckoutField.objects.filter(pk=old.pk).update(
            created_at=now - timedelta(days=5),
        )

        results = PaymentLinkCheckoutFieldSelector.get_created_between(
            None,
            now,
        )

        self.assertIn(recent, results)
        self.assertIn(old, results)

    def test_get_created_between_accepts_open_end(self):
        now = timezone.now()
        recent = self.create_field()
        future = self.create_field()

        PaymentLinkCheckoutField.objects.filter(pk=future.pk).update(
            created_at=now + timedelta(days=5),
        )

        results = PaymentLinkCheckoutFieldSelector.get_created_between(
            now,
            None,
        )

        self.assertIn(future, results)
        self.assertNotIn(recent, results)

    def test_get_created_between_rejects_invalid_range(self):
        start = timezone.now()
        end = start - timedelta(days=1)

        with self.assertRaises(ValueError):
            PaymentLinkCheckoutFieldSelector.get_created_between(
                start,
                end,
            )

    def test_get_created_on_date_returns_fields_created_that_day(self):
        target_date = timezone.localdate()
        matching = self.create_field()
        other = self.create_field()

        start = timezone.make_aware(
            timezone.datetime.combine(
                target_date,
                timezone.datetime.min.time(),
            )
        )
        next_day = start + timedelta(days=1)

        PaymentLinkCheckoutField.objects.filter(pk=matching.pk).update(
            created_at=start + timedelta(hours=2),
        )
        PaymentLinkCheckoutField.objects.filter(pk=other.pk).update(
            created_at=next_day,
        )

        results = PaymentLinkCheckoutFieldSelector.get_created_on_date(
            target_date,
        )

        self.assertIn(matching, results)
        self.assertNotIn(other, results)

    def test_get_created_on_date_accepts_datetime(self):
        target_date = timezone.localdate()
        target_datetime = timezone.now()

        result = PaymentLinkCheckoutFieldSelector.get_created_on_date(
            target_datetime,
        )

        self.assertTrue(hasattr(result, "filter"))
        self.assertEqual(result.model, PaymentLinkCheckoutField)

    def test_get_created_on_date_rejects_invalid_input(self):
        with self.assertRaises(ValueError):
            PaymentLinkCheckoutFieldSelector.get_created_on_date(
                "not-a-date",
            )

    def test_get_created_today_returns_queryset_for_current_date(self):
        results = PaymentLinkCheckoutFieldSelector.get_created_today()

        self.assertTrue(hasattr(results, "filter"))
        self.assertEqual(results.model, PaymentLinkCheckoutField)

    def test_get_for_form_ids_returns_fields_for_requested_forms(self):
        other_field = PaymentLinkCheckoutFieldFactory()

        results = PaymentLinkCheckoutFieldSelector.get_for_form_ids(
            [self.form.pk, other_field.form_id],
        )

        self.assertIn(self.field, results)
        self.assertIn(other_field, results)

    def test_get_for_form_ids_accepts_single_id(self):
        results = PaymentLinkCheckoutFieldSelector.get_for_form_ids(
            str(self.form.pk),
        )

        self.assertIn(self.field, results)

    def test_get_for_form_ids_returns_empty_queryset_for_empty_input(self):
        results = PaymentLinkCheckoutFieldSelector.get_for_form_ids([])

        self.assertFalse(results.exists())

    def test_get_for_checkout_ids_returns_matching_fields(self):
        other_field = PaymentLinkCheckoutFieldFactory()

        results = PaymentLinkCheckoutFieldSelector.get_for_checkout_ids(
            [self.checkout.pk, other_field.form.checkout_id],
        )

        self.assertIn(self.field, results)
        self.assertIn(other_field, results)

    def test_get_for_checkout_ids_returns_empty_queryset_for_empty_input(self):
        results = PaymentLinkCheckoutFieldSelector.get_for_checkout_ids([])

        self.assertFalse(results.exists())

    def test_get_for_payment_link_ids_returns_matching_fields(self):
        other_field = PaymentLinkCheckoutFieldFactory()

        results = PaymentLinkCheckoutFieldSelector.get_for_payment_link_ids(
            [self.payment_link.pk, other_field.form.checkout.payment_link_id],
        )

        self.assertIn(self.field, results)
        self.assertIn(other_field, results)

    def test_get_for_payment_link_ids_returns_empty_queryset_for_empty_input(self):
        results = PaymentLinkCheckoutFieldSelector.get_for_payment_link_ids([])

        self.assertFalse(results.exists())

    def test_count_by_status_returns_status_counts(self):
        self.create_field(status=PaymentLinkCheckoutField.Status.INACTIVE)
        self.create_field(status=PaymentLinkCheckoutField.Status.ARCHIVED)

        counts = PaymentLinkCheckoutFieldSelector.count_by_status(
            organization_id=self.organization_id,
        )

        self.assertEqual(
            counts[PaymentLinkCheckoutField.Status.ACTIVE],
            1,
        )
        self.assertEqual(
            counts[PaymentLinkCheckoutField.Status.INACTIVE],
            1,
        )
        self.assertEqual(
            counts[PaymentLinkCheckoutField.Status.ARCHIVED],
            1,
        )

    def test_count_by_field_type_returns_type_counts(self):
        self.create_field(
            field_type=PaymentLinkCheckoutField.FieldType.EMAIL,
        )
        self.create_field(
            field_type=PaymentLinkCheckoutField.FieldType.EMAIL,
        )

        counts = PaymentLinkCheckoutFieldSelector.count_by_field_type(
            organization_id=self.organization_id,
        )

        self.assertEqual(
            counts[PaymentLinkCheckoutField.FieldType.TEXT],
            1,
        )
        self.assertEqual(
            counts[PaymentLinkCheckoutField.FieldType.EMAIL],
            2,
        )

    def test_count_by_width_returns_width_counts(self):
        self.create_field(width=PaymentLinkCheckoutField.Width.HALF)
        self.create_field(width=PaymentLinkCheckoutField.Width.HALF)

        counts = PaymentLinkCheckoutFieldSelector.count_by_width(
            organization_id=self.organization_id,
        )

        self.assertEqual(counts[PaymentLinkCheckoutField.Width.FULL], 1)
        self.assertEqual(counts[PaymentLinkCheckoutField.Width.HALF], 2)

    def test_get_distinct_field_types_returns_unique_values(self):
        self.create_field(
            field_type=PaymentLinkCheckoutField.FieldType.EMAIL,
        )
        self.create_field(
            field_type=PaymentLinkCheckoutField.FieldType.EMAIL,
        )

        results = set(
            PaymentLinkCheckoutFieldSelector.get_distinct_field_types(
                organization_id=self.organization_id,
            )
        )

        self.assertEqual(
            results,
            {
                PaymentLinkCheckoutField.FieldType.TEXT,
                PaymentLinkCheckoutField.FieldType.EMAIL,
            },
        )

    def test_get_distinct_statuses_returns_unique_values(self):
        self.create_field(status=PaymentLinkCheckoutField.Status.INACTIVE)
        self.create_field(status=PaymentLinkCheckoutField.Status.INACTIVE)

        results = set(
            PaymentLinkCheckoutFieldSelector.get_distinct_statuses(
                organization_id=self.organization_id,
            )
        )

        self.assertEqual(
            results,
            {
                PaymentLinkCheckoutField.Status.ACTIVE,
                PaymentLinkCheckoutField.Status.INACTIVE,
            },
        )

    def test_get_distinct_widths_returns_unique_values(self):
        self.create_field(width=PaymentLinkCheckoutField.Width.HALF)
        self.create_field(width=PaymentLinkCheckoutField.Width.HALF)

        results = set(
            PaymentLinkCheckoutFieldSelector.get_distinct_widths(
                organization_id=self.organization_id,
            )
        )

        self.assertEqual(
            results,
            {
                PaymentLinkCheckoutField.Width.FULL,
                PaymentLinkCheckoutField.Width.HALF,
            },
        )

    def test_get_latest_for_forms_returns_latest_field_per_form(self):
        older = self.create_field()
        newer = self.create_field()
        other_form_field = PaymentLinkCheckoutFieldFactory()

        now = timezone.now()
        PaymentLinkCheckoutField.objects.filter(pk=older.pk).update(
            created_at=now - timedelta(days=2),
        )
        PaymentLinkCheckoutField.objects.filter(pk=newer.pk).update(
            created_at=now - timedelta(days=1),
        )

        results = list(
            PaymentLinkCheckoutFieldSelector.get_latest_for_forms(
                [self.form.pk, other_form_field.form_id],
            )
        )

        self.assertIn(newer, results)
        self.assertNotIn(older, results)
        self.assertIn(other_form_field, results)

    def test_get_latest_for_forms_returns_empty_queryset_for_empty_input(self):
        results = PaymentLinkCheckoutFieldSelector.get_latest_for_forms([])

        self.assertFalse(results.exists())

    def test_get_queryset_for_export_requires_organization(self):
        with self.assertRaisesMessage(
            ValueError,
            "organization_id is required.",
        ):
            PaymentLinkCheckoutFieldSelector.get_queryset_for_export(None)

    def test_get_queryset_for_export_returns_organization_fields(self):
        matching = self.create_field()
        other = PaymentLinkCheckoutFieldFactory()

        results = PaymentLinkCheckoutFieldSelector.get_queryset_for_export(
            organization_id=self.organization_id,
        )

        self.assertIn(self.field, results)
        self.assertIn(matching, results)
        self.assertNotIn(other, results)

    def test_get_queryset_for_export_filters_by_form(self):
        matching = self.create_field()
        other = PaymentLinkCheckoutFieldFactory()

        results = PaymentLinkCheckoutFieldSelector.get_queryset_for_export(
            organization_id=self.organization_id,
            form_id=self.form.pk,
        )

        self.assertIn(self.field, results)
        self.assertIn(matching, results)
        self.assertNotIn(other, results)

    def test_get_queryset_for_export_filters_by_status(self):
        inactive = self.create_field(
            status=PaymentLinkCheckoutField.Status.INACTIVE,
        )
        archived = self.create_field(
            status=PaymentLinkCheckoutField.Status.ARCHIVED,
        )

        results = PaymentLinkCheckoutFieldSelector.get_queryset_for_export(
            organization_id=self.organization_id,
            statuses=[PaymentLinkCheckoutField.Status.INACTIVE],
        )

        self.assertIn(inactive, results)
        self.assertNotIn(self.field, results)
        self.assertNotIn(archived, results)

    def test_get_queryset_for_export_excludes_archived_by_option(self):
        archived = self.create_field(
            status=PaymentLinkCheckoutField.Status.ARCHIVED,
        )

        results = PaymentLinkCheckoutFieldSelector.get_queryset_for_export(
            organization_id=self.organization_id,
            include_archived=False,
        )

        self.assertIn(self.field, results)
        self.assertNotIn(archived, results)

    def test_get_queryset_for_export_filters_by_field_type(self):
        email = self.create_field(
            field_type=PaymentLinkCheckoutField.FieldType.EMAIL,
        )

        results = PaymentLinkCheckoutFieldSelector.get_queryset_for_export(
            organization_id=self.organization_id,
            field_types=[PaymentLinkCheckoutField.FieldType.EMAIL],
        )

        self.assertIn(email, results)
        self.assertNotIn(self.field, results)

    def test_get_queryset_for_export_filters_by_creation_range(self):
        now = timezone.now()
        matching = self.create_field()
        old = self.create_field()

        PaymentLinkCheckoutField.objects.filter(pk=matching.pk).update(
            created_at=now - timedelta(days=1),
        )
        PaymentLinkCheckoutField.objects.filter(pk=old.pk).update(
            created_at=now - timedelta(days=5),
        )

        results = PaymentLinkCheckoutFieldSelector.get_queryset_for_export(
            organization_id=self.organization_id,
            created_after=now - timedelta(days=2),
            created_before=now,
        )

        self.assertIn(matching, results)
        self.assertNotIn(old, results)

    def test_get_queryset_for_export_uses_expected_ordering(self):
        results = PaymentLinkCheckoutFieldSelector.get_queryset_for_export(
            organization_id=self.organization_id,
        )

        self.assertEqual(
            results.query.order_by,
            ("form_id", "position", "created_at"),
        )

    def test_get_activity_summary_requires_organization(self):
        with self.assertRaisesMessage(
            ValueError,
            "organization_id is required.",
        ):
            PaymentLinkCheckoutFieldSelector.get_activity_summary(None)

    def test_get_activity_summary_returns_expected_counts(self):
        self.create_field(
            status=PaymentLinkCheckoutField.Status.INACTIVE,
            is_required=True,
        )
        self.create_field(
            status=PaymentLinkCheckoutField.Status.ARCHIVED,
            field_type=PaymentLinkCheckoutField.FieldType.FILE,
        )
        self.create_selection_field(
            field_type=PaymentLinkCheckoutField.FieldType.RADIO,
        )

        summary = PaymentLinkCheckoutFieldSelector.get_activity_summary(
            self.organization_id,
        )

        self.assertEqual(summary["total"], 4)
        self.assertEqual(summary["active"], 2)
        self.assertEqual(summary["inactive"], 1)
        self.assertEqual(summary["archived"], 1)
        self.assertEqual(summary["required"], 1)
        self.assertEqual(summary["visible"], 4)
        self.assertEqual(summary["file_fields"], 1)
        self.assertEqual(summary["selection_fields"], 1)
        self.assertEqual(summary["unique_forms"], 1)

    def test_get_activity_summary_respects_context_scope(self):
        if self.context_id is None:
            self.skipTest("The factory form has no context.")

        summary = PaymentLinkCheckoutFieldSelector.get_activity_summary(
            self.organization_id,
            context_id=self.context_id,
        )

        self.assertEqual(summary["total"], 1)

    def test_get_queryset_for_active_review_requires_organization(self):
        with self.assertRaisesMessage(
            ValueError,
            "organization_id is required.",
        ):
            PaymentLinkCheckoutFieldSelector.get_queryset_for_active_review(
                None,
            )

    def test_get_queryset_for_active_review_returns_active_fields(self):
        inactive = self.create_field(
            status=PaymentLinkCheckoutField.Status.INACTIVE,
        )

        results = PaymentLinkCheckoutFieldSelector.get_queryset_for_active_review(
            self.organization_id,
        )

        self.assertIn(self.field, results)
        self.assertNotIn(inactive, results)

    def test_get_queryset_for_required_review_requires_organization(self):
        with self.assertRaisesMessage(
            ValueError,
            "organization_id is required.",
        ):
            PaymentLinkCheckoutFieldSelector.get_queryset_for_required_review(
                None,
            )

    def test_get_queryset_for_required_review_returns_required_fields(self):
        required = self.create_field(is_required=True)

        results = PaymentLinkCheckoutFieldSelector.get_queryset_for_required_review(
            self.organization_id,
        )

        self.assertIn(required, results)
        self.assertNotIn(self.field, results)

    def test_get_queryset_for_file_review_requires_organization(self):
        with self.assertRaisesMessage(
            ValueError,
            "organization_id is required.",
        ):
            PaymentLinkCheckoutFieldSelector.get_queryset_for_file_review(
                None,
            )

    def test_get_queryset_for_file_review_returns_file_fields(self):
        file_field = self.create_field(
            field_type=PaymentLinkCheckoutField.FieldType.FILE,
        )

        results = PaymentLinkCheckoutFieldSelector.get_queryset_for_file_review(
            self.organization_id,
        )

        self.assertIn(file_field, results)
        self.assertNotIn(self.field, results)

    def test_get_queryset_for_selection_review_requires_organization(self):
        with self.assertRaisesMessage(
            ValueError,
            "organization_id is required.",
        ):
            PaymentLinkCheckoutFieldSelector.get_queryset_for_selection_review(
                None,
            )

    def test_get_queryset_for_selection_review_returns_selection_fields(self):
        selection = self.create_selection_field()

        results = PaymentLinkCheckoutFieldSelector.get_queryset_for_selection_review(
            self.organization_id,
        )

        self.assertIn(selection, results)
        self.assertNotIn(self.field, results)

    def test_normalize_limit_accepts_none(self):
        self.assertIsNone(
            PaymentLinkCheckoutFieldSelector._normalize_limit(None)
        )

    def test_normalize_limit_accepts_zero(self):
        self.assertEqual(
            PaymentLinkCheckoutFieldSelector._normalize_limit(0),
            0,
        )

    def test_normalize_limit_rejects_negative_values(self):
        with self.assertRaises(ValueError):
            PaymentLinkCheckoutFieldSelector._normalize_limit(-1)

    def test_normalize_limit_rejects_boolean_values(self):
        with self.assertRaises(ValueError):
            PaymentLinkCheckoutFieldSelector._normalize_limit(True)

    def test_normalize_limit_rejects_non_integer_values(self):
        with self.assertRaises(ValueError):
            PaymentLinkCheckoutFieldSelector._normalize_limit("10")

    def test_normalize_values_accepts_none(self):
        self.assertEqual(
            PaymentLinkCheckoutFieldSelector._normalize_values(None),
            (),
        )

    def test_normalize_values_accepts_string(self):
        self.assertEqual(
            PaymentLinkCheckoutFieldSelector._normalize_values("TEXT"),
            ("TEXT",),
        )

    def test_normalize_values_removes_empty_values(self):
        self.assertEqual(
            PaymentLinkCheckoutFieldSelector._normalize_values(
                ["TEXT", "", None, "EMAIL"]
            ),
            ("TEXT", "EMAIL"),
        )

    def test_normalize_values_rejects_non_iterable(self):
        with self.assertRaises(ValueError):
            PaymentLinkCheckoutFieldSelector._normalize_values(123)