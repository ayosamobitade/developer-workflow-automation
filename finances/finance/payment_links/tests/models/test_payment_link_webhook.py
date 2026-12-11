from __future__ import annotations

import uuid
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_links.models.integrations.payment_link_webhook import (
    PaymentLinkWebhook,
)
from core.finance.payment_links.tests.factories.payment_link_integration_factory import (
    PaymentLinkIntegrationFactory,
)
from core.finance.payment_links.tests.factories.payment_link_webhook_factory import (
    PaymentLinkWebhookFactory,
)


@pytest.mark.django_db
class TestPaymentLinkWebhookFactory:
    def test_factory_creates_webhook(self):
        webhook = PaymentLinkWebhookFactory()

        assert isinstance(webhook, PaymentLinkWebhook)
        assert isinstance(webhook.pk, uuid.UUID)
        assert webhook.integration_id is not None

    def test_factory_uses_expected_defaults(self):
        webhook = PaymentLinkWebhookFactory()

        assert webhook.status == PaymentLinkWebhook.Status.PENDING
        assert webhook.is_enabled is True
        assert webhook.event_types == [
            PaymentLinkWebhook.EventType.PAYMENT_SUCCESSFUL,
            PaymentLinkWebhook.EventType.PAYMENT_FAILED,
        ]
        assert webhook.timeout_seconds == 10
        assert webhook.max_retries == 5
        assert webhook.retry_interval_seconds == 60
        assert webhook.failure_count == 0
        assert webhook.success_count == 0
        assert webhook.last_error == ""
        assert webhook.headers == {
            "Content-Type": "application/json",
            "X-Webhook-Source": "payment-links",
        }
        assert webhook.metadata == {}

    def test_factory_creates_related_integration(self):
        webhook = PaymentLinkWebhookFactory()

        assert webhook.integration is not None
        assert webhook in webhook.integration.webhooks.all()

    def test_factory_generates_unique_ids(self):
        first = PaymentLinkWebhookFactory()
        second = PaymentLinkWebhookFactory()

        assert first.pk != second.pk

    def test_factory_generates_unique_names_and_endpoints(self):
        first = PaymentLinkWebhookFactory()
        second = PaymentLinkWebhookFactory()

        assert first.name != second.name
        assert first.endpoint_url != second.endpoint_url

    def test_active_trait_creates_active_webhook_and_integration(self):
        webhook = PaymentLinkWebhookFactory(active=True)

        assert webhook.status == PaymentLinkWebhook.Status.ACTIVE
        assert webhook.activated_at is not None
        assert webhook.is_enabled is True
        assert webhook.integration.is_active is True
        assert webhook.is_active is True

    def test_inactive_trait(self):
        webhook = PaymentLinkWebhookFactory(inactive=True)

        assert webhook.status == PaymentLinkWebhook.Status.INACTIVE
        assert webhook.is_enabled is False

    def test_disabled_trait(self):
        webhook = PaymentLinkWebhookFactory(disabled=True)

        assert webhook.is_enabled is False

    def test_failed_trait(self):
        webhook = PaymentLinkWebhookFactory(failed=True)

        assert webhook.status == PaymentLinkWebhook.Status.FAILED
        assert webhook.last_failure_at is not None
        assert webhook.last_triggered_at is not None
        assert webhook.last_http_status_code == 500
        assert webhook.last_error == "Webhook delivery failed."
        assert webhook.failure_count == 1

    def test_revoked_trait(self):
        webhook = PaymentLinkWebhookFactory(revoked=True)

        assert webhook.status == PaymentLinkWebhook.Status.REVOKED
        assert webhook.revoked_at is not None
        assert webhook.is_enabled is False

    def test_expired_trait(self):
        webhook = PaymentLinkWebhookFactory(expired=True)

        assert webhook.expires_at < timezone.now()
        assert webhook.is_expired is True
        assert webhook.is_active is False

    def test_with_expiration_trait(self):
        webhook = PaymentLinkWebhookFactory(with_expiration=True)

        assert webhook.expires_at > timezone.now()

    def test_without_subscriptions_trait(self):
        webhook = PaymentLinkWebhookFactory(without_subscriptions=True)

        assert webhook.event_types == []
        assert webhook.has_subscriptions is False

    def test_custom_events_trait(self):
        webhook = PaymentLinkWebhookFactory(custom_events=True)

        assert webhook.event_types == [PaymentLinkWebhook.EventType.CUSTOM]

    def test_without_signing_secret_reference_trait(self):
        webhook = PaymentLinkWebhookFactory(
            without_signing_secret_reference=True
        )

        assert webhook.signing_secret_reference == ""
        assert webhook.has_signing_secret_reference is False

    def test_without_headers_trait(self):
        webhook = PaymentLinkWebhookFactory(without_headers=True)

        assert webhook.headers == {}

    def test_with_recent_success_trait(self):
        webhook = PaymentLinkWebhookFactory(with_recent_success=True)

        assert webhook.last_success_at is not None
        assert webhook.last_failure_at is None
        assert webhook.success_count == 1
        assert webhook.has_recent_success is True

    def test_with_recent_failure_trait(self):
        webhook = PaymentLinkWebhookFactory(with_recent_failure=True)

        assert webhook.last_failure_at is not None
        assert webhook.last_success_at is None
        assert webhook.failure_count == 1
        assert webhook.has_recent_success is False

    def test_with_delivery_history_trait(self):
        webhook = PaymentLinkWebhookFactory(with_delivery_history=True)

        assert webhook.success_count == 5
        assert webhook.failure_count == 2
        assert webhook.has_recent_success is True

    def test_high_retry_configuration_trait(self):
        webhook = PaymentLinkWebhookFactory(high_retry_configuration=True)

        assert webhook.timeout_seconds == 30
        assert webhook.max_retries == 10
        assert webhook.retry_interval_seconds == 300

    def test_created_by_system_trait(self):
        webhook = PaymentLinkWebhookFactory(created_by_system=True)

        assert webhook.created_by_id is None


