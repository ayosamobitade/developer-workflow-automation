from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_links.models.checkout.payment_link_checkout_form import (
    PaymentLinkCheckoutForm,
)
from core.finance.payment_links.selectors.checkout.payment_link_checkout_form_selector import (
    PaymentLinkCheckoutFormSelector,
)


class PaymentLinkCheckoutFormService:
    """
    Business operations for payment link checkout forms.

    Enforces checkout ownership, tenant scope, form configuration rules,
    lifecycle transitions, and safe updates while delegating query
    construction to PaymentLinkCheckoutFormSelector.
    """

    model = PaymentLinkCheckoutForm
    selector = PaymentLinkCheckoutFormSelector

    UPDATABLE_FIELDS = {
        "name",
        "description",
        "status",
        "is_enabled",
        "is_required",
        "layout",
        "submission_mode",
        "submit_button_label",
        "success_message",
        "show_progress_indicator",
        "allow_customer_to_edit",
        "validate_on_blur",
        "validate_on_submit",
        "settings",
        "metadata",
    }

    STATUS_TRANSITIONS = {
        model.Status.ACTIVE: {
            model.Status.INACTIVE,
            model.Status.ARCHIVED,
        },
        model.Status.INACTIVE: {
            model.Status.ACTIVE,
            model.Status.ARCHIVED,
        },
        model.Status.ARCHIVED: set(),
    }

    @classmethod
    def get_by_id(
        cls,
        form_id,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.get_by_id(
            form_id,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_by_checkout(
        cls,
        checkout_id,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.get_by_checkout(
            checkout_id,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_by_payment_link(
        cls,
        payment_link_id,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.get_by_payment_link(
            payment_link_id,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_all(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        return cls.selector.get_all(
            organization_id=organization_id,
            context_id=context_id,
            limit=limit,
        )

    @classmethod
    def filter_forms(cls, **filters):
        return cls.selector.filter_forms(**filters)

    @classmethod
    def _get_locked_form(
        cls,
        form_id,
        organization_id=None,
        context_id=None,
    ):
        queryset = cls.model.objects.select_for_update().select_related(
            "checkout",
            "checkout__payment_link",
        )

        if organization_id is not None:
            queryset = queryset.filter(
                organization_id=organization_id,
            )

        if context_id is not None:
            queryset = queryset.filter(context_id=context_id)

        form = queryset.filter(pk=form_id).first()

        if form is None:
            raise cls.model.DoesNotExist(
                "The requested checkout form does not exist in this scope."
            )

        return form

    @classmethod
    def _get_checkout(
        cls,
        checkout,
        organization_id=None,
        context_id=None,
    ):
        from core.finance.payment_links.models.checkout.payment_link_checkout import (
            PaymentLinkCheckout,
        )

        if isinstance(checkout, PaymentLinkCheckout):
            checkout_instance = checkout
        else:
            checkout_instance = (
                PaymentLinkCheckout.objects.select_for_update()
                .select_related("payment_link")
                .filter(pk=checkout)
                .first()
            )

        if checkout_instance is None:
            raise ValidationError(
                {"checkout": "A valid payment link checkout is required."}
            )

        if (
            organization_id is not None
            and checkout_instance.organization_id != organization_id
        ):
            raise ValidationError(
                {
                    "checkout": (
                        "The checkout does not belong to the specified "
                        "organization."
                    )
                }
            )

        if (
            context_id is not None
            and checkout_instance.context_id != context_id
        ):
            raise ValidationError(
                {
                    "checkout": (
                        "The checkout does not belong to the specified "
                        "context."
                    )
                }
            )

        return checkout_instance

    @classmethod
    def _validate_checkout_scope(
        cls,
        checkout,
        organization_id=None,
        context_id=None,
    ):
        if organization_id is not None and (
            checkout.organization_id != organization_id
        ):
            raise ValidationError(
                {
                    "organization_id": (
                        "The organization must match the associated checkout."
                    )
                }
            )

        if context_id is not None and checkout.context_id != context_id:
            raise ValidationError(
                {
                    "context_id": (
                        "The context must match the associated checkout."
                    )
                }
            )

    @classmethod
    def _validate_form_scope(
        cls,
        form,
        organization_id=None,
        context_id=None,
    ):
        if organization_id is not None and (
            form.organization_id != organization_id
        ):
            raise ValidationError(
                {"organization_id": "The form is outside the requested scope."}
            )

        if context_id is not None and form.context_id != context_id:
            raise ValidationError(
                {"context_id": "The form is outside the requested scope."}
            )

    @classmethod
    def _validate_form_data(cls, form):
        form.full_clean()
        return form

    @classmethod
    def _save_validated(cls, form, *, update_fields=None):
        cls._validate_form_data(form)

        if update_fields is None:
            form.save()
        else:
            fields = set(update_fields)
            fields.update({"updated_at"})
            form.save(update_fields=fields)

        return form

    @classmethod
    @transaction.atomic
    def create_form(
        cls,
        checkout,
        *,
        organization_id=None,
        context_id=None,
        **data,
    ):
        """
        Create the single checkout form associated with a checkout.

        Organization and context identifiers are derived from the checkout.
        """
        checkout_instance = cls._get_checkout(
            checkout,
            organization_id=organization_id,
            context_id=context_id,
        )

        unsupported_fields = set(data) - cls.UPDATABLE_FIELDS
        if unsupported_fields:
            raise ValidationError(
                {
                    field: "This field cannot be supplied when creating a form."
                    for field in sorted(unsupported_fields)
                }
            )

        if cls.model.objects.filter(
            checkout_id=checkout_instance.pk,
        ).exists():
            raise ValidationError(
                {
                    "checkout": (
                        "A checkout form already exists for this checkout."
                    )
                }
            )

        form = cls.model(
            checkout=checkout_instance,
            organization_id=checkout_instance.organization_id,
            context_id=checkout_instance.context_id,
            **data,
        )

        try:
            return cls._save_validated(form)
        except IntegrityError as exc:
            raise ValidationError(
                {
                    "checkout": (
                        "A checkout form already exists for this checkout."
                    )
                }
            ) from exc

    @classmethod
    @transaction.atomic
    def update_form(
        cls,
        form_id,
        *,
        organization_id=None,
        context_id=None,
        **updates,
    ):
        """
        Update supported configuration fields on an existing form.
        """
        form = cls._get_locked_form(
            form_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        cls._validate_form_scope(
            form,
            organization_id=organization_id,
            context_id=context_id,
        )

        unsupported_fields = set(updates) - cls.UPDATABLE_FIELDS
        if unsupported_fields:
            raise ValidationError(
                {
                    field: "This field cannot be updated through this service."
                    for field in sorted(unsupported_fields)
                }
            )

        if not updates:
            return form

        for field_name, value in updates.items():
            setattr(form, field_name, value)

        return cls._save_validated(
            form,
            update_fields=set(updates),
        )

    @classmethod
    @transaction.atomic
    def set_status(
        cls,
        form_id,
        status,
        *,
        organization_id=None,
        context_id=None,
        allow_transition=True,
    ):
        form = cls._get_locked_form(
            form_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        if status not in cls.model.Status.values:
            raise ValidationError(
                {"status": "Select a valid form status."}
            )

        if allow_transition and status != form.status:
            allowed_statuses = cls.STATUS_TRANSITIONS.get(
                form.status,
                set(),
            )

            if status not in allowed_statuses:
                raise ValidationError(
                    {
                        "status": (
                            f"Transition from {form.status} to {status} "
                            "is not allowed."
                        )
                    }
                )

        form.status = status
        return cls._save_validated(
            form,
            update_fields={"status"},
        )

    @classmethod
    @transaction.atomic
    def activate(
        cls,
        form_id,
        *,
        organization_id=None,
        context_id=None,
    ):
        return cls.set_status(
            form_id,
            cls.model.Status.ACTIVE,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    @transaction.atomic
    def deactivate(
        cls,
        form_id,
        *,
        organization_id=None,
        context_id=None,
    ):
        return cls.set_status(
            form_id,
            cls.model.Status.INACTIVE,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    @transaction.atomic
    def archive(
        cls,
        form_id,
        *,
        organization_id=None,
        context_id=None,
    ):
        return cls.set_status(
            form_id,
            cls.model.Status.ARCHIVED,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    @transaction.atomic
    def restore(
        cls,
        form_id,
        *,
        organization_id=None,
        context_id=None,
    ):
        form = cls._get_locked_form(
            form_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        if form.status != cls.model.Status.ARCHIVED:
            raise ValidationError(
                {"status": "Only archived forms can be restored."}
            )

        form.status = cls.model.Status.INACTIVE
        return cls._save_validated(
            form,
            update_fields={"status"},
        )

    @classmethod
    @transaction.atomic
    def enable(
        cls,
        form_id,
        *,
        organization_id=None,
        context_id=None,
    ):
        form = cls._get_locked_form(
            form_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        if form.status == cls.model.Status.ARCHIVED:
            raise ValidationError(
                {"status": "An archived form cannot be enabled."}
            )

        form.is_enabled = True
        return cls._save_validated(
            form,
            update_fields={"is_enabled"},
        )

    @classmethod
    @transaction.atomic
    def disable(
        cls,
        form_id,
        *,
        organization_id=None,
        context_id=None,
    ):
        form = cls._get_locked_form(
            form_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        form.is_enabled = False
        return cls._save_validated(
            form,
            update_fields={"is_enabled"},
        )

    @classmethod
    @transaction.atomic
    def set_required(
        cls,
        form_id,
        is_required,
        *,
        organization_id=None,
        context_id=None,
    ):
        if not isinstance(is_required, bool):
            raise ValidationError(
                {"is_required": "A boolean value is required."}
            )

        form = cls._get_locked_form(
            form_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        form.is_required = is_required
        return cls._save_validated(
            form,
            update_fields={"is_required"},
        )

    @classmethod
    @transaction.atomic
    def set_layout(
        cls,
        form_id,
        layout,
        *,
        organization_id=None,
        context_id=None,
    ):
        if layout not in cls.model.Layout.values:
            raise ValidationError(
                {"layout": "Select a valid form layout."}
            )

        form = cls._get_locked_form(
            form_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        form.layout = layout
        return cls._save_validated(
            form,
            update_fields={"layout"},
        )

    @classmethod
    @transaction.atomic
    def set_submission_mode(
        cls,
        form_id,
        submission_mode,
        *,
        organization_id=None,
        context_id=None,
    ):
        if submission_mode not in cls.model.SubmissionMode.values:
            raise ValidationError(
                {"submission_mode": "Select a valid submission mode."}
            )

        form = cls._get_locked_form(
            form_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        form.submission_mode = submission_mode
        return cls._save_validated(
            form,
            update_fields={"submission_mode"},
        )

    @classmethod
    @transaction.atomic
    def set_customer_edit_permission(
        cls,
        form_id,
        allow_customer_to_edit,
        *,
        organization_id=None,
        context_id=None,
    ):
        if not isinstance(allow_customer_to_edit, bool):
            raise ValidationError(
                {
                    "allow_customer_to_edit": (
                        "A boolean value is required."
                    )
                }
            )

        form = cls._get_locked_form(
            form_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        form.allow_customer_to_edit = allow_customer_to_edit
        return cls._save_validated(
            form,
            update_fields={"allow_customer_to_edit"},
        )

    @classmethod
    @transaction.atomic
    def configure_validation(
        cls,
        form_id,
        *,
        validate_on_blur=None,
        validate_on_submit=None,
        organization_id=None,
        context_id=None,
    ):
        updates = {}

        if validate_on_blur is not None:
            if not isinstance(validate_on_blur, bool):
                raise ValidationError(
                    {"validate_on_blur": "A boolean value is required."}
                )
            updates["validate_on_blur"] = validate_on_blur

        if validate_on_submit is not None:
            if not isinstance(validate_on_submit, bool):
                raise ValidationError(
                    {"validate_on_submit": "A boolean value is required."}
                )
            updates["validate_on_submit"] = validate_on_submit

        if not updates:
            raise ValidationError(
                "At least one validation setting must be supplied."
            )

        return cls.update_form(
            form_id,
            organization_id=organization_id,
            context_id=context_id,
            **updates,
        )

    @classmethod
    @transaction.atomic
    def configure_presentation(
        cls,
        form_id,
        *,
        show_progress_indicator=None,
        submit_button_label=None,
        success_message=None,
        organization_id=None,
        context_id=None,
    ):
        updates = {}

        if show_progress_indicator is not None:
            if not isinstance(show_progress_indicator, bool):
                raise ValidationError(
                    {
                        "show_progress_indicator": (
                            "A boolean value is required."
                        )
                    }
                )
            updates["show_progress_indicator"] = show_progress_indicator

        if submit_button_label is not None:
            updates["submit_button_label"] = submit_button_label

        if success_message is not None:
            updates["success_message"] = success_message

        if not updates:
            raise ValidationError(
                "At least one presentation setting must be supplied."
            )

        return cls.update_form(
            form_id,
            organization_id=organization_id,
            context_id=context_id,
            **updates,
        )

    @classmethod
    @transaction.atomic
    def update_settings(
        cls,
        form_id,
        settings,
        *,
        merge=False,
        organization_id=None,
        context_id=None,
    ):
        if not isinstance(settings, dict):
            raise ValidationError(
                {"settings": "Settings must be a valid JSON object."}
            )

        form = cls._get_locked_form(
            form_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        if merge:
            current_settings = dict(form.settings or {})
            current_settings.update(settings)
            form.settings = current_settings
        else:
            form.settings = dict(settings)

        return cls._save_validated(
            form,
            update_fields={"settings"},
        )

    @classmethod
    @transaction.atomic
    def update_metadata(
        cls,
        form_id,
        metadata,
        *,
        merge=False,
        organization_id=None,
        context_id=None,
    ):
        if not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": "Metadata must be a valid JSON object."}
            )

        form = cls._get_locked_form(
            form_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        if merge:
            current_metadata = dict(form.metadata or {})
            current_metadata.update(metadata)
            form.metadata = current_metadata
        else:
            form.metadata = dict(metadata)

        return cls._save_validated(
            form,
            update_fields={"metadata"},
        )

    @classmethod
    @transaction.atomic
    def remove_metadata_keys(
        cls,
        form_id,
        keys,
        *,
        organization_id=None,
        context_id=None,
    ):
        if isinstance(keys, str):
            normalized_keys = (keys,) if keys else ()
        else:
            try:
                normalized_keys = tuple(key for key in keys if key)
            except TypeError as exc:
                raise ValidationError(
                    {"keys": "Expected a string or iterable of strings."}
                ) from exc

        if not normalized_keys:
            raise ValidationError(
                {"keys": "At least one metadata key is required."}
            )

        if not all(isinstance(key, str) for key in normalized_keys):
            raise ValidationError(
                {"keys": "Metadata keys must be strings."}
            )

        form = cls._get_locked_form(
            form_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        metadata = dict(form.metadata or {})
        for key in normalized_keys:
            metadata.pop(key, None)

        form.metadata = metadata
        return cls._save_validated(
            form,
            update_fields={"metadata"},
        )

    @classmethod
    def get_fields(
        cls,
        form_id,
        *,
        include_inactive=False,
        organization_id=None,
        context_id=None,
    ):
        form = cls.get_by_id(
            form_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        if form is None:
            raise cls.model.DoesNotExist(
                "The requested checkout form does not exist in this scope."
            )

        return form.get_fields(include_inactive=include_inactive)

    @classmethod
    def get_required_fields(
        cls,
        form_id,
        *,
        organization_id=None,
        context_id=None,
    ):
        form = cls.get_by_id(
            form_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        if form is None:
            raise cls.model.DoesNotExist(
                "The requested checkout form does not exist in this scope."
            )

        return form.get_required_fields()

    @classmethod
    def get_form_settings(
        cls,
        form_id,
        *,
        organization_id=None,
        context_id=None,
    ):
        form = cls.get_by_id(
            form_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        if form is None:
            raise cls.model.DoesNotExist(
                "The requested checkout form does not exist in this scope."
            )

        return form.get_form_settings()

    @classmethod
    def can_accept_submissions(
        cls,
        form_id,
        *,
        organization_id=None,
        context_id=None,
    ):
        form = cls.get_by_id(
            form_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        if form is None:
            return False

        return form.can_accept_submissions()

    @classmethod
    @transaction.atomic
    def delete_form(
        cls,
        form_id,
        *,
        organization_id=None,
        context_id=None,
    ):
        form = cls._get_locked_form(
            form_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        form_id = form.pk
        form.delete()
        return form_id

    @classmethod
    def get_active(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        return cls.selector.get_active(
            organization_id=organization_id,
            context_id=context_id,
            limit=limit,
        )

    @classmethod
    def get_inactive(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        return cls.selector.get_inactive(
            organization_id=organization_id,
            context_id=context_id,
            limit=limit,
        )

    @classmethod
    def get_archived(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        return cls.selector.get_archived(
            organization_id=organization_id,
            context_id=context_id,
            limit=limit,
        )

    @classmethod
    def get_enabled(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        return cls.selector.get_enabled(
            organization_id=organization_id,
            context_id=context_id,
            limit=limit,
        )

    @classmethod
    def get_disabled(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        return cls.selector.get_disabled(
            organization_id=organization_id,
            context_id=context_id,
            limit=limit,
        )

    @classmethod
    def get_accepting_submissions(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=None,
    ):
        return cls.selector.get_accepting_submissions(
            organization_id=organization_id,
            context_id=context_id,
            limit=limit,
        )

    @classmethod
    def get_recent(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=10,
    ):
        return cls.selector.get_recent(
            organization_id=organization_id,
            context_id=context_id,
            limit=limit,
        )

    @classmethod
    def get_recent_active(
        cls,
        organization_id=None,
        context_id=None,
        *,
        limit=10,
    ):
        return cls.selector.get_recent_active(
            organization_id=organization_id,
            context_id=context_id,
            limit=limit,
        )

    @classmethod
    def get_recent_for_checkout(
        cls,
        checkout_id,
        organization_id=None,
        context_id=None,
        *,
        limit=10,
    ):
        return cls.selector.get_recent_for_checkout(
            checkout_id,
            organization_id=organization_id,
            context_id=context_id,
            limit=limit,
        )

    @classmethod
    def get_recent_for_payment_link(
        cls,
        payment_link_id,
        organization_id=None,
        context_id=None,
        *,
        limit=10,
    ):
        return cls.selector.get_recent_for_payment_link(
            payment_link_id,
            organization_id=organization_id,
            context_id=context_id,
            limit=limit,
        )

    @classmethod
    def get_queryset_for_export(
        cls,
        organization_id,
        context_id=None,
        **filters,
    ):
        return cls.selector.get_queryset_for_export(
            organization_id,
            context_id=context_id,
            **filters,
        )

    @classmethod
    def get_activity_summary(cls, organization_id, context_id=None):
        return cls.selector.get_activity_summary(
            organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_queryset_for_submission_review(
        cls,
        organization_id,
        context_id=None,
    ):
        return cls.selector.get_queryset_for_submission_review(
            organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_queryset_for_configuration_review(
        cls,
        organization_id,
        context_id=None,
    ):
        return cls.selector.get_queryset_for_configuration_review(
            organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_queryset_for_field_review(
        cls,
        organization_id,
        context_id=None,
    ):
        return cls.selector.get_queryset_for_field_review(
            organization_id,
            context_id=context_id,
        )