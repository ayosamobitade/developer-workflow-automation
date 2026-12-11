Pythonfrom typing import Any

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import QuerySet

from core.finance.payment_methods.models.card_payment_methods.card_issuer import (
    CardIssuer,
)
from core.finance.payment_methods.selectors.card_payment_methods.card_issuer_selector import (
    card_issuer_exists,
    get_active_card_issuers,
    get_available_card_issuers,
    get_card_issuer_by_code,
    get_card_issuer_by_id,
    get_card_issuer_by_id_or_raise,
    get_card_issuer_by_network_country_code,
    get_card_issuer_by_slug,
    get_card_issuer_by_slug_or_raise,
    get_card_issuer_count,
    get_card_issuer_queryset,
    get_card_issuer_types,
    get_card_issuers,
    get_card_issuers_by_type,
    get_card_issuers_for_country,
    get_card_issuers_for_network,
    get_card_issuers_supporting_contactless,
    get_card_issuers_supporting_international_cards,
    get_card_issuers_supporting_product,
    get_card_issuers_supporting_virtual_cards,
    get_verified_card_issuers,
)


CARD_ISSUER_UPDATE_FIELDS = frozenset(
    {
        "card_network",
        "card_network_id",
        "name",
        "display_name",
        "slug",
        "code",
        "issuer_type",
        "description",
        "country_code",
        "country_name",
        "logo_url",
        "website_url",
        "supports_credit",
        "supports_debit",
        "supports_prepaid",
        "supports_virtual_cards",
        "supports_contactless",
        "supports_international_cards",
        "metadata",
        "display_order",
        "is_active",
        "is_verified",
    }
)


def _get_locked_card_issuer(issuer_id) -> CardIssuer:
    """Retrieve and lock a card issuer for a mutation."""
    return (
        CardIssuer.objects.select_for_update()
        .select_related("card_network")
        .get(pk=issuer_id)
    )


def _validate_update_fields(updates: dict[str, Any]) -> None:
    """Reject fields that are not mutable through the service."""
    if not isinstance(updates, dict):
        raise ValidationError(
            {"updates": "Issuer updates must be supplied as a dictionary."}
        )

    invalid_fields = set(updates) - CARD_ISSUER_UPDATE_FIELDS

    if invalid_fields:
        raise ValidationError(
            {
                "updates": (
                    "Unsupported card issuer fields: "
                    + ", ".join(sorted(invalid_fields))
                )
            }
        )


@transaction.atomic
def create_card_issuer(**validated_data: Any) -> CardIssuer:
    """
    Create a card issuer.

    The model performs field normalization, uniqueness validation, slug
    generation, and full model validation before persistence.
    """
    issuer = CardIssuer(**validated_data)
    issuer.full_clean()
    issuer.save()
    return issuer


@transaction.atomic
def get_or_create_card_issuer(
    *,
    card_network_id,
    country_code: str,
    code: str,
    defaults: dict[str, Any] | None = None,
) -> tuple[CardIssuer, bool]:
    """
    Retrieve an issuer by its unique network-country-code combination or
    create it using the supplied defaults.

    Returns the standard Django ``(instance, created)`` tuple.
    """
    if not card_network_id:
        raise ValidationError(
            {"card_network": "A card network is required."}
        )

    if not country_code or not country_code.strip():
        raise ValidationError(
            {"country_code": "A country code is required."}
        )

    if not code or not code.strip():
        raise ValidationError({"code": "An issuer code is required."})

    lookup = {
        "card_network_id": card_network_id,
        "country_code": country_code.strip().upper(),
        "code": code.strip().upper(),
    }

    try:
        issuer, created = CardIssuer.objects.get_or_create(
            **lookup,
            defaults=defaults or {},
        )
    except IntegrityError:
        issuer = get_card_issuer_by_network_country_code(
            card_network_id=card_network_id,
            country_code=country_code,
            code=code,
        )
        if issuer is None:
            raise
        created = False

    return issuer, created


@transaction.atomic
def update_card_issuer(
    issuer_id,
    *,
    updates: dict[str, Any],
) -> CardIssuer:
    """
    Update a card issuer's mutable fields.

    The record is locked during the operation to prevent concurrent
    modifications from silently overwriting one another.
    """
    _validate_update_fields(updates)

    issuer = _get_locked_card_issuer(issuer_id)

    for field, value in updates.items():
        setattr(issuer, field, value)

    issuer.full_clean()
    issuer.save()
    return issuer


