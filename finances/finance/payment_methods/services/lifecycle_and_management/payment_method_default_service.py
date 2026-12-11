from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import QuerySet

from core.finance.payment_methods.models.lifecycle_and_management.payment_method_default import (
    PaymentMethodDefault,
)
from core.finance.payment_methods.selectors.lifecycle_and_management.payment_method_default_selector import (
    get_active_payment_method_default_for_owner,
    get_payment_method_default_by_id,
    get_payment_method_defaults_for_owner,
)


def _resolve_owner_reference(owner):
    """
    Resolve a model instance into its generic owner reference.

    Returns the ContentType and string representation of the owner's primary
    key. Unsaved objects and values that are not model instances are rejected.
    """
    if owner is None or not hasattr(owner, "_meta"):
        raise ValidationError(
            {"owner": "A valid persisted owner model instance is required."}
        )

    if owner.pk is None:
        raise ValidationError(
            {"owner": "The owner must be saved before configuring a default."}
        )

    return (
        ContentType.objects.get_for_model(owner, for_concrete_model=True),
        str(owner.pk),
    )


def _validate_ownership_for_owner(
    *,
    owner_content_type,
    owner_object_id,
    payment_method_owner,
    payment_method,
):
    """Validate that an ownership record belongs to the requested owner."""
    if payment_method_owner is None:
        raise ValidationError(
            {"payment_method_owner": "A payment method ownership record is required."}
        )

    if payment_method_owner.owner_content_type_id != owner_content_type.pk:
        raise ValidationError(
            {
                "payment_method_owner": (
                    "The ownership record must belong to the specified owner."
                )
            }
        )

    if payment_method_owner.owner_object_id != owner_object_id:
        raise ValidationError(
            {
                "payment_method_owner": (
                    "The ownership record must belong to the specified owner."
                )
            }
        )

    if payment_method_owner.status != payment_method_owner.Status.ACTIVE:
        raise ValidationError(
            {
                "payment_method_owner": (
                    "Only an active ownership record can be used "
                    "for a default payment method."
                )
            }
        )

    if payment_method_owner.payment_method_id != payment_method.pk:
        raise ValidationError(
            {
                "payment_method": (
                    "The selected payment method must match the "
                    "payment method in the ownership record."
                )
            }
        )

    if not payment_method_owner.is_current:
        raise ValidationError(
            {
                "payment_method_owner": (
                    "The ownership relationship is no longer current."
                )
            }
        )

    if not payment_method.is_available:
        raise ValidationError(
            {
                "payment_method": (
                    "Only an available payment method can be selected "
                    "as an active default."
                )
            }
        )


def _deactivate_existing_defaults(
    *,
    owner_content_type,
    owner_object_id,
    exclude_default_id=None,
):
    """
    Deactivate existing active defaults for an owner.

    The caller should execute this operation inside a database transaction.
    """
    queryset = PaymentMethodDefault.objects.select_for_update().filter(
        owner_content_type=owner_content_type,
        owner_object_id=owner_object_id,
        is_active=True,
    )

    if exclude_default_id is not None:
        queryset = queryset.exclude(pk=exclude_default_id)

    updated_count = queryset.update(is_active=False)

    return updated_count


@transaction.atomic
def create_payment_method_default(
    *,
    owner,
    payment_method_owner,
    payment_method,
    notes="",
    metadata=None,
    is_active=True,
):
    """
    Create a payment method default for a persisted owner.

    When creating an active default, any existing active default for that
    owner is deactivated in the same transaction. If validation or creation
    fails, the transaction is rolled back and the previous default remains
    active.
    """
    owner_content_type, owner_object_id = _resolve_owner_reference(owner)

    if metadata is None:
        metadata = {}

    if not isinstance(metadata, dict):
        raise ValidationError(
            {"metadata": "Default payment method metadata must be a dictionary."}
        )

    if is_active:
        _validate_ownership_for_owner(
            owner_content_type=owner_content_type,
            owner_object_id=owner_object_id,
            payment_method_owner=payment_method_owner,
            payment_method=payment_method,
        )

        _deactivate_existing_defaults(
            owner_content_type=owner_content_type,
            owner_object_id=owner_object_id,
        )

    default = PaymentMethodDefault(
        owner_content_type=owner_content_type,
        owner_object_id=owner_object_id,
        payment_method_owner=payment_method_owner,
        payment_method=payment_method,
        is_active=is_active,
        notes=notes,
        metadata=metadata,
    )
    default.save()

    return default


@transaction.atomic
def set_default_payment_method(
    *,
    owner,
    payment_method_owner,
    payment_method,
    notes="",
    metadata=None,
):
    """
    Set a payment method as the active default for an owner.

    Any previously active default is deactivated before the new selection
    is created. Both operations are atomic.
    """
    return create_payment_method_default(
        owner=owner,
        payment_method_owner=payment_method_owner,
        payment_method=payment_method,
        notes=notes,
        metadata=metadata,
        is_active=True,
    )


