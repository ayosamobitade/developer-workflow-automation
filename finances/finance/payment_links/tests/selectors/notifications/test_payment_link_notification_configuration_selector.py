from datetime import timedelta
from uuid import uuid4

import pytest
from django.db import transaction
from django.utils import timezone

from core.finance.payment_links.models.notifications.payment_link_notification_configuration import (
    PaymentLinkNotificationConfiguration,
)
from core.finance.payment_links.selectors.notifications import (
    payment_link_notification_configuration_selector as selector,
)
from core.finance.payment_links.tests.factories.notifications.payment_link_notification_configuration_factory import (
    PaymentLinkNotificationConfigurationFactory,
)


Configuration = PaymentLinkNotificationConfiguration
Factory = PaymentLinkNotificationConfigurationFactory


@pytest.mark.django_db
class TestPaymentLinkNotificationConfigurationSelector:
    def test_get_queryset_returns_all_configurations(self):
        first = Factory()
        second = Factory()

        results = selector.get_queryset()

        assert results.count() == 2
        assert {item.pk for item in results} == {first.pk, second.pk}

    def test_get_queryset_selects_related_payment_link(self, django_assert_num_queries):
        configuration = Factory()

        with django_assert_num_queries(1):
            result = selector.get_queryset().get(pk=configuration.pk)

        with django_assert_num_queries(0):
            assert result.payment_link.pk == configuration.payment_link_id

    def test_get_by_id_returns_matching_configuration(self):
        configuration = Factory()

        result = selector.get_by_id(configuration.pk)

        assert result == configuration

    def test_get_by_id_accepts_string_uuid(self):
        configuration = Factory()

        result = selector.get_by_id(str(configuration.pk))

        assert result == configuration

    def test_get_by_id_returns_none_for_unknown_id(self):
        assert selector.get_by_id(uuid4()) is None

    def test_get_by_id_for_update_returns_matching_configuration(self):
        configuration = Factory()

        with transaction.atomic():
            result = selector.get_by_id_for_update(configuration.pk)

        assert result == configuration

    def test_get_by_id_for_update_returns_none_for_unknown_id(self):
        with transaction.atomic():
            result = selector.get_by_id_for_update(uuid4())

        assert result is None

    def test_list_configurations_without_filters_returns_all(self):
        first = Factory()
        second = Factory()

        results = selector.list_configurations()

        assert set(results.values_list("pk", flat=True)) == {
            first.pk,
            second.pk,
        }

    def test_list_configurations_filters_by_payment_link(self):
        first = Factory()
        second = Factory()

        results = selector.list_configurations(
            payment_link_id=first.payment_link_id,
        )

        assert set(results.values_list("pk", flat=True)) == {first.pk}
        assert second.pk not in results.values_list("pk", flat=True)

    def test_list_configurations_filters_by_channel(self):
        email = Factory(email=True)
        sms = Factory(sms=True)

        results = selector.list_configurations(channel=Configuration.NotificationChannel.EMAIL)

        assert set(results.values_list("pk", flat=True)) == {email.pk}
        assert sms.pk not in results.values_list("pk", flat=True)

    def test_list_configurations_filters_by_status(self):
        active = Factory()
        inactive = Factory(inactive=True)

        results = selector.list_configurations(status=Configuration.Status.ACTIVE)

        assert set(results.values_list("pk", flat=True)) == {active.pk}
        assert inactive.pk not in results.values_list("pk", flat=True)

    def test_list_configurations_filters_by_enabled_state(self):
        enabled = Factory()
        disabled = Factory(disabled=True)

        results = selector.list_configurations(is_enabled=True)

        assert set(results.values_list("pk", flat=True)) == {enabled.pk}
        assert disabled.pk not in results.values_list("pk", flat=True)

    def test_list_configurations_can_filter_for_disabled_state(self):
        enabled = Factory()
        disabled = Factory(disabled=True)

        results = selector.list_configurations(is_enabled=False)

        assert set(results.values_list("pk", flat=True)) == {disabled.pk}
        assert enabled.pk not in results.values_list("pk", flat=True)

    def test_list_configurations_filters_by_provider(self):
        matching = Factory(provider="provider-a")
        Factory(provider="provider-b")

        results = selector.list_configurations(provider="provider-a")

        assert set(results.values_list("pk", flat=True)) == {matching.pk}

    def test_list_configurations_filters_by_created_by(self):
        creator_id = uuid4()
        matching = Factory(created_by_id=creator_id)
        Factory()

        results = selector.list_configurations(created_by_id=creator_id)

        assert set(results.values_list("pk", flat=True)) == {matching.pk}

    def test_list_configurations_filters_by_updated_by(self):
        updater_id = uuid4()
        matching = Factory(updated_by_id=updater_id)
        Factory()

        results = selector.list_configurations(updated_by_id=updater_id)

        assert set(results.values_list("pk", flat=True)) == {matching.pk}

    def test_list_configurations_combines_multiple_filters(self):
        payment_link = Factory().payment_link
        matching = Factory(
            payment_link=payment_link,
            channel=Configuration.NotificationChannel.EMAIL,
            status=Configuration.Status.ACTIVE,
            is_enabled=True,
            provider="provider-a",
        )
        Factory(
            payment_link=payment_link,
            channel=Configuration.NotificationChannel.SMS,
            provider="provider-a",
        )
        Factory(
            channel=Configuration.NotificationChannel.EMAIL,
            provider="provider-a",
        )

        results = selector.list_configurations(
            payment_link_id=payment_link.pk,
            channel=Configuration.NotificationChannel.EMAIL,
            status=Configuration.Status.ACTIVE,
            is_enabled=True,
            provider="provider-a",
        )

        assert set(results.values_list("pk", flat=True)) == {matching.pk}

    def test_list_for_payment_link_returns_only_matching_configurations(self):
        payment_link = Factory().payment_link
        first = Factory(payment_link=payment_link)
        second = Factory(payment_link=payment_link)
        other = Factory()

        results = selector.list_for_payment_link(payment_link.pk)

        assert set(results.values_list("pk", flat=True)) == {
            first.pk,
            second.pk,
        }
        assert other.pk not in results.values_list("pk", flat=True)

    def test_list_for_payment_links_returns_configurations_for_all_supplied_links(self):
        first = Factory()
        second = Factory()
        unrelated = Factory()

        results = selector.list_for_payment_links(
            [first.payment_link_id, second.payment_link_id]
        )

        assert set(results.values_list("pk", flat=True)) == {
            first.pk,
            second.pk,
        }
        assert unrelated.pk not in results.values_list("pk", flat=True)

    def test_list_for_payment_links_accepts_tuple_of_ids(self):
        first = Factory()
        second = Factory()

        results = selector.list_for_payment_links(
            (first.payment_link_id, second.payment_link_id)
        )

        assert set(results.values_list("pk", flat=True)) == {
            first.pk,
            second.pk,
        }

    def test_list_for_payment_links_returns_empty_queryset_for_empty_ids(self):
        Factory()

        assert not selector.list_for_payment_links([]).exists()

    def test_list_by_channel_returns_matching_configurations(self):
        email = Factory(email=True)
        sms = Factory(sms=True)

        results = selector.list_by_channel(Configuration.NotificationChannel.EMAIL)

        assert set(results.values_list("pk", flat=True)) == {email.pk}
        assert sms.pk not in results.values_list("pk", flat=True)

    def test_list_by_status_returns_matching_configurations(self):
        active = Factory()
        inactive = Factory(inactive=True)

        results = selector.list_by_status(Configuration.Status.INACTIVE)

        assert set(results.values_list("pk", flat=True)) == {inactive.pk}
        assert active.pk not in results.values_list("pk", flat=True)

    def test_list_enabled_returns_only_enabled_configurations(self):
        enabled = Factory()
        disabled = Factory(disabled=True)

        results = selector.list_enabled()

        assert set(results.values_list("pk", flat=True)) == {enabled.pk}
        assert disabled.pk not in results.values_list("pk", flat=True)

    def test_list_disabled_returns_only_disabled_configurations(self):
        enabled = Factory()
        disabled = Factory(disabled=True)

        results = selector.list_disabled()

        assert set(results.values_list("pk", flat=True)) == {disabled.pk}
        assert enabled.pk not in results.values_list("pk", flat=True)

    def test_list_active_returns_configurations_satisfying_active_conditions(self):
        now = timezone.now()
        active = Factory()
        Factory(inactive=True)
        Factory(paused=True)
        Factory(revoked=True)
        Factory(disabled=True)
        Factory(starts_at=now + timedelta(minutes=5))
        Factory(expires_at=now - timedelta(minutes=5))
        Factory(revoked_at=now)

        results = selector.list_active(at=now)

        assert set(results.values_list("pk", flat=True)) == {active.pk}

    def test_list_active_includes_configuration_starting_at_exact_timestamp(self):
        now = timezone.now()
        configuration = Factory(starts_at=now)

        results = selector.list_active(at=now)

        assert configuration.pk in results.values_list("pk", flat=True)

    def test_list_active_excludes_configuration_expiring_at_exact_timestamp(self):
        now = timezone.now()
        configuration = Factory(expires_at=now)

        results = selector.list_active(at=now)

        assert configuration.pk not in results.values_list("pk", flat=True)

    def test_list_active_for_payment_link_filters_by_payment_link(self):
        payment_link = Factory().payment_link
        matching = Factory(payment_link=payment_link)
        Factory()

        results = selector.list_active_for_payment_link(payment_link.pk)

        assert set(results.values_list("pk", flat=True)) == {matching.pk}

    def test_list_active_by_channel_filters_by_channel(self):
        email = Factory(email=True)
        Factory(sms=True)

        results = selector.list_active_by_channel(
            Configuration.NotificationChannel.EMAIL
        )

        assert set(results.values_list("pk", flat=True)) == {email.pk}

    def test_list_active_for_payment_link_by_channel_combines_filters(self):
        payment_link = Factory().payment_link
        matching = Factory(
            payment_link=payment_link,
            channel=Configuration.NotificationChannel.EMAIL,
        )
        Factory(
            payment_link=payment_link,
            channel=Configuration.NotificationChannel.SMS,
        )
        Factory(channel=Configuration.NotificationChannel.EMAIL)

        results = selector.list_active_for_payment_link_by_channel(
            payment_link.pk,
            Configuration.NotificationChannel.EMAIL,
        )

        assert set(results.values_list("pk", flat=True)) == {matching.pk}

    def test_list_revoked_includes_revoked_status(self):
        revoked = Factory(revoked=True)
        Factory()

        results = selector.list_revoked()

        assert set(results.values_list("pk", flat=True)) == {revoked.pk}

    def test_list_revoked_includes_configuration_with_revoked_timestamp(self):
        configuration = Factory()
        configuration.revoked_at = timezone.now()
        configuration.save(update_fields=["revoked_at"])

        results = selector.list_revoked()

        assert configuration.pk in results.values_list("pk", flat=True)

    def test_list_expired_returns_configurations_expired_at_or_before_timestamp(self):
        now = timezone.now()
        expired = Factory(expires_at=now - timedelta(minutes=5))
        expires_now = Factory(expires_at=now)
        Factory(expires_at=now + timedelta(minutes=5))
        Factory()

        results = selector.list_expired(at=now)

        assert set(results.values_list("pk", flat=True)) == {
            expired.pk,
            expires_now.pk,
        }

    def test_list_not_expired_includes_unlimited_and_future_expiration(self):
        now = timezone.now()
        unlimited = Factory()
        future = Factory(expires_at=now + timedelta(days=1))
        Factory(expires_at=now - timedelta(days=1))

        results = selector.list_not_expired(at=now)

        assert set(results.values_list("pk", flat=True)) == {
            unlimited.pk,
            future.pk,
        }

    def test_list_not_started_returns_only_future_start_times(self):
        now = timezone.now()
        future = Factory(starts_at=now + timedelta(minutes=5))
        Factory()
        Factory(starts_at=now - timedelta(minutes=5))
        Factory(starts_at=now)

        results = selector.list_not_started(at=now)

        assert set(results.values_list("pk", flat=True)) == {future.pk}

    def test_list_started_includes_unrestricted_and_past_start_times(self):
        now = timezone.now()
        unrestricted = Factory()
        started = Factory(starts_at=now - timedelta(minutes=5))
        Factory(starts_at=now + timedelta(minutes=5))

        results = selector.list_started(at=now)

        assert set(results.values_list("pk", flat=True)) == {
            unrestricted.pk,
            started.pk,
        }

    def test_list_with_recipient_includes_direct_recipient(self):
        direct = Factory(recipient="customer@example.com")
        Factory(without_recipient=True)

        results = selector.list_with_recipient()

        assert direct.pk in results.values_list("pk", flat=True)

    def test_list_with_recipient_includes_recipient_reference(self):
        referenced = Factory(with_recipient_reference=True)
        Factory(without_recipient=True)

        results = selector.list_with_recipient()

        assert set(results.values_list("pk", flat=True)) == {referenced.pk}

    def test_list_without_recipient_returns_only_configurations_without_either_recipient(self):
        without_recipient = Factory(without_recipient=True)
        Factory()
        Factory(with_recipient_reference=True)

        results = selector.list_without_recipient()

        assert set(results.values_list("pk", flat=True)) == {
            without_recipient.pk
        }

    def test_list_with_subscriptions_returns_nonempty_event_lists(self):
        subscribed = Factory()
        Factory(without_subscriptions=True)

        results = selector.list_with_subscriptions()

        assert set(results.values_list("pk", flat=True)) == {subscribed.pk}

    def test_list_without_subscriptions_returns_empty_event_lists(self):
        unsubscribed = Factory(without_subscriptions=True)
        Factory()

        results = selector.list_without_subscriptions()

        assert set(results.values_list("pk", flat=True)) == {
            unsubscribed.pk
        }

    def test_list_subscribing_to_event_returns_direct_subscribers(self):
        event_type = Configuration.EventType.PAYMENT_SUCCESSFUL
        matching = Factory(event_types=[event_type])
        Factory(event_types=[Configuration.EventType.PAYMENT_FAILED])

        results = selector.list_subscribing_to_event(event_type)

        assert set(results.values_list("pk", flat=True)) == {matching.pk}

    def test_list_subscribing_to_event_includes_custom_wildcard_subscribers(self):
        event_type = Configuration.EventType.PAYMENT_SUCCESSFUL
        custom = Factory(custom_events=True)
        Factory(event_types=[Configuration.EventType.PAYMENT_FAILED])

        results = selector.list_subscribing_to_event(event_type)

        assert set(results.values_list("pk", flat=True)) == {custom.pk}

    def test_list_subscribing_to_event_for_payment_link_scopes_results(self):
        payment_link = Factory().payment_link
        event_type = Configuration.EventType.PAYMENT_SUCCESSFUL
        matching = Factory(
            payment_link=payment_link,
            event_types=[event_type],
        )
        Factory(event_types=[event_type])

        results = selector.list_subscribing_to_event_for_payment_link(
            payment_link.pk,
            event_type,
        )

        assert set(results.values_list("pk", flat=True)) == {matching.pk}

    def test_list_delivery_ready_returns_eligible_configurations(self):
        event_type = Configuration.EventType.PAYMENT_SUCCESSFUL
        matching = Factory(event_types=[event_type])
        Factory(without_recipient=True)
        Factory(without_subscriptions=True)
        Factory(inactive=True)
        Factory(disabled=True)
        Factory(revoked=True)

        results = selector.list_delivery_ready()

        assert set(results.values_list("pk", flat=True)) == {matching.pk}

    def test_list_delivery_ready_filters_by_event_type(self):
        event_type = Configuration.EventType.PAYMENT_SUCCESSFUL
        matching = Factory(event_types=[event_type])
        custom = Factory(custom_events=True)
        Factory(event_types=[Configuration.EventType.PAYMENT_FAILED])

        results = selector.list_delivery_ready(event_type=event_type)

        assert set(results.values_list("pk", flat=True)) == {
            matching.pk,
            custom.pk,
        }

    def test_list_delivery_ready_filters_by_payment_link(self):
        payment_link = Factory().payment_link
        matching = Factory(payment_link=payment_link)
        Factory()

        results = selector.list_delivery_ready(
            payment_link_id=payment_link.pk
        )

        assert set(results.values_list("pk", flat=True)) == {matching.pk}

    def test_list_delivery_ready_filters_by_channel(self):
        email = Factory(email=True)
        Factory(sms=True)

        results = selector.list_delivery_ready(
            channel=Configuration.NotificationChannel.EMAIL
        )

        assert set(results.values_list("pk", flat=True)) == {email.pk}

    def test_list_delivery_ready_combines_all_optional_filters(self):
        payment_link = Factory().payment_link
        event_type = Configuration.EventType.PAYMENT_SUCCESSFUL
        matching = Factory(
            payment_link=payment_link,
            channel=Configuration.NotificationChannel.EMAIL,
            event_types=[event_type],
        )
        Factory(
            payment_link=payment_link,
            channel=Configuration.NotificationChannel.SMS,
            event_types=[event_type],
        )
        Factory(
            channel=Configuration.NotificationChannel.EMAIL,
            event_types=[event_type],
        )
        Factory(
            payment_link=payment_link,
            channel=Configuration.NotificationChannel.EMAIL,
            event_types=[Configuration.EventType.PAYMENT_FAILED],
        )

        results = selector.list_delivery_ready(
            event_type=event_type,
            payment_link_id=payment_link.pk,
            channel=Configuration.NotificationChannel.EMAIL,
        )

        assert set(results.values_list("pk", flat=True)) == {matching.pk}

    def test_list_delivery_ready_respects_schedule_and_expiration(self):
        now = timezone.now()
        matching = Factory()
        Factory(starts_at=now + timedelta(minutes=5))
        Factory(expires_at=now - timedelta(minutes=5))

        results = selector.list_delivery_ready(at=now)

        assert set(results.values_list("pk", flat=True)) == {matching.pk}

    def test_list_by_provider_returns_matching_configurations(self):
        matching = Factory(provider="provider-a")
        Factory(provider="provider-b")

        results = selector.list_by_provider("provider-a")

        assert set(results.values_list("pk", flat=True)) == {matching.pk}

    def test_list_with_provider_configuration_returns_configured_references(self):
        matching = Factory(with_provider_configuration=True)
        Factory(provider_configuration_reference="")

        results = selector.list_with_provider_configuration()

        assert set(results.values_list("pk", flat=True)) == {matching.pk}

    def test_list_with_template_returns_configured_templates(self):
        matching = Factory(template_reference="template-a")
        Factory(template_reference="")

        results = selector.list_with_template()

        assert set(results.values_list("pk", flat=True)) == {matching.pk}

    def test_list_with_failures_returns_configurations_with_failure_count(self):
        matching = Factory(failure_count=2)
        Factory(failure_count=0)

        results = selector.list_with_failures()

        assert set(results.values_list("pk", flat=True)) == {matching.pk}

    def test_list_without_failures_returns_configurations_without_failures(self):
        matching = Factory(failure_count=0)
        Factory(failure_count=2)

        results = selector.list_without_failures()

        assert set(results.values_list("pk", flat=True)) == {matching.pk}

    def test_list_with_successes_returns_configurations_with_success_count(self):
        matching = Factory(success_count=3)
        Factory(success_count=0)

        results = selector.list_with_successes()

        assert set(results.values_list("pk", flat=True)) == {matching.pk}

    def test_list_with_recent_success_returns_successes_not_older_than_failures(self):
        now = timezone.now()
        successful = Factory(
            last_success_at=now,
            last_failure_at=None,
        )
        latest_success = Factory(
            last_success_at=now,
            last_failure_at=now - timedelta(minutes=5),
        )
        Factory(
            last_success_at=now - timedelta(minutes=5),
            last_failure_at=now,
        )
        Factory(last_success_at=None)

        results = selector.list_with_recent_success()

        assert set(results.values_list("pk", flat=True)) == {
            successful.pk,
            latest_success.pk,
        }

    def test_list_with_errors_returns_configurations_with_error_messages(self):
        matching = Factory(last_error="Delivery failed.")
        Factory(last_error="")

        results = selector.list_with_errors()

        assert set(results.values_list("pk", flat=True)) == {matching.pk}

    def test_list_triggered_since_includes_timestamp_boundary(self):
        since = timezone.now()
        matching = Factory(last_triggered_at=since)
        Factory(last_triggered_at=since - timedelta(seconds=1))
        Factory(last_triggered_at=None)

        results = selector.list_triggered_since(since)

        assert set(results.values_list("pk", flat=True)) == {matching.pk}

    def test_list_succeeded_since_returns_matching_successes(self):
        since = timezone.now()
        matching = Factory(last_success_at=since)
        Factory(last_success_at=since - timedelta(seconds=1))
        Factory(last_success_at=None)

        results = selector.list_succeeded_since(since)

        assert set(results.values_list("pk", flat=True)) == {matching.pk}

    def test_list_failed_since_returns_matching_failures(self):
        since = timezone.now()
        matching = Factory(last_failure_at=since)
        Factory(last_failure_at=since - timedelta(seconds=1))
        Factory(last_failure_at=None)

        results = selector.list_failed_since(since)

        assert set(results.values_list("pk", flat=True)) == {matching.pk}

    def test_list_created_between_includes_both_boundaries(self):
        first = Factory()
        second = Factory()
        outside = Factory()

        start = min(first.created_at, second.created_at)
        end = max(first.created_at, second.created_at)

        results = selector.list_created_between(start, end)

        assert first.pk in results.values_list("pk", flat=True)
        assert second.pk in results.values_list("pk", flat=True)
        assert outside.pk not in results.values_list("pk", flat=True)

    def test_list_updated_since_returns_matching_configurations(self):
        configuration = Factory()
        since = timezone.now() - timedelta(minutes=1)
        configuration.name = "Updated notification configuration"
        configuration.save(update_fields=["name", "updated_at"])

        results = selector.list_updated_since(since)

        assert configuration.pk in results.values_list("pk", flat=True)

    def test_list_created_by_returns_matching_creator(self):
        creator_id = uuid4()
        matching = Factory(created_by_id=creator_id)
        Factory()

        results = selector.list_created_by(creator_id)

        assert set(results.values_list("pk", flat=True)) == {matching.pk}

    def test_list_updated_by_returns_matching_updater(self):
        updater_id = uuid4()
        matching = Factory(updated_by_id=updater_id)
        Factory()

        results = selector.list_updated_by(updater_id)

        assert set(results.values_list("pk", flat=True)) == {matching.pk}

    def test_count_for_payment_link_returns_number_of_configurations(self):
        payment_link = Factory().payment_link
        Factory(payment_link=payment_link)
        Factory(payment_link=payment_link)
        Factory()

        assert selector.count_for_payment_link(payment_link.pk) == 2

    def test_count_for_payment_link_returns_zero_when_no_configurations_exist(self):
        payment_link = Factory().payment_link
        Factory()

        assert selector.count_for_payment_link(uuid4()) == 0
        assert selector.count_for_payment_link(payment_link.pk) == 1

    def test_count_active_for_payment_link_counts_only_active_configurations(self):
        payment_link = Factory().payment_link
        Factory(payment_link=payment_link)
        Factory(payment_link=payment_link, inactive=True)
        Factory(payment_link=payment_link, disabled=True)
        Factory()

        assert selector.count_active_for_payment_link(payment_link.pk) == 1

    def test_count_active_for_payment_link_respects_supplied_timestamp(self):
        payment_link = Factory().payment_link
        now = timezone.now()
        Factory(
            payment_link=payment_link,
            starts_at=now + timedelta(minutes=5),
        )
        Factory(
            payment_link=payment_link,
            expires_at=now - timedelta(minutes=5),
        )
        Factory(payment_link=payment_link)

        assert (
            selector.count_active_for_payment_link(
                payment_link.pk,
                at=now,
            )
            == 1
        )

    def test_exists_for_payment_link_returns_true_when_configuration_exists(self):
        configuration = Factory()

        assert selector.exists_for_payment_link(configuration.payment_link_id)

    def test_exists_for_payment_link_returns_false_when_none_exist(self):
        Factory()

        assert selector.exists_for_payment_link(uuid4()) is False

    def test_exists_active_for_payment_link_returns_true_for_active_configuration(self):
        configuration = Factory()

        assert selector.exists_active_for_payment_link(
            configuration.payment_link_id
        )

    def test_exists_active_for_payment_link_returns_false_without_active_configuration(self):
        configuration = Factory(inactive=True)

        assert (
            selector.exists_active_for_payment_link(
                configuration.payment_link_id
            )
            is False
        )

    def test_exists_active_for_payment_link_respects_supplied_timestamp(self):
        now = timezone.now()
        configuration = Factory(
            starts_at=now + timedelta(minutes=5)
        )

        assert (
            selector.exists_active_for_payment_link(
                configuration.payment_link_id,
                at=now,
            )
            is False
        )

    def test_exists_subscribing_to_event_returns_true_for_direct_subscription(self):
        event_type = Configuration.EventType.PAYMENT_SUCCESSFUL
        configuration = Factory(event_types=[event_type])

        assert selector.exists_subscribing_to_event(
            configuration.payment_link_id,
            event_type,
        )

    def test_exists_subscribing_to_event_returns_true_for_custom_subscription(self):
        configuration = Factory(custom_events=True)

        assert selector.exists_subscribing_to_event(
            configuration.payment_link_id,
            Configuration.EventType.PAYMENT_SUCCESSFUL,
        )

    def test_exists_subscribing_to_event_returns_false_without_matching_subscription(self):
        configuration = Factory(
            event_types=[Configuration.EventType.PAYMENT_FAILED]
        )

        assert (
            selector.exists_subscribing_to_event(
                configuration.payment_link_id,
                Configuration.EventType.PAYMENT_SUCCESSFUL,
            )
            is False
        )

    def test_exists_subscribing_to_event_is_scoped_to_payment_link(self):
        event_type = Configuration.EventType.PAYMENT_SUCCESSFUL
        Factory(event_types=[event_type])

        assert (
            selector.exists_subscribing_to_event(
                uuid4(),
                event_type,
            )
            is False
        )