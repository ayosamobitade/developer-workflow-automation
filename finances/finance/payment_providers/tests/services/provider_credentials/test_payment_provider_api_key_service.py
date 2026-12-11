from datetime import timedelta
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from core.finance.payment_providers.models.core_provider.payment_provider import (
    PaymentProvider,
)
from core.finance.payment_providers.models.core_provider.payment_provider_type import (
    PaymentProviderType,
)
from core.finance.payment_providers.models.provider_credentials.payment_provider_api_key import (
    PaymentProviderApiKey,
)
from core.finance.payment_providers.services.provider_credentials.payment_provider_api_key_service import (
    PaymentProviderApiKeyService,
)


class PaymentProviderApiKeyServiceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        suffix = uuid4().hex

        provider_type = PaymentProviderType.objects.create(
            code=f"GATEWAY_{suffix}",
            name=f"Payment Gateway {suffix}",
            type="PAYMENT_GATEWAY",
        )

        cls.provider = PaymentProvider.objects.create(
            code=f"gateway-{suffix}",
            name=f"Payment Gateway {suffix}",
            provider_type=provider_type,
        )

        cls.other_provider = PaymentProvider.objects.create(
            code=f"other-gateway-{suffix}",
            name=f"Other Payment Gateway {suffix}",
            provider_type=provider_type,
        )

    def create_api_key(self, **overrides):
        defaults = {
            "provider": self.provider,
            "name": f"Test API key {uuid4().hex}",
            "api_key": f"secret-{uuid4().hex}",
            "key_type": PaymentProviderApiKey.KeyType.SECRET,
            "environment": PaymentProviderApiKey.Environment.TEST,
            "key_prefix": "test_",
            "scopes": ["payments:read"],
            "status": PaymentProviderApiKey.Status.PENDING,
            "is_active": False,
            "metadata": {},
        }
        defaults.update(overrides)
        return PaymentProviderApiKey.objects.create(**defaults)

    def create_active_api_key(self, **overrides):
        defaults = {
            "status": PaymentProviderApiKey.Status.ACTIVE,
            "is_active": True,
            "issued_at": timezone.now() - timedelta(minutes=5),
            "expires_at": timezone.now() + timedelta(days=30),
        }
        defaults.update(overrides)
        return self.create_api_key(**defaults)

    def create_revoked_api_key(self, **overrides):
        defaults = {
            "status": PaymentProviderApiKey.Status.REVOKED,
            "is_active": False,
            "revoked_at": timezone.now(),
        }
        defaults.update(overrides)
        return self.create_api_key(**defaults)

    def assert_field_error(self, error, field):
        self.assertIn(field, error.exception.message_dict)

    def test_create_api_key_uses_pending_inactive_defaults(self):
        api_key = PaymentProviderApiKeyService.create_payment_provider_api_key(
            provider=self.provider,
            api_key="new-secret-value",
        )

        self.assertIsNotNone(api_key.pk)
        self.assertEqual(api_key.provider, self.provider)
        self.assertEqual(api_key.api_key, "new-secret-value")
        self.assertEqual(api_key.status, PaymentProviderApiKey.Status.PENDING)
        self.assertFalse(api_key.is_active)
        self.assertEqual(api_key.scopes, [])
        self.assertEqual(api_key.metadata, {})
        self.assertIsNone(api_key.issued_at)
        self.assertIsNone(api_key.expires_at)

    def test_create_api_key_persists_all_supported_fields(self):
        issued_at = timezone.now() - timedelta(days=1)
        expires_at = timezone.now() + timedelta(days=30)

        api_key = PaymentProviderApiKeyService.create_payment_provider_api_key(
            provider=self.provider,
            api_key="issued-secret",
            name="Production integration",
            key_type=PaymentProviderApiKey.KeyType.PRIVATE,
            environment=PaymentProviderApiKey.Environment.LIVE,
            key_prefix="live_",
            scopes=["payments:read", "payments:write"],
            issued_at=issued_at,
            expires_at=expires_at,
            metadata={"integration": "checkout"},
        )

        self.assertEqual(api_key.name, "Production integration")
        self.assertEqual(api_key.key_type, PaymentProviderApiKey.KeyType.PRIVATE)
        self.assertEqual(api_key.environment, PaymentProviderApiKey.Environment.LIVE)
        self.assertEqual(api_key.key_prefix, "live_")
        self.assertEqual(api_key.scopes, ["payments:read", "payments:write"])
        self.assertEqual(api_key.metadata, {"integration": "checkout"})
        self.assertEqual(api_key.issued_at, issued_at)
        self.assertEqual(api_key.expires_at, expires_at)

    def test_create_api_key_can_create_active_key_when_valid(self):
        issued_at = timezone.now() - timedelta(minutes=1)
        expires_at = timezone.now() + timedelta(days=1)

        api_key = PaymentProviderApiKeyService.create_payment_provider_api_key(
            provider=self.provider,
            api_key="active-secret",
            status=PaymentProviderApiKey.Status.ACTIVE,
            is_active=True,
            issued_at=issued_at,
            expires_at=expires_at,
        )

        self.assertTrue(api_key.is_active)
        self.assertEqual(api_key.status, PaymentProviderApiKey.Status.ACTIVE)
        self.assertTrue(api_key.is_valid)

    def test_create_api_key_rejects_missing_provider(self):
        with self.assertRaises(ValidationError) as error:
            PaymentProviderApiKeyService.create_payment_provider_api_key(
                provider=None,
                api_key="secret",
            )

        self.assert_field_error(error, "provider")

    def test_create_api_key_rejects_missing_api_key(self):
        with self.assertRaises(ValidationError) as error:
            PaymentProviderApiKeyService.create_payment_provider_api_key(
                provider=self.provider,
                api_key=" ",
            )

        self.assert_field_error(error, "api_key")

    def test_create_api_key_rejects_invalid_scopes(self):
        invalid_values = (
            "payments:read",
            [""],
            ["payments:read", None],
            ["payments:read", 123],
            ["payments:read", "  "],
        )

        for scopes in invalid_values:
            with self.subTest(scopes=scopes):
                with self.assertRaises(ValidationError) as error:
                    PaymentProviderApiKeyService.create_payment_provider_api_key(
                        provider=self.provider,
                        api_key="secret",
                        scopes=scopes,
                    )

                self.assert_field_error(error, "scopes")

    def test_create_api_key_rejects_non_dictionary_metadata(self):
        with self.assertRaises(ValidationError) as error:
            PaymentProviderApiKeyService.create_payment_provider_api_key(
                provider=self.provider,
                api_key="secret",
                metadata=["invalid"],
            )

        self.assert_field_error(error, "metadata")

    def test_create_api_key_rejects_invalid_expiration_order(self):
        issued_at = timezone.now()
        expires_at = issued_at - timedelta(seconds=1)

        with self.assertRaises(ValidationError) as error:
            PaymentProviderApiKeyService.create_payment_provider_api_key(
                provider=self.provider,
                api_key="secret",
                issued_at=issued_at,
                expires_at=expires_at,
            )

        self.assert_field_error(error, "expires_at")

    def test_update_api_key_changes_mutable_fields(self):
        api_key = self.create_api_key()
        new_scopes = ["payments:read", "refunds:write"]
        new_metadata = {"purpose": "updated integration"}

        updated = PaymentProviderApiKeyService.update_payment_provider_api_key(
            api_key.pk,
            data={
                "name": "Updated API key",
                "key_prefix": "updated_",
                "scopes": new_scopes,
                "metadata": new_metadata,
                "environment": PaymentProviderApiKey.Environment.LIVE,
            },
        )

        updated.refresh_from_db()

        self.assertEqual(updated.name, "Updated API key")
        self.assertEqual(updated.key_prefix, "updated_")
        self.assertEqual(updated.scopes, new_scopes)
        self.assertEqual(updated.metadata, new_metadata)
        self.assertEqual(updated.environment, PaymentProviderApiKey.Environment.LIVE)

    def test_update_api_key_can_replace_credential_value(self):
        api_key = self.create_api_key(api_key="old-secret")

        updated = PaymentProviderApiKeyService.update_payment_provider_api_key(
            api_key.pk,
            data={"api_key": "replacement-secret"},
        )

        updated.refresh_from_db()
        self.assertEqual(updated.api_key, "replacement-secret")

    def test_update_api_key_rejects_non_dictionary_data(self):
        api_key = self.create_api_key()

        with self.assertRaises(ValidationError) as error:
            PaymentProviderApiKeyService.update_payment_provider_api_key(
                api_key.pk,
                data=["name"],
            )

        self.assert_field_error(error, "data")

    def test_update_api_key_rejects_unsupported_lifecycle_fields(self):
        api_key = self.create_api_key()

        unsupported_updates = (
            {"status": PaymentProviderApiKey.Status.ACTIVE},
            {"is_active": True},
            {"revoked_at": timezone.now()},
            {"rotation_failure_count": 2},
            {"issued_at": timezone.now()},
            {"expires_at": timezone.now() + timedelta(days=1)},
        )

        for data in unsupported_updates:
            with self.subTest(data=data):
                with self.assertRaises(ValidationError) as error:
                    PaymentProviderApiKeyService.update_payment_provider_api_key(
                        api_key.pk,
                        data=data,
                    )

                self.assert_field_error(error, "fields")

    def test_update_api_key_rejects_empty_credential_value(self):
        api_key = self.create_api_key()

        with self.assertRaises(ValidationError) as error:
            PaymentProviderApiKeyService.update_payment_provider_api_key(
                api_key.pk,
                data={"api_key": "  "},
            )

        self.assert_field_error(error, "api_key")

    def test_update_api_key_rejects_invalid_scopes_and_metadata(self):
        api_key = self.create_api_key()

        invalid_updates = (
            {"scopes": "payments:read"},
            {"scopes": ["payments:read", ""]},
            {"metadata": []},
            {"metadata": None},
        )

        for data in invalid_updates:
            with self.subTest(data=data):
                with self.assertRaises(ValidationError):
                    PaymentProviderApiKeyService.update_payment_provider_api_key(
                        api_key.pk,
                        data=data,
                    )

    def test_update_api_key_rejects_revoked_key(self):
        api_key = self.create_revoked_api_key()

        with self.assertRaises(ValidationError) as error:
            PaymentProviderApiKeyService.update_payment_provider_api_key(
                api_key.pk,
                data={"name": "Cannot update"},
            )

        self.assert_field_error(error, "status")

    def test_update_api_key_rejects_missing_or_unknown_id(self):
        for api_key_id in (None, uuid4()):
            with self.subTest(api_key_id=api_key_id):
                with self.assertRaises(ValidationError) as error:
                    PaymentProviderApiKeyService.update_payment_provider_api_key(
                        api_key_id,
                        data={"name": "Updated"},
                    )

                self.assert_field_error(error, "api_key_id")

    def test_update_metadata_changes_only_allowed_descriptive_fields(self):
        api_key = self.create_api_key(api_key="unchanged-secret")

        updated = (
            PaymentProviderApiKeyService.update_payment_provider_api_key_metadata(
                api_key.pk,
                data={
                    "name": "Metadata update",
                    "key_prefix": "metadata_",
                    "scopes": ["payments:read", "payments:write"],
                    "metadata": {"owner": "finance"},
                },
            )
        )

        updated.refresh_from_db()

        self.assertEqual(updated.name, "Metadata update")
        self.assertEqual(updated.key_prefix, "metadata_")
        self.assertEqual(updated.scopes, ["payments:read", "payments:write"])
        self.assertEqual(updated.metadata, {"owner": "finance"})
        self.assertEqual(updated.api_key, "unchanged-secret")

    def test_update_metadata_rejects_api_key_and_lifecycle_fields(self):
        api_key = self.create_api_key()

        unsupported_updates = (
            {"api_key": "replacement-secret"},
            {"status": PaymentProviderApiKey.Status.ACTIVE},
            {"is_active": True},
            {"rotation_failure_count": 1},
        )

        for data in unsupported_updates:
            with self.subTest(data=data):
                with self.assertRaises(ValidationError) as error:
                    (
                        PaymentProviderApiKeyService
                        .update_payment_provider_api_key_metadata(
                            api_key.pk,
                            data=data,
                        )
                    )

                self.assert_field_error(error, "fields")

    def test_update_metadata_rejects_revoked_key(self):
        api_key = self.create_revoked_api_key()

        with self.assertRaises(ValidationError) as error:
            (
                PaymentProviderApiKeyService
                .update_payment_provider_api_key_metadata(
                    api_key.pk,
                    data={"name": "Cannot update"},
                )
            )

        self.assert_field_error(error, "status")

    def test_activate_pending_api_key(self):
        api_key = self.create_api_key()
        issued_at = timezone.now() - timedelta(minutes=2)
        expires_at = timezone.now() + timedelta(days=10)

        activated = PaymentProviderApiKeyService.activate_payment_provider_api_key(
            api_key.pk,
            issued_at=issued_at,
            expires_at=expires_at,
        )

        activated.refresh_from_db()

        self.assertTrue(activated.is_active)
        self.assertEqual(activated.status, PaymentProviderApiKey.Status.ACTIVE)
        self.assertEqual(activated.issued_at, issued_at)
        self.assertEqual(activated.expires_at, expires_at)
        self.assertTrue(activated.is_valid)

    def test_activate_uses_existing_issue_time_when_not_supplied(self):
        issued_at = timezone.now() - timedelta(hours=1)
        api_key = self.create_api_key(issued_at=issued_at)

        activated = PaymentProviderApiKeyService.activate_payment_provider_api_key(
            api_key.pk,
        )

        activated.refresh_from_db()
        self.assertEqual(activated.issued_at, issued_at)
        self.assertTrue(activated.is_active)

    def test_activate_uses_current_time_when_no_issue_time_exists(self):
        before_activation = timezone.now()

        activated = PaymentProviderApiKeyService.activate_payment_provider_api_key(
            self.create_api_key().pk,
        )

        after_activation = timezone.now()
        activated.refresh_from_db()

        self.assertGreaterEqual(activated.issued_at, before_activation)
        self.assertLessEqual(activated.issued_at, after_activation)
        self.assertTrue(activated.is_active)

    def test_activate_rejects_revoked_key(self):
        api_key = self.create_revoked_api_key()

        with self.assertRaises(ValidationError) as error:
            PaymentProviderApiKeyService.activate_payment_provider_api_key(
                api_key.pk,
            )

        self.assert_field_error(error, "status")

    def test_activate_rejects_invalid_key(self):
        api_key = self.create_api_key(
            status=PaymentProviderApiKey.Status.INVALID,
        )

        with self.assertRaises(ValidationError) as error:
            PaymentProviderApiKeyService.activate_payment_provider_api_key(
                api_key.pk,
            )

        self.assert_field_error(error, "status")

    def test_activate_rejects_expired_key(self):
        api_key = self.create_api_key()

        with self.assertRaises(ValidationError) as error:
            PaymentProviderApiKeyService.activate_payment_provider_api_key(
                api_key.pk,
                expires_at=timezone.now() - timedelta(seconds=1),
            )

        self.assert_field_error(error, "expires_at")

    def test_activate_rejects_expiration_before_issue_time(self):
        issued_at = timezone.now()
        api_key = self.create_api_key()

        with self.assertRaises(ValidationError) as error:
            PaymentProviderApiKeyService.activate_payment_provider_api_key(
                api_key.pk,
                issued_at=issued_at,
                expires_at=issued_at - timedelta(seconds=1),
            )

        self.assert_field_error(error, "expires_at")

    def test_deactivate_active_key_preserves_status_and_credentials(self):
        api_key = self.create_active_api_key(api_key="preserved-secret")

        deactivated = (
            PaymentProviderApiKeyService.deactivate_payment_provider_api_key(
                api_key.pk,
            )
        )

        deactivated.refresh_from_db()

        self.assertFalse(deactivated.is_active)
        self.assertEqual(deactivated.status, PaymentProviderApiKey.Status.ACTIVE)
        self.assertEqual(deactivated.api_key, "preserved-secret")

    def test_deactivate_inactive_key_is_idempotent(self):
        api_key = self.create_api_key()

        deactivated = (
            PaymentProviderApiKeyService.deactivate_payment_provider_api_key(
                api_key.pk,
            )
        )

        self.assertEqual(deactivated.pk, api_key.pk)
        self.assertFalse(deactivated.is_active)

    def test_deactivate_rejects_revoked_key(self):
        api_key = self.create_revoked_api_key()

        with self.assertRaises(ValidationError) as error:
            PaymentProviderApiKeyService.deactivate_payment_provider_api_key(
                api_key.pk,
            )

        self.assert_field_error(error, "status")

    def test_revoke_key_sets_revocation_state_and_retains_credentials(self):
        api_key = self.create_active_api_key(api_key="retained-secret")
        revoked_at = timezone.now() - timedelta(seconds=1)

        revoked = PaymentProviderApiKeyService.revoke_payment_provider_api_key(
            api_key.pk,
            revoked_at=revoked_at,
        )

        revoked.refresh_from_db()

        self.assertEqual(revoked.status, PaymentProviderApiKey.Status.REVOKED)
        self.assertFalse(revoked.is_active)
        self.assertEqual(revoked.revoked_at, revoked_at)
        self.assertEqual(revoked.api_key, "retained-secret")

    def test_revoke_key_can_clear_credentials(self):
        api_key = self.create_active_api_key(api_key="remove-this-secret")

        revoked = PaymentProviderApiKeyService.revoke_payment_provider_api_key(
            api_key.pk,
            clear_credentials=True,
        )

        revoked.refresh_from_db()

        self.assertEqual(revoked.status, PaymentProviderApiKey.Status.REVOKED)
        self.assertFalse(revoked.is_active)
        self.assertIsNotNone(revoked.revoked_at)
        self.assertEqual(revoked.api_key, "")

    def test_revoke_key_is_idempotent(self):
        api_key = self.create_revoked_api_key(api_key="existing-secret")
        original_revoked_at = api_key.revoked_at

        revoked = PaymentProviderApiKeyService.revoke_payment_provider_api_key(
            api_key.pk,
        )

        revoked.refresh_from_db()

        self.assertEqual(revoked.revoked_at, original_revoked_at)
        self.assertEqual(revoked.api_key, "existing-secret")

    def test_revoke_already_revoked_key_can_clear_credentials(self):
        api_key = self.create_revoked_api_key(api_key="existing-secret")

        revoked = PaymentProviderApiKeyService.revoke_payment_provider_api_key(
            api_key.pk,
            clear_credentials=True,
        )

        revoked.refresh_from_db()

        self.assertEqual(revoked.api_key, "")
        self.assertEqual(revoked.status, PaymentProviderApiKey.Status.REVOKED)

    def test_mark_key_invalid_deactivates_it(self):
        api_key = self.create_active_api_key()

        invalid = PaymentProviderApiKeyService.mark_payment_provider_api_key_invalid(
            api_key.pk,
        )

        invalid.refresh_from_db()

        self.assertEqual(invalid.status, PaymentProviderApiKey.Status.INVALID)
        self.assertFalse(invalid.is_active)
        self.assertIsNone(invalid.revoked_at)

    def test_mark_key_invalid_can_clear_credentials(self):
        api_key = self.create_active_api_key(api_key="invalid-secret")

        invalid = PaymentProviderApiKeyService.mark_payment_provider_api_key_invalid(
            api_key.pk,
            clear_credentials=True,
        )

        invalid.refresh_from_db()

        self.assertEqual(invalid.status, PaymentProviderApiKey.Status.INVALID)
        self.assertFalse(invalid.is_active)
        self.assertEqual(invalid.api_key, "")

    def test_mark_key_invalid_rejects_revoked_key(self):
        api_key = self.create_revoked_api_key()

        with self.assertRaises(ValidationError) as error:
            PaymentProviderApiKeyService.mark_payment_provider_api_key_invalid(
                api_key.pk,
            )

        self.assert_field_error(error, "status")

    def test_mark_key_expired_deactivates_key_at_expiration(self):
        expires_at = timezone.now() - timedelta(minutes=1)
        api_key = self.create_api_key(
            status=PaymentProviderApiKey.Status.ACTIVE,
            is_active=False,
            issued_at=expires_at - timedelta(days=1),
            expires_at=expires_at,
        )

        expired = PaymentProviderApiKeyService.mark_payment_provider_api_key_expired(
            api_key.pk,
            expired_at=timezone.now(),
        )

        expired.refresh_from_db()

        self.assertEqual(expired.status, PaymentProviderApiKey.Status.EXPIRED)
        self.assertFalse(expired.is_active)
        self.assertEqual(expired.expires_at, expires_at)

    def test_mark_key_expired_rejects_key_without_expiration(self):
        api_key = self.create_api_key()

        with self.assertRaises(ValidationError) as error:
            PaymentProviderApiKeyService.mark_payment_provider_api_key_expired(
                api_key.pk,
            )

        self.assert_field_error(error, "expires_at")

    def test_mark_key_expired_rejects_key_that_has_not_expired(self):
        api_key = self.create_api_key(
            expires_at=timezone.now() + timedelta(days=1),
        )

        with self.assertRaises(ValidationError) as error:
            PaymentProviderApiKeyService.mark_payment_provider_api_key_expired(
                api_key.pk,
            )

        self.assert_field_error(error, "expires_at")

    def test_mark_key_expired_rejects_revoked_key(self):
        api_key = self.create_revoked_api_key(
            expires_at=timezone.now() - timedelta(days=1),
        )

        with self.assertRaises(ValidationError) as error:
            PaymentProviderApiKeyService.mark_payment_provider_api_key_expired(
                api_key.pk,
            )

        self.assert_field_error(error, "status")

    def test_replace_credentials_updates_key_and_activates_record(self):
        api_key = self.create_api_key(
            key_prefix="old_",
            scopes=["payments:read"],
            rotation_failure_count=3,
        )
        issued_at = timezone.now() - timedelta(minutes=1)
        expires_at = timezone.now() + timedelta(days=30)

        replaced = (
            PaymentProviderApiKeyService
            .replace_payment_provider_api_key_credentials(
                api_key.pk,
                api_key="replacement-secret",
                key_prefix="new_",
                scopes=["payments:read", "payments:write"],
                issued_at=issued_at,
                expires_at=expires_at,
            )
        )

        replaced.refresh_from_db()

        self.assertEqual(replaced.api_key, "replacement-secret")
        self.assertEqual(replaced.key_prefix, "new_")
        self.assertEqual(replaced.scopes, ["payments:read", "payments:write"])
        self.assertEqual(replaced.issued_at, issued_at)
        self.assertEqual(replaced.expires_at, expires_at)
        self.assertEqual(replaced.status, PaymentProviderApiKey.Status.ACTIVE)
        self.assertTrue(replaced.is_active)
        self.assertIsNone(replaced.revoked_at)
        self.assertEqual(replaced.rotation_failure_count, 0)
        self.assertIsNotNone(replaced.last_rotated_at)

    def test_replace_credentials_can_leave_key_pending(self):
        api_key = self.create_api_key()

        replaced = (
            PaymentProviderApiKeyService
            .replace_payment_provider_api_key_credentials(
                api_key.pk,
                api_key="replacement-secret",
                activate=False,
            )
        )

        replaced.refresh_from_db()

        self.assertEqual(replaced.api_key, "replacement-secret")
        self.assertEqual(replaced.status, PaymentProviderApiKey.Status.PENDING)
        self.assertFalse(replaced.is_active)
        self.assertIsNotNone(replaced.issued_at)
        self.assertIsNotNone(replaced.last_rotated_at)

    def test_replace_credentials_preserves_existing_prefix_when_omitted(self):
        api_key = self.create_api_key(key_prefix="existing_")

        replaced = (
            PaymentProviderApiKeyService
            .replace_payment_provider_api_key_credentials(
                api_key.pk,
                api_key="replacement-secret",
            )
        )

        replaced.refresh_from_db()
        self.assertEqual(replaced.key_prefix, "existing_")

    def test_replace_credentials_preserves_existing_scopes_when_omitted(self):
        api_key = self.create_api_key(
            scopes=["payments:read", "refunds:read"],
        )

        replaced = (
            PaymentProviderApiKeyService
            .replace_payment_provider_api_key_credentials(
                api_key.pk,
                api_key="replacement-secret",
            )
        )

        replaced.refresh_from_db()
        self.assertEqual(
            replaced.scopes,
            ["payments:read", "refunds:read"],
        )

    def test_replace_credentials_rejects_empty_value(self):
        api_key = self.create_api_key()

        with self.assertRaises(ValidationError) as error:
            (
                PaymentProviderApiKeyService
                .replace_payment_provider_api_key_credentials(
                    api_key.pk,
                    api_key=" ",
                )
            )

        self.assert_field_error(error, "api_key")

    def test_replace_credentials_rejects_invalid_scopes(self):
        api_key = self.create_api_key()

        with self.assertRaises(ValidationError) as error:
            (
                PaymentProviderApiKeyService
                .replace_payment_provider_api_key_credentials(
                    api_key.pk,
                    api_key="replacement-secret",
                    scopes=["payments:read", ""],
                )
            )

        self.assert_field_error(error, "scopes")

    def test_replace_credentials_rejects_expiration_before_issue_time(self):
        api_key = self.create_api_key()
        issued_at = timezone.now()

        with self.assertRaises(ValidationError) as error:
            (
                PaymentProviderApiKeyService
                .replace_payment_provider_api_key_credentials(
                    api_key.pk,
                    api_key="replacement-secret",
                    issued_at=issued_at,
                    expires_at=issued_at - timedelta(seconds=1),
                )
            )

        self.assert_field_error(error, "expires_at")

    def test_replace_credentials_rejects_already_expired_active_replacement(self):
        api_key = self.create_api_key()

        with self.assertRaises(ValidationError) as error:
            (
                PaymentProviderApiKeyService
                .replace_payment_provider_api_key_credentials(
                    api_key.pk,
                    api_key="replacement-secret",
                    expires_at=timezone.now() - timedelta(seconds=1),
                    activate=True,
                )
            )

        self.assert_field_error(error, "expires_at")

    def test_replace_credentials_allows_expired_replacement_when_not_activated(self):
        api_key = self.create_api_key()
        expires_at = timezone.now() - timedelta(days=1)

        replaced = (
            PaymentProviderApiKeyService
            .replace_payment_provider_api_key_credentials(
                api_key.pk,
                api_key="replacement-secret",
                expires_at=expires_at,
                activate=False,
            )
        )

        replaced.refresh_from_db()

        self.assertEqual(replaced.expires_at, expires_at)
        self.assertEqual(replaced.status, PaymentProviderApiKey.Status.PENDING)
        self.assertFalse(replaced.is_active)

    def test_replace_credentials_rejects_invalid_key(self):
        api_key = self.create_api_key(
            status=PaymentProviderApiKey.Status.INVALID,
        )

        with self.assertRaises(ValidationError) as error:
            (
                PaymentProviderApiKeyService
                .replace_payment_provider_api_key_credentials(
                    api_key.pk,
                    api_key="replacement-secret",
                )
            )

        self.assert_field_error(error, "status")

    def test_replace_credentials_rejects_revoked_key(self):
        api_key = self.create_revoked_api_key()

        with self.assertRaises(ValidationError) as error:
            (
                PaymentProviderApiKeyService
                .replace_payment_provider_api_key_credentials(
                    api_key.pk,
                    api_key="replacement-secret",
                )
            )

        self.assert_field_error(error, "status")

    def test_record_usage_updates_last_used_at_for_valid_key(self):
        api_key = self.create_active_api_key()
        used_at = timezone.now() - timedelta(seconds=5)

        updated = (
            PaymentProviderApiKeyService
            .record_payment_provider_api_key_usage(
                api_key.pk,
                used_at=used_at,
            )
        )

        updated.refresh_from_db()
        self.assertEqual(updated.last_used_at, used_at)

    def test_record_usage_uses_current_time_when_not_supplied(self):
        api_key = self.create_active_api_key()
        before_use = timezone.now()

        updated = (
            PaymentProviderApiKeyService
            .record_payment_provider_api_key_usage(api_key.pk)
        )

        after_use = timezone.now()
        updated.refresh_from_db()

        self.assertGreaterEqual(updated.last_used_at, before_use)
        self.assertLessEqual(updated.last_used_at, after_use)

    def test_record_usage_rejects_inactive_key(self):
        api_key = self.create_api_key()

        with self.assertRaises(ValidationError) as error:
            PaymentProviderApiKeyService.record_payment_provider_api_key_usage(
                api_key.pk,
            )

        self.assert_field_error(error, "api_key_id")

    def test_record_usage_rejects_expired_key(self):
        api_key = self.create_api_key(
            status=PaymentProviderApiKey.Status.ACTIVE,
            is_active=True,
            issued_at=timezone.now() - timedelta(days=2),
            expires_at=timezone.now() - timedelta(days=1),
        )

        with self.assertRaises(ValidationError) as error:
            PaymentProviderApiKeyService.record_payment_provider_api_key_usage(
                api_key.pk,
            )

        self.assert_field_error(error, "api_key_id")

    def test_record_usage_rejects_invalid_key(self):
        api_key = self.create_api_key(
            status=PaymentProviderApiKey.Status.INVALID,
        )

        with self.assertRaises(ValidationError) as error:
            PaymentProviderApiKeyService.record_payment_provider_api_key_usage(
                api_key.pk,
            )

        self.assert_field_error(error, "api_key_id")

    def test_record_rotation_success_replaces_credentials_and_resets_failures(self):
        api_key = self.create_active_api_key(
            rotation_failure_count=4,
            key_prefix="old_",
        )
        expires_at = timezone.now() + timedelta(days=60)

        rotated = (
            PaymentProviderApiKeyService
            .record_payment_provider_api_key_rotation_success(
                api_key.pk,
                api_key="rotated-secret",
                key_prefix="rotated_",
                scopes=["payments:read", "payments:write"],
                expires_at=expires_at,
            )
        )

        rotated.refresh_from_db()

        self.assertEqual(rotated.api_key, "rotated-secret")
        self.assertEqual(rotated.key_prefix, "rotated_")
        self.assertEqual(rotated.scopes, ["payments:read", "payments:write"])
        self.assertEqual(rotated.rotation_failure_count, 0)
        self.assertEqual(rotated.status, PaymentProviderApiKey.Status.ACTIVE)
        self.assertTrue(rotated.is_active)
        self.assertEqual(rotated.expires_at, expires_at)
        self.assertIsNotNone(rotated.last_rotated_at)

    def test_record_rotation_success_rejects_empty_replacement_key(self):
        api_key = self.create_active_api_key()

        with self.assertRaises(ValidationError) as error:
            (
                PaymentProviderApiKeyService
                .record_payment_provider_api_key_rotation_success(
                    api_key.pk,
                    api_key=" ",
                )
            )

        self.assert_field_error(error, "api_key")

    def test_record_rotation_failure_increments_failure_count(self):
        api_key = self.create_active_api_key(rotation_failure_count=1)

        updated = (
            PaymentProviderApiKeyService
            .record_payment_provider_api_key_rotation_failure(api_key.pk)
        )

        updated.refresh_from_db()

        self.assertEqual(updated.rotation_failure_count, 2)
        self.assertTrue(updated.is_active)

    def test_record_rotation_failure_can_deactivate_key(self):
        api_key = self.create_active_api_key()

        updated = (
            PaymentProviderApiKeyService
            .record_payment_provider_api_key_rotation_failure(
                api_key.pk,
                deactivate=True,
            )
        )

        updated.refresh_from_db()

        self.assertEqual(updated.rotation_failure_count, 1)
        self.assertFalse(updated.is_active)
        self.assertEqual(updated.status, PaymentProviderApiKey.Status.ACTIVE)

    def test_record_rotation_failure_deactivates_at_maximum_threshold(self):
        api_key = self.create_active_api_key(rotation_failure_count=2)

        updated = (
            PaymentProviderApiKeyService
            .record_payment_provider_api_key_rotation_failure(
                api_key.pk,
                maximum_failures=3,
            )
        )

        updated.refresh_from_db()

        self.assertEqual(updated.rotation_failure_count, 3)
        self.assertFalse(updated.is_active)

    def test_record_rotation_failure_does_not_deactivate_below_threshold(self):
        api_key = self.create_active_api_key(rotation_failure_count=1)

        updated = (
            PaymentProviderApiKeyService
            .record_payment_provider_api_key_rotation_failure(
                api_key.pk,
                maximum_failures=3,
            )
        )

        updated.refresh_from_db()

        self.assertEqual(updated.rotation_failure_count, 2)
        self.assertTrue(updated.is_active)

    def test_record_rotation_failure_rejects_invalid_thresholds(self):
        api_key = self.create_active_api_key()

        invalid_thresholds = (0, -1, True, False, 1.5, "3")

        for maximum_failures in invalid_thresholds:
            with self.subTest(maximum_failures=maximum_failures):
                with self.assertRaises(ValidationError) as error:
                    (
                        PaymentProviderApiKeyService
                        .record_payment_provider_api_key_rotation_failure(
                            api_key.pk,
                            maximum_failures=maximum_failures,
                        )
                    )

                self.assert_field_error(error, "maximum_failures")

    def test_record_rotation_failure_rejects_revoked_key(self):
        api_key = self.create_revoked_api_key()

        with self.assertRaises(ValidationError) as error:
            (
                PaymentProviderApiKeyService
                .record_payment_provider_api_key_rotation_failure(
                    api_key.pk,
                )
            )

        self.assert_field_error(error, "status")

    def test_reset_rotation_failures_sets_count_to_zero(self):
        api_key = self.create_api_key(rotation_failure_count=5)

        updated = (
            PaymentProviderApiKeyService
            .reset_payment_provider_api_key_rotation_failures(api_key.pk)
        )

        updated.refresh_from_db()
        self.assertEqual(updated.rotation_failure_count, 0)

    def test_reset_rotation_failures_is_idempotent(self):
        api_key = self.create_api_key(rotation_failure_count=0)

        updated = (
            PaymentProviderApiKeyService
            .reset_payment_provider_api_key_rotation_failures(api_key.pk)
        )

        self.assertEqual(updated.rotation_failure_count, 0)

    def test_update_expiration_changes_expiration(self):
        api_key = self.create_api_key(
            issued_at=timezone.now() - timedelta(days=1),
        )
        new_expiration = timezone.now() + timedelta(days=90)

        updated = (
            PaymentProviderApiKeyService
            .update_payment_provider_api_key_expiration(
                api_key.pk,
                expires_at=new_expiration,
            )
        )

        updated.refresh_from_db()
        self.assertEqual(updated.expires_at, new_expiration)

    def test_update_expiration_can_remove_expiration(self):
        api_key = self.create_api_key(
            expires_at=timezone.now() + timedelta(days=10),
        )

        updated = (
            PaymentProviderApiKeyService
            .update_payment_provider_api_key_expiration(
                api_key.pk,
                expires_at=None,
            )
        )

        updated.refresh_from_db()
        self.assertIsNone(updated.expires_at)

    def test_update_expiration_rejects_time_before_issue_time(self):
        issued_at = timezone.now()
        api_key = self.create_api_key(issued_at=issued_at)

        with self.assertRaises(ValidationError) as error:
            (
                PaymentProviderApiKeyService
                .update_payment_provider_api_key_expiration(
                    api_key.pk,
                    expires_at=issued_at - timedelta(seconds=1),
                )
            )

        self.assert_field_error(error, "expires_at")

    def test_update_expiration_rejects_expired_time_for_active_key(self):
        api_key = self.create_active_api_key()

        with self.assertRaises(ValidationError) as error:
            (
                PaymentProviderApiKeyService
                .update_payment_provider_api_key_expiration(
                    api_key.pk,
                    expires_at=timezone.now() - timedelta(seconds=1),
                )
            )

        self.assert_field_error(error, "expires_at")

    def test_delete_api_key_removes_record(self):
        api_key = self.create_api_key()
        api_key_id = api_key.pk

        result = PaymentProviderApiKeyService.delete_payment_provider_api_key(
            api_key_id,
        )

        self.assertTrue(result)
        self.assertFalse(
            PaymentProviderApiKey.objects.filter(pk=api_key_id).exists()
        )

    def test_get_api_key_returns_matching_record(self):
        api_key = self.create_api_key()

        result = PaymentProviderApiKeyService.get_payment_provider_api_key(
            api_key.pk,
        )

        self.assertEqual(result.pk, api_key.pk)

    def test_get_api_key_returns_none_for_unknown_id(self):
        result = PaymentProviderApiKeyService.get_payment_provider_api_key(
            uuid4(),
        )

        self.assertIsNone(result)

    def test_get_api_keys_for_provider_returns_only_provider_records(self):
        provider_key = self.create_api_key()
        other_key = self.create_api_key(provider=self.other_provider)

        results = PaymentProviderApiKeyService.get_payment_provider_api_keys_for_provider(
            self.provider,
        )

        result_ids = set(results.values_list("pk", flat=True))

        self.assertIn(provider_key.pk, result_ids)
        self.assertNotIn(other_key.pk, result_ids)

    def test_get_api_keys_for_provider_supports_for_update(self):
        self.create_api_key()

        queryset = (
            PaymentProviderApiKeyService
            .get_payment_provider_api_keys_for_provider(
                self.provider,
                for_update=True,
            )
        )

        self.assertTrue(queryset.query.select_for_update)

    def test_get_api_keys_for_account_delegates_to_account_selector(self):
        from unittest.mock import patch

        account_id = uuid4()

        with patch(
            (
                "core.finance.payment_providers.services.provider_credentials."
                "payment_provider_api_key_service."
                "get_payment_provider_api_key_queryset_for_account"
            )
        ) as selector:
            expected_queryset = PaymentProviderApiKey.objects.none()
            selector.return_value = expected_queryset

            result = (
                PaymentProviderApiKeyService
                .get_payment_provider_api_keys_for_account(
                    account_id,
                    for_update=True,
                )
            )

        self.assertIs(result, expected_queryset)
        selector.assert_called_once_with(account_id, for_update=True)

    def test_get_active_api_keys_delegates_filters(self):
        from unittest.mock import patch

        as_of = timezone.now()

        with patch(
            (
                "core.finance.payment_providers.services.provider_credentials."
                "payment_provider_api_key_service."
                "get_active_payment_provider_api_keys"
            )
        ) as selector:
            expected_queryset = PaymentProviderApiKey.objects.none()
            selector.return_value = expected_queryset

            result = PaymentProviderApiKeyService.get_active_payment_provider_api_keys(
                provider=self.provider,
                environment=PaymentProviderApiKey.Environment.LIVE,
                as_of=as_of,
                ordering=("name",),
                with_relations=False,
            )

        self.assertIs(result, expected_queryset)
        selector.assert_called_once_with(
            provider=self.provider,
            provider_account=None,
            environment=PaymentProviderApiKey.Environment.LIVE,
            as_of=as_of,
            ordering=("name",),
            with_relations=False,
        )

    def test_get_expired_api_keys_delegates_filters(self):
        from unittest.mock import patch

        as_of = timezone.now()

        with patch(
            (
                "core.finance.payment_providers.services.provider_credentials."
                "payment_provider_api_key_service."
                "get_expired_payment_provider_api_keys"
            )
        ) as selector:
            expected_queryset = PaymentProviderApiKey.objects.none()
            selector.return_value = expected_queryset

            result = PaymentProviderApiKeyService.get_expired_payment_provider_api_keys(
                provider=self.provider,
                environment=PaymentProviderApiKey.Environment.TEST,
                as_of=as_of,
                ordering=("created_at",),
                with_relations=False,
            )

        self.assertIs(result, expected_queryset)
        selector.assert_called_once_with(
            provider=self.provider,
            provider_account=None,
            environment=PaymentProviderApiKey.Environment.TEST,
            as_of=as_of,
            ordering=("created_at",),
            with_relations=False,
        )

    def test_get_rotation_failures_delegates_filters(self):
        from unittest.mock import patch

        with patch(
            (
                "core.finance.payment_providers.services.provider_credentials."
                "payment_provider_api_key_service."
                "get_payment_provider_api_keys_with_rotation_failures"
            )
        ) as selector:
            expected_queryset = PaymentProviderApiKey.objects.none()
            selector.return_value = expected_queryset

            result = (
                PaymentProviderApiKeyService
                .get_payment_provider_api_keys_with_rotation_failures(
                    minimum_failures=3,
                    provider=self.provider,
                    environment=PaymentProviderApiKey.Environment.LIVE,
                    ordering=("name",),
                    with_relations=False,
                )
            )

        self.assertIs(result, expected_queryset)
        selector.assert_called_once_with(
            minimum_failures=3,
            provider=self.provider,
            environment=PaymentProviderApiKey.Environment.LIVE,
            ordering=("name",),
            with_relations=False,
        )

    def test_service_mutations_persist_changes_to_database(self):
        api_key = self.create_api_key()

        PaymentProviderApiKeyService.update_payment_provider_api_key(
            api_key.pk,
            data={"name": "Persisted name"},
        )
        PaymentProviderApiKeyService.activate_payment_provider_api_key(
            api_key.pk,
        )

        persisted = PaymentProviderApiKey.objects.get(pk=api_key.pk)

        self.assertEqual(persisted.name, "Persisted name")
        self.assertTrue(persisted.is_active)
        self.assertEqual(persisted.status, PaymentProviderApiKey.Status.ACTIVE)

    def test_service_does_not_change_unrelated_api_key_records(self):
        target = self.create_api_key(name="Target key")
        unrelated = self.create_api_key(
            provider=self.other_provider,
            name="Unrelated key",
            api_key="unrelated-secret",
        )

        PaymentProviderApiKeyService.update_payment_provider_api_key(
            target.pk,
            data={"name": "Updated target"},
        )

        unrelated.refresh_from_db()

        self.assertEqual(unrelated.name, "Unrelated key")
        self.assertEqual(unrelated.api_key, "unrelated-secret")
        self.assertEqual(unrelated.provider, self.other_provider)