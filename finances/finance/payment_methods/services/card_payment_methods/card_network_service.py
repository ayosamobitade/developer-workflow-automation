from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from core.finance.payment_methods.models.card_payment_methods.card_network import (
    CardNetwork,
)
from core.finance.payment_methods.selectors.card_payment_methods.card_network_selector import (
    card_network_exists,
    count_card_networks,
    get_active_card_networks,
    get_available_card_networks,
    get_card_network_by_code,
    get_card_network_by_code_or_raise,
    get_card_network_by_id,
    get_card_network_by_id_or_raise,
    get_card_network_by_slug,
    get_card_network_by_slug_or_raise,
    get_card_network_count_by_country,
    get_card_network_count_by_type,
    get_card_network_queryset,
    get_card_network_queryset_for_selection,
    get_card_networks,
    get_card_networks_by_country,
    get_card_networks_by_type,
    get_card_networks_supporting_card_products,
    get_card_networks_supporting_contactless,
    get_card_networks_supporting_credit_cards,
    get_card_networks_supporting_debit_cards,
    get_card_networks_supporting_international_transactions,
    get_card_networks_supporting_prepaid_cards,
    get_card_networks_supporting_product,
    get_card_networks_supporting_virtual_cards,
    get_domestic_card_networks,
    get_inactive_card_networks,
    get_international_card_networks,
    get_regional_card_networks,
    get_supported_card_network_codes,
    get_supported_card_network_types,
    get_unavailable_card_networks,
    get_unverified_card_networks,
    get_verified_card_networks,
)


CARD_NETWORK_UPDATE_FIELDS = {
    "name",
    "display_name",
    "code",
    "network_type",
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
    "supports_international_transactions",
    "metadata",
    "display_order",
    "is_active",
    "is_verified",
}


def _get_locked_card_network(network_id):
    """Return a card network locked for the current transaction."""
    if not network_id:
        return None

    return (
        CardNetwork.objects.select_for_update()
        .filter(pk=network_id)
        .first()
    )


def _validate_update_fields(updates):
    """Reject fields that must not be changed through the update service."""
    if not isinstance(updates, dict):
        raise ValidationError(
            {"updates": "Updates must be supplied as a dictionary."}
        )

    invalid_fields = set(updates) - CARD_NETWORK_UPDATE_FIELDS
    if invalid_fields:
        raise ValidationError(
            {
                "updates": (
                    "Unsupported card network update fields: "
                    f"{', '.join(sorted(invalid_fields))}."
                )
            }
        )

    if not updates:
        raise ValidationError(
            {"updates": "At least one update field must be supplied."}
        )


@transaction.atomic
def create_card_network(**validated_data):
    """
    Create and return a validated card network.

    Model validation is run before persistence. The model's save method also
    performs full validation, preserving its normalization and slug behavior.
    """
    network = CardNetwork(**validated_data)
    network.full_clean()
    network.save()
    return network


@transaction.atomic
def get_or_create_card_network(code, defaults=None):
    """
    Return the card network for a canonical code, creating it if necessary.

    The unique network code is used as the lookup key. If another transaction
    creates the same network concurrently, the existing record is returned.
    """
    normalized_code = (code or "").strip().upper()
    if not normalized_code:
        raise ValidationError({"code": "A card network code is required."})

    if defaults is None:
        defaults = {}
    elif not isinstance(defaults, dict):
        raise ValidationError(
            {"defaults": "Defaults must be supplied as a dictionary."}
        )

    if "code" in defaults and (
        defaults["code"] or ""
    ).strip().upper() != normalized_code:
        raise ValidationError(
            {"code": "The defaults code must match the lookup code."}
        )

    lookup = {"code": normalized_code}

    try:
        network, created = CardNetwork.objects.get_or_create(
            **lookup,
            defaults=defaults,
        )
        return network, created
    except IntegrityError:
        try:
            return CardNetwork.objects.get(**lookup), False
        except CardNetwork.DoesNotExist:
            raise


@transaction.atomic
def update_card_network(network_id, updates):
    """
    Update a card network using an explicit allowlist of mutable fields.

    The row is locked while the update is validated and saved to prevent
    concurrent updates from overwriting one another.
    """
    _validate_update_fields(updates)

    network = _get_locked_card_network(network_id)
    if network is None:
        return None

    for field, value in updates.items():
        setattr(network, field, value)

    network.full_clean()
    network.save()
    return network


@transaction.atomic
def change_card_network_status(
    network_id,
    *,
    is_active=None,
    is_verified=None,
):
    """Update the active and verified status of a card network."""
    if is_active is None and is_verified is None:
        raise ValidationError(
            "At least one status value must be supplied."
        )

    network = _get_locked_card_network(network_id)
    if network is None:
        return None

    if is_active is not None:
        network.is_active = is_active

    if is_verified is not None:
        network.is_verified = is_verified

    network.full_clean()
    network.save()
    return network


@transaction.atomic
def activate_card_network(network_id):
    """Activate a card network without changing its verification status."""
    return change_card_network_status(network_id, is_active=True)


@transaction.atomic
def deactivate_card_network(network_id):
    """Deactivate a card network without changing its verification status."""
    return change_card_network_status(network_id, is_active=False)


@transaction.atomic
def verify_card_network(network_id):
    """Mark a card network as verified without changing its active status."""
    return change_card_network_status(network_id, is_verified=True)


@transaction.atomic
def unverify_card_network(network_id):
    """Remove a card network's verified status."""
    return change_card_network_status(network_id, is_verified=False)


@transaction.atomic
def delete_card_network(network_id):
    """
    Delete a card network.

    Returns Django's deletion result, or None when the network does not exist.
    Related-object protection errors are allowed to propagate.
    """
    network = _get_locked_card_network(network_id)
    if network is None:
        return None

    return network.delete()


