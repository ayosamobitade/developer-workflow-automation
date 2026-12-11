from __future__ import annotations

from datetime import timedelta
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_links.services.notifications import (
    payment_link_notification_configuration_service as service,
)
from core.finance.payment_links.tests.factories.notifications.payment_link_notification_configuration_factory import (
    PaymentLinkNotificationConfigurationFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def configuration_factory():
    return PaymentLinkNotificationConfigurationFactory


@pytest.fixture
def configuration(configuration_factory):
    return configuration_factory()


@pytest.fixture
def payment_link(configuration):
    return configuration.payment_link


@pytest.fixture
def active_configuration_data(payment_link):
    return {
        "payment_link_id": payment_link.pk,
        "name": "Payment notification",
        "channel": "email",
        "event_types": ["payment.successful"],
        "recipient": "customer@example.com",
    }


class TestGetConfiguration:
    def test_get_configuration_returns_existing_configuration(self, configuration):
        result = service.get_configuration(configuration.pk)

        assert result == configuration

    def test_get_configuration_accepts_string_uuid(self, configuration):
        result = service.get_configuration(str(configuration.pk))

        assert result.pk == configuration.pk

    def test_get_configuration_returns_none_for_missing_configuration(self):
        assert service.get_configuration(uuid4()) is None

    def test_get_configuration_or_raise_returns_existing_configuration(
        self,
        configuration,
    ):
        result = service.get_configuration_or_raise(configuration.pk)

        assert result == configuration

    def test_get_configuration_or_raise_rejects_missing_configuration(self):
        missing_id = uuid4()

        with pytest.raises(ValidationError) as exc_info:
            service.get_configuration_or_raise(missing_id)

        assert "configuration_id" in exc_info.value.message_dict


class TestCreateConfiguration:
    def test_create_configuration_with_required_fields(
        self,
        active_configuration_data,
    ):
        result = service.create_configuration(**active_configuration_data)

        assert result.pk is not None
        assert result.payment_link_id == active_configuration_data["payment_link_id"]
        assert result.name == active_configuration_data["name"]
        assert result.channel == "email"
        assert result.event_types == ["payment.successful"]
        assert result.recipient == "customer@example.com"
        assert result.status == result.Status.ACTIVE
        assert result.is_enabled is True
        assert result.activated_at is not None

    def test_create_configuration_persists_optional_fields(
        self,
        active_configuration_data,
    ):
        now = timezone.now()
        created_by_id = uuid4()
        updated_by_id = uuid4()

        result = service.create_configuration(
            **active_configuration_data,
            recipient_reference="recipient-reference",
            template_reference="template-reference",
            provider="example-provider",
            provider_configuration_reference="secure-provider-reference",
            locale="en-US",
            timezone_name="Africa/Lagos",
            settings={"priority": "high"},
            metadata={"source": "checkout"},
            max_retries=5,
            retry_interval_seconds=120,
            starts_at=now,
            expires_at=now + timedelta(days=2),
            created_by_id=created_by_id,
            updated_by_id=updated_by_id,
        )

        assert result.recipient_reference == "recipient-reference"
        assert result.template_reference == "template-reference"
        assert result.provider == "example-provider"
        assert (
            result.provider_configuration_reference
            == "secure-provider-reference"
        )
        assert result.locale == "en-US"
        assert result.timezone_name == "Africa/Lagos"
        assert result.settings == {"priority": "high"}
        assert result.metadata == {"source": "checkout"}
        assert result.max_retries == 5
        assert result.retry_interval_seconds == 120
        assert result.starts_at == now
        assert result.expires_at == now + timedelta(days=2)
        assert result.created_by_id == created_by_id
        assert result.updated_by_id == updated_by_id

    def test_create_configuration_uses_empty_json_defaults(
        self,
        active_configuration_data,
    ):
        result = service.create_configuration(**active_configuration_data)

        assert result.settings == {}
        assert result.metadata == {}

    def test_create_configuration_supports_all_channels(
        self,
        active_configuration_data,
    ):
        for channel in (
            "email",
            "sms",
            "whatsapp",
            "webhook",
        ):
            result = service.create_configuration(
                **{
                    **active_configuration_data,
                    "channel": channel,
                }
            )

            assert result.channel == channel

    def test_create_configuration_can_be_created_inactive(
        self,
        active_configuration_data,
    ):
        result = service.create_configuration(
            **active_configuration_data,
            status="inactive",
        )

        assert result.status == result.Status.INACTIVE
        assert result.is_enabled is False
        assert result.activated_at is None

    def test_create_configuration_can_be_created_paused(
        self,
        active_configuration_data,
    ):
        result = service.create_configuration(
            **active_configuration_data,
            status="paused",
        )

        assert result.status == result.Status.PAUSED
        assert result.is_enabled is False
        assert result.activated_at is None

    def test_create_configuration_can_start_disabled(
        self,
        active_configuration_data,
    ):
        result = service.create_configuration(
            **active_configuration_data,
            is_enabled=False,
        )

        assert result.status == result.Status.ACTIVE
        assert result.is_enabled is False
        assert result.activated_at is not None

    def test_create_configuration_rejects_invalid_channel(
        self,
        active_configuration_data,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.create_configuration(
                **{
                    **active_configuration_data,
                    "channel": "push",
                }
            )

        assert "channel" in exc_info.value.message_dict

    def test_create_configuration_rejects_invalid_status(
        self,
        active_configuration_data,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.create_configuration(
                **active_configuration_data,
                status="pending",
            )

        assert "status" in exc_info.value.message_dict

    def test_create_configuration_rejects_revoked_status(
        self,
        active_configuration_data,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.create_configuration(
                **active_configuration_data,
                status="revoked",
            )

        assert "status" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "event_types",
        [
            "payment.successful",
            None,
            ["payment.successful", ""],
            ["payment.successful", "   "],
            ["payment.successful", 1],
            ["payment.successful", "payment.successful"],
        ],
    )
    def test_create_configuration_rejects_invalid_event_types(
        self,
        active_configuration_data,
        event_types,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.create_configuration(
                **{
                    **active_configuration_data,
                    "event_types": event_types,
                }
            )

        assert "event_types" in exc_info.value.message_dict

    def test_create_configuration_rejects_invalid_settings(
        self,
        active_configuration_data,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.create_configuration(
                **active_configuration_data,
                settings=["not", "a", "dictionary"],
            )

        assert "settings" in exc_info.value.message_dict

    def test_create_configuration_rejects_invalid_metadata(
        self,
        active_configuration_data,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.create_configuration(
                **active_configuration_data,
                metadata=["not", "a", "dictionary"],
            )

        assert "metadata" in exc_info.value.message_dict

    def test_create_configuration_rejects_expiration_before_start(
        self,
        active_configuration_data,
    ):
        now = timezone.now()

        with pytest.raises(ValidationError) as exc_info:
            service.create_configuration(
                **active_configuration_data,
                starts_at=now,
                expires_at=now - timedelta(seconds=1),
            )

        assert "expires_at" in exc_info.value.message_dict

    def test_create_configuration_rejects_nonexistent_payment_link(
        self,
        active_configuration_data,
    ):
        with pytest.raises(ValidationError):
            service.create_configuration(
                **{
                    **active_configuration_data,
                    "payment_link_id": uuid4(),
                }
            )


class TestUpdateConfiguration:
    def test_update_configuration_changes_editable_fields(self, configuration):
        result = service.update_configuration(
            configuration.pk,
            name="Updated notification",
            recipient="updated@example.com",
            provider="updated-provider",
            settings={"format": "compact"},
            metadata={"updated": True},
        )

        assert result.name == "Updated notification"
        assert result.recipient == "updated@example.com"
        assert result.provider == "updated-provider"
        assert result.settings == {"format": "compact"}
        assert result.metadata == {"updated": True}

    def test_update_configuration_updates_updated_by_id(self, configuration):
        user_id = uuid4()

        result = service.update_configuration(
            configuration.pk,
            updated_by_id=user_id,
            name="Updated notification",
        )

        assert result.updated_by_id == user_id

    def test_update_configuration_accepts_all_valid_channels(self, configuration):
        for channel in ("email", "sms", "whatsapp", "webhook"):
            result = service.update_configuration(
                configuration.pk,
                channel=channel,
            )

            assert result.channel == channel

    def test_update_configuration_rejects_invalid_channel(self, configuration):
        with pytest.raises(ValidationError) as exc_info:
            service.update_configuration(
                configuration.pk,
                channel="push",
            )

        assert "channel" in exc_info.value.message_dict

    def test_update_configuration_rejects_invalid_status(self, configuration):
        with pytest.raises(ValidationError) as exc_info:
            service.update_configuration(
                configuration.pk,
                status="pending",
            )

        assert "status" in exc_info.value.message_dict

    def test_update_configuration_rejects_invalid_event_types(self, configuration):
        with pytest.raises(ValidationError) as exc_info:
            service.update_configuration(
                configuration.pk,
                event_types=["payment.successful", "payment.successful"],
            )

        assert "event_types" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "field,value",
        [
            ("id", uuid4()),
            ("payment_link_id", uuid4()),
            ("created_by_id", uuid4()),
            ("created_at", timezone.now()),
            ("updated_at", timezone.now()),
            ("activated_at", timezone.now()),
            ("revoked_at", timezone.now()),
            ("last_triggered_at", timezone.now()),
            ("last_success_at", timezone.now()),
            ("last_failure_at", timezone.now()),
            ("last_error", "manual error"),
            ("success_count", 10),
            ("failure_count", 10),
        ],
    )
    def test_update_configuration_rejects_protected_fields(
        self,
        configuration,
        field,
        value,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.update_configuration(
                configuration.pk,
                **{field: value},
            )

        assert field in exc_info.value.message_dict

    def test_update_configuration_rejects_unknown_fields(self, configuration):
        with pytest.raises(ValidationError) as exc_info:
            service.update_configuration(
                configuration.pk,
                unsupported_field="value",
            )

        assert "unsupported_field" in exc_info.value.message_dict

    def test_update_configuration_rejects_invalid_settings(self, configuration):
        with pytest.raises(ValidationError) as exc_info:
            service.update_configuration(
                configuration.pk,
                settings=["invalid"],
            )

        assert "settings" in exc_info.value.message_dict

    def test_update_configuration_rejects_invalid_metadata(self, configuration):
        with pytest.raises(ValidationError) as exc_info:
            service.update_configuration(
                configuration.pk,
                metadata=["invalid"],
            )

        assert "metadata" in exc_info.value.message_dict

    def test_update_configuration_rejects_invalid_schedule(self, configuration):
        now = timezone.now()

        with pytest.raises(ValidationError) as exc_info:
            service.update_configuration(
                configuration.pk,
                starts_at=now,
                expires_at=now - timedelta(seconds=1),
            )

        assert "expires_at" in exc_info.value.message_dict

    def test_update_configuration_rejects_missing_configuration(self):
        with pytest.raises(ValidationError) as exc_info:
            service.update_configuration(
                uuid4(),
                name="Missing",
            )

        assert "configuration_id" in exc_info.value.message_dict

    def test_update_configuration_sets_activation_timestamp_when_activated(
        self,
        configuration,
    ):
        configuration.status = configuration.Status.INACTIVE
        configuration.is_enabled = False
        configuration.activated_at = None
        configuration.save(
            update_fields=["status", "is_enabled", "activated_at"]
        )

        result = service.update_configuration(
            configuration.pk,
            status=configuration.Status.ACTIVE,
        )

        assert result.activated_at is not None
        assert result.revoked_at is None

    def test_update_configuration_revoked_status_sets_revocation_timestamp(
        self,
        configuration,
    ):
        result = service.update_configuration(
            configuration.pk,
            status=configuration.Status.REVOKED,
        )

        assert result.status == configuration.Status.REVOKED
        assert result.revoked_at is not None
        assert result.is_enabled is False

    @pytest.mark.parametrize("status", ["inactive", "paused"])
    def test_update_configuration_disables_non_active_statuses(
        self,
        configuration,
        status,
    ):
        result = service.update_configuration(
            configuration.pk,
            status=status,
        )

        assert result.status == status
        assert result.is_enabled is False

    def test_update_configuration_clears_revocation_when_reactivated(
        self,
        configuration,
    ):
        configuration.revoke()
        result = service.update_configuration(
            configuration.pk,
            status=configuration.Status.ACTIVE,
        )

        assert result.status == configuration.Status.ACTIVE
        assert result.revoked_at is None


class TestDeleteConfiguration:
    def test_delete_configuration_removes_existing_record(self, configuration):
        configuration_id = configuration.pk

        result = service.delete_configuration(configuration_id)

        assert result is True
        assert service.get_configuration(configuration_id) is None

    def test_delete_configuration_returns_false_for_missing_record(self):
        assert service.delete_configuration(uuid4()) is False


class TestConfigurationListing:
    def test_list_configurations_returns_matching_records(
        self,
        configuration,
    ):
        result = service.list_configurations(
            payment_link_id=configuration.payment_link_id,
        )

        assert configuration in result

    def test_list_configurations_applies_all_filters(self, configuration):
        result = service.list_configurations(
            payment_link_id=configuration.payment_link_id,
            channel=configuration.channel,
            status=configuration.status,
            is_enabled=configuration.is_enabled,
            provider=configuration.provider,
            created_by_id=configuration.created_by_id,
            updated_by_id=configuration.updated_by_id,
        )

        assert configuration in result

    def test_list_configurations_rejects_invalid_channel(self):
        with pytest.raises(ValidationError) as exc_info:
            service.list_configurations(channel="push")

        assert "channel" in exc_info.value.message_dict

    def test_list_configurations_rejects_invalid_status(self):
        with pytest.raises(ValidationError) as exc_info:
            service.list_configurations(status="pending")

        assert "status" in exc_info.value.message_dict

    def test_list_for_payment_link_returns_link_configurations(
        self,
        configuration,
    ):
        result = service.list_for_payment_link(configuration.payment_link_id)

        assert configuration in result

    def test_list_for_payment_links_returns_configurations_for_multiple_links(
        self,
        configuration,
        configuration_factory,
    ):
        another_configuration = configuration_factory()

        result = service.list_for_payment_links(
            [
                configuration.payment_link_id,
                another_configuration.payment_link_id,
            ]
        )

        assert configuration in result
        assert another_configuration in result

    def test_list_active_for_payment_link_returns_active_records(
        self,
        configuration,
    ):
        result = service.list_active_for_payment_link(
            configuration.payment_link_id,
        )

        assert configuration in result

    def test_list_by_channel_returns_matching_records(self, configuration):
        result = service.list_by_channel(configuration.channel)

        assert configuration in result

    def test_list_by_channel_rejects_invalid_channel(self):
        with pytest.raises(ValidationError):
            service.list_by_channel("push")

    def test_list_by_status_returns_matching_records(self, configuration):
        result = service.list_by_status(configuration.status)

        assert configuration in result

    def test_list_by_status_rejects_invalid_status(self):
        with pytest.raises(ValidationError):
            service.list_by_status("pending")

    def test_list_delivery_ready_returns_eligible_configuration(
        self,
        configuration_factory,
        payment_link,
    ):
        configuration = configuration_factory(
            payment_link=payment_link,
            recipient="customer@example.com",
            event_types=["payment.successful"],
        )

        result = service.list_delivery_ready(
            payment_link_id=payment_link.pk,
            event_type="payment.successful",
        )

        assert configuration in result

    def test_list_delivery_ready_supports_custom_event_subscription(
        self,
        configuration_factory,
        payment_link,
    ):
        configuration = configuration_factory(
            payment_link=payment_link,
            event_types=["custom"],
            recipient="customer@example.com",
        )

        result = service.list_delivery_ready(
            payment_link_id=payment_link.pk,
            event_type="custom.event",
        )

        assert configuration in result

    def test_list_delivery_ready_excludes_configuration_without_recipient(
        self,
        configuration_factory,
        payment_link,
    ):
        configuration = configuration_factory(
            payment_link=payment_link,
            recipient="",
            recipient_reference="",
        )

        result = service.list_delivery_ready(
            payment_link_id=payment_link.pk,
        )

        assert configuration not in result

    def test_list_delivery_ready_excludes_configuration_without_subscriptions(
        self,
        configuration_factory,
        payment_link,
    ):
        configuration = configuration_factory(
            payment_link=payment_link,
            event_types=[],
        )

        result = service.list_delivery_ready(
            payment_link_id=payment_link.pk,
        )

        assert configuration not in result

    def test_list_delivery_ready_excludes_disabled_configuration(
        self,
        configuration_factory,
        payment_link,
    ):
        configuration = configuration_factory(
            payment_link=payment_link,
            is_enabled=False,
        )

        result = service.list_delivery_ready(
            payment_link_id=payment_link.pk,
        )

        assert configuration not in result

    def test_list_delivery_ready_rejects_invalid_channel(self):
        with pytest.raises(ValidationError) as exc_info:
            service.list_delivery_ready(channel="push")

        assert "channel" in exc_info.value.message_dict

    @pytest.mark.parametrize("event_type", ["", "   ", None])
    def test_list_delivery_ready_rejects_invalid_event_type(self, event_type):
        if event_type is None:
            pytest.skip("None means no event filter is requested.")

        with pytest.raises(ValidationError) as exc_info:
            service.list_delivery_ready(event_type=event_type)

        assert "event_type" in exc_info.value.message_dict


class TestConfigurationLifecycle:
    def test_activate_configuration_activates_record(self, configuration):
        configuration.status = configuration.Status.INACTIVE
        configuration.is_enabled = False
        configuration.activated_at = None
        configuration.save(
            update_fields=["status", "is_enabled", "activated_at"]
        )

        result = service.activate_configuration(configuration.pk)

        assert result.status == result.Status.ACTIVE
        assert result.is_enabled is True
        assert result.activated_at is not None
        assert result.revoked_at is None

    def test_activate_configuration_uses_supplied_timestamp(self, configuration):
        timestamp = timezone.now() - timedelta(minutes=5)

        result = service.activate_configuration(
            configuration.pk,
            activated_at=timestamp,
        )

        assert result.activated_at == timestamp

    def test_activate_configuration_updates_updated_by_id(self, configuration):
        user_id = uuid4()

        result = service.activate_configuration(
            configuration.pk,
            updated_by_id=user_id,
        )

        assert result.updated_by_id == user_id

    def test_activate_configuration_rejects_missing_record(self):
        with pytest.raises(ValidationError) as exc_info:
            service.activate_configuration(uuid4())

        assert "configuration_id" in exc_info.value.message_dict

    def test_deactivate_configuration_disables_record(self, configuration):
        result = service.deactivate_configuration(configuration.pk)

        assert result.is_enabled is False
        assert result.status == result.Status.ACTIVE
        assert result.revoked_at is None

    def test_deactivate_configuration_updates_updated_by_id(self, configuration):
        user_id = uuid4()

        result = service.deactivate_configuration(
            configuration.pk,
            updated_by_id=user_id,
        )

        assert result.updated_by_id == user_id

    def test_deactivate_configuration_rejects_missing_record(self):
        with pytest.raises(ValidationError):
            service.deactivate_configuration(uuid4())

    def test_pause_configuration_sets_paused_status(self, configuration):
        result = service.pause_configuration(configuration.pk)

        assert result.status == result.Status.PAUSED
        assert result.is_enabled is False

    def test_pause_configuration_updates_updated_by_id(self, configuration):
        user_id = uuid4()

        result = service.pause_configuration(
            configuration.pk,
            updated_by_id=user_id,
        )

        assert result.updated_by_id == user_id

    def test_pause_configuration_rejects_revoked_configuration(
        self,
        configuration,
    ):
        configuration.revoke()

        with pytest.raises(ValidationError) as exc_info:
            service.pause_configuration(configuration.pk)

        assert "status" in exc_info.value.message_dict

    def test_pause_configuration_rejects_missing_record(self):
        with pytest.raises(ValidationError):
            service.pause_configuration(uuid4())

    def test_revoke_configuration_revokes_record(self, configuration):
        result = service.revoke_configuration(configuration.pk)

        assert result.status == result.Status.REVOKED
        assert result.revoked_at is not None
        assert result.is_enabled is False

    def test_revoke_configuration_uses_supplied_timestamp(self, configuration):
        timestamp = timezone.now() - timedelta(minutes=5)

        result = service.revoke_configuration(
            configuration.pk,
            revoked_at=timestamp,
        )

        assert result.revoked_at == timestamp

    def test_revoke_configuration_updates_updated_by_id(self, configuration):
        user_id = uuid4()

        result = service.revoke_configuration(
            configuration.pk,
            updated_by_id=user_id,
        )

        assert result.updated_by_id == user_id

    def test_revoke_configuration_rejects_missing_record(self):
        with pytest.raises(ValidationError):
            service.revoke_configuration(uuid4())


class TestDeliveryTracking:
    def test_record_delivery_success_updates_delivery_history(
        self,
        configuration,
    ):
        result = service.record_delivery_success(configuration.pk)

        assert result.success_count == configuration.success_count + 1
        assert result.last_success_at is not None
        assert result.last_triggered_at == result.last_success_at
        assert result.last_error == ""

    def test_record_delivery_success_uses_supplied_timestamp(
        self,
        configuration,
    ):
        timestamp = timezone.now() - timedelta(minutes=5)

        result = service.record_delivery_success(
            configuration.pk,
            occurred_at=timestamp,
        )

        assert result.last_success_at == timestamp
        assert result.last_triggered_at == timestamp

    def test_record_delivery_success_updates_updated_by_id(self, configuration):
        user_id = uuid4()

        result = service.record_delivery_success(
            configuration.pk,
            updated_by_id=user_id,
        )

        assert result.updated_by_id == user_id

    def test_record_delivery_success_rejects_missing_record(self):
        with pytest.raises(ValidationError):
            service.record_delivery_success(uuid4())

    def test_record_delivery_failure_updates_delivery_history(
        self,
        configuration,
    ):
        result = service.record_delivery_failure(
            configuration.pk,
            "Provider unavailable",
        )

        assert result.failure_count == configuration.failure_count + 1
        assert result.last_failure_at is not None
        assert result.last_triggered_at == result.last_failure_at
        assert result.last_error == "Provider unavailable"

    def test_record_delivery_failure_uses_supplied_timestamp(
        self,
        configuration,
    ):
        timestamp = timezone.now() - timedelta(minutes=5)

        result = service.record_delivery_failure(
            configuration.pk,
            "Temporary delivery failure",
            occurred_at=timestamp,
        )

        assert result.last_failure_at == timestamp
        assert result.last_triggered_at == timestamp

    def test_record_delivery_failure_updates_updated_by_id(self, configuration):
        user_id = uuid4()

        result = service.record_delivery_failure(
            configuration.pk,
            "Delivery failed",
            updated_by_id=user_id,
        )

        assert result.updated_by_id == user_id

    @pytest.mark.parametrize("error", ["", "   ", None])
    def test_record_delivery_failure_rejects_empty_error(
        self,
        configuration,
        error,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.record_delivery_failure(
                configuration.pk,
                error,
            )

        assert "error" in exc_info.value.message_dict

    def test_record_delivery_failure_rejects_missing_record(self):
        with pytest.raises(ValidationError):
            service.record_delivery_failure(
                uuid4(),
                "Delivery failed",
            )

    def test_reset_delivery_failure_count_resets_counter(self, configuration):
        configuration.failure_count = 5
        configuration.save(update_fields=["failure_count"])

        result = service.reset_delivery_failure_count(configuration.pk)

        assert result.failure_count == 0

    def test_reset_delivery_failure_count_updates_updated_by_id(
        self,
        configuration,
    ):
        user_id = uuid4()

        result = service.reset_delivery_failure_count(
            configuration.pk,
            updated_by_id=user_id,
        )

        assert result.updated_by_id == user_id

    def test_reset_delivery_failure_count_rejects_missing_record(self):
        with pytest.raises(ValidationError):
            service.reset_delivery_failure_count(uuid4())


class TestEventSubscriptions:
    def test_configuration_subscribes_to_explicit_event(self, configuration):
        configuration.event_types = ["payment.successful"]
        configuration.save(update_fields=["event_types"])

        assert service.configuration_subscribes_to_event(
            configuration.pk,
            "payment.successful",
        ) is True

    def test_configuration_subscribes_to_custom_event_wildcard(
        self,
        configuration,
    ):
        configuration.event_types = ["custom"]
        configuration.save(update_fields=["event_types"])

        assert service.configuration_subscribes_to_event(
            configuration.pk,
            "some.custom.event",
        ) is True

    def test_configuration_does_not_subscribe_to_unmatched_event(
        self,
        configuration,
    ):
        configuration.event_types = ["payment.successful"]
        configuration.save(update_fields=["event_types"])

        assert service.configuration_subscribes_to_event(
            configuration.pk,
            "payment.failed",
        ) is False

    def test_configuration_subscribes_to_event_returns_false_for_missing_record(
        self,
    ):
        assert service.configuration_subscribes_to_event(
            uuid4(),
            "payment.successful",
        ) is False

    @pytest.mark.parametrize("event_type", ["", "   "])
    def test_configuration_subscribes_to_event_rejects_invalid_event_type(
        self,
        configuration,
        event_type,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.configuration_subscribes_to_event(
                configuration.pk,
                event_type,
            )

        assert "event_type" in exc_info.value.message_dict

    def test_list_subscribing_to_event_returns_matching_records(
        self,
        configuration,
    ):
        configuration.event_types = ["payment.successful"]
        configuration.save(update_fields=["event_types"])

        result = service.list_subscribing_to_event("payment.successful")

        assert configuration in result

    def test_list_subscribing_to_event_includes_custom_subscribers(
        self,
        configuration,
    ):
        configuration.event_types = ["custom"]
        configuration.save(update_fields=["event_types"])

        result = service.list_subscribing_to_event("custom.application.event")

        assert configuration in result

    def test_list_subscribing_to_event_for_payment_link_filters_by_link(
        self,
        configuration,
    ):
        configuration.event_types = ["payment.successful"]
        configuration.save(update_fields=["event_types"])

        result = service.list_subscribing_to_event_for_payment_link(
            configuration.payment_link_id,
            "payment.successful",
        )

        assert configuration in result

    @pytest.mark.parametrize("event_type", ["", "   "])
    def test_list_subscribing_to_event_rejects_invalid_event_type(
        self,
        event_type,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.list_subscribing_to_event(event_type)

        assert "event_type" in exc_info.value.message_dict

    @pytest.mark.parametrize("event_type", ["", "   "])
    def test_list_subscribing_to_event_for_payment_link_rejects_invalid_event_type(
        self,
        configuration,
        event_type,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.list_subscribing_to_event_for_payment_link(
                configuration.payment_link_id,
                event_type,
            )

        assert "event_type" in exc_info.value.message_dict

    @pytest.mark.parametrize("event_type", ["", "   "])
    def test_payment_link_has_subscription_rejects_invalid_event_type(
        self,
        configuration,
        event_type,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.payment_link_has_subscription(
                configuration.payment_link_id,
                event_type,
            )

        assert "event_type" in exc_info.value.message_dict


class TestPaymentLinkConfigurationAggregates:
    def test_count_for_payment_link_returns_configuration_count(
        self,
        configuration,
        configuration_factory,
    ):
        configuration_factory(payment_link=configuration.payment_link)

        assert (
            service.count_for_payment_link(configuration.payment_link_id)
            == 2
        )

    def test_count_active_for_payment_link_returns_active_count(
        self,
        configuration,
        configuration_factory,
    ):
        configuration_factory(
            payment_link=configuration.payment_link,
            status="inactive",
            is_enabled=False,
        )

        assert (
            service.count_active_for_payment_link(configuration.payment_link_id)
            == 1
        )

    def test_has_configurations_for_payment_link_returns_true(
        self,
        configuration,
    ):
        assert (
            service.has_configurations_for_payment_link(
                configuration.payment_link_id
            )
            is True
        )

    def test_has_configurations_for_payment_link_returns_false(self):
        assert service.has_configurations_for_payment_link(uuid4()) is False

    def test_has_active_configurations_for_payment_link_returns_true(
        self,
        configuration,
    ):
        assert (
            service.has_active_configurations_for_payment_link(
                configuration.payment_link_id
            )
            is True
        )

    def test_has_active_configurations_for_payment_link_returns_false(
        self,
        configuration,
    ):
        configuration.deactivate()

        assert (
            service.has_active_configurations_for_payment_link(
                configuration.payment_link_id
            )
            is False
        )

    def test_payment_link_has_subscription_returns_true(self, configuration):
        configuration.event_types = ["payment.successful"]
        configuration.save(update_fields=["event_types"])

        assert service.payment_link_has_subscription(
            configuration.payment_link_id,
            "payment.successful",
        ) is True

    def test_payment_link_has_subscription_supports_custom_wildcard(
        self,
        configuration,
    ):
        configuration.event_types = ["custom"]
        configuration.save(update_fields=["event_types"])

        assert service.payment_link_has_subscription(
            configuration.payment_link_id,
            "custom.application.event",
        ) is True

    def test_payment_link_has_subscription_returns_false_without_match(
        self,
        configuration,
    ):
        configuration.event_types = ["payment.successful"]
        configuration.save(update_fields=["event_types"])

        assert service.payment_link_has_subscription(
            configuration.payment_link_id,
            "payment.failed",
        ) is False