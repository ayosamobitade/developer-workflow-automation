from datetime import timedelta
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_providers.models.provider_monitoring.payment_provider_health_check import (
    PaymentProviderHealthCheck,
)
from core.finance.payment_providers.services.provider_monitoring.payment_provider_health_check_service import (
    PaymentProviderHealthCheckService,
)
from core.finance.payment_providers.tests.factories.payment_provider_factory import (
    PaymentProviderFactory,
)


pytestmark = pytest.mark.django_db


@pytest.fixture
def provider():
    return PaymentProviderFactory()


@pytest.fixture
def another_provider():
    return PaymentProviderFactory()


@pytest.fixture
def service():
    return PaymentProviderHealthCheckService


def create_check(
    provider,
    *,
    status=PaymentProviderHealthCheck.Status.HEALTHY,
    check_type=PaymentProviderHealthCheck.CheckType.API,
    environment=PaymentProviderHealthCheck.Environment.TEST,
    checked_at=None,
    completed=True,
    response_time_ms=100,
    timeout_ms=5000,
    response_status_code=200,
    name="API health check",
    endpoint="https://provider.example.com/health",
    description="Provider health check",
    error_code="",
    error_message="",
    response_summary="OK",
    is_active=True,
    metadata=None,
):
    checked_at = checked_at or timezone.now()
    completed_at = checked_at + timedelta(milliseconds=100) if completed else None

    if status == PaymentProviderHealthCheck.Status.TIMEOUT and not error_message:
        error_message = "Request timed out."

    return PaymentProviderHealthCheckService.create_health_check(
        provider_id=provider.pk,
        status=status,
        check_type=check_type,
        environment=environment,
        checked_at=checked_at,
        completed_at=completed_at,
        response_time_ms=response_time_ms,
        timeout_ms=timeout_ms,
        response_status_code=response_status_code,
        name=name,
        endpoint=endpoint,
        description=description,
        error_code=error_code,
        error_message=error_message,
        response_summary=response_summary,
        is_active=is_active,
        metadata=metadata,
    )


