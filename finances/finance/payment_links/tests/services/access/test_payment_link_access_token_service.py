from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.db.models import QuerySet
from django.utils import timezone

from core.finance.payment_links.models.access.payment_link_access_token import (
    PaymentLinkAccessToken,
)
from core.finance.payment_links.services.access.payment_link_access_token_service import (
    PaymentLinkAccessTokenService,
)
from core.finance.payment_links.tests.factories.payment_link_access_policy_factory import (
    PaymentLinkAccessPolicyFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def access_policy():
    return PaymentLinkAccessPolicyFactory()


@pytest.fixture
def service_context(access_policy):
    payment_link = access_policy.payment_link

    return {
        "payment_link": payment_link,
        "access_policy": access_policy,
        "organization_id": access_policy.organization_id,
        "context_id": access_policy.context_id,
    }


def issue_token(service_context, **overrides):
    kwargs = {
        **service_context,
        "raw_token": f"test-access-token-{uuid4().hex}",
    }
    kwargs.update(overrides)

    return PaymentLinkAccessTokenService.issue_token(**kwargs)


class TestIssueToken:
    def test_issue_token_persists_token_and_returns_plaintext(self, service_context):
        raw_token = f"issued-token-{uuid4().hex}"

        token, plaintext = PaymentLinkAccessTokenService.issue_token(
            **service_context,
            raw_token=raw_token,
            name="Customer access",
            description="Access for a customer",
            max_uses=5,
            metadata={"source": "checkout"},
            internal_notes="Internal note",
        )

        token.refresh_from_db()

        assert isinstance(token, PaymentLinkAccessToken)
        assert plaintext == raw_token
        assert token.verify_token(raw_token)
        assert token.token_hash == PaymentLinkAccessToken.hash_token(raw_token)
        assert token.token_hash != raw_token
        assert token.token_prefix == raw_token[:16]
        assert token.name == "Customer access"
        assert token.description == "Access for a customer"
        assert token.max_uses == 5
        assert token.metadata == {"source": "checkout"}
        assert token.internal_notes == "Internal note"
        assert token.status == PaymentLinkAccessToken.Status.ACTIVE
        assert token.is_enabled is True

    def test_issue_token_generates_plaintext_when_not_supplied(self, service_context):
        token, plaintext = PaymentLinkAccessTokenService.issue_token(
            **service_context,
        )

        assert isinstance(plaintext, str)
        assert plaintext
        assert token.verify_token(plaintext)
        assert token.token_hash != plaintext

    def test_issue_token_uses_requested_token_length(self, service_context):
        with patch.object(
            PaymentLinkAccessToken,
            "generate_token",
            return_value="generated-token-value",
        ) as generate_token:
            token, plaintext = PaymentLinkAccessTokenService.issue_token(
                **service_context,
                token_length=48,
            )

        generate_token.assert_called_once_with(length=48)
        assert plaintext == "generated-token-value"
        assert token.verify_token(plaintext)

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("payment_link", None),
            ("access_policy", None),
        ],
    )
    def test_issue_token_requires_saved_related_objects(
        self,
        service_context,
        field,
        value,
    ):
        kwargs = {**service_context, field: value}

        with pytest.raises(ValidationError):
            PaymentLinkAccessTokenService.issue_token(
                **kwargs,
                raw_token=f"invalid-related-{uuid4().hex}",
            )

    def test_issue_token_rejects_policy_for_another_payment_link(
        self,
        service_context,
    ):
        other_policy = PaymentLinkAccessPolicyFactory()

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkAccessTokenService.issue_token(
                **service_context,
                access_policy=other_policy,
                raw_token=f"wrong-policy-{uuid4().hex}",
            )

        assert "access_policy" in exc_info.value.message_dict

    def test_issue_token_rejects_wrong_organization(self, service_context):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkAccessTokenService.issue_token(
                **service_context,
                organization_id=uuid4(),
                raw_token=f"wrong-org-{uuid4().hex}",
            )

        assert "organization_id" in exc_info.value.message_dict

    def test_issue_token_rejects_non_dictionary_metadata(self, service_context):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkAccessTokenService.issue_token(
                **service_context,
                metadata=["not", "a", "dictionary"],
                raw_token=f"invalid-metadata-{uuid4().hex}",
            )

        assert "metadata" in exc_info.value.message_dict

    @pytest.mark.parametrize("max_uses", [0, -1, True, 1.5, "5"])
    def test_issue_token_rejects_invalid_max_uses(
        self,
        service_context,
        max_uses,
    ):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkAccessTokenService.issue_token(
                **service_context,
                max_uses=max_uses,
                raw_token=f"invalid-limit-{uuid4().hex}",
            )

        assert "max_uses" in exc_info.value.message_dict

    def test_issue_token_rejects_past_expiration(self, service_context):
        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkAccessTokenService.issue_token(
                **service_context,
                expires_at=timezone.now() - timedelta(minutes=1),
                raw_token=f"expired-at-issue-{uuid4().hex}",
            )

        assert "expires_at" in exc_info.value.message_dict

    @pytest.mark.parametrize("raw_token", ["", None, 123])
    def test_issue_token_rejects_invalid_plaintext(self, service_context, raw_token):
        with pytest.raises(ValidationError):
            PaymentLinkAccessTokenService.issue_token(
                **service_context,
                raw_token=raw_token,
            )

    def test_create_token_is_an_alias_for_issue_token(self, service_context):
        raw_token = f"alias-token-{uuid4().hex}"

        token, plaintext = PaymentLinkAccessTokenService.create_token(
            **service_context,
            raw_token=raw_token,
        )

        assert token.verify_token(raw_token)
        assert plaintext == raw_token


