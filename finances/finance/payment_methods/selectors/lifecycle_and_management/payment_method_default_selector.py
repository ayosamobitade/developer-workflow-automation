from django.db.models import F, Q

from core.finance.payment_methods.models.lifecycle_and_management.payment_method_default import (
    PaymentMethodDefault,
)


def get_payment_method_default_queryset():
    """
    Return the base queryset for payment method defaults.

    Related ownership, payment method, content type, and payment method
    classification records are loaded eagerly to minimize database queries.
    """
    return (
        PaymentMethodDefault.objects.select_related(
            "owner_content_type",
            "payment_method",
            "payment_method__payment_method_type",
            "payment_method__payment_method_type__category",
            "payment_method__provider",
            "payment_method_owner",
            "payment_method_owner__owner_content_type",
        )
        .all()
    )


def get_payment_method_default_by_id(default_id):
    """Return a payment method default by its primary key."""
    return get_payment_method_default_queryset().filter(pk=default_id).first()


def get_payment_method_defaults(
    *,
    owner_content_type_id=None,
    owner_object_id=None,
    payment_method_owner_id=None,
    payment_method_id=None,
    is_active=None,
):
    """
    Return payment method defaults matching the supplied filters.

    Unspecified filters are ignored.
    """
    queryset = get_payment_method_default_queryset()

    if owner_content_type_id is not None:
        queryset = queryset.filter(
            owner_content_type_id=owner_content_type_id
        )

    if owner_object_id is not None:
        queryset = queryset.filter(owner_object_id=str(owner_object_id))

    if payment_method_owner_id is not None:
        queryset = queryset.filter(
            payment_method_owner_id=payment_method_owner_id
        )

    if payment_method_id is not None:
        queryset = queryset.filter(payment_method_id=payment_method_id)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset


def get_payment_method_defaults_for_owner(
    owner_content_type,
    owner_object_id,
):
    """Return all default records belonging to a generic owner."""
    return get_payment_method_defaults(
        owner_content_type_id=getattr(
            owner_content_type,
            "pk",
            owner_content_type,
        ),
        owner_object_id=owner_object_id,
    )


def get_active_payment_method_default_for_owner(
    owner_content_type,
    owner_object_id,
):
    """Return the active default configured for a generic owner."""
    return get_payment_method_defaults_for_owner(
        owner_content_type,
        owner_object_id,
    ).filter(is_active=True).first()


def get_inactive_payment_method_defaults_for_owner(
    owner_content_type,
    owner_object_id,
):
    """Return inactive default records belonging to a generic owner."""
    return get_payment_method_defaults_for_owner(
        owner_content_type,
        owner_object_id,
    ).filter(is_active=False)


def get_payment_method_defaults_by_payment_method(payment_method):
    """Return defaults referencing a payment method."""
    payment_method_id = getattr(payment_method, "pk", payment_method)

    return get_payment_method_defaults(
        payment_method_id=payment_method_id
    )


def get_payment_method_defaults_by_ownership(payment_method_owner):
    """Return defaults associated with a payment method ownership record."""
    ownership_id = getattr(
        payment_method_owner,
        "pk",
        payment_method_owner,
    )

    return get_payment_method_defaults(
        payment_method_owner_id=ownership_id
    )


def get_active_payment_method_defaults():
    """Return all currently active default configurations."""
    return get_payment_method_defaults(is_active=True)


def get_inactive_payment_method_defaults():
    """Return all retained inactive default configurations."""
    return get_payment_method_defaults(is_active=False)


def get_payment_method_defaults_by_owner_content_type(content_type):
    """Return defaults associated with a particular owner content type."""
    content_type_id = getattr(content_type, "pk", content_type)

    return get_payment_method_defaults(
        owner_content_type_id=content_type_id
    )


