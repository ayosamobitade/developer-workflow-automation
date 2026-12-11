from uuid import UUID

from django.db.models import Q, QuerySet

from core.finance.payment_providers.models.provider_configuration.payment_provider_environment import (
    PaymentProviderEnvironment,
)


DEFAULT_ENVIRONMENT_ORDERING = ("display_order", "name", "id")

ALLOWED_ENVIRONMENT_ORDERING_FIELDS = {
    "id",
    "code",
    "name",
    "environment_type",
    "is_test",
    "is_live",
    "is_active",
    "is_system",
    "display_order",
    "created_at",
    "updated_at",
}


def _normalize_environment_id(environment_id):
    """Normalize an environment identifier to UUID."""
    if isinstance(environment_id, UUID):
        return environment_id

    try:
        return UUID(str(environment_id))
    except (TypeError, ValueError, AttributeError):
        return None


def _normalize_ordering(order_by):
    """Validate and normalize requested ordering fields."""
    if order_by is None:
        return DEFAULT_ENVIRONMENT_ORDERING

    if isinstance(order_by, str):
        order_by = (order_by,)
    elif isinstance(order_by, (tuple, list)):
        order_by = tuple(order_by)
    else:
        raise ValueError("Ordering must be a string, tuple, or list.")

    if not order_by:
        raise ValueError("At least one ordering field must be provided.")

    normalized = []

    for field in order_by:
        if not isinstance(field, str) or not field.strip():
            raise ValueError("Ordering fields must be non-empty strings.")

        field = field.strip()
        field_name = field.lstrip("-")

        if field_name not in ALLOWED_ENVIRONMENT_ORDERING_FIELDS:
            raise ValueError(
                f"Unsupported environment ordering field: {field_name}"
            )

        normalized.append(field)

    return tuple(normalized)


def get_payment_provider_environment_queryset(
    *,
    optimize=True,
):
    """
    Return the base payment provider environment queryset.

    The model has no foreign-key or many-to-many relationships to load,
    so the base queryset requires no select_related or prefetch_related
    operations.
    """
    queryset = PaymentProviderEnvironment.objects.all()

    return queryset


def get_payment_provider_environments(
    *,
    code=None,
    name=None,
    environment_type=None,
    is_test=None,
    is_live=None,
    is_active=None,
    is_system=None,
    display_order=None,
    min_display_order=None,
    max_display_order=None,
    search=None,
    created_after=None,
    created_before=None,
    updated_after=None,
    updated_before=None,
    order_by=None,
    limit=None,
    optimize=True,
):
    """
    Return payment provider environments matching the supplied filters.

    Unspecified filters are ignored. The model's default ordering is
    preserved unless an explicit ordering is supplied.
    """
    queryset = get_payment_provider_environment_queryset(
        optimize=optimize,
    )

    if code is not None:
        queryset = queryset.filter(code__iexact=code.strip().lower())

    if name is not None:
        queryset = queryset.filter(name__iexact=name.strip())

    if environment_type is not None:
        queryset = queryset.filter(environment_type=environment_type)

    if is_test is not None:
        queryset = queryset.filter(is_test=is_test)

    if is_live is not None:
        queryset = queryset.filter(is_live=is_live)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if is_system is not None:
        queryset = queryset.filter(is_system=is_system)

    if display_order is not None:
        queryset = queryset.filter(display_order=display_order)

    if min_display_order is not None:
        queryset = queryset.filter(
            display_order__gte=min_display_order,
        )

    if max_display_order is not None:
        queryset = queryset.filter(
            display_order__lte=max_display_order,
        )

    if search:
        search = search.strip()

        if search:
            queryset = queryset.filter(
                Q(code__icontains=search)
                | Q(name__icontains=search)
                | Q(description__icontains=search)
            )

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if updated_after is not None:
        queryset = queryset.filter(updated_at__gte=updated_after)

    if updated_before is not None:
        queryset = queryset.filter(updated_at__lte=updated_before)

    if order_by is not None:
        queryset = queryset.order_by(*_normalize_ordering(order_by))

    if limit is not None:
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 0:
            raise ValueError("Limit must be a non-negative integer.")

        queryset = queryset[:limit]

    return queryset


def get_payment_provider_environment(
    environment_id,
    *,
    optimize=True,
):
    """Return an environment by UUID, or None if it does not exist."""
    normalized_id = _normalize_environment_id(environment_id)

    if normalized_id is None:
        return None

    return get_payment_provider_environment_queryset(
        optimize=optimize,
    ).filter(pk=normalized_id).first()


