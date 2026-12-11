from __future__ import annotations

from datetime import timedelta
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_links.models.integrations.payment_link_integration import (
    PaymentLinkIntegration,
)
from core.finance.payment_links.services.integrations.payment_link_integration_service import (
    activate_payment_link_integration,
    clear_primary_payment_link_integration,
    create_payment_link_integration,
    deactivate_payment_link_integration,
    delete_payment_link_integration,
    extend_payment_link_integration_expiration,
    clear_payment_link_integration_expiration,
    get_or_create_payment_link_integration,
    mark_payment_link_integration_verified,
    record_payment_link_integration_failure,
    record_payment_link_integration_success,
    revoke_payment_link_integration,
    set_primary_payment_link_integration,
    update_payment_link_integration,
    update_payment_link_integration_configuration,
    update_payment_link_integration_credentials_reference,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)
from core.finance.payment_links.tests.factories.payment_link_integration_factory import (
    PaymentLinkIntegrationFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def payment_link():
    return PaymentLinkFactory()


@pytest.fixture
def integration(payment_link):
    return PaymentLinkIntegrationFactory(payment_link=payment_link)


class TestCreatePaymentLinkIntegration:
    def test_creates_integration_with_supplied_values(self, payment_link):
        created_by_id = uuid4()
        expires_at = timezone.now() + timedelta(days=30)

        integration = create_payment_link_integration(
            payment_link_id=payment_link.pk,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            name="  Primary Paystack  ",
            integration_type=PaymentLinkIntegration.IntegrationType.PAYMENT_PROCESSOR,
            external_account_id="merchant-001",
            external_reference="reference-001",
            configuration={"environment": "live"},
            credentials_reference="secrets/paystack/merchant-001",
            endpoint_url="https://api.example.com/payments",
            webhook_url="https://example.com/webhooks/paystack",
            expires_at=expires_at,
            created_by_id=created_by_id,
            metadata={"source": "dashboard"},
        )

        assert integration.pk is not None
        assert integration.payment_link_id == payment_link.pk
        assert integration.provider == PaymentLinkIntegration.Provider.PAYSTACK
        assert integration.name == "Primary Paystack"
        assert integration.external_account_id == "merchant-001"
        assert integration.external_reference == "reference-001"
        assert integration.status == PaymentLinkIntegration.Status.PENDING
        assert integration.is_enabled is True
        assert integration.is_primary is False
        assert integration.configuration == {"environment": "live"}
        assert integration.credentials_reference == (
            "secrets/paystack/merchant-001"
        )
        assert integration.endpoint_url == "https://api.example.com/payments"
        assert integration.webhook_url == "https://example.com/webhooks/paystack"
        assert integration.expires_at == expires_at
        assert integration.created_by_id == created_by_id
        assert integration.metadata == {"source": "dashboard"}

    def test_uses_defaults_for_optional_values(self, payment_link):
        integration = create_payment_link_integration(
            payment_link_id=payment_link.pk,
            provider=PaymentLinkIntegration.Provider.STRIPE,
            name="Stripe",
        )

        assert integration.integration_type == (
            PaymentLinkIntegration.IntegrationType.PAYMENT_PROCESSOR
        )
        assert integration.external_account_id == ""
        assert integration.external_reference == ""
        assert integration.status == PaymentLinkIntegration.Status.PENDING
        assert integration.is_enabled is True
        assert integration.is_primary is False
        assert integration.configuration == {}
        assert integration.credentials_reference == ""
        assert integration.endpoint_url == ""
        assert integration.webhook_url == ""
        assert integration.expires_at is None
        assert integration.created_by_id is None
        assert integration.metadata == {}

    def test_strips_integration_name(self, payment_link):
        integration = create_payment_link_integration(
            payment_link_id=payment_link.pk,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            name="  Paystack Integration  ",
        )

        assert integration.name == "Paystack Integration"

    def test_rejects_missing_payment_link_id(self):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_integration(
                payment_link_id="",
                provider=PaymentLinkIntegration.Provider.PAYSTACK,
                name="Paystack",
            )

        assert "payment_link_id" in exc_info.value.message_dict

    def test_rejects_missing_name(self, payment_link):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_integration(
                payment_link_id=payment_link.pk,
                provider=PaymentLinkIntegration.Provider.PAYSTACK,
                name="   ",
            )

        assert "name" in exc_info.value.message_dict

    @pytest.mark.parametrize("configuration", ["invalid", [], 1, None])
    def test_rejects_non_dictionary_configuration_when_supplied(
        self,
        payment_link,
        configuration,
    ):
        if configuration is None:
            pytest.skip("None means use the service default.")

        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_integration(
                payment_link_id=payment_link.pk,
                provider=PaymentLinkIntegration.Provider.PAYSTACK,
                name="Paystack",
                configuration=configuration,
            )

        assert "configuration" in exc_info.value.message_dict

    @pytest.mark.parametrize("metadata", ["invalid", [], 1])
    def test_rejects_non_dictionary_metadata(self, payment_link, metadata):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_integration(
                payment_link_id=payment_link.pk,
                provider=PaymentLinkIntegration.Provider.PAYSTACK,
                name="Paystack",
                metadata=metadata,
            )

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_invalid_provider_choice(self, payment_link):
        with pytest.raises(ValidationError):
            create_payment_link_integration(
                payment_link_id=payment_link.pk,
                provider="unknown-provider",
                name="Unknown",
            )

    def test_rejects_active_status_without_activation_timestamp(
        self,
        payment_link,
    ):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_integration(
                payment_link_id=payment_link.pk,
                provider=PaymentLinkIntegration.Provider.PAYSTACK,
                name="Paystack",
                status=PaymentLinkIntegration.Status.ACTIVE,
            )

        assert "activated_at" in exc_info.value.message_dict

    def test_rejects_revoked_status_without_revocation_timestamp(
        self,
        payment_link,
    ):
        with pytest.raises(ValidationError) as exc_info:
            create_payment_link_integration(
                payment_link_id=payment_link.pk,
                provider=PaymentLinkIntegration.Provider.PAYSTACK,
                name="Paystack",
                status=PaymentLinkIntegration.Status.REVOKED,
            )

        assert "revoked_at" in exc_info.value.message_dict

    def test_demotes_existing_primary_for_same_link_and_provider(
        self,
        payment_link,
    ):
        existing = PaymentLinkIntegrationFactory(
            payment_link=payment_link,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            is_primary=True,
        )

        new_primary = create_payment_link_integration(
            payment_link_id=payment_link.pk,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            name="New primary",
            is_primary=True,
        )

        existing.refresh_from_db()

        assert new_primary.is_primary is True
        assert existing.is_primary is False

    def test_does_not_demote_primary_for_another_provider(self, payment_link):
        existing = PaymentLinkIntegrationFactory(
            payment_link=payment_link,
            provider=PaymentLinkIntegration.Provider.STRIPE,
            is_primary=True,
        )

        create_payment_link_integration(
            payment_link_id=payment_link.pk,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            name="Paystack primary",
            is_primary=True,
        )

        existing.refresh_from_db()

        assert existing.is_primary is True

    def test_does_not_demote_primary_on_another_payment_link(
        self,
        payment_link,
    ):
        other_payment_link = PaymentLinkFactory()
        existing = PaymentLinkIntegrationFactory(
            payment_link=other_payment_link,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            is_primary=True,
        )

        create_payment_link_integration(
            payment_link_id=payment_link.pk,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            name="Paystack primary",
            is_primary=True,
        )

        existing.refresh_from_db()

        assert existing.is_primary is True

    def test_rejects_duplicate_nonempty_external_account(
        self,
        payment_link,
    ):
        PaymentLinkIntegrationFactory(
            payment_link=payment_link,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            external_account_id="merchant-001",
        )

        with pytest.raises(ValidationError):
            create_payment_link_integration(
                payment_link_id=payment_link.pk,
                provider=PaymentLinkIntegration.Provider.PAYSTACK,
                name="Duplicate",
                external_account_id="merchant-001",
            )

    def test_allows_multiple_empty_external_account_ids(self, payment_link):
        first = create_payment_link_integration(
            payment_link_id=payment_link.pk,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            name="First",
        )
        second = create_payment_link_integration(
            payment_link_id=payment_link.pk,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            name="Second",
        )

        assert first.pk != second.pk


class TestUpdatePaymentLinkIntegration:
    def test_updates_allowed_fields(self, integration):
        created_by_id = uuid4()
        expires_at = timezone.now() + timedelta(days=60)
        changes = {
            "provider": PaymentLinkIntegration.Provider.STRIPE,
            "integration_type": PaymentLinkIntegration.IntegrationType.ACCOUNTING,
            "name": "  Updated Integration  ",
            "external_account_id": "updated-account",
            "external_reference": "updated-reference",
            "is_enabled": False,
            "configuration": {"mode": "test"},
            "credentials_reference": "secrets/updated",
            "endpoint_url": "https://api.updated.example.com",
            "webhook_url": "https://updated.example.com/webhook",
            "expires_at": expires_at,
            "created_by_id": created_by_id,
            "metadata": {"updated": True},
        }

        updated = update_payment_link_integration(
            integration.pk,
            data=changes,
        )

        assert updated.pk == integration.pk
        assert updated.provider == PaymentLinkIntegration.Provider.STRIPE
        assert updated.integration_type == (
            PaymentLinkIntegration.IntegrationType.ACCOUNTING
        )
        assert updated.name == "Updated Integration"
        assert updated.external_account_id == "updated-account"
        assert updated.external_reference == "updated-reference"
        assert updated.is_enabled is False
        assert updated.configuration == {"mode": "test"}
        assert updated.credentials_reference == "secrets/updated"
        assert updated.endpoint_url == "https://api.updated.example.com"
        assert updated.webhook_url == "https://updated.example.com/webhook"
        assert updated.expires_at == expires_at
        assert updated.created_by_id == created_by_id
        assert updated.metadata == {"updated": True}

    def test_persists_changes_to_database(self, integration):
        updated = update_payment_link_integration(
            integration.pk,
            data={"name": "Persisted name"},
        )

        integration.refresh_from_db()

        assert integration.name == "Persisted name"
        assert updated.name == "Persisted name"

    def test_strips_updated_name(self, integration):
        updated = update_payment_link_integration(
            integration.pk,
            data={"name": "  Clean name  "},
        )

        assert updated.name == "Clean name"

    def test_rejects_non_mapping_payload(self, integration):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_link_integration(
                integration.pk,
                data=None,
            )

        assert "data" in exc_info.value.message_dict

    def test_rejects_unsupported_fields(self, integration):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_link_integration(
                integration.pk,
                data={"last_error": "not allowed"},
            )

        assert "fields" in exc_info.value.message_dict

    def test_rejects_empty_update(self, integration):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_link_integration(
                integration.pk,
                data={},
            )

        assert "data" in exc_info.value.message_dict

    @pytest.mark.parametrize("name", ["", "   ", None, 123])
    def test_rejects_invalid_name(self, integration, name):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_link_integration(
                integration.pk,
                data={"name": name},
            )

        assert "name" in exc_info.value.message_dict

    @pytest.mark.parametrize("field", ["configuration", "metadata"])
    @pytest.mark.parametrize("value", ["invalid", [], 1, None])
    def test_rejects_non_dictionary_json_fields(
        self,
        integration,
        field,
        value,
    ):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_link_integration(
                integration.pk,
                data={field: value},
            )

        assert field in exc_info.value.message_dict

    def test_rejects_update_for_missing_integration(self):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_link_integration(
                uuid4(),
                data={"name": "Updated"},
            )

        assert "integration" in exc_info.value.message_dict

    def test_can_move_integration_to_another_payment_link(self, integration):
        other_payment_link = PaymentLinkFactory()

        updated = update_payment_link_integration(
            integration.pk,
            data={"payment_link": other_payment_link},
        )

        assert updated.payment_link_id == other_payment_link.pk

    def test_demotes_existing_primary_when_becoming_primary(
        self,
        integration,
        payment_link,
    ):
        existing_primary = PaymentLinkIntegrationFactory(
            payment_link=payment_link,
            provider=integration.provider,
            is_primary=True,
        )

        updated = update_payment_link_integration(
            integration.pk,
            data={"is_primary": True},
        )

        existing_primary.refresh_from_db()

        assert updated.is_primary is True
        assert existing_primary.is_primary is False

    def test_demotes_primary_for_new_provider_and_clears_old_group(
        self,
        payment_link,
    ):
        integration = PaymentLinkIntegrationFactory(
            payment_link=payment_link,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            is_primary=True,
        )
        old_group_primary = PaymentLinkIntegrationFactory(
            payment_link=payment_link,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            is_primary=True,
        )
        new_group_primary = PaymentLinkIntegrationFactory(
            payment_link=payment_link,
            provider=PaymentLinkIntegration.Provider.STRIPE,
            is_primary=True,
        )

        updated = update_payment_link_integration(
            integration.pk,
            data={
                "provider": PaymentLinkIntegration.Provider.STRIPE,
                "is_primary": True,
            },
        )

        old_group_primary.refresh_from_db()
        new_group_primary.refresh_from_db()

        assert updated.provider == PaymentLinkIntegration.Provider.STRIPE
        assert updated.is_primary is True
        assert old_group_primary.is_primary is False
        assert new_group_primary.is_primary is False

    def test_rejects_duplicate_external_account_after_update(
        self,
        integration,
        payment_link,
    ):
        PaymentLinkIntegrationFactory(
            payment_link=payment_link,
            provider=integration.provider,
            external_account_id="existing-account",
        )

        with pytest.raises(ValidationError):
            update_payment_link_integration(
                integration.pk,
                data={"external_account_id": "existing-account"},
            )

    def test_failed_update_does_not_persist_invalid_changes(self, integration):
        original_name = integration.name

        with pytest.raises(ValidationError):
            update_payment_link_integration(
                integration.pk,
                data={
                    "name": "Changed name",
                    "status": PaymentLinkIntegration.Status.ACTIVE,
                },
            )

        integration.refresh_from_db()

        assert integration.name == original_name
        assert integration.status == PaymentLinkIntegration.Status.PENDING


class TestDeletePaymentLinkIntegration:
    def test_deletes_existing_integration(self, integration):
        integration_id = integration.pk

        result = delete_payment_link_integration(integration_id)

        assert result is None
        assert not PaymentLinkIntegration.objects.filter(
            pk=integration_id
        ).exists()

    def test_raises_validation_error_for_missing_integration(self):
        with pytest.raises(ValidationError) as exc_info:
            delete_payment_link_integration(uuid4())

        assert "integration" in exc_info.value.message_dict


class TestIntegrationLifecycleServices:
    def test_activate_sets_active_state_and_persists(self, integration):
        timestamp = timezone.now()
        integration.status = PaymentLinkIntegration.Status.REVOKED
        integration.revoked_at = timestamp - timedelta(days=1)
        integration.is_enabled = False
        integration.save()

        activated = activate_payment_link_integration(
            integration.pk,
            activated_at=timestamp,
        )

        integration.refresh_from_db()

        assert activated.status == PaymentLinkIntegration.Status.ACTIVE
        assert activated.activated_at == timestamp
        assert activated.revoked_at is None
        assert activated.is_enabled is True
        assert integration.status == PaymentLinkIntegration.Status.ACTIVE
        assert integration.activated_at == timestamp
        assert integration.revoked_at is None
        assert integration.is_enabled is True

    def test_activate_uses_current_time_when_timestamp_omitted(self, integration):
        activated = activate_payment_link_integration(integration.pk)

        assert activated.status == PaymentLinkIntegration.Status.ACTIVE
        assert activated.activated_at is not None
        assert activated.is_enabled is True

    def test_cannot_activate_expired_integration(self, integration):
        integration.expires_at = timezone.now() - timedelta(seconds=1)
        integration.save(update_fields=["expires_at"])

        with pytest.raises(ValidationError) as exc_info:
            activate_payment_link_integration(integration.pk)

        assert "integration" in exc_info.value.message_dict

        integration.refresh_from_db()
        assert integration.status == PaymentLinkIntegration.Status.PENDING

    def test_activate_raises_for_missing_integration(self):
        with pytest.raises(ValidationError):
            activate_payment_link_integration(uuid4())

    def test_deactivate_disables_without_changing_status_or_credentials(
        self,
        integration,
    ):
        integration.status = PaymentLinkIntegration.Status.ACTIVE
        integration.activated_at = timezone.now()
        integration.credentials_reference = "secrets/provider/account"
        integration.save()

        deactivated = deactivate_payment_link_integration(integration.pk)

        integration.refresh_from_db()

        assert deactivated.is_enabled is False
        assert deactivated.status == PaymentLinkIntegration.Status.ACTIVE
        assert deactivated.credentials_reference == "secrets/provider/account"
        assert integration.is_enabled is False
        assert integration.status == PaymentLinkIntegration.Status.ACTIVE

    def test_deactivate_raises_for_missing_integration(self):
        with pytest.raises(ValidationError):
            deactivate_payment_link_integration(uuid4())

    def test_revoke_sets_revoked_state_and_persists(self, integration):
        timestamp = timezone.now()

        revoked = revoke_payment_link_integration(
            integration.pk,
            revoked_at=timestamp,
        )

        integration.refresh_from_db()

        assert revoked.status == PaymentLinkIntegration.Status.REVOKED
        assert revoked.revoked_at == timestamp
        assert revoked.is_enabled is False
        assert integration.status == PaymentLinkIntegration.Status.REVOKED
        assert integration.revoked_at == timestamp
        assert integration.is_enabled is False

    def test_revoke_uses_current_time_when_timestamp_omitted(self, integration):
        revoked = revoke_payment_link_integration(integration.pk)

        assert revoked.status == PaymentLinkIntegration.Status.REVOKED
        assert revoked.revoked_at is not None
        assert revoked.is_enabled is False

    def test_revoke_raises_for_missing_integration(self):
        with pytest.raises(ValidationError):
            revoke_payment_link_integration(uuid4())


class TestPrimaryIntegrationServices:
    def test_set_primary_demotes_existing_primary(self, payment_link):
        existing_primary = PaymentLinkIntegrationFactory(
            payment_link=payment_link,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            is_primary=True,
        )
        integration = PaymentLinkIntegrationFactory(
            payment_link=payment_link,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            is_primary=False,
        )

        updated = set_primary_payment_link_integration(integration.pk)

        existing_primary.refresh_from_db()

        assert updated.is_primary is True
        assert existing_primary.is_primary is False

    def test_set_primary_does_not_affect_other_provider(self, payment_link):
        other_provider_primary = PaymentLinkIntegrationFactory(
            payment_link=payment_link,
            provider=PaymentLinkIntegration.Provider.STRIPE,
            is_primary=True,
        )
        integration = PaymentLinkIntegrationFactory(
            payment_link=payment_link,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
        )

        set_primary_payment_link_integration(integration.pk)

        other_provider_primary.refresh_from_db()

        assert other_provider_primary.is_primary is True

    def test_set_primary_raises_for_missing_integration(self):
        with pytest.raises(ValidationError):
            set_primary_payment_link_integration(uuid4())

    def test_clear_primary_removes_primary_designation(self, integration):
        integration.is_primary = True
        integration.save(update_fields=["is_primary"])

        updated = clear_primary_payment_link_integration(integration.pk)

        integration.refresh_from_db()

        assert updated.is_primary is False
        assert integration.is_primary is False

    def test_clear_primary_is_safe_when_not_primary(self, integration):
        updated = clear_primary_payment_link_integration(integration.pk)

        assert updated.is_primary is False

    def test_clear_primary_raises_for_missing_integration(self):
        with pytest.raises(ValidationError):
            clear_primary_payment_link_integration(uuid4())


class TestIntegrationActivityServices:
    def test_record_success_sets_timestamp_and_clears_error(self, integration):
        timestamp = timezone.now()
        integration.last_error = "Previous failure"
        integration.save(update_fields=["last_error"])

        updated = record_payment_link_integration_success(
            integration.pk,
            occurred_at=timestamp,
        )

        integration.refresh_from_db()

        assert updated.last_success_at == timestamp
        assert updated.last_error == ""
        assert integration.last_success_at == timestamp
        assert integration.last_error == ""

    def test_record_success_uses_current_time_when_omitted(self, integration):
        updated = record_payment_link_integration_success(integration.pk)

        assert updated.last_success_at is not None

    def test_record_success_raises_for_missing_integration(self):
        with pytest.raises(ValidationError):
            record_payment_link_integration_success(uuid4())

    def test_record_failure_sets_timestamp_and_error(self, integration):
        timestamp = timezone.now()

        updated = record_payment_link_integration_failure(
            integration.pk,
            "Provider request timed out",
            occurred_at=timestamp,
        )

        integration.refresh_from_db()

        assert updated.last_failure_at == timestamp
        assert updated.last_error == "Provider request timed out"
        assert integration.last_failure_at == timestamp
        assert integration.last_error == "Provider request timed out"

    def test_record_failure_converts_error_to_string(self, integration):
        updated = record_payment_link_integration_failure(
            integration.pk,
            503,
        )

        assert updated.last_error == "503"

    def test_record_failure_uses_current_time_when_omitted(self, integration):
        updated = record_payment_link_integration_failure(
            integration.pk,
            "Temporary failure",
        )

        assert updated.last_failure_at is not None

    @pytest.mark.parametrize("error", [None, "", "   "])
    def test_record_failure_rejects_empty_error(self, integration, error):
        with pytest.raises(ValidationError) as exc_info:
            record_payment_link_integration_failure(
                integration.pk,
                error,
            )

        assert "error" in exc_info.value.message_dict

    def test_record_failure_raises_for_missing_integration(self):
        with pytest.raises(ValidationError):
            record_payment_link_integration_failure(
                uuid4(),
                "Failure",
            )

    def test_mark_verified_sets_timestamp_and_persists(self, integration):
        timestamp = timezone.now()

        updated = mark_payment_link_integration_verified(
            integration.pk,
            verified_at=timestamp,
        )

        integration.refresh_from_db()

        assert updated.last_verified_at == timestamp
        assert integration.last_verified_at == timestamp

    def test_mark_verified_uses_current_time_when_omitted(self, integration):
        updated = mark_payment_link_integration_verified(integration.pk)

        assert updated.last_verified_at is not None

    def test_mark_verified_raises_for_missing_integration(self):
        with pytest.raises(ValidationError):
            mark_payment_link_integration_verified(uuid4())


class TestIntegrationConfigurationServices:
    def test_update_configuration_replaces_existing_configuration(
        self,
        integration,
    ):
        updated = update_payment_link_integration_configuration(
            integration.pk,
            configuration={"environment": "production", "region": "ng"},
        )

        integration.refresh_from_db()

        assert updated.configuration == {
            "environment": "production",
            "region": "ng",
        }
        assert integration.configuration == {
            "environment": "production",
            "region": "ng",
        }

    @pytest.mark.parametrize("configuration", ["invalid", [], 1, None])
    def test_update_configuration_rejects_non_dictionary(
        self,
        integration,
        configuration,
    ):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_link_integration_configuration(
                integration.pk,
                configuration=configuration,
            )

        assert "configuration" in exc_info.value.message_dict

    def test_update_configuration_raises_for_missing_integration(self):
        with pytest.raises(ValidationError):
            update_payment_link_integration_configuration(
                uuid4(),
                configuration={"mode": "live"},
            )

    def test_update_credentials_reference(self, integration):
        updated = update_payment_link_integration_credentials_reference(
            integration.pk,
            credentials_reference="secret-store/paystack/merchant",
        )

        integration.refresh_from_db()

        assert updated.credentials_reference == (
            "secret-store/paystack/merchant"
        )
        assert integration.credentials_reference == (
            "secret-store/paystack/merchant"
        )

    def test_credentials_reference_can_be_cleared(self, integration):
        updated = update_payment_link_integration_credentials_reference(
            integration.pk,
            credentials_reference="",
        )

        assert updated.credentials_reference == ""

    def test_credentials_reference_rejects_non_string(self, integration):
        with pytest.raises(ValidationError) as exc_info:
            update_payment_link_integration_credentials_reference(
                integration.pk,
                credentials_reference=None,
            )

        assert "credentials_reference" in exc_info.value.message_dict

    def test_update_credentials_reference_raises_for_missing_integration(self):
        with pytest.raises(ValidationError):
            update_payment_link_integration_credentials_reference(
                uuid4(),
                credentials_reference="secret-store/reference",
            )


class TestIntegrationExpirationServices:
    def test_extend_expiration_sets_future_timestamp(self, integration):
        expires_at = timezone.now() + timedelta(days=45)

        updated = extend_payment_link_integration_expiration(
            integration.pk,
            expires_at=expires_at,
        )

        integration.refresh_from_db()

        assert updated.expires_at == expires_at
        assert integration.expires_at == expires_at

    def test_extend_expiration_rejects_timestamp_in_the_past(self, integration):
        with pytest.raises(ValidationError) as exc_info:
            extend_payment_link_integration_expiration(
                integration.pk,
                expires_at=timezone.now() - timedelta(seconds=1),
            )

        assert "expires_at" in exc_info.value.message_dict

    def test_extend_expiration_rejects_timestamp_equal_to_now(self, integration):
        timestamp = timezone.now()

        with pytest.raises(ValidationError) as exc_info:
            extend_payment_link_integration_expiration(
                integration.pk,
                expires_at=timestamp,
            )

        assert "expires_at" in exc_info.value.message_dict

    def test_extend_expiration_allows_clearing_expiration(self, integration):
        integration.expires_at = timezone.now() + timedelta(days=5)
        integration.save(update_fields=["expires_at"])

        updated = extend_payment_link_integration_expiration(
            integration.pk,
            expires_at=None,
        )

        assert updated.expires_at is None

    def test_extend_expiration_raises_for_missing_integration(self):
        with pytest.raises(ValidationError):
            extend_payment_link_integration_expiration(
                uuid4(),
                expires_at=timezone.now() + timedelta(days=1),
            )

    def test_clear_expiration_removes_timestamp(self, integration):
        integration.expires_at = timezone.now() + timedelta(days=5)
        integration.save(update_fields=["expires_at"])

        updated = clear_payment_link_integration_expiration(integration.pk)

        integration.refresh_from_db()

        assert updated.expires_at is None
        assert integration.expires_at is None

    def test_clear_expiration_raises_for_missing_integration(self):
        with pytest.raises(ValidationError):
            clear_payment_link_integration_expiration(uuid4())


class TestGetOrCreatePaymentLinkIntegration:
    def test_creates_integration_when_account_does_not_exist(self, payment_link):
        integration, created = get_or_create_payment_link_integration(
            payment_link_id=payment_link.pk,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            name="Paystack merchant",
            external_account_id="merchant-001",
            defaults={
                "external_reference": "reference-001",
                "configuration": {"environment": "live"},
                "credentials_reference": "secrets/paystack",
                "metadata": {"source": "api"},
            },
        )

        assert created is True
        assert integration.payment_link_id == payment_link.pk
        assert integration.provider == PaymentLinkIntegration.Provider.PAYSTACK
        assert integration.name == "Paystack merchant"
        assert integration.external_account_id == "merchant-001"
        assert integration.external_reference == "reference-001"
        assert integration.configuration == {"environment": "live"}
        assert integration.credentials_reference == "secrets/paystack"
        assert integration.metadata == {"source": "api"}

    def test_returns_existing_integration_without_creating_duplicate(
        self,
        payment_link,
    ):
        existing = PaymentLinkIntegrationFactory(
            payment_link=payment_link,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            external_account_id="merchant-001",
            name="Existing integration",
        )

        result, created = get_or_create_payment_link_integration(
            payment_link_id=payment_link.pk,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            name="New integration",
            external_account_id="merchant-001",
        )

        assert created is False
        assert result.pk == existing.pk
        assert result.name == "Existing integration"
        assert PaymentLinkIntegration.objects.filter(
            payment_link=payment_link,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            external_account_id="merchant-001",
        ).count() == 1

    def test_existing_record_is_not_modified_by_defaults(self, payment_link):
        existing = PaymentLinkIntegrationFactory(
            payment_link=payment_link,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            external_account_id="merchant-001",
            name="Existing integration",
            configuration={"environment": "test"},
        )

        result, created = get_or_create_payment_link_integration(
            payment_link_id=payment_link.pk,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            name="Replacement name",
            external_account_id="merchant-001",
            defaults={
                "configuration": {"environment": "live"},
            },
        )

        existing.refresh_from_db()

        assert created is False
        assert result.pk == existing.pk
        assert existing.name == "Existing integration"
        assert existing.configuration == {"environment": "test"}

    def test_defaults_are_applied_when_creating(self, payment_link):
        expires_at = timezone.now() + timedelta(days=20)
        created_by_id = uuid4()

        integration, created = get_or_create_payment_link_integration(
            payment_link_id=payment_link.pk,
            provider=PaymentLinkIntegration.Provider.STRIPE,
            name="Stripe",
            external_account_id="stripe-account-001",
            defaults={
                "integration_type": PaymentLinkIntegration.IntegrationType.ACCOUNTING,
                "external_reference": "stripe-ref",
                "is_enabled": False,
                "is_primary": True,
                "configuration": {"region": "eu"},
                "credentials_reference": "secrets/stripe",
                "endpoint_url": "https://api.stripe.example.com",
                "webhook_url": "https://example.com/stripe/webhook",
                "expires_at": expires_at,
                "created_by_id": created_by_id,
                "metadata": {"created_via": "service"},
            },
        )

        assert created is True
        assert integration.integration_type == (
            PaymentLinkIntegration.IntegrationType.ACCOUNTING
        )
        assert integration.external_reference == "stripe-ref"
        assert integration.is_enabled is False
        assert integration.is_primary is True
        assert integration.configuration == {"region": "eu"}
        assert integration.credentials_reference == "secrets/stripe"
        assert integration.endpoint_url == "https://api.stripe.example.com"
        assert integration.webhook_url == "https://example.com/stripe/webhook"
        assert integration.expires_at == expires_at
        assert integration.created_by_id == created_by_id
        assert integration.metadata == {"created_via": "service"}

    def test_requires_external_account_id(self, payment_link):
        with pytest.raises(ValidationError) as exc_info:
            get_or_create_payment_link_integration(
                payment_link_id=payment_link.pk,
                provider=PaymentLinkIntegration.Provider.PAYSTACK,
                name="Paystack",
                external_account_id="",
            )

        assert "external_account_id" in exc_info.value.message_dict

    def test_rejects_unsupported_default_fields(self, payment_link):
        with pytest.raises(ValidationError) as exc_info:
            get_or_create_payment_link_integration(
                payment_link_id=payment_link.pk,
                provider=PaymentLinkIntegration.Provider.PAYSTACK,
                name="Paystack",
                external_account_id="merchant-001",
                defaults={"last_error": "not allowed"},
            )

        assert "fields" in exc_info.value.message_dict

    def test_rejects_non_mapping_defaults(self, payment_link):
        with pytest.raises(ValidationError) as exc_info:
            get_or_create_payment_link_integration(
                payment_link_id=payment_link.pk,
                provider=PaymentLinkIntegration.Provider.PAYSTACK,
                name="Paystack",
                external_account_id="merchant-001",
                defaults="invalid",
            )

        assert "data" in exc_info.value.message_dict

    def test_empty_defaults_are_supported(self, payment_link):
        integration, created = get_or_create_payment_link_integration(
            payment_link_id=payment_link.pk,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            name="Paystack",
            external_account_id="merchant-001",
            defaults={},
        )

        assert created is True
        assert integration.configuration == {}

    def test_same_account_identifier_is_scoped_to_payment_link(
        self,
        payment_link,
    ):
        other_payment_link = PaymentLinkFactory()
        other_integration = PaymentLinkIntegrationFactory(
            payment_link=other_payment_link,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            external_account_id="merchant-001",
        )

        integration, created = get_or_create_payment_link_integration(
            payment_link_id=payment_link.pk,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            name="Local integration",
            external_account_id="merchant-001",
        )

        assert created is True
        assert integration.payment_link_id == payment_link.pk
        assert integration.pk != other_integration.pk

    def test_same_account_identifier_is_scoped_to_provider(self, payment_link):
        other_provider_integration = PaymentLinkIntegrationFactory(
            payment_link=payment_link,
            provider=PaymentLinkIntegration.Provider.STRIPE,
            external_account_id="account-001",
        )

        integration, created = get_or_create_payment_link_integration(
            payment_link_id=payment_link.pk,
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
            name="Paystack integration",
            external_account_id="account-001",
        )

        assert created is True
        assert integration.provider == PaymentLinkIntegration.Provider.PAYSTACK
        assert integration.pk != other_provider_integration.pk

    def test_rejects_invalid_creation_defaults(self, payment_link):
        with pytest.raises(ValidationError):
            get_or_create_payment_link_integration(
                payment_link_id=payment_link.pk,
                provider=PaymentLinkIntegration.Provider.PAYSTACK,
                name="Paystack",
                external_account_id="merchant-001",
                defaults={"configuration": "invalid"},
            )