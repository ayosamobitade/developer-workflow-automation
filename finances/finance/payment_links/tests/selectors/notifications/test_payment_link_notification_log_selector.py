from __future__ import annotations

from datetime import timedelta
from uuid import uuid4

import pytest
from django.utils import timezone

from core.finance.payment_links.selectors.notifications import (
    payment_link_notification_log_selector as selector,
)
from core.finance.payment_links.tests.factories.notifications.payment_link_notification_log_factory import (
    PaymentLinkNotificationLogFactory,
)


pytestmark = pytest.mark.django_db


def create_log(**kwargs):
    """Create a notification log using the project's model factory."""
    return PaymentLinkNotificationLogFactory.create(**kwargs)


def create_processing_log(**kwargs):
    """Create a valid processing notification log."""
    log = create_log(**kwargs)
    log.mark_processing()
    log.refresh_from_db()
    return log


def create_succeeded_log(**kwargs):
    """Create a valid successful notification log."""
    log = create_processing_log(**kwargs)
    log.mark_succeeded()
    log.refresh_from_db()
    return log


def create_failed_log(
    *,
    error_message: str = "Delivery failed",
    error_code: str = "DELIVERY_ERROR",
    is_retryable: bool = False,
    retry_after=None,
    **kwargs,
):
    """Create a valid failed notification log."""
    log = create_processing_log(**kwargs)
    log.mark_failed(
        error_message,
        error_code=error_code,
        is_retryable=is_retryable,
        retry_after=retry_after,
    )
    log.refresh_from_db()
    return log


class TestGetQueryset:
    def test_returns_queryset(self):
        log = create_log()

        queryset = selector.get_queryset()

        assert log in queryset

    def test_selects_configuration_and_payment_link_relations(self):
        log = create_log()

        selected = selector.get_queryset().get(pk=log.pk)

        assert selected._state.fields_cache.get("configuration") is not None
        assert (
            selected.configuration._state.fields_cache.get("payment_link")
            is not None
        )

    def test_uses_model_default_ordering(self):
        first = create_log()
        second = create_log()

        queryset = selector.get_queryset()

        assert list(queryset[:2]) == [second, first]


class TestGetById:
    def test_returns_existing_log(self):
        log = create_log()

        result = selector.get_by_id(log.id)

        assert result is not None
        assert result.pk == log.pk

    def test_accepts_string_uuid(self):
        log = create_log()

        result = selector.get_by_id(str(log.id))

        assert result is not None
        assert result.pk == log.pk

    def test_returns_none_for_unknown_id(self):
        assert selector.get_by_id(uuid4()) is None

    def test_returns_none_for_unknown_string_id(self):
        assert selector.get_by_id(str(uuid4())) is None


class TestGetByIdForUpdate:
    def test_returns_existing_log(self):
        log = create_log()

        result = selector.get_by_id_for_update(log.id)

        assert result is not None
        assert result.pk == log.pk

    def test_returns_none_for_unknown_id(self):
        assert selector.get_by_id_for_update(uuid4()) is None

    def test_selects_related_configuration(self):
        log = create_log()

        result = selector.get_by_id_for_update(log.id)

        assert result is not None
        assert result._state.fields_cache.get("configuration") is not None

    def test_selects_related_payment_link(self):
        log = create_log()

        result = selector.get_by_id_for_update(log.id)

        assert result is not None
        assert (
            result.configuration._state.fields_cache.get("payment_link")
            is not None
        )