class TestTokenRetrieval:
    def test_get_by_id_returns_token(self, service_context):
        token, _ = issue_token(service_context)

        result = PaymentLinkAccessTokenService.get_by_id(token.pk)

        assert result == token

    def test_get_by_id_respects_organization_scope(self, service_context):
        token, _ = issue_token(service_context)

        result = PaymentLinkAccessTokenService.get_by_id(
            token.pk,
            organization_id=uuid4(),
        )

        assert result is None

    def test_get_by_id_respects_context_scope(self, service_context):
        token, _ = issue_token(service_context)

        result = PaymentLinkAccessTokenService.get_by_id(
            token.pk,
            context_id=uuid4(),
        )

        assert result is None

    def test_get_by_hash_returns_token_without_plaintext_lookup(self, service_context):
        token, plaintext = issue_token(service_context)

        result = PaymentLinkAccessTokenService.get_by_hash(token.token_hash)

        assert result == token
        assert result.verify_token(plaintext)

    def test_get_by_hash_returns_none_for_empty_hash(self):
        assert PaymentLinkAccessTokenService.get_by_hash("") is None

    def test_get_by_hash_respects_organization_scope(self, service_context):
        token, _ = issue_token(service_context)

        result = PaymentLinkAccessTokenService.get_by_hash(
            token.token_hash,
            organization_id=uuid4(),
        )

        assert result is None

    def test_get_by_prefix_returns_queryset(self, service_context):
        token, _ = issue_token(service_context)

        result = PaymentLinkAccessTokenService.get_by_prefix(token.token_prefix)

        assert isinstance(result, QuerySet)
        assert token in result

    def test_get_by_prefix_respects_organization_scope(self, service_context):
        token, _ = issue_token(service_context)

        result = PaymentLinkAccessTokenService.get_by_prefix(
            token.token_prefix,
            organization_id=uuid4(),
        )

        assert not result.filter(pk=token.pk).exists()

    def test_get_for_validation_returns_matching_valid_token(self, service_context):
        token, plaintext = issue_token(service_context)

        result = PaymentLinkAccessTokenService.get_for_validation(plaintext)

        assert result == token

    @pytest.mark.parametrize("raw_token", ["", None, 123])
    def test_get_for_validation_rejects_invalid_input(self, raw_token):
        assert (
            PaymentLinkAccessTokenService.get_for_validation(raw_token) is None
        )

    def test_get_for_validation_rejects_unknown_plaintext(self):
        result = PaymentLinkAccessTokenService.get_for_validation(
            f"unknown-token-{uuid4().hex}"
        )

        assert result is None

    def test_get_for_validation_rejects_wrong_organization(self, service_context):
        _, plaintext = issue_token(service_context)

        result = PaymentLinkAccessTokenService.get_for_validation(
            plaintext,
            organization_id=uuid4(),
        )

        assert result is None

    def test_get_for_validation_rejects_disabled_token(self, service_context):
        token, plaintext = issue_token(service_context)
        token.is_enabled = False
        token.save(update_fields=["is_enabled", "updated_at"])

        assert (
            PaymentLinkAccessTokenService.get_for_validation(plaintext) is None
        )

    def test_get_for_validation_rejects_revoked_token(self, service_context):
        token, plaintext = issue_token(service_context)
        token.revoke()

        assert (
            PaymentLinkAccessTokenService.get_for_validation(plaintext) is None
        )

    def test_get_for_validation_rejects_expired_token(self, service_context):
        token, plaintext = issue_token(service_context)
        PaymentLinkAccessToken.objects.filter(pk=token.pk).update(
            expires_at=timezone.now() - timedelta(minutes=1),
        )

        assert (
            PaymentLinkAccessTokenService.get_for_validation(plaintext) is None
        )

    def test_get_for_validation_rejects_exhausted_token(self, service_context):
        token, plaintext = issue_token(
            service_context,
            max_uses=1,
        )
        token.usage_count = 1
        token.status = PaymentLinkAccessToken.Status.EXHAUSTED
        token.is_enabled = False
        token.save(
            update_fields=[
                "usage_count",
                "status",
                "is_enabled",
                "updated_at",
            ]
        )

        assert (
            PaymentLinkAccessTokenService.get_for_validation(plaintext) is None
        )