def get_payment_provider_environment_by_id(
    environment_id,
    *,
    optimize=True,
):
    """Return an environment by its UUID primary key."""
    return get_payment_provider_environment(
        environment_id,
        optimize=optimize,
    )


def get_payment_provider_environment_by_code(
    code,
    *,
    optimize=True,
):
    """Return an environment by its machine-readable code."""
    if not isinstance(code, str) or not code.strip():
        return None

    return get_payment_provider_environment_queryset(
        optimize=optimize,
    ).filter(code__iexact=code.strip().lower()).first()


def get_payment_provider_environment_by_name(
    name,
    *,
    optimize=True,
):
    """Return an environment by its human-readable name."""
    if not isinstance(name, str) or not name.strip():
        return None

    return get_payment_provider_environment_queryset(
        optimize=optimize,
    ).filter(name__iexact=name.strip()).first()


def get_payment_provider_environments_by_type(
    environment_type,
    *,
    is_active=None,
    order_by=None,
    optimize=True,
):
    """Return environments belonging to a specific environment type."""
    if not environment_type:
        return get_payment_provider_environment_queryset(
            optimize=optimize,
        ).none()

    queryset = get_payment_provider_environment_queryset(
        optimize=optimize,
    ).filter(environment_type=environment_type)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if order_by is not None:
        queryset = queryset.order_by(*_normalize_ordering(order_by))

    return queryset


def get_active_payment_provider_environments(
    *,
    environment_type=None,
    is_test=None,
    is_live=None,
    order_by=None,
    optimize=True,
):
    """Return active environments, optionally filtered by processing mode."""
    queryset = get_payment_provider_environment_queryset(
        optimize=optimize,
    ).filter(is_active=True)

    if environment_type is not None:
        queryset = queryset.filter(environment_type=environment_type)

    if is_test is not None:
        queryset = queryset.filter(is_test=is_test)

    if is_live is not None:
        queryset = queryset.filter(is_live=is_live)

    if order_by is not None:
        queryset = queryset.order_by(*_normalize_ordering(order_by))

    return queryset


def get_inactive_payment_provider_environments(
    *,
    environment_type=None,
    order_by=None,
    optimize=True,
):
    """Return inactive environments."""
    queryset = get_payment_provider_environment_queryset(
        optimize=optimize,
    ).filter(is_active=False)

    if environment_type is not None:
        queryset = queryset.filter(environment_type=environment_type)

    if order_by is not None:
        queryset = queryset.order_by(*_normalize_ordering(order_by))

    return queryset


def get_test_payment_provider_environments(
    *,
    is_active=None,
    environment_type=None,
    order_by=None,
    optimize=True,
):
    """Return non-live payment processing environments."""
    queryset = get_payment_provider_environment_queryset(
        optimize=optimize,
    ).filter(is_test=True, is_live=False)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if environment_type is not None:
        queryset = queryset.filter(environment_type=environment_type)

    if order_by is not None:
        queryset = queryset.order_by(*_normalize_ordering(order_by))

    return queryset


def get_live_payment_provider_environments(
    *,
    is_active=None,
    order_by=None,
    optimize=True,
):
    """Return live payment processing environments."""
    queryset = get_payment_provider_environment_queryset(
        optimize=optimize,
    ).filter(is_test=False, is_live=True)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if order_by is not None:
        queryset = queryset.order_by(*_normalize_ordering(order_by))

    return queryset


def get_system_payment_provider_environments(
    *,
    is_active=None,
    order_by=None,
    optimize=True,
):
    """Return platform-defined system environments."""
    queryset = get_payment_provider_environment_queryset(
        optimize=optimize,
    ).filter(is_system=True)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if order_by is not None:
        queryset = queryset.order_by(*_normalize_ordering(order_by))

    return queryset


def get_custom_payment_provider_environments(
    *,
    is_active=None,
    order_by=None,
    optimize=True,
):
    """Return environments that are not platform-defined system environments."""
    queryset = get_payment_provider_environment_queryset(
        optimize=optimize,
    ).filter(is_system=False)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if order_by is not None:
        queryset = queryset.order_by(*_normalize_ordering(order_by))

    return queryset