class TestListLogs:
    def test_returns_all_logs_when_no_filters_are_supplied(self):
        first = create_log()
        second = create_log()

        results = selector.list_logs()

        assert set(results.values_list("id", flat=True)) == {
            first.id,
            second.id,
        }

    def test_filters_by_configuration_id(self):
        first = create_log()
        second = create_log()

        results = selector.list_logs(
            configuration_id=first.configuration_id
        )

        assert first in results
        assert second not in results

    def test_filters_by_payment_link_id(self):
        log = create_log()

        results = selector.list_logs(
            payment_link_id=log.configuration.payment_link_id
        )

        assert log in results

    def test_filters_by_event_type(self):
        matching = create_log(event_type="payment.completed")
        create_log(event_type="payment.failed")

        results = selector.list_logs(event_type="payment.completed")

        assert list(results) == [matching]

    def test_filters_by_event_reference(self):
        matching = create_log(event_reference="payment-reference-001")
        create_log(event_reference="payment-reference-002")

        results = selector.list_logs(
            event_reference="payment-reference-001"
        )

        assert list(results) == [matching]

    def test_filters_by_channel(self):
        matching = create_log(channel="email")
        create_log(channel="sms")

        results = selector.list_logs(channel="email")

        assert list(results) == [matching]

    def test_filters_by_status(self):
        matching = create_log()
        matching.mark_processing()
        create_log()

        results = selector.list_logs(status="processing")

        assert list(results) == [matching]

    def test_filters_by_attempt_type(self):
        matching = create_log(attempt_type="retry")
        create_log(attempt_type="initial")

        results = selector.list_logs(attempt_type="retry")

        assert list(results) == [matching]

    def test_filters_by_attempt_number(self):
        matching = create_log(attempt_number=3)
        create_log(attempt_number=1)

        results = selector.list_logs(attempt_number=3)

        assert list(results) == [matching]

    def test_filters_by_provider(self):
        matching = create_log(provider="provider-a")
        create_log(provider="provider-b")

        results = selector.list_logs(provider="provider-a")

        assert list(results) == [matching]

    def test_filters_by_provider_message_id(self):
        matching = create_log(provider_message_id="message-001")
        create_log(provider_message_id="message-002")

        results = selector.list_logs(
            provider_message_id="message-001"
        )

        assert list(results) == [matching]

    def test_filters_by_error_code(self):
        matching = create_failed_log(error_code="TEMPORARY_ERROR")
        create_failed_log(error_code="PERMANENT_ERROR")

        results = selector.list_logs(error_code="TEMPORARY_ERROR")

        assert list(results) == [matching]

    def test_filters_by_retryable_flag(self):
        matching = create_failed_log(is_retryable=True)
        create_failed_log(is_retryable=False)

        results = selector.list_logs(is_retryable=True)

        assert list(results) == [matching]

    def test_filters_by_triggered_by_id(self):
        actor_id = uuid4()
        matching = create_log(triggered_by_id=actor_id)
        create_log(triggered_by_id=uuid4())

        results = selector.list_logs(triggered_by_id=actor_id)

        assert list(results) == [matching]

    def test_filters_by_correlation_id(self):
        matching = create_log(correlation_id="correlation-001")
        create_log(correlation_id="correlation-002")

        results = selector.list_logs(correlation_id="correlation-001")

        assert list(results) == [matching]

    def test_filters_by_idempotency_key(self):
        matching = create_log(idempotency_key="idempotency-001")
        create_log(idempotency_key="idempotency-002")

        results = selector.list_logs(idempotency_key="idempotency-001")

        assert list(results) == [matching]

    def test_filters_by_created_date_range(self):
        matching = create_log()
        create_log()

        now = timezone.now()

        results = selector.list_logs(
            created_after=now - timedelta(minutes=1),
            created_before=now + timedelta(minutes=1),
        )

        assert matching in results

    def test_filters_by_scheduled_date_range(self):
        matching = create_log(
            scheduled_at=timezone.now() + timedelta(minutes=10)
        )
        create_log(scheduled_at=timezone.now() + timedelta(days=2))

        results = selector.list_logs(
            scheduled_after=timezone.now(),
            scheduled_before=timezone.now() + timedelta(hours=1),
        )

        assert matching in results

    def test_filters_by_completed_date_range(self):
        matching = create_succeeded_log()
        create_succeeded_log()

        now = timezone.now()

        results = selector.list_logs(
            completed_after=now - timedelta(minutes=1),
            completed_before=now + timedelta(minutes=1),
        )

        assert matching in results

    def test_combines_multiple_filter_arguments(self):
        matching = create_log(
            event_type="payment.completed",
            channel="email",
            provider="provider-a",
            correlation_id="correlation-match",
        )
        create_log(
            event_type="payment.completed",
            channel="sms",
            provider="provider-a",
            correlation_id="correlation-match",
        )
        create_log(
            event_type="payment.failed",
            channel="email",
            provider="provider-a",
            correlation_id="correlation-match",
        )

        results = selector.list_logs(
            event_type="payment.completed",
            channel="email",
            provider="provider-a",
            correlation_id="correlation-match",
        )

        assert list(results) == [matching]

    def test_ignores_optional_filters_when_values_are_none(self):
        log = create_log()

        results = selector.list_logs(
            configuration_id=None,
            payment_link_id=None,
            event_type=None,
            event_reference=None,
            channel=None,
            status=None,
            attempt_type=None,
            attempt_number=None,
            provider=None,
            provider_message_id=None,
            error_code=None,
            is_retryable=None,
            triggered_by_id=None,
            correlation_id=None,
            idempotency_key=None,
            created_after=None,
            created_before=None,
            scheduled_after=None,
            scheduled_before=None,
            completed_after=None,
            completed_before=None,
        )

        assert log in results