class TestValidateToken:
    def test_validate_token_returns_valid_result(self, service_context):
        token, plaintext = issue_token(service_context)

        result = PaymentLinkAccessTokenService.validate_token(plaintext)

        assert result == {
            "valid": True,
            "token": token,
            "reason": None,
        }

    def test_validate_token_returns_safe_invalid_result(self):
        result = PaymentLinkAccessTokenService.validate_token(
            f"unknown-token-{uuid4().hex}"
        )

        assert result == {
            "valid": False,
            "token": None,
            "reason": "invalid_or_unavailable",
        }

    def test_validate_token_does_not_increment_usage(self, service_context):
        token, plaintext = issue_token(service_context)

        result = PaymentLinkAccessTokenService.validate_token(plaintext)

        token.refresh_from_db()

        assert result["valid"] is True
        assert token.usage_count == 0
        assert token.last_used_at is None


class TestListAndSearch:
    def test_list_tokens_returns_queryset(self, service_context):
        token, _ = issue_token(service_context)

        result = PaymentLinkAccessTokenService.list_tokens()

        assert isinstance(result, QuerySet)
        assert token in result

    def test_list_tokens_filters_by_organization(self, service_context):
        token, _ = issue_token(service_context)

        result = PaymentLinkAccessTokenService.list_tokens(
            organization_id=service_context["organization_id"],
        )

        assert token in result

    def test_list_tokens_filters_by_context(self, service_context):
        token, _ = issue_token(service_context)

        result = PaymentLinkAccessTokenService.list_tokens(
            context_id=service_context["context_id"],
        )

        assert token in result

    def test_list_tokens_filters_by_payment_link(self, service_context):
        token, _ = issue_token(service_context)

        result = PaymentLinkAccessTokenService.list_tokens(
            payment_link_id=service_context["payment_link"].pk,
        )

        assert token in result

    def test_list_tokens_filters_by_access_policy(self, service_context):
        token, _ = issue_token(service_context)

        result = PaymentLinkAccessTokenService.list_tokens(
            access_policy_id=service_context["access_policy"].pk,
        )

        assert token in result

    def test_list_tokens_filters_by_status(self, service_context):
        token, _ = issue_token(service_context)

        result = PaymentLinkAccessTokenService.list_tokens(
            status=PaymentLinkAccessToken.Status.ACTIVE,
        )

        assert token in result

    def test_list_tokens_filters_by_enabled_state(self, service_context):
        token, _ = issue_token(service_context)
        token.is_enabled = False
        token.save(update_fields=["is_enabled", "updated_at"])

        result = PaymentLinkAccessTokenService.list_tokens(enabled=False)

        assert token in result

    def test_list_tokens_rejects_unsupported_status(self):
        with pytest.raises(ValueError, match="Unsupported access token status"):
            PaymentLinkAccessTokenService.list_tokens(status="unsupported")

    def test_search_delegates_to_selector(self):
        expected = PaymentLinkAccessToken.objects.none()

        with patch.object(
            PaymentLinkAccessTokenService,
            "__module__",
            PaymentLinkAccessTokenService.__module__,
        ):
            with patch(
                "core.finance.payment_links.services.access.payment_link_access_token_service.PaymentLinkAccessTokenSelector.search",
                return_value=expected,
            ) as search:
                result = PaymentLinkAccessTokenService.search(
                    "customer",
                    organization_id=uuid4(),
                    context_id=uuid4(),
                )

        assert result is expected
        search.assert_called_once()


