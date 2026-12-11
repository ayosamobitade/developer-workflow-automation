from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from core.finance.payment_providers.models.provider_configuration.payment_provider_feature import (
    PaymentProviderFeature,
)
from core.finance.payment_providers.selectors.provider_configuration.payment_provider_feature_selector import (
    get_payment_provider_feature,
    get_payment_provider_feature_by_code,
    get_payment_provider_feature_by_name,
    get_payment_provider_features,
)


FEATURE_UPDATE_FIELDS = {
    "provider",
    "provider_id",
    "code",
    "name",
    "feature_type",
    "description",
    "is_supported",
    "is_enabled",
    "is_test_supported",
    "is_live_supported",
    "is_system",
    "display_order",
    "metadata",
}

FEATURE_PROTECTED_FIELDS = {
    "id",
    "created_at",
    "updated_at",
}

FEATURE_BOOLEAN_FIELDS = {
    "is_supported",
    "is_enabled",
    "is_test_supported",
    "is_live_supported",
    "is_system",
}


def _get_feature_or_raise(feature_id, *, lock=False):
    """
    Retrieve a feature by ID.

    Raises:
        ValidationError: If the supplied ID is invalid or the feature does
            not exist.
    """
    feature = get_payment_provider_feature(feature_id, optimize=False)

    if feature is None:
        raise ValidationError(
            {"feature_id": "Payment provider feature does not exist."}
        )

    if lock:
        return (
            PaymentProviderFeature.objects.select_for_update()
            .filter(pk=feature.pk)
            .first()
        )

    return feature


def _validate_feature_data(data, *, partial=False):
    """
    Validate and normalize data supplied for feature creation or updates.

    Only fields explicitly supported by the feature model can be changed.
    """
    if not isinstance(data, dict):
        raise ValidationError("Feature data must be a dictionary.")

    normalized_data = {}

    for field, value in data.items():
        if field in FEATURE_PROTECTED_FIELDS:
            raise ValidationError(
                {field: "This field cannot be modified."}
            )

        if field not in FEATURE_UPDATE_FIELDS:
            raise ValidationError(
                {field: "Unsupported payment provider feature field."}
            )

        normalized_data[field] = value

    for field in FEATURE_BOOLEAN_FIELDS:
        if field in normalized_data and not isinstance(
            normalized_data[field],
            bool,
        ):
            raise ValidationError(
                {field: "This field must be a boolean."}
            )

    if "code" in normalized_data:
        code = normalized_data["code"]

        if not isinstance(code, str) or not code.strip():
            raise ValidationError(
                {"code": "Feature code must be a non-empty string."}
            )

        normalized_data["code"] = code.strip().lower()

    if "name" in normalized_data:
        name = normalized_data["name"]

        if not isinstance(name, str) or not name.strip():
            raise ValidationError(
                {"name": "Feature name must be a non-empty string."}
            )

        normalized_data["name"] = name.strip()

    if "feature_type" in normalized_data:
        feature_type = normalized_data["feature_type"]
        valid_types = {
            value
            for value, _label in PaymentProviderFeature.FeatureType.choices
        }

        if feature_type not in valid_types:
            raise ValidationError(
                {"feature_type": "Invalid payment provider feature type."}
            )

    if "description" in normalized_data:
        description = normalized_data["description"]

        if not isinstance(description, str):
            raise ValidationError(
                {"description": "Description must be a string."}
            )

    if "display_order" in normalized_data:
        display_order = normalized_data["display_order"]

        if (
            not isinstance(display_order, int)
            or isinstance(display_order, bool)
            or display_order < 0
        ):
            raise ValidationError(
                {"display_order": "Display order must be a non-negative integer."}
            )

    if "metadata" in normalized_data:
        metadata = normalized_data["metadata"]

        if metadata is None:
            normalized_data["metadata"] = {}
        elif not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": "Metadata must be a JSON object."}
            )

    if not partial:
        required_fields = ("provider", "code", "name")

        for field in required_fields:
            if field not in normalized_data:
                raise ValidationError(
                    {field: "This field is required."}
                )

    return normalized_data


