from uuid import UUID

from django.db.models import Q, QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_credentials.payment_provider_access_token import (
    PaymentProviderAccessToken,
)


DEFAULT_ORDERING = ("-created_at",)
ALLOWED_ORDERING_FIELDS = {
    "name",
    "token_type",
    "environment",
    "status",
    "is_active",
    "issued_at",
    "expires_at",
    "last_used_at",
    "last_refreshed_at",
    "refresh_failure_count",
    "created_at",
    "updated_at",
}

SAFE_VALUE_FIELDS = (
    "id",
    "provider_id",
    "provider_account_id",
    "name",
    "token_type",
    "environment",
    "token_prefix",
    "scopes",
    "status",
    "is_active",
    "issued_at",
    "expires_at",
    "last_used_at",
    "revoked_at",
    "last_refreshed_at",
    "refresh_failure_count",
    "created_at",
    "updated_at",
)


def _normalize_uuid(value):
    if isinstance(value, UUID):
        return value

    if not value:
        return None

    try:
        return UUID(str(value))
    except (TypeError, ValueError, AttributeError):
        return None


def _normalize_ordering(ordering=None):
    if not ordering:
        return DEFAULT_ORDERING

    if isinstance(ordering, str):
        ordering = (ordering,)

    normalized = []

    for field in ordering:
        if not isinstance(field, str):
            continue

        descending = field.startswith("-")
        field_name = field[1:] if descending else field

        if field_name not in ALLOWED_ORDERING_FIELDS:
            continue

        normalized.append(f"-{field_name}" if descending else field_name)

    return tuple(normalized) or DEFAULT_ORDERING


def get_payment_provider_access_token_queryset(
    *,
    with_relations=True,
    for_update=False,
):
    """
    Return the base access-token queryset.

    Related provider and provider-account records are loaded in the same
    query by default. Use for_update=True inside a transaction when a caller
    needs to lock selected token rows before modifying them.
    """
    queryset = PaymentProviderAccessToken.objects.all()

    if with_relations:
        queryset = queryset.select_related(
            "provider",
            "provider_account",
        )

    if for_update:
        queryset = queryset.select_for_update()

    return queryset


def get_all_payment_provider_access_tokens(
    *,
    ordering=None,
    with_relations=True,
):
    return get_payment_provider_access_token_queryset(
        with_relations=with_relations,
    ).order_by(*_normalize_ordering(ordering))


def get_payment_provider_access_token_by_id(
    token_id,
    *,
    with_relations=True,
):
    normalized_id = _normalize_uuid(token_id)

    if normalized_id is None:
        return None

    return get_payment_provider_access_token_queryset(
        with_relations=with_relations,
    ).filter(pk=normalized_id).first()


def get_payment_provider_access_token_by_id_for_update(token_id):
    normalized_id = _normalize_uuid(token_id)

    if normalized_id is None:
        return None

    return get_payment_provider_access_token_queryset(
        for_update=True,
    ).filter(pk=normalized_id).first()


def get_payment_provider_access_tokens_by_provider(
    provider,
    *,
    environment=None,
    status=None,
    is_active=None,
    ordering=None,
    with_relations=True,
):
    queryset = get_payment_provider_access_token_queryset(
        with_relations=with_relations,
    )

    provider_id = getattr(provider, "pk", provider)
    if provider_id is None:
        return queryset.none()

    queryset = queryset.filter(provider_id=provider_id)

    if environment:
        queryset = queryset.filter(environment=environment)

    if status:
        queryset = queryset.filter(status=status)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset.order_by(*_normalize_ordering(ordering))


def get_payment_provider_access_tokens_by_provider_account(
    provider_account,
    *,
    environment=None,
    status=None,
    is_active=None,
    ordering=None,
    with_relations=True,
):
    queryset = get_payment_provider_access_token_queryset(
        with_relations=with_relations,
    )

    account_id = getattr(provider_account, "pk", provider_account)
    if account_id is None:
        return queryset.none()

    queryset = queryset.filter(provider_account_id=account_id)

    if environment:
        queryset = queryset.filter(environment=environment)

    if status:
        queryset = queryset.filter(status=status)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset.order_by(*_normalize_ordering(ordering))


