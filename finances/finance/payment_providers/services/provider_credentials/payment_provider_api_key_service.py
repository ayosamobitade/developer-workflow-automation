from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_credentials.payment_provider_api_key import (
    PaymentProviderApiKey,
)
from core.finance.payment_providers.selectors.provider_credentials.payment_provider_api_key_selector import (
    get_payment_provider_api_key_by_id,
    get_payment_provider_api_key_by_id_for_update,
    get_payment_provider_api_key_queryset_for_provider,
    get_payment_provider_api_key_queryset_for_account,
    get_active_payment_provider_api_keys,
    get_expired_payment_provider_api_keys,
    get_payment_provider_api_keys_with_rotation_failures,
)


class PaymentProviderApiKeyService:
    """
    Coordinates API-key creation, updates, and lifecycle transitions.

    API-key values are sensitive credentials. This service deliberately avoids
    logging, formatting, or returning credential values in diagnostic
    messages. Callers that need credential material must retrieve it through
    an appropriately protected application boundary.

    Read operations are delegated to selectors. Mutations are performed
    transactionally and lock the API-key row before applying state changes.
    This service does not contact external payment providers; callers are
    responsible for provider-side issuance, rotation, and revocation.
    """

    MODEL = PaymentProviderApiKey

    MUTABLE_FIELDS = {
        "provider",
        "provider_account",
        "name",
        "key_type",
        "environment",
        "api_key",
        "key_prefix",
        "scopes",
        "metadata",
    }

    METADATA_FIELDS = {
        "name",
        "key_type",
        "environment",
        "key_prefix",
        "scopes",
        "metadata",
    }

    @staticmethod
    def _validate_required_value(value, field_name):
        if value is None:
            raise ValidationError({field_name: "This field is required."})

        if isinstance(value, str) and not value.strip():
            raise ValidationError({field_name: "This field cannot be empty."})

    @staticmethod
    def _validate_api_key_id(api_key_id):
        if api_key_id is None:
            raise ValidationError({"api_key_id": "An API-key ID is required."})

    @classmethod
    def _get_api_key_for_update(cls, api_key_id):
        cls._validate_api_key_id(api_key_id)
        api_key = get_payment_provider_api_key_by_id_for_update(api_key_id)

        if api_key is None:
            raise ValidationError(
                {"api_key_id": "The requested payment provider API key does not exist."}
            )

        return api_key

    @classmethod
    def _validate_fields(cls, data, allowed_fields):
        if not isinstance(data, dict):
            raise ValidationError({"data": "Expected a dictionary of field values."})

        unsupported_fields = set(data) - allowed_fields
        if unsupported_fields:
            raise ValidationError(
                {
                    "fields": (
                        "Unsupported fields: "
                        + ", ".join(
                            sorted(str(field) for field in unsupported_fields)
                        )
                    )
                }
            )

    @staticmethod
    def _validate_scopes(scopes):
        if not isinstance(scopes, list):
            raise ValidationError(
                {"scopes": "API-key scopes must be provided as a list."}
            )

        if not all(
            isinstance(scope, str) and scope.strip()
            for scope in scopes
        ):
            raise ValidationError(
                {"scopes": "Each API-key scope must be a non-empty string."}
            )

    @staticmethod
    def _validate_metadata(metadata):
        if not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": "API-key metadata must be a dictionary."}
            )

    @staticmethod
    def _validate_expiration(issued_at, expires_at):
        if issued_at and expires_at and expires_at <= issued_at:
            raise ValidationError(
                {
                    "expires_at": (
                        "API-key expiration must be later than its issue time."
                    )
                }
            )

    @classmethod
    def _save_api_key(cls, api_key, update_fields=None):
        """
        Validate and persist an API key.

        The model also validates in save(). Calling full_clean() explicitly
        keeps validation visible at the service boundary and ensures invalid
        changes fail before persistence.
        """
        api_key.full_clean()

        if update_fields is None:
            api_key.save()
            return api_key

        fields = set(update_fields)
        fields.add("updated_at")
        api_key.save(update_fields=tuple(fields))
        return api_key

    @classmethod
    @transaction.atomic
    def create_payment_provider_api_key(
        cls,
        *,
        provider,
        api_key,
        provider_account=None,
        name="",
        key_type=PaymentProviderApiKey.KeyType.SECRET,
        environment=PaymentProviderApiKey.Environment.TEST,
        key_prefix="",
        scopes=None,
        status=PaymentProviderApiKey.Status.PENDING,
        is_active=False,
        issued_at=None,
        expires_at=None,
        metadata=None,
    ):
        """
        Create a provider API key.

        API keys are pending and inactive by default. Activation is a
        separate lifecycle operation so credential issuance and activation
        can be controlled independently.
        """
        cls._validate_required_value(provider, "provider")
        cls._validate_required_value(api_key, "api_key")

        if scopes is None:
            scopes = []

        if metadata is None:
            metadata = {}

        cls._validate_scopes(scopes)
        cls._validate_metadata(metadata)
        cls._validate_expiration(issued_at, expires_at)

        api_key_record = cls.MODEL(
            provider=provider,
            provider_account=provider_account,
            name=name,
            key_type=key_type,
            environment=environment,
            api_key=api_key,
            key_prefix=key_prefix,
            scopes=list(scopes),
            status=status,
            is_active=is_active,
            issued_at=issued_at,
            expires_at=expires_at,
            metadata=dict(metadata),
        )

        return cls._save_api_key(api_key_record)

    @classmethod
    @transaction.atomic
    def update_payment_provider_api_key(
        cls,
        api_key_id,
        *,
        data,
    ):
        """
        Update mutable API-key fields.

        Lifecycle fields such as status, is_active, revoked_at, and
        rotation_failure_count must be changed through dedicated operations.
        """
        cls._validate_fields(data, cls.MUTABLE_FIELDS)
        api_key = cls._get_api_key_for_update(api_key_id)

        if api_key.status == cls.MODEL.Status.REVOKED:
            raise ValidationError(
                {"status": "A revoked API key cannot be updated."}
            )

        changes = dict(data)

        if "api_key" in changes:
            cls._validate_required_value(changes["api_key"], "api_key")

        if "scopes" in changes:
            cls._validate_scopes(changes["scopes"])

        if "metadata" in changes:
            cls._validate_metadata(changes["metadata"])

        for field, value in changes.items():
            setattr(api_key, field, value)

        return cls._save_api_key(api_key, update_fields=changes.keys())

    @classmethod
    @transaction.atomic
    def update_payment_provider_api_key_metadata(
        cls,
        api_key_id,
        *,
        data,
    ):
        """
        Update non-secret descriptive API-key fields.

        This operation intentionally excludes the API-key value and
        lifecycle fields.
        """
        cls._validate_fields(data, cls.METADATA_FIELDS)
        api_key = cls._get_api_key_for_update(api_key_id)

        if api_key.status == cls.MODEL.Status.REVOKED:
            raise ValidationError(
                {"status": "A revoked API key cannot be updated."}
            )

        changes = dict(data)

        if "scopes" in changes:
            cls._validate_scopes(changes["scopes"])

        if "metadata" in changes:
            cls._validate_metadata(changes["metadata"])

        for field, value in changes.items():
            setattr(api_key, field, value)

        return cls._save_api_key(api_key, update_fields=changes.keys())

    @classmethod
    @transaction.atomic
    def activate_payment_provider_api_key(
        cls,
        api_key_id,
        *,
        issued_at=None,
        expires_at=None,
    ):
        """
        Activate an API key after its credentials have been issued and stored.
        """
        api_key = cls._get_api_key_for_update(api_key_id)

        if api_key.status == cls.MODEL.Status.REVOKED:
            raise ValidationError(
                {"status": "A revoked API key cannot be activated."}
            )

        if api_key.status == cls.MODEL.Status.INVALID:
            raise ValidationError(
                {"status": "An invalid API key cannot be activated."}
            )

        if not api_key.api_key:
            raise ValidationError(
                {"api_key": "An API-key value is required for activation."}
            )

        if api_key.revoked_at is not None:
            raise ValidationError(
                {
                    "revoked_at": (
                        "An API key with a revocation timestamp cannot be activated."
                    )
                }
            )

        activation_time = issued_at or api_key.issued_at or timezone.now()

        if expires_at is not None:
            api_key.expires_at = expires_at

        if (
            api_key.expires_at is not None
            and api_key.expires_at <= timezone.now()
        ):
            raise ValidationError(
                {"expires_at": "An expired API key cannot be activated."}
            )

        cls._validate_expiration(activation_time, api_key.expires_at)

        api_key.issued_at = activation_time
        api_key.status = cls.MODEL.Status.ACTIVE
        api_key.is_active = True

        return cls._save_api_key(
            api_key,
            update_fields={
                "issued_at",
                "expires_at",
                "status",
                "is_active",
            },
        )

    @classmethod
    @transaction.atomic
    def deactivate_payment_provider_api_key(cls, api_key_id):
        """
        Make an API key unavailable without marking it revoked.

        Deactivation preserves its lifecycle status and credential value,
        allowing an eligible key to be activated again later.
        """
        api_key = cls._get_api_key_for_update(api_key_id)

        if api_key.status == cls.MODEL.Status.REVOKED:
            raise ValidationError(
                {"status": "A revoked API key is already unavailable."}
            )

        if not api_key.is_active:
            return api_key

        api_key.is_active = False

        return cls._save_api_key(
            api_key,
            update_fields={"is_active"},
        )

    @classmethod
    @transaction.atomic
    def revoke_payment_provider_api_key(
        cls,
        api_key_id,
        *,
        revoked_at=None,
        clear_credentials=False,
    ):
        """
        Permanently revoke an API key within the local application.

        Credential values are retained by default for audit or operational
        purposes. Set clear_credentials=True when the application's security
        policy requires immediate local credential removal.

        This operation does not revoke the key with the external provider.
        """
        api_key = cls._get_api_key_for_update(api_key_id)

        if api_key.status == cls.MODEL.Status.REVOKED:
            if clear_credentials and api_key.api_key:
                api_key.api_key = ""
                return cls._save_api_key(
                    api_key,
                    update_fields={"api_key"},
                )
            return api_key

        api_key.status = cls.MODEL.Status.REVOKED
        api_key.is_active = False
        api_key.revoked_at = revoked_at or timezone.now()

        update_fields = {
            "status",
            "is_active",
            "revoked_at",
        }

        if clear_credentials:
            api_key.api_key = ""
            update_fields.add("api_key")

        return cls._save_api_key(
            api_key,
            update_fields=update_fields,
        )

    @classmethod
    @transaction.atomic
    def mark_payment_provider_api_key_invalid(
        cls,
        api_key_id,
        *,
        clear_credentials=False,
    ):
        """
        Mark an API key invalid and make it unavailable for authentication.
        """
        api_key = cls._get_api_key_for_update(api_key_id)

        if api_key.status == cls.MODEL.Status.REVOKED:
            raise ValidationError(
                {"status": "A revoked API key cannot be changed to INVALID."}
            )

        api_key.status = cls.MODEL.Status.INVALID
        api_key.is_active = False

        update_fields = {"status", "is_active"}

        if clear_credentials:
            api_key.api_key = ""
            update_fields.add("api_key")

        return cls._save_api_key(
            api_key,
            update_fields=update_fields,
        )

    @classmethod
    @transaction.atomic
    def mark_payment_provider_api_key_expired(
        cls,
        api_key_id,
        *,
        expired_at=None,
    ):
        """
        Mark an API key expired and deactivate it.

        The operation does not change expires_at. It records the lifecycle
        status after the key has reached its configured expiration time.
        """
        api_key = cls._get_api_key_for_update(api_key_id)
        current_time = expired_at or timezone.now()

        if api_key.status == cls.MODEL.Status.REVOKED:
            raise ValidationError(
                {"status": "A revoked API key cannot be marked EXPIRED."}
            )

        if api_key.expires_at is None:
            raise ValidationError(
                {
                    "expires_at": (
                        "An API key without an expiration time cannot be marked expired."
                    )
                }
            )

        if api_key.expires_at > current_time:
            raise ValidationError(
                {"expires_at": "The API key has not reached its expiration time."}
            )

        api_key.status = cls.MODEL.Status.EXPIRED
        api_key.is_active = False

        return cls._save_api_key(
            api_key,
            update_fields={"status", "is_active"},
        )

    @classmethod
    @transaction.atomic
    def replace_payment_provider_api_key_credentials(
        cls,
        api_key_id,
        *,
        api_key,
        key_prefix=None,
        scopes=None,
        issued_at=None,
        expires_at=None,
        activate=True,
    ):
        """
        Replace an API key after successful provider-side issuance or
        rotation.

        This method does not contact the external provider. The caller is
        responsible for obtaining and securely handling the replacement key.
        """
        cls._validate_required_value(api_key, "api_key")
        api_key_record = cls._get_api_key_for_update(api_key_id)

        if api_key_record.status == cls.MODEL.Status.REVOKED:
            raise ValidationError(
                {
                    "status": (
                        "A revoked API key cannot receive replacement credentials."
                    )
                }
            )

        if api_key_record.status == cls.MODEL.Status.INVALID:
            raise ValidationError(
                {
                    "status": (
                        "An invalid API key cannot receive replacement credentials."
                    )
                }
            )

        if scopes is not None:
            cls._validate_scopes(scopes)
            api_key_record.scopes = list(scopes)

        effective_issued_at = issued_at or timezone.now()
        effective_expires_at = (
            expires_at
            if expires_at is not None
            else api_key_record.expires_at
        )

        cls._validate_expiration(
            effective_issued_at,
            effective_expires_at,
        )

        if (
            activate
            and effective_expires_at is not None
            and effective_expires_at <= timezone.now()
        ):
            raise ValidationError(
                {
                    "expires_at": (
                        "Replacement API-key credentials must not already be expired."
                    )
                }
            )

        api_key_record.api_key = api_key

        if key_prefix is not None:
            api_key_record.key_prefix = key_prefix

        api_key_record.issued_at = effective_issued_at
        api_key_record.expires_at = effective_expires_at
        api_key_record.last_rotated_at = timezone.now()
        api_key_record.rotation_failure_count = 0

        if activate:
            api_key_record.status = cls.MODEL.Status.ACTIVE
            api_key_record.is_active = True
            api_key_record.revoked_at = None
        else:
            api_key_record.status = cls.MODEL.Status.PENDING
            api_key_record.is_active = False

        return cls._save_api_key(
            api_key_record,
            update_fields={
                "api_key",
                "key_prefix",
                "scopes",
                "issued_at",
                "expires_at",
                "last_rotated_at",
                "rotation_failure_count",
                "status",
                "is_active",
                "revoked_at",
            },
        )

    @classmethod
    @transaction.atomic
    def record_payment_provider_api_key_usage(
        cls,
        api_key_id,
        *,
        used_at=None,
    ):
        """
        Record successful use of an active, valid API key.
        """
        api_key = cls._get_api_key_for_update(api_key_id)
        current_time = used_at or timezone.now()

        if not api_key.is_valid:
            raise ValidationError(
                {
                    "api_key_id": (
                        "Only a valid active API key can be recorded as used."
                    )
                }
            )

        api_key.last_used_at = current_time

        return cls._save_api_key(
            api_key,
            update_fields={"last_used_at"},
        )

    @classmethod
    @transaction.atomic
    def record_payment_provider_api_key_rotation_success(
        cls,
        api_key_id,
        *,
        api_key,
        key_prefix=None,
        scopes=None,
        issued_at=None,
        expires_at=None,
    ):
        """
        Record a successful rotation and reset the consecutive failure count.
        """
        return cls.replace_payment_provider_api_key_credentials(
            api_key_id,
            api_key=api_key,
            key_prefix=key_prefix,
            scopes=scopes,
            issued_at=issued_at or timezone.now(),
            expires_at=expires_at,
            activate=True,
        )

    @classmethod
    @transaction.atomic
    def record_payment_provider_api_key_rotation_failure(
        cls,
        api_key_id,
        *,
        deactivate=False,
        maximum_failures=None,
    ):
        """
        Record a failed rotation attempt without storing provider error
        details.

        When maximum_failures is supplied, the API key is deactivated once
        its consecutive failure count reaches that threshold.
        """
        api_key = cls._get_api_key_for_update(api_key_id)

        if api_key.status == cls.MODEL.Status.REVOKED:
            raise ValidationError(
                {
                    "status": (
                        "A revoked API key cannot receive rotation failure updates."
                    )
                }
            )

        if (
            maximum_failures is not None
            and (
                not isinstance(maximum_failures, int)
                or isinstance(maximum_failures, bool)
                or maximum_failures < 1
            )
        ):
            raise ValidationError(
                {
                    "maximum_failures": (
                        "Maximum failures must be a positive integer."
                    )
                }
            )

        api_key.rotation_failure_count += 1

        update_fields = {"rotation_failure_count"}

        if deactivate or (
            maximum_failures is not None
            and api_key.rotation_failure_count >= maximum_failures
        ):
            api_key.is_active = False
            update_fields.add("is_active")

        return cls._save_api_key(
            api_key,
            update_fields=update_fields,
        )

    @classmethod
    @transaction.atomic
    def reset_payment_provider_api_key_rotation_failures(cls, api_key_id):
        api_key = cls._get_api_key_for_update(api_key_id)

        if api_key.rotation_failure_count == 0:
            return api_key

        api_key.rotation_failure_count = 0

        return cls._save_api_key(
            api_key,
            update_fields={"rotation_failure_count"},
        )

    @classmethod
    @transaction.atomic
    def update_payment_provider_api_key_expiration(
        cls,
        api_key_id,
        *,
        expires_at,
    ):
        """
        Change an API key's expiration while preserving model invariants.
        """
        api_key = cls._get_api_key_for_update(api_key_id)

        cls._validate_expiration(api_key.issued_at, expires_at)

        if (
            api_key.is_active
            and expires_at is not None
            and expires_at <= timezone.now()
        ):
            raise ValidationError(
                {
                    "expires_at": (
                        "An active API key cannot have an expired expiration time."
                    )
                }
            )

        api_key.expires_at = expires_at

        return cls._save_api_key(
            api_key,
            update_fields={"expires_at"},
        )

    @classmethod
    @transaction.atomic
    def delete_payment_provider_api_key(cls, api_key_id):
        """
        Delete a locally stored API-key record.

        This operation does not revoke credentials with the external
        provider. Provider-side revocation must be completed separately
        before deletion when required by the integration's security policy.
        """
        api_key = cls._get_api_key_for_update(api_key_id)
        api_key.delete()
        return True

    @classmethod
    def get_payment_provider_api_key(cls, api_key_id):
        return get_payment_provider_api_key_by_id(api_key_id)

    @classmethod
    def get_payment_provider_api_keys_for_provider(
        cls,
        provider,
        *,
        for_update=False,
    ):
        return get_payment_provider_api_key_queryset_for_provider(
            provider,
            for_update=for_update,
        )

    @classmethod
    def get_payment_provider_api_keys_for_account(
        cls,
        provider_account,
        *,
        for_update=False,
    ):
        return get_payment_provider_api_key_queryset_for_account(
            provider_account,
            for_update=for_update,
        )

    @classmethod
    def get_active_payment_provider_api_keys(
        cls,
        *,
        provider=None,
        provider_account=None,
        environment=None,
        as_of=None,
        ordering=None,
        with_relations=True,
    ):
        return get_active_payment_provider_api_keys(
            provider=provider,
            provider_account=provider_account,
            environment=environment,
            as_of=as_of,
            ordering=ordering,
            with_relations=with_relations,
        )

    @classmethod
    def get_expired_payment_provider_api_keys(
        cls,
        *,
        provider=None,
        provider_account=None,
        environment=None,
        as_of=None,
        ordering=None,
        with_relations=True,
    ):
        return get_expired_payment_provider_api_keys(
            provider=provider,
            provider_account=provider_account,
            environment=environment,
            as_of=as_of,
            ordering=ordering,
            with_relations=with_relations,
        )

    @classmethod
    def get_payment_provider_api_keys_with_rotation_failures(
        cls,
        *,
        minimum_failures=1,
        provider=None,
        environment=None,
        ordering=None,
        with_relations=True,
    ):
        return get_payment_provider_api_keys_with_rotation_failures(
            minimum_failures=minimum_failures,
            provider=provider,
            environment=environment,
            ordering=ordering,
            with_relations=with_relations,
        )