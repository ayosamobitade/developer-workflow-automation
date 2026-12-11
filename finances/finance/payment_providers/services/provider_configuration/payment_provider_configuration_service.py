from __future__ import annotations

import logging
from typing import Any, Mapping
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_providers.models.provider_configuration.payment_provider_configuration import (
    PaymentProviderConfiguration,
)
from core.finance.payment_providers.selectors.provider_configuration.payment_provider_configuration_selector import (
    count_payment_provider_configurations,
    get_active_default_payment_provider_configuration,
    get_active_payment_provider_configurations,
    get_currently_effective_payment_provider_configurations,
    get_default_payment_provider_configuration,
    get_default_payment_provider_configurations,
    get_expired_payment_provider_configurations,
    get_inactive_payment_provider_configurations,
    get_latest_payment_provider_configuration_version,
    get_payment_provider_configuration,
    get_payment_provider_configuration_by_id,
    get_payment_provider_configuration_versions,
    get_payment_provider_configurations,
    get_payment_provider_configurations_by_environment,
    get_payment_provider_configurations_by_provider,
    get_payment_provider_configurations_by_status,
    get_payment_provider_configurations_ordered,
    get_payment_provider_configurations_with_filters,
    get_scheduled_payment_provider_configurations,
    payment_provider_configuration_exists,
    payment_provider_has_default_configuration,
    search_payment_provider_configurations,
)

logger = logging.getLogger(__name__)