@pytest.mark.django_db
class TestPaymentLinkWebhookMetadata:
    def test_string_representation(self):
        webhook = PaymentLinkWebhookFactory()

        assert str(webhook) == f"{webhook.name} ({webhook.integration.name})"

    def test_database_table_name(self):
        assert PaymentLinkWebhook._meta.db_table == (
            "finance_payment_link_webhooks"
        )

    def test_verbose_names(self):
        assert PaymentLinkWebhook._meta.verbose_name == "Payment Link Webhook"
        assert PaymentLinkWebhook._meta.verbose_name_plural == (
            "Payment Link Webhooks"
        )

    def test_default_ordering(self):
        assert PaymentLinkWebhook._meta.ordering == ["-created_at"]

    def test_uuid_primary_key(self):
        webhook = PaymentLinkWebhookFactory()

        assert isinstance(webhook.pk, uuid.UUID)

    def test_timestamps_are_populated(self):
        webhook = PaymentLinkWebhookFactory()

        assert webhook.created_at is not None
        assert webhook.updated_at is not None

    def test_related_name(self):
        webhook = PaymentLinkWebhookFactory()

        assert webhook in webhook.integration.webhooks.all()

    def test_integration_deletion_cascades_to_webhooks(self):
        webhook = PaymentLinkWebhookFactory()
        integration = webhook.integration
        webhook_id = webhook.pk

        integration.delete()

        assert not PaymentLinkWebhook.objects.filter(pk=webhook_id).exists()

    def test_expected_indexes_are_defined(self):
        index_names = {
            index.name for index in PaymentLinkWebhook._meta.indexes
        }

        assert index_names == {
            "plw_integration_status_idx",
            "plw_integration_enabled_idx",
            "plw_status_triggered_idx",
            "plw_creator_created_idx",
            "plw_expires_status_idx",
        }

    def test_expected_constraints_are_defined(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentLinkWebhook._meta.constraints
        }

        assert constraint_names == {
            "plw_active_requires_timestamp",
            "plw_revoked_requires_timestamp",
            "plw_timeout_positive",
        }


