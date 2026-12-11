from __future__ import annotations

import uuid
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.finance.payment_links.models.access.payment_link_access_log import (
    PaymentLinkAccessLog,
)
from core.finance.payment_links.services.access.payment_link_access_log_service import (
    PaymentLinkAccessLogService,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


pytestmark = pytest.mark.django_db


def create_payment_link(**overrides):
    """Create a payment link with its organization and context identifiers."""
    return PaymentLinkFactory(**overrides)


def create_access_log(payment_link, **overrides):
    """Create a valid access log through the service under test."""
    data = {
        "payment_link_id": payment_link.pk,
        "organization_id": payment_link.organization_id,
        "context_id": payment_link.context_id,
    }
    data.update(overrides)
    return PaymentLinkAccessLogService.create_access_log(**data)


class TestCreateAccessLog:
    def test_creates_access_log_with_supplied_values(self):
        payment_link = create_payment_link()
        actor_id = uuid.uuid4()
        request_id = uuid.uuid4()
        accessed_at = timezone.now() - timedelta(minutes=5)

        access_log = PaymentLinkAccessLogService.create_access_log(
            payment_link_id=payment_link.pk,
            organization_id=payment_link.organization_id,
            context_id=payment_link.context_id,
            actor_id=actor_id,
            request_id=request_id,
            access_type=PaymentLinkAccessLog.AccessType.CHECKOUT,
            access_method=PaymentLinkAccessLog.AccessMethod.AUTHENTICATED,
            result=PaymentLinkAccessLog.Result.ALLOWED,
            is_authenticated=True,
            visitor_id="visitor-123",
            session_key="session-123",
            ip_address="192.0.2.10",
            user_agent="Test Browser",
            referrer_url="https://example.com/source",
            request_path="/pay/test-link/",
            http_method="POST",
            http_status_code=200,
            country_code="ng",
            duration_ms=250,
            metadata={"source": "test"},
            accessed_at=accessed_at,
        )

        assert access_log.pk is not None
        assert access_log.payment_link_id == payment_link.pk
        assert access_log.organization_id == payment_link.organization_id
        assert access_log.context_id == payment_link.context_id
        assert access_log.actor_id == actor_id
        assert access_log.request_id == request_id
        assert access_log.access_type == PaymentLinkAccessLog.AccessType.CHECKOUT
        assert access_log.access_method == PaymentLinkAccessLog.AccessMethod.AUTHENTICATED
        assert access_log.result == PaymentLinkAccessLog.Result.ALLOWED
        assert access_log.is_authenticated is True
        assert access_log.visitor_id == "visitor-123"
        assert access_log.session_key == "session-123"
        assert access_log.ip_address == "192.0.2.10"
        assert access_log.user_agent == "Test Browser"
        assert access_log.referrer_url == "https://example.com/source"
        assert access_log.request_path == "/pay/test-link/"
        assert access_log.http_method == "POST"
        assert access_log.http_status_code == 200
        assert access_log.country_code == "NG"
        assert access_log.duration_ms == 250
        assert access_log.metadata == {"source": "test"}
        assert access_log.accessed_at == accessed_at
        assert access_log.created_at is not None

    def test_uses_model_defaults_when_optional_values_are_omitted(self):
        payment_link = create_payment_link()

        access_log = PaymentLinkAccessLogService.create_access_log(
            payment_link_id=payment_link.pk,
            organization_id=payment_link.organization_id,
        )

        assert access_log.access_type == PaymentLinkAccessLog.AccessType.VIEW
        assert access_log.access_method == PaymentLinkAccessLog.AccessMethod.PUBLIC
        assert access_log.result == PaymentLinkAccessLog.Result.ALLOWED
        assert access_log.is_authenticated is False
        assert access_log.context_id is None
        assert access_log.actor_id is None
        assert access_log.request_id is None
        assert access_log.visitor_id == ""
        assert access_log.session_key == ""
        assert access_log.metadata == {}
        assert access_log.accessed_at is not None

    def test_defaults_metadata_to_empty_dictionary(self):
        payment_link = create_payment_link()

        access_log = PaymentLinkAccessLogService.create_access_log(
            payment_link_id=payment_link.pk,
            organization_id=payment_link.organization_id,
            metadata=None,
        )

        assert access_log.metadata == {}

    def test_preserves_supplied_empty_metadata(self):
        payment_link = create_payment_link()

        access_log = create_access_log(payment_link, metadata={})

        assert access_log.metadata == {}

    def test_rejects_organization_that_does_not_match_payment_link(self):
        payment_link = create_payment_link()

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkAccessLogService.create_access_log(
                payment_link_id=payment_link.pk,
                organization_id=uuid.uuid4(),
            )

        assert "organization_id" in exc_info.value.message_dict

    def test_rejects_context_that_does_not_match_payment_link(self):
        payment_link = create_payment_link()

        if payment_link.context_id is None:
            pytest.skip("The payment link factory does not assign a context.")

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkAccessLogService.create_access_log(
                payment_link_id=payment_link.pk,
                organization_id=payment_link.organization_id,
                context_id=uuid.uuid4(),
            )

        assert "context_id" in exc_info.value.message_dict

    @pytest.mark.parametrize(
        "result",
        [
            PaymentLinkAccessLog.Result.DENIED,
            PaymentLinkAccessLog.Result.CHALLENGED,
            PaymentLinkAccessLog.Result.FAILED,
        ],
    )
    def test_requires_failure_reason_for_unsuccessful_results(self, result):
        payment_link = create_payment_link()

        with pytest.raises(ValidationError) as exc_info:
            create_access_log(
                payment_link,
                result=result,
                failure_reason="",
            )

        assert "failure_reason" in exc_info.value.message_dict

    def test_rejects_failure_reason_for_allowed_result(self):
        payment_link = create_payment_link()

        with pytest.raises(ValidationError) as exc_info:
            create_access_log(
                payment_link,
                result=PaymentLinkAccessLog.Result.ALLOWED,
                failure_reason="Unexpected failure",
            )

        assert "failure_reason" in exc_info.value.message_dict

    def test_rejects_authenticated_public_access(self):
        payment_link = create_payment_link()

        with pytest.raises(ValidationError) as exc_info:
            create_access_log(
                payment_link,
                is_authenticated=True,
                access_method=PaymentLinkAccessLog.AccessMethod.PUBLIC,
            )

        assert "access_method" in exc_info.value.message_dict

    def test_rejects_unauthenticated_authenticated_access_method(self):
        payment_link = create_payment_link()

        with pytest.raises(ValidationError) as exc_info:
            create_access_log(
                payment_link,
                is_authenticated=False,
                access_method=PaymentLinkAccessLog.AccessMethod.AUTHENTICATED,
            )

        assert "is_authenticated" in exc_info.value.message_dict

    def test_normalizes_country_code_and_http_method(self):
        payment_link = create_payment_link()

        access_log = create_access_log(
            payment_link,
            country_code="ng",
            http_method="post",
        )

        assert access_log.country_code == "NG"
        assert access_log.http_method == "POST"

    def test_rejects_invalid_country_code(self):
        payment_link = create_payment_link()

        with pytest.raises(ValidationError) as exc_info:
            create_access_log(payment_link, country_code="NGA")

        assert "country_code" in exc_info.value.message_dict

    def test_rejects_invalid_http_method(self):
        payment_link = create_payment_link()

        with pytest.raises(ValidationError) as exc_info:
            create_access_log(payment_link, http_method="GET-POST")

        assert "http_method" in exc_info.value.message_dict

    def test_rejects_http_status_below_valid_range(self):
        payment_link = create_payment_link()

        with pytest.raises(ValidationError) as exc_info:
            create_access_log(payment_link, http_status_code=99)

        assert "http_status_code" in exc_info.value.message_dict

    def test_rejects_http_status_above_valid_range(self):
        payment_link = create_payment_link()

        with pytest.raises(ValidationError) as exc_info:
            create_access_log(payment_link, http_status_code=600)

        assert "http_status_code" in exc_info.value.message_dict

    def test_rejects_negative_duration(self):
        payment_link = create_payment_link()

        with pytest.raises(ValidationError) as exc_info:
            create_access_log(payment_link, duration_ms=-1)

        assert "duration_ms" in exc_info.value.message_dict

    def test_rejects_non_dictionary_metadata(self):
        payment_link = create_payment_link()

        with pytest.raises(ValidationError) as exc_info:
            create_access_log(payment_link, metadata=["invalid"])

        assert "metadata" in exc_info.value.message_dict

    def test_rejects_nonexistent_payment_link(self):
        with pytest.raises(ValidationError):
            PaymentLinkAccessLogService.create_access_log(
                payment_link_id=uuid.uuid4(),
                organization_id=uuid.uuid4(),
            )

    def test_persists_access_log(self):
        payment_link = create_payment_link()

        access_log = create_access_log(payment_link)

        assert PaymentLinkAccessLog.objects.filter(pk=access_log.pk).exists()


class TestRecordAccess:
    def test_records_access_using_creation_workflow(self):
        payment_link = create_payment_link()

        access_log = PaymentLinkAccessLogService.record_access(
            payment_link_id=payment_link.pk,
            organization_id=payment_link.organization_id,
            access_type=PaymentLinkAccessLog.AccessType.PAYMENT,
            result=PaymentLinkAccessLog.Result.DENIED,
            failure_reason="Payment link access is restricted.",
        )

        assert access_log.pk is not None
        assert access_log.payment_link_id == payment_link.pk
        assert access_log.access_type == PaymentLinkAccessLog.AccessType.PAYMENT
        assert access_log.result == PaymentLinkAccessLog.Result.DENIED
        assert access_log.failure_reason == "Payment link access is restricted."


class TestUpdateAccessLog:
    def test_updates_editable_fields(self):
        payment_link = create_payment_link()
        access_log = create_access_log(payment_link)

        updated = PaymentLinkAccessLogService.update_access_log(
            access_log.pk,
            visitor_id="updated-visitor",
            request_path="/updated/path/",
            http_method="post",
            country_code="ng",
            duration_ms=450,
            metadata={"updated": True},
        )

        assert updated.pk == access_log.pk
        assert updated.visitor_id == "updated-visitor"
        assert updated.request_path == "/updated/path/"
        assert updated.http_method == "POST"
        assert updated.country_code == "NG"
        assert updated.duration_ms == 450
        assert updated.metadata == {"updated": True}

        access_log.refresh_from_db()
        assert access_log.visitor_id == "updated-visitor"
        assert access_log.request_path == "/updated/path/"
        assert access_log.http_method == "POST"
        assert access_log.country_code == "NG"
        assert access_log.duration_ms == 450
        assert access_log.metadata == {"updated": True}

    def test_updates_result_when_failure_reason_is_supplied(self):
        payment_link = create_payment_link()
        access_log = create_access_log(payment_link)

        updated = PaymentLinkAccessLogService.update_access_log(
            access_log.pk,
            result=PaymentLinkAccessLog.Result.DENIED,
            failure_reason="Access policy rejected the request.",
        )

        assert updated.result == PaymentLinkAccessLog.Result.DENIED
        assert updated.failure_reason == "Access policy rejected the request."

    def test_rejects_nonexistent_access_log(self):
        with pytest.raises(PaymentLinkAccessLog.DoesNotExist):
            PaymentLinkAccessLogService.update_access_log(
                uuid.uuid4(),
                visitor_id="visitor",
            )

    @pytest.mark.parametrize(
        "field_name",
        ["id", "pk", "created_at", "payment_link", "payment_link_id"],
    )
    def test_rejects_protected_fields(self, field_name):
        payment_link = create_payment_link()
        access_log = create_access_log(payment_link)

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkAccessLogService.update_access_log(
                access_log.pk,
                **{field_name: uuid.uuid4()},
            )

        assert field_name in exc_info.value.message_dict

    def test_rejects_unknown_fields(self):
        payment_link = create_payment_link()
        access_log = create_access_log(payment_link)

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkAccessLogService.update_access_log(
                access_log.pk,
                unknown_access_field="value",
            )

        assert "unknown_access_field" in exc_info.value.message_dict

    def test_rejects_invalid_update_and_preserves_existing_record(self):
        payment_link = create_payment_link()
        access_log = create_access_log(payment_link, visitor_id="original")

        with pytest.raises(ValidationError):
            PaymentLinkAccessLogService.update_access_log(
                access_log.pk,
                country_code="INVALID",
            )

        access_log.refresh_from_db()
        assert access_log.visitor_id == "original"
        assert access_log.country_code == ""

    def test_rejects_update_that_breaks_result_and_failure_reason_consistency(self):
        payment_link = create_payment_link()
        access_log = create_access_log(payment_link)

        with pytest.raises(ValidationError) as exc_info:
            PaymentLinkAccessLogService.update_access_log(
                access_log.pk,
                result=PaymentLinkAccessLog.Result.FAILED,
            )

        assert "failure_reason" in exc_info.value.message_dict

        access_log.refresh_from_db()
        assert access_log.result == PaymentLinkAccessLog.Result.ALLOWED

    def test_can_update_access_method_and_authentication_consistently(self):
        payment_link = create_payment_link()
        access_log = create_access_log(payment_link)

        updated = PaymentLinkAccessLogService.update_access_log(
            access_log.pk,
            is_authenticated=True,
            access_method=PaymentLinkAccessLog.AccessMethod.AUTHENTICATED,
        )

        assert updated.is_authenticated is True
        assert updated.access_method == PaymentLinkAccessLog.AccessMethod.AUTHENTICATED

    def test_can_update_accessed_at(self):
        payment_link = create_payment_link()
        access_log = create_access_log(payment_link)
        new_accessed_at = timezone.now() - timedelta(days=1)

        updated = PaymentLinkAccessLogService.update_access_log(
            access_log.pk,
            accessed_at=new_accessed_at,
        )

        assert updated.accessed_at == new_accessed_at


class TestGetAccessLog:
    def test_returns_access_log_by_id(self):
        payment_link = create_payment_link()
        access_log = create_access_log(payment_link)

        result = PaymentLinkAccessLogService.get_access_log(access_log.pk)

        assert result is not None
        assert result.pk == access_log.pk

    def test_returns_none_for_unknown_id(self):
        result = PaymentLinkAccessLogService.get_access_log(uuid.uuid4())

        assert result is None

    def test_returns_none_for_invalid_id(self):
        result = PaymentLinkAccessLogService.get_access_log("not-a-uuid")

        assert result is None

    def test_can_include_payment_link_relation(self):
        payment_link = create_payment_link()
        access_log = create_access_log(payment_link)

        result = PaymentLinkAccessLogService.get_access_log(
            access_log.pk,
            include_payment_link=True,
        )

        assert result is not None
        assert result.payment_link.pk == payment_link.pk


class TestGetAccessLogs:
    def test_gets_access_logs_for_payment_link(self):
        payment_link = create_payment_link()
        another_payment_link = create_payment_link()

        matching_log = create_access_log(payment_link)
        create_access_log(another_payment_link)

        results = PaymentLinkAccessLogService.get_access_logs_for_payment_link(
            payment_link.pk,
        )

        assert list(results) == [matching_log]

    def test_gets_access_logs_for_organization(self):
        payment_link = create_payment_link()
        matching_log = create_access_log(payment_link)

        results = PaymentLinkAccessLogService.get_access_logs_for_organization(
            payment_link.organization_id,
        )

        assert matching_log in results

    def test_gets_access_logs_for_request(self):
        payment_link = create_payment_link()
        request_id = uuid.uuid4()

        matching_log = create_access_log(
            payment_link,
            request_id=request_id,
        )
        create_access_log(payment_link, request_id=uuid.uuid4())

        results = PaymentLinkAccessLogService.get_access_logs_for_request(
            request_id,
        )

        assert list(results) == [matching_log]

    def test_returns_empty_queryset_for_invalid_payment_link_id(self):
        results = PaymentLinkAccessLogService.get_access_logs_for_payment_link(
            "invalid",
        )

        assert results.count() == 0

    def test_returns_empty_queryset_for_invalid_organization_id(self):
        results = PaymentLinkAccessLogService.get_access_logs_for_organization(
            "invalid",
        )

        assert results.count() == 0

    def test_returns_empty_queryset_for_invalid_request_id(self):
        results = PaymentLinkAccessLogService.get_access_logs_for_request(
            "invalid",
        )

        assert results.count() == 0

    def test_gets_recent_access_logs_with_limit(self):
        payment_link = create_payment_link()
        older = create_access_log(
            payment_link,
            accessed_at=timezone.now() - timedelta(hours=2),
        )
        newer = create_access_log(
            payment_link,
            accessed_at=timezone.now() - timedelta(hours=1),
        )
        newest = create_access_log(
            payment_link,
            accessed_at=timezone.now(),
        )

        results = PaymentLinkAccessLogService.get_recent_access_logs(
            payment_link_id=payment_link.pk,
            limit=2,
        )

        assert list(results) == [newest, newer]
        assert older not in results

    def test_recent_access_logs_can_be_scoped_to_organization(self):
        payment_link = create_payment_link()
        another_payment_link = create_payment_link()

        matching_log = create_access_log(payment_link)
        create_access_log(another_payment_link)

        results = PaymentLinkAccessLogService.get_recent_access_logs(
            organization_id=payment_link.organization_id,
        )

        assert matching_log in results

    def test_returns_empty_queryset_for_invalid_recent_limit(self):
        results = PaymentLinkAccessLogService.get_recent_access_logs(limit=0)

        assert results.count() == 0

    def test_gets_access_logs_for_date_range(self):
        payment_link = create_payment_link()
        start = timezone.now() - timedelta(days=2)
        end = timezone.now() - timedelta(days=1)

        matching_log = create_access_log(
            payment_link,
            accessed_at=start + timedelta(hours=12),
        )
        create_access_log(
            payment_link,
            accessed_at=start - timedelta(hours=1),
        )
        create_access_log(
            payment_link,
            accessed_at=end,
        )

        results = PaymentLinkAccessLogService.get_access_logs_for_date_range(
            start,
            end,
            payment_link_id=payment_link.pk,
        )

        assert list(results) == [matching_log]

    def test_returns_empty_queryset_for_invalid_date_range(self):
        now = timezone.now()

        results = PaymentLinkAccessLogService.get_access_logs_for_date_range(
            now,
            now - timedelta(days=1),
        )

        assert results.count() == 0

    def test_searches_access_logs(self):
        payment_link = create_payment_link()
        matching_log = create_access_log(
            payment_link,
            visitor_id="unique-search-visitor",
            request_path="/checkout/unique-search/",
        )
        create_access_log(payment_link, visitor_id="another-visitor")

        results = PaymentLinkAccessLogService.search_access_logs(
            "unique-search",
            payment_link_id=payment_link.pk,
        )

        assert list(results) == [matching_log]

    def test_search_returns_empty_queryset_for_blank_term(self):
        payment_link = create_payment_link()
        create_access_log(payment_link)

        results = PaymentLinkAccessLogService.search_access_logs("   ")

        assert results.count() == 0

    def test_search_can_be_scoped_to_organization(self):
        payment_link = create_payment_link()
        another_payment_link = create_payment_link()

        matching_log = create_access_log(
            payment_link,
            visitor_id="shared-search-term",
        )
        create_access_log(
            another_payment_link,
            visitor_id="shared-search-term",
        )

        results = PaymentLinkAccessLogService.search_access_logs(
            "shared-search-term",
            organization_id=payment_link.organization_id,
        )

        assert matching_log in results

    def test_gets_organization_access_logs_for_export(self):
        payment_link = create_payment_link()
        another_payment_link = create_payment_link()
        start = timezone.now() - timedelta(days=2)
        end = timezone.now() - timedelta(days=1)

        matching_log = create_access_log(
            payment_link,
            accessed_at=start + timedelta(hours=12),
        )
        create_access_log(another_payment_link)

        results = PaymentLinkAccessLogService.get_access_logs_for_export(
            organization_id=payment_link.organization_id,
            start=start,
            end=end,
        )

        assert list(results) == [matching_log]

    def test_export_returns_empty_queryset_for_invalid_organization(self):
        results = PaymentLinkAccessLogService.get_access_logs_for_export(
            organization_id="invalid",
        )

        assert results.count() == 0


class TestDeleteAccessLog:
    def test_deletes_existing_access_log(self):
        payment_link = create_payment_link()
        access_log = create_access_log(payment_link)

        result = PaymentLinkAccessLogService.delete_access_log(access_log.pk)

        assert result is True
        assert not PaymentLinkAccessLog.objects.filter(pk=access_log.pk).exists()

    def test_returns_false_for_nonexistent_access_log(self):
        result = PaymentLinkAccessLogService.delete_access_log(uuid.uuid4())

        assert result is False

    def test_returns_false_for_invalid_access_log_id(self):
        result = PaymentLinkAccessLogService.delete_access_log("invalid")

        assert result is False

    def test_deletes_all_access_logs_for_payment_link(self):
        payment_link = create_payment_link()
        another_payment_link = create_payment_link()

        first_log = create_access_log(payment_link)
        second_log = create_access_log(payment_link)
        unrelated_log = create_access_log(another_payment_link)

        deleted_count = (
            PaymentLinkAccessLogService.delete_access_logs_for_payment_link(
                payment_link.pk,
            )
        )

        assert deleted_count == 2
        assert not PaymentLinkAccessLog.objects.filter(
            pk__in=[first_log.pk, second_log.pk],
        ).exists()
        assert PaymentLinkAccessLog.objects.filter(
            pk=unrelated_log.pk,
        ).exists()

    def test_returns_zero_when_deleting_logs_for_invalid_payment_link_id(self):
        deleted_count = (
            PaymentLinkAccessLogService.delete_access_logs_for_payment_link(
                "invalid",
            )
        )

        assert deleted_count == 0

    def test_returns_zero_when_payment_link_has_no_access_logs(self):
        payment_link = create_payment_link()

        deleted_count = (
            PaymentLinkAccessLogService.delete_access_logs_for_payment_link(
                payment_link.pk,
            )
        )

        assert deleted_count == 0


class TestServiceIntegration:
    def test_create_update_retrieve_and_delete_workflow(self):
        payment_link = create_payment_link()

        created = PaymentLinkAccessLogService.create_access_log(
            payment_link_id=payment_link.pk,
            organization_id=payment_link.organization_id,
            visitor_id="workflow-visitor",
        )

        updated = PaymentLinkAccessLogService.update_access_log(
            created.pk,
            visitor_id="updated-workflow-visitor",
            request_path="/workflow/checkout/",
        )

        retrieved = PaymentLinkAccessLogService.get_access_log(updated.pk)

        assert retrieved is not None
        assert retrieved.visitor_id == "updated-workflow-visitor"
        assert retrieved.request_path == "/workflow/checkout/"

        deleted = PaymentLinkAccessLogService.delete_access_log(retrieved.pk)

        assert deleted is True
        assert PaymentLinkAccessLogService.get_access_log(retrieved.pk) is None

    def test_multiple_access_attempts_can_be_recorded_for_one_payment_link(self):
        payment_link = create_payment_link()

        allowed_log = create_access_log(
            payment_link,
            result=PaymentLinkAccessLog.Result.ALLOWED,
        )
        denied_log = create_access_log(
            payment_link,
            result=PaymentLinkAccessLog.Result.DENIED,
            failure_reason="Access denied.",
        )
        failed_log = create_access_log(
            payment_link,
            result=PaymentLinkAccessLog.Result.FAILED,
            failure_reason="Request processing failed.",
        )

        results = PaymentLinkAccessLogService.get_access_logs_for_payment_link(
            payment_link.pk,
        )

        assert set(results.values_list("pk", flat=True)) == {
            allowed_log.pk,
            denied_log.pk,
            failed_log.pk,
        }