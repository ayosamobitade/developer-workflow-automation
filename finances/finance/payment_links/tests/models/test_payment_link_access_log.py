import uuid
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.finance.payment_links.models.access.payment_link_access_log import (
    PaymentLinkAccessLog,
)
from core.finance.payment_links.tests.factories.payment_link_access_log_factory import (
    PaymentLinkAccessLogFactory,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentLinkAccessLogCreation:
    def test_factory_creates_valid_access_log(self):
        access_log = PaymentLinkAccessLogFactory()

        assert access_log.pk is not None
        assert access_log.payment_link_id is not None
        assert access_log.organization_id == access_log.payment_link.organization_id
        assert access_log.context_id == access_log.payment_link.context_id
        assert access_log.access_type == PaymentLinkAccessLog.AccessType.VIEW
        assert access_log.access_method == PaymentLinkAccessLog.AccessMethod.PUBLIC
        assert access_log.result == PaymentLinkAccessLog.Result.ALLOWED
        assert access_log.is_authenticated is False
        assert access_log.metadata

    def test_factory_persists_access_log(self):
        access_log = PaymentLinkAccessLogFactory()

        assert PaymentLinkAccessLog.objects.filter(pk=access_log.pk).exists()

    def test_uuid_primary_key_is_generated(self):
        access_log = PaymentLinkAccessLogFactory()

        assert isinstance(access_log.pk, uuid.UUID)

    def test_default_values_are_applied(self):
        access_log = PaymentLinkAccessLogFactory(
            visitor_id="",
            session_key="",
            actor_id=None,
            request_id=None,
            ip_address=None,
            user_agent="",
            referrer_url="",
            request_path="",
            http_method="",
            http_status_code=None,
            country_code="",
            failure_reason="",
            duration_ms=None,
            metadata={},
        )

        assert access_log.visitor_id == ""
        assert access_log.session_key == ""
        assert access_log.actor_id is None
        assert access_log.request_id is None
        assert access_log.metadata == {}
        assert access_log.duration_ms is None

    def test_accessed_at_defaults_to_current_time(self):
        before = timezone.now()
        access_log = PaymentLinkAccessLogFactory()
        after = timezone.now()

        assert before <= access_log.accessed_at <= after

    def test_created_at_is_populated_on_save(self):
        access_log = PaymentLinkAccessLogFactory()

        assert access_log.created_at is not None

    def test_payment_link_reverse_relationship(self):
        access_log = PaymentLinkAccessLogFactory()

        assert access_log in access_log.payment_link.access_logs.all()

    def test_string_representation_contains_access_details(self):
        access_log = PaymentLinkAccessLogFactory()

        value = str(access_log)

        assert str(access_log.payment_link_id) in value
        assert access_log.access_type in value
        assert access_log.result in value


class TestPaymentLinkAccessLogChoices:
    @pytest.mark.parametrize(
        "access_type",
        PaymentLinkAccessLog.AccessType.values,
    )
    def test_supported_access_types_are_valid(self, access_type):
        access_log = PaymentLinkAccessLogFactory(
            access_type=access_type,
        )

        access_log.full_clean()

        assert access_log.access_type == access_type

    @pytest.mark.parametrize(
        "access_method",
        PaymentLinkAccessLog.AccessMethod.values,
    )
    def test_supported_access_methods_are_valid(self, access_method):
        is_authenticated = (
            access_method == PaymentLinkAccessLog.AccessMethod.AUTHENTICATED
        )
        access_log = PaymentLinkAccessLogFactory(
            access_method=access_method,
            is_authenticated=is_authenticated,
        )

        access_log.full_clean()

        assert access_log.access_method == access_method

    @pytest.mark.parametrize(
        "result",
        PaymentLinkAccessLog.Result.values,
    )
    def test_supported_results_are_valid(self, result):
        failure_reason = (
            ""
            if result == PaymentLinkAccessLog.Result.ALLOWED
            else "Access was not permitted."
        )
        access_log = PaymentLinkAccessLogFactory(
            result=result,
            failure_reason=failure_reason,
        )

        access_log.full_clean()

        assert access_log.result == result

    def test_invalid_access_type_is_rejected(self):
        access_log = PaymentLinkAccessLogFactory.build(
            access_type="unsupported",
        )

        with pytest.raises(ValidationError) as exc_info:
            access_log.full_clean()

        assert "access_type" in exc_info.value.message_dict

    def test_invalid_access_method_is_rejected(self):
        access_log = PaymentLinkAccessLogFactory.build(
            access_method="unsupported",
        )

        with pytest.raises(ValidationError) as exc_info:
            access_log.full_clean()

        assert "access_method" in exc_info.value.message_dict

    def test_invalid_result_is_rejected(self):
        access_log = PaymentLinkAccessLogFactory.build(
            result="unsupported",
        )

        with pytest.raises(ValidationError) as exc_info:
            access_log.full_clean()

        assert "result" in exc_info.value.message_dict


class TestPaymentLinkAccessLogOwnership:
    def test_organization_must_match_payment_link(self):
        access_log = PaymentLinkAccessLogFactory.build(
            organization_id=uuid.uuid4(),
        )

        with pytest.raises(ValidationError) as exc_info:
            access_log.full_clean()

        assert "organization_id" in exc_info.value.message_dict

    def test_context_must_match_payment_link(self):
        payment_link = PaymentLinkFactory(context_id=uuid.uuid4())
        access_log = PaymentLinkAccessLogFactory.build(
            payment_link=payment_link,
            organization_id=payment_link.organization_id,
            context_id=uuid.uuid4(),
        )

        with pytest.raises(ValidationError) as exc_info:
            access_log.full_clean()

        assert "context_id" in exc_info.value.message_dict

    def test_matching_organization_and_context_are_valid(self):
        payment_link = PaymentLinkFactory(context_id=uuid.uuid4())
        access_log = PaymentLinkAccessLogFactory.build(
            payment_link=payment_link,
            organization_id=payment_link.organization_id,
            context_id=payment_link.context_id,
        )

        access_log.full_clean()

    def test_null_context_is_valid(self):
        payment_link = PaymentLinkFactory(context_id=None)
        access_log = PaymentLinkAccessLogFactory.build(
            payment_link=payment_link,
            organization_id=payment_link.organization_id,
            context_id=None,
        )

        access_log.full_clean()

        assert access_log.context_id is None

    def test_actor_id_is_optional(self):
        access_log = PaymentLinkAccessLogFactory(actor_id=None)

        assert access_log.actor_id is None

    def test_actor_id_can_be_set(self):
        actor_id = uuid.uuid4()
        access_log = PaymentLinkAccessLogFactory(actor_id=actor_id)

        assert access_log.actor_id == actor_id


class TestPaymentLinkAccessLogAuthentication:
    def test_public_unauthenticated_access_is_valid(self):
        access_log = PaymentLinkAccessLogFactory(
            access_method=PaymentLinkAccessLog.AccessMethod.PUBLIC,
            is_authenticated=False,
        )

        access_log.full_clean()

    def test_authenticated_access_requires_authenticated_flag(self):
        access_log = PaymentLinkAccessLogFactory.build(
            access_method=PaymentLinkAccessLog.AccessMethod.AUTHENTICATED,
            is_authenticated=False,
        )

        with pytest.raises(ValidationError) as exc_info:
            access_log.full_clean()

        assert "is_authenticated" in exc_info.value.message_dict

    def test_authenticated_flag_cannot_use_public_method(self):
        access_log = PaymentLinkAccessLogFactory.build(
            access_method=PaymentLinkAccessLog.AccessMethod.PUBLIC,
            is_authenticated=True,
        )

        with pytest.raises(ValidationError) as exc_info:
            access_log.full_clean()

        assert "access_method" in exc_info.value.message_dict

    def test_authenticated_method_with_authenticated_flag_is_valid(self):
        access_log = PaymentLinkAccessLogFactory(
            access_method=PaymentLinkAccessLog.AccessMethod.AUTHENTICATED,
            is_authenticated=True,
            actor_id=uuid.uuid4(),
        )

        access_log.full_clean()

    def test_authenticated_api_access_is_valid(self):
        access_log = PaymentLinkAccessLogFactory(
            access_method=PaymentLinkAccessLog.AccessMethod.API,
            is_authenticated=True,
        )

        access_log.full_clean()

    def test_authenticated_embedded_access_is_valid(self):
        access_log = PaymentLinkAccessLogFactory(
            access_method=PaymentLinkAccessLog.AccessMethod.EMBEDDED,
            is_authenticated=True,
        )

        access_log.full_clean()


class TestPaymentLinkAccessLogCountryCode:
    @pytest.mark.parametrize(
        ("country_code", "expected"),
        [
            ("NG", "NG"),
            ("us", "US"),
            ("Gb", "GB"),
            ("  ca  ", "CA"),
        ],
    )
    def test_country_code_is_normalized(self, country_code, expected):
        access_log = PaymentLinkAccessLogFactory.build(
            country_code=country_code,
        )

        access_log.full_clean()

        assert access_log.country_code == expected

    @pytest.mark.parametrize(
        "country_code",
        [
            "N",
            "NGA",
            "123",
            "1G",
            "N1",
            "U!",
            " ",
        ],
    )
    def test_invalid_country_code_is_rejected(self, country_code):
        access_log = PaymentLinkAccessLogFactory.build(
            country_code=country_code,
        )

        with pytest.raises(ValidationError) as exc_info:
            access_log.full_clean()

        assert "country_code" in exc_info.value.message_dict

    def test_blank_country_code_is_valid(self):
        access_log = PaymentLinkAccessLogFactory.build(
            country_code="",
        )

        access_log.full_clean()

        assert access_log.country_code == ""


class TestPaymentLinkAccessLogHttpRequest:
    @pytest.mark.parametrize(
        ("http_method", "expected"),
        [
            ("GET", "GET"),
            ("post", "POST"),
            ("Put", "PUT"),
            ("delete", "DELETE"),
            (" patch ", "PATCH"),
        ],
    )
    def test_http_method_is_normalized(self, http_method, expected):
        access_log = PaymentLinkAccessLogFactory.build(
            http_method=http_method,
        )

        access_log.full_clean()

        assert access_log.http_method == expected

    @pytest.mark.parametrize(
        "http_method",
        [
            "GET/POST",
            "123",
            "GET METHOD",
            "METHOD-1",
            "ABCDEFGHIJK",
        ],
    )
    def test_invalid_http_method_is_rejected(self, http_method):
        access_log = PaymentLinkAccessLogFactory.build(
            http_method=http_method,
        )

        with pytest.raises(ValidationError) as exc_info:
            access_log.full_clean()

        assert "http_method" in exc_info.value.message_dict

    def test_blank_http_method_is_valid(self):
        access_log = PaymentLinkAccessLogFactory.build(
            http_method="",
        )

        access_log.full_clean()

    @pytest.mark.parametrize(
        "status_code",
        [100, 200, 301, 400, 401, 403, 404, 429, 500, 599],
    )
    def test_valid_http_status_codes(self, status_code):
        access_log = PaymentLinkAccessLogFactory.build(
            http_status_code=status_code,
        )

        access_log.full_clean()

    @pytest.mark.parametrize(
        "status_code",
        [99, 600, 700],
    )
    def test_invalid_http_status_codes_are_rejected(self, status_code):
        access_log = PaymentLinkAccessLogFactory.build(
            http_status_code=status_code,
        )

        with pytest.raises(ValidationError):
            access_log.full_clean()

    def test_null_http_status_code_is_valid(self):
        access_log = PaymentLinkAccessLogFactory.build(
            http_status_code=None,
        )

        access_log.full_clean()


class TestPaymentLinkAccessLogResultValidation:
    def test_allowed_access_must_not_have_failure_reason(self):
        access_log = PaymentLinkAccessLogFactory.build(
            result=PaymentLinkAccessLog.Result.ALLOWED,
            failure_reason="Unexpected failure",
        )

        with pytest.raises(ValidationError) as exc_info:
            access_log.full_clean()

        assert "failure_reason" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "result",
        [
            PaymentLinkAccessLog.Result.DENIED,
            PaymentLinkAccessLog.Result.CHALLENGED,
            PaymentLinkAccessLog.Result.FAILED,
        ],
    )
    def test_unsuccessful_access_requires_failure_reason(self, result):
        access_log = PaymentLinkAccessLogFactory.build(
            result=result,
            failure_reason="",
        )

        with pytest.raises(ValidationError) as exc_info:
            access_log.full_clean()

        assert "failure_reason" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "result",
        [
            PaymentLinkAccessLog.Result.DENIED,
            PaymentLinkAccessLog.Result.CHALLENGED,
            PaymentLinkAccessLog.Result.FAILED,
        ],
    )
    def test_unsuccessful_access_with_failure_reason_is_valid(self, result):
        access_log = PaymentLinkAccessLogFactory.build(
            result=result,
            failure_reason="Access could not be completed.",
        )

        access_log.full_clean()

    def test_failure_reason_is_not_required_for_allowed_access(self):
        access_log = PaymentLinkAccessLogFactory.build(
            result=PaymentLinkAccessLog.Result.ALLOWED,
            failure_reason="",
        )

        access_log.full_clean()


