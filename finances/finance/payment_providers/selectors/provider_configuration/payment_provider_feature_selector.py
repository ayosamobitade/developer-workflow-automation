from uuid import UUID

from django.db.models import Q

from core.finance.payment_providers.models.provider_configuration.payment_provider_feature import (
    PaymentProviderFeature,
)


DEFAULT_FEATURE_ORDERING = ("display_order", "name", "id")

ALLOWED_FEATURE_ORDERING_FIELDS = {
    "id",
    "provider_id",
    "code",
    "name",
    "feature_type",
    "is_supported",
    "is_enabled",
    "is_test_supported",
    "is_live_supported",
    "is_system",
    "display_order",
    "created_at",
    "updated_at",
}


def _normalize_feature_id(feature_id):
    """Normalize a feature identifier to UUID."""
    if isinstance(feature_id, UUID):
        return feature_id

    try:
        return UUID(str(feature_id))
    except (TypeError, ValueError, AttributeError):
        return None


def _normalize_provider_id(provider_id):
    """Normalize a provider identifier to UUID."""
    if isinstance(provider_id, UUID):
        return provider_id

    try:
        return UUID(str(provider_id))
    except (TypeError, ValueError, AttributeError):
        return None


def _normalize_ordering(order_by):
    """Validate and normalize requested ordering fields."""
    if order_by is None:
        return DEFAULT_FEATURE_ORDERING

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
        field_name = field[1:] if field.startswith("-") else field

        if field_name not in ALLOWED_FEATURE_ORDERING_FIELDS:
            raise ValueError(
                f"Unsupported payment provider feature ordering field: {field_name}"
            )

        normalized.append(field)

    return tuple(normalized)


def get_payment_provider_feature_queryset(*, optimize=True):
    """
    Return the base payment provider feature queryset.

    The provider foreign key is selected by default because feature listings
    commonly display provider identity alongside feature information.
    """
    queryset = PaymentProviderFeature.objects.all()

    if optimize:
        queryset = queryset.select_related("provider")

    return queryset


