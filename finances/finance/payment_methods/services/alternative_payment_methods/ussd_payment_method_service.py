from collections.abc import Mapping
from typing import Any

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from core.finance.payment_methods.models.alternative_payment_methods.ussd_payment_method import (
    USSDPaymentMethod,
)
from core.finance.payment_methods.selectors.alternative_payment_methods.ussd_payment_method_selector import (
    USSDPaymentMethodSelector,
)


class USSDPaymentMethodService:
    """
    Business operations for USSD payment method details.

    USSDPaymentMethod stores supplementary, customer-facing information for
    a central PaymentMethod. The central PaymentMethod remains responsible
    for ownership, provider association, classification, verification, and
    lifecycle status.

    This service deliberately does not implement payment execution,
    transaction confirmation, or credential management. PINs, OTPs,
    passwords, authentication credentials, session tokens, and other
    security secrets must never be persisted in USSD payment method fields
    or metadata.
    """

    MODEL = USSDPaymentMethod

    UPDATEABLE_FIELDS = frozenset(
        {
            "provider_type",
            "provider_name",
            "channel_type",
            "channel_name",
            "ussd_code",
            "country_code",
            "currency",
            "instructions",
            "is_available",
            "requires_mobile_number",
            "supports_smartphone",
            "supports_feature_phone",
            "metadata",
        }
    )

    SENSITIVE_METADATA_KEY_TERMS = frozenset(
        {
            "auth",
            "authentication",
            "authorization",
            "credential",
            "credentials",
            "password",
            "passwd",
            "pin",
            "otp",
            "secret",
            "session",
            "session_token",
            "token",
            "access_token",
            "refresh_token",
            "private_key",
            "api_key",
            "security_code",
        }
    )

    @classmethod
    def get_by_id(cls, ussd_payment_method_id) -> USSDPaymentMethod | None:
        """Retrieve USSD details by their primary key."""
        return USSDPaymentMethodSelector.get_by_id(
            ussd_payment_method_id,
        )

    @classmethod
    def get_by_payment_method_id(
        cls,
        payment_method_id,
    ) -> USSDPaymentMethod | None:
        """Retrieve USSD details associated with a central payment method."""
        return USSDPaymentMethodSelector.get_by_payment_method_id(
            payment_method_id,
        )

    @classmethod
    def get_available_for_payment_method(
        cls,
        payment_method_id,
    ) -> USSDPaymentMethod | None:
        """Retrieve available USSD details for a central payment method."""
        return USSDPaymentMethodSelector.get_available_for_payment_method(
            payment_method_id,
        )

    @classmethod
    def get_all(cls):
        """Return all USSD payment method details."""
        return USSDPaymentMethodSelector.get_all()

    @classmethod
    def get_available(cls):
        """Return all USSD channels currently marked as available."""
        return USSDPaymentMethodSelector.get_available()

    @classmethod
    def get_unavailable(cls):
        """Return all USSD channels currently marked as unavailable."""
        return USSDPaymentMethodSelector.get_unavailable()

    @classmethod
    def get_queryset_for_display(cls):
        """Return available USSD channels in their display order."""
        return USSDPaymentMethodSelector.get_queryset_for_display()

    @classmethod
    def create(
        cls,
        payment_method=None,
        *,
        payment_method_id=None,
        **attributes,
    ) -> USSDPaymentMethod:
        """
        Create USSD details for a central payment method.

        Either a PaymentMethod instance or its primary key may be supplied.
        The one-to-one relationship prevents a central payment method from
        receiving multiple USSD detail records.
        """
        if payment_method is None and payment_method_id is None:
            raise ValidationError(
                {
                    "payment_method": (
                        "A central payment method is required."
                    )
                }
            )

        if payment_method is not None and payment_method_id is not None:
            raise ValidationError(
                {
                    "payment_method": (
                        "Supply either payment_method or "
                        "payment_method_id, not both."
                    )
                }
            )

        cls._validate_metadata(attributes.get("metadata", {}))

        if payment_method is not None:
            payment_method_id = getattr(payment_method, "pk", None)

            if payment_method_id is None:
                raise ValidationError(
                    {
                        "payment_method": (
                            "A saved central payment method is required."
                        )
                    }
                )

        if payment_method_id is not None:
            if cls.get_by_payment_method_id(payment_method_id) is not None:
                raise ValidationError(
                    {
                        "payment_method": (
                            "USSD details already exist for this "
                            "payment method."
                        )
                    }
                )

        instance = cls.MODEL(
            payment_method=payment_method,
            payment_method_id=(
                payment_method_id if payment_method is None else None
            ),
            **attributes,
        )

        try:
            with transaction.atomic():
                instance.save()
        except IntegrityError as exc:
            raise ValidationError(
                {
                    "payment_method": (
                        "USSD details could not be created because "
                        "the payment method may already have USSD details."
                    )
                }
            ) from exc

        return instance

    @classmethod
    def update(
        cls,
        ussd_payment_method_id,
        attributes: Mapping[str, Any] | None = None,
        **changes,
    ) -> USSDPaymentMethod | None:
        """
        Update an existing USSD payment method.

        Only explicitly supported supplementary fields can be changed.
        The primary key, central payment method relationship, and audit
        timestamps are managed outside this update operation.
        """
        instance = cls.get_by_id(ussd_payment_method_id)

        if instance is None:
            return None

        updates = cls._merge_attributes(attributes, changes)
        cls._validate_update_fields(updates)

        if "metadata" in updates:
            cls._validate_metadata(updates["metadata"])

        for field, value in updates.items():
            setattr(instance, field, value)

        with transaction.atomic():
            instance.save()

        return instance

    @classmethod
    def update_by_payment_method_id(
        cls,
        payment_method_id,
        attributes: Mapping[str, Any] | None = None,
        **changes,
    ) -> USSDPaymentMethod | None:
        """Update USSD details using their central payment method ID."""
        instance = cls.get_by_payment_method_id(payment_method_id)

        if instance is None:
            return None

        return cls.update(
            instance.pk,
            attributes,
            **changes,
        )

    @classmethod
    def delete(cls, ussd_payment_method_id) -> bool:
        """
        Delete USSD details by primary key.

        This operation deletes only the supplementary USSD record. It does
        not delete or modify the associated central PaymentMethod.
        """
        instance = cls.get_by_id(ussd_payment_method_id)

        if instance is None:
            return False

        with transaction.atomic():
            instance.delete()

        return True

    @classmethod
    def delete_by_payment_method_id(cls, payment_method_id) -> bool:
        """Delete supplementary USSD details for a central payment method."""
        instance = cls.get_by_payment_method_id(payment_method_id)

        if instance is None:
            return False

        return cls.delete(instance.pk)

    @classmethod
    def set_availability(
        cls,
        ussd_payment_method_id,
        is_available: bool,
    ) -> USSDPaymentMethod | None:
        """Set whether a USSD channel is available for customer use."""
        cls._validate_boolean("is_available", is_available)

        return cls.update(
            ussd_payment_method_id,
            is_available=is_available,
        )

    @classmethod
    def make_available(
        cls,
        ussd_payment_method_id,
    ) -> USSDPaymentMethod | None:
        """Mark a USSD channel as available."""
        return cls.set_availability(
            ussd_payment_method_id,
            True,
        )

    @classmethod
    def make_unavailable(
        cls,
        ussd_payment_method_id,
    ) -> USSDPaymentMethod | None:
        """Mark a USSD channel as unavailable."""
        return cls.set_availability(
            ussd_payment_method_id,
            False,
        )

    @classmethod
    def set_availability_by_payment_method_id(
        cls,
        payment_method_id,
        is_available: bool,
    ) -> USSDPaymentMethod | None:
        """Set availability using the central payment method ID."""
        cls._validate_boolean("is_available", is_available)

        return cls.update_by_payment_method_id(
            payment_method_id,
            is_available=is_available,
        )

    @classmethod
    def update_instructions(
        cls,
        ussd_payment_method_id,
        instructions: str,
    ) -> USSDPaymentMethod | None:
        """Update customer-facing USSD access instructions."""
        if not isinstance(instructions, str):
            raise ValidationError(
                {
                    "instructions": (
                        "Instructions must be supplied as text."
                    )
                }
            )

        return cls.update(
            ussd_payment_method_id,
            instructions=instructions,
        )

    @classmethod
    def update_metadata(
        cls,
        ussd_payment_method_id,
        metadata: dict,
        *,
        merge: bool = False,
    ) -> USSDPaymentMethod | None:
        """
        Replace or merge non-sensitive USSD metadata.

        Metadata must be a dictionary. Keys associated with authentication
        credentials or security secrets are rejected recursively.
        """
        cls._validate_metadata(metadata)

        instance = cls.get_by_id(ussd_payment_method_id)

        if instance is None:
            return None

        if merge:
            updated_metadata = {
                **instance.metadata,
                **metadata,
            }
        else:
            updated_metadata = metadata

        return cls.update(
            instance.pk,
            metadata=updated_metadata,
        )

    @classmethod
    def update_device_support(
        cls,
        ussd_payment_method_id,
        *,
        supports_smartphone: bool | None = None,
        supports_feature_phone: bool | None = None,
    ) -> USSDPaymentMethod | None:
        """Update the device categories supported by a USSD channel."""
        updates = {}

        if supports_smartphone is not None:
            cls._validate_boolean(
                "supports_smartphone",
                supports_smartphone,
            )
            updates["supports_smartphone"] = supports_smartphone

        if supports_feature_phone is not None:
            cls._validate_boolean(
                "supports_feature_phone",
                supports_feature_phone,
            )
            updates["supports_feature_phone"] = supports_feature_phone

        if not updates:
            raise ValidationError(
                {
                    "device_support": (
                        "At least one device support value must be supplied."
                    )
                }
            )

        return cls.update(
            ussd_payment_method_id,
            **updates,
        )

    @classmethod
    def update_mobile_number_requirement(
        cls,
        ussd_payment_method_id,
        required: bool,
    ) -> USSDPaymentMethod | None:
        """Change whether a USSD channel requires a mobile number."""
        cls._validate_boolean("requires_mobile_number", required)

        return cls.update(
            ussd_payment_method_id,
            requires_mobile_number=required,
        )

    @classmethod
    def configure_channel(
        cls,
        ussd_payment_method_id,
        *,
        provider_type: str | None = None,
        provider_name: str | None = None,
        channel_type: str | None = None,
        channel_name: str | None = None,
        ussd_code: str | None = None,
        country_code: str | None = None,
        currency: str | None = None,
        instructions: str | None = None,
    ) -> USSDPaymentMethod | None:
        """
        Update the provider, channel, regional, and instruction details.

        Values omitted as None are left unchanged. Empty strings can be
        supplied explicitly to clear optional text fields where permitted
        by the model's validation rules.
        """
        supplied_values = {
            "provider_type": provider_type,
            "provider_name": provider_name,
            "channel_type": channel_type,
            "channel_name": channel_name,
            "ussd_code": ussd_code,
            "country_code": country_code,
            "currency": currency,
            "instructions": instructions,
        }

        updates = {
            field: value
            for field, value in supplied_values.items()
            if value is not None
        }

        if not updates:
            raise ValidationError(
                {
                    "configuration": (
                        "At least one channel configuration value "
                        "must be supplied."
                    )
                }
            )

        return cls.update(
            ussd_payment_method_id,
            **updates,
        )

    @classmethod
    def get_or_create_for_payment_method(
        cls,
        payment_method,
        defaults: Mapping[str, Any] | None = None,
    ) -> tuple[USSDPaymentMethod, bool]:
        """
        Retrieve existing USSD details or create them for a payment method.

        The payment method must already be saved. Defaults are used only
        when a new supplementary record is created.
        """
        payment_method_id = getattr(payment_method, "pk", None)

        if payment_method_id is None:
            raise ValidationError(
                {
                    "payment_method": (
                        "A saved central payment method is required."
                    )
                }
            )

        defaults = dict(defaults or {})
        cls._validate_update_fields(defaults)

        if "metadata" in defaults:
            cls._validate_metadata(defaults["metadata"])

        with transaction.atomic():
            instance = (
                cls.MODEL.objects.select_for_update()
                .filter(payment_method_id=payment_method_id)
                .first()
            )

            if instance is not None:
                return instance, False

            try:
                instance = cls.create(
                    payment_method=payment_method,
                    **defaults,
                )
            except ValidationError:
                # A concurrent request may have created the one-to-one
                # record after the initial lookup.
                instance = cls.get_by_payment_method_id(
                    payment_method_id,
                )

                if instance is None:
                    raise

                return instance, False

        return instance, True

    @classmethod
    def bulk_set_availability(
        cls,
        ussd_payment_method_ids,
        is_available: bool,
    ) -> int:
        """
        Set availability for a collection of USSD records.

        Each record is saved individually so model validation and automatic
        updated_at handling are preserved. Returns the number of records
        changed.
        """
        cls._validate_boolean("is_available", is_available)

        if not ussd_payment_method_ids:
            return 0

        updated_count = 0

        with transaction.atomic():
            queryset = cls.MODEL.objects.select_for_update().filter(
                pk__in=ussd_payment_method_ids,
            )

            for instance in queryset.iterator():
                if instance.is_available == is_available:
                    continue

                instance.is_available = is_available
                instance.save()
                updated_count += 1

        return updated_count

    @classmethod
    def bulk_update_device_support(
        cls,
        ussd_payment_method_ids,
        *,
        supports_smartphone: bool | None = None,
        supports_feature_phone: bool | None = None,
    ) -> int:
        """Update device compatibility for multiple USSD channels."""
        updates = {}

        if supports_smartphone is not None:
            cls._validate_boolean(
                "supports_smartphone",
                supports_smartphone,
            )
            updates["supports_smartphone"] = supports_smartphone

        if supports_feature_phone is not None:
            cls._validate_boolean(
                "supports_feature_phone",
                supports_feature_phone,
            )
            updates["supports_feature_phone"] = supports_feature_phone

        if not updates:
            raise ValidationError(
                {
                    "device_support": (
                        "At least one device support value must be supplied."
                    )
                }
            )

        if not ussd_payment_method_ids:
            return 0

        updated_count = 0

        with transaction.atomic():
            queryset = cls.MODEL.objects.select_for_update().filter(
                pk__in=ussd_payment_method_ids,
            )

            for instance in queryset.iterator():
                changed = False

                for field, value in updates.items():
                    if getattr(instance, field) == value:
                        continue

                    setattr(instance, field, value)
                    changed = True

                if changed:
                    instance.save()
                    updated_count += 1

        return updated_count

    @classmethod
    def _merge_attributes(
        cls,
        attributes: Mapping[str, Any] | None,
        changes: Mapping[str, Any],
    ) -> dict:
        """Combine mapping-based and keyword-based update values."""
        if attributes is None:
            updates = {}
        elif isinstance(attributes, Mapping):
            updates = dict(attributes)
        else:
            raise ValidationError(
                {
                    "attributes": (
                        "Update attributes must be supplied as a mapping."
                    )
                }
            )

        overlapping_fields = updates.keys() & changes.keys()

        if overlapping_fields:
            raise ValidationError(
                {
                    field: (
                        "A field cannot be supplied in both the attributes "
                        "mapping and keyword arguments."
                    )
                    for field in overlapping_fields
                }
            )

        updates.update(changes)
        return updates

    @classmethod
    def _validate_update_fields(cls, updates: Mapping[str, Any]) -> None:
        """Reject unsupported or protected fields before updating a record."""
        invalid_fields = set(updates) - cls.UPDATEABLE_FIELDS

        if invalid_fields:
            raise ValidationError(
                {
                    field: (
                        "This field cannot be updated through the "
                        "USSD payment method service."
                    )
                    for field in sorted(invalid_fields)
                }
            )

    @classmethod
    def _validate_boolean(cls, field: str, value: Any) -> None:
        """Require an actual boolean for boolean business operations."""
        if not isinstance(value, bool):
            raise ValidationError(
                {
                    field: "A boolean value is required."
                }
            )

    @classmethod
    def _validate_metadata(cls, metadata: Any) -> None:
        """
        Validate metadata structure and reject sensitive key names.

        This is a defensive service-level check. The model remains
        responsible for validating its own field values.
        """
        if not isinstance(metadata, dict):
            raise ValidationError(
                {
                    "metadata": "Metadata must be a dictionary."
                }
            )

        sensitive_keys = cls._find_sensitive_metadata_keys(metadata)

        if sensitive_keys:
            raise ValidationError(
                {
                    "metadata": (
                        "Metadata must not contain authentication "
                        "credentials or security secrets. "
                        f"Sensitive keys detected: {', '.join(sensitive_keys)}."
                    )
                }
            )

    @classmethod
    def _find_sensitive_metadata_keys(
        cls,
        metadata: dict,
        prefix: str = "",
    ) -> list[str]:
        """Recursively identify metadata keys associated with secrets."""
        sensitive_keys = []

        for key, value in metadata.items():
            normalized_key = str(key).strip().lower()
            normalized_parts = normalized_key.replace("-", "_").split("_")

            is_sensitive = (
                normalized_key in cls.SENSITIVE_METADATA_KEY_TERMS
                or any(
                    part in cls.SENSITIVE_METADATA_KEY_TERMS
                    for part in normalized_parts
                )
            )

            qualified_key = (
                f"{prefix}.{key}" if prefix else str(key)
            )

            if is_sensitive:
                sensitive_keys.append(qualified_key)
                continue

            if isinstance(value, dict):
                sensitive_keys.extend(
                    cls._find_sensitive_metadata_keys(
                        value,
                        prefix=qualified_key,
                    )
                )
            elif isinstance(value, list):
                for index, item in enumerate(value):
                    if isinstance(item, dict):
                        sensitive_keys.extend(
                            cls._find_sensitive_metadata_keys(
                                item,
                                prefix=f"{qualified_key}[{index}]",
                            )
                        )

        return sensitive_keys