class TestConfigurationAndPaymentLinkLists:
    def test_list_for_configuration(self):
        log = create_log()

        results = selector.list_for_configuration(
            log.configuration_id
        )

        assert log in results

    def test_list_for_configurations(self):
        first = create_log()
        second = create_log()
        unrelated = create_log()

        results = selector.list_for_configurations(
            [first.configuration_id, second.configuration_id]
        )

        assert first in results
        assert second in results
        assert unrelated not in results

    def test_list_for_configurations_accepts_empty_iterable(self):
        create_log()

        assert not selector.list_for_configurations([]).exists()

    def test_list_for_payment_link(self):
        log = create_log()

        results = selector.list_for_payment_link(
            log.configuration.payment_link_id
        )

        assert log in results

    def test_list_for_payment_links(self):
        first = create_log()
        second = create_log()

        results = selector.list_for_payment_links(
            [
                first.configuration.payment_link_id,
                second.configuration.payment_link_id,
            ]
        )

        assert first in results
        assert second in results

    def test_list_for_payment_links_accepts_empty_iterable(self):
        create_log()

        assert not selector.list_for_payment_links([]).exists()

    def test_list_for_configuration_by_status(self):
        matching = create_log()
        matching.mark_processing()
        create_log()

        results = selector.list_for_configuration_by_status(
            matching.configuration_id,
            "processing",
        )

        assert list(results) == [matching]

    def test_list_for_payment_link_by_status(self):
        matching = create_log()
        matching.mark_processing()

        results = selector.list_for_payment_link_by_status(
            matching.configuration.payment_link_id,
            "processing",
        )

        assert list(results) == [matching]

    def test_list_for_configuration_by_event(self):
        matching = create_log(event_type="payment.completed")
        create_log(event_type="payment.failed")

        results = selector.list_for_configuration_by_event(
            matching.configuration_id,
            "payment.completed",
        )

        assert list(results) == [matching]

    def test_list_for_payment_link_by_event(self):
        matching = create_log(event_type="payment.completed")

        results = selector.list_for_payment_link_by_event(
            matching.configuration.payment_link_id,
            "payment.completed",
        )

        assert list(results) == [matching]

    def test_list_latest_for_configuration_orders_newest_first(self):
        first = create_log()
        second = create_log(configuration=first.configuration)

        results = selector.list_latest_for_configuration(
            first.configuration_id
        )

        assert list(results) == [second, first]

    def test_list_latest_for_payment_link_orders_newest_first(self):
        first = create_log()
        second = create_log(
            configuration=first.configuration
        )

        results = selector.list_latest_for_payment_link(
            first.configuration.payment_link_id
        )

        assert list(results) == [second, first]


class TestBasicFilterLists:
    def test_list_by_status(self):
        matching = create_log()
        matching.mark_processing()
        create_log()

        assert list(selector.list_by_status("processing")) == [matching]

    def test_list_by_channel(self):
        matching = create_log(channel="whatsapp")
        create_log(channel="email")

        assert list(selector.list_by_channel("whatsapp")) == [matching]

    def test_list_by_provider(self):
        matching = create_log(provider="provider-a")
        create_log(provider="provider-b")

        assert list(selector.list_by_provider("provider-a")) == [matching]

    def test_list_by_event_type(self):
        matching = create_log(event_type="payment.completed")
        create_log(event_type="payment.failed")

        assert list(
            selector.list_by_event_type("payment.completed")
        ) == [matching]

    def test_list_by_event_reference(self):
        matching = create_log(event_reference="event-001")
        create_log(event_reference="event-002")

        assert list(
            selector.list_by_event_reference("event-001")
        ) == [matching]

    def test_list_by_error_code(self):
        matching = create_failed_log(error_code="PROVIDER_ERROR")
        create_failed_log(error_code="NETWORK_ERROR")

        assert list(
            selector.list_by_error_code("PROVIDER_ERROR")
        ) == [matching]

    def test_list_by_provider_message_id(self):
        matching = create_log(provider_message_id="message-001")
        create_log(provider_message_id="message-002")

        assert list(
            selector.list_by_provider_message_id("message-001")
        ) == [matching]

    def test_list_by_correlation_id(self):
        matching = create_log(correlation_id="correlation-001")
        create_log(correlation_id="correlation-002")

        assert list(
            selector.list_by_correlation_id("correlation-001")
        ) == [matching]

    def test_list_by_idempotency_key(self):
        matching = create_log(idempotency_key="key-001")
        create_log(idempotency_key="key-002")

        assert list(
            selector.list_by_idempotency_key("key-001")
        ) == [matching]

    def test_list_by_triggered_by(self):
        actor_id = uuid4()
        matching = create_log(triggered_by_id=actor_id)
        create_log(triggered_by_id=uuid4())

        assert list(selector.list_by_triggered_by(actor_id)) == [matching]

    def test_list_by_attempt_number(self):
        matching = create_log(attempt_number=2)
        create_log(attempt_number=1)

        assert list(selector.list_by_attempt_number(2)) == [matching]


