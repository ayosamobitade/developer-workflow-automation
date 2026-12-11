Pythonimport hashlib
import re
import uuid
from datetime import timedelta

import factory
import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_links.models.access.payment_link_access_policy import (
    PaymentLinkAccessPolicy,
)
from core.finance.payment_links.models.access.payment_link_access_token import (
    PaymentLinkAccessToken,
)
from core.finance.payment_links.tests.factories.payment_link_access_policy_factory import (
    PaymentLinkAccessPolicyFactory,
)
from core.finance.payment_links.tests.factories.payment_link_access_token_factory import (
    PaymentLinkAccessTokenFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentLinkAccessTokenFactory:
    def test_factory_creates_valid_token(self):
        token = PaymentLinkAccessTokenFactory()

        assert isinstance(token, PaymentLinkAccessToken)
        assert token.pk is not None
        assert token.payment_link_id == token.access_policy.payment_link_id
        assert token.organization_id == token.payment_link.organization_id
        assert token.context_id == token.payment_link.context_id
        assert token.status == PaymentLinkAccessToken.Status.ACTIVE
        assert token.is_enabled is True
        assert token.token_hash
        assert len(token.token_hash) == 64
        assert token.token_prefix
        assert len(token.token_prefix) <= 16
        assert token.metadata == {}
        assert token.is_valid is True

    def test_factory_generates_unique_token_hashes(self):
        first = PaymentLinkAccessTokenFactory()
        second = PaymentLinkAccessTokenFactory()

        assert first.token_hash != second.token_hash

    def test_factory_supports_custom_token_attributes(self):
        token = PaymentLinkAccessTokenFactory(
            name="Customer access",
            description="Access for a specific customer",
            max_uses=5,
            usage_count=2,
            metadata={"customer_reference": "CUSTOMER-001"},
        )

        assert token.name == "Customer access"
        assert token.description == "Access for a specific customer"
        assert token.max_uses == 5
        assert token.usage_count == 2
        assert token.remaining_uses == 3
        assert token.metadata == {"customer_reference": "CUSTOMER-001"}

    def test_factory_supports_custom_expiration(self):
        expires_at = timezone.now() + timedelta(days=3)

        token = PaymentLinkAccessTokenFactory(expires_at=expires_at)

        assert token.expires_at == expires_at
        assert token.is_expired is False

    def test_factory_uses_token_based_access_policy(self):
        token = PaymentLinkAccessTokenFactory()

        assert (
            token.access_policy.access_mode
            == PaymentLinkAccessPolicy.AccessMode.TOKEN
        )
        assert token.access_policy.token_required is True


class TestPaymentLinkAccessTokenFields:
    def test_primary_key_is_uuid(self):
        token = PaymentLinkAccessTokenFactory()

        assert isinstance(token.pk, uuid.UUID)

    def test_default_status_is_active(self):
        token = PaymentLinkAccessTokenFactory()

        assert token.status == PaymentLinkAccessToken.Status.ACTIVE

    def test_default_usage_count_is_zero(self):
        token = PaymentLinkAccessTokenFactory()

        assert token.usage_count == 0

    def test_default_metadata_is_dictionary(self):
        token = PaymentLinkAccessTokenFactory()

        assert token.metadata == {}
        assert isinstance(token.metadata, dict)

    def test_nullable_fields_can_be_empty(self):
        token = PaymentLinkAccessTokenFactory(
            context_id=None,
            created_by_id=None,
            expires_at=None,
            max_uses=None,
            last_used_at=None,
            revoked_at=None,
        )

        assert token.context_id is None
        assert token.created_by_id is None
        assert token.expires_at is None
        assert token.max_uses is None
        assert token.last_used_at is None
        assert token.revoked_at is None

    def test_string_representation(self):
        token = PaymentLinkAccessTokenFactory()

        assert str(token) == (
            f"Access token {token.token_prefix} "
            f"for payment link {token.payment_link_id} ({token.status})"
        )

    def test_model_table_name(self):
        assert PaymentLinkAccessToken._meta.db_table == (
            "finance_payment_link_access_tokens"
        )

    def test_model_ordering(self):
        assert PaymentLinkAccessToken._meta.ordering == ["-created_at"]

    def test_related_name_from_payment_link(self):
        token = PaymentLinkAccessTokenFactory()

        assert token in token.payment_link.access_tokens.all()

    def test_related_name_from_access_policy(self):
        token = PaymentLinkAccessTokenFactory()

        assert token in token.access_policy.access_tokens.all()


class TestPaymentLinkAccessTokenHashing:
    def test_hash_token_returns_sha256_digest(self):
        raw_token = "test-access-token-value"

        result = PaymentLinkAccessToken.hash_token(raw_token)

        assert result == hashlib.sha256(
            raw_token.encode("utf-8")
        ).hexdigest()
        assert len(result) == 64

    def test_hash_token_returns_hexadecimal_digest(self):
        result = PaymentLinkAccessToken.hash_token("another-token")

        assert re.fullmatch(r"[0-9a-f]{64}", result)

    def test_hash_token_rejects_non_string(self):
        with pytest.raises(TypeError):
            PaymentLinkAccessToken.hash_token(None)

    def test_hash_token_rejects_empty_string(self):
        with pytest.raises(ValueError):
            PaymentLinkAccessToken.hash_token("")

    @pytest.mark.parametrize("length", [16, 32, 64, 128])
    def test_generate_token_returns_url_safe_token(self, length):
        token = PaymentLinkAccessToken.generate_token(length=length)

        assert isinstance(token, str)
        assert token
        assert re.fullmatch(r"[A-Za-z0-9_-]+", token)

    def test_generate_token_returns_unique_values(self):
        first = PaymentLinkAccessToken.generate_token()
        second = PaymentLinkAccessToken.generate_token()

        assert first != second

    @pytest.mark.parametrize("length", [15, 129, 0, -1])
    def test_generate_token_rejects_out_of_range_length(self, length):
        with pytest.raises(ValueError):
            PaymentLinkAccessToken.generate_token(length=length)

    @pytest.mark.parametrize("length", [None, "32", 32.5, True])
    def test_generate_token_rejects_non_integer_length(self, length):
        with pytest.raises(TypeError):
            PaymentLinkAccessToken.generate_token(length=length)

    def test_set_token_stores_digest_and_prefix(self):
        token = PaymentLinkAccessTokenFactory.build()
        raw_token = "new-secure-access-token-value"

        token.set_token(raw_token)

        assert token.token_hash == PaymentLinkAccessToken.hash_token(raw_token)
        assert token.token_prefix == raw_token[:16]
        assert raw_token not in token.token_hash

    def test_set_token_rejects_non_string(self):
        token = PaymentLinkAccessTokenFactory.build()

        with pytest.raises(TypeError):
            token.set_token(None)

    def test_set_token_rejects_empty_string(self):
        token = PaymentLinkAccessTokenFactory.build()

        with pytest.raises(ValueError):
            token.set_token("")

    def test_verify_token_accepts_matching_token(self):
        token = PaymentLinkAccessTokenFactory()
        raw_token = "a-valid-token-for-verification"

        token.set_token(raw_token)
        token.save(update_fields=["token_hash", "token_prefix"])

        token.refresh_from_db()

        assert token.verify_token(raw_token) is True

    def test_verify_token_rejects_non_matching_token(self):
        token = PaymentLinkAccessTokenFactory()

        assert token.verify_token("incorrect-token") is False

    @pytest.mark.parametrize("raw_token", ["", None, 123, b"token"])
    def test_verify_token_rejects_invalid_input(self, raw_token):
        token = PaymentLinkAccessTokenFactory()

        assert token.verify_token(raw_token) is False

    def test_verify_token_returns_false_without_hash(self):
        token = PaymentLinkAccessTokenFactory.build(token_hash="")

        assert token.verify_token("some-token") is False

    def test_plaintext_token_is_not_persisted(self):
        raw_token = "plaintext-token-must-not-be-stored"
        token = PaymentLinkAccessTokenFactory.build()
        token.set_token(raw_token)
        token.save()

        persisted = PaymentLinkAccessToken.objects.get(pk=token.pk)

        assert raw_token not in persisted.token_hash
        assert not hasattr(persisted, "raw_token")


class TestPaymentLinkAccessTokenValidation:
    def test_full_clean_accepts_valid_token(self):
        token = PaymentLinkAccessTokenFactory.build()

        token.full_clean()

    def test_full_clean_rejects_missing_token_hash(self):
        token = PaymentLinkAccessTokenFactory.build(token_hash="")

        with pytest.raises(ValidationError) as exc_info:
            token.full_clean()

        assert "token_hash" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "token_hash",
        [
            "short",
            "g" * 64,
            "z" * 64,
        ],
    )
    def test_full_clean_rejects_invalid_token_hash(self, token_hash):
        token = PaymentLinkAccessTokenFactory.build(token_hash=token_hash)

        with pytest.raises(ValidationError) as exc_info:
            token.full_clean()

        assert "token_hash" in exc_info.value.message_dict

    def test_full_clean_rejects_blank_token_prefix(self):
        token = PaymentLinkAccessTokenFactory.build(token_prefix=" ")

        with pytest.raises(ValidationError) as exc_info:
            token.full_clean()

        assert "token_prefix" in exc_info.value.message_dict

    def test_full_clean_rejects_unsupported_status(self):
        token = PaymentLinkAccessTokenFactory.build(status="unsupported")

        with pytest.raises(ValidationError) as exc_info:
            token.full_clean()

        assert "status" in exc_info.value.message_dict

    def test_full_clean_rejects_non_dictionary_metadata(self):
        token = PaymentLinkAccessTokenFactory.build(metadata=["invalid"])

        with pytest.raises(ValidationError) as exc_info:
            token.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_full_clean_rejects_zero_max_uses(self):
        token = PaymentLinkAccessTokenFactory.build(max_uses=0)

        with pytest.raises(ValidationError) as exc_info:
            token.full_clean()

        assert "max_uses" in exc_info.value.message_dict

    def test_full_clean_rejects_usage_above_maximum(self):
        token = PaymentLinkAccessTokenFactory.build(
            max_uses=3,
            usage_count=4,
        )

        with pytest.raises(ValidationError) as exc_info:
            token.full_clean()

        assert "usage_count" in exc_info.value.message_dict

    def test_full_clean_rejects_revoked_status_without_timestamp(self):
        token = PaymentLinkAccessTokenFactory.build(
            status=PaymentLinkAccessToken.Status.REVOKED,
            is_enabled=False,
            revoked_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            token.full_clean()

        assert "revoked_at" in exc_info.value.message_dict

    def test_full_clean_rejects_revocation_timestamp_for_active_token(self):
        token = PaymentLinkAccessTokenFactory.build(
            status=PaymentLinkAccessToken.Status.ACTIVE,
            revoked_at=timezone.now(),
        )

        with pytest.raises(ValidationError) as exc_info:
            token.full_clean()

        assert "revoked_at" in exc_info.value.message_dict

    def test_full_clean_rejects_payment_link_mismatch(self):
        token = PaymentLinkAccessTokenFactory()
        other_token = PaymentLinkAccessTokenFactory()

        token.payment_link = other_token.payment_link

        with pytest.raises(ValidationError) as exc_info:
            token.full_clean()

        assert (
            "access_policy" in exc_info.value.message_dict
            or "organization_id" in exc_info.value.message_dict
        )

    def test_full_clean_rejects_organization_mismatch(self):
        token = PaymentLinkAccessTokenFactory.build(
            organization_id=uuid.uuid4()
        )

        with pytest.raises(ValidationError) as exc_info:
            token.full_clean()

        assert "organization_id" in exc_info.value.message_dict

    def test_full_clean_rejects_context_mismatch(self):
        token = PaymentLinkAccessTokenFactory.build(
            context_id=uuid.uuid4()
        )

        with pytest.raises(ValidationError) as exc_info:
            token.full_clean()

        assert "context_id" in exc_info.value.message_dict

    def test_full_clean_rejects_policy_without_token_requirement(self):
        policy = PaymentLinkAccessPolicyFactory(
            access_mode=PaymentLinkAccessPolicy.AccessMode.PUBLIC,
            token_required=False,
        )
        token = PaymentLinkAccessTokenFactory.build(
            payment_link=policy.payment_link,
            access_policy=policy,
            organization_id=policy.organization_id,
            context_id=policy.context_id,
        )

        with pytest.raises(ValidationError) as exc_info:
            token.full_clean()

        assert "access_policy" in exc_info.value.message_dict


class TestPaymentLinkAccessTokenProperties:
    def test_is_expired_is_false_without_expiration(self):
        token = PaymentLinkAccessTokenFactory(expires_at=None)

        assert token.is_expired is False

    def test_is_expired_is_true_after_expiration_time(self):
        token = PaymentLinkAccessTokenFactory(
            expires_at=timezone.now() - timedelta(seconds=1)
        )

        assert token.is_expired is True

    def test_is_expired_is_false_before_expiration_time(self):
        token = PaymentLinkAccessTokenFactory(
            expires_at=timezone.now() + timedelta(days=1)
        )

        assert token.is_expired is False

    def test_expired_status_makes_token_expired(self):
        token = PaymentLinkAccessTokenFactory(
            status=PaymentLinkAccessToken.Status.EXPIRED,
            is_enabled=False,
        )

        assert token.is_expired is True

    def test_is_exhausted_is_false_for_unlimited_token(self):
        token = PaymentLinkAccessTokenFactory(
            max_uses=None,
            usage_count=100,
        )

        assert token.is_exhausted is False

    def test_is_exhausted_is_true_at_usage_limit(self):
        token = PaymentLinkAccessTokenFactory(
            max_uses=5,
            usage_count=5,
        )

        assert token.is_exhausted is True

    def test_is_exhausted_is_true_above_usage_limit(self):
        token = PaymentLinkAccessTokenFactory.build(
            max_uses=5,
            usage_count=6,
        )

        assert token.is_exhausted is True

    def test_exhausted_status_makes_token_exhausted(self):
        token = PaymentLinkAccessTokenFactory(
            status=PaymentLinkAccessToken.Status.EXHAUSTED,
            is_enabled=False,
        )

        assert token.is_exhausted is True

    def test_is_revoked(self):
        token = PaymentLinkAccessTokenFactory(
            status=PaymentLinkAccessToken.Status.REVOKED,
            is_enabled=False,
            revoked_at=timezone.now(),
        )

        assert token.is_revoked is True

    def test_active_enabled_token_is_valid(self):
        token = PaymentLinkAccessTokenFactory()

        assert token.is_valid is True

    def test_disabled_token_is_not_valid(self):
        token = PaymentLinkAccessTokenFactory(is_enabled=False)

        assert token.is_valid is False

    def test_revoked_token_is_not_valid(self):
        token = PaymentLinkAccessTokenFactory(
            status=PaymentLinkAccessToken.Status.REVOKED,
            is_enabled=False,
            revoked_at=timezone.now(),
        )

        assert token.is_valid is False

    def test_expired_token_is_not_valid(self):
        token = PaymentLinkAccessTokenFactory(
            expires_at=timezone.now() - timedelta(seconds=1)
        )

        assert token.is_valid is False

    def test_exhausted_token_is_not_valid(self):
        token = PaymentLinkAccessTokenFactory(
            max_uses=1,
            usage_count=1,
        )

        assert token.is_valid is False

    def test_remaining_uses_is_none_for_unlimited_token(self):
        token = PaymentLinkAccessTokenFactory(max_uses=None)

        assert token.remaining_uses is None

    def test_remaining_uses_returns_difference(self):
        token = PaymentLinkAccessTokenFactory(
            max_uses=10,
            usage_count=4,
        )

        assert token.remaining_uses == 6

    def test_remaining_uses_never_returns_negative(self):
        token = PaymentLinkAccessTokenFactory.build(
            max_uses=5,
            usage_count=7,
        )

        assert token.remaining_uses == 0


class TestPaymentLinkAccessTokenLifecycle:
    def test_revoke_updates_persisted_token(self):
        token = PaymentLinkAccessTokenFactory()

        token.revoke()

        token.refresh_from_db()

        assert token.status == PaymentLinkAccessToken.Status.REVOKED
        assert token.is_enabled is False
        assert token.revoked_at is not None
        assert token.is_revoked is True
        assert token.is_valid is False

    def test_revoke_without_save_only_changes_instance(self):
        token = PaymentLinkAccessTokenFactory()
        original_revoked_at = token.revoked_at

        token.revoke(save=False)

        assert token.status == PaymentLinkAccessToken.Status.REVOKED
        assert token.is_enabled is False
        assert token.revoked_at is not None

        token.refresh_from_db()

        assert token.status == PaymentLinkAccessToken.Status.ACTIVE
        assert token.revoked_at == original_revoked_at

    def test_enable_active_token(self):
        token = PaymentLinkAccessTokenFactory(is_enabled=False)

        token.enable()

        token.refresh_from_db()

        assert token.status == PaymentLinkAccessToken.Status.ACTIVE
        assert token.is_enabled is True
        assert token.is_valid is True

    def test_enable_rejects_revoked_token(self):
        token = PaymentLinkAccessTokenFactory(
            status=PaymentLinkAccessToken.Status.REVOKED,
            is_enabled=False,
            revoked_at=timezone.now(),
        )

        with pytest.raises(ValidationError):
            token.enable(save=False)

    def test_enable_rejects_expired_token(self):
        token = PaymentLinkAccessTokenFactory(
            expires_at=timezone.now() - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError):
            token.enable(save=False)

    def test_enable_rejects_exhausted_token(self):
        token = PaymentLinkAccessTokenFactory(
            max_uses=1,
            usage_count=1,
        )

        with pytest.raises(ValidationError):
            token.enable(save=False)

    def test_expire_updates_persisted_token(self):
        token = PaymentLinkAccessTokenFactory()

        token.expire()

        token.refresh_from_db()

        assert token.status == PaymentLinkAccessToken.Status.EXPIRED
        assert token.is_enabled is False
        assert token.is_expired is True
        assert token.is_valid is False

    def test_expire_without_save_only_changes_instance(self):
        token = PaymentLinkAccessTokenFactory()

        token.expire(save=False)

        assert token.status == PaymentLinkAccessToken.Status.EXPIRED
        assert token.is_enabled is False

        token.refresh_from_db()

        assert token.status == PaymentLinkAccessToken.Status.ACTIVE
        assert token.is_enabled is True

    def test_mark_used_increments_usage_and_updates_timestamp(self):
        token = PaymentLinkAccessTokenFactory()
        used_at = timezone.now()

        token.mark_used(at=used_at)

        token.refresh_from_db()

        assert token.usage_count == 1
        assert token.last_used_at == used_at
        assert token.is_valid is True

    def test_mark_used_without_save_updates_instance_only(self):
        token = PaymentLinkAccessTokenFactory()
        used_at = timezone.now()

        token.mark_used(at=used_at, save=False)

        assert token.usage_count == 1
        assert token.last_used_at == used_at

        token.refresh_from_db()

        assert token.usage_count == 0
        assert token.last_used_at is None

    def test_mark_used_exhausts_token_at_limit(self):
        token = PaymentLinkAccessTokenFactory(max_uses=1)

        token.mark_used()

        token.refresh_from_db()

        assert token.usage_count == 1
        assert token.status == PaymentLinkAccessToken.Status.EXHAUSTED
        assert token.is_enabled is False
        assert token.is_exhausted is True
        assert token.is_valid is False

    def test_mark_used_without_save_exhausts_instance_at_limit(self):
        token = PaymentLinkAccessTokenFactory(max_uses=1)

        token.mark_used(save=False)

        assert token.usage_count == 1
        assert token.status == PaymentLinkAccessToken.Status.EXHAUSTED
        assert token.is_enabled is False

    def test_mark_used_rejects_invalid_token(self):
        token = PaymentLinkAccessTokenFactory(is_enabled=False)

        with pytest.raises(ValidationError):
            token.mark_used()

    def test_mark_used_rejects_expired_token(self):
        token = PaymentLinkAccessTokenFactory(
            expires_at=timezone.now() - timedelta(seconds=1)
        )

        with pytest.raises(ValidationError):
            token.mark_used()

    def test_mark_used_rejects_revoked_token(self):
        token = PaymentLinkAccessTokenFactory(
            status=PaymentLinkAccessToken.Status.REVOKED,
            is_enabled=False,
            revoked_at=timezone.now(),
        )

        with pytest.raises(ValidationError):
            token.mark_used()

    def test_mark_used_rejects_exhausted_token(self):
        token = PaymentLinkAccessTokenFactory(
            max_uses=1,
            usage_count=1,
        )

        with pytest.raises(ValidationError):
            token.mark_used()


class TestPaymentLinkAccessTokenSafeDetails:
    def test_safe_details_contains_expected_fields(self):
        token = PaymentLinkAccessTokenFactory(
            name="Customer access",
            max_uses=10,
            usage_count=3,
        )

        details = token.get_safe_details()

        expected_fields = {
            "id",
            "payment_link_id",
            "access_policy_id",
            "name",
            "token_prefix",
            "status",
            "is_enabled",
            "is_valid",
            "is_expired",
            "is_exhausted",
            "expires_at",
            "max_uses",
            "usage_count",
            "remaining_uses",
            "last_used_at",
            "revoked_at",
            "created_at",
            "updated_at",
        }

        assert set(details) == expected_fields
        assert details["id"] == str(token.pk)
        assert details["payment_link_id"] == str(token.payment_link_id)
        assert details["access_policy_id"] == str(token.access_policy_id)
        assert details["name"] == "Customer access"
        assert details["remaining_uses"] == 7

    def test_safe_details_excludes_token_hash(self):
        token = PaymentLinkAccessTokenFactory()

        details = token.get_safe_details()

        assert "token_hash" not in details
        assert token.token_hash not in details.values()

    def test_safe_details_excludes_internal_notes_and_metadata(self):
        token = PaymentLinkAccessTokenFactory(
            internal_notes="Private administrative note",
            metadata={"private": "value"},
        )

        details = token.get_safe_details()

        assert "internal_notes" not in details
        assert "metadata" not in details


class TestPaymentLinkAccessTokenDatabaseConstraints:
    def test_token_hash_must_be_unique(self):
        first = PaymentLinkAccessTokenFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkAccessTokenFactory(
                    token_hash=first.token_hash,
                    token_prefix=first.token_prefix,
                )

    def test_usage_cannot_exceed_maximum_at_database_level(self):
        token = PaymentLinkAccessTokenFactory(
            max_uses=2,
            usage_count=1,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkAccessToken.objects.filter(pk=token.pk).update(
                    usage_count=3
                )

    def test_max_uses_must_be_positive_at_database_level(self):
        token = PaymentLinkAccessTokenFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkAccessToken.objects.filter(pk=token.pk).update(
                    max_uses=0
                )

    def test_revoked_status_requires_revocation_timestamp_at_database_level(self):
        token = PaymentLinkAccessTokenFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkAccessToken.objects.filter(pk=token.pk).update(
                    status=PaymentLinkAccessToken.Status.REVOKED,
                    revoked_at=None,
                )

    def test_deleting_payment_link_cascades_to_access_token(self):
        token = PaymentLinkAccessTokenFactory()
        token_id = token.pk
        payment_link = token.payment_link

        payment_link.delete()

        assert not PaymentLinkAccessToken.objects.filter(pk=token_id).exists()

    def test_deleting_access_policy_cascades_to_access_token(self):
        token = PaymentLinkAccessTokenFactory()
        token_id = token.pk
        access_policy = token.access_policy

        access_policy.delete()

        assert not PaymentLinkAccessToken.objects.filter(pk=token_id).exists()