def search_payment_provider_environments(
    search_term,
    *,
    is_active=None,
    environment_type=None,
    is_test=None,
    is_live=None,
    is_system=None,
    order_by=None,
    limit=None,
    optimize=True,
):
    """Search environment codes, names, and descriptions."""
    if not isinstance(search_term, str) or not search_term.strip():
        return get_payment_provider_environment_queryset(
            optimize=optimize,
        ).none()

    queryset = get_payment_provider_environment_queryset(
        optimize=optimize,
    ).filter(
        Q(code__icontains=search_term.strip())
        | Q(name__icontains=search_term.strip())
        | Q(description__icontains=search_term.strip())
    )

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if environment_type is not None:
        queryset = queryset.filter(environment_type=environment_type)

    if is_test is not None:
        queryset = queryset.filter(is_test=is_test)

    if is_live is not None:
        queryset = queryset.filter(is_live=is_live)

    if is_system is not None:
        queryset = queryset.filter(is_system=is_system)

    if order_by is not None:
        queryset = queryset.order_by(*_normalize_ordering(order_by))

    if limit is not None:
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 0:
            raise ValueError("Limit must be a non-negative integer.")

        queryset = queryset[:limit]

    return queryset


def payment_provider_environment_exists(
    *,
    environment_id=None,
    code=None,
    name=None,
    exclude_id=None,
):
    """
    Check whether an environment exists using one or more identifying fields.

    When multiple identifying fields are supplied, all supplied conditions
    must match the same environment.
    """
    queryset = get_payment_provider_environment_queryset()

    if environment_id is not None:
        normalized_id = _normalize_environment_id(environment_id)

        if normalized_id is None:
            return False

        queryset = queryset.filter(pk=normalized_id)

    if code is not None:
        if not isinstance(code, str) or not code.strip():
            return False

        queryset = queryset.filter(code__iexact=code.strip().lower())

    if name is not None:
        if not isinstance(name, str) or not name.strip():
            return False

        queryset = queryset.filter(name__iexact=name.strip())

    if exclude_id is not None:
        normalized_exclude_id = _normalize_environment_id(exclude_id)

        if normalized_exclude_id is None:
            return False

        queryset = queryset.exclude(pk=normalized_exclude_id)

    if (
        environment_id is None
        and code is None
        and name is None
    ):
        return False

    return queryset.exists()


def count_payment_provider_environments(
    *,
    environment_type=None,
    is_test=None,
    is_live=None,
    is_active=None,
    is_system=None,
):
    """Count environments matching the supplied filters."""
    queryset = get_payment_provider_environment_queryset()

    if environment_type is not None:
        queryset = queryset.filter(environment_type=environment_type)

    if is_test is not None:
        queryset = queryset.filter(is_test=is_test)

    if is_live is not None:
        queryset = queryset.filter(is_live=is_live)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if is_system is not None:
        queryset = queryset.filter(is_system=is_system)

    return queryset.count()


def get_payment_provider_environment_types():
    """Return the available environment type choices."""
    return PaymentProviderEnvironment.EnvironmentType.choices


def get_payment_provider_environment_ids(
    *,
    is_active=None,
    environment_type=None,
    is_test=None,
    is_live=None,
):
    """Return environment UUIDs matching the supplied filters."""
    queryset = get_payment_provider_environment_queryset()

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if environment_type is not None:
        queryset = queryset.filter(environment_type=environment_type)

    if is_test is not None:
        queryset = queryset.filter(is_test=is_test)

    if is_live is not None:
        queryset = queryset.filter(is_live=is_live)

    return queryset.values_list("id", flat=True)


def get_payment_provider_environment_values(
    *,
    fields=None,
    is_active=None,
    environment_type=None,
):
    """Return selected environment fields as dictionaries."""
    if fields is None:
        fields = (
            "id",
            "code",
            "name",
            "environment_type",
            "is_test",
            "is_live",
            "is_active",
            "is_system",
            "display_order",
        )

    if isinstance(fields, str):
        fields = (fields,)
    elif isinstance(fields, (tuple, list)):
        fields = tuple(fields)
    else:
        raise ValueError("Fields must be a string, tuple, or list.")

    if not fields:
        raise ValueError("At least one field must be provided.")

    allowed_fields = {
        field.name
        for field in PaymentProviderEnvironment._meta.concrete_fields
    }

    invalid_fields = set(fields) - allowed_fields

    if invalid_fields:
        raise ValueError(
            f"Unsupported environment fields: {', '.join(sorted(invalid_fields))}"
        )

    queryset = get_payment_provider_environment_queryset()

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if environment_type is not None:
        queryset = queryset.filter(environment_type=environment_type)

    return queryset.values(*fields)