class TestStatusLists:
    def test_list_pending(self):
        matching = create_log()
        create_processing_log()

        assert list(selector.list_pending()) == [matching]

    def test_list_processing(self):
        matching = create_processing_log()
        create_log()

        assert list(selector.list_processing()) == [matching]

    def test_list_succeeded(self):
        matching = create_succeeded_log()
        create_log()

        assert list(selector.list_succeeded()) == [matching]

    def test_list_failed(self):
        matching = create_failed_log()
        create_log()

        assert list(selector.list_failed()) == [matching]

    def test_list_skipped(self):
        matching = create_log()
        matching.mark_skipped("Not applicable")
        matching.refresh_from_db()
        create_log()

        assert list(selector.list_skipped()) == [matching]

    def test_list_cancelled(self):
        matching = create_log()
        matching.mark_cancelled("Cancelled by requester")
        matching.refresh_from_db()
        create_log()

        assert list(selector.list_cancelled()) == [matching]

    def test_list_final_includes_all_final_statuses(self):
        succeeded = create_succeeded_log()
        failed = create_failed_log()

        skipped = create_log()
        skipped.mark_skipped()
        skipped.refresh_from_db()

        cancelled = create_log()
        cancelled.mark_cancelled()
        cancelled.refresh_from_db()

        create_log()
        create_processing_log()

        results = selector.list_final()

        assert {succeeded, failed, skipped, cancelled} == set(results)

    def test_list_non_final_excludes_final_statuses(self):
        pending = create_log()
        processing = create_processing_log()
        create_succeeded_log()
        create_failed_log()

        results = selector.list_non_final()

        assert pending in results
        assert processing in results
        assert results.count() == 2

    def test_list_retryable_failures(self):
        matching = create_failed_log(is_retryable=True)
        create_failed_log(is_retryable=False)
        create_log()

        assert list(selector.list_retryable_failures()) == [matching]

    def test_list_non_retryable_failures(self):
        matching = create_failed_log(is_retryable=False)
        create_failed_log(is_retryable=True)

        assert list(selector.list_non_retryable_failures()) == [matching]

    def test_list_retries(self):
        matching = create_log(attempt_type="retry")
        create_log(attempt_type="initial")

        assert list(selector.list_retries()) == [matching]

    def test_list_initial_attempts(self):
        matching = create_log(attempt_type="initial")
        create_log(attempt_type="retry")

        assert list(selector.list_initial_attempts()) == [matching]


