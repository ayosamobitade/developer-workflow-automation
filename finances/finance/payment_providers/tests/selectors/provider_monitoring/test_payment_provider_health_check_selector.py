from datetime import timedelta
from uuid import uuid4

import pytest
from django.utils import timezone

from core.finance.payment_providers.models.provider_monitoring.payment_provider_health_check import (
    PaymentProviderHealthCheck,
)
from core.finance.payment_providers.selectors.provider_monitoring.payment_provider_health_check_selector import (
    PaymentProviderHealthCheckSelector,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


@pytest.fixture
def providers(db):
    return [
        PaymentProviderFactory(),
        PaymentProviderFactory(),
        PaymentProviderFactory(),
    ]


@pytest.fixture
def health_check_factory(db):
    def create_health_check(
        provider,
        *,
        check_type=PaymentProviderHealthCheck.CheckType.API,
        status=PaymentProviderHealthCheck.Status.HEALTHY,
        environment=PaymentProviderHealthCheck.Environment.TEST,
        checked_at=None,
        completed_at=None,
        response_time_ms=100,
        timeout_ms=1000,
        response_status_code=200,
        is_active=True,
        name="API health check",
        endpoint="https://example.com/health",
        description="Health check description",
        error_code="",
        error_message="",
        response_summary="OK",
        metadata=None,
    ):
        if checked_at is None:
            checked_at = timezone.now()

        if status == PaymentProviderHealthCheck.Status.TIMEOUT:
            if not error_message:
                error_message = "The health check timed out."

        health_check = PaymentProviderHealthCheck(
            provider=provider,
            check_type=check_type,
            status=status,
            environment=environment,
            checked_at=checked_at,
            completed_at=completed_at,
            response_time_ms=response_time_ms,
            timeout_ms=timeout_ms,
            response_status_code=response_status_code,
            is_active=is_active,
            name=name,
            endpoint=endpoint,
            description=description,
            error_code=error_code,
            error_message=error_message,
            response_summary=response_summary,
            metadata=metadata or {},
        )
        health_check.save()
        return health_check

    return create_health_check


@pytest.mark.django_db
class TestPaymentProviderHealthCheckSelector:
    def test_get_queryset_returns_all_checks_with_provider_selected(
        self,
        providers,
        health_check_factory,
    ):
        first = health_check_factory(providers[0])
        second = health_check_factory(providers[1])

        queryset = PaymentProviderHealthCheckSelector.get_queryset()

        assert queryset.count() == 2
        assert {item.pk for item in queryset} == {first.pk, second.pk}
        assert queryset.query.select_related.get("provider") is not None

    def test_get_queryset_can_exclude_provider_relation(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(providers[0])

        queryset = PaymentProviderHealthCheckSelector.get_queryset(
            include_provider=False,
        )

        assert queryset.query.select_related is False

    def test_get_queryset_orders_by_checked_at_and_created_at(
        self,
        providers,
        health_check_factory,
    ):
        now = timezone.now()
        older = health_check_factory(
            providers[0],
            checked_at=now - timedelta(hours=2),
        )
        newer = health_check_factory(
            providers[0],
            checked_at=now - timedelta(hours=1),
        )

        results = list(PaymentProviderHealthCheckSelector.get_queryset())

        assert results == [newer, older]

    def test_get_all_returns_all_health_checks(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(providers[0])
        health_check_factory(providers[1])

        assert PaymentProviderHealthCheckSelector.get_all().count() == 2

    def test_get_by_id_accepts_uuid_and_string(
        self,
        providers,
        health_check_factory,
    ):
        health_check = health_check_factory(providers[0])

        assert (
            PaymentProviderHealthCheckSelector.get_by_id(health_check.pk)
            == health_check
        )
        assert (
            PaymentProviderHealthCheckSelector.get_by_id(str(health_check.pk))
            == health_check
        )

    def test_get_by_id_returns_none_for_invalid_or_missing_id(self):
        assert PaymentProviderHealthCheckSelector.get_by_id("invalid") is None
        assert (
            PaymentProviderHealthCheckSelector.get_by_id(uuid4()) is None
        )
        assert PaymentProviderHealthCheckSelector.get_by_id(None) is None

    def test_get_by_id_or_raise_returns_matching_check(
        self,
        providers,
        health_check_factory,
    ):
        health_check = health_check_factory(providers[0])

        assert (
            PaymentProviderHealthCheckSelector.get_by_id_or_raise(
                str(health_check.pk),
            )
            == health_check
        )

    def test_get_by_id_or_raise_raises_for_invalid_or_missing_id(self):
        with pytest.raises((ValueError, TypeError)):
            PaymentProviderHealthCheckSelector.get_by_id_or_raise("invalid")

        with pytest.raises(PaymentProviderHealthCheck.DoesNotExist):
            PaymentProviderHealthCheckSelector.get_by_id_or_raise(uuid4())

    def test_get_for_provider_returns_only_matching_provider_checks(
        self,
        providers,
        health_check_factory,
    ):
        first = health_check_factory(providers[0])
        health_check_factory(providers[1])

        results = PaymentProviderHealthCheckSelector.get_for_provider(
            providers[0].pk,
        )

        assert list(results) == [first]

    def test_get_for_provider_can_exclude_inactive_checks(
        self,
        providers,
        health_check_factory,
    ):
        active = health_check_factory(providers[0], is_active=True)
        health_check_factory(providers[0], is_active=False)

        results = PaymentProviderHealthCheckSelector.get_for_provider(
            providers[0].pk,
            include_inactive=False,
        )

        assert list(results) == [active]

    def test_get_for_provider_returns_empty_queryset_for_invalid_id(self):
        assert not PaymentProviderHealthCheckSelector.get_for_provider(
            "invalid",
        ).exists()

    def test_get_for_providers_returns_checks_for_all_requested_providers(
        self,
        providers,
        health_check_factory,
    ):
        first = health_check_factory(providers[0])
        second = health_check_factory(providers[1])
        health_check_factory(providers[2])

        results = PaymentProviderHealthCheckSelector.get_for_providers(
            [providers[0].pk, str(providers[1].pk)],
        )

        assert {item.pk for item in results} == {first.pk, second.pk}

    def test_get_for_providers_removes_duplicate_ids_and_ignores_invalid_ids(
        self,
        providers,
        health_check_factory,
    ):
        health_check = health_check_factory(providers[0])

        results = PaymentProviderHealthCheckSelector.get_for_providers(
            [
                providers[0].pk,
                str(providers[0].pk),
                "invalid",
            ],
        )

        assert list(results) == [health_check]

    def test_get_for_providers_returns_empty_queryset_for_string_input(self):
        assert not PaymentProviderHealthCheckSelector.get_for_providers(
            str(uuid4()),
        ).exists()

    def test_get_latest_for_provider_returns_most_recent_check(
        self,
        providers,
        health_check_factory,
    ):
        now = timezone.now()
        older = health_check_factory(
            providers[0],
            checked_at=now - timedelta(hours=1),
        )
        newer = health_check_factory(
            providers[0],
            checked_at=now,
        )

        assert (
            PaymentProviderHealthCheckSelector.get_latest_for_provider(
                providers[0].pk,
            )
            == newer
        )
        assert older != newer

    def test_get_latest_for_provider_supports_type_environment_and_active_filters(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(
            providers[0],
            check_type=PaymentProviderHealthCheck.CheckType.API,
            environment=PaymentProviderHealthCheck.Environment.TEST,
            is_active=True,
        )
        expected = health_check_factory(
            providers[0],
            check_type=PaymentProviderHealthCheck.CheckType.WEBHOOK,
            environment=PaymentProviderHealthCheck.Environment.LIVE,
            is_active=True,
        )
        health_check_factory(
            providers[0],
            check_type=PaymentProviderHealthCheck.CheckType.WEBHOOK,
            environment=PaymentProviderHealthCheck.Environment.LIVE,
            is_active=False,
            checked_at=timezone.now() + timedelta(minutes=1),
        )

        result = PaymentProviderHealthCheckSelector.get_latest_for_provider(
            providers[0].pk,
            check_type=PaymentProviderHealthCheck.CheckType.WEBHOOK,
            environment=PaymentProviderHealthCheck.Environment.LIVE,
            active_only=True,
        )

        assert result == expected

    def test_latest_for_provider_and_type_delegates_to_filtered_lookup(
        self,
        providers,
        health_check_factory,
    ):
        expected = health_check_factory(
            providers[0],
            check_type=PaymentProviderHealthCheck.CheckType.DATABASE,
        )

        result = (
            PaymentProviderHealthCheckSelector.get_latest_for_provider_and_type(
                providers[0].pk,
                PaymentProviderHealthCheck.CheckType.DATABASE,
            )
        )

        assert result == expected

    def test_latest_for_provider_and_environment_delegates_to_filtered_lookup(
        self,
        providers,
        health_check_factory,
    ):
        expected = health_check_factory(
            providers[0],
            environment=PaymentProviderHealthCheck.Environment.LIVE,
        )

        result = PaymentProviderHealthCheckSelector.get_latest_for_provider_and_environment(
            providers[0].pk,
            PaymentProviderHealthCheck.Environment.LIVE,
        )

        assert result == expected

    def test_get_latest_for_providers_returns_latest_per_provider(
        self,
        providers,
        health_check_factory,
    ):
        now = timezone.now()
        health_check_factory(
            providers[0],
            checked_at=now - timedelta(hours=1),
        )
        latest_first = health_check_factory(
            providers[0],
            checked_at=now,
        )
        latest_second = health_check_factory(
            providers[1],
            checked_at=now - timedelta(minutes=30),
        )
        health_check_factory(providers[2])

        results = PaymentProviderHealthCheckSelector.get_latest_for_providers(
            [providers[0].pk, providers[1].pk],
        )

        assert {item.pk for item in results} == {
            latest_first.pk,
            latest_second.pk,
        }

    def test_get_latest_checks_respects_limit(
        self,
        providers,
        health_check_factory,
    ):
        now = timezone.now()
        expected = [
            health_check_factory(
                providers[0],
                checked_at=now - timedelta(minutes=offset),
            )
            for offset in range(3)
        ]

        results = PaymentProviderHealthCheckSelector.get_latest_checks(
            limit=2,
        )

        assert list(results) == expected[:2]

    def test_get_latest_checks_returns_empty_for_nonpositive_limit(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(providers[0])

        assert not PaymentProviderHealthCheckSelector.get_latest_checks(
            limit=0,
        ).exists()
        assert not PaymentProviderHealthCheckSelector.get_latest_checks(
            limit=-1,
        ).exists()

    def test_get_latest_checks_for_provider_limits_results(
        self,
        providers,
        health_check_factory,
    ):
        now = timezone.now()
        expected = [
            health_check_factory(
                providers[0],
                checked_at=now - timedelta(minutes=offset),
            )
            for offset in range(3)
        ]
        health_check_factory(providers[1])

        results = (
            PaymentProviderHealthCheckSelector.get_latest_checks_for_provider(
                providers[0].pk,
                limit=2,
            )
        )

        assert list(results) == expected[:2]

    def test_get_by_status_filters_by_provider_and_environment(
        self,
        providers,
        health_check_factory,
    ):
        expected = health_check_factory(
            providers[0],
            status=PaymentProviderHealthCheck.Status.ERROR,
            environment=PaymentProviderHealthCheck.Environment.LIVE,
        )
        health_check_factory(
            providers[0],
            status=PaymentProviderHealthCheck.Status.HEALTHY,
            environment=PaymentProviderHealthCheck.Environment.LIVE,
        )
        health_check_factory(
            providers[1],
            status=PaymentProviderHealthCheck.Status.ERROR,
            environment=PaymentProviderHealthCheck.Environment.LIVE,
        )

        results = PaymentProviderHealthCheckSelector.get_by_status(
            PaymentProviderHealthCheck.Status.ERROR,
            provider_id=providers[0].pk,
            environment=PaymentProviderHealthCheck.Environment.LIVE,
        )

        assert list(results) == [expected]

    def test_get_by_statuses_accepts_multiple_statuses(
        self,
        providers,
        health_check_factory,
    ):
        healthy = health_check_factory(providers[0])
        degraded = health_check_factory(
            providers[0],
            status=PaymentProviderHealthCheck.Status.DEGRADED,
        )

        results = PaymentProviderHealthCheckSelector.get_by_statuses(
            [
                PaymentProviderHealthCheck.Status.HEALTHY,
                PaymentProviderHealthCheck.Status.DEGRADED,
            ],
            provider_id=providers[0].pk,
        )

        assert {item.pk for item in results} == {
            healthy.pk,
            degraded.pk,
        }

    def test_get_by_statuses_returns_empty_for_empty_values(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(providers[0])

        assert not PaymentProviderHealthCheckSelector.get_by_statuses(
            [],
        ).exists()

    def test_get_healthy_checks_defaults_to_active_only(
        self,
        providers,
        health_check_factory,
    ):
        active = health_check_factory(
            providers[0],
            status=PaymentProviderHealthCheck.Status.HEALTHY,
            is_active=True,
        )
        health_check_factory(
            providers[0],
            status=PaymentProviderHealthCheck.Status.HEALTHY,
            is_active=False,
        )
        health_check_factory(
            providers[0],
            status=PaymentProviderHealthCheck.Status.DEGRADED,
        )

        results = PaymentProviderHealthCheckSelector.get_healthy_checks(
            provider_id=providers[0].pk,
        )

        assert list(results) == [active]

    def test_get_healthy_checks_can_include_inactive_records(
        self,
        providers,
        health_check_factory,
    ):
        active = health_check_factory(providers[0], is_active=True)
        inactive = health_check_factory(providers[0], is_active=False)

        results = PaymentProviderHealthCheckSelector.get_healthy_checks(
            provider_id=providers[0].pk,
            active_only=False,
        )

        assert {item.pk for item in results} == {
            active.pk,
            inactive.pk,
        }

    def test_get_unhealthy_checks_returns_unhealthy_timeout_and_error(
        self,
        providers,
        health_check_factory,
    ):
        unhealthy = health_check_factory(
            providers[0],
            status=PaymentProviderHealthCheck.Status.UNHEALTHY,
        )
        timeout = health_check_factory(
            providers[0],
            status=PaymentProviderHealthCheck.Status.TIMEOUT,
        )
        error = health_check_factory(
            providers[0],
            status=PaymentProviderHealthCheck.Status.ERROR,
        )
        health_check_factory(
            providers[0],
            status=PaymentProviderHealthCheck.Status.DEGRADED,
        )

        results = PaymentProviderHealthCheckSelector.get_unhealthy_checks(
            provider_id=providers[0].pk,
        )

        assert {item.pk for item in results} == {
            unhealthy.pk,
            timeout.pk,
            error.pk,
        }

    def test_get_degraded_checks_returns_only_degraded_records(
        self,
        providers,
        health_check_factory,
    ):
        expected = health_check_factory(
            providers[0],
            status=PaymentProviderHealthCheck.Status.DEGRADED,
        )
        health_check_factory(providers[0])

        assert list(
            PaymentProviderHealthCheckSelector.get_degraded_checks(
                provider_id=providers[0].pk,
            ),
        ) == [expected]

    def test_get_timeout_checks_returns_timeout_records(
        self,
        providers,
        health_check_factory,
    ):
        expected = health_check_factory(
            providers[0],
            status=PaymentProviderHealthCheck.Status.TIMEOUT,
        )
        health_check_factory(providers[1])

        assert list(
            PaymentProviderHealthCheckSelector.get_timeout_checks(
                provider_id=providers[0].pk,
            ),
        ) == [expected]

    def test_get_failed_checks_returns_unsuccessful_records(
        self,
        providers,
        health_check_factory,
    ):
        failed = health_check_factory(
            providers[0],
            status=PaymentProviderHealthCheck.Status.ERROR,
        )
        health_check_factory(providers[0])

        assert list(
            PaymentProviderHealthCheckSelector.get_failed_checks(
                provider_id=providers[0].pk,
            ),
        ) == [failed]

    def test_get_active_and_inactive_checks(
        self,
        providers,
        health_check_factory,
    ):
        active = health_check_factory(providers[0], is_active=True)
        inactive = health_check_factory(providers[0], is_active=False)

        assert list(
            PaymentProviderHealthCheckSelector.get_active_checks(),
        ) == [active]
        assert list(
            PaymentProviderHealthCheckSelector.get_inactive_checks(),
        ) == [inactive]

    def test_get_completed_and_pending_checks(
        self,
        providers,
        health_check_factory,
    ):
        now = timezone.now()
        completed = health_check_factory(
            providers[0],
            checked_at=now - timedelta(minutes=1),
            completed_at=now,
        )
        pending = health_check_factory(
            providers[0],
            completed_at=None,
        )

        assert list(
            PaymentProviderHealthCheckSelector.get_completed_checks(
                provider_id=providers[0].pk,
            ),
        ) == [completed]
        assert list(
            PaymentProviderHealthCheckSelector.get_pending_checks(
                provider_id=providers[0].pk,
            ),
        ) == [pending]

    def test_get_by_check_type_filters_by_provider_and_environment(
        self,
        providers,
        health_check_factory,
    ):
        expected = health_check_factory(
            providers[0],
            check_type=PaymentProviderHealthCheck.CheckType.WEBHOOK,
            environment=PaymentProviderHealthCheck.Environment.LIVE,
        )
        health_check_factory(
            providers[0],
            check_type=PaymentProviderHealthCheck.CheckType.API,
            environment=PaymentProviderHealthCheck.Environment.LIVE,
        )

        results = PaymentProviderHealthCheckSelector.get_by_check_type(
            PaymentProviderHealthCheck.CheckType.WEBHOOK,
            provider_id=providers[0].pk,
            environment=PaymentProviderHealthCheck.Environment.LIVE,
        )

        assert list(results) == [expected]

    def test_get_by_check_types_filters_multiple_types(
        self,
        providers,
        health_check_factory,
    ):
        api = health_check_factory(
            providers[0],
            check_type=PaymentProviderHealthCheck.CheckType.API,
        )
        database = health_check_factory(
            providers[0],
            check_type=PaymentProviderHealthCheck.CheckType.DATABASE,
        )

        results = PaymentProviderHealthCheckSelector.get_by_check_types(
            [
                PaymentProviderHealthCheck.CheckType.API,
                PaymentProviderHealthCheck.CheckType.DATABASE,
            ],
            provider_id=providers[0].pk,
        )

        assert {item.pk for item in results} == {api.pk, database.pk}

    def test_get_by_check_types_returns_empty_for_empty_values(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(providers[0])

        assert not PaymentProviderHealthCheckSelector.get_by_check_types(
            [],
        ).exists()

    def test_get_by_environment_and_environments(
        self,
        providers,
        health_check_factory,
    ):
        test_check = health_check_factory(
            providers[0],
            environment=PaymentProviderHealthCheck.Environment.TEST,
        )
        live_check = health_check_factory(
            providers[0],
            environment=PaymentProviderHealthCheck.Environment.LIVE,
        )

        assert list(
            PaymentProviderHealthCheckSelector.get_by_environment(
                PaymentProviderHealthCheck.Environment.TEST,
                provider_id=providers[0].pk,
            ),
        ) == [test_check]

        results = PaymentProviderHealthCheckSelector.get_by_environments(
            [
                PaymentProviderHealthCheck.Environment.TEST,
                PaymentProviderHealthCheck.Environment.LIVE,
            ],
            provider_id=providers[0].pk,
        )

        assert {item.pk for item in results} == {
            test_check.pk,
            live_check.pk,
        }

    def test_get_by_response_status_code(
        self,
        providers,
        health_check_factory,
    ):
        expected = health_check_factory(
            providers[0],
            response_status_code=503,
        )
        health_check_factory(
            providers[0],
            response_status_code=200,
        )

        results = PaymentProviderHealthCheckSelector.get_by_response_status_code(
            503,
            provider_id=providers[0].pk,
        )

        assert list(results) == [expected]

    def test_get_with_errors_and_without_errors(
        self,
        providers,
        health_check_factory,
    ):
        with_error = health_check_factory(
            providers[0],
            error_code="UPSTREAM_ERROR",
        )
        without_error = health_check_factory(providers[0])

        assert list(
            PaymentProviderHealthCheckSelector.get_with_errors(
                provider_id=providers[0].pk,
            ),
        ) == [with_error]
        assert list(
            PaymentProviderHealthCheckSelector.get_without_errors(
                provider_id=providers[0].pk,
            ),
        ) == [without_error]

    def test_get_by_error_code_and_endpoint(
        self,
        providers,
        health_check_factory,
    ):
        error_check = health_check_factory(
            providers[0],
            error_code="CONNECTION_FAILED",
        )
        endpoint_check = health_check_factory(
            providers[0],
            endpoint="https://example.com/status",
        )

        assert list(
            PaymentProviderHealthCheckSelector.get_by_error_code(
                "CONNECTION_FAILED",
                provider_id=providers[0].pk,
            ),
        ) == [error_check]
        assert list(
            PaymentProviderHealthCheckSelector.get_by_endpoint(
                "https://example.com/status",
                provider_id=providers[0].pk,
            ),
        ) == [endpoint_check]

    def test_search_matches_text_fields_and_applies_filters(
        self,
        providers,
        health_check_factory,
    ):
        expected = health_check_factory(
            providers[0],
            name="Webhook connectivity probe",
            description="Checks webhook availability",
            check_type=PaymentProviderHealthCheck.CheckType.WEBHOOK,
            status=PaymentProviderHealthCheck.Status.ERROR,
            environment=PaymentProviderHealthCheck.Environment.LIVE,
        )
        health_check_factory(
            providers[1],
            name="Webhook connectivity probe",
            check_type=PaymentProviderHealthCheck.CheckType.WEBHOOK,
            status=PaymentProviderHealthCheck.Status.ERROR,
            environment=PaymentProviderHealthCheck.Environment.LIVE,
        )

        results = PaymentProviderHealthCheckSelector.search(
            "webhook",
            provider_id=providers[0].pk,
            check_type=PaymentProviderHealthCheck.CheckType.WEBHOOK,
            status=PaymentProviderHealthCheck.Status.ERROR,
            environment=PaymentProviderHealthCheck.Environment.LIVE,
        )

        assert list(results) == [expected]

    def test_search_returns_empty_for_blank_query(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(providers[0])

        assert not PaymentProviderHealthCheckSelector.search("   ").exists()

    def test_filter_checks_applies_allowed_filters(
        self,
        providers,
        health_check_factory,
    ):
        expected = health_check_factory(
            providers[0],
            status=PaymentProviderHealthCheck.Status.ERROR,
            response_time_ms=500,
            name="Gateway failure",
        )
        health_check_factory(
            providers[0],
            status=PaymentProviderHealthCheck.Status.HEALTHY,
            response_time_ms=100,
            name="Successful check",
        )

        results = PaymentProviderHealthCheckSelector.filter_checks(
            provider_id=str(providers[0].pk),
            status=PaymentProviderHealthCheck.Status.ERROR,
            response_time_ms__gte=400,
            name__icontains="gateway",
        )

        assert list(results) == [expected]

    def test_filter_checks_ignores_unsupported_and_none_filters(
        self,
        providers,
        health_check_factory,
    ):
        expected = health_check_factory(providers[0])

        results = PaymentProviderHealthCheckSelector.filter_checks(
            status=PaymentProviderHealthCheck.Status.HEALTHY,
            unsupported_field="ignored",
            name=None,
        )

        assert list(results) == [expected]

    def test_filter_checks_returns_empty_for_invalid_provider_id(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(providers[0])

        assert not PaymentProviderHealthCheckSelector.filter_checks(
            provider_id="invalid",
        ).exists()

    def test_get_checked_between_includes_boundary_values(
        self,
        providers,
        health_check_factory,
    ):
        start = timezone.now() - timedelta(hours=2)
        end = timezone.now()
        expected = health_check_factory(
            providers[0],
            checked_at=start,
        )
        health_check_factory(
            providers[0],
            checked_at=start - timedelta(seconds=1),
        )
        health_check_factory(
            providers[1],
            checked_at=start + timedelta(minutes=1),
        )

        results = PaymentProviderHealthCheckSelector.get_checked_between(
            start,
            end,
            provider_id=providers[0].pk,
        )

        assert list(results) == [expected]

    def test_get_checked_between_returns_empty_for_invalid_range(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(providers[0])
        now = timezone.now()

        assert not PaymentProviderHealthCheckSelector.get_checked_between(
            now,
            now - timedelta(hours=1),
        ).exists()

    def test_get_checked_since_and_before(
        self,
        providers,
        health_check_factory,
    ):
        now = timezone.now()
        recent = health_check_factory(
            providers[0],
            checked_at=now,
        )
        old = health_check_factory(
            providers[0],
            checked_at=now - timedelta(days=2),
        )

        assert list(
            PaymentProviderHealthCheckSelector.get_checked_since(
                now - timedelta(hours=1),
                provider_id=providers[0].pk,
            ),
        ) == [recent]
        assert list(
            PaymentProviderHealthCheckSelector.get_checked_before(
                now - timedelta(days=1),
                provider_id=providers[0].pk,
            ),
        ) == [old]

    def test_get_completed_between_filters_completion_timestamp(
        self,
        providers,
        health_check_factory,
    ):
        now = timezone.now()
        expected = health_check_factory(
            providers[0],
            checked_at=now - timedelta(minutes=2),
            completed_at=now,
        )
        health_check_factory(
            providers[0],
            checked_at=now - timedelta(days=1),
            completed_at=now - timedelta(days=1),
        )

        results = PaymentProviderHealthCheckSelector.get_completed_between(
            now - timedelta(minutes=1),
            now + timedelta(minutes=1),
            provider_id=providers[0].pk,
        )

        assert list(results) == [expected]

    def test_get_recent_checks_filters_by_hours_and_active_status(
        self,
        providers,
        health_check_factory,
    ):
        recent = health_check_factory(
            providers[0],
            checked_at=timezone.now() - timedelta(hours=1),
            is_active=True,
        )
        health_check_factory(
            providers[0],
            checked_at=timezone.now() - timedelta(hours=2),
            is_active=False,
        )
        health_check_factory(
            providers[0],
            checked_at=timezone.now() - timedelta(days=2),
            is_active=True,
        )

        results = PaymentProviderHealthCheckSelector.get_recent_checks(
            hours=24,
            provider_id=providers[0].pk,
            active_only=True,
        )

        assert list(results) == [recent]

    def test_get_recent_checks_returns_empty_for_nonpositive_hours(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(providers[0])

        assert not PaymentProviderHealthCheckSelector.get_recent_checks(
            hours=0,
        ).exists()

    def test_get_stale_checks_filters_old_active_checks(
        self,
        providers,
        health_check_factory,
    ):
        stale = health_check_factory(
            providers[0],
            checked_at=timezone.now() - timedelta(days=2),
            is_active=True,
        )
        health_check_factory(
            providers[0],
            checked_at=timezone.now() - timedelta(days=2),
            is_active=False,
        )
        health_check_factory(
            providers[0],
            checked_at=timezone.now(),
            is_active=True,
        )

        results = PaymentProviderHealthCheckSelector.get_stale_checks(
            hours=24,
            provider_id=providers[0].pk,
        )

        assert list(results) == [stale]

    def test_get_slow_checks_filters_by_minimum_response_time(
        self,
        providers,
        health_check_factory,
    ):
        slow = health_check_factory(
            providers[0],
            response_time_ms=900,
        )
        health_check_factory(
            providers[0],
            response_time_ms=100,
        )

        results = PaymentProviderHealthCheckSelector.get_slow_checks(
            minimum_response_time_ms=500,
            provider_id=providers[0].pk,
        )

        assert list(results) == [slow]

    def test_get_by_metadata_supports_nested_json_keys(
        self,
        providers,
        health_check_factory,
    ):
        expected = health_check_factory(
            providers[0],
            metadata={
                "configuration": {
                    "region": "eu-west",
                },
            },
        )
        health_check_factory(
            providers[0],
            metadata={"configuration": {"region": "us-east"}},
        )

        results = PaymentProviderHealthCheckSelector.get_by_metadata(
            "configuration__region",
            "eu-west",
            provider_id=providers[0].pk,
        )

        assert list(results) == [expected]

    def test_get_with_and_without_metadata(
        self,
        providers,
        health_check_factory,
    ):
        with_metadata = health_check_factory(
            providers[0],
            metadata={"source": "monitor"},
        )
        without_metadata = health_check_factory(providers[0])

        assert list(
            PaymentProviderHealthCheckSelector.get_with_metadata(),
        ) == [with_metadata]
        assert list(
            PaymentProviderHealthCheckSelector.get_without_metadata(),
        ) == [without_metadata]

    def test_get_metadata_value_returns_value_and_default(
        self,
        providers,
        health_check_factory,
    ):
        health_check = health_check_factory(
            providers[0],
            metadata={"source": "scheduled"},
        )

        assert (
            PaymentProviderHealthCheckSelector.get_metadata_value(
                health_check.pk,
                "source",
            )
            == "scheduled"
        )
        assert (
            PaymentProviderHealthCheckSelector.get_metadata_value(
                health_check.pk,
                "missing",
                default="fallback",
            )
            == "fallback"
        )
        assert (
            PaymentProviderHealthCheckSelector.get_metadata_value(
                uuid4(),
                "source",
                default="fallback",
            )
            == "fallback"
        )

    def test_get_provider_check_counts_groups_success_failure_and_active(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(providers[0])
        health_check_factory(
            providers[0],
            status=PaymentProviderHealthCheck.Status.ERROR,
            is_active=False,
        )
        health_check_factory(providers[1])

        results = list(
            PaymentProviderHealthCheckSelector.get_provider_check_counts(
                provider_ids=[providers[0].pk, providers[1].pk],
            ),
        )

        first_stats = next(
            item for item in results
            if item["provider_id"] == providers[0].pk
        )
        assert first_stats == {
            "provider_id": providers[0].pk,
            "total": 2,
            "successful": 1,
            "failed": 1,
            "active": 1,
        }

    def test_get_provider_check_counts_returns_empty_for_invalid_ids(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(providers[0])

        assert not PaymentProviderHealthCheckSelector.get_provider_check_counts(
            provider_ids=["invalid"],
        ).exists()

    def test_get_status_counts_groups_by_status(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(providers[0])
        health_check_factory(
            providers[0],
            status=PaymentProviderHealthCheck.Status.ERROR,
        )

        results = {
            item["status"]: item["total"]
            for item in PaymentProviderHealthCheckSelector.get_status_counts(
                provider_id=providers[0].pk,
            )
        }

        assert results == {
            PaymentProviderHealthCheck.Status.ERROR: 1,
            PaymentProviderHealthCheck.Status.HEALTHY: 1,
        }

    def test_get_check_type_counts_groups_by_check_type(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(
            providers[0],
            check_type=PaymentProviderHealthCheck.CheckType.API,
        )
        health_check_factory(
            providers[0],
            check_type=PaymentProviderHealthCheck.CheckType.WEBHOOK,
        )

        results = {
            item["check_type"]: item["total"]
            for item in PaymentProviderHealthCheckSelector.get_check_type_counts(
                provider_id=providers[0].pk,
            )
        }

        assert results == {
            PaymentProviderHealthCheck.CheckType.API: 1,
            PaymentProviderHealthCheck.CheckType.WEBHOOK: 1,
        }

    def test_get_environment_counts_groups_by_environment(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(
            providers[0],
            environment=PaymentProviderHealthCheck.Environment.TEST,
        )
        health_check_factory(
            providers[0],
            environment=PaymentProviderHealthCheck.Environment.LIVE,
        )

        results = {
            item["environment"]: item["total"]
            for item in PaymentProviderHealthCheckSelector.get_environment_counts(
                provider_id=providers[0].pk,
            )
        }

        assert results == {
            PaymentProviderHealthCheck.Environment.LIVE: 1,
            PaymentProviderHealthCheck.Environment.TEST: 1,
        }

    def test_get_provider_statistics_returns_expected_aggregates(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(
            providers[0],
            response_time_ms=100,
        )
        health_check_factory(
            providers[0],
            status=PaymentProviderHealthCheck.Status.ERROR,
            response_time_ms=300,
            is_active=False,
        )

        stats = PaymentProviderHealthCheckSelector.get_provider_statistics(
            providers[0].pk,
        )

        assert stats["total"] == 2
        assert stats["successful"] == 1
        assert stats["failed"] == 1
        assert stats["healthy"] == 1
        assert stats["active"] == 1
        assert stats["inactive"] == 1
        assert stats["average_response_time_ms"] == 200
        assert stats["minimum_response_time_ms"] == 100
        assert stats["maximum_response_time_ms"] == 300
        assert stats["success_rate"] == 50
        assert stats["failure_rate"] == 50

    def test_get_provider_statistics_returns_empty_statistics_for_invalid_id(
        self,
    ):
        stats = PaymentProviderHealthCheckSelector.get_provider_statistics(
            "invalid",
        )

        assert stats["total"] == 0
        assert stats["success_rate"] == 0.0
        assert stats["average_response_time_ms"] is None

    def test_get_aggregate_statistics_supports_provider_environment_and_dates(
        self,
        providers,
        health_check_factory,
    ):
        now = timezone.now()
        health_check_factory(
            providers[0],
            checked_at=now - timedelta(hours=1),
            environment=PaymentProviderHealthCheck.Environment.LIVE,
            response_time_ms=100,
        )
        health_check_factory(
            providers[0],
            checked_at=now - timedelta(days=2),
            environment=PaymentProviderHealthCheck.Environment.LIVE,
            response_time_ms=300,
        )
        health_check_factory(
            providers[1],
            checked_at=now - timedelta(hours=1),
            environment=PaymentProviderHealthCheck.Environment.TEST,
            response_time_ms=500,
        )

        stats = PaymentProviderHealthCheckSelector.get_aggregate_statistics(
            provider_ids=[providers[0].pk],
            environment=PaymentProviderHealthCheck.Environment.LIVE,
            since=now - timedelta(days=1),
        )

        assert stats["total"] == 1
        assert stats["average_response_time_ms"] == 100

    def test_get_aggregate_statistics_returns_empty_statistics_for_invalid_filters(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(providers[0])

        stats = PaymentProviderHealthCheckSelector.get_aggregate_statistics(
            provider_ids=["invalid"],
        )

        assert stats["total"] == 0
        assert stats["success_rate"] == 0.0

    def test_get_check_count_supports_multiple_filters(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(
            providers[0],
            status=PaymentProviderHealthCheck.Status.HEALTHY,
            check_type=PaymentProviderHealthCheck.CheckType.API,
            environment=PaymentProviderHealthCheck.Environment.TEST,
            is_active=True,
        )
        health_check_factory(
            providers[0],
            status=PaymentProviderHealthCheck.Status.ERROR,
            check_type=PaymentProviderHealthCheck.CheckType.API,
            environment=PaymentProviderHealthCheck.Environment.TEST,
            is_active=True,
        )

        count = PaymentProviderHealthCheckSelector.get_check_count(
            provider_id=providers[0].pk,
            status=PaymentProviderHealthCheck.Status.HEALTHY,
            check_type=PaymentProviderHealthCheck.CheckType.API,
            environment=PaymentProviderHealthCheck.Environment.TEST,
            active_only=True,
        )

        assert count == 1

    def test_get_provider_check_count_returns_provider_total(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(providers[0])
        health_check_factory(providers[0])
        health_check_factory(providers[1])

        assert (
            PaymentProviderHealthCheckSelector.get_provider_check_count(
                providers[0].pk,
            )
            == 2
        )

    def test_successful_failed_healthy_and_unhealthy_counts(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(providers[0])
        health_check_factory(
            providers[0],
            status=PaymentProviderHealthCheck.Status.ERROR,
        )
        health_check_factory(
            providers[0],
            status=PaymentProviderHealthCheck.Status.TIMEOUT,
        )

        assert (
            PaymentProviderHealthCheckSelector.get_successful_check_count(
                provider_id=providers[0].pk,
            )
            == 1
        )
        assert (
            PaymentProviderHealthCheckSelector.get_failed_check_count(
                provider_id=providers[0].pk,
            )
            == 2
        )
        assert (
            PaymentProviderHealthCheckSelector.get_healthy_check_count(
                provider_id=providers[0].pk,
            )
            == 1
        )
        assert (
            PaymentProviderHealthCheckSelector.get_unhealthy_check_count(
                provider_id=providers[0].pk,
            )
            == 2
        )

    def test_has_checks_checks_provider_status_and_type(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(
            providers[0],
            check_type=PaymentProviderHealthCheck.CheckType.WEBHOOK,
            status=PaymentProviderHealthCheck.Status.ERROR,
        )

        assert PaymentProviderHealthCheckSelector.has_checks(
            provider_id=providers[0].pk,
            status=PaymentProviderHealthCheck.Status.ERROR,
            check_type=PaymentProviderHealthCheck.CheckType.WEBHOOK,
        )
        assert not PaymentProviderHealthCheckSelector.has_checks(
            provider_id=providers[1].pk,
        )
        assert not PaymentProviderHealthCheckSelector.has_checks(
            provider_id="invalid",
        )

    def test_provider_has_healthy_check_supports_optional_filters(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(
            providers[0],
            environment=PaymentProviderHealthCheck.Environment.LIVE,
            check_type=PaymentProviderHealthCheck.CheckType.API,
        )

        assert PaymentProviderHealthCheckSelector.provider_has_healthy_check(
            providers[0].pk,
            environment=PaymentProviderHealthCheck.Environment.LIVE,
            check_type=PaymentProviderHealthCheck.CheckType.API,
        )
        assert not PaymentProviderHealthCheckSelector.provider_has_healthy_check(
            providers[0].pk,
            environment=PaymentProviderHealthCheck.Environment.TEST,
        )
        assert not PaymentProviderHealthCheckSelector.provider_has_healthy_check(
            "invalid",
        )

    def test_provider_has_healthy_check_rejects_nonpositive_window(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(providers[0])

        assert not PaymentProviderHealthCheckSelector.provider_has_healthy_check(
            providers[0].pk,
            within_minutes=0,
        )

    def test_get_average_response_time_filters_successful_checks_by_default(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(providers[0], response_time_ms=100)
        health_check_factory(
            providers[0],
            status=PaymentProviderHealthCheck.Status.ERROR,
            response_time_ms=900,
        )

        average = PaymentProviderHealthCheckSelector.get_average_response_time(
            provider_id=providers[0].pk,
        )

        assert average == 100

    def test_get_average_response_time_can_include_failed_checks(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(providers[0], response_time_ms=100)
        health_check_factory(
            providers[0],
            status=PaymentProviderHealthCheck.Status.ERROR,
            response_time_ms=300,
        )

        average = PaymentProviderHealthCheckSelector.get_average_response_time(
            provider_id=providers[0].pk,
            successful_only=False,
        )

        assert average == 200

    def test_get_slowest_and_fastest_checks_order_results(
        self,
        providers,
        health_check_factory,
    ):
        slowest = health_check_factory(
            providers[0],
            response_time_ms=900,
        )
        fastest = health_check_factory(
            providers[0],
            response_time_ms=100,
        )
        health_check_factory(
            providers[0],
            response_time_ms=500,
        )

        assert list(
            PaymentProviderHealthCheckSelector.get_slowest_checks(
                provider_id=providers[0].pk,
                limit=1,
            ),
        ) == [slowest]
        assert list(
            PaymentProviderHealthCheckSelector.get_fastest_checks(
                provider_id=providers[0].pk,
                limit=1,
            ),
        ) == [fastest]

    def test_get_slowest_and_fastest_checks_return_empty_for_nonpositive_limit(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(providers[0])

        assert not PaymentProviderHealthCheckSelector.get_slowest_checks(
            limit=0,
        ).exists()
        assert not PaymentProviderHealthCheckSelector.get_fastest_checks(
            limit=-1,
        ).exists()

    def test_get_long_running_checks_filters_by_duration(
        self,
        providers,
        health_check_factory,
    ):
        expected = health_check_factory(
            providers[0],
            response_time_ms=1000,
        )
        health_check_factory(
            providers[0],
            response_time_ms=100,
        )

        results = PaymentProviderHealthCheckSelector.get_long_running_checks(
            minimum_duration_ms=500,
            provider_id=providers[0].pk,
        )

        assert list(results) == [expected]

    def test_get_latest_status_for_provider_returns_status(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(
            providers[0],
            status=PaymentProviderHealthCheck.Status.ERROR,
        )

        assert (
            PaymentProviderHealthCheckSelector.get_latest_status_for_provider(
                providers[0].pk,
            )
            == PaymentProviderHealthCheck.Status.ERROR
        )
        assert (
            PaymentProviderHealthCheckSelector.get_latest_status_for_provider(
                providers[1].pk,
            )
            is None
        )

    def test_get_latest_successful_and_failed_checks(
        self,
        providers,
        health_check_factory,
    ):
        successful = health_check_factory(providers[0])
        failed = health_check_factory(
            providers[0],
            status=PaymentProviderHealthCheck.Status.ERROR,
        )

        assert (
            PaymentProviderHealthCheckSelector.get_latest_successful_check_for_provider(
                providers[0].pk,
            )
            == successful
        )
        assert (
            PaymentProviderHealthCheckSelector.get_latest_failed_check_for_provider(
                providers[0].pk,
            )
            == failed
        )

    def test_get_latest_check_per_provider_returns_one_record_per_provider(
        self,
        providers,
        health_check_factory,
    ):
        now = timezone.now()
        health_check_factory(
            providers[0],
            checked_at=now - timedelta(hours=1),
        )
        latest_first = health_check_factory(
            providers[0],
            checked_at=now,
        )
        latest_second = health_check_factory(
            providers[1],
            checked_at=now - timedelta(minutes=30),
        )

        results = (
            PaymentProviderHealthCheckSelector.get_latest_check_per_provider(
                provider_ids=[providers[0].pk, providers[1].pk],
            )
        )

        assert {item.pk for item in results} == {
            latest_first.pk,
            latest_second.pk,
        }

    def test_get_checks_with_and_without_response(
        self,
        providers,
        health_check_factory,
    ):
        with_response = health_check_factory(
            providers[0],
            response_status_code=200,
        )
        without_response = health_check_factory(
            providers[0],
            response_status_code=None,
        )

        assert list(
            PaymentProviderHealthCheckSelector.get_checks_with_response(
                provider_id=providers[0].pk,
            ),
        ) == [with_response]
        assert list(
            PaymentProviderHealthCheckSelector.get_checks_without_response(
                provider_id=providers[0].pk,
            ),
        ) == [without_response]

    def test_get_checks_by_response_code_range(
        self,
        providers,
        health_check_factory,
    ):
        expected = health_check_factory(
            providers[0],
            response_status_code=503,
        )
        health_check_factory(
            providers[0],
            response_status_code=200,
        )

        results = (
            PaymentProviderHealthCheckSelector.get_checks_by_response_code_range(
                500,
                599,
                provider_id=providers[0].pk,
            )
        )

        assert list(results) == [expected]

    def test_get_checks_by_response_code_range_returns_empty_for_invalid_range(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(providers[0], response_status_code=200)

        assert not PaymentProviderHealthCheckSelector.get_checks_by_response_code_range(
            599,
            400,
        ).exists()

    def test_get_checks_with_and_without_response_time(
        self,
        providers,
        health_check_factory,
    ):
        with_time = health_check_factory(
            providers[0],
            response_time_ms=250,
        )
        without_time = health_check_factory(
            providers[0],
            response_time_ms=None,
        )

        assert list(
            PaymentProviderHealthCheckSelector.get_checks_with_response_time(
                provider_id=providers[0].pk,
            ),
        ) == [with_time]
        assert list(
            PaymentProviderHealthCheckSelector.get_checks_without_response_time(
                provider_id=providers[0].pk,
            ),
        ) == [without_time]

    def test_get_checks_within_response_time_filters_inclusive_range(
        self,
        providers,
        health_check_factory,
    ):
        expected = health_check_factory(
            providers[0],
            response_time_ms=500,
        )
        health_check_factory(
            providers[0],
            response_time_ms=1000,
        )

        results = (
            PaymentProviderHealthCheckSelector.get_checks_within_response_time(
                400,
                600,
                provider_id=providers[0].pk,
            )
        )

        assert list(results) == [expected]

    def test_get_checks_within_response_time_returns_empty_for_invalid_range(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(providers[0], response_time_ms=500)

        assert not PaymentProviderHealthCheckSelector.get_checks_within_response_time(
            -1,
            500,
        ).exists()
        assert not PaymentProviderHealthCheckSelector.get_checks_within_response_time(
            600,
            500,
        ).exists()

    def test_provider_specific_queryset_helpers(
        self,
        providers,
        health_check_factory,
    ):
        by_type = health_check_factory(
            providers[0],
            check_type=PaymentProviderHealthCheck.CheckType.DATABASE,
        )
        by_status = health_check_factory(
            providers[0],
            status=PaymentProviderHealthCheck.Status.ERROR,
        )
        by_environment = health_check_factory(
            providers[0],
            environment=PaymentProviderHealthCheck.Environment.LIVE,
        )

        assert list(
            PaymentProviderHealthCheckSelector.get_queryset_for_provider_and_type(
                providers[0].pk,
                PaymentProviderHealthCheck.CheckType.DATABASE,
            ),
        ) == [by_type]
        assert list(
            PaymentProviderHealthCheckSelector.get_queryset_for_provider_and_status(
                providers[0].pk,
                PaymentProviderHealthCheck.Status.ERROR,
            ),
        ) == [by_status]
        assert list(
            PaymentProviderHealthCheckSelector.get_queryset_for_provider_and_environment(
                providers[0].pk,
                PaymentProviderHealthCheck.Environment.LIVE,
            ),
        ) == [by_environment]

    def test_provider_specific_queryset_helpers_return_empty_for_invalid_id(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(providers[0])

        assert not PaymentProviderHealthCheckSelector.get_queryset_for_provider_and_type(
            "invalid",
            PaymentProviderHealthCheck.CheckType.API,
        ).exists()
        assert not PaymentProviderHealthCheckSelector.get_queryset_for_provider_and_status(
            "invalid",
            PaymentProviderHealthCheck.Status.HEALTHY,
        ).exists()
        assert not PaymentProviderHealthCheckSelector.get_queryset_for_provider_and_environment(
            "invalid",
            PaymentProviderHealthCheck.Environment.TEST,
        ).exists()

    def test_get_distinct_provider_ids_returns_unique_provider_ids(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(providers[0])
        health_check_factory(providers[0])
        health_check_factory(
            providers[1],
            status=PaymentProviderHealthCheck.Status.ERROR,
        )

        results = set(
            PaymentProviderHealthCheckSelector.get_distinct_provider_ids(),
        )

        assert results == {providers[0].pk, providers[1].pk}

    def test_get_distinct_provider_ids_applies_filters(
        self,
        providers,
        health_check_factory,
    ):
        health_check_factory(
            providers[0],
            status=PaymentProviderHealthCheck.Status.ERROR,
            check_type=PaymentProviderHealthCheck.CheckType.WEBHOOK,
            environment=PaymentProviderHealthCheck.Environment.LIVE,
            is_active=True,
        )
        health_check_factory(
            providers[1],
            status=PaymentProviderHealthCheck.Status.HEALTHY,
            check_type=PaymentProviderHealthCheck.CheckType.API,
            environment=PaymentProviderHealthCheck.Environment.TEST,
            is_active=True,
        )

        results = set(
            PaymentProviderHealthCheckSelector.get_distinct_provider_ids(
                status=PaymentProviderHealthCheck.Status.ERROR,
                check_type=PaymentProviderHealthCheck.CheckType.WEBHOOK,
                environment=PaymentProviderHealthCheck.Environment.LIVE,
                active_only=True,
            ),
        )

        assert results == {providers[0].pk}