class TestPaymentLinkAccessLogMetadataAndMetrics:
    def test_dictionary_metadata_is_valid(self):
        access_log = PaymentLinkAccessLogFactory.build(
            metadata={"source": "mobile", "version": 2},
        )

        access_log.full_clean()

    @pytest.mark.parametrize(
        "metadata",
        [
            [],
            (),
            "metadata",
            123,
            None,
        ],
    )
    def test_non_dictionary_metadata_is_rejected(self, metadata):
        access_log = PaymentLinkAccessLogFactory.build(
            metadata=metadata,
        )

        with pytest.raises(ValidationError) as exc_info:
            access_log.full_clean()

        assert "metadata" in exc_info.value.message_dict

    def test_empty_metadata_is_valid(self):
        access_log = PaymentLinkAccessLogFactory.build(
            metadata={},
        )

        access_log.full_clean()

    def test_null_duration_is_valid(self):
        access_log = PaymentLinkAccessLogFactory.build(
            duration_ms=None,
        )

        access_log.full_clean()

    def test_zero_duration_is_valid(self):
        access_log = PaymentLinkAccessLogFactory.build(
            duration_ms=0,
        )

        access_log.full_clean()

    def test_positive_duration_is_valid(self):
        access_log = PaymentLinkAccessLogFactory.build(
            duration_ms=125,
        )

        access_log.full_clean()

    def test_negative_duration_is_rejected(self):
        access_log = PaymentLinkAccessLogFactory.build(
            duration_ms=-1,
        )

        with pytest.raises(ValidationError):
            access_log.full_clean()