@transaction.atomic
def deactivate_payment_method_default(default, *, save=True):
    """
    Deactivate a default while retaining its historical record.

    The default may be supplied as a model instance or primary key.
    """
    default_id = getattr(default, "pk", default)

    locked_default = (
        PaymentMethodDefault.objects.select_for_update()
        .filter(pk=default_id)
        .first()
    )

    if locked_default is None:
        raise ValidationError(
            {"default": "The specified payment method default does not exist."}
        )

    if locked_default.is_active:
        locked_default.deactivate()

    if save and hasattr(default, "pk"):
        default.is_active = locked_default.is_active
        default.updated_at = locked_default.updated_at

    return locked_default


@transaction.atomic
def activate_payment_method_default(default):
    """
    Activate an existing default and make it the owner's current default.

    The associated ownership and payment method must still be valid. Any
    other active default for the same owner is deactivated atomically.
    """
    default_id = getattr(default, "pk", default)

    locked_default = (
        PaymentMethodDefault.objects.select_for_update()
        .select_related(
            "owner_content_type",
            "payment_method",
            "payment_method_owner",
        )
        .filter(pk=default_id)
        .first()
    )

    if locked_default is None:
        raise ValidationError(
            {"default": "The specified payment method default does not exist."}
        )

    _validate_ownership_for_owner(
        owner_content_type=locked_default.owner_content_type,
        owner_object_id=locked_default.owner_object_id,
        payment_method_owner=locked_default.payment_method_owner,
        payment_method=locked_default.payment_method,
    )

    _deactivate_existing_defaults(
        owner_content_type=locked_default.owner_content_type,
        owner_object_id=locked_default.owner_object_id,
        exclude_default_id=locked_default.pk,
    )

    locked_default.is_active = True
    locked_default.save(update_fields=["is_active", "updated_at"])

    if hasattr(default, "pk"):
        default.is_active = locked_default.is_active
        default.updated_at = locked_default.updated_at

    return locked_default


@transaction.atomic
def change_default_payment_method(
    *,
    owner,
    payment_method_owner,
    payment_method,
    notes=None,
    metadata=None,
):
    """
    Replace an owner's active default with another payment method.

    If the selected payment method is already the active default, its
    optional notes and metadata are updated instead of creating a duplicate
    active selection.
    """
    owner_content_type, owner_object_id = _resolve_owner_reference(owner)

    _validate_ownership_for_owner(
        owner_content_type=owner_content_type,
        owner_object_id=owner_object_id,
        payment_method_owner=payment_method_owner,
        payment_method=payment_method,
    )

    current_default = (
        PaymentMethodDefault.objects.select_for_update()
        .filter(
            owner_content_type=owner_content_type,
            owner_object_id=owner_object_id,
            is_active=True,
        )
        .first()
    )

    if (
        current_default is not None
        and current_default.payment_method_id == payment_method.pk
        and current_default.payment_method_owner_id
        == payment_method_owner.pk
    ):
        update_fields = []

        if notes is not None:
            current_default.notes = notes
            update_fields.append("notes")

        if metadata is not None:
            if not isinstance(metadata, dict):
                raise ValidationError(
                    {
                        "metadata": (
                            "Default payment method metadata "
                            "must be a dictionary."
                        )
                    }
                )

            current_default.metadata = metadata
            update_fields.append("metadata")

        if update_fields:
            update_fields.append("updated_at")
            current_default.save(update_fields=update_fields)

        return current_default

    return set_default_payment_method(
        owner=owner,
        payment_method_owner=payment_method_owner,
        payment_method=payment_method,
        notes=notes or "",
        metadata=metadata,
    )


@transaction.atomic
def update_payment_method_default(
    default,
    *,
    notes=None,
    metadata=None,
):
    """
    Update editable descriptive fields on an existing default.

    Ownership, payment method, and owner identity are intentionally not
    changed by this operation.
    """
    default_id = getattr(default, "pk", default)

    locked_default = (
        PaymentMethodDefault.objects.select_for_update()
        .filter(pk=default_id)
        .first()
    )

    if locked_default is None:
        raise ValidationError(
            {"default": "The specified payment method default does not exist."}
        )

    update_fields = []

    if notes is not None:
        locked_default.notes = notes
        update_fields.append("notes")

    if metadata is not None:
        if not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": "Default payment method metadata must be a dictionary."}
            )

        locked_default.metadata = metadata
        update_fields.append("metadata")

    if update_fields:
        update_fields.append("updated_at")
        locked_default.save(update_fields=update_fields)

    if hasattr(default, "pk"):
        for field in update_fields:
            setattr(default, field, getattr(locked_default, field))

    return locked_default