def get_payment_provider_features(
    *,
    provider_id=None,
    code=None,
    name=None,
    feature_type=None,
    is_supported=None,
    is_enabled=None,
    is_test_supported=None,
    is_live_supported=None,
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
    Return payment provider features matching the supplied filters.

    Unspecified filters are ignored. Provider data is selected by default to
    prevent additional queries when accessing the related provider.
    """
    queryset = get_payment_provider_feature_queryset(
        optimize=optimize,
    )

    if provider_id is not None:
        normalized_provider_id = _normalize_provider_id(provider_id)

        if normalized_provider_id is None:
            return queryset.none()

        queryset = queryset.filter(provider_id=normalized_provider_id)

    if code is not None:
        if not isinstance(code, str) or not code.strip():
            return queryset.none()

        queryset = queryset.filter(code__iexact=code.strip().lower())

    if name is not None:
        if not isinstance(name, str) or not name.strip():
            return queryset.none()

        queryset = queryset.filter(name__iexact=name.strip())

    if feature_type is not None:
        valid_types = {
            value
            for value, _label in PaymentProviderFeature.FeatureType.choices
        }

        if feature_type not in valid_types:
            return queryset.none()

        queryset = queryset.filter(feature_type=feature_type)

    boolean_filters = {
        "is_supported": is_supported,
        "is_enabled": is_enabled,
        "is_test_supported": is_test_supported,
        "is_live_supported": is_live_supported,
        "is_system": is_system,
    }

    for field, value in boolean_filters.items():
        if value is not None:
            if not isinstance(value, bool):
                raise ValueError(f"{field} must be a boolean.")

            queryset = queryset.filter(**{field: value})

    if display_order is not None:
        if (
            not isinstance(display_order, int)
            or isinstance(display_order, bool)
            or display_order < 0
        ):
            raise ValueError("Display order must be a non-negative integer.")

        queryset = queryset.filter(display_order=display_order)

    if min_display_order is not None:
        if (
            not isinstance(min_display_order, int)
            or isinstance(min_display_order, bool)
            or min_display_order < 0
        ):
            raise ValueError("Minimum display order must be a non-negative integer.")

        queryset = queryset.filter(display_order__gte=min_display_order)

    if max_display_order is not None:
        if (
            not isinstance(max_display_order, int)
            or isinstance(max_display_order, bool)
            or max_display_order < 0
        ):
            raise ValueError("Maximum display order must be a non-negative integer.")

        queryset = queryset.filter(display_order__lte=max_display_order)

    if (
        min_display_order is not None
        and max_display_order is not None
        and min_display_order > max_display_order
    ):
        raise ValueError(
            "Minimum display order cannot exceed maximum display order."
        )

    if search is not None:
        if not isinstance(search, str):
            return queryset.none()

        search = search.strip()

        if not search:
            return queryset.none()

        queryset = queryset.filter(
            Q(code__icontains=search)
            | Q(name__icontains=search)
            | Q(description__icontains=search)
            | Q(provider__name__icontains=search)
            | Q(provider__code__icontains=search)
        )

    date_filters = (
        ("created_at__gte", created_after),
        ("created_at__lte", created_before),
        ("updated_at__gte", updated_after),
        ("updated_at__lte", updated_before),
    )

    for lookup, value in date_filters:
        if value is not None:
            queryset = queryset.filter(**{lookup: value})

    if (
        created_after is not None
        and created_before is not None
        and created_after > created_before
    ):
        raise ValueError("created_after cannot be later than created_before.")

    if (
        updated_after is not None
        and updated_before is not None
        and updated_after > updated_before
    ):
        raise ValueError("updated_after cannot be later than updated_before.")

    if order_by is not None:
        queryset = queryset.order_by(*_normalize_ordering(order_by))

    if limit is not None:
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 0:
            raise ValueError("Limit must be a non-negative integer.")

        queryset = queryset[:limit]

    return queryset


def get_payment_provider_feature(
    feature_id,
    *,
    optimize=True,
):
    """Return a feature by UUID, or None if it does not exist."""
    normalized_id = _normalize_feature_id(feature_id)

    if normalized_id is None:
        return None

    return get_payment_provider_feature_queryset(
        optimize=optimize,
    ).filter(pk=normalized_id).first()


def get_payment_provider_feature_by_id(
    feature_id,
    *,
    optimize=True,
):
    """Return a feature by its UUID primary key."""
    return get_payment_provider_feature(
        feature_id,
        optimize=optimize,
    )


def get_payment_provider_feature_by_code(
    code,
    *,
    provider_id=None,
    optimize=True,
):
    """
    Return a feature by its machine-readable code.

    Provider scoping is recommended because feature codes are unique only
    within an individual provider.
    """
    if not isinstance(code, str) or not code.strip():
        return None

    queryset = get_payment_provider_feature_queryset(
        optimize=optimize,
    )

    if provider_id is not None:
        normalized_provider_id = _normalize_provider_id(provider_id)

        if normalized_provider_id is None:
            return None

        queryset = queryset.filter(provider_id=normalized_provider_id)

    return queryset.filter(code__iexact=code.strip().lower()).first()


def get_payment_provider_feature_by_name(
    name,
    *,
    provider_id=None,
    optimize=True,
):
    """Return a feature by its human-readable name."""
    if not isinstance(name, str) or not name.strip():
        return None

    queryset = get_payment_provider_feature_queryset(
        optimize=optimize,
    )

    if provider_id is not None:
        normalized_provider_id = _normalize_provider_id(provider_id)

        if normalized_provider_id is None:
            return None

        queryset = queryset.filter(provider_id=normalized_provider_id)

    return queryset.filter(name__iexact=name.strip()).first()


def get_payment_provider_features_by_provider(
    provider_id,
    *,
    is_supported=None,
    is_enabled=None,
    order_by=None,
    optimize=True,
):
    """Return all features belonging to a specific payment provider."""
    normalized_provider_id = _normalize_provider_id(provider_id)

    queryset = get_payment_provider_feature_queryset(
        optimize=optimize,
    )

    if normalized_provider_id is None:
        return queryset.none()

    queryset = queryset.filter(provider_id=normalized_provider_id)

    if is_supported is not None:
        queryset = queryset.filter(is_supported=is_supported)

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    if order_by is not None:
        queryset = queryset.order_by(*_normalize_ordering(order_by))

    return queryset


def get_payment_provider_features_by_type(
    feature_type,
    *,
    is_supported=None,
    is_enabled=None,
    order_by=None,
    optimize=True,
):
    """Return features belonging to a specific feature type."""
    valid_types = {
        value
        for value, _label in PaymentProviderFeature.FeatureType.choices
    }

    queryset = get_payment_provider_feature_queryset(
        optimize=optimize,
    )

    if feature_type not in valid_types:
        return queryset.none()

    queryset = queryset.filter(feature_type=feature_type)

    if is_supported is not None:
        queryset = queryset.filter(is_supported=is_supported)

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    if order_by is not None:
        queryset = queryset.order_by(*_normalize_ordering(order_by))

    return queryset


def get_supported_payment_provider_features(
    *,
    provider_id=None,
    feature_type=None,
    order_by=None,
    optimize=True,
):
    """Return features supported by their respective providers."""
    queryset = get_payment_provider_feature_queryset(
        optimize=optimize,
    ).filter(is_supported=True)

    if provider_id is not None:
        normalized_provider_id = _normalize_provider_id(provider_id)

        if normalized_provider_id is None:
            return queryset.none()

        queryset = queryset.filter(provider_id=normalized_provider_id)

    if feature_type is not None:
        queryset = queryset.filter(feature_type=feature_type)

    if order_by is not None:
        queryset = queryset.order_by(*_normalize_ordering(order_by))

    return queryset


def get_unsupported_payment_provider_features(
    *,
    provider_id=None,
    feature_type=None,
    order_by=None,
    optimize=True,
):
    """Return features not supported by their respective providers."""
    queryset = get_payment_provider_feature_queryset(
        optimize=optimize,
    ).filter(is_supported=False)

    if provider_id is not None:
        normalized_provider_id = _normalize_provider_id(provider_id)

        if normalized_provider_id is None:
            return queryset.none()

        queryset = queryset.filter(provider_id=normalized_provider_id)

    if feature_type is not None:
        queryset = queryset.filter(feature_type=feature_type)

    if order_by is not None:
        queryset = queryset.order_by(*_normalize_ordering(order_by))

    return queryset


def get_enabled_payment_provider_features(
    *,
    provider_id=None,
    feature_type=None,
    order_by=None,
    optimize=True,
):
    """Return enabled payment provider features."""
    queryset = get_payment_provider_feature_queryset(
        optimize=optimize,
    ).filter(is_enabled=True)

    if provider_id is not None:
        normalized_provider_id = _normalize_provider_id(provider_id)

        if normalized_provider_id is None:
            return queryset.none()

        queryset = queryset.filter(provider_id=normalized_provider_id)

    if feature_type is not None:
        queryset = queryset.filter(feature_type=feature_type)

    if order_by is not None:
        queryset = queryset.order_by(*_normalize_ordering(order_by))

    return queryset


def get_disabled_payment_provider_features(
    *,
    provider_id=None,
    feature_type=None,
    order_by=None,
    optimize=True,
):
    """Return disabled payment provider features."""
    queryset = get_payment_provider_feature_queryset(
        optimize=optimize,
    ).filter(is_enabled=False)

    if provider_id is not None:
        normalized_provider_id = _normalize_provider_id(provider_id)

        if normalized_provider_id is None:
            return queryset.none()

        queryset = queryset.filter(provider_id=normalized_provider_id)

    if feature_type is not None:
        queryset = queryset.filter(feature_type=feature_type)

    if order_by is not None:
        queryset = queryset.order_by(*_normalize_ordering(order_by))

    return queryset


def get_test_supported_payment_provider_features(
    *,
    provider_id=None,
    is_enabled=None,
    order_by=None,
    optimize=True,
):
    """Return features available in test processing environments."""
    queryset = get_payment_provider_feature_queryset(
        optimize=optimize,
    ).filter(is_test_supported=True)

    if provider_id is not None:
        normalized_provider_id = _normalize_provider_id(provider_id)

        if normalized_provider_id is None:
            return queryset.none()

        queryset = queryset.filter(provider_id=normalized_provider_id)

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    if order_by is not None:
        queryset = queryset.order_by(*_normalize_ordering(order_by))

    return queryset


def get_live_supported_payment_provider_features(
    *,
    provider_id=None,
    is_enabled=None,
    order_by=None,
    optimize=True,
):
    """Return features available in live processing environments."""
    queryset = get_payment_provider_feature_queryset(
        optimize=optimize,
    ).filter(is_live_supported=True)

    if provider_id is not None:
        normalized_provider_id = _normalize_provider_id(provider_id)

        if normalized_provider_id is None:
            return queryset.none()

        queryset = queryset.filter(provider_id=normalized_provider_id)

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    if order_by is not None:
        queryset = queryset.order_by(*_normalize_ordering(order_by))

    return queryset


def get_system_payment_provider_features(
    *,
    provider_id=None,
    is_supported=None,
    is_enabled=None,
    order_by=None,
    optimize=True,
):
    """Return platform-defined system features."""
    queryset = get_payment_provider_feature_queryset(
        optimize=optimize,
    ).filter(is_system=True)

    if provider_id is not None:
        normalized_provider_id = _normalize_provider_id(provider_id)

        if normalized_provider_id is None:
            return queryset.none()

        queryset = queryset.filter(provider_id=normalized_provider_id)

    if is_supported is not None:
        queryset = queryset.filter(is_supported=is_supported)

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    if order_by is not None:
        queryset = queryset.order_by(*_normalize_ordering(order_by))

    return queryset


def get_custom_payment_provider_features(
    *,
    provider_id=None,
    is_supported=None,
    is_enabled=None,
    order_by=None,
    optimize=True,
):
    """Return features that are not platform-defined system features."""
    queryset = get_payment_provider_feature_queryset(
        optimize=optimize,
    ).filter(is_system=False)

    if provider_id is not None:
        normalized_provider_id = _normalize_provider_id(provider_id)

        if normalized_provider_id is None:
            return queryset.none()

        queryset = queryset.filter(provider_id=normalized_provider_id)

    if is_supported is not None:
        queryset = queryset.filter(is_supported=is_supported)

    if is_enabled is not None:
        queryset = queryset.filter(is_enabled=is_enabled)

    if order_by is not None:
        queryset = queryset.order_by(*_normalize_ordering(order_by))

    return queryset


def search_payment_provider_features(
    search_term,
    *,
    provider_id=None,
    feature_type=None,
    is_supported=None,
    is_enabled=None,
    is_test_supported=None,
    is_live_supported=None,
    is_system=None,
    order_by=None,
    limit=None,
    optimize=True,
):
    """Search feature codes, names, descriptions, and provider identity."""
    if not isinstance(search_term, str) or not search_term.strip():
        return get_payment_provider_feature_queryset(
            optimize=optimize,
        ).none()

    queryset = get_payment_provider_feature_queryset(
        optimize=optimize,
    ).filter(
        Q(code__icontains=search_term.strip())
        | Q(name__icontains=search_term.strip())
        | Q(description__icontains=search_term.strip())
        | Q(provider__name__icontains=search_term.strip())
        | Q(provider__code__icontains=search_term.strip())
    )

    if provider_id is not None:
        normalized_provider_id = _normalize_provider_id(provider_id)

        if normalized_provider_id is None:
            return queryset.none()

        queryset = queryset.filter(provider_id=normalized_provider_id)

    if feature_type is not None:
        queryset = queryset.filter(feature_type=feature_type)

    boolean_filters = {
        "is_supported": is_supported,
        "is_enabled": is_enabled,
        "is_test_supported": is_test_supported,
        "is_live_supported": is_live_supported,
        "is_system": is_system,
    }

    for field, value in boolean_filters.items():
        if value is not None:
            queryset = queryset.filter(**{field: value})

    if order_by is not None:
        queryset = queryset.order_by(*_normalize_ordering(order_by))

    if limit is not None:
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 0:
            raise ValueError("Limit must be a non-negative integer.")

        queryset = queryset[:limit]

    return queryset


def payment_provider_feature_exists(
    *,
    feature_id=None,
    provider_id=None,
    code=None,
    name=None,
    exclude_id=None,
):
    """
    Check whether a feature exists using one or more identifying fields.

    When multiple identifying fields are supplied, all supplied conditions
    must match the same feature.
    """
    queryset = get_payment_provider_feature_queryset(
        optimize=False,
    )

    if feature_id is not None:
        normalized_id = _normalize_feature_id(feature_id)

        if normalized_id is None:
            return False

        queryset = queryset.filter(pk=normalized_id)

    if provider_id is not None:
        normalized_provider_id = _normalize_provider_id(provider_id)

        if normalized_provider_id is None:
            return False

        queryset = queryset.filter(provider_id=normalized_provider_id)

    if code is not None:
        if not isinstance(code, str) or not code.strip():
            return False

        queryset = queryset.filter(code__iexact=code.strip().lower())

    if name is not None:
        if not isinstance(name, str) or not name.strip():
            return False

        queryset = queryset.filter(name__iexact=name.strip())

    if exclude_id is not None:
        normalized_exclude_id = _normalize_feature_id(exclude_id)

        if normalized_exclude_id is None:
            return False

        queryset = queryset.exclude(pk=normalized_exclude_id)

    if (
        feature_id is None
        and provider_id is None
        and code is None
        and name is None
    ):
        return False

    return queryset.exists()


def count_payment_provider_features(
    *,
    provider_id=None,
    feature_type=None,
    is_supported=None,
    is_enabled=None,
    is_test_supported=None,
    is_live_supported=None,
    is_system=None,
):
    """Count features matching the supplied filters."""
    queryset = get_payment_provider_feature_queryset(
        optimize=False,
    )

    if provider_id is not None:
        normalized_provider_id = _normalize_provider_id(provider_id)

        if normalized_provider_id is None:
            return 0

        queryset = queryset.filter(provider_id=normalized_provider_id)

    if feature_type is not None:
        queryset = queryset.filter(feature_type=feature_type)

    boolean_filters = {
        "is_supported": is_supported,
        "is_enabled": is_enabled,
        "is_test_supported": is_test_supported,
        "is_live_supported": is_live_supported,
        "is_system": is_system,
    }

    for field, value in boolean_filters.items():
        if value is not None:
            queryset = queryset.filter(**{field: value})

    return queryset.count()


def get_payment_provider_feature_types():
    """Return the available payment provider feature type choices."""
    return PaymentProviderFeature.FeatureType.choices


def get_payment_provider_feature_type_values():
    """Return the available payment provider feature type values."""
    return [
        value
        for value, _label in PaymentProviderFeature.FeatureType.choices
    ]


def get_payment_provider_feature_ids(
    *,
    provider_id=None,
    feature_type=None,
    is_supported=None,
    is_enabled=None,
    is_test_supported=None,
    is_live_supported=None,
    is_system=None,
):
    """Return feature UUIDs matching the supplied filters."""
    queryset = get_payment_provider_feature_queryset(
        optimize=False,
    )

    if provider_id is not None:
        normalized_provider_id = _normalize_provider_id(provider_id)

        if normalized_provider_id is None:
            return queryset.none().values_list("id", flat=True)

        queryset = queryset.filter(provider_id=normalized_provider_id)

    if feature_type is not None:
        queryset = queryset.filter(feature_type=feature_type)

    boolean_filters = {
        "is_supported": is_supported,
        "is_enabled": is_enabled,
        "is_test_supported": is_test_supported,
        "is_live_supported": is_live_supported,
        "is_system": is_system,
    }

    for field, value in boolean_filters.items():
        if value is not None:
            queryset = queryset.filter(**{field: value})

    return queryset.values_list("id", flat=True)


def get_payment_provider_feature_values(
    *,
    fields=None,
    provider_id=None,
    feature_type=None,
    is_supported=None,
    is_enabled=None,
    is_test_supported=None,
    is_live_supported=None,
    is_system=None,
):
    """Return selected feature fields as dictionaries."""
    if fields is None:
        fields = (
            "id",
            "provider_id",
            "code",
            "name",
            "feature_type",
            "is_supported",
            "is_enabled",
            "is_test_supported",
            "is_live_supported",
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
        for field in PaymentProviderFeature._meta.concrete_fields
    }

    invalid_fields = set(fields) - allowed_fields

    if invalid_fields:
        raise ValueError(
            f"Unsupported payment provider feature fields: "
            f"{', '.join(sorted(invalid_fields))}"
        )

    queryset = get_payment_provider_feature_queryset(
        optimize=False,
    )

    if provider_id is not None:
        normalized_provider_id = _normalize_provider_id(provider_id)

        if normalized_provider_id is None:
            return queryset.none().values(*fields)

        queryset = queryset.filter(provider_id=normalized_provider_id)

    if feature_type is not None:
        queryset = queryset.filter(feature_type=feature_type)

    boolean_filters = {
        "is_supported": is_supported,
        "is_enabled": is_enabled,
        "is_test_supported": is_test_supported,
        "is_live_supported": is_live_supported,
        "is_system": is_system,
    }

    for field, value in boolean_filters.items():
        if value is not None:
            queryset = queryset.filter(**{field: value})

    return queryset.values(*fields)