def get_payment_provider_access_tokens_by_status(
    status,
    *,
    provider=None,
    environment=None,
    ordering=None,
    with_relations=True,
):
    queryset = get_payment_provider_access_token_queryset(
        with_relations=with_relations,
    ).filter(status=status)

    if provider is not None:
        provider_id = getattr(provider, "pk", provider)
        queryset = queryset.filter(provider_id=provider_id)

    if environment:
        queryset = queryset.filter(environment=environment)

    return queryset.order_by(*_normalize_ordering(ordering))


def get_payment_provider_access_tokens_by_environment(
    environment,
    *,
    provider=None,
    status=None,
    ordering=None,
    with_relations=True,
):
    queryset = get_payment_provider_access_token_queryset(
        with_relations=with_relations,
    ).filter(environment=environment)

    if provider is not None:
        provider_id = getattr(provider, "pk", provider)
        queryset = queryset.filter(provider_id=provider_id)

    if status:
        queryset = queryset.filter(status=status)

    return queryset.order_by(*_normalize_ordering(ordering))


def get_active_payment_provider_access_tokens(
    *,
    provider=None,
    provider_account=None,
    environment=None,
    ordering=None,
    with_relations=True,
):
    queryset = get_payment_provider_access_token_queryset(
        with_relations=with_relations,
    ).filter(
        is_active=True,
        status=PaymentProviderAccessToken.Status.ACTIVE,
        revoked_at__isnull=True,
    ).filter(
        Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now())
    )

    if provider is not None:
        provider_id = getattr(provider, "pk", provider)
        queryset = queryset.filter(provider_id=provider_id)

    if provider_account is not None:
        account_id = getattr(provider_account, "pk", provider_account)
        queryset = queryset.filter(provider_account_id=account_id)

    if environment:
        queryset = queryset.filter(environment=environment)

    return queryset.order_by(*_normalize_ordering(ordering))


def get_valid_payment_provider_access_tokens(
    *,
    provider=None,
    provider_account=None,
    environment=None,
    ordering=None,
    with_relations=True,
):
    return get_active_payment_provider_access_tokens(
        provider=provider,
        provider_account=provider_account,
        environment=environment,
        ordering=ordering,
        with_relations=with_relations,
    )


def get_inactive_payment_provider_access_tokens(
    *,
    provider=None,
    environment=None,
    ordering=None,
    with_relations=True,
):
    queryset = get_payment_provider_access_token_queryset(
        with_relations=with_relations,
    ).filter(is_active=False)

    if provider is not None:
        provider_id = getattr(provider, "pk", provider)
        queryset = queryset.filter(provider_id=provider_id)

    if environment:
        queryset = queryset.filter(environment=environment)

    return queryset.order_by(*_normalize_ordering(ordering))


def get_expired_payment_provider_access_tokens(
    *,
    provider=None,
    provider_account=None,
    environment=None,
    as_of=None,
    ordering=None,
    with_relations=True,
):
    as_of = as_of or timezone.now()

    queryset = get_payment_provider_access_token_queryset(
        with_relations=with_relations,
    ).filter(
        expires_at__isnull=False,
        expires_at__lte=as_of,
    )

    if provider is not None:
        provider_id = getattr(provider, "pk", provider)
        queryset = queryset.filter(provider_id=provider_id)

    if provider_account is not None:
        account_id = getattr(provider_account, "pk", provider_account)
        queryset = queryset.filter(provider_account_id=account_id)

    if environment:
        queryset = queryset.filter(environment=environment)

    return queryset.order_by(*_normalize_ordering(ordering))


def get_unexpired_payment_provider_access_tokens(
    *,
    provider=None,
    provider_account=None,
    environment=None,
    as_of=None,
    ordering=None,
    with_relations=True,
):
    as_of = as_of or timezone.now()

    queryset = get_payment_provider_access_token_queryset(
        with_relations=with_relations,
    ).filter(
        Q(expires_at__isnull=True) | Q(expires_at__gt=as_of)
    )

    if provider is not None:
        provider_id = getattr(provider, "pk", provider)
        queryset = queryset.filter(provider_id=provider_id)

    if provider_account is not None:
        account_id = getattr(provider_account, "pk", provider_account)
        queryset = queryset.filter(provider_account_id=account_id)

    if environment:
        queryset = queryset.filter(environment=environment)

    return queryset.order_by(*_normalize_ordering(ordering))


