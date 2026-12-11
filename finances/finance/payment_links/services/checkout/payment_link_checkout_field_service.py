from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Max

from core.finance.payment_links.models.checkout.payment_link_checkout_field import (
    PaymentLinkCheckoutField,
)
from core.finance.payment_links.selectors.checkout.payment_link_checkout_field_selector import (
    PaymentLinkCheckoutFieldSelector,
)


class PaymentLinkCheckoutFieldService:
    """
    Business operations for payment link checkout fields.

    The service owns field creation, updates, lifecycle transitions, ordering,
    and deletion. Query construction and retrieval are delegated to the
    corresponding selector.
    """

    model = PaymentLinkCheckoutField
    selector = PaymentLinkCheckoutFieldSelector

    @classmethod
    def get_by_id(
        cls,
        field_id,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.get_by_id(
            field_id=field_id,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_by_form(
        cls,
        form_id,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.get_by_form(
            form_id=form_id,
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
            checkout_id=checkout_id,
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
            payment_link_id=payment_link_id,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_by_field_key(
        cls,
        form_id,
        field_key,
        organization_id=None,
        context_id=None,
    ):
        return cls.selector.get_by_field_key(
            form_id=form_id,
            field_key=field_key,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def get_all(cls, organization_id=None, context_id=None):
        return cls.selector.get_all(
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    def filter_fields(cls, **filters):
        return cls.selector.filter_fields(**filters)

    @classmethod
    def _get_locked_field(
        cls,
        field_id,
        organization_id=None,
        context_id=None,
    ):
        queryset = cls.selector._scope_queryset(
            cls.model.objects.select_for_update().select_related("form"),
            organization_id,
            context_id,
        )

        field = queryset.filter(pk=field_id).first()
        if field is None:
            raise cls.model.DoesNotExist(
                "The requested checkout field does not exist."
            )

        return field

    @classmethod
    def _validate_form_scope(
        cls,
        form,
        organization_id=None,
        context_id=None,
    ):
        if form is None or not getattr(form, "pk", None):
            raise ValidationError(
                {"form": "A saved checkout form is required."}
            )

        if organization_id is not None:
            if form.organization_id != organization_id:
                raise ValidationError(
                    {
                        "organization_id": (
                            "The checkout form does not belong to this "
                            "organization."
                        )
                    }
                )

        if context_id is not None and form.context_id != context_id:
            raise ValidationError(
                {
                    "context_id": (
                        "The checkout form does not belong to this context."
                    )
                }
            )

    @classmethod
    def _validate_field_scope(
        cls,
        field,
        organization_id=None,
        context_id=None,
    ):
        if organization_id is not None:
            if field.organization_id != organization_id:
                raise ValidationError(
                    {
                        "organization_id": (
                            "The checkout field does not belong to this "
                            "organization."
                        )
                    }
                )

        if context_id is not None and field.context_id != context_id:
            raise ValidationError(
                {
                    "context_id": (
                        "The checkout field does not belong to this context."
                    )
                }
            )

    @classmethod
    def _save_validated(cls, field):
        field.full_clean()
        field.save()
        return field

    @classmethod
    @transaction.atomic
    def create_field(
        cls,
        *,
        form,
        name,
        label,
        field_key,
        organization_id=None,
        context_id=None,
        **attributes,
    ):
        """
        Create a checkout field after validating its form and configuration.

        Organization and context are derived from the associated form by the
        model's save method. Optional scope arguments are used to verify that
        the form belongs to the expected tenant.
        """
        cls._validate_form_scope(
            form=form,
            organization_id=organization_id,
            context_id=context_id,
        )

        field = cls.model(
            form=form,
            name=name,
            label=label,
            field_key=field_key,
            organization_id=form.organization_id,
            context_id=form.context_id,
            **attributes,
        )

        return cls._save_validated(field)

    @classmethod
    @transaction.atomic
    def update_field(
        cls,
        field_id,
        *,
        organization_id=None,
        context_id=None,
        **changes,
    ):
        """
        Update a checkout field while preserving its tenant and form scope.

        Primary-key, relationship, and tenant-scope fields cannot be changed
        through this operation.
        """
        if not changes:
            raise ValidationError(
                {"field": "At least one field attribute must be provided."}
            )

        protected_fields = {
            "id",
            "pk",
            "form",
            "form_id",
            "organization_id",
            "context_id",
            "created_at",
            "updated_at",
        }

        invalid_fields = protected_fields.intersection(changes)
        if invalid_fields:
            raise ValidationError(
                {
                    "field": (
                        "These attributes cannot be changed through the "
                        "field update operation: "
                        + ", ".join(sorted(invalid_fields))
                    )
                }
            )

        field = cls._get_locked_field(
            field_id=field_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        for attribute, value in changes.items():
            if not hasattr(field, attribute):
                raise ValidationError(
                    {attribute: "Unknown checkout field attribute."}
                )

            setattr(field, attribute, value)

        return cls._save_validated(field)

    @classmethod
    @transaction.atomic
    def set_status(
        cls,
        field_id,
        status,
        *,
        organization_id=None,
        context_id=None,
    ):
        """Set a field's lifecycle status."""
        if status not in cls.model.Status.values:
            raise ValidationError(
                {"status": "Select a valid checkout field status."}
            )

        field = cls._get_locked_field(
            field_id=field_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        if field.status == status:
            return field

        field.status = status
        return cls._save_validated(field)

    @classmethod
    @transaction.atomic
    def activate_field(
        cls,
        field_id,
        *,
        organization_id=None,
        context_id=None,
    ):
        return cls.set_status(
            field_id=field_id,
            status=cls.model.Status.ACTIVE,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    @transaction.atomic
    def deactivate_field(
        cls,
        field_id,
        *,
        organization_id=None,
        context_id=None,
    ):
        return cls.set_status(
            field_id=field_id,
            status=cls.model.Status.INACTIVE,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    @transaction.atomic
    def archive_field(
        cls,
        field_id,
        *,
        organization_id=None,
        context_id=None,
    ):
        return cls.set_status(
            field_id=field_id,
            status=cls.model.Status.ARCHIVED,
            organization_id=organization_id,
            context_id=context_id,
        )

    @classmethod
    @transaction.atomic
    def delete_field(
        cls,
        field_id,
        *,
        organization_id=None,
        context_id=None,
    ):
        """Delete a field after verifying its tenant scope."""
        field = cls._get_locked_field(
            field_id=field_id,
            organization_id=organization_id,
            context_id=context_id,
        )
        field.delete()

    @classmethod
    @transaction.atomic
    def set_visibility(
        cls,
        field_id,
        is_visible,
        *,
        organization_id=None,
        context_id=None,
    ):
        if not isinstance(is_visible, bool):
            raise ValidationError(
                {"is_visible": "Visibility must be a boolean value."}
            )

        return cls.update_field(
            field_id,
            organization_id=organization_id,
            context_id=context_id,
            is_visible=is_visible,
        )

    @classmethod
    @transaction.atomic
    def set_required(
        cls,
        field_id,
        is_required,
        *,
        organization_id=None,
        context_id=None,
    ):
        if not isinstance(is_required, bool):
            raise ValidationError(
                {"is_required": "Required state must be a boolean value."}
            )

        return cls.update_field(
            field_id,
            organization_id=organization_id,
            context_id=context_id,
            is_required=is_required,
        )

    @classmethod
    @transaction.atomic
    def set_customer_editable(
        cls,
        field_id,
        is_customer_editable,
        *,
        organization_id=None,
        context_id=None,
    ):
        if not isinstance(is_customer_editable, bool):
            raise ValidationError(
                {
                    "is_customer_editable": (
                        "Customer-editable state must be a boolean value."
                    )
                }
            )

        return cls.update_field(
            field_id,
            organization_id=organization_id,
            context_id=context_id,
            is_customer_editable=is_customer_editable,
        )

    @classmethod
    @transaction.atomic
    def change_field_type(
        cls,
        field_id,
        field_type,
        *,
        options=None,
        allowed_extensions=None,
        max_file_size_mb=None,
        organization_id=None,
        context_id=None,
    ):
        """
        Change a field's input type and its type-specific configuration.

        Selection types require valid options. File-specific settings are
        cleared when changing away from the file input type.
        """
        if field_type not in cls.model.FieldType.values:
            raise ValidationError(
                {"field_type": "Select a valid checkout field type."}
            )

        changes = {"field_type": field_type}

        selection_types = {
            cls.model.FieldType.SELECT,
            cls.model.FieldType.RADIO,
            cls.model.FieldType.MULTI_SELECT,
        }

        if field_type in selection_types:
            if options is None:
                raise ValidationError(
                    {
                        "options": (
                            "Options are required when changing to a "
                            "selection field."
                        )
                    }
                )
            changes["options"] = options
        else:
            changes["options"] = []

        if field_type == cls.model.FieldType.FILE:
            if allowed_extensions is not None:
                changes["allowed_extensions"] = allowed_extensions
            if max_file_size_mb is not None:
                changes["max_file_size_mb"] = max_file_size_mb
        else:
            changes["allowed_extensions"] = []
            changes["max_file_size_mb"] = None

        return cls.update_field(
            field_id,
            organization_id=organization_id,
            context_id=context_id,
            **changes,
        )

    @classmethod
    @transaction.atomic
    def reorder_fields(
        cls,
        form_id,
        field_positions,
        *,
        organization_id=None,
        context_id=None,
    ):
        """
        Assign positions to fields belonging to one checkout form.

        field_positions must be a mapping of field IDs to non-negative integer
        positions. Every referenced field must belong to the specified form
        and tenant scope.
        """
        if not hasattr(field_positions, "items"):
            raise ValidationError(
                {
                    "field_positions": (
                        "Field positions must be provided as a mapping."
                    )
                }
            )

        if not field_positions:
            return []

        normalized_positions = {}
        for field_id, position in field_positions.items():
            if (
                isinstance(position, bool)
                or not isinstance(position, int)
                or position < 0
            ):
                raise ValidationError(
                    {
                        "field_positions": (
                            "Every field position must be a non-negative "
                            "integer."
                        )
                    }
                )

            normalized_positions[field_id] = position

        queryset = cls.selector._scope_queryset(
            cls.model.objects.select_for_update().filter(
                form_id=form_id,
            ),
            organization_id,
            context_id,
        )

        fields = list(queryset.filter(pk__in=normalized_positions))
        fields_by_id = {field.pk: field for field in fields}

        missing_ids = set(normalized_positions) - set(fields_by_id)
        if missing_ids:
            raise ValidationError(
                {
                    "field_positions": (
                        "One or more fields do not belong to the specified "
                        "form or tenant scope."
                    )
                }
            )

        updated_fields = []
        for field_id, position in normalized_positions.items():
            field = fields_by_id[field_id]
            if field.position != position:
                field.position = position
                field.full_clean()
                field.save(update_fields=["position", "updated_at"])
            updated_fields.append(field)

        return sorted(
            updated_fields,
            key=lambda field: (field.position, field.created_at),
        )

    @classmethod
    @transaction.atomic
    def move_field(
        cls,
        field_id,
        position,
        *,
        organization_id=None,
        context_id=None,
    ):
        """Move a field to a specified non-negative position."""
        if (
            isinstance(position, bool)
            or not isinstance(position, int)
            or position < 0
        ):
            raise ValidationError(
                {"position": "Position must be a non-negative integer."}
            )

        field = cls._get_locked_field(
            field_id=field_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        if field.position == position:
            return field

        field.position = position
        return cls._save_validated(field)

    @classmethod
    @transaction.atomic
    def append_field(
        cls,
        *,
        form,
        name,
        label,
        field_key,
        organization_id=None,
        context_id=None,
        **attributes,
    ):
        """Create a field at the next available position in its form."""
        cls._validate_form_scope(
            form=form,
            organization_id=organization_id,
            context_id=context_id,
        )

        last_position = (
            cls.model.objects.select_for_update()
            .filter(form=form)
            .aggregate(max_position=Max("position"))["max_position"]
        )

        attributes.setdefault(
            "position",
            0 if last_position is None else last_position + 1,
        )

        return cls.create_field(
            form=form,
            name=name,
            label=label,
            field_key=field_key,
            organization_id=organization_id,
            context_id=context_id,
            **attributes,
        )

    @classmethod
    @transaction.atomic
    def bulk_set_status(
        cls,
        field_ids,
        status,
        *,
        organization_id,
        context_id=None,
    ):
        """
        Apply a lifecycle status to multiple fields within one organization.

        Each field is validated and saved individually so model validation
        and save-time tenant synchronization are preserved.
        """
        if status not in cls.model.Status.values:
            raise ValidationError(
                {"status": "Select a valid checkout field status."}
            )

        field_ids = cls._normalize_ids(field_ids)
        if not field_ids:
            return []

        queryset = cls.selector._scope_queryset(
            cls.model.objects.select_for_update().select_related("form"),
            organization_id,
            context_id,
        )

        fields = list(queryset.filter(pk__in=field_ids))
        fields_by_id = {field.pk: field for field in fields}

        if len(fields_by_id) != len(set(field_ids)):
            raise ValidationError(
                {
                    "field_ids": (
                        "One or more checkout fields do not belong to the "
                        "specified organization or context."
                    )
                }
            )

        updated_fields = []
        for field_id in field_ids:
            field = fields_by_id[field_id]
            if field.status != status:
                field.status = status
                cls._save_validated(field)
            updated_fields.append(field)

        return updated_fields

    @staticmethod
    def _normalize_ids(field_ids):
        if field_ids is None:
            return []

        if isinstance(field_ids, (str, bytes)):
            field_ids = [field_ids]

        try:
            values = list(field_ids)
        except TypeError as exc:
            raise ValidationError(
                {"field_ids": "Expected an iterable of field IDs."}
            ) from exc

        if len(values) != len(set(values)):
            raise ValidationError(
                {"field_ids": "Duplicate field IDs are not allowed."}
            )

        return values

    @classmethod
    def get_active_fields_for_form(
        cls,
        form_id,
        organization_id=None,
        context_id=None,
    ):
        """Return active fields for a form in display order."""
        return cls.selector.get_by_form(
            form_id=form_id,
            organization_id=organization_id,
            context_id=context_id,
        ).filter(
            status=cls.model.Status.ACTIVE,
        ).order_by("position", "created_at")

    @classmethod
    def get_visible_fields_for_form(
        cls,
        form_id,
        organization_id=None,
        context_id=None,
    ):
        """Return active and visible fields for customer-facing checkout."""
        return cls.get_active_fields_for_form(
            form_id=form_id,
            organization_id=organization_id,
            context_id=context_id,
        ).filter(is_visible=True)

    @classmethod
    def get_required_fields_for_form(
        cls,
        form_id,
        organization_id=None,
        context_id=None,
    ):
        """Return active required fields for a checkout form."""
        return cls.get_active_fields_for_form(
            form_id=form_id,
            organization_id=organization_id,
            context_id=context_id,
        ).filter(is_required=True)

    @classmethod
    def get_customer_editable_fields_for_form(
        cls,
        form_id,
        organization_id=None,
        context_id=None,
    ):
        """Return active fields customers are permitted to edit."""
        return cls.get_active_fields_for_form(
            form_id=form_id,
            organization_id=organization_id,
            context_id=context_id,
        ).filter(
            is_customer_editable=True,
            is_read_only=False,
        )

    @classmethod
    def get_field_settings(
        cls,
        field_id,
        organization_id=None,
        context_id=None,
    ):
        """Return the public configuration representation of a field."""
        field = cls.get_by_id(
            field_id=field_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        if field is None:
            return None

        return field.get_field_settings()

    @classmethod
    def get_form_field_settings(
        cls,
        form_id,
        organization_id=None,
        context_id=None,
        *,
        visible_only=False,
        active_only=True,
    ):
        """Return ordered field settings for a checkout form."""
        queryset = cls.selector.get_by_form(
            form_id=form_id,
            organization_id=organization_id,
            context_id=context_id,
        )

        if active_only:
            queryset = queryset.filter(status=cls.model.Status.ACTIVE)

        if visible_only:
            queryset = queryset.filter(is_visible=True)

        return [
            field.get_field_settings()
            for field in queryset.order_by("position", "created_at")
        ]

    @classmethod
    def get_queryset_for_export(
        cls,
        organization_id,
        context_id=None,
        **filters,
    ):
        return cls.selector.get_queryset_for_export(
            organization_id=organization_id,
            context_id=context_id,
            **filters,
        )

    @classmethod
    def get_activity_summary(cls, organization_id, context_id=None):
        return cls.selector.get_activity_summary(
            organization_id=organization_id,
            context_id=context_id,
        )