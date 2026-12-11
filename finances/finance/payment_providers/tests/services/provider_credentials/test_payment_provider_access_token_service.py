from datetime import timedelta
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from core.finance.payment_providers.models.provider_credentials.payment_provider_access_token import (
    PaymentProviderAccessToken,
)
from core.finance.payment_providers.services.provider_credentials.payment_provider_access_token_service import (
    PaymentProviderAccessTokenService,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


class PaymentProviderAccessTokenServiceTests(TestCase):
    """Tests for payment provider access-token creation and lifecycle services."""

    @classmethod
    def setUpTestData(cls):
        cls.provider = PaymentProviderFactory()

    def create_token(self, **overrides):
        defaults = {
            "provider": self.provider,
            "access_token": "test-access-token",
            "refresh_token": "test-refresh-token",
            "name": "",
        }
        defaults.update(overrides)
        return PaymentProviderAccessTokenService.create_payment_provider_access_token(
            **defaults
        )

    def create_active_token(self, **overrides):
        now = timezone.now()
        defaults = {
            "issued_at": now - timedelta(minutes=5),
            "expires_at": now + timedelta(hours=1),
        }
        defaults.update(overrides)

        token = self.create_token(**defaults)
        return PaymentProviderAccessTokenService.activate_payment_provider_access_token(
            token.pk,
            issued_at=defaults["issued_at"],
            expires_at=defaults["expires_at"],
        )

    def assert_validation_error(self, callable_, field=None):
        with self.assertRaises(ValidationError) as context:
            callable_()

        if field is not None:
            self.assertIn(field, context.exception.message_dict)

        return context.exception

    # ------------------------------------------------------------------
    # Creation
    # ------------------------------------------------------------------

    def test_create_token_uses_expected_defaults(self):
        token = self.create_token()

        self.assertIsInstance(token, PaymentProviderAccessToken)
        self.assertEqual(token.provider, self.provider)
        self.assertEqual(token.status, PaymentProviderAccessToken.Status.PENDING)
        self.assertFalse(token.is_active)
        self.assertEqual(token.token_type, PaymentProviderAccessToken.TokenType.BEARER)
        self.assertEqual(token.environment, PaymentProviderAccessToken.Environment.TEST)
        self.assertEqual(token.scopes, [])
        self.assertEqual(token.metadata, {})
        self.assertEqual(token.refresh_failure_count, 0)
        self.assertEqual(token.access_token, "test-access-token")
        self.assertEqual(token.refresh_token, "test-refresh-token")

    def test_create_token_persists_supplied_optional_values(self):
        issued_at = timezone.now()
        expires_at = issued_at + timedelta(hours=2)

        token = self.create_token(
            name="Primary integration",
            token_type=PaymentProviderAccessToken.TokenType.MAC,
            environment=PaymentProviderAccessToken.Environment.LIVE,
            token_prefix="abc",
            scopes=["payments:read", "payments:write"],
            issued_at=issued_at,
            expires_at=expires_at,
            metadata={"integration": "primary"},
        )

        self.assertEqual(token.name, "Primary integration")
        self.assertEqual(token.token_type, PaymentProviderAccessToken.TokenType.MAC)
        self.assertEqual(token.environment, PaymentProviderAccessToken.Environment.LIVE)
        self.assertEqual(token.token_prefix, "abc")
        self.assertEqual(token.scopes, ["payments:read", "payments:write"])
        self.assertEqual(token.issued_at, issued_at)
        self.assertEqual(token.expires_at, expires_at)
        self.assertEqual(token.metadata, {"integration": "primary"})

    def test_create_token_normalizes_scopes_and_metadata_copies(self):
        scopes = ["payments:read"]
        metadata = {"source": "oauth"}

        token = self.create_token(scopes=scopes, metadata=metadata)

        scopes.append("payments:write")
        metadata["source"] = "changed"

        self.assertEqual(token.scopes, ["payments:read"])
        self.assertEqual(token.metadata, {"source": "oauth"})

    def test_create_token_rejects_missing_provider(self):
        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.create_payment_provider_access_token(
                provider=None,
                access_token="secret",
            ),
            "provider",
        )

    def test_create_token_rejects_missing_access_token(self):
        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.create_payment_provider_access_token(
                provider=self.provider,
                access_token=" ",
            ),
            "access_token",
        )

    def test_create_token_rejects_non_list_scopes(self):
        self.assert_validation_error(
            lambda: self.create_token(scopes="payments:read"),
            "scopes",
        )

    def test_create_token_rejects_empty_or_non_string_scope(self):
        for scopes in ([""], ["payments:read", None], [1]):
            with self.subTest(scopes=scopes):
                self.assert_validation_error(
                    lambda: self.create_token(scopes=scopes),
                    "scopes",
                )

    def test_create_token_rejects_non_dictionary_metadata(self):
        self.assert_validation_error(
            lambda: self.create_token(metadata=["invalid"]),
            "metadata",
        )

    def test_create_token_rejects_expiration_not_after_issue_time(self):
        issued_at = timezone.now()

        self.assert_validation_error(
            lambda: self.create_token(
                issued_at=issued_at,
                expires_at=issued_at,
            ),
            "expires_at",
        )

    def test_create_token_rejects_expiration_before_issue_time(self):
        issued_at = timezone.now()

        self.assert_validation_error(
            lambda: self.create_token(
                issued_at=issued_at,
                expires_at=issued_at - timedelta(seconds=1),
            ),
            "expires_at",
        )

    def test_create_token_does_not_persist_when_validation_fails(self):
        initial_count = PaymentProviderAccessToken.objects.count()

        with self.assertRaises(ValidationError):
            self.create_token(scopes=[""])

        self.assertEqual(PaymentProviderAccessToken.objects.count(), initial_count)

    # ------------------------------------------------------------------
    # General updates
    # ------------------------------------------------------------------

    def test_update_token_changes_mutable_fields(self):
        token = self.create_token()

        updated = PaymentProviderAccessTokenService.update_payment_provider_access_token(
            token.pk,
            data={
                "name": "Updated credentials",
                "token_prefix": "new-prefix",
                "scopes": ["payments:read"],
                "metadata": {"environment_owner": "finance"},
            },
        )

        self.assertEqual(updated.name, "Updated credentials")
        self.assertEqual(updated.token_prefix, "new-prefix")
        self.assertEqual(updated.scopes, ["payments:read"])
        self.assertEqual(updated.metadata, {"environment_owner": "finance"})

        updated.refresh_from_db()
        self.assertEqual(updated.name, "Updated credentials")
        self.assertEqual(updated.scopes, ["payments:read"])

    def test_update_token_can_change_credential_fields(self):
        token = self.create_token()

        updated = PaymentProviderAccessTokenService.update_payment_provider_access_token(
            token.pk,
            data={
                "access_token": "replacement-access",
                "refresh_token": "replacement-refresh",
            },
        )

        self.assertEqual(updated.access_token, "replacement-access")
        self.assertEqual(updated.refresh_token, "replacement-refresh")

    def test_update_token_rejects_non_dictionary_data(self):
        token = self.create_token()

        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.update_payment_provider_access_token(
                token.pk,
                data=["name", "invalid"],
            ),
            "data",
        )

    def test_update_token_rejects_unsupported_fields(self):
        token = self.create_token()

        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.update_payment_provider_access_token(
                token.pk,
                data={"is_active": True},
            ),
            "fields",
        )

    def test_update_token_rejects_unknown_lifecycle_fields(self):
        token = self.create_token()

        for field in ("status", "revoked_at", "refresh_failure_count", "issued_at"):
            with self.subTest(field=field):
                self.assert_validation_error(
                    lambda: PaymentProviderAccessTokenService.update_payment_provider_access_token(
                        token.pk,
                        data={field: None},
                    ),
                    "fields",
                )

    def test_update_token_rejects_invalid_scopes(self):
        token = self.create_token()

        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.update_payment_provider_access_token(
                token.pk,
                data={"scopes": [""]},
            ),
            "scopes",
        )

    def test_update_token_rejects_invalid_metadata(self):
        token = self.create_token()

        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.update_payment_provider_access_token(
                token.pk,
                data={"metadata": []},
            ),
            "metadata",
        )

    def test_update_token_rejects_revoked_token(self):
        token = self.create_token()
        revoked = PaymentProviderAccessTokenService.revoke_payment_provider_access_token(
            token.pk
        )

        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.update_payment_provider_access_token(
                revoked.pk,
                data={"name": "Cannot update"},
            ),
            "status",
        )

    def test_update_token_requires_existing_token(self):
        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.update_payment_provider_access_token(
                "00000000-0000-0000-0000-000000000001",
                data={"name": "Missing"},
            ),
            "token_id",
        )

    def test_update_token_requires_token_id(self):
        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.update_payment_provider_access_token(
                None,
                data={"name": "Missing ID"},
            ),
            "token_id",
        )

    def test_update_token_rejects_empty_data_type(self):
        token = self.create_token()

        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.update_payment_provider_access_token(
                token.pk,
                data=None,
            ),
            "data",
        )

    # ------------------------------------------------------------------
    # Metadata-only updates
    # ------------------------------------------------------------------

    def test_metadata_update_changes_allowed_descriptive_fields(self):
        token = self.create_token()

        updated = PaymentProviderAccessTokenService.update_payment_provider_access_token_metadata(
            token.pk,
            data={
                "name": "Reporting token",
                "token_prefix": "report",
                "scopes": ["reports:read"],
                "metadata": {"purpose": "reporting"},
            },
        )

        self.assertEqual(updated.name, "Reporting token")
        self.assertEqual(updated.token_prefix, "report")
        self.assertEqual(updated.scopes, ["reports:read"])
        self.assertEqual(updated.metadata, {"purpose": "reporting"})

    def test_metadata_update_rejects_secret_fields(self):
        token = self.create_token()

        for field in ("access_token", "refresh_token"):
            with self.subTest(field=field):
                self.assert_validation_error(
                    lambda: PaymentProviderAccessTokenService.update_payment_provider_access_token_metadata(
                        token.pk,
                        data={field: "replacement-secret"},
                    ),
                    "fields",
                )

    def test_metadata_update_rejects_lifecycle_fields(self):
        token = self.create_token()

        for field in ("status", "is_active", "revoked_at", "refresh_failure_count"):
            with self.subTest(field=field):
                self.assert_validation_error(
                    lambda: PaymentProviderAccessTokenService.update_payment_provider_access_token_metadata(
                        token.pk,
                        data={field: None},
                    ),
                    "fields",
                )

    def test_metadata_update_rejects_revoked_token(self):
        token = self.create_token()
        PaymentProviderAccessTokenService.revoke_payment_provider_access_token(
            token.pk
        )

        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.update_payment_provider_access_token_metadata(
                token.pk,
                data={"name": "Updated"},
            ),
            "status",
        )

    # ------------------------------------------------------------------
    # Activation and deactivation
    # ------------------------------------------------------------------

    def test_activate_pending_token(self):
        token = self.create_token()
        issued_at = timezone.now()
        expires_at = issued_at + timedelta(hours=1)

        activated = PaymentProviderAccessTokenService.activate_payment_provider_access_token(
            token.pk,
            issued_at=issued_at,
            expires_at=expires_at,
        )

        self.assertTrue(activated.is_active)
        self.assertEqual(activated.status, PaymentProviderAccessToken.Status.ACTIVE)
        self.assertEqual(activated.issued_at, issued_at)
        self.assertEqual(activated.expires_at, expires_at)

    def test_activate_uses_existing_issue_time_when_not_supplied(self):
        issued_at = timezone.now() - timedelta(minutes=1)
        token = self.create_token(
            issued_at=issued_at,
            expires_at=timezone.now() + timedelta(hours=1),
        )

        activated = PaymentProviderAccessTokenService.activate_payment_provider_access_token(
            token.pk
        )

        self.assertEqual(activated.issued_at, issued_at)
        self.assertTrue(activated.is_active)

    def test_activate_uses_current_time_when_issue_time_is_missing(self):
        token = self.create_token()
        before_activation = timezone.now()

        activated = PaymentProviderAccessTokenService.activate_payment_provider_access_token(
            token.pk
        )

        after_activation = timezone.now()

        self.assertGreaterEqual(activated.issued_at, before_activation)
        self.assertLessEqual(activated.issued_at, after_activation)
        self.assertTrue(activated.is_active)

    def test_activate_rejects_invalid_token(self):
        token = self.create_token()
        PaymentProviderAccessTokenService.mark_payment_provider_access_token_invalid(
            token.pk
        )

        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.activate_payment_provider_access_token(
                token.pk
            ),
            "status",
        )

    def test_activate_rejects_revoked_token(self):
        token = self.create_token()
        PaymentProviderAccessTokenService.revoke_payment_provider_access_token(
            token.pk
        )

        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.activate_payment_provider_access_token(
                token.pk
            ),
            "status",
        )

    def test_activate_rejects_expired_credentials(self):
        token = self.create_token()

        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.activate_payment_provider_access_token(
                token.pk,
                expires_at=timezone.now() - timedelta(seconds=1),
            ),
            "expires_at",
        )

    def test_activate_rejects_expiration_before_activation_issue_time(self):
        token = self.create_token()
        issued_at = timezone.now()

        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.activate_payment_provider_access_token(
                token.pk,
                issued_at=issued_at,
                expires_at=issued_at - timedelta(seconds=1),
            ),
            "expires_at",
        )

    def test_deactivate_active_token_preserves_status_and_credentials(self):
        token = self.create_active_token()
        original_access_token = token.access_token
        original_status = token.status

        deactivated = PaymentProviderAccessTokenService.deactivate_payment_provider_access_token(
            token.pk
        )

        self.assertFalse(deactivated.is_active)
        self.assertEqual(deactivated.status, original_status)
        self.assertEqual(deactivated.access_token, original_access_token)
        self.assertIsNone(deactivated.revoked_at)

    def test_deactivate_inactive_token_is_idempotent(self):
        token = self.create_token()

        result = PaymentProviderAccessTokenService.deactivate_payment_provider_access_token(
            token.pk
        )

        self.assertEqual(result.pk, token.pk)
        self.assertFalse(result.is_active)
        self.assertEqual(result.status, PaymentProviderAccessToken.Status.PENDING)

    def test_deactivate_rejects_revoked_token(self):
        token = self.create_token()
        PaymentProviderAccessTokenService.revoke_payment_provider_access_token(
            token.pk
        )

        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.deactivate_payment_provider_access_token(
                token.pk
            ),
            "status",
        )

    # ------------------------------------------------------------------
    # Revocation and invalidation
    # ------------------------------------------------------------------

    def test_revoke_token_sets_revocation_state(self):
        token = self.create_active_token()
        revoked_at = timezone.now()

        revoked = PaymentProviderAccessTokenService.revoke_payment_provider_access_token(
            token.pk,
            revoked_at=revoked_at,
        )

        self.assertEqual(revoked.status, PaymentProviderAccessToken.Status.REVOKED)
        self.assertFalse(revoked.is_active)
        self.assertEqual(revoked.revoked_at, revoked_at)
        self.assertEqual(revoked.access_token, "test-access-token")
        self.assertEqual(revoked.refresh_token, "test-refresh-token")

    def test_revoke_token_uses_current_time_when_not_supplied(self):
        token = self.create_token()
        before_revocation = timezone.now()

        revoked = PaymentProviderAccessTokenService.revoke_payment_provider_access_token(
            token.pk
        )

        self.assertIsNotNone(revoked.revoked_at)
        self.assertGreaterEqual(revoked.revoked_at, before_revocation)
        self.assertLessEqual(revoked.revoked_at, timezone.now())

    def test_revoke_token_can_clear_credentials(self):
        token = self.create_token()

        revoked = PaymentProviderAccessTokenService.revoke_payment_provider_access_token(
            token.pk,
            clear_credentials=True,
        )

        self.assertEqual(revoked.status, PaymentProviderAccessToken.Status.REVOKED)
        self.assertEqual(revoked.access_token, "")
        self.assertEqual(revoked.refresh_token, "")

    def test_revoke_already_revoked_token_is_idempotent(self):
        token = self.create_token()
        revoked = PaymentProviderAccessTokenService.revoke_payment_provider_access_token(
            token.pk
        )
        original_revoked_at = revoked.revoked_at

        result = PaymentProviderAccessTokenService.revoke_payment_provider_access_token(
            token.pk
        )

        self.assertEqual(result.revoked_at, original_revoked_at)

    def test_revoke_already_revoked_token_can_clear_credentials(self):
        token = self.create_token()
        PaymentProviderAccessTokenService.revoke_payment_provider_access_token(
            token.pk
        )

        result = PaymentProviderAccessTokenService.revoke_payment_provider_access_token(
            token.pk,
            clear_credentials=True,
        )

        self.assertEqual(result.access_token, "")
        self.assertEqual(result.refresh_token, "")

    def test_mark_invalid_deactivates_token(self):
        token = self.create_active_token()

        invalid = PaymentProviderAccessTokenService.mark_payment_provider_access_token_invalid(
            token.pk
        )

        self.assertEqual(invalid.status, PaymentProviderAccessToken.Status.INVALID)
        self.assertFalse(invalid.is_active)
        self.assertEqual(invalid.access_token, "test-access-token")

    def test_mark_invalid_can_clear_credentials(self):
        token = self.create_token()

        invalid = PaymentProviderAccessTokenService.mark_payment_provider_access_token_invalid(
            token.pk,
            clear_credentials=True,
        )

        self.assertEqual(invalid.status, PaymentProviderAccessToken.Status.INVALID)
        self.assertFalse(invalid.is_active)
        self.assertEqual(invalid.access_token, "")
        self.assertEqual(invalid.refresh_token, "")

    def test_mark_invalid_rejects_revoked_token(self):
        token = self.create_token()
        PaymentProviderAccessTokenService.revoke_payment_provider_access_token(
            token.pk
        )

        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.mark_payment_provider_access_token_invalid(
                token.pk
            ),
            "status",
        )

    # ------------------------------------------------------------------
    # Expiration
    # ------------------------------------------------------------------

    def test_mark_expired_deactivates_token(self):
        expired_at = timezone.now() - timedelta(minutes=1)
        token = self.create_token(
            issued_at=expired_at - timedelta(hours=1),
            expires_at=expired_at,
        )

        expired = PaymentProviderAccessTokenService.mark_payment_provider_access_token_expired(
            token.pk
        )

        self.assertEqual(expired.status, PaymentProviderAccessToken.Status.EXPIRED)
        self.assertFalse(expired.is_active)
        self.assertEqual(expired.expires_at, expired_at)

    def test_mark_expired_accepts_explicit_expiration_time(self):
        expires_at = timezone.now()
        token = self.create_token(
            issued_at=expires_at - timedelta(hours=1),
            expires_at=expires_at + timedelta(minutes=5),
        )

        expired = PaymentProviderAccessTokenService.mark_payment_provider_access_token_expired(
            token.pk,
            expired_at=expires_at + timedelta(minutes=5),
        )

        self.assertEqual(expired.status, PaymentProviderAccessToken.Status.EXPIRED)
        self.assertFalse(expired.is_active)

    def test_mark_expired_rejects_token_without_expiration(self):
        token = self.create_token()

        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.mark_payment_provider_access_token_expired(
                token.pk
            ),
            "expires_at",
        )

    def test_mark_expired_rejects_token_not_yet_expired(self):
        token = self.create_token(
            issued_at=timezone.now(),
            expires_at=timezone.now() + timedelta(hours=1),
        )

        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.mark_payment_provider_access_token_expired(
                token.pk
            ),
            "expires_at",
        )

    def test_mark_expired_rejects_revoked_token(self):
        token = self.create_token()
        PaymentProviderAccessTokenService.revoke_payment_provider_access_token(
            token.pk
        )

        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.mark_payment_provider_access_token_expired(
                token.pk
            ),
            "status",
        )

    def test_update_expiration_accepts_future_expiration(self):
        token = self.create_active_token()
        new_expiration = timezone.now() + timedelta(hours=3)

        updated = PaymentProviderAccessTokenService.update_payment_provider_access_token_expiration(
            token.pk,
            expires_at=new_expiration,
        )

        self.assertEqual(updated.expires_at, new_expiration)

    def test_update_expiration_can_remove_expiration(self):
        token = self.create_active_token()

        updated = PaymentProviderAccessTokenService.update_payment_provider_access_token_expiration(
            token.pk,
            expires_at=None,
        )

        self.assertIsNone(updated.expires_at)

    def test_update_expiration_rejects_expiration_before_issue_time(self):
        token = self.create_active_token()
        invalid_expiration = token.issued_at - timedelta(seconds=1)

        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.update_payment_provider_access_token_expiration(
                token.pk,
                expires_at=invalid_expiration,
            ),
            "expires_at",
        )

    def test_update_expiration_rejects_past_expiration_for_active_token(self):
        token = self.create_active_token()

        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.update_payment_provider_access_token_expiration(
                token.pk,
                expires_at=timezone.now() - timedelta(minutes=1),
            ),
            "expires_at",
        )

    # ------------------------------------------------------------------
    # Credential replacement and refresh
    # ------------------------------------------------------------------

    def test_replace_credentials_updates_values_and_activates_token(self):
        token = self.create_token()
        issued_at = timezone.now()
        expires_at = issued_at + timedelta(hours=2)

        updated = PaymentProviderAccessTokenService.replace_payment_provider_access_token_credentials(
            token.pk,
            access_token="new-access",
            refresh_token="new-refresh",
            token_prefix="new",
            scopes=["payments:read"],
            issued_at=issued_at,
            expires_at=expires_at,
        )

        self.assertEqual(updated.access_token, "new-access")
        self.assertEqual(updated.refresh_token, "new-refresh")
        self.assertEqual(updated.token_prefix, "new")
        self.assertEqual(updated.scopes, ["payments:read"])
        self.assertEqual(updated.issued_at, issued_at)
        self.assertEqual(updated.expires_at, expires_at)
        self.assertEqual(updated.status, PaymentProviderAccessToken.Status.ACTIVE)
        self.assertTrue(updated.is_active)
        self.assertIsNone(updated.revoked_at)
        self.assertEqual(updated.refresh_failure_count, 0)
        self.assertIsNotNone(updated.last_refreshed_at)

    def test_replace_credentials_preserves_optional_values_when_omitted(self):
        token = self.create_token(
            refresh_token="existing-refresh",
            token_prefix="existing",
            scopes=["existing:scope"],
            expires_at=timezone.now() + timedelta(hours=2),
        )

        updated = PaymentProviderAccessTokenService.replace_payment_provider_access_token_credentials(
            token.pk,
            access_token="new-access",
        )

        self.assertEqual(updated.refresh_token, "existing-refresh")
        self.assertEqual(updated.token_prefix, "existing")
        self.assertEqual(updated.scopes, ["existing:scope"])
        self.assertEqual(updated.expires_at, token.expires_at)

    def test_replace_credentials_can_leave_token_pending(self):
        token = self.create_token()

        updated = PaymentProviderAccessTokenService.replace_payment_provider_access_token_credentials(
            token.pk,
            access_token="new-access",
            activate=False,
        )

        self.assertEqual(updated.status, PaymentProviderAccessToken.Status.PENDING)
        self.assertFalse(updated.is_active)
        self.assertEqual(updated.access_token, "new-access")

    def test_replace_credentials_can_replace_refresh_token_with_empty_value(self):
        token = self.create_token()

        updated = PaymentProviderAccessTokenService.replace_payment_provider_access_token_credentials(
            token.pk,
            access_token="new-access",
            refresh_token="",
        )

        self.assertEqual(updated.refresh_token, "")

    def test_replace_credentials_rejects_missing_access_token(self):
        token = self.create_token()

        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.replace_payment_provider_access_token_credentials(
                token.pk,
                access_token=" ",
            ),
            "access_token",
        )

    def test_replace_credentials_rejects_invalid_scopes(self):
        token = self.create_token()

        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.replace_payment_provider_access_token_credentials(
                token.pk,
                access_token="new-access",
                scopes=[""],
            ),
            "scopes",
        )

    def test_replace_credentials_rejects_expiration_before_issue_time(self):
        token = self.create_token()
        issued_at = timezone.now()

        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.replace_payment_provider_access_token_credentials(
                token.pk,
                access_token="new-access",
                issued_at=issued_at,
                expires_at=issued_at - timedelta(seconds=1),
            ),
            "expires_at",
        )

    def test_replace_credentials_rejects_already_expired_credentials_when_activating(self):
        token = self.create_token()

        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.replace_payment_provider_access_token_credentials(
                token.pk,
                access_token="new-access",
                expires_at=timezone.now() - timedelta(seconds=1),
            ),
            "expires_at",
        )

    def test_replace_credentials_rejects_revoked_token(self):
        token = self.create_token()
        PaymentProviderAccessTokenService.revoke_payment_provider_access_token(
            token.pk
        )

        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.replace_payment_provider_access_token_credentials(
                token.pk,
                access_token="new-access",
            ),
            "status",
        )

    def test_replace_credentials_rejects_invalid_token(self):
        token = self.create_token()
        PaymentProviderAccessTokenService.mark_payment_provider_access_token_invalid(
            token.pk
        )

        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.replace_payment_provider_access_token_credentials(
                token.pk,
                access_token="new-access",
            ),
            "status",
        )

    def test_refresh_success_replaces_credentials_and_resets_failure_count(self):
        token = self.create_token()
        token.refresh_failure_count = 3
        token.save(update_fields={"refresh_failure_count"})

        refreshed = PaymentProviderAccessTokenService.record_payment_provider_access_token_refresh_success(
            token.pk,
            access_token="refreshed-access",
            refresh_token="refreshed-refresh",
            expires_at=timezone.now() + timedelta(hours=1),
        )

        self.assertEqual(refreshed.access_token, "refreshed-access")
        self.assertEqual(refreshed.refresh_token, "refreshed-refresh")
        self.assertEqual(refreshed.refresh_failure_count, 0)
        self.assertEqual(refreshed.status, PaymentProviderAccessToken.Status.ACTIVE)
        self.assertTrue(refreshed.is_active)
        self.assertIsNotNone(refreshed.last_refreshed_at)

    def test_refresh_success_uses_current_time_as_issue_time_by_default(self):
        token = self.create_token()
        before_refresh = timezone.now()

        refreshed = PaymentProviderAccessTokenService.record_payment_provider_access_token_refresh_success(
            token.pk,
            access_token="refreshed-access",
        )

        self.assertGreaterEqual(refreshed.issued_at, before_refresh)
        self.assertLessEqual(refreshed.issued_at, timezone.now())

    # ------------------------------------------------------------------
    # Usage tracking
    # ------------------------------------------------------------------

    def test_record_usage_updates_last_used_at(self):
        token = self.create_active_token()
        used_at = timezone.now()

        updated = PaymentProviderAccessTokenService.record_payment_provider_access_token_usage(
            token.pk,
            used_at=used_at,
        )

        self.assertEqual(updated.last_used_at, used_at)

    def test_record_usage_uses_current_time_when_not_supplied(self):
        token = self.create_active_token()
        before_use = timezone.now()

        updated = PaymentProviderAccessTokenService.record_payment_provider_access_token_usage(
            token.pk
        )

        self.assertGreaterEqual(updated.last_used_at, before_use)
        self.assertLessEqual(updated.last_used_at, timezone.now())

    def test_record_usage_rejects_pending_token(self):
        token = self.create_token()

        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.record_payment_provider_access_token_usage(
                token.pk
            ),
            "token_id",
        )

    def test_record_usage_rejects_inactive_token(self):
        token = self.create_token(
            status=PaymentProviderAccessToken.Status.ACTIVE,
            is_active=False,
        )

        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.record_payment_provider_access_token_usage(
                token.pk
            ),
            "token_id",
        )

    def test_record_usage_rejects_expired_token(self):
        expired_at = timezone.now() - timedelta(minutes=1)
        token = self.create_token(
            status=PaymentProviderAccessToken.Status.ACTIVE,
            is_active=True,
            issued_at=expired_at - timedelta(hours=1),
            expires_at=expired_at,
        )

        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.record_payment_provider_access_token_usage(
                token.pk
            ),
            "token_id",
        )

    def test_record_usage_rejects_revoked_token(self):
        token = self.create_active_token()
        PaymentProviderAccessTokenService.revoke_payment_provider_access_token(
            token.pk
        )

        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.record_payment_provider_access_token_usage(
                token.pk
            ),
            "token_id",
        )

    # ------------------------------------------------------------------
    # Refresh failure tracking
    # ------------------------------------------------------------------

    def test_refresh_failure_increments_failure_count(self):
        token = self.create_token()

        updated = PaymentProviderAccessTokenService.record_payment_provider_access_token_refresh_failure(
            token.pk
        )

        self.assertEqual(updated.refresh_failure_count, 1)
        self.assertFalse(updated.is_active)

    def test_refresh_failure_can_deactivate_token(self):
        token = self.create_active_token()

        updated = PaymentProviderAccessTokenService.record_payment_provider_access_token_refresh_failure(
            token.pk,
            deactivate=True,
        )

        self.assertEqual(updated.refresh_failure_count, 1)
        self.assertFalse(updated.is_active)
        self.assertEqual(updated.status, PaymentProviderAccessToken.Status.ACTIVE)

    def test_refresh_failure_deactivates_when_threshold_is_reached(self):
        token = self.create_active_token()

        first = PaymentProviderAccessTokenService.record_payment_provider_access_token_refresh_failure(
            token.pk,
            maximum_failures=2,
        )
        self.assertEqual(first.refresh_failure_count, 1)
        self.assertTrue(first.is_active)

        second = PaymentProviderAccessTokenService.record_payment_provider_access_token_refresh_failure(
            token.pk,
            maximum_failures=2,
        )

        self.assertEqual(second.refresh_failure_count, 2)
        self.assertFalse(second.is_active)

    def test_refresh_failure_does_not_deactivate_before_threshold(self):
        token = self.create_active_token()

        updated = PaymentProviderAccessTokenService.record_payment_provider_access_token_refresh_failure(
            token.pk,
            maximum_failures=3,
        )

        self.assertEqual(updated.refresh_failure_count, 1)
        self.assertTrue(updated.is_active)

    def test_refresh_failure_rejects_non_positive_threshold(self):
        token = self.create_token()

        for threshold in (0, -1):
            with self.subTest(threshold=threshold):
                self.assert_validation_error(
                    lambda: PaymentProviderAccessTokenService.record_payment_provider_access_token_refresh_failure(
                        token.pk,
                        maximum_failures=threshold,
                    ),
                    "maximum_failures",
                )

    def test_refresh_failure_rejects_boolean_threshold(self):
        token = self.create_token()

        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.record_payment_provider_access_token_refresh_failure(
                token.pk,
                maximum_failures=True,
            ),
            "maximum_failures",
        )

    def test_refresh_failure_rejects_non_integer_threshold(self):
        token = self.create_token()

        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.record_payment_provider_access_token_refresh_failure(
                token.pk,
                maximum_failures=1.5,
            ),
            "maximum_failures",
        )

    def test_refresh_failure_rejects_revoked_token(self):
        token = self.create_token()
        PaymentProviderAccessTokenService.revoke_payment_provider_access_token(
            token.pk
        )

        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.record_payment_provider_access_token_refresh_failure(
                token.pk
            ),
            "status",
        )

    def test_reset_refresh_failures_sets_count_to_zero(self):
        token = self.create_token()
        token.refresh_failure_count = 4
        token.save(update_fields={"refresh_failure_count"})

        updated = PaymentProviderAccessTokenService.reset_payment_provider_access_token_refresh_failures(
            token.pk
        )

        self.assertEqual(updated.refresh_failure_count, 0)

    def test_reset_refresh_failures_is_idempotent(self):
        token = self.create_token()

        updated = PaymentProviderAccessTokenService.reset_payment_provider_access_token_refresh_failures(
            token.pk
        )

        self.assertEqual(updated.refresh_failure_count, 0)

    # ------------------------------------------------------------------
    # Deletion
    # ------------------------------------------------------------------

    def test_delete_token_removes_record(self):
        token = self.create_token()
        token_id = token.pk

        result = PaymentProviderAccessTokenService.delete_payment_provider_access_token(
            token_id
        )

        self.assertTrue(result)
        self.assertFalse(
            PaymentProviderAccessToken.objects.filter(pk=token_id).exists()
        )

    def test_delete_token_requires_existing_record(self):
        self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.delete_payment_provider_access_token(
                "00000000-0000-0000-0000-000000000001"
            ),
            "token_id",
        )

    # ------------------------------------------------------------------
    # Read operations delegated to selectors
    # ------------------------------------------------------------------

    def test_get_token_returns_token_by_id(self):
        token = self.create_token()

        result = PaymentProviderAccessTokenService.get_payment_provider_access_token(
            token.pk
        )

        self.assertEqual(result.pk, token.pk)

    def test_get_token_returns_none_for_missing_id(self):
        result = PaymentProviderAccessTokenService.get_payment_provider_access_token(
            "00000000-0000-0000-0000-000000000001"
        )

        self.assertIsNone(result)

    def test_get_tokens_for_provider_returns_provider_queryset(self):
        token = self.create_token()
        other_provider = PaymentProviderFactory()
        self.create_token(provider=other_provider)

        queryset = PaymentProviderAccessTokenService.get_payment_provider_access_tokens_for_provider(
            self.provider
        )

        self.assertQuerySetEqual(
            queryset.order_by("pk"),
            [token],
            transform=lambda item: item,
        )

    def test_get_tokens_for_provider_can_return_locked_queryset(self):
        token = self.create_token()

        with self.assertNumQueries(1):
            queryset = PaymentProviderAccessTokenService.get_payment_provider_access_tokens_for_provider(
                self.provider,
                for_update=True,
            )
            self.assertEqual(list(queryset), [token])

    def test_get_tokens_for_account_returns_queryset(self):
        token = self.create_token()

        with patch(
            "core.finance.payment_providers.services.provider_credentials.payment_provider_access_token_service.get_payment_provider_access_token_queryset_for_account"
        ) as selector:
            selector.return_value = PaymentProviderAccessToken.objects.filter(
                pk=token.pk
            )

            queryset = PaymentProviderAccessTokenService.get_payment_provider_access_tokens_for_account(
                object()
            )

        selector.assert_called_once_with(object(), for_update=False)
        self.assertEqual(list(queryset), [token])

    def test_get_active_tokens_delegates_to_selector(self):
        token = self.create_active_token()

        with patch(
            "core.finance.payment_providers.services.provider_credentials.payment_provider_access_token_service.get_active_payment_provider_access_tokens"
        ) as selector:
            selector.return_value = PaymentProviderAccessToken.objects.filter(
                pk=token.pk
            )

            result = PaymentProviderAccessTokenService.get_active_payment_provider_access_tokens(
                provider=self.provider,
                environment=PaymentProviderAccessToken.Environment.TEST,
            )

        selector.assert_called_once_with(
            provider=self.provider,
            provider_account=None,
            environment=PaymentProviderAccessToken.Environment.TEST,
            ordering=None,
        )
        self.assertEqual(list(result), [token])

    def test_get_expired_tokens_delegates_to_selector(self):
        as_of = timezone.now()

        with patch(
            "core.finance.payment_providers.services.provider_credentials.payment_provider_access_token_service.get_expired_payment_provider_access_tokens"
        ) as selector:
            selector.return_value = PaymentProviderAccessToken.objects.none()

            result = PaymentProviderAccessTokenService.get_expired_payment_provider_access_tokens(
                provider=self.provider,
                as_of=as_of,
            )

        selector.assert_called_once_with(
            provider=self.provider,
            provider_account=None,
            environment=None,
            as_of=as_of,
            ordering=None,
        )
        self.assertFalse(result.exists())

    def test_get_tokens_due_for_refresh_delegates_to_selector(self):
        refresh_before = timezone.now() + timedelta(minutes=10)

        with patch(
            "core.finance.payment_providers.services.provider_credentials.payment_provider_access_token_service.get_payment_provider_access_tokens_due_for_refresh"
        ) as selector:
            selector.return_value = PaymentProviderAccessToken.objects.none()

            result = PaymentProviderAccessTokenService.get_payment_provider_access_tokens_due_for_refresh(
                refresh_before=refresh_before,
                provider=self.provider,
            )

        selector.assert_called_once_with(
            refresh_before=refresh_before,
            provider=self.provider,
            environment=None,
            ordering=None,
        )
        self.assertFalse(result.exists())

    def test_get_tokens_with_refresh_failures_delegates_to_selector(self):
        with patch(
            "core.finance.payment_providers.services.provider_credentials.payment_provider_access_token_service.get_payment_provider_access_tokens_with_refresh_failures"
        ) as selector:
            selector.return_value = PaymentProviderAccessToken.objects.none()

            result = PaymentProviderAccessTokenService.get_payment_provider_access_tokens_with_refresh_failures(
                minimum_failures=3,
                provider=self.provider,
                environment=PaymentProviderAccessToken.Environment.LIVE,
            )

        selector.assert_called_once_with(
            minimum_failures=3,
            provider=self.provider,
            environment=PaymentProviderAccessToken.Environment.LIVE,
            ordering=None,
        )
        self.assertFalse(result.exists())

    # ------------------------------------------------------------------
    # Transaction and persistence guarantees
    # ------------------------------------------------------------------

    def test_failed_update_does_not_persist_partial_changes(self):
        token = self.create_token(name="Original")

        with self.assertRaises(ValidationError):
            PaymentProviderAccessTokenService.update_payment_provider_access_token(
                token.pk,
                data={
                    "name": "Changed",
                    "scopes": ["", "invalid"],
                },
            )

        token.refresh_from_db()
        self.assertEqual(token.name, "Original")
        self.assertEqual(token.scopes, [])

    def test_failed_activation_does_not_change_token_state(self):
        token = self.create_token()
        expired_at = timezone.now() - timedelta(minutes=1)

        with self.assertRaises(ValidationError):
            PaymentProviderAccessTokenService.activate_payment_provider_access_token(
                token.pk,
                expires_at=expired_at,
            )

        token.refresh_from_db()
        self.assertFalse(token.is_active)
        self.assertEqual(token.status, PaymentProviderAccessToken.Status.PENDING)

    def test_mutating_operations_persist_updated_at(self):
        token = self.create_token()
        original_updated_at = token.updated_at

        updated = PaymentProviderAccessTokenService.update_payment_provider_access_token(
            token.pk,
            data={"name": "Changed"},
        )

        self.assertGreaterEqual(updated.updated_at, original_updated_at)

    def test_secret_values_are_not_in_validation_error_messages(self):
        token = self.create_token(access_token="highly-sensitive-access-value")

        error = self.assert_validation_error(
            lambda: PaymentProviderAccessTokenService.update_payment_provider_access_token(
                token.pk,
                data={"is_active": True},
            ),
            "fields",
        )

        self.assertNotIn("highly-sensitive-access-value", str(error))
        self.assertNotIn("test-refresh-token", str(error))