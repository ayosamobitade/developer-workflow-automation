from __future__ import annotations

import uuid
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_links.models.integrations.payment_link_integration import (
    PaymentLinkIntegration,
)
from core.finance.payment_links.tests.factories.payment_link_integration_factory import (
    PaymentLinkIntegrationFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentLinkIntegrationFactory:
    def test_factory_creates_valid_integration(self):
        integration = PaymentLinkIntegrationFactory()

        assert isinstance(integration, PaymentLinkIntegration)
        assert isinstance(integration.pk, uuid.UUID)
        assert integration.payment_link_id is not None
        assert integration.provider == PaymentLinkIntegration.Provider.PAYSTACK
        assert integration.status == PaymentLinkIntegration.Status.PENDING

    def test_factory_generates_unique_external_account_ids(self):
        first = PaymentLinkIntegrationFactory()
        second = PaymentLinkIntegrationFactory(
            payment_link=first.payment_link
        )

        assert first.external_account_id
        assert second.external_account_id
        assert first.external_account_id != second.external_account_id

    def test_factory_active_trait_sets_activation_timestamp(self):
        integration = PaymentLinkIntegrationFactory(active=True)

        assert integration.status == PaymentLinkIntegration.Status.ACTIVE
        assert integration.activated_at is not None
        assert integration.is_enabled is True

    def test_factory_revoked_trait_sets_revocation_timestamp(self):
        integration = PaymentLinkIntegrationFactory(revoked=True)

        assert integration.status == PaymentLinkIntegration.Status.REVOKED
        assert integration.revoked_at is not None
        assert integration.is_enabled is False

    def test_factory_expired_trait_creates_past_expiration(self):
        integration = PaymentLinkIntegrationFactory(expired=True)

        assert integration.expires_at < timezone.now()
        assert integration.is_expired is True


class TestPaymentLinkIntegrationModel:
    def test_model_uses_expected_database_table(self):
        assert PaymentLinkIntegration._meta.db_table == (
            "finance_payment_link_integrations"
        )

    def test_model_uses_uuid_primary_key(self):
        integration = PaymentLinkIntegrationFactory()

        assert isinstance(integration.pk, uuid.UUID)

    def test_string_representation_includes_name_and_provider(self):
        integration = PaymentLinkIntegrationFactory()

        assert str(integration) == (
            f"{integration.name} ({integration.get_provider_display()})"
        )

    def test_integration_is_related_to_payment_link(self):
        integration = PaymentLinkIntegrationFactory()

        assert integration.payment_link.integrations.filter(
            pk=integration.pk
        ).exists()

    def test_payment_link_deletion_cascades_to_integrations(self):
        integration = PaymentLinkIntegrationFactory()
        payment_link = integration.payment_link
        integration_id = integration.pk

        payment_link.delete()

        assert not PaymentLinkIntegration.objects.filter(
            pk=integration_id
        ).exists()

    def test_default_model_field_values(self):
        integration = PaymentLinkIntegrationFactory()

        assert integration.integration_type == (
            PaymentLinkIntegration.IntegrationType.PAYMENT_PROCESSOR
        )
        assert integration.status == PaymentLinkIntegration.Status.PENDING
        assert integration.is_enabled is True
        assert integration.is_primary is False

    def test_json_fields_have_independent_values(self):
        first = PaymentLinkIntegrationFactory()
        second = PaymentLinkIntegrationFactory()

        first.configuration["custom"] = "value"
        first.metadata["source"] = "test"

        assert "custom" not in second.configuration
        assert "source" not in second.metadata

    def test_all_provider_choices_are_available(self):
        expected = {
            "paystack",
            "flutterwave",
            "stripe",
            "monnify",
            "remita",
            "square",
            "custom",
        }

        actual = {
            value
            for value, _label in PaymentLinkIntegration.Provider.choices
        }

        assert actual == expected

    def test_all_integration_type_choices_are_available(self):
        expected = {
            "payment_processor",
            "accounting",
            "crm",
            "erp",
            "notification",
            "analytics",
            "webhook",
            "other",
        }

        actual = {
            value
            for value, _label in PaymentLinkIntegration.IntegrationType.choices
        }

        assert actual == expected

    def test_all_status_choices_are_available(self):
        expected = {
            "pending",
            "active",
            "inactive",
            "failed",
            "revoked",
        }

        actual = {
            value
            for value, _label in PaymentLinkIntegration.Status.choices
        }

        assert actual == expected

    def test_model_orders_records_newest_first(self):
        older = PaymentLinkIntegrationFactory()
        newer = PaymentLinkIntegrationFactory()

        integrations = list(PaymentLinkIntegration.objects.all())

        assert integrations.index(newer) < integrations.index(older)

    def test_created_and_updated_timestamps_are_populated(self):
        integration = PaymentLinkIntegrationFactory()

        assert integration.created_at is not None
        assert integration.updated_at is not None

    def test_created_by_id_is_optional(self):
        integration = PaymentLinkIntegrationFactory(created_by_id=None)

        assert integration.created_by_id is None

    def test_optional_urls_can_be_empty(self):
        integration = PaymentLinkIntegrationFactory(
            endpoint_url="",
            webhook_url="",
        )

        assert integration.endpoint_url == ""
        assert integration.webhook_url == ""


class TestPaymentLinkIntegrationConstraints:
    def test_duplicate_nonempty_provider_account_is_rejected(self):
        first = PaymentLinkIntegrationFactory(
            external_account_id="shared-account",
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkIntegrationFactory(
                    payment_link=first.payment_link,
                    external_account_id="shared-account",
                    provider=PaymentLinkIntegration.Provider.PAYSTACK,
                )

    def test_same_account_can_be_used_by_different_providers(self):
        integration = PaymentLinkIntegrationFactory(
            external_account_id="shared-account",
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
        )

        other = PaymentLinkIntegrationFactory(
            payment_link=integration.payment_link,
            external_account_id="shared-account",
            provider=PaymentLinkIntegration.Provider.FLUTTERWAVE,
        )

        assert other.pk is not None

    def test_same_provider_account_can_be_used_by_different_payment_links(self):
        first = PaymentLinkIntegrationFactory(
            external_account_id="shared-account",
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
        )
        second = PaymentLinkIntegrationFactory(
            external_account_id="shared-account",
            provider=PaymentLinkIntegration.Provider.PAYSTACK,
        )

        assert first.payment_link_id != second.payment_link_id

    def test_empty_external_account_ids_are_not_unique_constrained(self):
        integration = PaymentLinkIntegrationFactory(
            external_account_id="",
        )

        another = PaymentLinkIntegrationFactory(
            payment_link=integration.payment_link,
            provider=integration.provider,
            external_account_id="",
        )

        assert another.pk is not None

    def test_active_status_requires_activation_timestamp_at_database_level(self):
        integration = PaymentLinkIntegrationFactory.build(
            status=PaymentLinkIntegration.Status.ACTIVE,
            activated_at=None,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                integration.save()

    def test_revoked_status_requires_revocation_timestamp_at_database_level(self):
        integration = PaymentLinkIntegrationFactory.build(
            status=PaymentLinkIntegration.Status.REVOKED,
            revoked_at=None,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                integration.save()

    def test_active_status_with_activation_timestamp_is_persisted(self):
        integration = PaymentLinkIntegrationFactory(active=True)

        integration.refresh_from_db()

        assert integration.status == PaymentLinkIntegration.Status.ACTIVE
        assert integration.activated_at is not None

    def test_revoked_status_with_revocation_timestamp_is_persisted(self):
        integration = PaymentLinkIntegrationFactory(revoked=True)

        integration.refresh_from_db()

        assert integration.status == PaymentLinkIntegration.Status.REVOKED
        assert integration.revoked_at is not None


class TestPaymentLinkIntegrationValidation:
    def test_clean_rejects_active_status_without_activation_timestamp(self):
        integration = PaymentLinkIntegrationFactory.build(
            status=PaymentLinkIntegration.Status.ACTIVE,
            activated_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            integration.clean()

        assert "activated_at" in exc_info.value.message_dict

    def test_clean_rejects_revoked_status_without_revocation_timestamp(self):
        integration = PaymentLinkIntegrationFactory.build(
            status=PaymentLinkIntegration.Status.REVOKED,
            revoked_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            integration.clean()

        assert "revoked_at" in exc_info.value.message_dict

    def test_clean_accepts_active_status_with_activation_timestamp(self):
        integration = PaymentLinkIntegrationFactory.build(active=True)

        integration.clean()

    def test_clean_accepts_revoked_status_with_revocation_timestamp(self):
        integration = PaymentLinkIntegrationFactory.build(revoked=True)

        integration.clean()

    def test_clean_rejects_expiration_before_activation(self):
        activated_at = timezone.now()

        integration = PaymentLinkIntegrationFactory.build(
            activated_at=activated_at,
            expires_at=activated_at - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            integration.clean()

        assert "expires_at" in exc_info.value.message_dict

    def test_clean_rejects_expiration_equal_to_activation(self):
        timestamp = timezone.now()

        integration = PaymentLinkIntegrationFactory.build(
            activated_at=timestamp,
            expires_at=timestamp,
        )

        with pytest.raises(ValidationError) as exc_info:
            integration.clean()

        assert "expires_at" in exc_info.value.message_dict

    def test_clean_accepts_expiration_after_activation(self):
        activated_at = timezone.now()

        integration = PaymentLinkIntegrationFactory.build(
            activated_at=activated_at,
            expires_at=activated_at + timedelta(days=1),
        )

        integration.clean()

    def test_clean_rejects_non_dictionary_configuration(self):
        integration = PaymentLinkIntegrationFactory.build(
            configuration=["invalid"],
        )

        with pytest.raises(ValidationError) as exc_info:
            integration.clean()

        assert "configuration" in exc_info.value.message_dict

    def test_clean_rejects_non_dictionary_metadata(self):
        integration = PaymentLinkIntegrationFactory.build(
            metadata=["invalid"],
        )

        with pytest.raises(ValidationError) as exc_info:
            integration.clean()

        assert "metadata" in exc_info.value.message_dict

    def test_clean_rejects_later_failure_for_active_integration(self):
        last_success_at = timezone.now()
        last_failure_at = last_success_at + timedelta(minutes=1)

        integration = PaymentLinkIntegrationFactory.build(
            active=True,
            last_success_at=last_success_at,
            last_failure_at=last_failure_at,
        )

        with pytest.raises(ValidationError) as exc_info:
            integration.clean()

        assert "last_failure_at" in exc_info.value.message_dict

    def test_clean_allows_later_failure_for_nonactive_integration(self):
        last_success_at = timezone.now()
        last_failure_at = last_success_at + timedelta(minutes=1)

        integration = PaymentLinkIntegrationFactory.build(
            status=PaymentLinkIntegration.Status.FAILED,
            last_success_at=last_success_at,
            last_failure_at=last_failure_at,
        )

        integration.clean()


class TestPaymentLinkIntegrationProperties:
    def test_is_active_for_enabled_active_nonexpired_integration(self):
        integration = PaymentLinkIntegrationFactory(active=True)

        assert integration.is_active is True

    def test_is_not_active_when_disabled(self):
        integration = PaymentLinkIntegrationFactory(
            active=True,
            is_enabled=False,
        )

        assert integration.is_active is False

    def test_is_not_active_when_status_is_not_active(self):
        integration = PaymentLinkIntegrationFactory()

        assert integration.is_active is False

    def test_is_not_active_when_expired(self):
        integration = PaymentLinkIntegrationFactory(expired=True)

        assert integration.is_expired is True
        assert integration.is_active is False

    def test_is_not_active_when_revoked_timestamp_exists(self):
        integration = PaymentLinkIntegrationFactory(
            active=True,
            revoked_at=timezone.now(),
        )

        assert integration.is_active is False

    def test_is_expired_when_expiration_is_in_the_past(self):
        integration = PaymentLinkIntegrationFactory(
            expires_at=timezone.now() - timedelta(seconds=1),
        )

        assert integration.is_expired is True

    def test_is_not_expired_when_expiration_is_in_the_future(self):
        integration = PaymentLinkIntegrationFactory(
            expires_at=timezone.now() + timedelta(days=1),
        )

        assert integration.is_expired is False

    def test_is_not_expired_without_expiration(self):
        integration = PaymentLinkIntegrationFactory(expires_at=None)

        assert integration.is_expired is False

    def test_is_revoked_when_status_is_revoked(self):
        integration = PaymentLinkIntegrationFactory(revoked=True)

        assert integration.is_revoked is True

    def test_is_revoked_when_revocation_timestamp_exists(self):
        integration = PaymentLinkIntegrationFactory(
            revoked_at=timezone.now(),
        )

        assert integration.is_revoked is True

    def test_is_not_revoked_without_revocation(self):
        integration = PaymentLinkIntegrationFactory()

        assert integration.is_revoked is False

    def test_has_credentials_reference_when_reference_exists(self):
        integration = PaymentLinkIntegrationFactory(
            credentials_reference="secrets/provider/account",
        )

        assert integration.has_credentials_reference is True

    def test_has_no_credentials_reference_when_empty(self):
        integration = PaymentLinkIntegrationFactory(
            credentials_reference="",
        )

        assert integration.has_credentials_reference is False

    def test_has_external_account_when_account_id_exists(self):
        integration = PaymentLinkIntegrationFactory(
            external_account_id="merchant-123",
        )

        assert integration.has_external_account is True

    def test_has_no_external_account_when_account_id_is_empty(self):
        integration = PaymentLinkIntegrationFactory(
            external_account_id="",
        )

        assert integration.has_external_account is False

    def test_has_recent_success_without_failure(self):
        integration = PaymentLinkIntegrationFactory(
            last_success_at=timezone.now(),
            last_failure_at=None,
        )

        assert integration.has_recent_success is True

    def test_has_recent_success_when_success_is_after_failure(self):
        last_failure_at = timezone.now()
        last_success_at = last_failure_at + timedelta(minutes=1)

        integration = PaymentLinkIntegrationFactory(
            last_success_at=last_success_at,
            last_failure_at=last_failure_at,
        )

        assert integration.has_recent_success is True

    def test_has_recent_success_when_success_and_failure_are_equal(self):
        timestamp = timezone.now()

        integration = PaymentLinkIntegrationFactory(
            last_success_at=timestamp,
            last_failure_at=timestamp,
        )

        assert integration.has_recent_success is True

    def test_has_no_recent_success_when_failure_is_after_success(self):
        last_success_at = timezone.now()
        last_failure_at = last_success_at + timedelta(minutes=1)

        integration = PaymentLinkIntegrationFactory(
            last_success_at=last_success_at,
            last_failure_at=last_failure_at,
        )

        assert integration.has_recent_success is False

    def test_has_no_recent_success_without_success(self):
        integration = PaymentLinkIntegrationFactory(
            last_success_at=None,
        )

        assert integration.has_recent_success is False


class TestPaymentLinkIntegrationLifecycleMethods:
    def test_activate_updates_status_and_timestamps(self):
        integration = PaymentLinkIntegrationFactory(
            status=PaymentLinkIntegration.Status.PENDING,
            is_enabled=False,
        )
        activated_at = timezone.now()

        integration.activate(activated_at=activated_at)
        integration.refresh_from_db()

        assert integration.status == PaymentLinkIntegration.Status.ACTIVE
        assert integration.activated_at == activated_at
        assert integration.revoked_at is None
        assert integration.is_enabled is True

    def test_activate_uses_current_time_when_timestamp_is_omitted(self):
        integration = PaymentLinkIntegrationFactory()

        before = timezone.now()
        integration.activate()
        after = timezone.now()
        integration.refresh_from_db()

        assert before <= integration.activated_at <= after

    def test_activate_can_update_instance_without_saving(self):
        integration = PaymentLinkIntegrationFactory()
        original_status = integration.status

        integration.activate(save=False)

        assert integration.status == PaymentLinkIntegration.Status.ACTIVE
        assert integration.activated_at is not None
        assert integration.is_enabled is True

        integration.refresh_from_db()

        assert integration.status == original_status

    def test_deactivate_disables_integration_without_changing_status(self):
        integration = PaymentLinkIntegrationFactory(active=True)
        original_status = integration.status

        integration.deactivate()
        integration.refresh_from_db()

        assert integration.is_enabled is False
        assert integration.status == original_status
        assert integration.revoked_at is None

    def test_deactivate_can_update_instance_without_saving(self):
        integration = PaymentLinkIntegrationFactory(active=True)

        integration.deactivate(save=False)

        assert integration.is_enabled is False

        integration.refresh_from_db()

        assert integration.is_enabled is True

    def test_revoke_sets_revoked_status_and_timestamp(self):
        integration = PaymentLinkIntegrationFactory(active=True)
        revoked_at = timezone.now()

        integration.revoke(revoked_at=revoked_at)
        integration.refresh_from_db()

        assert integration.status == PaymentLinkIntegration.Status.REVOKED
        assert integration.revoked_at == revoked_at
        assert integration.is_enabled is False

    def test_revoke_uses_current_time_when_timestamp_is_omitted(self):
        integration = PaymentLinkIntegrationFactory()

        before = timezone.now()
        integration.revoke()
        after = timezone.now()
        integration.refresh_from_db()

        assert before <= integration.revoked_at <= after

    def test_revoke_can_update_instance_without_saving(self):
        integration = PaymentLinkIntegrationFactory()

        integration.revoke(save=False)

        assert integration.status == PaymentLinkIntegration.Status.REVOKED
        assert integration.revoked_at is not None
        assert integration.is_enabled is False

        integration.refresh_from_db()

        assert integration.status == PaymentLinkIntegration.Status.PENDING

    def test_record_success_updates_timestamp_and_clears_error(self):
        integration = PaymentLinkIntegrationFactory(
            last_error="Previous provider error.",
        )
        occurred_at = timezone.now()

        integration.record_success(occurred_at=occurred_at)
        integration.refresh_from_db()

        assert integration.last_success_at == occurred_at
        assert integration.last_error == ""

    def test_record_success_uses_current_time_when_timestamp_is_omitted(self):
        integration = PaymentLinkIntegrationFactory()

        before = timezone.now()
        integration.record_success()
        after = timezone.now()
        integration.refresh_from_db()

        assert before <= integration.last_success_at <= after

    def test_record_success_can_update_instance_without_saving(self):
        integration = PaymentLinkIntegrationFactory()

        integration.record_success(save=False)

        assert integration.last_success_at is not None

        integration.refresh_from_db()

        assert integration.last_success_at is None

    def test_record_failure_updates_timestamp_and_error(self):
        integration = PaymentLinkIntegrationFactory()
        occurred_at = timezone.now()

        integration.record_failure(
            "Provider authentication failed.",
            occurred_at=occurred_at,
        )
        integration.refresh_from_db()

        assert integration.last_failure_at == occurred_at
        assert integration.last_error == "Provider authentication failed."

    def test_record_failure_converts_error_to_string(self):
        integration = PaymentLinkIntegrationFactory()

        integration.record_failure(ValueError("Invalid credentials"))
        integration.refresh_from_db()

        assert integration.last_error == "Invalid credentials"

    def test_record_failure_uses_current_time_when_timestamp_is_omitted(self):
        integration = PaymentLinkIntegrationFactory()

        before = timezone.now()
        integration.record_failure("Connection timeout")
        after = timezone.now()
        integration.refresh_from_db()

        assert before <= integration.last_failure_at <= after

    def test_record_failure_can_update_instance_without_saving(self):
        integration = PaymentLinkIntegrationFactory()

        integration.record_failure("Connection timeout", save=False)

        assert integration.last_failure_at is not None
        assert integration.last_error == "Connection timeout"

        integration.refresh_from_db()

        assert integration.last_failure_at is None
        assert integration.last_error == ""

    def test_mark_verified_updates_verification_timestamp(self):
        integration = PaymentLinkIntegrationFactory()
        verified_at = timezone.now()

        integration.mark_verified(verified_at=verified_at)
        integration.refresh_from_db()

        assert integration.last_verified_at == verified_at

    def test_mark_verified_uses_current_time_when_timestamp_is_omitted(self):
        integration = PaymentLinkIntegrationFactory()

        before = timezone.now()
        integration.mark_verified()
        after = timezone.now()
        integration.refresh_from_db()

        assert before <= integration.last_verified_at <= after

    def test_mark_verified_can_update_instance_without_saving(self):
        integration = PaymentLinkIntegrationFactory()

        integration.mark_verified(save=False)

        assert integration.last_verified_at is not None

        integration.refresh_from_db()

        assert integration.last_verified_at is None