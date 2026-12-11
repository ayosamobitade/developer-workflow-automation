from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.utils import timezone

from core.finance.payment_providers.models.provider_credentials.payment_provider_api_key import (
    PaymentProviderApiKey,
)
from core.finance.payment_providers.tests.factories.payment_provider_api_key_factory import (
    PaymentProviderApiKeyFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderApiKeyFactory:
    def test_factory_creates_valid_api_key(self):
        api_key = PaymentProviderApiKeyFactory()

        assert isinstance(api_key, PaymentProviderApiKey)
        assert api_key.pk is not None
        assert api_key.provider_id is not None
        assert api_key.api_key
        assert api_key.status == PaymentProviderApiKey.Status.PENDING
        assert api_key.is_active is False

    def test_factory_create_persists_api_key(self):
        api_key = PaymentProviderApiKeyFactory.create()

        assert PaymentProviderApiKey.objects.filter(pk=api_key.pk).exists()

    def test_factory_supports_active_api_key(self):
        api_key = PaymentProviderApiKeyFactory(active=True)

        assert api_key.status == PaymentProviderApiKey.Status.ACTIVE
        assert api_key.is_active is True
        assert api_key.is_valid is True

    def test_factory_supports_revoked_api_key(self):
        api_key = PaymentProviderApiKeyFactory(revoked=True)

        assert api_key.status == PaymentProviderApiKey.Status.REVOKED
        assert api_key.is_active is False
        assert api_key.revoked_at is not None

    def test_factory_supports_expired_api_key(self):
        api_key = PaymentProviderApiKeyFactory(expired=True)

        assert api_key.status == PaymentProviderApiKey.Status.EXPIRED
        assert api_key.is_active is False
        assert api_key.is_expired is True


class TestPaymentProviderApiKeyCreation:
    def test_creates_api_key_with_expected_defaults(self):
        api_key = PaymentProviderApiKeyFactory()

        assert api_key.key_type == PaymentProviderApiKey.KeyType.SECRET
        assert api_key.environment == PaymentProviderApiKey.Environment.TEST
        assert api_key.status == PaymentProviderApiKey.Status.PENDING
        assert api_key.is_active is False
        assert api_key.provider_account is None
        assert api_key.scopes == ["payments:read", "payments:write"]
        assert api_key.rotation_failure_count == 0
        assert isinstance(api_key.metadata, dict)

    def test_generates_uuid_primary_key(self):
        api_key = PaymentProviderApiKeyFactory()

        assert api_key.pk is not None
        assert api_key.pk.version == 4

    def test_sets_created_and_updated_timestamps(self):
        api_key = PaymentProviderApiKeyFactory()

        assert api_key.created_at is not None
        assert api_key.updated_at is not None

    def test_allows_each_key_type(self):
        for key_type, _label in PaymentProviderApiKey.KeyType.choices:
            api_key = PaymentProviderApiKeyFactory(
                key_type=key_type,
                name=f"Key type {key_type}",
            )
            api_key.full_clean()
            assert api_key.key_type == key_type

    def test_allows_each_environment(self):
        for environment, _label in PaymentProviderApiKey.Environment.choices:
            api_key = PaymentProviderApiKeyFactory(
                environment=environment,
                name=f"Environment {environment}",
            )
            api_key.full_clean()
            assert api_key.environment == environment

    def test_allows_each_non_revoked_status_when_inactive(self):
        statuses = (
            PaymentProviderApiKey.Status.ACTIVE,
            PaymentProviderApiKey.Status.EXPIRED,
            PaymentProviderApiKey.Status.INVALID,
            PaymentProviderApiKey.Status.PENDING,
        )

        for status in statuses:
            api_key = PaymentProviderApiKeyFactory(
                status=status,
                is_active=False,
                name=f"Status {status}",
            )
            api_key.full_clean()
            assert api_key.status == status

    def test_allows_empty_optional_name_and_prefix(self):
        api_key = PaymentProviderApiKeyFactory(name="", key_prefix="")

        api_key.full_clean()

        assert api_key.name == ""
        assert api_key.key_prefix == ""

    def test_allows_null_expiration_and_issue_dates(self):
        api_key = PaymentProviderApiKeyFactory(
            issued_at=None,
            expires_at=None,
        )

        api_key.full_clean()

        assert api_key.issued_at is None
        assert api_key.expires_at is None


class TestPaymentProviderApiKeyValidation:
    def test_strips_name_and_key_prefix(self):
        api_key = PaymentProviderApiKeyFactory.build(
            name="  Production key  ",
            key_prefix="  live_prefix  ",
        )

        api_key.full_clean()

        assert api_key.name == "Production key"
        assert api_key.key_prefix == "live_prefix"

    def test_rejects_non_list_scopes(self):
        api_key = PaymentProviderApiKeyFactory.build(scopes="payments:read")

        with pytest.raises(ValidationError) as exc_info:
            api_key.full_clean()

        assert "scopes" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "scopes",
        [
            [""],
            ["payments:read", ""],
            ["payments:read", None],
            ["payments:read", 123],
            [None],
        ],
    )
    def test_rejects_invalid_scope_entries(self, scopes):
        api_key = PaymentProviderApiKeyFactory.build(scopes=scopes)

        with pytest.raises(ValidationError) as exc_info:
            api_key.full_clean()

        assert "scopes" in exc_info.value.message_dict

    def test_accepts_empty_scope_list(self):
        api_key = PaymentProviderApiKeyFactory.build(scopes=[])

        api_key.full_clean()

        assert api_key.scopes == []

    def test_rejects_non_dictionary_metadata(self):
        api_key = PaymentProviderApiKeyFactory.build(metadata=["invalid"])

        with pytest.raises(ValidationError) as exc_info:
            api_key.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_accepts_empty_metadata_dictionary(self):
        api_key = PaymentProviderApiKeyFactory.build(metadata={})

        api_key.full_clean()

        assert api_key.metadata == {}

    def test_rejects_expiration_before_issue_time(self):
        issued_at = timezone.now()
        api_key = PaymentProviderApiKeyFactory.build(
            issued_at=issued_at,
            expires_at=issued_at - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            api_key.full_clean()

        assert "expires_at" in exc_info.value.message_dict

    def test_rejects_expiration_equal_to_issue_time(self):
        issued_at = timezone.now()
        api_key = PaymentProviderApiKeyFactory.build(
            issued_at=issued_at,
            expires_at=issued_at,
        )

        with pytest.raises(ValidationError) as exc_info:
            api_key.full_clean()

        assert "expires_at" in exc_info.value.message_dict

    def test_accepts_expiration_after_issue_time(self):
        issued_at = timezone.now()
        expires_at = issued_at + timedelta(days=1)
        api_key = PaymentProviderApiKeyFactory.build(
            issued_at=issued_at,
            expires_at=expires_at,
        )

        api_key.full_clean()

        assert api_key.expires_at > api_key.issued_at

    def test_rejects_active_key_with_non_active_status(self):
        api_key = PaymentProviderApiKeyFactory.build(
            status=PaymentProviderApiKey.Status.PENDING,
            is_active=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            api_key.full_clean()

        assert "status" in exc_info.value.message_dict

    def test_rejects_active_key_without_key_value(self):
        api_key = PaymentProviderApiKeyFactory.build(
            status=PaymentProviderApiKey.Status.ACTIVE,
            is_active=True,
            api_key="",
        )

        with pytest.raises(ValidationError) as exc_info:
            api_key.full_clean()

        assert "api_key" in exc_info.value.message_dict

    def test_rejects_active_key_with_revocation_timestamp(self):
        api_key = PaymentProviderApiKeyFactory.build(
            status=PaymentProviderApiKey.Status.ACTIVE,
            is_active=True,
            revoked_at=timezone.now(),
        )

        with pytest.raises(ValidationError) as exc_info:
            api_key.full_clean()

        assert "revoked_at" in exc_info.value.message_dict

    def test_rejects_active_key_that_has_expired(self):
        api_key = PaymentProviderApiKeyFactory.build(
            status=PaymentProviderApiKey.Status.ACTIVE,
            is_active=True,
            expires_at=timezone.now() - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            api_key.full_clean()

        assert "expires_at" in exc_info.value.message_dict

    def test_rejects_revoked_status_without_revocation_timestamp(self):
        api_key = PaymentProviderApiKeyFactory.build(
            status=PaymentProviderApiKey.Status.REVOKED,
            is_active=False,
            revoked_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            api_key.full_clean()

        assert "revoked_at" in exc_info.value.message_dict

    def test_rejects_revocation_timestamp_for_non_revoked_status(self):
        api_key = PaymentProviderApiKeyFactory.build(
            status=PaymentProviderApiKey.Status.ACTIVE,
            is_active=False,
            revoked_at=timezone.now(),
        )

        with pytest.raises(ValidationError) as exc_info:
            api_key.full_clean()

        assert "status" in exc_info.value.message_dict

    def test_accepts_revoked_key_with_timestamp(self):
        revoked_at = timezone.now()
        api_key = PaymentProviderApiKeyFactory.build(
            status=PaymentProviderApiKey.Status.REVOKED,
            is_active=False,
            revoked_at=revoked_at,
        )

        api_key.full_clean()

        assert api_key.revoked_at == revoked_at

    def test_rejects_negative_rotation_failure_count(self):
        api_key = PaymentProviderApiKeyFactory.build(
            rotation_failure_count=-1,
        )

        with pytest.raises(ValidationError):
            api_key.full_clean()

    def test_rejects_name_longer_than_maximum_length(self):
        api_key = PaymentProviderApiKeyFactory.build(name="x" * 151)

        with pytest.raises(ValidationError) as exc_info:
            api_key.full_clean()

        assert "name" in exc_info.value.message_dict

    def test_rejects_key_prefix_longer_than_maximum_length(self):
        api_key = PaymentProviderApiKeyFactory.build(key_prefix="x" * 31)

        with pytest.raises(ValidationError) as exc_info:
            api_key.full_clean()

        assert "key_prefix" in exc_info.value.message_dict


class TestPaymentProviderApiKeyProperties:
    def test_is_expired_is_false_without_expiration(self):
        api_key = PaymentProviderApiKeyFactory.build(expires_at=None)

        assert api_key.is_expired is False

    def test_is_expired_is_false_before_expiration(self):
        api_key = PaymentProviderApiKeyFactory.build(
            expires_at=timezone.now() + timedelta(days=1),
        )

        assert api_key.is_expired is False

    def test_is_expired_is_true_after_expiration(self):
        api_key = PaymentProviderApiKeyFactory.build(
            expires_at=timezone.now() - timedelta(seconds=1),
        )

        assert api_key.is_expired is True

    def test_is_expired_is_true_at_expiration_boundary(self):
        expiration = timezone.now() - timedelta(microseconds=1)
        api_key = PaymentProviderApiKeyFactory.build(expires_at=expiration)

        assert api_key.is_expired is True

    def test_is_valid_for_active_unexpired_key(self):
        api_key = PaymentProviderApiKeyFactory(active=True)

        assert api_key.is_valid is True

    def test_is_not_valid_when_inactive(self):
        api_key = PaymentProviderApiKeyFactory.build(
            status=PaymentProviderApiKey.Status.ACTIVE,
            is_active=False,
        )

        assert api_key.is_valid is False

    def test_is_not_valid_when_status_is_not_active(self):
        api_key = PaymentProviderApiKeyFactory.build(
            status=PaymentProviderApiKey.Status.PENDING,
            is_active=True,
        )

        assert api_key.is_valid is False

    def test_is_not_valid_when_expired(self):
        api_key = PaymentProviderApiKeyFactory.build(
            status=PaymentProviderApiKey.Status.ACTIVE,
            is_active=True,
            expires_at=timezone.now() - timedelta(seconds=1),
        )

        assert api_key.is_valid is False

    def test_is_not_valid_when_revoked(self):
        api_key = PaymentProviderApiKeyFactory.build(
            status=PaymentProviderApiKey.Status.REVOKED,
            is_active=False,
            revoked_at=timezone.now(),
        )

        assert api_key.is_valid is False

    def test_string_representation_uses_name(self):
        api_key = PaymentProviderApiKeyFactory.build(name="Primary key")

        assert str(api_key) == f"{api_key.provider} - Primary key API key"

    def test_string_representation_uses_environment_when_name_is_empty(self):
        api_key = PaymentProviderApiKeyFactory.build(
            name="",
            environment=PaymentProviderApiKey.Environment.LIVE,
        )

        assert str(api_key) == (
            f"{api_key.provider} - "
            f"{api_key.get_environment_display()} API key"
        )


class TestPaymentProviderApiKeyPersistence:
    def test_save_persists_valid_api_key(self):
        api_key = PaymentProviderApiKeyFactory.build()

        api_key.save()

        assert PaymentProviderApiKey.objects.filter(pk=api_key.pk).exists()

    def test_save_runs_model_validation(self):
        api_key = PaymentProviderApiKeyFactory.build(
            scopes="not-a-list",
        )

        with pytest.raises(ValidationError):
            api_key.save()

        assert api_key.pk is not None
        assert not PaymentProviderApiKey.objects.filter(pk=api_key.pk).exists()

    def test_save_updates_updated_at(self):
        api_key = PaymentProviderApiKeyFactory.create()
        original_updated_at = api_key.updated_at

        api_key.name = "Updated API key"
        api_key.save()

        api_key.refresh_from_db()

        assert api_key.updated_at >= original_updated_at
        assert api_key.name == "Updated API key"

    def test_save_accepts_active_key(self):
        api_key = PaymentProviderApiKeyFactory.build(
            status=PaymentProviderApiKey.Status.ACTIVE,
            is_active=True,
        )

        api_key.save()

        api_key.refresh_from_db()

        assert api_key.is_valid is True

    def test_save_accepts_revoked_key(self):
        api_key = PaymentProviderApiKeyFactory.build(
            status=PaymentProviderApiKey.Status.REVOKED,
            is_active=False,
            revoked_at=timezone.now(),
        )

        api_key.save()

        api_key.refresh_from_db()

        assert api_key.status == PaymentProviderApiKey.Status.REVOKED
        assert api_key.revoked_at is not None

    def test_foreign_key_cascade_deletes_api_keys(self):
        api_key = PaymentProviderApiKeyFactory.create()
        provider = api_key.provider

        provider.delete()

        assert not PaymentProviderApiKey.objects.filter(pk=api_key.pk).exists()


class TestPaymentProviderApiKeyModelMetadata:
    def test_model_ordering(self):
        assert PaymentProviderApiKey._meta.ordering == ("-created_at",)

    def test_verbose_names(self):
        assert str(PaymentProviderApiKey._meta.verbose_name) == (
            "Payment Provider API Key"
        )
        assert str(PaymentProviderApiKey._meta.verbose_name_plural) == (
            "Payment Provider API Keys"
        )

    def test_provider_related_name(self):
        field = PaymentProviderApiKey._meta.get_field("provider")

        assert field.remote_field.related_name == "api_keys"

    def test_provider_account_is_optional(self):
        field = PaymentProviderApiKey._meta.get_field("provider_account")

        assert field.null is True
        assert field.blank is True
        assert field.remote_field.related_name == "api_keys"

    def test_uuid_primary_key_configuration(self):
        field = PaymentProviderApiKey._meta.pk

        assert field.name == "id"
        assert field.get_internal_type() == "UUIDField"
        assert field.editable is False

    def test_expected_indexes_are_defined(self):
        index_names = {
            index.name for index in PaymentProviderApiKey._meta.indexes
        }

        assert index_names == {
            "pp_api_key_prov_env_status_idx",
            "pp_api_key_account_status_idx",
            "pp_api_key_active_expiry_idx",
            "pp_api_key_provider_active_idx",
        }

    def test_expected_constraints_are_defined(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentProviderApiKey._meta.constraints
        }

        assert constraint_names == {
            "pp_api_key_rotate_fail_nonneg",
            "pp_api_key_expiry_after_issue",
            "pp_api_key_provider_account_name_uniq",
        }

    def test_credential_field_is_not_nullable(self):
        field = PaymentProviderApiKey._meta.get_field("api_key")

        assert field.null is False
        assert field.blank is False

    def test_sensitive_key_is_not_in_string_representation(self):
        api_key = PaymentProviderApiKeyFactory.build(
            api_key="sensitive-secret-value",
            name="Display label",
        )

        assert "sensitive-secret-value" not in str(api_key)


class TestPaymentProviderApiKeyDatabaseConstraints:
    def test_expiration_database_constraint_rejects_invalid_range(self):
        api_key = PaymentProviderApiKeyFactory.create()
        issued_at = timezone.now()
        invalid_expiration = issued_at - timedelta(seconds=1)

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderApiKey.objects.filter(pk=api_key.pk).update(
                    issued_at=issued_at,
                    expires_at=invalid_expiration,
                )

    def test_rotation_failure_count_database_constraint_rejects_negative_value(self):
        api_key = PaymentProviderApiKeyFactory.create()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentProviderApiKey.objects.filter(pk=api_key.pk).update(
                    rotation_failure_count=-1,
                )

    def test_name_unique_constraint_is_declared_as_conditional(self):
        constraint = next(
            constraint
            for constraint in PaymentProviderApiKey._meta.constraints
            if constraint.name == "pp_api_key_provider_account_name_uniq"
        )

        assert constraint.condition is not None
        assert constraint.fields == [
            "provider",
            "provider_account",
            "environment",
            "name",
        ]

    def test_database_constraints_are_supported_by_connection(self):
        assert connection.features.supports_table_check_constraints