@transaction.atomic
def change_card_issuer_status(
    issuer_id,
    *,
    is_active: bool,
) -> CardIssuer:
    """Activate or deactivate a card issuer."""
    if not isinstance(is_active, bool):
        raise ValidationError(
            {"is_active": "The active status must be a boolean."}
        )

    issuer = _get_locked_card_issuer(issuer_id)
    issuer.is_active = is_active
    issuer.save()
    return issuer


@transaction.atomic
def activate_card_issuer(issuer_id) -> CardIssuer:
    """Activate a card issuer."""
    return change_card_issuer_status(issuer_id, is_active=True)


@transaction.atomic
def deactivate_card_issuer(issuer_id) -> CardIssuer:
    """Deactivate a card issuer."""
    return change_card_issuer_status(issuer_id, is_active=False)


@transaction.atomic
def verify_card_issuer(issuer_id) -> CardIssuer:
    """Mark a card issuer's directory information as verified."""
    issuer = _get_locked_card_issuer(issuer_id)
    issuer.is_verified = True
    issuer.save()
    return issuer


@transaction.atomic
def unverify_card_issuer(issuer_id) -> CardIssuer:
    """Remove the verified status from a card issuer."""
    issuer = _get_locked_card_issuer(issuer_id)
    issuer.is_verified = False
    issuer.save()
    return issuer


@transaction.atomic
def delete_card_issuer(issuer_id) -> tuple[int, dict[str, int]]:
    """
    Delete a card issuer.

    Returns Django's standard ``(deleted_count, deleted_objects)`` tuple.
    """
    issuer = _get_locked_card_issuer(issuer_id)
    return issuer.delete()


def get_card_issuer(issuer_id) -> CardIssuer | None:
    """Retrieve a card issuer by primary key, returning None when absent."""
    return get_card_issuer_by_id(issuer_id)


def get_card_issuer_or_raise(issuer_id) -> CardIssuer:
    """Retrieve a card issuer by primary key or raise DoesNotExist."""
    return get_card_issuer_by_id_or_raise(issuer_id)


def get_card_issuer_by_slug_value(slug: str) -> CardIssuer | None:
    """Retrieve a card issuer by slug, returning None when absent."""
    return get_card_issuer_by_slug(slug)


def get_card_issuer_by_slug_value_or_raise(slug: str) -> CardIssuer:
    """Retrieve a card issuer by slug or raise DoesNotExist."""
    return get_card_issuer_by_slug_or_raise(slug)


def get_card_issuer_by_network_and_code(
    *,
    card_network_id,
    country_code: str,
    code: str,
) -> CardIssuer | None:
    """Retrieve an issuer by its network, country, and institution code."""
    return get_card_issuer_by_network_country_code(
        card_network_id=card_network_id,
        country_code=country_code,
        code=code,
    )


def get_card_issuer_by_institution_code(
    code: str,
    *,
    country_code: str,
    card_network_id=None,
) -> CardIssuer | None:
    """Retrieve an issuer by institution code and country."""
    return get_card_issuer_by_code(
        code,
        country_code=country_code,
        card_network_id=card_network_id,
    )


def list_card_issuers(
    *,
    card_network_id=None,
    country_code: str | None = None,
    issuer_type: str | None = None,
    is_active: bool | None = None,
    is_verified: bool | None = None,
    supports_credit: bool | None = None,
    supports_debit: bool | None = None,
    supports_prepaid: bool | None = None,
    supports_virtual_cards: bool | None = None,
    supports_contactless: bool | None = None,
    supports_international_cards: bool | None = None,
    search: str | None = None,
    order_by=None,
) -> QuerySet:
    """Return card issuers matching the supplied filters."""
    return get_card_issuers(
        card_network_id=card_network_id,
        country_code=country_code,
        issuer_type=issuer_type,
        is_active=is_active,
        is_verified=is_verified,
        supports_credit=supports_credit,
        supports_debit=supports_debit,
        supports_prepaid=supports_prepaid,
        supports_virtual_cards=supports_virtual_cards,
        supports_contactless=supports_contactless,
        supports_international_cards=supports_international_cards,
        search=search,
        order_by=order_by,
    )


def get_card_issuer_list_queryset(**filters: Any) -> QuerySet:
    """Return the optimized base queryset for card issuer listings."""
    return get_card_issuer_queryset(**filters)


def list_active_card_issuers(
    *,
    card_network_id=None,
    country_code: str | None = None,
    issuer_type: str | None = None,
    search: str | None = None,
    order_by=None,
) -> QuerySet:
    """Return active card issuers."""
    return get_active_card_issuers(
        card_network_id=card_network_id,
        country_code=country_code,
        issuer_type=issuer_type,
        search=search,
        order_by=order_by,
    )


