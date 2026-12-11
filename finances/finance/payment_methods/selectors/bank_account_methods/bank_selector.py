from django.db.models import Q, QuerySet

from core.finance.payment_methods.models.bank_account_methods.bank import Bank


def get_bank_queryset(
    *,
    country_code=None,
    country_name=None,
    bank_type=None,
    code=None,
    slug=None,
    swift_code=None,
    routing_number=None,
    is_active=None,
    is_verified=None,
    is_available=None,
    supports_local_transfers=None,
    supports_international_transfers=None,
    supports_transfers=None,
    display_order_min=None,
    display_order_max=None,
    created_after=None,
    created_before=None,
    updated_after=None,
    updated_before=None,
    search=None,
    metadata=None,
    order_by=None,
) -> QuerySet:
    """
    Return an optimized Bank queryset with optional filtering.

    Results follow the model's default ordering unless explicit ordering
    fields are supplied.
    """
    queryset = Bank.objects.all()

    if country_code is not None:
        queryset = queryset.filter(country_code__iexact=country_code.strip())

    if country_name is not None:
        queryset = queryset.filter(country_name__icontains=country_name.strip())

    if bank_type is not None:
        if isinstance(bank_type, (list, tuple, set)):
            queryset = queryset.filter(bank_type__in=bank_type)
        else:
            queryset = queryset.filter(bank_type=bank_type)

    if code is not None:
        queryset = queryset.filter(code__iexact=code.strip())

    if slug is not None:
        queryset = queryset.filter(slug__iexact=slug.strip())

    if swift_code is not None:
        queryset = queryset.filter(swift_code__iexact=swift_code.strip())

    if routing_number is not None:
        queryset = queryset.filter(routing_number__iexact=routing_number.strip())

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if is_verified is not None:
        queryset = queryset.filter(is_verified=is_verified)

    if is_available is not None:
        queryset = queryset.filter(
            is_active=is_available,
            is_verified=is_available,
        )

    if supports_local_transfers is not None:
        queryset = queryset.filter(
            supports_local_transfers=supports_local_transfers
        )

    if supports_international_transfers is not None:
        queryset = queryset.filter(
            supports_international_transfers=supports_international_transfers
        )

    if supports_transfers is True:
        queryset = queryset.filter(
            Q(supports_local_transfers=True)
            | Q(supports_international_transfers=True)
        )
    elif supports_transfers is False:
        queryset = queryset.filter(
            supports_local_transfers=False,
            supports_international_transfers=False,
        )

    if display_order_min is not None:
        queryset = queryset.filter(display_order__gte=display_order_min)

    if display_order_max is not None:
        queryset = queryset.filter(display_order__lte=display_order_max)

    if created_after is not None:
        queryset = queryset.filter(created_at__gte=created_after)

    if created_before is not None:
        queryset = queryset.filter(created_at__lte=created_before)

    if updated_after is not None:
        queryset = queryset.filter(updated_at__gte=updated_after)

    if updated_before is not None:
        queryset = queryset.filter(updated_at__lte=updated_before)

    if metadata is not None:
        if isinstance(metadata, dict):
            for key, value in metadata.items():
                queryset = queryset.filter(**{f"metadata__{key}": value})
        else:
            queryset = queryset.filter(metadata=metadata)

    if search:
        search_term = search.strip()
        if search_term:
            queryset = queryset.filter(
                Q(name__icontains=search_term)
                | Q(display_name__icontains=search_term)
                | Q(code__icontains=search_term)
                | Q(country_code__icontains=search_term)
                | Q(country_name__icontains=search_term)
                | Q(swift_code__icontains=search_term)
                | Q(routing_number__icontains=search_term)
                | Q(slug__icontains=search_term)
            )

    if order_by:
        allowed_fields = {
            "name",
            "display_name",
            "slug",
            "code",
            "country_code",
            "country_name",
            "bank_type",
            "swift_code",
            "routing_number",
            "display_order",
            "is_active",
            "is_verified",
            "created_at",
            "updated_at",
        }

        ordering = (
            [order_by]
            if isinstance(order_by, str)
            else list(order_by)
        )

        valid_ordering = []
        for field in ordering:
            if not isinstance(field, str):
                continue

            field_name = field.lstrip("-")
            if field_name in allowed_fields:
                valid_ordering.append(field)

        if valid_ordering:
            queryset = queryset.order_by(*valid_ordering)

    return queryset