def get_revoked_payment_provider_access_tokens(
    *,
    provider=None,
    environment=None,
    ordering=None,
    with_relations=True,
):
    queryset = get_payment_provider_access_token_queryset(
        with_relations=with_relations,
    ).filter(
        status=PaymentProviderAccessToken.Status.REVOKED,
        revoked_at__isnull=False,
    )

    if provider is not None:
        provider_id = getattr(provider, "pk", provider)
        queryset = queryset.filter(provider_id=provider_id)

    if environment:
        queryset = queryset.filter(environment=environment)

    return queryset.order_by(*_normalize_ordering(ordering))


def get_pending_payment_provider_access_tokens(
    *,
    provider=None,
    environment=None,
    ordering=None,
    with_relations=True,
):
    return get_payment_provider_access_tokens_by_status(
        PaymentProviderAccessToken.Status.PENDING,
        provider=provider,
        environment=environment,
        ordering=ordering,
        with_relations=with_relations,
    )


def get_payment_provider_access_tokens_by_token_type(
    token_type,
    *,
    provider=None,
    environment=None,
    ordering=None,
    with_relations=True,
):
    queryset = get_payment_provider_access_token_queryset(
        with_relations=with_relations,
    ).filter(token_type=token_type)

    if provider is not None:
        provider_id = getattr(provider, "pk", provider)
        queryset = queryset.filter(provider_id=provider_id)

    if environment:
        queryset = queryset.filter(environment=environment)

    return queryset.order_by(*_normalize_ordering(ordering))


def get_payment_provider_access_tokens_by_scope(
    scope,
    *,
    provider=None,
    environment=None,
    ordering=None,
    with_relations=True,
):
    if not isinstance(scope, str) or not scope.strip():
        return get_payment_provider_access_token_queryset(
            with_relations=with_relations,
        ).none()

    queryset = get_payment_provider_access_token_queryset(
        with_relations=with_relations,
    ).filter(scopes__contains=[scope.strip()])

    if provider is not None:
        provider_id = getattr(provider, "pk", provider)
        queryset = queryset.filter(provider_id=provider_id)

    if environment:
        queryset = queryset.filter(environment=environment)

    return queryset.order_by(*_normalize_ordering(ordering))


def search_payment_provider_access_tokens(
    search_term,
    *,
    provider=None,
    provider_account=None,
    environment=None,
    status=None,
    is_active=None,
    ordering=None,
    with_relations=True,
):
    queryset = get_payment_provider_access_token_queryset(
        with_relations=with_relations,
    )

    if not isinstance(search_term, str) or not search_term.strip():
        return queryset.none()

    search_term = search_term.strip()

    queryset = queryset.filter(
        Q(name__icontains=search_term)
        | Q(token_prefix__icontains=search_term)
        | Q(provider__name__icontains=search_term)
        | Q(provider__code__icontains=search_term)
    )

    if provider is not None:
        provider_id = getattr(provider, "pk", provider)
        queryset = queryset.filter(provider_id=provider_id)

    if provider_account is not None:
        account_id = getattr(provider_account, "pk", provider_account)
        queryset = queryset.filter(provider_account_id=account_id)

    if environment:
        queryset = queryset.filter(environment=environment)

    if status:
        queryset = queryset.filter(status=status)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset.distinct().order_by(*_normalize_ordering(ordering))