def list_verified_card_issuers(
    *,
    card_network_id=None,
    country_code: str | None = None,
    issuer_type: str | None = None,
    search: str | None = None,
    order_by=None,
) -> QuerySet:
    """Return verified card issuers."""
    return get_verified_card_issuers(
        card_network_id=card_network_id,
        country_code=country_code,
        issuer_type=issuer_type,
        search=search,
        order_by=order_by,
    )


def list_available_card_issuers(
    *,
    card_network_id=None,
    country_code: str | None = None,
    issuer_type: str | None = None,
    search: str | None = None,
    order_by=None,
) -> QuerySet:
    """Return issuers and networks that are both active and verified."""
    return get_available_card_issuers(
        card_network_id=card_network_id,
        country_code=country_code,
        issuer_type=issuer_type,
        search=search,
        order_by=order_by,
    )


def list_card_issuers_for_network(
    card_network_id,
    *,
    country_code: str | None = None,
    active_only: bool = False,
    verified_only: bool = False,
    order_by=None,
) -> QuerySet:
    """Return issuers belonging to a specific card network."""
    return get_card_issuers_for_network(
        card_network_id,
        country_code=country_code,
        active_only=active_only,
        verified_only=verified_only,
        order_by=order_by,
    )


def list_card_issuers_for_country(
    country_code: str,
    *,
    card_network_id=None,
    active_only: bool = False,
    verified_only: bool = False,
    order_by=None,
) -> QuerySet:
    """Return issuers operating in a country."""
    return get_card_issuers_for_country(
        country_code,
        card_network_id=card_network_id,
        active_only=active_only,
        verified_only=verified_only,
        order_by=order_by,
    )


def list_card_issuers_by_type(
    issuer_type: str,
    *,
    card_network_id=None,
    country_code: str | None = None,
    active_only: bool = False,
    verified_only: bool = False,
    order_by=None,
) -> QuerySet:
    """Return issuers belonging to a specific issuer category."""
    return get_card_issuers_by_type(
        issuer_type,
        card_network_id=card_network_id,
        country_code=country_code,
        active_only=active_only,
        verified_only=verified_only,
        order_by=order_by,
    )


def list_card_issuers_supporting_product(
    product_type: str,
    *,
    card_network_id=None,
    country_code: str | None = None,
    available_only: bool = False,
    order_by=None,
) -> QuerySet:
    """Return issuers supporting credit, debit, or prepaid cards."""
    return get_card_issuers_supporting_product(
        product_type,
        card_network_id=card_network_id,
        country_code=country_code,
        available_only=available_only,
        order_by=order_by,
    )


def list_card_issuers_supporting_virtual_cards(
    *,
    card_network_id=None,
    country_code: str | None = None,
    available_only: bool = False,
    order_by=None,
) -> QuerySet:
    """Return issuers supporting virtual cards."""
    return get_card_issuers_supporting_virtual_cards(
        card_network_id=card_network_id,
        country_code=country_code,
        available_only=available_only,
        order_by=order_by,
    )


def list_card_issuers_supporting_contactless(
    *,
    card_network_id=None,
    country_code: str | None = None,
    available_only: bool = False,
    order_by=None,
) -> QuerySet:
    """Return issuers supporting contactless cards."""
    return get_card_issuers_supporting_contactless(
        card_network_id=card_network_id,
        country_code=country_code,
        available_only=available_only,
        order_by=order_by,
    )


def list_card_issuers_supporting_international_cards(
    *,
    card_network_id=None,
    country_code: str | None = None,
    available_only: bool = False,
    order_by=None,
) -> QuerySet:
    """Return issuers supporting internationally usable cards."""
    return get_card_issuers_supporting_international_cards(
        card_network_id=card_network_id,
        country_code=country_code,
        available_only=available_only,
        order_by=order_by,
    )


def count_card_issuers(
    *,
    card_network_id=None,
    country_code: str | None = None,
    issuer_type: str | None = None,
    is_active: bool | None = None,
    is_verified: bool | None = None,
) -> int:
    """Count card issuers matching the supplied filters."""
    return get_card_issuer_count(
        card_network_id=card_network_id,
        country_code=country_code,
        issuer_type=issuer_type,
        is_active=is_active,
        is_verified=is_verified,
    )


def card_issuer_already_exists(
    *,
    code: str,
    country_code: str,
    card_network_id,
    exclude_id=None,
) -> bool:
    """Check whether the network-country-code combination already exists."""
    return card_issuer_exists(
        code=code,
        country_code=country_code,
        card_network_id=card_network_id,
        exclude_id=exclude_id,
    )


def get_supported_card_issuer_types():
    """Return the supported issuer type choices."""
    return get_card_issuer_types()