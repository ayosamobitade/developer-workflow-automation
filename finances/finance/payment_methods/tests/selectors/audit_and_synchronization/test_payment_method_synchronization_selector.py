from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from core.finance.payment_methods.models.audit_and_synchronization.payment_method_synchronization import (
    PaymentMethodSynchronization,
)
from core.finance.payment_methods.models.audit_and_synchronization.payment_method_synchronization_log import (
    PaymentMethodSynchronizationLog,
)
from core.finance.payment_methods.models.core_payment_method.payment_method import (
    PaymentMethod,
)
from core.finance.payment_methods.models.core_payment_method.payment_method_category import (
    PaymentMethodCategory,
)
from core.finance.payment_methods.models.core_payment_method.payment_method_provider import (
    PaymentMethodProvider,
)
from core.finance.payment_methods.models.core_payment_method.payment_method_type import (
    PaymentMethodType,
)
from core.finance.payment_methods.selectors.audit_and_synchronization.payment_method_synchronization_selector import (
    get_due_payment_method_synchronizations,
    get_failed_payment_method_synchronizations,
    get_payment_method_synchronization_by_id,
    get_payment_method_synchronization_by_key,
    get_payment_method_synchronization_by_provider_reference,
    get_payment_method_synchronization_logs_queryset,
    get_payment_method_synchronization_queryset,
    get_payment_method_synchronizations,
    get_payment_method_synchronizations_for_payment_method,
    get_payment_method_synchronizations_for_provider,
    get_payment_method_synchronizations_with_errors,
    get_pending_payment_method_synchronizations,
    get_retryable_payment_method_synchronizations,
    get_running_payment_method_synchronizations,
    get_terminal_payment_method_synchronizations,
)


class PaymentMethodSynchronizationSelectorTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.category = PaymentMethodCategory.objects.create(
            name="Digital Wallet",
            code="digital_wallet",
            display_name="Digital Wallet",
        )
        cls.payment_method_type = PaymentMethodType.objects.create(
            category=cls.category,
            name="Mobile Wallet",
            code="mobile_wallet",
            display_name="Mobile Wallet",
        )
        cls.provider = PaymentMethodProvider.objects.create(
            name="Example Payment Provider",
            code="example_provider",
        )
        cls.other_provider = PaymentMethodProvider.objects.create(
            name="Alternative Payment Provider",
            code="alternative_provider",
        )

    def create_payment_method(self):
        return PaymentMethod.objects.create(
            payment_method_type=self.payment_method_type,
            is_active=False,
        )

    def create_synchronization(
        self,
        *,
        payment_method=None,
        provider=None,
        resource_type=PaymentMethodSynchronization.ResourceType.PAYMENT_METHOD,
        direction=PaymentMethodSynchronization.Direction.BIDIRECTIONAL,
        trigger=PaymentMethodSynchronization.Trigger.AUTOMATIC,
        status=PaymentMethodSynchronization.Status.PENDING,
        is_enabled=True,
        synchronization_key="",
        provider_resource_reference="",
        attempt_count=0,
        maximum_attempts=5,
        last_attempted_at=None,
        last_succeeded_at=None,
        next_attempt_at=None,
        started_at=None,
        completed_at=None,
        last_error_code="",
        last_error_message="",
        provider_metadata=None,
        synchronization_metadata=None,
    ):
        if payment_method is None:
            payment_method = self.create_payment_method()

        return PaymentMethodSynchronization.objects.create(
            payment_method=payment_method,
            provider=provider or self.provider,
            resource_type=resource_type,
            direction=direction,
            trigger=trigger,
            status=status,
            is_enabled=is_enabled,
            synchronization_key=synchronization_key,
            provider_resource_reference=provider_resource_reference,
            attempt_count=attempt_count,
            maximum_attempts=maximum_attempts,
            last_attempted_at=last_attempted_at,
            last_succeeded_at=last_succeeded_at,
            next_attempt_at=next_attempt_at,
            started_at=started_at,
            completed_at=completed_at,
            last_error_code=last_error_code,
            last_error_message=last_error_message,
            provider_metadata=provider_metadata or {},
            synchronization_metadata=synchronization_metadata or {},
        )

    def create_log(
        self,
        synchronization,
        *,
        event_type=PaymentMethodSynchronizationLog.EventType.REQUEST_SENT,
        outcome=PaymentMethodSynchronizationLog.Outcome.UNKNOWN,
        severity=PaymentMethodSynchronizationLog.Severity.INFO,
        status=None,
        attempt_number=0,
        correlation_id="",
        provider_event_reference="",
        occurred_at=None,
        error_code="",
        error_message="",
    ):
        return PaymentMethodSynchronizationLog.objects.create(
            synchronization=synchronization,
            event_type=event_type,
            outcome=outcome,
            severity=severity,
            status=status,
            attempt_number=attempt_number,
            correlation_id=correlation_id,
            provider_event_reference=provider_event_reference,
            occurred_at=occurred_at or timezone.now(),
            error_code=error_code,
            error_message=error_message,
        )

    def test_queryset_returns_queryset_with_default_relationship_selection(self):
        synchronization = self.create_synchronization()

        queryset = get_payment_method_synchronization_queryset()

        self.assertIsInstance(queryset, type(PaymentMethodSynchronization.objects.all()))
        result = queryset.get(pk=synchronization.pk)

        self.assertIn("payment_method", result._state.fields_cache)
        self.assertIn("provider", result._state.fields_cache)
        self.assertIn("provider_reference", result._state.fields_cache)

    def test_queryset_can_disable_relationship_selection(self):
        synchronization = self.create_synchronization()

        result = get_payment_method_synchronization_queryset(
            select_related=False
        ).get(pk=synchronization.pk)

        self.assertNotIn("payment_method", result._state.fields_cache)
        self.assertNotIn("provider", result._state.fields_cache)
        self.assertNotIn("provider_reference", result._state.fields_cache)

    def test_queryset_can_prefetch_synchronization_logs(self):
        synchronization = self.create_synchronization()
        self.create_log(synchronization)

        result = get_payment_method_synchronization_queryset(
            prefetch_related=True
        ).get(pk=synchronization.pk)

        self.assertIn("logs", result._prefetched_objects_cache)
        self.assertEqual(len(result.logs.all()), 1)

    def test_queryset_filters_by_payment_method_provider_and_resource_reference(self):
        payment_method = self.create_payment_method()
        synchronization = self.create_synchronization(
            payment_method=payment_method,
            provider_resource_reference="provider-resource-001",
        )
        self.create_synchronization()

        queryset = get_payment_method_synchronization_queryset(
            payment_method_id=payment_method.pk,
            provider_id=self.provider.pk,
            provider_reference_id=None,
        )

        self.assertQuerySetEqual(
            queryset,
            [synchronization],
            transform=lambda item: item,
        )

        by_resource_reference = get_payment_method_synchronization_queryset(
            provider_resource_reference="provider-resource-001"
        )
        self.assertQuerySetEqual(
            by_resource_reference,
            [synchronization],
            transform=lambda item: item,
        )

    def test_queryset_filters_by_resource_type_direction_trigger_and_status(self):
        synchronization = self.create_synchronization(
            resource_type=PaymentMethodSynchronization.ResourceType.CUSTOMER,
            direction=PaymentMethodSynchronization.Direction.OUTBOUND,
            trigger=PaymentMethodSynchronization.Trigger.MANUAL,
            status=PaymentMethodSynchronization.Status.QUEUED,
        )
        self.create_synchronization()

        queryset = get_payment_method_synchronization_queryset(
            resource_type=PaymentMethodSynchronization.ResourceType.CUSTOMER,
            direction=PaymentMethodSynchronization.Direction.OUTBOUND,
            trigger=PaymentMethodSynchronization.Trigger.MANUAL,
            status=PaymentMethodSynchronization.Status.QUEUED,
        )

        self.assertQuerySetEqual(
            queryset,
            [synchronization],
            transform=lambda item: item,
        )

    def test_queryset_filters_by_multiple_statuses(self):
        pending = self.create_synchronization()
        failed = self.create_synchronization(
            status=PaymentMethodSynchronization.Status.FAILED,
        )
        self.create_synchronization(
            status=PaymentMethodSynchronization.Status.CANCELLED,
        )

        queryset = get_payment_method_synchronization_queryset(
            statuses=[
                PaymentMethodSynchronization.Status.PENDING,
                PaymentMethodSynchronization.Status.FAILED,
            ]
        )

        self.assertSetEqual(
            set(queryset.values_list("pk", flat=True)),
            {pending.pk, failed.pk},
        )

    def test_queryset_filters_by_enabled_state(self):
        enabled = self.create_synchronization(is_enabled=True)
        self.create_synchronization(is_enabled=False)

        queryset = get_payment_method_synchronization_queryset(
            is_enabled=True
        )

        self.assertQuerySetEqual(
            queryset,
            [enabled],
            transform=lambda item: item,
        )

    def test_queryset_filters_by_synchronization_key(self):
        synchronization = self.create_synchronization(
            synchronization_key="sync-key-001"
        )
        self.create_synchronization(
            synchronization_key="sync-key-002"
        )

        queryset = get_payment_method_synchronization_queryset(
            synchronization_key="sync-key-001"
        )

        self.assertQuerySetEqual(
            queryset,
            [synchronization],
            transform=lambda item: item,
        )

    def test_queryset_filters_by_attempt_count(self):
        matching = self.create_synchronization(attempt_count=2)
        self.create_synchronization(attempt_count=3)

        queryset = get_payment_method_synchronization_queryset(
            attempt_count=2
        )

        self.assertQuerySetEqual(
            queryset,
            [matching],
            transform=lambda item: item,
        )

    def test_queryset_filters_records_with_attempts_remaining(self):
        matching = self.create_synchronization(
            attempt_count=1,
            maximum_attempts=3,
        )
        self.create_synchronization(
            attempt_count=3,
            maximum_attempts=3,
        )

        queryset = get_payment_method_synchronization_queryset(
            has_attempts_remaining=True
        )

        self.assertQuerySetEqual(
            queryset,
            [matching],
            transform=lambda item: item,
        )

    def test_queryset_filters_records_without_attempts_remaining(self):
        matching = self.create_synchronization(
            attempt_count=3,
            maximum_attempts=3,
        )
        self.create_synchronization(
            attempt_count=1,
            maximum_attempts=3,
        )

        queryset = get_payment_method_synchronization_queryset(
            has_attempts_remaining=False
        )

        self.assertQuerySetEqual(
            queryset,
            [matching],
            transform=lambda item: item,
        )

    def test_queryset_filters_retryable_records(self):
        matching = self.create_synchronization(
            status=PaymentMethodSynchronization.Status.FAILED,
            attempt_count=1,
            maximum_attempts=3,
        )
        self.create_synchronization(
            status=PaymentMethodSynchronization.Status.SUCCEEDED,
            attempt_count=1,
            maximum_attempts=3,
        )
        self.create_synchronization(
            status=PaymentMethodSynchronization.Status.FAILED,
            is_enabled=False,
            attempt_count=1,
            maximum_attempts=3,
        )
        self.create_synchronization(
            status=PaymentMethodSynchronization.Status.FAILED,
            attempt_count=3,
            maximum_attempts=3,
        )

        queryset = get_payment_method_synchronization_queryset(
            can_retry=True
        )

        self.assertQuerySetEqual(
            queryset,
            [matching],
            transform=lambda item: item,
        )

    def test_queryset_filters_non_retryable_records(self):
        disabled = self.create_synchronization(
            is_enabled=False,
            attempt_count=1,
            maximum_attempts=3,
        )
        exhausted = self.create_synchronization(
            attempt_count=3,
            maximum_attempts=3,
        )
        terminal = self.create_synchronization(
            status=PaymentMethodSynchronization.Status.CANCELLED,
            attempt_count=1,
            maximum_attempts=3,
        )
        self.create_synchronization(
            status=PaymentMethodSynchronization.Status.FAILED,
            attempt_count=1,
            maximum_attempts=3,
        )

        queryset = get_payment_method_synchronization_queryset(
            can_retry=False
        )

        self.assertSetEqual(
            set(queryset.values_list("pk", flat=True)),
            {disabled.pk, exhausted.pk, terminal.pk},
        )

    def test_queryset_filters_records_due_for_retry(self):
        now = timezone.now()
        due_without_schedule = self.create_synchronization(
            attempt_count=1,
            maximum_attempts=3,
        )
        due_with_schedule = self.create_synchronization(
            attempt_count=1,
            maximum_attempts=3,
            next_attempt_at=now - timedelta(minutes=5),
        )
        self.create_synchronization(
            attempt_count=1,
            maximum_attempts=3,
            next_attempt_at=now + timedelta(minutes=5),
        )
        self.create_synchronization(
            is_enabled=False,
            attempt_count=1,
            maximum_attempts=3,
        )
        self.create_synchronization(
            status=PaymentMethodSynchronization.Status.CANCELLED,
            attempt_count=1,
            maximum_attempts=3,
        )

        queryset = get_payment_method_synchronization_queryset(
            is_due_for_retry=True
        )

        self.assertSetEqual(
            set(queryset.values_list("pk", flat=True)),
            {due_without_schedule.pk, due_with_schedule.pk},
        )

    def test_queryset_filters_records_not_due_for_retry(self):
        future = self.create_synchronization(
            attempt_count=1,
            maximum_attempts=3,
            next_attempt_at=timezone.now() + timedelta(minutes=10),
        )
        disabled = self.create_synchronization(
            is_enabled=False,
            attempt_count=1,
            maximum_attempts=3,
        )
        exhausted = self.create_synchronization(
            attempt_count=3,
            maximum_attempts=3,
        )
        terminal = self.create_synchronization(
            status=PaymentMethodSynchronization.Status.SUCCEEDED,
            attempt_count=1,
            maximum_attempts=3,
        )
        self.create_synchronization(
            attempt_count=1,
            maximum_attempts=3,
        )

        queryset = get_payment_method_synchronization_queryset(
            is_due_for_retry=False
        )

        self.assertSetEqual(
            set(queryset.values_list("pk", flat=True)),
            {future.pk, disabled.pk, exhausted.pk, terminal.pk},
        )

    def test_queryset_filters_records_with_and_without_errors(self):
        with_error = self.create_synchronization(
            last_error_code="PROVIDER_TIMEOUT"
        )
        self.create_synchronization(
            last_error_message="Connection failed"
        )
        without_error = self.create_synchronization()

        with_errors = get_payment_method_synchronization_queryset(
            has_error=True
        )
        without_errors = get_payment_method_synchronization_queryset(
            has_error=False
        )

        self.assertEqual(with_errors.count(), 2)
        self.assertIn(with_error, with_errors)
        self.assertIn(without_error, without_errors)
        self.assertEqual(without_errors.count(), 1)

    def test_queryset_filters_created_and_updated_date_boundaries(self):
        synchronization = self.create_synchronization()
        created_at = synchronization.created_at
        updated_at = synchronization.updated_at

        self.assertIn(
            synchronization,
            get_payment_method_synchronization_queryset(
                created_after=created_at,
                created_before=created_at,
                updated_after=updated_at,
                updated_before=updated_at,
            ),
        )

        self.assertNotIn(
            synchronization,
            get_payment_method_synchronization_queryset(
                created_after=created_at + timedelta(seconds=1)
            ),
        )

        self.assertNotIn(
            synchronization,
            get_payment_method_synchronization_queryset(
                updated_before=updated_at - timedelta(seconds=1)
            ),
        )

    def test_queryset_filters_attempt_and_success_timestamps(self):
        now = timezone.now()
        synchronization = self.create_synchronization(
            last_attempted_at=now,
            last_succeeded_at=now - timedelta(minutes=2),
        )
        self.create_synchronization()

        queryset = get_payment_method_synchronization_queryset(
            last_attempted_after=now,
            last_attempted_before=now,
            last_succeeded_after=now - timedelta(minutes=3),
            last_succeeded_before=now - timedelta(minutes=1),
        )

        self.assertQuerySetEqual(
            queryset,
            [synchronization],
            transform=lambda item: item,
        )

    def test_queryset_filters_next_attempt_timestamp_boundaries(self):
        now = timezone.now()
        synchronization = self.create_synchronization(
            next_attempt_at=now,
        )
        self.create_synchronization(
            next_attempt_at=now + timedelta(minutes=1),
        )

        queryset = get_payment_method_synchronization_queryset(
            next_attempt_after=now,
            next_attempt_before=now,
        )

        self.assertQuerySetEqual(
            queryset,
            [synchronization],
            transform=lambda item: item,
        )

    def test_queryset_searches_synchronization_and_error_fields(self):
        matching_key = self.create_synchronization(
            synchronization_key="customer-sync-reference"
        )
        matching_provider_reference = self.create_synchronization(
            provider_resource_reference="customer-provider-resource"
        )
        matching_error_code = self.create_synchronization(
            last_error_code="CUSTOMER_NOT_FOUND"
        )
        matching_error_message = self.create_synchronization(
            last_error_message="Customer record unavailable"
        )
        self.create_synchronization(
            synchronization_key="unrelated-reference"
        )

        for search_term, expected in (
            ("customer-sync", matching_key),
            ("customer-provider", matching_provider_reference),
            ("customer_not_found", matching_error_code),
            ("record unavailable", matching_error_message),
        ):
            with self.subTest(search_term=search_term):
                queryset = get_payment_method_synchronization_queryset(
                    search=search_term
                )
                self.assertQuerySetEqual(
                    queryset,
                    [expected],
                    transform=lambda item: item,
                )

    def test_get_payment_method_synchronizations_forwards_filters(self):
        payment_method = self.create_payment_method()
        matching = self.create_synchronization(
            payment_method=payment_method,
            status=PaymentMethodSynchronization.Status.FAILED,
            is_enabled=False,
        )
        self.create_synchronization(
            status=PaymentMethodSynchronization.Status.FAILED,
            is_enabled=True,
        )

        queryset = get_payment_method_synchronizations(
            payment_method_id=payment_method.pk,
            status=PaymentMethodSynchronization.Status.FAILED,
            is_enabled=False,
        )

        self.assertQuerySetEqual(
            queryset,
            [matching],
            transform=lambda item: item,
        )

    def test_get_synchronization_by_id_returns_matching_record(self):
        synchronization = self.create_synchronization()

        result = get_payment_method_synchronization_by_id(
            synchronization.pk
        )

        self.assertEqual(result, synchronization)

    def test_get_synchronization_by_id_returns_none_for_unknown_id(self):
        result = get_payment_method_synchronization_by_id(
            "00000000-0000-0000-0000-000000000001"
        )

        self.assertIsNone(result)

    def test_get_synchronization_by_id_supports_relationship_scoping(self):
        payment_method = self.create_payment_method()
        synchronization = self.create_synchronization(
            payment_method=payment_method
        )

        self.assertEqual(
            get_payment_method_synchronization_by_id(
                synchronization.pk,
                payment_method_id=payment_method.pk,
                provider_id=self.provider.pk,
            ),
            synchronization,
        )
        self.assertIsNone(
            get_payment_method_synchronization_by_id(
                synchronization.pk,
                provider_id=self.other_provider.pk,
            )
        )

    def test_get_synchronizations_for_payment_method_applies_filters(self):
        payment_method = self.create_payment_method()
        matching = self.create_synchronization(
            payment_method=payment_method,
            status=PaymentMethodSynchronization.Status.FAILED,
            is_enabled=False,
        )
        self.create_synchronization(
            payment_method=payment_method,
            status=PaymentMethodSynchronization.Status.PENDING,
        )
        self.create_synchronization()

        queryset = get_payment_method_synchronizations_for_payment_method(
            payment_method.pk,
            provider_id=self.provider.pk,
            status=PaymentMethodSynchronization.Status.FAILED,
            is_enabled=False,
        )

        self.assertQuerySetEqual(
            queryset,
            [matching],
            transform=lambda item: item,
        )

    def test_get_synchronizations_for_provider_applies_filters(self):
        matching = self.create_synchronization(
            resource_type=PaymentMethodSynchronization.ResourceType.ACCOUNT,
            direction=PaymentMethodSynchronization.Direction.INBOUND,
            status=PaymentMethodSynchronization.Status.FAILED,
        )
        self.create_synchronization(
            provider=self.other_provider,
            resource_type=PaymentMethodSynchronization.ResourceType.ACCOUNT,
            direction=PaymentMethodSynchronization.Direction.INBOUND,
            status=PaymentMethodSynchronization.Status.FAILED,
        )
        self.create_synchronization(
            resource_type=PaymentMethodSynchronization.ResourceType.CUSTOMER,
            direction=PaymentMethodSynchronization.Direction.INBOUND,
            status=PaymentMethodSynchronization.Status.FAILED,
        )

        queryset = get_payment_method_synchronizations_for_provider(
            self.provider.pk,
            resource_type=PaymentMethodSynchronization.ResourceType.ACCOUNT,
            direction=PaymentMethodSynchronization.Direction.INBOUND,
            status=PaymentMethodSynchronization.Status.FAILED,
        )

        self.assertQuerySetEqual(
            queryset,
            [matching],
            transform=lambda item: item,
        )

    def test_get_pending_synchronizations_returns_only_enabled_pending_records(self):
        matching = self.create_synchronization(
            status=PaymentMethodSynchronization.Status.PENDING,
            is_enabled=True,
        )
        self.create_synchronization(
            status=PaymentMethodSynchronization.Status.PENDING,
            is_enabled=False,
        )
        self.create_synchronization(
            status=PaymentMethodSynchronization.Status.QUEUED,
            is_enabled=True,
        )

        queryset = get_pending_payment_method_synchronizations(
            provider_id=self.provider.pk
        )

        self.assertQuerySetEqual(
            queryset,
            [matching],
            transform=lambda item: item,
        )

    def test_get_pending_synchronizations_supports_resource_and_direction_filters(self):
        matching = self.create_synchronization(
            resource_type=PaymentMethodSynchronization.ResourceType.CUSTOMER,
            direction=PaymentMethodSynchronization.Direction.OUTBOUND,
        )
        self.create_synchronization(
            resource_type=PaymentMethodSynchronization.ResourceType.ACCOUNT,
            direction=PaymentMethodSynchronization.Direction.OUTBOUND,
        )

        queryset = get_pending_payment_method_synchronizations(
            resource_type=PaymentMethodSynchronization.ResourceType.CUSTOMER,
            direction=PaymentMethodSynchronization.Direction.OUTBOUND,
        )

        self.assertQuerySetEqual(
            queryset,
            [matching],
            transform=lambda item: item,
        )

    def test_get_running_synchronizations_returns_only_in_progress_records(self):
        now = timezone.now()
        matching = self.create_synchronization(
            status=PaymentMethodSynchronization.Status.IN_PROGRESS,
            last_attempted_at=now,
            started_at=now,
        )
        self.create_synchronization(
            status=PaymentMethodSynchronization.Status.PENDING,
        )

        queryset = get_running_payment_method_synchronizations(
            provider_id=self.provider.pk
        )

        self.assertQuerySetEqual(
            queryset,
            [matching],
            transform=lambda item: item,
        )

    def test_get_retryable_synchronizations_returns_retryable_records(self):
        matching = self.create_synchronization(
            status=PaymentMethodSynchronization.Status.FAILED,
            attempt_count=1,
            maximum_attempts=3,
        )
        self.create_synchronization(
            status=PaymentMethodSynchronization.Status.CANCELLED,
            attempt_count=1,
            maximum_attempts=3,
        )
        self.create_synchronization(
            is_enabled=False,
            attempt_count=1,
            maximum_attempts=3,
        )

        queryset = get_retryable_payment_method_synchronizations(
            provider_id=self.provider.pk
        )

        self.assertQuerySetEqual(
            queryset,
            [matching],
            transform=lambda item: item,
        )

    def test_get_due_synchronizations_orders_by_next_attempt_and_applies_limit(self):
        now = timezone.now()
        later = self.create_synchronization(
            attempt_count=1,
            maximum_attempts=3,
            next_attempt_at=now - timedelta(minutes=2),
        )
        earlier = self.create_synchronization(
            attempt_count=1,
            maximum_attempts=3,
            next_attempt_at=now - timedelta(minutes=5),
        )
        unscheduled = self.create_synchronization(
            attempt_count=1,
            maximum_attempts=3,
        )

        queryset = get_due_payment_method_synchronizations(
            provider_id=self.provider.pk,
            limit=2,
        )

        self.assertEqual(
            list(queryset.values_list("pk", flat=True)),
            [unscheduled.pk, earlier.pk],
        )
        self.assertNotIn(later, queryset)

    def test_get_due_synchronizations_clamps_negative_limit_to_zero(self):
        self.create_synchronization(
            attempt_count=1,
            maximum_attempts=3,
        )

        queryset = get_due_payment_method_synchronizations(limit=-1)

        self.assertEqual(queryset.count(), 0)

    def test_get_failed_synchronizations_returns_failed_records(self):
        matching = self.create_synchronization(
            status=PaymentMethodSynchronization.Status.FAILED,
            resource_type=PaymentMethodSynchronization.ResourceType.CUSTOMER,
            direction=PaymentMethodSynchronization.Direction.OUTBOUND,
        )
        self.create_synchronization(
            status=PaymentMethodSynchronization.Status.PENDING,
            resource_type=PaymentMethodSynchronization.ResourceType.CUSTOMER,
            direction=PaymentMethodSynchronization.Direction.OUTBOUND,
        )

        queryset = get_failed_payment_method_synchronizations(
            provider_id=self.provider.pk,
            resource_type=PaymentMethodSynchronization.ResourceType.CUSTOMER,
            direction=PaymentMethodSynchronization.Direction.OUTBOUND,
        )

        self.assertQuerySetEqual(
            queryset,
            [matching],
            transform=lambda item: item,
        )

    def test_get_terminal_synchronizations_returns_all_terminal_statuses(self):
        terminal_statuses = (
            PaymentMethodSynchronization.Status.SUCCEEDED,
            PaymentMethodSynchronization.Status.FAILED,
            PaymentMethodSynchronization.Status.PARTIALLY_SUCCEEDED,
            PaymentMethodSynchronization.Status.CANCELLED,
            PaymentMethodSynchronization.Status.DISABLED,
        )
        expected = [
            self.create_synchronization(status=status)
            for status in terminal_statuses
        ]
        self.create_synchronization(
            status=PaymentMethodSynchronization.Status.PENDING
        )

        queryset = get_terminal_payment_method_synchronizations(
            provider_id=self.provider.pk
        )

        self.assertSetEqual(
            set(queryset.values_list("pk", flat=True)),
            {item.pk for item in expected},
        )

    def test_get_terminal_synchronizations_can_filter_by_terminal_status(self):
        matching = self.create_synchronization(
            status=PaymentMethodSynchronization.Status.CANCELLED
        )
        self.create_synchronization(
            status=PaymentMethodSynchronization.Status.FAILED
        )

        queryset = get_terminal_payment_method_synchronizations(
            status=PaymentMethodSynchronization.Status.CANCELLED
        )

        self.assertQuerySetEqual(
            queryset,
            [matching],
            transform=lambda item: item,
        )

    def test_get_terminal_synchronizations_returns_empty_for_nonterminal_status(self):
        self.create_synchronization(
            status=PaymentMethodSynchronization.Status.PENDING
        )

        queryset = get_terminal_payment_method_synchronizations(
            status=PaymentMethodSynchronization.Status.PENDING
        )

        self.assertFalse(queryset.exists())

    def test_get_synchronization_by_key_returns_matching_record(self):
        synchronization = self.create_synchronization(
            synchronization_key="unique-sync-key"
        )

        result = get_payment_method_synchronization_by_key(
            "unique-sync-key"
        )

        self.assertEqual(result, synchronization)

    def test_get_synchronization_by_key_supports_relationship_scoping(self):
        payment_method = self.create_payment_method()
        synchronization = self.create_synchronization(
            payment_method=payment_method,
            synchronization_key="scoped-sync-key",
        )

        self.assertEqual(
            get_payment_method_synchronization_by_key(
                "scoped-sync-key",
                provider_id=self.provider.pk,
                payment_method_id=payment_method.pk,
            ),
            synchronization,
        )
        self.assertIsNone(
            get_payment_method_synchronization_by_key(
                "scoped-sync-key",
                provider_id=self.other_provider.pk,
            )
        )

    def test_get_synchronization_by_provider_reference_returns_matching_record(self):
        synchronization = self.create_synchronization(
            provider_resource_reference="provider-reference-123"
        )

        result = get_payment_method_synchronization_by_provider_reference(
            "provider-reference-123"
        )

        self.assertEqual(result, synchronization)

    def test_get_synchronization_by_provider_reference_supports_filters(self):
        matching = self.create_synchronization(
            resource_type=PaymentMethodSynchronization.ResourceType.ACCOUNT,
            provider_resource_reference="account-reference-123",
        )
        self.create_synchronization(
            provider=self.other_provider,
            resource_type=PaymentMethodSynchronization.ResourceType.ACCOUNT,
            provider_resource_reference="account-reference-123",
        )
        self.create_synchronization(
            resource_type=PaymentMethodSynchronization.ResourceType.CUSTOMER,
            provider_resource_reference="account-reference-123",
        )

        result = get_payment_method_synchronization_by_provider_reference(
            "account-reference-123",
            provider_id=self.provider.pk,
            resource_type=PaymentMethodSynchronization.ResourceType.ACCOUNT,
        )

        self.assertEqual(result, matching)

    def test_get_synchronizations_with_errors_returns_records_with_error_details(self):
        matching_code = self.create_synchronization(
            last_error_code="PROVIDER_ERROR"
        )
        matching_message = self.create_synchronization(
            last_error_message="Provider request failed"
        )
        self.create_synchronization()

        queryset = get_payment_method_synchronizations_with_errors(
            provider_id=self.provider.pk
        )

        self.assertSetEqual(
            set(queryset.values_list("pk", flat=True)),
            {matching_code.pk, matching_message.pk},
        )

    def test_log_queryset_filters_by_synchronization(self):
        synchronization = self.create_synchronization()
        other_synchronization = self.create_synchronization()
        matching = self.create_log(synchronization)
        self.create_log(other_synchronization)

        queryset = get_payment_method_synchronization_logs_queryset(
            synchronization.pk
        )

        self.assertQuerySetEqual(
            queryset,
            [matching],
            transform=lambda item: item,
        )

    def test_log_queryset_filters_by_event_type_outcome_severity_and_status(self):
        synchronization = self.create_synchronization()
        matching = self.create_log(
            synchronization,
            event_type=PaymentMethodSynchronizationLog.EventType.FAILED,
            outcome=PaymentMethodSynchronizationLog.Outcome.FAILURE,
            severity=PaymentMethodSynchronizationLog.Severity.ERROR,
            status=PaymentMethodSynchronizationLog.Status.FAILED,
            error_code="PROVIDER_FAILURE",
        )
        self.create_log(
            synchronization,
            event_type=PaymentMethodSynchronizationLog.EventType.SUCCEEDED,
            outcome=PaymentMethodSynchronizationLog.Outcome.SUCCESS,
            severity=PaymentMethodSynchronizationLog.Severity.INFO,
            status=PaymentMethodSynchronizationLog.Status.SUCCEEDED,
        )

        queryset = get_payment_method_synchronization_logs_queryset(
            synchronization.pk,
            event_type=PaymentMethodSynchronizationLog.EventType.FAILED,
            outcome=PaymentMethodSynchronizationLog.Outcome.FAILURE,
            severity=PaymentMethodSynchronizationLog.Severity.ERROR,
            status=PaymentMethodSynchronizationLog.Status.FAILED,
        )

        self.assertQuerySetEqual(
            queryset,
            [matching],
            transform=lambda item: item,
        )

    def test_log_queryset_filters_by_attempt_number_and_correlation_id(self):
        synchronization = self.create_synchronization()
        matching = self.create_log(
            synchronization,
            attempt_number=2,
            correlation_id="correlation-002",
        )
        self.create_log(
            synchronization,
            attempt_number=1,
            correlation_id="correlation-001",
        )

        queryset = get_payment_method_synchronization_logs_queryset(
            synchronization.pk,
            attempt_number=2,
            correlation_id="correlation-002",
        )

        self.assertQuerySetEqual(
            queryset,
            [matching],
            transform=lambda item: item,
        )

    def test_log_queryset_filters_by_provider_event_reference(self):
        synchronization = self.create_synchronization()
        matching = self.create_log(
            synchronization,
            provider_event_reference="provider-event-002",
        )
        self.create_log(
            synchronization,
            provider_event_reference="provider-event-001",
        )

        queryset = get_payment_method_synchronization_logs_queryset(
            synchronization.pk,
            provider_event_reference="provider-event-002",
        )

        self.assertQuerySetEqual(
            queryset,
            [matching],
            transform=lambda item: item,
        )

    def test_log_queryset_filters_by_occurred_at_boundaries(self):
        synchronization = self.create_synchronization()
        occurred_at = timezone.now()
        matching = self.create_log(
            synchronization,
            occurred_at=occurred_at,
        )
        self.create_log(
            synchronization,
            occurred_at=occurred_at - timedelta(minutes=1),
        )
        self.create_log(
            synchronization,
            occurred_at=occurred_at + timedelta(minutes=1),
        )

        queryset = get_payment_method_synchronization_logs_queryset(
            synchronization.pk,
            occurred_after=occurred_at,
            occurred_before=occurred_at,
        )

        self.assertQuerySetEqual(
            queryset,
            [matching],
            transform=lambda item: item,
        )

    def test_log_queryset_can_combine_all_supported_filters(self):
        synchronization = self.create_synchronization()
        occurred_at = timezone.now()
        matching = self.create_log(
            synchronization,
            event_type=PaymentMethodSynchronizationLog.EventType.RETRY_STARTED,
            outcome=PaymentMethodSynchronizationLog.Outcome.PENDING,
            severity=PaymentMethodSynchronizationLog.Severity.WARNING,
            status=PaymentMethodSynchronizationLog.Status.IN_PROGRESS,
            attempt_number=3,
            correlation_id="retry-correlation",
            provider_event_reference="retry-provider-event",
            occurred_at=occurred_at,
        )
        self.create_log(
            synchronization,
            event_type=PaymentMethodSynchronizationLog.EventType.RETRY_STARTED,
            outcome=PaymentMethodSynchronizationLog.Outcome.PENDING,
            severity=PaymentMethodSynchronizationLog.Severity.WARNING,
            status=PaymentMethodSynchronizationLog.Status.IN_PROGRESS,
            attempt_number=2,
            correlation_id="retry-correlation",
            provider_event_reference="retry-provider-event",
            occurred_at=occurred_at,
        )

        queryset = get_payment_method_synchronization_logs_queryset(
            synchronization.pk,
            event_type=PaymentMethodSynchronizationLog.EventType.RETRY_STARTED,
            outcome=PaymentMethodSynchronizationLog.Outcome.PENDING,
            severity=PaymentMethodSynchronizationLog.Severity.WARNING,
            status=PaymentMethodSynchronizationLog.Status.IN_PROGRESS,
            attempt_number=3,
            correlation_id="retry-correlation",
            provider_event_reference="retry-provider-event",
            occurred_after=occurred_at - timedelta(seconds=1),
            occurred_before=occurred_at + timedelta(seconds=1),
        )

        self.assertQuerySetEqual(
            queryset,
            [matching],
            transform=lambda item: item,
        )