def get_available_payment_method_defaults():
    """
    Return active defaults whose payment method and ownership are usable.

    The query mirrors the availability requirements represented by the
    PaymentMethod and PaymentMethodOwner models.
    """
    return (
        get_active_payment_method_defaults()
        .filter(
            payment_method__is_active=True,
            payment_method__status="ACTIVE",
            payment_method_owner__status="ACTIVE",
            payment_method_owner__payment_method_id=F("payment_method_id"),
        )
        .filter(
            Q(payment_method__verification_status="NOT_REQUIRED")
            | Q(payment_method__verification_status="VERIFIED")
        )
        .filter(
            payment_method_owner__owner_content_type_id=F(
                "owner_content_type_id"
            ),
            payment_method_owner__owner_object_id=F("owner_object_id"),
        )
    )


def get_unavailable_payment_method_defaults():
    """
    Return active defaults that fail one or more availability conditions.

    Inactive records are excluded because they are not configured as
    current defaults, regardless of the state of their related records.
    """
    available_ids = get_available_payment_method_defaults().values("pk")

    return get_active_payment_method_defaults().exclude(
        pk__in=available_ids
    )


def get_payment_method_defaults_for_payment_method_owner(
    owner_content_type,
    owner_object_id,
):
    """
    Return defaults for an owner, including their ownership relationships.
    """
    return get_payment_method_defaults_for_owner(
        owner_content_type,
        owner_object_id,
    ).order_by(
        "-is_active",
        "-created_at",
    )


def get_payment_method_defaults_by_payment_method_status(status):
    """Return defaults whose payment method has the specified status."""
    return get_payment_method_default_queryset().filter(
        payment_method__status=status
    )


def get_payment_method_defaults_by_payment_method_type(
    payment_method_type,
):
    """Return defaults referencing a specified payment method type."""
    payment_method_type_id = getattr(
        payment_method_type,
        "pk",
        payment_method_type,
    )

    return get_payment_method_default_queryset().filter(
        payment_method__payment_method_type_id=payment_method_type_id
    )


def get_payment_method_defaults_by_payment_method_provider(provider):
    """Return defaults referencing payment methods from a provider."""
    provider_id = getattr(provider, "pk", provider)

    return get_payment_method_default_queryset().filter(
        payment_method__provider_id=provider_id
    )


def get_payment_method_defaults_by_ownership_status(status):
    """Return defaults whose associated ownership has the given status."""
    return get_payment_method_default_queryset().filter(
        payment_method_owner__status=status
    )


def get_payment_method_defaults_created_between(start_date, end_date):
    """Return defaults created within the inclusive date range."""
    return get_payment_method_default_queryset().filter(
        created_at__gte=start_date,
        created_at__lte=end_date,
    )


def get_recent_payment_method_defaults(limit=10):
    """Return the most recently created defaults."""
    queryset = get_payment_method_default_queryset().order_by(
        "-created_at"
    )

    if limit is None:
        return queryset

    return queryset[:max(0, limit)]


def get_recent_payment_method_defaults_for_owner(
    owner_content_type,
    owner_object_id,
    limit=10,
):
    """Return the most recently created defaults for a generic owner."""
    queryset = get_payment_method_defaults_for_owner(
        owner_content_type,
        owner_object_id,
    ).order_by("-created_at")

    if limit is None:
        return queryset

    return queryset[:max(0, limit)]


def search_payment_method_defaults(search_term):
    """
    Search defaults by owner reference, notes, and payment method details.

    An empty search term returns the unfiltered base queryset.
    """
    if not search_term:
        return get_payment_method_default_queryset()

    search_term = str(search_term).strip()

    if not search_term:
        return get_payment_method_default_queryset()

    return (
        get_payment_method_default_queryset()
        .filter(
            Q(owner_object_id__icontains=search_term)
            | Q(notes__icontains=search_term)
            | Q(payment_method__display_name__icontains=search_term)
            | Q(payment_method__nickname__icontains=search_term)
            | Q(
                payment_method__masked_identifier__icontains=search_term
            )
            | Q(
                payment_method__payment_method_type__name__icontains=search_term
            )
            | Q(
                payment_method__payment_method_type__display_name__icontains=search_term
            )
            | Q(
                payment_method__provider__name__icontains=search_term
            )
            | Q(
                payment_method__provider__display_name__icontains=search_term
            )
        )
        .distinct()
    )