def filter_payment_provider_access_tokens(
    *,
    provider=None,
    provider_account=None,
    token_type=None,
    environment=None,
    status=None,
    is_active=None,
    name=None,
    token_prefix=None,
    scope=None,
    issued_from=None,
    issued_until=None,
    expires_from=None,
    expires_until=None,
    last_used_from=None,
    last_used_until=None,
    created_from=None,
    created_until=None,
    refreshed_from=None,
    refreshed_until=None,
    revoked=None,
    include_expired=True,
    as_of=None,
    ordering=None,
    with_relations=True,
):
    queryset = get_payment_provider_access_token_queryset(
        with_relations=with_relations,
    )

    if provider is not None:
        provider_id = getattr(provider, "pk", provider)
        queryset = queryset.filter(provider_id=provider_id)

    if provider_account is not None:
        account_id = getattr(provider_account, "pk", provider_account)
        queryset = queryset.filter(provider_account_id=account_id)

    if token_type:
        queryset = queryset.filter(token_type=token_type)

    if environment:
        queryset = queryset.filter(environment=environment)

    if status:
        queryset = queryset.filter(status=status)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    if name:
        queryset = queryset.filter(name__icontains=name.strip())

    if token_prefix:
        queryset = queryset.filter(token_prefix__icontains=token_prefix.strip())

    if scope:
        queryset = queryset.filter(scopes__contains=[scope.strip()])

    if issued_from:
        queryset = queryset.filter(issued_at__gte=issued_from)

    if issued_until:
        queryset = queryset.filter(issued_at__lte=issued_until)

    if expires_from:
        queryset = queryset.filter(expires_at__gte=expires_from)

    if expires_until:
        queryset = queryset.filter(expires_at__lte=expires_until)

    if last_used_from:
        queryset = queryset.filter(last_used_at__gte=last_used_from)

    if last_used_until:
        queryset = queryset.filter(last_used_at__lte=last_used_until)

    if created_from:
        queryset = queryset.filter(created_at__gte=created_from)

    if created_until:
        queryset = queryset.filter(created_at__lte=created_until)

    if refreshed_from:
        queryset = queryset.filter(last_refreshed_at__gte=refreshed_from)

    if refreshed_until:
        queryset = queryset.filter(last_refreshed_at__lte=refreshed_until)

    if revoked is True:
        queryset = queryset.filter(revoked_at__isnull=False)
    elif revoked is False:
        queryset = queryset.filter(revoked_at__isnull=True)

    if not include_expired:
        as_of = as_of or timezone.now()
        queryset = queryset.filter(
            Q(expires_at__isnull=True) | Q(expires_at__gt=as_of)
        )

    return queryset.order_by(*_normalize_ordering(ordering))


def get_payment_provider_access_tokens_issued_between(
    start,
    end,
    *,
    provider=None,
    ordering=None,
    with_relations=True,
):
    queryset = get_payment_provider_access_token_queryset(
        with_relations=with_relations,
    ).filter(
        issued_at__gte=start,
        issued_at__lte=end,
    )

    if provider is not None:
        provider_id = getattr(provider, "pk", provider)
        queryset = queryset.filter(provider_id=provider_id)

    return queryset.order_by(*_normalize_ordering(ordering))


def get_payment_provider_access_tokens_expiring_between(
    start,
    end,
    *,
    provider=None,
    environment=None,
    ordering=None,
    with_relations=True,
):
    queryset = get_payment_provider_access_token_queryset(
        with_relations=with_relations,
    ).filter(
        expires_at__isnull=False,
        expires_at__gte=start,
        expires_at__lte=end,
    )

    if provider is not None:
        provider_id = getattr(provider, "pk", provider)
        queryset = queryset.filter(provider_id=provider_id)

    if environment:
        queryset = queryset.filter(environment=environment)

    return queryset.order_by(*_normalize_ordering(ordering))


def get_payment_provider_access_tokens_last_used_between(
    start,
    end,
    *,
    provider=None,
    ordering=None,
    with_relations=True,
):
    queryset = get_payment_provider_access_token_queryset(
        with_relations=with_relations,
    ).filter(
        last_used_at__gte=start,
        last_used_at__lte=end,
    )

    if provider is not None:
        provider_id = getattr(provider, "pk", provider)
        queryset = queryset.filter(provider_id=provider_id)

    return queryset.order_by(*_normalize_ordering(ordering))


def get_payment_provider_access_tokens_not_used_since(
    since,
    *,
    provider=None,
    include_never_used=True,
    ordering=None,
    with_relations=True,
):
    queryset = get_payment_provider_access_token_queryset(
        with_relations=with_relations,
    ).filter(
        Q(last_used_at__lt=since)
        | (Q(last_used_at__isnull=True) if include_never_used else Q(pk__in=[]))
    )

    if provider is not None:
        provider_id = getattr(provider, "pk", provider)
        queryset = queryset.filter(provider_id=provider_id)

    return queryset.order_by(*_normalize_ordering(ordering))


