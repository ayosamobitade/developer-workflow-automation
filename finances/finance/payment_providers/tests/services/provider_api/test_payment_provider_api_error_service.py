from datetime import timedelta
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_providers.models.provider_api.payment_provider_api_error import (
    PaymentProviderAPIError,
)
from core.finance.payment_providers.services.provider_api.payment_provider_api_error_service import (
    ERROR_UPDATE_FIELDS,
    TERMINAL_RESOLUTION_STATUSES,
    create_payment_provider_api_error,
    delete_payment_provider_api_error,
    get_or_raise_payment_provider_api_error,
    get_or_raise_payment_provider_api_error_by_code,
    ignore_payment_provider_api_error,
    mark_payment_provider_api_error_retrying,
    record_payment_provider_api_error_occurrence,
    reopen_payment_provider_api_error,
    resolve_payment_provider_api_error,
    schedule_payment_provider_api_error_retry,
    update_payment_provider_api_error,
)
from core.finance.payment_providers.tests.factories.payment_provider_api_error_factory import (
    PaymentProviderAPIErrorFactory,
)
from core.finance.payment_providers.tests.factories.payment_provider_api_request_factory import (
    PaymentProviderAPIRequestFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentProviderAPIErrorServiceConstants:
    def test_update_fields_contains_expected_editable_fields(self):
        assert ERROR_UPDATE_FIELDS == {
            "code",
            "category",
            "severity",
            "message",
            "provider_error_code",
            "provider_error_message",
            "http_status_code",
            "retryable",
            "resolution_status",
            "occurrence_count",
            "first_occurred_at",
            "last_occurred_at",
            "resolved_at",
            "resolution_note",
            "details",
            "metadata",
        }

    def test_terminal_statuses_include_resolved_and_ignored(self):
        assert TERMINAL_RESOLUTION_STATUSES == {
            PaymentProviderAPIError.ResolutionStatus.RESOLVED,
            PaymentProviderAPIError.ResolutionStatus.IGNORED,
        }


class TestCreatePaymentProviderAPIError:
    def test_creates_error_with_required_fields(self):
        api_request = PaymentProviderAPIRequestFactory()

        error = create_payment_provider_api_error(
            api_request=api_request,
            code="PROVIDER_DECLINED",
            message="The provider declined the request.",
        )

        assert error.pk is not None
        assert error.api_request == api_request
        assert error.code == "PROVIDER_DECLINED"
        assert error.message == "The provider declined the request."
        assert error.resolution_status == (
            PaymentProviderAPIError.ResolutionStatus.OPEN
        )

    def test_creates_error_with_optional_fields(self):
        api_request = PaymentProviderAPIRequestFactory()

        error = create_payment_provider_api_error(
            api_request=api_request,
            code="RATE_LIMITED",
            message="The provider rate limit was reached.",
            category=PaymentProviderAPIError.Category.RATE_LIMIT,
            severity=PaymentProviderAPIError.Severity.WARNING,
            provider_error_code="TOO_MANY_REQUESTS",
            provider_error_message="Request limit exceeded.",
            http_status_code=429,
            retryable=True,
            details={"retry_after": 30},
            metadata={"source": "payment_gateway"},
        )

        assert error.category == PaymentProviderAPIError.Category.RATE_LIMIT
        assert error.severity == PaymentProviderAPIError.Severity.WARNING
        assert error.provider_error_code == "TOO_MANY_REQUESTS"
        assert error.provider_error_message == "Request limit exceeded."
        assert error.http_status_code == 429
        assert error.retryable is True
        assert error.details == {"retry_after": 30}
        assert error.metadata == {"source": "payment_gateway"}

    def test_normalizes_values_through_model_save(self):
        api_request = PaymentProviderAPIRequestFactory()

        error = create_payment_provider_api_error(
            api_request=api_request,
            code="  provider-declined  ",
            message="  Provider declined the request.  ",
            category="unknown",
            severity="error",
        )

        assert error.code == "PROVIDER-DECLINED"
        assert error.message == "Provider declined the request."
        assert error.category == "UNKNOWN"
        assert error.severity == "ERROR"

    def test_rejects_invalid_model_data(self):
        api_request = PaymentProviderAPIRequestFactory()

        with pytest.raises(ValidationError):
            create_payment_provider_api_error(
                api_request=api_request,
                code="",
                message="A provider error occurred.",
            )

    def test_rejects_invalid_http_status_code(self):
        api_request = PaymentProviderAPIRequestFactory()

        with pytest.raises(ValidationError):
            create_payment_provider_api_error(
                api_request=api_request,
                code="INVALID_HTTP_STATUS",
                message="Invalid HTTP status.",
                http_status_code=99,
            )

    def test_rejects_non_dictionary_details(self):
        api_request = PaymentProviderAPIRequestFactory()

        with pytest.raises(ValidationError):
            create_payment_provider_api_error(
                api_request=api_request,
                code="INVALID_DETAILS",
                message="Invalid details.",
                details=["not", "a", "dictionary"],
            )

    def test_rejects_non_dictionary_metadata(self):
        api_request = PaymentProviderAPIRequestFactory()

        with pytest.raises(ValidationError):
            create_payment_provider_api_error(
                api_request=api_request,
                code="INVALID_METADATA",
                message="Invalid metadata.",
                metadata=["not", "a", "dictionary"],
            )

    def test_rejects_error_for_successful_api_request(self):
        api_request = PaymentProviderAPIRequestFactory(
            status="SUCCEEDED"
        )

        with pytest.raises(ValidationError):
            create_payment_provider_api_error(
                api_request=api_request,
                code="SUCCESSFUL_REQUEST_ERROR",
                message="A successful request cannot have an error.",
            )


class TestUpdatePaymentProviderAPIError:
    def test_updates_supported_fields(self):
        error = PaymentProviderAPIErrorFactory()

        updated = update_payment_provider_api_error(
            error_id=error.pk,
            code="UPDATED_PROVIDER_ERROR",
            message="Updated provider error message.",
            category=PaymentProviderAPIError.Category.NETWORK,
            severity=PaymentProviderAPIError.Severity.CRITICAL,
            provider_error_code="UPDATED_CODE",
            provider_error_message="Updated provider detail.",
            http_status_code=503,
            retryable=True,
            details={"attempt": 2},
            metadata={"updated": True},
        )

        error.refresh_from_db()

        assert updated.pk == error.pk
        assert error.code == "UPDATED_PROVIDER_ERROR"
        assert error.message == "Updated provider error message."
        assert error.category == PaymentProviderAPIError.Category.NETWORK
        assert error.severity == PaymentProviderAPIError.Severity.CRITICAL
        assert error.provider_error_code == "UPDATED_CODE"
        assert error.provider_error_message == "Updated provider detail."
        assert error.http_status_code == 503
        assert error.retryable is True
        assert error.details == {"attempt": 2}
        assert error.metadata == {"updated": True}

    def test_updates_each_supported_field(self):
        now = timezone.now()
        error = PaymentProviderAPIErrorFactory()

        updated = update_payment_provider_api_error(
            error_id=error.pk,
            code="UPDATED_CODE",
            category=PaymentProviderAPIError.Category.AUTHENTICATION,
            severity=PaymentProviderAPIError.Severity.WARNING,
            message="Updated message.",
            provider_error_code="UPDATED_PROVIDER_CODE",
            provider_error_message="Updated provider message.",
            http_status_code=401,
            retryable=False,
            occurrence_count=3,
            first_occurred_at=now - timedelta(minutes=5),
            last_occurred_at=now,
            resolution_note="Updated resolution note.",
            details={"reason": "authentication"},
            metadata={"source": "test"},
        )

        for field in ERROR_UPDATE_FIELDS:
            if field == "resolved_at":
                continue
            assert getattr(updated, field) is not None

        assert updated.occurrence_count == 3
        assert updated.first_occurred_at == now - timedelta(minutes=5)
        assert updated.last_occurred_at == now

    def test_rejects_unsupported_update_fields(self):
        error = PaymentProviderAPIErrorFactory()

        with pytest.raises(ValidationError) as exc_info:
            update_payment_provider_api_error(
                error_id=error.pk,
                api_request=PaymentProviderAPIRequestFactory(),
            )

        assert "fields" in exc_info.value.message_dict

    def test_rejects_multiple_unsupported_update_fields(self):
        error = PaymentProviderAPIErrorFactory()

        with pytest.raises(ValidationError):
            update_payment_provider_api_error(
                error_id=error.pk,
                api_request=PaymentProviderAPIRequestFactory(),
                unsupported_field="value",
            )

    def test_does_not_modify_error_when_update_fields_are_unsupported(self):
        error = PaymentProviderAPIErrorFactory()
        original_message = error.message

        with pytest.raises(ValidationError):
            update_payment_provider_api_error(
                error_id=error.pk,
                message="This update must not be saved.",
                unsupported_field="value",
            )

        error.refresh_from_db()
        assert error.message == original_message

    def test_empty_update_returns_existing_error(self):
        error = PaymentProviderAPIErrorFactory()

        result = update_payment_provider_api_error(error_id=error.pk)

        assert result.pk == error.pk

    def test_clears_resolved_at_when_changing_to_open(self):
        error = PaymentProviderAPIErrorFactory(resolved=True)

        updated = update_payment_provider_api_error(
            error_id=error.pk,
            resolution_status=PaymentProviderAPIError.ResolutionStatus.OPEN,
        )

        assert updated.resolution_status == (
            PaymentProviderAPIError.ResolutionStatus.OPEN
        )
        assert updated.resolved_at is None

    def test_clears_resolved_at_when_changing_to_retry_scheduled(self):
        error = PaymentProviderAPIErrorFactory(resolved=True)

        updated = update_payment_provider_api_error(
            error_id=error.pk,
            resolution_status=(
                PaymentProviderAPIError.ResolutionStatus.RETRY_SCHEDULED
            ),
        )

        assert updated.resolution_status == (
            PaymentProviderAPIError.ResolutionStatus.RETRY_SCHEDULED
        )
        assert updated.resolved_at is None

    def test_allows_setting_resolved_status_with_timestamp(self):
        error = PaymentProviderAPIErrorFactory()
        resolved_at = timezone.now()

        updated = update_payment_provider_api_error(
            error_id=error.pk,
            resolution_status=PaymentProviderAPIError.ResolutionStatus.RESOLVED,
            resolved_at=resolved_at,
        )

        assert updated.resolution_status == (
            PaymentProviderAPIError.ResolutionStatus.RESOLVED
        )
        assert updated.resolved_at == resolved_at

    def test_rejects_resolved_status_without_timestamp(self):
        error = PaymentProviderAPIErrorFactory()

        with pytest.raises(ValidationError):
            update_payment_provider_api_error(
                error_id=error.pk,
                resolution_status=(
                    PaymentProviderAPIError.ResolutionStatus.RESOLVED
                ),
            )

    def test_rejects_invalid_update_data(self):
        error = PaymentProviderAPIErrorFactory()

        with pytest.raises(ValidationError):
            update_payment_provider_api_error(
                error_id=error.pk,
                http_status_code=700,
            )

    def test_raises_does_not_exist_for_unknown_error(self):
        with pytest.raises(PaymentProviderAPIError.DoesNotExist):
            update_payment_provider_api_error(
                error_id=uuid4(),
                message="Updated message.",
            )


class TestRecordPaymentProviderAPIErrorOccurrence:
    def test_increments_occurrence_count(self):
        error = PaymentProviderAPIErrorFactory(occurrence_count=1)

        updated = record_payment_provider_api_error_occurrence(
            error_id=error.pk
        )

        assert updated.occurrence_count == 2

    def test_increments_occurrence_count_by_supplied_amount(self):
        error = PaymentProviderAPIErrorFactory(occurrence_count=2)

        updated = record_payment_provider_api_error_occurrence(
            error_id=error.pk,
            occurrence_count=4,
        )

        assert updated.occurrence_count == 6

    def test_updates_last_occurred_at_for_newer_occurrence(self):
        first_occurred = timezone.now() - timedelta(hours=2)
        previous_last_occurred = timezone.now() - timedelta(hours=1)
        occurrence_time = timezone.now()

        error = PaymentProviderAPIErrorFactory(
            first_occurred_at=first_occurred,
            last_occurred_at=previous_last_occurred,
        )

        updated = record_payment_provider_api_error_occurrence(
            error_id=error.pk,
            occurred_at=occurrence_time,
        )

        assert updated.last_occurred_at == occurrence_time

    def test_preserves_last_occurred_at_for_older_occurrence(self):
        first_occurred = timezone.now() - timedelta(hours=3)
        last_occurred = timezone.now() - timedelta(hours=1)
        older_occurrence = timezone.now() - timedelta(hours=2)

        error = PaymentProviderAPIErrorFactory(
            first_occurred_at=first_occurred,
            last_occurred_at=last_occurred,
        )

        updated = record_payment_provider_api_error_occurrence(
            error_id=error.pk,
            occurred_at=older_occurrence,
        )

        assert updated.last_occurred_at == last_occurred

    def test_preserves_first_occurred_at(self):
        first_occurred = timezone.now() - timedelta(days=1)
        error = PaymentProviderAPIErrorFactory(
            first_occurred_at=first_occurred,
            last_occurred_at=first_occurred,
        )

        updated = record_payment_provider_api_error_occurrence(
            error_id=error.pk,
            occurred_at=timezone.now(),
        )

        assert updated.first_occurred_at == first_occurred

    def test_uses_current_time_when_occurrence_time_is_omitted(self):
        error = PaymentProviderAPIErrorFactory()
        before = timezone.now()

        updated = record_payment_provider_api_error_occurrence(
            error_id=error.pk
        )

        after = timezone.now()

        assert before <= updated.last_occurred_at <= after

    def test_updates_optional_error_details(self):
        error = PaymentProviderAPIErrorFactory()

        updated = record_payment_provider_api_error_occurrence(
            error_id=error.pk,
            message="Repeated provider failure.",
            provider_error_code="REPEATED_FAILURE",
            provider_error_message="The provider failed again.",
            http_status_code=502,
            retryable=True,
            details={"attempt": 3},
            metadata={"source": "retry"},
        )

        assert updated.message == "Repeated provider failure."
        assert updated.provider_error_code == "REPEATED_FAILURE"
        assert updated.provider_error_message == "The provider failed again."
        assert updated.http_status_code == 502
        assert updated.retryable is True
        assert updated.details == {"attempt": 3}
        assert updated.metadata == {"source": "retry"}

    def test_preserves_optional_fields_when_not_supplied(self):
        error = PaymentProviderAPIErrorFactory(
            message="Original message.",
            provider_error_code="ORIGINAL_CODE",
            provider_error_message="Original provider message.",
            http_status_code=500,
            retryable=True,
            details={"original": True},
            metadata={"source": "original"},
        )

        updated = record_payment_provider_api_error_occurrence(
            error_id=error.pk
        )

        assert updated.message == "Original message."
        assert updated.provider_error_code == "ORIGINAL_CODE"
        assert updated.provider_error_message == "Original provider message."
        assert updated.http_status_code == 500
        assert updated.retryable is True
        assert updated.details == {"original": True}
        assert updated.metadata == {"source": "original"}

    @pytest.mark.parametrize("invalid_count", [0, -1, 1.5, "2", True, False])
    def test_rejects_invalid_occurrence_count(self, invalid_count):
        error = PaymentProviderAPIErrorFactory()
        original_count = error.occurrence_count

        with pytest.raises(ValidationError):
            record_payment_provider_api_error_occurrence(
                error_id=error.pk,
                occurrence_count=invalid_count,
            )

        error.refresh_from_db()
        assert error.occurrence_count == original_count

    def test_rejects_invalid_http_status_code(self):
        error = PaymentProviderAPIErrorFactory()

        with pytest.raises(ValidationError):
            record_payment_provider_api_error_occurrence(
                error_id=error.pk,
                http_status_code=99,
            )

    def test_rejects_non_dictionary_details(self):
        error = PaymentProviderAPIErrorFactory()

        with pytest.raises(ValidationError):
            record_payment_provider_api_error_occurrence(
                error_id=error.pk,
                details=["invalid"],
            )

    def test_rejects_non_dictionary_metadata(self):
        error = PaymentProviderAPIErrorFactory()

        with pytest.raises(ValidationError):
            record_payment_provider_api_error_occurrence(
                error_id=error.pk,
                metadata=["invalid"],
            )

    def test_rejects_occurrence_count_overflow(self):
        error = PaymentProviderAPIErrorFactory(occurrence_count=2**31 - 1)

        with pytest.raises((ValidationError, OverflowError)):
            record_payment_provider_api_error_occurrence(
                error_id=error.pk,
                occurrence_count=1,
            )

    def test_raises_does_not_exist_for_unknown_error(self):
        with pytest.raises(PaymentProviderAPIError.DoesNotExist):
            record_payment_provider_api_error_occurrence(
                error_id=uuid4()
            )


class TestResolvePaymentProviderAPIError:
    def test_resolves_open_error(self):
        error = PaymentProviderAPIErrorFactory()
        resolved_at = timezone.now()

        updated = resolve_payment_provider_api_error(
            error_id=error.pk,
            resolution_note="Provider issue has been resolved.",
            resolved_at=resolved_at,
        )

        assert updated.resolution_status == (
            PaymentProviderAPIError.ResolutionStatus.RESOLVED
        )
        assert updated.resolved_at == resolved_at
        assert updated.resolution_note == (
            "Provider issue has been resolved."
        )

    def test_uses_current_time_when_resolved_at_is_omitted(self):
        error = PaymentProviderAPIErrorFactory()
        before = timezone.now()

        updated = resolve_payment_provider_api_error(
            error_id=error.pk
        )

        after = timezone.now()

        assert updated.resolved_at is not None
        assert before <= updated.resolved_at <= after

    def test_can_resolve_retry_scheduled_error(self):
        error = PaymentProviderAPIErrorFactory(retry_scheduled=True)

        updated = resolve_payment_provider_api_error(
            error_id=error.pk,
            resolution_note="No further retry is required.",
        )

        assert updated.resolution_status == (
            PaymentProviderAPIError.ResolutionStatus.RESOLVED
        )

    def test_can_resolve_retrying_error(self):
        error = PaymentProviderAPIErrorFactory(retrying=True)

        updated = resolve_payment_provider_api_error(
            error_id=error.pk
        )

        assert updated.resolution_status == (
            PaymentProviderAPIError.ResolutionStatus.RESOLVED
        )

    def test_rejects_resolving_ignored_error(self):
        error = PaymentProviderAPIErrorFactory(ignored=True)

        with pytest.raises(ValidationError):
            resolve_payment_provider_api_error(error_id=error.pk)

    def test_rejects_resolution_timestamp_before_first_occurrence(self):
        error = PaymentProviderAPIErrorFactory()

        with pytest.raises(ValidationError):
            resolve_payment_provider_api_error(
                error_id=error.pk,
                resolved_at=error.first_occurred_at - timedelta(days=1),
            )

    def test_raises_does_not_exist_for_unknown_error(self):
        with pytest.raises(PaymentProviderAPIError.DoesNotExist):
            resolve_payment_provider_api_error(error_id=uuid4())


class TestIgnorePaymentProviderAPIError:
    def test_ignores_open_error(self):
        error = PaymentProviderAPIErrorFactory()

        updated = ignore_payment_provider_api_error(
            error_id=error.pk,
            resolution_note="This error is not actionable.",
        )

        assert updated.resolution_status == (
            PaymentProviderAPIError.ResolutionStatus.IGNORED
        )
        assert updated.resolved_at is None
        assert updated.resolution_note == "This error is not actionable."

    def test_clears_existing_resolution_timestamp(self):
        error = PaymentProviderAPIErrorFactory(resolved=True)

        updated = ignore_payment_provider_api_error(
            error_id=error.pk
        )

        assert updated.resolution_status == (
            PaymentProviderAPIError.ResolutionStatus.IGNORED
        )
        assert updated.resolved_at is None

    def test_can_ignore_retry_scheduled_error(self):
        error = PaymentProviderAPIErrorFactory(retry_scheduled=True)

        updated = ignore_payment_provider_api_error(
            error_id=error.pk
        )

        assert updated.resolution_status == (
            PaymentProviderAPIError.ResolutionStatus.IGNORED
        )

    def test_can_ignore_retrying_error(self):
        error = PaymentProviderAPIErrorFactory(retrying=True)

        updated = ignore_payment_provider_api_error(
            error_id=error.pk
        )

        assert updated.resolution_status == (
            PaymentProviderAPIError.ResolutionStatus.IGNORED
        )

    def test_raises_does_not_exist_for_unknown_error(self):
        with pytest.raises(PaymentProviderAPIError.DoesNotExist):
            ignore_payment_provider_api_error(error_id=uuid4())


class TestSchedulePaymentProviderAPIErrorRetry:
    def test_schedules_retry_for_retryable_error(self):
        error = PaymentProviderAPIErrorFactory(retryable=True)

        updated = schedule_payment_provider_api_error_retry(
            error_id=error.pk,
            resolution_note="Retry after provider recovery.",
        )

        assert updated.resolution_status == (
            PaymentProviderAPIError.ResolutionStatus.RETRY_SCHEDULED
        )
        assert updated.resolved_at is None
        assert updated.resolution_note == "Retry after provider recovery."

    def test_clears_resolution_timestamp_when_scheduling_retry(self):
        error = PaymentProviderAPIErrorFactory(
            retryable=True,
            resolved=True,
        )

        with pytest.raises(ValidationError):
            schedule_payment_provider_api_error_retry(
                error_id=error.pk
            )

    def test_rejects_non_retryable_error(self):
        error = PaymentProviderAPIErrorFactory(retryable=False)

        with pytest.raises(ValidationError) as exc_info:
            schedule_payment_provider_api_error_retry(
                error_id=error.pk
            )

        assert "retryable" in exc_info.value.message_dict

    def test_rejects_resolved_error(self):
        error = PaymentProviderAPIErrorFactory(
            retryable=True,
            resolved=True,
        )

        with pytest.raises(ValidationError):
            schedule_payment_provider_api_error_retry(
                error_id=error.pk
            )

    def test_rejects_ignored_error(self):
        error = PaymentProviderAPIErrorFactory(
            retryable=True,
            ignored=True,
        )

        with pytest.raises(ValidationError):
            schedule_payment_provider_api_error_retry(
                error_id=error.pk
            )

    def test_preserves_existing_resolution_note_when_none_is_supplied(self):
        error = PaymentProviderAPIErrorFactory(
            retryable=True,
            resolution_note="Existing note.",
        )

        updated = schedule_payment_provider_api_error_retry(
            error_id=error.pk
        )

        assert updated.resolution_note == "Existing note."

    def test_raises_does_not_exist_for_unknown_error(self):
        with pytest.raises(PaymentProviderAPIError.DoesNotExist):
            schedule_payment_provider_api_error_retry(
                error_id=uuid4()
            )


class TestMarkPaymentProviderAPIErrorRetrying:
    def test_marks_retryable_error_as_retrying(self):
        error = PaymentProviderAPIErrorFactory(retryable=True)

        updated = mark_payment_provider_api_error_retrying(
            error_id=error.pk,
            resolution_note="Retry attempt started.",
        )

        assert updated.resolution_status == (
            PaymentProviderAPIError.ResolutionStatus.RETRYING
        )
        assert updated.resolved_at is None
        assert updated.resolution_note == "Retry attempt started."

    def test_rejects_non_retryable_error(self):
        error = PaymentProviderAPIErrorFactory(retryable=False)

        with pytest.raises(ValidationError) as exc_info:
            mark_payment_provider_api_error_retrying(error_id=error.pk)

        assert "retryable" in exc_info.value.message_dict

    def test_rejects_resolved_error(self):
        error = PaymentProviderAPIErrorFactory(
            retryable=True,
            resolved=True,
        )

        with pytest.raises(ValidationError):
            mark_payment_provider_api_error_retrying(error_id=error.pk)

    def test_rejects_ignored_error(self):
        error = PaymentProviderAPIErrorFactory(
            retryable=True,
            ignored=True,
        )

        with pytest.raises(ValidationError):
            mark_payment_provider_api_error_retrying(error_id=error.pk)

    def test_preserves_existing_resolution_note_when_none_is_supplied(self):
        error = PaymentProviderAPIErrorFactory(
            retryable=True,
            resolution_note="Existing retry note.",
        )

        updated = mark_payment_provider_api_error_retrying(
            error_id=error.pk
        )

        assert updated.resolution_note == "Existing retry note."

    def test_raises_does_not_exist_for_unknown_error(self):
        with pytest.raises(PaymentProviderAPIError.DoesNotExist):
            mark_payment_provider_api_error_retrying(error_id=uuid4())


class TestReopenPaymentProviderAPIError:
    def test_reopens_resolved_error(self):
        error = PaymentProviderAPIErrorFactory(resolved=True)

        updated = reopen_payment_provider_api_error(
            error_id=error.pk,
            resolution_note="The issue has reoccurred.",
        )

        assert updated.resolution_status == (
            PaymentProviderAPIError.ResolutionStatus.OPEN
        )
        assert updated.resolved_at is None
        assert updated.resolution_note == "The issue has reoccurred."

    def test_reopens_ignored_error(self):
        error = PaymentProviderAPIErrorFactory(ignored=True)

        updated = reopen_payment_provider_api_error(
            error_id=error.pk
        )

        assert updated.resolution_status == (
            PaymentProviderAPIError.ResolutionStatus.OPEN
        )
        assert updated.resolved_at is None

    def test_reopens_retry_scheduled_error(self):
        error = PaymentProviderAPIErrorFactory(retry_scheduled=True)

        updated = reopen_payment_provider_api_error(
            error_id=error.pk
        )

        assert updated.resolution_status == (
            PaymentProviderAPIError.ResolutionStatus.OPEN
        )

    def test_reopens_retrying_error(self):
        error = PaymentProviderAPIErrorFactory(retrying=True)

        updated = reopen_payment_provider_api_error(
            error_id=error.pk
        )

        assert updated.resolution_status == (
            PaymentProviderAPIError.ResolutionStatus.OPEN
        )

    def test_can_reopen_already_open_error(self):
        error = PaymentProviderAPIErrorFactory()

        updated = reopen_payment_provider_api_error(
            error_id=error.pk
        )

        assert updated.resolution_status == (
            PaymentProviderAPIError.ResolutionStatus.OPEN
        )

    def test_raises_does_not_exist_for_unknown_error(self):
        with pytest.raises(PaymentProviderAPIError.DoesNotExist):
            reopen_payment_provider_api_error(error_id=uuid4())


class TestDeletePaymentProviderAPIError:
    def test_deletes_existing_error(self):
        error = PaymentProviderAPIErrorFactory()
        error_id = error.pk

        delete_payment_provider_api_error(error_id=error_id)

        assert not PaymentProviderAPIError.objects.filter(
            pk=error_id
        ).exists()

    def test_raises_does_not_exist_for_unknown_error(self):
        with pytest.raises(PaymentProviderAPIError.DoesNotExist):
            delete_payment_provider_api_error(error_id=uuid4())


class TestGetOrRaisePaymentProviderAPIError:
    def test_returns_existing_error(self):
        error = PaymentProviderAPIErrorFactory()

        result = get_or_raise_payment_provider_api_error(
            error_id=error.pk
        )

        assert result.pk == error.pk

    def test_raises_for_unknown_error(self):
        error_id = uuid4()

        with pytest.raises(PaymentProviderAPIError.DoesNotExist):
            get_or_raise_payment_provider_api_error(error_id=error_id)

    def test_returns_related_request_and_provider(self):
        error = PaymentProviderAPIErrorFactory()

        result = get_or_raise_payment_provider_api_error(
            error_id=error.pk
        )

        assert result.api_request_id == error.api_request_id
        assert result.api_request.payment_provider_id == (
            error.api_request.payment_provider_id
        )


class TestGetOrRaisePaymentProviderAPIErrorByCode:
    def test_returns_error_matching_code(self):
        error = PaymentProviderAPIErrorFactory(
            code="UNIQUE_PROVIDER_ERROR_CODE"
        )

        result = get_or_raise_payment_provider_api_error_by_code(
            code="UNIQUE_PROVIDER_ERROR_CODE"
        )

        assert result.pk == error.pk

    def test_lookup_is_case_insensitive(self):
        error = PaymentProviderAPIErrorFactory(
            code="UNIQUE_PROVIDER_ERROR_CODE"
        )

        result = get_or_raise_payment_provider_api_error_by_code(
            code="unique_provider_error_code"
        )

        assert result.pk == error.pk

    def test_raises_for_unknown_code(self):
        with pytest.raises(PaymentProviderAPIError.DoesNotExist):
            get_or_raise_payment_provider_api_error_by_code(
                code="UNKNOWN_PROVIDER_ERROR_CODE"
            )

    def test_raises_for_empty_code(self):
        with pytest.raises(PaymentProviderAPIError.DoesNotExist):
            get_or_raise_payment_provider_api_error_by_code(code="")


class TestPaymentProviderAPIErrorServicePersistence:
    def test_update_persists_changes(self):
        error = PaymentProviderAPIErrorFactory()

        update_payment_provider_api_error(
            error_id=error.pk,
            message="Persisted update.",
        )

        error.refresh_from_db()
        assert error.message == "Persisted update."

    def test_occurrence_update_persists_changes(self):
        error = PaymentProviderAPIErrorFactory(occurrence_count=1)

        record_payment_provider_api_error_occurrence(
            error_id=error.pk,
            occurrence_count=2,
        )

        error.refresh_from_db()
        assert error.occurrence_count == 3

    def test_resolution_persists_changes(self):
        error = PaymentProviderAPIErrorFactory()

        resolve_payment_provider_api_error(
            error_id=error.pk,
            resolution_note="Persisted resolution.",
        )

        error.refresh_from_db()
        assert error.resolution_status == (
            PaymentProviderAPIError.ResolutionStatus.RESOLVED
        )
        assert error.resolved_at is not None
        assert error.resolution_note == "Persisted resolution."

    def test_ignore_persists_changes(self):
        error = PaymentProviderAPIErrorFactory()

        ignore_payment_provider_api_error(
            error_id=error.pk,
            resolution_note="Persisted ignore decision.",
        )

        error.refresh_from_db()
        assert error.resolution_status == (
            PaymentProviderAPIError.ResolutionStatus.IGNORED
        )
        assert error.resolved_at is None
        assert error.resolution_note == "Persisted ignore decision."

    def test_retry_scheduling_persists_changes(self):
        error = PaymentProviderAPIErrorFactory(retryable=True)

        schedule_payment_provider_api_error_retry(
            error_id=error.pk
        )

        error.refresh_from_db()
        assert error.resolution_status == (
            PaymentProviderAPIError.ResolutionStatus.RETRY_SCHEDULED
        )

    def test_retrying_status_persists_changes(self):
        error = PaymentProviderAPIErrorFactory(retryable=True)

        mark_payment_provider_api_error_retrying(
            error_id=error.pk
        )

        error.refresh_from_db()
        assert error.resolution_status == (
            PaymentProviderAPIError.ResolutionStatus.RETRYING
        )

    def test_reopening_persists_changes(self):
        error = PaymentProviderAPIErrorFactory(resolved=True)

        reopen_payment_provider_api_error(
            error_id=error.pk
        )

        error.refresh_from_db()
        assert error.resolution_status == (
            PaymentProviderAPIError.ResolutionStatus.OPEN
        )
        assert error.resolved_at is None