def get_card_network(network_id):
    """Return a card network by primary key, or None if it does not exist."""
    return get_card_network_by_id(network_id)


def get_card_network_or_raise(network_id):
    """Return a card network by primary key or raise DoesNotExist."""
    return get_card_network_by_id_or_raise(network_id)


def get_card_network_by_slug_value(slug):
    """Return a card network by slug, or None if it does not exist."""
    return get_card_network_by_slug(slug)


def get_card_network_by_slug_value_or_raise(slug):
    """Return a card network by slug or raise DoesNotExist."""
    return get_card_network_by_slug_or_raise(slug)


def get_card_network_by_code_value(code):
    """Return a card network by canonical code, or None if not found."""
    return get_card_network_by_code(code)


def get_card_network_by_code_value_or_raise(code):
    """Return a card network by canonical code or raise DoesNotExist."""
    return get_card_network_by_code_or_raise(code)


def list_card_networks(**filters):
    """Return card networks matching the supplied selector filters."""
    return get_card_networks(**filters)


def get_card_network_list_queryset(**filters):
    """Return a filterable card network queryset."""
    return get_card_network_queryset(**filters)


def list_active_card_networks(*, ordering=None):
    """Return active card networks."""
    return get_active_card_networks(ordering=ordering)


def list_inactive_card_networks(*, ordering=None):
    """Return inactive card networks."""
    return get_inactive_card_networks(ordering=ordering)


def list_verified_card_networks(*, ordering=None):
    """Return verified card networks."""
    return get_verified_card_networks(ordering=ordering)


def list_unverified_card_networks(*, ordering=None):
    """Return unverified card networks."""
    return get_unverified_card_networks(ordering=ordering)


def list_available_card_networks(*, ordering=None):
    """Return card networks that are both active and verified."""
    return get_available_card_networks(ordering=ordering)


def list_unavailable_card_networks(*, ordering=None):
    """Return inactive or unverified card networks."""
    return get_unavailable_card_networks(ordering=ordering)


def list_card_networks_by_type(network_type, *, ordering=None):
    """Return card networks belonging to a specified network type."""
    return get_card_networks_by_type(
        network_type,
        ordering=ordering,
    )


def list_card_networks_by_country(country_code, *, ordering=None):
    """Return card networks associated with a country code."""
    return get_card_networks_by_country(
        country_code,
        ordering=ordering,
    )


def list_domestic_card_networks(*, ordering=None):
    """Return domestic card networks."""
    return get_domestic_card_networks(ordering=ordering)


def list_international_card_networks(*, ordering=None):
    """Return international card networks."""
    return get_international_card_networks(ordering=ordering)


def list_regional_card_networks(*, ordering=None):
    """Return regional card networks."""
    return get_regional_card_networks(ordering=ordering)


def list_card_networks_supporting_product(
    product_type,
    *,
    ordering=None,
):
    """Return card networks supporting credit, debit, or prepaid products."""
    return get_card_networks_supporting_product(
        product_type,
        ordering=ordering,
    )


def list_card_networks_supporting_credit_cards(*, ordering=None):
    """Return card networks supporting credit cards."""
    return get_card_networks_supporting_credit_cards(
        ordering=ordering,
    )


def list_card_networks_supporting_debit_cards(*, ordering=None):
    """Return card networks supporting debit cards."""
    return get_card_networks_supporting_debit_cards(
        ordering=ordering,
    )


def list_card_networks_supporting_prepaid_cards(*, ordering=None):
    """Return card networks supporting prepaid cards."""
    return get_card_networks_supporting_prepaid_cards(
        ordering=ordering,
    )


def list_card_networks_supporting_virtual_cards(*, ordering=None):
    """Return card networks supporting virtual cards."""
    return get_card_networks_supporting_virtual_cards(
        ordering=ordering,
    )


def list_card_networks_supporting_contactless(*, ordering=None):
    """Return card networks supporting contactless payments."""
    return get_card_networks_supporting_contactless(
        ordering=ordering,
    )


def list_card_networks_supporting_international_transactions(
    *,
    ordering=None,
):
    """Return card networks supporting cross-border transactions."""
    return get_card_networks_supporting_international_transactions(
        ordering=ordering,
    )


def list_card_networks_supporting_card_products(*, ordering=None):
    """Return networks supporting at least one card product type."""
    return get_card_networks_supporting_card_products(
        ordering=ordering,
    )


def list_card_networks_for_selection(*, country_code=None):
    """
    Return available networks suitable for selecting a card payment method.

    When a country code is supplied, the selector includes matching domestic
    networks and networks classified as international or regional.
    """
    return get_card_network_queryset_for_selection(
        country_code=country_code,
    )


def count_card_networks_matching(**filters):
    """Return the number of card networks matching the supplied filters."""
    return count_card_networks(**filters)


def card_network_already_exists(**filters):
    """Return whether a card network matching the filters exists."""
    return card_network_exists(**filters)


def count_card_networks_by_type(network_type):
    """Return the number of networks belonging to a network type."""
    return get_card_network_count_by_type(network_type)


def count_card_networks_by_country(country_code):
    """Return the number of networks associated with a country code."""
    return get_card_network_count_by_country(country_code)


def get_supported_card_network_types():
    """Return the supported card network type choices."""
    return get_supported_card_network_types.__globals__[
        "get_supported_card_network_types"
    ]()


def get_supported_card_network_codes():
    """Return the supported canonical card network code choices."""
    return get_supported_card_network_codes.__globals__[
        "get_supported_card_network_codes"
    ]()