from copy import deepcopy

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_methods.models.audit_and_synchronization.payment_method_provider_reference import (
    PaymentMethodProviderReference,
)
from core.finance.payment_methods.selectors.audit_and_synchronization.payment_method_provider_reference_selector import (
    PaymentMethodProviderReferenceSelector,
)


class PaymentMethodProviderReferenceService:
    """
    Provides transactional business operations for payment method provider
    references.

    A provider reference connects a central PaymentMethod to an identifier
    maintained by a payment provider. The central PaymentMethod and
    PaymentMethodProvider remain the source of truth for their respective
    records.

    This service manages provider-reference creation, updates, lifecycle,
    primary-reference selection, synchronization timestamps, expiration,
    and non-sensitive metadata.

    Provider references are identifiers, not payment credentials. Access
    tokens, authentication tokens, API keys, passwords, PINs, OTPs, card
    data, bank account data, and other security secrets must never be stored
    through this service.
    """

    model = PaymentMethodProviderReference
    selector = PaymentMethodProviderReferenceSelector

    WRITABLE_FIELDS = frozenset(
        {
            "payment_method",
            "payment_method_id",
            "provider",
            "provider_id",
            "provider_name",
            "reference_type",
            "reference",
            "environment",
            "status",
            "is_primary",
            "is_active",
            "provider_customer_reference",
            "provider_account_reference",
            "provider_metadata",
            "last_synchronized_at",
            "expires_at",
        }
    )

    PROTECTED_FIELDS = frozenset(
        {
            "id",
            "pk",
            "created_at",
            "updated_at",
        }
    )

    FORBIDDEN_METADATA_KEYS = frozenset(
        {
            "access_token",
            "account_number",
            "api_key",
            "apikey",
            "auth_token",
            "authentication_token",
            "authorization",
            "bank_account",
            "bank_account_number",
            "bearer_token",
            "card_data",
            "card_number",
            "client_secret",
            "credential",
            "credentials",
            "cvv",
            "cvc",
            "expiry",
            "expiry_date",
            "iban",
            "otp",
            "password",
            "pin",
            "private_key",
            "refresh_token",
            "routing_number",
            "secret",
            "secret_key",
            "security_code",
            "token",
        }
    )

    INACTIVE_STATUSES = frozenset(
        {
            model.Status.INACTIVE,
            model.Status.EXPIRED,
            model.Status.REVOKED,
            model.Status.FAILED,
        }
    )

    ACTIVE_STATUSES = frozenset(
        {
            model.Status.ACTIVE,
            model.Status.PENDING,
        }
    )

    @classmethod
    @transaction.atomic
    def create(cls, **validated_data) -> PaymentMethodProviderReference:
        """
        Create a provider reference.

        Both the central payment method and payment provider are required.
        Model validation enforces valid choices, lifecycle consistency,
        metadata structure, and database constraints.
        """
        cls._validate_fields(validated_data)

        errors = {}

        if not validated_data.get("payment_method") and not validated_data.get(
            "payment_method_id"
        ):
            errors["payment_method"] = (
                "A central payment method is required."
            )

        if not validated_data.get("provider") and not validated_data.get(
            "provider_id"
        ):
            errors["provider"] = "A payment provider is required."

        if errors:
            raise ValidationError(errors)

        if validated_data.get("is_primary"):
            cls._clear_existing_primary(
                payment_method=validated_data.get("payment_method"),
                payment_method_id=validated_data.get("payment_method_id"),
                provider=validated_data.get("provider"),
                provider_id=validated_data.get("provider_id"),
                environment=validated_data.get(
                    "environment",
                    cls.model.Environment.PRODUCTION,
                ),
            )

        reference = cls.model(**validated_data)
        reference.full_clean()
        reference.save()

        return reference

    @classmethod
    @transaction.atomic
    def update(
        cls,
        reference_id,
        **validated_data,
    ) -> PaymentMethodProviderReference:
        """
        Update an existing provider reference.

        Only explicitly supported fields can be modified. The reference
        is locked during the operation to prevent concurrent updates from
        silently overwriting one another.

        When a primary reference is moved to another payment method,
        provider, or environment, any existing primary reference in the
        target scope is cleared before the update.
        """
        if not validated_data:
            raise ValidationError(
                "At least one field must be provided for an update."
            )

        cls._validate_fields(validated_data)

        reference = cls._get_locked_reference(reference_id)

        target_payment_method_id = validated_data.get(
            "payment_method_id",
            getattr(
                validated_data.get("payment_method"),
                "pk",
                reference.payment_method_id,
            ),
        )
        target_provider_id = validated_data.get(
            "provider_id",
            getattr(
                validated_data.get("provider"),
                "pk",
                reference.provider_id,
            ),
        )
        target_environment = validated_data.get(
            "environment",
            reference.environment,
        )
        target_is_primary = validated_data.get(
            "is_primary",
            reference.is_primary,
        )
        target_is_active = validated_data.get(
            "is_active",
            reference.is_active,
        )
        target_status = cls.selector._normalize_choice(
            validated_data.get("status", reference.status)
        )

        if (
            target_is_primary
            and target_is_active
            and target_status in cls.model.Status.values
        ):
            cls._clear_existing_primary(
                payment_method_id=target_payment_method_id,
                provider_id=target_provider_id,
                environment=target_environment,
                exclude_id=reference.pk,
            )

        for field, value in validated_data.items():
            setattr(reference, field, value)

        reference.full_clean()
        reference.save()

        return reference

    @classmethod
    @transaction.atomic
    def delete(cls, reference_id) -> bool:
        """
        Delete a provider reference without deleting its payment method
        or payment provider.
        """
        reference = cls._get_locked_reference(reference_id)
        reference.delete()

        return True

    @classmethod
    @transaction.atomic
    def set_primary(
        cls,
        reference_id,
    ) -> PaymentMethodProviderReference:
        """
        Make a reference the primary reference for its payment method,
        provider, and environment.

        Any existing primary reference in the same scope is cleared
        within the same transaction.
        """
        reference = cls._get_locked_reference(reference_id)

        if not reference.is_active:
            raise ValidationError(
                {
                    "is_primary": (
                        "An inactive provider reference cannot be primary."
                    )
                }
            )

        if reference.status not in cls.ACTIVE_STATUSES:
            raise ValidationError(
                {
                    "status": (
                        "Only active or pending references can be primary."
                    )
                }
            )

        if reference.is_expired:
            raise ValidationError(
                {
                    "expires_at": (
                        "An expired provider reference cannot be primary."
                    )
                }
            )

        cls._clear_existing_primary(
            payment_method_id=reference.payment_method_id,
            provider_id=reference.provider_id,
            environment=reference.environment,
            exclude_id=reference.pk,
        )

        reference.is_primary = True
        reference.full_clean()
        reference.save()

        return reference

    @classmethod
    @transaction.atomic
    def clear_primary(
        cls,
        reference_id,
    ) -> PaymentMethodProviderReference:
        """Remove the primary designation from a provider reference."""
        reference = cls._get_locked_reference(reference_id)

        reference.is_primary = False
        reference.full_clean()
        reference.save()

        return reference

    @classmethod
    @transaction.atomic
    def set_status(
        cls,
        reference_id,
        status: str,
    ) -> PaymentMethodProviderReference:
        """
        Change the lifecycle status of a provider reference.

        ACTIVE and PENDING references remain active. INACTIVE, EXPIRED,
        REVOKED, and FAILED references become inactive and cannot remain
        primary.
        """
        if not isinstance(status, str):
            raise ValidationError(
                {
                    "status": "A valid provider reference status is required."
                }
            )

        status = cls.selector._normalize_choice(status)

        if status not in cls.model.Status.values:
            raise ValidationError(
                {
                    "status": "Select a valid provider reference status."
                }
            )

        reference = cls._get_locked_reference(reference_id)
        reference.status = status

        if status in cls.INACTIVE_STATUSES:
            reference.is_active = False
            reference.is_primary = False
        else:
            reference.is_active = True

        reference.full_clean()
        reference.save()

        return reference

    @classmethod
    @transaction.atomic
    def activate(
        cls,
        reference_id,
    ) -> PaymentMethodProviderReference:
        """
        Activate a provider reference by setting its status to ACTIVE.

        A reference that was previously inactive cannot be primary under
        the model's lifecycle rules. Primary designation can be assigned
        separately through set_primary().
        """
        reference = cls._get_locked_reference(reference_id)

        reference.status = cls.model.Status.ACTIVE
        reference.is_active = True

        reference.full_clean()
        reference.save()

        return reference

    @classmethod
    @transaction.atomic
    def deactivate(
        cls,
        reference_id,
    ) -> PaymentMethodProviderReference:
        """
        Deactivate a provider reference and remove its primary designation.
        """
        reference = cls._get_locked_reference(reference_id)

        reference.status = cls.model.Status.INACTIVE
        reference.is_active = False
        reference.is_primary = False

        reference.full_clean()
        reference.save()

        return reference

    @classmethod
    @transaction.atomic
    def mark_synchronized(
        cls,
        reference_id,
        synchronized_at=None,
    ) -> PaymentMethodProviderReference:
        """
        Record the timestamp of a successful provider synchronization.

        The model validates that the synchronization timestamp does not
        occur after the reference expiration timestamp.
        """
        if synchronized_at is None:
            synchronized_at = timezone.now()

        reference = cls._get_locked_reference(reference_id)
        reference.last_synchronized_at = synchronized_at

        reference.full_clean()
        reference.save()

        return reference

    @classmethod
    @transaction.atomic
    def update_metadata(
        cls,
        reference_id,
        metadata: dict,
        *,
        merge: bool = True,
    ) -> PaymentMethodProviderReference:
        """
        Update non-sensitive provider metadata.

        By default, supplied keys are merged into existing metadata.
        Set merge=False to replace the existing metadata entirely.

        Metadata must be a dictionary and must not contain credential,
        authentication, token, password, PIN, OTP, or financial-secret
        fields. Nested dictionaries and lists are checked recursively.
        """
        if not isinstance(metadata, dict):
            raise ValidationError(
                {
                    "provider_metadata": (
                        "Provider metadata must be a dictionary."
                    )
                }
            )

        if not isinstance(merge, bool):
            raise ValidationError(
                {
                    "merge": "The merge option must be a boolean value."
                }
            )

        cls._validate_metadata_keys(metadata)

        reference = cls._get_locked_reference(reference_id)

        if merge:
            updated_metadata = deepcopy(
                reference.provider_metadata or {}
            )
            updated_metadata.update(deepcopy(metadata))
        else:
            updated_metadata = deepcopy(metadata)

        cls._validate_metadata_keys(updated_metadata)

        reference.provider_metadata = updated_metadata
        reference.full_clean()
        reference.save()

        return reference

    @classmethod
    @transaction.atomic
    def clear_metadata(
        cls,
        reference_id,
    ) -> PaymentMethodProviderReference:
        """Remove all supplementary provider metadata."""
        reference = cls._get_locked_reference(reference_id)

        reference.provider_metadata = {}
        reference.full_clean()
        reference.save()

        return reference

    @classmethod
    @transaction.atomic
    def set_expiration(
        cls,
        reference_id,
        expires_at,
    ) -> PaymentMethodProviderReference:
        """
        Set or clear the expiration timestamp.

        Pass None to remove an existing expiration timestamp. The model
        validates the relationship between expiration and synchronization
        timestamps.
        """
        reference = cls._get_locked_reference(reference_id)

        reference.expires_at = expires_at
        reference.full_clean()
        reference.save()

        return reference

    @classmethod
    @transaction.atomic
    def expire(
        cls,
        reference_id,
        expired_at=None,
    ) -> PaymentMethodProviderReference:
        """
        Mark a provider reference as expired and inactive.

        The expiration timestamp defaults to the current time. The primary
        designation is removed as part of the same operation.
        """
        if expired_at is None:
            expired_at = timezone.now()

        reference = cls._get_locked_reference(reference_id)

        reference.status = cls.model.Status.EXPIRED
        reference.is_active = False
        reference.is_primary = False
        reference.expires_at = expired_at

        reference.full_clean()
        reference.save()

        return reference

    @classmethod
    @transaction.atomic
    def revoke(
        cls,
        reference_id,
    ) -> PaymentMethodProviderReference:
        """Revoke a provider reference and remove its primary designation."""
        reference = cls._get_locked_reference(reference_id)

        reference.status = cls.model.Status.REVOKED
        reference.is_active = False
        reference.is_primary = False

        reference.full_clean()
        reference.save()

        return reference

    @classmethod
    def get_by_id(cls, reference_id):
        """Retrieve a provider reference by its primary key."""
        return cls.selector.get_by_id(reference_id)

    @classmethod
    def get_for_payment_method(cls, payment_method):
        """Retrieve provider references belonging to a payment method."""
        return cls.selector.get_for_payment_method(payment_method)

    @classmethod
    def get_for_provider(cls, provider):
        """Retrieve provider references belonging to a payment provider."""
        return cls.selector.get_for_provider(provider)

    @classmethod
    def get_by_provider_reference(
        cls,
        provider,
        reference,
        environment=None,
    ):
        """Retrieve a provider reference using its external identifier."""
        return cls.selector.get_by_provider_reference(
            provider=provider,
            reference=reference,
            environment=environment,
        )

    @classmethod
    def get_primary_for_payment_method(
        cls,
        payment_method,
        provider=None,
        environment=None,
    ):
        """Retrieve primary references for a payment method."""
        return cls.selector.get_primary_for_payment_method(
            payment_method=payment_method,
            provider=provider,
            environment=environment,
        )

    @classmethod
    def get_usable(cls, at=None):
        """Retrieve provider references currently suitable for use."""
        return cls.selector.get_usable(at=at)

    @classmethod
    def get_expired(cls, at=None):
        """Retrieve provider references whose expiration has passed."""
        return cls.selector.get_expired(at=at)

    @classmethod
    def search(cls, query):
        """Search provider references using the selector's searchable fields."""
        return cls.selector.search(query)

    @classmethod
    def _get_locked_reference(
        cls,
        reference_id,
    ) -> PaymentMethodProviderReference:
        """
        Retrieve and lock a provider reference.

        The selector's get_by_id() returns a model instance rather than a
        queryset. The optimized base queryset is therefore used to apply
        select_for_update() before retrieving the record.
        """
        if reference_id is None:
            raise ValidationError(
                {
                    "reference_id": "A provider reference ID is required."
                }
            )

        reference = (
            cls.selector.get_queryset()
            .select_for_update()
            .filter(pk=reference_id)
            .first()
        )

        if reference is None:
            raise ValidationError(
                {
                    "reference_id": (
                        "The requested provider reference does not exist."
                    )
                }
            )

        return reference

    @classmethod
    def _clear_existing_primary(
        cls,
        *,
        payment_method=None,
        payment_method_id=None,
        provider=None,
        provider_id=None,
        environment=None,
        exclude_id=None,
    ) -> int:
        """
        Clear an existing primary reference within the target scope.

        The scope is defined by payment method, provider, and environment.
        This operation runs inside the calling transaction so that a
        subsequent validation or save failure rolls back the change.
        """
        if payment_method_id is None and payment_method is not None:
            payment_method_id = getattr(
                payment_method,
                "pk",
                payment_method,
            )

        if provider_id is None and provider is not None:
            provider_id = getattr(provider, "pk", provider)

        if not payment_method_id or not provider_id:
            raise ValidationError(
                {
                    "primary": (
                        "A payment method and provider are required "
                        "to select a primary reference."
                    )
                }
            )

        if environment is None:
            environment = cls.model.Environment.PRODUCTION
        else:
            environment = cls.selector._normalize_choice(environment)

        if environment not in cls.model.Environment.values:
            raise ValidationError(
                {
                    "environment": "Select a valid provider environment."
                }
            )

        queryset = cls.model.objects.filter(
            payment_method_id=payment_method_id,
            provider_id=provider_id,
            environment=environment,
            is_primary=True,
            is_active=True,
        )

        if exclude_id is not None:
            queryset = queryset.exclude(pk=exclude_id)

        return queryset.update(is_primary=False)

    @classmethod
    def _validate_fields(cls, values: dict) -> None:
        """
        Reject unsupported or protected model fields before applying changes.
        """
        if not isinstance(values, dict):
            raise ValidationError(
                "Provider reference data must be supplied as keyword arguments."
            )

        supplied_fields = set(values)
        protected_fields = supplied_fields & cls.PROTECTED_FIELDS
        unsupported_fields = supplied_fields - cls.WRITABLE_FIELDS

        errors = {}

        if protected_fields:
            errors["protected_fields"] = (
                "The following fields cannot be modified: "
                + ", ".join(sorted(protected_fields))
            )

        if unsupported_fields:
            errors["unsupported_fields"] = (
                "The following fields are not supported: "
                + ", ".join(sorted(unsupported_fields))
            )

        if "provider_metadata" in values:
            metadata = values["provider_metadata"]

            if not isinstance(metadata, dict):
                errors["provider_metadata"] = (
                    "Provider metadata must be a dictionary."
                )
            else:
                try:
                    cls._validate_metadata_keys(metadata)
                except ValidationError as exc:
                    errors.update(exc.message_dict)

        if errors:
            raise ValidationError(errors)

    @classmethod
    def _validate_metadata_keys(cls, metadata: dict) -> None:
        """
        Reject metadata keys that indicate sensitive credentials or secrets.

        The check is recursive so sensitive fields cannot be hidden inside
        nested metadata dictionaries or lists.
        """
        if not isinstance(metadata, dict):
            raise ValidationError(
                {
                    "provider_metadata": (
                        "Provider metadata must be a dictionary."
                    )
                }
            )

        forbidden = set()

        def inspect(value):
            if isinstance(value, dict):
                for key, nested_value in value.items():
                    normalized_key = (
                        str(key)
                        .strip()
                        .lower()
                        .replace("-", "_")
                        .replace(" ", "_")
                    )

                    if (
                        normalized_key in cls.FORBIDDEN_METADATA_KEYS
                        or normalized_key.endswith("_token")
                        or normalized_key.endswith("_secret")
                        or normalized_key.endswith("_password")
                        or normalized_key.endswith("_pin")
                        or normalized_key.endswith("_otp")
                    ):
                        forbidden.add(str(key))

                    inspect(nested_value)

            elif isinstance(value, (list, tuple)):
                for item in value:
                    inspect(item)

        inspect(metadata)

        if forbidden:
            raise ValidationError(
                {
                    "provider_metadata": (
                        "Sensitive credential or secret fields are not "
                        "permitted in provider metadata: "
                        + ", ".join(sorted(forbidden))
                    )
                }
            )