class TestAdministrativeQueries:
    def test_get_active_tokens_delegates_to_selector(self):
        expected = PaymentLinkAccessToken.objects.none()
        organization_id = uuid4()
        context_id = uuid4()
        now = timezone.now()

        with patch(
            "core.finance.payment_links.services.access.payment_link_access_token_service.PaymentLinkAccessTokenSelector.get_active",
            return_value=expected,
        ) as get_active:
            result = PaymentLinkAccessTokenService.get_active_tokens(
                organization_id=organization_id,
                context_id=context_id,
                now=now,
            )

        assert result is expected
        get_active.assert_called_once_with(
            organization_id=organization_id,
            context_id=context_id,
            now=now,
        )

    def test_get_usage_statistics_delegates_to_selector(self):
        expected = {"total": 4, "used": 2}
        organization_id = uuid4()
        context_id = uuid4()

        with patch(
            "core.finance.payment_links.services.access.payment_link_access_token_service.PaymentLinkAccessTokenSelector.get_usage_statistics",
            return_value=expected,
        ) as get_statistics:
            result = PaymentLinkAccessTokenService.get_usage_statistics(
                organization_id=organization_id,
                context_id=context_id,
            )

        assert result == expected
        get_statistics.assert_called_once_with(
            organization_id=organization_id,
            context_id=context_id,
        )

    def test_get_expiring_tokens_delegates_to_selector(self):
        expected = PaymentLinkAccessToken.objects.none()
        within = timedelta(days=3)
        now = timezone.now()

        with patch(
            "core.finance.payment_links.services.access.payment_link_access_token_service.PaymentLinkAccessTokenSelector.get_expiring",
            return_value=expected,
        ) as get_expiring:
            result = PaymentLinkAccessTokenService.get_expiring_tokens(
                within=within,
                now=now,
            )

        assert result is expected
        get_expiring.assert_called_once_with(
            within=within,
            now=now,
            organization_id=None,
            context_id=None,
        )

    def test_get_requiring_revocation_review_delegates_to_selector(self):
        expected = PaymentLinkAccessToken.objects.none()
        organization_id = uuid4()
        context_id = uuid4()

        with patch(
            "core.finance.payment_links.services.access.payment_link_access_token_service.PaymentLinkAccessTokenSelector.get_requiring_revocation_review",
            return_value=expected,
        ) as get_review:
            result = PaymentLinkAccessTokenService.get_requiring_revocation_review(
                organization_id=organization_id,
                context_id=context_id,
            )

        assert result is expected
        get_review.assert_called_once_with(
            organization_id=organization_id,
            context_id=context_id,
        )