def get_banks(
    *,
    country_code=None,
    country_name=None,
    bank_type=None,
    code=None,
    slug=None,
    swift_code=None,
    routing_number=None,
    is_active=None,
    is_verified=None,
    is_available=None,
    supports_local_transfers=None,
    supports_international_transfers=None,
    supports_transfers=None,
    display_order_min=None,
    display_order_max=None,
    created_after=None,
    created_before=None,
    updated_after=None,
    updated_before=None,
    search=None,
    metadata=None,
    order_by=None,
) -> QuerySet:
    """Return banks matching the supplied filters."""
    return get_bank_queryset(
        country_code=country_code,
        country_name=country_name,
        bank_type=bank_type,
        code=code,
        slug=slug,
        swift_code=swift_code,
        routing_number=routing_number,
        is_active=is_active,
        is_verified=is_verified,
        is_available=is_available,
        supports_local_transfers=supports_local_transfers,
        supports_international_transfers=supports_international_transfers,
        supports_transfers=supports_transfers,
        display_order_min=display_order_min,
        display_order_max=display_order_max,
        created_after=created_after,
        created_before=created_before,
        updated_after=updated_after,
        updated_before=updated_before,
        search=search,
        metadata=metadata,
        order_by=order_by,
    )


def get_bank_by_id(bank_id) -> Bank | None:
    """Return a bank by its primary key."""
    return Bank.objects.filter(pk=bank_id).first()


def get_bank_by_slug(slug: str) -> Bank | None:
    """Return a bank by its unique slug."""
    if not slug:
        return None
    return Bank.objects.filter(slug__iexact=slug.strip()).first()


def get_bank_by_code(country_code: str, code: str) -> Bank | None:
    """Return a bank by its country-specific institution code."""
    if not country_code or not code:
        return None

    return Bank.objects.filter(
        country_code__iexact=country_code.strip(),
        code__iexact=code.strip(),
    ).first()


def get_bank_by_swift_code(swift_code: str) -> Bank | None:
    """Return a bank by its SWIFT/BIC code."""
    if not swift_code:
        return None
    return Bank.objects.filter(swift_code__iexact=swift_code.strip()).first()


def get_banks_by_country(country_code: str) -> QuerySet:
    """Return all banks registered in a country."""
    return Bank.objects.filter(country_code__iexact=country_code.strip())


def get_active_banks(*, country_code=None) -> QuerySet:
    """Return active banks, optionally limited to a country."""
    queryset = Bank.objects.filter(is_active=True)
    if country_code:
        queryset = queryset.filter(country_code__iexact=country_code.strip())
    return queryset


def get_inactive_banks(*, country_code=None) -> QuerySet:
    """Return inactive banks, optionally limited to a country."""
    queryset = Bank.objects.filter(is_active=False)
    if country_code:
        queryset = queryset.filter(country_code__iexact=country_code.strip())
    return queryset


def get_verified_banks(*, country_code=None) -> QuerySet:
    """Return verified banks, optionally limited to a country."""
    queryset = Bank.objects.filter(is_verified=True)
    if country_code:
        queryset = queryset.filter(country_code__iexact=country_code.strip())
    return queryset


def get_unverified_banks(*, country_code=None) -> QuerySet:
    """Return unverified banks, optionally limited to a country."""
    queryset = Bank.objects.filter(is_verified=False)
    if country_code:
        queryset = queryset.filter(country_code__iexact=country_code.strip())
    return queryset


def get_available_banks(*, country_code=None) -> QuerySet:
    """Return banks that can be selected for new bank account methods."""
    queryset = Bank.objects.filter(is_active=True, is_verified=True)
    if country_code:
        queryset = queryset.filter(country_code__iexact=country_code.strip())
    return queryset