def get_payment_provider_access_tokens_due_for_refresh(
    *,
    refresh_before=None,
    provider=None,
    environment=None,
    ordering=None,
    with_relations=True,
):
    refresh_before = refresh_before or timezone.now()

    queryset = get_payment_provider_access_token_queryset(
        with_relations=with_relations,
    ).filter(
        is_active=True,
        status=PaymentProviderAccessToken.Status.ACTIVE,
        revoked_at__isnull=True,
        expires_at__isnull=False,
        expires_at__lte=refresh_before,
    )

    if provider is not None:
        provider_id = getattr(provider, "pk", provider)
        queryset = queryset.filter(provider_id=provider_id)

    if environment:
        queryset = queryset.filter(environment=environment)

    return queryset.order_by(*_normalize_ordering(ordering))


def get_payment_provider_access_tokens_with_refresh_failures(
    *,
    minimum_failures=1,
    provider=None,
    environment=None,
    ordering=None,
    with_relations=True,
):
    if minimum_failures < 0:
        minimum_failures = 0

    queryset = get_payment_provider_access_token_queryset(
        with_relations=with_relations,
    ).filter(refresh_failure_count__gte=minimum_failures)

    if provider is not None:
        provider_id = getattr(provider, "pk", provider)
        queryset = queryset.filter(provider_id=provider_id)

    if environment:
        queryset = queryset.filter(environment=environment)

    return queryset.order_by(*_normalize_ordering(ordering))


def get_payment_provider_access_tokens_by_metadata(
    key,
    value,
    *,
    provider=None,
    environment=None,
    ordering=None,
    with_relations=True,
):
    if not isinstance(key, str) or not key.strip():
        return get_payment_provider_access_token_queryset(
            with_relations=with_relations,
        ).none()

    queryset = get_payment_provider_access_token_queryset(
        with_relations=with_relations,
    ).filter(**{f"metadata__{key.strip()}": value})

    if provider is not None:
        provider_id = getattr(provider, "pk", provider)
        queryset = queryset.filter(provider_id=provider_id)

    if environment:
        queryset = queryset.filter(environment=environment)

    return queryset.order_by(*_normalize_ordering(ordering))


def get_payment_provider_access_token_ids(queryset=None):
    queryset = queryset if queryset is not None else get_payment_provider_access_token_queryset(
        with_relations=False,
    )
    return queryset.values_list("id", flat=True)


def get_payment_provider_access_token_values(
    *,
    fields=None,
    queryset=None,
):
    """
    Return safe token metadata values.

    Secret credential fields are deliberately excluded from the default
    field list. Callers must explicitly choose a different query path when
    they have a justified need to retrieve credential material.
    """
    queryset = queryset if queryset is not None else get_payment_provider_access_token_queryset(
        with_relations=False,
    )

    selected_fields = tuple(fields) if fields else SAFE_VALUE_FIELDS
    return queryset.values(*selected_fields)


def get_payment_provider_access_token_count(
    queryset=None,
    *,
    provider=None,
    provider_account=None,
    environment=None,
    status=None,
    is_active=None,
):
    queryset = queryset if queryset is not None else get_payment_provider_access_token_queryset(
        with_relations=False,
    )

    if provider is not None:
        provider_id = getattr(provider, "pk", provider)
        queryset = queryset.filter(provider_id=provider_id)

    if provider_account is not None:
        account_id = getattr(provider_account, "pk", provider_account)
        queryset = queryset.filter(provider_account_id=account_id)

    if environment:
        queryset = queryset.filter(environment=environment)

    if status:
        queryset = queryset.filter(status=status)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset.count()


def payment_provider_access_token_exists(
    *,
    token_id=None,
    provider=None,
    provider_account=None,
    environment=None,
    status=None,
    is_active=None,
):
    queryset = get_payment_provider_access_token_queryset(
        with_relations=False,
    )

    if token_id is not None:
        normalized_id = _normalize_uuid(token_id)
        if normalized_id is None:
            return False
        queryset = queryset.filter(pk=normalized_id)

    if provider is not None:
        provider_id = getattr(provider, "pk", provider)
        queryset = queryset.filter(provider_id=provider_id)

    if provider_account is not None:
        account_id = getattr(provider_account, "pk", provider_account)
        queryset = queryset.filter(provider_account_id=account_id)

    if environment:
        queryset = queryset.filter(environment=environment)

    if status:
        queryset = queryset.filter(status=status)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset.exists()