class TestPaymentLinkAccessLogProperties:
    @pytest.mark.parametrize(
        ("result", "expected"),
        [
            (PaymentLinkAccessLog.Result.ALLOWED, True),
            (PaymentLinkAccessLog.Result.DENIED, False),
            (PaymentLinkAccessLog.Result.CHALLENGED, False),
            (PaymentLinkAccessLog.Result.FAILED, False),
        ],
    )
    def test_is_allowed(self, result, expected):
        access_log = PaymentLinkAccessLogFactory.build(
            result=result,
            failure_reason=(
                "" if result == PaymentLinkAccessLog.Result.ALLOWED else "Denied"
            ),
        )

        assert access_log.is_allowed is expected

    def test_is_denied(self):
        access_log = PaymentLinkAccessLogFactory.build(denied=True)

        assert access_log.is_denied is True

    def test_is_challenged(self):
        access_log = PaymentLinkAccessLogFactory.build(challenged=True)

        assert access_log.is_challenged is True

    def test_is_failed(self):
        access_log = PaymentLinkAccessLogFactory.build(failed=True)

        assert access_log.is_failed is True

    def test_is_successful(self):
        access_log = PaymentLinkAccessLogFactory.build()

        assert access_log.is_successful is True

    @pytest.mark.parametrize(
        "result",
        [
            PaymentLinkAccessLog.Result.DENIED,
            PaymentLinkAccessLog.Result.CHALLENGED,
            PaymentLinkAccessLog.Result.FAILED,
        ],
    )
    def test_is_unsuccessful(self, result):
        access_log = PaymentLinkAccessLogFactory.build(
            result=result,
            failure_reason="Request was unsuccessful.",
        )

        assert access_log.is_unsuccessful is True

    def test_is_not_unsuccessful_for_allowed_result(self):
        access_log = PaymentLinkAccessLogFactory.build()

        assert access_log.is_unsuccessful is False

    def test_is_authenticated_access(self):
        access_log = PaymentLinkAccessLogFactory.build(authenticated=True)

        assert access_log.is_authenticated_access is True

    def test_is_public_access(self):
        access_log = PaymentLinkAccessLogFactory.build()

        assert access_log.is_public_access is True

    def test_is_not_public_access_for_authenticated_method(self):
        access_log = PaymentLinkAccessLogFactory.build(authenticated=True)

        assert access_log.is_public_access is False

    def test_has_actor(self):
        access_log = PaymentLinkAccessLogFactory.build(
            actor_id=uuid.uuid4(),
        )

        assert access_log.has_actor is True

    def test_has_no_actor(self):
        access_log = PaymentLinkAccessLogFactory.build(actor_id=None)

        assert access_log.has_actor is False

    def test_has_visitor_identifier(self):
        access_log = PaymentLinkAccessLogFactory.build(
            visitor_id="visitor-123",
        )

        assert access_log.has_visitor_identifier is True

    def test_has_no_visitor_identifier(self):
        access_log = PaymentLinkAccessLogFactory.build(
            visitor_id="",
        )

        assert access_log.has_visitor_identifier is False

    def test_has_request_identifier(self):
        access_log = PaymentLinkAccessLogFactory.build(
            request_id=uuid.uuid4(),
        )

        assert access_log.has_request_identifier is True

    def test_has_no_request_identifier(self):
        access_log = PaymentLinkAccessLogFactory.build(
            request_id=None,
        )

        assert access_log.has_request_identifier is False