class TestRecordUse:
    def test_record_use_accepts_model_instance(self, service_context):
        token, _ = issue_token(service_context)
        used_at = timezone.now()

        result = PaymentLinkAccessTokenService.record_use(
            token,
            at=used_at,
        )

        assert result.pk == token.pk
        assert result.usage_count == 1
        assert result.last_used_at == used_at

    def test_record_use_accepts_token_id(self, service_context):
        token, _ = issue_token(service_context)

        result = PaymentLinkAccessTokenService.record_use(token.pk)

        assert result.pk == token.pk
        assert result.usage_count == 1

    def test_record_use_exhausts_token_at_limit(self, service_context):
        token, _ = issue_token(
            service_context,
            max_uses=1,
        )

        result = PaymentLinkAccessTokenService.record_use(token.pk)

        assert result.usage_count == 1
        assert result.status == PaymentLinkAccessToken.Status.EXHAUSTED
        assert result.is_enabled is False

    def test_record_use_rejects_unknown_token(self):
        with pytest.raises(PaymentLinkAccessToken.DoesNotExist):
            PaymentLinkAccessTokenService.record_use(uuid4())

    def test_record_use_respects_organization_scope(self, service_context):
        token, _ = issue_token(service_context)

        with pytest.raises(PaymentLinkAccessToken.DoesNotExist):
            PaymentLinkAccessTokenService.record_use(
                token.pk,
                organization_id=uuid4(),
            )

    def test_record_use_rejects_disabled_token(self, service_context):
        token, _ = issue_token(service_context)
        token.is_enabled = False
        token.save(update_fields=["is_enabled", "updated_at"])

        with pytest.raises(ValidationError):
            PaymentLinkAccessTokenService.record_use(token.pk)


class TestTokenLifecycle:
    def test_revoke_token_revokes_and_disables_token(self, service_context):
        token, _ = issue_token(service_context)

        result = PaymentLinkAccessTokenService.revoke_token(token.pk)

        assert result.status == PaymentLinkAccessToken.Status.REVOKED
        assert result.is_enabled is False
        assert result.revoked_at is not None

    def test_revoke_token_is_idempotent(self, service_context):
        token, _ = issue_token(service_context)
        first_result = PaymentLinkAccessTokenService.revoke_token(token.pk)
        original_revoked_at = first_result.revoked_at

        second_result = PaymentLinkAccessTokenService.revoke_token(token.pk)

        assert second_result.status == PaymentLinkAccessToken.Status.REVOKED
        assert second_result.revoked_at == original_revoked_at

    def test_enable_token_reenables_disabled_token(self, service_context):
        token, _ = issue_token(service_context)
        token.is_enabled = False
        token.save(update_fields=["is_enabled", "updated_at"])

        result = PaymentLinkAccessTokenService.enable_token(token.pk)

        assert result.status == PaymentLinkAccessToken.Status.ACTIVE
        assert result.is_enabled is True

    def test_enable_token_rejects_revoked_token(self, service_context):
        token, _ = issue_token(service_context)
        token.revoke()

        with pytest.raises(ValidationError):
            PaymentLinkAccessTokenService.enable_token(token.pk)

    def test_disable_token_disables_active_token(self, service_context):
        token, _ = issue_token(service_context)

        result = PaymentLinkAccessTokenService.disable_token(token.pk)

        assert result.is_enabled is False
        assert result.status == PaymentLinkAccessToken.Status.ACTIVE

    @pytest.mark.parametrize(
        "status",
        [
            PaymentLinkAccessToken.Status.REVOKED,
            PaymentLinkAccessToken.Status.EXPIRED,
            PaymentLinkAccessToken.Status.EXHAUSTED,
        ],
    )
    def test_disable_token_rejects_terminal_status(self, service_context, status):
        token, _ = issue_token(service_context)
        token.status = status

        if status == PaymentLinkAccessToken.Status.REVOKED:
            token.revoked_at = timezone.now()

        if status == PaymentLinkAccessToken.Status.EXHAUSTED:
            token.max_uses = 1
            token.usage_count = 1
            token.is_enabled = False

        if status == PaymentLinkAccessToken.Status.EXPIRED:
            token.expires_at = timezone.now() - timedelta(minutes=1)
            token.is_enabled = False

        token.save()

        with pytest.raises(ValidationError):
            PaymentLinkAccessTokenService.disable_token(token.pk)

    def test_expire_token_marks_token_expired(self, service_context):
        token, _ = issue_token(service_context)

        result = PaymentLinkAccessTokenService.expire_token(token.pk)

        assert result.status == PaymentLinkAccessToken.Status.EXPIRED
        assert result.is_enabled is False

    def test_expire_token_is_idempotent(self, service_context):
        token, _ = issue_token(service_context)
        first_result = PaymentLinkAccessTokenService.expire_token(token.pk)

        second_result = PaymentLinkAccessTokenService.expire_token(token.pk)

        assert second_result.status == PaymentLinkAccessToken.Status.EXPIRED
        assert second_result.is_enabled is False

    def test_lifecycle_methods_respect_tenant_scope(self, service_context):
        token, _ = issue_token(service_context)

        with pytest.raises(PaymentLinkAccessToken.DoesNotExist):
            PaymentLinkAccessTokenService.revoke_token(
                token.pk,
                organization_id=uuid4(),
            )