def get_payment_provider_access_token_status_counts(
    *,
    provider=None,
    environment=None,
):
    queryset = get_payment_provider_access_token_queryset(
        with_relations=False,
    )

    if provider is not None:
        provider_id = getattr(provider, "pk", provider)
        queryset = queryset.filter(provider_id=provider_id)

    if environment:
        queryset = queryset.filter(environment=environment)

    return {
        status: queryset.filter(status=status).count()
        for status, _label in PaymentProviderAccessToken.Status.choices
    }


def get_payment_provider_access_token_environment_counts(
    *,
    provider=None,
    status=None,
):
    queryset = get_payment_provider_access_token_queryset(
        with_relations=False,
    )

    if provider is not None:
        provider_id = getattr(provider, "pk", provider)
        queryset = queryset.filter(provider_id=provider_id)

    if status:
        queryset = queryset.filter(status=status)

    return {
        environment: queryset.filter(environment=environment).count()
        for environment, _label in PaymentProviderAccessToken.Environment.choices
    }


def get_payment_provider_access_token_provider_counts(
    *,
    environment=None,
    status=None,
    is_active=None,
):
    queryset = get_payment_provider_access_token_queryset(
        with_relations=False,
    )

    if environment:
        queryset = queryset.filter(environment=environment)

    if status:
        queryset = queryset.filter(status=status)

    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)

    return queryset.values("provider_id").distinct().count()


def get_payment_provider_access_token_refresh_failure_total(
    *,
    provider=None,
    environment=None,
):
    queryset = get_payment_provider_access_token_queryset(
        with_relations=False,
    )

    if provider is not None:
        provider_id = getattr(provider, "pk", provider)
        queryset = queryset.filter(provider_id=provider_id)

    if environment:
        queryset = queryset.filter(environment=environment)

    from django.db.models import Sum

    return queryset.aggregate(total=Sum("refresh_failure_count"))["total"] or 0


def get_payment_provider_access_token_queryset_for_provider(
    provider,
    *,
    for_update=False,
):
    provider_id = getattr(provider, "pk", provider)

    if provider_id is None:
        return get_payment_provider_access_token_queryset(
            for_update=for_update,
        ).none()

    return get_payment_provider_access_token_queryset(
        for_update=for_update,
    ).filter(provider_id=provider_id)


def get_payment_provider_access_token_queryset_for_account(
    provider_account,
    *,
    for_update=False,
):
    account_id = getattr(provider_account, "pk", provider_account)

    if account_id is None:
        return get_payment_provider_access_token_queryset(
            for_update=for_update,
        ).none()

    return get_payment_provider_access_token_queryset(
        for_update=for_update,
    ).filter(provider_account_id=account_id)


def get_payment_provider_access_tokens_with_relations():
    return get_payment_provider_access_token_queryset(with_relations=True)


def get_payment_provider_access_tokens_without_relations():
    return get_payment_provider_access_token_queryset(with_relations=False)


def get_payment_provider_access_tokens_for_export(
    *,
    provider=None,
    environment=None,
    status=None,
    created_from=None,
    created_until=None,
    ordering=None,
):
    queryset = get_payment_provider_access_token_queryset(
        with_relations=True,
    )

    if provider is not None:
        provider_id = getattr(provider, "pk", provider)
        queryset = queryset.filter(provider_id=provider_id)

    if environment:
        queryset = queryset.filter(environment=environment)

    if status:
        queryset = queryset.filter(status=status)

    if created_from:
        queryset = queryset.filter(created_at__gte=created_from)

    if created_until:
        queryset = queryset.filter(created_at__lte=created_until)

    return queryset.only(
        "id",
        "provider_id",
        "provider_account_id",
        "name",
        "token_type",
        "environment",
        "token_prefix",
        "scopes",
        "status",
        "is_active",
        "issued_at",
        "expires_at",
        "last_used_at",
        "revoked_at",
        "last_refreshed_at",
        "refresh_failure_count",
        "created_at",
        "updated_at",
        "provider__id",
        "provider__code",
        "provider__name",
        "provider_account__id",
    ).order_by(*_normalize_ordering(ordering))