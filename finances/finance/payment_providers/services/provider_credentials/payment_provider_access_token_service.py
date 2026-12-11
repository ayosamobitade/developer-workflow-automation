from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_credentials.payment_provider_access_token import (
    PaymentProviderAccessToken,
)
from core.finance.payment_providers.selectors.provider_credentials.payment_provider_access_token_selector import (
    get_payment_provider_access_token_by_id,
    get_payment_provider_access_token_by_id_for_update,
    get_payment_provider_access_token_queryset_for_provider,
    get_payment_provider_access_token_queryset_for_account,
    get_active_payment_provider_access_tokens,
    get_expired_payment_provider_access_tokens,
    get_payment_provider_access_tokens_due_for_refresh,
    get_payment_provider_access_tokens_with_refresh_failures,
)


class PaymentProviderAccessTokenService:
    """
    Coordinates access-token creation, updates, and lifecycle transitions.

    Credential values are sensitive. This service deliberately avoids logging,
    formatting, or returning credential values in diagnostic messages.
    Callers that need credential material must retrieve it through an
    appropriately protected application boundary.

    Read operations are delegated to the selector. Mutations are performed
    transactionally and lock the token row before applying state changes.
    """

    MODEL = PaymentProviderAccessToken

    MUTABLE_FIELDS = {
        "provider",
        "provider_account",
        "name",
        "token_type",
        "environment",
        "access_token",
        "refresh_token",
        "token_prefix",
        "scopes",
        "metadata",
    }

    METADATA_FIELDS = {
        "name",
        "token_type",
        "environment",
        "token_prefix",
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
    def _validate_token_id(token_id):
        if token_id is None:
            raise ValidationError({"token_id": "A token ID is required."})

    @classmethod
    def _get_token_for_update(cls, token_id):
        cls._validate_token_id(token_id)
        token = get_payment_provider_access_token_by_id_for_update(token_id)

        if token is None:
            raise ValidationError(
                {"token_id": "The requested payment provider access token does not exist."}
            )

        return token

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
                        + ", ".join(sorted(str(field) for field in unsupported_fields))
                    )
                }
            )

    @staticmethod
    def _validate_scopes(scopes):
        if not isinstance(scopes, list):
            raise ValidationError(
                {"scopes": "Token scopes must be provided as a list."}
            )

        if not all(
            isinstance(scope, str) and scope.strip()
            for scope in scopes
        ):
            raise ValidationError(
                {"scopes": "Each token scope must be a non-empty string."}
            )

    @staticmethod
    def _validate_metadata(metadata):
        if not isinstance(metadata, dict):
            raise ValidationError(
                {"metadata": "Token metadata must be a dictionary."}
            )

    @classmethod
    def _validate_expiration(cls, issued_at, expires_at):
        if issued_at and expires_at and expires_at <= issued_at:
            raise ValidationError(
                {"expires_at": "Token expiration must be later than its issue time."}
            )

    @classmethod
    def _save_token(cls, token, update_fields=None):
        """
        Validate and persist a token.

        The model also validates in save(). Calling full_clean() explicitly
        keeps validation visible at the service boundary and ensures that
        invalid changes fail before persistence.
        """
        token.full_clean()

        if update_fields is None:
            token.save()
            return token

        fields = set(update_fields)
        fields.add("updated_at")
        token.save(update_fields=tuple(fields))
        return token

    @classmethod
    @transaction.atomic
    def create_payment_provider_access_token(
        cls,
        *,
        provider,
        access_token,
        provider_account=None,
        name="",
        token_type=PaymentProviderAccessToken.TokenType.BEARER,
        environment=PaymentProviderAccessToken.Environment.TEST,
        refresh_token="",
        token_prefix="",
        scopes=None,
        status=PaymentProviderAccessToken.Status.PENDING,
        is_active=False,
        issued_at=None,
        expires_at=None,
        metadata=None,
    ):
        """
        Create a provider access token.

        Tokens are pending and inactive by default. Activating a token is a
        separate lifecycle operation so that credential issuance and
        activation can be controlled independently.
        """
        cls._validate_required_value(provider, "provider")
        cls._validate_required_value(access_token, "access_token")

        if scopes is None:
            scopes = []

        if metadata is None:
            metadata = {}

        cls._validate_scopes(scopes)
        cls._validate_metadata(metadata)
        cls._validate_expiration(issued_at, expires_at)

        token = cls.MODEL(
            provider=provider,
            provider_account=provider_account,
            name=name,
            token_type=token_type,
            environment=environment,
            access_token=access_token,
            refresh_token=refresh_token,
            token_prefix=token_prefix,
            scopes=list(scopes),
            status=status,
            is_active=is_active,
            issued_at=issued_at,
            expires_at=expires_at,
            metadata=dict(metadata),
        )

        return cls._save_token(token)

    @classmethod
    @transaction.atomic
    def update_payment_provider_access_token(
        cls,
        token_id,
        *,
        data,
    ):
        """
        Update mutable token fields.

        Lifecycle fields such as status, is_active, revoked_at, and
        refresh_failure_count must be changed through dedicated operations.
        """
        cls._validate_fields(data, cls.MUTABLE_FIELDS)
        token = cls._get_token_for_update(token_id)

        if token.status == cls.MODEL.Status.REVOKED:
            raise ValidationError(
                {"status": "A revoked token cannot be updated."}
            )

        changes = dict(data)

        if "scopes" in changes:
            cls._validate_scopes(changes["scopes"])

        if "metadata" in changes:
            cls._validate_metadata(changes["metadata"])

        for field, value in changes.items():
            setattr(token, field, value)

        return cls._save_token(token, update_fields=changes.keys())

    @classmethod
    @transaction.atomic
    def update_payment_provider_access_token_metadata(
        cls,
        token_id,
        *,
        data,
    ):
        """
        Update non-secret descriptive token fields.

        This operation intentionally excludes credential values and lifecycle
        fields.
        """
        cls._validate_fields(data, cls.METADATA_FIELDS)
        token = cls._get_token_for_update(token_id)

        if token.status == cls.MODEL.Status.REVOKED:
            raise ValidationError(
                {"status": "A revoked token cannot be updated."}
            )

        changes = dict(data)

        if "scopes" in changes:
            cls._validate_scopes(changes["scopes"])

        if "metadata" in changes:
            cls._validate_metadata(changes["metadata"])

        for field, value in changes.items():
            setattr(token, field, value)

        return cls._save_token(token, update_fields=changes.keys())

    @classmethod
    @transaction.atomic
    def activate_payment_provider_access_token(
        cls,
        token_id,
        *,
        issued_at=None,
        expires_at=None,
    ):
        """
        Activate a token after its credentials have been issued and stored.
        """
        token = cls._get_token_for_update(token_id)

        if token.status == cls.MODEL.Status.REVOKED:
            raise ValidationError(
                {"status": "A revoked token cannot be activated."}
            )

        if token.status == cls.MODEL.Status.INVALID:
            raise ValidationError(
                {"status": "An invalid token cannot be activated."}
            )

        if not token.access_token:
            raise ValidationError(
                {"access_token": "An access token value is required for activation."}
            )

        if token.revoked_at is not None:
            raise ValidationError(
                {"revoked_at": "A token with a revocation timestamp cannot be activated."}
            )

        activation_time = issued_at or token.issued_at or timezone.now()

        if expires_at is not None:
            token.expires_at = expires_at

        if token.expires_at is not None and token.expires_at <= timezone.now():
            raise ValidationError(
                {"expires_at": "An expired token cannot be activated."}
            )

        cls._validate_expiration(activation_time, token.expires_at)

        token.issued_at = activation_time
        token.status = cls.MODEL.Status.ACTIVE
        token.is_active = True

        return cls._save_token(
            token,
            update_fields={
                "issued_at",
                "expires_at",
                "status",
                "is_active",
            },
        )

    @classmethod
    @transaction.atomic
    def deactivate_payment_provider_access_token(cls, token_id):
        """
        Make a token unavailable without marking it revoked.

        Deactivation preserves its lifecycle status and credentials, allowing
        an eligible token to be activated again later.
        """
        token = cls._get_token_for_update(token_id)

        if token.status == cls.MODEL.Status.REVOKED:
            raise ValidationError(
                {"status": "A revoked token is already unavailable."}
            )

        if not token.is_active:
            return token

        token.is_active = False

        return cls._save_token(token, update_fields={"is_active"})

    @classmethod
    @transaction.atomic
    def revoke_payment_provider_access_token(
        cls,
        token_id,
        *,
        revoked_at=None,
        clear_credentials=False,
    ):
        """
        Permanently revoke a token within the local application.

        Credential values are retained by default for audit or operational
        purposes. Set clear_credentials=True when the application's security
        policy requires immediate local credential removal.
        """
        token = cls._get_token_for_update(token_id)

        if token.status == cls.MODEL.Status.REVOKED:
            if clear_credentials and (token.access_token or token.refresh_token):
                token.access_token = ""
                token.refresh_token = ""
                return cls._save_token(
                    token,
                    update_fields={"access_token", "refresh_token"},
                )
            return token

        token.status = cls.MODEL.Status.REVOKED
        token.is_active = False
        token.revoked_at = revoked_at or timezone.now()

        update_fields = {
            "status",
            "is_active",
            "revoked_at",
        }

        if clear_credentials:
            token.access_token = ""
            token.refresh_token = ""
            update_fields.update({"access_token", "refresh_token"})

        return cls._save_token(token, update_fields=update_fields)

    @classmethod
    @transaction.atomic
    def mark_payment_provider_access_token_invalid(
        cls,
        token_id,
        *,
        clear_credentials=False,
    ):
        """
        Mark a token invalid and make it unavailable for authentication.
        """
        token = cls._get_token_for_update(token_id)

        if token.status == cls.MODEL.Status.REVOKED:
            raise ValidationError(
                {"status": "A revoked token cannot be changed to INVALID."}
            )

        token.status = cls.MODEL.Status.INVALID
        token.is_active = False

        update_fields = {"status", "is_active"}

        if clear_credentials:
            token.access_token = ""
            token.refresh_token = ""
            update_fields.update({"access_token", "refresh_token"})

        return cls._save_token(token, update_fields=update_fields)

    @classmethod
    @transaction.atomic
    def mark_payment_provider_access_token_expired(
        cls,
        token_id,
        *,
        expired_at=None,
    ):
        """
        Mark a token expired and deactivate it.

        The operation does not change expires_at. It records the lifecycle
        status after the token has reached its configured expiration time.
        """
        token = cls._get_token_for_update(token_id)
        current_time = expired_at or timezone.now()

        if token.status == cls.MODEL.Status.REVOKED:
            raise ValidationError(
                {"status": "A revoked token cannot be marked EXPIRED."}
            )

        if token.expires_at is None:
            raise ValidationError(
                {"expires_at": "A token without an expiration time cannot be marked expired."}
            )

        if token.expires_at > current_time:
            raise ValidationError(
                {"expires_at": "The token has not reached its expiration time."}
            )

        token.status = cls.MODEL.Status.EXPIRED
        token.is_active = False

        return cls._save_token(
            token,
            update_fields={"status", "is_active"},
        )

    @classmethod
    @transaction.atomic
    def replace_payment_provider_access_token_credentials(
        cls,
        token_id,
        *,
        access_token,
        refresh_token=None,
        token_prefix=None,
        scopes=None,
        issued_at=None,
        expires_at=None,
        activate=True,
    ):
        """
        Replace credentials after a successful provider-side issuance or
        refresh operation.

        This method does not contact the external provider. The caller is
        responsible for obtaining and securely handling the new credentials.
        """
        cls._validate_required_value(access_token, "access_token")
        token = cls._get_token_for_update(token_id)

        if token.status == cls.MODEL.Status.REVOKED:
            raise ValidationError(
                {"status": "A revoked token cannot receive replacement credentials."}
            )

        if token.status == cls.MODEL.Status.INVALID:
            raise ValidationError(
                {"status": "An invalid token cannot receive replacement credentials."}
            )

        if scopes is not None:
            cls._validate_scopes(scopes)
            token.scopes = list(scopes)

        effective_issued_at = issued_at or timezone.now()
        effective_expires_at = (
            expires_at if expires_at is not None else token.expires_at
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
                {"expires_at": "Replacement credentials must not already be expired."}
            )

        token.access_token = access_token

        if refresh_token is not None:
            token.refresh_token = refresh_token

        if token_prefix is not None:
            token.token_prefix = token_prefix

        token.issued_at = effective_issued_at
        token.expires_at = effective_expires_at
        token.last_refreshed_at = timezone.now()
        token.refresh_failure_count = 0

        if activate:
            token.status = cls.MODEL.Status.ACTIVE
            token.is_active = True
            token.revoked_at = None
        else:
            token.status = cls.MODEL.Status.PENDING
            token.is_active = False

        return cls._save_token(
            token,
            update_fields={
                "access_token",
                "refresh_token",
                "token_prefix",
                "scopes",
                "issued_at",
                "expires_at",
                "last_refreshed_at",
                "refresh_failure_count",
                "status",
                "is_active",
                "revoked_at",
            },
        )

    @classmethod
    @transaction.atomic
    def record_payment_provider_access_token_usage(
        cls,
        token_id,
        *,
        used_at=None,
    ):
        """
        Record successful use of an active, valid token.
        """
        token = cls._get_token_for_update(token_id)
        current_time = used_at or timezone.now()

        if not token.is_valid:
            raise ValidationError(
                {"token_id": "Only a valid active token can be recorded as used."}
            )

        token.last_used_at = current_time

        return cls._save_token(
            token,
            update_fields={"last_used_at"},
        )

    @classmethod
    @transaction.atomic
    def record_payment_provider_access_token_refresh_success(
        cls,
        token_id,
        *,
        access_token,
        refresh_token=None,
        token_prefix=None,
        scopes=None,
        issued_at=None,
        expires_at=None,
    ):
        """
        Record a successful refresh and reset the consecutive failure count.
        """
        return cls.replace_payment_provider_access_token_credentials(
            token_id,
            access_token=access_token,
            refresh_token=refresh_token,
            token_prefix=token_prefix,
            scopes=scopes,
            issued_at=issued_at or timezone.now(),
            expires_at=expires_at,
            activate=True,
        )

    @classmethod
    @transaction.atomic
    def record_payment_provider_access_token_refresh_failure(
        cls,
        token_id,
        *,
        deactivate=False,
        maximum_failures=None,
    ):
        """
        Record a failed refresh attempt without storing provider error details.

        When maximum_failures is supplied, the token is deactivated once its
        consecutive failure count reaches that threshold.
        """
        token = cls._get_token_for_update(token_id)

        if token.status == cls.MODEL.Status.REVOKED:
            raise ValidationError(
                {"status": "A revoked token cannot receive refresh failure updates."}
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
                {"maximum_failures": "Maximum failures must be a positive integer."}
            )

        token.refresh_failure_count += 1

        update_fields = {"refresh_failure_count"}

        if deactivate or (
            maximum_failures is not None
            and token.refresh_failure_count >= maximum_failures
        ):
            token.is_active = False
            update_fields.add("is_active")

        return cls._save_token(token, update_fields=update_fields)

    @classmethod
    @transaction.atomic
    def reset_payment_provider_access_token_refresh_failures(cls, token_id):
        token = cls._get_token_for_update(token_id)

        if token.refresh_failure_count == 0:
            return token

        token.refresh_failure_count = 0

        return cls._save_token(
            token,
            update_fields={"refresh_failure_count"},
        )

    @classmethod
    @transaction.atomic
    def update_payment_provider_access_token_expiration(
        cls,
        token_id,
        *,
        expires_at,
    ):
        """
        Change a token's expiration while preserving model invariants.
        """
        token = cls._get_token_for_update(token_id)

        cls._validate_expiration(token.issued_at, expires_at)

        if (
            token.is_active
            and expires_at is not None
            and expires_at <= timezone.now()
        ):
            raise ValidationError(
                {"expires_at": "An active token cannot have an expired expiration time."}
            )

        token.expires_at = expires_at

        return cls._save_token(
            token,
            update_fields={"expires_at"},
        )

    @classmethod
    @transaction.atomic
    def delete_payment_provider_access_token(cls, token_id):
        """
        Delete a locally stored token record.

        This operation does not revoke credentials with the external provider.
        Provider-side revocation must be completed separately before deletion
        when required by the integration's security policy.
        """
        token = cls._get_token_for_update(token_id)
        token.delete()
        return True

    @classmethod
    def get_payment_provider_access_token(cls, token_id):
        return get_payment_provider_access_token_by_id(token_id)

    @classmethod
    def get_payment_provider_access_tokens_for_provider(
        cls,
        provider,
        *,
        for_update=False,
    ):
        return get_payment_provider_access_token_queryset_for_provider(
            provider,
            for_update=for_update,
        )

    @classmethod
    def get_payment_provider_access_tokens_for_account(
        cls,
        provider_account,
        *,
        for_update=False,
    ):
        return get_payment_provider_access_token_queryset_for_account(
            provider_account,
            for_update=for_update,
        )

    @classmethod
    def get_active_payment_provider_access_tokens(
        cls,
        *,
        provider=None,
        provider_account=None,
        environment=None,
        ordering=None,
    ):
        return get_active_payment_provider_access_tokens(
            provider=provider,
            provider_account=provider_account,
            environment=environment,
            ordering=ordering,
        )

    @classmethod
    def get_expired_payment_provider_access_tokens(
        cls,
        *,
        provider=None,
        provider_account=None,
        environment=None,
        as_of=None,
        ordering=None,
    ):
        return get_expired_payment_provider_access_tokens(
            provider=provider,
            provider_account=provider_account,
            environment=environment,
            as_of=as_of,
            ordering=ordering,
        )

    @classmethod
    def get_payment_provider_access_tokens_due_for_refresh(
        cls,
        *,
        refresh_before=None,
        provider=None,
        environment=None,
        ordering=None,
    ):
        return get_payment_provider_access_tokens_due_for_refresh(
            refresh_before=refresh_before,
            provider=provider,
            environment=environment,
            ordering=ordering,
        )

    @classmethod
    def get_payment_provider_access_tokens_with_refresh_failures(
        cls,
        *,
        minimum_failures=1,
        provider=None,
        environment=None,
        ordering=None,
    ):
        return get_payment_provider_access_tokens_with_refresh_failures(
            minimum_failures=minimum_failures,
            provider=provider,
            environment=environment,
            ordering=ordering,
        )