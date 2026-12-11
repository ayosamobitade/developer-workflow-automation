import uuid
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_links.models.notifications.payment_link_notification_configuration import (
    PaymentLinkNotificationConfiguration,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)
from core.finance.payment_links.tests.factories.payment_link_notification_configuration_factory import (
    PaymentLinkNotificationConfigurationFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentLinkNotificationConfigurationFactory:
    def test_factory_creates_valid_configuration(self):
        configuration = PaymentLinkNotificationConfigurationFactory()

        assert isinstance(
            configuration, PaymentLinkNotificationConfiguration
        )
        assert configuration.pk is not None
        assert configuration.payment_link_id is not None
        assert configuration.status == configuration.Status.ACTIVE
        assert configuration.activated_at is not None
        assert configuration.is_enabled is True
        assert configuration.channel == configuration.NotificationChannel.EMAIL
        assert configuration.event_types
        assert isinstance(configuration.settings, dict)
        assert isinstance(configuration.metadata, dict)
        configuration.full_clean()

    def test_factory_creates_unique_names(self):
        first = PaymentLinkNotificationConfigurationFactory()
        second = PaymentLinkNotificationConfigurationFactory()

        assert first.name != second.name

    def test_factory_supports_channel_traits(self):
        cases = (
            ("email", PaymentLinkNotificationConfiguration.NotificationChannel.EMAIL),
            ("sms", PaymentLinkNotificationConfiguration.NotificationChannel.SMS),
            (
                "whatsapp",
                PaymentLinkNotificationConfiguration.NotificationChannel.WHATSAPP,
            ),
            (
                "webhook",
                PaymentLinkNotificationConfiguration.NotificationChannel.WEBHOOK,
            ),
        )

        for trait, expected_channel in cases:
            configuration = PaymentLinkNotificationConfigurationFactory(
                **{trait: True}
            )
            assert configuration.channel == expected_channel

    def test_factory_supports_status_traits(self):
        active = PaymentLinkNotificationConfigurationFactory(active=True)
        inactive = PaymentLinkNotificationConfigurationFactory(inactive=True)
        paused = PaymentLinkNotificationConfigurationFactory(paused=True)
        revoked = PaymentLinkNotificationConfigurationFactory(revoked=True)

        assert active.status == active.Status.ACTIVE
        assert active.activated_at is not None
        assert inactive.status == inactive.Status.INACTIVE
        assert paused.status == paused.Status.PAUSED
        assert revoked.status == revoked.Status.REVOKED
        assert revoked.revoked_at is not None

    def test_factory_supports_configuration_traits(self):
        with_reference = PaymentLinkNotificationConfigurationFactory(
            with_recipient_reference=True
        )
        without_subscriptions = PaymentLinkNotificationConfigurationFactory(
            without_subscriptions=True
        )
        with_subscriptions = PaymentLinkNotificationConfigurationFactory(
            with_subscriptions=True
        )
        scheduled = PaymentLinkNotificationConfigurationFactory(scheduled=True)
        expired = PaymentLinkNotificationConfigurationFactory(expired=True)

        assert with_reference.recipient == ""
        assert with_reference.recipient_reference
        assert without_subscriptions.event_types == []
        assert with_subscriptions.event_types
        assert scheduled.starts_at > timezone.now()
        assert expired.expires_at < timezone.now()


class TestPaymentLinkNotificationConfigurationModel:
    def test_primary_key_is_uuid(self):
        configuration = PaymentLinkNotificationConfigurationFactory()

        assert isinstance(configuration.pk, uuid.UUID)

    def test_string_representation(self):
        configuration = PaymentLinkNotificationConfigurationFactory(
            name="Payment success email",
            channel=PaymentLinkNotificationConfiguration.NotificationChannel.EMAIL,
        )

        assert str(configuration) == "Payment success email (email)"

    def test_model_metadata(self):
        model = PaymentLinkNotificationConfiguration

        assert model._meta.db_table == (
            "finance_payment_link_notification_configurations"
        )
        assert model._meta.ordering == ["-created_at"]
        assert model._meta.verbose_name == (
            "Payment Link Notification Configuration"
        )
        assert model._meta.verbose_name_plural == (
            "Payment Link Notification Configurations"
        )

    def test_declares_expected_indexes(self):
        index_names = {
            index.name
            for index in PaymentLinkNotificationConfiguration._meta.indexes
        }

        assert index_names == {
            "plnc_link_channel_idx",
            "plnc_link_status_idx",
            "plnc_link_enabled_idx",
            "plnc_channel_status_idx",
            "plnc_creator_created_idx",
            "plnc_expires_status_idx",
        }

    def test_declares_expected_database_constraints(self):
        constraint_names = {
            constraint.name
            for constraint in PaymentLinkNotificationConfiguration._meta.constraints
        }

        assert constraint_names == {
            "plnc_active_requires_timestamp",
            "plnc_revoked_requires_timestamp",
        }

    def test_payment_link_relationship_and_related_name(self):
        configuration = PaymentLinkNotificationConfigurationFactory()

        assert configuration.payment_link is not None
        assert configuration in (
            configuration.payment_link.notification_configurations.all()
        )

    def test_payment_link_deletion_cascades_to_configurations(self):
        payment_link = PaymentLinkFactory()
        configuration = PaymentLinkNotificationConfigurationFactory(
            payment_link=payment_link
        )
        configuration_id = configuration.pk

        payment_link.delete()

        assert not PaymentLinkNotificationConfiguration.objects.filter(
            pk=configuration_id
        ).exists()

    def test_default_field_values(self):
        configuration = PaymentLinkNotificationConfigurationFactory()

        assert configuration.status == configuration.Status.ACTIVE
        assert configuration.is_enabled is True
        assert configuration.event_types == [
            configuration.EventType.PAYMENT_SUCCESSFUL,
            configuration.EventType.PAYMENT_FAILED,
        ]
        assert configuration.recipient
        assert configuration.max_retries == 3
        assert configuration.retry_interval_seconds == 60
        assert configuration.success_count == 0
        assert configuration.failure_count == 0
        assert configuration.last_error == ""

    def test_json_defaults_are_independent_between_instances(self):
        first = PaymentLinkNotificationConfigurationFactory()
        second = PaymentLinkNotificationConfigurationFactory()

        first.settings["custom"] = True
        first.metadata["source"] = "test"

        assert "custom" not in second.settings
        assert "source" not in second.metadata

    def test_full_clean_accepts_valid_configuration(self):
        configuration = PaymentLinkNotificationConfigurationFactory()

        configuration.full_clean()

    @pytest.mark.parametrize(
        "event_types",
        [
            None,
            {},
            "payment.successful",
            123,
        ],
    )
    def test_full_clean_rejects_non_list_event_types(self, event_types):
        configuration = PaymentLinkNotificationConfigurationFactory(
            event_types=event_types
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "event_types" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "event_types",
        [
            [""],
            ["   "],
            [None],
            [123],
            ["payment.successful", ""],
        ],
    )
    def test_full_clean_rejects_invalid_event_type_entries(self, event_types):
        configuration = PaymentLinkNotificationConfigurationFactory(
            event_types=event_types
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "event_types" in exc_info.value.message_dict

    def test_full_clean_rejects_duplicate_event_types(self):
        event_type = PaymentLinkNotificationConfiguration.EventType.PAYMENT_SUCCESSFUL
        configuration = PaymentLinkNotificationConfigurationFactory(
            event_types=[event_type, event_type]
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "event_types" in exc_info.value.message_dict

    @pytest.mark.parametrize("settings", [None, [], "invalid", 1])
    def test_full_clean_rejects_non_dictionary_settings(self, settings):
        configuration = PaymentLinkNotificationConfigurationFactory(
            settings=settings
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "settings" in exc_info.value.message_dict

    @pytest.mark.parametrize("metadata", [None, [], "invalid", 1])
    def test_full_clean_rejects_non_dictionary_metadata(self, metadata):
        configuration = PaymentLinkNotificationConfigurationFactory(
            metadata=metadata
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_full_clean_rejects_expiration_equal_to_start(self):
        timestamp = timezone.now()
        configuration = PaymentLinkNotificationConfigurationFactory(
            starts_at=timestamp,
            expires_at=timestamp,
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "expires_at" in exc_info.value.message_dict

    def test_full_clean_rejects_expiration_before_start(self):
        timestamp = timezone.now()
        configuration = PaymentLinkNotificationConfigurationFactory(
            starts_at=timestamp,
            expires_at=timestamp - timedelta(seconds=1),
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "expires_at" in exc_info.value.message_dict

    def test_full_clean_rejects_active_configuration_without_activation_time(self):
        configuration = PaymentLinkNotificationConfigurationFactory(
            activated_at=None
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "activated_at" in exc_info.value.message_dict

    def test_full_clean_rejects_revoked_configuration_without_revocation_time(self):
        configuration = PaymentLinkNotificationConfigurationFactory(
            revoked=True,
            revoked_at=None,
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "revoked_at" in exc_info.value.message_dict

    def test_full_clean_rejects_active_failure_after_last_success(self):
        now = timezone.now()
        configuration = PaymentLinkNotificationConfigurationFactory(
            last_success_at=now - timedelta(minutes=1),
            last_failure_at=now,
        )

        with pytest.raises(ValidationError) as exc_info:
            configuration.full_clean()

        assert "last_failure_at" in exc_info.value.message_dict

    def test_is_expired_when_expiration_is_in_the_past(self):
        configuration = PaymentLinkNotificationConfigurationFactory(
            expires_at=timezone.now() - timedelta(seconds=1)
        )

        assert configuration.is_expired is True

    def test_is_not_expired_without_expiration(self):
        configuration = PaymentLinkNotificationConfigurationFactory(
            expires_at=None
        )

        assert configuration.is_expired is False

    def test_is_not_expired_before_expiration(self):
        configuration = PaymentLinkNotificationConfigurationFactory(
            expires_at=timezone.now() + timedelta(days=1)
        )

        assert configuration.is_expired is False

    def test_is_revoked_from_status(self):
        configuration = PaymentLinkNotificationConfigurationFactory(
            revoked=True
        )

        assert configuration.is_revoked is True

    def test_is_revoked_from_revocation_timestamp(self):
        configuration = PaymentLinkNotificationConfigurationFactory(
            revoked_at=timezone.now()
        )

        assert configuration.is_revoked is True

    def test_has_started_without_start_time(self):
        configuration = PaymentLinkNotificationConfigurationFactory(
            starts_at=None
        )

        assert configuration.has_started is True

    def test_has_started_when_start_time_is_past(self):
        configuration = PaymentLinkNotificationConfigurationFactory(
            starts_at=timezone.now() - timedelta(seconds=1)
        )

        assert configuration.has_started is True

    def test_has_not_started_when_start_time_is_future(self):
        configuration = PaymentLinkNotificationConfigurationFactory(
            starts_at=timezone.now() + timedelta(days=1)
        )

        assert configuration.has_started is False

    def test_is_active_for_enabled_active_configuration(self):
        configuration = PaymentLinkNotificationConfigurationFactory(active=True)

        assert configuration.is_active is True

    @pytest.mark.parametrize(
        "traits,overrides",
        [
            ({"inactive": True}, {}),
            ({"paused": True}, {}),
            ({"revoked": True}, {}),
            ({"active": True}, {"is_enabled": False}),
            (
                {"active": True},
                {"starts_at": timezone.now() + timedelta(days=1)},
            ),
            (
                {"active": True},
                {"expires_at": timezone.now() - timedelta(seconds=1)},
            ),
            (
                {"active": True},
                {"revoked_at": timezone.now()},
            ),
        ],
    )
    def test_is_active_rejects_ineligible_configurations(
        self, traits, overrides
    ):
        configuration = PaymentLinkNotificationConfigurationFactory(
            **traits,
            **overrides,
        )

        assert configuration.is_active is False

    def test_has_subscriptions_when_event_types_exist(self):
        configuration = PaymentLinkNotificationConfigurationFactory(
            with_subscriptions=True
        )

        assert configuration.has_subscriptions is True

    def test_has_no_subscriptions_when_event_types_are_empty(self):
        configuration = PaymentLinkNotificationConfigurationFactory(
            without_subscriptions=True
        )

        assert configuration.has_subscriptions is False

    def test_has_recipient_from_direct_destination(self):
        configuration = PaymentLinkNotificationConfigurationFactory(
            recipient="recipient@example.com",
            recipient_reference="",
        )

        assert configuration.has_recipient is True

    def test_has_recipient_from_external_reference(self):
        configuration = PaymentLinkNotificationConfigurationFactory(
            recipient="",
            recipient_reference="recipients/primary"
        )

        assert configuration.has_recipient is True

    def test_has_no_recipient_when_both_destinations_are_empty(self):
        configuration = PaymentLinkNotificationConfigurationFactory(
            recipient="",
            recipient_reference="",
        )

        assert configuration.has_recipient is False

    def test_has_recent_success_when_success_is_newer_than_failure(self):
        now = timezone.now()
        configuration = PaymentLinkNotificationConfigurationFactory(
            last_success_at=now,
            last_failure_at=now - timedelta(minutes=1),
        )

        assert configuration.has_recent_success is True

    def test_has_recent_success_when_there_is_no_failure(self):
        configuration = PaymentLinkNotificationConfigurationFactory(
            last_success_at=timezone.now(),
            last_failure_at=None,
        )

        assert configuration.has_recent_success is True

    def test_has_no_recent_success_when_failure_is_newer(self):
        now = timezone.now()
        configuration = PaymentLinkNotificationConfigurationFactory(
            last_success_at=now - timedelta(minutes=1),
            last_failure_at=now,
        )

        assert configuration.has_recent_success is False

    def test_has_no_recent_success_without_success(self):
        configuration = PaymentLinkNotificationConfigurationFactory(
            last_success_at=None,
            last_failure_at=None,
        )

        assert configuration.has_recent_success is False

    def test_subscribes_to_configured_event(self):
        event_type = PaymentLinkNotificationConfiguration.EventType.PAYMENT_SUCCESSFUL
        configuration = PaymentLinkNotificationConfigurationFactory(
            event_types=[event_type]
        )

        assert configuration.subscribes_to(event_type) is True

    def test_does_not_subscribe_to_unconfigured_event(self):
        configuration = PaymentLinkNotificationConfigurationFactory(
            event_types=[
                PaymentLinkNotificationConfiguration.EventType.PAYMENT_SUCCESSFUL
            ]
        )

        assert (
            configuration.subscribes_to(
                PaymentLinkNotificationConfiguration.EventType.PAYMENT_FAILED
            )
            is False
        )

    def test_custom_subscription_matches_any_event(self):
        configuration = PaymentLinkNotificationConfigurationFactory(
            event_types=[
                PaymentLinkNotificationConfiguration.EventType.CUSTOM
            ]
        )

        assert configuration.subscribes_to("application.custom_event") is True

    def test_activate_updates_fields_and_persists(self):
        configuration = PaymentLinkNotificationConfigurationFactory(
            inactive=True
        )
        activation_time = timezone.now() - timedelta(minutes=1)

        configuration.activate(activated_at=activation_time)

        configuration.refresh_from_db()

        assert configuration.status == configuration.Status.ACTIVE
        assert configuration.activated_at == activation_time
        assert configuration.revoked_at is None
        assert configuration.is_enabled is True

    def test_activate_uses_current_time_when_not_supplied(self):
        configuration = PaymentLinkNotificationConfigurationFactory(
            inactive=True
        )

        before = timezone.now()
        configuration.activate()
        after = timezone.now()

        assert before <= configuration.activated_at <= after

    def test_activate_can_skip_persistence(self):
        configuration = PaymentLinkNotificationConfigurationFactory(
            inactive=True
        )
        original_activation_time = configuration.activated_at
        activation_time = timezone.now()

        configuration.activate(activated_at=activation_time, save=False)

        assert configuration.status == configuration.Status.ACTIVE
        assert configuration.activated_at == activation_time
        assert configuration.is_enabled is True
        assert configuration.revoked_at is None

        configuration.refresh_from_db()

        assert configuration.status == configuration.Status.INACTIVE
        assert configuration.activated_at == original_activation_time

    def test_deactivate_updates_and_persists_enabled_flag(self):
        configuration = PaymentLinkNotificationConfigurationFactory(active=True)

        configuration.deactivate()

        configuration.refresh_from_db()

        assert configuration.is_enabled is False
        assert configuration.status == configuration.Status.ACTIVE

    def test_deactivate_can_skip_persistence(self):
        configuration = PaymentLinkNotificationConfigurationFactory(active=True)

        configuration.deactivate(save=False)

        assert configuration.is_enabled is False

        configuration.refresh_from_db()

        assert configuration.is_enabled is True

    def test_revoke_updates_fields_and_persists(self):
        configuration = PaymentLinkNotificationConfigurationFactory(active=True)
        revocation_time = timezone.now() - timedelta(minutes=1)

        configuration.revoke(revoked_at=revocation_time)

        configuration.refresh_from_db()

        assert configuration.status == configuration.Status.REVOKED
        assert configuration.revoked_at == revocation_time
        assert configuration.is_enabled is False

    def test_revoke_uses_current_time_when_not_supplied(self):
        configuration = PaymentLinkNotificationConfigurationFactory(active=True)

        before = timezone.now()
        configuration.revoke()
        after = timezone.now()

        assert before <= configuration.revoked_at <= after

    def test_revoke_can_skip_persistence(self):
        configuration = PaymentLinkNotificationConfigurationFactory(active=True)

        configuration.revoke(save=False)

        assert configuration.status == configuration.Status.REVOKED
        assert configuration.revoked_at is not None
        assert configuration.is_enabled is False

        configuration.refresh_from_db()

        assert configuration.status == configuration.Status.ACTIVE
        assert configuration.revoked_at is None
        assert configuration.is_enabled is True

    def test_record_success_updates_fields_and_persists(self):
        configuration = PaymentLinkNotificationConfigurationFactory(
            last_error="Previous delivery failure.",
            success_count=2,
        )
        occurrence_time = timezone.now() - timedelta(minutes=1)

        configuration.record_success(occurred_at=occurrence_time)

        configuration.refresh_from_db()

        assert configuration.last_triggered_at == occurrence_time
        assert configuration.last_success_at == occurrence_time
        assert configuration.last_error == ""
        assert configuration.success_count == 3

    def test_record_success_uses_current_time_when_not_supplied(self):
        configuration = PaymentLinkNotificationConfigurationFactory()

        before = timezone.now()
        configuration.record_success()
        after = timezone.now()

        assert before <= configuration.last_success_at <= after

    def test_record_success_can_skip_persistence(self):
        configuration = PaymentLinkNotificationConfigurationFactory(
            success_count=2
        )

        configuration.record_success(save=False)

        assert configuration.success_count == 3
        assert configuration.last_success_at is not None

        configuration.refresh_from_db()

        assert configuration.success_count == 2
        assert configuration.last_success_at is None

    def test_record_failure_updates_fields_and_persists(self):
        configuration = PaymentLinkNotificationConfigurationFactory(
            failure_count=2
        )
        occurrence_time = timezone.now() - timedelta(minutes=1)

        configuration.record_failure(
            "Provider unavailable",
            occurred_at=occurrence_time,
        )

        configuration.refresh_from_db()

        assert configuration.last_triggered_at == occurrence_time
        assert configuration.last_failure_at == occurrence_time
        assert configuration.last_error == "Provider unavailable"
        assert configuration.failure_count == 3

    def test_record_failure_converts_error_to_string(self):
        configuration = PaymentLinkNotificationConfigurationFactory()

        configuration.record_failure(ValueError("Delivery failed"), save=False)

        assert configuration.last_error == "Delivery failed"

    def test_record_failure_uses_current_time_when_not_supplied(self):
        configuration = PaymentLinkNotificationConfigurationFactory()

        before = timezone.now()
        configuration.record_failure("Delivery failed")
        after = timezone.now()

        assert before <= configuration.last_failure_at <= after

    def test_record_failure_can_skip_persistence(self):
        configuration = PaymentLinkNotificationConfigurationFactory(
            failure_count=2
        )

        configuration.record_failure("Delivery failed", save=False)

        assert configuration.failure_count == 3
        assert configuration.last_error == "Delivery failed"

        configuration.refresh_from_db()

        assert configuration.failure_count == 2
        assert configuration.last_failure_at is None
        assert configuration.last_error == ""

    def test_reset_failure_count_updates_and_persists(self):
        configuration = PaymentLinkNotificationConfigurationFactory(
            failure_count=5
        )

        configuration.reset_failure_count()

        configuration.refresh_from_db()

        assert configuration.failure_count == 0

    def test_reset_failure_count_can_skip_persistence(self):
        configuration = PaymentLinkNotificationConfigurationFactory(
            failure_count=5
        )

        configuration.reset_failure_count(save=False)

        assert configuration.failure_count == 0

        configuration.refresh_from_db()

        assert configuration.failure_count == 5

    def test_active_database_constraint_requires_activation_timestamp(self):
        configuration = PaymentLinkNotificationConfigurationFactory(
            inactive=True
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkNotificationConfiguration.objects.filter(
                    pk=configuration.pk
                ).update(
                    status=PaymentLinkNotificationConfiguration.Status.ACTIVE,
                    activated_at=None,
                )

    def test_revoked_database_constraint_requires_revocation_timestamp(self):
        configuration = PaymentLinkNotificationConfigurationFactory(
            inactive=True
        )

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkNotificationConfiguration.objects.filter(
                    pk=configuration.pk
                ).update(
                    status=PaymentLinkNotificationConfiguration.Status.REVOKED,
                    revoked_at=None,
                )