class TestPaymentLinkAccessLogPersistence:
    def test_access_log_can_be_retrieved(self):
        access_log = PaymentLinkAccessLogFactory()

        retrieved = PaymentLinkAccessLog.objects.get(pk=access_log.pk)

        assert retrieved.payment_link_id == access_log.payment_link_id
        assert retrieved.organization_id == access_log.organization_id
        assert retrieved.result == access_log.result

    def test_accessed_at_can_be_set_explicitly(self):
        accessed_at = timezone.now() - timedelta(days=2)
        access_log = PaymentLinkAccessLogFactory(
            accessed_at=accessed_at,
        )

        assert access_log.accessed_at == accessed_at

    def test_multiple_logs_can_be_created_for_same_payment_link(self):
        payment_link = PaymentLinkFactory()
        first = PaymentLinkAccessLogFactory(payment_link=payment_link)
        second = PaymentLinkAccessLogFactory(payment_link=payment_link)

        assert first.pk != second.pk
        assert payment_link.access_logs.count() == 2

    def test_logs_are_ordered_by_accessed_at_descending(self):
        now = timezone.now()
        older = PaymentLinkAccessLogFactory(
            accessed_at=now - timedelta(hours=2),
        )
        newer = PaymentLinkAccessLogFactory(
            payment_link=older.payment_link,
            organization_id=older.organization_id,
            context_id=older.context_id,
            accessed_at=now - timedelta(hours=1),
        )

        logs = list(
            PaymentLinkAccessLog.objects.filter(
                payment_link=older.payment_link,
            )
        )

        assert logs[0].pk == newer.pk
        assert logs[1].pk == older.pk

    def test_access_log_can_be_deleted(self):
        access_log = PaymentLinkAccessLogFactory()
        access_log_id = access_log.pk

        access_log.delete()

        assert not PaymentLinkAccessLog.objects.filter(
            pk=access_log_id,
        ).exists()

    def test_deleting_payment_link_cascades_to_access_logs(self):
        access_log = PaymentLinkAccessLogFactory()
        access_log_id = access_log.pk
        payment_link = access_log.payment_link

        payment_link.delete()

        assert not PaymentLinkAccessLog.objects.filter(
            pk=access_log_id,
        ).exists()

    def test_created_at_is_not_changed_by_update(self):
        access_log = PaymentLinkAccessLogFactory()
        original_created_at = access_log.created_at

        access_log.result = PaymentLinkAccessLog.Result.DENIED
        access_log.failure_reason = "Access denied."
        access_log.save(update_fields=["result", "failure_reason"])
        access_log.refresh_from_db()

        assert access_log.created_at == original_created_at


