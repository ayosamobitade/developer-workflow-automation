from django.db.models import Q, QuerySet

from core.finance.payment_methods.models.core_payment_method.payment_method_category import (
    PaymentMethodCategory,
)


def get_payment_method_category_queryset() -> QuerySet:
    """
    Return the base queryset for payment method categories.

    Categories have no forward relationships to optimize, so the base
    queryset remains focused on the category model.
    """
    return PaymentMethodCategory.objects.all()


def get_payment_method_category_by_id(
    category_id,
) -> PaymentMethodCategory | None:
    """
    Retrieve a payment method category by its primary key.

    Returns None when no matching category exists.
    """
    return get_payment_method_category_queryset().filter(
        pk=category_id,
    ).first()


def get_payment_method_category_by_code(
    code: str,
) -> PaymentMethodCategory | None:
    """
    Retrieve a payment method category by its unique code.
    """
    return get_payment_method_category_queryset().filter(
        code=code,
    ).first()


def get_payment_method_category_by_slug(
    slug: str,
) -> PaymentMethodCategory | None:
    """
    Retrieve a payment method category by its unique slug.
    """
    return get_payment_method_category_queryset().filter(
        slug=slug,
    ).first()


def get_payment_method_category_by_name(
    name: str,
) -> PaymentMethodCategory | None:
    """
    Retrieve a payment method category by its unique name.
    """
    return get_payment_method_category_queryset().filter(
        name=name,
    ).first()


def get_payment_method_categories(
    *,
    is_active: bool | None = None,
    search: str | None = None,
) -> QuerySet:
    """
    Retrieve payment method categories with optional filtering.

    Search matches the category name, code, slug, display name, and
    description. Results follow the model's configured ordering.
    """
    queryset = get_payment_method_category_queryset()

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if search:
        search = search.strip()
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(code__icontains=search)
                | Q(slug__icontains=search)
                | Q(display_name__icontains=search)
                | Q(description__icontains=search)
            )

    return queryset


def get_active_payment_method_categories() -> QuerySet:
    """
    Retrieve all active payment method categories.
    """
    return get_payment_method_categories(is_active=True)


def get_inactive_payment_method_categories() -> QuerySet:
    """
    Retrieve all inactive payment method categories.
    """
    return get_payment_method_categories(is_active=False)


def get_payment_method_category_count(
    *,
    is_active: bool | None = None,
    search: str | None = None,
) -> int:
    """
    Return the number of categories matching the supplied filters.
    """
    return get_payment_method_categories(
        is_active=is_active,
        search=search,
    ).count()


def payment_method_category_exists(
    *,
    category_id=None,
    code: str | None = None,
    slug: str | None = None,
    name: str | None = None,
) -> bool:
    """
    Check whether a category exists using one or more identifying values.

    When multiple identifiers are supplied, they are combined with OR.
    """
    filters = Q()

    if category_id is not None:
        filters |= Q(pk=category_id)

    if code is not None:
        filters |= Q(code=code)

    if slug is not None:
        filters |= Q(slug=slug)

    if name is not None:
        filters |= Q(name=name)

    if not filters:
        return False

    return get_payment_method_category_queryset().filter(
        filters,
    ).exists()


def get_payment_method_category_display_name(
    category_id,
) -> str | None:
    """
    Return the display name for a category.

    Returns None when the category does not exist.
    """
    return get_payment_method_category_queryset().filter(
        pk=category_id,
    ).values_list(
        "display_name",
        flat=True,
    ).first()


def get_payment_method_category_codes(
    *,
    is_active: bool | None = None,
) -> list[str]:
    """
    Return category codes, optionally filtered by active status.
    """
    queryset = get_payment_method_category_queryset()

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return list(
        queryset.order_by("display_order", "name").values_list(
            "code",
            flat=True,
        )
    )


def get_payment_method_categories_for_display(
    *,
    active_only: bool = True,
) -> QuerySet:
    """
    Retrieve categories suitable for display interfaces.

    The queryset returns only the fields commonly needed to render a
    category option, reducing selected column data for list views.
    """
    queryset = get_payment_method_category_queryset()

    if active_only:
        queryset = queryset.filter(is_active=True)

    return queryset.only(
        "id",
        "name",
        "code",
        "slug",
        "display_name",
        "description",
        "display_order",
        "is_active",
    ).order_by(
        "display_order",
        "name",
    )