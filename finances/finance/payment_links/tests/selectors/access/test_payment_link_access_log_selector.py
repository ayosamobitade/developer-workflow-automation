from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from unittest.mock import patch

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from core.finance.payment_links.models.access.payment_link_access_log import (
    PaymentLinkAccessLog,
)
from core.finance.payment_links.selectors.access.payment_link_access_log_selector import (
    PaymentLinkAccessLogSelector,
)
from core.finance.payment_links.tests.factories.payment_link_factory import (
    PaymentLinkFactory,
)


pytestmark = pytest.mark.django_db


class TestPaymentLinkAccessLogSelector:
    @pytest.fixture
    def payment_link(self):
        return PaymentLinkFactory()

    @pytest.fixture
    def another_payment_link(self):
        return PaymentLinkFactory()

    @pytest.fixture
    def organization_id(self, payment_link):
        return payment_link.organization_id

    @pytest.fixture
    def context_id(self, payment_link):
        return payment_link.context_id

    @staticmethod
    def create_log(
        payment_link,
        *,
        result=PaymentLinkAccessLog.Result.ALLOWED,
        access_type=PaymentLinkAccessLog.AccessType.VIEW,
        access_method=PaymentLinkAccessLog.AccessMethod.PUBLIC,
        is_authenticated=False,
        accessed_at=None,
        **overrides,
    ):
        data = {
            "payment_link": payment_link,
            "organization_id": payment_link.organization_id,
            "context_id": payment_link.context_id,
            "result": result,
            "access_type": access_type,
            "access_method": access_method,
            "is_authenticated": is_authenticated,
            "accessed_at": accessed_at or timezone.now(),
            "metadata": {},
        }
        data.update(overrides)

        if result != PaymentLinkAccessLog.Result.ALLOWED:
            data.setdefault("failure_reason", "Access was unsuccessful.")

        return PaymentLinkAccessLog.objects.create(**data)

    def test_get_queryset_returns_all_access_logs(self, payment_link):
        first = self.create_log(payment_link)
        second = self.create_log(payment_link)

        queryset = PaymentLinkAccessLogSelector.get_queryset()

        assert queryset.count() == 2
        assert set(queryset.values_list("id", flat=True)) == {
            first.id,
            second.id,
        }

    def test_get_queryset_uses_model_default_ordering(self, payment_link):
        older = self.create_log(
            payment_link,
            accessed_at=timezone.now() - timedelta(hours=2),
        )
        newer = self.create_log(
            payment_link,
            accessed_at=timezone.now() - timedelta(hours=1),
        )

        results = list(
            PaymentLinkAccessLogSelector.get_queryset()
        )

        assert results[0].id == newer.id
        assert results[1].id == older.id

    def test_get_queryset_can_select_related_payment_link(self, payment_link):
        self.create_log(payment_link)

        queryset = PaymentLinkAccessLogSelector.get_queryset(
            include_payment_link=True,
        )

        with CaptureQueriesContext(connection) as queries:
            log = queryset.first()
            assert log.payment_link.id == payment_link.id

        assert len(queries) == 1

    def test_get_by_id_returns_matching_log(self, payment_link):
        log = self.create_log(payment_link)

        result = PaymentLinkAccessLogSelector.get_by_id(log.id)

        assert result == log

    def test_get_by_id_accepts_string_uuid(self, payment_link):
        log = self.create_log(payment_link)

        result = PaymentLinkAccessLogSelector.get_by_id(str(log.id))

        assert result == log

    @pytest.mark.parametrize("invalid_id", ["invalid", "", None, 123, object()])
    def test_get_by_id_returns_none_for_invalid_uuid(
        self,
        invalid_id,
    ):
        assert PaymentLinkAccessLogSelector.get_by_id(invalid_id) is None

    def test_get_by_id_returns_none_for_unknown_uuid(self):
        assert (
            PaymentLinkAccessLogSelector.get_by_id(uuid.uuid4())
            is None
        )

    def test_get_by_id_can_select_related_payment_link(self, payment_link):
        log = self.create_log(payment_link)

        with CaptureQueriesContext(connection) as queries:
            result = PaymentLinkAccessLogSelector.get_by_id(
                log.id,
                include_payment_link=True,
            )
            assert result.payment_link.id == payment_link.id

        assert len(queries) == 1

    def test_get_by_request_id_returns_matching_logs(self, payment_link):
        request_id = uuid.uuid4()
        matching = self.create_log(
            payment_link,
            request_id=request_id,
        )
        self.create_log(payment_link, request_id=uuid.uuid4())

        results = PaymentLinkAccessLogSelector.get_by_request_id(
            request_id,
        )

        assert list(results) == [matching]

    def test_get_by_request_id_returns_empty_queryset_for_invalid_uuid(self):
        assert not PaymentLinkAccessLogSelector.get_by_request_id(
            "not-a-uuid",
        ).exists()

    def test_get_by_request_id_can_select_related_payment_link(
        self,
        payment_link,
    ):
        request_id = uuid.uuid4()
        self.create_log(payment_link, request_id=request_id)

        queryset = PaymentLinkAccessLogSelector.get_by_request_id(
            request_id,
            include_payment_link=True,
        )

        with CaptureQueriesContext(connection) as queries:
            log = queryset.first()
            assert log.payment_link.id == payment_link.id

        assert len(queries) == 1

    def test_get_for_payment_link_returns_only_link_logs(
        self,
        payment_link,
        another_payment_link,
    ):
        matching = self.create_log(payment_link)
        self.create_log(another_payment_link)

        results = PaymentLinkAccessLogSelector.get_for_payment_link(
            payment_link.id,
        )

        assert list(results) == [matching]

    def test_get_for_payment_link_returns_empty_for_invalid_uuid(self):
        assert not PaymentLinkAccessLogSelector.get_for_payment_link(
            "invalid",
        ).exists()

    def test_get_for_payment_link_can_select_related_payment_link(
        self,
        payment_link,
    ):
        self.create_log(payment_link)

        queryset = PaymentLinkAccessLogSelector.get_for_payment_link(
            payment_link.id,
            include_payment_link=True,
        )

        with CaptureQueriesContext(connection) as queries:
            log = queryset.first()
            assert log.payment_link.id == payment_link.id

        assert len(queries) == 1

    def test_get_for_organization_returns_matching_logs(
        self,
        payment_link,
        another_payment_link,
    ):
        matching = self.create_log(payment_link)
        self.create_log(another_payment_link)

        results = PaymentLinkAccessLogSelector.get_for_organization(
            payment_link.organization_id,
        )

        assert matching in results

    def test_get_for_organization_returns_empty_for_invalid_uuid(self):
        assert not PaymentLinkAccessLogSelector.get_for_organization(
            "invalid",
        ).exists()

    def test_get_for_context_returns_matching_logs(self, payment_link):
        if payment_link.context_id is None:
            pytest.skip("PaymentLinkFactory produced a link without a context.")

        matching = self.create_log(payment_link)

        results = PaymentLinkAccessLogSelector.get_for_context(
            payment_link.context_id,
        )

        assert list(results) == [matching]

    def test_get_for_context_returns_empty_for_invalid_uuid(self):
        assert not PaymentLinkAccessLogSelector.get_for_context(
            "invalid",
        ).exists()

    def test_get_for_organization_and_context_filters_both_fields(
        self,
        payment_link,
    ):
        matching = self.create_log(payment_link)

        results = (
            PaymentLinkAccessLogSelector.get_for_organization_and_context(
                payment_link.organization_id,
                payment_link.context_id,
            )
        )

        assert list(results) == [matching]

    def test_get_for_organization_and_null_context_filters_null_context(
        self,
        payment_link,
    ):
        log = self.create_log(
            payment_link,
            context_id=None,
        )

        results = (
            PaymentLinkAccessLogSelector.get_for_organization_and_context(
                payment_link.organization_id,
                None,
            )
        )

        assert log in results
        assert all(item.context_id is None for item in results)

    def test_get_for_organization_and_context_rejects_invalid_organization(
        self,
    ):
        assert not (
            PaymentLinkAccessLogSelector.get_for_organization_and_context(
                "invalid",
                None,
            ).exists()
        )

    def test_get_for_organization_and_context_rejects_invalid_context(
        self,
        payment_link,
    ):
        assert not (
            PaymentLinkAccessLogSelector.get_for_organization_and_context(
                payment_link.organization_id,
                "invalid",
            ).exists()
        )

    def test_get_for_actor_returns_matching_logs(self, payment_link):
        actor_id = uuid.uuid4()
        matching = self.create_log(
            payment_link,
            actor_id=actor_id,
        )
        self.create_log(payment_link, actor_id=uuid.uuid4())

        results = PaymentLinkAccessLogSelector.get_for_actor(actor_id)

        assert list(results) == [matching]

    def test_get_for_actor_returns_empty_for_invalid_uuid(self):
        assert not PaymentLinkAccessLogSelector.get_for_actor(
            "invalid",
        ).exists()

    def test_get_for_visitor_strips_surrounding_whitespace(
        self,
        payment_link,
    ):
        matching = self.create_log(
            payment_link,
            visitor_id="visitor-123",
        )

        results = PaymentLinkAccessLogSelector.get_for_visitor(
            " visitor-123 ",
        )

        assert list(results) == [matching]

    @pytest.mark.parametrize("visitor_id", ["", " ", None, 123])
    def test_get_for_visitor_returns_empty_for_invalid_identifier(
        self,
        visitor_id,
    ):
        assert not PaymentLinkAccessLogSelector.get_for_visitor(
            visitor_id,
        ).exists()

    def test_get_for_session_returns_matching_logs(self, payment_link):
        matching = self.create_log(
            payment_link,
            session_key="session-123",
        )

        results = PaymentLinkAccessLogSelector.get_for_session(
            " session-123 ",
        )

        assert list(results) == [matching]

    @pytest.mark.parametrize("session_key", ["", " ", None, 123])
    def test_get_for_session_returns_empty_for_invalid_identifier(
        self,
        session_key,
    ):
        assert not PaymentLinkAccessLogSelector.get_for_session(
            session_key,
        ).exists()

    def test_get_for_ip_address_returns_matching_logs(self, payment_link):
        matching = self.create_log(
            payment_link,
            ip_address="192.0.2.10",
        )

        results = PaymentLinkAccessLogSelector.get_for_ip_address(
            "192.0.2.10",
        )

        assert list(results) == [matching]

    @pytest.mark.parametrize("ip_address", ["", " ", None, 123])
    def test_get_for_ip_address_returns_empty_for_invalid_value(
        self,
        ip_address,
    ):
        assert not PaymentLinkAccessLogSelector.get_for_ip_address(
            ip_address,
        ).exists()

    @pytest.mark.parametrize(
        ("access_type", "expected"),
        [
            (PaymentLinkAccessLog.AccessType.VIEW, "view"),
            (PaymentLinkAccessLog.AccessType.CHECKOUT, "checkout"),
            (PaymentLinkAccessLog.AccessType.PAYMENT, "payment"),
            (PaymentLinkAccessLog.AccessType.REDIRECT, "redirect"),
            (PaymentLinkAccessLog.AccessType.API, "api"),
            (PaymentLinkAccessLog.AccessType.OTHER, "other"),
        ],
    )
    def test_get_by_access_type_returns_matching_records(
        self,
        payment_link,
        access_type,
        expected,
    ):
        matching = self.create_log(
            payment_link,
            access_type=access_type,
        )
        self.create_log(
            payment_link,
            access_type=PaymentLinkAccessLog.AccessType.VIEW
            if access_type != PaymentLinkAccessLog.AccessType.VIEW
            else PaymentLinkAccessLog.AccessType.CHECKOUT,
        )

        results = PaymentLinkAccessLogSelector.get_by_access_type(
            expected,
        )

        assert list(results) == [matching]

    def test_get_by_access_type_returns_empty_for_invalid_value(self):
        assert not PaymentLinkAccessLogSelector.get_by_access_type(
            "unknown",
        ).exists()

    @pytest.mark.parametrize(
        "access_method",
        PaymentLinkAccessLog.AccessMethod.values,
    )
    def test_get_by_access_method_returns_matching_records(
        self,
        payment_link,
        access_method,
    ):
        matching = self.create_log(
            payment_link,
            access_method=access_method,
            is_authenticated=(
                access_method == PaymentLinkAccessLog.AccessMethod.AUTHENTICATED
            ),
        )

        results = PaymentLinkAccessLogSelector.get_by_access_method(
            access_method,
        )

        assert list(results) == [matching]

    def test_get_by_access_method_returns_empty_for_invalid_value(self):
        assert not PaymentLinkAccessLogSelector.get_by_access_method(
            "unknown",
        ).exists()

    @pytest.mark.parametrize(
        "result",
        PaymentLinkAccessLog.Result.values,
    )
    def test_get_by_result_returns_matching_records(
        self,
        payment_link,
        result,
    ):
        matching = self.create_log(
            payment_link,
            result=result,
        )

        results = PaymentLinkAccessLogSelector.get_by_result(result)

        assert list(results) == [matching]

    def test_get_by_result_returns_empty_for_invalid_value(self):
        assert not PaymentLinkAccessLogSelector.get_by_result(
            "unknown",
        ).exists()

    def test_get_allowed_returns_only_allowed_records(self, payment_link):
        allowed = self.create_log(
            payment_link,
            result=PaymentLinkAccessLog.Result.ALLOWED,
        )
        self.create_log(
            payment_link,
            result=PaymentLinkAccessLog.Result.DENIED,
        )

        assert list(PaymentLinkAccessLogSelector.get_allowed()) == [allowed]

    def test_get_denied_returns_only_denied_records(self, payment_link):
        denied = self.create_log(
            payment_link,
            result=PaymentLinkAccessLog.Result.DENIED,
        )
        self.create_log(
            payment_link,
            result=PaymentLinkAccessLog.Result.ALLOWED,
        )

        assert list(PaymentLinkAccessLogSelector.get_denied()) == [denied]

    def test_get_challenged_returns_only_challenged_records(
        self,
        payment_link,
    ):
        challenged = self.create_log(
            payment_link,
            result=PaymentLinkAccessLog.Result.CHALLENGED,
        )

        assert list(
            PaymentLinkAccessLogSelector.get_challenged()
        ) == [challenged]

    def test_get_failed_returns_only_failed_records(self, payment_link):
        failed = self.create_log(
            payment_link,
            result=PaymentLinkAccessLog.Result.FAILED,
        )

        assert list(PaymentLinkAccessLogSelector.get_failed()) == [failed]

    def test_get_unsuccessful_returns_all_unsuccessful_results(
        self,
        payment_link,
    ):
        unsuccessful = [
            self.create_log(
                payment_link,
                result=result,
            )
            for result in (
                PaymentLinkAccessLog.Result.DENIED,
                PaymentLinkAccessLog.Result.CHALLENGED,
                PaymentLinkAccessLog.Result.FAILED,
            )
        ]
        self.create_log(
            payment_link,
            result=PaymentLinkAccessLog.Result.ALLOWED,
        )

        results = PaymentLinkAccessLogSelector.get_unsuccessful()

        assert set(results) == set(unsuccessful)

    def test_get_authenticated_returns_authenticated_records(
        self,
        payment_link,
    ):
        authenticated = self.create_log(
            payment_link,
            access_method=PaymentLinkAccessLog.AccessMethod.AUTHENTICATED,
            is_authenticated=True,
        )
        self.create_log(payment_link)

        assert list(
            PaymentLinkAccessLogSelector.get_authenticated()
        ) == [authenticated]

    def test_get_unauthenticated_returns_unauthenticated_records(
        self,
        payment_link,
    ):
        unauthenticated = self.create_log(payment_link)
        self.create_log(
            payment_link,
            access_method=PaymentLinkAccessLog.AccessMethod.AUTHENTICATED,
            is_authenticated=True,
        )

        assert list(
            PaymentLinkAccessLogSelector.get_unauthenticated()
        ) == [unauthenticated]

    def test_get_public_accesses_returns_public_records(self, payment_link):
        public = self.create_log(payment_link)
        self.create_log(
            payment_link,
            access_method=PaymentLinkAccessLog.AccessMethod.API,
        )

        assert list(
            PaymentLinkAccessLogSelector.get_public_accesses()
        ) == [public]

    def test_get_api_accesses_returns_api_records(self, payment_link):
        api_access = self.create_log(
            payment_link,
            access_method=PaymentLinkAccessLog.AccessMethod.API,
        )
        self.create_log(payment_link)

        assert list(
            PaymentLinkAccessLogSelector.get_api_accesses()
        ) == [api_access]

    def test_get_with_actor_returns_records_with_actor(self, payment_link):
        with_actor = self.create_log(
            payment_link,
            actor_id=uuid.uuid4(),
        )
        self.create_log(payment_link, actor_id=None)

        assert list(
            PaymentLinkAccessLogSelector.get_with_actor()
        ) == [with_actor]

    def test_get_without_actor_returns_records_without_actor(
        self,
        payment_link,
    ):
        without_actor = self.create_log(payment_link, actor_id=None)
        self.create_log(payment_link, actor_id=uuid.uuid4())

        assert list(
            PaymentLinkAccessLogSelector.get_without_actor()
        ) == [without_actor]

    def test_get_with_visitor_identifier_returns_identified_records(
        self,
        payment_link,
    ):
        identified = self.create_log(
            payment_link,
            visitor_id="visitor-1",
        )
        self.create_log(payment_link, visitor_id="")

        assert list(
            PaymentLinkAccessLogSelector.get_with_visitor_identifier()
        ) == [identified]

    def test_get_without_visitor_identifier_returns_unidentified_records(
        self,
        payment_link,
    ):
        unidentified = self.create_log(payment_link, visitor_id="")
        self.create_log(payment_link, visitor_id="visitor-1")

        assert list(
            PaymentLinkAccessLogSelector.get_without_visitor_identifier()
        ) == [unidentified]

    def test_get_with_request_identifier_returns_correlated_records(
        self,
        payment_link,
    ):
        correlated = self.create_log(
            payment_link,
            request_id=uuid.uuid4(),
        )
        self.create_log(payment_link, request_id=None)

        assert list(
            PaymentLinkAccessLogSelector.get_with_request_identifier()
        ) == [correlated]

    def test_get_with_failure_reason_returns_records_with_reason(
        self,
        payment_link,
    ):
        unsuccessful = self.create_log(
            payment_link,
            result=PaymentLinkAccessLog.Result.DENIED,
            failure_reason="Access policy denied the request.",
        )
        self.create_log(payment_link)

        assert list(
            PaymentLinkAccessLogSelector.get_with_failure_reason()
        ) == [unsuccessful]

    def test_get_for_country_normalizes_country_code(self, payment_link):
        matching = self.create_log(
            payment_link,
            country_code="NG",
        )

        results = PaymentLinkAccessLogSelector.get_for_country(" ng ")

        assert list(results) == [matching]

    @pytest.mark.parametrize("country_code", ["", "N", "NGA", "1A", None, 123])
    def test_get_for_country_returns_empty_for_invalid_code(
        self,
        country_code,
    ):
        assert not PaymentLinkAccessLogSelector.get_for_country(
            country_code,
        ).exists()

    def test_get_for_http_method_normalizes_method(self, payment_link):
        matching = self.create_log(
            payment_link,
            http_method="GET",
        )

        results = PaymentLinkAccessLogSelector.get_for_http_method(
            " get ",
        )

        assert list(results) == [matching]

    @pytest.mark.parametrize(
        "http_method",
        ["", " ", "TOO-LONG-METHOD", "GET1", None, 123],
    )
    def test_get_for_http_method_returns_empty_for_invalid_method(
        self,
        http_method,
    ):
        assert not PaymentLinkAccessLogSelector.get_for_http_method(
            http_method,
        ).exists()

    @pytest.mark.parametrize("status_code", [100, 200, 302, 404, 500, 599])
    def test_get_for_http_status_returns_matching_status(
        self,
        payment_link,
        status_code,
    ):
        matching = self.create_log(
            payment_link,
            http_status_code=status_code,
        )

        results = PaymentLinkAccessLogSelector.get_for_http_status(
            status_code,
        )

        assert list(results) == [matching]

    @pytest.mark.parametrize(
        "status_code",
        [99, 600, -1, True, False, "200", None, 200.0],
    )
    def test_get_for_http_status_returns_empty_for_invalid_status(
        self,
        status_code,
    ):
        assert not PaymentLinkAccessLogSelector.get_for_http_status(
            status_code,
        ).exists()

    def test_get_for_http_status_range_includes_both_boundaries(
        self,
        payment_link,
    ):
        lower = self.create_log(payment_link, http_status_code=400)
        middle = self.create_log(payment_link, http_status_code=404)
        upper = self.create_log(payment_link, http_status_code=499)
        self.create_log(payment_link, http_status_code=399)
        self.create_log(payment_link, http_status_code=500)

        results = PaymentLinkAccessLogSelector.get_for_http_status_range(
            400,
            499,
        )

        assert set(results) == {lower, middle, upper}

    @pytest.mark.parametrize(
        ("minimum", "maximum"),
        [
            (99, 200),
            (200, 600),
            (500, 400),
            (True, 500),
            (100, False),
            ("100", 500),
        ],
    )
    def test_get_for_http_status_range_returns_empty_for_invalid_bounds(
        self,
        minimum,
        maximum,
    ):
        assert not (
            PaymentLinkAccessLogSelector.get_for_http_status_range(
                minimum,
                maximum,
            ).exists()
        )

    def test_get_for_date_range_includes_start_and_excludes_end(
        self,
        payment_link,
    ):
        start = timezone.now() - timedelta(hours=2)
        end = timezone.now() - timedelta(hours=1)

        at_start = self.create_log(
            payment_link,
            accessed_at=start,
        )
        before_end = self.create_log(
            payment_link,
            accessed_at=end - timedelta(microseconds=1),
        )
        self.create_log(
            payment_link,
            accessed_at=end,
        )
        self.create_log(
            payment_link,
            accessed_at=start - timedelta(microseconds=1),
        )

        results = PaymentLinkAccessLogSelector.get_for_date_range(
            start,
            end,
        )

        assert set(results) == {at_start, before_end}

    def test_get_for_date_range_supports_open_ended_ranges(
        self,
        payment_link,
    ):
        now = timezone.now()
        older = self.create_log(
            payment_link,
            accessed_at=now - timedelta(days=2),
        )
        newer = self.create_log(
            payment_link,
            accessed_at=now,
        )

        assert list(
            PaymentLinkAccessLogSelector.get_for_date_range(
                start=now - timedelta(days=1),
            )
        ) == [newer]

        assert list(
            PaymentLinkAccessLogSelector.get_for_date_range(
                end=now - timedelta(days=1),
            )
        ) == [older]

    @pytest.mark.parametrize(
        ("start", "end"),
        [
            ("invalid", None),
            (None, "invalid"),
            ("invalid", "invalid"),
        ],
    )
    def test_get_for_date_range_returns_empty_for_invalid_datetime(
        self,
        start,
        end,
    ):
        assert not PaymentLinkAccessLogSelector.get_for_date_range(
            start,
            end,
        ).exists()

    def test_get_for_date_range_returns_empty_when_start_is_not_before_end(
        self,
    ):
        timestamp = timezone.now()

        assert not PaymentLinkAccessLogSelector.get_for_date_range(
            timestamp,
            timestamp,
        ).exists()

        assert not PaymentLinkAccessLogSelector.get_for_date_range(
            timestamp,
            timestamp - timedelta(seconds=1),
        ).exists()

    def test_get_recent_returns_limited_records_in_descending_order(
        self,
        payment_link,
    ):
        now = timezone.now()
        oldest = self.create_log(
            payment_link,
            accessed_at=now - timedelta(hours=3),
        )
        middle = self.create_log(
            payment_link,
            accessed_at=now - timedelta(hours=2),
        )
        newest = self.create_log(
            payment_link,
            accessed_at=now - timedelta(hours=1),
        )

        results = list(
            PaymentLinkAccessLogSelector.get_recent(limit=2)
        )

        assert results == [newest, middle]
        assert oldest not in results

    @pytest.mark.parametrize("limit", [0, -1, True, False, "10", None])
    def test_get_recent_returns_empty_for_invalid_limit(self, limit):
        assert not PaymentLinkAccessLogSelector.get_recent(
            limit=limit,
        ).exists()

    def test_get_recent_filters_by_organization(
        self,
        payment_link,
        another_payment_link,
    ):
        matching = self.create_log(payment_link)
        self.create_log(another_payment_link)

        results = PaymentLinkAccessLogSelector.get_recent(
            organization_id=payment_link.organization_id,
        )

        assert matching in results
        assert all(
            item.organization_id == payment_link.organization_id
            for item in results
        )

    def test_get_recent_filters_by_payment_link(
        self,
        payment_link,
        another_payment_link,
    ):
        matching = self.create_log(payment_link)
        self.create_log(another_payment_link)

        results = PaymentLinkAccessLogSelector.get_recent(
            payment_link_id=payment_link.id,
        )

        assert list(results) == [matching]

    def test_get_recent_returns_empty_for_invalid_organization(self):
        assert not PaymentLinkAccessLogSelector.get_recent(
            organization_id="invalid",
        ).exists()

    def test_get_recent_returns_empty_for_invalid_payment_link(self):
        assert not PaymentLinkAccessLogSelector.get_recent(
            payment_link_id="invalid",
        ).exists()

    def test_get_slow_requests_returns_records_at_or_above_threshold(
        self,
        payment_link,
    ):
        slow = self.create_log(
            payment_link,
            duration_ms=1500,
        )
        self.create_log(payment_link, duration_ms=999)
        self.create_log(payment_link, duration_ms=None)

        results = PaymentLinkAccessLogSelector.get_slow_requests(
            minimum_duration_ms=1000,
        )

        assert list(results) == [slow]

    @pytest.mark.parametrize(
        "minimum_duration_ms",
        [-1, True, False, "1000", None],
    )
    def test_get_slow_requests_returns_empty_for_invalid_threshold(
        self,
        minimum_duration_ms,
    ):
        assert not PaymentLinkAccessLogSelector.get_slow_requests(
            minimum_duration_ms=minimum_duration_ms,
        ).exists()

    def test_get_without_duration_returns_records_without_duration(
        self,
        payment_link,
    ):
        without_duration = self.create_log(
            payment_link,
            duration_ms=None,
        )
        self.create_log(payment_link, duration_ms=0)

        assert list(
            PaymentLinkAccessLogSelector.get_without_duration()
        ) == [without_duration]

    def test_get_within_duration_range_includes_boundaries(
        self,
        payment_link,
    ):
        lower = self.create_log(payment_link, duration_ms=100)
        middle = self.create_log(payment_link, duration_ms=150)
        upper = self.create_log(payment_link, duration_ms=200)
        self.create_log(payment_link, duration_ms=99)
        self.create_log(payment_link, duration_ms=201)

        results = PaymentLinkAccessLogSelector.get_within_duration_range(
            100,
            200,
        )

        assert set(results) == {lower, middle, upper}

    @pytest.mark.parametrize(
        ("minimum", "maximum"),
        [
            (-1, 100),
            (100, 99),
            (True, 100),
            (100, False),
            ("100", 200),
        ],
    )
    def test_get_within_duration_range_returns_empty_for_invalid_bounds(
        self,
        minimum,
        maximum,
    ):
        assert not (
            PaymentLinkAccessLogSelector.get_within_duration_range(
                minimum,
                maximum,
            ).exists()
        )

    def test_search_matches_visitor_identifier(self, payment_link):
        matching = self.create_log(
            payment_link,
            visitor_id="visitor-alpha",
        )

        assert list(
            PaymentLinkAccessLogSelector.search("visitor-alpha")
        ) == [matching]

    def test_search_matches_session_key(self, payment_link):
        matching = self.create_log(
            payment_link,
            session_key="session-alpha",
        )

        assert list(
            PaymentLinkAccessLogSelector.search("session-alpha")
        ) == [matching]

    def test_search_matches_user_agent(self, payment_link):
        matching = self.create_log(
            payment_link,
            user_agent="ExampleBrowser/12.0",
        )

        assert list(
            PaymentLinkAccessLogSelector.search("ExampleBrowser")
        ) == [matching]

    def test_search_matches_referrer_url(self, payment_link):
        matching = self.create_log(
            payment_link,
            referrer_url="https://example.com/campaign",
        )

        assert list(
            PaymentLinkAccessLogSelector.search("campaign")
        ) == [matching]

    def test_search_matches_request_path(self, payment_link):
        matching = self.create_log(
            payment_link,
            request_path="/checkout/payment-link",
        )

        assert list(
            PaymentLinkAccessLogSelector.search("payment-link")
        ) == [matching]

    def test_search_matches_failure_reason(self, payment_link):
        matching = self.create_log(
            payment_link,
            result=PaymentLinkAccessLog.Result.DENIED,
            failure_reason="Suspicious visitor activity.",
        )

        assert list(
            PaymentLinkAccessLogSelector.search("Suspicious")
        ) == [matching]

    def test_search_matches_ip_address(self, payment_link):
        matching = self.create_log(
            payment_link,
            ip_address="192.0.2.25",
        )

        assert list(
            PaymentLinkAccessLogSelector.search("192.0.2.25")
        ) == [matching]

    def test_search_matches_country_code(self, payment_link):
        matching = self.create_log(
            payment_link,
            country_code="NG",
        )

        assert list(
            PaymentLinkAccessLogSelector.search("NG")
        ) == [matching]

    def test_search_matches_http_method(self, payment_link):
        matching = self.create_log(
            payment_link,
            http_method="POST",
        )

        assert list(
            PaymentLinkAccessLogSelector.search("POST")
        ) == [matching]

    @pytest.mark.parametrize("term", ["", " ", None, 123])
    def test_search_returns_empty_for_invalid_term(self, term):
        assert not PaymentLinkAccessLogSelector.search(term).exists()

    def test_search_filters_by_organization(
        self,
        payment_link,
        another_payment_link,
    ):
        matching = self.create_log(
            payment_link,
            visitor_id="shared-search-term",
        )
        self.create_log(
            another_payment_link,
            visitor_id="shared-search-term",
        )

        results = PaymentLinkAccessLogSelector.search(
            "shared-search-term",
            organization_id=payment_link.organization_id,
        )

        assert matching in results
        assert all(
            item.organization_id == payment_link.organization_id
            for item in results
        )

    def test_search_filters_by_payment_link(
        self,
        payment_link,
        another_payment_link,
    ):
        matching = self.create_log(
            payment_link,
            visitor_id="shared-search-term",
        )
        self.create_log(
            another_payment_link,
            visitor_id="shared-search-term",
        )

        results = PaymentLinkAccessLogSelector.search(
            "shared-search-term",
            payment_link_id=payment_link.id,
        )

        assert list(results) == [matching]

    def test_search_returns_empty_for_invalid_organization(
        self,
        payment_link,
    ):
        self.create_log(
            payment_link,
            visitor_id="searchable",
        )

        assert not PaymentLinkAccessLogSelector.search(
            "searchable",
            organization_id="invalid",
        ).exists()

    def test_search_returns_empty_for_invalid_payment_link(
        self,
        payment_link,
    ):
        self.create_log(
            payment_link,
            visitor_id="searchable",
        )

        assert not PaymentLinkAccessLogSelector.search(
            "searchable",
            payment_link_id="invalid",
        ).exists()

    def test_search_is_case_insensitive(self, payment_link):
        matching = self.create_log(
            payment_link,
            visitor_id="Visitor-Alpha",
        )

        assert list(
            PaymentLinkAccessLogSelector.search("visitor-alpha")
        ) == [matching]

    def test_count_for_payment_link_returns_number_of_logs(
        self,
        payment_link,
        another_payment_link,
    ):
        self.create_log(payment_link)
        self.create_log(payment_link)
        self.create_log(another_payment_link)

        assert (
            PaymentLinkAccessLogSelector.count_for_payment_link(
                payment_link.id,
            )
            == 2
        )

    def test_count_for_payment_link_returns_zero_for_invalid_uuid(self):
        assert (
            PaymentLinkAccessLogSelector.count_for_payment_link("invalid")
            == 0
        )

    def test_count_for_organization_returns_number_of_logs(
        self,
        payment_link,
        another_payment_link,
    ):
        self.create_log(payment_link)
        self.create_log(another_payment_link)

        assert (
            PaymentLinkAccessLogSelector.count_for_organization(
                payment_link.organization_id,
            )
            >= 1
        )

    def test_count_for_organization_returns_zero_for_invalid_uuid(self):
        assert (
            PaymentLinkAccessLogSelector.count_for_organization("invalid")
            == 0
        )

    def test_count_by_result_supports_optional_filters(self, payment_link):
        self.create_log(
            payment_link,
            result=PaymentLinkAccessLog.Result.DENIED,
        )
        self.create_log(
            payment_link,
            result=PaymentLinkAccessLog.Result.DENIED,
        )
        self.create_log(
            payment_link,
            result=PaymentLinkAccessLog.Result.ALLOWED,
        )

        assert (
            PaymentLinkAccessLogSelector.count_by_result(
                PaymentLinkAccessLog.Result.DENIED,
                organization_id=payment_link.organization_id,
                payment_link_id=payment_link.id,
            )
            == 2
        )

    def test_count_by_result_returns_zero_for_invalid_result(self):
        assert PaymentLinkAccessLogSelector.count_by_result("unknown") == 0

    def test_count_by_result_returns_zero_for_invalid_optional_filter(
        self,
        payment_link,
    ):
        self.create_log(
            payment_link,
            result=PaymentLinkAccessLog.Result.ALLOWED,
        )

        assert (
            PaymentLinkAccessLogSelector.count_by_result(
                PaymentLinkAccessLog.Result.ALLOWED,
                organization_id="invalid",
            )
            == 0
        )

        assert (
            PaymentLinkAccessLogSelector.count_by_result(
                PaymentLinkAccessLog.Result.ALLOWED,
                payment_link_id="invalid",
            )
            == 0
        )

    def test_count_by_access_type_supports_optional_filters(
        self,
        payment_link,
    ):
        self.create_log(
            payment_link,
            access_type=PaymentLinkAccessLog.AccessType.CHECKOUT,
        )
        self.create_log(
            payment_link,
            access_type=PaymentLinkAccessLog.AccessType.CHECKOUT,
        )

        assert (
            PaymentLinkAccessLogSelector.count_by_access_type(
                PaymentLinkAccessLog.AccessType.CHECKOUT,
                organization_id=payment_link.organization_id,
                payment_link_id=payment_link.id,
            )
            == 2
        )

    def test_count_by_access_type_returns_zero_for_invalid_type(self):
        assert (
            PaymentLinkAccessLogSelector.count_by_access_type("unknown")
            == 0
        )

    def test_count_by_access_type_returns_zero_for_invalid_optional_filter(
        self,
        payment_link,
    ):
        self.create_log(payment_link)

        assert (
            PaymentLinkAccessLogSelector.count_by_access_type(
                PaymentLinkAccessLog.AccessType.VIEW,
                organization_id="invalid",
            )
            == 0
        )

        assert (
            PaymentLinkAccessLogSelector.count_by_access_type(
                PaymentLinkAccessLog.AccessType.VIEW,
                payment_link_id="invalid",
            )
            == 0
        )

    def test_count_authenticated_counts_authenticated_records(
        self,
        payment_link,
    ):
        self.create_log(
            payment_link,
            access_method=PaymentLinkAccessLog.AccessMethod.AUTHENTICATED,
            is_authenticated=True,
        )
        self.create_log(payment_link)

        assert (
            PaymentLinkAccessLogSelector.count_authenticated(
                organization_id=payment_link.organization_id,
                payment_link_id=payment_link.id,
            )
            == 1
        )

    def test_count_authenticated_returns_zero_for_invalid_filter(
        self,
        payment_link,
    ):
        self.create_log(
            payment_link,
            access_method=PaymentLinkAccessLog.AccessMethod.AUTHENTICATED,
            is_authenticated=True,
        )

        assert (
            PaymentLinkAccessLogSelector.count_authenticated(
                organization_id="invalid",
            )
            == 0
        )

        assert (
            PaymentLinkAccessLogSelector.count_authenticated(
                payment_link_id="invalid",
            )
            == 0
        )

    def test_count_unsuccessful_counts_all_unsuccessful_results(
        self,
        payment_link,
    ):
        for result in (
            PaymentLinkAccessLog.Result.DENIED,
            PaymentLinkAccessLog.Result.CHALLENGED,
            PaymentLinkAccessLog.Result.FAILED,
        ):
            self.create_log(payment_link, result=result)

        self.create_log(
            payment_link,
            result=PaymentLinkAccessLog.Result.ALLOWED,
        )

        assert (
            PaymentLinkAccessLogSelector.count_unsuccessful(
                organization_id=payment_link.organization_id,
                payment_link_id=payment_link.id,
            )
            == 3
        )

    def test_count_unsuccessful_returns_zero_for_invalid_filter(
        self,
        payment_link,
    ):
        self.create_log(
            payment_link,
            result=PaymentLinkAccessLog.Result.DENIED,
        )

        assert (
            PaymentLinkAccessLogSelector.count_unsuccessful(
                organization_id="invalid",
            )
            == 0
        )

        assert (
            PaymentLinkAccessLogSelector.count_unsuccessful(
                payment_link_id="invalid",
            )
            == 0
        )

    def test_get_result_counts_returns_all_result_keys(self, payment_link):
        self.create_log(
            payment_link,
            result=PaymentLinkAccessLog.Result.ALLOWED,
        )
        self.create_log(
            payment_link,
            result=PaymentLinkAccessLog.Result.ALLOWED,
        )
        self.create_log(
            payment_link,
            result=PaymentLinkAccessLog.Result.DENIED,
        )

        counts = PaymentLinkAccessLogSelector.get_result_counts(
            organization_id=payment_link.organization_id,
            payment_link_id=payment_link.id,
        )

        assert counts == {
            PaymentLinkAccessLog.Result.ALLOWED: 2,
            PaymentLinkAccessLog.Result.DENIED: 1,
            PaymentLinkAccessLog.Result.CHALLENGED: 0,
            PaymentLinkAccessLog.Result.FAILED: 0,
        }

    def test_get_result_counts_returns_zero_counts_for_invalid_filter(
        self,
    ):
        counts = PaymentLinkAccessLogSelector.get_result_counts(
            organization_id="invalid",
        )

        assert counts == {
            value: 0 for value in PaymentLinkAccessLog.Result.values
        }

    def test_get_access_type_counts_returns_all_access_type_keys(
        self,
        payment_link,
    ):
        self.create_log(
            payment_link,
            access_type=PaymentLinkAccessLog.AccessType.VIEW,
        )
        self.create_log(
            payment_link,
            access_type=PaymentLinkAccessLog.AccessType.CHECKOUT,
        )
        self.create_log(
            payment_link,
            access_type=PaymentLinkAccessLog.AccessType.VIEW,
        )

        counts = PaymentLinkAccessLogSelector.get_access_type_counts(
            payment_link_id=payment_link.id,
        )

        assert counts == {
            PaymentLinkAccessLog.AccessType.VIEW: 2,
            PaymentLinkAccessLog.AccessType.CHECKOUT: 1,
            PaymentLinkAccessLog.AccessType.PAYMENT: 0,
            PaymentLinkAccessLog.AccessType.REDIRECT: 0,
            PaymentLinkAccessLog.AccessType.API: 0,
            PaymentLinkAccessLog.AccessType.OTHER: 0,
        }

    def test_get_access_type_counts_returns_zero_counts_for_invalid_filter(
        self,
    ):
        counts = PaymentLinkAccessLogSelector.get_access_type_counts(
            payment_link_id="invalid",
        )

        assert counts == {
            value: 0 for value in PaymentLinkAccessLog.AccessType.values
        }

    def test_get_access_method_counts_returns_all_method_keys(
        self,
        payment_link,
    ):
        self.create_log(
            payment_link,
            access_method=PaymentLinkAccessLog.AccessMethod.PUBLIC,
        )
        self.create_log(
            payment_link,
            access_method=PaymentLinkAccessLog.AccessMethod.API,
        )

        counts = PaymentLinkAccessLogSelector.get_access_method_counts(
            organization_id=payment_link.organization_id,
        )

        assert counts == {
            PaymentLinkAccessLog.AccessMethod.PUBLIC: 1,
            PaymentLinkAccessLog.AccessMethod.AUTHENTICATED: 0,
            PaymentLinkAccessLog.AccessMethod.API: 1,
            PaymentLinkAccessLog.AccessMethod.EMBEDDED: 0,
            PaymentLinkAccessLog.AccessMethod.OTHER: 0,
        }

    def test_get_access_method_counts_returns_zero_counts_for_invalid_filter(
        self,
    ):
        counts = PaymentLinkAccessLogSelector.get_access_method_counts(
            organization_id="invalid",
        )

        assert counts == {
            value: 0 for value in PaymentLinkAccessLog.AccessMethod.values
        }

    def test_get_average_duration_returns_average(self, payment_link):
        self.create_log(payment_link, duration_ms=100)
        self.create_log(payment_link, duration_ms=300)
        self.create_log(payment_link, duration_ms=None)

        average = PaymentLinkAccessLogSelector.get_average_duration(
            organization_id=payment_link.organization_id,
            payment_link_id=payment_link.id,
        )

        assert average == 200.0

    def test_get_average_duration_can_filter_by_result(self, payment_link):
        self.create_log(
            payment_link,
            duration_ms=100,
            result=PaymentLinkAccessLog.Result.ALLOWED,
        )
        self.create_log(
            payment_link,
            duration_ms=300,
            result=PaymentLinkAccessLog.Result.DENIED,
        )

        average = PaymentLinkAccessLogSelector.get_average_duration(
            result=PaymentLinkAccessLog.Result.DENIED,
        )

        assert average == 300.0

    def test_get_average_duration_returns_none_when_no_durations_exist(
        self,
    ):
        assert (
            PaymentLinkAccessLogSelector.get_average_duration()
            is None
        )

    def test_get_average_duration_returns_none_for_invalid_filters(
        self,
        payment_link,
    ):
        self.create_log(payment_link, duration_ms=100)

        assert (
            PaymentLinkAccessLogSelector.get_average_duration(
                organization_id="invalid",
            )
            is None
        )
        assert (
            PaymentLinkAccessLogSelector.get_average_duration(
                payment_link_id="invalid",
            )
            is None
        )
        assert (
            PaymentLinkAccessLogSelector.get_average_duration(
                result="unknown",
            )
            is None
        )

    def test_get_latest_access_returns_latest_record(self, payment_link):
        older = self.create_log(
            payment_link,
            accessed_at=timezone.now() - timedelta(hours=2),
        )
        latest = self.create_log(
            payment_link,
            accessed_at=timezone.now() - timedelta(hours=1),
        )

        assert (
            PaymentLinkAccessLogSelector.get_latest_access(
                payment_link_id=payment_link.id,
            )
            == latest
        )
        assert older != latest

    def test_get_latest_access_returns_none_when_no_records_exist(self):
        assert PaymentLinkAccessLogSelector.get_latest_access() is None

    def test_get_latest_access_returns_none_for_invalid_filter(self):
        assert (
            PaymentLinkAccessLogSelector.get_latest_access(
                organization_id="invalid",
            )
            is None
        )
        assert (
            PaymentLinkAccessLogSelector.get_latest_access(
                payment_link_id="invalid",
            )
            is None
        )

    def test_get_oldest_access_returns_oldest_record(self, payment_link):
        oldest = self.create_log(
            payment_link,
            accessed_at=timezone.now() - timedelta(hours=2),
        )
        self.create_log(
            payment_link,
            accessed_at=timezone.now() - timedelta(hours=1),
        )

        assert (
            PaymentLinkAccessLogSelector.get_oldest_access(
                payment_link_id=payment_link.id,
            )
            == oldest
        )

    def test_get_oldest_access_returns_none_when_no_records_exist(self):
        assert PaymentLinkAccessLogSelector.get_oldest_access() is None

    def test_get_oldest_access_returns_none_for_invalid_filter(self):
        assert (
            PaymentLinkAccessLogSelector.get_oldest_access(
                organization_id="invalid",
            )
            is None
        )
        assert (
            PaymentLinkAccessLogSelector.get_oldest_access(
                payment_link_id="invalid",
            )
            is None
        )

    def test_exists_for_payment_link_returns_true_when_logs_exist(
        self,
        payment_link,
    ):
        self.create_log(payment_link)

        assert PaymentLinkAccessLogSelector.exists_for_payment_link(
            payment_link.id,
        )

    def test_exists_for_payment_link_returns_false_when_no_logs_exist(
        self,
        payment_link,
    ):
        assert not PaymentLinkAccessLogSelector.exists_for_payment_link(
            payment_link.id,
        )

    def test_exists_for_payment_link_returns_false_for_invalid_uuid(self):
        assert not PaymentLinkAccessLogSelector.exists_for_payment_link(
            "invalid",
        )

    def test_exists_for_request_returns_true_when_request_exists(
        self,
        payment_link,
    ):
        request_id = uuid.uuid4()
        self.create_log(payment_link, request_id=request_id)

        assert PaymentLinkAccessLogSelector.exists_for_request(request_id)

    def test_exists_for_request_returns_false_when_request_does_not_exist(
        self,
    ):
        assert not PaymentLinkAccessLogSelector.exists_for_request(
            uuid.uuid4(),
        )

    def test_exists_for_request_returns_false_for_invalid_uuid(self):
        assert not PaymentLinkAccessLogSelector.exists_for_request(
            "invalid",
        )

    def test_get_distinct_visitor_count_counts_unique_nonempty_visitors(
        self,
        payment_link,
    ):
        self.create_log(payment_link, visitor_id="visitor-1")
        self.create_log(payment_link, visitor_id="visitor-1")
        self.create_log(payment_link, visitor_id="visitor-2")
        self.create_log(payment_link, visitor_id="")

        assert (
            PaymentLinkAccessLogSelector.get_distinct_visitor_count(
                payment_link_id=payment_link.id,
            )
            == 2
        )

    def test_get_distinct_visitor_count_returns_zero_for_invalid_filter(
        self,
        payment_link,
    ):
        self.create_log(payment_link, visitor_id="visitor-1")

        assert (
            PaymentLinkAccessLogSelector.get_distinct_visitor_count(
                organization_id="invalid",
            )
            == 0
        )
        assert (
            PaymentLinkAccessLogSelector.get_distinct_visitor_count(
                payment_link_id="invalid",
            )
            == 0
        )

    def test_get_distinct_actor_count_counts_unique_actors(
        self,
        payment_link,
    ):
        actor_one = uuid.uuid4()
        actor_two = uuid.uuid4()

        self.create_log(payment_link, actor_id=actor_one)
        self.create_log(payment_link, actor_id=actor_one)
        self.create_log(payment_link, actor_id=actor_two)
        self.create_log(payment_link, actor_id=None)

        assert (
            PaymentLinkAccessLogSelector.get_distinct_actor_count(
                payment_link_id=payment_link.id,
            )
            == 2
        )

    def test_get_distinct_actor_count_returns_zero_for_invalid_filter(
        self,
        payment_link,
    ):
        self.create_log(payment_link, actor_id=uuid.uuid4())

        assert (
            PaymentLinkAccessLogSelector.get_distinct_actor_count(
                organization_id="invalid",
            )
            == 0
        )
        assert (
            PaymentLinkAccessLogSelector.get_distinct_actor_count(
                payment_link_id="invalid",
            )
            == 0
        )

    def test_get_queryset_for_export_filters_organization_and_date(
        self,
        payment_link,
        another_payment_link,
    ):
        start = timezone.now() - timedelta(hours=2)
        end = timezone.now()
        matching = self.create_log(
            payment_link,
            accessed_at=start + timedelta(minutes=30),
        )
        self.create_log(
            payment_link,
            accessed_at=start - timedelta(minutes=1),
        )
        self.create_log(
            another_payment_link,
            accessed_at=start + timedelta(minutes=30),
        )

        results = PaymentLinkAccessLogSelector.get_queryset_for_export(
            organization_id=payment_link.organization_id,
            start=start,
            end=end,
        )

        assert matching in results
        assert all(
            item.organization_id == payment_link.organization_id
            for item in results
        )
        assert all(start <= item.accessed_at < end for item in results)

    def test_get_queryset_for_export_selects_related_payment_link(
        self,
        payment_link,
    ):
        self.create_log(payment_link)

        queryset = PaymentLinkAccessLogSelector.get_queryset_for_export(
            organization_id=payment_link.organization_id,
        )

        with CaptureQueriesContext(connection) as queries:
            log = queryset.first()
            assert log.payment_link.id == payment_link.id

        assert len(queries) == 1

    def test_get_queryset_for_export_returns_empty_for_invalid_organization(
        self,
        payment_link,
    ):
        self.create_log(payment_link)

        assert not (
            PaymentLinkAccessLogSelector.get_queryset_for_export(
                organization_id="invalid",
            ).exists()
        )

    def test_get_today_returns_records_from_current_local_day(
        self,
        payment_link,
    ):
        now = timezone.now()
        local_now = timezone.localtime(now)
        start = timezone.make_aware(
            datetime.combine(local_now.date(), datetime.min.time()),
            timezone.get_current_timezone(),
        )
        end = start + timedelta(days=1)

        today_log = self.create_log(
            payment_link,
            accessed_at=start + timedelta(hours=1),
        )
        self.create_log(
            payment_link,
            accessed_at=start - timedelta(seconds=1),
        )
        self.create_log(
            payment_link,
            accessed_at=end,
        )

        results = PaymentLinkAccessLogSelector.get_today(
            payment_link_id=payment_link.id,
            now=now,
        )

        assert list(results) == [today_log]

    def test_get_today_supports_organization_filter(self, payment_link):
        now = timezone.now()
        local_now = timezone.localtime(now)
        start = timezone.make_aware(
            datetime.combine(local_now.date(), datetime.min.time()),
            timezone.get_current_timezone(),
        )
        matching = self.create_log(
            payment_link,
            accessed_at=start + timedelta(hours=1),
        )

        results = PaymentLinkAccessLogSelector.get_today(
            organization_id=payment_link.organization_id,
            now=now,
        )

        assert matching in results
        assert all(
            item.organization_id == payment_link.organization_id
            for item in results
        )

    def test_get_date_range_includes_start_and_excludes_end(
        self,
        payment_link,
    ):
        start = timezone.now() - timedelta(hours=2)
        end = timezone.now() - timedelta(hours=1)

        at_start = self.create_log(
            payment_link,
            accessed_at=start,
        )
        before_end = self.create_log(
            payment_link,
            accessed_at=end - timedelta(microseconds=1),
        )
        self.create_log(payment_link, accessed_at=end)

        results = PaymentLinkAccessLogSelector.get_date_range(
            start,
            end,
        )

        assert set(results) == {at_start, before_end}

    def test_get_date_range_supports_optional_organization_filter(
        self,
        payment_link,
    ):
        start = timezone.now() - timedelta(hours=2)
        end = timezone.now()
        matching = self.create_log(
            payment_link,
            accessed_at=start + timedelta(minutes=30),
        )

        results = PaymentLinkAccessLogSelector.get_date_range(
            start,
            end,
            organization_id=payment_link.organization_id,
        )

        assert list(results) == [matching]

    def test_get_date_range_supports_optional_payment_link_filter(
        self,
        payment_link,
        another_payment_link,
    ):
        start = timezone.now() - timedelta(hours=2)
        end = timezone.now()
        matching = self.create_log(
            payment_link,
            accessed_at=start + timedelta(minutes=30),
        )
        self.create_log(
            another_payment_link,
            accessed_at=start + timedelta(minutes=30),
        )

        results = PaymentLinkAccessLogSelector.get_date_range(
            start,
            end,
            payment_link_id=payment_link.id,
        )

        assert list(results) == [matching]

    def test_get_date_range_returns_empty_for_invalid_datetime(self):
        assert not PaymentLinkAccessLogSelector.get_date_range(
            "invalid",
            timezone.now(),
        ).exists()

        assert not PaymentLinkAccessLogSelector.get_date_range(
            timezone.now(),
            "invalid",
        ).exists()

    def test_get_date_range_returns_empty_when_start_is_not_before_end(
        self,
    ):
        timestamp = timezone.now()

        assert not PaymentLinkAccessLogSelector.get_date_range(
            timestamp,
            timestamp,
        ).exists()

    def test_get_date_range_returns_empty_for_invalid_optional_filters(
        self,
        payment_link,
    ):
        start = timezone.now() - timedelta(hours=1)
        end = timezone.now()
        self.create_log(payment_link, accessed_at=start)

        assert not PaymentLinkAccessLogSelector.get_date_range(
            start,
            end,
            organization_id="invalid",
        ).exists()

        assert not PaymentLinkAccessLogSelector.get_date_range(
            start,
            end,
            payment_link_id="invalid",
        ).exists()

    @pytest.mark.parametrize(
        ("method_name", "kwargs"),
        [
            ("get_by_request_id", {"request_id": uuid.uuid4()}),
            ("get_for_payment_link", {"payment_link_id": uuid.uuid4()}),
            ("get_for_organization", {"organization_id": uuid.uuid4()}),
            ("get_for_context", {"context_id": uuid.uuid4()}),
            ("get_for_actor", {"actor_id": uuid.uuid4()}),
            ("get_for_visitor", {"visitor_id": "visitor"}),
            ("get_for_session", {"session_key": "session"}),
            ("get_for_ip_address", {"ip_address": "192.0.2.1"}),
            ("get_by_access_type", {"access_type": "view"}),
            ("get_by_access_method", {"access_method": "public"}),
            ("get_by_result", {"result": "allowed"}),
            ("get_for_country", {"country_code": "NG"}),
            ("get_for_http_method", {"http_method": "GET"}),
            ("get_for_http_status", {"status_code": 200}),
        ],
    )
    def test_collection_selectors_return_querysets(
        self,
        method_name,
        kwargs,
    ):
        method = getattr(PaymentLinkAccessLogSelector, method_name)

        assert isinstance(method(**kwargs), type(
            PaymentLinkAccessLog.objects.all()
        ))

    def test_selector_methods_do_not_modify_access_logs(self, payment_link):
        log = self.create_log(payment_link)
        original_values = {
            "result": log.result,
            "access_type": log.access_type,
            "access_method": log.access_method,
            "accessed_at": log.accessed_at,
            "visitor_id": log.visitor_id,
            "metadata": log.metadata,
        }

        PaymentLinkAccessLogSelector.get_by_id(log.id)
        PaymentLinkAccessLogSelector.search("visitor")
        PaymentLinkAccessLogSelector.get_recent()
        PaymentLinkAccessLogSelector.get_result_counts()

        log.refresh_from_db()

        for field, value in original_values.items():
            assert getattr(log, field) == value

    def test_selector_uses_read_only_query_operations(self, payment_link):
        self.create_log(payment_link)

        with patch.object(
            PaymentLinkAccessLog.objects,
            "create",
            side_effect=AssertionError("Selector must not create records."),
        ):
            assert PaymentLinkAccessLogSelector.get_queryset().exists()
            assert PaymentLinkAccessLogSelector.get_by_id(
                PaymentLinkAccessLog.objects.first().id,
            ) is not None