class PaymentProviderConfigurationService:
    """
    Coordinate payment provider configuration operations.

    Selectors remain responsible for read-only queries. This service owns
    configuration creation, updates, deletion, activation, default selection,
    and validation of business operations.

    Sensitive credentials and payment data must never be stored in
    configuration or metadata JSON. The model validates both fields before
    persistence.
    """

    MODEL = PaymentProviderConfiguration
    SELECTOR = staticmethod(get_payment_provider_configurations)

    UPDATABLE_FIELDS = frozenset({
        "name",
        "description",
        "configuration",
        "version",
        "is_active",
        "is_default",
        "effective_from",
        "effective_until",
        "metadata",
    })

    @classmethod
    def _normalize_name(cls, name: str) -> str:
        if not isinstance(name, str):
            raise ValidationError({
                "name": "Configuration name must be a string."
            })

        normalized_name = name.strip()

        if not normalized_name:
            raise ValidationError({
                "name": "Configuration name cannot be empty."
            })

        if len(normalized_name) > 150:
            raise ValidationError({
                "name": "Configuration name cannot exceed 150 characters."
            })

        return normalized_name

    @classmethod
    def _normalize_uuid(cls, value: Any, field_name: str) -> UUID:
        if isinstance(value, UUID):
            return value

        try:
            return UUID(str(value))
        except (TypeError, ValueError, AttributeError):
            raise ValidationError({
                field_name: f"A valid {field_name.replace('_', ' ')} is required."
            }) from None

    @classmethod
    def _get_configuration(
        cls,
        configuration_id: UUID | str,
        *,
        for_update: bool = False,
    ) -> PaymentProviderConfiguration:
        normalized_id = cls._normalize_uuid(
            configuration_id,
            "configuration_id",
        )

        if for_update:
            try:
                return (
                    cls.MODEL.objects.select_for_update()
                    .select_related("provider", "environment")
                    .get(pk=normalized_id)
                )
            except cls.MODEL.DoesNotExist:
                raise ValidationError({
                    "configuration_id": "Payment provider configuration was not found."
                }) from None

        configuration = get_payment_provider_configuration_by_id(
            normalized_id,
        )

        if configuration is None:
            raise ValidationError({
                "configuration_id": "Payment provider configuration was not found."
            })

        return configuration

    @classmethod
    def _validate_provider_environment(
        cls,
        provider_id: UUID | str,
        environment_id: UUID | str,
    ) -> tuple[UUID, UUID]:
        return (
            cls._normalize_uuid(provider_id, "provider_id"),
            cls._normalize_uuid(environment_id, "environment_id"),
        )

    @classmethod
    def _save_validated(
        cls,
        configuration: PaymentProviderConfiguration,
        *,
        update_fields: list[str] | None = None,
    ) -> PaymentProviderConfiguration:
        """
        Run model validation and persist a configuration.

        The model's save method also invokes full_clean. Keeping validation
        here makes service-level failures explicit before persistence.
        """
        try:
            configuration.full_clean()
            if update_fields is None:
                configuration.save()
            else:
                configuration.save(update_fields=update_fields)
        except ValidationError:
            raise
        except IntegrityError as exc:
            logger.warning(
                "Database constraint prevented payment provider configuration save.",
                extra={
                    "configuration_id": str(configuration.pk),
                    "provider_id": str(configuration.provider_id),
                    "environment_id": str(configuration.environment_id),
                },
            )
            raise ValidationError(
                "The payment provider configuration conflicts with an existing record."
            ) from exc

        return configuration

    @classmethod
    @transaction.atomic
    def create_configuration(
        cls,
        *,
        provider,
        environment,
        name: str,
        description: str = "",
        configuration: Mapping[str, Any] | None = None,
        version: int = 1,
        is_active: bool = True,
        is_default: bool = False,
        effective_from=None,
        effective_until=None,
        metadata: Mapping[str, Any] | None = None,
    ) -> PaymentProviderConfiguration:
        """
        Create a provider configuration after validating its business data.

        Provider and environment may be model instances or valid primary keys.
        """
        if provider is None:
            raise ValidationError({
                "provider": "A payment provider is required."
            })

        if environment is None:
            raise ValidationError({
                "environment": "A payment provider environment is required."
            })

        normalized_name = cls._normalize_name(name)

        provider_id = getattr(provider, "pk", provider)
        environment_id = getattr(environment, "pk", environment)

        provider_id, environment_id = cls._validate_provider_environment(
            provider_id,
            environment_id,
        )

        if payment_provider_configuration_exists(
            provider_id=provider_id,
            environment_id=environment_id,
            name=normalized_name,
        ):
            raise ValidationError({
                "name": "A configuration with this name already exists for this provider and environment."
            })

        if is_default and payment_provider_has_default_configuration(
            provider_id,
            environment_id,
        ):
            raise ValidationError({
                "is_default": "A default configuration already exists for this provider and environment."
            })

        configuration_instance = cls.MODEL(
            provider_id=provider_id,
            environment_id=environment_id,
            name=normalized_name,
            description=description,
            configuration=dict(configuration or {}),
            version=version,
            is_active=is_active,
            is_default=is_default,
            effective_from=effective_from,
            effective_until=effective_until,
            metadata=dict(metadata or {}),
        )

        try:
            cls._save_validated(configuration_instance)
        except ValidationError:
            logger.warning(
                "Payment provider configuration creation failed validation.",
                extra={
                    "provider_id": str(provider_id),
                    "environment_id": str(environment_id),
                    "name": normalized_name,
                },
            )
            raise

        logger.info(
            "Payment provider configuration created.",
            extra={
                "configuration_id": str(configuration_instance.pk),
                "provider_id": str(provider_id),
                "environment_id": str(environment_id),
                "name": normalized_name,
            },
        )

        return configuration_instance

    @classmethod
    @transaction.atomic
    def update_configuration(
        cls,
        configuration_id: UUID | str,
        *,
        updates: Mapping[str, Any] | None = None,
        **kwargs,
    ) -> PaymentProviderConfiguration:
        """
        Update an existing configuration.

        Only explicitly supported configuration fields may be changed.
        Provider and environment associations are immutable through this
        operation to prevent accidental movement between processing contexts.
        """
        changes = dict(updates or {})
        changes.update(kwargs)

        if not changes:
            raise ValidationError({
                "updates": "At least one configuration update is required."
            })

        unsupported_fields = set(changes) - cls.UPDATABLE_FIELDS
        if unsupported_fields:
            raise ValidationError({
                "updates": (
                    "Unsupported configuration fields: "
                    + ", ".join(sorted(unsupported_fields))
                )
            })

        configuration = cls._get_configuration(
            configuration_id,
            for_update=True,
        )

        if "name" in changes:
            changes["name"] = cls._normalize_name(changes["name"])

            if payment_provider_configuration_exists(
                provider_id=configuration.provider_id,
                environment_id=configuration.environment_id,
                name=changes["name"],
                exclude_id=configuration.pk,
            ):
                raise ValidationError({
                    "name": "A configuration with this name already exists for this provider and environment."
                })

        if "configuration" in changes and changes["configuration"] is None:
            changes["configuration"] = {}

        if "metadata" in changes and changes["metadata"] is None:
            changes["metadata"] = {}

        if "is_default" in changes and changes["is_default"]:
            if payment_provider_has_default_configuration(
                configuration.provider_id,
                configuration.environment_id,
                exclude_id=configuration.pk,
            ):
                raise ValidationError({
                    "is_default": "A default configuration already exists for this provider and environment."
                })

        for field_name, value in changes.items():
            setattr(configuration, field_name, value)

        cls._save_validated(configuration)

        logger.info(
            "Payment provider configuration updated.",
            extra={
                "configuration_id": str(configuration.pk),
                "updated_fields": sorted(changes),
            },
        )

        return configuration

    @classmethod
    @transaction.atomic
    def delete_configuration(
        cls,
        configuration_id: UUID | str,
    ) -> None:
        """Delete a configuration."""
        configuration = cls._get_configuration(
            configuration_id,
            for_update=True,
        )

        configuration_id = str(configuration.pk)

        try:
            configuration.delete()
        except IntegrityError as exc:
            logger.exception(
                "Payment provider configuration deletion failed.",
                extra={"configuration_id": configuration_id},
            )
            raise ValidationError(
                "This configuration cannot be deleted because it is referenced by other records."
            ) from exc

        logger.info(
            "Payment provider configuration deleted.",
            extra={"configuration_id": configuration_id},
        )

    @classmethod
    @transaction.atomic
    def activate_configuration(
        cls,
        configuration_id: UUID | str,
    ) -> PaymentProviderConfiguration:
        """Activate a configuration after model and provider validation."""
        configuration = cls._get_configuration(
            configuration_id,
            for_update=True,
        )

        if configuration.is_active:
            return configuration

        configuration.is_active = True
        cls._save_validated(configuration)

        logger.info(
            "Payment provider configuration activated.",
            extra={"configuration_id": str(configuration.pk)},
        )

        return configuration

    @classmethod
    @transaction.atomic
    def deactivate_configuration(
        cls,
        configuration_id: UUID | str,
    ) -> PaymentProviderConfiguration:
        """Deactivate a configuration without deleting its history."""
        configuration = cls._get_configuration(
            configuration_id,
            for_update=True,
        )

        if not configuration.is_active:
            return configuration

        configuration.is_active = False
        cls._save_validated(configuration)

        logger.info(
            "Payment provider configuration deactivated.",
            extra={"configuration_id": str(configuration.pk)},
        )

        return configuration

    @classmethod
    @transaction.atomic
    def set_default_configuration(
        cls,
        configuration_id: UUID | str,
    ) -> PaymentProviderConfiguration:
        """
        Make a configuration the default for its provider and environment.

        The existing default is cleared in the same transaction before the
        selected configuration is saved, preserving the database's
        one-default-per-provider-and-environment constraint.
        """
        configuration = cls._get_configuration(
            configuration_id,
            for_update=True,
        )

        if configuration.is_default:
            return configuration

        existing_default = (
            cls.MODEL.objects.select_for_update()
            .filter(
                provider_id=configuration.provider_id,
                environment_id=configuration.environment_id,
                is_default=True,
            )
            .exclude(pk=configuration.pk)
            .first()
        )

        if existing_default is not None:
            existing_default.is_default = False
            cls._save_validated(existing_default)

        configuration.is_default = True
        cls._save_validated(configuration)

        logger.info(
            "Default payment provider configuration changed.",
            extra={
                "configuration_id": str(configuration.pk),
                "provider_id": str(configuration.provider_id),
                "environment_id": str(configuration.environment_id),
            },
        )

        return configuration

    @classmethod
    @transaction.atomic
    def clear_default_configuration(
        cls,
        configuration_id: UUID | str,
    ) -> PaymentProviderConfiguration:
        """Remove the default designation from a configuration."""
        configuration = cls._get_configuration(
            configuration_id,
            for_update=True,
        )

        if not configuration.is_default:
            return configuration

        configuration.is_default = False
        cls._save_validated(configuration)

        logger.info(
            "Default designation removed from payment provider configuration.",
            extra={"configuration_id": str(configuration.pk)},
        )

        return configuration

    @classmethod
    def get_configuration(
        cls,
        configuration_id: UUID | str,
    ) -> PaymentProviderConfiguration:
        """Retrieve a configuration by primary key."""
        return cls._get_configuration(configuration_id)

    @classmethod
    def get_configuration_by_provider_environment_and_name(
        cls,
        provider_id: UUID | str,
        environment_id: UUID | str,
        name: str,
    ) -> PaymentProviderConfiguration | None:
        """Retrieve a configuration by provider, environment, and name."""
        provider_id, environment_id = cls._validate_provider_environment(
            provider_id,
            environment_id,
        )
        normalized_name = cls._normalize_name(name)

        return get_payment_provider_configuration(
            provider_id,
            environment_id,
            normalized_name,
        )

    @classmethod
    def get_configurations(cls) -> QuerySet:
        """Return all configurations with provider and environment loaded."""
        return get_payment_provider_configurations()

    @classmethod
    def get_configurations_by_provider(
        cls,
        provider_id: UUID | str,
    ) -> QuerySet:
        """Return configurations belonging to a provider."""
        provider_id = cls._normalize_uuid(provider_id, "provider_id")
        return get_payment_provider_configurations_by_provider(provider_id)

    @classmethod
    def get_configurations_by_environment(
        cls,
        environment_id: UUID | str,
    ) -> QuerySet:
        """Return configurations belonging to an environment."""
        environment_id = cls._normalize_uuid(
            environment_id,
            "environment_id",
        )
        return get_payment_provider_configurations_by_environment(
            environment_id,
        )

    @classmethod
    def get_active_configurations(cls) -> QuerySet:
        """Return active configurations whose providers are active and enabled."""
        return get_active_payment_provider_configurations()

    @classmethod
    def get_inactive_configurations(cls) -> QuerySet:
        """Return explicitly deactivated configurations."""
        return get_inactive_payment_provider_configurations()

    @classmethod
    def get_default_configurations(cls) -> QuerySet:
        """Return all configurations marked as default."""
        return get_default_payment_provider_configurations()

    @classmethod
    def get_default_configuration(
        cls,
        provider_id: UUID | str,
        environment_id: UUID | str,
    ) -> PaymentProviderConfiguration | None:
        """Retrieve the default configuration for a provider and environment."""
        provider_id, environment_id = cls._validate_provider_environment(
            provider_id,
            environment_id,
        )
        return get_default_payment_provider_configuration(
            provider_id,
            environment_id,
        )

    @classmethod
    def get_active_default_configuration(
        cls,
        provider_id: UUID | str,
        environment_id: UUID | str,
    ) -> PaymentProviderConfiguration | None:
        """Retrieve the active default configuration for a provider and environment."""
        provider_id, environment_id = cls._validate_provider_environment(
            provider_id,
            environment_id,
        )
        return get_active_default_payment_provider_configuration(
            provider_id,
            environment_id,
        )

    @classmethod
    def get_configurations_by_status(
        cls,
        *,
        is_active: bool | None = None,
        is_default: bool | None = None,
    ) -> QuerySet:
        """Filter configurations by active and default status."""
        return get_payment_provider_configurations_by_status(
            is_active=is_active,
            is_default=is_default,
        )

    @classmethod
    def get_currently_effective_configurations(
        cls,
        *,
        provider_id: UUID | str | None = None,
        environment_id: UUID | str | None = None,
        at=None,
    ) -> QuerySet:
        """Return active configurations effective at the specified moment."""
        if provider_id is not None:
            provider_id = cls._normalize_uuid(provider_id, "provider_id")

        if environment_id is not None:
            environment_id = cls._normalize_uuid(
                environment_id,
                "environment_id",
            )

        return get_currently_effective_payment_provider_configurations(
            provider_id=provider_id,
            environment_id=environment_id,
            at=at,
        )

    @classmethod
    def get_expired_configurations(cls, *, at=None) -> QuerySet:
        """Return active configurations whose effective periods have expired."""
        return get_expired_payment_provider_configurations(at=at)

    @classmethod
    def get_scheduled_configurations(cls, *, at=None) -> QuerySet:
        """Return active configurations whose effective periods have not started."""
        return get_scheduled_payment_provider_configurations(at=at)

    @classmethod
    def search_configurations(
        cls,
        search_term: str,
    ) -> QuerySet:
        """Search configuration names, descriptions, provider names, and environments."""
        return search_payment_provider_configurations(search_term)

    @classmethod
    def get_configurations_with_filters(
        cls,
        *,
        provider_id: UUID | str | None = None,
        environment_id: UUID | str | None = None,
        is_active: bool | None = None,
        is_default: bool | None = None,
        version: int | None = None,
        effective_at=None,
    ) -> QuerySet:
        """Retrieve configurations using supported optional filters."""
        if provider_id is not None:
            provider_id = cls._normalize_uuid(provider_id, "provider_id")

        if environment_id is not None:
            environment_id = cls._normalize_uuid(
                environment_id,
                "environment_id",
            )

        if version is not None and version < 1:
            raise ValidationError({
                "version": "Configuration version must be at least 1."
            })

        return get_payment_provider_configurations_with_filters(
            provider_id=provider_id,
            environment_id=environment_id,
            is_active=is_active,
            is_default=is_default,
            version=version,
            effective_at=effective_at,
        )

    @classmethod
    def get_latest_configuration_version(
        cls,
        provider_id: UUID | str,
        environment_id: UUID | str,
    ) -> PaymentProviderConfiguration | None:
        """Retrieve the highest configuration version for a provider and environment."""
        provider_id, environment_id = cls._validate_provider_environment(
            provider_id,
            environment_id,
        )
        return get_latest_payment_provider_configuration_version(
            provider_id,
            environment_id,
        )

    @classmethod
    def get_configuration_versions(
        cls,
        provider_id: UUID | str,
        environment_id: UUID | str,
    ) -> QuerySet:
        """Return provider configuration versions in descending version order."""
        provider_id, environment_id = cls._validate_provider_environment(
            provider_id,
            environment_id,
        )
        return get_payment_provider_configuration_versions(
            provider_id,
            environment_id,
        )

    @classmethod
    def get_ordered_configurations(
        cls,
        *,
        order_by: tuple[str, ...] | list[str] | None = None,
    ) -> QuerySet:
        """Return configurations using model ordering or caller-specified ordering."""
        if order_by is not None:
            if not isinstance(order_by, (tuple, list)) or not all(
                isinstance(field, str) and field.strip()
                for field in order_by
            ):
                raise ValidationError({
                    "order_by": "Ordering must be a list or tuple of field names."
                })

        return get_payment_provider_configurations_ordered(
            order_by=order_by,
        )

    @classmethod
    def configuration_exists(
        cls,
        *,
        provider_id: UUID | str,
        environment_id: UUID | str,
        name: str,
        exclude_id: UUID | str | None = None,
    ) -> bool:
        """Check whether a configuration name already exists in a provider environment."""
        provider_id, environment_id = cls._validate_provider_environment(
            provider_id,
            environment_id,
        )
        normalized_name = cls._normalize_name(name)

        if exclude_id is not None:
            exclude_id = cls._normalize_uuid(
                exclude_id,
                "exclude_id",
            )

        return payment_provider_configuration_exists(
            provider_id=provider_id,
            environment_id=environment_id,
            name=normalized_name,
            exclude_id=exclude_id,
        )

    @classmethod
    def has_default_configuration(
        cls,
        provider_id: UUID | str,
        environment_id: UUID | str,
        *,
        exclude_id: UUID | str | None = None,
    ) -> bool:
        """Check whether a provider environment already has a default configuration."""
        provider_id, environment_id = cls._validate_provider_environment(
            provider_id,
            environment_id,
        )

        if exclude_id is not None:
            exclude_id = cls._normalize_uuid(
                exclude_id,
                "exclude_id",
            )

        return payment_provider_has_default_configuration(
            provider_id,
            environment_id,
            exclude_id=exclude_id,
        )

    @classmethod
    def count_configurations(
        cls,
        *,
        provider_id: UUID | str | None = None,
        environment_id: UUID | str | None = None,
        is_active: bool | None = None,
        is_default: bool | None = None,
    ) -> int:
        """Count configurations matching optional provider, environment, and status filters."""
        if provider_id is not None:
            provider_id = cls._normalize_uuid(provider_id, "provider_id")

        if environment_id is not None:
            environment_id = cls._normalize_uuid(
                environment_id,
                "environment_id",
            )

        return count_payment_provider_configurations(
            provider_id=provider_id,
            environment_id=environment_id,
            is_active=is_active,
            is_default=is_default,
        )