class TestCreateHealthCheck:
    def test_creates_health_check_with_supplied_values(self, provider, service):
        checked_at = timezone.now()
        completed_at = checked_at + timedelta(milliseconds=250)

        health_check = service.create_health_check(
            provider_id=str(provider.pk),
            check_type=PaymentProviderHealthCheck.CheckType.CONNECTIVITY,
            status=PaymentProviderHealthCheck.Status.HEALTHY,
            environment=PaymentProviderHealthCheck.Environment.LIVE,
            name="  Connectivity check  ",
            endpoint="  https://provider.example.com/status  ",
            description="  Connectivity description  ",
            response_status_code=200,
            response_time_ms=250,
            timeout_ms=5000,
            response_summary="  Connection successful  ",
            checked_at=checked_at,
            completed_at=completed_at,
            metadata={"region": "eu-west"},
        )

        health_check.refresh_from_db()

        assert health_check.provider_id == provider.pk
        assert health_check.check_type == PaymentProviderHealthCheck.CheckType.CONNECTIVITY
        assert health_check.status == PaymentProviderHealthCheck.Status.HEALTHY
        assert health_check.environment == PaymentProviderHealthCheck.Environment.LIVE
        assert health_check.name == "Connectivity check"
        assert health_check.endpoint == "https://provider.example.com/status"
        assert health_check.description == "Connectivity description"
        assert health_check.response_time_ms == 250
        assert health_check.timeout_ms == 5000
        assert health_check.response_status_code == 200
        assert health_check.response_summary == "Connection successful"
        assert health_check.checked_at == checked_at
        assert health_check.completed_at == completed_at
        assert health_check.is_successful is True
        assert health_check.metadata == {"region": "eu-west"}

    def test_uses_default_values(self, provider, service):
        health_check = service.create_health_check(provider_id=provider.pk)

        assert health_check.check_type == PaymentProviderHealthCheck.CheckType.API
        assert health_check.status == PaymentProviderHealthCheck.Status.HEALTHY
        assert health_check.environment == PaymentProviderHealthCheck.Environment.UNKNOWN
        assert health_check.is_active is True
        assert health_check.metadata == {}
        assert health_check.checked_at is not None
        assert health_check.is_successful is True

    def test_accepts_uuid_provider_id(self, provider, service):
        health_check = service.create_health_check(provider_id=provider.pk)

        assert health_check.provider_id == provider.pk

    def test_accepts_string_provider_id(self, provider, service):
        health_check = service.create_health_check(provider_id=str(provider.pk))

        assert health_check.provider_id == provider.pk

    @pytest.mark.parametrize("provider_id", [None, "", "invalid", "123"])
    def test_rejects_invalid_provider_id(self, provider_id, service):
        with pytest.raises(ValidationError) as exc_info:
            service.create_health_check(provider_id=provider_id)

        assert "provider" in exc_info.value.message_dict

    def test_rejects_nonexistent_provider(self, service):
        with pytest.raises(ValidationError):
            service.create_health_check(provider_id=uuid4())

    @pytest.mark.parametrize(
        ("field_name", "invalid_value"),
        [
            ("check_type", "invalid"),
            ("status", "invalid"),
            ("environment", "invalid"),
        ],
    )
    def test_rejects_invalid_choice_values(
        self,
        provider,
        service,
        field_name,
        invalid_value,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.create_health_check(
                provider_id=provider.pk,
                **{field_name: invalid_value},
            )

        assert field_name in exc_info.value.message_dict

    def test_rejects_non_dictionary_metadata(self, provider, service):
        with pytest.raises(ValidationError) as exc_info:
            service.create_health_check(
                provider_id=provider.pk,
                metadata=["invalid"],
            )

        assert "metadata" in exc_info.value.message_dict

    def test_copies_metadata(self, provider, service):
        metadata = {"region": "us-east"}

        health_check = service.create_health_check(
            provider_id=provider.pk,
            metadata=metadata,
        )

        metadata["region"] = "eu-west"

        assert health_check.metadata == {"region": "us-east"}

    @pytest.mark.parametrize("response_time_ms", [-1, True, 1.5, "100"])
    def test_rejects_invalid_response_time(
        self,
        provider,
        service,
        response_time_ms,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.create_health_check(
                provider_id=provider.pk,
                response_time_ms=response_time_ms,
            )

        assert "response_time_ms" in exc_info.value.message_dict

    @pytest.mark.parametrize("timeout_ms", [0, -1, True, 1.5, "100"])
    def test_rejects_invalid_timeout(self, provider, service, timeout_ms):
        with pytest.raises(ValidationError) as exc_info:
            service.create_health_check(
                provider_id=provider.pk,
                timeout_ms=timeout_ms,
            )

        assert "timeout_ms" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "response_status_code",
        [-1, 600, True, 200.5, "200"],
    )
    def test_rejects_invalid_response_status_code(
        self,
        provider,
        service,
        response_status_code,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.create_health_check(
                provider_id=provider.pk,
                response_status_code=response_status_code,
            )

        assert "response_status_code" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "field_name",
        [
            "name",
            "endpoint",
            "description",
            "error_code",
            "error_message",
            "response_summary",
        ],
    )
    def test_rejects_non_string_text_fields(
        self,
        provider,
        service,
        field_name,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.create_health_check(
                provider_id=provider.pk,
                **{field_name: 123},
            )

        assert field_name in exc_info.value.message_dict

    def test_rejects_completion_before_check_time(self, provider, service):
        checked_at = timezone.now()
        completed_at = checked_at - timedelta(seconds=1)

        with pytest.raises(ValidationError) as exc_info:
            service.create_health_check(
                provider_id=provider.pk,
                checked_at=checked_at,
                completed_at=completed_at,
            )

        assert "completed_at" in exc_info.value.message_dict

    def test_allows_pending_health_check(self, provider, service):
        health_check = service.create_health_check(
            provider_id=provider.pk,
            completed_at=None,
        )

        assert health_check.completed_at is None
        assert health_check.is_completed is False

    def test_rejects_timeout_without_error_message(self, provider, service):
        with pytest.raises(ValidationError) as exc_info:
            service.create_health_check(
                provider_id=provider.pk,
                status=PaymentProviderHealthCheck.Status.TIMEOUT,
            )

        assert "error_message" in exc_info.value.message_dict


class TestRecordHealthCheck:
    def test_records_completed_health_check(self, provider, service):
        checked_at = timezone.now()
        completed_at = checked_at + timedelta(seconds=1)

        health_check = service.record_health_check(
            provider_id=provider.pk,
            status=PaymentProviderHealthCheck.Status.HEALTHY,
            check_type=PaymentProviderHealthCheck.CheckType.AUTHENTICATION,
            environment=PaymentProviderHealthCheck.Environment.LIVE,
            response_time_ms=150,
            response_status_code=200,
            checked_at=checked_at,
            completed_at=completed_at,
            metadata={"source": "scheduled"},
        )

        assert health_check.completed_at == completed_at
        assert health_check.is_completed is True
        assert health_check.is_active is True
        assert health_check.is_successful is True
        assert health_check.metadata == {"source": "scheduled"}

    def test_defaults_completion_time_when_not_supplied(self, provider, service):
        health_check = service.record_health_check(
            provider_id=provider.pk,
            status=PaymentProviderHealthCheck.Status.HEALTHY,
        )

        assert health_check.completed_at is not None
        assert health_check.completed_at >= health_check.checked_at

    def test_records_non_healthy_status(self, provider, service):
        health_check = service.record_health_check(
            provider_id=provider.pk,
            status=PaymentProviderHealthCheck.Status.UNHEALTHY,
            error_message="Provider unavailable.",
        )

        assert health_check.status == PaymentProviderHealthCheck.Status.UNHEALTHY
        assert health_check.is_successful is False


class TestUpdateHealthCheck:
    def test_updates_supported_fields(self, provider, service):
        health_check = create_check(provider)

        updated = service.update_health_check(
            health_check.pk,
            name="Updated check",
            description="Updated description",
            response_time_ms=350,
            response_status_code=204,
            response_summary="Updated response",
            metadata={"updated": True},
            environment=PaymentProviderHealthCheck.Environment.LIVE,
        )

        updated.refresh_from_db()

        assert updated.name == "Updated check"
        assert updated.description == "Updated description"
        assert updated.response_time_ms == 350
        assert updated.response_status_code == 204
        assert updated.response_summary == "Updated response"
        assert updated.metadata == {"updated": True}
        assert updated.environment == PaymentProviderHealthCheck.Environment.LIVE

    def test_returns_instance_when_no_updates_are_supplied(self, provider, service):
        health_check = create_check(provider)

        updated = service.update_health_check(health_check.pk)

        assert updated.pk == health_check.pk
        assert updated.name == health_check.name

    def test_accepts_string_health_check_id(self, provider, service):
        health_check = create_check(provider)

        updated = service.update_health_check(
            str(health_check.pk),
            name="Updated",
        )

        assert updated.name == "Updated"

    @pytest.mark.parametrize("health_check_id", [None, "", "invalid", "123"])
    def test_rejects_invalid_health_check_id(
        self,
        health_check_id,
        service,
    ):
        with pytest.raises(ValidationError) as exc_info:
            service.update_health_check(health_check_id, name="Updated")

        assert "id" in exc_info.value.message_dict

    def test_raises_for_nonexistent_health_check(self, service):
        with pytest.raises(PaymentProviderHealthCheck.DoesNotExist):
            service.update_health_check(uuid4(), name="Updated")

    def test_rejects_unsupported_fields(self, provider, service):
        health_check = create_check(provider)

        with pytest.raises(ValidationError) as exc_info:
            service.update_health_check(
                health_check.pk,
                provider_id=uuid4(),
            )

        assert "fields" in exc_info.value.message_dict

    def test_rejects_invalid_choice_update(self, provider, service):
        health_check = create_check(provider)

        with pytest.raises(ValidationError) as exc_info:
            service.update_health_check(health_check.pk, status="invalid")

        assert "status" in exc_info.value.message_dict

    def test_rejects_invalid_metadata_update(self, provider, service):
        health_check = create_check(provider)

        with pytest.raises(ValidationError) as exc_info:
            service.update_health_check(
                health_check.pk,
                metadata="invalid",
            )

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_invalid_response_time_update(self, provider, service):
        health_check = create_check(provider)

        with pytest.raises(ValidationError) as exc_info:
            service.update_health_check(
                health_check.pk,
                response_time_ms=-1,
            )

        assert "response_time_ms" in exc_info.value.message_dict

    def test_rejects_invalid_datetime_range_update(self, provider, service):
        health_check = create_check(provider)
        earlier = health_check.checked_at - timedelta(seconds=1)

        with pytest.raises(ValidationError) as exc_info:
            service.update_health_check(
                health_check.pk,
                completed_at=earlier,
            )

        assert "completed_at" in exc_info.value.message_dict

    def test_does_not_change_database_when_validation_fails(
        self,
        provider,
        service,
    ):
        health_check = create_check(provider, name="Original")

        with pytest.raises(ValidationError):
            service.update_health_check(
                health_check.pk,
                name="Changed",
                response_time_ms=-1,
            )

        health_check.refresh_from_db()
        assert health_check.name == "Original"


class TestCompleteHealthCheck:
    def test_completes_pending_check(self, provider, service):
        health_check = create_check(provider, completed=False)
        completed_at = timezone.now() + timedelta(seconds=1)

        completed = service.complete_health_check(
            health_check.pk,
            status=PaymentProviderHealthCheck.Status.HEALTHY,
            response_time_ms=180,
            response_status_code=200,
            response_summary="Successful response",
            completed_at=completed_at,
            metadata={"completed": True},
        )

        completed.refresh_from_db()

        assert completed.status == PaymentProviderHealthCheck.Status.HEALTHY
        assert completed.response_time_ms == 180
        assert completed.response_status_code == 200
        assert completed.response_summary == "Successful response"
        assert completed.completed_at == completed_at
        assert completed.is_successful is True
        assert completed.is_completed is True
        assert completed.metadata == {"completed": True}

    def test_rejects_invalid_status(self, provider, service):
        health_check = create_check(provider, completed=False)

        with pytest.raises(ValidationError) as exc_info:
            service.complete_health_check(
                health_check.pk,
                status="invalid",
            )

        assert "status" in exc_info.value.message_dict

    def test_rejects_error_message_for_healthy_status(self, provider, service):
        health_check = create_check(provider, completed=False)

        with pytest.raises(ValidationError) as exc_info:
            service.complete_health_check(
                health_check.pk,
                status=PaymentProviderHealthCheck.Status.HEALTHY,
                error_message="Unexpected error",
            )

        assert "error_message" in exc_info.value.message_dict

    def test_rejects_already_completed_check(self, provider, service):
        health_check = create_check(provider)

        with pytest.raises(ValidationError) as exc_info:
            service.complete_health_check(
                health_check.pk,
                status=PaymentProviderHealthCheck.Status.HEALTHY,
            )

        assert "completed_at" in exc_info.value.message_dict

    def test_rejects_completion_before_checked_at(self, provider, service):
        health_check = create_check(provider, completed=False)
        completed_at = health_check.checked_at - timedelta(seconds=1)

        with pytest.raises(ValidationError) as exc_info:
            service.complete_health_check(
                health_check.pk,
                status=PaymentProviderHealthCheck.Status.HEALTHY,
                completed_at=completed_at,
            )

        assert "completed_at" in exc_info.value.message_dict

    def test_rejects_invalid_response_values(self, provider, service):
        health_check = create_check(provider, completed=False)

        with pytest.raises(ValidationError) as exc_info:
            service.complete_health_check(
                health_check.pk,
                status=PaymentProviderHealthCheck.Status.HEALTHY,
                response_time_ms=-1,
            )

        assert "response_time_ms" in exc_info.value.message_dict

    def test_preserves_metadata_when_metadata_is_omitted(self, provider, service):
        health_check = create_check(
            provider,
            completed=False,
            metadata={"existing": True},
        )

        completed = service.complete_health_check(
            health_check.pk,
            status=PaymentProviderHealthCheck.Status.HEALTHY,
        )

        assert completed.metadata == {"existing": True}


class TestStatusTransitionMethods:
    def test_mark_healthy(self, provider, service):
        health_check = create_check(provider, completed=False)

        updated = service.mark_healthy(
            health_check.pk,
            response_time_ms=120,
            response_status_code=200,
            response_summary="Healthy",
        )

        assert updated.status == PaymentProviderHealthCheck.Status.HEALTHY
        assert updated.is_successful is True
        assert updated.response_time_ms == 120
        assert updated.response_status_code == 200

    def test_mark_degraded(self, provider, service):
        health_check = create_check(provider, completed=False)

        updated = service.mark_degraded(
            health_check.pk,
            error_code="SLOW_RESPONSE",
            error_message="Response was slower than expected.",
            response_time_ms=4000,
            response_status_code=200,
        )

        assert updated.status == PaymentProviderHealthCheck.Status.DEGRADED
        assert updated.is_successful is False
        assert updated.error_code == "SLOW_RESPONSE"
        assert updated.error_message == "Response was slower than expected."

    def test_mark_unhealthy(self, provider, service):
        health_check = create_check(provider, completed=False)

        updated = service.mark_unhealthy(
            health_check.pk,
            error_code="UNAVAILABLE",
            error_message="Provider unavailable.",
            response_status_code=503,
        )

        assert updated.status == PaymentProviderHealthCheck.Status.UNHEALTHY
        assert updated.is_successful is False
        assert updated.error_code == "UNAVAILABLE"

    def test_mark_timeout(self, provider, service):
        health_check = create_check(provider, completed=False)

        updated = service.mark_timeout(
            health_check.pk,
            error_message="Request timed out.",
            response_time_ms=5000,
        )

        assert updated.status == PaymentProviderHealthCheck.Status.TIMEOUT
        assert updated.error_message == "Request timed out."
        assert updated.is_successful is False
        assert updated.is_completed is True

    def test_mark_timeout_rejects_blank_error_message(self, provider, service):
        health_check = create_check(provider, completed=False)

        with pytest.raises(ValidationError) as exc_info:
            service.mark_timeout(
                health_check.pk,
                error_message="   ",
            )

        assert "error_message" in exc_info.value.message_dict

    def test_mark_error(self, provider, service):
        health_check = create_check(provider, completed=False)

        updated = service.mark_error(
            health_check.pk,
            error_code="REMOTE_ERROR",
            error_message="Remote service returned an error.",
            response_time_ms=250,
        )

        assert updated.status == PaymentProviderHealthCheck.Status.ERROR
        assert updated.error_code == "REMOTE_ERROR"
        assert updated.is_successful is False

    def test_skip_health_check(self, provider, service):
        health_check = create_check(provider, completed=False)

        updated = service.skip_health_check(
            health_check.pk,
            reason="Check skipped during maintenance.",
        )

        assert updated.status == PaymentProviderHealthCheck.Status.SKIPPED
        assert updated.error_message == "Check skipped during maintenance."
        assert updated.is_successful is False
        assert updated.is_completed is True

    def test_status_transition_methods_reject_completed_checks(
        self,
        provider,
        service,
    ):
        health_check = create_check(provider)

        with pytest.raises(ValidationError):
            service.mark_degraded(
                health_check.pk,
                error_message="Already completed.",
            )


class TestActivationMethods:
    def test_deactivates_active_check(self, provider, service):
        health_check = create_check(provider, is_active=True)

        updated = service.deactivate_health_check(health_check.pk)

        updated.refresh_from_db()
        assert updated.is_active is False

    def test_deactivation_is_idempotent(self, provider, service):
        health_check = create_check(provider, is_active=False)

        updated = service.deactivate_health_check(health_check.pk)

        assert updated.is_active is False

    def test_activates_inactive_check(self, provider, service):
        health_check = create_check(provider, is_active=False)

        updated = service.activate_health_check(health_check.pk)

        updated.refresh_from_db()
        assert updated.is_active is True

    def test_activation_is_idempotent(self, provider, service):
        health_check = create_check(provider, is_active=True)

        updated = service.activate_health_check(health_check.pk)

        assert updated.is_active is True

    def test_deactivation_rejects_nonexistent_check(self, service):
        with pytest.raises(PaymentProviderHealthCheck.DoesNotExist):
            service.deactivate_health_check(uuid4())


class TestBulkDeactivation:
    def test_deactivates_all_active_checks_for_provider(self, provider, service):
        first = create_check(provider)
        second = create_check(
            provider,
            check_type=PaymentProviderHealthCheck.CheckType.CONNECTIVITY,
        )
        inactive = create_check(provider, is_active=False)

        count = service.deactivate_provider_checks(provider.pk)

        first.refresh_from_db()
        second.refresh_from_db()
        inactive.refresh_from_db()

        assert count == 2
        assert first.is_active is False
        assert second.is_active is False
        assert inactive.is_active is False

    def test_filters_provider_deactivation_by_check_type(self, provider, service):
        api_check = create_check(
            provider,
            check_type=PaymentProviderHealthCheck.CheckType.API,
        )
        connectivity_check = create_check(
            provider,
            check_type=PaymentProviderHealthCheck.CheckType.CONNECTIVITY,
        )

        count = service.deactivate_provider_checks(
            provider.pk,
            check_type=PaymentProviderHealthCheck.CheckType.API,
        )

        api_check.refresh_from_db()
        connectivity_check.refresh_from_db()

        assert count == 1
        assert api_check.is_active is False
        assert connectivity_check.is_active is True

    def test_filters_provider_deactivation_by_environment(self, provider, service):
        test_check = create_check(
            provider,
            environment=PaymentProviderHealthCheck.Environment.TEST,
        )
        live_check = create_check(
            provider,
            environment=PaymentProviderHealthCheck.Environment.LIVE,
        )

        count = service.deactivate_provider_checks(
            provider.pk,
            environment=PaymentProviderHealthCheck.Environment.TEST,
        )

        test_check.refresh_from_db()
        live_check.refresh_from_db()

        assert count == 1
        assert test_check.is_active is False
        assert live_check.is_active is True

    def test_rejects_invalid_provider_id_for_bulk_deactivation(self, service):
        with pytest.raises(ValidationError):
            service.deactivate_provider_checks("invalid")

    def test_rejects_invalid_check_type_for_bulk_deactivation(
        self,
        provider,
        service,
    ):
        with pytest.raises(ValidationError):
            service.deactivate_provider_checks(
                provider.pk,
                check_type="invalid",
            )

    def test_rejects_invalid_environment_for_bulk_deactivation(
        self,
        provider,
        service,
    ):
        with pytest.raises(ValidationError):
            service.deactivate_provider_checks(
                provider.pk,
                environment="invalid",
            )

    def test_deactivates_checks_before_cutoff(self, provider, service):
        now = timezone.now()
        old_check = create_check(
            provider,
            checked_at=now - timedelta(days=2),
        )
        recent_check = create_check(
            provider,
            checked_at=now - timedelta(hours=1),
        )

        count = service.deactivate_checks_before(
            now - timedelta(days=1),
            provider_id=provider.pk,
        )

        old_check.refresh_from_db()
        recent_check.refresh_from_db()

        assert count == 1
        assert old_check.is_active is False
        assert recent_check.is_active is True

    def test_deactivates_inactive_and_active_checks_when_active_only_false(
        self,
        provider,
        service,
    ):
        checked_at = timezone.now() - timedelta(days=2)
        active_check = create_check(provider, checked_at=checked_at)
        inactive_check = create_check(
            provider,
            checked_at=checked_at,
            is_active=False,
        )

        count = service.deactivate_checks_before(
            timezone.now() - timedelta(days=1),
            active_only=False,
        )

        active_check.refresh_from_db()
        inactive_check.refresh_from_db()

        assert count == 2
        assert active_check.is_active is False
        assert inactive_check.is_active is False

    def test_rejects_invalid_cutoff(self, service):
        with pytest.raises(ValidationError) as exc_info:
            service.deactivate_checks_before("invalid")

        assert "cutoff" in exc_info.value.message_dict

    def test_rejects_invalid_provider_id_for_cutoff_deactivation(
        self,
        service,
    ):
        with pytest.raises(ValidationError):
            service.deactivate_checks_before(
                timezone.now(),
                provider_id="invalid",
            )

    def test_deactivates_superseded_checks_and_keeps_latest(
        self,
        provider,
        service,
    ):
        now = timezone.now()
        older = create_check(
            provider,
            checked_at=now - timedelta(hours=3),
        )
        middle = create_check(
            provider,
            checked_at=now - timedelta(hours=2),
        )
        latest = create_check(
            provider,
            checked_at=now - timedelta(hours=1),
        )

        count = service.deactivate_superseded_checks(
            provider.pk,
            check_type=PaymentProviderHealthCheck.CheckType.API,
            environment=PaymentProviderHealthCheck.Environment.TEST,
            keep_latest=1,
        )

        older.refresh_from_db()
        middle.refresh_from_db()
        latest.refresh_from_db()

        assert count == 2
        assert older.is_active is False
        assert middle.is_active is False
        assert latest.is_active is True

    def test_can_deactivate_all_superseded_checks(self, provider, service):
        first = create_check(provider)
        second = create_check(
            provider,
            checked_at=timezone.now() + timedelta(seconds=1),
        )

        count = service.deactivate_superseded_checks(
            provider.pk,
            check_type=PaymentProviderHealthCheck.CheckType.API,
            environment=PaymentProviderHealthCheck.Environment.TEST,
            keep_latest=0,
        )

        first.refresh_from_db()
        second.refresh_from_db()

        assert count == 2
        assert first.is_active is False
        assert second.is_active is False

    def test_rejects_negative_keep_latest(self, provider, service):
        with pytest.raises(ValidationError) as exc_info:
            service.deactivate_superseded_checks(
                provider.pk,
                check_type=PaymentProviderHealthCheck.CheckType.API,
                environment=PaymentProviderHealthCheck.Environment.TEST,
                keep_latest=-1,
            )

        assert "keep_latest" in exc_info.value.message_dict

    def test_rejects_invalid_superseded_check_filters(self, provider, service):
        with pytest.raises(ValidationError):
            service.deactivate_superseded_checks(
                provider.pk,
                check_type="invalid",
                environment=PaymentProviderHealthCheck.Environment.TEST,
            )

        with pytest.raises(ValidationError):
            service.deactivate_superseded_checks(
                provider.pk,
                check_type=PaymentProviderHealthCheck.CheckType.API,
                environment="invalid",
            )


class TestMetadataMethods:
    def test_merges_metadata_updates(self, provider, service):
        health_check = create_check(
            provider,
            metadata={"region": "us-east", "version": 1},
        )

        updated = service.update_metadata(
            health_check.pk,
            {"version": 2, "source": "monitor"},
        )

        assert updated.metadata == {
            "region": "us-east",
            "version": 2,
            "source": "monitor",
        }

    def test_replaces_metadata_when_requested(self, provider, service):
        health_check = create_check(
            provider,
            metadata={"region": "us-east", "version": 1},
        )

        updated = service.update_metadata(
            health_check.pk,
            {"source": "monitor"},
            replace=True,
        )

        assert updated.metadata == {"source": "monitor"}

    def test_rejects_non_dictionary_metadata_updates(self, provider, service):
        health_check = create_check(provider)

        with pytest.raises(ValidationError) as exc_info:
            service.update_metadata(health_check.pk, ["invalid"])

        assert "metadata" in exc_info.value.message_dict

    def test_update_metadata_does_not_mutate_input(self, provider, service):
        health_check = create_check(provider, metadata={"existing": True})
        updates = {"new": True}

        service.update_metadata(health_check.pk, updates)

        assert updates == {"new": True}

    def test_removes_metadata_key(self, provider, service):
        health_check = create_check(
            provider,
            metadata={"remove": True, "keep": True},
        )

        updated = service.remove_metadata_key(health_check.pk, "remove")

        assert updated.metadata == {"keep": True}

    def test_removing_missing_metadata_key_is_safe(self, provider, service):
        health_check = create_check(provider, metadata={"keep": True})

        updated = service.remove_metadata_key(health_check.pk, "missing")

        assert updated.metadata == {"keep": True}

    @pytest.mark.parametrize("key", ["", None, 123])
    def test_rejects_invalid_metadata_key(self, provider, service, key):
        health_check = create_check(provider)

        with pytest.raises(ValidationError) as exc_info:
            service.remove_metadata_key(health_check.pk, key)

        assert "key" in exc_info.value.message_dict

    def test_reads_metadata_value(self, provider, service):
        health_check = create_check(
            provider,
            metadata={"region": "eu-west"},
        )

        assert service.get_health_check_metadata_value(
            health_check.pk,
            "region",
        ) == "eu-west"

    def test_returns_default_for_missing_metadata_value(self, provider, service):
        health_check = create_check(provider, metadata={})

        assert service.get_health_check_metadata_value(
            health_check.pk,
            "missing",
            "default",
        ) == "default"


class TestSingleHealthCheckRetrieval:
    def test_get_health_check_returns_existing_record(self, provider, service):
        health_check = create_check(provider)

        result = service.get_health_check(health_check.pk)

        assert result.pk == health_check.pk

    def test_get_health_check_returns_none_for_invalid_id(self, service):
        assert service.get_health_check("invalid") is None

    def test_get_health_check_returns_none_for_missing_id(self, service):
        assert service.get_health_check(uuid4()) is None

    def test_get_health_check_or_raise_returns_existing_record(
        self,
        provider,
        service,
    ):
        health_check = create_check(provider)

        result = service.get_health_check_or_raise(str(health_check.pk))

        assert result.pk == health_check.pk

    def test_get_health_check_or_raise_raises_for_missing_record(self, service):
        with pytest.raises(PaymentProviderHealthCheck.DoesNotExist):
            service.get_health_check_or_raise(uuid4())


class TestProviderRetrieval:
    def test_get_provider_health_checks_returns_provider_records(
        self,
        provider,
        another_provider,
        service,
    ):
        first = create_check(provider)
        second = create_check(
            provider,
            status=PaymentProviderHealthCheck.Status.DEGRADED,
        )
        create_check(another_provider)

        results = service.get_provider_health_checks(provider.pk)

        assert set(results.values_list("pk", flat=True)) == {
            first.pk,
            second.pk,
        }

    def test_provider_checks_can_exclude_inactive_records(self, provider, service):
        active = create_check(provider, is_active=True)
        create_check(provider, is_active=False)

        results = service.get_provider_health_checks(
            provider.pk,
            include_inactive=False,
        )

        assert list(results.values_list("pk", flat=True)) == [active.pk]

    def test_get_latest_provider_health_check(self, provider, service):
        now = timezone.now()
        create_check(provider, checked_at=now - timedelta(hours=2))
        latest = create_check(provider, checked_at=now - timedelta(hours=1))

        result = service.get_latest_provider_health_check(provider.pk)

        assert result.pk == latest.pk

    def test_get_latest_provider_health_check_can_filter_by_type(
        self,
        provider,
        service,
    ):
        create_check(
            provider,
            check_type=PaymentProviderHealthCheck.CheckType.API,
        )
        connectivity = create_check(
            provider,
            check_type=PaymentProviderHealthCheck.CheckType.CONNECTIVITY,
            checked_at=timezone.now() + timedelta(seconds=1),
        )

        result = service.get_latest_provider_health_check(
            provider.pk,
            check_type=PaymentProviderHealthCheck.CheckType.CONNECTIVITY,
        )

        assert result.pk == connectivity.pk

    def test_get_latest_provider_health_check_can_filter_by_environment(
        self,
        provider,
        service,
    ):
        create_check(
            provider,
            environment=PaymentProviderHealthCheck.Environment.TEST,
        )
        live = create_check(
            provider,
            environment=PaymentProviderHealthCheck.Environment.LIVE,
            checked_at=timezone.now() + timedelta(seconds=1),
        )

        result = service.get_latest_provider_health_check(
            provider.pk,
            environment=PaymentProviderHealthCheck.Environment.LIVE,
        )

        assert result.pk == live.pk

    def test_get_latest_provider_health_check_can_require_active_record(
        self,
        provider,
        service,
    ):
        create_check(
            provider,
            is_active=False,
            checked_at=timezone.now() + timedelta(seconds=1),
        )
        active = create_check(provider)

        result = service.get_latest_provider_health_check(
            provider.pk,
            active_only=True,
        )

        assert result.pk == active.pk

    def test_get_latest_provider_health_status(self, provider, service):
        create_check(
            provider,
            status=PaymentProviderHealthCheck.Status.DEGRADED,
        )

        assert service.get_latest_provider_health_status(provider.pk) == (
            PaymentProviderHealthCheck.Status.DEGRADED
        )

    def test_latest_provider_status_returns_none_without_checks(
        self,
        provider,
        service,
    ):
        assert service.get_latest_provider_health_status(provider.pk) is None

    def test_get_provider_health_statistics(self, provider, service):
        create_check(provider)
        create_check(
            provider,
            status=PaymentProviderHealthCheck.Status.UNHEALTHY,
            error_message="Unavailable",
        )

        statistics = service.get_provider_health_statistics(provider.pk)

        assert isinstance(statistics, dict)
        assert statistics["total_checks"] == 2

    def test_get_provider_health_summary(self, provider, service):
        create_check(provider)
        latest = create_check(
            provider,
            status=PaymentProviderHealthCheck.Status.HEALTHY,
            checked_at=timezone.now() + timedelta(seconds=1),
        )

        summary = service.get_provider_health_summary(provider.pk)

        assert summary["provider_id"] == provider.pk
        assert summary["latest_check"].pk == latest.pk
        assert summary["latest_status"] == PaymentProviderHealthCheck.Status.HEALTHY
        assert summary["has_recent_healthy_check"] is True
        assert summary["statistics"]["total_checks"] == 2

    def test_provider_health_summary_handles_invalid_provider_id(self, service):
        summary = service.get_provider_health_summary("invalid")

        assert summary["provider_id"] is None
        assert summary["latest_check"] is None
        assert summary["latest_status"] is None
        assert summary["has_recent_healthy_check"] is False

    def test_provider_is_healthy_when_healthy_check_exists(self, provider, service):
        create_check(provider)

        assert service.provider_is_healthy(provider.pk) is True

    def test_provider_is_not_healthy_without_healthy_check(
        self,
        provider,
        service,
    ):
        create_check(
            provider,
            status=PaymentProviderHealthCheck.Status.UNHEALTHY,
            error_message="Unavailable",
        )

        assert service.provider_is_healthy(provider.pk) is False

    def test_provider_is_healthy_can_filter_by_environment(self, provider, service):
        create_check(
            provider,
            environment=PaymentProviderHealthCheck.Environment.TEST,
        )

        assert service.provider_is_healthy(
            provider.pk,
            environment=PaymentProviderHealthCheck.Environment.LIVE,
        ) is False

    def test_provider_is_healthy_can_filter_by_check_type(self, provider, service):
        create_check(
            provider,
            check_type=PaymentProviderHealthCheck.CheckType.API,
        )

        assert service.provider_is_healthy(
            provider.pk,
            check_type=PaymentProviderHealthCheck.CheckType.CONNECTIVITY,
        ) is False

    def test_provider_is_healthy_can_apply_recency_window(self, provider, service):
        create_check(
            provider,
            checked_at=timezone.now() - timedelta(days=2),
        )

        assert service.provider_is_healthy(
            provider.pk,
            within_minutes=30,
        ) is False


class TestHealthCheckQueryMethods:
    def test_get_latest_checks_respects_limit(self, provider, service):
        now = timezone.now()
        checks = [
            create_check(
                provider,
                checked_at=now + timedelta(seconds=index),
            )
            for index in range(3)
        ]

        results = list(service.get_latest_checks(limit=2))

        assert len(results) == 2
        assert results[0].pk == checks[2].pk

    def test_get_latest_checks_for_provider(self, provider, another_provider, service):
        expected = create_check(provider)
        create_check(another_provider)

        results = service.get_latest_checks_for_provider(provider.pk)

        assert list(results.values_list("pk", flat=True)) == [expected.pk]

    def test_get_latest_check_per_provider(self, provider, another_provider, service):
        now = timezone.now()
        create_check(provider, checked_at=now - timedelta(hours=1))
        latest_provider_check = create_check(
            provider,
            checked_at=now,
        )
        another_provider_check = create_check(another_provider)

        results = service.get_latest_check_per_provider()

        result_ids = set(results.values_list("pk", flat=True))
        assert latest_provider_check.pk in result_ids
        assert another_provider_check.pk in result_ids
        assert len(result_ids) == 2

    def test_get_latest_check_per_provider_can_filter_provider_ids(
        self,
        provider,
        another_provider,
        service,
    ):
        expected = create_check(provider)
        create_check(another_provider)

        results = service.get_latest_check_per_provider(
            provider_ids=[provider.pk],
        )

        assert list(results.values_list("pk", flat=True)) == [expected.pk]

    def test_get_healthy_checks(self, provider, service):
        healthy = create_check(provider)
        create_check(
            provider,
            status=PaymentProviderHealthCheck.Status.UNHEALTHY,
            error_message="Unavailable",
        )

        results = service.get_healthy_checks(provider_id=provider.pk)

        assert list(results.values_list("pk", flat=True)) == [healthy.pk]

    def test_get_unhealthy_checks(self, provider, service):
        unhealthy = create_check(
            provider,
            status=PaymentProviderHealthCheck.Status.UNHEALTHY,
            error_message="Unavailable",
        )
        create_check(provider)

        results = service.get_unhealthy_checks(provider_id=provider.pk)

        assert list(results.values_list("pk", flat=True)) == [unhealthy.pk]

    def test_get_degraded_checks(self, provider, service):
        degraded = create_check(
            provider,
            status=PaymentProviderHealthCheck.Status.DEGRADED,
        )
        create_check(provider)

        results = service.get_degraded_checks(provider_id=provider.pk)

        assert list(results.values_list("pk", flat=True)) == [degraded.pk]

    def test_get_failed_checks(self, provider, service):
        failed = create_check(
            provider,
            status=PaymentProviderHealthCheck.Status.ERROR,
            error_message="Remote error",
        )
        create_check(provider)

        results = service.get_failed_checks(provider_id=provider.pk)

        assert failed.pk in set(results.values_list("pk", flat=True))

    def test_get_timeout_checks(self, provider, service):
        timeout = create_check(
            provider,
            status=PaymentProviderHealthCheck.Status.TIMEOUT,
            error_message="Timed out",
        )
        create_check(provider)

        results = service.get_timeout_checks(provider_id=provider.pk)

        assert list(results.values_list("pk", flat=True)) == [timeout.pk]

    def test_get_checks_by_status(self, provider, service):
        degraded = create_check(
            provider,
            status=PaymentProviderHealthCheck.Status.DEGRADED,
        )
        create_check(provider)

        results = service.get_checks_by_status(
            PaymentProviderHealthCheck.Status.DEGRADED,
            provider_id=provider.pk,
        )

        assert list(results.values_list("pk", flat=True)) == [degraded.pk]

    def test_get_checks_by_type(self, provider, service):
        connectivity = create_check(
            provider,
            check_type=PaymentProviderHealthCheck.CheckType.CONNECTIVITY,
        )
        create_check(provider)

        results = service.get_checks_by_type(
            PaymentProviderHealthCheck.CheckType.CONNECTIVITY,
            provider_id=provider.pk,
        )

        assert list(results.values_list("pk", flat=True)) == [connectivity.pk]

    def test_get_checks_by_environment(self, provider, service):
        live = create_check(
            provider,
            environment=PaymentProviderHealthCheck.Environment.LIVE,
        )
        create_check(provider)

        results = service.get_checks_by_environment(
            PaymentProviderHealthCheck.Environment.LIVE,
            provider_id=provider.pk,
        )

        assert list(results.values_list("pk", flat=True)) == [live.pk]

    def test_search_health_checks_matches_text(self, provider, service):
        matching = create_check(
            provider,
            name="Gateway connectivity",
            description="Primary payment gateway",
        )
        create_check(provider, name="Other check")

        results = service.search_health_checks("Gateway")

        assert matching.pk in set(results.values_list("pk", flat=True))

    def test_search_health_checks_supports_filters(self, provider, service):
        matching = create_check(
            provider,
            name="Live connectivity",
            check_type=PaymentProviderHealthCheck.CheckType.CONNECTIVITY,
            environment=PaymentProviderHealthCheck.Environment.LIVE,
            status=PaymentProviderHealthCheck.Status.HEALTHY,
        )
        create_check(
            provider,
            name="Live API",
            check_type=PaymentProviderHealthCheck.CheckType.API,
            environment=PaymentProviderHealthCheck.Environment.LIVE,
        )

        results = service.search_health_checks(
            "Live",
            check_type=PaymentProviderHealthCheck.CheckType.CONNECTIVITY,
            status=PaymentProviderHealthCheck.Status.HEALTHY,
            environment=PaymentProviderHealthCheck.Environment.LIVE,
        )

        assert list(results.values_list("pk", flat=True)) == [matching.pk]

    def test_filter_health_checks(self, provider, service):
        matching = create_check(
            provider,
            status=PaymentProviderHealthCheck.Status.HEALTHY,
            environment=PaymentProviderHealthCheck.Environment.TEST,
        )
        create_check(
            provider,
            status=PaymentProviderHealthCheck.Status.DEGRADED,
        )

        results = service.filter_health_checks(
            provider_id=provider.pk,
            status=PaymentProviderHealthCheck.Status.HEALTHY,
            environment=PaymentProviderHealthCheck.Environment.TEST,
        )

        assert matching.pk in set(results.values_list("pk", flat=True))

    def test_get_checks_checked_between(self, provider, service):
        now = timezone.now()
        matching = create_check(
            provider,
            checked_at=now - timedelta(hours=1),
        )
        create_check(
            provider,
            checked_at=now - timedelta(days=2),
        )

        results = service.get_checks_checked_between(
            now - timedelta(hours=2),
            now,
            provider_id=provider.pk,
        )

        assert list(results.values_list("pk", flat=True)) == [matching.pk]

    def test_get_recent_health_checks(self, provider, service):
        recent = create_check(
            provider,
            checked_at=timezone.now() - timedelta(minutes=10),
        )
        create_check(
            provider,
            checked_at=timezone.now() - timedelta(days=2),
        )

        results = service.get_recent_health_checks(
            hours=1,
            provider_id=provider.pk,
        )

        assert list(results.values_list("pk", flat=True)) == [recent.pk]

    def test_get_stale_health_checks(self, provider, service):
        stale = create_check(
            provider,
            checked_at=timezone.now() - timedelta(days=2),
        )
        create_check(provider)

        results = service.get_stale_health_checks(
            hours=24,
            provider_id=provider.pk,
        )

        assert list(results.values_list("pk", flat=True)) == [stale.pk]

    def test_get_slow_health_checks(self, provider, service):
        slow = create_check(provider, response_time_ms=1500)
        create_check(provider, response_time_ms=100)

        results = service.get_slow_health_checks(
            minimum_response_time_ms=1000,
            provider_id=provider.pk,
        )

        assert list(results.values_list("pk", flat=True)) == [slow.pk]

    def test_get_health_check_count(self, provider, service):
        create_check(provider)
        create_check(
            provider,
            status=PaymentProviderHealthCheck.Status.DEGRADED,
        )

        assert service.get_health_check_count(provider_id=provider.pk) == 2
        assert service.get_health_check_count(
            provider_id=provider.pk,
            status=PaymentProviderHealthCheck.Status.HEALTHY,
        ) == 1

    def test_get_provider_health_check_count(self, provider, service):
        create_check(provider)
        create_check(provider)

        assert service.get_provider_health_check_count(provider.pk) == 2

    def test_get_provider_check_type_counts(self, provider, service):
        create_check(
            provider,
            check_type=PaymentProviderHealthCheck.CheckType.API,
        )
        create_check(
            provider,
            check_type=PaymentProviderHealthCheck.CheckType.CONNECTIVITY,
        )

        results = list(
            service.get_provider_check_type_counts(provider_id=provider.pk)
        )

        totals = {item["check_type"]: item["total"] for item in results}
        assert totals[PaymentProviderHealthCheck.CheckType.API] == 1
        assert totals[PaymentProviderHealthCheck.CheckType.CONNECTIVITY] == 1

    def test_get_provider_environment_counts(self, provider, service):
        create_check(
            provider,
            environment=PaymentProviderHealthCheck.Environment.TEST,
        )
        create_check(
            provider,
            environment=PaymentProviderHealthCheck.Environment.LIVE,
        )

        results = list(
            service.get_provider_environment_counts(provider_id=provider.pk)
        )

        totals = {item["environment"]: item["total"] for item in results}
        assert totals[PaymentProviderHealthCheck.Environment.TEST] == 1
        assert totals[PaymentProviderHealthCheck.Environment.LIVE] == 1

    def test_get_provider_check_counts(self, provider, another_provider, service):
        create_check(provider)
        create_check(another_provider)

        results = list(
            service.get_provider_check_counts(
                provider_ids=[provider.pk, another_provider.pk],
            )
        )

        assert len(results) == 2

    def test_get_average_response_time(self, provider, service):
        create_check(provider, response_time_ms=100)
        create_check(provider, response_time_ms=300)

        assert service.get_average_response_time(provider_id=provider.pk) == 200.0

    def test_get_slowest_health_checks(self, provider, service):
        slowest = create_check(provider, response_time_ms=900)
        create_check(provider, response_time_ms=100)

        results = service.get_slowest_health_checks(
            provider_id=provider.pk,
            limit=1,
        )

        assert list(results.values_list("pk", flat=True)) == [slowest.pk]

    def test_get_fastest_health_checks(self, provider, service):
        fastest = create_check(provider, response_time_ms=100)
        create_check(provider, response_time_ms=900)

        results = service.get_fastest_health_checks(
            provider_id=provider.pk,
            limit=1,
        )

        assert list(results.values_list("pk", flat=True)) == [fastest.pk]

    def test_get_latest_successful_health_check(self, provider, service):
        successful = create_check(provider)
        create_check(
            provider,
            status=PaymentProviderHealthCheck.Status.UNHEALTHY,
            error_message="Unavailable",
            checked_at=timezone.now() + timedelta(seconds=1),
        )

        result = service.get_latest_successful_health_check(provider.pk)

        assert result.pk == successful.pk

    def test_get_latest_failed_health_check(self, provider, service):
        failed = create_check(
            provider,
            status=PaymentProviderHealthCheck.Status.ERROR,
            error_message="Remote error",
        )
        create_check(provider, checked_at=timezone.now() + timedelta(seconds=1))

        result = service.get_latest_failed_health_check(provider.pk)

        assert result.pk == failed.pk

    def test_provider_has_health_checks(self, provider, service):
        create_check(provider)

        assert service.provider_has_health_checks(provider.pk) is True
        assert service.provider_has_health_checks(
            provider.pk,
            status=PaymentProviderHealthCheck.Status.DEGRADED,
        ) is False

    def test_get_checks_with_errors(self, provider, service):
        with_error = create_check(
            provider,
            error_code="REMOTE_ERROR",
            error_message="Remote failure",
        )
        create_check(provider)

        results = service.get_checks_with_errors(provider_id=provider.pk)

        assert with_error.pk in set(results.values_list("pk", flat=True))

    def test_get_checks_by_error_code(self, provider, service):
        matching = create_check(provider, error_code="CONNECTION_FAILED")
        create_check(provider, error_code="OTHER")

        results = service.get_checks_by_error_code(
            "CONNECTION_FAILED",
            provider_id=provider.pk,
        )

        assert list(results.values_list("pk", flat=True)) == [matching.pk]

    def test_get_checks_by_endpoint(self, provider, service):
        matching = create_check(
            provider,
            endpoint="https://provider.example.com/payments",
        )
        create_check(
            provider,
            endpoint="https://provider.example.com/status",
        )

        results = service.get_checks_by_endpoint(
            "https://provider.example.com/payments",
            provider_id=provider.pk,
        )

        assert list(results.values_list("pk", flat=True)) == [matching.pk]

    def test_get_checks_by_metadata(self, provider, service):
        matching = create_check(
            provider,
            metadata={"region": "eu-west"},
        )
        create_check(
            provider,
            metadata={"region": "us-east"},
        )

        results = service.get_checks_by_metadata(
            "region",
            "eu-west",
            provider_id=provider.pk,
        )

        assert list(results.values_list("pk", flat=True)) == [matching.pk]

    def test_get_distinct_provider_ids(self, provider, another_provider, service):
        create_check(provider)
        create_check(provider)
        create_check(another_provider)

        provider_ids = set(service.get_distinct_provider_ids())

        assert provider.pk in provider_ids
        assert another_provider.pk in provider_ids
        assert len(provider_ids) == 2


class TestAggregateStatistics:
    def test_get_health_statistics(self, provider, another_provider, service):
        create_check(provider)
        create_check(
            provider,
            status=PaymentProviderHealthCheck.Status.UNHEALTHY,
            error_message="Unavailable",
        )
        create_check(another_provider)

        statistics = service.get_health_statistics()

        assert isinstance(statistics, dict)
        assert statistics["total_checks"] == 3

    def test_get_health_statistics_can_filter_provider_ids(
        self,
        provider,
        another_provider,
        service,
    ):
        create_check(provider)
        create_check(another_provider)

        statistics = service.get_health_statistics(
            provider_ids=[provider.pk],
        )

        assert statistics["total_checks"] == 1

    def test_get_health_statistics_can_filter_environment(
        self,
        provider,
        service,
    ):
        create_check(
            provider,
            environment=PaymentProviderHealthCheck.Environment.TEST,
        )
        create_check(
            provider,
            environment=PaymentProviderHealthCheck.Environment.LIVE,
        )

        statistics = service.get_health_statistics(
            environment=PaymentProviderHealthCheck.Environment.TEST,
        )

        assert statistics["total_checks"] == 1

    def test_get_health_statistics_can_filter_date_range(self, provider, service):
        now = timezone.now()
        create_check(
            provider,
            checked_at=now - timedelta(days=2),
        )
        create_check(
            provider,
            checked_at=now - timedelta(hours=1),
        )

        statistics = service.get_health_statistics(
            since=now - timedelta(hours=2),
            until=now,
        )

        assert statistics["total_checks"] == 1

    def test_provider_summary_can_filter_environment(self, provider, service):
        create_check(
            provider,
            environment=PaymentProviderHealthCheck.Environment.TEST,
        )
        live = create_check(
            provider,
            environment=PaymentProviderHealthCheck.Environment.LIVE,
            checked_at=timezone.now() + timedelta(seconds=1),
        )

        summary = service.get_provider_health_summary(
            provider.pk,
            environment=PaymentProviderHealthCheck.Environment.LIVE,
        )

        assert summary["latest_check"].pk == live.pk
        assert summary["statistics"]["total_checks"] == 1

    def test_provider_summary_can_filter_check_type(self, provider, service):
        create_check(
            provider,
            check_type=PaymentProviderHealthCheck.CheckType.API,
        )
        connectivity = create_check(
            provider,
            check_type=PaymentProviderHealthCheck.CheckType.CONNECTIVITY,
            checked_at=timezone.now() + timedelta(seconds=1),
        )

        summary = service.get_provider_health_summary(
            provider.pk,
            check_type=PaymentProviderHealthCheck.CheckType.CONNECTIVITY,
        )

        assert summary["latest_check"].pk == connectivity.pk
        assert summary["statistics"]["total_checks"] == 1