def _validate_feature_state(feature):
    """
    Validate feature state before persisting a business operation.
    """
    errors = {}

    if feature.is_enabled and not feature.is_supported:
        errors["is_enabled"] = (
            "A feature that is not supported cannot be enabled."
        )

    if not feature.is_test_supported and not feature.is_live_supported:
        errors["is_test_supported"] = (
            "A feature must be supported in at least one processing mode."
        )
        errors["is_live_supported"] = (
            "A feature must be supported in at least one processing mode."
        )

    if errors:
        raise ValidationError(errors)


def _save_feature(feature):
    """
    Persist a feature and translate database integrity errors into
    validation errors suitable for service callers.
    """
    try:
        feature.save()
    except IntegrityError as exc:
        raise ValidationError(
            "The payment provider feature conflicts with an existing record "
            "or violates a database constraint."
        ) from exc

    return feature


@transaction.atomic
def create_payment_provider_feature(*, data):
    """
    Create a payment provider feature.

    Args:
        data: Dictionary containing the provider and feature attributes.

    Returns:
        PaymentProviderFeature: The newly created feature.

    Raises:
        ValidationError: If the supplied data is invalid or conflicts with
            an existing feature for the provider.
    """
    normalized_data = _validate_feature_data(data)

    feature = PaymentProviderFeature(**normalized_data)
    _validate_feature_state(feature)

    return _save_feature(feature)


@transaction.atomic
def update_payment_provider_feature(*, feature_id, data):
    """
    Update an existing payment provider feature.

    The update is atomic. All supplied fields are validated before the
    feature is persisted.

    Args:
        feature_id: UUID or UUID-compatible feature identifier.
        data: Dictionary containing fields to update.

    Returns:
        PaymentProviderFeature: The updated feature.
    """
    normalized_data = _validate_feature_data(data, partial=True)

    feature = _get_feature_or_raise(feature_id, lock=True)

    if feature is None:
        raise ValidationError(
            {"feature_id": "Payment provider feature does not exist."}
        )

    for field, value in normalized_data.items():
        setattr(feature, field, value)

    _validate_feature_state(feature)

    return _save_feature(feature)


@transaction.atomic
def delete_payment_provider_feature(*, feature_id):
    """
    Delete a payment provider feature.

    Returns:
        bool: True when the feature was deleted.
    """
    feature = _get_feature_or_raise(feature_id, lock=True)

    if feature is None:
        raise ValidationError(
            {"feature_id": "Payment provider feature does not exist."}
        )

    feature.delete()
    return True


def get_payment_provider_feature_detail(*, feature_id, optimize=True):
    """
    Retrieve a single payment provider feature.

    Returns:
        PaymentProviderFeature: The matching feature.

    Raises:
        ValidationError: If the feature does not exist.
    """
    feature = get_payment_provider_feature(
        feature_id,
        optimize=optimize,
    )

    if feature is None:
        raise ValidationError(
            {"feature_id": "Payment provider feature does not exist."}
        )

    return feature


def get_payment_provider_feature_by_code_service(
    *,
    code,
    provider_id=None,
    optimize=True,
):
    """
    Retrieve a feature by its code, optionally scoped to a provider.

    Returns None when no matching feature exists.
    """
    return get_payment_provider_feature_by_code(
        code,
        provider_id=provider_id,
        optimize=optimize,
    )


def get_payment_provider_feature_by_name_service(
    *,
    name,
    provider_id=None,
    optimize=True,
):
    """
    Retrieve a feature by its human-readable name, optionally scoped to
    a provider.

    Returns None when no matching feature exists.
    """
    return get_payment_provider_feature_by_name(
        name,
        provider_id=provider_id,
        optimize=optimize,
    )