class TestUpdateToken:
    def test_update_token_changes_administrative_fields(self, service_context):
        token, _ = issue_token(service_context)
        new_expiration = timezone.now() + timedelta(days=10)

        result = PaymentLinkAccessTokenService.update_token(
            token.pk,
            name="Updated name",
            description="Updated description",
            expires_at=new_expiration,
            update_expiration=True,
            max_uses=10,
            update_max_uses=True,
            metadata={"updated": True},
            internal_notes="Updated internal note",
        )

        result.refresh_from_db()

        assert result.name == "Updated name"
        assert result.description == "Updated description"
        assert result.expires_at == new_expiration
        assert result.max_uses == 10
        assert result.metadata == {"updated": True}
        assert result.internal_notes == "Updated internal note"

    def test_update_token_does_not_change_credentials(self, service_context):
        token, plaintext = issue_token(service_context)
        original_hash = token.token_hash

        result = PaymentLinkAccessTokenService.update_token(
            token.pk,
            name="Renamed token",
        )

        assert result.token_hash == original_hash
        assert result.verify_token(plaintext)

    def test_update_token_can_clear_expiration(self, service_context):
        token, _ = issue_token(
            service_context,
            expires_at=timezone.now() + timedelta(days=5),
        )

        result = PaymentLinkAccessTokenService.update_token(
            token.pk,
            expires_at=None,
            update_expiration=True,
        )

        assert result.expires_at is None

    def test_update_token_can_clear_usage_limit(self, service_context):
        token, _ = issue_token(
            service_context,
            max_uses=5,
        )

        result = PaymentLinkAccessTokenService.update_token(
            token.pk,
            max_uses=None,
            update_max_uses=True,
        )

        assert result.max_uses is None

    def test_update_token_rejects_non_dictionary_metadata(self, service_context):
        token, _ = issue_token(service_context)

        with pytest.raises(ValidationError):
            PaymentLinkAccessTokenService.update_token(
                token.pk,
                metadata=["invalid"],
            )

    def test_update_token_rejects_invalid_usage_limit(self, service_context):
        token, _ = issue_token(service_context)

        with pytest.raises(ValidationError):
            PaymentLinkAccessTokenService.update_token(
                token.pk,
                max_uses=0,
                update_max_uses=True,
            )

    def test_update_token_rejects_unknown_token(self):
        with pytest.raises(PaymentLinkAccessToken.DoesNotExist):
            PaymentLinkAccessTokenService.update_token(
                uuid4(),
                name="Missing token",
            )


class TestUpdateMetadata:
    def test_update_metadata_replaces_existing_metadata(self, service_context):
        token, _ = issue_token(
            service_context,
            metadata={"original": True, "shared": "old"},
        )

        result = PaymentLinkAccessTokenService.update_metadata(
            token.pk,
            {"replacement": True},
        )

        assert result.metadata == {"replacement": True}

    def test_update_metadata_merges_when_requested(self, service_context):
        token, _ = issue_token(
            service_context,
            metadata={"original": True, "shared": "old"},
        )

        result = PaymentLinkAccessTokenService.update_metadata(
            token.pk,
            {"added": True, "shared": "new"},
            merge=True,
        )

        assert result.metadata == {
            "original": True,
            "shared": "new",
            "added": True,
        }

    def test_update_metadata_rejects_non_dictionary(self, service_context):
        token, _ = issue_token(service_context)

        with pytest.raises(ValidationError):
            PaymentLinkAccessTokenService.update_metadata(
                token.pk,
                ["invalid"],
            )

    def test_update_metadata_respects_tenant_scope(self, service_context):
        token, _ = issue_token(service_context)

        with pytest.raises(PaymentLinkAccessToken.DoesNotExist):
            PaymentLinkAccessTokenService.update_metadata(
                token.pk,
                {"changed": True},
                organization_id=uuid4(),
            )