class TestRecipientProviderAndErrorLists:
    def test_list_with_recipient_includes_recipient(self):
        matching = create_log(recipient="customer@example.com")
        create_log()

        assert list(selector.list_with_recipient()) == [matching]

    def test_list_with_recipient_includes_recipient_reference(self):
        matching = create_log(recipient_reference="recipient-ref-001")
        create_log()

        assert list(selector.list_with_recipient()) == [matching]

    def test_list_without_recipient(self):
        matching = create_log(recipient="", recipient_reference="")
        create_log(recipient="customer@example.com")

        assert matching in selector.list_without_recipient()
        assert selector.list_without_recipient().count() == 1

    def test_list_with_provider_message_id(self):
        matching = create_log(provider_message_id="message-001")
        create_log(provider_message_id="")

        assert list(selector.list_with_provider_message_id()) == [matching]

    def test_list_without_provider_message_id(self):
        matching = create_log(provider_message_id="")
        create_log(provider_message_id="message-001")

        assert list(selector.list_without_provider_message_id()) == [
            matching
        ]

    def test_list_with_errors_includes_error_message(self):
        matching = create_log(error_message="Delivery failed")
        create_log()

        assert list(selector.list_with_errors()) == [matching]

    def test_list_with_errors_includes_error_code(self):
        matching = create_log(error_code="DELIVERY_ERROR")
        create_log()

        assert list(selector.list_with_errors()) == [matching]

    def test_list_without_errors(self):
        matching = create_log(error_message="", error_code="")
        create_log(error_message="Delivery failed")
        create_log(error_code="DELIVERY_ERROR")

        assert list(selector.list_without_errors()) == [matching]


class TestScheduledAndRetryLists:
    def test_list_scheduled_includes_pending_without_schedule(self):
        matching = create_log(scheduled_at=None)
        create_log(scheduled_at=timezone.now() + timedelta(days=1))

        results = selector.list_scheduled()

        assert matching in results
        assert results.count() == 1

    def test_list_scheduled_includes_due_pending_attempts(self):
        due_time = timezone.now() - timedelta(minutes=5)
        matching = create_log(scheduled_at=due_time)
        create_log(scheduled_at=timezone.now() + timedelta(minutes=5))

        results = selector.list_scheduled()

        assert matching in results
        assert results.count() == 1

    def test_list_scheduled_uses_supplied_timestamp(self):
        reference_time = timezone.now()
        due = create_log(
            scheduled_at=reference_time - timedelta(seconds=1)
        )
        future = create_log(
            scheduled_at=reference_time + timedelta(seconds=1)
        )

        results = selector.list_scheduled(at=reference_time)

        assert due in results
        assert future not in results

    def test_list_scheduled_excludes_non_pending_attempts(self):
        processing = create_processing_log(scheduled_at=None)
        create_log(scheduled_at=None)

        results = selector.list_scheduled()

        assert processing not in results
        assert results.count() == 1

    def test_list_not_yet_scheduled(self):
        matching = create_log(scheduled_at=None)
        create_log(scheduled_at=timezone.now())

        assert list(selector.list_not_yet_scheduled()) == [matching]

    def test_list_scheduled_after(self):
        matching = create_log(
            scheduled_at=timezone.now() + timedelta(hours=2)
        )
        create_log(
            scheduled_at=timezone.now() + timedelta(minutes=10)
        )

        results = selector.list_scheduled_after(
            timezone.now() + timedelta(hours=1)
        )

        assert list(results) == [matching]

    def test_list_scheduled_between(self):
        start = timezone.now()
        matching = create_log(
            scheduled_at=start + timedelta(minutes=30)
        )
        create_log(scheduled_at=start + timedelta(hours=2))

        results = selector.list_scheduled_between(
            start,
            start + timedelta(hours=1),
        )

        assert list(results) == [matching]

    def test_list_ready_for_retry_includes_retryable_failure_without_retry_time(
        self,
    ):
        matching = create_failed_log(
            is_retryable=True,
            retry_after=None,
        )
        create_failed_log(
            is_retryable=True,
            retry_after=timezone.now() + timedelta(hours=1),
        )

        results = selector.list_ready_for_retry()

        assert list(results) == [matching]

    def test_list_ready_for_retry_includes_due_retry(self):
        due_time = timezone.now() - timedelta(minutes=5)
        matching = create_failed_log(
            is_retryable=True,
            retry_after=due_time,
        )
        create_failed_log(
            is_retryable=True,
            retry_after=timezone.now() + timedelta(minutes=5),
        )

        results = selector.list_ready_for_retry()

        assert matching in results
        assert results.count() == 1

    def test_list_ready_for_retry_uses_supplied_timestamp(self):
        reference_time = timezone.now()
        due = create_failed_log(
            is_retryable=True,
            retry_after=reference_time - timedelta(seconds=1),
        )
        waiting = create_failed_log(
            is_retryable=True,
            retry_after=reference_time + timedelta(seconds=1),
        )

        results = selector.list_ready_for_retry(at=reference_time)

        assert due in results
        assert waiting not in results

    def test_list_waiting_for_retry(self):
        matching = create_failed_log(
            is_retryable=True,
            retry_after=timezone.now() + timedelta(hours=1),
        )
        create_failed_log(
            is_retryable=True,
            retry_after=timezone.now() - timedelta(hours=1),
        )
        create_failed_log(is_retryable=False)

        assert list(selector.list_waiting_for_retry()) == [matching]

    def test_list_waiting_for_retry_uses_supplied_timestamp(self):
        reference_time = timezone.now()
        waiting = create_failed_log(
            is_retryable=True,
            retry_after=reference_time + timedelta(minutes=10),
        )
        due = create_failed_log(
            is_retryable=True,
            retry_after=reference_time - timedelta(minutes=10),
        )

        results = selector.list_waiting_for_retry(at=reference_time)

        assert list(results) == [waiting]
        assert due not in results