@transaction.atomic
def delete_payment_method_default(default):
    """
    Delete a default configuration.

    Historical retention is generally preferable; use deactivation for
    normal lifecycle changes. This operation is provided for explicit
    administrative removal.
    """
    default_id = getattr(default, "pk", default)

    locked_default = (
        PaymentMethodDefault.objects.select_for_update()
        .filter(pk=default_id)
        .first()
    )

    if locked_default is None:
        return False

    locked_default.delete()

    return True


def get_or_create_default_payment_method(
    *,
    owner,
    payment_method_owner,
    payment_method,
    notes="",
    metadata=None,
):
    """
    Return the owner's active default or create the requested default.

    If an active default already exists, it is returned unchanged.
    """
    owner_content_type, owner_object_id = _resolve_owner_reference(owner)

    existing_default = get_active_payment_method_default_for_owner(
        owner_content_type,
        owner_object_id,
    )

    if existing_default is not None:
        return existing_default, False

    default = create_payment_method_default(
        owner=owner,
        payment_method_owner=payment_method_owner,
        payment_method=payment_method,
        notes=notes,
        metadata=metadata,
    )

    return default, True


def get_or_create_default_for_owner(
    *,
    owner,
    payment_method_owner,
    payment_method,
    notes="",
    metadata=None,
):
    """
    Get or create an active default for an owner.

    This is an alias with an explicit owner-oriented name for application
    services that use owner-based lifecycle operations.
    """
    return get_or_create_default_payment_method(
        owner=owner,
        payment_method_owner=payment_method_owner,
        payment_method=payment_method,
        notes=notes,
        metadata=metadata,
    )


def get_payment_method_default(default_id):
    """Retrieve a payment method default by its primary key."""
    return get_payment_method_default_by_id(default_id)


def list_payment_method_defaults_for_owner(
    *,
    owner,
    active_only=False,
):
    """
    List an owner's default records.

    Returns a queryset so callers can further filter or paginate results.
    """
    owner_content_type, owner_object_id = _resolve_owner_reference(owner)

    queryset = get_payment_method_defaults_for_owner(
        owner_content_type,
        owner_object_id,
    )

    if active_only:
        queryset = queryset.filter(is_active=True)

    return queryset


def list_payment_method_defaults(
    *,
    owner_content_type=None,
    owner_object_id=None,
    payment_method_owner=None,
    payment_method=None,
    active_only=None,
):
    """
    List payment method defaults using optional relationship filters.

    This function exposes a service-level filtering interface while
    delegating query construction to the selector.
    """
    return get_payment_method_defaults(
        owner_content_type_id=getattr(
            owner_content_type,
            "pk",
            owner_content_type,
        ),
        owner_object_id=owner_object_id,
        payment_method_owner_id=getattr(
            payment_method_owner,
            "pk",
            payment_method_owner,
        ),
        payment_method_id=getattr(
            payment_method,
            "pk",
            payment_method,
        ),
        is_active=active_only,
    )


def get_active_default_for_owner(*, owner):
    """Return the active default for a persisted owner, if one exists."""
    owner_content_type, owner_object_id = _resolve_owner_reference(owner)

    return get_active_payment_method_default_for_owner(
        owner_content_type,
        owner_object_id,
    )


def has_default_payment_method(*, owner):
    """Return whether an owner has an active default payment method."""
    return get_active_default_for_owner(owner=owner) is not None


def get_default_payment_method(*, owner):
    """
    Return the payment method associated with an owner's active default.

    Returns None when the owner has no active default.
    """
    default = get_active_default_for_owner(owner=owner)

    if default is None:
        return None

    return default.payment_method


def get_available_default_payment_method(*, owner):
    """
    Return the owner's active default only when it is currently usable.

    Returns None if no active default exists or its related records are
    no longer available.
    """
    default = get_active_default_for_owner(owner=owner)

    if default is None or not default.is_available:
        return None

    return default.payment_method


def deactivate_all_payment_method_defaults_for_owner(*, owner):
    """
    Deactivate every active default belonging to an owner.

    The records are retained for audit and historical purposes.
    """
    owner_content_type, owner_object_id = _resolve_owner_reference(owner)

    with transaction.atomic():
        queryset = PaymentMethodDefault.objects.select_for_update().filter(
            owner_content_type=owner_content_type,
            owner_object_id=owner_object_id,
            is_active=True,
        )

        defaults = list(queryset)

        for default in defaults:
            default.deactivate()

    return len(defaults)


def validate_payment_method_default(default):
    """
    Run model-level validation without persisting the default.

    Returns the validated instance or raises ValidationError.
    """
    if not isinstance(default, PaymentMethodDefault):
        raise ValidationError(
            {"default": "A PaymentMethodDefault instance is required."}
        )

    default.full_clean()
    return default


def is_payment_method_default_available(default):
    """
    Check whether a default is currently usable.

    Accepts a model instance or primary key.
    """
    if isinstance(default, PaymentMethodDefault):
        instance = default
    else:
        instance = get_payment_method_default_by_id(default)

    if instance is None:
        return False

    return instance.is_available