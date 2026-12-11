from django.db import IntegrityError, transaction

from core.finance.payment_methods.models.core_payment_method.payment_method_type import (
    PaymentMethodType,
)
from core.finance.payment_methods.selectors.core_payment_method.payment_method_type_selector import (
    get_payment_method_type_by_id,
    get_payment_method_type_by_code,
)


def create_payment_method_type(
    *,
    category,
    name,
    code,
    slug="",
    display_name="",
    description="",
    display_order=0,
    is_active=True,
):
    """
    Create and return a payment method type.

    The model's full validation is performed before persistence. The model
    generates a slug and display name when they are omitted.
    """
    payment_method_type = PaymentMethodType(
        category=category,
        name=name,
        code=code,
        slug=slug,
        display_name=display_name,
        description=description,
        display_order=display_order,
        is_active=is_active,
    )

    payment_method_type.full_clean()

    with transaction.atomic():
        payment_method_type.save()

    return payment_method_type


def update_payment_method_type(
    payment_method_type_id,
    *,
    category=None,
    name=None,
    code=None,
    slug=None,
    display_name=None,
    description=None,
    display_order=None,
    is_active=None,
):
    """
    Update a payment method type.

    Fields passed as None are left unchanged. Explicitly supplied empty
    strings and other valid empty values are treated as updates.
    """
    payment_method_type = get_payment_method_type_by_id(
        payment_method_type_id
    )

    if payment_method_type is None:
        raise PaymentMethodType.DoesNotExist(
            f"Payment method type '{payment_method_type_id}' does not exist."
        )

    values = {
        "category": category,
        "name": name,
        "code": code,
        "slug": slug,
        "display_name": display_name,
        "description": description,
        "display_order": display_order,
        "is_active": is_active,
    }

    changed_fields = []

    for field_name, value in values.items():
        if value is not None and getattr(payment_method_type, field_name) != value:
            setattr(payment_method_type, field_name, value)
            changed_fields.append(field_name)

    if not changed_fields:
        return payment_method_type

    with transaction.atomic():
        payment_method_type.full_clean()
        payment_method_type.save()

    return payment_method_type


def set_payment_method_type_active_status(
    payment_method_type_id,
    *,
    is_active,
):
    """
    Enable or disable a payment method type.
    """
    payment_method_type = get_payment_method_type_by_id(
        payment_method_type_id
    )

    if payment_method_type is None:
        raise PaymentMethodType.DoesNotExist(
            f"Payment method type '{payment_method_type_id}' does not exist."
        )

    if payment_method_type.is_active == is_active:
        return payment_method_type

    payment_method_type.is_active = is_active
    payment_method_type.save(update_fields=["is_active", "updated_at"])

    return payment_method_type


def activate_payment_method_type(payment_method_type_id):
    """
    Mark a payment method type as active.
    """
    return set_payment_method_type_active_status(
        payment_method_type_id,
        is_active=True,
    )


def deactivate_payment_method_type(payment_method_type_id):
    """
    Mark a payment method type as inactive.
    """
    return set_payment_method_type_active_status(
        payment_method_type_id,
        is_active=False,
    )


def set_payment_method_type_display_order(
    payment_method_type_id,
    *,
    display_order,
):
    """
    Update a payment method type's position in display ordering.
    """
    payment_method_type = get_payment_method_type_by_id(
        payment_method_type_id
    )

    if payment_method_type is None:
        raise PaymentMethodType.DoesNotExist(
            f"Payment method type '{payment_method_type_id}' does not exist."
        )

    if payment_method_type.display_order == display_order:
        return payment_method_type

    payment_method_type.display_order = display_order
    payment_method_type.full_clean()
    payment_method_type.save(
        update_fields=["display_order", "updated_at"]
    )

    return payment_method_type


def delete_payment_method_type(payment_method_type_id):
    """
    Delete a payment method type.

    Raises PaymentMethodType.DoesNotExist when the supplied ID does not
    identify an existing payment method type.
    """
    payment_method_type = get_payment_method_type_by_id(
        payment_method_type_id
    )

    if payment_method_type is None:
        raise PaymentMethodType.DoesNotExist(
            f"Payment method type '{payment_method_type_id}' does not exist."
        )

    payment_method_type.delete()


def get_or_create_payment_method_type(
    *,
    category,
    name,
    code,
    defaults=None,
):
    """
    Retrieve a payment method type by category and code, or create it.

    The supplied category, name, and code take precedence over values
    in defaults. Returns the instance and a boolean indicating whether
    it was created.
    """
    existing_payment_method_type = get_payment_method_type_by_code(
        code,
        category_id=category.pk,
    )

    if existing_payment_method_type is not None:
        return existing_payment_method_type, False

    creation_values = dict(defaults or {})
    creation_values.update(
        {
            "category": category,
            "name": name,
            "code": code,
        }
    )

    payment_method_type = PaymentMethodType(**creation_values)
    payment_method_type.full_clean()

    try:
        with transaction.atomic():
            payment_method_type.save()

        return payment_method_type, True

    except IntegrityError:
        existing_payment_method_type = get_payment_method_type_by_code(
            code,
            category_id=category.pk,
        )

        if existing_payment_method_type is not None:
            return existing_payment_method_type, False

        raise


def bulk_update_payment_method_type_active_status(
    payment_method_type_ids,
    *,
    is_active,
):
    """
    Bulk update the active flag for the supplied payment method type IDs.

    Duplicate IDs are ignored. Records already having the requested value
    are not updated. This operation uses QuerySet.update and therefore
    does not invoke model save methods or update timestamps.

    Returns the number of records changed.
    """
    unique_ids = list(dict.fromkeys(payment_method_type_ids))

    if not unique_ids:
        return 0

    return PaymentMethodType.objects.filter(
        pk__in=unique_ids
    ).exclude(
        is_active=is_active
    ).update(
        is_active=is_active
    )


def reorder_payment_method_types(payment_method_type_order):
    """
    Reassign display order according to the supplied payment method type IDs.

    The first type receives display order zero. Duplicate IDs are ignored.
    Types not included in the sequence are left unchanged.

    Returns the number of types whose display order changed. Raises
    PaymentMethodType.DoesNotExist if any supplied ID does not identify
    an existing payment method type.
    """
    unique_ids = list(dict.fromkeys(payment_method_type_order))

    if not unique_ids:
        return 0

    payment_method_types = PaymentMethodType.objects.filter(
        pk__in=unique_ids
    )

    payment_method_types_by_id = {
        payment_method_type.pk: payment_method_type
        for payment_method_type in payment_method_types
    }

    missing_ids = [
        payment_method_type_id
        for payment_method_type_id in unique_ids
        if payment_method_type_id not in payment_method_types_by_id
    ]

    if missing_ids:
        raise PaymentMethodType.DoesNotExist(
            "Payment method types do not exist: "
            + ", ".join(
                str(payment_method_type_id)
                for payment_method_type_id in missing_ids
            )
        )

    changed_payment_method_types = []

    for display_order, payment_method_type_id in enumerate(unique_ids):
        payment_method_type = payment_method_types_by_id[
            payment_method_type_id
        ]

        if payment_method_type.display_order != display_order:
            payment_method_type.display_order = display_order
            changed_payment_method_types.append(payment_method_type)

    if changed_payment_method_types:
        with transaction.atomic():
            PaymentMethodType.objects.bulk_update(
                changed_payment_method_types,
                ["display_order"],
            )

    return len(changed_payment_method_types)