class TestTimestampAndDurationLists:
    def test_list_completed(self):
        matching = create_succeeded_log()
        create_log()

        assert list(selector.list_completed()) == [matching]

    def test_list_incomplete(self):
        matching = create_log()
        create_processing_log()

        assert matching in selector.list_incomplete()
        assert selector.list_incomplete().count() == 2

    def test_list_started(self):
        matching = create_processing_log()
        create_log()

        assert list(selector.list_started()) == [matching]

    def test_list_not_started(self):
        matching = create_log()
        create_processing_log()

        assert list(selector.list_not_started()) == [matching]

    def test_list_with_duration(self):
        matching = create_succeeded_log()
        create_log()

        assert matching.duration_ms is not None
        assert list(selector.list_with_duration()) == [matching]

    def test_list_without_duration(self):
        matching = create_log()
        create_succeeded_log()

        assert list(selector.list_without_duration()) == [matching]

    def test_list_created_between(self):
        matching = create_log()
        now = timezone.now()

        results = selector.list_created_between(
            now - timedelta(minutes=1),
            now + timedelta(minutes=1),
        )

        assert matching in results

    def test_list_created_since(self):
        matching = create_log()

        results = selector.list_created_since(
            timezone.now() - timedelta(minutes=1)
        )

        assert matching in results

    def test_list_created_before(self):
        matching = create_log()
        future = timezone.now() + timedelta(minutes=1)

        results = selector.list_created_before(future)

        assert matching in results

    def test_list_updated_since(self):
        matching = create_log()

        results = selector.list_updated_since(
            timezone.now() - timedelta(minutes=1)
        )

        assert matching in results

    def test_list_completed_since(self):
        matching = create_succeeded_log()

        results = selector.list_completed_since(
            timezone.now() - timedelta(minutes=1)
        )

        assert matching in results

    def test_list_failed_since(self):
        matching = create_failed_log()

        results = selector.list_failed_since(
            timezone.now() - timedelta(minutes=1)
        )

        assert matching in results

    def test_list_succeeded_since(self):
        matching = create_succeeded_log()

        results = selector.list_succeeded_since(
            timezone.now() - timedelta(minutes=1)
        )

        assert matching in results


class TestLatestLists:
    def test_list_latest_for_event_orders_newest_first(self):
        first = create_log(event_type="payment.completed")
        second = create_log(event_type="payment.completed")
        create_log(event_type="payment.failed")

        results = selector.list_latest_for_event("payment.completed")

        assert list(results) == [second, first]


class TestCountSelectors:
    def test_count_for_configuration(self):
        first = create_log()
        create_log(configuration=first.configuration)
        create_log()

        assert (
            selector.count_for_configuration(first.configuration_id) == 2
        )

    def test_count_for_payment_link(self):
        first = create_log()
        create_log(configuration=first.configuration)
        create_log()

        assert (
            selector.count_for_payment_link(
                first.configuration.payment_link_id
            )
            == 2
        )

    def test_count_by_status(self):
        first = create_log()
        first.mark_processing()
        create_log()
        create_processing_log()

        assert selector.count_by_status("processing") == 2

    def test_count_by_status_scoped_to_configuration(self):
        first = create_log()
        first.mark_processing()
        create_log(configuration=first.configuration)
        other = create_log()
        other.mark_processing()

        assert (
            selector.count_by_status(
                "processing",
                configuration_id=first.configuration_id,
            )
            == 1
        )

    def test_count_by_status_scoped_to_payment_link(self):
        first = create_log()
        first.mark_processing()
        other = create_log()
        other.mark_processing()

        assert (
            selector.count_by_status(
                "processing",
                payment_link_id=first.configuration.payment_link_id,
            )
            == 1
        )

    def test_count_by_status_combines_owner_filters(self):
        first = create_log()
        first.mark_processing()
        other = create_log()
        other.mark_processing()

        assert (
            selector.count_by_status(
                "processing",
                configuration_id=first.configuration_id,
                payment_link_id=first.configuration.payment_link_id,
            )
            == 1
        )

    def test_count_failed_for_configuration(self):
        first = create_log()
        create_failed_log(configuration=first.configuration)
        create_failed_log(configuration=first.configuration)
        create_succeeded_log(configuration=first.configuration)

        assert (
            selector.count_failed_for_configuration(first.configuration_id)
            == 2
        )

    def test_count_succeeded_for_configuration(self):
        first = create_log()
        create_succeeded_log(configuration=first.configuration)
        create_succeeded_log(configuration=first.configuration)
        create_failed_log(configuration=first.configuration)

        assert (
            selector.count_succeeded_for_configuration(
                first.configuration_id
            )
            == 2
        )