class TestRotateToken:
    def test_rotate_token_revokes_original_and_issues_replacement(
        self,
        service_context,
    ):
        original, original_plaintext = issue_token(
            service_context,
            name="Original token",
            description="Original description",
            max_uses=5,
            metadata={"source": "original"},
            internal_notes="Original notes",
        )
        replacement_plaintext = f"replacement-{uuid4().hex}"

        replacement, plaintext = PaymentLinkAccessTokenService.rotate_token(
            original.pk,
            raw_token=replacement_plaintext,
        )

        original.refresh_from_db()

        assert original.status == PaymentLinkAccessToken.Status.REVOKED
        assert original.is_enabled is False
        assert original.revoked_at is not None

        assert replacement.pk != original.pk
        assert replacement.payment_link_id == original.payment_link_id
        assert replacement.access_policy_id == original.access_policy_id
        assert replacement.organization_id == original.organization_id
        assert replacement.context_id == original.context_id
        assert replacement.created_by_id == original.created_by_id
        assert replacement.name == original.name
        assert replacement.description == original.description
        assert replacement.max_uses == original.max_uses
        assert replacement.metadata == original.metadata
        assert replacement.internal_notes == original.internal_notes
        assert replacement.verify_token(replacement_plaintext)
        assert plaintext == replacement_plaintext
        assert not replacement.verify_token(original_plaintext)

    def test_rotate_token_can_override_replacement_fields(self, service_context):
        original, _ = issue_token(
            service_context,
            name="Original name",
            max_uses=5,
        )
        new_expiration = timezone.now() + timedelta(days=20)

        replacement, _ = PaymentLinkAccessTokenService.rotate_token(
            original.pk,
            name="Replacement name",
            expires_at=new_expiration,
            update_expiration=True,
            max_uses=12,
            update_max_uses=True,
            raw_token=f"replacement-{uuid4().hex}",
        )

        assert replacement.name == "Replacement name"
        assert replacement.expires_at == new_expiration
        assert replacement.max_uses == 12

    def test_rotate_token_rejects_revoked_token(self, service_context):
        token, _ = issue_token(service_context)
        token.revoke()

        with pytest.raises(ValidationError):
            PaymentLinkAccessTokenService.rotate_token(token.pk)

    def test_rotate_token_rejects_expired_token(self, service_context):
        token, _ = issue_token(service_context)
        token.expire()

        with pytest.raises(ValidationError):
            PaymentLinkAccessTokenService.rotate_token(token.pk)

    def test_rotate_token_rejects_exhausted_token(self, service_context):
        token, _ = issue_token(
            service_context,
            max_uses=1,
        )
        token.usage_count = 1
        token.status = PaymentLinkAccessToken.Status.EXHAUSTED
        token.is_enabled = False
        token.save(
            update_fields=[
                "usage_count",
                "status",
                "is_enabled",
                "updated_at",
            ]
        )

        with pytest.raises(ValidationError):
            PaymentLinkAccessTokenService.rotate_token(token.pk)

    def test_rotate_token_rejects_unknown_token(self):
        with pytest.raises(PaymentLinkAccessToken.DoesNotExist):
            PaymentLinkAccessTokenService.rotate_token(uuid4())