@pytest.mark.django_db
class TestPaymentLinkWebhookValidation:
    def test_valid_pending_webhook_passes_full_clean(self):
        webhook = PaymentLinkWebhookFactory()

        webhook.full_clean()

    def test_valid_active_webhook_passes_full_clean(self):
        webhook = PaymentLinkWebhookFactory(active=True)

        webhook.full_clean()

    def test_valid_revoked_webhook_passes_full_clean(self):
        webhook = PaymentLinkWebhookFactory(revoked=True)

        webhook.full_clean()

    def test_event_types_must_be_a_list(self):
        webhook = PaymentLinkWebhookFactory(event_types={"event": "value"})

        with pytest.raises(ValidationError) as exc_info:
            webhook.full_clean()

        assert "event_types" in exc_info.value.message_dict

    def test_event_types_must_contain_non_empty_strings(self):
        webhook = PaymentLinkWebhookFactory(event_types=["payment.successful", ""])

        with pytest.raises(ValidationError) as exc_info:
            webhook.full_clean()

        assert "event_types" in exc_info.value.message_dict

    def test_event_types_cannot_contain_non_string_values(self):
        webhook = PaymentLinkWebhookFactory(
            event_types=["payment.successful", 123]
        )

        with pytest.raises(ValidationError) as exc_info:
            webhook.full_clean()

        assert "event_types" in exc_info.value.message_dict

    def test_event_types_cannot_contain_duplicate_values(self):
        event_type = PaymentLinkWebhook.EventType.PAYMENT_SUCCESSFUL
        webhook = PaymentLinkWebhookFactory(
            event_types=[event_type, event_type]
        )

        with pytest.raises(ValidationError) as exc_info:
            webhook.full_clean()

        assert "event_types" in exc_info.value.message_dict

    def test_empty_event_types_are_valid(self):
        webhook = PaymentLinkWebhookFactory(event_types=[])

        webhook.full_clean()

    def test_headers_must_be_a_dictionary(self):
        webhook = PaymentLinkWebhookFactory(headers=["invalid"])

        with pytest.raises(ValidationError) as exc_info:
            webhook.full_clean()

        assert "headers" in exc_info.value.message_dict

    def test_metadata_must_be_a_dictionary(self):
        webhook = PaymentLinkWebhookFactory(metadata=["invalid"])

        with pytest.raises(ValidationError) as exc_info:
            webhook.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_timeout_must_be_positive(self):
        webhook = PaymentLinkWebhookFactory(timeout_seconds=0)

        with pytest.raises(ValidationError) as exc_info:
            webhook.full_clean()

        assert "timeout_seconds" in exc_info.value.message_dict

    def test_expiration_must_be_after_activation(self):
        activated_at = timezone.now()
        webhook = PaymentLinkWebhookFactory(
            active=True,
            activated_at=activated_at,
            expires_at=activated_at - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            webhook.full_clean()

        assert "expires_at" in exc_info.value.message_dict

    def test_expiration_after_activation_is_valid(self):
        activated_at = timezone.now()
        webhook = PaymentLinkWebhookFactory(
            active=True,
            activated_at=activated_at,
            expires_at=activated_at + timedelta(days=1),
        )

        webhook.full_clean()

    def test_active_webhook_cannot_have_failure_after_last_success(self):
        now = timezone.now()
        webhook = PaymentLinkWebhookFactory(
            active=True,
            last_success_at=now - timedelta(hours=2),
            last_failure_at=now - timedelta(hours=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            webhook.full_clean()

        assert "last_failure_at" in exc_info.value.message_dict

    def test_active_webhook_with_success_after_failure_is_valid(self):
        now = timezone.now()
        webhook = PaymentLinkWebhookFactory(
            active=True,
            last_failure_at=now - timedelta(hours=2),
            last_success_at=now - timedelta(hours=1),
        )

        webhook.full_clean()

    def test_inactive_webhook_can_have_failure_after_last_success(self):
        now = timezone.now()
        webhook = PaymentLinkWebhookFactory(
            inactive=True,
            last_success_at=now - timedelta(hours=2),
            last_failure_at=now - timedelta(hours=1),
        )

        webhook.full_clean()


@pytest.mark.django_db
class TestPaymentLinkWebhookProperties:
    def test_is_expired_is_false_without_expiration(self):
        webhook = PaymentLinkWebhookFactory()

        assert webhook.is_expired is False

    def test_is_expired_is_false_before_expiration(self):
        webhook = PaymentLinkWebhookFactory(
            expires_at=timezone.now() + timedelta(days=1)
        )

        assert webhook.is_expired is False

    def test_is_expired_is_true_after_expiration(self):
        webhook = PaymentLinkWebhookFactory(
            expires_at=timezone.now() - timedelta(seconds=1)
        )

        assert webhook.is_expired is True

    def test_is_revoked_is_false_for_pending_webhook(self):
        webhook = PaymentLinkWebhookFactory()

        assert webhook.is_revoked is False

    def test_is_revoked_is_true_for_revoked_status(self):
        webhook = PaymentLinkWebhookFactory(revoked=True)

        assert webhook.is_revoked is True

    def test_is_revoked_is_true_when_revocation_timestamp_exists(self):
        webhook = PaymentLinkWebhookFactory(
            revoked_at=timezone.now()
        )

        assert webhook.is_revoked is True

    def test_has_signing_secret_reference_is_true(self):
        webhook = PaymentLinkWebhookFactory()

        assert webhook.has_signing_secret_reference is True

    def test_has_signing_secret_reference_is_false_when_empty(self):
        webhook = PaymentLinkWebhookFactory(
            signing_secret_reference=""
        )

        assert webhook.has_signing_secret_reference is False

    def test_has_recent_success_is_false_without_success(self):
        webhook = PaymentLinkWebhookFactory()

        assert webhook.has_recent_success is False

    def test_has_recent_success_is_true_without_failure(self):
        webhook = PaymentLinkWebhookFactory(
            last_success_at=timezone.now(),
            last_failure_at=None,
        )

        assert webhook.has_recent_success is True

    def test_has_recent_success_is_true_when_success_is_latest(self):
        now = timezone.now()
        webhook = PaymentLinkWebhookFactory(
            last_success_at=now,
            last_failure_at=now - timedelta(minutes=1),
        )

        assert webhook.has_recent_success is True

    def test_has_recent_success_is_false_when_failure_is_latest(self):
        now = timezone.now()
        webhook = PaymentLinkWebhookFactory(
            last_success_at=now - timedelta(minutes=1),
            last_failure_at=now,
        )

        assert webhook.has_recent_success is False

    def test_has_subscriptions_is_true_when_events_exist(self):
        webhook = PaymentLinkWebhookFactory()

        assert webhook.has_subscriptions is True

    def test_has_subscriptions_is_false_when_events_are_empty(self):
        webhook = PaymentLinkWebhookFactory(without_subscriptions=True)

        assert webhook.has_subscriptions is False

    def test_subscribes_to_configured_event(self):
        event_type = PaymentLinkWebhook.EventType.PAYMENT_SUCCESSFUL
        webhook = PaymentLinkWebhookFactory(event_types=[event_type])

        assert webhook.subscribes_to(event_type) is True

    def test_does_not_subscribe_to_unconfigured_event(self):
        webhook = PaymentLinkWebhookFactory(
            event_types=[PaymentLinkWebhook.EventType.PAYMENT_SUCCESSFUL]
        )

        assert webhook.subscribes_to(
            PaymentLinkWebhook.EventType.PAYMENT_FAILED
        ) is False

    def test_custom_subscription_matches_any_event(self):
        webhook = PaymentLinkWebhookFactory(custom_events=True)

        assert webhook.subscribes_to(
            PaymentLinkWebhook.EventType.PAYMENT_SUCCESSFUL
        ) is True
        assert webhook.subscribes_to("provider.custom.event") is True

    def test_is_active_requires_active_status(self):
        webhook = PaymentLinkWebhookFactory()

        assert webhook.is_active is False

    def test_is_active_requires_enabled_webhook(self):
        webhook = PaymentLinkWebhookFactory(active=True, disabled=True)

        assert webhook.is_active is False

    def test_is_active_requires_unexpired_webhook(self):
        webhook = PaymentLinkWebhookFactory(expired=True)

        assert webhook.is_active is False

    def test_is_active_requires_unrevoked_webhook(self):
        webhook = PaymentLinkWebhookFactory(
            active=True,
            revoked_at=timezone.now(),
        )

        assert webhook.is_active is False

    def test_is_active_requires_active_integration(self):
        integration = PaymentLinkIntegrationFactory()
        webhook = PaymentLinkWebhookFactory(
            status=PaymentLinkWebhook.Status.ACTIVE,
            activated_at=timezone.now(),
            integration=integration,
        )

        assert integration.is_active is False
        assert webhook.is_active is False

    def test_is_active_when_webhook_and_integration_are_active(self):
        webhook = PaymentLinkWebhookFactory(active=True)

        assert webhook.integration.is_active is True
        assert webhook.is_active is True

    def test_is_active_becomes_false_when_integration_is_deactivated(self):
        webhook = PaymentLinkWebhookFactory(active=True)

        webhook.integration.deactivate()
        webhook.refresh_from_db()

        assert webhook.is_active is False


@pytest.mark.django_db
class TestPaymentLinkWebhookLifecycle:
    def test_activate_updates_lifecycle_fields(self):
        webhook = PaymentLinkWebhookFactory(revoked=True)
        activation_time = timezone.now()

        webhook.activate(activated_at=activation_time)
        webhook.refresh_from_db()

        assert webhook.status == PaymentLinkWebhook.Status.ACTIVE
        assert webhook.activated_at == activation_time
        assert webhook.revoked_at is None
        assert webhook.is_enabled is True

    def test_activate_uses_current_time_by_default(self):
        webhook = PaymentLinkWebhookFactory()

        before = timezone.now()
        webhook.activate()
        after = timezone.now()
        webhook.refresh_from_db()

        assert before <= webhook.activated_at <= after

    def test_activate_without_save_only_changes_instance(self):
        webhook = PaymentLinkWebhookFactory()
        activation_time = timezone.now()

        webhook.activate(
            activated_at=activation_time,
            save=False,
        )

        assert webhook.status == PaymentLinkWebhook.Status.ACTIVE
        assert webhook.activated_at == activation_time
        assert webhook.is_enabled is True

        webhook.refresh_from_db()

        assert webhook.status == PaymentLinkWebhook.Status.PENDING
        assert webhook.activated_at is None

    def test_deactivate_disables_webhook_without_changing_status(self):
        webhook = PaymentLinkWebhookFactory(active=True)

        webhook.deactivate()
        webhook.refresh_from_db()

        assert webhook.is_enabled is False
        assert webhook.status == PaymentLinkWebhook.Status.ACTIVE

    def test_deactivate_without_save_only_changes_instance(self):
        webhook = PaymentLinkWebhookFactory(active=True)

        webhook.deactivate(save=False)

        assert webhook.is_enabled is False

        webhook.refresh_from_db()

        assert webhook.is_enabled is True

    def test_revoke_updates_lifecycle_fields(self):
        webhook = PaymentLinkWebhookFactory(active=True)
        revocation_time = timezone.now()

        webhook.revoke(revoked_at=revocation_time)
        webhook.refresh_from_db()

        assert webhook.status == PaymentLinkWebhook.Status.REVOKED
        assert webhook.revoked_at == revocation_time
        assert webhook.is_enabled is False
        assert webhook.is_revoked is True

    def test_revoke_uses_current_time_by_default(self):
        webhook = PaymentLinkWebhookFactory()

        before = timezone.now()
        webhook.revoke()
        after = timezone.now()
        webhook.refresh_from_db()

        assert before <= webhook.revoked_at <= after

    def test_revoke_without_save_only_changes_instance(self):
        webhook = PaymentLinkWebhookFactory()

        webhook.revoke(save=False)

        assert webhook.status == PaymentLinkWebhook.Status.REVOKED
        assert webhook.revoked_at is not None
        assert webhook.is_enabled is False

        webhook.refresh_from_db()

        assert webhook.status == PaymentLinkWebhook.Status.PENDING
        assert webhook.revoked_at is None
        assert webhook.is_enabled is True

    def test_record_success_updates_delivery_statistics(self):
        webhook = PaymentLinkWebhookFactory()
        occurred_at = timezone.now()

        webhook.record_success(
            occurred_at=occurred_at,
            http_status_code=200,
        )
        webhook.refresh_from_db()

        assert webhook.last_triggered_at == occurred_at
        assert webhook.last_success_at == occurred_at
        assert webhook.last_http_status_code == 200
        assert webhook.last_error == ""
        assert webhook.success_count == 1

    def test_record_success_uses_current_time_by_default(self):
        webhook = PaymentLinkWebhookFactory()

        before = timezone.now()
        webhook.record_success(http_status_code=204)
        after = timezone.now()
        webhook.refresh_from_db()

        assert before <= webhook.last_success_at <= after

    def test_record_success_clears_previous_error(self):
        webhook = PaymentLinkWebhookFactory(
            last_error="Previous delivery failure.",
            failure_count=1,
        )

        webhook.record_success(http_status_code=200)
        webhook.refresh_from_db()

        assert webhook.last_error == ""
        assert webhook.failure_count == 1

    def test_record_success_increments_existing_success_count(self):
        webhook = PaymentLinkWebhookFactory(success_count=3)

        webhook.record_success(http_status_code=200)
        webhook.refresh_from_db()

        assert webhook.success_count == 4

    def test_record_success_without_save_only_changes_instance(self):
        webhook = PaymentLinkWebhookFactory()
        occurred_at = timezone.now()

        webhook.record_success(
            occurred_at=occurred_at,
            http_status_code=200,
            save=False,
        )

        assert webhook.success_count == 1
        assert webhook.last_success_at == occurred_at

        webhook.refresh_from_db()

        assert webhook.success_count == 0
        assert webhook.last_success_at is None

    def test_record_failure_updates_delivery_statistics(self):
        webhook = PaymentLinkWebhookFactory()
        occurred_at = timezone.now()

        webhook.record_failure(
            "Provider returned an error.",
            occurred_at=occurred_at,
            http_status_code=500,
        )
        webhook.refresh_from_db()

        assert webhook.last_triggered_at == occurred_at
        assert webhook.last_failure_at == occurred_at
        assert webhook.last_http_status_code == 500
        assert webhook.last_error == "Provider returned an error."
        assert webhook.failure_count == 1

    def test_record_failure_uses_current_time_by_default(self):
        webhook = PaymentLinkWebhookFactory()

        before = timezone.now()
        webhook.record_failure("Connection timed out.")
        after = timezone.now()
        webhook.refresh_from_db()

        assert before <= webhook.last_failure_at <= after

    def test_record_failure_increments_existing_failure_count(self):
        webhook = PaymentLinkWebhookFactory(failure_count=3)

        webhook.record_failure("Another failure.")
        webhook.refresh_from_db()

        assert webhook.failure_count == 4

    def test_record_failure_without_save_only_changes_instance(self):
        webhook = PaymentLinkWebhookFactory()

        webhook.record_failure(
            "Temporary failure.",
            http_status_code=503,
            save=False,
        )

        assert webhook.failure_count == 1
        assert webhook.last_error == "Temporary failure."

        webhook.refresh_from_db()

        assert webhook.failure_count == 0
        assert webhook.last_error == ""

    def test_record_failure_converts_error_to_string(self):
        webhook = PaymentLinkWebhookFactory()

        webhook.record_failure(ValueError("Invalid response"))
        webhook.refresh_from_db()

        assert webhook.last_error == "Invalid response"

    def test_reset_failure_count(self):
        webhook = PaymentLinkWebhookFactory(failure_count=5)

        webhook.reset_failure_count()
        webhook.refresh_from_db()

        assert webhook.failure_count == 0

    def test_reset_failure_count_without_save_only_changes_instance(self):
        webhook = PaymentLinkWebhookFactory(failure_count=5)

        webhook.reset_failure_count(save=False)

        assert webhook.failure_count == 0

        webhook.refresh_from_db()

        assert webhook.failure_count == 5


@pytest.mark.django_db
class TestPaymentLinkWebhookDatabaseConstraints:
    def test_database_rejects_active_webhook_without_activation_timestamp(self):
        integration = PaymentLinkIntegrationFactory()
        webhook = PaymentLinkWebhookFactory.build(
            integration=integration,
            status=PaymentLinkWebhook.Status.ACTIVE,
            activated_at=None,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                webhook.save()

    def test_database_rejects_revoked_webhook_without_revocation_timestamp(self):
        integration = PaymentLinkIntegrationFactory()
        webhook = PaymentLinkWebhookFactory.build(
            integration=integration,
            status=PaymentLinkWebhook.Status.REVOKED,
            revoked_at=None,
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                webhook.save()

    def test_database_rejects_zero_timeout(self):
        webhook = PaymentLinkWebhookFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkWebhook.objects.filter(pk=webhook.pk).update(
                    timeout_seconds=0
                )

    def test_database_accepts_positive_timeout(self):
        webhook = PaymentLinkWebhookFactory(timeout_seconds=15)

        webhook.refresh_from_db()

        assert webhook.timeout_seconds == 15

    def test_database_accepts_active_webhook_with_activation_timestamp(self):
        webhook = PaymentLinkWebhookFactory(active=True)

        webhook.refresh_from_db()

        assert webhook.status == PaymentLinkWebhook.Status.ACTIVE
        assert webhook.activated_at is not None

    def test_database_accepts_revoked_webhook_with_revocation_timestamp(self):
        webhook = PaymentLinkWebhookFactory(revoked=True)

        webhook.refresh_from_db()

        assert webhook.status == PaymentLinkWebhook.Status.REVOKED
        assert webhook.revoked_at is not None


@pytest.mark.django_db
class TestPaymentLinkWebhookPersistence:
    def test_updates_persisted_fields(self):
        webhook = PaymentLinkWebhookFactory()

        webhook.name = "Updated Payment Notifications"
        webhook.headers = {"X-Environment": "production"}
        webhook.metadata = {"source": "admin"}
        webhook.save(
            update_fields=[
                "name",
                "headers",
                "metadata",
                "updated_at",
            ]
        )
        webhook.refresh_from_db()

        assert webhook.name == "Updated Payment Notifications"
        assert webhook.headers == {"X-Environment": "production"}
        assert webhook.metadata == {"source": "admin"}

    def test_created_by_id_can_be_null(self):
        webhook = PaymentLinkWebhookFactory(created_by_id=None)

        assert webhook.created_by_id is None

    def test_optional_delivery_fields_can_be_null(self):
        webhook = PaymentLinkWebhookFactory(
            last_triggered_at=None,
            last_success_at=None,
            last_failure_at=None,
            last_http_status_code=None,
            expires_at=None,
            activated_at=None,
            revoked_at=None,
        )

        assert webhook.last_triggered_at is None
        assert webhook.last_success_at is None
        assert webhook.last_failure_at is None
        assert webhook.last_http_status_code is None
        assert webhook.expires_at is None
        assert webhook.activated_at is None
        assert webhook.revoked_at is None