class TestExistenceSelectors:
    def test_exists_for_configuration_when_logs_exist(self):
        log = create_log()

        assert selector.exists_for_configuration(log.configuration_id)

    def test_exists_for_configuration_when_no_logs_exist(self):
        log = create_log()
        configuration_id = log.configuration_id
        log.delete()

        assert not selector.exists_for_configuration(configuration_id)

    def test_exists_for_payment_link_when_logs_exist(self):
        log = create_log()

        assert selector.exists_for_payment_link(
            log.configuration.payment_link_id
        )

    def test_exists_for_payment_link_when_no_logs_exist(self):
        log = create_log()
        payment_link_id = log.configuration.payment_link_id
        log.delete()

        assert not selector.exists_for_payment_link(payment_link_id)

    def test_exists_with_idempotency_key(self):
        create_log(idempotency_key="unique-idempotency-key")

        assert selector.exists_with_idempotency_key(
            "unique-idempotency-key"
        )

    def test_exists_with_idempotency_key_returns_false_when_missing(self):
        assert not selector.exists_with_idempotency_key(
            "missing-idempotency-key"
        )

    def test_exists_with_idempotency_key_can_be_scoped_to_configuration(
        self,
    ):
        matching = create_log(
            idempotency_key="shared-idempotency-key"
        )
        other = create_log(
            idempotency_key="different-idempotency-key"
        )

        assert selector.exists_with_idempotency_key(
            "shared-idempotency-key",
            configuration_id=matching.configuration_id,
        )
        assert not selector.exists_with_idempotency_key(
            "shared-idempotency-key",
            configuration_id=other.configuration_id,
        )

    def test_exists_with_provider_message_id(self):
        create_log(provider_message_id="provider-message-001")

        assert selector.exists_with_provider_message_id(
            "provider-message-001"
        )

    def test_exists_with_provider_message_id_returns_false_when_missing(
        self,
    ):
        assert not selector.exists_with_provider_message_id(
            "missing-provider-message"
        )


class TestSelectorQuerysetBehavior:
    def test_list_logs_returns_queryset(self):
        create_log()

        results = selector.list_logs()

        assert hasattr(results, "filter")
        assert hasattr(results, "count")

    def test_filter_lists_are_chainable(self):
        log = create_log(channel="email")

        results = selector.list_by_channel("email").filter(
            pk=log.pk
        )

        assert list(results) == [log]

    def test_selector_results_preserve_default_newest_first_ordering(self):
        first = create_log()
        second = create_log()

        results = selector.list_logs()

        assert list(results[:2]) == [second, first]

    def test_empty_result_sets_are_querysets(self):
        results = selector.list_by_event_type("nonexistent.event")

        assert results.exists() is False
        assert results.count() == 0

    def test_list_latest_for_configuration_is_newest_first(self):
        first = create_log()
        second = create_log(configuration=first.configuration)

        results = selector.list_latest_for_configuration(
            first.configuration_id
        )

        assert results.first().pk == second.pk
        assert results.last().pk == first.pk

    def test_list_latest_for_payment_link_is_newest_first(self):
        first = create_log()
        second = create_log(configuration=first.configuration)

        results = selector.list_latest_for_payment_link(
            first.configuration.payment_link_id
        )

        assert results.first().pk == second.pk
        assert results.last().pk == first.pk