class TestBulkOperations:
    def test_bulk_expire_due_tokens_updates_matching_tokens(self, service_context):
        token, _ = issue_token(service_context)
        past = timezone.now() - timedelta(minutes=1)

        PaymentLinkAccessToken.objects.filter(pk=token.pk).update(
            expires_at=past,
        )

        count = PaymentLinkAccessTokenService.bulk_expire_due_tokens()

        token.refresh_from_db()

        assert count == 1
        assert token.status == PaymentLinkAccessToken.Status.EXPIRED
        assert token.is_enabled is False

    def test_bulk_expire_due_tokens_respects_organization_scope(
        self,
        service_context,
    ):
        token, _ = issue_token(service_context)

        PaymentLinkAccessToken.objects.filter(pk=token.pk).update(
            expires_at=timezone.now() - timedelta(minutes=1),
        )

        count = PaymentLinkAccessTokenService.bulk_expire_due_tokens(
            organization_id=uuid4(),
        )

        token.refresh_from_db()

        assert count == 0
        assert token.status == PaymentLinkAccessToken.Status.ACTIVE

    def test_bulk_expire_due_tokens_accepts_explicit_now(self, service_context):
        token, _ = issue_token(
            service_context,
            expires_at=timezone.now() + timedelta(hours=1),
        )
        explicit_now = timezone.now() + timedelta(hours=2)

        count = PaymentLinkAccessTokenService.bulk_expire_due_tokens(
            now=explicit_now,
        )

        token.refresh_from_db()

        assert count == 1
        assert token.status == PaymentLinkAccessToken.Status.EXPIRED
        assert token.is_enabled is False

    def test_bulk_mark_exhausted_tokens_updates_matching_tokens(
        self,
        service_context,
    ):
        token, _ = issue_token(
            service_context,
            max_uses=2,
        )
        PaymentLinkAccessToken.objects.filter(pk=token.pk).update(
            usage_count=2,
        )

        count = PaymentLinkAccessTokenService.bulk_mark_exhausted_tokens()

        token.refresh_from_db()

        assert count == 1
        assert token.status == PaymentLinkAccessToken.Status.EXHAUSTED
        assert token.is_enabled is False

    def test_bulk_mark_exhausted_tokens_respects_organization_scope(
        self,
        service_context,
    ):
        token, _ = issue_token(
            service_context,
            max_uses=1,
        )
        PaymentLinkAccessToken.objects.filter(pk=token.pk).update(
            usage_count=1,
        )

        count = PaymentLinkAccessTokenService.bulk_mark_exhausted_tokens(
            organization_id=uuid4(),
        )

        token.refresh_from_db()

        assert count == 0
        assert token.status == PaymentLinkAccessToken.Status.ACTIVE


class TestSafeDetails:
    def test_get_safe_details_excludes_token_hash(self, service_context):
        token, _ = issue_token(
            service_context,
            name="Safe details token",
            max_uses=4,
        )

        details = PaymentLinkAccessTokenService.get_safe_details(token.pk)

        assert details["id"] == str(token.pk)
        assert details["payment_link_id"] == str(token.payment_link_id)
        assert details["access_policy_id"] == str(token.access_policy_id)
        assert details["name"] == "Safe details token"
        assert details["token_prefix"] == token.token_prefix
        assert details["max_uses"] == 4
        assert details["usage_count"] == 0
        assert details["remaining_uses"] == 4
        assert "token_hash" not in details
        assert "raw_token" not in details

    def test_get_safe_details_respects_tenant_scope(self, service_context):
        token, _ = issue_token(service_context)

        with pytest.raises(PaymentLinkAccessToken.DoesNotExist):
            PaymentLinkAccessTokenService.get_safe_details(
                token.pk,
                organization_id=uuid4(),
            )

    def test_get_safe_details_accepts_model_instance(self, service_context):
        token, _ = issue_token(service_context)

        details = PaymentLinkAccessTokenService.get_safe_details(token)

        assert details["id"] == str(token.pk)


class TestRequiredTokenLookup:
    def test_required_token_lookup_accepts_model_instance(self, service_context):
        token, _ = issue_token(service_context)

        result = PaymentLinkAccessTokenService._get_required_token(token)

        assert result.pk == token.pk

    def test_required_token_lookup_raises_for_unknown_id(self):
        with pytest.raises(PaymentLinkAccessToken.DoesNotExist):
            PaymentLinkAccessTokenService._get_required_token(uuid4())

    def test_required_token_lookup_respects_context_scope(self, service_context):
        token, _ = issue_token(service_context)

        with pytest.raises(PaymentLinkAccessToken.DoesNotExist):
            PaymentLinkAccessTokenService._get_required_token(
                token.pk,
                context_id=uuid4(),
            )