def list_payment_provider_features(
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
    List payment provider features using the supported selector filters.

    Returns:
        QuerySet: Matching payment provider features.
    """
    return get_payment_provider_features(
        provider_id=provider_id,
        code=code,
        name=name,
        feature_type=feature_type,
        is_supported=is_supported,
        is_enabled=is_enabled,
        is_test_supported=is_test_supported,
        is_live_supported=is_live_supported,
        is_system=is_system,
        display_order=display_order,
        min_display_order=min_display_order,
        max_display_order=max_display_order,
        search=search,
        created_after=created_after,
        created_before=created_before,
        updated_after=updated_after,
        updated_before=updated_before,
        order_by=order_by,
        limit=limit,
        optimize=optimize,
    )


@transaction.atomic
def enable_payment_provider_feature(*, feature_id):
    """
    Enable a supported payment provider feature.

    A feature cannot be enabled when its provider does not support it.
    """
    feature = _get_feature_or_raise(feature_id, lock=True)

    if feature is None:
        raise ValidationError(
            {"feature_id": "Payment provider feature does not exist."}
        )

    if not feature.is_supported:
        raise ValidationError(
            {
                "is_enabled": (
                    "A feature that is not supported cannot be enabled."
                )
            }
        )

    if feature.is_enabled:
        return feature

    feature.is_enabled = True
    return _save_feature(feature)


@transaction.atomic
def disable_payment_provider_feature(*, feature_id):
    """
    Disable a payment provider feature.

    Disabling a feature does not change its provider support configuration.
    """
    feature = _get_feature_or_raise(feature_id, lock=True)

    if feature is None:
        raise ValidationError(
            {"feature_id": "Payment provider feature does not exist."}
        )

    if not feature.is_enabled:
        return feature

    feature.is_enabled = False
    return _save_feature(feature)


@transaction.atomic
def set_payment_provider_feature_support(
    *,
    feature_id,
    is_supported,
):
    """
    Change whether a provider feature is supported.

    A feature cannot remain enabled after it becomes unsupported. The
    operation disables it automatically to preserve the model invariant.
    """
    if not isinstance(is_supported, bool):
        raise ValidationError(
            {"is_supported": "Support status must be a boolean."}
        )

    feature = _get_feature_or_raise(feature_id, lock=True)

    if feature is None:
        raise ValidationError(
            {"feature_id": "Payment provider feature does not exist."}
        )

    feature.is_supported = is_supported

    if not is_supported:
        feature.is_enabled = False

    return _save_feature(feature)


@transaction.atomic
def set_payment_provider_feature_enabled(
    *,
    feature_id,
    is_enabled,
):
    """
    Explicitly set the enabled state of a provider feature.

    Enabling an unsupported feature is rejected.
    """
    if not isinstance(is_enabled, bool):
        raise ValidationError(
            {"is_enabled": "Enabled status must be a boolean."}
        )

    feature = _get_feature_or_raise(feature_id, lock=True)

    if feature is None:
        raise ValidationError(
            {"feature_id": "Payment provider feature does not exist."}
        )

    if is_enabled and not feature.is_supported:
        raise ValidationError(
            {
                "is_enabled": (
                    "A feature that is not supported cannot be enabled."
                )
            }
        )

    feature.is_enabled = is_enabled
    return _save_feature(feature)


@transaction.atomic
def set_payment_provider_feature_processing_support(
    *,
    feature_id,
    is_test_supported=None,
    is_live_supported=None,
):
    """
    Update test and live processing support.

    At least one processing mode must remain supported.
    """
    updates = {}

    if is_test_supported is not None:
        if not isinstance(is_test_supported, bool):
            raise ValidationError(
                {"is_test_supported": "This field must be a boolean."}
            )
        updates["is_test_supported"] = is_test_supported

    if is_live_supported is not None:
        if not isinstance(is_live_supported, bool):
            raise ValidationError(
                {"is_live_supported": "This field must be a boolean."}
            )
        updates["is_live_supported"] = is_live_supported

    if not updates:
        raise ValidationError(
            "At least one processing support value must be supplied."
        )

    feature = _get_feature_or_raise(feature_id, lock=True)

    if feature is None:
        raise ValidationError(
            {"feature_id": "Payment provider feature does not exist."}
        )

    for field, value in updates.items():
        setattr(feature, field, value)

    _validate_feature_state(feature)

    return _save_feature(feature)


@transaction.atomic
def mark_payment_provider_feature_as_system(
    *,
    feature_id,
    is_system=True,
):
    """
    Set whether a feature is a protected platform-defined feature.
    """
    if not isinstance(is_system, bool):
        raise ValidationError(
            {"is_system": "System status must be a boolean."}
        )

    feature = _get_feature_or_raise(feature_id, lock=True)

    if feature is None:
        raise ValidationError(
            {"feature_id": "Payment provider feature does not exist."}
        )

    feature.is_system = is_system
    return _save_feature(feature)


@transaction.atomic
def update_payment_provider_feature_display_order(
    *,
    feature_id,
    display_order,
):
    """
    Update the display priority of a payment provider feature.
    """
    if (
        not isinstance(display_order, int)
        or isinstance(display_order, bool)
        or display_order < 0
    ):
        raise ValidationError(
            {"display_order": "Display order must be a non-negative integer."}
        )

    feature = _get_feature_or_raise(feature_id, lock=True)

    if feature is None:
        raise ValidationError(
            {"feature_id": "Payment provider feature does not exist."}
        )

    feature.display_order = display_order
    return _save_feature(feature)


@transaction.atomic
def update_payment_provider_feature_metadata(
    *,
    feature_id,
    metadata,
):
    """
    Replace a feature's metadata with a JSON-compatible dictionary.
    """
    if not isinstance(metadata, dict):
        raise ValidationError(
            {"metadata": "Metadata must be a JSON object."}
        )

    feature = _get_feature_or_raise(feature_id, lock=True)

    if feature is None:
        raise ValidationError(
            {"feature_id": "Payment provider feature does not exist."}
        )

    feature.metadata = metadata
    return _save_feature(feature)


@transaction.atomic
def update_payment_provider_feature_metadata_values(
    *,
    feature_id,
    metadata,
):
    """
    Merge supplied metadata keys into the feature's existing metadata.

    Existing keys not included in the supplied dictionary are preserved.
    """
    if not isinstance(metadata, dict):
        raise ValidationError(
            {"metadata": "Metadata updates must be a JSON object."}
        )

    feature = _get_feature_or_raise(feature_id, lock=True)

    if feature is None:
        raise ValidationError(
            {"feature_id": "Payment provider feature does not exist."}
        )

    current_metadata = (
        feature.metadata.copy()
        if isinstance(feature.metadata, dict)
        else {}
    )
    current_metadata.update(metadata)

    feature.metadata = current_metadata
    return _save_feature(feature)


@transaction.atomic
def remove_payment_provider_feature_metadata_keys(
    *,
    feature_id,
    keys,
):
    """
    Remove selected keys from a feature's metadata.

    Args:
        feature_id: UUID or UUID-compatible feature identifier.
        keys: A string key or iterable of string keys to remove.
    """
    if isinstance(keys, str):
        keys = (keys,)
    elif isinstance(keys, (tuple, list, set)):
        keys = tuple(keys)
    else:
        raise ValidationError(
            {"keys": "Metadata keys must be a string or collection of strings."}
        )

    if not keys:
        raise ValidationError(
            {"keys": "At least one metadata key must be supplied."}
        )

    if any(not isinstance(key, str) or not key for key in keys):
        raise ValidationError(
            {"keys": "Every metadata key must be a non-empty string."}
        )

    feature = _get_feature_or_raise(feature_id, lock=True)

    if feature is None:
        raise ValidationError(
            {"feature_id": "Payment provider feature does not exist."}
        )

    updated_metadata = (
        feature.metadata.copy()
        if isinstance(feature.metadata, dict)
        else {}
    )

    for key in keys:
        updated_metadata.pop(key, None)

    feature.metadata = updated_metadata
    return _save_feature(feature)