def get_unavailable_banks(*, country_code=None) -> QuerySet:
    """Return banks that are not currently available for selection."""
    queryset = Bank.objects.filter(
        Q(is_active=False) | Q(is_verified=False)
    )
    if country_code:
        queryset = queryset.filter(country_code__iexact=country_code.strip())
    return queryset


def get_banks_by_type(bank_type: str, *, country_code=None) -> QuerySet:
    """Return banks of a particular type."""
    queryset = Bank.objects.filter(bank_type=bank_type)
    if country_code:
        queryset = queryset.filter(country_code__iexact=country_code.strip())
    return queryset


def get_banks_supporting_local_transfers(*, country_code=None) -> QuerySet:
    """Return banks supporting domestic transfers."""
    queryset = Bank.objects.filter(supports_local_transfers=True)
    if country_code:
        queryset = queryset.filter(country_code__iexact=country_code.strip())
    return queryset


def get_banks_supporting_international_transfers(
    *,
    country_code=None,
) -> QuerySet:
    """Return banks supporting international transfers."""
    queryset = Bank.objects.filter(supports_international_transfers=True)
    if country_code:
        queryset = queryset.filter(country_code__iexact=country_code.strip())
    return queryset


def get_banks_supporting_transfers(*, country_code=None) -> QuerySet:
    """Return banks supporting at least one transfer type."""
    queryset = Bank.objects.filter(
        Q(supports_local_transfers=True)
        | Q(supports_international_transfers=True)
    )
    if country_code:
        queryset = queryset.filter(country_code__iexact=country_code.strip())
    return queryset


def get_banks_without_transfer_support(*, country_code=None) -> QuerySet:
    """Return banks that support neither domestic nor international transfers."""
    queryset = Bank.objects.filter(
        supports_local_transfers=False,
        supports_international_transfers=False,
    )
    if country_code:
        queryset = queryset.filter(country_code__iexact=country_code.strip())
    return queryset


def get_banks_by_routing_number(routing_number: str) -> QuerySet:
    """Return banks matching a domestic routing or clearing identifier."""
    if not routing_number:
        return Bank.objects.none()

    return Bank.objects.filter(routing_number__iexact=routing_number.strip())


def get_banks_by_country_and_type(
    country_code: str,
    bank_type: str,
) -> QuerySet:
    """Return banks matching both country and institution type."""
    return Bank.objects.filter(
        country_code__iexact=country_code.strip(),
        bank_type=bank_type,
    )


def get_banks_ordered_for_display(*, country_code=None) -> QuerySet:
    """Return banks in their configured display order."""
    queryset = Bank.objects.all()
    if country_code:
        queryset = queryset.filter(country_code__iexact=country_code.strip())

    return queryset.order_by("display_order", "name", "id")


def get_recent_banks(*, days=30, country_code=None) -> QuerySet:
    """Return banks created within the requested number of days."""
    from datetime import timedelta

    from django.utils import timezone

    if days < 0:
        raise ValueError("days must be greater than or equal to zero.")

    cutoff = timezone.now() - timedelta(days=days)
    queryset = Bank.objects.filter(created_at__gte=cutoff)

    if country_code:
        queryset = queryset.filter(country_code__iexact=country_code.strip())

    return queryset


def get_banks_created_between(start, end) -> QuerySet:
    """Return banks created within an inclusive datetime range."""
    if start > end:
        raise ValueError("start must not be later than end.")

    return Bank.objects.filter(
        created_at__gte=start,
        created_at__lte=end,
    )


def get_banks_updated_between(start, end) -> QuerySet:
    """Return banks updated within an inclusive datetime range."""
    if start > end:
        raise ValueError("start must not be later than end.")

    return Bank.objects.filter(
        updated_at__gte=start,
        updated_at__lte=end,
    )


def get_bank_count(*, country_code=None, is_active=None, is_verified=None):
    """Return the number of banks matching the supplied filters."""
    queryset = Bank.objects.all()

    if country_code:
        queryset = queryset.filter(country_code__iexact=country_code.strip())

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if is_verified is not None:
        queryset = queryset.filter(is_verified=is_verified)

    return queryset.count()