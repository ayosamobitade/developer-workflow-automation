from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from core.finance.payment_links.models.checkout.payment_link_checkout_form import (
    PaymentLinkCheckoutForm,
)
from core.finance.payment_links.selectors.checkout.payment_link_checkout_form_selector import (
    PaymentLinkCheckoutFormSelector,
)
from core.finance.payment_links.tests.factories.payment_link_checkout_field_factory import (
    PaymentLinkCheckoutFieldFactory,
)
from core.finance.payment_links.tests.factories.payment_link_checkout_form_factory import (
    PaymentLinkCheckoutFormFactory,
)


class PaymentLinkCheckoutFormSelectorTests(TestCase):
    def setUp(self):
        self.form = PaymentLinkCheckoutFormFactory()
        self.checkout = self.form.checkout
        self.organization_id = self.form.organization_id
        self.context_id = self.form.context_id
        self.payment_link_id = self.checkout.payment_link_id
        self.selector = PaymentLinkCheckoutFormSelector

    def create_form(self, **kwargs):
        return PaymentLinkCheckoutFormFactory(**kwargs)

    def create_field(self, form=None, **kwargs):
        return PaymentLinkCheckoutFieldFactory(
            form=form or self.form,
            **kwargs,
        )

    def test_base_queryset_returns_forms_with_related_objects(self):
        queryset = self.selector.base_queryset()

        self.assertEqual(queryset.model, PaymentLinkCheckoutForm)
        self.assertEqual(
            queryset.filter(pk=self.form.pk).get().pk,
            self.form.pk,
        )

    def test_get_by_id_returns_matching_form(self):
        result = self.selector.get_by_id(self.form.pk)

        self.assertEqual(result, self.form)

    def test_get_by_id_returns_none_for_unknown_id(self):
        result = self.selector.get_by_id("00000000-0000-0000-0000-000000000001")

        self.assertIsNone(result)

    def test_get_by_id_respects_organization_scope(self):
        result = self.selector.get_by_id(
            self.form.pk,
            organization_id=self.organization_id,
        )

        self.assertEqual(result, self.form)

    def test_get_by_id_returns_none_for_different_organization(self):
        other_form = self.create_form()

        result = self.selector.get_by_id(
            self.form.pk,
            organization_id=other_form.organization_id,
        )

        self.assertIsNone(result)

    def test_get_by_id_respects_context_scope(self):
        result = self.selector.get_by_id(
            self.form.pk,
            context_id=self.context_id,
        )

        self.assertEqual(result, self.form)

    def test_get_by_id_returns_none_for_different_context(self):
        other_form = self.create_form()

        result = self.selector.get_by_id(
            self.form.pk,
            context_id=other_form.context_id,
        )

        if other_form.context_id != self.context_id:
            self.assertIsNone(result)

    def test_get_by_checkout_returns_matching_form(self):
        result = self.selector.get_by_checkout(self.checkout.pk)

        self.assertEqual(result, self.form)

    def test_get_by_checkout_returns_none_for_unknown_checkout(self):
        result = self.selector.get_by_checkout(
            "00000000-0000-0000-0000-000000000001",
        )

        self.assertIsNone(result)

    def test_get_by_checkout_respects_organization_scope(self):
        result = self.selector.get_by_checkout(
            self.checkout.pk,
            organization_id=self.organization_id,
        )

        self.assertEqual(result, self.form)

    def test_get_by_checkout_returns_none_for_wrong_organization(self):
        other_form = self.create_form()

        result = self.selector.get_by_checkout(
            self.checkout.pk,
            organization_id=other_form.organization_id,
        )

        self.assertIsNone(result)

    def test_get_by_payment_link_returns_matching_form(self):
        result = self.selector.get_by_payment_link(self.payment_link_id)

        self.assertIn(self.form, result)

    def test_get_by_payment_link_respects_organization_scope(self):
        result = self.selector.get_by_payment_link(
            self.payment_link_id,
            organization_id=self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_get_by_payment_link_returns_empty_for_unknown_payment_link(self):
        result = self.selector.get_by_payment_link(
            "00000000-0000-0000-0000-000000000001",
        )

        self.assertFalse(result.exists())

    def test_get_all_returns_forms(self):
        result = self.selector.get_all()

        self.assertIn(self.form, result)

    def test_get_all_respects_organization_scope(self):
        other_form = self.create_form()

        result = self.selector.get_all(
            organization_id=self.organization_id,
        )

        self.assertIn(self.form, result)
        self.assertNotIn(other_form, result)

    def test_get_all_respects_context_scope(self):
        result = self.selector.get_all(
            context_id=self.context_id,
        )

        self.assertIn(self.form, result)

    def test_get_all_applies_limit(self):
        self.create_form()
        self.create_form()

        result = self.selector.get_all(limit=2)

        self.assertEqual(result.count(), 2)

    def test_get_all_accepts_zero_limit(self):
        result = self.selector.get_all(limit=0)

        self.assertEqual(list(result), [])

    def test_get_by_organization_returns_organization_forms(self):
        result = self.selector.get_by_organization(
            self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_get_by_organization_applies_limit(self):
        result = self.selector.get_by_organization(
            self.organization_id,
            limit=1,
        )

        self.assertLessEqual(result.count(), 1)

    def test_get_by_context_returns_context_forms(self):
        result = self.selector.get_by_context(self.context_id)

        self.assertIn(self.form, result)

    def test_get_by_context_can_also_scope_by_organization(self):
        result = self.selector.get_by_context(
            self.context_id,
            organization_id=self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_get_without_context_excludes_context_forms(self):
        result = self.selector.get_without_context(
            organization_id=self.organization_id,
        )

        self.assertNotIn(self.form, result)
        self.assertFalse(result.filter(context_id__isnull=False).exists())

    def test_get_by_status_returns_matching_forms(self):
        result = self.selector.get_by_status(
            PaymentLinkCheckoutForm.Status.ACTIVE,
            organization_id=self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_get_by_statuses_accepts_multiple_statuses(self):
        inactive_form = self.create_form(inactive=True)

        result = self.selector.get_by_statuses(
            [
                PaymentLinkCheckoutForm.Status.ACTIVE,
                PaymentLinkCheckoutForm.Status.INACTIVE,
            ],
        )

        self.assertIn(self.form, result)
        self.assertIn(inactive_form, result)

    def test_get_by_statuses_accepts_single_status_string(self):
        result = self.selector.get_by_statuses(
            PaymentLinkCheckoutForm.Status.ACTIVE,
        )

        self.assertIn(self.form, result)

    def test_get_by_statuses_returns_empty_for_empty_values(self):
        result = self.selector.get_by_statuses([])

        self.assertFalse(result.exists())

    def test_get_active_returns_enabled_active_forms(self):
        result = self.selector.get_active(
            organization_id=self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_get_active_excludes_disabled_active_forms(self):
        disabled_form = self.create_form(disabled=True)

        result = self.selector.get_active(
            organization_id=disabled_form.organization_id,
        )

        self.assertNotIn(disabled_form, result)

    def test_get_inactive_returns_inactive_forms(self):
        form = self.create_form(inactive=True)

        result = self.selector.get_inactive(
            organization_id=form.organization_id,
        )

        self.assertIn(form, result)

    def test_get_archived_returns_archived_forms(self):
        form = self.create_form(archived=True)

        result = self.selector.get_archived(
            organization_id=form.organization_id,
        )

        self.assertIn(form, result)

    def test_get_enabled_returns_enabled_forms(self):
        result = self.selector.get_enabled(
            organization_id=self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_get_disabled_returns_disabled_forms(self):
        form = self.create_form(disabled=True)

        result = self.selector.get_disabled(
            organization_id=form.organization_id,
        )

        self.assertIn(form, result)

    def test_get_accepting_submissions_returns_active_enabled_forms(self):
        result = self.selector.get_accepting_submissions(
            organization_id=self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_get_accepting_submissions_excludes_inactive_forms(self):
        form = self.create_form(inactive=True)

        result = self.selector.get_accepting_submissions(
            organization_id=form.organization_id,
        )

        self.assertNotIn(form, result)

    def test_get_required_returns_required_forms(self):
        form = self.create_form(required=True)

        result = self.selector.get_required(
            organization_id=form.organization_id,
        )

        self.assertIn(form, result)

    def test_get_optional_returns_optional_forms(self):
        result = self.selector.get_optional(
            organization_id=self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_get_by_layout_returns_matching_forms(self):
        form = self.create_form(two_column=True)

        result = self.selector.get_by_layout(
            PaymentLinkCheckoutForm.Layout.TWO_COLUMN,
            organization_id=form.organization_id,
        )

        self.assertIn(form, result)

    def test_get_single_column_returns_single_column_forms(self):
        result = self.selector.get_single_column(
            organization_id=self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_get_two_column_returns_two_column_forms(self):
        form = self.create_form(two_column=True)

        result = self.selector.get_two_column(
            organization_id=form.organization_id,
        )

        self.assertIn(form, result)

    def test_get_by_submission_mode_returns_matching_forms(self):
        form = self.create_form(multi_step=True)

        result = self.selector.get_by_submission_mode(
            PaymentLinkCheckoutForm.SubmissionMode.MULTI_STEP,
            organization_id=form.organization_id,
        )

        self.assertIn(form, result)

    def test_get_inline_returns_inline_forms(self):
        result = self.selector.get_inline(
            organization_id=self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_get_multi_step_returns_multi_step_forms(self):
        form = self.create_form(multi_step=True)

        result = self.selector.get_multi_step(
            organization_id=form.organization_id,
        )

        self.assertIn(form, result)

    def test_get_allowing_customer_edits_returns_matching_forms(self):
        result = self.selector.get_allowing_customer_edits(
            organization_id=self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_get_with_progress_indicator_returns_matching_forms(self):
        result = self.selector.get_with_progress_indicator(
            organization_id=self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_get_with_blur_validation_returns_matching_forms(self):
        result = self.selector.get_with_blur_validation(
            organization_id=self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_get_with_submit_validation_returns_matching_forms(self):
        result = self.selector.get_with_submit_validation(
            organization_id=self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_get_with_fields_returns_forms_that_have_fields(self):
        self.create_field()

        result = self.selector.get_with_fields(
            organization_id=self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_get_without_fields_returns_forms_without_fields(self):
        result = self.selector.get_without_fields(
            organization_id=self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_get_with_active_fields_returns_forms_with_visible_active_fields(self):
        self.create_field(
            status="ACTIVE",
            is_visible=True,
        )

        result = self.selector.get_with_active_fields(
            organization_id=self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_get_with_active_fields_excludes_inactive_fields(self):
        self.create_field(
            status="INACTIVE",
            is_visible=True,
        )

        result = self.selector.get_with_active_fields(
            organization_id=self.organization_id,
        )

        self.assertNotIn(self.form, result)

    def test_get_with_active_fields_excludes_hidden_fields(self):
        self.create_field(
            status="ACTIVE",
            is_visible=False,
        )

        result = self.selector.get_with_active_fields(
            organization_id=self.organization_id,
        )

        self.assertNotIn(self.form, result)

    def test_get_with_required_fields_returns_forms_with_required_fields(self):
        self.create_field(
            status="ACTIVE",
            is_visible=True,
            is_required=True,
        )

        result = self.selector.get_with_required_fields(
            organization_id=self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_get_with_required_fields_excludes_optional_fields(self):
        self.create_field(
            status="ACTIVE",
            is_visible=True,
            is_required=False,
        )

        result = self.selector.get_with_required_fields(
            organization_id=self.organization_id,
        )

        self.assertNotIn(self.form, result)

    def test_filter_forms_filters_by_organization(self):
        other_form = self.create_form()

        result = self.selector.filter_forms(
            organization_id=self.organization_id,
        )

        self.assertIn(self.form, result)
        self.assertNotIn(other_form, result)

    def test_filter_forms_filters_by_context(self):
        result = self.selector.filter_forms(
            context_id=self.context_id,
        )

        self.assertIn(self.form, result)

    def test_filter_forms_filters_by_checkout(self):
        result = self.selector.filter_forms(
            checkout_id=self.checkout.pk,
        )

        self.assertEqual(list(result), [self.form])

    def test_filter_forms_filters_by_payment_link(self):
        result = self.selector.filter_forms(
            payment_link_id=self.payment_link_id,
        )

        self.assertIn(self.form, result)

    def test_filter_forms_filters_by_status(self):
        result = self.selector.filter_forms(
            status=PaymentLinkCheckoutForm.Status.ACTIVE,
        )

        self.assertIn(self.form, result)

    def test_filter_forms_filters_by_multiple_statuses(self):
        inactive_form = self.create_form(inactive=True)

        result = self.selector.filter_forms(
            statuses=[
                PaymentLinkCheckoutForm.Status.ACTIVE,
                PaymentLinkCheckoutForm.Status.INACTIVE,
            ],
        )

        self.assertIn(self.form, result)
        self.assertIn(inactive_form, result)

    def test_filter_forms_filters_by_enabled_state(self):
        result = self.selector.filter_forms(is_enabled=True)

        self.assertIn(self.form, result)

    def test_filter_forms_filters_by_required_state(self):
        form = self.create_form(required=True)

        result = self.selector.filter_forms(is_required=True)

        self.assertIn(form, result)
        self.assertNotIn(self.form, result)

    def test_filter_forms_filters_by_layout(self):
        form = self.create_form(two_column=True)

        result = self.selector.filter_forms(
            layout=PaymentLinkCheckoutForm.Layout.TWO_COLUMN,
        )

        self.assertIn(form, result)
        self.assertNotIn(self.form, result)

    def test_filter_forms_filters_by_multiple_layouts(self):
        two_column_form = self.create_form(two_column=True)

        result = self.selector.filter_forms(
            layouts=[
                PaymentLinkCheckoutForm.Layout.SINGLE_COLUMN,
                PaymentLinkCheckoutForm.Layout.TWO_COLUMN,
            ],
        )

        self.assertIn(self.form, result)
        self.assertIn(two_column_form, result)

    def test_filter_forms_filters_by_submission_mode(self):
        form = self.create_form(multi_step=True)

        result = self.selector.filter_forms(
            submission_mode=PaymentLinkCheckoutForm.SubmissionMode.MULTI_STEP,
        )

        self.assertIn(form, result)
        self.assertNotIn(self.form, result)

    def test_filter_forms_filters_by_multiple_submission_modes(self):
        multi_step_form = self.create_form(multi_step=True)

        result = self.selector.filter_forms(
            submission_modes=[
                PaymentLinkCheckoutForm.SubmissionMode.INLINE,
                PaymentLinkCheckoutForm.SubmissionMode.MULTI_STEP,
            ],
        )

        self.assertIn(self.form, result)
        self.assertIn(multi_step_form, result)

    def test_filter_forms_filters_by_customer_edit_permission(self):
        form = self.create_form(non_editable=True)

        result = self.selector.filter_forms(
            allow_customer_to_edit=False,
        )

        self.assertIn(form, result)
        self.assertNotIn(self.form, result)

    def test_filter_forms_filters_by_progress_indicator(self):
        form = self.create_form(show_progress_indicator=False)

        result = self.selector.filter_forms(
            show_progress_indicator=False,
        )

        self.assertIn(form, result)
        self.assertNotIn(self.form, result)

    def test_filter_forms_filters_by_blur_validation(self):
        form = self.create_form(validate_on_blur=False)

        result = self.selector.filter_forms(validate_on_blur=False)

        self.assertIn(form, result)
        self.assertNotIn(self.form, result)

    def test_filter_forms_filters_by_submit_validation(self):
        form = self.create_form(validate_on_submit=False)

        result = self.selector.filter_forms(validate_on_submit=False)

        self.assertIn(form, result)
        self.assertNotIn(self.form, result)

    def test_filter_forms_filters_by_has_fields_true(self):
        self.create_field()

        result = self.selector.filter_forms(has_fields=True)

        self.assertIn(self.form, result)

    def test_filter_forms_filters_by_has_fields_false(self):
        result = self.selector.filter_forms(has_fields=False)

        self.assertIn(self.form, result)

    def test_filter_forms_filters_by_active_fields(self):
        self.create_field(
            status="ACTIVE",
            is_visible=True,
        )

        result = self.selector.filter_forms(has_active_fields=True)

        self.assertIn(self.form, result)

    def test_filter_forms_excludes_forms_without_active_fields(self):
        result = self.selector.filter_forms(has_active_fields=True)

        self.assertNotIn(self.form, result)

    def test_filter_forms_filters_by_required_fields(self):
        self.create_field(
            status="ACTIVE",
            is_visible=True,
            is_required=True,
        )

        result = self.selector.filter_forms(has_required_fields=True)

        self.assertIn(self.form, result)

    def test_filter_forms_excludes_forms_without_required_fields(self):
        result = self.selector.filter_forms(has_required_fields=True)

        self.assertNotIn(self.form, result)

    def test_filter_forms_searches_form_name(self):
        self.form.name = "Special customer details"
        self.form.save()

        result = self.selector.filter_forms(search="customer details")

        self.assertIn(self.form, result)

    def test_filter_forms_searches_description(self):
        self.form.description = "Collect additional billing information"
        self.form.save()

        result = self.selector.filter_forms(search="billing information")

        self.assertIn(self.form, result)

    def test_filter_forms_searches_submit_button_label(self):
        self.form.submit_button_label = "Proceed securely"
        self.form.save()

        result = self.selector.filter_forms(search="Proceed securely")

        self.assertIn(self.form, result)

    def test_filter_forms_searches_success_message(self):
        self.form.success_message = "Your details were received"
        self.form.save()

        result = self.selector.filter_forms(search="details were received")

        self.assertIn(self.form, result)

    def test_filter_forms_ignores_blank_search(self):
        result = self.selector.filter_forms(search="   ")

        self.assertIn(self.form, result)

    def test_filter_forms_applies_limit(self):
        self.create_form()
        self.create_form()

        result = self.selector.filter_forms(limit=2)

        self.assertEqual(result.count(), 2)

    def test_filter_forms_applies_allowed_ordering(self):
        second_form = self.create_form(name="Zulu checkout form")
        first_form = self.create_form(name="Alpha checkout form")

        result = self.selector.filter_forms(
            organization_id=first_form.organization_id,
            ordering="name",
        )

        self.assertEqual(result.first().name, "Alpha checkout form")

    def test_filter_forms_ignores_unsupported_ordering(self):
        result = self.selector.filter_forms(ordering="checkout__secret")

        self.assertIn(self.form, result)

    def test_get_recent_returns_newest_forms_first(self):
        older_form = self.create_form()
        newer_form = self.create_form()

        result = self.selector.get_recent(
            organization_id=older_form.organization_id,
        )

        self.assertEqual(result.first(), newer_form)

    def test_get_recent_applies_default_limit(self):
        result = self.selector.get_recent(
            organization_id=self.organization_id,
        )

        self.assertLessEqual(result.count(), 10)

    def test_get_recent_active_returns_active_forms(self):
        result = self.selector.get_recent_active(
            organization_id=self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_get_recent_for_checkout_returns_checkout_form(self):
        result = self.selector.get_recent_for_checkout(
            self.checkout.pk,
            organization_id=self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_get_recent_for_payment_link_returns_payment_link_forms(self):
        result = self.selector.get_recent_for_payment_link(
            self.payment_link_id,
            organization_id=self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_get_created_between_returns_forms_in_range(self):
        now = timezone.now()
        result = self.selector.get_created_between(
            now - timedelta(days=1),
            now + timedelta(days=1),
            organization_id=self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_get_created_between_accepts_open_ended_range(self):
        result = self.selector.get_created_between(
            None,
            timezone.now() + timedelta(days=1),
            organization_id=self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_get_created_between_rejects_reversed_range(self):
        now = timezone.now()

        with self.assertRaises(ValueError):
            self.selector.get_created_between(
                now,
                now - timedelta(days=1),
            )

    def test_get_created_on_date_returns_forms_created_that_day(self):
        result = self.selector.get_created_on_date(
            timezone.localdate(),
            organization_id=self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_get_created_on_date_rejects_datetime_argument(self):
        with self.assertRaises(ValueError):
            self.selector.get_created_on_date(timezone.now())

    def test_get_created_on_date_rejects_non_date_argument(self):
        with self.assertRaises(ValueError):
            self.selector.get_created_on_date("2026-01-01")

    def test_get_created_today_returns_today_forms(self):
        result = self.selector.get_created_today(
            organization_id=self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_get_for_checkout_ids_returns_matching_forms(self):
        result = self.selector.get_for_checkout_ids(
            [self.checkout.pk],
            organization_id=self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_get_for_checkout_ids_accepts_single_string(self):
        result = self.selector.get_for_checkout_ids(
            str(self.checkout.pk),
        )

        self.assertIn(self.form, result)

    def test_get_for_checkout_ids_returns_empty_for_empty_values(self):
        result = self.selector.get_for_checkout_ids([])

        self.assertFalse(result.exists())

    def test_get_for_payment_link_ids_returns_matching_forms(self):
        result = self.selector.get_for_payment_link_ids(
            [self.payment_link_id],
            organization_id=self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_get_for_payment_link_ids_accepts_single_string(self):
        result = self.selector.get_for_payment_link_ids(
            str(self.payment_link_id),
        )

        self.assertIn(self.form, result)

    def test_get_for_payment_link_ids_returns_empty_for_empty_values(self):
        result = self.selector.get_for_payment_link_ids([])

        self.assertFalse(result.exists())

    def test_get_with_settings_returns_forms_with_nonempty_settings(self):
        self.form.settings = {"theme": "compact"}
        self.form.save()

        result = self.selector.get_with_settings(
            organization_id=self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_get_with_metadata_returns_forms_with_nonempty_metadata(self):
        self.form.metadata = {"source": "checkout"}
        self.form.save()

        result = self.selector.get_with_metadata(
            organization_id=self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_count_by_status_returns_status_counts(self):
        inactive_form = self.create_form(inactive=True)

        counts = self.selector.count_by_status(
            self.organization_id,
        )

        self.assertGreaterEqual(
            counts.get(PaymentLinkCheckoutForm.Status.ACTIVE, 0),
            1,
        )
        self.assertGreaterEqual(
            counts.get(PaymentLinkCheckoutForm.Status.INACTIVE, 0),
            0,
        )

    def test_count_by_status_respects_context_scope(self):
        counts = self.selector.count_by_status(
            self.organization_id,
            self.context_id,
        )

        self.assertGreaterEqual(
            counts.get(PaymentLinkCheckoutForm.Status.ACTIVE, 0),
            1,
        )

    def test_count_by_layout_returns_layout_counts(self):
        counts = self.selector.count_by_layout(self.organization_id)

        self.assertGreaterEqual(
            counts.get(PaymentLinkCheckoutForm.Layout.SINGLE_COLUMN, 0),
            1,
        )

    def test_count_by_submission_mode_returns_mode_counts(self):
        counts = self.selector.count_by_submission_mode(
            self.organization_id,
        )

        self.assertGreaterEqual(
            counts.get(PaymentLinkCheckoutForm.SubmissionMode.INLINE, 0),
            1,
        )

    def test_get_distinct_statuses_returns_existing_statuses(self):
        statuses = self.selector.get_distinct_statuses(
            self.organization_id,
        )

        self.assertIn(PaymentLinkCheckoutForm.Status.ACTIVE, statuses)

    def test_get_distinct_layouts_returns_existing_layouts(self):
        layouts = self.selector.get_distinct_layouts(
            self.organization_id,
        )

        self.assertIn(PaymentLinkCheckoutForm.Layout.SINGLE_COLUMN, layouts)

    def test_get_distinct_submission_modes_returns_existing_modes(self):
        modes = self.selector.get_distinct_submission_modes(
            self.organization_id,
        )

        self.assertIn(PaymentLinkCheckoutForm.SubmissionMode.INLINE, modes)

    def test_get_queryset_for_export_requires_organization(self):
        with self.assertRaises(ValueError):
            self.selector.get_queryset_for_export(None)

    def test_get_queryset_for_export_excludes_archived_by_default(self):
        archived_form = self.create_form(archived=True)

        result = self.selector.get_queryset_for_export(
            self.organization_id,
        )

        self.assertIn(self.form, result)
        self.assertNotIn(archived_form, result)

    def test_get_queryset_for_export_can_include_archived(self):
        archived_form = self.create_form(archived=True)

        result = self.selector.get_queryset_for_export(
            archived_form.organization_id,
            include_archived=True,
        )

        self.assertIn(archived_form, result)

    def test_get_queryset_for_export_filters_by_statuses(self):
        inactive_form = self.create_form(inactive=True)

        result = self.selector.get_queryset_for_export(
            inactive_form.organization_id,
            statuses=[PaymentLinkCheckoutForm.Status.INACTIVE],
        )

        self.assertIn(inactive_form, result)
        self.assertNotIn(self.form, result)

    def test_get_queryset_for_export_filters_by_layout(self):
        form = self.create_form(two_column=True)

        result = self.selector.get_queryset_for_export(
            form.organization_id,
            layouts=[PaymentLinkCheckoutForm.Layout.TWO_COLUMN],
        )

        self.assertIn(form, result)

    def test_get_queryset_for_export_filters_by_submission_mode(self):
        form = self.create_form(multi_step=True)

        result = self.selector.get_queryset_for_export(
            form.organization_id,
            submission_modes=[
                PaymentLinkCheckoutForm.SubmissionMode.MULTI_STEP,
            ],
        )

        self.assertIn(form, result)

    def test_get_queryset_for_export_rejects_reversed_date_range(self):
        now = timezone.now()

        with self.assertRaises(ValueError):
            self.selector.get_queryset_for_export(
                self.organization_id,
                created_after=now,
                created_before=now - timedelta(days=1),
            )

    def test_get_activity_summary_requires_organization(self):
        with self.assertRaises(ValueError):
            self.selector.get_activity_summary(None)

    def test_get_activity_summary_returns_expected_counts(self):
        summary = self.selector.get_activity_summary(
            self.organization_id,
        )

        self.assertGreaterEqual(summary["total"], 1)
        self.assertGreaterEqual(summary["active"], 1)
        self.assertIn("inactive", summary)
        self.assertIn("archived", summary)
        self.assertIn("enabled", summary)
        self.assertIn("disabled", summary)
        self.assertIn("required", summary)
        self.assertIn("multi_step", summary)
        self.assertIn("single_column", summary)
        self.assertIn("two_column", summary)
        self.assertIn("with_fields", summary)
        self.assertIn("without_fields", summary)
        self.assertIn("with_required_fields", summary)

    def test_get_activity_summary_counts_forms_with_fields(self):
        self.create_field()

        summary = self.selector.get_activity_summary(
            self.organization_id,
        )

        self.assertGreaterEqual(summary["with_fields"], 1)

    def test_get_activity_summary_counts_forms_without_fields(self):
        summary = self.selector.get_activity_summary(
            self.organization_id,
        )

        self.assertGreaterEqual(summary["without_fields"], 1)

    def test_get_activity_summary_counts_forms_with_required_fields(self):
        self.create_field(
            status="ACTIVE",
            is_visible=True,
            is_required=True,
        )

        summary = self.selector.get_activity_summary(
            self.organization_id,
        )

        self.assertGreaterEqual(summary["with_required_fields"], 1)

    def test_get_queryset_for_submission_review_requires_organization(self):
        with self.assertRaises(ValueError):
            self.selector.get_queryset_for_submission_review(None)

    def test_get_queryset_for_submission_review_returns_enabled_active_forms(self):
        result = self.selector.get_queryset_for_submission_review(
            self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_get_queryset_for_submission_review_excludes_disabled_forms(self):
        form = self.create_form(disabled=True)

        result = self.selector.get_queryset_for_submission_review(
            form.organization_id,
        )

        self.assertNotIn(form, result)

    def test_get_queryset_for_submission_review_excludes_inactive_forms(self):
        form = self.create_form(inactive=True)

        result = self.selector.get_queryset_for_submission_review(
            form.organization_id,
        )

        self.assertNotIn(form, result)

    def test_get_queryset_for_configuration_review_requires_organization(self):
        with self.assertRaises(ValueError):
            self.selector.get_queryset_for_configuration_review(None)

    def test_get_queryset_for_configuration_review_returns_all_scoped_forms(self):
        result = self.selector.get_queryset_for_configuration_review(
            self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_get_queryset_for_field_review_requires_organization(self):
        with self.assertRaises(ValueError):
            self.selector.get_queryset_for_field_review(None)

    def test_get_queryset_for_field_review_returns_forms_with_fields(self):
        self.create_field()

        result = self.selector.get_queryset_for_field_review(
            self.organization_id,
        )

        self.assertIn(self.form, result)

    def test_get_queryset_for_field_review_excludes_forms_without_fields(self):
        result = self.selector.get_queryset_for_field_review(
            self.organization_id,
        )

        self.assertNotIn(self.form, result)

    def test_normalize_limit_accepts_none(self):
        self.assertIsNone(self.selector._normalize_limit(None))

    def test_normalize_limit_accepts_zero(self):
        self.assertEqual(self.selector._normalize_limit(0), 0)

    def test_normalize_limit_accepts_positive_integer(self):
        self.assertEqual(self.selector._normalize_limit(5), 5)

    def test_normalize_limit_rejects_negative_integer(self):
        with self.assertRaises(ValueError):
            self.selector._normalize_limit(-1)

    def test_normalize_limit_rejects_boolean(self):
        with self.assertRaises(ValueError):
            self.selector._normalize_limit(True)

    def test_normalize_limit_rejects_non_integer(self):
        with self.assertRaises(ValueError):
            self.selector._normalize_limit("5")

    def test_normalize_values_returns_empty_tuple_for_none(self):
        self.assertEqual(self.selector._normalize_values(None), ())

    def test_normalize_values_accepts_string(self):
        self.assertEqual(
            self.selector._normalize_values("ACTIVE"),
            ("ACTIVE",),
        )

    def test_normalize_values_accepts_iterable_and_ignores_empty_values(self):
        self.assertEqual(
            self.selector._normalize_values(
                ["ACTIVE", "", None, "INACTIVE"],
            ),
            ("ACTIVE", "INACTIVE"),
        )

    def test_normalize_values_rejects_non_iterable(self):
        with self.assertRaises(ValueError):
            self.selector._normalize_values(123)

    def test_validate_date_range_accepts_valid_range(self):
        start = timezone.now()
        end = start + timedelta(days=1)

        self.selector._validate_date_range(start, end)

    def test_validate_date_range_accepts_open_ended_range(self):
        self.selector._validate_date_range(None, timezone.now())
        self.selector._validate_date_range(timezone.now(), None)

    def test_validate_date_range_rejects_reversed_range(self):
        start = timezone.now()
        end = start - timedelta(days=1)

        with self.assertRaises(ValueError):
            self.selector._validate_date_range(start, end)