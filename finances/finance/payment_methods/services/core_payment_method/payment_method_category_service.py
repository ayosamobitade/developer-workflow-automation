from django.db import IntegrityError, transaction

from core.finance.payment_methods.models.core_payment_method.payment_method_category import (
    PaymentMethodCategory,
)
from core.finance.payment_methods.selectors.core_payment_method.payment_method_category_selector import (
    get_payment_method_category_by_id,
)


@transaction.atomic
def create_payment_method_category(
    *,
    name: str,
    code: str,
    slug: str = "",
    description: str = "",
    display_name: str = "",
    display_order: int = 0,
    is_active: bool = True,
) -> PaymentMethodCategory:
    """
    Create a payment method category.

    Model validation is performed before persistence. The model's save
    method generates a slug and display name when they are omitted.
    """
    category = PaymentMethodCategory(
        name=name,
        code=code,
        slug=slug,
        description=description,
        display_name=display_name,
        display_order=display_order,
        is_active=is_active,
    )
    category.full_clean()
    category.save()
    return category


@transaction.atomic
def update_payment_method_category(
    category_id,
    *,
    name: str | None = None,
    code: str | None = None,
    slug: str | None = None,
    description: str | None = None,
    display_name: str | None = None,
    display_order: int | None = None,
    is_active: bool | None = None,
) -> PaymentMethodCategory:
    """
    Update selected fields on an existing payment method category.

    Values passed as None are left unchanged. An empty string supplied
    for slug or display_name is treated as an explicit value and is
    subsequently normalized by the model's save method where applicable.
    """
    category = get_payment_method_category_by_id(category_id)

    if category is None:
        raise PaymentMethodCategory.DoesNotExist(
            f"Payment method category '{category_id}' does not exist."
        )

    updates = {
        "name": name,
        "code": code,
        "slug": slug,
        "description": description,
        "display_name": display_name,
        "display_order": display_order,
        "is_active": is_active,
    }

    changed = False

    for field, value in updates.items():
        if value is not None and getattr(category, field) != value:
            setattr(category, field, value)
            changed = True

    if not changed:
        return category

    category.full_clean()
    category.save()
    return category


@transaction.atomic
def activate_payment_method_category(
    category_id,
) -> PaymentMethodCategory:
    """Activate an existing payment method category."""
    return set_payment_method_category_active_status(
        category_id,
        is_active=True,
    )


@transaction.atomic
def deactivate_payment_method_category(
    category_id,
) -> PaymentMethodCategory:
    """Deactivate an existing payment method category."""
    return set_payment_method_category_active_status(
        category_id,
        is_active=False,
    )


@transaction.atomic
def set_payment_method_category_active_status(
    category_id,
    *,
    is_active: bool,
) -> PaymentMethodCategory:
    """
    Set the active status of an existing category.

    The record is saved only when its status changes.
    """
    category = get_payment_method_category_by_id(category_id)

    if category is None:
        raise PaymentMethodCategory.DoesNotExist(
            f"Payment method category '{category_id}' does not exist."
        )

    if category.is_active == is_active:
        return category

    category.is_active = is_active
    category.save(update_fields=["is_active", "updated_at"])
    return category


@transaction.atomic
def set_payment_method_category_display_order(
    category_id,
    *,
    display_order: int,
) -> PaymentMethodCategory:
    """Set the display order of an existing category."""
    category = get_payment_method_category_by_id(category_id)

    if category is None:
        raise PaymentMethodCategory.DoesNotExist(
            f"Payment method category '{category_id}' does not exist."
        )

    if category.display_order == display_order:
        return category

    category.display_order = display_order
    category.full_clean()
    category.save()
    return category


@transaction.atomic
def set_payment_method_category_display_name(
    category_id,
    *,
    display_name: str,
) -> PaymentMethodCategory:
    """Set the display name of an existing category."""
    category = get_payment_method_category_by_id(category_id)

    if category is None:
        raise PaymentMethodCategory.DoesNotExist(
            f"Payment method category '{category_id}' does not exist."
        )

    if category.display_name == display_name:
        return category

    category.display_name = display_name
    category.full_clean()
    category.save()
    return category


@transaction.atomic
def delete_payment_method_category(category_id) -> None:
    """
    Delete an existing payment method category.

    Model relationship protection and database constraints are allowed
    to raise their normal exceptions.
    """
    category = get_payment_method_category_by_id(category_id)

    if category is None:
        raise PaymentMethodCategory.DoesNotExist(
            f"Payment method category '{category_id}' does not exist."
        )

    category.delete()


@transaction.atomic
def get_or_create_payment_method_category(
    *,
    name: str,
    code: str,
    defaults: dict | None = None,
) -> tuple[PaymentMethodCategory, bool]:
    """
    Retrieve a category by its unique code or create it if absent.

    The code is the lookup identity. Defaults are applied only when a
    new category is created. A concurrent creation using the same code
    is handled by retrieving the record created by the competing
    transaction.
    """
    category = PaymentMethodCategory.objects.filter(
        code=code,
    ).first()

    if category is not None:
        return category, False

    creation_values = dict(defaults or {})
    creation_values.update(
        {
            "name": name,
            "code": code,
        }
    )

    try:
        with transaction.atomic():
            category = PaymentMethodCategory(**creation_values)
            category.full_clean()
            category.save()
        return category, True
    except IntegrityError:
        category = PaymentMethodCategory.objects.filter(
            code=code,
        ).first()

        if category is not None:
            return category, False

        raise


@transaction.atomic
def bulk_update_payment_method_category_active_status(
    category_ids,
    *,
    is_active: bool,
) -> int:
    """
    Set the active status for multiple categories.

    Returns the number of records updated. This bulk operation does not
    invoke individual model save methods or model validation.
    """
    normalized_ids = list(dict.fromkeys(category_ids))

    if not normalized_ids:
        return 0

    return (
        PaymentMethodCategory.objects.filter(
            pk__in=normalized_ids,
        )
        .exclude(is_active=is_active)
        .update(is_active=is_active)
    )


@transaction.atomic
def reorder_payment_method_categories(
    category_order: list,
) -> int:
    """
    Assign sequential display-order values to the supplied categories.

    The first category receives order zero. Categories not included in
    the input remain unchanged. Duplicate IDs are ignored while
    preserving their first occurrence.

    Raises DoesNotExist if any supplied category ID is unknown.
    Returns the number of categories whose display order changed.
    """
    normalized_ids = list(dict.fromkeys(category_order))

    if not normalized_ids:
        return 0

    categories = {
        category.pk: category
        for category in PaymentMethodCategory.objects.filter(
            pk__in=normalized_ids,
        )
    }

    missing_ids = [
        category_id
        for category_id in normalized_ids
        if category_id not in categories
    ]

    if missing_ids:
        raise PaymentMethodCategory.DoesNotExist(
            "One or more payment method categories do not exist: "
            + ", ".join(str(category_id) for category_id in missing_ids)
        )

    changed_categories = []

    for display_order, category_id in enumerate(normalized_ids):
        category = categories[category_id]

        if category.display_order != display_order:
            category.display_order = display_order
            changed_categories.append(category)

    if not changed_categories:
        return 0

    PaymentMethodCategory.objects.bulk_update(
        changed_categories,
        fields=["display_order"],
    )

    return len(changed_categories)