def get_payment_method_default_count(
    *,
    owner_content_type_id=None,
    owner_object_id=None,
    payment_method_owner_id=None,
    payment_method_id=None,
    is_active=None,
):
    """Return the number of defaults matching the supplied filters."""
    return get_payment_method_defaults(
        owner_content_type_id=owner_content_type_id,
        owner_object_id=owner_object_id,
        payment_method_owner_id=payment_method_owner_id,
        payment_method_id=payment_method_id,
        is_active=is_active,
    ).count()


def payment_method_default_exists(**filters):
    """
    Check whether a default exists using supported model field filters.

    Only explicitly supported filters are accepted to prevent accidental
    filtering through unrelated or expensive model relationships.
    """
    allowed_filters = {
        "id",
        "owner_content_type",
        "owner_content_type_id",
        "owner_object_id",
        "payment_method_owner",
        "payment_method_owner_id",
        "payment_method",
        "payment_method_id",
        "is_active",
    }

    unsupported_filters = set(filters) - allowed_filters

    if unsupported_filters:
        raise ValueError(
            "Unsupported payment method default filter(s): "
            f"{', '.join(sorted(unsupported_filters))}"
        )

    return get_payment_method_default_queryset().filter(
        **filters
    ).exists()


def payment_method_default_exists_for_owner(
    owner_content_type,
    owner_object_id,
):
    """Check whether any default record exists for a generic owner."""
    return get_payment_method_defaults_for_owner(
        owner_content_type,
        owner_object_id,
    ).exists()


def has_active_payment_method_default(
    owner_content_type,
    owner_object_id,
):
    """Check whether an owner has an active default configuration."""
    return get_active_payment_method_default_for_owner(
        owner_content_type,
        owner_object_id,
    ) is not None


def has_available_payment_method_default(
    owner_content_type,
    owner_object_id,
):
    """Check whether an owner has an available active default."""
    return get_available_payment_method_defaults().filter(
        owner_content_type_id=getattr(
            owner_content_type,
            "pk",
            owner_content_type,
        ),
        owner_object_id=str(owner_object_id),
    ).exists()


def get_payment_method_defaults_ordered_by_owner():
    """Return defaults grouped by owner and ordered by creation date."""
    return get_payment_method_default_queryset().order_by(
        "owner_content_type_id",
        "owner_object_id",
        "-created_at",
    )


def get_payment_method_defaults_ordered_by_payment_method_usage():
    """
    Return defaults ordered by the last time their payment method was used.

    Payment methods that have never been used are placed last.
    """
    return get_payment_method_default_queryset().order_by(
        F("payment_method__last_used_at").desc(nulls_last=True),
        "-created_at",
    )


def get_payment_method_defaults_with_payment_method(
    payment_method_id,
):
    """Return defaults with their associated payment method details."""
    return (
        get_payment_method_default_queryset()
        .filter(payment_method_id=payment_method_id)
        .order_by("-created_at")
    )


def get_payment_method_defaults_with_ownership(
    payment_method_owner_id,
):
    """Return defaults with their associated ownership details."""
    return (
        get_payment_method_default_queryset()
        .filter(payment_method_owner_id=payment_method_owner_id)
        .order_by("-created_at")
    )


def get_payment_method_defaults_with_notes():
    """Return defaults that contain internal notes."""
    return get_payment_method_default_queryset().exclude(
        notes=""
    )


def get_payment_method_defaults_without_notes():
    """Return defaults that do not contain internal notes."""
    return get_payment_method_default_queryset().filter(
        notes=""
    )


def get_payment_method_defaults_for_owner_ordered_by_status(
    owner_content_type,
    owner_object_id,
):
    """Return an owner's defaults with active records listed first."""
    return get_payment_method_defaults_for_owner(
        owner_content_type,
        owner_object_id,
    ).order_by(
        "-is_active",
        "-updated_at",
    )