class TestPaymentLinkAccessLogDatabaseConstraints:
    def test_negative_duration_is_rejected_by_database(self):
        access_log = PaymentLinkAccessLogFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkAccessLog.objects.filter(
                    pk=access_log.pk,
                ).update(duration_ms=-1)

    def test_http_status_below_minimum_is_rejected_by_database(self):
        access_log = PaymentLinkAccessLogFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkAccessLog.objects.filter(
                    pk=access_log.pk,
                ).update(http_status_code=99)

    def test_http_status_above_maximum_is_rejected_by_database(self):
        access_log = PaymentLinkAccessLogFactory()

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                PaymentLinkAccessLog.objects.filter(
                    pk=access_log.pk,
                ).update(http_status_code=600)

    def test_unsuccessful_result_without_failure_reason_is_allowed_by_database_check(self):
        access_log = PaymentLinkAccessLogFactory()

        updated = PaymentLinkAccessLog.objects.filter(
            pk=access_log.pk,
        ).update(
            result=PaymentLinkAccessLog.Result.DENIED,
            failure_reason="",
        )

        assert updated == 1

    def test_allowed_result_with_failure_reason_is_allowed_by_database_check(self):
        access_log = PaymentLinkAccessLogFactory()

        updated = PaymentLinkAccessLog.objects.filter(
            pk=access_log.pk,
        ).update(
            result=PaymentLinkAccessLog.Result.ALLOWED,
            failure_reason="Unexpected reason",
        )

        assert updated == 1