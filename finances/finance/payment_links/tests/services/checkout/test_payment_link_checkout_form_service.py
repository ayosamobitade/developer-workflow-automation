from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError

from core.finance.payment_links.models.checkout.payment_link_checkout_form import (
    PaymentLinkCheckoutForm,
)
from core.finance.payment_links.services.checkout.payment_link_checkout_form_service import (
    PaymentLinkCheckoutFormService,
)
from core.finance.payment_links.tests.factories.payment_link_checkout_customization_factory import (
    PaymentLinkCheckoutFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentLinkCheckoutFormService:
    @pytest.fixture(autouse=True)
    def setup_checkout(self):
        self.checkout = PaymentLinkCheckoutFactory()
        self.organization_id = self.checkout.organization_id
        self.context_id = self.checkout.context_id

    def create_form(self, **kwargs):
        return PaymentLinkCheckoutFormService.create_form(
            self.checkout,
            **kwargs,
        )

    def test_create_form_with_checkout_instance(self):
        form = self.create_form(
            name="Customer details",
            description="Collect customer information.",
        )

        assert isinstance(form, PaymentLinkCheckoutForm)
        assert form.checkout_id == self.checkout.pk
        assert form.organization_id == self.organization_id
        assert form.context_id == self.context_id
        assert form.name == "Customer details"
        assert form.description == "Collect customer information."
        assert form.status == PaymentLinkCheckoutForm.Status.ACTIVE
        assert form.is_enabled is True

    def test_create_form_with_checkout_id(self):
        form = PaymentLinkCheckoutFormService.create_form(
            self.checkout.pk,
            name="Checkout details",
        )

        assert form.checkout_id == self.checkout.pk
        assert form.organization_id == self.organization_id
        assert form.context_id == self.context_id

    def test_create_form_derives_organization_and_context_from_checkout(self):
        form = self.create_form(
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        assert form.organization_id == self.checkout.organization_id
        assert form.context_id == self.checkout.context_id

    def test_create_form_rejects_invalid_checkout(self):
        with pytest.raises(ValidationError, match="valid payment link checkout"):
            PaymentLinkCheckoutFormService.create_form(
                "00000000-0000-0000-0000-000000000000",
            )

    def test_create_form_rejects_checkout_outside_organization_scope(self):
        with pytest.raises(ValidationError, match="specified organization"):
            PaymentLinkCheckoutFormService.create_form(
                self.checkout,
                organization_id="00000000-0000-0000-0000-000000000001",
            )

    def test_create_form_rejects_checkout_outside_context_scope(self):
        with pytest.raises(ValidationError, match="specified context"):
            PaymentLinkCheckoutFormService.create_form(
                self.checkout,
                context_id="00000000-0000-0000-0000-000000000001",
            )

    def test_create_form_rejects_unsupported_fields(self):
        with pytest.raises(ValidationError) as exc_info:
            self.create_form(checkout_id=self.checkout.pk)

        assert "checkout_id" in exc_info.value.message_dict

    def test_create_form_rejects_duplicate_checkout_form(self):
        self.create_form()

        with pytest.raises(ValidationError, match="already exists"):
            self.create_form()

    def test_create_form_rejects_invalid_name(self):
        with pytest.raises(ValidationError):
            self.create_form(name="   ")

    def test_create_form_rejects_invalid_layout(self):
        with pytest.raises(ValidationError):
            self.create_form(layout="INVALID")

    def test_create_form_rejects_invalid_submission_mode(self):
        with pytest.raises(ValidationError):
            self.create_form(submission_mode="INVALID")

    def test_create_form_rejects_non_dictionary_settings(self):
        with pytest.raises(ValidationError):
            self.create_form(settings=["invalid"])

    def test_create_form_rejects_non_dictionary_metadata(self):
        with pytest.raises(ValidationError):
            self.create_form(metadata=["invalid"])

    def test_get_by_id_delegates_to_selector(self):
        expected = object()

        with patch.object(
            PaymentLinkCheckoutFormService.selector,
            "get_by_id",
            return_value=expected,
        ) as selector_method:
            result = PaymentLinkCheckoutFormService.get_by_id(
                "form-id",
                organization_id=self.organization_id,
                context_id=self.context_id,
            )

        assert result is expected
        selector_method.assert_called_once_with(
            "form-id",
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

    def test_get_by_checkout_delegates_to_selector(self):
        expected = object()

        with patch.object(
            PaymentLinkCheckoutFormService.selector,
            "get_by_checkout",
            return_value=expected,
        ) as selector_method:
            result = PaymentLinkCheckoutFormService.get_by_checkout(
                self.checkout.pk,
                organization_id=self.organization_id,
                context_id=self.context_id,
            )

        assert result is expected
        selector_method.assert_called_once_with(
            self.checkout.pk,
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

    def test_get_by_payment_link_delegates_to_selector(self):
        expected = object()

        with patch.object(
            PaymentLinkCheckoutFormService.selector,
            "get_by_payment_link",
            return_value=expected,
        ) as selector_method:
            result = PaymentLinkCheckoutFormService.get_by_payment_link(
                self.checkout.payment_link_id,
                organization_id=self.organization_id,
                context_id=self.context_id,
            )

        assert result is expected
        selector_method.assert_called_once_with(
            self.checkout.payment_link_id,
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

    def test_get_all_delegates_to_selector(self):
        expected = object()

        with patch.object(
            PaymentLinkCheckoutFormService.selector,
            "get_all",
            return_value=expected,
        ) as selector_method:
            result = PaymentLinkCheckoutFormService.get_all(
                organization_id=self.organization_id,
                context_id=self.context_id,
                limit=25,
            )

        assert result is expected
        selector_method.assert_called_once_with(
            organization_id=self.organization_id,
            context_id=self.context_id,
            limit=25,
        )

    def test_filter_forms_delegates_to_selector(self):
        expected = object()

        with patch.object(
            PaymentLinkCheckoutFormService.selector,
            "filter_forms",
            return_value=expected,
        ) as selector_method:
            result = PaymentLinkCheckoutFormService.filter_forms(
                status=PaymentLinkCheckoutForm.Status.ACTIVE,
                is_enabled=True,
            )

        assert result is expected
        selector_method.assert_called_once_with(
            status=PaymentLinkCheckoutForm.Status.ACTIVE,
            is_enabled=True,
        )

    def test_update_form_updates_supported_fields(self):
        form = self.create_form()

        updated = PaymentLinkCheckoutFormService.update_form(
            form.pk,
            name="Updated form",
            description="Updated description",
            organization_id=self.organization_id,
            context_id=self.context_id,
        )

        assert updated.pk == form.pk
        assert updated.name == "Updated form"
        assert updated.description == "Updated description"

        updated.refresh_from_db()
        assert updated.name == "Updated form"
        assert updated.description == "Updated description"

    def test_update_form_returns_form_when_no_updates_are_supplied(self):
        form = self.create_form()

        result = PaymentLinkCheckoutFormService.update_form(form.pk)

        assert result.pk == form.pk
        assert result.name == form.name

    def test_update_form_rejects_unsupported_fields(self):
        form = self.create_form()

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkCheckoutFormService.update_form(
                form.pk,
                checkout=self.checkout,
            )

        assert "checkout" in exc_info.value.message_dict

    def test_update_form_rejects_form_outside_organization_scope(self):
        form = self.create_form()

        with pytest.raises(PaymentLinkCheckoutForm.DoesNotExist):
            PaymentLinkCheckoutFormService.update_form(
                form.pk,
                organization_id="00000000-0000-0000-0000-000000000001",
                name="Out of scope",
            )

    def test_update_form_rejects_form_outside_context_scope(self):
        form = self.create_form()

        with pytest.raises(PaymentLinkCheckoutForm.DoesNotExist):
            PaymentLinkCheckoutFormService.update_form(
                form.pk,
                context_id="00000000-0000-0000-0000-000000000001",
                name="Out of scope",
            )

    def test_update_form_validates_updated_data(self):
        form = self.create_form()

        with pytest.raises(ValidationError):
            PaymentLinkCheckoutFormService.update_form(
                form.pk,
                name="   ",
            )

    def test_set_status_accepts_valid_status(self):
        form = self.create_form()

        updated = PaymentLinkCheckoutFormService.set_status(
            form.pk,
            PaymentLinkCheckoutForm.Status.INACTIVE,
        )

        assert updated.status == PaymentLinkCheckoutForm.Status.INACTIVE

    def test_set_status_rejects_unknown_status(self):
        form = self.create_form()

        with pytest.raises(ValidationError, match="valid form status"):
            PaymentLinkCheckoutFormService.set_status(
                form.pk,
                "UNKNOWN",
            )

    def test_set_status_rejects_invalid_transition(self):
        form = self.create_form()

        PaymentLinkCheckoutFormService.archive(form.pk)

        with pytest.raises(ValidationError, match="Transition"):
            PaymentLinkCheckoutFormService.set_status(
                form.pk,
                PaymentLinkCheckoutForm.Status.ACTIVE,
            )

    def test_set_status_can_bypass_transition_validation_when_requested(self):
        form = self.create_form()

        archived = PaymentLinkCheckoutFormService.archive(form.pk)

        updated = PaymentLinkCheckoutFormService.set_status(
            archived.pk,
            PaymentLinkCheckoutForm.Status.ACTIVE,
            allow_transition=False,
        )

        assert updated.status == PaymentLinkCheckoutForm.Status.ACTIVE

    def test_activate_changes_inactive_form_to_active(self):
        form = self.create_form()
        PaymentLinkCheckoutFormService.deactivate(form.pk)

        updated = PaymentLinkCheckoutFormService.activate(form.pk)

        assert updated.status == PaymentLinkCheckoutForm.Status.ACTIVE

    def test_deactivate_changes_active_form_to_inactive(self):
        form = self.create_form()

        updated = PaymentLinkCheckoutFormService.deactivate(form.pk)

        assert updated.status == PaymentLinkCheckoutForm.Status.INACTIVE

    def test_archive_changes_active_form_to_archived(self):
        form = self.create_form()

        updated = PaymentLinkCheckoutFormService.archive(form.pk)

        assert updated.status == PaymentLinkCheckoutForm.Status.ARCHIVED

    def test_restore_changes_archived_form_to_inactive(self):
        form = self.create_form()
        PaymentLinkCheckoutFormService.archive(form.pk)

        updated = PaymentLinkCheckoutFormService.restore(form.pk)

        assert updated.status == PaymentLinkCheckoutForm.Status.INACTIVE

    def test_restore_rejects_non_archived_form(self):
        form = self.create_form()

        with pytest.raises(ValidationError, match="Only archived forms"):
            PaymentLinkCheckoutFormService.restore(form.pk)

    def test_enable_sets_enabled_flag(self):
        form = self.create_form()
        PaymentLinkCheckoutFormService.disable(form.pk)

        updated = PaymentLinkCheckoutFormService.enable(form.pk)

        assert updated.is_enabled is True

    def test_enable_rejects_archived_form(self):
        form = self.create_form()
        PaymentLinkCheckoutFormService.archive(form.pk)

        with pytest.raises(ValidationError, match="cannot be enabled"):
            PaymentLinkCheckoutFormService.enable(form.pk)

    def test_disable_sets_enabled_flag_to_false(self):
        form = self.create_form()

        updated = PaymentLinkCheckoutFormService.disable(form.pk)

        assert updated.is_enabled is False

    def test_set_required_updates_required_flag(self):
        form = self.create_form()

        updated = PaymentLinkCheckoutFormService.set_required(
            form.pk,
            True,
        )

        assert updated.is_required is True

    @pytest.mark.parametrize("value", ["true", 1, None, [], {}])
    def test_set_required_rejects_non_boolean_values(self, value):
        form = self.create_form()

        with pytest.raises(ValidationError, match="boolean value"):
            PaymentLinkCheckoutFormService.set_required(
                form.pk,
                value,
            )

    def test_set_layout_updates_layout(self):
        form = self.create_form()

        updated = PaymentLinkCheckoutFormService.set_layout(
            form.pk,
            PaymentLinkCheckoutForm.Layout.TWO_COLUMN,
        )

        assert updated.layout == PaymentLinkCheckoutForm.Layout.TWO_COLUMN

    def test_set_layout_rejects_invalid_value(self):
        form = self.create_form()

        with pytest.raises(ValidationError, match="valid form layout"):
            PaymentLinkCheckoutFormService.set_layout(
                form.pk,
                "INVALID",
            )

    def test_set_submission_mode_updates_mode(self):
        form = self.create_form()

        updated = PaymentLinkCheckoutFormService.set_submission_mode(
            form.pk,
            PaymentLinkCheckoutForm.SubmissionMode.MULTI_STEP,
        )

        assert updated.submission_mode == (
            PaymentLinkCheckoutForm.SubmissionMode.MULTI_STEP
        )

    def test_set_submission_mode_rejects_invalid_value(self):
        form = self.create_form()

        with pytest.raises(ValidationError, match="valid submission mode"):
            PaymentLinkCheckoutFormService.set_submission_mode(
                form.pk,
                "INVALID",
            )

    def test_set_customer_edit_permission_updates_flag(self):
        form = self.create_form()

        updated = PaymentLinkCheckoutFormService.set_customer_edit_permission(
            form.pk,
            False,
        )

        assert updated.allow_customer_to_edit is False

    @pytest.mark.parametrize("value", ["false", 0, None, [], {}])
    def test_set_customer_edit_permission_rejects_non_boolean_values(self, value):
        form = self.create_form()

        with pytest.raises(ValidationError, match="boolean value"):
            PaymentLinkCheckoutFormService.set_customer_edit_permission(
                form.pk,
                value,
            )

    def test_configure_validation_updates_both_options(self):
        form = self.create_form()

        updated = PaymentLinkCheckoutFormService.configure_validation(
            form.pk,
            validate_on_blur=False,
            validate_on_submit=False,
        )

        assert updated.validate_on_blur is False
        assert updated.validate_on_submit is False

    def test_configure_validation_updates_only_supplied_option(self):
        form = self.create_form()

        updated = PaymentLinkCheckoutFormService.configure_validation(
            form.pk,
            validate_on_blur=False,
        )

        assert updated.validate_on_blur is False
        assert updated.validate_on_submit is True

    def test_configure_validation_rejects_empty_updates(self):
        form = self.create_form()

        with pytest.raises(
            ValidationError,
            match="At least one validation setting",
        ):
            PaymentLinkCheckoutFormService.configure_validation(form.pk)

    def test_configure_validation_rejects_non_boolean_values(self):
        form = self.create_form()

        with pytest.raises(ValidationError, match="boolean value"):
            PaymentLinkCheckoutFormService.configure_validation(
                form.pk,
                validate_on_blur="no",
            )

    def test_configure_presentation_updates_supported_options(self):
        form = self.create_form()

        updated = PaymentLinkCheckoutFormService.configure_presentation(
            form.pk,
            show_progress_indicator=False,
            submit_button_label="Pay now",
            success_message="Your payment was received.",
        )

        assert updated.show_progress_indicator is False
        assert updated.submit_button_label == "Pay now"
        assert updated.success_message == "Your payment was received."

    def test_configure_presentation_updates_only_supplied_option(self):
        form = self.create_form()

        updated = PaymentLinkCheckoutFormService.configure_presentation(
            form.pk,
            submit_button_label="Proceed",
        )

        assert updated.submit_button_label == "Proceed"
        assert updated.show_progress_indicator is True

    def test_configure_presentation_rejects_empty_updates(self):
        form = self.create_form()

        with pytest.raises(
            ValidationError,
            match="At least one presentation setting",
        ):
            PaymentLinkCheckoutFormService.configure_presentation(form.pk)

    def test_configure_presentation_rejects_non_boolean_progress_setting(self):
        form = self.create_form()

        with pytest.raises(ValidationError, match="boolean value"):
            PaymentLinkCheckoutFormService.configure_presentation(
                form.pk,
                show_progress_indicator="yes",
            )

    def test_update_settings_replaces_existing_settings(self):
        form = self.create_form(settings={"theme": "light"})

        updated = PaymentLinkCheckoutFormService.update_settings(
            form.pk,
            {"theme": "dark", "compact": True},
        )

        assert updated.settings == {
            "theme": "dark",
            "compact": True,
        }

    def test_update_settings_merges_when_requested(self):
        form = self.create_form(settings={"theme": "light", "compact": False})

        updated = PaymentLinkCheckoutFormService.update_settings(
            form.pk,
            {"compact": True, "show_labels": True},
            merge=True,
        )

        assert updated.settings == {
            "theme": "light",
            "compact": True,
            "show_labels": True,
        }

    def test_update_settings_rejects_non_dictionary(self):
        form = self.create_form()

        with pytest.raises(ValidationError, match="JSON object"):
            PaymentLinkCheckoutFormService.update_settings(
                form.pk,
                ["invalid"],
            )

    def test_update_metadata_replaces_existing_metadata(self):
        form = self.create_form(metadata={"source": "old"})

        updated = PaymentLinkCheckoutFormService.update_metadata(
            form.pk,
            {"source": "new", "campaign": "summer"},
        )

        assert updated.metadata == {
            "source": "new",
            "campaign": "summer",
        }

    def test_update_metadata_merges_when_requested(self):
        form = self.create_form(metadata={"source": "website"})

        updated = PaymentLinkCheckoutFormService.update_metadata(
            form.pk,
            {"campaign": "launch"},
            merge=True,
        )

        assert updated.metadata == {
            "source": "website",
            "campaign": "launch",
        }

    def test_update_metadata_rejects_non_dictionary(self):
        form = self.create_form()

        with pytest.raises(ValidationError, match="JSON object"):
            PaymentLinkCheckoutFormService.update_metadata(
                form.pk,
                "invalid",
            )

    def test_remove_metadata_keys_accepts_single_string(self):
        form = self.create_form(
            metadata={
                "source": "website",
                "campaign": "launch",
            }
        )

        updated = PaymentLinkCheckoutFormService.remove_metadata_keys(
            form.pk,
            "source",
        )

        assert updated.metadata == {"campaign": "launch"}

    def test_remove_metadata_keys_accepts_iterable(self):
        form = self.create_form(
            metadata={
                "source": "website",
                "campaign": "launch",
                "region": "west",
            }
        )

        updated = PaymentLinkCheckoutFormService.remove_metadata_keys(
            form.pk,
            ["source", "region"],
        )

        assert updated.metadata == {"campaign": "launch"}

    def test_remove_metadata_keys_ignores_missing_keys(self):
        form = self.create_form(metadata={"source": "website"})

        updated = PaymentLinkCheckoutFormService.remove_metadata_keys(
            form.pk,
            ["missing"],
        )

        assert updated.metadata == {"source": "website"}

    def test_remove_metadata_keys_rejects_empty_keys(self):
        form = self.create_form()

        with pytest.raises(ValidationError, match="At least one metadata key"):
            PaymentLinkCheckoutFormService.remove_metadata_keys(
                form.pk,
                [],
            )

    def test_remove_metadata_keys_rejects_non_string_keys(self):
        form = self.create_form()

        with pytest.raises(ValidationError, match="must be strings"):
            PaymentLinkCheckoutFormService.remove_metadata_keys(
                form.pk,
                ["valid", 123],
            )

    def test_remove_metadata_keys_rejects_non_iterable_input(self):
        form = self.create_form()

        with pytest.raises(ValidationError, match="iterable of strings"):
            PaymentLinkCheckoutFormService.remove_metadata_keys(
                form.pk,
                123,
            )

    def test_get_fields_returns_visible_active_fields_by_default(self):
        form = self.create_form()

        result = PaymentLinkCheckoutFormService.get_fields(form.pk)

        assert list(result) == []

    def test_get_fields_raises_for_unknown_form(self):
        with pytest.raises(PaymentLinkCheckoutForm.DoesNotExist):
            PaymentLinkCheckoutFormService.get_fields(
                "00000000-0000-0000-0000-000000000000",
            )

    def test_get_required_fields_returns_queryset(self):
        form = self.create_form()

        result = PaymentLinkCheckoutFormService.get_required_fields(form.pk)

        assert list(result) == []

    def test_get_required_fields_raises_for_unknown_form(self):
        with pytest.raises(PaymentLinkCheckoutForm.DoesNotExist):
            PaymentLinkCheckoutFormService.get_required_fields(
                "00000000-0000-0000-0000-000000000000",
            )

    def test_get_form_settings_returns_serializable_configuration(self):
        form = self.create_form(
            name="Billing details",
            description="Customer billing information.",
            settings={"show_country": True},
        )

        result = PaymentLinkCheckoutFormService.get_form_settings(form.pk)

        assert result == {
            "id": str(form.pk),
            "name": "Billing details",
            "description": "Customer billing information.",
            "status": PaymentLinkCheckoutForm.Status.ACTIVE,
            "enabled": True,
            "required": False,
            "layout": PaymentLinkCheckoutForm.Layout.SINGLE_COLUMN,
            "submission_mode": PaymentLinkCheckoutForm.SubmissionMode.INLINE,
            "submit_button_label": "Continue to payment",
            "success_message": "",
            "show_progress_indicator": True,
            "allow_customer_to_edit": True,
            "validate_on_blur": True,
            "validate_on_submit": True,
            "settings": {"show_country": True},
        }

    def test_get_form_settings_raises_for_unknown_form(self):
        with pytest.raises(PaymentLinkCheckoutForm.DoesNotExist):
            PaymentLinkCheckoutFormService.get_form_settings(
                "00000000-0000-0000-0000-000000000000",
            )

    def test_can_accept_submissions_returns_false_for_unknown_form(self):
        result = PaymentLinkCheckoutFormService.can_accept_submissions(
            "00000000-0000-0000-0000-000000000000",
        )

        assert result is False

    def test_can_accept_submissions_delegates_to_form_model(self):
        form = self.create_form()

        with patch.object(
            PaymentLinkCheckoutForm,
            "can_accept_submissions",
            return_value=True,
        ) as model_method:
            result = PaymentLinkCheckoutFormService.can_accept_submissions(
                form.pk,
            )

        assert result is True
        model_method.assert_called_once_with()

    def test_delete_form_removes_form_and_returns_its_id(self):
        form = self.create_form()
        form_id = form.pk

        result = PaymentLinkCheckoutFormService.delete_form(form_id)

        assert result == form_id
        assert not PaymentLinkCheckoutForm.objects.filter(pk=form_id).exists()

    def test_delete_form_rejects_form_outside_scope(self):
        form = self.create_form()

        with pytest.raises(PaymentLinkCheckoutForm.DoesNotExist):
            PaymentLinkCheckoutFormService.delete_form(
                form.pk,
                organization_id="00000000-0000-0000-0000-000000000001",
            )

    @pytest.mark.parametrize(
        ("method_name", "expected_status"),
        [
            ("get_active", PaymentLinkCheckoutForm.Status.ACTIVE),
            ("get_inactive", PaymentLinkCheckoutForm.Status.INACTIVE),
            ("get_archived", PaymentLinkCheckoutForm.Status.ARCHIVED),
        ],
    )
    def test_status_query_methods_delegate_to_selector(
        self,
        method_name,
        expected_status,
    ):
        expected = object()

        with patch.object(
            PaymentLinkCheckoutFormService.selector,
            method_name,
            return_value=expected,
        ) as selector_method:
            result = getattr(
                PaymentLinkCheckoutFormService,
                method_name,
            )(
                self.organization_id,
                self.context_id,
                limit=20,
            )

        assert result is expected
        selector_method.assert_called_once_with(
            organization_id=self.organization_id,
            context_id=self.context_id,
            limit=20,
        )

    @pytest.mark.parametrize(
        "method_name",
        [
            "get_enabled",
            "get_disabled",
            "get_accepting_submissions",
        ],
    )
    def test_availability_query_methods_delegate_to_selector(self, method_name):
        expected = object()

        with patch.object(
            PaymentLinkCheckoutFormService.selector,
            method_name,
            return_value=expected,
        ) as selector_method:
            result = getattr(
                PaymentLinkCheckoutFormService,
                method_name,
            )(
                self.organization_id,
                self.context_id,
                limit=15,
            )

        assert result is expected
        selector_method.assert_called_once_with(
            organization_id=self.organization_id,
            context_id=self.context_id,
            limit=15,
        )

    @pytest.mark.parametrize(
        "method_name",
        [
            "get_recent",
            "get_recent_active",
        ],
    )
    def test_recent_query_methods_delegate_to_selector(self, method_name):
        expected = object()

        with patch.object(
            PaymentLinkCheckoutFormService.selector,
            method_name,
            return_value=expected,
        ) as selector_method:
            result = getattr(
                PaymentLinkCheckoutFormService,
                method_name,
            )(
                self.organization_id,
                self.context_id,
                limit=5,
            )

        assert result is expected
        selector_method.assert_called_once_with(
            organization_id=self.organization_id,
            context_id=self.context_id,
            limit=5,
        )

    def test_get_recent_for_checkout_delegates_to_selector(self):
        expected = object()

        with patch.object(
            PaymentLinkCheckoutFormService.selector,
            "get_recent_for_checkout",
            return_value=expected,
        ) as selector_method:
            result = PaymentLinkCheckoutFormService.get_recent_for_checkout(
                self.checkout.pk,
                self.organization_id,
                self.context_id,
                limit=7,
            )

        assert result is expected
        selector_method.assert_called_once_with(
            self.checkout.pk,
            organization_id=self.organization_id,
            context_id=self.context_id,
            limit=7,
        )

    def test_get_recent_for_payment_link_delegates_to_selector(self):
        expected = object()

        with patch.object(
            PaymentLinkCheckoutFormService.selector,
            "get_recent_for_payment_link",
            return_value=expected,
        ) as selector_method:
            result = PaymentLinkCheckoutFormService.get_recent_for_payment_link(
                self.checkout.payment_link_id,
                self.organization_id,
                self.context_id,
                limit=7,
            )

        assert result is expected
        selector_method.assert_called_once_with(
            self.checkout.payment_link_id,
            organization_id=self.organization_id,
            context_id=self.context_id,
            limit=7,
        )

    def test_get_queryset_for_export_delegates_to_selector(self):
        expected = object()

        with patch.object(
            PaymentLinkCheckoutFormService.selector,
            "get_queryset_for_export",
            return_value=expected,
        ) as selector_method:
            result = PaymentLinkCheckoutFormService.get_queryset_for_export(
                self.organization_id,
                context_id=self.context_id,
                status=PaymentLinkCheckoutForm.Status.ACTIVE,
            )

        assert result is expected
        selector_method.assert_called_once_with(
            self.organization_id,
            context_id=self.context_id,
            status=PaymentLinkCheckoutForm.Status.ACTIVE,
        )

    def test_get_activity_summary_delegates_to_selector(self):
        expected = {"total": 1}

        with patch.object(
            PaymentLinkCheckoutFormService.selector,
            "get_activity_summary",
            return_value=expected,
        ) as selector_method:
            result = PaymentLinkCheckoutFormService.get_activity_summary(
                self.organization_id,
                self.context_id,
            )

        assert result == expected
        selector_method.assert_called_once_with(
            self.organization_id,
            context_id=self.context_id,
        )

    @pytest.mark.parametrize(
        "method_name",
        [
            "get_queryset_for_submission_review",
            "get_queryset_for_configuration_review",
            "get_queryset_for_field_review",
        ],
    )
    def test_review_query_methods_delegate_to_selector(self, method_name):
        expected = object()

        with patch.object(
            PaymentLinkCheckoutFormService.selector,
            method_name,
            return_value=expected,
        ) as selector_method:
            result = getattr(
                PaymentLinkCheckoutFormService,
                method_name,
            )(
                self.organization_id,
                self.context_id,
            )

        assert result is expected
        selector_method.assert_called_once_with(
            self.organization_id,
            context_id=self.context_id,
        )

    def test_mutation_methods_respect_organization_scope(self):
        form = self.create_form()

        with pytest.raises(PaymentLinkCheckoutForm.DoesNotExist):
            PaymentLinkCheckoutFormService.disable(
                form.pk,
                organization_id="00000000-0000-0000-0000-000000000001",
            )

        form.refresh_from_db()
        assert form.is_enabled is True

    def test_mutation_methods_respect_context_scope(self):
        form = self.create_form()

        with pytest.raises(PaymentLinkCheckoutForm.DoesNotExist):
            PaymentLinkCheckoutFormService.disable(
                form.pk,
                context_id="00000000-0000-0000-0000-000000000001",
            )

        form.refresh_from_db()
        assert form.is_enabled is True

    def test_update_settings_preserves_other_form_configuration(self):
        form = self.create_form(
            name="Original name",
            metadata={"source": "website"},
            settings={"theme": "light"},
        )

        updated = PaymentLinkCheckoutFormService.update_settings(
            form.pk,
            {"theme": "dark"},
        )

        assert updated.name == "Original name"
        assert updated.metadata == {"source": "website"}
        assert updated.settings == {"theme": "dark"}

    def test_update_metadata_preserves_other_form_configuration(self):
        form = self.create_form(
            name="Original name",
            settings={"theme": "light"},
            metadata={"source": "website"},
        )

        updated = PaymentLinkCheckoutFormService.update_metadata(
            form.pk,
            {"campaign": "launch"},
            merge=True,
        )

        assert updated.name == "Original name"
        assert updated.settings == {"theme": "light"}
        assert updated.metadata == {
            "source": "website",
            "campaign": "launch",
        }