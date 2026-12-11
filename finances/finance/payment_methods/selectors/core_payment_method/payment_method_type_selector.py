from django.db.models import Q, QuerySet

from core.finance.payment_methods.models.core_payment_method.payment_method_type import (
    PaymentMethodType,
)


def get_payment_method_type_queryset() -> QuerySet:
    """
    Return the base payment method type queryset.

    The category relationship is selected eagerly because category fields
    are commonly needed when displaying payment method types.
    """
    return PaymentMethodType.objects.select_related("category")


def get_payment_method_type_by_id(payment_method_type_id):
    """
    Retrieve a payment method type by its primary key.

    Returns None when no matching payment method type exists.
    """
    return get_payment_method_type_queryset().filter(
        pk=payment_method_type_id
    ).first()


def get_payment_method_type_by_code(
    code: str,
    *,
    category_id=None,
):
    """
    Retrieve a payment method type by its code.

    Optionally scopes the lookup to a specific category. Returns None
    when no matching payment method type exists.
    """
    queryset = get_payment_method_type_queryset().filter(code=code)

    if category_id is not None:
        queryset = queryset.filter(category_id=category_id)

    return queryset.first()


def get_payment_method_type_by_slug(slug: str):
    """
    Retrieve a payment method type by its unique slug.

    Returns None when no matching payment method type exists.
    """
    return get_payment_method_type_queryset().filter(slug=slug).first()


def get_payment_method_types(
    *,
    category_id=None,
    is_active: bool = None,
):
    """
    Retrieve payment method types with optional category and active filters.

    Results follow the model's default ordering.
    """
    queryset = get_payment_method_type_queryset()

    if category_id is not None:
        queryset = queryset.filter(category_id=category_id)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset


def get_active_payment_method_types(*, category_id=None):
    """
    Retrieve active payment method types.

    Optionally restrict results to a specific payment method category.
    """
    return get_payment_method_types(
        category_id=category_id,
        is_active=True,
    )


def get_inactive_payment_method_types(*, category_id=None):
    """
    Retrieve inactive payment method types.

    Optionally restrict results to a specific payment method category.
    """
    return get_payment_method_types(
        category_id=category_id,
        is_active=False,
    )


def get_payment_method_types_by_category(category_id):
    """
    Retrieve payment method types belonging to a specific category.
    """
    return get_payment_method_types(category_id=category_id)


def get_active_payment_method_types_by_category(category_id):
    """
    Retrieve active payment method types belonging to a specific category.
    """
    return get_active_payment_method_types(category_id=category_id)


def get_payment_method_types_by_code(code: str):
    """
    Retrieve payment method types matching a code.

    Returns a queryset because the same code may be used in different
    categories.
    """
    return get_payment_method_types().filter(code=code)


def search_payment_method_types(
    search_term: str,
    *,
    category_id=None,
    is_active: bool = None,
):
    """
    Search payment method types by name, display name, code, slug,
    or description.

    Optional category and active filters can be combined with the
    search term. An empty search term returns an empty queryset.
    """
    queryset = get_payment_method_types(
        category_id=category_id,
        is_active=is_active,
    )

    if not search_term:
        return queryset.none()

    return queryset.filter(
        Q(name__icontains=search_term)
        | Q(display_name__icontains=search_term)
        | Q(code__icontains=search_term)
        | Q(slug__icontains=search_term)
        | Q(description__icontains=search_term)
    ).distinct()


def get_payment_method_type_count(
    *,
    category_id=None,
    is_active: bool = None,
) -> int:
    """
    Return the number of payment method types matching the supplied filters.
    """
    return get_payment_method_types(
        category_id=category_id,
        is_active=is_active,
    ).count()


def payment_method_type_exists(
    *,
    payment_method_type_id=None,
    category_id=None,
    name: str = None,
    code: str = None,
    slug: str = None,
) -> bool:
    """
    Check whether a payment method type exists using its ID, category,
    name, code, or slug.

    At least one lookup value must be supplied. When multiple values
    are supplied, all supplied conditions must match the same record.
    """
    filters = {}

    if payment_method_type_id is not None:
        filters["pk"] = payment_method_type_id

    if category_id is not None:
        filters["category_id"] = category_id

    if name is not None:
        filters["name"] = name

    if code is not None:
        filters["code"] = code

    if slug is not None:
        filters["slug"] = slug

    if not filters:
        return False

    return PaymentMethodType.objects.filter(**filters).exists()